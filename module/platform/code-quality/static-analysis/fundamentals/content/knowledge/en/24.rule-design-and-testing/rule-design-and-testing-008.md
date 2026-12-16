# Checking Inference Limits and Library Models

## Learning Objectives

A Java static analysis tool does not see the entire runtime behavior of a program. It reasons from source, bytecode, types, control flow, data flow, and assumptions about external libraries. When a call passes through an API the analyzer does not understand, conclusions can become **too conservative**, **too optimistic**, or **inconclusive**.

This lesson belongs to the **Rule Design and Testing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. We will learn how to recognize inference limits, design and verify **library models**, and test them using Java examples with concrete data paths and contracts. The focus covers nullness, taint/source–sink, side effects, aliases/ownership, resource lifecycles, exception flow, callbacks, and dynamic dispatch.

After this lesson, you will be able to:

1. Distinguish **detector limits**, **missing input data**, **missing library models**, and **bugs in the model itself**.
2. Explain soundness, precision, false positives, false negatives, and unknown status in practical static analysis contexts.
3. Describe the role of library models for return values, nullness, taint, side effects, aliases, resource ownership, and exceptions.
4. Identify faulty or outdated models that can generate false alarms or hide real vulnerabilities.
5. Design test fixtures for library APIs, including positive, negative, boundary, and regression cases.
6. Verify models match exact classes, method signatures, overloads, dependency versions, and actual bytecode.
7. Integrate model verification into IDE, build, and CI while publicly documenting unresolved limits.

## 1. Why Do Analyzers Need Library Models?

A Java application routinely calls many APIs outside its own module source code:

- JDK: `String`, `Objects`, `Files`, `Collections`, `ByteBuffer`, `ExecutorService`.
- Third-party libraries: JSON parsers, HTTP clients, JDBC drivers, ORMs, logging, crypto.
- Frameworks: dependency injection, callback lifecycles, routing, serialization, event buses.
- Native code, reflection, or plugins loaded at runtime.

The analyzer might have source/bytecode for some libraries, yet cannot always—nor should it always—deeply analyze every implementation. A **library model** supplies abstract information about an API’s behavior so rules can continue reasoning across library boundaries.

For example, when seeing:

```java
String normalized = externalTextLibrary.normalize(input);
```

The analyzer needs to know:

- Can the method return `null`?
- Can the result contain caller-controlled data?
- Does the method mutate input objects?
- Is the result a fresh object or an alias of an argument?
- Can the method throw exceptions?
- Does it sanitize data for a specific sink?
- Does it invoke callbacks immediately or store them to invoke later?

Without answers, the analyzer may mark the result **unknown**, apply a conservative assumption, or fall back to a default summary. Specific behavior depends on the product and detector.

### 1.1. Models Are Contracts for the Analyzer, Not Replacements for Implementations

A model may state:

```text
API: java.util.Objects.requireNonNull(Object)

Precondition:
    arg0 may be null

Normal return:
    return aliases arg0
    return is NON_NULL

Exceptional behavior:
    throws NullPointerException if arg0 == null

Side effects:
    no mutation of arg0
```

This is an **abstract semantic description**. The model does not alter library code, does not change runtime execution, and does not prove that the implementation obeys the contract.

If a model falsely states a method always returns non-null when the implementation can return null, the analyzer may miss an NPE path. If a model falsely states a method returns sanitized data, the analyzer may miss an injection vulnerability. **A wrong model can be more dangerous than having no model**, because it creates a false sense of verification.

### 1.2. Information Categories Typically Represented by Models

| Category | Questions the Model Answers | Rules Using It |
| --- | --- | --- |
| **Type/dispatch** | Which types, overloads, and target implementations can be called? | Type checking, call graphs |
| **Nullness** | Can parameters/results be null? | Null dereference |
| **Value/range** | Which value range does the result lie in? | Division by zero, bounds |
| **Taint** | Where does untrusted data propagate from sources? | SQL/command/path injection |
| **Sanitization/validation** | In which context is data protected? | Security rules |
| **Alias/ownership** | Does the result point to the same object as a parameter/field? | Representation exposure |
| **Side effects** | Which fields, heap, or global state does the method read/write? | Dataflow, concurrency |
| **Resource lifecycle** | Does the method create, close, borrow, or transfer resources? | Resource leaks |
| **Exception flow** | Which exceptions can the method throw and under what conditions? | Exceptional CFG |
| **Callback** | When, how many times, and synchronously or asynchronously is a callback run? | Interprocedural flow |

Not every model needs all fields. A small model accurate for the property under check can be far more valuable than a sprawling model full of unverified assumptions.

## 2. Inference Limits: Four Concepts to Distinguish

### 2.1. Soundness

From an abstract interpretation perspective, an analysis **sound** with respect to a defined property and semantic model must ensure that possible concrete behaviors are not dropped from the abstraction merely because the analysis simplified.

Intuitively: if a runtime path can violate the property under consideration, a sound over-approximating analysis must not silently omit that path from its represented behaviors.

In return, a sound model can include **actually impossible states**, leading to false positives.

### 2.2. Completeness

An analysis complete in the strong sense would pinpoint all relevant behaviors with zero spurious behaviors. For general programs and sufficiently expressive properties, no practical tool can always terminate and solve every question perfectly.

In real tools, “complete” is often used in a narrower operational sense—for example, all targets were processed by the task. Never confuse **run completed** with **mathematically complete analysis**.

### 2.3. Precision

**Precision** describes how closely abstract results match real behavior. Losing variable correlations, merging distinct objects, or merging call contexts reduces precision.

