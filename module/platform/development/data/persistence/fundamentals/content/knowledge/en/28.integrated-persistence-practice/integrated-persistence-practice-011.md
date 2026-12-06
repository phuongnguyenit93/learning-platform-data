# Restoring Data from Backup in an Isolated Environment

In the **Integrated Persistence Practice** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, taking a backup is only half the job. A backup has real value only when it can be **read, decrypted, restored, and verified** when the primary system fails. A dashboard showing “Backup succeeded” does not prove the restored database holds intact foreign keys, balances, orders, outbox events, or valid state for a Java service to resume safely.

This practice integrates **schemas, transactions, constraints, Java persistence boundaries, durability, security, operational observability, and failure testing**. We use PostgreSQL to create a small business dataset, export a custom-format logical archive, restore it into an **independent target PostgreSQL instance**, and verify not just row counts but inventory invariants, foreign keys, idempotency keys, and event intents. We then examine restore failures, reconciliation methods, RPO/RTO, limits of logical dumps, and procedures specific to physical backups and PITR.

> **Primary objective:** Completing this lab does not mean seeing `pg_restore` return exit code `0`, but **proving within test scope that the restored copy accurately serves committed data and constraints**, without affecting the source or live environments.

## 1. Learning Outcomes and Completion Criteria

After this lab, learners should be able to:

1. Distinguish **logical backups** (e.g., `pg_dump -Fc`) from **physical backups/WAL/PITR**, picking the right restore tool.
2. Provision a restore environment **isolated from production**, with separate database, accounts, storage, network, and access controls.
3. Record a manifest capturing source, timestamp, version, scope, checksum, and excluded external components.
4. Restore a custom archive into an empty target database while checking both exit codes and logs, never ignoring errors.
5. Prove schemas, constraints, foreign keys, and **committed business state** restored intact.
6. Distinguish **data missing inside a backup** from data lost **after the backup point** before failure.
7. Assess external dependencies outside the DB: object storage, secrets/keys, caches, search, brokers, outboxes, read replicas, and async jobs.
8. Write a restore drill report with **observed RPO, RTO**, data checks, remaining gaps, and traffic-opening gates.

### 1.1. Required Deliverables

| Deliverable | Contents | Acceptance Signal |
| --- | --- | --- |
| Backup artifact | PostgreSQL custom archive file | File exists, checksum recorded, `pg_restore -l` reads TOC |
| Restore target | Independent database with test data only | Shares neither DSN nor volume with source or production |
| Verification results | SQL checks for data + invariants | Correct records; inventory and orders match; FK/unique/check intact |
| Recovery record | Source, version, checksum, restore command, timings, errors | Auditable who/where/when execution trail |
| Failure case | At least one restore failure triggered and handled in test | Mid-process errors never treated as success |
| Limitation notes | RPO/RTO, logical vs. physical, external systems | Never claims PITR or regional DR unless actually tested |

### 1.2. Lab Scope

The core lab uses **PostgreSQL 16 in Docker** with **entirely synthetic data**, exposes no PostgreSQL ports to the host, uses no real user backups, and leaves existing systems untouched. Illustrative commands assume a working Docker Engine/CLI with permission to create containers, networks, and volumes. With Docker Desktop on Windows, run `docker` commands in PowerShell; SQL runs via `psql` inside containers so host `psql` installation is unnecessary.

**Never run resets, `DROP`, `pg_restore --clean`, `docker rm`, or `docker volume rm` on unverified database/container/volume names.** Even with the `restorelab-` prefix, confirm no name collides with active resources. The `docker rm` cleanup commands at the end are optional and apply strictly to containers **created by this lab**.

## 2. Backup Types That Must Never Be Conflated

Different PostgreSQL backup formats serve distinct mechanisms:

| Type | Tool/Output Example | Restored With | Key Considerations |
| --- | --- | --- | --- |
| **Logical SQL dump** | `pg_dump` plain SQL output | `psql` into target DB | Human-readable; not physical recovery; verify roles/extensions/schemas |
| **Logical custom archive** | `pg_dump -Fc` | `pg_restore` | Supports TOC inspection and selective restore; not WAL/PITR |
| **Logical directory/tar** | `pg_dump -Fd` / `-Ft` | `pg_restore` | Different packaging and parallelism; needs matching tools |
| **Cluster globals** | `pg_dumpall --globals-only` | Execute SQL with proper privileges | Cluster-wide roles/tablespaces are excluded from single-DB dumps |
| **Physical base backup** | `pg_basebackup` or supported physical tool | **Data directory** restore & server config | Never feed physical backups to `pg_restore` |
| **PITR** | Base backup + continuous WAL segments | PostgreSQL recovery to target/timeline | Needs intact WAL, privileges, keys, config, and target verification |
| **Storage snapshot** | Volume/cloud snapshot | Provider snapshot/restore workflow | Consistency depends on multi-volume snapshotting and DB state |

**This lab performs only custom-archive logical restores.** It verifies schemas and data exported at `pg_dump`'s consistent snapshot, yet **does not prove an organization can fail over in seconds or recover PostgreSQL to an arbitrary LSN**. The physical/PITR section at the end outlines a separate drill with additional prerequisites.

### 2.1. Matching Tool Versions

`pg_dump` has server-version compatibility limits; older clients may fail to dump newer servers. This lab uses **matching PostgreSQL 16 major versions** across source, target, and container tools. When restoring across major versions, consult compatibility docs and thoroughly test extensions, collations, encodings, data types, functions, triggers, and application migrations.

“Both are PostgreSQL” is never enough: a logical dump can restore syntactically while breaking the app due to mismatched extensions, roles, ICU/collation versions, or authentication config.

## 3. Designing Isolation Boundaries Before Touching Data

Lab topology:

```mermaid
flowchart LR
    subgraph LAB["Restore lab: internal Docker network, no DB ports published"]
        S["restorelab-source\nPostgreSQL / lab_source"]
        T["restorelab-target\nPostgreSQL / lab_target"]
    end
    S -->|"pg_dump -Fc"| A["Archive on host\nrestorelab_source.dump"]
    A -->|"docker cp + pg_restore"| T
    T --> V["SQL verification / Java test"]
    P["Live Production"] -. "DO NOT CONNECT" .-> LAB
```

Source and target have **separate containers and Docker volumes**; target receives no live application traffic. The `--internal` Docker network restricts outbound traffic; omitting `-p 5432:5432` avoids exposing DB ports to the host. These are **lab isolation measures**, not comprehensive security hardening against Docker daemon, host, or container-admin privileges.

### 3.1. Safety Rules

1. Use **lab-specific container, database, volume, and network names**; never use production names or connection environment variables.
2. Use synthetic data (`example.invalid`, non-sensitive IDs); never copy backups containing production PII onto personal machines.
3. Never connect the target to **production payment, email, shipping, webhook, or broker sinks**, even after restoring app config.
4. Never start application workers or schedulers against a restored DB without checking for side effects from restored pending outbox/event rows.
5. Restrict read permissions on archives and dispose of artifacts per test policy; dumps typically contain **all source data in readable form**.
6. Explicitly specify source and target in every command; never run `DROP DATABASE` trusting an unverified environment variable.

### 3.2. When Restoring Real Production Backups

A production copy may only be used with **proper authorization, controlled environments, encryption/key management, auditing, and sensitive-data handling policies**. For procedural drills, synthetic data and lab backups suffice; to validate recoverability **of real production backups**, execute inside an organization-approved isolated infrastructure with strict access and post-test erasure controls. Never suggest downloading production backups to personal laptops as a shortcut.

