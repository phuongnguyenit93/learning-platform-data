# Read Replica Exposure: Preventing Data Leaks Through Read-Serving Database Replicas

A scheduling platform uses PostgreSQL as its transactional database. To offload reporting queries, the operations team creates a **read replica** and points dashboards, search services, and several read APIs to it. Queries speed up, yet security discovers a BI account can read the entire customers table, including emails and support notes; furthermore, the replica sits on a network accessible to far more users than the primary. When customers request updates or deletions, replication lag lets the replica return stale data for a period. A snapshot taken from the replica was even used to seed a testing environment.

The problem is not that replication is inherently bad technology. The issue is that **each replica creates another location where data can be queried, snapshotted, transferred, or restored**, while permissions, classification, purpose, freshness, and lifecycle there lack controls equivalent to the source.

**Read replica exposure** is the set of risks involving **unauthorized/off-purpose access, inference, copying, sharing, or serving of data** through a database or read endpoint synchronized from a source. Exposure can arise from overly broad `SELECT` grants, broken tenant isolation, misrouted connections, reporting/ETL reading raw PII, snapshots and WALs, replication lag, failovers, or unassessed cloud regions/partners.

This lesson belongs to the **Database** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module: designing inventory, classification, and data minimization; establishing purpose and sharing scope; and applying masking, retention, deletion, and protection across logs, copies, and test data throughout the lifecycle. Its focus is **Read replica exposure**, beyond query tuning or high availability alone.

After this lesson, learners can:

- Distinguish **primary, physical read replica, logical subscriber, analytical copy, cache, backup, and snapshot**.
- Explain why **read-only does not equal least privilege, masked data, or leak safety**.
- Diagram trust boundaries and data lineage across replicas, replication links, read endpoints, query clients, backups, analytics, and cloud regions.
- Build an inventory covering **data classification, purpose, tenant/record/field scope, owner, roles, region, retention, and deletion/correction propagation**.
- Design **database grants, row-level security (RLS), projections/views, per-workload identities, network boundaries, TLS, and audits** rather than trusting application code alone.
- Distinguish **read freshness, read-your-writes, bounded staleness, snapshot consistency, and eventual consistency**, and decide when reads must hit primary.
- Evaluate **replica lag effects on PII updates/deletions, revoked privileges, legal holds, tombstones, replication backlogs, and restores**.
- Understand PostgreSQL physical replication limits: replicas can carry the **entire dataset** rather than automatically becoming de-sensitized copies.
- Write PostgreSQL SQL, policy YAML, metadata JSON, Java/Spring Boot, and pseudocode protecting read paths.
- Design negative tests, incident runbooks, KPIs, and acceptance checklists without storing raw PII in evidence.

> **Scope and limitations:** Examples primarily use PostgreSQL and Spring Boot for illustration. Other DBMSs carry differing replication, permission, RLS, snapshot, and consistency semantics; consult vendor documentation and exact deployed version configurations. No single replication lag threshold, retention duration, or residency rule fits all purposes. Sample policies, SQL, and code are educational and require domain, operational, and data-owner review before production use.

## 1. What Is a Read Replica?

A read replica is a database instance or endpoint maintained from source data to **serve read queries, scale capacity, offload the primary, or support certain HA/DR needs**. Depending on the platform, replication may be physical or logical; not every system enforces identical read-only modes or data-filtering limits.

### 1.1. Why Use Read Replicas?

- Offload heavy reporting queries from primary.
- Serve high-volume reads within acceptable latency.
- Distribute read workloads geographically where permitted.
- Shield primary availability from analytical scans.
- Participate in role-switchover/failover capabilities.
- Supply designated read feeds for search/ETL by design.

**Performance gains do not automatically justify replicating every sensitive field everywhere.**

### 1.2. What Read-Only Solves and Fails to Solve

| Property | Helps With | Does Not Solve |
| --- | --- | --- |
| Disallowing app writes | Prevents accidental mutations on standby | Users with `SELECT` still read/copy PII |
| Separate replica endpoint | Offloads query traffic | Does not automatically ensure tenant isolation |
| Automated replication | Syncs updates from source | Introduces lag and unreplayed state |
| Database authentication | Identifies user/role | Does not ensure each role sees only approved fields |
| Network isolation | Restricts reachability | Does not replace field/row authorization |
| TLS | Protects data in transit | Does not replace query authorization |
| Encryption at rest | Mitigates media-level exposure | Does not block authorized-but-overbroad `SELECT`s |
| Backup/restore | Enables disaster recovery | Creates copies and reappearance risk |

One `SELECT` query can exfiltrate **millions of records**—zero `INSERT`/`UPDATE`/`DELETE` rights are needed to leak data.

## 2. Physical Replicas, Logical Replicas, and Analytical Copies

| Type | General Mechanism | Minimization Considerations |
| --- | --- | --- |
| **Physical streaming replica** | Replicates physical/WAL changes across cluster | Typically carries full cluster contents; does not trim columns/PII per app |
| **Logical replication subscriber** | Syncs changes by publication/subscription | Select engines/versions support table/column/row filters; verify semantics and schema drift |
| **Managed cloud read replica** | Provider operates replication infra and endpoints | Check IAM, regions, snapshots, failover, logs, networking, service semantics |
| **Analytics replica/copy** | ETL/CDC ships data to reporting DB/warehouse | Can project/filter, yet adds copies, DLQs, staging, and differing grants |
| **Materialized view** | Persists precomputed query results | May contain aggregates or raw fields; not automatically anonymous |
| **Database cache** | Holds subsets/query results to ease load | Requires TTLs, invalidation, persistence/replica controls |
| **Backup/snapshot** | Point-in-time recovery state | Separate retention, encryption, restore, and operator rights |
| **Failover standby** | Maintained candidate for primary promotion | Evaluate permissions, routing, ACLs, and lifecycles post-promotion |

### 2.1. Distinguish Marketing Names from Physical Storage

Calling an endpoint **reader**, **follower**, or **analytics node** proves nothing about reduced sensitivity. Inspect **topology, sync mechanisms, source scopes, role grants, and actual data paths**.

### 2.2. Physical Replicas Cannot "Copy Just Three Columns"

In standard PostgreSQL physical replication, standbys mirror physical cluster blocks via WAL. Granting narrow `SELECT` permissions never removes underlying sensitive bytes from replica storage. **Restricting read grants** is mandatory, yet if policy **forbids copying PII to the target zone**, evaluate **logical projections or curated data products** and audit that pipeline thoroughly.

### 2.3. Logical Replication Is Not Self-Sufficient

Even when publications filter specific tables/columns supported by your version, inspect:

- Initial snapshots and backfills.
- Replica identity, `UPDATE`/`DELETE` semantics, and row filters.
- Schema evolution and newly added fields.
- Replication lag and error handling.
- Change-stream/WAL/queue retention.
- Downstream backups, indexes, and temp staging.
- Target authorization/recipients/retention independently.
- Unintended sensitive content inside metadata or transformations.

Never treat a one-time publication setup as permanent immunity against sensitive data leaks.

## 3. Architecture Diagram and Copy Paths

~~~mermaid
flowchart TD
    A["Applications: authorized reads/writes"] --> P["Primary database"]
    P --> W["WAL/replication channel"]
    W --> R["Read replica / reader endpoint"]
    R --> API["Read APIs"]
    R --> BI["BI/reporting"]
    R --> ETL["Analytics extraction"]
    R --> ADM["DB admin/support tools"]
    R --> SNAP["Snapshots/backups"]
    ETL --> DW["Warehouse/materialized datasets"]
    ETL --> DLQ["Retry/DLQ/log staging"]
    BI --> EXPORT["CSV/PDF/Excel exports"]
    API --> CACHE["Cache/search"]
    SNAP --> RESTORE["Restore/test/DR"]
    EXPORT --> USERS["Devices/vendor recipients"]
    M["Classification/purpose/ACL policy"] --> P
    M --> R
    M --> API
    M --> BI
    M --> ETL
    N["Correction/delete/retention decisions"] --> P
    N --> L["Freshness/replica/derived cleanup controls"]
    L --> R
    L --> DW
    L --> CACHE
    L --> RESTORE
~~~

### 3.1. Surfaces Beyond Data Tables

- Replication users/slots and WAL/changelogs.
- Database read endpoints and proxies.
- DB roles, grant chains, and inherited memberships.
- Application connection pools.
- Interactive SQL notebooks, BI tools, and dashboards.
- ETL scripts and job service accounts.
- Debug statement logs and query plan traces.
- Query result caches, export files, and stored reports.
- DB backups and replica snapshots.
- Test/staging environments cloned from replicas.
- Managed SaaS provider admin/support paths.
- Cross-region replication and data egress.
- Restore and promotion/failover procedures.

### 3.2. Data Maps Must Connect Readers to Copies

One replica may serve tenant-scoped API calls cleanly while simultaneously accepting BI connections under a shared credential with full-table `SELECT`. **Exposure typically occurs at the weakest access path**, not the cleanest API demo.

## 4. Replication Introduces Additional Trust Boundaries

Every hop forwarding data shifts the accountability surface:

1. **Primary → replication channel:** who streams, what data classes, over which networks/regions?
2. **Replication channel → replica storage:** DBMS privileges, encryption, snapshots, admin controls?
3. **Replica → query consumer:** who runs `SELECT`, seeing which fields/records/tenants?
4. **Query consumer → derived store:** what enters BI/CSVs/caches/logs?
5. **Replica → recovery/backup:** can old copies resurrect records or reopen broad privileges?

### 4.1. Reader Endpoints Carry Zero Inherent Business Authority

A DNS name like `readonly.db.internal` reflects routing intent, not authorization guarantees. Business permissions must originate from **identity, claims, data-owner policies, and appropriate DB enforcement**.

### 4.2. "Inside the VPN" Is Insufficient

If any employee on VPN can query raw customer tables, your perimeter stays overly broad. Pair per-workload authentication, least privilege, managed secrets, network segmentation, DB permissions, and monitoring.

### 4.3. Cloud/SaaS Replicas Remain Data Processing Surfaces

Cloud providers manage underlying infrastructure, yet organizations still bear responsibility for **roles, support access, regions, snapshots, retention, logs, and configuration** under shared responsibility models. Never assume providers minimize contents for your business purposes automatically.

## 5. Replica Inventory and Ownership

An inventory should capture:

| Metadata | Illustrative Example | Why Needed |
| --- | --- | --- |
| `replica_ref` | `db/booking/reader-asia-1` | Uniquely identifies copy |
| `primary/source_ref` | `db/booking/primary` | Lineage |
| `replication_mode` | `PHYSICAL_STREAMING` | Clarifies data scope |
| `source_schema/version` | `booking-v8` | Tracks schema drift |
| `data_classification` | `CONTACT_PERSONAL` + `CONFIDENTIAL` | Guides protection |
| `approved_purpose` | `BOOKING_READ_SCALE` | Processing basis |
| Owner and technical custodian | `booking-data` / `db-platform` | Accountability |
| `read_consumers` | `booking-api`, `approved-reporting` | Identifies readers |
| Database roles | `api_reader`, `reporting_reader` | Least privilege |
| Tenant/row scope | Verified tenant and case scope | Isolation |
| Field/data exposure | Raw vs. projection/aggregate | Minimization |
| Region/zone/network | Approved private zone | Residency and reachability |
| Encryption/key policy | `DB_ENCRYPTION_V2` | Storage/transport controls |
| Backup/snapshot policy | `REPLICA_SNAPSHOT_POLICY_V2` | Copy lifecycle |
| RPO/lag expectation | Approved per use case | Freshness |
| Correction/deletion guard | `POLICY_WATERMARK_V2` | Stops stale unauthorized reads |
| Promote/failover policy | `READER_PROMOTION_V2` | Role transitions |
| Audit/log retention | `DB_AUDIT_MINIMIZATION_V2` | Evidence |
| `status`/`reviewed_at` | `ACTIVE` / reviewed | Governance |

### 5.1. Asset Scope Is More Than a Database Name

A replica often pulls schemas/tables outside the intended use case. An inventory stating "contains `appointments`" while overlooking **`users`, `support_notes`, `attachment metadata`, `credentials`, and `audit logs`** underestimates exposure.

### 5.2. Unknown Replicas Carry Zero Default Authority

If an unowned read endpoint appears in a cloud account or VM, restrict access and review source/classification—never hook it into BI with broad credentials just to probe data.

### 5.3. Replica Operators Differ from Data Owners

Platform teams own availability and lag; business data owners decide purpose/fields/retention; security governs identity/network; privacy/records authorities set lifecycle expectations. Having DBA admin privileges does not authorize DBAs to self-approve exports.

## 6. Classification and Scope: Replicas Inherit Source Risk

Because read replicas copy source records, classify based on **actual contents**, not the read-only flag.

| Source | Replica/Copy Content | Assessment |
| --- | --- | --- |
| Customer table with emails/phones | Physical replica holds identical bytes | Remains personal/linkable |
| Ticket notes | Same text on standby | Still carries hidden PII |
| Secret tokens in DB | Mirrored in WAL/physical replica | Still secrets; avoid storing if possible |
| Pseudonymized customer ID | Read models and joins | Remains linkable |
| Daily aggregate counts | Curated analytical subscriber | Evaluate group size/linkability |
| Encrypted columns | Ciphertext at rest | Keys and plaintext reads still need controls |
| RLS-filtered view | Filtered query outputs | Base disk storage holds raw source |
| Old snapshot | Point-in-time historical state | May hold modified/erased data |

