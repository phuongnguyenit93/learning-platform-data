# Keeping Framework Annotations and Base Classes Out of the Core When Strict Isolation Is the Goal

## Learning Objectives

After this lesson, learners can:

1. Distinguish **source code dependencies** from **runtime calls** and explain why framework annotations or base classes inside the domain/application can violate Clean Architecture's strict isolation goal.
2. Identify annotations from HTTP, DI, persistence, transaction, security, serialization, and message brokers; decide **which ring owns** each mechanism.
3. Design domain entities, input boundaries, output ports, and use cases **without importing Spring, JPA, Hibernate, or Jackson**, while using frameworks fully in interface adapters and infrastructure.
4. Move `@Service`, `@Transactional`, `@Entity`, `@PreAuthorize`, `@JsonProperty`, `@KafkaListener`, and framework inheritance out of the core using composition roots, adapters, decorators, and mappers.
5. Evaluate practical constraints: proxies and self-invocation, transactions/commits, validation, lazy loading, security, exception translation, and the feasibility of multiple deployment mechanisms.
6. Design pure domain/use-case tests, infrastructure integration tests, and architecture tests to **detect inward-violating dependencies automatically**.

## 1. What does strict isolation mean?

In the Clean Architecture module, the goal is to **separate business policy from UI, databases, and frameworks** according to the **Dependency Rule**. The core contains entities, value objects, business policies, use cases, and the contracts that use cases genuinely need. Outer rings implement those contracts using concrete technologies.

**Strict isolation** means that a change driven by infrastructure choices—swapping Spring MVC for another HTTP stack, replacing an ORM, changing a serialization library, or switching message brokers—does not force domain entities and application use cases to change source code just to keep compiling.

For example, a method deciding **whether a member card may be suspended** does not need to know:

- Whether the request arrived via REST, CLI, or Kafka.
- Whether the Dependency Injection container is Spring, Guice, or manual initialization code.
- Whether the card lives in PostgreSQL, MongoDB, or a data service.
- Whether the method is invoked through a Spring AOP proxy.
- Whether the result will be converted into a `ResponseEntity` or a queue message.

Frameworks are **not bad**. They are powerful tools for handling transport, persistence, dependency injection, and cross-cutting concerns. The problem is **placing tool details inside the policy-owning core** when a project has chosen a strict level of independence.

### A very practical question

> If we remove Spring, JPA, Jackson, and all SDKs from the domain/application module's classpath, does that module still compile and run business-policy unit tests?

Under strict isolation, the answer should be **yes**. That is a more concrete check than generic claims like "the code has interfaces" or "classes live in a `domain` package."

### Not every annotation belongs to a framework

Java has built-in language/JDK annotations such as `@Override`, `@Deprecated`, and `@FunctionalInterface`. They do **not** make the domain depend on Spring or persistence. What must be checked is **which library owns the annotation** and what runtime/build/lifecycle requirements come with it, rather than reacting solely to the `@` character.

Conversely, a standard **`jakarta.persistence`** or **`jakarta.validation`** annotation may not depend directly on Spring, yet still couples source code to an API outside the JDK. If the goal is a domain module with zero framework/persistence/validation dependencies, those still need to live outside or be replaced with pure logic/domain types.

## 2. Annotations and base classes that commonly sneak into the core

| Technology/mechanism | Examples | When placed in domain/use case | Appropriate place under strict isolation |
| --- | --- | --- | --- |
| **Dependency Injection** | `@Component`, `@Service`, `@Autowired` | Core must know container/scanning | Composition root, bootstrap, bean factory |
| **HTTP framework** | `@RestController`, `@PostMapping`, `@RequestBody` | Use case knows routes and transport | Controller/inbound adapter |
| **Persistence** | `@Entity`, `@Id`, `@OneToMany`, `@Version` | Domain entity is governed by ORM schema/lifecycle | JPA row, persistence adapter |
| **Transaction** | `@Transactional` | Core knows transaction framework and proxies | Transactional adapter/decorator |
| **Security** | `@PreAuthorize`, `AuthenticationPrincipal`, `SecurityContextHolder` | Business policy relies on runtime security framework | HTTP/security adapter; resource access stays in use case |
| **Serialization** | `@JsonProperty`, `@JsonIgnore`, `JsonNode` | Domain bears JSON API and versioning concerns | DTO, mapper, HTTP/message adapter |
| **Framework-integrated validation** | `@Validated`, `@NotBlank`, `@Valid` | Core is tied to validation machinery outside the JDK | Transport DTO/adapter; domain protects its own invariants |
| **Message/batch/scheduler** | `@KafkaListener`, `@Scheduled`, `@EventListener` | Use case becomes a concrete consumer/scheduler | Message listener, scheduled job adapter |
| **Retry/cache/metrics** | `@Retryable`, `@Cacheable`, `@Timed` | Infrastructure strategies mix with policy | Decorator, adapter, infrastructure |
| **Framework base classes** | `AbstractAggregateRoot`, `ResponseEntityExceptionHandler` | Domain or use case must inherit infrastructure types | Dedicated adapter; core uses composition |

Some annotation names can originate from multiple libraries. Always check the **actual imports**. For example, `@Transactional` has Spring and Jakarta variants; both are technical choices in a context where the core must remain unaware of transaction APIs.

### Base classes often create even stronger coupling than annotations

Example:

~~~java
// Unsuitable for a strictly isolated domain core.
import org.springframework.data.domain.AbstractAggregateRoot;

public class MemberCard
        extends AbstractAggregateRoot<MemberCard> {
    // Business state and behavior...
}
~~~

The domain class now directly depends on a Spring Data base class to register events. It cannot inherit from another superclass because Java supports **only single direct class inheritance**. A framework base class can carry state, lifecycle-meaningful methods, and runtime requirements; it is no longer pure metadata.

A framework interface can create similar coupling—for example, a domain class that **`implements UserDetails`** from Spring Security. Switching from `extends` to `implements` **does not fix** the dependency direction: the domain still imports a framework interface.

## 3. Dependency placement diagram

~~~mermaid
flowchart LR
    WEB["Spring MVC / Auth controller"] --> IN["SuspendMemberCardInputBoundary"]
    IN -.->|implemented by| UC["SuspendMemberCard"]
    UC --> DOM["MemberCard / CardStatus"]
    UC --> PORT["MemberCardRepository port"]
    SQL["JDBC/JPA adapter"] -.->|implements| PORT
    SQL --> DB[("Database")]
    PRES["HTTP presenter / response mapper"] --> IN
    BOOT["Spring @Configuration"] --> WEB
    BOOT --> UC
    BOOT --> SQL
~~~

The diagram above is simplified to illustrate **source code relationships and wiring**: the use case implements the input boundary owned by the application; the repository adapter implements the output port owned by the application; bootstrap knows concrete implementations to wire dependencies.

The **runtime flow**, meanwhile, can proceed as follows:

~~~text
HTTP request
   -> @RestController
   -> SuspendMemberCardInputBoundary
   -> SuspendMemberCard (application use case)
   -> MemberCardRepository interface
   -> JdbcMemberCardRepositoryAdapter (@Repository)
   -> JDBC -> Database
   <- port result
   <- use case result
   -> HTTP presenter -> JSON response
~~~

An interactor calling an adapter that runs in the outer ring **does not mean** the interactor's source code imports the adapter class. This is **Dependency Inversion**: the core defines the contract, and the composition root supplies the implementation.

### Example package or module structure

~~~text
member-domain/
  MemberCard.java
  CardStatus.java
  CardNotSuspendable.java

member-application/
  SuspendMemberCardInputBoundary.java
  SuspendMemberCard.java
  SuspendCardResult.java
  MemberCardRepository.java
  LoadedMemberCard.java

member-adapters/
  web/SuspendCardController.java
  web/SuspendCardHttpPresenter.java
  persistence/JdbcMemberCardRepositoryAdapter.java
  persistence/MemberCardJpaRow.java

member-bootstrap/
  MemberModuleConfiguration.java
  ApplicationMain.java
~~~

Package/module names are illustrative. What matters is the **import graph and right to change**, not having exactly four directories. A small application can start with packages in a single project, then split into separate build modules when stronger enforcement is needed.

## 4. End-to-end problem: suspending a member card

