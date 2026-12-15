# Rapid API Prototyping in JShell and Promoting It to a Verified Program (Java 9+)

**JShell** is the JDK's REPL (Read–Eval–Print Loop) tool introduced in **Java 9**. It takes a Java expression, statement, or declaration, compiles and evaluates it immediately in an interactive session, and lets learners experiment with API calls without scaffolding an entire project. However, getting a few lines to run in JShell **does not mean** the behavior is verified, inputs are validated properly, or future edits will not break results.

This practice builds a complete workflow:

**State expectations → explore the API in JShell → reproduce via script → extract into a Java method with a clear contract → write automated checks → recompile and re-run on edits → integrate into the development pipeline.**

Examples use **`List.of`, `Stream.takeWhile`, and `Stream.dropWhile` (introduced in Java 9)** alongside `var` (Java 10) and `Stream.toList()` (Java 16) for concise code on **JDK 17 and newer**. Because this belongs to the **Integrated Practice** series, the focus is the skill of turning quick exploration into verifiable software rather than merely memorizing JShell commands. All APIs and practices shown remain applicable in modern Java.

## 1. When Does JShell Help, and When Is It Not Enough?

In real projects, understanding a new API can otherwise require creating a class, writing `main`, fixing imports, compiling, and running. JShell lets you test small hypotheses in a tight feedback loop:

```text
API hypothesis
    ↓
Enter a snippet in JShell
    ↓
Read the result or compiler/runtime error
    ↓
Try different inputs or conditions
    ↓
Keep the understood behavior
    ↓
Promote into source code + standalone tests
```

JShell shines for **discovering method signatures, testing small data transformations, checking return types, experimenting with Collections/Stream/Optional, and prototyping**. It does not replace unit tests, builds, resource management checks, concurrency verification, security reviews, or CI.

| Aspect | JShell | Java Program and Tests |
| --- | --- | --- |
| Unit of work | Individual snippet, expression, or declaration evaluated immediately | One or more source files with explicit packages, classes, and methods |
| State | Interactive REPL retains mutable variables and declarations | Each `java` run initializes a fresh process and state from source code |
| Imports | Includes default startup imports; users can add more | Must explicitly declare imports or fully qualified names in files |
| Behavior checks | Manual observation; easy to miss edge cases | Automated assertions, repeatable runs, fails loudly on regressions |
| Impact of errors | A failing snippet does not necessarily block subsequent snippets | Build or test failures halt the pipeline and block release |
| Artifacts to keep | Findings, useful snippets, and reproducible scripts when needed | Version-controlled source code, tests, and build configuration |

**Rule:** use JShell to explore; **never treat the final output of an interactive session as sufficient proof**. Any behavior worth protecting must become an automated test with defined inputs and expected outputs.

## 2. Practice Problem: Finding the Latency Prefix Before the First Alert

Suppose we have a chronological log of API call latencies (in milliseconds):

```text
[85, 92, 180, 75]
```

Choose an alert threshold of `150 ms`. Two distinct business questions arise:

1. **What latencies occurred in the contiguous prefix before the first alert?** Expected: `[85, 92]`; stop upon encountering `180` without including the trailing `75`.
2. **What was the first alert value?** Expected: `180`; if no reading reached the threshold, return no result (`Optional.empty()`).

Use this scenario to exercise two Java 9 APIs:

- `Stream.takeWhile(predicate)` keeps the **longest contiguous prefix** satisfying the predicate on an **ordered stream**.
- `Stream.dropWhile(predicate)` discards the contiguous prefix satisfying the predicate, keeping everything from the first non-matching element onward.
- `Stream.filter(predicate)` keeps **every element** matching the predicate, **without** stopping at the first alert.

These three calls look similar yet carry completely different semantics. On the sample data:

| Expression | Result | Meaning |
| --- | --- | --- |
| `takeWhile(ms -> ms < 150)` | `[85, 92]` | Compliant readings **before** the first alert |
| `dropWhile(ms -> ms < 150)` | `[180, 75]` | Remainder starting at the first alert |
| `dropWhile(...).findFirst()` | `Optional[180]` | The first alert, if any |
| `filter(ms -> ms < 150)` | `[85, 92, 75]` | Every reading below threshold across the entire log |

**Never equate a prefix with a filter.** Choosing `takeWhile` is only valid when order is meaningful and the question asks "up to the first event". If the question asks for "all calls meeting the SLA", `filter` is the right choice.

To make the implementation rock-solid, define the input contract explicitly:

- The list must not be `null`.
- Every latency reading must be a **nonnegative** integer, with no `null` elements.
- The threshold must be a **positive** integer.
- A latency **equal to** the threshold counts as an alert: the fast condition is `ms < threshold`, not `ms <= threshold`.
- The returned prefix list is unmodifiable; the method never mutates the source list.

These are the exact invariants to verify after prototyping, rather than testing only "happy" sample inputs.

## 3. Starting JShell and Observing an API

Verify you are on the right JDK:

```bash
java -version
javac -version
jshell --version
```

Start the REPL:

```bash
jshell
```

The prompt usually looks like `jshell>`; exact prompts, JDK versions, and variable feedback lines vary. At the prompt, enter sequentially:

```java
import java.util.*;
var readings = List.of(85, 92, 180, 75);
readings.stream().takeWhile(ms -> ms < 150).toList()
readings.stream().dropWhile(ms -> ms < 150).findFirst()
readings.stream().filter(ms -> ms < 150).toList()
```

These are **JShell snippets**, not a Java file with `main`. Standalone expressions do **not need semicolons** interactively; when moving to Java source files, use full standard Java syntax. JShell may also display synthetic scratch variables like `$3` or `$4` depending on snippet count and startup environment; **never rely on auto-generated scratch variable names in tests**.

Meaningful results:

```text
[85, 92]
Optional[180]
[85, 92, 75]
```

To avoid depending on JShell's automatic feedback formatting, print labeled lines:

```java
System.out.println("prefix=" + readings.stream().takeWhile(ms -> ms < 150).toList());
System.out.println("firstAlert=" + readings.stream().dropWhile(ms -> ms < 150).findFirst().orElse(-1));
System.out.println("filtered=" + readings.stream().filter(ms -> ms < 150).toList());
```

Once finished exploring, type `/exit` to quit.

### JShell control commands differ from Java code

Commands starting with `/` belong to the **JShell tool**, not the Java language:

| Command | When to Use |
| --- | --- |
| `/help` or `/help <command>` | Learn command syntax and configuration options |
| `/list` | View active snippets in the session to see current state |
| `/vars` | Inspect active variables and their current values |
| `/methods` | List declared methods |
| `/types` | View classes, interfaces, enums, or records defined in the session |
| `/edit <name>` | Open an editor to modify a snippet (environment-dependent) |
| `/drop <name>` | Delete an active declaration or snippet |
| `/save snippets.jsh` | Save active snippets to a script file |
| `/save -history session.jsh` | Save session history for later review |
| `/open snippets.jsh` | Load and execute a script inside the session |
| `/reset` | Clear session snippet state to start fresh |
| `/exit` | Exit JShell |

JShell permits incremental variable and method declarations, so a snippet can **accidentally reuse stale definitions**. Before treating an experiment as reproducible, start a clean session and replay all imports and relevant snippets. Use `/list` to distinguish active definitions from commands merely sitting in history.

Another crucial distinction: `/save` does not "export a runnable Java class". A `.jsh` file is a **JShell script**; to ship an application, reorganize the code into proper classes, methods, imports, packages, and tests. When reviewing scripts saved from a REPL session, check for synthetic variables and implicit startup imports before reusing them.

## 4. Turning Exploration into a Reproducible JShell Script

Create directory `jshell-to-program`. Inside it, create `explore.jsh` with this **complete content**:

```java
import java.util.*;
var readings = List.of(85, 92, 180, 75);
System.out.println("prefix=" + readings.stream().takeWhile(ms -> ms < 150).toList());
System.out.println("firstAlert=" + readings.stream().dropWhile(ms -> ms < 150).findFirst().orElse(-1));
System.out.println("filtered=" + readings.stream().filter(ms -> ms < 150).toList());
/exit
```

This block uses `java` syntax highlighting because the main lines are Java snippets, yet **the `/exit` line is a JShell command**, not Java syntax. Never pass a `.jsh` file to `javac` as a class, and do not treat it as a standalone Java program.

Run from the directory containing the file:

```bash
jshell --feedback silent explore.jsh
```

**Actual stdout from the print statements in the script** (verified on OpenJDK 21):

```text
prefix=[85, 92]
firstAlert=180
filtered=[85, 92, 75]
```

`--feedback silent` suppresses JShell's prompt chatter so labeled results are clean to inspect. The script ends with `/exit` so the tool terminates in batch runs; if you want to `/open explore.jsh` inside an interactive session **without exiting**, create a variant without `/exit`.

**Why is a script helpful yet still not an automated test?** It demonstrates three results on one fixed input, without asserting anything that would fail a build on wrong output. Nor does it test empty lists, threshold boundaries, invalid inputs, or immutability. Next, we encode the contract and tests in Java.

## 5. Verifying Exact Java Version Requirements Before Copying Code

Although JShell and the core APIs arrived in Java 9, not every construct in our snippet is supported on Java 9:

| Feature | Available Since | Role in Example |
| --- | --- | --- |
| `jshell` | JDK 9 | Interactive Java REPL |
| `List.of(...)` | Java 9 | Creates an ordered, **unmodifiable**, null-rejecting list |
| `Stream.takeWhile(...)` | Java 9 | Takes matching prefix of an ordered stream |
| `Stream.dropWhile(...)` | Java 9 | Drops matching prefix of an ordered stream |
| `var` for local variables | Java 10 | Infers local variable type for `readings` |
| `Stream.toList()` | Java 16 | Collects results into an **unmodifiable** list |
| `Stream.findFirst()` | `Stream.findFirst()` since Java 8 | Represents found vs. absent alert |
| `Objects.requireNonNull(...)` | Java 7 | Checks non-null list argument |

The program and tests below require **Java 17+**, so they must not be claimed compatible with `--release 9`. If a project truly targets Java 9 at runtime, remove post-Java-9 syntax/APIs and verify with `javac --release 9` rather than merely editing documentation notes.

Also avoid confusing `List.of` with `Arrays.asList` or `new ArrayList`. `List.of` creates an unmodifiable list that rejects `null`; `Stream.toList()` likewise returns an unmodifiable list. When callers need a mutable list, explicitly wrap with `new ArrayList<>(...)` instead of calling `add` on an unmodifiable result.

## 6. Moving from Snippets to a Java API with a Clear Contract

