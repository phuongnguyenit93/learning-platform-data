# Distinguishing default methods, fragments, and domain services

Spring Data JPA lets you add behavior in several places: writing a `default method` directly in a repository interface, composing a repository fragment with an implementation class, or creating a Spring service that calls repositories. All three can contain Java code, yet they solve different responsibilities.

A helper to "fetch an entity or report missing," a catalog query with dynamic conditions, and a use case to "publish a course and record history" should not be lumped into one place simply because all three touch data.

This lesson uses Spring Boot 3, Java 17, and `jakarta.persistence` to illustrate placing behavior in the persistence layer. The focus is distinguishing **repository contract utilities**, **custom data-access mechanisms**, and **business orchestration**.

## 1. Distinguish by responsibility

| Choice | Primary question | Suitable example |
| --- | --- | --- |
| Default method | Can a short utility be expressed using existing repository methods? | `getRequiredById` calling `findById` and turning `Optional` into an exception |
| Repository fragment | Do you need to implement custom data-access logic? | Composing JPQL conditions, using Criteria API, reading DTOs, working with `EntityManager` |
| Domain service | Which steps must a use case coordinate and under what transaction? | Checking state, publishing a course, recording audit in the same transaction |

This is architectural guidance, not a syntax limit. A fragment can inject multiple beans; a service can inject `EntityManager`; a default method can span many lines. Technical possibility alone does not prove a location is easy to understand and maintain.

A useful question when naming methods:

- `getRequiredById` describes how to use the repository.
- `findPublishedCatalog` describes the dataset to read.
- `publishCourse` describes an application action.

These names clarify the kind of responsibility before choosing where to implement it.

## 2. Call flow in a design containing all three

```mermaid
flowchart TD
    A[Controller hoặc job] --> B[CourseService]
    B --> C[CourseRepository proxy]
    B --> D[PublicationAuditRepository proxy]
    C --> E[CRUD có sẵn]
    C --> F[Default method getRequiredById]
    C --> G[Fragment CourseCatalogImpl]
    F --> E
    G --> H[EntityManager]
    E --> H
    D --> H
    H --> I[(Cơ sở dữ liệu)]
```

Services use the repository API. Callers of the service do not need to know whether a method is backed by a default method, derived query, or fragment.

Nor is a repository fragment an independent repository replacing all `JpaRepository` methods. It contributes one group of behaviors to the repository composed by Spring Data.

## 3. Running model: courses and publishing

The example uses entity `Course`:

```java
package com.example.learning;

import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private String title;

    @Column(length = 10000)
    private String description;

    @Column(nullable = false)
    private String category;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private boolean published;

    protected Course() {
    }

    public Course(
            String title,
            String description,
            String category,
            Instant createdAt) {
        this.title = title;
        this.description = description;
        this.category = category;
        this.createdAt = createdAt;
        this.published = false;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getCategory() {
        return category;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public boolean isPublished() {
        return published;
    }

    public void publish() {
        if (title == null || title.isBlank()) {
            throw new IllegalStateException(
                "Khóa học phải có tiêu đề trước khi xuất bản"
            );
        }

        if (description == null || description.isBlank()) {
            throw new IllegalStateException(
                "Khóa học phải có mô tả trước khi xuất bản"
            );
        }

        published = true;
    }
}
```

The intrinsic rule "a course requires a title and description to publish" lives in `Course.publish()`. The service orchestrates invoking that behavior and recording history; the fragment is solely responsible for reading the catalog.

`@Version` handles concurrent update checks via JPA optimistic locking. It does not automatically provide a retry policy or merge repeated publish requests into one transaction.

Public types in the example are placed in their corresponding Java files under the same `com.example.learning` package to clearly illustrate fragment discovery.

## 4. Default method: short utility built on existing APIs

The repository can declare:

```java
package com.example.learning;

import java.util.NoSuchElementException;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CourseRepository
        extends JpaRepository<Course, Long>, CourseCatalog {

    default Course getRequiredById(Long id) {
        return findById(id)
            .orElseThrow(() ->
                new NoSuchElementException(
                    "Không tìm thấy khóa học: " + id
                )
            );
    }
}
```

`getRequiredById`:

- Needs no hand-written JPQL.
- Needs no separate implementation class.
- Reuses existing `findById`.
- Converts an `Optional` result into a "must be found" contract.

Because the method has a Java body, this is not a method name for the parser to derive a query from. Actual data access inside the helper remains the `findById` call.

