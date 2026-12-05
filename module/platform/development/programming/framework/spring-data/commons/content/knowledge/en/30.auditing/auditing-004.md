# AuditorAware and the Actor Value

## 1. Who is recorded as the creator or modifier?

A note is created by user `u-42`, and later edited by user `u-73`. The application wants to keep the creator as `user:u-42` and the most recent modifier as `user:u-73`. When a data-import job runs, the actor may be `system:catalog-import` rather than an account signed in via a browser.

This lesson belongs to the **Auditing** chapter of the **SPRING_DATA_COMMONS** module. The focus is on the `AuditorAware<T>` abstraction, the data type representing the actor, and how it connects to the storage module's auditing infrastructure. These decisions govern entity metadata and CRUD flows; they do not by themselves provide authentication, authorization, or a full change history.

An auditor contract must answer four questions:

1. Which stable value identifies the actor?
2. Which application-trusted source provides that value?
3. When no actor is available, should it be left empty, use a designated system actor, or reject the operation?
4. Which write flows actually invoke the auditing infrastructure?

Do not merely add an annotation and expect these four decisions to be resolved.

## 2. The AuditorAware<T> contract

`org.springframework.data.domain.AuditorAware<T>` defines a method returning `Optional<T>`:

```java
import java.util.Optional;
import org.springframework.data.domain.AuditorAware;

public final class ImportJobAuditor implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        return Optional.of("system:catalog-import");
    }
}
```

`getCurrentAuditor()` supplies the current actor value to the calling infrastructure. It is a small SPI, not a method for saving entities or creating users. [AuditorAware API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/AuditorAware.html).

The fixed provider in the example suits a process or dedicated configuration for an application-defined import job. Do not register it as a shared source for all user requests simply because it always returns a value.

### Role of the generic parameter T

The generic `T` must match the property type used to store the auditor. If the provider returns `String`, the `@CreatedBy` and `@LastModifiedBy` properties in this design use `String`. If you choose a value object such as `ActorId`, verify mapping and storage representation for that type.

Spring Data uses `@CreatedBy` and `@LastModifiedBy` for creator and modifier; `@CreatedDate` and `@LastModifiedDate` for timestamps. Infrastructure must be enabled per module. Tracking timestamps alone does not require an auditor source. [Spring Data Commons: Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html).

`AuditorAware` does not supply the current time; that is a separate responsibility, such as `DateTimeProvider`. Nor should you use the auditor result as a substitute for entity edit permission checks.

## 3. Choosing the actor value to store

### 3.1. Prefer stable identifiers

Display names can change and two people can share the same name. Email addresses can also change or be recycled under system policies. If you need a durable link to the actor, pick a stable ID aligned with the account lifecycle.

In this lesson, the auditor is stored as a string following a convention:

```text
user:u-42
user:u-73
system:catalog-import
```

The prefix distinguishes user actors from system jobs. This is an application convention for the example, not a format imposed by Spring Data.

| Value type | Benefit | Additional design considerations |
| --- | --- | --- |
| `String` containing actor ID | Simple, easy to store and query | Namespace convention, length, uniqueness |
| `UUID` or dedicated ID type | Strongly typed, reduces passing wrong data | Conversions and store support |
| Domain `User` or user reference | Linked in the domain model | Relationship mapping, data loading, and handling deleted accounts |
| `Actor` object with type and ID | Represents users, services, and jobs more clearly | Schema and composite-type mapping support |

Do not store the raw `Authentication`, access token, credentials, or entire security principal in an audit field. Those objects carry session-authentication data and are rarely a stable storage contract.

### 3.2. Tenants and delegated identity

If a user ID is unique only within a tenant, `user:42` alone does not distinguish two tenants. You can pick a globally unique ID or an identifier structure that includes the tenant according to your application contract.

If a user triggers a job to run on their behalf, two distinct questions may arise: who requested it and which process executed it. A single `createdBy`/`lastModifiedBy` pair stores only one value per field; it cannot retain both roles on its own. When needed, add metadata such as `requestedBy`, `executedBy`, or a separate event record.

## 4. Resolving the auditor from Spring Security

### 4.1. Read the authentication context at call time

In a standard servlet flow, `SecurityContextHolder` holds the `SecurityContext`, from which you obtain the `Authentication` and principal. The default strategy stores the context per thread. [Spring Security: Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html).

