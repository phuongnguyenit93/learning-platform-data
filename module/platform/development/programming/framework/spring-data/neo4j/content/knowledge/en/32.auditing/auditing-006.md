# Retrieving the Actor from Synchronous or Reactive Security Context

Spring Data Neo4j (SDN) can automatically populate the entity creator and modifier through `@CreatedBy` and `@LastModifiedBy`. To know who is performing the operation, auditing needs an auditor provider. In applications using Spring Security, that provider typically reads `Authentication` from `SecurityContextHolder` in synchronous flows or from `ReactiveSecurityContextHolder` in reactive flows.

These two context retrieval models work differently. Imperative applications use `AuditorAware<T>` returning `Optional<T>`; reactive applications use `ReactiveAuditorAware<T>` returning `Mono<T>`. Choosing the right SPI lets SDN record the user's identity while saving mapped nodes or relationships, without having to pass the actor's name through every repository method.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer via node entities, relationships, repositories, and Cypher. Examples use a `Document` entity to record creator, modifier, and change timestamps, then implement auditors for both Spring MVC and WebFlux.

## 1. What Is an Auditor in Spring Data Auditing?

An auditor is the user or process performing a write operation. Spring Data defines two SPIs for applications to supply that identity:

| Infrastructure | SPI | Return Type | Spring Security Context Source |
|---|---|---|---|
| Synchronous (imperative) | `AuditorAware<T>` | `Optional<T>` | `SecurityContextHolder` |
| Reactive | `ReactiveAuditorAware<T>` | `Mono<T>` | `ReactiveSecurityContextHolder` |

The type `T` must be compatible with the type of properties annotated with `@CreatedBy` and `@LastModifiedBy`. For example, if the entity stores user IDs as `String`, declare `AuditorAware<String>` or `ReactiveAuditorAware<String>`.

General processing flow:

```mermaid
flowchart TD
    A[Request authenticated by Spring Security] --> B[Authentication]
    B --> C{Application type}
    C -->|Imperative| D[SecurityContextHolder]
    C -->|Reactive| E[ReactiveSecurityContextHolder]
    D --> F[AuditorAware]
    E --> G[ReactiveAuditorAware]
    F --> H[SDN auditing callback]
    G --> H
    H --> I[Populate CreatedBy / LastModifiedBy]
    I --> J[Persist entity to Neo4j]
```

Auditing records who performed an operation. It does not decide whether that user has permission to modify the entity; authorization must still be enforced at the security and business layers.

## 2. Declaring Audit Fields on Entities

Auditing annotations belong to Spring Data Commons:

- `@CreatedBy`: entity creator.
- `@LastModifiedBy`: most recent modifier.
- `@CreatedDate`: creation timestamp.
- `@LastModifiedDate`: most recent modification timestamp.

Example `Document` node:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Document")
public class Document {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    public Document(String title) {
        this.title = title;
    }

    // Getters and setters omitted.
}
```

Here, the auditor is stored as an identifier string, such as `user-1042` or a JWT subject. Avoid storing the entire `Authentication` object, access tokens, or passwords in Neo4j properties. Storing a stable ID keeps audit data compact and decoupled from Spring Security internals.

Audit fields are server-managed data. Do not bind `createdBy`, `lastModifiedBy`, `createdAt`, or `lastModifiedAt` directly from request DTOs; if clients can submit these fields themselves, they could spoof change history.

If you only need to store creator/modifier, you can use just `@CreatedBy` and `@LastModifiedBy`. If you only track timestamps, no `AuditorAware` is required; SDN uses the default `DateTimeProvider` to populate date-time fields.

## 3. Enabling Auditing for Synchronous Applications

In Spring configuration, enable `@EnableNeo4jAuditing` and specify the `AuditorAware` bean using `auditorAwareRef`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(auditorAwareRef = "auditorProvider")
public class Neo4jAuditingConfiguration {
}
```

