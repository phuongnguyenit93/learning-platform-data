# Nested Fields, Value Sets, and Optional Conditions in Spring Data Couchbase

## 1. The Problem: One Search API, Multiple JSON Structures

An order search screen often supports combining very different kinds of filters:

- **Nested field:** find orders with `shipping.postal_code = "700000"`.
- **Value set:** return only orders whose `status` is in `["PAID", "SHIPPED"]`.
- **Array of primitives:** orders containing the `"priority"` tag in the `tags` array.
- **Array of objects:** orders containing *at least one* line item with SKU `"SKU-42"` and a minimum quantity of 2.
- **Optional conditions:** omitted fields do not participate in the query, while the `tenantId` scope remains mandatory.

In the **Dynamic Queries** chapter of **SPRING_DATA_COUCHBASE**, we translate these requirements into structured, semantically accurate, and optimizable queries. This is part of building a Couchbase data access layer with Spring Data using **document mapping**, repositories, `CouchbaseTemplate`, and **SQL++**; considerations around bucket/scope/collection, indexes, TTL, CAS, transactions, and reactive APIs are addressed where relevant to filtering.

**After this lesson, you will be able to:**

1. Distinguish a **nested JSON object** from a **JSON array** and choose the proper query construct.
2. Understand the differences between `IN` on a scalar field, checking membership in a primitive array, and `ANY ... SATISFIES` on an array of objects.
3. Design clear contracts for `null`, empty strings, empty sets, `NULL`, and `MISSING`.
4. Build safe dynamic queries using pre-authored SQL++ fragments, named parameters, condition grouping, and result limits.
5. Verify correctness and select indexes, especially **array indexes**.

> **Version note:** Examples use Java 17+, modern Spring Data Couchbase (5.x/6.x), and Couchbase Java SDK 3.x. The SQL++ examples write out explicit stored JSON paths; for APIs that generate queries from entities, verify field-name mapping behavior in your target version.

## 2. Sample Data and Document Mapping

Suppose the `shop.sales.orders` collection contains:

```json
{
  "tenant_id": "store-01",
  "order_number": "SO-2026-0042",
  "status": "PAID",
  "created_at_ms": 1792992000000,
  "shipping": {
    "postal_code": "700000",
    "city": "Ho Chi Minh City"
  },
  "tags": ["priority", "mobile"],
  "line_items": [
    {"sku": "SKU-42", "quantity": 2, "unit_price": 150000},
    {"sku": "SKU-99", "quantity": 1, "unit_price": 80000}
  ]
}
```

This structure contains **three data shapes**:

| Stored Path | JSON Type | Meaning |
| --- | --- | --- |
| `status` | String | Scalar value, queried with `=` or `IN` |
| `shipping.postal_code` | String inside nested object | Accessed with dot notation |
| `tags` | Array of strings | Checks whether an element belongs to the array |
| `line_items` | Array of objects | Checks multiple conditions on *the same element* |
| `created_at_ms` | Number | Timestamp, compared using ranges |

One way to model the entity in Spring Data Couchbase:

```java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class OrderDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("order_number")
    private String orderNumber;

    private String status;

    @Field("created_at_ms")
    private Long createdAtMillis;

    @Field("shipping")
    private Shipping shippingAddress;

    private List<String> tags;

    @Field("line_items")
    private List<LineItem> lineItems;

    // Constructors, getters, and setters omitted.
}

class Shipping {
    @Field("postal_code")
    private String postalCode;

    private String city;
}

class LineItem {
    private String sku;
    private Integer quantity;

    @Field("unit_price")
    private Long unitPrice;
}
```

`@Field` bridges **Java property names** and **stored JSON keys**. For example, `shippingAddress.postalCode` in Java corresponds to `shipping.postal_code` in SQL++. Never assume a Java property name is a valid SQL++ path when writing manual queries. `@Id` represents the document key and can be accessed in SQL++ via `META(o).id`.

## 3. Nested Fields: Conditions on JSON Objects

For a JSON **object** like `shipping`, standard dot notation is used:

```sql
SELECT META(o).id AS documentId,
       o.order_number AS orderNumber,
       o.shipping.postal_code AS postalCode
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.shipping.postal_code = $postalCode;
```

`$tenantId` and `$postalCode` are query parameters. The field path `shipping.postal_code` is a known SQL++ identifier. If a document lacks the `shipping` object or lacks `postal_code`, evaluating that path typically produces `MISSING`; comparing it with a string will not evaluate to `TRUE` in `WHERE`.

### 3.1. Nested Objects vs. Arrays

```json
{"shipping": {"postal_code": "700000"}}
```

In this structure, `shipping.postal_code` accesses a single scalar value directly. However, if the JSON is:

```json
{"addresses": [{"postal_code": "700000"}, {"postal_code": "100000"}]}
```

then `addresses` is an **array of objects**. You cannot treat `addresses.postal_code` as checking "at least one matching address." You must use an array quantifier, such as:

```sql
WHERE ANY a IN o.addresses
      SATISFIES a.postal_code = $postalCode
      END
```

### 3.2. Missing Parent Object vs. Missing Child Field

```sql
-- Missing shipping object or missing postal_code key:
WHERE o.shipping.postal_code IS MISSING

-- postal_code key present with JSON null value:
WHERE o.shipping.postal_code IS NULL

-- Only orders whose postal code has a concrete value:
WHERE o.shipping.postal_code IS VALUED
```

If you need to distinguish a missing *parent object* from a missing *child attribute*, check `o.shipping IS MISSING` and `o.shipping.postal_code IS MISSING` as two separate conditions. `NULL`, `MISSING`, and an empty string are three distinct states.

## 4. Value Sets: Distinguishing `IN` from Array Membership

### 4.1. A Scalar Field Belonging to an Allowed Set

For example, accepting only orders whose status is PAID or SHIPPED:

```sql
WHERE o.status IN ["PAID", "SHIPPED"]
```

This checks whether **the left-hand scalar value is in the right-hand array**, which is semantically equivalent to:

```sql
WHERE o.status = "PAID" OR o.status = "SHIPPED"
```

When combined with a tenant condition, wrap the `OR` group in parentheses:

```sql
WHERE o.tenant_id = $tenantId
  AND (o.status = "PAID" OR o.status = "SHIPPED")
```

In Spring Data Couchbase `QueryCriteria`, a field without complex aliasing can be expressed as:

```java
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

Query query = Query.query(
        QueryCriteria.where("status").in("PAID", "SHIPPED"));
```

To add scope, date, and optional filters, continue chaining the appropriate criteria onto the query. For paths renamed via `@Field` or complex array predicates, inspect the actual SQL++ generated by the template API; Section 7 demonstrates explicit SQL++ via the SDK to guarantee nested paths and `ANY` conditions.

### 4.2. Finding a Value Inside a String Array

Given a document with `tags = ["priority", "mobile"]`, checking whether **the `tags` array contains `"priority"`** is different from checking whether "`status` belongs to a status set."

Two ways to express this:

```sql
-- Check whether an array contains a value.
WHERE ARRAY_CONTAINS(o.tags, $tag)

-- Quantifier expression, useful for array indexes or complex predicates.
WHERE ANY t IN o.tags SATISFIES t = $tag END
```

Here `$tag` is a **single string**, while `o.tags` is a **document array**. By contrast, in `status IN $statuses`, the right-hand side `$statuses` is an **input array** used to filter a scalar field. Confusing these two directions produces broken logic.

| Requirement | Expression | Meaning |
| --- | --- | --- |
| Order status is in selected statuses | `o.status IN $statuses` | **Scalar** belongs to input set |
| Order tags contain a requested label | `ARRAY_CONTAINS(o.tags, $tag)` | **Stored array** contains a value |
| A tag element matches a condition | `ANY t IN o.tags SATISFIES t = $tag END` | At least one matching element exists |
| At least one item matches both SKU and quantity | `ANY li IN o.line_items SATISFIES ... END` | Checks fields simultaneously on **the same item** |

