# Failover, Transient Errors, and Supported Retry Scopes

In a Neo4j cluster, a server may temporarily lose connectivity, the primary role may change, and the driver's routing table may need to be refreshed. The Neo4j Java Driver supports routing and retries, though the retry scope depends on how queries are executed. Managed transactions via `Session.executeRead()` or `Session.executeWrite()` can re-run the entire transaction callback when encountering an error classified as transient. Transactions managed by Spring Data Neo4j (SDN) via `@Transactional` are native transactions opened and controlled by Spring; they do not automatically include a mechanism to re-run the entire method like the Driver's managed transaction callbacks.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer through node entities, relationships, repositories, and Cypher. We use `Person`, `Movie`, and `ACTED_IN` to understand routing/failover, error classification, retry limits of the Driver and SDN, designing idempotent operations, managing bookmarks, and testing during cluster primary transitions.

## 1. What Is Failover in a Neo4j Cluster?

A Neo4j cluster has multiple members with different roles. In causal clustering architecture, the primary handles writes and can serve reads; secondaries/read replicas serve reads. When a primary experiences a failure, the cluster elects or switches to another primary according to Neo4j's cluster mechanism. Clients need to refresh routing information and send subsequent transactions to the appropriate member.

Failover does not mean every in-flight request completes without error. A query transferring data or an open transaction can lose its connection mid-flight. The driver can re-discover the cluster and retry within supported scopes; if errors persist or are ineligible for retry, the application still receives an exception.

```mermaid
flowchart TD
    A[Spring Data Neo4j Application] --> B[Neo4j Java Driver]
    B --> C[Routing table]
    C --> D[Primary]
    C --> E[Read replica]
    D --> F[Neo4j cluster]
    E --> F
    D -->|Primary failure / role change| G[Cluster updates topology]
    G --> C
    C --> H[Driver refreshes routes and selects available member]
    H --> D2[New primary]
```

The driver handles connections and routing; the application decides which transactions can be safely retried. These are two coordinating layers, yet not every network failure is resolved automatically.

## 2. Using a Routing URI for a Cluster

The driver distinguishes two important URI groups:

| URI | Behavior |
|---|---|
| `neo4j://` | Routing driver; fetches routing table and routes reads/writes to the appropriate member |
| `neo4j+s://` | Routing driver with TLS and certificates signed by a trusted CA; commonly used with Aura |
| `neo4j+ssc://` | Routing driver with TLS accepting self-signed certificates |
| `bolt://` | Direct connection to a single host; does not use the cluster routing table |
| `bolt+s://`, `bolt+ssc://` | Direct connection with TLS, does not use the cluster routing table |

For applications needing cluster routing, Spring Boot configuration can use a seed URI:

```properties
spring.neo4j.uri=neo4j://neo4j-router.example.com:7687
spring.neo4j.authentication.username=app_user
spring.neo4j.authentication.password=${NEO4J_PASSWORD}
```

With Aura, the URI typically takes the form `neo4j+s://<instance-id>.databases.neo4j.io`. The actual URI, certificate, and port must follow the configuration provided by the administrator or database provider.

`neo4j://` is the entry point for the driver to discover the cluster. After receiving the routing table, the driver can connect to the addresses advertised by the cluster. Those addresses must resolve via DNS and be reachable from the environment running the application. If the primary changes role but the advertised addresses are unreachable, failover can still fail.

Do not use `bolt://` to point to an arbitrary node and expect the driver to automatically find a new primary. With a direct URI, the driver keeps targeting the specified host. `bolt://` is suitable when intentionally connecting to a specific instance; cluster-aware applications typically need a routing URI.

## 3. How the Driver Discovers and Refreshes the Routing Table

When creating a `Driver`, the application provides a seed address. The driver retrieves the routing table from the cluster, stores router/reader/writer information, and routes sessions based on access mode. The routing table is refreshed periodically or when current information becomes unusable.

- Read transactions can be sent to an appropriate reader.
- Write transactions are sent to the primary.
- When an address becomes unavailable, the driver can try another member after updating routing information.
- When all known routers fail, the driver falls back to the seed URI to re-discover; the seed and DNS must have adequate availability.

