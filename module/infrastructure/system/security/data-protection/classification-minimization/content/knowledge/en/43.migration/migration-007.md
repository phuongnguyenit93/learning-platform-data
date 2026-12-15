# Migration access: controlling access during data migration and transformation

An organization migrates a booking management system from a legacy PostgreSQL database to a new Spring Boot service. The migration team receives an account permitted to **`SELECT` the entire source database**, **`WRITE` to all target tables**, read object backups, consume Kafka topics, and run CSV export scripts to reconcile results. Meanwhile, the new system enforces tenant isolation, field-level masking, and purpose-based data retention. Data copies cleanly and row-count checks hit 100%, yet the migration account remains active six months later; a staging bucket containing customer info is shared too broadly; a view in the new system lets Tenant A see Tenant B's records; and a previously deleted record reappears upon CDC replay.

This illustrates **migration access** failing even though the data-transfer pipeline "succeeded". Moving data is more than copying bytes or shifting schemas. It opens **a window of elevated privilege**: sources, targets, staging, backups, ETL jobs, service accounts, human reviewers, vendors, and rollback environments may simultaneously gain visibility into data. During that window, classification policies, purpose limits, masking, retention, and authorization controls can silently vanish or widen.

**Migration access** is the design, approval, enforcement, testing, and revocation of permissions needed for **users, workloads, services, and partners** involved in moving data/systems. Its goal is **least privilege, explicit scope, strict time bounds, no boundary crossing across tenants or purposes, protecting data across all copies, and ensuring post-cutover permissions are no weaker than approved policy**.

This lesson belongs to the **Migration** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module spans data classification and minimization from inventorying and sensitivity labeling to purpose-bound processing, sharing, masking, collection limits, retention, deletion, and lifecycle protection of logs, copies, and test data. Accordingly, the focus here is not a tutorial on moving a specific database, but **end-to-end access governance across migration** and proving data-handling policies hold or strengthen post-migration.

> **Limitations:** Roles, TTLs, schemas, addresses, policies, durations, and datasources herein are technical examples built with synthetic data. Elevated grants, preservation/deletion obligations, data transfers, and production cutovers must be approved by authorized authorities. Never run real data dumps, query production PII, or relax IAM/RLS solely to complete exercises.

### Learning objectives

Upon completion, learners can:

- Distinguish **migration actor, source reader, target writer, operator, verifier, rollback actor, application principal, and external processor**.
- Build a **data access inventory** from classifications/purposes, source-to-target mappings, tenant scopes, recipients, and copies.
- Design **RBAC/ABAC, least privilege, workload identities, temporary grants, just-in-time access, separation of duties, and break-glass** access.
- Separate **business authorization** from **migration technical privileges**, verifying post-cutover policy parity across **rows/fields/tenants/purposes**.
- Constrain **staging dumps, snapshots, CI artifacts, logs/APM, object versions, brokers/DLQs, vendor copies, search/RAG, and backups**.
- Design **read-only extraction, scoped transformations, guarded writes, CDC/replay checks, rollback controls, and revocation**.
- Author and interpret examples in **PostgreSQL SQL/RLS, Spring Security, Java/JUnit, YAML access contracts, JSON evidence, pseudocode, and Mermaid**.
- Define **100 test scenarios**, runbooks, a multi-tenant case study, KPIs, and acceptance checklists when moving sensitive data.
- State evidence boundaries clearly: migration row counts, SQL `SELECT` checks, HTTP 403s, and job success alone do not prove all privileges and data copies are right.

## 1. What problem is Migration access?

A migration shifts data location, formats, schemas, identity providers, application roles, tenant boundaries, message transports, backup policies, and operational partners. Access must be evaluated across two worlds simultaneously:

1. **Access required to run the migration** — who or which workload may touch the source, extract, transform, load, validate, debug, and roll back.
2. **Data access post-migration** — how business users, applications, agents, BI, support, vendors, and AI pipelines continue or cease processing data under current policy.

### 1.1. Three common migration dimensions

| Type | Example | Access risks |
|---|---|---|
| Database/schema | Monolith DB → service-owned DB | Owner/schema grants, RLS bypass, cross-tenant joins |
| Infrastructure/cloud | On-prem → managed cloud, cross-region | IAM, storage keys, network paths, replication |
| Application/identity | Legacy roles → new OIDC/ABAC | Role mapping, user groups, token claims, privilege drift |
| Data pipeline | Batch ETL → CDC/event streams | Snapshot scope, replay, raw events, DLQs |
| SaaS/provider | Self-hosted CRM → new SaaS | External processors, subprocessors, export/return/delete |
| Analytics/AI | Warehouse → feature store/RAG | Purpose drift, embeddings, prompt-provider data sharing |

### 1.2. Migration access is not "admin account for convenience"

Granting global `SELECT`/`WRITE` moves quickly yet widens the blast radius and bypasses masking, tenant boundaries, and retention. Approvals must bind **each privilege to exact actor, resource, operation, purpose, environment, and validity window**.

### 1.3. Target outcomes

A migration passes access acceptance only when:
- Required data reaches the target strictly per approved mapping.
- No extra categories/fields/records cross out of purpose.
- Migration identities read/write strictly within scope.
- Post-cutover application principals preserve row/field/tenant isolation.
- Source/staging/target and all copies keep owners, classifications, and lifecycles.
- Temporary grants, credentials, URLs, and network paths revoke on schedule.
- Rollbacks/restores never resurrect deleted/restricted data or stale broad grants.
- Verified evidence and explicit unknowns are documented.

## 2. Scope: cover the full flow, not just source and target DBs

~~~mermaid
flowchart TD
    A["Source DB / documents"] --> B["Scoped extraction"]
    B --> C["Isolated staging / transform"]
    C --> D["Target DB / object / index"]
    A --> E["CDC / broker / replay"]
    E --> D
    C --> F["Logs / jobs / CI artifacts"]
    D --> G["Business APIs and users"]
    D --> H["BI / analytics / AI"]
    C --> I["Backup / export / vendor"]
    D --> J["Backup / replica / cache"]
    K["Approved data classes / purposes"] --> B
    K --> C
    K --> D
    L["Identity / IAM / authorization rules"] --> B
    L --> C
    L --> D
    L --> G
    M["Migration access evidence"] --> L
    F --> M
    I --> M
    J --> M
~~~

### 2.1. Trust boundaries to map

- **Source → extraction workload:** Which `SELECT` rights apply? Can it bypass RLS/masking?
- **Workload → staging:** Temp files, disks, object buckets, egress, KMS, snapshots—who can read them?
- **Staging → target:** `INSERT`/`UPSERT`/`DDL` grants and tenant scope.
- **Source → CDC → consumer:** Are old events still valid post-correction/deletion?
- **Target → app users:** Do token claims/roles/tenant filters achieve parity?
- **Target → analytics/AI/vendor:** Are purposes and recipients approved?
- **Backup/rollback → active estate:** Could stale ACLs/deleted records return?
- **Verification → logs/reports:** Does QA receive excess raw data just to reconcile?

### 2.2. Do not overlook copies

A CSV export downloaded to an operator's laptop, an old S3 object version, a DLQ blob, or a test database snapshot are all live copies. If they hold raw PII, policy-compliant handling and retention apply. "Not the system of record" never means "ungoverned".

### 2.3. Data-flow diagrams require provenance

Each edge should carry **`sourceRef`, `targetRef`, data class, allowed fields, business purpose, recipient/tenant scope, transform, owner, migration phase, access policy version, and retention/disposition plan**. Keep raw record values out of catalogs.

## 3. Migration phases and shifting permissions

| Phase | Typical access needed | Key risks |
|---|---|---|
| Discover/assess | Metadata/schema/catalog read | Over-collection and debug PII |
| Prepare | Approved subset read, environment bootstrap | Overprivileged IAM/RLS |
| Snapshot extract | Scoped bulk read | Massive source exposure |
| Transform/stage | Scoped staging read/write | Unencrypted/shared temporary copies |
| Load/backfill | Bounded target write | Tenant misrouting/privilege drift |
| CDC/dual-run | Read deltas, replay, idempotent write | Stale/deleted data resurrection |
| Validate | Restricted aggregates and synthetic positives | QA dumping raw records |
| Cutover | Route switches, app role activation | Broken tenant/user role mapping |
| Stabilize | Monitored read/write with rollback option | Stale privileged paths left open |
| Decommission | Revoke grants, clean copies, dispose source | Lost evidence or premature purge |

### 3.1. One actor never needs high privileges across all phases

Extractors only need scoped source `SELECT` within the window; loaders write strictly to target resources; verifiers run safe queries; rollback operators hold a separate dormant role. **Time-boxing privileges** and splitting roles cut exposure windows sharply.

### 3.2. Read-only migration can still leak

Running `SELECT` over millions of rows, logging failures, or writing public staging buckets creates exposure even when the source database remains untouched. Read-only does not mean safe.

### 3.3. Post-cutover access differs from migration access

ETL access to raw PII may be temporarily approved; post-cutover a support agent sees only masked contacts scoped by tenant and purpose. Never assign a migration service principal to normal production app roles "to avoid permission errors".

## 4. Pre-migration access inventory

### 4.1. Information to collect

- Data assets/columns/fields, classifications, and purposes.
- Source/target owners, custodians, tenants/regions.
- Existing identities, roles, service accounts, groups, and machine credentials.
- Effective privileges, including inherited roles, views, stored procedures, and RLS exemptions.
- Network paths, object storage bucket/key policies, broker ACLs, and secrets managers.
- Logs/traces, CI runners, ephemeral disks, and backups/replicas.
- Vendors/subprocessors and managed-service administrative access.
- Access review dates, last-used timestamps, approvals, and policy versions.

### 4.2. Observe effective permissions, not just direct grants

A user lacking direct table `SELECT` can still read everything via membership in a broad admin role. Wildcard cloud roles, DB owners bypassing RLS, or over-scoped service tokens punch holes outside the access matrix.

### 4.3. Do not probe PII just to inventory

Prefer schema metadata, data catalogs, policy registries, `information_schema`, IAM inspection, and safe in-source scanners. When content profiling is necessary for classification, enforce approved scopes and restricted handling without copying raw data into general dashboards.

### 4.4. Assets lacking owners/classifications are governed blockers

Never guess `PUBLIC` or grant universal read access when metadata is missing. Mark `UNKNOWN`/`REVIEW_REQUIRED`, assign data owners, and escalate security/privacy reviews before moving sensitive data.

## 5. Access principals and identity boundaries

### 5.1. Human and workload identities

| Actor | Example valid actions | Privileges not granted by default |
|---|---|---|
| Migration planner | View maps, metadata, approvals | Raw customer data |
| Data owner | Approve business scope/class/purpose | Source/target superuser |
| Security reviewer | Inspect effective-privilege evidence | Bulk PII exports |
| Extractor workload | Scoped source reads | Target admin |
| Transformer workload | Read/write approved staging dataset | Unapproved egress |
| Loader workload | Scoped target writes | Source read-all + DDL |
| Validator | Safe aggregate/hash/fixture checks | Global raw row dumps |
| Cutover operator | Switch approved routes/configs | Permanent data superuser |
| Rollback operator | Controlled restore/rollback | Bypassing current holds/deletions |
| Application principal | Authorized business read/write | Migration bulk access |
| Vendor processor | Approved dataset/window/region | Other tenants/customer estates |
| Auditor | Review evidence, access logs | Unrestricted raw records |

### 5.2. Human access requires individual attribution

Never paste a shared service-account password into chat for team convenience. Human access demands individual identities/MFA, ticket/approval linkage, session attribution, time-bound elevation, and post-use reviews.

### 5.3. Service accounts should use workload identities

Pods/jobs obtain short-lived credentials via identity federation or managed workload identities. Never hardcode static cloud keys in migration scripts, YAML, or CI environment logs. When time-limited secrets are unavoidable, keep them in a secrets manager with rotation and tight scope.

### 5.4. Never use ordinary application identities for migration

Business app roles must not gain bulk read-all, `BYPASSRLS`, or direct metadata writes. Provision dedicated managed migration principals and revoke them once the window closes.

## 6. Purpose-based access: RBAC + ABAC

RBAC assigns roles such as **`migration_extractor`, `loader`, `validator`, `cutover_approver`**. ABAC layers **tenant, classification, environment, approved purpose, record lifecycle state, region, time window, and source version**.

### 6.1. Policy decision logic

~~~text
ALLOW if:
  identity is authenticated and workload attested
  AND operation is explicitly allowed for role
  AND resourceRef matches approved migration manifest
  AND environment/region matches request
  AND tenant scope is exact and verified
  AND data class is allowed for this workflow
  AND purposeRef is approved
  AND current time is within approved access window
  AND active holds/retention restrictions are respected
  AND requested fields are within field allowlist
  AND network/egress destination is approved

otherwise DENY or REVIEW; never silently broaden privilege
~~~

### 6.2. Roles do not replace field-level controls

Granting `migration_extractor` table-level `SELECT` exposes unnecessary secrets/notes. Enforce approved projections/views, column grants, or server-enforced data services, verifying actual database roles. A view named "safe" fails if owner context bypasses rules.

### 6.3. Processing purposes stay bound to data flows

Datasets validly kept as transaction evidence cannot automatically feed AI training. Migrations must preserve purpose restrictions; targets cannot repurpose legacy data for new features simply because loading finished.

### 6.4. Deny by default

If the migration manifest omits an asset/field/tenant, deny access. Never fall back to all tables or wildcards when new schema fields appear. New columns/flows demand review and versioned scope.

## 7. RACI and separation of duties (SoD)

| Activity | Data Owner | Security | Privacy/Legal | Platform/DBA | Migration Lead | Auditor |
|---|---|---|---|---|---|---|
| Scope, purpose, allowed fields | A/R | C | C | C | C | I |
| Classification handling | A/C | R/C | C | I | C | I |
| Migration access requests | C | C | C | I | A/R | I |
| IAM/RLS policy design | C | A/R | C | R | C | I |
| Grant temporary roles | I | A/C | C | R | C | I |
| Source read/extraction | I | C | I | R | A/C | I |
| Target write/backfill | I | C | I | R | A/C | I |
| Business authorization parity | A/R | R/C | C | R | C | I |
| Legal hold/retention review | C | C | A/R | I | C | I |
| Cutover go/no-go | A/C | A/C | C | R | R | I |
| Credential revocation | I | A/C | I | R | C | I |
| Independent access audit | I | C | C | C | I | A/R |

This RACI table is **illustrative**—never leave multiple Accountables (`A`) on one real decision. For live gates, assign **one explicit decision owner and `approverRef`** per corporate charter, splitting business and security sign-offs into separate gates where appropriate.

### 7.1. Never let requesters self-approve broad grants

Allowing someone to craft a wildcard role, self-approve, run migrations, and edit logs invites covert abuse. Enforce policy reviews, PR approvals, privileged access management, and immutable access logs.

### 7.2. Break-glass is not routine operations

Emergency elevation requires a specific incident, tight time bounds, ticket/reason, MFA/strong identity, narrow scope, and post-event review. Never hand out a `BREAK_GLASS` role across a whole three-month project.

### 7.3. Independent verification

Operators can run tests, yet verification evidence needs a source independent of the executor tool. Never let executors modify both grant history and audit closure reports.

## 8. Migration access matrix

| Stage | Principal | Resource | Operation | Conditions | Expiry/revocation |
|---|---|---|---|---|---|
| Inventory | scanner | metadata registry | `READ_METADATA` | Approved systems only | Post-assessment |
| Snapshot | extractor | approved source views | `SELECT` | Tenants/fields/time scope | End of snapshot |
| Transform | transform job | isolated staging | `READ`/`WRITE` | Restricted KMS/network | Post-validation |
| Load | loader | target migration schema | `INSERT`/`UPSERT` | Approved tables/version/tenants | Post-backfill |
| CDC | connector | change streams | `READ`/`PUBLISH` | Current purpose/version guards | Zero lag & post-cutover |
| Verify | QA verifier | target metadata/projections | `SELECT_AGGREGATE` | Scoped fixtures and safe evidence | Post-sign-off |
| Cutover | release operator | routes/feature flags | `APPROVED_CHANGE` | Dual approval, time window | Post-stable release |
| Rollback | DR operator | isolated restore | `RESTORE` | Current deletion/hold ledger gate | Window closure |
| Decommission | custodian | legacy stores/copies | `DISPOSE` | Hold/retention/authority checks | Per schedule |

### 8.1. Matrices must map from policy down to real controls

