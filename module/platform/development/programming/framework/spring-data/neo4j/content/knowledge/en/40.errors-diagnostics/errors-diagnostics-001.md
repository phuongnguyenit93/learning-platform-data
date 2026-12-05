# Distinguishing Driver Errors, Cypher Errors, Mapping Errors, and Spring Data Errors

When a Spring Data Neo4j (SDN) operation fails, the exception appearing at the application's repository call site is not necessarily where the error originated. A network error may be wrapped in a Spring exception; a valid Cypher query may return data in the wrong shape required by the entity converter; a derived query with an invalid property name may fail during repository initialization, before any connection to Neo4j is made. Accurate diagnosis begins by identifying the originating layer and tracing the `cause` chain, rather than only reading the outermost message line.

This lesson belongs to the **SPRING_DATA_NEO4J** module, where the graph data layer is built via node entities, relationships, repositories, and Cypher queries. We use `Person`, `Movie`, and `ACTED_IN` to distinguish Driver connection errors, server-side Cypher execution errors, node/relationship mapping errors, and Spring Data repository errors, and then establish a workflow for collecting diagnostics safely.

## 1. Viewing Exceptions by Layer

A repository call traverses multiple layers. Each layer can detect a distinct category of errors:

```mermaid
flowchart TD
    A[Service / Controller] --> B[Spring Data Repository]
    B --> C[SDN Mapping and Query Execution]
    C --> D[Neo4j Java Driver]
    D --> E[Bolt / Network]
    E --> F[Neo4j Server]
    F --> G[Cypher Parser / Planner / Runtime]
    G --> H[Graph data and schema]
    H --> G
    G --> D
    D --> C
    C --> B
    B --> A
```

| Layer | Common error groups | Examples |
|---|---|---|
| Driver / connection | Network, routing, authentication, session | `ServiceUnavailableException`, `SessionExpiredException`, `AuthenticationException` |
| Neo4j server / Cypher | Syntax, parameters, privileges, constraints, database errors | `ClientException`, `DatabaseException`, `TransientException` |
| SDN mapping | Cannot find root node, entity metadata, or cannot convert value | `MappingException`, `NoRootNodeMappingException`, `UnknownEntityException` |
| Spring Data repository | Invalid property in derived query, wrong cardinality, or invalid API usage | `PropertyReferenceException`, `IncorrectResultSizeDataAccessException` |
| Application | Validation, business rule, null, or error inside callback | `IllegalArgumentException`, custom domain exception |

These groups are not strictly mutually exclusive. For example, a Driver error may be translated into a `DataAccessException` as it passes through the repository proxy; a mapping error may appear after Cypher has executed successfully. Therefore, inspect both the outermost exception and `getCause()`.

## 2. Quick Diagnostic Workflow

When receiving an error, follow this order:

1. **Determine the timing:** Did the error occur during Spring startup, repository creation, query invocation, record mapping, or transaction commit?
2. **Read the entire cause chain:** Record the outermost exception class and the deepest root cause. Do not rely solely on the message.
3. **Identify the layer:** Driver/connection, Cypher/server, SDN mapping, Spring Data, or business code.
4. **If Driver:** Check URI, DNS, port, TLS, credentials, database name, routing, and session state.
5. **If Cypher:** Re-run the query against the same database with sanitized parameters; inspect the status code, error position, and schema.
6. **If mapping:** Check the returned data types, root node, labels, aliases, relationship shape, constructor, and custom converters.
7. **If Spring Data:** Check property names in derived queries, return types, cardinality, repository scanning, and transaction configuration.
8. **Create a minimal reproduction test:** Use Neo4j Test Harness for mapping/Cypher or Testcontainers when a server configuration closer to production is needed.

A helpful question is: *did the error appear before any Bolt request was sent, while the server was running Cypher, or after records returned to the application?* The answer narrows down the scope faster than changing multiple configurations at once.

## 3. Driver and Connection Errors

The Neo4j Java Driver has the base class `Neo4jException` and multiple subclasses to distinguish communication, authentication, discovery, client-side, and server-side errors. Common classes:

| Exception | Meaning | What to check |
|---|---|---|
| `ServiceUnavailableException` | Driver cannot communicate with the cluster | Whether server is running, network/firewall, DNS, URI, advertised address, connection timeout |
| `SessionExpiredException` | Session can no longer satisfy its conditions when acquired, e.g., server no longer accepts writes on the old route | Discard the expired session; create a new session and re-run the entire unit of work if the operation is safe |
| `DiscoveryException` | Error while fetching routing table from the server | Whether database is available, router is reachable, routing URI, and topology |
| `FatalDiscoveryException` | Cannot fetch routing table due to an issue that cannot be resolved by simple retries, e.g., database does not exist | Check database name, permissions, and cluster configuration |
| `ConnectionReadTimeoutException` | Reading response exceeded the timeout provided by the server | Whether the query runs too long, client reads results fast enough, network stability |
| `AuthenticationException` | Driver failed to authenticate with the server | Username/password, auth provider, secret rotation |
| `AuthorizationExpiredException` / `TokenExpiredException` | Credentials or token expired | Refresh token via auth provider and inspect token lifecycle |
| `ProtocolException` / `UntrustedServerException` | Protocol contract error or server is not verified as Neo4j | Check endpoint, TLS, proxy, and compatible versions |

### 3.1. Checking URI and Database

For a cluster, a routing URI typically uses `neo4j://` or a TLS URI such as `neo4j+s://`. `bolt://` connects directly to a single host; it does not replace a routing URI when the application needs the driver to select cluster members by role.

```properties
spring.neo4j.uri=neo4j://neo4j-router.example.com:7687
spring.neo4j.authentication.username=${NEO4J_USERNAME}
spring.neo4j.authentication.password=${NEO4J_PASSWORD}
spring.neo4j.database=neo4j
```

Check the following points:

- Host and port are reachable from the exact environment where the application runs.
- The URI uses the right scheme for TLS requirements.
- DNS resolves both the seed/router and the member addresses advertised by the cluster.
- The database name exists and the account has access privileges.
- Credentials come from a secret manager/environment and are not malformed due to whitespace or rotation.
- Pool and timeouts fit the workload; do not increase timeouts to mask slow queries or an exhausted pool.

You can check connectivity at startup using `Driver.verifyConnectivity()` if the application manages the Driver directly or has access to the Driver bean. A successful check only proves connectivity at that point in time; it does not guarantee the database will always remain available.

### 3.2. An Expired Session Does Not Mean Simply Re-running One Statement

When a session expires, do not continue using the old session. Create a new session and decide whether the entire unit of work can be replayed. If the previous transaction might have committed while the client lost the response, the commit outcome may be undetermined. Use a business key or idempotency key to avoid duplicate writes upon retry.

Do not blindly retry authentication errors, privilege errors, wrong database name, or TLS configuration errors. These require fixing the root cause first.

## 4. Cypher Errors and Neo4j Server Errors

Cypher errors can occur when the parser does not understand the syntax, parameters have the wrong type, a query violates a constraint, the account lacks sufficient privileges, or the server encounters an execution error. The Driver receives server errors and typically represents them via subclasses of `Neo4jException`.

| Symptom | Common cause | How to handle |
|---|---|---|
| `ClientException` | Invalid query or client-side operation | Fix syntax, label/property name, parameters, or statement |
| `DatabaseException` | Database cannot serve the request due to server-side state/error | Check database logs, health, storage, and cluster state |
| `TransientException` | Temporary recoverable error, e.g., certain deadlocks or resource conditions | Retry only with limits if the operation is idempotent; check root cause |
| Constraint violation | Data violates uniqueness, existence, or schema constraint | Check business key, duplicate data, and write rules |
| Authorization error | Query requires a privilege the user lacks | Check roles/privileges and the selected database |
| Procedure/function error | Procedure does not exist, parameter error, or extension code error | Check name, signature, plugin, and server logs |

Syntax error example:

```cypher
MATCH (p:Person
RETURN p;
```

The query is missing the closing `)` after the pattern. Neo4j returns a statement syntax error; inspect the provided line/column position instead of guessing from the whole query.

Parameter error example:

```cypher
MATCH (p:Person)
WHERE p.born >= $fromYear
RETURN p;
```