For example, two variables with correlated values:

```java
int divisor;
int numerator;
if (premium) {
    divisor = 2;
    numerator = 4;
} else {
    divisor = 4;
    numerator = 8;
}
return numerator / divisor;
```

On both branches, the result is 2. If the analyzer only retains two independent intervals:

```text
divisor   ∈ [2,4]
numerator ∈ [4,8]
```

it may lose the relation `numerator = 2 * divisor`. Here the divisor interval still excludes 0, yet for a property needing correlation between two variables, losing that relationship causes false alarms or imprecise conclusions.

### 2.4. False Positives, False Negatives, and Unknown

| Outcome | Meaning | Action |
| --- | --- | --- |
| **False positive** | Finding corresponds to no feasible violating path under real semantics | Provide counterproof, improve model, or refine rule |
| **False negative** | In-scope bug the rule should have detected yet failed to report | Investigate models, scope, rules, and missed paths |
| **Unknown / inconclusive** | Insufficient information to conclude | Supply models/evidence or keep unverified status |
| **Not analyzed** | Target/rule was not processed | Do not infer safety |
| **True positive** | Real violating path exists under stated conditions | Fix code or mitigate risk |

**Unknown is neither a false positive nor “no finding.”** If a native or reflective library prevents the analyzer from knowing how a value is created, unknown may be the appropriate conclusion.

## 3. Example of a Wrong Model Hiding a Security Alert

Suppose an application calls a helper:

```java
final class LegacyText {
    private LegacyText() {}

    static String normalize(String value) {
        return value == null ? "" : value.trim();
    }
}
```

The method only strips leading/trailing whitespace and converts null to an empty string. It **does not escape SQL**, does not bind parameters, and does not make data safe for an SQL parser.

Caller code:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static void search(Connection connection, String userInput)
        throws SQLException {
    String normalized = LegacyText.normalize(userInput);
    String sql = "SELECT id FROM accounts WHERE owner = '"
            + normalized + "'";

    try (Statement statement = connection.createStatement();
         ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            System.out.println(result.getLong("id"));
        }
    }
}
```

If a model author declares `LegacyText.normalize` as an **SQL sanitizer**, the analyzer may sever the taint flow from `userInput` before `executeQuery`. That is a **wrong model**, because `trim()` does not prevent data from altering SQL structure.

### 3.1. Accurate Model for This Method

Conceptually:

```text
LegacyText.normalize(String arg0):
    return nullness:
        NON_NULL
    return taint:
        preserves untrusted input influence
    transformation:
        trims leading/trailing whitespace
        null maps to empty string
    sanitizes SQL:
        NO
```

The method can return an empty string on null input, yet on non-null input its content remains caller-influenced. **Nullness and taint are two independent properties**: a non-null result can still carry untrusted data.

### 3.2. Fixing at the Sink

For queries with dynamic values, use parameter binding:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void searchSafely(Connection connection, String userInput)
        throws SQLException {
    String normalized = LegacyText.normalize(userInput);
    String sql = "SELECT id FROM accounts WHERE owner = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, normalized);
        try (ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getLong("id"));
            }
        }
    }
}
```

Placeholder `?` binds **data values** separately from SQL structure. It does not arbitrarily replace table/column names; dynamic identifiers require an allowlist or dedicated safe mapping.

### 3.3. Lessons When Modeling Sanitizers

- Sanitization is always **context-bound**. HTML text, HTML attributes, JavaScript strings, URLs, shell arguments, and SQL have distinct rules.
- Validation only constrains data to a specific policy; it does not implicitly escape for every sink.
- Words like `trim`, `replace`, `encode`, or `escape` in a method name do not prove safety.
- Models must identify **source, transformation, sink context, and conditions**.
- Without strong evidence for a sanitizer, never declare it a universal sanitizer.

## 4. Nullness Models: Conditional Non-Null

A helper can return non-null under normal conditions yet throw or return null on another branch.

```java
import java.util.Map;

final class UserDirectory {
    private final Map<String, String> names;

    UserDirectory(Map<String, String> names) {
        this.names = Map.copyOf(names);
    }

    String find(String id) {
        return names.get(id);
    }
}
```

`Map.get` can return null when a key has no mapping. Creating the map via `Map.copyOf` does not make `get`’s result non-null.

Caller:

```java
static int nameLength(UserDirectory directory, String id) {
    return directory.find(id).length();
}
```

If a model states `UserDirectory.find` always returns non-null, a nullness rule can miss the NPE when the key is absent.

### 4.1. Reasonable Model

```text
UserDirectory.find(String id):
    return type:
        String
    return nullness:
        MAYBE_NULL
    condition:
        key absent -> null
    side effects:
        no mutation of directory state
```

If the API also provides `requireName(id)` throwing when a key is missing, model it separately:

```text
requireName(id):
    normal return -> NON_NULL
    absent key -> throws MissingNameException
```

**Never copy one method’s contract onto an overload or another same-named method** just because they belong to the same class.

### 4.2. Guards Must Reflect Real Paths

```java
static int safeNameLength(UserDirectory directory, String id) {
    String name = directory.find(id);
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

The guard checks the exact local value being dereferenced. If code re-invokes a getter that has side effects or mutating state between two calls, the model cannot blindly assume identical results:

```java
static int unstableLength(NameProvider provider) {
    if (provider.name() == null) {
        return 0;
    }
    return provider.name().length();
}

