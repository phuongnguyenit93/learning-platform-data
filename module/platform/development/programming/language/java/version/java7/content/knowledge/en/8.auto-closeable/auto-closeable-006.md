# Delegating Close of Component Resources with `AutoCloseable`

## 1. Objectives and context

An object can **own multiple component resources**: for example, a data-processing session owning an input stream, a decoder, and a buffer; a client owning a connection and objects opened from that connection; or a session manager opening multiple files, channels, and handles with a shared lifecycle.

If the *composite* object implements `AutoCloseable`, users can write:

~~~java
try (CompositeSession session = openSession()) {
    session.process();
}
~~~

This is an **illustrative snippet**, assuming `CompositeSession` and `openSession()` are application-defined. Upon leaving `try-with-resources`, Java calls **`session.close()`**. However, merely having the composite implement `AutoCloseable` **does not make the JVM inspect fields to close child objects**. The implementation of `CompositeSession.close()` itself must decide **which components are owned**, **the close order**, **how to try closing remaining components when one close fails**, and **how to report errors**.

This lesson focuses on **delegated/composite closing** — a technique still applicable in modern Java. It builds upon `AutoCloseable` and `try-with-resources`, introduced in Java 7.

After this lesson, you will:

1. Distinguish **owned resources** (*owned*) from **borrowed references** (*borrowed*); close resources strictly according to the ownership contract.
2. Write a composite whose `close()` delegates to component resources.
3. Choose **reverse creation/declaration close order** when dependencies exist.
4. Prevent one `close()` throwing an exception from leaving subsequent components **unattempted**.
5. Use `try-with-resources` **right inside `close()`** to get close-all semantics and preserve `suppressed exceptions`.
6. Understand **two levels of suppressed exceptions** when an error from the caller's `try` body coincides with multiple errors during composite closing.
7. Avoid **duplicate closes**, design repeated `close()` behavior where appropriate, and clean up already opened resources if composite creation fails.
8. Compile and run examples on **Java 17+**, while knowing Java 7/Java 9 syntax boundaries.

**Overarching principle:** A composite is responsible for **closing precisely the resources it owns**, striving not to skip components when one cleanup fails, and preserving sufficient error evidence for the caller to decide how to handle it.

## 2. What does `AutoCloseable` guarantee — and what does it not?

Core interface:

~~~java
public interface AutoCloseable {
    void close() throws Exception;
}
~~~

This is a **shortened API signature**, not a standalone runnable Java file. `close()` is called automatically when the object is in the resource declaration of a `try-with-resources` statement.

Key distinctions:

- **Yes:** each `AutoCloseable` object registered in `try-with-resources` will have Java attempt to call `close()` at scope end; closing multiple resources follows clear ordering and exception-recording rules.
- **No:** the JVM does not use reflection to discover every field of a composite and call `close()` on them. Closing components is the responsibility of the composite class itself or the corresponding wrapper contract.
- **No:** a resource implementing `AutoCloseable` does not automatically determine who **owns** it. Caller and composite must agree on closing rights.
- **No:** `AutoCloseable.close()` is not required to be *idempotent* by specification. Calling it twice can have side effects. Implementations are **strongly encouraged** to make repeated closes safe where appropriate, but you cannot assume every library does so.
- **Distinction:** `java.io.Closeable` extends `AutoCloseable`, has `close() throws IOException`, and specifies that closing an already closed resource has no effect. Do not automatically apply `Closeable`'s narrower guarantee to every `AutoCloseable`.
- **On checked exceptions:** the root interface declares `throws Exception`; implementations may declare `throws IOException` or throw no checked exception if the real contract permits. Specific signatures help callers avoid overly broad `catch (Exception)` blocks.
- **When close fails:** `AutoCloseable`'s documentation recommends that implementations attempt to release resources and update closed state **before throwing**, reducing the risk of repeated cleanup. Still, callers must not infer every resource is definitely released when `close()` throws.
- **Discouraged:** declaring `close() throws InterruptedException`, because suppressed errors can interact undesirably with a thread's interrupt status. Follow the specific resource's contract rather than swallowing interrupts to avoid errors.

Official sources: [AutoCloseable, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html) and [Closeable, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Closeable.html).

## 3. Determine ownership before writing `close()`

A composite often holds many fields, but **not every field is a resource owned by the composite**.

| Component | Should composite close it? | Basis |
| --- | --- | --- |
| Resource created **exclusively for the composite** and not used independently outside | Usually **yes** | Composite takes lifecycle responsibility |
| Resource created by caller and **ownership transferred** to composite per API | **Yes**, if contract states clearly | Closing rights transferred to composite |
| Connection/stream passed by caller to be **borrowed briefly** | Usually **no** | Caller continues using it and keeps closing responsibility |
| Wrapper whose `close()` already closes the underlying resource by contract | Close only through one proper ownership path | Avoid closing the same resource twice |
| Field of type `String`, `Path`, or a config value | **No** | Not a closable object |
| A resource **shared** among multiple composites | Requires ownership contract or separate reference management | Do not let each composite arbitrarily close a shared resource |