### 6.1. Never Downgrade Labels Due to Replication

Never tag `replica=INTERNAL` when sources contain `CONFIDENTIAL` or `SECRET` data. Replicas can pose higher aggregate risk when combining sources or enabling bulk reads.

### 6.2. Reporting Rarely Needs Raw PII

If dashboards track daily cancellation rates, replicating the customer table **does not justify granting `SELECT` on `customers`**. Project strictly minimal fields via queries/views—or build a curated reporting store when replicating raw PII violates region/risk boundaries.

### 6.3. Free Text and Semi-Structured Fields

JSONB, logs, notes, and attachments frequently conceal emails/secrets despite benign column names. Field allowlists must inspect **nested paths and content**, never assuming `TEXT` is low-risk.

## 7. Least Privilege on Read Replicas

`SELECT`-only roles can still dump databases. Design privileges around **consumers/purposes** instead of handing out shared `read_all` accounts.

### 7.1. Suggested Role Matrix

| Role/Workload | Needs to Read | Must Not Hold |
| --- | --- | --- |
| `booking_api_reader` | API-scoped records and fields | Unfiltered full customer dumps |
| `schedule_aggregate_reader` | Approved aggregate/reporting views | Raw contacts/notes |
| `support_case_reader` | Assigned cases, approved fields | Other tenants/raw secrets |
| `analytics_projection_reader` | Approved data products/field sets | `SELECT *` on source tables |
| `replica_monitor` | Replication health metadata | Business rows |
| `export_worker` | Approved cohort/fields per manifest | Arbitrary SQL/recipients |
| `backup_operator` | Backups per operational duty | Ad-hoc customer browsing |
| `db_admin` | Controlled operational admin | Automatic data-use purpose |
| `auditor` | Scoped metadata/evidence | Raw PII by default |

### 7.2. Never Share One `report_readonly` Account Across Teams

When APIs, BI, and notebooks share one credential, attributing queries, revoking individual access, or flagging anomalies fails. Use **per-workload identities**, least privilege, secret rotation, and short-lived credentials where supported.

### 7.3. Role Inheritance and Privileged Bypasses

Never inspect direct `GRANT`s alone. Access stems from group memberships, ownership, `PUBLIC` grants, default privileges, and special roles. Audit **effective privileges** including `BYPASSRLS`, not solely role names.

### 7.4. Read-Only Transactions Are Not Access Controls

In Spring, marking a transaction `readOnly` or using a read-only connection typically affects routing/hints/write blocking depending on driver/DBMS. It **never constrains columns, tenants, or `SELECT` row counts**.

## 8. Row-Level Security and Tenant Isolation

Multi-tenant platforms cannot rely solely on client-chosen `WHERE` filters. Enforce **trusted tenant authorization** close to the data source.

### 8.1. Common Bypass Vectors

- API applies tenant filters, yet BI queries omit them.
- Reporting roles hold full-table `SELECT`.
- Shared service accounts lack active tenant context.
- Pooled sessions leak stale tenant context from prior requests.
- `JOIN`s match on `customer_id` while omitting `tenant_id`.
- `SECURITY DEFINER` views/functions execute under wide owner rights.
- Table owners or `BYPASSRLS` roles bypass RLS applied to app roles.
- Legacy ETL pipelines skip business authorization.

### 8.2. RLS Is a Conditional Defense Layer

PostgreSQL RLS filters rows by policy and role—yet verify:

- Is `ENABLE ROW LEVEL SECURITY` set on the table?
- Which exact roles are bound by the policy?
- Can owners, `BYPASSRLS`, or superusers bypass it?
- Do `SECURITY DEFINER` views/functions switch effective identity?
- Is `FORCE ROW LEVEL SECURITY` needed for table owners?
- What login role does the app connect with, and does it run `SET ROLE`?
- Do related tables carry matching policies and tenant joins?
- Do aggregates or side channels leak under your threat model?

Enabling RLS on one table never secures the whole platform.

### 8.3. Session Tenant Variables Are Not Security Boundaries Alone

Policies reading `current_setting('app.tenant_id')` in PostgreSQL work when **only a trusted backend sets tenant context post-authentication**. However, custom session GUCs offer **zero defense against SQL clients able to execute `SET` freely**. For direct user/analyst DB access, bind controls to authenticated DB identities/policies rather than mutable custom session settings.

### 8.4. Connection Pooling and Context Cleanup

If pools reuse connections from tenant A for tenant B, context must be set transaction-locally and **never leak across reuse**. Test rollbacks, nested transactions, async tasks, background workers, and real proxy/pool behavior.

## 9. Column-Level Minimization, Views, and Database Privileges

Securing replicas answers two separate questions:

1. **Does the data physically exist on replica disks?**
2. **Can consumers query that data?**

Views, grants, and RLS constrain question 2. Keeping sensitive bytes off target storage/regions altogether requires changing replication scope/source projections under question 1.

### 9.1. Views/Projected Datasets for Reporting

An aggregate view returning solely `report_day`, `status`, and `count` beats granting analysts raw `appointments`. Views still demand tenant/record scoping, small-group disclosure checks, and tight grants.

### 9.2. Never Confuse Views with Materialized Views

Logical views run queries on demand; materialized views persist snapshots, creating **separate physical copies** needing refresh, retention, permission, and deletion lifecycles. Either way, physical replicas still store underlying base tables.

### 9.3. Where Do Schema Objects Get Created?

In PostgreSQL physical hot standbys, DDL is normally disallowed during recovery mode. Deploy approved grants/views/policies on **primary via reviewed migrations so WAL replays them to standbys**. To emit a truly sanitized independent dataset, build a logical/ETL pipeline instead of expecting physical replicas to drop base-table columns.

### 9.4. RLS and View-Owner Semantics

By default in PostgreSQL, views evaluate underlying access/RLS under the **view owner**, depending on version and definition. `security_invoker` (on supported versions) flips checks to the caller, yet requires auditing base-table grants too. Never slap on `security_barrier` and assume caller tenant isolation is automatic—they solve different issues.

### 9.5. Masking Cannot Stay UI-Only

Dashboards may mask emails visually while replica queries still return plaintext. Enforce field projections/masking at the query/data layer or in curated data products, verifying exports and API payloads exclude excess fields.

## 10. Networking, Authentication, TLS, and Key Management

A broad-read replica exposed on an accessible network creates massive blast radius.

### 10.1. Network Segmentation

- Enforce private networking and narrow reachability.
- Restrict security groups/firewalls to authorized source workloads.
- Never open DB endpoints publicly without documented justification, controls, and approval.
- Avoid shared unaudited public bastions.
- Restrict egress from BI/notebooks to unknown external hosts.
- Verify reader endpoints, proxies, DNS records, and failover targets.

### 10.2. Database Authentication

- Assign distinct identities/privileges per workload.
- Manage secrets safely; never commit passwords in YAML.
- Prefer short-lived credentials or automated rotation where supported.
- Constrain replication roles, service roles, and privileged logins.
- Revoke credentials promptly when workloads or staff offboard.
- Audit logins and role changes safely without logging secrets.

### 10.3. TLS and Certificate Verification

Replication links, app-to-replica pools, and admin sessions must follow transport security policies. TLS never replaces authorization—encrypted connections to an over-privileged service account can still dump full tables.

### 10.4. Encryption at Rest

Volume/snapshot/DB encryption protects physical storage media, yet SQL roles authorized to query still receive decrypted plaintext. Audit KMS key policies, backups, replicas, and restore environments together.

### 10.5. Separate Replication Credentials from Reader Users

Replication accounts access WAL/change streams via specialized protocols and scopes; never reuse them for BI or APIs. Guard slot/subscription credentials as high-privilege data-flow secrets.

## 11. Replication Lag, Staleness, and Mutable Data

Read replicas **trail the primary**. Recently modified or deleted records may remain readable on replicas depending on lag and replication mode.

### 11.1. Three Distinct Moments

- **Source change committed:** primary commits update/delete.
- **Change transmitted/received:** replica receives bytes.
- **Change replayed/applied:** replica reflects changes in queries.

Never equate "network caught up" with "queries see fresh state." Many DBMSs distinguish receive lag from apply/replay lag.

### 11.2. Why Lag Matters Critically for PII

Suppose a customer updates `old@example.test` to `new@example.test`. API reads on primary see the new address, while lagging replica reads see the old one—potentially mailing notifications or exporting records to the wrong person. Similarly, source deletions, corrections, or access restrictions may not yet have replayed when consumers query.

### 11.3. Lag Cannot Be Measured Solely by Last Transaction Time

In PostgreSQL, `pg_last_xact_replay_timestamp` can appear "old" simply because primary had zero writes while the standby is completely caught up. Conversely, healthy zero-second lag metrics do not confirm a **specific policy change, deletion, or downstream sink** updated. Understand WAL LSNs, replay positions, heartbeats, and application watermarks before implementing freshness gates.

### 11.4. Do Not Apply Eventual Consistency Uniformly

Aggregate dashboards may tolerate approved delays. Conversely, **reads after revocation, right-to-correct/erase actions, authentication/authorization checks, consent/purpose evaluations, or recipient communications** often require fresher state. Route to **primary, await verified replay positions, or fail closed** per use case.

## 12. Read Consistency and Sensitivity-Driven Routing

Never point all `GET`/`SELECT` traffic blindly to replicas. Route by risk and semantics:

| Flow | Needed Consistency | Guidance |
| --- | --- | --- |
| Low-sensitivity aggregate dashboard | Policy-bounded staleness | Replica if scope/freshness pass |
| Internal reporting with approved delay | Bounded snapshot/lag | Replica/curated store |
| Immediately after contact edit | Read-your-writes | Primary or read-after-apply gate |
| Tenant/record permission check | Current authorized state | Authoritative policy/primary |
| Releasing PII export | Current scope + approval + version | Recheck source/policy pre-export |
| Post deletion/correction request | Freshness and deletion policy | Avoid stale replicas unconditionally |
| Hold/retention evaluation | Current authority, legal holds | Authoritative registry/primary |
| Incident deletion verification | Per-store, version-aware evidence | Replica 404 != full erasure |
| Search/AI derived data | Async downstream consistency | Lineage/consumer reconciliation |

### 12.1. Bounded Staleness Follows Policy and Source Guarantees

Some workflows tolerate delays under approved thresholds; others forbid **serving stale values** once edited/erased. Never declare a global "5-second" or "1-minute" universal standard.

### 12.2. Enforcing Genuine Read-Your-Writes

When clients `UPDATE` primary and immediately `SELECT` replicas, stale data may appear. Options include:
- Routing consistency-critical reads to primary.
- Tracking a commit watermark/LSN and waiting until replicas replay past it where supported.
- Maintaining verified session consistency tokens.

Test fallbacks, failovers, and timeouts thoroughly. **Never use fixed `sleep()` calls** as synchronization guarantees.

### 12.3. Never Resolve Authorization Exclusively from Lagging Replicas

If an account was locked or a grant revoked, querying a lagging replica for authorization keeps permitting access. Evaluate permissions using **current authoritative identity and policy state**, failing closed if freshness cannot be verified.

### 12.4. Stale Data Is Not Automatically a Breach

Yesterday's metrics in an approved reporting dashboard are normal unless obligations prohibit serving changed values in that workflow. Risk arises when **staleness violates purpose, permissions, or data-handling rules**.

## 13. Cross-Region Replicas and Data Residency

Managed databases can spin up replicas across Availability Zones or geographic regions. While improving latency and DR, cross-region replication places personal data in additional jurisdictions.

### 13.1. Elements Requiring Review

- Regions hosting primary and every replica.
- VPCs, security groups, and database endpoints.
- Replica backup/snapshot storage and object buckets.
- Cross-region replication transport and key handling.
- Cloud providers, subprocessors, and support access boundaries.
- Data classifications and residency/transfer agreements.
- Per-region read clients and export paths.
- Failover targets and application DNS.
- Decommissioning lifecycles when deleting replicas, clusters, or accounts.

### 13.2. Replicas Need Not Mirror Raw Data Near Users

If placing a raw replica near users cuts latency yet violates residency/transfer boundaries for IDs or health notes, evaluate **primary reads, sanitized data products, aggregates, tokenization, or bounded approved caches** instead of optimizing speed blindly.

### 13.3. Never Hardcode Legal Rules

Data localization and transfer requirements vary by data class, subject, role, contract, and applicable law. Technical docs cannot substitute for legal assessment: bind **legal/contract review refs** per data flow rather than assuming cross-region replicas are universally allowed or forbidden.

### 13.4. Catching Console-Created Regional Replicas

Infrastructure-as-code checks, policy gates, and posture monitoring must detect new replicas, regions, public endpoints, snapshot shares, and role grants. Ad-hoc console clicks must not silently expand processing scope.

## 14. Failover, Promotion, and Role Transitions

A standby can be **promoted to primary**, or managed services can swap writer/reader endpoints. That shifts security posture—not merely availability.

### 14.1. What Changes During Promotion

