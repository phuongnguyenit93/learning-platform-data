# Coordinating Database Migrations with Application Releases on Alibaba Cloud

## 1. Objectives and Context

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud: accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, events, monitoring, and costs. In the **CI/CD and GitOps** chapter, application releases are safe only when **data structures and application code remain compatible throughout the entire version transition**. This lesson explains how to coordinate database migrations with releases on **ApsaraDB RDS for MySQL** for **Java/Spring Boot** apps deployed on **ECS** or **Container Service for Kubernetes (ACK)**, optionally combining **ACK One GitOps/Argo CD**, **Data Management (DMS)**, and versioned migration tools like **Flyway/Liquibase**.

After this lesson, learners will be able to:

1. Distinguish **schema migration**, **data migration/backfill**, **application release**, and **database backup/restore**.
2. Explain why rolling deployments, blue/green, and GitOps reconciliation cause multiple app versions to access one schema concurrently.
3. Design a controlled **expand → migrate/backfill → contract** sequence for column, index, constraint, and data changes.
4. Execute versioned migrations using Flyway or Liquibase without letting every Pod alter schemas at startup.
5. Separate **preflight**, **database migration**, **application rollout**, **canary**, **postcheck**, and **cleanup** steps in CI/CD or GitOps.
6. Assess locks/metadata locks, replication lag, DDL duration, backup/PITR, the fact that MySQL DDL is not always rollbackable, and DMS lock-free change options.
7. Handle errors or application rollbacks while protecting data already written by the new version.

**Running scenario:** `order-service` runs Spring Boot across multiple ACK Pods behind an ALB, writing orders to RDS MySQL and invoices to OSS. The team wants to rename `customer_name` to `recipient_name`. Dropping or renaming the column immediately and deploying the new app would break old Pods still serving requests with SQL errors, while rolling back the new image would not restore the schema. A sound design preserves data contracts across the transition window.

## 2. Why Do Database Migrations Differ from Application Deployments?

An **application release** moves a new artifact (JAR, container image, manifest) into runtime. A **database migration** mutates persistent data state shared across multiple application versions. Deployments can revert to an old image relatively quickly; altered schemas and data can be hard or impossible to reverse without losing newly committed records.

| Component | Example | Can Git Revert It? | Risk |
| --- | --- | --- | --- |
| Application code | Spring Boot v2 reads an extra new column | Image can be checked out/rolled back, subject to current schema | Old image fails on contracted schemas |
| Kubernetes manifests | Deployment bumps replicas and image tag | Can sync previous commit | Manifest rollback does not reverse SQL migrations |
| Schema DDL | `ADD COLUMN`, `DROP COLUMN`, `ALTER TABLE` | Not automatically | Locks, table rebuilds, DB version differences |
| Data migration | Backfilling millions of rows, type/format conversions | Usually non-trivial | Data loss, duplicate updates, record skew |
| Backup/restore | RDS snapshots/backups and binlogs | Separate restore workflow depending on time/engine | Can lose transactions committed after the restore point |

During a **rolling update**, e.g., 6 `v1` Pods replaced gradually by `v2` Pods, **`v1` and `v2` read/write RDS concurrently** for several minutes or longer if readiness/progressive rollouts stall. With **blue/green**, two environments may share one database during cutover. With **canary**, a fraction of traffic hits `v2` while most stays on `v1`. With **GitOps**, Argo CD syncs images and manifests per Git, yet reverting a manifest does not automatically rewind persistent database state.

### 2.1. Relationship Diagram

```mermaid
flowchart LR
  Git["Git: app code + migration scripts + deploy manifests"] --> CI["CI: build / tests / image scan"]
  CI --> Registry["Container Registry / immutable image"]
  CI --> CD["Release approval / GitOps revision"]
  CD --> Migrator["One-off DB migration (schema expand)"]
  Migrator --> RDS[("ApsaraDB RDS MySQL")]
  Migrator --> Rollout["ECS rollout or ACK/Argo CD sync"]
  Rollout --> V1["Pod v1 / old instance"]
  Rollout --> V2["Pod v2 / new instance"]
  V1 --> RDS
  V2 --> RDS
  Rollout --> Obs["ARMS / CloudMonitor / RDS metrics"]
  Obs --> Gate{"Errors, p95, DB health OK?"}
  Gate -->|"Yes"| Promote["Promote / complete"]
  Gate -->|"No"| Pause["Pause rollout / rollback app / handle DB separately"]
```

**Principle:** migrations and deployments follow an order, yet **both aim for compatibility**. Choosing script execution order alone is insufficient; the schema must stay compatible with every version that may coexist, including any rollback target.

## 3. Terminology and Change Classification

| Term | Meaning | Example |
| --- | --- | --- |
| **DDL** | Database structure changes | `ALTER TABLE orders ADD COLUMN recipient_name ...` |
| **DML** | Row/data changes | `UPDATE orders SET recipient_name = customer_name ...` |
| **Schema migration** | Versioned, tracked DDL change | Flyway `V20261129_001__add_recipient_name.sql` |
| **Data migration / backfill** | Transforming legacy data into new representation | Batch copying customer names from old column to new column |
| **Expand** | Extending schema while keeping legacy structures working | Add nullable column; add index |
| **Migrate** | Updating read/write logic and migrating data | Dual-write, backfill, feature flag switch |
| **Contract** | Removing unused structures | Drop legacy column once zero consumers remain |
| **Forward fix** | Fixing forward via a new migration/version | Repairing data errors without full DB restore |
| **Compensation** | Business compensating step when transactions cannot undo | Traffic diversion, data re-sync, refunds |
| **PITR** | Point-in-time recovery | Restoring RDS to a timestamp within the backup window |

**Preliminary risk classification:**

- **Additive:** adding tables, nullable columns, or indexes; often compatible yet still carries metadata lock, I/O, and cost risks.
- **Behavioral:** changing validations, written formats, enums, or value semantics; can break older versions even without schema changes.
- **Transformative:** large backfills, type changes, table splits; requires batching, verification, and resumability.
- **Destructive:** dropping columns, renaming columns directly, deleting data, tightening `NOT NULL`; hard to roll back and allowed only after the compatibility window closes.

Never judge risk by SQL statement length. `ALTER TABLE ... DROP COLUMN` might run fast or consume heavy resources depending on MySQL version/engine, yet logically always breaks contracts with code still referencing that column.

## 4. Three Invariants When Coordinating Migrations with Releases

### 4.1. Forward and Backward Compatibility

Assume:

- `App N−1`: currently running version.
- `App N`: version being deployed.
- `Schema S0`: current database schema.
- `Schema S1`: schema after expand step.
- `Schema S2`: schema after contract step.

