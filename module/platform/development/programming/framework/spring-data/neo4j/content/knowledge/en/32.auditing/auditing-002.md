# @CreatedDate, @LastModifiedDate, @CreatedBy, and @LastModifiedBy

## Lesson Objectives

After this lesson, you will be able to:

- Explain the four Spring Data auditing annotations and the role of each field.
- Enable auditing for Spring Data Neo4j (SDN) using imperative or reactive configuration.
- Declare creation date, modification date, creator, and modifier metadata on node entities.
- Provide the current actor using `AuditorAware<T>` or `ReactiveAuditorAware<T>`.
- Customize the time source using `DateTimeProvider`.
- Understand when SDN populates metadata and the cases where auditing does not run automatically.
- Verify auditing during creation, updates, and when using business IDs.

## 1. What Problem Does Auditing Solve?

In an application using Neo4j, nodes often need to store data lifecycle information. For example, an article needs to record who created it, when it was created, who last modified it, and when that modification occurred.

If every service assigns these fields manually, the logic easily becomes duplicated and inconsistent. One write flow might forget to update `updatedAt`, another might overwrite `createdAt`, or the actor might be retrieved from a different source.

Spring Data provides auditing to automatically populate metadata during entity persistence. Spring Data Neo4j integrates this mechanism with SDN's mapping and entity callbacks. The annotations are shared with other Spring Data modules:

- `@CreatedDate`: timestamp when the entity was created.
- `@LastModifiedDate`: timestamp when the entity was last modified.
- `@CreatedBy`: user or principal who created the entity.
- `@LastModifiedBy`: user or principal who last modified the entity.

Auditing stores metadata as node properties through entity mapping. This is business data stored alongside the node, not a full historical log of every change. If you need to know all previous versions, old values, and who changed each field, you must design a separate audit log or event history.

## 2. Distinguishing the Four Annotations

| Annotation | Value Recorded | When Updated |
| --- | --- | --- |
| `@CreatedDate` | Entity creation timestamp | When SDN recognizes a new entity |
| `@LastModifiedDate` | Last modification timestamp | When the entity is persisted; also recorded on creation by default |
| `@CreatedBy` | Principal who created the entity | When SDN recognizes a new entity |
| `@LastModifiedBy` | Principal who last modified the entity | When the entity is persisted; also recorded on creation by default |

You can use only a subset of annotations. For example, if a system only needs to track timestamps, declare the two date fields and no `AuditorAware` is needed.

Date fields support Java time types such as `Instant`, `LocalDate`, `LocalDateTime`, other JDK date/time types, `long`, `Long`, `java.util.Date`, and `Calendar`. In new applications, `Instant` is usually the right choice to represent an absolute point in time in UTC.

Actor fields have a generic type matching `AuditorAware<T>`. For example, if `@CreatedBy` and `@LastModifiedBy` use `String`, the auditor provider must return `String`. If using another user domain type, the provider must return that exact type, and that type must be mappable under the SDN model.

## 3. Declaring Metadata on a Node Entity

Example of an `Article` node with all four auditing fields:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Article")
public class Article {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String updatedBy;

    protected Article() {
    }

    public Article(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public String getUpdatedBy() {
        return updatedBy;
    }

    public void setTitle(String title) {
        this.title = title;
    }
}
```

When saved via a repository or template, auditing values are populated by SDN before the entity is bound into Neo4j data. In the database, the `Article` node will have properties corresponding to `createdAt`, `updatedAt`, `createdBy`, and `updatedBy`.

Do not assign these fields manually in constructors or business setters. Let the auditing infrastructure manage them so that all write flows through SDN follow the same rule.

## 4. Enabling Auditing for Imperative Repositories

Declaring `@CreatedDate` or `@CreatedBy` annotations on an entity is not enough. The application must enable auditing so Spring registers the corresponding infrastructure and callbacks.

For imperative access, use `@EnableNeo4jAuditing` in the `org.springframework.data.neo4j.config` package:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing
public class Neo4jAuditingConfiguration {
}
```

Once enabled, SDN registers auditing callbacks to process metadata before binding an entity to a Neo4j record. If the entity only has `@CreatedDate` and `@LastModifiedDate`, there is no need to provide an `AuditorAware`.

If the entity has `@CreatedBy` or `@LastModifiedBy`, you must provide an `AuditorAware<T>` bean to determine the current principal.

## 5. Providing the Actor with AuditorAware

`AuditorAware<T>` is a Spring Data SPI. Its `getCurrentAuditor()` method returns an `Optional<T>`, allowing the auditing infrastructure to obtain the user or system performing the operation.

Simple example using a system account as the default principal:

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(auditorAwareRef = "auditorAware")
public class Neo4jAuditingConfiguration {

    @Bean
    AuditorAware<String> auditorAware() {
        return () -> Optional.of("system");
    }
}
```

This example is suitable for demonstration or for a background process with only a single system identity. In a multi-user application, the provider should obtain the principal from the security context or an authenticated verification mechanism.

Example with imperative Spring Security:

```java
import java.util.Optional;

import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

public class SecurityAuditorAware implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            return Optional.of("system");
        }

        return Optional.of(authentication.getName());
    }
}
```

Then register this implementation as a bean and reference it via `auditorAwareRef`. The generic type is `String`, because the entity declares `createdBy` and `updatedBy` fields of type `String`.

If `getCurrentAuditor()` returns `Optional.empty()`, auditing has no principal to populate into the By fields for that write. Decide clearly whether the application should leave them blank or use a system account for flows without a logged-in user.

## 6. Customizing Time with DateTimeProvider

By default, auditing uses `CurrentDateTimeProvider` to get the current timestamp. If you need control over the time source, you can provide a `DateTimeProvider` bean and specify its name via `dateTimeProviderRef`.

Example using Java's `Clock`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(
    auditorAwareRef = "auditorAware",
    dateTimeProviderRef = "dateTimeProvider"
)
public class Neo4jAuditingConfiguration {

    @Bean
    Clock auditingClock() {
        return Clock.systemUTC();
    }

    @Bean
    AuditorAware<String> auditorAware() {
        return () -> Optional.of("system");
    }

    @Bean
    DateTimeProvider dateTimeProvider(Clock auditingClock) {
        return () -> Optional.of(Instant.now(auditingClock));
    }
}
```

Using `Clock` has several benefits:

- You can standardize a UTC time source across services.
- You can substitute a fixed clock in tests for deterministic results.
- You can test creation and update logic without depending on wall-clock time.

Do not store server local time if the system runs across multiple nodes or geographic regions. Using `Instant` and normalizing to UTC makes comparison, sorting, and data synchronization easier.

## 7. Controlling Behavior on Creation

`@EnableNeo4jAuditing` has several important configuration attributes:

| Attribute | Default | Meaning |
| --- | --- | --- |
| `auditorAwareRef` | Empty string | Name of the bean providing the principal |
| `dateTimeProviderRef` | Empty string | Name of the bean providing the timestamp |
| `modifyOnCreate` | `true` | Whether to populate modification metadata upon entity creation |
| `setDates` | `true` | Whether to populate date fields |

With `modifyOnCreate = true`, when creating a new node, SDN also populates `@LastModifiedDate` and `@LastModifiedBy`. This ensures an entity always has information about its most recent persistence, even when just created.

If business rules require modification fields to appear only after the first update, you can set:

```java
@EnableNeo4jAuditing(
    auditorAwareRef = "auditorAware",
    modifyOnCreate = false
)
```

In that case, `@CreatedDate` and `@CreatedBy` are still recorded on creation; `@LastModifiedDate` and `@LastModifiedBy` are reserved for subsequent modifications.

If `setDates = false`, auditing does not populate date fields. Do not disable this attribute if entities rely on `@CreatedDate` or `@LastModifiedDate`.

## 8. Flow When Creating and Updating Entities

Suppose a service creates an article and then updates its title:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ArticleService {

    private final ArticleRepository articleRepository;

    public ArticleService(ArticleRepository articleRepository) {
        this.articleRepository = articleRepository;
    }

    @Transactional
    public Article create(String title) {
        return articleRepository.save(new Article(title));
    }

    @Transactional
    public Article rename(Long id, String newTitle) {
        Article article = articleRepository.findById(id)
            .orElseThrow();

        article.setTitle(newTitle);

        return articleRepository.save(article);
    }
}
```

Repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ArticleRepository
        extends Neo4jRepository<Article, Long> {
}
```

With the default auditing configuration and the current principal `alice`, the high-level flow is as follows:

| Event | `createdAt` | `updatedAt` | `createdBy` | `updatedBy` |
| --- | --- | --- | --- | --- |
| Created | Creation time | Creation time | alice | alice |
| Alice edits article | Unchanged | Edit time | Unchanged | alice |
| Bob edits article | Unchanged | New edit time | Unchanged | bob |

Values are generated by the auditing infrastructure when SDN prepares to persist the entity. Calling getters or merely loading the entity with `findById()` does not alter metadata.

## 9. Business IDs and New Entity Detection

SDN needs to know whether the entity being saved is new or already exists in order to distinguish `@Created*` and `@LastModified*` fields.

If using an SDN-generated ID via `@GeneratedValue`, SDN can use the ID state to determine newness in the standard workflow.

If the application assigns a business ID manually, such as `articleCode = "ART-2026-001"`, pay attention to the new-entity detection mechanism. In modern SDN, `@Version` is required when using a business ID so SDN can determine whether the entity has already been persisted.

Example:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Article")
public class ArticleWithBusinessId {

    @Id
    private String articleCode;

    @Version
    private Long version;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    public ArticleWithBusinessId(String articleCode) {
        this.articleCode = articleCode;
    }
}
```

`@Version` also provides optimistic locking when multiple transactions update the same entity. Do not manually increment or assign the version value in services; SDN manages this field.

If you use a business ID but omit `@Version`, SDN lacks sufficient information to reliably distinguish between new and existing states. As a result, creation metadata may not be handled as expected.

## 10. Auditing in Reactive Applications

For reactive repositories, use the `@EnableReactiveNeo4jAuditing` annotation instead of the imperative one. This annotation belongs to the `org.springframework.data.neo4j.config` package.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableReactiveNeo4jAuditing;

@Configuration
@EnableReactiveNeo4jAuditing(
    auditorAwareRef = "reactiveAuditorAware"
)
public class ReactiveNeo4jAuditingConfiguration {
}
```

The reactive provider must implement `ReactiveAuditorAware<T>` and return `Mono<T>`. Example using reactive Spring Security:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.core.context.SecurityContext;
import reactor.core.publisher.Mono;

@Configuration
public class ReactiveAuditorConfiguration {

    @Bean
    ReactiveAuditorAware<String> reactiveAuditorAware() {
        return () -> ReactiveSecurityContextHolder.getContext()
            .mapNotNull(SecurityContext::getAuthentication)
            .filter(authentication ->
                authentication.isAuthenticated()
                    && !(authentication instanceof AnonymousAuthenticationToken)
            )
            .map(Authentication::getName)
            .defaultIfEmpty("system");
    }
}
```

The reactive auditor retrieves the principal from the Reactor Security Context instead of relying on `ThreadLocal`. This fits Spring WebFlux and reactive pipelines because authentication info propagates along the subscription context.

Do not use an imperative `AuditorAware` to replace `ReactiveAuditorAware` in reactive infrastructure. The two types have different return contracts: `Optional<T>` versus `Mono<T>`.

## 11. Scope of Auditing Callbacks

SDN uses `AuditingBeforeBindCallback` to populate auditing fields before an entity is bound into a record saved in Neo4j. This callback belongs to the entity mapping lifecycle.

This means auditing is applied when persisting entities through abstractions such as:

- `Neo4jRepository.save()`.
- `Neo4jTemplate.save()`.
- Corresponding entity persistence flows in reactive repositories or `ReactiveNeo4jTemplate`.

If the application executes Cypher directly using `Neo4jClient` or the Neo4j Java Driver, entity auditing callbacks do not run automatically. Example:

```java
neo4jClient.query("""
    MATCH (a:Article {articleCode: $articleCode})
    SET a.title = $title
    """)
    .bind(articleCode).to("articleCode")
    .bind(title).to("title")
    .run();
```

This query mutates the node directly. SDN does not receive an entity to pass through the auditing callback, so `updatedAt` and `updatedBy` fields are not automatically updated.

If custom Cypher must preserve metadata, explicitly include timestamp and principal values as parameters or build an appropriate custom callback/logic. Do not assume that every change in Neo4j is observed by SDN auditing.

## 12. Common Mistakes

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Annotations present but auditing fields remain null | Auditing is not enabled | Add `@EnableNeo4jAuditing` or its reactive variant |
| Using `@CreatedBy` but no principal is recorded | `AuditorAware` not registered or provider returns empty | Provide `AuditorAware<T>` |
| Auditor type does not match property | Provider's generic type differs from field type | Align data types |
| Using imperative auditor in reactive app | Fails to read principal from Reactor Context | Use `ReactiveAuditorAware<T>` |
| `LastModifiedDate` missing on creation | `modifyOnCreate = false` was set | Review configuration |
| Timestamps drift across machines | Using local clock or inconsistent timezones | Use `Instant` and UTC |
| `CreatedDate` not populated with business ID | SDN cannot determine new vs. existing state | Declare `@Version` as required by SDN |
| Custom Cypher does not update metadata | Direct Cypher bypasses entity callback | Explicitly bind and update audit fields |
| Service manually overwrites `createdAt` | Mixing business logic and auditing responsibilities | Let callbacks manage audit fields |
| Unstable time-based tests | Relying on real system clock | Configure `DateTimeProvider` using a fixed `Clock` |

## 13. Auditing Implementation Workflow

When adding auditing to an entity, you can follow this sequence:

1. Determine which metadata needs to be stored: creation date, modification date, creator, and/or modifier.
2. Choose appropriate data types; typically `Instant` for timestamps and `String` or a user ID for principals.
3. Place annotations on entity fields.
4. Enable the proper auditing infrastructure: imperative or reactive.
5. If By fields are present, register the corresponding provider.
6. If time control is needed, provide a `DateTimeProvider`.
7. Check whether the entity uses a generated ID or a business ID; if a business ID, declare `@Version`.
8. Save the entity via a repository or template and read it back to verify.
9. Test creation, updates, and write flows using custom Cypher.
10. Ensure all write flows adhere to the same metadata policy.

## 14. Self-Check Questions

1. How does `@CreatedDate` differ from `@LastModifiedDate` in terms of when they are updated?
2. When is `AuditorAware<T>` required?
3. Why must `@CreatedBy` and `@LastModifiedBy` share the same generic type as the provider?
4. Which annotation enables auditing for imperative SDN?
5. Which annotation enables auditing for reactive SDN?
6. What is the role of `DateTimeProvider`, and where does the default provider obtain the time?
7. Which fields are affected by `modifyOnCreate`?
8. Why is `@Version` necessary when an entity uses a business ID?
9. Why does calling `Neo4jClient` directly not trigger auditing callbacks?
10. When an application has no logged-in user, how can a system principal be represented?

## References

- [Spring Data Neo4j – Auditing](https://docs.spring.io/spring-data/neo4j/reference/auditing.html)
- [Spring Data Neo4j FAQ – Auditing Configuration](https://docs.spring.io/spring-data/neo4j/reference/faq.html#how-do-i-audit-entities)
- [EnableNeo4jAuditing API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/config/EnableNeo4jAuditing.html)
- [EnableReactiveNeo4jAuditing API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/config/EnableReactiveNeo4jAuditing.html)
- [Spring Data Commons – Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html)
- [Spring Data Neo4j – Metadata-based Mapping and @Version](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)

## Conclusion

The four annotations `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` help SDN automatically populate creation and update information for entities. To use them, the application must enable auditing with `@EnableNeo4jAuditing` or `@EnableReactiveNeo4jAuditing`. The By fields require a principal provider; Date fields use `DateTimeProvider`, which defaults to the current time.

Auditing callbacks run within SDN's entity persistence lifecycle, so repositories and templates can automatically populate metadata. Custom Cypher via `Neo4jClient` or the Driver does not pass through these callbacks and requires managing audit fields separately. When using a business ID, declare `@Version` so SDN can distinguish new entities from existing ones. Clearly designing the principal source, time source, and scope of write flows will keep audit metadata consistent across the entire graph application.
