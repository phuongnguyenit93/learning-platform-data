# Enabling @EnableNeo4jAuditing for Synchronous Applications

When an application persists nodes using Spring Data Neo4j, it often needs to know when a record was created, who created it, when the most recent update occurred, and who performed it. You can assign these fields manually in each service, but that approach is error-prone when an entity is saved from multiple business flows.

Spring Data Neo4j integrates Spring Data auditing to automatically populate metadata during entity persistence. For synchronous applications, enable this mechanism with `@EnableNeo4jAuditing` on a Spring configuration class, then declare the audit fields in your entity. If you only track timestamps, no auditor provider is required; if you want to store the creator and modifier, add an `AuditorAware<T>` bean to return the current principal.

## 1. What Does Auditing Record?

Auditing tracks two groups of information:

| Annotation | Meaning | When Updated |
|---|---|---|
| `@CreatedDate` | Timestamp when the entity was created | When the entity is recognized as new |
| `@CreatedBy` | User or account that created the entity | When the entity is recognized as new |
| `@LastModifiedDate` | Timestamp when the entity was last modified | On create or update, depending on `modifyOnCreate` |
| `@LastModifiedBy` | User or account that last modified the entity | On create or update, depending on `modifyOnCreate` |

You can use each annotation independently. For example, a service that only needs `createdAt` and `updatedAt` only declares the two date-time fields. Storing a username is not required.

Auditing is metadata managed by the Spring Data Neo4j mapping layer. When an entity is saved via a repository or `Neo4jTemplate`, auditing can populate the fields before data is bound and written to Neo4j. It does not automatically turn every Cypher query into an audited operation.

## 2. Adding @EnableNeo4jAuditing to Configuration

The annotation to use is `org.springframework.data.neo4j.config.EnableNeo4jAuditing`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing
public class Neo4jAuditingConfiguration {
}
```

Place the configuration class in a package scanned by Spring component scanning. When the application starts, the annotation registers the auditing infrastructure for Spring Data Neo4j entities.

Do not confuse this annotation with `@EnableJpaAuditing`. `@EnableJpaAuditing` is for Spring Data JPA; Neo4j applications require `@EnableNeo4jAuditing`.

If your Spring Boot application already auto-configures `Neo4jTemplate`, `Neo4jClient`, and repositories, usually adding the auditing configuration class is sufficient. There is no need to manually create an auditing handler or callback unless you have special requirements.

## 3. Declaring Audit Fields in an Entity

Common Spring Data audit annotations reside in the `org.springframework.data.annotation` package. Example article entity:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Article")
public class Article {

    @Id
    private String slug;

    @Version
    private Long version;

    private String title;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedAt;

    protected Article() {
    }

    public Article(String slug, String title) {
        this.slug = slug;
        this.title = title;
    }

    public void rename(String title) {
        this.title = title;
    }

    public String getSlug() {
        return slug;
    }

    public String getTitle() {
        return title;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public String getLastModifiedBy() {
        return lastModifiedBy;
    }

    public Instant getLastModifiedAt() {
        return lastModifiedAt;
    }
}
```

In this example, `slug` is an application-assigned ID. The `@Version` field of type `Long` allows SDN to recognize a new entity when the version is still `null`, while also supporting optimistic locking on updates. Do not assign the version manually; let Spring Data Neo4j manage this field.

Audit fields do not require public setters if Spring Data can write values through the property access mechanism currently used by the entity. For immutable entities or custom constructor mapping, ensure that auditing metadata can be assigned according to the chosen mapping model.

## 4. Supported Data Types

Date-time fields can use modern Java time types, such as `Instant`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, or `ZonedDateTime`, if that type is supported by SDN. Spring Data auditing also supports `long`, `Long`, and legacy Java date-time types like `Date` and `Calendar`.

For new applications, `Instant` is usually the right choice for audit timestamps because it represents an absolute point in time. If business logic requires a local calendar date rather than an absolute instant, choose a date-time type that accurately reflects the meaning of the data.

The type of `@CreatedBy` and `@LastModifiedBy` must be compatible with the type returned by `AuditorAware<T>`. For example, if the entity uses `String createdBy`, the auditor provider should be `AuditorAware<String>`.

