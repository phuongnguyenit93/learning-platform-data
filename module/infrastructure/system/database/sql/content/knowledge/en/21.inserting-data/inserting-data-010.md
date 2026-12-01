# Bulk Data Loading, Encoding, and DBMS Tool Formats

When adding a few rows, we normally use `INSERT INTO ... VALUES (...)`. Yet when importing **hundreds of thousands or millions of rows** from CSV, TSV, external system exports, cloud object storage, or data extracts, sending individual `INSERT` statements incurs heavy server round-trips and makes error management difficult. Database management systems provide **bulk import/load tools** to ingest data efficiently, each with its own rules for **character encoding, field delimiters, quoting, `NULL` values, data types, permissions, and error handling**.

For example, a file containing:

```csv
order_id,customer_name,amount,note
WEB-001,"Tran, Binh",125000.50,"Customer said ""deliver early"""
```

cannot be parsed correctly by naively calling `SPLIT` on commas: `"Tran, Binh"` contains a comma **inside a quoted field**, and the note uses doubled quotes `""` to represent a literal `"`. Choosing the wrong encoding turns accented names into garbled text. Mapping `NULL` or dates incorrectly lets data load without error while corrupting its meaning.

This lesson belongs to **Database SQL → Inserting Data**. We will distinguish SQL inserts from DBMS bulk utilities; walk through a self-contained PostgreSQL pipeline using `COPY`; compare `\copy`, MySQL `LOAD DATA`, SQL Server `BULK INSERT`/`bcp`, Oracle SQL*Loader, SQLite `.import`, and cloud warehouse tools; and design a safe pipeline: **define the data contract → stage raw rows → validate and cast → write target tables → reconcile and operate**.

> **Core principle:** bulk loading is not merely pushing bytes into a table. To keep data trustworthy, you must ensure **right rows, right columns, right characters, right types, right semantics, and safe controlled reloads**.

## 1. When Should You Use Bulk Data Loading?

Common scenarios:

- Loading customer records from a CRM CSV export.
- Importing historical transactions during a system migration.
- Syncing daily partner product catalogs.
- Ingesting batch price lists, inventory snapshots, or orders.
- Loading analytics datasets into a data warehouse from object storage.
- Restoring a table from a governed data export.

Common methods:

| Method | Best Suited For | Caveats |
| --- | --- | --- |
| Single `INSERT` per row | Small transactional writes, per-row logic | Too many round-trips for millions of rows |
| Multi-row `INSERT` | Medium batches generated in-app | Parameter/statement-length limits, batch sizing |
| Prepared statement + batch API | App processes records individually, sends in batches | Batch failure handling, transactions, retries |
| Bulk load tools (`COPY`, `LOAD DATA`, `BULK INSERT`, ...) | Large files, stable format, throughput matters | Must align encoding, CSV dialect, file access permissions |
| Import to staging then `INSERT ... SELECT`/`MERGE` | Untrusted external feeds needing validation and dedup | Adds intermediate step and explicit error policy |
| ETL/ELT/connector tools | Continuous feeds, multiple sources, scheduling & monitoring | Must understand underlying load mechanics and idempotency |

**Bulk loading is not right for every problem.** If an app writes a few orders per second needing fine-grained transaction control, normal prepared `INSERT`s fit better. Bulk loading shines when data already arrives as **a batch dataset**.

### 1.1. Import vs. Backup/Restore

**CSV** files describe rows and columns, yet omit primary keys, indexes, triggers, grants, sequences, custom types, schema logic, and metadata. Dedicated **backup/restore** tools such as PostgreSQL `pg_dump`/`pg_restore`, MySQL dump, or Oracle Data Pump solve a different problem: restoring DBMS objects and data in native formats.

Never treat CSV as a complete database backup. Conversely, never try to feed a partner's CSV into an Oracle binary dump restore tool without appropriate conversion.

## 2. Define the Data Import Contract Upfront

Before picking a load command, write down an **import contract**:

| Property | Illustrative Example | Why It Matters |
| --- | --- | --- |
| Source and version | `partner_orders_v2` | Identifies supplier schema and rules |
| File format | CSV, TSV, JSON Lines | Each format requires a different parser |
| Encoding | UTF-8 | Preserves accented characters, emoji, special symbols |
| BOM | No BOM or explicit UTF-8 BOM handling | BOM can leak into the first column name/value |
| Line endings | LF (`\n`) or CRLF (`\r\n`) | Prevents stray `\r` characters or merged rows |
| Field delimiter | Comma `,` | Distinguishes commas inside field values |
| Quote / escape | Quote `"`, doubled `""` | Preserves embedded commas and newlines |
| Header | Single row of column names | Clarifies skipping vs. name verification |
| `NULL` | Unquoted `__NULL__` marker | Distinguishes missing values from empty strings |
| Date format | `YYYY-MM-DD` | Prevents swapping month and day |
| Timestamp and time zone | ISO 8601 with `+07:00` offset | Prevents shifting timestamps |
| Money amounts | `123456.78`, decimal dot | Avoids thousands commas when comma is delimiter |
| Business key | `(source_system, source_order_id)` | Deduplication and safe reloads |
| Validation checks | `NOT NULL`, range, status, FK | Keeps bad data out of main tables |
| Error policy | Halt batch or quarantine bad rows | Enables root-cause reconciliation |
| Reload policy | Upsert, skip, or partition replace | Re-runs do not double-count |

Matching column names is not enough. `amount` might be **single units** in source A yet **thousands** in source B; `created_at` might be UTC in source A and local time (`+07:00`) in source B. Standardize **units and semantics**, not just syntax.

### 2.1. Row Granularity

Does one line in the file represent **an order**, **an order line item**, or **a status change event**? If a file can carry multiple versions of the same order, order ID cannot be assumed unique within the file. For each feed, define:

1. At what scope does the ID identify a row or entity?
2. Are two rows with the same ID an error, two valid versions, or two distinct events?
3. On reload, keep old state, update to newer state, or append history?
4. Do you also need tenant, source, effective date, or version columns in the key?

Never delegate these decisions to `COPY` or `LOAD DATA`: bulk loaders simply **read and write rows**—they do not infer business rules.

## 3. Encoding: Accurate Data Starts with Accurate Bytes

**Encoding** defines how characters map to bytes. UTF-8 is the standard choice for multilingual data exchange: it represents Vietnamese, Japanese, emoji, and diverse scripts in one file.

For example, the string:

```text
Nguyễn Ánh – Đơn hàng số 01
```

can be saved as UTF-8. If a program reads those UTF-8 bytes as another code page like Windows-1252, Vietnamese characters turn into unreadable gibberish (*mojibake*). Once mis-decoded bytes get **re-saved** in a new format, fixing them is rarely as simple as changing the file encoding header.

### 3.1. Three Encoding Layers

```text
Source file on disk
   --(file encoding)-->
Client / import tool / parser
   --(client-server encoding/protocol)-->
Database / storage column
```

Depending on tooling, transport or compression layers may sit in between. Verify:

- Are the raw file bytes genuinely UTF-8?
- Was the import tool configured with the exact source encoding?
- What encoding does the client–server connection use?
- Does the database character set support all characters being stored?
- Did any intermediate step silently replace unrepresentable characters with `?` or ``?

**Declaring `UTF8` on an already corrupted file does not repair the file.** Verify true encoding or transcode cleanly beforehand while keeping the original file for auditing.

### 3.2. UTF-8 BOM and the First Column Name

UTF-8 files may start with three bytes `EF BB BF`, known as a **BOM**. Some tools strip it automatically; others do not. When a parser fails to strip the BOM, a first header thought to be `order_id` actually starts with an invisible character.

**Never assume every tool strips BOMs automatically.** Test sample BOM files against your exact target tool and version, or normalize inputs to BOM-free UTF-8 per contract. Strip BOMs at the byte level or via encoding-aware libraries—never via careless string slicing that could delete valid characters.

### 3.3. Diacritics and Unicode Normalization

