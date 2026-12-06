# Building Filters with Typed Expressions and Data Parameters

## 1. Why Do We Need Typed Filters Instead of Concatenating Query Strings?

A Java order-search API typically receives `tenantId` from the authenticated session, `status`, a date range, a minimum total amount, a customer ID, and a list of SKUs. MongoDB allows expressing filters as BSON documents, for example:

~~~javascript
db.orders.find({
  tenantId: "TENANT-A",
  status: "PAID",
  totalMinor: { $gte: NumberLong("200000") },
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt:  ISODate("2026-12-01T00:00:00Z")
  }
});
~~~

The critical point is that **`totalMinor` must be compared against a number**, `createdAt` must be compared against a BSON Date, and `tenantId` must be a mandatory condition decided by the server. If the application turns every input value into a manually concatenated JSON string, queries easily suffer from wrong types, wrong comparisons, escaping bugs, or even allowing the caller to control operators that the API does not permit.

In the **MongoDB Queries** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we learn how Java applications access document, key-value, wide-column, and graph NoSQL stores, focusing on driver selection, read/write design, indexing, consistency, transactions, scaling, and error handling across MongoDB, Redis, Cassandra, and Neo4j. This lesson focuses on **MongoDB query filters** built with the BSON/`Filters` API of the MongoDB Java Driver; other stores do not implicitly use the same syntax or data types.

After completing this lesson, you will be able to:

1. Express `eq`, `gte`, `lt`, `in`, `and`, `or`, `exists`, and `elemMatch` conditions using **BSON filter builders**.
2. Convert Java request types accurately into `ObjectId`, `Date`, `Long`, `Decimal128`, `UUID`, and bounded lists.
3. Build dynamic filters from validated DTOs **without letting clients send raw MongoDB operator documents**.
4. Query nested fields, arrays, nulls, and missing fields without altering business semantics.
5. Combine filters with tenant authorization, indexes, projections, sorting, keyset pagination, timeouts, and safe logging.
6. Test query semantics against realistic data, especially at type boundaries and under concurrency cases.

> **Principle:** Input values are **data**, not query syntax. Field names and operators are chosen from an application-controlled list; values must be validated and converted to the proper BSON types before calling the driver.

## 2. Three Separate Layers: Input → Filter Expression → Execution

~~~mermaid
flowchart TD
    C["HTTP / message: untrusted data"]
    D["DTO with fixed fields, parse/validate"]
    A["Authentication + authorization\nobtain trusted tenantId"]
    T["Type conversion: ObjectId, Instant → Date,\nLong, Enum, bounded list"]
    B["Java Filters builder → Bson\nfields/operators fixed in code"]
    Q["MongoCollection.find(Bson)\n+ sort/projection/limit"]
    I["MongoDB query planner + indexes"]
    R["Document/POJO mapping + response"]
    C --> D --> T --> B --> Q --> I --> R
    A --> B
~~~

Distinguish clearly:

- **Validation:** `status` can only be one of `PENDING/PAID/CANCELLED`, `limit` and the time range are bounded; `tenantId` is obtained from the authentication context.
- **Filter expression:** Java creates a `Bson` object using `Filters.eq`, `Filters.and`, `Filters.gte`, etc. For the passed values, the driver performs BSON encoding.
- **Execution:** `MongoCollection.find(filter)` sends the expression to MongoDB; the query planner decides which index to use. A properly typed filter does not automatically guarantee a fast query or that the caller is authorized.

Avoid string-concatenation code such as:

~~~java
// Do not concatenate raw strings from the request into a query.
String json = "{status: '" + statusFromRequest
        + "', tenantId: '" + tenantIdFromRequest + "'}";
// collection.find(Document.parse(json)); // Avoid this approach.
~~~

In this example, data is concatenated into **syntax**. Beyond structural injection risks, `status` and `tenantId` are also not validated from a trusted source. BSON builders separate data types from expressions, but they **do not replace field/operator allowlisting and authorization**.

## 3. BSON Filter Shape and Common Comparison Operators

### 3.1. A Filter Is a Document of Operators, Not a SQL String

`mongosh` expressions:

~~~javascript
// Exact match for a single status.
{ status: "PAID" }

// Total amount greater than or equal to a threshold.
{ totalMinor: { $gte: NumberLong("200000") } }

// Satisfies multiple conditions together; MongoDB treats distinct fields as AND.
{
  tenantId: "TENANT-A",
  status: "PAID",
  totalMinor: { $gte: NumberLong("200000") }
}

// OR of two statuses.
{ $or: [{ status: "PAID" }, { status: "CANCELLED" }] }
~~~

Basic operators:

| Condition | `mongosh` | Java `Filters` | Notes |
|---|---|---|---|
| Equals | `{status:"PAID"}` | `eq("status","PAID")` | Field name in source code, typed value |
| Not equals | `{status:{$ne:"PAID"}}` | `ne("status","PAID")` | `$ne` also matches missing fields in common cases |
| Greater than | `{$gt:100}` | `gt("totalMinor",100L)` | Use the right unit/numeric type |
| Greater than or equal | `{$gte:100}` | `gte("totalMinor",100L)` | Do not confuse `gt` and `gte` at boundaries |
| Less than | `{$lt:100}` | `lt("totalMinor",100L)` | Very useful for half-open time intervals |
| Less than or equal | `{$lte:100}` | `lte("totalMinor",100L)` | Can cause boundary duplicates during batching |
| In set | `{$in:["PAID","CANCELLED"]}` | `in("status",values)` | Bound the number of elements |
| Not in set | `{$nin:[...]}` | `nin("status",values)` | May match documents missing the field |
| All conditions | `{$and:[...]}` | `and(filters)` | Used when combining dynamically |
| Any of several | `{$or:[...]}` | `or(filters)` | Group logic clearly |
| Field exists | `{$exists:true}` | `exists("field",true)` | Does not mean the field is non-`null` |
| Array element | `{$elemMatch:{...}}` | `elemMatch("items",filter)` | Forces multiple conditions to match the same element |

The MongoDB Java Sync Driver creates `Bson` without hand-writing JSON:

~~~java
import org.bson.conversions.Bson;
import java.util.Date;

import static com.mongodb.client.model.Filters.*;

Bson filter = and(
        eq("tenantId", "TENANT-A"),
        eq("status", "PAID"),
        gte("totalMinor", 200_000L),
        gte("createdAt", Date.from(
                java.time.Instant.parse("2026-11-01T00:00:00Z"))),
        lt("createdAt", Date.from(
                java.time.Instant.parse("2026-12-01T00:00:00Z")))
);
~~~

Operators can be combined into a single `Bson` object. Do not simulate SQL `?` placeholders in JSON strings; with the MongoDB Java driver, **passing values through builders/codecs** is the application-level equivalent of parameterized queries.

### 3.2. AND/OR Must Preserve Proper Logical Grouping

The requirement "orders belonging to tenant A, and status is PAID **or** CANCELLED" is:

~~~javascript
{
  tenantId: "TENANT-A",
  $or: [
    { status: "PAID" },
    { status: "CANCELLED" }
  ]
}
~~~

Java:

~~~java
Bson filter = and(
        eq("tenantId", authenticatedTenantId),
        or(eq("status", "PAID"), eq("status", "CANCELLED"))
);
~~~

Do **not** write:

~~~javascript
{
  $or: [
    { tenantId: "TENANT-A", status: "PAID" },
    { status: "CANCELLED" }
  ]
}
~~~

The second branch lacks a tenant constraint and could allow reading `CANCELLED` orders belonging to other tenants. Place the tenant condition **outside the entire `or`** according to the intended logical structure, not merely inside one branch.

## 4. Typed BSON Values: ObjectId, Strings, Numbers, and Time

### 4.1. ObjectId Is Not a 24-Character String

A collection stores `_id` as a BSON ObjectId:

~~~javascript
{ _id: ObjectId("6749d7a1234567890abcde01"), status: "PAID" }
~~~

The two filters below **do not have the same type**:

~~~java
import org.bson.types.ObjectId;

// Correct if _id in the collection is ObjectId:
Bson byObjectId = eq("_id",
        new ObjectId("6749d7a1234567890abcde01"));

// Does not match BSON ObjectId because Java String is encoded as BSON String:
Bson byText = eq("_id", "6749d7a1234567890abcde01");
~~~

At the API boundary, check `ObjectId.isValid(idText)` before parsing; a valid parse only proves format, not that the document exists or that the caller has read permission. If the collection uses `UUID` or `String` for `_id`, use that exact type—do not blindly convert every ID to `ObjectId`.

### 4.2. Integers, Currency, and Decimal128

~~~java
import org.bson.types.Decimal128;
import java.math.BigDecimal;

Bson quantityFilter = gte("quantity", 3);
Bson totalInMinorUnits = gte("totalMinor", 200_000L);
Bson exactDecimal = gte("unitPrice",
        new Decimal128(new BigDecimal("125.50")));
~~~

`3` in Java is an `int` and `200_000L` is a `long`. BSON has distinct numeric types; MongoDB has numeric comparison rules across certain numeric types, yet **Java reading/mapping and stored data still need consistency**. Do not inadvertently turn exact monetary amounts into `double`. With `Decimal128`, check scale, precision, edge cases, and representability against the contract.

