# Optional Result Types vs. Direct Value Variants

When using Spring Data Commons fluent queries, retrieving a single result involves two separate decisions: whether the query is allowed to match multiple records, and how the no-record case is represented. These two decisions should not be collapsed into a simple question of “do we want an entity or an `Optional`?”.

In the synchronous `FluentQuery.FetchableFluentQuery<T>` API, the pairs `one()`/`oneValue()` and `first()`/`firstValue()` make that distinction explicit. `Optional` surfaces absence in the return type; the direct value variants return `null` when there is no result. Both approaches must uphold the cardinality semantics required by the method.

## 1. Separating the Two Decision Axes

### First Axis: Cardinality Expectation

- The `one...` family: accepts zero or exactly one result; multiple results are an error.
- The `first...` family: accepts multiple results and selects the first element according to the applied query order.

### Second Axis: How Absence Is Represented

- `one()` and `first()`: use `Optional.empty()`.
- `oneValue()` and `firstValue()`: return `null`.

You can visualize the four choices as follows:

| Result Set Expectation | Absence Represented by `Optional` | Absence Represented by `null` |
| --- | --- | --- |
| At most one result | `one()` | `oneValue()` |
| Pick the first element from a potentially multi-result set | `first()` | `firstValue()` |

The key point is that the `Value` suffix does not alter the cardinality rule. `oneValue()` still must not arbitrarily pick one record when multiple records match.

## 2. Contract of the Four Methods

| Method | Return Type | Matches Zero Records | Matches One Record | Matches Multiple Records |
| --- | --- | --- | --- | --- |
| `one()` | `Optional<T>` | Empty `Optional` | `Optional` containing the result | Non-unique result error |
| `oneValue()` | Nullable `T` | `null` | Direct result | Non-unique result error |
| `first()` | `Optional<T>` | Empty `Optional` | `Optional` containing the result | `Optional` containing the first element |
| `firstValue()` | Nullable `T` | `null` | Direct result | The first element |

For the `one...` group, a multiple-results error is typically represented by `IncorrectResultSizeDataAccessException` in Spring's data-access abstraction. This is a distinct situation from having no matching records.

A valid `Optional<T>` return value is not Java `null`. Callers check whether the `Optional` is empty or present, rather than checking whether the `Optional` reference itself is null.

Conversely, a variable declared as `Customer` receiving a result from `oneValue()` is not guaranteed to hold an object. Do not infer “a return type without `Optional` always contains data”.

## 3. Placing These Options Inside the `findBy` Callback

A typical entry point is `QueryByExampleExecutor.findBy(...)`:

```java
Optional<Customer> result = repository.findBy(
    example,
    query -> query.one()
);
```

The callback determines the result type of the `findBy` call. Thus, the same `Example<Customer>` can be used in two ways:

```java
Optional<Customer> optionalCustomer = repository.findBy(
    example,
    query -> query.one()
);

Customer customerOrNull = repository.findBy(
    example,
    query -> query.oneValue()
);
```

The two calls above are two independent reads if executed together. Do not run both just to compare value wrapping styles in production code.

The query builder must be used within the callback's scope. Do not return `query` itself to invoke `one()` or `first()` after `findBy` has finished. What leaves the callback must be the result of the fetch operation, such as an `Optional` or a nullable entity.

The examples below use QBE to illustrate the common abstraction. The store's implementation must support QBE, fluent queries, and the chosen matchers; merely declaring a repository interface does not add those capabilities to every store.

## 4. Self-Contained Example: Finding a Customer by Code or Name Prefix

### 4.1. Model and Repository

Suppose the application has the following model:

```java
public class Customer {

    private String id;
    private String customerCode;
    private String displayName;
    private String contactEmail;

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerCode() { return customerCode; }
    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getContactEmail() { return contactEmail; }
    public void setContactEmail(String contactEmail) {
        this.contactEmail = contactEmail;
    }
}
```

This is a Java model for explaining the API. In real integration, add mappings and entity requirements according to the store; Spring Data Commons does not automatically turn this class into a fully configured JPA entity or document.

The repository uses the Commons abstractions:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends CrudRepository<Customer, String>,
                QueryByExampleExecutor<Customer> {
}
```

### 4.2. Creating Two Kinds of Filters

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.data.domain.ExampleMatcher.GenericPropertyMatchers;

public final class CustomerExamples {

    private CustomerExamples() {
    }

    public static Example<Customer> byCode(String rawCode) {
        Customer probe = new Customer();
        probe.setCustomerCode(requireText(rawCode, "Customer code"));

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnoreNullValues()
            .withIgnorePaths("id", "displayName", "contactEmail")
            .withMatcher("customerCode", GenericPropertyMatchers.exact());

        return Example.of(probe, matcher);
    }

    public static Example<Customer> byNamePrefix(String rawPrefix) {
        Customer probe = new Customer();
        probe.setDisplayName(requireText(rawPrefix, "Name prefix"));

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnoreNullValues()
            .withIgnorePaths("id", "customerCode", "contactEmail")
            .withMatcher(
                "displayName",
                GenericPropertyMatchers.startsWith().ignoreCase()
            );

        return Example.of(probe, matcher);
    }

    private static String requireText(String value, String label) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(label + " must not be blank");
        }
        return value.trim();
    }
}
```

