# Code That Expresses Intent and the Problem Model

Imagine you are assigned to fix a course registration feature. Inside a long method, there is a statement:

~~~java
if (s == 1 && n < max && !ids.contains(id)) {
    ids.add(id);
}
~~~

The snippet is short and not hard to read in terms of Java syntax. Yet to know whether it is **right or wrong**, you have to ask yourself: what state does `s == 1` represent, what is `n` counting, which limit is `max`, and why must `id` not be in the list? If you need to change the registration rules, you also have to search whether similar conditions appear elsewhere.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties that make source code **reliable, easy to understand, and easy to change**. This lesson in the **Readability** chapter focuses on a crucial capability: **source code should help readers recognize the author's intent and the domain concepts**, rather than forcing them to trace technical details to guess business rules.

## Learning Objectives

After this lesson, you can:

- Distinguish **business intent** from **implementation using Java statements**.
- Name variables, methods, and data types after meaningful concepts in the problem domain.
- Place related rules into the right object or operation so readers can see **invariants** and **validity conditions**.
- Recognize when a dedicated data type is needed, when a simple method is sufficient, and when abstraction makes code harder to understand.
- Evaluate readability through practical code review questions, not merely by brevity or line count.

## 1. Code Can Be Syntactically Easy to Read Yet Hard to Understand in Intent

Compare two ways of expressing the same idea:

~~~java
// Approach A: the reader has to decode the condition.
if (s == 1 && n < max && !ids.contains(id)) {
    ids.add(id);
}
~~~

~~~java
// Approach B: the operation name states the purpose.
course.enroll(studentId);
~~~

In **Approach A**, the reader must decode each variable and piece together the rule on their own. In **Approach B**, the reader immediately recognizes the action *enrolling a student into a course*. The conditions regarding open registration status, capacity, and duplicate enrollment can be encapsulated behind the `enroll` operation.

This does not mean Approach B is always correct. If `enroll` skips rules, a good name cannot save the program. **Clear naming communicates intent; design and testing must ensure the implementation fulfills that intent.**

Three layers of information can be distinguished:

| Layer | Question the reader needs answered | Example |
| --- | --- | --- |
| **Intent** | What is trying to be achieved? | Enroll a student in a course |
| **Domain rules** | When is that action valid? | The course is open, has available seats, and the student is not yet enrolled |
| **Implementation mechanism** | Which Java constructs execute it? | Check an `enum`, compare counts, look up in a `Set`, and add the element |

Readable code allows maintainers to move from **intent → rules → mechanism** when needed, rather than starting from machine-level operations and working backward to infer the business goal.

## 2. Start from the Language of the Problem Domain

Suppose the business requirements for a training system are as follows:

> A course has a fixed capacity. A student can be enrolled if the course is open, has available seats, and that student is not already enrolled. A closed course accepts no further students.

Before writing code, we identify the key concepts:

| Term in the domain | Agreed meaning | Possible Java representation |
| --- | --- | --- |
| Course | Unit that accepts students and manages capacity | `Course` |
| Student | Person with a unique identifier within the system scope | `StudentId` |
| Registration status | Open or closed | `CourseStatus.OPEN`, `CourseStatus.CLOSED` |
| Capacity | Maximum number of students accepted | `capacity` |
| Enrolled list | Set of identifiers of accepted students | `Set<StudentId>` |
| Available seat | Current enrollment count is less than capacity | `hasAvailableSeat()` |
| Enroll | Action of adding a student if conditions are valid | `enroll(studentId)` |

These names form a **ubiquitous language** among product owners, developers, and testers. When requirements change, everyone can talk about a “closed course”, “duplicate enrollment”, or “capacity” without talking around `flag`, `list`, and `count`.

Names in code should reflect the **agreed definition**, not necessarily copy an English term verbatim. For instance, if the product distinguishes *enrollment* from a *temporary reservation*, you should not share the name `register` for both behaviors. A name is meaningful only when everyone on the project understands it the same way.

### Shared Terminology Does Not Mean Creating a Custom Type for Every Noun

