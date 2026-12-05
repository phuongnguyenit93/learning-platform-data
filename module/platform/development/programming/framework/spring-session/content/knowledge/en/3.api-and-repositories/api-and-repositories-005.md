# MapSessionRepository and Limitations of the In-Memory Repository

Spring Session provides multiple ways to store session state so Servlet applications can continue using `HttpSession` while changing where data is persisted. `MapSessionRepository` is a simple implementation: it holds `MapSession` instances inside a Java `Map` in the application process's memory. This approach is convenient for testing, small examples, and prototypes, yet it has clear limitations around data durability, sharing across multiple instances, capacity, and concurrency handling.

This lesson explains the place of `MapSessionRepository` in Spring Session's architecture, how to configure and interact with the repository, how to understand session expiration, and the limitations to weigh before using it. The goal is to know when an in-memory repository fits and recognize when you need to switch to Redis or JDBC.

## 1. What Do `SessionRepository` and `MapSessionRepository` Do?

In the Servlet API, controllers and filters typically interact with `HttpSession`. Spring Session inserts an intermediary layer between that API and the data store. This layer allows the application to swap repositories without rewriting every controller calling `request.getSession()` or `session.setAttribute(...)`.

`SessionRepository<S extends Session>` is the core abstraction. The fundamental operations are:

| Operation | Meaning |
| --- | --- |
| `createSession()` | Creates a new session object, not necessarily saved in the repository yet |
| `save(session)` | Persists session state to the repository's backing store |
| `findById(id)` | Looks up a session by identifier; the result may be missing or expired |
| `deleteById(id)` | Deletes a session by identifier |

`MapSession` is an implementation of `Session` containing the session ID, last accessed time, inactivity timeout, and session attributes. `MapSessionRepository` implements `SessionRepository<MapSession>` by keeping `MapSession` objects in a `Map<String, MapSession>`.

```mermaid
flowchart TD
    C[Controller / Spring Security] --> H[Servlet HttpSession API]
    H --> F[Spring Session RepositoryFilter]
    F --> I[SessionRepository interface]
    I --> M[MapSessionRepository]
    M --> P[(Java Map in JVM memory)]
```

When Spring Session is integrated into Servlets, `SessionRepositoryFilter` wraps the request and response so application components continue using the familiar session API. The filter coordinates with the repository to load sessions by ID, create sessions when needed, and save changes according to the configured policy. The repository handles storage; the filter handles integration with the HTTP request lifecycle.

The key point is that `MapSessionRepository` changes where sessions are stored, without turning a Java `Map` into a distributed data store. The map still belongs to the memory of a single Java process.

## 2. Configuring `MapSessionRepository` in a Servlet Application

With plain Java configuration in Spring Session, you can enable Servlet integration via `@EnableSpringHttpSession` and supply a repository bean. The example below uses `ConcurrentHashMap` as the backing map and sets a default idle timeout of 30 minutes:

```java
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.MapSession;
import org.springframework.session.MapSessionRepository;
import org.springframework.session.config.annotation.web.http.EnableSpringHttpSession;

@Configuration
@EnableSpringHttpSession
public class SessionConfiguration {

    @Bean
    MapSessionRepository sessionRepository() {
        MapSessionRepository repository =
                new MapSessionRepository(new ConcurrentHashMap<>());
        repository.setDefaultMaxInactiveInterval(Duration.ofMinutes(30));
        return repository;
    }
}
```

This example uses the Spring Session 3.x API, where durations are represented with `java.time.Duration`. In older versions, some timeout method signatures may take seconds; verify the API of the exact Spring Session version managed in your project's dependency BOM.

`ConcurrentHashMap` is a reasonable choice for the backing map when multiple requests in the same JVM may access the map concurrently. It protects structural operations on the map such as reading, inserting, and removing entries. That does not turn business operations on session attributes into atomic transactions; that issue is examined in the concurrency section.