interface NameProvider {
    String name();
}
```

A model asserting `name()` returns the same value across every call is wrong if implementations can change or return different results. Rely on real contracts for stable APIs; otherwise, retain the possibility of change in the model.

## 5. Side Effects and Aliases: Does the Method Return a View or a Snapshot?

Two APIs with similar names or return types can have different semantics.

### 5.1. Unmodifiable View

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

static List<String> viewOf(List<String> source) {
    return Collections.unmodifiableList(source);
}
```

`Collections.unmodifiableList(source)` creates a **view disallowing mutation through the view reference**. Yet if code retains `source` and mutates the original list, the view reflects those changes.

### 5.2. Snapshot List

```java
import java.util.List;

static List<String> snapshotOf(List<String> source) {
    return List.copyOf(source);
}
```

`List.copyOf` creates a list unmodifiable through the list API that does not reflect subsequent structural changes to `source`. However, it **does not deep-copy elements**.

### 5.3. Models Must Differ

```text
Collections.unmodifiableList(source):
    result list structure:
        unmodifiable through result
    result backing storage:
        aliases source structure
    later source mutation:
        visible through result

List.copyOf(source):
    result list structure:
        unmodifiable through result
    result backing storage:
        independent snapshot structure
    element references:
        may still alias mutable elements
```

If a model treats both as “immutable deep copies,” it can miss aliases and side effects. If a model treats both as returning the same source list, it can falsely report on `List.copyOf`.

### 5.4. JUnit Checking the Difference

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class CollectionModelTest {
    @Test
    void unmodifiableViewReflectsSourceMutation() {
        List<String> source = new ArrayList<>(List.of("A"));
        List<String> view = Collections.unmodifiableList(source);

        source.add("B");

        assertEquals(List.of("A", "B"), view);
        assertThrows(UnsupportedOperationException.class,
                () -> view.add("C"));
    }

    @Test
    void copyOfDoesNotReflectLaterStructureChanges() {
        List<String> source = new ArrayList<>(List.of("A"));
        List<String> copy = List.copyOf(source);

        source.add("B");

        assertEquals(List.of("A"), copy);
        assertThrows(UnsupportedOperationException.class,
                () -> copy.add("C"));
    }
}
```

These tests verify the semantics of both APIs in concrete cases. They **do not prove the analyzer loads matching models**; run rule tests over those methods and inspect raw findings.

## 6. Resource Models: Who Owns the Stream and Who Must Close It?

A resource-creating API may transfer ownership to the caller. Without understanding that, a leak detector can over-report or miss leaks.

### 6.1. Factory Creating a New Resource

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static InputStream openFile(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

`Files.newInputStream` creates a new stream. The caller receives the stream and usually must close it after use. A resource model can describe the result as an **owned resource** needing closure or handoff.

Proper caller:

```java
static byte firstByte(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        return (byte) input.read();
    }
}
```

### 6.2. Method Borrowing a Resource

```java
import java.io.IOException;
import java.io.InputStream;

static int readBorrowed(InputStream input) throws IOException {
    return input.read();
}
```

This method receives a stream from its caller and does not close it. If the contract says it is a borrowed resource, the callee not closing it is right. A model asserting “every `InputStream` parameter must be closed inside the receiving method” creates false positives and can make code close resources prematurely.

### 6.3. Ownership Transfer

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static InputStream handOff(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

The method opens the resource and returns it to the caller. Not closing it internally can be right when **ownership is transferred** and the caller assumes closing responsibility.

Models must distinguish:

| Context | Resource Contract | Expectation |
| --- | --- | --- |
| Method opens and uses internally | Method owns | Close on every appropriate exit path |
| Method receives borrowed stream | Caller owns | Callee does not close unless contract requires |
| Method opens and returns to caller | Ownership transfer | Caller closes after receiving |
| Method stores stream in a field | Extended ownership | Requires object-level lifecycle/close contract |

### 6.4. Exceptional Paths Are Also Part of the Model

If a factory throws before returning the resource, there is no handle for the caller to close. If the resource was created and a subsequent wrapper throws, the wrapper may have to close it before propagating. A model stating only “returns owned resource” while ignoring exceptions/partial initialization may fall short for resource lifecycle rules.

Never assume a wrapper API closes resources just because its method name includes `with`, `safe`, or `managed`. Verify implementation or contract.

## 7. Exception Models: Normal Return Is Not the Only Path

A method can:

- Return normally with a value.
- Throw an exception based on input conditions.
- Throw an exception from a dependency.
- Invoke a callback that throws.
- Mutate state before throwing.

Example:

```java
static int parsePort(String value) {
    int port = Integer.parseInt(value);
    if (port < 1 || port > 65535) {
        throw new IllegalArgumentException("invalid port");
    }
    return port;
}
```

A model saying only “return type is `int`” does not suffice to reason about all callers. Rules may need to know:

- Normal return only occurs when `1 <= port <= 65535`.
- Invalid input can throw `NumberFormatException` or `IllegalArgumentException`.
- The method never returns `null` because the return type is primitive.

If a caller writes:

```java
try {
    return parsePort(configValue);
} catch (RuntimeException ignored) {
    return 8080;
}
```

then exceptional edges can lead to the fallback. Analyzers ignoring exception flow may falsely report invalid values in callers or miss side effects that occurred before throwing in another API.

**Exception models must separate declared exceptions, possible unchecked exceptions, and actual throwing conditions.** A `throws` clause does not list all unchecked exceptions.

## 8. Callbacks and Asynchrony: Models Must Know Who Calls Whom

An API can accept a callback and call it immediately, call it later, or call it multiple times. This is a tricky source of interprocedural dependencies without a framework model.

### 8.1. Synchronous Callback

```java
import java.util.function.Consumer;