## 4. Provisioning Two Independent PostgreSQL Instances in Docker

Run the commands below on a host with Docker CLI inside a working directory **you choose**; the dump file will appear there. Run each once when no `restorelab-*` resources exist yet.

```powershell
docker network create --internal restorelab-net

docker volume create restorelab-source-data
docker volume create restorelab-target-data

docker run -d --name restorelab-source `
  --network restorelab-net `
  -e POSTGRES_USER=labuser `
  -e POSTGRES_PASSWORD=lab-only-not-secret `
  -e POSTGRES_DB=lab_source `
  -v restorelab-source-data:/var/lib/postgresql/data `
  postgres:16

docker run -d --name restorelab-target `
  --network restorelab-net `
  -e POSTGRES_USER=labuser `
  -e POSTGRES_PASSWORD=lab-only-not-secret `
  -e POSTGRES_DB=lab_target `
  -v restorelab-target-data:/var/lib/postgresql/data `
  postgres:16
```

Trailing backticks are **PowerShell line-continuation characters**—do not copy them verbatim into Bash. In Bash/macOS shells, put each `docker run ...` on one line or use `\`. Password `lab-only-not-secret` is strictly for **synthetic data in an isolated lab**, not a production secret management example.

### 4.1. Waiting for PostgreSQL Readiness

```powershell
docker exec restorelab-source pg_isready -U labuser -d lab_source
docker exec restorelab-target pg_isready -U labuser -d lab_target
```

Freshly started containers may briefly report not ready; proceed only after both accept connections. Inspect container logs if needed:

```powershell
docker logs --tail 50 restorelab-source
docker logs --tail 50 restorelab-target
```

Do not add `-p` since the lab uses `docker exec`. Avoid exposing the database over the network just for Java verification: attach a **test runner container** to the same lab network, or expose ports only under controlled, verified isolation—none of which is needed for the core SQL steps.

## 5. Creating the Business Schema and Consistent Seed Data

This four-table example models:

- `customers`: each customer has a unique email within their tenant.
- `inventory`: stock counts must remain non-negative.
- `orders`: order requests use a stable `request_id`, unique within each tenant.
- `outbox_events`: event intents must reference an existing order.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places order"
    INVENTORY ||--o{ ORDERS : "reserves stock"
    ORDERS ||--o{ OUTBOX_EVENTS : "emits event"
    CUSTOMERS {
        bigint tenant_id PK
        bigint customer_id PK
        text email
    }
    INVENTORY {
        bigint tenant_id PK
        bigint product_id PK
        integer available
    }
    ORDERS {
        bigint tenant_id PK
        bigint order_id PK
        uuid request_id
        integer quantity
        numeric unit_price
    }
    OUTBOX_EVENTS {
        uuid event_id PK
        bigint tenant_id FK
        bigint order_id FK
        text event_type
    }
```

### 5.1. Open `psql` Only Against the Source

```powershell
docker exec -it restorelab-source psql -U labuser -d lab_source
```

Inside `psql`, run all SQL below. `\set ON_ERROR_STOP on` halts scripts on SQL errors; interactively, **stop and investigate** any error rather than leaving an inconsistent backup state.

```sql
\set ON_ERROR_STOP on

BEGIN;

CREATE TABLE customers (
    tenant_id   BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    email       TEXT NOT NULL,
    full_name   TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id),
    UNIQUE (tenant_id, email)
);

CREATE TABLE inventory (
    tenant_id  BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    available  INTEGER NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE orders (
    tenant_id    BIGINT NOT NULL,
    order_id     BIGINT NOT NULL,
    request_id   UUID NOT NULL,
    customer_id  BIGINT NOT NULL,
    product_id   BIGINT NOT NULL,
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    unit_price   NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id),
    UNIQUE (tenant_id, request_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id),
    FOREIGN KEY (tenant_id, product_id)
        REFERENCES inventory (tenant_id, product_id)
);

CREATE TABLE outbox_events (
    event_id      UUID PRIMARY KEY,
    tenant_id     BIGINT NOT NULL,
    order_id      BIGINT NOT NULL,
    event_type    TEXT NOT NULL,
    payload       JSONB NOT NULL,
    published_at  TIMESTAMPTZ,
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, order_id)
);

INSERT INTO customers(tenant_id, customer_id, email, full_name)
VALUES (7, 21, 'restore-lab-customer@example.invalid', 'Restore Lab');

INSERT INTO inventory(tenant_id, product_id, available)
VALUES (7, 101, 10);

-- Simulate one valid order in the same transaction.
UPDATE inventory
SET available = available - 2
WHERE tenant_id = 7 AND product_id = 101 AND available >= 2;

INSERT INTO orders
    (tenant_id, order_id, request_id, customer_id,
     product_id, quantity, unit_price)
VALUES
    (7, 5001, '11111111-1111-4111-8111-111111111111',
     21, 101, 2, 125.50);

INSERT INTO outbox_events
    (event_id, tenant_id, order_id, event_type, payload)
VALUES
    ('22222222-2222-4222-8222-222222222222',
     7, 5001, 'OrderCreated',
     '{"orderId":5001,"tenantId":7,"quantity":2}'::jsonb);

COMMIT;
```

In this step, the `UPDATE` deducts stock from 10 to 8, expected to update one row. In real Java code, check **affected rows = 1** and roll back otherwise; this seed script uses known fixture values for demonstration. If `CREATE TABLE` or `INSERT` fails, do not take a backup until the full transaction succeeds and tables match expectations.

### 5.2. Verify Data Directly on the Source

In source `psql`:

```sql
SELECT tenant_id, customer_id, email FROM customers;

SELECT tenant_id, product_id, available FROM inventory;

SELECT order_id, request_id, quantity, unit_price
FROM orders
WHERE tenant_id = 7;

SELECT event_id, event_type, published_at
FROM outbox_events;
```

Expected state:

| Object | Expected Value |
| --- | --- |
| Customer | Tenant `7`, customer `21`, synthetic email |
| Inventory | Product `101`, `available=8` |
| Order | Order `5001`, `quantity=2`, `unit_price=125.50` |
| Request ID | `11111111-1111-4111-8111-111111111111` |
| Outbox | One `OrderCreated`, `published_at IS NULL` |

`published_at IS NULL` means the event intent was saved yet no worker has dispatched it. Upon restore, **never start production workers that might replay emails or charges from old/test events**; real recoveries require explicit replay and idempotency rules.

Exit `psql` with `\q` after checking.

## 6. Creating a Custom-Format Backup on the Source

### 6.1. Dump Using the PostgreSQL 16 Client Inside the Container

```powershell
docker exec restorelab-source pg_dump `
  -U labuser `
  -d lab_source `
  -Fc `
  --file=/tmp/restorelab_source.dump
```

`-Fc` selects **custom archive** format. `pg_dump` captures a consistent database snapshot as PostgreSQL supports during export, without freezing time or blocking production writes. Changes committed **after `pg_dump`'s snapshot** are absent from the archive. Because no concurrent writes occur during this lab step, the dataset stays easy to verify.

If the command exits non-zero, **never treat the dump file as a valid backup**. Inspect stderr, connection targets, disk space, and write permissions. A truncated file still has a plausible filename.

### 6.2. Copy the Backup to the Host

```powershell
docker cp restorelab-source:/tmp/restorelab_source.dump .\restorelab_source.dump
```

