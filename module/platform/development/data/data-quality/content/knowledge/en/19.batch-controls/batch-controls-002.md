# Checking Files, Structure, and Signs of Incomplete Ingestion Batches

## Learning Objectives

After this lesson, learners can:

1. Clearly define **ingestion batch**, **manifest**, **file**, **partition**, **logical record**, **record version**, **cutoff**, and the states required before publishing data.
2. Verify **existence, identity, version, size, checksum, format, encoding, schema, header, and readability** of files; distinguish signs of *in-progress uploads* from finalized files.
3. Detect ingestion batches that are **missing files, missing partitions, short on records, missing periods, holding the wrong version, containing duplicate/unexpected files**, or only partially loaded even when some files pass checks.
4. Design **controls across manifest → file → logical record → batch → data product**, avoiding passing a single file and concluding the entire batch is complete.
5. Correctly interpret **completeness, validity, timeliness, consistency, uniqueness, and accuracy** within batch controls; never treat a parseable file as business-accurate data.
6. Practice **PostgreSQL** to store expected file manifests, actual observed files, check statuses, counts, errors, and evidence; implement queries to find missing/extra/duplicate files, checksum/schema mismatches, missing records, and batches ineligible for publication.
7. Practice **Java 17+** using NIO, SHA-256, strict UTF-8 decoding, and contract-bounded CSV structure checks; clearly define when dedicated parser libraries are required.
8. Build **runbooks, alerts, idempotency, retries, backfills, security, lineage, and tests** to detect, isolate, and recover incomplete batches in an auditable manner.

**Context:** This lesson belongs to the **Batch Controls** chapter of the **DATA_QUALITY** module. The module focuses on evaluating data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking format alone; learners practice data profiling, rules/metrics, anomaly detection, error record handling, pipeline monitoring, and quality control with **SQL/Java**. The direct topic is **checking files, structure, and signs of incomplete ingestion batches**.

**Principle:** *One readable file does not guarantee the batch is complete; a batch with the right number of files does not guarantee each file has complete content; and technical content completeness does not mean business values are accurate.* Conclusions must rest on an **independent expectation list**, source evidence, and a clear **cutoff**.

## 1. Opening Scenario: All Loaded Files Are Valid, Yet the Batch Is Incomplete

A sales system receives daily data for `2026-12-09` from three sources:

| Expected file per finalized manifest | Source | Period/partition | Expected logical records |
| --- | --- | --- | ---: |
| `web-orders-20261209.csv` | WEB | 2026-12-09 | 5,000 |
| `pos-orders-20261209.csv` | POS | 2026-12-09 | 3,000 |
| `partner-orders-20261209.csv` | PARTNER | 2026-12-09 | 2,000 |
| **Entire batch** | | | **10,000** |

At cutoff `2026-12-10 07:00:00+07:00`, ingestion records:

| Observed file | Header/UTF-8/CSV | Checksum vs manifest | Readable records | Status |
| --- | --- | --- | ---: | --- |
| WEB | PASS | PASS | 5,000 | COMPLETE |
| POS | PASS | PASS | 3,000 | COMPLETE |
| PARTNER | File not arrived | Cannot check | 0 | MISSING |

If you only run:

```sql
SELECT COUNT(*) FROM files_loaded WHERE parse_status = 'PASS';
-- 2
```

and report `"100% loaded files valid"`, the system creates an illusion of high quality. The two received files **are both valid**, yet **the overall batch only has 8,000/10,000 expected logical records** (under approved manifest conditions). The PARTNER file has not arrived and **must not be counted as a file with 0 errors**.

\[
\text{File coverage}=\frac{2}{3}\approx66.67\%,
\qquad
\text{Record coverage per manifest}=\frac{8000}{10000}=80\%.
\]

Because `expected_files=3` and `observed_verified_files=2`, the decision should be **`INCOMPLETE_BATCH`** or **`NOT_READY`** per release policy, even though all 8,000 received rows parsed successfully. If this is a financial report requiring all three sources, **publication must be blocked**. For a dashboard allowing provisional data, label it **`PARTIAL/PROVISIONAL`**, with clear scope and missing-source evidence; never name the output as a complete snapshot.

### 1.1. Harder Case: All Three Files Present, but 200 Records Missing

Suppose PARTNER eventually arrives; the file keeps valid CSV structure and parses cleanly, yet contains only **1,800 rows** instead of 2,000. The manifest and checksum must be interpreted properly:

- If the manifest finalized **size/checksum for the exact 2,000-row file** and the actual checksum differs, the file shows signs of **truncation/wrong version/tampering**.
- If the manifest has only an expected count **without a checksum** or the producer issued a mismatched manifest, compare record counts and investigate the producer; do not assume "truncated file" without byte-level proof.
- If the actual file has 2,000 physical lines yet the parser produces 1,800 logical records, check **multiline CSV, blank lines, record rejection, and counting rules**.

The supported conclusion is **`RECORD_COUNT_MISMATCH`** or **`STRUCTURE_ERROR`** per specific evidence—**never** infer "200 customers were definitely lost" if grain and manifest are not yet aligned.

### 1.2. Three Different Meanings of "Done"

| Level | Condition to conclude | What is not yet proven |
| --- | --- | --- |
| **File arrived** | Object/message is observable and has a locator | Whether upload finished or content is valid |
| **File verified** | Version/size/hash/format/schema/parse/record count pass contract | Whether the batch has all other expected files |
| **Batch complete** | Manifest finalized, all expected files/partitions checked, reconciliation passed, dependencies ready | Whether every business value in each row is accurate |

**Never treat `file_exists=true` as `batch_complete=true`.**

## 2. Concepts and Units of Control

| Concept | Operational definition | Example |
| --- | --- | --- |
| **Logical batch** | A dataset identified by period key, source, scope, and version | All orders for 2026-12-09 |
| **Batch ID** | Unique identifier for an intentional release/receipt | `orders-20261209-source-v1` |
| **Manifest** | List of expected sources/files/partitions and conditions | Three expected files, counts, and digests |
| **Expected file** | Source object required by the manifest | `partner-orders-...csv` |
| **Observed object** | The actual file version observed | Object version `V5` in storage |
| **File identity** | Namespace + logical file key + immutable object version/digest | `partner/v5/2026-12-09` |
| **Physical line** | Line of text delimited by line breaks | Differs from CSV logical record with quoted newlines |
| **Logical record** | Unit of data parsed per contract | One order in CSV/JSONL |
| **Record version** | A specific version of a source record | `order-9@batch-v2` |
| **Partition/period** | Expected unit by source/calendar | `source=POS, business_date=2026-12-09` |
| **As-of/cutoff** | Point in time defining eligible data and source versions | 07:00 on Dec 10 at +07 |
| **Watermark** | Progress milestone of processed events with defined semantics | Max event time confirmed by producer |
| **Finalization** | Source declares manifest/file set closed | `FINALIZED` with authority |
| **Gate** | Mandatory condition with outcome and evidence | `expected_file_count = verified_file_count` |

### 2.1. Source of Truth for "Expected" Must Be Independent

Common mistake:

```text
expected_files = count(files_that_arrived)
received_files = count(files_that_arrived)
=> always 100%
```

An expected manifest must come from a **source contract, delivery schedule, expected partition table, or authoritative control source**, never computed from whichever files happened to arrive and then treated as the complete list.

A manifest should carry `manifest_version`, `source_owner`, `valid_from`/`recorded_at` or snapshot, status `DRAFT/FINALIZED/REVOKED`, deadline, and source evidence. If the manifest **is missing or not FINALIZED**, do not conclude the batch is complete even if 3 files happen to be present. You may tentatively mark `MANIFEST_NOT_READY` and continue ingesting provisionally.

### 2.2. Grain of Record Counts

Suppose a CSV contains:

```text
3 physical lines
1 header
1 logical record with multiline quoted note (2 physical lines)
```

Running `wc -l` cannot accurately tell the number of logical records. Similarly:

- A Kafka record can carry **one** business event or a batch containing an **array of many events**.
- A Parquet row group can contain thousands of logical rows; row group count is not row count.
- An API page can return a list of many objects with a pagination token.
- A payment can have multiple retry attempts, whereas the batch manifest counts **logical payments**.

Explicitly record `record_count_kind` such as `CSV_LOGICAL_ROWS_EXCLUDING_HEADER`, `PARQUET_ROWS`, `EVENTS`, or `DISTINCT_BUSINESS_ENTITIES`; compare counts **only when they share the same semantics**.

## 3. Required Inspection Layers

```mermaid
flowchart TD
    A["Expected manifest + source contract"] --> B{"Manifest FINALIZED?"}
    B -->|"No"| N["MANIFEST_NOT_READY"]
    B -->|"Yes"| C["Resolve expected file identities"]
    C --> D["Observe immutable file versions"]
    D --> E{"All expected files/partitions present?"}
    E -->|"No"| M["INCOMPLETE_BATCH + evidence"]
    E -->|"Yes"| F["Bytes size/hash/compression/encoding"]
    F --> G{"File identity + integrity valid?"}
    G -->|"No"| Q["FILE_INTEGRITY_FAILURE"]
    G -->|"Yes"| H["Structure/schema/parser/readability"]
    H --> I{"Schema and parse pass?"}
    I -->|"No"| R["STRUCTURE_ERROR / quarantine"]
    I -->|"Yes"| J["Logical rows + trailer/manifest counts"]
    J --> K{"Counts and reconciliation pass?"}
    K -->|"No"| S["COUNT_MISMATCH"]
    K -->|"Yes"| L["Check every source and batch gate"]
    L --> T{"All applicable gates ready/pass?"}
    T -->|"No"| U["BLOCKED / NOT_READY"]
    T -->|"Yes"| V["ELIGIBLE_TO_PUBLISH"]
```

**Execution order does not have to be strictly sequential in the engine**: some checks can run in parallel. However, when concluding, **every mandatory control and its evidence must be evaluated**; never "pass a file" to bypass manifest status or reconciliation.

### 3.1. Condition Groups

| Group | Check | Failure outcome |
| --- | --- | --- |
| Availability | Did expected file/partition arrive by cutoff? | `MISSING_EXPECTED_FILE` |
| Identity | Correct object version, source, business date, logical key? | `WRONG_FILE_VERSION` or `UNEXPECTED_FILE` |
| Integrity | Byte size, SHA-256, declared compression, checksum match? | `CHECKSUM_MISMATCH`, `SIZE_MISMATCH` |
| Serialization | Does the file actually decompress, decode, and parse? | `DECOMPRESSION_FAILURE`, `INVALID_UTF8` |
| Schema | Header/field names/count/order/types/schema version? | `SCHEMA_MISMATCH` |
| Completeness | Row count, partitions, trailer count, expected keys? | `RECORD_COUNT_MISMATCH` |
| Uniqueness | File duplicates, duplicate record IDs, replays? | `DUPLICATE_FILE_VERSION`, `DUPLICATE_RECORD` |
| Referential/Consistency | Foreign-key references, source-control totals? | `ORPHAN_REFERENCE`, `RECONCILIATION_DELTA` |
| Timeliness | File/record arrived before deadline, watermark? | `LATE_FILE`, `MISSING_PERIOD` |
| Publication | All evidence finalized and no mandatory failures? | `BLOCKED`, `INDETERMINATE` |

**One file can have multiple findings.** For instance, a file arrives late and has a checksum mismatch: store both reason codes with source/evidence, not a single `"bad batch"` string.

## 4. Checking File Identity and Integrity

### 4.1. Name and Path Are Not Enough to Identify a Version

Two uploads can share the same name:

```text
s3://landing/orders-20261209.csv  version V1, digest abc...
s3://landing/orders-20261209.csv  version V2, digest def...
```

If ingestion only reads `latest`, re-running after a partner overwrite yields **different** results despite the same logical filename. Store **immutable version ID**, checksum, source namespace, and source manifest version. An HTTP URL without versioning needs an **authorized snapshot/copy with checksum** upon receipt—never trust filenames as historical identifiers.

### 4.2. File Size and Checksum Answer Different Questions

- **Size match:** Byte count equals the manifest declaration; helps detect many truncation/version errors, yet **does not prove identical bytes**.
- **SHA-256 match:** Content bytes match the authenticated digest belonging to the exact expected manifest; detects byte alterations, though **does not prove business accuracy**.
- **ETag:** Can identify an object in some systems, yet **never assume ETag equals MD5** (multipart/encryption/provider semantics vary).
- **Footer/trailer count:** Helps verify structure/record counts per contract; still requires the manifest and proof of the right file version.

Hashes have evidentiary value only if the expected digest comes from an **authenticated source**, is bound to the **correct manifest/version**, and uses consistent digest rules: hashing **compressed bytes** differs from hashing **decompressed bytes**. Never compare a plaintext SHA-256 checksum against the digest of a `.gz` file.

### 4.3. Avoiding Reading Files Still Being Written

A newly appearing file with growing size must not be published yet. Strategies:

1. **Upload to staging then atomically rename/commit** where storage supports it; include only finalized objects in the manifest.
2. Use a **completion marker/_SUCCESS** with a clear contract: the marker is created only after all files and metadata are durable.
3. Use a **finalized manifest** issued by the producer after computing size, checksum, and row counts.
4. If only a file share without atomicity guarantees is available, observe metadata stability over a designed interval; this is a **weak heuristic** and cannot replace reliable file-closing signals.
5. After producer finalization, **re-verify** bytes/metadata and persist the immutable version.

**Stable file size does not prove upload completion.** A producer may pause and resume; a producer contract or completion signal is required. Similarly, an existing file with size=0 is valid only if the manifest and policy confirm an empty dataset.

### 4.4. Empty Files and Periods with Zero Transactions

| Manifest/period | Actual file | Supportable conclusion |
| --- | --- | --- |
| Period confirmed expected 0 logical rows | 0-row file with valid schema | `PASS_EMPTY` if contract permits |
| Period expected 2,000 rows | 0-byte file | `SIZE/ROW_COUNT_MISMATCH` |
| No expected manifest yet | 0-byte file | `INDETERMINATE`, do not auto-PASS |
| Period requires no file per finalized schedule | No file | `NOT_APPLICABLE` with evidence |
| File not arrived past deadline | No file | `MISSING_EXPECTED_FILE` / timeliness |

**Never do `COALESCE(expected_count,0)`** and turn "unknown expectation" into "expected 0."

## 5. Checking Structure: CSV, JSONL, Parquet, and Compressed Formats

### 5.1. CSV — Do Not Use Physical Line Counts as Logical Records

CSV can contain commas inside quotes and newlines inside fields:

```csv
order_id,amount_minor,comment
O-001,10000,"Customer said: ""deliver later""."
O-002,20000,"Two-part delivery,
do not count as new record."
```

This contains **2 logical data records** after the header despite extra physical lines inside quoted fields. For CSV, verify:

- Agreed encoding: strict UTF-8, BOM per contract.
- Delimiter (`,`/`;`/tab`), quote `"`, doubled-quote escaping, CR/LF, and final newline.
- Header: column names, column count, order (if positional), duplicate names, casing, whitespace.
- Each logical record has the exact field count after parsing, including empty trailing fields.
- Type parsing: dates/times, integers, decimals, currency, booleans per policy.
- Record count **excluding header**, with consistent handling of blank lines, comments, and trailers.
- Schema version: column changes require a contract/version rather than silently ignoring them.

**Never parse CSV with `line.split(",")`.** It breaks on commas inside quoted fields or embedded newlines. Also avoid "lenient" libraries that silently drop bad rows without saving reasons/source locators.

### 5.2. JSONL/NDJSON

Suppose the contract specifies **each physical line is an independent JSON object**:

```json
{"order_id":"O-001","amount_minor":10000}
```

This is a valid line. However:

- A JSONL file is not a JSON array; each line must parse independently without concatenating objects lacking boundaries.
- A JSON string containing a literal unescaped newline inside the string is **invalid JSONL**; embedded newlines in content must be escaped as `\n`.
- Check missing keys, type mismatches, nullability, duplicate JSON keys per parser policy, and schema version.
- With permissive JSON parsers, two `"amount"` keys may silently overwrite one value; decide to reject/warn and ensure evaluators agree.
- Reconcile logical record counts from a **verified parser** rather than `number_of_lines` alone when blank/comment lines are disallowed.

### 5.3. Parquet / Avro and Schema-Bearing Formats

For Parquet:

- Verify file magic/signatures and footer metadata, readability of row groups, compressed pages, and declared schema.
- Verify logical/physical types, nullable/required, precision/scale, timestamp semantics, and field IDs if present.
- Compare metadata `row_count` against rows read/checked and the expected manifest per contract; metadata itself can be untrusted.
- A Parquet file **with a valid footer** can still contain corrupt pages/encoding issues; choose full verification/page checks or sampling under a risk policy.

For Avro/Schema Registry:

- Verify writer/reader schema compatibility, schema ID/version, and nullable/default semantics.
- Do not treat "backward compatible" schema as guaranteeing all business rules still hold.

Because APIs/libraries for Parquet, Avro, and compressed formats depend on versions and runtimes, this lesson uses **verification contracts** rather than fabricating a "pure JDK" parser for formats that require dedicated libraries.

### 5.4. GZIP/ZIP and Decompression Risks

- Confirm actual format via file signatures/headers and appropriate decoders, not just `.gz` extensions.
- Verify the checksum of the **compressed object** before decompression if the manifest defines it that way.
- Cap decompressed size, entry count, depth, duration, and field/record limits to defend against decompression bombs.
- For ZIP, block path traversal (`../`), absolute entry paths, symlinks, and extraction outside the sandbox.
- If only metadata was read without decompressing and parsing, do not mark `FILE_VERIFIED` at the "full content" level.

**Never execute or open executables or macros from unknown source files.** Process only allowed file types under sandboxing and least privilege.

## 6. Signs of an Incomplete Ingestion Batch

A batch can be incomplete across many dimensions:

| Sign | Which expected source to compare against? | Classification |
| --- | --- | --- |
| Missing an expected file | Finalized file manifest | `MISSING_EXPECTED_FILE` |
| File present but not finalized | Producer completion marker / manifest | `UPLOAD_NOT_FINALIZED` |
| Right filename, wrong version/hash | Manifest version + digest | `WRONG_VERSION` / `CHECKSUM_MISMATCH` |
| File has 1,800 instead of 2,000 rows | Expected logical row count | `RECORD_COUNT_MISMATCH` |
| Missing partition by country/day | Expected partition calendar/source contract | `MISSING_PARTITION` |
| Repeated/retried file counted twice | Qualified file/record identity | `DUPLICATE_FILE_DELIVERY` |
| Unlisted file present | Expected manifest + source scope | `UNEXPECTED_FILE` |
| Trailer says 2,000, parser gets 1,900 | Trailer/line parser/schema | `TRAILER_COUNT_MISMATCH` |
| Header field count changes abruptly | Schema registry/approved contract | `SCHEMA_MISMATCH` |
| CSV has header only, expected records >0 | Expected count + schema | `EMPTY_DATA_FILE` |
| Latest watermark behind deadline | Expected event-time/watermark contract | `WATERMARK_LAG` |
| A tenant does not appear | Tenant/partition manifest | `TENANT_COVERAGE_GAP` |
| Processed output short vs accepted input | Input/output ledger + quarantine counts | `PIPELINE_RECONCILIATION_GAP` |
| Source rows arrive after as-of | Valid as-of snapshot | `LATE_ARRIVAL` |

### 6.1. Do Not Count Arrived Files as the Denominator

A proper metric should report:

\[
\text{Verified File Coverage}
=\frac{\#\text{expected logical files with one validly verified version}}
{\#\text{expected logical files in finalized manifest}}.
\]

If the denominator is unknown or the manifest is not finalized, the result is **`INDETERMINATE`**, not 100%. If a source can legitimately emit 0 files on a holiday, use policy/calendar and evidence to decide `NOT_APPLICABLE`, never dividing by 0.

### 6.2. Input, Rejected, Published, and Lost Rows Must Reconcile

A useful invariant when sets are defined **mutually exclusively** at the same grain:

\[
\text{Captured Logical Records}
=\text{Accepted Records}
+\text{Quarantined Records}
+\text{Pending/Evaluation-error Records}.
\]

Similarly, after release decisions:

\[
\text{Accepted Records}
=\text{Published}
+\text{Held For Release}
+\text{Explicitly Excluded By Policy}.
\]

**Condition:** Statuses are measured at the **same snapshot/cutoff** and each record version belongs to exactly one bucket at that time. If there are multiple retries, output versions, or multiple findings per record, reconcile by **distinct record identities**, never summing attempts or findings.

**Do not use this invariant to hide records that were never captured.** A separate **expected vs captured** reconciliation layer based on the manifest/source ledger is required.

## 7. State Machines for Batches and Files

**Do not use a single `is_loaded` boolean.** Loading into staging, passing hash checks, and publishing data to downstream consumers are **distinct events**.

### 7.1. Recommended File States

| Status | Condition to record | Considered verified? |
| --- | --- | --- |
| `EXPECTED` | Listed in finalized expected manifest | Not yet |
| `NOT_OBSERVED` | No object version seen by cutoff | Not yet |
| `RECEIVING` | Uploading or lacking completion signal | Not yet |
| `OBSERVED` | Has source locator/version and received_at | Not yet |
| `INTEGRITY_CHECKED` | Size/digest/identity checked | Not yet, if structure unchecked |
| `STRUCTURE_CHECKED` | Decoder/parser/schema checked | Not yet, if record count unchecked |
| `VERIFIED` | All required file gates pass with full evidence | Yes |
| `REJECTED` | Verification error and policy requires blocking | No |
| `EVALUATION_ERROR` | Check job failed; data not yet concluded | No |
| `REFERENCE_NOT_READY` | Contract/reference unavailable to conclude | No |
| `SUPERSEDED` | Old version replaced by new version | Do not substitute for new version unless verified |

**States must carry `outcome/reason codes` rather than replacing them.** A file with `SIZE_MISMATCH` and `INVALID_UTF8` has current state REJECTED, while both findings must be stored separately.

### 7.2. Recommended Batch States

```mermaid
flowchart TD
    A["BATCH_EXPECTED"] --> B["COLLECTING"]
    B --> C{"Manifest and completion signal ready?"}
    C -->|"No"| N["NOT_READY / WAITING_SOURCE"]
    C -->|"Yes"| D["VERIFYING_FILE_SET"]
    D --> E{"Missing/extra/conflicting files?"}
    E -->|"Yes"| F["INCOMPLETE_OR_CONFLICTING"]
    E -->|"No"| G["VERIFYING_CONTENT"]
    G --> H{"Any confirmed gate fail?"}
    H -->|"Yes"| I["BLOCKED"]
    H -->|"No"| J{"Any required gate unknown/error?"}
    J -->|"Yes"| K["INDETERMINATE"]
    J -->|"No"| L["READY_FOR_RELEASE_APPROVAL"]
    F --> M["Recover/backfill -> new version"]
    I --> M
    K --> M
    M --> D
    L --> O["PUBLISHED by separate controlled action"]
```

Some systems must block immediately upon detecting **one mandatory failure**, while preserving all pending conditions. For example, `PARTNER file missing` and `WEB checksum failed` ⇒ batch **BLOCKED/INCOMPLETE** with **two reasons**. When PARTNER arrives later, do not overwrite the old result; create a new run and link `supersedes_run_id` if needed.

### 7.3. "At Cutoff" vs. "Done Now"

Suppose batch `2026-12-09` has deadline `2026-12-10 07:00 +07`, yet PARTNER arrives at `07:35`:

- **Snapshot at 07:00 deadline:** PARTNER absent, outcome `MISSING_EXPECTED_FILE/LATE`, SLA failed.
- **Snapshot at 07:40:** PARTNER present and verified, batch may be **content-complete**, yet the **late arrival event still exists** for timeliness metrics.
- **Looking only at a latest table:** you might see three VERIFIED files and assume zero historical errors. Store `observed_at, available_at, as_of` and state-event history.

For financial data, a backfill altering monetary totals of a published period may require **adjustment/reconciliation and downstream notification**; never silently mutate the target table and call it "complete."

## 8. Designing Batch Manifests and Evidence

A minimal batch-level manifest can be described as:

```json
{
  "batch_id": "orders-20261209-v1",
  "manifest_version": "manifest-v3",
  "manifest_state": "FINALIZED",
  "source_owner": "sales-data-producer",
  "business_date": "2026-12-09",
  "source_timezone": "Asia/Ho_Chi_Minh",
  "expected_file_count": 3,
  "expected_logical_record_count": 10000,
  "record_count_kind": "CSV_LOGICAL_DATA_RECORDS",
  "deadline": "2026-12-10T00:00:00Z",
  "files": [
    {
      "file_id": "WEB",
      "source_system": "WEB",
      "object_version": "web-object-v1",
      "format": "CSV",
      "encoding": "UTF-8",
      "schema_version": "orders-csv-v2",
      "expected_records": 5000,
      "expected_size_bytes": null,
      "expected_sha256": null
    },
    {
      "file_id": "POS",
      "source_system": "POS",
      "object_version": "pos-object-v1",
      "format": "CSV",
      "encoding": "UTF-8",
      "schema_version": "orders-csv-v2",
      "expected_records": 3000,
      "expected_size_bytes": null,
      "expected_sha256": null
    },
    {
      "file_id": "PARTNER",
      "source_system": "PARTNER",
      "object_version": "partner-object-v1",
      "format": "CSV",
      "encoding": "UTF-8",
      "schema_version": "orders-csv-v2",
      "expected_records": 2000,
      "expected_size_bytes": null,
      "expected_sha256": null
    }
  ]
}
```

In this JSON, `expected_size_bytes=null` and `expected_sha256=null` mean **the example manifest lacks values for integrity comparison**. They **do not** mean actual size/hash equals 0 and **must not pass size/hash gates**. In production, if the contract requires size/hash, the manifest must contain verified values or return `REFERENCE_NOT_READY` for that gate.

**Deadline in JSON:** `2026-12-10T00:00:00Z` corresponds to `07:00:00+07:00` in Vietnam. Never use timezone-naive local timestamps for timeliness deadlines, especially with producers across multiple countries.

### 8.1. File-Level Evidence

```json
{
  "evaluation_run_id": "batch-check-20261210-0700-v1",
  "batch_id": "orders-20261209-v1",
  "manifest_version": "manifest-v3",
  "expected_file_id": "PARTNER",
  "file_identity": null,
  "source_locator": null,
  "object_version": null,
  "verification": {
    "availability": "MISSING",
    "integrity": "NOT_EVALUATED",
    "structure": "NOT_EVALUATED",
    "record_count": "NOT_EVALUATED"
  },
  "reason_code": "MISSING_EXPECTED_FILE",
  "expected_records": 2000,
  "observed_records": null,
  "as_of": "2026-12-10T00:00:00Z",
  "owner": "partner-ingestion"
}
```

**`observed_records=null` differs from 0**: there is no file to count, not a "valid file containing 0 rows." For record coverage at cutoff, you can count **0 records received from PARTNER**, while retaining the `MISSING_FILE` label and **not treating that 0 as a completed content check**.

### 8.2. Batch-Level Evidence

```json
{
  "batch_id": "orders-20261209-v1",
  "evaluation_run_id": "batch-check-20261210-0700-v1",
  "source_manifest_version": "manifest-v3",
  "expected_files": 3,
  "verified_files": 2,
  "missing_expected_files": 1,
  "expected_logical_records": 10000,
  "observed_verified_logical_records": 8000,
  "unverified_observed_records": 0,
  "unexpected_files": 0,
  "evaluation_unknown_files": 1,
  "file_coverage_pct": "66.6667",
  "record_coverage_pct": "80.0000",
  "decision": "INCOMPLETE_BATCH",
  "publication_allowed": false,
  "as_of": "2026-12-10T00:00:00Z",
  "evidence_refs": [
    "restricted:manifest-orders-20261209-v3",
    "restricted:file-verification-results-v1"
  ]
}
```

**An approved manifest denominator** is what gives percentages meaning. Never use `SUM(actual_records)` as the expected total; when a file is missing, the ratio falsely becomes 100%.

### 8.3. Security Rules for Manifests and Evidence

Manifests may contain internal paths, partner names, credential-adjacent metadata, or business IDs. Enforce:

- **Access-restricted source refs**, never storing access tokens/passwords in manifest files.
- Access-controlled object version IDs/digests and paths, protected against post-finalization mutation.
- Dashboard evidence exposes only source IDs, rule codes, counts, and need-to-know refs.
- Audit who approved manifests and who requested reruns/releases.
- Retention aligned with source data; avoid duplicating PII in alerts/quarantine logs.

## 9. Reconciliation Formulas and Decision Conditions

### 9.1. File Completeness Is More Than `COUNT(*)`

Given expected file set `E` and observed eligible versions `O` at cutoff:

\[
\mathrm{MissingFiles} = E \setminus \operatorname{logicalKeys}(O),
\]

\[
\mathrm{UnexpectedFiles} = \operatorname{logicalKeys}(O) \setminus E.
\]

If logical file `WEB` has **two object versions both considered current**, the system must not randomly pick one and declare completeness. Check **`duplicate/conflicting versions`**, `supersedes` policy, and completion evidence.

A straightforward batch condition:

```text
manifest finalized and not revoked
AND expected sources/partitions resolved and trusted
AND exactly one eligible finalized file version per expected file
AND all required file gates PASS with full evidence
AND no unexpected/conflicting files (unless explicitly authorized)
AND per-file logical row counts and control totals reconcile
AND batch-level expected vs captured/accepted/rejected reconcile
AND policy/reference/watermark dependencies finalized
=> READY_FOR_RELEASE_APPROVAL
```

**`READY_FOR_RELEASE_APPROVAL` is not `PUBLISHED`.** Release may require owner approval, access checks, transaction/outbox execution, and a separate downstream manifest.

### 9.2. Three Denominators to Report Separately

| Metric | Numerator | Denominator |
| --- | --- | --- |
| **Observed file coverage** | Expected file identities with at least one observed version | Expected logical files in finalized manifest |
| **Verified file coverage** | Expected file identities with exactly one version passing required gates | Expected logical files |
| **Verified record coverage** | Captured logical records from verified expected files | Manifest expected logical records |

With failing files:

- `Observed file coverage` might be 3/3.
- `Verified file coverage` is only 2/3.
- `Verified record coverage` might be 8,000/10,000.

**Never treat record coverage >100% as "great."** It signals broken grain definitions, duplicated data, extra files, or a wrong manifest and requires investigation.

### 9.3. Scores and Gates Are Different Tools

A system might score `completeness_score=99.9/100` on loaded records, yet the hard gate `ALL_EXPECTED_PARTITIONS_PRESENT` **FAILs** because a critical source is missing. No **compensatory averaging** allows ignoring missing files when the contract requires every source.

Conversely, a late file with valid content can pass **integrity/structure**, yet still be blocked by the **timeliness gate** at the SLA cutoff. Separating dimensions clarifies **whether to fix data, recover a source, or adjust operational schedules**.

### 9.4. When `expected_count` Differs from `observed_count`

Do not delete files or records to force counts to match. Investigate in order:

1. Confirm **the same grain and count_kind**.
2. Confirm **manifest version/recorded_at** and who issued the count.
3. Confirm the file is the **correct object version and no longer uploading**.
4. Confirm the parser **did not drop blank/invalid rows** without a rejected count.
5. Reconcile **accepted + quarantined + pending = captured**, over distinct record identities.
6. Check whether **duplicates/retries/late arrivals** inflated or deflated the count.
7. If the manifest count is wrong on the producer side, request a **new manifest correction version**, rather than silently updating the old `expected_count`.

**Never "fix" `record_count` by excluding hard-to-parse rows from the denominator.** That artificially inflates quality metrics and destroys traceability.

## 10. Controlling Temporal Completeness, Watermarks, and Late Batches

### 10.1. Different Clocks Answer Different Questions

```text
business_date     = business period of the orders
event_at          = when the order occurred
producer_at       = when the producer created/sent the file
object_created_at = when storage recorded the object version
received_at       = when ingestion saw the file
available_at      = when the file became usable for evaluation
evaluation_as_of  = cutoff of the check
deadline_at       = SLA committed between producer and downstream
finalized_at      = when the manifest/file set was closed
published_at      = when the data product actually published
```

**Do not use `object_created_at` as business `event_at`.** A file containing Dec 09 data may be uploaded on Dec 10; freshness checks need both event time and availability.

### 10.2. Watermarks Do Not Prove File Completeness

Watermarks carry different semantics depending on the producer/stream processor:

- **Maximum observed event time** only states the newest event seen, without guaranteeing all earlier events arrived.
- **Completeness watermark** issued by an authoritative producer confirming all records before the timestamp were emitted (per contract) is stronger, yet still requires partition/source reconciliation.
- **Processing offset/checkpoint** shows how far the consumer has progressed, without proving messages were durably written to the target.

Thus, never conclude `no_missing_records` solely because `MAX(event_at)` passed the deadline. You need **expected manifests, offset ranges/producer commitments**, and lineage.

### 10.3. Late Batches and Backfill

At the 07:00 cutoff PARTNER is missing; it arrives at 07:35:

| Metric / Verdict | 07:00 | 07:40 |
| --- | --- | --- |
| PARTNER file observed | MISSING | OBSERVED |
| File set complete | NO | Possibly YES if right version |
| Content verified | No | Only YES after hash/schema/count checks |
| Timeliness SLA | FAIL | Still recorded historically as FAIL |
| Release eligibility | NOT_READY | Re-check all batch gates |

To reproduce results, each evaluation must store `source_manifest_id`, `file_versions`, `as_of`, `rule_version`, and `evaluation_run_id`. Never rely on a `latest_status`-only table to answer a report "as of 07:00."

### 10.4. When Is Partial/Provisional Allowed?

An operations dashboard might permit viewing 8,000 WEB+POS rows while PARTNER is still missing. However, it requires:

- `coverage_scope = {WEB, POS}`, with missing source PARTNER explicitly noted.
- `PROVISIONAL/INCOMPLETE` label and downstream usage restrictions.
- Denominator must not change from expected 10,000 to 8,000.
- Owner/policy approval and a schedule for correction/republish notifications.
- The complete post-backfill dataset must create a **new snapshot/release version** if consumers already read the provisional version.

For financial settlement or high-risk data, partial release may be **prohibited**. Technical ability to read 8,000 rows does not confer permission to publish end-of-period numbers.

## 11. PostgreSQL: Designing Manifest, File Version, and Check Tables

The queries use **PostgreSQL** in a lab environment. This is a reference model for hands-on exercises, not full production DDL. In particular, **finalized** tables must be protected against **overwrites** via permissions; real systems require auditing, immutable source references, transactions/outbox, and manifest approval workflows.

### 11.1. Batch Manifest and Expected File Tables

```sql
CREATE TABLE dq_batch_manifests (
    batch_id              TEXT PRIMARY KEY,
    manifest_version      TEXT NOT NULL,
    manifest_state        TEXT NOT NULL
        CHECK (manifest_state IN (
            'DRAFT', 'FINALIZED', 'REVOKED'
        )),
    source_owner          TEXT NOT NULL,
    business_date         DATE NOT NULL,
    deadline_at           TIMESTAMPTZ NOT NULL,
    finalized_at          TIMESTAMPTZ,
    source_manifest_ref   TEXT NOT NULL,
    count_kind            TEXT NOT NULL,
    CHECK (
        manifest_state <> 'FINALIZED'
        OR finalized_at IS NOT NULL
    )
);

CREATE TABLE dq_expected_batch_files (
    batch_id             TEXT NOT NULL
        REFERENCES dq_batch_manifests(batch_id),
    file_key             TEXT NOT NULL,
    source_system        TEXT NOT NULL,
    expected_version     TEXT NOT NULL,
    expected_schema      TEXT NOT NULL,
    expected_encoding    TEXT NOT NULL,
    expected_format      TEXT NOT NULL,
    expected_rows        BIGINT NOT NULL
        CHECK (expected_rows >= 0),
    expected_size_bytes  BIGINT
        CHECK (
            expected_size_bytes IS NULL
            OR expected_size_bytes >= 0
        ),
    expected_sha256      TEXT
        CHECK (
            expected_sha256 IS NULL
            OR expected_sha256 ~ '^[0-9a-fA-F]{64}$'
        ),
    required             BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (batch_id, file_key)
);
```

**Note:** `expected_size_bytes` and `expected_sha256` allow NULL in the schema to simulate incomplete contracts; if the integrity gate is mandatory, **NULL ⇒ insufficient verification evidence**, not PASS. Production should have a policy table specifying required checks per source/format and enforce that finalized manifests populate all required fields.

`count_kind` must be uniformly defined: e.g., `CSV_LOGICAL_DATA_RECORDS_EXCLUDING_HEADER`. If PARTNER uses Parquet and WEB uses CSV, the file-level manifest should store a separate `count_kind`; the example uses one batch-wide kind for simplicity. `expected_rows` represents **logical records**, not raw object lines.

### 11.2. Observed File Versions and Cutoff Check Runs

```sql
CREATE TABLE dq_observed_file_versions (
    batch_id              TEXT NOT NULL
        REFERENCES dq_batch_manifests(batch_id),
    file_key              TEXT NOT NULL,
    object_version        TEXT NOT NULL,
    object_ref            TEXT NOT NULL,
    source_system         TEXT NOT NULL,
    object_state          TEXT NOT NULL
        CHECK (object_state IN (
            'RECEIVING', 'FINALIZED', 'REVOKED'
        )),
    received_at           TIMESTAMPTZ NOT NULL,
    available_at          TIMESTAMPTZ,
    PRIMARY KEY (batch_id, file_key, object_version)
);

CREATE TABLE dq_batch_check_runs (
    check_run_id          TEXT PRIMARY KEY,
    batch_id              TEXT NOT NULL
        REFERENCES dq_batch_manifests(batch_id),
    check_as_of           TIMESTAMPTZ NOT NULL,
    rules_version         TEXT NOT NULL,
    run_state             TEXT NOT NULL
        CHECK (run_state IN (
            'RUNNING', 'FINALIZED', 'FAILED', 'REVOKED'
        )),
    started_at            TIMESTAMPTZ NOT NULL,
    finalized_at          TIMESTAMPTZ,
    UNIQUE (check_run_id, batch_id),
    CHECK (
        run_state <> 'FINALIZED'
        OR finalized_at IS NOT NULL
    )
);

CREATE TABLE dq_file_inspections (
    check_run_id          TEXT NOT NULL,
    batch_id              TEXT NOT NULL,
    file_key              TEXT NOT NULL,
    object_version        TEXT NOT NULL,
    inspection_state      TEXT NOT NULL
        CHECK (inspection_state IN (
            'PASS', 'STRUCTURE_FAIL', 'DECODE_FAIL',
            'EVALUATION_ERROR', 'NOT_EVALUATED'
        )),
    actual_size_bytes     BIGINT
        CHECK (
            actual_size_bytes IS NULL
            OR actual_size_bytes >= 0
        ),
    actual_sha256         TEXT
        CHECK (
            actual_sha256 IS NULL
            OR actual_sha256 ~ '^[0-9a-fA-F]{64}$'
        ),
    actual_schema         TEXT,
    actual_encoding       TEXT,
    actual_format         TEXT,
    parsed_logical_rows   BIGINT
        CHECK (
            parsed_logical_rows IS NULL
            OR parsed_logical_rows >= 0
        ),
    evidence_ref          TEXT,
    inspected_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        check_run_id, batch_id, file_key, object_version
    ),
    FOREIGN KEY (check_run_id, batch_id)
        REFERENCES dq_batch_check_runs(check_run_id, batch_id),
    FOREIGN KEY (batch_id, file_key, object_version)
        REFERENCES dq_observed_file_versions(
            batch_id, file_key, object_version
        )
);
```

**Why tie inspections to a run?** The same file may be re-evaluated by a different parser/rules version. Raw object `V1` stays immutable, while inspections in `run_1` and `run_2` may differ; preserve history and **never overwrite old outcomes**. An `EVALUATION_ERROR` is not proof that source data is invalid.

**Illustrative schema limitations:** It does not yet enforce `dq_observed_file_versions.source_system` matching expected source; the query checks it. Nor does it prevent two versions of the same logical file from both being active at cutoff; the query flags **CONFLICTING_VERSIONS**. A metadata row with `object_state='FINALIZED'` does not replace trustworthy upload-closure proof or permissions protecting object versions from overwrites.

### 11.3. Findings and Publication Decision Tables

To preserve **multiple errors on the same file** rather than just one status:

```sql
CREATE TABLE dq_file_check_findings (
    check_run_id       TEXT NOT NULL
        REFERENCES dq_batch_check_runs(check_run_id),
    file_key           TEXT NOT NULL,
    rule_id            TEXT NOT NULL,
    finding_key        TEXT NOT NULL,
    outcome            TEXT NOT NULL
        CHECK (outcome IN (
            'FAIL', 'REVIEW', 'EVALUATION_ERROR'
        )),
    reason_code        TEXT NOT NULL,
    source_ref         TEXT,
    evidence_json      JSONB NOT NULL DEFAULT '{}'::jsonb,
    evidence_ref       TEXT,
    PRIMARY KEY (
        check_run_id, file_key, rule_id, finding_key
    )
);

CREATE TABLE dq_batch_release_decisions (
    decision_id        TEXT PRIMARY KEY,
    check_run_id       TEXT NOT NULL
        REFERENCES dq_batch_check_runs(check_run_id),
    decision           TEXT NOT NULL,
    reason_code        TEXT NOT NULL,
    evidence_ref       TEXT NOT NULL,
    decided_at         TIMESTAMPTZ NOT NULL,
    actor_ref          TEXT NOT NULL
);
```

File-level status is only a **summary**. `dq_file_check_findings` retains checksum, schema, count, and timeliness details simultaneously. One file can have two or more findings. A release decision requires **authorization, approval, and results from all batch gates**; this simple decision table demonstrates recording decisions/audits and does not publish on its own.

## 12. PostgreSQL: Creating Sample Data with One Missing File

This fixture contains **simulated** metadata, not checksum evidence for real-world files. Digests `repeat('a',64)` and `repeat('b',64)` are syntactically valid hex strings to test **metadata comparison logic**, **not SHA-256 computed over real bytes**. Production must hash immutable source bytes and verify against authenticated manifest digests.

```sql
INSERT INTO dq_batch_manifests (
    batch_id, manifest_version, manifest_state,
    source_owner, business_date, deadline_at,
    finalized_at, source_manifest_ref, count_kind
) VALUES (
    'orders-20261209-v1', 'manifest-v3', 'FINALIZED',
    'sales-producer',
    DATE '2026-12-09',
    TIMESTAMPTZ '2026-12-10 07:00:00+07',
    TIMESTAMPTZ '2026-12-10 06:40:00+07',
    'restricted:orders-manifest-v3',
    'CSV_LOGICAL_DATA_RECORDS_EXCLUDING_HEADER'
);

INSERT INTO dq_expected_batch_files (
    batch_id, file_key, source_system,
    expected_version, expected_schema,
    expected_encoding, expected_format,
    expected_rows, expected_size_bytes,
    expected_sha256, required
) VALUES
('orders-20261209-v1','WEB','WEB','web-object-v1',
 'orders-csv-v2','UTF-8','CSV',5000,1000000,
 repeat('a',64), TRUE),
('orders-20261209-v1','POS','POS','pos-object-v1',
 'orders-csv-v2','UTF-8','CSV',3000,600000,
 repeat('b',64), TRUE),
('orders-20261209-v1','PARTNER','PARTNER','partner-object-v1',
 'orders-csv-v2','UTF-8','CSV',2000,400000,
 repeat('c',64), TRUE);

INSERT INTO dq_batch_check_runs (
    check_run_id, batch_id, check_as_of,
    rules_version, run_state,
    started_at, finalized_at
) VALUES (
    'batch-check-v1',
    'orders-20261209-v1',
    TIMESTAMPTZ '2026-12-10 07:00:00+07',
    'batch-controls-v2',
    'FINALIZED',
    TIMESTAMPTZ '2026-12-10 07:00:00+07',
    TIMESTAMPTZ '2026-12-10 07:02:00+07'
);

INSERT INTO dq_observed_file_versions (
    batch_id, file_key, object_version,
    object_ref, source_system, object_state,
    received_at, available_at
) VALUES
('orders-20261209-v1','WEB','web-object-v1',
 'restricted:raw/web-v1','WEB','FINALIZED',
 TIMESTAMPTZ '2026-12-10 06:05:00+07',
 TIMESTAMPTZ '2026-12-10 06:06:00+07'),
('orders-20261209-v1','POS','pos-object-v1',
 'restricted:raw/pos-v1','POS','FINALIZED',
 TIMESTAMPTZ '2026-12-10 06:20:00+07',
 TIMESTAMPTZ '2026-12-10 06:21:00+07');

INSERT INTO dq_file_inspections (
    check_run_id, batch_id, file_key, object_version,
    inspection_state, actual_size_bytes, actual_sha256,
    actual_schema, actual_encoding, actual_format,
    parsed_logical_rows, evidence_ref, inspected_at
) VALUES
('batch-check-v1','orders-20261209-v1',
 'WEB','web-object-v1','PASS',
 1000000,repeat('a',64),'orders-csv-v2','UTF-8','CSV',
 5000,'restricted:evidence-web-v1',
 TIMESTAMPTZ '2026-12-10 07:01:00+07'),
('batch-check-v1','orders-20261209-v1',
 'POS','pos-object-v1','PASS',
 600000,repeat('b',64),'orders-csv-v2','UTF-8','CSV',
 3000,'restricted:evidence-pos-v1',
 TIMESTAMPTZ '2026-12-10 07:01:10+07');
```

**Do not insert PARTNER** into `dq_observed_file_versions` or `dq_file_inspections` for run `batch-check-v1`: this intentionally allows **expected LEFT JOIN actual** to detect the missing source. Inserting a dummy PARTNER row with `parsed_logical_rows=0` could confuse an "empty file" with a "missing file."

**Preliminary result:** The manifest lists 3 expected files; 2 observed files have verified metadata and 1 file is missing at cutoff. Although `run_state='FINALIZED'` means **the check run closed**, it **does not mean the batch is allowed to publish**.

## 13. PostgreSQL: Queries for Missing Files, Duplicate Versions, and Structure Mismatches

To avoid repeating a complex `LEFT JOIN` in every query, create a **diagnostic view per check run**. It checks **one expected logical file** rather than counting every upload attempt as a new expected file.

```sql
CREATE VIEW dq_batch_expected_file_audit AS
WITH candidate_versions AS (
    SELECT
        r.check_run_id, r.batch_id, e.file_key,
        COUNT(o.object_version) AS version_n,
        MAX(o.object_version) AS only_version
    FROM dq_batch_check_runs AS r
    JOIN dq_expected_batch_files AS e
      ON e.batch_id = r.batch_id
     AND e.required
    LEFT JOIN dq_observed_file_versions AS o
      ON o.batch_id = e.batch_id
     AND o.file_key = e.file_key
     AND o.received_at <= r.check_as_of
     AND o.available_at <= r.check_as_of
     AND o.object_state <> 'REVOKED'
    GROUP BY r.check_run_id, r.batch_id, e.file_key
),
details AS (
    SELECT
        r.check_run_id, r.batch_id, r.check_as_of,
        r.run_state, m.manifest_state,
        e.file_key, e.source_system,
        e.expected_rows,
        e.expected_version, e.expected_schema,
        e.expected_encoding, e.expected_format,
        e.expected_size_bytes, e.expected_sha256,
        v.version_n,
        o.object_version AS observed_version,
        o.source_system AS observed_source_system,
        o.object_state,
        i.inspection_state,
        i.actual_size_bytes,
        i.actual_sha256,
        i.actual_schema,
        i.actual_encoding,
        i.actual_format,
        i.parsed_logical_rows,
        i.evidence_ref
    FROM dq_batch_check_runs AS r
    JOIN dq_batch_manifests AS m
      ON m.batch_id = r.batch_id
    JOIN dq_expected_batch_files AS e
      ON e.batch_id = r.batch_id
     AND e.required
    JOIN candidate_versions AS v
      ON v.check_run_id = r.check_run_id
     AND v.batch_id = e.batch_id
     AND v.file_key = e.file_key
    LEFT JOIN dq_observed_file_versions AS o
      ON o.batch_id = e.batch_id
     AND o.file_key = e.file_key
     AND o.object_version = v.only_version
     AND v.version_n = 1
    LEFT JOIN dq_file_inspections AS i
      ON i.check_run_id = r.check_run_id
     AND i.batch_id = e.batch_id
     AND i.file_key = e.file_key
     AND i.object_version = o.object_version
)
SELECT
    d.*,
    CASE
        WHEN manifest_state <> 'FINALIZED'
            THEN 'MANIFEST_NOT_READY'
        WHEN run_state <> 'FINALIZED'
            THEN 'EVALUATION_NOT_FINALIZED'
        WHEN version_n = 0
            THEN 'MISSING_EXPECTED_FILE'
        WHEN version_n > 1
            THEN 'CONFLICTING_FILE_VERSIONS'
        WHEN object_state <> 'FINALIZED'
            THEN 'UPLOAD_NOT_FINALIZED'
        WHEN observed_version <> expected_version
          OR observed_source_system <> source_system
            THEN 'WRONG_FILE_IDENTITY'
        WHEN expected_size_bytes IS NULL
          OR expected_sha256 IS NULL
            THEN 'INCOMPLETE_INTEGRITY_MANIFEST'
        WHEN inspection_state IS NULL
          OR inspection_state IN (
              'EVALUATION_ERROR', 'NOT_EVALUATED'
          ) THEN 'FILE_EVALUATION_NOT_READY'
        WHEN inspection_state <> 'PASS'
            THEN 'STRUCTURE_OR_DECODE_FAILURE'
        WHEN actual_size_bytes IS NULL
          OR actual_sha256 IS NULL
          OR parsed_logical_rows IS NULL
          OR actual_schema IS NULL
          OR actual_encoding IS NULL
          OR actual_format IS NULL
          OR NULLIF(BTRIM(evidence_ref),'') IS NULL
            THEN 'MISSING_INSPECTION_EVIDENCE'
        WHEN actual_size_bytes <> expected_size_bytes
            THEN 'FILE_SIZE_MISMATCH'
        WHEN LOWER(actual_sha256) <> LOWER(expected_sha256)
            THEN 'CHECKSUM_MISMATCH'
        WHEN actual_schema <> expected_schema
          OR actual_encoding <> expected_encoding
          OR actual_format <> expected_format
            THEN 'FILE_STRUCTURE_MISMATCH'
        WHEN parsed_logical_rows <> expected_rows
            THEN 'RECORD_COUNT_MISMATCH'
        ELSE 'VERIFIED'
    END AS file_audit_outcome
FROM details AS d;
```

**Reading the logic properly:**

1. Starts from **all required expected files**, so missing actuals still yield a row with `version_n=0`.
2. When one logical file has **two eligible non-revoked versions at cutoff**, `version_n>1` ⇒ `CONFLICTING_FILE_VERSIONS`. Do not take `MAX(version)` as the "valid latest version."
3. An unfinalized file (`object_state='RECEIVING'`) is **not** marked VERIFIED even if bytes and parse results exist.
4. Missing mandatory `expected_sha256/size` or inspection evidence ⇒ **insufficient evidence**, not PASS.
5. `FILE_SIZE_MISMATCH`, `CHECKSUM_MISMATCH`, and `RECORD_COUNT_MISMATCH` are **specific signals**, without automatically accusing the producer of malice.
6. The view reports only the **first error by priority order** per expected file. To preserve **all concurrent findings**, use `dq_file_check_findings` or separate checks and aggregate; a file failing both hash and schema needs **both pieces of evidence** if both ran.

**Practical limitation:** An object with `received_at≤cutoff` yet `available_at=NULL` will miss the candidate set and appear as `MISSING_EXPECTED_FILE` in the view. To distinguish **"object appeared but not yet ready"**, separately inspect observed arrivals (including `available_at NULL`) and surface `UPLOAD_NOT_FINALIZED`. In reporting, these are two critical observations; this view prioritizes evaluating **complete usable files at cutoff**, not replacing arrival monitoring.

### 13.1. Running the View on the Fixture

```sql
SELECT
    check_run_id, batch_id, file_key, source_system,
    expected_rows, parsed_logical_rows,
    version_n, file_audit_outcome
FROM dq_batch_expected_file_audit
WHERE check_run_id = 'batch-check-v1'
ORDER BY file_key;
```

**Expected:**

| File | Expected | Verified observed rows | `file_audit_outcome` |
| --- | ---: | ---: | --- |
| PARTNER | 2,000 | `NULL` | `MISSING_EXPECTED_FILE` |
| POS | 3,000 | 3,000 | `VERIFIED` |
| WEB | 5,000 | 5,000 | `VERIFIED` |

No file is recorded as `0` **checked** PARTNER rows. When showing coverage percentages, **0 contribution from PARTNER** is only the received-scope figure, while `NULL` in inspection metrics is preserved for transparency.

### 13.2. Extra Files Not in the Manifest

A query starting from **observed file versions** to find unexpected file keys:

```sql
SELECT
    o.batch_id, o.file_key,
    o.object_version, o.object_ref,
    o.source_system, o.received_at, o.object_state
FROM dq_batch_check_runs AS r
JOIN dq_observed_file_versions AS o
  ON o.batch_id = r.batch_id
LEFT JOIN dq_expected_batch_files AS e
  ON e.batch_id = o.batch_id
 AND e.file_key = o.file_key
WHERE r.check_run_id = 'batch-check-v1'
  AND o.received_at <= r.check_as_of
  AND e.file_key IS NULL
ORDER BY o.file_key, o.object_version;
```

**Fixture expectation:** 0 rows. If `file_key='UNKNOWN'` appears, investigate extra producer files, wrong name mappings, uploads from another period, or a missing manifest entry. Do not ingest it into primary output and rewrite the expected set to match observed.

### 13.3. Files Present Whose Upload Is Incomplete

```sql
SELECT
    o.file_key,
    o.object_version,
    o.object_state,
    o.received_at,
    o.available_at
FROM dq_batch_check_runs AS r
JOIN dq_observed_file_versions AS o
  ON o.batch_id = r.batch_id
WHERE r.check_run_id = 'batch-check-v1'
  AND o.received_at <= r.check_as_of
  AND (
      o.available_at IS NULL
      OR o.available_at > r.check_as_of
      OR o.object_state = 'RECEIVING'
  );
```

**Strength of this supplemental query:** Separates "producer hasn't sent the file" from "file seen but not yet usable." Both leave the batch incomplete, yet **owners/runbooks and retry conditions differ**.

## 14. PostgreSQL: Aggregating Coverage and Batch Decisions

From the view, compute expected files, verified files, missing files, failed files, and record coverage. Because the view has one row per expected file, counts are not inflated by files with multiple attempts/versions.

```sql
WITH per_file AS (
    SELECT *
    FROM dq_batch_expected_file_audit
    WHERE check_run_id = 'batch-check-v1'
),
summary AS (
    SELECT
        check_run_id,
        batch_id,
        COUNT(*) AS expected_file_n,
        COUNT(*) FILTER (
            WHERE file_audit_outcome = 'VERIFIED'
        ) AS verified_file_n,
        COUNT(*) FILTER (
            WHERE file_audit_outcome = 'MISSING_EXPECTED_FILE'
        ) AS missing_file_n,
        COUNT(*) FILTER (
            WHERE file_audit_outcome <> 'VERIFIED'
              AND file_audit_outcome <> 'MISSING_EXPECTED_FILE'
        ) AS other_unready_or_failed_n,
        SUM(expected_rows) AS expected_logical_rows,
        SUM(
            CASE
                WHEN file_audit_outcome = 'VERIFIED'
                THEN parsed_logical_rows
                ELSE 0
            END
        ) AS verified_logical_rows
    FROM per_file
    GROUP BY check_run_id, batch_id
)
SELECT
    expected_file_n, verified_file_n,
    missing_file_n, other_unready_or_failed_n,
    expected_logical_rows, verified_logical_rows,
    ROUND(
        100.0 * verified_file_n
            / NULLIF(expected_file_n, 0), 2
    ) AS verified_file_coverage_pct,
    ROUND(
        100.0 * verified_logical_rows
            / NULLIF(expected_logical_rows, 0), 2
    ) AS verified_record_coverage_pct,
    CASE
        WHEN expected_file_n = 0
            THEN 'NO_EXPECTED_FILES_REVIEW_POLICY'
        WHEN verified_file_n <> expected_file_n
            THEN 'INCOMPLETE_OR_INVALID_FILE_SET'
        WHEN verified_logical_rows <> expected_logical_rows
            THEN 'RECORD_SET_NOT_RECONCILED'
        ELSE 'FILE_SET_VERIFIED_PENDING_OTHER_BATCH_GATES'
    END AS file_set_status
FROM summary;
```

**Fixture expectation:** `expected_file_n=3`, `verified_file_n=2`, `missing_file_n=1`, `expected_logical_rows=10000`, `verified_logical_rows=8000`, file coverage **66.67%**, record coverage **80.00%**, status `INCOMPLETE_OR_INVALID_FILE_SET`.

**Key limitation of the summary query:** Even when **all files are VERIFIED**, the status is only `FILE_SET_VERIFIED_PENDING_OTHER_BATCH_GATES`. Before `ELIGIBLE_TO_PUBLISH`, also check **unexpected files, manifest cross-check with independent source contracts, input/output reconciliation, duplicate logical records, critical record-level DQ rules, timeliness/SLA, and authorization/approval**. Do not write `ELSE 'PASS'` at the end and treat the whole batch as compliant.

### 14.1. When Expected Total = 0

When a valid manifest confirms a holiday period has zero logical records, total expected rows can legitimately be 0. Define policy:

- **`NO_EXPECTED_FILES`:** May be N/A when calendar and authoritative source confirm, or an error if a control file is mandatory.
- **`EXPECTED_FILES_WITH_ZERO_ROWS`:** May still require a valid header/trailer file despite record count=0.
- **`expected_rows NULL`:** Not 0; requires manifest/source resolution before concluding.

The query uses `NULLIF(expected_logical_rows,0)` to avoid dividing by 0; `NULL` record coverage needs a distinct state rather than forcing 100%.

### 14.2. Reconciling Accepted, Rejected, and Pending

Suppose WEB parsed 5,000 logical records and the DQ layer recorded:

```text
accepted = 4,970
quarantined = 25
pending_evaluation = 5
expected_parsed = 5,000
```

Reconciliation:

\[
4,970+25+5=5,000.
\]

If results show `accepted=4970`, `quarantined=25`, and no pending records stored, 5 records "fell out" of the pipeline. They must not PASS; raise incident `OUTPUT_RECONCILIATION_GAP` and check checkpoints/transactions.

```sql
WITH accounting (
    file_key, parsed_n, accepted_n, quarantined_n,
    pending_n
) AS (
    VALUES
        ('WEB',5000::bigint,4970::bigint,25::bigint,5::bigint),
        ('POS',3000::bigint,2980::bigint,20::bigint,0::bigint)
)
SELECT
    file_key, parsed_n,
    accepted_n, quarantined_n, pending_n,
    accepted_n + quarantined_n + pending_n
        AS accounted_n,
    parsed_n -
      (accepted_n + quarantined_n + pending_n)
        AS unaccounted_n,
    CASE
        WHEN parsed_n = accepted_n
              + quarantined_n + pending_n
        THEN 'RECONCILED'
        ELSE 'OUTPUT_RECONCILIATION_GAP'
    END AS reconciliation_state
FROM accounting
ORDER BY file_key;
```

**Production requirement:** Buckets must be **disjoint over the same set of record-version IDs**, not counting retries or multiple error findings per record. If the source has 10,000 raw lines yet 500 fail to parse, model **captured source record → parsed/rejected/unknown** before reconciling outputs over parsed records.

## 15. Java 17+: Checking Files with SHA-256, Strict UTF-8, and CSV Logical Rows

The following compiles with **Java 17+ JDK only**. It demonstrates a file gate for a specific **UTF-8 CSV contract**:

1. The file must reside in an authorized staging location, **not be a direct symbolic link**, and have separate producer completion confirmation.
2. `expectedSize` and `expectedSha256` must come from a **finalized, authenticated manifest**, **never computed from the actual file and assigned as expected**.
3. Verify exact byte count and SHA-256; only then read UTF-8 using a `REPORT` decoder to catch invalid byte sequences.
4. The CSV parser supports **comma delimiter**, `"quoted fields"`, `""` escaped quotes, CR/LF, **newlines inside quoted fields**, trailing empty columns, and optional leading UTF-8 BOM. The header row must match the expected column list (in order).
5. If parsing succeeds, compare **logical record count excluding header** against the manifest.
6. Return a **structured status** without self-uploading/publishing, deleting source files, or treating one passing file as a complete batch.

**Contract limitations:** This is an exercise parser with intentional restrictions: no schema evolution, comment/trailer lines, multiple CSV dialects, backslash escaping, type-level data checks, huge-file CSV streaming, or full standard-parser oracle. Production should use an approved CSV library, exact dialect configuration, resource limits, and fuzz tests while still recording **source locators and rule versions**. The code's purpose is to clarify **byte integrity + logical record count** logic.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.PushbackReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class CsvBatchFileVerifier {
    private static final long MAX_FILE_BYTES =
        256L * 1024L * 1024L;
    private static final int MAX_CELL_CHARS = 100_000;
    private static final long MAX_LOGICAL_ROWS = 2_000_000L;

    enum Verdict {
        VERIFIED,
        MISSING_EXPECTED_FILE,
        NOT_A_REGULAR_FILE,
        FILE_TOO_LARGE_FOR_THIS_EXAMPLE,
        FILE_SIZE_MISMATCH,
        CHECKSUM_MISMATCH,
        INVALID_UTF8,
        CSV_STRUCTURE_FAILURE,
        RECORD_COUNT_MISMATCH,
        EVALUATION_ERROR
    }

    enum CsvState {
        START_FIELD, UNQUOTED, QUOTED, AFTER_QUOTE
    }

    record ExpectedFile(
        String fileKey,
        long expectedSizeBytes,
        String expectedSha256Hex,
        List<String> expectedHeader,
        long expectedDataRecords
    ) {
        ExpectedFile {
            Objects.requireNonNull(fileKey);
            Objects.requireNonNull(expectedSha256Hex);
            Objects.requireNonNull(expectedHeader);
            expectedHeader = List.copyOf(expectedHeader);
            if (fileKey.isBlank()
                    || expectedSizeBytes < 0
                    || expectedDataRecords < 0
                    || expectedHeader.isEmpty()
                    || !expectedSha256Hex.matches(
                        "[0-9a-fA-F]{64}"
                    )) {
                throw new IllegalArgumentException(
                    "Manifest file expectation is invalid"
                );
            }
        }
    }

    record FileCheck(
        String fileKey,
        Verdict verdict,
        String reasonCode,
        Long actualBytes,
        Long parsedDataRecords
    ) {}

    static final class CsvStructureException
        extends Exception {
        CsvStructureException(String reasonCode) {
            super(reasonCode); // Call only with controlled codes.
        }
    }

    static String sha256Hex(Path file) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossibleInJava17) {
            throw new IllegalStateException(
                "SHA-256 unavailable", impossibleInJava17
            );
        }
        try (InputStream input = Files.newInputStream(file)) {
            byte[] buffer = new byte[64 * 1024];
            int read;
            while ((read = input.read(buffer)) != -1) {
                if (read > 0) digest.update(buffer, 0, read);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    static void appendLimited(
        StringBuilder cell, int character
    ) throws CsvStructureException {
        if (cell.length() >= MAX_CELL_CHARS) {
            throw new CsvStructureException(
                "CSV_FIELD_EXCEEDS_LIMIT"
            );
        }
        cell.append((char) character);
    }

    static final class CsvAccumulator {
        private final List<String> expectedHeader;
        private boolean headerSeen;
        private long dataRecords;

        CsvAccumulator(List<String> expectedHeader) {
            this.expectedHeader = expectedHeader;
        }

        void completeRecord(List<String> columns)
            throws CsvStructureException {
            if (!headerSeen) {
                if (!expectedHeader.equals(columns)) {
                    throw new CsvStructureException(
                        "CSV_HEADER_MISMATCH"
                    );
                }
                headerSeen = true;
                return;
            }
            if (columns.size() != expectedHeader.size()) {
                throw new CsvStructureException(
                    "CSV_COLUMN_COUNT_MISMATCH"
                );
            }
            dataRecords++;
            if (dataRecords > MAX_LOGICAL_ROWS) {
                throw new CsvStructureException(
                    "CSV_RECORD_COUNT_EXCEEDS_LIMIT"
                );
            }
        }

        long result() throws CsvStructureException {
            if (!headerSeen) {
                throw new CsvStructureException(
                    "CSV_HEADER_MISSING"
                );
            }
            return dataRecords;
        }
    }

    static long countCsvLogicalDataRecords(
        Path file,
        List<String> expectedHeader
    ) throws IOException, CsvStructureException {
        var decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

        try (PushbackReader input = new PushbackReader(
            new BufferedReader(
                new InputStreamReader(
                    Files.newInputStream(file), decoder
                )
            ), 1
        )) {
            // UTF-8 BOM, if present, is stripped only at start.
            int first = input.read();
            if (first != -1 && first != '\uFEFF') {
                input.unread(first);
            }

            CsvAccumulator accumulator =
                new CsvAccumulator(expectedHeader);
            List<String> columns = new ArrayList<>();
            StringBuilder cell = new StringBuilder();
            CsvState state = CsvState.START_FIELD;
            boolean recordHasCharacters = false;
            int ch;

            while ((ch = input.read()) != -1) {
                if (state == CsvState.QUOTED) {
                    if (ch == '"') {
                        int next = input.read();
                        if (next == '"') {
                            appendLimited(cell, '"');
                        } else {
                            state = CsvState.AFTER_QUOTE;
                            if (next != -1) input.unread(next);
                        }
                    } else {
                        // CR/LF inside quoted field belongs to cell.
                        appendLimited(cell, ch);
                    }
                    continue;
                }

                if (ch == ',') {
                    columns.add(cell.toString());
                    cell.setLength(0);
                    state = CsvState.START_FIELD;
                    recordHasCharacters = true;
                    continue;
                }

                if (ch == '\r' || ch == '\n') {
                    if (ch == '\r') {
                        int next = input.read();
                        if (next != '\n' && next != -1) {
                            input.unread(next);
                        }
                    }
                    if (!recordHasCharacters
                            && columns.isEmpty()
                            && cell.isEmpty()) {
                        throw new CsvStructureException(
                            "CSV_BLANK_RECORD"
                        );
                    }
                    columns.add(cell.toString());
                    accumulator.completeRecord(columns);
                    columns.clear();
                    cell.setLength(0);
                    state = CsvState.START_FIELD;
                    recordHasCharacters = false;
                    continue;
                }

                recordHasCharacters = true;
                switch (state) {
                    case START_FIELD -> {
                        if (ch == '"') {
                            state = CsvState.QUOTED;
                        } else {
                            appendLimited(cell, ch);
                            state = CsvState.UNQUOTED;
                        }
                    }
                    case UNQUOTED -> {
                        if (ch == '"') {
                            throw new CsvStructureException(
                                "CSV_QUOTE_IN_UNQUOTED_FIELD"
                            );
                        }
                        appendLimited(cell, ch);
                    }
                    case AFTER_QUOTE ->
                        throw new CsvStructureException(
                            "CSV_TRAILING_CHAR_AFTER_QUOTE"
                        );
                    default ->
                        throw new IllegalStateException(
                            "Unexpected CSV parser state"
                        );
                }
            }

            if (state == CsvState.QUOTED) {
                throw new CsvStructureException(
                    "CSV_UNTERMINATED_QUOTE"
                );
            }
            if (recordHasCharacters || !columns.isEmpty()
                    || !cell.isEmpty()) {
                columns.add(cell.toString());
                accumulator.completeRecord(columns);
            }
            return accumulator.result();
        }
    }

    private static FileCheck outcome(
        ExpectedFile expected, Verdict verdict,
        String reason, Long size, Long rows
    ) {
        return new FileCheck(
            expected.fileKey(), verdict, reason, size, rows
        );
    }

    static FileCheck verify(
        ExpectedFile expected, Path materializedFile
    ) {
        Objects.requireNonNull(expected);

        if (materializedFile == null
                || !Files.exists(
                    materializedFile,
                    LinkOption.NOFOLLOW_LINKS
                )) {
            return outcome(
                expected, Verdict.MISSING_EXPECTED_FILE,
                "MISSING_EXPECTED_FILE", null, null
            );
        }
        if (!Files.isRegularFile(
                materializedFile,
                LinkOption.NOFOLLOW_LINKS
            )) {
            return outcome(
                expected, Verdict.NOT_A_REGULAR_FILE,
                "NOT_A_REGULAR_FILE", null, null
            );
        }
        Long actualSize = null;
        try {
            actualSize = Files.size(materializedFile);
            if (actualSize > MAX_FILE_BYTES) {
                return outcome(
                    expected,
                    Verdict.FILE_TOO_LARGE_FOR_THIS_EXAMPLE,
                    "EXAMPLE_SIZE_LIMIT_REACHED",
                    actualSize, null
                );
            }
            if (actualSize != expected.expectedSizeBytes()) {
                return outcome(
                    expected, Verdict.FILE_SIZE_MISMATCH,
                    "FILE_SIZE_MISMATCH", actualSize, null
                );
            }

            String actualHash = sha256Hex(materializedFile);
            if (!actualHash.equalsIgnoreCase(
                    expected.expectedSha256Hex()
                )) {
                return outcome(
                    expected, Verdict.CHECKSUM_MISMATCH,
                    "CHECKSUM_MISMATCH", actualSize, null
                );
            }

            long parsed = countCsvLogicalDataRecords(
                materializedFile, expected.expectedHeader()
            );
            // Minimal check for mutation during scan.
            if (Files.size(materializedFile) != actualSize) {
                return outcome(
                    expected, Verdict.EVALUATION_ERROR,
                    "FILE_CHANGED_DURING_SCAN", actualSize,
                    parsed
                );
            }
            if (parsed != expected.expectedDataRecords()) {
                return outcome(
                    expected, Verdict.RECORD_COUNT_MISMATCH,
                    "RECORD_COUNT_MISMATCH", actualSize,
                    parsed
                );
            }
            return outcome(
                expected, Verdict.VERIFIED,
                "ALL_REQUIRED_FILE_CHECKS_PASSED",
                actualSize, parsed
            );
        } catch (MalformedInputException invalidEncoding) {
            return outcome(
                expected, Verdict.INVALID_UTF8,
                "INVALID_UTF8", actualSize, null
            );
        } catch (CsvStructureException invalidStructure) {
            return outcome(
                expected, Verdict.CSV_STRUCTURE_FAILURE,
                invalidStructure.getMessage(),
                actualSize, null
            );
        } catch (IOException ioFailure) {
            // Do not expose raw paths, stack traces, or PII in logs.
            return outcome(
                expected, Verdict.EVALUATION_ERROR,
                "FILE_IO_OR_DECODE_EVALUATION_ERROR",
                actualSize, null
            );
        }
    }

    public static void main(String[] args) {
        // Usage: java CsvBatchFileVerifier <staged-file>
        //        <expected-size> <expected-sha256>
        //        <expected-logical-records>
        if (args.length != 4) {
            System.out.println(
                "Usage: <file> <expectedBytes> "
                + "<expectedSHA256> <expectedRecords>"
            );
            return;
        }
        ExpectedFile manifestFile = new ExpectedFile(
            "ORDERS_WEB",
            Long.parseLong(args[1]),
            args[2],
            List.of(
                "order_id", "amount_minor", "comment"
            ),
            Long.parseLong(args[3])
        );
        FileCheck result = verify(
            manifestFile, Path.of(args[0])
        );
        System.out.printf(
            Locale.ROOT,
            "File=%s outcome=%s reason=%s bytes=%s rows=%s%n",
            result.fileKey(), result.verdict(),
            result.reasonCode(), result.actualBytes(),
            result.parsedDataRecords()
        );
    }
}
```

### 15.1. Expected Results When Checking a File

| Condition | Outcome |
| --- | --- |
| File absent from materialized staging by cutoff | `MISSING_EXPECTED_FILE` |
| File size differs from manifest | `FILE_SIZE_MISMATCH` |
| Size matches yet digest differs | `CHECKSUM_MISMATCH` |
| Invalid UTF-8 bytes encountered while reading | `INVALID_UTF8` or justified decode failure |
| Missing header/wrong order/wrong column count/unclosed quote | `CSV_STRUCTURE_FAILURE` |
| Valid CSV yet 1,800 instead of 2,000 logical records | `RECORD_COUNT_MISMATCH` |
| Metadata, digest, CSV, and record count all valid | `VERIFIED` at **single-file level** |

**An intentional limitation:** If the expected SHA-256 mismatches, the code **stops before parsing**. When collecting multiple reason codes is needed, independent validators may run after ensuring safety limits, yet **never** parse an untrusted file if policy requires halting immediately on integrity failure.

### 15.2. Production Additions Required

- **Never run on mutable files:** The JDK code reads across multiple passes (size/hash/parser), creating a time-of-check/time-of-use risk if a file changes mid-flight. Re-checking `Files.size` does not prove all bytes remained stable if overwritten with the same size. Use **immutable object versions + staged frozen snapshots** with permissions and provenance, not merely adding a sleep.
- **Never use Java `VERIFIED` output alone to certify producer legitimacy.** Manifest digests/owners must be authenticated.
- **Parser dialect:** The example CSV assumes no comments/metadata/trailers, mandatory UTF-8, and no sensitive columns outside the sample. If real files use `;`, complex quoted headers, multi-byte separators, or different escapes, use a tested dedicated parser/dialect.
- **Encoding errors:** Decoders can throw various `CharacterCodingException`/`IOException` subclasses depending on runtime and read paths. The example classifies `MalformedInputException` separately and other IO errors as `EVALUATION_ERROR`; production should map normalized decoder exceptions rather than treating all IO failures as source errors.
- **Limits:** 256 MiB, 100,000 chars/field, and 2 million logical rows are **exercise safety limits**, not universal thresholds. Larger files require streaming/parallel pipelines rather than defaulting to invalid data.
- **Source evidence:** `FileCheck` currently holds only `fileKey`, `size`, and `rows`; production must include `batch_id, object_version, raw_ref, checksum, check_run_id, rule_version, as_of, evidence_ref, inspected_at`.
- **Whole batch:** After getting a `FileCheck` for every expected file, the batch policy layer must check file sets, uniqueness, expected counts, source completeness, and approval. This code does not do that automatically.

## 16. Java 17+: Aggregating from Expected File Manifest, Not Arrived Files

Batch aggregation must run **only after having an authenticated expected file set**. Minimal algorithm example:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class BatchDecisionSketch {
    enum FileState {
        VERIFIED, MISSING, FAILED, UNKNOWN
    }

    record ExpectedFile(String fileKey, long expectedRecords) {}

    record FileResult(
        String fileKey, FileState state, Long verifiedRecords
    ) {}

    record BatchOutcome(
        String decision, long expectedRows,
        long verifiedRows, int expectedFiles,
        int verifiedFiles, Set<String> missingFiles
    ) {}

    static BatchOutcome evaluate(
        boolean manifestFinalized,
        List<ExpectedFile> expected,
        Map<String, FileResult> byExpectedKey
    ) {
        if (!manifestFinalized || expected.isEmpty()) {
            return new BatchOutcome(
                "MANIFEST_NOT_READY_OR_EMPTY_SCOPE",
                0, 0, expected.size(), 0, Set.of()
            );
        }
        Set<String> expectedKeys = new HashSet<>();
        Set<String> missing = new HashSet<>();
        long nExpected = 0;
        long nVerified = 0;
        int verifiedFiles = 0;
        boolean anyFailure = false;
        boolean anyUnknown = false;

        for (ExpectedFile file : expected) {
            if (!expectedKeys.add(file.fileKey())
                    || file.expectedRecords() < 0) {
                return new BatchOutcome(
                    "INVALID_EXPECTED_MANIFEST",
                    0, 0, expected.size(), 0, Set.of()
                );
            }
            nExpected += file.expectedRecords();
            FileResult checked =
                byExpectedKey.get(file.fileKey());
            if (checked == null
                    || checked.state() == FileState.MISSING) {
                missing.add(file.fileKey());
            } else if (checked.state() == FileState.FAILED) {
                anyFailure = true;
            } else if (checked.state() == FileState.UNKNOWN) {
                anyUnknown = true;
            } else if (checked.state() == FileState.VERIFIED) {
                if (checked.verifiedRecords() == null
                        || checked.verifiedRecords()
                           != file.expectedRecords()) {
                    anyFailure = true;
                } else {
                    verifiedFiles++;
                    nVerified += checked.verifiedRecords();
                }
            }
        }
        // Do not ignore file keys outside the manifest.
        if (!expectedKeys.containsAll(
                byExpectedKey.keySet()
            )) {
            anyFailure = true;
        }
        String decision;
        if (!missing.isEmpty() || anyFailure) {
            decision = "INCOMPLETE_OR_INVALID_FILE_SET";
        } else if (anyUnknown) {
            decision = "INDETERMINATE";
        } else if (verifiedFiles != expected.size()
                || nVerified != nExpected) {
            decision = "FILE_RECONCILIATION_GAP";
        } else {
            decision =
                "FILE_SET_VERIFIED_PENDING_BATCH_GATES";
        }
        return new BatchOutcome(
            decision, nExpected, nVerified,
            expected.size(), verifiedFiles, Set.copyOf(missing)
        );
    }

    public static void main(String[] args) {
        var expected = List.of(
            new ExpectedFile("WEB", 5000),
            new ExpectedFile("POS", 3000),
            new ExpectedFile("PARTNER", 2000)
        );
        var actual = Map.of(
            "WEB", new FileResult(
                "WEB", FileState.VERIFIED, 5000L
            ),
            "POS", new FileResult(
                "POS", FileState.VERIFIED, 3000L
            )
        );
        System.out.println(
            evaluate(true, expected, actual)
        );
        // expectedRows=10000, verifiedRows=8000,
        // expectedFiles=3, verifiedFiles=2,
        // missingFiles=[PARTNER],
        // decision=INCOMPLETE_OR_INVALID_FILE_SET.
    }
}
```

**Assurance level:** `FileResult.VERIFIED` in the code above is **an input already verified by the file verifier layer**; the batch function does not recompute checksums. Production must verify `FileResult` binds to the right `file_key, object_version, check_run, source manifest, rule version, as_of` with no conflicting versions. The short sketch does not replace those constraints.

**Never fabricate source data:** If PARTNER is missing, the function must report it missing. Never add `new FileResult("PARTNER",VERIFIED,0)` to force three rows. If the manifest is not FINALIZED, do not measure coverage as if expectations were grounded.

## 17. Monitoring Batches: File Counts, Structure, Timeliness, and Downstream Impact

A batch quality dashboard should display **both error metrics and insufficient-evidence statuses**:

| Metric | Definition | Why is it important? |
| --- | --- | --- |
| `expected_logical_file_n` | Expected file identities in FINALIZED manifest | Denominator independent of observed |
| `observed_expected_file_n` | Logical expected files with at least one version by cutoff | Separates not-arrived from content errors |
| `verified_expected_file_n` | Expected files with **one version** passing required gates | Eligible coverage |
| `missing_file_n` | Expected file keys lacking usable objects | Detects missing sources |
| `unexpected_file_n` | File keys absent from expected manifest | Detects wrong period/source/extra |
| `conflicting_file_version_n` | File keys with multiple versions lacking clear supersession | Avoids picking the wrong file |
| `file_integrity_fail_n` | Files failing size/hash/immutable identity | Byte quality |
| `structure_fail_n` | Files failing encoding/parser/schema | Serialization quality |
| `manifest_not_ready_n` | Batch manifests still DRAFT/unverified | Cannot certify completeness |
| `expected_logical_rows` | Total expected records under the same `count_kind` | Record coverage denominator |
| `parsed_logical_rows` | Total records parsed from eligible files | Separates raw from parsed |
| `verified_logical_rows` | Records from VERIFIED files only | Complete file-level evidence |
| `quarantined_record_n` | Distinct records quarantined due to DQ | Not counted as missing from source |
| `evaluation_error_file_n` | Files not evaluated due to engine failures | Avoid blaming the producer |
| `input_output_reconciliation_gap` | Delta between accepted/rejected/pending and captured | Detects pipeline row drops |
| `batch_completion_latency` | `finalized_at - deadline_at` or approved semantics | SLA and late sources |
| `unresolved_batch_age` | Duration a batch remains NOT_READY/BLOCKED | Prioritizes triage |
| `file_verification_duration` | Digest/parse/validation duration per file | Capacity and performance |
| `backfill_count` / `superseded_run_n` | Number of times new snapshots/runs were required | Source and process stability |
| `published_partial_count` | Number of limited provisional releases | Downstream partial-data risk |

### 17.1. Similar Metrics with Different Meanings

```text
Expected files: 3
Observed expected files: 3
Verified expected files: 2
```

This may mean **all filenames arrived, yet one file failed checksum or structure checks**. `Observed coverage=100%` while `Verified coverage=66.67%`. If the dashboard only shows "loaded 3/3", it misses unusable-file risk.

### 17.2. SQL: Distribution of File Errors by Batch and Reason

```sql
SELECT
    a.batch_id,
    a.check_run_id,
    a.file_audit_outcome,
    COUNT(*) AS expected_file_n,
    SUM(a.expected_rows) AS expected_logical_rows_n,
    SUM(
        CASE
            WHEN a.file_audit_outcome = 'VERIFIED'
            THEN a.parsed_logical_rows
            ELSE 0
        END
    ) AS verified_logical_rows_n
FROM dq_batch_expected_file_audit AS a
GROUP BY
    a.batch_id, a.check_run_id, a.file_audit_outcome
ORDER BY
    a.batch_id, a.check_run_id, a.file_audit_outcome;
```

**Expected on fixture:** one `MISSING_EXPECTED_FILE` row with expected 2,000 and verified 0; one `VERIFIED` row with expected 8,000 and verified 8,000.

### 17.3. SQL: Finding Batches Past Deadline Missing Files

```sql
WITH per_run AS (
    SELECT
        r.check_run_id, r.batch_id, r.check_as_of,
        m.deadline_at,
        COUNT(*) AS expected_n,
        COUNT(*) FILTER (
            WHERE a.file_audit_outcome = 'VERIFIED'
        ) AS verified_n
    FROM dq_batch_check_runs AS r
    JOIN dq_batch_manifests AS m
      ON m.batch_id = r.batch_id
    JOIN dq_batch_expected_file_audit AS a
      ON a.check_run_id = r.check_run_id
    WHERE m.manifest_state = 'FINALIZED'
    GROUP BY
        r.check_run_id, r.batch_id, r.check_as_of,
        m.deadline_at
)
SELECT
    check_run_id, batch_id,
    deadline_at, check_as_of,
    expected_n, verified_n,
    check_as_of - deadline_at AS time_since_deadline
FROM per_run
WHERE check_as_of >= deadline_at
  AND verified_n < expected_n
ORDER BY check_as_of - deadline_at DESC;
```

**Limitation:** The query reports **check runs past deadline** whose file set was not yet VERIFIED. It cannot distinguish "late once, now finished" across multiple runs; for **current status**, pick the latest policy-eligible finalized run per immutable workflow rules. For **SLA at the exact deadline**, pick the evaluation snapshot/checkpoint carrying deadline-time data; never read current status and overwrite history.

### 17.4. Alert Conditions by Risk Level

| Signal | Owner / Action |
| --- | --- |
| An expected file missing past deadline | Ingestion/source owner, check producer manifest and SLA |
| A file stuck in `RECEIVING` too long | Object storage/upload owner, inspect completion marker |
| SHA-256 differs from expected on immutable version | Integrity incident, isolate object, verify manifest/bytes |
| Abrupt schema change after producer release | Schema evolution review, compare parser/version |
| 0 parsed rows despite expected >0 | Block publication, inspect header/decoder/rejected rows |
| Verified coverage drops while total file count holds | Inspect integrity/structure rather than file arrival |
| Output `COUNT(*)` doubles | Idempotency/retry/duplicate delivery check |
| Late file suddenly drops a tenant from dashboard | Warn downstream and enable approved provisional restriction |
| Check fails due to timeout | Evaluation system alert, retry, do not label "bad data" |
| Multiple sources missing after schedule change | Calendar/timezone/expected manifest version review |

To avoid thousands of emails for one incident, group alerts by `batch_id,source_system,rule_id,reason_code,cutoff` while keeping individual file/record references for investigation. A grouped incident **must never delete detailed evidence**.

## 18. Investigation Procedure When a Batch Is Incomplete

A runbook can follow this sequence.

### Step 1 — Confirm Independent Expectations

Confirm `batch_id`, `manifest_version`, finalized source, `business_date`, `deadline_at`, and `record_count_kind`. Check:

- Is the manifest **FINALIZED** and issued by an authoritative source?
- Is the PARTNER file truly mandatory for that period, or `NOT_APPLICABLE` per calendar/contract?
- Does expected record count measure **logical orders** or raw source rows?
- Did a source correction replace manifest v2 with manifest v3?

**If the manifest is wrong, fix it with a new approved manifest version** rather than falsifying history or silently altering expected counts to turn dashboards green.

### Step 2 — Check Bytes and Upload Completion

For missing or invalid files, gather:

```text
source/object locator
object version + content length
producer completion signal
upload/commit timestamp
expected vs actual SHA-256
expected vs actual byte size
compression/encoding
evidence refs
```

If a file has the right name yet wrong version, distinguish **producer overwrite** from **ingestion picking the wrong object**. Do not delete the wrong object before preserving evidence.

### Step 3 — Check Structure and Logical Record Count

Run the parser with the proper dialect/schema version and record:

```text
parser_build
schema_version
header_evidence
decode/parse failure counts
logical_record_count (excluding header)
trailer count if defined
blank/rejected/duplicate rows
```

If the parser fails at record 1,801 out of 2,000, do not output `parsed_count=1800` as a finalized valid set. Report **1,800 rows parsed before failure + FILE_PARSE_FAIL + unknown remainder**, keeping the whole file unverified. To quarantine per row, follow policy, retain raw locators and all attempts, and do not silently drop difficult rows.

### Step 4 — Reconcile from Source to Output

Ask where missing records occurred:

- **Producer failed to generate or send:** expected vs delivered.
- **Upload/object store:** truncated or uncommitted file.
- **Decoder/parser:** raw present yet records rejected/unparsed.
- **Transform/dedup:** records dropped by bad policy or dropped by joins.
- **Output/publish:** accepted exists yet unwritten to target or duplicated on retry.

Record results at **file and batch levels**. The same gap of 200 can stem from **very different causes**, so never blindly run "reload everything" without checking idempotency.

### Step 5 — Controlled Recovery

Upon receiving a fix or late file:

1. Record the **new source object version** and raw evidence without overwriting old bytes.
2. Re-run file checks (size/hash/schema/parser/count) per authoritative manifest/correction.
3. Reconcile the **expected file set** and partitions/sources, not just the repaired file.
4. Re-evaluate record-level DQ rules and batch-wide reconciliations, especially checksums/counts/duplicates.
5. Create a **new `check_run_id`/version** and link `supersedes_run_id`; preserve prior cutoff states.
6. If eligible, obtain owner/release approval under risk policy and notify consumers needing refresh/backfill.

**Never declare a batch complete just because a new file appeared.** The new file might have only a header, wrong schema, or be a re-sent old version.

### Step 6 — Post-Incident and Recurrence Prevention

Record the verified root cause (distinct from the **initially detected reason code**), producer/deployment versions, impact window, downstream impact, fix applied, corrected data, manifest/alert gaps, and controls to improve.

Example:

```text
Observed reason: MISSING_EXPECTED_FILE
Hypothesis: producer export failed
Verified root cause: export scheduled under wrong timezone
Correction: re-export PARTNER object v2
Preventive action: timezone-aware deadline and producer success marker
Validation: new check_run v2, all source file and record gates PASS
Historical SLA: still late at original deadline
```

**Do not equate "fixed now" with the SLA incident never having happened.**

## 19. Correctness Under Retries, Parallel Ingest, and Backfill

### 19.1. Distinguish Delivery Attempt, Logical File, and Object Version

A partner might send the same file three times due to retries:

```text
Attempt A1 -> object V1 -> timeout writing checkpoint
Attempt A2 -> same V1   -> check succeeds
Attempt A3 -> same V1   -> duplicate delivery event
```

If each attempt creates a new expected file or adds rows to totals, the system reports **3 files and 15,000 orders** instead of one WEB file with 5,000 logical records. Idempotency keys should bind **batch, logical file key, immutable object version, and check activity**:

```text
file_identity = (source_system, batch_id, file_key, object_version)
verification_identity = (check_run_id, file_identity, rule_version)
delivery_attempt_identity = (ingestion_job_id, attempt_id)
```

**Retry:** same bytes/version, does not increase file/logical record counts. **Correction:** new object version, requiring an effective-version selection policy and supersession audit. **Re-evaluation:** same raw object with new rule version/run, without mutating old run results.

### 19.2. Checkpoint Ordering and Durable State

When a file is detected:

```text
1. Capture raw immutable object reference / verify durable
2. Persist observed file envelope with source locator
3. Execute checks; persist structured findings + evidence
4. Persist batch decision or outbox event
5. Advance durable checkpoint only after required writes confirmed
```

If the checkpoint advances before findings/quarantine/batch state are durable, a crash can lose error records. If the checkpoint fails to advance after writes succeed, retries may repeat work: use **unique keys, compare-on-conflict, and idempotent writes**, without claiming cross-system exactly-once unless supported by proper protocols.

### 19.3. Never Hide Conflicts with `ON CONFLICT DO NOTHING`

When the same `(batch_id,file_key,object_version)` arrives with a **different checksum, size, or source**, that is an **integrity conflict** to report, not swallow:

```text
same file identity + same immutable content metadata -> benign replay
same file identity + different bytes/owner/checksum -> CONFLICT
new version after approved correction -> new envelope + link
```

In SQL, `ON CONFLICT DO NOTHING` is safe only if the application **verifies the existing row matches**. Never treat "having a UNIQUE constraint" as proof that all retries are valid.

### 19.4. Parallel Processing and Consistent Snapshots

When WEB, POS, and PARTNER are checked in parallel:

- Each task records inspections under the **same `check_run_id/batch_id/manifest_version`**.
- Tasks operate on **immutable object versions**, never opening a `latest` path that can mutate mid-run.
- The batch aggregator reads **finalized results** only after all expected tasks finish and have authority to conclude.
- If one worker times out, outcome is `EVALUATION_ERROR/NOT_EVALUATED`; never take `COUNT(PASS)=2` and conclude 2/2 complete.
- If a second task replaces an old result, require revision/supersession/audit, never flipping status to PASS without evidence.

**"All gates PASS"** is a conjunction over the **authoritative set of expected gates**. Never treat whichever results happened to return as the expected list.

## 20. Security, Retention, and Reproducibility

### 20.1. Bad Files May Contain Unsanitized Data

A file failing parsing may contain untrusted text, PII, account info, or special bytes. Never log:

```text
logger.error("Bad file: " + entireRawFileContent);
alert("Invalid row: " + fullCustomerRecord);
```

Prefer:

```text
batch_id
source_system
file_key and restricted object reference
immutable object version
rule_id and rule_version
reason_code
observed/expected counts
sanitized field or byte-range reference
evidence_ref with RBAC/ABAC
```

Never create public download links to error files, and never treat a checksum of email/PII as anonymized proof. The evidence service must enforce access controls and audit raw retrievals.

### 20.2. Retention Must Not Contradict Replay Promises

When raw files are deleted after valid retention:

- Manifest/check-run metadata may remain, yet **bytes are no longer available to recompute hashes/parses**.
- Mark `EVIDENCE_EXPIRED`/`REPLAY_LIMITED`; do not promise "full re-runs" without raw inputs.
- Never recover from backups/DLQs in violation of deletion or privacy policies.
- If regulations/contracts require longer raw retention, secure legal basis and authorization beforehand rather than enabling infinite retention blindly.

### 20.3. Completion Evidence Is Not One Status Row

A single `batch_state='READY'` is insufficient for audit without:

```text
manifest id/version/state + authority
source batch id, business date and timezone
all expected file identities
observed object versions and raw refs
byte size/hash provenance
parser/schema/rules version
expected vs observed logical rows
source arrival/availability/finalization as-of
file/batch findings, unknown results and required gate coverage
reconciliation evidence and release decision
approval actor/time and downstream publication version
```

Maintain **event history or versioned snapshots** so yesterday's report can be explained even if a late file was patched the next day.

## 21. Common Mistakes in File and Batch Controls

| Mistake | What gets hidden or misdetected? | Control |
| --- | --- | --- |
| Count `COUNT(files_loaded)` and conclude complete | Missing expected files that never arrived | Finalized manifest + expected LEFT JOIN observed |
| Derive expected count from observed | Every batch appears 100% | Independent expected source |
| `file_exists=true` ⇒ file complete | File still uploading, unclosed | Producer completion marker/immutable version |
| Size stable for 30s ⇒ upload complete | Producer pause can freeze size | Completion contract, not just heuristics |
| Same name ⇒ same file | Object versions can have different bytes | Version ID + digest + source namespace |
| Assume ETag is always MD5 | ETag depends on provider/upload semantics | SHA-256 per source contract |
| Compare compressed file hash against uncompressed expected hash | Comparing two different byte representations | Define hash stage clearly |
| Use `wc -l` to count CSV records | Quoted newlines, headers/trailers/blank lines | CSV logical parser and count kind |
| Use `String.split(",")` to parse CSV | Quoted commas, escaped quotes, multiline | Dialect-accurate parser |
| CSV header has all column names ⇒ valid records | Field types, order, nullability may fail | Schema contract + field validation |
| Parquet footer readable ⇒ all pages intact | Corrupt row groups/pages unread | Policy-driven page/record verification |
| `.gz` file decompresses ⇒ safe | Zip bombs and untrusted sources | Size/decompression caps, ACLs |
| Permissive JSON parser accepts duplicate keys | Values silently overwritten | Parser settings and domain rules |
| Latest `MAX(event_at)` ⇒ all older events present | Earlier events may still be missing | Producer completeness watermark/manifest |
| 0-byte file ⇒ expected=0 period | Manifest may be missing or period incomplete | Prove via calendar/expected count |
| `COALESCE(expected,0)` | Turns unknown into valid empty period | `MISSING_EXPECTATION/INDETERMINATE` |
| Read 1,800 rows and drop 200 parse errors | "Clean" dataset missing data | Rejected/pending counts, quarantine refs |
| Count duplicate delivery as 2 files | False coverage/rows >100% | Logical file/version identity, idempotency |
| Expected file has two active versions ⇒ pick MAX | Picks wrong version or hides conflict | Explicit supersession/selection policy |
| Wrong-schema file with right count ⇒ VERIFIED | Silent semantic corruption | Schema/version/decoder checks |
| One file VERIFIED ⇒ batch PASS | Other files or batch gates may fail | All expected files and reconciliation |
| Source missing entire partition ⇒ report "0 errors" | No data evaluated | `MISSING_PARTITION/NOT_READY` |
| Batch fixed ⇒ erase historical SLA fail | Loss of lateness evidence | Append-only evaluation runs |
| Rerun on `latest` instead of immutable object | Cannot reproduce decisions | Object version + source manifest ID |
| Store only current status, drop findings | Unknown when checksum/schema/count failed | Rule-level reason codes/evidence |
| Publish provisional 80% labeled "final" | Downstream misreads completeness | `PROVISIONAL` and scope restrictions |
| Commit checkpoint before persisting findings | Crash loses error file records | Transaction/outbox and checkpoint ordering |
| `ON CONFLICT DO NOTHING` without verifying content | Can swallow differing checksums | Compare-on-conflict, integrity incident |
| Errors rise after parser fix ⇒ source degraded | Rule/version change alters counts | Shadow run, versioned metrics |
| Send raw rows to alerts/DLQ | Leaks sensitive data | Minimal sanitized evidence refs |

## 22. Test Suite for Detecting Incomplete Batches and Structural Errors

These tests should be automated across the **file gate**, **batch gate**, **lineage**, and **publish policy**. Outcomes are **business expectations in the example**, not a universal code table imposed on all organizations.

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Manifest 3 files; WEB/POS present, PARTNER not arrived | `MISSING_EXPECTED_FILE`, batch incomplete |
| T02 | 3 observed files, one upload `RECEIVING` | `UPLOAD_NOT_FINALIZED`, not yet VERIFIED |
| T03 | Same file key has two non-revoked object versions | `CONFLICTING_FILE_VERSIONS` |
| T04 | Right filename, wrong version | `WRONG_FILE_IDENTITY` |
| T05 | Actual size differs from expected | `FILE_SIZE_MISMATCH` |
| T06 | Size matches, digest differs | `CHECKSUM_MISMATCH` |
| T07 | Manifest lacks expected digest though gate requires it | `INCOMPLETE_INTEGRITY_MANIFEST` |
| T08 | Digest uncomputed due to evaluator timeout | `EVALUATION_ERROR/NOT_READY` |
| T09 | Malformed UTF-8 bytes | `INVALID_UTF8`/decode failure evidence |
| T10 | CSV missing header | `CSV_HEADER_MISSING/MISMATCH` |
| T11 | CSV header swaps two critical columns | `SCHEMA_MISMATCH` under positional contract |
| T12 | CSV with quoted comma | Correct column count, no false split |
| T13 | CSV with newline inside quoted field | Correct logical record count |
| T14 | CSV unclosed quote | `CSV_STRUCTURE_FAILURE` |
| T15 | CSV with trailing empty field | Parser preserves trailing empty field; validity rule handles it |
| T16 | CSV blank line when contract forbids | `CSV_BLANK_RECORD` or controlled rejection |
| T17 | JSONL with invalid JSON at line 321 | Parse failure with source locator |
| T18 | JSONL with duplicate keys against policy | Reject/warn per versioned parser contract |
| T19 | Parquet footer readable, one row group corrupt | Full content check fails; not verified |
| T20 | `.gz` file expands past decompression limit | Abort decompression, record resource/security issue |
| T21 | Expected 2,000 logical rows, parsed 1,800 | `RECORD_COUNT_MISMATCH` |
| T22 | 2,000 physical lines yet CSV quoted multiline | Do not conclude from line count |
| T23 | Zero-transaction period, finalized manifest expected 0 | `PASS_EMPTY/N_A` per contract with evidence |
| T24 | No manifest, actual file 0 bytes | `MANIFEST_NOT_READY` |
| T25 | File outside manifest `EXTRA` | `UNEXPECTED_FILE` handled by release policy |
| T26 | Source sends day 10 file into day 09 batch | `WRONG_PARTITION/FILE_IDENTITY` |
| T27 | Two delivery attempts with identical object bytes/version | Idempotent, single logical file |
| T28 | Same object version with changed digest | `INTEGRITY_CONFLICT`, never `DO NOTHING` |
| T29 | Captured 5,000, accepted 4,970, quarantined 25, pending 5 | Reconciliation PASS on same grain |
| T30 | Captured 5,000, accepted 4,970, quarantined 25, pending 0 | `OUTPUT_RECONCILIATION_GAP` = 5 |
| T31 | File received at 07:35, deadline 07:00 | Historical late FAIL; new run can be content-complete |
| T32 | Entire source partition missing | Partition-level incident, no fabricated row IDs |
| T33 | One gate missing result, others PASS | Batch `INDETERMINATE`, not overall PASS |
| T34 | One mandatory gate FAIL, total score 99.9 | Batch BLOCKED, score does not compensate |
| T35 | Retry after saving results, crashed before checkpoint | Idempotent rerun, no duplicate records |
| T36 | Raw object expired retention | Replay limited/expired evidence, no fabricated raw |
| T37 | Valid byte hash yet business data invalid | Integrity PASS; separate business DQ FAIL |
| T38 | Producer changes business date timezone | Manifest/partition validation detects period shift |
| T39 | Current run PASS yet report needs status at old deadline | Retrieve old run/checkpoint, retain late finding |
| T40 | Quarantine 120 records then compute KPI over remaining 9,880 | Retain expected/captured denominator, no fake "100% clean" |

### 22.1. SQL–Java Parity Testing

A shared fixture suite should include:

1. Identical `batch_id, manifest_version, expected file keys`, source data, and cutoff.
2. Identical normalized `object version, byte size, SHA-256` verified from source, not just filename.
3. Identical CSV dialect/encoding/schema version and **logical record counting contract**.
4. Identical parser acceptance/rejection and handling of `NULL`, missing files, 0-row files, and incomplete uploads.
5. Identical thresholds and comparisons: `expected_bytes = actual_bytes`, `expected_rows = parsed_rows`, checksum case normalization.
6. Identical rules for two active versions, unexpected files, and source/partition not applicable.
7. Identical aggregation of `expected_file_n, verified_file_n, missing_file_n, verified_rows`, and decisions.
8. Identical rules for `MANIFEST_NOT_READY`, `EVALUATION_ERROR`, and cutoff; neither treated as PASS.
9. Replay on the **same immutable objects** and compare evidence refs/versions where retrievable.

**Important:** SQL in this lesson consumes `actual_sha256` as result metadata; Java demonstrates **computing SHA-256 over bytes**. Production must trust **the metadata provider and evaluator version**: comparing two fake text fields lets both engines PASS on unverified data.

### 22.2. Performance and Resilience Testing

- **Large files:** stream reads, cap RAM/cell sizes, never `Files.readAllBytes` on unbounded large files.
- **Backpressure:** slow quarantine sinks/DBs must not drop files or commit checkpoints early.
- **Network flapping:** changing object availability records attempt evidence; never auto-mark READY if a file temporarily vanishes.
- **Object-store consistency/versioning:** resolve exact versions with read permissions; never silently fall back to `latest`.
- **Partial batch failure:** 1 of 100 tasks failing must not let 99 PASSes mark the batch complete.
- **High duplicate volume:** deduplicate before counting; detect metadata conflicts when same key has different bytes.
- **Many partitions:** check expected partition sets without firing millions of alerts; grouped incidents keep per-file refs.
- **Retention:** expired raw with surviving metadata clearly reports replay capability.
- **Security:** malformed compressed files hit decompression limits; ZIP path traversal cannot write outside permitted paths.
- **Time:** daylight saving/UTC offsets/source timezones must not corrupt business dates or deadlines (e.g., across multiple countries).

## 23. Practice Exercises

### 23.1. Problem A — Distinguishing Denominators

A batch has a finalized manifest:

| File key | Expected logical records | Status | Verified rows |
| --- | ---: | --- | ---: |
| WEB | 6,000 | VERIFIED | 6,000 |
| POS | 3,000 | VERIFIED | 3,000 |
| PARTNER | 1,000 | MISSING | Unmeasured |
| **Total** | **10,000** | | **9,000** |

**Questions:**

1. Compute verified file coverage and verified record coverage at cutoff.
2. If both arrived files parsed successfully, can you publish "100% loaded files valid"? Can you publish "batch complete"?
3. If PARTNER arrives with 1,000 records yet its checksum differs from the manifest, what is verified file coverage? What is observed coverage?
4. If an additional `WEB-V2` appears without producer confirmation superseding `WEB-V1`, how do you handle both versions?
5. If PARTNER's expected record count is missing because the manifest is not finalized, can you assume 0 to calculate coverage?

### 23.2. Problem B — Structure and Integrity

Given CSV:

```csv
order_id,amount_minor,comment
O-001,1000,"Has comma, in content"
O-002,2000,"Multiline delivery:
arrives at warehouse in 2 days"
O-003,3000,"""Quotes"" in note"
```

6. How many **logical data records** and how many **physical lines** are there? Why do they differ?
7. Using `String.split(",")` on row O-001, what goes wrong?
8. If a file's size matches the manifest yet its SHA-256 differs, is there basis to say the byte contents are identical?
9. If the expected checksum is the hash of decompressed bytes while you hash the `.gz`, does a mismatch prove data corruption?
10. If the header renames `amount_minor` to `amount` without migration, which gate should alert?
11. A file contains only the header, while the finalized manifest has `expected_rows=0`. When can it PASS?
12. If a partner sends Parquet, why does checking "file has valid magic/footer" not prove all rows are readable?

### 23.3. Problem C — Record Counts and Missing-Data Incidents

In a file expecting 5,000 logical records:

```text
Captured source records: 5,000
Successfully parsed:     4,900
Parse-failed:              100
Accepted:                4,870
Quarantined parsed:         20
Pending parsed:             10
```

13. Which two reconciliations hold? Do `parsed+parse_failed=captured` and `accepted+quarantined+pending=parsed` match?
14. Can you say 4,870 accepted rows means the source expected only 4,870?
15. If the 100 parse-failed rows are excluded from the DQ input table, does the invalid rate over 4,900 records represent the quality of the 5,000 source records?
16. If 5,000 rows parsed yet the source manifest expected 5,200, at which steps might the 200 be missing?
17. If a retried record was counted three times, why can `accepted+quarantined+pending=captured` under `COUNT(*)` still falsely match?
18. If a source sends no file at all, is creating a fake error record with `record_id=UNKNOWN` appropriate?

### 23.4. Problem D — SQL/Java and As-Of

19. From `dq_expected_batch_files`, write SQL returning files with no observed version at cutoff via `LEFT JOIN`, without dropping expected rows.
20. Write SQL detecting file keys present in `dq_observed_file_versions` but absent from the expected manifest.
21. Write SQL identifying `version_n>1` for one logical file key lacking a supersession policy.
22. Explain why the SQL view uses `available_at≤check_as_of` and might not see an object currently uploading.
23. Why does Java use `MessageDigest SHA-256`, `CharsetDecoder REPORT`, and a logical-record CSV parser instead of `Files.readAllLines` + `split`?
24. In Java, why is re-checking `Files.size` after scanning **insufficient** against mutable objects?
25. PARTNER arrives at 07:35 vs. a 07:00 deadline. At 07:40 checksum/schema/count pass: how do you record historical results?
26. If the consumer crashes after saving the inspection but before committing its offset, what prevents duplicate findings?

### 23.5. Problem E — Release Policy and Monitoring

27. Propose separate policies for an **hourly marketing dashboard** and an **end-of-day settlement ledger** when one source is missing 20% of records.
28. Design an evidence JSON for `MISSING_EXPECTED_FILE` including manifest/version, file key, source, cutoff, expected count, unknown actual count, reason, owner, and refs.
29. If verified file count is 3/3 and record count matches 10,000/10,000, yet a uniqueness rule finds 2,000 duplicate logical IDs, may it publish?
30. List at least eight fields needed to reproduce the conclusion "batch incomplete at 07:00" after the source backfilled at 07:35.
31. Design alert grouping for 100,000 parser errors from one producer release while still allowing per-record lookup.
32. If the expected manifest has complete file keys yet omits a mandatory source due to a flawed manifest build, why does `expected LEFT JOIN observed` fail to catch it? What independent check is required?

### 23.6. Guided Answers

**Problem A — Questions 1–5**

- Verified file coverage: `2/3≈66.67%`. Verified record coverage: `(6000+3000)/(6000+3000+1000)=90%`.
- You can state **2/2 arrived files passed file checks**, while explicitly noting **2/3 expected files**. Never declare the whole batch complete while PARTNER is missing.
- If PARTNER arrives with a mismatched checksum, observed expected-file coverage is **3/3=100%**, while verified file coverage remains **2/3≈66.67%** (assuming WEB/POS stay VERIFIED). Having a file does not mean having a passing file.
- WEB-V1 and WEB-V2 both active require **CONFLICTING_FILE_VERSIONS** or an evidence-backed, as-of supersession policy. Never arbitrarily take `MAX(version)`; never combine data from both.
- Unfinalized expected manifest / missing count ⇒ `MANIFEST_NOT_READY/INDETERMINATE` for checks requiring expected counts. Never substitute 0.

**Problem B — Questions 6–12**

- There are **3 logical data records**: O-001, O-002, O-003. There are **5 physical lines** counting the header and the embedded newline in O-002's comment: header 1, O-001 1, O-002 2, O-003 1.
- `String.split(",")` splits on the comma inside `"Has comma, in content"`, creating two fake fields and breaking structure.
- Size matching with a differing checksum is a **byte content mismatch** if the expected digest was properly computed/issued; you cannot claim identical bytes.
- Hashing compressed vs. uncompressed compares different representations; align the **digest stage** first instead of assuming corruption.
- `SCHEMA_MISMATCH` unless an approved **schema evolution/mapping version** exists.
- A header-only file can PASS when **manifest is finalized**, expected logical data rows = 0, header/schema match, file version/integrity pass, and empty-file policy permits it.
- A Parquet footer is only part of structural verification; pages/row groups can still be corrupt. Choose full scan/parse depth per policy.

**Problem C — Questions 13–18**

- `4900+100=5000` and `4870+20+10=4900`; both invariants hold at the **same grain and point in time**.
- 4,870 accepted rows do not turn `expected=5000` into 4,870. Report parse failures, quarantined, and pending counts.
- No: removing 100 parse-failed rows from the denominator measures only the **successfully parsed** subset, hiding source failures. Report rates over 5,000 captured with a breakdown by category.
- Missing 200 could stem from incomplete producer export, file truncation, parser drops/rejects, flawed dedup, output loss, or wrong manifest counts; trace boundary by boundary.
- If retries inflate both captured and accepted identically, the count equation **still balances** while the grain is wrong. Distinct source record versions / business identities and replay checks are needed.
- A source failing to send a file is an **expected file/batch/partition-level incident**; do not invent a fake `UNKNOWN ID` record to represent nonexistent source data.

**Problem D — Questions 19–26**

- Section 13's query starts from `dq_expected_batch_files`, `LEFT JOIN` observed on `batch_id,file_key` and cutoff. `version_n=0` flags missing. Never drive from observed, as missing expected items disappear.
- Section 13.2's query selects observed then `LEFT JOIN` expected and filters `e.file_key IS NULL`.
- Section 13's query identifies conflicting versions when `COUNT(o.object_version)>1` for the same expected file at cutoff.
- `available_at≤as_of` selects only objects usable at cutoff; objects newly seen yet unusable are excluded. Section 13.3's query finds non-usable arrivals to distinguish them.
- `SHA-256` verifies byte integrity against the manifest, `CharsetDecoder REPORT` catches invalid UTF-8, and the CSV parser handles quotes/newlines accurately to avoid miscounting logical records. `Files.readAllLines` consumes excess memory on large files and breaks on quoted newlines.
- A size recheck only detects some mutations; it misses same-size overwrites, races, or mutations between hashing and parsing. Immutable versions/frozen staging snapshots and provenance are needed.
- At 07:00 cutoff: retain `MISSING/LATE` and SLA-fail evidence. At 07:40 create a new run that may be content-complete after checks; **never delete old states**.
- Advance checkpoints after durable writes; on retry use `(batch,file,object version,rule version,run)` as the logical idempotency key and compare content on conflict rather than creating duplicate results.

**Problem E — Questions 27–32**

- The marketing dashboard may allow `PROVISIONAL` numbers if policy permits, stating 80% coverage, missing source, and inference limits. The settlement ledger must likely remain **BLOCKED** until all sources arrive, reconcile, and pass all hard gates.
- Evidence should include `batch_id,manifest_id/version,state,source_owner,expected_file_key,source_system,source_object_version(if known),as_of,expected_logical_rows,observed_rows=null,verification_status,reason_code,source/evidence refs,owner,evaluated_at`.
- Do not publish solely because file-level counts match. The uniqueness gate can FAIL; 10,000 rows can contain 2,000 duplicates, so a **separate business quality gate** must be evaluated.
- To replay 07:00 you need `batch_id,manifest_version,expected_files,expected_counts,source object versions (if any),received_at/available_at,as_of,rule/schema/parser versions,inspection outcomes,evidence_refs,check_run_id,state history`.
- Group incidents by `source_system,producer_version,business_window,batch_id,rule_id,reason_code`; store affected row counts, first/last seen, owner, severity, and restricted lists/references to individual file/record IDs.
- `Expected LEFT JOIN actual` only detects gaps **relative to the expected manifest itself**. If the manifest omitted a source, reconcile against **approved source contracts, source registry, partition calendar, expected tenants, or independent upstream delivery control totals**. A flawed expectation frame cannot validate itself.

## 24. Pre-Release Checklist for Batch Control Results

- [ ] Defined **business date, source timezone, batch ID, target population, record grain, cutoff, and deadline**.
- [ ] Obtained an **independent, versioned, authoritative expected manifest in FINALIZED state**.
- [ ] Cross-checked the manifest against source registry/schedule/expected partitions so sources are not omitted from expectations.
- [ ] Recorded every expected file key, source, object version, schema, encoding, count kind, and expected rows.
- [ ] Never inferred expected counts from observed files; never used `COALESCE(NULL,0)` when source confirmation is missing.
- [ ] Distinguished **observed/receiving/finalized/verified/missing/rejected/evaluation error**.
- [ ] Read files only after a valid producer completion signal or atomic commit contract.
- [ ] Identified objects by **source namespace + logical key + immutable version/ref**, not filename alone.
- [ ] Computed and compared digests of the **same byte representation** per manifest; never assumed ETag is MD5.
- [ ] Checked size, SHA-256, compression, UTF-8/encoding, and file signature with separate evidence.
- [ ] Bounded file size, decompression expansion, parser field/record lengths, memory, and CPU.
- [ ] Checked header/schema names/order/types/nullability/version per contract, not just column count.
- [ ] For CSV, counted **logical records** (quoted commas/newlines/escaped quotes), not physical line counts.
- [ ] For JSONL, validated every JSON object, duplicate keys/schema, and blank-line policy.
- [ ] For Parquet/Avro, checked footer/row groups/schema compatibility and read data to the required depth.
- [ ] Documented handling for empty files, `expected=0` periods, record count mismatches, and late sources.
- [ ] Detected **missing, unexpected, and duplicate/conflicting file versions** from expected/observed sets.
- [ ] Ensured each mandatory expected file has exactly one eligible verified version at cutoff.
- [ ] Reconciled per-file expected vs parsed logical rows and trailer counts where applicable.
- [ ] Reconciled source captured = accepted + quarantined + pending over **distinct record versions**.
- [ ] Tracked source manifest coverage before concluding file-level/record-level DQ; never hid raw parse failures.
- [ ] Never allowed file integrity/structure PASS to compensate for record-level or batch-level DQ FAIL.
- [ ] Output `INDETERMINATE` when a mandatory gate did not run, timed out, or lacked references.
- [ ] Distinguished byte integrity, serialization validity, data accuracy, and timeliness; they are not synonymous.
- [ ] Stored expected vs actual counts/versions/hashes, source refs, rule versions, evidence, as-of, and run IDs.
- [ ] Preserved **historical evaluations** at the SLA deadline even when later backfills succeed.
- [ ] Implemented **idempotent delivery/checkpoints/outbox**, conflict detection, and run/snapshot revisions on retry.
- [ ] Upon correction, re-ran all affected file/batch gates and recorded supersession without overwriting old results.
- [ ] If partial release is permitted, labeled `PROVISIONAL`, missing scope, and downstream limits; otherwise blocked.
- [ ] Separated `READY_FOR_RELEASE_APPROVAL` from `PUBLISHED`.
- [ ] Monitored coverage, missing/extra/conflicting files, checksum/parser failures, record gaps, and lateness by source.
- [ ] Added alerts for **evaluator failures**, source manifest errors, and evidence retention gaps.
- [ ] Excluded raw/PII from alerts; used access-controlled, audited evidence refs.
- [ ] Verified checksums/sizes from real bytes, not just unverified metadata strings.
- [ ] Tested both SQL/Java, edge cases, replays, mutable-file races, delayed arrivals, and schema changes.

## 25. Key Takeaways

**Batch control has multiple layers: expected manifest → received files → file bytes and versions → structure and logical records → batch-wide reconciliation → release authorization.** A parseable file does not ensure the right version; having all three files does not ensure enough rows or valid content; and a batch that "loaded everything available" does not mean all expected sources arrived.

In **DATA_QUALITY**, ground decisions in **authoritative manifests and cutoffs**, separate **MISSING**, **FAILED**, and **NOT_READY** from **PASS**, verify checksum/encoding/schema/record counts with evidence, and preserve history when sources arrive late or are corrected. PostgreSQL reconciles expected against observed and computes coverage at the right grain; Java verifies bytes, UTF-8, and CSV structure; while **source provenance, idempotency, reconciliation, monitoring, and release policy** determine whether a batch is truly trustworthy for use.