A bean named `auditorProvider` must exist in the application context and implement `AuditorAware<T>`. If `auditorAwareRef` is not specified, Spring Data looks up an auditor bean using default rules; specifying the name explicitly avoids ambiguity when an application has multiple auditor sources.

## 4. Reading the User from SecurityContextHolder

In imperative applications, Spring Security stores the `SecurityContext` in `SecurityContextHolder`. `Authentication` provides details about the current principal.

```java
import java.util.Optional;

import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

@Component("auditorProvider")
public class SecurityAuditorAware implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        Authentication authentication = SecurityContextHolder
            .getContext()
            .getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            return Optional.empty();
        }

        return Optional.ofNullable(authentication.getName())
            .filter(StringUtils::hasText);
    }
}
```

`Authentication.getName()` returns the identifier name of the principal. For standard `UserDetails`, this value is usually the username; for `JwtAuthenticationToken`, it is usually the `sub` claim. If the system has its own immutable user ID, extract that ID from the custom principal instead of a mutable username.

### 4.1. Why Exclude AnonymousAuthenticationToken?

Do not check only `Authentication.isAuthenticated()`. `AnonymousAuthenticationToken` can report `isAuthenticated() == true` even when the request has not logged in with a real account. Without excluding anonymous tokens, auditing could record a placeholder name like `anonymousUser` instead of a real actor.

Even if the application disables anonymous authentication, this check remains helpful because it explicitly states that the auditor represents an authenticated principal only.

### 4.2. When There Is No SecurityContext

`Optional.empty()` means the current auditor is undetermined. In that case, auditing has no value to write to `@CreatedBy` or `@LastModifiedBy`; those fields may remain `null` or keep their current values depending on entity state.

Do not automatically replace every missing `SecurityContext` with a generic username like `admin`. That can obscure the distinction between unauthenticated requests, background jobs, and system-initiated actions. Choose a rule based on business requirements:

- Requests requiring login: configure security to reject requests before reaching the write service.
- Background jobs: use a clearly named system auditor such as `system:nightly-import`.
- Missing auditor unacceptable: fail fast with an exception or validate in the service before persisting.
- Missing actor acceptable: return `Optional.empty()` and allow audit fields to remain empty.

If a specific fallback is needed for batch tasks, you can create a dedicated auditor bean or establish a service identity in the job's security context. Avoid using a global system fallback for all web requests.

## 5. Enabling Auditing for Reactive Applications

For WebFlux and reactive repositories/template, use `@EnableReactiveNeo4jAuditing`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableReactiveNeo4jAuditing;

@Configuration
@EnableReactiveNeo4jAuditing(auditorAwareRef = "reactiveAuditorProvider")
public class ReactiveNeo4jAuditingConfiguration {
}
```

The referenced bean must implement `ReactiveAuditorAware<T>`. This SPI returns `Mono<T>` so retrieving the auditor is part of the reactive pipeline rather than reading thread-local state.

## 6. Reading the User from ReactiveSecurityContextHolder

In reactive applications, Spring Security stores the `SecurityContext` in the Reactor Context. Use `ReactiveSecurityContextHolder.getContext()` to access it:

```java
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import reactor.core.publisher.Mono;

