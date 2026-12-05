# Selecting a Database for a Client Operation

## Objectives

After this lesson, you will be able to:

- Select a target database for a specific query using Neo4jClient.
- Distinguish database selection from Cypher parameters used for property filtering.
- Use a single client to execute queries across different databases.
- Apply database selection to read operations, write operations, and reactive flows.
- Validate database name inputs using an allowlist.
- Understand the relationship between database selection, transactions, and DatabaseSelectionProvider.

## 1. Why Does an Application Need Per-Operation Database Selection?

Neo4j supports multiple databases on the same DBMS. An application may use a separate database per tenant, separate operational and archival data, or read data from a shared catalog database.

Suppose a platform has three databases:

| Database | Data |
|---|---|
| tenant_north | Users and orders for the northern tenant |
| tenant_south | Users and orders for the southern tenant |
| catalog | Shared product catalog |

If every query runs against the default database, the application cannot actively choose where to read or write based on tenant or business intent.

Spring Data Neo4j provides Neo4jClient to run Cypher directly. The client's fluent API lets you target a query to a specific database using **in(String databaseName)**.

Key point: the database selected for a query is client/session-level information. It differs from Cypher parameters like **$personId**, **$city**, or **$status**, which only supply values for query predicates.

## 2. How to Use in(databaseName)

Basic flow:

1. Call **client.query(...)** to declare the Cypher query.
2. Call **in(databaseName)** to select the database for that query.
3. Bind Cypher parameters if needed.
4. Call **fetch()** to read results or **run()** to execute a query when no returned records are needed.

Example:

~~~java
Collection<Map<String, Object>> people = client
    .query("""
        MATCH (p:Person)
        RETURN p.personId AS personId, p.fullName AS fullName
        ORDER BY p.fullName
        """)
    .in("tenant_north")
    .fetch()
    .all();
~~~

In this example:

- **query(...)** creates a query finding Person nodes.
- **in("tenant_north")** selects the tenant_north database.
- **fetch().all()** retrieves all records.
- The imperative client returns a Collection of Maps, each Map corresponding to one Cypher record.

**in(...)** is called after declaring the query and before execution. A single query can only target one database. The API transitions into a database-bound query specification, so do not call **in(...)** a second time to switch databases on the same query.

### Omit in When Using the Default Database

If no database is specified, the client uses the default database based on connection configuration and context:

~~~java
Collection<Map<String, Object>> people = client
    .query("MATCH (p:Person) RETURN p")
    .fetch()
    .all();
~~~

You can pass **null** to **in(null)** to select the default database:

~~~java
Collection<Map<String, Object>> people = client
    .query("MATCH (p:Person) RETURN p")
    .in(null)
    .fetch()
    .all();
~~~

Do not pass an empty string **""**; an empty database name is invalid. When you want the default database, omitting **in(...)** is usually the clearest approach.

When the target database is known, specifying its name explicitly helps the driver avoid querying the server to resolve the home database in some connection setups.

## 3. Passing Cypher Parameters Independently of Database Selection

A database name is not a property parameter in Cypher. Do not write a query like **MATCH (p:Person) WHERE p.database = $database** to pick a physical database. That condition merely filters a property named database if the data happens to have one.

Example of a service that selects a database by tenant and finds Person nodes by city:

~~~java
import java.util.Collection;
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;

@Service
public class TenantPeopleReader {

    private final Neo4jClient client;

    public TenantPeopleReader(Neo4jClient client) {
        this.client = client;
    }

    public Collection<Map<String, Object>> findPeople(
            String databaseName,
            String city
    ) {
        return client.query("""
                MATCH (p:Person)
                WHERE p.city = $city
                RETURN p.personId AS personId,
                       p.fullName AS fullName
                ORDER BY p.fullName
                """)
            .in(databaseName)
            .bind(city).to("city")
            .fetch()
            .all();
    }
}
~~~

Here there are two distinct kinds of input:

| Value | How it is passed | Role |
|---|---|---|
| databaseName | **.in(databaseName)** | Selects the database to execute the query against |
| city | **.bind(city).to("city")** | Cypher parameter used in the WHERE clause |

Keeping these two concepts separate makes queries safe and readable. Do not concatenate database names or user input directly into Cypher strings.

## 4. Controlled Per-Tenant Database Selection

In a multi-tenant application, a request may carry a tenant key. Do not turn an arbitrary string from a request directly into a database name. Look up the tenant key through trusted configuration or a registry.

Example using an allowlist:

~~~java
private static final Map<String, String> TENANT_DATABASES = Map.of(
    "north", "tenant_north",
    "south", "tenant_south"
);

private String resolveDatabase(String tenantKey) {
    String databaseName = TENANT_DATABASES.get(tenantKey);

    if (databaseName == null) {
        throw new IllegalArgumentException("Unknown tenant");
    }

    return databaseName;
}
~~~

