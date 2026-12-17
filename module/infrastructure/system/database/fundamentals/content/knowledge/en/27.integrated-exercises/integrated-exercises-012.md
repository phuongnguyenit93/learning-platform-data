# Backing Up, Restoring, and Reconciling a Test Dataset

A development team needs to test a new release of an online learning platform before deployment. The team must maintain a representative test dataset covering learners, courses, enrollments, and payments. The dataset must be reproducibly regenerated, backed up, restored to a separate database, and reconciled to prove the restored copy matches the source at snapshot time.

This practical exercise walks you through that entire workflow. You will generate synthetic data, record its version and baseline metrics, create a PostgreSQL logical backup, inspect the backup artifact, restore into an isolated environment, and reconcile row counts, keys, relationships, statuses, monetary totals, data fingerprints, and sequences. Finally, you will rehearse recovering from accidental corruption of the test data using the backup.

This lesson belongs to the **Integrated Exercises** chapter of the **DATABASE_FUNDAMENTALS** module. The module builds foundations in database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrent access, indexing, and principles of selecting, connecting, and operating data warehouses. This lesson uses PostgreSQL for implementation examples; when using another DBMS, substitute appropriate backup/restore tools and adjust syntax to the target engine and version.

After this exercise, you will be able to:

- Create a reproducible synthetic test dataset.
- Record dataset versions and expected reconciliation metrics.
- Create a PostgreSQL logical backup in an appropriate format.
- Verify the catalog and basic integrity of a backup file.
- Restore a backup into a fresh database isolated from the source.
- Reconcile row counts, foreign keys, statuses, and monetary totals.
- Compare fingerprints ordered by business key to detect missing or altered rows.
- Verify sequences/identities post-restore.
- Distinguish data errors from discrepancies caused by two snapshots taken at different times.
- Produce a runbook, retain evidence, and make PASS/FAIL calls against clear criteria.

## 1. Scenario and Scope

A course platform has a test database named `learning_test`. The QA team needs a copy for regression testing. The source database holds tables for students, courses, enrollments, and payments. All data used in this lesson is synthetic and contains zero real personal or payment information.

Workflow to complete:

1. Prepare the test database and schema.
2. Load versioned fixtures.
3. Run source data checks.
4. Record the manifest and baseline metrics.
5. Create a logical backup.
6. Verify the backup file.
7. Create an empty target database.
8. Restore into the target database.
9. Execute identical reconciliation queries on source and target.
10. Verify sequences, privileges, and business queries.
11. Log results and archive evidence.
12. Rehearse recovery after intentionally corrupting target data.

**Never restore over the source database in this exercise.** The target database must have a distinct name and be verified as a test environment. Always verify host, database name, and credentials before executing commands capable of wiping or replacing data.

## 2. Prerequisites

You need:

- Compatible PostgreSQL server and client tools.
- Privileges to create a test database and perform backups.
- Privileges to create a target database for restore.
- Adequate storage for both the dump file and the restored database.
- A dedicated backup directory outside PostgreSQL's active data directory.
- Secure authentication via a secret manager, service account, or permission-restricted password file.
- A location to store manifests, logs, and reconciliation outputs.

### Verifying Versions

On the client:

```bash
pg_dump --version
pg_restore --version
psql --version
```

On the server:

```sql
SELECT version();
SHOW server_version;
```

A `pg_dump` client cannot dump a server running a newer major version than the client. Use a client matching or newer than the server and check version compatibility in your PostgreSQL documentation.

### Confirming the Target Environment

Example shell environment variables:

```bash
export PGHOST=db-test.example.internal
export PGPORT=5432
export PGUSER=qa_backup
export PGSSLMODE=verify-full
export PGPASSFILE=/secure/path/pgpass
```

This is an illustrative configuration. Never write real passwords into commands, committed scripts, or logs. On Windows, you can use PowerShell environment variables and a `pgpass` file at the path supported by PostgreSQL clients; ensure file ACLs allow read access only to authorized accounts.

Before any operation, verify the connected server and database:

```sql
SELECT
    current_database() AS database_name,
    current_user AS database_user,
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port;
```

If host or database does not match the test environment, stop and fix configuration.

## 3. Designing the Test Dataset

The dataset consists of four tables:

- `students`: learners.
- `courses`: courses.
- `enrollments`: course registrations.
- `payments`: payment transactions.

Use `external_key` as a stable business key in fixtures. Database-generated identity IDs can differ if a dataset is rebuilt elsewhere; `external_key` allows matching records independently of physical IDs.

### Data Dictionary

| Table | Key Columns | Meaning |
| --- | --- | --- |
| `students` | `external_key` | Stable fixture identifier. |
| `students` | `email` | Synthetic email, `.test` domain. |
| `courses` | `external_key` | Stable course identifier. |
| `courses` | `price`/`currency` | Price and currency. |
| `enrollments` | `external_key` | Enrollment code. |
| `enrollments` | `student_id`/`course_id` | Links to student and course. |
| `enrollments` | `status` | `pending`, `active`, `completed`, or `cancelled`. |
| `payments` | `external_key` | Fixture transaction code. |
| `payments` | `idempotency_key` | Deduplication key. |
| `payments` | `enrollment_id` | Link to enrollment. |
| `payments` | `amount`/`status` | Transaction amount and status. |

