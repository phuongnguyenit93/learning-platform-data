# Designing Multi-Tenancy by Database or by Data Model

When building a multi-tenant application with Spring Data Neo4j (SDN), there are two common ways to partition data: assigning a dedicated Neo4j database per tenant, or sharing a single database and attaching a tenant key to the graph data. This choice affects data isolation, query routing, transactions, schema migrations, backups, operational overhead, and scalability.

SDN supports static or dynamic database selection, but it does not provide a complete multi-tenancy framework out of the box. The application must still reliably identify the tenant, map the tenant to a database or tenant key, ensure every query respects that scope, and manage the database/schema lifecycle.

## 1. Two Primary Data Partitioning Approaches

Suppose a project management platform has multiple customers. Each tenant owns Person, Team, Project, and the relationships between them.

**Database-per-tenant** creates a dedicated standard database for each tenant:

~~~text
Neo4j DBMS
  +-- tenant_alpha
  |     +-- Person, Team, Project
  +-- tenant_beta
  |     +-- Person, Team, Project
  +-- tenant_gamma
        +-- Person, Team, Project
~~~

Each database holds its own graph. The same label or relationship type can be reused across multiple databases without mixing data.

**Shared database with a tenant key** places multiple tenants' data in the same graph while attaching `tenantId` to tenant-owned nodes and relationships:

~~~text
Neo4j database: application
  +-- Person {tenantId: "alpha", ...}
  +-- Team   {tenantId: "alpha", ...}
  +-- Person {tenantId: "beta", ...}
  +-- Team   {tenantId: "beta", ...}
~~~

Queries must filter by `tenantId` to read or modify only the subgraph belonging to the current tenant.

These two approaches are not merely naming conventions for databases. They define the data boundary and how the application proves a query is only permitted to access the right tenant.

## 2. Comparing Database-per-Tenant and Shared Database

| Criterion | Database-per-tenant | Shared database + tenant key |
| --- | --- | --- |
| Data isolation | Clear database boundary | Relies on the tenant key and every query |
| Routing in SDN | Select database per tenant | Pass `tenantId` to queries |
| Schema/indexes/constraints | Managed per database | Managed as one shared schema |
| Backup/restore for a single tenant | Can operate at the database level | Typically requires per-tenant extraction or restore workflows |
| Cross-tenant queries | Must query each database or build a separate aggregation architecture | Can query one graph, but requires explicit authorization |
| Transactions | Each transaction belongs to one database | One transaction can update multiple tenants in the same database if business rules allow |
| Operational cost | Scales with the number of databases and tenant lifecycle | Fewer databases, shared schema is easier to manage |
| Risk of querying the wrong tenant | Routing to the wrong database | Missing tenant predicate or creating cross-tenant relationships |
| Tenants with vastly different workloads | Easy to move large tenants to dedicated databases | Noisy neighbor issues may arise in the same database |
| Per-tenant schema customization | Possible, but increases migration complexity | Hard to maintain if each tenant requires a different schema |

A separate database establishes a graph boundary at the database level. A shared database shares resources and schema, but requires strict tenant filtering discipline across every data access path.

Neither option is universally best for every application. Base your decision on isolation requirements, tenant scale, workload profile, and database operational capacity.

## 3. When to Choose Database-per-Tenant?

Dedicated databases fit when tenants require strong data isolation, independent retention or backup policies, heavy workloads, or distinct operational requirements.

Commonly suitable cases:

- Tenants have contractual or regulatory requirements regarding data placement and lifecycle.
- You need to back up, restore, export, or delete a single tenant's data along a clear boundary.
- A few tenants have much larger data volumes or traffic than the rest.
- You need to roll out migrations or maintenance per tenant.
- You need to enforce access boundaries at the database level using Neo4j roles and privileges.

Separating databases does not automatically guarantee safety if the application uses a single Neo4j account with access to every database and tenant routing is unchecked. Combine database boundaries with authentication, authorization, and the principle of least privilege.

This model also carries operational overhead: database provisioning, running migrations for each database, health monitoring, backups, restores, database count limits, and offboarding inactive tenants. As tenant count grows rapidly, operations can become the hardest part.

## 4. When to Choose a Shared Database with a Tenant Key?