@Component("reactiveAuditorProvider")
public class ReactiveSecurityAuditorAware
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return ReactiveSecurityContextHolder.getContext()
            .map(securityContext -> securityContext.getAuthentication())
            .filter(this::isRealAuthenticatedUser)
            .map(Authentication::getName)
            .filter(StringUtils::hasText);
    }

    private boolean isRealAuthenticatedUser(Authentication authentication) {
        return authentication != null
            && authentication.isAuthenticated()
            && !(authentication instanceof AnonymousAuthenticationToken);
    }
}
```

When there is no security context or the principal is invalid, the publisher completes empty. When a valid user is present, the publisher emits an auditor ID. SDN invokes this SPI during reactive auditing before the entity is written.

Do not use `SecurityContextHolder.getContext()` in reactive applications. `SecurityContextHolder` relies on a thread-bound storage strategy; reactive pipelines can switch threads during execution. `ReactiveSecurityContextHolder` reads the context from the Reactor Context, making it compatible with WebFlux and Reactor operators.

## 7. Distinguishing the Two Auditor Approaches

| Criterion | Imperative | Reactive |
|---|---|---|
| SPI | `AuditorAware<String>` | `ReactiveAuditorAware<String>` |
| Method | `getCurrentAuditor()` | `getCurrentAuditor()` |
| Return type | `Optional<String>` | `Mono<String>` |
| Security context source | `SecurityContextHolder` | `ReactiveSecurityContextHolder` |
| Context scope | Thread-bound | Reactor Context |
| Used with | `Neo4jRepository`, `Neo4jTemplate` | `ReactiveNeo4jRepository`, `ReactiveNeo4jTemplate` |

Choose the SPI matching your persistence stack for the use case. Do not call imperative APIs inside reactive callbacks expecting identity to propagate automatically across threads.

## 8. Principal Can Be UserDetails, JWT, or a Custom Type

`Authentication` is not restricted to a single principal type. The principal can be:

- `UserDetails` created by `UserDetailsService`.
- `Jwt` or `JwtAuthenticationToken` in an OAuth2 Resource Server.
- A custom principal defined by the application.
- A string or another principal type provided by the authentication provider.

`Authentication.getName()` is a general way to get an identifier name. If auditing requires a stable internal ID, standardize principal extraction in a dedicated helper method:

```java
private String resolveAuditorId(Authentication authentication) {
    Object principal = authentication.getPrincipal();

    if (principal instanceof AppUserPrincipal appUser) {
        return appUser.getUserId();
    }

    return authentication.getName();
}
```

Here, `AppUserPrincipal` is the application's principal type and should be replaced with your actual class. This approach avoids forcing every principal to be `UserDetails` or performing unsafe casts when the application supports multiple authentication mechanisms.

If you need to look up a user ID from another service, consider the lookup cost and reactivity. In `ReactiveAuditorAware`, the lookup query must return `Mono<T>` and be chained in the pipeline; do not call `.block()`.

## 9. Security Context in Background Tasks

A request's security context does not automatically appear in every background task.

For imperative applications:

- `SecurityContextHolder` normally uses thread-local storage.
- When offloading work to an executor or `@Async`, the new thread may lack the request's context.
- If you genuinely need to propagate the security context, use Spring Security utilities such as `DelegatingSecurityContextExecutor` or configure the executor accordingly.
- For scheduled jobs, define a dedicated system actor instead of simulating a web user.

For reactive applications:

- Reactor Context travels with the subscription across Reactor operators.
- Do not manually create a new subscription inside a service expecting the security context to carry over.
- If creating an independent publisher outside the request flow, the request context may not be present.
- Background tasks should attach an explicit system actor within their own task context or use a separate auditor mechanism.

If the auditor returns empty in a job while working in web requests, inspect how the job is launched and where the security context is established before changing entity mapping.

## 10. When Is the Auditor Recorded?

SDN uses auditing callbacks before the entity is bound and persisted. When saving via `Neo4jRepository` or `Neo4jTemplate`, the auditing callback reads the auditor and updates the annotated properties:

| Operation | Fields Typically Updated |
|---|---|
| Creating a new entity | `@CreatedBy`, `@CreatedDate` |
| Modifying an existing entity | `@LastModifiedBy`, `@LastModifiedDate` |
| Creating with `modifyOnCreate = true` | May also populate last-modified fields simultaneously |

`modifyOnCreate` on `@EnableNeo4jAuditing` and `@EnableReactiveNeo4jAuditing` defaults to `true`. If you do not want `@LastModifiedBy` and `@LastModifiedDate` populated on creation, configure `modifyOnCreate = false`:

```java
@Configuration
@EnableNeo4jAuditing(
    auditorAwareRef = "auditorProvider",
    modifyOnCreate = false
)
public class Neo4jAuditingConfiguration {
}
```

Date-time annotations can use types such as `Instant`, `LocalDateTime`, `long`, `Long`, `Date`, or `Calendar` as supported by Spring Data. By default, timestamps come from `CurrentDateTimeProvider`; you can configure `dateTimeProviderRef` if a custom time source is needed.

## 11. Raw Cypher Does Not Automatically Run Entity Auditing Callbacks

Auditing callbacks are tied to the SDN-mapped entity persistence lifecycle. If you use `Neo4jClient` or the Neo4j Java Driver to manually write Cypher `CREATE`, `MERGE`, or `SET` statements, do not expect `@CreatedBy` or `@LastModifiedBy` to be populated automatically.

For example, with raw Cypher, pass the auditor as an explicit parameter:

```java
neo4jClient.query("""
        MATCH (p:Person {personId: $personId})
        CREATE (event:AuditEvent {
            eventType: $eventType,
            createdBy: $actorId,
            createdAt: datetime()
        })
        CREATE (event)-[:ABOUT]->(p)
        """)
    .bind(personId).to("personId")
    .bind(eventType).to("eventType")
    .bind(actorId).to("actorId")
    .run();
