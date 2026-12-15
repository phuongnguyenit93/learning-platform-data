# Exceptions, Side Effects, and Avoiding Exposing the Object Being Initialized

Flexible Constructor Bodies allow writing certain statements before a `super(...)` or `this(...)` call in a constructor. As a result, a constructor can validate parameters, normalize data, and prepare arguments before the superclass constructor or another constructor in the same class runs. However, this early-running code has very strict access rules and can produce side effects before initialization completes.

The execution order must be understood carefully: the prologue runs before the invoked constructor; after the superclass constructor finishes, field initializers and instance initializers of the current class run; finally, the epilogue executes. If any step throws an exception, subsequent steps do not run, but side effects that have already occurred are not automatically rolled back. Furthermore, a superclass constructor can still call an overridden method and indirectly expose the subclass object while it is not yet fully initialized.

## 1. Current Status of Flexible Constructor Bodies

Flexible Constructor Bodies are a Java language feature, not a library API. This feature evolved across versions:

| JDK | JEP | Status |
| --- | --- | --- |
| JDK 22 | JEP 447 — Statements before `super(...)` | First preview. |
| JDK 23 | JEP 482 — Flexible Constructor Bodies | Second preview. |
| JDK 24 | JEP 492 — Flexible Constructor Bodies | Third preview. |
| JDK 25 | JEP 513 — Flexible Constructor Bodies | Official (final). |

As of 25-11-2026, JDK 27 is the latest feature release and JDK 25 is the latest LTS. Flexible Constructor Bodies have been an official feature since JDK 25, so new code should use the final semantics without enabling `--enable-preview`.

JEP 512 — Compact Source Files and Instance Main Methods — also became an official feature in JDK 25, but it is a separate language change for writing concise source programs and `main` entry points. It does not alter the constructor initialization rules in this article. Previews prior to JDK 25 have only historical significance and are not configurations that should be used today.

## 2. Prologue, Constructor Invocation, and Epilogue

With Flexible Constructor Bodies, a constructor body can have three parts:

```java
class Parent {
    Parent(String value) { }
}

class Child extends Parent {
    Child(String input) {
        // Prologue: statements before the constructor invocation.
        String normalized = input == null ? "" : input.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("input is required");
        }

        super(normalized);

        // Epilogue: statements after the constructor invocation.
        System.out.println("Child initialized: " + normalized);
    }
}
```

- **Prologue** consists of statements preceding an explicit `super(...)` or `this(...)` constructor invocation.
- **Constructor invocation** calls a superclass constructor (`super(...)`) or another constructor in the same class (`this(...)`). A constructor has at most one explicit constructor invocation.
- **Epilogue** consists of statements after that constructor invocation.

If a constructor does not write `super(...)` or `this(...)`, Java still inserts an implicit `super()` call. In that case, the prologue is empty and all statements written in the constructor body belong to the epilogue. Therefore, to run validation before the superclass constructor, an explicit constructor invocation must be written.

Both the prologue and the argument expressions of `super(...)` or `this(...)` belong to an *early construction context*. The rules restricting access to the object being initialized apply to both locations.

## 3. What Is Allowed in an Early Construction Context

In the prologue, Java does not yet allow using the current object as a ready instance. This prevents most accidental field accesses or method calls when parts of the object have not been initialized.

Typically, the prologue can:

- Read constructor parameters and already-declared local variables.
- Declare local variables, perform computations, and check conditions.
- Call static methods, read static fields, or use independent objects passed in.
- Throw an exception if parameters are invalid.
- Assign a value to a blank instance field of the current class itself using simple assignment `=` under the exception permitted by Java.

The following operations are invalid in an early construction context:

- Reading fields of the current object, including fields accessed without writing `this`.
- Calling instance methods or creating method references on the current object.
- Using `this` as a value to pass to a method, store in a variable, or register a callback.
- Accessing superclass members through `super`.
- Reading fields or calling instance methods of the superclass by unqualified name; omitting the `super` keyword does not make that operation valid.

Example of expressions invalid before `super(...)`:

```java
class Parent {
    Parent() { }
}

class Child extends Parent {
    int value;

    Child(int input) {
        int current = value;       // Error: reading field of the instance being created.
        setValue(input);           // Error: calling an instance method.
        register(this);            // Error: using this as an argument.
        super();
    }

    void setValue(int value) {
        this.value = value;
    }

    private static void register(Child child) { }
}
```

This rule does not mean every `this` expression is strictly forbidden: Java permits a narrow exception to assign blank instance fields, explained in the next section.

## 4. Assigning Blank Fields Before Calling the Superclass Constructor

