# Do Not Mix Entities Loaded from Different Databases or Tenants

Spring Data Neo4j (SDN) can work with multiple databases on the same Neo4j DBMS and supports selecting a database per tenant. However, a Java object does not carry the identity of the database it was read from. `@Id` only identifies an entity within the scope of the graph SDN is currently accessing; the same ID value can exist in multiple databases or across multiple tenants.

Therefore, an entity loaded from tenant A must not be used as an entity of tenant B. When the tenant context changes between two repository calls, SDN may route the subsequent operation to a different database. If you continue saving the old object, the application might create a node in the wrong place, update the wrong node that happens to share the same ID, or create relationships to data outside the intended tenant.

This lesson explains the boundary between databases and tenants, how SDN selects databases, why transactions must preserve the tenant context, how to design safe entity references and caches, and how to write tests that detect cross-database data mixing.

## Databases, Graphs, and Tenants Are Distinct Scopes

A Neo4j DBMS can manage multiple databases. Each standard database is an independent data and transaction domain. In an application, distinguish between:

- **DBMS:** the Neo4j server or cluster managing the databases.
- **Database:** the graph domain selected for a session or transaction.
- **Tenant:** the customer, organization, or data space the application is serving.
- **Entity:** a Java object mapped to a node or graph read from a database within a specific context.

There are two common ways to partition tenants:

| Strategy | Organization | Data Boundary |
|---|---|---|
| Database-per-tenant | Each tenant uses a dedicated database | Database name identifies the tenant |
| Shared database | Multiple tenants share one database | A property such as `tenantId` distinguishes data |

In the database-per-tenant model, two databases can both contain a `Person` with `employeeCode = "E-01"`. Those two nodes are two distinct entities even though their IDs have the same value.

In the shared database model, nodes live in one shared graph. Every query must restrict by `tenantId`; selecting the database alone cannot replace tenant predicates in queries.

Diagram of the two strategies:

~~~text
Database-per-tenant

Neo4j DBMS
  |
  +-- tenant_acme
  |     +-- Person E-01
  |     +-- Department D-01
  |
  +-- tenant_zen
        +-- Person E-01
        +-- Department D-01


Shared database

Neo4j DBMS
  |
  +-- application
        +-- Person {tenantId: "acme", employeeCode: "E-01"}
        +-- Department {tenantId: "acme", code: "D-01"}
        +-- Person {tenantId: "zen", employeeCode: "E-01"}
        +-- Department {tenantId: "zen", code: "D-01"}
~~~

Never treat two objects with the same `@Id` as the same entity if they come from two different databases. When passing a reference between layers or across a message queue, carry both the data scope and the ID.

## Why Loaded Entities Do Not Know Their Source Database

Suppose two databases contain data:

~~~text
tenant_acme:
  Person { employeeCode: "E-01", fullName: "Lan Nguyen" }

tenant_zen:
  Person { employeeCode: "E-01", fullName: "Minh Tran" }
~~~

Both nodes can be mapped to the same Java type:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String fullName;

    protected Person() {
    }

    public String getEmployeeCode() {
        return employeeCode;
    }

    public String getFullName() {
        return fullName;
    }

    public void rename(String newName) {
        this.fullName = newName;
    }
}
~~~

The `Person` object holds only `employeeCode` and `fullName`. It does not hold `tenant_acme` or `tenant_zen` as part of its identity. If the object is loaded while the current tenant is `acme`, and the context later switches to `zen`, a new repository call can target the `tenant_zen` database.

Example of a dangerous flow:

~~~text
1. Tenant context = acme
2. people.findById("E-01")
   -> reads Lan from tenant_acme

3. Tenant context changes to zen

4. people.save(personAcme)
   -> database selection is re-evaluated for the new transaction
   -> operation may run against tenant_zen
~~~

In that case, an object originating from graph A is used against graph B. If B already has a node with the same ID, the write operation can mutate B's node based on the object's mapping and state; if it does not exist yet, it can create an invalid node. If the object also holds relationships, saving may create links to a node with the same ID in database B instead of the node the object originally referenced in database A.

