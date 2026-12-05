# Handling Data Types, Missing Values, and Special Characters in Filters

Metadata filters narrow vector search scope by tenant, document type, status, time, or business attributes. Filters only behave reliably when data is stored with consistent types and the application explicitly handles the difference between a non-existent field, a null value, and an empty string. Special characters in values must also be passed safely so they do not break filter expressions or open injection vulnerabilities.

In Spring AI, `SearchRequest` can carry a filter expression that `VectorStore` passes down to the adapter. Syntax and supported data types can differ between PGvector and other vector stores. Therefore, applications need a unified metadata schema, safe filter construction, and testing against the actual backend.

## 1. Metadata Is Typed Data

`Document` metadata is typically represented as `Map<String, Object>`. Values can be strings, numbers, booleans, or other structures depending on the adapter. Do not treat all metadata values as strings, because numeric, date, and status comparisons can produce wrong results if data types are inconsistent.

Example of a `Document` with metadata:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document document = new Document(
    "Internal API key rotation procedure.",
    Map.of(
        "tenantId", "tenant-a",
        "documentType", "security-policy",
        "revision", 12,
        "active", true,
        "publishedAtEpoch", 1795824000L
    )
);
```

In the example, `tenantId` and `documentType` are strings, `revision` and `publishedAtEpoch` are numbers, and `active` is a boolean. When storing and filtering, maintain the same data type across every chunk of the document.

| Field | Recommended type | Example |
|---|---|---|
| `tenantId` | String | `tenant-a` |
| `documentType` | String | `security-policy` |
| `revision` | Integer/Long | `12` |
| `active` | Boolean | `true` |
| `publishedAtEpoch` | Long | `1795824000` |
| `sourceId` | String | `policy-2026-01` |

Do not store `revision` sometimes as the number `12` and sometimes as the string `"12"`. Likewise, do not store boolean `true` on some documents and the string `"true"` on others. Backends may apply different comparison rules or reject filters when operand types do not match.

## 2. Normalize Metadata Right at the Ingestion Step

Do not wait until query time to fix data types. Normalize metadata when reading documents, before chunking and saving to `VectorStore`. All chunks produced from the same source must inherit the same tenant, document type, status, and version values.

A simple mapper can build metadata according to a defined schema:

```java
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

public Map<String, Object> buildMetadata(
        String tenantId,
        String documentType,
        Integer revision,
        Boolean active,
        Instant publishedAt) {

    Map<String, Object> metadata = new HashMap<>();
    metadata.put("tenantId", normalizeRequiredText(tenantId));
    metadata.put("documentType", normalizeRequiredText(documentType));

    if (revision != null) {
        metadata.put("revision", revision);
    }
    if (active != null) {
        metadata.put("active", active);
    }
    if (publishedAt != null) {
        metadata.put("publishedAtEpoch", publishedAt.getEpochSecond());
    }

    return metadata;
}

private String normalizeRequiredText(String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException("Required metadata is missing");
    }
    return value.trim();
}
```

This is an example of normalization rules, not a mandatory Spring AI schema. In a real application, define which fields are required, which are optional, and their valid domains. Do not automatically trim or change letter casing if those characters are significant for IDs or business codes.

If using `Map.of(...)`, note that it does not accept `null` values. For optional metadata, use a mutable map and add keys only when a valid value exists, or apply an explicit null convention supported by the adapter.

## 3. Distinguishing Missing, Null, and Empty

These three states are not the same:

| State | JSON example | Meaning |
|---|---|---|
| Missing | `{}` | The metadata does not contain that key |
| Null | `{"department": null}` | The key exists but has no value |
| Empty string | `{"department": ""}` | A string exists, but it contains zero characters |

In PostgreSQL JSONB, a non-existent key can be distinguished from a key holding JSON `null`. Some other vector stores or adapters may strip nulls, reject nulls, or convert them in their own way. Therefore, do not assume every backend treats these three states identically.

For required fields such as `tenantId`, `documentType`, or `sourceId`, reject or quarantine the document if missing or empty. For optional fields such as `department`, you can omit the key when no data exists. If business logic needs to distinguish "unknown" from "not applicable", use an explicit enum value such as `departmentStatus = "UNKNOWN"` or `departmentStatus = "NOT_APPLICABLE"`, rather than relying on null.

Do not use the string `"null"` as a stand-in for a null value. That is an ordinary string, and the filter `department == 'null'` will match that literal string rather than records lacking a value.

## 4. Handling Missing Fields in Filters

Not all adapters share the same syntax or semantics for checking non-existent keys. Some backends allow existence or null queries; some only support comparing stored values; some adapters reject unsupported expressions.

With PGvector, metadata is commonly stored in JSONB. SQL can check key existence using the `?` operator, or extract values using `->>`:

```sql
-- Documents having the department key
SELECT id, content
FROM vector_store
WHERE metadata ? 'department';