A membership system has a **SuspendMemberCard** operation. Illustrative business assumptions:

1. The caller must be authenticated and may only suspend a card they own.
2. Only a card in **ACTIVE** status can transition to **SUSPENDED** via this use case.
3. A **CLOSED** card cannot be reactivated via suspension; **SUSPENDED** must not be treated as a fresh success unless the product explicitly specifies idempotency.
4. Clients must not directly edit `ownerId`, status, or version via the HTTP body.
5. If the card's status/version changed between reading and writing, prevent overwriting the newer state.
6. Only return success once the update is confirmed under the transaction boundary.

These are **illustrative policies**, not mandatory laws for every card system. They clarify responsibilities:

| Concern | Where it belongs |
| --- | --- |
| Valid token, route, and JSON body | Authentication middleware/controller |
| Who owns this card? | Use case/domain policy |
| Can an ACTIVE card be suspended? | Domain entity |
| Loading card and checking version on write | Repository port + persistence adapter |
| SQL/driver/transactions | Infrastructure/persistence adapter |
| HTTP 200, 404, 409, and messages | Presenter/controller |
| Wiring concrete implementations | Composition root |

Not every application needs a framework to execute these rules. We will build the **domain/application in plain Java 17**, then add Spring in the outer ring.

## 5. Domain core free of framework annotations

### 5.1. Card status

~~~java
// member-domain/CardStatus.java
package member.domain;

public enum CardStatus {
    ACTIVE,
    SUSPENDED,
    CLOSED
}
~~~

~~~java
// member-domain/CardNotSuspendable.java
package member.domain;

public final class CardNotSuspendable
        extends RuntimeException {
    public CardNotSuspendable() {
        super("CARD_NOT_SUSPENDABLE");
    }
}
~~~

`CardNotSuspendable` extends the JDK's **`java.lang.RuntimeException`**, not a Spring base class. Using a dedicated exception or a pure Result type are both valid; what matters is reflecting the business reason without depending on HTTP 409.

### 5.2. Entity protecting its invariants

~~~java
// member-domain/MemberCard.java
package member.domain;

import java.util.Objects;

public final class MemberCard {
    private final String id;
    private final String ownerId;
    private final CardStatus status;

    public MemberCard(
            String id,
            String ownerId,
            CardStatus status
    ) {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()) {
            throw new IllegalArgumentException(
                    "INVALID_CARD_IDENTITY"
            );
        }
        this.id = id;
        this.ownerId = ownerId;
        this.status = Objects.requireNonNull(status);
    }

    public MemberCard suspend() {
        if (status != CardStatus.ACTIVE) {
            throw new CardNotSuspendable();
        }
        return new MemberCard(
                id, ownerId, CardStatus.SUSPENDED
        );
    }

    public String id() { return id; }
    public String ownerId() { return ownerId; }
    public CardStatus status() { return status; }
}
~~~

This class:

- Has no `@Entity`, `@Service`, `@Component`, `@JsonProperty`, `@PreAuthorize`, or `@Transactional`.
- Does not pull Spring, JPA, Jackson, or JDBC onto the domain module's classpath.
- Opens no sessions, reads no security context, and sends no HTTP responses.
- Has no public setters allowing a controller to change `CLOSED` back to `ACTIVE`.
- Can be instantiated and tested independently with Java/JUnit.

In the example, `suspend` returns **a new immutable `MemberCard`**. A project may use a mutable entity with guarded methods; business invariants and dependency direction are the focus. Using records or immutable objects is not what defines Clean Architecture by itself.

### Avoid "framework-base entities" even when business methods are right

~~~java
// Unsuitable if member-domain must compile
// independently of JPA and Spring.
@jakarta.persistence.Entity
public class MemberCard
        extends org.springframework.data.domain
                .AbstractAggregateRoot<MemberCard> {

    @jakarta.persistence.Id
    private String id;

    // ...
}
~~~

Even if the entity has a valid `suspend` method, the domain module is now coupled to the framework and Spring Data's domain-event mechanism. A pragmatic project can make that choice; however, it should **not** simultaneously claim the domain is completely ORM/framework-independent.

## 6. Application defines input boundary and repository port

The application core needs card data along with its **storage version** and a conditional write operation. It does not need to know the `@Version` annotation or the infrastructure's transaction type.

~~~java
// member-application/LoadedMemberCard.java
package member.application;

import member.domain.MemberCard;
import java.util.Objects;

public record LoadedMemberCard(
        MemberCard card,
        long version
) {
    public LoadedMemberCard {
        Objects.requireNonNull(card);
        if (version < 0) {
            throw new IllegalArgumentException(
                    "INVALID_CARD_VERSION"
            );
        }
    }
}
~~~

~~~java
// member-application/MemberCardRepository.java
package member.application;

import java.util.Optional;

public interface MemberCardRepository {
    Optional<LoadedMemberCard> findById(String cardId);

    // True only when ID/version/status conditions all match
    // and the operation has a committed postcondition per contract.
    boolean suspendIfVersionMatches(
            String cardId,
            long expectedVersion
    );
}
~~~

~~~java
// member-application/SuspendCardResult.java
package member.application;

public enum SuspendCardResult {
    SUSPENDED,
    CARD_NOT_FOUND,
    NOT_OWNER,
    NOT_SUSPENDABLE,
    CONCURRENT_CHANGE
}
~~~

~~~java
// member-application/SuspendMemberCardInputBoundary.java
package member.application;

public interface SuspendMemberCardInputBoundary {
    SuspendCardResult execute(
            String cardId,
            String authenticatedOwnerId
    );
}
~~~

**These are application-owned interfaces, records, and enums.** No `JpaRepository`, `ResponseEntity`, Spring `Pageable`, web framework `Principal`, or `EntityManager` appears in their signatures.

### Use case handles permissions and business decisions

~~~java
// member-application/SuspendMemberCard.java
package member.application;

import member.domain.CardNotSuspendable;
import member.domain.MemberCard;

public final class SuspendMemberCard
        implements SuspendMemberCardInputBoundary {

    private final MemberCardRepository cards;

    public SuspendMemberCard(MemberCardRepository cards) {
        this.cards = cards;
    }

    @Override
    public SuspendCardResult execute(
            String cardId,
            String authenticatedOwnerId
    ) {
        var loaded = cards.findById(cardId);
        if (loaded.isEmpty()) {
            return SuspendCardResult.CARD_NOT_FOUND;
        }

        LoadedMemberCard snapshot = loaded.orElseThrow();
        MemberCard original = snapshot.card();

        if (!original.ownerId().equals(authenticatedOwnerId)) {
            return SuspendCardResult.NOT_OWNER;
        }

        MemberCard suspended;
        try {
            suspended = original.suspend();
        } catch (CardNotSuspendable ex) {
            return SuspendCardResult.NOT_SUSPENDABLE;
        }

        boolean saved = cards.suspendIfVersionMatches(
                suspended.id(),
                snapshot.version()
        );
        return saved
                ? SuspendCardResult.SUSPENDED
                : SuspendCardResult.CONCURRENT_CHANGE;
    }
}
~~~

Here `suspend` enforces the **domain policy** and produces the new state prior to writing; the repository persists the change via a conditional operation. Because the example entity is immutable and the transition only changes `ACTIVE` to `SUSPENDED`, the code uses the identity from the new object without passing the whole object into the repository. If a business workflow involves multiple related fields, the port should be extended to accept **domain-decided data** and persist it atomically.

**Limitation:** the repository method is explicitly named **`suspendIfVersionMatches`**, so the SQL adapter knows the target status `SUSPENDED`. That is a simple choice because the operation has only one fixed transition. For larger flows, the port should receive the domain-decided state/aggregate rather than re-encoding multiple transition rules inside SQL.

The use case does not read a thread-local `SecurityContextHolder` to find the user, does not open a transaction with `TransactionTemplate`, and is not annotated with `@Service` in the application module. The composition root constructs the instance via its constructor.

### Ownership and state are not redundant checks

Checking `ownerId` is an **authorization rule for the use case**. Middleware can authenticate identity and block general roles, yet cannot automatically know whether the caller owns *this specific card*. Checking `ACTIVE -> SUSPENDED` is a **domain invariant**. Both must hold even when the use case is invoked from a CLI or a trusted message consumer.

