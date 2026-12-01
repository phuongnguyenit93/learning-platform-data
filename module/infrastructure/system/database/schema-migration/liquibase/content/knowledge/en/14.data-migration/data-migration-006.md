# Designing Reference Data with Stable Keys

In the **Data Migration** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, a key challenge is managing shared catalogs such as payment statuses, order types, country codes, currency units, and cancellation reasons. These records usually have few rows yet are referenced by many tables, services, reports, and events. If identifiers vary by environment or seed run, the exact same changelog can produce incompatible data across development, staging, and production.

Liquibase manages schema and data changes through **changelogs**, **changesets**, **preconditions**, **checksums**, and **DATABASECHANGELOG**. Designing stable keys for reference data ensures migrations are verifiable, rollback-planned, coordinated across environments, and integrated consistently with Spring Boot or CI/CD. This lesson focuses on **identifiers with immutable semantics**, not merely inserting a few rows into a database.

## 1. What Is Reference Data?

Reference data is a relatively small set of values that define choices, classifications, or statuses used by business data:

| Category | Examples | Usage |
|---|---|---|
| Statuses | PENDING, SUCCEEDED, FAILED | Referenced by payment tables and business logic |
| Business types | RETAIL, WHOLESALE | Classifies customers or orders |
| Standard codes | VND, USD; VN, SG | Ties to currency/country code standards |
| Business reasons | INVALID_ACCOUNT, CUSTOMER_REQUEST | Analyzes failure or cancellation reasons |
| Control catalogs | STANDARD, EXPRESS | Defines controlled processing modes |

Distinguish this from two other data categories:

- **Transactional data** such as payment, order, invoice: generated continuously, with its own lifecycle; should not be treated as fixed migration seeds.
- **Runtime configuration data** such as API endpoints, timeouts, feature flags: may vary by environment or change operationally; should not all be stuffed into changelogs automatically.

A catalog frequently added to or edited by operators may not be suitable for Liquibase to manage as the sole source of truth. Liquibase is especially effective for value sets **owned by the engineering team**, deployed with versioning, and tightly aligned with application code.

## 2. What Does a Stable Key Mean?

A stable key is a value that identifies **the exact same concept** over time and across environments. For example:

~~~text
payment_status
---------------------------------
code        display_name
PENDING     Pending
SUCCEEDED   Succeeded
FAILED      Failed
~~~

Here **code** is the identifier; **display_name** is a mutable label. Across development, staging, and production, SUCCEEDED must represent the exact same concept of a successful payment regardless of insert order, display language, or internal ID.

A stable key should satisfy these properties:

1. **Unique within its defined scope:** no two rows share the same code in the same catalog.
2. **Immutable in meaning:** SUCCEEDED must never be repurposed from "payment succeeded" to "refunded."
3. **Consistent across environments:** a code is recognized identically in every database running the same application.
4. **Independent of load order:** does not rely on INSERT order, sequences, or auto-increment.
5. **Change-controlled:** renaming a label does not change the key; splitting or merging meanings requires migrations and compatibility plans.

Do not confuse *stable key* with *completely immutable data*. Display labels, sort orders, or deprecation flags can change, while the identifier and its historical meaning must be protected.

## 3. Natural Business Key or Surrogate Key?

Three common patterns:

| Pattern | Key Example | Pros | Cons / Considerations |
|---|---|---|---|
| Business code as PK | code = SUCCEEDED | Readable, identical across environments, simple seeding | Hard to change if code semantics aren't truly immutable; string FKs |
| Numeric ID as PK, code UNIQUE | id = 27, code = SUCCEEDED | Compact numeric FKs, ORM-friendly on large tables | Auto-generated IDs may differ per environment; integrations must use code |
| Deterministic/fixed UUID as PK, code UNIQUE | Fixed or deterministically generated UUID | DB-independent identity, avoids distributed collisions | Less readable; requires explicit generation and storage policies |

### 3.1. Code as Primary Key

Fits small catalogs controlled by application code with stable, rarely changing codes. For example, payment_status uses code VARCHAR(24) as PK, and payment has status_code pointing directly to code.

The strength is having no random ID mapping table across environments. The trade-off is that FK columns and related indexes hold strings; for ultra-high-volume transactional systems, evaluate storage size, performance, and keeping codes immutable.

### 3.2. Surrogate ID and Stable Alternate Key

If a reference table requires an internal numeric ID, you can use:

~~~text
payment_status
id    code         display_name
11    PENDING      Pending
12    SUCCEEDED    Succeeded
13    FAILED       Failed
~~~

