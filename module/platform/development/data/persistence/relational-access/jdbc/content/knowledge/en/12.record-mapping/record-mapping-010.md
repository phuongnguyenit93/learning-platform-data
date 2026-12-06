# Designing Informative Mapping Errors Without Leaking Sensitive Data

In JDBC, record mapping is the process of converting a `ResultSet` row into a Java object, such as a DTO, domain object, or Java `record`. This process can fail due to `NULL` data, renamed columns, incompatible SQL types, out-of-range values, or status codes no longer present in the set of values the application understands.

A message like `Mapping failed` avoids leaking data yet makes root causes hard to trace. Conversely, logging the entire data row, SQL parameters, or raw driver messages can expose customer details, access tokens, and business data. Good design must satisfy **both requirements**: identify *which mapping step failed* and *keep source data values out of diagnostic channels*.

Within the **JDBC** module, this topic connects directly to `PreparedStatement`, `ResultSet`, `DataSource`, parameterized SQL, CRUD, and error organization at the data access layer. Lesson objectives:

- Identify common mapping errors and distinguish them from SQL execution errors.
- Design an error structure with stable error codes, query identifiers, row positions, and log-safe field names.
- Build a mapper using `ResultSet` with clear policies for `NULL`, invalid values, and `SQLException`.
- Log and return errors through APIs without exposing personal data, SQL content, or unsanitized exception messages.
- Test both error usefulness and non-leakage of sensitive data.

## 1. Why does record mapping need its own error model?

A JDBC read typically follows these steps:

~~~mermaid
flowchart LR
    A["DataSource / Connection"] --> B["PreparedStatement"]
    B --> C["ResultSet"]
    C --> D["Row mapper"]
    D -->|Success| E["Java record / DTO"]
    D -->|Failure| F["Safe MappingFailure"]
    F --> G["Internal log"]
    F --> H["Generic error code + trace ID for client"]
~~~

Not every exception occurring while reading data shares the same cause.

| Scenario | Error source | Useful diagnostic info |
| --- | --- | --- |
| `getLong` returns `0` for a `NULL` column | Missing required value | Field `ID`, error `REQUIRED_NULL` |
| `getBigDecimal` cannot read column value | JDBC read/type conversion failure | Field `AMOUNT`, error `JDBC_READ_FAILED`, validated SQLState |
| `status` contains a code outside the Java enum | Data incompatible with domain | Field `STATUS`, error `INVALID_ENUM` |
| SQL renames alias `amount` while mapper still reads old alias | Query–mapper contract drift | Field `AMOUNT`, error `JDBC_READ_FAILED` |
| `BigDecimal` has a disallowed scale | Data contract violation | Field `AMOUNT`, error `INVALID_SCALE` |
| `executeQuery` fails due to lost connection | DB access failure before mapper | DB read error code, fixed query ID, SQLState |
| `ResultSet.next()` fails due to connection/driver | JDBC result iteration error | DB read or result iteration error, distinct from single-field conversion |

Important nuance: a mapping error is **not necessarily the caller's fault**. A database enum value not yet added to code or a migration renaming a column can cause every request to fail together. For an API, this is typically an internal error—do not automatically return HTTP `400`, and do not include row data in the response.

## 2. Separating diagnostic metadata from source data

A useful error structure should contain only **pre-selected, allowlisted** fields.

| Field in internal error/log | Should it be logged? | Notes |
| --- | --- | --- |
| `event` / `errorCode` | Yes | Fixed code like `ROW_MAPPING_FAILED` |
| `queryId` | Yes | Fixed logical name declared in code, e.g., `invoice.findFromId.v1` |
| `rowIndex` | Yes | 1-based position in the result set being iterated; **not the record ID** |
| `field` | Yes, if allowlisted | Chosen from a declared field enum; avoid arbitrary unvalidated column labels |
| `reason` | Yes | Enum such as `REQUIRED_NULL` or `INVALID_ENUM` |
| `expectedType` | Yes, if safe | Declared description, e.g., `DECIMAL(19,2)` or `InvoiceStatus` |
| `sqlState` | Conditionally | Log only valid five-character JDBC SQLState codes; do not log driver messages |
| `vendorCode` | Conditionally | Driver integer error code; often useful for investigation |
| `traceId` | Yes | System-generated or validated UUID/correlation ID |
| SQL parameters, column values, `ResultSet` content | **No** | May contain emails, account numbers, tokens, health data, user content |
| `record.toString()` or `domainObject.toString()` | **No** | Auto-generated Java `record` `toString()` can print all fields |
| Unsanitized `SQLException.getMessage()`, `cause.toString()` | **No** | Drivers may embed SQL, input values, object names, or other data in messages |
| Full SQL, `PreparedStatement.toString()` | **No** | Some drivers expand SQL and include bound parameters |

