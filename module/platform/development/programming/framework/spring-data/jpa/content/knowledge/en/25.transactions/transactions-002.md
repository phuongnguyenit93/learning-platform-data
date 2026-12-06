# Default transaction behavior of CRUD and custom query methods

In Spring Data JPA, having a method in a repository does not mean every method shares the same transaction configuration. `save`, `findById`, a new derived query, and a method with `@Query` follow different execution paths.

The point to remember is: **built-in CRUD operations receive transaction metadata from the underlying implementation; query methods you declare do not automatically receive transaction configuration just because their names start with find, count, or delete.** A service-level transaction can also encompass all of these calls.

Understanding the difference helps you design the persistence layer to match your needs: reading and modifying entities within a single unit of work, avoiding partial data writes, and testing commit/rollback behavior rather than merely observing Java objects.

This lesson uses Java 17, Spring Boot 3, Spring Data JPA 3.5, and `jakarta.persistence`. The examples assume standard repository configuration, transaction management enabled, and shared use of a single JPA transaction manager.

## 1. Two questions that must be separated

For a repository method, ask:

1. What transaction metadata does the method have?
2. When called, does a compatible outer transaction already exist?

For example, `findById` has a default read-only configuration. However, if called from a service running a write transaction, it typically participates in that write transaction and does not turn the entire process into read-only.

Conversely, a derived query without its own transaction annotation can still run inside a service transaction. Therefore, "the method does not open a transaction on its own" is not synonymous with "the method always runs outside a transaction."

```text
Lời gọi từ ứng dụng
    |
    +-- Chưa có transaction
    |       -> metadata của method quyết định có mở hay không
    |
    +-- Đã có transaction phù hợp
            -> method có thể sử dụng context của transaction ngoài
```

This lesson examines standard `REQUIRED` propagation. Configurations such as `REQUIRES_NEW` or multiple transaction managers require separate analysis.

## 2. Repository default matrix

| Method group | Examples | Default transaction configuration |
| --- | --- | --- |
| Built-in read CRUD | `findById`, `findAll`, `existsById`, `count` | Transaction with `readOnly = true` |
| Built-in write CRUD | `save`, `saveAll`, `deleteById`, `deleteAll` | Write transaction with standard `@Transactional` |
| JpaRepository write utility methods | `flush`, `saveAndFlush` | Write transaction according to the implementation |
| Custom derived query | `findByCategory`, `countByPublishedTrue` | Not automatically assigned transaction metadata |
| Custom method with `@Query` | JPQL select or native select | Not automatically assigned transaction metadata |
| Query with `@Modifying` | JPQL update/delete via `@Query` | `@Modifying` does not automatically open a transaction |
| Custom default method | Combining multiple repository calls | Does not automatically have an encompassing transaction |
| Method implemented by a fragment | Depends on implementation | Follows the fragment's transaction metadata and outer call |

These are default configurations, not an unchangeable rule. Annotations you declare, a custom base repository, or configuration disabling default transactions can alter the behavior.

Spring Data JPA describes the difference between inherited CRUD, custom-declared query methods, and default methods in the Transactionality section. [Transactionality documentation](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html).

## 3. Why does built-in CRUD have transactions?

In standard JPA configuration, the base methods are implemented by `SimpleJpaRepository`. This class has read-only metadata, while write methods have appropriate annotations to perform updates.

You can picture the mechanism, not as code to copy:

```java
@Transactional(readOnly = true)
class SimpleJpaRepositoryLike {

    // Các thao tác đọc sử dụng cấu hình đọc.

    @Transactional
    public Object save(Object entity) {
        // persist hoặc merge
        return entity;
    }
}
```

