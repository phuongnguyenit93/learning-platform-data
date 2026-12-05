# Reusing a Filter Model While Keeping Store Boundaries Clear

## 1. The Problem: Same Search Requirement, Different Storage Models

An application might search for customers in a relational database or a document collection. In both places, the business requirement can be identical:

- Filter by country.
- Find names starting with a prefix.
- Select active or inactive customers.
- Return a concise page of summary information.

Spring Data Commons provides abstractions such as `Example`, `ExampleMatcher`, `Pageable`, and `FluentQuery` to express many parts of this flow. However, shared abstractions do not give different data stores the same mapping model, collation, indexes, or execution mechanics.

A sound reuse goal is:

> Keep the filter semantics and result contract shared; map criteria, properties, and execution capabilities inside each store's adapter.

In this lesson, a **store** refers to the data-store kind together with the Spring Data module executing queries, such as JPA for relational data or MongoDB for documents. The examples illustrate two synchronous adapters; do not treat them as a uniform implementation across every Spring Data module.

After this lesson, you can:

- Separate the business filter model from entities and documents.
- Construct an `Example` suited to each persisted domain type.
- Reuse callbacks when the required capabilities are genuinely compatible.
- Identify which parts must remain isolated inside adapters.
- Avoid overpromising on projections, sorting, pagination, and cross-store consistency.

## 2. Three Layers to Distinguish

| Layer | Responsibility | Example |
| --- | --- | --- |
| Shared filter model | Input semantics, normalization, and rule validation | `CustomerFilter` |
| Store-specific mapping | Converting the filter into probe, matcher, and property paths | `Example<CustomerEntity>` or `Example<CustomerDocument>` |
| Execution and result delivery | Invoking the repository, choosing projections, paginating, and mapping results | `findBy(example, callback)` |

~~~mermaid
flowchart TD
    F["CustomerFilter: filter semantics"] --> J["JPA Mapper"]
    F --> M["MongoDB Mapper"]
    J --> JE["Example of CustomerEntity"]
    M --> ME["Example of CustomerDocument"]
    JE --> JR["JPA repository and callback"]
    ME --> MR["MongoDB repository and callback"]
    JR --> R["Page of CustomerSummary"]
    MR --> R
~~~

Both branches return the same data contract to the caller, while retaining distinct implementations, limits, and execution characteristics.

### 2.1. Do Not Use an Entity as the Shared Filter Model

A JPA entity may contain IDs, relationships, optimistic locking versions, and auditing metadata. A document may have different properties, IDs, or nested structures.

If either is used directly as the shared search input:

- The caller has to know details of that store.
- Pre-populated fields can accidentally become QBE criteria.
- Switching to another store drags mapping dependencies along.
- A `null` value can both represent an absent filter and be interpreted as data state.

A dedicated input type makes explicit which criteria are present without carrying unrelated persistence state.

### 2.2. Do Not Use a Fluent Query Object as a Filter Model

`FetchableFluentQuery` is an object provided by a repository during a single callback execution. It is not a filter DTO that can be stored, passed across application layers, and reused later.

You can reuse filter data or a stateless callback function. Do not retain a query object from an earlier call to execute against another repository.

## 3. Defining the Filter Contract

The examples use Java 17+ `record` syntax. Place each `public` type in its own Java file when putting this into a real project; these snippets are illustrative code within the lesson.

~~~java
import java.util.Locale;