However, another database might assign IDs 41, 42, 43 to the same three codes. In this design:

- **id** is the internal key of one database.
- **code** is the stable business/exchange key and must have a UNIQUE constraint.
- APIs, messages, integration CSVs, and seeds for other tables should use **code**, or resolve id from code in the target database.
- Never hard-code auto-generated id values into Java enums as a universal truth across environments.

An exception is when a team explicitly allocates **globally fixed IDs** (e.g., 100, 200, 300). This can work if backed by a range registry guaranteeing no duplicates and preventing app/DB sequences from encroaching on reserved ranges. However, it adds governance overhead and is rarely needed when a stable code exists.

### 3.3. Stable UUIDs

You can use a fixed UUID generated once and committed in the seed, or deterministically derive a UUID from an immutable namespace and normalized code. Never generate a random UUID on every deploy for the same record: two environments would get different identifiers.

Even deterministic UUIDs do not solve **meaning changes**. If the input code or namespace changes, the generated UUID changes; you still need versioning and compatibility management like with any other key.

## 4. Code Design Rules

You can standardize a convention for catalogs:

~~~text
[A-Z][A-Z0-9_]*
PENDING
SUCCEEDED
FAILED
CUSTOMER_CANCELLED
~~~

This is an illustrative convention, not a mandatory Liquibase syntax. Guidelines should specify:

- Codes use uppercase ASCII, no spaces, and no dependency on display language.
- Never derive codes from UI ordering numbers or accented translated names.
- Never use environment-specific codes like STATUS_1_DEV.
- Each code has a clear business definition and state-transition rules.
- Never reuse a retired code for a new concept.
- Never rename a code just to fix a label typo; update display_name separately.
- In multi-tenant systems, define whether uniqueness is per-tenant or system-wide.

For instance, **SUCCEEDED** should not be renamed to **DONE** once it appears in payment rows and events. To change the UI wording to "Paid", update only the label. If the business genuinely introduces a new COMPLETED state with different semantics, create a new code and design a transition.

A good code stems from **long-term business semantics**, not short-term UI phrasing. For international standard data, prefer recognized standard codes while planning how to handle standard updates or deprecations.

## 5. Designing the Schema with an Immutable Code Key

PostgreSQL and Liquibase YAML example: payment_status stores the three defined statuses. Table-creation changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-payment-status"
      author: "team-db"
      comment: "Create payment status catalog with code as a stable key"
      changes:
        - createTable:
            schemaName: app
            tableName: payment_status
            columns:
              - column:
                  name: code
                  type: VARCHAR(24)
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_payment_status
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
              - column:
                  name: sort_order
                  type: INT
                  constraints:
                    nullable: false
              - column:
                  name: active
                  type: BOOLEAN
                  defaultValueBoolean: true
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            schemaName: app
            tableName: payment_status
~~~

In this example:

- **code** is the PK, not auto-increment.
- **display_name** can be edited without affecting references.
- **sort_order** is purely for display and must **never** be used as an identifier.
- **active** indicates whether the code is still selectable for **new** data. It does not mean historical records using that code should be deleted.

The dropTable rollback is illustrative for initial creation before any references exist. Once referenced by FKs or containing production data, never treat DROP TABLE as a safe default rollback.

### Foreign Key Rules

Suppose app.payment has column status_code VARCHAR(24). Once data is verified, add the FK:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002-payment-status-fk"
      author: "team-db"
      changes:
        - addForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: payment
            baseColumnNames: status_code
            referencedTableSchemaName: app
            referencedTableName: payment_status
            referencedColumnNames: code
            constraintName: fk_payment_payment_status
      rollback:
        - dropForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: payment
            constraintName: fk_payment_payment_status
~~~

This assumes payment and status_code were created with matching types in an earlier step. Never run the FK changeset before target tables/columns and data are ready. Application-level validation of valid codes remains important, yet FKs prevent nonexistent reference values regardless of which client writes to the database.

## 6. Seeding with Liquibase: Delivering Identical Codes Everywhere

