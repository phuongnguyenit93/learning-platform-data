# Finding One or Many Results, Counting, and Checking Existence

When integrating Querydsl with Spring Data, a `Predicate` expresses the search condition, while the repository method decides how results are received. The same condition can be used to find at most one object, fetch multiple objects, count matches, or simply check whether data exists.

In Spring Data Commons, `QuerydslPredicateExecutor<T>` provides common contracts for these needs. Choosing the right method helps the application detect non-unique data, handle empty cases explicitly, and avoid fetching more data than the business logic requires.

## 1. Objectives and Scope

After this lesson, you will be able to:

- Build predicates using Q-types and pass them to a repository.
- Distinguish `findOne`, `findAll`, `count`, and `exists`.
- Predict return types and behavior when there are 0, 1, or multiple results.
- Sort and paginate result sets when supported by the module.
- Preserve a `false` criterion when building predicates from optional filters.
- Recognize the limitations of existence checks and uniqueness requirements.

This lesson focuses on the synchronous `QuerydslPredicateExecutor` API in Commons. The specific store module must support the corresponding Querydsl integration. Simply adding this interface to any repository does not guarantee an executable implementation exists.

Examples assume Q-types have already been generated properly and dependencies are configured in the project. This lesson does not cover running the code generator or build configuration. The logical expressions described do not assert that every module generates identical SQL.

## 2. Predicate Decides the Condition, Executor Decides the Result Shape

Example:

```java
Predicate inVietnam = customer.country.eq("VN");
```

The expression above describes the condition that country equals VN. It has not yet chosen whether to return one customer, a list of customers, a count, or a boolean.

The following calls share the same condition but have different contracts:

```java
customerRepository.findOne(inVietnam);
customerRepository.findAll(inVietnam);
customerRepository.count(inVietnam);
customerRepository.exists(inVietnam);
```

A predicate does not execute a query when created. Calling the repository is what requests the implementation to perform the corresponding operation.

Be sure to use the right `Predicate` type:

```java
import com.querydsl.core.types.Predicate;
```

This is not `java.util.function.Predicate<T>`. Java's predicate tests an object in Java code, whereas Querydsl's Predicate is an expression structure that an adapter translates into a suitable query.

## 3. Preparing the Domain, Q-type, and Repository

### 3.1. Domain Used in the Examples

Suppose `Customer` has properties properly mapped to the data store:

| Property | Java Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique identifier |
| `displayName` | `String` | Display name |
| `email` | `String` | Lookup email |
| `country` | `String` | Country code |
| `active` | `boolean` | Activation status |

The domain class has getters and the components required by the module. The corresponding Q-type is assumed to be `QCustomer`, with default variable `QCustomer.customer`.

```java
QCustomer customer = QCustomer.customer;
```

Paths like `customer.country` and `customer.active` represent domain properties. If a property is renamed and the Q-type is regenerated, many stale reference errors can be caught at compile time. That does not replace verifying mapping or store execution capabilities.

### 3.2. Repository

```java
import org.springframework.data.repository.Repository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface CustomerRepository
        extends Repository<Customer, Long>,
                QuerydslPredicateExecutor<Customer> {
}
```

`Repository` is a marker interface. The example only declares Querydsl querying capability and does not implicitly add all CRUD methods.

Subsequent code snippets assume an application-provided `customerRepository`, along with the `customer` variable and appropriate Querydsl imports.

### 3.3. Sample Dataset

| id | displayName | email | country | active |
| --- | --- | --- | --- | --- |
| 101 | An | shared@example.test | VN | true |
| 102 | An | shared@example.test | VN | false |
| 103 | Binh | binh@example.test | TH | true |
| 104 | Chi | chi@example.test | VN | true |
| 105 | Dung | dung@example.test | VN | false |

Country VN has four customers, TH has one customer, and JP has zero customers. Two records share the same email intentionally to illustrate multiple-result errors.

## 4. Contract of the Four Primary Methods

