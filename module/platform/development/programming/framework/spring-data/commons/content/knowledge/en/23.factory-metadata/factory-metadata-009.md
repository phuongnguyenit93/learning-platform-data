# RepositoryInvoker and Dispatching Invocations From Infrastructure

## 1. The Problem: Infrastructure Knows the Domain Type but Not the Concrete Repository

An internal admin tool may need to read records of many data types. For the customer screen, it works with `Customer`; for the product screen, it works with `Product`. If every operation requires casting to `CustomerRepository` or `ProductRepository`, the infrastructure layer quickly becomes coupled to every repository in the application.

In the **Factory and Metadata** chapter of the **SPRING_DATA_COMMONS** module, `RepositoryInvoker` is the bridge between repository metadata and executing invocations. It provides an API to dispatch certain repository operations without requiring callers to hold the concrete repository interface type. The API resides in `org.springframework.data.repository.support` and targets synchronous invocations. [RepositoryInvoker API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/RepositoryInvoker.html).

After this lesson, you should be able to explain how repositories are selected by domain type, distinguish discovered technical capabilities from access authorization, pass properly typed IDs and query parameters, and preserve the boundaries of the data store behind the repository. This knowledge serves building adapters or frameworks; specific business workflows remain easier to read when invoking typed repositories or application services directly.

## 2. From Metadata to Actual Invocation

The path can be divided into three responsibilities:

| Component | Responsibility in the Dispatch Flow |
| --- | --- |
| `Repositories` | Looks up repository beans and metadata by domain type inside a `ListableBeanFactory` |
| `RepositoryInvokerFactory` | Supplies the invoker corresponding to a domain type |
| `RepositoryInvoker` | Inspects available operation groups and invokes the repository |

`Repositories.getRepositoryFor(Customer.class)` locates the repository managing customers. `getRepositoryInformationFor(Customer.class)` retrieves the corresponding metadata. Distinguish these APIs from `getRepositoryInformation(CustomerRepository.class)`, which accepts a **repository interface**. Confusing these two `Class<?>` arguments is a common cause of empty lookup results. [Repositories API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/Repositories.html).

```mermaid
sequenceDiagram
    participant A as Infrastructure adapter
    participant F as RepositoryInvokerFactory
    participant R as Repositories and metadata
    participant I as RepositoryInvoker
    participant P as Repository proxy
    participant S as Store implementation
    A->>F: getInvokerFor(Customer.class)
    F->>R: Look up repository and metadata
    F-->>A: Matching invoker
    A->>I: hasFindOneMethod()
    I-->>A: true or false
    A->>I: invokeFindById(rawId)
    I->>P: Invoke method with converted ID
    P->>S: Execute store operation
    S-->>A: Result via call chain
```

The diagram shows responsibilities, not a promise that every call re-scans the bean factory. Caching and implementation selection are internal details of the factory. When designing integrations, keep dependencies on public interfaces rather than directly instantiating internal invoker implementations.

### Invoker Factory Differs From Repository Factory

The repository factory builds the repository proxy and attaches store execution mechanics. The invoker factory works with **already existing** repositories, creating a dispatch layer for infrastructure to call them. Thus, `getInvokerFor(Customer.class)` does not replace configuring repository scanning, domain mapping, or data connectivity.

`DefaultRepositoryInvokerFactory` has constructors accepting `Repositories`, or additionally a `ConversionService`. It selects an invocation strategy suited to the repository interface, preferring typed calls when available. [DefaultRepositoryInvokerFactory API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/DefaultRepositoryInvokerFactory.html).

In the default source linked below, repositories implementing both `PagingAndSortingRepository` and `CrudRepository` take the paging invoker branch; repositories with `CrudRepository` take the CRUD branch; remaining cases use the reflection branch. The factory caches invokers by domain type and throws an error if no matching repository is found. The implementation names in the selection branches are internal details, not bean types an application should instantiate directly. [DefaultRepositoryInvokerFactory Source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/repository/support/DefaultRepositoryInvokerFactory.java).

