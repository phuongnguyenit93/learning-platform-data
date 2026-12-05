# When should you return a projection instead of a full entity?

In the **Projection interface** chapter of the **SPRING_DATA_COMMONS** module, the first question is: what data and behavior does the caller actually need from the repository? A list screen may only need a customer ID, name, and email; an operation that updates customer information needs to work with the domain model and its corresponding persistence mechanism.

**Prefer a projection for a read requirement with a clear set of properties. Prefer an entity when you need to execute domain behavior on an aggregate or update its state.** Then check the capabilities of the store module and the query type being used, because Commons provides the shared abstraction while the actual data retrieval is handled by each store.

## 1. A projection expresses a purposeful view

A repository typically works with an aggregate root, such as `Customer`. A projection lets you declare a result type that exposes only the properties required for a given read use case. With an interface projection, Spring Data creates a runtime proxy to provide the declared accessors. See [Spring Data Commons — Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html).

Suppose an application has a `Customer` domain type with the following properties:

| Property | Java Type | Role |
| --- | --- | --- |
| `id` | `Long` | Customer identifier |
| `fullName` | `String` | Display name |
| `email` | `String` | Contact address |
| `phoneNumber` | `String` | Phone number |
| `active` | `boolean` | Active status |
| `internalNote` | `String` | Internal note |
| `createdAt` | `Instant` | Creation timestamp |

A contact list only needs the first three properties. You can describe that need with a dedicated interface:

```java
public interface CustomerContactView {

    Long getId();

    String getFullName();

    String getEmail();
}
```

These getters express the `id`, `fullName`, and `email` properties of the domain type. This interface does not represent the entire customer: it does not provide the phone number, internal note, or behavior to change the email.

