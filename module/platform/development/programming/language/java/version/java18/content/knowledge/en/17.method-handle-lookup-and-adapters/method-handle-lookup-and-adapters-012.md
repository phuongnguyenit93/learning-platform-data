# `filterArguments()` and `filterReturnValue()`: Chaining Input or Output Transformation Steps

## 1. Goal: Building Pipelines From Small MethodHandles

In Java 18 and modern JDKs, `MethodHandle` is not only for looking up and invoking methods via `Lookup`. You can also **compose multiple handles into a single adapter** while maintaining a strict static type contract. Two core combinators are:

- `MethodHandles.filterArguments(target, pos, filters...)`: transforms **incoming arguments** before forwarding them to `target`.
- `MethodHandles.filterReturnValue(target, filter)`: invokes `target` first, takes its return value (if any), and passes it through another handle to **transform the result**.

Example: an application receives an item SKU and quantity from a form as strings, whereas business logic requires `(String, int) -> String`. We want:

```text
raw SKU: "  pear  " ── normalize(String)->String ──┐
                                              ├── createOrder(String,int)->String
raw qty: "003"      ── parse(String)->int ─────┘
                                                      │
                                                      ▼
                                              wrap(String)->String
                                                      │
                                                      ▼
                                                 "<PEAR x 3>"
```

There is no need to modify `createOrder`'s implementation, write a custom proxy class for every conversion pair, or use `Method.invoke` reflection at every step. The combinators produce a new `MethodHandle` whose `MethodType` matches the actual input and output data.

**After this lesson, you should be able to:**

1. Read and predict the `MethodType` of the target, each filter, and the final adapter.
2. Use `filterArguments` with `pos` and a list of unary filters; verify filters execute **left to right**.
3. Use `filterReturnValue` to transform a `String` result into `String`, `int`, or `void`.
4. Handle the special case of a `void`-returning target using a **zero-argument** output filter.
5. Understand why a `null` element inside `filters` acts as identity, while filters with wrong arity or return type are rejected.
6. Distinguish **adapter-assembly** errors (`IllegalArgumentException`) from **adapter-invocation** errors (such as `NumberFormatException` or `WrongMethodTypeException`).
7. Verify execution order and pipeline short-circuiting when a filter throws an exception, using supported public APIs.

This lesson belongs to the **Lookup and Adapters** group in the Java 18 chapter. The rules follow the `java.lang.invoke.MethodHandles` contract in force on Java SE 25, without relying on JDK-internal tricks or legacy APIs.

## 2. Type Contract of `filterArguments()`

Let the target be `T`, with type:

```text
T: (A0, A1, A2, ...) -> R
```

Suppose we choose `pos = 1` and have two filters:

```text
F0: (B1) -> A1
F1: (B2) -> A2
```

The resulting adapter has type:

```text
adapter: (A0, B1, B2, ...) -> R

adapter(a0, b1, b2, ...)
    = T(a0, F0(b1), F1(b2), ...)
```

**Mandatory type relationships:**

- Every **non-null** filter must accept **exactly one parameter**.
- Each filter's return type must **match identically** the corresponding parameter type of `target`; for example, a filter returning `int` for a target expecting `int`—do not substitute `Integer` and expect auto-boxing.
- The filter's parameter type becomes the parameter type at the corresponding position of the **new adapter**.
- Unfiltered parameters and **the target's return type** remain unchanged.
- Filters apply to **contiguous positions** starting at `pos`; position 0 is the `MethodHandle`'s first parameter, not necessarily the first parameter seen in Java source (for virtual method handles, the receiver also occupies a position).
- With multiple filters, preprocessing executes **from left to right**.

### 2.1. Concrete Example

```java
// Target: (String,int)String
MethodHandle createOrder = lookup.findStatic(
    Demo.class, "createOrder",
    MethodType.methodType(String.class, String.class, int.class));

// Filter 0: (String)String
MethodHandle normalize = lookup.findStatic(
    Demo.class, "normalizeSku",
    MethodType.methodType(String.class, String.class));

// Filter 1: (String)int
MethodHandle parse = lookup.findStatic(
    Demo.class, "parseQuantity",
    MethodType.methodType(int.class, String.class));

// New adapter: (String,String)String
MethodHandle inputAdapter =
    MethodHandles.filterArguments(createOrder, 0, normalize, parse);
```

Here `normalize` accepts a raw SKU string and returns a normalized SKU string for parameter 0. `parse` accepts a raw quantity string and returns an `int` for parameter 1. Thus `inputAdapter` accepts **two strings**, while `createOrder` still receives `String` and `int` as before.

Importantly, this composition does not mutate `createOrder`. Every `MethodHandle` has an immutable type; the combinator returns **a new handle** with a new type.

