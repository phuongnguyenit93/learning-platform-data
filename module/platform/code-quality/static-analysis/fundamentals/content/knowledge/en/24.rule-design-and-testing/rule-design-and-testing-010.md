# Evaluating Fixes Across Types, Exceptions, Side Effects, and Evaluation Count

## Learning Objectives

A static analysis tool can spot a suspicious expression and propose a quick fix: changing a type, adding a null check, swapping an operator, extracting repeated expressions, catching a specific exception, or switching to another API. A fix can make the warning vanish yet still **alter program behavior**. It can select a different overload, trigger an unboxing exception, skip a side effect, call a method fewer or more times, or change the order and timing of thrown exceptions.

Therefore, when evaluating a fix proposed by a developer or tool, the question is not only **“is the warning gone?”** but also **“does the fix preserve the semantics the system requires?”**. This lesson builds a review framework across four axes: **data types, exceptions, side effects, and evaluation count**. These four axes tie closely to control flow, data flow, method contracts, and Java semantics.

This lesson belongs to the **Rule Design and Testing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. It connects rule design with verifying results after applying fixes, especially for rules on nullness, API usage, resources, boolean expressions, boxing/unboxing, exception handling, and code optimization.

After this lesson, you will be able to:

- Distinguish **a fix that makes a warning disappear** from **a fix that preserves required properties and behavior**.
- Check the impact of static types, runtime types, overload resolution, generics, boxing/unboxing, widening, and narrowing conversions.
- Evaluate changes in checked/unchecked exceptions, catch order, `finally`, try-with-resources, and suppressed exceptions.
- Identify side effects in method calls, getters, assignments, increments, I/O, logging, mutations, and shared-state accesses.
- Count and compare how many times an expression is evaluated before and after a fix.
- Understand differences between `&&`/`&`, `||`/`|`, `Optional.orElse()`/`orElseGet()`, and transformations that alter eager/lazy behavior.
- Design regression tests checking return values, exceptions, side effects, call order, and call counts.
- Review quick fixes or refactors against contracts rather than relying only on small diffs or green analyzer status.

## 1. Four Axes to Check When Evaluating a Fix

A fix can be syntactically and type-wise valid yet behaviorally wrong. Examine four axes:

| Axis | Core Question | Changes Easily Overlooked |
| --- | --- | --- |
| **Data types** | Which types, overloads, and conversions does the compiler select? | Boxing/unboxing, overflow, precision, generic casts |
| **Exceptions** | Which exceptions occur, when, and how are they propagated/caught? | Earlier NPE, wider/narrower catch, close exceptions |
| **Side effects** | Does the expression mutate state or interact externally? | API calls, mutation, I/O, logging, counter updates |
| **Evaluation count** | How many times and in what order does each expression/method run? | Repeated getters, eager fallback evaluation, short-circuiting |

A practical review method is reading the diff and asking in turn:

1. Did the static type of any expression change?
2. Could any exception appear, disappear, or change type?
3. Were any side effects dropped, added, or reordered?
4. Is every expression still evaluated the right number of times?
5. Do those changes match business and API contracts?

### 1.1. Example of a “Cleaner” Fix That Is Not Equivalent

Original:

```java
if (user != null && user.isActive()) {
    grantAccess(user);
}
```

Wrong fix:

```java
if (user != null & user.isActive()) {
    grantAccess(user);
}
```

Both expressions have type `boolean` and compile cleanly. Yet `&&` **short-circuits**: if `user == null`, the right-hand side is not evaluated. The `&` operator on booleans evaluates both sides, so the fix can call `user.isActive()` on null and throw `NullPointerException`.

### 1.2. Preserving Semantics Does Not Always Mean Keeping Every Detail Identical

Some fixes **intentionally alter buggy behavior**: for instance, replacing an accidental `NullPointerException` with an `IllegalArgumentException` carrying a clear message when input violates the contract. Then the goal is not strict equivalence, but **satisfying the newly approved contract**.

Review records should explicitly state:

- Which behaviors must be preserved.
- Which behaviors are intentionally changed.
- Which behaviors remain unverified.
- What evidence proves the change is appropriate.

## 2. Establish the Contract Before Reading the Quick Fix

An expression only has meaning within the contract of its method and surrounding system. Before accepting a fix, determine:

- **Input domain:** can parameters be null, negative, out of range, or invalid?
- **Output contract:** what values does the method return; is null allowed?
- **Exception contract:** which exception types are allowed or documented?
- **Side-effect contract:** is the method allowed to write to DB, mutate objects, increment counters, or send messages?
- **Ownership:** who creates, closes, holds, or transfers resources?
- **Timing:** is a value read once or must it reflect the latest state?
- **Concurrency:** can another thread mutate state between two reads?
- **Compatibility:** do public API callers or other modules depend on old semantics?

### 2.1. Distinguishing Precondition, Postcondition, and Invariant

| Concept | Description | Example |
| --- | --- | --- |
| **Precondition** | Condition caller must satisfy before the call | `count > 0` |
| **Postcondition** | Condition method guarantees on normal completion | Non-negative result |
| **Invariant** | Condition that must always hold at defined points | `balance >= 0` |
| **Exception guarantee** | Behavior when the method fails | No resource left open when throwing `IOException` |
| **Side-effect guarantee** | How external state is mutated | No data written if validation fails |

A quick fix can preserve postconditions in simple tests while breaking exception guarantees or invariants on boundary inputs.

### 2.2. Example: Null Contract

```java
static int length(String value) {
    return value.length();
}
```

At least two valid, distinct contracts exist:

- `value` must be non-null; caller is responsible, and the method may fail fast.
- `value` may be null; the method must specify a default value or handling rule.

Adding `if (value == null) return 0;` is not simply “fixing NPE.” It **changes the contract** from requiring non-null to accepting null and giving null a meaning of length 0. Only do this if business logic permits.

