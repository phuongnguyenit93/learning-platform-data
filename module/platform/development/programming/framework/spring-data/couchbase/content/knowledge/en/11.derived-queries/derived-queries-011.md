# Reading Generated Queries and Recognizing Overly Complex Method Names

In **SPRING_DATA_COUCHBASE**, derived queries allow declaring data-lookup conditions directly in repository method names. For instance, `findByStatusAndCity` is usually easier to understand than writing a SQL++ statement just to filter two fields. However, as method names grow longer, a critical question arises: **what query is Spring Data Couchbase actually sending to Couchbase?** A method name can look reasonable while the generated query differs from intent in `AND`/`OR` grouping, JSON fields, sorting, pagination, or `NULL`/`MISSING` handling.

This lesson belongs to the **Derived Queries** chapter and focuses on two related capabilities: **reading generated queries** and **recognizing when a method name has become overly complex**. Instead of guessing SQL++ from a Java name, we establish a workflow from the model, repository, executed query, and parameter bindings through `EXPLAIN` plans and test-dataset results. We then use verifiable signals to decide whether to keep the derived query, split methods, or move to `@Query` or `CouchbaseTemplate`.

This is a foundational skill for operating a Couchbase data access layer: document mapping defines fields; repositories express common needs; SQL++ and indexes govern query execution; bucket/scope/collection bound the data namespace; and TTL, CAS, transactions, and reactive API choices shape consistency and outcomes when data changes.

> **Core principle:** The method name is a **statement of intent at the Java layer**, whereas the executed SQL++ and test results are the **evidence of actual behavior**. The longer a method becomes, the more important it is to inspect the real query rather than assuming the parser grouped conditions the way the author imagined.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the journey from a repository method name to a SQL++ query on Couchbase.
2. Distinguish **conceptual queries**, **actual SQL++ sent**, **query plans**, and **result sets**.
3. Read `SELECT`, `FROM`, `WHERE`, `ORDER BY`, `LIMIT`, and `OFFSET` clauses along with bound parameters and document metadata.
4. Explain why `And`/`Or` in a method name can produce condition groupings different from intent.
5. Spot cases where `@Field`, property paths, or discriminators cause a query to target the wrong field or wrong collection.
6. Recognize derived query limits around null/missing, arrays, dynamic conditions, SQL++ functions, pagination, and delete operations.
7. Use test fixtures to verify **ID sets**, **return ordering**, and **boundary values**.
8. Use `EXPLAIN` to inspect indexes, scans, fetches, sorts, and costs after semantics are verified.
9. Apply practical criteria to decide whether to keep a method name or switch to `@Query`, `CouchbaseTemplate`, or another query API.
10. Record evidence tied to Spring Data Couchbase version, Couchbase Server version, and imperative/reactive repository type.

## 2. Context: Customer Filtering Screen

Suppose a CRM application stores customers in bucket `app`, scope `crm`, and collection `customers`. A sample document:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "status": "ACTIVE",
  "city": "HANOI",
  "loyalty_points": 50,
  "created_at_epoch": 1795584000,
  "display_name": "Lan Anh",
  "address_info": {
    "district_name": "CAU_GIAY"
  }
}
```

`created_at_epoch` is an integer timestamp following one consistent application convention; the number in the example merely illustrates structure. In real implementations, clearly choose seconds vs. milliseconds and timezone conventions. `customer_code` is assumed unique **within a tenant** to serve as a secondary sort key.

Java entity:

```java
package example.crm;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_code")
    private String customerCode;

    @Field
    private String status;

    @Field
    private String city;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Field("created_at_epoch")
    private Long createdAtEpoch;

    @Field("display_name")
    private String displayName;

    @Field("address_info")
    private Address address;

    protected Customer() {
        // Constructor for the document mapper.
    }

    public String getId() {
        return id;
    }

    // Business constructors and remaining getters/setters omitted.
}

class Address {

    @Field("district_name")
    private String district;

    protected Address() {}

    // Getters/setters omitted.
}
```

The document ID, such as `customer::tenant-a::C001`, is managed by Couchbase as a separate key; `@Id` does not mean an `id` field always exists in JSON. JSON field path `address_info.district_name` corresponds to Java property `address.district`.

Examples assume the application already configured bucket `app` and mapped the right scope/collection. Depending on your Spring Data Couchbase version, the mapper may write extra entity-type discriminator metadata or internal fields; when inspecting SQL++, check **actually persisted documents**.

## 3. Journey from Method Name to Executed Query

Suppose the repository defines:

```java
package example.crm;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<Customer> findByTenantIdAndStatusAndCity(
        String tenantId,
        String status,
        String city
    );
}
```

One way to visualize the processing flow:

```mermaid
flowchart TD
    A[Java repository method] --> B[Spring Data parses name and property path]
    B --> C[Spring Data Couchbase builds query]
    C --> D[Map Java names to JSON fields]
    D --> E[Bind parameters and query options]
    E --> F[Couchbase Query Service executes SQL++]
    F --> G[Index scan, fetch, filter, and sort]
    G --> H[Map results to entities or projections]
```

These responsibilities can be implemented by different internal classes across versions. The diagram shows the **flow of responsibilities**, not a claim about a fixed internal call sequence.

### 3.1. Read Logical Intent First, Then Verify Beyond It

From the method, we **infer intent**:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = $status
  AND c.`city` = $city;
```

This is **illustrative** SQL++, not proof that a specific Spring Data Couchbase version sends this exact text. The actual query may have:

- Different projections to recover document ID, CAS, metadata, and entity type.
- A document-type discriminator predicate, such as a discriminator field when mapping uses one.
- An alias other than `c`, different placeholders, and different binding mechanics.
- Query context/scope and collection resolved by configuration instead of an explicit keyspace path.
- Sort clauses, limits, or query options from `Sort`/`Pageable` parameters.
- Custom field-name formatting or normalization from custom converters.

