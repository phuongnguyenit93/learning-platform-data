# Partial, Cross-Module, and Whole-Program Analysis

## Learning Objectives

After this lesson, you can:

- Distinguish **partial-program analysis**, **cross-module analysis**, and **whole-program analysis** when checking Java source code or bytecode.
- Explain why a bug spanning multiple methods cannot always be decided accurately by inspecting only the currently open method body.
- Identify the roles of **call graphs**, **method summaries**, type information, data flow, and boundary assumptions.
- Analyze the impact of dynamic calls via interfaces, inheritance, reflection, external libraries, multi-module builds, and code absent from the observed scope.
- Compare coverage, precision, cost, and when to use each analysis scope across IDE, build, and CI.
- Read **false positive** and **false negative** warnings based on call paths, preconditions, postconditions, and which components were actually analyzed.

This lesson belongs to the **Interprocedural Analysis** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module covers principles of static analysis for Java source code and bytecode—from CFGs, data flow, and abstract interpretation to bug detection, security risks, and integrating tools into IDE, build, and CI. In this context, the crucial question is not only **"which lines of code did the tool see?"** but also **"how well did the tool understand the calls and assumptions connecting them?"**

## 1. Three Analysis Scopes and Two Axes to Distinguish

Consider a Java application with three components:

```text
     Application/API
          |
          | call
          v
     Business Service
          |
          | call
          v
     Shared Library
```

If a bug originates from input data at the API, is transformed in the service, and throws an exception in the library, we must track facts **across multiple method boundaries**. Yet that **does not necessarily force the tool to load and analyze the entire codebase up front**.

There are two distinct axes:

1. **Scope of available code:** a single method, a set of methods/files, one module, multiple modules, or the entire codebase considered the program.
2. **Semantic linkage level:** analyzing each method in isolation (*intraprocedural*), or tracking facts across calls and returns (*interprocedural*).

A tool can perform **interprocedural analysis on a partial program** by using summaries for methods whose code is absent. Conversely, even when scanning every file in a repository, it might execute only **intraprocedural** rules and ignore cross-method data flow.

### Concepts

| Scope | Code directly inspected by tool | Common purpose | Key limitations |
|---|---|---|---|
| **Partial** | One or a few files, packages, methods, changed code, or a call-path slice | Fast feedback, isolating bugs, immediate IDE checks | Calls crossing outside scope need assumptions or summaries; missing facts can reduce precision |
| **Cross-module** | Multiple dependent modules/artifacts/subsystems | Follow data from API to service, libraries, repositories | Requires knowing dependency versions, interfaces, and callable behaviors |
| **Whole-program** | Code defined as "the whole program" under a given analysis configuration/scope | Inspect call paths, data flow, objects, and effects broadly | Relies on *closed-world* assumptions; real systems have reflection, native code, networks, plugins, or unmodeled libraries |

These approaches are **not mutually exclusive**. For instance, a tool can analyze an entire application spanning multiple Gradle modules while using method summaries for the JDK and third-party libraries. Or it can analyze one module using summaries of another without re-reading all bytecode.

### "Module" in Java Can Mean Different Things

**Module** here primarily means a **unit of build, deployment, or code ownership** such as a Gradle subproject, Maven module, JAR artifact, or library. Java also has the **Java Platform Module System (JPMS)** with `module-info.java`, declaring `requires` and `exports`. The two concepts are related yet not identical:

- A Gradle/Maven module can package a JAR that is **not a JPMS module**.
- Build-time dependency relations do not mean all runtime calls are known.
- JPMS metadata can clarify module accessibility, yet **does not automatically prove an exact call graph or data flow**.

## 2. Cross-Component Example: `NullPointerException` Risk

Here is a syntactically complete Java example, written concisely for readability, that could reside across three real modules:

```java
class Gateway {
    static String handle(String rawUser) {
        return GreetingService.greet(rawUser);
    }
}

class GreetingService {
    static String greet(String user) {
        String normalized = TextTools.normalize(user);
        return normalized.toUpperCase(java.util.Locale.ROOT);
    }
}

class TextTools {
    static String normalize(String input) {
        if (input == null) {
            return null;
        }
        return input.strip();
    }
}

class Demonstration {
    static void run() {
        String result = Gateway.handle(null);
        System.out.println(result);
    }
}
```

`String.strip()` exists in Java 11 and later. When `Demonstration.run()` calls `Gateway.handle(null)`, `null` flows through `Gateway` to `GreetingService`, and into `TextTools.normalize`. `normalize` returns `null`, so `normalized.toUpperCase(...)` throws `NullPointerException`. `println` never executes.

Call graph and value flow:

```text
  Demonstration.run()
       |
       | rawUser = null
       v
  Gateway.handle(rawUser)
       |
       | user = rawUser
       v
  GreetingService.greet(user)
       |
       | normalized = TextTools.normalize(user)
       v
  TextTools.normalize(input)
       |  input == null
       v
     return null
       |
       | normalized == null
       v
  normalized.toUpperCase(...) ---> NullPointerException
```

In a single method alone, facts may be insufficient to conclude:

- Looking **only at `GreetingService.greet`**: unknown what `TextTools.normalize` returns without its code or summary.
- Looking at **`GreetingService` and `TextTools`**: we know `greet(null)` fails, yet do not know whether any real caller passes `null`.
- Looking at **the full call path from `Demonstration.run()`**: there is a concrete reproduction `Gateway.handle(null)`.

The difference between **possibility of a bug** and **a proved-feasible bug path** is why interprocedural analysis must state its scope clearly.

## 3. Partial Analysis: Fast, Yet Must Be Transparent About Boundaries

Partial analysis can start from a single method currently being edited:

```java
static String greet(String user) {
    String normalized = TextTools.normalize(user);
    return normalized.toUpperCase(java.util.Locale.ROOT);
}
```

If `TextTools` code is not included in the analysis session, an analyzer has options:

1. **Treat the call result as unknown**: `normalized` may be `null` or non-null; a *possible null dereference* warning is justified as a **risk**.
2. **Use a stored summary or trustworthy annotation**: e.g., knowing `normalize(null) = null` and `normalize(nonNull)` yields non-null.
3. **Assume a contract**: valid only if that constraint is confirmed; assuming all returns are non-null without basis can miss bugs.
4. **Refrain from deep inference** and flag the limitation rather than issuing strong safety claims.

In option 1, results are conservative yet **prone to over-warning** if the real library always returns non-null. In option 3, overly optimistic assumptions cause **false negatives**.

### Partial Analysis Does Not Mean Poor Analysis

Local analysis can be highly accurate for bugs contained wholly within one method:

```java
static int broken(int x) {
    int divisor = x - x;
    return 100 / divisor;
}
```

Because `x-x` equals 0 in Java `int`, no caller needs to be read to spot the dangerous division. Conversely, checking whether an API value passes through 5 service layers to a SQL sink generally cannot be solved fully by isolated intraprocedural analysis.

**Principle:** choose a scope wide enough for **the dependency path that must be proved**, rather than assuming the widest scope is always most effective.

### "Analyze Only Changed Lines" Requires Caution

A small edit in a shared method can affect hundreds of callers. If CI inspects only modified lines while ignoring places consuming the old result, it can miss interprocedural regressions. Good incremental analysis must know **which edits invalidate caller summaries or results** and recompute affected regions.

## 4. Method Summaries: The Key to Compositional Analysis

Instead of re-opening a function's full body every time a caller appears, tools can generate a **method summary**—describing the call's essential effects.

A summary can record:

| Information kind | Example for `TextTools.normalize` |
|---|---|
| **Precondition** | Accepts both `input == null` and non-null |
| **Input–output relation** | `input == null ⇒ result == null` |
| **Remaining relation** | `input != null ⇒ result != null` |
| **Exceptions** | Assumes no exceptions for the two normal input cases in this example |
| **Side effects** | Modifies no shared state in the example body |
| **Relevant data region** | Parameter `input` and return value |

Nullness relations can be expressed as:

\[
S_{\mathrm{normalize}}(\mathrm{NULL})=\mathrm{NULL},
\qquad
S_{\mathrm{normalize}}(\mathrm{NON\_NULL})=\mathrm{NON\_NULL}.
\]

For `MAYBE_NULL` input, the summary yields `MAYBE_NULL`, because either case can happen.

### Never Record Only "Method Returns `String`"

The Java signature `static String normalize(String input)` says the return type is `String`; it **does not guarantee a non-null value**. A nullness summary captures **value** semantics rather than static types alone.

Generally, a summary can be a relation:

\[
S_f\subseteq \mathrm{InputState}\times\mathrm{Outcome},
\]

where `Outcome` can include **normal return values, exceptions, post-call heap state, and observable effects**. Depending on the tool, summaries may be logic formulas, taint sets, abstract domains, compressed call paths, or effect graphs.

Storing only a summary "always returns NON_NULL" for `normalize` here would be **wrong** for `input == null`. A tool relying on that wrong summary would fail to warn at `normalized.toUpperCase` despite the bug.

### Compositional Analysis

This analysis style works by:

1. Creating summaries for **callees**.
2. At **callers**, applying summaries as state transformers without re-opening every line of the callee.
3. When a callee changes, updating its summary and re-analyzing affected callers.

Compositional analysis fits multi-module projects and reusable libraries well. **Partial analysis** and **compositional analysis** are not synonymous: partial describes **available code scope**, while compositional describes **how results from analyzed units are combined**.

## 5. Propagating Information Across Calls and Return Values

An interprocedural call has three conceptual steps:

```text
     Caller before call
              |
       bind actual arguments
              v
     Callee at Entry
              |
     analyze body or summary
              |
       return / throw exception
              v
     Caller after call
```

In a simple nullness model:

```java
static String format(String raw) {
    String normalized = TextTools.normalize(raw);
    return normalized.toUpperCase(java.util.Locale.ROOT);
}
```

We track:

| Location | `raw` | `normalized` | Conclusion |
|---|---|---|---|
| Entry of `format` | MAYBE_NULL unless constrained by caller | Unassigned | Cannot assert safety yet |
| Before call | MAYBE_NULL | Unassigned | Propagate `raw` state into `input` |
| After `normalize` summary | MAYBE_NULL | MAYBE_NULL | Callee has a `null`-returning path |
| Before `toUpperCase` | Unchanged | MAYBE_NULL | Risk of `NullPointerException` |

If a caller checks first:

```java
static String safeCall(String raw) {
    if (raw == null) {
        return "UNKNOWN";
    }
    return format(raw);
}
```

along the path to `format(raw)`, `raw` is refined to **NON_NULL**. If analysis propagates conditions across calls and knows the summary, it can prove `normalized` is non-null for **this call path**. Yet `format` itself remains unsafe for another caller passing `null`.

This is the difference between **"is the function safe for all valid inputs?"** and **"is this specific call safe?"**.

## 6. Call Graphs and Actual Call Targets

For interprocedural analysis, the tool must know **which methods can execute at a call site**.

For a static call:

```java
TextTools.normalize(input);
```

the call target typically resolves cleanly once classpath and library versions are known.

However, Java supports **polymorphism** and **dynamic dispatch**:

```java
interface Cleaner {
    String clean(String input);
}

class SafeCleaner implements Cleaner {
    @Override
    public String clean(String input) {
        return input == null ? "" : input.strip();
    }
}

class IdentityCleaner implements Cleaner {
    @Override
    public String clean(String input) {
        return input;
    }
}

class ReportService {
    static String render(Cleaner cleaner, String raw) {
        String text = cleaner.clean(raw);
        return text.toUpperCase(java.util.Locale.ROOT);
    }
}
```

At `cleaner.clean(raw)`, the static type of `cleaner` is `Cleaner`. The executing method depends on the **object's runtime class**:

| Runtime object | When `raw == null` | Subsequent result |
|---|---|---|
| `new SafeCleaner()` | `clean` returns `""` | `toUpperCase` is null-safe |
| `new IdentityCleaner()` | `clean` returns `null` | `toUpperCase` throws `NullPointerException` |

One cannot conclude `Cleaner.clean` is **always safe** merely because one implementation checks for `null`.

### How Tools Build Target Sets

Common approaches:

- **Class Hierarchy Analysis (CHA):** uses inheritance/interface relations to find compatible call targets.
- **Rapid Type Analysis (RTA):** typically narrows targets using classes instantiated in observed code.
- **Points-to analysis:** estimates which objects a reference can point to, refining call targets accordingly.
- **Context-sensitive call analysis:** distinguishes call contexts to avoid merging unrelated states.

An algorithm may combine several techniques; the list above represents **ideas**, not a claim that every Java tool implements them identically.

### Incomplete Knowledge of Implementations Is Normal

An interface library may be implemented in another module or loaded dynamically. Under an **open-world** model, one cannot assume every implementing class already appears in the repository. Inspecting only two local implementations without accounting for user plugins can miss runtime call targets.

*Closed-world* analysis may treat known classes/entry points as complete **only when that assumption fits the goal and runtime environment**.

## 7. Cross-Module Analysis: Compile Dependencies Do Not Suffice to Understand Behavior

A Java system may be structured into:

```text
api-module
    |
    v
service-module
    |
    +----------> shared-utils.jar
    |
    +----------> persistence-module
                        |
                        v
                    database
```

Build dependency edges show **which artifacts are needed to compile/run**, yet do not show exactly **which caller invokes which callee** or **whether sensitive values flow across**.

Reliable cross-module analysis requires:

1. **Exact version alignment:** dependency source/bytecode must match the version actually used by the application.
2. **Type and call resolution:** including overloads, overrides, generics, interfaces, and dynamic dispatch.
3. **Cross-boundary state propagation:** parameters, return values, exceptions, fields, heap objects, and aliases.
4. **Summaries when code is absent:** library, native, or out-of-scope methods need models with stated coverage.
5. **Change impact evaluation:** updating affected summaries and callers when lower-level modules change.

### Security Example: Data Flowing Across Modules to SQL

Suppose an API receives a user-supplied string:

```java
// api-module: assume "rawUserId" comes from an external request.
class UserApi {
    static void handle(String rawUserId, java.sql.Connection connection)
            throws java.sql.SQLException {
        UserService.find(rawUserId, connection);
    }
}

// service-module
class UserService {
    static void find(String rawUserId, java.sql.Connection connection)
            throws java.sql.SQLException {
        UserRepository.lookup(rawUserId, connection);
    }
}

// persistence-module
class UserRepository {
    static void lookup(String rawUserId, java.sql.Connection connection)
            throws java.sql.SQLException {
        String sql = "SELECT name FROM users WHERE id = '" + rawUserId + "'";
        try (java.sql.Statement statement = connection.createStatement();
             java.sql.ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

Here, the **SQL injection** risk lies in concatenating untrusted input directly into the SQL statement. Analyzing only `api-module` sees the *source* without the *sink*; analyzing only `persistence-module` sees the sink without knowing whether incoming data is trusted.

An **interprocedural, cross-module taint analysis** propagates the "untrusted" label across `handle → UserService.find → UserRepository.lookup` and flags `executeQuery(sql)` when the SQL string carries unconstrained data.

Defensive version using **parameterized queries**:

```java
static void safeLookup(String rawUserId, java.sql.Connection connection)
        throws java.sql.SQLException {
    String sql = "SELECT name FROM users WHERE id = ?";
    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, rawUserId);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

This fix separates data values from SQL syntax in a parameterized query. A security tool needs appropriate **JDBC library models and sanitizer/sink properties**; never blindly assume every function named `escape` is safe.

## 8. Whole-Program Analysis: "Whole" Relative to What Boundary?

**Whole-program analysis** typically starts from a set of **entry points** and analyzes code reachable from them, or scans the full class set belonging to the program under a closed model.

Entry points can include:

- `public static void main(String[] args)` for command-line apps.
- Methods invoked by a web framework (controllers, handlers, callbacks).
- Scheduled jobs, message consumers, listeners, and config-registered entry points.
- Calls entering a library's public API from external code outside the repository.
- Test entry points when verifying test behavior.

Selecting only `main` as an entry point **is insufficient** for many Java applications using frameworks, injection, reflection, schedulers, or plugins. Missing entry points leave runtime paths out of the call graph and cause **false negatives**.

### Closed World vs. Open World

**Closed-world assumption**: treats known classes, entry points, and class-loading mechanisms as complete. Reasonable for tightly controlled packaged deployments.

**Open-world assumption**: permits callers, subclasses, plugins, or library behaviors outside the observed code. Usually more appropriate when analyzing libraries or dynamically extensible systems.

| Assumption | Benefit | Risk if misapplied |
|---|---|---|
| Closed world accurate for deployment | Prunes impossible call targets, improves precision | If runtime has unmodeled plugins/entry points, bugs may be missed |
| Open world conservatively modeled | Does not easily drop unknown callers/implementations | Larger call graph, higher chance of over-warning |

**Whole-program analysis does not mean the entire environment is modeled.** Databases, file systems, networks, native code, other threads, dynamically loaded classes, and external server effects must still be modeled or treated as unknown inputs.

### Even Whole-Program Code May Not Prove Safety

Even with every `.class` file in a build, a tool may still:

- Stop at time/memory limits.
- Use abstractions that drop variable relations.
- Miss exceptional paths or have incomplete concurrency models.
- Lack full support for reflection, JNI, method handles, or dynamic proxies.
- Lack explicit specs for the business properties to check.

Hence "scanning all code" describes **scope** only; it does not automatically guarantee **soundness**, **precision**, or coverage of all bug classes.

## 9. Context Sensitivity and the Caller-Merging Problem

Two callers can pass very different states to the same method:

```java
static int size(String value) {
    return value.length();
}

static int fromTrustedValue() {
    return size("hello");
}

static int fromUnknownValue(String external) {
    return size(external);
}
```

A **context-insensitive** analysis may merge `size`'s input facts from both call sites into MAYBE_NULL. Propagating that back to `fromTrustedValue`, it may warn that `size("hello")` can dereference null even though along that path the value is known non-null.

A **context-sensitive** analysis keeps at least some facts separate per caller/call path:

| Context | Parameter of `size` | Conclusion |
|---|---|---|
| From `fromTrustedValue` | NON_NULL | No NPE due to `value` being `null` |
| From `fromUnknownValue` | MAYBE_NULL | Risk remains if `external == null` |

Ways to organize context sensitivity:

- **Call-site sensitivity:** distinguishes bounded chains of the `k` most recent call sites.
- **Object sensitivity:** distinguishes contexts by receiver object in object-oriented analyses.
- **Value-sensitive summaries / preconditions:** method summary keeps parameter–outcome relations instead of forcing all callers to share one merged state.

None of these options is free. Richer context usually increases analyzed states/methods; recursion and long call chains necessitate context-bounding strategies.

### Do Not Confuse Context-Insensitivity with an Incomplete Call Graph

A tool can resolve both call sites of `size` accurately yet still **merge their states** to save cost. That is an **interprocedural precision** trade-off, not necessarily a call graph construction flaw.

## 10. Recursion, Call Cycles, and Fixed Points

Call graphs can contain cycles:

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

The method calls itself. When computing `factorial`'s method summary, the result of the inner call depends on the summary of the method itself.

This example also illustrates semantic limits: Java `int` can overflow when computing factorials for large enough `n`, so a summary "returns a positive number" is false for all `n > 1`. Moreover, stack depth limits can cause `StackOverflowError` on inputs triggering deep recursion. Summaries must fit **the property being analyzed** without overclaiming.

### Computing Summaries Across Recursive Method Groups

For direct or indirect recursion:

```text
          A()
         /   \
       B()   C()
         \   /
           A()
```

summaries can depend cyclically on each other. Tools typically:

1. Build relevant call relations.
2. Identify **strongly connected components (SCCs)** of the call graph.
3. Solve data-flow equations across methods in each SCC by iterating to a **fixed point**, or applying appropriate widening/summarization.
4. Publish a sufficiently conservative summary for callers outside the SCC.

This is a **cross-method** fixed-point layer complementing the data-flow fixed point **inside each CFG**. Analyzing recursion by infinitely expanding calls cannot serve as a general whole-program strategy.

## 11. Source, Bytecode, Classpath, and Java Metadata

Java analysis can operate on **source code** or **bytecode**:

| Analysis input | Advantages | Issues to check |
|---|---|---|
| **Source code** | AST, type annotations, comments/annotations, source lines ideal for IDE edits | Must resolve dependencies/processors, generated sources, compiler level |
| **`.class`/JAR bytecode** | Analyzes compiled libraries and post-compiler call/jump forms | May lack variable names and source metadata; bytecode transforms source structure |
| **Combined** | Links call paths and source locations from multiple sources | Must ensure sources match exact artifacts and versions |

Facts affecting cross-module analysis include:

- **Classpath/module path**: mismatched JAR versions can change summaries or inheritance hierarchies compared to runtime.
- **Overloading and overriding**: overload selection relies on static types; override selection relies on runtime objects in dynamic calls.
- **Lambdas/method references**: compilers may emit `invokedynamic` and runtime linkage; tools must understand relevant call paths.
- **Reflection / MethodHandles / dynamic proxies**: call targets may be determined at runtime.
- **Annotation processors and generated code**: some code exists only after build stages; scanning ungenerated source misses call paths.
- **Class loaders, service providers, JNI**: components loaded/implemented outside the initial class set need explicit modeling.

Never conclude a method **cannot be called** merely because syntax `someMethod()` does not appear in scanned source. It could be invoked by a framework, passed as a callback, or triggered via reflection.

## 12. Comparing Cost and Precision: Broader Scope Is Not Automatically Better

| Criterion | Partial | Cross-module | Whole-program |
|---|---|---|---|
| **Turnaround** | Usually fast, fits interactive editing | Depends on module count, summaries, and caches | Can consume substantial CPU/memory |
| **Cross-method data paths** | Needs summaries for out-of-scope parts | Tracks across loaded/modeled components | Tracks across configured entry points |
| **False positive risk** | Unknown callees can over-widen states | Drops when summaries and dependencies resolve | Still occurs due to abstractions, call graph, and environment limits |
| **False negative risk** | Misses out-of-scope calls under optimistic assumptions | Can miss unmodeled libraries/dynamic targets | Can miss entry points, plugins, native code, exceptions, etc. |
| **Incremental cost** | Usually small | Requires dependency-graph and summary-cache management | May require updating large affected regions |
| **Best suited for** | IDE, pre-commit, local questions | PR CI, multi-module pipelines, shared libraries | Nightly builds, releases, configured security audits |

**There is no simple rule that "broader scope means fewer false positives."** Adding more call paths can introduce valid hazardous paths or force the abstract domain to join more states, lowering precision under a fixed analysis budget.

### Analysis Budgets Alter Results

A tool may enforce limits on:

- Maximum interprocedural depth.
- Number of distinct contexts/call sites tracked.
- Number of objects or fields tracked in points-to.
- Time and memory per rule, method, or overall scan.
- Level of summarization and path refinement.

When limits are exceeded, tools may **widen to UNKNOWN/TOP**, report only findings within the explored scope, or skip paths under best-effort mode. Read logs and configs to see which limits took effect; **zero warnings does not mean every path was checked**.

## 13. A Pipeline Setup: IDE, PR CI, Deep Analysis

Rather than trying to run the same depth on every keystroke, organize three checking tiers:

### Tier 1 — IDE and Pre-Commit

Prioritize:

- Fast, accurately localized rules: variable usage, resources, local nullness, clear error conditions.
- Precomputed summaries of common APIs and dependent modules.
- Re-analyzing only affected methods/files.
- Clearly signaling when dependencies are incomplete or results are partial.

Goal: rapid feedback so developers fix issues immediately, without promising whole-application path coverage.

### Tier 2 — Cross-Module PR/Build CI

Prioritize:

- Building full source/bytecode for modules involved in the change.
- Resolving dependencies accurately and invalidating stale summaries.
- Analyzing critical flows from APIs into services/repositories.
- Running security or nullness rules across impacted modules.
- Comparing new results against a baseline under the same rules and tool version.

Do not restrict analysis solely to **changed lines**: a change in a shared library can alter warnings in many callers that were not directly edited.

### Tier 3 — Periodic or Pre-Release Deep Analysis

Prioritize:

- Defining entry points and deployment artifact sets.
- Running larger-scale analysis for high-severity bug classes or security data paths.
- Using proper models for frameworks, databases, external libraries, reflection, and generated code.
- Corroborating high-severity warnings with **paths**, **conditions**, and reproduction cases where feasible.

Produce a scope report: which modules were scanned, which libraries had summaries only, which closed/open-world assumptions were used, and which limits caused incomplete analysis.

## 14. How to Triage a Warning Whose Cause Lies Outside the Current Method

Suppose a tool reports:

```text
Finding: POSSIBLE_NULL_DEREFERENCE
Location: GreetingService.greet, normalized.toUpperCase(...)
Path: Gateway.handle -> GreetingService.greet -> TextTools.normalize
Reason: The returned value can be null.
```

This is an **illustrative presentation sample**, not verbatim output from any specific tool.

When evaluating:

1. **Identify scope:** did the tool read `TextTools.normalize`'s body, or rely on a summary/annotation/assumption?
2. **Identify the null source:** can parameter `rawUser` actually be `null` from a real caller? Is there a guard at the call site?
3. **Identify the actual callee:** is it a static call or an interface with multiple implementations?
4. **Trace the flow:** where does the input parameter go, what does the summary return, and are there early `return` or `throw` paths?
5. **Check Java semantics:** type `String` does not exclude `null`; `toUpperCase` on a `null` receiver throws `NullPointerException`.
6. **Look for a counterexample:** `Gateway.handle(null)` is a direct reproducing input in the example.
7. **Verify the contract:** if the API forbids `null`, is validation enforced at the boundary? If `null` is allowed, where should it be handled?
8. **Fix and verify:** add checks, adjust contracts, or change return handling; test both valid and invalid inputs.

### Contract-Dependent Fixes

If the policy is "`null` input corresponds to an anonymous user," use:

```java
class GreetingServiceFixed {
    static String greet(String user) {
        String normalized = TextTools.normalize(user);
        if (normalized == null) {
            return "GUEST";
        }
        return normalized.toUpperCase(java.util.Locale.ROOT);
    }
}
```

If the policy is "callers must never pass `null`," use `Objects.requireNonNull(user, "user")` to check the precondition explicitly. That **still throws an intentional exception** on violation; it is not equivalent to the fallback value above.

## 15. Common Mistakes When Comparing Scopes

| Misleading claim | Why it is wrong | Correct understanding |
|---|---|---|
| "Scanning all files means interprocedural." | Rules might not follow any calls. | State/summaries must be propagated across calls. |
| "Scanning one module cannot be interprocedural." | Many methods live in one module; summaries can cover external modules. | Scope and linkage level are two separate axes. |
| "Whole-program means no more false positives." | Abstractions, unknown inputs, call graphs, and path merging can still over-approximate. | Full scope does not guarantee sufficient precision. |
| "Having all source/JARs reveals every caller." | Frameworks, reflection, plugins, and public APIs create external calls. | Appropriate entry-point and open-world assumptions are required. |
| "Return type `String` means definitely non-null." | Java references can be `null`. | Summaries, contracts, or null checks are needed. |
| "One safe implementation makes every call safe." | Dynamic dispatch can pick another implementation. | Possible runtime object types must be considered. |
| "No new warnings in a PR means the whole app is safe." | Differential analysis may skip unexamined dependencies/callers. | State scope, limits, and baselines clearly. |
| "Missing library body means the call has no effect." | The call can mutate heap, throw exceptions, or return untrusted data. | Use conservative effect models and trusted summaries. |

## 16. Self-Check Exercises

The following exercises use the Java examples from this lesson. Answer based on **the scope, call paths, and information the tool actually has**, rather than guessing from class names.

### Exercise A — One Module, Still Interprocedural

Inside one module, `A.run()` calls `B.parse()`, and `B.parse()` calls `C.check()`. A tool tracks input from `A` through `B` to `C`. Is this interprocedural analysis? Is it necessarily cross-module analysis?

### Exercise B — Missing Callee Body

`GreetingService.greet` calls `TextTools.normalize` from an external JAR, yet the analysis lacks the JAR's code or summary. Can we conclude `normalized != null` solely from the `String` return signature?

### Exercise C — Conditional Summary

Given `normalize(null)=null` and `normalize(nonNull)` returns non-null. The caller checked `raw != null` before calling. Should an analyzer that tracks guards and summaries warn of an NPE due to that call returning `null`?

### Exercise D — Dynamic Call Target

`ReportService.render` takes parameter `Cleaner cleaner`. When `raw == null`, when can `toUpperCase` throw `NullPointerException` across the two written implementations?

### Exercise E — Cross-Module Taint Analysis

Input `rawUserId` comes from an HTTP request, passes from API through service to `Statement.executeQuery` with directly concatenated SQL. If scanning only `api-module`, what does the tool see and what is missing?

### Exercise F — Meaning of "Whole Program"

A tool scans all application JARs, yet does not know the framework invokes controllers via annotations and reflection. Can it claim to cover every runtime entry point?

### Exercise G — Two Callers of One Function

`size("hello")` and `size(external)` invoke the same method, where `external` may be null. Where might a context-insensitive analysis emit an unnecessary warning? How can it be improved?

### Exercise H — Recursion

Methods `A` and `B` call each other mutually. Why should a tool not expand calls one by one forever? Which technique builds summaries for this method group?

### Exercise I — Incremental CI

A small edit in `TextTools.normalize` causes a `null` result in a case that previously always returned non-null. Why might CI inspecting only modified lines of `TextTools` miss a hazard in `GreetingService.greet`?

### Exercise J — Evaluating Scope and Conclusions

A whole-program tool applies a closed-world assumption to a system with dynamically loaded plugins. The report shows zero warnings. Can we conclude the program is safe for every plugin implementation?

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | **Yes**, because it tracks data across calls. **Not necessarily** cross-module: all three methods can reside in the same module. |
| **B** | **No**. The `String` signature does not rule out `null`; a body, summary, contract, or evidenced assumption is required. |
| **C** | With an accurate summary and modeled guard, the result on this path is **NON_NULL**; an NPE warning based solely on a null return value is **unfounded**. |
| **D** | With `IdentityCleaner` and `raw == null`, `clean` returns null so dereferencing throws NPE. `SafeCleaner` returns `""`, so there is no null-receiver NPE there. |
| **E** | Sees the untrusted data source and call into service; misses the SQL sink and string concatenation in the repository without summaries. |
| **F** | **No**. Missing framework/reflective entry points can omit call graph paths. |
| **G** | May over-warn on `size("hello")` by merging states with the caller passing `external`. Increasing context sensitivity or using parameter-relational summaries separates the conclusions. |
| **H** | Infinite expansion never terminates. Use call graph **SCCs** and solve summaries iteratively to a fixed point, optionally with widening and context bounds. |
| **I** | `normalize`'s postcondition/summary changed; caller `greet` can now dereference a newly possible null return without any line in `greet` changing. Incremental CI must **invalidate summaries** and re-analyze dependents. |
| **J** | **No**. If runtime plugins lie outside the closed class set, the closed-world assumption fails; the analysis can miss buggy implementations. |

## 17. Checklist and Summary

When a report says it ran "interprocedural analysis," ask:

1. **Which code scope was actually loaded?** One method, a module, an artifact group, or the full deployed program?
2. **Was data propagated across calls?** Are parameters, results, exceptions, heap, aliases, and side effects modeled?
3. **How are callees without code handled?** Unknown, evidenced summaries, or overly optimistic assumptions?
4. **Does the call graph include dynamic calls?** Interfaces, overrides, reflection, callbacks, plugins, native code?
5. **Do entry points and closed/open world match runtime?** Are frameworks and callers outside the repository considered?
6. **Are input–output relations and calling contexts preserved?** A method safe for one caller is not necessarily safe for another.
7. **Do source and bytecode match in version?** Are dependencies, generated code, and build artifacts resolved properly?
8. **How do time/memory limits affect results?** Did the tool skip or widen regions exceeding the budget?
9. **Do warnings have credible paths and counterexamples?** State clearly for which scope conclusions are proved and what remains unknown.
10. **Does the IDE/CI workflow match cost and goals?** Fast feedback for local bugs, cross-module analysis for changes, and deep analysis for critical paths.

**Takeaway:** **partial analysis** refers to limiting the code under inspection; **cross-module analysis** extends or composes facts across dependent units; **whole-program analysis** uses a codebase and entry-point set treated as covering the entire application under a defined model. All three can perform **interprocedural analysis** if they track calls and summaries. Warning trustworthiness depends not only on scope, but also on **boundary assumptions, call graphs, library models, Java semantics, analysis precision, and path verifiability**.
