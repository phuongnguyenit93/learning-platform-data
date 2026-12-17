# Normalizing Data Types Before Querying

This lesson belongs to module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, in the **Database Outputs** chapter. It explains how to convert untrusted data from HTTP, JSON, messages, or storage into canonical data types before querying the database. The goal is to maintain consistency in type, format, and semantics across application boundaries, drivers, ORMs, and database columns—avoiding coercion bugs, incorrect comparisons, queries that bypass indexes, authorization flaws, or unexpected reads and writes.

Parameterized queries are necessary to separate values from the SQL statement, but they do not automatically guarantee that values have the correct type and meaning. Applications still need strict parsing, schema-based canonicalization, range validation, and parameter binding using appropriate types. The same string can be interpreted as a number, date, boolean, or identifier differently across runtimes and databases. Without normalizing types before querying, business logic and filter conditions can yield inconsistent results.

## 1. Why Must Data Types Be Normalized Before Querying?

Data passes through multiple layers:

1. The client sends bytes and headers over HTTP.
2. The framework parses query strings, forms, JSON, or multipart payloads into runtime types.
3. The validation layer checks the schema and business rules.
4. The repository/ORM converts values into bind parameters.
5. The database driver encodes parameters according to the wire protocol.
6. The database converts or compares parameters against column types.
7. The application reads results and maps them back into runtime types.

Each layer may have its own conversion rules. If one layer treats a value as a string, another coerces it into a number, and the database casts it to the column type, the same input can be interpreted in multiple ways.

For example, an API receives `accountId` in JSON:

~~~json
{
  "accountId": "0042"
}
~~~

If the database stores `account_id` as an integer, the application must explicitly decide whether `0042` is equivalent to `42`. If this is an identifier where leading zeros are significant, an integer column does not match the data model. If it is a quantity or numeric key, it can be parsed into an integer according to explicit rules. Never let the driver or database decide business semantics implicitly.

Data types are not just an implementation detail. They affect:

- Comparison and filtering outcomes.
- Authorization when querying by user, tenant, or resource ID.
- Uniqueness and data integrity.
- Numeric bounds, overflow, and precision.
- Dates, times, timezones, and time ranges.
- Performance and index usability.
- How results are serialized to JSON, HTML, logs, or API responses.

## 2. Distinguishing Parse, Normalize, Validate, and Bind

These four steps serve distinct purposes and should be performed explicitly.

| Step | Purpose | Example |
|---|---|---|
| Parse | Converts the raw input representation into a structured data type. | Query string to integer, ISO string to date/time, JSON text to object. |
| Normalize/canonicalize | Reduces equivalent representations to one canonical form per schema. | Lowercasing UUIDs, standardizing timezone to UTC, normalizing enums. |
| Validate | Checks type, range, length, and business rules. | Positive ID, page size at most 100, status within allowed enum. |
| Bind | Passes the value into the query using a properly typed parameter. | Binding integer to integer column, timestamp to `timestamptz`, decimal to `numeric`. |

Do not use validation as a substitute for parsing. Checking that a string contains digits does not mean the value is already a valid integer. Likewise, do not use binding as a substitute for validation. Parameter binding prevents data from becoming SQL syntax, yet a mistyped value can still raise errors, trigger unwanted casts, or corrupt business conditions.

The pipeline should produce an internal canonical representation. After parsing and validation, the repository receives a strongly typed object rather than raw requests or arbitrary strings.

## 3. Avoiding Implicit Coercion and Loose Comparisons

Programming languages and databases do not share identical type-coercion rules. Some runtimes convert empty strings to `0` under certain conversions; some parsers accept a leading prefix of a string and ignore the remainder; some loose comparisons treat numeric strings and numbers as equal.

JavaScript example:

~~~js
Number("")       // 0
Number("  ")     // 0
parseInt("42xyz", 10) // 42
Number("42xyz")  // NaN
~~~