public record CustomerFilter(
        String country,
        String namePrefix,
        Boolean active) {

    public CustomerFilter {
        country = trimToNull(country);
        if (country != null) {
            country = country.toUpperCase(Locale.ROOT);
        }

        namePrefix = trimToNull(namePrefix);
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

Contract of this type:

| Property | Present Value | Absent Value |
| --- | --- | --- |
| `country` | Matches uppercase-normalized country code | `null`: do not filter by country |
| `namePrefix` | Name starts with prefix, requesting case-insensitivity | `null`: do not filter by name |
| `active` | `true` or `false` as a concrete filter condition | `null`: do not filter by status |

Empty or whitespace-only strings are normalized to `null`. This is an intentional application rule, not automatic QBE behavior.

Stored data must also follow the country-code convention. Normalizing inputs to `VN` alone does not fix records stored under a different convention.

For names, “case-insensitive” does not fully define how Vietnamese diacritics, Unicode forms, or locale collations are handled. If business logic requires identical results across multiple stores, specify and verify those cases explicitly. Do not assume `ignoreCase()` executes identically across every store.

### 3.1. Boolean Must Represent Three States

~~~java
CustomerFilter activeOnly =
        new CustomerFilter("vn", " An ", true);

CustomerFilter inactiveOnly =
        new CustomerFilter("VN", null, false);

CustomerFilter anyActivity =
        new CustomerFilter("VN", null, null);
~~~

If `Boolean` were replaced with `boolean`, the default value `false` could no longer distinguish “no filter supplied” from “inactive customers only”.

Similarly, if you need to find records where a field is actually `null`, the contract should represent that separately—for example with an enum `ANY / IS_NULL / HAS_VALUE`. Do not use the same `null` to carry two conflicting meanings.

### 3.2. Separating Sort Order and Page Window from Criteria

~~~java
public enum CustomerOrder {
    NAME_ASC,
    NAME_DESC
}
~~~

~~~java
import java.util.Objects;

public record CustomerPage(
        int number,
        int size,
        CustomerOrder order) {

    public CustomerPage {
        if (number < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "Page must be >= 0; size must be between 1 and 100");
        }

        Objects.requireNonNull(order, "order");
    }
}
~~~

The filter defines the matching dataset. Sort order and page bounds define how that set is read. Separating the two concepts lets the same `CustomerFilter` serve paginated reads, counts, or existence checks.

An order enum also prevents callers from directly sending internal property names such as `fullName` or `displayName`.

## 4. Keeping Storage Models Separate per Adapter

Suppose JPA uses the Java property `fullName`, while MongoDB uses `displayName`. Both properties serve the business concept of “display name”.

### 4.1. JPA Model

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class CustomerEntity {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "full_name")
    private String fullName;

    private String country;
    private Boolean active;

    public CustomerEntity() {
    }

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public String getCountry() { return country; }
    public Boolean getActive() { return active; }

    public void setFullName(String value) { fullName = value; }
    public void setCountry(String value) { country = value; }
    public void setActive(Boolean value) { active = value; }
}
~~~

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaCustomerRepository
        extends JpaRepository<CustomerEntity, Long> {
}
~~~

### 4.2. MongoDB Model

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "customers")
public class CustomerDocument {

    @Id
    private String id;

    @Field("display_name")
    private String displayName;

    private String country;
    private Boolean active;

    public CustomerDocument() {
    }

    public String getId() { return id; }
    public String getDisplayName() { return displayName; }
    public String getCountry() { return country; }
    public Boolean getActive() { return active; }

    public void setDisplayName(String value) { displayName = value; }
    public void setCountry(String value) { country = value; }
    public void setActive(Boolean value) { active = value; }
}
~~~

~~~java
import org.springframework.data.mongodb.repository.MongoRepository;

public interface MongoCustomerRepository
        extends MongoRepository<CustomerDocument, String> {
}
~~~

These two repositories belong to two different modules. When placing both in one application, keep repository scan packages, domain packages, and connection infrastructure clearly separated. Having different bean names does not replace configuring repository factories per module properly.

### 4.3. Using Domain Property Paths in Matchers and Sorts

| Concept | JPA | MongoDB |
| --- | --- | --- |
| Name property in Java | `fullName` | `displayName` |
| Illustrative storage field name | `full_name` | `display_name` |
| Path used for matcher | `"fullName"` | `"displayName"` |
| Path used for sorting by name | `"fullName"` | `"displayName"` |

With the domain-mapped APIs in this example, use Java property names; the adapter translates them to storage field names. Do not treat physical column or field names as a single universal standard across all stores.

## 5. Mapping the Same Filter into Two Examples

### 5.1. JPA Mapper

~~~java
import java.util.Objects;
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

public final class JpaCustomerExamples {

    private JpaCustomerExamples() {
    }

    public static Example<CustomerEntity> from(
            CustomerFilter filter) {

        Objects.requireNonNull(filter, "filter");

        CustomerEntity probe = new CustomerEntity();
        probe.setCountry(filter.country());
        probe.setFullName(filter.namePrefix());
        probe.setActive(filter.active());

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIgnoreNullValues()
                .withIgnorePaths("id")
                .withMatcher(
                        "fullName",
                        ExampleMatcher.GenericPropertyMatchers
                                .startsWith()
                                .ignoreCase());

        return Example.of(probe, matcher);
    }
}
~~~

