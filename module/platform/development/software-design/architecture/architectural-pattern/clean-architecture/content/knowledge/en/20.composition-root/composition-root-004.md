# Configuring a Dependency Injection Container Without Bringing the Container into the Use Case

## Learning Objectives

Upon completing this lesson, learners will be able to:

1. Explain the role of the **Composition Root** and distinguish **Dependency Injection (DI)**, **Inversion of Control (IoC)**, and the **Dependency Inversion Principle (DIP)** from using a **DI container**.
2. Keep **entities, use cases, input boundaries, and output ports** independent of Spring, Guice, Jakarta CDI, or similar frameworks while still using the container to instantiate and wire dependencies in the outer ring.
3. Write a plain Java use case receiving a repository port, ID generator, and clock via constructor; register those components through Spring **@Configuration/@Bean** instead of placing `@Service`/`@Autowired` on the use case.
4. Select implementations by environment without writing `if/else` statements based on Spring profiles inside the core; handle multiple beans, scopes, dependency cycles, and missing configuration.
5. Design a transaction decorator in the outer ring, distinguishing **object creation**, **proxy invocation**, **flush**, and **commit**, without treating transaction annotations as magic.
6. Separately test business policies, the composition root, and infrastructure while protecting the **Dependency Rule** with build/module constraints or architecture tests.

## 1. The Big Picture: The Container Is Not the Center of the Application

In Clean Architecture, the core consists of **business policies** (entities, value objects, use cases) and the **contracts** the application requires to interact with the outside world. Frameworks and infrastructure help put those policies into operation. When building a Spring Boot application, the container typically creates controllers, repository adapters, integration services, and use-case objects; that does not mean the use case has to know Spring.

A common design mistake:

~~~java
// Design unsuitable for strict isolation goals.
@org.springframework.stereotype.Service
public class OpenSupportRequest {
    @org.springframework.beans.factory.annotation.Autowired
    private org.springframework.jdbc.core.JdbcTemplate jdbc;

    public void execute(String customerId, String subject) {
        jdbc.update("INSERT INTO ...", customerId, subject);
    }
}
~~~

The code is short, yet it mixes three concerns:

- **The use case** should express the intent of opening a support request.
- **The Spring container** decides how dependencies are supplied.
- **JDBC/SQL** decides how data is persisted.

If you later want to run the same use case from a CLI, test without a Spring context, swap databases, or move off Spring, the inner logic must change. Switching `JdbcTemplate` to `JpaRepository` does not fix the dependency direction; the use case still knows the persistence technology.

### Target Design

~~~mermaid
flowchart LR
    HTTP["Spring MVC Controller"] --> IN["OpenSupportRequestInputBoundary"]
    IN -.->|implemented by| UC["OpenSupportRequest"]
    UC --> DOMAIN["SupportRequest Domain"]
    UC --> STORE["SupportRequestStore port"]
    UC --> ID["RequestIdSource port"]
    UC --> CLOCK["java.time.Clock"]
    JDBC["JdbcSupportRequestStore"] -.->|implements| STORE
    JDBC --> DB[("Database")]
    UUID["UuidRequestIdSource"] -.->|implements| ID
    BOOT["Composition Root - Spring @Configuration"] --> HTTP
    BOOT --> UC
    BOOT --> JDBC
    BOOT --> UUID
    BOOT --> CLOCK
~~~

The diagram depicts **source-code dependencies / configuration capability**—not every arrow represents a runtime call. The use case **does not import Spring**, yet a Spring `@Bean` in bootstrap can construct the use case via constructor and supply port implementations.

**Core rule:** a use case may depend only on **abstractions owned by the inner ring** and appropriate JDK types; the **composition root** depends on concrete adapters and the container.

## 2. DI, IoC, DIP, and DI Container Are Not the Same Concept

| Concept | Meaning | Example |
| --- | --- | --- |
| **Dependency Injection** | An object receives its dependencies from outside instead of creating or looking them up itself | `new OpenSupportRequest(store, ids, clock)` |
| **Inversion of Control** | Control over creating/running components is handed to an external mechanism | Container invokes `@Bean` factory |
| **Dependency Inversion Principle** | High-level policy does not depend on low-level details; both depend on appropriate abstractions | `OpenSupportRequest` knows `SupportRequestStore`, not `JdbcSupportRequestStore` |
| **DI Container** | Software that registers, constructs, wires, and manages bean lifecycles | Spring `ApplicationContext` |
| **Composition Root** | The spot in an application where **the entire object graph is assembled** | Bootstrap `@Configuration` and entry point |

**DI still works without a container.** Example:

~~~java
// Pseudocode creating objects manually at the entry point.
var store = new JdbcSupportRequestStore(jdbcTemplate);
var idSource = new UuidRequestIdSource();
var useCase = new OpenSupportRequest(
        store, idSource, java.time.Clock.systemUTC()
);
~~~

A container only automates wiring and lifecycle management. It **does not automatically produce Dependency Inversion**: if a use case imports `JdbcSupportRequestStore` and calls `new JdbcSupportRequestStore(...)`, even if Spring injects a few other beans, the core still depends on infrastructure.

Conversely, merely having an interface is **not guaranteed** to be clean either: an interface in application that returns Spring `ResponseEntity`, Spring Data `Page`, or JPA `EntityManager` still leaks outer-ring details.

### The Composition Root Can Span Multiple Files While Remaining One Responsibility

In large applications, assembly is split across multiple **`@Configuration` classes, module registrars, service providers**, or factory functions. Together they form the composition root of **one process/entry point**. Not every `@Bean` has to live in a single thousand-line file.

An application can have **multiple composition roots**: a web server, a background worker, a CLI, and a migration tool. Each entry point can use different adapters while reusing domain/use cases without altering policies.

## 3. Look at Dependency Direction, Not Just Where Objects Are Created at Runtime

~~~text
domain/
  SupportRequest
  RequestStatus

application/
  OpenSupportRequest
  OpenSupportRequestInputBoundary
  SupportRequestStore
  RequestIdSource

adapters/
  http/OpenSupportRequestController
  http/OpenSupportRequestHttpPresenter
  persistence/JdbcSupportRequestStore
  persistence/InMemorySupportRequestStore
  identifiers/UuidRequestIdSource

bootstrap/
  SupportRequestCoreConfiguration
  SupportRequestAdapterConfiguration
  ApplicationMain
~~~

Expected import relationships:

~~~text
domain              -> JDK, other domain types
application         -> domain, JDK
adapters/http       -> application (+ HTTP framework)
adapters/persistence-> application/domain (+ JDBC/ORM)
adapters/identifiers-> application (+ UUID/JDK)
bootstrap           -> application + adapters (+ Spring)
~~~

**Domain and application must not import bootstrap, `ApplicationContext`, `BeanFactory`, `JdbcTemplate`, Spring annotations, or concrete adapters.**

Distinguish:

1. **Runtime call:** `OpenSupportRequest` calls `SupportRequestStore.saveNew(...)`, which may ultimately execute JDBC.
2. **Source dependency:** `OpenSupportRequest` imports the `SupportRequestStore` interface from application; `JdbcSupportRequestStore` imports that same interface and the domain model.
3. **Object creation:** bootstrap instantiates both objects and passes the JDBC implementation into the constructor.

Calling an interface owned by the inner ring does not violate the Dependency Rule, even when the concrete implementation lives in an outer ring.

## 4. Walkthrough Example: Opening a Support Request

The application has the **OpenSupportRequest** use case: an authenticated customer opens a support request with a short subject. **Assumed policies for the lesson**:

1. Only an authenticated principal may open a request; `customerId` must never come from a self-declared JSON body.
2. The subject must not be blank and after trimming must be between **5 and 120 characters** (the illustrative example uses Java `String.length()`).
3. A new request always starts in **OPEN** status, ignoring any client-supplied status.
4. The request ID is issued by an ID-generation capability; the creation timestamp comes from an application-configured clock.
5. The request must be persisted successfully; if the database fails to commit, never return a response as if opening succeeded.
6. Email/notification or SLA duties can be added later via ports and a suitable consistency mechanism, **never calling SDKs directly inside the use case**.

The example has one repository port, one ID-generator port, and one `Clock`. Three dependencies are enough to show the benefits of constructor injection, deterministic tests, and environment-based wiring. These values were chosen for teaching purposes, not as universal rules for all customer support platforms.