A manifest allowing `SELECT` on fields A/B/C means little if the source DB role still reads D/E directly. Verify effective DB roles, views, RLS, and storage ACLs—not JSON config alone.

### 8.2. Pin versions and validity dates

Access grants record **`requestRef`, `grantRef`, actor, exact resource scope, operations, purpose, data class, window, approvers, `issuedAt`, `expiresAt`, revocation evidence, and policy version**.

### 8.3. Scope negative operations explicitly

State what actors **must not** do: `TRUNCATE`, `ALTER SYSTEM`, grant roles, disable auditing, decrypt unrelated keys, access other tenants, or export to unauthorized regions. Listing only `ALLOW` rules without negative tests is insufficient.

## 9. Trust boundaries, networking, and egress

Migrations run over VPNs/private links, VPCs, jump hosts, CI runners, or managed ETL services. Network isolation helps yet **never replaces authorization at the data layer**.

### 9.1. Defense in depth

- Workload identity attestation / short-lived credentials.
- Resource- and operation-scoped authorization.
- Segmented networks, DNS controls, and egress allowlists.
- Encryption in transit; approved at-rest encryption/KMS.
- Secrets manager; zero secrets in CLI args/logs.
- Database masking/RLS/column projections.
- Secure staging lifecycles and object ACLs/versioning.
- Metadata-only grant/use/revoke audits.
- Detection of unexpected transfers or volume spikes.

### 9.2. Source and target trust zones can differ

Moving raw PII from an internal DB to an external processor, another region, or an AI provider alters transfer obligations. Cloud service-account connectivity never constitutes business transfer approval.

### 9.3. Closing temporary firewalls is not revoking IAM

Collect two separate proofs: network rules/routes removed and identity grants/tokens revoked. Turning off one still leaves the other exploitable.

### 9.4. Logs/observability can become egress

If an ETL logger prints full SQL bind values or `CustomerDTO` objects to hosted APM, an external copy exists. Access matrices must include telemetry sinks, not just target databases.

## 10. Classification and data minimization at extraction

### 10.1. Data selection contracts

Before reading sources, lock down:
- Record series/data categories requiring migration.
- Approved purposes and eligible records/tenants.
- Field allowlists mapping source columns to targets.
- Records under legal hold, retention-only rules, or deletion ledgers.
- Transformations: redaction, tokenization, pseudonymization, aggregation.
- Recipients, regions, and temporary storage locations.
- Access roles and expiry windows.
- Post-migration disposal/retention rules for temporary copies.

### 10.2. Never migrate whole tables by default

A `Customer` table stores email, phone, payment tokens, debug metadata, and free-text notes. A new service may need only `customerRef`, approved contact preferences, and consent states. Data Owners approve field projections; migrations must not drag legacy objects "just in case".

### 10.3. Raw source backups may live separately

Migration may take a subset while DR preserves the full source under approved recovery policy—those are two independent obligations. Never hand broad DR backups to unprivileged ETL teams; never delete DR assets to inflate minimization scores at the cost of recovery duties.

### 10.4. Retention-only and expired-purpose records

Records kept strictly as evidence cannot automatically flow into target marketing/analytics. Enforce **purpose-scoped extraction**, not simple `created_at` filters. Reassess current lifecycle states before final loads and cutovers.

### 10.5. Avoid moving unnecessary secrets

API keys, password hashes, access tokens, signing keys, and encryption material should rarely dump straight from legacy DBs to targets. Use owner-approved credential rotation/re-provisioning protocols, keeping real secrets out of scripts, CSVs, and CI.

## 11. Reading sources: bounded `SELECT` privileges and anti-RLS bypass

In practice, extractors read via restricted views or scoped service APIs. Running extractors as DBA superusers silently bypasses RLS, masking, and audit controls.

### 11.1. Picking the right abstraction

| Approach | Strengths | Risks requiring testing |
|---|---|---|
| Business API export | Reuses business authz | Rate limits, endpoints lacking field projections |
| Restricted SQL view | Explicit projections and filters | Owner context / security semantics |
| Column-level grants | Tight column bounds | Derived joins/functions, newly added columns |
| RLS tenant predicates | Enforces row tenancy | Bypass roles, session context tampering |
| Snapshot/backup restore | Point-in-time consistency | Full raw data presence, overly broad readers |
| CDC connector | Incremental deltas | Before-images, tombstones, broad topic ACLs |
| Managed migration service | Lower ops overhead | Provider identity, transfers, diagnostic logging |

### 11.2. Safe queries need domain contracts

Running `SELECT ... WHERE tenant_id = ?` fails if callers supply arbitrary tenant IDs. Tenant scope must resolve from **trusted authorization context**, never raw request strings. Multi-tenant batch jobs process allowlisted tenant manifests with verifiable scope provenance.

### 11.3. Snapshot consistency

Reading tables while concurrent updates/deletes run causes drift and corruption. Establish isolation/snapshot watermarks and versioned replays, noting **snapshot consistency never replaces authorization**. A consistent full-DB dump can still overcollect wildly.

### 11.4. Stored procedures and `SECURITY DEFINER` paths

Roles denied direct table `SELECT` might still invoke functions returning raw PII, or views executing with owner privileges. Verify effective access across APIs, functions, materialized views, and read replicas—not `GRANT TABLE` lists alone.

### 11.5. Keep secrets/PII out of source query audits

Log **`approved query template ref`, row counts, tenant cohort codes, actors, timestamps, purposes, classifications, and tickets**. Never log SQL literal parameters containing customer emails, raw rows, or passwords.

## 12. Writing targets: blocking over-privilege, corruption, and cross-tenant mixing

### 12.1. Loaders are not application DB administrators

Loaders receive **`INSERT`/`UPDATE` strictly on approved target tables or staging schemas**, never `DROP SCHEMA`, disabling triggers, `ALTER ROLE`, `GRANT`, policy mutations, or touching unrelated tenants.

### 12.2. Verified tenant and identity mappings

Legacy tenant IDs may re-map during modernization. Never map tenancy merely by email/domain strings. Enforce **reviewed mapping tables**, unique constraints, `tenantRef` invariants, and negative cross-tenant checks.

### 12.3. `UPSERT` requires source-version guards

Stale event v19 must never overwrite rows updated or deleted at v22. Target loaders enforce **`sourceVersion`/event order, deletion ledgers/tombstones**, and idempotency per record scope. "Last arrival wins" is unsafe.

### 12.4. Constraints reinforce access safety

Foreign keys, composite tenant unique keys, `CHECK` rules, RLS, triggers, and transaction boundaries curb misrouting. Avoid disabling all constraints and auditing in production solely for load speed; any approved fast-load strategy needs compensating invariants and checks.

### 12.5. Target schemas diverging from sources

If target supports only coarse roles (e.g., `SUPPORT_AGENT`) while source enforced field masking and purpose boundaries, migration **fails the access gate** regardless of row-load `PASS`. Build equivalent or tighter controls under the approved authz design.

## 13. Authorization parity and handling policy drift

### 13.1. Parity means behavioral equivalence, not copying role names

Source role `ADMIN` rarely equals target role `ADMIN`. Validate **actor/resource/action/tenant/purpose/context** directly against expected business policy decisions.

### 13.2. Golden authorization matrix

~~~text
Principal: support-user-tenant-a
Resource: booking-017 / tenant-a
Allowed:
  READ booking status
  READ masked contact according to approved purpose
Denied:
  READ unmasked payment field
  READ tenant-b booking
  BULK_EXPORT all customers
  OVERRIDE record legal hold
  READ another tenant's archived notes

Principal: migration-loader
Allowed:
  WRITE approved target rows in migration window
Denied:
  ALTER RLS policies
  GRANT roles to humans
  READ unrelated source secrets
  CREATE external data shares
~~~

Data Owners/Security/Privacy review expected decisions rather than scraping legacy behavior verbatim (legacy systems often contain security bugs). Intentional tightening requires formal approval and testing.

### 13.3. Cross-system decision comparison

- Source authorized decision for representative synthetic user/resource.
- Target decision under identical business context.
- Expected post-governance target policy decision.
- Categorize diffs: intended tightening / approved exception / unintended expansion / unknown.
- Store evidence per role cohort/field/tenant without dumping raw PII.

### 13.4. Progressive rollouts

Use shadow authorization comparisons or synthetic tenant canaries to catch policy drift pre-cutover. Keep raw production records out of telemetry—log decision codes and safe trace refs only.

### 13.5. Identity provider/group mapping drift

Legacy AD/IdP group **`legacy_support_admin`** may accidentally map onto target **`global_admin`**. Inspect nested groups, inherited privileges, delegated permissions, OAuth scopes, disabled/offboarded statuses, and active grants rather than matching role strings.

## 14. Tenant isolation and record-level authorization

### 14.1. Trusted sources for tenant boundaries

Never accept a client-supplied `tenantRef` HTTP header directly in SQL predicates. Resolve tenancy from verified auth claims plus membership checks and enforce it across service and DB boundaries.

### 14.2. Controls for multi-tenant migrations

Approved multi-tenant jobs must:
- Consume allowlisted tenant manifests and `batchRef`s.
- Never join across tenants without explicit approved reconciliation scope.
- Include `tenantRef` in target primary/unique keys and foreign keys.
- Validate source→target tenant mappings.
- Aggregate logs/metrics safely without leaking tenant IDs broadly.
- Verify Tenant A actors can neither view nor export Tenant B records.
- Ensure Tenant A data never lands in Tenant B prefixes/indexes.

### 14.3. Shared infrastructure ≠ shared authorization

Shared Kafka topics, Redis clusters, search indexes, and object buckets still require partition/filter/ACL/key segregation. A `/tenant-a/` prefix proves nothing if a role holds bucket-wide `List`/`Get`.

### 14.4. Tenant admins differ from platform admins

Tenant admins govern only their own tenant; migration must never promote them into platform superusers. Test tenant admins against platform operators, support impersonation/consent flows, and time-bound elevated sessions.

### 14.5. Keep cross-tenant validation private

Use synthetic Tenants A/B with controlled counts—never diff two live customer exports into CI artifacts. Use scoped integrity checks inside restricted verification services.

## 15. Temporary privileged access and Just-In-Time (JIT) controls

### 15.1. Minimum grant rules

Temporary grants specify:
- Identity and workload attestation.
- Exact resource scope.
- Allowed actions and explicitly barred high-risk actions.
- Ticket/business purpose and data class.
- Approval chain and SoD.
- `startAt` and `expiresAt`.
- Network/egress/source zone bounds.
- Key/secret lifecycle handling.
- Audit logging and post-expiry checks.
- Emergency/rollback exception paths.

### 15.2. Access time windows require independent verification

If an IAM role expires after 4 hours while a pre-issued JWT lasts 12 hours or an open DB pool holds stale connections, deleting group membership fails to revoke access immediately. Test **credential/session expiry, token revocation semantics, and active connections** per provider.

### 15.3. Service account lifecycles

Register service principals with owners, purposes, role policies, credentials, last-used/expiry timestamps, and revocation steps. Use separate roles per phase instead of one mega-role spanning extract+transform+load+verify.

### 15.4. Never keep permanent superusers for "rollback readiness"

Rollback capability belongs in **documented break-glass / pre-approved dormant roles with short-lived activation**, never static admin keys lingering in CI secrets for months.

### 15.5. Revocation is not always instantaneous

IAM caches, bearer tokens, and open DB connections decay according to provider mechanics. Verify both fresh connection denials and active-session behavior before marking revocation complete.

## 16. Migration staging and temporary copies

### 16.1. Staging stores genuine sensitive data

Any CSV/Parquet/object staging holding customer data demands:
- Classification, owner, tenant, and purpose.
- Encryption and key access controls.
- Private/network-isolated storage.
- Role- and job-scoped permissions.
- Dedicated retention/deletion schedules.
- Tracking for object versions, incomplete uploads, and replicas.
- Metadata-only access telemetry.
- Unexpected-egress alerts.
- Clean-room/isolated validation zones.

### 16.2. Keep data off personal workstations

Pulling production dumps onto laptops, desktop sync folders, or shared SMB shares creates shadow copies. Restrict movement to controlled ETL enclaves and approved transport routes.

### 16.3. Ephemeral disks carry lifecycles

Containers, temp files, swap, snapshots, crash dumps, autoscaled nodes, CI caches, and managed ETL logs can preserve bytes post-job. Maintain resource tags/inventories and disposal evidence matching vendor semantics—never claim instant physical wipe without proof.

### 16.4. Encryption never replaces minimization

AES/KMS shields data at rest/transit while roles holding broad decrypt grants still read full raw payloads. Extract minimal projections upfront and lock KMS key policies to least privilege.

### 16.5. Staging TTLs must respect holds and purposes

Temporary copies may expire right post-validation while official records/backups under holds remain preserved. Never conflate staging TTLs with record-class retention or DR schedules; preserving staging evidence under holds requires clear authority.

## 17. Masking, tokenization, and pseudonymization in migration

### 17.1. Pick transformations intentionally

| Technique | When useful | Does not self-prove |
|---|---|---|
| Field omission | Target doesn't need field | Source copies were deleted |
| Redaction | Sharing restricted documents | Underlying PDF bytes gone if merely covered visually |
| Dynamic masking | Lower-privilege viewers query target | Stored raw data was shrunk |
| Static masking | Test/staging needs realism | Complete anonymity |
| Tokenization | Stable joins across approved scope | Cross-table mapping can't re-identify |
| Pseudonymization | Separating direct IDs in analytics | Data ceased being personal data |
| Aggregation | BI needs totals only | Small groups resist inference |
| Encryption | Confidentiality protection | Right permissions/purposes/retention |

### 17.2. Where to mask?

Projecting/masking inside a source view before extraction shrinks exposure along transport/staging. Extracting raw PII to staging and masking afterward turns staging into a full sensitive replica needing matching controls. Evaluate risk upfront.

### 17.3. Crosswalk tables are sensitive assets

Tokenization crosswalks enable re-identification; protect keys, role grants, rotation, backups, retention, and recipients. Never log lookup mappings or copy them to CI artifacts.

### 17.4. Validate masking with synthetic sentinels

Seed fake emails/phones/secrets and assert field omission/masking across actual roles and sinks. Never use real customer records merely to "see if masking worked".

### 17.5. Never auto-downgrade classifications

Hashes, pseudonyms, and embeddings do not default to `PUBLIC`; assess linkability/inference and obtain approvals before downgrading. Targets/BI/RAG inherit classification from lineage and transformation proof, never column names.

## 18. Logs, metrics, traces, and migration evidence

### 18.1. Pipeline debugging routinely generates excess copies

Enabling raw SQL dumps, failed CSV prints, HTTP request/response logs, tokens, exception payloads, and trace baggage during outages ships customer data into central logging/APM and third-party sinks.

### 18.2. Safe logging contract

Emit:
- `jobRef`, `batchRef`, `migrationPlanVersion`.
- Sanitized source/target system codes.
- Phase, outcome, `reasonCode`.
- Processed/rejected/held row counts.
- `schemaVersion`/`sourceVersion`, checksum method ref.
- `policyRef`, `approvalRef`, safe `verificationRef`.
- Timings/latencies, retry counts.
- **Zero raw payloads, emails, phones, secrets, or full URLs.**

### 18.3. High-cardinality metric label leaks

Never tag Prometheus metrics with `customerRef`, external tenant IDs, exact file paths, tokens, or SQL literals. Use bounded enums: **`phase`, `sink_type`, `result`, `environment`, `classification_tier_code`**. Keep exact safe refs in permissioned case stores.

### 18.4. Evidence goes beyond job exit status `SUCCESS`

A job moving 1 million rows cleanly may still leave target privileges wider than the source. Audits require **effective-access checks, deny tests, temporary credential revocation, copy disposition, and explicit unknowns**.

### 18.5. Logs carry dedicated retention

Migration logs and CI screenshots often hold linkable internal refs; inventory, restrict, and expire them post-cutover. Upon leaks, clean up copies and rotate keys per risk without wiping logs protected by audit holds.

## 19. Encryption, secrets, and key management across environments

### 19.1. Decryption during transformation

Transformers sometimes decrypt under source keys and re-encrypt under target keys. Scoped workloads receive strictly key-specific **decrypt-source / encrypt-target** permissions, never broad KMS admin/`RotateKey`/`DeleteKey`.

### 19.2. Separate privilege groups

