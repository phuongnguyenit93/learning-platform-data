# @CreatedBy, @LastModifiedBy, and AuditorAware

A record with creation and modification timestamps still does not answer who performed the change. In an e-learning application, the creator of a note may be a learner, a later editor may be a reviewer, and a data normalization run may be executed by a background job. Spring Data JPA provides `@CreatedBy`, `@LastModifiedBy`, and `AuditorAware` to attach the identity of the acting user or process to an entity.

This lesson belongs to the **Auditing** chapter of Spring Data JPA. The goal is to build an actor-recording mechanism backed by a reliable identity source that aligns with the entity lifecycle, transaction boundaries, and persistence-layer testing. Examples use Java 17, Spring Boot 3.x, Spring Data JPA 3.x, Spring Security 6.x, and `jakarta.persistence` imports.

## 1. Each component answers one question

| Component | Question answered | Example |
| --- | --- | --- |
| `@CreatedBy` | Who is recorded as the entity creator? | `usr:1042` |
| `@LastModifiedBy` | Who is recorded on the most recent update? | `usr:2087` |
| `AuditorAware<T>` | In the current execution context, what identity should be assigned? | Reading user ID from the authenticated principal |
| `@CreatedDate` | When was the entity created? | An `Instant` value |
| `@LastModifiedDate` | When was the entity most recently updated? | An `Instant` value |

The first two annotations are metadata on the entity. They do not log users in by themselves, do not automatically know the application's principal, and do not extract information from an HTTP header. `AuditorAware<T>` is the bridge between the auditing infrastructure and the identity source chosen by the application. Type `T` must be compatible with the type of the properties marked with `@CreatedBy` and `@LastModifiedBy`. [Spring Data JPA: Auditing](https://docs.spring.io/spring-data/jpa/reference/3.5/auditing.html)

For example, `AuditorAware<String>` matches two `String` properties. If using `Long` properties, provide an `AuditorAware<Long>` following the same identifier model. Do not declare one side as an ID and the other as a user object while expecting the framework to figure out how to convert.

### 1.1. The actor differs from the business owner

In a support ticket, `createdBy` might be the staff member who created the ticket on a customer's behalf. The customer to whom the ticket belongs must live in a separate business property, such as `customerId`.

Similarly, an editor may modify a learner's note. `lastModifiedBy` records the editor performing the action; `ownerId` can still remain the learner. Do not use a single column for both meanings because rules for transferring ownership and recording actors differ.

### 1.2. Two columns are not a full change history

Suppose Alice creates a note, Bob edits the title, and Carol edits the body. Afterward, the two columns may hold:

```text
created_by       = usr:alice
last_modified_by = usr:carol
```

Looking only at them does not tell you what Bob edited, when, or how many modifications occurred. When you need version history, before-and-after values, reasons for changes, or deletion events, you must design an additional mechanism such as a history table, Hibernate Envers, or durably stored business events. There is no equivalent `@DeletedBy` annotation in this annotation set.

## 2. Choose the identifier before writing `AuditorAware`

This lesson uses stable identifier strings:

```text
usr:1042
usr:2087
svc:course-importer
```

This is an illustrative application convention, not a mandatory Spring format. Identifiers should exist independently of display names or email addresses because those details can change.

| Storage option | Advantage | Decisions required |
| --- | --- | --- |
| `String`, `Long`, or `UUID` ID | Compact, low coupling to loading user entities | How to interpret IDs when accounts are renamed or deleted |
| Relationship to a user entity | Can navigate to user data | Foreign keys, lazy loading, account lifecycle, and query impact |
| Name or email at time of change | Convenient to read directly | Stability, personal data, and meaning when accounts change |

On platforms with multiple login providers, ID `42` from two identity providers can collide. In multi-tenant systems, local IDs across two tenants can also be identical. Choose a globally unique application identifier or store enough components to distinguish source and scope. Do not concatenate strings arbitrarily if the data must be queried, validated, or relationally preserved by individual components.