| Method | Return Type on Commons Interface | No Results | One Result | Multiple Results |
| --- | --- | --- | --- | --- |
| `findOne(predicate)` | `Optional<T>` | Empty Optional | Optional containing the object | Throws `IncorrectResultSizeDataAccessException` |
| `findAll(predicate)` | `Iterable<T>` | Iterable with no elements | One element | Matching elements |
| `count(predicate)` | `long` | `0L` | `1L` | Matching count |
| `exists(predicate)` | `boolean` | `false` | `true` | `true` |

Methods accepting a predicate require a non-null argument. Do not use null as a "no filter" convention when the contract does not allow it.

In particular, `findOne` does not mean "get the first element." It means the query allows at most one result.

## 5. findOne: Lookup with an At-Most-One-Result Contract

### 5.1. Exactly One Result

```java
import java.util.Optional;

Predicate inThailand = customer.country.eq("TH");

Optional<Customer> result =
    customerRepository.findOne(inThailand);
```

With the sample data, the Optional contains customer 103.

A common business case is looking up by a code that the application expects to be unique. That expectation must align with actual conditions and the store's data-integrity guarantees.

### 5.2. No Results

```java
Predicate inJapan = customer.country.eq("JP");

Optional<Customer> result =
    customerRepository.findOne(inJapan);
```

The result is `Optional.empty()`, not a Customer with null fields.

If business logic requires existence, handle the Optional explicitly:

```java
Customer required = customerRepository.findOne(inJapan)
    .orElseThrow(() -> new IllegalStateException(
        "Customer not found"
    ));
```

The exception above only illustrates an application error. A project can use an appropriate business exception type and map it to an API response at the corresponding layer.

### 5.3. Multiple Results

```java
Predicate inVietnam = customer.country.eq("VN");

Optional<Customer> result =
    customerRepository.findOne(inVietnam);
```

Because four customers match, the call throws `org.springframework.dao.IncorrectResultSizeDataAccessException`. It does not arbitrarily return customer 101.

Similarly:

```java
Predicate sharedEmail = customer.email.eq(
    "shared@example.test"
);

customerRepository.findOne(sharedEmail);
```

Two customers with the same email violate the at-most-one-result contract.

Do not catch the multiple-results error and turn it into an empty Optional. That turns duplicate data into a "not found" signal, losing information that needs attention.

If business rules genuinely allow multiple results and you only want to pick one record according to an order, use a module-appropriate "first element" or pagination mechanism. Do not use `findOne` to hide the rest of the result set.

## 6. findAll: Fetching Multiple Results

### 6.1. Receive the Proper Iterable Type

```java
Predicate inVietnam = customer.country.eq("VN");

Iterable<Customer> customers =
    customerRepository.findAll(inVietnam);

for (Customer result : customers) {
    System.out.println(result.getId());
}
```

At the Commons interface level, the return type is `Iterable<Customer>`. Do not cast or assign the result directly to `List<Customer>` merely because you observed a specific implementation returning a List.

An empty Iterable represents no results. It does not need to be replaced with null.

Do not call `findAll` just to convert the result into a collection and count it or check emptiness, if the actual need is `count` or `exists`. Fetching and retention strategies depend on the implementation, but a method requesting objects still expresses more than a count or a boolean.

### 6.2. Requesting Order with Sort

```java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("displayName"),
    Sort.Order.asc("id")
);

Iterable<Customer> customers =
    customerRepository.findAll(inVietnam, sort);
```

Names in Sort are domain property names. In the example, the two customers named An are ordered by ascending ID.

Without an explicit order, you should not rely on insertion order, ID order, or the order observed in a single run.

### 6.3. Requesting Order with Querydsl Expressions

When the module supports the overload taking `OrderSpecifier`, you can write:

```java
Iterable<Customer> customers = customerRepository.findAll(
    inVietnam,
    customer.displayName.asc(),
    customer.id.asc()
);
```

The advantage is referencing paths via the Q-type instead of property name strings. However, type safety does not guarantee that every sort, nested structure, or expression can be executed by the module.

The examples above assume the store sorts names in the illustrated order. Collation, null ordering, and nested-path support must be checked against the specific store.

## 7. Paginating Result Sets