-- Documents with a non-empty department string
SELECT id, content
FROM vector_store
WHERE NULLIF(metadata ->> 'department', '') IS NOT NULL;
```

This is illustrative PostgreSQL SQL, not a portable `VectorStore` filter expression. Table and column names must match the actual schema. When existence filtering is needed through the common abstraction, verify the Spring AI version and adapter capabilities; if unsupported, standardize with an explicit status field or use a controlled native repository.

Do not rely on `department != 'sales'` to include records missing `department`. In SQL, comparisons with `NULL` do not evaluate to true; other filter adapters may also behave unexpectedly. If you need records with a value other than `sales` or unspecified, express both cases explicitly and combine conditions supported by the backend.

## 5. Numbers and Numeric Strings

The number `12` and the string `"12"` are two different types. With numbers, a comparison like `revision >= 10` carries numeric meaning. With strings, the backend may compare lexicographically, causing `"100"` to sort before `"20"`.

Example numeric metadata:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("revision", 12);          // Integer
metadata.put("downloadCount", 250L);   // Long
metadata.put("score", 0.92);           // Double
```

Example numeric filter:

```java
SearchRequest request = SearchRequest.builder()
    .query("security policy")
    .topK(10)
    .filterExpression("revision >= 10 && score > 0.8")
    .build();
```

Only use the filter above when the adapter supports the corresponding numeric operators and types. If metadata was stored as strings, fix ingestion or migrate metadata; do not implicitly cast types on every query.

For large integers, use `Long` instead of `Integer` if there is any risk of exceeding 32-bit bounds. For decimals, choose `Double` or `BigDecimal` based on business precision requirements and adapter serialization support. Do not use floating-point numbers to represent identifiers with leading zeros such as postal codes or product codes; those values are strings.

## 6. Booleans and Business Statuses

Booleans should only be stored as `true` or `false`, never mixed with strings `"true"`, `"yes"`, or `"1"`. If a field has multiple states, use enum strings instead of forcing them into booleans.

```java
metadata.put("active", Boolean.TRUE);
metadata.put("approvalStatus", "APPROVED");
```

Example filter:

```java
SearchRequest request = SearchRequest.builder()
    .query("currently effective policies")
    .topK(10)
    .filterExpression("active == true && approvalStatus == 'APPROVED'")
    .build();
```

`active == false` only selects records with boolean `false` if the adapter performs type-accurate comparison. It does not implicitly include records missing `active`. If you want a default state of `false`, assign `false` during ingestion based on business rules; do not infer it from missing fields at query time.

## 7. Dates, Times, and Time Zones

Dates and times are error-prone because the same instant can be represented in multiple string formats and time zones. If you need to filter by time range, normalize timestamps to UTC and store a consistently comparable type.

One straightforward option is storing epoch seconds or epoch milliseconds as numbers:

```java
import java.time.Instant;

Instant publishedAt = Instant.parse("2026-11-28T08:30:00Z");
metadata.put("publishedAtEpoch", publishedAt.getEpochSecond());
```

At query time, convert `Instant` into the same unit:

```java
import java.time.Instant;

import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

long from = Instant.parse("2026-01-01T00:00:00Z").getEpochSecond();
long to = Instant.parse("2026-12-31T23:59:59Z").getEpochSecond();

Filter.Expression filter = new FilterExpressionBuilder()
    .gte("publishedAtEpoch", from)
    .and()
    .lte("publishedAtEpoch", to)
    .build();

SearchRequest request = SearchRequest.builder()
    .query("procedures published in 2026")
    .topK(20)
    .filterExpression(filter)
    .build();
```

The example uses the builder to pass integers converted from `Instant`; never concatenate arbitrary user-entered timestamp strings. If using epoch milliseconds, use milliseconds at both write time and filter time.

ISO-8601 UTC strings can also work when a backend only supports strings, but lexicographical comparison is only safe if every value is normalized to the exact same format, precision, and UTC timezone. Do not mix `2026-01-01T00:00:00Z` with strings using other offsets or arbitrary date formats.

## 8. Special Characters in String Values

Metadata values can contain single quotes, double quotes, backslashes, spaces, commas, parentheses, Unicode characters, or characters resembling filter operators. For example:

- `O'Brien Security`
- `R&D (Asia)`
- `team\platform`
- `department "Access Control"`

When writing string filter expressions, the parser must distinguish quotes enclosing literals from quotes inside data. If user input is concatenated directly into the expression, a single quote can break the syntax or alter the condition structure.