## 3. Reading Capabilities Before Executing Operations

`RepositoryInvoker` extends `RepositoryInvocationInformation`. The four primary capability checks are:

| Check | Meaning for Repository Capability |
| --- | --- |
| `hasSaveMethod()` | A save method is recognized |
| `hasFindOneMethod()` | A single-record lookup method is recognized |
| `hasFindAllMethod()` | A collection-read method is recognized |
| `hasDeleteMethod()` | A delete method is recognized |

The check is still named `hasFindOneMethod()`, while the ID lookup call is `invokeFindById(...)`. There is no requirement for a repository to declare a method literally named `findOne` just for this check to return `true`. [RepositoryInvocationInformation API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/RepositoryInvocationInformation.html).

For example, a read-only repository can intentionally declare only part of a contract:

```java
import java.util.Optional;
import org.springframework.data.repository.Repository;

interface CustomerLookupRepository extends Repository<Customer, Long> {
    Optional<Customer> findById(Long id);
}
```

This is an **alternative** to the full repository in the next example, not an instruction to register both repositories managing `Customer` at once. Assume `Customer` is a store-recognized domain class and only one matching repository exists in the lookup scope.

With this option, an adapter can allow reading by ID while handling the absence of save, delete, or find-all. That the store is capable of saving data does not make `save(...)` appear on the selected repository contract.

Technical capability and access policy are two separate conditions. `hasDeleteMethod()` returning `true` only says infrastructure can find a delete operation; user deletion permissions, current tenant, and business invariants must still be enforced by the application. Similarly, a rule like "accounts may only be closed after settling all balances" requires a dedicated application service; it cannot be inferred from CRUD metadata.

## 4. Minimal Configuration for a Read Adapter

Snippets in this section target a Spring application already configured with a storage module and repository scanning. `Customer` has a `Long` `id` property and a `String` `lastName` property, mapped appropriately for the store. Spring Data Commons provides abstractions; the Commons dependency alone does not create a database or storage repository implementation.

Full repository used for the example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;
import org.springframework.data.repository.query.Param;

interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                PagingAndSortingRepository<Customer, Long> {

    Page<Customer> findByLastName(
            @Param("lastName") String lastName,
            Pageable pageable);
}
```

Since Spring Data 3.0, sorting interfaces no longer automatically extend the corresponding CRUD interface. The example intentionally extends both to demonstrate all required capabilities. Extending only `Repository` and selectively copying CRUD signatures is also a valid way to define a contract. [Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html).

### 4.1. Initializing the Registry and Factory

The following configuration is for demos that do not yet have these infrastructure beans. Each `public` class goes in its own Java file in the demo application; the snippets here are lesson material.

```java
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.repository.support.DefaultRepositoryInvokerFactory;
import org.springframework.data.repository.support.Repositories;
import org.springframework.data.repository.support.RepositoryInvokerFactory;
import org.springframework.format.support.DefaultFormattingConversionService;

@Configuration
public class RepositoryInvocationConfig {

    @Bean
    Repositories infrastructureRepositories(ApplicationContext context) {
        return new Repositories(context);
    }

    @Bean
    RepositoryInvokerFactory infrastructureInvokerFactory(
            Repositories infrastructureRepositories) {

        var conversions = new DefaultFormattingConversionService();

        // Register converters for custom IDs or parameters here.
        return new DefaultRepositoryInvokerFactory(
                infrastructureRepositories, conversions);
    }

    @Bean
    InfrastructureReader infrastructureReader(
            Repositories infrastructureRepositories,
            RepositoryInvokerFactory infrastructureInvokerFactory) {

        return new InfrastructureReader(
                infrastructureRepositories, infrastructureInvokerFactory);
    }
}
```

If the application already has multiple beans of the same type, select the intended bean with qualifiers or adjust existing configuration. The example creates a dedicated `ConversionService` so the conversion flow is explicit; converters registered for Spring MVC do not automatically become converters for this instance.

### 4.2. Dispatching Read by ID

```java
import java.util.Objects;
import java.util.Optional;
import org.springframework.data.repository.support.Repositories;
import org.springframework.data.repository.support.RepositoryInvoker;
import org.springframework.data.repository.support.RepositoryInvokerFactory;