- Read-only endpoints start accepting writes.
- Workloads holding broad roles may perform mutations if granted.
- Routing, DNS, and proxies shift targets.
- Replication sources/sinks and backups reconfigure.
- Lag metrics and consistency baselines change.
- Reporting jobs continue running against the new writer under potentially unsafe rights.
- Logging, audit, and monitoring configs may lag behind the new role.

### 14.2. Failover Runbooks Need Data Protection Gates

1. Identify the new writer, reader topology, and authoritative state sources.
2. Verify role grants, RLS, identities, security groups, and TLS.
3. Confirm tenant isolation, field projections, and endpoint routing.
4. Reconcile current deletion, correction, consent, and hold decisions.
5. Test read-after-write and freshness gates.
6. Block reporting/exports until verified controls stand up on the new topology.
7. Verify snapshots, backups, and residency post-failover.
8. Record topology version, owner, approvals, and audit metadata.

### 14.3. Never Infer Write Rights from Hostnames

DNS aliases flip targets. Applications, DBAs, and checks must verify **actual DB role/recovery state, effective privileges, and routing** rather than trusting `-reader` suffixes.

### 14.4. Caught-Up Data Does Not Guarantee Current Policies

When policies live outside the DB, a promoted primary might consult stale policy caches. Sync authoritative identity/authorization states and enforce fail-closed checks.

## 15. WALs, Replication Slots, Logs, Snapshots, and Backups

Replica exposure goes beyond `SELECT`. Operational replication artifacts persist raw data and identifiers.

### 15.1. WAL/Change Streams

Write-ahead logs contain raw changes needed for redo recovery (or encrypted equivalents). Replication logins, slots, WAL archives, streaming endpoints, and subscribers belong in your **data inventory**. Never print raw WAL segments or logical payloads into incident logs.

### 15.2. Replication Slots and Extended Retention

Slow or disconnected subscribers force PostgreSQL to retain WAL segments longer via replication slots, adding storage pressure and extending change-data persistence. Monitor slot lag/retention with clear owners and playbooks—never drop slots recklessly if recovery guarantees break.

### 15.3. Query Logs and Diagnostic Tracing

Channels that accidentally duplicate data:

- SQL statements embedding literal emails/phones.
- Bind-parameter logging enabled in configs.
- Slow-query/`EXPLAIN` traces exposing personal predicates.
- Database error messages containing rejected row values.
- APM agents and ORM debug logs.
- CSV snippets inside notebooks or exception payloads.
- Support bundles and app heap/core dumps.

Enforce **parameterized queries, redaction, safe error codes, restricted logging, and evidence retention**. Query logs leak sensitive records even when zero tables are exported.

### 15.4. Replica Backups and Snapshots

Replica snapshots contain full raw sources, including older states since modified or deleted on primary. Audit retention, restore identities, key access, regions, and third-party handling. **Deleting a replica does not delete standalone snapshots or derived images created from it.**

### 15.5. Using Replicas to Seed Test Environments?

Cloning a production replica to staging does not sanitize PII into synthetic data. Whenever tests do not require raw records, use **synthetic fixtures** or reviewed sanitized datasets with independent access and retention—never turn dev environments into data dumps.

## 16. Analytics, BI, Caches, and Derived Copies

A reporting read replica branches into numerous downstream paths:

~~~mermaid
flowchart TD
    R["Read replica containing raw source"] --> Q["Reporting SQL"]
    Q --> A["Approved aggregate"]
    Q --> X["Raw SELECT / SELECT *"]
    A --> BI["Managed BI dashboard"]
    X --> CSV["CSV/Parquet scratch"]
    CSV --> ETL["Analytics warehouse"]
    ETL --> ML["ML feature store"]
    ETL --> RAG["Search/AI embeddings"]
    CSV --> MAIL["Email/vendor export"]
    ML --> B["Model checkpoints/logs"]
    RAG --> C["Prompt/cache/provider"]
    D["Data minimization and recipient policy"] --> Q
    D --> BI
    D --> ETL
~~~

### 16.1. Dashboards Rarely Need Full Tables

If you need monthly counts by status, **aggregate at the query boundary**. Never grant BI full-table `SELECT` and ask notebooks to drop emails at the end.

### 16.2. Raw Views vs. Curated Data Products

Curated subscribers/warehouses built from **allowlisted fields, approved records, and restricted purposes** cut transmitted/retained volume. Even aggregate outputs leave staging, CDC, DLQ, and metadata footprints requiring inventory.

### 16.3. Feature Minimization in AI Systems

If a no-show prediction model needs time buckets and bounded history counts, do not let training jobs pull full customer profiles and contact emails from the replica. Authorized model access never permits storing raw PII inside experiments, notebooks, or prompts.

### 16.4. Search/RAG Amplifies Replay Risk

Search indexes or embeddings built from replicas go stale after source corrections/deletions. Propagate deletions across **source → replica → ETL/index → caches/providers** with version lineage and per-sink verification. Embeddings are not automatically anonymous.

### 16.5. Query Result Caches and Materialized Views

Raw query outputs cached in BI tools, gateways, Redis, or DB result caches survive primary `DELETE`s. Enforce invalidation, TTLs, access/retention controls, and verification tests.

## 17. PostgreSQL: Auditing Roles and Effective Privileges

The queries below are **research/monitoring templates for authorized roles**—never run them casually on production or dump PII outputs into general logs. Verify compatibility with your deployed PostgreSQL version.

### 17.1. Inspecting High-Privilege Role Attributes

~~~sql
-- Requires appropriate operational privileges and approval.
-- Returns role metadata only; incomplete regarding full effective privileges.
SELECT
    rolname,
    rolcanlogin,
    rolsuper,
    rolreplication,
    rolbypassrls,
    rolinherit
FROM pg_roles
WHERE rolname IN (
    'booking_api_reader',
    'booking_reporting_reader',
    'replication_streamer'
);
~~~

Remember privileges flow from group memberships, DB/schema/table grants, ownership, and functions; checking boolean role flags alone never proves a role cannot read raw PII.

### 17.2. Checking Effective `SELECT` Privilege on a Table

~~~sql
-- Run in an authorized scope; role/table names are illustrative.
SELECT
    has_table_privilege(
        'booking_reporting_reader',
        'booking.appointments',
        'SELECT'
    ) AS can_select_raw_appointments;
~~~

`TRUE` does not tell which rows RLS exposes, and `FALSE` on the base table does not exclude access via views or `SECURITY DEFINER` functions. Test **actual principals and query paths**.

### 17.3. Inventorying Tables and Columns

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_schema IN ('booking', 'reporting')
ORDER BY table_schema, table_name, ordinal_position;
~~~

Schema catalogs do not uncover PII hidden inside free text or JSON; apply data classification and authorized profiling rather than dumping all rows unnecessarily.

### 17.4. Checking RLS Metadata

~~~sql
SELECT
    n.nspname AS schema_name,
    c.relname AS table_name,
    c.relrowsecurity AS rls_enabled,
    c.relforcerowsecurity AS force_rls
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'booking'
  AND c.relkind IN ('r', 'p')
ORDER BY n.nspname, c.relname;
~~~

Flags confirm configuration only—they **do not prove policies are correct** or enforced against real roles. Inspect policy expressions, owners, bypass roles, joins, and run negative cross-tenant tests.

## 18. PostgreSQL: Projected Reporting View

Creating an **aggregate view** on primary via reviewed migration so changes replay to physical standbys. All identifiers are synthetic.

~~~sql
-- ILLUSTRATIVE in a test environment / approved migration workflow.
-- Never run directly in production without impact review.

CREATE SCHEMA IF NOT EXISTS reporting;

CREATE VIEW reporting.appointment_daily_counts
WITH (security_barrier = true) AS
SELECT
    tenant_id,
    DATE_TRUNC('day', appointment_start_at)::date AS report_day,
    status,
    COUNT(*) AS appointment_count
FROM booking.appointments
GROUP BY
    tenant_id,
    DATE_TRUNC('day', appointment_start_at)::date,
    status;

-- Group role permissions for illustration; never hardcode passwords in scripts.
GRANT USAGE ON SCHEMA reporting TO booking_reporting_reader;
GRANT SELECT ON reporting.appointment_daily_counts
    TO booking_reporting_reader;
~~~

### 18.1. This View *Does Not Yet* Isolate One Tenant for BI Users

It exposes `tenant_id` and returns multi-tenant aggregates to anyone granted `SELECT`. An app with verified tenant scope might query:

~~~sql
SELECT report_day, status, appointment_count
FROM reporting.appointment_daily_counts
WHERE tenant_id = :verified_tenant_id
  AND report_day >= :start_day
  AND report_day < :end_day;
~~~

However, **relying on service-added `WHERE` clauses** fails if interactive SQL users can drop `WHERE`. Direct DB access demands **per-tenant roles, curated data products, or verified RLS**, not shared multi-tenant access.

### 18.2. `security_barrier` Is Not RLS

Depending on PostgreSQL version/config, `security_barrier` governs expression evaluation order—it **binds no caller identity and enforces zero tenant isolation**. Test actual DB roles, view owners, and RLS semantics.

### 18.3. Base-Table Privileges Must Still Be Restricted

If reporting roles retain direct or inherited `SELECT` on `booking.appointments`, the view is merely a convenience, not a boundary. Enforce boundaries through controlled `REVOKE`/`GRANT` migrations after checking impact on live jobs—never execute unreviewed bulk `REVOKE`s in production.

### 18.4. Views Do Not Remove Raw PII from Physical Standbys

Even with aggregate views, physical standbys still hold underlying base tables on disk. If residency or purpose bars raw PII from that region/zone, change your **replication architecture** rather than adding views alone.

### 18.5. Small-Group Aggregation

Buckets with `count=1` or overlapping filters expose individuals. Pair aggregate reports with disclosure controls and strict permissions—`GROUP BY` does not make data anonymous.

## 19. PostgreSQL: RLS Policies and Session Context — Accurate Warnings

Syntax below illustrates a **trusted backend-only access pattern**. Never apply verbatim where users hold arbitrary SQL access.

~~~sql
-- Mechanism illustration; requires real production authz/role design.
ALTER TABLE booking.appointments ENABLE ROW LEVEL SECURITY;

CREATE POLICY booking_tenant_read_policy
ON booking.appointments
FOR SELECT TO booking_api_reader
USING (
    tenant_id =
        NULLIF(
            current_setting('app.verified_tenant_id', true),
            ''
        )::uuid
);
~~~

### 19.1. Tenant Binding Must Originate Server-Side

Trusted backends authenticating actors and tenants can set transaction-local tenant context cleared on commit/rollback. Still, custom PostgreSQL GUCs like `app.verified_tenant_id` are unprotected from arbitrary SQL clients running `SET`. **Never use session settings as the sole boundary** when threat models include untrusted SQL clients.

### 19.2. Mandatory Production Safeguards

- Authoritative tenant/record scope from trusted identity/authz services.
- Zero ad-hoc SQL analyst access under this role.
- Restricted base-table and direct SQL privileges.
- Transaction-local/reset connection pool context handling.
- No superuser/`BYPASSRLS`/table-owner shortcuts outside design.
- Policy composition testing across `SELECT`s and joins.
- Evaluation of view owners, `security_invoker` (where supported), and functions.
- Audits covering policies, role grants, and schema versions.
- Tests for cross-tenant leaks, missing/null/invalid contexts, and pool reuse.

### 19.3. Fail-Closed RLS on Missing Context

With the example policy, missing `app.verified_tenant_id` evaluates `tenant_id = NULL`, matching zero rows normally. Still, test type casting, error paths, function execution, and real role privileges—never extrapolate full security from one passing query.

### 19.4. Owners and `BYPASSRLS`

Under PostgreSQL rules, superusers and `BYPASSRLS` roles skip normal RLS; table owners bypass RLS unless `FORCE ROW LEVEL SECURITY` applies (still subject to higher-privilege exceptions). Connect applications with minimal login roles rather than table owners or superusers.

## 20. PostgreSQL: Observing Replication Lag Accurately

### 20.1. From Primary: Sent and Replayed WAL Positions

~~~sql
-- Execute on PRIMARY under an appropriate monitoring identity.
SELECT
    application_name,
    client_addr,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    pg_wal_lsn_diff(
        pg_current_wal_lsn(),
        replay_lsn
    ) AS replay_bytes_behind
FROM pg_stat_replication;
~~~

`replay_bytes_behind` measures WAL byte offset, not guaranteed query delay in seconds across every record. Replicas may show NULL or omit subscribers depending on topology/replication type.

### 20.2. From Standby: Recovery and Replay State

~~~sql
-- Execute on physical STANDBY.
SELECT
    pg_is_in_recovery() AS is_standby,
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replay_commit_time;
~~~

An old timestamp can simply indicate an **idle primary**, not lag; never rely on it alone to decide whether PII is safe to serve post-deletion.

### 20.3. Freshness Gates Beat Fixed `sleep()` Calls

When reads must reflect recent PII changes:

1. System commits a source mutation or policy change.
2. Trusted logic records a **required version/watermark** bound to commit/transaction ordering semantics.
3. Prior to replica reads, the freshness gate checks whether the replica applied that required version.
4. Otherwise, read from primary under proper privileges or fail closed per policy.
5. Never extrapolate cluster lag health to mean external sinks (BI/caches/vendors) updated too.
6. Log metadata outcomes only—never raw emails or row contents.

