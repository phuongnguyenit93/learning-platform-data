# Compilation Errors and Testing State When a Constructor Fails

Flexible Constructor Bodies allow placing certain statements before an explicit `super(...)` or `this(...)` constructor invocation. Starting in **Java 25**, this is a stable language feature under JEP 513; Java 25 and later code uses it directly without enabling preview. This article focuses on two things when applying the feature: identifying compilation errors in the early part of a constructor, and testing what has happened when initialization terminates with an exception.

## 1. Distinguishing Prologue and Epilogue

When a constructor has a `super(...)` or `this(...)` call, the statements preceding that call are called the **prologue**. The part following the call is the **epilogue**. Expressions used as arguments to the constructor invocation also belong to the *early construction context*.

~~~java
class AccountBase {
    AccountBase(String id) {
        System.out.println("Base constructor: " + id);
    }
}

class Account extends AccountBase {
    private final String id;

    Account(String rawId) {
        String normalized = rawId.strip();          // Prologue
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        this.id = normalized;                       // Blank field assignment
        super(normalized);                           // Constructor invocation
        System.out.println("Account is ready");     // Epilogue
    }
}
~~~

The prologue is useful when you need to validate parameters, normalize data, compute arguments for the superclass, or assign a field of the current class before the superclass constructor runs. This can prevent the superclass constructor from calling an overridden method and seeing the subclass field still holding a default value such as `0`, `false`, or `null`.

If a constructor has no explicit `this(...)` or `super(...)` call, Java inserts an implicit `super()` call. Then the prologue is empty and all statements written in the constructor body belong to the epilogue. To perform validation before the superclass constructor, write an explicit constructor invocation after the preparation statements.

## 2. Common Compilation Errors

Statements in the prologue and arguments of the constructor invocation lie in the early construction context. The compiler restricts access to the instance being created to prevent code from reading or exposing an incomplete object.

| Operation in prologue | Result | Reason |
|---|---|---|
| Reading a field of the current instance, even by simple field name | Compilation error | The instance has not yet passed the superclass or delegated constructor call |
| Calling an instance method of the current class | Compilation error | The method could observe or expose incomplete state |
| Using `this` as a value, passing `this` to a function, or printing `this` | Compilation error | This is a way of referencing the instance being created |
| Reading a field or calling a method via `super` | Compilation error | The superclass part of the instance has not been initialized |
| Creating an instance of an inner class that needs the current instance as its enclosing instance | Compilation error | Creating the inner class would use the current instance too early |
| Assigning a field of the current class without an initializer using a simple `=` assignment | Allowed | This is an intentional exception of Flexible Constructor Bodies |
| Assigning a field that already has an initializer in its declaration | Compilation error | The field's initializer runs after the superclass constructor and would overwrite the early assignment |
| Calling a static method or operating on parameters/independent objects | Allowed | Does not require accessing the instance being created |
| Checking conditions and throwing an exception | Allowed | Can reject data before running the superclass constructor |

### Reading a field or calling an instance method too early

The following example is invalid:

~~~java
class Parent {
    Parent(int code) {}
}

class InvalidChild extends Parent {
    private int code;

    InvalidChild(int code) {
        int previous = this.code;   // Compile-time error: reading an instance field
        validate();                 // Compile-time error: calling an instance method
        super(code);
    }

    private void validate() {}
}
~~~

Writing the field name directly does not change the rule:

~~~java
class InvalidChild extends Parent {
    private int code;

    InvalidChild(int value) {
        int previous = code;        // Compile-time error: reading an instance field
        super(value);
    }
}
~~~

The fix is to read fields or call instance methods after `super(...)`. If data must be computed beforehand, base it on parameters, local variables, or a static helper.

### Distinguishing field assignment from field reading

The prologue is allowed to assign an instance field declared by the current class itself, provided that the field **has no initializer in its declaration**. Use a simple assignment; operations like `++` or `+=` need to read the old value and are therefore inappropriate.