Do not store access tokens, passwords, or entire authentication objects in audit columns. Audit columns only need an identifier sufficient to explain who performed the action under the application's data model.

## 3. Auditing runs in the persistence lifecycle

Typical flow:

```mermaid
sequenceDiagram
    participant S as Service trong transaction
    participant E as EntityManager
    participant L as AuditingEntityListener
    participant A as AuditorAware
    participant C as Ngữ cảnh danh tính
    participant D as Cơ sở dữ liệu
    S->>E: Persist entity hoặc thay đổi entity đang quản lý
    E->>L: Callback tạo hoặc cập nhật
    L->>A: getCurrentAuditor()
    A->>C: Đọc danh tính của lần thực thi hiện tại
    C-->>A: Mã người hoặc tác vụ
    A-->>L: Optional chứa định danh
    L->>E: Gán thuộc tính audit
    E->>D: INSERT hoặc UPDATE khi đồng bộ dữ liệu
```

Creation and update callbacks are not interceptors running for every HTTP request. When an entity is persisted, creation callbacks can run before commit time; update callbacks typically tie to flush when entity updates occur. Maintain the right actor context until all relevant callbacks complete.

Three key consequences:

- Reading an entity does not give it a new modifier.
- Calling setters multiple times does not mean generating that many audit history records.
- An entity in memory already holding `createdBy` or `lastModifiedBy` does not prove the transaction committed; the transaction can still roll back.

Do not swap identities between steps of a single unit of work just to steer audit columns. If a business process genuinely needs to distinguish the initiator from the executing process, model those two roles explicitly instead of depending on flush timing.

## 4. Complete example: recording note creator and modifier

The example chooses the following policy:

1. Both audit fields store `String` as a stable identifier.
2. Entity writes through this execution path must have an authenticated user.
3. Missing or unrecognized principal rejects the write, rather than defaulting to `SYSTEM`.
4. Upon creation, both creator and last modifier receive the same identity.

This policy fits web flows writing user data. A later section covers background tasks. Each public class below goes into its corresponding Java file within a package scanned by the application.

### 4.1. Principal carrying only the required identifier

```java
import java.security.Principal;
import java.util.Objects;

public record ApplicationPrincipal(String subjectId) implements Principal {
    public ApplicationPrincipal {
        Objects.requireNonNull(subjectId, "subjectId");
        if (subjectId.isBlank() || subjectId.length() > 100) {
            throw new IllegalArgumentException("Invalid audit subject ID");
        }
    }

    @Override
    public String getName() {
        return subjectId;
    }
}
```

This is the principal created by the application's authentication layer after successful authentication. It is not a JPA entity and does not hold a persistence context. If the application uses a custom `UserDetails` or `Jwt`, map from the actual principal type to the corresponding stable identifier.

Simply defining this record does not make Spring Security automatically turn the current principal into that type. You must integrate it where `Authentication` is built, such as an authentication provider or appropriate converter. In the example, authentication integration is treated as an existing application contract; we do not rebuild the login flow.

### 4.2. Exception expressing the missing-identity policy

```java
public class MissingAuditActorException extends IllegalStateException {
    public MissingAuditActorException(String message) {
        super(message);
    }
}
```

This exception makes configuration bugs or missing context surface clearly. When thrown inside a normal write transaction, the calling flow must treat the persistence operation as failed and handle it according to the application's transaction boundary.

### 4.3. `AuditorAware` reading Spring Security

```java
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

import java.util.Optional;

public class SecurityAuditorAware implements AuditorAware<String> {
    private final AuthenticationTrustResolver trustResolver =
        new AuthenticationTrustResolverImpl();

    @Override
    public Optional<String> getCurrentAuditor() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()
                || trustResolver.isAnonymous(authentication)) {
            throw new MissingAuditActorException(
                "An authenticated actor is required for audited writes"
            );
        }

        if (!(authentication.getPrincipal()
                instanceof ApplicationPrincipal principal)) {
            throw new MissingAuditActorException(
                "Unsupported principal type for auditing"
            );
        }

        return Optional.of(principal.subjectId());
    }
}
```