In this example, `NoSuchElementException` is chosen to keep code concise. Real applications may use a custom exception mapped at the HTTP boundary. Do not put `ResponseEntity`, HTTP status codes, or UI messages inside a repository just to serve a controller.

### Default methods are not places to inject arbitrary collaborators

Interfaces have neither constructors nor instance state like a Spring service. If a helper starts needing `EntityManager`, `Clock`, an authorization service, a mail client, or multiple other repositories, that is a sign to reconsider responsibility.

Do not solve this with a static field holding `ApplicationContext` to fetch beans by name. That hides dependencies and makes testing harder.

### Short does not mean free

A default method looping over 500 IDs and calling `findById` one by one can still cause many database round trips. Living inside an interface does not cause Spring Data to merge calls into one query.

When you need to read a set of data efficiently, consider a suitable query or fragment; do not use a default method as a loop substituting for query design.

## 5. Fragment: adding custom-implemented data access

Suppose the catalog needs:

- Only published courses.
- Optional filtering by category.
- Optional filtering by creation timestamp threshold.
- At most a bounded number of items.
- Returning a DTO omitting long descriptions.

First define the DTO:

```java
package com.example.learning;

import java.time.Instant;

public record CatalogItem(
    Long id,
    String title,
    String category,
    Instant createdAt
) {
}
```

Next is the fragment interface:

```java
package com.example.learning;

import java.time.Instant;
import java.util.List;

public interface CourseCatalog {

    List<CatalogItem> findPublishedCatalog(
        String category,
        Instant createdAfter,
        int limit
    );
}
```

The fragment interface does not need to extend `JpaRepository` or `Repository`. It only declares the added capability. `CourseRepository` in the previous section already extends `CourseCatalog` to combine this API with CRUD.

### Implementation class following the fragment name

```java
package com.example.learning;

import java.time.Instant;
import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.TypedQuery;

import org.springframework.transaction.annotation.Transactional;

public class CourseCatalogImpl implements CourseCatalog {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    @Transactional(readOnly = true)
    public List<CatalogItem> findPublishedCatalog(
            String category,
            Instant createdAfter,
            int limit) {

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                "limit phải nằm trong khoảng 1..100"
            );
        }

        String normalizedCategory =
            category == null || category.isBlank()
                ? null
                : category.trim();

        StringBuilder jpql = new StringBuilder("""
            select new com.example.learning.CatalogItem(
                c.id, c.title, c.category, c.createdAt
            )
            from Course c
            where c.published = true
            """);

        if (normalizedCategory != null) {
            jpql.append(" and c.category = :category");
        }

        if (createdAfter != null) {
            jpql.append(" and c.createdAt > :createdAfter");
        }

        jpql.append(" order by c.createdAt desc, c.id desc");

        TypedQuery<CatalogItem> query =
            entityManager.createQuery(
                jpql.toString(),
                CatalogItem.class
            );

        if (normalizedCategory != null) {
            query.setParameter(
                "category",
                normalizedCategory
            );
        }

        if (createdAfter != null) {
            query.setParameter(
                "createdAfter",
                createdAfter
            );
        }

        return query
            .setMaxResults(limit)
            .getResultList();
    }
}
```

This is a data-access implementation:

- Selects columns via constructor expression.
- Composes query clauses controlled programmatically.
- Binds values via parameters.
- Limits results in the query.
- Uses stable ordering.

Never concatenate user-supplied `category` directly into the JPQL string. If dynamic sorting is later supported, property names must also be mapped from an allowed list rather than concatenated arbitrarily.

The query builder, query, and result list are local variables. Do not store them in fields of a fragment bean that may serve multiple concurrent requests.

`@PersistenceContext` expresses a dependency on an infrastructure-managed `EntityManager`. Do not call `close()` on an injected `EntityManager` as shown here. With multiple persistence units, explicitly configure the matching `EntityManager`. [PersistenceContext API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/persistencecontext).

### Fragment discovery and composition

Under default conventions, fragment `CourseCatalog` pairs with class `CourseCatalogImpl`. The repository extends the fragment interface to bring its methods into the API. The implementation class must sit within a scope discoverable by the repository configuration.

The convention to remember is **fragment name + Impl suffix**, not always naming everything `CourseRepositoryImpl`. Current documentation recommends the fragment model and treats a single repository-named custom implementation as a legacy approach to avoid for new designs. [Custom Repository Implementations](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/custom-implementations.html).

For example, do not manually instantiate `new CourseCatalogImpl()` in a service. Call:

```java
List<CatalogItem> items =
    courseRepository.findPublishedCatalog(
        "spring",
        null,
        20
    );
```

