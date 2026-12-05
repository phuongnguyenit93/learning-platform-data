# Testing Dynamic Filters with Null Data, Missing Fields, and Empty Inputs

## 1. The Problem: Queries Run Successfully Yet Filters Return Wrong Results

Suppose an order search API supports multiple optional conditions: status, customer ID, order tags, and line items containing a SKU. Once deployed, the API exhibits subtle bugs:

- The caller omits status, yet the system searches only for orders with `status = NULL`.
- A document **lacking** the `customer_id` key is treated identically to one containing `"customer_id": null`.
- A status list `[]` is interpreted as "skip filter," returning far more orders than expected.
- `minTotal = 0` is dropped from the query because the code checks the value like a boolean.
- The SKU and quantity predicates match **two different elements** of the `line_items` array.
- An integration test creates a document via KV successfully, yet an immediate SQL++ query fails to see it because the index has not caught up.

This lesson belongs to the **Dynamic Queries** chapter of **SPRING_DATA_COUCHBASE**. The goal is not merely writing `WHERE`, but **designing a test suite that verifies data semantics and input parameter semantics** across document mapping, repositories, `CouchbaseTemplate`, and Couchbase Java SDK SQL++. Topics such as bucket/scope/collection, indexes, TTL, CAS, transactions, and reactive APIs are examined insofar as they affect test correctness.

**After this lesson, you will be able to:**

1. Distinguish `NULL`, `MISSING`, empty strings, empty arrays, `0`, and `false` in Couchbase.
2. Design clear contracts for `null` parameters, omitted parameters, `[]`, `""`, and whitespace-only strings.
3. Use `IS NULL`, `IS MISSING`, `IS VALUED`, `IS NOT VALUED`, and `=` accurately.
4. Build fixtures and tests using predicted result tables, including data from other tenants.
5. Verify array queries, pagination, `COUNT`, `@Field` mapping, indexes, and scan consistency.
6. Separate **query-builder logic bugs** from **data or execution-environment issues**.

> Examples target Java 17+, Couchbase Server with SQL++, Couchbase Java SDK 3.x, and Spring Data Couchbase 5.x/6.x. Checks regarding `NULL`/`MISSING` follow **Couchbase Server** SQL++ rules rather than Couchbase Lite or relational SQL rules.

## 2. Two Axes That Must Be Tested Independently

Keep two concepts strictly separate:

1. **API input state:** did the client *omit* the filter, send `null`, send `[]`, send `""`, or send a concrete value?
2. **Document data state:** is the JSON key *absent* (`MISSING`), present with `null` (`NULL`), an empty string, an empty array, or another value?

They live at two different layers. Receiving `customerId == null` in a Java DTO **does not mean** the Couchbase document has `customer_id IS NULL`.

| Context | Representation | Meaning | Test Example |
| --- | --- | --- | --- |
| HTTP omits `customerId` | DTO property `null` | Under example contract: **skip** customer filter | Returns orders both with and without a customer |
| HTTP sends JSON `"customerId": null` | May also map to DTO `null` | Indistinguishable from omitted if using a single nullable Java field | Test parser/API contract |
| JSON document **lacks** `customer_id` | `MISSING` | Key absent from document | `customer_id IS MISSING` |
| JSON contains `"customer_id": null` | `NULL` | Key present with null value | `customer_id IS NULL` |
| JSON contains `"customer_id": ""` | Zero-length string | Has a string value, not `NULL` | `customer_id = ""` |
| JSON contains `"tags": []` | Zero-element array | Array present yet empty | `ARRAY_LENGTH(tags) = 0` when array exists |
| DTO `statuses = []` | Empty filter set | Must define: reject, return empty, or intentionally skip | Test contract choice |
| DTO `minTotal = 0` | Numeric zero | Condition **was supplied**, not omitted | Verify `>= 0` is still added |
| DTO `giftWrapped = false` | Boolean false | Condition **was supplied**, not omitted | Verify `= false` is still added |

In Java, `Optional.empty()`, `null`, and "absent field in JSON request" likewise do not automatically express all three states cleanly. When an API needs to search **specifically** for `NULL` or `MISSING` documents, introduce an explicit intent parameter instead of overloading a single nullable `String customerId`.

### 2.1. Empty Inputs Have No Single "Standard" Handling

An API may choose among these rules as long as it enforces them consistently:

| Input | Contract Chosen in This Lesson | Rationale |
| --- | --- | --- |
| `statuses == null` | Do not filter `status` | Client did not request this filter |
| `statuses.isEmpty()` | **400 Bad Request** | Prevents confusing `[]` with "all statuses" |
| `statuses` contains disallowed value | **400 Bad Request** | Blocks out-of-domain statuses |
| `customerMode == ANY` | Do not filter customer field | Explicit intent |
| `customerMode == NULL_VALUE` | Match only JSON `NULL` | `IS NULL` |
| `customerMode == MISSING` | Match only documents missing the key | `IS MISSING` |
| `customerMode == VALUED` | Field has a value other than `NULL` and `MISSING` | `IS VALUED` |
| `customerMode == EXACT`, `customerValue = ""` | Match **literal empty string** | Useful for data auditing |
| `customerMode == EXACT`, `customerValue == null` | **400 Bad Request** | No value provided to compare against |
| `tag == null` | Do not filter tags | Optional filter |
| `tag == ""` or whitespace-only | **400 Bad Request** | Avoids ambiguous filters |

If a product intentionally wants `statuses=[]` to return an empty page, that is also a valid design decision, provided it is **explicitly tested**. In this lesson we choose to reject it; never silently fall back to "unfiltered."

## 3. SQL++ Semantics of `NULL` and `MISSING`

Consider three illustrative documents:

```json
{"tenant_id": "store-01", "status": "PAID"}
```

```json
{"tenant_id": "store-01", "status": "PAID", "customer_id": null}
```

```json
{"tenant_id": "store-01", "status": "PAID", "customer_id": ""}
```

Both the first document (missing key) and second document (JSON null) may deserialize to `String customerId == null` in a plain Java object; the third has empty string `""`. Inspecting the Java field alone cannot distinguish the first two cases.

