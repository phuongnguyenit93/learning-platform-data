# Enabling @EnableReactiveNeo4jAuditing and ReactiveAuditorAware

Spring Data Neo4j (SDN) supports auditing to automatically record who created or modified an entity and when the operation occurred. In reactive applications, auditing must be enabled with `@EnableReactiveNeo4jAuditing`; the actor information is provided via `ReactiveAuditorAware<T>`. This interface returns a `Mono<T>`, allowing SDN to retrieve the auditor from the reactive context without blocking threads.

Auditing gives entities metadata about their origin and most recent update. For example, a `Person` node can store `createdBy`, `createdDate`, `lastModifiedBy`, and `lastModifiedDate`. Values are populated when the entity passes through SDN's reactive persistence. This mechanism is suitable for tracking an entity's current metadata; if you need a history of all changes, the application still needs a separate audit log or event store.

## 1. What Information Does Auditing Record?

Spring Data provides four main annotations:

| Annotation | Meaning | When Updated |
|---|---|---|
| `@CreatedBy` | Principal who created the entity | When the entity is created |
| `@CreatedDate` | Timestamp when the entity was created | When the entity is created |
| `@LastModifiedBy` | Principal who last modified the entity | On creation or update depending on configuration |
| `@LastModifiedDate` | Timestamp when the entity was last modified | On creation or update depending on configuration |

The annotations reside in the `org.springframework.data.annotation` package. Each annotation can be used independently as needed. If the application only needs creation and modification timestamps, there is no need to implement `AuditorAware` or `ReactiveAuditorAware`; these two interfaces are only required when you want to populate the principal for `@CreatedBy` or `@LastModifiedBy`.

Auditing metadata typically consists of scalar properties such as username, user ID, and `Instant`. The auditor's generic type must be compatible with the type of properties annotated with `@CreatedBy` and `@LastModifiedBy`. Using a stable identifier such as a user ID or username is usually simpler than storing the `Authentication` object directly.

## 2. Enabling Reactive Auditing

Place `@EnableReactiveNeo4jAuditing` on a configuration class scanned by Spring:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableReactiveNeo4jAuditing;

@Configuration
@EnableReactiveNeo4jAuditing
public class Neo4jReactiveAuditingConfiguration {
}
~~~

This annotation belongs to the `org.springframework.data.neo4j.config` package and has been available since Spring Data Neo4j 6.0. It registers the auditing infrastructure using reactive infrastructure for SDN entities.

When you need to record the creator or modifier, also declare a `ReactiveAuditorAware<T>` bean and point to it using the `auditorAwareRef` attribute. Example:

~~~java
@Configuration
@EnableReactiveNeo4jAuditing(
    auditorAwareRef = "reactiveAuditorAware"
)
public class Neo4jReactiveAuditingConfiguration {
}
~~~

The name `reactiveAuditorAware` must match the bean name registered in the application context. If only date metadata is needed, auditing can be enabled without providing an auditor bean.

Do not use `@EnableNeo4jAuditing` for the reactive persistence path. That annotation enables imperative auditing and uses `AuditorAware<T>` returning `Optional<T>`. For reactive repositories, use `@EnableReactiveNeo4jAuditing` along with `ReactiveAuditorAware<T>`.

## 3. Declaring Auditing Metadata on Entities

Example of a `Person` entity storing creator, modifier, and timestamp information:

~~~java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdDate;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedDate;

    protected Person() {
    }

    public Person(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public Instant getCreatedDate() {
        return createdDate;
    }

    public String getLastModifiedBy() {
        return lastModifiedBy;
    }

    public Instant getLastModifiedDate() {
        return lastModifiedDate;
    }

    public void rename(String name) {
        this.name = name;
    }
}
~~~

SDN auditing populates the annotated properties when the entity is saved via a reactive repository or reactive template. Do not manually set `createdDate` or `lastModifiedDate` in services if you want auditing to manage them consistently. For immutable domain models, ensure the mapping model supports creating new instances with auditing values applied.

## 4. Implementing ReactiveAuditorAware<T>

`ReactiveAuditorAware<T>` belongs to the `org.springframework.data.domain` package. The interface has a single method `getCurrentAuditor()` returning `Mono<T>`:

~~~java
import org.springframework.data.domain.ReactiveAuditorAware;
import reactor.core.publisher.Mono;

public class CurrentUserAuditorAware
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return Mono.just("system");
    }
}
~~~