The application expects customer codes to be unique under its business rules. The factory only constructs matching criteria; it does not create a uniqueness constraint in the data store.

A name prefix can match multiple customers. This filter is suitable for illustrating picking the first element, not for assuming a uniqueness expectation by default.

In the following snippets, assume `repository` is an application-provided `CustomerRepository`, and `Example`, `Optional`, and `Sort` are imported from their corresponding packages:

```java
import java.util.Optional;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.Sort;
```

## 5. Using `one()` When Expecting at Most One Result

```java
Example<Customer> byCode = CustomerExamples.byCode(" KH-042 ");

Optional<Customer> found = repository.findBy(
    byCode,
    query -> query.one()
);
```

There are three outcomes to distinguish:

1. No code `KH-042`: `found` is empty.
2. Exactly one matching customer: `found` contains that customer.
3. Multiple matching customers: the query fails because the uniqueness expectation is violated.

The third case may indicate that the data violates business rules or that the filter does not fully specify the lookup key. Do not fix it by catching the exception and returning `Optional.empty()`, because that turns inconsistent data into a “not found” signal.

Also do not switch to `first()` merely to hide duplicate data errors if the business requirement is still a unique lookup by code.

### `one()` Does Not Mean Existence Is Required

If the use case requires a customer to exist, state that requirement explicitly in the service:

```java
Customer required = repository.findBy(
    byCode,
    query -> query.one()
).orElseThrow(() -> new java.util.NoSuchElementException(
    "Customer not found for the requested code"
));
```

Here `one()` guards the at-most-one-result expectation. `orElseThrow(...)` adds the rule that having no result is also an error for this use case.

An application-specific exception can replace `NoSuchElementException` to describe the business error more clearly. Translating that error into an HTTP status or UI message belongs to the API layer contract, not to `Optional` itself.

If the query produces multiple results, the query operation's exception is thrown before the empty-`Optional` branch runs; `orElseThrow` does not turn a duplicate-data error into a not-found error.

## 6. Using `first()` When Intentionally Picking the First Element

```java
Example<Customer> byName = CustomerExamples.byNamePrefix("Linh");

Sort stableSort = Sort.by(
    Sort.Order.asc("displayName"),
    Sort.Order.asc("id")
);

Optional<Customer> first = repository.findBy(
    byName,
    query -> query.sortBy(stableSort).first()
);
```

The semantics are to find customers matching the prefix, sort by name then ID, and pick the leading element. If multiple people have the same name, the unique ID acts as a secondary key making the order deterministic over the dataset under consideration, assuming the store supports sorting on that property.

Without a sort, “first” does not mean:

- The earliest created record.
- The record with the smallest ID.
- The record closest to the string the user entered.
- The same record across every execution.

If business logic requires one of those meanings, you must express the corresponding order using properties and capabilities supported by the store. A deterministic sort also does not create a snapshot across multiple reads when data changes.

### `firstValue()` Shares the Same Selection, Differs in Representing Absence

```java
Customer firstOrNull = repository.findBy(
    byName,
    query -> query.sortBy(stableSort).firstValue()
);
```

Multiple matching customers remain a valid case. If no one matches, `firstOrNull` is `null`.

Adding a sort before `one()` or `oneValue()` does not turn them into the `first...` group. The sorted result set can still have multiple elements and will still violate the uniqueness expectation.

## 7. Handling Optional According to the Caller's Contract

### 7.1. Returning Optional When Absence Is a Normal State

A lookup service can preserve the contract directly:

```java
public final class CustomerLookupService {

    private final CustomerRepository repository;

    public CustomerLookupService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Optional<Customer> findByCode(String code) {
        return repository.findBy(
            CustomerExamples.byCode(code),
            query -> query.one()
        );
    }

    public Customer requireByCode(String code) {
        return findByCode(code).orElseThrow(() ->
            new java.util.NoSuchElementException("Customer not found")
        );
    }
}
```

These two methods serve two different use cases. `findByCode` lets the caller decide how to handle absence; `requireByCode` enforces the rule that data must exist.

Never return Java `null` from a method whose declared return type is `Optional<Customer>`. When no data exists, return an empty `Optional`.

