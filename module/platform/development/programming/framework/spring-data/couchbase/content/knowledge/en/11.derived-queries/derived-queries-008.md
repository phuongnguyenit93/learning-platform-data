# Limiting Results and Choosing Return Types

In **SPRING_DATA_COUCHBASE**, finding the right documents is not enough: the data access layer must also decide **how many results to fetch**, **what Java type to return**, and **whether a total record count is needed**. A search box needing only the first 10 suggestions is very different from a report counting all customers or a screen paginating 20 documents at a time. If repositories return unbounded lists everywhere, the application risks slow data transfers, high memory usage, and unnecessary load on the Couchbase Query Service.

This lesson belongs to the **Derived Queries** chapter and focuses on **limiting results and choosing return types** in Spring Data Couchbase. It covers `First`/`Top`, `Optional`, `List`, `Page`, `Slice` (when supported by your version), `countBy`, `existsBy`, and `Pageable`, while explaining their relationship with SQL++ `LIMIT`/`OFFSET`, `Sort`, indexes, and reactive APIs. This is part of the Couchbase access architecture using document mapping, repositories, and `CouchbaseTemplate` on a bucket/scope/collection, where TTL, CAS, transactions, and consistency can cause result sets to change over time.

> **Guiding principle:** Result count limits, return types, and sort order are **three separate decisions**. To say "get the three newest customers," you need filter conditions, a **deterministic sort order**, and a **limit of three items**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish fetching one document by ID, a single matching result, the first few results, and a page of data.
2. Understand the `First` and `Top` keywords in derived query method names, including both numbered and single-result forms.
3. Choose `Optional<T>`, `T`, `List<T>`, `Page<T>`, or count/existence return types based on the business contract.
4. Combine `Sort` and `Pageable` to limit ordered results without loading excessive documents.
5. Distinguish the **current page's item count** from the **total number of matching items**.
6. Explain why `Page` can trigger a count query and why `Slice` behaves differently when supported by the module.
7. Design indexes so `WHERE + ORDER BY + LIMIT` queries execute at reasonable cost.
8. Recognize the limitations of `Flux.take(n)`, Java-side streaming, and filtering after fetching all documents.
9. Handle tied sort keys, empty result sets, changing data, and query consistency.
10. Know when to switch to `@Query` or `CouchbaseTemplate` for explicit query control.

## 2. Illustrative Data Model

Suppose a CRM application uses bucket `app`, scope `crm`, and collection `customers`. Sample document:

```json
{
  "customer_code": "C002",
  "email": "binh@example.test",
  "status": "ACTIVE",
  "city": "HANOI",
  "joined_at": "2026-11-24T09:00:00Z",
  "loyalty_points": 150
}
```

Couchbase manages the **document ID** separately, such as `customer::C002`. `customer_code` is a business customer code; this example assumes the write system guarantees it is unique so it can serve as a secondary sort key.

Entity declaration:

```java
package example.crm;

import java.time.Instant;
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

    @Field("customer_code")
    private String customerCode;

    @Field
    private String email;

    @Field
    private String status;

    @Field
    private String city;

    @Field("joined_at")
    private Instant joinedAt;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    protected Customer() {
        // Constructor for the document mapper.
    }

    // Business constructors and getters/setters omitted.
}
```

Ensure the connection is configured for bucket `app` and the entity maps to the right scope/collection. The entity uses `Instant` to represent timestamps; how the converter writes `Instant` to JSON may differ from the illustrative string format, so inspect actual documents when designing indexes and sort criteria.

**Naming rule:** Derived queries use Java properties `joinedAt` and `customerCode`, whereas SQL++ and indexes use the mapped JSON field names `joined_at` and `customer_code`.

## 3. Same Condition, Different Return Needs

Consider filtering on `status = "ACTIVE"`. The business layer may ask several different questions:

| Requirement | Actual question | Appropriate return type |
| --- | --- | --- |
| Are there any ACTIVE customers? | `true` or `false` | `boolean` with `existsBy...` |
| How many ACTIVE customers are there? | A number | `long` with `countBy...` |
| Get the newest ACTIVE customer | At most one document in order | `Optional<Customer>` with `First`/`Top` and `OrderBy` |
| Get the three newest ACTIVE customers | At most three documents | `List<Customer>` with `Top3` and deterministic sort |
| Display the first page of 20 people | Page contents and total count if needed | `Page<Customer>` and `Pageable` |
| Only need to know if a next page exists | Page contents and has-more flag | `Slice<Customer>` if supported by version, or equivalent strategy |
| Iterate over a known small set | List without pagination | `List<Customer>` |

A repository should declare methods that express **specific needs**, rather than defaulting to `List` out of habit.

## 4. Limiting with `First` and `Top` in Method Names

In Spring Data's derived query grammar, `First` and `Top` are result-limiting keywords. They can take a number such as `Top3` or `First5`. Without a number, the typical intent is limiting to **one** result.

Example:

```java
package example.crm;

import java.util.List;
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    Optional<Customer> findFirstByStatusOrderByJoinedAtDescCustomerCodeAsc(
        String status
    );

    List<Customer> findTop3ByStatusOrderByJoinedAtDescCustomerCodeAsc(
        String status
    );

    List<Customer> findFirst5ByCityOrderByCustomerCodeAsc(
        String city
    );
}
```

How to read `findTop3ByStatusOrderByJoinedAtDescCustomerCodeAsc("ACTIVE")`:

1. `find`: query to retrieve entities.
2. `Top3`: limit to **at most three** results.
3. `ByStatus`: only documents whose `status` equals the argument.
4. `OrderByJoinedAtDesc`: most recent join timestamps first.
5. `CustomerCodeAsc`: when timestamps tie, use ascending code to determine order.

Illustrative SQL++:

```sql
-- Illustrative logic; SQL++ generated by Spring Data Couchbase may differ.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
ORDER BY c.`joined_at` DESC,
         c.`customer_code` ASC
LIMIT 3;
```

**Version note:** `First`/`Top` grammar is a general Spring Data feature. Whether Spring Data Couchbase translates each keyword variant into `LIMIT`, as well as how it interacts with `Sort`/`Pageable`, must be verified on your specific version and tested with real data. Do not assume every Spring Data JPA keyword is supported identically in Couchbase.

### 4.1. Limiting Does Not Create Uniqueness

A method `findFirstByEmail(...)`, if supported, may simply return **one** of several documents sharing a duplicate email. It **does not guarantee** email uniqueness, nor does it detect duplicate errors when used to mask extra rows.

If email must be unique, that is a **write-time data rule** that must be enforced separately. A secondary index on email speeds up lookup but does not itself become a uniqueness constraint.

If you want to retrieve one document by a known **document ID**, use `findById(id)`: that typically uses key-value access, unlike a `First` query on a content field via SQL++.

### 4.2. Limiting to One Without Sorting

```java
Optional<Customer> findFirstByStatus(String status);
```

The intent is to get at most one customer by `status`, yet **which customer is unspecified** when multiple documents match. "First" has no stable meaning without `OrderBy`/`Sort`. The same dataset can return a different document when indexes or execution plans change.

If business logic wants "the earliest registered customer," sort by `joinedAt ASC`, rather than using `First` alone.

## 5. Choosing Single-Result Return Types: `T` and `Optional<T>`

A method with signature:

```java
Optional<Customer> findByEmail(String email);
```

expresses the expectation of **0 or 1 document** for an email. Consumption:

```java
Optional<Customer> result =
    repository.findByEmail("lan@example.test");

Customer customer = result.orElseThrow(
    () -> new IllegalArgumentException("Customer not found")
);
```

`Optional.empty()` represents the case of no document. If multiple documents share the same email and the query **is unbounded**, a single-result return type can throw an error because the result is non-unique. Do not use `Optional` to arbitrarily pick the first element when data can contain multiple matching documents.

A method returning `Customer` directly also expresses a single-result expectation, though how absence is represented (null/exception) depends on the Spring Data API contract and annotations; `Optional<Customer>` is usually clearer at the service boundary.