### 3.1. Presence-Checking Operators

```sql
-- customer_id key does not exist:
WHERE o.customer_id IS MISSING

-- Key is present with JSON null value:
WHERE o.customer_id IS NULL

-- Has a value that is neither NULL nor MISSING:
WHERE o.customer_id IS VALUED

-- Includes both NULL and MISSING:
WHERE o.customer_id IS NOT VALUED

-- Key is present, though it may be null:
WHERE o.customer_id IS NOT MISSING

-- Key is present and equals the empty string:
WHERE o.customer_id = ""
```

Per Couchbase Server's SQL++ comparison reference, `IS VALUED` and `IS NOT VALUED` cleanly express "has a value" versus "missing or null."

| `customer_id` State | `IS MISSING` | `IS NULL` | `IS VALUED` | `IS NOT VALUED` | Selected by `WHERE ... = ""`? |
| --- | :---: | :---: | :---: | :---: | :---: |
| Missing key | T | MISSING | F | T | No |
| Key has JSON `null` | F | T | F | T | No |
| Empty string `""` | F | F | T | F | **Yes** |
| `"C-42"` | F | F | T | F | No |

`T/F` stand for `TRUE`/`FALSE`. On a `MISSING` field, `IS NULL` evaluates to `MISSING` according to Couchbase Server's *Boolean Logic* table rather than pure `FALSE`. Regular comparisons like `o.customer_id = ""` can also evaluate to `NULL` or `MISSING` when an operand lacks a value. In `WHERE`, only outcomes evaluating to `TRUE` select the row. **Never oversimplify** expressions into two-valued Booleans.

### 3.2. Why `field = NULL` Does Not Express `IS NULL`

```sql
-- WRONG for finding JSON keys holding null:
WHERE o.customer_id = NULL

-- RIGHT:
WHERE o.customer_id IS NULL
```

SQL++ has logical values `TRUE`, `FALSE`, `NULL`, and `MISSING`. Comparing with `= NULL` is not equivalent to `IS NULL`. Likewise, do not write `field != NULL` to select valued records.

A common pitfall with optional parameters:

```sql
WHERE o.tenant_id = $tenantId
  AND o.customer_id = $customerId
```

If `$customerId` is bound to `null` to mean "skip filter," the query **does not automatically ignore** `o.customer_id = $customerId`. You must either **omit** the clause dynamically or use a carefully tested toggle pattern.

### 3.3. Checking Nested Objects

```sql
-- True either because the shipping object is missing or postal_code is missing.
WHERE o.shipping.postal_code IS MISSING

-- Targets only documents lacking the shipping object altogether.
WHERE o.shipping IS MISSING

-- shipping object exists, yet postal_code is missing.
WHERE o.shipping IS VALUED
  AND o.shipping.postal_code IS MISSING
```

When business rules distinguish a "missing parent object" from a "missing child field," create separate fixtures for both. Do not inspect a Java getter returning `null` and extrapolate the entire stored JSON shape.

## 4. Arrays, `IN`, and Empty Values

### 4.1. Scalar Membership vs. Array Element Matching

```sql
-- Scalar status belongs to client-selected list:
WHERE o.status IN $statuses

-- Stored tags field is an array; find a matching tag inside it:
WHERE ANY t IN o.tags SATISFIES t = $tag END

-- line_items array contains one object matching both SKU and quantity:
WHERE ANY li IN o.line_items
      SATISFIES li.sku = $sku AND li.quantity >= $minQuantity
      END
```

`IN` with `$statuses` takes an **input array**; `ANY` iterates over a **document array**. With `statuses=[]`, membership matches nothing normally, yet this lesson's contract rejects that input **before querying**. Never write `if (statuses.isEmpty()) { /* drop filter */ }` when the client explicitly sent an empty selection set.

### 4.2. `tags` Missing, Null, Empty, and Populated

| JSON `tags` | Contains `"priority"`? | Case to Test |
| --- | --- | --- |
| Field omitted | Not matched by `ANY` | Legacy data lacking the field |
| `"tags": null` | Not matched | Key present as null |
| `"tags": []` | **No** | Empty array |
| `"tags": ["priority"]` | **Yes** | Exact match |
| `"tags": ["other"]` | No | Non-matching element |
| `"tags": ["Priority"]` | No under case-sensitive `=` | Normalize if business rules require |

Do not conflate `tags IS MISSING`, `tags IS NULL`, and `tags = []`. To match "array present with length 0," check type alongside `ARRAY_LENGTH`, for example:

```sql
WHERE IS_ARRAY(o.tags) AND ARRAY_LENGTH(o.tags) = 0
```

### 4.3. Verifying "Same Item" Semantics

Suppose:

```json
{
  "line_items": [
    {"sku": "SKU-42", "quantity": 1},
    {"sku": "SKU-99", "quantity": 5}
  ]
}
```

For `SKU-42` and `quantity >= 2`, the **correct** query is:

```sql
WHERE ANY li IN o.line_items
      SATISFIES li.sku = $sku AND li.quantity >= $minQuantity
      END
```

Two independent `ANY` clauses (`ANY li ... sku` **AND** `ANY li ... quantity`) can match **two separate elements**, causing a false positive. Tests must include a document like the one above to catch that bug.

### 4.4. `0`, `false`, and `""` Are Values, Not Absences

When filtering by minimum total, `0` is a valid boundary:

```java
if (minTotal != null) {
    // Correct: minTotal = BigDecimal.ZERO is still applied.
    query.addCriteria(QueryCriteria.where("total").gte(minTotal));
}
```

For boxed booleans:

```java
if (giftWrapped != null) {
    // Correct: Boolean.FALSE is not ignored.
    // Choose the appropriate operator in your project's query builder.
}
```

Avoid truthiness/value checks such as `if (minTotal.signum() > 0)` when `0` is permitted, or `if (Boolean.TRUE.equals(giftWrapped))` when `false` must also be queryable.

## 5. Designing Predictable Test Datasets

Suppose the dataset below resides in the `shop.sales.orders` collection. Every document has a numeric `created_at_ms`, with deterministic sorting by `created_at_ms` and document ID.