Therefore, a key part of this lesson is **capturing and reading the query actually sent**, then verifying it against Couchbase.

## 4. Four Types of Evidence That Must Be Distinguished

| Evidence | What does it tell you? | What does it NOT prove yet? |
| --- | --- | --- |
| **Method name** | Author's intent and keyword structure. | Actual SQL++ executed and mapping correctness. |
| **Executed SQL++** | Server-side predicates, fields, keyspace, sort, limit, and bindings. | Whether the query uses good indexes and handles boundary data right. |
| **`EXPLAIN`/query plan** | Planned indexes and execution operators, scan/fetch/sort steps. | Full business semantics and latency under real load. |
| **Integration tests and metrics** | Actual results, boundary values, and observed latency. | Behavior on another version or completely different data distribution. |

For example, `findTop3ByStatus...` might return three entities in a small test, yet you still need to check whether `LIMIT 3` was applied at the Query Service. Conversely, a query with `LIMIT 3` but no `ORDER BY` can return **three arbitrary documents**, not the three newest customers.

A reliable conclusion usually includes **SQL++ + test data + `EXPLAIN`**, tied to a specific version.

## 5. How to Capture Generated SQL++

Do not rely solely on reading Spring Data Commons docs or looking at method names in the IDE. Common capture approaches include:

1. **Logging/tracing in Spring Data Couchbase** with version-appropriate logger settings, preferably in development or test environments.
2. **Query observability in the Couchbase SDK/Query Service**, which can provide request IDs, execution times, and query metadata.
3. **Couchbase admin/query monitoring tools**, depending on permissions and server features, to inspect executed statements or query history.
4. **Integration tests** invoking the exact method and capturing statements/query options via version-supported observability hooks.
5. **Independent verification in Query Workbench** with matching SQL++ and parameters, after confirming the right keyspace.

### 5.1. Logging Must Match Your Exact Version

You can enable appropriate log levels in a test application to inspect queries, but **logger names, verbosity, how parameters appear, and timing depend on your Spring Data Couchbase, Spring Data, and SDK versions**. Never claim every version prints full SQL++ from one generic DEBUG setting.

A more reliable approach:

- Record resolved versions of `spring-data-couchbase`, `spring-data-commons`, and the Couchbase Java SDK.
- Check logging/diagnostics docs for that exact release.
- Enable just enough detail and invoke **one specific method** to inspect.
- Capture the statement, bind parameters (or at least **parameter types**), query options, timestamp, and request ID if available.
- Lower log verbosity afterward and avoid leaving debug query logging running long-term in production.

**Data security:** Parameters can contain emails, customer codes, IDs, or sensitive data. Never dump raw bind values or full documents into shared logs; redact them, use test fixtures, and restrict log read permissions.

### 5.2. A Built Query Does Not Mean an Executed Query

Some SDKs/frameworks prepare queries, cache prepared statements, or defer execution until subscription (reactive). Therefore distinguish:

- **Constructed statement:** output of query creation.
- **Statement sent to Query Service:** actual execution request.
- **Statement that actually produced results:** has a response and rows/metrics.
- **Statement inside `EXPLAIN`:** simulates a plan; does not replace running the normal query.

In reactive code, creating a `Flux<Customer>` is **not enough** to confirm the query ran; you must subscribe and await completion in integration tests.

### 5.3. Recording Reference Observations

A short observation sheet:

```text
Method:
  findByTenantIdAndStatusAndCity

Inputs (redacted):
  tenantId = tenant-a
  status   = ACTIVE
  city     = HANOI

Repository:
  imperative / CouchbaseRepository

Spring Data Couchbase:
  <resolved-version>

Couchbase Server:
  <server-version>

SQL++ statement:
  <captured-or-redacted-statement>

Binding and options:
  <types, scan consistency, limit, timeout>

Result:
  <ordered IDs or ID set>

EXPLAIN:
  <index, scan, sort, fetch, notes>
```

Placeholders `<...>` are blanks to fill in, not measured outputs. Recording versions and test IDs enables clean comparisons after upgrades.

## 6. Reading SQL++ Structure Piece by Piece

Suppose you captured an **illustrative** statement like this (no guarantee of exact framework projection/binding):

```sql
SELECT META(c).id AS documentId, c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = $status
  AND c.`city` IN $cities
ORDER BY c.`created_at_epoch` DESC,
         c.`customer_code` ASC
LIMIT $limit
OFFSET $offset;
```

Items to inspect in order:

| SQL++ part | Check question |
| --- | --- |
| `SELECT META(c).id, c.*` | Does it return all fields/metadata needed by the mapper or DTO? |
| `FROM app.crm.customers` | Are the bucket, scope, and collection right? |
| `AS c` | Do all field paths use the right alias? |
| `WHERE tenant_id = ...` | Is the tenant predicate applied to **every logical branch**? |
| `status = ...` | Is status equality or set membership? |
| `city IN $cities` | Is `cities` bound as a properly typed array? |
| `ORDER BY ...` | Are sort directions and tie-breaker order right? |
| `LIMIT`, `OFFSET` | Are limits pushed down to the server? Is the offset overly large? |

Beyond the clauses above, check any entity-type discriminator predicate when Spring Data uses one, such as `_class` or a custom discriminator. A query returning zero fixtures might simply mean **documents lack mapping metadata**, rather than a broken keyword.

### 6.1. Distinguishing Java Properties and JSON Fields

If the entity has:

```java
@Field("created_at_epoch")
private Long createdAtEpoch;
```

then methods and `Sort` rely on the Java property `createdAtEpoch`, while SQL++ and indexes must reference the JSON field `created_at_epoch` under this mapping.