Save **`ApiFromShell.java`** inside `jshell-to-program` alongside `explore.jsh`. The code below is a **standalone compilable program** free of JShell scratch state:

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class ApiFromShell {
    private ApiFromShell() { }

    /**
     * Return readings before the first threshold violation.
     * Input values must be nonnegative and non-null.
     */
    public static List<Integer> leadingFast(List<Integer> readings, int threshold) {
        validate(readings, threshold);
        return readings.stream().takeWhile(ms -> ms < threshold).toList();
    }

    /** Return the first reading at or above the threshold, if any. */
    public static Optional<Integer> firstAlert(List<Integer> readings, int threshold) {
        validate(readings, threshold);
        return readings.stream().dropWhile(ms -> ms < threshold).findFirst();
    }

    private static void validate(List<Integer> readings, int threshold) {
        Objects.requireNonNull(readings, "readings");
        if (threshold <= 0) {
            throw new IllegalArgumentException("threshold must be positive");
        }
        if (readings.stream().anyMatch(ms -> ms == null || ms < 0)) {
            throw new IllegalArgumentException("readings must be nonnegative");
        }
    }

    public static void main(String[] args) {
        List<Integer> readings = List.of(85, 92, 180, 75);
        System.out.println("prefix=" + leadingFast(readings, 150));
        System.out.println("firstAlert=" + firstAlert(readings, 150).orElse(-1));
        System.out.println("filtered=" +
                readings.stream().filter(ms -> ms < 150).toList());
    }
}
```

Here we transform **one exploratory snippet** into **two well-named functions with explicit contracts**:

- `leadingFast(readings, threshold)` receives readings and threshold as parameters rather than reading a global JShell variable. Given `List.of(85,92,180,75)` and threshold `150`, it returns `[85,92]`.
- `firstAlert(readings, threshold)` returns `Optional<Integer>` instead of a sentinel `-1` in the API. When no alert exists, `Optional.empty()` explicitly models absence.
- `validate` centralizes boundary validation instead of scattering duplicate checks across callers. Negative latencies are rejected rather than silently treated as "fast".
- `main` acts solely as a **manual demo** displaying sample output. The core methods are directly callable from tests and application code.

In `main`, `.orElse(-1)` only formats a readable demo integer; **do not** change `firstAlert`'s return type from `Optional<Integer>` to `int`. Returning a sentinel `-1` across a real codebase makes it easy for callers to overlook the missing-value case.

### Why `takeWhile` instead of `filter`?

Read both in domain terms:

- `takeWhile(ms -> ms < threshold)`: "keep readings still meeting the goal **up until just before the first failure**".
- `filter(ms -> ms < threshold)`: "keep **every** reading meeting the goal across the entire history".
- `dropWhile(ms -> ms < threshold).findFirst()`: "skip initially compliant readings; return the first non-compliant event".

The contrast becomes obvious whenever a healthy value like `75` follows an alert. If inputs were stored in a `HashSet` or any **unordered stream**, the prefix contract no longer matches `List.stream()`; `takeWhile`/`dropWhile` on unordered streams have different semantics and will not yield chronological prefixes. **Inputs must preserve encounter order**; here we use `List`.

`takeWhile`/`dropWhile` on **ordered parallel streams** can also incur synchronization overhead to preserve encounter order; for chronological prefix checks, prefer ordered sources with sequential pipelines unless benchmarks justify parallelizing.

## 7. Writing Automated Verification Without External Libraries

A solid lab tests more than the happy path printing `OK`. Create a second file **`ApiFromShellTest.java`** beside `ApiFromShell.java`. This is a **standalone Java test harness** throwing `AssertionError` on mismatch; it runs out of the box on JDK 17+ without downloading JUnit.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class ApiFromShellTest {
    private static int passed;

    private static void equal(Object actual, Object expected, String caseName) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(caseName + ": expected=" + expected +
                    " actual=" + actual);
        }
        passed++;
    }

    private static void throwsType(Class<? extends Throwable> expected,
                                   Runnable action, String caseName) {
        try {
            action.run();
        } catch (Throwable error) {
            if (expected.isInstance(error)) {
                passed++;
                return;
            }
            throw new AssertionError(caseName + ": wrong exception", error);
        }
        throw new AssertionError(caseName + ": no exception");
    }

    public static void main(String[] args) {
        var sample = List.of(85, 92, 180, 75);
        equal(ApiFromShell.leadingFast(sample, 150),
                List.of(85, 92), "stop at first alert");
        equal(ApiFromShell.firstAlert(sample, 150),
                Optional.of(180), "find first alert");
        equal(ApiFromShell.leadingFast(List.of(), 150),
                List.of(), "empty input");
        equal(ApiFromShell.firstAlert(List.of(10, 20), 150),
                Optional.empty(), "no alert");
        equal(ApiFromShell.leadingFast(List.of(150, 10), 150),
                List.of(), "boundary is alert");
        equal(ApiFromShell.firstAlert(List.of(150, 10), 150),
                Optional.of(150), "boundary first alert");
        throwsType(IllegalArgumentException.class,
                () -> ApiFromShell.leadingFast(sample, 0), "bad threshold");
        throwsType(NullPointerException.class,
                () -> ApiFromShell.leadingFast(null, 150), "null list");
        throwsType(IllegalArgumentException.class,
                () -> ApiFromShell.firstAlert(Arrays.asList(1, null), 150),
                "null reading");
        throwsType(UnsupportedOperationException.class,
                () -> ApiFromShell.leadingFast(sample, 150).add(10),
                "unmodifiable result");
        System.out.println("testsPassed=" + passed);
    }
}
```

