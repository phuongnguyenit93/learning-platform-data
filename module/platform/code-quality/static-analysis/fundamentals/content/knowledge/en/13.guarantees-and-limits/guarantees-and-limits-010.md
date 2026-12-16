# Reading and Interpreting Tool-Published Guarantee Scopes Accurately

> **Context:** This lesson belongs to the **Guarantees and Limits** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explores static analysis principles for Java source code and bytecode through CFGs, data flow, abstract interpretation, and bug/security risk detection; while building skills in reading warnings, verifying false positives, and integrating tools into IDEs, builds, and CI. This lesson focuses on **accurately reading what tool documentation actually commits to**, rather than over-interpreting terms like *sound*, *complete*, *zero false positives*, *supported*, or *scan passed*.

**Guiding question:** If a static analysis report says “no warnings,” what are we permitted to conclude — and **not** permitted to conclude?

## 1. Learning Objectives

After this lesson, you can:

1. Break a guarantee statement down into **checked property**, **code scope**, **program semantics**, **input assumptions**, **library/environment models**, and **operational conditions**.
2. Distinguish usages of **soundness**, **completeness**, **precision**, **coverage**, **false positives**, and **false negatives**; never infer commitments from an algorithm's name alone.
3. Understand relationships among **concrete behavior sets**, **conservative approximations**, **possible warnings**, **defect evidence**, and **safety proofs**.
4. Recognize when conclusions cease to apply due to **reflection, native code, dynamic dispatch, dependencies, concurrency, Java overflow, exceptions, configurations, or timeouts**.
5. Read IDE/build/CI messages without equating **build pass**, **quality gate pass**, **zero new issues**, and **program proven safe**.
6. Rewrite under-qualified assertions into accurate, verifiable statements.
7. Propose a checklist for auditing tool documentation and results before using them as release criteria.

## 2. A “Guarantee” Is Never a Blanket Statement

Documentation might say:

> “This analysis is sound for the supported subset of the language.”

This sentence does **not** mean everything the tool runs over is proven right. First, clarify:

- **Which analysis?** Checking `null` dereferences, integer overflow, taint flows, array accesses, or resource lifecycles?
- **Which language subset?** Java source, bytecode, a specific JDK version, supported opcodes or constructs?
- **Under which model?** Single-threaded, *closed world*, summarized libraries, no reflection, or no native calls?
- **Which outcome?** A warning, lack of warning, a counterexample input model, or a certificate proving a property?
- **When does the guarantee remain valid?** Analysis completed, or timed out, unresolved calls, skipped modules, suppressions, or tool errors?

A disciplined way to read is to construct a **guarantee scope profile** before drawing conclusions.

### 2.1. Six Components of a Meaningful Claim

| Component | Question to Answer | Example Values to Record |
|---|---|---|
| **Property** | Which defect/invariant class? | No integer division by 0 at a set of locations |
| **Analysis scope** | Which files, classes, methods, modules, and dependencies? | Bytecode in module A and resolved dependencies |
| **Semantics** | Which Java behaviors are modeled? | 32-bit `int`, short-circuiting, exceptions, heap |
| **Assumptions** | Which input/environment conditions are taken as true? | External functions obey declared summaries |
| **Algorithm/guarantee** | What does a warning or silence mean logically? | No warnings ⇒ no error states in the model |
| **Operational limits** | What happens when data is missing or budget expires? | Returns `unknown`, skips rule, or reports incomplete |

If any of these six groups is missing, “the tool guarantees zero defects” is almost always **overstated**.

### 2.2. Per-Rule Guarantees Differ from Whole-Tool Guarantees

A code analysis product may simultaneously run:

- Structural/syntax checks;
- Bytecode bug-pattern detectors;
- Flow-sensitive nullability analysis;
- Interprocedural and path-sensitive analysis;
- Source-to-sink taint analysis;
- Heuristics emitting probabilistic or confidence-scored warnings.

There is no reason to assume **all rules share the same level of soundness or completeness**. A guarantee statement intended for one rule group does not automatically apply to another.

**Principle:** Record **rule name, rule version, supported scope, and result meaning**; a tool's commercial name is not enough.

## 3. From Concrete Behaviors to Abstract States

A single Java run has one input and one sequence of states. Static analysis tries to reason about **many or all** execution paths within the chosen scope without running every input.

At location `p`, let:

- `Reach(p)`: set of concrete states **reachable** at `p` under defined semantics and assumptions.
- `A(p)`: abstract state computed by the tool.
- `γ(A(p))`: set of concrete states represented by `A(p)`.
- `Bad(p)`: set of states violating the safety property at `p`.

For a **sound over-approximation** analysis, we want:

\[
Reach(p) \subseteq \gamma(A(p))
\]

This is a guarantee about **approximation direction**: every real state is represented, though the model may include additional infeasible states.

### 3.1. When No Error States Exist in the Approximation

If:

\[
\gamma(A(p)) \cap Bad(p) = \varnothing
\]

then because `Reach(p)` is a subset of `γ(A(p))`:

\[
Reach(p) \cap Bad(p) = \varnothing
\]

We have grounds to conclude **the safety property holds at `p` in the examined model and assumptions**.

This is when “no potential error detected” can become a **conditional safety proof**, provided the tool genuinely delivers a sound over-approximation, ran to completion, and handled undetermined cases properly.

### 3.2. When the Approximation Contains Error States

If:

\[
\gamma(A(p)) \cap Bad(p) \ne \varnothing
\]

we only know the analysis **failed to rule out** the error. This intersection may consist of states **unreachable in reality**. Hence a *possible error* warning is not yet proof that the program definitely has a buggy path.

One must **trace path conditions**, run more precise analysis, or find a valid reproducible input.

### 3.3. Reasoning Flowchart

```mermaid
flowchart TD
    A["Analyzer builds abstract state A(p)"] --> B{"Model covers all real states under assumptions?"}
    B -->|"Unclear / no"| C["Must not infer absolute safety guarantee"]
    B -->|"Yes"| D{"gamma(A(p)) intersects Bad(p)?"}
    D -->|"No"| E["Can prove safety for examined property and scope"]
    D -->|"Yes"| F["Only know error not ruled out"]
    F --> G{"Feasible witness under Java semantics?"}
    G -->|"Yes"| H["Defect with reproducible evidence"]
    G -->|"No / unclear"| I["False positive or insufficient information"]
```