Do not do this:

```java
String filter = "department == '" + userInput + "'";
```

Instead, use `FilterExpressionBuilder` to construct the expression from separate keys and values:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

Filter.Expression filter = new FilterExpressionBuilder()
    .eq("department", userInput)
    .and()
    .eq("tenantId", authenticatedTenantId)
    .build();

SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(10)
    .filterExpression(filter)
    .build();
```

The builder represents operators, keys, and values as expression components rather than manually concatenated strings. Verify the builder API and `filterExpression(...)` overloads against the Spring AI version in use. The adapter still needs to support the corresponding data types and comparison operations.

If you must generate string-form filter DSL, use only a serializer/escaping routine defined by the grammar of that parser version, and test cases containing quotes, backslashes, Unicode, and control characters. Never write a SQL-style escaping function and apply it to the filter DSL; the two languages have different grammars.

For Unicode strings, you can standardize on NFC normalization at ingestion and query boundaries so strings with identical characters but different combining encodings are treated consistently:

```java
import java.text.Normalizer;

String normalized = Normalizer.normalize(value, Normalizer.Form.NFC);
```

Apply this rule only to fields where business logic permits normalization. Preserve the original value if character form is significant for identifiers or content fidelity; you can store a separate normalized copy for filtering.

## 9. Protecting Field Names and Operators

The builder helps pass values safely, yet it does not make arbitrary client-supplied field names or operators safe. Metadata names are identifiers in the filter; select them from an application-defined allowlist.

Example mapping API selections to allowed fields:

```java
private static final Map<String, String> FILTER_FIELDS = Map.of(
    "type", "documentType",
    "department", "department",
    "revision", "revision",
    "active", "active"
);

String metadataField = FILTER_FIELDS.get(requestedField);
if (metadataField == null) {
    throw new IllegalArgumentException("Unsupported filter field");
}
```

Never let clients submit raw DSL fragments like `tenantId == ... || ...`, arbitrary field names, or arbitrary operators. Define which fields are filterable, each field's data type, and the allowed operators per type.

In particular, `tenantId` must come from the server-side principal or security context. Do not let clients select a tenant via a query parameter and use that value to filter data. If cross-tenant search must be supported, enforce explicit authorization rules before building the expression.

## 10. Using FilterExpressionBuilder for Multi-Type Expressions

The following example combines string, boolean, and numeric range conditions:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

Filter.Expression filter = new FilterExpressionBuilder()
    .eq("tenantId", authenticatedTenantId)
    .and()
    .eq("active", true)
    .and()
    .gte("revision", 5)
    .and()
    .lt("publishedAtEpoch", endEpoch)
    .build();

SearchRequest request = SearchRequest.builder()
    .query("security operations guide")
    .topK(10)
    .filterExpression(filter)
    .build();
```

This is a sample expression; verify operators such as `eq`, `gte`, `lt`, `and` and the data types supported by your adapter. If a backend does not support an operator, adjust the query or implement a native repository. Do not convert all values to strings just to avoid type errors, as that destroys comparison semantics.

When `OR` conditions are present, use explicit expression grouping and verify precedence. For instance, the logic "matching tenant AND (documentType is policy OR guide)" should be grouped as:

`tenantId == 'tenant-a' && (documentType == 'policy' || documentType == 'guide')`

Do not rely on operator precedence without checking the grammar; parenthesized grouping makes intent clear.

## 11. Arrays and Nested Metadata

Some sources store list metadata such as `tags = ["security", "platform"]` or nested objects. Filtering support for arrays and nested JSON varies across vector stores. One adapter may store full JSON yet only support filtering on scalar fields; another may provide proprietary contains or array membership operators.

If frequent filtering is needed, consider normalizing into scalar fields or a separate relational model. For example, instead of relying on array filtering on `tags`, store key classification attributes as `documentType`, `domain`, or `securityLevel` with well-defined value domains. For arbitrary multi-tag queries, use a relational table or a controlled native query when membership search is required.

Do not assume `tags contains 'security'` is portable syntax. Verify your adapter and Spring AI version. If a backend-specific feature is needed, encapsulate it inside a repository rather than coupling the entire application to a proprietary filter string.

## 12. Metadata Schema and Migration

When changing a metadata field's data type, existing data does not convert automatically. For instance, if `revision` was previously stored as a string while the new version stores a number, new filters may match only a subset of records.

A safe migration workflow:

1. Define the canonical schema: field names, types, value domains, required/optional status, and missing-value conventions.
2. Update the ingestion mapper to write according to the new schema.
3. Re-read or batch-migrate old metadata, checking for values that fail conversion.
4. If needed, rebuild index/vector records to ensure data and metadata match the same version.
5. Run test queries across both old and new records.
6. Switch application filters to the new schema after data has been standardized.

Do not change field types directly without auditing existing records. For large datasets, use a version field such as `metadataSchemaVersion` to track which rules created each record and monitor migration progress.

## 13. Differences Between Filter Abstraction and Backends

`FilterExpressionBuilder` constructs expressions at the Spring AI level; the adapter translates those expressions into backend syntax. Level of support depends on the Spring AI version, vector store, and driver.

| Issue | What to verify on the adapter |
|---|---|
| String equality | Unicode, quotes, and case-sensitive comparisons |
| Numeric comparison | Integer, long, decimal, and type casting |
| Boolean | True boolean vs. stored string |
| Missing/null | How non-existent keys and JSON null are interpreted |
| Array membership | Supported natively or requires a native query |
| Nested metadata | Whether nested fields are accessible |
| AND/OR/NOT | Precedence and parenthesized grouping |
| Filter with similarity | Whether filter runs before or after candidate selection, depending on backend |
| Index | Whether metadata fields have suitable indexes or require scans |

With PGvector, JSONB metadata can be queried using PostgreSQL operators and indexed with GIN or expression indexes depending on query patterns. The Spring AI adapter may only support a subset of filter operations. Native SQL is more flexible but increases coupling to the schema and PostgreSQL; isolate that logic in a dedicated repository.

## 14. Testing Filters by Data Type and Characters

Maintain a representative test dataset covering normal values, boundary values, and special characters:

| Group | Test data | What to verify |
|---|---|---|
| String | `policy`, `O'Brien`, `R&D`, accented Vietnamese text | Accurate comparison and no parser errors |
| Numeric | `2`, `10`, `100`, negative numbers, large numbers | Numeric comparison, not lexicographical comparison |
| Boolean | `true`, `false`, missing | Distinguishing `false` from missing |
| Optional field | missing, null if supported by backend, empty string | Semantics match conventions |
| Timestamp | UTC, different offsets, start/end of day | Identical instants compare consistently |
| Special characters | quotes, backslashes, parentheses, commas | Builder/serializer does not corrupt expressions |
| Unicode | Vietnamese, combining characters, emoji if allowed | Stored and queried with proper encoding |
| Field name | allowlisted names and invalid names | Clients cannot select arbitrary fields |

Integration tests must run against a real vector store. Mocking `VectorStore` only verifies that the application invokes the right method; it does not prove the backend interprets the filter correctly. For PGvector, include tests verifying SQL/JSONB behavior for missing, null, empty, and numeric types.

## 15. Common Mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Numeric filter fails to match | Values were stored as strings | Normalize metadata to numeric types and migrate old records |
| `false` does not return expected results | Booleans stored as strings or field is missing | Verify metadata types and distinguish `false` from missing |
| Filter with quotes throws error | Raw values concatenated into DSL | Use `FilterExpressionBuilder` or a grammar-compliant serializer |
| Filter with Vietnamese text fails to match | Inconsistent Unicode normalization or encoding | Normalize at ingestion and inspect stored data |
| Records missing a field appear/disappear unexpectedly | Assuming `!=` includes missing or differing adapter null semantics | Use a supported existence check or an explicit status value |
| Timestamp filtering is inaccurate | Mixing epoch seconds/milliseconds or time zones | Standardize on UTC and a single time unit |
| Array filter does not work | Adapter lacks array membership support | Use scalar metadata, a native repository, or a different schema |
| Users alter filters to view another tenant | Trusting tenant/filter values from client | Obtain tenant from security context and enforce server-side |
| Queries slow down after adding filters | Metadata fields lack appropriate indexes | Inspect query plans and create backend-appropriate indexes |

## 16. Takeaways

- Metadata is typed data; keep string, number, boolean, and timestamp types consistent from ingestion to query.
- Missing, null, and empty string are three distinct states; specify clearly how optional fields are represented.
- Use `FilterExpressionBuilder` to build filters from separate keys and values; avoid concatenating input into DSL strings.
- Field names and operators must be allowlisted according to the application schema.
- Normalize timestamps to UTC and a single unit; do not mix epoch seconds with milliseconds.
- Verify array, nested field, existence, and null filtering support on the actual adapter.
- Metadata filters are one result-scoping layer; tenant/ACL permissions must still be verified server-side.
- When changing metadata schemas, migrate data and test both old and new records.

When data types, missing values, and special characters are handled consistently, metadata filtering in Spring AI becomes more predictable, safer, and less dependent on subtle differences between vector stores.