Monetary thresholds should be expressed in the same unit as the stored data: `totalMinor >= 200_000L` is only valid if `totalMinor` is actually an **integer in the specified minor unit**, not the string `"200000"`.

### 4.3. Half-Open Time Intervals: `[from, to)`

In reporting applications, filtering for "the entire month of November UTC" should use:

~~~javascript
db.orders.find({
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt:  ISODate("2026-12-01T00:00:00Z")
  }
});
~~~

Java:

~~~java
import java.time.Instant;
import java.util.Date;

Instant from = Instant.parse("2026-11-01T00:00:00Z");
Instant to = Instant.parse("2026-12-01T00:00:00Z");
if (!from.isBefore(to)) {
    throw new IllegalArgumentException("invalid time range");
}
Bson timeRange = and(
        gte("createdAt", Date.from(from)),
        lt("createdAt", Date.from(to))
);
~~~

BSON Date stores an absolute point in time with **millisecond** precision. If `Instant` carries nanoseconds, conversion/precision rules must be defined before filtering at boundaries. Do not compare a BSON Date with an ISO-8601 string just because the string looks like a timestamp.

If the API accepts a local date like `2026-11-29`, the **business timezone** must be determined before converting to `Instant`; "midnight UTC" differs from "midnight in Vietnam". Do not arbitrarily apply UTC when users expect local calendar days.

### 4.4. UUID, Null, and Lists

For UUIDs stored as BSON Binary, the Java codec/`UuidRepresentation` must match the stored data. A UUID represented in REST as a String is not automatically equivalent to a BSON String. If legacy data uses a legacy representation, do not change the codec without a migration.

For lists of values, Java `Filters.in("status", statuses)` encodes elements according to their types rather than turning them into a comma-separated string. Place an upper bound on element count to prevent overly large `$in` filters from straining the query planner, memory, and bandwidth.

## 5. A Safe Dynamic Filter from a Java DTO

### 5.1. Search Contract

Suppose an order search endpoint accepts these parameters:

~~~http
GET /orders?status=PAID&customerId=C-19&from=2026-11-01T00:00:00Z&to=2026-12-01T00:00:00Z&minTotalMinor=200000
~~~

Do **not** accept `tenantId` in a query parameter to decide permissions: the service obtains the tenant from authentication details. Allowed fields are `status`, `customerId`, `from`, `to`, `minTotalMinor`, and a list of SKUs (if present). In a real API, query string size, individual value lengths, and list counts should be bounded right at the HTTP layer.

A simple design in Java 17:

~~~java
import java.time.Instant;
import java.util.List;

// DTO decoded by the HTTP layer; any optional field may be null.
record OrderSearchRequest(
        String status,
        String customerId,
        Instant from,
        Instant to,
        Long minTotalMinor,
        List<String> skus
) {}
~~~

Even when using records or Bean Validation, cross-field relationships must still be checked: `from < to`, bounded time window, and allowing only published statuses.

### 5.2. Filter Built with `List<Bson>`

~~~java
import org.bson.conversions.Bson;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Filters.in;
import static com.mongodb.client.model.Filters.lt;

public final class OrderQueryFactory {
    private static final Set<String> ALLOWED_STATUS =
            Set.of("PENDING", "PAID", "CANCELLED");
    private static final Pattern ID_PATTERN =
            Pattern.compile("[A-Z0-9-]{1,40}");

    private OrderQueryFactory() {}

    public static Bson build(
            String authenticatedTenantId,
            OrderSearchRequest input
    ) {
        if (input == null || authenticatedTenantId == null
                || !ID_PATTERN.matcher(authenticatedTenantId).matches()) {
            throw new IllegalArgumentException("invalid search context");
        }

        List<Bson> filters = new ArrayList<>();
        // Mandatory condition across the ENTIRE expression.
        filters.add(eq("tenantId", authenticatedTenantId));

        if (input.status() != null) {
            if (!ALLOWED_STATUS.contains(input.status())) {
                throw new IllegalArgumentException("invalid status");
            }
            filters.add(eq("status", input.status()));
        }

        if (input.customerId() != null) {
            if (!ID_PATTERN.matcher(input.customerId()).matches()) {
                throw new IllegalArgumentException("invalid customerId");
            }
            filters.add(eq("customerId", input.customerId()));
        }

        if (input.from() != null && input.to() != null) {
            if (!input.from().isBefore(input.to())
                    || Duration.between(input.from(), input.to())
                            .compareTo(Duration.ofDays(366)) > 0) {
                throw new IllegalArgumentException("invalid date window");
            }
        }
        if (input.from() != null) {
            filters.add(gte("createdAt", Date.from(input.from())));
        }
        if (input.to() != null) {
            filters.add(lt("createdAt", Date.from(input.to())));
        }

        if (input.minTotalMinor() != null) {
            if (input.minTotalMinor() < 0) {
                throw new IllegalArgumentException("invalid minTotalMinor");
            }
            filters.add(gte("totalMinor", input.minTotalMinor()));
        }

        if (input.skus() != null && !input.skus().isEmpty()) {
            if (input.skus().size() > 20
                    || input.skus().stream().anyMatch(
                            s -> s == null
                                    || !ID_PATTERN.matcher(s).matches())) {
                throw new IllegalArgumentException("invalid sku list");
            }
            filters.add(in("items.sku", List.copyOf(input.skus())));
        }

        return and(filters);
    }
}
~~~