## 3. Static Types, Runtime Types, and Overload Resolution

Java selects many behaviors at compile time based on the **static type** of expressions. Changing a variable type, return type, or parameter type can make the compiler pick a different overload even though the runtime object is unchanged.

### 3.1. Overloads Are Selected by Static Type

```java
final class Formatter {
    static String format(Object value) {
        return "object";
    }

    static String format(String value) {
        return "string";
    }

    static String format(Integer value) {
        return "integer";
    }
}
```

Call:

```java
Object value = "hello";
String result = Formatter.format(value); // Picks format(Object)
```

If the fix changes the declaration:

```java
String value = "hello";
String result = Formatter.format(value); // Picks format(String)
```

The runtime value is `"hello"` in both cases, yet a different overload is chosen. If the overloads differ in validation, logging, metrics, or semantics, observed behavior changes.

### 3.2. Overloads with the `null` Literal

```java
static void log(Object value) {
    System.out.println("object");
}

static void log(String value) {
    System.out.println("string");
}

log(null); // Picks String overload because String is more specific than Object.
```

If another overload with a reference type lacking a specificity relationship is added, `log(null)` can become **ambiguous** and fail to compile. A refactor seeming merely to add an overload can break source compatibility for callers.

### 3.3. Review Type Changes Across All Significant Call Sites

When changing types:

- Check overloads sharing the same name.
- Check generic type inference.
- Check varargs and boxing.
- Check method reference/lambda target types.
- Compile all relevant modules/callers, not just the edited class.
- Check public APIs and binary compatibility when publishing libraries.

Never conclude “a more specific type is better” without checking overload resolution.

## 4. Boxing, Unboxing, and Null

Autoboxing/unboxing lets Java convert between primitives and wrappers, yet wrappers can be null whereas primitives cannot.

### 4.1. Changing `Integer` to `int` Can Shift Exceptions

```java
static int normalize(Integer count) {
    return count;
}
```

Returning here unboxes `Integer` to `int`. If `count == null`, the JVM throws `NullPointerException`.

If a fix changes the parameter to primitive:

```java
static int normalize(int count) {
    return count;
}
```

callers can no longer pass null directly, yet can hit an unboxing exception **right at the call site** if passing a null `Integer`. Where the exception occurs has shifted; method signature and compatibility changed as well.

### 4.2. Wrapper Comparison Differs from Primitives

```java
Integer a = 1000;
Integer b = 1000;

boolean sameReference = (a == b);
boolean sameValue = a.equals(b);
```

`==` on two wrappers compares **references**, not numeric values. For certain small values, wrapper caching can alter observed outcomes; never rely on caching for business equality.

Use:

```java
boolean sameValue = Objects.equals(a, b);
```

if null-aware equality is desired. `Objects.equals(null, null)` returns true; calling `a.equals(b)` when `a` is null throws NPE.

### 4.3. Unboxing in Conditional Expressions

```java
Boolean enabled = null;

if (enabled) {
    run();
}
```

The `if` condition requires primitive `boolean`, so `enabled` is unboxed and can throw NPE. One fix:

```java
if (Boolean.TRUE.equals(enabled)) {
    run();
}
```

never throws NPE and treats null as false. This is an intentional semantic change; confirm that null truly means “not enabled” in business logic.

### 4.4. Wrappers and `equals` Have Different Contracts

```java
Integer expected = null;
Integer actual = null;

boolean result1 = Objects.equals(expected, actual); // true
boolean result2 = expected.equals(actual);          // NPE
```

A quick fix replacing `Objects.equals(a,b)` with `a.equals(b)` shortens code yet is **not equivalent when `a` is null**.

## 5. Numeric Promotion, Overflow, and Division

Changing numeric types can change results even when code still compiles and throws no exceptions.

### 5.1. Integer Division vs. Floating-Point Division

```java
int total = 5;
int count = 2;

double average1 = total / count;          // 2.0
double average2 = (double) total / count; // 2.5
```

In `average1`, division happens on two `int`s before assigning to `double`; the fractional part is lost. In `average2`, one operand is converted to `double` before dividing.

A quick fix that “changes the receiving variable to `double`” without changing the expression does not fix integer division.

### 5.2. Widening and Narrowing Conversions

```java
int x = 1_500_000_000;
int y = x + x;          // Overflows in int
long z = (long) x + x;  // Addition happens in long
```

Casting only **the result**:

```java
long z = (long) (x + x); // Overflow already happened in int before casting
```

differs from casting **an operand before addition**. When fixing overflow warnings, check the type of each operand and where promotion occurs.

### 5.3. Narrowing Can Lose Information

```java
long id = 4_500_000_000L;
int narrowed = (int) id;
```

Narrowing from `long` to `int` drops high bits. If an analyzer proposes a cast to satisfy a signature, check value ranges, validation, or use an appropriate target type.

### 5.4. `BigDecimal` and Precision

For monetary calculations, replacing `BigDecimal` with `double` can introduce binary representation error. Conversely, `new BigDecimal(0.1)` is not the same as `new BigDecimal("0.1")` because the `double` constructor converts the already-imprecise binary value.

Fixes involving numeric types must check:
- Value range.
- Precision and scale.
- Rounding rules.
- Overflow/underflow.
- Equality (`compareTo` and `equals` on `BigDecimal` have different semantics regarding scale).

## 6. Generics, Wildcards, and Type Erasure

A generic fix can shift errors from compile time to runtime or break caller compilation.

### 6.1. Raw Types Lose Type Checking

```java
List values = new ArrayList();
values.add("hello");
values.add(42);

String name = (String) values.get(0);
String second = (String) values.get(1); // ClassCastException
```

Using generics:

```java
List<String> values = new ArrayList<>();
values.add("hello");
// values.add(42); // Compile-time error
```

