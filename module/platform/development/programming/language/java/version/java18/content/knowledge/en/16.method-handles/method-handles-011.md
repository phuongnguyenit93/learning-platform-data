# Discarding Return Values or Using var: Verifying WrongMethodTypeException at the Call Site

## 1. Why Does an Error Occur Even When Passed Arguments Are Correct?

A `MethodHandle` is a very specifically typed execution reference. Its actual type is described by a `MethodType` comprising **all parameter types and the return type**. When calling `invokeExact`, the JVM requires the **call-site** type (encoded by javac as a symbolic method descriptor) to match `handle.type()` identically.

An easily overlooked point: **the return type is also part of the signature that must match**. Discarding the result, or writing `var` instead of an explicit cast, can cause javac to emit a different descriptor—even when the method name and argument types are completely right.

Core scenario:

```java
MethodHandle add = MethodHandles.lookup().findStatic(
        Example.class,
        "add",
        MethodType.methodType(int.class, int.class, int.class));

// Target actually has type (int, int)int.
int ok = (int) add.invokeExact(2, 3); // Matches, returns 5.

add.invokeExact(2, 3);              // Wrong: call site demands (int,int)void.
var value = add.invokeExact(2, 3);   // Wrong: call site demands (int,int)Object.
```

The latter two lines **still compile**, yet throw `WrongMethodTypeException` at runtime. This does not mean `var` is buggy or the JVM is broken; it is the contract of signature-polymorphic APIs. To fix properly:

```java
var value = (int) add.invokeExact(2, 3); // var infers int from the cast expression.
```

This lesson belongs to the `MethodHandle` track in the Java 18 curriculum, yet focuses entirely on rules that remain true on modern JDKs. `MethodHandle.invokeExact`, `invoke`, `MethodType`, and `asType` are all supported public APIs.

**After studying this lesson, you should be able to prove:**

- Why a standalone `invokeExact(...)` statement carries a `void` return descriptor.
- Why `var result = handle.invokeExact(...)` infers `Object`, **not** the target's return type.
- Why `(int) handle.invokeExact(...)` or `(String) handle.invokeExact(...)` governs the descriptor at the **call site**, rather than being merely a post-call cast.
- How to distinguish `invokeExact` from `invoke` and how to create explicit adapters with `asType`.
- How to use counters to prove the target never ran when `WrongMethodTypeException` is thrown before execution.
- How to inspect descriptors via `javap -c -p` without needing internal JVM APIs.

## 2. Handle Type vs. What javac Emits at the Call Site

Suppose we have:

```java
static int add(int left, int right) {
    return left + right;
}

MethodHandle handle = MethodHandles.lookup().findStatic(
        Example.class,
        "add",
        MethodType.methodType(int.class, int.class, int.class)
);
```

`handle.type()` reports:

```text
(int,int)int
```

This is the **handle's type**. Yet every `handle.invokeExact(...)` written in source creates **its own call site**. The Java compiler records in bytecode the type of each argument and the result type requested by the invocation expression.

| Java Expression | Call-Site Return Type | Symbolic Descriptor | Against `(int,int)int` Handle |
| --- | --- | --- | --- |
| `(int) handle.invokeExact(2, 3)` | `int` | `(II)I` | Matches, runs |
| `handle.invokeExact(2, 3);` | `void` | `(II)V` | `WrongMethodTypeException` |
| `var x = handle.invokeExact(2, 3);` | `Object` | `(II)Ljava/lang/Object;` | `WrongMethodTypeException` |
| `Object x = handle.invokeExact(2, 3);` | `Object` | `(II)Ljava/lang/Object;` | `WrongMethodTypeException` |
| `var x = (int) handle.invokeExact(2, 3);` | `int` | `(II)I` | Matches, `x` has type `int` |
| `Object x = (Integer) handle.invokeExact(2, 3);` | `Integer` | `(II)Ljava/lang/Integer;` | Mismatches `int`-returning handle |
| `handle.invoke(2, 3);` | `void` | `(II)V` | `invoke` can adapt to discard result |
| `var x = handle.invoke(2, 3);` | `Object` | `(II)Ljava/lang/Object;` | `invoke` can box `int` result into `Integer` |

