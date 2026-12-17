# Controlled Schema Migrations: Evolving Data Without Breaking Security Boundaries

## 1. Why Is a Schema Change a Security Architecture Decision?

An invoicing system originally served a single organization. After expanding into a multi-tenant SaaS platform, the team adds a `tenant_id` column to the invoices table. The migration succeeds, the application boots cleanly, and CRUD tests pass. However, some legacy rows lack a `tenant_id`; a query endpoint omitting a tenant filter accidentally returns invoices belonging to another organization. That is a data breach caused by **schema evolution lacking trust-boundary controls**, even though the database DDL statements were syntactically valid.

A **controlled schema migration** is a structured way of evolving data structures, constraints, relationships, and semantics through an observable, verifiable, and recoverable sequence of steps. The process must account for coexisting old and new application versions, historical data, dependent services, analytics tools, backups, and access policies. The goal is keeping the system operational **while** upholding security invariants before, during, and after the migration.

Within the **Secure Design Principles** module, this topic maps directly to:

- **Least privilege:** migration accounts hold only necessary permissions, scoped by environment and duration.
- **Fail-safe defaults:** unclassified or partially migrated records are never automatically treated as valid or public.
- **Defense in depth:** layered controls across APIs, services, databases, deployment pipelines, and monitoring.
- **Fail-secure error handling:** when a migration step fails, never widen access or silently drop constraints.
- **Trust boundaries:** tracking how data flows across tenants, systems, and contract versions.
- **Attack surface reduction:** removing obsolete columns, endpoints, compatibility paths, and temporary privileges once transitions finish.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish database schema migrations, data migrations, and API/event schema evolution.
2. Identify security invariants, dependency footprints, and backward-compatibility risks.
3. Design an **expand → migrate → contract** strategy for live traffic systems.
4. Plan backfills, historical data protection, validation, rollouts, and rollbacks.
5. Build CI/CD, IAM, audit, and operational controls around migrations.
6. Recognize when to halt rollouts, roll forward, or restore from verified backups.

## 2. What Does "Schema" Encompass?

A schema is not merely `CREATE TABLE` or `ALTER TABLE` scripts. It is the **structural and semantic data contract** relied upon across system components.

| Scope | Example Changes | Key Risks |
| --- | --- | --- |
| Physical database | Adding/dropping columns, indexes, foreign keys, constraints, partitions | Locks, downtime, data loss, altered access permissions |
| Data model | Moving values to new tables, tenant partitioning, normalizing IDs | Faulty mappings, cross-tenant leaks, historical integrity issues |
| API request/response | Renaming fields, changing types, toggling required/optional | Old clients misinterpret values or skip controls |
| Event/message | Changing payload shapes, versions, partition keys, or semantics | Old consumers break; replays overwrite newer state |
| Config/policy | Adding roles, status enums, policy versions | Overly broad grants, unsafe defaults, bypassed checks |
| Search/analytics | Rebuilding indexes, creating materialized views, changing warehouse schemas | Sensitive data exported into broader privilege domains |
| Encryption/identity | Changing ciphertext formats, key IDs, or subject IDs | Unreadable history, shifted privacy boundaries |

**Schema migration** alters the contract. **Data migration** transforms actual data to conform to that contract. They often coordinate yet differ: adding a column is a schema change; populating millions of rows is a data migration; verifying every row belongs to the right tenant is a **semantic and security check**.

### Four Success Criteria

1. **Compatibility:** active application versions read and write data accurately.
2. **Integrity:** no data is lost, duplicated, mis-linked, or misinterpreted.
3. **Security:** authorization, encryption, retention, and tenant isolation policies remain enforced.
4. **Recoverability:** clear options exist to pause, roll forward, revert apps, or restore data within realistic limits.

"Migration exited with code 0" proves only that a technical script finished—not that these four criteria hold.

## 3. Define Security Invariants Before Writing Migrations

An **invariant** is a condition that must always hold true, even while two schemas or two application versions coexist. It anchors design, testing, and stop conditions.

Example for a multi-tenant invoicing platform:

- Every invoice belongs to exactly one valid tenant.
- Unauthorized principals cannot read or update another tenant's invoices.
- `tenant_id` is never accepted blindly from client parameters; it binds to verified accounts and identities.
- Historical invoices lacking a resolved tenant **must never appear in normal query flows**.
- Migration never alters invoice amounts, currencies, payment statuses, owners, or issue timestamps.
- Deleted or retention-expired data must never be resurrected by backfills or replays.
- Encryption keys, AAD, and identifiers used for decryption remain compatible with historical records.

Some invariants require **transitional enforcement modes** during migration. For example, right after adding a column, legacy rows may lack `tenant_id`. The design must state explicitly: "unclassified records are accessible only to scoped backfill jobs; regular APIs deny them," transitioning later to "every record has a valid `tenant_id`."

### Sample Invariant and Evidence Table

| Invariant | Deployment Control | Verification Method |
| --- | --- | --- |
| No cross-tenant access | Tenant authorization at API and DB policy layers where applicable | Attempt principal A reading/writing tenant B records |
| No mis-linked relationships | Authoritative-source mapping, FKs/constraints | Join reconciliation with zero mismatched rows |
| No lost transactions | Idempotent backfill, concurrency controls | Compare counts, aggregates, and batch checksums |
| No extra PII in logs | Masking, logging only non-sensitive IDs | Inspect logs on errors and retries |
| No DDL privilege abuse | Environment-scoped IAM, approvals, time-bound credentials | Audit schema-change sessions |
| No deleted-data resurrection | Deletion markers/journals and replay guards | Test restores, rebuilds, and event replays |

Never just write "maintain security" in a change request; translate it into **concrete test assertions**.

## 4. Threat Modeling Migrations

Migrations create a sensitive window: schemas are in flux, deployment accounts carry elevated privileges, jobs touch bulk data, and errors often invite manual intervention.

