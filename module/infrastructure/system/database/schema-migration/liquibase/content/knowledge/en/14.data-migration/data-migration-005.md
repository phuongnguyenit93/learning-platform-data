# Handling Encoding, Delimiters, NULLs, and Data Types When Loading with Liquibase

## 1. The Problem: A Visually Valid CSV File Can Still Produce Corrupted Data

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, learners manage schema and data changes with Liquibase via **changelogs, changesets, preconditions, checksums, and deployment history**. Beyond structural changes, the module covers verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Within **Data Migration**, loading CSV files into a database using `loadData` or key-based updates using `loadUpdateData` requires controlling **character decoding**, **field splitting**, **missing-value interpretation**, and **data type conversion**.

Consider a CSV file that looks normal at first glance:

```text
customer_id;full_name;credit_limit;active;joined_on;note
1001;"Nguyễn Thị Hà";125000.50;true;2026-11-10;"Priority; morning delivery"
1002;"Trần ""Minh""";0;false;2026-11-11;__DB_NULL__
1003;"Công ty An Bình";10.25;true;2026-11-12;""
```

Misconfiguring just one attribute can cause unexpected outcomes:

- Reading UTF-8 with another encoding turns `Nguyễn` into garbled characters without necessarily failing the migration immediately.
- Using comma instead of semicolon makes the parser miscount columns.
- Treating `__DB_NULL__` as a literal string instead of `NULL` corrupts data semantics.
- Treating `customer_id` as a number during export strips leading zeros if it is actually an identifier code.
- Parsing `125000.50` with a comma-decimal locale or skipping precision checks can corrupt monetary amounts.
- A blank cell may be interpreted as `NULL`, an empty string, or a default value depending on tool, version, and conversion rules.

**Engineering goal:** every value must travel from **source bytes → Unicode characters → CSV records/fields → empty/NULL state → typed values → database constraints** according to defined, verified rules. Never equate "changelog ran without error" with "data loaded accurately."

## 2. Establish a Data Contract Before Writing the Changeset

Before loading, define a *data contract* for each column rather than inferring types from the first few CSV rows:

| CSV Field | Database Column | Illustrative DB Type | Mandatory Rules |
|---|---|---|---|
| `customer_id` | `id` | `BIGINT` | Positive integer, unique, non-null |
| `full_name` | `full_name` | `VARCHAR(200)` | UTF-8, non-null, preserves Vietnamese diacritics |
| `credit_limit` | `credit_limit` | `DECIMAL(18,2)` | Decimal dot; at most 2 decimal places; no thousand grouping separators |
| `active` | `active` | `BOOLEAN` or equivalent | Only `true`/`false` accepted per tested convention |
| `joined_on` | `joined_on` | `DATE` | ISO date `YYYY-MM-DD`, no locale guessing |
| `note` | `note` | `VARCHAR(500)` | Allows text, quoted delimiters, and explicitly defined NULLs |

**Four decisions must be documented explicitly:**

1. **File encoding:** UTF-8, with or without BOM; do exporter and importer genuinely agree?
2. **CSV dialect:** delimiter, quote character, quote escaping, line endings, comment lines, and headers.
3. **NULL policy:** does a blank cell mean NULL or empty string? Is there a dedicated NULL token? Does literal `NULL` ever need to be stored as text?
4. **Type mapping:** are identifiers numeric, do dates carry time zones, what decimal mark is used for money, and are target columns nullable?

Also confirm **expected row counts, key ranges, target schema/database, permissions, existing data, duplicate-key policy, and rollback ownership**. A small reference file may load directly; a large, complex, or untrusted file needs a staging area and validation rules before landing in business tables.

## 3. Encoding: From Bytes to Accurate Character Strings

### 3.1. UTF-8, BOM, and Vietnamese Characters

*Encoding* defines how bytes in a file decode into characters. UTF-8 is the best practical choice for Vietnamese and multilingual text, yet a `.csv` extension does not prove the contents are actually UTF-8.

Typical scenarios:

| File Format | Observable Signs | Risk |
|---|---|---|
| UTF-8 without BOM | Valid Unicode characters; no BOM prefix | Portable and widely compatible across tools |
| UTF-8 with BOM | May start with bytes `EF BB BF` | Some parsers strip BOM; others include BOM inside the first column header |
| UTF-16 LE/BE | Usually starts with BOM like `FF FE` or `FE FF` | Cannot be read as UTF-8 while preserving content |
| Windows-1258 or other code page | Looks readable in legacy apps | Misidentifying encoding easily corrupts Vietnamese diacritics |
| File corrupted across multiple re-encodings | Replacement character `U+FFFD` or mangled accents | Re-encoding cannot reliably recover original text |