```

`actorId` must be obtained from the same trusted source as `AuditorAware`/`ReactiveAuditorAware`, or passed from a service that has resolved the actor. Do not accept an arbitrary `actorId` directly from a request body, as clients could spoof the creator or modifier.

If a use case frequently uses raw Cypher to write entities, encapsulate auditor retrieval and parameter binding in a shared service or helper to prevent queries from omitting audit fields.

## 12. Testing Synchronous Auditors

In imperative tests, set `Authentication` in `SecurityContextHolder`, invoke repository save, and reload the entity to verify audit fields:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void shouldStoreCurrentUserAsCreator() {
    SecurityContextHolder.getContext().setAuthentication(
        new UsernamePasswordAuthenticationToken(
            "user-1042",
            "n/a",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        )
    );

    try {
        Document saved = documentRepository.save(
            new Document("Architecture notes")
        );

        Document reloaded = documentRepository.findById(saved.getId())
            .orElseThrow();

        assertThat(reloaded.getCreatedBy()).isEqualTo("user-1042");
    } finally {
        SecurityContextHolder.clearContext();
    }
}
```

Place the method in a test class with an injected `documentRepository` field and Neo4j test configuration. Always call `SecurityContextHolder.clearContext()` in `finally` to avoid leaking context to other tests.

## 13. Testing Reactive Auditors