Checking for anonymous is intentional. Spring Security can place an `AnonymousAuthenticationToken` into the security context; checking `isAuthenticated()` alone is insufficient to conclude this is a logged-in user in the business sense. `AuthenticationTrustResolver` provides a way to recognize this authentication type. [Spring Security: Anonymous Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/anonymous.html)

The code also avoids casting the principal without checking. That helps catch cases where authentication in a real environment supplies a `UserDetails`, `Jwt`, or `String` violating the contract. Do not call `principal.toString()` as an ID to mask a type mismatch.

Whether the application accepts remember-me authentication for a given operation is a rule decided at the security layer. Auditing records who performed the action; it does not replace checking that actor's authorization on the note being edited.

### 4.4. Registering the right bean and enabling JPA auditing

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@Configuration(proxyBeanMethods = false)
@EnableJpaAuditing(
    auditorAwareRef = "currentAuditor",
    modifyOnCreate = true
)
public class JpaAuditConfiguration {
    @Bean
    public AuditorAware<String> currentAuditor() {
        return new SecurityAuditorAware();
    }
}
```

`auditorAwareRef` is the **bean name**, not the class name. Declaring it explicitly helps the infrastructure select the right bean when an application has multiple ways of resolving actors. Having a single `AuditorAware` bean also does not replace enabling JPA auditing and registering the entity listener.

`modifyOnCreate = true` means creation is also marked as a modification. This is also the annotation's default value, yet the example states it explicitly so the contract with the schema is easy to read. If set to `false`, review expectations for `lastModifiedBy`, `lastModifiedAt`, and column nullability at insert time. [EnableJpaAuditing API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/config/EnableJpaAuditing.html)

The project needs Spring Data JPA infrastructure and suitable auditing dependencies, including `spring-aspects` per Spring Data JPA's guide. When using Spring Boot dependency management, keep Spring libraries aligned with Boot's version BOM; avoid mixing disparate versions manually. This example registers the listener per entity via annotation in the next step.

### 4.5. Entity with audit properties

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "learning_note")
@EntityListeners(AuditingEntityListener.class)
public class LearningNote {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @CreatedBy
    @Column(name = "created_by", nullable = false,
            updatable = false, length = 100)
    private String createdBy;

    @LastModifiedBy
    @Column(name = "last_modified_by", nullable = false, length = 100)
    private String lastModifiedBy;

    @CreatedDate
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @LastModifiedDate
    @Column(name = "last_modified_at", nullable = false)
    private Instant lastModifiedAt;

    @Version
    private Long version;

    protected LearningNote() {
    }

    public LearningNote(String title) {
        rename(title);
    }

    public void rename(String title) {
        Objects.requireNonNull(title, "title");
        String normalized = title.strip();
        if (normalized.isEmpty() || normalized.length() > 200) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = normalized;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public String getLastModifiedBy() {
        return lastModifiedBy;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getLastModifiedAt() {
        return lastModifiedAt;
    }

    public Long getVersion() {
        return version;
    }
}
```

`@CreatedBy` and `@LastModifiedBy` are imported from `org.springframework.data.annotation`, while `@EntityListeners` is a JPA annotation. Mixing up packages or adding only columns without the listener can prevent the mechanism from working as expected.

`updatable = false` prevents the creator and creation-time properties from appearing in SQL update statements generated by this mapping. It is not a system-wide security mechanism: native SQL, accounts with direct write privileges, or other update paths still must be controlled. Also omitting arbitrary setters for audit fields keeps the domain API cleaner.

If multiple entities share the same set of properties, you can extract them into a `@MappedSuperclass` and configure the appropriate listener on the base class. You must still keep actor types, column names, and nullability consistent with the schema; there is no need to repeat annotations on every class just to look thorough.