Error pattern to spot:

```sql
-- Wrong if JSON only has created_at_epoch:
ORDER BY c.`createdAtEpoch` DESC
```

A query referencing a nonexistent field may not throw a syntax error—instead, it can produce unexpected ordering because the expression evaluates to `MISSING`. Therefore, query checks must verify against the **real JSON schema**, not syntax alone.

### 6.2. Parameter Binding Is Not SQL++ String Concatenation

A method:

```java
findByTenantIdAndStatusAndCity(
    "tenant-a",
    "ACTIVE",
    "HANOI"
);
```

can produce bind placeholders with different names or positions than `$tenantId`/`$status`/`$city`. What must be verified is that **values and types bind to the right predicates**.

Do not assume a logged statement with `$1`, `$2`, `$3` is misbound simply because placeholder names differ from Java parameter names. What matters is that values match the right order and conditions.

When writing explicit SQL++, always bind parameters safely rather than concatenating user inputs directly into the statement.

## 7. Examples of Reading Queries from Common Method Names

The examples below illustrate **how to reason for verification**, not a guarantee that every keyword is supported across all Spring Data Couchbase versions. After reasoning, compare against application-generated SQL++ and integration test results.

| Method name | Expected SQL++ condition |
| --- | --- |
| `findByStatus` | `status = $status` |
| `findByStatusAndCity` | `status = $status AND city = $city` |
| `findByLoyaltyPointsGreaterThan` | `loyalty_points > $points` |
| `findByLoyaltyPointsBetween` | `loyalty_points BETWEEN $lower AND $upper` |
| `findByCityIn` | `city IN $cities` |
| `findByDisplayNameStartingWith` | Prefix match on `display_name` |
| `findByAddress_District` | Access JSON `address_info.district_name` |
| `findTop3ByStatusOrderByCreatedAtEpochDesc` | Filter status, sort descending by time, and limit to 3 |
| `countByStatus` | Count documents matching status |
| `existsByStatus` | Check whether any document matches status |
| `deleteByStatus` | Intent to delete by predicate; verify API/semantics on your version |

Especially for `Containing`, `IgnoreCase`, `IsNull`, `Top`, `Slice`, and `deleteBy`, do not infer backend behavior from Spring Data JPA keywords. Sharing a method-name parser does not mean every module implements the same semantics.

### 7.1. ID Reads Do Not Necessarily Generate SQL++

`findById(id)` is typically a key-value lookup by document ID, not a SQL++ `SELECT ... WHERE ...` on content fields. When diagnosing why `findById` sees a document immediately while `findByStatus` does not, check **index consistency** before claiming the derived query is broken.

## 8. A Critical Logic Bug: `And`/`Or` Are Not Arbitrary Parentheses

Suppose business rules require:

> Within **tenant-a**, select only **ACTIVE** customers who **are in HANOI/HCM or have at least 100 points**.

The required expression is:

```text
tenantId = "tenant-a"
AND status = "ACTIVE"
AND (
  city IN ["HANOI", "HCM"]
  OR loyaltyPoints >= 100
)
```

An author might try naming it:

```java
List<Customer> findByTenantIdAndStatusAndCityInOrLoyaltyPointsGreaterThanEqual(
    String tenantId,
    String status,
    java.util.Collection<String> cities,
    Integer minPoints
);
```

However, under standard `And`/`Or` grouping in Spring Data derived query grammar, this name can actually mean:

```text
(tenantId = ? AND status = ? AND city IN ?)
OR
(loyaltyPoints >= ?)
```

That is **not** the intended business expression. The high-points branch on the right side of `OR` is no longer constrained by tenant or status. In multi-tenant systems, this is not merely a wrong filter—it can cause **cross-tenant data leaks** if authorization relies on that predicate.

### 8.1. Reading the Expected SQL++

Risky query:

```sql
-- Not the intended business logic.
WHERE (
    c.`tenant_id` = $tenantId
    AND c.`status` = "ACTIVE"
    AND c.`city` IN $cities
)
OR c.`loyalty_points` >= $minPoints
```

Intended SQL++:

```sql
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = "ACTIVE"
  AND (
       c.`city` IN $cities
       OR c.`loyalty_points` >= $minPoints
  )
```

Method names do not provide arbitrary SQL++-style parentheses. Whenever tenant, permission, retention, or status rules must govern **every** branch, switch to `@Query`/`CouchbaseTemplate` to make parentheses explicit.

### 8.2. Dataset Demonstrating the Difference

| ID | Tenant | Status | City | Points | Expected result |
| --- | --- | --- | --- | ---: | :---: |
| `c01` | tenant-a | ACTIVE | HANOI | 50 | ✓ |
| `c02` | tenant-a | ACTIVE | DANANG | 120 | ✓ |
| `c03` | tenant-a | SUSPENDED | HANOI | 140 | ✗ |
| `c04` | tenant-b | ACTIVE | HANOI | 160 | ✗ |
| `c05` | tenant-b | SUSPENDED | HCM | 20 | ✗ |
| `c06` | tenant-a | ACTIVE | HCM | 200 | ✓ |
| `c07` | tenant-a | ACTIVE | DANANG | 0 | ✗ |

With `cities = ["HANOI", "HCM"]` and `minPoints = 100`:

- **Correct requirement:** `{c01, c02, c06}`.
- **Wrong grouping:** may also include `c03` (status SUSPENDED) and `c04` (tenant-b), because their points are >= 100.

Do not patch this bug simply by adding `Sort`, `Top`, or post-filtering in a controller. The underlying predicate must be right before limits, sorting, and pagination are applied.

## 9. Spotting Overly Complex Method Names via Practical Signals

There is no official character-count limit across all projects. However, clear signals indicate a derived query name is hurting readability, testability, and evolvability.