### Assets to Protect

- Production and historical data—especially PII, payments, tokens, and secrets.
- Identity links connecting accounts, tenants, resources, and policies.
- Schema version lists, migration ledgers, deployment artifacts, and feature flag configs.
- Encryption keys, metadata, retention rules, and deletion states.
- Migration evidence: audits, approvals, execution logs, and validation results.

### Threat Actors and Attack Paths

| Threat Source | Scenario | Impact |
| --- | --- | --- |
| Operator mistake | Running production migration against staging/wrong tenant | Corrupted data, downtime, or data loss |
| Compromised CI/CD account | Modifying migration script to exfiltrate data or drop constraints | Broad data exposure, removed guardrails |
| Legacy app code | Writing with old semantics after new schema applies | Data loss or silent overwrites |
| Unvalidated backfill | Inferring tenant from email or untrusted field | Cross-tenant access |
| Dependent services | Old consumer misinterprets new field semantics | Faulty authorization or workflow state |
| Replay/restore | Reintroducing old, deleted, or outdated schema records | Data resurrection, corrupted state |
| Job retries | Re-executing non-idempotent transforms | Duplicate transactions, inflated balances, broken links |
| Emergency shortcuts | Disabling auditing or dropping constraints to "unblock" | Loss of control and forensic blind spots |

### Trust Boundaries to Map

1. Approvers and release tooling → migration-privileged accounts.
2. Old/new applications → database in transitional schema state.
3. Production → staging, backups, snapshots, and test environments.
4. Historical data sources → backfill jobs → target tables.
5. Event producers → brokers/schema registries → consumers.
6. Tenant A/B → shared databases, caches, search, and analytics.
7. Deleted data → backup/replay stores → index/warehouse rebuild pipelines.

**Rule:** every boundary needs identity, authorization, integrity, and semantic checks. Never assume data "already inside the system" is inherently trustworthy.

## 5. Classifying Changes by Compatibility and Impact

### Technical Compatibility Does Not Equal Security Compatibility

Adding an optional field may not crash old clients yet can still leak PII if serializers dump full objects. Conversely, adding a `NOT NULL` constraint improves integrity yet breaks older writers unaware of the new column.

| Change Type | Compatibility Profile | Controls to Consider |
| --- | --- | --- |
| Add nullable column | Usually easy if clients ignore unknown fields | Safe defaults; never treat `NULL` as "public" |
| Add index | Data contract unchanged | Watch locks, CPU, I/O, transactions, and latency |
| Add constraint | May reject legacy data or old write paths | Audit data first; validate in phases |
| Widen int → bigint | Affects apps and serialization | Check overflows, casts, ordering, and semantics |
| Rename column | Breaks callers referencing old name | Expand/compatibility bridge, then contract |
| Drop column | Data loss risk; breaks old clients | Dependency inventory, retention, backups, retirement schedule |
| Partition table or add tenant key | Impacts joins and authorization | Authoritative mappings, cross-tenant safeguards |
| Change enum/status | Old consumers lack new values | Define unknown/deny handling and version compatibility |
| Change API/event fields | Depends on consumers and compatibility rules | Explicit versioning, semantic and data-scope checks |
| Change encryption format | May break reading historical data | Key versions, AAD, algorithms, re-encryption plan |

### Two Separate Assessment Axes

- **Compatibility:** does it break legacy requests, queries, events, or binaries?
- **Risk impact:** does it affect permissions, identity, sensitive data, data loss, or hard-to-reverse states?

Adding a nullable `tenant_id` column is syntactically trivial yet carries **high security risk**. Ranking risk solely by DDL size misses what matters most.

## 6. Survey Dependencies Before Changing Anything

Before writing `ALTER TABLE`, map everyone reading/writing the schema and which versions remain live:

- Backend APIs, batch jobs, workers, and cron tasks.
- Legacy mobile/desktop clients that cannot update simultaneously.
- ETL pipelines, dashboards, reporting, search indexes, and materialized views.
- Event consumers, topic replays, CDC streams, and data lakes.
- Stored procedures, triggers, DB views, RLS policies, and ORM mappings.
- Backup/restore scripts, replication, DR tooling, and audit utilities.
- Operational accounts, ad-hoc queries, and partner integrations.

### Sample Dependency Matrix

| Consumer | Reads | Writes | Active Versions | Cutover Criteria |
| --- | --- | --- | --- | --- |
| Billing API | invoices, accounts | invoices | v1 and v2 | All requests derive tenant from verified session |
| Export worker | invoices | CSV files | v1 | Never export records missing tenant |
| Search indexer | CDC invoices | Search | v1 and v2 | Accurate tenant mapping, full rebuild complete |
| Warehouse ETL | Snapshots + events | Warehouse | v1 | Preserves deletions and retention |
| Mobile client | Invoices via API | No direct DB writes | Legacy versions | API maintains compatible contract or versions |
| DR restore | Snapshots + migration ledger | Restored DB | By checkpoint | Restore + migration replay + security validation |

A migration is safe only when **every affected consumer** has migrated or remains compatible under a tested contract. Infrequent jobs like month-end reports and DR drills often reveal breakages late.

## 7. Standard Pattern: Expand → Migrate → Contract

For zero-downtime or always-on systems, the standard pattern **expands the schema compatibly**, migrates data and traffic incrementally, validates, and finally removes obsolete structures.

~~~mermaid
flowchart LR
    A["Old schema serving traffic"] --> B["EXPAND: add compatible structures"]
    B --> C["WRITE/READ PATH: deploy new app safely"]
    C --> D["MIGRATE: backfill data in batches"]
    D --> E["VALIDATE: verify integrity and security"]
    E --> F["SWITCH: read/write via new contract"]
    F --> G["CONTRACT: tighten constraints, drop old paths"]
    G --> H["Monitor and close migration"]
    E -->|"Failed"| I["Halt / fix / recover per plan"]
    I --> D