The example above uses a fixed auditor to illustrate the interface contract. In real applications, the value typically comes from the authenticated user or a system identifier for a background task. The `String` generic means `@CreatedBy` and `@LastModifiedBy` properties in the entity should also accept `String` values.

`Mono.just("system")` is not an appropriate implementation for all requests. Using a single fixed value across the application gives every entity the same auditor and loses information about who performed the action. Retrieve the principal from the request's authentication context or a dedicated system identifier for background tasks.

## 5. Retrieving the Auditor from the Spring Security Reactive Context

In a WebFlux application using reactive Spring Security, authentication info is stored in the Reactor Context. Use `ReactiveSecurityContextHolder` to obtain `Authentication`; do not read the imperative `SecurityContextHolder` or `ThreadLocal` in a reactive flow.

~~~java
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.core.context.SecurityContext;
import reactor.core.publisher.Mono;

public class SecurityReactiveAuditorAware
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .filter(Authentication::isAuthenticated)
            .filter(authentication ->
                !(authentication instanceof AnonymousAuthenticationToken))
            .flatMap(authentication ->
                Mono.justOrEmpty(authentication.getName()))
            .filter(name -> !name.isBlank());
    }
}
~~~

Processing flow:

1. `ReactiveSecurityContextHolder.getContext()` retrieves the security context from the Reactor Context.
2. `map(SecurityContext::getAuthentication)` retrieves the authenticated principal.
3. `filter(Authentication::isAuthenticated)` filters out unauthenticated instances.
4. The `AnonymousAuthenticationToken` filter excludes anonymous principals if the application enables anonymous authentication.
5. `getName()` extracts the principal name; `Mono.justOrEmpty` handles missing names.
6. The final `filter` excludes blank strings.

If there is no security context or no valid principal, the publisher completes empty. This signals an undetermined auditor. Do not automatically treat anonymous users as logged-in users.

## 6. Registering the Auditor Bean and Enabling the Annotation

Combining the auditor with reactive auditing configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.data.neo4j.config.EnableReactiveNeo4jAuditing;

@Configuration
@EnableReactiveNeo4jAuditing(
    auditorAwareRef = "reactiveAuditorAware",
    modifyOnCreate = true
)
public class Neo4jReactiveAuditingConfiguration {

    @Bean
    ReactiveAuditorAware<String> reactiveAuditorAware() {
        return new SecurityReactiveAuditorAware();
    }
}
~~~

The default bean name is derived from the `reactiveAuditorAware` method name; the `auditorAwareRef` value must match exactly. You can use `@Component` on the implementation instead of `@Bean`, as long as the bean is discovered and the referenced name matches.

Notable attributes of `@EnableReactiveNeo4jAuditing`:

| Attribute | Default | Effect |
|---|---:|---|
| `auditorAwareRef` | Empty string | Name of the bean providing the current auditor |
| `modifyOnCreate` | `true` | Populate modification metadata upon entity creation |
| `setDates` | `true` | Enable updating creation and modification date properties |
| `dateTimeProviderRef` | Empty string | Name of a `DateTimeProvider` bean customizing the time source |

If you want `lastModifiedBy` and `lastModifiedDate` populated from initial creation, keep `modifyOnCreate = true`. If you only want modified fields populated after subsequent updates, set this attribute to `false`.

## 7. Distinguishing Auditor and DateTimeProvider

The auditor answers "who performed the operation?". The date-time provider answers "what time is it now?". These are two separate data sources:

- `ReactiveAuditorAware<T>` provides values for `@CreatedBy` and `@LastModifiedBy`.
- `DateTimeProvider` provides timestamps for `@CreatedDate` and `@LastModifiedDate`.

Applications tracking only timestamps can enable auditing without needing a `ReactiveAuditorAware`. If you want to control the clock for testing or use a custom time source, declare a `DateTimeProvider` and specify `dateTimeProviderRef`.

Example configuration for a provider using Java's clock:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;

@Configuration
public class AuditTimeConfiguration {

    @Bean
    Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean
    DateTimeProvider auditDateTimeProvider(Clock auditClock) {
        return () -> Optional.of(Instant.now(auditClock));
    }
}
~~~

When using this provider, add `dateTimeProviderRef = "auditDateTimeProvider"` to `@EnableReactiveNeo4jAuditing`. `DateTimeProvider` is an SPI for supplying timestamps; it does not replace `ReactiveAuditorAware` and does not retrieve principals from the security context.