Explanation of each choice:

- `tenantId` is a **trusted parameter from the authentication context**, not a user-chosen field. This condition always appears before calling the database.
- The list of fields and operators is **fixed in code**; `input.status()` is encoded as a BSON String value and cannot turn itself into `$ne`.
- `status` is a finite set of values. If an `OR` expression over multiple statuses is needed, validate each value and then use `in("status", statuses)` with a size bound.
- `Date.from(Instant)` produces the appropriate BSON Date via the codec; `Long` produces an integer value, not a string.
- `skus` is capped at 20 elements and each code is validated; `in("items.sku", skus)` matches documents containing at least one item whose SKU belongs to the set. It **does not force the same item to satisfy other conditions** if those conditions filter other array paths—see Section 7.
- When no optional filters are supplied, the expression still includes `tenantId`, avoiding accidental full-collection queries.

This is illustrative code for an already-parsed DTO. In a real application, you also need to control **one-sided windows** (`from` provided without `to`), overall request size, cursor limits, customer/role permissions, and the concrete schema. Validating `tenantId` with regex adds a format check, **it does not create trustworthiness on its own** if the source is still a client-supplied value.

### 5.3. Calling the Repository with Projection, Sort, and Limit

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Projections.excludeId;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;
import static com.mongodb.client.model.Sorts.descending;

public final class OrderSearchRepository {
    private final MongoCollection<Document> orders;