For example, if the parser uses the wrong charset, `Đỗ Thị Hạnh` can turn into another string that is still valid text to the database. This bug is hard to catch by row-count checks alone. Maintain a **representative Unicode test set**—such as `Đỗ`, `Nguyễn`, `Trường`, `Tây Nguyên`—to verify after loading.

### 3.2. Explicitly Specify `encoding` in `loadData`

Core configuration example:

```yaml
databaseChangeLog:
  - changeSet:
      id: import-customers-2026-11
      author: database-team
      changes:
        - loadData:
            file: data/customer_import.csv
            relativeToChangelogFile: true
            tableName: customer_import
            encoding: UTF-8
            separator: ";"
            quotchar: '"'
```

`encoding: UTF-8` declares the expected charset for decoding data. `relativeToChangelogFile: true` keeps resource paths stable relative to the changelog file instead of depending on the CLI's working directory. Filename, path, and classpath access behavior must be verified in the actual packaged build.

The snippet above only demonstrates file reading: the target table and columns must already exist, data must match the structure, and strict projects should also declare explicit column and type mappings as shown next. **Never treat `encoding` as an auto-repair tool for malformed source files.** If the source is UTF-16 or another code page, perform verified transcoding before loading or configure what your actual Liquibase version supports.

### 3.3. BOM and the First Header

Suppose the actual header is `customer_id`, but the file carries a BOM that the parser layer does not strip. The first field name may be read as `\uFEFFcustomer_id` and fail to match `header: customer_id`. The classic symptom is a "header/column not found" error only on the first column while all other columns match fine.

Verification workflow:

1. Verify file bytes/encoding with an appropriate tool in the pipeline.
2. Standardize export policy to UTF-8 with or without BOM; avoid mixing both in the same source.
3. Run a preflight step checking **exact header names**, not merely column count.
4. If stripping BOM is needed, do it intentionally and log the transformation; never blindly delete bytes elsewhere.

Never assume BOM is stripped automatically across all Liquibase versions or CSV preparation tools.

### 3.4. Unicode Normalization and Collation Are Separate from Encoding

Two visually identical strings can use different code-point sequences, such as precomposed accented characters versus base character plus combining marks. UTF-8 only guarantees code-point decoding; it **does not automatically normalize Unicode NFC/NFD**. If business logic searches, compares, or deduplicates Vietnamese names, decide on normalization before loading and check compatibility with database collation.

Collation also governs case-sensitivity, accent sensitivity, and sorting inside the DBMS; that is distinct from CSV encoding. Never tweak collation to mask a misdecoded file.

## 4. Delimiters, Quotes, and CSV Record Structure

### 4.1. `separator` Is Not Always a Comma

CSV has many real-world variants. Files exported from one system using commas look different from files exported with semicolons due to regional settings. For the opening example, declare:

```yaml
separator: ";"
quotchar: '"'
```

In Liquibase, the attribute is named `quotchar` (not `quotechar` as in many other CSV APIs). The `"` character wraps fields containing `;` or quotes. Under standard double-quote CSV rules, two consecutive double quotes inside a quoted field represent one literal quote:

```text
customer_id;full_name;note
1001;"Nguyễn Thị Hà";"Priority; deliver after 18:00"
1002;"Trần ""Minh""";"Called"
```

Expected parse result:

| Raw Field | Parsed Value |
|---|---|
| `"Priority; deliver after 18:00"` | `Priority; deliver after 18:00`, as **one cell** |
| `"Trần ""Minh"""` | `Trần "Minh"` |
| `1001` | `1001` |

Using the wrong separator can cause the parser to treat an entire line as one field or shift columns. Using the wrong `quotchar` allows `;` inside names/notes to split data into unintended cells. These bugs may be caught by column counts or database constraints, though not always with clear errors.

### 4.2. Embedded Newlines and Line Endings

Some sources allow newline characters inside a quoted field:

```text
customer_id;note
1001;"Confirmed
Deliver after office hours"
```

Logically in CSV, this can be **one record spanning two physical lines**, if the parser properly supports quoted newlines. Never simply count newline characters to determine data row counts, and never split the file line-by-line before a CSV parser processes quotes.

Sources may use LF or CRLF. When files contain embedded newlines, test both exporter and parser on your exact Liquibase version. If the source tool cannot produce compliant CSV, normalize it or use a structured intermediate format instead of loading ambiguous data.

### 4.3. Headers, Whitespace, Comments, and Trailing Lines

Verify:

- Does the header match the agreed names, order, and column count?
- Are there extra/missing columns, duplicate names, leading/trailing spaces, or BOM characters in names?
- Are there blank lines, explanatory header notes, `#`-prefixed comments, or summary footer rows?
- Is whitespace in fields merely visual padding or meaningful data?
- Do unexpected tabs or alternate delimiters appear?