Standard rollout compatibility matrix:

| Combination | Must Work? | Rationale |
| --- | --- | --- |
| App N−1 + Schema S0 | Yes | Pre-release state |
| App N−1 + Schema S1 | **Yes** | Old Pods remain alive after migration runs |
| App N + Schema S1 | **Yes** | New Pods begin serving traffic |
| App N + Schema S0 | Strategy-dependent; best guarded by preflight or startup gate | Never route traffic to code needing a new column before migration finishes |
| App N−1 + Schema S2 | **No** if S2 dropped old columns | Contract only after rollback to N−1 is retired |
| App N / N+1 + Schema S2 | Only when code no longer references dropped columns | Contract requires compatible release already deployed |

**Safety rule:** expand the database before new code depends on new columns; contract the database only after all code relying on old schemas has left the system **and** rollback plans no longer target that code.

### 4.2. Single Execution Source for Migrations

An app with 10 Pods should not have 10 processes racing to run `ALTER TABLE`. Although Flyway/Liquibase track history and hold migration locks, running migrations on every Pod startup slows boot, couples apps tightly to DDL permissions, and causes cascading failures on long-running DDL.

Production recommendations:

- Execute schema migrations from **one** controlled runner (CI job or Kubernetes Job).
- Run Spring Boot apps with least-privilege DML permissions, **never permanent DDL privileges**.
- Disable migration-on-startup in app Pods when using a dedicated runner.
- If DMS executes complex DDL, avoid running that same DDL again through Flyway; keep schema/version changes reconciled in a clear release ledger.

### 4.3. Traceability, Preconditions, and Post-Checks

Every migration must answer: **which script**, applied to **which database/region**, by **which identity/role**, at what time, affecting how many rows, with what lock or replication lag impact, and with what verification evidence?

A solid release records execution ID, image digest, Git commit, migration version/checksum, change ticket, and before/after metrics. Failures must block downstream steps: if migration fails, **do not roll out** code depending on it.

## 5. Designing Expand → Migrate → Contract

Suppose we want to change `orders.customer_name` to `orders.recipient_name` on RDS MySQL:

```sql
-- Pre-change schema; primary key and other columns are illustrative.
CREATE TABLE orders (
  id BIGINT NOT NULL PRIMARY KEY,
  customer_name VARCHAR(255) NOT NULL,
  status VARCHAR(32) NOT NULL,
  created_at DATETIME(6) NOT NULL
);
```

**Unsafe** approach:

```sql
-- Do not deploy directly while old Pods still read/write customer_name.
ALTER TABLE orders CHANGE COLUMN customer_name recipient_name VARCHAR(255) NOT NULL;
```

If `v1` executes `SELECT customer_name FROM orders`, it fails immediately after renaming. Likewise, never deploy `v2` understanding only `recipient_name` before DDL executes.

### 5.1. Step A — Expand: Add the New Column

Create an **additive-only** migration:

```sql
-- V20261129_001__add_recipient_name.sql
ALTER TABLE orders
  ADD COLUMN recipient_name VARCHAR(255) NULL;
```

After this step:

- `App v1` continues reading/writing `customer_name` normally.
- `recipient_name` exists and permits NULL on older rows.
- `App v2` can deploy with compatible logic.
- `customer_name` is untouched, and no `NOT NULL` constraint is enforced on the new column yet.

Depending on the MySQL 8.0 release, adding a column may support `INSTANT`; MySQL 5.7 and certain alterations require table rebuilds/metadata locks. **Never assume additive DDL is always safe under heavy load**: check DDL algorithms supported on your exact RDS version.

### 5.2. Step B — Deploy App v2: Dual-Write, Compatible Reads

During the **mixed-version** phase (`v1` + `v2`), `v2` must write both fields. Parameterized SQL example:

```sql
-- App v2 creating an order.
INSERT INTO orders (id, customer_name, recipient_name, status, created_at)
VALUES (:id, :name, :name, :status, CURRENT_TIMESTAMP(6));

-- App v2 updating recipient; performed atomically in one transaction.
UPDATE orders
SET customer_name = :name,
    recipient_name = :name
WHERE id = :id;
```

During initial rollout, **`v2` continues treating the legacy column as its primary read source** while `v1` may still update it. Why? If `v1` updates `customer_name` unaware of `recipient_name`, the new column goes stale; reading the new column too early introduces a logic bug. `App v2` can gate reading via a feature flag `readRecipientName=false`, flipping it on only after all `v1` writers stop and backfill completes.

Read logic by release phase:

```text
While v1 + v2 coexist:
  readName(row) = row.customer_name
  writeName(value) = update both customer_name and recipient_name in one transaction

After all v1 stopped and backfill/verified:
  readName(row) = COALESCE(row.recipient_name, row.customer_name)
  writeName(value) = continue updating both columns until contract
```

This is **pseudocode**, not complete application code. In Spring Boot, orchestrate via feature flags/config or staged releases. Avoid toggling flags inconsistently across Pods if that breaks data consistency; scope flags by environment, version, and migration stage.

### 5.3. Step C — Wait for v1 Pods to Drain, Then Backfill

Once all old writers have stopped (including workers, batch jobs, scheduled functions, old canaries, and admin scripts), run batched backfills:

```sql
-- Example over a small ID range in a lab environment.
-- Never run a single full-table UPDATE across large production datasets.
UPDATE orders
SET recipient_name = customer_name
WHERE recipient_name IS NULL
  AND id >= :from_id
  AND id < :to_id;
```

**Production backfill job design:**

1. Scan primary-key ranges; persist a `last_processed_id` checkpoint in a state table or job metadata.
2. Process batches of 1,000–5,000 rows (**illustrative**; benchmark to tune batch size).
3. Commit per batch; monitor row counts, duration, lock waits, IOPS, CPU, and replica lag.
4. Bound concurrency and apply backoff; pause if DB latency or replica lag exceeds budget.
5. Update only rows lacking new-column values (e.g., `IS NULL`) so fresh app writes are not overwritten.
6. Support safe resumption from checkpoints or idempotent batch retries if interrupted.
7. After completion, verify data across the table and random samples—never trust a "Job succeeded" log alone.

If the new field can legitimately be NULL per business rules, **`recipient_name IS NULL` cannot distinguish "unmigrated" from "valid NULL"**. Here recipient name is required; for nullable data, use a marker/version flag or explicit rule.

Verification query:

```sql
SELECT
  COUNT(*) AS total_rows,
  SUM(CASE WHEN recipient_name IS NULL THEN 1 ELSE 0 END) AS missing_new,
  SUM(CASE WHEN NOT (recipient_name <=> customer_name)
           THEN 1 ELSE 0 END) AS mismatched_values
FROM orders;
```

