# Data Import and Export: Formats, Character Encodings, and Type Conversion

A supplier sends a customer list as a CSV file. The file opens in a spreadsheet, yet Vietnamese names display as garbled characters; the amount column uses a comma decimal separator; dates follow day/month/year format; and several cells are blank without indicating whether they represent empty strings or missing values. If loaded directly into a business table, the data could fail type checks, parse wrong dates, lose leading zeros on customer codes, or violate constraints.

**Data import** and **data export** are the processes of transferring data between a database and external sources or targets. This involves more than reading or writing a file. The workflow must define the format, character encoding, value representation rules, data types, error handling, and how to ensure data retains its exact meaning after conversion.

A reliable pipeline typically follows these steps: **define data contract → read and decode → parse format → load into staging → validate and convert types → apply constraints → reconcile → publish results**. When exporting, reverse the process in a controlled manner: select the exact scope, convert types into unambiguous exchange representations, encode properly, and verify the output file.

This lesson belongs to the **Data Lifecycle** chapter of the **DATABASE_FUNDAMENTALS** module. Examples use PostgreSQL, CSV, JSON, and the psql tool; the principles also apply to other relational database management systems, integration applications, and ETL/ELT pipelines.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish common exchange formats such as CSV, TSV, JSON, JSON Lines, XML, and database dump formats.
2. Explain the roles of encoding, Unicode, UTF-8, and the BOM marker.
3. Properly handle delimiters, quotes, escapes, headers, NULLs, and empty strings in CSV.
4. Standardize representations of dates/times, timezones, decimal numbers, booleans, and identifiers.
5. Distinguish raw data, standardized data, and target data types.
6. Use staging tables to import, validate, and quarantine erroneous records.
7. Use COPY and \copy in PostgreSQL, understanding the difference between server-side and client-side paths.
8. Perform explicit type conversions, avoiding precision loss or semantic corruption.
9. Export CSV/JSON safely, controlling data scope and protecting sensitive information.
10. Reconcile counts, checksums, errors, and re-runnability of an import/export workflow.

## 2. General Import and Export Workflows

### 2.1. Data Import Flow

```mermaid
flowchart TD
    A["Data source"] --> B["Define contract and format"]
    B --> C["Decode characters and parse file"]
    C --> D["Staging: preserve raw data"]
    D --> E["Validate and standardize"]
    E --> F{"Valid record?"}
    F -->|Yes| G["Convert types and load target table"]
    F -->|No| H["Quarantine / report error"]
    G --> I["Reconcile counts and results"]
    H --> I
    I --> J["Complete batch and record audit"]
```

A staging zone separates file parsing from mutating operational business data. If a file contains errors, it can be fixed or reloaded without corrupting the main tables.

### 2.2. Data Export Flow

1. Identify the recipient, purpose, and authorized data scope.
2. Select required columns and rows using filtered queries.
3. Standardize data types and representation rules.
4. Choose format and encoding.
5. Write file or stream within resource limits.
6. Verify row count, size, checksum, and readability.
7. Protect the file, set retention periods, and revoke download access upon expiration.

### 2.3. Data Contract

Before transferring data, both parties must agree on:

- Column names and order, or field names.
- Logical data types and representation formats.
- Encoding, delimiter, quote, and escape rules if using CSV.
- Representation of NULL, empty strings, and default values.
- Date/time formats and timezones.
- Numeric precision, units of measurement, and rounding rules.
- Key, uniqueness, and referential rules.
- Handling of invalid rows, duplicates, and existing records.
- Schema versioning and compatibility rules when adding or removing fields.

Never rely on a file "looking right" to infer a data contract.

## 3. Common Data Formats

| Format | Characteristics | Suitable Use Cases | Key Considerations |
|---|---|---|---|
| CSV | Plain text, delimited rows and columns | Tabular exchange, simple import/export | Quotes, delimiters, NULLs, encoding, and newlines |
| TSV | Similar to CSV, tab-delimited | Tabular data containing many commas | Tabs/newlines inside values still require escape rules |
| JSON | Structured objects and arrays | APIs, nested data exchange | Numeric types, NULLs, schema, and document size |
| JSON Lines / NDJSON | Each line is one JSON object | Streams, logs, large batches | Every line must be independently valid JSON |
| XML | Tag and attribute structure | Legacy integration, industry standards | Namespaces, schemas, entities, and size |
| SQL dump | Statements creating structure and/or data | Backups, database migration | Depends on DBMS and version |
| Parquet | Columnar format with schema and compression | Analytics, data lakes, batch processing | Requires supporting tools; not plain text |
| Binary/custom format | Proprietary binary representation | Specialized backups or integrations | Hard to inspect manually, tool/version dependent |

### 3.1. CSV

CSV is popular because it is easy to generate and supported by spreadsheets, programming languages, and databases. However, CSV does not have a single universal rule across all tools.

A CSV snippet might contain:

```csv
customer_id,email,credit_limit,created_at
501,an@example.com,500000.00,2026-12-15T09:30:00+07:00
502,"binh,nguyen@example.com",125000.50,2026-12-15T10:00:00+07:00
```

The comma in the illustrative email must be enclosed in quotes. Fields containing delimiters, quote characters, or newlines generally need quoting/escaping according to the dialect.

### 3.2. JSON

JSON supports objects, arrays, strings, numbers, booleans, and null. It fits nested structures:

```json
{
  "customer_id": 501,
  "email": "an@example.com",
  "credit_limit": 500000.00,
  "active": true,
  "tags": ["retail", "priority"]
}
```

JSON preserves structure better than CSV, yet does not automatically define full business schemas. Required fields, types, units, timezones, and handling of unknown fields must be specified.

### 3.3. JSON Lines

JSON Lines stores each object on its own line:

```json
{"customer_id":501,"email":"an@example.com","active":true}
{"customer_id":502,"email":"binh@example.com","active":false}
```

This format is convenient for streaming and line-by-line processing. If one line fails, the pipeline can pinpoint the source line and quarantine that record. String values in JSON must escape newlines as `\n`; literal line breaks inside an object are invalid.

### 3.4. SQL Dump and Parquet

A SQL dump typically contains schemas, object creation statements, and data in a tool-specific format. It suits backup/restore or migrating databases within the same ecosystem. In PostgreSQL, pg_dump can create plain SQL or custom archives; pg_restore reads custom archives.

Parquet stores columnar data, supports compression and embedded schemas, and is well-suited for large-scale analytics. To import Parquet into PostgreSQL, ETL tools or conversion libraries are usually needed; do not assume COPY can natively read all Parquet files directly.

## 4. CSV: Delimiter, Quote, Escape, and Header

### 4.1. Delimiter

A delimiter separates fields. Commas are common, yet some systems use semicolons because commas serve as decimal separators in certain locales.

Example:

```csv
customer_id;amount;currency
501;1250,50;VND
```

This file can be valid under a specific contract, yet you cannot automatically assume comma is the delimiter if the file actually uses semicolons.

### 4.2. Quote and Escape

A value may contain delimiters, quote characters, or newlines. CSV needs clear quoting and escaping rules.

Example:

```csv
customer_id,description
501,"Sản phẩm ""cao cấp"", màu xanh"
502,"Dòng thứ nhất
Dòng thứ hai"
```

Here, internal quote characters are doubled. A proper CSV parser must treat newlines inside a quoted field as part of the value, not as a row terminator.

Never use `split(',')` or manual string splitting to read CSV. Use a dialect-compliant CSV parser.

### 4.3. Header and Column Order

Headers identify column names, though they do not guarantee data matches the schema. Verify:

- Does the header contain all required columns?
- Are there unexpected or duplicate column names?
- Does column order match the contract?
- Are there case differences or extra whitespace in column names?
- Does the file include a header row or not?

For imports, specify the explicit column list rather than relying on the column order of the entire target table.

### 4.4. NULL and Empty Strings

This is a common source of bugs. In SQL:

- NULL indicates no value / unknown value under SQL semantics.
- `''` is an empty string, a valid text value.
- `' '` is a string containing one space.
- `'0'` is a string containing digit 0, convertible to numeric 0 if the target type fits.

CSV has no universal convention for NULL. Agree on a marker, such as `\N`, and how to distinguish it from an empty string. PostgreSQL CSV mode by default distinguishes unquoted NULL values from quoted empty strings; a custom NULL marker can be configured for an even clearer contract.

Example file using `\N` as NULL per contract:

```csv
customer_id,email,phone
501,an@example.com,\N
502,"",0900000000
```

In this example, unquoted `\N` is NULL under the corresponding configuration, while `""` is an empty string. Other tools may behave differently, so test both cases.

### 4.5. CSV Does Not Preserve Data Types

In CSV, `00125` can be interpreted by spreadsheet software as the number `125`, losing leading zeros. Date strings may be reformatted according to locale. Decimals can be misinterpreted across commas and dots.

Codes such as postal codes, bank account numbers, employee IDs, or SKUs are **text**, even if composed solely of digits. Never convert them to numeric types if leading zeros or formatting are part of the identifier.

## 5. Encoding, Unicode, and UTF-8

Encoding defines how characters map to bytes. If the exporter and importer use different encodings without proper conversion, Vietnamese text can become corrupted.

### 5.1. UTF-8

UTF-8 is the standard choice for modern data exchange because it supports Unicode and offers broad compatibility. Specify encoding explicitly in the contract, for example:

```text
Encoding: UTF-8
Delimiter: comma
Quote: double quote
Line ending: LF
Header: present
```

Never guess encoding solely from the `.csv` file extension.

### 5.2. BOM Marker

Some Windows tools emit UTF-8 CSVs with a BOM (Byte Order Mark) at the start of the file. A BOM helps some applications detect UTF-8, yet can cause the first column header to be parsed with a leading BOM character if the parser does not strip it.

On import, inspect the first header name. On export, agree whether to include a BOM based on the recipient tool's capabilities.

### 5.3. Mojibake and Wrong Encoding Conversion

Mojibake occurs when bytes are decoded using the wrong encoding—for instance, UTF-8 bytes of Vietnamese characters decoded as Windows-1252 or another encoding.

The right fix is identifying the original encoding and decoding correctly from the raw bytes. Changing fonts or manually substituting characters after corrupted decoding cannot reliably recover original data.

### 5.4. Unicode Normalization

Visually identical characters can be represented either as a single precomposed code point or as a base character plus combining diacritical marks. Two strings can look identical yet have different byte/code-point sequences.

When data arrives from multiple sources, decide whether to normalize Unicode (e.g., NFC) at the application layer. Do not arbitrarily normalize fields where business rules require preserving exact source representation. Database collations and comparison rules also affect search and uniqueness.

### 5.5. Encoding in PostgreSQL

You can inspect encodings:

```sql
SHOW server_encoding;
SHOW client_encoding;
```

Set client encoding for a session:

```sql
SET client_encoding = 'UTF8';
```

When using COPY, the `ENCODING` option can specify the file's encoding. PostgreSQL converts between file encoding and database encoding if the conversion is supported. If input bytes are invalid, the import will fail.

## 6. Standardizing Dates/Times, Numbers, and Booleans

Do not depend on the locale of the machine running the import. Exchange data should have a consistent representation.

### 6.1. Dates

Prefer ISO 8601 format for dates, such as `2026-12-15`. Avoid ambiguous strings like `03/04/2026`, which can mean March 4 or April 3 depending on convention.

### 6.2. Timestamps and Timezones

Distinguish:

- date: calendar date, no time.
- timestamp without time zone: date and time without timezone attachment.
- timestamp with time zone (timestamptz): an instant normalized per PostgreSQL timezone rules; display depends on the session `TimeZone`.

For real instants, exchange ISO 8601 with offset or UTC, for example:

```text
2026-12-15T09:30:00+07:00
2026-12-15T02:30:00Z
```

Both strings represent the exact same instant. If a source sends timestamps without an offset, define the source timezone before converting to `timestamptz`. Do not automatically assume all offset-less timestamps are UTC.

### 6.3. Decimal Numbers

Use a period as the decimal separator in machine-to-machine data exchange, e.g., `1250.50`. Avoid thousands separators unless explicitly agreed upon.

For currency or numbers requiring exact decimal precision, use NUMERIC/DECIMAL rather than floating point. Check precision, scale, currency units, and rounding rules. Never silently convert VND to thousands or multiply/divide by 100 just because a source file displays it differently.

### 6.4. Booleans

Pick one canonical value set, such as `true`/`false`. Sources may send `Y`/`N`, `1`/`0`, `yes`/`no`, or `Đúng`/`Sai`; map explicitly. Never treat everything other than `true` as `false`, as invalid or missing strings would be silently masked.

### 6.5. Identifiers and Numbers with Leading Zeros

Fields like postal codes, phone numbers, employee codes, bank accounts, and product codes are identifiers. Store as text if formatting is part of the value. Never cast `001234` to integer and expect to recover the leading zeros.

## 7. Controlled Type Conversion

Type conversion (casting) changes the representation or storage type of a value. Conversion can fail, lose precision, or alter semantics.

### 7.1. Explicit Conversion

In PostgreSQL, you can use `CAST(value AS type)` or `value::type` syntax:

```sql
SELECT
    '501'::BIGINT AS customer_id,
    '1250.50'::NUMERIC(12, 2) AS amount,
    '2026-12-15T09:30:00+07:00'::TIMESTAMPTZ AS occurred_at,
    'true'::BOOLEAN AS is_active;
```

Explicit conversion clarifies intent and is easier to verify than letting the DBMS guess types implicitly.

### 7.2. NULLIF and COALESCE

`NULLIF(a, b)` returns NULL if both values are equal. It is useful when files represent missing fields as empty strings:

```sql
SELECT NULLIF('', '')::NUMERIC;
```

`COALESCE(a, b, ...)` returns the first non-NULL value. It can apply defaults when business rules allow:

```sql
SELECT COALESCE(NULLIF(trim(status_text), ''), 'PENDING');
```

Do not use COALESCE to mask missing data if the field is mandatory. Default values must come from business rules.

### 7.3. Validate Before Casting

If a row has `amount_text = '12,50 VND'`, casting directly to NUMERIC fails. Blindly replacing commas with dots without understanding locale can turn `1,250` into `1.250` or `1250` with the wrong meaning.

Safe workflow:

1. Identify source locale/format.
2. Check whether the string matches rules.
3. Standardize decimal separators and symbols per contract.
4. Check bounds, precision, scale, and units.
5. Cast to the target type.
6. Quarantine invalid records for handling.

### 7.4. Avoiding Precision Loss

For example, the target column is `NUMERIC(10,2)`, yet the source has more than two decimal places. PostgreSQL may round when storing into the target scale. If the business prohibits rounding, validate and reject out-of-scale values rather than letting casting decide silently.

Similarly, casting a large number to INTEGER can overflow. Casting long text to `VARCHAR(n)` may error or behave differently depending on expression and DBMS. Explicitly define policies for rejection, rounding, or truncation.

### 7.5. Converting Date/Time Types

If the source string is ISO 8601 with an offset, it can be cast to `timestamptz`. If the source uses a custom format like `15/12/2026 09:30`, parse with an explicit format mask and agreed timezone. Do not rely on uncontrolled session `DateStyle` or `TimeZone` defaults.

## 8. Staging Tables: Raw Data Reception Zone

A staging table temporarily stores source data before loading into business tables. It separates format errors from business errors.

### 8.1. Designing a Staging Table

Suppose a source file contains customer code, email, credit limit, and creation date:

```sql
CREATE SCHEMA IF NOT EXISTS staging;

CREATE TABLE staging.customer_import_raw (
    import_batch_id UUID NOT NULL,
    source_row_no BIGINT NOT NULL,
    customer_code_text TEXT,
    email_text TEXT,
    credit_limit_text TEXT,
    created_at_text TEXT,
    raw_payload JSONB,
    received_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

Input columns are kept as text so a single unparseable value does not abort the entire batch immediately. `import_batch_id` groups rows from the same import run; `source_row_no` traces back to the source line.

In practice, also store filename, file checksum, sender source, schema version, initiator, and batch status in a dedicated import tracking table.

### 8.2. Why Not Import Directly into Main Tables?

If importing straight into operational tables:

- One mistyped value can abort the entire COPY command.
- Missing data can violate NOT NULL.
- Duplicate codes can violate UNIQUE.
- Non-existent references can violate FOREIGN KEY.
- Source values are hard to retain for investigation.
- Syntax errors are hard to separate from business errors.

Staging enables validation and conversion before publishing data.

### 8.3. Validating Data in Staging

Example finding rows missing a customer code:

```sql
SELECT import_batch_id, source_row_no, customer_code_text
FROM staging.customer_import_raw
WHERE NULLIF(trim(customer_code_text), '') IS NULL;
```

Finding credit limit values with invalid characters under a contract requiring dot decimals and up to two decimal places:

```sql
SELECT import_batch_id, source_row_no, credit_limit_text
FROM staging.customer_import_raw
WHERE credit_limit_text IS NOT NULL
  AND trim(credit_limit_text) !~ '^[0-9]+([.][0-9]{1,2})?$';
```

Regex is a string-shape check; value ranges, precision, scale, and business rules still need checking.

### 8.4. Converting and Loading the Target Table

After data has been verified, cast explicitly:

```sql
INSERT INTO public.customers (
    customer_code,
    email,
    credit_limit,
    created_at
)
SELECT
    trim(customer_code_text),
    NULLIF(trim(email_text), ''),
    NULLIF(trim(credit_limit_text), '')::NUMERIC(12, 2),
    NULLIF(trim(created_at_text), '')::TIMESTAMPTZ