`@Transactional` on the write method overrides the class-level read configuration for that method. Therefore, the default for `save` is not read-only simply because most repository methods are used for reading. [SimpleJpaRepository source code](https://github.com/spring-projects/spring-data-jpa/blob/3.5.x/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/support/SimpleJpaRepository.java).

When calling `repository.save(entity)` with no outer transaction, the repository proxy can open a transaction for the save operation and complete it when the call finishes. When a compatible service transaction already exists, the save operation participates in the existing transaction.

That is why "save has returned" and "the use case has committed" are only equivalent in certain contexts. Within a service transaction, commit still happens at the end of the outer unit of work.

## 4. Illustrative entity and repository

A simple entity for the examples:

```java
package com.example.learning;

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

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private String category;

    @Column(nullable = false)
    private boolean published;

    protected Course() {
    }

    public Course(
            String code,
            String title,
            String category,
            boolean published) {
        this.code = code;
        this.title = title;
        this.category = category;
        this.published = published;
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getTitle() {
        return title;
    }

    public String getCategory() {
        return category;
    }

    public boolean isPublished() {
        return published;
    }

    public void rename(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException(
                "Tiêu đề không được rỗng"
            );
        }
        this.title = title;
    }
}
```

The first repository is written to observe the differences in defaults:

```java
package com.example.learning;

import java.util.List;
import java.util.NoSuchElementException;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    List<Course> findByPublishedTrue();

    Optional<Course> findByCode(String code);

    @Query("""
        select c
        from Course c
        where c.category = :category
        order by c.id
        """)
    List<Course> loadCategory(
        @Param("category") String category
    );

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

`findById` is a base method with read metadata. `findByCode` and `findByPublishedTrue` are new derived queries, so they do not automatically have the same metadata. `loadCategory` also does not automatically open a transaction just because it has `@Query`.

Do not confuse "derived query" with "inherited CRUD": both contain `find`, but their implementation source and metadata differ.

## 5. A working SELECT does not prove a Spring transaction exists

In many JPA configurations, a plain select query can execute outside an application transaction. Therefore, testing `findByPublishedTrue` and seeing data returned does not prove Spring automatically opened a transaction for the method.

You must distinguish:

- A transaction managed by Spring.
- The persistence context being used.
- How JDBC/the database executes the statement.
- The scope during which entities remain managed.

They are related, but they are not the same concept.

The fact that a plain read query works does not mean every read operation needs no transaction. For example, queries with locks or `Stream` results require an appropriate resource lifecycle. Modifying entity state and relying on dirty checking also requires a clearly designed write transaction.

For read-then-decide-then-write steps, the fact that each individual select "works" does not replace an encompassing unit of work.

## 6. Declaring a transaction for a query method

If you want a standalone query method to have a read transaction, you can declare it directly:

```java
@Transactional(readOnly = true)
List<Course> findByPublishedTrue();
```

Or:

```java
@Transactional(readOnly = true)
@Query("""
    select c
    from Course c
    where c.category = :category
    order by c.id
    """)
List<Course> loadCategory(
    @Param("category") String category
);
```

The import here is:

```java
import org.springframework.transaction.annotation.Transactional;
```

The two annotations solve two different concerns:

| Annotation | Responsibility |
| --- | --- |
| `@Query` | Provides the JPQL/SQL definition |
| `@Transactional` | Provides transaction metadata |
| `@Param` | Binds a Java parameter to a named query parameter |

If all query methods are wrapped by services in appropriate transactions, you do not necessarily have to repeat the same annotation on every method. What is needed is a clear policy: readers of the code know where the unit of work begins.

Do not scatter annotations around just to make errors disappear without determining the scope that needs to commit or roll back.

## 7. Changing the configuration of inherited CRUD

You can redeclare a base method to adjust its transaction configuration:

```java
@Override
@Transactional(readOnly = true, timeout = 5)
Optional<Course> findById(Long id);
```

This snippet is placed in the repository interface, rather than rewriting the `findById` implementation.

If you only write:

```java
@Override
@Transactional(timeout = 5)
List<Course> findAll();
```

then the new annotation uses `readOnly = false` according to its default value. Do not assume the old read-only attribute is automatically merged into the new annotation. If you want to preserve read semantics, declare it explicitly.

Timeout is also not a timer that interrupts every line of Java. How it is applied depends on the transaction manager, the resources, and whether the call creates a new transaction or participates in an outer one.

## 8. @Modifying is not enough to run UPDATE or DELETE

A bulk update can be declared as follows:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Transactional
@Query("""
    update Course c
    set c.published = false
    where c.category = :category
    """)
int withdrawCategory(
    @Param("category") String category
);
```

Additional imports:

```java
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.transaction.annotation.Transactional;
```

Meaning of each part:

- `@Query` holds the JPQL statement.
- `@Modifying` tells Spring Data this is a data-modifying query rather than a read query.
- `@Transactional` ensures a write transaction scope when the method is called standalone through the proxy.

If you omit `@Transactional` and there is no outer transaction, `@Modifying` does not create a transaction on its own. Executing the update/delete may throw a transaction-required error. [Modifying Queries documentation](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.modifying-queries).

`flushAutomatically` pushes pending changes before the query; `clearAutomatically` clears the persistence context after the query to avoid continuing to read stale entity state. Both affect the entire associated context, not just the single object of interest.

The example uses these options intentionally. Do not automatically add clear to every write query: callers must know that previously loaded entities may no longer be managed.

### Derived delete is a different case

```java
@Transactional
long deleteByPublishedFalse();
```

This is a delete derived from the method name, not a JPQL delete inside `@Query`. It does not require `@Modifying` under the same mechanism as a bulk query.

However, it is still a custom-declared method and requires a transaction when performing the remove. If the test data has no matching rows, a delete that does not actually delete anything can hide a missing transaction configuration.

Do not equate derived delete with bulk delete: callbacks, how entities are loaded, and the impact on the persistence context can differ.

## 9. Service-level transactions encompass a unit of work

A service that renames a course title:

```java
package com.example.learning;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseService {

    private final CourseRepository repository;

    public CourseService(CourseRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void renameCourse(Long id, String newTitle) {
        Course course = repository.getRequiredById(id);

        course.rename(newTitle);

        repository.save(course);
    }
}
```

Execution flow:

```text
Gọi service qua Spring proxy
    |
Bắt đầu hoặc tham gia transaction ghi
    |
getRequiredById -> findById
    |
Entity được tải trong đơn vị công việc
    |
course.rename(...)
    |
save tham gia transaction hiện có
    |
Flush/commit khi đơn vị công việc hoàn tất
```

In the example, the entity is loaded inside the transaction and is therefore managed. Dirty checking can already track changes; the `save` call is kept to show operating through the repository abstraction.

`save` uses persist or merge depending on the entity state. It does not mean "always INSERT," nor does it mean "always commit immediately on this line." [Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/entity-persistence.html).

If a use case coordinates multiple repositories, the service boundary can encompass them provided they participate in the appropriate transaction manager/resources. Two independent datasources do not automatically become an atomic transaction just because the method has `@Transactional`.

## 10. The outer transaction determines actual attributes when participating

Consider the service:

```java
@Transactional
public void updateSomething(Long id) {
    Course course = repository.findById(id)
        .orElseThrow();

    course.rename("Tiêu đề mới");
}
```

Even though `findById` has a read-only default, it usually participates in the service's write transaction. The outer transaction is not turned into read-only.

The reverse case:

```java
@Transactional(readOnly = true)
public void wrongWriteFlow(Long id) {
    Course course = repository.findById(id)
        .orElseThrow();

    course.rename("Tiêu đề mới");

    repository.save(course);
}
```

Do not expect the write metadata of `save` to automatically upgrade an outer read-only transaction to read-write. With default propagation, the method participates in the outer transaction. Depending on the configuration, writes may not be flushed as expected or may be rejected by the database.

Spring Framework describes `REQUIRED` as creating a transaction if none exists or participating in the outer transaction. Local attributes such as read-only, timeout, and isolation normally do not override the characteristics of the transaction being joined. The transaction manager can also be configured to check for incompatibilities rather than silently accepting them. [Transaction Propagation](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/tx-propagation.html).

The fix is to place the right transaction semantics at the use case boundary. Do not switch every repository method to `REQUIRES_NEW` as a general workaround, because doing so allows steps to commit independently.

## 11. readOnly is not a data-locking mechanism

`readOnly = true` informs the infrastructure of read intent and may enable optimizations. When combined with Hibernate, it can affect the flush mode and change tracking.

However, it should not be understood as:

- A checker that forbids all setters in Java.
- An immutable snapshot under every isolation level.
- A database authorization mechanism.
- A guarantee that every query is faster.
- A transaction that uses no connection.

If you need a consistent snapshot across multiple queries, check isolation and the database contract. If you need to prevent a user from writing, you must have appropriate access-control policies and database accounts.

For write services, use a write transaction. For read-only services that need a consistent context for loading data, declare a read transaction as needed instead of relying on accidental OSIV effects.

## 12. Default methods do not automatically turn multiple calls into one transaction

A helper like:

```java
default Course getRequiredById(Long id) {
    return findById(id).orElseThrow();
}
```

relies on a built-in read method. However, if a default method performs multiple write operations, you cannot infer that all of them automatically run inside a single shared transaction just because each individual operation has transaction metadata.

Example of a design that needs review:

```java
default void renameTwoCourses(
        Long firstId,
        Long secondId,
        String title) {

    Course first = findById(firstId).orElseThrow();
    first.rename(title);
    save(first);

    Course second = findById(secondId).orElseThrow();
    second.rename(title);
    save(second);
}
```

Without an encompassing transaction, if the second step fails, the changes from the previous step may already be finalized. A default method does not automatically add an atomic boundary.

You can declare a transaction explicitly on a repository method. Even so, "renaming two courses as a single action" should usually be expressed by a service with `@Transactional` wrapping the whole process.

Do not conclude that default methods do not support transactions; what must be distinguished is whether a transaction has been declared and actually applied.

## 13. save, flush, and commit are three different things

| Operation | What it represents | What must not be inferred |
| --- | --- | --- |
| `save` | Passes the entity through the repository's persist/merge mechanism | SQL is not guaranteed to be sent immediately; outer transaction is not guaranteed to have committed |
| `flush` | Synchronizes pending changes with the database inside the transaction | Data is not guaranteed to be committed |
| Commit | Completes the transaction successfully according to database mechanics | Does not make external side effects outside the database atomic |

When SQL is sent depends on the ID strategy, flush mode, and subsequent operations. With IDENTITY, some INSERTs may be executed early to obtain the ID. A query can also cause the persistence context to flush before running.

An important checkpoint is that a transaction can still roll back after flush. Seeing an UPDATE statement in the log is not proof that data remained durable after the use case finished.

If you need to verify state after rollback, re-read using a new transaction/persistence context and avoid only inspecting the modified object in memory.

## 14. Rollback also depends on exceptions and the call path

With standard Spring configuration without custom rollback rules:

- RuntimeException and Error lead to rollback.
- Checked exceptions do not by default follow the same rule.
- You can declare `rollbackFor` or configure another policy as required.

Example:

```java
@Transactional(rollbackFor = ImportFailure.class)
public void importCourses(...) throws ImportFailure {
    // Thực hiện một đơn vị công việc.
}
```

Here, `ImportFailure` represents an application-specific checked exception. Choosing rollback rules must follow the error contract, not just the exception name.

If you catch and swallow an exception inside the service, the transaction interceptor may never see an exception escape. Yet you also cannot infer that the transaction will definitely commit: a resource or an inner scope may already have marked it rollback-only.

Additionally, the annotation must be applied by the infrastructure. In standard proxy mode:

- A service instantiated with `new` does not receive Spring's transaction advice.
- Calling one method from another method in the same service does not automatically trigger the called method's transaction metadata.
- A transaction bound to the current thread does not automatically follow work handed off to another thread.

These behaviors belong to Spring's transaction mechanism and do not change simply because the underlying repository is JPA. [Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

## 15. Streams require a transaction spanning the entire consumption period

If a repository has:

```java
@Query("""
    select c
    from Course c
    where c.published = true
    """)
Stream<Course> streamPublished();
```

then the consuming service should hold the transaction open for the entire duration:

```java
@Transactional(readOnly = true)
public void processPublished() {
    try (Stream<Course> stream =
            repository.streamPublished()) {

        stream.forEach(this::processOne);
    }
}
```

`processOne` is synchronous processing work within the service. Do not return an open stream to a controller and let the service transaction end before reading the data.

Simply adding `@Transactional` to the stream-returning repository method does not necessarily solve the lifecycle: a transaction opened solely for that call may already have ended when the stream is returned outward. The boundary must encompass the resource-consumption phase. [Streaming Query Results](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/query-methods-details.html#repositories.query-streaming).

Also do not hold a very long read transaction open just to wait on slow network calls. For large datasets, chunked processing may be required.

## 16. Verifying transactions without tests masking the behavior

`@DataJpaTest` normally creates a transaction for the test. When a repository or service participates in that transaction, a method missing an annotation can still "run fine" in the test.

Therefore, testing default behavior needs to separate:

1. The transaction created by the test framework.
2. The transaction created by the application method.
3. The transaction used to inspect data after the method completes.

The following example disables the outer test transaction and calls a real bean to verify rollback. The project needs the entity/repository above, Spring Boot test, a test database, and an application configuration that `@DataJpaTest` can locate.

```java
package com.example.learning;

import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DataJpaTest
@Import(RepositoryTransactionTest.RenameProbe.class)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class RepositoryTransactionTest {

    @Autowired
    CourseRepository repository;

    @Autowired
    RenameProbe probe;

    Long courseId;

    @BeforeEach
    void insertCourse() {
        Course saved = repository.save(
            new Course(
                "TX-" + UUID.randomUUID(),
                "Tiêu đề cũ",
                "spring",
                true
            )
        );

        courseId = saved.getId();
    }

    @AfterEach
    void cleanUp() {
        if (courseId != null) {
            repository.deleteById(courseId);
        }
    }

    @Test
    void inheritedSaveWorksWithoutTestTransaction() {
        Course reloaded = repository.findById(courseId)
            .orElseThrow();

        assertThat(reloaded.getTitle())
            .isEqualTo("Tiêu đề cũ");
    }

    @Test
    void outerServiceTransactionRollsBackFlushedUpdate() {
        assertThatThrownBy(() ->
            probe.renameAndFail(courseId)
        ).isInstanceOf(IllegalStateException.class);

        Course reloaded = repository.findById(courseId)
            .orElseThrow();

        assertThat(reloaded.getTitle())
            .isEqualTo("Tiêu đề cũ");
    }

    static class RenameProbe {

        private final CourseRepository repository;

        RenameProbe(CourseRepository repository) {
            this.repository = repository;
        }

        @Transactional
        public void renameAndFail(Long id) {
            Course course =
                repository.getRequiredById(id);

            course.rename("Tiêu đề chưa được commit");

            repository.flush();

            throw new IllegalStateException(
                "Mô phỏng lỗi sau flush"
            );
        }
    }
}
```

`RenameProbe` is a bean for testing, not a failing method to put into a production service. `@Import` registers it in the context so the call can go through the transaction proxy.

The test intentionally flushes before throwing: the UPDATE has a chance to be sent to the database yet must still roll back. After the call, `findById` reads within the transaction scope of that CRUD operation itself, without reusing the entity modified inside the service.

Data is created and deleted through the repository in the test database. Because the test has no encompassing transaction to roll back the fixture automatically, the cleanup step is necessary.

With an ORM, checking only the object without flushing can produce misleading test results. The Spring Test documentation explains both test-managed transactions and flushing to avoid false positives. [Transaction Management in Spring Test](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

## 17. Diagnosing common misconceptions

| Symptom | What to check |
| --- | --- |
| `findById` runs but a `@Query` update method fails with transaction required | Built-in CRUD and custom queries have different metadata; `@Modifying` does not replace `@Transactional` |
| Write repository method has an annotation yet changes are not saved | An outer read-only transaction exists, the call bypassed the proxy, or the entity is not in the expected context |
| Service fails after step two yet step one was saved | Missing encompassing transaction or independent propagation/resources |
| UPDATE appears in logs yet database did not change after exception | Flush occurred but the transaction rolled back |
| Tests always pass even though the service lacks an annotation | The test's transaction is wrapping the call |
| Calling a setter after `findById` outside a service shows no update | No encompassing write unit of work; do not rely on an entity accidentally remaining managed |
| Changing `readOnly` on the repository shows no effect | The method is participating in an outer transaction |
| Stream fails when the controller reads it | The transaction ended before consumption or the stream was not managed properly |

If a project intentionally sets `enableDefaultTransactions = false` in `@EnableJpaRepositories`, the default CRUD table no longer applies in the usual way. Only disable this feature when the application has a clear and verified outer transaction policy; do not use it as a random fix.

## 18. Process for applying to a use case

1. Identify all steps that must succeed together or roll back together.
2. Place the transaction at a boundary broad enough to encompass those steps.
3. Classify each repository method as inherited CRUD, custom query, default method, or fragment.
4. For queries called standalone, declare transaction metadata as needed.
5. For write queries, distinguish query-execution annotations from transaction annotations.
6. Verify the actual outer transaction, propagation, and transaction manager.
7. Verify the outcome after commit/rollback from a fresh context.
8. Test failures at flush time, not just at setter or save invocation time.

## 19. Practice exercises

1. Call `save` and `findById` in a test with no outer transaction and inspect the data after the calls return.
2. Add a read derived query and explain why a successful read does not prove the method opens a transaction on its own.
3. Create a JPQL update with `@Modifying`, try calling it outside a transaction before declaring `@Transactional`, then add the proper configuration.
4. Compare the standalone update method with the same method when called from a read-only service.
5. Run a test that flushes then throws a RuntimeException, and re-read to confirm rollback.
6. Remove the annotation from the test probe bean and identify why the test transaction can hide the bug if the outer wrapping transaction is not disabled.
7. Explain the differences between "the query ran," "the entity was modified," "flushed," and "committed."

The goal is the ability to point out **where transaction metadata comes from** and **which transaction actually wraps the call**, rather than guessing based on repository method names.
