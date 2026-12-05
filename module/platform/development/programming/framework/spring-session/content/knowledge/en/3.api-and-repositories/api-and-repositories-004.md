# MapSession and the Store-Independent Session Model

Spring Session decouples a session's data from where that data is stored. Thanks to this separation, an application can work with a unified session model while the repository decides whether sessions are kept in memory, Redis, JDBC, or another data store. `MapSession` is a concrete implementation of the session model; `SessionRepository` is the contract for operating on sessions; and `MapSessionRepository` is a simple repository that stores sessions in an in-process `Map`.

These three concepts are related, but not synonymous. Understanding the boundaries between them helps you write code with less infrastructure coupling, test the session lifecycle more easily, and select an appropriate repository when a Spring application needs to run across multiple instances. This fits within Spring Session's core scope: managing HTTP sessions independently of a single server and connecting to shared data stores such as Redis or JDBC.

## 1. Why Do We Need a Store-Independent Session Model?

A web application often needs to retain a small amount of state across multiple HTTP requests, such as a shopping cart ID, an in-progress workflow ID, or a reference to the logged-in user. The Servlet API provides `HttpSession` so application code can create, read, update, and destroy that state.

If an application relies solely on the Servlet container's default session, data typically lives in the memory of the instance handling the request. When multiple instances exist, the next request may reach another server that lacks the session data. Sticky sessions can be configured at the load balancer, yet that still ties session lifecycles to individual instances and makes server replacement or failure recovery harder.

Spring Session introduces an abstraction for sessions. Instead of forcing the application to manage a specific Redis data structure or a row in a JDBC table, the framework defines:

- A contract describing the core operations and properties of a session.
- A concrete session object that can hold an ID, creation time, last accessed time, inactivity timeout, and application attributes.
- A repository that creates, saves, finds, and deletes sessions in a specific store.
- A Servlet filter that connects `HttpSession` with the repository so most web code continues using the familiar Servlet API.

High-level architecture:

```mermaid
flowchart TB
    App[Servlet app using HttpSession]
    Filter[SessionRepositoryFilter]
    Contract[SessionRepository and Session]
    Model[MapSession or compatible Session type]
    Store[Store-backed repository implementation]
    Map[MapSessionRepository - in-process memory]
    Redis[Redis Repository]
    JDBC[JDBC Repository]
    App --> Filter
    Filter --> Contract
    Contract --> Model
    Contract --> Store
    Store --> Map
    Store --> Redis
    Store --> JDBC
```

Application code interacts with sessions through the API appropriate for its layer. The repository is responsible for translating those operations into concrete storage and retrieval. As a result, business logic does not need to know whether data sits in a `ConcurrentHashMap`, Redis, or relational tables.

## 2. The `Session` Contract and the `MapSession` Class

### 2.1. What Does `Session` Describe?

In Spring Session, `org.springframework.session.Session` is the common contract for a session. This contract focuses on session identity, timestamps, inactivity timeout, and the set of attributes attached to the session.

| Group | Representative APIs | Meaning |
|---|---|---|
| Identity | `getId()`, `changeSessionId()` | Reads the current ID or rotates the session's ID. |
| Attributes | `getAttribute(name)`, `setAttribute(name, value)`, `removeAttribute(name)`, `getAttributeNames()` | Reads, adds, updates, removes, and lists data bound to the session. |
| Timestamps | `getCreationTime()`, `getLastAccessedTime()`, `setLastAccessedTime(time)` | Tracks when the session was created and last accessed. |
| Expiration | `getMaxInactiveInterval()`, `setMaxInactiveInterval(duration)`, `isExpired()` | Reads or sets the maximum inactivity interval and checks whether the session has expired. |

This contract does not require data to be stored in any specific kind of database. Nor does it define how Redis builds keys, how JDBC maps columns, or how a repository synchronizes data across servers. Those responsibilities belong to the repository implementation.

### 2.2. `MapSession` as a Concrete Session Model

`org.springframework.session.MapSession` is a class implementing `Session`. It represents a session as a Java object with the required metadata fields and a set of attributes. The class name emphasizes that session attributes are organized as a map of names and values.

You can picture the data of a `MapSession` through an example:

```text
MapSession
  id                 = "session-opaque-id"
  creationTime       = time the session was created
  lastAccessedTime   = most recent access time
  maxInactiveInterval= 30 minutes
  attributes
    cartId           = "cart-204"
    locale            = "vi-VN"
    workflowStep      = "CONFIRM_ADDRESS"
```

The ID is the session's identifier, usually sent to the browser via a cookie managed by the HTTP session integration mechanism. Attributes are application data attached to the session. Creation and last accessed times support lifecycle management; `maxInactiveInterval` defines the allowed inactivity window.

`MapSession` is not a data store. Creating a `MapSession` object only creates an in-memory representation of a session. To persist the session through a repository, calling code must invoke `save` or let an integration component like `SessionRepositoryFilter` manage persistence across the request lifecycle.

### 2.3. IDs, Attributes, and Expiration

A session ID should be treated as an operationally confidential identifier. Anyone who obtains the ID could attempt to hijack the session. Therefore, never put IDs in URLs, public logs, or error messages; cookies need protective attributes such as `HttpOnly`, `Secure` when running over HTTPS, and `SameSite` tailored to browser flows.

After authenticating a user, the application needs protection against session fixation. Spring Security can rotate the session ID according to its session fixation policy; at the model layer, `changeSessionId()` performs ID rotation while preserving logical identity and session data. Never take an ID directly from user input and use it as the session ID.

Session attributes are name-and-value pairs. Attribute names should be stable, follow conventions, and avoid colliding with names used by other libraries. Values should be small, short-lived, and genuinely needed across requests. When moving to a repository that serializes data, stored object types must be compatible with the repository's serializer or mapping mechanism. An object that works in an in-memory `MapSessionRepository` is not guaranteed to be storable in Redis or JDBC.

The inactivity timeout is represented by `Duration` in the `Session` API. If the timeout is 30 minutes, the session is considered expired once that duration elapses from the last access time, according to how the repository updates the access timestamp. HTTP filters typically participate in updating this timestamp during request handling. Distinguish the session's inactivity timeout from the cookie's lifetime and the actual TTL in the data store: a cookie still present in the browser does not make an expired session valid.

Example of operating on a `MapSession` object:

```java
import java.time.Duration;
import org.springframework.session.MapSession;

MapSession session = new MapSession();
session.setMaxInactiveInterval(Duration.ofMinutes(30));
session.setAttribute("cartId", "cart-204");
session.setAttribute("locale", "vi-VN");

String sessionId = session.getId();
String cartId = session.getAttribute("cartId");

session.removeAttribute("locale");
String newSessionId = session.changeSessionId();
```

The snippet above only demonstrates working with the session model. It has not saved the session to a repository and has not sent a cookie to the browser. Those tasks belong to the storage and HTTP integration layers.

## 3. `SessionRepository`: The Boundary Between Model and Storage

### 3.1. Core Operations

`org.springframework.session.SessionRepository<S extends Session>` is the repository contract. The type parameter `S` indicates the kind of session object the repository manages. For `MapSessionRepository`, that type is `MapSession`.

The primary operations include:

| Method | Responsibility |
|---|---|
| `createSession()` | Creates a new session object with valid initial state. |
| `save(session)` | Persists the session or updates its state in the repository. |
| `findById(id)` | Looks up a session by ID; may not be found or may already be expired. |
| `deleteById(id)` | Deletes the session with the matching ID, typically called when invalidated. |

This is a key architectural boundary. Code using `SessionRepository` can create and save sessions without calling Redis or JDBC APIs directly. Each repository implementation is responsible for ensuring these operations align with its storage backend.

### 3.2. Why Is the Generic Type Useful?

The `S` parameter lets a repository work with a concrete session type without losing the shared contract. For example:

```java
SessionRepository<MapSession> repository;
```

Calling code can invoke `createSession()` and receive a `MapSession` while still relying on the `SessionRepository` contract. Another repository can supply its own implementation type as long as it implements `Session`.

When writing business services, limit dependencies to the methods the service truly needs. If a service only needs to create, find, and delete sessions, do not couple that logic to Redis's internal structures or the JDBC schema. When specialized features are needed—such as finding sessions by principal—check whether the repository implements the corresponding extension interface; do not assume the basic `SessionRepository` supports every kind of query.

### 3.3. Create, Save, Read, and Delete Lifecycle

A typical lifecycle when working directly with a repository can be described as follows:

```mermaid
sequenceDiagram
    participant Service as Application service
    participant Repo as SessionRepository
    participant Store as Data store
    Service->>Repo: createSession()
    Repo-->>Service: New Session
    Service->>Service: Set timeout and attributes
    Service->>Repo: save(session)
    Repo->>Store: Write session data
    Store-->>Repo: Done
    Service->>Repo: findById(sessionId)
    Repo->>Store: Read session data
    Store-->>Repo: Data or not found
    Repo-->>Service: Session or null
    Service->>Repo: deleteById(sessionId)
    Repo->>Store: Delete session
```

When reading a session, calling code must handle the not-found or expired case. When deleting, the repository must render the session unusable according to the implementation's semantics. In distributed systems, deletion must take effect across all instances sharing the repository.

## 4. `MapSessionRepository`: The In-Memory Reference Repository

### 4.1. How It Works

`org.springframework.session.MapSessionRepository` is a simple `SessionRepository<MapSession>` implementation. It takes a `Map` to hold sessions, commonly using `ConcurrentHashMap` in configuration examples. Create, save, find, and delete operations run against the in-memory data structure inside the process.

Example Spring Session configuration for a Servlet application:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.MapSession;
import org.springframework.session.SessionRepository;
import org.springframework.session.config.annotation.web.http.EnableSpringHttpSession;
import org.springframework.session.MapSessionRepository;

@Configuration
@EnableSpringHttpSession
public class HttpSessionConfiguration {

    @Bean
    public SessionRepository<MapSession> sessionRepository() {
        return new MapSessionRepository(new ConcurrentHashMap<>());
    }
}
```

`@EnableSpringHttpSession` enables HTTP session integration backed by the provided repository. `SessionRepositoryFilter` bridges `HttpSession` in the Servlet application and `SessionRepository`. When `MapSessionRepository` is chosen, session data resides in the map of the running process.

In a Spring Boot environment, avoid declaring competing repository configurations simultaneously. If auto-configuration for Redis or JDBC is already active, check the active configuration before adding a `MapSessionRepository` bean. The snippet above is a standalone illustrative configuration for an in-memory repository.

### 4.2. Using the Repository Directly

Some applications or tests may need to interact with the repository without going through `HttpSession`. The small service below creates a session for a shopping cart:

```java
import java.time.Duration;
import org.springframework.session.MapSession;
import org.springframework.session.SessionRepository;
import org.springframework.stereotype.Service;

@Service
public class CartSessionService {

    private final SessionRepository<MapSession> sessions;

    public CartSessionService(SessionRepository<MapSession> sessions) {
        this.sessions = sessions;
    }

    public String createSession(String cartId) {
        MapSession session = sessions.createSession();
        session.setMaxInactiveInterval(Duration.ofMinutes(30));
        session.setAttribute("cartId", cartId);
        sessions.save(session);
        return session.getId();
    }

    public String findCartId(String sessionId) {
        MapSession session = sessions.findById(sessionId);
        return session == null ? null : session.getAttribute("cartId");
    }

    public void invalidate(String sessionId) {
        sessions.deleteById(sessionId);
    }
}
```

This example shows service logic depending only on `SessionRepository<MapSession>`. It has no knowledge of how the internal map is organized. In ordinary web applications, prefer using `HttpSession` via the Servlet API when logic is tied to user requests; direct repository manipulation is better suited for specialized integrations, background jobs, or tests that need explicit control over the session lifecycle.

### 4.3. Important Limitations of the In-Memory Repository

`MapSessionRepository` is useful for local development, API demonstrations, and testing. However, an in-process map has clear limitations:

- **Not shared across instances:** instance A and instance B have two separate maps. A request arriving at B cannot automatically find a session created on A.
- **Not persistent across restarts:** when the process stops, the in-memory map is lost. Users may be forced to log in again or lose session state.
- **No clustering replication or synchronization:** the repository does not replicate changes to other servers.
- **Bounded by process memory:** session count and attribute sizes directly impact heap usage.
- **Does not replace distributed coordination:** `ConcurrentHashMap` supports concurrent map operations within a single process, but does not provide transactions, distributed locks, or consistency across multiple servers.

Therefore, do not use `MapSessionRepository` as the session store for a multi-instance production cluster if users need sessions preserved when requests move between servers or when a server restarts.

## 5. Same `Session` Model, Swappable Repository

The strength of the repository design is that most session semantics stay the same while the storage mechanism changes. For applications needing multiple instances, the repository can switch to Redis or JDBC. Spring Session provides the corresponding implementations; Spring Boot can also auto-configure them when the required dependencies and properties are declared.

| Aspect | MapSessionRepository | Redis Repository | JDBC Repository |
|---|---|---|---|
| Storage location | In-process memory Map | Shared Redis | Relational database |
| Multi-instance sharing | Not shared | Yes, if instances use the same Redis and compatible settings | Yes, if instances use the same database and schema |
| Survival across restarts | No | Depends on Redis persistence configuration and availability | Depends on database durability and transactions/backups |
| Access latency | Local memory access | Network hop to Redis | Network hop and SQL query execution |
| Operations | Simple, no external service required | Must manage connections, security, memory, replication, and availability | Requires schema, indexes, connection pool, backups, and expired data cleanup |
| Best suited for | Local development, examples, testing | Applications needing a low-latency shared session store | Systems already running a relational database that want to store sessions there |

Diagram when swapping repositories:

```mermaid
flowchart LR
    App[Application] --> API[SessionRepository]
    API --> R1[In-memory repository]
    API --> R2[Redis repository]
    API --> R3[JDBC repository]
    R1 --> M[(Local Map)]
    R2 --> D[(Shared Redis)]
    R3 --> S[(Relational database)]