If the cluster provides multiple seeds via DNS with multiple A/AAAA records, the driver can use those addresses on initialization. When member addresses are not advertised via DNS or require custom mapping, a `ServerAddressResolver` can be configured for the initial address. A client-side resolver cannot fix member addresses advertised by the cluster in the routing table; administrators must still configure advertised addresses properly.

The `Driver` should be created once and shared across the application context. `Driver` is thread-safe and manages the connection pool; do not create a new `Driver` per request or per retry. A `Session` is not an object to be shared concurrently across threads.

## 4. Read-Only Transactions Help the Cluster Distribute Load

In a cluster, distinguishing read and write operations directly affects routing. SDN does not parse Cypher to automatically conclude whether every query is read-only or writes; the safe default is to treat operations as writes. Mark read flows with `@Transactional(readOnly = true)`:

```java
@Service
public class PersonQueryService {

    private final PersonRepository personRepository;

    public PersonQueryService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional(readOnly = true)
    public List<Person> findPeople() {
        return personRepository.findAll();
    }
}
```

Built-in CRUD read methods such as `findById`, `findAll`, `findAllById`, and certain existence methods are marked read-only by SDN by default. User-declared query methods or `@Query` methods must be explicitly marked if they only read:

```java
@Transactional(readOnly = true)
@Query("""
    MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
    WHERE m.title = $title
    RETURN DISTINCT p
    """)
List<Person> findActors(String title);
```

For write methods, use a regular transaction:

```java
@Transactional
public Person rename(String personId, String newName) {
    Person person = personRepository.findByPersonId(personId)
        .orElseThrow();
    person.setName(newName);
    return personRepository.save(person);
}
```

Marking read-only properly enables the driver to route reads to read replicas when the cluster supports it. `readOnly` is not an authorization mechanism; write permissions are still governed by Neo4j accounts and authorization.

## 5. Classifying Errors Before Deciding to Retry

Not every exception is a transient error. Distinguish recoverable errors from errors caused by code, data, or configuration:

| Error/error group | Common meaning | Resolution |
|---|---|---|
| `ServiceUnavailableException` | Driver cannot communicate with the cluster | Check network/topology; retry within limits if the transaction can be re-run |
| `SessionExpiredException` | Session can no longer fulfill given conditions, e.g., connection or route invalidated | Discard old session; create a new transaction/session |
| `TransientException` | Server reports a temporary error, safe to retry later | Can retry if the operation is safe and within time budget |
| `DiscoveryException` | Error encountered while retrieving routing table from a server | May recover while cluster is changing; check cause and topology logs |
| `FatalDiscoveryException` | Unable to obtain a valid routing table, e.g., database does not exist or topology cannot be discovered | Fix configuration/database/advertised address; endless retries will not fix a permanent cause |
| `AuthenticationException` | Invalid authentication credentials | Fix credentials or auth provider; do not retry blindly |
| `AuthorizationExpiredException` | Authentication/authorization credentials have expired | Refresh token via auth provider; permanent missing permissions require fixing authorization, not retrying |
| `ClientException` | Invalid query or client operation, e.g., Cypher syntax or parameters | Fix code/query; do not retry |
| Constraint violation | Data violates uniqueness/existence or schema rules | Fix data or handle business conflict; do not retry with the same input |

The Neo4j Java Driver provides `Neo4jException.code()` for identifying error codes more reliably than message text. Do not write retry logic based on error message strings, as messages can vary by version or language.

`RetryableException` is a marker interface for errors where a subsequent attempt may succeed. SDN also provides `RetryExceptionPredicate` to identify throwables that can be safely retried, usable with libraries like Resilience4j. This predicate does not mean every connection error will definitely recover; you still need to bound retry attempts and wait times.

## 6. Three Different Retry Scopes in the Java Driver

This is the most important part when combining Spring with Neo4j. Different ways of running queries do not share the same retry guarantees:

| Execution style | Built-in retry | Scope |
|---|---|---|
| Managed transaction `Session.executeRead()` / `executeWrite()` | Yes | The driver can re-run the entire transaction callback on errors classified as transient |
| Explicit transaction `Session.beginTransaction()` | No managed callback retry | The application controls the transaction; a retryable exception only indicates retrying might succeed, without auto-rerunning the entire unit of work |
| Auto-commit `Session.run()` / `SimpleQueryRunner.run()` | Version-limited | Since Java Driver 6.1, retries once only for certain server errors marked idempotent, e.g., admission-control errors |