**Caution:** “False positive” is a conclusion only to be drawn with grounds **ruling out feasibility** of the error scenario. If no witness has been found yet, the proper status is **unverified**, not false positive.

## 4. Soundness: Must Ask “Sound in Which Sense?”

In research and tool documentation, *soundness* is used for several distinct goals. One cannot read that single word and immediately guess its logical meaning.

### 4.1. Soundness of Coverage-Oriented Analysis

In abstract interpretation, *sound* usually means: **never omitting concrete behaviors within the defined model** when constructing the approximation.

```text
Concrete behaviors  ⊆  Behaviors permitted by abstract model
```

Typical consequences:

- Any real dangerous state must lie within the approximation at the corresponding location.
- If no dangerous state lies in the approximation, the property can be concluded safe.
- The model may add spurious paths → **false positives** can occur when warning of “possible errors.”

This is not a guarantee that **every warning is a real bug**.

### 4.2. Soundness of Defect-Detection Evidence

In some bug-finding or verification literature, authors may call a detector *sound* if **every report asserting a bug has valid evidence**, i.e., it never asserts a bug exists when the path is infeasible.

This is a **different** guarantee direction: the set of verified witnesses genuinely lies inside feasible behaviors.

If authors say “sound bug finder,” read their **formal definition** instead of immediately assuming the Section 3 over-approximation relation.

### 4.3. Ask for Phrasing with Quantifiers

These two statements differ sharply:

**Safety-style guarantee:**

> For all concrete states reachable in the model, if the analyzer asserts safety then that state does not violate the property.

**Bug-reporting guarantee:**

> For every alarm asserting a defect exists, there exists at least one feasible execution path violating the property.

A product may satisfy one of the two, both in a narrow scope, or commit to neither across its full ruleset. **Algorithm names cannot substitute for concrete commitments.**

## 5. Completeness Also Needs Defining Before Use

*Completeness* is sometimes understood as “finding all bugs of the target class,” sometimes related to proving a class of propositions, and sometimes loosely used to mean “feature-complete.”

### 5.1. For Bug Finders, Separate Two Criteria

Given a set of true bugs defined by **criteria and scope**:

- **Missing no bugs**: every true bug in the target class is detected — often stated as *no false negatives* or **recall = 100%** on a ground-truth set.
- **No false alarms**: every alarm genuinely corresponds to a bug — often stated as *no false positives* or **precision = 100%** on a ground-truth set.

The two criteria are not synonymous.

A tool might flag every integer division with a variable denominator and thus miss few divide-by-0 bugs, while generating many extra alarms. A tool reporting only with a solid witness may emit fewer false alarms while missing unfound paths.

### 5.2. Completeness Cannot Be Inferred from One Test Suite Alone

Suppose a tool finds 45/50 labeled bugs in a benchmark. That tells us only that it detected **90% of bugs in that specific benchmark**, with the tested version/config/time limit. It does not prove it will find 90% of all production bugs.

To judge, ask:

- How were the 50 bugs selected?
- Which real-world scenarios are absent from the benchmark?
- Were there false positives on clean code?
- Do annotation usage, libraries, classpath, and Java versions match the project?
- Do enabled rules match the rules being evaluated?

**“Coverage” in reports is not necessarily the quantity of checked program behaviors**: it might be test line coverage, scanned file ratio, executed rule ratio, or resolved dependency percentage. Always ask for the unit.

## 6. Java Example: False Positive Even When Conservative Analysis Is Sound

```java
static int divideByOneOrMinusOne(boolean positive) {
    int divisor;

    if (positive) {
        divisor = 1;
    } else {
        divisor = -1;
    }

    return 10 / divisor;
}
```

At the division:

```text
Actual value set: {-1, 1}
Absent value: 0
```

An analysis using the **interval domain** may join the two branches:

```text
[1,1] ⊔ [-1,-1] = [-1,1]
```

This interval contains `0`. If a rule reports “possible division by zero,” the tool can emit a warning even though **no boolean input** leads to division by 0.

This is a **false positive** under the concrete semantics of the example, yet not proof that interval approximation violated conservative coverage. On the contrary, `[-1,1]` completely covers `{-1,1}`.

### 6.1. Reading the Warning at the Right Strength

Reasonable statement:

> Interval analysis could not prove the denominator is non-zero at this point.

Unsupported statement:

> The code definitely divides by 0 and will throw `ArithmeticException`.

Asserting a real bug requires an execution path or additional evidence.

### 6.2. Changing the Domain Can Reduce Warnings

An analysis retaining discrete value sets:

```text
divisor ∈ {-1,1}
```

or property:

```text
divisor is DefinitelyNonZero
```

can prove safety. **Different warning counts do not automatically prove one tool wrong:** models represent different kinds of information.

## 7. Java Example: A Conditional “No Bugs” Result

```java
static int safeDivision(int divisor) {
    if (divisor == 0) {
        throw new IllegalArgumentException("divisor must not be zero");
    }

    return 100 / divisor;
}
```

At expression `100 / divisor`, every **genuinely reachable** path has `divisor != 0`. A sufficiently path-sensitive analyzer can prove no `ArithmeticException` occurs **due to integer division by 0 on that line**.

Yet the conclusion is not:

> The method never throws an exception.

With `divisor == 0`, the method **intentionally throws `IllegalArgumentException`**. If the checked property is “no exception escapes the method,” the method fails it. If the property is “no division by 0,” it satisfies it.

### 7.1. Property-Specific: Guarantees Always Attach to a Defect Class

| Property | Conclusion for `safeDivision` |
|---|---|
| Does not perform integer division by 0 | Provably true |
| Never throws any exception | False: input 0 triggers `IllegalArgumentException` |
| Always returns an integer | False: input 0 has no normal return |
| No division overflow | With `100 / divisor` and `divisor != 0`, no `Integer.MIN_VALUE / -1` overflow; yet that depends on the specific numerator `100` |
| Has an API contract matching business needs | Cannot be inferred from static analysis alone; needs product requirements |

Same source code, yet each rule asks **different questions**. Misreading the property leads to misinterpreting results, even when the solver and model are completely accurate.

## 8. Java Semantics Are Part of the Guarantee Scope

A soundness claim only has meaning when knowing which language semantics the tool models accurately. Java is not unbounded integer arithmetic, and statements do not have only normal completion paths.