lets the compiler catch type errors earlier. Yet Java generics use type erasure; do not assume all generic info survives at runtime.

### 6.2. Generic Invariance

`List<Integer>` is not a subtype of `List<Number>`, even though `Integer` is a subtype of `Number`.

```java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers; // Invalid
```

Use wildcards according to purpose:

```java
static double sum(List<? extends Number> values) {
    double result = 0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}
```

`? extends Number` allows reading as `Number`; arbitrary `Number` values cannot be added because the concrete element type is unknown. When modifying method signatures to be “more flexible,” check reading, writing, and callers.

### 6.3. Unchecked Casts Do Not Fix Type Contracts

```java
@SuppressWarnings("unchecked")
static <T> T unsafe(Object value) {
    return (T) value;
}
```

Suppressing warnings only quiets the compiler. If the caller expects an incompatible type, errors surface at the call site where erased casts execute. A proper fix inspects data origin, designs generic contracts, or performs grounded validation.

## 7. Exception Behavior: Type, Timing, and Propagation

Exceptions are part of observable behavior. A fix can:

- Introduce a new exception.
- Change the exception type.
- Throw earlier or later.
- Catch an exception callers previously received.
- Let another exception mask the original exception.
- Lose cause information or suppressed exceptions.

### 7.1. Adding a Null Guard Can Change Exception Type and Timing

Original:

```java
static String upper(String value) {
    return value.toUpperCase();
}
```

Fix:

```java
static String upper(String value) {
    if (value == null) {
        throw new IllegalArgumentException("value is required");
    }
    return value.toUpperCase();
}
```

The fix turns an accidental NPE into an IAE with a message. This can be good design if the method contract defines null as invalid input. Yet callers/tests catching `NullPointerException` will observe changed behavior; update contracts and tests accordingly.

### 7.2. Broad Catches Can Hide Bugs

```java
try {
    process();
} catch (Exception ex) {
    return fallback();
}
```

Catching `Exception` can swallow many unexpected exceptions from `process()`, including runtime exceptions. If a fix widens a specific catch to a broad catch just so “the build stops failing,” programming bugs can silently turn into fallback values.

Conversely, narrowing a catch from `Exception` to `IOException` lets `RuntimeException` escape. Both changes must be compared against the contract.

### 7.3. Catch Order Matters

```java
try {
    read();
} catch (FileNotFoundException ex) {
    handleMissing();
} catch (IOException ex) {
    handleIoFailure();
}
```

Subclasses must be caught before superclasses. Reordering them may fail to compile or make specific handlers unreachable. A quick fix that auto-sorts catch clauses needs semantic review, not just formatting review.

### 7.4. Checked Exceptions Are Part of the API Signature

Adding `throws IOException` can force callers to handle or redeclare it. Removing `throws` by wrapping into an unchecked exception can alter contracts and caller recovery. Never treat signature changes as internal fixes if the method is used by other modules.

## 8. `finally` and `try-with-resources`: Exceptions Can Be Replaced or Suppressed

### 8.1. `return` in `finally` Can Mask Exceptions

```java
static int readValue() {
    try {
        throw new IllegalStateException("primary");
    } finally {
        return 1;
    }
}
```

A `return` inside `finally` completes normally and can **mask an in-flight exception**. This is a dangerous pattern. Adding `return` in `finally` to satisfy a return-path rule is not a safe fix.

### 8.2. Try-With-Resources Has Specific Semantics

```java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
```

When the `try` body throws and `close()` also throws, the body’s exception usually stays the primary exception; the close failure is attached as a **suppressed exception**. If the body finishes normally while close throws, the close exception propagates out.

Converting `try/finally` to try-with-resources usually improves resource closing, yet when preserving exception behavior, check:
- Are there multiple resources, and in what close order?
- Which checked exceptions can `close()` throw?
- Which exception becomes primary, and which becomes suppressed?
- Did old code catch close exceptions separately?

### 8.3. Multiple Resources Close in Reverse Order

```java
try (InputStream input = Files.newInputStream(path);
     BufferedInputStream buffered = new BufferedInputStream(input)) {
    return buffered.readAllBytes();
}
```

Resources are initialized in declaration order and closed in reverse order. When close order matters, do not arbitrarily reorder declarations during refactoring.

## 9. Side Effects: Method Calls Are Not Always Pure Computations

An expression can mutate external state, write logs, send requests, update a DB, advance an iterator, or read a clock. When refactoring, never assume a method call is a pure constant value.

### 9.1. Getters Can Have Side Effects Too

The name `getValue()` does not guarantee purity. It might:
- Lazy-load data from an ORM.
- Increment a metric.
- Read volatile state.
- Update a cache.
- Throw an exception.
- Perform I/O or check permissions.

Never assume a getter can be invoked arbitrarily many times.

### 9.2. Example Increasing Call Count

Original:

```java
if (service.isReady()) {
    start(service);
}
```

Fix:

```java
if (service.isReady() && service.isReady()) {
    start(service);
}
```

If `isReady()` mutates state, reads a clock, or calls a remote service, two evaluations are not equivalent to one. Even if the method usually returns the same value, it could fail on the second call.

### 9.3. Extracting an Expression into a Local Variable

```java
boolean ready = service.isReady();
if (ready) {
    start(service);
}
```

A local variable captures the result once and improves readability. Yet if requirements demand reading the latest state at the check, caching can change semantics. Decide according to timing and concurrency contracts.

### 9.4. Side Effects in Operands

```java
int index = 0;
int value = values[index++] + values[index++];
```

Both operands have side effects updating `index`; Java evaluates operands in deterministic left-to-right order. Splitting/merging expressions must preserve exact order and increment count. In real code, split into separate statements to avoid hard-to-review code.

## 10. Evaluation Count: Repeated, Skipped, or Eager?

A key change is how many times an expression is evaluated. Pay special attention to:

- Getters or methods with side effects.
- `Optional.orElse()` vs. `orElseGet()`.
- Short-circuit operators.
- Ternary expressions and `if` branches.
- Lazy Stream pipelines.
- Lambdas and callbacks.
- Regex, parsing, or expensive computations.
- Values read from shared state.

### 10.1. `Optional.orElse()` Evaluates the Fallback Eagerly

```java
String name = optionalName.orElse(loadDefaultName());
```

The argument to `orElse()` is evaluated before the method is called. Thus `loadDefaultName()` runs even when the `Optional` holds a value.

Using:

```java
String name = optionalName.orElseGet(() -> loadDefaultName());
```

invokes the supplier only when the `Optional` is empty.

The two are only equivalent if computing the fallback has no significant side effects/exceptions or cost. If `loadDefaultName()` sends a request or throws an exception, the difference is observable.

### 10.2. Example Testing Call Count

```java
AtomicInteger calls = new AtomicInteger();

String eager = Optional.of("present")
        .orElse(load(calls));

assertEquals(1, calls.get());
```

Here `load(calls)` runs before `orElse()` receives its argument, so the counter increments even though the `Optional` has a value.

```java
AtomicInteger calls = new AtomicInteger();

String lazy = Optional.of("present")
        .orElseGet(() -> load(calls));

assertEquals(0, calls.get());
```

With `orElseGet`, the supplier does not run when the `Optional` is present. This is a direct test for evaluation count.

### 10.3. `&&` and `||` Short-Circuit

```java
if (account != null && account.isEnabled()) {
    proceed();
}

if (account == null || !account.isEnabled()) {
    reject();
}
```

- `&&`: right side runs only when left side is true.
- `||`: right side runs only when left side is false.

Swapping to `&` or `|` on booleans forces both sides to evaluate. If the right side dereferences, mutates, or performs I/O, behavior changes.

### 10.4. Ternaries and `if` Can Change Evaluation Count If Rewritten Wrongly

Original:

```java
String label = condition ? buildPrimary() : buildFallback();
```

Only one branch is invoked. A naive rewrite:

```java
String primary = buildPrimary();
String fallback = buildFallback();
String label = condition ? primary : fallback;
```

evaluates both methods. If either branch throws or has side effects, behavior visibly diverges.

## 11. Repeated Expression Evaluation and Caching Values

A refactor may extract repeated calls into a temporary variable to save work. This is usually good when the expression is **pure and stable**, yet can alter behavior when it depends on state.

### 11.1. Two Map Reads May Not Equal One

```java
if (map.get(key) != null) {
    return map.get(key).trim();
}
return fallback();
```

Fix:

```java
String value = map.get(key);
if (value != null) {
    return value.trim();
}
return fallback();
```

For a `HashMap` not mutated concurrently in that snippet, values usually match. Yet if `map` is a side-effecting implementation, a proxy, or mutated by another thread, reducing reads from two to one can cause observable differences. Inspect map type, concurrency, and contract.

### 11.2. Caching Can Change Data Freshness

```java
if (config.currentMode().equals("safe")) {
    execute(config.currentMode());
}
```

If `currentMode()` reads mutable state, two calls can return different values. A caching fix:

```java
String mode = config.currentMode();
if ("safe".equals(mode)) {
    execute(mode);
}
```

preserves a single snapshot across the method. This can be a genuine improvement if requirements want a consistent value; yet if reading the latest mode at `execute` time is required, it alters semantics. The contract must decide.

### 11.3. Do Not Optimize Call Count While Ignoring Concurrency

`volatile` provides specific visibility/ordering guarantees per read/write, yet **two volatile reads can observe two different values** if another thread updates in between. Saving one read into a local variable creates a snapshot for the rest of the method.

When such changes touch synchronization logic, concurrency tests or Java Memory Model analysis are required; sequential unit tests are insufficient.

## 12. Stream API: Lazy Evaluation and Side Effects

Streams are a common source of confusion regarding execution counts.

### 12.1. Intermediate Operations May Not Run Immediately

```java
Stream<String> stream = names.stream()
        .filter(name -> {
            System.out.println("checking " + name);
            return !name.isBlank();
        });
```

`filter` is an intermediate operation; until the pipeline is consumed, the predicate generally does not run.

Once a terminal operation runs:

```java
long count = stream.count();
```

the pipeline executes as demanded by the terminal operation. Implementation optimizations can affect certain observable actions; **never rely on `peek` or lambda side effects as a guaranteed execution contract** where the API does not guarantee it.

### 12.2. Do Not Use `peek` for Business Logic

```java
List<String> result = names.stream()
        .peek(this::writeAudit)
        .filter(this::isValid)
        .toList();
```

If auditing is a mandatory business requirement, placing the side effect inside `peek` is not solid design: pipelines can be optimized or not consumed as expected. Use a step with explicit semantics or a loop when side effects are critical.

### 12.3. Streams Cannot Be Reused After a Terminal Operation

```java
Stream<String> stream = names.stream();
long count = stream.count();
List<String> values = stream.toList(); // IllegalStateException
```

A quick fix extracting a pipeline into a stream variable can accidentally reuse a consumed stream. If two results are needed, create a new pipeline from a re-traversable source or collect once into a suitable structure.

### 12.4. Parallel Streams Make Side Effects Hard to Reason About

With parallel streams, execution order may not match encounter order on many operations; lambdas may run concurrently. Never replace a sequential loop with `parallelStream()` solely for speed without checking thread safety, ordering, and side effects.

## 13. Changing Evaluation Order Can Alter Results and Exceptions

Java has deterministic evaluation order rules for expressions. Refactors must preserve order whenever parts have side effects or can throw exceptions.

### 13.1. Swapping Two Impure Calls

```java
int result = updateBalance() + chargeFee();
```

