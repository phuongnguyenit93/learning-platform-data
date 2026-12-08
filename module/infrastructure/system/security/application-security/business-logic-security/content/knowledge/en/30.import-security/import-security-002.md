# Import schema validation

## Lesson objectives

Import schema validation is the process of verifying whether an imported data batch complies with a published input contract: which version applies, which fields are allowed to appear, required fields, data types, value domains, and the structure of each record.

In business logic security, a readable file is not necessarily a valid request. A CSV file with all expected columns can still contain another organization's `tenantId`, request a price modification, or include rows that push an order's total quantity beyond its limit. Therefore, schema validation is one input control layer; import operations also require object-level authorization, business state checks, and invariants enforced at write time.

After this lesson, you will be able to:

- Design an import contract using an allowlist of fields and explicit versioning.
- Distinguish parser errors, schema errors, batch-wide errors, and business errors.
- Normalize data without silently changing the meaning of invalid data.
- Organize a staging, confirmation, and commit flow that re-checks permissions, states, and limits.
- Handle duplicate imports, partial failures, and error reporting without creating ways to bypass business rules.

## 1. Why does import need a dedicated control boundary?

A standard UI form might only allow selecting a product and quantity. In contrast, a hastily implemented import feature often accepts a multi-column table and maps it directly onto entities. When that happens, the file uploader can influence attributes that were never editable in the UI.

For example, the `OrderLine` entity has fields `tenantId`, `orderId`, `sku`, `quantity`, `unitPrice`, and `approved`. If the program binds every column name matching a property name, a file containing an extra `unitPrice` or `approved` column can interfere with pricing and approval steps. This is an input attribute control issue commonly known as mass assignment.

Two design conclusions:

1. Use a dedicated DTO for imports containing only the data that this operation actually permits users to propose.
2. Every data write path, including UI, APIs, imports, and background tasks, must pass through the corresponding business rules.

Do not treat data as trusted simply because the sender has upload permissions, the file was generated from an official template, or another service validated it earlier.

## 2. Running scenario: adding lines to a draft order

Suppose the system allows importing line items into an order currently in `DRAFT` status. This feature only adds new lines and does not support overwriting or updating existing lines.

The request context includes:

- The actor's identity and tenant are determined by the server's authentication mechanism.
- `orderId` identifies the target order; the server must verify that the order belongs to the tenant and the actor has permission to edit that specific order.
- `schemaVersion` identifies the applied import contract.
- The idempotency key is sent according to the API contract, outside the line-item data columns.

Each row may only have three fields:

| Field | Structural and value rules | Meaning |
|---|---|---|
| `externalLineId` | ASCII string of 1 to 64 characters; starts with a letter or digit, remainder may contain `.`, `_`, `-` | Line identifier provided by the sender; case-sensitive |
| `sku` | After normalization, ASCII string of 1 to 32 characters, starts with a letter or digit, remainder may contain `_`, `-` | Product code to be looked up by the server |
| `quantity` | Integer from 1 to 1,000 | Proposed quantity for the order line |

The contract also specifies:

- A file contains between 1 and 5,000 data rows.
- Fields outside the list are rejected, even if their value is empty.
- Two rows with the same `externalLineId` after normalization are rejected.
- `externalLineId` must not collide with a line already present in the order because this is an append-only operation.
- Total order quantity after import must not exceed 100,000; the total for each SKU in the order after import must not exceed 5,000.
- Prices are retrieved from server-side pricing policy at commit time; the file has no authority to set prices.
- Lines cannot be added once the order has left `DRAFT` status.

The numbers above are illustrative policy values for this lesson, not default thresholds for every system. In particular, order-wide limits must consider both existing data and incoming data, not just the current file.

Example of a schema-valid CSV:

```csv
externalLineId,sku,quantity
line-001,BOOK-01,2
line-002,PEN_BLUE,10
```

The following file must be rejected because it contains a field outside the contract:

```csv
externalLineId,sku,quantity,approved
line-001,BOOK-01,2,true
```

Having order approval permission does not make the `approved` column valid in a line-addition operation. If importing approval decisions is needed, design a separate operation with its own schema, permissions, and state transition conditions.

## 3. Separating validation layers by responsibility

| Layer | Question to answer | Error examples |
|---|---|---|
| Ingestion and parser | Can the input resource be read within the allowed budget? | File too large, malformed CSV quotes, workbook exceeds decompression limit |
| Schema | Does the data match the declared structure, types, and value domains? | Missing `quantity`, negative value, extra `tenantId`, invalid version |
| Whole batch | Do records within the same batch conflict with each other? | Duplicate `externalLineId` after normalization |
| Authorization and business | Is the principal allowed to perform this operation on the involved objects? | Order belongs to another tenant, product not sellable, order already approved |
| Transaction and invariants | Do conditions still hold when data is written concurrently? | Two batches together push total quantity over the limit |
| Idempotency | Does resending the same operation produce additional effects? | User retries after a lost response and lines are added again |

A check may need to occur at multiple points. For example, order status is checked during preview to report errors early and re-checked at commit to protect data against concurrent changes.

Do not cram permission queries or full business logic into JSON Schema and assume the validator replaces the business service. Conversely, do not force the service to guess the meaning of unparsed strings.

## 4. Designing closed and versioned schema contracts

### 4.1. Reject unknown fields instead of arbitrary mapping

A closed contract means only listed fields are valid. Control fields such as `tenantId`, `ownerId`, `approved`, `status`, and `unitPrice` do not belong in the line-addition schema.

Do not silently ignore unknown fields. If an old template sends `qty` while the system expects `quantity`, ignoring `qty` and assigning a default quantity can corrupt data. Returning an accurate error helps the sender fix their contract rather than relying on guesswork.

If price modification is needed, create a separate schema and price adjustment operation. That operation still requires appropriate permissions, adjustment limits, and an approval workflow if required by business rules.

### 4.2. Example contract for JSON