These results differ. If an API uses `parseInt` to validate an ID, the string `42xyz` may be accepted as `42`. If it uses `Number` without checking for empty strings, an empty input can turn into `0`.

Validate the full format before or during parsing:

~~~js
function parsePositiveInteger(raw, maxValue) {
  if (typeof raw !== "string") return null;
  if (!/^(0|[1-9][0-9]*)$/.test(raw)) return null;

  const value = Number(raw);

  if (!Number.isSafeInteger(value)) return null;
  if (value < 1 || value > maxValue) return null;

  return value;
}
~~~

The example above requires an unsigned integer string without whitespace or extraneous leading zeros, then checks range and JavaScript `Number` safe-integer limits. If business logic requires accepting `0042`, define an explicit normalization rule rather than accepting it by accident.

Do not use loose comparisons such as `==` when checking IDs, roles, statuses, or security-sensitive values. Use explicit types and strict comparisons after parsing. In runtimes with complex coercion rules, avoid relying on implicit conversions at boundaries.

## 4. Parsing According to Per-Field Schemas

No single parsing rule fits every field. Define a type contract for each field.

| Field | Canonical application type | Parse/validation rules |
|---|---|---|
| Numeric ID | Integer or bigint | Accept only full integer representations; check sign, bounds, and overflow. |
| UUID | UUID type or canonical string | Parse per UUID format; normalize representation; reject invalid values. |
| Boolean | Boolean | Accept only defined representations; do not treat every non-empty string as `true`. |
| Enum/status | Internal enum | Match against an allowlist of values; reject unknown values. |
| Date | Calendar date without time | Use an unambiguous date format such as `YYYY-MM-DD`; verify calendar validity. |
| Timestamp | Instant with timezone | Require an offset or UTC convention; parse into a canonical instant. |
| Decimal/money | Exact decimal | Avoid binary floating point for currency; verify scale and range. |
| Text/code | String | Define Unicode normalization, length, encoding, and collation where relevant. |
| Array/list | Typed element array | Verify count, each element's type, and deduplicate if needed. |
| JSON object | Schema-constrained object | Verify structure, allowed fields, nesting depth, and size. |

Schemas must be applied consistently at the API boundary, service layer, and repository. Avoid situations where a controller treats `id` as a string, the service treats it as a number, and the repository casts arbitrarily.

A clearly typed DTO or command object clarifies the contract:

~~~ts
type SearchOrders = {
  accountId: string;       // Parsed and canonicalized UUID
  page: number;            // Integer within allowed range
  pageSize: number;        // 1..100
  status: "open" | "paid" | "cancelled";
  from: Date | null;       // Normalized instant
};
~~~

This object is constructed only after validation succeeds. Never pass `req.query` or `req.body` directly down to the repository.

## 5. Integers, Bigints, and Overflow

Integers have bounds determined by their data type. For example, JavaScript `Number` represents every integer accurately only within a finite safe range, whereas databases can support larger `BIGINT` values. If an ID or counter exceeds the runtime's safe range, parsing into `Number` can round the value and query the wrong record.

Determine:

- The column type in the database.
- The parameter types supported by the driver.
- Minimum and maximum allowed values.
- The runtime representation.
- How values are serialized to JSON if they exceed safe integer limits.

If the database uses `BIGINT`, hold the value as a canonical decimal string or use the runtime/driver's `bigint` type. Never convert to `Number` if precision loss is possible. When serializing JavaScript `BigInt` to JSON, convert intentionally according to the API contract because `JSON.stringify` does not serialize `BigInt` by default.

Example validating a bigint from a string:

~~~js
function parseUnsignedBigInt(raw) {
  if (typeof raw !== "string") return null;
  if (!/^(0|[1-9][0-9]*)$/.test(raw)) return null;

  try {
    return BigInt(raw);
  } catch {
    return null;
  }
}
~~~

Business bounds and column limits must still be checked before binding. A successful `BigInt` parse does not mean the value lies within the database range or that the user is authorized to access that record.