For example, if the `status` column contains the unexpected string `alice@example.com`, the error should read:

~~~text
event=jdbc_row_mapping_failed
code=ROW_MAPPING_FAILED
trace_id=9e0c8b46-7195-4d4c-a938-e2658254fb76
query_id=invoice.findFromId.v1
row_index=3
field=STATUS
reason=INVALID_ENUM
expected=InvoiceStatus
sqlstate=NA
~~~

**Do not** log:

~~~text
Failed to map invoice_id=83745:
status='alice@example.com', email='alice@example.com',
amount=123.45, sql=SELECT ...
~~~

Even primary keys, customer IDs, or tenant IDs can be identifying information. Knowing the failure occurred at **the third row in the result**, on **field STATUS**, for a **known logical query** is enough to begin investigation. When you need to pinpoint the exact record, use authorized query tools on the source database; do not quietly turn application logs into a replica of database tables.

### Three distinct levels of detail

1. **Inside the mapper:** errors carry `reason`, `field`, `rowIndex`, and `queryId`; all are bounded metadata.
2. **In internal logs/telemetry:** enrich with `traceId`, normalized SQLState, or vendor code if available; enforce access control, retention limits, and masking per system policy.
3. **In API/UI responses:** return only a generic error code, a user-friendly message, and `traceId` for support lookup; never expose schemas, column names, SQL, source values, or stack traces to clients.

A safe message is a **contract**: it contains only permitted fields and values. Do not rely solely on regexes stripping emails or card numbers from free-form error strings; sensitive data can take many formats that filters miss.

## 3. Defining the mapping contract before writing code

Suppose the invoices table holds a sensitive email column, yet the reporting view only needs invoice ID, amount, and status:

~~~sql
CREATE TABLE invoices (
    invoice_id BIGINT PRIMARY KEY,
    customer_email VARCHAR(255) NOT NULL,
    amount DECIMAL(19, 2) NOT NULL CHECK (amount >= 0),
    status VARCHAR(16) NOT NULL
);
~~~

The query selects only the columns needed:

~~~sql
SELECT invoice_id, amount, status
FROM invoices
WHERE invoice_id >= ?
ORDER BY invoice_id
~~~

On the Java side, the output record and mapping conventions:

~~~java
public record InvoiceSummary(
        long id,
        java.math.BigDecimal amount,
        InvoiceStatus status) {}

public enum InvoiceStatus {
    DRAFT, ISSUED, PAID
}
~~~

The `record` snippet uses Java 16 or newer. On Java 8–15, substitute an immutable DTO class; the JDBC error-handling principles remain identical.

Explicit contract:

| Java field | SQL column | Expected type | Rule |
| --- | --- | --- | --- |
| `id` | `invoice_id` | `BIGINT` → `long` | Required |
| `amount` | `amount` | `DECIMAL(19,2)` → `BigDecimal` | Non-`NULL`, non-negative, scale 2, at most 19 digits |
| `status` | `status` | `VARCHAR` → `InvoiceStatus` | Non-`NULL`, strictly one of `DRAFT`, `ISSUED`, `PAID` |

Do not query `customer_email` because the mapper does not use it. This minimizes sensitive data in memory and prevents accidental logging of whole rows.

## 4. Complete Java pattern: mapper with safe exceptions

The example below uses standard JDBC, `DataSource`, `PreparedStatement`, and `ResultSet`. Logging is illustrated with `java.util.logging` so no external framework is required.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import java.util.logging.Logger;
import javax.sql.DataSource;

public final class InvoiceRepository {
    private static final Logger LOG =
            Logger.getLogger(InvoiceRepository.class.getName());

    // Predefined query ID containing no SQL parameters.
    private static final String QUERY_ID = "invoice.findFromId.v1";

    private final DataSource dataSource;

    public InvoiceRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public enum InvoiceStatus {
        DRAFT, ISSUED, PAID
    }

    public record InvoiceSummary(
            long id, BigDecimal amount, InvoiceStatus status) {}

    // Lists only fields permitted to appear in logs.
    public enum Field {
        ID("invoice_id", "BIGINT"),
        AMOUNT("amount", "DECIMAL(19,2)"),
        STATUS("status", "InvoiceStatus");