The SDN documentation warns that the database name is requested for each new transaction. Switching databases between calls can cause the application to retrieve fewer or more entities than expected, or save entities into the wrong database. Consequently, the database/tenant context must remain stable throughout the entire use case.

## Static and Dynamic Database Selection in SDN

SDN supports static or dynamic database selection via `DatabaseSelectionProvider`. The provider is consulted before repositories or templates interact with Neo4j.

### Selecting a fixed database

If the application always uses one database, you can create a static provider:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;

@Configuration
public class Neo4jDatabaseConfig {

    @Bean
    DatabaseSelectionProvider databaseSelectionProvider() {
        return DatabaseSelectionProvider
            .createStaticDatabaseSelectionProvider("application");
    }
}
```

All repositories and `Neo4jTemplate` using this provider will operate against the `application` database. In Spring Boot, SDN also offers static database configuration; verify the property name and binding behavior against the Spring Boot/SDN version in use.

SDN does not auto-create databases. Databases and access permissions must be provisioned beforehand using administration tools or appropriate migrations.

### Selecting a database by authenticated tenant

With database-per-tenant, the provider can look up the database from an application-managed tenant context:

~~~java
import java.util.Optional;

public interface TenantDatabaseResolver {

    Optional<String> currentDatabaseName();
}
~~~

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;

@Configuration
public class TenantNeo4jConfig {

    @Bean
    DatabaseSelectionProvider databaseSelectionProvider(
            TenantDatabaseResolver resolver) {

        return () -> resolver.currentDatabaseName()
            .map(DatabaseSelection::byName)
            .orElseThrow(() ->
                new IllegalStateException("No authenticated tenant database")
            );
    }
}
~~~

`TenantDatabaseResolver` is an application component. It must obtain the tenant from an authenticated identity and map the tenant to a database name inside a controlled registry. Never take a database name directly from a request body, query string, or client-controlled header and use it as the database name.

If a tenant is mandatory, fail closed when no tenant can be found. Returning `DatabaseSelection.undecided()` when a tenant is missing can cause queries to run against the default database and leak data.

### Database scope of a Neo4j Driver Session

One Driver can be shared across multiple databases on the same DBMS, but each Session is bound to a specific database. When using the Java Driver directly, select the database when creating the session:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

try (Session session = driver.session(
        SessionConfig.builder()
            .withDatabase("tenant_acme")
            .build())) {

    long count = session.executeRead(tx ->
        tx.run("MATCH (p:Person) RETURN count(p) AS total")
            .single()
            .get("total")
            .asLong()
    );
}
~~~

The session and transaction in this example operate within `tenant_acme`. Create a separate session per database/unit of work and close it after use. If the database is omitted, the Driver uses the server's default database, which can cause a query to run in an unintended place. With SDN, `DatabaseSelectionProvider` handles database selection for repositories/templates instead of opening sessions manually.

### Using the same provider for client and transaction manager

When configuring SDN infrastructure manually, `Neo4jClient` and `Neo4jTransactionManager` must share the same `DatabaseSelectionProvider` instance. SDN verifies whether the database selected in a client call matches the database of the managed transaction.

Example client configuration:

~~~java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.Neo4jClient;

@Bean
Neo4jClient neo4jClient(
        Driver driver,
        DatabaseSelectionProvider databaseSelectionProvider) {

    return Neo4jClient.create(driver)
        .withDatabaseSelectionProvider(databaseSelectionProvider)
        .build();
}
~~~

If the application needs to declare the transaction manager manually, use the same provider:

~~~java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
PlatformTransactionManager transactionManager(
        Driver driver,
        DatabaseSelectionProvider databaseSelectionProvider) {

    return new Neo4jTransactionManager(driver, databaseSelectionProvider);
}
~~~

This example is for manually managed infrastructure. If Spring Boot already auto-configures repositories, clients, and the transaction manager, provide the provider bean according to that version's conventions and let auto-configuration use it; do not create an extra manager/client that is out of sync with the running infrastructure.

## Keeping the Tenant Context Unchanged Within a Transaction

A business transaction should operate on a single database/tenant. Read, validate, and save entities within the same transaction boundary:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository people;
    private final TenantContext tenantContext;

    public PersonService(
            PersonRepository people,
            TenantContext tenantContext) {
        this.people = people;
        this.tenantContext = tenantContext;
    }

    @Transactional
    public Person renamePerson(String employeeCode, String newName) {
        String tenantId = tenantContext.requireTenantId();

        Person person = people.findById(employeeCode)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));

        if (!tenantContext.isCurrentTenant(tenantId)) {
            throw new IllegalStateException("Tenant context changed");
        }

        person.rename(newName);
        return people.save(person);
    }
}
~~~

This example illustrates pinning and verifying the tenant context during a use case. In database-per-tenant, the repository is already routed to the tenant's database. If the application uses a shared database, repository queries still need the `tenantId` condition; you cannot rely solely on `DatabaseSelectionProvider`.

Never change the tenant context in the middle of a transaction. Nor should you open a transaction for tenant A and then call a client whose provider returns tenant B. SDN can detect database selection mismatches inside a managed transaction and raise an error; treat this as a data-boundary bug to fix, not an error to suppress.

Avoid holding loaded entities across request boundaries or putting entities into a shared cache and reusing them under a different tenant context. If deferred processing is needed, pass an explicit reference and reload the entity within the target tenant context.

## Passing References Instead of Entities Across Tenant Boundaries

An entity is not a global identifier. When sending work through a message queue, storing a reference in a cache, or calling another service, create a value object that includes the scope:

~~~java
public record PersonReference(
    String tenantId,
    String employeeCode
) {
}
~~~

In many systems, `tenantId` alone is enough because the application has a registry mapping tenants to databases. If an internal task genuinely needs to carry a database name, that value must be produced by a trusted resolver; never accept a database name supplied directly by an external client.

The consumer receiving the reference authenticates/authorizes the tenant, establishes the appropriate context, and reloads the entity. Pseudocode:

~~~java
public Person loadForProcessing(PersonReference reference) {
    tenantAuthorizer.requireAccess(reference.tenantId());

    return tenantContext.callAs(
        reference.tenantId(),
        () -> people.findById(reference.employeeCode())
            .orElseThrow(() ->
                new IllegalArgumentException("Person not found")
            )
    );
}
~~~

`tenantContext.callAs` is an illustrative application API; the implementation must keep the context active throughout repository calls and transactions. With reactive pipelines, the context must remain active until the publisher completes or is cancelled.

Avoid doing this:

~~~java
// Unsafe: the object carries no database provenance.
Person person = event.getPerson();
people.save(person);
~~~

Using a reference ensures the target service loads the right entity from the right database and enforces authorization where the data is accessed.

## Relationships Cannot Connect Nodes in Two Different Databases

A Neo4j relationship always connects two nodes within the same graph. You cannot create a `WORKS_IN` relationship from a `Person` in database `tenant_acme` to a `Department` in database `tenant_zen`.

Example model within one database:

~~~text
tenant_acme

(Person E-01) -[:WORKS_IN]-> (Department D-01)
~~~

If `Person` and `Department` were loaded from two different databases, a `@Relationship` property does not turn them into a cross-database relationship. Saving the graph may create wrong nodes/relationships in the currently selected database or fail due to mismatched mapping and data.

If business logic needs to reference another tenant, store a scoped business reference instead of declaring a direct SDN relationship:

~~~java
public record DepartmentReference(
    String tenantId,
    String departmentCode
) {
}
~~~

The service receiving the reference verifies permission to access the target tenant and reads `Department` from the corresponding database. If data from two tenants must be displayed together, the application aggregates both results into a DTO at the service layer.

Do not use `@Relationship` as a mechanism for linking graphs across databases. Nor should you use Neo4j `elementId` as a global key to look up nodes in another database; internal IDs do not replace an identifier pair consisting of scope and business ID.

## Shared Database: tenantId Must Be Present in Queries

If multiple tenants share one database, `DatabaseSelectionProvider` cannot distinguish rows/nodes of data. It only selects the database; it does not automatically add a `tenantId` filter to every query.

Entities can carry a tenant key:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String tenantId;
    private String employeeCode;
    private String fullName;

    protected Person() {
    }

    public Person(
            String id,
            String tenantId,
            String employeeCode,
            String fullName) {
        this.id = id;
        this.tenantId = tenantId;
        this.employeeCode = employeeCode;
        this.fullName = fullName;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getEmployeeCode() {
        return employeeCode;
    }
}
~~~

In a shared database, the property annotated with `@Id` must distinguish nodes within that database. If `employeeCode` is only unique per tenant, do not use that value alone as a shared ID across all tenants. Use a global ID such as a UUID or a tenant-namespaced ID (for example `acme:E-01`), while keeping `tenantId` for filtering and authorization checks. Composite uniqueness on `(tenantId, employeeCode)` protects the business key; it does not turn `@Id` into a composite key.

Repositories need tenant-scoped methods:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findPersonByIdAndTenantId(String id, String tenantId);

    Optional<Person> findByTenantIdAndEmployeeCode(
        String tenantId,
        String employeeCode
    );
}
~~~

The service gets the tenant from the authenticated context:

~~~java
public Person findPerson(String id) {
    String tenantId = tenantContext.requireTenantId();

    return people.findPersonByIdAndTenantId(id, tenantId)
        .orElseThrow(() -> new IllegalArgumentException("Person not found"));
}
~~~

Do not expose a lookup-by-ID-only method on tenant access paths unless the ID is guaranteed global and authorization is enforced at another layer. Custom `@Query`, `Neo4jClient`, and batch queries must also include the tenant predicate.

Example Cypher with a tenant predicate:

~~~cypher
MATCH (p:Person {
    id: $id,
    tenantId: $tenantId
})
RETURN p;
~~~

For business keys that are unique only within a tenant, you can create a composite uniqueness constraint:

~~~cypher
CREATE CONSTRAINT person_tenant_employee_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.tenantId, p.employeeCode) IS UNIQUE;
~~~

If rules require both properties to always be present, add an appropriate existence constraint or node key constraint on editions/versions that support it. Composite uniqueness alone does not require the properties to exist.

## Caches, Batches, and Background Jobs Must Also Be Tenant-Scoped

Entity-mixing bugs do not happen only in repositories. Anywhere objects or IDs are stored must preserve the right scope:

| Component | Safe Key or Payload |
|---|---|
| Database-per-tenant cache | `(databaseName, entityId)` or `(tenantId, entityId)` |
| Shared database cache | `(tenantId, entityId)` |
| Message queue | `tenantId` + business ID; database name determined by resolver |
| Batch import/export | One tenant/database per batch or partition |
| Pagination/cursor | Bound to the initial tenant and query filter |
| Bookmark | Used only within the same database scope |
| Audit log | Explicitly records the processed tenant/database |
| In-memory map | Keyed by scope and ID, not ID alone |

For example, a cache keyed only by `employeeCode` could return tenant A's data to tenant B if both tenants share the same code. Keys should include scope:

~~~java
String cacheKey = tenantId + ":" + employeeCode;
~~~

With database-per-tenant, cache keys can use the resolver-validated database name. With a shared database, you must use the tenant ID because all entities reside in the same database.

Batches should group work by tenant/database. If a batch contains entities from multiple databases, split it into groups and run a separate transaction per group. Never toggle the tenant context repeatedly while a transaction or graph save is still executing.

## Reactive Applications: Tenant Context Lives in Reactor Context

In reactive applications, do not rely on `ThreadLocal` or imperative `SecurityContextHolder` to select the tenant. A pipeline can switch threads between operators; the tenant context must be propagated in the Reactor Context or via reactive security context mechanisms.

SDN provides `ReactiveDatabaseSelectionProvider` returning `Mono<DatabaseSelection>`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;

import reactor.core.publisher.Mono;

@Configuration
public class ReactiveTenantNeo4jConfig {

    static final String TENANT_DATABASE = "tenantDatabase";

    @Bean
    ReactiveDatabaseSelectionProvider reactiveDatabaseSelectionProvider() {
        return () -> Mono.deferContextual(context ->
            Mono.justOrEmpty(context.<String>getOrEmpty(TENANT_DATABASE))
                .map(DatabaseSelection::byName)
                .switchIfEmpty(Mono.error(
                    new IllegalStateException("Missing tenant database context")
                ))
        );
    }
}
~~~

The web or security layer sets the context after authenticating the tenant:

~~~java
public Mono<Person> findPersonForTenant(
        String tenantDatabase,
        String employeeCode) {

    return people.findById(employeeCode)
        .contextWrite(context ->
            context.put(
                ReactiveTenantNeo4jConfig.TENANT_DATABASE,
                tenantDatabase
            )
        );
}
~~~

This example uses a `tenantDatabase` mapped by a server resolver from an authenticated identity. Never take this value directly from a client payload. In real applications, the provider and reactive security components should read from the same trusted tenant context source.

`ReactiveDatabaseSelectionProvider` must be used consistently with `ReactiveNeo4jTransactionManager` and `ReactiveNeo4jClient`. While a reactive transaction is active, operations in the pipeline must continue using the same database selection. Do not switch to another tenant mid-pipeline by overriding the Reactor Context in a sub-segment.

## Bookmarks and Transactions Must Not Be Mixed Across Databases

Bookmarks represent a committed state in one database so subsequent transactions can wait for data synchronization across a cluster. A bookmark is not an entity ID and not a token shareable across all tenants.

In a multi-database environment:

- Use bookmarks with sessions targeting the same database.
- Never take a bookmark from `tenant_acme` and attach it to a session for `tenant_zen`.
- Bookmarks from the `system` database have a special role in certain database-creation administration operations; that exception does not apply to entity data flows between tenants.
- Keep operations requiring causal consistency in the same session or use a properly scoped bookmark manager.
- Never try to use bookmarks to join transactions of two databases into a single transaction.
- When a business operation must write to two databases, design coordination at the application layer.

Neo4j defines each standard database as a transaction domain; a single transaction cannot span multiple databases. Therefore, you cannot expect a single SDN `@Transactional` to guarantee atomicity across two independent tenant databases.

If multiple databases must be updated, explicitly define ordering, retry behavior, and compensation. You can use a saga/outbox or an orchestration workflow: each database commits in its own transaction, while overall state is managed by the application. Never assume rolling back the first database will automatically roll back an already committed transaction in the second database.

## Testing to Detect Entity Mixing

An integration test suite for database-per-tenant should create two databases or two isolated graphs containing the same business ID:

~~~text
tenant_acme: Person E-01, fullName = "Lan"
tenant_zen:  Person E-01, fullName = "Minh"
~~~

Scenarios to verify:

1. Reading `E-01` in tenant A returns Lan.
2. Reading `E-01` in tenant B returns Minh.
3. An entity loaded from A is never passed directly to B's write service.
4. A transaction running in A cannot call a client configured for B.
5. Relationships of entity A are written only in graph A.
6. The cache never returns entity A when accessed under tenant B.
7. Background jobs reload entities from references carrying tenant scope.
8. Bookmarks from A are never applied to session B.
9. When tenant context is missing, the provider denies access instead of selecting the default database.
10. With a shared database, queries missing a tenant predicate are caught by tests or code inspection.

Example test verifying the same ID returns different data depending on tenant context:

~~~java
@Test
void sameBusinessIdIsResolvedWithinCurrentTenant() {
    tenantContext.runAs("acme", () -> {
        Person person = people.findById("E-01").orElseThrow();
        assertThat(person.getFullName()).isEqualTo("Lan");
    });

    tenantContext.runAs("zen", () -> {
        Person person = people.findById("E-01").orElseThrow();
        assertThat(person.getFullName()).isEqualTo("Minh");
    });
}
~~~

This is pseudocode illustrating `tenantContext.runAs`. A real implementation must preserve the context across the entire transaction and subscription. If reactive, use `StepVerifier` with `contextWrite` and test two subscriptions with separate tenant contexts.

Another crucial test ensures the provider does not switch databases mid-transaction:

~~~java
@Transactional
public void updatePersonAndDepartment(String employeeCode) {
    Person person = people.findById(employeeCode).orElseThrow();

    // All operations in the method must continue using the same tenant/database.
    departmentRepository.findByCode(person.getDepartmentCode());
    people.save(person);
}
~~~

In tests, attempt to alter the tenant context midway through the method and verify that the application rejects it or SDN detects the database selection mismatch. Do not catch this error and proceed with saving.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `@Id` as a global identifier | Identical IDs in two databases are confused as one entity | Pair database/tenant scope with the entity ID |
| Saving an entity loaded from tenant A under context B | Writes wrong node or creates relationships in the wrong graph | Reload the entity using a reference inside the target tenant |
| Changing tenant between calls in one use case | Reads/writes go to different databases | Keep tenant context fixed within the transaction |
| Using separate providers for `Neo4jClient` and transaction manager | Queries may choose a different database than the transaction | Use the same provider instance |
| Falling back to the default database when tenant context is missing | Can read/write the wrong tenant | Fail closed when tenant cannot be determined |
| Taking database name from an untrusted request | Callers can select databases outside their authorization | Resolve tenant from authentication and an allowlist |
| Assuming the provider filters tenants in a shared database | Queries can read other tenants' data | Add `tenantId` predicates to every query |
| Keying cache only by entity ID | Cache hits can return another tenant's object | Include tenant/database in cache keys |
| Creating `@Relationship` between entities from two databases | No valid cross-database graph relationship exists | Use a reference DTO and resolve separately |
| Sharing bookmarks across two databases | Causal context is invalid or unguaranteed | Keep bookmarks within the same database |
| Expecting one transaction to commit multiple databases | Atomicity is not guaranteed | Use separate transactions and an orchestration workflow |
| Passing entities through queues/background jobs | Consumers may process objects under another tenant context | Pass tenant scope and business ID, then reload |

## Hands-On Exercise

Using an application managing `Person`, `Department`, and the `WORKS_IN` relationship:

1. Create two databases `tenant_acme` and `tenant_zen`, each having a `Person` with `employeeCode = "E-01"` but different names.
2. Write a `DatabaseSelectionProvider` selecting the database from an authenticated tenant context.
3. Verify the repository returns the right `Person` when the tenant context is Acme and Zen.
4. Load an entity in Acme, switch to Zen, and try saving; identify the risk and refactor the design to reload via a reference.
5. Create `WORKS_IN` relationships within each database and verify endpoints belong to the same graph.
6. Try referencing a `Department` from another database; replace it with `DepartmentReference` and resolve through a service.
7. Write a test verifying the provider rejects access when no tenant context is present.
8. Configure `Neo4jClient` and `Neo4jTransactionManager` to use the same provider.
9. For a reactive application, use `ReactiveDatabaseSelectionProvider` and Reactor Context to select the database.
10. For a shared database, add `tenantId` to `Person` and write repository methods with tenant predicates.
11. Create cache keys containing tenant/database scope and verify two tenants with identical IDs are never mixed.
12. Design a workflow that writes to two databases using two separate transactions and describe how retries/compensation handle a failure in one step.

When working with multiple databases or tenants in SDN, treat the database/tenant as part of identity and transaction boundaries. Keep the tenant context stable, use unified providers, pass scoped references instead of entities loaded elsewhere, filter by `tenantId` in shared databases, and never share caches or bookmarks across databases. This prevents reading, writing, or linking one tenant's graph into another tenant's graph.

Official references:

- [Spring Data Neo4j FAQ - Multiple databases and tenant selection](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [DatabaseSelectionProvider API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/DatabaseSelectionProvider.html)
- [ReactiveDatabaseSelectionProvider API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveDatabaseSelectionProvider.html)
- [Neo4j Operations Manual - Database administration and transaction domains](https://neo4j.com/docs/operations-manual/current/database-administration/)
- [Neo4j Java Driver Manual - Session and database selection](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual - Bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/)