### 4.6. Repository and service do not accept actor from the request

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface LearningNoteRepository
        extends JpaRepository<LearningNote, Long> {
}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LearningNoteService {
    private final LearningNoteRepository notes;

    public LearningNoteService(LearningNoteRepository notes) {
        this.notes = notes;
    }

    @Transactional
    public Long create(String title) {
        return notes.save(new LearningNote(title)).getId();
    }

    @Transactional
    public void rename(Long noteId, String title) {
        LearningNote note = notes.findById(noteId).orElseThrow();
        note.rename(title);
    }
}
```

When modifying a managed entity, dirty checking and flushing handle the change. There is no need to call `save()` additionally just to force `@LastModifiedBy` to work.

API DTOs should contain only data the caller is allowed to modify, such as `title`. Do not map `createdBy` or `lastModifiedBy` sent by the client onto the entity and trust them as evidence of the actor. Avoid accepting an entire detached entity from the request and calling `merge` unchecked: audit data can be overwritten along with other attributes.

## 5. `Optional.empty()` is a policy with consequences

The SPI signature is:

```java
Optional<T> getCurrentAuditor();
```

`Optional.empty()` expresses that no actor could be supplied on that call; it does not mean a default identity named `SYSTEM`. Never return `null` instead of `Optional.empty()`. [AuditorAware API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/AuditorAware.html)

Three common choices:

| Policy | When reasonable? | What must be guaranteed |
| --- | --- | --- |
| Reject when actor is missing | Operations requiring actor traceability | Error is surfaced clearly and transaction must not report success |
| Return `Optional.empty()` | Application accepts certain changes without an actor | Schema and interpretation of missing data must be clear |
| Supply a system-task actor | Background jobs with an identified execution identity | Actor is set at a trustworthy execution boundary |

When no actor is supplied, do not expect the framework to infer someone else automatically. In particular, on an existing record, an existing `lastModifiedBy` value does not prove the current edit identified an actor. That is why you must also test missing-identity paths rather than only checking data after successful writes.

This lesson chooses to reject directly inside the resolver. `nullable = false` columns are an extra data guardrail, not a substitute for clear business error messages. Letting auditing leave fields unassigned and waiting for a constraint error at flush can make failures harder to explain and surface later.

## 6. Background tasks, async, and messaging

### 6.1. Having no HTTP user is a normal scenario

A catalog-sync or data-expiration job may not run inside a user's security context. With the example's resolver, that job would be rejected from writing audited entities. That is a consequence of the chosen policy, not a reason to drop auditing.

Actor sources can be organized by context:

| Execution flow | Appropriate actor source |
| --- | --- |
| User request | Request's authenticated principal |
| Pure system scheduler | Configured, controlled task ID such as `svc:course-sync` |
| User-initiated data import | Initiator and/or executing actor per documented model |
| Message consumer | Verified identity from message contract and consumer identity |
| Data migration | Migration batch actor, distinct from real historical creators |

If a process only runs jobs, a dedicated `AuditorAware` for that process can return a fixed service actor. For applications serving both web requests and jobs, establish an explicit execution context at job boundaries and a resolver combining them per defined rules. Never use the string `SYSTEM` as a fallback for every authentication failure because it hides requests that lost identity.

If using `ThreadLocal` to hold the job actor, always clean up or restore the value in `finally`, support nested scopes, and never let the previous job's data leak into the next job on a thread pool. The audit mechanism must never allow callers to set arbitrary actors via unverified headers.

### 6.2. `@Async` does not automatically carry every context

In typical servlet environments, the security context is bound per thread. Work handed off to another thread can lose context. Spring Security provides classes such as `DelegatingSecurityContextRunnable` and `DelegatingSecurityContextAsyncTaskExecutor` to propagate and clean up security contexts properly. [Spring Security: Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html)

Before using context propagation, decide whether the job's actor is the requesting user or the executing process. A job retrying hours later typically needs its identity and execution authorization re-established per the job contract; do not store entire security contexts or tokens in payloads to keep them indefinitely.

The calling thread's transaction also does not automatically become the async worker's transaction. The worker needs its own appropriate transaction boundary, and the actor must remain present during the window when JPA runs audit callbacks.

### 6.3. JPA remains synchronous in this example

`ReactiveAuditorAware` is intended for compatible reactive infrastructure; do not swap a synchronous JPA interface for a reactive one and expect JPA to read Reactor context automatically. If wrapping JPA work in Reactor, design threads, transactions, and how identity crosses into the synchronous persistence boundary explicitly.

## 7. Avoid querying the database inside the resolver when only an ID is needed

A common implementation is reading the username and calling `userRepository.findByUsername()` every time `getCurrentAuditor()` runs. That adds queries inside entity lifecycle processing. When many entities are created or updated, cost can scale with every auditing invocation.

More seriously, querying inside a callback can interact with flushing. Do not perform saves, user edits, network calls, or complex business logic inside the resolver. It should read an existing context and convert it to an audit identifier with low cost and predictable behavior.

If you genuinely choose `AuditorAware<User>` and the audit property is a relationship to `User`, design entity references, persistence units, foreign keys, and user lifecycles accordingly. `EntityManager.getReference()` can help in some designs, yet must not be treated as an absolute guarantee of zero queries or automatic validation that the user ID exists.

When data listings only need to show the modifier's name, storing the ID and using projections or screen-specific queries can be easier to control than having every entity drag along an entire user object. Relationship choices should follow data-access needs and integrity, not merely saving one principal-mapping step.

## 8. Testing with different actors and re-reading after flush

Core checks include:

1. Alice creates a record: both `createdBy` and `lastModifiedBy` equal Alice when `modifyOnCreate = true`.
2. Bob modifies the record: creator remains unchanged, modifier switches to Bob.
3. No authentication or anonymous authentication: resolver rejects per policy.
4. Wrong principal type: does not silently turn into a string or system actor.

The test uses a dedicated test database, `@DataJpaTest`, and imports the auditing configuration. Do not add a second `@EnableJpaAuditing` in the test if the configuration is already imported. The project needs the test starter and an appropriate test database driver.

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DataJpaTest
@Import(JpaAuditConfiguration.class)
class LearningNoteAuditingTest {
    @Autowired
    LearningNoteRepository notes;

    @Autowired
    EntityManager entityManager;

    @Autowired
    @Qualifier("currentAuditor")
    AuditorAware<String> currentAuditor;

    @AfterEach
    void clearSecurityContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void creationRecordsTheCurrentActor() {
        actAs("usr:alice");

        Long id = notes.saveAndFlush(new LearningNote("JPQL cơ bản")).getId();
        entityManager.clear();
        LearningNote stored = notes.findById(id).orElseThrow();

        assertThat(stored.getCreatedBy()).isEqualTo("usr:alice");
        assertThat(stored.getLastModifiedBy()).isEqualTo("usr:alice");
        assertThat(stored.getCreatedAt()).isNotNull();
        assertThat(stored.getLastModifiedAt()).isNotNull();
    }

    @Test
    void updateChangesOnlyTheLastActor() {
        actAs("usr:alice");
        LearningNote created =
            notes.saveAndFlush(new LearningNote("Tiêu đề ban đầu"));
        Long id = created.getId();
        Instant createdAt = created.getCreatedAt();
        entityManager.clear();

        actAs("usr:bob");
        LearningNote managed = notes.findById(id).orElseThrow();
        managed.rename("Tiêu đề đã biên tập");
        notes.flush();
        entityManager.clear();

        LearningNote updated = notes.findById(id).orElseThrow();
        assertThat(updated.getCreatedBy()).isEqualTo("usr:alice");
        assertThat(updated.getLastModifiedBy()).isEqualTo("usr:bob");
        assertThat(updated.getCreatedAt()).isEqualTo(createdAt);
        assertThat(updated.getTitle()).isEqualTo("Tiêu đề đã biên tập");
    }

    @Test
    void missingAuthenticationIsRejected() {
        SecurityContextHolder.clearContext();

        assertThatThrownBy(currentAuditor::getCurrentAuditor)
            .isInstanceOf(MissingAuditActorException.class);
    }

    @Test
    void anonymousAuthenticationIsRejected() {
        AnonymousAuthenticationToken anonymous =
            new AnonymousAuthenticationToken(
                "test-key",
                "anonymousUser",
                List.of(new SimpleGrantedAuthority("ROLE_ANONYMOUS"))
            );
        assertThat(anonymous.isAuthenticated()).isTrue();

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(anonymous);
        SecurityContextHolder.setContext(context);

        assertThatThrownBy(currentAuditor::getCurrentAuditor)
            .isInstanceOf(MissingAuditActorException.class);
    }

    @Test
    void anUnexpectedPrincipalTypeIsRejected() {
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(new UsernamePasswordAuthenticationToken(
            "alice", "unused", List.of()
        ));
        SecurityContextHolder.setContext(context);

        assertThatThrownBy(currentAuditor::getCurrentAuditor)
            .isInstanceOf(MissingAuditActorException.class)
            .hasMessage("Unsupported principal type for auditing");
    }

    private void actAs(String subjectId) {
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(new UsernamePasswordAuthenticationToken(
            new ApplicationPrincipal(subjectId),
            "unused",
            List.of(new SimpleGrantedAuthority("ROLE_EDITOR"))
        ));
        SecurityContextHolder.setContext(context);
    }
}
```