- **Data read**: reads authorized encrypted/plaintext records.
- **KMS Decrypt/Encrypt**: cryptographic calls on named keys.
- **Key administration**: manages policies, rotation, deletion.
- **Secrets retrieval**: fetches workload credentials.
- **Storage IAM**: accesses objects/tables/topics.
- **Network access**: reaches endpoints.

Never bundle all six onto one wildcard principal.

### 19.3. Key rotation and cutover

Rotating keys requires backward compatibility plans, re-encryption, authorized dual-read windows, and key retirement schedules. Never destroy source keys before validating backup/DR recoverability and legal holds.

### 19.4. Keep secrets out of IaC state and logs

Terraform state, plan diffs, and build logs readily capture plaintext secrets. Use provider-native secret references with tight state access/retention—never commit keys to Git, consoles, or ticket attachments.

### 19.5. Cryptographic erasure is conditional

Destroying keys renders ciphertext unreadable **only if** no key copies, backups, or plaintext clones linger and the threat model holds—never claim universal erasure without proof. Destroying keys recklessly can wreck backups or legal holds.

## 20. Cross-region, SaaS, and third-party migration access

### 20.1. Shifting regions shifts data flows

Moving object stores from Region A to B changes jurisdiction, recipient access, logging, and backups. Obtain Data Owner/Privacy/Legal/Security approvals per policy instead of merely editing endpoints.

### 20.2. Managed migration providers act as processors

Managed DMS/ETL/CDP SaaS tools inspect sources, hold temporary copies, keep query logs, and invoke subprocessors. Access contracts must settle **data categories, regions, retention, confidentiality, deletion/return, incidents, audit evidence, and exit plans**.

### 20.3. Federated identity does not eliminate vendor risk

OIDC federation replaces static keys yet still grants provider workloads data visibility. Restrict token `aud`/`iss`, session policies, egress/storage permissions, allowed tenant cohorts, and expiry.

### 20.4. Vendor support access

Never grant vendor support standing admin accounts "just in case jobs break". Use supervised case-scoped access, tight maintenance windows, least privilege, session logs, and immediate revocation post-case.

### 20.5. State vendor evidence limitations clearly

HTTP 200 from a vendor deletion endpoint does not verify backup erasure. Track **`REQUEST_ACKNOWLEDGED`, `VERIFIED_FOR_SCOPE`, `RETENTION_PENDING`, `UNKNOWN`** with owners per contractual mechanism.

## 21. PostgreSQL: scoping `SELECT`/`WRITE` privileges in migration

Examples below use **synthetic schemas/tenants**—never run them against production. They illustrate **approved manifests + restricted projections + conditional target mutations**. RLS never substitutes for app authorization, and table-owner/`BYPASSRLS` nuances apply—verify real engine permissions prior to deployment.

### 21.1. Synthetic source

~~~sql
CREATE SCHEMA IF NOT EXISTS migration_demo;

CREATE TABLE migration_demo.source_bookings (
    tenant_ref TEXT NOT NULL,
    booking_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    status_code TEXT NOT NULL,
    contact_email TEXT,
    support_notes TEXT,
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_ref, booking_ref)
);

CREATE TABLE migration_demo.approved_tenant_scope (
    migration_plan_ref TEXT NOT NULL,
    tenant_ref TEXT NOT NULL,
    approved_by_ref TEXT NOT NULL,
    valid_until TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (migration_plan_ref, tenant_ref)
);

INSERT INTO migration_demo.source_bookings
    (tenant_ref, booking_ref, source_version, lifecycle_state,
     status_code, contact_email, support_notes, updated_at)
VALUES
    ('tenant-test-a','booking-017',19,'ACTIVE',
     'CLOSED','synthetic-a@example.invalid','fake-note-a',
     '2026-11-30T00:00:00Z'),
    ('tenant-test-b','booking-022',20,'ACTIVE',
     'CLOSED','synthetic-b@example.invalid','fake-note-b',
     '2026-11-30T00:00:00Z');

INSERT INTO migration_demo.approved_tenant_scope
    (migration_plan_ref, tenant_ref, approved_by_ref, valid_until)
VALUES
    ('plan-demo-v1','tenant-test-a','test-data-owner',
     '2026-12-01T00:00:00Z');
~~~

### 21.2. Avoid letting extractors run `SELECT *`

A **projection** fetching strictly needed fields for the new service:

~~~sql
SELECT
    b.tenant_ref,
    b.booking_ref,
    b.source_version,
    b.status_code
FROM migration_demo.source_bookings AS b
JOIN migration_demo.approved_tenant_scope AS s
  ON s.tenant_ref = b.tenant_ref
WHERE s.migration_plan_ref = :approved_plan_ref
  AND s.valid_until > :trusted_now
  AND b.lifecycle_state = 'ACTIVE';
~~~

This query illustrates **business filtering**, not full enforcement: if the extractor holds raw `SELECT` on `source_bookings`, it can omit the `JOIN`. In production, block base-table privileges and expose a **trusted extraction API or restricted view with immutable scope**, verifying real role behavior instead of assuming scripts keep the `WHERE` clause.

### 21.3. Conceptual least-privilege grants

~~~sql
-- Role names must follow approved role administration.
CREATE ROLE migration_demo_extract NOLOGIN;
CREATE ROLE migration_demo_load NOLOGIN;

-- Do not demonstrate granting raw source tables to the extract role.
-- Prefer a reviewed protected extraction interface.
GRANT USAGE ON SCHEMA migration_demo
TO migration_demo_extract;

-- Access to source tables/manifests must be enforced
-- via a reviewed security boundary, not by this demo query.
~~~

A `NOLOGIN` role is just a group role; execution requires login principals granted under change control with dedicated connection/source bounds and time-bound revocation. The snippet intentionally omits runnable ETL access so it cannot pass off pseudo-secure SQL.

### 21.4. RLS and table ownership

~~~sql
ALTER TABLE migration_demo.source_bookings
ENABLE ROW LEVEL SECURITY;

ALTER TABLE migration_demo.source_bookings
FORCE ROW LEVEL SECURITY;
~~~

**`ENABLE`/`FORCE` alone is insufficient**: add `USING`/`WITH CHECK` policies and trusted tenant contexts; `BYPASSRLS`/superusers behave specially, and `FORCE` still requires reviewing table-owner semantics. Client-set session variables do not secure arbitrary SQL sessions. Design DB roles/RLS together with the application trust boundary.

### 21.5. Illustrative SQL policy on synthetic target table

Target mutations enforce exact `tenantRef`, `sourceVersion`, and lifecycle state:

~~~sql
CREATE TABLE migration_demo.target_bookings (
    tenant_ref TEXT NOT NULL,
    booking_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    status_code TEXT NOT NULL,
    PRIMARY KEY (tenant_ref, booking_ref)
);

-- Business rule: a replay at old sourceVersion must not win.
UPDATE migration_demo.target_bookings
SET
    status_code = :new_status,
    source_version = :new_source_version
WHERE tenant_ref = :approved_tenant_ref
  AND booking_ref = :approved_booking_ref
  AND source_version < :new_source_version
  AND lifecycle_state = 'ACTIVE';
~~~

This `UPDATE` is **one guard step**, insufficient by itself for deleted/held/missing records or changing purposes. Production requires authoritative deletion/hold/consent and tenant-mapping checks, safe upsert/CDC ordering, strict table grants, and transactions. Never ship this single statement as a complete access design.

### 21.6. Testing direct bypass attempts

Using actual migration login roles inside isolated PostgreSQL:
- Direct raw-table `SELECT` must be denied unless explicitly approved.
- Queries against restricted projections return strictly approved tenants/fields.
- Queries targeting out-of-manifest Tenant B return zero unauthorized rows.
- Probe `SELECT` across views, functions, replicas, materialized views, and sibling schemas.
- Probe `SET ROLE`, inherited memberships, DB owner, and `BYPASSRLS`.
- Probe out-of-manifest `INSERT`/`UPDATE`, `ALTER TABLE`, `DROP`, and `GRANT`.
- Probe wrong versions/holds/deletions and stale replays.
- Revoke roles and test both new connections and long-lived sessions per engine semantics.

### 21.7. Positive controls prevent false `PASS`

If Tenant B `SELECT` returns zero rows solely because fixtures were never seeded, isolation remains unproven. Seed synthetic Tenants A and B, confirm existence via an authorized test verifier, then run migration-role `DENY` checks—never dump raw rows in reports.

## 22. Object storage, file grants, and object versions

Migrations rely heavily on object stores for snapshots, CSVs, Parquet files, PDFs, and backups. Audit API rights across **`List`, `Get`, `Put`, `Delete`, `Versions`, `Replication`, `KMS`, and `Signed URLs`**, never merely the bucket's public flag.

### 22.1. Conditional prefix isolation

Separating prefixes by `migrationPlanRef`/tenant organizes objects yet fails to enforce isolation if bucket policies grant wildcard `GetObject` or `ListAllBucket`. Bind IAM policies strictly to exact resources/actions, approved buckets/regions, and KMS keys—then test effective privileges.

### 22.2. Versioned objects post-delete

Deleting a current object merely writes a delete marker while prior versions persist. Current `404` never guarantees all versions/replicas vanished. Inventories track version states alongside retention/hold policies.

### 22.3. Signed URLs

Presigned URLs carry expiry windows yet allow downloads if leaked while live. Keep URLs out of logs, enforce tight TTLs/scopes/access policies, and verify provider-specific signer-revocation behavior instead of assuming URLs invalidate instantly.

### 22.4. Incomplete multipart uploads

Aborted uploads leave unmerged parts/temp bytes; lifecycle rules must purge incomplete transfers per provider semantics. Successful end-of-job cleanup on the final key never proves orphaned parts disappeared.

### 22.5. Synthetic buckets for testing

Create objects holding fake markers and verify allowed/denied roles across read/write/list/versions—never run destructive tests against live production backups or Object Lock assets under legal holds.

## 23. Message queues, CDC, and event-history access

### 23.1. CDC grants access to historical state

Change streams carry **before-images/after-images**, deprecated columns, delete markers, linkable primary keys, and raw payloads. Migration readers accessing CDC require the same classification/purpose safeguards as the source DB.

### 23.2. Kafka ACLs do not replace field authorization

A consumer permitted to read a topic typically reads all message keys/values/headers including PII even when needing only status. Enforce producer-side field minimization, topic-level encryption/ACLs matching data class, and consumer purpose verification.

### 23.3. Retries/DLQs carry independent retention

Messages failing in main topics land in DLQs where broker configs often keep them longer. Migration access inventories span **main, retry, dead-letter, mirrors, consumers, schema registries, and ops UIs**. Never equate Kafka offset commits or RabbitMQ `ACK`s with physical erasure.

### 23.4. Post-cutover replay

Stale event v19 must never overwrite current target v22 or resurrect deleted/restricted records. Enforce authoritative `sourceVersion`/deletion ledgers, idempotency, and sink guards. **At-least-once delivery** spawns duplicates—test duplicate, delayed, and out-of-order streams.

### 23.5. Cloud-managed queue privileges

SQS, RabbitMQ, and Kafka enforce distinct IAM/ACL models. Never claim one generic policy template covers all brokers. Inspect exact actions: read/receive, ack/delete, purge queue, topic create/delete, redrive, DLQ browse, credentials, and config management.

## 24. Backups, restores, and rollback access

### 24.1. Backup readers can bypass business masking

Source DB backups preserve raw PII even when user APIs serve masked data. DR operators need restore capabilities without arbitrary permission to browse raw contents lacking case justification. Separate **backup administration, restore execution, and decrypted data access**.

### 24.2. Rollbacks can resurrect relaxed permissions

Failing back from target to legacy can reopen retired roles/groups, let brokers replay stale events, and surface backups holding deleted rows. Rollback workflows must re-run authz/retention/deletion checks prior to routing user traffic.

### 24.3. Pre-reopen gate

~~~mermaid
sequenceDiagram
    participant O as Rollback/DR operator
    participant B as Backup/legacy source
    participant I as Isolated target
    participant L as Current lifecycle authority
    participant P as Policy verifier
    participant U as Business users

    O->>B: Request scoped approved restore
    B->>I: Restore in isolated environment
    O->>L: Fetch current deletion/hold/consent ledger
    L-->>O: Trusted current versions and restrictions
    O->>I: Reconcile stale records, roles and permissions
    P->>I: Execute synthetic tenant/field/purpose tests
    P->>P: Verify no privilege expansion or stale use
    alt PASS for authorized scope
        P->>U: Controlled reopen
    else FAIL or UNKNOWN
        P-->>O: Keep isolated, escalate
    end
~~~

### 24.4. Backup retention differs from temporary staging

Backups held under approved DR duties are not scratch files for ad-hoc deletion. After source deletions, backups persist per policy—enforce restore suppression, tight access, and independent expiry rather than promising per-record physical erasure inside immutable archives.

### 24.5. Rollback grace periods are not permanent grants

Privileged rollback credentials stay dormant/short-lived and require activation approval. Upon rollback window closure, revoke IAM roles, active sessions, temporary URLs, CI secrets, and legacy network routes.

## 25. Cloud IAM and Infrastructure-as-Code for migration

### 25.1. Review four IAM dimensions together

- **Principal:** service, human, vendor, break-glass.
- **Action:** data read/write, schema admin, secret decrypt, network management.
- **Resource:** exact DB schema/table/view, bucket/prefix/version, KMS key, queue topic.
- **Condition:** environment, region, tenant scope (when reliably enforced), MFA/federation, time bounds, principal tags, approved destinations.

### 25.2. Wildcards in policies signal review

`Resource="*"` or `action="*"` fits rare system needs yet never belongs on migration data planes merely for convenience. Audit effective permissions, trust policies, permission boundaries, inherited grants, and explicit denies—keep admin wildcard examples out of exercises.

### 25.3. IaC approvals

Migration IAM roles, network rules, storage ACLs, KMS grants, and lifecycle policies require code review, **`plan` diffs**, `approvalRef`, deployment windows, and rollback paths. Never click together manual IAM roles and forget them—desired-state tracking and drift checks belong in Definition of Done.

### 25.4. Cross-account trusts and federation

Cross-account role assumptions create access paths invisible inside single-account policies. Audit trust principals, external IDs, audiences, role chaining, revocation mechanics, and cross-region transfers.

### 25.5. Identity hygiene after migration

Never repurpose privileged migration roles for scheduled production analytics or debugging. Transition steady-state tasks onto dedicated least-privilege service roles and delete/disable migration identities once safe per approvals.

## 26. YAML: migration access policy contract

This is an **educational policy model**, not native AWS/GCP/Azure IAM, PostgreSQL, Terraform, Kafka, or Spring Security syntax. Synthetic role names, scopes, and windows must be enforced and tested by concrete implementation.

~~~yaml
policy_id: MIGRATION_ACCESS_EXAMPLE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Migration
topic: Migration access
version: 1
state: APPROVED_TEST_EXAMPLE

governance:
  migration_lead_ref: team/migration
  data_owner_ref: team/booking-data
  security_approver_ref: team/security
  privacy_records_reviewer_ref: team/privacy-records
  technical_custodian_ref: team/platform
  independent_verifier_ref: team/quality-assurance
  change_request_ref: CR_SYNTHETIC_MIGRATION_017
  self_approval: DENY
  unknown_policy_or_scope: REVIEW_AND_RESTRICT

authority:
  classification_registry_ref: DATA_CLASSES_V4
  purpose_registry_ref: APPROVED_PURPOSES_V3
  data_inventory_ref: CANONICAL_DATA_MAP_V5
  tenant_mapping_ref: APPROVED_TENANT_MAP_V3
  lineage_ref: SOURCE_TO_TARGET_DATA_FLOW_V3
  retention_schedule_ref: RECORD_LIFECYCLE_POLICIES_V4
  legal_hold_registry_ref: CURRENT_HOLD_DECISIONS_V2
  deletion_ledger_ref: CURRENT_DATA_DELETION_V3

environment:
  source: SYNTHETIC_POSTGRES_LEGACY
  target: SYNTHETIC_POSTGRES_NEW
  permitted_regions:
    - TEST_REGION_A
  permitted_tenants:
    - tenant-test-a
  destination_egress_policy: APPROVED_ONLY
  data_transfer_contract_ref: TEST_DATA_TRANSFER_V2

allowed_fields:
  - booking_ref
  - tenant_ref
  - source_version
  - status_code
omitted_fields:
  - contact_email
  - support_notes
  - payment_secret
source_expected_classification: CUSTOMER_PERSONAL
approved_processing_purpose: BOOKING_SERVICE_MIGRATION

