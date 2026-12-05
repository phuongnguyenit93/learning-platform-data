# first, one, all, count, and exists

In Spring Data Commons fluent queries, configuring search criteria and choosing how to receive results are two distinct tasks. The same search criteria can be used to fetch the first element, require at most one element, fetch a list, count elements, or simply check whether any match exists.

The five operations `first()`, `one()`, `all()`, `count()`, and `exists()` express those five intents. Choosing the right operation helps your code state the business contract clearly, handle empty results properly, and avoid loading unnecessary data.

## 1. Scope and Objectives

This lesson focuses on synchronous fluent queries—specifically `FluentQuery.FetchableFluentQuery`—used through the `QueryByExampleExecutor.findBy` callback.

After this lesson, you can:

- Distinguish fetching the first element from requiring a unique result.
- Predict behavior when 0, 1, or multiple records match.
- Choose the proper return type among `Optional<T>`, `List<T>`, `long`, and `boolean`.
- Use `Sort` to define the business meaning of the first element.
- Understand why an existence check does not replace uniqueness constraints during writes.
- Identify which parts of the contract belong to Commons and which execution details depend on the storage module.

The examples use QBE to supply criteria. Other fluent interfaces—especially reactive APIs—have different return types and execution models; do not apply the synchronous return-type table in this lesson verbatim to every API.

The examples do not configure a result limit through a separate option. When reading documentation for another version or API that includes limiting capabilities, verify the contract of the exact operation in use.

## 2. Query Criteria and Terminal Operations

QBE takes a probe and an `ExampleMatcher` to determine matching records. A fluent query lets you add configuration such as sorting, then select a terminal operation:

```java
Optional<Customer> result = customerRepository.findBy(
    example,
    query -> query
        .sortBy(sort)
        .first()
);
```

Three parts should be distinguished:

1. `example` determines the matching set of records.
2. `sortBy(sort)` determines the order in which results are retrieved.
3. `first()` chooses the execution mode and return value shape.

The callback must return the executed result such as an `Optional`, list, count, or boolean. Do not return the fluent query object outside the callback for continued use later.

A callback should express one clear read requirement. Multiple terminal calls inside the same callback do not automatically constitute a single query or a shared data snapshot.

## 3. Preparing the Example

### 3.1. Domain and Repository

Assume the application has a `Customer` domain type with the following properties:

| Property | Java Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique identifier |
| `displayName` | `String` | Display name |
| `email` | `String` | Email used in lookup examples |
| `country` | `String` | Country code |

The domain class has getters, setters, and mapping appropriate for the module in use. Reference properties are not pre-populated when creating a fresh probe.

The repository declares QBE capability:

```java
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends Repository<Customer, Long>,
                QueryByExampleExecutor<Customer> {
}
```

The storage module must support QBE and the corresponding fluent execution. `Repository` is a marker interface; the declaration above does not automatically add all CRUD methods.

### 3.2. Creating Criteria to Search by Country

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setCountry("VN");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnoreNullValues();

Example<Customer> example = Example.of(probe, matcher);
```

The remaining properties are null and therefore ignored. If a real domain class has primitive fields or pre-initialized values, control them carefully to avoid introducing unintended criteria.

In the following code snippets:

- `customerRepository` is the repository configured by the application.
- `example` is the condition searching for country `VN`.
- Matching on the country code is assumed to fit the module's mapping and matcher.
- The snippets represent alternative usage patterns and do not need to be invoked sequentially together.

### 3.3. Sample Data

| id | displayName | email | country |
| --- | --- | --- | --- |
| 101 | An | shared@example.test | VN |
| 102 | An | shared@example.test | VN |
| 103 | Binh | binh@example.test | TH |
| 104 | Chi | chi@example.test | VN |

There are three customers in `VN`, one customer in `TH`, and no customers in `JP`. Duplicate emails across two records are kept intentionally to illustrate behavior when data is not unique.

## 4. Contract Table of the Five Operations

In the synchronous fluent query under discussion:

| Operation | Return Type | No Results | One Result | Multiple Results |
| --- | --- | --- | --- | --- |
| `first()` | `Optional<T>` | `Optional.empty()` | That element | First element in query order |
| `one()` | `Optional<T>` | `Optional.empty()` | That element | Throws `IncorrectResultSizeDataAccessException` |
| `all()` | `List<T>` | Empty list | Single-element list | List of all matching results |
| `count()` | `long` | `0L` | `1L` | Number of matching elements |
| `exists()` | `boolean` | `false` | `true` | `true` |

The most common point of confusion is that `one()` does not require a result to exist. It requires **no more than one result**. Absence of data is still represented by `Optional.empty()`.

If business logic requires exactly one element, combine `one()` with handling for an empty `Optional`.

## 5. first(): Fetching the First Element

### 5.1. Defining What “First” Means

```java
import java.util.Optional;