Some Liquibase versions support attributes like `commentLineStartsWith`, `skipLines`, or alternative CSV parser options. Syntax, defaults, and scope vary across versions, so check your version's documentation instead of assuming lines starting with `#` are automatically skipped.

**Never blindly `trim` every field.** For codes, hashed passwords, verbatim text, or values with significant whitespace, auto-trimming corrupts data. If trimming is required, encode that rule explicitly in the data contract.

## 5. NULL, Empty String, and Missing Values: Distinguish Four States

This is the highest-risk area in data loading.

| Source Value | Possible Intent | Risk When Guessing |
|---|---|---|
| Cell with zero characters between separators | Missing value, `NULL`, or empty string | Converted by parser/importer differently than expected |
| `""` | Quoted empty string | Some readers do not preserve the difference between quoted and unquoted blank cells |
| `NULL` | Could be a NULL token **or** the literal string `NULL` | May auto-convert to NULL or be stored literally as text |
| `__DB_NULL__` | Custom token defined by the data contract | Without a mapping step, the database stores the literal token |
| `" "` | Single space | Neither `NULL` nor equivalent to an empty string |
| `0`, `false` | Valid numeric/boolean values | Must never be treated as "missing value" |

**There is no universal CSV standard forcing a blank cell to mean SQL NULL.** Behavior depends on exporter, parser, Liquibase configuration, column type, and version. Some versions/loaders recognize special `NULL` strings; newer versions may provide a `nullPlaceholder` option to configure a token. Never guess the policy without verifying your project's exact Liquibase version.

### 5.1. When a NULL Token Might Collide with Real Text

If a business status or note could legitimately equal `NULL`, avoid using unguarded `NULL` as a sentinel token. Define a convention like `__DB_NULL__` with an escape rule for literal collisions, or load everything into a staging table as text and transform conditionally.

Important: **quotes in CSV do not guarantee that a parser preserves the distinction between a quoted and unquoted NULL token**. When preserving that distinction strictly matters, choose a format with an explicit null model or a verified escaping convention rather than relying solely on `"`.

### 5.2. `nullPlaceholder` Must Be Verified Against Your Version

Recent Liquibase versions support configuring a NULL placeholder for certain data-loading operations. Before using it:

1. Confirm your Liquibase version/extension supports `nullPlaceholder` in `loadData` and its scope (change-level vs. column-level).
2. Test how empty strings, quoted placeholders, and placeholders inside literal text are handled.
3. Test across `STRING`, `NUMERIC`, `DATE`, and `BOOLEAN` columns, since missing values may need different rules.
4. Inspect results **inside the database**, not just import logs.

Never copy a parameter from an internet blog post for a different version and assume your environment behaves identically. If your version lacks full support, the durable solution is normalizing the source or using a staging table with explicit SQL rules.

### 5.3. Schema Defaults Do Not Replace NULL Mapping During Import

Suppose column `active` has `DEFAULT true` in the database. If import runs:

```sql
INSERT INTO customer_import (id, active)
VALUES (1001, NULL);
```

In standard SQL/DBMSs, the database inserts an **explicit NULL** if nullable, or throws a `NOT NULL` error if non-nullable. Defaults generally apply when a column is **omitted** from `INSERT` or when `DEFAULT` is explicitly specified.

If the requirement is "blank cells mean true," handle missing values per the data contract in a transformation step; never assume `DEFAULT true` fixes blank cells when `loadData` actively sends NULL.

### 5.4. NULL Across Different DBMSs

Beyond CSV parsers, DBMSs themselves differ. For instance, Oracle Database in many contexts treats **empty character strings** as `NULL`, affecting how `""` is stored. PostgreSQL and SQL Server distinguish empty strings from SQL NULL for standard string types. Verify these differences by data type and version; a contract requiring strict separation of both states may not behave identically across every DBMS.

## 6. Data Type Mapping in `loadData`

### 6.1. Use `columns` to Enforce Explicit Mapping

In a YAML changelog, explicitly declare source header, target column name, and Liquibase input type:

```yaml
databaseChangeLog:
  - changeSet:
      id: import-customers-2026-11
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer_import
      changes:
        - loadData:
            file: data/customer_import.csv
            relativeToChangelogFile: true
            tableName: customer_import
            encoding: UTF-8
            separator: ";"
            quotchar: '"'
            columns:
              - column:
                  header: customer_id
                  name: id
                  type: NUMERIC
              - column:
                  header: full_name
                  name: full_name
                  type: STRING
              - column:
                  header: credit_limit
                  name: credit_limit
                  type: NUMERIC
              - column:
                  header: active
                  name: active
                  type: BOOLEAN
              - column:
                  header: joined_on
                  name: joined_on
                  type: DATE
              - column:
                  header: note
                  name: note
                  type: STRING
```