Do not capture the current user in the constructor of a singleton `AuditorAware`. The constructor may run at startup when no request exists, and the singleton serves many different users. The provider must resolve the identity of the active execution each time it is invoked.

### 4.2. Do not treat every Authentication as a real user

An application can have an `AnonymousAuthenticationToken` in the security context. Checking `isAuthenticated()` alone is insufficient to express the policy "an authenticated user, not anonymous." Spring Security provides `AuthenticationTrustResolver` to detect anonymous state. [Spring Security: Anonymous Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/anonymous.html).

In addition, the principal can be `UserDetails`, a JWT, an OAuth2 principal, or a custom type. Casting every principal to a domain `User` can cause type errors. Write an adapter tailored to the authentication mechanism in use.

## 5. Complete example: String auditor from a custom principal

The examples use Java 17 and compatible Spring Data and Spring Security versions. Place each `public` class or record in its own Java file when practicing.

### 5.1. Application principal

```java
import org.springframework.security.core.AuthenticatedPrincipal;

public record AppPrincipal(String userId) implements AuthenticatedPrincipal {

    public AppPrincipal {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }
    }

    @Override
    public String getName() {
        return userId;
    }
}
```

`AuthenticatedPrincipal` lets an application expose a custom principal through a common interface. [AuthenticatedPrincipal API](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/core/AuthenticatedPrincipal.html).

Calling `new AppPrincipal(...)` does not by itself authenticate a user. In a real application, the authentication layer must construct or map the principal after verifying identity. Do not build a principal from an arbitrary ID sent in a request and treat that as proof the caller owns that ID.

### 5.2. Adapter from Authentication to audit ID

```java
import java.util.Optional;
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;

public final class AuditorIds {
    private static final AuthenticationTrustResolver TRUST_RESOLVER =
            new AuthenticationTrustResolverImpl();

    private AuditorIds() {
    }

    public static Optional<String> from(Authentication authentication) {
        if (authentication == null
                || !authentication.isAuthenticated()
                || TRUST_RESOLVER.isAnonymous(authentication)) {
            return Optional.empty();
        }

        if (!(authentication.getPrincipal() instanceof AppPrincipal principal)) {
            return Optional.empty();
        }

        return Optional.of("user:" + principal.userId());
    }
}
```

This example accepts only `AppPrincipal`. If your application uses JWT or OAuth2 principals, replace the mapping logic to extract subject and issuer per your system's contract; do not add an unchecked cast.

The adapter does not query a user repository or call remote services. When the ID is already on the authenticated principal, reading it directly keeps auditing less coupled to extra I/O operations.

`AuthenticationTrustResolverImpl` detects anonymous users based on the corresponding authentication type. If your application uses a custom mechanism, verify how that configuration detects anonymity. [AuthenticationTrustResolverImpl API](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/authentication/AuthenticationTrustResolverImpl.html).

### 5.3. Synchronous provider

```java
import java.util.Optional;
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.core.context.SecurityContextHolder;

public final class SecurityAuditorAware implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        return AuditorIds.from(SecurityContextHolder.getContext()
                .getAuthentication());
    }
}
```

The provider does not hold a user ID in a shared field. Two different requests will be resolved based on each call's active authentication via the application's context management mechanism.

The policy in this example returns `Optional.empty()` when no suitable actor is identified. That is a choice the application must evaluate, not a guarantee that every write missing an actor should be accepted.

## 6. Wiring the provider with MongoDB auditing

### 6.1. Enable infrastructure and specify the chosen bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.mongodb.config.EnableMongoAuditing;

@Configuration(proxyBeanMethods = false)
@EnableMongoAuditing(
        auditorAwareRef = "securityAuditor",
        modifyOnCreate = true)
public class MongoAuditConfiguration {