Java evaluates the left operand before the right operand. If `updateBalance()` mutates state read by `chargeFee()`, swapping the two calls in a refactor changes the result.

### 13.2. Hoisting a Call Out of a Condition

Original:

```java
if (enabled && verifyToken()) {
    dispatch();
}
```

Fix:

```java
boolean valid = verifyToken();
if (enabled && valid) {
    dispatch();
}
```

The fix calls `verifyToken()` even when `enabled` is false. If the method performs network calls, writes audit logs, or throws exceptions, behavior diverges.

A way preserving short-circuiting:

```java
boolean valid = enabled && verifyToken();
if (valid) {
    dispatch();
}
```

Here `verifyToken()` still runs only when `enabled` is true. Still, if reading `enabled` has side effects or changes concurrently, check its contract.

### 13.3. Throwing Early Can Prevent Subsequent Side Effects

```java
if (request == null) {
    throw new IllegalArgumentException("request");
}
auditAttempt();
process(request);
```

This order ensures null requests are rejected before auditing. Swapping to audit first then validate records an audit entry even for invalid requests. That may be intentional or a bug; state it clearly.

## 14. Changing Exception Handling Order and Side Effects

Exceptions divert control flow from the normal path. When editing `catch`/`finally`, check which side effects already ran before the throw point.

### 14.1. Side Effects Before an Exception Do Not Auto-Rollback

```java
static void transfer(Account from, Account to, int amount) {
    from.debit(amount);
    to.credit(amount);
}
```

If `to.credit()` throws after `from.debit()` succeeds, state is partially mutated. Wrapping in `try/catch` and returning a fallback does not undo `debit`.

In real code, consider transaction boundaries, compensation, or atomic operations. A fix changing only exception handling can mask inconsistent partial state.

### 14.2. Catching and Continuing Can Leave Inconsistent Data

```java
try {
    saveHeader();
    saveLines();
} catch (IOException ex) {
    log.warn("Could not save", ex);
}
publishSuccess();
```

If `saveLines()` fails, `publishSuccess()` still runs. A fix adding a `catch` just so “no exception escapes” can make the system report success when saved data is incomplete.

### 14.3. Exception Suppression Must Be Preserved

When closing multiple resources or doing multi-step cleanup, a cleanup exception can mask the original exception if `finally` is written carelessly. Try-with-resources stores close failures as suppressed exceptions when a primary exception exists.

When converting between try-with-resources and manual `finally`, compare:
- Does the original exception remain primary?
- Are cleanup failures lost?
- Are all resources still attempted to be closed?
- Is close order preserved?

## 15. Replacement APIs: Same Return Type Does Not Mean Same Semantics

A quick fix can swap APIs with identical return types yet different contracts.

| API/Replacement Pair | Difference to Inspect |
| --- | --- |
| `Objects.equals(a,b)` → `a.equals(b)` | Null behavior |
| `Optional.orElse(x)` → `orElseGet(s)` | Eager vs. lazy evaluation |
| `List.of(x)` → `Arrays.asList(x)` | Mutability and null policy |
| `Stream.toList()` → `Collectors.toList()` | Mutability/implementation contracts differ |
| `String ==` → `String.equals()` | Identity vs. value equality |
| `int` → `long` | Promotion, overloads, range, and API signature |
| `catch (IOException)` → `catch (Exception)` | Scope of caught failures |
| `new BigDecimal(double)` → `new BigDecimal(String)` | Exact decimal values differ |

### 15.1. `List.of()` and `Arrays.asList()`

```java
List<String> immutable = List.of("a", "b");
List<String> fixedSize = Arrays.asList("a", "b");
```

- `List.of` returns an unmodifiable list and rejects nulls.
- `Arrays.asList` returns a fixed-size list supporting element replacement via `set`, backed by the array per API contract.

Swapping APIs to silence a generic warning can alter mutability and null handling. If callers invoke `add`, `set`, or pass null elements, behavior diverges.

### 15.2. `String ==` and `String.equals`

```java
String a = new String("ready");
String b = new String("ready");

boolean sameObject = a == b;       // false
boolean sameText = a.equals(b);    // true
```

Replacing `==` with `equals` is usually right for content comparison. Yet if code intentionally checks identity—such as a sentinel object or interned identity under a special contract—check intent before accepting the fix.

### 15.3. `Stream.toList()` and `Collectors.toList()`

Do not rely on concrete implementations or assume both always return mutable lists. If callers need a mutable list, express it explicitly:

```java
List<String> mutable = stream.collect(
        Collectors.toCollection(ArrayList::new));
```

Pick APIs by required **mutability contracts**, not character count or style warnings alone.

## 16. Evaluating IDE and Analyzer Quick Fixes

Quick fixes are rule-driven edit proposals. They fall into categories:

- **Mechanical fix:** simple structural edit with easily proven semantics (e.g., replacing wildcard imports with explicit imports).
- **Contextual fix:** requires understanding null contracts, ownership, or exception contracts.
- **Behavior-changing fix:** intentionally alters outputs/exceptions/side effects per business decision.
- **Potentially unsafe fix:** changes types, APIs, moves calls, or alters control flow without sufficient info.

### 16.1. Four Questions Before Applying

1. Which property is the rule warning about?
2. Does the quick fix change tokens/syntax or control/data flow?
3. Could it change overloads, type inference, exceptions, side effects, or evaluation count?
4. Which tests distinguish the old code from the fix on critical cases?

### 16.2. Do Not Batch-Apply Based Only on Dropping Finding Counts

An IDE may offer “replace with Optional,” “simplify boolean expression,” or “use method reference.” Each edit can alter:
- When a supplier/lambda executes.
- Which exceptions are thrown.
- Lambda target types.
- Method call ordering.
- Null handling.
- Allocations or mutability.

If a batch fix touches hundreds of files, group by rule, review sample diffs, and run appropriate tests. One green build does not prove all changes are equivalent.