### Expected Metrics for Fixture v1

| Object | Row Count |
| --- | ---: |
| Students | 5 |
| Courses | 3 |
| Enrollments | 5 |
| Payments | 5 |

Expected enrollment statuses:

| Status | Row Count |
| --- | ---: |
| `active` | 2 |
| `completed` | 1 |
| `pending` | 1 |
| `cancelled` | 1 |

Expected payment statuses:

| Status | Row Count |
| --- | ---: |
| `succeeded` | 3 |
| `initiated` | 1 |
| `refunded` | 1 |

Totals by status and currency:

| Status | Currency | Total |
| --- | --- | ---: |
| `succeeded` | VND | 1,450,000 |
| `initiated` | VND | 300,000 |
| `refunded` | VND | 300,000 |

These figures form the reconciliation baseline. Whenever fixtures change, increment `dataset_version` and update expected values.

## 4. Creating the Test Database and Schema

Create an empty database using an authorized test-environment account:

```bash
createdb --template=template0 learning_test
```

Connect to `learning_test` and create the schema:

```sql
CREATE SCHEMA lab;
```

Isolating the `lab` schema clarifies fixture scope. If a database hosts multiple test suites, create separate schemas per suite or run ID to prevent test data collisions.

## 5. Creating Tables for the Fixture

### 5.1. Dataset Manifest

The manifest records fixture version and load timestamp:

```sql
CREATE TABLE lab.dataset_manifest (
    dataset_key VARCHAR(100) PRIMARY KEY,
    dataset_version VARCHAR(40) NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    description TEXT NOT NULL
);
```

Do not treat the manifest as a substitute for actual data verification. It only states which version was declared; row counts and relationships still require independent reconciliation.

### 5.2. Students

```sql
CREATE TABLE lab.students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_key VARCHAR(40) NOT NULL UNIQUE,
    email VARCHAR(320) NOT NULL UNIQUE,
    full_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT lab_students_status_ck
        CHECK (status IN ('active', 'suspended'))
);
```

### 5.3. Courses

```sql
CREATE TABLE lab.courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_key VARCHAR(40) NOT NULL UNIQUE,
    course_code VARCHAR(40) NOT NULL UNIQUE,
    title VARCHAR(250) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    capacity INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT lab_courses_price_ck CHECK (price >= 0),
    CONSTRAINT lab_courses_capacity_ck CHECK (capacity >= 0),
    CONSTRAINT lab_courses_status_ck
        CHECK (status IN ('draft', 'published', 'archived'))
);
```

### 5.4. Enrollments

```sql
CREATE TABLE lab.enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_key VARCHAR(40) NOT NULL UNIQUE,
    student_id BIGINT NOT NULL REFERENCES lab.students(student_id),
    course_id BIGINT NOT NULL REFERENCES lab.courses(course_id),
    status VARCHAR(20) NOT NULL,
    amount_due NUMERIC(14, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT lab_enrollments_amount_ck CHECK (amount_due >= 0),
    CONSTRAINT lab_enrollments_status_ck
        CHECK (status IN ('pending', 'active', 'completed', 'cancelled')),
    CONSTRAINT lab_enrollments_student_course_uq
        UNIQUE (student_id, course_id)
);
```

### 5.5. Payments

```sql
CREATE TABLE lab.payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_key VARCHAR(40) NOT NULL UNIQUE,
    enrollment_id BIGINT NOT NULL REFERENCES lab.enrollments(enrollment_id),
    idempotency_key UUID NOT NULL UNIQUE,
    provider_reference VARCHAR(100) UNIQUE,
    amount NUMERIC(14, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT lab_payments_amount_ck CHECK (amount >= 0),
    CONSTRAINT lab_payments_status_ck
        CHECK (status IN ('initiated', 'succeeded', 'refunded'))
);
```

Tables carry `PK`, `FK`, `UNIQUE`, and `CHECK` constraints so the dataset can validate structural integrity as well as content.

## 6. Loading Reproducible Fixtures

Fixtures use the `example.test` domain and entirely synthetic records. Never place real student data, emails, phone numbers, tokens, or live transactions in test databases.

### 6.1. Recording the Manifest

```sql
INSERT INTO lab.dataset_manifest (
    dataset_key, dataset_version, description
)
VALUES (
    'learning-platform-core',
    'v1',
    'Synthetic QA fixture for backup and restore exercise'
)
ON CONFLICT (dataset_key)
DO UPDATE SET
    dataset_version = EXCLUDED.dataset_version,
    generated_at = CURRENT_TIMESTAMP,
    description = EXCLUDED.description;
```

### 6.2. Loading Students