Distinguish these intents clearly:

| Purpose | Representation |
| --- | --- |
| "This email is guaranteed unique; give me the result if present." | `Optional<Customer> findByEmail(...)` |
| "Get the newest customer in the group, at most one document." | `Optional<Customer> findFirstByStatusOrderByJoinedAtDescCustomerCodeAsc(...)` |
| "Fetch the document with a specific ID." | Inherited `findById(id)` |

Return types are not data-validation mechanisms. If the system treats duplicate emails as an error, enforce and monitor uniqueness in the write flow rather than hiding duplicates with `Top1`.

## 6. `List<Customer>` and Limiting Result Volume

Declaration:

```java
List<Customer> findByStatus(String status);
```

means returning matching customers mapped into a `List`. **It does not impose any automatic safety limit.** If 300,000 documents have status ACTIVE, the application may have to handle a massive result payload.

Cases where `List` makes sense:

- `Top3`/`First5` already limits results at query time.
- Result size is naturally small under controlled data rules.
- The caller passes `Pageable` to set a limit and wants only the content without a total count.

Example when your Spring Data Couchbase version supports a `Pageable` parameter with a `List` return type:

```java
List<Customer> findByStatus(String status, Pageable pageable);
```

Call:

```java
List<Customer> rows = repository.findByStatus(
    "ACTIVE",
    org.springframework.data.domain.PageRequest.of(
        0,
        20,
        org.springframework.data.domain.Sort.by(
            org.springframework.data.domain.Sort.Order.desc("joinedAt"),
            org.springframework.data.domain.Sort.Order.asc("customerCode")
        )
    )
);
```

This is an option when you need only **page data** without total-count metadata. Verify in your actual version that the query creator pushes `LIMIT`/`OFFSET` down to Couchbase rather than fetching everything and slicing the `List` in Java.

### 6.1. Do Not Limit Only After Loading Data

The approach below **does not** solve large query costs:

```java
List<Customer> allActive = repository.findByStatus("ACTIVE");
List<Customer> firstTen = allActive.stream().limit(10).toList();
```

Even though `firstTen` has only 10 items, `allActive` already loaded every matching document. It wastes memory, bandwidth, and query time before Java truncates the list. Limits must be **pushed down into the SQL++ query** when the goal is reducing load on Couchbase.

Similarly, picking `list.get(0)` after loading a full list is not equivalent to server-side `LIMIT 1`.

## 7. `Page<Customer>`: Pagination and Total Result Count

When the UI needs to display "Page 1/25" or "483 customers," `Page<T>` is appropriate because it includes page contents alongside total count metadata.

Repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<Customer> findByStatus(String status, Pageable pageable);
```

**Choose one signature for the same parameter list:** in Section 6, `List<Customer> findByStatus(String, Pageable)` was shown as an **alternative**. Java does not allow the same interface to also declare `Page<Customer> findByStatus(String, Pageable)` differing only by **return type**. When both strategies are needed, rename one method or design separate APIs rather than copying both signatures into one repository.

Call:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Page<Customer> page = repository.findByStatus(
    "ACTIVE",
    PageRequest.of(
        0,
        20,
        Sort.by(
            Sort.Order.desc("joinedAt"),
            Sort.Order.asc("customerCode")
        )
    )
);

List<Customer> rows = page.getContent();
int number = page.getNumber();       // Page index, 0-based.
int size = page.getSize();           // Requested page size.
int returned = page.getNumberOfElements();
long total = page.getTotalElements();
int pages = page.getTotalPages();
boolean next = page.hasNext();
```

`PageRequest.of(0, 20, ...)` requests the first page with a maximum size of 20. If only 7 documents match the condition, `getContent().size()` will be 7 while `getSize()` remains the requested page size.

**Do not confuse:**

- `page.getNumberOfElements()`: number of documents **in the current page**.
- `page.getTotalElements()`: total number of documents **matching the filter**, as counted by the repository.
- `page.getTotalPages()`: number of pages derived from total elements and page size.

