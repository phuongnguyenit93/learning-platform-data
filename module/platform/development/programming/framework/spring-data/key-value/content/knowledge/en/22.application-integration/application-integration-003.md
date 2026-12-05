# Building Business Flows via `KeyValueTemplate` or Repository

In a Spring Boot application, a business service can access Spring Data KeyValue through a repository or `KeyValueTemplate`. Repositories are suited to CRUD operations and queries with a stable structure; `KeyValueTemplate` is suited to situations where you need direct control over KeyValue operations, dynamic queries, or lower-level APIs. Both go through `KeyValueOperations`, the mapping context, and `KeyValueAdapter` to interact with keyspaces and keys.

An application flow should keep business logic inside the service, leaving the controller to only receive requests and return responses, while the repository or template handles data access. This organization lets you change how data is accessed without rewriting business rules.

## 1. Viewing the Overall Processing Flow

The running example throughout this lesson is login session management. A session has an ID, an owning user, a status, and an expiration timestamp. The business flow covers creating a session, finding a user's sessions, renewing, closing a session, and physically deleting it when data cleanup is needed.

```mermaid
flowchart TB
    CLIENT[HTTP Client] --> CONTROLLER[SessionController]
    CONTROLLER --> SERVICE[SessionService]
    SERVICE --> REPO[SessionRepository]
    SERVICE -. or .-> TEMPLATE[KeyValueTemplate]
    REPO --> OPS[KeyValueOperations]
    TEMPLATE --> OPS
    OPS --> MAPPING[Mapping Context]
    OPS --> ADAPTER[KeyValueAdapter]
    ADAPTER --> STORE[Map / Redis / Other Adapter]
```

The repository and template paths are two ways to access the same KeyValue infrastructure. For a given use case, choose the API that matches the complexity of the operation and maintain a clear boundary inside the service.

## 2. Entity and Keyspace Model

The entity uses `@KeySpace` to declare the data region and Spring Data Commons' `@Id` to mark the identifier:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;
    private String status;
    private Instant expiresAt;

    protected Session() {
    }

    public Session(String userId, Instant expiresAt) {
        this.userId = userId;
        this.expiresAt = expiresAt;
        this.status = "ACTIVE";
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getUserId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public Instant getExpiresAt() {
        return expiresAt;
    }

    public void setExpiresAt(Instant expiresAt) {
        this.expiresAt = expiresAt;
    }

    public void renewUntil(Instant newExpiry) {
        this.expiresAt = newExpiry;
    }

    public void close() {
        this.status = "CLOSED";
    }
}
```

In this example, `sessions` is the keyspace; the `id` value is the key; the `Session` object is the value. The constructor does not accept an ID so that the creation flow can leave the ID unset and let the template's `IdentifierGenerator` generate one on insert. If the application receives an ID assigned by another system, you can set the ID before saving and must manage newness according to the repository contract in use.

## 3. Enabling Map Repositories in the Application

With the Map adapter, enable repository scanning using `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = SessionRepository.class)
public class KeyValueRepositoryConfiguration {
}
```

`basePackageClasses` uses the package containing `SessionRepository` as the scan root, including subpackages. Place the configuration class within the application's component scan and place the repository inside the specified package.

`@EnableMapRepositories` registers a `KeyValueOperations` bean named `mapKeyValueTemplate` by default. If the application defines its own template bean, set `keyValueTemplateRef` on the annotation so repositories use that bean; a service injecting `KeyValueOperations` must also point to the same template if both access paths are meant to see the same store.

Repository interface:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface SessionRepository extends CrudRepository<Session, String> {

    List<Session> findByUserIdAndStatusAndExpiresAtAfterOrderByExpiresAtAsc(
            String userId,
            String status,
            Instant now);
}
```

`CrudRepository` provides `save`, `findById`, `existsById`, `deleteById`, `findAll`, and `count`. The method `findByUserIdAndStatusAndExpiresAtAfterOrderByExpiresAtAsc` is a derived query: Spring Data parses the method name to filter by user, status, and expiration timestamp, and sort by expiration time.

For a different backend, configure the corresponding Spring Data module and adapter. You cannot use `@EnableMapRepositories` to connect to a Redis deployment; Redis requires Spring Data Redis integration and dedicated Redis configuration.

## 4. Business Flow Using a Repository