FROM staging.customer_import_raw
WHERE import_batch_id = '00000000-0000-0000-0000-000000000501';
```

The example above assumes the batch already passed validation and all non-empty values can be cast. Do not run direct casting before validating data; one bad value can still fail the statement.

### 8.5. Quarantining Erroneous Records

Maintain a store recording:

- Batch ID and source row number.
- Protected original values or payload.
- Error code and error description.
- Detection timestamp.
- Resolution status.

Do not merely log `"invalid row"` and lose traceability to the source. Equally, do not copy sensitive data unnecessarily into error tables.

## 9. Importing CSV into PostgreSQL Using COPY and \copy

PostgreSQL supports COPY for efficient bulk data transfer.

### 9.1. COPY Reads Files on the Database Server

Example:

```sql
COPY staging.customer_import_raw (
    import_batch_id,
    source_row_no,
    customer_code_text,
    email_text,
    credit_limit_text,
    created_at_text
)
FROM '/srv/import/customers.csv'
WITH (
    FORMAT CSV,
    HEADER TRUE,
    DELIMITER ',',
    QUOTE '"',
    ESCAPE '"',
    NULL '\N',
    ENCODING 'UTF8'
);
```

This command instructs the PostgreSQL server to read the file at the path on the **database server machine**. The file must exist there and the PostgreSQL OS process must have read permissions. The executing user needs appropriate privileges, such as server file read rights or special roles depending on version/configuration.

The file for this example contains all six columns, including `import_batch_id` and `source_row_no`. If the source file only has four business columns, load it into a four-column raw table and populate batch ID and source row numbers in the next step.

Do not pass a file path from a user's laptop to `COPY FROM` and expect the database server to read it.

### 9.2. \copy Reads Files on the psql Client

In the `psql` CLI tool, you can use:

```text
\copy staging.customer_import_raw (import_batch_id, source_row_no, customer_code_text, email_text, credit_limit_text, created_at_text) FROM 'C:/data/customers.csv' WITH (FORMAT csv, HEADER true, DELIMITER ',', NULL '\N', ENCODING 'UTF8')
```

`\copy` is a `psql` meta-command, not a SQL statement sent verbatim to the server. `psql` reads the file from the client machine and streams data over the connection. The user needs client-side file read permission and database table write permission.

Note: the staging table example has `import_batch_id` and `source_row_no`; a real pipeline must supply both values or load the file into a separate raw table with matching structure and attach batch metadata afterward. Do not run the illustrative command as-is if the CSV lacks those columns.

### 9.3. COPY FROM STDIN and Drivers

Many PostgreSQL drivers support the COPY protocol so applications can stream data directly over the connection without needing server-side files. This fits backend pipelines well, though transactions, errors, cancellation, and batch sizes must be managed.

### 9.4. Error Handling During COPY

By default, if a single line cannot be parsed or cast to the target column type, the COPY statement can fail. Importing into an all-text staging table avoids some type errors; CSV structural errors like unclosed quotes or mismatched column counts can still fail COPY.

Do not assume every PostgreSQL version offers identical error-skipping options. Check documentation for your specific version. Common approaches are validating line-by-line in an ETL parser, or splitting files into batches, loading into staging, and validating/quarantining.

## 10. Importing JSON into PostgreSQL

JSON is suitable when data has nested structures or optional fields. PostgreSQL has `json` and `jsonb` types; `jsonb` stores decomposed binary suitable for querying, though it does not preserve original text formatting.

### 10.1. Converting JSON Arrays into Records

Example payload:

```json
[
  {
    "customer_code": "C-501",
    "email": "an@example.com",
    "credit_limit": "500000.00",
    "active": true
  },
  {
    "customer_code": "C-502",
    "email": "binh@example.com",
    "credit_limit": "125000.50",
    "active": false
  }
]
```

Objects can be expanded into typed rows:

```sql
SELECT *
FROM jsonb_to_recordset(
$json$
[
  {
    "customer_code": "C-501",
    "email": "an@example.com",
    "credit_limit": "500000.00",
    "active": true
  },
  {
    "customer_code": "C-502",
    "email": "binh@example.com",
    "credit_limit": "125000.50",
    "active": false
  }
]
$json$::jsonb
) AS x(
    customer_code TEXT,
    email TEXT,
    credit_limit NUMERIC(12, 2),
    active BOOLEAN
);
```

`jsonb_to_recordset` turns a JSON array of objects into rows matching the declared column types. Define error-handling policies for missing fields, wrong types, or unconvertible values. For untrusted external data, validate schemas and types before loading into main tables.

### 10.2. Missing Fields, Null, and Defaults

In JSON, distinguish:

- Field omitted.
- Field present with value `null`.
- Field present with empty string `""`.
- Field present with number `0` or boolean `false`.

These cases can carry different business meanings. Do not automatically convert all of them into NULL or a default value.

### 10.3. JSON and Exact Numbers

If JSON contains monetary amounts, agree on representation and target type. JSON numbers carry no precision/scale like `NUMERIC(12,2)` in the database. Some JavaScript clients use binary floating point and cannot represent all decimals accurately. For currency or very large numbers, exchange them as decimal strings per contract and parse into NUMERIC on the server.

## 11. Exporting Data from PostgreSQL

### 11.1. Exporting CSV with COPY

Example exporting a customer list:

```sql
COPY (
    SELECT customer_code, email, credit_limit, created_at
    FROM public.customers
    WHERE account_status = 'ACTIVE'
    ORDER BY customer_code
)
TO STDOUT
WITH (
    FORMAT CSV,
    HEADER TRUE,
    ENCODING 'UTF8'
);
```

`TO STDOUT` streams data over the client connection. In `psql`, you can save to a client-side file with:

```text
\copy (SELECT customer_code, email, credit_limit, created_at FROM public.customers WHERE account_status = 'ACTIVE' ORDER BY customer_code) TO 'C:/exports/active_customers.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
```

If using `COPY ... TO '/path/file'`, the file is created on the database server and requires server-side file write privileges. Clarify both locations before running.

### 11.2. Exporting JSON

JSON can be built using JSON functions:

```sql
SELECT jsonb_agg(
    jsonb_build_object(
        'customer_code', customer_code,
        'email', email,
        'credit_limit', credit_limit,
        'created_at', created_at
    )
    ORDER BY customer_code
)
FROM public.customers
WHERE account_status = 'ACTIVE';
```

This is convenient for moderate result sets. Aggregating millions of objects into one huge JSON array value can spike memory and response size. For large datasets, consider JSON Lines or batched streaming.

### 11.3. Exporting JSON Lines

One row per JSON object:

```sql
SELECT jsonb_build_object(
    'customer_code', customer_code,
    'email', email,
    'credit_limit', credit_limit,
    'created_at', created_at
)::TEXT
FROM public.customers
WHERE account_status = 'ACTIVE'
ORDER BY customer_code;
```

Applications or ETL tools can write each object as one line. Handle encoding, newlines, and file write errors properly.

### 11.4. Export Only Authorized Fields

Never use `SELECT *` for exports. Select columns according to purpose and recipient. Sensitive data such as emails, phone numbers, payment info, or personal identifiers requires proper authorization and a valid purpose.

Exporting is a path that moves data outside database controls. Log who exported, when, scope, row count, and destination when auditing requires it.

## 12. CSV Injection and Export File Safety

When users open a CSV in a spreadsheet application, cells starting with characters such as `=`, `+`, `-`, or `@` may be interpreted as formulas depending on the application. If user-entered data is exported verbatim, opening the file could trigger formula execution or external links.

### 12.1. Risky Data Example

A customer sets their display name to:

```text
=HYPERLINK("https://example.invalid","Mở tài liệu")
```

If exported directly to CSV and opened in a spreadsheet, some applications may evaluate the value as a formula.

### 12.2. Mitigation Strategies

- Distinguish machine-readable exports from exports intended to be opened in spreadsheets.
- For spreadsheet exports, apply neutralization rules to untrusted text cells tailored to the target tool.
- Prefixing an apostrophe on values starting with dangerous characters is possible, though test carefully as it alters representation and behaves inconsistently across spreadsheets.
- Proper CSV quoting is still necessary, yet **does not by itself prevent formula injection**.
- Do not apply this transformation needlessly to validated numeric/date values.
- Document in the data contract if a file has been sanitized for spreadsheets and is no longer a verbatim raw copy.

## 13. SQL Dumps, Backups, and Data Exchange

SQL dumps are typically used for backing up or migrating databases. They differ from CSV/JSON files used to exchange a dataset.

### 13.1. pg_dump

PostgreSQL provides `pg_dump` to export a database:

```text
pg_dump -Fc -f database_backup.dump source_db
```

The `-Fc` option creates a custom archive, selectively restorable via `pg_restore`. A dump file can contain schemas, data, and objects depending on flags; do not assume it contains only table data.

### 13.2. pg_restore

Restoring a custom archive:

```text
pg_restore -d target_db database_backup.dump
```

Check PostgreSQL version, extensions, roles, permissions, encoding, collations, and dependent objects. A single dump does not automatically carry all cluster-level or external operational configurations.

### 13.3. Do Not Use CSV as Your Sole Backup

CSV typically does not preserve:

- Schemas, constraints, indexes, and triggers.
- Sequence states and identities.
- Views, functions, procedures, and permissions.
- Complex data types.
- Relationships and restore ordering.
- Database-specific metadata and properties.

CSV is suited for exchanging tabular data per contract. Backup/restore requires dedicated backup tools and procedures, along with restore testing.

## 14. Error Control, Atomicity, and Re-Running Imports

A data import pipeline must answer: if line 90,000 fails, are the preceding 89,999 rows retained? If the file is re-run, is data duplicated?

### 14.1. Transactions

Loading and conversion can run inside a transaction so related steps commit or roll back together. However, huge batches hold locks and transactions open for a long time. Balance atomicity against batch size.

### 14.2. Batched Imports

Splitting files into batches helps:

- Bound memory and processing duration.
- Enable partial retries.
- Pinpoint failing rows.
- Shorten transaction duration.
- Track progress.

However, batching introduces requirements for idempotency and state management. Track batch ID, line ranges or source keys, and processing status.

### 14.3. Idempotency and Duplicates

If a batch can re-run, ensure a second run does not create unintended duplicates. You can use:

- Unique business keys from the source.
- Import batch ID and source record ID.
- Unique constraints.
- Rule-governed upserts.
- A table tracking completed batches.

Example:

```sql
INSERT INTO public.customers (
    external_customer_id,
    email,
    credit_limit
)
SELECT
    external_customer_id,
    email,
    credit_limit