| Test ID | Tenant | Status | `customer_id` | `tags` | `line_items` | Purpose |
| --- | --- | --- | --- | --- | --- | --- |
| A | store-IT | PAID | **MISSING** | `[]` | `[]` | Missing field + empty arrays |
| B | store-IT | PAID | `null` | `null` | `null` | JSON nulls |
| C | store-IT | PAID | `""` | **MISSING** | **MISSING** | Empty string |
| D | store-IT | SHIPPED | `"C-42"` | `["priority"]` | SKU-42 × 1; SKU-99 × 5 | Catches split-`ANY` bug |
| E | store-IT | PAID | `"C-42"` | `["priority"]` | SKU-42 × 2 | Same-item match |
| F | **other-IT** | PAID | **MISSING** | `["priority"]` | SKU-42 × 4 | Catches tenant leak bug |
| G | store-IT | **MISSING** | `"C-99"` | `[]` | `[]` | Missing `status` |
| H | store-IT | `null` | `"C-99"` | `[]` | `[]` | `status = NULL` |

Document **A** omits the `customer_id` key; document **B** includes the key with JSON `null`. Seed the fixtures using an API that preserves the exact JSON structure under test, because some converters/serializers omit Java `null` fields on write.

### 5.1. Predicting Results Before Writing Assertions

With tenant filter equal to `store-IT`:

| Query | Expected IDs | Explanation |
| --- | --- | --- |
| Tenant only | A, B, C, D, E, G, H | F excluded |
| `customer_id IS MISSING` | A | F has wrong tenant |
| `customer_id IS NULL` | B | Does not include A |
| `customer_id IS VALUED` | C, D, E, G, H | Empty string is still valued |
| `customer_id IS NOT VALUED` | A, B | Combines NULL/MISSING |
| `customer_id = ""` | C | Distinct from NULL/MISSING |
| `status IN ["PAID"]` | A, B, C, E | G/H do not match |
| `status IN ["PAID", "SHIPPED"]` | A, B, C, D, E | G/H do not match |
| `ANY t IN tags SATISFIES t = "priority" END` | D, E | F has wrong tenant |
| `ANY li IN line_items SATISFIES li.sku = "SKU-42" AND li.quantity >= 2 END` | E | D fails same-item check |

When an assertion fails, this table lets you trace **semantics** rather than blindly tweaking code until tests turn green. When testing multiple queries sharing filters, assert on **the set of IDs** as well as counts, since a matching `COUNT` can hide swapped items.

## 6. Two Test Layers: Input Validation and Real Query Execution

```mermaid
flowchart TD
    REQ["HTTP input / filter DTO"]
    VALID["Validate + normalize values"]
    BUILD["Build conditions with fixed field names"]
    SQL["SQL++ + named parameters"]
    DB["Couchbase Query Service"]
    INDEX["Secondary indexes"]
    RESULT["List of document IDs"]
    REQ --> VALID --> BUILD --> SQL --> DB
    INDEX --> DB --> RESULT
    VALID -. "unit test: null / [] / blank / 0" .-> BUILD
    RESULT -. "integration test: MISSING / NULL / [] / tenant" .-> REQ
```

**Unit tests** verify validation, builder branches, parameter maps, query structure/order, and absence of shared mutable state. They need no real Couchbase cluster.

**Integration tests** verify predicates against real JSON documents, Query Service behavior, indexes, Spring Data mapping, and consistency. Prefer isolated fixtures with test-prefixed IDs rather than relying on a shared mutating collection.

Never mock `Cluster.query` and claim you verified `NULL`/`MISSING` semantics: a mock only proves your code **called** the API as expected, not that Couchbase **evaluates** the predicate properly.

## 7. A Testable Builder with an Explicit Contract

To cleanly separate input errors from SQL++ behavior, we build an example using the Couchbase Java SDK. For straightforward conditions, Spring Data `QueryCriteria` or derived repositories remain great choices; the example below intentionally uses **explicit SQL++** because we must distinguish `IS NULL` and `IS MISSING` with exact server syntax.

### 7.1. Do Not Overload Four Meanings onto One `null` String

Instead of a lone `String customerId`, define a search mode:

```java
import java.util.Set;

public enum CustomerMode {
    ANY,        // Do not filter customer_id.
    MISSING,    // Only documents lacking the key.
    NULL_VALUE, // Only documents containing JSON null.
    VALUED,     // Field has a value, including empty string.
    EXACT       // Exact string match, including "".
}

public record SearchFilter(
        Set<String> statuses,
        CustomerMode customerMode,
        String customerValue,
        String tag,
        String sku,
        Integer minQuantity
) {
    public SearchFilter {
        statuses = statuses == null ? null : Set.copyOf(statuses);
        customerMode =
                customerMode == null ? CustomerMode.ANY : customerMode;
    }
}
```

Place these declarations in their respective Java files. `Set.copyOf` prevents callers from mutating the set after creating the DTO and disallows `null` elements. When an HTTP parser can distinguish "omitted field" from "explicitly sent null," the controller should map explicitly into `CustomerMode` rather than relying on an ambiguous `null`.

### 7.2. Builder Concatenating Only Fixed SQL++ Fragments