Then:

~~~java
public Collection<Map<String, Object>> findPeople(
        String tenantKey,
        String city
) {
    String databaseName = resolveDatabase(tenantKey);

    return client.query("""
            MATCH (p:Person)
            WHERE p.city = $city
            RETURN p.personId AS personId, p.fullName AS fullName
            """)
        .in(databaseName)
        .bind(city).to("city")
        .fetch()
        .all();
}
~~~

This approach offers three benefits:

- Callers can only select tenant keys recognized by the application.
- Database names are managed in one place.
- The application can check tenant authorization before executing the query.

**Neo4jClient.verifyDatabaseName(...)** can help validate and normalize database name formatting according to driver requirements. However, format validation does not prove that the database exists or that the connection account has access to it. The application must still enforce tenant checks and authorization according to its own rules.

## 5. Using the Same Neo4jClient for Multiple Databases

There is no need to create a separate Neo4jClient for each database. You can reuse the same client bean and pick the database per query:

~~~java
Collection<Map<String, Object>> northPeople = client
    .query("MATCH (p:Person) RETURN p.personId AS id")
    .in("tenant_north")
    .fetch()
    .all();

Collection<Map<String, Object>> southPeople = client
    .query("MATCH (p:Person) RETURN p.personId AS id")
    .in("tenant_south")
    .fetch()
    .all();

Collection<Map<String, Object>> products = client
    .query("MATCH (p:Product) RETURN p.sku AS sku")
    .in("catalog")
    .fetch()
    .all();
~~~

Each **query(...).in(...).fetch()** call chain is an independent operation using the database specified for that operation. Selecting tenant_north does not mutate the default database of Neo4jClient and does not cause subsequent queries to target tenant_north automatically.

This fits cleanly when a service needs to read tenant data and a shared catalog using the same Driver connection.

## 6. Selecting a Database for Write Operations

**in(...)** applies to both read queries and write queries. Example updating a Person in a tenant's database:

~~~java
import org.neo4j.driver.ResultSummary;

public ResultSummary renamePerson(
        String databaseName,
        String personId,
        String newName
) {
    return client.query("""
            MATCH (p:Person {personId: $personId})
            SET p.fullName = $newName
            """)
        .in(databaseName)
        .bind(personId).to("personId")
        .bind(newName).to("newName")
        .run();
}
~~~

**run()** executes the query and returns **ResultSummary**, suited for operations that do not need to read records. The summary provides counters showing how many nodes, relationships, or properties were modified.

Be careful to select the right database before running a write command. If the wrong database is chosen, the Cypher statement may still be valid, yet data will be updated in an unintended place.

## 7. Selecting a Database with ReactiveNeo4jClient

SDN provides two client APIs:

- **Neo4jClient** for imperative flows.
- **ReactiveNeo4jClient** for reactive flows.

Both share a similar fluent API for declaring queries, binding parameters, and selecting a database. However, the two interfaces are not directly compatible with each other.

Reactive example:

~~~java
Flux<Map<String, Object>> people = reactiveClient
    .query("""
        MATCH (p:Person)
        WHERE p.city = $city
        RETURN p.personId AS personId, p.fullName AS fullName
        """)
    .in("tenant_north")
    .bind("Ha Noi").to("city")
    .fetch()
    .all();
~~~

The difference is that a reactive query only interacts with the database when the publisher is subscribed to. Therefore, creating a Flux variable does not mean data has already been fetched.

Do not call block or subscribe arbitrarily inside a managed reactive stream. Return the publisher to the caller or compose it into the application's reactive pipeline.

## 8. Relationship Between Database Selection and Transactions

Neo4jClient is designed to participate in Spring-managed transactions. When using **@Transactional**, keep in mind:

- The client must use the same Driver instance as Neo4jTransactionManager so it can synchronize with an open transaction.
- A transaction is opened against a specific database; do not treat **in(...)** as switching an active transaction to another database.
- If a service routes by tenant database, ensure the database selected for the query matches the database selected by the transaction manager.
- If a business flow needs operations across multiple databases, design transaction boundaries and consistency handling separately per database; do not assume a regular Neo4j transaction spans all databases.

Example service reading data inside a transaction:

~~~java
import org.springframework.transaction.annotation.Transactional;

@Transactional(readOnly = true)
public Collection<Map<String, Object>> findTenantPeople(
        String databaseName,
        String city
) {
    return client.query("""
            MATCH (p:Person)
            WHERE p.city = $city
            RETURN p.personId AS personId, p.fullName AS fullName
            """)
        .in(databaseName)
        .bind(city).to("city")
        .fetch()
        .all();
}
~~~

This example assumes the transaction is configured to work against that same databaseName. In multi-tenant systems, resolving the database should happen before opening the transaction and be passed consistently through the service/repository layers.