To preserve the intended semantics of a projection, `CustomerContactView` is a type outside the entity's inheritance hierarchy. Do not have `Customer` implement this interface and assume that returning the interface turns the read into a projection; returning an interface that belongs to the entity's type hierarchy may still return the materialized entity. This rule is also stated in the [Spring Data MongoDB projection documentation](https://docs.spring.io/spring-data/mongodb/reference/repositories/projections.html).

### "Full entity" does not mean all associations are loaded

In this lesson, "returning a full entity" refers to returning the domain entity type rather than a result type with a narrower property scope. It does not guarantee that all associations, collections, or lazy data are loaded eagerly.

Therefore, there are two distinct questions:

- **What is in the return contract?** An entity, a projection interface, or a DTO?
- **What does the store actually read, and when?** Which properties, columns, fields, associations, and specific query round trips?

Choosing the return type helps design the contract. To draw conclusions about the amount of data read, you need to examine how the store executes that contract.

## 2. Cases where you should return a projection

### Lists, lookup tables, and search results

A customer table displaying `id`, `fullName`, and `email` does not need to carry internal notes only to discard them when rendering. `CustomerContactView` makes the read requirement explicit directly in the repository signature.

The design benefit is clear even before measuring performance: callers know which three properties they are allowed to use, and changes to the customer model do not automatically add extra fields to this contract.

### A read feature using a stable set of properties

For example, exporting a contact list for a customer care campaign only needs ID, name, and email. If every row shares the same structure, a purposefully named projection helps align the output across consumers.

Conversely, if a feature constantly needs additional properties to check business rules, reconsider whether the projection was chosen too narrowly. Avoid reading a projection and immediately querying the entity for each row just to fill in missing data.

### Need to reduce coupling to the entity structure

The persistence model may contain business-supporting information, metadata, and associations unrelated to a particular screen. A small result type makes the read side less dependent on that entire model.

This is especially useful when the same entity serves multiple features: a contact list needs the email, a delivery screen needs the address, and an administration screen may need creation and update metadata. Each requirement should have a property set justified by the feature using it.

### Opportunity to reduce retrieved data

A projection can help the store select less data when the projection type and query type allow optimization. This is worth considering when results contain many rows or the entity has large, rarely used properties.

However, fewer getters do not by themselves prove that correspondingly fewer columns or fields are read from the source. You should separate the benefit of a small contract from performance gains, which must be verified against actual execution.

## 3. Cases where you should work with the entity

### Need to invoke domain behavior or update an aggregate

Suppose a customer changes their email. The application needs to validate the request, apply the email-change rules, and persist the new state. A view consisting of three getters is not a substitute for the aggregate that performs this behavior.

As an illustrative flow, suppose `Customer` has a domain method `changeEmail`:

```java
Customer customer = repository.findById(customerId)
        .orElseThrow(() -> new IllegalArgumentException(
                "Customer not found"));

customer.changeEmail(newEmail);

Customer saved = repository.save(customer);
```

`CrudRepository` defines `findById` to retrieve an entity and `save` to persist an instance of the repository's entity type. When saving, use the returned value if you need to continue working with the saved state. See [CrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html).

The snippet above only illustrates the choice of object type. Transaction boundaries, version checking, and update rules must be designed according to the store module and the application's domain requirements.

### Need to evaluate a rule set using aggregate state

A business operation may require multiple related pieces of data rather than just a few fields for display. If splitting into multiple projections forces the service to stitch state back together to make a decision, working with the aggregate may express the requirement more clearly.

This does not mean every check must load an entity. A question like "does this customer exist?" may be better suited to `existsBy…`; if you only need a count, consider `countBy…`. Match the answer shape to the question before choosing between an entity or a projection.

### Required data is already available in the same flow

If the entity has already been loaded to handle a valid domain operation, issuing an extra projection query just to re-fetch three values you already have does not necessarily provide any benefit. You can map the needed response data from the existing entity.

For example, after changing an email successfully, the service can construct the response DTO from `saved`. A projection is a query choice; you do not need to turn every response-building step into a new query.

## 4. Repository example with both a projection read path and an entity path

The types below are placed in an application configured with a Spring Data store and mapping for `Customer`. The example does not pick a specific store's mapping annotations.

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {

    List<CustomerContactView> findByActiveTrueOrderByIdAsc();

    Optional<CustomerContactView> findContactById(Long id);
}
```

The repository has three capabilities with distinct meanings:

| Method | Result | Purpose |
| --- | --- | --- |
| `findByActiveTrueOrderByIdAsc()` | List of contact views | Display active customers |
| `findContactById(id)` | A contact view if present | Read contact details for one customer |
| `findById(id)` inherited from `CrudRepository` | Entity if present | Work with a customer under the CRUD contract |

`Optional<CustomerContactView>` expresses querying for a single result that may not be found. Commonly supported return types are described in [Repository query return types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html); also verify your store's capabilities.

### Do not change a base method's return type to create a projection

In a repository extending `CrudRepository<Customer, Long>`, do not redeclare `findById(Long)` with return type `Optional<CustomerContactView>`. That type is incompatible with the inherited CRUD method; nor is it the standard way to turn a base method into a projection query.

In the example, `findContactById` is a separate query method: the descriptive part `Contact` sits before `By`, while the condition remains the `id` property. This naming keeps the two usage paths clear without altering the CRUD contract.

## 5. Using projections in a read service

A service can use a projection directly internally, then build a stable response type for external consumers. The following example uses Java 17 or later for `record` and `Stream.toList()`.

```java
public record CustomerContactResponse(
        Long id,
        String fullName,
        String email) {

    public static CustomerContactResponse from(
            CustomerContactView view) {

        return new CustomerContactResponse(
                view.getId(),
                view.getFullName(),
                view.getEmail());
    }
}
```

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class CustomerContactService {

    private final CustomerRepository repository;

    public CustomerContactService(CustomerRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public List<CustomerContactResponse> listActiveContacts() {
        return repository.findByActiveTrueOrderByIdAsc()
                .stream()
                .map(CustomerContactResponse::from)
                .toList();
    }

    public Optional<CustomerContactResponse> getContact(Long id) {
        Objects.requireNonNull(id, "id");

        return repository.findContactById(id)
                .map(CustomerContactResponse::from);
    }
}
```

The read flow in this example is:

```text
Contact list request
    -> Query by active status
    -> CustomerContactView: id, fullName, email
    -> CustomerContactResponse
    -> Consumer of the result
```

Mapping to the response does not read the entity again. It only uses the three getters already on the projection. The response type also avoids leaking the projection proxy outside the application layer.

This is a design choice, not a mandatory rule that every projection must be wrapped in a DTO. If an internal layer only needs to read a few values within the same context, it can use the projection interface directly.

The two read methods have different criteria: the list only fetches active customers, while `findContactById` filters solely by ID. If the detail read feature must also only return active customers, you must add the corresponding condition to the query and usage rules. A projection does not add that filter automatically.

### Reshaping a response vs. reducing data at the source

Compare the two approaches:

| Approach | When data is narrowed |
| --- | --- |
| Read `Customer`, then build DTO | Narrows the representation after reading the entity |
| Query returning `CustomerContactView`, then build DTO | Declares the properties to read right in the query contract, then shapes the response |

Both approaches can produce a response with only three fields. Looking at the JSON output alone is not enough to know what the database read.

Similarly, `ProjectionFactory.createProjection(type, source)` creates a view from an existing source object; this API does not execute a query to replace a previous one. Therefore, wrapping an already loaded entity in a projection does not retroactively reduce the data read by the completed query. This follows from the [ProjectionFactory](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/projection/ProjectionFactory.html) contract.

## 6. Optimization capabilities depend on projection shape and store

### Start with a clear property set

`CustomerContactView` only declares getters matching properties of `Customer`. This is a closed projection, which makes it straightforward to determine the required input values. If you use `@Value`/SpEL expressions that access the source object arbitrarily, the projection becomes an open projection and loses the same ability to infer the property set for optimization. See [Closed and Open Projections](https://docs.spring.io/spring-data/mongodb/reference/repositories/projections.html#projections.interfaces.closed).

At the abstraction level, `ProjectionInformation` describes the input properties and indicates whether providing only those properties is sufficient to make the proxy work. This helps explain why how a projection is declared affects the ability to analyze what data must be read. See [ProjectionInformation API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/projection/ProjectionInformation.html).

In this introductory lesson, keep the interface simple. A small computed field can be constructed in the DTO from the values already read; there is no need yet to introduce dynamic expressions accessing the entire source object into the projection.

### With JPA, watch out for nested properties and associations

Spring Data JPA typically uses a `Tuple` query to construct proxies for interface projections. With derived queries, limiting the selection applies to top-level properties; nested properties that cause joins may materialize the entire joined target. See [Using Projections with JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html#projections.jpa).

Therefore, expanding a projection from three simple fields to an address, a list of orders, or multiple associations does not guarantee the query remains as lightweight as the few getters visible in the interface. You need to inspect the actual query and the data returned.

### With other stores, verify the exact support mechanism

In MongoDB, data is organized by documents; in JPA, reads go through a relational mapping model and provider. Do not apply SQL column-based explanations across every Spring Data module.

The common thread of this lesson is designing the result type around the read requirement. What you need to verify in your project is whether the store supports that projection form, whether the query type in use takes advantage of the property set, and how nested properties are fetched.

Do not assume that a `@Query` annotation, a native query form, or an aliasing mechanism in one module has the exact same contract in another module.

### Fewer properties still require controlling row count

A list returning three properties but containing millions of elements can still overwhelm the application. A projection narrows the shape of each result; pagination, slicing, or scrolling controls how many results are fetched. Those are two complementary decisions.

Methods returning `List` in this lesson keep the examples concise and suitable for small practice datasets. For lists that can grow large, design an incremental retrieval mechanism supported by your store.

## 7. Choosing based on specific needs

| Need | Recommended direction | Reason |
| --- | --- | --- |
| Contact table showing only ID, name, email | Interface projection | Small and clear set of properties |
| Detail view reading only specific fields | Suitable projection or DTO | A detail screen can still use a dedicated view |
| Change email according to customer business rules | Entity/aggregate for the update flow | Requires domain behavior and state for updating |
| Check whether a matching customer exists | `existsBy…` when supported | No need to return a whole object |
| Only need total customer count | `countBy…` or appropriate count query | The answer is a numeric value |
| Already have the entity after an update | Map response data from that entity | Can avoid an unnecessary re-read |
| Aggregated data not matching a single entity | Dedicated reporting result type | Should not force it into a full entity shape |
| Want every screen to share one getter-heavy view | Revisit each screen's requirements | An overly broad view defeats the purpose of a projection |

A practical decision process:

1. Write down the values the caller needs to use, along with any behaviors to execute.
2. If you only need existence or a count, choose the corresponding answer type.
3. If you need aggregate update behavior, decide how to work with the entity and transactions.
4. If you only read a clear set of properties, consider a projection or DTO.
5. Verify store capabilities and query execution before drawing performance conclusions.

Do not pick an entity just because the repository manages that entity; and do not pick a projection just because an interface is shorter than a class. The result type should be justified by a concrete usage requirement.

## 8. Boundaries to understand when designing read contracts

### A projection is not a stripped-down entity to be saved

Do not construct a new `Customer` from three projection fields and treat it as a complete replacement for an existing customer. When saving an object missing required state, the outcome depends on insert/update mechanics, mapping, and the store; properties absent from the view are not automatically assumed to "stay unchanged."

If you receive a request to change an email, load or update through a well-designed business flow. A projection used for reading should not become an implicit input for a full-aggregate write operation.

### Fewer getters are not an authorization mechanism

Omitting `internalNote` from the view ensures the contact contract only exposes selected fields. However, rules governing which customers a user is allowed to read must still be enforced through proper access rules and queries.

For example, a multi-tenant application still needs to restrict data by tenant. A view with only name and email does not automatically restrict which tenant a customer belongs to.

### Do not add getters "just in case"

Every getter should correspond to a current read requirement. Adding phone numbers, notes, auditing metadata, and multiple associations into a shared contact view can gradually turn the view back into the shape of the entity.

When requirements diverge clearly, consider views named to reflect their purpose. At the same time, avoid creating lots of nearly identical interfaces if they do not express a real difference in usage.

### Do not claim optimization numbers without evidence

When migrating a query from an entity to a projection, key things to observe are:

- Properties, columns, or fields actually requested from the data source.
- Number of queries issued, especially with nested associations.
- Number of rows returned and transferred payload size.
- Mapping overhead and processing time with representative data.

These are evaluation criteria during integration, not measured results from this lesson. A projection with a well-designed contract still needs to be evaluated under actual queries and workload.

## 9. Practice exercise: choosing the right result type

Suppose a system has three features:

| Feature | Data or behavior needed |
| --- | --- |
| Active customer list | ID, name, email |
| Delivery screen | ID, name, phone number, and delivery address |
| Change email | Apply email-change rules and save the new state |

Perform the following steps in a project configured with an appropriate store:

1. Choose the result type for each feature and explain based on the required data or behavior.
2. Declare `CustomerContactView` and a query method for the active customer list.
3. Read the results using the getters, then create a response containing only the fields for the contact feature.
4. Keep `CrudRepository`'s `findById` for flows working with the entity; use a separately named query method for the projection by ID.
5. Explain why adding a nested address to the view requires reviewing how the store retrieves data.
6. Compare reading an entity then mapping a DTO vs. reading a projection directly from the query: which one only reshapes the output, and which one has the opportunity to narrow data at the source?
7. For the delivery screen, define a separate set of properties instead of adding every field to the contact view.
8. State what data needs to be observed before claiming the projection approach reduces time or data read.

The expected outcome is a well-reasoned decision for each requirement: read views provide enough data to fulfill the feature, while domain flows use the proper object and the store's update mechanism. The examples in this lesson illustrate contract design; they are not test run reports or performance benchmarks.