A changeset can insert canonical values after the table exists:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-003-seed-payment-status-v1"
      author: "team-db"
      comment: "Seed three canonical payment status codes"
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: payment_status
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.payment_status
              WHERE code IN ('PENDING', 'SUCCEEDED', 'FAILED')
      changes:
        - insert:
            schemaName: app
            tableName: payment_status
            columns:
              - column:
                  name: code
                  value: PENDING
              - column:
                  name: display_name
                  value: "Pending"
              - column:
                  name: sort_order
                  valueNumeric: 10
              - column:
                  name: active
                  valueBoolean: true
        - insert:
            schemaName: app
            tableName: payment_status
            columns:
              - column:
                  name: code
                  value: SUCCEEDED
              - column:
                  name: display_name
                  value: "Succeeded"
              - column:
                  name: sort_order
                  valueNumeric: 20
              - column:
                  name: active
                  valueBoolean: true
        - insert:
            schemaName: app
            tableName: payment_status
            columns:
              - column:
                  name: code
                  value: FAILED
              - column:
                  name: display_name
                  value: "Failed"
              - column:
                  name: sort_order
                  valueNumeric: 30
              - column:
                  name: active
                  valueBoolean: true
      rollback:
        - delete:
            schemaName: app
            tableName: payment_status
            where: "code IN ('PENDING', 'SUCCEEDED', 'FAILED')"
~~~

**Note:** the app schema must exist, Liquibase must run after table creation, and none of these codes should exist yet. The `sqlCheck` precondition requires all three codes to be absent; if even one exists, halt for investigation rather than skipping or inserting the remainder. This is a **fail-fast** policy when manual seeding or partial migration is suspected.

The DELETE rollback is shown for syntax illustration; **never apply it blindly** once payments reference these statuses. An FK will block DELETE, or without an FK, deletion leaves orphaned records. In production with live data, a forward-fix or retaining referenced codes is usually safer.

### Why Seed with Codes Instead of Auto-Increment IDs Only?

If you only `INSERT (display_name)` and let the DB generate IDs, you can end up with:

~~~text
development:  id=1 -> PENDING;   id=2 -> SUCCEEDED
staging:      id=7 -> PENDING;   id=8 -> SUCCEEDED
production:   id=2 -> PENDING;   id=5 -> SUCCEEDED
~~~

Application SQL `WHERE status_id = 2` means different things in each environment. Using `WHERE code = 'SUCCEEDED'` prevents that confusion when codes are standardized.

Never rely on `ORDER BY id` or row position in a CSV file to infer codes. Use `sort_order` for UI ordering, with code as a deterministic tie-breaker if needed.

## 7. Updating Labels and Adding Codes: Write New Changesets

Once seed v1 is deployed, never edit the old changeset just to rename "Succeeded" to "Paid". Modifying executed changeset source alters the MD5SUM checksum or causes source files to misrepresent approved history.

Instead, create a new changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-001-update-succeeded-label"
      author: "team-db"
      comment: "Update display label while preserving SUCCEEDED key"
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "1"
            sql: |
              SELECT COUNT(*) FROM app.payment_status
              WHERE code = 'SUCCEEDED'
      changes:
        - update:
            schemaName: app
            tableName: payment_status
            columns:
              - column:
                  name: display_name
                  value: "Paid"
            where: "code = 'SUCCEEDED'"
      rollback:
        - update:
            schemaName: app
            tableName: payment_status
            columns:
              - column:
                  name: display_name
                  value: "Succeeded"
            where: "code = 'SUCCEEDED'"
~~~

The `SUCCEEDED` value in the code column **does not change**. Note that a rollback reverting to a hardcoded label can overwrite valid edits made after migration; use it only when reference data governance ensures no unplanned edits occurred and current state was checked.

To add a CANCELED status, use a new `insert` changeset for CANCELED while verifying the code does not yet exist. Never edit seed v1 or re-insert the whole list just to add one row.

When a code is no longer allowed for new transactions, setting **active=false** or a deprecated flag is usually right. Never delete codes still referenced by historical payments.

## 8. loadData and loadUpdateData for Large Catalogs

For catalogs with many rows—such as country codes, administrative divisions, or hundreds of business reason codes—individual `insert` blocks become hard to maintain. Liquibase offers:

- **loadData:** reads rows from a supported file (usually CSV) and inserts them into the table. It does not handle code-based updates/upserts on its own.
- **loadUpdateData:** uses declared key column(s) to update existing rows or insert missing rows, depending on Liquibase version and DBMS capabilities.

Illustrative CSV file content (not a file required to be created in this exercise):

~~~csv
code,display_name,sort_order,active
PENDING,Pending,10,true
SUCCEEDED,Succeeded,20,true
FAILED,Failed,30,true
CANCELED,Canceled,40,true
~~~

Example changelog referencing a **version-controlled** data file:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261121-001-sync-payment-status-v2"
      author: "team-db"
      changes:
        - loadUpdateData:
            schemaName: app
            tableName: payment_status
            file: payment-status-v2.csv
            relativeToChangelogFile: true
            primaryKey: code
            separator: ","
            encoding: UTF-8