## 17. Designing Regression Tests for the Four Axes

Tests must verify both **behaviors to preserve** and **behaviors intentionally changed**.

### 17.1. Checking Types and Boundary Values

Division example:

```java
@Test
void averageUsesFractionalDivision() {
    assertEquals(2.5, average(5, 2));
}
```

Include boundary values:
- 0, negative, positive.
- `Integer.MIN_VALUE`, `Integer.MAX_VALUE`.
- Values exceeding `int` range when widened to `long`.
- Null if the API uses wrappers.
- Values triggering rounding/precision issues.

### 17.2. Checking Exception Types and Timing

```java
@Test
void nullInputIsRejectedByContract() {
    assertThrows(IllegalArgumentException.class,
            () -> upper(null));
}
```

If a fix changes the contract from NPE to IAE, tests must assert the **newly expected exception**. If the contract requires NPE, never write a test accepting IAE merely so new code passes.

### 17.3. Checking Side Effects with Spies/Counters

```java
@Test
void fallbackIsNotEvaluatedWhenValueExists() {
    AtomicInteger calls = new AtomicInteger();

    String result = Optional.of("present")
            .orElseGet(() -> {
                calls.incrementAndGet();
                return "fallback";
            });

    assertEquals("present", result);
    assertEquals(0, calls.get());
}
```

Counters verify **the supplier was not called**. For important side effects, use spies/fakes to check invocation counts and ordering.

### 17.4. Checking Event Ordering

```java
@Test
void validatesBeforeAudit() {
    List<String> events = new ArrayList<>();

    assertThrows(IllegalArgumentException.class, () ->
            service.process(null, () -> events.add("audit")));

    assertTrue(events.isEmpty());
}
```

This test illustrates rejecting null input before the audit callback executes. Substitute `service` with the project’s real implementation.

### 17.5. Avoid Over-Testing Internal Details

Asserting call counts of private helpers can make tests brittle across internal refactors where observable behavior stays identical. Assert evaluation count only when it is **part of the contract or involves important side effects/cost**. For pure methods, compiler/JIT optimizations should not break correctness tests.

## 18. Property-Based, Differential, and Metamorphic Testing

Beyond example-based unit tests, stronger strategies exist.

### 18.1. Property-Based Testing

Instead of testing one value, generate many valid-domain inputs and check an invariant:

```java
@Property
void normalizedValueIsNeverNull(@ForAll String input) {
    assertNotNull(normalize(input));
}
```

This example uses a property-based testing library and requires appropriate dependencies/engine to run. Properties must match specifications: if `normalize(null)` is allowed to return null, this assertion is invalid.

### 18.2. Before/After Differential Testing

Run identical input sets through the original and fixed versions, then compare:
- Return values.
- Exception types and causes.
- Side-effect logs or states.
- Collaborator invocation counts.
- Event ordering.
- Serialized output if the API has a contract.

Do not blindly compare every difference if the fix intentionally changed the contract; mark **expected differences** explicitly.

### 18.3. Metamorphic Testing

An input/output transformation with a predictable relation:
- Renaming local variables preserves results.
- Adding comments preserves AST rule findings.
- For `normalize`, normalizing twice may be idempotent if specified by contract.
- Changing an unrelated value leaves computations unchanged.

Metamorphic relations must be justified from requirements, not guessed.

### 18.4. Mutation Testing for Rules and Tests

Intentionally:
- Remove a null guard.
- Change `&&` to `&`.
- Replace parameterized SQL with concatenation.
- Remove `close()` or move code outside `try`.
- Change `orElseGet` to `orElse`.

If tests fail to catch changes that ought to break behavior, the suite may not check the protected property. Keep mutations in isolated fixtures or working copies.

## 19. Comprehensive Example: A Fix That Breaks Short-Circuiting

Original code:

```java
static boolean canProceed(Session session) {
    return session != null && session.isAuthorized();
}
```

An analyzer/formatter proposes:

```java
static boolean canProceed(Session session) {
    return session != null & session.isAuthorized();
}
```

### 19.1. Before-and-After Analysis

| Property | Original `&&` | Fix `&` |
| --- | --- | --- |
| Result type | boolean | boolean |
| Evaluates right side when session is null | No | Yes |
| Exception when session is null | None from `isAuthorized()` | Possible NPE |
| Calls to `isAuthorized()` | 0 or 1 | 1 |
| Authorization behavior | Proper short-circuit | Can fail before returning |

### 19.2. Discriminating Test

```java
@Test
void nullSessionDoesNotCallAuthorizationMethod() {
    assertFalse(canProceed(null));
}
```

This test catches NPE on null, while proving collaborator call count requires a spy/mock or a fake `Session` with a counter.

### 19.3. Review Conclusion

The fix must not be accepted merely because the compiler accepts it and the return type stays identical. It breaks **evaluation semantics** and can cause NPE. This is a textbook case for checking all four axes: identical type, different exception, different side-effect/call count.

## 20. Comprehensive Example: A Type Change Altering Overflow

Original:

```java
static long total(int price, int quantity) {
    return price * quantity;
}
```

Both operands are `int`, so multiplication runs in `int` before widening to `long`. If the product exceeds `int` range, the result overflows.

Fix:

```java
static long total(int price, int quantity) {
    return (long) price * quantity;
}
```

Now multiplication runs in `long`. This is the right fix if requirements want products in `long` range, yet it **changes results** for previously overflowing inputs. Check:
- Maximum valid inputs.
- Whether the output API is `long`.
- Whether downstream serialization/database columns are wide enough.
- Whether requirements demand rejecting overflow rather than wrapping.

If overflow must be detected:

```java
static long totalExact(int price, int quantity) {
    return Math.multiplyExact((long) price, quantity);
}
```