### 2.2. Role of `pos` and `null` Filters

| Composition for Target `(String,int)String` | Adapter Type | Meaning |
| --- | --- | --- |
| `filterArguments(target, 0, normalize, parse)` | `(String,String)String` | Filter both SKU and quantity |
| `filterArguments(target, 1, parse)` | `(String,String)String` | Leave SKU untouched, convert only quantity |
| `filterArguments(target, 0, new MethodHandle[]{null, parse})` | `(String,String)String` | Identity at position 0, filter only at position 1 |
| `filterArguments(target, 0, normalize)` | `(String,int)String` | Normalize only SKU; quantity remains `int` |

`null` **is a valid element inside the `filters` array**: it represents identity at that position. If all elements are `null`, the combinator returns the original target. Conversely, passing **`null` as the `filters` array itself** is rejected with `NullPointerException`. Passing more elements than remaining parameters is also invalid, even if trailing elements are `null`.

## 3. Type Contract of `filterReturnValue()`

`MethodHandles.filterReturnValue(target, outputFilter)` invokes `target` first and forwards its return value to `outputFilter`. There are two cases.

### 3.1. Target Returns a Value

```text
target:       (A, B) -> R
outputFilter: (R)    -> S
adapter:      (A, B) -> S

adapter(a,b) = outputFilter(target(a,b))
```

The output filter must accept **exactly one parameter of type `R`**. The filter's return type may differ from `R`, and becomes the adapter's return type. Thus:

```java
// inputAdapter: (String,String)String
// wrap:         (String)String
MethodHandle display =
    MethodHandles.filterReturnValue(inputAdapter, wrap);
// display:      (String,String)String

// length:       (String)int
MethodHandle measure =
    MethodHandles.filterReturnValue(inputAdapter, length);
// measure:      (String,String)int
```

All parameters of `target` stay unchanged. `filterReturnValue` cannot alter `target`'s parameter types or reorder them.

### 3.2. Target Returns `void`

This is an intentional special case: when `target` returns `void`, the output filter must **take 0 parameters**, rather than taking a `void` value (Java has no `void` value to pass).

```text
target:       (String) -> void
outputFilter: ()       -> String
adapter:      (String) -> String
```

One use case: record an event and produce a confirmation:

```java
MethodHandle audit = lookup.findStatic(
    Demo.class, "record",
    MethodType.methodType(void.class, String.class));
MethodHandle confirmation = lookup.findStatic(
    Demo.class, "confirmation",
    MethodType.methodType(String.class));

MethodHandle confirmed =
    MethodHandles.filterReturnValue(audit, confirmation);
// confirmed: (String)String
```

Conversely, when `target` returns `String`, an output filter `(String)void` is also valid: the final adapter has return type `void`, useful for consuming or logging the result without returning a value to the caller.

### 3.3. Complete Pipeline: Inputs First, Output Last

```mermaid
flowchart LR
    A["Raw SKU: String"] --> B["normalizeSku: String → String"]
    C["Raw Qty: String"] --> D["parseQuantity: String → int"]
    B --> E["createOrder(String,int) → String"]
    D --> E
    E --> F["wrap: String → String"]
    F --> G["Result: String"]
```

The guaranteed execution order is: **input filters left to right → target → output filter**. If an input filter throws an exception, downstream steps do not run. If the target throws an exception, the output filter does not run. Combinators neither swallow exceptions nor retry automatically.

## 4. Complete Java Example: `FilterPipelineLab`