`<=>` is MySQL's **null-safe equality** operator. Criteria to switch reads to the new column: zero old writers remain, all backfill targets are populated, zero unexplained mismatches exist, and app metrics stay stable. On huge tables, a full-table aggregate can stress I/O; verify by shard/range and checkpoints alongside sampling and coverage checks.

### 5.4. Step D — Switch Reads to the New Column

Flip the feature flag or release `v2.1` prioritizing `recipient_name` with fallback to `customer_name` during transition:

```sql
SELECT id,
       COALESCE(recipient_name, customer_name) AS display_name,
       status
FROM orders
WHERE id = :id;
```

Watch read errors, request rates, p95 latency, business outcomes, and mismatch logs. Keep **dual-writing** throughout the rollback window to `v2`, because `v2` still relies on the old column.

Do not confuse `COALESCE` with data repair: if the new column holds a wrong non-NULL value, reads still return the wrong value. Data verification remains mandatory.

### 5.5. Step E — Prepare Application to Use Only the New Column

In our example, the old column originally had a `NOT NULL` constraint. Deploying a version **writing only the new column** while the old column remains `NOT NULL` causes INSERTs to fail. Add an intentional transition migration:

```sql
-- V20261201_002__relax_legacy_column.sql
-- Requires DBA review of DDL algorithm, locks, and MySQL version.
ALTER TABLE orders
  MODIFY COLUMN customer_name VARCHAR(255) NULL;
```

Then deploy **app v3**, reading/writing only `recipient_name`. While `v2` and `v3` coexist, `v2` still writes both; `v3` writes the new column leaving the old column NULL. `App v2.1` reads the new column first (falling back if needed), so `v2.1` and `v3` work seamlessly on the expanded schema.

**Rollback boundary:** once `v3` inserts rows with `customer_name` as NULL, **you cannot assume rolling back to `v1` is safe**. Allow rollbacks only to versions verified to read these new rows. Update release policies and rollback targets accordingly.

### 5.6. Step F — Contract After the Compatibility Window Closes

Once every Pod, async worker, batch job, report, BI query, and client stops referencing `customer_name`, and rollbacks to `v2`/earlier are retired:

```sql
-- V20261210_003__drop_legacy_customer_name.sql
-- Contract-breaking step; requires separate change approval.
ALTER TABLE orders
  DROP COLUMN customer_name;
```

Never bundle this destructive migration into the initial additive release. MySQL may rebuild the table and acquire metadata locks depending on engine/version, so estimate runtime, ensure backups, and use DMS lock-free DDL where appropriate.

**Final state:** `App v3+` depends solely on `recipient_name`. GitOps rollback to `v2` (which still writes `customer_name`) will fail; restrict rollback targets to **versions compatible with the post-contract schema**.

### 5.7. Sample Release Matrix

| Phase | DB Schema | Writers / Readers | Advancement Criteria |
| --- | --- | --- | --- |
| 0. Baseline | Only `customer_name NOT NULL` | v1 reads/writes old | Baseline |
| 1. Expand | Add `recipient_name NULL` | v1, then v2 dual-write/old read | DDL succeeded, old app still healthy |
| 2. Drain + backfill | Both columns | Only v2 writes, reads old | Zero v1 or legacy side-jobs left |
| 3. Switch reads | Both columns, data backfilled | v2.1 reads new, dual-writes | Consistency verified + canary |
| 4. Relax legacy | `customer_name NULL` | v2.1, preparing v3 | DDL/INSERT tests with v2.1 pass |
| 5. Deploy v3 | Both columns | v2.1/v3, reads new | No rollback to v1 |
| 6. Contract | Only `recipient_name` | v3+ | Zero legacy consumers, approval, backup |

This table is a **sample schedule**, not a mandatory release count. Certain steps can merge when compatibility is proven; however, **contraction must remain separate from expansion** whenever rolling deployments and rollback windows exist.

## 6. Flyway/Liquibase: Versioned Migration Management

### 6.1. Flyway in a Spring Boot Application

Flyway records applied migrations in a history table such as `flyway_schema_history`: version, script, checksum, and status. Versioned migrations must be **immutable** once applied to an environment with real data. To fix mistakes, create a new migration—never edit an old script and run `repair` to bypass checksum errors without investigation.

Illustrative layout:

```text
src/
  main/
    resources/
      db/
        migration/
          V20261129_001__add_recipient_name.sql
          V20261201_002__relax_legacy_column.sql
          V20261210_003__drop_legacy_customer_name.sql
```

With Spring Boot and MySQL, include Flyway dependencies matching your **exact Spring Boot/Flyway version** and MySQL driver. Current Flyway releases may require a separate MySQL support module; avoid adding only `flyway-core` and assuming database plugins are bundled.

Example application config **when migrations run from an external runner**:

```yaml
spring:
  datasource:
    url: jdbc:mysql://rds-private.example.internal:3306/shopdb?sslMode=VERIFY_IDENTITY
    username: ${APP_DB_USER}
    password: ${APP_DB_PASSWORD}
  flyway:
    enabled: false
  jpa:
    hibernate:
      ddl-auto: validate
```

- `spring.flyway.enabled=false`: app runtime does not run migrations on every Pod startup.
- `ddl-auto: validate`: validates Hibernate mappings against the existing schema without mutating it automatically.
- `sslMode=VERIFY_IDENTITY`: illustrates TLS and hostname verification for MySQL Connector/J; requires proper certificates/CA/truststore and real RDS endpoints.
- `APP_DB_USER` holds only app-required DML privileges, **never `ALTER` or `DROP`** in production.

**Never combine `hibernate.hbm2ddl.auto=update`, `schema.sql`, and Flyway to mutate the same schema.** Spring Boot recommends one primary schema initialization/migration tool: <https://docs.spring.io/spring-boot/how-to/data-initialization.html>

### 6.2. Liquibase as an Alternative

Liquibase uses XML/YAML/JSON/SQL changelogs plus `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` tables, supporting preconditions, labels/contexts, and changeset management. Release orchestration matches Flyway: single migration runner, scoped credentials, changelog reviews, auditing, and avoiding schema-breaking single-step deploys.

| Criterion | Flyway | Liquibase |
| --- | --- | --- |
| Versioning unit | Versioned/repeatable migrations | Changelog changesets |
| SQL | Great for engine-specific SQL | Supports SQL and abstract change definitions |
| Tracking | `flyway_schema_history` | `DATABASECHANGELOG` and lock table |
| Rollback | Write separate compensating migrations; cannot auto-undo all DDL | Supports rollback on some changesets; verify per engine and operation |
| Git rules | Never edit applied migrations; review checksums | Avoid editing recorded changesets per checksum rules |
| Production discipline | Cross-version compatibility, backups, approvals | Same as Flyway |