An important aspect of Flexible Constructor Bodies is that fields of the current class can be assigned before calling `super(...)`. This assignment must be a simple assignment to a field declared without an initializer. You cannot read the field before assigning it, use `++` or `+=`, or perform update operations that need to read the old value.

Example:

```java
class Parent {
    Parent(String key) {
        System.out.println("Parent key: " + key);
    }
}

class Account extends Parent {
    private final String accountId;

    Account(String rawId) {
        String normalized = normalize(rawId);
        if (normalized.isBlank()) {
            throw new IllegalArgumentException("accountId is blank");
        }

        this.accountId = normalized;
        super(normalized);
    }

    private static String normalize(String value) {
        return value == null ? "" : value.strip();
    }
}
```

`accountId` is a blank `final` field because its declaration has no initializer. The constructor can assign that field before `super(...)`, after validating and normalizing the parameter. This is useful if the superclass constructor calls a method overridden in the subclass and that method needs to read the assigned field.

Restrictions to remember:

| Case | Permitted Before `super(...)`? |
| --- | --- |
| `this.id = normalized;` where `id` is a blank field of the current class | Yes, if definite assignment rules are satisfied. |
| `this.id` to read the field value | No. |
| `this.count++;` or `this.count += 1;` | No; this operation requires reading the old value. |
| Assigning a field with an initializer such as `int count = 1;` | Cannot be reassigned in the prologue. |
| Calling `this.initialize()` | No. |

The ability to assign blank fields cannot be used as arbitrary access to the object being created. Most operations with `this` remain prohibited; only simple assignments to eligible fields are accepted.

If a constructor invokes `this(...)` to delegate to another constructor, blank `final` fields of the class must still be unassigned at the delegating invocation. The delegated constructor is responsible for assigning those `final` fields. Therefore, use the prologue before `this(...)` to validate and prepare arguments; do not apply the pattern of assigning `final` fields before `super(...)` to a constructor delegating with `this(...)`.

## 5. When Can Exceptions Occur?

A constructor can complete abruptly at multiple stages:

1. **Prologue:** parameter validation, data normalization, or static helper calls may throw an exception.
2. **Evaluating constructor invocation arguments:** expressions passed to `super(...)` or `this(...)` may throw an exception before the target constructor is called.
3. **Invoked constructor:** the superclass constructor or another constructor in the same class may throw an exception.
4. **Field initializers and instance initializers:** after the superclass constructor finishes, initializers of the current class may throw an exception.
5. **Epilogue:** statements after the constructor invocation may throw an exception.

If a step completes abruptly, subsequent steps in the initialization process do not run. For example, if the prologue throws an exception, `super(...)` has not been called; if the superclass constructor throws an exception, field initializers, instance initializers, and the subclass epilogue do not execute.

Checked exceptions still follow normal rules: the constructor must catch the exception or declare it in `throws`. Flexible Constructor Bodies do not change Java's exception checking system.

### Example: Checking Before Superclass Initialization

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class ParentNode {
    ParentNode(String path) {
        if (path.isBlank()) {
            throw new IllegalArgumentException("path is blank");
        }
    }
}

class FileNode extends ParentNode {
    private final Path path;

    FileNode(Path input) throws IOException {
        Path checked = input.toRealPath(); // May throw IOException.
        if (!Files.isRegularFile(checked)) {
            throw new IllegalArgumentException("Not a regular file");
        }

        this.path = checked;
        super(checked.toString());
    }
}
```

If `toRealPath()` or the file check fails, the `ParentNode` constructor is not called. This avoids having the superclass initialize based on an invalid path. If the superclass constructor throws an exception, `path` was already assigned in the prologue, yet no object is returned from the `new` expression.

## 6. Initialization Order and Non-Rolled-Back Side Effects

For a constructor calling `super(...)`, the general order is as follows:

```text
new Child(...)
    |
    v
Assign constructor parameters
    |
    v
Prologue of Child
    |
    v
Evaluate arguments and call super(...)
    |
    v
Superclass constructor and upper constructor chain
    |
    v
Field initializers + instance initializer blocks of Child
    |
    v
Epilogue of Child
    |
    v
Object initialization complete
```

If a constructor uses `this(...)`, the invoked constructor carries out the subsequent initialization chain; the calling constructor's epilogue only runs after the delegated constructor completes normally. Instance initializers of the class run only once in the constructor branch that makes the superclass invocation.

An exception at any stage causes the `new` operation to complete abruptly. However, **Java does not automatically undo side effects that have already occurred**. If the prologue increments a static counter, writes logs, sends a request, updates a database, or registers a listener, those external changes persist when the superclass constructor or epilogue throws an exception.

Example:

```java
class ParentJob {
    ParentJob(String id) {
        if (id.startsWith("blocked-")) {
            throw new IllegalStateException("job is blocked");
        }
    }
}