### 4.3. Empty Input Sets Must Have a Clear Contract

Given `statuses=[]`, never assume the client meant "all statuses." Two common contracts are:

- **Omitted** `statuses` (`null` in the DTO): skip the status filter.
- **Empty array passed:** either reject with a validation error, or intentionally return an empty list. Choose one and document it in the API contract.

In the complete Java example at the end of this lesson, we choose to **reject an empty status set**. A non-empty list is validated element-by-element, bounded in size, and passed via the `$statuses` named parameter; values are never concatenated into a SQL++ string.

## 5. Arrays of Objects: Using `ANY ... SATISFIES`

Suppose an order has:

```json
{
  "line_items": [
    {"sku": "SKU-42", "quantity": 1},
    {"sku": "SKU-99", "quantity": 5}
  ]
}
```

Requirement: *find orders containing at least one SKU-42 line item with quantity 2 or greater*.

**Correct query:**

```sql
WHERE ANY li IN o.line_items
      SATISFIES li.sku = $sku AND li.quantity >= $minQuantity
      END
```

Both `sku` and `quantity` are checked **on the same variable `li`**, meaning the same array element. The sample document above **does not match**: the SKU-42 line has quantity=1, while the quantity=5 line has SKU-99.

**Potentially wrong business query:**

```sql
WHERE ANY li IN o.line_items SATISFIES li.sku = $sku END
  AND ANY li IN o.line_items SATISFIES li.quantity >= $minQuantity END
```

Two separate `ANY` expressions allow **two different elements** to satisfy each condition independently; the sample order would match even though no single line item has both the right SKU and sufficient quantity.

### 5.1. `ANY`, `EVERY`, `ANY AND EVERY`

| Expression | When It Evaluates to True | On Empty Array `[]` |
| --- | --- | --- |
| `ANY x IN arr SATISFIES P(x) END` | At least one element satisfies `P` | `FALSE` |
| `EVERY x IN arr SATISFIES P(x) END` | Every element satisfies `P` | `TRUE` |
| `ANY AND EVERY x IN arr SATISFIES P(x) END` | Array is non-empty and every element satisfies `P` | `FALSE` |

For example, to require that every line item has `quantity > 0` **and at least one line item exists**:

```sql
WHERE ANY AND EVERY li IN o.line_items
      SATISFIES li.quantity > 0
      END
```

Do not use `EVERY` alone if the business rule requires the array to be **non-empty**. When the array is `NULL` or `MISSING`, these expressions may evaluate to outcomes other than `TRUE`; do not conflate them with an empty array.

### 5.2. Deeply Nested Membership

If each `line_item` also contains a `discount_codes` array:

```sql
WHERE ANY li IN o.line_items
      SATISFIES li.sku = $sku
         AND ARRAY_CONTAINS(li.discount_codes, $code)
      END
```

This query guarantees that both the SKU and the discount code belong to **the same line item**. When nesting multiple levels deep, inspect the real JSON structure and measure query cost.

## 6. Designing Optional Conditions

Distinguish **API parameter state** from **JSON value state**:

| Situation | Interpretation Chosen in Example | Action |
| --- | --- | --- |
| `postalCode == null` | Caller did not request postal code filtering | Do not add a `WHERE` predicate |
| `postalCode == "  "` | Whitespace-only string treated as unfiltered | Do not add a condition |
| `statuses == null` | No status filter | Omit `IN` |
| `statuses.isEmpty()` | Invalid input under this lesson's contract | Return validation error |
| `minQuantity == 0` | Zero was passed, but business rule requires quantity >= 1 | Return error |
| JSON field is `null` | Key exists with `NULL` value | Use `IS NULL` when intentionally searching for it |
| JSON field does not exist | Key is `MISSING` | Use `IS MISSING` when intentionally searching for it |
| `tags == []` in document | Array is present with no elements | `ANY` finds no matching element |

**Rule:** when a filter is optional, check whether **the input parameter was validly supplied** before building a condition. Never write `field = NULL` to mean "ignore this filter."

### 6.1. Two Styles for Building Dynamic Queries