The contract can be expressed with two different API styles:

~~~java
// Describes two API choices, not a standalone class:
Composite useBorrowed(InputStream borrowed); // Does not take closing rights.
Composite takeOwnership(InputStream owned);  // Takes closing rights.
~~~

Method names are **illustrative**. What matters is that API docs and actual code agree: "Who is allowed to close? When? Can it still be used after closing the composite?"

**Ownership cannot be inferred from a field being `final`.** `final` only prevents reassigning the field reference; it does not say whether the object is owned or borrowed. Likewise, an object having a `close()` method does not mean the composite must always call it.

### 3.1. Rule to avoid *double-close*

If `Composite.close()` already closes `child`, the caller should not declare **both composite and child as two independent resources in the same `try-with-resources`** unless the contract confirms repeated closing is safe and intentional.

Especially with I/O wrappers, many classes **automatically close the underlying resource** inside `close()`. When confirmed by the wrapper's docs, usually register only the **outermost wrapper** in `try-with-resources`, rather than registering the underlying resource again. Conversely, if a wrapper does not own the source and only borrows it, it **must not close the source**.

## 4. Close order: think in terms of dependencies

Suppose `base` is the underlying resource; `dependent` needs `base` still active during finalization/closing. A sensible order is:

~~~text
Create or open:
    base  -> dependent

Use:
    dependent (relies on base)

Close:
    dependent -> base
~~~

This is a **diagram**, not Java syntax. Closing in **reverse creation order** lets the dependent resource finish its work before the underlying resource disappears.

With `try-with-resources`, Java **initializes left to right** and **closes right to left**. If one resource fails to close, Java still tries to close the remaining resources. If a primary exception already exists, close errors are recorded as suppressed; otherwise, the first close error can become primary and subsequent close errors become suppressed.

**Note:** "Close in reverse creation order" is a common choice when resources have dependencies, not a mandatory law for every model. If two resources are independent, order sometimes does not matter; if an API mandates a different close order, follow the API contract. A composite owning resources does not create an automatic close order if `close()` does not implement it.

Source: [JLS §14.20.3 — try-with-resources](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20.3).

## 5. Runnable example: composite delegating close in proper order

Create file `DelegatingCompositeDemo.java`:

~~~java
public class DelegatingCompositeDemo {
    static final class Part implements AutoCloseable {
        private final String name;

        Part(String name) {
            this.name = name;
            System.out.println("open:" + name);
        }

        void use() {
            System.out.println("use:" + name);
        }

        @Override
        public void close() {
            System.out.println("close:" + name);
        }
    }

    static final class Composite implements AutoCloseable {
        private final Part base;
        private final Part dependent;
        private boolean closed;

        Composite(Part base, Part dependent) {
            this.base = base;
            this.dependent = dependent;
        }

        void use() {
            dependent.use();
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            closed = true;

            try (Part first = base; Part second = dependent) {
                // Empty body sufficient: try-with-resources will close the Parts.
            }
        }
    }

    public static void main(String[] args) {
        Composite group = new Composite(
                new Part("base"),
                new Part("dependent"));

        try (group) {
            group.use();
        }

        group.close();
        System.out.println("after");
    }
}
~~~

~~~bash
javac --release 17 DelegatingCompositeDemo.java
java DelegatingCompositeDemo
~~~

Exact stdout:

~~~text
open:base
open:dependent
use:dependent
close:dependent
close:base
after
~~~

**Explanation:**

1. `Composite` holds two fields, assuming the constructor **receives ownership** of them. `Composite.close()` itself implements delegated closing.
2. Inside `close()`, `try (Part first = base; Part second = dependent) { }` registers the two child resources in order `base` then `dependent`. **An empty body is valid**: the purpose is solely for Java to close them per the rules.
3. Due to `try-with-resources` semantics, `dependent` is closed **before** `base`. No need to manually call `second.close(); first.close();` and rewrite suppression logic.
4. `try (group)` in `main` makes Java close the composite once after running `group.use()`.
5. The **second** `group.close()` call prints no extra `close` line because the composite class proactively uses a `closed` flag. This is a **class-designed policy**, not a general guarantee of `AutoCloseable`.
6. The `closed` flag is set before the child close calls. If closing throws an error, subsequent calls do not repeat potentially side-effecting operations. This indicates **closing started/attempted**, not a guarantee that every resource closed successfully.

**On versions:** Declaring resources in the header like `try (Part first = ...; Part second = ...)` dates from Java 7; specifically, **referencing an existing variable** `try (group)` was added in **Java 9**. This example compiles on Java 17; if targeting Java 7/8 source level, write `try (Composite group = new Composite(...)) { ... }` and organize lifecycles accordingly.