### Path of a Request

~~~mermaid
sequenceDiagram
    participant Client
    participant Controller as HTTP Controller
    participant UseCase as OpenSupportRequest
    participant Store as SupportRequestStore
    participant DB as Database
    Client->>Controller: POST /support-requests + JWT + subject
    Note over Controller: Auth middleware already verified principal
    Controller->>UseCase: open(command from principal/body)
    UseCase->>UseCase: Domain factory + ID + Clock
    UseCase->>Store: saveNew(request)
    Store->>DB: INSERT (transaction)
    DB-->>Store: Commit per boundary
    Store-->>UseCase: Done
    UseCase-->>Controller: OpenSupportRequestOutput
    Controller-->>Client: 201 Created + body/location
~~~

The diagram assumes **a single write operation where the port completes only after the actual transaction finishes**. When a use case performs multiple writes enclosed by an outer transaction, an outer decorator/transaction boundary is needed so success is not reported before the final commit; we examine this later.

## 5. Plain Java Domain Entity

Instead of using `@Entity` or extending an ORM base class, the entity expresses business meaning through pure constructors/factories and methods.

~~~java
// domain/RequestStatus.java
package example.domain;

public enum RequestStatus {
    OPEN,
    CLOSED
}
~~~

~~~java
// domain/SupportRequest.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public final class SupportRequest {
    private final String id;
    private final String customerId;
    private final String subject;
    private final Instant openedAt;
    private final RequestStatus status;

    private SupportRequest(
            String id, String customerId, String subject,
            Instant openedAt, RequestStatus status
    ) {
        if (id == null || id.isBlank()
                || customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "INVALID_REQUEST_IDENTITY"
            );
        }
        Objects.requireNonNull(openedAt);
        Objects.requireNonNull(status);
        if (subject == null) {
            throw new IllegalArgumentException(
                    "INVALID_REQUEST_SUBJECT"
            );
        }
        String normalized = subject.trim();
        if (normalized.length() < 5
                || normalized.length() > 120) {
            throw new IllegalArgumentException(
                    "INVALID_REQUEST_SUBJECT"
            );
        }
        this.id = id;
        this.customerId = customerId;
        this.subject = normalized;
        this.openedAt = openedAt;
        this.status = status;
    }

    public static SupportRequest open(
            String id, String customerId,
            String subject, Instant openedAt
    ) {
        return new SupportRequest(
            id, customerId, subject, openedAt,
            RequestStatus.OPEN
        );
    }

    public String id() { return id; }
    public String customerId() { return customerId; }
    public String subject() { return subject; }
    public Instant openedAt() { return openedAt; }
    public RequestStatus status() { return status; }
}
~~~

**Why not place `@Entity` here?** Under strict isolation goals, `SupportRequest` is a business model: it does not need a no-arg constructor for JPA, does not know database columns, and does not want lazy proxies or dirty checking dictating its design.

**Why not place `@JsonProperty` here?** Public JSON API field names can change across versions; the domain should not need edits simply because the outside uses `snake_case` or a different message contract.

In real products, Unicode length may be measured by code points or grapheme clusters rather than `String.length()` (UTF-16 code units), depending on product rules. Subject validation must share **one clear definition**, not differ arbitrarily between domain and database.

### Domain Model Differs from HTTP Output

Here `SupportRequest` holds `id`, `customerId`, `subject`, `openedAt`, and `status`. An API output might expose only **requestId, status, createdAt** to the client without serializing the entire entity. Which data may be published is decided by the use case/response contract; JSON formatting belongs to the presenter/HTTP adapter.

## 6. Pure Ports and Use Case Unaware of the Container

### 6.1. Repository Port Owned by Application

~~~java
// application/SupportRequestStore.java
package example.application;

import example.domain.SupportRequest;

public interface SupportRequestStore {
    // When returning normally, the operation must satisfy the
    // persistence/commit postcondition of the entry point's contract.
    void saveNew(SupportRequest request);
}
~~~

The repository port does not extend `JpaRepository`, `CrudRepository`, or `MongoRepository`. It defines exactly the capability the use case needs: saving a new request. On duplicate IDs, save failures, or transaction conflicts, the adapter must handle them explicitly instead of pretending the save succeeded.

### 6.2. ID Source as a Small Port

~~~java
// application/RequestIdSource.java
package example.application;

public interface RequestIdSource {
    String nextId();
}
~~~

Not every dependency needs a custom interface. `Clock` in JDK `java.time` is already a suitable abstraction for controlled time retrieval; the use case can accept `Clock` without leaking a framework. `RequestIdSource` is a separate interface because ID issuance can change: UUID, ULID, or a sequence issued by another system.

### 6.3. Input/Output Contracts of the Use Case

~~~java
// application/OpenSupportRequestCommand.java
package example.application;

public record OpenSupportRequestCommand(
    String authenticatedCustomerId,
    String subject
) {}
~~~

~~~java
// application/OpenSupportRequestOutput.java
package example.application;

import java.time.Instant;

public record OpenSupportRequestOutput(
    String requestId,
    Instant openedAt
) {}
~~~

~~~java
// application/OpenSupportRequestInputBoundary.java
package example.application;

public interface OpenSupportRequestInputBoundary {
    OpenSupportRequestOutput open(
        OpenSupportRequestCommand command
    );
}
~~~

These are pure application types, free of `HttpServletRequest`, Spring Security `Principal`, `ResponseEntity`, or `JsonNode`. "Authenticated" in the field name means **the input adapter must supply it from a trusted principal**, not a guarantee enforced by the `String` type itself. If another channel invokes this, that channel must supply a trustworthy actor.

### 6.4. Use Case Receives Dependencies via Constructor

~~~java
// application/OpenSupportRequest.java
package example.application;

