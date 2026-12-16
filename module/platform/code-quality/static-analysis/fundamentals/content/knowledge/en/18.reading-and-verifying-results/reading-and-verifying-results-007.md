# Creating Minimal Reproducible Examples and Adding Regression Tests

## 1. From a Dashboard Warning to Verifiable Evidence

A static analyzer reports:

```text
Rule: possible null dereference
Location: OrderService.java:143
Path: HTTP handler → order service → normalize → length()
```

A developer opens line 143 only to find layers of controllers, dependency injection, repositories, and conditional branches. The critical question is not yet “how do I silence this warning?”, but:

1. **Does the warning actually reappear** when re-running the tool with the exact same code, configuration, and dependencies?
2. **Is the runtime failure real**, or is the tool merging infeasible execution paths?
3. What is the **smallest code snippet and input that still preserves the essence** of the issue?
4. After fixing, is there a **regression test** so the bug cannot return?
5. If concluded false positive, is there strong enough evidence to document, configure the rule, or apply a narrowly scoped suppression?

In the **Reading and Verifying Results** chapter of **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, this is the step that turns Java source/bytecode static analysis output into a **reproducible, explainable, and actionable finding**. The module covers control flow, data flow, abstract interpretation, bug and security detection rules, identifying false positives, and integrating tools into IDEs, builds, and CI. This lesson focuses on **creating minimal reproducible examples (MREs)** and **adding test cases (regression tests)** for those warnings.

### Learning Outcomes

Learners should be able to:

- Distinguish **reproducing a warning** from **reproducing faulty Java/JVM behavior** and from **proving a bug/false positive**.
- Gather enough details so others can reproduce the same result: commit, JDK, dependencies, rule ID, analyzer version, classpath, configuration, and inputs.
- Reduce a program by preserving **call paths, branch conditions, aliases, heap effects, and library assumptions** that matter, stripping unrelated parts.
- Write tests capturing **pre-fix** behavior, **post-fix** regression tests, and safe control cases.
- Test boundaries: `null`, empty, overflow, exceptions, aliases, resources, untrusted data flows, and concurrency.
- Present evidence alongside limitations, without extrapolating “tests passed” into “entire program proved safe”.

## 2. Three Types of “Reproduction” to Keep Separate

| Type | Question | Minimum Evidence | Limitations |
| --- | --- | --- | --- |
| **Finding reproduction** | Does the analyzer emit the same warning again? | Minimal code, build/rule config, output with rule ID and location | Tool may warn spuriously or miss real bugs |
| **Behavior reproduction** | Does an input/execution path make the JVM exhibit wrong behavior? | Input, command/test, observable exception or outcome | A bug may be hard to trigger or not directly observable |
| **Reasoning reproduction** | Why is a dangerous path feasible or infeasible semantically? | CFG/path condition, contracts, aliases, call targets, assumptions | Reasoning relies on accurate models/assumptions |

An `assertThrows(NullPointerException.class, ...)` test can prove **one specific input** actually triggers an NPE. It does not prove **every input triggers an NPE**. Conversely, failing to trigger an NPE across a few tests **does not prove** the warning is a false positive.

### Two Contrasting Scenarios

**Scenario A — True positive**

```java
static int labelLength(String label) {
    return label.trim().length();
}
```

With `label == null`, `trim()` throws `NullPointerException`. If callers can pass `null`, the corresponding warning has a clear reproduction path.

**Scenario B — Potentially false positive warning**

```java
static int safeLength(String label) {
    if (label == null) {
        return 0;
    }
    return label.trim().length();
}
```

On every normal path reaching `label.trim()` in this snippet, `label != null`. An analyzer that loses the branch condition may warn of a possible NPE. To conclude false positive, verify the reduced snippet **preserves the data flow** and leaves no other way for the reference to become null; in multithreaded/shared-heap programs, the argument may be more intricate.

## 3. In What Sense Must a Good MRE Be “Minimal”?

An **MRE** is a unit of code and configuration small enough for others to re-run the **exact phenomenon under investigation**, without needing the entire project or production data. Minimal does not mean:

- Leaving a single line of code that fails to compile.
- Deleting the dangerous call/branch itself.
- Replacing a real dependency with a stub having different semantics.
- Dropping classpath/analyzer rules and claiming “the warning vanished”.
- Sending only a dashboard screenshot with no way to re-run.

An MRE has at least **four properties**:

| Criterion | Explanation |
| --- | --- |
| **Reproducible** | Executable/scannable with defined inputs and environment |
| **Representative** | Preserves conditions/relationships causing the phenomenon without altering bug nature |
| **Small** | Removes details that do not affect the phenomenon |
| **Explainable** | States expected/actual, path, and hypothesized cause |

If an issue only manifests under a specific class loader, driver, or interceptor, **keeping that dependency** may be mandatory; the MRE is then minimal in **necessary components**, not necessarily a single Java file.

## 4. Before Reducing: Freeze the Current State

Reducing without recording initial state leaves reviewers unable to tell whether the warning changed because of **code**, **configuration**, or **tool**. First, create a profile:

```text
Finding:
  Tool / version:
  Rule ID / checker:
  Severity / message:
  File / method / line:
  Commit / branch:

Build:
  JDK / javac / bytecode target:
  Maven or Gradle version:
  Classpath / module path:
  Dependency versions:
  Source set / generated sources:
  Analyzer flags / exclusions / timeout:

Observed:
  Exact reproduction command:
  Expected result:
  Actual result:
  Trace / log / counterexample:
  Inputs and runtime assumptions:
```

**Never put secrets in an MRE**: API keys, tokens, passwords, customer info, sensitive internal URLs, or personal data. Substitute synthetic data having **equivalent error-triggering structure/properties**, and state required conditions without exposing sensitive content.

### Three Result Checkpoints to Save

1. **Pre-reduction baseline:** on which commit did the finding appear in the original code?
2. **Post-reduction MRE:** does the phenomenon still appear, and how is it observed?
3. **Post-fix:** with the same inputs and tests, did the outcome shift in the right direction?

If checkpoints ran with **different JDKs, rule sets, or dependencies**, you cannot attribute every outcome change to the code edit.

## 5. From Warning to “Trigger Condition”

A warning does not sit simply on the line with an operator; it usually requires a **path condition**.

Example:

```java
static int total(String text, boolean enabled) {
    if (!enabled) {
        return 0;
    }
    return text.length();
}
```

For NPE to occur at `text.length()`, we need:

```text
PC_error =
    enabled == true
    ∧ text == null
```

Passing `text = null` alone is insufficient if `enabled = false`. That is why an MRE must preserve **branch conditions** alongside relevant data.

### Pattern from an Interprocedural Trace

```text
main:
  raw = null
  enabled = true
          |
          v
OrderHandler.handle(raw, enabled)
          |
          v
OrderService.total(raw, enabled)
          |
          v
enabled ? text.length() : 0
          |
          v
NullPointerException
```

When reducing, you may remove the handler layer if it **merely forwards arguments** and the bug does not depend on annotations/frameworks; however, preserve an equivalent call passing `raw` and `enabled`. If the issue is that request-binding annotations themselves fail to run, **do not remove the handler**.

## 6. Workflow Diagram from Finding to Regression Test

```text
                  Initial warning
                          |
                          v
             Record commit + tool + rule
                          |
                          v
             Reproduce original warning
                          |
                   Reproducible?
                    /          \
                  Yes           No
                  |              |
                  v              v
           Identify path     Check differences in
           and assumptions   JDK/classpath/scope
                  |              |
                  v              |
          Controlled reduction <-+
                  |
                  v
       MRE still preserves phenomenon?
                    /       \
                  Yes        No
                  |           |
                  v           v
       Test/argument      Revert last
       classifies bug     reduction step
                  |
                  v
         Fix code/contract/model
                  |
                  v
      Positive + negative regression tests
                  |
                  v
      Re-run analyzer with consistent scope
                  |
                  v
       Report conclusion and limitations
```

An MRE may end with the conclusion **“needs investigation”** if library code or runtime inputs are missing or the tool did not finish scanning. Never force every finding into true/false positive just to “close the ticket”.

## 7. Manual Reduction: Work Backwards from Sink to Source

Practical rule: **locate the dangerous operation (sink) first**, then trace backwards for values and conditions that can make that operation dangerous.

Example:

```java
static int calculate(String text, boolean active, int unused) {
    String title = "Order";
    int counter = 100;
    if (active) {
        counter++;
    }
    String normalized = text == null ? null : text.trim();
    if (active) {
        return normalized.length() + 1;
    }
    System.out.println(title + counter);
    return 0;
}
```

For the NPE at `normalized.length()`, the crucial elements are:

- `text` can be null.
- `normalized` stays null when `text` is null.
- The `active` branch determines whether the dereference is reached.
- `+ 1` happens **after** `length()`, not causing the NPE.

An MRE preserving the same phenomenon:

```java
static int repro(String text, boolean active) {
    String normalized = text == null ? null : text.trim();
    if (active) {
        return normalized.length();
    }
    return 0;
}
```

Input `repro(null, true)` still throws NPE. One could reduce further to `return text.length()` if the goal were merely testing a **general null dereference** rule. Yet if the initial finding involved the **analyzer losing nullness through a conditional assignment**, over-reducing like that **no longer tests the exact limitation under investigation**. The specific objective defines “minimal”.

### “Keep or Drop” Table

| Component | When to Keep? | When Safe to Drop? |
| --- | --- | --- |
| Caller/controller | When binding/validation/context matters | When merely forwarding data |
| `if` branch | When it affects sink reachability | When proved unrelated |
| Helper method | When interprocedural analysis is the focus | When purely renaming/no behavioral impact |
| Object alias | When bug depends on heap or shared references | When object does not participate in phenomenon |
| Dependency/JAR | When API contract/implementation affects finding | When unrelated and replacement preserves semantics |
| Logs, metrics, UI | When part of a key side effect/synchronization | When not altering paths, values, or scheduling |
| Build config | When compiler/analyzer needs it to reproduce | Drop only after verifying equivalent output |

## 8. Delta Debugging: Reducing in Chunks Without Losing the Phenomenon

**Delta debugging** is an automated or semi-automated technique that removes parts of inputs/programs and checks an **oracle**: does the phenomenon still occur?

Idea:

```text
input: candidate (file/code/test/config)

while further simplification is possible:
    split candidate into chunks
    try removing each chunk or group of chunks
    if new candidate is still valid and oracle remains true:
        accept reduced candidate
    else:
        keep that chunk, try smaller chunks

return smaller candidate preserving the phenomenon
```

An **oracle** is the function deciding whether the candidate still satisfies reproduction criteria. For example:

```text
oracle(candidate) =
    compiles(candidate)
    AND analyzer_reports(rule R, target condition)
```

or:

```text
oracle(candidate) =
    compiles(candidate)
    AND runtime_test_throws_expected_exception(candidate)
```

The two oracles are **not equivalent**. A program may throw a real runtime NPE while the analyzer emits no warning; or the analyzer may emit a warning on an unreachable path.

### Pitfalls When Doing Delta Debugging

1. **Not checking compilation:** snippet misses a method, oracle fails merely from syntax errors.
2. **Comparing warning counts only:** a new warning on another line gets mistaken for the old finding.
3. **Not pinning configuration:** a removal drops a dependency so the rule stops running, looking as if the bug vanished.
4. **Ignoring nondeterminism:** warning/concurrency test appears intermittently, making the oracle unstable.
5. **Over-deletion:** snippet still has an NPE, yet lost the original call chain/aliasing of the real bug.

Hence a good oracle usually checks **rule ID, sink kind, input/exception values, and presence of key data steps**, not just matching a single line of text.

## 9. Static Slicing: Retaining Only Statements Related to the Bug

**Program slicing** finds statements that can affect an observation point (*slicing criterion*). For nullness, the criterion may be the receiver value at dereference. For taint, the argument at the sink. For races, reads/writes to the same memory location.

Example:

```java
static int process(String input, int discount) {
    int auditVersion = 3;
    String normalized = input == null ? null : input.strip();
    int effectiveDiscount = Math.max(0, discount);
    System.out.println("audit=" + auditVersion);
    return normalized.length() + effectiveDiscount;
}
```

Slicing for **potential NPE at `normalized.length()`** needs `input` and the `normalized` assignment; `discount`/`auditVersion` may not govern nullness. Yet if the goal is **exact output when non-failing**, `effectiveDiscount` remains relevant. The slicing criterion must match the verification objective.