**These are 10 independent checks**, grouped by intent:

| Category | Check | What It Protects |
| --- | --- | --- |
| Normal path | Prefix `[85,92]` | Stops at first alert |
| Normal path | Returns `Optional.of(180)` | Returns exact alert event |
| Edge case | Empty list | No failure when data is empty |
| Edge case | All below threshold | Alert result is `Optional.empty()` |
| Boundary | `150` equals threshold, empty prefix | Condition is `<`, not `<=` |
| Boundary | `150` equals threshold, alert is 150 | Value at threshold counts as alert |
| Invalid input | Zero threshold | Rejected via `IllegalArgumentException` |
| Invalid input | `null` list | Rejected via `NullPointerException` |
| Invalid input | `null` element | Rejected instead of treated as valid reading |
| Return contract | Calling `add(10)` on returned list | List returned by `Stream.toList()` is unmodifiable |

The test helpers compare values with `Objects.equals`, **never `==` on two lists**. `throwsType` checks that the exception **matches the expected type**. On any failure, `AssertionError` aborts execution with a non-zero exit status instead of silently reporting success.

We import `Arrays` specifically to construct a list containing `null` via `Arrays.asList(1, null)`. We cannot use `List.of(1, null)` there because **`List.of` throws `NullPointerException` during list creation**, before the target API is even invoked.

## 8. Compiling, Running, and Comparing Stdout

From `jshell-to-program` containing `explore.jsh`, `ApiFromShell.java`, and `ApiFromShellTest.java`, run:

```bash
javac -encoding UTF-8 ApiFromShell.java ApiFromShellTest.java
java ApiFromShell
java ApiFromShellTest
```

**Stdout from `java ApiFromShell` (compiled and run on OpenJDK 21):**

```text
prefix=[85, 92]
firstAlert=180
filtered=[85, 92, 75]
```

**Stdout from `java ApiFromShellTest`:**

```text
testsPassed=10
```

All three JShell findings match the Java program, and even more importantly, **the automated tests lock down edge cases, invalid inputs, and return-value guarantees**. Whenever you modify the methods later, re-run the test suite to catch unintended regressions.

**Handling failure status:** if `javac` fails, never run stale `.class` files and assume the new edit passed QA. Configure your build tool or CI pipeline with ordered `compile → test` stages that halt on failure. In shells supporting it, chain with `&&`; in **Windows PowerShell 5.1**, run commands sequentially and inspect `$LASTEXITCODE`, since that shell lacks `&&` chaining found in Bash or newer PowerShell. In real projects, Maven, Gradle, or CI handles fail-fast execution cleanly.

Notice that our test harness throws `AssertionError` **directly**, unlike Java's `assert expression;` statement. `assert` is disabled by default unless `java` is invoked with `-ea`. When using `assert`, make sure assertions are explicitly enabled in your test runner so checks aren't skipped silently. Production frameworks like **JUnit Jupiter** add CI reporting, test fixtures, and parameterized tests, though this lab requires only the standard JDK.

### Verifying that tests actually catch bugs

