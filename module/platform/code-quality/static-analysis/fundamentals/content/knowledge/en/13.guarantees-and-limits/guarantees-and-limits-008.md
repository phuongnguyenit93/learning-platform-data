# Limits from Language, Library, and Runtime Environment Models

## 1. A Warning Can Be True in the Model Yet Not True for the Real Program

Consider Java:

```java
static int parseAndDivide(String raw) {
    int value = Integer.parseInt(raw);
    return 100 / value;
}
```

To evaluate this method, a static analysis tool must answer several distinct questions:

1. Can `raw` be `null`? How does `Integer.parseInt` handle it?
2. Can the string fail to be a valid integer? Which exceptions can the library method throw?
3. Can the returned value be 0? If so, how does integer division behave?
4. Which inputs can actually reach this method in the deployed application?
5. Are there classes, libraries, or runtime extensions unknown to the analyzer?

If the tool knows Java integer division semantics yet assumes `parseInt` always returns a non-zero value, it can **miss an `ArithmeticException` risk**. If the tool assumes `raw` can be any string while the application enforces a strict input contract unseen by the tool, it may **over-warn**. If it analyzes only one method while ignoring callers, the tool lacks grounds to conclude about all runs of the application.

This is the focus of **“Limits from Language, Library, and Runtime Environment Models,”** belonging to the **Guarantees and Limits** chapter of **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. The module covers static analysis of Java source code and bytecode, CFGs, data flow, abstract interpretation, bug and security risk detection, reading warnings, false positives, and integrating tools into IDEs, builds, and CI. Having seen how algorithms work, the next step is understanding **what they are proving, and within which model scope**.

**Learning objectives:**

1. Distinguish **real Java semantics**, **analyzer models**, and **runtime/deployment environments**.
2. Explain why “zero warnings” does not mean completely safe software.
3. Identify limits arising from numeric types, exceptions, null, aliasing, polymorphism, reflection, class loading, and concurrency.
4. Explain the impact of library summaries, native code, callbacks, frameworks, and application configurations.
5. Separate assumptions about files, network, time, locale, databases, and permissions from properties proven from code.
6. Evaluate warnings using evidence, distinguishing false positives, false negatives, and inconclusive cases.
7. Record scope, JDK versions, classpath, rules, and scan conditions when reporting results into IDEs, builds, and CI.

## 2. Three Layers to Separate When Reading Static Analysis Reports

A program consists of more than the lines of Java visible on screen. We can divide it into three layers:

| Layer | Includes | Example Limits |
|---|---|---|
| **Language and JVM model** | Data types, expression semantics, exceptions, heap, class loading, Java Memory Model | Tool models `int` as unbounded mathematical integers, ignoring overflow |
| **Library and framework model** | Java standard library, dependencies, API contracts, side effects, callbacks, native methods | Assuming a helper function cannot mutate mutable parameters |
| **Runtime environment model** | External inputs, OS, filesystem, network, database, time, locale, permissions, threads, deployment config | Assuming a config file always exists though deployment may lack it |

Diagram:

```text
Java source / bytecode
           |
           v
  CFG + data + heap
           |
           v
 Language / JVM model
           |
           +----> Library, framework, native summaries
           |
           +----> Input and environment assumptions
           |
           v
        Analyzer
           |
      warnings / conclusions / unknown
```

The layers are not strictly independent. For instance, `Files.readString(path)` is both a library API and dependent on filesystem state, permissions, and encoding. Loading a class via reflection is a language/runtime feature, yet sourcing the class name from an environment variable is a configuration factor. Separating layers is for **tracing assumptions**, not inventing three isolated bug categories.

## 3. Conditional Guarantees: Soundness and Precision

When an analyzer uses **abstract interpretation**, it may compute abstract state sets covering all real states **within the published model scope**.

Let:

- `Beh(P, E)`: possible behaviors of program `P` in environment `E`.
- `Model(P, A)`: behaviors permitted by the analysis model under assumption set `A`.
- `Warnings(P, A)`: warnings emitted by the tool under that model.

A necessary condition for relying on a safety conclusion is **that the model adequately covers relevant real behaviors**:

```text
Beh(P, E) ⊆ Model(P, A)
```

This relation is illustrative: actual definitions of `Beh`/`Model` depend on the property to be proven. If `Model` misses a reflective call target or an exception thrown by a library, a proof based on it may not hold for the real deployed system.

### Terms to Use Accurately

| Term | Meaning in This Lesson | What Must Not Be Inferred |
|---|---|---|
| **Soundness** | A conclusion is guaranteed with respect to defined properties, behaviors, and assumptions | Does not mean the tool proves every software property |
| **Precision** | The model avoids introducing too many infeasible behaviors | Not synonymous with soundness |
| **False positive** | Reports a risk where no real error path exists within the examined scope | Just failing to reproduce does not automatically prove a false positive |
| **False negative** | A defect in scope exists yet the tool does not warn | Cannot be ruled out solely by seeing an empty warning panel |
| **Unknown/inconclusive** | Insufficient info or resources to establish the property | Must never be treated as “verified safe” |
| **Assumption** | Condition the tool relies upon without necessarily proving | Does not automatically become true in deployment |