### Backward Slice vs. Forward Slice

- **Backward slice:** statements that can influence values/conditions at the sink. Useful when tracing the origin of an NPE, SQL argument, or array index.
- **Forward slice:** statements that can be affected by an input/source. Useful when tracing an HTTP parameter through helpers, collections, caches, and repositories.

In Java programs, accurate slicing must account for:

- **Data dependence:** assignments, return values, parameter passing.
- **Control dependence:** which branches govern whether the sink executes.
- **Heap dependence:** object fields, arrays, mutable collections.
- **Interprocedural dependence:** caller/callee, dynamic dispatch.
- **Exceptional dependence:** exception edges and `finally`.

Simple slicing over local variables alone is rarely sufficient for aliasing and resource-lifecycle bugs.

## 10. Standalone Java Lab: Keeping One Real NPE, One Safe Path, and One Alias

Create `MinimalReproLab.java`. The code below **intentionally contains a buggy function** for illustration, alongside a separate safe fix:

```java
public final class MinimalReproLab {
    private MinimalReproLab() {}

    static String normalize(String raw) {
        return raw == null ? null : raw.trim();
    }

    // Intentionally fails when raw == null.
    static int unsafeLength(String raw) {
        return normalize(raw).length();
    }

    // Proposed fix for the contract "null is treated as empty string".
    static int safeLength(String raw) {
        String value = normalize(raw);
        return value == null ? 0 : value.length();
    }

    static final class Box {
        String value;

        Box(String value) {
            this.value = value;
        }
    }

    static void clear(Box box) {
        box.value = null;
    }

    // Potential bug due to two references aliasing the same Box.
    static boolean aliasExample() {
        Box first = new Box("initial");
        Box second = first;
        clear(second);
        return first.value == null;
    }

    static int wrappedIncrement() {
        return Integer.MAX_VALUE + 1;
    }

    public static void main(String[] args) {
        System.out.println(safeLength(" abc ")); // 3
        System.out.println(safeLength(null));    // 0

        try {
            unsafeLength(null);
        } catch (NullPointerException ex) {
            System.out.println("NPE reproduced");
        }

        System.out.println(aliasExample());      // true
        System.out.println(wrappedIncrement());  // -2147483648
    }
}
```

Run on a JDK supporting the program's basic syntax:

```bash
javac MinimalReproLab.java
java MinimalReproLab
```

Expected output:

```text
3
0
NPE reproduced
true
-2147483648
```

**Why is this lab useful?**

1. `unsafeLength(null)` gives a **clear runtime counterexample** for NPE.
2. `safeLength(null)` serves as a **control path** for a contract accepting null.
3. `aliasExample()` demonstrates that mutating an object through one alias affects reads through another alias.
4. `wrappedIncrement()` reminds us that arithmetic reasoning must model Java `int`, not unbounded mathematical integers.

Do not claim any specific analyzer definitely warns on all four cases: detectors, rules, scopes, and configurations vary. For a nullness rule, the smallest MRE might need only `normalize`, `unsafeLength`, and one caller; the remaining methods are **independent practice scenarios**.

## 11. From Bug-Exposing Test to Regression Test via Red–Green Cycle

Suppose the business requirement is: “If input is null, returned length is 0.” Current code:

```java
static int unsafeLength(String raw) {
    return normalize(raw).length();
}
```

A desired regression test **must fail before the fix**:

```java
@Test
void nullInputHasZeroLength() {
    assertEquals(0, MinimalReproLab.unsafeLength(null));
}
```

Currently it fails with NPE, proving the implementation **does not satisfy the contract**. Next, fix the method:

```java
static int unsafeLength(String raw) {
    String normalized = normalize(raw);
    return normalized == null ? 0 : normalized.length();
}
```

Keeping the name `unsafeLength` here is solely to illustrate the diff; in production code rename it to `lengthOrZero` or a name reflecting the fixed behavior.

### Red–Green–Refactor

| Phase | Action | Expected Result |
| --- | --- | --- |
| **Red** | Write test per contract against buggy code | Test fails with NPE |
| **Green** | Fix null-handling per contract | Test passes |
| **Refactor** | Rename, deduplicate, clarify contract | Tests still pass |
| **Static re-scan** | Re-run rule with locked configuration | Finding on fixed path vanishes or is explained |

An alternative test writing only:

```java
assertThrows(NullPointerException.class,
    () -> MinimalReproLab.unsafeLength(null));
```

can help **document buggy pre-fix behavior**, yet if kept long-term as an “expected test”, it **protects the bug** against being fixed. Only use `assertThrows` as a contract regression if the exception is truly **designed behavior** for invalid input.

## 12. Illustrative JUnit Jupiter Test Suite