Managed transactions fit a unit of work consisting of multiple Cypher statements that must commit/roll back together and where the Driver should manage retries. When the callback is re-run, queries from the prior attempt belong to a rolled-back transaction; the new callback executes in a fresh transaction.

Auto-commit retry is a narrow mechanism. It is not equivalent to retrying an entire transaction callback, nor is it a general retry mechanism for every `ServiceUnavailableException` or every network error. Do not rely on it to ensure a multi-step workflow is retried atomically.

## 7. Managed Transactions Automatically Retry the Entire Callback

Example using the Java Driver directly:

```java
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

public final class DriverManagedWriteExample {

    private final Driver driver;

    public DriverManagedWriteExample(Driver driver) {
        this.driver = driver;
    }

    public String ensurePerson(String personId, String name) {
        try (var session = driver.session(
                SessionConfig.builder().withDatabase("neo4j").build())) {
            return session.executeWrite(tx -> {
                var result = tx.run("""
                    MERGE (p:Person {personId: $personId})
                    ON CREATE SET p.name = $name
                    RETURN p.personId AS personId
                    """, Map.of(
                        "personId", personId,
                        "name", name
                    ));

                return result.single().get("personId").asString();
            });
        }
    }
}
```

Create the `Driver` once in application configuration and inject it into classes that use it. If you need a custom retry budget for the Driver, configure `Config` when creating the bean:

```java
import java.util.concurrent.TimeUnit;

import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Config;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

Config config = Config.builder()
    .withMaxTransactionRetryTime(30, TimeUnit.SECONDS)
    .build();

Driver driver = GraphDatabase.driver(uri, AuthTokens.basic(username, password), config);
```

In a Spring Boot application using SDN, configure the `Driver` bean that SDN uses; do not create a second `Driver` solely to run managed transaction examples. The managed transaction snippet remains an independent Driver flow and must not be placed inside a method already using SDN's `@Transactional`.

`executeWrite()` is a managed transaction. The driver may invoke the callback multiple times within the retry time limit when errors are classified as transient. `withMaxTransactionRetryTime` sets the maximum retry budget; current Java Driver defaults to 30 seconds. If the budget expires while errors persist, the exception is returned to the caller.

This example illustrates the standalone Driver API. Inside an SDN service already using `@Transactional`, do not open a separate `Driver`/`Session` like this example to write to the same business operation, because that transaction will not participate in the active Spring transaction.

## 8. Why Must Transaction Callbacks Be Idempotent?

Because a managed transaction callback can be invoked multiple times, the code inside must produce the same business result when re-executed with the same input. Several principles:

- Do not mutate global variables or shared state inside the callback.
- Do not send emails, call payment APIs, publish messages, or write files directly from the callback.
- Generate command/request IDs outside the callback and pass them in as stable inputs.
- Use a business key together with a uniqueness constraint and `MERGE` to avoid creating duplicate nodes.
- Avoid un-keyed increments without an idempotency key if the callback can re-run.

Example `MERGE` by business key:

```cypher
MERGE (p:Person {personId: $personId})
ON CREATE SET p.name = $name
RETURN p.personId AS personId;
```

If `Person.personId` has a uniqueness constraint and `personId` stays constant across attempts, the query finds the same node again. Using `CREATE` without an identifying key can cause a re-run callback to create multiple duplicate nodes from a business perspective.

For a command that must be recorded exactly once, use an idempotency key:

```cypher
MATCH (p:Person {personId: $personId})
MERGE (c:Command {commandId: $commandId})
ON CREATE SET c.createdAt = datetime(),
              c.commandType = $commandType
MERGE (c)-[:AFFECTS]->(p)
RETURN c.commandId AS commandId;
```

`commandId` must be generated once outside the transaction callback and remain unchanged across all attempts. A uniqueness constraint on `Command.commandId` is required so the database enforces this key under concurrent requests.

In particular, if the connection drops right around commit time, the client may not know whether the server committed or not. Do not assume a timeout means the transaction rolled back. Resending the same `commandId` and reading the command status determines the outcome without creating an unintended duplicate business action.