A helpful discipline: **introduce a temporary fault and revert it**. Change `ms < threshold` to `ms <= threshold`, recompile, and run the tests. Both boundary checks at `150` must fail. Restore `<`, re-run, and confirm all 10 checks pass again. Never commit the temporary fault.

Likewise, if `takeWhile` were accidentally replaced with `filter`, the `[85,92,180,75]` test immediately catches it because `[85,92,75]` does not equal `[85,92]`. That is why our sample intentionally places a **healthy value after the alert**—testing only `[85,92,180]` would let both `filter` and `takeWhile` return `[85,92]`, hiding the wrong API choice.

## 9. From Manual Experiments to High-Quality Verification

Apply this short checklist to every newly explored API:

1. **State the hypothesis in domain terms.** E.g., "collect latencies prior to the first alert", not merely "use streams".
2. **Design a minimal readable example.** Include a case that distinguishes closely related APIs.
3. **Probe in JShell.** Observe signatures, values, return types, and edge behaviors.
4. **Test boundaries in JShell.** Empty inputs, `null`, exact thresholds, negative numbers, altered ordering.
5. **Confirm the JDK version.** Note which Java release introduced each API; never use Java 16 code while advertising `--release 9`.
6. **Move logic into methods with clear names and contracts.** Eliminate `$1` scratch vars, mutable REPL state, and implicit imports.
7. **Write unit tests with expected outputs.** Verify happy paths, absence, invalid inputs, and key semantic invariants.
8. **Compile and run cleanly.** Use `javac` or your build tool, run app and tests separately, and fail fast on build errors.
9. **Automate in CI.** Version-control sources, tests, and dependencies; never rely on REPL scripts as your regression suite.
10. **Document subtle API choices near the code.** Where APIs are easily confused (such as `takeWhile` vs. `filter`), explain why in Javadoc/comments and tests.

This workflow applies equally when exploring `Map.of`, `Optional.stream()`, `Objects.requireNonNullElse`, `CompletableFuture`, or other JDK APIs. Prior to release, always test against the **actual JDK and dependency versions used in production**, not just your interactive REPL environment.

## 10. Common Pitfalls When Using JShell and Moving to Production Code

| Pitfall | Symptom | How to Avoid |
| --- | --- | --- |
| Treating JShell as a test suite | One manual run worked, so assuming the API is covered | Write repeatable assertions with explicit inputs and expected outputs |
| Relying on `$1` scratch vars or implicit imports | Pasted code fails to compile in `.java` files | Declare full imports, types, method signatures, and classes |
| Reusing stale REPL state | Snippet "works" only by calling an old leftover method | Use `/list`, `/reset`, or a clean JShell session to re-verify |
| Confusing `takeWhile` with `filter` | Trailing `75` leaks in after alert `180` | Test datasets containing matching values **after** a failing element |
| Using unordered streams for prefixes | Prefix output lacks chronological meaning | Require ordered sources like `List` and document the ordering contract |
| Using `>=` instead of `>`, or `<=` instead of `<` | Off-by-one bug right at the threshold | Add an exact-boundary test (`150`) |
| Using `List.of(null)` to test null-element handling | Fails during list construction before calling your API | Build inputs using a null-tolerant collection like `Arrays.asList` |
| Calling `add` on `Stream.toList()` results | `UnsupportedOperationException` | Enforce an unmodifiable contract or copy into `ArrayList` |
| Assuming `var` and `Stream.toList()` came from Java 9 | `javac --release 9` fails compilation | Track per-feature Java versions; require JDK 17+ for this sample |
| Using `/open` on a script containing `/exit` | Interactive session closes right after running the script | Omit `/exit` in scripts meant for `/open`; keep it for batch scripts |
| Omitting `-encoding UTF-8` | Non-ASCII text gets misread on some platforms | Match encoding between editor saves and compiler flags |
| Passing a `.jsh` file to `javac` | Syntax errors on `/` JShell commands | Run `.jsh` scripts with `jshell`, production code with `javac` |
| Running stale classes after `javac` fails | Old output prints, creating false confidence | Stop immediately on compile errors and use clean output directories |
| Using `assert` without `-ea` | Assertions are skipped at runtime | Use explicit throws or a test framework |
| Checking only stdout without exit code | Tool wrote errors to stderr and exited non-zero | Check stderr, exit codes, and test runner status |
| Pasting tokens, passwords, or real data into REPL | History/scripts may persist sensitive data | Use synthetic dummy data; never store secrets in REPL history/scripts |