A shared database fits when there are many tenants, each tenant has moderate data volume, most tenants share the same domain model, and the application benefits from sharing schemas and indexes.

Commonly suitable cases:

- Many small or medium-sized tenants with relatively uniform workloads.
- No requirement for independent database-level backup/restore per tenant.
- Tenants share the same entity model and query rules.
- You want to minimize the number of databases to provision and migrate.
- Consistent tenant scoping can be enforced across services, repositories, and custom Cypher.

The hardest part is ensuring every query includes the tenant predicate. SDN does not automatically inject `tenantId` into all repository queries or custom Cypher just because the application has a tenant concept. A single method missing a tenant filter can read or modify another tenant's data.

A tenant key is a data partitioning mechanism at the model and application layer. It is not equivalent to database-level access control. Test tenant isolation as a security requirement.

## 5. Designing a Tenant Key in a Shared Graph

In a shared database, every tenant-owned node should carry `tenantId`. Business identifier properties typically need to be combined with `tenantId` to form a unique key within the tenant scope.

Example:

~~~cypher
CREATE CONSTRAINT person_tenant_business_id_unique IF NOT EXISTS
FOR (person:Person)
REQUIRE (person.tenantId, person.businessId) IS UNIQUE;

CREATE CONSTRAINT team_tenant_business_id_unique IF NOT EXISTS
FOR (team:Team)
REQUIRE (team.tenantId, team.businessId) IS UNIQUE;
~~~

The constraint guarantees that the combination of `tenantId` and `businessId` is unique. It does not mean `businessId` must be unique across the entire database. In SDN, the property mapped with `@Id` still needs to uniquely identify the entity in the database; do not assume a composite constraint on `tenantId`/`businessId` automatically acts as a composite `@Id`. A clear pattern is to keep a unique technical `id` for `@Id` and use `businessId` as the tenant-scoped business key. Note that a uniqueness constraint alone does not force every node to possess both properties; the application must validate input and consider key/existence constraints if supported by the Neo4j edition and version.

Example entity with a technical ID and a tenant-scoped business ID:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    private String id; // Unique ID within the database

    private String tenantId;
    private String businessId;
}
~~~

Tenant-owned relationships should also be created according to consistent tenant rules. You can store `tenantId` on relationships for easier auditing and filtering:

~~~cypher
MATCH (person:Person {
    tenantId: $tenantId,
    businessId: $personId
})
MATCH (team:Team {
    tenantId: $tenantId,
    businessId: $teamId
})
MERGE (person)-[membership:MEMBER_OF {
    tenantId: $tenantId
}]->(team)
ON CREATE SET membership.joinedAt = datetime()
RETURN person, membership, team
~~~

Both endpoints of the relationship and the relationship property are bound to the current tenant. This reduces the risk of creating an edge connecting nodes from two different tenants.

If the graph contains system-wide shared nodes such as reference catalogs, model them explicitly as a global data group. Do not treat a global node as belonging to the first tenant that created it and then let other tenants link to it arbitrarily.

## 6. Tenant Predicates Must Be Present in Queries

Every query that reads or writes tenant data must take `tenantId` from the authenticated context and include it in the Cypher predicates.

Example querying a `Person` and related `Team` nodes:

~~~cypher
MATCH (person:Person {
    tenantId: $tenantId,
    businessId: $personId
})
MATCH (person)-[membership:MEMBER_OF {
    tenantId: $tenantId
}]->(team:Team {
    tenantId: $tenantId
})
RETURN person, membership, team
~~~