## 9. Do Not Place External Side Effects Inside the Callback

The following code is dangerous:

```java
session.executeWrite(tx -> {
    tx.run("MERGE (p:Person {personId: $id})", Map.of("id", personId));
    emailClient.sendWelcomeEmail(personId); // Should not be placed here.
    return personId;
});
```

If the transaction callback is invoked again, the email may be sent multiple times even though the graph only commits once. Likewise, do not call an external payment service inside the callback assuming the Neo4j transaction can roll back the payment transaction.

A common design pattern is the transactional outbox:

1. Within the same Neo4j transaction, write domain changes and an outbox node/event with a stable `eventId`.
2. After the transaction commits, a worker reads unsent events.
3. The worker sends the event to the external system using an idempotency key.
4. The worker marks the event as processed or stores delivery status.

An outbox does not by itself give external systems exactly-once delivery; consumers still need idempotency to handle messages that may be redelivered.

## 10. Retries in Spring Data Neo4j with @Transactional

SDN integrates the Java Driver through `Neo4jClient` and `Neo4jTransactionManager`. The transaction manager synchronizes a native Neo4j session/transaction pair with the Spring transaction. When a service method uses `@Transactional`, Spring opens a native transaction and controls commit/rollback.

This is a Spring-managed explicit transaction. It is not equivalent to the Driver's `Session.executeWrite(callback)`, because the Spring transaction manager does not hand a business callback to the Driver to automatically re-run the whole method. Therefore, `@Transactional` by itself does not mean a service method will automatically retry during cluster failover.

SDN service example:

```java
@Service
public class PersonWriter {

    private final PersonRepository personRepository;

    public PersonWriter(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public Person renameOnce(String personId, String newName) {
        Person person = personRepository.findByPersonId(personId)
            .orElseThrow();

        person.setName(newName);
        return personRepository.save(person);
    }
}
```

If the transaction encounters a connection error, Spring rolls back or terminates the transaction according to driver state. Do not catch the error and re-run `save()` inside the same failed transaction/session. If business rules allow retrying, start a new transaction for the entire use case.

## 11. Placing Application Retries Outside the Transaction Boundary

With imperative SDN, you can use a non-`@Transactional` retry facade that calls another bean with a `@Transactional` method. Each method call through the Spring proxy opens a new transaction.

Example with Resilience4j:

This snippet requires the `resilience4j-retry` dependency; SDN provides `RetryExceptionPredicate`, though it does not automatically add Resilience4j to the application.

```java
import java.time.Duration;

import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;
import org.springframework.data.neo4j.core.support.RetryExceptionPredicate;
import org.springframework.stereotype.Service;

@Service
public class RetryingPersonFacade {

    private final PersonWriter personWriter;
    private final Retry retry;

    public RetryingPersonFacade(PersonWriter personWriter) {
        this.personWriter = personWriter;

        RetryConfig config = RetryConfig.custom()
            .maxAttempts(3)
            .waitDuration(Duration.ofMillis(200))
            .retryOnException(new RetryExceptionPredicate())
            .build();

        this.retry = Retry.of("neo4j-person-write", config);
    }

    public Person rename(String personId, String newName) {
        return Retry.decorateSupplier(
            retry,
            () -> personWriter.renameOnce(personId, newName)
        ).get();
    }
}
```

SDN's `RetryExceptionPredicate` identifies throwables that can be safely retried. This facade opens no transaction; each attempt invokes `PersonWriter.renameOnce()` through the bean proxy so Spring opens a new transaction. Only retry errors permitted by the predicate and limit the number of attempts.

With Resilience4j, `maxAttempts(3)` includes the initial call, meaning at most three method invocations.

Do not place `@Transactional` on `RetryingPersonFacade.rename()`. If the facade already opened an outer transaction, inner calls might join that same transaction instead of getting a fresh transaction per attempt. Also ensure `renameOnce()` is called through another Spring bean, not via self-invocation inside the same class.

## 12. Retries with Reactive Services

In reactive SDN, `@Transactional` manages transactions via the Reactor context. To retry the entire use case with a fresh transaction, place `retryWhen` in a caller layer outside the transactional service:

```java
import java.time.Duration;

import org.springframework.data.neo4j.core.support.RetryExceptionPredicate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

@Service
public class ReactivePersonWriter {

    private final ReactivePersonRepository repository;

    public ReactivePersonWriter(ReactivePersonRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Mono<Person> renameOnce(String personId, String newName) {
        return repository.findByPersonId(personId)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Person not found")
            ))
            .flatMap(person -> {
                person.setName(newName);
                return repository.save(person);
            });
    }
}

@Service
public class ReactiveRetryingPersonFacade {

    private final ReactivePersonWriter writer;

    public ReactiveRetryingPersonFacade(ReactivePersonWriter writer) {
        this.writer = writer;
    }

    public Mono<Person> rename(String personId, String newName) {
        return writer.renameOnce(personId, newName)
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                    .filter(new RetryExceptionPredicate())
            );
    }
}
```

The reactive facade has no `@Transactional`; each retry subscription re-subscribes to the transactional publisher from the `ReactivePersonWriter` bean so the transaction boundary is recreated. Do not place `retryWhen` inside the transactional method after the transaction has already opened if the goal is to re-run the entire operation in a new transaction.

With Reactor's `Retry.backoff(2, ...)`, the value `2` is the number of retries after the first subscription, meaning up to three subscriptions total. Pay attention to this counting difference when translating configurations between Resilience4j and Reactor.

Do not call `.subscribe()` or `.block()` inside the service. Return the publisher to the caller so Spring and Reactor manage subscription, cancellation, and transaction context. If using a reactive transaction callback directly from the Driver (`ReactiveSession.executeWrite`), the Driver has its own callback retry mechanism; do not mix that mechanism with SDN's `ReactiveNeo4jTransactionManager` within the same unit of work.

## 13. Limits of Auto-Commit Retries from the Driver

Since Java Driver 6.1, auto-commit statements run via `Session.run()` can be retried once if the server returns an error marked idempotent. As of Driver 6.3 documentation, this group includes admission-control errors: errors where the server confirms the operation has not modified the database and can be safely retried.

Auto-commit retries are enabled by default; they can be disabled in driver config:

```java
Config config = Config.builder()
    .withAutoCommitRetriesDisabled(true)
    .build();
```

Or configured per session using `withAutoCommitRetriesMode(...)`. This is a single retry for a narrow group of errors, not multi-attempt retrying for all transient errors. When using SDN's `Neo4jClient` outside a Spring transaction, queries execute with auto-commit semantics; this limited retry behavior depends on the Java Driver version and session/driver configuration.

Do not rely on auto-commit retries to ensure a multi-statement Cypher workflow executes atomically. When multiple operations must succeed together, use an appropriate transaction boundary.

## 14. Bookmarks Help Ensure Consistent Reads After Writes

A bookmark is a token representing a committed state of the database. When a subsequent transaction uses a bookmark, Neo4j guarantees it does not run before the state represented by the bookmark is established on the member processing the query.

Bookmarks solve causal consistency between transactions; they are not retry tokens, do not trigger failover, and do not automatically repair a failed transaction.

Example of a write-then-read flow in a cluster:

```mermaid
sequenceDiagram
    participant A as Write transaction
    participant B as Bookmark
    participant C as Read transaction
    participant P as Primary
    participant R as Read replica
    A->>P: MERGE Person
    P-->>A: COMMIT
    A->>B: Update bookmark
    C->>B: Fetch latest bookmark
    C->>R: MATCH Person (session with bookmark)
    R->>P: Wait for corresponding state to be applied if needed
    R-->>C: Return causally consistent result
```

Within the same session, the Driver automatically chains bookmarks between transactions. With multiple independent sessions or transactions, share a bookmark manager or pass appropriate bookmarks when a subsequent transaction must see changes from a prior transaction. Waiting on bookmarks can increase latency, so use them only when business logic requires causal consistency between independent transactions.

## 15. Bookmark Management in Spring Data Neo4j

SDN automatically manages bookmarks for both imperative and reactive transactions. Within sequential execution on the same thread or the same reactive stream, a later transaction can read data just written by the preceding transaction with no extra configuration.