Creating authentication directly here is solely a way to set up test fixtures. Never use that helper to authenticate production requests. `@WithMockUser` creates a principal of a different type than `ApplicationPrincipal` by default, so it does not fit this resolver as-is; you can write a fixture or custom `@WithSecurityContext` matching the real principal.

The two persistence tests use `flush()` and `clear()` to verify synchronized and re-read values rather than just inspecting the object passed into `save()`. They still run inside `@DataJpaTest`'s default transaction and normally roll back at test end; they do not prove a production transaction committed successfully. When verifying data after commit or rollback across multiple business steps, add tests with explicitly controlled transaction boundaries.

The three resolver tests verify the identity-source decisions. You should also add an integration test on a write path missing an actor to prove the listener genuinely calls the resolver and the transaction is handled properly when the exception fires. Furthermore, testing background tasks, thread pools, and context cleanup after errors is necessary if the application has those execution paths.

## 9. Bulk updates and direct SQL do not automatically receive actors from listeners

A JPQL bulk update acts directly by query condition rather than updating managed entities one by one. Therefore, do not expect `@LastModifiedBy` to be populated automatically for every row just because the entity class has `AuditingEntityListener`.

For example, if there is a requirement to rename in bulk, the audit update must be expressed in the statement itself or by another designed mechanism. The declaration below is an **alternative** to the ordinary entity-update path, not a step to add to the previous example's service:

```java
@Modifying(flushAutomatically = true, clearAutomatically = true)
@Query("""
    update LearningNote n
       set n.title = :title,
           n.lastModifiedBy = :actor,
           n.lastModifiedAt = :changedAt,
           n.version = n.version + 1
     where n.id = :id
       and n.version = :expectedVersion
    """)
int renameInBulk(
    @Param("id") Long id,
    @Param("expectedVersion") Long expectedVersion,
    @Param("title") String title,
    @Param("actor") String actor,
    @Param("changedAt") Instant changedAt
);
```

To use this approach, the repository needs the corresponding `Modifying`, `Query`, and `Param` imports. The service must open a write transaction, validate data, retrieve `actor` from a trusted source, and decide how to handle the returned count. Never take an arbitrary `actor` from a DTO. The version condition and version increment are written explicitly because bulk does not automatically run the optimistic locking workflow of ordinary entity updates.

If the result is `0`, the record may not exist or the version no longer matches; the service needs to decide how to distinguish or report it appropriately. `flushAutomatically` and `clearAutomatically` act on the persistence context; they do not trigger audit callbacks for each row in the bulk operation.

Distinguish declared bulk queries from derived delete methods that may load and delete entities individually; actual lifecycle behavior depends on the execution mechanism. [Spring Data JPA: Modifying queries](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)