Two visually identical strings can use different Unicode representations—precomposed characters vs. base characters plus combining marks. That affects:

- Equality comparisons, deduplication, and key matching;
- String byte/character length limits;
- Search, sorting, and collation.

If identifiers or text matching require a canonical form (such as NFC), add an **explicit normalization step** and test its effect on keys. Never assume changing collation or encoding unifies all equivalent Unicode forms automatically.

### 3.4. Do Not Confuse Encoding with Collation

Encoding governs **how characters are stored/read as bytes**; collation governs **comparison and sorting rules** in specific contexts. A completely valid UTF-8 file can still compare names or IDs differently across two databases with different collations. They are separate concerns.

## 4. CSV Is More Than “Columns Separated by Commas”

In CSV, a single field can hold delimiters, quotes, or newlines. The parser must know:

- **Delimiter**: field separator, usually `,`; some files use `;` or tabs.
- **Quote**: character enclosing a field, usually `"`.
- **Escape**: how embedded quotes or special characters are represented.
- **Record separator**: newline sequence ending a record outside quotes.
- **Header**: whether the first line contains column names rather than data.
- **NULL marker**: how SQL `NULL` is encoded.

Example standard CSV using doubled quotes:

```csv
id,name,note
1,"Tran, Binh","Customer said ""deliver at 8am"""
2,An,"Multi-line note:
confirmed with customer"
```

In row 1:

- The name field is `Tran, Binh`, **not two columns**.
- The note field preserves literal quotes around the phrase.

In row 2, `note` contains a **quoted newline**, so one logical CSV record spans **two physical lines in the file**.

### 4.1. Physical Line Count Does Not Equal Record Count

Because CSV fields can contain embedded newlines, `wc -l` or counting `\n` bytes does not reliably equal the data row count. Files may also have headers or blank lines. For accurate reconciliation, parse with a compliant CSV parser, count **parsed records**, and compare against staged row counts.

### 4.2. Commas, Semicolons, and Spreadsheet Exports

Spreadsheet software in some locales exports CSVs using `;`, especially where commas serve as decimal separators. Never infer delimiters from a `.csv` extension alone. Example:

```text
id;name;amount
1;"Tran, Binh";125000,50
```

Here the delimiter is `;`, and `125000,50` uses a decimal comma. If the target requires dot-decimal `NUMERIC`, perform **controlled normalization** in staging—never blindly replace every comma with a dot, as commas appear inside text fields too.

### 4.3. `NULL`, Empty Strings, and Markers

Three distinct source states:

| Source Representation | Intended Meaning | What to Verify |
| --- | --- | --- |
| Nothing between two delimiters | Empty string or `NULL` | Parser configuration |
| `""` | Quoted empty string | Tool's quoting and `NULL` rules |
| `__NULL__` | Explicit `NULL` marker | Could this marker appear as real text? |

In PostgreSQL CSV mode, you can configure:

```sql
NULL '__NULL__'
```

so an **unquoted** value matching `__NULL__` is parsed as SQL `NULL`. If real data ever needs the literal text `__NULL__`, quote it per PostgreSQL CSV rules to distinguish it. Avoid markers likely to collide with valid text unless quoting/escaping rules disambiguate them clearly.

## 5. PostgreSQL Hands-On: Loading Raw Data into Staging

To run this example **without external files**, we use `COPY ... FROM STDIN` inside a `psql` session, streaming CSV records right below the SQL command. This works cleanly in `.sql` scripts run via `psql -f ...`; SQL GUI clients often require their own import streams and may not understand `psql`'s `\.` terminator.

### 5.1. Create an All-TEXT Staging Table

```sql
CREATE TEMP TABLE demo_bulk_raw (
    source_order_id TEXT,
    customer_name TEXT,
    order_day_text TEXT,
    amount_text TEXT,
    note_text TEXT
);
```

**Why use `TEXT` in staging?** This temp table preserves incoming values closely so we can inspect malformed amounts without letting one bad number crash the entire `NUMERIC` load. Afterward we classify valid rows vs. rows requiring remediation.

`TEXT` staging does not bypass CSV syntax entirely: missing columns, unclosed quotes, or invalid byte sequences still make the **CSV parser** fail before inserting staging rows.

### 5.2. Load Data via STDIN

Run the entire snippet **inside `psql`**; `\.` marks end-of-data for `COPY` in `psql`'s input protocol, not a CSV record:

```sql
COPY demo_bulk_raw (
    source_order_id,
    customer_name,
    order_day_text,
    amount_text,
    note_text
)
FROM STDIN
WITH (
    FORMAT csv,
    HEADER true,
    DELIMITER ',',
    QUOTE '"',
    ESCAPE '"',
    NULL '__NULL__',
    ENCODING 'UTF8'
);
source_order_id,customer_name,order_day_text,amount_text,note_text
WEB-001,Nguyen An,2026-10-05,125000.50,"Deliver before 18:00, call back"
WEB-002,"Tran, Binh",2026-10-05,0,""
WEB-003,Le Chi,2026-10-06,45000.00,__NULL__
WEB-004,Pham Dung,2026-10-06,invalid_amount,Check data
WEB-005,Mai Em,2026-10-07,120000.00,"Note with ""quotes"""
\.
```

Characteristics of the five rows:

1. `WEB-001` has a quoted comma inside `note_text`.
2. `WEB-002` has an embedded comma in `"Tran, Binh"`; `note_text = ''` (empty string) from `""`.
3. `WEB-003` has `note_text = NULL` via the unquoted `__NULL__` marker.
4. `WEB-004` has an **invalid** amount: `invalid_amount`; staging as `TEXT` keeps it for inspection.
5. `WEB-005` preserves literal quotes in the note via `""`.

Staging row count:

```sql
SELECT COUNT(*) AS raw_rows
FROM demo_bulk_raw;
-- 5
```

Inspect special fields:

```sql
SELECT
    source_order_id,
    customer_name,
    amount_text,
    note_text,
    note_text IS NULL AS note_is_null
FROM demo_bulk_raw
ORDER BY source_order_id;
```

In `WEB-002`, `note_text` is an empty string (**not `NULL`**); in `WEB-003`, `note_text` is `NULL`. Some GUI grids render both identically, so checking `IS NULL` makes the difference clear.

### 5.3. What COPY Did and Did Not Do

`COPY` parsed the CSV per delimiter/quote/`NULL` rules and created **5 `TEXT` rows**. It **has not yet decided**:

- Whether `invalid_amount` is a valid money value.
- Whether `source_order_id` duplicates a prior batch.
- Whether a date exists on the calendar.
- What status applies when the file omits status.
- Whether an existing order in the target table should be overwritten.

That is why **a successful bulk load does not mean business-ready data**.

## 6. How Does COPY FROM File Differ from \copy?

PostgreSQL has two frequently confused commands:

```sql
COPY target_table FROM '/path/on/server/data.csv'
WITH (FORMAT csv, HEADER true);
```

and **`psql`**'s meta-command:

```text
\copy target_table FROM './data.csv' WITH (FORMAT csv, HEADER true)
```

| Aspect | SQL `COPY FROM 'file'` | psql `\copy ... FROM 'file'` |
| --- | --- | --- |
| Who opens the file? | **PostgreSQL server process** | **`psql`/client process** |
| Where is the path resolved? | Filesystem visible to the server | Filesystem where `psql` runs |
| File permissions | OS permissions of server account + SQL privileges | File read permission of `psql` user; DB `INSERT`/`COPY` privileges |
| Special PostgreSQL roles | Server-side file access restricted to privileged roles | No server-side file privilege needed; client streams rows |
| Use from application drivers | `COPY` is SQL, though `STDIN` requires driver streaming APIs | `\copy` is **not SQL**—only a `psql` command |
| Common pitfall | Passing a local laptop path as a server path | Running `psql` inside a container that lacks the file |

### 6.1. Example of \copy from the Machine Running psql

Assuming a properly structured CSV exists:

```text
\copy demo_bulk_raw (source_order_id, customer_name, order_day_text, amount_text, note_text) FROM './orders.csv' WITH (FORMAT csv, HEADER true, NULL '__NULL__', ENCODING 'UTF8')
```

`\copy` runs inside **`psql`**; it will not run as plain SQL through an application driver. GUI tools provide their own import wizards rather than `psql` backslash commands.

### 6.2. Permissions for Server-Side COPY

`COPY FROM '/var/lib/postgresql/import/orders.csv'` requires the file to exist **where the database server can read it**, with OS permissions for the server process. PostgreSQL further restricts server-side file access to appropriate privileged roles (such as server-file-read roles or superusers) due to host filesystem security risks.

Never grant broad server file permissions to ordinary application users just to load CSVs. For users and apps, `\copy` or **`COPY FROM STDIN`** via client streaming APIs offers far safer privilege boundaries.

### 6.3. Never Use COPY FROM PROGRAM Arbitrarily

PostgreSQL allows executing host commands on the **database server** under special `COPY` modes restricted to privileged administrators. That is a high-security surface: never build file-upload features by interpolating user input into `COPY FROM PROGRAM`. For external feeds, use restricted upload/streaming endpoints with upfront validation.

## 7. Loading from Files: Choosing Delimiter, Header, and Format

Typical `COPY` syntax:

```sql
COPY demo_bulk_raw (
    source_order_id,
    customer_name,
    order_day_text,
    amount_text,
    note_text
)
FROM '/var/lib/postgresql/import/orders.csv'
WITH (
    FORMAT csv,
    HEADER true,
    DELIMITER ',',
    QUOTE '"',
    ESCAPE '"',
    NULL '__NULL__',
    ENCODING 'UTF8'
);
```

The path above is **purely illustrative for a PostgreSQL server hosting that file**; it will fail if the server lacks the file or permissions. In real deployments, match paths and permissions to your infrastructure.

### 7.1. HEADER Does Not Automatically Match Column Names

Under standard `HEADER true`, the loader **skips the header row** while reading data; do not assume it maps columns by header name or verifies column order. Data loads strictly by **positional column list**. If a vendor swaps `amount` and `order_day` while both are `TEXT` in staging, the load succeeds with swapped semantics.

Some engines/versions offer header-matching options; verify exact support in your DBMS/version. For critical pipelines, **validate header names and order against the input contract before loading**.

### 7.2. Delimiter Must Match the File

For tab-delimited TSV files, PostgreSQL can use:

```sql
COPY demo_bulk_raw
FROM '/var/lib/postgresql/import/orders.tsv'
WITH (
    FORMAT csv,
    HEADER true,
    DELIMITER E'\t',
    QUOTE '"',
    ENCODING 'UTF8'
);
```

This uses the **CSV parser with tab as delimiter**, supporting quoted fields. It differs from PostgreSQL's `FORMAT text`, which uses **backslash escaping and `\N` `NULL` conventions**. Never equate “tab-separated file” with “must use `COPY FORMAT text`”; verify exact file syntax.

### 7.3. CSV and TSV Can Still Contain Embedded Newlines

A quoted note field can include literal newlines. A dialect-compliant CSV parser treats it as **one field** inside one record, not a new record. A preprocessor doing `split('\n')` then `split(',')` corrupts those records. When preprocessing, use a proper CSV library configured with the exact delimiter, quote, and encoding.

### 7.4. Avoid Auto-Detecting Delimiters When Correctness Matters

Guessing among `,`, `;`, and `\t` from a few sample lines fails if text fields contain those characters. For production feeds, **configure formats explicitly per source and schema version**, track format updates formally, and reject non-conforming files rather than mixing dialects.

## 8. Validating Staging Before Moving to the Target Table

The raw table lets us **inspect and classify invalid rows**. Suppose amounts must be non-negative with up to 12 integer digits and up to 2 decimal places:

```sql
SELECT
    source_order_id,
    amount_text
FROM demo_bulk_raw
WHERE amount_text IS NULL
   OR amount_text !~ '^[0-9]{1,12}(\.[0-9]{1,2})?$'
ORDER BY source_order_id;
```

This catches `WEB-004` with `invalid_amount`. This regex is a **sample numeric format rule**, not a universal international currency parser: it disallows negative signs, thousands separators, scientific notation, and more than two decimal places. Adjust rules whenever your source permits them.

### 8.1. Do Not Just “Try CAST and Hope for NULL”

In PostgreSQL:

```sql
SELECT 'invalid_amount'::NUMERIC;
```

**throws an error**, not `NULL`. If `INSERT INTO target SELECT amount_text::NUMERIC FROM staging` hits that row, the statement fails. Some DBMSs offer **`TRY_CAST`/`SAFE_CAST`**, yet PostgreSQL does not provide that built-in function across all versions.

Therefore, usually:

1. Validate format patterns upfront.
2. Quarantine invalid records prior to casting.
3. Cast only verified rows; for dates/times, validate **calendar validity**, not just digit shape.
4. Preserve original rejected rows alongside error codes and batch IDs.

### 8.2. Standardize Dates on ISO 8601

`2026-10-05` is unambiguous compared to `05/10/26` or `10/05/26` across locales. Still, regex:

```sql
order_day_text ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
```

only checks **character pattern**, not real calendar existence: `2026-02-30` matches the regex yet is an invalid date. At scale, use a safe date validator/parser in the app/ETL layer or exception-safe function before casting—never assume regex guarantees `DATE` casting succeeds.

### 8.3. Blank Keys, Whitespace, and Duplicate Records

```sql
SELECT source_order_id, COUNT(*) AS occurrences
FROM demo_bulk_raw
GROUP BY source_order_id
HAVING COUNT(*) > 1;
```

If an ID appears multiple times in one batch, clarify:

- Are duplicate deliveries meant to be skipped?
- Are they multiple versions of one order needing the latest?
- Is the ID only unique within a tenant/source?
- Is it an append-only event log that should not collapse?

Never run full-row `DISTINCT` to fix ID collisions. Two versions of the same ID with different amounts are **not identical rows**, while two legitimate distinct transactions with equal amounts **must not be collapsed**.

## 9. Writing to a Typed and Constrained Target Table

Create the typed target temp table:

```sql
CREATE TEMP TABLE demo_bulk_orders (
    source_order_id TEXT PRIMARY KEY,
    customer_name TEXT NOT NULL,
    order_day DATE NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount >= 0),
    note TEXT
);
```

How it differs from staging:

- `source_order_id` is the primary key.
- `order_day` is `DATE`, not arbitrary text.
- `amount` is `NUMERIC(14,2)`, not `TEXT`.
- `customer_name` and `amount` cannot be `NULL`.

### 9.1. Routing Invalid Records to a Rejects Table

In our lab, create a simple rejects table from bad rows:

```sql
CREATE TEMP TABLE demo_bulk_rejects AS
SELECT
    source_order_id,
    customer_name,
    order_day_text,
    amount_text,
    note_text,
    'INVALID_AMOUNT'::TEXT AS reason
FROM demo_bulk_raw
WHERE amount_text IS NULL
   OR amount_text !~ '^[0-9]{1,12}(\.[0-9]{1,2})?$';
```

This captures `WEB-004`. Real pipelines include `batch_id`, `source_filename`, `source_record_number` (when supplied by the parser), `ingested_at`, `error_code`, `error_details`, and raw fields or source references. Never discard rejected rows without a remediation or vendor-feedback workflow.

### 9.2. Loading the Four Valid Sample Rows

In the **exact sample dataset** from Section 5, all `order_day_text` values are valid ISO dates and `customer_name` is non-null. We can write:

```sql
INSERT INTO demo_bulk_orders (
    source_order_id,
    customer_name,
    order_day,
    amount,
    note
)
SELECT
    source_order_id,
    customer_name,
    order_day_text::DATE,
    amount_text::NUMERIC(14, 2),
    note_text
FROM demo_bulk_raw
WHERE source_order_id IS NOT NULL
  AND BTRIM(source_order_id) <> ''
  AND customer_name IS NOT NULL
  AND BTRIM(customer_name) <> ''
  AND order_day_text IS NOT NULL
  AND order_day_text ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
  AND amount_text IS NOT NULL
  AND amount_text ~ '^[0-9]{1,12}(\.[0-9]{1,2})?$'
ON CONFLICT (source_order_id) DO NOTHING;
```

On the sample data, **4 valid rows** insert; `WEB-004` is excluded. `ON CONFLICT ... DO NOTHING` illustrates an **ignore existing keys on reload** policy—which is not automatically right for every business.

Verify:

```sql
SELECT COUNT(*) AS accepted_rows
FROM demo_bulk_orders;
-- 4

SELECT COUNT(*) AS rejected_rows
FROM demo_bulk_rejects;
-- 1

SELECT source_order_id, customer_name, order_day, amount, note
FROM demo_bulk_orders
ORDER BY source_order_id;
```

**Intentional limitation of this example:** the date regex does not verify calendar validity; production data needs safe date validation before casting. Also, the rejects table above only catches amount errors; production pipelines must classify **all failure modes**, including blank IDs, bad dates, duplicate keys, and FK errors. Declare a batch “fully reconciled” only when every source row has a clear final disposition.

### 9.3. `ON CONFLICT DO NOTHING` Is Not a Universal Duplicate Fix

If a file updates the amount of an existing order, `DO NOTHING` preserves the old value and **drops the update**. When updates are intended, use `ON CONFLICT ... DO UPDATE`, provided you:

- Define which record wins (version, `updated_at`, authoritative source).
- Prevent older files from overwriting newer data.
- Deduplicate multiple rows per key within the same batch prior to upserting.
- Audit changed values.

For immutable ledgers, you generally **never overwrite historical amounts in place**—you record adjusting entries instead. SQL may allow `UPDATE`, yet accounting rules forbid it.

## 10. Row-Count Reconciliation: Source, Staged, Accepted, Rejected

A reliable ingestion system must answer:

```text
How many records were in the file?
        |
        v
How many records did the parser load into staging?
        |
        +-- How many were valid?
        +-- How many were rejected?
        +-- How many were skipped as existing duplicates?
        +-- How many were updated / replaced?
```

For our sample dataset:

| Metric | Value | Meaning |
| --- | ---: | --- |
| CSV records (excluding header) | 5 | Records sent by source |
| Staging rows | 5 | CSV parser loaded all rows |
| Amount error rows | 1 | `WEB-004` |
| Accepted rows on first load | 4 | After validation and casting |
| Target table rows after first load | 4 | No pre-existing data |

If you re-run `INSERT ... ON CONFLICT DO NOTHING`, the target table **still has 4 rows** rather than 8, while **newly inserted rows** on the replay is 0. Therefore, **total target row count** and **rows inserted by this batch** are distinct metrics.

### 10.1. Batch IDs and Traceability

In production, maintain a batch tracking table like:

```text
import_batches:
  batch_id
  source_system
  source_filename
  file_checksum
  file_size_bytes
  format_version
  received_at
  started_at
  finished_at
  source_record_count
  staged_record_count
  accepted_count
  rejected_count
  skipped_duplicate_count
  status
  error_details
```

This is a conceptual model—column names are not rigid. Checksums detect **byte-identical files**, yet two byte-different files can carry overlapping transactions, and a byte-identical file still requires an explicit replay policy. Hence, checksums **never replace business keys**.

### 10.2. Never Ignore Warnings

Some bulk tools offer modes to **skip bad rows and continue**. Reading only “load succeeded” blinds operators to 2% silently dropped rows. Track **error counts and acceptance thresholds**, log rejection reasons, and decide when to abort the entire batch.

## 11. Transactions, Batches, and Reloadability

A bulk job can encounter:

- Mid-file CSV syntax errors;
- Type or constraint violations;
- Dropped connections;
- Disk-space exhaustion;
- Deadlocks or lock contention;
- Errors during staging-to-target promotion.

Define explicit **transaction boundaries** and **retry policies**.

### 11.1. PostgreSQL COPY Inside a Transaction

Conceptual pattern:

```sql
BEGIN;

-- 1. Load staging via COPY FROM STDIN or appropriate mechanism.
-- 2. Record rejects and check error thresholds.
-- 3. INSERT/UPSERT valid rows into target table.
-- 4. Update batch status.

COMMIT;
```

In PostgreSQL, `COPY` participates fully in transactions. If `COPY` or the target write fails, `ROLLBACK` prevents half-applied target states, provided all steps share one transaction and no unguarded external side effects occurred.

Still, across millions of rows, one huge transaction strains WAL, locks, rollback cost, and server resources. Balance **batch atomicity** against chunk size and infrastructure capacity.

### 11.2. Bad Data in PostgreSQL COPY

In standard mode when `COPY`ing directly into `DATE`/`NUMERIC` columns, a single bad row aborts the entire statement. If `COPY` wrote many tuples before failing, rolled-back tuples still occupy temporary physical space until cleaned up by PostgreSQL vacuuming. Therefore:

- Do not treat direct `COPY` into typed target tables as the only option.
- Use **`TEXT` staging** and validate before casting.
- For large batches, monitor error visibility and storage bloat.
- Never assume a “failed `COPY`” consumed zero server resources.

Recent PostgreSQL releases add error-handling options for `COPY`; verify exact behavior and availability against your **server version** rather than mixing newer docs syntax onto older clusters.

### 11.3. Idempotency: Reloads Must Not Multiply Data

An **idempotent** pipeline lets you re-run the exact same batch without unintended changes such as duplicating valid transactions. Strategies include:

- Unique keys with `ON CONFLICT DO NOTHING` when existing records stay immutable.
- `ON CONFLICT DO UPDATE`/`MERGE` for deterministic versioned updates.
- Deleting and reloading a **well-defined partition/scope** inside a transaction for snapshot data.
- Building a new table and swapping pointers cleanly for full-refresh models.

Checking `batch_id` alone to skip previously loaded files is insufficient if **the same transaction arrives inside a different batch**. Keep entity-level business keys and deduplication rules.

## 12. Direct-to-Target vs. Staging-First Imports

| Criterion | Direct to Target Table | Load to Staging Then Promote |
| --- | --- | --- |
| Clean source, stable schema | Simpler | Extra step |
| Untrusted external feed | Type/constraint errors abort load | Captures bad records safely |
| Need per-row error stats | Harder depending on tool | Easy to build reject/audit tables |
| Need dedup, versioning, upsert | Requires multi-step workarounds | Separates raw data from business rules |
| Need format/date/unit normalization | Easy to load wrong meanings | Explicit, testable transformations |
| Maximum raw speed | Fewer steps on clean inputs | Extra I/O, worthwhile for correctness |

**Staging does not have to be a `TEMP TABLE`.** Our lab uses temporary tables for self-containment, whereas production systems often need **persistent staging tables** keyed by `batch_id` with error logs for auditing, async workflows, and failure recovery.

Never let multiple batches write into a shared staging table without `batch_id` isolation—one failing batch would tangle with others.

## 13. MySQL/MariaDB: LOAD DATA INFILE

In MySQL, the standard bulk loader is `LOAD DATA [LOCAL] INFILE`.

**MySQL 8.x** example assuming `stg_orders` has five text columns:

```sql
LOAD DATA LOCAL INFILE '/path/on/client/orders.csv'
INTO TABLE stg_orders
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ','
       OPTIONALLY ENCLOSED BY '"'
       ESCAPED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    source_order_id,
    customer_name,
    order_day_text,
    amount_text,
    note_text
);
```

**This example depends on the file's exact escaping.** Many CSVs use doubled quotes `""`, while MySQL's `ENCLOSED BY` and `ESCAPED BY` options follow specific rules. Test sample files containing embedded commas, quotes, newlines, and `NULL`s before running in production—never assume PostgreSQL and MySQL escaping options behave identically.

