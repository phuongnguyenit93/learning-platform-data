# QueryByExampleExecutor for Finding, Counting, and Checking Existence

## 1. Objectives and Scope

In Spring Data Commons, **Query by Example (QBE)** expresses search conditions using a sample object (*probe*) and matching rules (*matcher*). `QueryByExampleExecutor<T>` is the abstraction repositories use to execute those conditions.

After this lesson, you will be able to:

- Create a shared `Example<T>` across finding, counting, and existence checks.
- Choose accurately between `findOne`, `findAll`, `count`, and `exists` for each need.
- Combine QBE with sorting and pagination.
- Recognize issues involving implicit conditions, non-unique data, and differences across data store types.

The scope of this lesson is the synchronous API of Spring Data Commons. The examples use Spring Data JPA as an illustrative adapter. JPA mapping annotations, execution mechanics, and query characteristics are not a universal contract across every Spring Data module.

## 2. From Probe Object to Repository Operations

A QBE query has three components:

| Component | Role | Example |
| --- | --- | --- |
| Probe | Carries values used for filtering | `country = "VN"` |
| `ExampleMatcher` | Specifies combination mode, string handling, and `null` rules | Match all conditions, ignore `null` |
| `Example<T>` | Wraps probe and matcher to pass to the executor | `Example.of(probe, matcher)` |

`Example` describes the **matching result set**. The executor method determines whether you want to retrieve one record, retrieve many records, count them, or simply ask whether that set contains any elements.

~~~mermaid
flowchart LR
    P["Probe: filter values"] --> E["Example"]
    M["ExampleMatcher: matching rules"] --> E
    E --> O{"Need"}
    O --> F["findOne / findAll"]
    O --> C["count"]
    O --> X["exists"]
~~~

QBE differs from a fixed derived query such as `findByCountryAndStatus(...)`: you vary the probe based on the supplied filters instead of needing a new method name for every combination of conditions. This suits search screens with several optional fields and straightforward matching logic.

## 3. Preparing the Repository and Example Model

### 3.1. A Repository Capable of Executing QBE

Merely extending `CrudRepository` does not guarantee the repository has the QBE API. You can express the required capability by combining two interfaces:

~~~java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                QueryByExampleExecutor<Customer> {
}
~~~

This declaration only works when the backing Spring Data module supports QBE and generates the corresponding implementation. Adding the interface to the declaration does not create query capabilities for an adapter that lacks QBE support.

With JPA, `JpaRepository` already provides QBE capabilities through its interface hierarchy, so you can write:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
~~~

The two snippets above are **two declaration alternatives** for the same example; do not put both identically named interfaces in the same package.

### 3.2. Object Used as the Probe

The example uses a simple JPA entity. Place the following two types in their respective Java files in your practice application.

~~~java
public enum CustomerStatus {
    ACTIVE,
    INACTIVE
}
~~~

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String displayName;
    private String email;
    private String country;

    @Enumerated(EnumType.STRING)
    private CustomerStatus status;

    private Boolean archived;

    public Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getCountry() {
        return country;
    }

    public void setCountry(String country) {
        this.country = country;
    }

    public CustomerStatus getStatus() {
        return status;
    }

    public void setStatus(CustomerStatus status) {
        this.status = status;
    }

    public Boolean getArchived() {
        return archived;
    }

    public void setArchived(Boolean archived) {
        this.archived = archived;
    }
}
~~~

Using `Long` and `Boolean` allows the probe to represent "no condition set" via `null`. If you use `long` or `boolean`, their default values `0` and `false` can become filter conditions unless those properties are explicitly ignored.

A probe should be a fresh object created for building a single filter. Do not carelessly take a fully loaded entity from the database as a probe: its ID and populated fields can all narrow results unintentionally. Auditing fields such as creation time and creator must also be reviewed when using an entity containing metadata as a probe.

### 3.3. Creating a Reusable Example

Suppose you need to find active customers in Vietnam who are not archived:

~~~java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setCountry("VN");
probe.setStatus(CustomerStatus.ACTIVE);
probe.setArchived(false);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id");

Example<Customer> example = Example.of(probe, matcher);
~~~