```java
import java.util.List;
import java.util.Set;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

public final class OrderFilterSearch {
    private static final Set<String> ALLOWED_STATUSES =
            Set.of("NEW", "PAID", "SHIPPED", "CANCELLED");

    private final Cluster cluster;

    public OrderFilterSearch(Cluster cluster) {
        this.cluster = cluster;
    }

    // JsonObject is mutable, but each compile call allocates a fresh instance.
    public record QuerySpec(String statement, JsonObject parameters) {}

    public QuerySpec compile(
            String trustedTenantId, SearchFilter filter, int limit) {

        if (trustedTenantId == null || trustedTenantId.isBlank()) {
            throw new IllegalArgumentException("Missing authenticated tenant");
        }
        if (filter == null) {
            throw new IllegalArgumentException("Missing filter");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be between 1 and 100");
        }

        StringBuilder sql = new StringBuilder("""
            SELECT RAW META(o).id
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.tenant_id = $tenantId
            """);
        JsonObject parameters = JsonObject.create()
                .put("tenantId", trustedTenantId)
                .put("limit", limit);

        if (filter.statuses() != null) {
            if (filter.statuses().isEmpty()
                    || !ALLOWED_STATUSES.containsAll(filter.statuses())) {
                throw new IllegalArgumentException("Invalid statuses");
            }
            JsonArray statuses = JsonArray.create();
            filter.statuses().forEach(statuses::add);
            sql.append(" AND o.status IN $statuses");
            parameters.put("statuses", statuses);
        }

        switch (filter.customerMode()) {
            case ANY -> {
                if (filter.customerValue() != null) {
                    throw new IllegalArgumentException(
                            "ANY does not accept customerValue");
                }
            }
            case MISSING -> {
                requireNoCustomerValue(filter);
                sql.append(" AND o.customer_id IS MISSING");
            }
            case NULL_VALUE -> {
                requireNoCustomerValue(filter);
                sql.append(" AND o.customer_id IS NULL");
            }
            case VALUED -> {
                requireNoCustomerValue(filter);
                sql.append(" AND o.customer_id IS VALUED");
            }
            case EXACT -> {
                if (filter.customerValue() == null) {
                    throw new IllegalArgumentException(
                            "EXACT requires customerValue, which may be an empty string");
                }
                sql.append(" AND o.customer_id = $customerValue");
                parameters.put("customerValue", filter.customerValue());
            }
        }

        if (filter.tag() != null) {
            if (filter.tag().isBlank()) {
                throw new IllegalArgumentException("tag must not be blank");
            }
            sql.append(
                    " AND ANY t IN o.tags SATISFIES t = $tag END");
            parameters.put("tag", filter.tag().trim());
        }

        // Single ANY so SKU and quantity apply to the same line_item.
        if (filter.sku() != null || filter.minQuantity() != null) {
            StringBuilder itemCondition = new StringBuilder();

            if (filter.sku() != null) {
                if (filter.sku().isBlank()) {
                    throw new IllegalArgumentException("sku must not be blank");
                }
                itemCondition.append("li.sku = $sku");
                parameters.put("sku", filter.sku().trim());
            }

            if (filter.minQuantity() != null) {
                if (filter.minQuantity() < 1) {
                    throw new IllegalArgumentException(
                            "minQuantity must be >= 1");
                }
                if (itemCondition.length() > 0) {
                    itemCondition.append(" AND ");
                }
                itemCondition.append("li.quantity >= $minQuantity");
                parameters.put("minQuantity", filter.minQuantity());
            }

            sql.append(" AND ANY li IN o.line_items SATISFIES ")
                    .append(itemCondition)
                    .append(" END");
        }

        // Always keep a leading space before ORDER BY/LIMIT.
        sql.append(
                " ORDER BY o.created_at_ms DESC, META(o).id DESC");
        sql.append(" LIMIT $limit");

        return new QuerySpec(sql.toString(), parameters);
    }

    private static void requireNoCustomerValue(SearchFilter filter) {
        if (filter.customerValue() != null) {
            throw new IllegalArgumentException(
                    "Presence mode does not accept customerValue");
        }
    }

    // For convenient testing, SELECT RAW returns String IDs.
    public List<String> searchIds(
            String tenantId, SearchFilter filter, int limit) {
        QuerySpec query = compile(tenantId, filter, limit);
        return cluster.query(
                query.statement(),
                QueryOptions.queryOptions()
                        .parameters(query.parameters())
                        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        ).rowsAs(String.class);
    }
}
```

**Explanation of boundaries in this example:**

1. `trustedTenantId` comes from the authentication layer, never an arbitrary tenant string picked by the client.
2. Every SQL++ fragment appended to `StringBuilder` is a **fixed developer-authored string**. Request values pass solely through named parameters.
3. `customerMode` is a finite enum; clients cannot inject SQL++ like `IS MISSING OR true`.
4. `QuerySpec.parameters` holds a mutable `JsonObject`, yet it is **never reused across requests**. If passing across layers, use an immutable snapshot or restrict `QuerySpec`'s scope.
5. `customerMode=EXACT` preserves `customerValue` verbatim, enabling intentional queries for empty strings. By contrast, `tag` and `sku` reject blank strings and trim valid values.
6. `REQUEST_PLUS` prevents tests from reading an index lagging behind freshly seeded fixtures. In production, weigh latency and consistency requirements instead of applying it indiscriminately to every query.
7. The SQL++ example requires a secondary index on the collection; writing fixtures via KV does not create indexes automatically.

### 7.3. Unit Testing Input Handling

These tests run at the unit level because `compile` **does not contact Couchbase**. Assume `OrderFilterSearch search` was constructed with a test-double `Cluster` or test instance; `compile` itself does not touch `cluster`.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import java.util.Set;
import org.junit.jupiter.api.Test;

@Test
void nullStatusesMeansNoStatusPredicate() {
    var filter = new SearchFilter(
            null, CustomerMode.ANY, null, null, null, null);
    var query = search.compile("store-IT", filter, 20);

    assertThat(query.statement()).doesNotContain("o.status IN");
    assertThat(query.parameters().getString("tenantId"))
            .isEqualTo("store-IT");
}

@Test
void emptyStatusesMustBeRejected() {
    var filter = new SearchFilter(
            Set.of(), CustomerMode.ANY, null, null, null, null);
    assertThatThrownBy(() -> search.compile("store-IT", filter, 20))
            .isInstanceOf(IllegalArgumentException.class);
}

@Test
void exactBlankIsNotTheSameAsNull() {
    var filter = new SearchFilter(
            null, CustomerMode.EXACT, "", null, null, null);
    var query = search.compile("store-IT", filter, 20);

    assertThat(query.statement())
            .contains("o.customer_id = $customerValue");
    assertThat(query.parameters().getString("customerValue"))
            .isEmpty();
}