A repository is a clean choice for a service when operations are primarily CRUD and derived queries. The service holds validation rules for status and expiration time:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class SessionService {

    private final SessionRepository sessions;
    private final Clock clock;

    public SessionService(SessionRepository sessions, Clock clock) {
        this.sessions = sessions;
        this.clock = clock;
    }

    public Session create(String userId, Instant expiresAt) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }
        if (expiresAt == null || !expiresAt.isAfter(clock.instant())) {
            throw new IllegalArgumentException("expiresAt must be in the future");
        }

        return sessions.save(new Session(userId, expiresAt));
    }

    public Session getRequired(String id) {
        return sessions.findById(id)
                .orElseThrow(() -> new SessionNotFoundException(id));
    }

    public List<Session> findActiveByUser(String userId) {
        return sessions.findByUserIdAndStatusAndExpiresAtAfterOrderByExpiresAtAsc(
                userId,
                "ACTIVE",
                clock.instant());
    }

    public Session renew(String id, Instant newExpiry) {
        Session session = getRequired(id);

        if (!"ACTIVE".equals(session.getStatus())) {
            throw new IllegalStateException("Only active sessions can be renewed");
        }
        if (session.getExpiresAt() == null
                || !session.getExpiresAt().isAfter(clock.instant())) {
            throw new IllegalStateException("Expired sessions cannot be renewed");
        }
        if (newExpiry == null || !newExpiry.isAfter(clock.instant())) {
            throw new IllegalArgumentException("newExpiry must be in the future");
        }

        session.renewUntil(newExpiry);
        return sessions.save(session);
    }

    public Session close(String id) {
        Session session = getRequired(id);
        session.close();
        return sessions.save(session);
    }

    public void deletePermanently(String id) {
        sessions.deleteById(id);
    }
}
```

`SessionNotFoundException` is an application-defined business exception. It can be declared as follows:

```java
public class SessionNotFoundException extends RuntimeException {