The examples below use **JUnit Jupiter (JUnit 5 API)**. They require the project's test dependency and runner; this is a separate Java test sample, not part of `MinimalReproLab.java`.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class MinimalReproLabTest {
    @Test
    void nullInputIsAcceptedBySafeMethod() {
        assertEquals(0, MinimalReproLab.safeLength(null));
    }

    @Test
    void normalInputReturnsTrimmedLength() {
        assertEquals(3, MinimalReproLab.safeLength(" abc "));
    }

    @Test
    void emptyAndWhitespaceInputProduceZero() {
        assertEquals(0, MinimalReproLab.safeLength(""));
        assertEquals(0, MinimalReproLab.safeLength("   "));
    }

    @Test
    void badMethodHasRuntimeCounterexample() {
        assertThrows(NullPointerException.class,
            () -> MinimalReproLab.unsafeLength(null));
    }

    @Test
    void mutationThroughAliasIsVisible() {
        assertTrue(MinimalReproLab.aliasExample());
    }

    @Test
    void integerOverflowMatchesJavaSemantics() {
        assertEquals(Integer.MIN_VALUE,
            MinimalReproLab.wrappedIncrement());
    }
}
```

Once `unsafeLength` is replaced with the fix and the contract changes, **update the corresponding test**: remove the test expecting NPE or change it to `assertEquals(0, ...)`. Never keep two contradictory expectations.

### Positive and Negative Cases

For a rule:

- **Positive test:** code/arguments that should cause the rule to report a violation or fail at runtime.
- **Negative test:** similar yet valid cases where the rule should stay silent or runtime should succeed.

Do not confuse **test pass** with “positive” in the analyzer test-suite sense: a positive case for a rule might be a program **intentionally containing a bug**, yet the rule's test harness expects a **warning to be emitted**, so the test harness itself passes.

## 13. Preserving Path Conditions When Reducing Nullness Warnings

Given:

```java
static int compute(String input, boolean required) {
    if (!required) {
        return 0;
    }
    String cleaned = input == null ? null : input.trim();
    return cleaned.length();
}
```

Key inputs:

| `required` | `input` | Reaches Dereference? | Runtime Behavior |
| --- | --- | --- | --- |
| `false` | `null` | No | Returns 0 |
| `false` | `"ok"` | No | Returns 0 |
| `true` | `" ok "` | Yes | Returns 2 |
| `true` | `null` | Yes | NPE |

If you only test `compute(null, false)`, you **do not reproduce the bug**, even though you passed null. You must test `compute(null, true)`. If an analyzer warns of NPE for the **`required=false` branch** without distinguishing paths, inspect the trace, path conditions, and path sensitivity; it may be reporting method-wide “can NPE” rather than per-call-site.

### Do Not Remove Guards When Proving a False Positive

```java
static int guarded(String input) {
    if (input == null) {
        return -1;
    }
    return input.length();
}
```

If you reduce by **deleting the guard**, you create a **new** NPE absent from the original code. An MRE for a false positive must keep the guard and reproduce the **spurious warning** on protected code, not manufacture a program easier to crash with NPE.

## 14. Preserving Aliasing and Heap Relationships When Minimizing

Example:

```java
final class Holder {
    String value;
    Holder(String value) { this.value = value; }
}

static void reset(Holder h) {
    h.value = null;
}

static int aliasNpe() {
    Holder first = new Holder("ok");
    Holder second = first;
    reset(second);
    return first.value.length();
}
```

To preserve the bug, retain **three relationships**:

1. `first` and `second` point to the same `Holder`.
2. `reset` mutates the **object's `value` field**, not just a local parameter.
3. `first.value.length()` reads after the side effect.

Replacing `second = first` with `second = new Holder("ok")` **breaks the alias**, causing the bug to vanish. While inlining `reset` into `second.value = null` preserves the alias, the new MRE may still fail at runtime yet **no longer test interprocedural analysis** if the original finding involved helper summaries.

### Minimal Heap Model

```text
rho(first)  = @H
rho(second) = @H

heap(@H).value = "ok"
       |
       | reset(second)
       v
heap(@H).value = null
       |
       | first.value.length()
       v
NPE
```

For alias-dependent bugs, tests should include both an **aliased case** and a **non-aliased case** to confirm the exact cause:

```java
Holder a = new Holder("ok");
Holder b = new Holder("ok");
reset(b);
// a.value is still "ok": two independent objects.
```

This separates “`reset` breaks every `Holder`” from “`reset` mutates only the passed object, and aliasing exposes the effect”.

## 15. Interprocedural Warnings: Do Not Drop Crucial Callers

Example:

```java
static String identity(String input) {
    return input;
}

static String wrapper(String input) {
    return identity(input);
}

static void caller() {
    String safe = wrapper("ready");
    String risky = wrapper(null);
    System.out.println(safe.length());
    // risky.length() would NPE if uncommented.
}
```

A **context-insensitive** analysis with a coarse nullness summary can merge the two `wrapper` calls, marking `safe` as `MAYBE_NULL` even though `safe.length()` is always safe at runtime. If you reduce down to `identity("ready")` alone, the warning may vanish because there is no second call to pollute the state. If you inline `wrapper`, you lose the very **call-context** property being evaluated.

Thus an MRE for a context-sensitivity false positive must retain:

- Two call sites with differing input states.
- The shared helper/summary chain causing data to merge.
- The dereference site that ought to be safe.
- Analyzer configuration capable of reproducing the original warning.

### A Proper Reduction Might Be 15 Lines, Not 2 Lines

Minimality should be measured by **remaining necessary analysis conditions**, not just line count. A 2-line snippet triggering a different NPE does not explain why the original warning appeared.

## 16. Taint HTTP → SQL: MRE Must Preserve Source, Propagation, and Sink

An example **intentionally illustrating an unsafe pattern**, requiring a JDBC environment to run:

```java
// request.getParameter("q") illustrates an HTTP source.
String queryValue = request.getParameter("q");
String sql = "SELECT id FROM products WHERE name = '"
    + queryValue + "'";
java.sql.Statement statement = connection.createStatement();
statement.executeQuery(sql);
```

A SQL injection warning must show a **data path** from `getParameter` to the **SQL syntax** executed by `executeQuery`. A taint-rule MRE might not need a live database if the analyzer only checks source→sink patterns on source/bytecode; however, verifying runtime/JDBC behavior requires a controlled DB/driver environment.

### Keeping the Right Sink Kind and Value Kind

Fixed version:

```java
static void queryByName(java.sql.Connection connection, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT id FROM products WHERE name = ?")) {
        statement.setString(1, name);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                rows.getLong(1);
            }
        }
    }
}
```

The key testing point is that **data values are bound** via the API rather than concatenated into SQL text. Tests should separate:

- **Data regions:** special characters in product names must be treated as data values.
- **Query structure:** client-selected table/column names need separate allowlisting; placeholders do not replace SQL identifiers.
- **Authorization:** an injection-safe query does not prove the user is authorized to view the results.

You do not need live exploit strings or production databases to verify the risk; a unit test verifying query construction and an integration test on a test DB with dummy data usually suffice. **Do not conclude false positive just because the app threw no exception**: injection can alter query results without throwing errors.

### Distinguishing Two Objectives

| Objective | Oracle | Environment Needed |
| --- | --- | --- |
| Reproduce taint finding | Rule detects source→sink | Analyzer + framework/library model |
| Prove query is parameterized | `prepareStatement` API and binding called properly | Unit/integration test or API review |
| Prove authorization control | User A cannot view User B's data | Integration test with identity/authorization |

## 17. Resource Leaks: Must Preserve Exception Paths and Closing Responsibility

Example:

```java
static byte[] readAll(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream in =
        java.nio.file.Files.newInputStream(path);
    return in.readAllBytes(); // Not closing in: risk of leak.
}
```

To fix using the language construct:

```java
static byte[] readAllSafely(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
             java.nio.file.Files.newInputStream(path)) {
        return in.readAllBytes();
    }
}
```

For resource leaks, the **MRE must not drop exception paths**, because resources often leak when intermediate steps throw. A test checking only returned bytes does not prove the stream closed on all exits.

### Lifecycle Testing with Fakes

You can create a fake `InputStream` recording `close()` call counts, allowing both a successful read path and a read path throwing `IOException`; then assert `close` was called in both scenarios. Faithfully simulate `InputStream`'s contract and pair with real integration tests if libraries behave specially.

**Note:** `try-with-resources` guarantees calling `close` upon leaving scope per Java semantics, yet `close` itself can throw exceptions; a test should distinguish **attempted close** from **complete release of non-JVM OS resources**.

## 18. Concurrency: Making Tests Less Accidental

A data-race warning may depend on thread scheduling. Tests calling a method a few thousand times with `Thread.sleep` sometimes still pass even when a bug is real.

Non-atomic example:

```java
final class PlainCounter {
    int value;
    void increment() {
        value++;
    }
}
```

`value++` corresponds to read–compute–write, which can suffer **lost updates** if multiple threads access the same object without synchronization. Under the Java Memory Model, unsynchronized tests are also subject to visibility/happens-before effects; outcomes depend on execution order.

### Do Not Leave Scheduling to Luck

If the goal is demonstrating lost update via **separated read–write steps**, you can use an **experimental model** intentionally splitting the steps:

```java
final class SplitCounter {
    int value;