import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("displayName"),
    Sort.Order.asc("id")
);

Optional<Customer> firstCustomer =
    customerRepository.findBy(
        example,
        query -> query
            .sortBy(sort)
            .first()
    );
```

With the sample dataset, the result is customer `101`:

- Only records with country `VN` participate.
- `An` comes before `Chi` under the example's assumed collation.
- The two records named `An` are ordered by ascending `id`.

Names in `Sort` are domain property names like `displayName`, not storage column names or getter names.

### 5.2. Without Sort, There Is No Stable Business Selection

```java
Optional<Customer> anyFirst =
    customerRepository.findBy(example, query -> query.first());
```

This snippet expresses fetching the first element in whatever order the data store returns results, without specifying whether that means the youngest customer, newest customer, or lowest ID.

Do not infer an ordering guarantee from the output of a single run. If business logic says “most recent record”, the domain needs an appropriate timestamp property and the query needs to sort descending by that property, adding a tie-breaker key when needed.

Adding a unique key at the end of the sort order breaks ties among records with equal sort values. It does not lock the data and does not guarantee results remain unchanged if data changes between calls.

### 5.3. first Does Not Confirm Data Uniqueness

With two records sharing the same email, `first()` still returns one record. That is the right behavior when business logic intentionally picks a representative result.

However, if email must be unique, using `first()` can mask duplicate data. To detect multiple matches, you need the contract of `one()` together with appropriate data constraints.

## 6. one(): Requiring at Most One Result

### 6.1. Valid Case

Suppose a probe filters by country `TH`:

```java
Customer thailandProbe = new Customer();
thailandProbe.setCountry("TH");

Example<Customer> thailandExample = Example.of(
    thailandProbe,
    ExampleMatcher.matchingAll().withIgnoreNullValues()
);

Optional<Customer> uniqueCustomer =
    customerRepository.findBy(
        thailandExample,
        query -> query.one()
    );
```

With the sample data, the `Optional` contains customer `103`. If the country is changed to `JP`, the result is an empty `Optional`.

### 6.2. Multiple Results Are a Cardinality Error

With `example` for country `VN`:

```java
Optional<Customer> uniqueCustomer =
    customerRepository.findBy(example, query -> query.one());
```

Three records match, so the query does not pick an arbitrary element. It throws `org.springframework.dao.IncorrectResultSizeDataAccessException`.

Sorting does not make duplicate matches unique:

```java
customerRepository.findBy(
    example,
    query -> query
        .sortBy(Sort.by("id"))
        .one()
);
```

If the criteria still match multiple records, the `one()` contract is still violated. To pick the leading element, use `first()`; to verify result uniqueness, keep `one()`.

### 6.3. Distinguishing Missing Data from Duplicate Data Errors

If business logic requires finding a customer, you can convert an empty `Optional` into an application error:

```java
Customer customer = customerRepository.findBy(
    thailandExample,
    query -> query.one()
).orElseThrow(
    () -> new IllegalStateException("Customer not found")
);
```

The two distinct situations remain separate:

- No results: handled by `orElseThrow`.
- Multiple results: cardinality error thrown when executing `one()`.

Do not catch the multiple-results error and turn it into `Optional.empty()`, because that reports duplicate data as data not found.

Choosing business exceptions and mapping them to API responses belongs to application design; the example only illustrates separating the two cases.

## 7. all(): Fetching the List of Matching Results

```java
import java.util.List;

List<Customer> customers =
    customerRepository.findBy(
        example,
        query -> query
            .sortBy(sort)
            .all()
    );