### 13.1. LOCAL vs. Non-LOCAL

| Form | Who Reads the File? | Notes |
| --- | --- | --- |
| `LOAD DATA INFILE '...'` | MySQL server | Subject to server file permissions, `secure_file_priv`, and privileges |
| `LOAD DATA LOCAL INFILE '...'` | Client opens file and streams to server | Requires `LOCAL` enabled on both client and server; security risk if left wide open |

`LOCAL INFILE` carries security implications. Never enable `local_infile` globally in production just for one file if security policy prohibits it; check driver support, TLS, configuration, and permissions.

### 13.2. Pay Close Attention to Encoding in LOAD DATA

MySQL uses:

```sql
CHARACTER SET utf8mb4
```

to specify the input file's encoding. Do not treat `SET NAMES utf8mb4` as a full substitute for declaring the file encoding in `LOAD DATA`. `utf8mb4` is required for full Unicode (including 4-byte characters) in MySQL setups, as legacy `utf8` has different historical meaning depending on version.

### 13.3. Windows Line Endings

Windows files typically use `CRLF` (`\r\n`). If you specify:

```sql
LINES TERMINATED BY '\n'
```

and the tool does not strip `\r` as expected, the last column ends up containing trailing carriage returns. For consistent CRLF files, consider:

```sql
LINES TERMINATED BY '\r\n'
```

and test against real sample files. For CSVs with **quoted embedded newlines**, ensure the parser honors quote rules rather than splitting lines with naive scripts.

### 13.4. Transforming via User Variables When Needed

MySQL allows loading fields into user variables and transforming them in `SET`, for example:

```sql
LOAD DATA LOCAL INFILE '/path/on/client/orders.csv'
INTO TABLE stg_orders
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ','
       OPTIONALLY ENCLOSED BY '"'
       ESCAPED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(@source_id, @customer_name, @order_day, @amount, @note)
SET
    source_order_id = @source_id,
    customer_name = @customer_name,
    order_day_text = @order_day,
    amount_text = @amount,
    note_text = @note;
```

This snippet illustrates text-field mapping; add normalization expressions as needed. For complex dates/amounts, staging catches bad records instead of relying on silent coercions inside `LOAD DATA`.

**Note:** MariaDB evolves independently from MySQL and may differ in syntax and version behavior. Always check your actual engine and release.

## 14. SQL Server: BULK INSERT, bcp, and OPENROWSET(BULK)

Common tools in Microsoft SQL Server include:

- `BULK INSERT`: T-SQL statement loading files accessible to the **server/instance**.
- `bcp`: client-side CLI utility performing bulk copies between files and SQL Server.
- `OPENROWSET(BULK ...)`: bulk file querying in supported configurations.
- Integration platforms such as SSIS, Azure Data Factory, or ETL services.

### 14.1. BULK INSERT for CSV

SQL Server 2017+ pattern where `FORMAT='CSV'` is supported:

```sql
BULK INSERT dbo.import_orders_stage
FROM 'C:\imports\orders.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDTERMINATOR = ',',
    FIELDQUOTE = '"',
    ROWTERMINATOR = '0x0a',
    CODEPAGE = '65001',
    TABLOCK
);
```

This is a **template**: `dbo.import_orders_stage` must have matching columns, and SQL Server must access the path from the **instance's host/storage**. For CRLF files, configure the matching row terminator and test against real files, as LF/CRLF and escaping behavior vary across versions and platforms.

Options explained:

| Option | Purpose |
| --- | --- |
| `FORMAT = 'CSV'` | Uses the CSV parser on supporting versions |
| `FIRSTROW = 2` | Starts reading at line 2, typically skipping the header |
| `FIELDTERMINATOR = ','` | Comma field separator |
| `FIELDQUOTE = '"'` | CSV quote character |
| `ROWTERMINATOR = '0x0a'` | LF line ending in hex |
| `CODEPAGE = '65001'` | UTF-8 code page 65001 where supported |
| `TABLOCK` | Affects table locking and bulk throughput; consider concurrency impact |

Never assume every SQL Server edition (Windows/Linux/Azure SQL) supports identical CSV options or UTF-8 behavior. Check paths, permissions, and supported loaders for your target environment.

### 14.2. Client-Side bcp Utility

Conceptual example:

```text
bcp MyDatabase.dbo.import_orders_stage in orders.csv -S server_name -T -c -C 65001 -t, -r 0x0a -F 2
```

This is **`bcp` CLI syntax**, not T-SQL. Key flags:

- `in`: load from file into table.
- `-S`: target SQL Server.
- `-T`: trusted/integrated authentication where supported.
- `-c`: character mode.
- `-C 65001`: UTF-8 code page where supported.
- `-t,`: comma delimiter; `-r 0x0a`: row terminator.
- `-F 2`: start from the second data row.

**Important:** `-t,` in `bcp` character mode **does not automatically act as a quote-aware CSV parser** in every setup. For files containing `"Tran, Binh"` or quoted newlines, use a true CSV-aware loader/format or preprocess into staging with a real CSV parser. This is a major gap between **character-delimited bulk copy** and a **full CSV parser**.

### 14.3. Promoting from Staging to Typed Tables in SQL Server

SQL Server provides `TRY_CONVERT`/`TRY_CAST` for controlled type conversion:

```sql
SELECT
    source_order_id,
    TRY_CONVERT(date, order_day_text, 23) AS parsed_order_day,
    TRY_CONVERT(decimal(14, 2), amount_text) AS parsed_amount
FROM dbo.import_orders_stage;
```

Style `23` parses `yyyy-mm-dd` dates; verify inputs and server version. When `TRY_CONVERT` fails on a permitted cast, it returns `NULL`, though disallowed conversions or structural issues can still error. Never treat a `NULL` returned by `TRY_CONVERT` as an actual source `NULL` without checking the original raw text.

## 15. Oracle Database: SQL*Loader, External Tables, and Data Pump

Oracle offers different tools for different jobs:

- **SQL*Loader (`sqlldr`)**: file-loading utility driven by a **control file**.
- **External table**: exposes an external file as a queryable table via access driver and directory configuration.
- **Data Pump (`expdp`/`impdp`)**: native Oracle object/data export-import suite—not a “generic CSV importer.”

### 15.1. SQL*Loader Control File

Illustrative control file:

```text
LOAD DATA
CHARACTERSET AL32UTF8
INFILE 'orders.csv'
INTO TABLE import_orders_stage
APPEND
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    source_order_id,
    customer_name,
    order_day_text,
    amount_text,
    note_text
)
```

The control file specifies **target table, delimiter, optional enclosure quotes, character set, and trailing null columns**. SQL*Loader offers extensive options for fixed-width fields, direct/conventional paths, date masks, bad/discard files, and logging; configure per Oracle release and file layout.

Here `orders.csv` is purely illustrative. In organizations, follow security policies for paths, accounts, and connections. **Never commit real passwords in docs or Git scripts**—use secure Oracle authentication mechanisms.

### 15.2. Bad Records vs. Discarded Records

SQL*Loader produces log, bad, and discard files per configuration. Distinguish:

- **Bad record**: rejected due to format, conversion, or load errors.
- **Discard record**: skipped because it failed a filter condition defined in the control file (when configured).

Your pipeline must track **which rows were excluded and why**, not just how many succeeded. For financial reconciliation, retain raw source files, logs, and bad/discard records per policy.

### 15.3. External Tables and Data Pump Are Not Interchangeable

External tables let SQL query external files directly and transform data before inserting into target tables; however, directory objects and access parameters are admin-governed configurations, not open to every user.

Data Pump handles Oracle-native schema/data migrations. When your input is a **partner CSV**, SQL*Loader or external tables fit far better than `impdp`.

## 16. SQLite: `.import` Belongs to the CLI, Not SQL

SQLite ships with the `sqlite3` CLI. In a modern **`sqlite3` shell**:

```text
.mode csv
.import --csv --skip 1 orders.csv import_orders_stage
```