**Reading descriptors:** `I` means `int`, `V` means `void`; `Ljava/lang/Object;` means reference `java.lang.Object`. In bytecode, the descriptor lists parameter types followed by return type. For example `(II)I` means taking two `int`s and returning one `int`.

Note the `(Integer) handle.invokeExact(...)` row: casting to `Integer` does not perform boxing in `invokeExact`. It directly requests a call site returning `Integer`, which fails to match a handle returning primitive `int`.

### 2.1. Why is discarding the result unlike an ordinary Java method call?

With a normal Java method returning `int`, writing `add(2, 3);` is valid: the method runs and its return value is ignored. With a signature-polymorphic `invokeExact` call, however, an invocation **standing alone as an expression statement** is compiled by javac with a `void` result type. If the actual handle returns `int`, the two types do not match.

This is a rule **in the compilation context**, not the JVM silently dropping a result without type checking. Do not extrapolate from similar syntax that both call forms behave identically.

### 2.2. Why doesn't var automatically take its type from MethodHandle.type()?

`var` infers a variable's type from the **static type of its initializer expression**. When you write `var x = handle.invokeExact(2, 3)`, the `invokeExact` expression has neither a direct cast nor standalone expression-statement form, so it has result type `Object` under signature polymorphism rules.

The Java compiler **does not execute** `handle.type()` to infer `int`. A handle is an object obtained at runtime and may change across variables or fields; javac never turns its runtime type into a static return type for `var`.

`var x = (int) handle.invokeExact(2, 3)` differs because the **`(int)` cast sits directly on the call**, making the call-site descriptor return `int`. Then `var` infers `int` from the cast expression.

### 2.3. Where you put the cast matters

For a signature-polymorphic call, the compiler takes the return type from the **cast applied directly to the invocation expression**:

```java
var a = (int) handle.invokeExact(2, 3);          // (II)I
Object b = (int) handle.invokeExact(2, 3);       // (II)I then boxes int to Integer
var c = (Object) handle.invokeExact(2, 3);       // (II)Object => mismatch
```

Line `b` is especially telling: declaring the variable `Object` **does not dictate** an `Object` return descriptor, because the `(int)` cast directly on the invocation already set the return descriptor to `int`. Boxing and assignment occur **after** `invokeExact` succeeds.

## 3. invokeExact, invoke, and asType: Three Ways to Control Types

| API | Type Contract | When to Use |
| --- | --- | --- |
| `invokeExact` | Call-site descriptor must equal `handle.type()` exactly, including return type; no argument/return adaptation | When exact types are known and strict type checking is desired |
| `invoke` | If needed, adapts the call-site type using rules equivalent to `handle.asType(callSiteType)` | When intentionally allowing conversions such as boxing, widening, or discarding return |
| `asType(MethodType)` | Creates an adapted handle with a new type if conversion is valid | When invoking repeatedly with a stable signature |

For a `(int,int)int` handle:

```java
// Still fails: call site of invokeExact is (int,int)void.
handle.invokeExact(2, 3);

// Adapts at invocation time; Java permits discarding the return of normal invoke.
handle.invoke(2, 3);

// Create a handle whose actual return type is void, then use invokeExact in statement context.
MethodHandle discard = handle.asType(
        MethodType.methodType(void.class, int.class, int.class));
discard.invokeExact(2, 3); // Matches (int,int)void, target still executes.
```

`asType` does not mutate the original handle: `MethodHandle` is immutable, and `discard` is a separate handle whose `type()` is `(int,int)void`. With a void adapter, the `int` returned by the target is discarded per the adaptation contract.

With `invoke`, adaptation is not unlimited: wrong argument count, failed casts, or unadaptable types under `asType` still throw `WrongMethodTypeException` or corresponding runtime exceptions. Never swap all `invokeExact` calls for `invoke` just to mask type errors.

## 4. Self-Verification Program: Failure Happens Before Target Executes

This example requires no external libraries or special modules. Save it as `ExactReturnContextLab.java` in your practice directory. The target methods increment counters so you can see clearly when the JVM actually executes the underlying logic.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.util.concurrent.atomic.AtomicInteger;