@Test
void missingAndNullAreDifferentQueryClauses() {
    var missing = new SearchFilter(
            null, CustomerMode.MISSING, null, null, null, null);
    var nullValue = new SearchFilter(
            null, CustomerMode.NULL_VALUE, null, null, null, null);

    assertThat(search.compile("store-IT", missing, 20).statement())
            .contains("o.customer_id IS MISSING")
            .doesNotContain("o.customer_id IS NULL");
    assertThat(search.compile("store-IT", nullValue, 20).statement())
            .contains("o.customer_id IS NULL")
            .doesNotContain("o.customer_id IS MISSING");
}

@Test
void oneAnyMustContainBothItemConditions() {
    var filter = new SearchFilter(
            null, CustomerMode.ANY, null, null, "SKU-42", 2);
    var query = search.compile("store-IT", filter, 20);

    assertThat(query.statement()).contains(
            "ANY li IN o.line_items SATISFIES " +
            "li.sku = $sku AND li.quantity >= $minQuantity END");
}
```

These tests **do not replace** integration tests. A SQL++ string with the right `IS MISSING` clause can still fail due to wrong tenant scope, wrong keyspace, or missing indexes at runtime; unit tests only isolate builder logic.

## 8. Integration Testing: Seeding Exact JSON and Asserting IDs

### 8.1. Do Not Use the Converter to Seed Fixtures When Testing the Converter

If a Java class uses `@Field("customer_id")` and `customerId` is `null`, your project's converter may write JSON `null` or omit the key depending on settings. Because this lesson aims to **distinguish both cases**, seed fixtures via SDK `JsonObject`/KV or controlled JSON files. Then read the body back over KV to verify whether the key **actually exists or not**.

Example seeding variants A/B/C in a test with `Collection collection` and an isolated tenant:

```java
import java.util.UUID;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;

String tenant = "it-" + UUID.randomUUID();
String idA = "order::" + tenant + "::A";
String idB = "order::" + tenant + "::B";
String idC = "order::" + tenant + "::C";

// A: intentionally DO NOT put("customer_id", ...).
JsonObject a = JsonObject.create()
        .put("tenant_id", tenant)
        .put("status", "PAID")
        .put("created_at_ms", 100L)
        .put("tags", JsonArray.create())
        .put("line_items", JsonArray.create());

// B: parse literal JSON to guarantee keys exist with null values.
JsonObject b = JsonObject.fromJson("""
        {"status":"PAID","customer_id":null,
         "tags":null,"line_items":null}
        """)
        .put("tenant_id", tenant)
        .put("created_at_ms", 200L);

// C: customer_id is an empty string; tags and line_items intentionally omitted.
JsonObject c = JsonObject.create()
        .put("tenant_id", tenant)
        .put("status", "PAID")
        .put("customer_id", "")
        .put("created_at_ms", 300L);

collection.upsert(idA, a);
collection.upsert(idB, b);
collection.upsert(idC, c);

// Delete idA/idB/idC after the test in finally or @AfterEach.
```

When seeding the full A–H fixture set, include **another tenant's** document and line items D/E to test access control and same-element predicates.

### 8.2. Reading Fixtures Back to Prove `MISSING` Differs from `NULL`

You can query via Query Service:

```sql
SELECT META(o).id AS documentId,
       CASE
           WHEN o.customer_id IS MISSING THEN "MISSING"
           WHEN o.customer_id IS NULL THEN "NULL_VALUE"
           WHEN o.customer_id = "" THEN "EMPTY_STRING"
           ELSE "VALUED"
       END AS customerState
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
ORDER BY META(o).id;
```

For the A/B/C tenant, `customerState` should evaluate to `MISSING`, `NULL_VALUE`, and `EMPTY_STRING` respectively. Use `CASE` to project explicit state strings: simply writing `SELECT o.customer_id` can omit `MISSING` fields from the returned JSON and confuse inspection.

Alternatively, read via KV using `collection.get(id).contentAsObject()` and use the appropriate SDK methods to distinguish key presence from a null value. Do not rely solely on `getString("customer_id") == null`, since that alone does not distinguish the two cases.

### 8.3. Asserting on ID Sets, Not Just Counts

In a test class with A–H seeded and `OrderFilterSearch search` initialized, run against the fixture's dedicated tenant:

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.Set;
import org.junit.jupiter.api.Test;

@Test
void recognizesNullMissingAndEmptyString() {
    var missing = new SearchFilter(
            null, CustomerMode.MISSING, null, null, null, null);
    var nullValue = new SearchFilter(
            null, CustomerMode.NULL_VALUE, null, null, null, null);
    var empty = new SearchFilter(
            null, CustomerMode.EXACT, "", null, null, null);

    assertThat(search.searchIds(tenant, missing, 20))
            .containsExactlyInAnyOrder(idA);
    assertThat(search.searchIds(tenant, nullValue, 20))
            .containsExactlyInAnyOrder(idB);
    assertThat(search.searchIds(tenant, empty, 20))
            .containsExactlyInAnyOrder(idC);
}

@Test
void tagAndSameItemQuantityMustNotLeakOtherTenant() {
    var tagged = new SearchFilter(
            null, CustomerMode.ANY, null, "priority", null, null);
    var sameItem = new SearchFilter(
            null, CustomerMode.ANY, null, null, "SKU-42", 2);

    // Fixtures D and E match tag; D fails SKU + quantity on the same item.
    // Fixture F in another tenant must always be excluded.
    assertThat(search.searchIds(tenant, tagged, 20))
            .containsExactlyInAnyOrder(idD, idE);
    assertThat(search.searchIds(tenant, sameItem, 20))
            .containsExactlyInAnyOrder(idE);
}

@Test
void statusesMustNotMatchNullOrMissingStatus() {
    var filter = new SearchFilter(
            Set.of("PAID"), CustomerMode.ANY, null, null, null, null);
    assertThat(search.searchIds(tenant, filter, 20))
            .containsExactlyInAnyOrder(idA, idB, idC, idE);
}
```

These snippets illustrate **test methods**, not a complete copy-paste test class: `tenant`, `idA`–`idH`, `collection`, and `search` must be initialized in fixture setup and scoped to the test. When seeding with a UUID tenant, make sure fixture F uses a different tenant ID inside the exact same collection so missing-tenant bugs are caught.