This file contains only **synthetic lab data**. In practice, backups carrying sensitive data must copy solely into controlled storage with encryption, access controls, checksums, and retention—never into shared downloads or unmanaged laptops.

### 6.3. Record the SHA-256 Checksum

In PowerShell inside the directory containing the file:

```powershell
Get-FileHash -Path .\restorelab_source.dump -Algorithm SHA256
```

Record the hash in your manifest. **Checksums verify byte-level equality**, not that the backup holds every required record, nor authenticity if an attacker can alter **both file and hash**. Real systems protect manifest integrity with separate permissions, signatures, or audit controls.

### 6.4. Store a Recovery Manifest

Example manifest to record in your lab notes:

```yaml
backup_kind: postgres-logical-custom
source_environment: restorelab-source
source_database: lab_source
postgres_major: 16
backup_file: restorelab_source.dump
sha256: "<actual output from Get-FileHash>"
captured_at_utc: "<actual timestamp>"
scope: single-database
expected_tables:
  - customers
  - inventory
  - orders
  - outbox_events
expected_business_state:
  tenant_id: 7
  product_id: 101
  inventory_available: 8
  order_id: 5001
  expected_orders: 1
  expected_outbox_events: 1
restore_target: restorelab-target/lab_target
```

This is an **informational template**, not an extra file required in the module repository. Log these fields in your lab tracker or ops form—never fabricate hashes or timestamps. Production manifests also track backup chains/WAL ranges, encryption keys, migration versions, roles/extensions, retention/owners, and verification outcomes.

### 6.5. Scope Limits of a Dump

`pg_dump -d lab_source` exports **objects and data inside one database**, not a full cluster snapshot. Global objects such as **roles and tablespaces** require separate tooling/procedures. Nor does a dump include:

- Files/objects in buckets, emails, payments, or external storage.
- Runtime secrets, encryption keys, credentials, DNS/SSL configs, or service discovery.
- Full server/cluster settings, replication slots, WAL archives, and HA metadata.
- Writes committed after the dump snapshot.
- Downstream systems outside this DB.

If the application needs those components to serve traffic, maintain a **dependency manifest** and separate recovery steps. A clean logical restore does not automatically mean the service can start and resume immediately.

## 7. Inspecting the Archive Before Restoring

Never wait until after restore to verify the artifact. First copy the archive to the target container:

```powershell
docker cp .\restorelab_source.dump restorelab-target:/tmp/restorelab_source.dump
```

### 7.1. Compare Source and Target Checksums

```powershell
Get-FileHash -Path .\restorelab_source.dump -Algorithm SHA256

docker exec restorelab-target sha256sum /tmp/restorelab_source.dump
```

Compare all 64 hex characters case-insensitively. If checksums differ, **stop and investigate**; never restore from an artifact of uncertain integrity.

### 7.2. List the Custom Archive Table of Contents

```powershell
docker exec restorelab-target pg_restore -l /tmp/restorelab_source.dump
```

The TOC lists schema definitions, tables, data, constraints, indexes, and related dump items. Confirm expected objects appear, yet note that **a readable TOC does not prove every data block decompresses and restores cleanly**. End-to-end confidence requires restoring and querying data.

### 7.3. Confirm the Target Is Truly Empty

Before restoring, connect to the **target**, never the source:

```powershell
docker exec -it restorelab-target psql -U labuser -d lab_target
```

In target `psql`:

```sql
SELECT current_database(), current_user,
       inet_server_addr(), inet_server_port();

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
```

On a fresh target, none of the four business tables should exist. `inet_server_addr()` may return `NULL` over container Unix sockets, so never rely on it alone to tell servers apart—verify the **container name in `docker exec`**, database name, and host metadata. Exit with `\q`.

**Never restore over a database holding real data.** If the target already contains active tables, stop and check your resources; never casually run `DROP SCHEMA public CASCADE` to “clear it quickly.”

## 8. Executing a Controlled Restore

Against the **fresh, empty target**, run:

```powershell
docker exec restorelab-target pg_restore `
  -U labuser `
  -d lab_target `
  --no-owner `
  --no-privileges `
  --single-transaction `
  --exit-on-error `
  /tmp/restorelab_source.dump
```

Flag breakdown:

| Flag | Meaning | Notes |
| --- | --- | --- |
| `-d lab_target` | Connects to existing target database | Does not run `CREATE DATABASE` here |
| `--no-owner` | Skips restoring original object ownership | Helpful when source/target roles differ, yet verify real privileges afterward |
| `--no-privileges` | Skips `GRANT`/`REVOKE` statements | Not a production access-control substitute; grant privileges deliberately |
| `--single-transaction` | Runs restore in one transaction per tool/command behavior | Avoids half-restored state on failure for transactional objects |
| `--exit-on-error` | Halts on first error | Refuses to ignore mid-restore failures |

Single-transaction mode is convenient for **small labs**, yet unsuitable for huge production restores due to lock duration, WAL spikes, bloat, and lack of parallelism; plan dedicated multi-phase strategies for production. Avoid `--clean` here: it emits `DROP` statements that are dangerous if pointed at the wrong database.

### 8.1. Verify Command Success

Right after `docker exec ... pg_restore`, check the shell exit code. In PowerShell:

```powershell
$LASTEXITCODE
```

Expect `0`. If non-zero, inspect stderr and target DB state; **never mark the step PASS**. Exit code `0` is necessary, yet **insufficient** to prove business data, permissions, and external dependencies are intact.

### 8.2. Why Avoid Restoring into the Source Instance?

Even into a differently named database on the same PostgreSQL instance, a misconfigured command or `--clean --create` can affect live objects. Using **separate containers, volumes, and DBs** limits the blast radius. In real recoveries, targets also require isolation across cloud accounts, projects/namespaces, and networks per security rules.

### 8.3. Read Back the Target—Don't Rely Only on Logs

```powershell
docker exec -it restorelab-target psql -U labuser -d lab_target
```

Even when `pg_restore` exits cleanly, you must **verify schemas, data, and invariants** on the target DB itself. Never clean up the lab or start applications right after seeing exit code `0`.

## 9. Verifying Restored Data with Explicit SQL Criteria

Run all queries in this section **solely against `restorelab-target/lab_target`**. Never query the source to assert restore success—the source still holds valid data even if the target restore failed.

### 9.1. Confirm Database and Objects

In target `psql`:

```sql
\set ON_ERROR_STOP on

SELECT current_database(), current_user;

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_name IN
      ('customers', 'inventory', 'orders', 'outbox_events')
ORDER BY table_name;
```

You must see `lab_target` and all four tables. If any table is missing, the restore **failed**; never manually patch a missing table and report “backup complete” without investigating why it vanished.

### 9.2. Verify Row Counts and Business State

```sql
SELECT
    (SELECT COUNT(*) FROM customers) AS customer_count,
    (SELECT COUNT(*) FROM inventory) AS inventory_count,
    (SELECT COUNT(*) FROM orders) AS order_count,
    (SELECT COUNT(*) FROM outbox_events) AS outbox_count;
```

Each count should equal `1`. Yet **matching row counts do not prove identical data**: two databases can each hold one order with different tenants, quantities, unit prices, or request IDs.

Detailed cross-table verification query:

```sql
SELECT
    o.tenant_id,
    o.order_id,
    o.request_id,
    c.customer_id,
    c.email,
    o.product_id,
    o.quantity,
    o.unit_price,
    o.quantity * o.unit_price AS line_total,
    i.available,
    e.event_id,
    e.event_type,
    e.published_at