Semantically, the condition is:

~~~text
country = "VN"
AND status = ACTIVE
AND archived = false
~~~

This is a logical description, without promising specific SQL or query syntax. The adapter and data store decide how it is executed.

The fields `displayName` and `email` are `null`, so they do not enter the filter. `withIgnoreNullValues()` makes this intent explicit; ignoring `null` is also the matcher's default behavior.

Do not read `null` in the probe as requiring "the column must be NULL." If you enable `withIncludeNullValues()`, non-ignored `null` properties can become `null`-matching conditions; that impact must be checked across the entire probe.

`Example` and `ExampleMatcher` provide immutable configuration objects, but `Example` still holds a reference to the probe. Do not continue mutating the probe after creating the `Example` if you need stable conditions across calls.

## 4. Choosing a Method Based on the Desired Result

The core methods on `QueryByExampleExecutor<T>` look like:

~~~java
<S extends T> Optional<S> findOne(Example<S> example);

<S extends T> Iterable<S> findAll(Example<S> example);

<S extends T> Iterable<S> findAll(
        Example<S> example, Sort sort);

<S extends T> Page<S> findAll(
        Example<S> example, Pageable pageable);

<S extends T> long count(Example<S> example);

<S extends T> boolean exists(Example<S> example);
~~~

These types belong to the following packages:

~~~java
import java.util.Optional;
import org.springframework.data.domain.Example;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
~~~

An adapter-specific interface may redeclare some methods with a more specific return type, such as `List<S>`. When coding against the Commons contract above, treat multi-element results as `Iterable<S>` unless the repository type in use guarantees something narrower.

| Need | Method | No Results | One Result | Multiple Results |
| --- | --- | --- | --- | --- |
| Expect at most one record | `findOne(example)` | `Optional.empty()` | `Optional` containing the record | Result size error |
| Retrieve matching records | `findAll(example)` | Empty collection | One element | Multiple elements |
| Retrieve one page | `findAll(example, pageable)` | Page with no content | Depends on page | Depends on page |
| Count all matching records | `count(example)` | `0` | `1` | Matching count |
| Only check whether any record exists | `exists(example)` | `false` | `true` | `true` |

The `Example` parameter must be non-`null`. For the corresponding overloads, pass `Sort.unsorted()` or `Pageable.unpaged()` if you need to express unsorted or unpaged execution instead of passing `null`.

`Pageable.unpaged()` can cause the application to load the entire result set; use it only after considering dataset size.

## 5. Finding at Most One Record with findOne

Example searching by email address:

~~~java
import java.util.Optional;
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setEmail("an@example.com");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id");

Example<Customer> byEmail = Example.of(probe, matcher);

Optional<Customer> customer = repository.findOne(byEmail);
~~~

The `repository` variable throughout this lesson is a `CustomerRepository` injected by Spring into a service or provided in a repository test. The operation snippets are standalone examples, not bodies to paste directly into an interface.

### 5.1. Optional Represents the Not-Found Case

~~~java
Customer requiredCustomer = repository.findOne(byEmail)
        .orElseThrow(() ->
                new IllegalArgumentException("Customer not found"));
~~~

Choosing the exception type and message at the application layer depends on business requirements. When not-found is a normal outcome, keep `Optional<Customer>` or map it to a suitable result; do not call `get()` without handling the empty case.

### 5.2. findOne Does Not Mean Return the First Record

If two customers match `byEmail`, `findOne` does not mean "pick an arbitrary one." The method's contract is to return at most one result and throw `IncorrectResultSizeDataAccessException` when there are multiple results.

Therefore:

- Do not use `findOne` for broad filters such as `country = "VN"`.
- Expect uniqueness only when both the conditions and data constraints back that expectation.
- Do not catch a multiple-results error and convert it into "not found"; doing so hides data corruption or a flawed query design.

If business logic simply wants "one record in a deterministic order," use a query with appropriate sorting and limiting. This can be illustrated with a page of size `1`:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Optional<Customer> firstCustomer = repository
        .findAll(
                example,
                PageRequest.of(0, 1, Sort.by("id").ascending()))
        .getContent()
        .stream()
        .findFirst();