**Clean up in `finally` or `@AfterEach`:** delete only the exact IDs created by the test—never run an unconditional `DELETE FROM collection` or wipe a shared collection. You can also dedicate a separate bucket/scope/collection for integration tests to avoid touching real data.

## 9. How Does Testing Spring Data Couchbase Differ from Testing the SDK?

Direct SQL++ exposes `IS NULL`, `IS MISSING`, and JSON field names transparently. Spring Data adds an **entity mapping** layer that can alter how values are written and read. Therefore, against the same fixtures, run at least two test layers:

| Test Layer | What to Verify |
| --- | --- |
| Direct SQL++ / SDK | Server `NULL`, `MISSING`, `IN`, `ANY` semantics; parameter binding |
| Spring Data `@Field` + repository/template | Java paths map to real JSON names; converter handles nulls and nested objects accurately |
| Dynamic `QueryCriteria` | Omitted filter fields emit no criteria; `0` and `false` are not dropped |
| Repository `@Query` | Entity/type filter macros, JSON field names, and placeholders work properly |
| Reactive template/SDK | Identical results on subscription; no mutable query leaks across subscriptions |

### 9.1. A `QueryCriteria` Factory Accepting Only Normalized Values

For **standard scalar comparisons**, you can separate validation from criteria assembly:

```java
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import java.math.BigDecimal;

Query buildScalarQuery(
        String trustedTenantId,
        String status,
        BigDecimal minTotal) {

    Query query = Query.query(
            QueryCriteria.where("tenantId").is(trustedTenantId));

    // status == null means unfiltered per API contract.
    if (status != null) {
        if (status.isBlank()) {
            throw new IllegalArgumentException("status must not be blank");
        }
        query.addCriteria(QueryCriteria.where("status").is(status));
    }

    // BigDecimal.ZERO is a valid filter and is not skipped.
    if (minTotal != null) {
        query.addCriteria(
                QueryCriteria.where("total").gte(minTotal));
    }
    return query;
}
```

If documents store `@Field("tenant_id")` while the Java property is `tenantId`, verify that the **actual SQL++** generated by Spring Data in your running version resolves to the JSON alias. For `IS MISSING` on a JSON field or complex array structures not clearly covered by verified DSL support, never guess that an arbitrary `QueryCriteria` method matches SQL++ semantics—use parameterized SQL++ via `@Query` or the SDK.

### 9.2. Testing Whether the Converter Writes `null` or Drops the Field

Follow this test sequence:

1. Construct an `OrderDocument` entity with `customerId == null`.
2. Save it via repository or `CouchbaseTemplate` under a **dedicated document key**.
3. Fetch the raw body via SDK KV and check whether the JSON has `customer_id: null` or omits the key.
4. Run SQL++ `IS NULL` and `IS MISSING` to confirm the exact state persisted by the converter.
5. Cross-check reading it back as an entity; a `null` Java field alone does not reveal the underlying JSON state.

Never assume "Spring Data always writes `null`" or "Spring Data always drops `null`" without verifying your converter and annotations.

### 9.3. Repository `@Query` Case

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
       "AND tenant_id = $tenantId AND customer_id IS MISSING")
List<OrderDocument> findOrdersWithMissingCustomer(
        @Param("tenantId") String trustedTenantId);
```

This is a fixed query checking for a missing JSON field while preserving the tenant condition. `#{#n1ql.filter}` is Spring Data's type discriminator/filter for entity hydration; it **never** replaces authorization checks. If fixtures were seeded directly via the SDK without the type metadata required by mapping, repository results can differ from SDK results. Therefore, repository tests must seed documents conforming to your type alias contract or create fixtures via Spring Data and inspect the stored body.

## 10. Negative Test Suite: Preventing "Empty Inputs" from Widening Queries

A filter can pass all happy-path tests yet fail on error paths. For Section 7's builder, add these negative tests:

| Input | Contract Result | Design Bug Caught |
| --- | --- | --- |
| `tenantId == null` | Throws before querying | Missing tenant check |
| `tenantId == "   "` | Throws before querying | Accepting blank tenant |
| `statuses == null` | No `o.status IN` clause | Turning null into `status IS NULL` |
| `statuses == []` | Throws | Silently dropping `IN` and returning everything |
| `statuses == {"HACKED"}` | Throws | Failing to validate domain values |
| `statuses` containing `null` | Blocked at snapshot/validation | Passing invalid value into `IN` |
| `customerMode == EXACT`, `customerValue == null` | Throws | Confusing exact match with null |
| `customerMode == EXACT`, `customerValue == ""` | Binds `""` with `=` | Dropping empty string despite exact intent |
| `customerMode == MISSING`, `customerValue="C-42"` | Throws | Accepting contradictory inputs |
| `tag == ""` or `"  "` | Throws | Generating ambiguous tag filter |
| `sku == ""` or `"  "` | Throws | Turning SKU filter into always-false or unintended check |
| `minQuantity == 0` or negative | Throws | Accepting out-of-domain constraint |
| `limit == 0` or `limit > 100` | Throws | Over-fetching data or invalid page size |
| `limit == 1` with multiple matches | Returns at most one ID | Limit not actually enforced |

Asserting on exception messages is **not enough**. For every rejected case, verify that the SDK/repository **was never invoked**. That ensures validation failures never send an overly broad query before throwing.

### 10.1. Avoid Guessing "Field Omitted" on a Nullable DTO

When an endpoint receives JSON:

```json
{}
```

versus:

```json
{"customerId": null}
```

a plain `record Request(String customerId)` receives the exact same `null` in both cases. If business rules distinguish "omitted" from "search for JSON null," design an explicit contract, such as:

```json
{"customerMode": "NULL_VALUE"}
```

or:

```json
{"customerMode": "EXACT", "customerValue": ""}
```

Never guess that `"customerId": null` in a request must translate to `IS NULL` in the database. HTTP contract, validation, builder, and tests must agree on a single meaning.

### 10.2. Testing Parameter Binding vs. SQL++ Interpolation