## 7. Persistence adapters can freely use Spring, JDBC, and JPA

When the goal is strict isolation, **forbidding framework dependencies in the core does not mean forbidding frameworks across the entire system**. Adapters are precisely where we can leverage full driver, ORM, annotation, transaction, and query optimization features.

### 7.1. Illustrative storage schema

~~~sql
CREATE TABLE member_cards (
    id VARCHAR(64) PRIMARY KEY,
    owner_id VARCHAR(64) NOT NULL,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_member_card_status
        CHECK (status IN ('ACTIVE', 'SUSPENDED', 'CLOSED')),
    CONSTRAINT ck_member_card_version
        CHECK (version >= 0)
);

CREATE INDEX idx_member_cards_owner_id
ON member_cards (owner_id);
~~~

This is an illustrative schema: a production environment needs migration plans, foreign keys, indexes, and appropriate data constraints. **Database constraints protect data at the storage layer; domain methods protect behavioral meaning.** The two mechanisms complement rather than fully replace each other.

### 7.2. Adapter implementing the repository port with Spring JDBC

~~~java
// member-adapters/persistence/JdbcMemberCardRepositoryAdapter.java
package member.adapters.persistence;

import member.application.LoadedMemberCard;
import member.application.MemberCardRepository;
import member.domain.CardStatus;
import member.domain.MemberCard;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Optional;

@Repository
public class JdbcMemberCardRepositoryAdapter
        implements MemberCardRepository {
    private final JdbcTemplate jdbc;

    public JdbcMemberCardRepositoryAdapter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<LoadedMemberCard> findById(String cardId) {
        List<LoadedMemberCard> rows = jdbc.query(
            "SELECT id, owner_id, status, version " +
            "FROM member_cards WHERE id = ?",
            (rs, rowNum) -> {
                var card = new MemberCard(
                    rs.getString("id"),
                    rs.getString("owner_id"),
                    CardStatus.valueOf(rs.getString("status"))
                );
                long version = rs.getLong("version");
                if (rs.wasNull()) {
                    throw new IllegalStateException(
                        "INVALID_STORED_CARD_VERSION"
                    );
                }
                return new LoadedMemberCard(card, version);
            },
            cardId
        );
        return rows.stream().findFirst();
    }

    @Override
    @Transactional
    public boolean suspendIfVersionMatches(
            String cardId,
            long expectedVersion
    ) {
        int affected = jdbc.update(
            "UPDATE member_cards " +
            "SET status = ?, version = version + 1 " +
            "WHERE id = ? AND version = ? AND status = ?",
            "SUSPENDED",
            cardId,
            expectedVersion,
            "ACTIVE"
        );
        if (affected > 1) {
            throw new IllegalStateException(
                "UNEXPECTED_AFFECTED_ROW_COUNT"
            );
        }
        return affected == 1;
    }
}
~~~

In the adapter:

- `@Repository` lets Spring manage the bean and translate persistence exceptions as configured.
- `@Transactional` governs the data operation's transaction in the outer ring.
- `JdbcTemplate` handles SQL, parameter binding, and `ResultSet` mapping.
- `CardStatus.valueOf` restores known codes; unrecognized data raises a technical error rather than silently defaulting to `ACTIVE`.
- **Conditional UPDATE on status and version** protects against concurrent requests reading the same record.

In a large codebase, the mapper can be a separate class to test null fields, legacy enums, and data types. This snippet is concise and omits logging, migrations, or retries.

### 7.3. Mind the commit boundary

A `@Transactional` method on an adapter usually runs under a Spring proxy. For a transaction owned by that proxy, commit happens when the external call through the proxy finishes. However, if the adapter **participates in a larger outer transaction**, `true` may be returned before the outer transaction's final commit.

Therefore, the contract "true means permanently committed" holds only if the **actual transaction boundary** guarantees it. When a use case has multiple writes that must share a transaction, place the transaction boundary in an outer orchestration decorator or a unit-of-work abstraction; do not treat each repository call returning `true` as proof the entire workflow has committed.

**Conflict case:** two transactions read version 7 concurrently. Only the update matching `version = 7` and `status = ACTIVE` transitions the status to `SUSPENDED` and increments `version`; the other sees 0 rows or a lock/timeout error depending on DBMS behavior. Classify properly: 0 rows is a conflict per contract; a database/timeout error is an **infrastructure incident** to handle separately, never disguised as `NOT_SUSPENDABLE`.

### 7.4. When using JPA, `@Entity` still stays in the adapter

~~~java
// member-adapters/persistence/MemberCardJpaRow.java
package member.adapters.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "member_cards")
public class MemberCardJpaRow {
    @Id
    @Column(name = "id")
    private String id;

    @Column(name = "owner_id")
    private String ownerId;

    @Column(name = "status")
    private String status;

    @Version
    @Column(name = "version")
    private long version;

    protected MemberCardJpaRow() {}

    public String id() { return id; }
    public String ownerId() { return ownerId; }
    public String status() { return status; }
    public long version() { return version; }
}
~~~

This is an **alternative persistence option** to the JDBC adapter above, not meant to be used simultaneously. The JPA row has a no-arg constructor and ORM annotations; the domain `MemberCard` remains a pure `final` class free from JPA's proxy/hydration requirements.

A `JpaMemberCardRepositoryAdapter` maps **`MemberCardJpaRow -> MemberCard`**, validating enum, identity, and version before returning to the application. On write, the adapter manages the managed entity, `@Version`, or conditional update in the proper transaction.

**Do not merely move annotations while letting ORM objects cross the port.** If `MemberCardRepository` returns `MemberCardJpaRow` or `javax.persistence.Query`, the application remains framework-bound. A proper boundary covers **both data types and runtime behavior**, not just where `@Entity` lives.

### 7.5. Lazy loading must not leak into the domain

For complex aggregates, an ORM can create proxies or lazy collections. If a use case receives an object with a lazy collection and calls a method after the session closes, it can throw a lazy initialization exception; if the session stays open until the presenter, presentation can trigger extra queries implicitly.

Under strict isolation:

1. The persistence adapter eagerly loads the data needed for **business invariants**.
2. The mapper builds a complete domain aggregate per contract (or a read projection for listings).
3. The use case holds no `Session`/`EntityManager` and does not require "Open Session in View."
4. The presenter does not invoke repositories/ORMs while formatting responses.

If a mapper constructs an aggregate missing a critical relation, separating models will not save you. The repository contract must specify **which data is sufficient** for sound domain decisions.

## 8. `@RestController` and response mapping live outside the application

Spring MVC acts as an **inbound adapter**. It turns HTTP requests into use-case inputs and turns application results into HTTP responses.

### 8.1. Presenter/response mapper speaks only HTTP

~~~java
// member-adapters/web/SuspendCardHttpPresenter.java
package member.adapters.web;

import member.application.SuspendCardResult;
import org.springframework.http.ResponseEntity;
import java.util.Map;

public final class SuspendCardHttpPresenter {
    public ResponseEntity<Map<String, String>> toHttp(
            String cardId,
            SuspendCardResult result
    ) {
        return switch (result) {
            case SUSPENDED -> ResponseEntity.ok(
                Map.of("cardId", cardId, "status", "SUSPENDED")
            );
            case CARD_NOT_FOUND, NOT_OWNER ->
                ResponseEntity.status(404).body(
                    Map.of("code", "CARD_NOT_FOUND")
                );
            case NOT_SUSPENDABLE ->
                ResponseEntity.status(409).body(
                    Map.of("code", "CARD_NOT_SUSPENDABLE")
                );
            case CONCURRENT_CHANGE ->
                ResponseEntity.status(409).body(
                    Map.of("code", "CONCURRENT_CHANGE")
                );
        };
    }
}
~~~

Choosing 404 for `NOT_OWNER` in this example is a **decision to hide card existence**. Some APIs return 403 when authenticated but unauthorized; align with product requirements. The application knows neither `ResponseEntity` nor 404.

### 8.2. Spring MVC controller calls only the input boundary

~~~java
// member-adapters/web/SuspendCardController.java
package member.adapters.web;

import member.application.SuspendMemberCardInputBoundary;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import java.security.Principal;
import java.util.Map;

@RestController
public class SuspendCardController {
    private final SuspendMemberCardInputBoundary useCase;
    private final SuspendCardHttpPresenter presenter =
        new SuspendCardHttpPresenter();