FROM orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
JOIN inventory AS i
  ON i.tenant_id = o.tenant_id
 AND i.product_id = o.product_id
JOIN outbox_events AS e
  ON e.tenant_id = o.tenant_id
 AND e.order_id = o.order_id
WHERE o.tenant_id = 7
  AND o.order_id = 5001;
```

Expect **one row** matching the seeded `request_id`, `quantity=2`, `unit_price=125.50`, `line_total=251.00`, `available=8`, event `OrderCreated`, and `published_at IS NULL`. If the `JOIN` returns empty, never infer from `COUNT(orders)=1` that relationships restored cleanly.

### 9.3. Readable Pass/Fail Assertions

```sql
SELECT
    (SELECT COUNT(*) = 1 FROM customers
     WHERE tenant_id = 7 AND customer_id = 21
       AND email = 'restore-lab-customer@example.invalid')
         AS customer_ok,

    (SELECT COUNT(*) = 1 FROM inventory
     WHERE tenant_id = 7 AND product_id = 101
       AND available = 8)
         AS inventory_ok,

    (SELECT COUNT(*) = 1 FROM orders
     WHERE tenant_id = 7 AND order_id = 5001
       AND request_id = '11111111-1111-4111-8111-111111111111'::uuid
       AND quantity = 2 AND unit_price = 125.50)
         AS order_ok,

    (SELECT COUNT(*) = 1 FROM outbox_events
     WHERE event_id = '22222222-2222-4222-8222-222222222222'::uuid
       AND tenant_id = 7 AND order_id = 5001
       AND event_type = 'OrderCreated'
       AND published_at IS NULL)
         AS outbox_ok;
```

All four columns must return `t`. This checks a **known lab dataset**, not an automated verifier for billions of production rows. At scale, verify **critical data manifests, constraints, aggregates/hashes, and business-key reconciliations** with scalable workflows.

### 9.4. Verifying Inventory–Order Invariants

```sql
SELECT
    i.tenant_id,
    i.product_id,
    i.available,
    COALESCE(SUM(o.quantity), 0) AS ordered_quantity,
    i.available + COALESCE(SUM(o.quantity), 0)
        AS reconstructed_initial_stock
FROM inventory AS i
LEFT JOIN orders AS o
  ON o.tenant_id = i.tenant_id
 AND o.product_id = i.product_id
WHERE i.tenant_id = 7 AND i.product_id = 101
GROUP BY i.tenant_id, i.product_id, i.available;
```

Expect `available=8`, `ordered_quantity=2`, `reconstructed_initial_stock=10`. **Only in this lab model** does every order correspond to one deduction from initial stock 10; production systems include restocks, cancellations, returns, reservations, and multiple states, so never apply this formula blindly to production.

### 9.5. Verifying Restored Constraints

```sql
SELECT
    conrelid::regclass AS table_name,
    conname,
    contype,
    convalidated
FROM pg_constraint
WHERE conrelid IN (
    'public.customers'::regclass,
    'public.inventory'::regclass,
    'public.orders'::regclass,
    'public.outbox_events'::regclass
)
ORDER BY table_name, conname;
```

`contype` identifies primary key, unique, foreign key, and check constraints; `convalidated` reports validation state where applicable. Confirm every required business constraint is present rather than merely seeing “some rows in `pg_constraint`.”

If production depends on triggers, partial indexes, expression indexes, Row-Level Security, extensions, or custom roles, verify those explicitly **via catalog queries and behavioral checks** rather than assuming this simple lab dump covers them.

## 10. Behavioral Constraint Testing Without Polluting the Target

Having four tables and valid rows still does not prove the **schema rejects invalid new writes**. Run negative tests inside **the test target** forcing the DB to enforce constraints.

### 10.1. Testing Unique Constraint Inside a Subtransaction

In target `psql`:

```sql
DO $$
BEGIN
    BEGIN
        INSERT INTO orders
            (tenant_id, order_id, request_id, customer_id,
             product_id, quantity, unit_price)
        VALUES
            (7, 5002, '11111111-1111-4111-8111-111111111111',
             21, 101, 1, 125.50);

        RAISE EXCEPTION
            'FAIL: duplicate request_id unexpectedly accepted';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'PASS: unique constraint rejects duplicate';
    END;
END
$$;
```

If the unique constraint holds, the duplicate `(tenant_id, request_id)` raises `unique_violation` and prints `PASS`. If accepted unexpectedly, `RAISE EXCEPTION` fails the `DO` block and rolls back the statement so no dummy order lingers. **Never run intentional write tests like this against production.**

### 10.2. Testing FK Rejects Nonexistent Customer

```sql
DO $$
BEGIN
    BEGIN
        INSERT INTO orders
            (tenant_id, order_id, request_id, customer_id,
             product_id, quantity, unit_price)
        VALUES
            (7, 5003, '33333333-3333-4333-8333-333333333333',
             999999, 101, 1, 125.50);

        RAISE EXCEPTION
            'FAIL: missing customer unexpectedly accepted';
    EXCEPTION WHEN foreign_key_violation THEN
        RAISE NOTICE 'PASS: FK rejects missing customer';
    END;
END
$$;
```

### 10.3. Testing CHECK Rejects Negative Stock

```sql
DO $$
BEGIN
    BEGIN
        UPDATE inventory
        SET available = -1
        WHERE tenant_id = 7 AND product_id = 101;

        RAISE EXCEPTION
            'FAIL: negative stock unexpectedly accepted';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS: CHECK rejects negative stock';
    END;