`multiplyExact` throws `ArithmeticException` when the product exceeds `long` range. This is a different contract than wraparound multiplication. Fixes must choose semantics per business requirements, not by feeling “a wider type is always safe.”

## 21. Comprehensive Example: `try/finally` and Suppressed Exceptions

Manual version:

```java
static void write(Path path) throws IOException {
    OutputStream out = Files.newOutputStream(path);
    try {
        writeData(out);
    } finally {
        out.close();
    }
}
```

Fix:

```java
static void write(Path path) throws IOException {
    try (OutputStream out = Files.newOutputStream(path)) {
        writeData(out);
    }
}
```

Try-with-resources is usually the better choice. Yet when reviewing the fix:
- Which exceptions can `writeData` throw?
- Which exceptions can `close()` throw?
- In the old code, if close threw, did it mask exceptions from `writeData`?
- How does the new code preserve primary and suppressed exceptions?
- Are there additional resources, and is close order right?

A regression test can use a fake resource where both `write` and `close` throw, verifying the primary exception and `getSuppressed()`. This checks **exception semantics**, not merely that the stream closed.

## 22. Common Review Mistakes

| Wrong Claim | Why Wrong | Better Review Approach |
| --- | --- | --- |
| “Compiler passed so behavior didn’t change” | Compiler only checks type/language rules | Check overloads, conversions, control flow, and runtime effects |
| “Same return type means equivalent” | Exceptions, mutations, and evaluation counts can differ | Compare observable contracts |
| “Adding a null guard is always safe” | Can alter API contracts or side-effect order | Clarify null meaning and callers |
| “Caching repeated calls is always better” | Can alter snapshot/timing/concurrency | Verify method purity and state |
| “Catch Exception to stop errors” | Can hide bugs and proceed with partial state | Catch specific types, propagate, or recover cleanly |
| “Has close() so no leak” | Exception paths can skip close | Inspect exceptional CFG/ownership |
| “Optional is always lazy” | `orElse` is eager; `orElseGet` is lazy | Count supplier invocations |
| “Stream refactor equals loop” | Lazy/parallel/ordering and side effects differ | Test output, order, execution semantics |
| “IDE quick fix must be right” | Fixes rely on heuristics and narrow context | Review diff and test properties |
| “No more findings means fixed properly” | Rule may be disabled, suppressed, or re-scoped | Verify config and post-fix evidence |

## 23. Checklist Template for Reviewing a Fix

```text
FIX_ID:
  Ticket / PR / commit:

ORIGINAL_FINDING:
  Rule ID / tool version / location:

INTENDED_PROPERTY:
  Property to preserve or intentionally change:

TYPE_REVIEW:
  Static type before/after:
  Overload / generic / boxing:
  Numeric conversion / precision:

EXCEPTION_REVIEW:
  Exceptions before/after:
  Catch / finally / resource close:
  Timing / primary / suppressed:

SIDE_EFFECT_REVIEW:
  State mutation:
  I/O / logging / remote calls:
  Ordering:

EVALUATION_REVIEW:
  Calls/expressions before:
  Calls/expressions after:
  Short-circuit / lazy behavior:

TEST_EVIDENCE:
  Valid input:
  Boundary input:
  Exception test:
  Side-effect/call-count test:
  Differential/property test:

STATIC_ANALYSIS:
  Same rules/config/scope?
  Finding resolved or suppressed?
  Analysis complete?

DECISION:
  ACCEPT / REVISE / NEEDS_MORE_EVIDENCE
  Reviewer:
  Remaining limitations:
```

Not every harmless one-line tweak requires filling every field. Yet whenever a fix touches types, exceptions, or side effects, **relevant fields need evidence**.

## 24. Practice Exercises with Solutions

### Exercise 1 — `&&` to `&`

```java
if (account != null && account.isOpen()) {
    settle(account);
}
```

A quick fix changes `&&` to `&`.

**Task:** identify affected axes and a counterexample.

**Suggested answer:** both return boolean, yet `&` evaluates both sides. With `account == null`, `account.isOpen()` can throw NPE. This changes evaluation count/control flow and exception behavior.

### Exercise 2 — `Objects.equals` to `equals`

```java
if (Objects.equals(expected, actual)) {
    accept();
}
```

**Task:** when is replacing with `expected.equals(actual)` unsafe?

**Suggested answer:** when `expected` may be null. `Objects.equals` handles two null operands; calling an instance method on null throws NPE. Verify non-null preconditions before replacing.

### Exercise 3 — `orElse` and `orElseGet`

A fallback method calls a remote API and can throw an `IOException` wrapped as a runtime exception. The `Optional` usually has a value.

**Task:** distinguish evaluation count and exception behavior.

**Suggested answer:** the argument of `orElse(load())` evaluates eagerly even when `Optional` is present; `orElseGet(() -> load())` runs only when empty. Switching to `orElseGet` avoids unnecessary side effects/exceptions.

### Exercise 4 — `Integer` to `int`

A method takes `Integer` and returns it directly as `int`.

**Task:** where can exceptions occur?

**Suggested answer:** unboxing null throws NPE inside the method. Changing signature to `int` causes callers passing a null wrapper to throw NPE at the call site upon unboxing. API type and failure location change.

### Exercise 5 — Cast After Addition

```java
int a = Integer.MAX_VALUE;
int b = 1;
long result = (long) (a + b);
```

**Task:** does the result preserve the mathematical sum? Rewrite it.

**Suggested answer:** no; `a+b` overflows in `int` before casting. Write `(long) a + b` so addition happens in `long`. If overflow must be reported, use `Math.addExact` with an appropriate type.

### Exercise 6 — Replacing `catch IOException` with `catch Exception`

**Task:** what is the risk?

**Suggested answer:** broad catches can swallow `RuntimeException`/programming bugs and execute fallbacks wrongly. Check recovery contracts, expected exception types, and side-effect state before catching.