static void applyNow(String value, Consumer<String> callback) {
    callback.accept(value);
}
```

Here the callback runs synchronously inside the method. Dataflow from `value` can enter the callback’s parameter.

### 8.2. Asynchronous Callback

```java
import java.util.concurrent.Executor;
import java.util.function.Consumer;

static void applyLater(
        Executor executor,
        String value,
        Consumer<String> callback) {
    executor.execute(() -> callback.accept(value));
}
```

The callback may execute after the method returns, on another thread, subject to executor scheduling. An analyzer assuming callbacks run immediately can get wrong:

- Ordering of side effects.
- Thread-safety and visibility.
- Lifetime of captured objects.
- Exception propagation.
- Resource ownership inside lambdas.

### 8.3. Questions a Model Must Answer

1. Is the callback invoked?
2. Is it invoked synchronously or asynchronously?
3. Can it be called zero, one, or multiple times?
4. On which thread(s) can the callback run?
5. Does the callback parameter alias input or a fresh object?
6. Are exceptions from the callback propagated, caught, or routed to another handler?
7. Does the API retain the callback after the method returns?

Without sufficient information, never assume a callback does not run or runs exactly once. An overly optimistic model can miss taint flows or data races.

## 9. Reflection, Native Code, and Frameworks: Hard-to-Model Boundaries

### 9.1. Reflection

```java
Class<?> type = Class.forName(configuredClassName);
Object instance = type.getDeclaredConstructor().newInstance();
```

The instantiated target depends on a configuration string. If the analyzer does not know the config value or does not model reflection, the set of feasible implementations may be incomplete.

A model can:

- Declare valid implementations from controlled configurations.
- Use framework metadata/entry points when supported by the tool.
- Mark dynamic targets unknown when class names come from unverifiable sources.

Do not hard-code a single implementation if real runtime permits other plugins.

### 9.2. Native Methods

```java
final class NativeDigest {
    native byte[] digest(byte[] input);
}
```

A bytecode analyzer sees the native declaration and call, yet does not necessarily see the C/C++ implementation or native state. If no model specifies:

- Whether the result can alias input or is always a fresh array?
- Whether it can return null?
- Whether it mutates the input buffer?
- Whether it retains references via JNI?

then related conclusions must be flagged as limited. Never default native methods to pure or fresh-returning.

### 9.3. Framework Lifecycles

Frameworks can invoke constructors, callbacks, handlers, or methods by convention. A method never called directly in source can still be a runtime entry point.

Example:

```java
final class RequestHandler {
    public void handle(Request request) {
        // Framework calls this method per route/config.
    }
}
```

If the `handle` entry point is not declared to the analyzer, taint flow from HTTP requests may never start; call graphs and findings will be missing. Framework models typically need to specify:

- Entry points and lifecycle hooks.
- Dependency injection and object construction.
- Request/response sources and sinks.
- Callback registration and event dispatch.
- Thread/executor semantics.

Framework models must tie to exact versions and actual configurations, because conventions can change on upgrades.

## 10. Abstract Interpretation and Abstract Domain Limits

An abstract interpreter does not retain every concrete value. It maps real states onto finite or computable **abstract states**.

### 10.1. Concrete State vs. Abstract State

For instance, a Java `int divisor` variable can take several concrete values. An interval domain keeps:

```text
Concrete:
    divisor ∈ {2, 4, 6}

Abstract interval:
    divisor ∈ [2,6]
```

The interval domain is compact and useful, yet if real values are `{2, 6}`, interval `[2,6]` also contains 3, 4, and 5. Those are spurious states introduced by abstraction.

### 10.2. Join

When two branches merge:

```java
int divisor;
if (premium) {
    divisor = 2;
} else {
    divisor = 4;
}
return 100 / divisor;
```

Joining intervals `[2,2]` and `[4,4]` can produce `[2,4]`. Since 0 is not in the interval, a division-by-zero rule can still prove safety in this model.

However, if the branches assign `-2` and `2`, the joined interval `[-2,2]` contains 0 even though neither branch assigned 0. A simple rule may report possible division by zero — a false positive from lost branch info.

### 10.3. Widening and Fixed Points

Loops can produce increasing sequences of values:

```java
int index = 0;
while (condition()) {
    index++;
}
```

The analyzer may need a dataflow fixed point. Widening aids convergence by expanding the abstract domain by a rule; results can be less precise yet guarantee termination in certain domains.

If widening triggers too early, false alarms increase. If loop/iteration limits are too low, results may become unknown or incomplete. **Never treat a fixed point cut short by timeout as a converged fixed point.**

### 10.4. Context Sensitivity

A method called from two callers:

```java
static int divide(int divisor) {
    return 100 / divisor;
}

static int safeCaller() {
    return divide(2);
}