END
$$;
```

PL/pgSQL `BEGIN ... EXCEPTION` wraps the inner block in a subtransaction that rolls back on error. Afterward, verify:

```sql
SELECT COUNT(*) FROM orders;
SELECT available FROM inventory
WHERE tenant_id = 7 AND product_id = 101;
```

Expect **one order and inventory still 8**. This is a lab-scoped check; in real applications, test via repository/JDBC adapters to verify both **generated SQL and exception mapping**, not just DB constraints.

## 11. Verifying Recovery at the Java/JDBC Boundary

For a Java service, data existing in the database does not guarantee the repository can read it: schema search paths, DB roles, enum mappings, timezones, migration versions, or connection config may break.

### 11.1. Confirm DSN Points Strictly to the Restore Target

Because the container publishes no host ports, a test runner container attached to `restorelab-net` connects using hostname `restorelab-target`:

```text
jdbc:postgresql://restorelab-target:5432/lab_target
```

This **DSN works only from containers on that Docker network**, not directly from JVMs on the host. To run Java on the host, configure secure isolated networking; **never take a production JDBC URL** and merely swap the database name.

### 11.2. Reading Back Data via JDBC

Minimal Java example:

```java
public final class RestoreVerification {
    public static void verify(Connection connection)
            throws SQLException {
        try (PreparedStatement ps = connection.prepareStatement(
                "SELECT i.available, o.quantity, o.unit_price " +
                "FROM inventory i " +
                "JOIN orders o " +
                "  ON o.tenant_id = i.tenant_id " +
                " AND o.product_id = i.product_id " +
                "WHERE o.tenant_id = ? AND o.order_id = ?")) {
            ps.setLong(1, 7L);
            ps.setLong(2, 5001L);

            try (ResultSet rows = ps.executeQuery()) {
                if (!rows.next()) {
                    throw new AssertionError("Restored order missing");
                }
                int available = rows.getInt("available");
                int quantity = rows.getInt("quantity");
                BigDecimal price = rows.getBigDecimal("unit_price");

                if (available != 8 || quantity != 2 ||
                        price.compareTo(new BigDecimal("125.50")) != 0) {
                    throw new AssertionError("Restore data mismatch");
                }
                if (rows.next()) {
                    throw new AssertionError("Duplicate restored rows");
                }
            }
        }
    }
}
```

`Connection` comes from a `DataSource` **pointing exclusively to the lab target**; imports and runner boilerplate are omitted to focus on the contract. `BigDecimal.compareTo()` checks numeric equality without tripping on scale formatting differences outside expected bounds.

### 11.3. Separating Read Tests from Write Tests

Run in sequence:

1. **Read-only verification:** inspect tables, constraints, sample rows, and invariants.
2. **Controlled-write verification:** use a dedicated test tenant/ID in target, exercise unique/FK/check or a Java transaction, and roll back.
3. **Post-write verification:** read back from a fresh transaction confirming no partial writes remain.
4. **Application smoke test:** launch the service with **email, payment, webhook, consumers, and side-effecting schedulers disabled**, and egress to production blocked.

**Never start a production-configured app against a restored database just to “see if the API works.”** Restored unpublished outbox events can trigger real notifications, charges, or downstream syncs once workers start.

## 12. Measuring Recovery Time and Distinguishing RTO from Restore Time

Operational success is more than running `pg_restore`. To measure **Recovery Time Objective (RTO)**, measure elapsed time from incident declaration under the failure model until the service satisfies **acceptable serving criteria**.

Milestones to record:

| Milestone | Event |
| --- | --- |
| T0 | Incident/drill start declared |
| T1 | Backup artifact, keys, and manifest located and verified |
| T2 | Isolated target provisioned and ready |
| T3 | `pg_restore` finishes error-free |
| T4 | SQL/JDBC correctness checks pass |
| T5 | Dependencies, migrations, roles, outbox/caches verified per scope |
| T6 | Service meets acceptance criteria and can serve safely |

**`pg_restore` duration** is `T3 - T2`, whereas **observed RTO** in this drill is `T6 - T0`. Never claim a 30-second RTO just because `pg_restore` took 30 seconds while validation, app startup, or object-storage recovery took another 30 minutes.

### 12.1. RPO: What Point in Time Does the Dump Capture?

**Recovery Point Objective (RPO)** defines the maximum acceptable data loss measured in time for a failure class. A logical dump captures one snapshot point; writes committed **after the snapshot** do not exist in that archive.

Suppose:

```text
09:00  pg_dump captures snapshot S.
09:05  User places order B and receives COMMIT confirmation.
09:10  Primary fails.
09:20  Restore solely from dump S.
```

The database restored from S **will not contain order B**, even though every restore and consistency check for S passes. That is **point-in-time data loss**, not a `pg_restore` bug. Lowering RPO requires WAL/PITR, synchronous/managed replication, and reconciliation against operational ledgers.

### 12.2. What RPO/RTO Did This Lab Actually Prove?

This lab measures **how long it takes to restore a custom archive and verify synthetic data criteria**. It did not test live primary node loss, automated failover, WAL archiving, remote regions, production key recovery, or commits occurring **after the dump**. Reports must state accurately:

> “Custom logical archive restored and passed verification in an isolated PostgreSQL 16 lab. Elapsed time was measured for the lab workflow. No production RPO/RTO or PITR claims apply without testing those specific systems and failure modes.”

Never fabricate RPO/RTO numbers in reports. Every figure must trace to real drill timestamps with clear start and end definitions.

## 13. Controlled Fault Testing: When Restores Cannot Complete

Testing only happy-path restores is insufficient. You need to know **where failures surface**, **how the target is affected**, and **how to retry without damaging unrelated data**.

### 13.1. Attempting a Second Restore on the Same Test Target

Once the first restore succeeds, **you must not blindly rerun** `pg_restore` against the same populated database. In the lab, you can deliberately test detection of operator error by repeating the command with `--single-transaction --exit-on-error` **on the test target only**:

```powershell
docker exec restorelab-target pg_restore `
  -U labuser `
  -d lab_target `
  --no-owner `
  --no-privileges `
  --single-transaction `
  --exit-on-error `
  /tmp/restorelab_source.dump
```

PostgreSQL/`pg_restore` should fail because tables/objects already exist, returning a **non-zero** exit code and rolling back the restore transaction per semantics. Verify afterward that the four tables and original data remain untouched. **Do not reflexively “fix” this with `--clean`**, because `--clean` drops existing objects; in production, you must confirm the target is disposable and backed up first.

This test catches a common operational gap: restore scripts lacking a **preflight empty-target/environment check** that get invoked twice. Note that this tiny lab does not capture all risks of large production databases with hundreds of objects and extensions.

### 13.2. Missing, Corrupted, or Checksum-Mismatched Archives

Faults to test in isolated environments:

| Fault | Signal to Check | Correct Response |
| --- | --- | --- |
| Missing file | `docker cp`/`pg_restore` cannot open path | Stop, verify artifact/path; never guess similarly named files |
| Manifest checksum mismatch | SHA-256 differs | Quarantine artifact, locate valid source; do not restore |
| Truncated/corrupted file | `pg_restore -l` or restore fails | Mark artifact unusable; pull another verified backup |
| Dump missing required table | TOC/verification lacks object | Audit dump scope/filters; never mark backup verified |
| Role/privilege mismatch | Permission/owner/extension errors | Restore globals and grants intentionally; never grant superuser blindly |
| Non-empty target DB | `relation already exists` | Inspect target; provision a fresh target instead of wiping blindly |
| Target out of disk space | Restore fails writing data/WAL/indexes | Resolve capacity; never treat partial restore as done |
| Version/extension mismatch | DDL/type/function/collation errors | Provision compatible stack or execute tested migration plan |

**Never corrupt your only valid backup artifact to test failures.** To test corruption, copy the lab file to a separate test artifact and fresh target, alter the copy in a controlled way, and verify failure detection while keeping the clean artifact intact. Keep all such tests completely separate from production and real backups.

### 13.3. Mid-Restore Failures: Why Exit Codes Matter

If `pg_restore` runs **without stopping on errors**, it can continue loading later objects and print errors at the end. The target database ends up with **partial schema/data** that an operator might mistake for complete.

In this lab, `--exit-on-error` with `--single-transaction` makes small restores clean to reason about. Large production restores often use multi-phase, parallel restores with checkpoints; there you must explicitly track:

1. Whether each phase completed cleanly.
2. Which objects can be safely re-run.
3. Whether any data risked double-loading.
4. Whether to discard the failed target and rebuild from scratch.
5. When acceptance criteria pass before opening traffic.

**A partially restored database does not mean a partially safe service.** Cross-table transaction/domain boundaries served from unverified partial state corrupt business integrity.

### 13.4. Recoverability Depends on Privileges and Keys

An encrypted archive in backup storage can become unreadable during a disaster even if every byte survives. Verify:

- Key stores (KMS/HSM) and decryption access when the primary account or region is down.
- Credentials and IAM roles tailored for the **restore target**, never copying production secrets into lab scripts.
- Extensions, schema owners, roles, and `GRANT`s post-restore.
- TLS certificates, networking, and DNS for restored applications.
- Key rotation or credential revocation once drills conclude.