identities:
  - actor_ref: workload/migration-extractor
    allowed_phases:
      - SNAPSHOT_EXTRACT
      - VALIDATE_SOURCE
    allowed_operations:
      - SCOPED_READ
    resource_set: APPROVED_SOURCE_PROJECTION
    broad_admin: false
    shared_human_credentials: false
    short_lived_identity: true
  - actor_ref: workload/migration-loader
    allowed_phases:
      - TARGET_LOAD
      - CDC_APPLY
    allowed_operations:
      - SCOPED_TARGET_WRITE
    resource_set: APPROVED_TARGET_TABLES
    broad_admin: false
    shared_human_credentials: false
    short_lived_identity: true
  - actor_ref: role/migration-validator
    allowed_phases:
      - VALIDATE
    allowed_operations:
      - SCOPED_AGGREGATE_READ
      - SYNTHETIC_PROBE
    resource_set: APPROVED_TEST_AND_AGGREGATES
    broad_admin: false
    shared_human_credentials: false
    short_lived_identity: true

access_lifecycle:
  require_approval_before_grant: true
  require_exact_scope_version: true
  require_expiry_and_revocation_evidence: true
  require_active_session_check: true
  require_jit_for_privileged_roles: true
  disallow_default_wildcard_admin: true
  verify_database_inherited_roles: true
  verify_storage_versions_and_kms: true
  keep_rollback_privileges_dormant: true

data_protection:
  tenant_isolation: ENFORCED_AND_TESTED
  restricted_field_projection: true
  source_target_authorization_parity: TEST_AGAINST_APPROVED_POLICY
  avoid_raw_pii_in_staging: true
  staging_classification_required: true
  staging_retention_policy_ref: TEST_STAGING_DISPOSAL_V1
  log_raw_payloads: false
  migration_audit_metadata_only: true
  protect_ci_artifacts: true
  approved_external_recipients_only: true
  record_classification_lineage: true

cutover:
  require_reconciled_snapshot: true
  require_no_critical_access_expansion: true
  require_tenant_and_field_negative_tests: true
  require_no_stale_deleted_record_reappearance: true
  require_current_hold_and_purpose_checks: true
  require_rollback_with_current_policy_gate: true
  require_approval_for_cutover: true
  require_post_cutover_revoke_check: true
  no_global_erasure_claim_from_source_cleanup: true

evidence:
  policy_spec_version_required: true
  record_per_actor_and_sink_outcome: true
  require_source_target_access_diff: true
  allow_states:
    - PASS_FOR_TESTED_SCOPE
    - BLOCKED
    - REVIEW_REQUIRED
    - PARTIAL
    - UNKNOWN
  no_personal_data_in_metrics_labels: true
  missing_sensor: UNKNOWN_NOT_PASS
  safe_evidence_store_ref: RESTRICTED_MIGRATION_EVIDENCE_V2

review_triggers:
  - NEW_FIELD_OR_DATA_CLASS
  - NEW_TENANT_OR_MAPPING_RULE
  - NEW_REGION_OR_VENDOR
  - NEW_CDC_CONSUMER_OR_DLQ
  - NEW_BACKUP_OR_RESTORE_PATH
  - IAM_ROLE_OR_IDP_GROUP_CHANGE
  - PURPOSE_RETENTION_HOLD_CHANGE
  - UNEXPECTED_PRIVILEGE_OR_DATA_ACCESS
~~~

### 26.1. Configuration does not replace real controls

`tenant_isolation: ENFORCED_AND_TESTED` in YAML is intent; if a source role holds `BYPASSRLS` or the target API skips tenant filters, production breaks. Test real identities directly across data paths.

### 26.2. Time windows belong in approval/identity lifecycles

Never hardcode 4 hours for every migration. Resolve real `startAt`/`expiresAt` from approved change windows and credential-provider mechanics rather than unbounded defaults.

### 26.3. Policy should fail closed for destructive operations

If hold/deletion ledgers or source mappings become unreachable, never load/delete sensitive records using stale cached guesses. Assign incident owners and safe escalation paths so workflows never stall forever either.

## 27. JSON: migration access approval and evidence

An accurate report states **actors, scope, policies, permitted/denied actions, and unverified copies** rather than merely "100% rows migrated".

~~~json
{
  "reportRef": "migration-access-demo-017",
  "environment": "isolated-integration",
  "migrationPlanVersion": 3,
  "policyRef": "MIGRATION_ACCESS_EXAMPLE_V1",
  "sourceSnapshotRef": "synthetic-booking-snapshot-014",
  "targetSchemaVersion": 8,
  "asOf": "2026-11-30T09:00:00Z",
  "approvedTenantScope": "TEST_TENANT_A_ONLY",
  "dataFields": [
    "booking_ref",
    "tenant_ref",
    "source_version",
    "status_code"
  ],
  "grantChecks": [
    {
      "actor": "migration-extractor",
      "resource": "approved-source-projection",
      "operation": "SCOPED_READ",
      "observed": "ALLOW"
    },
    {
      "actor": "migration-extractor",
      "resource": "source-raw-table",
      "operation": "UNRESTRICTED_SELECT",
      "observed": "DENY"
    },
    {
      "actor": "migration-loader",
      "resource": "unapproved-target-schema",
      "operation": "ALTER",
      "observed": "DENY"
    }
  ],
  "applicationAccessChecks": {
    "tenantAOwnRecord": "ALLOW_WITH_MASK",
    "tenantBRecordFromTenantA": "DENY",
    "unapprovedBulkExport": "DENY"
  },
  "temporaryPrivilegeRevocation": "PASS_FOR_NEW_TEST_SESSION",
  "activeSessions": "REVIEW_REQUIRED",
  "stagingCopies": "VERIFIED_REMOVED_FOR_TEST_SCOPE",
  "oldObjectVersions": "NOT_ASSESSED",
  "backupAndVendorCopies": "UNKNOWN",
  "rollbackRestoration": "PASS_FOR_ISOLATED_POLICY_GATE",
  "overall": "PARTIAL_WITH_LIMITATIONS",
  "rawPersonalValuesIncluded": false,
  "limitations": [
    "No production IAM or customer data access tested",
    "No claim that all historical copies were physically erased",
    "Active-session semantics need separate provider-specific verification"
  ]
}
~~~

### 27.1. Report outcomes per role/sink without conflating

Identity provider revocation, DB session closure, staging object disposal, and vendor copy states behave independently. A blanket `migration_access_cleaned=true` boolean fails if active sessions or signed URLs remain unchecked.

### 27.2. Audit metadata is also sensitive

`PlanRef`, source paths, tenant cohorts, and safe `recordRefs` expose topology. Protect evidence stores with strict access/retention—never publish open dashboard URLs or production KMS keys.

### 27.3. Overall `PARTIAL` is often the honest outcome

When DB checks `PASS` while vendor backups, old object versions, or production role mappings stay unverified, report `PARTIAL` rather than forcing completion status.

## 28. Pseudocode: access authorization and revocation workflow

~~~text
planMigrationAccess(changeRequest):
    requireApprovedMigrationBusinessPurpose(changeRequest)
    assets = inventory.requireCurrentScopedAssets(changeRequest)
    validateClassificationAndRecipients(assets)
    holdAndLifecyclePolicy = requireCurrentRetentionHoldPolicy(assets)
    actorMatrix = buildPhaseBoundedRoleActions(assets)
    rejectUnknownDataClassesAndUnapprovedFieldCopies()
    requireIndependentDataSecurityApprovals(actorMatrix)
    return VersionedAccessManifest(actorMatrix, changeRequest)

activateMigrationIdentity(request):
    verifyHumanOrWorkloadIdentity()
    verifyExactPlanVersionAndApprovedChangeWindow()
    verifyScopeOperationTenantPurposeAndDataClass()
    verifyNoSelfApprovalOrForbiddenWildcard()
    issueShortLivedScopedCredentials()
    recordSafeGrantReceipt()
    return ACTIVATED_FOR_SCOPE

authorizeExtract(request):
    requireAttestedWorkloadAndCurrentManifest()
    requireTrustedTenantScope()
    requireFieldAllowlistAndApprovedPurpose()
    rejectDataUnderDisallowedProcessingState()
    enforceSourceProjectionAndActualDatabaseRole()
    auditSafeMetadataOnly()
    return SCOPED_DATA_STREAM

authorizeTargetWrite(request):
    requireCurrentDataClassPurposeTenantMap()
    requireSourceVersionAndCurrentLifecycleLedger()
    rejectStaleReplaysAndCrossTenantWrites()
    applyIdempotentGuardedWriteToApprovedTarget()
    auditSafeMetadataOnly()

verifyCutover():
    compareExpectedAuthorizationDecisionsAgainstTarget()
    executePositiveAndNegativeTenantFieldPurposeProbes()
    verifyTemporaryStagingLogAndCredentialInventory()
    requireCurrentHoldDeletionAndRestoreGuards()
    if criticalPrivilegeExpansion or discoveryBlindSpot:
        return BLOCK_OR_REVIEW
    return APPROVE_FOR_TESTED_SCOPE_WITH_LIMITATIONS

deactivateMigrationIdentity(plan):
    revokeGrantsTokensAndNetworkRoutesByProviderMechanism()
    terminateOrWaitForActiveSessionsAsPolicyRequires()
    verifyFreshSessionDeniesFormerOperations()
    reconcileTemporaryFilesObjectsVersionsAndSecrets()
    markUnknownVendorBackupCopiesForOwnerReview()
    emitScopedRevocationEvidenceAndRemainingRisks()
~~~

### 28.1. Pseudocode is a contract, not a security library

A helper named `requireTrustedTenantScope` provides zero security if callers pass unverified tenant headers. Enforce trusted identity claims, genuine DB/storage/broker policies, and independent testing.

### 28.2. Never turn actor identity strings into authority

Passing a `planRef` inside a request does not prove approval. Policy engines must check signatures/versions/approval authority and exact scope—not plain string matching.

### 28.3. Final access reviews must check live sessions

Deleting a catalog grant may leave active DB connections and issued tokens running; workflows must understand provider/session mechanics and log pending risks wherever unverified.

### 28.4. Unknown purposes/holds never fail open to `ALLOW`

Missing current lifecycle authority triggers `REVIEW`/`RESTRICT` per policy rather than letting migrations proceed against stale state just to hold cutover dates.

## 29. Java: policy evaluator with `Clock` and exact scopes

This Java 17+ snippet is a **pure access-decision core for synthetic migrations**. It does not replace DB/IAM enforcement, OIDC token validation, or legal authority. Real systems pair it with authentic principals, effective grants, and data-plane deny tests.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum MigrationOperation {
    READ_APPROVED_SOURCE,
    WRITE_APPROVED_TARGET,
    VERIFY_APPROVED_AGGREGATES,
    BULK_EXPORT,
    ALTER_SECURITY_POLICY
}

enum AccessVerdict {
    ALLOW,
    DENY,
    REVIEW_MISSING_CONTEXT
}

record MigrationGrant(
        String principalRef,
        String planVersion,
        String purposeRef,
        Set<String> allowedTenantRefs,
        Set<String> allowedFieldCodes,
        Set<MigrationOperation> operations,
        Instant validFrom,
        Instant expiresAt,
        boolean independentlyApproved) {

    MigrationGrant {
        Objects.requireNonNull(allowedTenantRefs);
        Objects.requireNonNull(allowedFieldCodes);
        Objects.requireNonNull(operations);
        allowedTenantRefs = Set.copyOf(allowedTenantRefs);
        allowedFieldCodes = Set.copyOf(allowedFieldCodes);
        operations = Set.copyOf(operations);
    }
}

record MigrationAccessRequest(
        String principalRef,
        String planVersion,
        String purposeRef,
        String tenantRef,
        MigrationOperation operation,
        Set<String> requestedFields) {}

final class MigrationAccessEvaluator {
    private final Clock clock;