If the application uses Spring Boot, bean configuration and auto-configuration depend on the Boot version and active starters. When explicitly enabling `@EnableSpringHttpSession`, ensure only one configuration is responsible for registering `SessionRepositoryFilter` and an appropriate repository. Avoid declaring multiple session configurations simultaneously, which can cause duplicate beans or filters.

## 3. Working with the Repository via API

`MapSessionRepository` can be used directly in unit tests or components that need to exercise the repository without starting a full web server. The example below illustrates the create, save, find, and delete lifecycle of a session:

```java
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.session.MapSession;
import org.springframework.session.MapSessionRepository;

public class SessionRepositoryExample {

    public static void main(String[] args) {
        MapSessionRepository repository =
                new MapSessionRepository(new ConcurrentHashMap<>());

        MapSession session = repository.createSession();
        session.setMaxInactiveInterval(Duration.ofMinutes(15));
        session.setAttribute("userId", "user-204");
        session.setAttribute("workflow", "checkout");

        repository.save(session);

        MapSession loaded = repository.findById(session.getId());
        if (loaded != null) {
            String userId = loaded.getAttribute("userId");
            System.out.println("Session belongs to: " + userId);
        }

        repository.deleteById(session.getId());
    }
}
```

The flow above highlights four distinct points:

1. `createSession()` creates a new session and assigns an identifier. Creating the object does not mean data has been saved yet.
2. The application sets expiration and attributes on the session object.
3. `save(session)` writes state to the backing map. In an HTTP flow, the Spring Session filter coordinates this save when the request completes.
4. `findById` reads back by ID; `deleteById` removes the session when the application needs to destroy it.

In web application code, controllers normally continue interacting with `HttpSession`; you should not call `MapSessionRepository` directly in each controller. Direct repository access is helpful for tests, specialized adapters, or demonstrating the contract. If controllers depend directly on `MapSessionRepository`, switching to Redis or JDBC spreads across many places and defeats the benefit of the abstraction.

## 4. Inactivity Timeout and Session Cleanup

Each session has a `maxInactiveInterval`, the maximum time a session is allowed to remain idle. When a request uses the session, the last accessed time is updated according to the session lifecycle. Once this duration has passed, the session is considered expired and must not be returned as valid.

You can set a default expiration on the repository:

```java
repository.setDefaultMaxInactiveInterval(Duration.ofMinutes(20));
```

Or set an individual timeout for a session before saving:

```java
MapSession shortLived = repository.createSession();
shortLived.setMaxInactiveInterval(Duration.ofMinutes(5));
shortLived.setAttribute("purpose", "one-time-flow");
repository.save(shortLived);
```

An idle timeout differs from an absolute lifetime since login. An actively used session can keep getting renewed under an idle timeout. If policy requires users to re-authenticate after a fixed time window, the application must track the authentication timestamp and enforce an absolute limit separately.

With an in-memory repository, logical expiration and physical memory reclamation are two separate things. The repository can detect an expired session on lookup and withhold it from the application, but do not assume an independent TTL service will scan and free every entry at the exact moment of expiration. Unaccessed entries may continue occupying memory until cleaned up by the implementation's mechanism or deleted. Monitor entry counts and heap usage in long-running environments.

Redis has store-level TTLs and configurable expiration notifications; JDBC has mechanisms to query and clean up expired records. `MapSessionRepository` does not provide equivalent operational characteristics of a dedicated data store. Do not use the moment an entry disappears from the map as an exact trigger for business logic that must run once.

## 5. Key Limitations of the In-Memory Repository

### 5.1. Not Durable Across Restarts

`MapSessionRepository` data lives inside the JVM heap. When the process stops, the container is replaced, or the application restarts, the new backing map starts empty. Users may have to log in again, and transient state held in sessions is lost.

This can be acceptable in unit tests or demo environments. For production systems, evaluate user impact and pick a store with appropriate durability. Do not use sessions as the sole place storing critical business data, even after moving to Redis/JDBC.