*Completeness* is used in multiple senses in theory and alerting systems; in discussions, clarify whether you mean **missing no bugs** or **emitting no false alarms**, avoiding debates over differing conventions.

**Example:** an analyzer checking only single-threaded paths can be sound for programs that genuinely always run single-threaded, yet that conclusion **must not be extended** to programs with data races. The tool is not “broken” for using a simpler model; the issue is **presenting the guarantee scope accurately**.

## 4. Limits of Java Integer Modeling

### 4.1. `int` and `long` Are Not Unbounded Mathematical Integers

Java `int` is a 32-bit signed integer; `long` is 64-bit signed. Addition, subtraction, and multiplication on these integer types can **overflow and wrap around** without automatically throwing an overflow exception.

```java
static int incrementMax() {
    int x = Integer.MAX_VALUE;
    return x + 1; // Integer.MIN_VALUE
}
```

If an analyzer models `x + 1 > x` for all `int x`, that conclusion fails at `Integer.MAX_VALUE`. A sound analysis must:

- Encode bit-vector semantics at exact bit widths in symbolic reasoning; or
- Use an abstract domain accounting for overflow; or
- Explicitly state a **no-overflow** precondition and prove that precondition actually holds.

**Note:** `Math.addExact` differs from `+`. `Math.addExact` is designed to throw `ArithmeticException` on overflow, so models of the two operations are not interchangeable.

### 4.2. Integer Division and Signed Division

```java
static int divide(int a, int b) {
    return a / b;
}
```

Integer division with `b == 0` throws `ArithmeticException`. Meanwhile, `Integer.MIN_VALUE / -1` yields `Integer.MIN_VALUE` under Java `int` semantics, **not** an overflow exception. Remainder `a % b` also throws an exception when the integer divisor is zero.

A tool applying mathematical integer division rules without bit-width and Java division rules can reason wrongly at boundary values.

### 4.3. Casting, Bit Shifting, Sign Extension

```java
byte b = (byte) 130;  // -126
int shifted = 1 << 32; // same as 1 << 0 on int, so result is 1
```

For shifts on `int`, Java uses only the lowest 5 bits of the shift distance; for `long`, the lowest 6 bits. Narrowing casts from wider to narrower integers drop high bits. A simple analyzer applying standard algebraic laws while ignoring these rules can emit false alarms or miss boundary bugs.

## 5. Floating Point Numbers: NaN, Infinity, and -0.0

Java `float`/`double` follow floating-point semantics, not idealized mathematical reals:

```java
static boolean isNaN(double x) {
    return x != x; // true if x is NaN
}

static void floatingPointExamples() {
    double a = 0.0 / 0.0; // NaN
    double b = 1.0 / 0.0; // +Infinity
    double c = -0.0;
    System.out.println(Double.isNaN(a)); // true
    System.out.println(Double.isInfinite(b)); // true
    System.out.println(1.0 / c); // -Infinity
}
```

A solver using real-number theory with reflexivity `x == x` for all values will mis-model expressions involving `NaN`. Similarly, `+0.0 == -0.0` is true when comparing `double` with `==`, yet they can produce different results under division.

| False Assumption | Counterexample | Analysis Consequence |
|---|---|---|
| Every number equals itself | `Double.NaN == Double.NaN` is false | Wrongly prunes branches in CFG |
| Division by 0 always throws | `1.0 / 0.0` produces infinity | Spurious floating-point exception warnings |
| ±0.0 can be ignored | `1.0 / -0.0` produces -infinity | Wrong sign or condition |
| Addition is strictly associative | Floating-point rounding depends on order | False invariant proofs |

Not every Java tool analyzes floats down to the bit level. Identify which mathematical theory the solver and abstract domain actually support, and how **insufficiently modeled** operations are handled.

## 6. Reference Types, Arrays, Casts, and Exceptions

Java example:

```java
static void arrayCase() {
    Object[] values = new String[1];
    values[0] = "ok";
    // values[0] = new Object(); // ArrayStoreException
}
```

An analyzer looking only at the static type `Object[]` might think storing `new Object()` is always valid. Yet the actual runtime object is `String[]`. Java permits array covariance while checking element types at runtime, so it can throw `ArrayStoreException`.

Other exception sources requiring modeling:

| Operation | Notable Condition | Potentially Related Exception |
|---|---|---|
| `obj.field` | `obj == null` | `NullPointerException` |
| `array[i]` | Null array or out-of-bounds index | `NullPointerException` / `ArrayIndexOutOfBoundsException` |
| `(T) value` | Incompatible runtime object | `ClassCastException` |
| `Integer.parseInt(s)` | Null/malformed string or outside `int` range | `NumberFormatException` |
| `a / b` on integers | `b == 0` | `ArithmeticException` |
| `list.get(i)` | Invalid index | Some form of `IndexOutOfBoundsException` per API |

**API precision:** `Integer.parseInt(null)` can throw `NumberFormatException`; do not assume every API receiving `null` necessarily throws `NullPointerException`. Exception type and contract are part of a **method's specific specification** and must be verified.

