# Practice Building a Small Dynamic Invoker With Public APIs, Bound Receivers, and Explicit Parameter Conversion

> **Chapter:** Lookup and Adapters — **Module:** `JAVA_VERSION_JAVA18`. This lab builds a small *dynamic invoker* using `MethodHandle`, accessing only `public` APIs published by Java SE. Learners will use `MethodHandles.publicLookup()` to find methods, `bindTo()` to bind receivers, `asType()` to unify multiple signatures into one common call shape, and `MethodHandles.filterArguments()` when application-defined parameter conversion is genuinely needed. All are supported APIs from Java 18 through modern JDKs, without relying on Java internals or legacy reflection access tricks.

Suppose an application wants to register small named operations, such as:

- `tail`: returns the tail substring of `"MethodHandle"` starting at an `int` index.
- `repeat`: repeats `"Ha "` a specified number of times.
- `upper`: converts `"chào java"` to uppercase using a `Locale`.
- `tailFromText`: accepts the index as a `String` like `"6"`, parses it to `int`, and slices the string.

You could write a `switch` to call each API directly. Instead, this lesson uses a name-based dispatcher to practice **creating, binding, and adapting** method handles. A library implementing handlers or plugins can apply a similar model, provided it strictly governs permitted operations and input data types.

The most important point: `MethodHandle` is not an instruction to "call any method via reflection." It always has a concrete `MethodType`; adapters produce **new handles with new signatures**. A dynamic invoker works reliably only when data flow and supported conversions are clearly understood.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Use `publicLookup().findVirtual(...)` to obtain method handles for `String`'s public API.
2. Read `MethodHandle.type()`, including an instance method's leading receiver.
3. Bind the receiver with `bindTo(...)` and observe how the first parameter disappears from the signature.
4. Normalize single-parameter handles to `(Object)Object` using `asType(...)`.
5. Call `invokeExact` with the exact normalized descriptor.
6. Build an explicit `String → int` conversion using `filterArguments(...)` instead of assuming `asType` knows how to parse strings.
7. Separate lookup errors, adapter-assembly errors, conversion errors, and exceptions thrown by target methods.
8. Design a small allowlist for public APIs and understand the model's boundaries in production.

## 2. Diagram of the Dynamic Invoker

Each operation is registered under a name and a method handle. When a caller passes an operation name and argument, the dispatcher retrieves the registered adapter and invokes it with the common `(Object)Object` signature.

```mermaid
flowchart TD
    A["Operation name + one Object argument"] --> B{"In allowlist?"}
    B -- "No" --> X["Reject: unknown operation"]
    B -- "Yes" --> C["Common handle: (Object)Object"]
    C --> D{"Preprocessing adapter?"}
    D -- "tailFromText" --> E["filterArguments: String -> int"]
    D -- "tail / repeat / upper" --> F["asType: cast or unbox"]
    E --> G["Receiver-bound handle"]
    F --> G
    G --> H["String public API"]
    H --> I["Return value through adapter: Object"]
```

The intent here is **building adapters upfront**, not searching for methods by arbitrary names on every request. Registered operations are bounded and have pre-verified signatures.

## 3. Safe Lookup: Public APIs Instead of Deep Reflection

`MethodHandles.publicLookup()` creates a `Lookup` with minimal privileges. It finds only `public` members of `public` classes in **unconditionally exported** packages. Thus it fits well when exposing method handles to callers that should have no privileges to internal classes.

Public API example:

```java
MethodHandles.Lookup lookup = MethodHandles.publicLookup();

MethodHandle substring = lookup.findVirtual(
        String.class,
        "substring",
        MethodType.methodType(String.class, int.class));
```

`String` is a public type in package `java.lang` of module `java.base`, which is publicly exported. `substring(int)` is public. No `setAccessible(true)`, `privateLookupIn`, `--add-opens`, or `--add-exports` is needed.

Conversely, if you try to access a private field or a non-exported package, `publicLookup` will not "ignore" module encapsulation. Depending on access kind and lookup context, `findVirtual`/`findStatic` throws `IllegalAccessException` or `NoSuchMethodException`. This lesson deliberately avoids such access.