**On multithreading:** the `boolean closed` flag above only illustrates a policy for sequential usage. If multiple threads can call `close()` concurrently, you need synchronization/atomic state policies to avoid races; `AutoCloseable` does not create thread-safety automatically.

## 6. The wrong way: stopping mid-way and skipping remaining resources

A naive implementation is very common:

~~~java
@Override
public void close() throws IOException {
    first.close();
    second.close();
}
~~~

This is an **illustrative snippet inside a class**, assuming both fields have `close() throws IOException`. If `first.close()` throws an exception, `second.close()` **does not run**. In production environments, this can leak handles, sockets, or unreleased state.

Full reproducible program, file `NaiveCloseDemo.java`:

~~~java
import java.io.IOException;

public class NaiveCloseDemo {
    static final class Part implements AutoCloseable {
        final String name;
        final boolean fail;
        boolean closed;

        Part(String name, boolean fail) {
            this.name = name;
            this.fail = fail;
        }

        @Override
        public void close() throws IOException {
            closed = true;
            System.out.println("close:" + name);
            if (fail) {
                throw new IOException("fail:" + name);
            }
        }
    }

    static final class BadBundle implements AutoCloseable {
        final Part first = new Part("first", true);
        final Part second = new Part("second", false);

        @Override
        public void close() throws IOException {
            first.close();
            second.close();
        }
    }

    public static void main(String[] args) {
        BadBundle bundle = new BadBundle();

        try (bundle) {
            System.out.println("use");
        } catch (IOException ex) {
            System.out.println("caught:" + ex.getMessage());
        }

        System.out.println("secondClosed:" + bundle.second.closed);
    }
}
~~~

~~~bash
javac --release 17 NaiveCloseDemo.java
java NaiveCloseDemo
~~~

Exact stdout:

~~~text
use
close:first
caught:fail:first
secondClosed:false
~~~

**Why?** `BadBundle.close()` is just an ordinary method; it does not automatically have "attempt to close all fields". `first.close()` throwing `IOException` makes the method complete abruptly. Java only knows it must call `BadBundle.close()`; it **does not know** to proceed with calling `second.close()`.

The `closed` flag in the program only illustrates **having called** `close()` on a component, not proof that a real OS resource was successfully released.

**Do not fix by swallowing exceptions:**

~~~java
try {
    first.close();
} catch (IOException ignored) {
    // Wrong if there is no recording/propagation policy.
}
second.close();
~~~

This is a risky illustrative snippet, not a recommended implementation. It may allow the second call to happen, yet **loses error information** from the first resource. You need a mechanism that records both the first error and subsequent ones.

## 7. The right way for owned resources: use `try-with-resources` inside `close()`

If a composite has a group of successfully initialized `AutoCloseable` children, the clearest way to **delegate closing multiple children and preserve exceptions** is to use a `try-with-resources` statement inside `close()` itself.

Pattern:

~~~java
@Override
public void close() throws IOException {
    try (Part firstResource = first;
         Part secondResource = second) {
        // Empty body; merely borrows local names for Java to perform cleanup.
    }
}
~~~

This is an **illustrative snippet inside a class**, with `Part.close() throws IOException`. Key points:

- `firstResource` and `secondResource` are simply **resource variables referencing the existing child objects**, creating no copies and not reopening children.
- Because these are **new resource declarations with initializers**, this syntax works since **Java 7**.
- Java closes `secondResource` first, then `firstResource`, even when one close throws an exception.
- If both fail to close, the first failing close becomes primary; the later close becomes suppressed.
- In a real composite, coordinate a single-close policy, owned components, and avoiding duplicate closes on the caller side.

### 7.1. Program example when two children both fail to close

Create file `RobustCloseDemo.java`:

~~~java
import java.io.IOException;

public class RobustCloseDemo {
    static final class Part implements AutoCloseable {
        final String name;

        Part(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            System.out.println("close:" + name);
            throw new IOException("fail:" + name);
        }
    }

    static final class Bundle implements AutoCloseable {
        final Part first = new Part("first");
        final Part second = new Part("second");
        boolean closed;

        @Override
        public void close() throws IOException {
            if (closed) {
                return;
            }
            closed = true;
            try (Part one = first; Part two = second) {
            }
        }
    }

    public static void main(String[] args) throws IOException {
        Bundle bundle = new Bundle();

        try (bundle) {
            System.out.println("use");
        } catch (IOException ex) {
            System.out.println("primary:" + ex.getMessage());
            for (Throwable other : ex.getSuppressed()) {
                System.out.println("suppressed:" + other.getMessage());
            }
        }

        bundle.close();
        System.out.println("repeat:ok");
    }
}
~~~