**Append conditions as needed:** only append an `AND ...` clause when the parameter is present. This is the approach used in the Java example in Section 7:

```sql
WHERE o.tenant_id = $tenantId
  AND o.status IN $statuses
  AND o.shipping.postal_code = $postalCode
```

If `postalCode` is absent, drop **the entire** last condition. The advantage is fewer redundant predicates, making the query easier to read and easier to index.

**A fixed query with toggleable predicates:**

```sql
WHERE o.tenant_id = $tenantId
  AND ($postalCode IS NULL OR o.shipping.postal_code = $postalCode)
```

This can be convenient for some APIs, but you must account for `NULL` semantics and inspect whether the `OR` branch degrades index optimization. With many optional filters, fixed queries quickly become hard to optimize and blur the distinction between "no filter" and "find JSON `NULL`."

### 6.2. Mandatory Conditions Must Stay Outside Optional Groups

```sql
-- Correct: tenant covers both branches.
WHERE o.tenant_id = $tenantId
  AND (
      o.status IN $statuses
      OR ANY t IN o.tags SATISFIES t = $tag END
  )
```

If `o.tenant_id = $tenantId` were placed inside only one `OR` branch, documents from other tenants could match the other branch. Whenever an API supports optional `AND`/`OR` combinations, always build an outer group of **mandatory authorization conditions**.

## 7. Complete Example: Building Optional Filters with Parameterized SQL++

We use Spring Data Couchbase for routine entity saves and reads; for **array conditions using the `ANY` quantifier and multiple `@Field` aliases**, the example below uses the Couchbase Java SDK so we explicitly control JSON paths and parenthesization. SDK results are `JsonObject` instances and do not automatically pass through Spring Data's entity converter.

### 7.1. Filter DTO

```java
import java.util.Set;

// Java 17+
public record OrderFilter(
        String postalCode,
        Set<String> statuses,
        String tag,
        String sku,
        Integer minItemQuantity,
        Long createdFromInclusive,
        Long createdBeforeExclusive
) {}
```

Under this contract:

- `postalCode`, `tag`, and `sku` may be absent.
- `statuses` is a set of **allowed** statuses, not raw SQL++ strings.
- `minItemQuantity` may accompany `sku` or stand alone: when standing alone, it matches "at least one line item with quantity >= N."
- `createdFromInclusive` and `createdBeforeExclusive` are epoch milliseconds, forming **[from, before)**.
- `tenantId` is **excluded from the DTO** because it must come from the authenticated context.

### 7.2. Query-Building Service