    public SessionNotFoundException(String id) {
        super("Session not found: " + id);
    }
}
```

Place the exception in an appropriate business package; you can map it to HTTP 404 using `@RestControllerAdvice`. To test time-dependent logic deterministically, provide `Clock` via dependency injection:

```java
import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TimeConfiguration {

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

In this flow, `save()` creates a new entity when the repository determines the entity is new, and updates an existing entity according to the repository's mechanism. For a new entity with a null ID, `KeyValueTemplate` can use `IdentifierGenerator` to assign an ID on insert. If the application assigns the ID upfront, verify the new-entity detection strategy (`@Version` or `Persistable` if needed) so the repository picks the right insert/update branch.

In this example, `close()` only changes the status to `CLOSED`, keeping the entity for auditing or lookup. `deletePermanently()` physically removes the entry from the keyspace. These two business operations are distinct and should not be used interchangeably by mistake.

## 5. Keeping the Controller Focused on HTTP Coordination

The controller accepts DTOs, calls the service, and converts results into responses. Do not put queries or direct adapter operations in the controller:

```java
import java.time.Instant;

public record CreateSessionRequest(String userId, Instant expiresAt) {
}

public record SessionResponse(
        String id,
        String userId,
        String status,
        Instant expiresAt) {

    static SessionResponse from(Session session) {
        return new SessionResponse(
                session.getId(),
                session.getUserId(),
                session.getStatus(),
                session.getExpiresAt());
    }
}
```

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/sessions")
public class SessionController {

    private final SessionService sessions;

    public SessionController(SessionService sessions) {
        this.sessions = sessions;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public SessionResponse create(@RequestBody CreateSessionRequest request) {
        return SessionResponse.from(
                sessions.create(request.userId(), request.expiresAt()));
    }

    @GetMapping("/{id}")
    public SessionResponse get(@PathVariable String id) {
        return SessionResponse.from(sessions.getRequired(id));
    }

    @PostMapping("/{id}/close")
    public SessionResponse close(@PathVariable String id) {
        return SessionResponse.from(sessions.close(id));
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable String id) {
        sessions.deletePermanently(id);
    }
}
```

In a production application, add Bean Validation for the request DTO, authentication/authorization, and an exception handler to translate business errors into appropriate HTTP status codes. Do not return the persistence entity directly if the API requires a stable contract independent of internal mapping.

## 6. When to Use `KeyValueTemplate`?

`KeyValueTemplate` is suitable when you need an API to work directly with keyspaces and keys, build dynamic queries, or express behavior that does not map cleanly onto a repository. `KeyValueTemplate` implements `KeyValueOperations`, so you can inject it via that interface:

```java
import java.time.Instant;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class SessionTemplateService {

    private final KeyValueOperations keyValues;

    public SessionTemplateService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Session create(String userId, Instant expiresAt) {
        return keyValues.insert(new Session(userId, expiresAt));
    }

    public Session getRequired(String id) {
        return keyValues.findById(id, Session.class)
                .orElseThrow(() -> new SessionNotFoundException(id));
    }

    public Session renew(String id, Instant newExpiry) {
        Session session = getRequired(id);
        session.renewUntil(newExpiry);
        return keyValues.update(session);
    }

    public void delete(String id) {
        keyValues.delete(id, Session.class);
    }
}
```

Here:

- `insert(entity)` inserts the entity and generates an ID if the ID property does not yet have a value, according to the generator configured on the template.
- `findById(id, type)` looks up an entity by ID and returns an `Optional`.
- `update(entity)` updates an entity that already has an ID.
- `delete(id, type)` deletes an entity by ID and entity type.

The template makes insert vs. update explicit. The caller is responsible for choosing the right operation and ensuring the entity is in the appropriate state. When using a repository, Spring Data chooses insert or update based on the new-entity detection strategy.

## 7. Dynamic Queries with `KeyValueQuery`

Repository methods fit stable, frequently called queries whose names reflect business intent. If criteria vary per request or are assembled from multiple conditions, the template can express them more easily:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.stereotype.Service;

@Service
public class SessionSearchService {

    private final KeyValueOperations keyValues;

    public SessionSearchService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Iterable<Session> findByStatus(SessionStatus status, long offset, int rows) {
        if (status == null) {
            throw new IllegalArgumentException("status is required");
        }

        KeyValueQuery<String> query = new KeyValueQuery<>(
                "status == '" + status.name() + "'")
                .skip(offset)
                .limit(rows);

        return keyValues.find(query, Session.class);
    }
}
```

```java
public enum SessionStatus {
    ACTIVE,
    CLOSED
}
```

This example demonstrates the KeyValue query API and assumes the configured query engine supports SpEL expressions. Values come from an internal enum rather than accepting arbitrary expressions directly from the request. If criteria come from external input, validate or allowlist values before building the query. With the default SpEL query engine, queried properties need getters/setters.

If a query only needs a slice without criteria, you can use `findInRange(offset, rows, sort, type)`. If you need filtering, sorting, and paging, set criteria, `orderBy`, `skip`, and `limit` on `KeyValueQuery`.

## 8. Choosing Repository vs. Template

| Criterion | Repository | `KeyValueTemplate` |
| --- | --- | --- |
| Common CRUD | Very well suited | Possible, but more verbose |
| Queries on fixed properties | Derived queries like `findByUserIdAndStatusAndExpiresAtAfter` | Can build `KeyValueQuery` |
| Dynamic queries | May require a custom repository | Suitable when conditions vary per request |
| Insert/update control | `save()` decides via newness strategy | Caller chooses `insert()` or `update()` |
| Delete by ID | `deleteById()` | `delete(id, type)` |
| Working at the keyspace/adapter level | Not its primary purpose | Can access corresponding template/adapter operations |
| Contract for the service | Domain-specific repository interface | General-purpose operations API via `KeyValueOperations` |

Prefer a repository when the service needs stable domain operations that are easy to mock and hide KeyValue details. Use the template when you need dynamic queries, explicit ID/keyspace operations, or integration of a specialized workflow. Both can be combined in one application, though the service or infrastructure module should own selecting the matching template.

## 9. Keeping Transaction and Concurrency Boundaries Clear

Do not assume `@Transactional` makes every KeyValue operation transactional. Transaction capability depends on the adapter/backend and the configured transaction manager. The default in-memory Map adapter does not automatically provide rollback or snapshot isolation simply because a service has the annotation.

In the session renewal example, two requests may read the same entity concurrently and then save competing updates. To detect lost updates, the backend/adapter must provide an appropriate version check or atomic compare-and-set; using `ConcurrentHashMap` only guarantees collection-level operations per its contract, not atomicity for an entire read-modify-write workflow.

For business flows requiring atomic updates, multi-entity commits, or strict uniqueness guarantees, choose a backend and adapter that support those capabilities and test the actual semantics. Do not store financial logic or critical state in a transient Map store if the application needs to recover across restarts.

## 10. Choosing a Backend by Data Lifecycle

The service flow can stay the same when swapping backends, while operational data guarantees depend on the adapter:

| Backend | Suitable When | Notes |
| --- | --- | --- |
| Map adapter | Demos, prototypes, tests, or transient data within a single JVM | Data is lost when the process stops; each instance has its own Map. |
| Redis via Spring Data Redis | Network-shared key-value data, TTLs, and Redis data structures | Requires configuring persistence, replication, backup, and transactions as needed. |
| Custom adapter | An existing backend needs to be plugged into the KeyValue abstraction | Must implement and test CRUD, query, concurrency, lifecycle, and exception semantics. |

Replacing Map with Redis is not just swapping an adapter class. The application needs dependencies, connection configuration, key serialization, mapping, TTLs, and error-handling policies tailored to the new backend. Evaluate durability and recovery as well, not just read/write capability.

## 11. Handling Errors at the Service Boundary

The service should translate technical errors into business outcomes only when there is a clear rule. For example, a missing session can become `SessionNotFoundException`; backend access failures should remain `DataAccessException` or be handled in a shared exception handler layer.

```java
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class SessionLookupService {

    private final SessionRepository sessions;

    public SessionLookupService(SessionRepository sessions) {
        this.sessions = sessions;
    }

    public Session getRequired(String id) {
        try {
            return sessions.findById(id)
                    .orElseThrow(() -> new SessionNotFoundException(id));
        } catch (DataAccessException ex) {
            // Optionally log a correlation ID and propagate the error to the shared handler.
            throw ex;
        }
    }
}
```

The catch block only illustrates the handling boundary; if you do not need extra logging or metrics, let the exception propagate naturally. Never catch `DataAccessException` and return `null` or an empty collection, because doing so hides backend failures as if no data existed.

## 12. Testing the Business Flow

Test the service at two levels:

- Unit tests to verify business rules such as forbidding renewal of closed sessions, requiring future expiration times, and handling missing sessions.
- Integration tests with a Spring context and a real adapter to verify mapping, ID generation, query methods, save/read/delete, and lifecycle behavior.

Minimal integration test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class SessionServiceIntegrationTest {

    @Autowired
    SessionService sessions;

    @Autowired
    SessionRepository repository;

    @Autowired
    Clock clock;

    @Test
    void createsAndClosesSession() {
        Session created = sessions.create(
                "user-42",
                clock.instant().plusSeconds(3600));

        assertThat(created.getId()).isNotBlank();
        assertThat(repository.findById(created.getId())).isPresent();

        Session closed = sessions.close(created.getId());

        assertThat(closed.getStatus()).isEqualTo("CLOSED");
    }
}
```

The test uses the same `Clock` bean as the service rather than calling `Instant.now()` directly inside business rules. For unit or integration tests requiring strictly reproducible timestamps, replace this bean with `Clock.fixed(...)`. Also clean up data or use an isolated store so tests do not interfere with one another. When the adapter is Map, the test does not prove data durability across JVM restarts.

## 13. Common Integration Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot inject repository | Repository package is outside `@EnableMapRepositories` scan scope | Check `basePackages`/`basePackageClasses`. |
| New entity's ID remains null | Template/generator is not wired or repository does not treat entity as new | Check ID property, newness strategy, and `IdentifierGenerator`. |
| `save()` fails to create new entity with manual ID | Repository treats entity as already existing | Explicitly define `@Version`/`Persistable` or use template `insert()` where appropriate. |
| Derived query returns no results | Property name, data type, or query engine mismatch | Check entity metadata and query method. |
| Template and repository read two different datasets | They use different adapters/stores or template beans | Check bean configuration and `keyValueTemplateRef`. |
| Data lost after restart | Using in-memory Map adapter | Choose a backend with persistence and configure backup/restore. |
| Multiple instances see different data | Each JVM has its own Map store | Use a shared backend. |
| `@Transactional` does not roll back Map operations | Adapter does not participate in transaction manager | Choose a backend/adapter supporting transactions or design compensation logic. |

## 14. Checklist for Building Business Flows

- Model entities with explicit `@Id` and `@KeySpace`.
- Enable repository scanning in the right package if using repositories.
- Keep business rules in the service and leave HTTP responsibilities in the controller.
- Use repositories for stable CRUD and derived queries.
- Use `KeyValueTemplate` for direct operations or dynamic queries.
- Clarify insert/update behavior and ID generation strategies.
- Distinguish closing a business status from physical deletion.
- Verify transaction, concurrency, and durability semantics against the adapter/backend.
- Translate errors at the right boundary without swallowing `DataAccessException`.
- Write unit tests for business rules and integration tests for mapping, repositories, and templates.

A well-structured application flow keeps controller, service, and data access responsibilities distinct. Repositories help services express common business operations concisely; `KeyValueTemplate` provides fine-grained control when needed. Both rely on the adapter, so backend selection must match the lifecycle, concurrency, transaction, and durability requirements of the business domain.

## References

- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — `KeyValueOperations` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — Repository Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — Defining Query Methods](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-methods-details.html)
- [Spring Data KeyValue — `EnableMapRepositories` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data Commons — Entity State Detection Strategies](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html)