| Signal | Why it matters | Recommended action |
| --- | --- | --- |
| **More than a few conditions** chained with `And` | Hard to track parameter order; easy to mix up properties. | Evaluate splitting methods or using a structured filter API. |
| Mixing `And` and `Or` where explicit parentheses are needed | Parser does not express arbitrary grouping. | Write explicit `@Query` or a query builder. |
| Repeating the same property for two bounds | Long name; easy to swap min/max arguments. | Keep `Between` if simple; use explicit query for half-open intervals. |
| Multiple combinations of `In`, ranges, and text matching | Multiplies edge cases. | Test thoroughly or switch to SQL++. |
| Name includes `IgnoreCase`/`IsNull`/`NotIn` plus edge rules | Semantics can vary across modules/versions; `NULL`/`MISSING` is tricky. | Inspect real query; use explicit predicates when needed. |
| `OrderBy` with multiple keys and variants | Many nearly duplicate methods. | Use verified `Sort`/`Pageable`. |
| Optional filters driven by request inputs | Forces combinatorial overloads. | `CouchbaseTemplate`/query builder. |
| Needs `CASE`, `LOWER`, `ANY`, `UNNEST`, `JOIN`, or aggregates | No longer simple scalar properties. | Explicit SQL++ or a suitable search engine. |
| Needs keyset pagination with multi-key `OR` continuation | Method names cannot clarify continuation logic cleanly. | `@Query`/query API. |
| Method name used for risky delete operations | Easy to miss tenant, hold, cutoff, or write semantics. | Controlled DML/KV API with safe tests. |

### 9.1. An Example Name That Is Still Acceptable

```java
List<Customer> findByTenantIdAndStatusOrderByCreatedAtEpochDesc(
    String tenantId,
    String status
);
```

It has a readable set of predicates and one clear fixed order. If this is a stable, common need and the keywords are verified on your version, a derived query remains sensible.

### 9.2. An Example Name Raising "Red Flags"

```java
List<Customer>
findByTenantIdAndStatusAndLoyaltyPointsGreaterThanEqualAndLoyaltyPointsLessThanAndCityInOrderByCreatedAtEpochDescCustomerCodeAsc(
    String tenantId,
    String status,
    Integer minInclusive,
    Integer maxExclusive,
    java.util.Collection<String> cities
);
```

This name expresses a relatively deterministic condition:

```text
tenant = ?
AND status = ?
AND points >= ?
AND points < ?
AND city IN ?
ORDER BY createdAtEpoch DESC, customerCode ASC
```

It is not necessarily **wrong**, yet it invites problems:

1. `minInclusive`/`maxExclusive` arguments are easily passed in the wrong order.
2. Adding or removing a filter forces renaming the method.
3. Its length obscures logic at call sites.
4. Adding one `OR` branch sharply increases grouping mistakes.
5. Adding user-chosen sorting or pagination makes further name chaining unsustainable.

If this query is used in only one stable place, you might keep it with strong tests. Once it becomes a general search API with multiple options, move to a more readable query structure.

### 9.3. Hard to Read Differs from Unperformant

A short method name does not mean a fast query: `findByDisplayNameContaining("a")` can produce a leading-wildcard substring predicate that scans huge numbers of documents. Conversely, a long name with equality + range and a matching index can still perform well.

Keep two decisions separate:

- **Is the API design readable and logically sound?**
- **Do the SQL++ and indexes handle the load?**

Do not switch to `@Query` just to "look advanced," and do not keep a derived query merely because it looks short.

## 10. When Should You Keep a Derived Query?

Keep a method-name query when all of the following hold:

- Few properties, few branches, and no arbitrary parentheses needed.
- Java property names and `@Field` aliases are mapped accurately.
- Keywords are verified on your application's Spring Data Couchbase version.
- `NULL`/`MISSING`, boundary cases, and JSON types have been tested.
- `Sort`/`Pageable` or `OrderBy` expresses the exact business ordering required.
- Generated SQL++ is inspectable, indexes fit, and latency meets targets.
- Business changes are not forcing the repository to sprout many near-duplicate variants.

Relatively clean examples:

```java
List<Customer> findByTenantIdAndStatus(
    String tenantId,
    String status
);

long countByTenantIdAndStatus(
    String tenantId,
    String status
);

boolean existsByTenantIdAndCustomerCode(
    String tenantId,
    String customerCode
);
```

Do not replace simple methods like these with custom SQL++ without a real reason. The goal is **improving correctness and maintainability**, not eliminating derived queries altogether.

## 11. Switching to `@Query` When Conditions Are Fixed but Grouping Is Complex

Returning to the requirement in Section 8:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = "ACTIVE"
  AND (
      c.`city` IN $cities
      OR c.`loyalty_points` >= $minPoints
  )
ORDER BY c.`created_at_epoch` DESC,
         c.`customer_code` ASC;
```

This SQL++ **illustrates the desired logic**, not a `@Query` annotation string you can paste into every Spring Data Couchbase version. In real implementations:

1. Use binding and placeholder syntax compatible with your Spring Data Couchbase version.
2. Ensure projections, ID/CAS metadata, and discriminators suffice for the mapper to return proper entities.
3. Use the right keyspace/bucket, scope, and collection configuration.
4. Keep every `OR` branch inside the tenant/status constraints.
5. Define pagination and sorting if required by the UI.
6. Run integration tests comparing ID sets and `EXPLAIN`.

The advantage of `@Query` is that logical grouping is **explicitly visible**, making code reviews far safer than expecting readers to mentally parse `And`/`Or` precedence from a method name.

### 11.1. Never Concatenate Raw Input into SQL++

When users select cities or point thresholds, use parameter binding. Never construct a query string by concatenating raw request values:

```java
// Anti-pattern example: do not do this, do not run.
String statement =
    "SELECT * FROM customers WHERE city = '" + userCity + "'";
