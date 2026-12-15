# `guardWithTest()`: Selecting an Execution Branch and Verifying Type Compatibility Between Test and Branches

> **Lesson Scope:** Chapter **Lookup and Adapters** in module `JAVA_VERSION_JAVA18`. Java 18 introduced JEP 416 reimplementing core reflection on top of method handles; `java.lang.invoke.MethodHandles.guardWithTest` itself is a public API that remains applicable on modern JDKs. This lesson explains how to combine a `boolean` check with two execution branches, mandatory `MethodType` rules, and using adapters to connect handles with different signatures. Examples use only supported Java SE APIs, with no internal classes or legacy behavior.

## 1. What Problem Does `guardWithTest` Solve?

In ordinary Java, you can select one of two branches:

~~~java
String output;
if (amount >= 0) {
    output = accept(amount, source);
} else {
    output = reject(amount, source);
}
~~~

When a system uses `MethodHandle` to build a dynamic pipeline (such as a data converter or a call router), you can express **both the condition and the two branches as handles**:

~~~java
MethodHandle guarded =
        MethodHandles.guardWithTest(test, target, fallback);
~~~

When `guarded` is invoked:

1. It passes the required arguments to `test`.
2. If `test` returns `true`, `target` is invoked; if `false`, `fallback` is invoked.
3. The chosen branch receives the appropriate arguments from the `guarded` invocation and produces the result.
4. The result is returned under the shared return type of the two branches.

Diagram:

~~~text
guarded(args...)
       |
       v
   test(args-prefix) -- returns boolean
       |
  +----+----+
  |         |
 true      false
  |         |
  v         v
target    fallback
  |         |
  +----+----+
       |
       v
   return value
~~~

**Only one branch is chosen and executed per invocation that passes the test.** If `test` throws an exception, neither branch is invoked. Here the condition is a **method handle whose return type is `boolean`**, not a `Predicate` object automatically accepted by `guardWithTest`.

### When Should You Use It?

- Building dispatch between a fast path and a fallback based on state or data shape.
- Selecting a handler based on a condition expressible as a method handle.
- Composing `java.lang.invoke` adapters into a single handle with a fixed signature for caching and reuse.
- Separating execution-path selection from call-site code when steps are already represented as handles.

For simple, static business conditions, ordinary `if/else` is usually clearer. `guardWithTest` is especially useful when **combining dynamic handles** and wanting a single resulting handle to invoke downstream.

## 2. Type Contract of the Three Handles

API declaration:

~~~java
public static MethodHandle guardWithTest(
        MethodHandle test,
        MethodHandle target,
        MethodHandle fallback)
~~~

Before creating a new handle, verify:

| Component | Required Rule |
|---|---|
| `test` | Has return type **primitive `boolean`** |
| `test`'s parameters | Are a **prefix** of the parameter type list of `target` and `fallback`; fewer parameters are allowed |
| `target` and `fallback` | Have **equal `MethodType`s**, including **all parameters and return type** |
| Created handle | Has the **same `MethodType`** as `target` and `fallback` |

Given two branches with signatures:

~~~text
target.type()   = (int, String)String
fallback.type() = (int, String)String
~~~

The following tests are valid:

~~~text
test A: (int, String)boolean  // uses both arguments
test B: (int)boolean          // uses only the first parameter
test C: ()boolean             // needs no arguments
~~~

Yet the following tests are incompatible:

~~~text
test X: (String)boolean           // not a prefix: first argument must be int
test Y: (int, long)boolean        // second position has wrong type
test Z: (int, String)Boolean      // Boolean wrapper is not primitive boolean
test W: (int, String, int)boolean // has more parameters than the two branches
~~~

**No overload resolution or automatic argument reordering occurs.** The prefix rule relies on **exact positions and exact declared types** in `MethodType`. For example, if `test` needs only the second `String` argument, it **cannot** use signature `(String)boolean` directly to inspect the second argument of a `(int, String)String` branch. You must use an appropriate adapter, such as `dropArguments`, to adapt `test` into `(int, String)boolean`.

### Checking With `MethodType`

~~~java
MethodType targetType = target.type();
MethodType fallbackType = fallback.type();
MethodType testType = test.type();