There is no need to create a `Capacity` class just because the domain mentions “capacity”. In a simple example, `int capacity` constrained to be greater than 0 may already be clear enough. Conversely, if both student IDs and course IDs are `String` values that often get passed in the wrong order, two types `StudentId` and `CourseId` can clarify intent right in the method signature.

**Choose the smallest representation that still makes the meaning and important rules clear.**

## 3. Put Rules in the Right Place: A Java Example

If condition checks are scattered across the UI, controllers, and services, each place can gradually drift in how it interprets the rules. Instead of forcing every caller to assemble the conditions manually, we can place the enrollment decision inside the `Course` object.

The following example uses **Java 17 or later** and assumes object operations occur on a single thread; concurrency and persistence are discussed separately at the end of the lesson.

~~~java
public enum CourseStatus {
    OPEN,
    CLOSED
}
~~~

Using an `enum` shows the reader the supported set of statuses, replacing unnamed numbers like `1` or `2`.

~~~java
public record StudentId(String value) {
    public StudentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Student ID must not be blank"
            );
        }
    }
}
~~~

`StudentId` is a small **value object**. It indicates that the value being used is a student identifier and prevents creating blank identifiers. With a Java `record`, `StudentId` instances with the same `value` are considered equal, making them suitable for storage in a `Set`.

The enrollment management class:

~~~java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public final class Course {
    private final int capacity;
    private final Set<StudentId> enrolledStudents = new HashSet<>();
    private CourseStatus status;

    public Course(int capacity, CourseStatus initialStatus) {
        if (capacity <= 0) {
            throw new IllegalArgumentException(
                "Capacity must be positive"
            );
        }
        this.capacity = capacity;
        this.status = Objects.requireNonNull(initialStatus);
    }

    public boolean canEnroll(StudentId studentId) {
        Objects.requireNonNull(studentId, "studentId");
        return status == CourseStatus.OPEN
            && hasAvailableSeat()
            && !enrolledStudents.contains(studentId);
    }

    public void enroll(StudentId studentId) {
        if (!canEnroll(studentId)) {
            throw new IllegalStateException(
                "Enrollment is not allowed"
            );
        }
        enrolledStudents.add(studentId);
    }

    public int remainingSeats() {
        return capacity - enrolledStudents.size();
    }

    public int enrolledCount() {
        return enrolledStudents.size();
    }

    public void closeRegistration() {
        status = CourseStatus.CLOSED;
    }

    private boolean hasAvailableSeat() {
        return enrolledStudents.size() < capacity;
    }
}
~~~

At the call site, intent is expressed concisely:

~~~java
Course course = new Course(2, CourseStatus.OPEN);
StudentId studentId = new StudentId("ST-001");

course.enroll(studentId);
~~~

Readers of the call site do not need to know whether the data is held in a `HashSet` or another structure. When they need to see **why enrollment is valid**, they can open the `canEnroll` method and read an expression close to the business rule.

### Specific Design Decisions

1. **Use `CourseStatus`:** statuses have names and a defined set of values. There is no need to remember that `1` means “open”.
2. **Use `StudentId`:** shows that the parameter is a student identifier. This type also validates critical input data.
3. **Use `Set<StudentId>`:** a set expresses the requirement that each student appears only once. However, `Set` alone is not enough to raise an error on duplicate enrollment, because `add` would simply return `false`; the `enroll` method still needs to enforce the rule.
4. **Place `hasAvailableSeat()` inside `Course`:** the formula for counting available seats is a detail that can be changed in a single place.
5. **Use `enroll()` to guard the condition:** the caller requests “enrollment” and the object decides whether it is accepted. Having the caller check `canEnroll()` does not replace checking inside `enroll()`.
6. **Do not expose the mutable internal set:** if external code were allowed to add or remove elements in `enrolledStudents` directly, it could bypass the enrollment rules.

This example only illustrates how code expresses intent. In a real product, confirmed rules would need to be added—such as enrollment permissions, whether the student has paid tuition, or how waitlists are handled. Do not invent and add them if the requirements have not specified them.