An API accepting JSON data can describe its structure as follows:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["schemaVersion", "orderId", "lines"],
  "properties": {
    "schemaVersion": {
      "const": "order-lines.v1"
    },
    "orderId": {
      "type": "string",
      "pattern": "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
    },
    "lines": {
      "type": "array",
      "minItems": 1,
      "maxItems": 5000,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["externalLineId", "sku", "quantity"],
        "properties": {
          "externalLineId": {
            "type": "string",
            "minLength": 1,
            "maxLength": 64,
            "pattern": "^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$"
          },
          "sku": {
            "type": "string",
            "minLength": 1,
            "maxLength": 32,
            "pattern": "^[A-Z0-9][A-Z0-9_-]{0,31}$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 1000
          }
        }
      }
    }
  }
}
```

The schema above checks the format of `orderId`; it does not prove the order exists or that the caller has access to it. Similarly, a `sku` matching the character pattern does not prove the product is still for sale.

`additionalProperties: false` must be placed on both the outer object and each line item object. Closing the outer object does not automatically close nested objects.

Do not use `uniqueItems: true` as a substitute for uniqueness checking on `externalLineId`. Two objects with the same ID but different quantities are still distinct JSON elements. Checking for duplicates on a key must be performed separately.

This example illustrates schema structure; during implementation, select a validator supporting the exact specification version and configure error handling appropriately. For some format keywords, validation behavior depends on the validator and its configuration. Even after a format regex passes, application code still needs to parse IDs into their corresponding types before use.

### 4.3. Do not auto-guess versions

Each job stores the selected schema version and processing rule versions needed for traceability. Unsupported versions must produce an explicit error; do not try different schemas until one happens to accept the data.

When adding a required field or changing data semantics, establish a clear versioning and migration plan. Missing values must not default to a sensitive decision like `approved=true`.

## 5. Format adapters: CSV, XLSX, and JSON do not share the same data types

The business schema should receive strongly typed DTOs, while each format needs an adapter that reads data according to its own rules.

| Format | Common pitfalls | Policy to publish |
|---|---|---|
| CSV | All fields start as strings; delimiters, quotes, and encodings can vary | Encoding, delimiter, header, numeric representation, and blank line handling |
| XLSX | Cells can be numbers, strings, formulas, or dates; long codes may lose precision in spreadsheet software | Identifier columns must be text, formula handling, accepted sheets, workbook limits |
| JSON | Values are typed, but parsers may handle duplicate keys or large numbers differently | Reject duplicate keys, exact number parsing, depth and length limits |

### 5.1. Check headers before converting to a map

A CSV can contain two columns with the same name. If the adapter immediately puts headers into a `Map`, one value can overwrite the other before the validator sees the data.

The adapter must:

1. Read the original header list in order.
2. Handle any leading BOM according to the published encoding policy.
3. Detect empty headers, duplicate headers, missing fields, and unknown fields.
4. Verify each record has the exact cell count; do not ignore extra cells.
5. Only then construct a column-name mapping structure.

In this example, header names must be spelled exact and are case-sensitive; the order of the three columns may vary. Do not infer `Quantity`, `qty`, or `số lượng` as `quantity`.

Do not use `split(",")` to parse CSV: commas can appear inside quoted fields. Record numbers also do not always match physical line numbers because a CSV field may contain newlines.

For JSON, duplicate keys must be blocked at the parser level before converting into an object or map. An object whose keys have already been overwritten by the parser lacks the information for the schema validator to detect the original ambiguity.

### 5.2. Avoid lossy type coercion

In this lesson's CSV, `quantity` is represented as integer decimal digits without grouping separators, exponents, or fractional parts. Values like `1,000`, `1.000`, `1e3`, or `1.5` do not conform to the accepted representation. `0002` is also rejected under this contract.

In JSON, `quantity` is an integer according to the schema. Do not convert a decimal number to `int` by truncating the fractional part. If the adapter uses `BigDecimal`, conversions like `intValueExact()` detect non-integer or out-of-`int`-range values instead of silently truncating data.

Identifier numbers, account numbers, and product codes are strings, not numbers for arithmetic. Losing leading zeros or rounding a long code can change the business object. If the source file already lost information, the validator cannot restore it by guessing leading zeros.

If another schema allows monetary inputs, use the smallest currency unit or a decimal type with a defined scale; do not use binary floating-point numbers as a basis for monetary comparisons. If importing timestamps, publish the pattern and timezone; do not guess between day/month and month/day.

### 5.3. Formulas and interpreted content

For a workbook adding order lines, the adapter does not need to evaluate formulas or fetch data from external links. Policy can require all three columns to be literal values and reject formula cells, even when the workbook contains cached calculated results.

For CSV, a string starting with `=` is still string data at CSV-read time. Formula risk also arises when the system exports data back to spreadsheets. Therefore, error reports and exported data must be written as text or handled according to the target format's safe export policy.

Do not treat a system-wide ban on the `=` character as a substitute for schema and output controls. In this lesson's schema, identifiers already have specific allowed character sets; free-text description columns in other schemas require their own policies.

## 6. Bounded normalization and re-validation after normalization

Normalization brings accepted representations to a single canonical value. Its job is not to turn all invalid data into something that looks valid.

For the example CSV adapter:

- Strip leading and trailing whitespace from `externalLineId`, `sku`, and `quantity`.
- Preserve case on `externalLineId`.
- `sku` accepts only the allowed ASCII alphabet, then converts to uppercase using a locale-independent rule.
- Do not remove internal spaces in SKU, strip diacritics, replace visually similar Unicode characters, or truncate overly long strings.
- Check length and pattern after normalization; raw cell length limits were already enforced earlier by the parser.

For example, `book-01` and ` BOOK-01 ` both become `BOOK-01`. Conversely, `BOOK 01` must not be turned into `BOOK01` because it could point to a different product.

All duplicate-key checks must use the final normalized value. Two rows `line-001` and ` line-001 ` are duplicates under this contract, even though the raw source strings differ.

For the JSON Schema above, input `sku` must already be uppercase. If the JSON API also wishes to accept lowercase and outer whitespace, the normalization step before schema validation must be explicitly documented. Do not let two adapters maintain conflicting hidden rules.

## 7. Resource limits are part of the ingestion contract

`maxItems` does not protect the parser if the parser loads a massive file into memory before the validator runs. Limits must be placed at multiple points along the read pipeline.

An illustrative configuration:

| Resource | Illustrative limit | Enforcement point |
|---|---|---|
| Upload payload | 5 MiB | While receiving the request, not only after writing completes |
| Total decompressed data | 20 MiB and per-entry limits | While reading compressed workbooks |
| Data row count | 5,000 | In parser and schema loops |
| Columns scanned | 20; still must match the exact 3 schema columns afterward | When reading headers and records |
| Cell content length | 200 characters | Before normalization and DTO mapping |
| Time and concurrency | Per service processing budget | Parser, queue, and worker |
| Errors returned to user | First 100 errors | Error collector |

These limits should be tuned to actual data types. Beyond total bytes, workbooks also need limits on sheet count, entry count, and scanned cells; JSON needs depth and token length limits matching parser capabilities.

The displayed error limit is not a limit on how many errors exist. Once 100 errors have been collected for return, the job must still be marked invalid. If validation stops early due to budget exhaustion, the status must indicate that validation is incomplete; never report unchecked rows as valid.

## 8. Java example: CSV row schema validation

The following snippet uses Java 17 types to illustrate post-parser validation. The adapter has already verified non-duplicate headers, exact cell counts, encoding, and resource limits. `rows` contains only data records; record number 1 is the first record after the header, not the physical line number in the file.

This validator implements an all-or-nothing batch policy. It does not yet query orders, products, permissions, or the database, and performs no commits.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class ImportRowSchema {
    private static final int MAX_ROWS = 5_000;
    private static final int MAX_REPORTED_ERRORS = 100;
    private static final Set<String> COLUMNS =
            Set.of("externalLineId", "sku", "quantity");

    private static final Pattern LINE_ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern RAW_SKU =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9_-]{0,31}");
    private static final Pattern QUANTITY =
            Pattern.compile("[1-9][0-9]{0,3}");

    public record CleanLine(
            String externalLineId, String sku, int quantity) {}

    // recordNumber == 0 indicates a batch-wide error.
    public record Issue(
            int recordNumber, String field, String code, String message) {}

    public record Result(
            List<CleanLine> lines,
            List<Issue> issues,
            int totalErrors) {
        public boolean valid() {
            return totalErrors == 0;
        }

        public boolean errorsTruncated() {
            return totalErrors > issues.size();
        }
    }

    private static final class Errors {
        private int total;
        private final List<Issue> reported = new ArrayList<>();

        void add(int row, String field, String code, String message) {
            total++;
            if (reported.size() < MAX_REPORTED_ERRORS) {
                reported.add(new Issue(row, field, code, message));
            }
        }
    }

    public static Result validate(List<Map<String, String>> rows) {
        Errors errors = new Errors();
        List<CleanLine> clean = new ArrayList<>();
        Map<String, Integer> firstRowById = new HashMap<>();

        if (rows == null || rows.isEmpty() || rows.size() > MAX_ROWS) {
            errors.add(0, "", "INVALID_ROW_COUNT",
                    "The batch must contain between 1 and 5000 records.");
            return finish(clean, errors);
        }

        for (int index = 0; index < rows.size(); index++) {
            int row = index + 1;
            Map<String, String> cells = rows.get(index);
            if (cells == null || !cells.keySet().equals(COLUMNS)) {
                errors.add(row, "", "INVALID_COLUMNS",
                        "Each record must contain the exact three allowed fields.");
                continue;
            }

            int errorsBeforeRow = errors.total;
            String lineId = strip(cells.get("externalLineId"));
            String rawSku = strip(cells.get("sku"));
            String rawQuantity = strip(cells.get("quantity"));
            String sku = null;
            int quantity = 0;

            if (lineId == null || !LINE_ID.matcher(lineId).matches()) {
                errors.add(row, "externalLineId", "INVALID_LINE_ID",
                        "Line ID format is invalid.");
            } else {
                Integer firstRow = firstRowById.putIfAbsent(lineId, row);
                if (firstRow != null) {
                    errors.add(row, "externalLineId", "DUPLICATE_LINE_ID",
                            "Line ID duplicates record " + firstRow + ".");
                }
            }

            // Validate ASCII before uppercasing to avoid unintended transformations.
            if (rawSku == null || !RAW_SKU.matcher(rawSku).matches()) {
                errors.add(row, "sku", "INVALID_SKU",
                        "SKU format is invalid.");
            } else {
                sku = rawSku.toUpperCase(Locale.ROOT);
            }

            if (rawQuantity == null
                    || !QUANTITY.matcher(rawQuantity).matches()) {
                errors.add(row, "quantity", "INVALID_INTEGER",
                        "Quantity must use integer digits per the contract.");
            } else {
                // Regex already bounds to at most four digits before parsing.
                quantity = Integer.parseInt(rawQuantity);
                if (quantity > 1_000) {
                    errors.add(row, "quantity", "OUT_OF_RANGE",
                            "Quantity per line cannot exceed 1000.");
                }
            }

            if (errors.total == errorsBeforeRow) {
                clean.add(new CleanLine(lineId, sku, quantity));
            }
        }

        return finish(clean, errors);
    }

    private static String strip(String value) {
        return value == null ? null : value.strip();
    }

    private static Result finish(List<CleanLine> clean, Errors errors) {
        return new Result(
                errors.total == 0 ? List.copyOf(clean) : List.of(),
                List.copyOf(errors.reported),
                errors.total);
    }
}
```