### 8.1. `int` Overflow

```java
static boolean wrapped(int value) {
    return value + 1 < value;
}
```

In mathematical integer algebra, `N+1<N` cannot hold. Yet Java `int` uses 32-bit signed integers:

```java
wrapped(Integer.MAX_VALUE); // true
```

Because `Integer.MAX_VALUE + 1` overflows to `Integer.MIN_VALUE`. If an analyzer uses mathematical integers and **does not model overflow or restrict inputs**, concluding “the true branch cannot occur” is **wrong under Java semantics**.

**Ask in documentation:** to what extent are bit-vectors, arithmetic overflow, casts, shifts, division, `long`, floating point, and NaN handled?

### 8.2. Short-Circuiting and Evaluation Order

```java
static boolean isLong(String text) {
    return text != null && text.length() > 5;
}
```

In Java, `text.length()` is evaluated only when `text != null`. There is no null dereference in this expression.

Conversely:

```java
static boolean wrongOrder(String text) {
    return text.length() > 5 && text != null;
}
```

With `text = null`, the method throws `NullPointerException` before reaching the later check. A model ignoring **evaluation order and short-circuiting** can draw wrong null-safety conclusions.

### 8.3. Exceptions Are Real Control Edges

```java
static int parseOrDefault(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException error) {
        return 0;
    }
}
```

The parse-failure path does not return a normal `int` from `parseInt`; it transfers control to `catch`. If an analyzer considers only normal returns and documentation does not commit to exception modeling, do not infer guarantees over **all execution paths**.

Similarly, `finally` and `try-with-resources` can execute cleanup, mutate the heap, or throw other exceptions. For resource-leak rules, modeling this part is essential.

### 8.4. `null`, Heap, and Arrays

```java
static int firstLength(String[] values) {
    if (values == null || values.length == 0) {
        return 0;
    }
    return values[0].length();
}
```

The guard ensures the array is non-`null` and index 0 is valid on the path to `length()`. Yet **element `values[0]` can still be `null`**:

```java
firstLength(new String[] { null }); // NullPointerException
```

A claim of “array bounds safety” does not imply “every reference element is non-null.” Read the **exact property**, element model, and caller conditions.

## 9. Library and Dependency Models: Where Limits Frequently Arise

Not all behavior in a Java application lives in project source code. Analyzers must handle:

- JDK/JVM APIs;
- Third-party libraries;
- Bytecode-only dependencies;
- Frameworks instantiating and invoking objects;
- Native methods;
- Remote services and environment data.

An external method may be **analyzed from bytecode**, replaced by a **summary**, treated as an unknown value, or skipped. Each choice carries a different meaning.

### 9.1. Example: Unmodeled Library Return

```java
static int lengthFromProvider(NameProvider provider) {
    String name = provider.readName();
    return name.length();
}

interface NameProvider {
    String readName();
}
```

If `provider` is `null`, calling `readName()` throws NPE. If `provider` is non-null, the return may be `null` depending on implementation.

If the analyzer does not know which `NameProvider` implementations can be invoked, a conservative option for nullability is:

```text
provider may be null
provider.readName() may return null
```

Then it may warn. If the tool defaults to “unknown call returns non-null” without documentation guaranteeing that assumption, **silence can be unsafe**.

### 9.2. A Summary Is a Conditional Assumption

Example user-supplied summary:

```text
NameProvider.readName:
  normal return != null
```

If all runtime implementations genuinely obey it, the summary can help prove the return safe. Yet if an implementation returns `null`, analysis guarantees built on the summary **do not apply to that implementation**.

This is the difference between:

- **A tool proving invariants from code**;
- **A tool trusting contracts/annotations supplied by users or libraries**.

Both can be useful, yet documentation must state **which assumptions are taken as axioms**.

### 9.3. Annotations Are Not Default Runtime Checks

Annotations like `@NonNull` or `@NotNull` can express contracts for analyzers/frameworks; exact effects depend on the annotation and tool.

Syntactic illustration:

```java
// Suppose @NonNull is an annotation supported by the tool.
@NonNull
String readName();
```

If the annotation is read purely as a **premise**, it does not automatically insert a runtime throw when an implementation returns `null`. Never interpret “no warnings after adding annotations” as having automatic runtime enforcement.

In real systems, read documentation for the **exact annotation, framework, compiler, and analyzer**.

## 10. Open-World vs. Closed-World Assumptions

Many interprocedural algorithms must determine **which methods can be invoked** at each call site. In Java, interfaces, inheritance, dependency injection, reflection, and dynamic class loading make this non-trivial.

### 10.1. Dynamic Dispatch Example

```java
interface Formatter {
    String format(String input);
}

final class SafeFormatter implements Formatter {
    @Override
    public String format(String input) {
        return input == null ? "" : input.trim();
    }
}

final class NullFormatter implements Formatter {
    @Override
    public String format(String input) {
        return null;
    }
}

static int formattedLength(Formatter formatter, String input) {
    return formatter.format(input).length();
}
```

If callers can pass `NullFormatter`, a real NPE path exists. If the program can only pass a non-null `SafeFormatter` at that call site, retaining `NullFormatter` in the call graph can cause a false positive.

One must also consider `formatter == null`: then NPE occurs **right at the `formatter.format(...)` call**.

### 10.2. “Closed World” Is a Strong Assumption

**Closed-world analysis** assumes the known set of classes/methods suffices for the program under consideration. If production has new plugins, dynamically loaded classes, or framework objects outside the analyzed set, some conclusions can become invalid.

**Open-world analysis** tries to remain conservative toward unknown implementations, yet can emit many extra warnings.

Question to find in documentation:

> Does the analysis assume every class/implementation loadable at runtime is known? If unknown, how does the tool represent those call targets?

Do not assume “scanned the whole repository” equals “covered every class that can execute.”

## 11. Reflection, Native Code, and External Environments

The following factors often establish explicit boundaries to look for in documentation:

| Technique/Environment | Why Hard to Analyze | Question to Ask |
|---|---|---|
| **Reflection** | Class/method/field may be chosen via runtime strings | Which reflection patterns does the tool resolve? |
| **Dynamic class loading** | Target code may not exist at scan time | Is a closed-world assumption made? |
| **JNI/native code** | Behavior outside Java bytecode | Modeled or treated as unknown effects? |
| **Dependency injection** | Interface targets decided by config/framework | Does call graph read config and bean lifecycle? |
| **Dynamic proxies/bytecode generation** | Code generated at runtime | Are proxies/agents/transformers supported? |
| **Database/network/file system** | External state can change | What input/error/side-effect models exist? |
| **Concurrency** | Interleavings across threads, data races, happens-before | Single-threaded assumption or Java Memory Model support? |
| **Serialization/deserialization** | Object graphs reconstructed from external data | Real object state and class hierarchy modeled? |

When one of these falls outside scope, an accurate conclusion must be conditioned: **“Within the tool's model and supported code…”**, not **“In all production runs…”**.

### 11.1. Reflection Example Making Call Graphs Hard to Determine

```java
static Object create(String className) throws ReflectiveOperationException {
    Class<?> type = Class.forName(className);
    return type.getDeclaredConstructor().newInstance();
}
```

If `className` comes from runtime config, the set of instantiable classes cannot necessarily be deduced accurately from a regular call-based graph. An analyzer may support certain reflection patterns when string constants are known, yet one cannot assume all cases are resolved.

### 11.2. Multi-Threading: “Correct on Each Sequential Path” Is Insufficient

```java
final class SharedState {
    static String current = "ready";

    static int readLength() {
        return current.length();
    }

    static void clear() {
        current = null;
    }
}
```

In an unsynchronized multi-threaded program, one thread can call `clear()` while another calls `readLength()`. An analysis assuming sequential threads or immutable static state may miss these interactions.

**Concurrency models need explicit scope.** One cannot use a proof under single-threaded assumptions to conclude across all production interleavings. `volatile` also does not automatically make all object invariants safe; Java Memory Model guarantees and atomic operations must be understood.

## 12. Budget Limits: Timeouts, Depth Limits, Incomplete Results

Running an algorithm “for a really long time” does not suffice to prove every property on every program. General program analysis must handle loops, recursion, heaps, and many branches; there are problems that cannot be completely decided by an always-halting algorithm for all programs.

Therefore, practical tools set **budgets**:

- Maximum analysis time;
- Memory;
- Number of symbolic execution paths;
- Call or loop depth;
- Number of targets in call graph;
- Number of fixpoint updates;
- Solver time budget;
- Library/dependency analysis limits.

### 12.1. Three States to Keep Separate

```text
PROVED_SAFE        : property proven under model
ISSUE_FOUND        : warning/bug candidate or witness present
UNKNOWN/INCOMPLETE : insufficient grounds; paths skipped or analysis unfinished
```

These are **conceptual** labels, not a mandatory format of any product.

If a timeout occurs and the tool returns **“unknown,”** never convert it into “safe.” If the tool conservatively emits a warning when lacking info, that warning is not yet a proven bug.

If a product **lacks clear labels for unknown**, users must check logs, exit codes, scanned file counts, unresolved warnings, and documentation clauses.

### 12.2. “Not Found Within Budget” Differs from “Proven Non-Existent”

With a symbolic executor exploring at most 10 loop iterations, a bug occurring on iteration 11 may go unfound. A valid result is:

> No witness found along explored paths under current limits.

One cannot conclude:

> No bugs at any iteration count.

**If documentation claims full coverage guarantees**, read how these limits are handled: does the tool refuse to emit a safety conclusion, add conservative approximations, or simply skip?

## 13. Statements Easily Misunderstood

The table below uses **simulated statements** to practice reading documentation. Do not attribute them to specific products.

| Hypothetical Claim | Must Not Be Inferred | More Accurate Reading |
|---|---|---|
| “No false positives for supported checks” | Every warning of every rule is true | Only rules defined as *supported checks*, under published bug criteria/assumptions |
| “Sound data-flow analysis” | The tool emits zero false alarms | Must determine coverage-direction soundness, domain/flow scope, and semantics |
| “Complete analysis of all methods” | Finds all bugs in all methods | May mean only all methods in an explored set; says nothing about precision/recall |
| “No issues found” | Software has zero bugs | No issues reported under current rules, scope, config, version, and budget |
| “All files scanned” | All runtime behaviors modeled | File coverage does not equal behavioral coverage |
| “High confidence warning” | Buggy path proven | Confidence may be heuristic/scored; needs trace/witness |
| “False-positive-free benchmark” | Zero false positives in production | Only a result on the benchmark under stated measurement conditions |
| “Build passed” | Software proven safe | Only indicates executed steps and configured gate did not fail the build |
| “Supports Java 21” | All Java 21 features analyzed soundly | Must inspect syntax/bytecode/language feature list and exceptions |
| “Interprocedural” | Tracks all calls and libraries | Must check context depth, call graph, summaries, reflection, libraries |
| “Path-sensitive” | Explores all feasible paths | Must know path bounds, merging, solver timeouts, and unsupported paths |
| “Incremental analysis” | Results identical to full scan in all cases | Must read cache/dependency invalidation and update scope |

A statement can be completely accurate in the author's engineering intent while being **over-extended in scope** by readers.

## 14. Hypothetical Documentation Reading Exercise: Interpreting Condition by Condition

Suppose the documentation of a fictional tool **Verifier-X** states:

> **Hypothetical example for learning, not a claim of a real product.** “For rule `JAVA-DIV0`, when all reachable methods and standard library summaries are available, and the analysis completes without timeout, a `SAFE` result guarantees no integer division by zero on normal and exceptional control-flow paths in the supported single-threaded Java subset. Reflection and native calls are not modeled; results involving them are `UNKNOWN`. A `POSSIBLE_ERROR` may include infeasible paths.”

### 14.1. Extracting Scope

| Component | Content in Hypothetical Claim |
|---|---|
| Rule | `JAVA-DIV0` |
| Property | No integer division by 0 |
| Program | Supported single-threaded Java subset |
| Call graph/summaries | All reachable methods and library summaries available |
| Operational condition | Analysis completes without timeout |
| Exceptions | Both normal and exceptional paths considered |
| Reflection/native | Unmodeled; affected cases return `UNKNOWN` |
| `SAFE` result | Guarantees no integer division by 0 **within the scope above** |
| `POSSIBLE_ERROR` result | May include infeasible paths, needs verification |

What is **not** in the claim:

- No `NullPointerException`;
- No SQL injection;
- No data races;
- No business bugs;
- No bugs when classes load dynamically outside the model;
- Every `POSSIBLE_ERROR` warning is a real bug;
- Every build of every module was analyzed.

### 14.2. Rewriting into a Conclusion Usable in a Report

**Permitted conclusion:**

> For rule `JAVA-DIV0` and the supplied code/libraries, if the program lies within the supported single-threaded Java subset, has no relevant reflection/native calls, and the analyzer finishes with `SAFE`, the tool commits to zero integer division by 0 along modeled control paths.

**Overly broad conclusion:**

> Ran Verifier-X and got `SAFE`, so the Java application has no vulnerabilities or runtime errors.

### 14.3. If a Precondition Fails

Suppose a library method summary is missing, or a relevant native call path exists. Under the hypothetical claim, the result must be classified `UNKNOWN` for that dependency; the `SAFE` commitment cannot be retained.

If an automated report still shows “0 issues,” distinguish **zero issues** from **unknowns not surfaced as issues**. That case must be verified via detailed logs/outputs.

## 15. Analyzing a Warning: Alarm Message and Evidence Differ

A report may contain:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Location: UserService.java:47
State: userName = MaybeNull
Trace: input -> parser -> helper -> userName.length()
Confidence: Medium
```

This is purely an **illustrative** format.

### 15.1. Three Conclusion Layers

1. **Model detects possibility:** `userName` may be `null` under approximation.
2. **Suggested path:** trace indicates values can flow from source to sink, yet the path may be infeasible if the tool merged conditions.
3. **Reproducible evidence:** a valid input and concrete environment state causing `userName.length()` to actually throw NPE.

Do not equate these three layers.

### 15.2. Example of a False-Alarm Path

```java
static int safeLength(boolean present) {
    String value = null;

    if (present) {
        value = "ok";
    }

    if (present) {
        return value.length();
    }

    return 0;
}
```

A path-insensitive analyzer may join `value ∈ {null, non-null}` after the first `if` and warn of NPE at `length()`. However, reaching `length()` requires `present == true`, when `value == "ok"`.

Here we can supply a **path invariant** ruling out the error state:

```text
present == true ⇒ value != null
```

Therefore the warning is a false positive in this snippet.

### 15.3. Example of a Real Warning

```java
static int unsafeLength(boolean present) {
    String value = null;

    if (present) {
        value = "ok";
    }

    return value.length();
}
```

With `present == false`, `value` remains `null` and `length()` throws NPE. This is a **concrete witness**. Never suppress it simply because another tool did not warn.

## 16. “Zero False Positives”: How Many Conditions Does This Claim Need?

Suppose documentation claims “zero false positives.” To interpret fairly, find:

1. **Definition of a true issue:** Runtime error, coding standard violation, exploitability, or team policy violation?
2. **Applied rules:** Some rules inherently define syntactic violations; others search for behavioral possibilities.
3. **Application scope:** Which Java constructs, which modules, which libraries?
4. **What counts as a positive:** Reporting “possible,” “likely,” “confirmed,” or only reporting with a witness?
5. **Are there unknowns:** When unable to prove, does the tool stay silent or report undetermined status?
6. **How was it verified:** Theoretical proof in a model, benchmark testing, or manual audit?
7. **Are there published exceptions:** Inline suppressions, custom annotations, unsupported patterns, generated code, concurrency?
8. **Which version:** Does the guarantee depend on engine/rule release?

A syntactic rule like “variable names must match a pattern” can **accurately** detect violations of a formally defined standard, yet that does not mean it detects runtime bugs. The meaning of “false positive” shifts with **labeling criteria**.

### 16.1. Same Warning Can Be Rule-Accurate Yet Wrong for Business Needs

Suppose a rule requires every public method to have JavaDoc. A public method lacking JavaDoc is a **true rule violation** if configured that way. Yet if the team does not care about JavaDoc on that API, they might consider the warning unhelpful.

This is a **policy mismatch**, not necessarily an algorithmic false positive. Distinguish:

- *Technical false positive*: tool reports a violation yet the violation condition does not occur by definition.
- *Policy mismatch*: violation condition holds yet the rule does not fit project context.
- *Accepted risk*: issue may be real yet the team knowingly accepts risk with rationale and expiration.

The three categories require different handling.

## 17. “No False Negatives” Is Also Not an Unconditional Guarantee

A tool may say “detects all instances of pattern X.” Verify:

- Is pattern X defined syntactically or semantically?
- Does it cover all supported CFG paths and bytecode?
- Does it account for aliasing/heap, exceptions, reflection, and concurrency?
- If analysis exhausts budget, does the tool record `incomplete`?
- Are suppressed or rule-disabled cases counted?

For instance, “misses no null dereferences” is an extraordinarily strong claim if read as **all Java programs, all inputs, all heaps, all threads**. A tighter conclusion restricts to a Java subset, resolved methods, and assumptions on objects/annotations.

### 17.1. Why Is Finding Every Real Bug Hard?

Programs have loops, recursion, environment interactions, and unbounded behavior. There exist general program properties for which no always-halting algorithm can decide accurately for every case.

Consequently, in practice tools choose a trade-off:

- May analyze conservatively and accept extra alarms;
- May prioritize exact witnesses and accept not finding every path;
- May restrict language/input scope;
- May yield `unknown` results;
- May apply heuristics to maintain performance.

This is why **every absolute claim must be read with its conditions**.

## 18. SAST, SCA, Linters, Compilers, and Tests Do Not Share the Same Goal

When a team says “we ran quality and security checks,” they may be grouping tools with different scopes.

| Tool / Check Type | Primary Question | What Cannot Be Automatically Inferred |
|---|---|---|
| **Compiler (`javac`)** | Is code valid per Java compilation rules? | No NPEs, SQL injection, or business bugs |
| **Linter/style rules** | Are structure, style, or conventions violated? | Every warning is a runtime bug |
| **Static bug checker** | Are error patterns or risky states of supported rules present? | Every safety property proven |
| **SAST/data-flow/taint** | Can untrusted data reach which sinks? | Every reported flow is exploitable |
| **SCA/dependency scan** | Do dependencies match advisories/version policies? | Application code is bug-free or dependencies are definitely exploited |
| **Unit/integration tests** | How does the program behave on executed cases? | All untested inputs are safe |
| **Runtime instrumentation** | What behaviors occurred or were caught at runtime? | All unexecuted paths were checked |

These checks **complement** each other. An SCA tool's claim on advisory lists does not become an SAST guarantee on taint paths; compiler acceptance of source does not prove absence of runtime exceptions.

### 18.1. A Vulnerability Requires More Evidence Than One Taint Trace

```java
static String sql(String userName) {
    return "SELECT id FROM users WHERE name = '" + userName + "'";
}
```

If `userName` is user-controlled and the string executes directly via an SQL API, SQL injection risk exists. Taint analysis can report the path **source → string concatenation → sink**.

Yet actual exploitability depends on **API context, input data, database privileges, how queries execute, and other controls**. Triage should verify the flow and fix with **parameterized queries** rather than treating “Critical” alone as proof of active exploitation.

A tool can be right to say *potential injection* without proving how to exploit the live system.

## 19. CI Pass Is a Policy Outcome, Not a Theorem

In CI, we often see:

```text
Static analysis: PASSED
Warnings: 0 new
Quality gate: OK
Build: SUCCESS
```

These lines can be completely true of the **pipeline**, yet concluding about code quality requires asking:

- Which rules were enabled/disabled?
- Whole project scanned or only changed files/PR diff?
- Is there a baseline of pre-existing issues?
- Which severities fail the build?
- Can the build skip scanning on cache/timeout/missing token?
- Are there suppressions or exclusions for generated code, tests, dependencies?
- Did the scanner actually scan all targets and return complete status?
- Which commit, classpath, JDK, and config produced the result?

### 19.1. A Quality Gate Example

Suppose:

```text
Existing issues (baseline): 120
New issues on changed code: 0
Gate policy: fail if new Critical/High issue appears
Result: PASS
```

**Valid conclusion:**

> Under the gate policy and scan data examined, no new Critical/High issues failed the pipeline.

**Disallowed conclusion:**

> The project has zero warnings, zero vulnerabilities, or is proven safe.

The 120 baseline issues still exist unless addressed or re-evaluated. Gate pass does not mean they all vanished.

### 19.2. Distinguish Tool Status from Job Status

A scan step can fail due to networking, rule download failure, or unresolved dependencies. If the pipeline sets `continue-on-error`, the whole job can still display “success.”

Thus, when needed as release evidence, preserve the **scanner's actual status, exit code, analyzed module count, incomplete-analysis warnings, and report artifact**, not just the green CI badge.

## 20. Reading Java Support Documentation as a Matrix

A line “Supports Java” is usually insufficient. List components to verify in product docs:

| Component | Example Verification Question |
|---|---|
| Java source version | Does the parser support `record`, `switch expression`, pattern matching? |
| JVM bytecode | Bytecode from which compilers/JDKs does the analyzer handle? |
| JDK standard library | Do summaries match the exact API version used? |
| Annotations/frameworks | Which nullability, DI, and lifecycle frameworks are supported? |
| Build tools | Tested on actual Maven/Gradle multi-module setups? |
| Test/generated code | Scanned or excluded? |
| Library JARs | Full classpath/module path resolved? |
| Reflection/proxies | Which patterns are understood, which are unknown? |
| Exceptions/concurrency | How far are exception paths, synchronization, and threads modeled? |
| Kotlin/Scala bytecode | If mixed-language JVM app, does analyzer understand relevant semantics? |
| Resource/security APIs | Are sources, sinks, sanitizers, and ownership models present for project APIs? |

A tool need not support every cutting-edge feature to be valuable. What matters is **knowing exactly what is guaranteed, what is best-effort, and what lies outside the model**.

## 21. Precision, Recall, and Benchmarks: Reading Metrics Accurately

Suppose a team evaluates a tool on a manually audited sample set, yielding:

- **TP (true positive):** warned and genuinely violates defined criteria;
- **FP (false positive):** warned yet does not violate defined criteria;
- **FN (false negative):** violates criteria yet not warned;
- **TN (true negative):** does not violate and not warned.

Two common metrics:

\[
Precision = \frac{TP}{TP+FP}
\]

\[
Recall = \frac{TP}{TP+FN}
\]

### 21.1. Illustrative Metric Example

Suppose a benchmark has **40 true bugs**, and the tool emits **50 alarms**, where:

```text
TP = 30
FP = 20
FN = 10
```

Then:

\[
Precision = \frac{30}{50} = 60\%
\]

\[
Recall = \frac{30}{40} = 75\%
\]

**TN cannot be inferred** without knowing total non-buggy cases and labeling methodology.

Read these numbers by **evaluation unit**: per issue, per line, per method, or per vulnerability? If one bug triggers 5 alarms, counts of TP/FP/FN differ from counting per unique bug.

### 21.2. Why Scores Are Not Theoretical Guarantees

A benchmark:

- Contains only a sample of projects;
- May use older Java/SDK versions;
- May lack reflection, concurrency, or production frameworks;
- May define “true bug” differently from company policy;
- May not reflect current scan configuration.

Hence, high precision on a benchmark is **empirical evidence** of effectiveness under measured conditions, not **proof of zero false positives** on all codebases.

### 21.3. Caution on Reported False-Positive Rates

Never compute “false-positive rate = FP / all triaged alarms” and compare directly against studies using `FP / (FP+TN)`, as the two denominators differ.

In internal reports, specify:

- Formula definitions;
- Counting units;
- Underlying dataset;
- Who verified TP/FP labels;
- How untriaged alarms were handled;
- Time period and tool version.

## 22. Practical Rule: “Guaranteed” and “Unknown” Are Different States

Consider three outcomes of a property check:

| Situation | Right Interpretation |
|---|---|
| Tool proves `SAFE` with complete assumptions and completion | Property holds within published model |
| Tool reports `POSSIBLE_ERROR` without a witness | Error not ruled out; verify path |
| Tool returns `UNKNOWN`, timeout, or skips method | No conclusion for affected portion |

Severity and confidence are two other axes:

- **Severity:** If the bug is real, how serious is the expected impact?
- **Confidence:** By the tool's estimate, how likely/certain is the alarm?
- **Proof status:** Is there a safety proof, valid witness, or insufficient information?

A `Critical` warning with low confidence does not automatically become proof of a real bug. A `SAFE` report for one rule does not extend to other rules.

## 23. Writing Conditionally Structured Statements

For technical reports, phrase as:

> **[Version/config]** analyzed **[code/dependency set]** for **[property/rule]**, under **[semantics and assumptions]**, with **[completion/unknown status]**. Result **[SAFE/POSSIBLE_ERROR/witness/no issues]** allows concluding **[scope-accurate statement]**. Remaining limits are **[identified limits]**.

Example:

> “Scanner version X inspected classes in the billing module with the null-dereference detection rule enabled. No new issues under that rule appeared in changed code. The report does not prove the entire module is free of NPEs: other rules, out-of-scope methods, missing dependencies, and any incomplete statuses must still be checked separately.”

This is a **pragmatic and honest** statement, even without proof-status support.

### 23.1. Template for Recording an Evidenced Warning

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Tool/engine version: [record actual version]
Code revision: [actual commit]
Scope: [module/files/classes]
Assumptions: [classpath/annotations/external models]

Sink: [file:line, expression]
Source: [input/field/return]
Path/condition: [reported path]
Evidence: [reproducible witness or ruling-out invariant]
Classification: TP / FP / Inconclusive / Policy mismatch
Action: fix / improve model / targeted suppression / accept risk
Reviewer & date: [verifier/date]
```