With a repository method:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (person:Person {
            tenantId: $tenantId,
            businessId: $businessId
        })
        RETURN person
        """)
    Optional<Person> findForTenant(
        @Param("tenantId") String tenantId,
        @Param("businessId") String businessId
    );
}
~~~

`tenantId` must be obtained from a server-verified principal or tenant context. Do not trust a `tenantId` sent by the client in a query string or request body without checking whether the user has permission to access that tenant.

Rules to apply consistently:

1. Filter by tenant on the starting node and on every returned tenant-owned node.
2. Filter by tenant on relationships if relationships carry the tenant key.
3. When creating edges, verify both endpoints belong to the same tenant or to an allowed global relation.
4. Include the tenant key in `MERGE` to avoid matching a node with the same business ID in another tenant.
5. Audit every custom `@Query`, Cypher-DSL, and `Neo4jClient` query, not just derived repository methods.
6. Never allow clients to select a tenant by altering an unchecked parameter.

A base service or repository fragment can help standardize passing `tenantId`, but it does not replace reviewing and testing individual queries.

## 7. Indexes and Constraints for a Shared Database

In a shared database, queries commonly filter by `tenantId` together with a business key or status. Design indexes to match actual query patterns.

Example:

~~~cypher
CREATE RANGE INDEX person_tenant_status IF NOT EXISTS
FOR (person:Person)
ON (person.tenantId, person.status);

CREATE RANGE INDEX team_tenant_slug IF NOT EXISTS
FOR (team:Team)
ON (team.tenantId, team.slug);
~~~

A composite uniqueness constraint on `tenantId` and `businessId` already has a backing index to enforce uniqueness and support lookups on that combination. Do not create an extra duplicate index for the same purpose without inspecting the execution plan.

In database-per-tenant, each database has its own schema/indexes. Constraints and indexes must be created inside each database; creating schema in `tenant_alpha` does not automatically apply it to `tenant_beta`.

## 8. Static Database Selection in Spring Data Neo4j

If the entire application uses only one database, static configuration is the simplest approach:

~~~yaml
spring:
  data:
    neo4j:
      database: application
~~~

With this configuration, repositories, `Neo4jTemplate`, and `Neo4jClient` are configured by SDN to use the `application` database.

Static configuration fits single-tenant applications or deployments serving only one tenant/database. It does not automatically route requests from multiple tenants to different databases.

SDN does not create databases for the application. Databases must be provisioned beforehand via administrative commands, migration tools, or appropriate operational workflows.

## 9. Dynamic Database Routing with DatabaseSelectionProvider

With database-per-tenant, SDN lets you provide a `DatabaseSelectionProvider` bean. The provider is consulted before each repository or template interaction with Neo4j and returns a `DatabaseSelection` for the database to use.

The application needs a tenant context and a server-side registry mapping tenant IDs to database names:

~~~java
public interface TenantContext {
    String requireTenantId();
}

public interface TenantDatabaseRegistry {
    String requireDatabaseName(String tenantId);
}
~~~

Both interfaces above are application-defined components. The registry should load from controlled configuration or administrative metadata rather than concatenating database names directly from client-supplied tenant strings.

Imperative provider bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;

@Configuration
public class TenantDatabaseConfiguration {

    @Bean
    DatabaseSelectionProvider databaseSelectionProvider(
            TenantContext tenantContext,
            TenantDatabaseRegistry registry) {

        return () -> {
            String tenantId = tenantContext.requireTenantId();
            String databaseName = registry.requireDatabaseName(tenantId);
            return DatabaseSelection.byName(databaseName);
        };
    }
}
~~~

The provider returns a database name validated by the registry. If the tenant does not exist or has no database mapping, throw an error and reject the request. Do not return `DatabaseSelection.undecided()` as a fallback for tenant-specific requests, as this tells the server to pick the default database and can send data to the wrong place.

When using Spring Boot, the `DatabaseSelectionProvider` bean is used by SDN for the corresponding repository/client/transaction infrastructure. If configuring `Neo4jClient` and `Neo4jTransactionManager` manually, pass the same provider instance to both so they select the same database.

## 10. Routing in Reactive Applications

Reactive applications require `ReactiveDatabaseSelectionProvider`. Do not rely on `ThreadLocal` to look up the tenant because a reactive request can switch threads during execution.

Example defining an abstraction that reads the tenant from the Reactor Context or reactive security context:

~~~java
import reactor.core.publisher.Mono;

public interface ReactiveTenantContext {
    Mono<String> currentTenantId();
}
~~~

Reactive provider:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;

@Configuration
public class ReactiveTenantDatabaseConfiguration {

    @Bean
    ReactiveDatabaseSelectionProvider reactiveDatabaseSelectionProvider(
            ReactiveTenantContext tenantContext,
            TenantDatabaseRegistry registry) {

        return () -> tenantContext.currentTenantId()
            .map(registry::requireDatabaseName)
            .map(DatabaseSelection::byName);
    }
}
~~~

`ReactiveTenantContext` is an application abstraction; its implementation can read the authenticated tenant from `ReactiveSecurityContextHolder` or the Reactor Context. If no tenant context is present, the publisher should emit an error instead of returning an empty `Mono` that selects the default database.

In manual reactive configuration, pass the same `ReactiveDatabaseSelectionProvider` instance to `ReactiveNeo4jClient` and `ReactiveNeo4jTransactionManager`. This keeps database selection consistent inside managed transactions.

## 11. Keeping the Tenant Stable Within a Transaction

`DatabaseSelectionProvider` is consulted prior to repository/template interactions. Therefore, the provider could return different databases across different interactions if the tenant context changes. SDN checks the selected database within a managed transaction and can raise an error if an operation attempts to use a different database inside the current transaction.

Do not change the tenant context mid-transaction. A service method should not read an entity from `tenant_alpha` and write that entity to `tenant_beta` simply by changing the tenant context before calling `save`.

A tenant-specific request should have an immutable tenant identity from authentication through business completion. If an administrative task must operate across multiple tenants, split it into explicit units of work, each using its own corresponding transaction/database.

An entity loaded from one database should not be retained and reused in a persistence operation on another database. Two databases can contain nodes with the same label and business ID, yet they belong to two completely separate graphs.

## 12. Explicit Database Selection with Neo4jClient

`Neo4jClient` lets you specify a database directly on a query:

~~~java
var result = neo4jClient
    .query("MATCH (person:Person) RETURN person")
    .in(databaseName)
    .fetch()
    .all();
~~~

This is an option for an operation whose target database is explicitly determined. `databaseName` must still come from a server-side registry/authorization check, never directly from arbitrary input.

If the query runs inside a Spring-managed transaction, the specified database must match the database selected by the transaction manager. Do not use `.in(...)` to switch databases mid-way within the same transaction. For queries belonging to the current tenant, a dynamic provider normally keeps repositories, templates, and clients aligned on the same routing rule.

If using the Neo4j Java Driver directly, sessions do not automatically know about SDN's tenant mapping. The application must explicitly select the database when creating the session and handle transaction and resource lifecycles appropriately.

## 13. Transaction Boundaries When Using Multiple Databases

One Neo4j transaction belongs to one database. You cannot use a regular transaction to atomically update two different standard databases.

For example, when moving data from `tenant_alpha` to `tenant_beta`, you cannot assume a single `@Transactional` method will commit or roll back both databases as one unified graph.

Common handling approaches:

- Split the operation into two independent transactions and design intermediate states.
- Use a saga or workflow with compensating steps if one side fails.
- Write an outbox/event in the source database and process the target database with retry mechanics.
- If data frequently needs atomic cross-tenant querying and updating, reconsider whether it belongs in the same database or the same tenant-key model.

Do not design business logic that routinely depends on cross-tenant transactions only to discover later that database-per-tenant cannot provide that atomic boundary.

## 14. Provisioning, Migrations, and Tenant Database Lifecycle

SDN does not automatically create or drop databases when tenants are registered. A provisioning pipeline needs both a database administration step and a schema preparation step.

Example administration command to create a database:

~~~cypher
CREATE DATABASE tenant_alpha IF NOT EXISTS
~~~

This is a DBMS administration command requiring appropriate privileges; it is not a normal repository query. Database creation should be executed by a provisioning service or a controlled migration/operations pipeline.

A tenant lifecycle may include:

1. Create the tenant record in the management system.
2. Allocate a database name from the internal registry.
3. Create the database using an account with administrative privileges.
4. Run schema migrations to create constraints, indexes, and seed data.
5. Verify the database is online and the schema is at the expected version.
6. Mark the tenant ready to receive requests.
7. When offboarding a tenant, lock access, back up/export per policy, and only then drop the database if permitted.

With database-per-tenant, migrations must run against every active database. Track schema versions per tenant to detect skipped tenants or partially failed migrations.

With a shared database, schema migrations run once for the shared graph, though property or tenant data changes may require backfills across all tenants. Measure data volume and plan batched migrations.

## 15. Backup, Restore, and Operations

Database-per-tenant makes a single database the unit of backup/restore or export. This helps when a tenant requests an isolated restore, though operations must monitor many databases and verify that each has valid backups.

A shared database is usually simpler at the DBMS level, but restoring a single tenant is harder because data shares one graph. You may need to export by tenant key, restore into a temporary database and extract the subgraph, or use a tested application-level restore procedure.

Metrics to monitor:

- Active database count and limits by edition/configuration.
- Online/offline status and schema version of each tenant database.
- Storage size, transaction rate, query latency, and errors per tenant.
- Rate of shared-database queries missing a tenant predicate via reviews/tests or instrumentation.
- Duration of provisioning, migrations, backups, and restores.
- Tenants with heavy workloads causing noisy neighbor effects.

For a shared database, logs and metrics should include a sanitized tenant ID to identify heavy tenants. Do not log personal data or full graph payloads merely for tenant tracking.

## 16. Hybrid Model: Large Tenants with Dedicated Databases

A system can use a shared database for most small tenants while assigning dedicated databases to large tenants or those with strict isolation requirements.

Example:

~~~text
Tenant registry
  +-- alpha -> shared_tenants
  +-- beta  -> shared_tenants
  +-- gamma -> tenant_gamma
  +-- delta -> tenant_delta
~~~

The application still uses a `TenantDatabaseRegistry` to map tenants to databases. However, queries and schemas must work under both modes. For tenants in the shared database, every query requires `tenantId`; for dedicated tenant databases, the database already acts as the partition, though entity mapping can still use the same model.

Hybrid lets you isolate large tenants without creating a dedicated database for everyone. In return, migrations, backups, routing, and testing must understand both modes. Choose hybrid only if you have clear tenant classification rules and a procedure for moving tenants from shared to dedicated.

## 17. Migrating a Tenant Between the Two Models

Moving a tenant from a shared database to a dedicated database requires preserving consistency during cutover.

A general procedure:

1. Create the target database and run schema migrations.
2. Extract all nodes, relationships, and properties belonging to the tenant from the shared graph.
3. Import them into the target database, preserving required IDs and relationship structures.
4. Reconcile node/relationship counts, constraints, and critical queries.
5. Pause or synchronize writes during cutover so no concurrent changes are lost.
6. Update the tenant registry so new requests route to the target database.
7. Verify reads/writes on the new database and monitor for errors.
8. Delete the tenant's data from the shared database only after reconciliation and the operational rollback window complete.

If moving a tenant in the opposite direction, eliminate key collisions using `tenantId` and verify relationships do not point into other tenants' data. Do not copy nodes alone and skip edges; a graph loses meaning if relationships are not transferred accurately.

## 18. Decision Matrix

| Primary Requirement | Typical Fit |
| --- | --- |
| Database-level isolation, per-tenant backup/restore | Database-per-tenant |
| Many small tenants, uniform schema | Shared database + tenant key |
| A few large tenants, most others small | Hybrid |
| Business logic frequently needs cross-tenant transactions | Consider a shared database or revise business boundaries |
| Tenants need independent schema changes | Database-per-tenant, if migration overhead is acceptable |
| Minimize number of databases and provisioning work | Shared database |
| Very high infrastructure isolation requirements | Consider dedicated DBMS/cluster for special tenants |

For sensitive data or strict regulatory requirements, dedicated databases or clusters with separate credentials and access controls may be necessary. A separate database inside the same DBMS still shares the underlying server/cluster infrastructure.

## 19. Testing Tenant Isolation

Regardless of the chosen model, test tenant isolation through actual execution paths.

For database-per-tenant:

1. Create two test databases for two tenants.
2. Write the same business ID into both databases.
3. Verify tenant alpha requests only read/write database alpha.
4. Verify tenant beta cannot read or modify alpha's graph.
5. Verify the provider rejects a tenant with no mapping.
6. Verify all operations in the same transaction consistently use one database.
7. Verify custom `Neo4jClient` queries and direct Driver operations do not accidentally fall back to the default database.

For a shared database:

1. Create nodes and relationships for two tenants sharing the same business ID.
2. Confirm repository queries always constrain `tenantId`.
3. Confirm traversals never return nodes or relationships belonging to another tenant.
4. Test create/update/delete and `MERGE` all use the tenant key.
5. Attempt a forged `tenantId` in a request and confirm the server rejects it.
6. Verify custom Cypher, Cypher-DSL, and `Neo4jClient` all enforce tenant scoping.

Integration tests should run against real Neo4j or a compatible environment. Unit tests mocking repositories cannot prove that generated Cypher actually filters by tenant properly.

## 20. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using `tenantId` from the request as the database name | Clients could request databases outside permitted scope | Use a server-side registry and authorization |
| Falling back to the default DB when tenant context is missing | Data may be read/written to the wrong database | Fail closed for tenant-specific requests |
| Switching tenant mid-transaction | Entities and queries may target different databases | Keep tenant identity immutable within a transaction |
| Omitting the tenant predicate in a custom query | Cross-tenant data leaks | Review every query and test isolation |
| `MERGE` solely by business ID in a shared DB | May match another tenant's node | `MERGE` on both `tenantId` and business key |
| Assuming SDN auto-creates databases | New tenants lack databases or schemas | Run separate provisioning and migrations |
| Assuming a transaction spans multiple databases | Part of the workflow may commit independently | Design a saga/outbox or adjust data boundaries |
| Using `ThreadLocal` in a reactive provider | Tenant context lost on thread switch | Use Reactor Context / reactive security |
| Failing to migrate all tenant databases | Tenants end up on different schema versions | Track migration status per tenant |

## 21. Workflow for Choosing a System Model

1. Determine the current and projected tenant count over the next few years.
2. Estimate graph size, read/write rates, and workload skew across tenants.
3. Identify isolation, access control, backup, restore, and data residency requirements.
4. Check the Neo4j edition, database limits, and deployable topology.
5. Determine whether business logic requires cross-tenant transactions or queries.
6. Choose database-per-tenant, shared database, or hybrid.
7. Design the tenant registry and derive tenant context from an authenticated identity.
8. Configure `DatabaseSelectionProvider` or `ReactiveDatabaseSelectionProvider` if using dynamic database routing.
9. If using a shared database, enforce `tenantId` on nodes/relationships and tenant predicates on all queries.
10. Design provisioning, schema migrations, backups, restores, and offboarding.
11. Test isolation, transaction boundaries, and custom query paths.
12. Monitor workloads to decide when large tenants should be split out or the model adjusted.

## 22. Notes on Edition and Database Limits

The ability to manage multiple standard databases depends on the Neo4j edition and version. Per the current Operations Manual, Community Edition supports exactly one standard database; Enterprise Edition supports multiple standard databases and is subject to configuration limits such as `dbms.max_databases`. Confirm these constraints for your actual Neo4j version and deployment model before choosing database-per-tenant.

Neo4j has supported multi-database administration since version 4.0, though limits, syntax, and administrative features vary by version. SDN supports database selection; it does not auto-create databases, auto-provision tenants, or replace application authorization.

## 23. Self-Check Exercises

1. How does database-per-tenant differ from a shared database with `tenantId` in terms of isolation boundaries?
2. Why should the tenant key appear on both nodes and relationships in a shared graph?
3. Why should a uniqueness constraint combine `tenantId` with the business ID?
4. When is `DatabaseSelectionProvider` consulted by SDN?
5. Why should you not return `DatabaseSelection.undecided()` when a tenant-specific request lacks a tenant context?
6. How does `ReactiveDatabaseSelectionProvider` differ from the imperative provider in return type and how it retrieves the tenant context?
7. Why must you use the same provider instance for `Neo4jClient` and `Neo4jTransactionManager` when configuring manually?
8. Can a single Neo4j transaction update two different standard databases?
9. Why does SDN not automatically create a database or schema when a new tenant is registered?
10. When is a hybrid model beneficial, and what are its operational costs?

Upon completing this lesson, you should be able to choose the right tenant boundary, design safe tenant keys or database routing, understand transaction limits, and plan provisioning/migrations/backups for each model. This is the foundation for implementing multi-tenancy in Spring Data Neo4j applications without confusing data partitioning, database isolation, and authorization.

## References

- [Spring Data Neo4j – FAQ: Multiple databases](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j – DatabaseSelectionProvider API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/DatabaseSelectionProvider.html)
- [Spring Data Neo4j – ReactiveDatabaseSelectionProvider API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveDatabaseSelectionProvider.html)
- [Spring Data Neo4j – Neo4jClient and database selection](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4j Operations Manual – Database administration](https://neo4j.com/docs/operations-manual/current/database-administration/)
- [Neo4j Operations Manual – Configuration settings](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/)