Backups need **the same security classification as source data**. Dropping dumps into public buckets or unencrypted laptops for “convenience” is a serious data-security violation.

## 14. Extended Lab: Verifying Snapshot Points and Post-Backup Writes

This exercise proves **logical backups omit writes occurring after the snapshot**. Run **only with synthetic data**, after creating the clean archive in step 6.

### 14.1. Executing a Transaction After Taking the Backup

On **lab source**, open `psql`:

```powershell
docker exec -it restorelab-source psql -U labuser -d lab_source
```

Run:

```sql
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE tenant_id = 7
  AND product_id = 101
  AND available >= 1;

INSERT INTO orders
    (tenant_id, order_id, request_id, customer_id,
     product_id, quantity, unit_price)
VALUES
    (7, 5002, '44444444-4444-4444-8444-444444444444',
     21, 101, 1, 50.00);

INSERT INTO outbox_events
    (event_id, tenant_id, order_id, event_type, payload)
VALUES
    ('55555555-5555-4555-8555-555555555555',
     7, 5002, 'OrderCreated',
     '{"orderId":5002,"tenantId":7,"quantity":1}'::jsonb);

COMMIT;
```

With the original seed and this transaction committed, the **source** now has two orders, inventory `7`, and two outbox events. Yet the **earlier archive** still holds one order, inventory `8`, and one outbox event.

### 14.2. Comparing Source and Target Again

Run on both databases:

```sql
SELECT COUNT(*) AS orders FROM orders;
SELECT COUNT(*) AS outbox_events FROM outbox_events;
SELECT available
FROM inventory
WHERE tenant_id = 7 AND product_id = 101;
```

| Source | Orders | Outbox | Inventory |
| --- | ---: | ---: | ---: |
| Source **after** extra transaction | 2 | 2 | 7 |
| Target restored from dump **before** extra transaction | 1 | 1 | 8 |

This divergence is **expected for the snapshot boundary**. Never “fix” it by copying a few trailing rows to the target and claiming logical dumps give zero RPO. In production, acknowledged post-snapshot writes require RPO-aligned recovery/reconciliation: WAL/PITR, replication protocols, operation ledgers, or approved repair workflows.

### 14.3. Why Shouldn't a New Dump Silently Overwrite the Old One?

If you take a new archive after the extra transaction, it represents a different point in time. Keep separate manifests per artifact for valid comparisons. **Never overwrite the baseline dump file used for the snapshot test** when demonstrating potential data loss between backup points.

## 15. When Physical Restore or PITR Is Required: A Completely Different Workflow

To recover to **a moment right before an accidental deletion**, custom-format `pg_dump` cannot replay WAL to a target timestamp. PostgreSQL physical recovery uses a **physical base backup and continuous WAL segments**; recovery targets, timelines, and server configuration are all critical.

### 15.1. Model of a PITR Drill

```mermaid
flowchart LR
    A["Primary PostgreSQL\nwriting WAL"] --> B["Physical base backup"]
    A --> C["Continuous WAL archive"]
    B --> D["Isolated restore target"]
    C --> D
    D --> E["Replay WAL to restore target"]
    E --> F["Verification + timeline + SQL assertions"]
    F --> G["Acceptance / report"]
```

A PITR test timeline:

```text
T0  Physical base backup starts/completes per backup tool.
T1  Commit a synthetic canary record.
T2  Execute an erroneous DELETE in test environment.
T3  Stop source / simulate database loss.
T4  Restore base backup + WAL to moment immediately before DELETE.
T5  Query target:
      - Canary committed at T1 is present if covered by WAL target.
      - DELETE at T2 is absent if target precedes it.
      - Schema/constraints and app pass readiness checks.
```

**A `-Fc` dump carries no WAL history for this process.** Never run `pg_restore` against a physical `PGDATA` directory, and never copy a live `PGDATA` via plain file copy without a consistent backup protocol/snapshot and call it a valid base backup.

### 15.2. Prerequisites Before Running Real PITR

A dedicated PITR setup needs:

1. Physical backups taken via PostgreSQL/supported backup tooling with manifests, checksums, and readability verified.
2. **WAL archiving** configured and verified to have no gaps.
3. Explicit **recovery target** (timestamp, transaction ID, or LSN per version) and timeline handling.
4. Procedures to provision/start an **isolated target data directory** without touching the source.
5. Modern recovery settings matching your PostgreSQL version (e.g., signal files and recovery parameters rather than obsolete `recovery.conf` guides).
6. Encryption keys, credentials, file permissions, tablespace mappings, and required extensions.
7. Post-replay data validation and fallback handling if the recovery target isn't reached.

Modern PostgreSQL changed recovery configuration relative to legacy releases: never blindly copy outdated `recovery.conf` snippets. Choosing a timestamp target also requires accounting for timezones, clock skew across nodes, transaction commit boundaries, and the fact that **a wall-clock timestamp does not cleanly pinpoint a single business event**.

### 15.3. Choosing a Recovery Strategy for Accidental Deletions

If the primary kept serving valid transactions after a bad `DELETE`, restoring the entire primary to before the `DELETE` **discards all valid writes afterward**. Alternatives include:

- Restore PITR into an **isolated database** to extract and reconcile the deleted rows, then apply a controlled repair to the live system.
- If full rollback is necessary, announce the RPO and data-loss scope and execute cutover per runbook.
- Keep the system in read-only or degraded mode until consistency is verified.

**Never overwrite a live write-accepting primary** just because of one bad `DELETE`. Isolated restores let you investigate historical state without wiping newer valid writes.

### 15.4. Zero RPO Requires Its Own Contract

Synchronous replication, WAL durability, and failover orchestration shrink data-loss windows, yet **RPO=0** holds only under specific failure classes, ACK policies, and topologies. Having a physical base backup never automatically guarantees surviving primary loss with every ACKed write intact.

## 16. After Database Restore: What Else Must Be Reconciled?

This lab uses only four tables, while real Java applications span many stores and external systems. Post-restore, each component may sit at a **different point in time**:

```text
Restored PostgreSQL primary:   snapshot S
PostgreSQL replica:            does not automatically match new primary
Outbox events:                 state as of snapshot S
Message broker:                may have already processed events after S
Search index:                  may contain data newer than S
Redis cache:                   may hold keys/versions from before or after S
Object storage:                may contain files uploaded after S
Payment provider:              external transactions still occurred
Application config/secrets:    may differ from snapshot S time
```

**Never treat “DB restore succeeded” as a green light to blindly turn on every consumer, scheduler, and write API.** An outbox row restored with `published_at IS NULL` may have **already been published** before the outage while its mark-sent update happened after snapshot S; restarting the worker sends a duplicate event. Consumers must be idempotent, or reconciled against downstream systems before re-enabling.

### 16.1. Component-by-Component Recovery Matrix

| Component | Post-Restore Question | Verification / Repair Plan |
| --- | --- | --- |
| Database primary | Are tables/indexes/constraints, ACKed writes, and last tx within RPO? | Schema checks, SQL/JDBC queries, ledger reconciliation |
| Read replicas | Are they following the new primary on the right timeline/LSN? | Rebuild/reattach per HA runbook; measure replay lag |
| Redis/cache | Are keys older than DB or left from a different timeline? | Invalidate/rebuild, version barriers, TTL/freshness policy |
| Search/read models | Were post-S events missed or stale events replayed? | Rebuild from authoritative source + reconcile CDC/offsets |
| Message broker | Which events were ACKed and applied by consumers? | Event IDs, inbox/outbox, lag/offsets, reconciliation |
| Payments/emails/partners | Which external side effects occurred after S that DB forgot? | Query provider by operation ID; never retry blindly |
| Object storage | Which files exist unreferenced by DB, or vice versa? | Manifest object IDs, checksums, versions/generations |
| Erasure requests | Did restoring an older snapshot resurrect deleted user data? | External deletion ledger + replay before go-live |
| Schema/code | Does the deployed binary match the restored schema? | Migration compatibility and side-effect-disabled smoke tests |
| Security | Are roles, `GRANT`s, RLS, keys, and tenant boundaries intact? | Test using production-equivalent principals |