~~~

### Phase 1 — Expand

- Add new columns, tables, or fields without breaking legacy applications.
- Create indexes and supporting structures using low-locking platform mechanisms.
- Prepare metadata, access controls, compatibility code, and telemetry.
- Never assign permissive defaults to records lacking complete metadata.
- Never drop old fields or enforce constraints that break historical data prematurely.

### Phase 2 — Migrate

- Update write paths so new records populate the new contract.
- Backfill historical records from provable mappings in small, idempotent batches.
- Handle concurrent live traffic, transitional states, and conflicts.
- Track unclassified records, failed rows, and sensitive relationships.
- Reconcile invariants and safely test reading via the new schema.

### Phase 3 — Contract

- Shift reads/writes fully only after proving data quality and compatibility.
- Tighten `NOT NULL`, foreign keys, unique checks, and policies in engine-appropriate order.
- Remove legacy read branches, dual-write code, compatibility endpoints, and migration privileges once unused.
- After an observation window, drop obsolete columns/tables/fields per retention and backup policies.
- Re-audit the entire attack surface to confirm no legacy schema access paths survive.

**Expand–migrate–contract does not guarantee zero downtime automatically.** DDL locks, large tables, deployment topologies, database versions, and driver metadata caching can still cause disruptions. Measure and test on your exact target platform.

## 8. Compatibility Strategy While Old and New Apps Coexist

Rolling, canary, or blue-green deployments can produce these combinations:

| Application | Schema | Requirement |
| --- | --- | --- |
| Old | Old | Baseline functioning pre-migration |
| Old | Expanded | Zero query/write failures; no unauthorized data exposure |
| New | Expanded | Works properly, writes new fields, preserves invariants |
| New | Contracted | New contract operates after legacy dependencies end |
| Old | Contracted | Usually unsafe; must be prevented via rollout gates |

Avoid dropping columns immediately after deploying new app code because traffic may still hit lagging pods or older jobs. Similarly, user-device API clients update on slower schedules than servers, requiring longer-lived versioning or translation layers.

### Read and Write Paths Need Explicit Rules

- **Read old + new:** during transition, prefer the new field if valid; fall back to the old field strictly within approved bounds.
- **Write new:** once deployed, new writes must populate the new structure; if dual-writing is needed, define atomicity and source of truth.
- **Temporary dual-write:** prone to drift across separate transactions or stores. Requires reconciliation and a sunset schedule.
- **Feature flags:** decouple code deployment, backfills, and feature activation; never use flags to disable authorization.
- **Unknown states:** for unclassified permission states, **deny or route to controlled triage** rather than inferring default permissions.

### Illustrative Compatibility Contract

~~~yaml
schema_version: 2
minimum_writer_version: 2
reads:
  prefer: tenant_id
  legacy_fallback: authorized_backfill_only
writes:
  tenant_id: required_for_new_records
security:
  unknown_tenant: deny
  cross_tenant_query: forbidden
retirement:
  requires_no_legacy_readers: true
  requires_validation_pass: true
~~~

This YAML illustrates a **deployment contract**, not syntax for a specific tool. Translate its rules into runtime checks, tests, and pipeline gates; storing YAML without enforcement adds zero protection.

## 9. End-to-End Example: Adding `tenant_id` to Invoices

**Assumed context:** a PostgreSQL database holds `accounts (id, tenant_id)` and `invoices (id, account_id, amount_minor, currency_code)`. Each invoice belongs to one account, and each account belongs to one tenant. Moving from single-tenant to multi-tenant, `invoices` needs its own `tenant_id` for filtering and authorization.

### Target Invariants

1. `invoice.tenant_id` must match the authoritative `tenant_id` of its parent account.
2. Every newly created invoice has a valid `tenant_id`.
3. Unmapped historical records are access-restricted and excluded from customer queries.
4. No query from tenant A reads or modifies tenant B's invoices.
5. `amount_minor` and `currency_code` remain untouched by the migration.

### Step A — Expand Schema

~~~sql
-- PostgreSQL illustration. Run in a controlled environment with
-- appropriate permissions and timeouts; do not copy blindly to production.
ALTER TABLE invoices ADD COLUMN tenant_id uuid;

-- CREATE INDEX CONCURRENTLY must run outside a transaction block
-- in PostgreSQL and still consumes I/O and lock-wait capacity.
CREATE INDEX CONCURRENTLY invoices_tenant_id_id_idx
    ON invoices (tenant_id, id);
~~~

At this point, old rows have `NULL` in the new column. **Never write API queries like `WHERE tenant_id IS NULL OR tenant_id = :tenant`**, as that exposes unclassified records to every tenant. Normal APIs must strictly match `tenant_id` against verified identity/authorization.

### Step B — Activate the New Write Path

The application derives `tenant_id` from the verified account relationship, never trusting a caller-provided `tenant_id` in the request body. Invoice creation runs inside an appropriate transaction to read the account and insert consistently. During transition, if tenant cannot be determined, **reject the write or route to a protected queue** per policy—never fill in a default tenant.

Illustrative pseudocode:

~~~typescript
async function createInvoice(actor: Principal, input: CreateInvoiceInput) {
  const account = await accounts.getAuthorizedFor(actor, input.accountId);
  if (!account?.tenantId) throw new SafeAuthorizationError();

  return database.transaction(async (tx) => {
    // Production transactions must verify relationship and policy at write time
    // to prevent TOCTOU if the account or permissions change concurrently.
    await tx.requireAccountTenantMatch(account.id, account.tenantId);
    return tx.insertInvoice({
      accountId: account.id,
      tenantId: account.tenantId,
      amountMinor: input.amountMinor,
      currencyCode: input.currencyCode
    });
  });
}
~~~