Create a single file `FilterPipelineLab.java`. This is a self-contained hands-on program: it uses `MethodHandles.lookup().findStatic(...)` to obtain handles to static methods in the same class, composes adapters, checks types, and records invocation order.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public final class FilterPipelineLab {
    private static final List<String> EVENTS = new ArrayList<>();

    private static void log(String stage) {
        EVENTS.add(stage);
    }

    // Input filter 0: (String)String.
    private static String normalizeSku(String raw) {
        log("normalize");
        String result = raw.strip().toUpperCase(Locale.ROOT);
        if (result.isEmpty()) {
            throw new IllegalArgumentException("SKU cannot be blank");
        }
        return result;
    }

    // Input filter 1: (String)int.
    private static int parseQuantity(String raw) {
        log("parse");
        int result = Integer.parseInt(raw.strip());
        if (result <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        return result;
    }

    // Business target: (String,int)String.
    private static String createOrder(String sku, int quantity) {
        log("target");
        return sku + " x " + quantity;
    }

    // Output filters: same String input, different return types.
    private static String wrap(String value) {
        log("wrap");
        return "<" + value + ">";
    }

    private static int length(String value) {
        log("length");
        return value.length();
    }

    private static void observe(String value) {
        log("observe");
    }

    // Void target and zero-argument output filter.
    private static void record(String text) {
        log("record");
    }

    private static String confirmation() {
        log("confirmation");
        return "ACK";
    }

    // Two methods intentionally having invalid MethodTypes for composition.
    private static String stringify(int number) {
        return Integer.toString(number);
    }

    private static String combine(String first, String second) {
        return first + second;
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void typeIs(MethodHandle handle, MethodType expected) {
        check(handle.type().equals(expected),
                "Wrong MethodType: actual=" + handle.type()
                        + ", expected=" + expected);
    }

    private static void traceIs(String... expected) {
        List<String> expectedEvents = Arrays.asList(expected);
        check(EVENTS.equals(expectedEvents),
                "Wrong call order: actual=" + EVENTS
                        + ", expected=" + expectedEvents);
        EVENTS.clear();
    }

    @FunctionalInterface
    private interface CheckedAction {
        void run() throws Throwable;
    }

    private static void expectIllegalArgument(
            String caseName, CheckedAction action) throws Throwable {
        check(EVENTS.isEmpty(), "Must reset trace before type-error test");
        try {
            action.run();
            throw new AssertionError(
                    "Missing IllegalArgumentException: " + caseName);
        } catch (IllegalArgumentException expected) {
            check(EVENTS.isEmpty(),
                    "Target/filter must not run on invalid adapter assembly");
            System.out.println("EXPECTED IAE: " + caseName);
        }
    }

    private static void expectNullPointer(
            String caseName, CheckedAction action) throws Throwable {
        check(EVENTS.isEmpty(), "Must reset trace before null test");
        try {
            action.run();
            throw new AssertionError("Missing NullPointerException: " + caseName);
        } catch (NullPointerException expected) {
            check(EVENTS.isEmpty(), "Filter must not run during adapter assembly");
            System.out.println("EXPECTED NPE: " + caseName);
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle target = lookup.findStatic(
                FilterPipelineLab.class, "createOrder",
                MethodType.methodType(
                        String.class, String.class, int.class));

        MethodHandle normalize = lookup.findStatic(
                FilterPipelineLab.class, "normalizeSku",
                MethodType.methodType(String.class, String.class));

        MethodHandle parse = lookup.findStatic(
                FilterPipelineLab.class, "parseQuantity",
                MethodType.methodType(int.class, String.class));

        MethodHandle wrap = lookup.findStatic(
                FilterPipelineLab.class, "wrap",
                MethodType.methodType(String.class, String.class));

        MethodHandle length = lookup.findStatic(
                FilterPipelineLab.class, "length",
                MethodType.methodType(int.class, String.class));

        MethodHandle observe = lookup.findStatic(
                FilterPipelineLab.class, "observe",
                MethodType.methodType(void.class, String.class));

        MethodHandle record = lookup.findStatic(
                FilterPipelineLab.class, "record",
                MethodType.methodType(void.class, String.class));

        MethodHandle confirmation = lookup.findStatic(
                FilterPipelineLab.class, "confirmation",
                MethodType.methodType(String.class));

        MethodHandle stringify = lookup.findStatic(
                FilterPipelineLab.class, "stringify",
                MethodType.methodType(String.class, int.class));

        MethodHandle combine = lookup.findStatic(
                FilterPipelineLab.class, "combine",
                MethodType.methodType(
                        String.class, String.class, String.class));

        typeIs(target, MethodType.methodType(
                String.class, String.class, int.class));
        typeIs(normalize, MethodType.methodType(
                String.class, String.class));
        typeIs(parse, MethodType.methodType(
                int.class, String.class));

        // A. Two adjacent input filters, running left to right.
        MethodHandle input = MethodHandles.filterArguments(
                target, 0, normalize, parse);
        typeIs(input, MethodType.methodType(
                String.class, String.class, String.class));

        MethodHandle display = MethodHandles.filterReturnValue(input, wrap);
        typeIs(display, MethodType.methodType(
                String.class, String.class, String.class));

        String rendered = (String) display.invokeExact("  pear  ", "003");
        check("<PEAR x 3>".equals(rendered), "Wrong pipeline result");
        traceIs("normalize", "parse", "target", "wrap");

        // B. Change output from String to int; keep input types intact.
        MethodHandle measure = MethodHandles.filterReturnValue(input, length);
        typeIs(measure, MethodType.methodType(
                int.class, String.class, String.class));

        int size = (int) measure.invokeExact(" pear ", "003");
        check(size == 8, "Wrong length of string PEAR x 3");
        traceIs("normalize", "parse", "target", "length");

        // C. pos=1: transform only quantity, SKU skips normalize.
        MethodHandle onlyQuantity =
                MethodHandles.filterArguments(target, 1, parse);
        typeIs(onlyQuantity, MethodType.methodType(
                String.class, String.class, String.class));

        String rawSku = (String) onlyQuantity.invokeExact("raw", "4");
        check("raw x 4".equals(rawSku), "pos=1 must keep SKU untouched");
        traceIs("parse", "target");

        // D. null element: identity at position 0, parse at position 1.
        MethodHandle identityAtZero = MethodHandles.filterArguments(
                target, 0, new MethodHandle[]{null, parse});
        typeIs(identityAtZero, MethodType.methodType(
                String.class, String.class, String.class));

        String kept = (String) identityAtZero.invokeExact("plain", "5");
        check("plain x 5".equals(kept), "null filter must preserve SKU");
        traceIs("parse", "target");

        // E. String target -> String->void output filter.
        MethodHandle observed =
                MethodHandles.filterReturnValue(input, observe);
        typeIs(observed, MethodType.methodType(
                void.class, String.class, String.class));
        observed.invokeExact("  plum ", "9");
        traceIs("normalize", "parse", "target", "observe");

        // F. void target -> ()String output filter.
        MethodHandle confirmed =
                MethodHandles.filterReturnValue(record, confirmation);
        typeIs(confirmed, MethodType.methodType(
                String.class, String.class));
        String ack = (String) confirmed.invokeExact("submitted");
        check("ACK".equals(ack), "Wrong result after void target");
        traceIs("record", "confirmation");

        // G. Exception in input filter halts the entire pipeline.
        try {
            String ignored =
                    (String) display.invokeExact(" pear ", "not-a-number");
            throw new AssertionError("Should fail with number format error");
        } catch (NumberFormatException expected) {
            traceIs("normalize", "parse");
        }

        // H. No auto-adaptation in filterArguments: use explicit asType.
        MethodHandle parseObject = parse.asType(
                MethodType.methodType(int.class, Object.class));
        MethodHandle objectInput =
                MethodHandles.filterArguments(target, 1, parseObject);
        typeIs(objectInput, MethodType.methodType(
                String.class, String.class, Object.class));

        Object rawCount = "7";
        String wider = (String) objectInput.invokeExact("RAW", rawCount);
        check("RAW x 7".equals(wider), "Wrong asType for Object input");
        traceIs("parse", "target");

        // I. Invalid filter shapes rejected IMMEDIATELY AT ADAPTER ASSEMBLY.
        expectIllegalArgument("filter accepts two inputs", () ->
                MethodHandles.filterArguments(target, 0, combine));

        expectIllegalArgument("filter return String but target needs int", () ->
                MethodHandles.filterArguments(target, 1, stringify));

        expectIllegalArgument("position out of range", () ->
                MethodHandles.filterArguments(target, 2, parse));

        expectIllegalArgument("return filter expects int, target returns String",
                () -> MethodHandles.filterReturnValue(target, stringify));

        expectIllegalArgument("void target requires zero-argument output filter",
                () -> MethodHandles.filterReturnValue(record, wrap));

        // J. Null filters array differs from null filter element.
        expectNullPointer("null filters array", () ->
                MethodHandles.filterArguments(
                        target, 0, (MethodHandle[]) null));
        expectNullPointer("null return filter", () ->
                MethodHandles.filterReturnValue(target, null));

        // K. invokeExact requires exact call-site return type too.
        try {
            display.invokeExact(" pear ", "3"); // Call site returns void.
            throw new AssertionError("Should throw WrongMethodTypeException");
        } catch (WrongMethodTypeException expected) {
            traceIs();
        }

        // Combinators never mutate the given target.
        typeIs(target, MethodType.methodType(
                String.class, String.class, int.class));
        check(EVENTS.isEmpty(), "No leftover events");

        System.out.println("PASS: input filters run left-to-right");
        System.out.println("PASS: return filter runs after target");
        System.out.println("PASS: output type String/int/void");
        System.out.println("PASS: null element is identity");
        System.out.println("PASS: void target uses zero-arg return filter");
        System.out.println("PASS: filter failure stops downstream work");
        System.out.println("PASS: invalid adapter types rejected at composition");
        System.out.println("PASS: invokeExact requires adapted MethodType");
    }
}
```

### 4.1. Why Does the Program Use `invokeExact` and Specific Casts?

`MethodHandle` invocations are **signature-polymorphic** at the call site. `invokeExact` requires the entire call-site descriptor to match `handle.type()`, including the return type.

Therefore the test assertions are written with matching return contexts:

```java
String text = (String) display.invokeExact("pear", "3");  // returns String
int n = (int) measure.invokeExact("pear", "3");           // returns int
observed.invokeExact("pear", "3");                        // returns void
```

If you write `display.invokeExact("pear", "3");` as an expression statement, the call site expects return type `void`; since the handle returns `String`, `WrongMethodTypeException` occurs **before the pipeline runs**. That is a different issue from a mismatched filter signature during adapter assembly.

### 4.2. How Are Execution Order and Side Effects Tested?

`normalizeSku`, `parseQuantity`, `createOrder`, `wrap`, `length`, `record`, and `confirmation` all record events into `EVENTS`. `traceIs(...)` asserts the exact event sequence and clears the log before the next test case.

For example, with two input filters and one output filter:

```text
normalize → parse → target → wrap
```

With invalid quantity input, `parseQuantity` throws `NumberFormatException`, so the trace contains only:

```text
normalize → parse
```

Neither `target` nor `wrap` runs after the failure. This verifies both invocation order and that combinators **do not swallow exceptions** or continue running downstream steps.

## 5. Compiling, Running, and Interpreting Results

Save the entire class from section 4 as `FilterPipelineLab.java`. No dependencies beyond `java.base`, Gradle, Maven, or internal module access are needed.

### Windows PowerShell

```powershell
java -version
javac --release 18 FilterPipelineLab.java
java FilterPipelineLab
```

### Bash / Linux / macOS

```bash
java -version
javac --release 18 FilterPipelineLab.java
java FilterPipelineLab
```

`--release 18` ensures the example uses only APIs and language features available in Java 18. You can run the `.class` file on any JDK 18 or later, provided the runtime supports the class file and compiled APIs. Do not use `-source` without `-target` to "simulate" an older API if you are genuinely testing Java 18 compatibility.

### Expected Console Output

```text
EXPECTED IAE: filter accepts two inputs
EXPECTED IAE: filter return String but target needs int
EXPECTED IAE: position out of range
EXPECTED IAE: return filter expects int, target returns String
EXPECTED IAE: void target requires zero-argument output filter
EXPECTED NPE: null filters array
EXPECTED NPE: null return filter
PASS: input filters run left-to-right
PASS: return filter runs after target
PASS: output type String/int/void
PASS: null element is identity
PASS: void target uses zero-arg return filter
PASS: filter failure stops downstream work
PASS: invalid adapter types rejected at composition
PASS: invokeExact requires adapted MethodType
```

If any assertion fails, the program throws `AssertionError` instead of printing all PASS lines. The `EXPECTED IAE` and `EXPECTED NPE` lines are **deliberately verified negative cases**, not unhandled errors in the lab.

### Matrix of Tested Pipelines

| Adapter | Target/Filter Types | Resulting Adapter Type | Output / Trace |
| --- | --- | --- | --- |
| `input` | target `(String,int)String`; filters `(String)String` and `(String)int` | `(String,String)String` | `normalize → parse → target` |
| `display` | `input` then `(String)String` | `(String,String)String` | `<PEAR x 3>`, adds final `wrap` |
| `measure` | `input` then `(String)int` | `(String,String)int` | `8`, adds final `length` |
| `onlyQuantity` | target, `pos=1`, `(String)int` | `(String,String)String` | Keeps SKU intact, only `parse → target` |
| `identityAtZero` | target, `pos=0`, `null` and `(String)int` | `(String,String)String` | `null` runs no filter; only `parse → target` |
| `observed` | `input` then `(String)void` | `(String,String)void` | `normalize → parse → target → observe` |
| `confirmed` | `record(String)void` then `confirmation()String` | `(String)String` | `record → confirmation`, returns `ACK` |

Note that `<PEAR x 3>` includes `<` and `>` added by `wrap`. Those angle brackets do not appear in the target's return value, making the final transformation step easy to spot.

## 6. Reading Type Transformations Step by Step

### 6.1. From a String/int Target to a String/String Adapter

Read the signatures directly without even running the code:

```text
createOrder  : (String, int) -> String
normalizeSku : (String)     -> String
parseQuantity: (String)     -> int

filterArguments(createOrder, 0, normalizeSku, parseQuantity)
             : (String, String) -> String
```

The second parameter changed from `int` to `String` on the **adapter**, because `parseQuantity` accepts `String`. Yet `createOrder` never changed its signature and still receives the `int` returned by the filter.

### 6.2. `filterReturnValue` Changes Only the Final Result

```text
input            : (String, String) -> String
wrap             : (String) -> String
filterReturnValue: (String, String) -> String

length           : (String) -> int
filterReturnValue: (String, String) -> int

observe          : (String) -> void
filterReturnValue: (String, String) -> void
```

In all three cases, **the parameter list stays unchanged**. That makes multi-stage composition clean: input filters normalize data, a target performs business logic, and an output filter decides the API's return type.

### 6.3. A `void` Target Flips `filterReturnValue`'s Role

```text
record        : (String) -> void
confirmation  : () -> String
confirmed     : (String) -> String
```

There is no `void` value to feed into a filter, so the final filter is a **zero-argument** function. This requirement is checked **right when calling `filterReturnValue`**, before invoking the target.

If you want to keep a `void` return and merely run a post-action, a zero-argument `()void` filter is also valid.

### 6.4. Filters Are Not Automatic Converters

`filterArguments` does not bridge differences between `int` and `Integer`, or `String` and `Object`. Type checks run at adapter assembly:

```java
// target has second parameter int.
// stringify has type (int)String: String return does not match int.
MethodHandles.filterArguments(target, 1, stringify);
// IllegalArgumentException at adapter assembly.
```

To intentionally accept a wider type, apply an explicit adapter first:

```java
// parse has type (String)int.
MethodHandle parseObject = parse.asType(
        MethodType.methodType(int.class, Object.class));

// parseObject accepts Object, casting internally to String.
MethodHandle acceptsObject = MethodHandles.filterArguments(
        target, 1, parseObject);

// acceptsObject has type (String,Object)String.
```

`asType` has its own conversion rules and can still fail at construction or invocation when a conversion is invalid. Never confuse **the filter return type having to match the target parameter identically** with `asType` producing a new validly typed filter.

## 7. Distinguishing Similar Combinators

| Combinator | Attachment Point | Filter Shape | Primary Purpose |
| --- | --- | --- | --- |
| `filterArguments(target, pos, filters...)` | Before target, on contiguous parameter positions | Each filter takes **one parameter** and returns the matching parameter type | Independently normalize/parse individual arguments |
| `filterReturnValue(target, filter)` | After target | One parameter if target returns a value; zero parameters if target returns `void` | Format, transform, or consume return value |
| `collectArguments(target, pos, filter)` | Before target | Filter may take multiple arguments, returning a value for one parameter or performing a side effect | Combine multiple arguments into one value for target |
| `foldArguments(target, combiner)` | Before target | Combiner operates over parameters per fold contract | Insert a computation derived from existing arguments |
| `asType(newType)` | Creates a `MethodType`-converting adapter | Takes no separate filter | Adapt parameter and return types via allowed conversions |

If a preprocessing step needs **two inputs** at once, such as `(String first, String last) -> FullName`, do not force it into `filterArguments` (which takes unary filters). `collectArguments` or another composition fits better depending on the parameter graph you want.

Conversely, when you only want to apply a single unary formatter to the target's return value, `filterReturnValue` is much more direct than writing a wrapper method that calls the target and manually transforms its output.

### 7.1. Filter Positions on Virtual Method Handles

With `Lookup.findVirtual`, the receiver is **the `MethodHandle`'s first parameter**. For instance:

```java
MethodHandle concat = MethodHandles.lookup().findVirtual(
        String.class,
        "concat",
        MethodType.methodType(String.class, String.class));

// concat.type() = (String receiver, String suffix)String
```

`pos=0` filters the `String` receiver; `pos=1` filters the suffix. Do not count `pos` using only the parameter list visible in the instance method declaration while forgetting that the receiver becomes a handle argument.

### 7.2. A `null` Element Means Identity, Not a `null` Value

```java
MethodHandle partial = MethodHandles.filterArguments(
        target, 0, new MethodHandle[]{null, parse});
```

Here `null` means **no filter at position 0**. It does not pass `null` into the target, replace `String` with `null`, or invoke a "null MethodHandle." Whatever value the caller passes at position 0 flows straight to the target untouched.

To fix a parameter to `null` or a specific literal, use **argument binding** such as `insertArguments`; that is not what `null` inside `filters` means.

## 8. Common Errors and How to Diagnose Them

### 8.1. `IllegalArgumentException` When Creating Adapters

`IllegalArgumentException` from `filterArguments` or `filterReturnValue` typically occurs **before the target is invoked**, because the signatures cannot compose.

| Case | Why Invalid |
| --- | --- |
| Input filter takes 0 or 2 parameters | `filterArguments` requires a **unary** filter per parameter |
| Input filter returns `String` yet target expects `int` | Return type does not match target parameter type identically |
| `pos < 0` or `pos + filters.length` exceeds parameter count | Filter positions do not map to valid parameters |
| Target returns `String` yet return filter expects `int` | Output filter input type does not match target return type |
| Target returns `void` yet return filter takes a parameter | No return value to pass; filter must be zero-argument |
| Total adapter parameter count exceeds `MethodHandle` limits | Adapter cannot form a valid type |

`expectIllegalArgument` in the lab verifies the first five cases while confirming zero events in `EVENTS` when assembly fails.

**Do not fix by catching the exception and retrying the same composition:** it is a signature-design error—fix `MethodType`, `pos`, pick a different combinator, or apply an explicit `asType`.

### 8.2. `NullPointerException` When a Required Object Is Null

`filterArguments` permits **null elements** inside the `filters` array as identity, yet rejects `target == null` or **`filters` array == null**. `filterReturnValue` rejects `target == null` or `filter == null`.

```java
// Valid: one identity element.
MethodHandles.filterArguments(
        target, 0, new MethodHandle[]{null, parse});

// Invalid: the filters array itself is null.
MethodHandles.filterArguments(
        target, 0, (MethodHandle[]) null); // NullPointerException

// Invalid: output filter is null.
MethodHandles.filterReturnValue(
        target, null); // NullPointerException
```

When configuring pipelines from dynamically constructed arrays, check for `null` at **two levels**: the array reference and each element (whether identity was intended). Never accidentally leave `null` in place of a broken filter.

### 8.3. `NumberFormatException` During Filter Execution

If `parseQuantity` receives `"not-a-number"`, `NumberFormatException` comes from the filter method actually running. **This is not an adapter-assembly error.** The trace shows `normalize` and `parse` ran, while `target` and `wrap` never ran.

Likewise, if the target throws an exception, the output filter is not invoked. If the output filter throws an exception, the target has already executed; the system does not roll back earlier side effects. When atomicity or retries are needed, build transaction/exception handling at the business layer rather than expecting combinators to supply it.

### 8.4. `WrongMethodTypeException` at `invokeExact`

Once the adapter is properly assembled, callers must still invoke it matching `adapter.type()`. For example:

```java
// display.type(): (String,String)String.
String ok = (String) display.invokeExact("pear", "3");

// Runtime error: expression statement expects void return,
// whereas display returns String.
display.invokeExact("pear", "3");
```

`WrongMethodTypeException` at the call site differs from `IllegalArgumentException` during filter composition. With `invokeExact`, the type mismatch fails before the pipeline runs, so `EVENTS` stays empty.

`var result = display.invokeExact("pear", "3")` also does not infer `String` from `display.type()`: without an explicit cast at the invocation, the call site may demand `Object` under signature-polymorphic rules. Use `var result = (String) display.invokeExact("pear", "3")` to specify the exact return type.

### 8.5. Order and Side Effects of Multiple Filters

According to Javadoc, `filterArguments` runs filters left to right. However, this order **is not a transaction system**. If the first filter wrote logs, called an external API, or updated state and the second filter throws an error, side effects of the first filter are not rolled back.

Therefore:

- Prefer pure filters for data preprocessing.
- If filters have side effects, document ordering and recovery steps when a later step fails.
- Do not assume input filters always run if an `invokeExact` call site has the wrong type; the JVM can reject the call upfront.
- Do not rely on ordering across **two invocations from different threads**; the contract guarantees filter order only within **a single invocation**.

## 9. Safe Pipeline-Building Workflow in Projects

A maintainable workflow consists of:

1. **Define the target contract first.** For example `createOrder(String,int):String`; avoid forcing the target to parse every raw type.
2. **Define single-responsibility filters.** `normalizeSku(String):String`, `parseQuantity(String):int`, `wrap(String):String`.
3. **Check each handle's `MethodType`.** Use `handle.type()` and `MethodType.methodType(...)` to confirm exact types rather than guessing from variable names.
4. **Compose input filters first.** Pick `pos` by **handle parameter index**, not source parameter name.
5. **Compose the output filter last.** To change the return type, use a filter accepting the current return type.
6. **Assert the final adapter's type.** E.g., `(String,String)int` before integrating with callers.
7. **Call `invokeExact` with exact return and parameter types.** If call-site adaptation is truly required, intentionally choose `invoke` or `asType`.
8. **Test ordering, failures, and null identity.** Cover filter failure before target, target failure before output filter, and out-of-range positions.
9. **Separate composition from each invocation when sensible.** Build the adapter once for a stable configuration rather than reassembling inside an event loop, unless dynamically swapping targets is a business requirement.
10. **Respect `Lookup` access boundaries.** `findStatic`, `findVirtual`, and other lookups remain subject to `MethodHandles.Lookup` permissions. Combinators never grant access to private members of other modules.

`MethodHandle` and adapters are immutable objects convenient to reuse once constructed. The JVM can optimize their invocation paths, though you should never promise a fixed performance level or assume every composition is always inlined. For hot paths, benchmark specifically against your data shapes and target JVM.

### 9.1. When Should You Use a Regular Java Method?

If the processing flow is fixed, involves only a few steps, and needs no dynamic composition, a regular method:

```java
static String makeDisplay(String rawSku, String rawQty) {
    String sku = normalizeSku(rawSku);
    int qty = parseQuantity(rawQty);
    return wrap(createOrder(sku, qty));
}
```

is usually easier to read, debug, and maintain. Method-handle composition shines when targets or filters are chosen dynamically, a framework models pipelines via runtime types, or you need to connect with other `MethodHandle` APIs. Do not use combinators merely to replace ordinary Java calls.

## 10. Applied Exercises

### Exercise A — Shifting Filter Position

For target `(String,int)String`, predict the difference among:

```java
MethodHandles.filterArguments(target, 0, normalize);
MethodHandles.filterArguments(target, 1, parse);
MethodHandles.filterArguments(target, 0, normalize, parse);
```

Write down the exact types of all three adapters. Add `traceIs` calls to verify which filters run and which do not.

### Exercise B — Transforming the Result Into a Number

Use `filterReturnValue(input, length)` to build a `(String,String)int` adapter. Invoke with `" kiwi "` and `"10"`; predict result `9` since the target returns `"KIWI x 10"` (9 characters). Explain why the input types remain two `String`s.

### Exercise C — Zero-Argument Filter After a `void` Target

Create `record(String):void` and `confirmation():String`. Write the type of `filterReturnValue(record, confirmation)`. Then replace `confirmation` with a `(String)String` filter and observe the `IllegalArgumentException` right at adapter assembly.

### Exercise D — Chaining Multiple Output Filters

Suppose:

```text
target (String,int)String
length (String)int
stringify (int)String
```

Compose:

```java
MethodHandle twoSteps = MethodHandles.filterReturnValue(
        MethodHandles.filterReturnValue(target, length),
        stringify);
```

Predict the final type `(String,int)String`. Verify execution order: `target` runs first, then `length`, finally `stringify`. Do not apply `stringify` directly to the `String`-returning target because its `int` input does not match.

### Exercise E — Failing Filter and Side Effects

Have `normalizeSku` increment a counter or write a log entry, while `parseQuantity` throws `NumberFormatException` on `"xyz"`. Run the pipeline with a valid SKU and invalid quantity, then explain why only the first two steps ran. Propose a business-layer handling strategy if `normalize` has an irreversible side effect.

### Exercise F — Virtual Method Handle

Use `Lookup.findVirtual(String.class, "concat", methodType(String.class, String.class))`. Inspect `handle.type()`, apply a `(String)String` filter at `pos=0` and `pos=1` in turn, and explain why the receiver is counted in the position index.

## 11. Checklist, Completion Criteria, and References

- [ ] Can distinguish filters running **before the target** from filters running **after the target**.
- [ ] Can deduce the resulting type of `filterArguments` from filter and target parameters.
- [ ] Knows each non-null input filter takes **one** parameter.
- [ ] Knows an input filter's return type must **match identically** the target parameter type.
- [ ] Understands zero-based `pos` and contiguous filter application.
- [ ] Knows input filters execute left to right within a single invocation.
- [ ] Understands a `null` element in the filter array means identity, while a `null` array is an error.
- [ ] Deduces the type after `filterReturnValue` without losing original parameter types.
- [ ] Distinguishes a unary output filter for value-returning targets from a zero-arg filter for `void` targets.
- [ ] Knows output filters can return `int`, `String`, or `void`.
- [ ] Recognizes `IllegalArgumentException` occurring when assembling mismatched adapter types.
- [ ] Recognizes runtime filter exceptions vs. `WrongMethodTypeException` at the call site.
- [ ] Uses `MethodHandles.Lookup` within existing privileges without trying to bypass access control.
- [ ] Can run `FilterPipelineLab.java` on JDK 18+ and verify traces and `MethodType`s.

**Completion criteria:** independently compose `normalizeSku → parseQuantity → createOrder → wrap` without modifying the target; accurately explain each adapter's type, final result, and filter execution order; verify at least one mismatched-signature filter case and one runtime exception-throwing filter case.

### Reference Materials

- [MethodHandles — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html): official contract for `filterArguments`, `filterReturnValue`, `collectArguments`, `foldArguments`, and `asType`.
- [MethodHandle — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): handle types, `invokeExact`, `invoke`, and adapter immutability.
- [MethodType — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html): representing parameter and return types.
- [WrongMethodTypeException — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): call-site type error.
- [Java Language Specification, Section 15.12.3 — Java SE 25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.3): return type rules at signature-polymorphic invocations.