Spring Data routes the call to the composed implementation. If configuration changed `repositoryImplementationPostfix`, class names must follow that configuration.

## 6. Fragments are not automatically places for use cases

A fragment supports dependency injection, so technically it could accept an audit repository, mail client, or payment client. Yet that does not make those data-access responsibilities.

Ask: "If we replaced JPA with another storage mechanism, is this code part of the mechanism that must be rewritten, or business sequencing that must stay?"

- Building JPQL, applying locks/hints, mapping results: persistence mechanism.
- When a course is allowed to publish, what history must be recorded, and which actions must succeed together: use case and domain model.

A query selecting only `published = true` can still live in a repository: that defines a dataset. However, deciding whether the caller is authorized to publish a course or view internal catalogs should be organized at appropriate authorization and use-case boundaries.

Do not infer from an SQL condition that "the repository already handled all access control."

## 7. Service: orchestrating a business-meaningful action

The publish use case needs to mutate the course and create an audit record.

Minimal audit entity:

```java
package com.example.learning;

import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "publication_audits")
public class PublicationAudit {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private Long courseId;

    @Column(nullable = false)
    private Instant recordedAt;

    protected PublicationAudit() {
    }

    public PublicationAudit(
            Long courseId,
            Instant recordedAt) {
        this.courseId = courseId;
        this.recordedAt = recordedAt;
    }

    public Long getId() {
        return id;
    }

    public Long getCourseId() {
        return courseId;
    }

    public Instant getRecordedAt() {
        return recordedAt;
    }
}
```

`courseId` is kept scalar so the example stays focused on separation of concerns. If the schema requires a foreign key or relationship mapping, express that via corresponding migrations/mappings.

Audit repository:

```java
package com.example.learning;

import org.springframework.data.jpa.repository.JpaRepository;

public interface PublicationAuditRepository
        extends JpaRepository<PublicationAudit, Long> {
}
```

Orchestrating service:

```java
package com.example.learning;

import java.time.Clock;
import java.time.Instant;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseService {

    private final CourseRepository courseRepository;
    private final PublicationAuditRepository auditRepository;
    private final Clock clock;

    public CourseService(
            CourseRepository courseRepository,
            PublicationAuditRepository auditRepository,
            Clock clock) {
        this.courseRepository = courseRepository;
        this.auditRepository = auditRepository;
        this.clock = clock;
    }

    @Transactional
    public void publishCourse(Long courseId) {
        Course course =
            courseRepository.getRequiredById(courseId);

        if (course.isPublished()) {
            return;
        }

        course.publish();

        courseRepository.save(course);

        auditRepository.save(
            new PublicationAudit(
                course.getId(),
                Instant.now(clock)
            )
        );
    }
}
```

Clock bean:

```java
package com.example.learning;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TimeConfig {

    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }
}
```

`Clock` is injected to control time in tests. Similarly, other business dependencies are declared explicitly in constructors instead of looking them up covertly inside a repository interface.

### Three responsibilities in the same example

| Code | Responsibility |
| --- | --- |
| `getRequiredById` | Adapts single-query result consumption into a convenient helper |
| `Course.publish` | Enforces intrinsic rules and changes entity state |
| `CourseService.publishCourse` | Coordinates loading data, changing state, and auditing in one unit of work |
| `CourseCatalogImpl` | Implements dynamic-filter catalog reads |

The service does not duplicate "title and description must exist" out of the entity. Conversely, the entity does not know about `JpaRepository`, `EntityManager`, or the audit repository.

## 8. Why do transactions usually start at the service use case?

Two consecutive repository calls do not automatically form a shared transaction.

Consider the case without an enclosing transaction:

```text
save thay đổi khóa học
    -> transaction riêng có thể hoàn tất

save audit
    -> có thể thất bại

Kết quả có thể là khóa học đã đổi nhưng không có lịch sử
```

In the `CourseService` example, `@Transactional` wraps both operations, assuming both repositories use the same transaction manager and database serving the use case:

```text
Bắt đầu transaction
    |
    +-- Tải khóa học
    +-- Chạy Course.publish()
    +-- Lưu trạng thái
    +-- Lưu audit
    |
Commit toàn bộ, hoặc rollback theo quy tắc đã cấu hình
```

Spring's typical default joins an existing transaction or creates a new one with `REQUIRED` propagation. Each repository call does not start an independent transaction when a suitable outer transaction already exists.