This pseudocode shows the security contract, not production completeness. Validate monetary amounts, currencies, idempotency, policies, transactions, audits, and race conditions for your stack.

### Step C — Backfill from an Authoritative Source

Never infer tenant from email domains, customer names, or unverified headers. Assuming `account.tenant_id` is the verified mapping, backfill from `accounts` in small batches. One PostgreSQL pattern:

~~~sql
-- Invoke repeatedly in short batch transactions, tracking processed row counts.
WITH batch AS (
  SELECT i.id, a.tenant_id
  FROM invoices AS i
  JOIN accounts AS a ON a.id = i.account_id
  WHERE i.tenant_id IS NULL AND a.tenant_id IS NOT NULL
  ORDER BY i.id
  LIMIT 1000
  FOR UPDATE OF i SKIP LOCKED
)
UPDATE invoices AS i
SET tenant_id = batch.tenant_id
FROM batch
WHERE i.id = batch.id
  AND i.tenant_id IS NULL;
~~~

Rows that fail to join or show conflicting relationships go into a **controlled exception list**. Never assign them to a shared catch-all tenant just to drive NULL counts down. Jobs must be idempotent, never overwrite verified values from new write paths, and emit aggregate checkpoints/counts without logging customer PII.

### Step D — Validate Before Tightening Constraints

~~~sql
-- Check records missing tenant assignment.
SELECT COUNT(*) AS missing_tenant
FROM invoices
WHERE tenant_id IS NULL;

-- Check tenant mismatches against the authoritative source.
SELECT COUNT(*) AS tenant_mismatch
FROM invoices AS i
JOIN accounts AS a ON a.id = i.account_id
WHERE i.tenant_id IS DISTINCT FROM a.tenant_id;

-- Check orphaned invoices without a matching account.
SELECT COUNT(*) AS missing_account
FROM invoices AS i
LEFT JOIN accounts AS a ON a.id = i.account_id
WHERE a.id IS NULL;
~~~

Count queries alone do not prove complete integrity. Verify live transactions during backfill, compare before/after monetary aggregates by group, run tenant A/B isolation tests, check API authorization, and verify index performance. Unmappable records need a business owner to resolve.

### Step E — Enforce Invariants in the Database

Once all writers are updated, backfill completes, and permissions pass, reinforce with constraints. PostgreSQL example:

~~~sql
-- Prerequisite: accounts(id, tenant_id) has a valid unique key.
-- Create that unique key/index separately using low-lock techniques.
ALTER TABLE invoices
  ADD CONSTRAINT invoices_account_tenant_fk
  FOREIGN KEY (account_id, tenant_id)
  REFERENCES accounts (id, tenant_id)
  NOT VALID;

-- Validate only after legacy rows are fixed and new writes comply.
ALTER TABLE invoices
  VALIDATE CONSTRAINT invoices_account_tenant_fk;

ALTER TABLE invoices
  ADD CONSTRAINT invoices_tenant_present_chk
  CHECK (tenant_id IS NOT NULL)
  NOT VALID;

ALTER TABLE invoices
  VALIDATE CONSTRAINT invoices_tenant_present_chk;

-- Evaluate SET NOT NULL separately after measuring locking for your engine/version.
ALTER TABLE invoices
  ALTER COLUMN tenant_id SET NOT NULL;
~~~

**Important:** a two-column `FOREIGN KEY` requires a matching unique/primary key on `accounts`; the script above **does not create** that prerequisite. `NOT VALID` constraints still check newly inserted/updated rows in PostgreSQL, so do not add them while legacy writers remain active. DDL locks and wait queues matter; split migrations, measure, set `lock_timeout`, and watch long-running transactions.

### Step F — Contract

Once legacy app versions are retired and new read/write paths operate cleanly:

- Remove fallback logic for reading untagged records.
- Remove temporary backfill code and any `tenant_id` edit privileges outside approved business flows.
- Update search, warehouse, export, and dependent consumers.
- Add or verify RLS if used by the architecture, ensuring policies bind accurately to principal and transaction context.
- Remove temporary flags, compatibility endpoints, migration credentials, and expired intermediate data.

Never drop legacy fields or paths until proving no clients or jobs still depend on them.

## 10. RLS and Authorization During Schema Changes

In multi-tenant databases, Row-Level Security (RLS) provides extra defense, provided its limits are understood:

- Application roles, views, and stored procedures must be reviewed for execution privileges.
- Superusers, table owners, or roles with `BYPASSRLS` in PostgreSQL can bypass RLS; configure and test roles explicitly.
- When setting tenant context on connection pools, prevent context leakage across requests; use transaction-scoped settings and reset cleanly.
- Application/API-level authorization remains necessary, especially for complex business rules.
- Records with `NULL tenant_id` or ambiguous mapping must be denied by policy, never treated as "global."
- Test joins, exports, background workers, and stored procedures separately.

Never deploy a migration and **globally disable RLS for the whole application** just to process historical rows faster. If backfill needs elevated rights, use a dedicated, scoped, audited, time-bound principal and environment.

## 11. Safe Data-Handling Rules for Backfills

Backfills scan millions of rows and can cause side effects even without further schema edits.

### 11.1. Idempotency and Checkpointing

Jobs can restart after crashes, timeouts, or failovers. Each step needs a predicate identifying **unprocessed** rows, or an idempotent transformation producing identical outcomes on retry. Persist checkpoints after committing work, never before. Avoid double-applying cumulative balance updates.

### 11.2. Batching and Load Throttling

Tune batch sizes, sleep intervals, concurrency, `lock_timeout`, and load thresholds from real measurements. Paginate using stable primary keys/indexes rather than large `OFFSET` scans. Monitor replication lag, CPU, I/O, lock waits, deadlocks, and API latency. Include a safe pause mechanism that never corrupts state.

### 11.3. Preserving Semantics

