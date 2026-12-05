# ReactiveDatabaseSelectionProvider and Data from Reactor Context

A reactive Spring Data Neo4j application can serve multiple tenants, with each tenant using a separate Neo4j database. Instead of creating a `ReactiveNeo4jClient` per request, the application can provide a `ReactiveDatabaseSelectionProvider` to select the database when the reactive operation is subscribed to. When the tenant is stored in the Reactor `Context`, the provider reads that value using `Mono.deferContextual()` and returns the corresponding `DatabaseSelection`.

This approach allows database selection to travel with the reactive pipeline regardless of which thread the request runs on. To ensure tenant isolation, authenticate the tenant before writing to the context, map the tenant to an allowed database from an allowlist, use the same provider for the client and the transaction manager, and keep the same database throughout an entire transaction.

## 1. Database Selection in Reactive Spring Data Neo4j

`ReactiveDatabaseSelectionProvider` is a functional interface in the `org.springframework.data.neo4j.core` package. Its `getDatabaseSelection()` method returns `Mono<DatabaseSelection>`:

```java
public interface ReactiveDatabaseSelectionProvider {
    Mono<DatabaseSelection> getDatabaseSelection();
}
```

The provider tells SDN which database the next reactive query should run against. `DatabaseSelection.byName("tenant_a")` selects a database by name; `DatabaseSelection.undecided()` tells the server to use the default database.

SDN also provides two built-in providers:

```java
ReactiveDatabaseSelectionProvider fixedTenant =
        ReactiveDatabaseSelectionProvider
                .createStaticDatabaseSelectionProvider("tenant_a");

ReactiveDatabaseSelectionProvider defaultDatabase =
        ReactiveDatabaseSelectionProvider.getDefaultSelectionProvider();
```

A static provider fits when the entire application always uses a single database. A provider reading from the Reactor Context fits when the database changes per tenant or per request.

An empty `Mono<DatabaseSelection>` means using the default database. In a multi-tenant application, you must decide explicitly how to handle a missing tenant: either reject the request to fail closed, or intentionally use the default database if that is a designed policy. Never accidentally fall back to the default database when the context is missing.

## 2. Why Use Reactor Context Instead of ThreadLocal?

A reactive pipeline can hop across multiple threads due to `publishOn`, `subscribeOn`, or schedulers. A value stored in a `ThreadLocal` is bound only to the current thread, so it is not a reliable place to hold the tenant for the entire reactive flow.

The Reactor `Context` is attached to the subscriber and propagated upstream along the subscription. Operators such as `Mono.deferContextual()` can read data from `ContextView`, while `contextWrite()` adds or modifies data for the upstream portion of the pipeline.

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate tenant]
    B --> C[Map tenant to allowed database]
    C --> D["contextWrite: store database name"]
    D --> E[Reactive service / transaction]
    E --> F[ReactiveDatabaseSelectionProvider]
    F --> G[deferContextual reads ContextView]
    G --> H[DatabaseSelection.byName]
    H --> I[ReactiveNeo4jClient and transaction manager]
    I --> J[(Tenant database)]
```

The context is per-subscription data, not a global variable. Two concurrent requests can carry two different database names without overwriting each other's data, as long as each request attaches its context properly.

## 3. Defining a Key for Reactor Context

You should group the key into a dedicated class so all components use the same identifier:

```java
public final class TenantDatabaseContext {

    public static final String DATABASE_NAME =
            TenantDatabaseContext.class.getName() + ".databaseName";