### 7.1. Why Can `Page` Be More Expensive Than a Bounded `List`?

To obtain the total record count, the repository typically must execute or derive a **count query** in addition to the data query. The count query may also require an index and consume substantial resources on large datasets.

Illustrative logic for a page:

```sql
-- Query fetching page contents.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
ORDER BY c.`joined_at` DESC,
         c.`customer_code` ASC
LIMIT 20 OFFSET 0;
```

And a corresponding count query:

```sql
SELECT COUNT(1) AS total
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE";
```

This is illustrative SQL++, not a copy of the exact queries auto-generated by Spring Data Couchbase. The framework may add a discriminator, metadata, projections, or optimizations to skip counting in certain situations. If the UI does not need a total count, avoid defaulting every endpoint to `Page`.

### 7.2. Deterministic Ordering Is a Requirement for Pagination

A `Pageable` without `Sort` may apply `LIMIT`/`OFFSET` without guaranteeing order. SQL++ makes no commitment to return documents in ID or insertion order without `ORDER BY`.

Even when sorting by `joinedAt DESC`, multiple documents sharing the same timestamp create an unordered tie group. You need a **tie-breaker** such as `customerCode ASC` that is guaranteed unique and non-missing so page ordering stays deterministic at query time.

If documents are inserted, deleted, or modified between two page fetches, even a deterministic order can still produce duplicates or skipped items due to offset shifts. `Sort` does not automatically create an immutable snapshot across requests.

## 8. `Slice<Customer>`: When You Only Need to Know If a Next Page Exists

In Spring Data modules that support `Slice<T>`, this type returns one page of content plus whether a next page exists **without needing the total count of the entire result set**. Many implementations fetch `pageSize + 1` results to determine `hasNext()` instead of issuing a count query.

Illustrative signature:

```java
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Pageable;

// Verify Slice return-type support on your Spring Data Couchbase version.
Slice<Customer> findByCity(String city, Pageable pageable);
```

Application usage:

```java
Slice<Customer> slice = repository.findByCity(
    "HANOI",
    org.springframework.data.domain.PageRequest.of(
        0,
        20,
        org.springframework.data.domain.Sort.by("customerCode")
    )
);

List<Customer> rows = slice.getContent();
boolean hasNext = slice.hasNext();
```

**Important caveat:** `Slice` is a Spring Data abstraction; support for using `Slice` as the return type of a derived query **must be verified on your current Spring Data Couchbase version**. Do not assume Couchbase repositories automatically apply the `size + 1` optimization like some other Spring Data modules. If `Slice` is unsupported, issue a query limited to `size + 1` through an appropriate SQL++ API and build the `hasNext` response yourself.

| Case | Prefer to consider |
| --- | --- |
| UI displays exact total count and total pages | `Page<T>` |
| "Load more" button only needs to know if more records exist | `Slice<T>` if supported |
| Autocomplete/suggestions needing only the first few matches | `TopN`/`FirstN` or SQL++ `LIMIT` |
| API returning data only, without total-count metadata | Bounded/paged `List<T>` |

## 9. `countBy` and `existsBy`: Do Not Load Entities Just to Compute Stats

Two specialized query types:

```java
long countByStatus(String status);

boolean existsByEmail(String email);
```

Examples:

```java
long activeCount = repository.countByStatus("ACTIVE");

boolean emailPresent =
    repository.existsByEmail("lan@example.test");
```

`countByStatus` returns the **count** of matching documents. `existsByEmail` returns **whether at least one document exists** for the email. Neither should be replaced mechanically with `findByStatus(...).size()` or `findByEmail(...).isPresent()` when query efficiency matters.

Selection guide:

| Only need | API to consider | Reason |
| --- | --- | --- |
| Whether at least one document matches | `existsBy...` | Avoids mapping full entities just to check existence. |
| Total matching documents | `countBy...` | Avoids transferring a large set to Java just to count. |
| One entity by ID | `findById(id)` | Key-value lookup without querying fields. |
| One entity by unique business condition | `Optional<T> findBy...` | Reflects a 0 or 1 result expectation. |
| One entity selected by order | `First`/`Top` with `OrderBy` | Expresses both ordering and limit of one clearly. |