public final class ExactReturnContextLab {
    private static final AtomicInteger ADD_CALLS = new AtomicInteger();
    private static final AtomicInteger LABEL_CALLS = new AtomicInteger();
    private static final AtomicInteger SIGNAL_CALLS = new AtomicInteger();

    private static int add(int left, int right) {
        ADD_CALLS.incrementAndGet();
        return left + right;
    }

    private static String label(int number) {
        LABEL_CALLS.incrementAndGet();
        return "id-" + number;
    }

    private static void signal(String value) {
        SIGNAL_CALLS.incrementAndGet();
    }

    @FunctionalInterface
    private interface ThrowingAction {
        void run() throws Throwable;
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectWrong(
            String title, ThrowingAction action) throws Throwable {
        int addBefore = ADD_CALLS.get();
        int labelBefore = LABEL_CALLS.get();
        int signalBefore = SIGNAL_CALLS.get();

        try {
            action.run();
            throw new AssertionError(
                    "Should have thrown WrongMethodTypeException: " + title);
        } catch (WrongMethodTypeException expected) {
            // If mismatch occurs at the call site, target methods did not execute.
            check(ADD_CALLS.get() == addBefore,
                    "add() ran in mismatched case: " + title);
            check(LABEL_CALLS.get() == labelBefore,
                    "label() ran in mismatched case: " + title);
            check(SIGNAL_CALLS.get() == signalBefore,
                    "signal() ran in mismatched case: " + title);
            System.out.println("EXPECTED WrongMethodTypeException: " + title);
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle add = lookup.findStatic(
                ExactReturnContextLab.class,
                "add",
                MethodType.methodType(int.class, int.class, int.class));

        MethodHandle label = lookup.findStatic(
                ExactReturnContextLab.class,
                "label",
                MethodType.methodType(String.class, int.class));

        MethodHandle signal = lookup.findStatic(
                ExactReturnContextLab.class,
                "signal",
                MethodType.methodType(void.class, String.class));

        check(add.type().equals(
                MethodType.methodType(int.class, int.class, int.class)),
                "Wrong MethodType for add");
        check(label.type().equals(
                MethodType.methodType(String.class, int.class)),
                "Wrong MethodType for label");
        check(signal.type().equals(
                MethodType.methodType(void.class, String.class)),
                "Wrong MethodType for signal");

        // A. Direct primitive cast: (int,int)int call site matches.
        int exact = (int) add.invokeExact(2, 3);
        check(exact == 5 && ADD_CALLS.get() == 1,
                "invokeExact with int cast must succeed");

        // B. var takes type from cast expression: inferred var is int.
        var inferred = (int) add.invokeExact(10, 20);
        check(inferred == 30 && ADD_CALLS.get() == 2,
                "var with int cast must succeed");

        // C. Target variable Object does not override return type set by cast.
        Object boxed = (int) add.invokeExact(3, 4);
        check(Integer.valueOf(7).equals(boxed)
                        && ADD_CALLS.get() == 3,
                "int cast then boxing to Object must succeed");

        // D. Discarded result: call site (int,int)void does NOT match (int,int)int.
        expectWrong("discarded int result", () -> {
            add.invokeExact(2, 3);
        });

        // E. var without cast: return type at call site is Object.
        expectWrong("var without cast on int result", () -> {
            var unused = add.invokeExact(2, 3);
        });

        // F. Object declaration does not trigger implicit boxing for invokeExact.
        expectWrong("Object assignment on int result", () -> {
            Object unused = add.invokeExact(2, 3);
        });

        // G. Casting to Object or Integer still requests the wrong return descriptor.
        expectWrong("cast Object on int result", () -> {
            var unused = (Object) add.invokeExact(2, 3);
        });
        expectWrong("cast Integer on int result", () -> {
            var unused = (Integer) add.invokeExact(2, 3);
        });

        // H. Changing an argument type also causes WrongMethodTypeException.
        expectWrong("long argument instead of int", () -> {
            int unused = (int) add.invokeExact(2L, 3);
        });
        check(ADD_CALLS.get() == 3,
                "All mismatched invokeExact cases must stop before add()");

        // I. Handle returning String: direct String cast yields (int)String.
        var tag1 = (String) label.invokeExact(8);
        Object tag2 = (String) label.invokeExact(9);
        check("id-8".equals(tag1) && "id-9".equals(tag2),
                "Exact call returning String must succeed");
        check(LABEL_CALLS.get() == 2,
                "label() must run exactly twice");

        expectWrong("var without cast on String result", () -> {
            var unused = label.invokeExact(10);
        });

        // J. Handle returning void: expression statement is the right form.
        signal.invokeExact("sent");
        check(SIGNAL_CALLS.get() == 1,
                "void-returning handle must be called in statement context");

        expectWrong("var on void result", () -> {
            var unused = signal.invokeExact("not-sent");
        });

        // K. invoke can adapt return value to void/Object.
        add.invoke(4, 5); // int result discarded after adaptation.
        check(ADD_CALLS.get() == 4,
                "invoke with discarded result must still run add()");

        var flexible = add.invoke(5, 6); // Static type of var is Object.
        check(Integer.valueOf(11).equals(flexible)
                        && ADD_CALLS.get() == 5,
                "invoke can box int to Object");

        // L. Explicitly adapt handle type for invokeExact in statement context.
        MethodHandle discard = add.asType(
                MethodType.methodType(
                        void.class, int.class, int.class));
        check(discard.type().equals(
                MethodType.methodType(
                        void.class, int.class, int.class)),
                "asType must create handle with void return");

        discard.invokeExact(7, 8);
        check(ADD_CALLS.get() == 6,
                "void adapter must invoke target and discard result");

        check(add.type().returnType() == int.class,
                "asType must not mutate original handle");

        System.out.println("PASS: exact cast sets int/String return type");
        System.out.println("PASS: bare invokeExact requires void return");
        System.out.println("PASS: uncast var requires Object return");
        System.out.println("PASS: argument and return mismatch detected");
        System.out.println("PASS: mismatch does not execute target");
        System.out.println("PASS: invoke can adapt return");
        System.out.println("PASS: asType provides explicit void adapter");
        System.out.println("COUNTS add=" + ADD_CALLS.get()
                + ", label=" + LABEL_CALLS.get()
                + ", signal=" + SIGNAL_CALLS.get());
    }
}
```

### 4.1. Why can this program distinguish failures before reaching the target?

All three target methods (`add`, `label`, `signal`) increment their counters **on their very first line**. `expectWrong` snapshots the counters before the mismatched call, catches `WrongMethodTypeException`, and verifies that all counters **remained unchanged**.

If a mismatched call actually entered the target method before throwing, the assertion would fail. With an `invokeExact` mismatch, the error occurs when checking the **receiver's `MethodType` against the call-site descriptor**, not inside the implementation of `add`.

This is a behavioral check through public APIs, requiring neither reading JDK bytecode nor altering JVM internals.

### 4.2. Expected Output

```text
EXPECTED WrongMethodTypeException: discarded int result
EXPECTED WrongMethodTypeException: var without cast on int result
EXPECTED WrongMethodTypeException: Object assignment on int result
EXPECTED WrongMethodTypeException: cast Object on int result
EXPECTED WrongMethodTypeException: cast Integer on int result
EXPECTED WrongMethodTypeException: long argument instead of int
EXPECTED WrongMethodTypeException: var without cast on String result
EXPECTED WrongMethodTypeException: var on void result
PASS: exact cast sets int/String return type
PASS: bare invokeExact requires void return
PASS: uncast var requires Object return
PASS: argument and return mismatch detected
PASS: mismatch does not execute target
PASS: invoke can adapt return
PASS: asType provides explicit void adapter
COUNTS add=6, label=2, signal=1
```

The example avoids naming any user method `invokeExact` or using `Method.invoke` to call `MethodHandle.invokeExact`. Calls in source must genuinely be recognized by javac as **signature-polymorphic invocations**.

## 5. Running on JDK 18+ and Inspecting Descriptors

From the directory containing `ExactReturnContextLab.java`:

### Windows PowerShell

```powershell
java -version
javac --release 18 ExactReturnContextLab.java
java ExactReturnContextLab

# Inspect bytecode of main and lambdas in the class.
javap -c -p ExactReturnContextLab
```

### Bash/Linux/macOS

```bash
java -version
javac --release 18 ExactReturnContextLab.java
java ExactReturnContextLab

javap -c -p ExactReturnContextLab
```

`--release 18` restricts syntax and APIs to the Java 18 compatible set, while `java` runs on the active JDK runtime. If the active JDK does not support compiling with `--release 18`, use an appropriate JDK instead of silently lowering the lesson target.

### 5.1. Reading javap output

Look for `invokevirtual` instructions pointing to `java/lang/invoke/MethodHandle.invokeExact`. Order, constant pool indices, and synthetic method names may vary across compilers, yet the critical descriptors are:

```text
// int cast directly on invocation.
MethodHandle.invokeExact:(II)I

// Value discarded via expression statement.
MethodHandle.invokeExact:(II)V

// var or Object assignment without cast.
MethodHandle.invokeExact:(II)Ljava/lang/Object;

// String cast directly on String-returning handle.
MethodHandle.invokeExact:(I)Ljava/lang/String;

// void handle called as statement.
MethodHandle.invokeExact:(Ljava/lang/String;)V
```

`invokeExact` calls inside lambdas typically appear in compiler-generated methods such as `lambda$main$0`. Therefore pass `javap -p` to inspect private/synthetic methods. Do not inspect only `main` and conclude there are no mismatched descriptors.

If you see `(II)V` beside a call to a `(int,int)int` handle, the cause of `WrongMethodTypeException` is immediately clear without needing a long stack trace: the call site requests return type `void`, differing from the handle's `int`.

## 6. Intentional Control Case: When var Without Cast Still Succeeds

`var` is **not inherently wrong**. `var` caused a mismatch in the examples only because it made the call site expect `Object` while the original handle returned `int` or `String`. If the handle **actually returns `Object`**, `var x = handle.invokeExact(...)` works cleanly.

Example creating an explicit adapter:

```java
MethodHandle add = MethodHandles.lookup().findStatic(
        ExactReturnContextLab.class,
        "add",
        MethodType.methodType(int.class, int.class, int.class));

// New adapter has type (int,int)Object and boxes the int result.
MethodHandle boxedReturn = add.asType(
        MethodType.methodType(Object.class, int.class, int.class));

// var infers Object; call site also asks for Object => matches boxedReturn.type().
var value = boxedReturn.invokeExact(4, 6);

// value has static type Object, actual value Integer(10).
if (!Integer.valueOf(10).equals(value)) {
    throw new AssertionError("Did not receive boxed value");
}
```

This snippet is a **standalone variant** meant to be placed in the same class defining `add`, or with an appropriately adjusted `Lookup`. Do not copy it verbatim into an external Java file and assume private methods of `ExactReturnContextLab` are accessible from any class.

Likewise, if the original handle returns `String`:

```java
String text = (String) stringHandle.invokeExact(4); // (I)String, right.
var text2 = (String) stringHandle.invokeExact(5); // var infers String, right.

// Writing var text3 = stringHandle.invokeExact(6)
// makes the call site expect Object, mismatching a String-returning handle.
```

**Rule to remember:** it is not "always write a cast," but rather "**the return type requested at the call site must equal `handle.type().returnType()`**." Casting is one way to specify the call-site type; an `asType` adapter is another way to intentionally reshape the handle's type.

### 6.1. The void case: discarding the result is the right way

If the target method returns `void`:

```java
MethodHandle notifier = MethodHandles.lookup().findStatic(
        Example.class,
        "notify",
        MethodType.methodType(void.class, String.class));

notifier.invokeExact("event"); // (String)void: matches.

// var ignored = notifier.invokeExact("event");
// (String)Object: does not match (String)void.
```

This is an important contrast with `int`-returning handles: **discarding the result only matches `invokeExact` when the handle's actual return type is `void`** (or when a void adapter was built via `asType`).

### 6.2. Conversion differences between invoke and invokeExact

`invokeExact` does not automatically box a primitive return merely because the receiving variable is `Object`. `invoke` can perform `asType`-equivalent adaptation when valid:

```java
MethodHandle add = /* handle of type (int,int)int */;

// Uncast call: Object return at call site.
// invoke attempts to adapt (int,int)int -> (int,int)Object.
var boxed = add.invoke(3, 5); // Actual value Integer(8).

// Expression statement has void call-site return;
// invoke can discard the int return after target runs.
add.invoke(3, 5);
```

Yet `invoke` does not make every pair of types compatible. Invalid parameter type conversions still fail under `asType`'s contract. Hence always read `handle.type()` and decide clearly between exact invocation and adaptation.

## 7. Mistakes Often Confused with WrongMethodTypeException

### 7.1. Missing a cast in an explicitly typed declaration can be a compile error

Consider an `int`-returning handle:

```java
// Intentionally uncompilable example:
int n = add.invokeExact(1, 2);
```

Here, `invokeExact` has static type `Object` without a direct cast. Java does not implicitly unbox `Object` to `int` for assignment, so **javac rejects it before running**. Do not claim that every uncast call throws `WrongMethodTypeException` at runtime.

Compare with:

```java
Object n = add.invokeExact(1, 2); // Compiles, yet mismatches at runtime.
var m = add.invokeExact(1, 2);    // Compiles, yet mismatches at runtime.
int k = (int) add.invokeExact(1, 2); // Compiles and runs properly.
```

The first and second lines create call sites returning `Object`; the last creates a call site returning `int`. Base conclusions on the **actual expression compiled by javac**, not just the variable type on the left-hand side.

### 7.2. WrongMethodTypeException vs. ClassCastException

- `WrongMethodTypeException` from `invokeExact` indicates the call-site descriptor **does not equal** `MethodHandle.type()`. The mismatch can be in parameter count/types or return type.
- `ClassCastException` can arise **after** an invalid reference conversion, or inside adaptation when a runtime value is incompatible.
- `IllegalAccessException` typically occurs when **creating a handle via `Lookup.findStatic`/`findVirtual`** without permission to access the member; that is a lookup/access issue, not an `invokeExact` return-context error.
- Exceptions thrown by the target method itself propagate through the method handle; those are target errors, not necessarily `WrongMethodTypeException`.

`MethodHandle.invokeExact` is declared `throws Throwable`. That is why the example `main` declares `throws Throwable` and the helper lambda allows `throws Throwable`. In real applications, catch or declare appropriate exceptions rather than using `catch (Exception ignored)` and hiding information.

### 7.3. Arguments must match types exactly too

Do not look only at the return type. For a `(int,int)int` handle:

```java
int a = (int) add.invokeExact(1, 2);  // right
int b = (int) add.invokeExact(1L, 2); // wrong: (long,int)int
```

`1` is an `int` literal, whereas `1L` is `long`. `invokeExact` does not narrow `long` to `int`. Similarly, an `Integer` value versus primitive `int` in an argument position produces a different descriptor.

For signature-polymorphic methods, passing an uncast `null` literal follows a special JLS descriptor rule involving `Void`; cast explicitly such as `(String) null` if you need parameter type `String`. Never expect `null` to infer its parameter type from the target handle.

### 7.4. Learn from bytecode, not just exception messages

The message text of `WrongMethodTypeException` usually names the two mismatched MethodTypes, yet message formatting is not a test contract. Do not assert exact exception message strings across JDK versions.

Check instead:

1. What is `handle.type()`?
2. Does the call site have a direct cast on the invocation?
3. Is the call an expression statement or a value-producing expression?
4. What is the static type of each argument (`int`, `long`, `String`, `Object`, etc.)?
5. If needed, inspect the descriptor with `javap -c -p`.

These questions pinpoint the **root cause** rather than guessing from an error string.

## 8. Variant Exercises to Master Call Context

### Exercise A — Fix a failing statement without changing the target

Given a `(int,int)int` handle and source:

```java
handle.invokeExact(9, 1);
```

Fix it in **two different ways**:

1. Keep the original handle and receive the result with an `(int)` cast.
2. When no result is needed, create an adapter `handle.asType(methodType(void.class, int.class, int.class))` and invoke `invokeExact` as an expression statement.

**Suggested solution:**

```java
int unused = (int) handle.invokeExact(9, 1);

MethodHandle discard = handle.asType(
        MethodType.methodType(void.class, int.class, int.class));
discard.invokeExact(9, 1);
```

Both approaches execute the target and ignore the value if `unused` is not read further. The difference is that the second creates a handle whose actual return type is `void`.

### Exercise B — Explain three var variables

Predict and explain:

```java
var a = handle.invokeExact(1, 2);
var b = (int) handle.invokeExact(1, 2);
var c = handle.invoke(1, 2);
```

With `handle.type() == (int,int)int`:

- `a` has static type `Object` and throws `WrongMethodTypeException`.
- `b` has static type `int` and succeeds, receiving the sum.
- `c` has static type `Object` and succeeds because `invoke` boxes `int` to `Integer`.

### Exercise C — Variable type changes, target type does not

Compare:

```java
Object first = (int) handle.invokeExact(2, 3);
Object second = (Object) handle.invokeExact(2, 3);
```

Why does `first` succeed while `second` fails? Explain using bytecode call-site descriptors `(II)I` vs. `(II)Ljava/lang/Object;`, not by pointing to the `Object` variable type.

### Exercise D — Testing a void-returning method

Create a handle to `void signal(String)` and verify:

```java
signalHandle.invokeExact("a");
var result = signalHandle.invokeExact("b");
```

Predict how many times `signal` actually runs (only **1**), then add an `AtomicInteger` to verify that the second call fails before the target runs.

### Exercise E — Checking argument types

Replace two `int` literals with one `long` literal and one `int` while keeping the `(int)` return cast. Predict `WrongMethodTypeException` due to parameter descriptor mismatch; then fix it by passing `int` properly or intentionally constructing an adapter.

## 9. Checklist When Reviewing MethodHandle Code

- [ ] Print or assert `handle.type()` before writing `invokeExact`.
- [ ] Record full **parameter types and return type**; never omit the return part of `MethodType`.
- [ ] For primitive-returning handles, place the primitive cast **directly** on the invocation when keeping exact typing.
- [ ] For reference-returning handles, cast to the handle's exact reference type when an exact return descriptor is needed.
- [ ] Do not write `var x = invokeExact(...)` without a cast expecting `var` to infer the handle's return type.
- [ ] Do not discard a non-void handle's return value with a standalone `invokeExact` statement.
- [ ] When discarding the result is desired, intentionally use `invoke` or an `asType(...void...)` adapter.
- [ ] If the handle truly returns `void`, call `invokeExact` as an expression statement.
- [ ] Check **call-site argument types**: `int` is not automatically interchangeable with `long` or `Integer`.
- [ ] Distinguish `invokeExact` mismatches from compile-time type errors and target exceptions.
- [ ] Be able to read `javap -c -p` to spot `(II)I`, `(II)V`, and `(II)Ljava/lang/Object;` descriptors.
- [ ] Unit tests catch `WrongMethodTypeException` explicitly and verify the target was not invoked.
- [ ] Do not assert specific exception message text or rely on internal JDK classes.
- [ ] Examples compile cleanly with `javac --release 18` on a JDK supporting Java 18.

**Completion criterion:** You can explain why discarding a return value and using `var` create two distinct call sites, rewrite them to satisfy `invokeExact`'s contract, and prove that runtime mismatches happen **before** the target method's code runs.

## 10. References

- [MethodHandle — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): *Method handle compilation* and *Method handle invocation* sections, `invokeExact`, `invoke`, `asType`, and call-site return type.
- [MethodType — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html): parameter types, return type, and `MethodType` equality.
- [WrongMethodTypeException — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): exception when call site is incompatible with method handle.
- [Java Language Specification §15.12.3 — Java SE 25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.3): compile-time result rules for signature-polymorphic methods, including expression statements, casts, and `Object`.
- [Java Language Specification §14.8 — Java SE 25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.8): expression statements and contexts using method invocation expressions.
- [javap tool — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): disassembling bytecode to read method descriptors at call sites.