- Compare row counts, sums, and distributions per tenant before and after.
- Keep monetary amounts in exact integer minor units or fixed-precision decimals; never convert inadvertently to floating-point.
- Check timezones, character encodings, collations, Unicode normalization, and `NULL` semantics.
- Preserve IDs, transaction histories, referential links, and retention expirations.
- Verify key versions and encryption contexts before moving encrypted fields.
- For deleted records or pending deletion requests, never backfill from old snapshots in ways that resurrect data.

### 11.4. Handling Exception Records

Never patch conflicting records with `"unknown"`, `"global"`, or broad default IDs. Instead:

1. Log them to an exception catalog using internal IDs and reason codes, without copying full PII into tickets.
2. Restrict access/serving for unverified records.
3. Assign business owners to resolve mappings or confirm obsolescence.
4. Re-run validators after fixes and advance phases only once approved thresholds pass.

## 12. Concurrency: Dual-Write, CDC, Event Replay, and Races

### Dual-Write Is Not Magic Synchronization

During transition, apps may write to both old and new schemas. Across two separate databases or services, **there is no automatic distributed ACID transaction**. Partial failures cause drift.

Depending on the system, choose strategies such as:

- A single transaction when both fields reside in the same database and constraints allow.
- Designating a single **source of truth**; the secondary field is a rebuildable derivative.
- Transactional outbox or CDC for event publishing, paired with retries and idempotent consumers.
- Tracking versions/generations and resolving conflicts explicitly; never rely solely on message arrival order.
- Running periodic reconciliation with clear stop conditions and operational ownership.

### Backfills and Live Writes Need an Explicit Protocol

Suppose a backfill reads an old value at T1, a user updates the record at T2, and the backfill overwrites with T1's value at T3. Prevent lost updates via version checks, optimistic concurrency, appropriate locks/transactions, or CDC-triggered re-processing flags.

Never pick a mechanism purely for speed. Prove it preserves invariants across concurrent writers, replica lag, and retries.

### Event Replay and Schema Registries

- Never repurpose an existing field's meaning while keeping its name and type just to pass compatibility checks.
- Version event formats explicitly and test old producer → new consumer as well as new producer → old consumer where supported.
- Never reuse retired fields or enum values for new semantics.
- Handle unknown enums fail-securely, especially for authorization or payment statuses.
- Replayed events must never overwrite newer state or resurrect deleted records.
- Schema registries verify partial syntactic compatibility; **authorization policies and data semantics must still be tested separately**.

## 13. Controlled API and Event Schema Migrations

Database migrations often accompany API and event contract changes—for instance, replacing `owner_id` with `tenant_id + actor_id` while old clients still send `owner_id`.

### Versioning Strategies

| Strategy | When to Use | Considerations |
| --- | --- | --- |
| Add optional field | New field does not alter legacy semantics | Check serialization and PII exposure |
| Add API version | New contract breaks legacy behavior | Set support/sunset windows and authorization rules |
| Adapter/translation layer | Old clients cannot upgrade immediately | Adapters must enforce policy, never bypass it |
| Event version + schema registry | Multiple independent consumers | Test historical reads and event replays |
| Short-window dual-publish | Phased consumer migration | Prevent duplicate processing; schedule old version shutdown |

### Overlooked Semantic Shift Examples

An older API version has `is_admin` (boolean). The new version switches to `permissions` (a scope list). An adapter must not translate `is_admin = false` into "all non-admin permissions" if the new model requires explicit roles. Missing or undetermined values must map to **least privilege or denied status**, per pre-defined policy.

Likewise, if an event adds `visibility = public/private`, letting old consumers default missing values to `public` leaks data. Verify contracts across versions and enforce safe fallbacks.

## 14. Migrating Sensitive Data and Encryption

Changing identifiers, cryptographic schemes, or storage domains can temporarily expand exposure.

### Core Controls

- Never dump sensitive data into temporary plaintext CSVs unless strictly unavoidable.
- Run transformations inside controlled environments; restrict read and export permissions.
- When re-encrypting, manage key IDs, key versions, nonces/IVs, tags, AAD, and format versions rigorously.
- Never log plaintext, secrets, access tokens, or customer data in CI logs, traces, or exceptions.
- Encrypt transport channels, lock down temporary storage, and enforce cleanup after completion.
- Ensure data remains recoverable in the new format; retain old keys/versions while valid legacy ciphertext exists.
- Respect retention and legal-hold rules; migrations must never inadvertently extend retention windows.
- Protect newly added sensitive fields across APIs, audits, analytics, search, and backups just like legacy fields.

### Plaintext-to-Ciphertext Migration

A safe flow generally: adds ciphertext and metadata columns; deploys new writers storing ciphertext; backfills in batches via scoped KMS/crypto services; verifies decryption via canaries; switches read paths; stops plaintext writes; and finally purges plaintext per policy while checking replicas/backups. During transition, **both plaintext and ciphertext may exist**, so minimize the window and avoid granting every service read access to both.

**Never treat adding encryption as retroactively fixing prior exposure**: if plaintext was already exported or logged earlier, remediate those copies too.

## 15. DDL and Migration Privileges: Least Privilege in Deployment

DDL requires higher privilege than routine CRUD. If every runtime service holds `ALTER/DROP` rights, compromising one service risks schema tampering or dropped constraints.

### Illustrative Responsibility Model

| Role | Needed Permissions | Should Not Have by Default |
| --- | --- | --- |
| Request-serving app | Scoped `SELECT/INSERT/UPDATE/DELETE` per resource and policy | `ALTER`, `DROP`, `BYPASSRLS`, bulk exports |
| Migration runner | Approved DDL on target schema during deploy window | Standing cluster-wide superuser privileges |
| Backfill worker | Scoped read/write on specific tables/columns per session | Unrestricted read access to all tenants' PII |
| Reviewer/security owner | View diffs, threat models, evidence | Automatic execution rights for changes |
| Incident operator | Halt, approved rollback, trigger runbooks | Unbounded, unaudited privileges |