`existsByEmail` **does not** mean email is unique; it only checks existence. If an email is duplicated across multiple documents, `existsByEmail` still simply returns `true` without reporting the duplicate count.

## 10. Test Dataset: `TopN`, `Page`, and Count

Suppose the collection holds these documents:

| ID | `customer_code` | `status` | `joined_at` |
| --- | --- | --- | --- |
| `c01` | C001 | ACTIVE | 2026-11-23T10:00:00Z |
| `c02` | C002 | ACTIVE | 2026-11-24T09:00:00Z |
| `c03` | C003 | ACTIVE | 2026-11-24T09:00:00Z |
| `c04` | C004 | SUSPENDED | 2026-11-25T06:00:00Z |
| `c05` | C005 | ACTIVE | 2026-11-22T18:00:00Z |
| `c06` | C006 | ACTIVE | 2026-11-20T12:00:00Z |

With filter `status = "ACTIVE"` and order `joinedAt DESC, customerCode ASC`:

```text
c02 → c03 → c01 → c05 → c06
```

All results below assume the corresponding method is supported by your Spring Data Couchbase version, documents have consistent types, and indexes are caught up.

| Request | Result |
| --- | --- |
| `findFirstByStatusOrderByJoinedAtDescCustomerCodeAsc("ACTIVE")` | `c02` |
| `findTop3ByStatusOrderByJoinedAtDescCustomerCodeAsc("ACTIVE")` | `c02 → c03 → c01` |
| Page 0, size 2 with corresponding sort | `c02 → c03` |
| Page 1, size 2 with corresponding sort | `c01 → c05` |
| Page 2, size 2 with corresponding sort | `c06` |
| `countByStatus("ACTIVE")` | `5` |
| `countByStatus("SUSPENDED")` | `1` |
| `existsByStatus("ARCHIVED")`, if declared | `false` |

Do not use `Top3` without `OrderBy` if business rules require the three newest documents. When `Top3` returns fewer than three results, that can be completely normal if fewer than three documents match the filter.

### 10.1. Boundary Values to Test

- **No results:** `First` with `Optional` should represent absence as `Optional.empty()` per contract; an empty list or page is not an error.
- **Fewer than N:** `Top3` may return 0, 1, or 2 items, not strictly 3.
- **Exactly N:** the query returns N items, and you cannot infer "whether more data exists" solely from the list having size N.
- **More than N:** `Top3` must return at most 3; which 3 are chosen depends on `OrderBy`.
- **Tied sort values:** a secondary key must be used.
- **Deleted or TTL-expired documents:** total counts and results can change across calls.

## 11. How Should `LIMIT` and `OFFSET` in SQL++ Be Understood?

SQL++ provides `LIMIT` to cap returned rows and `OFFSET` to skip rows. Example:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
ORDER BY c.`joined_at` DESC,
         c.`customer_code` ASC
LIMIT 20 OFFSET 40;
```

The intent is to retrieve the page starting at offset 40, up to the next 20 documents in the defined order. Spring Data applications typically express this as `PageRequest.of(2, 20, sort)` because page numbers are 0-based.

Distinguish the two clauses:

- `LIMIT 20`: at most 20 documents **returned by this query**.
- `OFFSET 40`: skips 40 documents in the filtered/sorted set to reach the page start; it **does not** make the query "read only 20 documents from the index" at constant cost.

Large offsets can become resource-intensive because the Query Service still has to identify and walk past the preceding items before the target position. For traversing very large datasets, consider continuation-key (*keyset*) pagination using the sort values from the end of the previous page, if product requirements allow.

### 11.1. How Does Keyset Differ from Offset?

With `ORDER BY joined_at DESC, customer_code ASC`, the next page can continue from the last pair of the previous page `($lastJoinedAt, $lastCode)` using the illustrative condition:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND (
       c.`joined_at` < $lastJoinedAt
       OR (
         c.`joined_at` = $lastJoinedAt
         AND c.`customer_code` > $lastCode
       )
  )
ORDER BY c.`joined_at` DESC, c.`customer_code` ASC
LIMIT $pageSize;
```