        final String columnLabel;
        final String expected;

        Field(String columnLabel, String expected) {
            this.columnLabel = columnLabel;
            this.expected = expected;
        }
    }

    public enum Reason {
        REQUIRED_NULL,
        JDBC_READ_FAILED,
        INVALID_SCALE,
        OUT_OF_RANGE,
        INVALID_ENUM
    }

    // Exception containing only controlled metadata.
    public static final class MappingFailure
            extends RuntimeException {

        private final int rowIndex;
        private final Field field;
        private final Reason reason;
        private final String sqlState;
        private final int vendorCode;

        private MappingFailure(
                int rowIndex,
                Field field,
                Reason reason,
                String sqlState,
                int vendorCode) {
            super("ROW_MAPPING_FAILED");
            this.rowIndex = rowIndex;
            this.field = field;
            this.reason = reason;
            this.sqlState = sqlState;
            this.vendorCode = vendorCode;
        }

        public String safeDiagnostic(UUID traceId) {
            return "event=jdbc_row_mapping_failed"
                    + " code=ROW_MAPPING_FAILED"
                    + " trace_id=" + traceId
                    + " query_id=" + QUERY_ID
                    + " row_index=" + rowIndex
                    + " field=" + field.name()
                    + " reason=" + reason.name()
                    + " expected=" + field.expected
                    + " sqlstate=" + sqlState
                    + " vendor_code=" + vendorCode;
        }
    }

    public List<InvoiceSummary> findFromId(
            long minId, UUID traceId) throws SQLException {
        Objects.requireNonNull(traceId, "traceId");

        String sql = "SELECT invoice_id, amount, status "
                + "FROM invoices WHERE invoice_id >= ? "
                + "ORDER BY invoice_id";

        List<InvoiceSummary> invoices = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, minId);

            try (ResultSet rs = ps.executeQuery()) {
                int rowIndex = 0;

                while (rs.next()) {
                    rowIndex++;

                    try {
                        invoices.add(mapOne(rs, rowIndex));
                    } catch (MappingFailure failure) {
                        LOG.warning(failure.safeDiagnostic(traceId));
                        throw failure;
                    }
                }
            }
        }

        return invoices;
    }

    private static InvoiceSummary mapOne(
            ResultSet rs, int rowIndex) {

        long id = readRequiredLong(rs, Field.ID, rowIndex);
        BigDecimal amount =
                readRequiredDecimal(rs, Field.AMOUNT, rowIndex);
        String statusText =
                readRequiredText(rs, Field.STATUS, rowIndex);

        // Normalize only if no significant digits need to be dropped.
        try {
            amount = amount.setScale(2, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ignored) {
            throw fail(rowIndex, Field.AMOUNT, Reason.INVALID_SCALE);
        }

        if (amount.precision() > 19 || amount.signum() < 0) {
            throw fail(rowIndex, Field.AMOUNT, Reason.OUT_OF_RANGE);
        }

        InvoiceStatus status;
        try {
            status = InvoiceStatus.valueOf(statusText);
        } catch (IllegalArgumentException ignored) {
            // Do not include statusText or the original exception in the error.
            throw fail(rowIndex, Field.STATUS, Reason.INVALID_ENUM);
        }

        return new InvoiceSummary(id, amount, status);
    }

    private static long readRequiredLong(
            ResultSet rs, Field field, int rowIndex) {
        try {
            long value = rs.getLong(field.columnLabel);
            // Check immediately after the corresponding getter.
            if (rs.wasNull()) {
                throw fail(rowIndex, field, Reason.REQUIRED_NULL);
            }
            return value;
        } catch (SQLException ex) {
            throw jdbcFail(rowIndex, field, ex);
        }
    }

    private static BigDecimal readRequiredDecimal(
            ResultSet rs, Field field, int rowIndex) {
        try {
            BigDecimal value = rs.getBigDecimal(field.columnLabel);
            if (value == null) {
                throw fail(rowIndex, field, Reason.REQUIRED_NULL);
            }
            return value;
        } catch (SQLException ex) {
            throw jdbcFail(rowIndex, field, ex);
        }
    }

    private static String readRequiredText(
            ResultSet rs, Field field, int rowIndex) {
        try {
            String value = rs.getString(field.columnLabel);
            if (value == null) {
                throw fail(rowIndex, field, Reason.REQUIRED_NULL);
            }
            return value;
        } catch (SQLException ex) {
            throw jdbcFail(rowIndex, field, ex);
        }
    }

    private static MappingFailure fail(
            int rowIndex, Field field, Reason reason) {
        return new MappingFailure(rowIndex, field, reason, "NA", 0);
    }

    private static MappingFailure jdbcFail(
            int rowIndex, Field field, SQLException ex) {
        // Keep only a valid SQLState and integer error code; do not keep
        // driver message, SQL, or cause in this exception.
        String state = ex.getSQLState();
        if (state == null || !state.matches("[0-9A-Z]{5}")) {
            state = "UNKNOWN";
        }

        return new MappingFailure(
                rowIndex,
                field,
                Reason.JDBC_READ_FAILED,
                state,
                ex.getErrorCode());
    }
}
~~~