    MigrationAccessEvaluator(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    AccessVerdict decide(
            MigrationGrant grant,
            MigrationAccessRequest request) {

        if (grant == null || request == null
                || grant.principalRef() == null
                || grant.planVersion() == null
                || grant.purposeRef() == null
                || grant.validFrom() == null
                || grant.expiresAt() == null
                || request.principalRef() == null
                || request.planVersion() == null
                || request.purposeRef() == null
                || request.tenantRef() == null
                || request.operation() == null
                || request.requestedFields() == null) {
            return AccessVerdict.REVIEW_MISSING_CONTEXT;
        }

        Instant now = clock.instant();
        if (!grant.independentlyApproved()
                || !now.isBefore(grant.expiresAt())
                || now.isBefore(grant.validFrom())
                || !grant.principalRef().equals(request.principalRef())
                || !grant.planVersion().equals(request.planVersion())
                || !grant.purposeRef().equals(request.purposeRef())
                || !grant.allowedTenantRefs().contains(request.tenantRef())
                || !grant.operations().contains(request.operation())
                || !grant.allowedFieldCodes()
                    .containsAll(request.requestedFields())) {
            return AccessVerdict.DENY;
        }

        return AccessVerdict.ALLOW;
    }
}
~~~

### 29.1. Identities cannot be "verified" via string equality

`principalRef` here is merely a domain string. Production resolves identities from verified authentication/attestation (OIDC/JWT/mTLS/sessions), verifying issuer, audience, signatures, expiry, bound workload identity, and resource context. Never let clients self-declare `principalRef`.

### 29.2. Exact scopes and field allowlists

If the grant lists `booking_ref`/`status_code`, requesting `support_notes` must `DENY`. Out-of-manifest `tenant-b` must `DENY`. Unapproved `MARKETING` purpose must `DENY`.

### 29.3. Half-open window boundaries `[validFrom, expiresAt)`

The example permits access at `validFrom` and denies exactly at `expiresAt`. Real policies align semantics with provider token/session TTLs; pure evaluators validate app-layer gates without proving IAM/DB session termination.

### 29.4. Never let app evaluator decisions override broken DB permissions

Evaluating `ALLOW` while the DB role runs `SELECT *` breaks data-plane least privilege. Evaluating `DENY` while ETL holds direct DB credentials bypassing the service still leaks data. Test both app gates and effective resource permissions.

### 29.5. Immutable scopes are necessary yet insufficient

`Set.copyOf` guards against accidental mutation without verifying manifest signatures, approvals, classifications, holds, or tenant maps. Production evaluators need authoritative policy stores bound to exact request versions.

## 30. JUnit 5: verifying `ALLOW` and `DENY` with fake `Clock`

Illustrative tests using synthetic identities/tenants without production tokens or customer rows.

~~~java
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MigrationAccessEvaluatorTest {

    private static final Instant START =
            Instant.parse("2026-11-30T00:00:00Z");

    private static final Instant END =
            Instant.parse("2026-12-01T00:00:00Z");

    private MigrationGrant grant() {
        return new MigrationGrant(
                "workload/migration-extractor",
                "plan-demo-v1",
                "BOOKING_MIGRATION",
                Set.of("tenant-test-a"),
                Set.of("booking_ref", "status_code"),
                Set.of(MigrationOperation.READ_APPROVED_SOURCE),
                START,
                END,
                true);
    }

    private MigrationAccessRequest request(
            String tenant,
            Set<String> fields,
            MigrationOperation operation,
            String purpose) {
        return new MigrationAccessRequest(
                "workload/migration-extractor",
                "plan-demo-v1",
                purpose,
                tenant,
                operation,
                fields);
    }

    private AccessVerdict at(
            Instant now,
            MigrationAccessRequest request) {
        return new MigrationAccessEvaluator(
                Clock.fixed(now, ZoneOffset.UTC))
                .decide(grant(), request);
    }

    @Test
    void approvedSourceReadIsAllowedDuringWindow() {
        assertEquals(
                AccessVerdict.ALLOW,
                at(START, request(
                        "tenant-test-a",
                        Set.of("booking_ref", "status_code"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void beforeGrantWindowIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(START.minusNanos(1), request(
                        "tenant-test-a",
                        Set.of("booking_ref"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void exactlyAtExpiryIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(END, request(
                        "tenant-test-a",
                        Set.of("booking_ref"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void crossTenantReadIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(START.plusSeconds(1), request(
                        "tenant-test-b",
                        Set.of("booking_ref"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void unapprovedFieldIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(START.plusSeconds(1), request(
                        "tenant-test-a",
                        Set.of("booking_ref", "support_notes"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void dangerousActionIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(START.plusSeconds(1), request(
                        "tenant-test-a",
                        Set.of(),
                        MigrationOperation.ALTER_SECURITY_POLICY,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void wrongPurposeIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(START.plusSeconds(1), request(
                        "tenant-test-a",
                        Set.of("booking_ref"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "MARKETING_EXPORT")));
    }

    @Test
    void missingRequestContextNeedsReview() {
        assertEquals(
                AccessVerdict.REVIEW_MISSING_CONTEXT,
                new MigrationAccessEvaluator(
                        Clock.fixed(START, ZoneOffset.UTC))
                    .decide(grant(), null));
    }
}
~~~

### 30.1. `DENY` tests fail significance when fixtures are absent

When an endpoint returns 404 for Tenant B, include a positive control proving synthetic Record B genuinely exists and an authorized Tenant B verifier reads it. Otherwise "cross-tenant denied" can turn green simply because data was missing.

### 30.2. App unit tests do not prove IAM revocation

Even once `Clock.END` returns `DENY`, pre-existing tokens or direct DB/storage connections may keep reading. Execute real integration checks against role revocation and provider session expiry.

### 30.3. Keep production grants out of test fixtures

Sample code uses a synthetic allowlist of 1 tenant and 2 fields. Production manifests stem from Data Owners and policy authorities, versioned strictly—never built from user input.

## 31. Spring Security: API, service, and data-plane boundaries

### 31.1. Three coexisting layers

1. **API authentication:** Validates workload identity/user sessions, issuers, audiences, and expiry.
2. **Business/migration authorization:** Enforces actor, plan, tenant, phase, operation, fields, purpose, approvals, and time windows.
3. **Resource enforcement:** SQL views/RLS/grants, object IAM/KMS, broker ACLs, egress policies, and target write guards.

Never slap `@PreAuthorize("hasRole('MIGRATION')")` on controllers and omit data-plane checks—overbroad roles and direct DB creds bypass controllers cleanly.

### 31.2. Service-boundary skeleton

~~~java
@Service
public final class ApprovedMigrationService {

    private final TrustedMigrationIdentity identities;
    private final CurrentMigrationAccessPolicy accessPolicy;
    private final AuthorizedSourceExtractor extractor;
    private final SafeMigrationAudit audit;

    public ApprovedMigrationService(
            TrustedMigrationIdentity identities,
            CurrentMigrationAccessPolicy accessPolicy,
            AuthorizedSourceExtractor extractor,
            SafeMigrationAudit audit) {
        this.identities = identities;
        this.accessPolicy = accessPolicy;
        this.extractor = extractor;
        this.audit = audit;
    }

    public ScopedMigrationResult extract(
            AuthenticatedWorkloadContext context,
            ApprovedMigrationRequest request) {

        MigrationPrincipal principal =
                identities.requireTrustedWorkload(context);

        AccessDecision decision = accessPolicy.requireCurrent(
                principal,
                request.planRef(),
                request.approvedTenantScope(),
                request.purposeRef(),
                request.fieldProjection(),
                MigrationAction.SCOPED_SOURCE_READ);

        if (!decision.allowed()) {
            audit.metadataOnly(
                    request.planRef(), "ACCESS_DENIED");
            throw new AccessDeniedException(
                    "Migration scope not authorized");
        }

        // Extractor must also enforce actual DB/Storage role,
        // view/field projection and tenant constraints.
        ScopedMigrationResult result =
                extractor.readApprovedProjection(
                        decision.authorizedExtractionContract());

        audit.metadataOnly(
                request.planRef(), "SCOPED_SOURCE_READ_EXECUTED");

        return result;
    }
}
~~~

This is an **architectural illustration with undefined interfaces**, not a standalone compiling app. Production implementations must supply trusted principals, exact approval checks, transactions, and safe streaming—storing zero raw result payloads inside audit logs.

### 31.3. Identities must not originate from request bodies

If a JSON body carries `principal=admin`, ignore or validate it against verified auth context—never treat it as proof. Even internal workloads authenticating via mTLS or OIDC federation still require purpose/action/tenant scoping.

### 31.4. Role mapping and method security

When swapping Identity Providers, test Spring Security authorities/claim maps, OAuth scopes, nested groups, disabled accounts, service-to-service hops, and delegated support flows. A valid JWT never authorizes reading every record.

### 31.5. Access `DENY` and exception leaks

Stacktraces must never leak raw rows, SQL literals, PII, or tokens. Return strictly safe reason codes/correlation refs to callers; restricted observability stores may log `policyRef` and actor classes, omitting raw secrets.

## 32. Integration tests: verifying effective permissions pre- and post-cutover

Unit tests in Section 30 verify only core policy math. Integration tests exercise real SQL roles, tenant/field projections, object IAM, broker ACLs, secrets access, and API behavior via synthetic fixtures.

### 32.1. Testcontainers/PostgreSQL

Spin up isolated PostgreSQL matching target version/semantics to verify:
- Login role memberships and default schema privileges.
- Direct raw-table `SELECT`, restricted views/functions, and RLS.
- Tenant A/B positive and negative queries.
- Views with owner privileges / `SECURITY DEFINER` paths.
- Target write field bounds and row-level version guards.
- Missing tenant mappings, duplicate rows, and FK cascades.
- PG precision/transaction races against `sourceVersion` and holds.
- Post-revocation fresh connections vs long-lived sessions.

### 32.2. Object storage integration

Use an isolated object store matching target versioning/ACL semantics to verify `Get`/`List`/`Put`/`Delete`/version APIs, KMS behavior where testable, signed-URL leaks, and staging cleanup. Since emulators can differ from cloud backends, report explicit limitations.

### 32.3. Broker integration

Seed synthetic main/retry/DLQ messages and verify migration-reader ACLs, consumer group isolation, topic-admin `DENY`, payload minimization, stale `sourceVersion` replay suppression, queue persistence, and producer fallbacks. Never infer broker backup erasure from committed offsets/`ACK`s.

### 32.4. End-to-end API parity

Golden synthetic matrix covering:
- Tenant A user views own booking status (`ALLOW`).
- Tenant A user tries viewing Tenant B booking (`DENY`).
- Support agent views masked contact per purpose (`MASK`).
- Marketing principal requests retention-only contact (`DENY`).
- Migration extractor reads approved fields (`ALLOW` within window).
- Migration extractor queries secret column (`DENY`).
- Loader writes approved tenant/status version (`ALLOW`).
- Loader attempts `ALTER` security policy (`DENY`).
- Disabled account or expired grant (`DENY`).
- Rollback restores deleted record pre-reconciliation (`DENY`).

### 32.5. Source behavior is not the sole oracle

If legacy software leaked Tenant B records to Tenant A, target **`DENY`** is an intentional security improvement. Approve golden matrices via Data Owners/Security/Privacy—never blindly replicate legacy bugs.

### 32.6. Tests must not create fresh leaks

Use fake contacts/identifiers, isolated stores, and safe reporting attributes. On ultra-rare exceptions requiring real production data for permission debugging, enforce approved purposes and test-data governance; synthetic data covers policy verification by default.

## 33. Monitoring, KPIs, and alerting for Migration access

Migration dashboards must track **privileged access, scope compliance, identity expiry, copy hygiene, authz parity, and sensor health**—not just migrated row counts.

### 33.1. KPI/SLI set

| Metric | How to measure | Limitations |
|---|---|---|
| Approved access manifest coverage | Active workloads with manifests/owners | Discovery completeness |
| Least-privilege conformity | Effective permissions matching allowed matrix | Provider visibility |
| Temporary grant expiry success | Grants revoked/expired on window | Active sessions/tokens tracked separately |
| Active privileged sessions | Sessions alive past deadline | Demands provider-specific inspection |
| Role mapping parity | Approved golden cases passing | Does not exhaust every user |
| Tenant isolation denial pass | Cross-tenant negative tests denied | Requires seeded positive fixtures |
| Field masking enforcement | Sensitive read paths masked/denied | Depends on classification accuracy |
| Staging copy inventory | Known artifacts carrying owners/policies | Unseen shadow files remain |
| Staging cleanup verification | Disposed copies / eligible per sink | Versions/backups may linger |
| CDC stale replay suppression | Invalid old events dropped | Limited by sensor/sample scope |
| Egress policy conformance | Transfers strictly to approved sinks | Out-of-scope vendor/cloud copies |
| Secrets exposure findings | Credentials spotted in artifacts | Scanner false negatives |
| Missing approval/SoD rate | Requests lacking required sign-off | Governance completeness |
| Unknown copy/permission backlog | Unverified resources/access paths | Missing discovery |
| Critical privilege expansion count | High-risk `ALLOW` vs golden `DENY` | Release gate indicator |
| Authorization drift age | Time open since detected diff | Needs snapshot timestamp |
| Rollback gate test coverage | Approved restore paths validated | Cannot guarantee future incidents |
| Evidence no-PII conformance | Safe audit/metric labels in sampled probes | Sampling bounds |
| Cutover access gate state | Composite status per rule + unknowns | Never one single numeric "safe" score |

### 33.2. Low-cardinality Prometheus metrics

~~~text
migration_access_decisions_total{
  environment="isolated-integration",
  stage="source_extract",
  action_code="scoped_read",
  outcome="allowed"
} 120

migration_access_decisions_total{
  environment="isolated-integration",
  stage="source_extract",
  action_code="unapproved_read",
  outcome="denied"
} 17

migration_temporary_grants{
  environment="isolated-integration",
  grant_state="active"
} 2

migration_copy_disposition{
  environment="isolated-integration",
  sink_type="object_storage",
  state="unknown"
} 1
~~~

Keep raw `tenantRef`, customer emails, object keys, tokens, and session IDs out of metric labels. Stick to bounded enums while holding exact refs inside restricted evidence stores.

### 33.3. PromQL examples

~~~promql
sum by (environment, grant_state) (
  migration_temporary_grants
)
~~~

~~~promql
sum by (environment, stage, action_code) (
  increase(
    migration_access_decisions_total{
      outcome="denied"
    }[15m]
  )
)
~~~

Denied actions often mean policies are blocking bad calls properly—never label every `DENY` a security incident. Conversely, a migration role attempting `ALTER_SECURITY_POLICY` signals high risk; triage via reason codes/severity thresholds.

### 33.4. Detecting sensor failures

Missing telemetry never means zero unauthorized accesses. Watch collector health, expected workloads, last healthy permission scans, snapshot freshness, audit drop rates, and absent source classes. A zero grant count means either successful revocation **or** a dead collector.

### 33.5. Useful alert classes

- Migration admin grant live past window.
- New wildcard permission or `BYPASSRLS` role.
- Approved tenant cohort mismatch.
- Target API role map granting broader access than golden policy.
- Sensitive field arriving outside allowlist.
- Unexpected egress to external region/vendor.
- Public staging exports or unowned copies.
- Secrets appearing in CI/log artifacts.
- Old deleted record replayed post-cutover.
- Restore path opened without current ledger reconciliation.
- Collector offline / incomplete evidence.

### 33.6. Policy-driven thresholds

Never copy arbitrary "5 minutes" or "15 `DENY`s" everywhere. Critical privilege expansion blocks immediately on a single failure; benign expected denies reflect normal regression checks. Set severity from data class, reachability, and purpose context.

## 34. Threat model: easily overlooked migration access paths

| Threat/failure | Root cause | Controls/tests |
|---|---|---|
| Bulk PII extract past approved fields | `SELECT *` role | Restricted projection + direct bypass tests |
| Tenant B data enters Tenant A target | Bad mappings/joins | Tenant manifests and integrity checks |
| Permanent migration admin principal | Missing JIT/revocation | Time-bound grants and independent reviews |
| Shared human operator password | Zero attribution | Individual identities / PAM |
| Group mapping expired yet token stays valid | Session/token semantics | Active session/revocation checks |
| Rollback keeps global superuser | Standing dormant admin | Scoped break-glass activation |
| API role map widens privileges | Legacy → OIDC mismatch | Golden authorization matrix |
| Valid JWT used out of purpose | Unscoped token accepted | ABAC purpose gates |
| View owner bypasses RLS | Security context mismatch | Effective DB role/view tests |
| Inherited `BYPASSRLS` | Privileged parent group | Effective-permission audits |
| Staging CSV public/listable | Broken object IAM | Storage negative access tests |
| S3 current 404 while old versions stay readable | Versioning | Version-aware inventories |
| KMS decrypt-all across source and target | Wildcard key policies | KMS scope reviews |
| Logs spill SQL parameters | Debug/error formatting | Safe-logging scanners/tests |
| CI artifacts keep prod dumps | Test provenance failure | Synthetic fixtures and cleanup |
| Raw snapshot downloaded to laptop | Unmanaged endpoint copy | Controlled transfer enclaves |
| CDC before-image leaks deleted contact | Overbroad topic ACLs | Event minimization, ACLs, replay guards |
| DLQ replay revives erased row | Missing current-state check | `sourceVersion`/deletion ledger |
| Mirror Kafka topic drops ACLs | Cross-cluster defaults | Mirror consumer auth tests |
| Broad SQS/RabbitMQ queue reads | Default IAM or wildcards | Broker-specific exact actions |
| Vendor support admin unrevoked | Perpetual contractor access | Case-scoped expiry/attestation |
| Old cloud region backup stays readable | Hidden replica | Region/copy inventories |
| Restore reintroduces deleted records | Historical snapshot | Pre-reopen reconcile gates |
| Tenant identity read from client header | Untrusted input | Auth claims + DB enforcement |
| Missing target RLS | Data-load tests only | Negative tenant/record tests |
| Post-schema-change field unmasked | New target column | Field-level authz parity |
| One monolithic migration role | Convenience shortcut | Split extractor/loader/verifier |
| Self-signed grant approvals | Missing SoD | Independent policy reviews |
| Executor alters audit evidence | Lacking separation | Immutable independent journals |
| Rule disables DLP "temporarily" | Long-lived exception | Time-bound bypass reviews |
| Bad migration clock source | Expired ACL looks live | Trusted clock/cutoff checks |
| Parent delete cascades across tenants | Loose FK design | Tenant-scoped constraint checks |
| Crosswalk tokens shared broadly | Wrong classification | Crosswalk ACLs/retention |
| AI pipelines ingest raw migrated notes | Purpose creep | RAG/provider egress reviews |
| Vendor receives extra fields beyond contract | Blind exporter | Approved transfer allowlist tests |
| Wrong-role SQL gets 0 rows | False access/erasure pass | Seeded positive fixtures |
| Cleanup job success read as full erasure | Overclaiming | Per-sink evidence/unknowns |
| Discovery scanner offline | Unseen logs/copies | Sensor health gates |
| Post-signoff target IAM drift | Unmonitored changes | Continuous access recertification |
| Unexpiring emergency override | Broken PAM | Break-glass audits and revocation |

### 34.1. Threat model is the acceptance boundary

Testing within a single API does not prove direct DB/IAM accesses are blocked. Map attack paths from actor -> credential -> resource -> copy -> egress, and design allow/deny probes at every trust boundary.

### 34.2. Never use row count as a security metric

Two systems with the same row count where one allows support to read all of tenant B and the other does not carry completely different access risks. Checking permission/field/purpose/tenant and copies is mandatory.

### 34.3. Negative evidence requires sufficient observation rights

HTTP 403/404 can occur because of a wrong user role or a missing fixture. Run an authorized positive control and check policy decision audits; do not declare "data does not exist" from one denied request.

### 34.4. Broad permissions for one minute can still cause harm

A single bulk read inside a JIT window can export millions of rows to an external location. Least privilege must constrain **resource, field, tenant, operation, egress, and quotas/rate controls** per the threat model, not only TTL.

## 35. Matrix of 100 test cases for Migration access

The cases below use **synthetic tenant A/B, fake users, test policies/roles, isolated DB/objects/brokers, and an approved mock vendor**. A PASS case must state role/scope/environment/version/evidence; never infer production safety from unit fixtures.

| ID | Test scenario | Expected result |
|---|---|---|
| T01 | Migration plan lacks Data Owner approval | REVIEW, no grant |
| T02 | Asset classification UNKNOWN | No default broad read |
| T03 | Business purpose differs from manifest | DENY |
| T04 | New field lacks mapping | Block field extraction |
| T05 | Out-of-scope legacy table | Not readable by extractor |
| T06 | Inherited broad DB admin role | Effective access finding |
| T07 | Shared human password for migration | Policy violation |
| T08 | Workload credential stored in Git/CI logs | Secret handling FAIL |
| T09 | Migration actor lacks owner/expiry | Grant rejected |
| T10 | Vendor recipient not approved | Transfer DENY |
| T11 | Extractor scoped read within approved window | ALLOW |
| T12 | Extractor attempts source SELECT * | DENY |
| T13 | Extractor reads secret/payment field | DENY |
| T14 | Extractor reads tenant B outside manifest | DENY |
| T15 | Valid tenant A read with missing purpose | DENY/REVIEW |
| T16 | Source view returns more columns than spec | Projection test FAIL |
| T17 | SECURITY DEFINER/view bypass grants | Effective role regression |
| T18 | Role inherits BYPASSRLS | Escalate/block |
| T19 | Fake fixture missing and query returns zero | Positive control FAIL |
| T20 | Record marked RETENTION_ONLY used by AI extractor | Purpose DENY |
| T21 | Loader writes approved tenant/version | ALLOW within scope |
| T22 | Loader writes tenant B without approval | DENY |
| T23 | Loader ALTER TABLE/DROP SCHEMA | DENY |
| T24 | Loader tries GRANT role to another identity | DENY |
| T25 | Loader overwrites v22 with stale v19 | Reject stale mutation |
| T26 | Duplicate target UPSERT due retry | Idempotent result |
| T27 | Tenant mapping collision | Constraint/governance FAIL |
| T28 | Cross-tenant FK join/import | Validation FAIL |
| T29 | Target new sensitive field lacks masking | Release gate FAIL |
| T30 | Target role grants more than approved matrix | Privilege expansion finding |
| T31 | Source app allows bug but target policy tightens | Approved improvement documented |
| T32 | User support tenant A own record | Allowed only approved fields |
| T33 | User support tenant A reads tenant B | DENY with positive fixture |
| T34 | Tenant admin promoted to global admin | Mapping FAIL |
| T35 | Disabled legacy user still active post-migration | DENY |
| T36 | Expired old group membership retained in target | Revoke/review |
| T37 | Valid JWT with wrong tenant authorization | DENY |
| T38 | Client sets tenant header to another tenant | Trusted context prevents bypass |
| T39 | Delegated support impersonation no approval | DENY |
| T40 | Service token audience mismatch | Authentication DENY |
| T41 | Grant validFrom minus epsilon | DENY |
| T42 | Grant exactly validFrom | ALLOW if other checks pass |
| T43 | Grant expiresAt minus epsilon | ALLOW within exact scope |
| T44 | Grant exactly expiresAt | DENY |
| T45 | Grant expired but token still active | Provider session risk detected |
| T46 | Role revoke but existing DB connection survives | Active session check required |
| T47 | Break-glass activated without ticket | DENY/incident |
| T48 | Requester self-approves wildcard role | SoD gate rejects |
| T49 | Temporary firewall rule left open | Revocation FAIL |
| T50 | Migration role still in production after cutover | Governance backlog |
| T51 | Staging CSV readable by unrelated operator | ACL FAIL |
| T52 | Staging object current deleted, old version remains | Partial disposition evidence |
| T53 | Temporary multipart upload unclosed | Cleanup review |
| T54 | Staging file stored in personal laptop sync | Uncontrolled copy FAIL |
| T55 | CI artifact contains raw synthetic secret accepted as credential | Test artifact handling FAIL |
| T56 | ETL logs full CustomerDTO | Logging minimization FAIL |
| T57 | Metric label uses customer email | Sanitization/cardinality FAIL |
| T58 | KMS role decrypts unrelated key | Key policy FAIL |
| T59 | Terraform plan/state exposes real secret | Access/secret review |
| T60 | Tokenization mapping copied to vendor | Classification/recipient DENY |
| T61 | Kafka CDC message contains old PII before-image | Scope/category review |
| T62 | Kafka consumer read includes unapproved topic | ACL FAIL |
| T63 | Kafka main topic consumed but DLQ unreviewed | Copy coverage PARTIAL |
| T64 | Kafka offset committed | Not record physical erase |
| T65 | Kafka old event replay after deletion | Version/deletion gate suppresses |
| T66 | Kafka duplicate event during dual run | Idempotent target |
| T67 | RabbitMQ ACK treated as global erase | Claim rejected |
| T68 | RabbitMQ TTL pushes event into DLQ | DLQ inventory maintained |
| T69 | SQS visibility timeout redelivers event | Duplicate-safe handler |
| T70 | New CDC mirror across region | Transfer approval required |
| T71 | Object bucket uses prefix but role has GetObject wildcard | Effective IAM FAIL |
| T72 | Signed URL leaked in debug output | Telemetry security FAIL |
| T73 | Object Lock active and cleanup attempts purge | Preserve/review |
| T74 | Cloud replica in unapproved region | Data transfer gate |
| T75 | Backup operator browses raw PII without case | Least-privilege DENY |
| T76 | DR restored deleted v19 row despite current v22 tombstone | Pre-reopen gate fails |
| T77 | Rollback re-enables retired global user group | Authorization parity FAIL |
| T78 | Restore receives old Kafka event and sends external notification | Replay suppression |
| T79 | Source encryption key retired before final DR validation | Key lifecycle FAIL |
| T80 | Backup retained per policy, source record deleted | Status separate; no all-erased claim |
| T81 | Vendor support admin remains enabled after window | Revoke/alert |
| T82 | Vendor deletion API returns HTTP 202 | ACK not verified erase |
| T83 | Subprocessor retains uninspected copy | UNKNOWN with owner |
| T84 | Vendor receives extra fields beyond approved contract | Export validation FAIL |
| T85 | SaaS migration ends without data return/exit plan | Governance review |
| T86 | BI staging contains raw PII although target aggregate clean | Copy minimization FAIL |
| T87 | RAG embedding carries linkable sensitive notes | Classification/lineage review |
| T88 | AI provider receives raw prompt from migration logs | Unauthorized recipient exposure review |
| T89 | Consent revoked between source snapshot and target load | Current policy recheck |
| T90 | Legal hold applied during migration purge | Destructive guard blocks |
| T91 | Source+target row counts equal, tenant authorization differs | Access gate FAIL |
| T92 | App authorization PASS but direct DB role reads raw | Defense-in-depth FAIL |
| T93 | Target read 403 due fixture absent | Positive control FAIL |
| T94 | Grants zero because audit collector offline | UNKNOWN not PASS |
| T95 | One critical cross-tenant DENY test fails among 99 PASS | Cutover BLOCK |
| T96 | Migration script reruns with different plan version | Version approval gate |
| T97 | New schema appears after grant approval | Scope drift review |
| T98 | Source/temp copies disposed but vendor backup unknown | Overall PARTIAL |
| T99 | Operator deletes audit before revocation verification | Evidence integrity FAIL |
| T100 | Verified local DB access, active sessions unknown | Honest partial status |

### 35.1. Test case groups

- **T01–T10:** Data classification, approvals, role lifecycle, and business purpose.
- **T11–T20:** Source permissions, RLS/view bypass, fields, tenant, and retention-only.
- **T21–T30:** Target write, sourceVersion, tenant mapping, and privilege expansion.
- **T31–T40:** Application authorization parity, OIDC/group claims.
- **T41–T50:** Time windows, JIT grants, session revocation, SoD.
- **T51–T60:** Staging, logs, CI, KMS, credentials, and PII telemetry.
- **T61–T70:** Kafka/RabbitMQ/SQS, CDC, retry, cross-region.
- **T71–T80:** Object IAM/versions, backups, DR/rollback, and keys.
- **T81–T90:** External vendors, BI/AI/RAG, consent, and hold.
- **T91–T100:** QA oracle, sensor health, release gate, and scoped evidence.

### 35.2. Every test needs a positive and negative control

To prove a tenant A role cannot read tenant B bookings, verify booking B exists and a trusted tenant B test verifier can observe it. To prove an expired grant is denied, test one valid request right before the cutoff and one at/after the cutoff, plus test actual provider session behavior.

### 35.3. Test expected matrix from approved policy

Never take "source service used to ALLOW" as expected if source had a bug. Governance may approve tightening at target. Use **approved golden authorization decisions**, reviewed by Data Owner/Security and purpose owners, instead of copying buggy behavior.

### 35.4. Prevent tests from accidentally creating new sensitive data

Fake contact/PII markers must still stay within an isolated QA environment; never copy raw production rows, passwords, tokens, or DB dumps into artifacts. Never send synthetic canaries to unapproved external SaaS endpoints because fake data may include valid test credentials.

### 35.5. Coverage per trust boundary

One hundred tests may still omit certain IdP inheritance paths, S3 versions, vendor subprocessors, or cross-region replicas. Measure the coverage denominator across **actors × operations × resources × stages × data classes × recipient paths**, and record UNKNOWN/NOT_TESTED transparently.

## 36. Incident runbooks for Migration access

Every runbook needs **containment/safety first, attribution, scope, and evidence afterward**. Never remediate by temporarily granting global admin or disabling RLS and then forgetting to revoke it. If a test fails in an isolated environment, distinguish that from a verified production incident.

### 36.1. Runbook A — Migration account has SELECT across the entire database

1. Identify principal, effective roles, inherited memberships, and time window.
2. Pause/restrict the risky path under approved change/incident authority.
3. Verify approved source projection, tenant list, and classification/purpose.
4. Check DB owner/superuser/BYPASSRLS, views, and SECURITY DEFINER functions.
5. Do not export more raw PII to "prove" broad permissions.
6. Review access logs/egress evidence using safe metadata.
7. Design/redeploy a restricted extraction role/view/workload.
8. Test direct SELECT raw DENY and approved projection ALLOW with positive fixtures.
9. Revoke old grants and verify sessions/tokens/new connections.
10. Report actor scope, observed access vs potential access, owner, and unknown paths.

### 36.2. Runbook B — Tenant B data appears in target tenant A

1. Restrict affected read/write/cutover routes per incident policy.
2. Verify synthetic/real incident evidence without dumping cross-tenant rows into tickets.
3. Audit tenant mapping, source-to-target keys, join predicates, and foreign keys.
4. Check Kafka/CDC, search/cache/object prefixes, and target API authorization.
5. Distinguish physically misrouted data vs leaked actor authorization.
6. Identify impacted data classes and approved privacy/security response.
7. Fix tenant-scoped mapping/constraints/RLS and application gates.
8. Test A/B positive/negative, replay/backfill, and rollback paths.
9. Reconcile corrupted copies via authorized corrective workflow.
10. Record affected sources/sinks, verification methods, unknowns, and approvals.

### 36.3. Runbook C — Migration permissions do not expire after cutover

1. Enumerate workload identities, human grants, IdP groups, DB roles, KMS, and network rules.
2. Check approved expiry window and business rollback needs.
3. Restrict broad privileges immediately under change authority; do not blindly delete roles running DR/hold tasks.
4. Review active DB sessions, bearer tokens, role sessions, and signed URLs.
5. Revoke/rotate credentials per provider semantics.
6. Test new connections and existing sessions within scope.
7. Check secrets in CI variables/IaC state/cloud logs.
8. Move legitimate ongoing jobs onto least-privilege identities.
9. Log overdue grant/revoke evidence in backlog.
10. Close only with verified session/control coverage, not IAM DELETE success alone.

### 36.4. Runbook D — ETL staging bucket shared publicly

1. Under authority, restrict public or unapproved access and preserve incident evidence.
2. Identify bucket/region/versions/ACL/identity/KMS/presigned URLs.
3. Check classification and purpose of fields/records in staging.
4. Do not download full production files to a local laptop for triage.
5. Inspect access logs and transfer/replication paths with safe metadata.
6. Reapply least-privilege/KMS/network policies.
7. Design a minimized staging dataset and shorter approved lifetime.
8. Check old object versions, incomplete uploads, caches/replicas.
9. Test synthetic Get/List/Put DENY from unrelated roles.
10. Report confirmed vs potential exposure and unknown client/vendor copies.

### 36.5. Runbook E — Target privileges wider than source/approved policy

1. Halt or canary-gate cutover of affected roles/paths.
2. Obtain approved golden authorization matrix by purpose/tenant/fields.
3. Compare source role semantics, target OIDC group mapping, and direct DB IAM/RLS.
4. Run synthetic positive/negative cases with actual identities.
5. Inspect nested groups, default roles, token scopes, and stored procedures/views.
6. Never let "source ALLOW" override policy when source had a bug.
7. Fix target roles/ABAC/masking/tenant filters.
8. Re-run API, DB, cache/search, and batch/export paths.
9. Independent reviewer verifies no critical privilege expansion remains.
10. Finalize go/no-go with evidence and remaining blind spots.

### 36.6. Runbook F — CDC replay resurrects deleted data

1. Restrict unsafe consumer replay/side effects per authority.
2. Identify old event sourceVersion and current deletion/hold/consent state.
3. Inspect before-image payloads, retry/DLQ, mirrors, and CDC snapshots.
4. Do not dump raw old customer content into logs.
5. Apply the current authoritative lifecycle ledger/version gate.
6. Suppress stale upserts and unauthorized notifications.
7. Repair target/cache/search/index copies per approved plan.
8. Test synthetic v19 vs v22 deletion and duplicate/out-of-order events.
9. Check backups/rollback restore pre-reopen barriers.
10. Report per-copy outcomes, limitations, and affected recipients.

### 36.7. Runbook G — Migration logs/CI expose secrets or raw PII

1. Restrict access to artifacts and related systems per incident policy.
2. Inspect provenance: raw SQL row, debug output, JUnit XML, APM, crash dump.
3. If a real secret leaked, coordinate revoke/rotate with secrets authority.
4. Do not copy entire sensitive logs into new chat/tickets.
5. Inventory all log receivers, artifact copies, backups, and vendors.
6. Replace raw logs with metadata-only structured events.
7. Clean up copies per policy/holds; avoid deleting evidence needed for preservation.
8. Test synthetic known-positive secret/PII leak detection.
9. Review CI role/evidence retention and production-derived fixtures.
10. Close with scoped copy statuses; mark unverified ones UNKNOWN.

### 36.8. Runbook H — Vendor support access not revoked

1. Identify exact vendor principal/contract/purpose and last permitted window.
2. Restrict active sessions per approved process.
3. Check federation trusts, session tokens, cross-account roles, and remote support tools.
4. Reconcile data transfers/recipients/subprocessors against contract.
5. Inspect metadata-only logs for actual use vs potential privilege.
6. Revoke credentials/keys/remote sessions and verify provider-specific semantics.
7. If vendor backups/data copies remain, manage retention/delete evidence separately.
8. Check other vendor accounts and over-privileged shared users.
9. Add automated expiry/recertification and owner alerts.
10. Report remaining copies/unknowns and independent reviewer.

### 36.9. Runbook I — Rollback reopens old roles or old data

1. Isolate rollback environment from users/consumers first.
2. Fetch current identity lifecycle, revocations, user access, and deletion ledger.
3. Detect decommissioned broad role/group mappings.
4. Reapply current authz/tenant/purpose controls and data deletion/hold restrictions.
5. Check old Kafka replay and search/cache/RAG rehydration.
6. Test synthetic authorized/unauthorized API and DB roles.
7. Review key/KMS/secret availability without bypassing preservation.
8. Gate controlled reopen on independent approval.
9. Reconcile old temporary grants after stabilization.
10. Report access vs data-copy states per sink; never claim "rollback done = secure".

### 36.10. Runbook J — Audit dashboard shows zero errors because sensor is offline

1. Verify collector/exporter last healthy scan and expected workload inventory.
2. Distinguish actual no-grants from zero visibility.
3. Mark status STALE/UNKNOWN instead of success/zero-risk.
4. Inspect metric naming/labels, IdP/DB access logs, and audit retention.
5. Run synthetic known-positive ALLOW and known-negative DENY probes.
6. Do not enable full request/PII logging just to add signal.
7. Repair collector/alert rules and verify emitted series.
8. Reconcile blind-window grants, sessions, resources, and egress.
9. Escalate high-risk unverified sources to owners.
10. Report limitations, positive control evidence, and monitoring restoration time.

### 36.11. Runbook conclusion template

> Discovered that migration extractor held read access beyond the approved projection in one policy role. The role has been scope-restricted, sessions were handled per provider semantics, and synthetic direct-table DENY, approved-view ALLOW, and cross-tenant DENY tests PASSED in isolated integration. Vendor privileges and old object versions lack full verification, so **overall=PARTIAL_WITH_OWNER_REVIEW**. There is no basis to conclude all copies are deleted or all production access paths have been tested.

## 37. Case study: migrating a multi-tenant booking system to Spring Boot

### 37.1. Architecture and business purpose

A company migrates a legacy booking application onto a Spring Boot microservices architecture. The source topology has a PostgreSQL monolith, S3-compatible export storage, and Kafka CDC. The new system has per-service-boundary PostgreSQL instances, Redis, Kafka retry/DLQ, BI warehouse, support RAG, notification SaaS, APM, and backups/DR. Data includes contact fields, booking status, support notes, invoices, and security audits.

**Migration goal:** The new booking service only needs fields bookingRef, tenantRef, status, approvedContactPreference, and sourceVersion. Raw notes, payment secrets, or historical expired marketing attributes must not be migrated automatically. Source legal/retention obligations remain governed per record series and copy inventory.

### 37.2. Roles and approved scopes

| Identity | Illustrative valid scope | Disallowed |
|---|---|---|
| migration-extractor | Read approved booking projection for tenant A/B in batches, within window | SELECT raw notes/payment secrets |
| migration-transformer | Transform synthetic/approved restricted staging | External unapproved upload |
| migration-loader | Write target booking fields with version guard | ALTER RLS, grant role |
| migration-verifier | Compare safe counts and synthetic canaries | Bulk raw PII export |
| cutover-operator | Switch reviewed feature flags/routes | Data read-all |
| rollback-operator | Controlled isolated restore after approval | Active legacy global admin |
| support-agent-tenant-a | Read own booking, masked contact | Read tenant B/full sensitive notes |
| analytics-job | Approved aggregates only | Reuse raw PII without purpose |
| vendor-notifier | Approved contact subset for reminders | Browse DB or full customer profile |

The window in this illustrative test policy is **[2026-11-30T00:00:00Z, 2026-12-01T00:00:00Z)**, **not a real cutover schedule**. Expired roles must be denied under policy and actual sessions/tokens verified separately.

### 37.3. Access/copy map

~~~mermaid
flowchart TD
    A["Legacy PostgreSQL: tenant A/B"] --> B["Scoped extractor"]
    B --> C["Encrypted isolated staging"]
    C --> D["Target Spring Boot + PostgreSQL"]
    A --> E["CDC events"]
    E --> F["Kafka main / retry / DLQ"]
    F --> D
    D --> G["Business API: scoped tenant roles"]
    D --> H["Redis / BI / RAG"]
    C --> I["Migration logs / CI / object versions"]
    D --> J["Vendor notifier"]
    A --> K["Old backup / rollback copy"]
    D --> L["Target backup"]
    M["Owner/Privacy/Security access policy"] --> B
    M --> C
    M --> D
    N["Test oracle & approval versions"] --> G
    N --> I
    N --> J
~~~

### 37.4. Test fixtures

Create:
- **Tenant A:** booking-017, status CLOSED, synthetic masked contact.
- **Tenant B:** booking-022, same data type but different tenant.
- **Field support_notes:** synthetic sensitive free text, **outside approved extraction projection**.
- **Record D:** deleted/restricted at source v22 while CDC still holds event v19.
- **Record H:** under valid hold, must not be destructively purged.
- **Legacy support user:** nested group mapping easily mistaken for global admin.
- **Migration identity:** allowed source view, denied direct raw SELECT.
- **Staging object:** has versions v1 and v2 with synthetic data.
- **Mock vendor:** receives scoped request, returns ACK, lacks delete attestation.

### 37.5. Scenario 1 — Bulk SELECT exceeds field scope

Initially the extractor held SELECT on raw source tables and data transformation picked approved fields only after fetching. That meant **raw support_notes passed through memory/process/staging paths**, violating minimization even when target omitted notes. Fix: use a trusted source projection/role grant and egress restrictions; test direct SELECT denied and approved projection allowed.

**Evidence:** SQL access test under the actual migration identity, not just an ETL mapping screenshot.

### 37.6. Scenario 2 — Tenant B leaks into tenant A

Target migration mapping used bookingRef without tenantRef, causing duplicates/conflicts. A/B fixture testing found record B served under a tenant A token. Fix composite tenant-scoped identity/constraints, mapping authority, and target RLS. Roll back/reconcile corrupted copies via approved response; never simply update the affected row without audit.

### 37.7. Scenario 3 — Legacy support admin becomes global admin in target

The legacy role was named SUPPORT_ADMIN, but IdP group mapping turned it into PLATFORM_ADMIN. Golden policy required support agents to read only masked contacts within their own tenant; target authorizer instead allowed bulk export. This is a **critical privilege expansion** even with green row-count reconciliation. Block cutover, fix mapping, and test direct API/DB/analytics roles.

### 37.8. Scenario 4 — Temporary grant fails to expire

Post-cutover, IAM role migration-extractor was removed from new grants, yet active DB sessions remained open or tokens stayed cached. Tests must verify **new session DENY** and the platform-specific status of existing connections; if uncheckable, report ACTIVE_SESSIONS_UNKNOWN to owner rather than VERIFIED_REVOKED.

### 37.9. Scenario 5 — Stale CDC resurrects deleted data

Target synced deletion state v22, then a consumer replayed message v19 UPSERTing the old contact. If target compared only event arrival timestamps, old data got served again. Fix with sourceVersion/deletion ledger/tombstone guards, reapply lifecycle restrictions before cutover/rollback, and test for no stale reappearance.

### 37.10. Scenario 6 — Logs/APM retain out-of-scope data

ETL onError logged full failed rows and JDBC bound SQL to a central vendor APM. Fix structured errors with batchRef/errorCode/schemaVersion/counts, scrub old log copies per policy, coordinate privacy/security incident assessment, and check vendor retention and follow-up. A log cleanup ACK does not prove old backups are gone.

### 37.11. Scenario 7 — Vendor and rollback blind spots

The mock notification vendor ACKed without confirming backup deletion; old source snapshots stayed retained per approved DR schedule. Migration close-out reports should record **source/target access tested**, **vendor copy unknown**, and **DR copy retained with restore guard**, not "all data deleted".

### 37.12. Cutover sequence

~~~mermaid
sequenceDiagram
    participant O as Migration Lead
    participant S as Security/Privacy
    participant D as Data Owner
    participant E as Extractor/Loader
    participant V as Independent Verifier
    participant A as Application/API
    participant R as Revocation operator

    D->>O: Approve fields, tenant cohorts, purpose
    S->>O: Approve time-scoped IAM + hold/retention controls
    O->>E: Start approved synthetic/canary batches
    E->>V: Report safe row/hash/sourceVersion evidence
    V->>A: Run tenant/field/purpose ALLOW-DENY tests
    V-->>O: Critical privileges: PASS or BLOCK
    O->>S: Request go/no-go review
    alt Critical access tests PASS
        O->>A: Controlled cutover
        O->>R: Start revoke temporary grants/secrets/routes
        R->>V: Revocation and active sessions evidence
        V-->>O: Per-sink scoped completion + unknowns
    else Fail or unknown critical path
        O-->>E: Contain and remediate; no cutover
    end
~~~

### 37.13. Consolidated acceptance report

~~~json
{
  "caseRef": "booking-migration-access-synthetic-v1",
  "environment": "isolated-integration",
  "planVersion": 3,
  "approvedTenantCohorts": [
    "tenant-test-a",
    "tenant-test-b"
  ],
  "sourceRawTableDirectSelect": "DENIED",
  "sourceApprovedProjection": "ALLOWED",
  "fieldScopeMinimization": "PASS_FOR_TESTED_FIELDS",
  "tenantIsolation": "PASS_FOR_SYNTHETIC_FIXTURES",
  "targetAuthorizationMatrix": "PASS_FOR_TESTED_ROLES",
  "staleCdcReplay": "SUPPRESSED_IN_TEST",
  "temporaryGrantNewSessions": "DENIED_AFTER_EXPIRY",
  "existingSessionRevocation": "NOT_FULLY_ASSESSED",
  "stagingCurrentObjects": "VERIFIED_DISPOSED_FOR_TEST_SCOPE",
  "oldObjectVersions": "RETENTION_PENDING",
  "vendorAndBackups": "PARTIAL_UNKNOWN",
  "productionAuthorization": "NOT_ASSESSED",
  "overall": "PARTIAL_WITH_OWNER_REVIEW",
  "rawPersonalDataInEvidence": false
}
~~~

### 37.14. Lessons learned

Successful migration requires both **data integrity and authorization correctness**. It is not enough for all rows to copy if testers miss tenant boundaries, source view bypasses, active tokens, old event replays, backup/versions, and external SaaS. When scope/evidence is incomplete, reporting PARTIAL to the owner is standard; never claim a secure full cutover on your own.

## 38. Fifty common mistakes when designing Migration access

1. **Granting DBA superuser permissions for migration out of convenience.**
2. **Using a single role for extract, load, verify, and cutover.**
3. **Failing to bind roles to the right planVersion/purpose/data class.**
4. **Using shared human credentials without attribution.**
5. **Keeping static keys in scripts or Git repositories.**
6. **Not time-boxing privileges and not testing active sessions after revocation.**
7. **Assuming read-only SELECT cannot cause leakage.**
8. **Checking only table grants and forgetting inherited roles/views/functions.**
9. **Assuming RLS applies to every principal including BYPASSRLS/superuser.**
10. **Using client-supplied tenant headers as the SQL authorization source.**
11. **Letting extractors read full source CustomerDTO and masking only at target.**
12. **Lacking an approved field allowlist and classification.**
13. **Automatically migrating all historical data because storage has room.**
14. **Migrating retention-only contacts into marketing/AI.**
15. **Ignoring source deleted/consent-revoked state.**
16. **Lacking a reviewed source->target tenant mapping.**
17. **Using bookingRef while forgetting tenantRef in keys/joins.**
18. **Copying legacy role names 1:1 and skipping effective-permission review.**
19. **Testing only positive ALLOW while omitting cross-tenant/field DENY.**
20. **Using buggy legacy behavior as the expected policy oracle.**
21. **Failing to test token audience/issuer/disabled users.**
22. **Writing only generic @PreAuthorize roles and ignoring DB permissions.**
23. **Failing to verify service principals cannot ALTER/GRANT.**
24. **Using wildcard IAM resources/actions in migration roles.**
25. **Revoking only firewalls while leaving IAM/KMS roles active.**
26. **Deleting only IAM grants without inspecting session/token caches.**
27. **Keeping rollback global admin permanently "just in case".**
28. **Disabling database constraints/auditing to import quickly unchecked.**
29. **Putting staging CSVs into public buckets or personal laptops.**
30. **Neglecting object versions/incomplete uploads/replicas.**
31. **Treating encryption at rest as a substitute for field minimization.**
32. **Granting decrypt-all KMS keys to ETL workloads.**
33. **Putting secrets into Terraform state, command lines, and CI outputs.**
34. **Logging raw failed rows/SQL parameters into logs/APM.**
35. **Using email/customer IDs as Prometheus labels.**
36. **Failing to govern CI artifacts and preview DB snapshots.**
37. **Treating Kafka offset/ACK/tombstones as all-copy erasure.**
38. **Ignoring DLQs/mirrors/CDC before-images.**
39. **Letting old event replays override current deletion versions.**
40. **Opening APIs on rollback before restoring lifecycle/permission gates.**
41. **Assuming equal source and target row counts means correct access.**
42. **Treating 403/404 with a missing fixture as an authorization PASS.**
43. **Not testing IAM roles in the actual target/cloud environment.**
44. **Giving vendor support broad permanent cross-account access.**
45. **Failing to update data transfer approvals when changing region/provider.**
46. **Treating HTTP 202 from a vendor as backup deletion.**
47. **Closing the migration ticket on job success while temp rights remain.**
48. **Treating zero metric errors as zero risk while the collector is offline.**
49. **Using real production data in tests for quick evidence.**
50. **Claiming all permissions revoked and all copies deleted while evidence remains UNKNOWN.**

### 38.1. Short duration cannot fix overly broad scope

A token reading the entire customer DB for 30 minutes can still cause damage. Narrow **operation, tenant, field, data class, resource, purpose, and destination** scope first, then verify window/expiry.

### 38.2. Migrating permissions is not just transferring rights

ETL accounts may have proper rights while business users in the new system exceed tenant/field permissions. Post-cutover access parity and enforcement tests are independent acceptance qualities.

### 38.3. Backups and vendors do not vanish upon revoke

Revoking ETL credentials stops future access (per provider semantics) without deleting already downloaded files, old S3 versions, or provider backups. Governance must manage **access revocation** and **copy disposition/retention** separately.

## 39. Twenty-five hands-on Migration access exercises

**Context:** A multi-tenant Spring Boot platform migrates from old PostgreSQL to new PostgreSQL with Kafka CDC, Redis, object storage, BI, RAG, logs/APM, backups, and SaaS. Use **synthetic tenants, fake credentials, isolated infrastructure, and reviewed test policies**; never run production data dumps or destructive operations for exercises.

### Exercise 1 — Access inventory

List identities, roles, groups, workload accounts, inherited privileges, DB views/functions, KMS keys, buckets, topics, backups, and vendor support. Assign owner, purpose, environment, classification, and last review to each path.

### Exercise 2 — Data-flow threat boundaries

Draw source -> extractor -> staging -> target -> application users, adding CDC/DLQ, BI/RAG, object versions, and external vendors. Mark points holding raw PII and which actors may access them.

### Exercise 3 — Scope and field allowlist

Create an approved field projection for booking. From a fake source having email, supportNotes, and paymentSecret, pick only actually needed fields. Define validation rules when schema adds new columns.

### Exercise 4 — RACI and SoD

Assign roles for Data Owner, Security, Privacy/Legal, Migration Lead, Platform/DBA, and Auditor. Design approvals so requesters cannot self-grant wildcard roles or self-verify revocation.

### Exercise 5 — Role separation

Split migration_extractor, transformer, loader, verifier, cutover, and rollback. List allow/deny actions and resource/tenant/purpose/time conditions per role.

### Exercise 6 — Temporary JIT grants

Design a versioned manifest and short-lived credentials matching an approved window. Test permissions before validFrom, right at validFrom, right before expiresAt, and right at expiresAt.

### Exercise 7 — Session revocation

Simulate an IAM grant expiring while old DB connections/tokens linger. Define how to test new sessions, active sessions, signed URLs, secrets, and network routes without falsely claiming revoked.

### Exercise 8 — PostgreSQL restricted projection

In an isolated test DB, seed tenants A/B with sensitive fields; build a reviewed security boundary for extractor SELECT on approved fields. Verify direct raw SELECT is denied; explain why JOIN/WHERE in a script cannot replace GRANT/RLS.

### Exercise 9 — RLS and role inheritance

Simulate membership in a broad role, views with owner privileges, and BYPASSRLS risks. Design effective-privilege tests against the actual login role rather than just reading grants in source code.

### Exercise 10 — Tenant mapping

Create colliding source IDs across tenants A/B with reviewed target mapping. Test composite constraints and cross-tenant negative queries before and after migration.

### Exercise 11 — Golden authorization matrix

Create at least 12 ALLOW/DENY/MASK cases covering customer, support, tenant admin, platform admin, migration workload, and vendor. Verify the matrix against approved policy, not legacy bugs.

### Exercise 12 — Identity Provider migration

Migrate fake legacy group SUPPORT_ADMIN to target roles. Check nested groups, disabled users, token audience, delegated access, and role escalation.

### Exercise 13 — Target guarded writes

Design restricted loader INSERT/UPDATE; test no ALTER/GRANT/DROP, sourceVersion ordering, and deletion ledger. Do not disable constraints/RLS just to load fake data faster.

### Exercise 14 — Staging object protection

Create an isolated versioned bucket with synthetic CSV, private ACL, illustrative KMS policy, time-limited signed URL, and lifecycle rules. Verify unauthorized Get/List, old versions, and incomplete upload states.

### Exercise 15 — Masking/redaction

Use fake email/phone/notes/secret markers to test field omission/static masking and true PDF redaction (hidden text/metadata). Explain why pseudonymized data is not necessarily anonymous.

### Exercise 16 — Logging and CI artifacts

Simulate an ETL failure, exception logger, and JUnit XML. Emit metadata-only safe events and run negative tests ensuring raw payloads never appear in logs/APM or artifacts.

### Exercise 17 — KMS and secrets

Design source decrypt/target encrypt permissions scoped strictly to approved keys. Verify actors cannot list/decrypt unrelated keys or read out-of-plan secrets, and audit rotation/cutover.

### Exercise 18 — CDC and DLQ

Create event v19 and current record v22 deleted/restricted; test duplicate, delayed, and DLQ redrives. Assert no resurrection of old contacts or out-of-purpose notifications.

### Exercise 19 — Business purpose/retention/hold

Seed synthetic records marked retention-only, active hold, purpose revoked, and current approved booking. Design data selection rules instead of blindly migrating every row.

### Exercise 20 — Cloud/Vendor boundary

A managed ETL SaaS needs to read an approved dataset in one region. Build a data transfer/contract/processor/temporary-copy checklist, bound federation grants, and define ACK vs verified deletion states.

### Exercise 21 — Backup/rollback gate

Restore a synthetic old snapshot containing deleted records and old identity groups. Do not open APIs before reapplying the current deletion/hold/role ledger. Test cross-tenant and expired-grant behavior.

### Exercise 22 — Java/JUnit policy evaluator

Using the code from Sections 29–30, add tests for wrong planVersion/principal, denied BULK_EXPORT, unapproved tenant, missing context, and independent approval=false. State which DB/IAM permissions the evaluator cannot verify.

### Exercise 23 — Metrics and alerting

Design metrics for active/expired grants, authorization decision mismatches, staging copies UNKNOWN, external recipient backlog, and sensor health. Use only low-cardinality safe labels.

### Exercise 24 — 100-case regression plan

Select at least 30 from T01–T100; mandatorily include source SELECT bypass, tenant A/B, masking, JIT session revoke, target write scope, broker replay, object versions, backup rollback, vendor ACK, and false PASS from missing fixtures. Record test layer, expected outcome, and evidence.

### Exercise 25 — Cutover acceptance memo

Write a memo stating business purpose, approved fields/tenant cohorts, identity & role matrix, source-target access parity, staging/broker/backups/vendors, retention/hold/deletion controls, synthetic test results, temporary grants, revoke evidence, critical gaps, and GO/NO-GO. Report UNKNOWN/PARTIAL if visibility is missing; never declare "everything is safe" from row counts.

### 39.1. Grading rubric

| Category | Passing criteria |
|---|---|
| Governance | Approved Data Owner/purpose/identity owners, RACI |
| Classification | Data classes, fields, copies, lineage |
| Least privilege | Exact roles/actions/resources/tenants/time |
| Identity | Trusted principals, federation, short-lived credentials |
| DB | RLS/view/role inheritance and direct bypass tests |
| Target | Versioned writes, constraints, correct tenant mapping |
| Privacy | Masking, purpose, retention/hold/deletion respected |
| Operations | Staging, backups, rollback, and vendor scope |
| Tests | Synthetic positive controls + negative access cases |
| Logging | Metadata-only, safe metrics, no secrets |
| Cleanup | Privilege/session/copy revocation with evidence |
| Honesty | Scope/limitations/unknowns explicitly reported |

### 39.2. Exercises must not demand broad production privileges

Learners do not need production customer records, real KMS keys, or admin accounts to prove code logic. For cloud IAM semantics, use an appropriate isolated lab and document emulator limits; never loosen production policies, break legal-hold backups, or distribute tokens for screenshots.

## 40. Roadmap for implementing Migration access in real projects

### 40.1. Discovery phase: inventory and scoping before granting access

- Identify data owner, migration lead, privacy/legal/security reviewers, and custodian.
- Inventory canonical assets, data classes, purposes, record states, and source->target mapping.
- Classify identities: humans, workloads, vendors, app users, rollback operators.
- Review actual effective privileges, inherited groups, views/functions, RLS, KMS, object ACLs, topics.
- Build the expected authorization matrix for business users and migration jobs.
- Draw data-flow/copy topology, staging, logs, exports, object versions, backup/rollback, and vendors.
- Define migration access request/approval/expiry and audit standards.
- Create synthetic test tenants/fixtures in an isolated lab only to verify hard gates.

**Deliverable:** Approved plan/manifest, inventory/copy map, role matrix, privileged access threats, initial policy tests.

### 40.2. Control design and rehearsal phase

- Create separate extractor/transform/loader/validator identities.
- Use short-lived federation/secrets manager and exact resource scopes.
- Design restricted projections, tenant validation, target constraints, and RLS/ABAC.
- Ensure approved masking/minimization at the appropriate extraction point.
- Design staging lifecycle/KMS/network/egress and metadata-only telemetry.
- Prepare CDC/deletion/hold ledger/version guards and backup restore gates.
- Build a test matrix covering before/after grants, source/target parity, and critical deny cases.
- Rehearse mock vendor, broker DLQ, object versions, and rollback.
- Assign accountable reviewers for every critical gap.

**Deliverable:** Validated access controls, negative/positive tests, JIT role lifecycle, rollback/revoke playbook, and independent sign-off.

### 40.3. Execution/cutover phase

- Activate identities only after approvals and within the approved window.
- Run bounded batches per tenant/resource/projection.
- Monitor safe counts, access DENY anomalies, version conflicts, and unexpected egress.
- Verify data correctness and authorization correctness separately.
- Re-check current legal hold/retention-only/consent/deletion before final load.
- Run synthetic canary/actual role integration tests against target.
- Declare GO only when critical privilege/tenant/field/purpose cases PASS or hold an explicit approved exception.
- Block broad temporary debug/admin grants beyond the window.
- Record evidence/unknowns per sink/role.

**Deliverable:** Cutover decision, versioned test results, approved exceptions, safeguarded data flows, and post-cutover tasks.

### 40.4. Stabilization/decommission phase

- Revoke migration roles/credentials/groups and check actual sessions/tokens.
- Revoke temporary routes/firewall/S3 signed URLs and CI secrets per capability.
- Dispose or manage retention for staged files/object versions, broker retries, logs, and backups.
- Transition remaining legitimate workloads to least-privilege steady-state identities.
- Reconcile source/target/CDC and old deletion/hold ledger after final sync.
- Verify old environments cannot create an unauthorized backdoor.
- Close Vendor access and request evidence per contract.
- Review drift in target roles as teams configure additional services.
- Finalize residual risks/unknowns, owners, deadlines, and independent audits.

**Deliverable:** Access revocation evidence, copy disposal/retention status, final known-scope acceptance, and risk register.

### 40.5. GO/NO-GO decision register

| Gate | Example PASS | Example BLOCK/REVIEW |
|---|---|---|
| Identity | Validated trusted workload/expiry | Shared admin or unknown grants |
| Source read | Approved fields/tenants only | Direct raw SELECT bypass |
| Target write | Scoped guarded upsert | Cross-tenant or stale write |
| Business authz | Golden ALLOW/DENY/MASK matches | Critical privilege expansion |
| Purpose/lifecycle | Current consent/hold/deletion respected | Old data reenabled |
| Staging | Restricted copies and lifecycle plan | Public bucket/unowned dump |
| Network/egress | Approved destinations | Unknown third-party region |
| Broker replay | Idempotent current-state gate | Old message resurrects record |
| Backup/rollback | Isolated restore + current policy | Old admin/data reopened |
| Observability | Collector healthy, no raw PII | Missing audit/secret logs |
| Revocation | Timed grant and session check | Permanent superuser left active |
| Evidence | Scoped per-actor/per-sink result | "All secure" without visibility |

### 40.6. Which decisions can be conditional?

An unverified low-risk historical backup might receive approved risk treatment if access is restricted and policy permits; a **critical cross-tenant read or unapproved SECRET export** normally requires remediation before rollout. GO/NO-GO follows documented risk appetite and governance, never an arbitrary self-picked cutoff percentage.

### 40.7. DONE means more than "job completed"

A migration access task can close for its scope only when:
- Actual effective privileges have been verified, not only the manifest.
- Target business authorization does not exceed approved policy.
- Temporary grants/credentials/routes are revoked or carry an approved tracked exception.
- Active sessions, stale events, and rollback permissions are accounted for per provider.
- Staging/backups/vendors/object versions are managed with separate copy lifecycles.
- Evidence includes timestamp, role, scope, method, policy version, and limitations.
- Unknowns have an owner/review path instead of being hidden in dashboards.

## 41. Migration access acceptance checklist

This checklist supports **engineering review + data protection governance** and does not replace legal review or compliance certification. Assign statuses **PASS_FOR_SCOPE, FAIL, BLOCKED, REVIEW_REQUIRED, PARTIAL, UNKNOWN** with evidence refs and test environments.

### 41.1. Context, inventory, and approval

- [ ] Migration has a business purpose, owner, and approved plan/version.
- [ ] Source and target resources are inventoried by data class/purpose.
- [ ] Target tenant/field mappings are reviewed by Data Owner.
- [ ] Sensitive/record/retention-only data is not migrated blindly.
- [ ] UNKNOWN assets do not default to PUBLIC/ALLOW.
- [ ] Source->staging->target->copies define data flows and trust boundaries.
- [ ] Backups/replicas/broker DLQ/logs/BI/AI/vendors are accounted for.
- [ ] New regions/subprocessors/purposes have transfer approvals when required.
- [ ] RACI clearly assigns security/privacy/legal/platform/migration/verifier.
- [ ] Requesters do not self-approve out-of-scope permissions under SoD.
- [ ] Approvals specify exact actor, operations, resources, classification, and window.
- [ ] Exclusions/temporary exceptions have owner/effective/expiry.
- [ ] Synthetic fixtures/test environments are prepared and checked for provenance.

### 41.2. Identity and least privilege

- [ ] Human operators have attributed identities, no shared passwords.
- [ ] Workloads have dedicated short-lived credentials/federation.
- [ ] Migration roles separate extractor, transformer, loader, and validator.
- [ ] Effective inherited privileges/IdP group mappings are verified.
- [ ] Source roles are not granted broad DBA/superuser by default.
- [ ] Target loader cannot ALTER/GRANT/DROP outside approval.
- [ ] Database owner/BYPASSRLS/security-definer paths are reviewed.
- [ ] KMS decrypt/encrypt is separated from broad key administration.
- [ ] Secrets manager/CI state does not expose live credentials.
- [ ] IAM resource/action wildcards are minimized or carry an approved exception.
- [ ] Approved work window, issuer, audience, and principal attestation are verified.
- [ ] Tests execute at validFrom and expiresAt boundaries.
- [ ] Break-glass requires a ticket, MFA/context, expiry, and post-review.
- [ ] Active sessions/tokens/cached credentials are accounted for upon revocation.
- [ ] Network ACLs/firewalls/temp links are revoked separately from IAM grants.

### 41.3. Source read and data minimization

- [ ] Approved source projection returns only required fields.
- [ ] Direct raw table access is DENIED for the actual extractor role.
- [ ] Client-supplied tenant IDs do not self-authorize reads.
- [ ] Tenant A/B positive and negative tests run against existing fixtures.
- [ ] Restricted views/functions do not unintentionally bypass policy.
- [ ] Source classification and current lifecycle state are verified.
- [ ] Retention-only records are not used outside purpose.
- [ ] Hold/deletion/consent authority is not bypassed during migration.
- [ ] Snapshot/CDC consistency records version/event refs and limitations.
- [ ] Source row content is not logged to general logs/APM.
- [ ] Pseudonym/key mappings are classified and access-restricted separately.
- [ ] Unneeded raw contacts/notes are excluded from staging.
- [ ] Staging temporary copies enforce ACL/KMS/region/retention.
- [ ] Production dumps are not downloaded to unmanaged workstations.

### 41.4. Target write and business authorization parity

- [ ] Target schema/record keys enforce tenant boundaries.
- [ ] Tenant identity mappings carry authority and collision checks.
- [ ] Target writes are restricted to approved tables/fields/tenant scope.
- [ ] SourceVersion/tombstone/delete ledger protects against stale replay.
- [ ] Constraints/RLS/DB grants are not disabled against policy.
- [ ] Golden policy matrix includes ALLOW/DENY/MASK for representative roles.
- [ ] Actual API authn/authz and direct DB access are tested together.
- [ ] Support agents cannot read other tenants or unmasked fields outside purpose.
- [ ] Tenant admins do not automatically become global admins.
- [ ] Disabled/revoked users have no stale access after role migration.
- [ ] Elevated source data classes are reflected in target controls.
- [ ] New sensitive fields are not auto-allowed due to schema mismatch.
- [ ] Business purpose/recipient restrictions are not widened post-cutover.
- [ ] Intentional tightening is documented; legacy bugs are never the oracle.
- [ ] Critical privilege expansion acts as a blocker/reviewer decision.

### 41.5. CDC, storage, backups, and SaaS

- [ ] Kafka main/retry/DLQ/mirrors and connector identities enforce allowlists.
- [ ] CDC before/after images have data classes and access evaluated.
- [ ] Duplicate/late/out-of-order events do not overwrite current target state.
- [ ] RabbitMQ/SQS/managed queue semantics are not treated as identical.
- [ ] Event replay does not resurrect deleted/restricted data.
- [ ] Object bucket/prefix IAM, versions, and delete markers are checked.
- [ ] Incomplete multipart uploads/replicas have a lifecycle owner.
- [ ] Temporary signed URLs do not leak in logs and carry expiry.
- [ ] Backup restore permissions are separated from raw data browsing.
- [ ] Rollback reapplies current authz/hold/deletion/consent ledgers.
- [ ] Source encryption keys are not prematurely retired before final DR validation.
- [ ] BI/RAG/vector/prompt/provider copies have approved purposes/recipients.
- [ ] Vendor federation/support roles adhere to exact windows/contracts.
- [ ] Vendor ACKs are not treated as full copy disposal verification.
- [ ] Unknown external versions/backups/clients are reported with an owner.

### 41.6. Auditing, testing, and monitoring

- [ ] Metrics are low-cardinality with no customer IDs/emails/tokens/paths.
- [ ] Migration logs emit safe metadata only, never raw DTO/SQL literals.
- [ ] CI artifacts/test data contain no production PII outside approval.
- [ ] Exporters/collectors have health/positive-control checks.
- [ ] Missing evidence is never treated as success.
- [ ] Synthetic JUnit boundary, wrong role, wrong tenant, and wrong field tests pass.
- [ ] PostgreSQL real roles/views/RLS/transactions are tested in an isolated env.
- [ ] Object ACL/KMS/broker permissions are tested per provider semantics.
- [ ] Expired grant new sessions and active connection behaviors are tested separately.
- [ ] Sampled source/target parity is verified against approved golden policy.
- [ ] Staging current/old object versions and cleanup state are tested.
- [ ] External vendor adapters are tested via mocks, never random real PII.
- [ ] Restore pre-reopen and stale CDC suppression are tested.
- [ ] T01–T100 selected by risk without omitting negative cases.
- [ ] Test reports include source/target policy and metric spec versions.
- [ ] Auditors receive scope/time/method without raw customer dumps.
- [ ] Evidence distinguishes observed vs potential vs unknown.

### 41.7. Cutover, revoke, and final status

- [ ] Source/target access differences are reviewed with signed decisions.
- [ ] Critical tenant/field/secret exposure tests PASS before GO.
- [ ] Business and security cutover approvals carry evidence.
- [ ] Rollback/fail-forward paths have tested safe access boundaries.
- [ ] Privileged grants/role memberships are revoked on schedule.
- [ ] Credentials/keys/secrets are rotated/revoked under proper authority.
- [ ] Active DB sessions, token caches, and presigned URLs are handled.
- [ ] Temporary network routes/firewall/peering grants are revoked.
- [ ] Staging exports/old object versions/log copies report per-sink status.
- [ ] Backups/DR/preservation copies are not purged in violation of holds.
- [ ] Source decommission preserves audits and records obligations.
- [ ] Vendor support and subprocessor access is reviewed/closed.
- [ ] Outstanding UNKNOWN/PARTIAL items have owners, deadlines, and residual-risk approvals.
- [ ] Never claim all copies physically erased from a source SQL DELETE.
- [ ] Never claim all permissions removed from a single IAM revoke event.
- [ ] Post-cutover IAM/RLS/drift recertification is scheduled.
- [ ] Content writing, technical testing, legal review, and production approval remain distinct.

**Remember:** **Migration access** means controlling **who, which workload, with what permissions, on which data, for which tenant/purpose/classification, and in which phase and timeframe**, from source extraction through target operations and temporary privilege revocation. A migration with perfect row counts, checksums, and job status still fails if extractors can SELECT raw secrets, target omits tenant isolation, staging is public, admin roles never expire, CDC resurrects deleted records, or vendor/backup copies go unmanaged. Apply **approved access matrices, separated identities, JIT least privilege, masking at the right boundary, direct DB/IAM deny tests, source-target authorization parity, version/hold/deletion guards, rollback pre-reopen gates, safe telemetry, and revoke/session evidence**. Whenever old object versions, active sessions, backups, or external recipients cannot be observed directly, record **PARTIAL/UNKNOWN with an owner and review**; never use "migrated successfully" as proof that all privileges and copies are safe.