~~~bash
javac --release 17 RobustCloseDemo.java
java RobustCloseDemo
~~~

Exact stdout:

~~~text
use
close:second
close:first
primary:fail:second
suppressed:fail:first
repeat:ok
~~~

**Key learning points:**

1. Both `second.close()` and `first.close()` are **called**, despite the failure in the second resource.
2. Order is **second → first**, per resource syntax in the header.
3. Because the inner `try` body inside `close()` is empty and fails nothing, the exception from `second.close()` is **primary** for the delegated close; `first.close()` becomes **suppressed** on that primary.
4. The caller reads suppressed exceptions via `ex.getSuppressed()` so the remaining error is not lost.
5. The second `bundle.close()` call does not re-execute child closes because of `Bundle`'s own `closed` flag.
6. The line `repeat:ok` only shows **no error was thrown on the second close** per the sample's code policy; it **does not prove the first close succeeded**, because both children threw `IOException`.

**Why not write manual `try/finally` yourself?** You can write equivalent logic manually, but properly combining exceptions requires accounting for body/initialization failures and multiple close failures. The `try-with-resources` syntax already has language contracts for those cases; using it inside `close()` is both shorter and less error-prone.

## 8. Two levels of suppressed exceptions: caller error and composite error

An important scenario with delegated closing: **the caller's `try` body fails** and **multiple child resources of the composite also fail to close**.

When the composite closes components via `try-with-resources` inside `close()`, the inner close can produce **a primary exception for the `composite.close()` operation** and attach other close errors to it. Then, because the **outer `try` body** already had an error, the entire exception thrown by `composite.close()` gets **suppressed onto the outer body's error**.

Thus, the suppressed list can be **nested**:

~~~text
IllegalArgumentException("work")          <- caller's primary
└── suppressed[0]: IOException("close:second") <- composite.close()'s primary
    └── suppressed[0]: IOException("close:first") <- subsequent child error
~~~

This is a **diagram**, not Java source. Do not assume both child close errors will sit directly at the same level inside `outer.getSuppressed()`.

### 8.1. Runnable example

Create file `NestedSuppressedDemo.java`:

~~~java
import java.io.IOException;

public class NestedSuppressedDemo {
    static final class Part implements AutoCloseable {
        final String name;

        Part(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            System.out.println("close:" + name);
            throw new IOException("close:" + name);
        }
    }

    static final class Bundle implements AutoCloseable {
        final Part first = new Part("first");
        final Part second = new Part("second");

        @Override
        public void close() throws IOException {
            try (Part one = first; Part two = second) {
            }
        }
    }

    public static void main(String[] args) {
        try (Bundle bundle = new Bundle()) {
            throw new IllegalArgumentException("work");
        } catch (Exception ex) {
            System.out.println("primary:" + ex.getMessage());
            System.out.println("outerSuppressed:" + ex.getSuppressed().length);

            Throwable closeError = ex.getSuppressed()[0];
            System.out.println("closePrimary:" + closeError.getMessage());
            System.out.println(
                    "innerSuppressed:" +
                    closeError.getSuppressed()[0].getMessage());
        }
    }
}
~~~

~~~bash
javac --release 17 NestedSuppressedDemo.java
java NestedSuppressedDemo
~~~

Exact stdout:

~~~text
close:second
close:first
primary:work
outerSuppressed:1
closePrimary:close:second
innerSuppressed:close:first
~~~

Analysis:

- At the outer level, `IllegalArgumentException("work")` from the `try` body is primary.
- Inside `Bundle.close()`, `second.close()` throws an error and then `first.close()` throws an error; the inner close produces `IOException("close:second")` as primary of **the composite close**, with suppressed `IOException("close:first")`.
- When `Bundle.close()` throws that exception outward, the caller's `try-with-resources` **attaches that exception** to the primary `IllegalArgumentException("work")`.
- `outer.getSuppressed().length` equals **1**, not 2. To see the `first` close error, inspect `outer.getSuppressed()[0].getSuppressed()`.

The example accesses `getSuppressed()[0]` because it knows for certain the program generates those errors. In real data-processing programs, **check array length before indexing**, because not every case has suppressed exceptions.

**Logging tip:** When passing the root `Throwable` to a logger whose formatter supports it, verify that stack traces, causes, and nested suppressed levels are all preserved. Logging only `getMessage()` can lose the entire cleanup history.

## 9. Borrowed resources: do not delegate closing on behalf of the caller

Create file `OwnershipDemo.java`:

~~~java
public class OwnershipDemo {
    static final class Part implements AutoCloseable {
        final String name;
        boolean closed;

        Part(String name) {
            this.name = name;
        }

        @Override
        public void close() {
            closed = true;
            System.out.println("close:" + name);
        }
    }

    static final class Bundle implements AutoCloseable {
        final Part borrowed;
        final Part owned;