### Explanation of key points

- **`Field` is a static enum.** The mapper selects the field from an allowed set rather than putting arbitrary column names or user-supplied values into the log's `field` property. `columnLabel` is used only for `ResultSet` read calls.
- **`Reason` is a static enum.** Never interpolate source data into error messages like `"invalid enum: " + statusText`.
- **`getLong` needs `wasNull()`.** JDBC returns `0` when reading `NULL` via `getLong`; only `wasNull()` distinguishes an actual 0 from `NULL`.
- **`getBigDecimal` / `getString` may return `null`.** Enforce required constraints in the mapper before constructing the record.
- **No silent data alteration.** For `amount`, `setScale(2, UNNECESSARY)` only permits dropping trailing zeros without discarding significant digits. Scale, precision, and range are verified against the contract.
- **`SQLException` at field-read time is converted into a safe code.** Only a valid five-character SQLState and integer error code are retained. Never pass `ex.getMessage()` into `MappingFailure`.
- **The original exception is not attached as `cause` on this error.** In many systems, loggers automatically print `cause` and stack traces; driver messages can contain sensitive content. This is the example's default log-protection choice.
- **`traceId` is accepted as a `UUID`.** The caller must generate or validate the ID; never accept arbitrary user strings and insert them into logs. Use the same ID across the operation to correlate events.
- **The query uses `WHERE invoice_id >= ?` and `setLong(1, minId)`.** Parameters are bound via `PreparedStatement`; the `minId` value does not appear in logs.

The code is written for Java 16 or newer (since it uses `record`). Older Java versions can use a standard DTO. This illustrates an error policy at the mapping layer; `findFromId` still declares `throws SQLException` for connection, statement preparation/query execution, or `ResultSet` iteration failures outside the mapper's getters. **SQL errors at the repository layer also need their own safe handler** if logged or surfaced through an API.

### Usage at the application layer

~~~java
import java.util.List;
import java.util.UUID;

UUID traceId = UUID.randomUUID();

try {
    List<InvoiceRepository.InvoiceSummary> invoices =
            repository.findFromId(100L, traceId);

    // Process valid data.
} catch (InvoiceRepository.MappingFailure failure) {
    // The repository already logged a safe internal event.
    // The API layer returns a generic code and traceId; never field/row/query.
    // An HTTP 500 response example is shown below.
}
~~~

An API response might look like:

~~~json
{
  "code": "INTERNAL_DATA_MAPPING_ERROR",
  "message": "Unable to process data at this time.",
  "traceId": "9e0c8b46-7195-4d4c-a938-e2658254fb76"
}
~~~

`traceId` here is merely illustrative. A real system must return the actual ID of the in-flight operation. Never expose `statusText`, `minId`, `customer_email`, `amount` values, SQL statements, or driver messages to clients.

## 5. Where to place error-handling boundaries?

The mapper layer should handle errors arising when **translating a data row into the Java model**. The repository layer handles connections and queries. The API/service layer decides how to report outcomes and error codes to users.

~~~mermaid
flowchart TB
    R["Repository: execute SQL"] --> Q{"Execution/iteration succeeded?"}
    Q -->|No| S["DB access error: separate safe handler"]
    Q -->|Yes| M["Mapper: read fields and check contract"]
    M --> P{"Data valid?"}
    P -->|Yes| O["Return DTO / record"]
    P -->|No| F["MappingFailure with allowed metadata"]
    F --> L["One internal log event"]
    F --> A["API: generic error code + traceId"]
~~~

If `executeQuery` fails, a `SQLException` at that point **has no** mapping column or row context; arbitrarily assigning `rowIndex=1` or `field=AMOUNT` will mislead investigators. Record `DB_QUERY_FAILED` or another query-level error code at the appropriate layer, attaching a safe `queryId`/`traceId` and normalized SQLState if helpful.