~~~

This fetches the first record ordered by ID and **does not check uniqueness** of the matching set. Because it returns a `Page`, it may also trigger a count query. Other limit or fluent query APIs should be chosen according to the version and adapter in use.

### 5.3. Email Matching Does Not Guarantee Uniqueness by Itself

If you add:

~~~java
ExampleMatcher emailMatcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id")
        .withMatcher(
                "email",
                ExampleMatcher.GenericPropertyMatchers
                        .exact()
                        .ignoreCase());
~~~

then the filter requests case-insensitive email matching per the data store's execution capabilities. A case-sensitive unique constraint might not guarantee that only one record matches this condition.

Email normalization rules, collation, and uniqueness constraints must align with how searches are performed. `findOne` only enforces the cardinality expectation; it does not enforce data integrity constraints.

## 6. Finding Multiple Records with findAll

### 6.1. Without Specifying Order

~~~java
Iterable<Customer> customers = repository.findAll(example);

for (Customer customer : customers) {
    System.out.println(customer.getDisplayName());
}
~~~

If you do not pass an ordering, do not rely on element positions to infer which customer is "newest" or "first." The order observed in one run may change in another.

Do not cast the result arbitrarily:

~~~java
// Unsafe when relying only on the QueryByExampleExecutor contract:
// List<Customer> customers =
//         (List<Customer>) repository.findAll(example);
~~~

If you truly need a `List` from `Iterable`, you can collect it explicitly:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Customer> customers = new ArrayList<>();
repository.findAll(example).forEach(customers::add);
~~~

This brings the entire result set into memory. For search screens or large datasets, prefer pagination.

### 6.2. Adding Deterministic Sorting

~~~java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.asc("displayName"),
        Sort.Order.asc("id"));

Iterable<Customer> customers = repository.findAll(example, sort);
~~~

The strings `"displayName"` and `"id"` are property paths in the domain model, not SQL column names.

ID serves as a tie-breaker when multiple customers share the same name. It makes ordering deterministic, especially during pagination. Even so, deterministic ordering does not stop newly inserted or deleted data from shifting pages between two requests.

For APIs that accept sort parameters from users, map them through an allowlist of permitted properties. This prevents errors from invalid property names and keeps sorting costs under control.

## 7. Finding by Page

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.asc("displayName"),
                Sort.Order.asc("id")));

Page<Customer> page = repository.findAll(example, pageable);

List<Customer> content = page.getContent();
long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
boolean hasNext = page.hasNext();
~~~

Here `List` is `java.util.List`. Each value has a distinct meaning:

| Value | Meaning |
| --- | --- |
| `page.getNumber()` | Current page index, starting from `0` |
| `page.getSize()` | Requested page size |
| `page.getNumberOfElements()` | Actual number of elements on the current page |
| `page.getTotalElements()` | Total number of elements matching the filter across the full result set |
| `page.getTotalPages()` | Total number of pages for the active page size |
| `page.hasContent()` | Whether the current page has any elements |
| `page.hasNext()` | Whether there is a next page according to `Page` metadata |

With page size `20` and `43` total matches:

- Page `0` has at most `20` elements.
- Page `1` has at most `20` elements.
- Page `2` has `3` elements in this data state.
- An out-of-range page may have no content even though the overall filter still has matches.

Therefore, `page.hasContent()` cannot replace `repository.exists(example)` in every situation. The former asks about the **requested page**, whereas the latter asks about the **entire matching set**.

To provide total-element metadata, fetching a `Page` may require a count query alongside the content query. Implementations may skip the count query when the total can be deduced from the results; do not assume every call always executes exactly two queries.

If you already use `page.getTotalElements()`, you normally do not need an extra `repository.count(example)` call just to display the same total. An extra call consumes additional resources and may observe data at a different point in time.

Enforce page size limits at the request-handling layer. `PageRequest.of(...)` requires a non-negative page number and a page size greater than `0`; business caps such as at most `100` elements are up to the application.

## 8. Counting with count

~~~java
long matchingCustomers = repository.count(example);
~~~

`count(example)` returns the number of entities matching the QBE conditions. It does not load every entity into the application just for you to count them.