This assignment must appear directly in the prologue or constructor invocation expression; do not wrap it inside a lambda or an inner-class declaration located in the early construction context.

~~~java
class SafeChild extends Parent {
    private final int storedCode;   // Blank final field, no initializer

    SafeChild(int code) {
        if (code < 0) {
            throw new IllegalArgumentException("code must be non-negative");
        }
        this.storedCode = code;     // Valid: field assignment only
        super(code);
    }
}
~~~

A field with an initializer cannot be reassigned in the prologue:

~~~java
class InvalidChild extends Parent {
    private int storedCode = 0;

    InvalidChild(int code) {
        this.storedCode = code;     // Compile-time error
        super(code);
    }
}
~~~

The prologue also cannot be used to assign a field inherited from a superclass. The exception applies only to instance fields declared in the class currently under construction.

For `final` fields, the compiler still enforces *definite assignment* rules: a blank final field must be assigned exactly once on every execution path that completes the constructor normally. If the field is assigned only on a branch that can be skipped, or was assigned before a `this(...)` call and then assigned again by the delegated constructor, the program will be rejected at compile time.

### Constructor invocations, conditional branches, and constructor chaining

A constructor has at most one explicit constructor invocation. That call is either `this(...)` to delegate to another constructor in the same class or `super(...)` to call a constructor of the direct superclass. Do not place the invocation inside an `if`, a loop, or call both forms in the same constructor.

~~~java
class InvalidChild extends Parent {
    InvalidChild(int code) {
        if (code < 0) {
            super(-code);           // Invalid: constructor invocation inside a branch
        }
        super(code);                // Invalid: second invocation
    }
}
~~~

A `this(...)` chain that loops back to the original constructor, directly or indirectly, is also a compilation error. When using `this(...)`, the prologue statements run before the delegated constructor begins; the class's field initialization and instance initializers occur only once when the constructor chain successfully reaches the superclass.

A constructor cannot contain a `return` statement. Apart from the restrictions specific to the early construction context, normal rules still apply: the call must select an accessible constructor, arguments must be type-compatible, and any thrown checked exceptions must be caught or declared in `throws`.

### Record and inner class cases

Records have their own constructor rules. A non-canonical constructor must have a `this(...)` delegation call to another constructor in the same record; the delegation chain eventually reaches the canonical constructor. The prologue of a non-canonical constructor can validate or prepare data before this call. Record constructors do not call `super(...)`, and canonical constructors do not use explicit constructor invocations.

For inner classes, do not create an instance of an inner class that requires the instance currently being initialized as its enclosing instance right in the prologue. The early construction context can still access an enclosing class instance if it is a different instance from the one being created.

## 3. Execution Order When a Constructor Fails

Java allocates memory and sets instance fields to default values before running constructors. Allocation does not mean the object is fully initialized. When there is an explicit constructor invocation, initialization proceeds in the following order for each class:

~~~mermaid
flowchart TD
    A["Allocate object; fields receive default values"] --> B["Run prologue"]
    B --> C{"Prologue completes?"}
    C -- "No" --> X["Throw exception; stop constructor"]
    C -- "Yes" --> D["Evaluate arguments and invoke super(...) or this(...)"]
    D --> E{"Invoked constructor completes?"}
    E -- "No" --> Y["Throw exception; stop constructor chain"]
    E -- "Yes, called super(...)" --> F["Run instance field initializers and initializer blocks"]
    E -- "Yes, called this(...)" --> H["Return to epilogue of constructor calling this(...)"]
    F --> G{"Initializers complete?"}
    G -- "No" --> Z["Throw exception; skip remainder"]
    G -- "Yes" --> H
    H --> I{"Epilogue completes?"}
    I -- "Yes" --> J["Constructor completes; new returns reference"]
    I -- "No" --> K["Throw exception; new returns no reference"]
~~~

The table below describes what can still happen after each failure point:

| Exception origin point | What has already run | What is skipped |
|---|---|---|
| Prologue | Prologue statements preceding the throw statement | `super(...)`/`this(...)` call, instance initializers, and epilogue of the current constructor |
| Evaluating qualifier or arguments of constructor invocation | Prologue and qualifier/argument expressions evaluated before the error | Target constructor body; initializers of the current class and epilogue |
| Superclass constructor fails | Subclass prologue and parts of the superclass constructor chain that ran before the error | Subclass instance initializers and epilogue |
| Instance field initializer or instance initializer fails | Superclass constructor completed and initializers preceding the error | Initializers following the error and epilogue |
| Epilogue fails | Superclass constructor and all instance initializers of the current class completed; epilogue statements before the error ran | Remaining epilogue and returning the reference from the `new` expression |

An exception causing a constructor to complete abnormally propagates back up the call chain. Side effects that have already occurred remain: logging, updating counters, writing data to collections, or operating on external resources are not automatically rolled back. If a superclass constructor opened a resource and then threw an exception, the subclass has no chance to run its epilogue to close that resource. Therefore, the superclass constructor must manage the resources it opens itself; operations with long lifecycles should be designed with clear resource-management APIs.

When a `new Child(...)` expression throws an exception, the expression produces no reference value to assign to the target variable. However, this should not be treated as a transaction: a reference can still leak if the superclass constructor calls an overridden method or actively exposes the object under construction externally. Avoid publishing the instance under construction and limit calling overridable methods in constructors.

## 4. Testing Failing Constructors with a Trace

Normally, tests cannot read fields of an object that a `new` expression never returned. Instead, check three types of independently observable evidence:

- An exception of the right type and message is thrown.
- Events before the failure point occurred in the exact expected order.
- Stages after the failure point did not execute.

A small trace can be used in tests to record each stage. The following example uses JUnit Jupiter; failure-control flags serve only to illustrate the test and should be isolated between tests.

### Code under test

~~~java
import java.util.ArrayList;
import java.util.List;

final class ConstructorTrace {
    static final List<String> events = new ArrayList<>();
    static boolean failInSuper;
    static boolean failInInitializer;
    static boolean failInEpilogue;

    static void record(String event) {
        events.add(event);
    }

    static void reset() {
        events.clear();
        failInSuper = false;
        failInInitializer = false;
        failInEpilogue = false;
    }
}

class Parent {
    Parent(int value) {
        ConstructorTrace.record("super");
        if (ConstructorTrace.failInSuper) {
            throw new IllegalStateException("super failed");
        }
    }
}

class Child extends Parent {
    private final int value;

    {
        ConstructorTrace.record("initializer");
        if (ConstructorTrace.failInInitializer) {
            throw new IllegalStateException("initializer failed");
        }
    }

    Child(int value) {
        ConstructorTrace.record("prologue");

        if (value < 0) {
            throw new IllegalArgumentException("negative value");
        }

        this.value = value;
        super(value);

        ConstructorTrace.record("epilogue");
        if (ConstructorTrace.failInEpilogue) {
            throw new IllegalStateException("epilogue failed");
        }
    }

    int value() {
        return value;
    }
}
~~~

In `Child`'s constructor, `value` is a blank final field so it is assigned in the prologue. Calls to `ConstructorTrace.record(...)` are static method calls; they do not access the instance being created. `Child`'s instance initializer runs only after the superclass constructor completes normally.