If the dataset can be large, use the overload accepting `Pageable` when supported by the module:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(0, 2, sort);

Page<Customer> page =
    customerRepository.findAll(inVietnam, pageable);
```

Meaning:

- Page index is 0-based.
- Page size is 2.
- Ordering is specified in Pageable.
- Content consists of customers matching the predicate.

With the sample data:

| Page Index | IDs in Page | Total Matching Customers |
| --- | --- | --- |
| 0 | 101, 102 | 4 |
| 1 | 104, 105 | 4 |
| 2 | None | 4 |

The table assumes data does not change between reads.

The following values have distinct meanings:

```java
int returnedSize = page.getNumberOfElements();
int requestedSize = page.getSize();
long totalElements = page.getTotalElements();
```

A page with no content may simply be a page beyond the range. It does not necessarily prove the entire predicate matched zero records.

To provide the total element count, the implementation may need an additional count query or derive the total from the current situation. Do not assert that every call always executes exactly two queries.

Adding a unique key such as ID as the final sort criterion helps stabilize ordering for a dataset. It does not create a snapshot across page fetches; data changes can still cause offset-based pages to shift.

If you only need the first element, a page of size 1 is an option using available APIs, but Page metadata may incur counting work. Choose another appropriate module API when you need to avoid that cost.

## 8. count: Counting Matching Results

```java
long total = customerRepository.count(inVietnam);
```

With the sample data, the result is `4L`. With country condition JP, the result is `0L`.

Counting a combined condition:

```java
Predicate activeInVietnam = customer.country.eq("VN")
    .and(customer.active.isTrue());

long totalActive =
    customerRepository.count(activeInVietnam);
```

The sample result is `2L`, corresponding to customers 101 and 104.

The return type is `long`. If another layer only accepts int, check bounds before converting.

`count` expresses the quantity requirement directly and gives the implementation the opportunity to perform counting at the store. It does not require the application to receive every Customer just to measure collection size.

Do not assume every module generates SQL COUNT. Even a dedicated count operation can be expensive when the condition is broad, indexes are unsuitable, or the store must scan a lot of data.

In examples querying Customer directly, the count is the number of matching customers. Do not interpret it as the number of distinct emails or groups. Needs like distinct counts, aggregations, and group by require dedicated APIs and queries.

## 9. exists: Checking Only Whether Data Exists

```java
boolean found = customerRepository.exists(inVietnam);
```

With condition VN, the result is true; with JP, the result is false.

If business logic asks "Is there any active customer in VN?", write it directly:

```java
Predicate activeInVietnam = customer.country.eq("VN")
    .and(customer.active.isTrue());

boolean found =
    customerRepository.exists(activeInVietnam);
```

Compared to `count(predicate) > 0`, exists only asks for a yes-or-no answer. The module can choose an appropriate check without having to compute an exact total.

However, do not promise that every implementation uses the same command, always reads exactly one record, or is always faster in every scenario. Observe actual queries and store characteristics when performance is a primary requirement.

`exists` also cannot distinguish one result from many results: both return true. If the application needs to detect duplicates, it must use an appropriate contract such as `findOne` or a deliberate count check.

## 10. Building Predicates from Optional Filters

Querydsl only adds conditions that your code explicitly constructs. Unlike QBE which reads values on a probe, having `boolean active` on the domain does not automatically add `active = false` to a predicate containing only country.

However, search input still needs to represent whether the user selected a filter or not:

```java
public record CustomerFilter(
    String country,
    Boolean active
) {}
```

Example conventions:

- Country null or whitespace-only: do not filter by country.
- Active null: do not filter by status.
- Active false: filter for inactive customers.
- If no criteria remain: reject the query in this operation.

Converter using `BooleanBuilder`:

```java
import java.util.Objects;

import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

public final class CustomerPredicates {

    private CustomerPredicates() {}