static int unsafeCaller(int input) {
    return divide(input);
}
```

A context-insensitive analysis can merge inputs from both callers into one wide domain. Context-sensitive analysis can create separate summaries per caller/call string or other abstraction context. The latter can be more precise at the cost of memory and time.

A finding inside `divide` can make sense at the **method level** since the method accepts 0; a finding at `safeCaller` would be a false positive if the analyzer merged contexts and lost constant `2`. Define **rule location and semantics**: can the method fail in general, or does a specific call site fail?

## 11. Library Model Correctness: Do Not Infer from Method Names

API names often hint at intent yet are insufficient for modeling.

| Misleading Name | What Cannot Be Auto-Inferred | Evidence to Inspect |
| --- | --- | --- |
| `sanitize` | Safe for all sinks | Context, encoding, validation contract |
| `copy` | Deep copy | Aliases of nested elements/fields |
| `immutable` | No shared mutable backing state | Mutability and ownership semantics |
| `safeParse` | Never throws or never returns null | Contract and implementation |
| `closeQuietly` | Always closes resource properly | Null input, exceptions, ownership |
| `validate` | All subsequent data is safe | Checked predicate and specific sink |
| `normalize` | Removes taint | Actual transformation |
| `async` | Callback runs once | Scheduling, retries, cancellation |

### 11.1. Sanitizers by Context

An HTML-text encoding function does not automatically protect:

- HTML attributes.
- JavaScript contexts.
- CSS.
- URL components.
- SQL.
- Shell commands.

Models should represent **specific contexts** and usage preconditions. If a tool only supports a single global “sanitized” label, avoid applying that label to narrow-scope helpers.

### 11.2. Validation Is Not Encoding

An allowlist checking filenames for alphanumeric characters can reduce path traversal risk in one specific API. Yet that validation does not encode strings for SQL or HTML.

A security model needs to state:

```text
Source:
    request parameter "filename"

Validation:
    allowed character set = [A-Za-z0-9._-]
    applied before filesystem path resolution

Sink:
    filesystem path operation

Claim:
    validated for this filename policy
Not claimed:
    safe for SQL / HTML / shell / URL contexts
```

The condition “applied before path resolution” also matters. If code joins paths beforehand or handles symlinks unexpectedly, a regex alone does not guarantee all filesystem risks are eliminated.

## 12. Model Design: From Contracts to Machine-Readable Data

A model can be written in the analyzer’s native format: annotations, external annotations, XML/YAML, stub sources, plugin APIs, or Java code. **There is no universal model format across all tools.**

### 12.1. Neutral Description Template

Before translating into tool-specific syntax, write down the contract:

```text
Model ID:
Library:
Artifact coordinates:
Library version range:
Class binary name:
Method name + exact descriptor:
Overload / generic signature:
Nullness:
Return value / range:
Taint sources and sinks:
Sanitization context:
Alias / ownership:
Heap side effects:
Resource lifecycle:
Exceptions:
Callback semantics:
Evidence and test fixture:
Known limitations:
Model owner / review date:
```

This template lets reviewers see what the model asserts. Inapplicable fields can say N/A; unclear fields should say UNKNOWN rather than guessing assumptions.

### 12.2. Modeling by Exact Method Identity

Never define a model like:

```text
method name = "normalize"
sanitizer = true
```

A meaningful model must bind:

```text
owner = example.text.LegacyText
method = normalize
parameters = (java.lang.String)
return = java.lang.String
library artifact = example-text:2.4.x
taint transformation = preserves input influence
sql sanitizer = false
nullness = NON_NULL
```

This is a conceptual metadata example, not official XML/YAML syntax of SpotBugs or other products.

### 12.3. Overloads and Bridges

If a library has:

```java
String normalize(String input);
byte[] normalize(byte[] input);
```

Both methods share a name yet differ in signature and semantics. Models must attach exact signatures and binary method identities. For generic/bridge bytecode, check descriptors and the method actually dispatched to. Do not copy a model across all overloads merely due to identical names.

### 12.4. Version Ranges Must Not Be Too Broad

A model accurate for `example-parser:1.8` can be wrong in `2.0` when the API:

- Starts returning `Optional`.
- Changes nullness.
- Switches from view to snapshot or vice versa.
- Changes callbacks from synchronous to asynchronous.
- Changes exception handling.

Applying a model to both `1.x` and `2.x` without verification is risky. Pin versions or test each version range.

## 13. Testing Library Models with Fixtures

Models should be tested like production code. Each claim should have a fixture proving the described behavior and a counter-fixture if a claim is untrue.

### 13.1. Test Matrix

| Model Claim | Positive Test | Negative/Boundary Test |
| --- | --- | --- |
| API always returns non-null | Caller dereference after normal return is not flagged for nullness | API throws on invalid input; do not treat exceptional path as return |
| API may return null | Unguarded caller dereference is reported | Caller checks same local before dereference |
| API preserves taint | Taint from source passing through helper to sink is still reported | Sink using parameter binding is handled per matching model |
| API sanitizes HTML text | Matching taint is reduced at HTML text sink | Do not apply claim to SQL or JavaScript contexts |
| API returns fresh copy | Mutating input/result does not alter internal object | Identity helper must preserve alias |
| API returns unmodifiable view | Mutators through view are blocked | Source mutations still show through view |
| API creates owned resource | Unclosed resource is examined by detector | Caller uses try-with-resources/close |
| API borrows resource | Callee is not forced to close | Caller retains lifecycle responsibility |
| Async callback | Analysis preserves callback path and thread boundary | Do not assume callback runs immediately |

### 13.2. Positive and Negative Controls

A model test suite should contain:

- **Positive control:** case where the model enables the rule to detect a violation.
- **Negative control:** case where the API is used per contract and the rule should not report.
- **Boundary cases:** null, empty input, exceptions, overloads, generics, callbacks, different versions.
- **Unknown cases:** API lacks sufficient implementation/model to conclude; verify status is not treated as PASS.

Do not test only that a model “makes a finding disappear.” Verify it **does not drop unrelated findings** outside the claim’s scope.

### 13.3. JUnit for Model Identity and Copies

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class LibrarySemanticsTest {
    static byte[] identity(byte[] input) {
        return input;
    }

    static byte[] duplicate(byte[] input) {
        return input.clone();
    }

    @Test
    void identityPreservesAlias() {
        byte[] input = {1, 2};
        byte[] result = identity(input);

        assertSame(input, result);
        result[0] = 9;
        assertEquals(9, input[0]);
    }

    @Test
    void duplicateReturnsFreshArray() {
        byte[] input = {1, 2};
        byte[] result = duplicate(input);

        assertNotSame(input, result);
        result[0] = 9;
        assertEquals(1, input[0]);
    }

    @Test
    void listCopyDoesNotDeepCopyElements() {
        byte[] item = {1, 2};
        List<byte[]> result = List.copyOf(List.of(item));

        result.get(0)[0] = 9;

        assertEquals(9, item[0]);
    }
}
```