    int read() {
        return value;
    }

    void write(int next) {
        value = next;
    }
}

// Simulates a valid interleaved schedule of two threads:
SplitCounter c = new SplitCounter();
int readByA = c.read(); // 0
int readByB = c.read(); // 0
c.write(readByA + 1);
c.write(readByB + 1);
System.out.println(c.value); // 1 instead of 2
```

This **models one interleaving**, not a test that inherently proves all schedules of `value++`; it simply makes the lost-update mechanism clear and reproducible. In real tests, `CountDownLatch`/`CyclicBarrier` can coordinate steps in **code designed for testability**, enforcing timeouts and avoiding suite deadlocks. If the bug mechanism relies on actual compiler/JIT behavior, note clearly where splitting methods changed the code.

For the fix:

```java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger(0);

counter.incrementAndGet();
```

`AtomicInteger` provides atomic increments within its API scope; tests should verify the **required concurrent behavior**, not just single-threaded execution.

## 19. Environment Details That Must Not Be “Minimized” Away

In Java static analysis, many conclusions depend on:

| Factor | Example Distortion If Dropped | How to Preserve in MRE |
| --- | --- | --- |
| JDK/`--release` | Changes APIs, bytecode, or checker semantics | Record JDK and compiler flags |
| Classpath/module path | Loses interfaces, annotations, or implementations | Keep minimal dependencies and versions |
| Annotation processors | Loses generated mappers/contracts | Keep processor config and outputs |
| Framework models | Misses HTTP sources, callbacks, or lifecycles | Keep endpoint/framework shims with accurate semantics |
| Runtime config | Path only runs under a profile/feature flag | Record profile and condition values |
| Locale/timezone | String processing and time data change | Pass `Locale`/`Clock` explicitly in tests |
| File/DB/network | Exceptions and external state appear only at runtime | Use isolated fixtures or appropriate testcontainers/mocked boundaries |
| Concurrency | Scheduler/locks govern error path | Describe schedule, race preconditions, and sync |

An **overly optimistic stub** of a library can turn a real bug into “safe”. An overly conservative stub can cause warnings that the real dependency never triggers. When replacing a library with a fake, state **which contracts the fake preserves**.

## 20. Using `javac`, `java`, and `javap` When Verifying Java

For the standalone MRE in Section 10:

```bash
javac MinimalReproLab.java
java MinimalReproLab
javap -c -p MinimalReproLab
```

`javap` shows bytecode instructions, such as `invokevirtual` for calling `String.length()`; however, **inspecting bytecode does not perform static analysis**. A bytecode analyzer needs its own classpath, rule set, and models.

When IDE differs from CI, record:

```bash
java -version
javac -version
```

With Maven:

```bash
mvn test
```

With Gradle:

```bash
./gradlew test
```

On Windows use `gradlew.bat test` if the project provides the wrapper. These commands are **examples of self-verification in a configured project**, not commands already executed for this lesson; Maven/Gradle require proper plugins, dependencies, and source sets.

### What Else Is Needed to Reproduce a Static Rule?

No single command reproduces every rule. You need to know:

1. Analyzer name and version (SpotBugs, PMD, Error Prone, platform rule plugins…).
2. Rule ID, severity, suppression config.
3. Whether the tool reads source, bytecode, or both.
4. JDK/classpath, target, generated code, recognized annotations.
5. Input artifact and the exact task/CLI invocation for the **version in use**.

**Never invent a rule ID or CLI command** just to make an MRE write-up look complete. Record the verified route from the project or that version's official documentation.

## 21. Tests Should Cover at Least Three Case Groups

For a string-processing function:

```java
static int lengthOrZero(String input) {
    return input == null ? 0 : input.trim().length();
}
```

### Group 1 — Error/Boundary Paths Detected

- `null`.
- Empty string.
- Whitespace-only string.
- Inputs triggering rare branches or exceptions.

### Group 2 — Normal Paths

- Short string.
- String with leading/trailing whitespace.
- Unicode with length semantics **per Java `String`** (UTF-16 code units).
- Long inputs within business limits.

### Group 3 — Paths That Must Not Regress After the Fix

- Other callers using the same helper.
- Non-null data must preserve the old contract.
- Do not unintentionally alter side effects, permissions, transactions, or resource ownership.

**A fix must not only remove the bug**, but also avoid regressions on previously working paths.

### A Detail on `String.length()`

`String.length()` returns the **number of UTF-16 code units**, not necessarily “user-perceived characters”. If the function's contract specifies grapheme clusters, tests need appropriate Unicode/segmentation rules. The MRE must reflect the **actual property under test**, not a vague notion of “length”.

## 22. Test Table Using Equivalence Partitioning and Boundary Values

Suppose the business contract is: positive integer ID in the range 1 to 9999.

```java
static int parseId(String raw) {
    if (raw == null || !raw.matches("[1-9][0-9]{0,3}")) {
        throw new IllegalArgumentException("Invalid ID");
    }
    return Integer.parseInt(raw);
}
```

| Partition | Input | Expected |
| --- | --- | --- |
| Minimum valid | `"1"` | 1 |
| Maximum valid | `"9999"` | 9999 |
| Invalid: null | `null` | `IllegalArgumentException` |
| Invalid: zero | `"0"` | `IllegalArgumentException` |
| Invalid: negative | `"-1"` | `IllegalArgumentException` |
| Invalid: above upper bound | `"10000"` | `IllegalArgumentException` |
| Invalid: letters | `"abc"` | `IllegalArgumentException` |
| Invalid: whitespace | `" 2 "` | `IllegalArgumentException` per stated contract |

In this code, regex-accepted values have at most 4 digits starting with 1–9, so `Integer.parseInt` never overflows. Do not copy this regex to an ID with a different range or change the numeric type while assuming the property still holds.

For array-bounds rules, tabulate `index = -1, 0, length-1, length`; for division, test denominator `0` and `int` boundaries; for nullness, test `null` along with bypass branches. **Boundary values catch more mistakes than testing only “pretty” inputs.**

## 23. Parameterized Tests and Property-Based Tests

With JUnit Jupiter, multiple cases can be grouped:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

final class ParseIdTest {
    @ParameterizedTest
    @CsvSource({
        "1, 1",
        "12, 12",
        "9999, 9999"
    })
    void acceptsValidIds(String raw, int expected) {
        assertEquals(expected, parseId(raw));
    }
}
```