## 8. Handling When There Is No Auditor

`ReactiveAuditorAware` can return `Mono.empty()` when the actor cannot be determined. For example:

- A request without a logged-in user.
- A scheduled background task not tied to a user session.
- A security context not propagated to the publisher saving the entity.
- A principal not meeting the application's validity criteria.

Define the policy by use case:

| Context | Suggested Policy |
|---|---|
| User request requiring login | Reject the request at the security/service layer if principal is missing |
| Background task with clear identity | Supply a system auditor such as `batch-import` |
| Tracking only creation/update dates | No auditor bean required |
| Principal may be unknown | Allow `Mono.empty()` and accept that auditor fields remain unpopulated |

Do not use a `system` fallback for every missing security context case if doing so masks security misconfigurations. If you have background tasks, distinguish them clearly from user requests and provide an intentional system identifier.

## 9. Reactive Context and ThreadLocal Limitations

A reactive pipeline does not guarantee that a task always runs on the same thread. Therefore, do not retrieve the auditor using `SecurityContextHolder.getContext()` in a reactive service assuming `ThreadLocal` always holds the right principal.

`ReactiveSecurityContextHolder` reads information attached to the Reactor Context. For the auditor to work:

- Security components must place the authentication into the reactive context.
- Do not split off publishers with standalone `subscribe()` calls expecting the caller's context to propagate to an independent publisher.
- Do not call `block()` to synchronously retrieve the auditor.
- Keep the entity save operation within the same reactive pipeline so SDN can access the context.
- For background tasks, explicitly determine a system auditor rather than relying on a request's security context.

Switching schedulers via `publishOn` or `subscribeOn` does not mean the Reactor Context is lost; context propagates along the subscriber chain rather than being bound directly to a thread like `ThreadLocal`.

## 10. When Does Auditing Run and Which Write Paths Does It Cover?

Auditing is applied while SDN processes an entity before persistence completes. When using a reactive repository or reactive template, SDN invokes the reactive auditing infrastructure and awaits the publisher supplying the auditor before completing metadata updates.

Example repository:

~~~java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface PersonRepository
        extends ReactiveNeo4jRepository<Person, Long> {
}
~~~

Saving an entity via the repository:

~~~java
import reactor.core.publisher.Mono;

public Mono<Person> createPerson(Person person) {
    return personRepository.save(person);
}
~~~

When the publisher completes, the entity has been saved with the corresponding auditing fields. Consume the publisher reactively at the caller layer; do not call `subscribe()` inside the service to trigger saving on its own.

If using raw Cypher via `Neo4jClient` to `CREATE` or `SET` nodes directly, do not assume auditing metadata is populated automatically. Raw Cypher does not pass through the entity mapping pipeline where auditing is applied. When metadata is needed in custom Cypher, explicitly pass and update those properties or use a mapping-aware persistence API.

## 11. Auditing Is Not a Complete Change History

`@CreatedBy` and `@CreatedDate` store initial creation information. `@LastModifiedBy` and `@LastModifiedDate` store the most recent modification. Modified fields are overwritten on subsequent saves; they do not retain all previous values.

If business requirements need to know every change—for example, who changed a name from which old value to which new value—design a dedicated history mechanism:

- Create an audit/event node for each change.
- Write the event in the same transaction if graph changes and events must commit together.
- Use an outbox if events must be reliably published to another system.
- Define retention, read permissions, and protection for audit data.

Do not use the four auditing fields as an event log. They only provide current entity metadata.

## 12. Testing Reactive Auditing

You can unit test `ReactiveAuditorAware` independently with Reactor Test. Example testing retrieving the auditor from the reactive security context:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.core.context.SecurityContextImpl;
import reactor.test.StepVerifier;

class SecurityReactiveAuditorAwareTest {

    @Test
    void shouldReturnAuthenticatedPrincipal() {
        var authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                "user-42", "n/a", java.util.List.of()
            );

        var securityContext = new SecurityContextImpl(authentication);
        var auditorAware = new SecurityReactiveAuditorAware();

        StepVerifier.create(
                auditorAware.getCurrentAuditor()
                    .contextWrite(
                        ReactiveSecurityContextHolder.withSecurityContext(
                            reactor.core.publisher.Mono.just(securityContext)
                        )
                    )
            )
            .expectNext("user-42")
            .verifyComplete();
    }
}
~~~