**Caution:** Capturing a WAL LSN *before* commit as a post-commit fence fails under race conditions. Watermarks must rest on verified platform ordering/commit guarantees or transactional barrier rows, tested under concurrency, failovers, and promotions.

### 20.4. Monitoring Roles Need No Business Data Access

Dedicated monitoring roles read replication health metadata without `SELECT` on `customers`. Never hand monitoring agents superuser credentials for convenience.

## 21. Spring Boot: Routing Queries by Purpose and Freshness

Spring Boot apps can hold separate writer/primary and replica `DataSource`s. **Marking `@Transactional(readOnly = true)` does not route connections to replicas** unless actual routing logic is wired—and routing is purely infrastructure, not authorization.

### 21.1. Approved Read Flow

~~~mermaid
sequenceDiagram
    participant U as User/API client
    participant G as Spring authorization gate
    participant A as Current policy/primary
    participant F as Replica freshness gate
    participant R as Read replica
    participant P as Primary read
    U->>G: GET authorized booking summary
    G->>A: Verify actor/tenant/record/purpose
    A-->>G: Verified scope and required version
    G->>F: Evaluate freshness for scoped read
    alt Replica meets approved consistency
        F-->>G: Safe for replica route
        G->>R: Minimal projected query
        R-->>G: Authorized summary
    else Replica stale or unknown
        F-->>G: Stale/unknown
        G->>P: Primary scoped query if authorized
        P-->>G: Current summary
    end
    G-->>U: Minimal response
~~~

### 21.2. Java Skeleton: Separating Permissions, Sources, and Outputs

This is **illustrative architectural code**. `VerifiedScope`, `PermissionGate`, `ReplicaFreshnessGate`, and repositories are conceptual interfaces—not a runnable standalone app.

~~~java
public record SafeBookingSummary(
        String appointmentRef,
        String status,
        String dayBucket
) {}

@Service
public final class BookingSafeReadService {

    private final PermissionGate permissions;
    private final ReplicaFreshnessGate freshness;
    private final SafeBookingReplicaRepository replica;
    private final SafeBookingPrimaryRepository primary;

    public BookingSafeReadService(
            PermissionGate permissions,
            ReplicaFreshnessGate freshness,
            SafeBookingReplicaRepository replica,
            SafeBookingPrimaryRepository primary) {
        this.permissions = permissions;
        this.freshness = freshness;
        this.replica = replica;
        this.primary = primary;
    }

    @PreAuthorize("hasAuthority('booking:safe-summary:read')")
    public SafeBookingSummary getSummary(
            Authentication principal,
            String appointmentRef) {

        // Check current authoritative permissions, never relying on
        // potentially lagging replica state.
        VerifiedScope scope = permissions.requireCurrent(
                principal,
                appointmentRef,
                "BOOKING_SUMMARY_READ"
        );

        // Route to replica only when policy and required data version pass.
        if (freshness.mayReadReplica(
                scope.requiredSourceVersion(),
                scope.consistencyPolicyRef(),
                scope.verifiedTenantRef())) {

            return replica.findMinimalAuthorizedSummary(scope);
        }

        // Fallback still requires authorization; never bypass field/row policies.
        if (scope.allowsPrimaryFallback()) {
            return primary.findMinimalAuthorizedSummary(scope);
        }

        // Never serve stale data purely to boost availability.
        throw new DataFreshnessUnavailableException(
                "APPROVED_FRESHNESS_NOT_SATISFIED");
    }
}
~~~

### 21.3. Repository Responsibilities

Both primary and replica repositories require:

- Dedicated `DataSource`/credentials separate from privileged DBA roles.
- Explicit query projections—no `SELECT *` or full customer DTOs.
- Verified tenant/record authorization plus DB-level defense in depth.
- Parameterized queries without logging raw bound values.
- Identical contract/correctness tests across sources.
- Version checks, read timeouts, and safe retry rules.
- Zero raw PII emitted in metrics/logs on connection errors.

### 21.4. Never Fail Over Blindly to Lagging Replicas

If primary times out right after a user revoked permissions or corrected PII, never silently fall back to a stale replica just to "return something." Fallbacks must satisfy **approved business and consistency rules**—otherwise fail safely or wait per policy.

### 21.5. Async Contexts and Connection Pooling

Thread-local security contexts do not automatically propagate across async tasks. Propagate trusted scopes via signed/re-verified internal identifiers rather than client tenant IDs. Test pool recycling, transaction bounds, and dynamic routing failovers.

### 21.6. `readOnly` Annotations and Routing Reality

Never assume `@Transactional(readOnly = true)` guarantees replica routing. Transaction managers, routing `DataSource`s, open-session-in-view, nested transactions, and drivers interact subtly. Always **integration-test actual target endpoints** and fallback behavior.

## 22. Policy YAML for Read Replica Exposure

This is an **educational conceptual schema**, not ready-to-run PostgreSQL config, Spring YAML, or managed cloud DB settings.

~~~yaml
policy_id: DATABASE_READ_REPLICA_EXPOSURE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Database
topic: Read replica exposure
policy_version: 1
state: APPROVED_EXAMPLE

governance:
  data_owner_ref: team/booking-data
  platform_owner_ref: team/database-platform
  application_owner_ref: team/booking-api
  security_reviewer_ref: team/security
  privacy_retention_authority_ref: team/privacy-records
  approved_purposes_registry_ref: BOOKING_PROCESSING_PURPOSES_V3
  on_unknown_owner: RESTRICT_AND_REVIEW

replica:
  source_ref: db/booking-primary
  replica_ref: db/booking-read1
  replication_kind: PHYSICAL_STREAMING
  source_schema_registry_ref: BOOKING_SCHEMA_V8
  source_classification_registry_ref: BOOKING_DATA_LABELS_V4
  require_copy_inventory: true
  require_region_and_vendor_approval: true
  no_public_endpoint: true
  snapshot_and_backup_policy_ref: DB_REPLICA_BACKUP_V2
  replication_credential_policy_ref: DB_REPLICATION_IDENTITY_V2
  lifecycle_review_on_promotion: true

access:
  require_workload_specific_identity: true
  shared_read_all_credentials: FORBIDDEN
  least_privilege_database_grants: true
  require_verified_tenant_and_record_scope: true
  require_field_level_projection: true
  require_db_level_defense_in_depth: true
  prohibit_default_raw_dump_permission: true
  prohibit_bypass_rls_for_app_roles: true
  unsafe_adhoc_sql_access: DENY_OR_REVIEW
  missing_authorization_context: FAIL_CLOSED
  restrict_support_access: true

consumers:
  - consumer_ref: booking-api-safe-read
    purpose_ref: BOOKING_SAFE_SUMMARY_READ
    data_contract_ref: BOOKING_SAFE_SUMMARY_FIELDS_V2
    approved_consistency_ref: BOOKING_SAFE_READ_FRESHNESS_V2
    current_authorization_required: true
  - consumer_ref: booking-aggregate-report
    purpose_ref: BOOKING_MONTHLY_AGGREGATE
    data_contract_ref: BOOKING_AGGREGATE_FIELDS_V3
    approved_consistency_ref: REPORTING_BOUNDED_STALENESS_V2
    small_group_review_required: true
  - consumer_ref: replica-monitoring
    purpose_ref: DB_REPLICATION_HEALTH
    data_contract_ref: REPLICA_HEALTH_METADATA_ONLY
    business_rows_access: false

consistency:
  define_read_your_writes_requirements: true
  define_lag_or_version_bounds_per_purpose: true
  source_policy_and_revocation_checks: AUTHORITATIVE
  source_correction_or_deletion: REQUIRE_VERSION_GATE
  stale_or_unknown_replica: PRIMARY_OR_FAIL_CLOSED
  never_assume_health_timestamp_means_event_applied: true
  no_fixed_sleep_as_consistency_guarantee: true

network_and_crypto:
  network_segmentation_ref: DB_PRIVATE_NETWORK_V3
  transport_tls_policy_ref: DB_TLS_V2
  storage_encryption_policy_ref: DB_ENCRYPTION_V2
  key_access_policy_ref: DB_KEY_ACCESS_V2
  credential_rotation_policy_ref: DB_IDENTITY_LIFECYCLE_V2

data_minimization:
  allowed_business_fields_registry_ref: BOOKING_READ_PROJECTIONS_V3
  no_full_customer_dto_for_reporting: true
  no_select_star_for_sensitive_workloads: true
  sanitize_derived_reporting_copies: true
  raw_free_text_requires_review: true
  prohibit_replica_to_unapproved_ai_provider: true
  test_and_staging_use_synthetic_when_possible: true

lifecycle:
  source_retention_registry_ref: BOOKING_RETENTION_V3
  correction_and_delete_propagation_required: true
  downstream_sinks_inventory_required: true
  old_snapshots_restore_guard_required: true
  backups_and_wal_retention_ref: DB_LOG_BACKUP_RETENTION_V2
  no_unapproved_unbounded_replica_storage: true
  legal_hold_registry_ref: DB_DATA_HOLDS_V2

monitoring:
  replica_lsn_and_lag_monitoring: true
  privilege_drift_detection: true
  schema_and_field_drift_detection: true
  public_endpoint_and_region_drift_alert: true
  anomalous_bulk_select_and_export_alerts: true
  cross_tenant_negative_tests: true
  read_after_revoke_tests: true
  restore_reappearance_tests: true

evidence:
  store_raw_pii_in_audit: false
  store_tokens_or_credentials_in_audit: false
  record_replica_and_policy_versions: true
  record_scoped_query_and_freshness_decisions: true
  record_per_sink_correction_deletion_results: true
  missing_replica_evidence: PARTIAL_OR_UNKNOWN
  evidence_retention_ref: DB_ACCESS_EVIDENCE_RETENTION_V2

review_triggers:
  - new_replica_or_region
  - new_reader_or_reporting_role
  - db_grant_or_rls_policy_change
  - new_query_or_analytics_consumer
  - source_schema_or_classification_change
  - new_saas_or_etl_destination
  - backup_or_restore_or_promotion
  - change_in_consistency_requirements
  - sensitive_data_correction_or_deletion_flow
  - anomalous_access_or_incident
~~~

### 22.1. YAML Never Replaces Database Enforcement

Even if policy states `require_verified_tenant_and_record_scope=true`, consumers issuing raw `SELECT`s still leak data. Enforce grants/RLS, authentication, source projections, routing, tests, and monitoring.

### 22.2. No One Lag Threshold Fits All Data

`approved_consistency_ref` links to use-case-specific authority. Dashboards tolerate bounded lag; authorization checks and post-erasure reads demand current source state.

### 22.3. Policies Must Account for Physical Copies

Even after restricting raw `SELECT` grants, physical bytes persist in replica snapshots, WALs, and foreign regions. When obligations prohibit PII copies at that target, change architecture—not just privileges.

## 23. JSON: Replica Inventory and Safe-Read Evidence

~~~json
{
  "replicaRef": "db-booking-reader-demo-1",
  "sourceRef": "db-booking-primary-demo",
  "replicationKind": "PHYSICAL_STREAMING",
  "sourceSchemaVersion": 8,
  "classificationRef": "BOOKING_CONFIDENTIAL_PERSONAL",
  "approvedPurposeRefs": [
    "BOOKING_SAFE_SUMMARY_READ",
    "BOOKING_MONTHLY_AGGREGATE"
  ],
  "regionRef": "approved-private-region-demo",
  "endpointRef": "managed-private-read-endpoint",
  "readConsumers": [
    "booking-api-safe-read",
    "approved-reporting"
  ],
  "accessPolicyVersion": 4,
  "retentionPolicyRef": "BOOKING_REPLICA_LIFECYCLE_V2",
  "snapshotPolicyRef": "DB_REPLICA_SNAPSHOTS_V2",
  "freshnessPolicyRef": "READ_FRESHNESS_BY_PURPOSE_V3",
  "readAuditSample": {
    "requestRef": "req-demo-007",
    "useCaseRef": "BOOKING_SAFE_SUMMARY_READ",
    "verifiedTenantScopeRef": "tenant-demo-authorized-scope",
    "readSourceRef": "db-booking-reader-demo-1",
    "requiredDataVersion": 41,
    "observedReplayVersion": 42,
    "policyDecision": "APPROVED_FOR_SCOPE",
    "dataPayloadLogged": false
  },
  "limitations": [
    "read_audit_sample_only",
    "snapshots_and_vendor_sinks_require_independent_evidence"
  ]
}
~~~

### 23.1. Never Log Lists of Raw Customer IDs

Even `tenantRef` or version metadata can become linkable. Log scoped safe references under retention controls—never raw emails, phone numbers, or request bodies as "proof" of valid reads.

### 23.2. Freshness Assertions Must Come from Trusted Mechanisms

`requiredDataVersion`/`observedReplayVersion` must originate from **actual version/replication fences**, never client numbers or hardcoded booleans.

### 23.3. Replica Deletion Evidence Never Proves Whole-System Erasure

One replica passing scoped checks says nothing about snapshots, analytics, AI stores, vendors, or downloaded CSVs. JSON inventory supplements, never replaces, copy lineage.

## 24. Pseudocode: Policy-Enforced, Freshness-Aware Replica Reads