These are **`sqlite3` CLI dot-commands**, not SQL sent over a database driver. `--skip 1` skips the header row on supporting versions; older `sqlite3` builds lacking `--skip` require preprocessing or alternate loading.

### 16.1. Data Types in SQLite

SQLite uses flexible type affinity rather than strict static typing in standard tables. `.import` succeeding **does not guarantee** fields turned into exact `DECIMAL`/`DATE` values as your application expects. For monetary values needing exact arithmetic, consider storing integer minor units (e.g., cents) or decimal extensions—never assume `REAL` floating-point is safe for financial reconciliation.

After importing, validate and normalize according to your schema, constraints, and date/time conventions. `.mode csv` governs CLI CSV parsing/output; it does not validate business rules.

### 16.2. DuckDB for Local Analytical Files

DuckDB is handy for querying CSV/Parquet files locally:

```sql
SELECT *
FROM read_csv('orders.csv', header = true);
```

or using `COPY`/`INSERT` per schema and DuckDB version. Querying and casting straight from files is convenient, yet type auto-detection can misclassify **leading-zero codes, currencies, dates, or columns whose edge cases appear late in the file**. For stable pipelines, declare explicit column types rather than relying blindly on auto-inference.

## 17. Cloud Data Warehouses: BigQuery, Snowflake, and Redshift

In cloud warehouses, files normally sit in **object storage** before loading into tables. Loaders operate differently from reading a local disk path.

### 17.1. BigQuery Load Job

Conceptual `bq` CLI example after staging the file in Google Cloud Storage:

```text
bq load --source_format=CSV --skip_leading_rows=1 --field_delimiter=',' --encoding=UTF-8 my_dataset.import_orders_stage gs://my-bucket/import/orders.csv source_order_id:STRING,customer_name:STRING,order_day_text:STRING,amount_text:STRING,note_text:STRING
```

`bq` is a client CLI tool, not SQL `INSERT`. Bucket and dataset names are illustrative—replace with real resources and IAM roles. For CSVs with **quoted embedded newlines**, configure the quoted-newline option explicitly rather than assuming it works by default.

At scale, BigQuery supports load jobs and formats like Parquet/Avro. Schema, error tolerances, partitioning/clustering, and `WRITE_APPEND`/`WRITE_TRUNCATE` modes must be designed per pipeline.

### 17.2. Snowflake COPY INTO

Conceptual Snowflake example:

```sql
COPY INTO import_orders_stage
FROM @orders_stage
FILE_FORMAT = (
    TYPE = CSV
    SKIP_HEADER = 1
    FIELD_DELIMITER = ','
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    ENCODING = 'UTF8'
)
ON_ERROR = 'ABORT_STATEMENT';
```

`@orders_stage` is a pre-configured, authorized Snowflake stage—not an arbitrary local path. Snowflake provides file formats, stages, load history, and error validation modes. Match quotes, `NULL`s, escaping, and newlines in `FILE_FORMAT` to your source contract.

### 17.3. Amazon Redshift COPY

Redshift commonly loads from Amazon S3:

```sql
COPY import_orders_stage
FROM 's3://example-bucket/import/orders.csv'
IAM_ROLE 'arn:aws:iam::123456789012:role/RedshiftLoadRole'
CSV
IGNOREHEADER 1
ENCODING UTF8;
```

Bucket, ARN, and table names are **illustrative values**, not live resources. Configure IAM, region, and CSV options for your Redshift release. Never embed secret access keys in scripts or documentation.

### 17.4. Why Cloud Loads Still Need Staging

Cloud warehouses ingest files extremely fast, yet **fast file-to-table loading never guarantees clean data**. You still face:

- Unannounced upstream schema changes;
- Differing currencies and numeric formats;
- Duplicate IDs across sources;
- Missing rows in a batch;
- Re-uploaded transaction files;
- Late-arriving files or wrong date partitions.

Raw landing tables and validation steps remain essential even when managed cloud load jobs exist.

## 18. Cross-DBMS Tool Comparison Table

| DBMS | Tool / Platform | Where Is the File Read? | Key Things to Check |
| --- | --- | --- | --- |
| PostgreSQL | SQL `COPY FROM` | Server or `STDIN` stream | CSV/TEXT mode, `ENCODING`, server file privileges |
| PostgreSQL | `psql \copy` | Client running `psql` | Client file access, encoding, connection |
| MySQL/MariaDB | `LOAD DATA INFILE` | Server | `secure_file_priv`, privileges, `CHARACTER SET` |
| MySQL/MariaDB | `LOAD DATA LOCAL INFILE` | Client | `LOCAL` setting and security policy |
| SQL Server | `BULK INSERT` | Server / instance-accessible path | CSV parser, code page, terminators, privileges |
| SQL Server | `bcp` | Client | Character-delimited vs. full quote-aware CSV |
| Oracle | SQL*Loader | File accessible to `sqlldr` | Control file, charset, log/bad/discard files |
| Oracle | External table | Authorized directory/source | Access parameters, parser, permissions |
| SQLite | `.import` | Machine running `sqlite3` CLI | CLI version, header skipping, type affinity |
| DuckDB | `read_csv` / `COPY` | DuckDB runtime environment | Type auto-detection, quoting, delimiter |
| BigQuery | Load job / `bq load` | GCS or supported source | Schema, UTF-8, quoted newlines, write mode |
| Snowflake | `COPY INTO` | Stage | File format, role, validation, load history |
| Redshift | `COPY` | S3 or supported source | IAM, CSV options, error logs |

You don't need to memorize every flag of every engine. Master **four invariant questions**: **who reads the file**, **how the parser interprets syntax**, **how values cast to target types**, and **how the system verifies accepted vs. rejected rows**.

## 19. Performance and Optimization for Large Batches

Factors governing bulk-load throughput:

- **Network round-trips:** single-row `INSERT`s pay massive overhead compared to batch streaming.
- **Bandwidth and compression:** reading compressed files saves disk/network I/O while adding CPU decompression.
- **WAL / transaction logs:** engines log writes for crash recovery and replication.
- **Index count:** each inserted row updates every secondary index.
- **Foreign keys / triggers / constraints:** runtime checks and lock acquisition carry cost.
- **Transaction size:** oversized transactions bloat rollback logs and locks; tiny ones add commit overhead.
- **Partitioning:** loading by day/month helps if aligned with partition keys.
- **Parallelism:** concurrent loaders can speed up ingestion or cause lock/I/O contention.
- **Staging, casting, and dedup:** adds steps while safeguarding data quality.

### 19.1. Should You Drop Indexes or Constraints to Speed Up Loads?

Not by default. Dropping indexes, disabling triggers, or turning off foreign keys on live production tables risks corrupting data and disrupting queries. When loading into a **brand-new empty table**, building secondary indexes afterward can make sense in some engines; when loading into an active transactional table, safety and concurrency trade-offs differ completely.

Only consider structural optimizations after securing:

1. Verified backups and recovery plans.
2. Maintenance windows or table/partition isolation.
3. Full post-load constraint verification before exposing data.
4. Impact assessment across replication, FKs, triggers, unique keys, and active queries.

**Loading invalid data faster is never a successful optimization.**

### 19.2. Chunking and Batch Sizing

A 10 GB file can be split into chunks—strictly along **valid CSV record boundaries**, never slicing inside a quoted multiline field. Each chunk needs:

- Batch ID and chunk ID;
- Record count / source checksum;
- Ingestion and conversion status;
- Safe replay strategy for failed chunks;
- Idempotency rules to prevent duplicates on retry.

If file-wide atomic commitment is required, committing chunks individually breaks atomicity unless staged and published via a final controlled step. Decide explicitly whether **partial success** is allowed.

### 19.3. Measure with Context-Appropriate Tools