### Normal Execution vs. Exceptional Execution

```java
static int guardedLength(String x) {
    try {
        return x.length();
    } catch (NullPointerException ex) {
        return -1;
    }
}
```

If `x == null`, execution does not reach the normal `return x.length()` but transfers to `catch`. A CFG analysis with normal edges only can draw wrong conclusions about return values. When examining a point after a library call, account for **exceptional exits** and the order of side effects occurring before the exception.

## 7. Source Code, Bytecode, and Language Versions

Two tools may analyze different program forms:

- **Source/AST analysis:** sees source structure, symbols, types, and annotations during analysis.
- **Bytecode analysis:** sees compiled class files and JVM instructions, call paths, operand stack, metadata, and corresponding runtime characteristics.
- **IR analysis:** lowers source or bytecode into an intermediate representation suited for CFGs, SSA, and data flow.

The source expression:

```java
String result = "id=" + id;
```

can compile differently depending on Java version and compiler decisions, such as using `invokedynamic` for string concatenation. Therefore, rules built on a fixed opcode pattern cannot be applied across all JDKs/compilers without checking conditions.

### Differences That Must Be Recorded

| Fact | Why Does It Affect Analysis? |
|---|---|
| Source/target/release and JDK | Feature semantics, APIs, and bytecode formats may differ |
| Compilers and annotation processors | May generate code or transform what the analyzer sees |
| Classpath/module path | Affects type resolution, overloads, targets, and summaries |
| Post-build bytecode | May lag behind newest source if build/cache is stale |
| Generated code and dependency versions | Alters call paths or contracts application code relies upon |
| Preview/language features | Analyzer must support syntax/bytecode and related models |

When an IDE warns differently from CI, do not blame a “less smart” algorithm if the two environments are actually analyzing different program versions or classpaths.

## 8. Reflection and Class Loading: Visible Classes Are Not Necessarily All Runtime Classes

Example:

```java
static Object create(String className) throws ReflectiveOperationException {
    Class<?> type = Class.forName(className);
    return type.getDeclaredConstructor().newInstance();
}
```

When `className` comes from configuration, a static analyzer cannot know exactly which classes load at runtime. Actual call targets, constructors, and side effects depend on class names, class loaders, module accessibility, and classes available in deployment.

A tool may choose:

1. **Closed-world assumption:** considers only currently known classes; more efficient, yet conclusions hold only if runtime classes stay within the assumed set.
2. **Open-world/conservative model:** accounts for unknown targets or marks unknown; misses less yet may over-warn.
3. **Reflection model configuration:** supplies metadata, target lists, or framework-specific rules.

No strategy automatically proves “all loaded classes are known.” An application using plugins or post-deployment extensions can invalidate a prior scan's closed-world assumption.

### Proxies, ServiceLoader, and MethodHandle

Java also supports dynamic invocation via `java.lang.reflect.Proxy`, `ServiceLoader`, `MethodHandle`, lambdas, and `invokedynamic` mechanisms. These call paths may not appear as direct calls to application methods in source.

Example:

```java
ServiceLoader<Formatter> providers = ServiceLoader.load(Formatter.class);
for (Formatter f : providers) {
    System.out.println(f.format("data"));
}
```

This is illustrative code assuming the application defines a `Formatter` interface and matching providers. The actual provider set depends on provider/module configuration resources and the class-loading environment. If the analyzer cannot read those config sources, omitting a provider can cause false negatives; assuming any provider might run can cause extra warnings.

## 9. Native Calls and Off-Heap Memory

A `native` method can execute behaviors outside standard Java bytecode:

```java
class DeviceBridge {
    native int readDevice();
}
```

There is no Java body in `readDevice` for the tool to inspect directly. Similarly, JNI and mechanisms interacting with native code or off-heap memory can alter state in ways an intraprocedural Java model cannot observe.

When encountering a call with unknown internals, options include:

| Assumption About External Function | Advantage | Risk |
|---|---|---|
| Assume no mutations and always safe return | Very fast | Can be unsound if function mutates heap/throws |
| Assume it can mutate reachable locations and return anything | Conservative in many cases | Loss of precision, more warnings |
| Use summary based on docs/API contract | Balanced when contract accurate | Contract may be incomplete, wrong, or wrong version |
| Analyze native code with separate tool | Adds evidence | Requires tooling/semantics/scope beyond Java |

For security analysis, **one cannot infer “no taint enters a native call” simply because no Java code forwards it to a sink**. Native code can process data, access resources, or call back into Java.

## 10. Libraries Are Not Harmless Black Boxes

A library method can:

- Return a value or `null` depending on input.
- Throw an exception without completing normally.
- Mutate passed objects or data reachable from them.
- Read/write static fields or global state.
- Invoke callbacks, open resources, spawn threads, or perform I/O.
- Return a new object, share an old one, or return a view over existing data.

### Example of Side Effects via Aliasing

```java
static void appendSuffix(StringBuilder target) {
    target.append("-done");
}

static String use() {
    StringBuilder text = new StringBuilder("task");
    StringBuilder alias = text;
    appendSuffix(alias);
    return text.toString(); // "task-done"
}
```