public final class InfrastructureReader {

    private final Repositories repositories;
    private final RepositoryInvokerFactory invokers;

    public InfrastructureReader(
            Repositories repositories,
            RepositoryInvokerFactory invokers) {

        this.repositories = Objects.requireNonNull(repositories);
        this.invokers = Objects.requireNonNull(invokers);
    }

    public Optional<?> findOne(Class<?> domainType, Object rawId) {
        Objects.requireNonNull(domainType, "domainType");
        Objects.requireNonNull(rawId, "rawId");

        if (!repositories.hasRepositoryFor(domainType)) {
            throw new IllegalArgumentException(
                    "No repository registered for " + domainType.getName());
        }

        RepositoryInvoker invoker = invokers.getInvokerFor(domainType);

        if (!invoker.hasFindOneMethod()) {
            throw new UnsupportedOperationException(
                    "Repository does not provide an ID-based lookup operation");
        }

        return invoker.invokeFindById(rawId);
    }
}
```

Call sites can pass `reader.findOne(Customer.class, "42")`. The example expects the factory to use the configured conversion service to convert the string into a `Long` ID. A validly converted ID with no matching record must be represented differently from a malformed ID.

If the adapter receives a resource name from external input, map that name through an application-managed registry, such as `customers -> Customer.class`. Access authorization runs before the read call. Do not use request data to dynamically load arbitrary classes and decide domain types.

`Optional<?>` in the example indicates the adapter does not know the domain type at compile time. When passing results out to a UI or API, the application needs a clear output contract, such as DTOs or per-resource serializers.

## 5. IDs, Saved Data, and Return Results

### 5.1. Metadata-Driven ID Conversion

The invoker pipeline uses the ID type in metadata and `ConversionService` to adapt input IDs. Thus, a generic adapter can accept strings from a path and still invoke a repository using `Long` or `UUID`, provided the corresponding converter is available. For custom or composite IDs, explicitly define conversion rules; there is no guarantee that any arbitrary string can be converted. [ReflectionRepositoryInvoker Source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/repository/support/ReflectionRepositoryInvoker.java).

In application design, separate three outcomes:

| Scenario | Interpretation at Application Boundary |
| --- | --- |
| `"42"` converts to `Long`, record exists | Return read result |
| `"42"` converts, but no record exists | Handle "not found" per API contract |
| `"abc"` fails to convert to `Long` | Report invalid input data |

Do not catch every exception and return `Optional.empty()`: doing so makes format errors and database connection failures look like missing records. The adapter should preserve the underlying cause internally, then map errors to stable responses at the boundary.

### 5.2. Saving a Prepared Entity

A write operation via an invoker begins with a valid domain object:

```java
RepositoryInvoker invoker = factory.getInvokerFor(Customer.class);

if (!invoker.hasSaveMethod()) {
    throw new UnsupportedOperationException("Repository does not allow saving");
}