With descending timestamps, subsequent documents have a smaller `joined_at`; when timestamps tie, a larger ascending code comes next. This pattern requires both keys to have consistent types, no null/missing values, and business-unique codes.

Short derived query names cannot conveniently express complex keyset conditions. Use `@Query`/`CouchbaseTemplate` with version-appropriate parameter binding and projection metadata, or scrolling APIs genuinely supported and verified in your Spring Data Couchbase version.

## 12. Indexes for Filtering, Sorting, and Limiting

`LIMIT 10` does not guarantee a lightweight query if the backend must scan and sort hundreds of thousands of documents to determine which 10 to return. Indexes must be designed for **both filter conditions and ordering**.

Suppose Spring Data's SQL++ includes a `_class` type-discriminator condition. An illustrative index:

```sql
CREATE INDEX ix_customers_type_status_joined_code
ON `app`.`crm`.`customers` (
    `_class`,
    `status`,
    `joined_at` DESC,
    `customer_code` ASC
);
```

This index can support the query:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`_class` = "example.crm.Customer"
  AND c.`status` = "ACTIVE"
ORDER BY c.`joined_at` DESC, c.`customer_code` ASC
LIMIT 10;
```

**Note:** This is an illustration. Spring Data Couchbase may configure a different discriminator, alter projections, or not emit `_class` exactly like the example. Compare against the actual SQL++, real JSON documents, and existing indexes before creating or selecting indexes.

Practical guidelines:

1. Equality filter fields typically belong before sort keys in a composite index, though optimal order depends on workload.
2. `ASC`/`DESC` direction in the index can affect whether the Query Service can avoid an explicit sort stage.
3. An index on `(status, joined_at)` is not automatically optimal for querying all documents sorted solely by `joined_at`.
4. Some indexes may exclude documents missing a key field depending on configuration and version; verify correctness when `joined_at` can be `MISSING`.
5. New indexes add write, storage, and operational cost. Do not create separate indexes for `Top1`, `Top3`, and `Top10` if they share the same access path.

### 12.1. `EXPLAIN` and Verification

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
ORDER BY c.`joined_at` DESC,
         c.`customer_code` ASC
LIMIT 10;
```

When evaluating for real, include predicates/discriminators generated by Spring Data. Check which index is used, whether sort/fetch stages occur, scanned item counts, `OFFSET` cost, and actual latency on representative data.

Do not check only "did the query return 10 documents?"; a query that returns the right 10 rows by scanning millions of documents may still fail production load.

## 13. Reactive Returns: `Mono`, `Flux`, and Client-Side Limit Traps

With a Spring Data Couchbase reactive repository:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Mono<Customer> findById(String id);

    // Verify First/Top support on your specific reactive version.
    Mono<Customer> findFirstByStatusOrderByJoinedAtDescCustomerCodeAsc(
        String status
    );

    Flux<Customer> findTop3ByStatusOrderByJoinedAtDescCustomerCodeAsc(
        String status
    );

    Flux<Customer> findByStatus(String status);
}
```

`Mono<Customer>` represents at most one entity, while `Flux<Customer>` represents a stream of potentially many entities. **Reactive return types do not automatically limit document counts on the Couchbase side.**

Consider:

```java
Flux<Customer> firstThree =
    reactiveRepository.findByStatus("ACTIVE").take(3);
