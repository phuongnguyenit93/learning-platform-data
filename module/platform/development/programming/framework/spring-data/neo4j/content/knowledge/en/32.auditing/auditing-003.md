# Providing the Actor with AuditorAware

## Lesson Objectives

In an application using Spring Data Neo4j (SDN), auditing helps record who created or updated a node and when the operation occurred. This information is useful for business history, change traceability, operational support, and displaying data such as "created by" or "last updated by".

SDN integrates Spring Data auditing. The `@CreatedBy` and `@LastModifiedBy` annotations mark the properties holding the actor; `AuditorAware<T>` supplies the current user or system value to the auditing infrastructure. The type `T` must match the annotated property type.

This lesson guides you through enabling auditing for Neo4j, implementing `AuditorAware`, retrieving the principal from Spring Security, handling anonymous requests and background tasks, validating data types, and verifying that the auditor is recorded properly when saving entities through a repository.

## 1. What Information Does Auditing Store?

Spring Data provides four commonly used annotations:

| Annotation | Meaning | Property Example |
|---|---|---|
| `@CreatedBy` | Entity creator | `createdBy` |
| `@LastModifiedBy` | Most recent entity modifier | `lastModifiedBy` |
| `@CreatedDate` | Entity creation timestamp | `createdAt` |
| `@LastModifiedDate` | Most recent modification timestamp | `updatedAt` |

Each annotation can be used independently. If the application only needs creation and update timestamps, there is no need to implement `AuditorAware`. `AuditorAware` is only needed when you want to populate the creator or modifier.

Example `Document` entity:

```java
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
    private Instant updatedAt;

    // Constructors, getters, and setters omitted.
}
```

In this example, the auditor is stored as a string, such as a username or user ID. This is a simple choice that avoids coupling audit properties directly to a Spring Security object or a user entity.

`@CreatedBy` reflects the creator of the entity; `@LastModifiedBy` reflects the actor of the most recent write. These two properties serve different purposes and should not share a single field if the application needs to distinguish creation and modification history.

## 2. How AuditorAware Works

Auditing is triggered during SDN's managed entity persistence process. The auditing infrastructure asks `AuditorAware` for the current auditor, then assigns the value to the annotated properties before the entity is persisted.

```mermaid
flowchart TD
    A[Application calls repository.save] --> B[SDN entity persistence lifecycle]
    B --> C[Auditing infrastructure]
    C --> D[AuditorAware.getCurrentAuditor]
    D --> E[Optional auditor]
    E --> F[Set CreatedBy / LastModifiedBy]
    F --> G[Set CreatedDate / LastModifiedDate]
    G --> H[Persist node in Neo4j]
```

Main steps:

1. A service calls `repository.save(entity)` or another entity save operation via SDN.
2. The auditing infrastructure determines which properties need to be populated.
3. If `@CreatedBy` or `@LastModifiedBy` is present, the infrastructure calls `getCurrentAuditor()`.
4. The auditor value is assigned to properties of a compatible type.
5. If `@CreatedDate` or `@LastModifiedDate` is present, the timestamp is obtained from `DateTimeProvider`.
6. SDN writes the entity to Neo4j.

`AuditorAware` does not authenticate users itself and does not decide access permissions. It only supplies the identity already established at the security or execution layer for recording metadata.

## 3. Enabling Auditing with @EnableNeo4jAuditing

To have SDN register the auditing infrastructure, add `@EnableNeo4jAuditing` to a configuration class:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(auditorAwareRef = "auditorProvider")
public class Neo4jAuditingConfiguration {
}
```

The `auditorAwareRef` attribute is the name of the bean providing the auditor. In the example, the bean is named `auditorProvider`.

If `auditorAwareRef` is not specified, Spring Data searches for a matching `AuditorAware` bean in the application context. Declaring it explicitly makes the bean in use easier to identify, especially when the application has multiple identity sources.

Related configuration attributes:

| Attribute | Effect |
|---|---|
| `auditorAwareRef` | Selects the bean providing the actor |
| `dateTimeProviderRef` | Selects the bean providing the audit timestamp |
| `modifyOnCreate` | Specifies whether modification metadata is populated upon creation |
| `setDates` | Enables or disables populating date-time fields |

By default, `modifyOnCreate` and `setDates` are `true`. Therefore, when creating a new entity, `@LastModifiedBy` and `@LastModifiedDate` can also be populated alongside creation metadata. If business rules require modification fields to appear only after the first update, you can configure `modifyOnCreate = false`.

## 4. Implementing AuditorAware<T>

`AuditorAware<T>` is a Spring Data SPI interface. The interface has a single method:

```java
Optional<T> getCurrentAuditor();
```

The generic type `T` must be compatible with the type of properties annotated with `@CreatedBy` and `@LastModifiedBy`.

For example, the entity uses two `String` fields, so implement `AuditorAware<String>`:

```java
import java.util.Optional;

import org.springframework.data.domain.AuditorAware;
import org.springframework.stereotype.Component;

@Component("auditorProvider")
public class CurrentAuditorProvider
        implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        return Optional.of("system");
    }
}
```

This is a simple implementation for a process with only a single system actor. In a multi-user application, the value is typically retrieved from the current request's security context.

Do not return a fixed value like `"system"` for all user requests. Doing so loses information about who actually created or modified the data.

## 5. Retrieving the Auditor from Spring Security

In a Spring Security application, the current identity typically resides in `SecurityContextHolder`. You can extract the username from `Authentication`:

```java
import java.util.Optional;

import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

@Component("auditorProvider")
public class SpringSecurityAuditorAware
        implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        return Optional.ofNullable(SecurityContextHolder.getContext())
                .map(SecurityContext::getAuthentication)
                .filter(Authentication::isAuthenticated)
                .filter(authentication ->
                        !(authentication instanceof AnonymousAuthenticationToken))
                .map(Authentication::getName);
    }
}
```

How it works:

- `SecurityContextHolder.getContext()` retrieves the current security context.
- `getAuthentication()` retrieves the authentication object.
- `isAuthenticated()` filters out unauthenticated instances.
- Checking `AnonymousAuthenticationToken` prevents recording a placeholder username like `anonymousUser`.
- `getName()` returns the user identifier provided by Spring Security.

For example, if the request is authenticated as user `alice`, `getCurrentAuditor()` returns `Optional.of("alice")`. When saving an entity, SDN can write `createdBy = "alice"` or `lastModifiedBy = "alice"`.

If the application uses a custom principal, you can retrieve the principal and convert it to a stable user ID instead of a username:

```java
.map(Authentication::getPrincipal)
.filter(AppUserPrincipal.class::isInstance)
.map(AppUserPrincipal.class::cast)
.map(AppUserPrincipal::userId)
```

Choose a stable identifier that does not depend on a mutable display name. If a user changes their username, auditing by ID still allows tracing the same person over time.

## 6. AuditorAware Data Type Must Match the Entity

Suppose the entity declares:

```java
@CreatedBy
private String createdBy;

@LastModifiedBy
private String lastModifiedBy;
```

The corresponding auditor provider should be `AuditorAware<String>`.

If the entity stores user IDs as UUID strings, you can use `AuditorAware<String>` and return `principal.userId().toString()`. If the property has a custom domain type, ensure SDN has an appropriate mapping/converter for that type.

Do not implement `AuditorAware<User>` and assign it to a `String createdBy` property without appropriate conversion. The generic type describes the auditor type supplied by the auditing infrastructure; it must be compatible with the annotated properties.

A common convention:

| Audit Property Type | AuditorAware Type |
|---|---|
| `String createdBy` | `AuditorAware<String>` |
| `UUID createdBy` | `AuditorAware<UUID>` |
| `Long createdBy` | `AuditorAware<Long>` |

Prefer storing a simple identifier such as a user ID or username. If you need to query full user details, you can use that ID to look up the user in a separate service.

## 7. Handling Cases Without a Current User

Not every save operation originates from a request with a logged-in user. For example:

- Scheduled data synchronization jobs.
- Workers processing messages from a queue.
- Data import scripts.
- Maintenance or migration tasks.
- Internal service-to-service calls without a user security context.

In those cases, `getCurrentAuditor()` may return `Optional.empty()`. When there is no auditor, the auditing infrastructure has no actor value to populate. If the audit field is required to have a value, clearly define a fallback policy.

Example fallback for background tasks:

```java
@Override
public Optional<String> getCurrentAuditor() {
    return Optional.ofNullable(SecurityContextHolder.getContext())
            .map(SecurityContext::getAuthentication)
            .filter(Authentication::isAuthenticated)
            .filter(authentication ->
                    !(authentication instanceof AnonymousAuthenticationToken))
            .map(Authentication::getName)
            .or(() -> Optional.of("system:scheduled-job"));
}
```

Be cautious with a global fallback: it will assign `system:scheduled-job` even when a user request loses its security context due to a configuration bug. Another approach is to use an explicit security principal for batch jobs or a dedicated business context mechanism.

Do not record `anonymousUser` as the auditor for unauthenticated requests if that has no business meaning. If the application permits anonymous operations, explicitly choose whether to store `null`, an actor like `anonymous`, or reject the operation.

## 8. Security Context in Asynchronous Tasks

By default, imperative applications typically use a thread-bound security context. When work is handed off to an executor or another thread, the context may not automatically propagate to the new thread.

For example, the request thread has user `alice`, but a task running in a thread pool might not see that authentication. In that case, `AuditorAware` returns empty or uses the fallback.

If you need to preserve the identity of the user who initiated the work, pass the actor ID as part of the command/message or use Spring Security's context propagation support for executors. For independently running tasks, record the executing system's actor rather than pretending it was the original request thread.

Do not store a direct reference to an `Authentication` object in the entity. Extract a stable identifier and store it in the audit property.

## 9. Distinguishing AuditorAware and DateTimeProvider

`AuditorAware` provides the actor; `DateTimeProvider` provides the current timestamp for date-time fields. These two SPIs have distinct purposes.

Example using `Clock` so timestamps can be tested:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.data.auditing.DateTimeProvider;

@Bean
Clock auditClock() {
    return Clock.systemUTC();
}

@Bean
DateTimeProvider auditDateTimeProvider(Clock auditClock) {
    return () -> Optional.of(Instant.now(auditClock));
}
```

Registering the provider in configuration:

```java
@Configuration
@EnableNeo4jAuditing(
        auditorAwareRef = "auditorProvider",
        dateTimeProviderRef = "auditDateTimeProvider",
        modifyOnCreate = true
)
public class Neo4jAuditingConfiguration {
}
```

If `dateTimeProviderRef` is not specified, Spring Data uses the default time provider. You only need to customize it when you want a fixed clock in tests, timezone normalization, or integration with a custom time source.

Date-time properties should use types supported by Spring Data auditing, typically `Instant`, `LocalDateTime`, `OffsetDateTime`, `Date`, `Calendar`, or an appropriate numeric time type. In distributed applications, `Instant` is usually convenient because it represents a UTC point in time independent of server timezones.

## 10. Integrating Auditing into Entities and Repositories

More complete entity example:

```java
@Node("Article")
public class Article {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    private String body;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    // Constructors, getters, and setters omitted.
}
```

Repository:

```java
public interface ArticleRepository
        extends Neo4jRepository<Article, Long> {
}
```

Service saving entities:

```java
@Service
public class ArticleService {

    private final ArticleRepository articleRepository;

    public ArticleService(ArticleRepository articleRepository) {
        this.articleRepository = articleRepository;
    }

    public Article create(String title, String body) {
        Article article = new Article();
        article.setTitle(title);
        article.setBody(body);

        return articleRepository.save(article);
    }

    public Article update(Long id, String title, String body) {
        Article article = articleRepository.findById(id)
                .orElseThrow(() -> new ArticleNotFoundException(id));

        article.setTitle(title);
        article.setBody(body);

        return articleRepository.save(article);
    }
}
```

If the current user is `alice`:

- When created, `createdBy` is populated with `alice`.
- When updated, `lastModifiedBy` is populated with the auditor of the update.
- `createdAt` records the creation time.
- `updatedAt` records the most recent update time.

With the default `modifyOnCreate = true` setting, modification fields can also be populated on the initial creation. If you want those fields to reflect only updates after creation, set `modifyOnCreate = false`.

## 11. Auditing and New Entity Detection

To distinguish creation from updates, Spring Data needs to determine whether an entity is in a new or existing state. The determination depends on entity metadata, especially ID and version.

In the example using `@GeneratedValue`, the ID is typically absent before the first save, so SDN can recognize a new entity. If the application assigns the ID manually before calling `save()`, pay attention to the newness detection strategy. An already populated ID can cause Spring Data to treat the entity as existing, depending on configuration and version metadata.

If you need to use assigned IDs, design newness detection explicitly—for example, by using a `@Version` property with a wrapper type that is null when the entity is new, or by implementing an appropriate newness detection mechanism. Test `@CreatedBy` and `@CreatedDate` specifically in the assigned-ID scenario; do not assume creation fields will always be populated simply because the repository calls `save()`.

`@CreatedBy` is not an auditing mechanism for every Cypher statement executed in the database. It belongs to the entity mapping lifecycle managed by SDN. If custom Cypher or the Neo4j Driver writes nodes directly, update the audit properties manually in the query or use an appropriate callback for the persistence flow.

## 12. Reactive Applications Using ReactiveAuditorAware

`AuditorAware<T>` is a synchronous SPI. If an application uses reactive repositories and reactive security, Spring Data provides a dedicated SPI called `ReactiveAuditorAware<T>`, which returns `Mono<T>`.

Example:

```java
@Component("reactiveAuditorProvider")
public class SpringSecurityReactiveAuditorAware
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return ReactiveSecurityContextHolder.getContext()
                .mapNotNull(SecurityContext::getAuthentication)
                .filter(Authentication::isAuthenticated)
                .filter(authentication ->
                        !(authentication instanceof AnonymousAuthenticationToken))
                .mapNotNull(Authentication::getName);
    }
}
```

Reactive auditing configuration uses the corresponding `ReactiveAuditorAware` bean. The reactive security context is read via `ReactiveSecurityContextHolder`, not the imperative thread-local `SecurityContextHolder`.

Do not call `block()` to convert a `Mono` auditor into an `Optional` in a reactive flow. Doing so can block threads and negate the benefits of the reactive context. Choose the right SPI for your stack:

| Application | SPI |
|---|---|
| Spring MVC / imperative repository | `AuditorAware<T>` |
| WebFlux / reactive repository | `ReactiveAuditorAware<T>` |

## 13. Testing AuditorAware

You should test both retrieving the principal and confirming that SDN actually writes the values to the graph.

### Unit Test for AuditorAware

You can place a mock authentication into the security context and verify the returned value:

```java
@Test
void shouldReturnAuthenticatedUsername() {
    Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                    "alice", "n/a",
                    AuthorityUtils.createAuthorityList("ROLE_USER"));

    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(authentication);
    SecurityContextHolder.setContext(context);

    try {
        assertEquals(
                Optional.of("alice"),
                auditorAware.getCurrentAuditor());
    } finally {
        SecurityContextHolder.clearContext();
    }
}
```

Additional tests should cover missing authentication, unauthenticated authentication, and anonymous authentication. Always clear the security context after each test to prevent state leakage into other tests.

### Integration Test with Neo4j

A repository integration test can verify creation and modification metadata:

```java
@DataNeo4jTest
@Import({Neo4jAuditingConfiguration.class,
         SpringSecurityAuditorAware.class})
class ArticleAuditingTest {

    @Autowired
    private ArticleRepository articleRepository;

    @Test
    void shouldSetCreatedAndModifiedAuditor() {
        // Set security context for user "alice".
        // Create Article and call save().
        // Assert createdBy = "alice".
        // Switch context to user "bob".
        // Update Article and call save().
        // Assert createdBy is still "alice".
        // Assert lastModifiedBy = "bob".
    }
}
```

The test suite should include:

1. Saving a new entity with a valid auditor.
2. Updating the entity by a different auditor.
3. `createdBy` remaining unchanged after creation.
4. `lastModifiedBy` reflecting the most recent modifier.
5. Missing security context and the `Optional.empty()` or fallback policy.
6. Anonymous authentication not being mistakenly recorded as a real user.
7. Entities with assigned IDs being properly recognized as new or existing.
8. Custom Cypher not being assumed to trigger auditing callbacks automatically.
9. Reactive applications using `ReactiveAuditorAware` and Reactor Context.

In integration tests, verify persisted values by reloading the entity or querying properties on the node. Checking only that `getCurrentAuditor()` returns the right value does not prove that the auditing infrastructure is enabled and wired to the repository.

## 14. Common Issues

| Issue | Cause | Resolution |
|---|---|---|
| `createdBy` is always null | Auditing not enabled or auditor provider missing | Check `@EnableNeo4jAuditing` and bean reference |
| Auditor bean not found | Wrong `auditorAwareRef` name | Use the exact bean name in the application context |
| Auditor conversion error | Generic type does not match audit property | Align `AuditorAware<T>` with the property type |
| `anonymousUser` written to graph | Anonymous authentication not filtered out | Exclude `AnonymousAuthenticationToken` |
| Batch job has no actor | No SecurityContext present | Define a system actor or pass an explicit actor ID |
| Async task loses auditor | Security context not propagated to executor | Use context propagation or pass actor ID in the command |
| `createdBy` not populated with assigned ID | Spring Data does not recognize entity as new | Check newness detection and `@Version` |
| Tracking only timestamps without an auditor | Mistakenly thinking all auditing requires AuditorAware | Only date annotations and enabling auditing are needed |
| Custom Cypher does not update audit fields | Query bypasses entity auditing lifecycle | Set audit properties in Cypher or use an appropriate callback |
| Using synchronous AuditorAware in a reactive app | Reading wrong context or blocking threads | Use `ReactiveAuditorAware` |
| `lastModifiedBy` has a value upon creation | `modifyOnCreate` defaults to true | Set `modifyOnCreate = false` if business logic requires |

## 15. Self-Check

1. How do `@CreatedBy` and `@LastModifiedBy` differ in timing and meaning?
2. When does an application need to implement `AuditorAware<T>`?
3. What is the role of `@EnableNeo4jAuditing`?
4. What component does `auditorAwareRef` point to?
5. Why must the generic type of `AuditorAware` match the audit property type?
6. How do you extract the username from Spring Security's `Authentication`?
7. Why should `AnonymousAuthenticationToken` be excluded?
8. How should the auditor be handled when a background job runs without a user?
9. How does `AuditorAware` differ from `DateTimeProvider`?
10. Why can an assigned ID affect population of creation fields?
11. Why can't custom Cypher be assumed to automatically run auditing callbacks?
12. Which SPI must reactive applications use instead of synchronous `AuditorAware`?

Create an `Article` entity with `createdBy`, `lastModifiedBy`, `createdAt`, and `updatedAt`. Enable auditing with `@EnableNeo4jAuditing`, implement `AuditorAware<String>` reading the username from Spring Security, and save an entity under user `alice`. Then switch the security context to `bob`, update the entity, and verify that the creator remains `alice` while the last modifier is `bob`. Finally, test an anonymous request and a background task using a system actor.

## References

- [Spring Data Neo4j — Auditing](https://docs.spring.io/spring-data/neo4j/reference/auditing.html)
- [Spring Data Neo4j — FAQ: How do I audit entities?](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — EnableNeo4jAuditing API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/config/EnableNeo4jAuditing.html)
- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html)
- [Spring Data Commons — AuditorAware API](https://docs.spring.io/spring-data/commons/reference/api/org/springframework/data/domain/AuditorAware.html)