If `appendSuffix`'s summary merely says “returns `void`, no effects,” the analyzer may deduce `text` still holds `"task"`. Yet the call actually mutates **the object referenced by both variables**, without reassigning the `alias` reference.

Heap and alias analysis must know **which locations** a called method can write. For shared library methods, an overly coarse summary can cause false positives or false negatives depending on whether it drops or widens effects.

### Inconsistent Contracts, Annotations, and Documentation

An API may be described via Javadoc, nullness annotations, taint models, or custom method summaries. Never assume:

- Every `@NonNull` annotation shares identical semantics across all libraries.
- Every unannotated parameter is implicitly nullable or non-null.
- A function named `sanitize` is safe for all sinks and encodings.
- Getter methods are always *pure* with no side effects.

Tool contracts must also match actual dependency versions. If a library changes behavior while the analyzer keeps an old summary, conclusion guarantees can break.

## 11. Callbacks and Frameworks Invert Control Flow

In framework-based code, many methods are not invoked directly by application code:

```java
interface EventListener {
    void onEvent(String payload);
}

static void register(EventSource source, EventListener listener) {
    source.addListener(listener);
}
```

This example assumes `EventSource` is an application/library type providing `addListener`. The framework runtime invokes `listener.onEvent` on matching events, even though a static analyzer searching application code for direct `onEvent` calls may find none.

In web or dependency-injection applications, containers can also:

- Instantiate objects via constructors or factories.
- Invoke lifecycle callbacks and interceptors.
- Route requests to methods based on annotations/configuration.
- Trigger asynchronous execution after the initial caller has returned.

If entry points and callbacks are not modeled, an interprocedural analysis may consider code “unreachable” even though runtime actually invokes it. Taint analysis must identify request parameters, message payloads, and similar sources **in the framework context**, rather than starting only from `main(String[] args)`.

**Summary:** framework models are part of **environment and library assumptions**, not cosmetic details. They affect both call graphs and data flow.

## 12. Filesystems, Networks, and Databases Lie Outside the Source Graph

Example:

```java
static String readConfig(java.nio.file.Path file)
        throws java.io.IOException {
    return java.nio.file.Files.readString(file);
}
```

Much of `readString`'s behavior depends on **external state**:

- Does the file exist, and is it a regular file or symlink?
- Does the running user have read permission?
- Can another process alter contents during reading?
- Are encoding and format suitable?
- Is the filesystem encountering an I/O error?

An analyzer looking only at source cannot know the answers on all future servers. It may adopt a conservative model “call may throw `IOException`” and place read contents into an unknown value domain, or rely on specific deployment/config assumptions.

### Databases

```java
static void load(java.sql.Connection connection) throws java.sql.SQLException {
    try (java.sql.PreparedStatement ps =
             connection.prepareStatement("SELECT id FROM users WHERE id = ?")) {
        ps.setInt(1, 1);
        try (java.sql.ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getInt("id"));
            }
        }
    }
}
```

Outcomes depend on driver, schema, transactions, permissions, data state, isolation levels, and network connectivity. Static analysis can prove a statement uses `PreparedStatement` for data values **under modeled APIs**, yet cannot infer from that alone that the database has a `users` table, the account has read privileges, or the transaction will succeed.

**Distinction:** proper API usage in Java code and availability/configuration of external resources are **two different categories of properties**.

## 13. Time, Randomness, Locale, and Runtime Configuration

```java
static String message() {
    String mode = System.getProperty("app.mode", "dev");
    return mode + ":" + java.time.LocalDate.now();
}
```

The return value depends on:

- System property `app.mode` at runtime.
- System clock and timezone used to determine today's date.
- Specific JVM configuration and runtime conditions.

If an analyzer defaults `app.mode == "dev"` across all deployments, it may miss behaviors occurring in production. If a test runs only in one timezone, it does not prove correctness across all timezones.

Another example:

```java
String normalized = "I".toLowerCase(java.util.Locale.getDefault());
```

Case conversion can depend on locale. For identifiers/protocols needing stable output, `Locale.ROOT` or an explicit requirement-matched locale may be needed; never treat the default locale as a constant proven from code.

For randomness, UUIDs, `System.nanoTime()`, or scheduler timing, tools must rely on models/assumptions about nondeterministic sources. One test run consistently yielding one result **does not prove** other runs will match.

## 14. Concurrency and the Java Memory Model: One Sequential Trace Is Not Enough

Consider:

```java
final class Counter {
    int value;
    void increment() {
        value++; // Read, add, then write; not an atomic operation
    }
}
```

If two threads call `increment()` concurrently on **the same object** without synchronization, **lost updates** can occur. Analyzing each thread separately as a sequential instruction stream does not cover all interleavings and visibility effects under the Java Memory Model.

Questions an analyzer must answer:

1. Can two references across two threads alias the same object?
2. Which reads/writes occur concurrently and conflict?
3. Are suitable happens-before relations, locks, or synchronization present?
4. Can libraries spawn threads or async callbacks unseen in the call graph?
5. Which properties are modeled and which lie out of scope?

