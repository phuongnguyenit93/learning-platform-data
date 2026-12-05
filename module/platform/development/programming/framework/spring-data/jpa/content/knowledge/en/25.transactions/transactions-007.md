# Rollback rules, checked exceptions, and rollbackFor

A method with `@Transactional` throwing an exception does not mean all changes are guaranteed to roll back. Spring must decide whether that exception matches the rollback rules, and whether the current transaction is still capable of committing.

In a persistence layer using Spring Data JPA, this distinction surfaces quickly in use cases that "modify an entity and then detect an error." A checked exception can propagate to the caller while the data is still committed if the transaction rules do not require rollback.

This lesson explains the defaults, `rollbackFor`, `noRollbackFor`, caught errors, and rollback-only state. Examples use Java 17, Spring Boot 3, Spring Data JPA, and the annotation `org.springframework.transaction.annotation.Transactional`.

## 1. Exceptions and transaction outcomes are two different pieces of information

Consider a use case:

```text
Bắt đầu transaction
    |
Tải khóa học
    |
Đổi tiêu đề
    |
Phát hiện lỗi và ném exception
    |
Spring áp dụng quy tắc giao dịch
    |
Commit hoặc rollback
```

An exception describes that the Java call did not finish normally. Rollback rules describe whether changes within the transaction must be undone.

The caller receiving an exception is not enough to conclude the database stayed untouched. Conversely, a method returning normally is also not enough to conclude a commit succeeded if the transaction was marked rollback-only.

To analyze properly, you need to know:

- Which exception actually crossed the transaction interceptor?
- Which rule applies to that exception?
- Is the method opening a new transaction or participating in an outer transaction?
- Did a resource error or another scope already mark it rollback-only?

## 2. Standard default rules

Without custom configuration:

| Outcome of transactional method | Default decision at transaction boundary |
| --- | --- |
| Returns normally | Attempts to commit if the transaction is still valid |
| Throws `RuntimeException` or subclass | Rollback |
| Throws `Error` | Rollback |
| Throws checked exception | Does not roll back by default |

Examples of checked exceptions include `IOException` and custom exceptions extending `Exception` without extending `RuntimeException`.

`IllegalArgumentException`, `IllegalStateException`, and common Spring `DataAccessException` types are unchecked exceptions. They belong to the group that requests rollback by default when escaping across the transaction boundary.

These defaults can be changed by method-level rules or an application-wide policy. Therefore, when diagnosing a project with custom settings, do not stop after checking only the exception's superclass. [Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

The table above also assumes a transaction capable of applying that decision. It does not promise "checked exceptions always commit": the database or another scope may already have rendered the transaction unable to commit.

## 3. Checked exceptions in Java do not inherently mean rollback

Define a business error:

```java
package com.example.learning;

public class CourseRejectedException extends Exception {

    public CourseRejectedException(String message) {
        super(message);
    }
}
```

Java requires the caller to catch or declare `throws CourseRejectedException`. This language-level check requirement is not Spring's transaction configuration.

The following two are completely different:

```java
public void rename(...) throws CourseRejectedException
```

and:

```java
@Transactional(rollbackFor = CourseRejectedException.class)
public void rename(...) throws CourseRejectedException
```

`throws` declares an error that may arise. `rollbackFor` declares the transactional effect when that corresponding error crosses the transaction interceptor.

There is no need to turn every checked exception into a RuntimeException just to control rollback. If a checked exception is an appropriate part of the application contract, configure the transaction rules explicitly.

## 4. A minimal model to observe data after errors