FROM staging.customer_import_typed
ON CONFLICT (external_customer_id)
DO UPDATE SET
    email = EXCLUDED.email,
    credit_limit = EXCLUDED.credit_limit;
```

`ON CONFLICT DO UPDATE` performs an upsert. Define clearly which source has authority to overwrite, which fields get updated, and how records modified at the destination are handled. Upserts do not automatically make every import safe or semantically right.

### 14.4. Constraints and Load Ordering

If a child table references a parent table, ensure parent records exist first or handle constraints appropriately. Never disable constraints casually for faster loading and forget to re-verify afterward.

Primary keys, unique, foreign keys, check, and not null constraints form the protection layer after conversion. Staging validation provides friendlier error reporting, not a replacement for target-table constraints.

### 14.5. Post-Import Reconciliation

Reconcile:

- Row count in source file.
- Rows read successfully.
- Valid rows.
- Quarantined/rejected rows.
- Inserted/updated/skipped rows.
- Monetary totals or control sums where applicable.
- Min/max dates, keys, and checksums across matching scopes.

A batch should only be marked complete when reconciliation figures match policy.

## 15. Security and Permission Controls for Import/Export

### 15.1. File Permissions and Database Permissions

Server-side COPY accesses files using the database server's OS permissions and granted database roles. This is a sensitive capability. Do not grant broad file access or program execution rights to application accounts.

`\copy` reads files client-side, yet data still travels over the connection to the database. Protect both the transport channel and source files.

### 15.2. Never Use COPY PROGRAM with Untrusted Input

PostgreSQL supports `COPY ... PROGRAM` in appropriate environments/privileges. It executes OS programs on the server; this is highly sensitive and introduces command execution risks if data is concatenated unsafely. Never concatenate user-supplied strings into commands. Only administrators under controlled workflows should use it.

### 15.3. Protecting Export Files

- Store in directories with restricted access permissions.
- Encrypt in transit and at rest when data requires it.
- Use safe filenames; never build paths directly from user input.
- Enforce download expirations and automatic deletion.
- Record who created and who downloaded the file.
- Never send sensitive files over unapproved channels.
- Verify files were not swapped or altered during transit when high integrity is required.

### 15.4. SQL Injection in Import Workflows

If an application constructs SQL by concatenating values from a file into query strings, imported data can become executable SQL. Always use parameter binding for values. Dynamic table/column names must map strictly from an allowlist, never taken arbitrarily from the file.

## 16. Performance for Large Imports and Exports

### 16.1. Bulk Imports

COPY is typically more efficient than sending individual INSERT statements because it reduces round trips and overhead. For large batches:

- Load into staging first.
- Choose an appropriate batch size.
- Monitor WAL, I/O, CPU, and disk space.
- Evaluate indexes/constraints since they increase write overhead while protecting data.
- Run `ANALYZE` after bulk loads as needed so the planner has fresh statistics.
- Never disable triggers or constraints without a recovery and integrity-verification plan.

### 16.2. Bulk Exports

For large exports:

- Apply projections and filters inside the database.
- Avoid materializing a giant JSON array in memory.
- Use streaming or cursors/batched fetches as appropriate.
- Set statement timeouts and cancellation handling.
- Avoid holding transactions open while users download files slowly if work can be offloaded to a background job.
- Monitor bytes transferred, duration, memory, and connection pools.

### 16.3. Compression

Gzip or suitable compression can reduce transfer bytes and storage, at the expense of CPU, and may offer little gain for already-compressed formats like images or Parquet files. Measure compression ratios and CPU time on representative data.

## 17. Practical CSV Import Workflow in PostgreSQL

The example below illustrates a staging-based approach. Practice in a separate learning database and rename tables if they already exist.

### 17.1. Create Target Table

```sql
CREATE TABLE public.import_customers_demo (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    email TEXT,
    credit_limit NUMERIC(12, 2) NOT NULL
        CHECK (credit_limit >= 0),
    created_at TIMESTAMPTZ NOT NULL
);
```

### 17.2. Create Staging Table

```sql
CREATE SCHEMA IF NOT EXISTS staging;