// customer has already been constructed and validated by the application service.
Customer saved = invoker.invokeSave(customer);
```

This snippet assumes `factory` and `customer` are already in scope. Incoming JSON, `Map<String, Object>`, or DTOs do not automatically become entities just by being passed to `invokeSave`. Perform binding, validation, and field-level modification permission checks before invoking the repository. After saving, use the returned object for further processing.

If a write flow spans multiple business changes, keep transaction boundaries at an appropriate application service. Calling an invoker does not design a transaction spanning multiple repositories or multiple data stores.

### 5.3. Deletion and "Record Gone" Outcomes

`invokeDeleteById(id)` returns `void`; there is no deleted-row counter in the invoker contract. If the application needs to confirm a business condition before deleting, handle that condition within a business flow with an appropriate transaction boundary. A separate read followed by a separate delete does not guarantee the record did not change between calls.

## 6. Pagination and Sorting: Watch the Fallback Path

The `RepositoryInvoker` contract returns `Iterable<Object>` for both `invokeFindAll` variants. With `Pageable`, it prefers an operation accepting `Pageable`, then one accepting `Sort`, then a no-arg full read. With `Sort`, it prefers an operation accepting `Sort`, then a no-arg full read. Hence, passing a `PageRequest` is not enough to guarantee the data store limited the number of records. [invokeFindAll Contract](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/RepositoryInvoker.html).

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

var pageable = PageRequest.of(0, 20, Sort.by("id").ascending());

if (!invoker.hasFindAllMethod()) {
    throw new UnsupportedOperationException("No list-read operation available");
}

Iterable<Object> rows = invoker.invokeFindAll(pageable);

if (rows instanceof Page<?> page) {
    long total = page.getTotalElements();
    int pageNumber = page.getNumber();
    // Use page.getContent(), total, and pageNumber to build the pagination DTO.
} else {
    // Use the output contract for a result collection without Page metadata.
}
```

The `instanceof` branch only detects the result shape after the call. If an endpoint requires source-side pagination, the application must verify pagination capability **before** the call, via resource configuration or inspecting the concrete repository contract. Do not rely on this branch as a read-limit safeguard.

A resource registry design can state three independent policies: whether list reading is allowed, whether the repository must support `Pageable`, and the maximum page size at the boundary. For instance, a customer endpoint requires pagination, while a small country reference list may use a full-read contract. Both policies are more specific than `hasFindAllMethod()`.

Also, do not cast every `Iterable` to `Page`. Returning `Iterable` also does not mean data is being streamed incrementally from the database; actual loading behavior depends on the repository method and store.

## 7. Dispatching a Known Query Method

CRUD uses standard call points. For custom queries, infrastructure can use `invokeQueryMethod(method, parameters, pageable, sort)`. It still invokes an existing repository method; parsing derived query names or handling declared queries belongs to the repository and store system.

The following example invokes the exact `findByLastName` declared in `CustomerRepository`:

```java
import java.lang.reflect.Method;
import java.util.Optional;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.support.RepositoryInvoker;
import org.springframework.data.repository.support.RepositoryInvokerFactory;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

public final class CustomerSearchAdapter {

    private final RepositoryInvokerFactory factory;

    public CustomerSearchAdapter(RepositoryInvokerFactory factory) {
        this.factory = factory;
    }

    public Optional<Object> searchByLastName(String lastName) {
        Method method = approvedSearchMethod();

        MultiValueMap<String, Object> parameters = new LinkedMultiValueMap<>();
        parameters.add("lastName", lastName);

        Pageable pageable = PageRequest.of(
                0, 20, Sort.by("id").ascending());

        RepositoryInvoker invoker = factory.getInvokerFor(Customer.class);
        return invoker.invokeQueryMethod(
                method, parameters, pageable, Sort.unsorted());
    }

    private static Method approvedSearchMethod() {
        try {
            return CustomerRepository.class.getMethod(
                    "findByLastName", String.class, Pageable.class);
        } catch (NoSuchMethodException ex) {
            throw new IllegalStateException(
                    "Adapter query declaration does not match repository", ex);
        }
    }
}
```

`@Param("lastName")` explicitly sets the name so the key in `MultiValueMap` matches the parameter. With this call, `Pageable` is passed via its dedicated argument. In the reflection branch, parameters are typically prepared by name and converted via the conversion service; if name discovery relies on bytecode, compilation settings must preserve parameter names. [Parameter Preparation Mechanics](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/repository/support/ReflectionRepositoryInvoker.java).

The result in the example is an `Optional<Object>` holding the query result object, expected to be a `Page<Customer>`. A page with empty content is still a page object; the adapter must inspect content to conclude there are no matching customers. Do not use `Optional.isPresent()` alone as the condition for "query returned rows."