Entity used in this lesson:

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

    @Column(nullable = false)
    private String title;

    protected Course() {
    }

    public Course(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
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

Repository:

```java
package com.example.learning;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CourseRepository
        extends JpaRepository<Course, Long> {
}
```

Each public type is placed in its corresponding Java file. The examples assume an application with Spring Boot/JPA configuration, schema, and a database for testing.

`@Version` supports optimistic locking. In the tests below, there are no concurrent updates; the goal is to isolate the effect of exception rules from other errors.

## 5. Comparing a checked exception with and without rollbackFor

Illustrative service that deliberately modifies data and then always throws an error:

```java
package com.example.learning;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseRollbackDemo {

    private final CourseRepository repository;

    public CourseRollbackDemo(CourseRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void renameWithDefaultRules(
            Long id,
            String newTitle)
            throws CourseRejectedException {

        renameAndFlush(id, newTitle);

        throw new CourseRejectedException(
            "Mô phỏng kiểm tra nghiệp vụ thất bại"
        );
    }

    @Transactional(
        rollbackFor = CourseRejectedException.class
    )
    public void renameWithRollbackFor(
            Long id,
            String newTitle)
            throws CourseRejectedException {

        renameAndFlush(id, newTitle);

        throw new CourseRejectedException(
            "Mô phỏng kiểm tra nghiệp vụ thất bại"
        );
    }

    @Transactional
    public void renameWithRuntimeFailure(
            Long id,
            String newTitle) {

        renameAndFlush(id, newTitle);

        throw new IllegalStateException(
            "Mô phỏng lỗi unchecked"
        );
    }

    private void renameAndFlush(
            Long id,
            String newTitle) {

        Course course = repository.findById(id)
            .orElseThrow();

        course.rename(newTitle);

        repository.flush();
    }
}
```

This is a rule-demonstration bean, not a production API meant to always throw. Checks that can be performed before writing should be done early; the example intentionally places the error after the change to observe transaction behavior.

`renameAndFlush` is a private helper without its own transaction annotation. It runs inside the transaction already established when one of the three public methods is called through the Spring proxy.

### Predictions when each call opens its own transaction

Suppose the initial title is `"Old title"`, the new title is valid, and there are no other database errors:

| Method | Exception to caller | Title re-read after the call |
| --- | --- | --- |
| `renameWithDefaultRules` | `CourseRejectedException` | New title |
| `renameWithRollbackFor` | `CourseRejectedException` | Old title |
| `renameWithRuntimeFailure` | `IllegalStateException` | Old title |

The same checked exception can produce different database outcomes because the rollback metadata differs.

`flush` makes the test clearer: the UPDATE has a chance to be sent to the database before the exception occurs. It does not commit the transaction. Upon rollback, those changes are still undone according to database mechanics.

There is no `save` in the helper because the entity is loaded in a transaction and is managed; dirty checking and flush handle the change. This keeps focus on the transaction boundary rather than confusing "called save" with "committed."

## 6. rollbackFor matches by type and inheritance hierarchy

Declaring:

```java
@Transactional(
    rollbackFor = CourseRejectedException.class
)
```

applies to `CourseRejectedException` itself and its subclasses.

You can configure multiple types:

```java
@Transactional(
    rollbackFor = {
        CourseRejectedException.class,
        java.io.IOException.class
    }
)
```

Or choose a broad policy:

```java
@Transactional(rollbackFor = Exception.class)
```

`Exception.class` includes both checked exceptions and RuntimeException. It does not mean matching only checked exceptions. For Error, default rollback still applies unless altered by another rule.

A broad choice fits when the unit of work's contract is "any escaping exception cancels the changes." However, verify whether there is a need to commit upon an accepted error rather than applying the same annotation to every method.

Prefer type-based rules whenever possible. Types are compiler-checked and inheritance relationships are clearer than string names.

## 7. noRollbackFor: an exception to the rollback policy

There are cases where an error is an acceptable outcome and the written data still needs to be preserved. This can be expressed with `noRollbackFor`.

Example of a checked exception representing a non-critical warning:

```java
package com.example.learning;

public class NonCriticalWarning extends Exception {

    public NonCriticalWarning(String message) {
        super(message);
    }
}
```

Configuration:

```java
@Transactional(
    rollbackFor = Exception.class,
    noRollbackFor = NonCriticalWarning.class
)
public void updateAndReportWarning(...)
        throws NonCriticalWarning {
    // Thực hiện cập nhật được phép giữ lại.
    // Có thể ném NonCriticalWarning để thông báo.
}
```

The more specific rule for `NonCriticalWarning` wins over the broad `Exception` rule. Other exceptions matching `Exception` still require rollback.

Prediction table, with the same annotation above:

| Escaping exception | Deciding rule | Expected outcome if transaction remains valid |
| --- | --- | --- |
| `NonCriticalWarning` | Specific `noRollbackFor` | Can commit |
| Subclass of `NonCriticalWarning` | `noRollbackFor` via inheritance | Can commit |
| Other checked exception | `rollbackFor = Exception.class` | Rollback |
| Other RuntimeException | Broad rollback rule | Rollback |

Do not configure two conflicting rules for the same type and rely on declaration order. Use a rule hierarchy that is easy to explain.

`noRollbackFor` only states that this scope does not request rollback for that exception. It does not clear a previously set rollback-only flag and does not recover a transaction whose ability to commit was lost at the database level.

In particular, do not apply `noRollbackFor` to all persistence errors just to keep processing on an already-failed transaction.

## 8. Be careful with rollbackForClassName

Spring also allows:

```java
@Transactional(
    rollbackForClassName =
        "com.example.learning.CourseRejectedException"
)
```

String rules match by supported name/pattern and do not offer the same type safety as `rollbackFor = CourseRejectedException.class`.

An overly broad string like `"Exception"` can match many unintended types. Names with suffixes or nested classes can also match substring patterns.

Therefore, when the application can reference the exception class directly, choosing type-based rules is usually easier to verify and refactor.

The corresponding attributes are:

| By type | By string |
| --- | --- |
| `rollbackFor` | `rollbackForClassName` |
| `noRollbackFor` | `noRollbackForClassName` |

Do not treat this string as an arbitrary wildcard expression. Matching behavior must follow the exact Spring API of the version in use.

A wrapped exception must also be evaluated by the actual type that escapes. If you wrap a checked exception in another RuntimeException, that is a different exception as far as the transaction boundary rule is concerned; do not assume the rule for the inner checked exception automatically governs the wrapper.

## 9. Catching inside the method can prevent the rule from applying

Consider a method of the form:

```java
@Transactional(
    rollbackFor = CourseRejectedException.class
)
public boolean renameAndReport(
        Long id,
        String newTitle) {

    Course course = repository.findById(id)
        .orElseThrow();

    course.rename(newTitle);

    try {
        validateCourse(course);
        return true;
    } catch (CourseRejectedException ex) {
        return false;
    }
}
```

Here, `validateCourse` is a validation step that can throw a checked exception. Assume it only throws the Java business error and has not marked rollback-only elsewhere.

The exception was caught before the method returned. The transaction interceptor sees a normal return and does not see `CourseRejectedException` escape to apply `rollbackFor`. Returning false does not automatically mean rollback.

There are three directions to consider depending on the contract:

1. Let the exception escape across the transaction boundary, then translate it into a response in the outer caller layer.
2. Explicitly mark rollback-only if the method genuinely needs to return a result instead of throwing.
3. Restructure processing so failure decisions happen before modifying data whenever possible.

Catching the exception in the controller **after** calling the service through the proxy does not make the transaction revert to committing. The decision at the service boundary was already applied before the exception reached the controller.

## 10. When explicitly marking rollback-only is needed

One approach usable in a Spring-managed service:

```java
@Transactional
public boolean renameAndReport(
        Long id,
        String newTitle) {

    Course course = repository.findById(id)
        .orElseThrow();

    course.rename(newTitle);

    try {
        validateCourse(course);
        return true;
    } catch (CourseRejectedException ex) {
        TransactionAspectSupport
            .currentTransactionStatus()
            .setRollbackOnly();

        return false;
    }
}
```

Import:

```java
import org.springframework.transaction.interceptor
    .TransactionAspectSupport;
```

This snippet requires an active transaction status matching the transaction advice. It couples the code directly to Spring infrastructure, so it must be used deliberately.

If the contract can use exceptions and clear declarative annotations, that approach is usually easier to read. Do not use rollback-only as a hidden control-flow mechanism where the caller receives "success" while the data is discarded.

If the method only participates in an outer transaction, marking rollback-only also affects the commit capability of the entire outer unit of work.

## 11. Catching an error from another transactional bean can lead to UnexpectedRollbackException

This differs from catching an internal Java error in section 9.

A facade calls the `CourseRollbackDemo` bean:

```java
package com.example.learning;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseRollbackFacade {

    private final CourseRollbackDemo demo;

    public CourseRollbackFacade(CourseRollbackDemo demo) {
        this.demo = demo;
    }

    @Transactional
    public boolean tryRename(
            Long id,
            String title) {

        try {
            demo.renameWithRollbackFor(id, title);
            return true;
        } catch (CourseRejectedException ex) {
            return false;
        }
    }
}
```

With standard `REQUIRED` propagation:

```text
Facade mở transaction
    |
Gọi demo qua proxy
    |
demo tham gia cùng transaction
    |
Checked exception thoát khỏi demo
    |
rollbackFor của demo đánh dấu transaction rollback-only
    |
Facade catch và trả false
    |
Facade cố hoàn tất transaction
    |
Rollback; có thể nhận UnexpectedRollbackException
```

Catching in the facade does not clear the rollback-only marker set by the inner scope. The facade's caller may not receive false because an exception is thrown when the outer transaction completes.

Spring uses `UnexpectedRollbackException` so callers do not mistake a rolled-back process for a successful commit. [Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html).

To allow a step to fail independently while the outer step still commits, you must design transaction boundaries aligned with the business logic. `REQUIRES_NEW` creates an independent transaction when applied properly, yet it also allows independent commits and incurs its own resource cost. It is not a general cure for every UnexpectedRollbackException.

## 12. Rollback rules require a real transaction boundary

Annotations only take effect if the transaction infrastructure is applying them.

In standard proxy mode:

- The service must be a Spring bean.
- Calls must go through the proxy.
- Calling an annotated method from the same object does not automatically trigger advice on the called method.
- Manually calling `new` on a service in a test does not receive the transaction interceptor.
- A new thread does not automatically inherit the transaction bound to the caller's thread.

In `CourseRollbackDemo`, the three public methods must be called via the Spring bean. The private helper `renameAndFlush` does not need its own annotation because the transaction already exists at the public entry points.

If a method is called without a wrapping transaction and each repository call runs its own transaction, adding `rollbackFor` to a method not intercepted by a proxy will not undo previously committed transactions.

## 13. A global policy can change the checked-exception default

Since Spring Framework 6.2, you can configure a default rollback policy for all exceptions:

```java
@Configuration(proxyBeanMethods = false)
@EnableTransactionManagement(
    rollbackOn = RollbackOn.ALL_EXCEPTIONS
)
public class TransactionConfig {
}
```

Imports:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.annotation
    .EnableTransactionManagement;
import org.springframework.transaction.annotation.RollbackOn;
```

This is a separate configuration choice and is **not enabled in the default reference examples of this lesson**. If an application chooses this policy, the checked-exception case in `renameWithDefaultRules` will have a different outcome from the table in section 5.

Transaction-specific rules still need to be reviewed when a global configuration exists. Document your project's policy and test exceptions that are expected to commit, rather than changing the setting without evaluating the contract. [Using @Transactional: rollback configuration since Spring Framework 6.2](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

## 14. Rollback does not undo everything visible in the program

Database rollback does not automatically do the following:

| State or effect | What to understand |
| --- | --- |
| Modified Java object fields | The object may still retain the new values in memory |
| Entity/persistence context after error | Should not be reused as evidence of database state |
| Emails or HTTP requests already sent | A JPA transaction does not automatically revoke those effects |
| Files already written | Not automatically deleted or reverted |
| Other already-committed transactions | Not rolled back just because the current transaction failed |
| Allocated sequence/ID values | Should not be expected to be continuously reused |

When you need to confirm the outcome, re-read the database from a fresh transaction/persistence context.

If a use case must write data and send notifications with consistency guarantees, design a post-commit policy, outbox, or appropriate mechanism. Merely adding `rollbackFor` does not enlist external systems in a JPA transaction.

## 15. Verifying with tests that have no wrapping transaction

A default `@DataJpaTest` normally has a transaction managed by the test framework. That transaction can mask the difference between a method that opens its own transaction and one that merely participates.

The example below disables the test transaction, calls the real service, and re-reads the data after the method has finished:

```java
package com.example.learning;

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
@Import(CourseRollbackDemo.class)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class CourseRollbackRuleTest {

    @Autowired
    CourseRepository repository;

    @Autowired
    CourseRollbackDemo demo;

    Long courseId;

    @BeforeEach
    void setUp() {
        courseId = repository
            .save(new Course("Tiêu đề cũ"))
            .getId();
    }

    @AfterEach
    void cleanUp() {
        if (courseId != null) {
            repository.deleteById(courseId);
        }
    }

    @Test
    void checkedExceptionCommitsUnderStandardDefaults() {
        assertThatThrownBy(() ->
            demo.renameWithDefaultRules(
                courseId,
                "Tiêu đề mới"
            )
        ).isInstanceOf(CourseRejectedException.class);

        assertTitle("Tiêu đề mới");
    }

    @Test
    void rollbackForRollsBackCheckedException() {
        assertThatThrownBy(() ->
            demo.renameWithRollbackFor(
                courseId,
                "Tiêu đề mới"
            )
        ).isInstanceOf(CourseRejectedException.class);

        assertTitle("Tiêu đề cũ");
    }

    @Test
    void runtimeExceptionRollsBackByDefault() {
        assertThatThrownBy(() ->
            demo.renameWithRuntimeFailure(
                courseId,
                "Tiêu đề mới"
            )
        ).isInstanceOf(IllegalStateException.class);

        assertTitle("Tiêu đề cũ");
    }

    private void assertTitle(String expected) {
        Course reloaded = repository.findById(courseId)
            .orElseThrow();

        assertThat(reloaded.getTitle())
            .isEqualTo(expected);
    }
}
```

Conditions for the test to be meaningful:

- Global rollback policy for checked exceptions is not enabled.
- The service is imported as a bean, not instantiated manually with `new`.
- Uses a test database and entities/repositories within an appropriate scan scope.
- Calls do not participate in another outer transaction.
- No constraint or resource errors unexpectedly mark the transaction rollback-only.

Fixtures are created and deleted through CRUD operations that have their own transactions. After the service method, `findById` reads within the scope of a fresh repository call instead of only inspecting the modified object inside the service.

Do not put `rollbackFor` on the test method and assume you have tested the application's rules: transactions managed by Spring Test have different supporting attributes from application transactions. The test documentation also notes flushing to prevent ORM tests from passing before the error is actually pushed to the database. [Transaction Management in Spring Test](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

## 16. Reading symptoms to find causes

| Symptom | Possibilities to check |
| --- | --- |
| Exception thrown yet data still changed | Checked exception lacks a rollback rule or the call is not properly wrapped in a transaction |
| `rollbackFor` present yet data still changed | Exception caught, wrong actual type, self-invocation, or steps already committed separately |
| Error caught yet still receive UnexpectedRollbackException | Inner scope or resource marked rollback-only |
| `noRollbackFor` does not make the transaction commit | This rule cannot clear an uncommittable state |
| Logs show UPDATE yet data unchanged after error | Flush occurred but transaction rolled back |
| Object still has the new title after rollback | That is in-memory state; need to re-read the database |
| Tests always "keep data unchanged" | Test transaction may be rolling back the whole process |
| Changing exception superclass alters outcome | Error contract affected the default rule |

When diagnosing, trace the exception passing through each proxy rather than only reading the exception returned by the controller. A layer may wrap or catch the error before it reaches the next boundary.

## 17. Designing rollback policy by use case

A practical process:

1. Identify changes that must all be kept together or all be discarded together.
2. Place the transaction at an entry point broad enough to encompass those changes.
3. List all checked and unchecked exceptions that can escape.
4. State clearly which types mean "the entire action failed."
5. Use type-based rules with deliberate broad/narrow scope.
6. Review catch blocks and wrappers, especially when translating exceptions into booleans or DTOs.
7. Check inner transactional beans being called and the possibility of rollback-only.
8. Write tests asserting data after the call, not only asserting exceptions.
9. Verify external effects outside the database and independent transactions separately.

Deciding whether an exception is checked or unchecked should reflect the application's error contract. Deciding rollback should reflect the atomicity of the unit of work. The two decisions are connected via Spring's defaults, yet they should not be conflated into an implicit choice.

## 18. Practice exercises

1. Run the three cases in `CourseRollbackRuleTest` and explain the re-read data.
2. Create a subclass of `CourseRejectedException` and verify the type-based rule still applies.
3. Add `rollbackFor = Exception.class` together with a specific `noRollbackFor` and test both branches.
4. Catch the checked exception directly inside the service and return false; predict the database outcome beforehand.
5. Call the `rollbackFor` service from a REQUIRED facade that catches the error; observe the failure when the outer transaction finishes.
6. Re-read the entity after rollback using a fresh context and compare it with the previously modified object.
7. If your project uses Spring Framework 6.2 or later, try the global rollback configuration in a separate variant and update the prediction matrix.

The goal is the ability to explain why an exception leads to commit, rollback, or rollback-only, and to prove it using the data state after the transaction boundary finishes.