```java
import java.util.List;
import java.util.Objects;
import java.util.Set;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;

public final class DynamicOrderSearch {
    private static final Set<String> ALLOWED_STATUSES =
            Set.of("NEW", "PAID", "SHIPPED", "CANCELLED");

    private final Cluster cluster;

    public DynamicOrderSearch(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<JsonObject> search(
            String trustedTenantId, OrderFilter filter, int limit) {

        Objects.requireNonNull(filter, "filter");

        if (!hasText(trustedTenantId)) {
            throw new IllegalArgumentException("Missing authenticated tenant");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be in [1, 100]");
        }
        if (filter.createdFromInclusive() != null
                && filter.createdBeforeExclusive() != null
                && filter.createdFromInclusive()
                        >= filter.createdBeforeExclusive()) {
            throw new IllegalArgumentException("Invalid time range");
        }

        StringBuilder sql = new StringBuilder("""
            SELECT META(o).id AS documentId,
                   o.order_number AS orderNumber,
                   o.status, o.shipping, o.tags, o.line_items
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.tenant_id = $tenantId
            """);

        JsonObject params = JsonObject.create()
                .put("tenantId", trustedTenantId)
                .put("limit", limit);

        // Scalar status belongs to the input status list.
        if (filter.statuses() != null) {
            if (filter.statuses().isEmpty()
                    || filter.statuses().size() > ALLOWED_STATUSES.size()) {
                throw new IllegalArgumentException("Invalid status set");
            }
            JsonArray allowed = JsonArray.create();
            for (String status : filter.statuses()) {
                if (status == null || !ALLOWED_STATUSES.contains(status)) {
                    throw new IllegalArgumentException("Invalid status");
                }
                allowed.add(status);
            }
            sql.append(" AND o.status IN $statuses");
            params.put("statuses", allowed);
        }

        // Nested object field.
        if (hasText(filter.postalCode())) {
            sql.append(" AND o.shipping.postal_code = $postalCode");
            params.put("postalCode", filter.postalCode().trim());
        }

        // String array: at least one tag equals the target value.
        if (hasText(filter.tag())) {
            sql.append(
                    " AND ANY t IN o.tags SATISFIES t = $tag END");
            params.put("tag", filter.tag().trim());
        }

        // Object array: SKU and quantity evaluated on the same line_item.
        if (hasText(filter.sku()) || filter.minItemQuantity() != null) {
            StringBuilder itemCondition = new StringBuilder();

            if (hasText(filter.sku())) {
                itemCondition.append("li.sku = $sku");
                params.put("sku", filter.sku().trim());
            }

            if (filter.minItemQuantity() != null) {
                if (filter.minItemQuantity() < 1) {
                    throw new IllegalArgumentException("minItemQuantity must be >= 1");
                }
                if (itemCondition.length() > 0) {
                    itemCondition.append(" AND ");
                }
                itemCondition.append("li.quantity >= $minQuantity");
                params.put("minQuantity", filter.minItemQuantity());
            }

            sql.append(" AND ANY li IN o.line_items SATISFIES ")
                    .append(itemCondition)
                    .append(" END");
        }

        if (filter.createdFromInclusive() != null) {
            sql.append(" AND o.created_at_ms >= $createdFrom");
            params.put("createdFrom", filter.createdFromInclusive());
        }
        if (filter.createdBeforeExclusive() != null) {
            sql.append(" AND o.created_at_ms < $createdBefore");
            params.put("createdBefore", filter.createdBeforeExclusive());
        }

        // Sort field names are fixed in code.
        sql.append(" ORDER BY o.created_at_ms DESC, META(o).id DESC");
        sql.append(" LIMIT $limit");

        return cluster.query(
                sql.toString(),
                QueryOptions.queryOptions().parameters(params)
        ).rowsAsObject();
    }

    private static boolean hasText(String text) {
        return text != null && !text.isBlank();
    }
}
```

**Design decisions in this example:**

1. `WHERE o.tenant_id = $tenantId` is always present, even when all optional filters are empty. `tenantId` comes solely from a trusted context.
2. Appended SQL++ clauses are **developer-authored string constants**. Values for `sku`, `tag`, statuses, and timestamps are bound as named parameters.
3. The status list is validated before being added to `JsonArray`. Input `statuses=[]` is rejected; `statuses=null` means unfiltered.
4. `ANY li ... SATISFIES` is added **at most once** whenever SKU or quantity is supplied, ensuring both conditions evaluate on the same element.
5. `LIMIT` caps results at 100 and `META(o).id` provides a deterministic tie-breaker. For multi-page navigation, add `OFFSET` or design a cursor; verify ordering stability and cost.
6. Because the example uses the SDK directly, map rows to DTOs if your API expects a custom Java type. For CRUD operations by document key, repositories or `CouchbaseTemplate` remain the right fit.

### 7.3. Generated SQL++ Statement

Suppose the service is called with `statuses = {"PAID", "SHIPPED"}`, `postalCode = "700000"`, `tag = "priority"`, `sku = "SKU-42"`, and `minItemQuantity = 2`. The constructed query logic is:

```sql
SELECT META(o).id AS documentId,
       o.order_number AS orderNumber,
       o.status, o.shipping, o.tags, o.line_items
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.status IN $statuses
  AND o.shipping.postal_code = $postalCode
  AND ANY t IN o.tags SATISFIES t = $tag END
  AND ANY li IN o.line_items
      SATISFIES li.sku = $sku AND li.quantity >= $minQuantity
      END
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT $limit;
```