Native SQL, JDBC, operational scripts, and external data-import tools can also bypass JPA-layer auditing. If every write path must record an identity, design a shared contract across those paths or consider an appropriate database mechanism. Triggers also do not automatically know business users from a shared connection-pool account alone.

## 10. Legacy data, migrations, and consistency

Adding `nullable = false` to a mapping cannot synthesize the real creators of millions of existing rows. A migration usually requires separate steps:

1. Add columns in a state compatible with existing data.
2. Identify trustworthy historical sources if available.
3. Backfill rows where actors can be determined.
4. Clearly distinguish unknown values from the actor running the migration.
5. Apply mandatory constraints only after the data satisfies the rules.

If the historical creator is unknown, do not assign an admin account and present it as if that account created the data. You can pick a value denoting unknown per the data contract, or allow nullability during transition; the decision must honestly reflect the level of information available.

In addition, decide what happens when an account is deleted. If audits store IDs, the system still needs a way to interpret historical IDs. If audits are foreign keys to users, avoid cascade configurations where deleting a user deletes business data or destroys traceability.

`@Version` and auditing serve two different purposes. Auditing explains who was recorded for the change; version supports detecting update conflicts. Having `lastModifiedBy` does not stop two users from overwriting each other's data. Conversely, a write failing due to optimistic locking must not be reported as a committed change simply because an in-memory object already had its modifier assigned.

## 11. Diagnosing by configuration layer

| Symptom | Points to check |
| --- | --- |
| Audit fields remain unassigned | `@EnableJpaAuditing`, whether configuration bean is loaded, whether listener is registered |
| Timestamps assigned yet actor missing | `AuditorAware` bean, authentication source, and missing-actor policy |
| Error finding or selecting auditor | `auditorAwareRef` name, number of beans of same type, and property generics |
| Wrong principal type | Actual authentication type, custom `UserDetails`, JWT converter, or test fixture |
| Saves `anonymousUser` | Checking only `isAuthenticated()` or calling `getName()` without checking anonymous |
| Edited by someone else yet creator changed | DTO mapping, audit setters, unchecked detached-entity merge, or another SQL statement |
| Job fails with missing actor | Job lacks an execution identity per resolver policy |
| Previous job's actor appears in next job | Context not properly cleared when using a thread pool |
| Bulk update changes data yet actor stays stale | Write path bypassed entity lifecycle and did not explicitly update audit fields |
| Unit tests pass yet integration fails | Only called resolver directly without testing listener and real entity |

When debugging, inspect principal types and normalized IDs if needed; avoid logging tokens or credentials. Also do not conclude auditing failed merely because a `save()` call emitted no SQL update: the entity may have had no real changes and flush may not have happened.

## 12. Practice exercises

1. Replace `String` with `UUID` for the actor identifier. List all places that must change across principal, `AuditorAware`, entity, schema, and fixtures.
2. Create a note as Alice and then edit it as Bob. Re-read after flush and clear, and explain why `createdBy` did not change to Bob.
3. Have a scheduler task write data inside the same web application. Design the actor source for the scheduler and prove the actor does not leak to subsequent work on the same thread.
4. Convert an edit path to a JPQL bulk update. Point out where actor is obtained, where the transaction sits, how timestamps and versions are updated, and how stale data in the persistence context is handled.
5. A staff member imports data on behalf of learners via a background job. Propose attributes distinguishing owner, initiator, and executing process rather than stuffing everything into `createdBy`.

A complete design must explain where the actor comes from, whether the identifier is stable, how missing identity is handled, and which write paths pass through JPA listeners. Once those decisions are clear, `@CreatedBy`, `@LastModifiedBy`, and `AuditorAware` deliver trustworthy data to the data-access layer.