        Bundle(Part borrowed, Part owned) {
            this.borrowed = borrowed;
            this.owned = owned;
        }

        @Override
        public void close() {
            owned.close();
        }
    }

    public static void main(String[] args) {
        try (Part external = new Part("external")) {
            try (Bundle bundle =
                    new Bundle(external, new Part("owned"))) {
                System.out.println("use");
            }
            System.out.println("externalOpen:" + !external.closed);
        }
    }
}
~~~

~~~bash
javac --release 17 OwnershipDemo.java
java OwnershipDemo
~~~

Exact stdout:

~~~text
use
close:owned
externalOpen:true
close:external
~~~

Notice the two lifecycles:

1. `external` is opened by the **caller** and placed in the outer `try-with-resources`.
2. `Bundle` only **borrows** `external`, while **owning** its own `owned` resource.
3. When `Bundle.close()` runs, it closes only `owned`. `external` is still open when `externalOpen:true` is printed.
4. Only upon leaving the outer `try-with-resources` does the caller close `external`.

**This is an illustrative assumed contract:** not every constructor taking an `AutoCloseable` borrows the reference. In production code, API documentation must state whether ownership is transferred. If the composite takes ownership of `external`, it must close `external` and the caller **must not continue assuming it has permission to use/close** that resource.

**With shared resources:** avoid a "every consumer closes when done" approach if other consumers still need it. A higher-level owner can manage the shared lifecycle; reference-counting/pooling mechanisms must follow the library's contract, not be inferred from `AutoCloseable`.

## 10. Double-close pitfall when both wrapper and child are registered in `try`

Create file `DoubleClosePitfallDemo.java`:

~~~java
public class DoubleClosePitfallDemo {
    static final class Part implements AutoCloseable {
        int calls;

        @Override
        public void close() {
            calls++;
            System.out.println("partClose:" + calls);
        }
    }

    static final class Wrapper implements AutoCloseable {
        final Part child;

        Wrapper(Part child) {
            this.child = child;
        }

        @Override
        public void close() {
            child.close();
        }
    }

    public static void main(String[] args) {
        try (Part part = new Part();
             Wrapper wrapper = new Wrapper(part)) {
            System.out.println("work");
        }
    }
}
~~~

~~~bash
javac --release 17 DoubleClosePitfallDemo.java
java DoubleClosePitfallDemo
~~~

Exact stdout:

~~~text
work
partClose:1
partClose:2
~~~

**Why was child closed twice?**

- Java registers **two resources** in the `try` header: `part` and `wrapper`.
- When exiting `try`, Java closes **wrapper first**. `Wrapper.close()` itself calls `part.close()`: call **1**.
- Then Java proceeds to close the independently registered `part` resource: call **2**.

This example **intentionally illustrates an ownership design mistake**. Because `AutoCloseable.close()` is **not required to be idempotent**, you cannot assume the second call is harmless for custom or third-party library resources.

**Fix:** If `wrapper` **owns and closes** `part`, register only `wrapper` as the outer scope's resource, for example:

~~~java
try (Wrapper wrapper = new Wrapper(new Part())) {
    System.out.println("work");
}
~~~

This snippet runs when placed in `main` of the sample class above, though it is **not a standalone file**. It assumes `Wrapper.close()` closes the child and ownership has transferred to the wrapper. If the wrapper **only borrows** the child, fix the wrapper's contract so it does not close the child, rather than abandoning child lifecycle management.

**Do not rely solely on idempotence to patch broken ownership.** Even if `Closeable.close()` has repeated-close rules, closing a resource prematurely can still cause errors for other active consumers.

## 11. Composite initialization failure: clean up opened parts before transferring ownership

Risk arises **even before the composite is successfully created**. Suppose a factory intends to create two components and return a `Bundle`. It opened the first resource, but opening the second resource fails. No `Bundle` has been returned for the caller to put in `try-with-resources`, so **the factory must clean up the previously opened resource**.

Program `FactoryFailureDemo.java`:

~~~java
import java.io.IOException;

public class FactoryFailureDemo {
    static final class Part implements AutoCloseable {
        final String name;

        Part(String name) {
            this.name = name;
            System.out.println("open:" + name);
        }

        @Override
        public void close() throws IOException {
            System.out.println("close:" + name);
            throw new IOException("close-failed:" + name);
        }
    }

    static final class Bundle implements AutoCloseable {
        final Part first;
        final Part second;

        Bundle(Part first, Part second) {
            this.first = first;
            this.second = second;
        }

        @Override
        public void close() throws IOException {
            try (Part one = first; Part two = second) {
            }
        }
    }

    static Part openSecond() throws IOException {
        System.out.println("open:second-attempt");
        throw new IOException("open-failed:second");
    }