### 3.1. Choosing the Right `MethodType` During Lookup

`findVirtual` expects a `MethodType` describing the return type and **parameters declared by the method**, without the receiver. For example:

```java
MethodType.methodType(String.class, int.class)
```

describes `String.substring(int)`. However, the **resulting handle** places the receiver first:

```text
String.substring(int)  -> String
findVirtual handle     -> (String,int)String
```

If you pass `MethodType.methodType(String.class, String.class, int.class)` to `findVirtual(String.class,"substring",...)`, the lookup searches for the wrong Java signature and can throw `NoSuchMethodException`. The receiver is a *handle* parameter, not a declared *method* parameter during lookup.

## 4. Binding the Receiver: From Instance Method to Fixed-Object Invocation

After `findVirtual`, the handle has type `(String,int)String`. If the dispatcher always slices `"MethodHandle"`, we can bind the receiver:

```java
MethodHandle tail = substring.bindTo("MethodHandle");
```

Result:

```text
before bindTo: (String,int)String
after  bindTo: (int)String
```

Calling `tail` no longer requires passing the receiver string; it takes only the start index:

```java
String result = (String) tail.invokeExact(6);
System.out.println(result); // Handle
```

`bindTo` does not execute the target; it only creates a **new method handle**. The original `substring` handle keeps its old type and behavior because method handles are immutable.

### 4.1. Why Cannot `bindTo` Arbitrarily Bind Primitive Parameters?

`bindTo(Object value)` fixes only a handle's **leading reference parameter**. If the first parameter is primitive `int`, `bindTo` cannot bind it as a primitive argument; use `MethodHandles.insertArguments` instead.

Example:

```java
// tail.type() == (int)String
MethodHandle fixedTail = MethodHandles.insertArguments(
        tail, 0, 6);

// fixedTail.type() == ()String
String result = (String) fixedTail.invokeExact();
```

`insertArguments` can bind parameters at specified positions, including primitives (via compatible boxed values), rather than being limited to a leading reference parameter like `bindTo`.

### 4.2. Bound Receivers Are Not Dynamic Receivers

Once you call `bindTo("MethodHandle")`, `tail` is tied to that exact string. To slice an arbitrary string passed by the caller, **do not bind the receiver**; register a two-argument handle or design an API accepting a dynamic receiver.

This lesson binds a fixed receiver to illustrate `bindTo` and keep the dispatcher simple as a one-argument-per-operation model. In real applications, decide explicitly whether the receiver should be bound or supplied by callers.

## 5. Normalizing Multiple Signatures Into One Invocation Interface

After binding receivers, all three handles take one parameter:

| Operation | Looked-Up API | Handle After `bindTo` |
|---|---|---|
| `tail` | `String.substring(int)` | `(int)String` |
| `repeat` | `String.repeat(int)` | `(int)String` |
| `upper` | `String.toUpperCase(Locale)` | `(Locale)String` |

If the dispatcher receives an `Object` and invokes those handles directly with `invokeExact`, the call-site descriptor is `(Object)Object`, which **matches none** of the types in the table above. That is not because the runtime value is wrong, but because `invokeExact` checks static argument and return types strictly.

Deliberate solution: build an adapter **once at registration time**:

```java
MethodType generic = MethodType.methodType(
        Object.class, Object.class);

MethodHandle adapted = tail.asType(generic);

// tail.type()    == (int)String
// adapted.type() == (Object)Object
```

Now the dispatcher can invoke:

```java
Object input = Integer.valueOf(6);
Object output = (Object) adapted.invokeExact(input);
```

At the call site, the argument has static type `Object` and the return value is directly cast to `Object`. Descriptor `(Object)Object` matches **`adapter.type()`**, so `invokeExact` succeeds.

### 5.1. What Conversions Actually Happen?

The `(Object)Object → (int)String` adapter executes in steps:

1. Check whether the `Object` input can convert to `int` (e.g., unboxing `Integer`).
2. Invoke target `(int)String`.
3. Return `String` as `Object` via reference widening.