```

With the sample data, the list contains IDs `101`, `102`, and `104` in the chosen order.

If no records match, `all()` returns an empty list. Therefore, handle missing data with `isEmpty()` without relying on `null`:

```java
if (customers.isEmpty()) {
    // Handle the case where no matching customers exist.
}
```

In this unbounded example, `all()` fetches the entire matching result set and builds a list. Do not use this operation on a potentially large dataset just to grab one element, check existence, or count.

In particular, the following pattern has two problems:

```java
Customer first = customerRepository.findBy(
    example,
    query -> query.all()
).get(0);
```

- It may load the entire list when only one element is needed.
- It throws an index out-of-bounds error if the list is empty.

`first()` expresses the need accurately and returns an `Optional` to represent the empty case.

When the UI needs pages, use a pagination operation supported by the module instead of calling `all()` and slicing the list in memory.

## 8. count(): Getting the Count Without Loading a List

```java
long total = customerRepository.findBy(
    example,
    query -> query.count()
);
```

With the `VN` country filter in the sample dataset, `total` equals `3L`.

The return type is `long`. If an API layer or another data structure only accepts `int`, handle potential overflow before casting.

Compare with counting via a list:

```java
int totalAfterLoading = customerRepository.findBy(
    example,
    query -> query.all()
).size();
```

The second approach requires fetching and materializing the elements before checking list size. If you only need the count, use `count()` so the implementation can execute a count appropriate for the data store.

Do not assert that every module emits SQL `COUNT(*)`: a module may use SQL, a document store count command, or another mechanism. Even a dedicated count query can be expensive on large datasets.

Ordering is not needed to answer how many records match. The count example does not call `sortBy`; do not rely on sorting to alter the meaning of a count.

## 9. exists(): Answering Only Yes or No

```java
boolean found = customerRepository.findBy(
    example,
    query -> query.exists()
);
```

Result:

- At least one matching record: `true`.
- No matching records: `false`.

If the business question is simply “Are there any customers in VN?”, `exists()` expresses that requirement better than either of these alternatives:

```java
boolean foundByCounting = customerRepository.findBy(
    example,
    query -> query.count()
) > 0;

boolean foundByLoading = !customerRepository.findBy(
    example,
    query -> query.all()
).isEmpty();
```

Counting asks for an exact numeric total. Fetching a list asks to load the elements. Both ask for more information than a yes/no check requires.

`exists()` gives the implementation an opportunity to choose an appropriate existence-checking strategy. It does not guarantee every module runs the same command, always stops after exactly one record, or is always faster in every scenario. Actual efficiency depends on the implementation, criteria, indexes, and data store.

## 10. Applying one and exists to Email Lookups

### 10.1. Email Lookup with a Uniqueness Contract

Example of a method inside a service provided with `customerRepository`:

```java
public Optional<Customer> findUniqueByEmail(String email) {
    if (email == null || email.isBlank()) {
        throw new IllegalArgumentException(
            "Search email must not be blank"
        );
    }

    Customer probe = new Customer();
    probe.setEmail(email);

    ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withMatcher(
            "email",
            ExampleMatcher.GenericPropertyMatchers.exact()
        );

    Example<Customer> example = Example.of(probe, matcher);

    return customerRepository.findBy(
        example,
        query -> query.one()
    );
}
```

This snippet uses Java 11+ `String.isBlank()`, along with the `Optional`, `Example`, and `ExampleMatcher` imports introduced earlier.

Define the application's email rules upfront, including normalization, case sensitivity, and store collation. Matching rules in the query and uniqueness rules in storage must be consistent.

With the sample data, searching for `shared@example.test` under the stated matching rule encounters two results and `one()` throws a cardinality error. Searching for `chi@example.test` returns customer `104`.

Validating the email input prevents a null value from being ignored by the matcher, which would turn a specific lookup into an unintended broad query.

### 10.2. Checking Email Existence Does Not Guarantee a Valid Creation

Suppose the processing flow is:

```text
1. exists(email) returns false
2. Create a customer with that email
```

Two concurrent requests can both execute step 1 before either completes step 2. Both observe non-existence, then both attempt to write.

Therefore:

- `exists()` is useful for early feedback or UI messaging.
- It does not create a uniqueness constraint and does not lock the window between checking and writing.
- If business rules require uniqueness, you need an enforcement mechanism appropriate for the data store, such as a unique constraint or unique index with the right scope and comparison rules.
- The write path still needs to handle store rejections caused by uniqueness conflicts.

Similarly, `one()` checks the cardinality of the read result at execution time. It does not replace mechanisms that prevent duplicate data in the future.

## 11. Choosing Operations by Business Question

| Question | Appropriate Operation | Reason |
| --- | --- | --- |
| Who is the leading customer under an order? | `sortBy(...).first()` | Deliberately picks one element while allowing multiple matches |
| Which single customer (at most) matches this lookup key? | `one()` | Detects when multiple results exist |
| Must match exactly one customer | `one()` plus handling empty `Optional` | Separates no-duplicates requirement from must-exist requirement |
| Who are all customers in a small result set? | `all()` | Needs the list of elements |
| How many customers match? | `count()` | Needs only the count |
| Do any matching customers exist? | `exists()` | Needs only a boolean |

Do not choose `one()` merely because a screen only has space to display one customer. Clarify whether data is allowed to have multiple matches with the UI showing one, or whether multiple matches constitute a business violation.

## 12. The Same Example Does Not Create the Same Observation Point

The calls below are separate executions:

```java
boolean found = customerRepository.findBy(
    example,
    query -> query.exists()
);