```sql
INSERT INTO lab.students (external_key, email, full_name, status)
VALUES
    ('STU-001', 'an@example.test', 'Nguyen An', 'active'),
    ('STU-002', 'binh@example.test', 'Tran Binh', 'active'),
    ('STU-003', 'chi@example.test', 'Le Chi', 'active'),
    ('STU-004', 'dung@example.test', 'Pham Dung', 'active'),
    ('STU-005', 'ha@example.test', 'Vu Ha', 'suspended')
ON CONFLICT (external_key)
DO UPDATE SET
    email = EXCLUDED.email,
    full_name = EXCLUDED.full_name,
    status = EXCLUDED.status;
```

### 6.3. Loading Courses

```sql
INSERT INTO lab.courses (
    external_key, course_code, title, price, currency, capacity, status
)
VALUES
    ('CRS-DB-01', 'DB-FOUND-01', 'Database Fundamentals',
     500000, 'VND', 30, 'published'),
    ('CRS-SQL-01', 'SQL-START-01', 'SQL for Beginners',
     300000, 'VND', 20, 'published'),
    ('CRS-NOSQL-01', 'NOSQL-INTRO-01', 'NoSQL Introduction',
     450000, 'VND', 10, 'draft')
ON CONFLICT (external_key)
DO UPDATE SET
    course_code = EXCLUDED.course_code,
    title = EXCLUDED.title,
    price = EXCLUDED.price,
    currency = EXCLUDED.currency,
    capacity = EXCLUDED.capacity,
    status = EXCLUDED.status;
```

### 6.4. Loading Enrollments by Business Key

Look up IDs via `external_key` rather than assuming identities start at fixed numbers:

```sql
INSERT INTO lab.enrollments (
    external_key, student_id, course_id, status,
    amount_due, currency, enrolled_at
)
SELECT
    x.external_key,
    s.student_id,
    c.course_id,
    x.status,
    x.amount_due,
    'VND',
    TIMESTAMPTZ '2026-12-01 09:00:00+07'
        + x.row_no * INTERVAL '1 hour'
FROM (
    VALUES
        ('ENR-001', 'STU-001', 'CRS-DB-01', 'active', 500000::numeric, 1),
        ('ENR-002', 'STU-002', 'CRS-DB-01', 'completed', 500000::numeric, 2),
        ('ENR-003', 'STU-003', 'CRS-SQL-01', 'pending', 300000::numeric, 3),
        ('ENR-004', 'STU-001', 'CRS-SQL-01', 'cancelled', 300000::numeric, 4),
        ('ENR-005', 'STU-004', 'CRS-NOSQL-01', 'active', 450000::numeric, 5)
) AS x(external_key, student_key, course_key, status, amount_due, row_no)
JOIN lab.students AS s
  ON s.external_key = x.student_key
JOIN lab.courses AS c
  ON c.external_key = x.course_key
ON CONFLICT (external_key)
DO UPDATE SET
    student_id = EXCLUDED.student_id,
    course_id = EXCLUDED.course_id,
    status = EXCLUDED.status,
    amount_due = EXCLUDED.amount_due,
    currency = EXCLUDED.currency,
    enrolled_at = EXCLUDED.enrolled_at;
```

### 6.5. Loading Payments

```sql
INSERT INTO lab.payments (
    external_key, enrollment_id, idempotency_key,
    provider_reference, amount, currency, status
)
SELECT
    x.external_key,
    e.enrollment_id,
    x.idempotency_key::uuid,
    x.provider_reference,
    x.amount,
    'VND',
    x.status
FROM (
    VALUES
        ('PAY-001', 'ENR-001',
         '00000000-0000-4000-8000-000000000001',
         'QA-PROVIDER-001', 500000::numeric, 'succeeded'),
        ('PAY-002', 'ENR-002',
         '00000000-0000-4000-8000-000000000002',
         'QA-PROVIDER-002', 500000::numeric, 'succeeded'),
        ('PAY-003', 'ENR-003',
         '00000000-0000-4000-8000-000000000003',
         'QA-PROVIDER-003', 300000::numeric, 'initiated'),
        ('PAY-004', 'ENR-004',
         '00000000-0000-4000-8000-000000000004',
         'QA-PROVIDER-004', 300000::numeric, 'refunded'),
        ('PAY-005', 'ENR-005',
         '00000000-0000-4000-8000-000000000005',
         'QA-PROVIDER-005', 450000::numeric, 'succeeded')
) AS x(external_key, enrollment_key, idempotency_key,
       provider_reference, amount, status)
JOIN lab.enrollments AS e
  ON e.external_key = x.enrollment_key
ON CONFLICT (external_key)
DO UPDATE SET
    enrollment_id = EXCLUDED.enrollment_id,
    idempotency_key = EXCLUDED.idempotency_key,
    provider_reference = EXCLUDED.provider_reference,
    amount = EXCLUDED.amount,
    currency = EXCLUDED.currency,
    status = EXCLUDED.status;
```

Upsert statements make fixtures idempotent so rows reset cleanly to baseline. In real test suites, separate fixture resets from incremental test data loads; never trigger a reset while a test expects mutated state to persist.

## 7. Verifying the Source Before Backup