    private TenantDatabaseContext() {
    }
}
```

Do not scatter generic keys like `"tenant"` or `"database"` across multiple modules. A namespaced key prevents naming collisions with context data from other libraries.

## 4. Creating a Context-Reading ReactiveDatabaseSelectionProvider

`Mono.deferContextual()` defers reading the context until the publisher is subscribed to. This is crucial: the provider bean is created once at application startup, whereas the database name must be resolved per subscription.

Example of a provider that requires a database name:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
public class TenantDatabaseConfiguration {

    @Bean
    ReactiveDatabaseSelectionProvider reactiveDatabaseSelectionProvider() {
        return () -> Mono.deferContextual(context ->
                context.<String>getOrEmpty(TenantDatabaseContext.DATABASE_NAME)
                        .map(DatabaseSelection::byName)
                        .map(Mono::just)
                        .orElseGet(() -> Mono.error(
                                new IllegalStateException(
                                        "Tenant database is missing from Reactor Context")))
        );
    }
}
```

The provider performs these steps:

1. Waits for subscription to receive the `ContextView`.
2. Reads the database name from the agreed key.
3. Converts the name into a `DatabaseSelection`.
4. Emits an error if no value is present, preventing queries from accidentally running against the default database.

If the application's policy permits using the default database when no tenant is present, you can return `Mono.empty()` when the key is missing:

```java
return () -> Mono.deferContextual(context ->
        Mono.justOrEmpty(context.<String>getOrEmpty(
                        TenantDatabaseContext.DATABASE_NAME))
                .map(DatabaseSelection::byName)
);
```

Per the `ReactiveDatabaseSelectionProvider` contract, `Mono.empty()` indicates the default database. Use this approach only when the fallback is clearly defined and does not weaken tenant isolation.

## 5. Putting the Tenant Database into Context at the Request Boundary

Do not let repositories guess the tenant from entity data. Authenticate the user and resolve the tenant at the application boundary, then attach the database name to the publisher before it is subscribed to.

Example resolver using an allowlist:

```java
import java.util.Map;
import org.springframework.stereotype.Component;

@Component
public class TenantDatabaseResolver {

    private final Map<String, String> databases = Map.of(
            "tenant-a", "tenant_a",
            "tenant-b", "tenant_b"
    );

    public String databaseFor(String authenticatedTenantId) {
        String databaseName = databases.get(authenticatedTenantId);
        if (databaseName == null) {
            throw new IllegalArgumentException("Unknown tenant");
        }
        return databaseName;
    }
}
```

In production, the allowlist is typically loaded from configuration or a protected tenant registry. Do not read the database name directly from query parameters, arbitrary headers, or the request body. The tenant ID must be bound to an authenticated principal and the user must be authorized to access that tenant.

A facade can attach the context to a reactive service:

```java
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class TenantCustomerFacade {

    private final TenantDatabaseResolver databaseResolver;
    private final CustomerService customerService;

    public TenantCustomerFacade(TenantDatabaseResolver databaseResolver,
                                CustomerService customerService) {
        this.databaseResolver = databaseResolver;
        this.customerService = customerService;
    }

    public Mono<Customer> findCustomer(
            String authenticatedTenantId,
            String customerId) {

        String databaseName = databaseResolver.databaseFor(authenticatedTenantId);

        return customerService.findById(customerId)
                .contextWrite(context -> context.put(
                        TenantDatabaseContext.DATABASE_NAME,
                        databaseName));
    }
}
```

`contextWrite()` is placed at the end of the publisher returned by the facade. When subscription occurs, the context propagates upstream to preceding operators, including the transaction interceptor and the provider needing to select the database.

## 6. Combining with Reactive Repositories and @Transactional