class Job extends ParentJob {
    private static int attempts;
    private final String id;

    Job(String rawId) {
        attempts++; // Side effect occurs before calling ParentJob.
        String checkedId = validate(rawId);
        this.id = checkedId;
        super(checkedId); // May throw an exception.
    }

    private static String validate(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        return value.strip();
    }
}
```

If `ParentJob` throws an exception, `attempts` has still been incremented. If `validate(...)` throws an exception, the counter also does not automatically decrement back to its old value. Therefore, the prologue should favor pure checks and computations; avoid performing hard-to-reverse side effects before knowing the entire initialization process can succeed.

If a resource must be created before calling the superclass constructor, clearly design how to release that resource when a later step fails. Do not assume that a constructor throwing an exception will automatically call a cleanup routine for side effects that already occurred.

## 7. Flexible Constructor Bodies Do Not Automatically Prevent `this-escape`

The early construction context restricts direct use of `this` in the prologue. However, the object can still be exposed indirectly when a superclass constructor calls an overridable instance method. Java uses dynamic dispatch: if the subclass overrides that method, the subclass version can run while the superclass constructor is executing.

This is especially dangerous because at the moment the superclass constructor runs:

- Blank fields assigned in the prologue may already have values.
- Field initializers and instance initializers of the subclass have not yet run.
- The epilogue of the subclass constructor has not yet run.
- Invariants that the subclass constructor intends to establish after `super(...)` may not yet be guaranteed.

Example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

class Base {
    Base() {
        onStart(); // Calls a virtual method in the superclass constructor.
    }

    protected void onStart() { }
}

class Child extends Base {
    private static final List<Child> REGISTRY = new ArrayList<>();

    private final String name;
    private int retryLimit = 3;

    Child(String name) {
        this.name = Objects.requireNonNull(name);
        super();

        if (name.length() > 40) {
            throw new IllegalArgumentException("name is too long");
        }
    }

    @Override
    protected void onStart() {
        REGISTRY.add(this); // Object is published while incomplete.
        System.out.println(name + ", retryLimit=" + retryLimit);
    }
}
```

When `Base()` calls `onStart()`, the JVM dispatches to `Child.onStart()`. `name` was assigned in the prologue, but `retryLimit = 3` is a field initializer and has not yet run; the observed value at this moment is `0`. `this` has also been placed into `REGISTRY` before `Child`'s epilogue finishes. If the length check after `super()` throws an exception, the registry still holds a reference to an incomplete object.

Assigning `name` before `super()` only ensures that specific field has a value. It does not make all field initializers or all subclass invariants ready, nor does it make publishing `this` inside a constructor safe.

## 8. How to Avoid Exposing the Object Being Initialized

### Do Not Call Overridable Methods from Constructors

Superclass constructors should avoid calling instance methods that subclasses can override. If a post-initialization customization step is needed, provide a separate startup method or use a factory to call it after `new` completes.

```java
import java.util.ArrayList;
import java.util.List;

class Base {
    Base() {
        // Only set up Base's internal state.
    }
}

class Child extends Base {
    private static final List<Child> REGISTRY = new ArrayList<>();
    private final String name;

    private Child(String input) {
        String checked = validate(input);
        this.name = checked;
        super();
    }

    private static String validate(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("name is required");
        }
        return input.strip();
    }

    private void start() {
        REGISTRY.add(this); // Publish after constructor completes.
    }

    static Child create(String input) {
        Child child = new Child(input);
        child.start();
        return child;
    }
}
```

The factory calls `start()` after the constructor has completed normally. If validation or the superclass constructor fails, the object has not been registered. The `start()` method still needs its own error contract and cleanup if it performs multiple side effects itself.

### Only Publish `this` After Invariants Are Established

Avoid passing `this` into registries, static fields, listeners, callbacks, executors, or threads during a constructor. If another component holds a reference to the object before the constructor ends, that component can read default state or invoke methods while the object is not ready.

### Use Composition or Pass Prepared Data to the Superclass

If the superclass needs data to initialize, pass the validated values through `super(...)`. If the superclass needs customizable behavior, consider passing an independent collaborator instead of calling an overridden method on the subclass object under construction.

### Use `final` or `private` for Appropriate Helpers

`private static` helpers for validating or normalizing parameters fit the prologue well because they do not need the instance being created. If an instance helper is needed, move that logic to a static helper accepting explicit parameters or an independent object.

## 9. What Flexible Constructor Bodies Do Not Solve