In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` helps tune **staging-to-target `INSERT ... SELECT`** queries—remembering it **actually executes the write**. For bulk utility loads, also measure:

- Throughput: records/sec and MB/sec.
- Breakdown across parsing, staging load, validation, target write, and commit.
- Error rates and retry counts.
- CPU, disk I/O, WAL/log generation, lock waits, and replication lag.
- End-to-end latency from file arrival to published availability.

Never extrapolate production throughput from a 5-row toy example.

## 20. Security When Ingesting External Files

A CSV upload endpoint becomes a security liability if users can control server paths or loader options:

1. **Never interpolate user input** into shell paths or system commands.
2. **Never grant roles broad server file-read access** solely for imports.
3. Store uploaded files in isolated storage readable only by authorized services.
4. Enforce limits on file size, record count, field length, and parser memory.
5. Validate content and encoding—never trust a `.csv` extension alone.
6. Use parameterized queries / prepared statements for any SQL `INSERT` or promotion logic; never concatenate cell values into SQL.
7. Never pass user-supplied filenames to `COPY FROM PROGRAM` or shell hooks.
8. Keep PII and tokens out of unprotected error logs.
9. Encrypt transfers and restrict object-storage/stage IAM permissions.
10. Define retention and deletion schedules for raw files, error files, and logs.

### 20.1. CSV Formula Injection When Opened in Spreadsheets

If a user-supplied field starts with `=`, `+`, `-`, or `@`, spreadsheet apps may evaluate it as a formula when **opening exported CSVs**, depending on software and version. This risk applies **when exporting/opening CSVs in spreadsheets**, not inside SQL parsers loading databases.

When generating downloadable CSV reports, apply spreadsheet-safe escaping at export time. Never corrupt stored business data inside the database merely because a downstream CSV might open in Excel—handle it cleanly at the **export boundary**.

### 20.2. SQL Injection from Cell Values

Data like:

```text
O'Brien
```

is a completely valid name. Never generate:

```sql
INSERT INTO customers(name) VALUES ('O'Brien');
```

via string concatenation—that breaks quoting and opens SQL injection holes. Bulk parsers and prepared statements transmit **data values** safely via protocol; promotion SQL must also parameterize any user-driven filters or inputs.

## 21. Date, Number, and Identifier Bugs: Running Cleanly Yet Storing Wrong Data

### 21.1. Locale-Ambiguous Dates

```text
03/04/2026
```

could mean **April 3** or **March 4**. When sources send ambiguous strings, never let the DBMS guess from session date settings. Require ISO `2026-04-03` or declare an explicit **per-source date format**.

For timestamps, require ISO 8601 with explicit offsets/time zones. Casting tz-less `2026-10-05 08:00` to `TIMESTAMPTZ` depends on the database session's time zone setting. Confirm whether source timestamps are **UTC, local time, or offset-aware**.

### 21.2. Decimal Dots vs. Thousands Separators

```text
1,234.56
1.234,56
1234.56
```

represent the same number across different locales, yet cannot be mixed carelessly. In a comma-delimited CSV, unquoted `1,234.56` splits into two columns! Even quoted `"1,234.56"` often fails a `NUMERIC` cast.

Standardize monetary strings with **no thousands separators** and a decimal dot (`1234.56`), or transform explicitly in staging per verified source rules.

### 21.3. Leading-Zero Numbers Are Codes, Not Quantities

```text
postal_code = 00120
account_code = 000123
```

Casting these to `INTEGER` strips leading zeros to `120` and `123`. For identifiers, leading zeros carry meaning. Always store codes as `TEXT`/`VARCHAR`, never letting CSV type-inference guess integer types.

### 21.4. Fixed-Point Decimals vs. Floating Point

Financial data must avoid binary floating-point rounding drift in reconciliation. Use PostgreSQL `NUMERIC(p,s)`, SQL Server `DECIMAL(p,s)`, or MySQL `DECIMAL`; storing money in `DOUBLE`/`REAL` accumulates precision errors across sums.

**Never assume `NUMERIC(14,2)` fits every system:** verify maximum magnitudes, fractional digits, and currency units. Some systems store amounts as integer minor units to prevent rounding issues entirely.

### 21.5. Do Not Trust Automatic Type Inference

An importer scanning the first 100 rows might see all digits and infer `INTEGER`, only to crash or truncate on row 101 containing `"001A"`. For reliable schemas, specify **explicit target types** or load raw `TEXT` first and convert under controlled validation.

## 22. Common Mistakes and Misconceptions

| Misconception / Mistake | Consequence | Prevention |
| --- | --- | --- |
| CSV is just `split(',')` | Splits quoted commas wrongly | Use a dialect-compliant CSV parser |
| Every newline starts a new record | Breaks multiline quoted fields | Use a parser aware of quotes and record separators |
| `HEADER true` validates column names | Swapped column order loads into wrong columns | Validate header/schema independently |
| Declaring UTF-8 guarantees the file is UTF-8 | Mojibake or decode errors | Verify source bytes and transcode properly |
| UTF-8 BOM is always stripped automatically | Invisible BOM character pollutes first column | Test target version or normalize BOM out |
| Empty strings and `NULL` are always identical | Loses distinction between missing and blank | Define `NULL` markers and quoting explicitly |
| `03/04/2026` has one universal meaning | Swaps day and month | Use ISO dates and explicit per-source formats |
| `1,234.56` always parses as a number | Splits columns or fails `CAST` | Strip/normalize thousands separators cleanly |
| `"00123"` code is an `INTEGER` | Strips leading zeros | Use `TEXT`/`VARCHAR` |
| `COPY FROM '/tmp/x.csv'` reads from my laptop | SQL `COPY` reads on the DB server | Use `\copy` or client `STDIN` streaming |
| `\copy` is standard SQL | SQL drivers reject backslash commands | Use `psql` or driver `COPY` APIs |
| `LOAD DATA LOCAL` matches non-`LOCAL` | Different file host, privileges, and risks | Check `LOCAL` settings and security policies |
| `bcp -t,` understands all CSV rules | Quoted commas break parsing | Use a genuine CSV parser/format |
| Load succeeded = data is valid | Doesn't verify units, keys, or formats | Stage, validate, and promote to typed targets |
| Failed `CAST` always returns `NULL` | Most DBMSs throw errors | Validate or use dialect `TRY_CAST` |
| Failed `COPY` has zero cost | Still consumes I/O, WAL, and space | Use transactions and monitor resources |
| File line count = CSV record count | Fails with headers and quoted newlines | Count records via CSV parser |
| `DISTINCT` fixes all duplicate data | Key duplicates differ from full-row duplicates | Deduplicate by explicit business-key policy |
| Reloading a batch won't duplicate rows | Without `UNIQUE`/upsert, duplicates accumulate | Design idempotent pipelines |
| No need to log rejected rows | Silently loses records | Maintain reject tables, error codes, and audits |
| Disabling constraints for speed is always safe | Target tables ingest corrupt data | Use controlled validation and loading |
| File checksums alone deduplicate transactions | Different files can share IDs | Enforce business keys + versions |
| S3/GCS paths behave like local DB paths | Different tools and permissions | Use cloud stages and load jobs |

## 23. Practice Exercises

These exercises use Section 5's staging setup or synthetic test files with **dummy data**. Always practice in non-production environments without sensitive data before touching real databases.

### Exercise 1 — Spot CSV Parsing Pitfalls

Given the line:

```csv
101,"Tran, Binh","Note ""priority"", deliver before 9am"
```

How many **fields** does this line contain? What are the decoded name and note values produced by a CSV parser? Why does naive comma splitting yield the wrong field count?

### Exercise 2 — NULL vs. Empty String

Given the CSV:

```csv
id,note
1,""
2,__NULL__
3,"__NULL__"
```

With PostgreSQL `FORMAT csv, NULL '__NULL__'`, how are the three `note` values interpreted? Write a query checking `note IS NULL` and `LENGTH(note)` to distinguish empty string, `NULL`, and literal marker text.

### Exercise 3 — COPY FROM STDIN

Create `demo_bulk_raw` with five `TEXT` columns and run Section 5's `COPY ... FROM STDIN` in `psql`. Verify staging holds **5** rows. Inspect `WEB-002` (embedded comma in name) and `WEB-005` (embedded quotes in note).

### Exercise 4 — Catch Invalid Amounts

Write a query finding rows whose `amount_text` does not match non-negative numbers with at most two decimal places. Why is `WEB-004` flagged? If a source includes valid negative refunds, how must the format contract and business rules change?

### Exercise 5 — Promote to Typed Target

Create `demo_bulk_orders` with `source_order_id PRIMARY KEY`, `order_day DATE`, and `amount NUMERIC(14,2)`. Promote only the four valid sample rows. Why would direct `COPY` into a `NUMERIC` column fail on `WEB-004`?

### Exercise 6 — Reloading and Duplicate Keys

Re-run `INSERT ... ON CONFLICT DO NOTHING` from the same staging table. How many rows are in the target table? Why is **4** (not 8) expected? If a newer file updates an order's amount, why does `DO NOTHING` fail that requirement?

### Exercise 7 — Regex-Valid Yet Calendar-Invalid Dates

Add a record with `order_day_text = '2026-02-30'`. Does a `YYYY-MM-DD` regex catch this calendar error? Why does casting to `DATE` fail? Propose a safe date-parsing/validation step before writing to the target table.

### Exercise 8 — Testing BOM and Encoding

Create two Vietnamese CSV files: UTF-8 without BOM and UTF-8 with BOM. Load both using your lab's bulk tool and inspect the header and accented characters. Why should you never infer encoding solely from the `.csv` extension?

### Exercise 9 — COPY vs. \copy

Suppose the PostgreSQL server runs in a container while the CSV sits on your laptop. Can SQL `COPY FROM 'C:\Downloads\orders.csv'` read your laptop's file? Which `psql` command works? If `psql` itself runs inside a different container, where is the path resolved?

### Exercise 10 — Line Endings

Prepare one LF CSV and one CRLF CSV. Load each with matching settings and check whether trailing fields contain stray carriage returns. What happens if a `note` field contains a newline **inside quotes**?

### Exercise 11 — MySQL LOAD DATA

Write a `LOAD DATA LOCAL INFILE` statement for a UTF-8 CSV with comma delimiters, `"` quotes, and a single header line. Explain why `local_infile`, client/server settings, and `CHARACTER SET utf8mb4` must be verified.

### Exercise 12 — SQL Server Bulk

Write a `BULK INSERT` using `FORMAT='CSV'`, `FIRSTROW=2`, and `CODEPAGE='65001'` on a supporting SQL Server instance. Why might character-delimited `bcp -t,` mishandle a CSV containing commas inside quotes?

### Exercise 13 — Oracle SQL*Loader

Review Section 15's illustrative control file and explain `CHARACTERSET AL32UTF8`, `OPTIONALLY ENCLOSED BY`, `TRAILING NULLCOLS`, and `APPEND`. Why must you inspect bad/discard files instead of checking only the loaded row count?

### Exercise 14 — SQLite and Type Affinity

Load a CSV into SQLite via the CLI `.import` command. Inspect code `00123` and amount `125000.50`. If the importer auto-guesses numeric columns or the schema lacks strict control, what data corruption can happen?

### Exercise 15 — Choosing Cloud Load Tools

Suppose a file resides in GCS or S3, not on a PostgreSQL server disk. Describe how to load it using a BigQuery load job or Redshift `COPY` with storage permissions. Why are paths and IAM roles integral to the import plan?

### Exercise 16 — Designing Batch Auditing

Design an `import_batches` table storing filename, checksum, batch ID, source count, staged count, accepted, rejected, duplicate, and status. When a batch has 10,000 records—9,980 accepted, 15 rejected, and 5 duplicates—which counters must reconcile to 10,000?

### Exercise 17 — Securing Upload Endpoints

An API accepts a CSV filename from a user and concatenates it straight into `COPY FROM PROGRAM` or a shell command. What vulnerabilities arise? Propose a safe upload architecture using restricted staging directories or streaming APIs without broad server file privileges.

### Exercise 18 — Loading Two Files with Overlapping IDs

File A and File B both contain order `WEB-001` with different amounts, and File B has a newer `updated_at`. If the business keeps only the latest state, are `UNION ALL` and `ON CONFLICT DO NOTHING` enough? Design a selection rule by `(source_id, updated_at)` and conditional update so older batches never overwrite newer data.

### Exercise 19 — Measuring Load Throughput

A 2,000,000-record batch takes 100 seconds from load start to commit. What is the average throughput in records/sec? Distinguish **parsing**, **staging load**, **validation**, **target write**, and **publishing** times; why does timing `COPY` alone understate total pipeline duration?

### Exercise 20 — Designing a Migration Pipeline

A business is migrating from a legacy system to PostgreSQL with orders, order items, and payments. Design the sequence: source snapshot, format contract, staging load, foreign-key checks, amount/timestamp normalization, deduplication, count/sum reconciliation, commit/publish, and rollback plan. When must legacy writes pause or use catch-up sync?

## 24. Reliable File-Ingestion Workflow

Recommended sequence:

1. **Receive file**: record `batch_id`, source, version, size, checksum, receipt time, and tenant scope; enforce permissions.
2. **Verify bytes**: UTF-8 or declared encoding; check BOM, line endings, and field sizes.
3. **Verify structure**: header, column count, column order, delimiter, quotes, escapes, and `NULL` markers.
4. **Load raw staging**: use DBMS bulk tools with proper paths/privileges; retain raw values safely.
5. **Log parser errors**: missing columns, unclosed quotes, invalid byte sequences, corrupt files.
6. **Validate business rules**: IDs, calendar dates, timestamps, currency amounts/units, statuses, FKs, and unique keys.
7. **Quarantine rejects**: store raw record, batch ID, and error code for correction or vendor feedback.
8. **Apply duplicate policy**: insert-only, versioned upsert, snapshot replace, or event-history append.
9. **Write typed tables**: inside transactions or controlled publish steps without disrupting live readers.
10. **Reconcile**: source records = classified records; verify accepted/updated/rejected/duplicate counts and monetary totals.
11. **Publish and alert**: mark batch complete only when thresholds pass; alert on anomalies.
12. **Support retries/backfills**: allow safe re-runs without duplicates and track exactly what changed.

```text
       CSV / TSV / SOURCE EXPORT FILE
                     |
                     v
      Encoding + CSV dialect + schema
                     |
                     v
             BULK LOAD / STREAM
         COPY, \copy, LOAD DATA,
          BULK INSERT, sqlldr ...
                     |
                     v
             RAW / STAGING TABLE
                     |
              +------+------+
              |             |
              v             v
         VALID RECORD   INVALID RECORD
              |             |
              |             +--> REJECT + reason
              v
       Typed conversion + constraints
              |
              v
       Business key / version policy
              |
              v
       INSERT / UPSERT / MERGE
              |
              v
        Reconcile + audit + publish
```

## 25. Conclusion

**Bulk data loading** cuts round-trip overhead and handles large datasets far better than individual `INSERT` statements, yet correctness hinges on **exact DBMS tool configuration**. PostgreSQL separates server-side `COPY` from client-side `psql \copy`; MySQL provides `LOAD DATA [LOCAL] INFILE`; SQL Server offers `BULK INSERT` and `bcp`; Oracle provides SQL*Loader and external tables; SQLite uses `.import` in its CLI; and cloud warehouses load from object-storage stages.

Across every platform, start with an **explicit data contract**: encoding, delimiter, quoting/escaping, headers, `NULL`s, dates/times, monetary precision, identifiers, and privilege boundaries. Byte-valid files are not automatically business-valid. Loading into **`TEXT` staging**, validating and quarantining errors, and promoting to typed tables with **unique keys and idempotent reload policies** prevents silent corruption while enabling full reconciliation and recovery.

A trustworthy bulk-load pipeline does not end when the tool prints “import succeeded.” It ends when the system proves **every source record was accounted for under deterministic rules, target semantics stay intact, totals reconcile, and batches can be re-run safely**.