import example.domain.SupportRequest;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class OpenSupportRequest
        implements OpenSupportRequestInputBoundary {

    private final SupportRequestStore store;
    private final RequestIdSource ids;
    private final Clock clock;

    public OpenSupportRequest(
            SupportRequestStore store,
            RequestIdSource ids,
            Clock clock
    ) {
        this.store = Objects.requireNonNull(store);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OpenSupportRequestOutput open(
            OpenSupportRequestCommand command
    ) {
        Objects.requireNonNull(command);
        String requestId = ids.nextId();
        Instant now = clock.instant();

        SupportRequest request = SupportRequest.open(
            requestId,
            command.authenticatedCustomerId(),
            command.subject(),
            now
        );
        store.saveNew(request);
        return new OpenSupportRequestOutput(
            request.id(), request.openedAt()
        );
    }
}
~~~

**No `@Service`, `@Component`, `@Autowired`, `@Transactional`, or `ApplicationContext`.** The use case knows only the three dependencies listed explicitly in its constructor. It can be constructed by a Spring `@Bean`, a test with fakes, a CLI, or another framework.

### Why Is Constructor Injection the Right Choice Here?

| Way to supply dependencies | Issues/benefits | Assessment for use cases |
| --- | --- | --- |
| **Constructor injection** | All required dependencies are visible; allows null checks | Suitable |
| **Setter injection** | Object can exist missing dependencies or change at runtime | Use only if genuinely optional/reconfigurable |
| **Field `@Autowired`** | Dependencies hidden in framework; awkward manual instantiation | Unsuitable for strictly isolated cores |
| **`ApplicationContext.getBean(...)`** | Service locator; hides dependencies and creates runtime coupling | Avoid in use cases |
| **`new JdbcSupportRequestStore(...)`** inside use case | Policy depends on implementation and DB | Violates Dependency Inversion |
| **Static singleton/global variable** | Easy state sharing and hard to substitute in tests | Avoid for lifecycle-managed dependencies |

Making the use case **`final`** and free of per-request state lets it be shared across calls; the repository adapter, ID source, and `Clock` must likewise be safe when configured as singletons. Avoid storing the current principal/subject in a field of a singleton use case.

### Constraints the Container Cannot Solve on Behalf of the Domain

The domain factory validates the subject and identity. The container only instantiates appropriate objects—it **does not grant permissions**, enforce business logic, or replace transaction consistency. If a controller takes `authenticatedCustomerId` from the client's body and passes it to the command, the use case is still exposed to impersonation. That must be blocked in the inbound adapter and corresponding authorization policy.

## 7. Outer-Ring Implementations

We prepare two repository adapters selectable via configuration: an in-memory version for practice/local runs and a JDBC version for database environments. **Both implement the same `SupportRequestStore`** and neither appears in the use case's source code.

### 7.1. UUID-Based ID Generator

~~~java
// adapters/identifiers/UuidRequestIdSource.java
package example.adapters.identifiers;

import example.application.RequestIdSource;
import java.util.UUID;

public final class UuidRequestIdSource
        implements RequestIdSource {
    @Override
    public String nextId() {
        return UUID.randomUUID().toString();
    }
}
~~~

Another project can swap in ULID or a sequence service without modifying the use case. If IDs have an important business format, create a **`RequestId` value object**, validate it in the domain, and reflect that rule in the port. UUID here is a technical choice of the example, not a requirement of Clean Architecture.

### 7.2. In-Memory Repository for Learning and Testing

~~~java
// adapters/persistence/InMemorySupportRequestStore.java
package example.adapters.persistence;

import example.application.SupportRequestStore;
import example.domain.SupportRequest;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class InMemorySupportRequestStore
        implements SupportRequestStore {
    private final Map<String, SupportRequest> data =
        new ConcurrentHashMap<>();

    @Override
    public void saveNew(SupportRequest request) {
        if (data.putIfAbsent(request.id(), request) != null) {
            throw new IllegalStateException(
                "DUPLICATE_SUPPORT_REQUEST_ID"
            );
        }
    }

    public int savedCount() {
        return data.size();
    }
}
~~~

This adapter deliberately uses **`putIfAbsent`** to prevent overwriting an existing request with the same ID under concurrent threads. It does not survive restarts, does not support transactions, and cannot replace a production database merely because it implements the same interface.

The **`saveNew`** contract must be understood accurately: when a use case demands durability, an in-memory fake provides no equivalent infrastructure guarantee. They can share **method semantics** for unit testing, yet are not interchangeable in environments demanding durability.

### 7.3. JDBC Repository for Real Persistence

~~~sql
-- Illustrative schema for an SQL database supporting
-- the timestamp with time zone type.
CREATE TABLE support_requests (
    id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    subject VARCHAR(120) NOT NULL,
    opened_at TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(24) NOT NULL,
    CONSTRAINT ck_support_request_status
        CHECK (status IN ('OPEN', 'CLOSED'))
);

CREATE INDEX idx_support_requests_customer
ON support_requests (customer_id, opened_at);
~~~

~~~java
// adapters/persistence/JdbcSupportRequestStore.java
package example.adapters.persistence;

import example.application.SupportRequestStore;
import example.domain.SupportRequest;
import org.springframework.jdbc.core.JdbcTemplate;

import java.sql.Timestamp;
import java.util.Objects;

public final class JdbcSupportRequestStore
        implements SupportRequestStore {

    private final JdbcTemplate jdbc;

    public JdbcSupportRequestStore(JdbcTemplate jdbc) {
        this.jdbc = Objects.requireNonNull(jdbc);
    }

    @Override
    public void saveNew(SupportRequest request) {
        int changed = jdbc.update(
            "INSERT INTO support_requests " +
            "(id, customer_id, subject, opened_at, status) " +
            "VALUES (?, ?, ?, ?, ?)",
            request.id(),
            request.customerId(),
            request.subject(),
            Timestamp.from(request.openedAt()),
            request.status().name()
        );
        if (changed != 1) {
            throw new IllegalStateException(
                "UNEXPECTED_INSERT_RESULT"
            );
        }
    }
}
~~~

The JDBC class is allowed to import `JdbcTemplate` and `Timestamp` because it resides in the outer ring. The use case knows nothing about tables, columns, `INSERT`, connection pools, or transaction managers. Use placeholders rather than string concatenation to prevent SQL injection.

**Technical notes:**

- SQL dialects and timestamp types depend on the DBMS/driver; test **`Instant ↔ timestamp` round-trips**, precision, and timezones against the real database.
- Database constraints enforce unique IDs and valid stored statuses; the domain factory still owns creation rules for new requests.
- JDBC/DB exceptions must be classified at the adapter/outer boundary; never return raw SQL or stack traces to clients.
- Real systems need migrations, least-privilege DB permissions, connection pooling, metrics, and proper timeout settings.
- A single-statement `INSERT` does not by itself prove that **a transaction covering all use-case steps** committed; the transaction decorator section examines this separately.

### When Using JPA Instead of JDBC

A JPA adapter can define a separate **`SupportRequestJpaRow` `@Entity`** class and map between the domain `SupportRequest` and the row. The domain entity needs no `@Id`/`@Column`/`@Version`. The repository adapter implements `SupportRequestStore` using `EntityManager` or a Spring Data repository **in the infrastructure package**. Choosing JDBC or JPA changes only the implementation, not the signature of `OpenSupportRequest`.

## 8. Spring `@Configuration`/`@Bean` Is the Composition Root, Not the Use Case

We use **`@Bean` factory methods** to register plain objects. Annotations appear in the bootstrap module, not on `OpenSupportRequest`.

~~~java
// bootstrap/SupportRequestConfiguration.java
package example.bootstrap;

import example.application.OpenSupportRequest;
import example.application.OpenSupportRequestInputBoundary;
import example.application.RequestIdSource;
import example.application.SupportRequestStore;
import example.adapters.identifiers.UuidRequestIdSource;
import example.adapters.http.OpenSupportRequestController;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SupportRequestConfiguration {
    @Bean
    public Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    public RequestIdSource requestIdSource() {
        return new UuidRequestIdSource();
    }

    @Bean
    public OpenSupportRequestInputBoundary openSupportRequest(
            SupportRequestStore store,
            RequestIdSource ids,
            Clock clock
    ) {
        return new OpenSupportRequest(store, ids, clock);
    }

    @Bean
    public OpenSupportRequestController openSupportRequestController(
            OpenSupportRequestInputBoundary useCase
    ) {
        return new OpenSupportRequestController(useCase);
    }
}
~~~

**How Spring wires dependencies in the example:**

1. The container locates a bean of type `SupportRequestStore`.
2. It locates `RequestIdSource` and `Clock` beans.
3. It invokes the `openSupportRequest(...)` factory method with those dependencies.
4. A plain `OpenSupportRequest` instance is created and registered under the `OpenSupportRequestInputBoundary` type.
5. The controller receives the corresponding input boundary; it needs no knowledge of the JDBC adapter's constructor.

**Important regarding `@Configuration(proxyBeanMethods = false)`:** the example uses `@Bean` method parameters to receive dependencies, **not** direct calls to another `@Bean` method to fetch objects. With `proxyBeanMethods=false`, directly invoking a factory method as an ordinary Java method can create a fresh object outside the container's bean lookup lifecycle. Safe practice is **wiring via parameters and bean types**, not calling `@Bean` methods directly for "reuse."

### Why `@Bean` Is Better Than `@Service` on the Use Case Under Strict Isolation

Putting `@Service` on `OpenSupportRequest` forces application to import Spring stereotypes. With `@Bean` in bootstrap, Spring still manages `OpenSupportRequest` **while the class itself uses only JDK and application interfaces**.

There is no need to create an `AdapterOpenSupportRequest` or `SpringOpenSupportRequest` just to obtain a bean when plain constructor injection suffices. The exact same use-case class is instantiated directly in unit tests and by the container at runtime.

## 9. Selecting Repository Implementations by Environment

The composition root may **swap implementations**, whereas the use case never picks one itself. In Spring, `@Profile` is one way to declare that choice.

~~~java
// bootstrap/SupportRequestStoreConfiguration.java
package example.bootstrap;

import example.application.SupportRequestStore;
import example.adapters.persistence
    .InMemorySupportRequestStore;
import example.adapters.persistence
    .JdbcSupportRequestStore;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
public class SupportRequestStoreConfiguration {
    @Bean
    @Profile("local")
    public SupportRequestStore localSupportRequestStore() {
        return new InMemorySupportRequestStore();
    }

    @Bean
    @Profile("production")
    public SupportRequestStore jdbcSupportRequestStore(
            JdbcTemplate jdbcTemplate
    ) {
        return new JdbcSupportRequestStore(jdbcTemplate);
    }
}
~~~

Illustrative assumptions:

- The **`local`** profile provides the in-memory store.
- The **`production`** profile provides the JDBC store, and Spring Boot/JDBC infrastructure has configured `DataSource` and `JdbcTemplate`.
- **Only one matching profile is activated** for this application.

If no `SupportRequestStore` bean exists because no profile was selected, the application **should fail fast at startup** instead of silently creating an in-memory store in production. If both `local` and `production` are enabled simultaneously, two beans share the same type, causing ambiguous injection unless a clear selection rule exists. Do not treat `@Profile` as an access-control mechanism; profile activation must be governed by controlled deployment.

**Do not write inside the core:**

~~~java
// Wrong direction: use case knows the environment and concrete adapters.
if (System.getenv("SPRING_PROFILES_ACTIVE").equals("production")) {
    store = new JdbcSupportRequestStore(...);
} else {
    store = new InMemorySupportRequestStore();
}
~~~

Beyond null risks, this snippet forces application to import adapters and pick technologies itself. Replacing environment checks with constructor injection in the composition root solves the problem properly.

### 9.1. When Multiple Implementations Are Valid Simultaneously

Suppose a real system has **two `SupportRequestStore` implementations** (primary database and a fallback source) or two clocks for audit vs. application. Type-based injection is no longer unique.

Options at the composition root:

- Use bean names with `@Qualifier` on **factory parameters**, without adding qualifiers to the use-case constructor.
- Use `@Primary` on a configuration bean when one intentional default is desired.
- Define **two distinct ports** if semantics truly differ—such as `SupportRequestWriter` and `SupportRequestSearch`—rather than sharing one interface merely for similar data operations.
- Use a **router/decorator adapter** when circuit-breaker or tenant-based fallback is needed; the core still receives a single port.

Qualifier example:

~~~java
// Replacement parameter fragment for the @Bean factory in bootstrap.
@Bean
public OpenSupportRequestInputBoundary openSupportRequest(
        @org.springframework.beans.factory.annotation.Qualifier(
            "primarySupportRequestStore"
        ) SupportRequestStore store,
        RequestIdSource ids,
        Clock clock
) {
    return new OpenSupportRequest(store, ids, clock);
}
~~~

This is a **replacement configuration fragment**, assuming a bean named `primarySupportRequestStore` is already registered. If you use this fragment, do not declare it alongside the original `openSupportRequest` `@Bean` snippet. `@Qualifier` stays in bootstrap, never inside `OpenSupportRequest`.

### 9.2. Do Not Create Static Singletons Inside the Use Case

~~~java
// Avoid: technical location hardcoded inside the core.
private static final SupportRequestStore STORE =
    new JdbcSupportRequestStore(...);
~~~

Static globals make dependencies hard to swap in tests, hard to separate across environments, and prone to unintended state sharing. The composition root owns lifetimes; the use case only needs a constructor and behavior.

## 10. HTTP Controller Created by the Container Remains an Adapter

The Spring MVC controller uses the input boundary and presenter to return HTTP responses. Spring annotations sit directly on the controller because **this is the transport boundary layer**.

~~~java
// adapters/http/OpenSupportRequestBody.java
package example.adapters.http;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record OpenSupportRequestBody(
        @NotBlank
        @Size(min = 5, max = 120)
        String subject
) {}
~~~

~~~java
// adapters/http/OpenSupportRequestHttpPresenter.java
package example.adapters.http;

import example.application.OpenSupportRequestOutput;
import org.springframework.http.ResponseEntity;
import java.net.URI;

public final class OpenSupportRequestHttpPresenter {
    public record CreatedView(
            String requestId,
            String status,
            String openedAt
    ) {}

    public ResponseEntity<CreatedView> created(
            OpenSupportRequestOutput result
    ) {
        // Example uses the UUID generated by UuidRequestIdSource.
        URI location = URI.create(
            "/v1/support-requests/" + result.requestId()
        );
        return ResponseEntity.created(location).body(
            new CreatedView(
                result.requestId(),
                "OPEN",
                result.openedAt().toString()
            )
        );
    }
}
~~~

~~~java
// adapters/http/OpenSupportRequestController.java
package example.adapters.http;

import example.application.OpenSupportRequestCommand;
import example.application.OpenSupportRequestInputBoundary;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import jakarta.validation.Valid;
import java.security.Principal;
import java.util.Map;

@RestController
public final class OpenSupportRequestController {
    private final OpenSupportRequestInputBoundary useCase;
    private final OpenSupportRequestHttpPresenter presenter =
        new OpenSupportRequestHttpPresenter();

    public OpenSupportRequestController(
            OpenSupportRequestInputBoundary useCase
    ) {
        this.useCase = useCase;
    }

    @PostMapping("/v1/support-requests")
    public ResponseEntity<?> open(
            @Valid @RequestBody OpenSupportRequestBody body,
            Principal principal
    ) {
        if (principal == null) {
            return ResponseEntity.status(401).body(
                Map.of("code", "UNAUTHENTICATED")
            );
        }
        // Spring Security must map getName() to a stable customerId.
        var result = useCase.open(
            new OpenSupportRequestCommand(
                principal.getName(),
                body.subject()
            )
        );
        return presenter.created(result);
    }
}
~~~

**Points to recognize:**

- `@RestController`, `@PostMapping`, `@RequestBody`, `@Valid`, and `ResponseEntity` are permitted in the HTTP adapter.
- Input DTOs must never bind directly to JPA rows or domain entities.
- `Principal` must be supplied by authentication middleware from a trusted source; **`Principal.getName()` is not automatically `customerId` in every system**. Configure the mapping appropriately for the use case.
- `subject` undergoes schema validation in the adapter and invariant validation in the domain; validating at two boundaries serves two different borders rather than duplicating every business rule.
- HTTP `201 Created`, `Location`, and public messages are transport/presenter choices, absent from `OpenSupportRequest`.

### Watch Spring MVC Binding

`@Valid` works only when appropriate validation infrastructure is configured; otherwise the domain must still guard invariants and the adapter must handle input errors. An HTTP exception handler in the adapter should map malformed JSON, missing bodies, and schema errors to consistent 4xx responses without exposing stack traces.

If the use case throws a persistence error, the controller must not catch everything and return `"INVALID_SUBJECT"`. The system must distinguish **invalid input**, **business rejection**, and **infrastructure failure**; technical failures must never masquerade as user errors.

### Do Not Rely Ambiguously on Component Scanning

In the example, `OpenSupportRequestController` has `@RestController` **while also being registered via `@Bean`** in `SupportRequestConfiguration`. When using **explicit `@Bean` registration**, avoid also component-scanning the same class, which would create two beans/controllers with duplicate routes.

An organization can choose **component scanning for adapters** and **`@Bean` for core use cases**. That still preserves the Dependency Rule as long as use cases do not import Spring; standardize one registration convention rather than mixing two arbitrarily.

## 11. Entry Point Selects Which Composition Root Runs

In Spring Boot, the entry point boots the container with the appropriate configurations. In this example, configuration lives in package **`example.bootstrap`**; we can restrict component scanning to the `bootstrap` package so only explicitly registered beans are loaded.

~~~java
// bootstrap/SupportApplication.java
package example.bootstrap;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication(
    scanBasePackages = "example.bootstrap"
)
public class SupportApplication {
    public static void main(String[] args) {
        SpringApplication.run(SupportApplication.class, args);
    }
}
~~~

When Spring scans `example.bootstrap`, it discovers **`SupportRequestConfiguration`** and **`SupportRequestStoreConfiguration`**, creating the clock, ID source, profile-appropriate repository, use case, and controller. Because the controller is registered via `@Bean`, **scanning `example.adapters.http` is unnecessary**.

In real codebases, auto-configuration, route discovery, security, ORM, and transaction manager setup must be considered alongside project dependencies. Never rely on "Spring will find the class somehow" when a package sits outside the configured scan scope.

### Local/Production Run Scenarios

| Environment | Selected repository | Prerequisites |
| --- | --- | --- |
| **local** | `InMemorySupportRequestStore` | `local` profile, no durability across restarts required |
| **production** | `JdbcSupportRequestStore` | `production` profile, `DataSource`, `JdbcTemplate`, transaction/DB migrations |
| **no profile selected** | No repository | Fails fast when building use case due to missing bean |
| **both `local` and `production` enabled** | Two repository beans | Ambiguous injection unless explicit qualifier/primary exists |

**Spring Boot detail to remember:** if the local runtime still includes the Spring JDBC starter and Spring Boot tries to auto-configure a `DataSource` without a valid driver/URL, the application may fail even when the local repository does not use a database. You can use a separate runtime/module for local, supply an embedded DB if appropriate, or intentionally configure auto-configuration exclusions. **`@Profile` on a repository bean does not automatically disable all JDBC auto-configuration.**

### Infrastructure Config Should Not Become Use-Case Policy

Settings like JDBC URL, connection pool size, credentials, HTTP port, SMTP endpoint, retry intervals, and broker topics belong to bootstrap/infrastructure configuration. They can be bound with Spring `@ConfigurationProperties` in the outer ring.

The use case only needs **business-meaningful, validated parameters**—such as maximum support requests per customer if that is genuinely a business policy. Never pass a Spring `Environment` object into a use case to let it call `getProperty(...)` for everything.

**A subtle yet dangerous mistake:** using the `production` profile to skip domain validation because "the database already has `NOT NULL`." Environment type does not remove business invariants; core rules must be enforced consistently.

## 12. Transaction Decorator: Pure Use Case, Yet Atomic Work

In a single-`INSERT` example, the repository can own committing the save. Yet when opening a support request adds an **audit record** and an **outbox event** that must commit together, letting each adapter open separate transactions is insufficient.

We can implement a **transaction decorator in the outer ring**: it implements the same input boundary, delegates logic to the pure use case, and uses Spring to manage the transaction.

~~~java
// adapters/transactions/TransactionalOpenSupportRequest.java
package example.adapters.transactions;

import example.application.OpenSupportRequestCommand;
import example.application.OpenSupportRequestInputBoundary;
import example.application.OpenSupportRequestOutput;
import org.springframework.transaction.annotation.Transactional;
import java.util.Objects;

public class TransactionalOpenSupportRequest
        implements OpenSupportRequestInputBoundary {
    private final OpenSupportRequestInputBoundary delegate;

    public TransactionalOpenSupportRequest(
            OpenSupportRequestInputBoundary delegate
    ) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    @Override
    @Transactional
    public OpenSupportRequestOutput open(
            OpenSupportRequestCommand command
    ) {
        return delegate.open(command);
    }
}
~~~

The decorator is created in the composition root and **managed by the container as a bean**. Under this approach, the exposed input-boundary bean must be the decorator, while the raw use case is an internal Java object inside the factory:

~~~java
// REPLACEMENT @Bean fragment for the openSupportRequest factory
// in SupportRequestConfiguration from section 8.
@Bean
public OpenSupportRequestInputBoundary openSupportRequest(
        SupportRequestStore store,
        RequestIdSource ids,
        Clock clock
) {
    var core = new OpenSupportRequest(store, ids, clock);
    return new TransactionalOpenSupportRequest(core);
}
~~~

This fragment must import `TransactionalOpenSupportRequest` in **bootstrap**. Do not keep both beans with the same name/role from both fragments unless a clear selection mechanism is configured. Spring transaction management and a transaction manager must be enabled and configured; Spring Boot often auto-configures them for your stack, yet never assume an annotation creates a transaction manager by itself.

### Three Conditions for the Decorator to Actually Work

1. **Calls go through Spring's proxy**: the controller injects the container-managed input boundary bean rather than `new`-ing the decorator directly and bypassing the container.
2. **The transaction manager controls participating adapters**: for instance, `JdbcTemplate` and the outbox writer share compatible `DataSource`/transaction manager wiring. A transaction on one database does not automatically cover a remote email API.
3. **Rollbacks trigger when needed**: infrastructure errors or uncommittable conditions must be thrown or signaled in a way the transaction boundary recognizes. Catching an exception and returning a normal/success result can cause partial writes to commit.

**Spring AOP self-invocation:** if a `@Transactional` method calls another method on the same class directly via `this.method()`, the internal call in standard proxy mode **bypasses the proxy**; annotations on the second method may have no effect. Placing the transaction on a decorator invoked by the controller through the container creates a clearer boundary, though integration tests are still required.

### Flush Differs from Commit

~~~text
Inside transaction:
  useCase.open()
     -> repository.insert()
     -> database writes inside transaction
  decorator method returns
  Spring transaction interceptor commits
  only then does proxy return result to controller
  controller builds HTTP 201
~~~

That is the intended sequence when the decorator **owns the transaction**. If an outer caller opened a larger transaction, the method returning does not equal final commit. When running async libraries/workers, inspect context boundaries: transactions do not automatically propagate across arbitrary threads.

**Do not put `@Transactional` on the core out of convenience.** The need for a transaction is a consistency requirement defined by the use case; Spring's transaction mechanism is an **implementation detail** in adapter/bootstrap.

### Retries, Commit Failures, and Idempotency

If a client sends a request, the database actually commits, and the connection drops just as the response is sent, the client may retry. Generating a fresh UUID each time can create two support requests. To ensure "resending the same command does not create duplicates," the application must design **idempotency keys**, identity scoping, uniqueness, and result retrieval—not simply slap `@Retryable` onto a method.

The illustrative version lacks idempotency; do not assume it prevents duplicates by default. For post-commit notifications, consider an **outbox** saved in the same transaction and relayed asynchronously, rather than sending messages mid-business-logic hoping database and broker roll back together.

## 13. Scopes and Lifetimes: The Container Can Cause Bugs If Misconfigured

Spring creates singleton beans by default for most `@Bean`/`@Component` definitions. Singleton works for **stateless use cases** if their dependencies are safe under concurrent requests.

| Component | Typically appropriate lifetime | Notes |
| --- | --- | --- |
| `OpenSupportRequest` | Singleton | Holds no per-customer state in fields |
| `JdbcSupportRequestStore` | Singleton | `JdbcTemplate` is normally shared once configured; holds no dedicated `Connection` field |
| `UuidRequestIdSource` | Singleton | `nextId()` is independent across calls |
| `Clock.systemUTC()` | Singleton | Shared clock; tests swap in `Clock.fixed` |
| `InMemorySupportRequestStore` | Singleton for demo env | `ConcurrentHashMap` guards ID overwrite, but lacks DB transactions |
| HTTP request/principal | Per call | Never store in a singleton field |
| Transaction/session/connection | Managed via infrastructure | Never manually retain `EntityManager`/`Connection` across requests |

### Anti-Pattern: Singleton Bean Retaining Current User Data

~~~java
// Wrong: user A/B data can mix under concurrent calls.
public class OpenSupportRequest {
    private String currentCustomerId;

    public void setCurrentCustomerId(String id) {
        this.currentCustomerId = id;
    }
}
~~~

A use case should receive **`actorId` in the per-call command**, never store it in a field. If a request-scoped service is needed in an adapter, Spring offers scoped proxies/`ObjectProvider`, but **never inject `ObjectProvider`, `HttpServletRequest`, or request-scoped bean APIs into the core**. Convert needed data into plain inputs/application contexts instead.

### Are Lazy Dependencies Really Necessary?

Spring provides `@Lazy` and `ObjectProvider` to defer bean creation. They can help with expensive adapters or optional configurations, yet they can also:

- Shift missing-dependency errors from **startup** to **runtime**.
- Mask an `A → B → A` dependency cycle that ought to be fixed.
- Force application code to care when beans are instantiated.

If a dependency must be created per invocation, application can define an appropriate **pure factory port**. Bootstrap injects the factory implementation; the core never needs Spring's `BeanFactory`.

## 14. Dependency Cycles and Misleading DI Patterns

Suppose:

~~~text
OpenSupportRequest -> SupportRequestStore
SupportRequestStore -> OpenSupportRequest
~~~

If a repository adapter injects the use case to "check rules before saving," you have a **circular dependency**. Spring may fail at startup, or a proxy/lazy workaround may obscure the cycle. This usually signals misplaced responsibilities:

- The repository adapter **persists data per contract**; it never calls back into an input boundary.
- The use case **makes business decisions**, then calls ports to execute them.
- If two use cases share a policy, extract it into an inner domain service/abstraction rather than cross-injecting them arbitrarily.
- If orchestration between two use cases is needed, consider an explicit higher-level use case instead of circular calls through adapters.

### Beware of the Service Locator

~~~java
// Unsuitable for strict isolation goals.
public final class OpenSupportRequest {
    public void open(...) {
        var store = ApplicationContextHolder
            .getBean(SupportRequestStore.class);
    }
}
~~~

The code shows no constructor dependencies yet silently relies on a **global locator**. It is hard to test, obscures boundaries, and binds the core completely to the Spring runtime. **The DI container belongs in the composition root, not as a lookup mechanism inside use cases.**

### Should Everything Be Injected?

No. A DTO, a `Money` value object, or a simple pure rule can be instantiated directly when needed. Use the container for **services with lifecycles, external dependencies, configuration, or decorators**. Creating beans for every `String`, enum, or value object bloats the object graph without improving modifiability.

## 15. Startup Failures and Fail-Fast Are Part of the Design

The composition root does more than wire objects; it catches **missing or conflicting configuration** before accepting requests.

| Issue | Typical symptom | Resolution |
| --- | --- | --- |
| Missing `SupportRequestStore` | `UnsatisfiedDependency` / `NoSuchBeanDefinition` | Activate the right profile / configure store |
| Two `SupportRequestStore` beans | `NoUniqueBeanDefinition` | `@Qualifier`, `@Primary`, or clearer ports |
| JDBC profile missing `DataSource` | Auto-config/startup failure | Supply managed JDBC URL, driver, and credentials |
| Two controllers on same route | Ambiguous mapping | Do not both component-scan and `@Bean`-register the same controller |
| Bean cycle `A ↔ B` | Circular dependency | Split responsibilities; do not overuse `@Lazy` |
| Bean requires missing secret | Configuration failure | Validate config, fail startup, never hard-code secrets |
| Transaction decorator without manager | Init or transaction execution error | Configure transaction manager and test with real DB |
| Memory repo used in production | Data lost on restart | Allow production adapters only via deployment config |

Never handle a missing-bean failure by catching an exception and instantiating an in-memory repository inside the controller. Doing so turns a **deployment misconfiguration** into silent data loss.

### Security Configuration Does Not Belong in the Core

Database passwords, token signing keys, broker credentials, and API keys must be managed by appropriate secret mechanisms—never hard-coded in `@Bean` methods or committed to the repository. The core does not need to know environment variable names holding secrets. Adapters receive pre-configured clients/services from bootstrap.

When beans depend on the network, **startup checks** can help, balanced against readiness/liveness: you do not always want to block the entire app from booting if an optional service is temporarily unreachable. Distinguish **required dependencies for the use case** from **optional dependencies with designed fallbacks**, rather than relying blindly on container defaults.

## 16. Testing the Use Case Without a Spring Container

The clearest payoff of keeping the container out of the use case is being able to **instantiate it directly** in tests. We do not need `@SpringBootTest`, a JDBC server, or fake HTTP requests to test `OpenSupportRequest` policies.

### 16.1. Observable Fake Repository

~~~java
// test/application/OpenSupportRequestTest.java
package example.application;

import example.domain.RequestStatus;
import example.domain.SupportRequest;
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import static org.junit.jupiter.api.Assertions.*;

class OpenSupportRequestTest {
    static final class RecordingStore
            implements SupportRequestStore {
        SupportRequest saved;

        @Override
        public void saveNew(SupportRequest request) {
            this.saved = request;
        }
    }

    private Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2026-01-10T10:20:30Z"),
            ZoneOffset.UTC
        );
    }

    @Test
    void createsOpenRequestWithInjectedClockAndId() {
        var store = new RecordingStore();
        RequestIdSource ids = () -> "SR-100";
        var useCase = new OpenSupportRequest(
            store, ids, fixedClock()
        );

        var output = useCase.open(
            new OpenSupportRequestCommand(
                "CUSTOMER-7", "  Invoice not received  "
            )
        );

        assertEquals("SR-100", output.requestId());
        assertEquals(
            Instant.parse("2026-01-10T10:20:30Z"),
            output.openedAt()
        );
        assertNotNull(store.saved);
        assertEquals("CUSTOMER-7", store.saved.customerId());
        assertEquals(
            "Invoice not received",
            store.saved.subject()
        );
        assertEquals(RequestStatus.OPEN, store.saved.status());
    }

    @Test
    void invalidSubjectDoesNotCallStore() {
        var store = new RecordingStore();
        var useCase = new OpenSupportRequest(
            store, () -> "SR-101", fixedClock()
        );

        assertThrows(IllegalArgumentException.class, () ->
            useCase.open(
                new OpenSupportRequestCommand(
                    "CUSTOMER-7", "   "
                )
            )
        );
        assertNull(store.saved);
    }
}
~~~