To verify both parenthesization and actual parameter binding, test with documents containing the same SKU across multiple lines and documents from at least two tenants. Search results depend not only on `WHERE`; SQL++ indexes, document state, and query scan consistency also govern what data is observed.

## 8. Indexes for Nested Fields and Arrays

Secondary indexes must specify **stored JSON field names**, not Java property names from a DTO:

```sql
-- When frequently filtering by tenant + status + time.
CREATE INDEX ix_orders_tenant_status_created
ON `shop`.`sales`.`orders`(
    tenant_id, status, created_at_ms
);

-- When frequently filtering by tenant + postal code + time.
CREATE INDEX ix_orders_tenant_postal_created
ON `shop`.`sales`.`orders`(
    tenant_id, shipping.postal_code, created_at_ms
);
```

For `ANY` over arrays, consider an **array index** when queries are frequent enough and dataset size is large:

```sql
-- Index elements of the tags array.
CREATE INDEX ix_orders_tenant_tags
ON `shop`.`sales`.`orders`(
    tenant_id,
    DISTINCT ARRAY t FOR t IN tags END
);

-- Index SKUs from each object in the line_items array.
CREATE INDEX ix_orders_tenant_item_sku
ON `shop`.`sales`.`orders`(
    tenant_id,
    DISTINCT ARRAY li.sku FOR li IN line_items END
);
```

These are **initial design examples**; they do not guarantee that the combined query in Section 7 will be maximally indexed. `ANY` expressions in `WHERE` must align with the array index definition; when adding `quantity` to the element predicate, you may need a different index or an expression tailored to the query.

Check the execution plan with:

```sql
EXPLAIN SELECT META(o).id
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = "store-01"
  AND ANY li IN o.line_items
      SATISFIES li.sku = "SKU-42"
      END;
```

Inspect the selected index, number of documents/index entries scanned, array index usage, Fetch, and Sort. Test common combinations individually: tenant only, tenant + status, tenant + postal code, tenant + tag, tenant + SKU, and all combined. An index that performs well for one branch may not be optimal when all filters are active.

Indexes incur storage and mutation costs; avoid blindly creating indexes for every combination. Document TTL can cause items to vanish between consecutive searches, and recent mutations may not yet appear in SQL++ indexes under the default scan consistency. For read-your-own-writes flows, evaluate an appropriate scan consistency level and its latency trade-off.

## 9. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using `shipping.postalCode` when documents store `shipping.postal_code` | SQL++ reads JSON keys, not Java names | Verify `@Field`, real JSON, and SQL++ paths |
| Using `line_items.sku = $sku` like a scalar | `line_items` is an array of objects | Use `ANY li IN ... SATISFIES ... END` |
| Using two separate `ANY` clauses for SKU and quantity | The two conditions can match two different items | Put both comparisons inside **one** `SATISFIES` |
| Confusing `o.status IN $statuses` with searching `$tag` in `o.tags` | Opposite membership directions | Distinguish scalars vs. arrays in the data contract |
| Treating `null`, empty string, and `[]` identically | Alters API semantics | Specify handling for each state explicitly |
| Dropping `tenant_id` when all optional filters are empty | Can expose results across tenants | Keep tenant at the mandatory predicate level |
| Concatenating request field names or values into SQL++ | Allows arbitrary identifiers and injection risk | Allowlist identifiers, bind all values |
| Using `EVERY` to require a non-empty array | `EVERY` on an empty array evaluates to `TRUE` | Choose `ANY AND EVERY` when business logic requires it |
| Creating indexes on Java property names | Index may not match stored JSON | Use actual stored paths and `EXPLAIN` |
| Deep pages with large `OFFSET` | High cost and shifting results between reads | Cap page size, use deterministic ordering, consider cursors |

## 10. Essential Integration Tests

To catch array-filtering and optional-condition bugs, seed real documents in Couchbase containing at least:

| Order | Tenant | Status | Postal | Tags | Line Items | Test Case |
| --- | --- | --- | --- | --- | --- | --- |
| A | store-01 | PAID | 700000 | `["priority"]` | `[{SKU-42, 2}]` | Matches all filters |
| B | store-01 | PAID | 700000 | `["priority"]` | `[{SKU-42, 1}, {SKU-99, 5}]` | Fails **same-item** check for SKU-42, minQty=2 |
| C | store-01 | NEW | 700000 | `[]` | `[]` | Fails tag/SKU filters |
| D | store-01 | SHIPPED | *missing* | `["priority"]` | `[{SKU-42, 3}]` | Fails postal filter |
| E | store-02 | PAID | 700000 | `["priority"]` | `[{SKU-42, 4}]` | Must not appear due to wrong tenant |

Test cases should cover:

1. **No optional filters:** returns only orders in the current tenant, still bounded by `LIMIT`.
2. **Each individual filter:** postal code, statuses, tag, SKU, minQuantity, and time range; verify exact matched documents.
3. **Combined filters:** only documents satisfying all `AND` branches are returned.
4. **Same-element match:** document B is excluded for `SKU-42` and `minQty=2` even though another line has a higher quantity.
5. **Time boundaries:** `createdFromInclusive` is included at exact equality; `createdBeforeExclusive` is excluded at exact equality.
6. **Invalid inputs:** `statuses=[]`, disallowed status, `minItemQuantity=0`, inverted time range, `limit>100`.
7. **Multi-state JSON:** `MISSING`, `NULL`, `[]`, and nested objects missing child fields.
8. **Tenant isolation:** document E never appears even when every other filter matches.
9. **Indexes and pagination:** run `EXPLAIN`, measure latency on representative data, and verify deterministic ordering.

A note on `count`: a counting query must use **the exact same filters** as the data query, without the page's `LIMIT`/`OFFSET`. If data is updated or TTL expires between the two queries, `count` and the item list may reflect slightly different points in time; if business rules require a consistent snapshot, design an appropriate solution rather than assuming two independent queries form a single transaction.

## 11. Practice Exercises

**Exercise 1 — Choosing operators.** Write SQL++ for three requirements:

- `status` must be in `["PAID", "SHIPPED"]`.
- `tags` must contain `"mobile"`.
- A line in `line_items` must have SKU `"SKU-42"` and `quantity >= 2`.

**Reference answer:**

```sql
WHERE o.status IN ["PAID", "SHIPPED"]
  AND ANY t IN o.tags SATISFIES t = "mobile" END
  AND ANY li IN o.line_items
      SATISFIES li.sku = "SKU-42" AND li.quantity >= 2
      END
```

**Exercise 2 — Catching item mismatch.** Given `line_items = [{sku:"A", quantity:1}, {sku:"B", quantity:9}]`, explain why two independent `ANY` expressions would wrongly match a request for SKU A with quantity >= 5, and fix it using a single `ANY`.

**Exercise 3 — Input contract.** Analyze `statuses=null`, `statuses=[]`, `statuses=["PAID"]`, `tag=" "`, and `minItemQuantity=0`. Identify which skip the filter, which are valid, and which should return an error under the example contract.

**Exercise 4 — "Every element" query.** Write a query that returns only orders with a **non-empty** `line_items` array where every element has `quantity > 0`. Explain why `EVERY` alone is incorrect.

## 12. Key Takeaways and References

**Nested fields** are read via JSON dot paths; **`IN`** checks whether a scalar value belongs to a set; **`ANY`** checks elements of an array; and conditions on the same element must reside in **the same `SATISFIES`** clause. For optional filters, every input state requires clear semantics before building SQL++. Mandatory authorization conditions must always be present, and all values must be bound as parameters.

Documentation references:

- [Spring Data Couchbase — Object Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/object-mapping.html).
- [Spring Data Couchbase — QueryCriteria API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/QueryCriteria.html).
- [Spring Data Couchbase — Template API](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Couchbase SQL++ — Collection Operators (IN, ANY, EVERY)](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/collectionops.html).
- [Couchbase SQL++ — Array Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/arrayfun.html).
- [Couchbase Server — Indexing Arrays](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing-arrays.html).
- [Couchbase Java SDK — Query Operations](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html).