This example is a **test snippet**, requiring the JUnit Jupiter Params dependency and an accessible `parseId` method in a real fixture. It is not a standalone runnable file without an enclosing class or proper imports.

### Property-Based Testing

Rather than listing a few inputs, a property can state:

```text
For every non-null string raw accepted by parseId:
  1 <= parseId(raw) <= 9999
```

A property-based testing framework (such as jqwik or an equivalent tool if used by the project) can generate many inputs and **shrink counterexamples** when a property fails. Still, property-based testing needs **generators, value domains, and a sound oracle**; it does not automatically prove every Java/JVM state or environment.

### Metamorphic Testing

If a normalization is designed to be idempotent, you can test:

```text
normalize(normalize(x)) == normalize(x)
```

However, this holds only if the **normalization specification** actually demands idempotence, and comparisons properly account for null/types. Never invent properties and treat passing tests as proof of business requirements.

## 24. Mutation Testing: Does the Test Suite Actually Catch Bugs?

One way to evaluate regression test strength is **mutation testing**: intentionally introducing small code changes to see if tests catch them:

| Hypothetical Mutation | Which Test Must Fail? |
| --- | --- |
| Delete `input == null` check | Null-input test |
| Change `<= 0` to `< 0` | Zero-value test |
| Change boundary `9999` to `10000` | Max and out-of-bounds tests |
| Delete `close()` / drop try-with-resources | Resource-lifecycle test |
| Replace SQL binding with string concatenation | Query-structure and taint tests |
| Remove authorization branch | Unauthorized-user test |

Not every surviving mutant means bad tests: the mutation might not alter contract behavior, or the code may be unreachable. Conversely, “killing” many mutants does not guarantee covering security bugs outside the model.

Mutation testing helps verify a practical question: **“If the bug comes back, will a test fail?”**

## 25. When to Use Mocks, Fakes, Stubs, or Integration Tests?

| Type | When Useful | Risks |
| --- | --- | --- |
| **Pure Java unit test** | Internal logic, nullness, bounds, overflow | Misses frameworks/interceptors/runtime dependencies |
| **Fixed-response stub** | Testing caller branches and exceptional outcomes | May assume wrong library contract |
| **Stateful fake** | Testing resource ownership, repository behavior, callbacks | May differ from real DB/JDBC or thread semantics |
| **Interaction mock** | Checking which API was called with what arguments | “Function called” does not prove downstream executes rightly |
| **Integration test** | Verifying HTTP binding, JDBC, DI, authorization, transactions | Slower, depends on fixtures/environment |
| **Analyzer fixture test** | Checking rule flags buggy code and stays silent on safe code | Results depend on version/tool configuration |

### Avoid Mocking Away the Very Bug Under Investigation

If a finding involves a JDBC driver misusing `PreparedStatement`, a mock returning success unconditionally can **erase the condition needing reproduction**. If a bug stems from a Spring proxy failing to intercept a `this.method()` call, a unit test invoking the method directly fails to exercise the production path.

Choose the **lowest test level that still preserves the factor driving the phenomenon**, rather than forcing unit tests at any cost.

## 26. Minimizing Data Without Exposing Sensitive Information

Enterprise MREs often start from production data: requests, logs, payloads, DB tables, URLs, or stack traces. Before sharing with others:

1. Replace real tokens/credentials with dummy values; keep secrets out of source/test logs.
2. Replace personal data with synthetic fixtures while preserving **length, encoding format, nullness, Unicode characters, or structural shape** if they govern the bug.
3. Replace sensitive internal hostnames/paths with placeholders, keeping network topology/protocol type if needed.
4. Never run tests with write/delete side effects outside isolated environments.
5. Document what was replaced and **which conditions remain representative**.

If a bug involves multi-byte encoding, replacing the payload with `"abc"` may erase the bug. A harmless fixture sharing the same encoding traits or size boundary is usually appropriate.

## 27. When the Warning Is a False Positive: The MRE Must Preserve the Warning Too

Suppose the analyzer warns of a possible NPE:

```java
static String choose(boolean enabled, String maybeNull) {
    if (enabled) {
        return "fallback";
    }
    if (maybeNull == null) {
        return "empty";
    }
    return maybeNull;
}

static int length(boolean enabled, String maybeNull) {
    return choose(enabled, maybeNull).length();
}
```

On every normal completion path of `choose`, the result is non-null. An analyzer lacking path sensitivity or accurate summaries **may** emit a false positive. If the MRE loses the warning once extracted from the framework, investigate:

- Is the rule analyzing the MRE, or did the new file fall outside scope?
- Does it require two call sites to merge states?
- Source vs. bytecode differences?
- Did nullness/default annotations or dependencies vanish?
- Does the detector have interprocedural size/depth thresholds?