**Choose one primary schema management tool per database** rather than letting two tools mutate the same objects without coordination.

### 6.3. MySQL DDL and Transactional Behavior

Flyway tracks script order, yet **does not turn MySQL DDL into rollbackable transactions**. MySQL generally issues implicit commits around DDL; atomic DDL in MySQL 8.0 preserves crash consistency, **not the ability to run ROLLBACK to undo schema edits**.

If a migration contains multiple DDL statements and a later one fails, **earlier changes may already be committed**. On retry:

1. Inspect the live schema and Flyway/Liquibase history table.
2. Determine which DDL succeeded and whether any data changed.
3. Choose a forward-fixing migration, deliberate recovery, or DBA intervention.
4. Never blindly run `repair`/delete history rows and rerun in production.

## 7. CI/CD Orchestration: Migration Runner Before Application Rollout

A sample pipeline separating **schema expansion** from **application release**:

```mermaid
flowchart TD
  Start["Commit / pull request"] --> Review["Review SQL, compatibility, risks"]
  Review --> CI["Build image + tests + lint migrations"]
  CI --> StageDB["Staging RDS: apply expand + test"]
  StageDB --> StageApp["Staging: deploy app + integration tests"]
  StageApp --> Approval{"Production change approved?"}
  Approval -->|No| Stop["Stop"]
  Approval -->|Yes| Preflight["Prod: backup/PITR, locks, capacity, privileges"]
  Preflight --> Expand["Run versioned expand migration once"]
  Expand --> SchemaGate{"Schema/version/health OK?"}
  SchemaGate -->|No| Hold["Hold application rollout, triage DB"]
  SchemaGate -->|Yes| App["Rollout ECS/ACK app + canary"]
  App --> AppGate{"Metrics + data invariants OK?"}
  AppGate -->|No| Pause["Pause/rollback compatible image"]
  AppGate -->|Yes| Backfill["Controlled background backfill"]
  Backfill --> Verify["Verify data, downstream consumers, replica lag"]
  Verify --> Later["Future releases: contract with separate approval"]
```

Every branch in the diagram needs **explicit stop conditions**. If migration fails, block deploying code expecting the new schema. If code fails after schema expansion, usually keep the **compatible expanded schema** and roll back the application rather than immediately running `DROP COLUMN`.

### 7.1. Preflight Checklist Before Touching RDS

- **Right target:** account, region, RDS instance ID, database/schema, environment, engine/minor version; never confuse staging with production.
- **Permissions:** migration role has scoped DDL privileges; app role has DML only. RAM/DB credentials come from a secret manager, never default root.
- **Backup and PITR:** verify full + log backups and **test restores** are viable, confirming recovery windows.
- **DDL profile:** `EXPLAIN` does not work on ALTER like DML; verify supported DDL algorithms/locks and test against staging with realistic data and engine version.
- **Locks:** check long transactions, `metadata lock`, connection counts, long-running queries, replica lag, and peak-traffic windows.
- **Capacity:** free disk, IOPS, CPU, backup storage, binlogs, and headroom for table copies/online DDL.
- **Readiness:** active Pod counts, traffic, feature flags, and backward-compatibility matrix.
- **Change window:** time bounds, accountable team, pause triggers, and recovery plan.

Alibaba Cloud RDS MySQL provides **full backups and log backups**, though **PITR availability depends on engine/instance/region and backup retention**. Check current console settings before assuming PITR can restore a system. Restores take time and incur storage costs; a "backup succeeded" status alone cannot substitute for restore drills: <https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection>

### 7.2. Post-Migration Gate

```text
Gate: DB_EXPAND_COMPLETE
  - Exact RDS instance/region/schema
  - flyway_schema_history: expected version succeeded
  - INFORMATION_SCHEMA: column recipient_name exists, nullable
  - Zero active DDL tasks or abnormal metadata locks
  - RDS CPU/IOPS/connections/replica lag within thresholds
  - Legacy data sanity queries pass
  - Runner execution ID, checksum, and logs captured
=> Only if PASS, update order-service image/version
```

For changes executed solely via **DMS**, substitute **DMS ticket ID + completed status + INFORMATION_SCHEMA checks** for `flyway_schema_history`. Never mark a Flyway version "applied" if Flyway did not run it or history was not reconciled via a designed procedure.

## 8. Using Kubernetes Jobs and ACK One GitOps

**ACK One GitOps** integrates Argo CD, syncing manifests from Git to ACK clusters. Argo CD supports **PreSync hooks** running before primary resources sync. These can run *compatible schema expansions* before the Deployment switches to the new image.

### 8.1. One-Off Flyway Job Example

Assumed inputs:

- Namespace `shop-staging` exists.
- Image `registry.example.com/shop/order-db-migrator:2026-11-29-001` was built from migration sources, **containing Flyway CLI/MySQL driver** and `/flyway/sql`. This image is a **placeholder** and cannot be pulled directly.
- Secret `order-db-migration` was provisioned securely with keys `username` and `password`.
- Connectivity to the **RDS private endpoint** over VPC, MySQL TLS/CA trust, and valid network policies.
- ServiceAccount `order-db-migrator` created with minimal Kubernetes rights; DB privileges are managed independently.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: order-db-expand-20261129-001
  namespace: shop-staging
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 1800
  template:
    spec:
      serviceAccountName: order-db-migrator
      restartPolicy: Never
      containers:
        - name: migrator
          image: registry.example.com/shop/order-db-migrator:2026-11-29-001
          imagePullPolicy: IfNotPresent
          command: ["flyway"]
          args: ["-connectRetries=30", "migrate"]
          env:
            - name: FLYWAY_URL
              value: "jdbc:mysql://rds-private.example.internal:3306/shopdb?sslMode=VERIFY_IDENTITY"
            - name: FLYWAY_LOCATIONS
              value: "filesystem:/flyway/sql"
            - name: FLYWAY_USER
              valueFrom:
                secretKeyRef:
                  name: order-db-migration
                  key: username
            - name: FLYWAY_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: order-db-migration
                  key: password