    public OrderSearchRepository(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public List<Document> search(
            String authenticatedTenantId,
            OrderSearchRequest request
    ) {
        Bson filter = OrderQueryFactory.build(
                authenticatedTenantId, request);

        List<Document> page = new ArrayList<>();
        try (MongoCursor<Document> cursor = orders.find(filter)
                .projection(fields(
                        include("orderNumber", "status", "totalMinor",
                                "createdAt"),
                        excludeId()))
                .sort(descending("createdAt", "_id"))
                .limit(50)
                .maxTime(2, TimeUnit.SECONDS)
                .iterator()) {
            while (cursor.hasNext()) {
                page.add(cursor.next());
            }
        }
        return page;
    }
}
~~~

Returning only the needed fields reduces data transfer and reduces information exposure, but projection **does not replace authorization**. `excludeId()` is only appropriate when the response does not need `_id` as a cursor; if the application paginates by `_id`, it must retain it internally to build the next-page token, even if raw IDs are not necessarily exposed to the client.

`limit(50)` bounds the number of documents returned, not the guarantee that the server scans at most 50 records. Indexes and query plans are still needed; `maxTime` is a database-side deadline for supported operations, not a guarantee that the entire HTTP request finishes within 2 seconds, and separate network/request timeouts must be configured.

## 6. Null, Missing Fields, and Inequality Comparisons

### 6.1. `eq("paidAt", null)` Can Match Two Cases

In MongoDB, the query:

~~~javascript
db.orders.find({ paidAt: null });
~~~

typically matches **documents with `paidAt: null`** and documents **without the `paidAt` field**. If the contract distinguishes "never had the field" from "field present but null", additional conditions must be expressed:

~~~javascript
// Field exists, whether its value is null or non-null.
db.orders.find({ paidAt: { $exists: true } });

// Field does not exist at all.
db.orders.find({ paidAt: { $exists: false } });

// Field is explicitly stored with BSON Null type.
db.orders.find({ paidAt: { $type: 10 } });
~~~

Java:

~~~java
import org.bson.BsonType;

Bson missing = exists("paidAt", false);
Bson present = exists("paidAt", true);
Bson explicitNull = type("paidAt", BsonType.NULL);
~~~

Standardizing the schema so every order always has `paidAt` and only allows null or Date makes queries and UIs easier to reason about. Conversely, legacy data often has missing fields; a clear migration or mapping policy is needed.

### 6.2. `$ne` and `$nin` Can Match Missing Fields

~~~javascript
// May include documents without status.
{ status: { $ne: "PAID" } }

// Taking only statuses in a defined set is clearer:
{ status: { $in: ["PENDING", "CANCELLED"] } }
~~~

"Not PAID" is not always equivalent to "currently PENDING or CANCELLED" if there is data with missing status, null, or legacy schemas. Depending on business rules, add `exists/type` or use a validated enum set. Do not use negation as a way to skip validation.

## 7. Embedded Documents and Arrays: Understand Per-Element Semantics

### 7.1. Nested Field Path Filters

Suppose a document has:

~~~javascript
{
  tenantId: "TENANT-A",
  shipping: {
    address: { city: "Đà Nẵng", countryCode: "VN" }
  }
}
~~~

Query:

~~~javascript
{ "shipping.address.countryCode": "VN" }
~~~

Java:

~~~java
Bson sameCountry = eq("shipping.address.countryCode", "VN");
~~~

The path `shipping.address.countryCode` must be selected by code; never accept a raw field path string from the request without an allowlist. With nested arrays and heterogeneous types, test against real data because differing representations can alter results.

### 7.2. Two Conditions on an Array Can Match Two Different Elements

Consider an order:

~~~javascript
{
  items: [
    { sku: "BOOK-01", quantity: 1 },
    { sku: "PEN-02",  quantity: 9 }
  ]
}
~~~

The query:

~~~javascript
{
  "items.sku": "BOOK-01",
  "items.quantity": { $gte: 5 }
}
~~~

can return this document because `BOOK-01` matches **the first element**, while `quantity >= 5` matches **the second element**. If the requirement is "has an item that is both BOOK-01 and has quantity >= 5", **`$elemMatch`** must be used:

~~~javascript
{
  items: {
    $elemMatch: {
      sku: "BOOK-01",
      quantity: { $gte: 5 }
    }
  }
}
~~~

Java:

~~~java
Bson sameItem = elemMatch("items", and(
        eq("sku", "BOOK-01"),
        gte("quantity", 5)
));
~~~

Do not write a filter with multiple dotted paths on the same array assuming they will always match **the same element**. This is a logic bug that easily slips past tests if test data only has one item per order.

### 7.3. `$in`, `$all`, and Empty Arrays

~~~javascript
// Has at least one tag in the given set.
{ tags: { $in: ["priority", "gift"] } }

// Has both tags (not necessarily in array order).
{ tags: { $all: ["priority", "gift"] } }
~~~

Do not treat `$in` and `$all` as equivalent. For user-supplied lists, bound the count and check for empty elements. If the API expresses "no filter selected", typically **omit the condition** rather than sending `$in: []` (which matches no values).

## 8. String Search and Regex: Data Must Still Be Literal

### 8.1. Why Client-Supplied Regex Is Dangerous

If users are allowed to pass `q="(a+)+"` and it is fed directly into regex, the pattern can alter search semantics or cause very high CPU load depending on the regex engine and data. If the API only supports **literal prefix** search, escape the string as data:

~~~java
import java.util.regex.Pattern;

public static Bson prefixName(String userText) {
    if (userText == null || userText.isBlank()
            || userText.length() > 40) {
        throw new IllegalArgumentException("invalid prefix");
    }
    Pattern literalPrefix =
            Pattern.compile("^" + Pattern.quote(userText));
    return regex("displayName", literalPrefix);
}
~~~

`Pattern.quote` causes regex metacharacters from the user to be interpreted as **literal characters** in the Java pattern. Even so, regex is not guaranteed to use an index effectively, especially for unanchored searches or case-insensitive options; benchmark on the actual MongoDB/driver versions. For multilingual text search, consider appropriate search indexes/solutions instead of overusing regex.

### 8.2. Collation, Case Folding, and Unicode

String comparison also depends on collation and normalization rules. A system wanting case-insensitive username lookup needs an explicit contract:

- Store `usernameCanonical` using an agreed-upon normalization rule.
- Or use a compatible collation/index for the corresponding equality query.
- Do not rely on the server's default locale `toLowerCase()` across all languages.
- Do not let a request pick an arbitrary collation that turns uniqueness rules or index selection into unpredictable behavior.

Case-insensitive regex is not a direct substitute for a **case-insensitive unique index** or ID normalization.

## 9. Dynamic Sort and Projection Must Also Go Through an Allowlist

Typed filters are not enough to protect the application if clients can send arbitrary field names for sorting, projection, or pipeline selection. For example, `sortField` is a string value from an HTTP request:

~~~java
import org.bson.conversions.Bson;
import static com.mongodb.client.model.Sorts.ascending;
import static com.mongodb.client.model.Sorts.descending;

public static Bson safeSort(String sortCode) {
    return switch (sortCode) {
        case "recent" -> descending("createdAt", "_id");
        case "oldest" -> ascending("createdAt", "_id");
        case "largest-total" -> descending("totalMinor", "_id");
        default -> throw new IllegalArgumentException("invalid sort");
    };
}
~~~

The application accepts only three **published sort codes**; callers cannot pass `sortCode` directly as a field name and cannot request sorting by sensitive fields. If the sort field can tie across multiple documents, add a deterministic tie-breaker such as `_id` to avoid nondeterministic page ordering.

Projection should also be fixed per **view/role**: for instance, a list endpoint only returns `_id, status, createdAt, totalMinor`; never return payment metadata or sensitive content just because a client supplied its own field list.

## 10. Pagination: Avoiding Skipped/Duplicated Items and Unbounded Scans

### 10.1. `skip`/`limit` Is Simple but Has a Cost

~~~javascript
db.orders.find({ tenantId: "TENANT-A" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(1000)
  .limit(50);
~~~

Large `skip` values can force the database to walk through many results before returning a page, depending on the execution plan. If new records appear between two page fetches, relying on offsets can cause items to be **duplicated or skipped**. For large datasets and "load more" flows, consider **keyset/cursor pagination**.

### 10.2. Keyset Pagination with Deterministic Sort

Suppose results are sorted descending by `createdAt` then `_id`. The first page returns a last item with `createdAt=2026-11-20T10:00:00Z` and `_id=A`. The next page needs to filter:

~~~javascript
{
  tenantId: "TENANT-A",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-20T10:00:00Z") } },
    {
      createdAt: ISODate("2026-11-20T10:00:00Z"),
      _id: { $lt: ObjectId("6749d7a1234567890abcde01") }
    }
  ]
}
~~~

Java:

~~~java
import java.util.Date;
import org.bson.types.ObjectId;

public static Bson afterCursor(
        String authenticatedTenantId,
        Date lastCreatedAt,
        ObjectId lastId
) {
    return and(
        eq("tenantId", authenticatedTenantId),
        or(
            lt("createdAt", lastCreatedAt),
            and(
                eq("createdAt", lastCreatedAt),
                lt("_id", lastId)
            )
        )
    );
}
~~~

If there are additional `status` or `customerId` conditions, they must remain identical from the first page to subsequent pages. The cursor should contain or be bound to the filter and sort direction, with integrity verification if sent to the client. When data is updated or deleted between pages, keyset reduces some offset anomalies but **does not provide a consistent snapshot of the entire result set** unless the API applies an appropriate mechanism.

Illustrative index for queries by tenant and time:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1, _id: -1 },
  { name: "orders_tenant_recent" }
);
~~~

If most queries include an equality filter on `status`, a different index with `status` before `createdAt` may be needed. Do not create indexes for every permutation without measuring the workload.

## 11. Indexes and Query Plans: Right Types Are Not Enough to Be Fast

A logically correct filter can still scan millions of documents. Inspect the plan:

~~~javascript
db.orders.find({
  tenantId: "TENANT-A",
  status: "PAID",
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
}).sort({ createdAt: -1, _id: -1 })
  .limit(50)
  .explain("executionStats");
~~~

Evaluate:

- `totalDocsExamined` vs `nReturned`: is the query reading too many documents?
- `totalKeysExamined` and `winningPlan`: does the index serve the equality, range, and sort conditions?
- Is there a `COLLSCAN` or memory-intensive sort? An index only helps when its fields, order, and sort direction match.
- Is the `tenantId` condition included in both the index and the query?
- Do dynamic filter variations cause query plans and latency to change significantly?

A candidate index for a fixed query pattern:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "orders_tenant_status_recent" }
);
~~~

However, if a request **does not filter on `status`**, this index may not serve sorting by `createdAt` as effectively as an index on `tenantId, createdAt, _id`. The equality–sort–range guideline is useful for design, but final decisions must rely on `explain`, cardinality, data distribution, workload, and MongoDB version. Each index also increases storage size and INSERT/UPDATE/DELETE overhead.

`$or` filters, `$in` filters with long lists, unanchored regexes, or complex operations require separate monitoring. Using `limit` is not a license to skip indexing.

## 12. Query Safety: Operator Injection, Tenants, and Resource Bounds

### 12.1. Operator Injection from Arbitrary JSON Filters

A dangerous example when an API accepts a raw JSON map:

~~~json
{
  "username": { "$ne": null }
}
~~~

If a service expects `username` as a string but allows an object containing `$ne` and passes it into a query, the caller can alter the comparison semantics. Other dangerous variants can involve `$or`, `$where`, or operators outside the endpoint contract.

**Safe approach:** The DTO declares `username: String`, rejects objects, validates format, and builds `Filters.eq("username", value)`. If an API allows structured filtering, it must use a **constrained filter language**: field enum, operator enum, value types, and complexity limits; an internal compiler translates it to BSON. Never pass client-controlled raw BSON/JSON directly to `find`.

### 12.2. Tenant Is an Invariant Across Every Branch

~~~java
// Correct per the goal: tenant constraint wraps both branches.
Bson tenantSafe = and(
        eq("tenantId", authenticatedTenantId),
        or(eq("status", "PAID"), eq("status", "CANCELLED"))
);
~~~

In a multi-tenant service, `authenticatedTenantId` must come from the server's authentication/authorization context. Never use an unverified `tenantId` header/query/body for authorization. A MongoDB filter **does not replace authorization on its own**: the API must still check permissions on order types, customers, sensitive fields, and actions.

### 12.3. Resource Exhaustion Is a Security and Operational Bug

Bound:

1. Number of OR clauses and `$in` elements, string lengths, date ranges, and expression depth.
2. Maximum records per page and maximum pages/buckets a single request may access.
3. Timeouts and deadlines across HTTP/driver/database; support cancellation or stopping when the caller no longer waits.
4. Concurrent request limits / circuit breakers when the database is overloaded.
5. Allowed sort/projection fields and the number of dynamically generated query shapes.

Do not log entire filters containing personal data, access tokens, or sensitive values. For performance telemetry, prefer logging filter category names, predicate counts, index names, processed request/correlation IDs, and latency; avoid metric tags with user values or unbounded cardinality.

## 13. Filters for UPDATE/DELETE: Concurrency Control Still Applies

Although this lesson focuses on reads, the same `Bson filter` is also used in `updateOne`, `deleteOne`, and `findOneAndUpdate`. Example updating order status by version:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.bson.types.ObjectId;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public static boolean markPaid(
        MongoCollection<Document> orders,
        String authenticatedTenantId,
        ObjectId orderId,
        long expectedVersion
) {
    UpdateResult result = orders.updateOne(
        and(
            eq("_id", orderId),
            eq("tenantId", authenticatedTenantId),
            eq("status", "PENDING"),
            eq("version", expectedVersion)
        ),
        combine(
            set("status", "PAID"),
            inc("version", 1L)
        )
    );
    return result.getModifiedCount() == 1;
}
~~~

On a single MongoDB document, the condition and update can be performed atomically within supported bounds. Two requests racing with `version=7`: only the request whose condition still holds at update time is applied. However, `modifiedCount=0` does not by itself distinguish between **order not found**, **status already changed**, **stale version**, or **a prior write of the same request that succeeded whose response was lost**.

If the operation has side effects or retries, design an **idempotency key**, `expectedVersion`, and authoritative result reconciliation. Do not perform a `find` to check version first followed by an unconditional `updateOne`: that reintroduces a TOCTOU race.

## 14. Testing Filter Semantics and Types

### 14.1. Deliberately Tricky Test Dataset

~~~javascript
db.test_orders.insertMany([
  {
    _id: ObjectId("6749d7a1234567890abcde01"),
    tenantId: "TENANT-A", status: "PAID",
    totalMinor: NumberLong("200000"),
    createdAt: ISODate("2026-11-01T00:00:00Z"),
    items: [
      { sku: "BOOK-01", quantity: 1 },
      { sku: "PEN-02",  quantity: 9 }
    ],
    paidAt: null
  },
  {
    _id: ObjectId("6749d7a1234567890abcde02"),
    tenantId: "TENANT-A", status: "PENDING",
    totalMinor: NumberLong("199999"),
    createdAt: ISODate("2026-11-30T23:59:59Z"),
    items: [{ sku: "BOOK-01", quantity: 6 }]
    // No paidAt
  },
  {
    _id: ObjectId("6749d7a1234567890abcde03"),
    tenantId: "TENANT-B", status: "PAID",
    totalMinor: NumberLong("500000"),
    createdAt: ISODate("2026-11-15T10:00:00Z")
  }
]);
~~~

**Run examples only against a test database.** The `test_orders` collection illustrates null vs. missing, tenant isolation, boundary values, and two conditions on an array.

### 14.2. Key Test Matrix