If `fromYear` is bound as a string that cannot be compared with the actual property type, an error may occur during execution. Bind the value with the appropriate type and verify that source data is consistent.

### 4.1. Do Not Confuse Empty Results with Cypher Errors

A valid query that finds no nodes normally returns zero records rather than throwing an exception:

```cypher
MATCH (p:Person {personId: $personId})
RETURN p;
```

If `personId` does not exist, the repository may return `Optional.empty()`, `null`, or `Mono.empty()` depending on the return type. This is a valid business result, not a Driver error.

Conversely, if a method requires exactly one result but the query returns more than one record, Spring Data may throw `IncorrectResultSizeDataAccessException`. Check uniqueness constraints or fix the query to guarantee the proper cardinality.

## 5. Reading Neo4j Error Codes and GQLSTATUS

When the Driver receives a server error, `Neo4jException` provides structured information:

- `code()`: Neo4j status code, typically in the form `Neo.ClientError...`, `Neo.TransientError...`, or `Neo.DatabaseError...`.
- `gqlStatus()`: 5-character GQLSTATUS code per the GQL standard, if supported by the server/driver.
- `statusDescription()`: human-readable description of the GQLSTATUS.
- `classification()`: classification such as `CLIENT_ERROR`, `TRANSIENT_ERROR`, or `DATABASE_ERROR`.
- `diagnosticRecord()`: additional fields, which may include the relevant position in the query.
- `gqlCause()`: cause information following the GQL error chain if present.

Three important server classification groups:

| Classification | Meaning | Typical action |
|---|---|---|
| `CLIENT_ERROR` | Request from client is invalid or not permitted | Fix query, parameters, or privileges |
| `TRANSIENT_ERROR` | Temporary failure | Check system state and consider bounded retries |
| `DATABASE_ERROR` | Database cannot serve the request | Check database state, logs, and operations |

GQLSTATUS can be used for deeper classification: class `08` is connection exception, `22` is data exception, `25` is invalid transaction state, `40` is transaction rollback, `42` is syntax/access rule violation, `50` is general processing exception, `51` is configuration/operation exception, `52`/`53` relate to procedures/functions.

Do not parse `statusDescription()` to drive logic because the description text may change. Use code/classification to control handling. GQLSTATUS is fully transmitted over Bolt when both the Neo4j server and Driver support the corresponding protocol (Neo4j 5.26+/Driver 5.26+). With mixed old/new version combinations, the Driver may not receive a GQL object or may generate a default code like `50N42`; therefore, always keep `code()` and the exception type as complementary diagnostic sources.

Example logging diagnostics from the Driver:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.exceptions.Neo4jException;

try {
    try (var session = driver.session()) {
        session.run("MATCH (p:Person) RETURN count(p) AS total").consume();
    }
} catch (Neo4jException ex) {
    log.error(
        "Neo4j request failed: code={}, gqlStatus={}, classification={}",
        ex.code(),
        ex.gqlStatus(),
        ex.rawClassification(),
        ex
    );
    throw ex;
}
```

This is an example when the caller receives the Driver exception directly. When going through a Spring Data repository, the exception may have been translated into another Spring type; in that case, search for `Neo4jException` in the cause chain rather than catching only a specific outer class.

## 6. Spring Data Neo4j Mapping Errors

Mapping takes place after the query may have already executed successfully. Thus, if the server reports no error but SDN cannot construct an entity from the record, inspect the Cypher result shape and entity metadata.

### 6.1. Query Returns a Scalar/Map Instead of a Root Node

Suppose a repository declares returning `Person`:

```java
@Query("""
    MATCH (p:Person {personId: $personId})
    RETURN p
    """)