In many databases, DDL requires an owner role or elevated rights. When statement-level restriction isn't possible, restrict **time window, identity, environment, execution channel, account, and approvals**, with full logging and change control. Never commit production passwords or keys to repositories for CI use.

### Safe Delivery Pipeline

~~~mermaid
flowchart TD
    A["Reviewed migration commit"] --> B["Static analysis and policy checks"]
    B --> C["Test with synthetic sensitive schemas/data"]
    C --> D["Dry run / measure locks and timing on representative clone"]
    D --> E{"Risk review and approval"}
    E -->|"Failed"| X["Block and request changes"]
    E -->|"Passed"| F["Grant temporary migration privilege"]
    F --> G["Expand rollout with telemetry and stop conditions"]
    G --> H["Backfill + reconcile + security tests"]
    H --> I{"Gates passed?"}
    I -->|"No"| Y["Halt/fix/recover per runbook"]
    I -->|"Yes"| J["Contract + revoke temporary privileges"]
    J --> K["Audit, monitor, close change"]
~~~

For sensitive production data, prefer synthetic or anonymized datasets for load tests; production clones require matching policies, isolated environments, access controls, and safeguards. Never scatter production snapshots onto personal laptops to test migrations.

## 16. Migration Ledgers, Integrity, and Controlled Change

Migration tools typically record history via version/changelog/checksum tables; operate them safely:

- Migration names/versions must be unique and immutable.
- Never edit an already-applied production migration file if doing so invalidates checksums and diverges environments; ship a new forward migration through review.
- Permit only one migration runner/writer per target schema at a time; prevent competing pipelines from racing.
- Use migration locking/coordination while handling stale locks after crashes.
- Record approver, commit/build ID, execution timestamp, environment, outcome, and verification checks.
- Checksums catch accidental edits yet do not prove code is secure; code reviews and pipeline integrity remain essential.
- Send high-privilege audit logs to channels the executing principal cannot alter.

Ad-hoc admin edits create **schema drift**, breaking future automated migrations or corrupting data. Detect drift before applying migrations and restore alignment with the approved source of truth.

## 17. Multi-Version Compatibility and Security Testing

### Minimum Test Matrix

1. **Old application + expanded schema:** old build does not crash or bypass policies.
2. **New application + expanded schema:** new writes populate metadata and enforce controls.
3. **Mixed versions:** rolling deploys create no malformed records or writer races.
4. **Historical data:** legacy rows, `NULL`s, type anomalies, orphan relations, untagged tenants.
5. **Backfill restart:** re-running after crash, duplicate messages, or timeouts remains idempotent.
6. **Authorization:** tenant A cannot read/write tenant B via APIs, exports, search, or jobs.
7. **Constraints:** FKs, uniqueness, and checks hold after data conversion.
8. **Application rollback:** older binary remains safe while rollback is permitted.
9. **Data restore:** backups and migration ledger restore within RTO/RPO.
10. **Security telemetry:** logs omit sensitive plaintext, audits are complete, alerts trigger on invariant breaks.
11. **Performance:** p95/p99 latency, lock waits, replication lag, and backfill duration stay within bounds.
12. **Event replay:** schema consumers and version checks never emit out-of-scope or resurrected data.

### Write Meaningful Tests, Not Just Syntax Checks

Testing that adding a column succeeds is far too shallow to catch tenant bugs. Test datasets should include at least:

- Two tenants with similar invoice IDs.
- A record missing tenant awaiting mapping.
- An account that changed state or was locked.
- An invoice with broken account linkage to exercise exception handling.
- An old record under deletion/retention rules.
- Both legacy and new API/event versions.

For financial data, reconcile aggregates by tenant and currency rather than row counts alone. For encrypted data, use canary decrypts or scoped checks—never dump plaintext broadly just to "compare checksums."

## 18. Observability and Stop Conditions During Migration

Large migrations require dashboards and explicit thresholds—not a single `"Migrating..."` log line.

| Metric | Meaning | Intervention Trigger |
| --- | --- | --- |
| Rows processed / remaining | Backfill progress | Stalled unusually long |
| Null / orphan / mismatch count | Records failing invariants | Stops dropping or new mismatches appear |
| Cross-tenant authorization failures | Policy isolation checks | Unexpected spike or canary violation |
| Write/read error rate | Application impact | Breaches SLO or triggers version errors |
| p95/p99 API latency | Response impact | Locks or I/O causing degradation |
| DB lock wait / deadlocks | DDL and backfill contention | Excessive waits or rising deadlocks |
| Replication lag | Follower/CDC delay | Falling behind or desynchronizing |
| Dual-write divergence | Drift between old/new contracts | Growing or unreconciled drift |
| DLQ/replay backlog | Consumers failing to parse events | Exceeds threshold, stale downstream data |
| Sensitive data exposure signals | PII in logs/exports, wrong permissions | Halt immediately and investigate |

**Stop conditions** must be pre-defined: e.g., cross-tenant canary returns unauthorized data, mismatch count rises, error rate breaches limit, replication lag spikes, or data loss appears. Exact numeric thresholds depend on system SLOs and real load. For severe security flaws, halt immediately even if performance metrics look healthy.

Separate permissions to pause a migration from permissions to bulk-edit data. On-call responders need a tested **pause/disable rollout** control while preserving audit logs and state for remediation.

## 19. Rollback, Roll-Forward, and Practical Limits

Not every migration can be cleanly reversed with a "down" script. Once a column is dropped or a lossy transform runs, recreating the column cannot restore lost values.

### Recoverability Levels