~~~

In this example, the file sits in the same directory as the changelog containing the changeset. `primaryKey` in loadUpdateData specifies **the column used as the data matching key**, not an instruction to create a schema PRIMARY KEY.

Key points:

1. **The CSV file must be controlled in Git/artifacts**, never secretly swapped on a runner.
2. **`primaryKey` must use a stable code**, not labels or row numbers.
3. **An already-run changeset does not re-run automatically** just because the same CSV has new values. For future updates, create a **new changeset and versioned data file**.
4. Do not default to `runAlways` or `runOnChange` for all seeds: they can overwrite operationally managed data and complicate rollbacks.
5. loadUpdateData can update multiple columns, so include in the CSV only attributes genuinely owned by migrations.
6. For files with commas in labels, quoted strings, special encodings, or NULLs, test the parser on the real file and Liquibase version.
7. Never assume automatic rollback restores all prior values; bulk updates require dedicated rollback or forward-fix plans.

If users or external systems can modify a reference table, repeating loadUpdateData risks overwriting valid edits. Clarify the **source of truth** and per-column ownership before choosing a sync mechanism.

## 9. Multi-Environment Identity: Never Rely on Auto-Increment

When a surrogate ID is the physical key, a safe way to seed dependent records in another table is **resolving the ID by code directly in the target database**.

Suppose:

~~~text
payment_status(id, code UNIQUE, display_name)
payment(id, status_id FK -> payment_status.id)
~~~

Avoid seeding like this:

~~~sql
-- Unsafe if id=2 differs across databases.
INSERT INTO app.payment (id, status_id)
VALUES (9001, 2);
~~~

Instead, in PostgreSQL:

~~~sql
INSERT INTO app.payment (id, status_id)
SELECT 9001, ps.id
FROM app.payment_status AS ps
WHERE ps.code = 'SUCCEEDED';
~~~

This resolves the local ID from the business key. However, if SUCCEEDED does not exist, `INSERT ... SELECT` inserts zero rows without raising an error; therefore the pipeline must **verify required catalog entries exist** beforehand and assert affected row counts.

With numeric FKs, application services should also look up IDs by code or cache a `code -> id` map loaded from the current database—**never hardcode IDs** in source code, JSON files, or cross-service messages.

If two services exchange `statusId: 2` without sharing an ID registry, there is no guarantee it means SUCCEEDED. Passing `statusCode: "SUCCEEDED"` is far more stable and auditable.

## 10. Migrating from Legacy Numeric Keys to Stable Codes

A legacy system might look like:

~~~text
legacy_payment_status
id   code          name
4    PENDING       Pending
7    SUCCEEDED     Succeeded
9    FAILED        Failed

payment
id    legacy_status_id
501   7
502   4
~~~

Never guess that IDs 4/7/9 in production match development. Conversion must rely on a **verified mapping table inside the target database itself**.

### Phase 1 — Expand

Create the new payment_status table with stable codes and seed the canonical catalog. Add payment.status_code as VARCHAR(24), nullable so existing rows and legacy writers do not break. Do not drop legacy_status_id yet.

### Phase 2 — Audit Mappings

Check for duplicate or missing codes in the legacy table:

~~~sql
SELECT code, COUNT(*)
FROM app.legacy_payment_status
GROUP BY code
HAVING COUNT(*) > 1;

SELECT p.legacy_status_id, COUNT(*) AS row_count
FROM app.payment p
LEFT JOIN app.legacy_payment_status s
  ON s.id = p.legacy_status_id
WHERE s.id IS NULL
GROUP BY p.legacy_status_id;
~~~

These queries check for duplicate codes and payments referencing nonexistent legacy IDs. Next, check whether legacy codes align with the canonical list:

~~~sql
SELECT DISTINCT s.code
FROM app.legacy_payment_status s
LEFT JOIN app.payment_status t
  ON t.code = s.code
WHERE t.code IS NULL;
~~~

If legacy codes differ (e.g., SUCCESS vs. SUCCEEDED), define an **approved mapping rule** rather than guessing via heuristics or fuzzy-matching display labels.

### Phase 3 — Backfill by Stable Key

PostgreSQL example once legacy_payment_status.code is verified:

~~~sql
UPDATE app.payment AS p
SET status_code = s.code
FROM app.legacy_payment_status AS s
WHERE p.legacy_status_id = s.id
  AND p.status_code IS NULL;
~~~