```

`take(3)` is a Reactor operator on the publisher. It may stop requesting more items or cancel the subscription depending on the pipeline, but **must not be treated as proof that SQL++ had `LIMIT 3`**. The Query Service may already have planned or begun producing a large stream. When the primary goal is query optimization, prefer an API that pushes the limit **into the query** before consuming the `Flux`.

Similarly, `Mono<Customer>` on an unbounded/non-unique field query does not replace a 0..1 data rule. Use `findById` when the key is known, or use a query with explicit limits and sorting.

Do not call `block()` inside a reactive web flow unless you have an intentional blocking-isolation design.

## 14. Projections and Streaming: Reducing Data Beyond Row Count

Besides limiting **document count**, an API can reduce data transfer by retrieving only **needed fields**. For example, an autocomplete box may need only code, name, and city rather than the whole document.

In Spring Data, certain projection or DTO interface forms are supported depending on module and version. However, declaring a non-entity return type **does not automatically guarantee Couchbase fetches only those fields**. Inspect actual projections, metadata mapping, and generated SQL++.

An illustrative SQL++ query:

```sql
SELECT c.`customer_code` AS customerCode,
       c.`display_name` AS displayName,
       c.`city` AS city
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
ORDER BY c.`joined_at` DESC,
         c.`customer_code` ASC