Services can use reactive repositories as usual. There is no need to pass the database name into each repository method:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class CustomerService {

    private final ReactiveCustomerRepository customers;

    public CustomerService(ReactiveCustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional(transactionManager = "reactiveTransactionManager")
    public Mono<Customer> findById(String customerId) {
        return customers.findById(customerId);
    }
}
```

`ReactiveDatabaseSelectionProvider` is invoked by the transaction infrastructure when it needs to determine the database. The subscription's context value determines which database the new transaction targets. Repository operations participating in that transaction continue using the same database.

For multi-step write operations, all publishers must be composed into the same pipeline returned by the transactional method:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Customer> createCustomer(Customer customer, AuditEvent event) {
    return customers.save(customer)
            .flatMap(saved -> auditEvents.save(event)
                    .thenReturn(saved));
}
```

Do not call `subscribe()` or `block()` directly inside the service. Doing so can create an independent subscription or break the reactive flow carrying the tenant context. Return the publisher to the caller so that context and transaction are preserved throughout.

## 7. Configuring the Same Provider for Client and Transaction Manager

`ReactiveNeo4jClient` and `ReactiveNeo4jTransactionManager` should use the same database selection provider. This keeps database selection consistent and allows SDN to verify that an operation's database matches the active transaction.

With Spring Boot, declare the provider bean so auto-configuration can use it. A reactive transaction manager must be declared if the application uses reactive transaction management:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;

@Configuration(proxyBeanMethods = false)
public class ReactiveTransactionConfiguration {

    @Bean
    ReactiveNeo4jTransactionManager reactiveTransactionManager(
            Driver driver,
            ReactiveDatabaseSelectionProvider databaseSelectionProvider) {
        return new ReactiveNeo4jTransactionManager(
                driver,
                databaseSelectionProvider);
    }
}
```

If creating `ReactiveNeo4jClient` manually, pass that exact same provider bean into its builder/factory:

```java
@Bean
ReactiveNeo4jClient reactiveNeo4jClient(
        Driver driver,
        ReactiveDatabaseSelectionProvider databaseSelectionProvider) {
    return ReactiveNeo4jClient.create(driver, databaseSelectionProvider);
}
```

Do not create separate providers for the client and the transaction manager if the two providers could return different databases. When configuring manually, also use the same `Driver` instance for the client and the transaction manager. If using Spring Boot auto-configuration, customize only the beans you truly need and avoid declaring duplicate beans that conflict with Boot-provided ones.

## 8. Getting the Tenant from Spring Security in WebFlux

In a WebFlux application, Spring Security stores the reactive security context in the Reactor Context. Use `ReactiveSecurityContextHolder` to read authentication; do not use imperative `ThreadLocal`-based `SecurityContextHolder` inside a reactive flow.

Example illustrating the orchestration layer:

```java
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class SecuredCustomerFacade {

    private final TenantDatabaseResolver databaseResolver;
    private final CustomerService customerService;

    public SecuredCustomerFacade(TenantDatabaseResolver databaseResolver,
                                 CustomerService customerService) {
        this.databaseResolver = databaseResolver;
        this.customerService = customerService;
    }

    public Mono<Customer> findCustomer(String customerId) {
        return ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .map(authentication -> tenantIdFrom(authentication))
                .map(databaseResolver::databaseFor)
                .flatMap(databaseName -> customerService.findById(customerId)
                        .contextWrite(context -> context.put(
                                TenantDatabaseContext.DATABASE_NAME,
                                databaseName)));
    }

    private String tenantIdFrom(
            org.springframework.security.core.Authentication authentication) {
        // Read the authenticated tenant claim from the principal/token.
        return authentication.getName();
    }
}
```

In a real system, `tenantIdFrom` needs to read an authenticated claim or principal attribute and check access permissions for the tenant. Do not assume the username is always the tenant ID unless your application domain defines it that way.

## 9. How contextWrite Placement Affects Context Visibility

The Reactor Context flows from the subscriber upstream. Therefore, `contextWrite` is usually placed outside the publisher that the provider needs to read from:

```java
Mono<Customer> result = customerService.findById(customerId)
        .contextWrite(context -> context.put(
                TenantDatabaseContext.DATABASE_NAME,
                "tenant_a"));
```

Do not place `contextWrite` inside one inner publisher branch and expect other branches to see that value. An inner sequence's context is scoped to that inner sequence.

Confusing example:

```java
Mono<Customer> result = Mono.just(customerId)
        .flatMap(id -> customerService.findById(id)
                .contextWrite(context -> context.put(
                        TenantDatabaseContext.DATABASE_NAME,
                        "tenant_a")))
        .flatMap(customer -> anotherService.process(customer));
```

The context written inside the first `flatMap`'s inner publisher does not automatically become the context of the whole pipeline or the subsequent `flatMap` branch. If all operations in a request need the same tenant, attach the context at the outermost boundary of the pipeline.

## 10. Database Selection Is Determined by the Transaction Boundary

The provider can be queried whenever an operation or a new transaction needs database selection. For an active transaction, the database has already been chosen for that transaction. You cannot switch databases mid-transaction simply by writing a different context value.

Example of what not to do:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<Void> updateAcrossTenants(String id) {
    return tenantARepository.update(id)
            .then(Mono.defer(() -> tenantBRepository.update(id)
                    .contextWrite(context -> context.put(
                            TenantDatabaseContext.DATABASE_NAME, "tenant_b"))))
            .contextWrite(context -> context.put(
                    TenantDatabaseContext.DATABASE_NAME, "tenant_a"));
}
```

One Neo4j transaction is bound to one database. Changing the context in an inner pipeline segment does not automatically create a new transaction. If you need to operate on two databases, design two separate transactions and define how failures between the two steps are handled; do not assume they commit atomically as a single transaction.

For a typical tenant-scoped use case, select the tenant once at the request boundary and keep that value throughout the entire reactive pipeline. Do not mix entities loaded from tenant A's database with repository operations writing to tenant B's database. Entities may share the same ID across two databases while representing completely different data.

## 11. Provisioning Databases and Schemas per Tenant

`ReactiveDatabaseSelectionProvider` only selects an existing database; it does not create new databases. You must provision the database and grant access permissions before serving the tenant.

Each database has its own data, indexes, and constraints. When creating a new tenant database, the onboarding process should:

1. Validate the tenant and verify the tenant ID has not already been assigned another database.
2. Create the database using a privileged administration or migration process.
3. Apply the required indexes, constraints, and schema migrations to the new database.
4. Verify the database is accessible with the application's credentials.
5. Record the tenant ID -> database name mapping in a trusted registry.
6. Only then allow requests to select that database.

Do not allow the application runtime to arbitrarily create databases on demand per request. Separating database administration privileges from normal data read/write privileges reduces risk and makes the tenant lifecycle easier to control.

## 12. Testing the Provider and Tenant Isolation

First, verify that the provider reads the correct database from the Reactor Context:

```java
import org.junit.jupiter.api.Test;
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class TenantDatabaseSelectionTest {

    private final ReactiveDatabaseSelectionProvider provider = () ->
            Mono.deferContextual(context ->
                    context.<String>getOrEmpty(TenantDatabaseContext.DATABASE_NAME)
                            .map(DatabaseSelection::byName)
                            .map(Mono::just)
                            .orElseGet(() -> Mono.error(
                                    new IllegalStateException("Missing tenant database")))
            );

    @Test
    void selectsDatabaseFromSubscriberContext() {
        StepVerifier.create(provider.getDatabaseSelection()
                        .contextWrite(context -> context.put(
                                TenantDatabaseContext.DATABASE_NAME,
                                "tenant_a")))
                .expectNext(DatabaseSelection.byName("tenant_a"))
                .verifyComplete();
    }

    @Test
    void failsWhenTenantDatabaseIsMissing() {
        StepVerifier.create(provider.getDatabaseSelection())
                .expectError(IllegalStateException.class)
                .verify();
    }
}
```

The test above verifies provider logic independently of a Neo4j server. In a complete test file, import `reactor.core.publisher.Mono` and `TenantDatabaseContext` according to your project package.

Integration tests should use a Neo4j instance with at least two pre-provisioned databases:

- Write a node with the same business ID into both `tenant_a` and `tenant_b` databases, but with different property values.
- Call the service with the `tenant_a` context and confirm only tenant A's data is read.
- Call it again with the `tenant_b` context and confirm only tenant B's data is read.
- Run two concurrent requests with two different contexts to confirm there is no tenant leakage across subscribers.
- Open a transaction and try invoking an operation targeting a different database; confirm SDN rejects using a database that does not match the transaction.
- Send a request missing the tenant context and confirm it fails closed if that is the chosen policy.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `SecurityContextHolder` or `ThreadLocal` in WebFlux | Tenant may be lost when the pipeline switches threads | Use Reactor Context or `ReactiveSecurityContextHolder` |
| Reading context when creating the provider bean | No subscription context exists yet, so tenant is missing | Use `Mono.deferContextual()` |
| Forgetting `contextWrite()` at the request boundary | Provider cannot find the database name | Attach context before the reactive pipeline is subscribed to |
| Setting context only in an inner publisher | Other branches cannot see that tenant | Attach context at the outermost pipeline |
| Returning `Mono.empty()` unintentionally when tenant is missing | Requests may hit the default database | Fail closed or explicitly define fallback policy |
| Taking database name directly from the request | Users could select databases outside their granted scope | Authenticate tenant and map through an allowlist |
| Using different providers for client and transaction manager | Database selection may become inconsistent | Use the same provider bean instance |
| Creating transaction manager with a different Driver than the client | Operations may not participate in the same transaction | Use the same Driver instance |
| Switching database inside one transaction | Operation does not match the transaction's database | Select tenant before the transaction and keep it fixed |
| Assuming SDN auto-creates tenant databases | Operations fail because the database does not exist | Provision databases and schemas before onboarding |
| Reusing an entity from one tenant for another tenant | Can read/write the wrong record sharing the same ID | Keep tenant context across the use case and never mix entities across databases |
| Assuming multiple databases share indexes/constraints | A tenant may lack the required schema | Run migrations per database |

## 14. Hands-On Exercise

Build a WebFlux application with two tenants `tenant-a` and `tenant-b`:

1. Create two Neo4j databases `tenant_a` and `tenant_b` using administration tools.
2. Apply the same `Customer` schema to both databases.
3. Create a uniqueness constraint for `Customer.customerId` on each database.
4. Declare a `ReactiveDatabaseSelectionProvider` using `Mono.deferContextual()`.
5. Write a `TenantDatabaseResolver` that maps an authenticated tenant to a database name via an allowlist.
6. Attach the database name to the pipeline using `contextWrite()`.
7. Create a service using `ReactiveCustomerRepository` and `@Transactional` with the reactive transaction manager.
8. Write `customerId = C-01` with different names in the two databases.
9. Send concurrent requests for both tenants and confirm results are not mixed.
10. Try omitting the tenant context and confirm the provider rejects the request.
11. Try switching the database inside the same transaction and observe SDN's validation behavior.
12. Write integration tests for tenant isolation and verify the schema after creating a new tenant database.

After the exercise, you should be able to explain the roles of `ReactiveDatabaseSelectionProvider`, `DatabaseSelection`, `Mono.deferContextual()`, `contextWrite()`, and why the tenant must be selected before the transaction boundary.

## Conclusion

`ReactiveDatabaseSelectionProvider` lets SDN select the database per reactive subscription. Use `Mono.deferContextual()` to read the database name from the Reactor Context and `contextWrite()` to attach the authenticated value at the request boundary. Configure the same provider for the reactive client and transaction manager, keep a single database fixed within each transaction, and provision schemas for each tenant database. Do not use `ThreadLocal` or arbitrary database names from requests; fail closed when a tenant is missing and test concurrent subscriptions to ensure data never leaks between tenants.

## References

- [Spring Data Neo4j – ReactiveDatabaseSelectionProvider API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveDatabaseSelectionProvider.html)
- [Spring Data Neo4j – DatabaseSelection API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/DatabaseSelection.html)
- [Spring Data Neo4j – ReactiveNeo4jClient API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jClient.html)
- [Spring Boot – Working with Neo4j](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.neo4j)
- [Project Reactor – Adding a Context to a Reactive Sequence](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html)