## 5. Tracking Timestamps Only: No AuditorAware Needed

This is a minimal variant of the configuration class in section 2. In an application, declare only one auditing configuration class that fits your needs; do not create multiple classes with the same name from the examples.

If you only want to automatically record creation and update timestamps, the minimal configuration is:

```java
@Configuration
@EnableNeo4jAuditing
public class Neo4jAuditingConfiguration {
}
```

The entity only needs two fields:

```java
@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant lastModifiedAt;
```

Spring Data uses the default `CurrentDateTimeProvider` to obtain the current time. You do not need to declare an `AuditorAware` if the entity has no `@CreatedBy` or `@LastModifiedBy` fields.

## 6. Providing the Actor with AuditorAware

This example replaces the minimal configuration in section 2 or section 5 when the entity has `@CreatedBy`/`@LastModifiedBy` fields.

When using `@CreatedBy` or `@LastModifiedBy`, auditing needs to know who is performing the operation. Spring Data provides the synchronous `AuditorAware<T>` interface in the `org.springframework.data.domain` package.

If the application uses Spring Security, you can retrieve the username from `SecurityContextHolder`:

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(auditorAwareRef = "auditorProvider")
public class Neo4jAuditingConfiguration {

    @Bean
    AuditorAware<String> auditorProvider() {
        return () -> Optional.ofNullable(
                SecurityContextHolder.getContext().getAuthentication()
            )
            .filter(Authentication::isAuthenticated)
            .filter(authentication -> !(authentication instanceof AnonymousAuthenticationToken))
            .map(Authentication::getName)
            .or(() -> Optional.of("system"));
    }
}
```

`auditorAwareRef` points to the bean named `auditorProvider`. When there is an authenticated user, the provider returns the username. For requests without a principal or background jobs, the example uses the value `system` as a fallback actor. If the system does not use Spring Security, implement `AuditorAware` based on the user context or service account that the application uses.

Do not return a fixed username for all real requests if the application needs per-user traceability. Fallback values like `system` are only appropriate for system tasks, background jobs, or cases without an interactive user.

## 7. Full Configuration for Auditor and Time

This is the full variant replacing the configuration classes in sections 2, 5, or 6 if the application needs to customize both the actor and the timestamp.

`@EnableNeo4jAuditing` allows specifying both an actor provider bean and a time provider bean. The following example uses a `Clock` so time can be substituted in integration tests:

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
    auditorAwareRef = "auditorProvider",
    dateTimeProviderRef = "auditingDateTimeProvider",
    modifyOnCreate = true,
    setDates = true
)
public class Neo4jAuditingConfiguration {

    @Bean
    AuditorAware<String> auditorProvider() {
        return () -> Optional.of("system");
    }

    @Bean
    Clock auditingClock() {
        return Clock.systemUTC();
    }

    @Bean
    DateTimeProvider auditingDateTimeProvider(Clock auditingClock) {
        return () -> Optional.of(Instant.now(auditingClock));
    }
}
```

In a real application, replace the fixed actor provider with one that retrieves the current principal as shown in the previous section. `DateTimeProvider` returns `Optional<TemporalAccessor>`; `Instant` satisfies this contract and is converted to the corresponding audit property type.

It is not necessary to configure a custom `DateTimeProvider` if you only need the current time. This example is useful when you want to use a consistent `Clock`, test deterministic timestamps, or apply a custom time policy.

## 8. Meaning of @EnableNeo4jAuditing Attributes

The annotation has the following main configuration attributes:

| Attribute | Default | Meaning |
|---|---:|---|
| `auditorAwareRef` | `""` | Name of the `AuditorAware` bean providing the current actor |
| `dateTimeProviderRef` | `""` | Name of the `DateTimeProvider` bean providing the current time |
| `modifyOnCreate` | `true` | Whether to populate `@LastModifiedBy` and `@LastModifiedDate` fields upon entity creation |
| `setDates` | `true` | Whether to populate audit date-time fields |

If `modifyOnCreate = true`, a new entity typically has both creation metadata and modification metadata with the same initial actor/timestamp. If set to `false`, the modified fields are only populated on subsequent updates.