    @Bean
    AuditorAware<String> securityAuditor() {
        return new SecurityAuditorAware();
    }
}
```

This example targets an application already configured for synchronous Spring Data MongoDB. This configuration registers auditing; it does not replace database connections, mapping, or authentication setup.

When multiple auditor implementations exist, `auditorAwareRef` explicitly selects the bean to use rather than relying on implicit selection. MongoDB has separate synchronous and reactive configurations. [Spring Data MongoDB: Auditing](https://docs.spring.io/spring-data/mongodb/reference/mongodb/auditing.html).

Do not register an additional instance with the same role via both `@Component` and `@Bean` unintentionally. In the example, `SecurityAuditorAware` has no `@Component`; the Java configuration is the sole registration point.

### 6.2. Entity with matching audit fields

```java
import java.time.Instant;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("notes")
public record Note(
        @Id String id,
        String content,
        @CreatedBy String createdBy,
        @LastModifiedBy String lastModifiedBy,
        @CreatedDate Instant createdAt,
        @LastModifiedDate Instant modifiedAt,
        @Version Long version) {

    public Note withContent(String nextContent) {
        return new Note(id, nextContent, createdBy, lastModifiedBy,
                createdAt, modifiedAt, version);
    }
}
```

`@CreatedBy` marks the property representing the entity creator; `@LastModifiedBy` marks the most recent modifier. [CreatedBy API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/CreatedBy.html), [LastModifiedBy API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/LastModifiedBy.html).

The actor fields use `String`, matching `AuditorAware<String>`. The two temporal fields use `Instant` and rely on auditing's separate time source.

```java
import org.springframework.data.repository.CrudRepository;

public interface NoteRepository extends CrudRepository<Note, String> {
}
```

One create and one update at the repository usage level:

```java
Note saved = repository.save(
        new Note(null, "Draft", null, null, null, null, null));

Note updated = repository.save(saved.withContent("Updated content"));
```

This snippet assumes the repository and security context are supplied by the application. It does not switch identities between the two saves on its own.

With auditing working properly, actor `user:u-42` on creation can be written to both `createdBy` and `lastModifiedBy` when `modifyOnCreate=true`. If a subsequent update is performed by `user:u-73`, the creator is expected to remain `user:u-42`, while the most recent modifier becomes `user:u-73`.

Always keep the entity returned by `save`, especially with records or immutable types. Ignoring the return value can lose the ID, version, or metadata populated by infrastructure when continuing processing.

### 6.3. New-entity detection and modifyOnCreate

`modifyOnCreate` controls whether an entity is marked modified immediately upon creation; MongoDB configuration lets you set this attribute explicitly. [EnableMongoAuditing API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/config/EnableMongoAuditing.html).

Choosing the create or modify branch also depends on the module's new-entity detection mechanism. If the application pre-assigns IDs or customizes newness, verify that mechanism. Do not infer from `createdBy` being `null` that the infrastructure will definitely treat the entity as new.

When creating a new instance for an update, preserve audit fields that the application is not responsible for changing. Reconstructing an entity from a DTO containing only ID and content while leaving all old audit fields `null` can lose prior information depending on the mapping and write path.

## 7. What does Optional.empty() mean in auditing?

`Optional.empty()` states that the provider supplied no current auditor. It does not mean "anonymous user was permitted to edit," "clear the old actor," or "automatically pick a system account."

In the linked auditing handler implementation, when no auditor is present, the actor population step is skipped; date handling can still run independently. It does not actively assign `null` to erase existing actor audit fields. [AuditingHandlerSupport source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/auditing/AuditingHandlerSupport.java).

This has a practical consequence: if an old `lastModifiedBy` remains on the entity and an edit happens without an auditor, the modification date may change while the modifier retains the previous value. That value does not prove the previous user performed the latest edit.

The application must choose an explicit policy:

| Case | Policy options |
| --- | --- |
| Data allows unknown actor | Permit missing auditor and document metadata limits |
| Business operation requires an actor | Reject before writing or use a provider with a strict policy |
| Identified system job | Supply an explicit system actor in the job context |
| Principal is not of the expected type | Treat as unresolvable actor; diagnose configuration rather than fabricating an ID |

If you choose a required provider, you can wrap the auditor source like this in an alternative configuration:

```java
AuditorAware<String> requiredAuditor = () -> Optional.of(
        new SecurityAuditorAware().getCurrentAuditor()
                .orElseThrow(() -> new IllegalStateException(
                        "Missing auditor for required write path")));