This resolves the code inside the current database. Even if two environments use different IDs for the same code, results remain consistent.

For large tables, batch the backfill and monitor lock duration, WAL/replication lag, and records written during migration. A single full-table UPDATE suits only illustrations or small databases. While legacy app versions still write legacy_status_id, establish dual-write/sync logic or release coordination so the two columns do not diverge.

### Phase 4 — Verify and Tighten Constraints

~~~sql
SELECT COUNT(*) AS missing_status_code
FROM app.payment
WHERE status_code IS NULL;

SELECT COUNT(*) AS invalid_status_code
FROM app.payment p
LEFT JOIN app.payment_status s
  ON s.code = p.status_code
WHERE p.status_code IS NOT NULL
  AND s.code IS NULL;
~~~

Only once all required rows have valid codes, all active writers use code, and no invalid values are still being written should you consider adding `NOT NULL` and `FOREIGN KEY`. Time constraint creation carefully for your DBMS, data size, and table lock impact.

### Phase 5 — Contract

Once confirmed that application code, reports, jobs, and consumers no longer use legacy_status_id, create a separate changeset to remove the old column. This is a breaking change that makes rolling back to legacy app versions hard. Never drop the old mapping/ID table immediately upon finishing backfill.

**Expand–migrate–contract** lets the system support both old and new versions during transition. Using stable codes does not eliminate compatibility requirements during rolling deployments.

## 11. Preconditions and Behavior on Inconsistent Data

Preconditions express assumptions before a changeset runs. For example, seeding only if the table exists and PENDING does not:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-004-add-pending-if-absent"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: payment_status
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*) FROM app.payment_status
              WHERE code = 'PENDING'
      changes:
        - insert:
            schemaName: app
            tableName: payment_status
            columns:
              - column:
                  name: code
                  value: PENDING
              - column:
                  name: display_name
                  value: "Pending"
              - column:
                  name: sort_order
                  valueNumeric: 10
              - column:
                  name: active
                  valueBoolean: true
~~~

This is a standalone example illustrating preconditions—**do not run it sequentially after seed v1 from Section 6** on the same database, because PENDING would already exist.

Distinguish these handling options:

- `HALT`: stop and require investigation if assumptions fail.
- `CONTINUE`: skip the changeset on this run (for changeset-level preconditions).
- `MARK_RAN`: mark the changeset executed without running changes (for changeset-level preconditions).

For **canonical reference data**, using MARK_RAN solely because a code exists can mask bad data: same code but different label, status, or semantics. Before accepting an existing record, compare migration-managed columns and business intent. When drift is suspected, fail-fast is much more auditable than silently skipping.

Preconditions reflect state only at check time. If two processes attempt to seed the same code concurrently, UNIQUE/PK on code provides database-level protection; do not expect preconditions to prevent race conditions.

## 12. Choosing How to Update Reference Data Across Its Lifecycle

Not all reference data changes are alike:

| Change | Recommendation | Reason |
|---|---|---|
| Add a new code | New INSERT changeset or new versioned CSV | Preserves clean history without changing old codes |
| Edit display label | UPDATE by code, keep key unchanged | Preserves existing references and events |
| Change sort_order | UPDATE by code | Sort order is not an identifier |
| Retire a code | Set active=false/deprecated=true and guard writers | Preserves history and legacy FKs |
| Delete a referenced code | Avoid DELETE; plan a transition migration | Prevents data loss or FK violations |
| Change meaning or split code | Create new codes and run verified data migration | Never reuse identifiers for new semantics |
| Merge codes | Define mapping rules, backfill FKs/codes, keep aliases if needed | Changing a label alone is not a merge |
| Change key type | Expand–migrate–contract | Avoids breaking older app versions |
| Vary by tenant/environment | Define explicit scope and data ownership | Prevents global codes from diverging in meaning |

Suppose SUCCEEDED once meant "transaction recorded", and now you must distinguish CAPTURED and SETTLED. Do not redefine SUCCEEDED in a new release. Create two new codes, define historical mappings, and provide a compatibility period for clients using SUCCEEDED.

If your product allows per-customer extended statuses, separate **product canonical catalogs** from **tenant-managed entries**. Both have distinct ownership, seed rules, and lifecycles.

## 13. Localization: Labels Change, Keys Stay Constant

A common mistake is using display strings as keys:

~~~text
"Chờ xử lý" -> "Waiting" -> "Pending"
~~~

Translated labels change across languages or UI wording updates. If labels serve as PK/FKs, every copy edit becomes a risky identity migration.

Instead:

~~~text
payment_status
code
PENDING
SUCCEEDED
FAILED

payment_status_translation
status_code   locale   display_name
PENDING       vi       Chờ xử lý
PENDING       en       Pending
SUCCEEDED     vi       Thành công
SUCCEEDED     en       Succeeded
~~~

In the translation table, the key can be **(status_code, locale)**, with status_code referencing payment_status.code. The UI selects labels by locale, while APIs/events transmit the code. Fixing a translation never alters status identity.

Never use `sort_order`, `display_name`, or `locale` alone to identify a status. If a catalog stores both a default label and translations, designate one authoritative source so translations do not drift.

## 14. Multi-Tenant, Multi-Version, and Composite Keys

If a catalog is shared across all tenants, code can be a system-wide key. However, if each tenant defines custom reasons or statuses, CUSTOM_1 could exist in two tenants with different meanings.

In that case, the stable identifier may be **(tenant_id, code)** instead of code alone, or an internal ID paired with UNIQUE(tenant_id, code). Ensure:

- Transactional tables reference the same tenant as the catalog entry.
- APIs/events carry scope context (tenant and code) when codes are not global.
- Migrations seeding canonical entries never overwrite tenant-managed items.
- UNIQUE constraints enforce the proper scope.
- Rollbacks never accidentally delete another tenant's data.

Similarly, a code's definition may evolve by **effective date**. When business auditing requires exact semantics at transaction time, use versioned/effective-dated tables or snapshots rather than mutating old code definitions and losing history.

In microservices, never assume every service's internal database shares the same surrogate IDs. Inter-service contracts should specify canonical codes, event schema versions, and handling for unrecognized codes.

## 15. Java/Spring Boot Applications Should Reference by Code

In Java, you can model canonical codes with an enum:

~~~java
public enum PaymentStatusCode {
    PENDING,
    SUCCEEDED,
    FAILED,
    CANCELED
}
~~~

Understand that an enum is purely an **in-code model**; reference rows still must be seeded by migrations. If an application ships CANCELED before the database has that row and FKs/validation enforce references, requests writing the new status will fail.

An entity modeled by code:

~~~java
@Entity
@Table(name = "payment_status", schema = "app")
public class PaymentStatus {
    @Id
    @Column(name = "code", length = 24, nullable = false)
    private String code;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "active", nullable = false)
    private boolean active;
}
~~~

If payment uses status_code, it can store the stable string code or map a relationship to PaymentStatus. Clarify who can modify catalogs at runtime: if Liquibase owns it, avoid exposing admin APIs that delete or rename codes arbitrarily.

In Spring Boot, Liquibase can be enabled via:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Spring Boot runs Liquibase per application configuration, yet multiple booting instances do not coordinate **when new code starts using new codes**. In rolling deployments, ensure changesets adding new codes are applied before enabling new write paths; when removing codes, wait until all legacy writers/consumers stop using them.

Never use `Enum.ordinal()` to persist reference IDs: enum ordering shifts whenever values are added, removed, or reordered. When serializing enums, use stable code names or explicit mapping layers with compatibility tests for unknown codes.

## 16. Checksums and History: Avoid Editing Executed Seeds

Liquibase identifies changesets by **ID + AUTHOR + FILENAME**, storing execution records in DATABASECHANGELOG, including MD5SUM to detect content changes.

Standard lifecycle:

1. Changeset v1 creates payment_status.
2. Changeset v2 seeds PENDING, SUCCEEDED, FAILED.
3. Changeset v3 adds CANCELED.
4. Changeset v4 updates SUCCEEDED's label.
5. Changeset v5 marks a code ineligible for new records.

Never go back and edit executed changeset v2 just to add CANCELED. Modifying historical migration source breaks checksums, gives staging/production divergent artifacts, and undermines audit consistency.

**runOnChange**, **runAlways**, **validCheckSum**, and **clear-checksums** serve specific purposes; do not use them as defaults to re-seed catalogs on every deploy. Re-running seeds can overwrite data outside Liquibase's ownership or alter values actively used by the application.

If a database already contains SUCCEEDED without corresponding seed history, never hand-edit DATABASECHANGELOG to mark it done. Reconcile actual data state, ownership, and a verified baseline/transition workflow.

## 17. Reference Data Rollback Is Harder Than Simple DDL Rollback

There are three operation categories with distinct risks:

**INSERT new code:** a DELETE rollback fails once FKs reference it; without FKs, DELETE leaves transactions pointing to a nonexistent catalog code.