| Change Type | Typical Viable Recovery | Limitations |
| --- | --- | --- |
| Added unused column | Disable feature, leave column in place, clean up later | Dropping column may need a separate migration |
| New read path deployed | Toggle flag / revert app to compatible version | Safe only if schema and data remain compatible |
| Idempotent backfill | Pause, fix faulty mapping, re-run | Requires mapping audit and correctness verification |
| Added constraint | Drop/adjust constraint via approval if needed | Never break security boundaries just to proceed |
| Lossy type conversion | Restore from backup/authoritative source or roll-forward with mapping | Full DB restore may lose recent commits |
| Dropped column/table | Restore data from trusted backup or replica | Must account for RTO/RPO, new writes, and retention |
| Authorization incident | Halt traffic/feature, restore policy, audit access | Cannot un-expose leaked data |

**Application rollback** and **data rollback** are separate concerns. A SQL down script finishing cleanly does not guarantee restored semantics or security. For irreversible steps, prepare a **controlled roll-forward** plan and checkpoints.

### Incident Response Procedure for Failed Migrations

1. Assess impact and classify: corrupted data, security breach, availability, or performance.
2. Halt rollout, pause backfill, and restrict write paths risking further drift.
3. Preserve logs, migration states, checksums, events, and evidence without logging sensitive plaintext.
4. Select recovery by failure type: fix mappings, idempotent retry, revert compatible app, roll forward, or isolated restore.
5. Reconcile newly written data from the checkpoint so valid updates are not lost.
6. Re-verify invariants, tenant safety, retention, and canaries before reopening service.
7. Revoke emergency privileges, update runbooks, and write a postmortem.

Never restore an old snapshot blindly over production simply because a migration is hard to untangle: doing so loses commits made since the snapshot and resurrects deleted records. Plan selective recovery that preserves valid updates and honors data policies.

## 20. Sample Phased Rollout Process with Gates

A clear plan has **phases, accountable owners, evidence, and transition gates**:

| Phase | Activities | Gate to Advance | Accountable Owner |
| --- | --- | --- | --- |
| 0. Design | Inventory, dependencies, invariants, threat model, rollback | Security and business reviews pass | Tech lead + security owner |
| 1. Prepare | Verified backups, compatibility tests, JIT privileges | Restore/canary and load tests pass | SRE/DBA + engineering |
| 2. Expand | Add compatible schema/indexes | Locks within bounds; old app runs cleanly | Migration runner |
| 3. Writer rollout | Switch writes to new contract | Accurate tenant, zero errors/PII leaks | Backend owner |
| 4. Backfill | Process historical rows in batches | Mismatches, missing rows, exceptions resolved | Data owner + DBA |
| 5. Read switch | Shift read paths, monitor canary | API, search, export, and authz checks pass | Backend + security |
| 6. Contract | Tighten constraints, remove old paths once unreferenced | Zero legacy writers/readers; retention clear | Tech lead + DBA |
| 7. Close | Revoke privileges, update docs and audits | Full evidence, stable monitoring | Release owner |

Example Phase 4 gate record:

~~~text
Change: CHG-2026-142 (illustrative)
Goal: invoices have accurate tenant_id and isolation enforced
Status:
  missing_tenant_count = 0
  tenant_mismatch_count = 0
  missing_account_count = 0
  cross_tenant_canary = DENIED
  legacy_writer_instances = 0
  backup_restore_canary = PASS
  data_reconciliation = PASS
Decision: approved to advance once values are confirmed
  by accountable owners and evidence is recorded.
~~~

These figures are illustrative criteria, not assertions about a live system. Real projects must also include lock durations, error budgets, consumer completeness, and compliance obligations based on risk.

## 21. Common Design Mistakes

| Anti-pattern | Why It Is Dangerous | Better Practice |
| --- | --- | --- |
| `ALTER` and drop old column immediately | Old clients/jobs still read old schema | Expand–migrate–contract |
| Backfill all `NULL`s with a default tenant | Can create cross-tenant access | Authoritative mapping and quarantine |
| Disable authz/RLS to run faster | Bypass path can be abused | Dedicated migration principal, narrow scope and TTL |
| Run migrations with standing superadmin accounts | Compromising CI/CD compromises the whole DB | JIT privileges, approvals, independent auditing |
| Edit an already-released migration | Environment history/checksums diverge | New versioned, reviewed migration |
| Test schema changes only on an empty DB | Misses historical data, locks, and edge cases | Test on realistic sample distributions |
| Dual-write indefinitely | Stores drift apart and widen attack surface | Single source of truth, reconciliation, contract date |
| "Default = public" when field is missing | Version mismatch becomes data leak | Unknown → deny/investigate |
| Convert monetary amounts via floats | Precision loss, financial errors | Exact numeric types and aggregate checks |
| Ignore CDC/replays | Corrupted or deleted data reappears | Versioned events, tombstones, replay tests |
| Log full failing rows | Leaks PII or secrets into logs | Internal IDs, error codes, log RBAC, retention |
| Treat rollback as restoring an old snapshot | Loses new commits, resurrects deleted data | Reconciled recovery plan |
| Track only row count processed | Misses wrong mappings or cross-tenant reads | Invariant checks and security canaries |
| Delete compatibility flags while leaving legacy endpoints | Old access path stays open | Inventory and eliminate attack surface |
| Bundle migration and feature launch together | Cannot isolate incident root cause | Decouple code deploy, schema change, backfill, and flag flip |

## 22. Three Practical Scenarios

### Scenario A — Renaming a Sensitive Data Field

**Context:** An API renames `contact_email` to `notification_email`. Old mobile clients keep sending `contact_email`; new backends write only `notification_email`, causing silent overwrites or lost contact info.

**Solution:** Expand the schema first, deploy versioned adapters with clear policies, establish source of truth, track clients still using the old field, and run backfill plus consistency checks. Drop the old field only after eligible clients upgrade or support windows expire. Purge copies per retention. Never let adapters accept emails from another tenant merely due to the renamed field.

**Question:** How do you stop an old client from overwriting a newer email updated via a new client? Require version checks, authoritative updates, or ordered sync protocols.