    public static Predicate from(CustomerFilter filter) {
        Objects.requireNonNull(filter, "filter");

        QCustomer customer = QCustomer.customer;
        BooleanBuilder builder = new BooleanBuilder();

        if (filter.country() != null
                && !filter.country().isBlank()) {
            builder.and(customer.country.eq(
                filter.country().trim()
            ));
        }

        if (filter.active() != null) {
            builder.and(customer.active.eq(
                filter.active()
            ));
        }

        if (!builder.hasValue()) {
            throw new IllegalArgumentException(
                "At least one search criterion is required"
            );
        }

        return builder;
    }
}
```

The example uses Java 17+ record syntax. It can be replaced with a regular DTO class.

```java
Predicate inactiveInVietnam = CustomerPredicates.from(
    new CustomerFilter("VN", false)
);

Iterable<Customer> customers =
    customerRepository.findAll(inactiveInVietnam, sort);

long total =
    customerRepository.count(inactiveInVietnam);

boolean found =
    customerRepository.exists(inactiveInVietnam);
```

On the sample dataset, the result set has IDs 102 and 105, the count is 2, and the existence check returns true.

The condition `filter.active() != null` preserves both true and false. If you only added the condition when `Boolean.TRUE.equals(filter.active())`, requests searching for false would be lost.

A fresh builder is created on each conversion call. Do not share a single mutable BooleanBuilder across multiple requests.

## 11. Three Different Meanings Related to Null

| Case | Meaning | How to Handle |
| --- | --- | --- |
| Repository predicate argument is null | Does not satisfy the contract requiring a predicate | Build a valid condition or choose an appropriate API |
| Value inside search DTO is null | Likely means the user did not choose that criterion | The converter decides not to add the condition |
| Wanting to find records with null email | An actual business condition | Use `customer.email.isNull()` if mapping supports it |

Example condition for finding null email:

```java
Predicate missingEmail = customer.email.isNull();

Iterable<Customer> customers =
    customerRepository.findAll(missingEmail);
```

Do not use `customer.email.eq(null)` instead of `isNull()`; the Querydsl API requires expressing null checks with the proper operator.

An empty BooleanBuilder with no conditions is also different from a null Predicate variable. The converter in the previous section deliberately rejects an empty builder per the example search operation's rule. That is not a mandatory rule for every screen or every Commons API.

If an application allows searches with no criteria, explicitly design the query, pagination, and data scope. Do not rely on a null convention unsupported by the method.

## 12. Uniqueness Must Be Enforced by the Storage Mechanism

Suppose the application checks email before creating a customer:

```text
1. exists(email) returns false
2. Write a new customer with that email
```

Two requests can concurrently observe false before either request completes the write step. Both then attempt to create a customer with the same email.

Therefore:

- Exists is useful for early feedback or informing the UI.
- It does not acquire a lock and does not guarantee data remains unchanged after the check.
- If email must be unique, the data store needs an appropriate mechanism, such as a unique constraint or unique index with the right scope and comparison rules.
- The write flow must still handle cases where the uniqueness mechanism rejects the operation.

`findOne` also only checks the cardinality of a read result. It does not prevent another request from creating a duplicate record at a later moment.

Matching rules must be consistent with uniqueness rules. If business rules treat emails case-insensitively, normalization, queries, and storage constraints must be designed accordingly; changing a search expression alone does not change how the store enforces uniqueness.

## 13. Separate Reads Do Not Automatically Share the Same Snapshot

The same predicate does not imply the same observation point in time:

```java
boolean found =
    customerRepository.exists(inVietnam);

long total =
    customerRepository.count(inVietnam);

Iterable<Customer> customers =
    customerRepository.findAll(inVietnam);
