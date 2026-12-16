# Data Propagation Through Arguments, Return Values, and Exceptions

> **Context:** This lesson belongs to the **Interprocedural Analysis** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module aims to explain static analysis of Java source code and bytecode—from control flow, data flow, and abstract interpretation to bug-finding and security rules—along with reading warnings, identifying false positives, and integrating tools into IDE, build, and CI. This lesson focuses on how an analyzer carries facts **across method boundaries** via **arguments**, **return values**, **object side effects**, and **exceptions**.

## Learning Objectives

After studying this lesson, you can:

1. Distinguish **intraprocedural** from **interprocedural** analysis, and identify calls, normal return points, and exceptional paths.
2. Accurately explain the rule that **Java passes parameters by value** (*pass by value*) for both primitives and object references.
3. Track a data property such as **nullable/non-null**, **tainted/trusted**, value ranges, or resource states across arguments and return results.
4. Understand why **aliasing**, the heap, fields, and side effects must be considered alongside return values.
5. Construct an interprocedural control-flow diagram with **call edges**, **normal return edges**, and **exceptional edges**.
6. Describe **method summaries**, call graphs, dynamic dispatch, and **context sensitivity**; explain causes of false positives or false negatives.
7. Evaluate a Java warning whose trace spans multiple methods and choose an appropriate fix in IDE, build, or CI.

## 1. Why Is Reading One Method Not Enough?

Consider the following example:

```java
static String loadName(java.util.Map<String, String> inputs) {
    return inputs.get("name");
}

static int nameLength(java.util.Map<String, String> inputs) {
    String name = loadName(inputs);
    return name.length();
}
```

Inspecting only the body of `nameLength`, we see `name` is assigned from calling `loadName(inputs)` and then `length()` is called on it. Yet the safety condition depends on **the behavior of another method**.

`Map.get("name")` can return `null` when the key is absent (or, for certain map types, when the key maps to `null`). Hence:

```java
java.util.Map<String, String> inputs = new java.util.HashMap<>();
nameLength(inputs); // May throw NullPointerException at name.length()
```

To reason completely, the analyzer must link two relationships:

```text
inputs (in caller)
    |
    | passed via parameter
    v
loadName(inputs)
    |
    | returns possibly-null value
    v
name (in caller) = result
    |
    v
name.length()  // sink with potential null dereference
```

An **intraprocedural** check may not know when `loadName` returns `null`. An **interprocedural** check can inspect, model, or summarize `loadName` and propagate the conclusion back to the call site.

### Scope Comparison

| Aspect | Intraprocedural | Interprocedural |
| --- | --- | --- |
| Primary scope | Statements/branches within a single method | Multiple methods connected via calls |
| Arguments | Usually treated as unknown inputs | Can inherit properties from caller values |
| Return values | Call results typically need external models | Can be inferred from `return` paths in the callee |
| Exceptions | Tracks `throw`/`catch` within the analyzed method | Tracks exceptions thrown in callees back to callers and handlers |
| Side effects | Knows local assignments | Must account for field, array, object, and resource updates from callees |
| Precision/cost | Usually simpler and faster | Can be more accurate, at the cost of call graphs, summaries, and memory |

Being "interprocedural" does not automatically guarantee absolute precision. The soundness and accuracy of conclusions depend on the tool's **call graph, library models, Java semantics, and level of context distinction**.

## 2. Three Key Channels Across a Method Boundary

Suppose a caller executes:

```java
int result = compute(input);
```

At least three kinds of flow must be considered:

1. **Call/argument flow:** the value and properties of `input` in the caller initialize the corresponding parameter in `compute`.
2. **Normal-return flow:** when `compute` finishes with `return`, the return value flows to `result` in the caller.
3. **Exceptional flow:** if `compute` throws an exception before returning a value, the assignment `result = ...` does not complete, and control jumps to a matching `catch` or propagates outward.

There is another often-overlooked flow: **heap effects / side effects**. A callee can mutate the contents of an object to which the caller still holds a reference, even if the callee returns `void` or throws an exception.

| Call outcome type | What the callee does | Consequence in the caller |
| --- | --- | --- |
| Normal completion returning a value | `return expression;` | Receives result and continues after the call |
| Normal completion with `void` | Reaches end or `return;` | Continues after the call; side effects may persist |
| Throws exception caught by caller | `throw` or implicit runtime error | Transfers to matching `catch`; no normal return value received |
| Throws exception not caught by caller | Exception crosses boundary | Caller may also terminate abruptly; relevant `finally` blocks still apply |
| Writes to shared objects | Updates fields, arrays, or object state | Caller observes changes if references still point to that object |

Interprocedural analysis must **properly match** return/exception paths to their corresponding call sites and contexts, avoiding "returning a result" from one call to an unrelated call site.

## 3. Java Passes by Value: Understanding Input Data Correctly

Java always passes **the value of the argument expression** into the parameter. For primitives, that is the primitive value; for objects, it is **the reference value** (a copy of the reference), not a copy of the entire object.

### 3.1. Primitive Parameters: Changing the Callee Variable Does Not Change the Caller Variable

```java
static void increase(int quantity) {
    quantity = quantity + 1;
}

static void demonstrate() {
    int count = 5;
    increase(count);
    System.out.println(count); // 5
}
```

`increase` modifies the **local parameter variable** `quantity`. There is no reverse flow assigning back from that parameter variable to the caller's `count`.

### 3.2. References Are Copied, Yet Objects Can Be Shared

```java
static final class Box {
    int value;

    Box(int value) {
        this.value = value;
    }
}

static void mutate(Box box) {
    box.value = 7;
}

static void rebind(Box box) {
    box = new Box(100);
}

static void demonstrate() {
    Box original = new Box(1);

    mutate(original);
    System.out.println(original.value); // 7

    rebind(original);
    System.out.println(original.value); // Still 7
}
```

In `mutate`, `box` and `original` point to the same object, so `box.value = 7` updates the heap and the caller sees it.

In `rebind`, `box = new Box(100)` changes only the **local copy of the reference**. It changes neither `original` nor the original object.

**Static analysis takeaway:** distinguish *parameter rebinding* from *heap mutation*. An analyzer must not assume every assignment inside a callee alters caller variables, nor ignore field/array writes simply because the callee returns nothing.

### 3.3. Returning References Creates Additional Alias Relationships

```java
static Box identity(Box box) {
    return box;
}

static void demonstrate() {
    Box a = new Box(3);
    Box b = identity(a);

    b.value = 9;
    System.out.println(a.value); // 9
}
```

Here `a` and `b` refer to the same object after calling `identity`. A useful summary says more than "`identity` returns a `Box`"; it can record the relation **`return` aliases the first argument**.

Such alias relations affect detection rules for:

- Uninitialized or potentially `null` fields;
- Resource leaks and closing resources through another method;
- Untrusted data written into an object and read elsewhere;
- Updates inside a callee mistakenly treated as harmless when they actually alter caller state.

## 4. From Arguments to Parameters: Tracking State and Preconditions

Consider two methods:

```java
static int reciprocal(int divisor) {
    return 100 / divisor;
}

static int computeForUser(int requested) {
    int normalized = Math.abs(requested);
    return reciprocal(normalized);
}
```

Callee `reciprocal` has a natural precondition: `divisor != 0` to avoid an `ArithmeticException` from division.

Caller `computeForUser` passes `normalized` to `divisor`. The interprocedural analysis question is:

> Is the property `normalized != 0` guaranteed along all paths reaching the call?

No. When `requested = 0`, `Math.abs(0)` returns `0`, leading to `reciprocal(0)` and throwing `ArithmeticException`. Moreover, `Math.abs(Integer.MIN_VALUE)` returns `Integer.MIN_VALUE` because the corresponding positive integer cannot be represented in `int`; thus one must not assume `Math.abs` always returns a non-negative number.

A sufficiently precise tool can propagate value ranges:

```text
Caller:
  requested ∈ all int values
  normalized = abs(requested)
  normalized can equal 0

Call edge:
  reciprocal.divisor := normalized

Callee:
  if divisor == 0 -> division throws ArithmeticException
```

To actively enforce the precondition, a guard can be added:

```java
static int computeForUser(int requested) {
    int normalized = Math.abs(requested);
    if (normalized == 0) {
        throw new IllegalArgumentException("Divisor must be nonzero");
    }
    return reciprocal(normalized);
}
```

Throwing `IllegalArgumentException` is an illustrative contract design choice, not a mandatory Java behavior. If negative numbers are also invalid, validate `requested` per business rules instead of assuming `Math.abs` is a safe normalization for every `int`.

### Preconditions and Postconditions

A method summary can record:

```text
Method: reciprocal(int divisor)

Precondition for normal success:
  divisor != 0

Normal return:
  result = 100 / divisor   // Java integer division

Exceptional behavior:
  divisor == 0 -> ArithmeticException
```

This information is reusable across multiple calls to `reciprocal` without re-analyzing every statement in the callee each time.

## 5. From Return Values Back to the Caller: Nullability Across Layers

Consider a common bug pattern:

```java
static String findDisplayName(java.util.Map<String, String> data) {
    return data.get("displayName");
}

static String welcome(java.util.Map<String, String> data) {
    String name = findDisplayName(data);
    return "Hello, " + name.toUpperCase();
}
```

The `toUpperCase()` call can throw `NullPointerException` if the key is missing. To detect this via interprocedural reasoning, the analyzer needs to know:

1. `data` in `welcome` is passed to `findDisplayName`;
2. `Map.get` may return `null`;
3. `findDisplayName` forwards this value as its return value;
4. `welcome` stores the result in `name`;
5. `name.toUpperCase()` requires `name != null`.

Data-flow diagram:

```mermaid
flowchart TD
    A["welcome(data): caller"] --> B["Call findDisplayName(data)"]
    B --> C["Parameter data in callee"]
    C --> D["Map.get(displayName): String or null"]
    D --> E["Callee returns the read value"]
    E --> F["Caller: name = return value"]
    F --> G{"name != null?"}
    G -->|"Not guaranteed"| H["name.toUpperCase(): NPE risk"]
```

This is **normal return value flow**. If `data == null`, `data.get(...)` itself throws `NullPointerException` inside the callee; in that case there is no normal return to `name`. A rigorous analysis must not merge value-return paths and exception paths into the same assignment.

### 5.1. Distinguishing "Assigned" from "Non-Null"

```java
static String maybeNormalize(String raw) {
    if (raw == null) {
        return null;
    }
    return raw.trim();
}

static int normalizedLength(String raw) {
    String normalized = maybeNormalize(raw);
    return normalized.length();
}
```

In the caller, `normalized` **has definitely been assigned** after normal completion of the call, yet it may still be `null`. Definite assignment in `javac` does not prove null safety.

A fix under a "missing data yields 0" policy:

```java
static int normalizedLength(String raw) {
    String normalized = maybeNormalize(raw);
    return normalized == null ? 0 : normalized.length();
}
```

If business logic forbids `null`, the cleaner choice is requiring a non-null parameter at the start of the call chain or adjusting the return type/contract. Handling should be consistent across the entire API pipeline.

### 5.2. Summaries Can Preserve Relations Between Input and Return

A coarse summary:

```text
maybeNormalize:
  return ∈ {null, non-null}
```

A more accurate relational summary:

```text
If raw == null:
  return == null

If raw != null and trim() completes normally:
  return != null
```

Conditional summaries help callers reason more precisely. If a caller has already verified `raw != null` before the call, the tool knows the return is non-null without conflating two unrelated cases.

**Summary precision can matter more than code length.** A one-line method `return input;` sometimes needs the relation `return == input`, not merely the general property "may be null."

## 6. Exceptions Are Also Interprocedural Flow

Exceptional paths commonly arise when a callee:

- Executes `throw new ...`;
- Calls a library method that throws an exception;
- Encounters an operation that can raise a runtime error such as `int` division by zero, `null` dereference, invalid cast, or out-of-bounds array access;
- Runs cleanup or `finally` blocks that may throw a new exception.

Consider:

```java
static int parsePositive(String text) {
    int n = Integer.parseInt(text);
    if (n <= 0) {
        throw new IllegalArgumentException("Must be positive");
    }
    return n;
}

static int readOrDefault(String raw) {
    try {
        return parsePositive(raw);
    } catch (IllegalArgumentException error) {
        return 1;
    }
}
```

Execution paths:

| Input | Behavior in `parsePositive` | Behavior in `readOrDefault` |
| --- | --- | --- |
| `"12"` | `parseInt` succeeds; returns `12` | Returns `12` |
| `"0"` | Throws `IllegalArgumentException` since `n <= 0` | `catch` handles it; returns `1` |
| `"abc"` | `parseInt` throws `NumberFormatException` | `catch (IllegalArgumentException)` handles it; returns `1` |
| `null` | `parseInt(null)` throws `NumberFormatException` | `catch` handles it; returns `1` |

`NumberFormatException` is a subclass of `IllegalArgumentException`, so `catch (IllegalArgumentException)` catches both. This example reflects Java behavior, though "returning 1 for every invalid input" is merely an **illustrative policy** and may not fit real systems.

### 6.1. One Call, Two Kinds of Exit Edges

```mermaid
flowchart TD
    A["Caller: try calling parsePositive(raw)"] --> B["Callee: Integer.parseInt(raw)"]
    B -->|"succeeds"| C{"n > 0?"}
    B -->|"NumberFormatException"| X["Exceptional return to caller"]
    C -->|"Yes"| D["Normal return: n"]
    C -->|"No"| Y["throw IllegalArgumentException"]
    Y --> X
    D --> E["Caller: return n"]
    X --> F["Caller: catch IllegalArgumentException"]
    F --> G["Caller: return 1"]
```

A **normal return** and an **exceptional return** must be modeled differently. If `parsePositive` throws an exception, the caller must not assume it returned a valid `int`.

### 6.2. Exceptions Can Propagate Across Multiple Layers

```java
static int levelC(String input) {
    return Integer.parseInt(input);
}

static int levelB(String input) {
    return levelC(input);
}

static int levelA(String input) {
    try {
        return levelB(input);
    } catch (NumberFormatException error) {
        return -1;
    }
}
```

When `input = "not-a-number"`:

```text
levelA
  -> levelB
     -> levelC
        -> Integer.parseInt: throws NumberFormatException
     <- exception propagates through levelC then levelB
  <- levelA catches NumberFormatException, returns -1
```

An analyzer examining only `levelA` may not know the exception's source. Interprocedural analysis must propagate exceptions across two layers or rely on summaries of `levelB` and `levelC`.

### 6.3. Checked Exceptions vs. Unchecked Exceptions

- **Checked exceptions:** e.g., `IOException`; the compiler requires handling or declaring them under Java rules.
- **Unchecked exceptions:** e.g., `NullPointerException`, `IllegalArgumentException`, `ArithmeticException`, and subclasses of `RuntimeException` and `Error`; not required in `throws`.

**The absence of `throws` does not mean a method cannot throw an exception.** A runtime-bug analyzer must consider relevant unchecked paths even if the method signature does not declare them.

Checked exception example:

```java
static String readLine(java.io.BufferedReader reader)
        throws java.io.IOException {
    return reader.readLine();
}

static String readOrEmpty(java.io.BufferedReader reader) {
    try {
        String line = readLine(reader);
        return line == null ? "" : line;
    } catch (java.io.IOException error) {
        return "";
    }
}
```

Explanation: `readLine` may complete normally with a `String` **or `null`** at end-of-stream, or throw `IOException`. The caller must account for **both nullability on normal return** and **the checked exception path**.

If `reader == null`, `reader.readLine()` can throw `NullPointerException`, which is **not** caught by `catch (IOException)`. That is an extra path that a naive model relying solely on `throws IOException` would miss.

## 7. `finally`, Cleanup, and Side Effects on Exceptional Paths

A callee can mutate objects **before throwing an exception**. Those mutations must not be discarded when the caller transitions into `catch`.

```java
static void updateThenFail(java.util.List<String> log) {
    log.add("started");
    throw new IllegalStateException("failed");
}

static void demonstrate() {
    java.util.List<String> events = new java.util.ArrayList<>();

    try {
        updateThenFail(events);
    } catch (IllegalStateException error) {
        System.out.println(events); // [started]
    }
}
```

On the exceptional path, the caller receives no normal return, yet **the heap was updated** by `log.add("started")`.

A complete summary might state:

```text
updateThenFail(log):
  normal exit: no normal completion path
  exceptional exit: IllegalStateException
  heap effect: appends "started" to the passed List before throwing
```

Of course, in a general program, `log.add(...)` itself could also fail if `log == null` or depending on the `List` implementation, so the summary above is an **illustrative model for the path where `add` succeeds**. For a sound analyzer, exceptional paths prior to `throw` must also be considered when relevant to the rule.

### 7.1. `finally` Can Change the Exit Reason

```java
static int mayOverride() {
    try {
        throw new IllegalArgumentException("original");
    } finally {
        throw new IllegalStateException("cleanup failed");
    }
}
```

The caller observes `IllegalStateException("cleanup failed")`. The new exception from `finally` replaces the propagating exception and does not automatically record the previous exception in `getSuppressed()`.

For `try-with-resources`, Java has specific rules for **primary exceptions** and **suppressed exceptions** when both the `try` body and `close()` throw. When analyzing resource leaks, tools must also track resource states across both return and exception paths.

### 7.2. An Assignment from a Call Does Not Complete When the Callee Throws

```java
static int parse(String raw) {
    return Integer.parseInt(raw);
}

static int example(String raw) {
    int value = 0;

    try {
        value = parse(raw);
    } catch (NumberFormatException error) {
        return -1;
    }

    return value;
}
```

If `parse(raw)` throws `NumberFormatException`, **the assignment `value = parse(raw)` does not complete**. Here the caller jumps to `catch` and returns `-1`. If data-flow analysis records `value` as having received the parsed result along the exception edge, it has improperly mixed two paths.

## 8. Call Graph: Which Methods Can a Call Reach?

A **call graph** consists of vertices representing methods and edges representing the possibility that a call site executes a target method.

For a static call with an unambiguous target:

```java
static int doubleValue(int n) {
    return n * 2;
}

static int caller(int n) {
    return doubleValue(n);
}
```

The analyzer can directly identify the target `doubleValue(int)`.

However, Java supports inheritance, interfaces, and **dynamic dispatch**:

```java
interface Formatter {
    String format(String value);
}

final class TrimFormatter implements Formatter {
    @Override
    public String format(String value) {
        return value == null ? "" : value.trim();
    }
}

final class NullFormatter implements Formatter {
    @Override
    public String format(String value) {
        return null;
    }
}

static int length(Formatter formatter, String raw) {
    return formatter.format(raw).length();
}
```

If `formatter` can point to `TrimFormatter` **or** `NullFormatter`, the call `formatter.format(raw)` has at least two possible targets depending on runtime type:

- `TrimFormatter.format` always returns a non-null `String` on normal completion.
- `NullFormatter.format` always returns `null`, causing `.length()` to throw `NullPointerException`.

If `formatter == null`, a `NullPointerException` can also be thrown directly when invoking `format`. The call graph must reflect whichever possibilities the analyzer chooses to model.

A tool missing `NullFormatter` may produce a **false negative**. A tool assuming every `Formatter` implementation is reachable at a site that actually receives only `TrimFormatter` may produce a **false positive**.

### 8.1. Overloading and Overriding Are Different

- **Overload resolution:** the compiler decides which signature is called based on compile-time types and Java rules.
- **Override/dynamic dispatch:** for overridable instance calls, the runtime type determines which implementation executes under dispatch rules.

To analyze interprocedurally, one must first determine **which target methods can actually be called**. Never just search for methods with the same name and pick an arbitrary implementation.

### 8.2. Call Graph Construction Techniques and Trade-offs

Common conceptual strategies:

| Strategy | Intuition | Limitations |
| --- | --- | --- |
| **CHA – Class Hierarchy Analysis** | Uses inheritance and interface hierarchies to find possible targets | May keep targets impossible at a particular call site |
| **RTA – Rapid Type Analysis** | Incorporates classes that can be instantiated | Depends on scope/quality of object allocation info |
| **Points-to analysis** | Estimates which objects a reference may point to | Higher cost; precision depends on heap and context modeling |
| **Context-based devirtualization** | Narrows targets when runtime type is known from conditions/caller | Must preserve condition facts across control flow |

Reflection, dependency injection, service loaders, proxies, native code, and dynamic class loading can complicate call graph construction. A conclusion of "no path to a dangerous method" is only as strong as the modeling of relevant dispatch possibilities.

## 9. Method Summaries: Avoid Re-Reading the Entire Callee Every Time

If a library has hundreds of calls to the same method, deeply analyzing the entire callee body at every call site can be very expensive. A **method summary** packages key properties into a reusable analysis interface.

Example:

```java
static String trimOrNull(String text) {
    if (text == null) {
        return null;
    }
    return text.trim();
}
```

Conceptual summary:

```text
Method: trimOrNull(String arg0)

On normal return:
  if arg0 == null  -> return == null
  if arg0 != null  -> return != null
  return derives from arg0 (text content depends on arg0)

Heap effects:
  none intentionally performed by this method

Exceptional behavior:
  include exceptions if relevant to the analysis model
```

Here we have described:

- **Nullability relation** between argument and return;
- **Data-provenance relation** between input content and output content (useful for taint);
- **Heap side effects**;
- **Exceptional paths**.

A summary need not record every detail. A null-dereference checker only needs nullability properties and conditions. A security checker needs to know what data from sources can reach returns, fields, or sinks. A resource-leak checker needs to know which resources are closed or have ownership transferred.

### 9.1. A Summary Can Capture Multiple Output Aspects

| Component | Modeling information needed |
| --- | --- |
| **Precondition** | Conditions the caller must guarantee to avoid errors or reach normal return |
| **Normal return** | Value/range/nullness/taint of the result |
| **Exceptional exit** | Exception types and path conditions that can lead to them |
| **Heap effect** | Fields, arrays, or objects that may be modified |
| **Alias relation** | Whether return and arguments refer to the same object |
| **Resource effect** | Opening/closing resources or transferring ownership |
| **Taint transformation** | Whether taint is propagated, removed by a verified sanitizer, or newly introduced |

An **overly coarse** summary can over-warn; an **overly optimistic** summary can miss real bugs.

### 9.2. Relational Summary vs. Context-Loss Summary Example

```java
static String identity(String text) {
    return text;
}

static int safeCaller() {
    return identity("ok").length();
}

static int unsafeCaller() {
    return identity(null).length();
}
```

Precise summary:

```text
identity(arg0):
  return == arg0
```

This allows inferring:

- `safeCaller`: return is definitely non-null; `length()` is null-safe.
- `unsafeCaller`: return is `null`; there is a real `NullPointerException`.

A coarse summary "`identity` may return null or non-null" causes the tool to warn in `safeCaller` too. This is a **false positive from losing the relation between argument and result**, even if the shared method analysis itself was sound under that chosen summary.

## 10. Context Sensitivity: Why Different Callers Need to Be Distinguished

**Context-insensitive analysis** typically merges information from multiple call sites to the same callee. **Context-sensitive analysis** distinguishes certain call contexts (such as call sites, bounded call chains, or receiver objects).

Reasoning on the `identity` example:

```text
Caller A: identity("ok")
Caller B: identity(null)

If all calls are merged:
  input of identity = MaybeNull
  return = MaybeNull

If relations/contexts are preserved:
  Caller A -> return NonNull
  Caller B -> return Null
```

Context sensitivity is not always required for precision: a **relational summary** `return == arg0` can still be applied accurately across multiple callers. Conversely, context sensitivity does not fix every limitation of an abstract domain.

Common terminology:

- **Call-string sensitivity (intuitively k-CFA):** distinguishes a bounded history of recent call sites; larger `k` typically costs more.
- **Object sensitivity:** distinguishes contexts by receiver object, useful for object-oriented Java.
- **Flow sensitivity:** tracks update ordering within a method, distinct from distinguishing caller contexts.
- **Path sensitivity:** preserves branch conditions along distinct paths, distinct from knowing which call reached the callee.

These are **relatively independent design axes**. Do not infer that a "context-sensitive" tool automatically tracks all path conditions, aliases, or exceptions.

## 11. Taint: Data Flowing from Source Across Multiple Methods to a Sink

Security risk analysis typically follows the model:

```text
Source (untrusted input)
    -> assignments and calls
    -> returns / fields / collections
    -> Sink (sensitive API)
```

Java example with SQL:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;

static String readUserName(Map<String, String> request) {
    return request.get("name"); // Assume request data is untrusted
}

static String buildUnsafeSql(String userName) {
    return "SELECT id FROM users WHERE name = '" + userName + "'";
}

static void runUnsafe(Connection connection, Map<String, String> request)
        throws SQLException {
    String userName = readUserName(request);
    String sql = buildUnsafeSql(userName);
    try (Statement statement = connection.createStatement()) {
        statement.executeQuery(sql).close();
    }
}
```

This illustrates the risk. When `request` originates externally and `name` is user-controlled, untrusted data is **concatenated directly into SQL syntax**. A taint analyzer needs to track:

1. `request.get("name")`: data source, assigning property `Untrusted`;
2. `readUserName`: **return value** carries property `Untrusted`;
3. `buildUnsafeSql(userName)`: **argument** carries the property into the callee;
4. String concatenation: untrusted data influences the return content `sql`;
5. `statement.executeQuery(sql)`: sink executing dynamic SQL.

This path crosses **two returns and multiple method boundaries**. Inspecting only strings inside `runUnsafe` without tracking sources and the SQL-building helper can miss the origin of the risk.

### 11.1. Context-Appropriate Fix: Parameterized Queries

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Map;

static void runSafe(Connection connection, Map<String, String> request)
        throws SQLException {
    String name = readUserName(request);

    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getInt("id"));
            }
        }
    }
}
```

Parameterized queries keep **data values** separate from **SQL syntax**, making this the preferred fix here. If dynamic table/column names are required, `?` placeholders cannot substitute SQL identifiers; a dedicated allowlist/trusted identifier mapping must be designed.

An analyzer with a model for `PreparedStatement` can treat the data path through `setString` differently from string concatenation passed to `Statement.executeQuery(String)`. However, **not every "escape" function should be treated as a safe sanitizer** without considering the execution context and API.

### 11.2. Taint Summaries Differ from Nullability Summaries

`buildUnsafeSql` normally returns a **non-null** `String` on normal paths even when `userName == null` (Java string concatenation turns `null` into the text `"null"`). That does not make the data trustworthy.

A summary might state:

```text
buildUnsafeSql(arg0):
  Normal return is NonNull
  Return content depends on arg0
  If arg0 is Untrusted, return is Untrusted
```

Thus **nullability** and **taint** are two distinct properties. "Non-null" does not mean "free of dangerous data."

## 12. Interprocedural Analysis Through Heap and Fields

Not all data flows directly from parameter to return. Data can be written into an object in method A and read back in method B.

```java
final class RequestContext {
    String userName;
}

static void fill(RequestContext context, String raw) {
    context.userName = raw;
}

static int length(RequestContext context) {
    return context.userName.length();
}

static void run(String incoming) {
    RequestContext context = new RequestContext();
    fill(context, incoming);
    length(context);
}
```

If `incoming == null`, `fill` sets `context.userName = null`; `length` then throws `NullPointerException`. An analyzer tracking only `fill`'s return value will miss it because the method returns `void`.

What must be inferred:

```text
Call fill(context, incoming)
  param context -> same RequestContext object
  param raw     -> value incoming
  heap effect   -> context.userName := raw

Call length(context)
  reads context.userName
  may be null
  dereference .length() -> NPE
```

This is **flow through the heap** and **aliasing**, not passing values back by modifying a parameter variable.

### 12.1. Exceptional Paths Can Leave Partial State

```java
static void updateProfile(RequestContext context, String raw) {
    context.userName = raw;

    if (raw == null) {
        throw new IllegalArgumentException("missing user name");
    }
}
```

If the caller catches `IllegalArgumentException` and continues using `context`, the `userName` field **was already set to null before the error occurred**. A summary recording only "an exception occurs" while discarding heap effects on the exceptional path would be inaccurate.

If the requirement is "do not mutate the object when validation fails," **validate inputs before updating**:

```java
static void updateProfile(RequestContext context, String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("missing user name");
    }

    context.userName = raw;
}
```

This rule matters for state consistency, multi-step safety, and resource analysis—not just null dereferences.

## 13. Putting It Together: The Call-Return-Exception Model on CFGs

An **interprocedural CFG** (also called a *supergraph* in some literature) connects per-method CFGs via edges:

- **Call edge:** from the call site to the callee's entry, binding argument values to parameters.
- **Normal return edge:** from normal return points of the callee to the continuation after the call site, binding the return value.
- **Exceptional edge:** from the callee's throwing path to an applicable handler in the caller or propagating outward to higher layers.

Example:

```java
static String normalize(String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("raw is null");
    }
    return raw.trim();
}

static int computeLength(String raw) {
    try {
        String value = normalize(raw);
        return value.length();
    } catch (IllegalArgumentException error) {
        return -1;
    }
}
```

Conceptual CFG:

```mermaid
flowchart TD
    A["Caller: computeLength(raw)"] --> B["Call: value = normalize(raw)"]
    B --> C["Callee entry: parameter raw = caller raw"]
    C --> D{"raw == null?"}
    D -->|"Yes"| E["throw IllegalArgumentException"]
    D -->|"No"| F["return raw.trim()"]
    F --> G["Normal return edge: value = result"]
    G --> H["value.length(); return length"]
    E --> I["Exceptional edge: caller catch IllegalArgumentException"]
    I --> J["return -1"]
```

When `raw = null`, `normalize` throws an exception, the caller enters `catch`, and returns `-1`. When `raw = "  hi  "`, `normalize` returns `"hi"` and the caller returns `2`.

**Model scope:** `String.trim()` along this path is called on a non-null reference, so normal return is non-null. In general programs, tools also need to account for other exceptions from related operations and the limits of the model used.

### 13.1. Do Not Cross-Wire Returns Between Call Sites

```java
static String identity(String value) {
    return value;
}

static int example() {
    String first = identity("a");
    String second = identity(null);

    // Two distinct call sites, different return values
    return first.length();
}
```

If an algorithm connects **every return of `identity`** to **every call site** without preserving context, it can propagate the `null` result of the second call back to `first` and falsely warn that `first.length()` is unsafe even though `first` is always `"a"`.

An interprocedural method enforcing call/return matching or applying summaries per call avoids this invalid path mixing. This is a key motivation for **context sensitivity** and call–return-balanced interprocedural analysis algorithms.

## 14. Recursion, Call Cycles, and Fixed Points

When the call graph contains cycles—such as mutually recursive or self-recursive methods—summarization must iterate until information stabilizes.

```java
static int countdown(int n) {
    if (n <= 0) {
        return 0;
    }
    return 1 + countdown(n - 1);
}
```

To reason over an input range, the summary of `countdown` can **depend on itself**. An abstract analyzer can:

1. Initialize the summary at unknown/bottom according to the domain and algorithm;
2. Analyze the method body using the current summary;
3. Join the new facts into the summary;
4. Repeat until reaching a **fixpoint**, or apply widening/bounds to control cost.

In Java `int`, integer overflow and path conditions must be accounted for if proving the return equals `n` mathematically. For `n > 0` in `int`, the recursion logically decreases toward 0, yet overly large inputs can trigger `StackOverflowError` due to stack limits. Reasoning from arithmetic equations alone does not prove recursive execution always completes normally.

### Interprocedural Trade-offs

| Increasing precision via | Cost / difficulty |
| --- | --- |
| Distinguishing more caller contexts | More summaries/states to store |
| Distinguishing aliases and heap regions | Cost of points-to/heap models |
| Considering more dispatch targets | Larger call graph, over-warning if targets are infeasible |
| Tracking path conditions | Path explosion or solver overhead |
| Full exception modeling | Many exceptional edges and handlers |
| Deep library/dependency analysis | Longer runtime, reliance on bytecode/models |
| Handling recursion with fixpoint | May require widening, summaries, or bounds |

## 15. Recognizing False Positives and False Negatives

Interprocedural analysis is highly useful, yet easily affected by unstated assumptions.

### 15.1. False Positives from Failing to Distinguish Callers

```java
static String passThrough(String input) {
    return input;
}

static int onlyNonNullCaller() {
    return passThrough("valid").length();
}
```

If a summary only states `passThrough` "may return null" because elsewhere in the program it is called with `null`, the analyzer may warn at `onlyNonNullCaller`. Yet **this specific call path** passes the constant `"valid"` and `passThrough` returns that same reference, so there is no null dereference here.

During triage, check whether the caller → argument → callee → return path **is feasible**, rather than suppressing simply because the code looks simple.

### 15.2. False Positives from an Overly Broad Call Graph

An interface has multiple implementations, yet the actual system only instantiates and passes a safe implementation. If the analyzer assumes a `null`-returning implementation can also be invoked at that site, the warning may be spurious. Check dependency injection configuration, object instantiation scope, and runtime type evidence before dismissing the warning.

### 15.3. False Negatives from Missing Side Effects or Exceptions

If a checker looks only at the `void` return of `fill(context, raw)` without modeling `context.userName = raw`, it may miss the null dereference in `length(context)`.

If a checker inspects only `throws` declarations without considering unchecked exceptions, it may miss a `NullPointerException` path from a library or dereference call.

### 15.4. "No Warnings" Does Not Prove System-Wide Safety

Common limitations include:

- Analysis scope excludes dependencies or library models;
- Reflection, native code, dynamic proxies, runtime class loading;
- Cross-thread field accesses and data races;
- Bounded call graph or recursion depth;
- Unmodeled environment values, configs, or framework lifecycles;
- Performance optimizations merging contexts or paths.

Always read **the rule documentation and supported scope** rather than interpreting a single clean run as proof of every safety property.

## 16. Workflow for Reading Interprocedural Warnings in IDE, Build, and CI

An illustrative trace:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Sink: WelcomeService.java:48, name.toUpperCase()

Source:
  HTTP request map (argument inputs)

Call chain:
  welcome(inputs)
    -> findDisplayName(inputs)
       -> Map.get("displayName")
       <- returns possible null
    <- name = possible null
  -> name.toUpperCase()

Outcome:
  NullPointerException possible if key absent
```

File names, line numbers, and rule IDs are illustrative.

Triage workflow:

1. **Identify the sink**: dereference, division by zero, SQL execution, resource operation, or dangerous API?
2. **Trace backward along the call chain**: which calls pass values into callees, and which summaries return results?
3. **Check arguments and preconditions**: did the caller validate before calling? Are there invariants the tool missed?
4. **Check normal/exceptional exits**: does the return value actually exist on the error path? Do `catch` or `finally` alter the outcome?
5. **Check heap/aliasing**: does the callee mutate shared objects, fields, or resource state?
6. **Check dynamic dispatch**: do candidate target methods match actual runtime configuration?
7. **Find a witness**: construct reproducing inputs/call sequence or prove the path condition infeasible.
8. **Fix according to contract**: validation, return type, `null` handling, exception policy, TWR, or parameterized APIs; avoid merely hiding the warning.
9. **Add regression tests to CI**: run build, unit tests, and static analysis after fixing; if suppressing, record the reason and scope limit.

### Choosing an Action

| Finding | Recommended handling |
| --- | --- |
| Caller passes `null` to a callee disallowing `null` | Validate in caller or clarify precondition |
| Callee may return `null` but caller dereferences unconditionally | Handle return per contract or change API |
| Callee throws an exception not properly handled by caller | Adjust `catch`/`throws`/fallback path, preserving root cause |
| Callee mutates object into invalid state | Validate before mutation; consider immutability |
| Taint flows via return to SQL sink | Use `PreparedStatement` and proper trust boundaries |
| Warning stems from infeasible context/dispatch | Record evidence; improve annotations/models if possible; suppress minimally |

## 17. Practical and Self-Check Exercises

### Exercise 1 — Primitives and References

Predict the output:

```java
static final class Counter {
    int value;
}

static void change(int amount, Counter counter) {
    amount = 100;
    counter.value = 9;
    counter = new Counter();
    counter.value = 50;
}

static void example() {
    int amount = 4;
    Counter counter = new Counter();
    counter.value = 1;

    change(amount, counter);
    System.out.println(amount);
    System.out.println(counter.value);
}
```

Explain what is passed from caller to callee and what is updated on the heap.

### Exercise 2 — Propagating a Possibly-Null Return Value

```java
static String choose(boolean enabled) {
    return enabled ? "ready" : null;
}

static int length(boolean enabled) {
    return choose(enabled).length();
}
```

Write out both concrete paths and state which input causes an NPE. What information must a minimal summary of `choose` represent?

### Exercise 3 — An Exception Crossing Three Layers

```java
static int c(String text) {
    return Integer.parseInt(text);
}

static int b(String text) {
    return c(text);
}

static int a(String text) {
    try {
        return b(text);
    } catch (NumberFormatException error) {
        return -1;
    }
}
```

When `text = "oops"`, where does the exception originate, which methods does it pass through, and where is it caught? Is any normal `int` value returned from `c`?

### Exercise 4 — Returning `void` Still Propagates State

```java
static final class State {
    String token;
}

static void setToken(State state, String value) {
    state.token = value;
}

static int consume(State state) {
    return state.token.length();
}
```

If a caller creates a `State` and calls `setToken(state, null)` followed by `consume(state)`, what must an analyzer model besides the return value?

### Exercise 5 — Two Callers and a Coarse Summary

```java
static String same(String s) {
    return s;
}

static int good() {
    return same("abc").length();
}

static int bad() {
    return same(null).length();
}
```

Why does the summary "`same` returns `MaybeNull`" easily cause a false positive in `good`? Which relational summary distinguishes them?

### Exercise 6 — Taint Across Multiple Calls

```java
static String input(java.util.Map<String, String> map) {
    return map.get("name");
}

static String sql(String name) {
    return "SELECT * FROM users WHERE name = '" + name + "'";
}

static void execute(java.sql.Statement statement,
                    java.util.Map<String, String> map)
        throws java.sql.SQLException {
    statement.executeQuery(sql(input(map))).close();
}
```

Identify the source, propagation points across arguments/returns, and sink; explain how to fix it instead of merely "escaping strings."

### Exercise 7 — Call Graph and Virtual Dispatch

In the `Formatter` example in Section 8, assume only `TrimFormatter` is instantiated and passed to `length` on all feasible paths. If the tool still warns that the return may be `null` due to `NullFormatter`, what evidence should you check to confirm a false positive?

### Exercise 8 — Return vs. Exceptional Exit

```java
static int parse(String s) {
    return Integer.parseInt(s);
}

static int caller(String s) {
    int value = 10;
    try {
        value = parse(s);
    } catch (NumberFormatException error) {
        return value;
    }
    return value;
}
```

With `s = "bad"`, what does the method return? Why can we not say `value` received a result from `parse` before `catch` ran?

### Suggested Answers

- **Exercise 1:** Prints `4` and `9`. The primitive parameter is copied; `counter.value` changes on the object the caller still references; reassigning the parameter variable `counter` does not change the caller's reference.
- **Exercise 2:** `enabled=true` returns `4`; `false` returns `null` from `choose` and `length()` throws NPE. Good summary: `enabled=true ⇒ return non-null`, `enabled=false ⇒ return null`.
- **Exercise 3:** `Integer.parseInt("oops")` throws `NumberFormatException` inside `c`; the exception propagates through `c` and `b`, and is caught by `catch` in `a`; `a` returns `-1`. No normal `int` returns from `c` on that path.
- **Exercise 4:** The analyzer must propagate the reference relation to `State`, the write effect `state.token = null`, and the read in `consume`; `void` does not mean "no effect."
- **Exercise 5:** A summary merging inputs from both callers can yield `MaybeNull` for both. A relational summary `return == arg0` establishes that `good` receives a non-null constant whereas `bad` receives `null`.
- **Exercise 6:** Source: `map.get("name")`; via `input` return → `sql` argument → `sql` return; sink: `Statement.executeQuery(String)`. Use `PreparedStatement` and bind parameters rather than concatenating user data into SQL syntax.
- **Exercise 7:** Verify the set of objects that can reach the call site, dependency injection/lifecycle configuration, all allocation sites, and dispatch; also check whether `formatter` itself can be `null`. Suppress only if the `NullFormatter` path is genuinely infeasible.
- **Exercise 8:** Returns `10`. `parse("bad")` throws before producing a return value, so the assignment `value = parse(s)` does not complete and the caller retains `value = 10`.

## 18. Summary of Core Knowledge

- **Interprocedural** means connecting data and control flows **between caller and callee**, rather than examining each method in isolation.
- Java uses **pass by value**: primitive arguments are copied, and reference values are copied; however, a callee can mutate **shared objects**, which the caller observes.
- Data flows via **arguments → parameters**, **return → call result**, **heap effects**, and **exceptions → handlers/callers**. These channels must remain distinct.
- A **method summary** can express preconditions, returns, exceptions, heap/aliasing, and taint; richer relational summaries help reduce false positives.
- **Call graphs** and **dynamic dispatch** determine which callees may execute; a call graph missing targets causes false negatives, while one too broad creates false positives.
- **Context sensitivity** separates callers; **path sensitivity** and **heap modeling** address orthogonal precision dimensions. No single technique guarantees every conclusion is exact.
- An exception from a callee can **skip the return assignment**, while **side effects committed** prior to the exception must still be preserved.
- For Java warnings in IDE/build/CI, always trace **data source, call paths, arguments, return values, exceptions, heap state, and path feasibility**, then fix per business contract and verify with tests.

**Key terms:** intraprocedural analysis, interprocedural analysis, caller, callee, call site, call graph, argument-to-parameter mapping, normal return, exceptional return, method summary, precondition, postcondition, heap effect, aliasing, points-to analysis, dynamic dispatch, context sensitivity, path sensitivity, taint source, sink, nullability, false positive, false negative, fixpoint.

**Further reading:** Java Language Specification sections on parameter passing, method invocation evaluation, and exception handling; literature on *interprocedural data-flow analysis* and *call/return matching* algorithms. Rule names and traces in this lesson are teaching examples and do not represent the exact output format or guarantees of any specific static analysis product.