### 5.2. Not Automatically Shared Across Multiple JVMs or Hosts

Each Spring Boot instance usually runs in its own JVM with its own heap. If instances A and B each create a `MapSessionRepository` with their own `ConcurrentHashMap`, sending the same session ID to B will not help B find data saved by A.

```mermaid
flowchart LR
    LB[Load balancer] --> A[Instance A]
    LB --> B[Instance B]
    A --> MA[(Map A in heap A)]
    B --> MB[(Map B in heap B)]
    MA -. not synced automatically .- MB
```

`ConcurrentHashMap` only synchronizes access to that specific map object inside the same process. It does not transmit data over the network, replicate sessions to other hosts, or provide replication. Sticky sessions can keep requests returning to the same instance, yet when an instance restarts or leaves the cluster, sessions in that instance's map are still lost.

Therefore, `MapSessionRepository` cannot satisfy shared session management across multiple independent instances. For multi-node architectures, use a repository accessed by all instances, such as Spring Session Redis or JDBC.

### 5.3. Capacity Depends on Application Heap

Every session and its attributes consume heap memory. As concurrent users grow, sessions live longer, or stored attributes get too large, the memory devoted to the map grows accordingly. Consequences can include frequent garbage collection, increased latency, `OutOfMemoryError`, or application instability.

Avoid storing files, images, large object graphs, ORM entities with deep relationships, or re-queryable data in the session. Store IDs or small amounts of state needed for interactive flows. Monitor session counts, average size, heap usage, session creation rate, and expired session counts.

### 5.4. No Distributed Transactions or Atomic Business Updates

`ConcurrentHashMap` protects the map's internal structure from corruption when multiple threads add or remove entries concurrently. It does not make a read-modify-write sequence on a session attribute atomic. For example, two requests read `cartCount = 2`, each increments it by one, and both save; both may write `3`, losing one increment.

If a session attribute is solely for UI display, last-write-wins behavior may be acceptable. If data requires accuracy—such as account balances, inventory, order status, or limited-use quotas—handle it in the business layer with appropriate transactions, optimistic locking, or atomic operations. Do not rely on sessions to guarantee transactional correctness.

### 5.5. Limited Lifecycle Events and Observability

An in-memory repository lacks a distributed notification system like Redis keyspace notifications. Detecting session expiration, publishing events, and cleaning up data depend on how Spring Session integrates the repository and the version in use. Test event behavior in your actual configuration; do not assume a listener will always receive a callback at the exact moment a TTL ends.

If the application needs login/logout auditing, record events in controlled authentication and logout flows. If critical resources must be cleaned up, design idempotent, retryable handlers with reconciliation mechanisms. Do not treat an entry disappearing from the map as sole proof that a business task completed.

## 6. When Should You Use `MapSessionRepository`?

| Scenario | Suitability | Reason |
| --- | --- | --- |
| Unit tests for components using `SessionRepository` | Suitable | No need to start Redis/database; fast and easy to isolate |
| `HttpSession` API demos or single-process prototypes | Limited suitability | Simple setup, easy to inspect data while running |
| Integration tests needing simple repository simulation | Potentially suitable | Verifies basic session flows; still test separately against the real store when relying on store features |
| Production apps needing sessions preserved across restarts | Not suitable | Data lives only in heap and is lost when the process stops |
| Multiple instances behind a load balancer needing shared sessions | Not suitable | Each JVM's separate map does not synchronize with others |
| High traffic or large session payloads | Not suitable | Application heap becomes a capacity and stability bottleneck |

A practical rule is to use `MapSessionRepository` for contract testing or API demonstrations. When an application needs durable sessions or sharing across multiple nodes, switch to a dedicated repository.

## 7. Moving from Map to Redis or JDBC

The advantage of the `SessionRepository` abstraction is that most code using `HttpSession` does not need to know whether data is stored in a map, Redis, or a database. When switching repositories, focus on updating configuration and storage-layer dependencies.

Illustrative comparison:

| Component | Test/prototype environment | Multi-instance environment |
| --- | --- | --- |
| Repository | `MapSessionRepository` | `RedisIndexedSessionRepository` or appropriate JDBC repository |
| Storage location | Java Map in a single JVM | Shared Redis or database |
| Configuration | Backing map and idle timeout | Connections, namespace/schema, TTL, security, and operational policies |
| Testing | API and basic lifecycle tests | Tests across at least two instances, logout, timeout, failover, and concurrent requests |

There is no automatic migration of active sessions from an in-memory map to Redis/JDBC when swapping the repository bean. When deploying the new repository, existing sessions in heap do not appear automatically in the new store. Plan either to accept user re-logins or build a custom migration mechanism if the product requires preserving sessions.

Before migrating, inventory existing session attributes, sizes, timeouts, logout handling, and any components coupled directly to the concrete implementation. Keep controllers on the Servlet API and avoid casting to `MapSession` in business layers. Direct dependence on `MapSessionRepository` makes switching backends harder.

## 8. Testing Behavior and Limitations

Divide testing into two groups. The first verifies the repository contract: creating sessions, setting attributes, saving, retrieving, deleting, and handling expired sessions. The second verifies system behavior: application restarts, requests routing between two instances, concurrent updates, and memory consumption.

Recommended scenarios:

1. Create a session, save an attribute, read it back by ID, and verify the value.
2. Delete the session, then confirm `findById` no longer returns it.
3. Set a short idle timeout, let the session expire, and verify the repository does not treat the expired session as valid.
4. Start two instances with two independent backing maps; create a session on A, then send the same ID to B to confirm B lacks that data. This test clearly demonstrates the limitation of the Map repository.
5. Restart an instance and confirm the new process's map no longer contains old sessions.
6. Send multiple requests concurrently updating one attribute to catch false assumptions about atomicity.
7. Run equivalent tests with Redis/JDBC when the real system requires shared sessions, verifying two instances can read the same session.

Do not rely solely on `MapSessionRepository` to validate Redis- or JDBC-specific characteristics such as physical TTLs, keyspace notifications, schemas, transactions, failover, or serialization. Those characteristics must be tested against the exact repository type and target deployment infrastructure.

## 9. Common Design Mistakes

- **Using `ConcurrentHashMap` and assuming cluster support:** the map is safer for multithreaded access within one JVM, but does not share data across JVMs.
- **Storing entire business objects in the session:** increases heap pressure, couples sessions to object structures, and risks losing data on expiration or restart.
- **Using the session as a primary data source:** sessions hold short-lived interactive state and do not replace transactional databases.
- **Assuming timeout equals immediate entry deletion:** logical expiration and memory reclamation can happen at different times; monitor cleanup.
- **Calling the repository directly from many controllers:** couples application code to an implementation and complicates backend changes; use `HttpSession` or an appropriate abstraction at the right layer.
- **Testing only a single instance:** cannot catch routing bugs or lost sessions when requests move to another node. Test two instances with a real repository when deploying multiple nodes.

## 10. Self-Check Questions

After this lesson, you should be able to answer:

- Which core operations does `SessionRepository` provide, and how does `MapSessionRepository` implement them?
- Why does `ConcurrentHashMap` support concurrent access within one JVM yet fail to solve sharing sessions across two instances?
- What happens to sessions when the application process restarts?
- How does an idle timeout differ from an entry being freed from the heap?
- Why does reading, modifying, and writing a session attribute not automatically become an atomic transaction?
- When is a Map repository suitable for testing, and what signs indicate a system needs Redis or JDBC?
- Why does swapping repositories not automatically move existing in-map sessions to the new store?

`MapSessionRepository` makes Spring Session's contract clear through a small, easy-to-configure implementation well suited for testing. Its limitations also clarify the role of a shared repository: when an application must survive restarts, scale horizontally, and run multiple instances, it must store sessions in a system accessible by all instances and managed as a real infrastructure dependency.