| Case | Condition | Expected |
|---|---|---|
| Tenant authorization | Query tenant A with `status=PAID` | Never return tenant B documents |
| Numeric boundary | `minTotalMinor=200000` | Matches 200000, excludes 199999 |
| Date start boundary | `from=2026-11-01T00:00:00Z` | Includes documents at exact `from` |
| Date end boundary | `to=2026-12-01T00:00:00Z` | Excludes documents at exact `to` |
| Wrong ID type | 24-char hex string used as BSON String | Does not match ObjectId; must parse to the right type |
| Null vs. missing | `{paidAt:null}` vs. `{$type:10}` | The two queries can return different results |
| Cross-element array | `items.sku=BOOK-01` + `items.quantity>=5` | May match across two different elements |
| `elemMatch` | Same item `BOOK-01` with quantity>=5 | Matches only when both belong to the same element |
| Invalid status | `status=UNKNOWN` | Rejected by validator before calling DB |
| Operator injection | `status={"$ne":null}` | Rejected as JSON object when DTO expects String |
| Oversized `$in` | 10,000 SKU codes | Rejected for exceeding endpoint quota |
| Unsupported sort | `sort=secretField` | Rejected, never pass raw field to database |
| Equal-timestamp pagination | Two documents with same `createdAt` | Uses `_id` tie-breaker, stable cursor |
| Retried update | Two commands with same `expectedVersion` | Does not overwrite state from the winning command |

### 14.3. Unit Tests vs. Integration Tests Differ

**Unit tests** for `OrderQueryFactory.build(...)` verify validation, filter lists, allowed fields, and typed data. BSON filters can be serialized through the driver's codec registry to assert logical structure, avoiding false assumptions about how Java builders optimize expressions.

**Integration tests** against a matching MongoDB version are needed to verify actual query behavior: `null`/missing matching, arrays with `elemMatch`, ObjectId vs. String, date precision, collation, indexes, and `explain`. Mocking the collection does not prove server query planner behavior or semantics.

Do not write tests where every document has one clean canonical type and conclude the filter is safe for legacy data. Deliberately create missing fields, mixed BSON Long/Int values, multi-element arrays, and timestamps right on boundaries.

## 15. Common Pitfalls and Code Review Checklist

| Pitfall | Symptom | Fix |
|---|---|---|
| Concatenating JSON/BSON queries via strings | Escaping bugs, possible operator control | Fixed DTO + `Filters`/codec |
| Passing raw JSON objects as values | `$ne`/`$or` alters query semantics | Validate exact scalar/list type; reject client operators |
| Filtering `_id` as String when stored as ObjectId | Document not found even though ID looks identical | Parse and store with exact BSON type |
| Comparing dates as Strings | Wrong date ranges or query skips date index | `Instant` → `Date`, verify timezone/precision |
| Using `double` for money | Precision loss, unstable boundary conditions | Long minor units / Decimal128 per contract |
| Letting clients pick query field names | Reading/sorting sensitive fields, heavy load | Allowlist/enum for fields and sorts |
| Putting tenant only inside one OR branch | Risk of leaking other tenants' data | Wrap entire OR with trusted tenant AND |
| `eq(field,null)` to check explicit null | Matches missing fields too | Use `$type:10` or explicit schema |
| Multiple dotted-path conditions on same array | Matches two different elements | Use `$elemMatch` |
| Unescaped/unbounded regex | Regex injection and slow queries | Literal prefix, quota, search index when appropriate |
| Missing `limit`/index | Large COLLSCAN, resource exhaustion | Request bounds, sort, projection, `explain` |
| Building dynamic filter without empty-branch check | Can turn into full-collection scan | Mandatory tenant condition and minimum filter policy |
| Large `skip` and unstable sort | Slow pages, duplicates/skips | Keyset pagination with `_id` tie-breaker |
| Checking version with FIND then unconditional write | Lost update | Use `updateOne` with expectedVersion in filter |

Pre-merge checklist:

1. Are **fields and operators** selected from code/allowlists rather than raw client queries?
2. Do **tenant and authorization** wrap the entire expression, especially `OR` branches?
3. Are **BSON types** accurate: ObjectId, UUID, String, Int64, Decimal128, Date, null?
4. Are **bounds** sufficient: request size, `$in`/`$or`, date range, regex, limit, deadline?
5. Do **arrays and nested fields** use `$elemMatch` when conditions must match the same element?
6. Do **sorting and pagination** have deterministic order, safe cursors, and no oversized scans?
7. Have **appropriate indexes** been measured with `explain` on production-like data?
8. Do **tests** cover missing/null fields, legacy mixed types, time boundaries, and other tenants?
9. Do **concurrent reads/writes** use proper version conditions or transactions when filters perform updates?

**Conclusion:** A safe and accurate MongoDB query does not begin with a concatenated JSON string, but with a **typed input contract**, a **trusted authorization context**, **application-controlled BSON expressions**, and **testing against real indexes and query plans**. `Filters` lets Java express equality, ranges, logic, arrays, nulls, and ObjectIds cleanly; yet final effectiveness still depends on schema design, BSON storage types, resource bounds, concurrency handling, and per-user authorization.