    public SuspendCardController(
            SuspendMemberCardInputBoundary useCase
    ) {
        this.useCase = useCase;
    }

    @PostMapping("/v1/member-cards/{cardId}/suspend")
    public ResponseEntity<Map<String, String>> suspend(
            @PathVariable String cardId,
            Principal principal
    ) {
        if (principal == null) {
            return ResponseEntity.status(401).body(
                Map.of("code", "UNAUTHENTICATED")
            );
        }
        if (cardId == null || cardId.isBlank()
                || cardId.length() > 64) {
            return ResponseEntity.badRequest().body(
                Map.of("code", "INVALID_CARD_ID")
            );
        }

        // principal.getName() must be configured as a stable,
        // verified actorId, not a display name.
        var result = useCase.execute(
            cardId, principal.getName()
        );
        return presenter.toHttp(cardId, result);
    }
}
~~~

The controller carries `@RestController`, `@PostMapping`, and `@PathVariable` **right where they belong, in the outer ring**. It checks route syntax, uses the `Principal` supplied by authentication middleware, and never calls JDBC/`EntityManager` directly.

What is still required in a real system:

- Spring Security must configure routes, authenticate tokens/sessions, and map principals reliably; **`Principal.getName()` is not the business `ownerId` by default** in every security setup.
- `@AuthenticationPrincipal` or a dedicated adapter can extract the subject/`actorId`; keep `SecurityContext`/JWT types inside the web adapter.
- The controller can accept DTOs and Bean Validation at the HTTP tier, but must never bind JSON directly to a JPA entity.
- Authentication and **resource-specific** authorization are two different things: a route requiring login does not prove the user owns `cardId`.
- A global exception handler should map infrastructure/validation errors to public error codes without exposing stack traces or SQL to clients.

### 8.3. HTTP DTO/serialization annotations do not enter the domain

If an endpoint requires a suspension reason, define a separate DTO:

~~~java
// member-adapters/web/SuspendCardRequest.java
package member.adapters.web;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;

public record SuspendCardRequest(
        @JsonProperty("reason")
        @NotBlank String reason
) {}
~~~

This snippet is an **illustrative DTO extension**, not yet used in the current `SuspendMemberCard` use case. If `reason` becomes a business condition, the adapter must convert the string into a **validated application/domain type** and extend the input boundary and policy accordingly; merely adding `@NotBlank` on the controller is not enough.

On a web DTO, `@JsonProperty` or `@NotBlank` serves the HTTP contract. Placing them directly on `MemberCard` to "reuse data types" couples the domain to serialization/validation libraries and risks exposing disallowed fields.

## 9. Composition root replaces `@Service` inside use cases

A common temptation:

~~~java
// Violates strict isolation.
@org.springframework.stereotype.Service
public class SuspendMemberCard {
    // ...
}
~~~

A single `@Service` annotation makes a core use case **compile-dependent on Spring Context**. It then fails the test "remove Spring libraries from domain/application and the core still builds."

There is no need to turn the use case into a Spring bean with an annotation. The **composition root** can register a plain class with the container.

~~~java
// member-bootstrap/MemberModuleConfiguration.java
package member.bootstrap;

import member.application.MemberCardRepository;
import member.application.SuspendMemberCard;
import member.application.SuspendMemberCardInputBoundary;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemberModuleConfiguration {
    @Bean
    public SuspendMemberCardInputBoundary suspendMemberCard(
            MemberCardRepository repository
    ) {
        return new SuspendMemberCard(repository);
    }
}
~~~

Spring can instantiate `MemberCardRepository` by component-scanning the `@Repository` class in the adapter. The bean factory constructs the plain `SuspendMemberCard` and exposes the input boundary. The controller injects that interface.

At this point:

~~~text
member-domain       -> JDK
member-application  -> member-domain + JDK
member-adapters     -> member-application/domain + Spring/JDBC/JPA
member-bootstrap    -> both interfaces + implementations + Spring
~~~

**Important note:** the success of this technique does not rely on `@Bean` magic. The essence is **where concrete dependencies are known** and that the **core only receives dependencies through constructors/interfaces**. Without Spring, bootstrap can still be written as:

~~~java
var repository = new SomeJdbcRepositoryAdapter(dataSource);
var useCase = new SuspendMemberCard(repository);
var controller = new SomeHttpController(useCase);
~~~

This is **wiring pseudocode**, where `Some...` classes represent implementations outside the core. Policy inside `SuspendMemberCard` needs no edits when changing the instantiation mechanism.

### Do not use a service locator inside the domain

A way to "dodge" annotations while keeping infrastructure coupling:

~~~java
// Anti-pattern: domain/use case fetches beans from the container itself.
public final class SuspendMemberCard {
    public void execute(String id) {
        var repository = SpringContextHolder
            .getBean(MemberCardRepository.class);
        // ...
    }
}
~~~

This code hides dependencies from the constructor, relies on a Spring-style service locator, and is hard to test. **Hiding imports behind a static helper does not turn a design into Dependency Inversion.**

## 10. `@Transactional`: moving the annotation is not enough—the transaction boundary must be right

**Transactions** are easily misunderstood because a use case needs atomicity, yet the core does not necessarily need to know the *technology* managing transactions.

### 10.1. When a single repository operation is self-contained and atomic

In the `SuspendMemberCard` example, the adapter uses a conditional `UPDATE` to change status and version. A single-row `UPDATE` is typically atomic at the database level; `@Transactional` on the adapter can manage the required transaction. For a use case with only one write like this, that may be sufficient.

However, when a use case must **write two aggregates, an audit record, and an outbox in the same commit**, having each repository open an independent transaction is **not enough**. If writing the audit succeeds and updating the card fails, the system may leave an inconsistent trail.

### 10.2. Transaction decorator in the outer ring

One option is to create a decorator **implementing the input boundary itself** and wrapping the entire use case invocation in a transaction. The core still imports no `@Transactional`:

~~~java
// member-adapters/transactions/TransactionalSuspendCard.java
package member.adapters.transactions;

import member.application.SuspendCardResult;
import member.application.SuspendMemberCardInputBoundary;
import org.springframework.transaction.annotation.Transactional;

public class TransactionalSuspendCard
        implements SuspendMemberCardInputBoundary {
    private final SuspendMemberCardInputBoundary delegate;

    public TransactionalSuspendCard(
            SuspendMemberCardInputBoundary delegate
    ) {
        this.delegate = delegate;
    }

    @Override
    @Transactional
    public SuspendCardResult execute(
            String cardId, String authenticatedOwnerId
    ) {
        return delegate.execute(cardId, authenticatedOwnerId);
    }
}
~~~

When using this decorator, the composition root registers the decorator as the final input boundary rather than the bare use case:

~~~java
// member-bootstrap/MemberModuleConfiguration.java
package member.bootstrap;

import member.application.MemberCardRepository;
import member.application.SuspendMemberCard;
import member.application.SuspendMemberCardInputBoundary;
import member.adapters.transactions.TransactionalSuspendCard;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemberModuleConfiguration {
    @Bean
    public SuspendMemberCardInputBoundary suspendMemberCard(
            MemberCardRepository repository
    ) {
        return new TransactionalSuspendCard(
            new SuspendMemberCard(repository)
        );
    }
}
~~~

The two `@Configuration` examples in Section 9 and here are **mutually exclusive alternatives**; do not declare two beans with the same name in one application. The decorator class becomes a Spring bean so Spring's transaction proxy can apply its annotation when called via the proxy from the controller.

**Caution:** the specific transaction manager and proxies must be configured properly. Internal calls within the same class (self-invocation) can **bypass the transaction proxy** in proxy-based mode. Catching an infrastructure error and turning it into a normal return value inside a transaction can also keep the framework from rolling back unless rollback is explicitly configured/marked. Real rollback/commit conditions must be integration-tested, not assumed merely from seeing `@Transactional` in a file.

### 10.3. Concurrency errors and when to report success

- A transaction can flush SQL successfully and still fail at commit.
- Optimistic lock exceptions may only surface during flush/commit, not when invoking the domain method.
- If an adapter participates in the decorator's transaction, a `SAVED` result from the port may only mean "the write statement executed"; a **success response** may only be emitted after the transaction wrapper returns normally through the proxy.
- To send messages/emails after commit, use an outbox/event relay or appropriate guarantee mechanism; never send "suspended successfully" from a `@PreUpdate` callback.