### 5.2. MongoDB Mapper

~~~java
import java.util.Objects;
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

public final class MongoCustomerExamples {

    private MongoCustomerExamples() {
    }

    public static Example<CustomerDocument> from(
            CustomerFilter filter) {

        Objects.requireNonNull(filter, "filter");

        CustomerDocument probe = new CustomerDocument();
        probe.setCountry(filter.country());
        probe.setDisplayName(filter.namePrefix());
        probe.setActive(filter.active());

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIgnoreNullValues()
                .withIgnorePaths("id")
                .withMatcher(
                        "displayName",
                        ExampleMatcher.GenericPropertyMatchers
                                .startsWith()
                                .ignoreCase());

        return Example.of(probe, matcher);
    }
}
~~~

Both mappers express the same business intent, yet each mapper knows the exact probe type and property names of its own store.

What is shared is `CustomerFilter` and input-handling rules. There is no need to force both mappers into a single generic function accepting string field names just to save a few lines of code.

### 5.3. Why Not Use One Example for Both?

`Example<CustomerEntity>` holds a probe belonging to the JPA model. It does not magically become `Example<CustomerDocument>` when moving to MongoDB.

Generic casts do not convert:

- The runtime type of the probe.
- Mapping metadata.
- Property names in the matcher.
- Relational or document structure.
- Domain ID semantics.

A fresh `Example` must be built for the target model. Reusing a single matcher object only makes sense when every referenced path and rule genuinely matches; in this example, the name paths already differ.

Create a fresh probe each time you build a filter. Do not keep one shared probe inside a singleton service and mutate it per request; `Example` holds a reference to the probe, so shared mutable state can cause requests to interfere with one another.

## 6. Sharing the Result Contract While Keeping Projections in Adapters

Suppose the application layer only needs an externally transferable ID and display name:

~~~java
public record CustomerSummary(
        String id,
        String displayName) {
}
~~~

Each adapter can use a projection matching its domain:

~~~java
public interface JpaCustomerView {
    Long getId();
    String getFullName();
}
~~~

~~~java
public interface MongoCustomerView {
    String getId();
    String getDisplayName();
}
~~~

Both projections serve the same business result while having different getter names and ID types. Each adapter maps them into `CustomerSummary` after querying.

`as(ProjectionType.class)` instructs Spring Data to map results into the target type; it is not a Java cast. This example assumes the module and version in use support fluent QBE together with these simple interface projections. If a desired projection shape is unsupported, explicitly choose another mapping approach inside the adapter.

Converting `Long` to `String` only unifies the transport format. It does not make IDs from two stores the same business identifier. If merging data from multiple sources, you need a shared business code or appropriate source metadata.

## 7. To What Extent Can Callbacks Be Reused?

### 7.1. A Callback Can Be Shared When It Carries No Store-Specific Property Names

A simple behavior like “select projection and return a page” can be written using Commons APIs:

~~~java
import java.util.Objects;
import java.util.function.Function;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.query.FluentQuery;

public final class ReadPlans {

    private ReadPlans() {
    }

    public static <T, P> Function<
            FluentQuery.FetchableFluentQuery<T>,
            Page<P>> pageAs(
                    Class<P> projectionType,
                    Pageable pageable) {

        Objects.requireNonNull(projectionType, "projectionType");
        Objects.requireNonNull(pageable, "pageable");

        return query -> query
                .as(projectionType)
                .page(pageable);
    }
}
~~~

This method reuses **how results are retrieved**, not a running query. It receives the projection type and page configuration chosen by the adapter.

Being generic does not prove every store supports every projection kind. Each adapter remains responsible for supplying valid inputs and ensuring execution compatibility.

### 7.2. The Query Object Lives Only During the findBy Call

Correct usage:

~~~java
Page<JpaCustomerView> rows = repository.findBy(
        JpaCustomerExamples.from(filter),
        ReadPlans.pageAs(JpaCustomerView.class, pageable));
~~~

Here `repository` is `JpaCustomerRepository`, `filter` is `CustomerFilter`, and `pageable` is built by the JPA adapter.

Do not return the query outside for reuse:

~~~java
// Invalid: callback must return a result, not the fluent query.
// repository.findBy(example, query -> query);
~~~