Spring Data describes services/facades as the place to define transaction boundaries for operations coordinating multiple repositories. Base CRUD and fragment methods carry their own transaction metadata, yet they do not replace designing the enclosing unit of work. [Spring Data JPA Transactionality](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html).

`save` also does not mean immediate commit. Spring Data JPA chooses `persist` or `merge` based on entity state. Inside the example's transaction, the loaded `Course` is managed so dirty checking can already track changes; the `save` call is kept to express persisting through the repository abstraction. [Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/entity-persistence.html).

If recording the audit fails and the transaction rolls back, durable state in the database must be checked from a new persistence context. Do not use the fact that the Java object still holds `published = true` after rollback to conclude the database committed.

## 9. How do default methods and fragments handle transactions?

### Default methods do not automatically get transactions just by belonging to a repository

Spring Data JPA does not automatically assign transaction configuration to all user-declared query methods and default methods. A default helper calling `findById` can use that CRUD operation's transaction configuration, yet that does not give an entire multi-step procedure in a helper an enclosing transaction.

If a transaction is needed on a repository method, `@Transactional` can be declared explicitly on the appropriate contract. However, when the body is a multi-step coordinated use case, a service usually expresses the boundary more clearly.

Do not read this statement as "default methods do not support transactions." The point is that transaction metadata and scope must be specified, not inferred from the `default` keyword.

### Fragments can carry transaction metadata on their implementations

In the example, `CourseCatalogImpl.findPublishedCatalog` has `@Transactional(readOnly = true)`. This metadata belongs to the fragment implementation.

If the method is invoked inside a service transaction under default propagation, it joins the outer transaction appropriately. `readOnly = true` on a participating call does not split off a new read transaction.

Nor is `readOnly` a runtime checker forbidding every data mutation in Java. It is metadata/a hint used by infrastructure; data protection must rely on appropriate contracts and configuration.

### The proxy must actually participate

With typical proxy-based transactions, the service must be a Spring bean and the call must go through the proxy. Manually instantiating `new CourseService(...)` receives no transaction advice.

One method inside the same service calling another `@Transactional` method directly also does not open a new transaction per the target method's annotation. This is class self-invocation in proxy mode. [Spring Framework: Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

Do not take this class self-invocation rule and conclude arbitrarily that all calls between methods on a repository proxy are ignored. When diagnosing, identify which object and interceptors actually participate.

## 10. Misleading placements of code

### Putting all of publishCourse into a default method

At first it might be just a few lines. Once audit logging, permission checks, and event publishing arrive, the repository interface knows too much about the application.

Dependencies become hard to express, transactions become opaque, and the persistence API carries actions beyond data access.

Keep helpers like `getRequiredById` and let the service invoke them in the use case.

### Injecting CourseRepository itself into CourseCatalogImpl

A fragment injecting the repository that contains it easily creates circular dependencies or a call path looping back into the running method.

If a fragment needs JPA operations, use `EntityManager` or appropriate persistence dependencies. If you need to coordinate repositories to complete a use case, move orchestration to a service.

### Having a fragment send email after an update

That may be syntactically valid code, yet it mixes data writes with external side effects. Database transactions do not automatically recall sent emails upon errors.

If a use case needs notifications, the service should express notification policy, while post-commit/outbox mechanisms are designed to the required guarantee level. Do not keep a network call inside a fragment merely because it happens "right after saving."

### Having services assemble long JPQL strings

Services can use `EntityManager`, yet if a significant part is query construction, binding, and mapping, extract that part into a fragment or dedicated query component. The service retains the business story and calls the query contract.

### Creating services that merely forward every CRUD method

Not every repository call needs a wrapper forwarding identical signatures. A service earns its place when it expresses use cases, policies, transactions, coordination, or application output contracts.

Do not add empty layers just to satisfy a fixed layer count.

## 11. Undiscovered fragment: separating wiring errors from business errors

If `findPublishedCatalog` is not composed properly, Spring Data may try to treat it as a query method and report that the corresponding property cannot be found.

Check in order:

1. Does `CourseRepository` extend `CourseCatalog`?
2. Does the implementation actually `implements CourseCatalog`?
3. Does the class name follow `CourseCatalogImpl` or the configured postfix?
4. Does the class reside inside the discovery scope?
5. Are there duplicate implementations or ambiguous bean configurations?
6. Does the repository use the right `EntityManagerFactory` and transaction manager?

Do not rename the method to a long `findBy...` name just to dodge a wiring error when the real goal was calling the fragment.