```

Beyond injection risks, string concatenation breaks handling of quotes, Unicode, NULLs, and query caching. Always prefer `@Query` or an SDK API with version-appropriate parameter binding.

## 12. `CouchbaseTemplate` for Filters That Change at Runtime

A dynamic search request might contain filters like:

```json
{
  "tenantId": "tenant-a",
  "status": "ACTIVE",
  "cities": ["HANOI", "HCM"],
  "minPoints": 100,
  "maxPoints": null,
  "nameFragment": null,
  "sort": "newest"
}
```

Here, `null` in the request may mean **do not apply this filter**, whereas `NULL` in a JSON document has a different meaning. The service layer must separate the two concepts instead of passing `null` straight into every predicate hoping Spring Data guesses right.

For dynamic filters, use `CouchbaseTemplate`, an appropriate query builder, or the Couchbase SDK Query API to assemble predicates from validated inputs:

```text
base:
  tenant_id = authenticatedTenant

if status is provided:
  AND status = :status

if cities is nonempty:
  AND city IN :cities

if minPoints is provided:
  AND loyalty_points >= :min

if maxPoints is provided:
  AND loyalty_points < :max

sort:
  one of whitelisted sort profiles

page:
  bounded LIMIT / OFFSET or cursor
```

This is a **query-building algorithm**, not copy-paste `CouchbaseTemplate` code. Exact APIs and projection/parameter passing vary by version; never invent a template method name just because an example from another library used it.

A sound design keeps a **mandatory base filter** (tenant/authorization) and appends optional predicates only through validated operators, never injecting raw input into SQL++ syntax.

### 12.1. Separate Policy from Query Construction

For example:

- **Policy:** "Users may only read the tenant in their verified token."
- **Business filters:** status, city, points, time range.
- **Query:** SQL++ with bind parameters.
- **Pagination:** sort with tie-breaker key, bounded page size.
- **Observability:** traces/query metrics and tests.

Never let one long method name become the single place "hiding" security policies, data-selection rules, and return ordering.

## 13. `EXPLAIN`: Inspect the Plan After Verifying Conditions

Once SQL++ semantics are verified, use `EXPLAIN` to check whether the query uses an appropriate index:

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = "tenant-a"
  AND c.`status` = "ACTIVE"
  AND c.`city` IN ["HANOI", "HCM"]
ORDER BY c.`created_at_epoch` DESC,
         c.`customer_code` ASC
LIMIT 20;
```

Inspect these plan characteristics:

| Plan signal | What to analyze |
| --- | --- |
| Chosen index | Does it match the collection and predicates? |
| Scan steps | Does it perform selective equality/range scans or an overly wide scan? |
| Document fetch | Does it need to fetch full documents beyond the index for projections/predicates? |
| Filter | Which predicates are applied only after the index scan? |
| Sort | Does the Query Service have to re-sort a large intermediate set? |
| Limit/offset | At which stage is the limit applied? Can load be reduced? |
| Cardinality/estimated cost | Does it fit real data distribution and workload? |

An illustrative index for the tenant + status + city filter branch:

```sql
CREATE INDEX ix_customer_tenant_status_city_created
ON `app`.`crm`.`customers`(
    `tenant_id`,
    `status`,
    `city`,
    `created_at_epoch` DESC,
    `customer_code` ASC
);
```

No single index is optimal for every filter, especially when `WHERE` has an `OR` branch between city and loyalty points. You may need multiple index paths, Query Service scan combinations, or query restructuring; **never** infer solely from index field order that `ORDER BY` is guaranteed to be optimized.

If Spring Data adds a type discriminator, design indexes based on the actual SQL++. If the leading index field can be `MISSING`, evaluate index configuration and Server version to ensure the right result set.

### 13.1. Short Names Can Still Produce Expensive Queries

```java
List<Customer> findByDisplayNameContaining(String fragment);
```

Substring matching can produce a predicate similar to `LIKE "%fragment%"`. Leading wildcards reduce the ability of ordered B-tree indexes to narrow scans; on large datasets, evaluate Couchbase Full Text Search (FTS) if the goal involves multi-word matching, ranking, or fuzzy matching.

Therefore, index evaluation must rely on executed SQL++ and real data—**never** on how many words are in the repository method name.

## 14. Reading `ORDER BY`, `LIMIT`, and Return Types to Catch Silent Bugs

Method names with limits and sorts often look straightforward:

```java
List<Customer> findTop3ByTenantIdAndStatusOrderByCreatedAtEpochDesc(
    String tenantId,
    String status
);
```

Yet check:

- Is `ORDER BY created_at_epoch DESC` generated?
- When three documents share the same `createdAtEpoch`, is a secondary key needed to pick the right three?
- Is `LIMIT 3` actually executed at the Query Service?
- With `Pageable`, are `LIMIT`/`OFFSET` and the count query right?
- If returning `Optional<Customer>` when multiple documents match, does the API raise an error or apply an intentional limit?
- Are `Slice`, `First`, and `Top` genuinely supported in your current Spring Data Couchbase version?

### 14.1. `Sort` Must Use Java Property Names

```java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.desc("createdAtEpoch"),
    Sort.Order.asc("customerCode")
);
```

In the illustrative SQL++, both properties must map to `created_at_epoch` and `customer_code`. If callers pass raw JSON field strings into `Sort`, the query creator may fail to resolve the property or build an unintended query.

### 14.2. Check Records with Tied Sort Values

If multiple customers share the same timestamp, `ORDER BY created_at_epoch DESC` leaves order inside the tied group unspecified. With offset pagination, this can cause duplicate or skipped documents across pages. Use a unique, non-missing secondary key, while keeping in mind that data can change between requests.