CREATE TABLE staging.import_customers_demo_raw (
    source_row_no BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_code_text TEXT,
    email_text TEXT,
    credit_limit_text TEXT,
    created_at_text TEXT
);
```

Suppose the CSV file has a header and columns in order:

```csv
customer_code,email,credit_limit,created_at
C-501,an@example.com,500000.00,2026-12-15T09:30:00+07:00
C-502,binh@example.com,125000.50,2026-12-15T10:00:00+07:00
```

### 17.3. Import File into Staging

From `psql`, run a single-line `\copy` command:

```text
\copy staging.import_customers_demo_raw (customer_code_text, email_text, credit_limit_text, created_at_text) FROM 'C:/data/import_customers.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
```

The file is read from the machine running `psql`. If using SQL `COPY FROM`, the path is on the database server.

### 17.4. Validate Data

Find missing customer codes:

```sql
SELECT source_row_no, customer_code_text
FROM staging.import_customers_demo_raw
WHERE NULLIF(trim(customer_code_text), '') IS NULL;
```

Find malformed credit limits:

```sql
SELECT source_row_no, credit_limit_text
FROM staging.import_customers_demo_raw
WHERE credit_limit_text IS NULL
   OR trim(credit_limit_text) !~ '^[0-9]+([.][0-9]{1,2})?$';
```

Find missing creation timestamps:

```sql
SELECT source_row_no, created_at_text
FROM staging.import_customers_demo_raw
WHERE NULLIF(trim(created_at_text), '') IS NULL;
```

These checks only verify missing values and string shapes for a few fields. Add checks for valid dates, numeric bounds, email rules, duplicate codes, and business rules.

### 17.5. Load Target Table After Validation

Once all rows pass checks:

```sql
BEGIN;

INSERT INTO public.import_customers_demo (
    customer_code,
    email,
    credit_limit,
    created_at
)
SELECT
    trim(customer_code_text),
    NULLIF(trim(email_text), ''),
    trim(credit_limit_text)::NUMERIC(12, 2),
    trim(created_at_text)::TIMESTAMPTZ
FROM staging.import_customers_demo_raw
ORDER BY source_row_no;

COMMIT;
```

If duplicate codes or casting errors exist, the transaction fails and must be handled. In a production pipeline, separate validation into explicit results, record per-row errors, and load only valid rows per policy.

### 17.6. Reconcile

```sql
SELECT COUNT(*) AS staged_rows
FROM staging.import_customers_demo_raw;