Supply a value intentionally containing SQL++-like characters:

```java
String input = "C-42' OR true OR 'a'='a";

var filter = new SearchFilter(
        null, CustomerMode.EXACT, input, null, null, null);
var query = search.compile("store-IT", filter, 20);

assertThat(query.statement())
        .contains("o.customer_id = $customerValue")
        .doesNotContain("OR true");
assertThat(query.parameters().getString("customerValue"))
        .isEqualTo(input);
```

This builder only emits the fixed fragment `o.customer_id = $customerValue`, keeping `input` **intact inside the parameter**. Such tests verify the **value-binding principle**. If an API lets clients choose sort or field names, maintain a separate **identifier** allowlist because named parameters cannot substitute field names or SQL++ keywords.

## 11. Indexes, Scan Consistency, TTL, and Test Repeatability

### 11.1. Indexes Must Make Test Fixtures Visible

Fixtures are written via KV before querying. SQL++ queries typically need suitable secondary indexes. Since every test document contains `tenant_id`, you can create an index serving tenant-and-time queries:

```sql
-- Intended for test keyspaces or project-approved schemas.
CREATE INDEX ix_orders_it_tenant_time
ON `shop`.`sales`.`orders`(
    tenant_id,
    created_at_ms DESC
);
```

For `customer_id IS MISSING`, keep in mind that **an index may omit documents missing its leading index key**. For instance, an index starting with `customer_id` alone may not serve queries looking for documents missing that field. Putting `tenant_id`—a key always present in fixtures—as the leading index key gives the query a tenant-scoped access path; still verify missing checks using `EXPLAIN` and real results.

```sql
EXPLAIN SELECT RAW META(o).id
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = "store-IT"
  AND o.customer_id IS MISSING
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT 20;
```

Never create a `PRIMARY INDEX` in production merely to "turn tests green." The goal is designing proper secondary indexes rather than masking queries that would fail or crawl in production.

### 11.2. Why Is Scan Consistency Needed in Integration Tests?

```java
cluster.query(
        sql,
        QueryOptions.queryOptions()
                .parameters(parameters)
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
```

In SDK 3.x, the default `NOT_BOUNDED` uses the current index state, so just-written mutations might not appear immediately. `REQUEST_PLUS` waits for the index to catch up with mutations acknowledged up to query start before completing, at the cost of higher latency.

Therefore, if an integration test that "upserts A and immediately queries A" flakes, check:

1. Is the secondary index **online and ready**?
2. Is the query targeting the right bucket/scope/collection?
3. Was `REQUEST_PLUS` or an appropriate `MutationState` configured?
4. Do fixtures include `tenant_id` and fields with the right types?
5. Did another test delete the document, or did its TTL expire?

`REQUEST_PLUS` does not turn separate queries into a single shared snapshot. Never confuse **index lag** with broken `MISSING` semantics.

### 11.3. TTL, CAS, and Transactions During Testing

| Mechanism | How It Can Mislead Tests | Control Strategy |
| --- | --- | --- |
| **TTL** | Fixture expires between seeding and assertion | Use long enough expiry or omit expiry in tests |
| **CAS / `@Version`** | Another thread/test updates the document and changes values | Do not share fixture IDs; isolate concurrent write tests |
| **Transactions** | Test expects to read data written in an uncommitted transaction | Query only after commit or use transaction-aware APIs as designed |
| **Index lag** | Query misses fresh mutations | Use appropriate scan consistency; ensure index is ready |
| **Pagination** | Inserts/deletes between pages shift positions | Keep fixtures stable, use tie-breaker sort keys, test dynamic data separately |
| **Shared test tenant** | Two parallel tests accidentally cross-read fixtures | Use unique tenant/ID per test run and clean up |

### 11.4. Counts and Sorting Must Use the Exact Same Filters

Suppose a test searches for orders with `customer_id IS NOT VALUED` and paginates them. If the data query uses `IS NOT VALUED` while the count query mistakenly uses `IS NULL`, the page may contain A and B while `totalElements` counts only B. Therefore, `Page` tests should verify:

- List and count queries enforce the **exact same tenant condition** and customer mode.
- The count query **is unaffected by `LIMIT`/`OFFSET`** from the data page.
- `ORDER BY` includes a unique tie-breaker so sort assertions are unambiguous.
- `totalElements` matches on static fixtures; do not demand cross-request snapshots unless the application explicitly implements one.

With Spring Data `Query`/`QueryCriteria`, the safe pattern is creating **two fresh `Query` instances from the same factory**, then adding `Pageable` only to the data query. Never keep a shared mutable `Query` in a singleton.

## 12. Testing Reactive Flows and Large Input Combinations

### 12.1. Reactive Must Obey the Exact Same Contract

When using `ReactiveCouchbaseTemplate` or the reactive SDK, the definitions of `null`, `MISSING`, `[]`, and `limit` **do not change**. Only subscription timing and asynchronous execution differ.

```java
// Inside a service with ReactiveCouchbaseTemplate reactiveTemplate:
Mono<List<OrderDocument>> findReactive(
        String trustedTenantId, String status) {
    return Mono.defer(() -> {
        Query query = buildScalarQuery(trustedTenantId, status, null);
        return reactiveTemplate.findByQuery(OrderDocument.class)
                .matching(query)
                .all()
                .collectList();
    });
}
```

`Mono.defer` builds a fresh query per subscription; it **does not protect** a DTO containing a mutable collection mutated externally. Snapshot inputs before creating the publisher. With the reactive SQL++ SDK, likewise retain named parameters and the same test matrix. Never call `.block()` on a reactive request path solely to reuse a blocking API.

### 12.2. Property-Based and Combinatorial Testing

Once fixed fixture tests A–H pass, expand coverage via controlled generation:

- `statuses` drawn from `null`, `[]`, `[PAID]`, `[PAID, SHIPPED]`, and invalid statuses.
- `customerMode` drawn from `ANY`, `MISSING`, `NULL_VALUE`, `VALUED`, `EXACT`; for `EXACT`, generate `""` and normal strings.
- Document `tags` drawn from `MISSING`, `NULL`, `[]`, `["priority"]`, `["other"]`.
- Document `line_items` drawn from `MISSING`, `NULL`, `[]`, one matching item, two split-condition items, two matching items.
- Valid/invalid tenants, limits at boundaries `1` and `100`, and out-of-bounds `0` and `101`.