### Tests for each failure point

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ChildConstructorTest {

    @BeforeEach
    void resetTrace() {
        ConstructorTrace.reset();
    }

    @Test
    void prologueFailureStopsBeforeSuperclass() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> new Child(-1)
        );

        assertEquals("negative value", error.getMessage());
        assertEquals(List.of("prologue"), ConstructorTrace.events);
    }

    @Test
    void superclassFailureSkipsSubclassInitializersAndEpilogue() {
        ConstructorTrace.failInSuper = true;

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> new Child(13)
        );

        assertEquals("super failed", error.getMessage());
        assertEquals(
                List.of("prologue", "super"),
                ConstructorTrace.events
        );
    }

    @Test
    void initializerFailureSkipsEpilogue() {
        ConstructorTrace.failInInitializer = true;

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> new Child(13)
        );

        assertEquals("initializer failed", error.getMessage());
        assertEquals(
                List.of("prologue", "super", "initializer"),
                ConstructorTrace.events
        );
    }

    @Test
    void epilogueFailureOccursAfterInitializers() {
        ConstructorTrace.failInEpilogue = true;

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> new Child(13)
        );

        assertEquals("epilogue failed", error.getMessage());
        assertEquals(
                List.of("prologue", "super", "initializer", "epilogue"),
                ConstructorTrace.events
        );
    }

    @Test
    void successfulConstructionRunsEveryStage() {
        Child child = new Child(7);

        assertEquals(7, child.value());
        assertEquals(
                List.of("prologue", "super", "initializer", "epilogue"),
                ConstructorTrace.events
        );
    }
}
~~~

Expectations in the tests:

| Scenario | Expected trace | Conclusion |
|---|---|---|
| Negative parameter | `prologue` | Validation fails before calling superclass |
| Superclass throws exception | `prologue → super` | Subclass initializers and epilogue do not run |
| Instance initializer throws exception | `prologue → super → initializer` | Subsequent initializers and epilogue do not run |
| Epilogue throws exception | `prologue → super → initializer → epilogue` | Preceding stages have completed |
| Constructor succeeds | `prologue → super → initializer → epilogue` | Instance is returned and fields can be read normally |

The trace is state external to the instance, so it remains readable after the constructor fails. If you need to verify whether a dependency was called or a resource was closed, replace the trace with a corresponding mock, spy, or fake. Do not add getters or `this`-leaking mechanisms just to read fields of a failed-to-initialize object.

## 5. Testing Compilation Errors

Errors caused by the early construction context must be caught at the compile step. Runtime tests cannot prove a piece of code is invalid, because the program failed to produce a class file.

With JDK 25 or later, valid code can be compiled under source level 25:

~~~shell
javac --release 25 -d out src/Parent.java src/Child.java
~~~

To test an intentionally invalid example, place that example separately in its own source file and verify that the compiler returns a non-zero exit code. Do not mix invalid code into the source set used for normal test runs. If using a build tool, set the corresponding source/release in the module's compile configuration and keep compile-fail samples in a separate verification task.

Verification should be divided into two layers:

1. **Compile-time checks:** field reads, instance methods, `this` escape, `super` access, assigning fields that have initializers, assigning blank final fields along invalid control paths, and circular constructor chaining.
2. **Runtime tests:** exceptions in prologue, superclass constructor, instance initializers, and epilogue; order of side effects; dependency and resource state.

Do not assert on the verbatim text of `javac` error messages as a stable contract across JDK releases. Check whether compilation succeeds or fails; inspect diagnostic messages only when targeting a specific compiler.

## 6. Review Checklist

- [ ] Code is compiled with JDK 25 or later and does not enable preview for Flexible Constructor Bodies.
- [ ] The prologue only validates/performs independent computations, calls static helpers, or assigns blank fields of the current class itself.
- [ ] No field reads, instance method calls, `super` member accesses, or `this` exposure occur in the early construction context.
- [ ] Blank final fields are assigned exactly once on every path that completes the constructor normally.
- [ ] Each constructor has at most one `this(...)` or `super(...)` call; `this(...)` chains are non-recursive.
- [ ] Superclass constructors and initializers manage their own side effects/resources if they can throw exceptions.
- [ ] Tests verify exception type, required message, and trace at each failure point.
- [ ] Compile-fail samples are verified separately and are not in the normal test source set.

## References

- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [Flexible Constructor Bodies — Java SE 26 Language Guide](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html)
- [Java Language Specification, §8.8.7 — Constructor Body and §8.8.7.1 — Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html)
- [Java Language Specification, §12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html)
- [Java Language Specification, §16.9 — Definite Assignment, Constructors, and Instance Initializers](https://docs.oracle.com/javase/specs/jls/se26/html/jls-16.html)