Run baseline queries and record results. If concurrent writes are active, verification metrics must capture the exact same snapshot as the backup. With the immutable fixture here, pause writes while capturing baseline and creating the dump.

### 7.1. Fixture Version

```sql
SELECT dataset_key, dataset_version, generated_at, description
FROM lab.dataset_manifest;
```

Expected output: one row, `dataset_key` is `learning-platform-core`, `dataset_version` is `v1`.

### 7.2. Row Counts

```sql
SELECT 'students' AS table_name, COUNT(*) AS row_count
FROM lab.students
UNION ALL
SELECT 'courses', COUNT(*) FROM lab.courses
UNION ALL
SELECT 'enrollments', COUNT(*) FROM lab.enrollments
UNION ALL
SELECT 'payments', COUNT(*) FROM lab.payments
ORDER BY table_name;
```

Expected counts: 5, 3, 5, and 5 across the tables respectively.

### 7.3. Enrollment Statuses

```sql
SELECT status, COUNT(*) AS row_count
FROM lab.enrollments
GROUP BY status
ORDER BY status;
```

Expected output: `active` 2, `cancelled` 1, `completed` 1, `pending` 1.

### 7.4. Payment Statuses and Totals

```sql
SELECT status, currency, COUNT(*) AS payment_count,
       SUM(amount) AS amount_total
FROM lab.payments
GROUP BY status, currency
ORDER BY status, currency;
```

Expected output:

- `succeeded`: 3 transactions, total `1,450,000` VND.
- `initiated`: 1 transaction, total `300,000` VND.
- `refunded`: 1 transaction, total `300,000` VND.

Never sum differing currencies into a single combined total without defined exchange rate rules.

## 8. Reconciling Relationships and Business Data at the Source

### 8.1. Finding Enrollments Without a Student or Course

Foreign keys should prevent orphan rows, yet independent verification queries remain good practice:

```sql
SELECT e.external_key
FROM lab.enrollments AS e
LEFT JOIN lab.students AS s
  ON s.student_id = e.student_id
LEFT JOIN lab.courses AS c
  ON c.course_id = e.course_id
WHERE s.student_id IS NULL
   OR c.course_id IS NULL;
```

Expected output: 0 rows.

### 8.2. Finding Payments Without an Enrollment

```sql
SELECT p.external_key
FROM lab.payments AS p
LEFT JOIN lab.enrollments AS e
  ON e.enrollment_id = p.enrollment_id
WHERE e.enrollment_id IS NULL;
```

Expected output: 0 rows.

### 8.3. Checking for Duplicate Business Keys

```sql
SELECT external_key, COUNT(*)
FROM lab.students
GROUP BY external_key
HAVING COUNT(*) > 1;

SELECT external_key, COUNT(*)
FROM lab.enrollments
GROUP BY external_key
HAVING COUNT(*) > 1;
```

Expected output: both queries return zero rows. `UNIQUE` constraints must also exist and be enforced.

### 8.4. Reconciling Course Capacity

In the fixture, `pending` and `active` enrollments hold seats:

```sql
SELECT
    c.external_key,
    c.capacity,
    COUNT(e.enrollment_id)
        FILTER (WHERE e.status IN ('pending', 'active')) AS seats_held
FROM lab.courses AS c
LEFT JOIN lab.enrollments AS e
  ON e.course_id = c.course_id
GROUP BY c.external_key, c.capacity
HAVING COUNT(e.enrollment_id)
        FILTER (WHERE e.status IN ('pending', 'active')) > c.capacity;
```

Expected output: 0 rows.

## 9. Creating a Reconciliation Manifest

A manifest captures baseline metrics at backup time for post-restore comparison. In this lab, save baseline query outputs into a versioned text file or tracking table. Never log merely "backup succeeded."

A minimal manifest includes:

| Field | Example Value |
| --- | --- |
| Dataset key | `learning-platform-core` |
| Dataset version | `v1` |
| Source database | `learning_test` |
| Source schema | `lab` |
| Backup timestamp | Start/capture time of dump |
| PostgreSQL version | Output of `SELECT version()` |
| Students count | 5 |
| Courses count | 3 |
| Enrollments count | 5 |
| Payments count | 5 |
| Succeeded payment total | 1,450,000 VND |
| Initiated payment total | 300,000 VND |
| Refunded payment total | 300,000 VND |
| Orphan enrollment/payment | 0 |
| Duplicate business key | 0 |

### Why Does a Consistent Snapshot Matter?

If the application continues writing during the backup and baseline queries, outputs may reflect different points in time. Even a flawless restore from the dump would then fail to match a manifest captured afterward.

For small fixtures, pause writes while capturing baseline and dumping. On live databases, leverage the DBMS's consistent snapshot mechanism. PostgreSQL supports exported snapshots and `pg_dump`'s `--snapshot` option; the exporting transaction must remain open while the dump uses that snapshot. Never compare two results from different points in time and conclude the backup is corrupt.

## 10. Creating a PostgreSQL Logical Backup

For small and medium test databases, a custom-format logical backup works conveniently here.