```

This is a policy choice replacing the optional provider, not an instruction to register both beans and let infrastructure guess. In application code, pass an existing delegate into the wrapper rather than instantiating a new one on every call.

Throwing an exception does not replace transaction configuration. If a larger operation must roll back entirely, verify transaction boundaries and store capabilities for that write path.

## 8. Users, jobs, and asynchronous processing

### 8.1. Do not take the auditor from client-supplied audit fields

A request containing `createdBy="admin"` is not proof of identity. An update DTO should contain only permitted business data; the actor must be resolved from an application-verified context.

Do not use path IDs, the entity owner, or an assigned worker as the auditor simply because those IDs are present in the request. The data owner and the user performing an edit are two different roles.

### 8.2. Background jobs need an explicit actor

A scheduled task normally has no request security context. You can use a service or job identity such as `system:catalog-import`, but only in flows explicitly designed that way.

Do not use `orElse("system")` everywhere just so audit fields are always populated. Doing so can hide bugs where user context was lost by turning every unidentified operation into a system action.

In an application serving both HTTP requests and jobs, enforce a unified actor-source policy: who may set a job actor, its scope lifetime, and how that scope is cleared. Do not store the actor in a mutable static variable or singleton field and mutate it before each job.

### 8.3. @Async and thread pools

When work moves to another thread, thread-bound security context does not automatically travel with it. Spring Security provides abstractions such as `DelegatingSecurityContextRunnable` and matching executors to propagate context and clean up after execution. [Spring Security: Concurrency Support](https://docs.spring.io/spring-security/reference/features/integrations/concurrency.html).

The auditor must reflect the identity at the time auditing actually runs. For a long-queued job, decide whether to record the requester, the executing service, or both in separate metadata fields.

Do not simply switch to a global variable or blindly rely on `ThreadLocal` inheritance across every thread pool. Leftover context from a previous task on a reused thread can misattribute the actor for the next task if lifecycle cleanup is not managed properly.

## 9. ReactiveAuditorAware for reactive flows

`ReactiveAuditorAware<T>` returns `Mono<T>`; an empty publisher represents an unknown auditor. It is its own SPI, not `AuditorAware<Mono<T>>`. [ReactiveAuditorAware API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/ReactiveAuditorAware.html).

You can reuse the `AuditorIds` adapter while reading the security context from the Reactor Context:

```java
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

public final class ReactiveSecurityAuditorAware
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return ReactiveSecurityContextHolder.getContext()
                .flatMap(context -> Mono.justOrEmpty(
                        AuditorIds.from(context.getAuthentication())));
    }
}
```

`ReactiveSecurityContextHolder.getContext()` retrieves the security context from the Reactor Context. [ReactiveSecurityContextHolder API](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/core/context/ReactiveSecurityContextHolder.html).

In a reactive MongoDB application, register the provider using the matching reactive configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.data.mongodb.config.EnableReactiveMongoAuditing;

@Configuration(proxyBeanMethods = false)
@EnableReactiveMongoAuditing(auditorAwareRef = "reactiveSecurityAuditor")
public class ReactiveMongoAuditConfiguration {

    @Bean
    ReactiveAuditorAware<String> reactiveSecurityAuditor() {
        return new ReactiveSecurityAuditorAware();
    }
}
```

This is an alternative configuration for reactive flows; it does not turn a synchronous repository into a reactive one. Do not call `block()` to extract a synchronous auditor from a publisher during reactive auditing; keep identity resolution inside the executing pipeline.

If you want to require an actor in a reactive provider, the policy can use `switchIfEmpty(Mono.error(...))`. Test error behavior when the publisher is subscribed to and executed; merely creating the publisher does not prove the provider was invoked.

## 10. Limitations of actor audit fields

### 10.1. Not a complete change history

`createdBy` and `lastModifiedBy` store initial and most recent information under the auditing contract. If three users edit at three times, a single last-modifier field does not store the entire sequence of events.

If you need each state transition, before/after values, requester, or correlation ID, build a separate history design. Do not treat these two annotations as a mechanism that automatically creates all history records.

### 10.2. Not automatically applied to every write path