### `volatile` Does Not Make `value++` Atomic

```java
final class VolatileCounter {
    volatile int value;
    void increment() {
        value++;
    }
}
```

`volatile` provides visibility and ordering guarantees under the JMM, yet `++` consists of multiple operations and does not become **an atomic increment** merely via the modifier. To increment counters safely across threads, use `AtomicInteger.incrementAndGet()` or proper locking.

**May-alias alone does not prove a data race.** One must also consider whether there are at least two conflicting accesses, concurrency possibility, and synchronization relations. Conversely, an analyzer lacking a concurrency model should not declare “no data races” merely because it sees no duplicate writes in one thread.

## 15. Impact of Exceptions, `finally`, and Resource Closing

```java
static String firstLine(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

To assess resource leaks and result nullness, distinguish:

- `newBufferedReader` may fail to open the file and throw `IOException`.
- `readLine` can return `null` at end-of-stream.
- `readLine` can throw an exception.
- `try-with-resources` attempts to close the resource when exiting scope per Java semantics.
- `close` itself can throw an exception; Java defines **suppressed exceptions** rules when both try body and close throw.

An analyzer checking only the normal completion edge of `readLine` can miss exception scenarios. An analyzer assuming `readLine` always returns a non-null string can miss NPEs at call sites.

### Do Not Generalize from Method Names

Not every API named `close` uses the same state machine. In a resource abstract domain, a tool may track `OPEN`, `CLOSED`, and `MAYBE_CLOSED`, yet rules for “read after close” and idempotence depend on **each specific class's contract**.

Thus, proving “no leaks” typically requires modeling **exceptional paths, resource aliasing, callbacks retaining resources, and library close behaviors**.

## 16. Untrusted Environments and Security Rules

Taint analysis tracks whether data from an **untrusted source** can reach a **sensitive sink**:

```java
static void findUser(java.sql.Connection c, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    try (java.sql.Statement s = c.createStatement()) {
        s.executeQuery(sql);
    }
}
```

If `userInput` originates from an HTTP request or similar source, concatenating it directly into SQL poses an injection risk. Yet an analyzer inspecting only this function might not know the true source of `userInput`, caller validation policies, SQL driver type, or access controls.

API-appropriate fix for **SQL data values**:

```java
static void safeFindUser(java.sql.Connection c, String userInput)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement ps = c.prepareStatement(
            "SELECT id FROM users WHERE name = ?")) {
        ps.setString(1, userInput);
        try (java.sql.ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getInt("id"));
            }
        }
    }
}
```

The difference is not only in the snippet; a security model must know which APIs are sinks, how prepared statements handle bound parameters, which data is considered untrusted, and whether inputs appear in other contexts (SQL identifiers, HTML, shell commands…).

### Filters Are Not “Safe for Every Context”

An HTML escaper does not replace SQL parameterization; validating email format does not automatically neutralize dangerous characters in shell commands. Analyzers can err if they mark data generally `SANITIZED` for all sinks after an arbitrary string-processing function.

| Missing Model | Possible Consequence |
|---|---|
| Unaware request handler is an entry point | Misses input source |
| Unaware query builder function is a sink | Misses taint flow to DB |
| Treats any sanitizer as cleaning all contexts | Misses defects at other sinks |
| Merges trusted/untrusted paths into one state | Over-warns on genuinely trusted values |
| Blind to side effects of mutable builders | Loses taint flow across object aliases |
| Unaware of deployment config | Misses API/call path enabled in production |

A taint warning identifies **risk along a modeled information flow**, without proving a successful exploit. Conversely, no warning does not prove input is safely handled at every sink.

## 17. When an Analyzer May Choose “Unknown”

Upon encountering a bodyless call or missing dependency, a tool may:

- Infer a **top/unknown state** covering many possible values.
- Use a prebuilt library summary.
- Skip certain out-of-scope properties and log the limit.
- Halt due to timeout, out-of-memory, or path budget.
- Analyze a smaller region or mark analysis incomplete.

Do not treat all these behaviors identically.

| Reaction | Possible Meaning | What to Verify |
|---|---|---|
| SMT solver `UNKNOWN` result | Could not prove SAT or UNSAT | Query, timeout, supported theories |
| `TOP` state in abstract domain | Can represent any value in the domain | Which possibilities remain for the concrete operation |
| Unscanned file/module | No results for that region | Scope, build/exclusions |
| Rule disabled | That rule's property was not checked | Ruleset, profile, version |
| Unknown side effects in function summary | May need to widen heap state | Rules handling external functions |
| Timeout with partial report | Conclusion on only part of the run | Does the tool flag incomplete? |

**No warnings** differs from **proven bug-free**. Confidence levels must tie back to property definitions, coverage, and real assumptions.

## 18. Why Can't Static Analysis Fully Replace Testing?

There are limits deeper than mere CPU shortages:

1. **Infinite or massive paths and states:** loops, recursion, dynamic heaps, and unbounded data make full exploration prohibitively costly.
2. **Information appearing only at deployment:** keys/certificates, DB data, network policies, permissions, timezones, or plugins are absent from source.
3. **Mutating environments:** other processes modifying files, network failures, new threads spawning, configs updating.
4. **General properties have decision limits:** no general algorithm both halts and accurately decides all non-trivial behavioral properties across all sufficiently expressive programs. Practically, tools use abstractions, bound scope, or allow inconclusive outcomes.

This does not render static analysis useless. It shows tools must combine with **unit/integration tests, fuzzing, review, runtime monitoring, and verifiable deployment assumptions**. Each method produces a different kind of evidence.

**Example:** a unit test reproducing `ArithmeticException` with `value == 0` is real bug evidence for one input. Static analysis can examine more paths than tests yet may not supply concrete inputs. Dynamic testing cannot by itself prove safety across all inputs solely from a few passing runs.

## 19. Distinguishing Precision from Missing Models

Two situations look similar on a dashboard yet have different root causes:

### Case A — Conservative Yet Coarse Model

```java
static int choose(boolean flag) {
    int x = flag ? 1 : 3;
    if (x == 2) {
        return 10 / (x - 2);
    }
    return x;
}
```

At the join point, an interval domain may compute `x ∈ [1,3]`, including unreachable value 2. An interval-only analyzer may warn about division by 0. This is a **potential false positive due to precision loss in approximation**, even though the division operator and input values were modeled accurately.

### Case B — Missing Real Behavior

```java
static void callExternal(Callback callback) {
    callback.run();
}
```

Suppose `Callback.run()` has an implementation writing a shared field or throwing an exception, yet the analyzer's call graph omits it because it is dynamically loaded. The tool can miss a real behavior. This is **missing coverage/model**, which cannot be fixed merely by increasing interval-domain precision.

| Indicator | Overly Coarse Approximation | Model Missing Behavior |
|---|---|---|
| Possibility set | Typically **too wide** | May be **too narrow** |
| Dominant flaw | False positive | False negative |
| Remediation direction | Better data domains, path/context sensitivity, refinement | Expand call graph, framework/library/native models, scope |
| When evaluating | Prove reported path infeasible | Find real behavior that went unanalyzed |

In practice, one tool can simultaneously lose precision in one area and miss coverage in another. Never attribute all wrong outcomes to a single cause.

## 20. Standalone Java Lab: Which Results Can Be Proven?

Create `ModelLimitsLab.java`:

```java
import java.util.Locale;