~~~text
readFromDatabase(actor, recordRef, purpose, requestedFields):
    principal = identityProvider.authenticate(actor)

    currentScope = authoritativeAccessPolicy.requireCurrent(
        principal, recordRef, purpose
    )
    dataClass = classificationRegistry.requireCurrent(
        currentScope.sourceRef
    )

    fieldSet = dataContractRegistry.requireApproved(
        purpose, dataClass, currentScope.allowedFields
    )

    if requestedFields not subset of fieldSet:
        return DENY("FIELD_OUT_OF_APPROVED_SCOPE")

    readRequirement = consistencyPolicy.requireCurrent(
        purpose, dataClass, currentScope.recordState
    )

    if readRequirement.requiresAuthoritativeRead:
        return primaryRepository.queryAuthorizedProjection(
            currentScope, fieldSet
        )

    replica = replicaRegistry.requireApprovedLocationAndIdentity(
        readRequirement, purpose, dataClass
    )

    if not replicaFreshnessGate.hasAppliedRequiredState(
        replica, currentScope.requiredVersion
    ):
        if readRequirement.allowsPrimaryFallback:
            return primaryRepository.queryAuthorizedProjection(
                currentScope, fieldSet
            )
        return DENY("REPLICA_FRESHNESS_UNVERIFIED")

    result = replicaRepository.queryAuthorizedProjection(
        replica, currentScope, fieldSet
    )

    return outputPolicy.validateAndMinimize(
        result, fieldSet, purpose
    )

onSourceCorrectionOrDeletion(change):
    verifySourceAuthorityAndScope(change)
    commitSourceMutationAndTrustedVersionBarrier(change)
    notifyReplicaFreshnessGate(change.requiredVersion)
    notifyOtherSinkOwnersForLineageCleanup(change.sourceRef)
    denySensitiveStaleReadsUntilRequiredStateObserved()
    recordMetadataOnlyOutcomes()
    if anySinkUnknownOrFailed:
        reportPartialWithOwnerAndRemediation()
~~~

### 24.1. When the Policy Engine Is Unreachable

Never silently fall back to reading raw replicas just because authorization is down. Return safe errors or degrade non-sensitive features according to risk—**fail safely**, never fail open.

### 24.2. Never Accept Raw Caller Queries

Callers pick strictly from **approved operations/fields** post-authorization; never execute client-supplied SQL text, table names, arbitrary `ORDER BY`, or inflated row limits under privileged replica roles.

### 24.3. Revalidate Mid-Flight During Long Reads

For long streaming queries or report exports where rights may change mid-job, enforce snapshot/permission re-evaluation rather than treating cursor tokens as perpetual credentials.

## 25. Corrections, Deletions, Retention, and Legal Holds

In data protection, state-changing events include:

- Correcting inaccurate values.
- Erasing no-longer-needed fields.
- Deleting records qualifying under retention schedules.
- Revoking consent/ending a purpose.
- Restricting processing while retention obligations apply (retention-only).
- Disabling users and revoking data access.
- Updating classifications or processing policies.
- Restricting vendor/analytics sharing.

### 25.1. "Deleted on Primary" Is Never Sufficient

A committed `DELETE` may not have replayed on replicas yet—and still persists across:

- Caches/query results.
- CDC/ETL consumers.
- BI materializations.
- Search/RAG indexes and prompt logs.
- Backups/snapshots.
- Downloaded CSV exports.
- Vendor/third-party copies.

Evaluate **all sinks per lineage and purpose**, never concluding system-wide deletion from primary row counts.

### 25.2. Read Safety Immediately After Deletion/Correction

After authorized PII deletion, APIs must not serve stale records from lagging replicas where policy forbids it. Route to primary, block reads, or enforce reliable version fences—defining **effective timing, lag bounds, and guarantees** explicitly.

### 25.3. Retention and Legal Holds

Copies may require preservation under valid obligations; never destroy held snapshots or WALs prematurely just to "erase immediately." Yet **retention-only** shrinks processing purpose—never let BI/AI keep mining evidence-held records.

### 25.4. WALs and Snapshots Do Not Mean Immediate Physical Erasure

With PostgreSQL physical replication and backups, old bytes are not immediately wiped from disk the instant `DELETE` replays. Storage, snapshots, and logs follow separate retention lifecycles; enforce restore safeguards and key/media hygiene.

### 25.5. Restore Guard

Before opening a restored DB/replica:

1. Isolate the restore environment from end users and exports.
2. Load current authorization, correction, deletion, and hold ledgers from authoritative sources.
3. Reconcile snapshot timestamps against source versions.
4. Reapply active decisions, blocking stale job/payload replays.
5. Verify tenant/row/field grants via negative read probes.
6. Check caches, analytics, and downstream connectors.
7. Document scope, limitations, and reviewer sign-off.
8. Open serving strictly after satisfying the approved restore gate.

### 25.6. Never Confuse "Zero Rows Found" with Physical Erasure

A `SELECT` returning 0 rows may reflect RLS filtering, transaction snapshots, wrong tenants, missing privileges, or non-existence. Verifying replica deletion requires **authorized verifier identity/scope, source version, replay position, and documented verification methods**—still proving nothing about backups or vendor copies.

## 26. Logging, Metrics, and Data Protection Evidence

Replica observability should track:

- Replica identity/topology version.
- Region and source references.
- Workload identity and query use-case class.
- Approval/policy/version references.
- Effective role/grant drift alerts.
- RLS/schema drift detections.
- WAL receive/replay health.
- Query errors/timeouts/primary-fallback counts.
- Anomalous high-volume `SELECT`/export events.
- Authorized negative cross-tenant test runs.
- Source correction/deletion propagation status.
- Snapshot/backup/restore posture.

**Never** log full SQL literals, raw records, emails, session tokens, or complete `SELECT` outputs into general metrics.

### 26.1. Bound Telemetry Granularity

Fine-grained tenant/customer IDs inside metrics create new linkability risks. Use safe aggregated counters, controlled references, strict ACLs, and retention; isolate granular incident telemetry under restricted workflows.

### 26.2. Healthy WAL Replay Does Not Equal Security

Green lag charts do not prove reader roles are tight, endpoints are private, snapshots stay unshared, or downstream ETL deleted erased rows. Require **multi-layer evidence and negative tests**.

### 26.3. Distinguish Exposure Risk from Confirmed Breach

A BI account holding overly broad `SELECT` constitutes an **exposure risk** even before proof of exfiltration. Inspect query/audit/network evidence honestly rather than assuming certainty either way when logs are missing.

## 27. Threat Model: How Read Replicas Leak Data

Threat models must examine **assets, actors, permission sources, data paths, replication behavior, consistency, and investigative limits**.

| Scenario | Root Cause | Impact | Control |
| --- | --- | --- | --- |
| Reporting role reads full `customers` | Broad grant/inheritance | Easy bulk PII extraction | Least privilege, projections |
| Public reader endpoint | Misconfigured security group | Expanded attack surface | Private networking, audits |
| Read-only treated as safe | Confusing no-write with no-read | Overlooked export exposure | Classification + read threat reviews |
| BI notebooks share generic login | Shared credential | Zero attribution | Per-workload identities |
| API reads another tenant | Missing trusted tenant scope | Cross-tenant disclosure | ABAC/RLS, negative tests |
| Spoofed RLS context | Mutable GUC via arbitrary SQL | Tenant bypass | Trusted DB identity, no direct SQL |
| View runs as privileged owner | `SECURITY DEFINER` semantics | Bypasses RLS/ACLs | View security reviews |
| Table owner bypasses RLS | Misconfigured runtime role | Policy-free raw reads | Separate logins, `FORCE RLS` |
| Query uses `SELECT *` | Schema drift | New emails enter reports | Explicit source projections |
| Nested JSONB raw PII | Top-level checks only | Oversharing | Recursive schema/content checks |
| UI masks while replica serves raw | Wrong control boundary | API/report leaks | Data-layer masking/allowlists |
| Replica lags post-`DELETE` | Delayed WAL replay | Expired records still served | Current state gate, primary fallback |
| Replica lags post-contact `UPDATE` | Missing read-your-writes | Emails/deliveries hit old address | Consistency policy |
| Revoked grants unreplayed | Stale authz lookup | Revoked user keeps access | Authoritative authz |
| Idle primary skews replay timestamp | Misreading `pg_last_xact_replay_timestamp` | False alerts/unsafe fallbacks | LSN + heartbeat semantics |
| Pre-commit LSN fence | Wrong fence capture timing | Stale reads slip past gate | Validated commit barriers |
| Primary outage fails open to stale replica | Availability-first fallback | Leaks stale sensitive records | Fail closed where required |
| Exposed replication stream | Over-privileged replication creds | Raw WAL exposure | Tight replication credentials |
| Stalled WAL retention slot | Disconnected subscriber | Retention bloat on artifacts | Slot/WAL monitoring |
| Unapproved cross-region replica | Ungoverned IaC/console click | Unreviewed data transfers | Region policy gates |
| Shared replica snapshot | Loose IAM/storage policy | Unauthorized full DB clone | Snapshot ACLs/audits |
| Staging cloned from prod replica | Convenience | Non-prod PII exposure | Synthetic or approved sanitization |
| Admin support raw reads | Broad operational access | Insider/accidental leaks | JIT access, auditing |
| SQL logs capture emails | Literal/bind logging | PII inside observability | Parameterize/sanitize logs |
| Replica CSV emailed to vendor | Unapproved recipient | Downstream exposure | Export contracts/DLP |
| ETL `SELECT *` to warehouse | Pipeline convenience | Unneeded PII duplication | Curated projections |
| Search index keeps stale PII | Missing deletion propagation | Record resurrection | Lineage + sink cleanup |
| Replica cache key lacks tenant | Shared namespace | Cross-tenant cache hits | Scoped keys/invalidation |
| Failover flips replica role | Promotion | Writer/reader auth shifts | Post-failover security gates |
| Reader DNS points to wrong cluster | Routing config drift | Wrong region/data queried | Endpoint identity checks |
| Replication account reused by BI | Credential reuse | Excessive privileges | Separate roles and secrets |
| Unmanaged materialized view with PII | Uninventoried derived copy | Orphaned raw copy | Catalog + lifecycle |
| Diagnostic logs record medical notes | Verbose trace mode | Sensitive telemetry | Access/retention policies |
| Backups keep deleted records | Snapshot lifecycles | Resurrection on restore | Restore ledgers and retention |
| Object versions persist in buckets | Only current object deleted | Hidden residuals | Version-aware inventories |
| "Zero rows" from RLS denial | Verifier lacks scope | False erasure claims | Independent scoped checks |
| High-volume `SELECT` unthrottled | Missing quotas/anomaly alerts | Bulk exfiltration | Query/rate/volume caps |
| AI embeddings pulled from replica notes | Purpose creep | Inferential leakage | Pre-ingest minimization |
| Reader schema labeled lower | Naming assumptions | Overbroad grants | Source classification inheritance |
| Group membership adds indirect grants | No effective-privilege audit | Privilege creep | Drift/effective privilege checks |

### 27.1. Permission Exposure vs. Confirmed Data Loss

A role capable of `SELECT *` on customers poses a **confirmed exposure risk**. Determining whether data was actually read or exported depends on access/audit/network evidence—never assume certainty either way when logs are incomplete.

### 27.2. Replication Speed Measures Health, Not Security

Zero lag can coexist with public endpoints, broad accounts, and raw exports, while well-secured replicas may accept several seconds of lag by design. Evaluate security posture and purpose **alongside** health charts.

### 27.3. Indirect Downstream Exposure

ML engineers might read only warehouse features sourced from a raw replica while notebook snapshots still preserve emails. Auditing replica SQL grants without tracking downstream data lineage misses major exposure paths.

## 28. 100-Test Verification Matrix for Read Replica Exposure