**UPDATE label/sort_order/active:** rolling back to prior values can be declared explicitly in the changeset, though you must verify no valid edits happened afterward.

**Migrating references from old codes to new codes:** rollback requires knowing whether the mapping was one-to-one, many-to-one, or lossy; when merging codes, reversal can be **undetermined** without saving original values.

For example, merging LEGACY_OK and LEGACY_SUCCESS into SUCCEEDED while storing only SUCCEEDED in payment loses which legacy code each row originally held. Use mapping/audit tables or plan a forward fix rather than promising full rollback.

Principles:

- Never delete a code while referenced by data.
- Review `rollback-sql` where supported by your tool/version and test on the target DBMS.
- Test rollbacks on representative populated data, not merely empty databases.
- Identify the point of no return where reverting to older app versions is no longer possible.
- Prepare backups/restores, audit mappings, checkpoints, or forward-fix plans for irreversible transformations.
- Never treat onFail: MARK_RAN as a rollback or drift-repair mechanism.

For codes live in production, **retaining the code while disabling new usage** is usually safer than DELETE.

## 18. CI/CD Workflows and Multi-Environment Verification

A pipeline should treat reference data as part of the release contract:

1. Target the right database, schema, credentials, and Liquibase version.
2. Inspect new changesets and the list of added/modified/deprecated codes.
3. Verify code names have no duplicates, convention violations, or semantic changes.
4. Verify required codes for the incoming application version exist.
5. Run Liquibase validate, status, and update-sql in a test environment.
6. Inspect generated SQL, existing data conditions, and FK impact.
7. Run update in approved order; canonical data must exist before new code uses it.
8. Verify DATABASECHANGELOG, actual codes, and referencing records.
9. Run integration tests across APIs, jobs, message consumers, and code mappings.
10. Promote **the exact same tested artifact/changelog** to the next environment.

Liquibase CLI commands once connection and changelog are configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql

# Deploy only after verifying target database and reviewing SQL:
liquibase update
liquibase history
~~~

Post-run SQL to verify the catalog:

~~~sql
SELECT code, display_name, sort_order, active
FROM app.payment_status
ORDER BY sort_order, code;

SELECT COUNT(*) AS broken_references
FROM app.payment p
LEFT JOIN app.payment_status s
  ON s.code = p.status_code
WHERE p.status_code IS NOT NULL
  AND s.code IS NULL;
~~~

If the catalog is a shared product source of truth, environments can compare **canonical code sets and definitions**. However, environments may legitimately hold different test data or rollout states; define comparison boundaries and avoid blind byte-for-byte whole-database diffs.

In CI/CD, never hardcode credentials or URLs in changelogs. When using Spring Boot startup migrations, DATABASECHANGELOGLOCK only serializes Liquibase—it does not guarantee legacy app instances have stopped using deprecated codes. Release gates must coordinate reference data updates with application code rollouts.

## 19. Diagnosing Common Errors

| Symptom | Likely Cause | Inspection and Fix |
|---|---|---|
| Same code has different IDs across environments | Auto-increment or seeded in different orders | Use code as exchange key; resolve local ID by code in target DB |
| FK to status_id has wrong meaning | Hardcoded numeric ID or wrong mapping | Audit mappings, backfill by code, and verify data |
| Seed v2 fails with duplicate key | Code already exists from manual edits or another changeset | Reconcile live data and history; do not auto-MARK_RAN |
| PENDING code renamed to DONE | Treated new label/meaning as an old identifier | Keep old code or deploy new code with compatibility migration |
| Reloading data wipes custom labels | Using runAlways/loadUpdateData without clear ownership | Separate migration-owned columns, version files, use new changesets |
| Production fails on new code | App released before seeding code in DB | Coordinate rollout ordering, verify catalogs and code mappings |
| Cannot DELETE deprecated code | Referenced by historical FKs | Keep code with active=false or plan reference migration |
| Code-change rollback fails to restore | Migration merged multiple codes, losing source identity | Store pre-migration mapping/audit or apply a forward fix |
| Garbled Vietnamese text in CSV | Mismatched encoding, quoting, or separator | Declare UTF-8, test parser, inspect stored DB values |
| Same code has different display names | Modified at runtime or differing i18n rules | Clarify label ownership and use a translation table |
| Legacy data has duplicate codes | Missing UNIQUE(code) or data drift | Audit, normalize mappings, add constraints after cleanup |
| Status enum works in dev, fails in staging | Code seeded only in dev or wrong context filter | Check required codes, contexts/labels, and DATABASECHANGELOG |