Simply moving `@Transactional` from the use case to any outer class does not prove proper isolation. **Transaction placement is a data-consistency decision**, while the annotation is merely the mechanism implementing that decision.

## 11. `@PreAuthorize` and security details: keeping the boundary clean

Spring Security supports intercepting requests via filter chains and method security. Under strict isolation, types like **`Authentication`**, **`SecurityContext`**, **`GrantedAuthority`**, JWT claims, sessions, and `@PreAuthorize` should be handled in adapters or security layers outside the core.

For example, a web adapter can use:

~~~java
// member-adapters/web/SuspendCardController.java
// Fragment illustrating an enhancement to the Section 8 controller.
@org.springframework.security.access.prepost
    .PreAuthorize("isAuthenticated()")
@org.springframework.web.bind.annotation.PostMapping(
    "/v1/member-cards/{cardId}/suspend"
)
public org.springframework.http.ResponseEntity<?> suspend(
        @org.springframework.web.bind.annotation.PathVariable
        String cardId,
        java.security.Principal principal
) {
    // Parse input and call SuspendMemberCardInputBoundary.
    throw new UnsupportedOperationException(
        "Illustrative adapter fragment only"
    );
}
~~~

This is an **annotation-illustrating fragment**, not a second method to merge into the sample controller. In a real product, Spring Security must be enabled and method security configured; an isolated annotation does not replace authentication configuration.

More importantly, distinguish:

- **Authenticated:** who is calling? Token verification and principal mapping belong to the security/inbound adapter.
- **Authorized to act on this card:** does the card's `ownerId` match the caller? A rule of the **application use case** or domain policy.
- **Authorized to view which fields:** the use case selects allowed data; the presenter formats it per the API contract.

Putting `@PreAuthorize` with a SpEL expression querying the database directly on a domain entity couples the core to Spring Security and risks tying authorization to proxy-based invocation. **A plain Java call in tests, CLI, or batch jobs will not automatically trigger a method-security proxy.** Critical permission policies must not live solely in an HTTP route annotation if multiple channels invoke the use case.

### Using security frameworks while keeping the application pure

If permissions are more complex than comparing `ownerId`, the application can define a port:

~~~java
// member-application/CardAccessPolicy.java
package member.application;

public interface CardAccessPolicy {
    boolean canSuspend(String actorId, String cardId);
}
~~~

An outer-ring implementation can call an identity service or policy engine. However, **do not create a port for every trivial check**; if `ownerId` is already on the entity and the rule is simply that the owner may act, a direct comparison in the use case is clear enough.

If the policy must read permissions from an external source, the contract should return a **decision meaningful to the use case**, not `Authentication`, `PermissionEvaluator`, or a Spring-specific exception.

## 12. Listeners, schedulers, and events: annotations in inbound/outbound adapters

A listener consuming messages from Kafka or RabbitMQ, a `@Scheduled` job, or an HTTP endpoint are all **entry points** to the system if they trigger a use case. They are not the place to store business policy.

### 12.1. `@KafkaListener` belongs in the message adapter

~~~java
// member-adapters/messaging/SuspendCardListener.java
package member.adapters.messaging;

import member.application.SuspendMemberCardInputBoundary;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class SuspendCardListener {
    private final SuspendMemberCardInputBoundary useCase;
    private final TrustedCommandDecoder decoder;

    public SuspendCardListener(
            SuspendMemberCardInputBoundary useCase,
            TrustedCommandDecoder decoder
    ) {
        this.useCase = useCase;
        this.decoder = decoder;
    }

    @KafkaListener(topics = "member-card-suspend-commands")
    public void onMessage(String payload) {
        var command = decoder.verifyAndDecode(payload);
        useCase.execute(command.cardId(), command.actorId());
    }
}
~~~

**`TrustedCommandDecoder`** is an adapter component assumed to verify the producer, signature, or required delegation guarantees before supplying `actorId`. You cannot trust an arbitrary `actorId` string inside a message merely because it came from a broker. In a real system, add idempotency, offset/ack handling, retry/dead-letter policies, and business-result handling per consumer contract.

If an **automated system job** issues the command without an individual owner, do not sneak a `"SYSTEM"` string into a use case meant only for cardholders suspending their own cards. Define a **separate use case/permission** for system tasks or an explicit policy model.

### 12.2. `@Scheduled` in an adapter with its own dedicated use case

~~~java
// member-adapters/scheduler/ExpiryJob.java
package member.adapters.scheduler;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ExpiryJob {
    private final ExpireMemberCardsInputBoundary useCase;

    public ExpiryJob(ExpireMemberCardsInputBoundary useCase) {
        this.useCase = useCase;
    }

    @Scheduled(cron = "0 0 2 * * *")
    public void run() {
        useCase.expireDueCards();
    }
}
~~~

This is a fragment for **another use case**, `ExpireMemberCardsInputBoundary`, illustrating annotation placement. Cron depends on the scheduler's timezone and operational policy; the business rule for "when a card expires" must be defined separately in the domain/application, not inferred from the server's cron expression. In multi-instance deployments, prevent duplicate execution if the job triggers non-idempotent side effects.

### 12.3. Domain events are not Spring `ApplicationEvent`s

The domain can produce a pure event:

~~~java
// member-domain/MemberCardSuspended.java
package member.domain;

import java.time.Instant;

public record MemberCardSuspended(
        String cardId,
        Instant occurredAt
) {}
~~~

An event should express a **confirmed business fact**, without importing `ApplicationEventPublisher` or `@EventListener`. An outbound adapter can publish the event as a message after the transaction commits, or record it in an outbox within the same transaction for asynchronous dispatch.

Do not send emails/messages directly from a domain entity just because "an event is handy here." The domain decides **what happened**, the application/transaction boundary decides how to guarantee side effects, and the adapter decides **which technology sends it**.

### 12.4. `@EventListener` and `AFTER_COMMIT`

Spring supports event callbacks and transaction listeners in the outer ring. They are useful, provided you understand their durability limits:

- An **after-commit** callback can still fail if the process stops or the broker fails; it does not automatically guarantee final message delivery.
- Sending before commit can notify users about an action that subsequently rolls back.
- For business flows requiring guaranteed dispatch, store an outbox record in the same transaction and run a relay/retry mechanism with consumer deduplication.
- Event handlers must be tested against real transactions rather than assuming an annotation magically creates exactly-once delivery.

## 13. Base classes: when is inheritance acceptable, and when should you use composition?

Annotations generally attach metadata to a class, whereas a **base class** carries code, state, hooks, and extension constraints. Inheriting a framework class in the domain can alter the **programmatic identity of an entity**.

### 13.1. Inheritance patterns that should not enter a strictly isolated core

~~~java
// Direct framework dependency in domain:
class MemberCard extends
    org.springframework.data.domain.AbstractAggregateRoot<MemberCard> {
    // ...
}

// Also couples domain to the security framework:
class MemberUser
    implements org.springframework.security.core.userdetails.UserDetails {
    // ...
}
~~~

Both cases prevent the domain module from compiling once the corresponding Spring dependencies are removed. If the goal is just a small CRUD monolith and the team **accepts** the coupling, they can be used; however, that is no longer **strict isolation** as targeted in this lesson.

### 13.2. Replacing inheritance with inner interfaces and adapters

Instead of having `MemberCard` extend `AbstractAggregateRoot` just to hold events:

~~~java
// member-domain/DomainEvent.java
package member.domain;

public interface DomainEvent {}
~~~

~~~java
// member-domain/MemberCardSuspendedEvent.java
package member.domain;

import java.time.Instant;

public record MemberCardSuspendedEvent(
        String cardId, Instant occurredAt
) implements DomainEvent {}
~~~

The use case can receive events or a result carrying events and persist them to an outbox through an **application-defined port**. The persistence adapter uses Spring Data, `@Entity`, and JPA transactions to save them. A Spring event publisher or message broker in an adapter handles dispatch. The domain no longer depends on `AbstractAggregateRoot`.

`MemberCardSuspendedEvent` here is a **variant** of `MemberCardSuspended` shown in Section 12, adding the `DomainEvent` marker interface. In a real project, pick **one** consistent event model—do not emit two identical-meaning events merely because two examples used slightly different names.