JUnit proves the semantics of helpers in the fixture. To test the analyzer model, the harness must run rules on callers using those helpers and check expected findings. **Unit testing the implementation does not automatically confirm which model the analyzer loaded.**

### 13.4. Testing Models Against Real Artifacts

When testing models of external libraries:

1. Use exact artifact/version and dependency lock.
2. Confirm class/method descriptors match bytecode.
3. Verify the model was loaded by the analyzer (logs or diagnostics if provided by tool).
4. Run positive/negative fixtures.
5. Collect raw findings before suppression/baseline.
6. Check timeout/unknown statuses and processed targets.
7. Compare results with model enabled vs. disabled in an isolated fixture.
8. Record hashes/versions and evidence for upgrade regressions.

If the tool provides no way to verify a model loaded, document that limitation; do not infer it merely from the model file sitting in the repository.

## 14. Differential Testing: Model vs. Real Implementation

A useful approach is testing **the same inputs against the runtime implementation and model semantics**.

For example, a model for `normalize` claims:

```text
null input -> empty non-null String
non-null input -> trimmed String
taint influence preserved
no mutation of input
```

Runtime fixture:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class NormalizeContractTest {
    @Test
    void nullBecomesEmpty() {
        assertEquals("", LegacyText.normalize(null));
    }

    @Test
    void trimsButDoesNotRemoveContent() {
        assertEquals("x' OR '1'='1",
                LegacyText.normalize("  x' OR '1'='1  "));
    }
}
```

The second test highlights that trimming **does not strip content meaningful to SQL**. If a model claims SQL sanitization, this test is a counterexample.

Differential testing does not prove every input; it uncovers mismatches between contracts/models and implementations across selected inputs. Add property-based/fuzz tests when APIs have wide input spaces and suitable conditions.

## 15. Testing Inference Limits

Beyond model tests, include fixtures that actively trigger limits the analyzer may encounter.

### 15.1. Reflection

```java
static Object instantiate(String className) throws Exception {
    Class<?> type = Class.forName(className);
    return type.getDeclaredConstructor().newInstance();
}
```

**Test:** configure one safe implementation and one dangerous implementation, then verify the analyzer handles targets per published scope. If `className` is unknown at analysis time, results should be recorded as dynamic/unknown or handled per defined conservative mechanism.

### 15.2. Native Methods

```java
final class NativeBridge {
    native byte[] transform(byte[] input);
}
```

**Test:** do not assume the return is fresh or an alias. If a rule depends on that without a model/native implementation, verify the analyzer reports unknown or applies an appropriate policy.

### 15.3. Callbacks

```java
import java.util.function.Consumer;

static void register(Consumer<String> listener) {
    // Framework retains listener and invokes it at a later time.
}
```

**Test:** verify taint/aliases or resources captured in callbacks are not lost merely because the callback was not directly invoked inside the source method.

### 15.4. Interprocedural Depth

```java
static String layer1(String input) { return layer2(input); }
static String layer2(String input) { return layer3(input); }
static String layer3(String input) { return input; }
```

**Test:** if the analyzer bounds call depth, create a call chain longer than the limit and verify partial/unknown status or conservative warning per tool semantics. Never treat absence of findings as proof dataflow was safely terminated.

### 15.5. Exceptions and Cleanup

```java
static void process(java.io.InputStream input) throws java.io.IOException {
    try {
        input.read();
    } finally {
        input.close();
    }
}
```

**Test:** check both normal paths and exceptional paths. If a callback or helper can throw before/after a resource is created, the model must describe exactly when ownership begins.

## 16. False Positives and False Negatives Caused by Models

| Model Discrepancy | Potential Consequence | Example |
| --- | --- | --- |
| Overly strong non-null declaration | Nullness false negative | `find(id)` can return null yet model says always non-null |
| Overly broad sanitizer declaration | Security false negative | `trim()` treated as SQL sanitizer |
| Wrong fresh-copy declaration | Alias/exposure false negative | Helper returns input as-is yet model says clone |
| Declaring a view as a snapshot | Side-effect false negative | `unmodifiableList` still sees source mutations |
| Declaring borrowed input as owned resource | Resource-leak false positive | Callee forced to close caller’s stream |
| Wrongly declaring callback synchronous | Concurrency/dataflow false negative | Callback executes asynchronously |
| Ignoring exception edges | FP or FN depending on rule | Cleanup/taint/state changes before throwing |
| Model mismatches overload/version | FP or FN | Signature differs yet model matches by name |
| Missing dynamic targets | False negative | Reflection/plugin implementations unexamined |
| Model too wide across all subtypes | False positive | Includes unloadable implementations |

### 16.1. Triaging Along the Evidence Chain

When suspecting a false positive finding:

1. Read rule ID, location, trace, and analyzer version.
2. Confirm target and method signature.
3. Identify the real library/version on the runtime classpath.
4. Locate models/stubs/annotations applied to the method.
5. Compare model claims against API contracts and implementation.
6. Build a counterexample input or alias/nullness/resource test.
7. Re-run once the model is fixed or removed.
8. If information remains insufficient, keep status inconclusive; do not suppress just to close the finding.

When suspecting a false negative:

1. Create a positive control with a concrete violating path.
2. Check source/bytecode targets and rule activation.
3. Check whether a model accidentally severed taint/alias/null/exception flow.
4. Check call graph, callbacks, reflection, native calls, and depth limits.
5. Compare raw findings with the model enabled vs. disabled in an isolated fixture.
6. Save a regression ensuring model fixes do not reintroduce bugs.

## 17. Version Drift: Models Can Go Stale

Models are a dependency of analysis results. When upgrading JDKs or libraries, semantics can change.

Changes worth auditing:

- New method overloads causing old models to mis-match or fail to match.
- Nullness contract changes.
- Methods switching from returning views to snapshots, or vice versa.
- Callbacks switching from synchronous to asynchronous.
- Resource lifecycle changes.
- APIs starting to throw different exceptions or adding new side effects.
- Bytecode compilers emitting different bridge/synthetic methods.
- Annotation retention or package changes.

### 17.1. Managing the Model Lifecycle

```mermaid
flowchart TD
    A["Proposed model"] --> B["Pin artifact + version + signature"]
    B --> C["Write positive / negative / boundary fixtures"]
    C --> D["Cross-check contract and implementation"]
    D --> E{"Evidence passes?"}
    E -- "No" --> U["UNKNOWN / revise model"]
    E -- "Yes" --> P["Pin and publish model"]
    P --> R["Monitor library/tool upgrades"]
    R --> V["Re-run model regressions"]
    V --> X{"Semantics still compatible?"}
    X -- "Yes" --> K["Keep model"]
    X -- "No" --> M["Version model / fix / retire"]
```

A model should have:

- Responsible owner.
- Verified artifact coordinates and version range.
- Method signature/binary name.
- Test evidence.
- Known limitations.
- Review date or trigger when dependencies/tools change.

### 17.2. Caches Must Also Depend on Model Versions

If an external model changes while source/bytecode stays identical, old results can still be stale. Cache keys must account for model/config digests and analyzer/rule versions. If a nullness or taint model changes, caller summaries may require invalidation.

**Never assume an unchanged model file suffices** if library artifacts or compiler metadata changed.

## 18. Integrating Model Checks in IDE, Build, and CI

### 18.1. IDE

IDEs help developers inspect findings near source, yet results can differ from CI due to:

- Different classpath or module configuration.
- Different analyzer/plugin version.
- Models/stubs not loaded in the IDE.
- Bytecode not yet rebuilt.
- Missing generated code or framework metadata.

A finding disappearing in the IDE does not prove the model is right. Inspect **effective configurations and targets** in both environments.

### 18.2. Local Build

A suggested workflow:

```text
1. Resolve dependency versions.
2. Compile/build target artifacts if the analyzer needs bytecode.
3. Load exact rulesets and library models.
4. Run model fixtures and analyzer.
5. Collect raw findings, model-load diagnostics, and run status.
6. Compare against expected findings.
7. Publish reports and store evidence.
```

There is no single Gradle/Maven command for all model formats. Some tools use annotations, some use external stubs, some require custom plugins or specific configs. Pin versions and follow official documentation for the analyzer in use.

### 18.3. CI Quality Gate

CI should have two gates:

```mermaid
flowchart TD
    S["Compile + resolve artifacts"] --> M["Load models / rules"]
    M --> T{"Model and target checks"}
    T -- "Missing / mismatch / unknown" --> I["INCOMPLETE or UNKNOWN"]
    T -- "Verified" --> A["Run analysis and model tests"]
    A --> C{"Completion evidence"}
    C -- "Partial / timeout / failed" --> I
    C -- "Completed" --> F{"Findings policy"}
    F -- "Unaccepted findings" --> X["FAIL / review / fix"]
    F -- "Within policy" --> P["PASS within declared scope"]
```

**Model checks** can verify:

- Models loaded without unresolved warnings.
- Artifact/version/signature matches.
- Positive and negative fixtures pass expected results.
- Models do not cause unexpected finding drift.
- Unknown/unsupported APIs are recorded.

**Analysis completion** checks:

- Required targets were selected.
- Ruleset matches pinned version.
- No unapproved timeouts/skipped targets.
- Reports belong to the exact commit and artifact.
- Suppressions/baselines do not hide findings outside policy.

### 18.4. Suggested Statuses

The following labels are **suggested internal statuses**, not a standard enum across all analyzers:

| Status | Meaning |
| --- | --- |
| `MODEL_VERIFIED` | Model has tests and evidence matching declared artifact/version |
| `MODEL_MISMATCH` | Model mismatches signature/version or evidence refutes claim |
| `MODEL_UNKNOWN` | Insufficient data to verify semantics |
| `ANALYSIS_COMPLETE` | Task finished per defined targets/rules/budget |
| `ANALYSIS_PARTIAL` | Some targets/queries remain inconclusive |
| `ANALYSIS_NOT_RUN` | Rule/target has not been analyzed |
| `FINDINGS_REVIEWED` | Findings triaged per policy |

A pipeline should only report PASS within the verified scope. `MODEL_UNKNOWN` must never be automatically promoted to `MODEL_VERIFIED` just because the build is green.

## 19. Checklist for Auditing Inference Limits

When a rule depends on libraries:

### Inputs and Identity

- Exact artifact coordinates, version, checksum?
- Exact class binary name, module, and class loader assumptions?
- Exact method overload, parameter descriptor, return descriptor?
- Generic signatures/bridge methods relevant?
- Source and bytecode from the same revision?

### Model Contracts

- Nullness on normal return and exceptional paths?
- Value/range and parameter-dependent conditions?
- Taint sources, propagation, sanitizers, and sink contexts?
- Side effects on heap/static/global state?
- Aliases, fresh allocations, shallow/deep copies?
- Resource ownership, close, and transfer?
- Exception and callback semantics?

### Analyzer Limits

- Any reflection, native code, dynamic loading, or framework entry points?
- Does the call graph cover enough virtual targets?
- Is any context/field/path sensitivity bounded?
- Can solver/widening/timeout return unknown or partial?
- Are models loaded and cache invalidation working?

### Results

- Raw findings before suppression/baseline?
- Positive/negative/boundary fixtures?
- Regression tests for prior FPs/FNs?
- Run completed or merely exit code 0?
- Unknown/unsupported cases reported clearly?

## 20. Self-Check Questions

**Question 1.** Why do analyzers need library models when application source calls library APIs?

**Answer:** To describe behavior needed by rules — nullness, taint, side effects, aliases, resources, exceptions, callbacks — when implementations are not fully analyzed or abstract summaries are required.

**Question 2.** A model states `LegacyText.normalize` is an SQL sanitizer, yet the implementation only calls `trim()`. What is the risk?

**Answer:** An overly optimistic model can sever taint flow before SQL sinks and cause false negatives, hiding injections.

**Question 3.** Is a non-null value necessarily trusted data?

**Answer:** No. Nullness and taint are two independent properties; a non-null string can still be attacker-controlled.

**Question 4.** Does `Map.copyOf(map)` guarantee `map.get(key)` is non-null?

**Answer:** No. Absent keys still cause `get` to return null; nullness models must reflect that possibility.

**Question 5.** How does `Collections.unmodifiableList(source)` differ from `List.copyOf(source)` regarding aliasing?

**Answer:** An unmodifiable list is a view over `source` and reflects structural changes to `source`; `List.copyOf` creates a structurally unmodifiable snapshot, yet does not deep-copy elements.

**Question 6.** Why must resource models distinguish owned from borrowed streams?

**Answer:** Resources created by a method usually must be closed or handed off; streams passed in by callers may belong to the caller, and callees should not close them unless required by contract.

**Question 7.** Does a method with return type `int` mean it throws no exceptions?

**Answer:** No. The method can still throw unchecked/checked exceptions or exceptions from dependencies; models need exceptional flow.

**Question 8.** Why do async callbacks need different models than synchronous callbacks?

**Answer:** Timing, threads, lifetimes, exception propagation, and side effects differ; assuming a callback runs immediately corrupts concurrency/dataflow analysis.

**Question 9.** Native methods lack bytecode implementations. Can their results default to fresh?

**Answer:** No. Without models or implementation evidence, alias/nullness/side effects may be unknown.

**Question 10.** Why can sound over-approximation produce false positives?

**Answer:** It retains impossible concrete states so no real behavior is dropped; rules may warn on those spurious states.

**Question 11.** Does “run completed” prove mathematically complete analysis?

**Answer:** No. “Run completed” is typically an operational status; detectors and abstractions still have limits.

**Question 12.** Why can interval `[2,4]` lose correlation between two variables?

**Answer:** Independent interval domains store per-variable bounds without capturing relations like `numerator = 2 * divisor`; relational domains or path/context sensitivity are needed.

**Question 13.** If a model for overload `normalize(String)` is accurate, can it automatically apply to `normalize(byte[])`?

**Answer:** No. Overloads have different signatures and semantics; verify each method identity individually.

**Question 14.** When upgrading libraries, why must model fixtures be re-run?

**Answer:** Contracts, overloads, nullness, side effects, ownership, or callback semantics can change; old models can become stale.

**Question 15.** If the analyzer does not report a finding because a model is unknown, can it be labeled a false positive?

**Answer:** No. Unknown means insufficient information, not proof of a wrong warning or safe code.

**Question 16.** Does a unit test proving `duplicate()` returns a fresh array confirm the analyzer loaded the `duplicate` model?

**Answer:** No. Run the rule harness on callers and check model-load evidence/raw findings.

**Question 17.** Why is a “sanitizes all contexts” model dangerous?

**Answer:** Escaping/validation depends on sink context; HTML text encoding does not protect SQL, JavaScript, URLs, or shell commands.

**Question 18.** If CI returns exit code 0 yet a module was skipped, can full analysis be declared?

**Answer:** No. Check target scope and completion evidence; unrun modules are not analyzed.

## Key Takeaways

- **Library models are abstract contracts for analyzers** covering nullness, taint, side effects, aliases, resources, exceptions, and callbacks; wrong models can cause severe false negatives.
- **Method names do not prove semantics**: `sanitize`, `copy`, `safe`, or `async` must be verified against exact signatures, versions, and implementations/contracts.
- **Soundness, precision, and completion are distinct concepts**; a completed run does not prove all bugs were found, and unknown is not safe.
- **Model testing must include positive, negative, boundary, differential, and regression cases**, comparing raw findings and verifying models actually loaded.
- In **IDE, build, and CI**, pin dependency/tool/model versions, store scope/completion evidence, audit on upgrades, and clearly disclose unmodeled APIs.