Avoid the following patterns when you only need a count:

~~~java
// Loading all data just to count:
long total = 0;
for (Customer ignored : repository.findAll(example)) {
    total++;
}

// getNumberOfElements() only counts the content of a single page:
// long total = repository.findAll(example, pageable)
//         .getNumberOfElements();
~~~

Key distinctions:

- `count(example)` counts according to the filter; CRUD repository `count()` counts all data visible to the repository.
- The result has type `long`. Do not cast to `int` without good reason and bounds checking.
- There is no `Pageable` parameter on `count(example)`: the count is not bounded by page size.
- `count` is not a monetary sum, group-by-country tally, or multi-group aggregation. Those needs require other appropriate query tools.

### 8.1. An Empty Filter Can Become a Very Broad Query

~~~java
Example<Customer> emptyExample = Example.of(new Customer());
long total = repository.count(emptyExample);
~~~

In the model of this lesson, a fresh probe has all properties set to `null` and the default matcher ignores `null`, so no business condition narrows the query.

Do not generalize that every new probe is empty: initializers, constructors, primitives, or fields with default values can add conditions. Always check **the probe's actual values** together with **the matcher actually used**.

If the screen requires at least one search criterion, validate that requirement before calling the repository. If searching all records is valid behavior, use pagination and appropriate limits.

### 8.2. Separate Count and Read Calls Are Not Automatically Consistent

Between two calls:

~~~java
long before = repository.count(example);
Iterable<Customer> customers = repository.findAll(example);
~~~

another process can insert or delete data. Consequently, `before` is not guaranteed to equal the number of elements you read afterward.

Even placing both calls in one transaction must be understood in light of the data store's isolation level and consistency model. Do not assume a stable snapshot solely from the presence of a transaction annotation.

## 9. Checking Existence with exists

~~~java
boolean hasMatchingCustomer = repository.exists(example);

if (hasMatchingCustomer) {
    System.out.println("At least one matching customer exists");
}
~~~

`exists(example)` accurately expresses the need to know only whether at least one match exists. It returns no entities and does not report how many records match.

### 9.1. Choose exists When You Only Need a Boolean

When you only need a `boolean`, the following alternatives do unnecessary work:

~~~java
// Requires counting the whole matching set when only checking presence:
boolean presentByCount = repository.count(example) > 0;

// Wrong choice if the filter can match multiple records:
// boolean presentByFindOne = repository.findOne(example).isPresent();
~~~

The actual optimization of `exists` depends on the adapter, data store, indexes, and query plan. The Commons contract does not promise it always emits `SELECT 1`, always includes `LIMIT 1`, or is always faster than `count` in every scenario.

The primary reason to choose `exists` is **semantic accuracy**; performance must be evaluated against the real implementation.

### 9.2. Distinguishing exists and existsById

| Method | Condition |
| --- | --- |
| `existsById(id)` | Identifier key |
| `exists(example)` | Properties and rules inside `Example` |

If you already have an ID and only need to ask whether the entity exists, `existsById` is the direct choice.

If you want to ask "does an active, unarchived customer in Vietnam exist?", `exists(example)` expresses the right condition. `existsById` on its own does not check those business properties.

### 9.3. Checking Before Writing Does Not Enforce Uniqueness

The following flow can support early user feedback, but it does not guarantee email uniqueness:

~~~java
if (!repository.exists(byEmail)) {
    Customer customer = new Customer();
    customer.setEmail("an@example.com");
    customer.setStatus(CustomerStatus.ACTIVE);
    customer.setArchived(false);

    repository.save(customer);
}
~~~

Two concurrent requests can both observe `false` and then both write. Uniqueness must be enforced by a constraint or atomic write mechanism in the data store; the application handles conflicts when the write operation actually executes.

Email normalization and matching rules at the check step must also match that constraint. The example above illustrates the limit of `exists`, not a complete implementation for customer registration.

## 10. Sharing Filters Across Find, Count, and Exists

A common bug occurs when a screen searches by `country + status + archived` while the count query only filters by `country + status`. The list and total count then no longer share the same meaning.

Centralizing `Example` construction ensures all operations share the exact same condition definition.