**This mapping example assumes a file without custom NULL tokens requiring transformation.** If the CSV contains `__DB_NULL__` as in the opening snippet, add version-compatible placeholder handling or pre-normalization/staging before direct mapping. Never run that file as-is expecting `note` to turn into NULL automatically.

Names like `NUMERIC`, `STRING`, `BOOLEAN`, and `DATE` describe Liquibase's **CSV input parsing types**, not necessarily the exact SQL types in the database. SQL types such as `DECIMAL(18,2)`, `VARCHAR(200)`, or `DATE` belong to the target table definition and vary across DBMSs.

Advanced types and directives like `BLOB`, `CLOB`, `COMPUTED`, or `SKIP` have special semantics; consult your actual Liquibase version if used. In particular, `COMPUTED` may evaluate SQL expressions rather than literal values, so never use it with untrusted input.

### 6.2. String: Identifiers with Leading Zeros Remain Strings

Examples include phone numbers `0901234567`, area codes `0012`, or order codes `000045`. Even though they consist solely of digits, they are **codes**, not quantities for arithmetic. Passing them through Excel or `NUMERIC` easily strips leading zeros.

For such fields:

- Use an appropriate `VARCHAR` type in the database.
- Keep quotes in CSV if the exporter needs them; never coerce to numeric.
- Use `STRING` in Liquibase's mapping.
- Verify length, zero-padding, and uniqueness after loading.

Never infer types solely by inspecting sample characters. If business logic performs no math on the value, `STRING` is often the right type even when every character is a digit.

### 6.3. Numeric: Decimal Marks, Thousands, Precision, and Overflow

Strings like `1,234.56` or `1.234,56` mean different things across locales. In comma-delimited files, `,` can even split cells. Standardize on one machine-readable form, such as:

```text
1234.56
-10.00
0
```

And **reject or convert with verification** ambiguous formats:

```text
1,234.56       # grouping and decimal separators from one locale
1.234,56       # another locale convention
12 345,00      # space separator and decimal comma
NaN            # may be invalid for target column type
1e500          # may overflow precision/range
```

For currency and limits, use exact decimal types like `DECIMAL(18,2)` per business requirements; never convert through floating-point if exact decimal precision must be preserved. Check **integer digit count, decimal places, negative signs, rounding, overflow, and range bounds**. Just because Liquibase maps `NUMERIC` does not mean the final data fits the target table's scale and precision.

### 6.4. Boolean: Never Assume All Representations Are Equivalent

Sources may send `true/false`, `TRUE/FALSE`, `1/0`, `Y/N`, or `yes/no`. Versions, parsers, and drivers differ in which literals they accept. A clean, verifiable contract **allows only `true` or `false`** in normalized CSVs mapped as `BOOLEAN`.

If the source uses `1/0` or `Y/N`, transform intentionally before loading or import as `STRING` into staging and cast via explicit SQL/ETL rules. Never treat blank cells as `false` unless explicitly confirmed by business rules.

### 6.5. Dates and Timestamps: ISO Format, Time Zones, and Invalid Dates

For `DATE` columns, prefer `YYYY-MM-DD`, such as `2026-11-12`, rather than `12/11/2026` (ambiguous day vs. month). For instants with time zones, use an ISO format with offset or UTC such as `2026-11-12T08:15:00Z`, and define your DBMS storage policy.

**Do not conflate `DATE` with `TIMESTAMP`:** a calendar date is not necessarily an instant in time; timestamps may or may not carry time zones depending on SQL column type. Validate against impossible dates (such as `2026-02-30`), DST transitions if applicable, millisecond/microsecond precision, and driver time-zone interpretation. An import can succeed silently while shifting timestamps if it depends on the runner machine's local time zone.

## 7. Staging Tables: Isolating Dirty Source Data from Business Tables

When files contain dirty data, special NULL tokens, inconsistent dates/numbers, or require large backfills, **do not load directly into business tables hoping constraints catch everything**. Load into a staging table with text columns first, then validate and transform intentionally.

### 7.1. Two-Step Workflow

```mermaid
flowchart TD
    A[Source CSV + data contract] --> B[Check bytes, encoding, and header]
    B --> C[Parse CSV with agreed separator and quotchar]
    C --> D[Load into staging as text]
    D --> E{Passes validation?}
    E -- No --> F[Log row/column errors and block publish]
    E -- Yes --> G[Convert NULL, numeric, boolean, date]
    G --> H[Merge/insert into target table by key]
    H --> I[Reconcile row counts, source checksum, and business queries]
```