Conversely, when the mapper encounters an invalid enum value, do not copy the original exception from `Enum.valueOf`. The default `IllegalArgumentException` message for a bad enum can **embed the raw input string**; keeping `cause` and letting loggers dump the full exception still risks leaking data.

### Row-level processing policies

- **Transactions, invoices, balances, and critical business flows:** usually abort mapping on the first bad row to avoid returning an incomplete result set as though it succeeded.
- **Batch imports, reports that permit skipping:** skip rows only when the product contract explicitly specifies it, with error counts, partial-result signaling, and a workflow for handling bad records. Never log the values of skipped rows.
- **Transactional writes:** deciding whether to `rollback` or commit valid rows must follow business consistency rules; never let a mapper arbitrarily call `commit()` or `rollback()`.

Do not automatically retry deterministic data-mapping failures like `INVALID_ENUM`. If database data has not changed, retrying repeatedly only wastes load and produces duplicate logs. Retries belong exclusively to separately classified transient errors, such as lost connections.

## 6. Designing observability and diagnostics for production

### Reliable tracking information

A mapping event should carry at minimum:

~~~text
event        = jdbc_row_mapping_failed
error_code   = ROW_MAPPING_FAILED
query_id     = invoice.findFromId.v1
row_index    = 3
field        = STATUS
reason       = INVALID_ENUM
trace_id     = <server-generated UUID>
~~~

If the system uses structured logging, each property can be a separate field rather than concatenated into a string. Values of `query_id`, `field`, and `reason` should come from a finite defined set. In multi-version deployments, adding a **fixed** `mapper_version` or release name can help spot version differences; there is no need to log full SQL or payloads.

Diagnostic data can be partitioned across channels:

| Channel | Data to keep | Data to exclude |
| --- | --- | --- |
| Application logs | Error code, query ID, field enum, reason, row index, trace ID, normalized SQLState | Column values, parameters, record `toString()`, SQL, raw exception messages |
| Metrics | Error counts by query ID/field/reason | Trace ID, invoice ID, email, per-record values as labels |
| Distributed tracing | Trace ID, logical JDBC operation type, safe error code | Parameterized SQL, records/results, personal payloads |
| API/UI | Generic error code, suitable message, trace ID | Table/column names, SQLState, mapper details, and stack traces |
| Authorized diagnostic tools | Query source data for legitimate purposes with audit trail | Never push raw investigation results back into general logs |

**Do not use `traceId` as a metric label.** Every request can generate a different trace ID, causing unbounded metric label cardinality. When many rows fail together, consider throttling or aggregating logs by query ID + reason to avoid log storms while preserving error counts and alert signals.

### Access control and retention

Excluding PII from logs substantially lowers risk, yet diagnostic logs still require access control, retention limits, and controls over forwarding to external systems. Query names or error codes can also reveal internal system structure if exposed publicly. When deeper investigation is needed, use authorized, audited DB access instead of adding source-data logging to every request.

### Easy-to-miss traps

- `logger.warning("row=" + row)`: for a Java `record`, `toString()` typically prints every component value, including sensitive fields.
- `logger.log(Level.SEVERE, "Failed", ex)`: stack traces can include `SQLException.getMessage()`, `getNextException()`, or nested exceptions containing SQL/values.
- `throw new MappingException("Invalid status: " + text, ex)`: both the message and the cause can contain offending values.
- `logger.debug("SQL=" + preparedStatement)`: drivers may include bound parameters in `toString()`.
- `log("field=" + rs.getMetaData().getColumnLabel(i))`: uncontrolled dynamic labels can leak field names or unexpected content; prefer a field enum.
- `hash(email)` for "anonymized" logging: hashing values from a predictable domain directly can be reversed by brute force; use approved pseudonymous identifiers only when truly needed, and never assume simple hashing removes sensitivity.

## 7. Testing against data leakage

Write tests to verify that **safe metadata is retained** and **sensitive data never appears**. Use deliberate sentinel data—such as a distinctive sample email—and inspect error messages, causes, captured logs, and API responses.