`setDates = false` disables automatic population of date-time fields; it does not replace the auditor configuration for `@CreatedBy` and `@LastModifiedBy`. Choose values according to your application's audit policy, and do not change the defaults unless there is a specific business requirement.

## 9. When Does Auditing Run?

Auditing integrates with the Spring Data Neo4j entity mapping lifecycle. When an entity is saved via a repository or template, Spring Data determines whether the entity is new or existing, fetches the required timestamp and actor, and populates the annotated fields before binding data to write.

Repository example:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ArticleRepository extends Neo4jRepository<Article, String> {
}
```

Service creating and updating entities:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ArticleService {

    private final ArticleRepository repository;

    public ArticleService(ArticleRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Article create(String slug, String title) {
        return repository.save(new Article(slug, title));
    }

    @Transactional
    public Article rename(String slug, String title) {
        Article article = repository.findById(slug)
            .orElseThrow(() -> new IllegalArgumentException("Article not found"));

        article.rename(title);
        return repository.save(article);
    }
}
```

When `create` saves a new entity, SDN populates `createdAt`, `createdBy`, and the modified fields according to configuration. When `rename` saves an existing entity, `createdAt` and `createdBy` remain unchanged; `lastModifiedAt` and `lastModifiedBy` are updated.

Auditing does not replace transactions. `@Transactional` defines the business commit/rollback boundary; auditing only supplements metadata on the entity during the mapping process.

## 10. Auditing with Neo4jTemplate

`Neo4jTemplate` also uses Spring Data Neo4j's mapping infrastructure. Therefore, when saving an entity with `template.save(entity)`, auditing fields can be populated just as when saving via a repository.

```java
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ArticleTemplateService {

    private final Neo4jTemplate template;

    public ArticleTemplateService(Neo4jTemplate template) {
        this.template = template;
    }

    @Transactional
    public Article save(Article article) {
        return template.save(article);
    }
}
```

The key point is that the operation must go through the entity persistence mechanism managed by Spring Data Neo4j. A Cypher query executed directly via `Neo4jClient` or the Neo4j Java Driver does not automatically trigger entity auditing callbacks. If the application requires auditing for direct write queries, you must pass the actor/timestamp and update the audit properties within the query itself, or route the operation through an appropriate entity persistence path.

## 11. Entities with Assigned IDs and New Entity Detection

Auditing needs to know whether an entity is new or already persisted in order to decide when to populate `@CreatedBy` and `@CreatedDate`. If the ID is assigned manually upon object creation, SDN cannot rely solely on the ID to distinguish those two states.

For entities using assigned IDs, declaring a `@Version` field of type `Long` is the standard way for Spring Data Neo4j to recognize a new entity when the version is still `null`. SDN will manage the version on save; do not assign the version value manually in the service.

If using a generated ID, SDN can recognize a new entity through the unassigned ID. Regardless of which ID strategy you choose, test the initial save to confirm that `@Created*` fields are populated and subsequent updates do not overwrite creation metadata.

## 12. Auditing and Custom Cypher

Auditing is triggered when Spring Data Neo4j processes an entity through the mapping lifecycle. Raw Cypher operations do not instantiate entities for mapping, so they do not automatically invoke the auditing handler.

Example of a direct write query:

```java
neo4jClient.query("""
    MATCH (a:Article {slug: $slug})
    SET a.title = $title
    """)
    .bind(slug).to("slug")
    .bind(title).to("title")
    .run();
```

The query above only changes `title`. It does not automatically update `lastModifiedAt` or `lastModifiedBy`. If auditing is needed for this write path, you can add the audit parameters explicitly:

```cypher
MATCH (a:Article {slug: $slug})
SET a.title = $title,
    a.lastModifiedAt = $modifiedAt,
    a.lastModifiedBy = $modifiedBy
```

Ensure that the actor and timestamp are obtained from the same application policy. Avoid letting some write flows update audit metadata automatically while other flows silently skip it.

## 13. Testing Auditing in Synchronous Applications

Integration tests should verify both creation and updates. You can use a fixed `AuditorAware` and `DateTimeProvider` so that test results do not depend on the current user or system clock.

Cases to test:

1. When saving a new entity, `createdAt` and `createdBy` are populated.
2. With `modifyOnCreate = true`, `lastModifiedAt` and `lastModifiedBy` are also populated on creation.
3. When updating an entity, `created*` fields remain unchanged.
4. `lastModified*` fields change according to the actor and timestamp of the update.
5. With `modifyOnCreate = false`, modified fields are not populated on creation and are populated on the first update.
6. With `setDates = false`, date fields are not automatically updated.
7. When only date-time fields are present, the application works without needing an `AuditorAware`.
8. For entities with assigned IDs, confirm that SDN correctly detects the new state via the version field.
9. A direct Cypher write query does not automatically populate audit metadata unless the query itself updates those properties.

Re-read the entity using a repository or template after saving to verify that the metadata actually resides in the database, rather than only inspecting the object before writing.

## 14. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Audit fields remain null | `@EnableNeo4jAuditing` is not enabled or the configuration class is not scanned | Place the annotation on a `@Configuration` class in a scanned package. |
| `@CreatedBy` and `@LastModifiedBy` are not populated | `AuditorAware` is not declared or `auditorAwareRef` has the wrong bean name | Create a bean of the right type and reference the exact name. |
| Actor value has the wrong type | Generic `AuditorAware<T>` does not match the audit field type | Use the same type, e.g., `AuditorAware<String>` with a `String` field. |
| `@CreatedDate` is not populated with an assigned ID | SDN does not recognize the entity as new | Use `@Version Long` for assigned-ID entities and verify the initial version is null. |
| `createdAt` changes on update | Confused `@CreatedDate` with `@LastModifiedDate` or manually set the field in a service | Let auditing manage creation fields and do not overwrite them manually. |
| `lastModifiedAt` is not populated on creation | Configured `modifyOnCreate = false` | Re-enable it if you want modified metadata populated from the initial creation. |
| Custom Cypher does not update audit fields | Raw Cypher bypasses the entity mapping lifecycle | Bind actor/time and update properties in Cypher or save via the SDN entity API. |
| Test timestamps vary across machines | Using the system clock directly | Provide a `DateTimeProvider` backed by a replaceable `Clock`. |

## 15. Procedure to Enable Auditing

1. Determine whether you need to track timestamps, actors, or both.
2. Add `@EnableNeo4jAuditing` to a `@Configuration` class scanned by Spring.
3. Annotate the entity with `@CreatedDate`, `@LastModifiedDate`, and actor annotations as needed.
4. If using `@CreatedBy` or `@LastModifiedBy`, create an `AuditorAware<T>` and configure `auditorAwareRef`.
5. If a custom time source is needed, create a `DateTimeProvider` and configure `dateTimeProviderRef`.
6. Choose `modifyOnCreate` and `setDates` according to the application's metadata policy.
7. Verify how SDN detects new entities, especially when IDs are manually assigned.
8. Save entities via a repository or `Neo4jTemplate` so the auditing lifecycle executes.
9. Review raw Cypher write paths and add explicit audit metadata if required.
10. Write integration tests for create, update, actor, timestamp, and custom configurations.

## 16. Key Takeaways

To enable auditing for a synchronous Spring Data Neo4j application, add `@EnableNeo4jAuditing` to a Spring configuration class. Use `@CreatedDate` and `@LastModifiedDate` to track timestamps; use `@CreatedBy` and `@LastModifiedBy` to track actors. `AuditorAware<T>` is only needed when actor fields are present. You can customize the time source using `DateTimeProvider`.

By default, both `modifyOnCreate` and `setDates` are `true`. Entities saved via a repository or `Neo4jTemplate` pass through the auditing mapping lifecycle; raw Cypher does not automatically trigger this mechanism. Ensure SDN correctly detects new entities, choose appropriate actors for requests and background jobs, and test creation and update behaviors separately so that audit metadata accurately reflects change history.

## References

- [Spring Data Neo4j – Auditing](https://docs.spring.io/spring-data/neo4j/reference/auditing.html)
- [Spring Data Neo4j – EnableNeo4jAuditing API](https://docs.spring.io/spring-data/data-graph/docs/8.0.6/api/org/springframework/data/neo4j/config/EnableNeo4jAuditing.html)
- [Spring Data Commons – Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html)