### 10.1. Example Factory

~~~java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

public final class CustomerExamples {

    private CustomerExamples() {
    }

    public static Example<Customer> search(
            String name,
            String country,
            CustomerStatus status) {

        Customer probe = new Customer();
        probe.setDisplayName(trimToNull(name));
        probe.setCountry(trimToNull(country));
        probe.setStatus(status);
        probe.setArchived(false);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIgnoreNullValues()
                .withIgnorePaths("id")
                .withMatcher(
                        "displayName",
                        ExampleMatcher.GenericPropertyMatchers
                                .contains()
                                .ignoreCase());

        return Example.of(probe, matcher);
    }

    private static String trimToNull(String value) {
        if (value == null) {
            return null;
        }

        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }
}
~~~

Conventions of the factory:

- Customer name uses a case-insensitive "contains" condition per adapter support.
- Country and status use equality-matching conditions for their respective values.
- Blank strings after trimming are treated as no filter provided.
- `archived = false` always participates because the screen only searches unarchived customers.
- All conditions are combined with `matchingAll()`.

`trimToNull` is an application-layer convention; QBE does not convert empty strings into `null` automatically. Country codes in the example must be consistent between input and stored data, such as both using `VN`.

If you switch to `matchingAny()`, `archived = false` also enters the OR clause. Then an unarchived customer could match even when neither name nor country matches. Do not swap `matchingAll` for `matchingAny` expecting to express arbitrary conditions like `archived = false AND (name ... OR country ...)`; QBE does not provide that general condition-grouping structure.

### 10.2. Service Serving Three Needs

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class CustomerLookupService {

    private final CustomerRepository repository;

    public CustomerLookupService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Page<Customer> search(
            String name,
            String country,
            CustomerStatus status,
            int page,
            int size) {

        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "Page must be >= 0; size must be between 1 and 100");
        }

        Sort sort = Sort.by(
                Sort.Order.asc("displayName"),
                Sort.Order.asc("id"));

        return repository.findAll(
                CustomerExamples.search(name, country, status),
                PageRequest.of(page, size, sort));
    }

    public long count(
            String name,
            String country,
            CustomerStatus status) {

        return repository.count(
                CustomerExamples.search(name, country, status));
    }

    public boolean exists(
            String name,
            String country,
            CustomerStatus status) {

        return repository.exists(
                CustomerExamples.search(name, country, status));
    }
}
~~~

These three methods serve distinct requirements:

- A list page calls `search` and uses `Page` metadata when it needs the total count.
- A report needing only a tally can call `count`.
- A check needing only to know whether matching data exists calls `exists`.

There is no need to call all three for the same screen when an already-fetched result satisfies the requirement.

The factory constructs a fresh probe each time, so requests never share a mutable probe concurrently. This keeps filter state clean; it does not guarantee that stored data stays unchanged between queries.

## 11. Illustrating Results on a Sample Dataset

Assume the data does not change during the illustration:

| id | displayName | country | status | archived |
| --- | --- | --- | --- | --- |
| 1 | An Nguyen | VN | ACTIVE | false |
| 2 | Binh Tran | VN | ACTIVE | false |
| 3 | An Le | VN | INACTIVE | false |
| 4 | Anh Pham | VN | ACTIVE | true |
| 5 | Carol | US | ACTIVE | false |

Creating the condition:

~~~java
Example<Customer> example =
        CustomerExamples.search(null, "VN", CustomerStatus.ACTIVE);
~~~

Expected results:

| Operation | Result |
| --- | --- |
| `findAll(example, Sort.by("id"))` | Customers with IDs `1` and `2` |
| `count(example)` | `2L` |
| `exists(example)` | `true` |
| `findOne(example)` | Error due to more than one result |
| `findAll(example, PageRequest.of(0, 1, Sort.by("id")))` | Page containing ID `1`; total elements is `2` |
| `findAll(example, PageRequest.of(1, 1, Sort.by("id")))` | Page containing ID `2` |
| `findAll(example, PageRequest.of(2, 1, Sort.by("id")))` | Page with no content |

If you add the name `"An"`:

~~~java
Example<Customer> narrowed =
        CustomerExamples.search("An", "VN", CustomerStatus.ACTIVE);
~~~

Note that `"An"` also appears inside `"Binh Tran"` under case-insensitive string matching. A "contains" condition does not mean matching a standalone word or only the first-name part.

To illustrate a clearer single match, use `"An Nguyen"`:

~~~java
Example<Customer> single =
        CustomerExamples.search(
                "An Nguyen", "VN", CustomerStatus.ACTIVE);
~~~

On the same dataset above:

- `findOne(single)` returns customer ID `1`.
- `count(single)` equals `1`.
- `exists(single)` equals `true`.

With the name `"KhongTonTai"`, the corresponding methods return `Optional.empty()`, `0`, `false`, or an empty collection/page. These results are normal behavior, not query errors.

## 12. Commons Capabilities and Data Store Boundaries

### 12.1. A Shared Contract Does Not Mean Every Module Supports Everything Equally

`Example`, `ExampleMatcher`, and `QueryByExampleExecutor` belong to the shared abstraction layer. When applying them to a concrete module, determine:

1. Whether the module's repository factory supports QBE.
2. Which string matching modes are supported and how they are mapped.
3. Supported property types, nested paths, and `null`-handling rules.
4. How pagination, counting, existence checks, and sorting are implemented.
5. Effects of collation, indexes, and case-matching rules.

Do not assume a JPA example will run unchanged on document stores or other modules. For reactive APIs, use the corresponding abstraction such as `ReactiveQueryByExampleExecutor` when supported by the module; do not replace the synchronous API's `Optional`/`Iterable` return types by casting.

### 12.2. QBE Fits Simple Value-Based and String Filters

A probe does not naturally represent every kind of condition. Switch to the module's suitable tool when you need:

- Date ranges or greater-than / less-than conditions.
- `IN` over an arbitrary list of values.
- Nested `AND`/`OR` groups.
- Queries over collections with complex semantics.
- Joins, aggregations, grouped statistics, or store-specific queries.

For instance, with JPA you can consider Specifications or a custom query. That decision depends on the requirement and module, not just stuffing more data into the probe.

### 12.3. Optimize for the Operation Actually Needed

| Need | Starting Choice |
| --- | --- |
| Need at most one result and want to detect duplicates | `findOne` |
| Need to display one page and total count | `findAll` with `Pageable` |
| Need a small full set with clear business bounds | `findAll`, adding `Sort` when needed |
| Need a count | `count` |
| Need a yes/no answer | `exists` |

Contains matching and case-insensitive comparisons can affect index usage. Do not claim all QBE queries are fast or slow; inspect the query plan on the real adapter and data when optimizing.

## 13. Issues to Watch For in Practice

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| Filter looks right but finds nothing | Probe has unexpected ID, primitive default, or metadata fields | Create a fresh probe, explicitly set filter fields, and ignore unused fields |
| Multiple records exist and `findOne` throws error | Confused "first result" with "at most one result" | Check uniqueness or switch to an ordered, limited query |
| Query accidentally applies empty-string condition | Input was not normalized | Define clearly whether empty string is a value or an omitted filter |
| Total count differs from displayed list length | Comparing whole set with one page | Use `getNumberOfElements()` and `getTotalElements()` properly |
| List and counter have different conditions | Probe/matcher construction duplicated in multiple places | Share a single `Example` factory |
| Results change between calls | Concurrent data changes or mutated probe | Isolate probe state; pick consistency mechanism as needed |
| `exists` returns `false`, yet write hits duplicate | Race window between check and write | Rely on data store constraints/atomic write mechanisms |
| Code compiles, yet repository fails to initialize | Adapter does not support declared interface/capability | Verify QBE support for the exact module and version |
| Counting or existence check uses excessive memory | Fetching all entities then processing in Java | Use `count` or `exists` directly |

In practice, start with an `Example` whose conditions are explicit, then choose the operation matching the result you need. `findOne` expresses a cardinality expectation, `findAll` retrieves data, `count` retrieves the tally, and `exists` answers whether matches exist. Separating these four purposes keeps repository code clear and prevents querying beyond what is needed.