### Exercise 7 — `close` in `finally`

```java
InputStream in = open();
try {
    consume(in);
} finally {
    in.close();
}
```

**Task:** why can converting to try-with-resources improve exception behavior?

**Suggested answer:** try-with-resources handles closing across exit paths and keeps body exceptions as primary, suppressing close failures when a primary exists. Test multiple exceptions and resource ordering.

### Exercise 8 — Calling a Getter Twice

A getter reads from a volatile field mutable by another thread.

**Task:** is caching in a local variable equivalent?

**Suggested answer:** not necessarily. Two reads can observe two values; caching creates a snapshot. Choose based on consistency and concurrency requirements, not performance alone.

### Exercise 9 — `List.of` to `Arrays.asList`

**Task:** list at least two differences that can affect callers.

**Suggested answer:** null handling: `List.of` rejects nulls, `Arrays.asList` allows them; mutability: `List.of` is unmodifiable, `Arrays.asList` is fixed-size and permits `set`. Also backing-array linkage differs.

### Exercise 10 — Streams and `peek`

A method writes audit logs inside `peek` and then calls `count()` on the filtered stream.

**Task:** can side effects in `peek` be relied upon to guarantee auditing?

**Suggested answer:** no. Streams are lazy and implementations may optimize pipelines; side effects in behavioral parameters are not a reliable foundation for mandatory business logic. Move auditing into an operation with explicit semantics.

### Exercise 11 — Increasing Call Count to Test

A `verify()` method has a side effect incrementing a counter. Original calls it once; fix calls it twice in conditions.

**Task:** what test proves the regression?

**Suggested answer:** use a fake/spy or `AtomicInteger`, invoke the method along the path under test, and assert the counter equals 1. Also check outputs/exceptions in case the second call can differ.

### Exercise 12 — Quick Fix Adding Null Fallback

A method returns `0` on null input to silence a warning.

**Task:** what should be asked before accepting?

**Suggested answer:** is null valid? What business meaning does `0` carry? Do callers rely on exceptions to catch contract violations? Do API docs/tests need updates? If null is a bug, failing fast may fit better.

### Exercise 13 — Fix Shifting Exception Timing

Original only calls `load()` when `enabled` is true; fix evaluates `load()` first and then checks the flag.

**Task:** state the differences.

**Suggested answer:** the fix can trigger I/O and throw exceptions even when disabled; side effects and evaluation count change. Move the call back inside the short-circuit right-hand side if the contract requires.

### Exercise 14 — Comprehensive Review

A refactor:
- Changes `Integer` to `int`.
- Replaces `orElseGet` with `orElse`.
- Catches `Exception` instead of `IOException`.
- Caches a getter’s result.

**Task:** list four test groups needed.

**Suggested answer:** (1) null/unboxing and compile/caller tests; (2) counter proving fallback evaluation count; (3) `IOException` and `RuntimeException` tests verifying catch behavior; (4) fake/volatile/concurrency tests verifying getter snapshot semantics. Add business outcome tests and re-run static analysis afterward.

## 25. Checklist Before Accepting a Fix

- [ ] Method requirements/contract are clear.
- [ ] Static types, runtime types, and overload resolution did not change unexpectedly.
- [ ] Boxing/unboxing and nullability checked.
- [ ] Numeric promotion, overflow, narrowing, precision, and rounding reviewed.
- [ ] Generic variance, wildcards, erasure, and unchecked casts understood.
- [ ] Exception types, throw timing, catch propagation, and suppressed exceptions checked.
- [ ] `finally` does not accidentally mask exceptions or returns.
- [ ] Resource ownership and close order preserved.
- [ ] I/O, mutation, logging, metrics, and remote-call side effects not added/dropped unintentionally.
- [ ] Operand evaluation order and short-circuit conditions preserved.
- [ ] Invocation counts of getters, suppliers, callbacks, and methods compared.
- [ ] Eager/lazy behavior of `Optional`, `Stream`, and lambdas verified.
- [ ] Concurrency/volatile snapshot semantics reviewed if relevant.
- [ ] Tests include valid, boundary, null, and exception inputs appropriately.
- [ ] Side-effect/call-count tests included when part of the contract.
- [ ] Differential/property/mutation tests run for broad changes or complex rules.
- [ ] Static analysis re-run on same scope/config; findings resolved properly, not merely suppressed.
- [ ] All contract changes documented and affected callers checked.

## 26. Summary

1. **A fix is never evaluated solely by a disappearing warning.** Check types, exceptions, side effects, and evaluation count.
2. **Static types affect overload resolution and conversions.** Swapping wrappers for primitives, casts, generics, or numeric types can alter compile behavior and runtime exceptions.
3. **Exceptions are part of contracts.** Broad catches, null guards, `finally`, and try-with-resources can change types, timing, and primary/suppressed relationships.
4. **Method calls can have side effects.** Never assume getters, suppliers, callbacks, or state reads are pure and freely repeatable.
5. **Evaluation count and order matter greatly.** `&&`/`||` short-circuit; `&`/`|` on booleans evaluate both sides; `orElse` is eager while `orElseGet` is lazy.
6. **Streams are lazy with distinct semantics.** Never rely on `peek` for mandatory side effects, never reuse consumed streams, and be cautious with parallel execution.
7. **A fix may intentionally alter contracts**, yet must disclose intended changes, update docs/callers, and add matching tests.
8. **Regression tests must measure observable behavior:** values, exceptions, side effects, ordering, call counts, and resource state.
9. **Static analyzers and quick fixes are review aids.** They do not automatically know all business contracts or concurrency assumptions of an application.

When reviewing a Java fix, ask yourself: **“What type will the compiler infer for the new expression, how do exception paths change, which side effects occur, and how many times is each part evaluated?”**. Answering those four questions separates a fix that merely cleans up a warning from a fix that truly satisfies the program’s contract.