This **does not require** every domain entity to maintain its own list of events. You can return events from business methods or construct them in the use case after conditions pass. Choose the pattern matching the desired lifecycle and consistency guarantees.

### 13.3. Framework base classes are allowed in adapters

~~~java
// member-adapters/web/ApiExceptionHandler.java
package member.adapters.web;

import org.springframework.web.servlet.mvc.method.annotation
    .ResponseEntityExceptionHandler;
import org.springframework.web.bind.annotation.ControllerAdvice;

@ControllerAdvice
public class ApiExceptionHandler
        extends ResponseEntityExceptionHandler {
    // Maps transport/validation errors to HTTP responses.
}
~~~

Here, extending Spring MVC's base class is **appropriate** because the class lives in the HTTP adapter. Likewise, a repository adapter can extend/implement Spring Data interfaces inside the persistence package, as long as the application only sees its own repository port.

### 13.4. Using JDK types is not "framework leakage"

Domain entities may use `java.lang.Object`, records, enums, `java.time.Instant`, `java.util.Optional`, or JDK exceptions when semantics fit. The Dependency Rule does not ask you to rewrite the JDK into homegrown abstractions.

Evaluate **which way dependencies point and which technology changes force edits**. Creating a wrapper around `List`, `String`, or `Instant` out of fear of "library dependency" is rarely helpful unless the domain genuinely needs a rich value object.

## 14. Validation, caching, retry, and observability: boundaries go beyond HTTP and DB

Infrastructure annotations are tempting because they take a single line of code, yet their impact can exceed appearances.

| Mechanism | Example annotations | What belongs to application/domain | What belongs to adapter/infrastructure |
| --- | --- | --- | --- |
| **Validation** | `@Valid`, `@NotBlank` | Entity/VO invariants and use-case rules | DTO parsing/schema, HTTP error messages |
| **Caching** | `@Cacheable` | Required level of data consistency | Cache keys, TTL, eviction, provider |
| **Retry** | `@Retryable` | Whether operation may repeat, idempotency | Backoff, jitter, timeouts, circuit breaker |
| **Metrics** | `@Timed` | What a business outcome means | Instrumentation, traces, metric labels |
| **Security** | `@PreAuthorize` | Who may act on a specific resource | Tokens, principals, framework guards |
| **Transaction** | `@Transactional` | Required atomic postconditions | Transaction manager and proxies |
| **Serialization** | `@JsonProperty` | Application data model | JSON field naming and API versioning |

### 14.1. Caching must not alter the meaning of results

One read use case may tolerate data that is a few seconds stale; another requires **read-your-writes** immediately after commit. Putting `@Cacheable` directly on an application method out of habit can return stale data and violate a contract invisible to the core.

Specify the consistency level the application needs, then place caching in a testable repository decorator or query adapter. Cache keys must include **actor/tenant scope** for private data; a shared cache keyed only by `cardId` can leak information if authorization is not checked beforehand.

### 14.2. Retries must account for idempotency

An HTTP adapter may retry a **read** on timeout; retrying a **payment/transfer** command with uncertain side effects can duplicate operations without an idempotency key and reconciliation workflow.

Thus, moving `@Retryable` outside the core is not enough by itself. The port contract must state **when retries are allowed**, what the postconditions are, and which errors can be handled by policy.

### 14.3. Logging/tracing must not leak personal data

Metrics/tracing annotations in adapters should record latency, status codes, and correlation IDs; avoid putting tokens, addresses, payment details, or private fields into high-cardinality metric labels. In the domain, prefer explicit data/results over relying on a global logging framework to make business decisions.

## 15. Testing the core and verifying dependency direction

Strict isolation is not merely a coding style guideline. We can **verify it automatically**.

### 15.1. Domain unit tests without starting Spring

~~~java
// test/member/domain/MemberCardTest.java — JUnit 5
package member.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MemberCardTest {
    @Test
    void activeCardCanBeSuspended() {
        var active = new MemberCard(
            "CARD-1", "USER-1", CardStatus.ACTIVE
        );

        var suspended = active.suspend();

        assertEquals(CardStatus.ACTIVE, active.status());
        assertEquals(CardStatus.SUSPENDED, suspended.status());
        assertEquals(active.id(), suspended.id());
        assertEquals(active.ownerId(), suspended.ownerId());
    }

    @Test
    void closedCardCannotBeSuspended() {
        var closed = new MemberCard(
            "CARD-2", "USER-2", CardStatus.CLOSED
        );

        assertThrows(CardNotSuspendable.class, closed::suspend);
    }

    @Test
    void identityCannotBeEmpty() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new MemberCard(
                "", "USER-3", CardStatus.ACTIVE
            )
        );
    }
}
~~~

These tests use JUnit as the test runner, yet **`member-domain` does not import Spring**. The test framework is a test-scope dependency; it does not become a production dependency of the domain classes. That is an important distinction when analyzing imports.

### 15.2. Application tests with a fake repository

~~~java
// test/member/application/SuspendMemberCardTest.java
package member.application;

import member.domain.CardStatus;
import member.domain.MemberCard;
import org.junit.jupiter.api.Test;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;

class SuspendMemberCardTest {
    @Test
    void wrongOwnerDoesNotWrite() {
        var writes = new AtomicInteger();
        MemberCardRepository fake = new MemberCardRepository() {
            public Optional<LoadedMemberCard> findById(String id) {
                return Optional.of(new LoadedMemberCard(
                    new MemberCard(
                        "CARD-1", "OWNER-1", CardStatus.ACTIVE
                    ), 7
                ));
            }

            public boolean suspendIfVersionMatches(
                    String id, long version
            ) {
                writes.incrementAndGet();
                return true;
            }
        };

        var result = new SuspendMemberCard(fake).execute(
            "CARD-1", "ATTACKER"
        );
        assertEquals(SuspendCardResult.NOT_OWNER, result);
        assertEquals(0, writes.get());
    }

    @Test
    void conflictDoesNotReportSuccess() {
        MemberCardRepository fake = new MemberCardRepository() {
            public Optional<LoadedMemberCard> findById(String id) {
                return Optional.of(new LoadedMemberCard(
                    new MemberCard(
                        "CARD-1", "OWNER-1", CardStatus.ACTIVE
                    ), 7
                ));
            }

            public boolean suspendIfVersionMatches(
                    String id, long version
            ) {
                assertEquals("CARD-1", id);
                assertEquals(7, version);
                return false;
            }
        };

        var result = new SuspendMemberCard(fake).execute(
            "CARD-1", "OWNER-1"
        );
        assertEquals(SuspendCardResult.CONCURRENT_CHANGE, result);
    }
}
~~~

Tests using fakes cannot prove that real `UPDATE` statements enforce concurrency. They confirm the application **decides correctly** given the port's defined outcomes. Proving infrastructure requires separate tests.

### 15.3. Architecture tests with ArchUnit

A rule for a Java project split into `member.domain`, `member.application`, and `member.adapters`:

~~~java
// test/member/architecture/CoreDependencyTest.java
package member.architecture;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax
        .ArchRuleDefinition.noClasses;

class CoreDependencyTest {
    @Test
    void coreMustNotDependOnFrameworksOrAdapters() {
        var rule = noClasses()
            .that().resideInAnyPackage(
                "member.domain..",
                "member.application.."
            )
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "jakarta.validation..",
                "com.fasterxml.jackson..",
                "member.adapters..",
                "member.bootstrap.."
            );

        var classes = new ClassFileImporter()
            .importPackages("member");
        rule.check(classes);
    }
}
~~~

This example rule enforces a **strictly isolated core module**. With Java 17/ArchUnit, configure package imports and test dependencies to fit your project layout. If a codebase intentionally permits certain annotations in the core, adjust the rule **deliberately** and record an ADR; do not simply disable the test when violations appear.

An additional set of rules can:

- Forbid the **domain from depending on the application**; the application may depend on the domain.
- Forbid the application from importing controller/persistence DTOs or SDKs.
- Forbid the domain from implementing security framework interfaces.
- Forbid input/output ports from returning `ResultSet`, `ResponseEntity`, `JpaEntity`, or ORM-specific `Page` types.
- Check dependencies between **build modules**, not just packages.