These tests **do not boot a container**. They prove the use case knows nothing about Spring, receives `Clock`/ID source via constructor, and writes data only when the domain factory accepts the input.

**Limits of fakes:** a `RecordingStore` does not prove real `INSERT` transactions, schemas/charsets, connection pools, or retries. Adapter tests against a real database or equivalent test environment are still required.

### 16.2. Testing Failing Dependencies

If the ID source produces a duplicate ID or JDBC saving fails, the port should throw a technical exception or return a typed failure per contract, and the use case **must not return a successful `OpenSupportRequestOutput`**. A test can configure the fake store to throw and assert the exception propagates to the outer boundary rather than being disguised as "invalid subject."

If the application returns `Result<Success, Failure>` instead of throwing exceptions, you still must separate **business rejections** from **infrastructure failures**. The container does not automatically convert a timeout error into a valid business result.

## 17. Testing the Composition Root Separately from Policy

After unit testing the use case, verify that **`@Bean` configuration wires the object graph properly**. A minimal Spring context can be used without starting an HTTP server.

### 17.1. Context Test with a Fake Repository

~~~java
// test/bootstrap/SupportRequestWiringTest.java
package example.bootstrap;

import example.application.OpenSupportRequestCommand;
import example.application.OpenSupportRequestInputBoundary;
import example.application.SupportRequestStore;
import example.adapters.persistence.InMemorySupportRequestStore;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import static org.junit.jupiter.api.Assertions.*;