### 14.3. Do Not Slice Lists After Loading

```java
// Anti-pattern: may load all customers before slicing.
List<Customer> firstTen = repository
    .findByTenantIdAndStatus("tenant-a", "ACTIVE")
    .stream()
    .limit(10)
    .toList();
```

To reduce load, enforce limits inside the query using a version-supported API. In reactive code, `Flux.take(10)` likewise **does not prove SQL++ included `LIMIT 10`**.

## 15. `NULL`, `MISSING`, Nested Data, and Arrays

When reading SQL++, watch for JSON conditions that diverge from Java property intuition.

### 15.1. `NULL` Is Not `MISSING`

```json
{"loyalty_points": null}
```

```json
{}
```

The first document has the field set to JSON `NULL`; the second omits the field, so the corresponding path can evaluate to `MISSING`. A method `findByLoyaltyPointsIsNull` (if supported by your version) does not automatically guarantee it returns both cases.

SQL++ distinguishes:

```sql
WHERE c.`loyalty_points` IS NULL
```

```sql
WHERE c.`loyalty_points` IS MISSING
```

```sql
WHERE c.`loyalty_points` IS NOT VALUED
```

Depending on business rules, these three predicates yield different result sets. This is a strong signal to write an explicit query whenever `IsNull`/`IsNotNull` cannot express the full policy.

### 15.2. Nested Properties Must Follow the Right JSON Path

Candidate method:

```java
List<Customer> findByAddress_District(String district);
```

Intent is `Customer.address.district`, mapping to JSON `address_info.district_name`.

If the entity also has a flat `addressDistrict` property, `findByAddressDistrict` can prefer the flat property. The `_` in `Address_District` marks a property-path boundary, **not** an underscore in a JSON field name.

### 15.3. Arrays of Objects Must Check the Same Element

A document containing:

```json
{
  "contacts": [
    {"type": "PHONE", "value": "0900000001"},
    {"type": "EMAIL", "value": "lan@example.test"}
  ]
}
```

A requirement for "a contact with `type = PHONE` and `value = 0900000001`" must evaluate **the same element**. Do not assume a name like `findByContacts_TypeAndContacts_Value` automatically constructs the right expression.

Explicit SQL++ reads cleanly:

```sql
WHERE ANY contact IN c.`contacts`
      SATISFIES contact.`type` = "PHONE"
            AND contact.`value` = "0900000001"
      END
```

With array data, `UNNEST` and `ANY` may require suitable array indexes; this is typically a case for `@Query`/query APIs rather than stretching method names.

## 16. Debugging Scenario: Query Returns Empty Even Though Document Exists

Suppose `findByTenantIdAndStatus("tenant-a", "ACTIVE")` returns empty, yet `findById` with a known ID reads the ACTIVE document.

**Step-by-step diagnostic order:**

1. **Read the document by ID:** confirm `tenant_id` and `status` exist with the right string type and values.
2. **Check namespace:** does the repository point to the right bucket/scope/collection?
3. **Inspect actual SQL++:** did it add a discriminator that the fixture lacks?
4. **Verify mapping:** was `tenantId` translated to `tenant_id`?
5. **Verify bindings:** are tenant/status parameters in the right positions with the right values?
6. **Check indexes:** does the Query Service have a suitable index and read permissions?
7. **Check consistency:** has the index seen the recent write yet?
8. **Use stable test IDs:** test against durable fixtures so you don't mistake TTL expiration for a query bug.

Do not jump straight to `@Query` just because a query returned empty: if the root cause is the wrong collection or index lag, hand-written SQL++ will fail the same way.

### 16.1. Do Not Turn Query Logging into a Data Leak

When inspecting bindings, prefer test fixtures, mask real emails/IDs, and limit diagnostic environments. Never log entire customer JSON payloads to debug a simple method-name issue. Keep only enough information to correlate statements, fields, types, and request IDs.

## 17. Integration Tests Verifying Both Results and Condition Grouping

Use the `c01`–`c07` dataset from Section 8, seeded into a test collection with appropriate mappings and metadata.

An interface for a **verification candidate**, not necessarily suitable for direct production use:

```java
import java.util.Collection;
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CandidateCustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<Customer>
    findByTenantIdAndStatusAndCityInOrLoyaltyPointsGreaterThanEqual(
        String tenantId,
        String status,
        Collection<String> cities,
        Integer minimumPoints
    );

    List<Customer> findByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

If Spring Data Couchbase supports this keyword combination and follows the `And`/`Or` grouping described in Section 8, the first method **can return more documents than intended**. That should be demonstrated by test; do not ship it as a production business API.

### 17.1. Testing the Correct Business Expression

JUnit 5 example using a repository/query implementation **with properly parenthesized predicates**:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

// Example skeleton: expected method is the right query API,
// needs implementation and seeded fixtures in the test environment.
class CustomerFilterContractTest {

    private final CustomerSearchPort searchPort;

    CustomerFilterContractTest(CustomerSearchPort searchPort) {
        this.searchPort = searchPort;
    }

    @Test
    void tenantAndStatusApplyToBothBranches() {
        Set<String> ids = searchPort.findEligibleCustomerIds(
                "tenant-a",
                "ACTIVE",
                Set.of("HANOI", "HCM"),
                100
            )
            .stream()
            .collect(Collectors.toSet());

        assertThat(ids).containsExactlyInAnyOrder(
            "c01",
            "c02",
            "c06"
        );
    }
}
```

In this skeleton, `CustomerSearchPort` is an **illustrative business port**, not a built-in Spring Data Couchbase class. The implementation team must provide the implementation using `@Query`/`CouchbaseTemplate` (or another verified API), along with test context, constructor injection, and fixtures. You cannot paste this snippet verbatim into a project and treat it as a working test.