Do not replace the default bookmark manager with `Neo4jBookmarkManager.noop()` in a cluster if the application needs consistent reads after writes. The no-op manager drops bookmarks, risking stale reads on read replicas.

If you need to retrieve the latest bookmarks or seed the transaction manager from an external source, SDN provides `Neo4jBookmarksUpdatedEvent` and `Neo4jBookmarkManager`. This is an advanced need; standard applications should keep the default configuration.

Example of listening for updated bookmarks after a transaction commits:

```java
import org.springframework.context.ApplicationListener;
import org.springframework.data.neo4j.core.transaction.Neo4jBookmarksUpdatedEvent;
import org.springframework.stereotype.Component;

@Component
public class BookmarkCapture
        implements ApplicationListener<Neo4jBookmarksUpdatedEvent> {

    @Override
    public void onApplicationEvent(Neo4jBookmarksUpdatedEvent event) {
        var latestBookmarks = event.getBookmarks();
        // Save or forward bookmarks according to the application's integration needs.
    }
}
```

If persisting bookmarks yourself to transfer across services or processes, manage thread safety, the corresponding database, and bookmark lifecycle. Do not share bookmarks from one database with another database.

## 16. Backoff, Retry Budgets, and Avoiding Retry Storms

Retries can make a system more resilient, yet excessive retrying while a cluster is overloaded makes things worse. A sound policy needs:

- **Maximum attempts:** limit the number of retries at the application layer.
- **Backoff:** increase wait intervals between attempts to reduce instantaneous load.
- **Jitter:** add randomness so multiple instances do not retry in lockstep.
- **Retry budget:** total retry duration must fit within the request or job timeout.
- **One primary retry layer:** avoid nesting retries across Driver, Resilience4j, HTTP clients, and message consumers without accounting for total attempt count.
- **Observability:** log error codes, attempt counts, wait durations, database, and routing status where possible.

Driver managed transactions have their own `maxTransactionRetryTime`, defaulting to 30 seconds in current Java Driver releases. If the application adds a retry facade, calculate the total budget so it does not exceed request timeouts or make users wait too long.

Do not retry syntax, authentication, authorization, constraint violation, or validation errors. Those errors require fixing queries, credentials, permissions, or input data.

## 17. Testing Failover and Retries in a Test Environment

Unit tests against a single Neo4j instance are not enough to prove cluster failover. Have integration tests or a staging environment with a topology resembling production:

1. Connect using a `neo4j://` routing URI or the corresponding TLS URI.
2. Verify the Driver discovers routers, readers, and writers.
3. Write a `Person` with a stable business key.
4. Read back within the same transaction/session to verify data.
5. Run concurrent read/write requests while simulating primary failover or a member becoming temporarily unavailable.
6. Confirm transient errors are retried within supported scopes while permanent errors are still returned.
7. Verify no duplicate nodes/relationships are created when callbacks re-run.
8. Run an independent transaction after a write and verify bookmarks preserve causal consistency.
9. Inspect logs to distinguish Driver retries, application retries, and final failed requests.

Do not treat a successful `driver.verifyConnectivity()` at startup as proof that the cluster will stay available forever. A health check only reflects state at the moment of the check.

## 18. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| Using `bolt://` expecting automatic driver failover | URI connects directly to a single host | Use a `neo4j://` routing URI or corresponding TLS URI |
| Cluster advertised addresses are unreachable | Driver receives routing table but cannot connect to members | Fix DNS/firewall and cluster-side advertised addresses |
| Assuming `@Transactional` auto-retries the whole service | SDN transaction manager uses explicit native transactions | Place a retry facade outside the transactional bean so each attempt opens a new transaction |
| Retrying a query inside an expired transaction | Old session/transaction is no longer usable | Roll back/close the transaction and retry the entire unit of work in a new transaction |
| Managed transaction callback sends emails or calls APIs | Driver may invoke the callback multiple times | Use an outbox and idempotency keys |
| Using `CREATE` inside a retryable callback | Each attempt may create a new node | Use business keys, uniqueness constraints, and `MERGE` |
| Retrying all `Neo4jException`s | Syntax, permission, and constraint errors do not self-recover | Filter safely with error codes or `RetryExceptionPredicate` |
| Infinite retries or no backoff | Creates retry storms and holds requests too long | Limit attempts/time, apply backoff, and add jitter |
| Multi-layer nested retries | Actual attempt count grows exponentially | Pick one primary retry layer and account for the total budget |
| Using `Neo4jBookmarkManager.noop()` in a cluster | Subsequent transactions may read stale data | Keep the default bookmark manager when causal consistency is needed |
| Running multiple parallel transactions expecting auto-visibility | Default bookmarks do not auto-chain independent sessions | Share a bookmark manager or pass bookmarks |
| Writing a read query without marking read-only | Driver defaults to write routing | Use `@Transactional(readOnly = true)` for read-only queries |