Never fill in `FP` simply because “running tests showed no error”; evidence of **infeasibility** or that the rule's real scope was not violated is required.

## 24. Checklist for Reading Documentation Before Deploying a Tool

Before using reports as release criteria or discussing guarantees, complete this checklist.

### A. Academic and Semantic Claims

- [ ] In what senses does documentation define *sound*, *complete*, and *confidence*?
- [ ] To which **specific rules/properties** do guarantees apply?
- [ ] Is “no warnings” backed by a guarantee or merely heuristic?
- [ ] How are `unknown`/`timeout` states classified?
- [ ] To what extent are Java `int` overflow, short-circuiting, exceptions, null, heap, and arrays modeled?
- [ ] Are multi-threaded semantics and the Java Memory Model supported for relevant rules?

### B. Technical Scope

- [ ] Are analyzer/rule/plugin versions and Java/JDK versions pinned?
- [ ] Are classpath, dependencies, and generated bytecode fully resolved?
- [ ] Are any classes, methods, files, paths, or severities excluded/suppressed?
- [ ] What limits apply to dynamic dispatch, reflection, native code, and framework injection?
- [ ] Which library summaries/annotations are trusted as true?
- [ ] Are depth, loop, solver, memory, and timeout limits configured?
- [ ] Is the tool's reaction to unsupported constructs clearly documented?

### C. Reporting and CI

- [ ] Did the scan run on the exact commit/modules and intended config?
- [ ] Did the scan step genuinely succeed, not just a green quality gate?
- [ ] Do results separate **new issues**, **existing issues**, **suppressed**, and **unknown**?
- [ ] Are severity and confidence interpreted accurately?
- [ ] Do critical warnings have witnesses or path-condition analysis?
- [ ] Are rule or version changes measured against the baseline?
- [ ] Are remaining limits documented in the release decision?

**Checklist purpose:** turn marketing phrases into **verifiable conditions** against real code and pipelines.

## 25. Workflow for Evaluating a Tool Claim on Java

### Step 1: Record the Verbatim Claim and Version

Record the exact sentence from documentation, engine/rule versions, and effective date. Do not compress “sound for subset S” into “sound for Java.”

### Step 2: Pick a Property with a Small Example

For example null dereference, integer division by 0, array bounds, or source-to-sink taint. Ensure minimal code captures **one clear question**.

### Step 3: Create Two Control Samples

- **Real bug**: a concrete input triggers the violation.
- **Easy false-alarm path**: a path that looks dangerous yet is infeasible.

Nullability example:

```java
static int realNullBug(boolean enabled) {
    String value = enabled ? "ok" : null;
    return value.length(); // enabled=false throws NPE
}

static int noNullBug(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ok";
    }
    if (enabled) {
        return value.length();
    }
    return 0;
}
```

### Step 4: Run with Identical Classpath and Scan Policy

Compare outputs on the same version, flags, JDK, method scope, and budget. If using source code, verify source/bytecode was compiled or the analyzer received the exact target.

### Step 5: Explain via the Model

Do not merely note “tool A warned, tool B did not.” Ask:

- Did it merge branches?
- Did it understand `enabled=true ⇒ value!=null`?
- Did it retain info from caller/callee?
- Did it handle exceptions and implicit NPEs?
- Were there timeouts, skipped rules, or unknowns?

### Step 6: Draw a Scope-Accurate Conclusion

If the tool detects `realNullBug(false)` and stays silent on `noNullBug`, that is a positive signal on those two cases. It is **not** enough to assert it will catch all NPEs and eliminate all FPs in large applications.

If the tool misses `realNullBug`, inspect rules, configs, supported scope, and scan status before blaming the algorithm. Only if evidence shows the model should have covered the scenario should you consider a breach of published guarantee claims.

## 26. Self-Check Exercises

### Exercise 1 — Guarantee Scope

Hypothetical documentation states:

> “For `DIV_ZERO`, a `SAFE` status guarantees no integer divide-by-zero for resolved methods in the supported sequential bytecode model. Calls with missing bytecode are `UNKNOWN`.”

An application has a native method lacking bytecode whose return value is used as a denominator. Can the whole application be declared free of division by 0? Why?

### Exercise 2 — Soundness and False Positives

At a division site, the concrete set of denominators is `{-1,1}`, while the tool uses interval `[-1,1]` and reports `POSSIBLE_DIV_ZERO`. Could this warning be a false positive? Does it necessarily prove the tool is unsound in the over-approximation sense?

### Exercise 3 — Two Definitions of “Sound”

Write one sentence describing:

1. A guarantee covering all concrete states;
2. A guarantee that every alarm **asserting a real bug** has a feasible witness.

Why can documentation using “sound” without defining it cause misunderstanding?

### Exercise 4 — Reading CI Results

A project has 80 existing issues, baseline unchanged. CI logs “0 new High issues,” and the quality gate passes. Can we assert zero remaining issues? State a more accurate conclusion.

### Exercise 5 — `int` Semantics

```java
static boolean isWrapped(int x) {
    return x + 1 < x;
}
```