class SupportRequestWiringTest {
    @Configuration(proxyBeanMethods = false)
    static class FakeStoreConfiguration {
        @Bean
        public SupportRequestStore testSupportRequestStore() {
            return new InMemorySupportRequestStore();
        }
    }

    @Test
    void coreAndControllerCanBeCreatedFromBeans() {
        try (var context =
                new AnnotationConfigApplicationContext()) {
            context.register(
                SupportRequestConfiguration.class,
                FakeStoreConfiguration.class
            );
            context.refresh();

            var useCase = context.getBean(
                OpenSupportRequestInputBoundary.class
            );
            var result = useCase.open(
                new OpenSupportRequestCommand(
                    "CUSTOMER-7", "Account login issue"
                )
            );

            assertNotNull(result.requestId());
            assertNotNull(result.openedAt());

            var store = (InMemorySupportRequestStore)
                context.getBean(SupportRequestStore.class);
            assertEquals(1, store.savedCount());
        }
    }
}
~~~

The test registers **`SupportRequestConfiguration`** and **`FakeStoreConfiguration`**. It **omits** `SupportRequestStoreConfiguration` (with profiles/JDBC), so only one `SupportRequestStore` bean exists. A plain `ApplicationContext` can instantiate the controller bean as a Java object, yet this test **does not** prove HTTP routing works: a separate MVC integration test is needed.