In reactive tests, attach the authentication to the Reactor Context using `ReactiveSecurityContextHolder.withAuthentication(...)`:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void shouldStoreCurrentUserAsCreator() {
    Authentication authentication =
        new UsernamePasswordAuthenticationToken(
            "user-2048",
            "n/a",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        );

    Mono<Document> save = documentRepository.save(
        new Document("Reactive notes")
    );

    StepVerifier.create(
            save.contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(authentication)
            )
        )
        .assertNext(document ->
            assertThat(document.getCreatedBy()).isEqualTo("user-2048")
        )
        .verifyComplete();
}
```

Place the method in a test class with an injected reactive `documentRepository` alongside reactive Neo4j test infrastructure and a database fixture. `contextWrite(...)` attaches the security context to the subscription; do not set the context in imperative `SecurityContextHolder` expecting reactive auditing to read it.

Additional cases to test:

- Missing authentication: auditor returns `Optional.empty()` or `Mono.empty()`.
- Anonymous authentication: `anonymousUser` is not recorded as the actor.
- Principal with internal ID: audit stores that ID instead of the display name.
- Background job: audit stores the system actor per the chosen convention.
- Updating an entity: `@LastModifiedBy` changes to the current auditor, while `@CreatedBy` stays unchanged.

## 14. Common Issues

| Issue | Cause | Resolution |
|---|---|---|
| Forgot to enable `@EnableNeo4jAuditing` | Auditing infrastructure not registered | Add annotation to imperative configuration |
| Using `@EnableNeo4jAuditing` for reactive stack | Registers incompatible auditing infrastructure | Use `@EnableReactiveNeo4jAuditing` |
| `auditorAwareRef` does not match bean name | Spring cannot find the auditor provider | Align bean name and annotation reference |
| Using `SecurityContextHolder` in WebFlux | Context may not exist on the current thread | Use `ReactiveSecurityContextHolder` |
| Checking only `isAuthenticated()` | Anonymous token can still return true | Exclude `AnonymousAuthenticationToken` |
| Principal is not `UserDetails` | Casting principal to a fixed type throws an error | Use `Authentication.getName()` or a resolver supporting multiple principals |
| Auditor empty in `@Async` or scheduled jobs | Context not propagated to background tasks | Use a security-context-aware executor or a system actor |
| Writing with `Neo4jClient` expecting automatic auditing | Raw Cypher bypasses entity auditing callbacks | Bind actor and audit fields directly |
| Storing mutable usernames | Historical audits lose identity consistency | Store immutable user ID or JWT subject |
| Using auditor as an authorization mechanism | Recording the actor does not block unauthorized writes | Check authorization separately before writing |

## 15. Implementation Checklist

- Entity has properly typed properties for `@CreatedBy` and `@LastModifiedBy`.
- Choose `AuditorAware<T>` for imperative or `ReactiveAuditorAware<T>` for reactive.
- Enable `@EnableNeo4jAuditing` or `@EnableReactiveNeo4jAuditing` accordingly.
- Declare `auditorAwareRef` matching the bean name.
- Read from the proper context source: `SecurityContextHolder` or `ReactiveSecurityContextHolder`.
- Exclude anonymous and unauthenticated authentications.
- Store stable user IDs, not tokens or entire principal objects.
- Explicitly define behavior when no `SecurityContext` is present.
- Assign a dedicated system actor for background jobs.
- Do not expect raw Cypher to automatically trigger auditing callbacks.
- Test creation, update, anonymous, missing context, and background tasks.
- Keep authorization separate from auditing.

## 16. Practice Exercises

1. Add `@CreatedBy` and `@LastModifiedBy` of type `String` to a `Document` entity.
2. Write `SecurityAuditorAware` reading `Authentication.getName()` from `SecurityContextHolder`.
3. Enable `@EnableNeo4jAuditing` and configure `auditorAwareRef` properly.
4. Write an imperative test setting authentication, saving a document, and checking `createdBy`.
5. Create an anonymous authentication and verify the auditor returns empty.
6. Write `ReactiveSecurityAuditorAware` using `ReactiveSecurityContextHolder` returning `Mono<String>`.
7. Enable `@EnableReactiveNeo4jAuditing` and test using `StepVerifier` with `contextWrite`.
8. Create a custom principal with `userId`; update the resolver to store the internal ID instead of the username.
9. Create a scheduled job and determine the system actor to record in audits.
10. Write an `AuditEvent` using `Neo4jClient`; bind `actorId` explicitly and explain why auditing callbacks do not run automatically.
11. Update a document using two different users; verify `createdBy` remains unchanged and `lastModifiedBy` updates to the last modifier.

Upon completion, you should know how to extract identity from the security context matching either the synchronous or reactive model, configure the auditor for SDN, and handle cases without a principal. Remember that auditing records the actor during SDN entity persistence; manually written Cypher queries must explicitly pass and record audit information.

## References

- [Spring Data Neo4j — FAQ: How do I audit entities?](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — Auditing](https://docs.spring.io/spring-data/neo4j/reference/auditing.html)
- [Spring Data Neo4j — EnableNeo4jAuditing API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/config/EnableNeo4jAuditing.html)
- [Spring Data Neo4j — EnableReactiveNeo4jAuditing API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/config/EnableReactiveNeo4jAuditing.html)
- [Spring Data Commons — AuditorAware API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/domain/AuditorAware.html)
- [Spring Data Commons — ReactiveAuditorAware API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/domain/ReactiveAuditorAware.html)
- [Spring Security — SecurityContextHolder](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security — Reactive SecurityContext](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