```bash
pg_dump \
  --host=db-test.example.internal \
  --port=5432 \
  --username=qa_backup \
  --format=custom \
  --no-owner \
  --no-acl \
  --file=learning_test_v1.dump \
  learning_test
```

Custom format includes an archive catalog allowing `pg_restore` to list objects and perform selective restores. `--no-owner` and `--no-acl` let the restored test database use owners and permissions provisioned in the target environment. When preserving original owners and ACLs is required, use a workflow with synchronized role management.

### Never Just Copy Files from the Data Directory

Never arbitrarily copy live PostgreSQL data directory files and treat them as a valid physical backup. Logical dumps use `pg_dump`; physical backups require verified tools and procedures such as `pg_basebackup` paired with WAL archiving and proper recovery instructions.

## 11. Verifying the Backup Artifact

### 11.1. Confirm Command Success

Check `pg_dump`'s exit code and logs. If the command failed or aborted, exclude the file from valid backups.

### 11.2. Check File Existence and Size

On Linux:

```bash
ls -lh learning_test_v1.dump
sha256sum learning_test_v1.dump
```

On Windows PowerShell:

```powershell
Get-Item .\learning_test_v1.dump |
    Select-Object Name, Length, LastWriteTime

Get-FileHash .\learning_test_v1.dump -Algorithm SHA256
```

Store the SHA-256 checksum alongside the manifest in an access-controlled location. Hashes detect file tampering or corruption after creation; they do not prove the database inside can restore cleanly.

### 11.3. Inspect the Archive Catalog

```bash
pg_restore --list learning_test_v1.dump
```

The listing should show schema `lab`, tables, constraints, indexes, and table data. If the catalog is unreadable, the file may be corrupt or not a valid custom archive.

### 11.4. Limitations of Artifact Checks

A large file, stable checksum, and readable catalog still do not prove a restore will succeed. Test-restoring is mandatory to verify usability.

## 12. Creating an Isolated Target Database

Create a fresh target database:

```bash
createdb \
  --host=db-restore.example.internal \
  --port=5432 \
  --username=restore_admin \
  --template=template0 \
  learning_restore
```

Before restoring, check:

```sql
SELECT
    current_database(),
    current_user,
    inet_server_addr(),
    inet_server_port();
```

Confirm the database is `learning_restore` on the test server. Never target a production endpoint or the source database.

If roles or extensions are needed, provision them via managed migration/infrastructure scripts. Never blindly restore all global production roles into a test environment, as doing so can introduce unintended accounts and privileges.

## 13. Restoring into the Target Database

```bash
pg_restore \
  --host=db-restore.example.internal \
  --port=5432 \
  --username=restore_admin \
  --dbname=learning_restore \
  --no-owner \
  --no-acl \
  --exit-on-error \
  --verbose \
  learning_test_v1.dump
```

Explanation:

- `host`/`port`/`username` specify the target server and account.
- `dbname` specifies the receiving database.
- `no-owner` skips assigning source object owners.
- `no-acl` skips applying source ACLs.
- `exit-on-error` halts the restore on any error.
- `verbose` logs restored objects.

Post-restore, run `ANALYZE` to refresh optimizer statistics if query testing will run:

```sql
ANALYZE;
```

If restore fails, save logs and resolve the root cause before retrying. For a dedicated lab target database, you can drop and recreate the test target after verifying the host; never issue `DROP` commands on unverified environments.

## 14. Reconciling After Restore

Run the exact same baseline queries on `learning_restore`. First connect to the target database and verify `current_database()`.

### 14.1. Checking the Manifest

```sql
SELECT dataset_key, dataset_version, generated_at, description
FROM lab.dataset_manifest;
```

Output must show matching `dataset_key` and `dataset_version` from the source manifest.

### 14.2. Comparing Row Counts

```sql
SELECT 'students' AS table_name, COUNT(*) AS row_count
FROM lab.students
UNION ALL
SELECT 'courses', COUNT(*) FROM lab.courses
UNION ALL
SELECT 'enrollments', COUNT(*) FROM lab.enrollments
UNION ALL
SELECT 'payments', COUNT(*) FROM lab.payments
ORDER BY table_name;
```

Output must match baseline: `students` 5, `courses` 3, `enrollments` 5, `payments` 5.

### 14.3. Comparing Status Distributions

```sql
SELECT status, COUNT(*) AS row_count
FROM lab.enrollments
GROUP BY status
ORDER BY status;

SELECT status, currency, COUNT(*) AS payment_count,
       SUM(amount) AS amount_total
FROM lab.payments
GROUP BY status, currency
ORDER BY status, currency;
```

Must match expected values recorded in the manifest.

### 14.4. Checking for Orphan Rows

Rerun both `LEFT JOIN` queries from the source verification section. Output must be 0 rows. If orphan rows appear, inspect constraints, selective restore filters, restore ordering, and any post-restore writes.

### 14.5. Checking Course Capacity

Rerun the capacity reconciliation query. No course may have `pending`/`active` enrollments exceeding `capacity`.