To test with deterministic IDs/time inside the Spring context, supply `@Primary` `Clock.fixed(...)` and fixed `RequestIdSource` beans in test configuration. That affects only bootstrap/tests without altering `OpenSupportRequest`.

### 17.2. Testing Missing or Duplicate Dependencies

The composition root must also handle misconfigurations:

- **No `SupportRequestStore`:** context refresh must fail at startup.
- **Two stores without qualifier/primary:** the container must report ambiguous injection instead of picking randomly.
- **No `RequestIdSource`:** fail fast rather than generating UUIDs inside the use case.
- **Bean A depends on B and B depends on A:** tests/linters must detect it and the team must fix the design.
- **Two controllers on the same route:** web-context integration tests detect ambiguous mapping.
- **`production` profile without JDBC infrastructure:** deployment/config tests must report a clear failure.

Never sprinkle `@Primary` casually just to turn a test green; justify why one implementation is the intentional default and appropriate for the environment.

### 17.3. Testing Through HTTP with the Container Wired

An HTTP integration test should verify:

1. Requests without valid principals/tokens cannot open requests.
2. Blank, too-short, or too-long subjects return 4xx per API contract.
3. Authenticated principals map to the right `customerId`; self-declared `customerId` fields in bodies are ignored.
4. Successful responses return `201` with `Location`/JSON per contract.
5. On repository failure, clients never receive `201` and never see stack traces/SQL in responses.
6. When using a transaction decorator, commit/rollback is confirmed by reading back from the database after the request.
7. No duplicate controllers on the same route or duplicate role beans cause scan-order fragility.