Write a pure-Java **reference evaluator** over test records that explicitly models `MISSING`, then compare its expected ID set against SQL++ results. Pin a fixed random seed so failures are reproducible. Re-run this suite whenever refactoring query builders to catch accidental semantic regressions.

Specifically for `AND`/`OR`: generate cases where another tenant satisfies every optional condition; if an `OR` branch sits outside the tenant group, the test will catch the leak.

## 13. Common Mistakes Checklist

| Mistake | Consequence | Required Test |
| --- | --- | --- |
| Using `field = NULL` to find JSON nulls | Fails to match target records | Separate fixtures for `null` and `MISSING` |
| Conflating DTO `null` with JSON `NULL` | Skips filter or filters wrongly | Omitted input vs. `customerMode=NULL_VALUE` |
| Calling `isEmpty()` and dropping the empty-set filter | Overly broad query | `statuses=[]` must error per contract |
| `if (minTotal > 0)` | Drops valid `0` | Test `minTotal=0` |
| Testing arrays only with matching elements | Misses `NULL`, `MISSING`, `[]` bugs | Three-state array fixtures |
| Writing two separate `ANY` clauses | Matches two different items | Fixture D with SKU-42 × 1, SKU-99 × 5 |
| Missing `OR` parentheses around optional filters | Leaks other tenants | Fixture F with matching non-tenant data |
| Querying immediately after KV upsert against lagging index | Flaky tests | `REQUEST_PLUS`, online index |
| Tests relying on arbitrary ordering | Flaky assertions | Compare ID sets or add tie-breaker sort keys |
| Testing repositories only through converters | Cannot tell if JSON actually wrote null or omitted key | Inspect fixture via SDK KV / SQL++ |
| Parallel tests sharing fixed IDs | Overwrite each other's fixtures | UUID tenants + ID-based cleanup |
| Logging full SQL++ and sensitive parameters | Leaks tenant/customer data | Safe logging with parameter redaction |

## 14. Practice Exercises

**Exercise 1 — Predict the output.** Using fixtures A–H and tenant `store-IT`, determine the returned IDs for:

```sql
WHERE o.tenant_id = $tenantId
  AND o.customer_id IS NOT VALUED
```

**Answer:** A and B. A lacks the key; B holds JSON null. F also lacks the key, yet belongs to another tenant.

**Exercise 2 — Distinguish empty string from null.** Why must `customerMode=EXACT`, `customerValue=""` return C rather than A or B? Propose one unit test and one integration test.

**Hint:** The unit test verifies the query contains `= $customerValue` with an empty-string parameter; the integration test verifies ID C against real JSON documents.

**Exercise 3 — Tenant protection.** Fix this statement:

```sql
WHERE o.tenant_id = $tenantId AND o.status = "PAID"
   OR o.customer_id IS MISSING
```

**Answer:**

```sql
WHERE o.tenant_id = $tenantId
  AND (o.status = "PAID" OR o.customer_id IS MISSING)
```

Then add a fixture for another tenant with missing `customer_id` to verify it is excluded.

**Exercise 4 — Empty status set.** Analyze three ways to handle `statuses=[]`: (a) reject, (b) return empty array, (c) drop condition. Which one is chosen in this lesson? Why shouldn't you silently switch from (a) to (c)?

**Answer:** This lesson chooses (a). Dropping the condition can return all statuses, violating the caller's intent when sending an empty selection set and widening query scope.

**Exercise 5 — Catching an `ANY` bug.** Given:

```json
{"line_items":[
    {"sku":"SKU-42","quantity":1},
    {"sku":"SKU-99","quantity":5}
]}
```

Write the correct SQL++ to match SKU-42 with quantity >= 2, and explain why two separate `ANY` clauses produce wrong results.

**Answer:** Use **one** `ANY li ... SATISFIES li.sku = $sku AND li.quantity >= $minQuantity END`. Splitting into two `ANY` clauses lets SKU match the first item and quantity match the second.

**Exercise 6 — Testing the mapper.** An entity defines `@Field("customer_id")` with `customerId == null`. Outline how to verify whether the converter wrote JSON `null` or omitted the key, and how to check both via the SDK.

**Exercise 7 — Flaky tests.** An integration test runs `upsert` followed by a SQL++ query and intermittently misses the ID. List the causes to check before changing the predicate.

**Hint:** Index online state, right keyspace, query scan consistency, TTL, parallel tests mutating/deleting fixtures, JSON body, and tenant filter.

## 15. Summary and References

**Testing dynamic filters must simultaneously verify the input contract and stored JSON state.** A DTO `null` may simply mean "do not filter," whereas SQL++ distinguishes `NULL` from `MISSING`, empty strings, and empty arrays. Seed fixtures covering every variant, predict expected ID sets, bind all values as parameters, and always keep mandatory tenant scoping. Then verify both direct SQL++ and Spring Data mapping, account for index lag, and run negative tests before tuning performance.

Official references:

- [Couchbase Server SQL++ — Boolean Logic](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/booleanlogic.html): `TRUE`/`FALSE`/`NULL`/`MISSING` and `WHERE` evaluation.
- [Couchbase Server SQL++ — Comparison Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/comparisonops.html): `IS NULL`, `IS MISSING`, `IS VALUED`.
- [Couchbase Server SQL++ — Array Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/arrayfun.html).
- [Couchbase Server SQL++ — Collection Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/collectionops.html): `IN`, `ANY`, `EVERY`.
- [Couchbase Java SDK — Query with Parameters and Scan Consistency](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html).
- [Couchbase Java SDK — `QueryOptions` API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/query/QueryOptions.html).
- [Spring Data Couchbase — Object Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/object-mapping.html).
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase — Repository `@Query`](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
- [Couchbase Server — Indexing Overview](https://docs.couchbase.com/server/current/indexes/indexing-overview.html).