    static Bundle create() throws IOException {
        Part first = new Part("first");

        try {
            Part second = openSecond();
            return new Bundle(first, second);
        } catch (IOException ex) {
            try {
                first.close();
            } catch (IOException cleanup) {
                ex.addSuppressed(cleanup);
            }
            throw ex;
        }
    }

    public static void main(String[] args) {
        try (Bundle bundle = create()) {
            System.out.println("work");
        } catch (IOException ex) {
            System.out.println("primary:" + ex.getMessage());
            for (Throwable other : ex.getSuppressed()) {
                System.out.println("suppressed:" + other.getMessage());
            }
        }
    }
}
~~~

~~~bash
javac --release 17 FactoryFailureDemo.java
java FactoryFailureDemo
~~~

Exact stdout:

~~~text
open:first
open:second-attempt
close:first
primary:open-failed:second
suppressed:close-failed:first
~~~

Explanation:

- `create()` creates resource `first` successfully, then `openSecond()` throws `IOException`.
- Because the factory has not returned `Bundle`, **`try (Bundle bundle = create())` on the caller side has no successfully initialized Bundle to close**.
- The factory itself calls `first.close()` in its initialization-error branch. That call also fails, so the factory preserves the second open exception as **primary**, using `ex.addSuppressed(cleanup)` so the error from cleaning up the first resource is not lost.
- `System.out.println("work")` does not run because the caller's resource initializer failed.
- The caller can inspect both the open failure and cleanup failure without guessing from stdout.

**Important limitation of the sample program:** the `catch (IOException)` branch only manages the checked `IOException` failure path produced by this factory. A real factory must define contracts for **other error paths**, including `RuntimeException`/constructor errors/ownership transfer steps, and ensure corresponding cleanup. Do not copy this pattern and assume every `Throwable` is handled. When initialization is complex, organize *ownership transfer* clearly: transfer rights to the composite only after required parts open successfully.

Another pitfall to avoid: placing `first` in a factory's `try-with-resources` and **returning `Bundle` holding `first`** from inside that scope. When the factory executes `return`, `first` gets closed before the caller can even use `Bundle`. For ownership transfer to succeed, the resource must **remain alive** after the factory returns; only clean up untransferred resources when creation fails.

## 12. Delegating with a dynamic number of resources

With a few fixed fields, using `try-with-resources` inside `close()` as in Section 7 is simplest. With a group whose resource count varies at runtime, the typical structure is a list/stack holding **owned resources** in the order added.

### 12.1. Decisions to settle before writing the loop

1. **Who registers resources?** Only resources whose ownership was transferred to the composite should be added to the group to close.
2. **Close order?** If resources open in order `A, B, C` and later resources may depend on earlier ones, close in `C, B, A`.
3. **When one `close()` fails?** Do not let the first exception cost the remaining resources their chance to close.
4. **How to preserve errors?** Keep the first close error as primary, adding subsequent close errors as suppressed (or use an aggregate exception with a well-designed contract).
5. **Which exception types to accept?** `AutoCloseable.close()` can throw `Exception`, and unchecked exceptions/`Error`s can also occur. General helpers must follow clear handling/propagation policies; do not catch and swallow `Throwable` indiscriminately.
6. **Can there be duplicate resource identity?** If the same object is registered twice, the reverse loop may call `close()` twice on the same object. Hold ownership once or check duplicates when needed.
7. **Are multiple threads operating concurrently?** Synchronize registration, usage, and closing per the composite's contract, preventing adding resources once the composite enters closing/closed state.

### 12.2. Logic sketch and limitations

~~~text
close():
    start only once, accept no more new resource registrations
    firstError = none

    iterate owned resources in reverse order:
        attempt calling resource.close()
        if error and firstError is none:
            record current error as firstError
        if error and firstError already exists:
            add current error to appropriate suppressed list

    after attempting to close all:
        if firstError exists, propagate per contract
~~~

This is **pseudocode**, not runnable Java. It expresses the idea of aggregating errors, **not** a complete implementation for every `Throwable` kind, thread interruption policy, or resource state. If you truly need to close a large dynamic set of resources, write a dedicated function/class tested across all failure paths; whenever expressible via nested resources or static `try-with-resources` scopes, prefer language constructs to reduce risk.

**Do not put a `List<AutoCloseable>` into `try (...)` expecting the JVM to close every element automatically.** `List` itself does not implement `AutoCloseable`, and Java only closes resources declared in the header, never collection contents automatically.

### 12.3. When to avoid creating a composite

If code merely needs two resources in the same scope without needing a standalone object, declare them directly in the same `try-with-resources`:

~~~java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target)) {
    in.transferTo(out);
}
~~~

This is an **illustrative Java 17+ snippet inside a method**, with `source`/`target` of type `Path` and appropriate imports. `InputStream.transferTo` is a Java 9+ API. Java closes `out` then `in` and preserves suppressed exceptions per the JLS — **no composite needed just as a middleman**.