if (!targetType.equals(fallbackType)) {
    throw new IllegalArgumentException("Branch types differ");
}
if (testType.returnType() != boolean.class) {
    throw new IllegalArgumentException("Test must return boolean");
}
if (testType.parameterCount() > targetType.parameterCount()) {
    throw new IllegalArgumentException("Too many test parameters");
}
for (int i = 0; i < testType.parameterCount(); i++) {
    if (testType.parameterType(i) != targetType.parameterType(i)) {
        throw new IllegalArgumentException(
                "Test parameter does not match prefix at " + i);
    }
}
~~~

This snippet assumes `test`, `target`, and `fallback` are already declared. Comparing `Class<?>` objects with `!=` is appropriate here because we are comparing the exact types stored in `MethodType`. Manual validation produces clear configuration errors; `guardWithTest` itself also checks the contract and rejects incompatible combinations.

## 3. Complete Example: Branching on the Sign of an Integer

Create file `GuardWithTestDemo.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class GuardWithTestDemo {

    // Test needs only the first parameter: (int)boolean
    public static boolean nonNegative(int amount) {
        return amount >= 0;
    }

    // Both branches share the same signature: (int, String)String
    public static String accept(int amount, String source) {
        return source + ":accepted:" + amount;
    }

    public static String reject(int amount, String source) {
        return source + ":rejected:" + amount;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle test = lookup.findStatic(
                GuardWithTestDemo.class,
                "nonNegative",
                MethodType.methodType(boolean.class, int.class)
        );

        MethodType branchType = MethodType.methodType(
                String.class, int.class, String.class
        );

        MethodHandle target = lookup.findStatic(
                GuardWithTestDemo.class, "accept", branchType
        );
        MethodHandle fallback = lookup.findStatic(
                GuardWithTestDemo.class, "reject", branchType
        );

        System.out.println("test:     " + test.type());
        System.out.println("target:   " + target.type());
        System.out.println("fallback: " + fallback.type());

        MethodHandle guarded =
                MethodHandles.guardWithTest(test, target, fallback);
        System.out.println("guarded:  " + guarded.type());

        String yes = (String) guarded.invokeExact(8, "API");
        String no = (String) guarded.invokeExact(-3, "CLI");

        System.out.println(yes);
        System.out.println(no);
    }
}
~~~

Compile and run with a modern JDK (JDK 18 or later):

~~~shell
javac -encoding UTF-8 GuardWithTestDemo.java
java GuardWithTestDemo
~~~

Expected output:

~~~text
test:     (int)boolean
target:   (int,String)String
fallback: (int,String)String
guarded:  (int,String)String
API:accepted:8
CLI:rejected:-3
~~~

### Reading the Output

- `findStatic` creates handles for static methods; there is no implicit receiver in `MethodType`.
- `test.type()` is `(int)boolean`, meaning `test` receives only the `amount` argument.
- Both branches have `(int,String)String`. When `test` accepts one argument, `source` **is not passed to `test`**, yet is still passed to the selected branch.
- `guarded.type()` equals the branches' type, not `test`'s type.
- `invokeExact` requires the call-site type to match the signature: first argument `int`, second argument `String`, and return type `String`.

**Why cast `(String)` before `invokeExact`?** The return type is part of the call-site signature in a signature-polymorphic call. Avoid letting the surrounding context accidentally ask for return type `Object` or `void` when the handle returns `String`.

## 4. Test Is Allowed to Take Fewer Parameters Than the Branches

Supporting a **prefix** avoids creating adapters when `test` only inspects leading parameters.

For example:

~~~text
test.type()      = (int)boolean
target.type()    = (int,String)String
fallback.type()  = (int,String)String

guarded.type()   = (int,String)String
~~~

When calling `guarded.invokeExact(8, "API")`:

1. `test` receives only `8`.
2. Since `8 >= 0`, the `target` branch receives **both** `8` and `"API"`.
3. The `fallback` branch is not invoked.

A `test` taking **no arguments at all** is also valid, such as a `()boolean` handle reading runtime state. In that case, the test result still picks the branch per invocation, while all incoming arguments are forwarded to the chosen branch.

**Note:** `test` omits parameters **from the end** of the list; it cannot skip a middle parameter and treat the remaining ones as a prefix. To inspect a later parameter, adapt `test`'s type first.

## 5. Using an Adapter So Test Inspects a Parameter at Another Position

Suppose `test` actually cares about `source` (the second parameter of both branches) instead of `amount` (the first parameter). We have:

~~~java
public static boolean fromApi(String source) {
    return "API".equals(source);
}
~~~

The original `fromApi` handle has type `(String)boolean`. It does not match the prefix of `(int,String)String`. We can use:

~~~java
MethodHandle sourceTest = lookup.findStatic(
        GuardWithTestDemo.class,
        "fromApi",
        MethodType.methodType(boolean.class, String.class)
);

MethodHandle alignedTest = MethodHandles.dropArguments(
        sourceTest,
        0,
        int.class
);
// sourceTest:  (String)boolean
// alignedTest: (int,String)boolean

MethodHandle choose =
        MethodHandles.guardWithTest(alignedTest, target, fallback);
~~~

This snippet assumes `lookup`, `target`, and `fallback` from the full example above, and that `fromApi` was added to `GuardWithTestDemo`. `dropArguments(sourceTest, 0, int.class)` **inserts an initial `int` parameter into the adapter signature and discards its value** when calling the original test.

Now `alignedTest` accepts the same two parameters as the branches, passing only `source` to `fromApi`. This is the semantically right adaptation, rather than trying to pass `(String)boolean` directly into `guardWithTest`.

Other adapters can be used to rearrange parameters when needed, such as `permuteArguments`, provided you map positions explicitly and verify `type()` after transformation.

### Using a Zero-Argument Test

~~~java
MethodHandle alwaysTrue =
        MethodHandles.constant(boolean.class, true);
// alwaysTrue.type() == ()boolean

MethodHandle choose =
        MethodHandles.guardWithTest(alwaysTrue, target, fallback);
~~~

This configuration is valid because an empty parameter list is a prefix of every parameter list. It will select `target` on every invocation. This is solely to illustrate the prefix rule; in real applications, tests normally depend on data or state under evaluation.

## 6. Normalizing Two Branches With Different Signatures

Both branches **must have identical `MethodType`s** before being passed to `guardWithTest`. You cannot rely on the combinator to auto-pad or convert types when building the guard.

### 6.1. Branch Missing a Parameter: `dropArguments`

Suppose the fallback only needs an integer:

~~~java
public static String rejectWithoutSource(int amount) {
    return "rejected:" + amount;
}
~~~

This method's handle has type `(int)String`, whereas `target` has `(int,String)String`. Adapt it:

~~~java
MethodHandle shortFallback = lookup.findStatic(
        GuardWithTestDemo.class,
        "rejectWithoutSource",
        MethodType.methodType(String.class, int.class)
);

MethodHandle fullFallback = MethodHandles.dropArguments(
        shortFallback,
        1,
        String.class
);
// (int)String -> (int,String)String

MethodHandle guarded =
        MethodHandles.guardWithTest(test, target, fullFallback);
~~~

`dropArguments` adds a `String` parameter at position 1 of the new handle. That argument is discarded when calling the original fallback, so both branches share the same signature while preserving existing logic.

### 6.2. Branch With Different Parameter Type: `asType` When Allowed by Conversion Contract

Suppose a fallback branch accepts a wrapper:

~~~java
public static String rejectBoxed(Integer amount, String source) {
    return source + ":boxed-rejected:" + amount;
}
~~~

The original handle has type `(Integer,String)String`. We can explicitly choose to box `int` into `Integer` via `asType`:

~~~java
MethodHandle boxedFallback = lookup.findStatic(
        GuardWithTestDemo.class,
        "rejectBoxed",
        MethodType.methodType(
                String.class, Integer.class, String.class)
);

MethodHandle adaptedFallback =
        boxedFallback.asType(target.type());
// (Integer,String)String -> (int,String)String

MethodHandle guarded =
        MethodHandles.guardWithTest(test, target, adaptedFallback);
~~~

Because `asType` can create an adapter converting `int` arguments to `Integer`, both branches now share type `(int,String)String`. This is an **intentional conversion** that alters value passing; it can introduce boxing. Never claim adapters are always free or zero-cost; on hot paths, measure under your real workload.

**Not every type combination has a valid adapter.** For instance, converting a primitive `int` result into `boolean` is not among the conversions `asType` supports. When adaptation is impossible, creating the adapter can throw `WrongMethodTypeException`. Fix the signature design or provide an explicitly defined conversion step.

### 6.3. Differing Return Types

If `target` returns `String` while `fallback` returns `Object`, `guardWithTest` **will not unify them to a common supertype**. You must decide on a shared return signature and apply appropriate adapters before combining, if `asType` conversion rules permit. For example, a branch returning `String` can be adapted to return `Object` via reference widening; even then, both branches must end up with the exact same complete type.

Never assume `guardWithTest` picks a common type by traversing class inheritance. It only accepts handles already matching the signature contract.

## 7. Separating Guard-Creation Errors From Guard-Invocation Errors

This is critical for diagnosing the right layer.

### 7.1. When `guardWithTest` Receives Three Incompatible Handles

If `test` has the wrong return type, lacks a matching prefix, or the two branches have different `MethodType`s, failure occurs **immediately when creating the guard**.

Example of a test returning `int` instead of primitive `boolean`:

~~~java
MethodHandle wrongTest = MethodHandles.identity(int.class);
// wrongTest.type() == (int)int

try {
    MethodHandles.guardWithTest(wrongTest, target, fallback);
    throw new AssertionError("Expected IllegalArgumentException");
} catch (IllegalArgumentException expected) {
    System.out.println("Test must return boolean");
}
~~~

Example of a fallback returning `int`, differing from `target`'s `String` return type:

~~~java
MethodHandle intConstant = MethodHandles.constant(int.class, 0);
MethodHandle intFallback = MethodHandles.dropArguments(
        intConstant,
        0,
        int.class,
        String.class
);
// intFallback.type() == (int,String)int

try {
    MethodHandles.guardWithTest(test, target, intFallback);
    throw new AssertionError("Expected IllegalArgumentException");
} catch (IllegalArgumentException expected) {
    System.out.println("Branch types must match");
}
~~~

These snippets use `test`, `target`, and `fallback` from the full example in section 3. For these invalid combinations, `guardWithTest` throws **`IllegalArgumentException` due to structural rules**, not an error from running a selected branch.

### 7.2. Valid Guard, Yet Invoked With a Wrong Call-Site Type

Suppose `guarded.type()` is `(int,String)String`. Since `MethodHandle.invokeExact` requires an exact call-site signature match:

~~~java
String valid = (String) guarded.invokeExact(1, "API");

long wrongNumber = 1L;
String invalid = (String) guarded.invokeExact(wrongNumber, "API");
// WrongMethodTypeException: call site (long,String)String
// differs from guarded.type() (int,String)String.
~~~

The `WrongMethodTypeException` in the second call occurs **at invocation time** because `invokeExact` was called with a mismatched signature. That differs from `IllegalArgumentException` when **constructing the guard** from three mismatched handles.

When using `invoke` instead of `invokeExact`, some type adaptations can occur per `asType` rules; when conversion is impossible, `invoke` can also throw `WrongMethodTypeException`. Even with a valid adapter, `ClassCastException` or `NullPointerException` can still occur due to unsuitable runtime values.

### 7.3. The Guard and Branches Can Throw Exceptions Themselves

- If **`test`** throws an exception, neither branch is selected.
- If **`target`** is selected and throws an exception, `fallback` is **not** an automatic catch handler. `target`'s exception propagates to the caller.
- If **`fallback`** is selected and throws an exception, `target` is not run as a "retry" either.
- When you genuinely need exception catching/handling with method handles, that is a separate contract such as `MethodHandles.catchException`; `guardWithTest` solely **selects a branch based on a boolean**.

Method handles do not automatically wrap target method exceptions in `InvocationTargetException` like `java.lang.reflect.Method.invoke`. If an exception comes from branch code, inspect that branch's source and stack trace.

## 8. Test and Branches Must Agree Semantically, Not Only by Type

`guardWithTest` checks only signatures; it has no idea whether `test` truly reflects the business condition.

For instance:

~~~java
static boolean validAmount(int amount) {
    return amount >= 0;
}

static String target(int amount, String source) {
    return "ok";
}

static String fallback(int amount, String source) {
    return "error";
}
~~~

All three compose validly, yet business rules might require `amount > 0` or a more complex authorization check. Matching signatures does not guarantee **correct selection logic**, nor does it guarantee both branches have equivalent side effects.

### 8.1. Inputs Are Evaluated Before `test` Runs

A common misconception is that a guard avoids evaluating arguments that `test` does not use. In Java, argument expressions at the call site are evaluated **before** the handle invocation begins:

~~~java
String result = (String) guarded.invokeExact(
        1,
        expensiveSource()
);
~~~

Here `expensiveSource()` still runs to produce `source`, even though `test` reads only `amount`. The guard decides **which branch executes once arguments are ready**, rather than lazily deferring Java call-site argument evaluation.

If you genuinely need to defer expensive work, design the inputs accordingly (such as a supplier) or move that work inside the chosen branch.

### 8.2. Tests With Side Effects

A `test` handle can mutate state or throw exceptions because it is a real invocation. If `test` alters data that `target` or `fallback` depends on, define ordering and consistency explicitly. Never assume a test is pure solely because it returns `boolean`.

### 8.3. Which Branch Runs?

In a normal invocation, `test`'s `boolean` result selects one of the two branches. Because both branches share the same type, they receive arguments in the exact same order and callers always observe the same return type at the `MethodType` level, even though values and side effects may differ.

This is helpful when building pipelines, yet does not replace business validation, data safety, or access permissions on members looked up by `Lookup`.

## 9. `Lookup` and `guardWithTest` Have Distinct Responsibilities

A pipeline can look up handles using:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle target = lookup.findStatic(
        SomeClass.class,
        "targetMethod",
        MethodType.methodType(String.class, int.class)
);
~~~

`Lookup` checks access permissions when finding members; with `findVirtual`, also remember the receiver appears first in the resulting handle's type. `guardWithTest` **does not elevate privileges** to construct handles the caller was not allowed to look up. It only combines handles **already obtained** under the type contract.

For example, an instance method handle has type `(SomeClass,int)String`, whereas a static fallback has `(int)String`—the two branches are not yet compatible. You can `bindTo` the receiver to narrow the signature or `dropArguments` to adapt the fallback if semantically appropriate, and only then call `guardWithTest`.

A reliable sequence:

1. Find handles using a `Lookup` with appropriate privileges.
2. Print/inspect `type()` of each handle, including receiver and return type.
3. Explicitly apply adapters when signatures differ.
4. Build the guard from validated test/target/fallback handles.
5. Cache the guard if reused often without needing pipeline structure changes.
6. Invoke via `invokeExact` when the call site matches exactly; use `invoke` when supported adaptation is intentionally desired.

Do not rely on `setAccessible` or `jdk.internal.*` APIs to force access for an unauthorized handle.

## 10. Common Diagnostic Table

| Symptom | Likely Cause | How to Check and Fix |
|---|---|---|
| `IllegalArgumentException` right at `guardWithTest` | Test does not return primitive `boolean` | Check `test.type().returnType()` |
| `IllegalArgumentException` when creating guard | Target and fallback have different types | Compare `target.type().equals(fallback.type())` |
| `IllegalArgumentException` when creating guard | Test parameters are not a prefix of the branches | Compare each `parameterType(i)` against branches |
| `WrongMethodTypeException` at `invokeExact` | Call site differs from guard's type | Compare arguments **and return type** |
| `WrongMethodTypeException` during `asType` | Unsupported signature conversion | Pick another adapter or fix signature |
| `ClassCastException` flowing through adapter | Runtime reference is not an instance of required class | Check runtime values and adapter types |
| `NullPointerException` when adapter/branch runs | Unboxing null, null receiver, or target dereferencing null | Inspect arguments and stack trace |
| `NoSuchMethodException` at `findStatic` or `findVirtual` | Wrong name, parameters, return type, or mixing up static/instance | Verify target method signature |
| `IllegalAccessException` at `Lookup` | Caller lacks permission to create handle | Check Java and module access permissions |
| Fallback branch does not run when target fails | Test returned `true`; guard does not auto-catch exceptions | Use dedicated error handling if needed |
| Test has one parameter yet needs to inspect second argument | Prefix mismatch | Use `dropArguments` or suitable adapter |

### Building a Type Table Before Composing

In complex pipelines, write out a small table:

| Handle | Initial Type | Desired Type | Adapter |
|---|---|---|---|
| Test inspecting `source` | `(String)boolean` | `(int,String)boolean` | `dropArguments(test, 0, int.class)` |
| Target branch | `(int,String)String` | `(int,String)String` | None needed |
| Fallback ignoring `source` | `(int)String` | `(int,String)String` | `dropArguments(fallback, 1, String.class)` |
| Resulting guard | — | `(int,String)String` | `guardWithTest(alignedTest,target,fullFallback)` |

Logging each handle's type during development catches mistakes much earlier than debugging exceptions after the pipeline runs.

## 11. Implementation Checklist

| Step | Verification Condition |
|---|---|
| 1. Identify both branches | Target and fallback represent the two business choices |
| 2. Check test return type | `boolean.class`, not `Boolean.class` |
| 3. Check test parameters | Matches a **prefix** of the two branches' parameters |
| 4. Check branch types | `target.type().equals(fallback.type())` |
| 5. Adapt when needed | Use `dropArguments`, `asType`, or semantically right adapters |
| 6. Check resulting type | `guarded.type()` matches the branches' type |
| 7. Call with matching call site | `invokeExact` must match parameters and return type |
| 8. Separate error sources | Guard creation, adapter creation, lookup, invocation, test code, or branch code |
| 9. Test both branches | Test returning `true` and `false` both yield expected results |
| 10. Test exceptions | Exceptions thrown by test and by each branch propagate properly |
| 11. No false short-circuiting | Java arguments are evaluated before calling the guard |
| 12. Ensure API scope | Use public `java.lang.invoke` APIs on a supported JDK |

## 12. Self-Assessment Questions and Practice Exercises

1. For `target.type() = (int,String)String`, why is test `(int)boolean` valid while test `(String)boolean` is invalid?
2. Why cannot `test.type() = (int,String)Boolean` be passed directly to `guardWithTest`?
3. Target returns `String` while fallback returns `Object`. Do the two branches automatically unify their return types? If needed, where should this be handled?
4. Does the new handle returned by `guardWithTest` match `test`'s type or the two branches' type?
5. When `test` returns `false`, is `target` tried first and `fallback` run upon failure? Explain.
6. What does `dropArguments(sourceTest, 0, int.class)` do to a test of type `(String)boolean`? Why does that adapter allow checking the second argument?
7. How do you use `dropArguments` so a `(int)String` fallback matches a `(int,String)String` branch?
8. If `guarded.type()` is `(int,String)String` yet an `invokeExact` call passes a `long` as the first argument, does the exception belong to guard creation or invocation?
9. When `guardWithTest` throws `IllegalArgumentException` right at composition time, what information from `MethodType` should you inspect first?
10. What happens if `test` throws an exception before returning `boolean`? Does either branch execute?
11. If you call `guarded.invokeExact(1, expensiveSource())` and `test` uses only `1`, is `expensiveSource()` skipped? Why or why not?
12. Extend the full example: add `fromApi(String)`, adapt the test to inspect the `source` parameter, and test calling with `"API"` and `"CLI"`.
13. Add a fallback taking only `int` and use `dropArguments` to recreate a `(int,String)String` handle. Print `type()` before and after adaptation.
14. Try creating a guard with a test returning `int` and two branches returning different types. Record when errors occur, contrasting with `WrongMethodTypeException` at `invokeExact`.

**Key Takeaways:** `MethodHandles.guardWithTest(test,target,fallback)` creates a handle that selects a branch based on a **primitive `boolean`-returning test**. Both branches must have **identical `MethodType`s**; the test's parameter list must be a **prefix** of the branches' parameter list and may be shorter. If types do not match, adapt deliberately before composing. Structural errors when creating a guard differ from call-site signature errors at `invokeExact`, and the guard **does not catch exceptions** from the selected branch. These contracts remain useful on modern JDKs.

## Official Reference Materials

- [Java SE 25: `MethodHandles` — `guardWithTest`, `dropArguments`, and adapters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html).
- [Java SE 25: `MethodHandle` — `type`, `invoke`, `invokeExact`, and `asType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [Java SE 25: `MethodType` — representing handle signatures](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html).
- [Java SE 25: `WrongMethodTypeException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html).
- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