### 14.6. Checking `UNIQUE` and Constraints

Verify constraints still exist:

```sql
SELECT
    conrelid::regclass AS table_name,
    conname,
    contype,
    convalidated
FROM pg_constraint
WHERE connamespace = 'lab'::regnamespace
ORDER BY table_name, conname;
```

Check indexes:

```sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'lab'
ORDER BY tablename, indexname;
```

Do not inspect only existing data; verify constraints and indexes remain active to protect future writes.

## 15. Fingerprinting by Business Key

Row counts and totals can still match even when rows are swapped or subtly corrupted. Fingerprints compare actual row contents in a deterministic order.

Example `students` fingerprint:

```sql
SELECT md5(
    COALESCE(
        string_agg(
            external_key || '|' || email || '|' ||
            full_name || '|' || status,
            E'\n' ORDER BY external_key
        ),
        ''
    )
) AS students_fingerprint
FROM lab.students;
```

`courses` fingerprint:

```sql
SELECT md5(
    COALESCE(
        string_agg(
            external_key || '|' || course_code || '|' ||
            title || '|' || price::text || '|' ||
            currency || '|' || capacity::text || '|' || status,
            E'\n' ORDER BY external_key
        ),
        ''
    )
) AS courses_fingerprint
FROM lab.courses;
```

`enrollments` fingerprint should use business keys of related entities rather than internal identity IDs:

```sql
SELECT md5(
    COALESCE(
        string_agg(
            e.external_key || '|' ||
            s.external_key || '|' ||
            c.external_key || '|' ||
            e.status || '|' ||
            e.amount_due::text || '|' || e.currency,
            E'\n' ORDER BY e.external_key
        ),
        ''
    )
) AS enrollments_fingerprint
FROM lab.enrollments AS e
JOIN lab.students AS s ON s.student_id = e.student_id
JOIN lab.courses AS c ON c.course_id = e.course_id;
```

`payments` fingerprint:

```sql
SELECT md5(
    COALESCE(
        string_agg(
            p.external_key || '|' ||
            e.external_key || '|' ||
            p.idempotency_key::text || '|' ||
            COALESCE(p.provider_reference, '') || '|' ||
            p.amount::text || '|' || p.currency || '|' || p.status,
            E'\n' ORDER BY p.external_key
        ),
        ''
    )
) AS payments_fingerprint
FROM lab.payments AS p
JOIN lab.enrollments AS e
  ON e.enrollment_id = p.enrollment_id;
```

Run the same statements on source and target. Fingerprints must match.

`MD5` here serves strictly as a data comparison checksum inside this lab, not a security signature or tamper-proof digest. When tamper resistance is needed, use SHA-256/HMAC or digital signatures when storing manifests.

## 16. Verifying Sequences and Identity Columns

Post-restore, identity columns must continue generating new values without colliding with existing keys.

List sequences in the schema:

```sql
SELECT schemaname, sequencename, last_value
FROM pg_sequences
WHERE schemaname = 'lab'
ORDER BY sequencename;
```

Check sequences bound to identity columns:

```sql
SELECT pg_get_serial_sequence('lab.students', 'student_id');
SELECT pg_get_serial_sequence('lab.courses', 'course_id');
SELECT pg_get_serial_sequence('lab.enrollments', 'enrollment_id');
SELECT pg_get_serial_sequence('lab.payments', 'payment_id');
```

In the restored test database, insert a temporary test row inside a rolled-back transaction to confirm newly generated IDs exceed existing IDs:

```sql
BEGIN;

INSERT INTO lab.students (external_key, email, full_name, status)
VALUES (
    'RESTORE-SMOKE-001',
    'restore-smoke@example.test',
    'Restore Smoke Test',
    'active'
)
RETURNING student_id;

ROLLBACK;
```

Sequences may still advance after `ROLLBACK` because sequence allocations are not rolled back with table data. That is normal. Never run this smoke insert on the source database if you do not want to advance source sequences.

## 17. Checking Privileges, Extensions, and Dependent Objects

Logical dumps may not carry over all infrastructure settings or global objects as expected. Post-restore, check:

- Schema and table owners.
- `USAGE` privileges on schemas.
- `SELECT`/`INSERT`/`UPDATE` grants needed by application roles.
- Sequence privileges if required by your implementation.
- Extensions installed in the target database.
- Required views, functions, triggers, and procedures.
- Default privileges.
- Collation and encoding.
- Search path and session settings.
- TLS connections and network access controls.

Test runtime roles should be provisioned according to target environment configuration. Never copy production passwords or privileges into test just to make the restore "identical."

## 18. Testing Business Queries After Restore

Run representative application queries:

### Course List

```sql
SELECT external_key, course_code, title, price, currency
FROM lab.courses
WHERE status = 'published'
ORDER BY course_code;
```

### Enrollment History

```sql
SELECT
    s.external_key AS student_key,
    c.external_key AS course_key,
    e.external_key AS enrollment_key,
    e.status,
    e.amount_due,
    e.currency
FROM lab.enrollments AS e
JOIN lab.students AS s ON s.student_id = e.student_id
JOIN lab.courses AS c ON c.course_id = e.course_id
ORDER BY e.external_key;
```