Each conversion must be permitted by `asType`. A `String` like `"6"` **is not** automatically parsed into `int`. If a caller sends `"6"` to `tail`, the adapter throws a type conversion error rather than performing `Integer.parseInt` on the application's behalf.

This separates JVM *type adaptation* from application *business conversion*.

## 6. Explicit Parameter Conversion With `filterArguments`

To let `tailFromText` accept a string index `"6"`, create a filter with signature:

```text
parseIndex(String) -> int
```

Then attach the filter in front of `tail`:

```java
MethodHandle parseIndex = MethodHandles.lookup().findStatic(
        TinyDynamicInvoker.class, "parseIndex",
        MethodType.methodType(int.class, String.class));

// tail.type() == (int)String
MethodHandle tailFromText =
        MethodHandles.filterArguments(tail, 0, parseIndex);

// tailFromText.type() == (String)String
```

When invoking `tailFromText`:

```text
String "6"  -> parseIndex(String) -> int 6
           -> String.substring(int) on bound receiver
           -> String "Handle"
```

Thus *business conversion* from string to integer is expressed as a **separate method handle with an explicit contract**, rather than pretending `asType` understands data formats.

`filterArguments(target, pos, filters...)` runs unary filters in sequence on their target positions before forwarding transformed values to the target. Each filter must return the exact type expected at the target's corresponding position; any mismatch rejects adapter construction with `IllegalArgumentException`.

Parsing `"abc"` via `Integer.parseInt` throws `NumberFormatException`. That is an **invalid input data** error, not `WrongMethodTypeException`. Keep them separate in the dispatcher's API contract.

## 7. Complete Lab: `TinyDynamicInvoker`

The example below is a standalone Java program. It uses `String`'s public API, registers a fixed set of operations, normalizes every handle to `(Object)Object`, and demonstrates both success and failure paths.