Do not store the query in a helper field, do not pass the query into a task running after the callback, and do not attempt to pass that query to another repository.

If you need to re-run the same request, reuse the filter model and call the repository again. If you need to cache data, cache the results under an explicit policy; never cache the query execution object.

### 7.3. Helpers Are Only Worth Using When They Clarify Intent

For a short callback, writing it inline remains very clear:

~~~java
Page<JpaCustomerView> rows = repository.findBy(
        JpaCustomerExamples.from(filter),
        query -> query
                .as(JpaCustomerView.class)
                .page(pageable));
~~~

Both express the exact same behavior. There is no need to introduce a helper layer just to wrap every repository call. What deserves reuse first is the filter contract and business rules.

## 8. Two Adapters Implementing the Same Read Contract

### 8.1. Interface Used at the Application Layer

~~~java
import org.springframework.data.domain.Page;

public interface CustomerReader {

    Page<CustomerSummary> search(
            CustomerFilter filter,
            CustomerPage request);
}
~~~

This interface intentionally uses Commons `Page` because both implementations in the example are synchronous and support this form of pagination. It does not promise support for every execution model, especially reactive ones.

### 8.2. JPA Adapter

~~~java
import java.util.Objects;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Repository;

@Repository("jpaCustomerReader")
public class JpaCustomerReader implements CustomerReader {

    private final JpaCustomerRepository repository;

    public JpaCustomerReader(JpaCustomerRepository repository) {
        this.repository = repository;
    }

    @Override
    public Page<CustomerSummary> search(
            CustomerFilter filter,
            CustomerPage request) {

        Objects.requireNonNull(request, "request");

        Sort sort = switch (request.order()) {
            case NAME_ASC -> Sort.by(
                    Sort.Order.asc("fullName"),
                    Sort.Order.asc("id"));
            case NAME_DESC -> Sort.by(
                    Sort.Order.desc("fullName"),
                    Sort.Order.asc("id"));
        };

        PageRequest pageable = PageRequest.of(
                request.number(),
                request.size(),
                sort);

        Page<JpaCustomerView> rows = repository.findBy(
                JpaCustomerExamples.from(filter),
                ReadPlans.pageAs(
                        JpaCustomerView.class,
                        pageable));

        return rows.map(row -> new CustomerSummary(
                row.getId().toString(),
                row.getFullName()));
    }
}
~~~

This adapter knows the `fullName` path and `Long` ID type. `Page.map` converts each element while preserving page metadata; there is no need to manually reconstruct total counts from page length.

### 8.3. MongoDB Adapter

~~~java
import java.util.Objects;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Repository;

@Repository("mongoCustomerReader")
public class MongoCustomerReader implements CustomerReader {

    private final MongoCustomerRepository repository;

    public MongoCustomerReader(MongoCustomerRepository repository) {
        this.repository = repository;
    }

    @Override
    public Page<CustomerSummary> search(
            CustomerFilter filter,
            CustomerPage request) {

        Objects.requireNonNull(request, "request");

        Sort sort = switch (request.order()) {
            case NAME_ASC -> Sort.by(
                    Sort.Order.asc("displayName"),
                    Sort.Order.asc("id"));
            case NAME_DESC -> Sort.by(
                    Sort.Order.desc("displayName"),
                    Sort.Order.asc("id"));
        };

        PageRequest pageable = PageRequest.of(
                request.number(),
                request.size(),
                sort);

        Page<MongoCustomerView> rows = repository.findBy(
                MongoCustomerExamples.from(filter),
                ReadPlans.pageAs(
                        MongoCustomerView.class,
                        pageable));

        return rows.map(row -> new CustomerSummary(
                row.getId(),
                row.getDisplayName()));
    }
}
~~~

This adapter knows the `displayName` path, `String` ID type, and MongoDB repository. It does not use JPA entities or JPA metadata to derive queries.

Custom types in the example should be imported according to your application's package structure. The shared model should live in a package independent of storage types; each store's mapper, projection, and repository belong in that store's adapter branch.

### 8.4. Choosing an Implementation Explicitly

If both adapters are registered as beans, a constructor requiring only `CustomerReader` will have multiple candidates. You can pick the adapter at the configuration layer or via a qualifier:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class CustomerSearchService {

    private final CustomerReader reader;

    public CustomerSearchService(
            @Qualifier("jpaCustomerReader") CustomerReader reader) {
        this.reader = reader;
    }
}
~~~