Optional<Person> findPerson(String personId);
```

The query returns node `p`, which SDN can map into the entity. If the query is changed to:

```cypher
MATCH (p:Person {personId: $personId})
RETURN p.name AS name;
```

the result is now only a scalar column `name`, with no root node left to map into `Person`. Choose the corresponding return type:

- Return node `p` if you want entity mapping.
- Return properties if you want a projection/DTO and write the corresponding mapping.
- Use `Neo4jClient.fetchAs(...).mappedBy(...)` when you need full control over DTO mapping.

`NoRootNodeMappingException` is thrown by SDN when the entity converter cannot find a suitable node or map structure for mapping. A node is considered eligible if it has the entity's primary label; a returned map also needs an appropriate structure. This is a `MappingException`, not a Cypher syntax error.

In the current API, `NoRootNodeMappingException` is marked as an internal SDN API. You can recognize it when reading stack traces, but you should not build business contracts or application logic directly depending on this internal class; if you need to catch the mapping error category, prefer the parent type `MappingException`.

### 6.2. Entity Metadata Is Not Registered

If a class is not recognized by SDN as a persistent entity, you may encounter `UnknownEntityException` or a corresponding metadata error. Check:

- The class has `@Node` when an explicit label needs to be declared.
- The package containing the entity is scanned by the SDN configuration.
- The repository generic type points to the right entity.
- A DTO projection is not being used as if it were a `@Node` entity.
- The ID and property types match the declared mapping.

### 6.3. Property Type or Constructor Mismatch

Spring Data must instantiate the object and then assign properties from Neo4j values. If the constructor requires incompatible parameters, property names do not match, or a converter cannot convert the type, mapping may fail.

Entity example:

```java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private Integer born;

    public Person(String personId, Integer born) {
        this.personId = personId;
        this.born = born;
    }
}
```

If graph data has `born: "1975"` as a string while the entity expects `Integer`, normalize the data or configure an appropriate converter. Avoid silently coercing types in many places; keep property schemas and Java types consistent.

### 6.4. Incorrect Relationship Mapping

When an entity contains `@Relationship`, check the relationship type, direction, target entity, and node data at the other end. A custom query returning relationships not in the structure SDN expects can cause missing related nodes or incomplete results during mapping.

Mapping example:

```java
@Node("Person")
public class Person {

    @Id
    private String personId;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private List<Movie> movies;
}
```

Query returning the root `Person` and the graph path/relationships needed for mapping:

```cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[r:ACTED_IN]->(m:Movie)
RETURN p, collect(r), collect(m);
```

For custom queries with relationships, SDN processes record by record. If one root node has multiple relationships, collect the relationships and related nodes to keep one record per root node; returning multiple records with duplicate roots may cause mapping to produce duplicate entity lists or an incomplete graph. For deeper graphs, consult SDN's custom query guide on database-side/client-side reduction and path mapping.

## 7. Errors in Spring Data Repositories

Some errors occur before any query is sent to Neo4j:

| Exception | Timing | Cause |
|---|---|---|
| `PropertyReferenceException` | When Spring creates the repository/query method | Derived query references a non-existent property or wrong path |
| `QueryCreationException` | During repository initialization | Spring cannot create a query from the method signature or configuration |
| `IncorrectResultSizeDataAccessException` | When the query returns results | Return type allows only 0/1 result, but the query returns more than one |
| `NoResultException` / `EmptyResultDataAccessException` | When a method strictly requires a result | Query returns no records even though the contract requires one |
| `InvalidDataAccessApiUsageException` | When API or metadata is used invalidly | Entity/repository/configuration mismatch |

Invalid derived query example:

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findByFirstNmae(String firstName);
}
```

If the entity has property `firstName` but the method uses `FirstNmae`, Spring Data cannot resolve the property path. The error may appear when the ApplicationContext starts up, before Neo4j receives any Cypher. Fix the method name or declare `@Query` with the actual property.

Wrong cardinality example:

```java
Optional<Person> findByName(String name);
```

If multiple `Person` nodes share the same `name`, the query may return multiple results and Spring Data reports an incorrect result size. If names are not unique, use `List<Person>` or query by a business key with a uniqueness constraint.

`Optional.empty()` when nothing is found is normal for methods with an `Optional` return type. `NoResultException` applies to cases where a method/query requires a result; read the specific contract before treating it as a database error.

## 8. Spring Exception Translation and Cause Chains

Spring has a mechanism to translate persistence-technology exceptions into a common `DataAccessException` hierarchy. The goal is to let the service layer handle data errors without depending entirely on each driver's native exceptions.