SELECT COUNT(*) AS imported_rows
FROM public.import_customers_demo;
```

In real systems, target tables already contain prior data, so do not compare the total target table count against the file's row count. Reconcile by batch ID or the current batch's source keys.

## 18. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Guessing encoding | Vietnamese text garbled or characters lost | Specify UTF-8 and check bytes/BOM |
| Splitting CSV with `split` | Breaks when fields contain delimiters, quotes, or newlines | Use a standard CSV parser |
| Failing to distinguish NULL from empty string | Loss of missing-value semantics | Define NULL markers and test |
| Letting spreadsheets infer types | Lost leading zeros, altered dates or precision | Define schemas and import with explicit types |
| Ambiguous date strings | Swapped day and month | Use ISO 8601 and explicit timezones |
| Locale-dependent decimal numbers | Wrong monetary amounts or values | Standardize decimal separators and NUMERIC |
| Importing directly into main tables | One error can disrupt operational data | Use staging and validation |
| Lacking batch IDs | Hard to retry and reconcile | Attach batch IDs / source row numbers |
| Non-idempotent file reruns | Duplicate records or wrong overwrites | Unique keys, rule-governed upserts |
| Exporting with `SELECT *` | Exposes unnecessary columns and inflates payloads | Explicitly select columns per purpose |
| Using CSV as sole backup | Loses schemas, permissions, and database objects | Use `pg_dump`/dedicated backup tools |
| Trusting CSV quoting against formula injection | File may execute formulas when opened in spreadsheets | Neutralize untrusted text cells |
| Confusing `COPY` and `\copy` | Wrong file path or permissions machine | Distinguish server-side vs. client-side |
| Ignoring post-import errors | Batches silently missing or corrupting data | Reconcile row counts, rejected rows, and checksums |

## 19. Reliable Import/Export Design Process

### Step 1. Identify Data Purpose and Owners

Who sends, who receives, what is the data used for, what scope is permitted, and who owns error resolution?

### Step 2. Define the Data Contract

Finalize schema, encoding, format, NULLs, timezones, decimals, units, keys, and versioning.

### Step 3. Choose the Format

- CSV for simple tables and broad tool support.
- JSON/JSONL for objects, APIs, and nested data.
- Parquet for columnar analytics and large batches.
- SQL dump for PostgreSQL backup/restore.
- Choose another format if the target system has its own contract.

### Step 4. Import or Export Through Controlled Paths

Use staging, `COPY`/`\copy`, or suitable ETL pipelines. Select only needed columns and rows. Secure files and access rights.

### Step 5. Validate Encoding, Format, and Types

Verify bytes, headers, column counts, quotes, NULLs, dates/times, precision, units, and domain values.

### Step 6. Apply Constraints and Handle Errors

Distinguish syntax errors, type errors, business errors, duplicates, and referential errors. Quarantine bad records; never silently ignore them.

### Step 7. Reconcile and Record Batch Metadata

Compare row counts, control totals, checksums, inserted/updated/rejected counts, and completion status.

### Step 8. Monitor and Improve

Measure duration, bytes, I/O, WAL, memory, error rates, and storage costs. Update contracts whenever schemas change.

## 20. Self-Check Exercises

### Exercise 1. CSV and Leading Zeros

A CSV file contains customer code `000125`. A spreadsheet tool opens it and displays `125`.

**Question:** What is the cause and how do you avoid it?

**Answer:** The tool inferred numeric type and converted the code to a number. Customer codes are identifiers and must remain text; import with an explicit schema and avoid opening/re-saving through tools that auto-cast types.

### Exercise 2. Encoding

Vietnamese names display as strange characters after import.

**Question:** What should be checked before replacing characters?

**Answer:** Identify the file's actual encoding, client/server encodings, BOM presence, and decoding step. Decode bytes using the right encoding; changing fonts or replacing characters cannot repair mojibake.

### Exercise 3. NULL and Empty Strings

In CSV, a blank cell can carry two meanings.

**Question:** What is needed to distinguish them?

**Answer:** Define an explicit NULL marker such as `\N` and quoting rules for empty strings. Test both the parser and target database to confirm unquoted NULL markers differ from quoted empty strings.

### Exercise 4. Ambiguous Dates

A source sends `04/05/2026`.

**Question:** Can you safely assume it means May 4?

**Answer:** Not without knowing the locale. A contract specifying day/month order or requiring ISO 8601 is needed.

### Exercise 5. Timestamps Without Timezone

A source sends `2026-12-15 09:30:00`, while the target column is `timestamptz`.

**Question:** What must be determined?

**Answer:** The timezone of the source timestamp. Without an offset, the database relies on session `TimeZone` or external rules; specify the timezone explicitly before conversion.

### Exercise 6. Numeric

A source sends `1.250,50` using dot thousands separators and a comma decimal separator.

**Question:** Why can't you cast directly to NUMERIC?

**Answer:** The string does not follow the contract's standard dot-decimal format. Parse using source locale, normalize to `1250.50`, check units and precision, and then cast.

### Exercise 7. COPY and \copy

A user runs `COPY FROM 'C:/data/file.csv'` while the PostgreSQL server runs on Linux.

**Question:** Why is the file not found?

**Answer:** `COPY` reads paths on the database server, not the Windows client machine. Use `\copy` in `psql` to read client-side files, or place the file on the server with proper permissions.

### Exercise 8. Staging

A file has 100,000 rows, one of which has an invalid date.

**Question:** Why is text-based staging helpful?

**Answer:** It ingests raw data without immediate type casting, identifies the failing line, preserves source values, and quarantines bad records. Type conversion and loading into main tables happen only after validation.

### Exercise 9. Missing Fields in JSON

One object omits `credit_limit`; another has `credit_limit: null`; another has `0`.

**Question:** Can all three cases be treated identically?

**Answer:** No. Omitted fields, explicit `null`, and `0` can carry distinct meanings. The contract must define defaults and requiredness.

### Exercise 10. Exporting CSV

A customer name starting with `=HYPERLINK(...)` is exported to CSV and opened in a spreadsheet.

**Question:** Does CSV quoting provide sufficient protection?

**Answer:** No. Quoting protects CSV structure, yet does not necessarily prevent spreadsheets from interpreting cells as formulas. Neutralize untrusted text according to the recipient tool and test.

### Exercise 11. Re-Running Imports

A batch imported successfully, yet the job timed out before updating completion status. The job retries.

**Question:** What design prevents duplicate records?

**Answer:** Idempotency via source keys/unique constraints, batch IDs, processing state tracking, and rule-governed upserts. Never rely on a job running only once.

### Exercise 12. CSV and Backups

A team proposes exporting CSVs of all tables to replace PostgreSQL backups.

**Question:** What is missing?

**Answer:** CSV does not preserve full schemas, indexes, constraints, triggers, sequences, views, functions, permissions, or metadata. Use dedicated backup tools such as `pg_dump`/`pg_restore` and test restores.

## 21. Summary

Data import and export are controlled transformation workflows across systems. To preserve data meaning, specify format, encoding, NULLs, types, units, timezones, error rules, and permission scopes from the start.

- **CSV** is convenient for tables yet requires defining delimiter, quote, escape, header, and NULL rules; never split strings blindly by commas.
- **JSON/JSONL** preserve object structures better, yet require clear schemas, numeric representations, omitted-field handling, and null rules.
- **UTF-8 and Unicode** support consistent text exchange; check BOMs, mojibake, and normalization.
- **Dates/times, numbers, and identifiers** must convert per contract; use ISO 8601, explicit offsets, NUMERIC for exact decimals, and text for codes with leading zeros.
- **Staging and validation** preserve source data, quarantine errors, and load only valid records into operational tables.
- **COPY and \copy** both provide fast import/export, yet read/write files on opposite sides.
- **Exports require security**: select authorized columns, limit scope, protect files, and guard against CSV formula injection.
- **Reconciliation and idempotency** confirm batch completeness and allow safe reruns.
- **Backups differ from exchange files.** Use dedicated backup/restore tools to preserve schemas and database objects.

A well-designed import/export pipeline ensures transferred data is **accurately typed, semantically faithful, traceable, reconcilable, and protected throughout transit**.