```

This is a **learning sample manifest**; substitute real image digests, private endpoints, CA/truststores, and secrets before use. It omits namespace, ServiceAccount, imagePullSecret, and RDS provisioning. In production, **pin the image digest** and verify provenance; mutable tags can mismatch migrations and releases.

**Explanation:**

- `PreSync`: the Job must succeed before Argo CD applies the corresponding Deployment manifest.
- `BeforeHookCreation`: deletes prior hook Jobs of the same name before creating a new one; **does not** undo migration SQL or duplicate data because Flyway tracks applied versions.
- `backoffLimit: 0`: prevents Kubernetes Job retries from re-executing partial DDL unintentionally. Adjust per policy after confirming idempotency.
- `activeDeadlineSeconds`: bounds Job runtime; if terminated mid-DDL, have a DBA inspect live state before retrying.
- Secrets referenced via `secretKeyRef`; never commit passwords to Git.
- Do not set `ttlSecondsAfterFinished` arbitrarily on Argo CD hook Jobs; Argo CD needs to read Job status to determine sync success or failure.

**Warning:** PreSync hooks may re-run on subsequent syncs. Use versioned migration history and checksums so applied migrations become no-ops. For destructive schema edits, use a **separate approved change**—never bundle expand, backfill, and contract into one PreSync Job.

Argo CD documentation: <https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/>

### 8.2. Coordinating GitOps and Migration Runners

Two main patterns:

| Approach | Strength | What Must Be Controlled |
| --- | --- | --- |
| **CI/CD runs migration first, then GitOps deploys** | Migration has its own change window/approval, clear logs and permissions | Needs a gate stopping Argo CD from rolling out before DB is ready |
| **Argo CD PreSync Job** | Ordering guaranteed inside one sync/revision; Job failure blocks Deploy | Hook can re-trigger; needs idempotency, DB permissions, and cleanup policy |
| **DMS ticket + GitOps** | DBA review, lock-free support for huge DDL | Coordinate DMS ticket completion with release; no auto-gate unless explicitly wired |

When using GitOps auto-sync, ensure **app commits needing new schemas enter desired state only after expand passes**, or use a proper PreSync hook. When database migrations run externally, prefer **manual sync/approvals** in high-risk environments to avoid races between DB and image.

### 8.3. Blue/Green and Canary Do Not Eliminate Compatibility Risks

- **Rolling update:** `v1`/`v2` Pods coexist; expand first, keep reads/writes compatible.
- **Canary:** `v2` handling 1% traffic can still write rows `v1` cannot parse; test **both forward and backward compatibility**.
- **Blue/green:** if blue and green share RDS, it remains mixed-version; only an isolated green database requires a separate data sync/cutover strategy.
- **Argo CD revision rollback:** reverts only Kubernetes resources to Git state, **never reversing Flyway/Liquibase** or deleting new data; pick an image compatible with the live DB.

## 9. Running Migrations Outside ACK: ECS, CI Runners, and DMS

### 9.1. ECS Deployment

For Spring Boot JARs across multiple ECS instances:

1. Build the migration artifact/version in CI.
2. From a **dedicated bastion/CI runner** with RDS connectivity, run Flyway/Liquibase using DB migration credentials.
3. Verify migration history, schema, and RDS metrics.
4. Only then perform rolling updates across ECS instances/Auto Scaling images or artifacts.
5. Strip migration rights from runtime; verify the app via ALB health checks and ARMS.

Never run SQL DDL inside ECS startup scripts in an Auto Scaling Group: scale-out instances or midday restarts could hit production DDL unexpectedly.

### 9.2. DMS Lock-Free Schema Change for Large Tables

Alibaba Cloud **Data Management (DMS)** supports **lock-free schema changes** for MySQL-compatible databases including RDS MySQL, PolarDB MySQL, MyBase, and eligible MySQL instances. DMS creates a shadow table, copies data, replays binlog changes, and swaps tables to minimize locking compared to many native DDL operations.

However, **lock-free** does not mean **zero impact**:

- Requires supported engine/instance, **Stable Change** or **Security Collaboration** control mode, and lock-free schema change enabled.
- Per 2026 DMS documentation, requires a **primary/unique key**, `ROW` binlog format, necessary DDL privileges, and free storage **exceeding roughly twice the table size** for copying (check exact requirements in your DMS task).
- Still incurs I/O, copy, and sync overhead; monitor disk usage, CPU, replication lag, and cutover lock wait times.
- Not applicable to **RDS PostgreSQL**; evaluate engine-appropriate DDL methods for other databases.
- When DMS lock-free is disabled, direct MySQL DDL uses native Online DDL without DMS's shadow-table mechanism.
- **DMS tickets provide approval workflows**, yet do not update Flyway history automatically if SQL runs independently in DMS.

Sources: [Enable DMS lock-free schema change](https://www.alibabacloud.com/help/en/dms/enable-the-lock-free-schema-change-feature), [Perform lock-free DDL](https://www.alibabacloud.com/help/en/dms/perform-lock-free-ddl-operations).

### 9.3. Native Online DDL on RDS MySQL

MySQL 5.6+ supports **Online DDL** for many operations. Example adding an index on a qualifying table:

```sql
-- Use only if the operation and engine version actually support it.
-- ALGORITHM=INPLACE, LOCK=NONE requests a minimally blocking algorithm;
-- MySQL errors out if unsupported, so test beforehand.
ALTER TABLE orders
  ADD INDEX idx_orders_status_created (status, created_at),
  ALGORITHM=INPLACE,
  LOCK=NONE;
```

**Do not assume `LOCK=NONE` means zero metadata locks:** DDL may still wait for metadata locks at start/end; long transactions queue subsequent queries behind it. Some ALTERs require **COPY** or table rebuilds, spiking I/O/disk and disrupting traffic. Always check the Online DDL support matrix for your **exact RDS MySQL version**, active long transactions, and replica lag.

Source: [RDS MySQL Online DDL](https://www.alibabacloud.com/help/en/rds/support/how-do-i-perform-ddl-operations-online-on-apsaradb-rds-for-mysql).

## 10. Planning Data Migrations and Backfills Separately

On tables with tens of millions of rows, a single full-table `UPDATE ... SET ...` can:

- Acquire massive row locks, inflating undo/redo/binlogs and disk I/O.
- Create long transactions, causing replica lag and delaying updates on read replicas.
- Exhaust disk space or lengthen PITR/backup windows.
- Time out application queries and exhaust connection pools.
- Break business consistency if legacy writers remain active.

### 10.1. Backfilling by Primary Key Range

```text
job_name = backfill_recipient_name
table = orders
batch_size = 2000  # illustrative starting value; must be benchmarked
checkpoint = last_processed_order_id
for each id range:
  UPDATE orders SET recipient_name = customer_name
  WHERE recipient_name IS NULL
    AND id >= range_start AND id < range_end
  COMMIT
  verify affected rows and error budget
  persist checkpoint
  if RDS CPU / replica lag / lock time exceeds threshold:
      pause + notify operator