An analyzer using mathematical integers concludes the condition is always false. Give a Java input refuting that conclusion and explain why this is a semantic-scope issue rather than merely path sensitivity.

### Exercise 6 — Normal Returns and Exceptions

```java
static int parseOrFallback(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException error) {
        return 9;
    }
}
```

With `"bad"`, what does the method return? Can a checker that does not model exception edges safely claim the method always returns the result from `parseInt`?

### Exercise 7 — False Positive or Insufficient Evidence?

A tool reports possible NPE. The team ran only 100 tests and all passed. Is that enough to label it a false positive? What kind of evidence is needed?

### Exercise 8 — Unknown and Timeouts

A rule starts analyzing a whole module, then the solver times out on 20 call paths. The UI report only says “No issues reported.” Why is this not safety evidence? Which logs/data must you inspect?

### Exercise 9 — Rule Coverage and Software Safety

A linter reports “No violations” for variable naming rules. Can we infer there is no SQL injection? What is the difference in properties?

### Exercise 10 — “Supports Java 21” Claim

A library uses dynamic proxies and reflection, while the parser supports Java 21 syntax. Is that enough to conclude the analyzer is sound for all runtime call graphs? What must be verified in documentation?

### Exercise 11 — Evaluating Benchmarks

A tool correctly detects 30 of 40 true bugs in a benchmark and generates 50 alarms total. Compute precision/recall if the other 20 alarms are confirmed false positives. Can those rates serve as guarantees for production?

### Exercise 12 — Rewriting a Report Statement

Correct the following statement to match its scope:

> “Static analysis ran green so none of our Java services have security bugs.”

Suppose only a taint scanner ran on two modules, the SQL injection rule was enabled, and CI only fails on new High issues.

### Exercise 13 — Is an Annotation a Premise or a Runtime Check?

An interface is marked with a non-null annotation and an implementation returns `null`. If the tool trusts the annotation without analyzing the implementation, is the “no NPE” result unconditionally valid?

### Exercise 14 — Evaluating “Zero False Positives”

Documentation states “zero false positives for confirmed findings” without defining `confirmed`. List at least four pieces of information you must request before citing this sentence in a technical report.

### Suggested Answers

- **Exercise 1:** No. A native method lacking bytecode violates the sufficient condition for `SAFE`; under the hypothetical model, that dependency must be `UNKNOWN`.
- **Exercise 2:** Possibly a false positive because 0 lies in the interval yet not in the concrete set. This remains a valid over-approximation since `{-1,1} ⊆ [-1,1]`.
- **Exercise 3:** (1) Concrete state set is a subset of concretization of the abstract state. (2) Every report asserting a defect has a feasible defect-triggering path. The two guarantee directions differ and must be defined.
- **Exercise 4:** No. We only know **no new High issues caused the gate to fail** under that configuration; existing issues and other rules/scopes still require handling.
- **Exercise 5:** `x = Integer.MAX_VALUE` causes `x+1` to overflow to `Integer.MIN_VALUE`, making the expression true. Unbounded integer semantics fail to reflect Java `int`.
- **Exercise 6:** Returns `9`. One cannot conclude solely from normal return of `parseInt` because a path throws `NumberFormatException` and transfers to `catch`.
- **Exercise 7:** Insufficient. One must prove the condition reaching dereference with null is infeasible, or find contracts/models/traces ruling out the bug; finite tests provide evidence only for tested inputs.
- **Exercise 8:** Timeouts leave inconclusive scope. Check `incomplete` status, skipped path counts, actual exit codes, solver logs, processed module/method lists, and whether the scanner outputs `unknown` or stays silent.
- **Exercise 9:** No. Naming rules check conventions, not source-to-SQL-sink flows.
- **Exercise 10:** No. Parser support does not mean dynamic proxies/reflection and runtime targets are resolved. Verify call-graph/model/library/runtime support.
- **Exercise 11:** `Precision = 30/50 = 60%`; `Recall = 30/40 = 75%`. Valid only for that benchmark and definitions, not a general production guarantee.
- **Exercise 12:** “CI passed the quality gate for the two scanned modules; no new High SQL injection issues failed the gate under the current scanner/config. This result does not prove all Java services are vulnerability-free.”
- **Exercise 13:** No. Conclusions depend on the annotation being obeyed. An implementation violating the premise invalidates guarantees built on that premise.
- **Exercise 14:** Must know which rules count as `confirmed`, how TP/FP are defined, how witnesses are generated, code/semantic scope, unsupported cases/unknowns, versions, and empirical/theoretical validation methods.

## 27. Summary: Precise Conclusions Are More Trustworthy Than Slogans

- **Tool guarantees are always scoped:** property, code set, Java semantics, assumptions, libraries, configuration, and completion status.
- **Soundness does not automatically mean “no false alarms.”** For sound over-approximation analysis, the model may cover extra infeasible states; *possible* warnings can still be false positives.
- **Completeness, precision, and recall do not replace one another.** Not over-warning and not missing bugs are different criteria; benchmarks provide evidence only for measured data.
- **`SAFE` results are strong only when backed by matching logical commitments and satisfied preconditions.** `UNKNOWN`, timeouts, or unscanned parts must remain inconclusive.
- **No warnings does not mean no bugs.** The scanner might only check some rules, skip code/libraries, use heuristics, or omit reflection/concurrency modeling.
- **Java semantics are essential:** overflow, null, arrays, exceptions, dynamic dispatch, heap, and runtime environments affect conclusion validity.
- **Green CI means passing the current gate policy**, not proving all production behaviors safe.
- **When reading documentation, look for quantified statements and exclusions.** When reporting, record exact rules, versions, scope, assumptions, analysis status, and unresolved limits.

**Terms to remember:** static analysis guarantee, scope, soundness, completeness, over-approximation, under-approximation, false positive, false negative, precision, recall, path feasibility, witness, proof status, unknown, timeout, closed-world assumption, library summary, classpath, exceptional control flow, quality gate, baseline, suppression, unsupported behavior.

**Reference direction:** Concepts of soundness and approximation lie in abstract interpretation theory; Java semantics can be cross-checked against the *Java Language Specification*. When applying to a real product, use **official documentation for the exact engine version, each rule, and running configuration**. Product claims, rule IDs, traces, and benchmark figures in this lesson are **hypothetical teaching examples**, not endorsements of guarantees for any specific commercial tool.