When troubleshooting, distinguish **connection/changelog** errors, **changeset identity** errors, **reference key** errors, **code semantics** errors, and **rollout sequence** errors. A row present in DATABASECHANGELOG does not prove reference data was not altered outside Liquibase afterward.

## 20. Hands-On Lab: Preserving Status Semantics Across Two Databases

**Problem:** Two test databases A and B serve the same payment application. In the legacy system, numeric status IDs differ between A and B. Create the canonical payment_status catalog and migrate app.payment to immutable status_code.

### Preparation

- Two test databases with similar data but differing surrogate IDs.
- One shared changelog defining PENDING, SUCCEEDED, FAILED.
- Permissions to read metadata, run migrations, and query data.
- Appropriate rollback/backfill plan; test destructive operations only on recoverable databases.

### Execution

1. Inspect legacy_payment_status and payment structures on each database; note corresponding ID/code pairs.
2. Run audit SQL for duplicate codes and orphaned transactions.
3. Create payment_status with PK code and seed the three values via a changeset.
4. Run validate and update-sql; confirm **identical** codes are inserted in A and B.
5. Add nullable payment.status_code.
6. Backfill codes from the legacy table by joining on ID **strictly inside the target database**; never copy A's IDs to B.
7. Check counts of payments missing status_code or referencing codes absent from the catalog.
8. Switch application code to use status_code; test reads/writes and event handling with codes.
9. Once no writers use the old ID, consider FK, NOT NULL, and contract in separate changesets.
10. Add CANCELED in a new changeset; confirm both databases see the exact same code without needing matching numeric IDs.
11. Test updating SUCCEEDED's label via an UPDATE changeset keyed by code; verify payment data stays untouched.
12. Evaluate rolling back CANCELED after payments use it. Explain why DELETE is no longer safe.

### Self-Check Questions

- If SUCCEEDED has id=7 in A and id=42 in B, can a shared API pass id=7? **No**, unless a global ID registry and strict contract exist. Normally pass the code.
- If display_name changes from "Succeeded" to "Paid", should code SUCCEEDED change? **No.**
- Should we seed `status_id=1` assuming PENDING is always first in the CSV? **No**; row order is not identity.
- When a code is no longer used for new records, should it be deleted immediately? **No**, while historical transactions still reference it.
- To release code CANCELED, should the data or application be ready first? **Seed the value and required schema first**, then enable new code write paths under a compatibility plan.
- If two distinct codes are merged into SUCCEEDED, can rollback restore accurately on its own? **No**, unless source mappings were preserved.

## 21. Review Checklist for Stable-Key Reference Data

- [ ] Confirmed data is genuinely application-versioned reference data.
- [ ] Every code has a business definition, uniqueness scope, and owner.
- [ ] Avoided using labels, display order, or random auto-increment IDs as cross-environment exchange keys.
- [ ] Evaluated code as PK vs. surrogate ID + UNIQUE(code).
- [ ] Codes are semantically immutable; retired codes are never reused.
- [ ] Reference table has PK/UNIQUE and referencing tables have matching FKs.
- [ ] Checked for duplicate codes, orphaned records, and legacy mappings.
- [ ] Seeds managed via changesets with stable id, author, and filename.
- [ ] Executed seed changesets are never edited; changes use new changesets or versioned data files.
- [ ] loadUpdateData uses genuinely stable codes as matching keys with clear data sources.
- [ ] Multilingual labels separated from codes; sort_order is not a key.
- [ ] Deprecated codes retain readability for historical data.
- [ ] Designed expand/backfill/tighten-constraints/contract for migrating from legacy IDs to codes.
- [ ] Evaluated batched backfills, dual-write, and multi-version app rollouts.
- [ ] Avoided hardcoding surrogate IDs in Java enums, messages, or integration code.
- [ ] Prepared rollback/forward-fix plans for adding, updating, retiring, or merging codes.
- [ ] Verified checksums, DATABASECHANGELOG, and live codes post-migration.
- [ ] Reference data gates exist in Spring Boot or CI/CD before enabling new code logic.
- [ ] Same artifact/changelog promoted across environments; secrets and connections managed separately.

**Conclusion:** reference data with stable keys ensures a business concept keeps its exact identity across databases, code versions, and deployments. Liquibase provides history for creating, seeding, and evolving catalogs; **sound key design** is what prevents systems from depending on randomly generated IDs or mutable labels. Combining UNIQUE/FK constraints, immutable changesets, verified backfills, and realistic rollback plans lets teams safely maintain reference data across environments with Spring Boot and CI/CD.