Create file `TinyDynamicInvoker.java`:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class TinyDynamicInvoker {

    // Every operation accepts one Object and returns Object.
    private static final MethodType CALL_TYPE =
            MethodType.methodType(Object.class, Object.class);

    private final Map<String, MethodHandle> operations =
            new LinkedHashMap<>();

    public void register(String name, MethodHandle handle) {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(handle, "handle");

        if (name.isBlank()) {
            throw new IllegalArgumentException("Operation name is blank");
        }
        if (handle.type().parameterCount() != 1
                || handle.type().returnType() == void.class) {
            throw new IllegalArgumentException(
                    "Only accepts handles with one parameter and a return value");
        }
        if (operations.containsKey(name)) {
            throw new IllegalArgumentException(
                    "Operation already exists: " + name);
        }

        // Normalize at registration time, not rebuilding adapters per call.
        MethodHandle adapted = handle.asType(CALL_TYPE);
        operations.put(name, adapted);
    }

    public Object call(String name, Object argument) throws Throwable {
        MethodHandle adapted = operations.get(name);
        if (adapted == null) {
            throw new IllegalArgumentException(
                    "Operation not permitted: " + name);
        }

        // Argument has static type Object; return cast is Object.
        // Call-site descriptor matches (Object)Object identically.
        return (Object) adapted.invokeExact(argument);
    }

    public static int parseIndex(String text) {
        // Explicit application-defined conversion rule.
        return Integer.parseInt(text);
    }

    @FunctionalInterface
    interface CheckedAction {
        void run() throws Throwable;
    }

    private static void expectFailure(
            String label, CheckedAction action) throws Throwable {
        try {
            action.run();
            throw new AssertionError(
                    "Scenario must fail: " + label);
        } catch (RuntimeException expected) {
            System.out.printf("%s: %s%n",
                    label, expected.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup publicApi =
                MethodHandles.publicLookup();

        // A. Look up only public methods on java.lang.String.
        MethodHandle substring = publicApi.findVirtual(
                String.class, "substring",
                MethodType.methodType(String.class, int.class));
        MethodHandle repeat = publicApi.findVirtual(
                String.class, "repeat",
                MethodType.methodType(String.class, int.class));
        MethodHandle toUpper = publicApi.findVirtual(
                String.class, "toUpperCase",
                MethodType.methodType(String.class, Locale.class));

        System.out.println("lookup substring = " + substring.type());

        // B. Bind receiver for each instance method.
        MethodHandle tail = substring.bindTo("MethodHandle");
        MethodHandle laugh = repeat.bindTo("Ha ");
        MethodHandle upper = toUpper.bindTo("chào java");

        System.out.println("bound tail       = " + tail.type());
        System.out.println("bound repeat     = " + laugh.type());
        System.out.println("bound upper      = " + upper.type());

        // C. Explicit String -> int filter.
        MethodHandle parse = MethodHandles.lookup().findStatic(
                TinyDynamicInvoker.class, "parseIndex",
                MethodType.methodType(int.class, String.class));

        MethodHandle tailFromText =
                MethodHandles.filterArguments(tail, 0, parse);
        System.out.println("filtered tail    = " + tailFromText.type());

        // D. Register allowlist and normalize to (Object)Object.
        TinyDynamicInvoker dispatcher = new TinyDynamicInvoker();
        dispatcher.register("tail", tail);
        dispatcher.register("repeat", laugh);
        dispatcher.register("upper", upper);
        dispatcher.register("tailFromText", tailFromText);

        System.out.println("tail        = " +
                dispatcher.call("tail", Integer.valueOf(6)));
        System.out.println("repeat      = [" +
                dispatcher.call("repeat", Integer.valueOf(3)) + "]");
        System.out.println("upper       = " +
                dispatcher.call("upper", Locale.ROOT));
        System.out.println("tailFromText= " +
                dispatcher.call("tailFromText", "6"));

        // E. Error kinds from distinct sources.
        expectFailure("unknown operation", () -> {
            dispatcher.call("notRegistered", 6);
        });
        expectFailure("String is not parsed by asType to int", () -> {
            dispatcher.call("tail", "6");
        });
        expectFailure("NumberFormatException from filter", () -> {
            dispatcher.call("tailFromText", "abc");
        });
        expectFailure("substring index out of range", () -> {
            dispatcher.call("tail", Integer.valueOf(200));
        });
        expectFailure("repeat receives negative count", () -> {
            dispatcher.call("repeat", Integer.valueOf(-1));
        });

        // F. Binding receiver differs from fixing a primitive parameter.
        MethodHandle startAt6 =
                MethodHandles.insertArguments(tail, 0, 6);
        String fromNoArgHandle =
                (String) startAt6.invokeExact();
        System.out.println("insertArguments = " + fromNoArgHandle);

        // G. A direct exact invocation requires signature (int)String.
        String direct = (String) tail.invokeExact(6);
        System.out.println("direct exact    = " + direct);
    }
}
```

Run on Java 18 or a modern JDK:

```text
java TinyDynamicInvoker.java
```

Typical output:

```text
lookup substring = (String,int)String
bound tail       = (int)String
bound repeat     = (int)String
bound upper      = (Locale)String
filtered tail    = (String)String
tail        = Handle
repeat      = [Ha Ha Ha ]
upper       = CHÀO JAVA
tailFromText= Handle
unknown operation: IllegalArgumentException
String is not parsed by asType to int: ClassCastException
NumberFormatException from filter: NumberFormatException
substring index out of range: StringIndexOutOfBoundsException
repeat receives negative count: IllegalArgumentException
insertArguments = Handle
direct exact    = Handle
```

The exception class names in the example isolate error sources. Do not assert exact message text or stack traces across JDK releases; verify exception types and contracts. If you change the bound receiver string, update passed indices to stay within bounds.

### 7.1. Why Does `register` Check Arity?

The dispatcher intentionally enforces a uniform signature:

```text
(Object)Object
```

Therefore every registered handle must accept **one parameter**. For example, an unbound `(String,int)String` handle still has two parameters and is incompatible with this dispatcher. `asType` never adds or removes parameters arbitrarily. Checking `parameterCount()` catches design errors early.

The demo class also requires a non-`void` return type because callers expect an `Object` return value. You can design another dispatcher supporting `void`, multiple parameters, or async results, provided those rules are part of the contract before extending.

### 7.2. Why Call `invokeExact` After Using `asType`?

The dispatcher does not rely on implicit conversion at each `invokeExact`. It builds an adapter with exact type `(Object)Object` at registration time. When handling requests, `adapted.invokeExact(argument)` compiles with an `Object` argument and `Object` return cast, making it an **exact call to the adapter**.

Conversions `Object → int` or `Object → Locale` happen **inside the `asType` adapter** before the target executes. That is the critical difference between "`invokeExact` auto-casts types" (false) and "exact invocation of an adapter encapsulating conversion steps" (true).

## 8. Conversion Matrix: Which API Performs Which Step?

| Operation Chain | Type Before | Type After | Who Performs the Conversion? |
|---|---|---|---|
| `findVirtual(String.substring(int))` | Java signature taking `int` | `(String,int)String` | `Lookup` prepends receiver to handle |
| `bindTo("MethodHandle")` | `(String,int)String` | `(int)String` | `bindTo` fixes reference receiver |
| `filterArguments(tail,0,parse)` | `(int)String` | `(String)String` | `parseIndex` filter converts string to int |
| `asType((Object)Object)` on `tail` | `(int)String` | `(Object)Object` | Adapter casts/unboxes input and widens return |
| `asType((Object)Object)` on `upper` | `(Locale)String` | `(Object)Object` | Adapter casts `Object` input to `Locale` |
| `asType((Object)Object)` on `tailFromText` | `(String)String` | `(Object)Object` | Adapter casts `Object → String`; filter parses next |
| `invokeExact(argument)` in dispatcher | `(Object)Object` | `(Object)Object` | Exact matching; no call-site adaptation |
| `insertArguments(tail,0,6)` | `(int)String` | `()String` | Fixes a primitive argument |

Even though conversions are assembled out of `MethodHandle`s, **the input data contract** still belongs to the application. Never use `asType` as a JSON parser, business authorization check, or numeric string parser.

## 9. Error Categories to Handle Separately

A diagnosable dynamic invoker must separate errors occurring at **lookup**, **adapter construction**, **conversion**, and **target method execution**.

| Phase | Example Error | Meaning |
|---|---|---|
| Lookup | `NoSuchMethodException` | Wrong name, parameter types, or return type when looking up member |
| Lookup | `IllegalAccessException` | Lookup lacks member/module access under Java rules |
| Bind receiver | `ClassCastException` or binding-related error | Bound value incompatible with leading reference parameter type |
| Build adapter | `WrongMethodTypeException`/`IllegalArgumentException` depending on API and transform | Invalid conversion request or incompatible filter composition |
| Exact call | `WrongMethodTypeException` | Call-site descriptor differs from invoked handle's `MethodHandle.type()` |
| Conversion | `ClassCastException` | `Object` argument cannot cast/unbox to target type |
| Conversion | `NullPointerException` | Attempted to unbox `null` into a primitive |
| Application filter | `NumberFormatException` | `parseIndex` could not parse numeric string |
| Target | `StringIndexOutOfBoundsException` | `substring` received out-of-range index |
| Target | `IllegalArgumentException` | `String.repeat` rejected negative repeat count |
| Dispatcher | `IllegalArgumentException` with app-defined message | Operation missing from allowlist or duplicate name |

Never catch every `Throwable` and return a generic "method not found" error—that hides data bugs, target defects, and serious `Error`s. When exposing over HTTP/RPC, map input validation failures to appropriate responses, while catching lookup/adapter configuration bugs at bootstrap and logging them as integration errors.

### 9.1. No Automatic `InvocationTargetException`

Core Reflection `Method.invoke` wraps target-method exceptions in `InvocationTargetException`. By contrast, `MethodHandle.invokeExact` and `invoke` let target exceptions pass through under the `throws Throwable` contract, without wrapping in `InvocationTargetException`. Thus `NumberFormatException` from the filter or `StringIndexOutOfBoundsException` from the target in this lab is the original exception directly.

### 9.2. `asType` Does Not Guarantee Every Conversion Is Valid

`asType` supports only conversions specified by Javadoc (such as certain reference casts, boxing/unboxing, and primitive widening), never parsing numbers from strings or performing domain conversions. `String "6"` is not an `Integer`; to accept it, use an explicit parser/filter like `tailFromText`.

## 10. `invoke` vs. `invokeExact` in the Same Lab

Starting from `tail.type() == (int)String`, a valid exact call is:

```java
String result = (String) tail.invokeExact(6);
```

With `invoke`, the call site can use different types and the JVM attempts adaptation as if via `asType`:

```java
Integer boxed = Integer.valueOf(6);
Object result = tail.invoke(boxed);
```

Here the call site has descriptor `(Integer)Object`, differing from `(int)String`, yet adaptation unboxes `Integer → int` and widens `String → Object`. Do not extrapolate that `invoke` will parse `"6"` or drop all constraints.

**Why did the lab use `asType` at registration?** Because doing so publishes the dispatcher's uniform signature upfront, allows asserting `adapted.type()`, reuses the adapter, and avoids per-call-site type negotiation. For a single isolated call with a known signature, `invoke` remains a valid API.

## 11. Access Rights and Designing the Operation Allowlist

`publicLookup` has narrower privileges than `MethodHandles.lookup()` in many scenarios, yet **a public method can still have side effects**. Public APIs can mutate state, make network calls, or write data. Therefore permit only operations vetted by the application.

In the lab, the registry holds only `tail`, `repeat`, `upper`, and `tailFromText`. Callers pick a name from that allowlist; they **cannot** pass arbitrary class names, method names, or `MethodType`s for runtime lookup.

Principles to maintain when bringing this pattern into larger systems:

1. Build and validate handles at startup rather than per request.
2. Constrain the operation list, caller permissions, and argument types per operation.
3. With `publicLookup`, rely solely on officially exported public APIs; never try accessing `jdk.internal.*` or private fields.
4. Never assume every public method is "safe to expose externally."
5. Validate values such as substring indices, repeat counts, and valid locales before invoking targets.
6. Never log tokens, secrets, or sensitive state inside bound receivers.
7. If the dispatcher is invoked concurrently, make the registry immutable after bootstrap or synchronize updates properly.
8. Bound resource usage for inputs that can trigger heavy allocation; e.g., `String.repeat` with huge counts consumes significant memory.
9. Prefer clear error categories (unknown operation, invalid input, target failure) over blindly retrying exceptions.
10. Test on the target JDK and deployment module/classpath layout.

`MethodHandle` is a typed invocation mechanism, **not a security boundary** replacing application authentication or authorization.

## 12. Deliberate Design Extensions

The single-argument `(Object)Object` model is simple yet does not cover every problem. Valid extension directions include:

### 12.1. Keeping the Receiver Dynamic

Do not call `bindTo` on `String.substring(int)`. The handle has type `(String,int)String`, so the dispatcher must accept both receiver and index:

```java
MethodHandle substring = MethodHandles.publicLookup()
        .findVirtual(String.class, "substring",
                MethodType.methodType(String.class, int.class));

String result = (String) substring.invokeExact("MethodHandle", 6);
```

When normalizing, you can build a `(Object,Object)Object` adapter, provided both arguments and their conversions are explicitly designed. Never register a two-parameter handle into a single-argument dispatcher.

### 12.2. Using `insertArguments` to Bind Non-Receiver Parameters

With `tail.type() == (int)String`, you can fix index `6`:

```java
MethodHandle fixed = MethodHandles.insertArguments(tail, 0, 6);
String result = (String) fixed.invokeExact();
```

When binding an existing reference receiver at position 0, `bindTo` is more intuitive. When binding primitives or parameters at other positions, `insertArguments` provides the right mechanism.

### 12.3. Normalizing Dynamic Inputs With Contracted Converters

If accepting string inputs, do not force callers to send `Integer` just because `asType` unboxes. Write filters like `parseIndex`, add range validation, and enforce an explicit error policy. Adapters such as `filterArguments` make conversion paths part of the *handle structure*, instead of relying on implicit casts and scattered conditionals.

### 12.4. When Do You Not Need a Dispatcher?

If there are only one or two public methods with known signatures, regular Java calls or a clean interface are usually simpler and more readable. A `MethodHandle` dispatcher pays off when operations are configured dynamically, typed adapters are composed, or frameworks integrate dynamically—not as a default replacement for normal method calls.

## 13. Verification Checklist

Use this checklist after reading or extending the lab:

- [ ] Lookup accesses only public members of public types in exported packages.
- [ ] `findVirtual` receives a `MethodType` describing the **declared method signature**, without inserting the receiver during lookup.
- [ ] Handles returned from `findVirtual` place the receiver as the first parameter.
- [ ] `bindTo` fixes the reference receiver and returns a new handle with one fewer parameter.
- [ ] `asType` creates an adapter whose `type()` is exactly `(Object)Object`.
- [ ] The dispatcher casts the return to `(Object)` right on `invokeExact` so the call site matches the adapter.
- [ ] `filterArguments` converts `String → int` before `substring` is called.
- [ ] Input `"6"` sent to plain `tail` fails; sent to `tailFromText`, it succeeds.
- [ ] Unknown operations are blocked by the allowlist.
- [ ] Format errors, type-conversion errors, and target errors are kept distinct.
- [ ] No internal APIs, no `--add-opens` flags, and no reflection permission bypasses are used.
- [ ] Registry state and bound receiver data are managed for application concurrency and security needs.

## 14. Self-Check Exercises

1. Why can `publicLookup` find `String.substring(int)` yet cannot access an arbitrary private field in the application?
2. Why does `findVirtual(String.class, "substring", MethodType.methodType(String.class, int.class))` produce a `(String,int)String` handle?
3. After `substring.bindTo("MethodHandle")`, what type does the handle have?
4. When calling `tail.invokeExact(Integer.valueOf(6))` with a `String` return cast, why does `WrongMethodTypeException` occur?
5. Why does `asType((Object)Object)` allow the dispatcher to accept an `Integer` even though the target actually expects `int`?
6. Why does `asType` not automatically turn `"6"` into `6`?
7. What signature does `filterArguments(tail,0,parseIndex)` produce?
8. If the parser receives `"abc"`, does the thrown exception belong to the conversion layer or the target layer?
9. Why is `bindTo` unsuitable for binding a leading primitive parameter, and how does `insertArguments` help?
10. Why does `(Object) adapted.invokeExact(argument)` need the `(Object)` cast right on the invocation?
11. If `repeat` receives a negative number, does the exception come from the adapter or from `String.repeat`?
12. Why should you not allow users to pass arbitrary class/method names for `publicLookup` at runtime?
13. When an app needs to support multiple parameters, which parts of the dispatcher must be redesigned?
14. Why does a receiver-bound method handle differ from a handle accepting a dynamic receiver?

**Completion criteria:** you can independently build a public-API dispatcher, read and explain `MethodHandle.type()` before and after `bindTo`, `filterArguments`, and `asType`, invoke a `(Object)Object` adapter exactly, classify errors cleanly, and evaluate design boundaries.

## 15. Official References

- [MethodHandles — Java SE 18](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/invoke/MethodHandles.html): `publicLookup`, `filterArguments`, `insertArguments`, and handle combinators.
- [MethodHandles.Lookup — Java SE 18](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `findVirtual`, `findStatic`, and lookup privilege contracts.
- [MethodHandle — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html): `type`, `bindTo`, `asType`, `invokeExact`, `invoke`, and conversions.
- [MethodHandles — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): `filterArguments` and `insertArguments` contracts on modern JDKs.
- [MethodType — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodType.html): typed signatures and `methodType` factory.
- [String — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): `substring`, `repeat`, and `toUpperCase(Locale)` public APIs used in the lab.
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Java 18 context, distinguishing `MethodHandle` inside Core Reflection's implementation from the APIs taught here.