If the application uses the Spring Boot starter, inject the starter-provided Neo4jClient bean. Do not instantiate a new Driver per query; creating a client with a different Driver can break participation in the active transaction.

## 9. Comparing in(...) and DatabaseSelectionProvider

Both mechanisms relate to database selection but serve different scopes:

| Mechanism | Scope | When to use |
|---|---|---|
| **Neo4jClient.query(...).in(databaseName)** | One specific client query | A single operation needs an explicit target database |
| **DatabaseSelectionProvider** | Default database selection for repositories/templates and for the client if configured with a provider | Application wants SDN to choose a database contextually across many operations |
| No database specified | Default database per client/driver and server configuration | Application only uses the default database |

**DatabaseSelectionProvider** can return a fixed database or select a database based on context. For repositories and templates, the provider is consulted before each server interaction; the client can also be configured with a provider as its default selection. If the context changes inconsistently, the application may read incomplete data or write to an unintended database.

When you only need to pick a database for one Neo4jClient query, **in(...)** expresses intent right at the execution site and is easier to inspect.

## 10. Do Not Use USE Instead of Client Database Selection

You may encounter Cypher syntax like:

~~~cypher
USE tenant_north
MATCH (p:Person)
RETURN p
~~~

However, when using Neo4jClient, prefer selecting the database via **.in("tenant_north")**. Client/session-level database selection lets the driver route directly to the target database. In a clustered environment, using USE can require server-side routing and force the query to be re-routed.

Additionally, a database name is part of session selection, not a property value to bind with **$database**. Keep database names outside the Cypher string and select them via the client API.

## 11. Common Mistakes

| Symptom | Common cause | Fix |
|---|---|---|
| Query runs on an unintended database | Omitted in(...) and client uses the default database | Explicitly specify the target database for the query |
| Query fails to select database | Passed an empty string | Use a valid name or omit in(...) to use the default |
| No data found | Selected the wrong database or tenant key mapped incorrectly | Check the tenant registry and target database |
| Cannot access database | Database does not exist or account lacks privileges | Verify the database and connection account permissions |
| Called in(...) twice | Attempted to change database after the query was already bound to one | Start a new query specification for the other database |
| Query has $database yet does not switch database | Used a Cypher parameter as if it were the session database | Call .in(databaseName) |
| Transaction does not participate as expected | Client uses a different Driver or database mismatches the transaction | Share the same Driver and align database selection |
| Reactive query never executes | Publisher has not been subscribed to | Compose the publisher into a reactive pipeline |
| Tenant data gets mixed | Took database name directly from request without validation | Use a tenant registry/allowlist and verify permissions |

## 12. Hands-On Exercise

Suppose the DBMS has two databases: **tenant_north** and **tenant_south**. Each database contains Person nodes with properties personId, fullName, and city.

Tasks:

1. Inject a Neo4jClient into a service.
2. Write a query to find Person nodes by city and select tenant_north using in(...).
3. Run the same query against tenant_south.
4. Compare the results and explain why the identical Cypher statement returns different data.
5. Bind city with .bind(city).to("city"); do not concatenate values into the query string.
6. Write an update query for fullName and call .run() on the selected database.
7. Try omitting in(...) to observe the default database behavior.
8. Try passing an invalid database name and observe the error.
9. Create a tenant registry to allow only known tenant keys.
10. If using @Transactional, identify which database the transaction manager selects and ensure client queries target the same database.

Self-check questions:

- At what stage of the fluent API is in(databaseName) called?
- Why can't a database name be bound like a property parameter?
- What happens if in(...) is omitted?
- Can one Neo4jClient instance be used across multiple databases?
- How does DatabaseSelectionProvider differ from in(...) in scope?
- Why should a database name not be taken directly from a request?
- Can an already open transaction switch databases simply by calling in(...) ?

## Conclusion

To select a database for a Neo4jClient operation, declare the query and call .in(databaseName) before binding parameters and executing. If no database is specified, the client uses the default selection; in(null) also selects the default, while an empty string is invalid.

Use a tenant registry or allowlist to map tenant keys to permitted databases. Keep database names separate from Cypher parameters, share the same Driver with the transaction manager, and ensure queries within a transaction target the appropriate database. When you need default database selection across many repository or template operations, look into DatabaseSelectionProvider; for an individual client query, in(...) is direct and explicit.

## References

- [Spring Data Neo4j 8.2: Neo4jClient — Selecting the target database](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Spring Data Neo4j API: Neo4jClient.UnboundRunnableSpec.in](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/Neo4jClient.UnboundRunnableSpec.html)
- [Spring Data Neo4j API: DatabaseSelectionProvider](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/DatabaseSelectionProvider.html)
- [Neo4j Java Driver Manual: Session configuration and database selection](https://neo4j.com/docs/java-manual/current/transactions/)