Key points to preserve when applying this pattern:

- Column lists are compared exactly. Unknown columns are not stripped away prior to entity mapping.
- ASCII validation on SKU happens before uppercasing; locale rules must not dictate product identifiers.
- `quantity` is bounded in syntax and length before parsing; do not truncate fractions or replace separators.
- Duplicate `externalLineId` values are detected after normalization across all records in the batch, not only between adjacent rows.
- `totalErrors` is tracked independently from the returned error list. Exhausting error storage capacity does not make `valid()` return `true`.
- Whenever any error occurs, `lines` returns empty so callers cannot accidentally commit rows that passed validation.

If using streaming for larger batches, replace the in-memory list with a bounded staging area. You must still ensure no business effects are written for earlier rows before knowing the batch is accepted under the atomicity policy.

## 9. Passing schema validation is not enough to write data

A row `line-001,BOOK-01,2` can be completely valid structurally yet prohibited from execution. After schema validation, the business service must verify at least three groups of conditions.

### 9.1. Object-level authorization

The server must verify permission to modify the specific order, not just permission to call the import endpoint. Look up orders and products within the authenticated tenant scope; an ID being a UUID grants no access permission.

If another schema includes `customerId`, `warehouseId`, or `approverId`, each reference must still be checked against its corresponding scope and policy. Do not automatically create new referenced records simply because an ID is not found, unless that behavior is explicitly designed and authorized.