This example selects the JPA branch. Switching the chosen store does not require the caller to know entity/document field names, though data sources and repository factories still must be configured properly.

Do not infer that having two implementations means the application automatically syncs data, fails over on errors, or yields identical results at all times. Those behaviors are separate requirements that must be explicitly designed.

## 9. Controlling the Meaningful Parts of the Shared Contract

Two adapters sharing the same return type is not enough to claim they are equivalent. Examine the meaning of each capability:

| Aspect | What Can Be Described Commonly | What Must Be Defined per Store |
| --- | --- | --- |
| Filter fields | Country, name prefix, status | Domain paths and storage mapping |
| Condition combination | In this lesson, AND of all present criteria | How the adapter expresses it in queries |
| String matching | Prefix search requirement, case-insensitive | Collation, Unicode, expressions, and index usability |
| Absent value | `null` in filter means do not filter | Difference among missing field, null field, and stored value |
| Projection | ID and name to return | Projection kind, mapping rules, and data actually read |
| Pagination | Zero-based page index, bounded size | Page read cost, counting, and effect of mutating data |
| Sorting | Ascending/descending by name | Property name, null order, collation, and ID type |
| Transaction | Business consistency requirement | Transaction manager and mechanism of each store |
| Reactive execution | Separate asynchronous read need, if any | Interfaces, return types, and lifecycle of the reactive API |

### 9.1. Matching Rules Are Not Automatically Uniform

`startsWith().ignoreCase()` expresses the same intent in both mappers. However, do not infer that it handles every Vietnamese character, diacritic, Unicode normalization form, or special character identically.

If high search consistency across sources is required, consider storing a normalized search field at write time and applying the same normalization rule to inputs. In that case, define how that field is updated and how existing data is migrated.

Do not silently change a “prefix” requirement into “contains”, arbitrary regex, or full-text search just because one store supports it more conveniently. Those changes alter the business contract.

### 9.2. Stable Order Within One Store Differs from Identical Order Across Two Stores

Adding `id` after name breaks ties when multiple customers share a name within the same store. However:

- `Long` IDs and `String` IDs can order differently.
- Stores may sort strings or `null` values under different rules.
- Inserted or deleted data can still cause pages to shift.

If a comparable order across multiple stores is needed, pick a shared business key and define an appropriate sort rule. Merely appending internal IDs does not create that guarantee.

### 9.3. Do Not Silently Ignore Unsupported Criteria

Suppose later a requirement adds `minimumRevenue`, while the current adapter only uses QBE with simple value matching.

If the adapter ignores the new criterion and returns data as usual, the caller silently receives broader results than requested. That is a contract bug.

Reasonable ways forward:

1. Use an appropriate query tool inside the adapter to enforce the condition properly.
2. Split the advanced requirement into a separate contract if it only belongs to one store.
3. Explicitly reject the unsupported request before returning results.

Do not load all records and filter in Java as a default workaround. That can break totals, break pagination, and sharply increase cost.

## 10. When Expanding Filters, Pick the Right Tool Inside the Adapter

QBE fits certain value- and string-based filters. It is not a universal tool for every predicate.

| New Requirement | Why the Implementation Must Be Revisited |
| --- | --- |
| Date ranges or greater-than/less-than comparisons | Probes do not express range comparisons directly |
| Nested AND/OR condition groups | `matchingAll` or `matchingAny` is not an arbitrary predicate tree |
| Grouped statistics or total revenue | This is an aggregation need, not simple entity filtering |
| Full-text search or relevance ranking | Store-specific features and capabilities apply |
| Complex relationships or collections | Data models and query shapes differ |
| Cursors or scrolling | Read positions and support must be evaluated separately |

You can preserve the shared filter model as long as the business semantics can be fulfilled in the adapters. The JPA implementation can switch to a tool such as Specifications or custom queries; the MongoDB implementation can use appropriate query or aggregation APIs.

What must be preserved is the input/output contract and published semantics. There is no requirement for both stores to keep using `Example` merely so the code looks superficially similar.

If a field is meaningful only to one source—such as a search option tied specifically to document structure—consider a dedicated request type. Avoid stuffing every store-specific feature into one shared DTO full of parameters that each adapter only partially understands.

## 11. Same Filter Model for Finding, Counting, and Checking Existence

A `from(filter)` mapper can serve different operations within the right adapter:

~~~java
CustomerFilter filter =
        new CustomerFilter("VN", "An", true);

Example<CustomerEntity> example =
        JpaCustomerExamples.from(filter);

long total = jpaRepository.count(example);
boolean present = jpaRepository.exists(example);
~~~

Or use fluent callbacks if that matches your code organization:

~~~java
long total = jpaRepository.findBy(
        JpaCustomerExamples.from(filter),
        query -> query.count());

boolean present = jpaRepository.findBy(
        JpaCustomerExamples.from(filter),
        query -> query.exists());
~~~

The snippets above are alternative options, not a requirement to call all of them in a single request.

For MongoDB, use the MongoDB mapper and repository. Do not pass `Example<CustomerEntity>` into the document repository.

Points to maintain:

- Total counts must use the exact same filter definition as the list.
- `exists` answers for the whole matching set, not just the content of one page.
- If `Page` already provides the total needed for display, calling `count` again is usually unnecessary.
- Separate reads do not automatically observe the exact same data state.
- A shared filter model does not create a transaction spanning multiple stores.

When an application has multiple transaction managers, configure transaction scope per adapter appropriately. Do not assume an arbitrary transaction annotation uniformly covers every data source.

If an adapter returns a stream or uses a reactive API, lifecycle and resource-management contracts must also be represented explicitly. Do not use a shared callback that keeps a query alive longer to hide those differences.

## 12. Illustrating the Contract on Corresponding Data

Assume both stores contain customers with the same business data below. Internal IDs from the two sources may differ.

| Customer | Name | Country | active |
| --- | --- | --- | --- |
| A | An Nguyen | VN | true |
| B | Anh Pham | VN | true |
| C | Binh Tran | VN | true |
| D | An Le | VN | false |
| E | An Smith | US | true |

Create the request:

~~~java
CustomerFilter filter =
        new CustomerFilter(" vn ", " an ", true);

CustomerPage request =
        new CustomerPage(0, 20, CustomerOrder.NAME_ASC);
~~~

After normalization:

~~~text
country = "VN"
namePrefix = "an"
active = true
~~~

On the sample data using ASCII characters in names, both adapters are expected to return customers A and B after mapping to the shared result. The remaining customers are excluded due to prefix, status, or country mismatch.

Cases to clarify in real implementations:

| Input or Data | Meaning to Preserve |
| --- | --- |
| `active = false` | Filter for `false` status, do not omit the filter |
| `active = null` | Apply no status condition |
| Prefix containing only whitespace | After normalization, do not filter by name |
| No criteria present | This example permits matching all, while still paginating |
| Two people with the same name | Include a tie-breaker criterion in each store |
| Names with diacritics or different Unicode forms | Requires explicit rules and test data per contract |
| Criterion unsupported by an adapter | Do not silently ignore it |
| Out-of-range page | Content may be empty even when the filter still has matches |

These are scenarios illustrating the contract, not a claim that tests were executed against a specific database engine. When applying them in a project, business guarantees must be verified against your actual adapters, configuration, and data.

## 13. Common Design Mistakes

| Mistake | Consequence | Proper Organization |
| --- | --- | --- |
| Using one entity as the filter DTO for all sources | Leaks mappings and hidden conditions | Create a dedicated business filter model |
| Casting an `Example` to another domain type | Fails to convert probe or metadata | Build `Example` per adapter |
| Putting physical column or field names into the shared contract | Callers depend on store schemas | Use business criterion names and map locally |
| Assuming a generic callback guarantees compatibility | Projection errors or missing runtime support | Verify adapter capabilities before reusing |
| Sharing one mutable probe across requests | Filter mutates unexpectedly | Create a fresh probe each time an `Example` is built |
| Retaining a query to run after the callback | Exceeds the API-guaranteed lifetime | Return the result inside the callback |
| Silently changing matching mode when switching stores | Two sources return semantically different result sets | Preserve the contract or declare differences |
| Using internal IDs to promise identical cross-source ordering | Ordering can still differ | Define a shared key and sort rules if required |
| Stuffing every store feature into one DTO | Confusing contract and ignored criteria | Separate shared parts from store-specific requirements |

Good reuse begins with a clearly defined filter model. `Example`, matchers, projections, and fluent callbacks are tools for implementing that contract; they still remain tied to each domain and the real capabilities of each store.