Do not use application unit tests to conclude authentication/route config works; conversely, do not rely on a single end-to-end test to verify every business invariant because diagnosing failures becomes slow.

## 18. Architecture Tests to Keep the Container Out of the Core

A test can forbid the core from depending on Spring, ORM, HTTP adapter, and bootstrap packages. ArchUnit example:

~~~java
// test/architecture/CoreIndependenceTest.java
package example.architecture;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;
import static com.tngtech.archunit.lang.syntax
    .ArchRuleDefinition.noClasses;

class CoreIndependenceTest {
    @Test
    void coreMustNotKnowContainerOrAdapters() {
        var rule = noClasses()
            .that().resideInAnyPackage(
                "example.domain..",
                "example.application.."
            )
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "com.fasterxml.jackson..",
                "example.adapters..",
                "example.bootstrap.."
            );

        rule.check(
            new ClassFileImporter().importPackages("example")
        );
    }
}
~~~

If the project uses CDI or Guice instead of Spring, forbid those DI container packages from the core according to the chosen isolation level. You do not have to forbid every third-party library mechanically; pure domain-supporting libraries can be acceptable when explicitly decided by the team and kept stable.

### Enforcing Dependencies in Module Builds

Stronger than package conventions is **excluding Spring dependencies from the compile classpath of application/domain**. Illustrative Gradle multi-module layout:

~~~text
support-domain
    -> JDK
support-application
    -> support-domain
support-adapters
    -> support-application + support-domain
    -> Spring MVC / Spring JDBC / database driver
support-bootstrap
    -> support-adapters + support-application
    -> Spring Boot runtime
~~~

Dependency direction examples:

~~~groovy
// support-application/build.gradle (illustrative)
plugins {
    id 'java-library'
}

dependencies {
    api project(':support-domain')
}
~~~

~~~groovy
// support-adapters/build.gradle (illustrative)
plugins {
    id 'java-library'
}

dependencies {
    implementation project(':support-application')
    implementation project(':support-domain')
    implementation 'org.springframework:spring-jdbc'
    implementation 'org.springframework:spring-webmvc'
}
~~~

~~~groovy
// support-bootstrap/build.gradle (illustrative)
dependencies {
    implementation project(':support-application')
    implementation project(':support-adapters')
    implementation 'org.springframework.boot:spring-boot-starter'
}
~~~

These Gradle snippets only **illustrate dependency direction** and are not sufficient to run an app because versions/BOMs, database drivers, validation, Spring Boot web starter, and complete build plugins are omitted. When applying them, declare dependencies and plugins according to your real project.

**Important:** if the application module imports Spring because a root build accidentally exports all dependencies to every module, module names protect nothing. Better that **the compiler cannot find `org.springframework` on the core's classpath**; architecture tests then act as a second line of defense.

### The Dependency Rule Does Not Mean Keeping the DI Container Away from Everything

The composition root is allowed to depend **in multiple directions** to wire everything together. It may know concrete repositories, controllers, and use cases. This controlled "impurity" at the entry point is intentional: instead of scattering `new` calls and technical config across use cases, we **concentrate assembly at one outer boundary**.

## 19. Code Review Checklist

| Question | Healthy sign | Sign to review |
| --- | --- | --- |
| How is the use case created? | Constructor accepts clear interfaces/JDK values | Calls `ApplicationContext.getBean` itself |
| What does the use case import? | Domain + application contracts + JDK | Spring `@Service`, `JdbcTemplate`, Hibernate `Session` |
| Where does the repository interface live? | Owned by application using domain types | Returns `JpaEntity` or Spring `Page` |
| Who chooses JDBC vs. in-memory? | Bootstrap/profile/config | `if (production)` inside the use case |
| Who decides `@Bean`/`@Qualifier`/`@Primary`? | Composition root | Core uses `@Qualifier`/`@Autowired` |
| What does the HTTP controller receive? | Input boundary | `new`s services or opens JDBC transactions itself |
| Where does `Principal` come from? | Verified security adapter | `customerId` read from self-declared body |
| Are `Clock`/ID source testable? | Inject `Clock.fixed` and fake ID source | Global `Instant.now()`/`UUID` calls hard to control |
| Do singletons hold request state? | No; dependencies are immutable/thread-safe | `currentUser`/`currentRequest` fields |
| Is the transaction boundary explicit? | Decorator/manager and integration tests | Scattered `@Transactional` with unclear commit |
| Do config errors fail fast? | Missing/duplicate beans caught immediately | Silent fallback to memory in production |
| Are both wiring and business logic tested? | Pure unit tests + context/integration tests | Only one giant `@SpringBootTest` |
| Are outward imports blocked? | Build graph/ArchUnit runs in CI | Relies only on folder naming conventions |

### A Sign of "Too Much Abstraction"

If a use case performs only pure arithmetic with no external capabilities, no lifecycle, and no need for substitution, inventing an interface for every helper and registering ten beans makes the system harder to understand. **A Composition Root does not require every object to be container-managed.** Prioritize abstractions at **boundaries between policy and independently varying details**.

## 20. Refactoring Process for a Container-Coupled Use Case

Suppose legacy code uses `@Service`, `@Autowired` repositories, pulls the user from `SecurityContextHolder`, and fetches another bean via `ApplicationContext`. To move toward strict isolation:

1. **Map the current dependency graph:** list all Spring classes, adapters, DTOs, and framework base classes imported by the use case.
2. **Separate responsibilities:** business logic in entities/use cases; HTTP/auth/parsing in controllers; SQL/ORM in repository adapters; wiring/selection in bootstrap.
3. **Extract meaningful ports:** `SupportRequestStore`, `RequestIdSource`, and genuinely needed external capabilities. Avoid generic interfaces with dozens of unrelated methods.
4. **Convert inputs/outputs to plain types:** never accept `HttpServletRequest`/`Authentication`, never return `ResponseEntity`/`JpaEntity`.
5. **Move dependencies to the constructor** and remove `@Autowired`, `ApplicationContext`, and `ServiceLocator` from the core.
6. **Move annotations/framework base classes** to adapters/DTOs or `@Bean` configuration; if the domain carries JPA `@Entity`, consider a separate persistence model and mapper.
7. **Create `@Bean` factories in the composition root**, registering implementations cleanly via profiles/qualifiers; never mask missing config with random fallbacks.
8. **Design a transaction decorator** or infrastructure boundary when a use case requires multi-write atomicity.
9. **Write pure unit tests** using fake ports, a fixed `Clock`, and deterministic IDs.
10. **Write context/integration tests** verifying wiring, security principals, commits, rollbacks, and profile-based bean selection.
11. **Enable architecture tests/build constraints** blocking Spring/JPA/adapters from appearing in the core.
12. **Refactor incrementally per use case**, comparing behavior and performance rather than changing frameworks, schemas, and business logic all at once.

You do not have to convert an entire legacy monolith in one shot. An entry point can continue using the full framework while new use cases are written cleanly and gradually replace legacy services. What must be preserved is **never dragging new technologies back into inner policies**.

## 21. Applied Exercise: Reserving a Workshop Seat

A training platform is building the **ReserveWorkshopSeat** feature. The team runs a Spring Boot web server, PostgreSQL, and an email-sending worker; next month they will add an internal staff CLI and switch from one email provider to another.

**Assumed** policies:

1. Authenticated participants submit a seat reservation command for an open workshop.
2. No more than **one seat per person per workshop** may be reserved.
3. Capacity must never be exceeded when two people reserve nearly simultaneously.
4. On success, both a **booking** and an **outbox message** for notification must be persisted.
5. If the worker receives the same message multiple times, it must not send two emails when policy requires once-only effect; appropriate idempotency or deduplication must be designed.
6. A closed or sold-out workshop returns a domain-meaningful rejection.
7. Never report reservation success if the database transaction does not commit.