**Protecting data in the REPL:** JShell runs real Java code inside a normal JVM process—it is not a security sandbox for untrusted snippets. Any snippet can access files, networks, and JVM APIs within process permissions. Do not run untrusted snippets just because they are short, and avoid testing against production data or secrets without proper authorization and safeguards. When exercising APIs with side effects (file writes, databases, HTTP calls), use synthetic test data, mocks, or isolated sandboxes.

## 11. Extension Exercises

**Exercise 1 — Another boundary.** In JShell, test `[30, 70, 100]` with threshold `100`; predict the outcome before running.  
**Suggested answer:** `leadingFast = [30,70]`; `firstAlert = Optional[100]` because hitting the threshold counts as an alert.

**Exercise 2 — All healthy readings.** Use `List.of(10, 20, 30)` with threshold `100`.  
**Answer:** prefix contains all three items; alert is `Optional.empty()`. Add automated tests for both methods.

**Exercise 3 — Wrong stream operator.** Temporarily swap `takeWhile` for `filter` and run the tests.  
**Answer:** the `[85,92,180,75]` prefix test fails because `filter` retains `75`.

**Exercise 4 — Input validation.** Add a test with negative input `List.of(10, -2, 5)`.  
**Answer:** the current API must throw `IllegalArgumentException`. Never treat negative latency as valid test data; per contract it is invalid input.

**Exercise 5 — Avoiding sentinel return codes.** Why does `firstAlert` return `Optional<Integer>` instead of `-1`?  
**Answer:** `Optional.empty()` explicitly signals "not found", forcing callers to handle absence. `-1` is used solely at the demo display boundary, never as the method's data contract.

**Exercise 6 — Java version compatibility.** Can the exact sample programs compile targeting Java 9?  
**Answer:** No. `var` arrived in Java 10 and `Stream.toList()` in Java 16. The code requires Java 17+, even though JShell and the three core APIs (`List.of`, `takeWhile`, `dropWhile`) debuted in Java 9.

**Exercise 7 — Build automation.** Add a build step executing `java ApiFromShellTest` after compilation, checking the exit code and failing the build on test failure.  
**Suggested answer:** use build-tool phases/tasks or CI steps rather than visually checking whether the terminal printed "passed".

## Current References

- [Oracle JDK 25 — Introduction to JShell](https://docs.oracle.com/en/java/javase/25/jshell/introduction-jshell.html): JShell as Java 9's REPL, purpose, and startup.
- [Oracle JDK 25 — JShell Scripts](https://docs.oracle.com/en/java/javase/25/jshell/scripts.html): creating, saving, `/open`, and executing `.jsh` files.
- [Oracle JDK 25 — The jshell Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jshell.html): execution options, feedback modes, startup scripts, and commands.
- [Oracle JDK 25 — Stream API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `takeWhile`, `dropWhile`, `filter`, `findFirst`, and `toList`.
- [Oracle JDK 25 — List API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `List.of`, ordering, immutability, and null handling.
- [Oracle JDK 25 — Optional API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): modeling optional results, `orElse`, and `isPresent`.
- [Dev.java — JShell Tool](https://dev.java/learn/jshell-tool/): practical guide to JShell in modern Java workflows.

**Key takeaway:** JShell answers "how might this API behave on a small example?", whereas a Java program with tests answers "what behavior do we commit to and re-verify after every change?". The vital step is not copying a working snippet, but **turning REPL discoveries into clear contracts, input validation, and repeatable automated checks**.