Raw drivers, direct SQL, or update definitions do not implicitly pass through the same checkpoints as entity saves. For example, Spring Data JDBC documentation notes that modifying queries do not invoke callbacks or events; audit fields must be updated in the query itself if you want them changed. [Spring Data JDBC: Query Methods](https://docs.spring.io/spring-data/relational/reference/jdbc/query-methods.html).

Do not keep tweaking `AuditorAware` when the update path never invokes auditing infrastructure. First identify the write API, module, and actual checkpoint.

### 10.3. Module-specific configuration

`AuditorAware` belongs to Commons, while enablement belongs to each module. MongoDB uses Mongo auditing configuration; JPA requires JPA auditing and its entity listener mechanism; other modules have their own guides. [Spring Data JPA: Auditing](https://docs.spring.io/spring-data/jpa/reference/auditing.html).

Do not copy `@EnableMongoAuditing` into a JPA-only application and expect the provider to be called automatically. Likewise, do not assume a domain `User` auditor type can be persisted identically as a relationship across every store.

## 11. Testing the auditor source and persisted data

### 11.1. Testing the provider in memory

Minimum scenario set:

| Authentication | Result of this lesson's adapter |
| --- | --- |
| No authentication | `Optional.empty()` |
| Unauthenticated token | `Optional.empty()` |
| Anonymous authentication | `Optional.empty()` |
| Authenticated token with `AppPrincipal("u-42")` | `Optional.of("user:u-42")` |
| Authenticated token with a different principal type | `Optional.empty()` under current policy |

An illustrative JUnit Jupiter test for the synchronous provider:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;

public class SecurityAuditorAwareTest {
    private final SecurityAuditorAware auditor = new SecurityAuditorAware();

    @AfterEach
    void clearContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void usesStableIdFromAuthenticatedPrincipal() {
        var authentication = new UsernamePasswordAuthenticationToken(
                new AppPrincipal("u-42"), null,
                List.of(new SimpleGrantedAuthority("ROLE_USER")));
        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        assertEquals(Optional.of("user:u-42"), auditor.getCurrentAuditor());
    }

    @Test
    void anonymousDoesNotBecomeAUserAuditor() {
        var authentication = new AnonymousAuthenticationToken(
                "test-key", "anonymousUser",
                List.of(new SimpleGrantedAuthority("ROLE_ANONYMOUS")));
        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        assertEquals(Optional.empty(), auditor.getCurrentAuditor());
    }

    @Test
    void missingAuthenticationHasNoAuditor() {
        SecurityContextHolder.clearContext();

        assertEquals(Optional.empty(), auditor.getCurrentAuditor());
    }
}
```

Tokens are constructed directly in tests to simulate context. This is not guidance for an endpoint to synthesize an authenticated token from unverified user input.

Each test sets a fresh context and clears it afterward to prevent one test's identity from leaking into the next. The test snippets in this lesson are practice examples, not reports of tests run in a project environment.

### 11.2. Integration testing with the store

Testing that the provider returns the right value does not prove auditing is enabled. In a demo application backed by a store, you need to:

1. Create a new entity with actor `user:u-42`, save it, and read it back to verify creator and modifier according to `modifyOnCreate`.
2. Update the entity with actor `user:u-73`, confirming the creator is preserved and the modifier changes.
3. Test missing actor behavior under the chosen policy: optional provider or required provider.
4. Register two auditor beans in a test configuration and use `auditorAwareRef` to verify the intended bean is selected.
5. Run a background task and verify the system actor is never mistakenly applied to user requests.
6. For reactive or async flows, verify persisted data after execution in the proper context rather than only calling the provider outside the pipeline.

If audit fields are wrong, check in order: annotations, field types, selected bean, store enablement, entity newness state, execution timing, and write API. Do not merely check whether an `AuditorAware` bean exists in the container.

## 12. Decisions to keep consistent

| Decision | Example in this lesson |
| --- | --- |
| Actor storage type | `String` |
| User ID | Stable ID from authenticated `AppPrincipal` |
| Format | `user:<id>` and explicitly defined system actors |
| Anonymous | Must not be treated as a user auditor |
| Out-of-contract principal | Do not force-cast or guess an ID |
| Unresolvable auditor | Return empty or reject per write-path policy |
| Jobs | Explicit system actor, scoped strictly to the job |
| Multiple providers | Select explicitly via module configuration |
| Reactive | `ReactiveAuditorAware` and Reactor Context |
| Multi-change history | Separate design outside the initial/last audit field pair |

When explaining a `createdBy` or `lastModifiedBy` value, you should be able to point to the identity source, mapping rule, stored type, and write path that invoked auditing. That is the basis on which `AuditorAware` provides meaningful actor metadata in Spring Data infrastructure.