### 15.4. Isolation directly at the build/module boundary

In a multi-module project, a desirable dependency layout:

~~~text
member-domain
    (JDK + genuinely required pure dependencies)

member-application
    -> member-domain

member-adapters
    -> member-application, member-domain
    -> Spring MVC, Spring JDBC/JPA, Jackson, broker SDK

member-bootstrap
    -> all modules needed to run
    -> Spring Boot runtime
~~~

If `member-domain` can still import Spring because all dependencies are declared globally at the root, **ArchUnit/import rules** remain helpful. Even better, keep the core classpath **free of Spring/JPA** so the compiler itself enforces the boundary.

You do not have to add build modules just to look architecturally pure; in a small monolith, package rules and build tests can provide reasonable guarantees.

### 15.5. Integration tests remain mandatory for Spring and databases

For adapters/infrastructure, verify:

| Test category | Cases to verify |
| --- | --- |
| **Spring wiring** | Controller receives the proper input boundary and repository implementation |
| **HTTP/security** | Missing token -> 401, invalid body/route -> 400, principal maps to correct `actorId` |
| **Business authorization** | User A cannot suspend User B's card even when authenticated |
| **Repository mapping** | ACTIVE/version 7 row maps to valid `MemberCard`; unknown status codes are caught |
| **Concurrency** | Two transactions using the same version result in at most one update |
| **Rollback** | Mid-transaction failure leaves no partial updates |
| **Transaction decorator** | Calling through the Spring proxy genuinely opens/commits/rolls back transactions |
| **ORM if used** | Hydration, lazy loading, `@Version`, field access match provider behavior |
| **Messaging** | Duplicate commands or redeliveries cause no unintended side effects |
| **Observability** | No tokens/PII logged in error traces or responses |

A passing `@SpringBootTest` **does not replace** pure domain tests: it can mask a core depending on Spring when everything sits on the classpath. Conversely, passing pure domain unit tests do not prove Spring proxies or database transactions are wired correctly.

## 16. Trade-offs: strict isolation is not the sole goal

A project may intentionally choose a **less strict** level of isolation if abstraction costs outweigh benefits in that context. For instance, a small CRUD application with a fixed ORM and minimal business rules might accept `@Entity` directly on application models.

**However, when the requirement is "strict isolation,"** framework annotations and base classes should not live in the domain/application. That is an **architectural constraint to uphold**, not a personal preference to quietly relax.

### Trade-off matrix

| Criterion | Strict isolation (pure core) | Allowing frameworks in core |
| --- | --- | --- |
| Swapping framework/ORM | Mostly adapter/bootstrap edits | May require editing entities/use cases |
| Pure builds and unit tests | Core tests run without frameworks | May require framework dependencies/config |
| Wiring/mapper code | Typically more | Typically shorter initially |
| Transaction/lifecycle | Explicit via adapter/decorator | Easy to leverage annotations/proxies, but tighter coupling |
| Domain invariants | Controlled creation and active guards | Must guard against ORM hydration/setters/callbacks |
| Reusing use case from CLI/messaging | Straightforward with pure input contracts | May depend on web context/proxies without discipline |
| Initial learning curve | Requires understanding ports, DI, composition root | Easier for teams already familiar with one framework |
| Import enforcement | Explicitly enforced via build/ArchUnit | Requires accepting and managing exceptions |
| Speed for small CRUD | May involve extra boilerplate | Often faster when sticking to one stack |
| Long-term maintenance risk | Mapper/wiring volume can grow | Framework details can spread widely |

There is no rule saying "Clean Architecture always requires an interface for every class." Create **boundaries only where independent change or policy protection matters**. A pure Value Object or business function does not need an interface just to "fit the pattern."

### Signs that strict isolation pays off

- The system is expected to have multiple channels: web, mobile API, CLI, event consumers.
- Domain models have complex invariants, multiple use cases, and a long lifespan.
- Changing the ORM, database, broker, or framework is plausible.
- Separate teams maintain domain and infrastructure on different release cadences.
- Fast policy tests without containers/databases are required.
- Architecture/compliance rules require automated proof.

### Questions worth recording in an ADR

1. Are domain/application modules permitted to import any Spring/Jakarta Persistence APIs?
2. Should build artifacts be split so the core builds outside a server?
3. At **what scope** is transaction atomicity guaranteed?
4. Where does input identity come from, and where are resource permissions checked?
5. Are domain events permitted to depend on a framework's event bus?
6. When adding a CLI or Kafka adapter, does the use case have to change?
7. Can extra mapping/wiring overhead be reduced via tooling or clear conventions?
8. Which tests prove both **dependency direction and runtime behavior**?

Do not record decisions merely as "frameworks must be a detail" and let every developer interpret it differently. A short ADR with CI-enforced import rules is far more effective.

## 17. Procedure for extracting a framework-coupled use case

Suppose the codebase currently has:

~~~java
// Anti-pattern: use case is simultaneously a Spring service,
// JPA repository consumer, and HTTP-aware handler.
@org.springframework.stereotype.Service
public class SuspendMemberCardService {
    private final SomeSpringDataRepository jpa;

    @org.springframework.transaction.annotation.Transactional
    public org.springframework.http.ResponseEntity<?> suspend(
            org.springframework.security.core.Authentication auth,
            String cardId
    ) {
        var entity = jpa.findById(cardId).orElseThrow();
        entity.setStatus("SUSPENDED");
        return org.springframework.http.ResponseEntity.ok().build();
    }
}
~~~

In this illustration, `SomeSpringDataRepository` is an infrastructure dependency. The design couples to Spring Data, transactions, security, and HTTP while failing to enforce ownership and state preconditions clearly. **Do not just move annotations**: move the underlying responsibilities properly.

### Incremental migration roadmap

1. **Document current behavior:** which endpoints call it, what cancellation/suspension conditions apply, who is authorized, what error codes exist, and what transaction scope is active.
2. **Create a pure use case contract** taking `cardId` and `authenticatedActorId` and returning `SuspendCardResult`; remove `Authentication`/`ResponseEntity`.
3. **Extract domain policy** into `MemberCard.suspend`; ensure no public setters break invariants.
4. **Create the `MemberCardRepository` port** with the data and postconditions actually needed, rather than passing `JpaRepository` into the application.
5. **Wrap the existing repository in an adapter** mapping ORM entity <-> domain; guard version/status at commit.
6. **Move authentication mapping into the controller/security adapter**, letting the presenter handle HTTP status and JSON.
7. **Register the use case in `@Configuration`/`@Bean`** instead of `@Service` in the core.
8. **Move `@Transactional`** to the adapter or a transaction decorator at the right atomic scope; test rollback, optimistic locking, and self-invocation.
9. **Move `@JsonProperty`/`@Entity`/`@KafkaListener`/`@Scheduled` and base classes** into corresponding DTOs, row models, or adapters.
10. **Enable architecture tests**, then progressively strip remaining infrastructure imports from the core.
11. **Run before/after integration tests** comparing responses, database state, query counts, exception translation, and performance.

You do not need to convert every entity at once. Extracting **high-risk or frequently changing use cases** one at a time limits blast radius. Avoid changing the framework, schema, public API version, and business policy simultaneously unless strictly necessary.

### When an existing entity already uses `@Entity`

A safer refactoring path than deleting annotations immediately:

- Keep the existing annotated class as **`MemberCardJpaRow`** in the adapter package.
- Create a pure domain `MemberCard` with factories/constructors guarding invariants.
- Add a row -> domain mapper and conditional write mapping.
- Switch the use case to its own repository port, keeping JPA rows inside the adapter.
- Check legacy/null/enum data and test optimistic locking against the database.
- Remove old code only after all call sites have migrated and sufficient tests pass.

If using an ORM with many relationships, plan for lazy loading, cascades, orphan removal, transactions, and collection mapping. Merely renaming `@Entity` to `Row` and copying the entire graph can cause N+1 queries or alter persistence semantics.

## 18. Anti-patterns and how to spot them during code review