## 4. Name Things to Reduce Inference

Good names help readers answer **“what does this data mean?”** and **“what does this action do?”** the moment they look at the code.

| Confusing name | Clearer name | Reason |
| --- | --- | --- |
| `s` | `registrationStatus` | Shows this is the status of registration |
| `max` | `capacity` | Clearly states the course capacity limit |
| `list` | `enrolledStudents` | Shows who the collection contains |
| `check()` | `canEnroll(studentId)` | Expresses a specific true/false question |
| `handle()` | `enroll(studentId)` | Expresses a domain action |
| `getN()` | `remainingSeats()` | Returns a concept with a clear implied unit |
| `doProcess()` | `closeRegistration()` | Name states the state transition clearly |

Names should not be overly long just to recount every detail. `isCourseCurrentlyOpenForReceivingOneMoreStudentRegistration` is longer than `canEnroll` without necessarily being more helpful. When the action and receiver already provide sufficient context, a short and precise name is easier to read.

### Distinguish Question Names from Command Names

Keep these separated clearly:

- **Question:** `canEnroll(studentId)` returns a `boolean` and does not modify the enrollment list.
- **Command:** `enroll(studentId)` performs the enrollment or reports an error according to the contract.
- **Data query:** `remainingSeats()` returns the number of seats left.

When a method is named `isEligible()` yet also adds the student to the list, readers are easily misled because a **question** produces a side effect. Keeping the role of method names consistent helps prevent misuse.

## 5. The Problem Model Must Hold Both Rules and Data

A common way to organize code is for the `Course` object to contain only fields and getters/setters, while all external code performs the logic itself:

~~~java
// External callers assemble and maintain the rules themselves.
if (course.getStatus() == CourseStatus.OPEN
        && course.getEnrolledCount() < course.getCapacity()
        && !course.getStudentIds().contains(studentId)) {
    course.getStudentIds().add(studentId);
}
~~~

This snippet has three issues regarding readability and modifiability:

1. The rule for “when enrollment is allowed” is buried inside a long expression at the call site.
2. Other places may copy the expression and accidentally omit a condition.
3. Granting direct write access to the student collection prevents the `Course` object from protecting its own “no duplicates” or “never exceed capacity” invariants.

A good model does not necessarily have many classes. The key point is that **rules belonging to a responsibility should be expressed and protected within that responsibility**. When registration rules change, maintainers can go to `Course.enroll()` instead of hunting through multiple controllers, handlers, or services.

### What Do Invariants Say About the Model's Intent?

An **invariant** is a condition that must always hold true within a defined scope. In the example model:

- `capacity` is a positive integer.
- The number of enrolled students never exceeds `capacity`.
- Each `StudentId` appears at most once in the enrolled set.
- A successful enrollment operation can only occur when the course is open.

If the model exposes `setCapacity(-5)` or lets callers obtain the `Set` and add students directly, readers can hardly trust that these invariants are actually protected. **Type and API design** should make invalid states hard to construct, or at least make error paths explicit and controllable.

However, encapsulation alone does not guarantee correctness in every operational scenario. If multiple enrollment requests arrive concurrently, two threads could both observe `hasAvailableSeat() == true` and exceed capacity. The `Course` object shown above is **not thread-safe for concurrent access**. A production system may require locking, optimistic version control, transactions, and database constraints appropriate to the persistence architecture. What matters is that the business rules remain clearly stated and enforced at the necessary boundaries.

## 6. Code Intent Does Not Stop at Class Names

Readers also need to understand the **workflow**. Compare:

~~~java
// Hard to understand: technical steps obscure why they are executed.
var data = repository.findById(id);
if (data != null && data.getStatus() == 1) {
    data.setStatus(2);
    repository.save(data);
    eventClient.send(id);
}
~~~

with a flow described using meaningful concepts:

~~~java
// Sketch of how to organize intent, not a complete implementation.
Order order = orderRepository.requireById(orderId);
order.confirm();
orderRepository.save(order);
orderEvents.publishConfirmed(order.id());
~~~