Current code:

~~~java
// Legacy code example intentionally mixing multiple concerns.
@org.springframework.stereotype.Service
@org.springframework.transaction.annotation.Transactional
public class ReserveWorkshopSeatService {
    @org.springframework.beans.factory.annotation.Autowired
    private SomeJpaWorkshopRepository jpa;

    @org.springframework.beans.factory.annotation.Autowired
    private SomeEmailClient email;

    public String reserve(
            org.springframework.security.core.Authentication auth,
            String workshopId
    ) {
        var workshop = jpa.findById(workshopId)
            .orElseThrow();
        workshop.setRemainingSeats(
            workshop.getRemainingSeats() - 1
        );
        email.send(auth.getName(), "Seat reserved successfully");
        return "SUCCESS";
    }
}
~~~

### Practice Tasks

1. Identify at least **eight issues** regarding the Dependency Rule, business invariants, concurrency, transactions, and email sending in the class above.
2. Design the input/output contract of **`ReserveWorkshopSeatInputBoundary`** without `Authentication`, `HttpServletRequest`, `ResponseEntity`, or JPA types.
3. Propose two output ports: **`WorkshopReservationRepository`** and **`OutboxWriter`**; explain when both must participate in the **same transaction** and when a single unified port may be more convenient.
4. Design the `Workshop` domain with status/capacity policies plus the duplicate-per-user reservation rule. State what the database must enforce at write time.
5. Write a **`@Configuration/@Bean`** setup registering the pure use case with JDBC/JPA adapters; use `@Profile` to pick an in-memory adapter locally and PostgreSQL in production.
6. Design a Spring-managed **transaction decorator** without putting `@Transactional` in the use case.
7. Describe how a message worker adapter reads the outbox, calls the email provider via a gateway adapter, retries, and marks progress safely.
8. When adding the CLI, list which classes must be created and which should not require edits.
9. List unit tests, transaction/concurrency integration tests, bean wiring tests, and architecture tests.
10. Draft a short ADR: why choose Spring as the bootstrap container while excluding it from application?

### Architecture Hint

~~~mermaid
flowchart TD
    WEB["Web Controller"] --> IN["ReserveWorkshopSeatInputBoundary"]
    CLI["CLI Command Adapter"] --> IN
    IN --> USE["ReserveWorkshopSeat Use Case"]
    USE --> DOMAIN["Workshop Domain Policy"]
    USE --> REPO["WorkshopReservationRepository port"]
    USE --> OUTBOX["OutboxWriter port"]
    DBAD["Postgres Adapter"] -.->|implements| REPO
    DBAD2["Outbox DB Adapter"] -.->|implements| OUTBOX
    DBAD --> DB[("PostgreSQL")]
    DBAD2 --> DB
    WORKER["Outbox Worker"] --> EMAIL["EmailGateway adapter"]
    BOOT["Spring Composition Root"] --> WEB
    BOOT --> CLI
    BOOT --> USE
    BOOT --> DBAD
    BOOT --> DBAD2
    BOOT --> WORKER
~~~

The diagram clearly separates **the use case deciding whether reservation succeeds** from **infrastructure performing writes/sending**. In practice, the web server and worker/CLI can be **separate processes with separate composition roots**. A single web process does not always need to host both CLI and worker.

### One Clean Input/Output Option

~~~java
// application/ReserveWorkshopSeatInputBoundary.java
package example.workshop.application;

public interface ReserveWorkshopSeatInputBoundary {
    ReserveSeatResult reserve(ReserveSeatCommand command);
}
~~~

~~~java
// application/ReserveSeatCommand.java
package example.workshop.application;

public record ReserveSeatCommand(
        String authenticatedParticipantId,
        String workshopId,
        String requestId
) {}
~~~

~~~java
// application/ReserveSeatResult.java
package example.workshop.application;

public sealed interface ReserveSeatResult
    permits ReservationAccepted, ReservationRejected {}
~~~

~~~java
// application/ReservationAccepted.java
package example.workshop.application;

public record ReservationAccepted(
        String reservationId
) implements ReserveSeatResult {}
~~~

~~~java
// application/ReservationRejected.java
package example.workshop.application;

public record ReservationRejected(
        Reason reason
) implements ReserveSeatResult {
    public enum Reason {
        WORKSHOP_NOT_FOUND,
        WORKSHOP_CLOSED,
        SOLD_OUT,
        ALREADY_RESERVED
    }
}
~~~

**`requestId`** can serve as the command's idempotency key when the contract defines its origin, format, uniqueness, and scope; an arbitrary string must never be assumed to guarantee deduplication. The actor must come from a trusted principal, never from a self-declared message/body field.

### Transaction Explanation Hint

For the two write ports:

- If a command must **reserve a seat and write an outbox record or do neither**, both operations must share the same database transaction, or a higher-level port must define a single atomic operation by contract.
- A decorator in adapter/bootstrap can open a transaction around the use case; JDBC adapters participate in the same `DataSource`/transaction manager.
- If the email provider fails **after commit**, a committed booking cannot be rolled back. The outbox worker retries with idempotency/deduplication and reconciliation policy.
- If two requests reserve concurrently, the domain checks policy against a snapshot, while the database must enforce **unique participant/workshop** and **capacity** via constraints, locking, or conditional updates.
- If the transaction commits and the client times out, retries must check `requestId`/idempotency records to see if a prior result exists rather than blindly reserving a second seat.

### Multiple Composition Roots Hint

| Entry point | Inbound adapter | Dependencies to wire | Not needed |
| --- | --- | --- | --- |
| Web server | Spring MVC controller | Use case, SQL store, outbox, auth, presenter | Email worker running in a separate process |
| Staff CLI | Command-line parser | Use case, trusted identity context, SQL store, outbox | Spring MVC / HTTP servlet |
| Outbox worker | Scheduler / message polling | Outbox reader, `EmailGateway` adapter, retry/dedup | Web controller |
| Unit tests | No framework adapter | Use case, fake ports, fixed `Clock` | Spring context, real DB |

A use case can be reused if its input contract **does not bind to Spring `Authentication`** and its output contract **does not return `ResponseEntity`**. Different composition roots build the appropriate object graphs without altering domain policy.

### Minimal Testing Hint

| Test level | Evidence required |
| --- | --- |
| **Domain unit** | Never exceeds capacity, forbids duplicate reservations when disallowed, rejects `CLOSED` status |
| **Use case unit** | Proper actor/scope, proper port calls, never writes outbox when reservation fails |
| **Transaction integration** | Booking + outbox commit together or roll back together |
| **Concurrency integration** | Two requests racing for the last seat yield at most one success; no double booking for the same participant |
| **Container wiring** | `@Bean` input boundary receives production adapter under right profile; missing bean fails fast |
| **Web/security integration** | Unauthenticated → 401, principal cannot be spoofed via body |
| **Worker integration** | Duplicate messages, email provider timeouts, retry/dedup and status updates |
| **Architecture** | Domain/application do not import Spring, JDBC, JPA, adapters, or bootstrap |

**Highest-value aspect of the exercise:** do not merely swap `@Service` for `@Bean` while leaving SQL and email inside the use case. Move **dependencies into ports**, place concrete implementations in adapters, preserve transaction/authorization/idempotency semantics, and verify wiring with tests.

## 22. Takeaways

**A Dependency Injection Container is a tool of the Composition Root, not a dependency of the use case.** Use cases should accept needed contracts and values via constructor, depending solely on domain/application/JDK. Spring `@Configuration`/`@Bean`, `@Profile`, `@Qualifier`, HTTP controllers, transaction managers, and concrete adapters belong in the outer ring; they construct the object graph and supply implementations at runtime.

Good configuration **picks the right adapter, sets the right scope, avoids request state in singletons, never hides bean errors, protects transactions/commits, and keeps service locators and framework types out of the core**. Unit tests prove policies without a container; context/integration tests prove wiring and infrastructure work; architecture tests enforce the **Dependency Rule**.

When changing frameworks, databases, delivery channels, or DI containers, the composition root and adapters can change. **Business policies in entities and use cases remain intact**—which is the core goal of Clean Architecture.