### Payment Totals by Course and Status

```sql
SELECT
    c.external_key AS course_key,
    p.status,
    p.currency,
    SUM(p.amount) AS total_amount
FROM lab.payments AS p
JOIN lab.enrollments AS e ON e.enrollment_id = p.enrollment_id
JOIN lab.courses AS c ON c.course_id = e.course_id
GROUP BY c.external_key, p.status, p.currency
ORDER BY c.external_key, p.status;
```

Results must match the source without data type, function, or privilege errors.

## 19. Rehearsing Recovery After Test Data Corruption

After verifying the initial restore succeeded, intentionally alter the target database to rehearse recovery:

```sql
UPDATE lab.courses
SET title = 'CORRUPTED TEST TITLE'
WHERE external_key = 'CRS-DB-01';

DELETE FROM lab.payments
WHERE external_key = 'PAY-005';
```

Rerun fingerprints and row counts. Results must differ from baseline, proving reconciliation queries catch discrepancies.

Recover the target database by creating a fresh restore database and rerunning `pg_restore` from the original backup file. In this exercise, the simplest method is dropping the test target database after verifying the host, recreating it, and restoring again. Never drop the source database.

After the second restore, rerun full reconciliation. Results must match the baseline again.

## 20. PITR and WAL: Extension

Logical dumps suffice for basic exercises. When recovery to a specific timestamp after a backup is required, PostgreSQL supports physical base backups combined with WAL archiving for point-in-time recovery (PITR).

Overview:

1. Take a physical base backup with an appropriate tool.
2. Enable and verify WAL archiving.
3. Ship WAL segments continuously to durable, independent storage.
4. When recovery is needed, restore the base backup onto a new instance.
5. Replay WAL up to the target timestamp.
6. Verify the database stopped at the exact target point.
7. Reconcile data before pointing applications to it.

PITR excels at recovering state just before an accidental deletion occurring after a base backup. It does not replace logical dumps for every selective-recovery need. Configuration and recovery syntax depend on PostgreSQL version; rehearse separately in an isolated environment.

## 21. Protecting Backups and Test Data

Backups can hold the entire contents of a database. Even though this lesson's dataset is synthetic, procedures must still protect artifacts:

- Encrypt in transit and at rest.
- Restrict read, write, and delete access on backup files.
- Store backups outside the source database's failure domain.
- Enforce retention policies and secure deletion workflows.
- Store checksums/manifests in access-controlled locations.
- Never commit dump files into repositories.
- Never share backup files via chat channels or public links.
- Never use production personal data in QA without approval, masking, and access controls.
- Separate backup credentials from application credentials.
- Test restore permissions, not just backup creation permissions.

When QA needs production-like data, prefer synthetic data. If real data is strictly required, anonymize or pseudonymize per policy, inspect indirectly identifying fields, and enforce retention.

## 22. Common Errors and Remediation

| Error | Symptom | Remediation |
| --- | --- | --- |
| Wrong database backed up | Manifest or `current_database` mismatch. | Stop, verify host and database before rerunning. |
| `pg_dump` client too old | Unsupported server version error. | Use a client compatible with the server. |
| Incomplete or corrupt dump file | `pg_restore --list` fails. | Regenerate backup and verify exit code. |
| Restored to wrong target database | Unexpected `current_database`. | Stop immediately; do not continue reconciling or writing. |
| Missing role/extension | Restore reports object or permission error. | Provision dependencies in target environment per process. |
| Row counts match, fingerprints differ | Rows replaced or contents corrupted. | Compare by `external_key` and business columns. |
| Fingerprints differ due to snapshot | Source changed during manifest capture. | Use immutable fixtures or consistent snapshots. |
| Sequence issues duplicate IDs | Smoke test insert hits duplicate key. | Inspect sequence state and resync in target database. |
| FK errors post-restore | Missing data or bad selective restore order. | Check dump, constraints, and referenced rows. |
| Monetary totals differ | Missing payments, mixed currencies, or bad data. | Reconcile separately per status and currency. |
| Backup file exposed | Unauthorized user gained read access. | Revoke access, rotate related secrets, and assess incident. |
| Restore succeeds, app fails | Missing privileges, extensions, config, or objects. | Run smoke tests under the actual runtime role. |

## 23. Practical Runbook

Use this checklist for every backup/restore cycle:

### Pre-Backup

- [ ] Confirm exact source host and database.
- [ ] Confirm dataset version.
- [ ] Pause writes or establish a consistent snapshot.
- [ ] Run row count and business total checks.
- [ ] Check for orphans and duplicates.
- [ ] Record manifest and backup timestamp.
- [ ] Check available backup storage space.

### During Backup

- [ ] Run `pg_dump` with an appropriate account.
- [ ] Record logs and exit code.
- [ ] Verify file existence and size.
- [ ] Compute SHA-256 hash.
- [ ] Run `pg_restore --list`.
- [ ] Store file in an access-restricted location.