public final class ModelLimitsLab {
    private ModelLimitsLab() {}

    static final class Holder {
        String text;
        Holder(String text) {
            this.text = text;
        }
    }

    static int overflow() {
        return Integer.MAX_VALUE + 1;
    }

    static boolean nanCheck(double value) {
        return value != value;
    }

    static void mutate(Holder receiver) {
        receiver.text = null;
    }

    static String callWithAlias() {
        Holder first = new Holder("safe");
        Holder second = first;
        mutate(second);
        return first.text;
    }

    static String runtimeMode() {
        return System.getProperty("sample.mode", "default");
    }

    static String lowerInRootLocale(String input) {
        return input.toLowerCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println("overflow=" + overflow());
        System.out.println("nan=" + nanCheck(Double.NaN));
        System.out.println("aliasNull=" + (callWithAlias() == null));
        System.out.println("rootLocale=" + lowerInRootLocale("JAVA"));
        System.out.println("mode=" + runtimeMode());
    }
}
```

Compile and run:

```bash
javac ModelLimitsLab.java
java ModelLimitsLab
```

Output in an environment **without passing** system property `sample.mode`:

```text
overflow=-2147483648
nan=true
aliasNull=true
rootLocale=java
mode=default
```

Then run:

```bash
java -Dsample.mode=production ModelLimitsLab
```

The last line becomes `mode=production`; earlier lines stay the same. Static analysis inspecting only `runtimeMode()` without a contract on system properties must account for the environment potentially supplying values other than the default.

### Three-Layer Breakdown

| Code Line | Primary Dependency | Risk of Wrong Conclusion If... |
|---|---|---|
| `Integer.MAX_VALUE + 1` | Java integer model | Assuming addition never overflows |
| `value != value` with NaN | Floating-point model | Applying mathematical real-number rules |
| `mutate(second)` | Side effects, heap, aliasing | Assuming parameters only mutate local copies or pure functions |
| `toLowerCase(Locale.ROOT)` | Library contract and chosen locale | Assuming all lowercasing is locale-independent without checking arguments |
| `System.getProperty(...)` | Runtime environment and library | Treating default as always the runtime value |

### Extension Step

Add:

```java
static int risky(String raw) {
    int n = Integer.parseInt(raw);
    return 100 / n;
}
```

List inputs producing normal results, `NumberFormatException`, and `ArithmeticException`. Verify with tests that handle exceptions so a crash does not abort other trials. If an analyzer is available in your project, observe warnings without assuming the tool detects every case.

## 21. Workflow for Reading Warnings Considering Models and Environments

When a tool reports `possible null dereference`, `division by zero`, `resource leak`, `tainted data`, or a concurrency risk, do:

1. **Identify the warning:** tool name, version, rule ID, severity, property class, and source/bytecode location.
2. **Bound code scope:** method, callers, CFG paths, exception edges, classpath, source sets, and dependencies actually analyzed.
3. **Determine language model:** are `int`/`long`, floats, null, runtime types, class loading, heap, JMM… accurately supported for this construct?
4. **Determine library model:** are bodies, attached sources, summaries, annotations, or contracts used? Any hidden callbacks, aliases, or side effects?
5. **Determine environment assumptions:** where do inputs come from; what are OS/DB/file/network/timezone, permissions, profiles, or runtime plugins?
6. **Separate possibility from evidence:** does the abstract state merely say “may” fail, or is there a feasible path and reproducible test?
7. **Seek counterexamples:** for seemingly false alarms, find an invariant/context ruling out the path; for seemingly real bugs, craft a minimal test preserving essential properties.
8. **Record verifiable conclusion:** true positive, false positive, or needs investigation; suppress only with clear evidence and narrow scope.

### Triage Note Template

```text
Tool / version   :
Rule ID          :
Commit / JDK     :
Source / bytecode:
Classpath / libs :
Observed warning :
Risky operation  :
Relevant CFG path:
Language modeling assumptions:
Library / callback summary:
Runtime environment assumptions:
Reproduction evidence:
Conclusion       : true positive / false positive / needs investigation
Follow-up action :
```

An un-reproduced warning is not automatically a false positive. You may not yet have constructed the right input, dependency, call path, config, or thread order to trigger it. Conversely, an `SAT` warning in a symbolic model does not automatically prove a real bug if the formula uses assumptions mismatching the JVM.

## 22. Integrating into IDEs, Builds, and CI Without Overstating Guarantees

| Context | Analysis Benefit | Limits to Check |
|---|---|---|
| **IDE** | Early feedback, navigation to risky usages | May see only partial project, classpath, or unbuilt state |
| **Local build** | Analyzes source/bytecode synced with build | JDK, compiler, annotation processors, test/generated code, dependencies |
| **CI** | Consistent commit checks, enforces quality gates | Caches, scope, tool versions, profiles, time and resource limits |
| **Production monitoring** | Observes real behavior post-deploy | Sees only executed runs and collected signals; does not replace proof |

Some common tools:

- **SpotBugs:** typically analyzes bytecode; requires appropriate classes/dependencies and detector models.
- **PMD:** typically inspects source/AST with type resolution; data-flow depth varies by rule/version.
- **Error Prone:** checks during Java compilation; not every checker solves interprocedural problems by default.
- **Reporting platforms like SonarQube:** aggregate issues and quality gates; guarantee scope depends on configured analyzers/rules.

Never claim these tools “verified the entire application” merely because the dashboard shows zero remaining issues. A rule checker can detect useful bug patterns without being designed as a sound proof across all Java paths.

### Reproducibility Checklist

| Factor | What to Record |
|---|---|
| Code revision | Specific commit/hash and branch |
| Compiler | JDK, release/source/target, and build method |
| Dependencies | Library versions, classpath/module path |
| Analyzer | Name, version, ruleset, plugins/config |
| Scope | Source sets, exclusions, generated code, tests |
| Output | Warnings, counts, severities, baselines, filters |
| Budgets | Timeout, memory, path depth, analysis completion |
| Assumed environment | Profiles, properties, DB/files/network if rules depend on them |

When changing tool version, JDK, or classpath, warning counts can change simply because **precision, library models, or scan scope changed**, not necessarily because business code quality rose or fell. Keeping builds/scans reproducible helps separate the two causes.

## 23. Case-Study Exercises

### Exercise A — Integer Modeling

Given:

```java
static boolean alwaysLarger(int x) {
    return x + 1 > x;
}
```

1. Find a value of `x` yielding `false`.
2. Explain why analysis using mathematical integers reasons wrongly.
3. State how abstract interpretation or SMT bit-vectors avoid the mistake.

**Check:** `x = Integer.MAX_VALUE` yields `false` because `x + 1` wraps to `Integer.MIN_VALUE`.

### Exercise B — Library Contracts and Exceptions

Given:

```java
static int parse(String raw) {
    return Integer.parseInt(raw);
}
```

List what must be known for analysis: accepted strings, null input, out-of-`int`-range numbers, exceptions, and caller conditions. Then discuss the harm if a summary always produces an arbitrary `int` with **no exceptional exit**.

### Exercise C — Reflection and Class-Loading Environment

Given:

```java
static Object create(String name) throws ReflectiveOperationException {
    return Class.forName(name).getDeclaredConstructor().newInstance();
}
```

1. If `name` comes from a runtime property, what must the call graph know?
2. How can a closed-world assumption lead to false negatives?
3. How can an overly conservative model produce false positives?
4. Which deployment assumptions would you record when evaluating reports?

### Exercise D — Aliasing and Exceptions

Given:

```java
static void clear(StringBuilder data) {
    data.setLength(0);
}