Choose a composite when you genuinely want **a lifecycle management unit** with its own API, coordination logic, or ownership transfer across a module boundary. Do not add abstractions merely because you can implement `AutoCloseable`.

## 13. Additional rules when designing `close()` for composites

### 13.1. Idempotence is an implementation policy

The `AutoCloseable` API **does not require** `close()` to be idempotent; for custom composites, consider state flags/synchronization to avoid repeated child closes. However, `closed=true` does not automatically solve everything:

- If set **after** the `close()` calls and a child throws an exception, the next call may try closing a partially closed child again.
- If set **before**, subsequent calls do not repeat, yet it does not mean every child released successfully either.
- With multiple threads, an ordinary `boolean` is insufficient to ensure closing once and without concurrent execution.
- Some resources require special retry/recovery policies; do not decide to retry arbitrarily when the API forbids it.

Distinguish the state **"closing started / close attempted"** from **"all closed successfully"**. Two states may be needed if the class truly must expose availability after errors.

### 13.2. Preserve the exception tree properly, do not flatten arbitrarily

While a composite closes children, a child's exception may already carry its own cause and suppressed exceptions. If closing the composite fails when the caller already had a primary, the entire **error cluster** can sit inside one outer suppressed exception, as in `NestedSuppressedDemo`.

- Do not just take `getSuppressed()[0]` and conclude there was only one cleanup error.
- Do not log only exception messages while dropping stack traces.
- Do not convert every suppressed exception into a cause, because cause represents a different causal relationship.
- Do not assume suppression is enabled on every exception: a `Throwable` can be constructed with suppression disabled.
- When traversing custom error trees, guard against cyclic references/reused exceptions; use a reliable logging framework or identity-tracking traversal.

### 13.3. Resource types and `throws` signatures

Example:

~~~java
@Override
public void close() throws IOException {
    try (InputStream inputToClose = input;
         OutputStream outputToClose = output) {
    }
}
~~~

This is an **illustrative method snippet** inside a class with two fields `input`/`output`; they must be resources owned by the composite. Because `InputStream.close()` and `OutputStream.close()` have an `IOException` contract, `close() throws IOException` is a fitting choice.

If all children are declared under the general `AutoCloseable` type, the compiler may require handling/declaring `Exception` due to `AutoCloseable.close()`'s signature. Prefer keeping **concrete types** or a domain interface with narrow checked exceptions when appropriate. Do not mechanically suppress every exception just to make code compile.

### 13.4. Work that must complete before closing

For resources with **flush/commit/rollback** behavior during or before `close()`, read each API's contract. Do not assert that every `close()` call equals a commit or guarantees data persistence. For instance, a transaction may have to `commit()` explicitly; on failure it needs rollback per contract, while closing a connection does not automatically guarantee commit. Closing a composite should **clean up resources**, whereas confirming business success must be designed separately where needed.

With stream wrappers, one class may own and close the underlying stream while another only borrows it. Read the JavaDoc of the specific wrapper in use; do not assume all `AutoCloseable` implementations share the same semantics.

## 14. Quick checklist when reviewing pull requests

| Question | Healthy sign | Needs fixing |
| --- | --- | --- |
| Who owns the children? | Constructor/factory contract clearly documents ownership | Guessing you must close just by seeing a field |
| What does the caller close? | Only registers resources at the proper owner boundary | Caller registers both child and a wrapper that owns the child |
| In what order are children closed? | Clear order matching dependencies | Closing base before dependent even though dependent needs base during close |
| One child `close()` fails? | Remaining children are still **attempted to close** | Simple sequential closes aborted by the first exception |
| Is error info lost? | Primary, suppressed, and cause are preserved | Swallowing errors in `catch (Exception ignored)` |
| Caller body fails? | Outer/inner suppressed tree is understood | Only checking `outer.getSuppressed().length` and missing inner levels |
| Factory fails mid-open? | Cleanup exists for opened resources whose ownership wasn't transferred | Composite wasn't returned so resources leak |
| Calling `close()` twice? | Clear contract, avoiding unexpected side effects | Assuming every `AutoCloseable` is idempotent |
| Used after closing? | API protects closed state if needed | Still allows operations on closed children |
| Race with closing on another thread? | Resource lifecycle/registration synchronized by design | Treating `boolean closed` as thread-safe by default |
| Too many dynamic resources? | Tested reverse-order and error-aggregation strategy | Expecting `List<AutoCloseable>` to auto-close its contents |
| Appropriate `throws` type? | Uses sufficiently specific exceptions, hiding no bugs | Always `catch (Exception)` and ignoring to please the compiler |

## 15. Self-check questions

**1.** If a class `Bundle implements AutoCloseable` holds two fields of type `AutoCloseable`, does Java automatically call `close()` on both fields when closing `Bundle`?  
**Answer:** No. Java only calls `Bundle.close()`; `Bundle`'s implementation must delegate closing the children it owns.