### During Restore

- [ ] Confirm target host and target database.
- [ ] Create empty database.
- [ ] Provision required roles/extensions.
- [ ] Run `pg_restore` with logging and `--exit-on-error`.
- [ ] Run `ANALYZE` if needed.
- [ ] Never overwrite source.

### Post-Restore

- [ ] Verify manifest and version.
- [ ] Compare row counts.
- [ ] Compare statuses and totals by currency.
- [ ] Verify `FK`, `UNIQUE`, and `CHECK` constraints.
- [ ] Compare fingerprints.
- [ ] Verify sequences/identities.
- [ ] Verify privileges and dependent objects.
- [ ] Run business smoke tests.
- [ ] Record `PASS`/`FAIL` and archive evidence.

## 24. Acceptance Criteria

A backup/restore run is marked `PASS` only when all mandatory conditions succeed:

| Criterion | PASS Condition |
| --- | --- |
| Source identity | Correct host, database, and dataset version. |
| Backup command | Zero exit code. |
| Backup artifact | File exists, checksum recorded, catalog readable. |
| Restore target | Fresh database, isolated from source. |
| Restore command | Completed with zero unhandled errors. |
| Row counts | All tables match manifest. |
| Business totals | Statuses and currency totals match. |
| Referential integrity | Zero orphan rows. |
| Uniqueness | Zero duplicate business keys. |
| Fingerprints | Match between source snapshot and restore. |
| Identity/sequence | Can allocate new IDs without collision. |
| Runtime smoke test | Business queries run cleanly as application role. |
| Evidence | Logs, manifest, checksum, and reviewer sign-off saved. |

If any criterion fails, record `FAIL`, preserve logs, and do not use the target database as a baseline fixture for regression testing until resolved.

## 25. Self-Check Exercises

### Exercise 1 — Reproducible Fixtures

Why include `external_key` alongside identity IDs in test datasets?

**Hint:** Identity IDs can change when rebuilding fixtures; stable `external_key`s support deterministic upserts and record comparison.

### Exercise 2 — Synthetic Data

Why use the `example.test` domain instead of real user emails?

**Hint:** Avoids sending accidental emails and lowers personal data exposure risk in QA environments.

### Exercise 3 — Snapshots

The source continues accepting writes after baseline queries run but before `pg_dump` finishes. What can happen?

**Hint:** The manifest and dump may reflect two different points in time; use immutable fixtures or consistent snapshots.

### Exercise 4 — Logical Backups

Why does a valid dump checksum not guarantee the database can be restored?

**Hint:** Checksums only prove the file hasn't changed since hashing; you must restore and validate objects and data.

### Exercise 5 — Restore Targets

Why restore into a new database instead of overwriting the source?

**Hint:** Protects source data, allows side-by-side comparison, and isolates recovery errors.

### Exercise 6 — Row Counts

Can two databases have identical row counts yet differing contents?

**Hint:** Yes. Rows could be swapped or altered; compare business keys, values, and fingerprints.

### Exercise 7 — Monetary Totals

Why group payment totals by currency?

**Hint:** Different currencies cannot be summed directly without explicit exchange rate rules.

### Exercise 8 — Foreign Keys

Why run orphan-detection queries even when foreign keys exist?

**Hint:** Independent checks catch uncreated/unenforced constraints, external bypassed loads, or selective restore mistakes.

### Exercise 9 — Sequences

Why check identity sequences post-restore?

**Hint:** Misaligned sequences can generate existing IDs and cause subsequent inserts to fail.

### Exercise 10 — Roles and Extensions

A restore completes, yet the application cannot connect. Which dependencies should be checked?

**Hint:** Roles, grants, schema `USAGE`, extensions, default privileges, TLS, and connection configuration.

### Exercise 11 — Replicas

Why can't a replica replace a backup for recovering from an accidental `DELETE`?

**Hint:** The `DELETE` replicates to the replica; backups/PITR preserve a recovery point prior to the mistake.

### Exercise 12 — PASS/FAIL

If row counts match but fingerprints differ, can the run be marked `PASS`?

**Hint:** No. Content discrepancies exist and require investigation by `external_key` and business columns.

### Exercise 13 — Production Data

If QA needs production-like data, can you restore an entire production dump into a shared environment?

**Hint:** You shouldn't. It requires formal approval, masking/anonymization, access restrictions, encryption, and retention controls; prefer synthetic data.

### Exercise 14 — Recovery Rehearsal

After modifying one row and deleting one payment in the target database, what is the simplest way to restore the initial fixture state in this lesson?

**Hint:** Recreate the isolated target database, restore from the original dump, and rerun full reconciliation.

---

**Practical conclusion:** A backup has value only when the dump restores cleanly and restored data passes reconciliation. Use versioned synthetic fixtures with stable business keys; capture manifests from the exact snapshot as the backup; restore into an isolated database; verify row counts, statuses, monetary totals, relationships, fingerprints, and sequences; and run smoke tests under the application role. Only a verified `PASS` restore justifies using that dataset for downstream testing.