### Scenario B — Adding a Data Classification Policy

**Context:** A document service adds `sensitivity = public/internal/confidential`. Millions of legacy documents lack labels. One team proposes treating `NULL` as `public` to avoid disrupting sharing.

**Solution:** Define an unknown/quarantine state, block public sharing for unverified labels, backfill from trusted metadata, track exceptions, and enable new sharing only once classification completes. A conservative policy default like `restricted` may be used pending review, provided business impact is assessed and it is not confused with verified classification.

**Question:** If legacy documents are restricted during migration, how do you unblock valid users without opening arbitrary access? Provide an audited review-and-approval workflow rather than switching the default to public.

### Scenario C — Migrating Primary Keys from Int to UUID

**Context:** A table uses an integer primary key referenced by many foreign keys, event consumers, and URLs. The team wants to swap all IDs overnight.

**Solution:** Add UUIDs alongside integers, build unique-constrained mappings with integrity checks, update FKs and consumers in phases, keep time-bound adapters, and block clients from mapping to others' IDs. Watch for collisions/duplicates, drift, and replay safety. Contract only after clearing the dependency inventory and corresponding event/backup retention windows.

**Question:** Does an unguessable UUID automatically constitute authorization? **No.** The server must still verify permissions on the referenced resource.

## 23. Design Exercise: Migrating RBAC Roles to Scope-Based Access

**Context:** A B2B app uses `users.role` with `reader/editor/admin`. Product needs flexible tenant-scoped, time-bound, conditional permissions (`read`, `write`, `export`, `manage_users`). Legacy mobile apps still send `role`, and several jobs check `admin`. The system has 300,000 accounts, many with custom enterprise configs.

Exercise tasks:

1. Define mandatory **permission invariants** across all migration phases.
2. Propose the sequence for expand, writer switch, mapping backfill, reader switch, and contract.
3. Distinguish mapping old roles to new scopes from granting brand-new permissions absent from the old model.
4. Design tests catching escalation, cross-tenant access, and legacy client bugs.
5. Outline halt, rollback, or roll-forward steps if permission mappings go wrong.

### Sample Solution Hints

**Invariants:** no user gains broader rights than approved policy merely because a record lacks new fields; every scope binds to a tenant and grant source; unmigrated or conflicting entries deny or enter controlled review; admin permissions still require approval, auditing, and optional expiration.

**Expand:** create `permission_grants` and policy version tables with tenant indexes/constraints and grant-source tracking. Backend authorization supports the new contract without dropping the old `role` column; maintain mobile compatibility. Never infer missing roles as `admin`.

**Migrate:** get security owner sign-off on the mapping table (e.g., `reader → read`; `editor → read/write`; `admin → explicitly approved scope set`, avoiding auto-granting all future scopes). Backfill in idempotent batches; reconcile grant counts, tenants, principals, expirations, and origins. Route custom configs to an exception queue for owner approval.

**Switch:** enable new authorization per tenant/canary; compare old/new policy outcomes via shadow evaluation for observation only—never let shadow results grant access. Run dedicated tests for `export`/`manage_users`, direct API calls, disabled accounts, cross-tenant probes, and legacy tokens.

**Contract:** drop old roles only when all callers have migrated or protected time-bound adapters cover the remainder. Remove dual-writes, revoke migration privileges, and update audits, docs, and policy reviews.

**Failure handling:** if a role maps to overly broad scopes, halt the switch, revoke erroneous grants cleanly, audit access that occurred, and reconcile per tenant. Application rollback is valid only if legacy code's data and authorization remain consistent; otherwise ship a verified roll-forward fix and notify per incident procedures.

### Self-Assessment Criteria

A strong solution preserves or narrows approved permissions, lets versions coexist safely during transition, measures permission drift, and halts swiftly on escalation. Mapping "`admin → all current and future permissions`" is insecure despite being easy to code.

## 24. Pre-Migration Review Checklist

- [ ] Business goal, schema changes, and data semantics are accurately documented.
- [ ] Inventory covers old/new apps, jobs, consumers, APIs, events, search, analytics, and DR.
- [ ] Security invariants are listed with tests for tenants, permissions, PII, and retention.
- [ ] Risk assessment evaluates both compatibility breakage **and** security impact.
- [ ] Expand–migrate–contract design includes verified phase gates.
- [ ] Rules exist for `NULL`/unknown values; missing values never default to public or admin.
- [ ] Backfills use trusted mappings, idempotency, checkpoints, and exception handling.
- [ ] Races with live writes, dual-writes, CDC, replays, and multi-version states are addressed.
- [ ] New structures include engine-appropriate constraints, uniqueness, FKs, indexes, and policies.
- [ ] Migration privileges are scoped, approved, audited, and revocable.
- [ ] Migrations are tested on realistic data distributions with measured locks and performance.
- [ ] Old/new API and event schemas have compatibility contracts and tests.
- [ ] Secrets and PII never appear in migration logs or exports.
- [ ] Stop, app rollback, roll-forward, and data recovery plans are rehearsed.
- [ ] Backups/restores neither drop new commits nor resurrect deleted data.
- [ ] Dashboards track unprocessed rows, invariants, error budgets, replication, and canaries.
- [ ] Contract runs only after zero dependencies remain, handling old data copies per retention.
- [ ] Change closure report, post-verification, and post-release owner are assigned.

## 25. Conclusion

**Controlled schema migration** is an architectural evolution problem, not merely running DDL. Risks stem from shared data contracts, unclassified historical data, elevated pipeline privileges, semantic shifts, cross-version races, and future backup restores.

Safe design starts from **invariants to protect**, then executes **expand → migrate → validate → contract** with dependency inventories, least privilege, fail-safe defaults, compatibility verification, idempotent backfills, observability, and stop mechanisms. Only after proving data and permissions stay accurate across transient states is a migration truly complete.