Execute tests with **synthetic multi-tenant fixtures and test identities** inside authorized sandboxes. Never query raw production PII just to "verify security" without strict necessity and approval. Record `PASS` alongside exact environment, version, and scope.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Reader endpoint created without owner | `RESTRICT`/`REVIEW` |
| T02 | New replica sits in unapproved region | Policy gate blocks |
| T03 | Physical replica labeled `PUBLIC` | Classification review fails |
| T04 | Physical replica stores raw contact columns | Inventory reflects reality accurately |
| T05 | Logical publication adds out-of-contract table | Scope drift blocked/reviewed |
| T06 | Logical subscriber drops `DELETE` semantics | Propagation test fails |
| T07 | Replica endpoint open to public network | Network posture check fails |
| T08 | DB listener accepts unapproved source IP | Firewall denies |
| T09 | Connection lacks policy-mandated TLS | Rejected |
| T10 | TLS skips server identity verification | Connection policy fails |
| T11 | Service secret hardcoded in repository | Secret scanner fails |
| T12 | Reader and replication share credentials | Role separation fails |
| T13 | Replica monitor runs as superuser | Least-privilege check fails |
| T14 | BI and API share `read-all` login | Identity policy fails |
| T15 | Reporting role granted full `customer` table | Effective privilege audit fails |
| T16 | Role inherits `SELECT` via group | Effective access flagged |
| T17 | `PUBLIC` holds `SELECT` on sensitive view | Privilege drift alert fires |
| T18 | App role holds `BYPASSRLS` | Fails |
| T19 | Table owner bypasses tenant RLS | Negative test fails |
| T20 | View runs under wider owner than caller | View/RLS review triggered |
| T21 | `security_barrier` view assumed tenant-safe | False assumption rejected |
| T22 | RLS disabled on sensitive table | Fails |
| T23 | RLS tenant context unset | Zero rows / safe denial |
| T24 | Untrusted SQL client executes `SET` tenant GUC | Security design forbids path |
| T25 | Connection pool retains previous tenant context | Cross-tenant test fails |
| T26 | Direct SQL client omits tenant `WHERE` | DB guard blocks or denies access |
| T27 | Booking API reads another tenant's appointment | Denied |
| T28 | Customers/tickets join omits tenant key | Cross-tenant query test fails |
| T29 | Single-case API user runs bulk query for all cases | Denied |
| T30 | Reporting view returns cross-tenant aggregates | Scope review triggered |
| T31 | `readOnly` transaction used as authz substitute | Security test fails |
| T32 | `SELECT *` into BI ETL | Source minimization fails |
| T33 | Schema adds `secondary_email` | Projection does not auto-expand |
| T34 | Nested JSONB contains raw phone | Recursive field policy catches |
| T35 | UI masks while replica API returns full email | Response test fails |
| T36 | Raw support notes fed into search pipeline | Purpose/content review triggered |
| T37 | Uninventoried materialized view retains PII | Lifecycle review fails |
| T38 | Aggregate report bucket contains one individual | Small-group disclosure review runs |
| T39 | Read-only role downloads 100k rows | Rate/export alerts trigger |
| T40 | Query logs raw token literal in DB logs | Audit minimization fails |
| T41 | ORM debug prints full result rows | Logging test fails |
| T42 | APM collector captures raw query params | Data-flow review flags |
| T43 | Replica query cache returns stale tenant data | Scoped cache test fails |
| T44 | Redis keys lack tenant partitioning | Isolation test fails |
| T45 | User updates email on primary, queries replica next | Read-your-writes policy honored |
| T46 | User erases PII before replica replays | Primary gate or fail-closed blocks |
| T47 | Permission revoked; lookup hits lagging replica | Authoritative state denies |
| T48 | Replica lag status unknown | Sensitive reads exceeding policy blocked |
| T49 | Replica healthy yet deletion event unapplied | Version gate detects gap |
| T50 | `pg_last_xact_replay_timestamp` old due to idle primary | Does not misclassify as lag |
| T51 | WAL bytes behind small while external policy sync lags | Refuses global currency claim |
| T52 | LSN fence captured pre-commit | Fails when transaction invisible |
| T53 | Replication stream reconnects post-timeout | Consistency state re-evaluated |
| T54 | Primary fallback lacks permission | Denied; zero bypass |
| T55 | Primary fails; API tempted to fall back to stale replica | Sensitive read fails closed |
| T56 | Reporting approves bounded staleness | Lag stays inside approved bound |
| T57 | Availability goals conflict with privacy guarantees | Policy handles explicitly |
| T58 | Long-running transaction open on replica | Snapshot freshness semantics verified |
| T59 | Read started prior to deletion commit | Evaluated against snapshot, no false claims |
| T60 | Replication backlog spikes | Alerts and notifies owner |
| T61 | Replication slot retains excessive WAL | Operational/retention review runs |
| T62 | WAL archives ship cross-region | Data transfer review runs |
| T63 | Managed replica created via cloud console | IaC/config drift alert fires |
| T64 | Replica snapshot shared to unapproved account | IAM/snapshot guard alerts |
| T65 | Replica backup preserves pre-deletion rows | Restore policy review triggered |
| T66 | Pre-deletion snapshot restored | Current deletion ledger reapplied |
| T67 | Restored instance opens API pre-revalidation | Gate test fails |
| T68 | Prod replica cloned straight to dev | Test-data governance fails |
| T69 | Synthetic fixture covers equivalent tests | Zero raw prod exports |
| T70 | Reader DNS flips post-failover | Endpoint identity and grants rechecked |
| T71 | Standby promoted to writer | Role/access/topology review runs |
| T72 | Failover bypasses masking view | Integration test fails |
| T73 | Failover invalidates policy watermarks | Read gate fails safely |
| T74 | Health monitor queries raw customer rows | Excessive-privilege check fails |
| T75 | Unregistered read consumer connects | Inventory/approval review fires |
| T76 | Analyst uses shared generic SQL login | Attribution/least-privilege fails |
| T77 | Service credentials revoked while pool stays open | Recheck/termination verified |
| T78 | Primary RLS change awaiting replica replay | Sensitive reads blocked until replayed |
| T79 | Classification downgraded without approval | Rejected |
| T80 | External BI export lacks data schedule | Denied/reviewed |
| T81 | Embedding pipeline reads raw replica notes | Minimization gate blocks |
| T82 | Source corrected while vector index stays stale | Downstream cleanup test fails |
| T83 | CDC replay resurrects deleted row | Version/tombstone guard blocks |
| T84 | Single warehouse misses delete event | Marked `PARTIAL` with owner |
| T85 | Backup object version preserves raw snapshot | Refuses "all copies erased" claim |
| T86 | Standby filesystem deletion claimed as physical erasure | False claim rejected |
| T87 | `SELECT` returns 0 rows due to RLS denial | Refuses deletion verification |
| T88 | Verifier lacks privileges in scope | Verification marked `UNKNOWN` |
| T89 | Vendor attests "done" without scope details | Assurance limitations demanded |
| T90 | Replica region has distinct cloud support staff | Access/vendor review required |
| T91 | TLS cited as substitute for row permissions | Security design fails |
| T92 | Encryption at rest cited as export control substitute | Fails |
| T93 | Source adds sensitive JSONB field; reporting view static | Output excludes raw field |
| T94 | Query plan/error prints PII literal | Log minimization fails |
| T95 | Emergency grant causes post-incident role drift | Revocation regression catches |
| T96 | Only one replica tested out of multi-reader pool | Coverage limits documented |
| T97 | Restore reinstates legacy role grants | Pre-open security gate catches |
| T98 | CSV download attempted post-revocation | Current delivery auth blocks |
| T99 | Replica `RUNNING` without role/field verification | Never auto-marked `COMPLIANT` |
| T100 | Dashboard needs aggregates yet raw replica sits in barred region | Architecture changed or restricted |

### 28.1. Test Layering

**Unit/policy tests:** purpose, classification, approved regions, roles, field sets, consistency rules, routing logic.

**Database integration tests:** real roles/grants, RLS, view-owner semantics, tenant joins, reader endpoints, connection pools, read-only behavior.

**Replication/freshness tests:** replay lag, source edits/deletions, read-your-writes, commit/version fences, idle-primary metrics, failovers.

**Downstream/lifecycle tests:** ETL, BI exports, caches/search/AI, WALs/slots, snapshots/backups/restores, resurrection checks.

**Security/governance tests:** networking, credentials, role drift, vendor transfers, logs, incident evidence, and contracts.

### 28.2. Passing Results Must State Exact Verified Scope

~~~text
TEST_ID: T46
ENVIRONMENT: isolated-postgres-replication-fixture
SOURCE_VERSION: source-demo-12
REPLICA_REF: replica-test-1
TENANT: tenant-demo-a
OPERATION: delete synthetic contact field at primary
REPLICA_STATE: intentionally delayed WAL replay
EXPECTED: sensitive API does not serve stale field
OBSERVED: authoritative permission + version gate routed primary
RESULT: PASS_FOR_TEST_SENSITIVE_READ_GATE
LIMITATIONS: real production network, snapshots and BI are not covered
~~~

Never inflate a sandbox replica pass into claiming all data across every storage tier is physically erased.

### 28.3. Tests Must Not Leak Real Data

Use synthetic emails like `contact.demo@example.test`, fake tenant rows, and test support notes. Never run negative tests that dump millions of live PII records into CI logs, screenshots, or query traces.

### 28.4. What Negative Testing Guarantees

A `DENY` on a replica proves **the tested access path enforced scope**. It does not prove privileged DBAs, backup operators, vendor snapshots, or alternate BI connectors are blocked. State coverage transparently.

## 29. Incident Runbooks: When a Read Replica Exposes Data

### 29.1. Incident A — Reporting Role Can Read the Entire Customers Table

**Scenario:** A dashboard service account is found holding full `SELECT` on `booking.customers`, exposing emails and support notes.

**Containment:**

1. Identify the active role, inherited grants, open sessions, and dependent workloads.
2. Restrict or revoke excess privileges through authorized change/incident channels.
3. If unauthorized access is suspected, isolate affected endpoints/credentials per risk.
4. Never dump additional raw customer rows just to "prove the role had access."
5. Preserve existing audit metadata and access traces per policy.

**Investigation:**

1. Trace whether privileges came from direct grants, groups, ownership, or `BYPASSRLS`.
2. Determine which principals/apps used the credential from available logs.
3. Audit replica regions, snapshots, BI/ETL/exports, and downstream copies.
4. Compare legitimate business scope against actually granted fields/rows.
5. Assess impact and notification duties with security/privacy/legal.

**Remediation:**

1. Split per-consumer identities and remove broad raw `SELECT`s.
2. Migrate dashboards to approved aggregate views/data products.
3. Verify RLS, view permissions, client query paths, and tenant isolation.
4. Review cached credentials, connection pools, and scheduled jobs.
5. Add privilege-drift monitoring and periodic access reviews.
6. Document exposure risk vs. confirmed access evidence honestly; never claim every customer was breached without proof.

### 29.2. Incident B — API Serves Stale Email Right After Customer Update

**Scenario:** A user updates their email on primary, yet APIs query a lagging replica—risking notifications or actions hitting the old address.

1. Temporarily route sensitive read paths to primary or reject stale reads per policy.
2. Determine commit/source versions, required consistency, and current replay state.
3. Check client/API caches, background jobs, and outbound send logs for stale usage.
4. Assess whether communications actually went to the wrong recipient rather than inferring from lag alone.
5. Audit watermark/fence logic; rip out `sleep()` workarounds.
6. Fix freshness gates/read-your-writes logic and add negative tests.
7. Test primary timeouts, replica lag spikes, failovers, and rapid consecutive edits.
8. Log evidence and owners without embedding raw old/new emails in tickets.

### 29.3. Incident C — Unapproved Cloud Region Replica Holds Personal Data

1. Verify replica identity, source, region, replication scope, and data classes.
2. Restrict access/replication per incident approval, accounting for availability/DR impact.
3. Never delete data governed by legal holds or retention obligations prematurely.
4. Audit snapshots, backups, monitoring logs, cloud support access, and cross-region copies.
5. Engage legal/privacy authorities on transfer and contractual obligations.
6. Architect compliant state: relocate, stop syncing, deploy sanitized subscribers, or remediate per policy.
7. Verify decommissioning/deletion with specific scope and evidence.
8. Add IaC/policy guardrails blocking unapproved regional replica creation.

### 29.4. Incident D — Snapshot Restore Resurrects Deleted Records

1. Isolate the restored environment; block user queries and export APIs.
2. Retrieve current correction, deletion, hold, and authorization ledgers from authoritative stores.
3. Match snapshot timestamp/source version against historical records.
4. Reapply current decisions in proper order without breaking legal holds.
5. Audit correlated copies across caches, ETL, BI, search/AI, and background queues.
6. Run negative read tests with authorized identities and verify replica freshness gates.
7. Never treat 0 rows under an unauthorized role as verified deletion.
8. Reopen only after passing the restore gate; log owner, evidence, limitations, and DR follow-ups.

### 29.5. Incident E — Failover Points Broad BI Access at New Writer

1. Confirm live primary and read endpoints post-promotion.
2. Throttle/suspend BI and export jobs running under unsafe post-failover roles.
3. Inspect effective grants, RLS, view-owner/definer behavior, authentication, and network bounds.
4. Check pools, proxies, DNS TTLs, and failover hooks.
5. Test query paths using synthetic cross-tenant checks and field allowlists.
6. Patch IaC, workload roles, failover scripts, and topology monitoring.
7. Inspect audits for accidental writes or raw exports without guessing.
8. Resume traffic only after policy sign-off.

### 29.6. Incident F — AI/ETL Copies Raw Support Notes from Replica

1. Pause or restrict pipelines streaming raw data outside purpose under valid authority.
2. Trace lineage: replica → staging → warehouse/notebooks → embeddings → providers/logs.
3. Identify data classes, record/tenant scopes, and actual recipients.
4. Review legal, contractual, and subprocessor terms with owners.
5. Deploy source-side projections, allowlisted fields, and purpose-bound feature contracts.
6. Dispose of raw staging, experiment artifacts, backups, and provider copies per policy.
7. Never claim models/providers "forgot" training/prompt data simply by deleting local files.
8. Add regression checks for new fields, PII in prompts, cross-tenant retrieval, and feature cleanup.

### 29.7. Incident G — Deletion Certified Based on Wrong Verifier Role

1. Halt issuing further deletion certificates covering the affected scope.
2. Inspect the verifier's identity, grants/RLS, tenant context, query plan, and source version.
3. Determine why zero rows returned: genuine absence vs. denied privileges, RLS, or lag.
4. Run an approved independent verification method with explicit scope and privileges.
5. Reconcile primary, replica replay positions, and downstream stores.
6. Update evidence schemas capturing actor, policy, source version, method, timestamp, and limitations.
7. Reissue corrected attestations if grounded, retaining provenance of the prior error.
8. Add regression tests distinguishing RLS/404 denials from true deletion verification.