Background tasks must retain sufficient principal and target object context to re-verify permissions. Do not use broad service account privileges as an excuse to bypass the requester's permissions. If that user loses permissions after upload, the worker must apply the published authorization policy; in this example, edit permission is re-checked at commit time.

### 9.2. State and business invariants

The service must construct the post-addition order state and verify:

- The order is still in `DRAFT` and allows adding lines.
- Products exist, are active, and belong to an allowed scope.
- No `externalLineId` collides with existing lines.
- Total order quantity and per-SKU totals remain within limits.
- Prices, taxes, or discounts are determined by authoritative server-side policies.

If the per-SKU total maximum is 5,000, checking `quantity <= 1,000` per row is insufficient. Six rows of the same SKU, each with quantity 1,000, all pass schema validation but violate the invariant when combined.

Similarly, if an order currently has 99,999 items in total quantity, a valid row with quantity 2 exceeds the order-wide limit. This is a check on the resulting state, not an isolated property of an input row.

### 9.3. Concurrent changes

Between preview and commit, someone else might add items or approve the order. Even two jobs with identical input data can observe different database states.

State-dependent conditions must be re-checked within appropriate transactions and concurrency controls. Locking an order record only protects the order's invariants if every related write path follows that locking convention. One job locking properly while another API writes directly can still break the guarantee.