**Never** claim “false positive proved” simply because reducing made the warning vanish: the MRE may have **lost the analyzer's trigger condition**.

### Concluding False Positive Requires Two Pieces of Evidence

1. **The warning is genuinely reproduced** in the stated environment/conditions.
2. **Reasoning or testing confirms** the reported dangerous path is infeasible under program semantics and the evaluated scope.

With only (1), the finding may be true. With only (2) while the warning vanished due to a build change, you cannot be sure it is the same issue as the original finding.

## 28. When Reproduction Fails: Ask the Right Questions Before Giving Up

| Symptom | Hypotheses to Check |
| --- | --- |
| Rule does not run in MRE | Source sets, rule sets, analyzer plugins, file exclusions |
| Java does not compile | Missing classpath, module exports, source level, generated code |
| Warning disappears after inlining | Context sensitivity, method summaries, or interprocedural depth |
| Bug appears only in CI | JDK, bytecode, dependencies, cache, profile, path/OS case-sensitivity |
| Test fails only intermittently | Races, clock, randomness, external state, shared fixtures |
| SQL/security finding vanishes | Missing source/sink models, lost framework bindings, or library versions |
| Runtime NPE does not occur | Wrong input, guards, swallowed exceptions, different method target |
| Results differ after dependency upgrade | API contracts, annotations, class loaders, analyzer support |

A failed reproduction attempt should be recorded as **“not reproduced under configuration X”**, not jumped to “bug does not exist”. A two-module MRE or integration fixture may be required because a single standalone Java file cannot retain the mechanism.

## 29. Evidence to Attach When Filing a Ticket or Pull Request

A useful investigation sheet:

```text
Finding ID / rule:
Tool / version:
Original commit / method / line:
Original source-to-sink or call path:
Runtime environment / JDK:
Dependency and build conditions:

Minimal reproduction:
  Files / classes:
  Run or scan command:
  Input / assumptions:
  Expected:
  Actual:
  Reproduction frequency:

Root-cause hypothesis:
Confirmed by:
Fix:

Regression tests:
  Positive:
  Negative:
  Boundary:
  Integration (if required):

Static re-scan result:
Remaining uncertainty:
```

### Report Only What Has Been Verified

| Claim | Required Evidence |
| --- | --- |
| “Warning can be reproduced” | Scan command, matching rule ID and finding |
| “Runtime bug exists” | Input, stack trace, output/exception in a repeatable environment |
| “Bug fixed” | Red→green test and matching real usage paths |
| “Finding gone in fix” | Re-scan with same rule/scope and fixed code |
| “False positive” | Proof error path is infeasible, including relevant contracts |
| “Inconclusive” | List of missing facts: dependencies, environment, solver, scope |

If the work was only authoring/reviewing learning material, **never write** “compiled Java” or “ran JUnit” unless those steps were actually performed. In this content workflow, commands serve solely as practice guidance for learners.

## 30. Integrating Tests and Analyzers into Build, IDE, and CI

The goal is not solving once, but erecting **guardrails against recurrence**:

### In the IDE

- Follow call hierarchies and dataflow traces from warnings.
- Write small MREs in the project's test/sandbox area.
- Run tests on both failing cases and safe controls.
- Ensure the IDE uses the same JDK, classpath, and annotation support as the build.

### In the Build

- Place regression tests in the right source sets.
- Run the static checkers/rules used to detect the issue.
- Do not rely on stale caches when comparing before/after; clarify which input artifacts were actually scanned.
- For bytecode tools, verify class files come from the intended commit and compiler version.

### In CI

- Run deterministic unit tests routinely; run integration tests as appropriate.
- Archive static analyzer reports, artifact/test results, and JDK/tool versions.
- Manage warning baselines, suppressions, and quality gates with review.
- Separate **“test failed”**, **“scanner incomplete”**, and **“no findings”** into distinct reporting states.
- When fixing security issues, keep tests protecting sink mechanisms alongside authorization checks as needed.

A regression test suite may pass in CI while another warning persists; or the analyzer may time out without returning complete results. Pipelines should clearly display **analysis completion**, never treating skipped tasks as quality passes.

## 31. Evaluating MRE Quality with a Checklist

| Question | Passing Criterion |
| --- | --- |
| Commit and rule ID included? | Others know which finding is investigated |
| Command/run config included? | Tool and runtime inputs can be recreated |
| Expected vs. actual stated? | Separates observed outcome from expectation |
| Path conditions preserved? | Relevant branches/guards were not accidentally deleted |
| Heap/alias constraints preserved? | Bug-causing write/read path unchanged |
| Library/framework semantics preserved? | Stubs/dependencies did not alter finding nature |
| Failing and safe cases included? | Not merely “trying to prove a bug” |
| Post-fix regression test included? | Returning bug will fail the test |
| Boundary/exception cases included? | Null, empty, overflow, resources/permissions as appropriate |
| Static re-scan included? | Finding verified on fixed code |
| Limitations documented? | No claims exceeding tested scope |
| No sensitive data exposed? | Synthetic fixtures; secrets absent from repo/logs |

**Note:** A checklist standardizes evidence, without replacing understanding of the specific rule. For rules requiring concurrency or reflection, extra test setups not listed in a general checklist may be necessary.

## 32. Applied Exercises

### Exercise A — Reducing NPE While Preserving Path Conditions

Given:

```java
static int evaluate(String text, boolean enabled) {
    int unused = 7;
    String title = "audit";
    if (!enabled) return unused;
    String normalized = text == null ? null : text.trim();
    System.out.println(title);
    return normalized.length();
}
```

1. Identify the sink, inputs, and path condition causing NPE.
2. Remove lines unnecessary for reproduction while preserving error-triggering conditions.
3. Write a failing test case and a safe test case.
4. If the goal is evaluating null tracking through `normalized`, why should you not collapse everything to `text.length()`?

### Exercise B — Writing Red–Green Tests

The contract requires `lengthOrZero(null) == 0`. Current code calls `input.length()` directly.

1. Write a test that **fails before the fix**.
2. Fix the code per contract.
3. Add tests for empty strings and non-null strings.
4. Re-run the analyzer and describe what to compare against the baseline.