### 7.2. Mapping and Conditional Actions

```java
String label = found
    .map(Customer::getDisplayName)
    .orElse("No customer yet");

found.ifPresent(customer -> showCustomer(customer));
```

`showCustomer(...)` is an application action taking a `Customer`. `ifPresent(...)` is appropriate when no action is needed if data is absent. If missing data must be an error, use `orElseThrow(...)` instead of silently skipping it.

Do not call `found.get()` just to avoid writing an empty branch. Calling `get()` on an empty `Optional` throws `NoSuchElementException` and usually fails to convey business context as clearly as an explicitly constructed exception.

### 7.3. `orElse` and `orElseGet` Differ in Evaluation

```java
Customer result = found.orElse(createFallbackCustomer());
```

Java evaluates the argument `createFallbackCustomer()` before invoking `orElse`, even when `found` is already present.

If creating the default value is expensive or should only happen when data is missing, use a supplier:

```java
Customer result = found.orElseGet(() -> createFallbackCustomer());
```

`createFallbackCustomer()` here is simply an application helper that creates a fallback value. Use a fallback only if it has genuine business meaning; do not fabricate an empty entity to mask missing required data.

For a constant string such as `"No customer yet"`, `orElse(...)` is usually clear and sufficient.

## 8. When Is a Direct Value Variant Appropriate?

`oneValue()` or `firstValue()` can fit when integrating with a contract that already defines absence via `null`, or when the code needs an explicit local branch right at the call site.

```java
Customer customerOrNull = repository.findBy(
    byCode,
    query -> query.oneValue()
);

if (customerOrNull == null) {
    showMissingCustomer();
} else {
    showCustomer(customerOrNull);
}
```

`showMissingCustomer()` and `showCustomer(...)` are the corresponding application actions. The `null` branch must be an intentional part of the contract.

If using nullability analysis tools, annotate nullable return types at application boundaries according to project conventions. Do not arbitrarily copy annotation packages from a different Spring version; choose annotations compatible with your libraries and tooling.

### Do Not Use `Optional.of` for Nullable Results

```java
// Wrong if oneValue() finds no result.
Optional<Customer> result = Optional.of(
    repository.findBy(byCode, query -> query.oneValue())
);
```

`Optional.of(null)` throws `NullPointerException`. If wrapping a nullable API at an adapter boundary, `Optional.ofNullable(...)` is the proper expression:

```java
Optional<Customer> result = Optional.ofNullable(customerOrNull);
```

However, when the source is a fluent query that already offers `one()` or `first()`, directly pick the method with the desired return type. There is no need to go through a nullable value and wrap it again just to construct an `Optional`.

### Do Not Choose It Assuming Fewer Queries

The difference between `one()` and `oneValue()` lies primarily in the absence result contract; both still enforce the at-most-one-record expectation. The same holds for `first()` and `firstValue()`.

Do not treat omitting the `Optional` wrapper as a strategy to reduce data accesses. Query execution and optimization belong to the repository implementation and store. When optimizing, look at predicates, indexes, data volume, and actual fetch patterns.

## 9. An Empty Optional Differs from a Null Property

Suppose the data store holds a customer:

```text
customerCode = KH-042
 displayName = Linh Mai
contactEmail = null
```

The customer exists, just without a contact email yet. If the lookup by code finds that person, `Optional<Customer>` is present. Having `contactEmail == null` does not make the entire `Optional` empty.

This distinction also appears with projections:

```java
public interface CustomerContactView {
    String getCustomerCode();
    String getContactEmail();
}
```

If the store supports this projection:

```java
Optional<CustomerContactView> contact = repository.findBy(
    byCode,
    query -> query.as(CustomerContactView.class).one()
);
```

`contact` can hold a valid projection whose `getContactEmail()` returns `null`. `as(...)` changes the result representation type; it does not guarantee every inner property is non-null, nor does it alter the cardinality rule of `one()`.

### Be Careful When Calling `map` to a Nullable Property

```java
Optional<String> email = found.map(Customer::getContactEmail);
```

`Optional.map(...)` yields an empty `Optional` if the mapping function returns `null`. Consequently, an empty `email` can stem from two situations:

1. No customer was found.
2. A customer was found, but that person does not have an email yet.

If business logic needs to tell them apart, handle customer presence first:

```java
if (!found.isPresent()) {
    showMissingCustomer();
} else {
    Customer customer = found.get();
    String email = customer.getContactEmail();

    if (email == null) {
        showCustomerWithoutEmail(customer);
    } else {
        showCustomerEmail(customer, email);
    }
}
```

The `show...` methods illustrate three distinct handling branches. Calling `get()` inside the branch where presence has already been verified is not the same as calling `get()` unconditionally. Alternatively, map to an output DTO containing both identifier and email to preserve presence information for the overall result.