If an invariant involves a resource shared across multiple orders, such as inventory, concurrency must be controlled on that resource itself via conditional operations, locks, or appropriate consistency mechanisms. Locking an individual order does not protect global inventory.

## 10. Staging, preview, and commit flow

```mermaid
flowchart TD
    A[Receive file and auth context] --> B[Resource-bounded parser]
    B --> C[Schema validation and normalization]
    C --> D[Batch duplicate and constraint checks]
    D --> E[Staging bound to tenant, principal, and version]
    E --> F[Preview and early business checks]
    F --> G[Confirm exact job and exact data]
    G --> H[Transaction: re-check permissions, state, and invariants]
    H --> I[Write lines, audit, status, and idempotency result]
```

Each step can fail and must produce an explicit state. The diagram illustrates the happy path; it does not imply every uploaded batch reaches commit.

A job state machine might include:

```text
RECEIVED -> VALIDATING -> READY -> COMMITTING -> COMMITTED
                     -> REJECTED
                              READY -> EXPIRED
                              READY -> REJECTED
```

`REJECTED` represents data rejected by contract or business rules. Infrastructure failures must be distinguished from data errors, with separate retry policies. If a worker stops in `COMMITTING`, recovery must determine whether the transaction result was already persisted before retrying; never unconditionally reset the state to `READY` and rerun.

Staging should store or reference:

- Tenant, initiating principal, and target object.
- Schema version, normalized DTOs, and source file trace per retention policy.
- Hash of the interpreted content, validation status, and preview expiration time.
- Order or related data versions if optimistic locking is used.
- Row count, error count, and displayable error details.

The confirmation API should accept a job identifier or token bound to the exact staging snapshot, rather than accepting an arbitrary list of rows back from the browser. The server continues to check job ownership and tenant scope. If editing a batch before confirmation is allowed, create a new snapshot and rerun affected checks.

Prices displayed in preview must have an explicit policy. In an example where prices are fetched at commit time, preview is an estimate; if the product requires the user to confirm the exact displayed price or total, price changes must invalidate the preview or require re-confirmation.

## 11. Transactions and idempotency at commit

An outline for an atomic batch commit operation:

```text
commitImport(authenticatedActor, jobId, idempotencyKey):
    fetch staging snapshot for tenant and check job permissions
    verify snapshot passed validation, is not expired, and is unmodified
    compute requestFingerprint from version + target + normalized data

    begin transaction
        acquire idempotency ownership via DB unique constraint
        if same key with different fingerprint: return conflict error
        if same key already committed: return stored result

        lock order within actor's tenant
        re-check edit permission, DRAFT status, and relevant version
        look up products, current pricing policy, and reference data
        check externalLineId against existing data
        construct resulting state and verify all invariants

        insert all order lines
        write audit and outbox if events need to be emitted
        record idempotency result and transition job to COMMITTED
    commit transaction
```