When operating through a repository proxy, the caller may receive an exception from `org.springframework.dao`, such as `DataIntegrityViolationException`, `IncorrectResultSizeDataAccessException`, or `InvalidDataAccessApiUsageException`. Depending on the call path and error type, the cause chain may hold the underlying SDN or Neo4j Driver exception inside.

Do not assume every exception is converted into a single `DataAccessException` class. Exception translation only converts persistence errors that the translator recognizes; errors from business code or unsupported errors may pass through as the original runtime exception.

The following small helper finds the Neo4j exception in the cause chain when logging diagnostics:

```java
import org.neo4j.driver.exceptions.Neo4jException;

static Neo4jException findNeo4jCause(Throwable failure) {
    for (Throwable current = failure;
         current != null;
         current = current.getCause()) {
        if (current instanceof Neo4jException neo4jException) {
            return neo4jException;
        }
    }
    return null;
}
```

Usage in the service layer:

```java
try {
    return personRepository.save(person);
} catch (DataAccessException ex) {
    Neo4jException neo4jCause = findNeo4jCause(ex);

    if (neo4jCause != null) {
        log.error("Neo4j code={}, gqlStatus={}",
            neo4jCause.code(), neo4jCause.gqlStatus(), ex);
    } else {
        log.error("Spring data access failed: {}", ex.getClass().getName(), ex);
    }

    throw ex;
}
```

Do not use this helper to decide all business logic. It serves diagnostics; business error handling should rely on stable error types at a layer the application controls.

## 9. Error Handling in Reactive Repositories

With reactive SDN, exceptions are typically emitted as an `onError` signal when the publisher is subscribed to. Because publishers are lazy, errors may surface after the service method has already returned a `Mono` or `Flux`.

```java
public Mono<Person> findPerson(String personId) {
    return reactivePersonRepository.findById(personId)
        .switchIfEmpty(Mono.error(
            new PersonNotFoundException(personId)
        ))
        .onErrorMap(DataAccessException.class, ex ->
            new PersonStoreException("Cannot load person", ex)
        );
}
```

`onErrorMap` only changes the error type for the caller; it does not recover the database or fix the query. Preserve the original exception as the cause so diagnostics do not lose information. If you want a fallback for a specific error, use conditional `onErrorResume`; avoid turning every database error into `Mono.empty()`, as that makes connection failures look like missing data.

Do not wrap publisher creation in `try/catch` expecting to catch errors that occur upon subscription:

```java
// Does not catch asynchronous errors emitted later.
try {
    return reactivePersonRepository.findById(personId);
} catch (RuntimeException ex) {
    // Only catches errors thrown synchronously when creating the publisher.
    throw ex;
}
```

Use `onErrorMap`, `onErrorResume`, `doOnError`, or error handling at the WebFlux boundary. Do not call `.block()` to catch reactive errors inside a service.

## 10. Distinguishing Retryable Errors from Errors That Need Fixing

Do not retry every error. The decision must be based on the exception type, status code, transaction state, and idempotency of the operation:

| Group | Examples | Should retry? |
|---|---|---|
| Transient connection | `ServiceUnavailableException`, `SessionExpiredException` | Possibly, with a new session/transaction and bounded retry budget |
| Server transient | `TransientException`, classification `TRANSIENT_ERROR` | Possibly, if the entire operation can be re-run safely |
| Invalid syntax/query | `ClientException`, syntax error status | No; fix Cypher or parameters |
| Authentication/authorization | `AuthenticationException`, privilege error | Do not retry blindly; fix credentials/privileges or refresh token per auth mechanism |
| Mapping | `MappingException`, `NoRootNodeMappingException` | No; fix result shape/entity mapping |
| Spring repository | `PropertyReferenceException`, wrong cardinality | No; fix method signature or return type |
| Constraint/data conflict | Unique constraint violation, invalid property value | Do not retry with the same input; handle conflict or data |

The Driver provides the `RetryableException` marker for certain retryable errors. However, an exception being retryable at the transport level does not mean the entire use case is automatically safe. For write operations, use a business key, uniqueness constraint, or idempotency key; do not send emails/payments or trigger external side effects outside the database inside a transaction callback that may be retried.

In particular, when connection is lost around commit time, the client may not know whether the transaction committed or not. Do not assume a timeout implies a rollback. Query again by idempotency key or business key before deciding to re-send the write command.