## 10. Do Not Alter Query Semantics via Post-Processing on Optional

`Optional` describes the presence of an already-fetched result. Operations on it do not become query predicates in the data store.

For example:

```java
Optional<Customer> selected = repository.findBy(
    byName,
    query -> query.sortBy(stableSort).first()
).filter(customer -> customer.getContactEmail() != null);
```

This snippet picks the first element and then checks that element's email in Java. If the first person has no email, `selected` is empty even if the second person in the result set has an email.

It does not mean “find the first element among those who have an email”. To express that requirement, use a query condition supported by the store. If QBE cannot express the necessary condition, pick another query mechanism rather than expecting `Optional.filter(...)` to be pushed down to the data store.

Likewise, `Optional.map(...)` transforms the result on the Java side. It does not play the same role as `as(...)` in a fluent query when the implementation supports projection during query execution and data mapping.

## 11. Misconceptions and Resolutions

| Misconception or Symptom | Cause | Resolution |
| --- | --- | --- |
| `oneValue()` throws an error when two records exist | Thought `Value` would pick one record automatically | Use the `first` family only when business rules allow picking the first; if uniqueness is required, fix data or criteria |
| `one()` is assumed to guarantee data exists | Confused “at most one” with “exactly one” | Add `orElseThrow(...)` in use cases where existence is required |
| Calling a method on direct result causes NPE | Forgot `oneValue` or `firstValue` can return `null` | Handle the `null` branch or use the `Optional` variant |
| Checking `optional != null` to verify an entity exists | Confused the `Optional` reference with the inner element | Use `Optional` methods per its contract |
| Customer exists, yet email `Optional` is empty | `map` onto a nullable property | Keep customer presence separate from email presence |
| `first()` returns different records across reads | Missing sufficiently deterministic order or mutating data | Choose a suitable sort with tie-breaker and understand read consistency |
| Sorting before `one` still reports duplicates | Sorting does not reduce the number of matching elements | Choose the right cardinality expectation |
| Fallback branch runs even when data is present | Used `orElse` with an eagerly evaluated method call | Use `orElseGet` when fallback creation should happen only on absence |
| Duplicate data reported as not found | Caught size exception and returned empty `Optional` | Keep non-unique data errors distinct from missing-data state |
| Empty `Optional` after `filter` interpreted as zero matches in store | Filter ran after a single result had already been fetched | Move the filter condition into an appropriate query mechanism |

Besides the result states above, a query can also fail due to connection errors, timeouts, mapping failures, or unsupported store capabilities. Do not catch all exceptions and convert them to an empty `Optional`; having no data and failing to read data are two completely different outcomes.

## 12. Limits of the Common Abstraction

The `Optional`, `null`, and cardinality rules belong to the synchronous fluent query contract. The following details still depend on the store and configuration:

- String comparison conditions, collation, and case-insensitivity support.
- Support for specific property paths and projections.
- How picking the first element or detecting multiple results is implemented.
- Generated queries, access limits, and execution cost.
- Entity lifecycle, transactions, and isolation levels when data changes concurrently.

`one()` does not create a uniqueness constraint, `first()` does not lock the selected element, and receiving an entity does not grant permission to modify it. If reading and then writing in a subsequent step, the write flow still needs business checks, authorization, and appropriate concurrency control.

Do not apply the null-returning semantics of synchronous variants directly to reactive APIs. Reactive APIs have their own result types and absence contracts; use their dedicated abstractions.

## 13. Behavior Comparison Exercise

Prepare a small dataset in a store supporting the features used and verify each scenario in turn:

| Scenario | What to Observe |
| --- | --- |
| Requested customer code does not exist | `one` returns empty `Optional`; `oneValue` returns `null` |
| Exactly one matching code | Both variants represent the same record meaning with different return types |
| Two records match the unique filter | Both `one` and `oneValue` report a cardinality error |
| Multiple people share a name prefix | `first` and `firstValue` pick by sort order without reporting duplicates just because multiple match |
| Customer exists with null email | Customer `Optional` is present; email `Optional` after `map` may be empty |
| Fallback is a function with an invocation counter | Distinguish the evaluation behavior of `orElse` and `orElseGet` |
| First person lacks email, second person has email | `Optional.filter` after `first` does not replace filtering before selecting the first |
| Data-store access error occurs | Errors stay separate from the no-matching-records state |

When choosing a return style, first determine whether the query requires at most one result or intentionally selects the first element. Next, decide whether absence is a normal state, a business error, or a nullable value at an integration boundary. Answering those two questions clearly ensures `Optional` and direct-value variants accurately express the API's contract.