```

If data changes between calls, results can differ from what was inferred in an earlier read. For instance, exists might return true and then count return 0 if records were deleted in between.

Similarly, do not count beforehand to decide whether it is safe to call findOne. Counting adds an extra read, and data can still change before the fetch step. FindOne already defines the contract for handling 0, 1, and multiple results.

If business logic needs consistent observation, evaluate transactions, isolation levels, and store capabilities. Being inside the same Java method or reusing the same predicate does not create a snapshot on its own. Even within a transaction, isolation level and implementation still determine actual guarantees.

## 14. Boundary Between Commons, Querydsl, and the Store Module

The three layers have distinct roles:

| Layer | What Does It Provide? | What Does It Not Guarantee by Itself? |
| --- | --- | --- |
| Querydsl | Expression types, Q-types, condition combinators | That every expression runs on every store |
| Spring Data Commons | Executor contract, Optional, Iterable, Sort, Pageable | A Querydsl implementation for every module |
| Store module and data store | Mapping, query translation, counting, existence checks, pagination | Same statements and same cost as another store |

A Q-type is not a domain object loaded from the store. It is a model of paths and expressions for constructing queries.

`QuerydslPredicateExecutor` is also not the entirety of Querydsl's query API. Needs such as selecting aggregate expressions, returning tuples, group by, custom joins, or fine-grained query control may require a repository fragment or the module's dedicated query API.

With relationships, joins, or complex mappings, you must verify result granularity, duplicate handling, and counting behavior of the actual query. Do not assume low-level stored record counts always equal observed domain object counts solely from a method name.

When performance matters, evaluate actual conditions, indexes, and queries executed by the module. Claims like "exists always reads only one row," "count is always cheap," or "every findAll has the same loading strategy" go beyond the shared contract.

## 15. Choosing a Method by Business Need

| Business Need | Choice |
| --- | --- |
| Look up one object; data must not have multiple matches | `findOne(predicate)` |
| Look up one object and fail when absent | `findOne(predicate)` with empty Optional handling |
| Fetch matching objects in a small set | `findAll(predicate)` |
| Display ordered results | `findAll(predicate, sort)` or supported OrderSpecifier |
| Display page by page with metadata | `findAll(predicate, pageable)` |
| Need only the count | `count(predicate)` |
| Need only to know whether data exists | `exists(predicate)` |
| Pick a first element even when many may exist | Appropriate first/limit API; do not treat findOne as pick-first |

Before writing a repository call, phrase the question as one of the needs above. The size of a display area on screen does not determine data uniqueness.

## 16. Common Pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Using `java.util.function.Predicate` | Incompatible with Querydsl executor | Import Predicate from Querydsl |
| Using findOne to grab any one record | Error when multiple results exist | Choose an appropriate first or limit mechanism |
| Calling Optional.get without handling absence | Can fail when not found | Use map, orElse, or orElseThrow per business rules |
| Turning multiple-results error into empty Optional | Hides duplicate data | Preserve or map cardinality errors explicitly |
| Assigning findAll directly to List | Mismatches interface return type | Use Iterable or convert intentionally |
| Fetching all objects just to count | Unnecessary data loading | Use count |
| Counting all matches just to ask if data exists | Requests excessive information | Use exists |
| Adding active only when value is true | Loses false criterion | Check presence with a non-null condition |
| Passing null to mean no filter | Violates argument contract | Design the no-criteria case explicitly |
| Assuming existence check prevents write duplicates | Concurrency race conditions | Enforce uniqueness via an appropriate storage mechanism |

## 17. Self-Check Exercise

Use the sample dataset:

1. What results does the VN country predicate produce with findOne, count, and exists?
2. For country JP, does findOne return null or an empty Optional?
3. When fetching customers named An, can findOne be used to arbitrarily pick one person?
4. With `CustomerFilter("VN", false)`, which IDs match?
5. Why should the return type of findAll be read from the interface rather than inferred from an implementation?
6. When exists returns false, can you assert that another request has not created the data before the next write?
7. To find null emails, do you skip the email filter or use isNull?

Suggested answers:

1. FindOne throws a multiple-results error; count returns 4L; exists returns true.
2. An empty Optional.
3. No. Two records with the same name violate the at-most-one-result contract.
4. IDs 102 and 105.
5. Because the Commons contract is Iterable; a more specific return type is not a general assumption for every repository.
6. No. There is a time window during which data can change between the check and the write.
7. Use isNull to express the condition searching for null. Skipping the filter means not requiring that condition.

The guiding principle is to separate the Querydsl condition from how results are received, choose the method matching the information actually needed, and keep the three cases—zero, one, and many results—distinct. Guarantees regarding mapping, performance, and consistency must be verified against the store module in use.