Example staging table structure (illustrative PostgreSQL SQL):

```sql
CREATE TABLE customer_import_stage (
    batch_id          VARCHAR(80) NOT NULL,
    customer_id_text  TEXT,
    full_name_text    TEXT,
    credit_limit_text TEXT,
    active_text       TEXT,
    joined_on_text    TEXT,
    note_text         TEXT
);
```

In practice, you can use `loadData` with `STRING` mappings into staging and populate `batch_id` via a source-preparation step or appropriate pipeline mechanism. The source file must have headers matching the defined mapping; do not assume the original CSV already contains a `batch_id` column when the initial example lacked one.

### 7.2. Explicit Type Conversion and NULL Token Handling in SQL

Once staging is validated, a PostgreSQL transformation statement illustrates expressing intent explicitly:

```sql
INSERT INTO customer_import (
    id, full_name, credit_limit, active, joined_on, note
)
SELECT
    CAST(customer_id_text AS BIGINT),
    full_name_text,
    CAST(credit_limit_text AS NUMERIC(18,2)),
    CASE active_text
        WHEN 'true'  THEN TRUE
        WHEN 'false' THEN FALSE
    END,
    CAST(joined_on_text AS DATE),
    NULLIF(note_text, '__DB_NULL__')
FROM customer_import_stage
WHERE batch_id = 'batch-2026-11-19';
```

**This illustrates post-validation conversion, not SQL to run blindly on unverified inputs.** If `active_text` contains `yes`, the `CASE` expression yields NULL; validation must catch any value outside `true`/`false` before `INSERT`. If `credit_limit_text` is not a valid number, `CAST` can fail the entire statement. If `note_text` legitimately needs to hold literal `__DB_NULL__`, apply an escaping convention before using `NULLIF`.

In MySQL, SQL Server, or Oracle, casting syntax, error handling, and transaction behavior differ from PostgreSQL; do not put this raw SQL into a "portable" changeset without declaring `dbms`. Use appropriate change types or DBMS-specific SQL.

### 7.3. Validation Must Answer "Which Row Failed and Why"

On staging, build checks with clear diagnostics:

- `customer_id_text` is non-null, a valid integer, within range, and non-duplicate within the batch or against target keys per policy.
- `full_name_text` is non-null, free of encoding replacement characters, and within length bounds.
- `credit_limit_text` follows the agreed decimal format compatible with `DECIMAL(18,2)`.
- `active_text` belongs to the allowed set.
- `joined_on_text` is a valid calendar date, not merely matching a regex.
- `note_text` separates NULL tokens, empty strings, and valid text per contract.

Example of two pre-conversion diagnostic queries on PostgreSQL:

```sql
-- Boolean field outside allowed values:
SELECT customer_id_text, active_text
FROM customer_import_stage
WHERE batch_id = 'batch-2026-11-19'
  AND active_text NOT IN ('true', 'false');

-- Decimal field not matching 0-2 decimal places:
SELECT customer_id_text, credit_limit_text
FROM customer_import_stage
WHERE batch_id = 'batch-2026-11-19'
  AND (credit_limit_text IS NULL
       OR credit_limit_text !~ '^-?[0-9]+(\.[0-9]{1,2})?$');
```

Regex checks only **syntax**, not value bounds, precision/overflow, or business semantics. SQL `NOT IN` exhibits three-valued logic with NULLs, so handle `IS NULL` separately if columns are nullable. Your validation plan must define upfront how bad rows are handled: fail the entire batch, route to a controlled error table, or permit partial loads per approved policy.

## 8. `loadData` vs. `loadUpdateData`: Choosing the Right Re-Load Semantics

### 8.1. `loadData` Usually Fits New Migration-Managed Data

`loadData` reads source contents and performs inserts per Liquibase/DBMS capabilities. Once a changeset runs, Liquibase tracks history in `DATABASECHANGELOG`; subsequent `update` runs normally do not re-execute completed changesets (unless special attributes like `runAlways`/`runOnChange` alter behavior).

If the same file is added to a different changeset and loaded again, the database may hit duplicate key errors or insert rows twice. **Do not expect changeset history to protect a file reused across different changeset identities.**

### 8.2. `loadUpdateData` for Key-Based Updates

`loadUpdateData` is an option when identifying records by key and updating or inserting per Liquibase and DBMS support. Structural example:

```yaml
databaseChangeLog:
  - changeSet:
      id: reference-customers-upsert-2026-11
      author: database-team
      changes:
        - loadUpdateData:
            file: data/customer_reference.csv
            relativeToChangelogFile: true
            encoding: UTF-8
            separator: ";"
            quotchar: '"'
            tableName: customer_reference
            primaryKey: id
```