This is a design outline, not copy-pasteable code. Acquiring idempotency ownership must handle two concurrent requests; a “select to check if exists, then insert” pattern without a unique constraint still has a race condition.

Guarantees to ensure:

- Idempotency key scope is bound to tenant, operation type, and target object per API contract. Knowing the same key string must not allow retrieving another tenant's result.
- The fingerprint includes data meaningful to the operation. Reusing a key while changing `orderId`, version, or quantity must be detected; do not compare only filenames.
- Success results are persisted consistently with the order lines. If connection drops after commit, a retry returns the persisted result rather than inserting lines again.
- A unique constraint such as `(tenant_id, order_id, external_line_id)` protects line identity at the storage layer. It supports integrity but does not replace permissions and state rules.
- All additions or multiplications on quantities and money must use types with sufficient range and overflow checks as appropriate for the implementation.
- Audit, outbox, and job status can share the same transaction only if they reside within the same transaction boundary. If they span different systems, design explicit coordination and recovery.

A hash of the file or normalized data only helps identify content. It does not prove the principal has permission and does not by itself guarantee an operation produces an effect only once. Two files differing in ordering or whitespace can represent the same request; the contract must define what affects the fingerprint.

In this append-only example, resending the same data with a new idempotency key hits duplicate line ID validation against existing data. If the product wants to support updating existing lines, that is different semantics requiring explicit update conditions, versions, and permissions.

## 12. Error policy and partial success

The default in this lesson is all-or-nothing per batch:

- Parser, schema, or batch error: write no order lines.
- Permission, state, or invariant error at commit: roll back the entire business operation.
- Infrastructure error: determine the transaction outcome before retrying.

If a product requires partial success, treat it as an explicitly designed mode. Define the transaction unit, row processing order, how totals are checked after each application, per-row results, and retry behavior. Never assume that any row passing schema validation can be written immediately.

For example, two individual rows may each be addable to an order near its limit, but only one can exist in the final state. A partial success mode must have deterministic selection and result-reporting rules, not depend arbitrarily on thread execution order.

The API should also distinguish input errors, state conflicts, authorization denials, and system errors. Specific HTTP status codes depend on the service contract; callers should additionally rely on stable error codes rather than parsing human-readable message strings.

## 13. Helpful error reporting without disclosing unauthorized data

A schema error response might have the structure:

```json
{
  "jobStatus": "REJECTED",
  "validationComplete": true,
  "totalRows": 3,
  "totalErrors": 2,
  "errorsTruncated": false,
  "errors": [
    {
      "recordNumber": 2,
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity per line cannot exceed 1000."
    },
    {
      "recordNumber": 3,
      "field": "externalLineId",
      "code": "DUPLICATE_LINE_ID",
      "message": "Line ID duplicates record 1."
    }
  ]
}
```

When validation stops due to resource limits, do not present `totalErrors` as if all errors in the file are known. Return the number of errors detected so far along with `validationComplete=false` and a stop reason code, or omit a complete error total.

Do not return raw stack traces, SQL statements, server paths, or another tenant's data. Errors referencing unauthorized objects can use messages like “does not exist or is not permitted” per the system's anti-disclosure policy.

Source values echoed in errors must be length-bounded and sanitized appropriately for the display context. Imported data may appear in HTML, logs, and error report files; each medium has its own protection rules. Only users with permissions on the job may view or download that job's error report.

Audit logs should record job ID, principal, tenant, target object, schema version, row count, outcome, and commit timestamp. Avoid logging entire file contents or sensitive data in routine logs merely for diagnostics.

## 14. Abuse test matrix

Tests must verify business outcomes and persisted effects, not merely whether the validator throws an exception.