Include high-point tenant-b (`c04`) and high-point SUSPENDED (`c03`) in the test fixtures, because those two cases expose parenthesis-grouping bugs.

### 17.2. Testing the Candidate Method to Prove the Difference

If you decide to test the long method name with `Or`, run it on the exact same fixtures and record the **actual ID set**, including whether `c03`/`c04` appear. Never merely assert that the method returns at least one result.

Isolate the experiment because some keyword combinations are unsupported in current Spring Data Couchbase versions and may prevent the repository bean from initializing. In that case, report **unsupported/blocked**, rather than making the test pass by skipping the failing method.

### 17.3. Minimum Test Cases for Derived Queries

| Case | What to verify |
| --- | --- |
| Zero documents | Returns empty list/`Optional.empty` per contract. |
| One document | Exact ID and mapping. |
| Multiple documents | No dropped/duplicated results; appropriate return type. |
| Boundary values | `>` vs. `>=`; `Between` hits both bounds properly. |
| `NULL`/`MISSING` | Not conflated with 0, false, or empty string. |
| Tied sort values | Secondary key ensures deterministic order. |
| Two tenants | Authorization predicate applies to every branch. |
| Newly updated index | Query consistency meets fixture/test expectations. |
| TTL documents | Do not mistake expiration for a parser error. |
| Unsupported keyword | Failure categorized cleanly, with a fallback plan. |

## 18. Error Table When Reading Queries and Diagnostic Steps

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Repository fails to initialize | Wrong property name or unsupported keyword | Inspect stack trace and version; isolate candidate test. |
| Query runs but returns empty | Wrong JSON field, keyspace, discriminator, binding, or consistency | Inspect real SQL++/JSON; test fixed fixtures. |
| Results include another tenant | `OR` not wrapped by tenant predicate | Read `WHERE` and test adversarial fixtures. |
| `Top3` picks arbitrary records | Missing `ORDER BY` or tie-breaker | Inspect SQL++ and sort keys. |
| Results have wrong boundary | `GreaterThan` vs. `GreaterThanEqual` | Test values right around threshold. |
| `Containing` is slow | Leading wildcard pattern and suboptimal index | `EXPLAIN`, large dataset, consider FTS. |
| Nested query misses matches | Used JSON name instead of Java property, or wrong mapping | Inspect `@Field`, query path, and nested fixtures. |
| `IsNull` misses records | SQL++ separates `NULL` and `MISSING` | Test both document shapes separately. |
| `Page` total differs from list | Count query, consistency, TTL, or concurrent data changes | Compare SQL++, timing, and count query. |
| Query with `LIMIT` still slow | Large scan/sort before limit, poor index | `EXPLAIN` and representative workload. |
| Conditional delete behaves unexpectedly | Derived delete unsupported or different DML semantics | Test in isolated collection; verify mutation outcomes. |

## 19. What Else to Check for Count, Exists, and Delete?

Methods may use these keyword families:

```java
long countByTenantIdAndStatus(String tenantId, String status);

boolean existsByTenantIdAndCustomerCode(
    String tenantId,
    String customerCode
);

// Candidate only; verify derived delete support per version.
long deleteByTenantIdAndStatus(String tenantId, String status);
```

**`countBy`:** look for SQL++ performing document counting rather than loading full entities and calling `List.size()` when only stats are needed. Distinguish `COUNT(1)` from counting a field that can be null/missing.

**`existsBy`:** check yes/no behavior and query plan. It does not prove uniqueness; `exists → insert` is not atomic and suffers from race conditions.

**`deleteBy`:** carries much higher risk. Verify whether the parser/backend supports derived delete, whether it runs SQL++ DML or per-document deletion, what the returned count means, whether CAS/callbacks/transactions apply, and whether tenant/retention predicates cover all cases. Never test deletes on a production collection just to explore a keyword.

When mutations require strict consistency control, choose a clearly verified API and test both mutation outcomes and edge-case error handling.

## 20. Reactive: Queries May Not Run Before Subscription

Example reactive repository:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

Calling a publisher-creating method:

```java
Flux<Customer> customers =
    reactiveRepository.findByTenantIdAndStatus(
        "tenant-a",
        "ACTIVE"
    );
```

does not mean the query executed when that line was evaluated. Reactive pipelines normally execute upon subscription. When observing SQL++ and debugging, trace result consumption, error signals, and whether the query was actually sent to the Query Service.

In particular:

```java
Flux<Customer> preview = customers.take(10);
```

`take(10)` only specifies that the publisher delivers at most 10 elements to the subscriber; **it does not prove the SQL++ statement had `LIMIT 10`**. To reduce server load, use a version-supported query-level limit mechanism.

Reactive APIs do not change `AND`/`OR` logic, mappings, or indexes. Never try to fix an empty-query issue by calling `block()` inside a request thread; inspect SQL++, metadata, and consistency first.

## 21. TTL, CAS, Transactions, and Query Consistency

### 21.1. Why Do Two Calls to the Same Method Return Different Results?

Documents can be added, updated, or deleted between two queries. TTL can cause documents to expire; key-value writes may not yet be reflected in the index used by SQL++.

Example:

```text
save(customer)                -> key-value write succeeds
findById(customer.id)         -> direct lookup by key
findByTenantIdAndStatus(...)  -> SQL++ via Query Service and index
```

When business logic requires read-your-own-write, choose an appropriate query scan consistency (such as `REQUEST_PLUS` equivalent if supported by your API version) or read by ID. Raising consistency can increase latency; never treat it as a fix for wrong `OR` grouping or broken mappings.

### 21.2. CAS and Transactions Do Not Appear Automatically from Method Names