This example assumes the file contains `id` and other columns compatible with the target table. Verify exact syntax, SQL generation, and Liquibase/DBMS support. Here `primaryKey` specifies the **column(s) used to identify rows during loading**, not a guarantee that the input file lacks duplicate keys. Verify uniqueness and decide explicitly which fields a source row may overwrite.

Do not overuse upserts for historical migrations: if users edited records after import, a re-run can overwrite legitimate edits. Choose among `loadData`, `loadUpdateData`, an `update` changeset with an explicit `where` clause, and a versioned data sync job based on actual needs.

### 8.3. Input Data Is Part of the Release

A strong practice for data migrations is pinning:

- Changelog revision and changeset `id`/`author`.
- Release-owned data file, not external mutable URLs or files.
- CSV encoding/dialect, data contract, and transformation rules.
- Pipeline hashes/artifact digests confirming the exact reviewed file.
- Pre/post-migration data snapshots and reconciliation results.

Editing CSV contents after a changeset has been deployed can cause divergence across environments even if the filename stays the same. Checksum behavior for external data file resources can depend on the change type and version; never **assume** Liquibase always detects every CSV edit inside the same changeset. The most auditable practice is **never modifying released files**—create a new changeset and data artifact for the next update.

## 9. Rollback for Data Migrations: Harder Than a Single `DELETE`

Do not assume `loadData` or `loadUpdateData` has an automatic rollback that restores exact prior state. Even when a key-based `DELETE` is possible, it can erase rows edited by the application post-load or fail on rows referenced by foreign keys.

### 9.1. Loading Immutable Reference Data

For a batch insert using dedicated keys untouched by business data, you can design a selective rollback:

```yaml
databaseChangeLog:
  - changeSet:
      id: seed-reference-status-2026-11
      author: database-team
      changes:
        - loadData:
            file: data/order_status_2026_11.csv
            relativeToChangelogFile: true
            tableName: order_status
            encoding: UTF-8
      rollback:
        - delete:
            tableName: order_status
            where: "status_code IN ('QUEUED_NEW', 'CANCELLED_NEW')"
```

**This example is safe only when** those two codes were created by this changeset, did not exist beforehand, are not yet referenced by other tables, and have not been modified by the application. Never write an unconditional `DELETE FROM order_status` rollback. Once dependent data exists, a *forward-fix* or application rollback is often safer than deleting reference entries.

### 9.2. Upserts Require Capturing Pre-Update State

For `loadUpdateData`, rollback requires knowing the old values of updated rows and identifying newly inserted rows. Without a snapshot/diff, you cannot simply "invert" every field. Options include logging to an audit table by `batch_id`, taking a pre-load snapshot, or using a dedicated data recovery tool. Rollback procedures must be tested on a representative copy, not merely checked for valid SQL syntax.

### 9.3. Transactions and Bulk Loading

Not every DBMS or import/DDL path supports transactional rollback identically. Large files can bloat transaction logs and impact locks, replication, or recovery time. If splitting into batches, establish clear checkpointing, *resume* logic, and duplicate prevention. Never set `runInTransaction: false` on a multi-operation changeset just to speed up imports without analyzing mid-flight failure consequences.

## 10. Environment and DBMS Differences

| Topic | PostgreSQL | MySQL / MariaDB | SQL Server | Oracle |
|---|---|---|---|---|
| Data charset | Database/client encoding and Unicode conversion must align | Verify `utf8mb4`, connection charset/collation | Distinguish `VARCHAR`/`NVARCHAR` and version-specific collation/encoding | Verify database character set, NLS, and character types |
| Empty string vs. NULL | Usually distinct | Usually distinct for standard string types | Usually distinct | In many contexts, empty strings are treated as NULL |
| Decimal/Date parsing | Follows SQL type and driver rules | Check SQL mode, parser, and error strictness | Decimal/datetime types and conversions may differ | NLS/date format/decimal separators affect string-based parsing |
| Multilingual text | Verify collation and normalization for comparisons | Charset and collation can alter comparison behavior | Unicode types/collations are critical | Character set and string types affect storage capability |
| Upsert/merge | Version-dependent SQL mechanisms | Has `ON DUPLICATE KEY UPDATE` | Has dedicated update/insert mechanisms; assess concurrency | Has `MERGE` with specific semantics and limits |

**Liquibase does not eliminate all DBMS differences.** `loadData` standardizes how imports are declared, yet target types, database charsets, defaults, constraints, drivers, and generated SQL still vary. If your application supports multiple DBMSs, test the exact same input set against each real engine; never infer from PostgreSQL that MySQL/SQL Server/Oracle will behave identically.