```

**Never store checkpoints only in RAM.** If a job restarts halfway through, it must resume without skipping or overwriting rows. If live traffic writes during backfill, combine dual-writes, feature gates, and `WHERE` guards preventing overwrites of fresh values.

### 10.2. Verifying Beyond Row Counts

Example checks:

- `missing_new` = count of mandatory rows where `recipient_name IS NULL`.
- `mismatched_values` = count of rows differing from `customer_name` prior to official source cutover.
- `processed_primary_keys`, highest checkpoint, and retry counts.
- Failed update rate and sample checksums per ID range.
- Business-level checks: post-release orders display recipient names properly, OSS invoices match, and notifications use the new field.

For monetary, timezone, enum, or normalized data, comparing old/new values needs **conversion functions and business invariants**. For instance, USD→VND conversions require explicit exchange rates, timestamps, and precision—not naive string comparisons.

### 10.3. DMS Lock-Free DML

DMS offers **lock-free data changes**, splitting eligible UPDATE/DELETE statements into small batches. It works for data changes on MySQL and select engines per documentation, with ticket reviews. Do not apply blindly to complex joins or arbitrary SQL; verify DMS support limits and transaction semantics.

Source: [DMS lock-free DML](https://www.alibabacloud.com/help/en/dms/perform-lock-free-dml-operations).

## 11. Pre-Release Testing

### 11.1. Migration Tests on a Matching Database Engine

Use staging RDS or a test database matching **production's MySQL major/minor version**. Unit tests on H2 cannot validate MySQL DDL due to differences in grammar, indexes/charsets, locking, and transactional behavior.

Test layers:

1. **Fresh database:** run all migrations from scratch; confirm final schema matches ORM and seed data.
2. **Upgrade database:** restore schema/data from a production-like staging snapshot and apply new migrations.
3. **Repeatability:** re-running applied migrations alters no data; checksums/history align.
4. **Old app + new schema:** run `v1` API tests against the expanded schema—a critical check.
5. **New app + new schema:** run `v2` integration tests against expanded/backfilled schemas.
6. **App rollback:** practice rolling back to allowed versions after each milestone, including rows inserted by the new version.
7. **Concurrency/load:** drive concurrent traffic/transactions during DDL/backfill to measure locks, p95/p99, and replica lag.
8. **Failure injection:** kill the migrator mid-batch, test resume, test permission failures, and test near-full disk in staging.

### 11.2. Per-Phase Test Matrix

| Test | Expand | Mixed Rollout | Backfill | Contract |
| --- | --- | --- | --- | --- |
| v1 reads/writes | Yes | Yes | Zero v1 writers left | No longer required |
| v2 reads/writes | Post-migration | Yes | Yes | Only if code dropped legacy column |
| v3 new-only works | Not required yet | Not yet | After relaxing constraint | Yes |
| DB schema/checksum | Right version | No unexpected drift | Data meets invariants | Legacy column gone |
| Business API | No 5xx spike | Canary/rollback test | Data displays accurately | New-only test |
| RDS health | Locks/IO within budget | Query latency steady | Replica lag within budget | DDL and replicas healthy |

### 11.3. Practical Release Gates

```text
Gate 1: Migrations reviewed
  PASS if script version unique, SQL linted, old+new app compatible, capacity estimated.

Gate 2: Schema expand on production
  PASS if schema matches expected, checksum/history valid, RDS metrics stable.

Gate 3: Canary v2
  PASS if HTTP 5xx/p95/DB errors within limits, business tests pass.

Gate 4: Backfill
  PASS if checkpoint complete, zero legacy writers, missing/mismatch meets target.

Gate 5: Contract approval
  PASS if all consumers migrated, rollback target compatible, backup/PITR tested.