### 29.8. Accountable Closure Statement Template

> **Reporting role privileges have been narrowed, effective privileges verified across primary and replicas in region A, and API tenant isolation verified within test scope. Region B replica snapshots and BI vendor copies remain under review. Available logs do not confirm or rule out historical out-of-scope downloads where audit trails are incomplete. Incident status: `PARTIAL_WITH_OWNER_AND_REVIEW`.**

Never publish "completely safe" closures while snapshots, vendors, or copies remain `UNKNOWN`.

## 30. Case Study: PostgreSQL Read Replica in a Multi-Tenant Booking Platform

**Hypothetical architecture:** Spring Boot, PostgreSQL primary and one physical standby, Redis, Kafka/CDC, data warehouse, BI, support SaaS, object backups, AI/RAG search, and a notification vendor.

Tables are classified internally using illustrative labels:

~~~text
appointments(
    appointment_id,
    tenant_id,
    customer_ref,
    appointment_start_at,
    status,
    contact_email,
    phone_number,
    free_text_notes
)

appointment_events(
    event_id,
    tenant_id,
    appointment_id,
    event_type,
    occurred_at,
    available_at
)

support_tickets(
    ticket_id,
    tenant_id,
    customer_ref,
    description,
    attachment_ref,
    status
)
~~~

### 30.1. Weaknesses in the Initial Architecture

- Physical replica carries full copies of all three tables.
- BI credential `report_readonly` holds full `SELECT` on raw `appointments` and `support_tickets`.
- Spring Boot routes all `GET`s to the replica—even seconds after a user edits their email.
- Tenant filtering exists only in controllers; standalone ETL queries omit filters.
- Support ticket notes hold emails yet are mislabeled "technical logs."
- A replica snapshot was restored into testing.
- Analytics CSV exports contain `customerRef` and `contact_email`.
- The data owner has no visibility into which regions the BI vendor stores files in.
- Replication lag spikes unpredictably during heavy batch updates.

### 30.2. Step 1 — Purpose Before Topology

| Consumer | Validated Purpose | Actually Needed Data |
| --- | --- | --- |
| Booking UI | Display schedules to authorized users | Approved booking summary and record scope |
| Reporting BI | Monthly booking totals | Month/status/count with small-group safeguards |
| Support team | Resolve assigned cases | Reviewed case-specific fields |
| Notification worker | Email current contact address | Authorized current email; no bulk BI dumps |
| Monitoring | Track replica health | WAL/lag/role metadata; zero business rows |
| AI/RAG | Retrieve permitted documents | Source ACLs, approved context; no raw dump of all notes |

### 30.3. Step 2 — Database Privileges and Output Projections

- APIs connect under narrow read roles querying approved fields and verified tenant/record scopes.
- BI reads aggregate views/data products instead of raw tables.
- Monitoring uses a dedicated metadata-only identity.
- ETL enforces approved source projections and external recipient contracts.
- Table owners, superusers, and `BYPASSRLS` are forbidden for routine app reads.
- View/RLS/`current_user` semantics are tested on the live PostgreSQL version.
- Redis and search caches isolate tenants and invalidate on corrections/deletions.
- Credentials and access reviews track workload identities rather than whoever provisioned the replica.

### 30.4. Step 3 — Source-Side Minimization

A monthly report needs only:

~~~sql
SELECT
    DATE_TRUNC('month', appointment_start_at) AS report_month,
    status,
    COUNT(*) AS appointment_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND appointment_start_at >= :from_time
  AND appointment_start_at < :to_time
GROUP BY DATE_TRUNC('month', appointment_start_at), status;
~~~

This query is illustrative and **does not automatically enforce record-level scope or block small-group inference**. Backend/DB policies must enforce actor/record scope, and if BI users run arbitrary SQL, parameterized `WHERE` clauses alone are insufficient.

### 30.5. Step 4 — Correctness Immediately Post-Edit

When a user updates their contact email:

1. Commit change on primary.
2. Advance a verified source/version barrier.
3. Notification workers read authoritative contacts under valid rights.
4. Booking UI routes to primary or waits on read-after-apply where read-your-writes applies.
5. Replica reporting tolerates approved bounded staleness for aggregates.
6. APIs never fail over to stale replicas on primary timeouts where policy forbids staleness.
7. Telemetry records replay lag, actual endpoint used, and outcomes.
8. Tests deliberately delay WAL replay in sandbox fixtures.

### 30.6. Step 5 — Erasure and Restoration

When a customer requests policy-governed data erasure:

1. Data owner determines purpose, retention, and legal hold scope.
2. Source mutation runs through trusted authority.
3. Replica freshness guards block stale reads whenever policy mandates current state.
4. ETL, BI, Redis, RAG, vendors, and exports are reconciled along data lineage.
5. Snapshots/WALs/backups adhere to approved lifecycles rather than blind destruction.
6. Restore tests reapply current deletion/correction ledgers prior to opening APIs.
7. Per-sink evidence records `VERIFIED_FOR_SCOPE`, `PARTIAL`, or `UNKNOWN`.
8. Never announce whole-system model/backup erasure just because primary `DELETE` succeeded.

### 30.7. Step 6 — Evaluating a New Regional Replica

- Confirm regional residency, transfer rules, and contract authority.
- Verify snapshot and KMS policies match data classification.
- Audit roles, networking, cloud support access, and endpoints.
- Confirm which consumers legitimately need reads in that region.
- Evaluate curated aggregates instead of raw physical copies.
- Model how failover/promotion affects privileges and lifecycles.
- Wire IaC policies and drift monitoring to spot unauthorized replicas.
- Never place raw physical replicas in unapproved regions just for lower latency.

### 30.8. Honest Status Reporting Example

~~~json
{
  "scopeRef": "booking-reader-demo-review",
  "primaryRoleReview": "VERIFIED_FOR_TESTED_ROLES",
  "replicaReadPathReview": "VERIFIED_FOR_TESTED_QUERIES",
  "tenantIsolation": "PASSED_SYNTHETIC_TESTS",
  "sourceCorrectionFreshnessGate": "PASSED_STAGED_LAG_TEST",
  "reportingDataProjection": "APPROVED_AGGREGATE_ONLY",
  "snapshotAndRestoreEvidence": "PARTIAL",
  "biVendorCopies": "UNKNOWN_PENDING_VENDOR_OWNER",
  "overallStatus": "PARTIAL",
  "limitations": [
    "No claim of physical erasure for all WAL or snapshots",
    "No direct assessment of every external recipient copy"
  ]
}
~~~

### 30.9. Value of Remediation

Good design rarely requires "banning read replicas." It **scopes why, where, and who may read**, matches consistency to purpose, minimizes raw fields leaving DBs, maintains correction/deletion lineage, and reports `PARTIAL`/`UNKNOWN` honestly while gaps persist.

## 31. KPIs and Governance Ownership for Read Replica Exposure

| Metric | Meaning | What Not to Conclude |
| --- | --- | --- |
| Replica inventory coverage | Share of replicas/regions tracked | Zero unknowns does not prove complete discovery |
| Unapproved region count | Replicas outside authorized regions | Region name alone does not settle legal compliance |
| Public/reachable endpoints | Network exposure surface | Private networking never replaces RBAC |
| Raw-table `SELECT` privileges | Roles able to read PII directly | SQL grants are not total exposure |
| Privilege drift events | `GRANT`/RLS/role shifts | Drift does not automatically mean malice |
| App roles with `BYPASSRLS` | Risk of tenant-policy bypass | Owners and definer functions still need checks |
| Workload identity coverage | Dedicated per-service credentials | Dedicated names can still hold wide rights |
| Tenant isolation negative tests | RLS/join/API cross-tenant denials | Testing one client skips alternate paths |
| Field minimization coverage | Queries/projections trimming unneeded fields | Physical storage still contains raw rows |
| Replica LSN replay delay | Operational freshness health | Low lag does not verify policy sync |
| Sensitive primary-fallback counts | Safe routing on lag | High counts may simply reflect strict consistency needs |
| Stale sensitive read incidents | Correction/deletion timing gaps | Average lag masks tail spikes |
| Read-your-writes pass rate | Consistency contract compliance | Must reflect real transaction boundaries |
| Unbounded reporting exports | Bulk-read exposure risk | Volume alone does not indicate abuse |
| Query/raw PII log exposure | Telemetry minimization | Metric stores also require retention |
| Replica role/snapshot reviews | IAM/DB privilege completeness | Paper reviews are not enforcement |
| Backup/restore reappearance tests | Post-restore ledger checks | Passing tests do not confirm physical erasure |
| WAL/slot retention anomalies | Stalled change-data persistence | Never drop slots blindly just to tidy metrics |
| Downstream correction propagation | BI/cache/AI policy sync | Healthy replicas alone are insufficient |
| Unknown copy/recipient backlog | Blind spots in data maps | Zero count may mean lack of visibility |
| Failover security test coverage | Promotion preserves boundaries | Sandbox passes do not guarantee production |
| Curated reporting adoption | Reduced raw BI `SELECT`s | Aggregates can still leak small groups |
| Vendor/region approval freshness | Active validity of sharing approvals | Legacy approvals expire |
| Unowned replicas | Assets missing accountable owners | Owners must hold real authority |

### 31.1. Role Accountability Matrix

| Role | Responsibility |
| --- | --- |
| Data owner | Sets purpose, field/record scope, and retention |
| Database/platform team | Manages topology, networking, roles, lag, backups, failovers |
| Application team | Enforces tenant authz, safe queries, routing/freshness |
| Analytics/BI owner | Governs report projections, exports, recipient lifecycles |
| Security | Reviews effective privileges, RLS bypasses, egress, incidents |
| Privacy/legal/records | Defines contextual processing/sharing/retention duties |
| Cloud/vendor owner | Manages regions, processors/subprocessors, snapshots, contracts |
| SRE/DR | Runs monitoring, failovers, restore guards, incident drills |
| AI/Search team | Tracks derived features, indexes, prompts, deletion lineage |
| QA | Executes multi-tenant negative, lag, restore, and role regressions |
| Auditor | Validates scope/evidence; never self-approves raw access |

### 31.2. Review Triggers

Trigger reviews upon adding replicas/regions, modifying reader roles, altering grants/RLS/views, changing ORM queries, onboarding consumers/connectors, evolving schemas/labels, changing purposes, running backups/restores/failovers, shifting API egress, updating vendors/cloud IAM, or spotting bulk-read anomalies.

### 31.3. Never Trade Privileges to "Optimize" Lag

Making a dashboard faster never justifies granting a role full-table `SELECT`. Tune indexes, build indexed aggregates, or publish curated data products instead—subject to data-owner and security sign-off.

## 32. 50 Common Mistakes with Read Replicas

1. **Calling a read-only database safe** without assessing bulk `SELECT`s.
2. **Spinning up a replica without a data owner, classification, or purpose.**
3. **Documenting "for BI" while failing to inventory replicated raw tables.**
4. **Assuming `-reader` DNS names always stay read-only.**
5. **Skipping privilege audits post-failover/promotion.**
6. **Placing replicas across regions solely for latency without transfer review.**
7. **Putting DBs on private networks while handing out shared `read-all` logins.**
8. **Ignoring inherited grants, `PUBLIC`, owners, or `BYPASSRLS`.**
9. **Assuming RLS still protects tables when apps connect as superuser.**
10. **Trusting `current_setting` tenant variables under untrusted SQL clients.**
11. **Forgetting to reset tenant context across pooled connections.**
12. **Assuming API `WHERE tenant_id` governs ad-hoc SQL tools.**
13. **Building aggregate views while leaving raw base-table `SELECT` open.**
14. **Confusing PostgreSQL `security_barrier` views with tenant isolation.**
15. **Ignoring view-owner and `SECURITY DEFINER` privilege evaluation.**
16. **Treating `@Transactional(readOnly = true)` as field/row security.**
17. **Granting analysts reporting roles without volume/export caps.**
18. **Allowing BI pipelines to run `SELECT *` against customer tables.**
19. **Overlooking newly added columns after source schema migrations.**
20. **Auditing only top-level columns while ignoring JSONB, free text, and attachments.**
21. **Believing UI masking sanitizes SQL replica queries.**
22. **Lowering classification tags on replicas simply because writes are disabled.**
23. **Assuming hashes or pseudonyms are automatically anonymous.**
24. **Skipping small-group disclosure reviews on aggregate reports.**
25. **Conflating raw disk storage contents with restricted view outputs.**
26. **Deploying raw physical replicas into barred regions and patching only `GRANT`s.**
27. **Neglecting replication credentials and WAL streams.**
28. **Failing to monitor WAL archives, replication slots, and retention bloat.**
29. **Misreading old `pg_last_xact_replay_timestamp` during idle primary periods as lag.**
30. **Assuming lag = 0 means external caches, BI, and vendors synced too.**
31. **Capturing WAL LSNs pre-commit as authoritative post-commit fences.**
32. **Using fixed `sleep()` calls instead of read-after-write consistency gates.**
33. **Reading stale replicas unguarded right after sensitive `UPDATE`/`DELETE`s.**
34. **Failing open to stale replicas during primary errors just to keep serving.**
35. **Evaluating authorization against replicas with unverified freshness.**
36. **Skipping tests where actor privileges revoke mid-flight.**
37. **Failing to test read/write behavior across failovers.**
38. **Overlooking snapshots and backups created from replicas.**
39. **Cloning production replicas into dev/test and calling it "test data."**
40. **Assuming deleting a replica erases all standalone snapshots and WALs.**
41. **Observing 0 rows under an RLS-blocked role and certifying deletion.**
42. **Equating single-replica verification with all-copy erasure.**
43. **Forgetting caches, ETL, BI, search, and AI derived copies post-deletion.**
44. **Reusing legacy replica approvals for brand-new AI/analytics purposes.**
45. **Sending raw PII from replicas to unapproved external model providers.**
46. **Logging SQL literals, emails, or full results in telemetry.**
47. **Running monitoring collectors under superuser credentials for speed.**
48. **Failing to clean up temporary emergency `GRANT`s post-incident.**
49. **Testing one replica and claiming all reader endpoints are locked down.**
50. **Collapsing availability, speed, and privacy into a single green KPI.**