## 11. Verification Workflow Before Calling `update`

### 11.1. Separate Four Verification Layers

| Layer | Objective | Artifacts to Retain |
|---|---|---|
| File | Encoding, BOM, CSV dialect, headers, column/row counts, sample data | Preflight report, digest, header schema |
| Mapping | Source column → target column, NULL tokens, numeric/boolean/date types | Data contract and edge-case test suite |
| Changelog | Changeset, preconditions, file paths, checksums, history | `validate`, `status`, planned SQL outputs |
| Database | Constraints, types, row counts, data values, rollback | Pre/post reconciliation queries, error records, audit trail |

A file-layer bug cannot be fixed by tweaking random database flags. A duplicate-key error will not be solved by changing encoding if the encoding was already right.

### 11.2. Liquibase CLI Checks

With a defaults file pointing to your changelog and test database:

```bash
liquibase --defaults-file=config/liquibase-test.properties validate
liquibase --defaults-file=config/liquibase-test.properties status --verbose
liquibase --defaults-file=config/liquibase-test.properties update-sql
```

`validate` checks changelog structure and many Liquibase rules, but cannot guarantee all CSV values obey your data contract. `status --verbose` lists pending changesets, and `update-sql` lets you review SQL per DBMS and loader mode. Depending on version and prepared-statement usage, preview SQL may not display all bind values or runtime details; never treat it as a substitute for a test load.

Run `update` on a **test database with representative data**, then verify actual rows:

```sql
SELECT COUNT(*) AS total_rows
FROM customer_import;

SELECT id, full_name, credit_limit, active, joined_on, note
FROM customer_import
WHERE id IN (1001, 1002, 1003)
ORDER BY id;
```

Verify intact Unicode names, exact decimals, booleans, unshifted dates, and true NULLs using `IS NULL` rather than eyeballing display strings in a SQL GUI.

```sql
SELECT COUNT(*) AS missing_note_count
FROM customer_import
WHERE note IS NULL;
```

If data can contain empty notes, also check `note = ''` on DBMSs that distinguish empty strings from NULL. On Oracle, this condition behaves differently; use checks suited to that DBMS.

### 11.3. Read Liquibase History Without Skipping Real Data Checks

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

The metadata table may reside in another schema depending on configuration. History shows the changeset was processed, **not** that every Unicode/decimal/NULL value is accurate. Therefore, pair `DATABASECHANGELOG` checks with business queries and counts of loaded, rejected, or updated rows.

### 11.4. Spring Boot and CI/CD Integration

Spring Boot can invoke Liquibase via `spring.liquibase.change-log`:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

When packaging, verify both **accompanying CSVs** inside the artifact and `relativeToChangelogFile` paths. A file present on a developer's machine but missing from the JAR/container causes migrations to fail only in production.

The pipeline should run: verify encoding/headers → test CSV mapping → run `validate`/`status`/`update-sql` → test load on staging DB → reconcile row counts/data quality → release the exact approved artifact. Avoid letting multiple application replicas import large files concurrently at startup; `DATABASECHANGELOGLOCK` serializes Liquibase runners sharing metadata, but does not reduce write pressure or fix wrong file/URL configurations.

## 12. Common Incident Troubleshooting

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Garbled Vietnamese text or `U+FFFD` | File not UTF-8, repeated transcoding, mismatched driver/DB charset | Inspect raw bytes, charset, and test strings; transcode safely and check target column |
| Only first header fails to match | BOM or hidden characters at start of file | Compare actual header bytes; strip/handle BOM before loading |
| One row splits into extra columns | Wrong `separator`, wrong `quotchar`, broken quote escaping | Test parser on cells containing delimiters and double quotes |
| Imported row count differs from physical lines | Quoted newlines inside CSV cells, comments/footers, blank lines | Use a compliant CSV parser and report logical record counts |
| Literal text `NULL` stored instead of SQL NULL | Missing token/placeholder convention | Use supported configuration or staging with explicit mapping |
| Literal string `NULL` lost | Placeholder collides with real data | Choose a non-colliding/escaped token or staging |
| Blank cells turn into 0 or false unexpectedly | ETL/parser auto-assigns defaults | Define NULL vs. default explicitly and test every cell type |
| Leading zeros stripped from codes | Exporter or load column used numeric type | Declare codes as STRING from source through database |
| Wrong decimals or numeric overflow | Different locale, grouping separators, mismatched precision/scale | Standardize decimals, validate range/scale, use DECIMAL types |
| Swapped month/day or shifted times | Non-ISO format, inconsistent timezone/driver/NLS | Use ISO format, separate DATE/TIMESTAMP, lock timezone |
| Duplicate key on second load | Same file reused under another changeset or missing upsert policy | Check history, existing data, and insert vs. update intent |
| Works locally, CI cannot find file | CSV excluded from package or path depends on working directory | Inspect build artifact and `relativeToChangelogFile` |
| Import succeeds yet data is wrong | Relied only on status/changelog without value verification | Check Unicode/NULL/decimal samples, row counts, and constraints |