```

At the application layer, business code can keep working with the same create, read, update, and delete operations. What changes is the repository configuration and its accompanying operational requirements. Do not interpret this as meaning all repositories have identical performance, consistency, or auxiliary features; the common contract only standardizes the core operations.

### 5.1. Differences to Verify When Switching Stores

Before replacing `MapSessionRepository` with Redis or JDBC, check the following:

1. **Attribute data types:** does the repository's serializer or storage mechanism support every data type currently placed in the session? Prefer simple, small, stable types.
2. **Compatibility across multi-version deployments:** can old and new instances read session data written by the other version? Changing attribute names or object types can break existing sessions.
3. **TTL and cleanup:** how does the repository enforce expiration, and does it require a record cleanup job or expiration notification configuration?
4. **Store failures:** how does the application react when Redis or the database is temporarily unreachable? Never silently treat an unreadable session as an authenticated user.
5. **Concurrency:** can two requests updating the same session overwrite each other's data? Understand the repository's update semantics and design data to avoid lost updates where appropriate.
6. **Namespaces and security:** do applications sharing a store partition their keys or tables separately? Are connections authenticated, encrypted, and access-controlled?

## 6. Integrating with `HttpSession` in Servlets

Most Spring MVC applications do not need to call `SessionRepository` directly in every controller. `SessionRepositoryFilter` provides a request/response wrapper so `HttpSession` operations are delegated to Spring Session.

Example controller using the Servlet API:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CartController {

    @PostMapping("/cart/session")
    public String createCartSession(HttpSession session) {
        session.setAttribute("cartId", "cart-204");
        session.setMaxInactiveInterval(30 * 60);
        return session.getId();
    }

    @GetMapping("/cart/session")
    public Object getCartSession(HttpSession session) {
        return session.getAttribute("cartId");
    }
}
```

The controller only uses `HttpSession`. Spring Session's filter handles mapping Servlet operations to the repository-managed session. When swapping repositories, controllers usually need no changes. If a project uses an older Servlet API, the import may be `javax.servlet.http.HttpSession`; on newer Spring Framework versions using Jakarta EE, the import is `jakarta.servlet.http.HttpSession` as shown. Use the namespace matching your project's platform version.

Filter ordering also matters. `SessionRepositoryFilter` must run in the right position so security filters and other components see the `HttpSession` provided by Spring Session. When integrating manually, verify filter registration and ordering relative to Spring Security; when using auto-configuration, avoid registering the filter a second time manually.

## 7. Testing the Session Model and Repository

Separating the model from the repository enables layered testing.

### 7.1. Testing `MapSession` Independently

You can verify setting attributes, removing attributes, rotating IDs, and expiration without starting Redis or a database:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.session.MapSession;

class MapSessionTest {