| Scenario | Primary detection layer | Observed outcome required |
|---|---|---|
| Adding `approved` or `unitPrice` column | Schema | Batch rejected; no entity attributes modified |
| Header `quantity` appears twice | Parser/adapter | Rejected before converting to a map |
| JSON has duplicate `quantity` key | Parser | Later value does not silently overwrite earlier value |
| Quantity `0`, `-1`, `1001`, `1.5` in CSV | Schema | Domain or representation error; value not auto-corrected |
| Long identifier or cell count exceeds budget | Ingestion/parser | Halts safely; batch not marked valid |
| Two line IDs differ only by outer whitespace | Whole batch | Duplicate detected after normalization |
| Over 100 errors in batch | Error collector | Returns at most 100 errors but batch still fails |
| SKU matches pattern but is disallowed | Business | No line referencing out-of-policy product added |
| Order belongs to another tenant | Object-level authorization | No out-of-scope data read or modified |
| Six rows of same SKU, each 1,000 | Resulting invariant | Rejected because SKU total exceeds 5,000 |
| Order total is 99,999, import adds 2 | Resulting invariant | Rejected; not checked on file in isolation |
| Valid preview, order approved before commit | State machine/transaction | Commit rejected; approved order receives no added lines |
| Initiator loses permission before worker commits | Runtime authorization | Worker does not use broad privileges to proceed on user's behalf |
| Two imports run concurrently near limit | Concurrency control | Final total stays within limit; no out-of-policy partial write |
| Same idempotency key, same data, sent concurrently | Idempotency | Only one business effect, consistent retry result |
| Same idempotency key but changed quantity | Idempotency | Reports conflict; new data not applied |
| Connection lost after DB committed | Recovery/idempotency | Retry retrieves persisted result, does not re-add lines |
| File or DTO modified after preview | Snapshot binding | Old confirmation cannot be applied to new data |
| Error report contains spreadsheet-meaningful string | Report export | Report does not interpret user data as formulas |

For concurrency scenarios, induce transaction interleaving in integration tests. Sequential requests do not prove locking or conditional updates work correctly.

After a commit error, inspect the order lines table, job status, idempotency records, and audit/outbox as designed. Returning an error response after writing half a batch is still a security and data-integrity failure.

## 15. Implementation practices to avoid

| Practice | Problem | Alternative |
|---|---|---|
| Importing directly into entities | Sender controls unauthorized attributes | Closed DTOs, explicit mapping through business service |
| Ignoring unknown columns and defaulting missing fields | Masks wrong templates or produces unintended sensitive values | Reject contract violations with clear error codes |
| Checking permissions only at upload | Permissions and state can change before writing | Re-check at commit |
| Validating only row by row | Individually valid rows can collectively break limits | Validate batch and resulting state |
| Writing rows while still parsing the file | Late-file errors leave partially applied data | Staging and commit under atomicity policy |
| Checking duplicates only within a chunk | Misses duplicate IDs across chunks | Job-wide check scope backed by DB constraints |
| Using filename as deduplication key | Renaming or reusing names does not reflect the same operation | Scoped idempotency key and clear fingerprint |
| Treating error report truncation as error-free | Invalid data gets marked valid | Separate actual error count from displayed error count |
| Locking order on only one write path | Other write paths can still break invariants | Consistent concurrency control convention across all write paths |

## 16. Applying this to a real import feature

When designing a new import, write the contract before writing data-mapping code:

1. Identify the exact business operation: create, update, replace, or state-transition request. Do not combine them merely because they share a file.
2. List allowed fields, required fields, types, bounds, normalization rules, and schema version.
3. Specify server-determined values and the objects requiring permission checks.
4. Define invariants on post-import state, including existing data and concurrent effects.
5. Publish the atomicity or partial-success policy, staging, preview expiration, and idempotency rules.
6. Separate structural checks from business checks while ensuring both sit on the mandatory execution path.
7. Use an abuse test matrix to verify rejected data produces no unauthorized effects.

A satisfactory design must answer: which row is allowed to propose what, who is authorized to apply proposals to which objects, which conditions must still hold at commit, and what happens when the same request is resent. Schema validation provides a clear input contract so those answers can be enforced consistently.