| Sign | Why is it risky under strict isolation? | What to use instead? |
| --- | --- | --- |
| Domain entity has `@Entity`/`@Table`/`@Version` | Core imports persistence API; ORM lifecycle dictates model | Separate persistence row and mapper |
| Use case has `@Service`/`@Component` | Core requires Spring DI | `@Bean` in composition root |
| Use case has `@Transactional` | Transaction framework/proxy enters policy | Outer transaction decorator |
| Entity extends `AbstractAggregateRoot` | Single inheritance locked to Spring Data | Pure domain events + outbox/adapter |
| Domain implements `UserDetails` | Domain knows security framework | Separate principal/`UserDetails` adapter |
| Core returns `ResponseEntity`/`HttpStatus` | Coupled to HTTP transport | Application result + presenter |
| Core uses `@JsonProperty`/`JsonNode` | Coupled to JSON format/serializer | API DTO + mapper |
| Core uses `@KafkaListener`/`@Scheduled` | Use case depends on broker/scheduler | Listener/job calling input boundary |
| Fetching beans directly from `ApplicationContext` | Service locator hides dependencies | Constructor injection via ports |
| Controller calls `JpaRepository` instead of use case | Business rules scatter into HTTP | Controller only maps and calls input port |
| Use case calls `EntityManager`/`JdbcTemplate` | Core knows query/transaction mechanics | Repository/gateway output port |
| Domain publishes emails directly | Side effect lacks clear commit/retry semantics | Output port, outbox, and adapter |
| ORM errors mapped arbitrarily to business errors | Masks infrastructure failures | Error classification at adapter/boundary |
| "Pure domain" yet lazy proxies leak through port | Runtime dependency remains | Map to fully loaded pure model |
| Unit tests require `@SpringBootTest` just to instantiate an entity | Core still tied to context/framework | Instantiate pure entities/VOs directly |
| Using a Spring `BaseUseCase` for everything | Inheritance spreads framework across all use cases | Small interfaces + decorators/composition |
| Stripping all annotations while class still imports SDKs | Still violates dependency direction | Check import graph + contract types |

### Claims to avoid

- **"Just one `@Service` is not a meaningful dependency."** At runtime it may have little impact, yet the domain/application still compiles against the annotation's API. If the criterion is *zero framework dependencies*, that is a concrete violation.
- **"Not using Spring in the domain means not using Spring Boot."** False: Spring Boot can power all adapters/bootstrap while keeping the core completely pure.
- **"Just delete `@Transactional` from the use case and we're done."** False: transaction boundaries/rollback must still be right; removing it without replacing the mechanism can break atomicity.
- **"Having interfaces guarantees Clean Architecture."** False if core interfaces return framework types like `Pageable`, `EntityManager`, `ResponseEntity`, or carry framework annotations.
- **"All annotations are dangerous."** False: JDK annotations like `@Override` create no Spring dependency. Library annotations in **adapters** are legitimate tools.
- **"The domain may never use any third-party library."** Not every library is a framework or infrastructure. Using a pure library for specialized computation can be an acceptable choice; evaluate dependency direction, stability, license, lifecycle, and the project's isolation target.

## 19. Practice exercise: approving room bookings

A training system has an **ApproveRoomBooking** feature. Legacy code puts all logic in a single Spring class:

~~~java
@org.springframework.stereotype.Service
@org.springframework.transaction.annotation.Transactional
public class ApproveRoomBookingService
        extends SomeFrameworkBaseService {

    private final SomeJpaBookingRepository repository;
    private final SomeMessagePublisher publisher;

    public ApproveRoomBookingService(
            SomeJpaBookingRepository repository,
            SomeMessagePublisher publisher
    ) {
        this.repository = repository;
        this.publisher = publisher;
    }

    public String approve(String bookingId) {
        var booking = repository.findById(bookingId).orElseThrow();
        booking.setStatus("APPROVED");
        publisher.publish("ROOM_BOOKING_APPROVED");
        return "Approved";
    }
}
~~~

Business assumptions:

1. Only users with a facility manager role may approve.
2. The booking must be in **PENDING** status and the room must still be available.
3. Successful approval updates the status while controlling concurrent bookings.
4. A notification must be emitted after the update is committed; the broker may be unavailable.
5. The same command may arrive again due to timeouts or message redelivery.

### Practice tasks

1. List at least **six framework dependencies/concerns** in the old class and identify which parts violate strict isolation.
2. Design a **`RoomBooking` domain** with an `approve()` behavior guarding `PENDING` status, along with appropriate permission/room-availability checks.
3. Create **`ApproveRoomBookingInputBoundary`** and a **`RoomBookingRepository` port** free of `@Entity`, `JpaRepository`, `ResponseEntity`, or `Authentication`.
4. Propose a **Spring MVC controller**, **JPA/JDBC adapter**, **message publisher adapter**, **presenter**, and **composition root**.
5. Choose where to place the transaction boundary; explain why you must not publish the "approved" message before DB commit and assume the broker transaction will roll back together with the DB.
6. Design an outbox or post-commit notification guarantee mechanism; state how retries and idempotency keys are handled.
7. Write unit tests without Spring for the domain/use case; integration tests for concurrency, transactions, mapping, Spring proxies, and message redelivery.
8. Write an architecture rule preventing domain/application from importing Spring, JPA, Hibernate, Jackson, and adapters.
9. Describe the trade-off if the project chooses to have the `RoomBooking` domain extend `AbstractAggregateRoot` instead of keeping pure events.

### Reference solution outline

**The domain** holds identity, status, approval invariants, and room availability checks per defined policy. **The use case** receives a verified actor from the input boundary, checks permissions, orchestrates repository/availability ports, and determines the business outcome. **The persistence adapter** uses JPA/JDBC to ensure a booking is approved only when status and version match; if multiple bookings compete for the same room, design an appropriate constraint/locking or atomic reservation check rather than reading "room available" and writing in two separate transactions.

**The controller** converts transport and principal into inputs; **the presenter** maps outcomes to JSON/status codes; **the composition root** injects implementations. Framework annotations live only in these outer layers. **A transaction decorator** wraps a unit of work that must commit together, while an **outbox** stores pending notifications inside the DB transaction and an outer worker dispatches them to the broker; consumers must tolerate duplicate messages.

If choosing `AbstractAggregateRoot` in the domain, the project must accept that the domain module depends on Spring Data and may not build independently without the framework. If strict isolation is required, choose pure domain events over a framework base class.

## 20. End-of-lesson checklist

Before calling a design **strictly isolated**, verify:

1. Domain entities and VOs **do not import** Spring, JPA, Hibernate, Jackson, broker SDKs, or framework base classes.
2. Application use cases know only **the domain and inner-owned interfaces/DTOs**.
3. No `@Service`/`@Transactional`/`@PreAuthorize`/`@Cacheable` exists in core production code.
4. `@RestController`/`@RequestMapping`/`@KafkaListener`/`@Scheduled` belong to inbound adapters.
5. `@Entity`/`@Table`/`@Version`/ORM mappings and JDBC drivers belong to persistence adapters.
6. Transport DTOs keep `@JsonProperty`/`@Valid` and framework-specific shapes in the outer ring.
7. The composition root constructs use cases via constructors/bean registration; no service locator in the core.
8. Transactions/rollbacks and optimistic concurrency are tested against a real DB and proxy.
9. Resource authorization remains enforced by the use case/policy even when HTTP routes have guards.
10. Read models/aggregates returned across ports contain no lazy proxies or ORM session dependencies required for domain behavior.
11. Domain events, idempotency, and outbox provide guarantees matching notification requirements.
12. Domain/application unit tests run fast **without starting the framework**; integration tests verify adapters.
13. Architecture tests or the build graph enforce the **Dependency Rule** automatically in CI.
14. When pragmatic exceptions exist, an ADR documents their scope, risks, and conditions for revisiting.

## Key Takeaways

**When strict isolation is the goal, framework annotations and base classes must stay outside the domain/application core.** The core owns policies, behaviors, input boundaries, output ports, and business-meaningful types; adapters use Spring MVC, JPA/JDBC, security, serialization, transactions, messaging, and infrastructure utilities to fulfill those contracts. The composition root wires implementations without coupling the core to a container.

Stripping annotations is only the first step. Keep **pure contract types, leak-free ORM lifecycles, properly scoped transactions/commits, trusted security sources, and tests that block inward-violating dependencies**. When these conditions are protected under the **Dependency Rule**, the system can swap frameworks, interfaces, or infrastructure while keeping business policy stable.