### Exercise C — Aliasing

Using `Holder` in Section 14:

1. Sketch references to heap objects before/after `reset`.
2. Create two control cases: aliased and non-aliased.
3. Explain why dropping `second = first` can make the MRE stop representing the bug.
4. If an interprocedural detector warns inside `reset`, what changes when the function is inlined?

### Exercise D — Context Sensitivity and False Positives

Using `wrapper` in Section 15:

1. Why is `safe.length()` safe at runtime?
2. Where might a summary merging both calls emit `MAYBE_NULL`?
3. What is the minimum number of call sites to retain to test that hypothesis?
4. Why does “the warning disappeared after deleting the risky call” not prove the analyzer was wrong?

### Exercise E — Taint and Sink

Consider an HTTP parameter concatenated into SQL in a repository. Build an MRE:

1. Preserve source, service call, propagation, and sink.
2. Create a fixed version using `PreparedStatement` parameter binding.
3. Write tests verifying correct query results on valid data values.
4. State test limitations if a real DB driver/schema is absent.

### Exercise F — Resource Lifecycle

A method opens a stream, reads, and returns bytes without closing.

1. Identify normal and exceptional exit paths.
2. Write a fake stream recording `close`.
3. Use try-with-resources to fix.
4. Test both successful read and read throwing `IOException`.

### Exercise G — Concurrency

Two threads increment the same `int` via `value++`.

1. Explain non-atomic read–modify–write.
2. Draw a lost-update schedule.
3. Explain why 1,000 passing test runs **do not rule out a race**.
4. Propose an appropriate thread-safe fix and regression test.

### Exercise H — Designing Boundary Tests

For `parseId` in Section 22, fill out the test table covering null, empty, zero, negative, max 9999, over-max 10000, weird characters, and whitespace. Pick exact assertions for each case. Add one property every accepted input must satisfy.

### Exercise I — MRE Record for a Real Finding

Pick an existing Java finding in a project (or use the NPE in `MinimalReproLab`). Complete the Section 29 sheet and Section 31 checklist. Avoid exposing internal info or secrets; use synthetic fixtures. Conclude:

```text
Reproduced finding: yes / no / unknown
Reproduced runtime behavior: yes / no / not applicable
Verdict: true positive / false positive / needs investigation
Regression test: added / not yet
Analyzer re-scan: done / not yet
Remaining assumptions: ...
```

Only mark `done` when actually performed in the project; do not fabricate tools/rule IDs.

## 33. Common Mistakes

1. **“Seeing the warning in the IDE means I reproduced the bug.”** That reproduces the finding only, not runtime behavior.
2. **“Failing to write a failing test means false positive.”** Could be wrong inputs, wrong environment, or a hard-to-trigger path.
3. **“Smaller line count is always better for MREs.”** Removing branch/alias/framework conditions can make the example unrepresentative.
4. **“Deleting a call silenced the warning, so it is fixed.”** You may simply have removed the context used by the analyzer.
5. **“A test expecting the buggy exception is a good regression test.”** Only valid when that exception is the desired contract.
6. **“Every null input triggers NPE.”** Guards or conditional branches can avoid the dereference.
7. **“Testing one normal input is enough.”** Boundaries, controls, and exception paths are also needed.
8. **“Mock libraries always equal real libraries.”** They can alter contracts, callbacks, side effects, and environment.
9. **“Path normalization proves filesystem safety.”** Symlinks and race conditions may require separate analysis.
10. **“A prepared statement test proves all access policies are right.”** Injection and authorization are two separate properties.
11. **“Running many times with no race means no race exists.”** Scheduling does not guarantee hitting dangerous interleavings.
12. **“All static analyzers use the same rule set.”** Versions, plugins, and analysis scopes differ.
13. **“Fewer warnings after a fix always means safer code.”** The scanner might be disabled, timed out, or missing scope.
14. **“Killing one mutant means a comprehensive test suite.”** Check properties, coverage, and equivalent mutants.
15. **“Regression tests only need happy paths.”** Bugs often hide in nulls, boundaries, exceptions, and aliases.
16. **“No need to record JDK/dependencies.”** Those can change both bytecode and checker outcomes.
17. **“MREs should use raw production data.”** Protect secrets/personal data and preserve only necessary traits.
18. **“Symbolic execution SAT proves a real exploit.”** Verify models and runtime semantics.

## 34. Final Self-Check Questions

1. What are the three distinct goals of “reproducing a warning”, “reproducing a runtime bug”, and “reproducing reasoning”?
2. When is a single-Java-file example enough? When must frameworks/JARs/DBs be kept?
3. Why must commit, rule ID, JDK, and classpath be locked before reducing?
4. For an NPE at `text.length()`, which variables/branches define the error condition?
5. What must a delta-debugging oracle verify besides compilation?
6. How do backward slicing and forward slicing differ when tracing from HTTP source to SQL sink?
7. When does deleting a helper or inlining strip an MRE's ability to reproduce a context-sensitivity issue?
8. Why must exceptional exit paths be preserved for resource leaks?
9. How does a checker rule's “positive” test differ from a JUnit harness “pass”?
10. Why is `assertThrows(NPE)` an unsuitable regression test when the contract specifies null input is accepted?
11. Which properties must be preserved if a bug depends on two variables aliasing the same object?
12. How can a concurrency scenario be reproduced with better control, and what are the limits of schedule simulation?
13. When should you write integration tests instead of unit tests with mocks?
14. Why must safe cases be tested to prevent false positives or unintended regressions?
15. Does a warning disappearing after changing classpath prove the bug is fixed?
16. What details are needed for someone else to re-run a CI finding?
17. If an MRE needs production data, how do you protect sensitive info while keeping error-triggering traits?
18. When is “false positive” warranted, and when is “needs investigation” better?

**Key takeaway:** A static warning becomes truly useful only when turned into **reproducible evidence**. Lock environment and rule, locate the sink and path conditions, reduce while retaining decisive factors (control-flow, data-flow, aliasing, caller/context, libraries), verify **warnings** and **runtime behavior** separately, then write **red–green** tests alongside normal, boundary, and exception cases. After fixing, re-run the checker at consistent scope, archive the finding record, and document remaining unknowns. **A minimal MRE is not the shortest code; it is the smallest code that still tells the true story of the bug.**