Custom fragments can override base methods, and composition order matters when signatures overlap. In this lesson, keep signatures distinct to clarify responsibilities. If intentionally overriding `save` or composing multiple fragments with the same method, design and test explicitly instead of relying implicitly on ordering.

## 12. Testing each responsibility with the right kind of evidence

| Part to test | Meaningful verification | What remains unproved |
| --- | --- | --- |
| Default helper | Found returns entity; missing throws right exception | Does not prove Spring composed fragments |
| Entity publish | Missing content rejected; valid changes state | Does not prove SQL or commit |
| Fragment | JPA integration test with matched and excluded data | Does not prove full service rollback |
| Service policy | Unit test with mocked repositories and fixed Clock | Does not prove transaction advice |
| Service transaction | Invoke real Spring bean and check DB after failure | Does not replace concurrency testing |

### Testing the fragment

Prepare at least these groups:

- Unpublished courses.
- Published courses in the target category.
- Published courses in another category.
- Courses on both sides of `createdAfter`.
- Multiple rows sharing `createdAt` to verify the `id` tie-breaker.
- Count exceeding `limit`.

Call the method through `CourseRepository` in a JPA integration test so discovery and composition are verified together. Manually instantiating `CourseCatalogImpl` with a mocked `EntityManager` does not verify Spring Data composed the fragment into the repository.

Verify both DTO contents and limits, not just that the list is non-null.

### Testing service transactions

Include a failure after the course was modified yet before the use case finishes. Then re-read the database in a new transaction/persistence context to check both course state and audit.

Do not wrap the whole test in an outer transaction and conclude it proves the service opens transactions properly. The test's transaction can mask a missing `@Transactional` on the service.

Nor should you manually `new` a service with mocked repositories to assert rollback. Mocks neither commit nor roll back a database.

### Testing concurrent calls if business requires

The `if (course.isPublished()) return` check stops a subsequent call after committed updates from creating a duplicate audit. It does not by itself prove the behavior of two concurrent transactions.

The example has `@Version`, enabling detection of concurrent updates. Exception handling, retry policies, and "at most one audit per state transition" must be verified against the system's contract.

## 13. When a requirement touches multiple responsibility zones

Suppose a requirement is added:

> Administrators may only publish courses in their own unit; the public catalog must filter by category; publishing must record history.

You can divide it:

| Requirement detail | Appropriate home |
| --- | --- |
| Fetch entity by ID or report missing | Repository default helper |
| Check actor's permission for the unit | Authorization/policy component and service use case |
| Course content sufficient to publish | Entity or domain policy |
| Load catalog with conditions and projection | Query method or fragment |
| Persist state and audit together | Service transaction |
| SQL, indexes, fetch plans for queries | Persistence layer and schema |

Fragments do not need to be chosen for every query. If `@Query` or a derived query already expresses it clearly and controllably, use it directly. Add custom implementations only when custom coding adds value in expressiveness, reuse, or persistence control.

Conversely, a service can coordinate multiple repositories even when every query is simple. SQL complexity and use-case complexity are two independent axes.

## 14. Decision workflow when adding a method

1. Write down the method's purpose in one sentence.
2. If it is just a short combination of existing repository APIs, consider a default method.
3. If it needs custom query or persistence implementation, define a scoped fragment interface and implementation.
4. If the description is a multi-step business action, place the use case in a service and define its transaction.
5. Put object-intrinsic invariants in the entity/domain model where appropriate.
6. Check that dependency direction stays clear: services use persistence; fragments do not loop back to orchestrate services calling them.
7. Pick tests matching what must be proved: logic, wiring, SQL, or transactions.
8. If a method begins taking on new responsibilities, split by responsibility rather than just renaming classes.

A good design can use all three in the same use case. What matters is that readers see what the helper does, what mechanism the fragment provides, and what the service guarantees for the overall action.

## 15. Practice exercise

1. Create the entities, DTO, fragment, and repositories from the example.
2. Call `getRequiredById` with existing and nonexistent IDs, documenting the exception contract.
3. Call `findPublishedCatalog` across combinations of `category` and `createdAfter`, verifying limit and sort.
4. Call `publishCourse` through the Spring service and check course state and audit after commit.
5. Trigger a failure during the audit step and verify rollback from a fresh persistence context.
6. Move query construction into the service in an experimental branch, then explain which parts belong back in the fragment.
7. Explain why sending email inside a fragment or calling two repositories from a default method does not guarantee use-case atomicity.

After the practice exercise, you should be able to point to a piece of code and identify whether it represents a repository utility, persistence mechanism, or business action, and choose the right transaction boundary for that action.