    @Test
    void storesAttributesAndChangesSessionId() {
        MapSession session = new MapSession();
        String originalId = session.getId();

        session.setAttribute("userId", "user-17");
        session.setMaxInactiveInterval(Duration.ofMinutes(15));

        assertEquals("user-17", session.getAttribute("userId"));
        assertEquals(Duration.ofMinutes(15), session.getMaxInactiveInterval());

        String changedId = session.changeSessionId();
        assertNotEquals(originalId, changedId);
        assertEquals("user-17", session.getAttribute("userId"));
    }
}
```

This test verifies the behavior of the session object; it does not prove that data is persisted durably or shared across instances.

### 7.2. Testing the Repository

With `MapSessionRepository`, tests can create, save, retrieve, and delete a session:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.Test;
import org.springframework.session.MapSession;
import org.springframework.session.MapSessionRepository;

class MapSessionRepositoryTest {

    @Test
    void savesFindsAndDeletesSession() {
        MapSessionRepository repository =
            new MapSessionRepository(new ConcurrentHashMap<>());

        MapSession session = repository.createSession();
        session.setAttribute("orderId", "order-900");
        repository.save(session);

        MapSession loaded = repository.findById(session.getId());
        assertNotNull(loaded);
        assertEquals("order-900", loaded.getAttribute("orderId"));

        repository.deleteById(session.getId());
        assertNull(repository.findById(session.getId()));
    }
}
```

Repository tests verify the operational contract within the scope of the active implementation. When moving to Redis or JDBC, add integration tests against a real store or equivalent test environment to verify serialization, TTLs, connection errors, and cross-instance sharing.

### 7.3. HTTP Integration Testing

When Spring Session is wired into the Servlet stack, verify both cookie handling and the filter path:

- The first request creates a session and receives the session ID cookie per configuration.
- Subsequent requests send back the cookie and read the stored attribute.
- Deleting or invalidating the session ensures the old cookie can no longer restore logged-in state.
- Exceeding the inactivity timeout causes the session to be treated as expired.
- When using a shared repository, creating a session on instance A and reading it on instance B yields the expected result.
- If the data store is temporarily unavailable, the application returns an appropriate error and does not grant access based on unverifiable authentication state.

## 8. Common Design Mistakes

**Confusing `MapSession` with `MapSessionRepository`.** `MapSession` is the object representing a single session; `MapSessionRepository` is the component that stores and finds multiple sessions. Creating an object does not mean it has been saved.

**Assuming `SessionRepository` gives every repository identical properties.** The contract standardizes core operations. Fault tolerance, data durability, indexed lookups, TTL handling, and cross-server behavior still depend on the implementation.

**Using a local map in a multi-instance cluster.** Two instances have separate memory. If sessions must be shared, use a repository backed by a shared store such as Redis or JDBC.

**Storing entire large business objects in the session.** This increases network and storage overhead and makes class changes capable of breaking reads of existing sessions. Store IDs or minimal data and query business data from the appropriate layer.

**Treating the session ID as ordinary data.** The ID must be protected like a credential. Avoid logging it, placing it in URLs, or transmitting it over insecure channels.

**Skipping concurrency tests.** Two requests can read a session together, modify attributes, and save nearly at the same time. Understand repository semantics and prevent multiple requests from overwriting critical data without coordination rules.

**Not testing after switching repositories.** Code compiling against a common interface does not guarantee serializers, TTLs, cookies, expiration events, and error handling behave identically. Run integration tests covering the key characteristics of the new store.

## 9. How to Choose and Apply

When designing session management for a Spring application, you can follow this sequence:

1. Determine which data truly needs to persist across HTTP requests and how long it should be kept.
2. Use the `Session` contract to understand the minimum properties of a session: ID, attributes, access times, and expiration.
3. Use `MapSession` when you need a simple concrete implementation for learning the API, testing, or running locally.
4. Use `SessionRepository` as the operational boundary so code does not depend directly on storage structures.
5. Choose `MapSessionRepository` for local in-memory use; choose a Redis or JDBC repository when you need shared storage or durability matching system requirements.
6. Verify cookies, expiration, serialization, concurrent updates, error handling, and logout behavior.
7. Test across multiple instances before putting a distributed repository configuration into production.

`MapSession` makes a session's data clear; `SessionRepository` defines how the application interacts with sessions; `MapSessionRepository` illustrates a simple storage approach. When these three roles are cleanly separated, an application can move from an in-memory model to Redis or JDBC with minimal changes to business logic, while still evaluating the key differences in durability, synchronization, expiration, and operations of each store.