This tests the auditor provider; you also need integration tests with a reactive Neo4j repository to verify that `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate`, and `@LastModifiedDate` properties are persisted properly.

Cases to test:

1. Creating an entity with an authenticated principal: `createdBy` and `createdDate` are populated.
2. Updating an entity: `lastModifiedBy` and `lastModifiedDate` reflect the most recent edit.
3. Creating an entity when `modifyOnCreate = false`: modified metadata is not populated on creation.
4. Missing security context: `ReactiveAuditorAware` emits empty according to policy.
5. Anonymous authentication: `anonymousUser` is not mistakenly assigned as a real auditor.
6. Background task: system auditor is used properly if configured by that policy.
7. Raw Cypher: verify auditing is not automatically applied without entity mapping.

## 13. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `@EnableNeo4jAuditing` in a reactive persistence path | Configuration uses imperative auditing | Use `@EnableReactiveNeo4jAuditing` |
| Using `AuditorAware<T>` instead of `ReactiveAuditorAware<T>` | Retrieves auditor synchronously, ignoring reactive context | Implement `ReactiveAuditorAware<T>` |
| Wrong `auditorAwareRef` name | Auditor provider bean cannot be found | Match against the bean name in the application context |
| Reading `SecurityContextHolder` in WebFlux | May fail to retrieve the right principal across thread switches | Use `ReactiveSecurityContextHolder` |
| Returning a fixed auditor for every request | All records have the same actor | Retrieve the current principal or use a system identifier per use case |
| Not handling `Mono.empty()` | Auditor fields may remain unpopulated unexpectedly | Define a policy for missing principals |
| Calling `block()` inside `getCurrentAuditor()` | Blocks the reactive pipeline | Return a publisher from the authentication source |
| Expecting auditing to run automatically with raw Cypher | Metadata is not updated automatically through entity mapping | Manage properties manually or use repository/template |
| Using `@LastModifiedBy` as full history | Only retains the most recent modifier | Create a separate audit log/event |

## 14. Procedure to Enable Reactive Auditing

1. Ensure the application uses reactive SDN repositories or a reactive template.
2. Annotate tracked properties with `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate`, and `@LastModifiedDate`.
3. Add `@EnableReactiveNeo4jAuditing` to a configuration class scanned by Spring.
4. If principal tracking is needed, create a `ReactiveAuditorAware<T>` bean with a clear name.
5. Set `auditorAwareRef` to match the bean name.
6. Retrieve the principal from Reactor Context, typically via `ReactiveSecurityContextHolder` in WebFlux.
7. Define behavior when no auditor is present and how background tasks are identified.
8. Use a reactive repository/template to save entities and verify metadata after the publisher completes.
9. Use separate audit events if a full history of all changes is required.

## 15. Self-Check

1. What is the role of `@EnableReactiveNeo4jAuditing` in a reactive SDN application?
2. How does `ReactiveAuditorAware<T>` differ from `AuditorAware<T>` in return type and execution context?
3. When does an application not need to declare a `ReactiveAuditorAware`?
4. Why should you use `ReactiveSecurityContextHolder` instead of `SecurityContextHolder` in WebFlux?
5. What in the Spring context must `auditorAwareRef` match?
6. How does `modifyOnCreate` affect `@LastModifiedBy` and `@LastModifiedDate`?
7. What happens when `getCurrentAuditor()` returns `Mono.empty()`?
8. Why does raw Cypher via `Neo4jClient` not automatically receive auditing metadata?
9. When is a separate audit log needed instead of relying solely on `@LastModifiedBy`?

`@EnableReactiveNeo4jAuditing` enables auditing infrastructure for reactive SDN, while `ReactiveAuditorAware<T>` provides the principal via `Mono<T>`. Retrieve the actor from the Reactor Context, configure the exact bean reference, and define clear behavior when no principal is available. The four auditing fields show who created, who modified, and the most recent timestamps; if a full history is required, add dedicated events or an audit log.

References:

- [Spring Data Neo4j – Auditing](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [EnableReactiveNeo4jAuditing API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/config/EnableReactiveNeo4jAuditing.html)
- [ReactiveAuditorAware API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/domain/ReactiveAuditorAware.html)
- [Spring Data Commons – ReactiveAuditorAware](https://docs.spring.io/spring-data/commons/reference/auditing.html)