static int example() {
    StringBuilder a = new StringBuilder("123");
    StringBuilder b = a;
    clear(b);
    return a.length();
}
```

1. Predict the actual output.
2. Why is a summary “clear does not mutate objects” wrong?
3. Explain what else must be checked if `clear` resides in a library without source.

**Check:** result is 0; `a` and `b` hold references to the same `StringBuilder`.

### Exercise E — Timezones and Environment

Given:

```java
static java.time.LocalDate today() {
    return java.time.LocalDate.now();
}
```

What can static analysis prove about return type and control flow? Can it prove the **exact date** for all servers? If business logic depends on a fixed timezone, how should the API/design change so the runtime environment does not become a hidden assumption?

### Exercise F — Two Scan Results Disagree

A warning appears only in CI, not when opening the project in the IDE. List at least six facts to compare: commit, JDK, built bytecode, classpath, rule version, exclusions, generated code, plugins/caches, and limits. Distinguish **differing models** from **a genuinely new buggy path introduced in code**.

### Exercise G — Security Entry-Point Analysis

Consider a real web application with a helper concatenating SQL from strings. Trace **source**, **data-flow/aliasing**, **sink**, library contracts, sanitizers, and DB config. Propose removing value concatenation into SQL using prepared statements. Conclude false positive only with proof that the dangerous path is infeasible; do not rely on your sample request not failing.

### Exercise H — Build a Limits Table for Your Current Tool

Pick a real Java rule currently running on a project. No new tool needed. Build a table:

| Scope | Evidence / Limit |
|---|---|
| Language | Which types/expressions/exceptions does the rule analyze? |
| Libraries | Which summaries and dependencies are accounted for? |
| Environment | Which input/OS/DB/network/configs are assumed? |
| Paths | Which CFGs, callbacks, reflection, and concurrency are in scope? |
| Conclusion | What is proven; what remains unknown |
| Verification | Matching tests, stack traces, contracts, or rule docs |

If the tool emits no warnings on the example, record **no issues found in the examined configuration**; do not invent rule IDs or assume safety was proven.

## 24. Misconceptions to Avoid

1. **“Static analysis with source code knows all runtime behavior.”** False: class loading, libraries, external state, and concurrency may lie outside the model.
2. **“No warnings means the application is proven bug-free.”** Must know scope, properties, and assumptions.
3. **“Soundness means never over-warning.”** Soundness for safety properties can accompany conservative alarms.
4. **“Java `int` simply obeys mathematical integers.”** Bit width and overflow must be considered.
5. **“Every division by 0 throws an exception.”** Distinguish integers from floating point.
6. **“Static type `Object[]` lets any object be stored in the runtime array.”** Java checks the actual array element type too.
7. **“Library functions without source must have no side effects.”** Cannot conclude without a contract.
8. **“Null annotations are interpreted identically by every tool.”** Depends on specification and analyzer.
9. **“Reflection without an explicit call site means code is never called.”** Runtime can still invoke it dynamically.
10. **“`volatile` makes `++` atomic.”** No.
11. **“One sanitizer is safe for every sink.”** Safety must match the context.
12. **“Not immediately reproducible means false positive.”** May lack the input, environment, or thread ordering.
13. **“SAT on a symbolic path is definitely a production bug.”** Needs accurate model and execution evidence.
14. **“UNKNOWN is proof of no bugs.”** UNKNOWN means insufficient evidence to conclude.
15. **“Unchanged dashboard means unchanged deployment.”** Runtime configs, libraries, data, and permissions may have changed.

## 25. End-of-Lesson Self-Check Questions

1. Distinguish **Java/JVM behavior**, **library summaries**, and **environment assumptions** with one example each.
2. When is a “no bugs” conclusion from a static analyzer valid, and where do its limits lie?
3. Why is `Integer.MAX_VALUE + 1` a good probe for catching broken integer models?
4. Why does `Double.NaN == Double.NaN` differ from the reflexive law of mathematical reals?
5. Which exception can an analyzer seeing only `Object[]` miss, and why?
6. If `Class.forName` takes a string from configuration, what evidence is needed to determine call targets?
7. What side effects can a library call cause beyond returning a value?
8. Why can lambdas, callbacks, and dependency injection leave call graphs incomplete?
9. Why does using `System.getProperty` or `LocalDate.now()` make outcomes environment-dependent?
10. How do you analyze aliasing when two threads may share an object? What else is needed to conclude a data race?
11. If a tool only reports `MAYBE_NULL`, do you have proof of an actual null dereference yet?
12. How does handling a solver `UNKNOWN` result differ from `UNSAT`?
13. Which library or environment limits can cause false negatives, and which approximations can cause false positives?
14. Why do prepared statements not by themselves prove database access permissions or that queries will succeed?
15. When comparing IDE and CI results, which variables must you hold constant or record?

**Remember:** The value of Java static analysis results depends not only on **algorithms** but also on **language/JVM models, library/framework contracts, and runtime environment assumptions**. An accurate yet coarse model can over-warn; a model missing real behaviors can miss bugs. Reading warnings credibly means identifying **the checked property, covered paths and behaviors, assumed conditions, and unknown outcomes**, then cross-checking against tests, API docs, build configs, and deployment environments. Only within those verified boundaries should a conclusion be stated as a **guarantee**.