## 11. Example Diagnostic Workflow for a Repository Method

Suppose a repository has the query:

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        WHERE m.title = $title
        RETURN p
        """)
    List<Person> findActors(String title);
}
```

If the method fails, check in order:

1. **Repository startup:** Was the method parsed? If `PropertyReferenceException` or `QueryCreationException` occurs, check the signature and repository configuration.
2. **Driver:** Are the URI, credentials, and database reachable? If `ServiceUnavailableException` occurs, check network/topology before modifying Cypher.
3. **Cypher:** Run the query in Neo4j Browser/Cypher Shell with the same database and parameters; inspect `Neo4jException.code()` or GQLSTATUS if supported by the server/driver.
4. **Mapping:** `RETURN p` returns a node labeled `Person`; if changed to `RETURN p.name`, it can no longer be mapped to `Person` as before.
5. **Cardinality:** The method returns `List<Person>`, so it accepts multiple people; if changed to `Optional<Person>`, the query must ensure at most one record.
6. **Transaction:** If the error only appears on writes or commit, check constraints, transaction boundaries, and transient/deadlock errors.

Change one factor at a time to preserve the link between symptom and cause.

## 12. Collecting Diagnostics Without Exposing Sensitive Data

Useful logs should correlate the application request with the transaction/query on the Neo4j side. Fields typically worth logging:

- Correlation ID or trace ID.
- Use case/repository method name, not necessarily the full query.
- Database and application instance.
- Exception class, Neo4j `code()`, GQLSTATUS/classification if available.
- Root cause class and stack trace in internal logs.
- Execution duration, attempt count, and retry status.
- Query ID/transaction ID if provided by the environment.

Avoid logging:

- Passwords, bearer tokens, auth tokens, or secrets.
- Full parameters containing emails, phone numbers, personal data, or sensitive business data.
- Cypher containing literals concatenated directly from user input.
- Unreviewed diagnostic records if they might contain sensitive data.

Prefer binding Cypher parameters instead of concatenating values into query strings. If logging queries is needed for debugging, use query templates or fixed query names, and mask/redact sensitive values. Neo4j-side query logs can provide additional context; enable detailed log levels in appropriate environments and in accordance with security policies.

## 13. Tools by Error Category

| Tool | When to use | What to look for |
|---|---|---|
| Application log / stack trace | All errors | Exception chain, request ID, method, and timestamp |
| Neo4j Java Driver exception API | Driver or server errors returned over Bolt | Exception class, `code()`, `gqlStatus()`, classification |
| Neo4j query log | Slow queries or server errors | Query text/template, duration, errorInfo, database, and transaction |
| Neo4j debug/security log | Server, authentication, authorization, or cluster errors | Server-side operational details |
| Neo4j Browser / Cypher Shell | Suspected Cypher or data issues | Run query standalone against the same database with sanitized parameters |
| `EXPLAIN` / `PROFILE` | Valid but slow queries | Plan, operators, Rows, DB Hits, memory |
| Test Harness | Mapping/repository/Cypher integration tests | Fast reproduction with an isolated Neo4j instance |
| Testcontainers / staging | TLS, plugins, server config, network, cluster | Behavior close to real deployment |

`EXPLAIN` builds the execution plan without running the query; `PROFILE` actually runs the query. Avoid running `PROFILE` on dangerous write/delete commands in production solely for observation.

## 14. Common Pitfalls

| Symptom | Common misconception | Correct diagnosis direction |
|---|---|---|
| `ServiceUnavailableException` | Thinking Cypher is wrong | Check server, network, URI, DNS, routing, and TLS |
| `SessionExpiredException` | Continuing to use the old session | Create a new session/transaction and safely replay the full operation |
| `AuthenticationException` | Retrying repeatedly | Check credentials and auth provider |
| `ClientException` | Blaming SDN mapping | Check Cypher status code, query position, and parameters |
| Query returns empty | Thinking the server errored | Check `MATCH` conditions and return type; zero records can be valid |
| `NoRootNodeMappingException` | Thinking the node does not exist | Check whether the query returns a root node/map with the right structure and label |
| `PropertyReferenceException` | Thinking the database is missing a property | Check property names in derived repository method and Java entity |
| `IncorrectResultSizeDataAccessException` | Retrying the query | Check duplicate data and whether the return type allows multiple results |
| `MappingException` | Modifying Cypher arbitrarily | Check property types, constructor, converters, labels, and relationship mapping |
| Outermost `DataAccessException` | Logging only the message | Trace the cause chain to find the underlying SDN/Driver exception |
| Reactive publisher errors late | Wrapping publisher creation in try/catch | Handle `onError` with Reactor operators or at the WebFlux boundary |
| Logs contain sensitive parameters | Enabling verbose logging unconditionally | Redact or disable parameter logging |

## 15. Diagnostic Checklist

- Record the timing of the error: startup, query execution, mapping, or commit.
- Read the outermost exception and the entire cause chain.
- Classify as Driver, Cypher/server, SDN mapping, Spring Data, or business logic.
- For Driver, check URI, network, TLS, authentication, database, and routing.
- For Cypher, check `code()`, GQLSTATUS, classification, and query position.
- For mapping, check root node, label, alias, relationship shape, and property types.
- For repository, check derived property path, return type, and cardinality.
- Do not confuse zero records with an exception.
- Do not retry syntax, privilege, mapping, or validation errors.
- Retry transient errors with bounded retries, a new session/transaction, and idempotent operations.
- Preserve the cause when translating exceptions to domain exceptions.
- Do not log credentials, tokens, or sensitive parameters.
- Use Test Harness/Testcontainers to build reproduction tests suited to the error type.

## 16. Practice Exercises

1. Intentionally shut down Neo4j or misconfigure the URI; identify `ServiceUnavailableException` and distinguish it from Cypher errors.
2. Misconfigure username/password; identify `AuthenticationException` and how to handle credentials.
3. Write Cypher with invalid syntax; read the Neo4j status code and the error position in the query.
4. Create a uniqueness constraint and write a duplicate business key; distinguish constraint errors from mapping errors.
5. Write a custom query returning `p.name` while declaring return type `Person`; observe the mapping error and fix the query/DTO.
6. Omit the node's primary label or return an incompatible map; explore `NoRootNodeMappingException`.
7. Change `findByFirstName` to `findByFirstNmae`; observe `PropertyReferenceException` at startup.
8. Use `Optional<Person>` for a query that can return multiple people; inspect `IncorrectResultSizeDataAccessException`.
9. Trigger an error in a reactive repository and handle it with `onErrorMap`/`onErrorResume` alongside `StepVerifier`.
10. Write a helper to find `Neo4jException` in the cause chain of a `DataAccessException`.
11. Enable query logging in a test environment and correlate application errors with server-side `errorInfo`.
12. Write bounded retries for an idempotent write operation; verify that syntax/authentication errors are not retried and no duplicate nodes are created.

Upon completion, you should be able to distinguish Driver connection errors, Cypher execution errors, graph-to-entity mapping errors, and Spring Data repository errors. Read the exception chain, status codes, and record structure to pinpoint the exact layer, then choose the proper fix instead of retrying or tweaking configurations randomly.

## References

- [Neo4j Java Driver 6.3 API — Exception package](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/exceptions/package-summary.html)
- [Neo4j Java Driver API — Neo4jException](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/exceptions/Neo4jException.html)
- [Neo4j Status Codes — Server errors](https://neo4j.com/docs/status-codes/current/errors/)
- [Neo4j Status Codes — GQLSTATUS error codes](https://neo4j.com/docs/status-codes/current/errors/gql-errors/)
- [Neo4j Operations Manual — Query logging](https://neo4j.com/docs/operations-manual/current/monitoring/logging/)
- [Spring Data Neo4j 8.1 — NoRootNodeMappingException API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/NoRootNodeMappingException.html)
- [Spring Data Neo4j — Repository query return types](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-return-types-reference.html)
- [Spring Data Neo4j — Custom queries and relationship mapping](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Commons — PropertyReferenceException API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/core/PropertyReferenceException.html)
- [Spring Framework — PersistenceExceptionTranslator API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/support/PersistenceExceptionTranslator.html)