| Scenario | Expected error | Security check |
| --- | --- | --- |
| `invoice_id` is `NULL` in source/mock | `REQUIRED_NULL`, field `ID` | Do not log values of other columns |
| `amount` is `NULL` | `REQUIRED_NULL`, field `AMOUNT` | Do not log entire row or object |
| `status` = `private.person@example.test` | `INVALID_ENUM`, field `STATUS` | Sentinel email string does **not** appear in logs, exceptions, or API |
| `status` = `PAID` | Maps successfully | Logs do not print DTO on success |
| `amount` column missing or getter throws `SQLException` | `JDBC_READ_FAILED`, field `AMOUNT` | Do not log unsanitized driver message/cause |
| `amount` has three significant decimal digits | `INVALID_SCALE` | Do not log specific monetary figure |
| `amount` negative or out of bounds | `OUT_OF_RANGE` | Do not log specific monetary figure |
| `getLong` returns `0` and `wasNull()` is `true` | `REQUIRED_NULL` | Do not confuse `NULL` with ID 0 |
| Repeated mapping error in large batch | Fail/skip per chosen policy | Do not flood thousands of data rows or explode metric cardinality |

Example assertion checking a log captured in a test:

~~~java
String sensitive = "private.person@example.test";

// safeLog is the event content recorded by the test logger.
if (safeLog.contains(sensitive)) {
    throw new AssertionError("Log leaked source data");
}
if (!safeLog.contains("reason=INVALID_ENUM")
        || !safeLog.contains("field=STATUS")) {
    throw new AssertionError("Log missing diagnostic context");
}
~~~

This only illustrates the assertion. Real tests should capture logs through a test handler/appender, including checking exceptions serialized or logged by global handlers. Also verify HTTP error responses contain no SQL, internal table/column names, or bad values. **Never run tests with real personal data** when unnecessary.

### Code review checklist

1. Does the mapper clearly document required columns, `NULL` handling, and value bounds?
2. Is `rs.wasNull()` called immediately after primitive getters where needed?
3. Are all `field`/`reason`/`queryId` values written to logs pre-declared and bounded?
4. Does any code log `ResultSet`, SQL parameters, domain objects, `record.toString()`, or unsanitized driver exceptions?
5. Could bad values accidentally be concatenated into `IllegalArgumentException`, `NumberFormatException`, `DateTimeParseException`, or other conversion messages?
6. Is `traceId` generated or validated by the system and propagated across layers?
7. Are mapper errors distinguished from connection, SQL, transaction, and caller-driven business errors?
8. Does the API return just enough info to support lookup without exposing internals?
9. Are there tests with sensitive sentinel data in failing inputs?
10. Are fail-fast/skip-row policies and metrics/logs safe when error volume spikes?

## 8. Practice exercises

**Exercise 1 — Error classification.** A `products` table has `price DECIMAL(19,2) NOT NULL` and `availability VARCHAR(12) NOT NULL`. When mapping a row to a DTO, `availability` has `"IN_STOCK_NEW"`, while the application only defines enum values `IN_STOCK` and `OUT_OF_STOCK`. Propose `reason`, `field`, and safe log content. Explain why the raw string should not be placed in the message.

**Exercise 2 — `NULL` check.** A mapper calls `rs.getInt("quantity")` and immediately constructs a DTO. Add a check distinguishing valid quantity `0` from invalid `NULL`, and produce an error containing code/field/row position.

**Exercise 3 — Error boundaries.** Distinguish a `SQLException` thrown inside `executeQuery` from a `SQLException` thrown inside `rs.getBigDecimal("amount")`. Which one can attach `field=AMOUNT`? Which one does not know a column position?

**Exercise 4 — Security review.** Review this snippet:

~~~java
try {
    return InvoiceStatus.valueOf(rs.getString("status"));
} catch (Exception e) {
    logger.warning("Bad row: " + rs + ", error=" + e);
    throw e;
}
~~~

Identify at least three risks and replace it with a message using controlled `queryId`, `rowIndex`, `field`, `reason`, and `traceId`. Note that this snippet also catches `Exception` too broadly and fails to distinguish JDBC errors from enum errors.

**Answer hints:** (1) `INVALID_ENUM`/`AVAILABILITY`, log contains only safe metadata; (2) call `wasNull()` right after `getInt`; (3) an `executeQuery` error belongs to query execution, whereas a `getBigDecimal` error knows the field being read; (4) avoid `ResultSet.toString()`, exceptions whose messages embed values, overly broad catches, and propagating unsanitized exceptions upward.

A well-designed JDBC mapping error lets operators identify **which query, which row in the result, which field, and which rule failed**, while keeping **source values, SQL, and unsanitized driver messages** out of logs, telemetry, and public responses.