| Misconception | Reality |
| --- | --- |
| Any statement can run before `super()` | Only statements that do not access the instance being created, apart from the specified blank field assignment exception. |
| Assigning a field before `super()` means the object is ready | Subclass field initializers and instance initializers still run after the superclass constructor. |
| If the prologue throws an exception, side effects are undone | Java does not automatically roll back logs, counters, I/O, databases, or external resources. |
| `this` cannot leak because the prologue forbids referencing `this` | A superclass constructor can still call an overridden method and indirectly let the subclass publish the object. |
| An implicit `super()` call still lets preceding statements run first | No. Without an explicit constructor invocation, implicit `super()` runs first and body statements are the epilogue. |
| JEP 513 requires enabling preview | No. The feature has been final since JDK 25 and works without enabling preview. |

## 10. Versions, Compilation, and Related Previews

Source code using Flexible Constructor Bodies can be compiled with JDK 25 or later:

```bash
javac --release 25 -d out src/Child.java
```

`--enable-preview` is not needed. This code can also be compiled with JDK 27 using `--release 25` to keep a Java 25 baseline.

JDK 27 has a separate preview feature, Primitive Types in Patterns, `instanceof`, and `switch` (JEP 532, fifth preview). If another program actually uses that preview syntax, it must be compiled and run on JDK 27 with the corresponding preview flags:

```bash
javac --enable-preview --release 27 -d out src/PreviewExample.java
java --enable-preview -cp out PreviewExample
```

The JEP 532 preview is unrelated to Flexible Constructor Bodies and unnecessary for the examples in this article. Do not enable preview solely to use `super(...)` after prologue statements.

## 11. Safe Constructor Design Workflow

When using Flexible Constructor Bodies, you can review your design in this sequence:

1. **Identify input data:** which parameters need validation or normalization before invoking the superclass constructor?
2. **Keep the prologue small:** prefer validation, computation, and local value creation; minimize I/O and side effects.
3. **Check early construction context:** do not read fields, call instance methods, or pass `this`; only assign blank fields when genuinely needed.
4. **Assess failure points:** if the prologue, `super(...)` arguments, or superclass constructor throws an exception, which side effects have occurred and how must they be handled?
5. **Audit the superclass constructor:** does it call overridable methods, register callbacks, or publish references to the object?
6. **Verify field initializer order:** subclass field initializers and instance initializers only run after the superclass constructor completes.
7. **Publish the object last:** only register listeners, start threads, or expose `this` externally after the constructor completes and object invariants are established.

## 12. Key Takeaways

- Flexible Constructor Bodies allow a prologue before `super(...)` or `this(...)`; the part after the call is the epilogue.
- The prologue and constructor invocation argument expressions belong to the early construction context, where access to the object being created is restricted.
- You can assign blank instance fields of the current class using simple assignment before `super(...)`; you cannot read fields or update them based on old values.
- If no explicit constructor invocation is written, implicit `super()` runs before the statements in the constructor body.
- If the prologue or invoked constructor throws an exception, subsequent initialization steps do not run; side effects already performed do not automatically roll back.
- Subclass field initializers and instance initializers run after the superclass constructor finishes, before the epilogue.
- Assigning a blank field before `super()` can help the superclass constructor observe needed values when calling overrides, but does not make the object complete.
- Do not call overridable methods from constructors and do not publish `this` before object initialization finishes.
- JEP 513 is a final feature as of JDK 25; JEP 512 is also final as of JDK 25 but is a separate feature. `--enable-preview` is not needed for either.

## References

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — official version of the feature in JDK 25.
- [JEP 447: Statements before `super(...)` (Preview)](https://openjdk.org/jeps/447) — first preview in JDK 22.
- [JEP 482: Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482) — second preview in JDK 23.
- [JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) — third preview in JDK 24.
- [Java Language Specification, Java SE 27 — §8.8.7 Constructor Body](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.8.7) — prologue, epilogue, and early construction context.
- [Java Language Specification, Java SE 27 — §12.5 Creation of New Class Instances](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-12.html#jls-12.5) — initialization order and handling when constructors complete abruptly.
- [Flexible Constructor Bodies — Java Language Updates, Release 27](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html) — instance access restrictions, assigning fields before `super(...)`, nested classes, and record constructors.
- [Java Language Changes Summary, Release 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) — confirms JEP 513 and JEP 512 are permanent features from JDK 25, along with JDK 27's preview JEP 532.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — GA date 15-09-2026 and JDK 27 preview features.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — confirms JDK 25 is LTS and JDK 27 is a non-LTS feature release.
- [Java Downloads — Oracle](https://www.oracle.com/java/technologies/downloads/) — confirms JDK 27 is the latest release and JDK 25 is the latest LTS at the time of updating this article.
- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — final feature in JDK 25, independent of Flexible Constructor Bodies.