long total = customerRepository.findBy(
    example,
    query -> query.count()
);
```

You cannot deduce that if `found == true` then `total` in the subsequent call is guaranteed to be greater than `0`, if data can be deleted between the two reads.

Similarly, after `count()` returns a value, a subsequent `all()` call may return a list of a different size if data changes.

If business logic needs results consistent with the same snapshot, you must consider transactions, isolation, and store capabilities. Merely placing two operations inside the same callback or the same Java method does not provide that consistency; even a transaction requires an appropriate isolation level.

Do not call `exists()` before every `first()` call to avoid an empty `Optional`. `first()` already represents the empty case directly, whereas the pre-check adds an extra read and still leaves a window where data can change.

## 13. Projections and Module Support Limits

These five operations belong to the fluent query contract, while implementations are provided by specific Spring Data modules.

If the module supports projections, you can switch the element type before the fetch operation:

```java
public interface CustomerSummary {
    Long getId();
    String getDisplayName();
}
```

```java
Optional<CustomerSummary> summary =
    customerRepository.findBy(
        example,
        query -> query
            .as(CustomerSummary.class)
            .sortBy(sort)
            .first()
    );
```

In this case, the `Optional` holds a `CustomerSummary` instead of a `Customer`. The contract for picking the first element remains the intent of `first()`.

Changing the result shape does not mean checking uniqueness of a displayed value. If multiple customers share the same name, a projection containing only the name does not turn those customers into a single unique customer. Do not use `one()` as a count of distinct name values.

Before applying this in practice:

- Verify that the Commons version used by your project provides the corresponding API.
- Confirm whether the repository and module support fluent QBE.
- Verify supported projection types, sort paths, and matching semantics.
- Observe actual execution if you need to confirm the efficiency of `first`, `count`, or `exists`.

Do not assume every module uses SQL or that a single projection form works across all data stores. Query count, limiting behavior, counting strategy, and existence-check strategy are implementation details.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `first()` to verify uniqueness | Duplicate data can be masked | Use `one()` for an at-most-one contract |
| Using `one()` to pick any single record | Errors when multiple results exist | Use `first()` with an appropriate sort order |
| Assuming `one()` guarantees data exists | Missing handling for empty `Optional` | Add absence handling in the application layer |
| Calling `all().get(0)` | Excessive loading and error on empty list | Use `first()` |
| Calling `all().size()` just to count | Loads unnecessary elements | Use `count()` |
| Calling `count() > 0` just to check existence | Requests a full count when only a boolean is needed | Use `exists()` |
| Calling `first()` without ordering while expecting the newest record | Result is undefined in business terms | Add `Sort` on an appropriate property |
| Catching multiple-results error and returning empty `Optional` | Conflates duplicate data with not found | Preserve or map cardinality errors explicitly |
| Checking `exists` and treating it as a uniqueness guarantee on write | Concurrent race conditions can occur | Enforce uniqueness via the appropriate storage mechanism |

## 15. Self-Check Exercises

Using the sample dataset and the sort order `displayName ASC, id ASC`:

1. For country `VN`, which record does `first()` return?
2. For country `VN`, what does `one()` return?
3. For country `TH`, how do the results of all five operations compare?
4. For country `JP`, does `one()` throw an error because there is no data?
5. If two customers share the same email but the application uses `first()`, what goes unnoticed?
6. If you only need to know whether any customers exist in `VN`, why should you choose `exists()`?
7. If `exists(email)` returns `false`, can you guarantee another request has not created that email before the subsequent write step?

Suggested answers:

1. An `Optional` containing customer `101`.
2. Throws `IncorrectResultSizeDataAccessException` because three customers match.
3. `first` and `one` return an `Optional` containing customer `103`; `all` returns a single-element list; `count` returns `1L`; `exists` returns `true`.
4. No. It returns `Optional.empty()`.
5. The multiple-matches condition goes undetected under `first()`'s contract.
6. It accurately expresses the yes/no requirement without requesting a list or total count.
7. No. A uniqueness enforcement mechanism and concurrency handling appropriate to the data store are required.

Choose the terminal operation based on the business information actually needed: one ordered element, at most one element, a list, a count, or existence. Then explicitly handle empty results, multiple results, and data changes between reads.