```

Every gate has an owner and baseline-derived thresholds. Never apply a blanket rule like "p95 under 200 ms" to every application.

## 12. System Observability and Cost Assessment

### 12.1. Metrics and Logs to Monitor

| Source | Metrics / Logs | Question Answered |
| --- | --- | --- |
| **ARMS Application Monitoring** | p95/p99 latency, exceptions, JDBC spans, 5xx | Did the new release increase response times? |
| **ALB access logs / CloudMonitor** | Requests, backend 5xx, unhealthy targets | Did the rollout degrade availability? |
| **RDS CloudMonitor** | CPU, IOPS, connections, free disk, replication delay | Did DDL/backfill bottleneck the DB or replicas? |
| **RDS slow queries/SQL diagnostics** | Slow queries, lock waits, long transactions | Do old/new queries introduce new locks? |
| **Flyway/Liquibase history** | Version, checksum, status | Is the DB on the expected schema? |
| **DMS change tickets** | Approval, tasks, affected rows, execution logs | Who approved, and how did DDL run? |
| **ACK / Argo CD** | Job status, sync health, Pod readiness, images | Did migration hooks and apps sequence properly? |
| **ActionTrail / SLS** | Change operations, masked logs | Preserve evidence and incident traceability? |

**Event correlation:** bind release ID, Git commit, image digest, migration version, Job UID/DMS ticket ID, RDS instance ID, and aligned timezone timestamps. Never log plaintext DB passwords, access tokens, order payloads, or DSNs containing passwords.

### 12.2. Incurred Costs

- Schema changes increase CPU/IOPS/RDS storage, affecting instance sizing and read replicas.
- Online/lock-free DDL can create shadow tables or copy data, demanding large free disk headroom.
- Snapshots/full backups/log backups/PITR incur charges by retention and data volume; check pricing and quotas.
- Backfills generate binlogs and increase network/replica work, potentially lengthening DTS sync lag if replicating.
- Kubernetes migration Jobs consume compute and log retention; ACK One GitOps provisions orchestration resources with plan-dependent costs.
- Canaries running two app versions simultaneously raise temporary compute usage.

Never trade recoverability for minor cost savings. Equally, never keep orphaned shadow tables, temporary snapshots, migration job logs, and idle canary Pods forever; enforce clear retention policies.

## 13. Rollback and Incident Handling: Apps Revert Easier Than Data

### 13.1. What Can Be Rolled Back?

| Incident | Priority Action | Limitation |
| --- | --- | --- |
| App v2 fails, schema only expanded | Roll back image/manifests to v1; keep new column | `v1` must be proven compatible with expanded schema |
| Backfill fails mid-run | Stop job, preserve checkpoint, fix cause, resume | Do not drop new column; never blindly roll back written data |
| Multi-statement DDL fails mid-way | Halt rollout, inspect live schema and migration history | MySQL DDL implicitly commits; partial changes may exist |
| Long metadata lock | Kill/coordinate transaction/DDL per DBA runbook; pause traffic if needed | Do not kill arbitrary connections blindly—can abort active transactions |
| Contract already dropped legacy column | Roll back only to versions not reading/writing old column, or forward fix | Git reverting the app will not restore dropped data |
| Bad data transformation | Isolate change, scope impact, evaluate forward fix or isolated PITR restore test | Full DB restore can discard newer valid transactions |

### 13.2. Post-Release Incident Runbook

1. **Freeze rollout:** pause Argo CD sync or CI releases; keep current Pods safe without auto-pushing more changes.
2. **Classify failure:** app exception, schema mismatch, lock/replica lag, permissions, checksum failure, data corruption.
3. **Gather evidence:** migration version, task logs, RDS metrics, slow queries, binlog/backup status, application traces.
4. **Identify last compatible version:** consult the version-schema compatibility matrix, not merely a "previous" Git tag.
5. **Choose remediation:** app rollback if schema stays compatible; pause/resume backfill; forward migration for DDL; or approved data recovery.
6. **Check data impact:** especially rows written by the new app post-release, external events, and OSS invoices.
7. **Post-check:** app SLOs, data invariants, replication lag, backup status, and health.
8. **Prevent recurrence:** harden migration gates/tests, permissions, alerts, and playbooks.

### 13.3. Why Isn't PITR an Instant Undo Button?

Suppose a migration drops a column at 14:00; between 14:00 and 14:20 customers place 2,000 orders. Restoring RDS to 13:59 directly over production **loses those 2,000 new orders**. Recovery may require:

- Restoring to a **new/isolated instance** at the pre-incident timestamp.
- Comparing and extracting rescued data from the restored instance.
- Reconciling new production transactions, outboxes/events, and external side effects.
- Shifting traffic or copying rows via a detailed plan preventing duplicates or lost orders.

ApsaraDB RDS MySQL provides full/data backups and log backups for PITR within valid windows; eligibility and retention depend on instance configuration. See [RDS restore FAQ](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/faq-about-data-restoration). **Never treat `git revert` or `kubectl rollout undo` as a database recovery plan.**

## 14. Security and Access Control for Migration Pipelines

| Identity | Scoped Permissions | Should Not Have |
| --- | --- | --- |
| App runtime role | DML `SELECT/INSERT/UPDATE/DELETE` on needed schema | `ALTER`, `DROP`, create DB users |
| Migrator/DBA role | DDL on specific schema, full audit | Broad account/root privileges outside scope |
| CI builder | Build/test/push images to Container Registry | Production DB access unless required |
| Release operator | Approve rollouts, inspect DMS tickets/migration status | Direct access to plaintext DB passwords |
| GitOps controller | Manage required manifests in scoped namespaces | Blanket cluster-admin rights if unneeded |
| Auditor | View release history, DMS/ActionTrail/ARMS | Schema or secret modification rights |

Implementation:

- RDS uses private VPC endpoints. Runners in ACK/ECS/CI private networks need valid routing; never expose RDS publicly just for runner visibility.
- Store DB credentials in Kubernetes Secrets/secret managers with proper RBAC/access paths, encryption at rest, and policy-compliant auditing.
- Use TLS for DB connections; verify CA/certificates/hostnames per MySQL driver. With MySQL Connector/J, use `sslMode=VERIFY_IDENTITY` when supported by endpoint and CA.
- Review Git migration scripts like code; require approvals for production SQL, especially destructive DDL.
- When using DMS, separate ticket submitter/approver/executor roles; never let one principal self-approve high-risk changes when separation of duties applies.
- Never print full DSNs/connection strings with passwords or PII-bearing rows to CI logs.
- Avoid un-gated auto-sync for destructive changes; maintain rollback plans and change windows.

## 15. Lab Exercise: Zero-Downtime Order Column Change

### 15.1. Assignment

Test environment on Alibaba Cloud includes:

- RDS MySQL 8.0, database `shopdb`, and table `orders` with ~100,000 synthetic records.
- Spring Boot `order-service` v1 running 3 Pods on ACK or 2 ECS instances.
- CI pipeline building images; deployment manifests watched by ACK One GitOps/Argo CD or an ECS pipeline alternative.
- Test dataset with varied order statuses and a recipient-update API.

Goal: transition `customer_name` to `recipient_name` across **at least two compatible releases**, without `DROP` in the first release, including backfill and post-verification.

### 15.2. Execution Steps

**Step 1 — Baseline and backup.** Verify engine/region, database, app version, Pod/instance count, backup retention, PITR status, and run a staging restore test. Record baseline request rate, p95 latency, and RDS CPU/IOPS.

**Step 2 — Write expand migration.** Create `V20261129_001__add_recipient_name.sql`, review SQL, and run in staging. Confirm the new nullable column via `INFORMATION_SCHEMA.COLUMNS` and verify `v1` still reads/writes.

**Step 3 — Deploy v2 dual-write.** `v2` writes both columns in one transaction; while `v1`/`v2` coexist, `v2` reads the legacy column. Use canary/rolling update and test both create and update requests.

**Step 4 — Drain v1 and run backfill.** Once all old writers stop, backfill by ID ranges. Pause batches on abnormal RDS locks or lag, persist checkpoints, and confirm resumability.

**Step 5 — Verify data.** Run null/mismatch checks by range or aggregate; cross-check sample orders via API and test invoices. Flip the feature flag to read `recipient_name` once criteria pass.

**Step 6 — Prepare contraction.** Explain why `customer_name NOT NULL` must be handled before `v3` writes only the new column. Write the constraint-relaxing migration, test in staging, and deploy compatible `v3`.

**Step 7 — Approved contraction.** After zero legacy consumers/readers remain and the rollback window closes, test `DROP COLUMN customer_name` in staging, evaluate Online DDL/DMS, create a separate migration, and follow production approvals.

**Step 8 — Incident drill.** In staging, abort a backfill batch mid-run and test resuming. Roll back `v2` to a verified version post-expand; explain why rolling back to `v1` is prohibited once `v3` creates rows lacking the legacy column.

### 15.3. Deliverables

1. Diagram of **CI → migration gate → application rollout → canary → backfill → contract**.
2. SQL migration files and version/checksum info or DMS ticket IDs.
3. Compatibility matrix **App v1/v2/v3 × Schema S0/S1/S2**.
4. Least-privilege policy comparing migrator vs. runtime app roles.
5. Before/after RDS/ARMS metrics across each stage.
6. Backfill checkpoints, pause conditions, and mismatch/null results.
7. App rollback workflow and forward-fix/PITR plan if contraction fails.
8. Contract timing policy and designated approvers.

### 15.4. Pass Criteria

| Criterion | Evidence |
| --- | --- |
| Compatible expand | App v1 keeps working after new column added |
| Safe mixed version | App v1/v2 coexist without inconsistent writes while reading legacy |
| Safe backfill | Batched, checkpointed, never overwrites newer data |
| Sound read switch | Zero old writers remain, data reconciled |
| Timed contraction | Zero old consumers or incompatible rollback targets |
| DDL risk | Analyzed metadata locks, online algorithms, and DMS where needed |
| Restore plan | Tested backup/PITR and explained impact on recent transactions |
| GitOps/CI governance | Single migration runner, secrets, approvals, auditing |
| Observability | App/DB metrics and errors correlated |
| Security/cost | Least-privilege roles, backup/DB overhead measured |

### 15.5. Self-Check Questions

1. Why does an active `v1` serving requests mandate **expanding before contracting**?
2. Why shouldn't `v2` treat the new column as its primary read source while `v1` still writes only the old column?
3. What risk arises if `v1` is rolled back after `v3` inserts rows containing only `recipient_name`?
4. Why avoid running DDL from every Pod during Spring Boot startup?
5. What does `flyway_schema_history` track, and why shouldn't applied scripts be casually edited?
6. Why doesn't MySQL DDL auto-revert when a multi-statement migration fails halfway through?
7. Does `LOCK=NONE` guarantee never waiting on metadata locks?
8. Which prerequisites does DMS lock-free schema change impose on keys, binlogs, permissions, and disk?
9. If an Argo CD PreSync Job re-runs on a later sync, what stops applied migrations from repeating?
10. Why can't reverting a Git commit in Argo CD restore a dropped DB column?
11. Why might PITR to 13:59 lose orders placed after 14:00?
12. If a long backfill raises replica lag, how should pause and resume conditions be applied?
13. Why shouldn't the runtime role hold `ALTER/DROP` privileges?
14. When DMS executes migrations, how do you avoid Flyway and DMS duplicating schema edits?
15. Which ARMS/CloudMonitor/RDS metrics guide deciding whether to continue or halt a canary?
16. How can changing enums or data values without changing schemas break older app versions?

## 16. Common Mistakes

**Mistake 1 — Renaming/dropping columns in the same release as new code.** Rolling updates still run old instances; apply expand/migrate/contract across multiple stages.

**Mistake 2 — New app reading the new column while v1 still writes only the old column.** Un-dual-written updates go stale; keep reading old until legacy writers drain and backfill completes.

**Mistake 3 — Letting Hibernate `ddl-auto=update` and Flyway both mutate the DB.** Creates two competing schema mutation sources; isolate a single migrator and set ORM to `validate`/explicit policy.

**Mistake 4 — Running a full-table UPDATE for data migration.** Causes locks, binlog bloat, replica lag, and timeouts; batch, checkpoint, and throttle load.

**Mistake 5 — Believing "online DDL" means zero locks or zero impact.** Native MySQL DDL and DMS lock-free have prerequisites; still monitor metadata locks and I/O overhead.

**Mistake 6 — Assuming reverting a Git commit fixes everything on failure.** GitOps reverts manifests and images, not SQL/mutated rows; maintain compatibility matrices and data runbooks.

**Mistake 7 — Assuming having backups removes the need to test restores.** PITR/retention/permissions have limits; test restores into isolated sandboxes with dummy data beforehand.

**Mistake 8 — Using root DB credentials in the app because the runner needs DDL.** Separate DDL migrator identities from runtime DML identities.

**Mistake 9 — Editing an old Flyway migration and forcing repair.** Hides drift; add a new migration and inspect schema/history.

**Mistake 10 — Ignoring consumers outside HTTP APIs.** Batch jobs, async workers, ETL/DTS, reports, BI, and serverless functions may still read old schemas after `v1` API Pods stop.

**Mistake 11 — Planning contraction without checking old constraints.** `App v3` writing only the new column fails INSERTs if the old column remains `NOT NULL`; add a constraint-relaxing step first.

**Mistake 12 — Assuming DMS updates Flyway history automatically.** Both systems maintain separate states; choose one execution source and perform explicit release reconciliation.

## 17. Official References

Verify the following references against your exact engine versions, regions, frameworks, and services:

1. [Spring Boot – Database Initialization (Flyway/Liquibase)](https://docs.spring.io/spring-boot/how-to/data-initialization.html): migration startup and application configuration.
2. [Alibaba Cloud RDS for MySQL – Online DDL](https://www.alibabacloud.com/help/en/rds/support/how-do-i-perform-ddl-operations-online-on-apsaradb-rds-for-mysql): `ALGORITHM/LOCK` options, metadata locks, and examples.
3. [RDS MySQL – Does RDS support Online DDL?](https://www.alibabacloud.com/help/en/rds/support/does-apsaradb-rds-for-mysql-support-online-ddl-operations-how-do-i-perform-online-ddl-operations-on-an-apsaradb-rds-for-mysql-instance): supported MySQL versions.
4. [Data Management – Enable lock-free schema change](https://www.alibabacloud.com/help/en/dms/enable-the-lock-free-schema-change-feature): prerequisites and native vs. DMS preferences.
5. [Data Management – Perform lock-free DDL operations](https://www.alibabacloud.com/help/en/dms/perform-lock-free-ddl-operations): primary keys, binlogs, disk capacity, tickets, and approvals.
6. [Data Management – Lock-free DML](https://www.alibabacloud.com/help/en/dms/perform-lock-free-dml-operations): batched backfills/updates/deletes in DMS.
7. [Data Management – Change management quick start](https://www.alibabacloud.com/help/en/dms/getting-started/overview-5): tickets, permissions, and SQL governance workflows.
8. [RDS MySQL – Backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide): data/log backups.
9. [RDS MySQL – Configure PITR policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection): recovery windows and retention.
10. [RDS MySQL – Full backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup): backing up before high-risk DDL.
11. [RDS MySQL – Restoration FAQ](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/faq-about-data-restoration): restore options.
12. [ACK One – GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview): Argo CD reconciliation and multi-cluster management.
13. [ACK One – GitOps best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview): coordinating CI/CD, canaries, and rollouts.
14. [Argo CD – Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/): PreSync hooks, ordering, and lifecycles.
15. [ACK One – Build multi-cluster CD pipeline](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/fast-multi-cluster-cd-with-ack-one-gitops): per-environment GitOps deployments.

**Key takeaway:** migrations succeed only when executed with **the right order, right permissions, right schema, right data, and compatibility across all active or rollback-eligible application versions**. On Alibaba Cloud, combine versioned migrations, DMS for large DDL, RDS backups/PITR, pipeline/GitOps gates, and ARMS/CloudMonitor so every release is measurable, verifiable, and safe during incidents.