LIMIT 10;
```

The example returns a smaller payload in both **field count** and **row count**. To map to DTOs or projections via `@Query` or `CouchbaseTemplate`, follow the projection/binding conventions of your specific Spring Data Couchbase version.

Some Spring Data modules allow `Stream<T>` return types for sequential consumption. Do not assume that applies to Couchbase without verifying support and resource-cleanup requirements. Even when streaming is supported, **streaming does not equate to SQL++ `LIMIT`**: the two concerns must be designed separately.

## 15. `NULL`, `MISSING`, TTL, and Consistency Affect Result Sets

### 15.1. Documents with Missing or Mismatched Sort Fields

If a document lacks `joined_at` or has `joined_at = null`, `ORDER BY joined_at DESC` execution order may conflict with expectations of "newest." If the field mixes ISO 8601 strings and numeric timestamps, sort results may also violate chronological order.

Normalize data or use explicit SQL++ expressions, and check indexes accordingly. In production, a `Top3` sorting over mismatched types can return the wrong "three newest records," even though the returned count is three.

### 15.2. TTL Changes Total Counts

Documents with TTL expire over time. Suppose `countByStatus("ACTIVE")` returns 5, and one document expires before the UI requests the next page: total counts and lists can shrink. This is not necessarily a repository or pagination bug, but a property of time-varying data.

If the application requires an immutable report, design a snapshot or historical data source; `Page` and `Top` do not by themselves preserve a frozen snapshot.

### 15.3. Query Index Consistency

```text
save(customer)             -> key-value write succeeds
findById(customer.id)      -> read by document ID
findTop3ByStatus...()      -> SQL++ query via index
```

The Query Service and indexes can lag behind the key-value path. Right after writing a new customer with the largest `joined_at`, a `Top3` field query may **not yet include the new document** under normal query consistency levels.

If business logic requires immediately reading the newly written result, consider an appropriate query scan consistency level—such as `REQUEST_PLUS` equivalent if supported by your API version—or design access by ID. Stronger consistency can increase latency. Do not confuse "correct ordering" with "seeing every latest write."

### 15.4. CAS and Transactions

- **CAS/optimistic locking:** If `joinedAt`, `status`, or `customerCode` are updated concurrently, detect write conflicts with an appropriate concurrency mechanism. `findTop3...` results do not lock the returned documents.
- **Transactions:** Separate `Page`, `countBy`, and `Top` calls do not automatically participate in a shared transaction or snapshot. Do not assume `totalElements` and individual pages always reflect an immutable global state, especially under continuous writes.
- **Scope/collection:** If repositories and indexes point to different namespaces, queries can return empty, run slowly, or read wrong data. Verify bucket/scope/collection mappings before tuning limits.

## 16. Practice: Choose the Right API for Each Requirement

Use the `c01`–`c06` dataset from Section 10. For ACTIVE customers, the order `joinedAt DESC, customerCode ASC` is:

```text
c02 → c03 → c01 → c05 → c06
```

**Exercise A — Need only the single newest ACTIVE customer.**

```java
Optional<Customer> findFirstByStatusOrderByJoinedAtDescCustomerCodeAsc(
    String status
);
```

Called with `"ACTIVE"` → expect `c02`. Because `c02` and `c03` share the same date, code `C002` precedes `C003`.

**Exercise B — Get the three newest customers for a widget.**

```java
List<Customer> findTop3ByStatusOrderByJoinedAtDescCustomerCodeAsc(
    String status
);
```

Result `c02 → c03 → c01`, without loading all five ACTIVE customers and slicing in Java.

**Exercise C — Display page 2, two people per page.**

```java
PageRequest.of(
    1,
    2,
    Sort.by(
        Sort.Order.desc("joinedAt"),
        Sort.Order.asc("customerCode")
    )
);
```

Because pages are 0-indexed, this is the second page. Expected result `c01 → c05`. When returning `Page` on a stable dataset, `totalElements` is 5 and `totalPages` is 3.

**Exercise D — Existence check.** If you only need to know whether any ARCHIVED customers exist, choose `existsByStatus("ARCHIVED")` (after declaring the signature) rather than fetching a list and calling `isEmpty()`.

**Exercise E — Statistics.** If the UI only needs the total number of ACTIVE customers, choose `countByStatus("ACTIVE")` instead of calling `findByStatus(...).size()` on large data.

**Exercise F — Loading more after the first page.** If the UI only has a "Load more" button, evaluate `Slice` on your Couchbase version or a `LIMIT size+1` query managing the `hasNext` flag manually. You do not always need `Page` with an expensive count query.

**Exercise G — Paginating while data changes.** Suppose a user opens page 1, and a new document is inserted at the top of the list before page 2 is requested. Explain why offset pagination can return duplicates or skip documents even with a tie-breaker `Sort`. Propose a keyset cursor if sequential traversal fits the product, along with consistency and snapshot cutoff rules if a fixed snapshot is required.

### Pre-Implementation Checklist

| Question | Consequence if overlooked |
| --- | --- |
| Does the business need at most one, at most N, or a page? | May load many unnecessary documents. |
| Is `OrderBy`/`Sort` clearly specified? | `First`/`Top` can pick arbitrary records. |
| Is there a unique, non-missing secondary key? | Pages can shift unpredictably when timestamps tie. |
| Does `Optional` reflect a uniqueness expectation? | May hide data bugs or fail on multiple results. |
| Does `Page` genuinely need a total count? | Count queries can add substantial load. |
| Are `Slice`/`Top` supported in your Couchbase version? | Query creator may not generate `LIMIT` as expected. |
| Is the limit enforced in SQL++ rather than only in Java/`Flux`? | Client-side limiting does not necessarily save Query Service resources. |
| Are page size, offset, and sort bounded? | Users could trigger overly expensive queries. |
| Does an index support `WHERE + ORDER BY + LIMIT`? | Returning 10 rows may still scan/sort huge sets. |
| Are `NULL`/`MISSING`/timestamp formats consistent? | Wrong "newest" results and broken page boundaries. |
| Is index lag after `save` acceptable? | TopN/pages may briefly miss newly saved documents. |
| Does data have TTL or concurrent updates between pages? | Counts and item positions can shift. |

## 17. Key Takeaways

**`First`/`Top`** express result limits in method names, **`Optional`** expresses a single-result expectation, **`List`** returns a collection of entities, **`Page`** serves pagination needing total counts, and **`countBy`** and **`existsBy`** return exact summary values needed. `Slice` is conceptually useful when total counts are unnecessary, though support must be verified in your specific Spring Data Couchbase version. In reactive code, `Mono`/`Flux` do not imply SQL++ `LIMIT`.

A properly bounded query requires **filter conditions**, **deterministic ordering**, **limits pushed down to Couchbase**, and **appropriate indexes**. Avoid slicing a `List` after loading it, avoid `Top1` to hide duplicate data, and never assume a `Page` is an immutable snapshot of changing data. When keyset pagination, custom projections, optimized counts, or complex queries are required, use `@Query`/`CouchbaseTemplate` and inspect actual SQL++ with `EXPLAIN`.