## 6. Decimals, Currency, and Precision

Binary floating point cannot represent many decimal fractions exactly. For example, arithmetic with `0.1` and `0.2` can yield approximate results rather than exact values. Using floating-point numbers for money or fixed-scale values can cause boundary errors in comparisons and query predicates.

Principles:

- Use `DECIMAL`/`NUMERIC` in the database for exact decimal values.
- Use a decimal library or canonical string representation in the application layer.
- Specify the number of fractional digits (scale).
- Validate range and rounding mode according to business rules.
- Never parse monetary amounts with `parseFloat` before binding when precision matters.
- Never inject locale-specific thousands separators or alter decimal separators before parsing.

For instance, a locale-formatted display string like `1.234,56` may mean one thousand two hundred thirty-four point five six in one locale, yet mean something different in another. APIs should use a uniform machine format such as the decimal string `1234.56`, then validate scale and range.

For monetary values with currencies, store both amount and currency code. Never compare two amounts with different currencies as if they shared the same unit. When querying, bind the amount as `NUMERIC`/`DECIMAL` and the currency into a validated currency-code column.

## 7. Booleans, Enums, and Statuses

Booleans appear in multiple representations across protocols: `true`/`false`, `1`/`0`, `"true"`/`"false"`, or checkboxes that omit the field when unchecked. Never infer a boolean from string truthiness: the string `"false"` is truthy in JavaScript.

Define accepted representations explicitly:

~~~js
function parseBoolean(raw) {
  if (raw === true || raw === "true") return true;
  if (raw === false || raw === "false") return false;
  return null;
}
~~~

If an API accepts only JSON booleans, reject `"true"` and `"false"` strings rather than coercing them. Accepting multiple representations is appropriate only when backed by an explicit contract and backward-compatibility requirement.

For enums such as order status, role, or transaction type, use an allowlist and map to an internal enum. Never pass raw strings into SQL when values belong to a fixed set. When enums change in the database, keep migrations and validation schemas synchronized; when receiving an unsupported new value, return a clear error rather than falling back to a dangerous default state.

## 8. Dates, Timestamps, and Timezones

Dates and instants in time are two distinct concepts:

- **Date:** a calendar date such as a birthday or invoice date; has no timezone.
- **Instant/timestamp:** a specific point on the timeline; requires an offset or timezone when converting.
- **Local datetime:** a local clock time not yet attached to a timezone; insufficient to identify an instant without timezone context.

Do not parse dates using server or browser locale settings. A string like `03/04/2026` can mean April 3 or March 4 depending on locale. APIs should use standard formats such as `YYYY-MM-DD` for dates and ISO 8601 with an offset for instants.

Example:

~~~text
date:      2026-12-12
timestamp: 2026-12-12T09:30:00+07:00
UTC:       2026-12-12T02:30:00Z
~~~

Normalize instants to UTC or the runtime's instant type before binding. Databases distinguish `timestamp with time zone` from `timestamp without time zone` with different semantics; choose the column type matching business needs. Do not attach the server's local timezone to an offset-less value unless defined by the contract.

When querying date/time ranges, prefer half-open intervals `[start, end)` to avoid precision-boundary bugs and having to construct the "last second of the day." Convert business dates into instants under the designated timezone, then bind `start` and `end` explicitly.

## 9. NULL, Missing, Empty, and Default

These states are not equivalent:

- Field absent from the request (missing).
- Field present with JSON `null`.
- Empty string `""`.
- Whitespace-only string.
- Number `0` or boolean `false`.
- Application-assigned default value.

Conflating them can alter query semantics. For instance, an update API may need to distinguish "field omitted" (leave unchanged), `null` (clear value), and empty string (set to empty if allowed). In SQL, `NULL` does not compare equal via `= NULL`; use `IS NULL` or conditions designed for the intended semantics.

Define a contract per endpoint:

| Input state | Possible intended meaning | Behavior |
|---|---|---|
| Missing | No change requested for field | Skip updating the field. |
| `null` | Clear/no value | Accept only if field is nullable and business rules allow. |
| Empty string | Empty text value | Accept or reject per schema. |
| Whitespace | String containing only spaces | Trim or reject per policy; never infer `null` silently. |
| Zero/false | Valid value that happens to be `0`/`false` | Preserve as-is; never use truthy fallbacks. |

Do not write code like `value || default` when `0`, `false`, or `""` is a valid value. Use explicit presence and null checks. In SQL, use `IS NULL`, `COALESCE`, or optional filter conditions matching defined semantics; do not use `COALESCE` mechanically if it erases the distinction between missing and `null`.

## 10. UUIDs, Identifiers, and Strings with Leading Zeros

Not every digit-only string is a number. Account codes, postal codes, phone numbers, employee IDs, or product codes may carry leading zeros and have no arithmetic meaning. Converting them into integers loses representation and can cause collisions.

Distinguish:

- **Quantity/counter:** numeric data supporting arithmetic operations.
- **Database numeric key:** numeric key per schema.
- **Business identifier:** identifier that should stay a string or UUID even if composed solely of digits.
- **Opaque token:** string with no arithmetic operations; never parse into a number.

UUIDs should be parsed according to UUID grammar, canonicalized to a standard form, and bound to a UUID column type if supported by the database. Do not strip hyphens or patch malformed strings to "try to make them valid." If an ID fails to parse, reject the request instead of querying with an approximate value.

## 11. Unicode, Collations, and String Comparisons

Strings can have multiple visually identical Unicode representations. For example, a character may be represented as a precomposed code point or a base character followed by a combining mark. Database collations may also compare case-insensitively, accent-insensitively, or ignore certain character differences.

For usernames, identifiers, or lookup keys:

- Specify a normalization form (commonly NFC when appropriate for the product).
- Specify case sensitivity and collation.
- Do not lowercase every string blindly if business rules are case-sensitive.
- Never use visual appearance as proof that two identifiers are identical.
- Apply the same rules at write time, query time, and uniqueness checks.
- Preserve the original value if needed for display/audit, while querying by the defined canonical key.

Do not apply Unicode normalization arbitrarily to passwords or opaque secrets; rules must depend on field type and protocol. If database collation mismatches application rules, duplicates, inconsistent lookups, or uniqueness bypasses can occur. Design matching collations/indexes and test with Unicode cases.

## 12. Binding Parameters with the Proper Database Type

Parameterized queries separate SQL structure from data values, preventing values from being interpreted as SQL syntax. Even so, the application must still pass the proper parameter type. Drivers may infer types from runtime objects, query context, or protocol metadata. When ambiguous, use typed parameter APIs or explicit parameter casts supported by the database.

PostgreSQL example with UUID, timestamp, and decimal:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE account_id = $1::uuid
  AND created_at >= $2::timestamptz
  AND total >= $3::numeric
ORDER BY created_at DESC;
~~~

The values `$1`, `$2`, and `$3` are still bound separately. Casting here specifies the expected parameter type; it is not string concatenation into SQL. Validate prior to binding so format errors are handled at the API boundary rather than relying on database cast errors.

Java JDBC example:

~~~java
String sql = """
    SELECT order_id, total
    FROM orders
    WHERE account_id = ?
      AND created_at >= ?
      AND total >= ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setObject(1, accountUuid);
    statement.setObject(2, fromInstant);
    statement.setBigDecimal(3, minimumAmount);

    try (ResultSet result = statement.executeQuery()) {
        // Map results according to known schema.
    }
}
~~~

Choose setters matching types supported by the driver and database. For `UUID`, `Instant`, `BigDecimal`, or enums, verify the exact mapping of the driver in use. Do not turn every value into a `String` and hope the database casts it properly. If the driver lacks support for a specific type, use its documented representation and cast the parameter explicitly.

## 13. Application-Layer Example: Validate Before the Repository

A service should transform raw request input into a normalized query object before calling the repository:

~~~ts
type OrderQuery = {
  accountId: string;
  page: number;
  pageSize: number;
  from: Date | null;
};

function buildOrderQuery(input: unknown): OrderQuery {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("INVALID_QUERY");
  }

  const value = input as Record<string, unknown>;

  if (typeof value.accountId !== "string") {
    throw new Error("INVALID_ACCOUNT_ID");
  }

  const accountId = parseUuid(value.accountId);
  if (!accountId) throw new Error("INVALID_ACCOUNT_ID");

  const page = parsePositiveInteger(String(value.page ?? "1"), 100000);
  const pageSize = parsePositiveInteger(String(value.pageSize ?? "25"), 100);

  if (page === null || pageSize === null) {
    throw new Error("INVALID_PAGINATION");
  }

  const from = value.from === undefined || value.from === null
    ? null
    : parseIsoInstant(value.from);

  if (value.from !== undefined && value.from !== null && from === null) {
    throw new Error("INVALID_FROM_DATE");
  }

  return { accountId, page, pageSize, from };
}
~~~

`parseUuid` and `parseIsoInstant` here represent library-backed parsers tested for format, timezone, and canonical form. Do not write naive regex parsers for UUIDs or dates if they ignore format rules.

The repository receives a strongly typed object:

~~~ts
async function findOrders(query: OrderQuery) {
  const sql = [
    "SELECT order_id, created_at, total",
    "FROM orders",
    "WHERE account_id = $1::uuid",
    "AND ($2::timestamptz IS NULL OR created_at >= $2::timestamptz)",
    "ORDER BY created_at DESC",
    "LIMIT $3 OFFSET $4"
  ].join("\n");

  return db.query(sql, [
    query.accountId,
    query.from?.toISOString() ?? null,
    query.pageSize,
    (query.page - 1) * query.pageSize
  ]);
}
~~~

This example illustrates parameter typing; in practice, verify that the driver binds `Date`/instant values as expected. For optional filter queries, consider two fixed query templates (with and without the condition) to avoid `OR parameter IS NULL` expressions negatively affecting query plans. Never interpolate raw input into SQL.

Verify that offset calculations cannot overflow and stay within bounds. `page` and `pageSize` must be bounded before multiplying. Account/tenant authorization must be verified server-side, never inferred from successful UUID parsing.

## 14. Do Not Use CAST to Mask Mistyped Data

Casting in SQL can be useful to declare a parameter's expected type, yet it should not be used to mask malformed input or convert columns in predicates.

Example:

~~~sql
-- Usually better: parameter has explicit type, column keeps its native type
SELECT *
FROM customers
WHERE customer_id = $1::bigint;

-- Can prevent index usage depending on database/indexes
SELECT *
FROM customers
WHERE customer_id::text = $1;
~~~

Casting a column inside a predicate can prevent the database from using standard indexes or force per-row evaluations. Actual behavior depends on the optimizer and expression indexes; inspect execution plans rather than guessing. Prefer parsing input into the column's type and binding a properly typed parameter.

Do not cast arbitrary strings into numeric or date types and treat every failure as "not found." Parse errors can indicate malformed requests or input probing. Handle format errors at the boundary and record safe error codes.

## 15. Dynamic Queries: Values and Identifiers Are Different Categories

Parameter placeholders generally bind only values—they do not replace table names, column names, keywords, or sort directions. Never concatenate raw input into identifiers just because value parameters are already in use.

For example, sort fields must come from an allowlist:

~~~ts
const sortColumns = {
  newest: "created_at",
  amount: "total",
  status: "status"
} as const;

const sortColumn = sortColumns[requestedSort as keyof typeof sortColumns]
  ?? sortColumns.newest;

const direction = requestedDirection === "asc" ? "ASC" : "DESC";

const sql = [
  "SELECT order_id, created_at, total, status",
  "FROM orders",
  "ORDER BY " + sortColumn + " " + direction,
  "LIMIT $1"
].join("\n");
~~~

In this example, the identifier and keyword come from allowlist constants, while `limit` is a bound parameter. Never take column names or sort directions directly from the request. For dynamic schemas, tables, or columns, map business keys to governed identifiers; never rely on identifier quoting to make arbitrary input safe.

## 16. Arrays, IN Clauses, and JSON Fields

An input array must be validated for both element type and element count. Never join elements into an SQL `IN (...)` string.

Some drivers support binding an array as a single parameter; others require generating placeholders matching the element count. When generating dynamic placeholders, derive syntax strictly from the bounded element count while binding every value individually. Reject oversized arrays and define explicit behavior for empty arrays.

For JSON/JSONB columns, parse JSON into a schema-validated object before storing or querying. When querying JSON fields, identify the expected value type and use the appropriate operator or cast. Do not compare numbers inside JSON as text if business logic requires numeric semantics. Cap JSON depth, field count, and payload size to prevent excessive parser or query resource consumption.

Never merge untrusted JSON objects directly into query options or ORM filter objects. Some ORMs interpret special keys as operators. Map permitted fields into a fresh query object, reject unknown operators, and allow only predefined filters and sorts.

## 17. ORMs Do Not Eliminate the Need for Type Normalization

ORMs provide model types, parameter binding, and query builders, yet they do not automatically ensure request data was parsed properly. A DTO receiving a string may assign it directly to a numeric field; the ORM may cast or the driver may serialize according to its own rules.

Required practices:

- Use separate DTOs/input schemas for APIs and persistence models.
- Parse before assigning values to entities.
- Never bind the entire request body directly to a model (mass assignment).
- Verify the type mappings of your ORM and database driver.
- Use parameterized query builders for values.
- Allowlist filterable and sortable fields.
- Never accept raw ORM operators or `where` objects from clients.
- Inspect generated SQL and parameter types on errors or critical queries.

TypeScript types exist only at compile time; JSON arriving over the network is untyped runtime input. Type assertions such as `input as number` neither convert nor validate values. Runtime validation is required before the repository receives data.

## 18. Database Outputs Must Also Be Read with Explicit Types

Type consistency does not end when sending the query. Drivers can return data in types different from what the application expects. For instance, some drivers return `BIGINT` or `NUMERIC` as strings to avoid precision loss; timestamps may become `Date` objects or strings depending on configuration; JSON columns may be parsed automatically.

Define the result mapping explicitly:

| Database type | Mapping decision required |
|---|---|
| `BIGINT` | `BigInt` or decimal string; avoid `Number` if safe-integer limits can be exceeded. |
| `NUMERIC`/`DECIMAL` | Decimal object or exact string; avoid binary floats for currency. |
| `DATE` | Date-only type/string; avoid attaching timezones implicitly. |
| `TIMESTAMP`/`TIMESTAMPTZ` | Instant/`Date` with explicit timezone conventions. |
| `UUID` | Canonical UUID string or UUID type. |
| `JSON`/`JSONB` | Parse per schema, bound depth/size, and re-validate. |
| `NULL` | Preserve `null` explicitly; do not convert to `""` or `0` without an explicit policy. |

Do not assume data read from the database is safe to render. Records may have been inserted by legacy imports, batch jobs, admin tools, or external systems. When emitting to HTML, JSON, CSV, logs, or URLs, apply context-appropriate encoding/serialization and control sensitive data exposure.

## 19. Data Type Error Handling and Observability

Parse/validation errors should be caught before executing queries. Return stable client error codes such as `INVALID_ACCOUNT_ID`, `INVALID_DATE_RANGE`, or `INVALID_AMOUNT`; never return raw database errors, SQL text, schema names, or stack traces.

Logs may record:

- The endpoint and field that failed.
- Validation error code and expected type.
- Request/correlation ID.
- Database driver/runtime version when needed for investigation.
- Aggregate query duration and returned row counts.

Never log raw secrets, tokens, full query values, or unnecessary personal data. If type debugging is needed, log the reduced-sensitivity type and length rather than the full payload.

Monitor cast errors, conversion failures, overflows, query plan regressions, and unusual spikes in zero-row query results. Increases may indicate contract drift, driver upgrades, legacy data anomalies, or abnormal input.

## 20. Testing Data Type Consistency

Tests must cover the parsing layer, repository binding, and a real database or test instance matching the schema types.

### Parse and Validation Tests

- Valid types, valid ranges, and boundary values.
- Empty strings, whitespace, plus/minus signs, leading zeros, and trailing suffixes.
- Integers exceeding runtime or DB column limits.
- Valid/invalid UUID formats, casing, and separators.
- JSON booleans and `"true"`/`"false"` strings.
- Invalid dates, leap days, missing timezones, and differing offsets.
- Excessive decimal scale, out-of-range values, and locale-formatted strings.
- Missing, `null`, empty, `0`, and `false`.
- Unicode NFC/NFD, casing, and collations.

### Query/Driver/Database Tests

- Confirm parameters are bound rather than interpolated into SQL.
- Confirm parameter types match expected column types.
- `BIGINT`/`NUMERIC` values round-trip without precision loss.
- Timestamps are stored and queried as accurate instants across timezones.
- `NULL` filters and optional filters obey intended semantics.
- Empty arrays, large arrays, and mistyped elements follow policy.
- Dynamic sorts/filters accept only allowlisted identifiers.
- Execution plans still use indexes on critical queries.
- Database outputs map back into application types per contract.

### Property and Regression Tests

For critical parsers, use bounded property-based tests or fuzzing to generate unusual strings, Unicode sequences, large numbers, and boundary dates. Canonicalization tests must confirm that each valid value maps to a single canonical representation and invalid input is never silently coerced into another valid value.

After upgrading an ORM, driver, runtime, or database, re-run type-mapping and query-plan tests. Do not rely solely on unit tests of parsers; run integration tests across the entire boundary.

## 21. Implementation Checklist

- [ ] Define explicit schema/type contracts for each query field.
- [ ] Never pass raw requests directly down to repositories.
- [ ] Parse and canonicalize before business validation.
- [ ] Avoid implicit coercion, loose comparisons, or partial string parsing.
- [ ] Distinguish string identifiers from numeric quantities.
- [ ] Check integers/bigints for overflow and safe range.
- [ ] Use `NUMERIC`/`DECIMAL` and exact decimal representations for money.
- [ ] Define explicit semantics for dates, timestamps, and timezones.
- [ ] Handle missing, `null`, empty, `0`, and `false` separately.
- [ ] Enforce consistent rules for UUIDs, enums, Unicode, and collations.
- [ ] Use parameterized queries and bind parameters using driver/database-appropriate types.
- [ ] Restrict dynamic identifiers, sorts, and filters to allowlists.
- [ ] Enforce schemas and size/depth limits for arrays, JSON, and ORM filters.
- [ ] Avoid column `CAST`s that mask mistyped input or break semantics/indexes.
- [ ] Map database outputs to explicit runtime types and encode appropriately for downstream output contexts.
- [ ] Keep SQL, schemas, stack traces, and sensitive data out of client errors.
- [ ] Maintain integration/property tests for boundaries, precision, timezones, `NULL`, and driver mappings.

## 22. Conclusion

Normalizing data types before querying ensures the application and database interpret every value with the same semantics. Parse against schemas, canonicalize once, validate ranges, and bind parameters using types matching the target columns. Never rely on implicit coercion, partial string parsing, floating point for currency, or implicit timezones. Parameterized queries remain mandatory to protect SQL structure, paired with type contracts, allowlists for dynamic identifiers, and driver/database mapping tests. When reading results, preserve precision and explicit types, then serialize or encode for the output context.