A `findBy...` method only reads matching data; it does not lock documents against concurrent updates. If followed by `save` or `delete`, apply CAS/optimistic locking and transactions per business requirements. Two or more repository calls in sequence **are not automatically an atomic transaction**.

When testing derived deletes or conditional writes, inspect mutation outcomes and concurrency errors rather than looking only at SQL++ from read queries.

### 21.3. Scope and Collection Are Part of Semantics

A method with right predicates pointing to the wrong `scope`/`collection` will fail business requirements. When migrating from derived queries to `@Query`, preserve the namespace, discriminator, and tenant constraints established in your existing configuration.

## 22. Decision Workflow from Method to SQL++

```mermaid
flowchart TD
    A[Have a derived method] --> B{Parser and keywords supported?}
    B -- No --> C[Choose explicit query API]
    B -- Yes --> D[Capture executed SQL++]
    D --> E{Correct fields, namespace, AND/OR grouping?}
    E -- No --> C
    E -- Yes --> F[Test ID sets and boundary values]
    F --> G{Matches business rules?}
    G -- No --> C
    G -- Yes --> H[EXPLAIN and measure performance]
    H --> I{Indexes and limits meet needs?}
    I -- No --> J[Tune indexes or query strategy]
    I -- Yes --> K{Method name still maintainable?}
    K -- No --> C
    K -- Yes --> L[Keep derived query and record evidence]
```

When switching to another API, **re-test** the logic rather than assuming hand-written SQL++ is automatically right. Re-run this workflow after upgrading Spring Data Couchbase, Spring Data Commons, the SDK, or Couchbase Server, or after changing converters, mappings, or indexes.

### 22.1. Review Checklist for a Derived Method

| Question | Minimum evidence |
| --- | --- |
| Does the method name use exact Java properties? | Entity + `@Field` and real JSON paths. |
| Does the query run on the right collection? | `FROM`/query context and mapping. |
| Can any `OR` branch escape the tenant predicate? | Parenthesized `WHERE` and cross-tenant tests. |
| Are keywords supported on the current version? | Integration test + resolved versions. |
| Do parameters bind with right types and order? | Verified statement/options/fixtures. |
| Are `NULL`/`MISSING` handled as required? | Separate fixtures for both states. |
| Do `OrderBy`/`Sort` use the right fields and directions? | Actual `ORDER BY` and ordered ID tests. |
| Do `Top`/`Pageable` enforce limits server-side? | `LIMIT`/`OFFSET` in SQL++/query evidence. |
| Are there fitting indexes and an acceptable plan? | `EXPLAIN` on representative data/load. |
| Does the method name have too many predicates or variants? | API review and expected rate of change. |
| Does reactive code actually subscribe and handle errors? | Publisher integration test. |
| Are TTL/CAS/transaction/consistency impacts covered? | Tests or documented operational decisions. |

## 23. Practice Exercises

Use the `c01`–`c07` dataset in Section 8.

**Exercise A — Expression analysis.** Given:

```java
findByTenantIdAndStatusAndCityInOrLoyaltyPointsGreaterThanEqual(
    tenantId, status, cities, minPoints
);
```

Write the `AND`/`OR` grouping a standard parser can produce and explain why results may include `c03` and `c04`. **Answer:** the right-hand branch `OR loyaltyPoints >= minPoints` is not constrained by tenant or status.

**Exercise B — Writing accurate SQL++.** Requirement remains tenant-a, ACTIVE, and (city in HANOI/HCM or points >= 100). Use the parentheses from Section 8.1; the exact ID set is `{c01, c02, c06}`.

**Exercise C — Reading JSON aliases.** Entity has `@Field("loyalty_points") private Integer loyaltyPoints;`. If SQL++ logs `WHERE c.loyaltyPoints > 10` while documents only have `loyalty_points`, what should you check? **Answer:** mapping, actual field names, and framework-generated query—not just renaming Java parameters.

**Exercise D — Result limits.** A `findTop3ByStatus...` method returns three entities, yet the query log shows no `LIMIT`. Can you conclude the query is optimal? **No:** verify whether an equivalent limit mechanism exists at the Query Service; avoid loading everything and slicing in Java.

**Exercise E — Finding consistency issues.** `findById` sees a newly created document while `findByStatus` does not. Name two checks before blaming the keyword. **Answer:** inspect index/query scan consistency and the SQL++ type discriminator/namespace; you may need index catch-up or scan consistency configuration.

**Exercise F — Refactoring decision.** A screen has 12 optional filter combinations and two sort modes. Should you create 12 method names or build dynamic queries? **Answer:** consider `CouchbaseTemplate`/a query builder while still enforcing tenant filters, parameter binding, and whitelisted sorts. For a few fixed common queries, keeping derived queries is reasonable.

**Exercise G — Queries with arrays.** You want documents containing a `contacts` element with both `type=PHONE` and `value=0900000001`. Why not simply concatenate property names? **Answer:** both predicates must apply to the same array element, which typically requires SQL++ `ANY ... SATISFIES`.

## 24. Key Takeaways

**Reading generated queries** means observing the **actual SQL++ executed**, understanding how Spring Data Couchbase maps Java properties to JSON, and checking bindings, namespaces, discriminators, `WHERE` grouping, ordering, limits, and outputs. Then use `EXPLAIN` to inspect indexes and cost rather than inferring performance from a short method name.

**Overly complex method names** arise when there are many predicates, `And`/`Or` requiring parentheses, optional filters, SQL++ expressions, arrays, null/missing edge cases, or critical tenant/retention policies. In those cases, move to `@Query` or `CouchbaseTemplate` so logic stays transparent and testable. For simple methods verified on your current version, derived queries remain a great choice. The goal is neither the shortest method name nor the longest SQL++, but **queries that match business rules, use proper indexes, are easy to review, and operate safely**.