## 19. Implementation Checklist

- Use a routing URI matching the cluster; do not use a direct Bolt URI when routing is needed.
- Ensure seeds, DNS, and advertised addresses are reachable from the application.
- Share one thread-safe `Driver` across the application.
- Mark read queries with `@Transactional(readOnly = true)` to support read routing.
- Distinguish managed transactions, explicit transactions, and auto-commit.
- Do not assume SDN `@Transactional` automatically re-runs the entire method.
- Use `RetryExceptionPredicate` or Driver error codes to filter safely retryable errors.
- Place application retries outside the transaction boundary so every attempt gets a new transaction.
- Design idempotent callbacks/commands with business keys and uniqueness constraints.
- Move external side effects out of transaction callbacks; consider an outbox.
- Bound attempts, backoff, jitter, and total retry budget.
- Keep the default bookmark manager if causal consistency is needed in a cluster.
- Only use manual bookmarks when linking independent sessions/transactions.
- Test failover on a cluster or staging environment with production-like topology.
- Monitor error codes, attempt counts, retry durations, and member status.

## 20. Practice Exercises

1. Configure `spring.neo4j.uri` with `neo4j://` and explain how it differs from `bolt://`.
2. Use `Session.executeWrite()` to upsert a `Person` by `personId`; identify which part of the callback may be re-executed.
3. Replace `CREATE` with `MERGE` and add a uniqueness constraint to guarantee idempotency.
4. Configure `withMaxTransactionRetryTime` and observe behavior when the cluster is temporarily unavailable.
5. Distinguish `ServiceUnavailableException`, `SessionExpiredException`, `TransientException`, and `ClientException`.
6. Try an auto-commit statement with Driver 6.1+ and examine the one-shot retry limit for idempotent errors.
7. Write an SDN `@Transactional` service and demonstrate that the method does not automatically retry as a whole on transient errors.
8. Create a retry facade outside the transactional bean; verify each attempt uses a new transaction.
9. With reactive SDN, place `retryWhen` in a facade outside the `@Transactional` service and confirm the publisher re-subscribes with a new transaction.
10. Create a command with a stable `commandId`; intentionally simulate callback re-execution and confirm only one command node exists.
11. Move an email side effect to an outbox and write an idempotent consumer.
12. Write data in transaction A and read it in transaction B on a different session; test with and without bookmarks.
13. Simulate primary failover on a test cluster and observe routing table/exceptions/retries.
14. Evaluate the retry budget when combining Driver retries with application retries to avoid exceeding request timeouts.

Once finished, you should be able to distinguish Driver routing/failover from transaction retries, know the built-in retry scopes of managed transactions and auto-commit, and understand that SDN `@Transactional` needs an outer retry boundary to re-run an entire use case. Bookmarks help guarantee causal reads across transactions; idempotency ensures retries do not create duplicate side effects.

## References

- [Spring Data Neo4j — Neo4jClient and transaction integration](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Spring Data Neo4j — FAQ: Using a Neo4j cluster instance](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — Neo4jTransactionManager API 8.1.x](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j — RetryExceptionPredicate API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/support/RetryExceptionPredicate.html)
- [Neo4j Java Driver Manual — Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual — Advanced connection information](https://neo4j.com/docs/java-manual/current/connect-advanced/)
- [Neo4j Java Driver Manual — Coordinate parallel transactions and bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Java Driver API — Config.ConfigBuilder](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Config.ConfigBuilder.html)
- [Neo4j Java Driver API — Exception package](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/exceptions/package-summary.html)
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry)