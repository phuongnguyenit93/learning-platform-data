# Libraries Without Source Code and Substitute Behavior Models

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we study how static analysis of Java source code and bytecode detects bugs, security risks, and quality issues—from control-flow graphs, data flow, and abstract interpretation to reading warnings and integrating into IDE, build, and CI.

During **interprocedural analysis**, tools must connect facts across calls: from arguments to parameters, from return values back to callers, and through object state mutations or exceptions. In real Java projects, many calls enter third-party libraries. Sometimes the tool **lacks source code**, **lacks implementation bytecode**, or cannot fully model how the library works. Treating a call arbitrarily as "does nothing" can corrupt analysis conclusions.

This lesson in the **Interprocedural Analysis** chapter shows how to distinguish code-availability situations, construct **substitute behavior models** (*library models*, *method summaries*, *stubs/contracts*), understand impacts on call graphs, data flow, nullness, resources, and taint analysis, and verify result reliability in build and CI.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **missing source code** from **missing bytecode or observable implementation**.
2. Explain why a call with unknown behavior can distort conclusions about return values, the heap, exceptions, and data paths.
3. Read and write a conceptual **method summary**, including preconditions, postconditions, input–output relations, and side effects.
4. Compare strategies: **bytecode analysis, manual models, stubs, API contracts, havoc, and conservative assumptions**.
5. Apply modeling to Java examples covering nullness, resources, and SQL injection risks.
6. Assess sources of false positives/false negatives and verify models when integrating tools into IDE, Maven/Gradle, or CI.

## 2. What Does "Without Source Code" Actually Mean?

In Java, an application may call a library distributed as a `.jar` containing `.class` files. **Lacking `.java` files does not automatically mean lacking information to analyze**: bytecode still reveals instructions, branches, calls, types, and field operations.

| Situation | What can the tool observe? | Appropriate analysis approach |
| --- | --- | --- |
| **Source and bytecode available** | AST, type symbols, JVM instructions, and metadata | Analyze code or IR directly with needed library models |
| **No source, JAR with bytecode available** | `.class` instructions, call sites, reconstructed CFG, partial debug info | Analyze bytecode; add summaries for hard-to-infer APIs |
| **Only API/interface or stub JAR, missing implementation** | Signatures, types, annotations, documented contracts if any | Model possible behaviors; never deduce guaranteed values from signatures alone |
| **Native/JNI, system calls, or remote services** | Java boundary, parameter types, sometimes Java wrappers | Model side effects, results, failures, and out-of-process interactions |
| **Reflection, proxies, or framework-driven dynamic behavior** | Partial calls, config, and types; targets may be known only at runtime | Model entry points/call targets, framework config, or add rules |
| **JAR with bytecode excluded from analysis classpath** | Only partial or failed symbol resolution | Fix analysis configuration; do not mistake this for an inherent Java limitation |

For example, if a project includes `vendor-client.jar` without `-sources.jar`, a bytecode analyzer **can** still inspect compiled Java methods. However, it may still miss dynamic reflective calls, JNI internals, runtime config, HTTP service behavior, and lazily loaded classes.

**Missing source** is thus a packaging/delivery condition; **unobservable behavior** is the core challenge for interprocedural analysis. The two are related yet distinct.

## 3. Why Do Interprocedural Calls Need Behavior Models?

Consider a Java example calling a library that exposes only an interface:

```java
interface ExternalNormalizer {
    String normalize(String value);
}

final class AccountService {
    private final ExternalNormalizer normalizer;

    AccountService(ExternalNormalizer normalizer) {
        this.normalizer = normalizer;
    }

    boolean isAdmin(String role) {
        String normalized = normalizer.normalize(role);
        return "admin".equals(normalized);
    }
}
```

At call site `normalizer.normalize(role)`, the signature tells us the method takes a `String` and returns a `String`. **It does not prove**:

- Whether the return value is guaranteed non-null.
- Whether the return value equals the input, is lowercased, or can ever differ from `"admin"`.
- Whether the method can throw exceptions or fail to return normally.
- Whether the implementation reads config, writes logs, performs I/O, or mutates other state.
- Which implementation dependency injection will actually supply.

Here `"admin".equals(normalized)` tolerates `normalized == null`; still, the method name `normalize` does not prove safe authentication or authorization behavior.

Single-method (*intraprocedural*) analysis may treat the return value as **unknown**. Interprocedural analysis needs one of two options: **open and analyze the callee body**, or **apply a substitute behavior model** strong enough for the question being asked.

### 3.1. Data Does Not Flow Only Through Returns

For a method `void update(List<String> names)`, having no return value **does not** prove the method is harmless: it can add/remove elements, mutate referenced objects, throw exceptions, call external APIs, or store facts in global state.

In the caller's CFG, a call may have a **normal continuation** edge and **abnormal exit** edges. In the data-flow graph, it can relate arguments, outputs, the heap, and external data sources. Omitting any of these can invalidate conclusions.

## 4. Method Summaries: Replacing Method Bodies with Controlled Relations

A **method summary** does not have to "predict exact outcomes" of a method. It captures **the behaviors the analysis needs to know** at a sufficient level of abstraction.

Think of a call as:

```text
(args, heap_before, global_state)
     --[library method]-->
(return_value, heap_after, exception_or_normal_exit, effects)
```

A summary can include:

| Component | Modeling question to answer | Example |
| --- | --- | --- |
| **Precondition** | Which inputs does the contract accept? | `arg != null`, `index >= 0` |
| **Return relation** | How does the result depend on inputs? | `return = arg.trim()`, or `return may be null` |
| **Heap effect** | Which objects/fields can change? | `list` is sorted or has elements added |
| **Exception effect** | With which errors can it exit? | `IOException`, `SQLException`, unchecked exceptions |
| **Taint propagation** | Where can untrusted data flow? | `return` depends on data in parameter 0 |
| **Resource/typestate effect** | Which state does a resource transition to? | Stream opened, closed, or ownership transferred |
| **Call/side effects** | Does it produce external effects? | Network calls, file writes, logging, callbacks |

Depending on the tool, summaries are expressed via annotations, custom rules, API specifications, query configs, stub sets, or internal structures. **This table describes logical content**, not a universal Java configuration format.

### 4.1. Summaries Are Property-Specific Approximations

You do not need one model describing every library detail for every purpose:

- **Nullness** rules care when results can be `null`.
- **Taint/security** rules care about sources, propagation paths, and sinks.
- **Resource leak** rules need to know which methods open, close, or transfer ownership.
- **Constant propagation** rules need value relations between arguments and returns.
- **Architecture** rules need dependency and call edges.

A summary adequate for nullness can be completely **insufficient** to prove returned data is safe for SQL. Never treat "non-null" as a sanitizer, or "returns a `String`" as proof of no side effects.

## 5. Three Ways to Handle a Call Without an Analyzed Body

### 5.1. Analyze Bytecode Directly When Available

When a JAR contains Java bytecode and configuration permits, CFGs, call graphs, and data-flow facts can be built from `.class` files. This preserves much more information than treating the entire API as opaque, especially for pure Java logic.

However, bytecode alone does not reveal behavior behind native calls, HTTP services, deployment environments, frameworks, or unresolved reflective calls. Bytecode analysis still commonly needs models for the JDK and popular libraries.

### 5.2. Use Supported Summaries/Contracts

When documentation and verification establish a specific API relation, we can encode it. For example, `String.trim()` creates a returned `String` derived from the receiver string's content; **it does not convert untrusted data into SQL-safe data**.

A hypothetical specification:

```text
METHOD: example.vendor.TextOps.transform(input: String) -> String
RETURN:
  may_be_null = true
  may_depend_on = input
EXCEPTION:
  may_throw = true
HEAP:
  mutable_reachable_state = unknown
TAINT:
  output_may_depend_on_untrusted_input = true
```

This is **pseudocode illustrating a conservative model**, not executable syntax for SpotBugs, CodeQL, Semgrep, SonarJava, or any specific tool. For a real API, verify each clause before encoding it in a model.

### 5.3. Selectively Apply `unknown` or `havoc`

When behavior is unknown, a conservative abstraction can **forget** conclusions no longer guaranteed:

```text
Before call:
  list.size = 3
  state.flag = false

After unmodeled call:
  return = UNKNOWN
  reachable_mutable_heap = UNKNOWN   (if library can mutate)
  may_throw = UNKNOWN / possible
  global_effects = UNKNOWN          (within checked scope)
```

This relaxation of known facts is often called **havoc**. It avoids falsely claiming "the library changed nothing" without evidence.

**Important:** `return = UNKNOWN` alone **may not be conservative** if the library can also mutate the heap, throw exceptions, invoke callbacks, or pass data to sinks. The havoc scope must fit the language model, accessibility, and property being proved.

## 6. Over-Approximation, Under-Approximation, and Result Trustworthiness

Let `Behaviors(m)` be the real behaviors of a method when called within the studied scope. A conservative model for **proving absence of bugs** generally needs:

```text
Behaviors_real(m) ⊆ Behaviors_model(m)
```

Meaning the model may **add possibilities** yet must not omit real behaviors under its stated assumptions and boundaries.

| Assumption style | Possible impact |
| --- | --- |
| **Overly narrow model**: assumes return always non-null or never throws | Can drop a real bug path → **false negative** |
| **Overly broad model**: treats all results/heap as unknown | Can introduce paths that never occur → **false positive** |
| **Model aligned with verified contracts** | Reduces spurious warnings within contract scope |
| **Stale model** after library upgrade | Can fail in either direction depending on API changes |

A model saying "library always returns `null`" is not safe either if other values can be returned; an encompassing model must retain **all possible behaviors**, not pick one arbitrary outcome.

### 6.1. Safety Depends on Preconditions

An API may guarantee a non-null return **only when** parameters are non-null or configuration is valid. If a summary drops the precondition, users may apply the guarantee where the contract does not hold.

A well-formed model states explicitly:

```text
IF precondition is established:
    apply documented postcondition
ELSE:
    follow modeled error/unknown behavior
```

Never handle "precondition not satisfied" by silently assuming that branch infeasible unless the analyzer has proof the caller established the precondition.

## 7. Java Example 1: Missing Return-Value Model and Nullness

Suppose a project calls an opaque library:

```java
interface CustomerDirectory {
    String findDisplayName(long customerId);
}

final class GreetingService {
    private final CustomerDirectory directory;

    GreetingService(CustomerDirectory directory) {
        this.directory = directory;
    }

    String greeting(long id) {
        String name = directory.findDisplayName(id);
        return name.toUpperCase();
    }
}
```

This code **can throw `NullPointerException`** if `findDisplayName` returns `null`. The `String` signature does not stop Java from returning `null`. If the analyzer sees no implementation and has no matching annotation/contract, the cautious choice is keeping **`MAYBE_NULL`**.

```text
Caller: greeting(id)
    |
    v
findDisplayName(id) -- return model --> {null, nonnull}
    |
    v
name.toUpperCase()
    |
    +--> name == null: NPE
    +--> name != null: continue normally
```

If official API documentation and applicable conditions prove the result is **always non-null**, an appropriate `NONNULL` summary can be added. Yet if the service can return `null` when a customer is not found, a `NONNULL` summary **hides a bug**.

A direct fix independent of library specs:

```java
String greeting(long id) {
    String name = directory.findDisplayName(id);
    if (name == null) {
        return "GUEST";
    }
    return name.toUpperCase(java.util.Locale.ROOT);
}
```

This fix addresses the `null` branch; it does **not** automatically handle other exceptions thrown by the library or authorization failures when retrieving customer data.

## 8. Java Example 2: Taint Flowing Through a Library Without Source

Consider a data path from a user parameter to a SQL query:

```java
interface ExternalFormatter {
    String formatName(String input);
}

static void search(
        java.sql.Statement statement,
        ExternalFormatter formatter,
        String userInput) throws java.sql.SQLException {

    String formatted = formatter.formatName(userInput);
    String query =
            "SELECT id FROM users WHERE name = '" + formatted + "'";

    try (java.sql.ResultSet rows = statement.executeQuery(query)) {
        while (rows.next()) {
            // Process results
        }
    }
}
```

Assume `userInput` comes from an HTTP request and is untrusted. An analyzer might trace:

```mermaid
flowchart LR
    S["userInput: untrusted source"]
    F["ExternalFormatter.formatName"]
    Q["SQL string concatenation"]
    K["Statement.executeQuery: sink"]
    S --> F --> Q --> K
```

**Question:** Without seeing the body of `formatName`, can we treat its return value as safe for SQL? **No.** Names like `formatName` or `sanitize` do not establish that it is an adequate sanitizer for SQL syntax context.

A conservative taint model can record:

```text
If input may be TAINTED:
    formatter.formatName(input) return may be TAINTED
```

This states taint **may** propagate, without claiming every implementation passes data verbatim. If the library genuinely transforms inputs into safe constants, the rule may over-warn (*false positive*); inspect the contract and implementation.

### 8.1. Do Not Fix by "Self-Declaring a Sanitizer"

Adding a summary claiming "`ExternalFormatter.formatName` is always CLEAN" just to silence a warning can create **false negatives** if the implementation only trims whitespace, changes case, or formats text without preventing SQL injection.

The targeted fix is **parameterizing values**:

```java
static void searchSafely(
        java.sql.Connection connection,
        ExternalFormatter formatter,
        String userInput) throws java.sql.SQLException {

    String formatted = formatter.formatName(userInput);
    String sql = "SELECT id FROM users WHERE name = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, formatted);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                // Process results
            }
        }
    }
}
```

`PreparedStatement` parameterizes **values**, so input is not concatenated directly into query syntax in this example. This does not imply every input is business-valid or authorized; dynamic table/column identifiers still require separate controls.

### 8.2. Sources, Sinks, Sanitizers, and Summaries Are Distinct Concepts

| Concept | Role |
| --- | --- |
| **Source** | Where untrusted or sensitive data originates, e.g., HTTP parameter |
| **Propagation summary** | Data/taint transfer relation across arguments, return, and heap |
| **Sanitizer/cleaning model** | Valid only when safety is guaranteed for the **exact usage context** |
| **Sink** | Sensitive operation, e.g., executing SQL built by string concatenation |
| **Barrier/parameterization** | Specific safety boundary, such as passing values via parameterized APIs |

Not every string transformation is a sanitizer, and not every constant-returning function guarantees the system has no other security risks.

## 9. Java Example 3: Resources, Ownership, and Heap State

A library class returns a resource:

```java
interface ExternalFileSource {
    java.io.InputStream open(String key) throws java.io.IOException;
}

static int firstByte(ExternalFileSource source, String key)
        throws java.io.IOException {
    java.io.InputStream input = source.open(key);
    return input.read();
}
```

From the signature, the analyzer knows `open` may throw declared `IOException`, yet does not know:

- Whether it returns a non-null stream or can return `null`.
- Whether the caller or the library is responsible for `close()`.
- Whether the stream might already be closed or open.
- Whether `read()` can return `-1` at EOF or throw an I/O error.

If the contract specifies the caller **owns and must close** the returned stream, an unclosed call can cause a resource leak. Under that contract, the appropriate form is:

```java
static int firstByte(ExternalFileSource source, String key)
        throws java.io.IOException {
    try (java.io.InputStream input = source.open(key)) {
        return input.read();
    }
}
```

Yet `try-with-resources` here assumes `open` returns a readable `InputStream`; if the API permits `null`, `input.read()` still risks NPE. If ownership does **not** belong to the caller, closing the stream can also violate usage rules. **Check the actual contract**, rather than inferring from the method name `open`.

### 9.1. Resource Typestate

A resource rule may use a model:

```text
state ∈ {UNOPENED, OPEN, CLOSED, UNKNOWN}
open():  UNOPENED -> OPEN     (per specific contract)
close(): OPEN -> CLOSED
read():  safe only under protocol for the appropriate state
```

This is an **abstract typestate** skeleton. Many APIs differ in idempotent closing, ownership transfer, streams backed by no OS handle, or exceptions during close; an accurate model must match the real API.

A library method `consume(input)` might read, close, retain a reference, or transfer ownership. Without knowing its effect, seeing a `void` return and keeping state `OPEN` can be unsound.

## 10. Heap and Alias Analysis When a Library Mutates Objects

Consider:

```java
interface ExternalMutator {
    void update(java.util.List<String> items);
}

static int sizeAfterUpdate(
        ExternalMutator mutator,
        java.util.List<String> values) {

    int before = values.size();
    mutator.update(values);
    int after = values.size();
    return after - before;
}
```

A flawed model might conclude `after == before` simply because the library method returns `void`. Yet implementations can modify the list, including adding or removing elements. If `values` is a mutable `List` and there is no contract that `update` is pure, the analyzer must **not preserve the `size` invariant** across the call.

### 10.1. Aliasing Propagates Effects Further

```java
java.util.List<String> first = new java.util.ArrayList<>();
java.util.List<String> second = first;
mutator.update(first);
int count = second.size();
```

`first` and `second` point to the same object. If the library modifies contents via `first`, `second.size()` observes those modifications too. A summary naming only variable `first` without tracking **aliasing/points-to** can miss the affected path.

Without an exact heap model, the analyzer may need to **havoc mutable state regions reachable by the library** under Java constraints and points-to info, rather than wiping all facts across the whole program. Overly broad havoc creates noise; overly narrow havoc produces wrong conclusions.

### 10.2. Effects Hard to See in Source

Libraries can also:

- Store references in static fields or other objects for later processing.
- Invoke application-supplied callbacks, re-entering application code.
- Read/write out-of-process data, log, or send telemetry.
- Spawn asynchronous tasks running after the call returns.
- Mutate state via reflection or native methods.

Therefore, side-effect models often must distinguish **current state**, **global state**, **reachable heap**, and **asynchronous effects**. Not every static analyzer covers all of these.

## 11. Call Graphs: Opaque Libraries Can Cause Missing or Extra Edges

In Java, calls through interfaces or overrides do not determine all execution targets from signatures alone. Example:

```java
interface Plugin {
    void run();
}

static void execute(Plugin plugin) {
    plugin.run();
}
```

To build a **call graph**, an analyzer may use class hierarchies, instantiated-class info, points-to analysis, and framework metadata. If implementations reside in a JAR omitted from the classpath, are dynamically loaded, or are created via proxies, **the call graph can miss real targets**.

Such gaps affect interprocedural rules:

- **Security:** fails to link a path from an HTTP controller to a sink inside a library.
- **Nullness:** skips a method that can return null.
- **Resources:** misses callbacks opening/closing resources.
- **Architecture:** misses dynamic dependency edges.

Conversely, conservative analysis can add many call targets that never receive objects at runtime, causing warning traces to pass through infeasible callees.

```mermaid
flowchart TD
    A["Application caller"] --> I["Interface method"]
    I -.->|possible target 1| B["Implementation A"]
    I -.->|possible target 2| C["Implementation B"]
    I -.->|missing model?| D["Dynamic proxy / external code"]
```

This diagram shows possible targets; which edges appear in an **actual report** depends on the algorithm and analysis scope. Never treat an edge as proof that the implementation definitely ran.

### 11.1. Closed-World vs. Open-World

If the analyzer assumes it knows **all** implementations (*closed-world assumption*), it can narrow call targets more aggressively. Yet with plugins, reflection-extensible apps, or late-loaded classes, that assumption may be false.

In an *open-world* setting, unknown implementations can still appear. A safe model under that assumption generally retains the possibility of **unobserved targets**, rather than treating the current implementation set as complete.

## 12. Practical Summary Design: A Five-Step Process

**Step 1 — Define the property to prove.** State clearly whether the rule needs nullness, taint, typestate, arithmetic, side effects, or call paths. Avoid trying to build an all-purpose exhaustive model unnecessarily.

**Step 2 — Gather admissible evidence.** Use JAR/bytecode present on the classpath, public API signatures, annotations with verified semantics, version-matched docs, and library tests if available. **Never infer behavior solely from method names.**

**Step 3 — Write contracts and boundaries.** Specify caller preconditions, possible return outcomes, exceptions, mutable objects, and source/sink relations. Explicitly mark what remains unknown.

**Step 4 — Choose a safe abstraction.** For may-analysis properties, keep all behaviors that may occur. Use `UNKNOWN` or havoc for undetermined parts; adopt tighter models only when backed by evidence.

**Step 5 — Verify against versions and scenarios.** Write tests for boundary conditions, `null`, exceptions, mutations, resource lifecycles, and data flows. Match the summary against the library at the **deployed version**. Revisit models upon version upgrades.

### 12.1. Illustrative Summary Documentation Template

```text
Library: ExampleClient (version: verified version)
Method: fetch(String key) -> Response
Property being analyzed: nullness + exceptions + taint

Preconditions:
  key != null  [only when confirmed by docs/contract]

Normal return:
  response may be null?  [needs verification]
  response.body may depend on key?  [needs verification]

Exceptional exit:
  checked/unchecked failures  [needs corresponding model]

Heap/global effects:
  network access, cache writes  [if evidenced]

Evidence:
  versioned API contract / bytecode / tests

Unknowns:
  implementation behind remote service
```

This is a **review-note template**, not an executable configuration file. Bracketed items mark points needing verification, **not asserted facts about any real library**.

### 12.2. Testing a Model Is Not Proving a Model

A unit test can show a method returns non-null for several inputs. It **does not prove** all inputs and environments behave the same. Confidence can be strengthened via property-based tests, fuzzing, inspecting bytecode, and checking documentation, while distinguishing **empirical evidence** from **verified contract guarantees**.

When a model becomes the basis for **dismissing a security warning**, the evidence bar should be higher than for a model used only to prioritize review locations.

## 13. Substitute Models and Abstract Interpretation

On a CFG/call graph, data-flow analysis typically updates abstract states:

```text
IN[call_site] = pre-call state
OUT[call_site] = SUMMARY(callee, IN[call_site])
```

When multiple callees are possible, the outcome must cover all relevant possibilities:

```text
OUT = JOIN(
  SUMMARY(implementation_A, IN),
  SUMMARY(implementation_B, IN),
  SUMMARY(unknown_target, IN)  // if it may occur
)
```

**Join** and transfer functions must fit the active abstract domain. For instance, in nullness, one implementation returning `NONNULL` and another potentially returning `NULL` normally join to `MAYBE_NULL`.

In taint analysis, if any target can preserve taint, the joined state must retain `TAINTED`. In typestate, two call paths might leave states `OPEN` and `CLOSED`; when joining, the analyzer must represent **both** rather than picking one arbitrarily.

### 13.1. Summaries Reduce Interprocedural Cost

Rather than expanding the entire CFG of the same method at every call site, an analyzer can:

- Compute a summary once and reuse it whenever application conditions hold.
- Keep separate summaries per calling context (*context sensitivity*) if inputs need differentiation.
- Cache by bytecode version, classpath, rule profile, or matching keys.

However, reusing a summary out of context can merge independent states, creating false positives. **Mis-reusing** a stale summary after a JAR or config change can become unsound.

### 13.2. Recursion and Loops Inside Libraries

When analyzing a library body containing recursion or loops, computing a summary may itself require iterating to a **fixed point**. When the body is absent or disallowed from inspection, a substitute model supplies an abstract boundary; it is **not** proof the library cannot loop or throw exceptions.

Good summaries save cost while still modeling enough behavior not to obscure relevant bug paths.

## 14. When to Use Which Kind of Model?

| Practical situation | Preferred approach | Risks to watch |
| --- | --- | --- |
| JAR has bytecode, no source | Bytecode analysis with full classpath | Reflection, native code, and out-of-process resources |
| Interface only, implementations in plugins | Check target resolution capability; add conservative summaries | Missed dynamic dispatch, invalid closed-world assumptions |
| Standard API with reliable contract | Use versioned model/contract | Annotations or docs may omit edge cases |
| Native/JNI or RPC | Model returns, exceptions, external state, and taint | External world can change independently |
| Security library with verified sanitizer | Model for **exact sink and context** | Self-declaring sanitizers causes false negatives |
| Resources with complex lifecycles | Typestate/ownership summary | Misidentifying who owns closing responsibility |
| Total lack of behavioral info | Scoped `unknown`/havoc | Many false positives; never treat as no-op |

Principle: **recover observed behavior before substituting assumptions**; clearly flag unknown portions, especially in safety and security analyses.

## 15. Reading Warnings from IDE, Build, and CI

A hypothetical warning:

```text
Rule: possible-null-dereference
Location: GreetingService.greeting
Call: CustomerDirectory.findDisplayName
Return model: MAYBE_NULL (implementation unavailable)
Sink: name.toUpperCase()
Analysis scope: application source + declared dependencies
Library model version: 2
```

To read the warning properly:

1. **Identify the evidence:** is `MAYBE_NULL` because the library actually allows null, or because the analyzer defaulted to `UNKNOWN` when implementation was missing?
2. **Determine available data:** does the library JAR contain bytecode? Did the analysis read that bytecode, or see only the interface?
3. **Check API contracts:** is `null` permitted or not, and which annotations or call conditions apply?
4. **Inspect the path:** is there a guard before `toUpperCase`? Can the call throw exceptions, trigger callbacks, or mutate relevant state?
5. **Verify the model:** does the summary match the exact method name, overload, types, JAR version, framework, and rule scope?
6. **Verify with tests/review:** test edge cases; if null is valid, fix the caller; if over-warning, document the model limitation or suppression reason.
7. **Check CI:** did any job fail, skip, time out, lack classpath entries, disable rules, omit modules, or filter warnings?

### 15.1. "0 Warnings" Does Not Prove a Library Safe

```text
Application: analyzed
Vendor JAR: unresolved
External call model: returns unknown, effects omitted
Findings: 0
```

This case is **insufficient** to conclude no bugs remain. If `effects omitted` means side effects are ignored or data flow through the library is dropped, having zero findings may stem from **gaps in the model** rather than program safety.

In a trustworthy pipeline, unanalyzed modules, unresolved calls, unverified summaries, and resource-limit cutoffs should be logged, tracked, or reported separately.

## 16. Practical Exercises with Answers

### Exercise A — Source or Bytecode?

You receive `vendor-sdk.jar` containing only `.class` files with no attached source.

**Question:** Is a static analyzer completely unable to see branches inside the SDK? What evidence should you check?

**Answer:** No. Many tools reconstruct control structures from bytecode. Check whether the SDK actually contains Java implementations, whether the tool supports bytecode analysis, whether the JAR is on the classpath, and whether relevant methods are governed by native/reflection/remote calls. Missing source **does not automatically** mean missing method bodies.

### Exercise B — Null Return of an Opaque Library

```java
interface Library {
    String lookup(int id);
}

static int length(Library lib, int id) {
    return lib.lookup(id).length();
}
```

**Question:** Knowing only the signature `String lookup(int)`, can we dismiss a null-dereference warning? How should the caller be fixed?

**Answer:** You cannot dismiss it based on the signature alone. A Java implementation can return `null`. Either a trusted contract or a guard is required:

```java
static int length(Library lib, int id) {
    String result = lib.lookup(id);
    return result == null ? 0 : result.length();
}
```

This illustrative fix returns 0 when not found; choosing 0, throwing an exception, or handling otherwise is a **business decision** that must match actual requirements.

### Exercise C — `void` Does Not Mean No State Mutation

```java
interface Plugin {
    void modify(java.util.List<String> values);
}
```

**Question:** Can we keep `values.size() == 2` after `plugin.modify(values)` without knowing the implementation?

**Answer:** No. The plugin can add or remove elements; model heap effects or forget the `size` property that the call may alter. Keep `size == 2` only with a verified contract and matching applicability conditions.

### Exercise D — Taint Flowing Through a Method Named "sanitize"

```java
interface Sanitizer {
    String sanitize(String input);
}
```

**Question:** Should we mark `sanitize()` as a safe SQL sanitizer based purely on its method name?

**Answer:** No. You must know **which context** it sanitizes for, how it handles all relevant characters/scenarios, and whether its contract matches the sink. When unknown, retain taint propagation through the return. For values passed into SQL, use parameterized `PreparedStatement` rather than relying on a formatting method of unknown semantics.

### Exercise E — One Call Site, Multiple Targets

Suppose `PaymentHandler.handle()` has two implementations: `LocalHandler` returns non-null; `RemoteHandler` can return null.

**Question:** In a call graph where both implementations are possible targets, what is the nullness state in the caller after the call?

**Answer:** **`MAYBE_NULL`**, because possibilities from both must be joined. Narrow to `NONNULL` only with proof that the receiver cannot be `RemoteHandler` at that call site or with an appropriately verified summary for it.

### Exercise F — Designing a Plan to Handle Stale Models

A new library version changes its contract: a method that previously returned an empty list when nothing matched can now return `null`. CI still uses the old summary and reports 0 findings.

**Question:** What is the main risk and what steps fix it?

**Answer:** The overly narrow stale summary can cause **false negatives**. Bind models to dependency versions, update to `return = MAYBE_NULL`, re-run analysis, inspect caller dereferences, and add tests for the empty-result path. Historical "0 warnings" docs do not prove safety after library behavior changes.

### Exercise G — Drafting a Minimal Summary Yourself

Pick a real library API in your project (not necessarily with source) and build a table with columns: **input**, **return relation**, **nullness**, **exceptions**, **heap effects**, **taint flow**, **evidence/version**, **unknowns**. Then answer:

1. Which claims are based on documentation/contracts?
2. Which claims have only been tested on a few inputs?
3. Which claims must stay `UNKNOWN` or havoc?
4. If a model is overly narrow, which findings could be missed?
5. How can model verification be integrated into dependency review and CI?

**Self-assessment criteria:** A summary is well-founded when it clearly separates **evidence**, **assumptions**, **scope**, **version**, and **unknown possibilities**, never turning unknown into a safety claim.

## 17. Takeaways

- **Missing source does not mean missing bytecode**: JARs with `.class` files can still be analyzed; native code, RPC, reflection, and absent implementations create opaque regions.
- **Method summaries** replace method bodies with relations on **arguments, return, heap, exceptions, taint, typestate, and side effects**, at the granularity needed by the rule.
- When information is lacking, **conservative unknown/havoc** is generally better than assuming **pure/no-op/non-null/sanitized** without proof; yet overly broad models can raise false positives.
- **Models must cover real behavior within stated assumptions** if used to prove safety. Narrow models, missing callees, or stale summaries cause false negatives.
- Each analysis needs an appropriate summary: **nullness differs from taint; taint differs from resource ownership; returns differ from heap effects**.
- When integrating Java static analysis into **IDE, build, and CI**, check bytecode/classpath, library versions, coverage level, job status, and model provenance before drawing conclusions from either warnings or clean runs.