**2.** Resource `base` is opened first and `dependent` needs `base` during closing. What should the close order be?  
**Answer:** Normally close `dependent` first, then `base`. A `try-with-resources` registering `base` before `dependent` automatically closes in reverse order.

**3.** Why does `first.close(); second.close();` easily cause leaks?  
**Answer:** If `first.close()` throws an exception, `second.close()` is not called, unless another cleanup/error-aggregation mechanism is used.

**4.** Can you use `try (Part a = first; Part b = second) { }` right inside `Composite.close()`?  
**Answer:** Yes, if the variables are valid resources and the composite owns them. Java will attempt to close `b` then `a`, preserving errors per `try-with-resources` semantics.

**5.** Can `try (existingBundle)` be used when the target source level is Java 7?  
**Answer:** No. Using an already existing resource variable directly in `try (...)` is a Java 9+ feature. The declaration-with-initializer form `try (Bundle bundle = create())` dates from Java 7.

**6.** The caller passes a shared resource into a composite, only lending it. May the composite close it when finished?  
**Answer:** No, if the contract is borrowed. The real owner must manage its lifecycle; the composite closes only resources it owns.

**7.** In `try (Part child = ...; Wrapper wrapper = new Wrapper(child))`, if `wrapper.close()` also closes `child`, what can happen?  
**Answer:** `child` may have `close()` called twice: once by `wrapper`, and once by `try-with-resources`. Not safe by default for arbitrary `AutoCloseable`s.

**8.** Both an error from the caller's `try` body and two child-close errors from the composite occur. Must both child errors sit directly inside `callerException.getSuppressed()`?  
**Answer:** No. The composite may produce one close exception as primary with one inner suppressed exception; that entire composite close exception is suppressed onto the caller's body error. You must inspect multiple levels.

**9.** A factory opens child A successfully, fails opening child B before returning the composite. The caller used `try (Bundle bundle = factory())`; does the JVM automatically know to close A?  
**Answer:** No, if A was not managed by the corresponding resource header and no `Bundle` was returned. The factory must clean up opened resources whose ownership has not been transferred.

**10.** Why should setting `closed=true` before delegating close be considered?  
**Answer:** To prevent a subsequent close call from accidentally repeating operations on resources already attempted to close when a child close throws an exception. Still, this flag guarantees neither that all children closed successfully nor thread-safety.

**11.** How does using `Closeable` differ from `AutoCloseable` regarding idempotence and exception types?  
**Answer:** `Closeable.close()` declares `IOException` and requires closing an already closed resource to have no effect; `AutoCloseable.close()` has the broader signature `throws Exception` and does not mandate idempotence.

**12.** Should you create a composite when you merely need to open two files in one short scope?  
**Answer:** Not necessary. If you do not need an independent lifecycle unit, placing both resources directly in `try-with-resources` is simpler and already includes Java's closing/error-preservation mechanism.

## 16. Official sources currently applicable

- [Java SE 26 — `AutoCloseable` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract, exceptions, advice on closed state, idempotence, and `InterruptedException` note.
- [Java SE 26 — `Closeable` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Closeable.html): idempotence requirement and `throws IOException` signature of `Closeable.close()`.
- [Java SE 26 JLS §14.20.3 — try-with-resources](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20.3): left-to-right opening, right-to-left closing, handling initializer failures, and exceptions thrown during close.
- [Java SE 26 JLS §14.20.3.1 — Basic try-with-resources](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20.3.1): exact rules for primary and suppressed exceptions in nested resource scopes.
- [Java SE 26 API — `Throwable.getSuppressed()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html#getSuppressed()): reading preserved errors, which may span multiple levels when composites close.
- [Java SE 26 API — `Throwable.addSuppressed(Throwable)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html#addSuppressed(java.lang.Throwable)): adding cleanup errors in factories or manually implemented closing classes.
- [Java SE 7 JLS §14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se7/html/jls-14.html#jls-14.20.3): confirming the foundational semantics of resource closing since Java 7.
- [JEP 213 — Milling Project Coin](https://openjdk.org/jeps/213): source on the `try (existingVariable)` enhancement since Java 9, distinct from Java 7 resource declarations.
- [Java SE 26 API — `InputStream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html): example API used with `try-with-resources`; to know whether a wrapper closes the underlying stream, read the concrete class contract.

**Remember:** *Delegated closing* does not mean "call `close()` on every field". Close **precisely the resources under your ownership**, in **dependency-appropriate order**, **keep trying to close remaining children even if one fails**, and **preserve errors via suppressed exceptions**. In modern Java, for a fixed group of resources, a `try-with-resources` inside `Composite.close()` is usually the most concise and safest tool to implement those rules.