In the second example, the reader can immediately recognize: **load order → confirm → save → notify**. However, confirming and publishing events reliably in practice still depends on transaction rules, error handling, and replay; renaming methods alone does not make those problems disappear.

A useful way to organize code is to let orchestration layers present the **sequence of work**, while domain objects or components express the **decision rules**. Details such as JDBC, HTTP, JSON, or storage mechanics should live in dedicated places when they obstruct the reader from understanding the main intent.

Not all technical details need to be hidden. If you are reading a class dedicated to database queries, names like `executeQuery`, `batchSize`, and `transaction` are the exact right language for that class. **Appropriate naming depends on the abstraction level and responsibility of the code.**

## 7. When Should You Create a New Method, Type, or Class?

Splitting code should be guided by **meaningful concepts and clear responsibilities**, rather than enforcing a fixed method length.

| Situation | What can you do? | Why? |
| --- | --- | --- |
| A condition has domain meaning and appears in multiple places | Create a `canEnroll()` method | The rule has a name, making it easy to find and update |
| Two `String` identifiers are easily confused when passed | Create `StudentId`, `CourseId` | Types distinguish their meaning |
| A group of numbers/fields has a rule that must always hold | Consider a value object | Centralizes invariant validation |
| A method contains multiple steps with different responsibilities | Extract steps with purpose-describing names | The main flow becomes clearer |
| An expression is used only once and is already clear | Keep it inline | Avoids pointless jumps across functions |
| There are not yet multiple real implementations | No need for complex interfaces or strategies yet | Reduces indirection and reading overhead |

**Example of over-abstraction:** if the system only has a single rule “a student can enroll when the course is open and has seats”, creating `EnrollmentEligibilityStrategyFactory`, `EligibilityRuleRegistry`, and a slew of configuration classes can make it harder for readers to locate the actual condition.

Conversely, if policies vary by course type, enrollment term, and multiple organizational regulations, a dedicated policy object may be necessary. Decisions should be based on **real variation in the problem domain** and the level of confusion caused by the current structure.

## 8. Comments, Documentation, and Examples Should Supplement Intent

Comments that merely repeat the statement add little value:

~~~java
// Check if there are seats left.
if (enrolledStudents.size() < capacity) {
    // Add the student.
    enrolledStudents.add(studentId);
}
~~~

These comments do not explain **why** the condition exists or why the rule was decided that way.

A more useful comment explains a **non-obvious rationale**:

~~~java
// Policy for this enrollment term only counts truly vacant seats;
// temporarily held seats are not considered available for enrollment.
int seatsAvailableForEnrollment = capacity
    - confirmedEnrollments
    - reservedSeats;
~~~

Here, both the variable name and the comment work together to communicate the rule. Comments must match the latest business decision; an outdated, inaccurate comment can be more dangerous than no comment at all.

Prefer:

- **Names** to express what data or operations represent.
- **Code structure** to represent responsibilities and relationships between steps.
- **Tests and examples** to illustrate allowed cases, rejected cases, and edge conditions.
- **Comments** to explain rationales, special constraints, or trade-offs that cannot be cleanly expressed in code.

## 9. Tests Are Also Documentation of the Model

Tests with clear names and data can help newcomers understand registration rules:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CourseTest {
    @Test
    void acceptsStudentWhenRegistrationIsOpenAndSeatIsAvailable() {
        Course course = new Course(1, CourseStatus.OPEN);
        StudentId student = new StudentId("ST-001");

        assertTrue(course.canEnroll(student));
        course.enroll(student);

        assertEquals(1, course.enrolledCount());
        assertEquals(0, course.remainingSeats());
        assertFalse(course.canEnroll(student));
    }

    @Test
    void rejectsDuplicateEnrollment() {
        Course course = new Course(2, CourseStatus.OPEN);
        StudentId student = new StudentId("ST-001");
        course.enroll(student);

        assertThrows(IllegalStateException.class,
            () -> course.enroll(student));
        assertEquals(1, course.enrolledCount());
    }

    @Test
    void rejectsEnrollmentWhenCourseIsFull() {
        Course course = new Course(1, CourseStatus.OPEN);
        course.enroll(new StudentId("ST-001"));

        assertThrows(IllegalStateException.class,
            () -> course.enroll(new StudentId("ST-002")));
    }

    @Test
    void rejectsEnrollmentAfterRegistrationCloses() {
        Course course = new Course(2, CourseStatus.OPEN);
        course.closeRegistration();

        assertThrows(IllegalStateException.class,
            () -> course.enroll(new StudentId("ST-001")));
    }
}
~~~