When failures happen, preserve the source file and necessary logs for root-cause analysis, while **never logging secrets or unnecessary personal data**. If bad data was already written, plan remediation via a new corrective changeset or audited data-fix tool; never hand-edit `DATABASECHANGELOG` to make history "look right."

## 13. Real-World Scenario: Importing a Multilingual Customer List

A system is migrating from monthly business-exported CSVs into a new reference table. The CSV has 120,000 rows, uses `;`, contains Vietnamese names, notes occasionally include `;` and newlines, customer codes may have leading zeros, and monetary amounts reflect mixed locales.

If the team immediately uses `loadData` with defaults, risks include: corrupted Vietnamese accents, shifted columns when notes contain delimiters, stripped leading zeros on codes, wrong monetary values, inconsistent literal `NULL` handling, and duplicate-key rows. A controlled approach:

1. **Lock the data contract:** standardize on UTF-8 charset, CSV with header, `;` separator, `"` quote character, dot decimals with no thousand separators, and ISO dates.
2. **Standardize NULLs:** e.g., use `__DB_NULL__` only after confirming it cannot collide with valid data; test blank/quoted-empty/NULL cases separately.
3. **Full-file preflight:** check encoding and BOM, logical record field counts, headers, row counts, duplicate IDs, and invalid numerics/dates/booleans.
4. **Use staging:** ingest source fields as STRING, tag with `batch_id`, emit row/column error reports, and keep the source file immutable.
5. **Controlled transformation:** convert strings to decimal/date/boolean and NULL in DBMS-appropriate SQL/ETL; apply Unicode normalization if required by contract.
6. **Verify data:** compare source–staging–target counts; read back Vietnamese strings, zero-padded codes, boundary amounts, and empty/NULL notes.
7. **Release changes:** use versioned changesets/data artifacts; archive source checksums and reconciliation results in the pipeline; test rollback/upsert before production.
8. **Post-load monitoring:** verify `DATABASECHANGELOG`, live row counts, foreign keys, NULL ratios, and business queries.

At 120,000 rows, choosing direct load versus staging depends on source quality, DBMS, and rollback needs; row count alone is not a rigid cutoff. What matters is that the pipeline can explain **which values were transformed, under which rules, and in which version**.

## 14. Pre-Merge Checklist for Data-Loading Migrations

- [ ] Confirmed CSV source, data owner, purpose, row count, and data release version.
- [ ] Verified encoding and BOM policy; Vietnamese text reads back intact.
- [ ] Declared and edge-case tested `separator`, `quotchar`, quote escaping, newlines, and headers.
- [ ] Every column has an explicit mapping: header → DB name → input type → SQL type → nullability.
- [ ] Distinguished blank cells, empty strings, whitespace, literal `NULL`, SQL NULL, `0`, and `false`.
- [ ] Tested NULL tokens or `nullPlaceholder` on the exact Liquibase version, avoiding real-data collisions.
- [ ] Preserved leading zeros on identifiers; validated decimal/range/scale for numerics; confirmed boolean and date rules.
- [ ] Decided which datasets load directly vs. require staging and validation.
- [ ] Defined policies for invalid rows, duplicate keys, upserts, idempotency, and batch reloads.
- [ ] Bundled CSV/changelog in the same release artifact or versioned explicitly, never silently edited post-deploy.
- [ ] Verified `loadData`/`loadUpdateData` and all options on the real Liquibase/DBMS version.
- [ ] Prepared rollback or forward-fix with explicit key scope that will not delete application data.
- [ ] Executed `validate`, `status --verbose`, `update-sql`, and a test load on a representative database.
- [ ] Verified live post-load data: Unicode, amounts, dates/times, NULLs, row counts, and constraints.
- [ ] Confirmed Spring Boot/CI/CD packages files at exact paths and uses reviewed changelogs, databases, filters, and resources.

**Conclusion:** `loadData` success is not just about changeset syntax. A reliable data migration requires **deterministic encoding, unambiguous CSV dialects, explicit NULL policies, verified type mappings, and post-write reconciliation evidence**. Combining these practices with changelogs, changesets, preconditions, checksums, `DATABASECHANGELOG`, rollbacks, and CI/CD enables `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` to manage data changes reproducibly, verifiably, and recoverably across every environment.