## 33. Practical Exercise: Controlling Read Replica Exposure

**Scenario:** An enterprise runs a PostgreSQL primary, two physical read replicas (one in-region, one cross-region), a multi-tenant Spring Boot app, BI/analytics, Redis, Kafka, object backups, and AI/RAG. A reporting user holds broad `SELECT`, `GET` APIs default to replicas, several customers recently edited/deleted contact info, and analytics stores CSVs containing emails in object storage. Redesign controls without inventing global retention or lag constants.

### Task 1 — Definitions and Topology

Contrast primary, physical/logical replicas, curated analytics stores, caches, and backups. Draw a Mermaid diagram showing data paths, readers, storage regions, snapshots, and downstream sinks.

### Task 2 — Data Classification

List sensitive tables/fields present inside physical replicas. Assign data owners, classifications, purposes, and authorized recipients. Explain why read-only replicas still store raw PII.

### Task 3 — Read-User Threat Model

Credential `reporting_reader` holds `SELECT` on all booking customers. Distinguish read privileges, export capabilities, and authorized business use. Draft a role matrix showing effective privileges.

### Task 4 — Tenant Isolation

Design an authorization path using principals, tenant/record scope, column projections, and DB roles/RLS. Test tenant A querying tenant B, connection pool reuse, and arbitrary SQL dropping `WHERE`.

### Task 5 — RLS Caveats

Explain RLS bypasses via superusers, `BYPASSRLS`, and table owners alongside `FORCE ROW LEVEL SECURITY`. Explain why custom session variables fail when SQL clients are untrusted.

### Task 6 — Views vs. Bytes on Disk

Create an aggregate reporting view returning only day/status/count. Explain why views neither remove raw tables from physical replicas nor enforce tenant boundaries if roles can omit filters.

### Task 7 — Data Minimization

Where BI needs only monthly counts, write a source-projected query. Compare exporting full CSVs and dropping `contact_email` later against never materializing raw fields in the first place.

### Task 8 — Freshness Contracts

Define requirements for daily dashboards, `GET` right after email edits, post-revocation auth checks, sensitive exports, and deletion verification. Clarify where bounded staleness is safe versus where authoritative reads are mandatory.

### Task 9 — Lag Metrics

Use `pg_stat_replication`/`pg_last_wal_replay_lsn` queries to monitor health. Explain why `pg_last_xact_replay_timestamp` looks "stale" on idle primaries and why time lag cannot confirm specific deletion events replayed.

### Task 10 — Version Fences

Design a source commit/version watermark and freshness gate. Write tests for pre-commit LSN bugs, replica delays, primary timeouts, and read fallbacks—without fixed `sleep()` calls.

### Task 11 — Spring Boot

Draft a service skeleton combining `PermissionGate`, `ReplicaFreshnessGate`, primary/replica repositories, and a `SafeBookingSummary` DTO without passing full `CustomerDTO` objects containing raw notes/emails to reporting.

### Task 12 — Replication Credentials

Design separate DB roles for APIs, reporting, monitoring, and replication. Specify secrets handling, TLS, inherited grants, direct SQL restrictions, and rotation.

### Task 13 — Cross-Region Governance

A cross-region replica stores full raw contacts. Identify approval/contract/transfer reviews, cloud support scopes, snapshot/KMS policies, recipients, and when to replace raw physical replicas with curated data products.

### Task 14 — Failover Runbook

Simulate standby promotion. Write a pre-reopen checklist verifying writer/reader endpoints, topology, roles/RLS, authoritative states, connection pools, active deletion decisions, and export jobs.

### Task 15 — Backups and Restores

Restore a replica from a snapshot taken before record deletion. Design sandbox isolation, current deletion-ledger replay, negative tests, and safeguards preserving records under legal obligations.

### Task 16 — CDC/Analytics/AI

Map lineage across replica → ETL → BI CSV → feature store/RAG → vendor. Explain blocking excess raw PII, securing DLQs/logs, and propagating edits/deletions to sinks.

### Task 17 — Policy YAML

Write a policy covering purpose-bound readers, data classes, source/replica inventories, regional bounds, effective grants, consistency, encryption, backup/retention, failovers, evidence, and review triggers.

### Task 18 — Security Tests

Pick at least 25 scenarios from the 100-test matrix, covering cross-tenant leaks, RLS bypasses, view owners, schema drift, lag post-delete, read-your-writes, old snapshots, failover role drift, raw BI exports, and zero-PII audits.

### Task 19 — Incident Communication

Draft a stakeholder notice for an over-privileged reporting role: privileges narrowed, copies audited, presence/absence of download evidence, and regions/vendors still `UNKNOWN`—without asserting every customer was exposed or zero harm occurred lacking proof.

### Task 20 — KPIs and Owners

Propose metrics tracking replica inventories, effective `SELECT` grants, replay lag, stale sensitive reads, regional approvals, restore resurrections, raw ETL fields, and unknown downstream copies with execution and approval owners.

### Task 21 — Evaluating a "No Replica" Option

For a dashboard needing monthly aggregates, compare primary aggregate APIs, reduced-field materialized/reporting products, and full physical replicas across utility, risk, retention, and copy sprawl.

### Grading Rubric

| Criterion | Required Elements |
| --- | --- |
| Scope | Covers primary/replicas/copies and purposes accurately |
| Classification | Refuses downgrading replicas solely for being read-only |
| Authorization | Workload roles + tenant/row/field controls |
| RLS | Addresses role bypasses, session context, and view-owner nuances |
| Minimization | Aggregates/projects prior to materialization |
| Consistency | Defines freshness contracts and post-commit guarantees |
| Lifecycle | Covers source edits/deletions, WALs, backups, and restores |
| Downstream | Inventories BI/cache/search/AI/vendor copies |
| Auditing | Logs minimal metadata, zero raw PII |
| Testing | Multi-tenant negative, lag/failover/restore regressions |
| Claims | Separates `VERIFIED_FOR_SCOPE` from `PARTIAL`/`UNKNOWN` |
| Business judgment | Weighs alternatives avoiding new raw replicas |

## 34. Read Replica Exposure Acceptance Checklist

### 34.1. Inventory, Purpose, and Classification

- [ ] Every reader endpoint, standby, and subscriber records source, owner, and approved purpose.
- [ ] Physical replicas, logical subscribers, managed readers, curated stores, caches, and backups are distinguished.
- [ ] Inventories list source tables/schemas, raw fields, classifications, metadata, and derived assets.
- [ ] Physical replicas are never treated as sanitized solely for being read-only.
- [ ] Regions, networks, cloud support boundaries, and subprocessors are reviewed.
- [ ] Newly provisioned replicas/snapshots trigger data-transfer and permission reviews.
- [ ] Raw PII is never replicated to unapproved regions solely for latency gains.
- [ ] Data owners and technical custodians have clear responsibilities.
- [ ] All recipient, analytics, and AI consumers are scoped explicitly.

### 34.2. Database Access and Tenant Isolation

- [ ] Per-workload identities enforced; zero shared generic `read-all` logins.
- [ ] DB roles/grants audited across effective privileges and inheritance.
- [ ] No app reader holds unjustified superuser or `BYPASSRLS` attributes.
- [ ] Table-owner and `FORCE ROW LEVEL SECURITY` behaviors verified on target version.
- [ ] RLS policies tested using actual DB login roles, views, and functions.
- [ ] Authorization never relies on client-supplied tenants or spoofable custom GUCs.
- [ ] Connection pool tenant contexts never bleed across requests/jobs.
- [ ] Tenant/record/field authorization enforced server-side and at DB where appropriate.
- [ ] Application `readOnly` transactions never substitute for access control.
- [ ] Reporting roles hold zero out-of-purpose raw `SELECT` privileges.
- [ ] View projections cannot be bypassed via direct base-table grants.
- [ ] `security_barrier` and view-owner semantics are understood and tested.
- [ ] Ad-hoc SQL consoles and bulk exports enforce dedicated policies.
- [ ] Cross-tenant/cross-record negative tests run across both primary and replicas in scope.

### 34.3. Networking, Replication, and Consistency

- [ ] Reader endpoints sit inside approved private networks without unapproved public exposure.
- [ ] TLS transport, server identity checks, storage encryption, and key policies verified.
- [ ] Replication credentials isolated cleanly from business reader roles.
- [ ] WALs, replication slots, logs, and archives have owners and retention.
- [ ] Lag monitors track proper receive/replay/LSN semantics.
- [ ] Idle-primary replay timestamps are not misread as lag.
- [ ] Use-case-specific consistency policies replace single global thresholds.
- [ ] Post-write and post-revocation paths avoid unverified stale replicas.
- [ ] Sensitive reads enforce primary, verified-replay, or fail-closed gates.
- [ ] Watermark/commit fences tested against pre-commit LSN race bugs.
- [ ] Primary outages never drop security/freshness constraints automatically.
- [ ] DNS, proxies, and `DataSource` routing tested against live destinations.
- [ ] Failover/promotion triggers role, RLS, ACL, and topology revalidation.

### 34.4. Minimization, Lifecycle, and Downstream Targets

- [ ] SQL/reporting uses explicit field projections rather than full-table dumps.
- [ ] JSON, free text, and attachments evaluated for hidden PII.
- [ ] Aggregate outputs reviewed for small-group disclosure and linkability.
- [ ] BI, ETL, CSV exports, and vendor copies adhere to purpose/recipient rules.
- [ ] Caches and materialized views maintain TTLs, invalidation, and owners.
- [ ] Feature stores, search/RAG embeddings, and prompts track full lineage.
- [ ] Source correction/deletion decisions propagate per approved workflows.
- [ ] Legal holds and retention-only rules block destructive actions safely.
- [ ] Replica replay checked before serving sensitive post-edit queries.
- [ ] Backups/snapshots enforce clear ownership, access controls, encryption, and retention.
- [ ] Restores reapply current deletion/authorization ledgers before opening APIs.
- [ ] Test/staging use synthetic data whenever feasible rather than raw production clones.
- [ ] Decommissioning replicas never assumes snapshots, WALs, or vendor copies vanished too.
- [ ] Zero rows returned under RLS is never certified as physical deletion.

### 34.5. Auditing, Testing, and Governance

- [ ] Audits log role, use case, scope, version, and decision metadata safely.
- [ ] Raw SQL bound PII, result rows, tokens, and bulk exports stay out of telemetry logs.
- [ ] Alerts watch for public endpoints, privilege drift, bulk raw reads, and lag spikes.
- [ ] `UNKNOWN`, `PARTIAL`, and failed downstream sinks assign clear owners.
- [ ] Unit tests verify purpose, scope, projections, and routing decisions.
- [ ] DB integration tests verify live roles, RLS, and view semantics.
- [ ] Replication tests confirm post-commit freshness and stale-read denials.
- [ ] Chaos/failover tests confirm zero authorization bypasses.
- [ ] Backup restore tests confirm zero resurrection of out-of-purpose records.
- [ ] Downstream cleanup and resurrection checks cover BI, ETL, and AI sinks.
- [ ] Sandbox `PASS` results cite exact scope without extrapolating globally to production.
- [ ] Incident runbooks detail containment, evidence handling, remediation, and review.
- [ ] DBA/platform, data owners, security, privacy, and QA maintain explicit responsibilities.
- [ ] Re-reviews trigger on new replicas, roles, schemas, regions, consumers, vendors, or retention shifts.
- [ ] Specialized QA and live legal/contract checks run in dedicated review gates.

**Remember:** *Read replica exposure* is far broader than who can write to a standby. **Read-only instances can still store and serve raw `SELECT` access to all PII**, particularly on physical replicas. Reducing exposure requires governing **classification, approved purposes, per-workload DB roles, RLS/tenant isolation, field projections, private networking, credentials, replication lag, and source correction/deletion semantics**. Marking transactions `readOnly` or building tidy reporting views never substitutes for verifying **effective privileges and bytes at rest**. When routing sensitive queries to replicas, **freshness must be proven per use case** rather than guessed from lag graphs. And because snapshots, WALs, ETL, BI, caches, RAG, vendors, and restores retain independent copies, every conclusion must bind to **scope, authorized verifiers, methods, and limitations**; whenever evidence is incomplete, **`PARTIAL`/`UNKNOWN`** is far more accountable than claiming absolute safety or erasure.