The adapter fixes both the `Method` and parameter name. In systems allowing selection among multiple queries, build an allowlist of approved methods and input rules for each method. Metadata helps list or cross-check query methods; deciding which queries to expose belongs to the application. Do not turn an arbitrary method name directly from a request into execution permission.

## 8. Preserving Spring Data Commons Boundaries

Using a shared abstraction does not mean every store provides identical behavior. When extending adapters, establish clear boundaries:

| Related Module Topic | Remaining Responsibility Outside Invoker |
| --- | --- |
| Derived query | The store must support the query interpretation and operators used |
| Projection | Repository query and projection configuration determine output data shape |
| Query by Example | Needs a repository with matching executor and store support for desired matchers; invoker API has no dedicated QBE call point |
| Repository fragment | Extension methods need dedicated contracts and call handling rather than inferring from the four CRUD capabilities |
| Auditing | Needs auditing configuration, auditor source, and appropriate storage module mapping |
| Transaction | Needs transaction manager and transaction boundaries appropriate for the store |
| Reactive or coroutine | Needs integration designed for the corresponding abstractions; do not assume this synchronous API replaces them |

For example, an admin UI wanting to filter with QBE must check and use the corresponding repository's QBE contract. Calling `invokeFindAll(pageable)` does not automatically apply an `Example` built elsewhere. Similarly, returning a projection containing only `id` and `lastName` requires the query or output transformation layer to declare that requirement explicitly.

Having the invoker call the repository bean routes the call through the proxy and mechanisms configured there. From that alone, you cannot conclude Bean Validation, auditing, or authorization are automatically active. Each mechanism must be configured, supplied with proper context data, and triggered along the actual execution path.

If the same domain type has multiple repositories or appears in multiple stores, specify the selection policy right in configuration. `getInvokerFor(domainType)` does not take a store name in its signature. A generic adapter needs an explicit registry to avoid relying on bean ordering or configuration coincidence.

## 9. Diagnosing Errors at the Right Responsibility Layer

| Symptom | What to Examine First |
| --- | --- |
| Invoker not found | Whether the domain type has a repository within `Repositories` scope; whether it was confused with the repository interface |
| Missing read/save/delete operation | Which methods the repository contract exposes; whether capabilities were checked |
| Valid ID but empty result | Record does not exist or is not visible in the current query context |
| ID conversion failed | ID type in metadata and converters actually used by the factory |
| Failed to bind query parameter | Name in `@Param`, map keys, value types, and compiler parameter-name retention |
| Passed `PageRequest` yet still reads many records | Whether repository supports source-side pagination or fell back |
| Error inside the store | Mapping, query, connectivity, data constraints, or storage module transactions |

When logging, useful fields are the selected resource, domain type, operation kind, and request correlation ID. Avoid logging entire entities or all query parameters if they contain personal data. The goal is separating dispatch errors from execution errors so you fix the right layer.

## 10. Practice Exercise With Observable Criteria

Perform this in a demo application with a single configured store and a valid `Customer` domain:

1. Register the full `CustomerRepository` and call `InfrastructureReader.findOne(Customer.class, "42")`. Observe both record-present and record-absent cases separately.
2. Call the same adapter with `"abc"` when the ID is `Long`. The result must surface an input error rather than turning into "not found."
3. Replace the repository contract with the ID-lookup-only alternative. Do not register both options simultaneously. Observe capabilities, then attempt a list-read request.
4. With a pagination-capable repository, invoke a list read with page size 20. Inspect both result shape and how the store enforces the limit; note the difference between list-read capability and pagination capability.
5. Call `CustomerSearchAdapter.searchByLastName(...)` with a last name that has data and one without data. Compare the outer `Optional` with the inner `Page` content.
6. Add a custom ID to another demo resource and register a converter on the factory's conversion service. Test both valid and invalid formats.

When explaining results, always point out who decides each step: the registry picks the domain, metadata identifies the contract, the invoker dispatches, the repository proxy executes, and the store processes data. This separation keeps shared infrastructure extensible while preserving individual repository semantics.