Test names express **condition and outcome**, not just the name of the method being called. Looking at `rejectsDuplicateEnrollment`, a reader immediately knows a testable rule. Even so, tests only prove the executed cases; they do not replace confirming rules with the business owner.

## 10. How to Evaluate Whether Code Truly Expresses Intent

During code review, instead of only asking “is it formatted properly?”, ask yourself:

1. **After reading class and method names, can I predict their responsibilities and expected outcomes?** If not, look for more accurate domain terminology.
2. **Do important conditions have meaningful names?** Long expressions or those containing `magic number` values may be hiding rules.
3. **What information do I have to read from elsewhere to understand this?** Too many hops across tiny helpers can also fragment intent.
4. **Is a single rule duplicated in multiple places?** If so, changing requirements can cause implementations to diverge.
5. **Do data types convey meaning and units?** `amountVnd` is clearer than `amount` when a system uses multiple currencies; `StudentId` is clearer than an easily confused `String`.
6. **Can invalid state be created too easily?** Check constructors, setters, and internal collections to see if invariants are protected.
7. **Do names and comments match the actual current behavior?** Good names that contradict reality still mislead readers.
8. **Is the abstraction level reasonable?** Readers should understand the main flow without wading through meaningless layers, while still being able to find the execution mechanism when needed.

Readability always has a contextual element: a Java beginner and someone familiar with the system for years may read the same snippet with different levels of effort. Nevertheless, consistent naming aligned with domain concepts, methods with clear responsibilities, and meaningful tests generally **reduce the amount of implicit knowledge** a maintainer must guess.

## 11. Practice Exercise

You are asked to review the following simulated snippet:

~~~java
void add(String x) {
    if (mode == 1 && list.size() < limit && !list.contains(x)) {
        list.add(x);
    }
}
~~~

Suppose the business team confirms: `mode == 1` means the course is open for registration; `list` holds the IDs of enrolled students; `limit` is capacity; a student cannot enroll twice.

**Question A.** Propose new names for the method, parameter, and key variables to express the intent accurately.

**Question B.** Which behaviors of the current snippet are not yet clearly specified and need to be clarified with the business owner?

**Question C.** If multiple enrollment requests can execute concurrently, what must be considered before claiming the program maintains the capacity limit?

### Suggested Answers

**A.** You can use `enroll(StudentId studentId)`, `registrationStatus`, `enrolledStudents`, and `capacity`. Put the check behavior in `Course.canEnroll(studentId)` and invoke it from `Course.enroll(studentId)`.

**B.** Need to clarify: what result is returned when the course is full or closed, whether duplicate enrollment raises an error or is ignored, how blank or invalid identifiers are handled, whether there is a waitlist policy, and who has permission to open/close registration. Do not invent new rules and treat them as existing requirements.

**C.** Checking `list.size() < limit` and then adding an element is a multi-step operation that may be unsafe when two requests run concurrently. Consistency protection must be designed at an appropriate level—such as transactions, locks, or version control—and tested under race conditions.

## Key Takeaways

Source code expresses intent well when readers see **the concepts, actions, and rules of the problem domain** directly in names, data types, and method structure. The goal is to reduce guesswork, make correctness easier to verify, and make code easier to change as requirements evolve.

A readable model places **responsibilities in the right places**, protects **key invariants**, uses a **language aligned with the domain**, and chooses a just-right level of abstraction. Good names are only valuable when actual behavior and checks consistently reflect that model.