### 16.2. Events and Payments Never “Roll Back with Backup”

Suppose a user paid successfully at T1, while snapshot S from T0 still shows the order `PENDING`. Restoring the DB to S **does not refund the charge at the payment provider**. If the app sees `PENDING` and re-charges with a new operation ID, the customer gets double-charged.

Therefore you need:

1. Stable operation/payment IDs and provider status lookup mechanisms.
2. Reconciliation across the restored DB, payment provider, and independent transaction logs.
3. Audited repair steps distinguishing `CHARGED`, `UNKNOWN`, `REFUND_PENDING`, and real states.
4. No sending emails or webhooks from restored outboxes without confirming prior dispatch or ensuring downstream duplicate tolerance.

Restoring **recovers one source's state**—it does not rewind clocks across external systems.

### 16.3. Old Restores and Data-Deletion Obligations

A customer deleted from production after snapshot S can reappear when restoring S. Systems with deletion obligations need a **deletion ledger or workflow independent of restore points** to:

- Fetch erasure requests accepted after S.
- Re-apply deletions/anonymization per scope and legal-hold rules.
- Purge or rebuild caches/search/analytics holding old copies.
- Verify no erased data is served before opening traffic.

`SELECT COUNT(*)` matching backup S does not make the restored environment legally or operationally ready to serve traffic.

## 17. Security Gate Before Giving Applications Target Access

A restore target is a **copy of data**, requiring protection at least commensurate with the source. This lab uses synthetic data, yet real operations enforce layered controls:

### 17.1. Isolating Side-Effect Sinks

```text
Restore target
   ├── Read-only SQL/JDBC verifier     → allowed
   ├── Controlled write tests          → synthetic data / test tenants only
   ├── Web API smoke tests             → side effects disabled
   ├── Outbox publisher                → blocked from production sinks
   ├── Email/payment/notifications     → network policy blocks production
   ├── Schedulers, batches, migrations → do not auto-start
   └── Admin/debug endpoints           → authorized operators only
```

Never rely solely on a flag like `SEND_EMAIL=false` to protect production if containers still hold live credentials and network egress to providers. For sensitive data, enforce **network isolation, IAM separation, and distinct test credentials**. Never start full services post-restore until verifying config cannot reach live sinks.

### 17.2. Authorization and RLS

In this lab, `--no-owner --no-privileges` simplifies restoring under one role; that does not mean production permissions were restored. Applications using Row-Level Security, multiple roles, and tenant isolation must:

- Recreate/restore roles and `GRANT`s per approved design.
- Verify `ALTER ROLE`, `search_path`, default privileges, and extensions.
- Run SQL/integration tests under the **normal application role**, not just superuser.
- Verify tenant A cannot read/edit/delete tenant B rows even with matching local IDs.
- Ensure verification principals can distinguish **“does not exist”** from **“hidden by privileges.”**

Never deploy a single all-powerful role across services just because restore checks passed as superuser.

### 17.3. Backup Secrets and Filesystem Hygiene

Logical dumps normally hold data in recoverable plaintext form. Without encryption at the file or repository level, anyone with file read access sees everything. In production:

- Enforce encryption at rest and in transit, key references, and decryption controls.
- Restrict who can create, copy, or download backups, with auditing and expirations.
- Never attach real backups to tickets, chats, or source repositories.
- Control copies across CI workspaces, temp folders, shell history, and logs.
- Clean up drill environments per retention policies—**never accidentally delete live recovery backups**.

Checksums do not replace encryption; encryption does not replace consistency; and technical restore success does not grant permission to inspect sensitive data in lower environments.

## 18. Short Runbook: From Receiving Backup to Verified Recovery

A repeatable drill workflow:

**Phase A — Preflight**

1. Confirm recovery scope, failure model, RPO/RTO, owner, and timeline.
2. Identify **exact** backup artifact, source, snapshot point, checksum, and coverage.
3. Verify access rights, keys, credentials, disk capacity, and tool/DB versions.
4. Provision an isolated writable target **disconnected from production**.
5. Disable workers, schedulers, webhooks, email/payment integrations, and non-verification side effects.

**Phase B — Restore**

1. Verify artifact checksum/structure and confirm target is empty.
2. Execute restore using the proper tool for the format (logical or physical).
3. Check exit code; on any error, preserve logs and investigate rather than logging success.
4. Verify schemas, tables, constraints, ownership/`GRANT`s, and dependent objects.
5. Query business records authoritatively, checking invariants and running verification adapters.

**Phase C — Reconcile & Accept**

1. Reconcile writes ACKed around backup/restore time; measure loss against RPO.
2. Inspect outbox, broker, cache, search, object storage, payments, and deletion ledgers.
3. Run application smoke tests **with live side effects disabled**.
4. Record observed RTO until acceptance criteria pass, not just `pg_restore` runtime.
5. If criteria fail: keep target isolated/degraded and escalate repair with owners; **never declare full recovery**.

### 18.1. Who Approves Completion?

In the lab, learners mark PASS once all assertions pass. In organizations, **re-opening traffic after disaster recovery** typically requires system owners, DB/incident leads, and data-governance stakeholders per policy. Distinguish “DBA confirmed restore” from “business owner confirmed operational readiness.”

### 18.2. Optional Lab Cleanup — Only After Saving Evidence

Once you confirm every container, volume, and network name belongs **solely to this lab** and want to reclaim space:

```powershell
# Run ONLY after verifying these names belong exclusively to this lab.
docker rm -f restorelab-source restorelab-target

# Deletes both lab containers' data; irreversible via Docker.
docker volume rm restorelab-source-data restorelab-target-data

docker network rm restorelab-net
```

**Warning:** `docker volume rm` permanently erases data in those volumes. Never use wildcards, `docker system prune --volumes`, or apply these commands to non-lab volumes or production backups. Above all, **never tear down the lab source before saving required evidence**.

`restorelab_source.dump` on your host **is not removed by these Docker commands**. Manage it per study needs and storage policy; if deleting, double-check the exact test file path and avoid recursive deletes on unverified directories.

## 19. Drill Report Template and Grading Rubric

Fill in **actual observed values**, never fabricated numbers or statuses. Report structure:

```text
RESTORE DRILL REPORT

Identity:
  experiment_id:
  owner:
  date_started_utc:
  date_finished_utc:
  source: restorelab-source/lab_source
  target: restorelab-target/lab_target
  environment_isolated: yes/no + evidence

Backup artifact:
  type: PostgreSQL logical custom archive
  source_database_version:
  backup_tool_version:
  file_path_or_artifact_id:
  sha256:
  snapshot_or_capture_time:
  coverage: database objects and data within dump
  excluded_dependencies: roles, keys, cache, external objects, WAL...

Restore:
  target_preflight: PASS/FAIL
  archive_readable: PASS/FAIL
  checksum_match: PASS/FAIL
  restore_exit_code:
  restore_started_at:
  restore_completed_at:
  restore_duration:

Verification:
  customers: PASS/FAIL + actual
  inventory_available: PASS/FAIL + actual
  order_request_id_and_amount: PASS/FAIL + actual
  outbox_event: PASS/FAIL + actual
  foreign_keys_unique_checks: PASS/FAIL
  java_jdbc_readback: PASS/FAIL/NOT_RUN
  controlled_negative_tests: PASS/FAIL/NOT_RUN
  security_gate: PASS/FAIL/NOT_RUN
  external_dependencies: VERIFIED/EXCLUDED/NEEDS_REVIEW

Recovery objectives:
  measured_time_to_verified_restore:
  RTO_for_declared_failure_model: measured/not measured
  RPO_for_declared_failure_model: measured/not measured
  post_snapshot_write_test: PASS/FAIL/NOT_RUN

Conclusion:
  status: PASS/FAIL/PARTIAL
  failure_model_covered:
  unsupported_or_untested_claims:
  blockers:
  next_remediation:
  reviewer:
```

### 19.1. When to Mark PASS

**PASS for the core lab** requires all of:

1. Source and target are independent databases using synthetic data with zero production connections.
2. Dump file created cleanly; checksum recorded and matched after copy.
3. `pg_restore -l` reads TOC and `pg_restore` into an **empty target** exits with `0`.
4. Verification queries on target match customer, inventory, order, request ID, total, and outbox event.
5. Core constraints restored intact; negative constraint tests are rejected inside the target.
6. Learner accurately documents limits of backup snapshots, RPO/RTO, roles/extensions, and external systems.
7. Zero out-of-scope writes or deletions occurred.

If any step was skipped, mark **PARTIAL** or `NOT_RUN` noting the gap. If target pointed at a production DSN, checksums mismatched, constraints vanished, or data diverged, mark **FAIL/BLOCKER** rather than altering report results.

### 19.2. Competency Self-Assessment Scale

| Level | Demonstrated Capability |
| --- | --- |
| **Basic** | Creates, copies, and restores archive into a new database; verifies tables and specific records |
| **Proficient** | Tracks checksums/manifests, verifies constraints, and explains restore failures and snapshot/RPO limits |
| **Strong** | Verifies via JDBC/adapters, tests negative cases, enforces target isolation, and measures timings |
| **Advanced** | Conducts dedicated backup/PITR/failover drills, reconciles DB with external systems, measures failure-mode RPO/RTO, with runbooks and operational evidence |

High lab scores do not authorize operating on production. Production readiness also requires access governance, change management, monitoring, risk assessment, and organizational sign-off.

## 20. Self-Check Questions and Summary

**Q1.** Why isn't seeing a backup file on disk enough to prove recoverability?

**Hint:** Files can be corrupted, incomplete, missing WAL/keys, incompatible in format/version, or unrestorable. Test restoring and verifying target contents.

**Q2.** Why must you restore into a database **separate from the source**?

**Hint:** Reduces risk of overwriting, deleting, or disrupting the source; enables independent observation and comparison of both states.

**Q3.** How does `pg_dump -Fc` differ from a physical base backup?

**Hint:** Custom dumps store logical representations of objects and data for `pg_restore`; physical backups copy data directories for cluster recovery and WAL-based PITR. Never swap tools.

**Q4.** Does a matching SHA-256 checksum between host and target prove the backup contains all four tables?

**Hint:** No. It verifies only identical file bytes. Inspect TOC, execute restore, and verify actual schemas/data.

**Q5.** Why are `--exit-on-error` and exit-code checks necessary?

**Hint:** Restores may keep running past errors unless told to halt, leaving a half-loaded target. Non-zero exit codes must be treated as failures.

**Q6.** Should you add `--clean` whenever the target reports “relation already exists”?

**Hint:** Not reflexively. First verify the target identity and whether destroying existing objects is authorized; in labs, use a dedicated empty target.

**Q7.** The target has all four tables with one row each. Is that sufficient proof the data is right?

**Hint:** No. Check tenants, business IDs, quantities, prices, inventory, request IDs, outboxes, and related invariants/constraints.

**Q8.** The lab restores inventory=8 and order quantity=2. Why does the sum=10 check hold only under lab assumptions?

**Hint:** Production adds restocks, returns, cancellations, reservations, manual adjustments, and multiple statuses; simple sum checks do not generalize universally.

**Q9.** Why doesn't a `SELECT` succeeding as superuser prove the Java service can read restored data?

**Hint:** Applications have distinct roles, `search_path`, RLS, drivers, migrations, and mappings. Smoke-test using realistic principals/DSNs in controlled isolation.

**Q10.** Once `pg_restore` finishes, can you immediately start the outbox publisher?

**Hint:** Not safely by default. Snapshotted events may have already been published prior to the outage before mark-sent committed; require idempotency/reconciliation and block production sinks in labs.

**Q11.** An order committed after `pg_dump` took its snapshot, and then the source failed. Will restoring the old dump include that order?

**Hint:** No, because logical dumps reflect only the snapshot. Recovering post-snapshot writes requires WAL/PITR/replication and RPO-based reconciliation.

**Q12.** Is RTO equal to `pg_restore` execution time?

**Hint:** Rarely. RTO includes provisioning infrastructure, restoring, verifying data, reconciling dependencies, and safely resuming service.

**Q13.** Snapshot T1 restores cleanly, yet the payment provider already charged at T2. Can we assume the payment rolled back with the database?

**Hint:** No. External side effects persist; reconcile by payment operation ID and apply proper repair or compensation.

**Q14.** Why don't read replicas replace backups and PITR?

**Hint:** Replicas replay accidental deletes and logical bugs from the primary. Backups/PITR allow restoring historical points within supported policies.

**Q15.** Can a logical dump file replay WAL up to an arbitrary second?

**Hint:** No. PITR requires a physical base backup, continuous WAL, and recovery configuration; `pg_restore -Fc` does not replay WAL.

**Q16.** Why must encryption keys and IAM permissions be tested when evaluating recoverability?

**Hint:** Backup bytes may survive while becoming unreadable/unaccessible if the primary account or region fails. Drills must test full keys, permissions, and dependencies.

**Q17.** What risk arises when restoring from before a user deletion request?

**Hint:** Erased data can resurface and be served again; maintain a deletion ledger/replay before opening APIs.

**Q18.** Why isn't `pg_restore -l` reading the TOC sufficient?

**Hint:** TOC does not verify every data block, DDL, constraint, or business record restores accurately. Run the actual restore and verification.

**Q19.** What property does intentionally inserting a duplicate `request_id` on the target test?

**Hint:** It tests that the DB enforces the unique constraint within `(tenant_id, request_id)`; it does not prove full API/payment idempotency by itself.

**Q20.** When may a learner honestly record “restore drill PASS”?

**Hint:** When the target was isolated, artifact and restore succeeded, data/constraints verified, RPO/RTO scope was stated accurately, external dependencies were controlled, and observed results plus untested limits were documented.

**Key takeaway:** **Safe data recovery is a verification workflow, not a single restore command.** Verify backup artifacts, isolate the target, restore with the right tool, inspect schemas/constraints and business state via SQL/JDBC, clarify snapshot points and uncovered gaps, reconcile external systems, and report evidence-based RPO/RTO and limits. **Open service traffic only after every acceptance criterion for the recovery scope is satisfied.**
