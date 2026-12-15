# Reducing a Failing Example into a Minimal Reproducible Case (Java 15 and Modern Java)

> **Goal:** Turn a bug occurring in a large Java system into a **minimal reproducible example** (MRE; also known as a *minimal complete verifiable example*, MCVE) that others can compile, run, observe the **exact same failure signature**, and verify a fix against. This article belongs to Java 15 **Error Diagnostics**. It emphasizes workflows and Java/JDK APIs **still applicable in modern Java**; examples run standalone on **JDK 17+** with no external dependencies or specific test frameworks. Programs were compiled with `javac --release 17 -encoding UTF-8` and run on OpenJDK 24.

## 1. A "Real Bug" Is Not Yet a Good Reproducible Case

An incident report like the following is usually insufficient:

> "The order service occasionally returns HTTP 500. It failed on machine A; I attached the entire repository and thousands of log lines. Looks like the Stream API."

The problem: readers still do not know the **exact input**, **failing code path**, **JDK version**, **environment conditions**, **actual observation**, **expected outcome**, and **how to verify the bug remains after removing unrelated components**.

A good MRE answers:

1. **Minimal:** Contains as **little code, input, and dependencies as possible**, yet still reproduces the **exact same bug under study**. "Minimal" does not merely mean fewest lines: keep everything **required to reproduce the exact issue**.
2. **Reproducible:** Provides **clear steps** so others can re-run and observe the same failure under identical conditions.
3. **Complete:** Includes sufficient source, imports, test data, versions/dependencies, and commands; never forces readers to guess classes, databases, or internal secrets.
4. **Verifiable:** Measures **expected vs. actual** and confirms the **exact error type/code path**, not a different exception caused by stripping needed setup.
5. **Safe to share:** Contains no access tokens, passwords, PII, production connection strings, customer data, or internal-only artifacts.

An MRE is a **diagnostic instrument**. It strips away noise from UI, HTTP gateways, databases, logs, and deployments. It does not mean rewriting the product from scratch, nor can every bug be squeezed into a single file: sometimes real JVM/OS/thread-scheduling/network conditions **are an essential part of the MRE**.

## 2. From a Large Service Down to One Java Example: Illustration

Assume a data pipeline:

~~~text
HTTP POST /orders
    ↓
JSON parser
    ↓
validation/auth
    ↓
repository/query
    ↓
Stream<OrderLine>
    ↓
Collectors.toMap(...)
    ↓
response serialization
    ↓
HTTP 500
~~~

The original log shows:

~~~text
java.lang.IllegalStateException: Duplicate key SKU-7
    at java.base/java.util.stream.Collectors...
    at ...OrderService.calculate...
~~~

The root cause does not necessarily live in HTTP, the JSON parser, the database, or tokens. If stack traces and inputs show the same `sku` appearing twice, ask:

> "Does calling `Collectors.toMap(Line::sku, Line::quantity)` on two duplicate-key records reproduce **this exact `IllegalStateException`** when HTTP and the database are removed completely?"

If **yes**, a two-element example in `List.of(...)` is a far better MRE than a dataset of thousands of orders. If **no**, do not claim you have explained the bug; parsing, normalization, concurrency, or ordering may be the real trigger.

**Rule:** Reduce complexity **one factor at a time**, always re-running the **failure predicate** after each step. Keep a reduction step only if **the exact same failure still occurs**.

## 3. Define the Failure Predicate Before Deleting Code

Before trimming, write an explicit **reproduction criterion**. Example:

| Component | Value to Preserve |
| --- | --- |
| Trigger | Two lines sharing `sku="SKU-7"` |
| Failing API | Two-argument `Collectors.toMap(Line::sku, Line::quantity)` **without a merge function** |
| Actual | `IllegalStateException` during collection |
| Business expectation | Total quantity across the two lines should be 3 if policy permits merging |
| Positive control | One `SKU-7` line throws no exception |
| Negative/regression | With an appropriate merge policy, two lines no longer throw |

**Never use "nonzero process exit code" as your sole criterion.** An MRE missing a library can fail with `NoClassDefFoundError`, or broken parsing can throw `NumberFormatException`—both exit nonzero, yet **neither is the original bug**.

A failure signature can consist of:

- Exception class and **root cause**; e.g., `IllegalStateException`, `NullPointerException`, `ClassCastException`.
- Relevant method/code path, not necessarily exact **line numbers** (line numbers shift during reduction).
- Exception message **only when it is a stable contract**; many messages are implementation details and change across releases.
- Crucial input data or state, e.g., duplicate keys, timezone, locale, encoding.
- For logic bugs without exceptions: an **expected != actual** assertion, e.g., expected 2 but actual 1.
- For concurrency bugs: a **specific interleaving** producing wrong state, not merely "runs 1,000 times and occasionally fails".

The sharper your **failure predicate**, the less likely minimization will accidentally latch onto **an unrelated failure**.

## 4. A Reduction Workflow for Java Backends

<escape>1.</escape> **Capture the symptom:** record a concrete failure (stack trace, request shape, input structure, module, timestamp, JVM flags, Java vendor/version). Exclude sensitive data from bug reports.

<escape>2.</escape> **Establish a baseline reproducer:** run an existing command or test that reproduces the failure; save expected/actual and exit code. If intermittent, measure failure rate and conditions before editing code.

<escape>3.</escape> **Pin key environmental variables:** JDK, locale, timezone, charset, random seed, thread count, payload order, dependency versions. Pin **suspected** factors without assuming every machine matches yours.

<escape>4.</escape> **Isolate the failing entry point:** call the relevant method directly rather than booting the whole HTTP server, scheduler, or database if they are **not needed to preserve the bug**.

<escape>5.</escape> **Replace unrelated dependencies:** swap a repository for `List.of(...)`, network responses for byte arrays/fixtures, clocks for fixed inputs, and randomness for explicit seeds—**re-running the failure check** after each replacement.

<escape>6.</escape> **Reduce data first:** try dropping batches, records, fields, or properties. For duplicate keys, keep **two matching-key rows**; keep one row as a positive control.

<escape>7.</escape> **Reduce code:** remove logging, framework wiring, unrelated methods, wrapper classes, annotations, and unused dependencies. Avoid removing the logic, synchronization, or state causing the bug.

<escape>8.</escape> **Re-verify the failure signature:** same exception/root cause or same invariant violation. If the symptom changes, undo the last step or restore the missing factor.

<escape>9.</escape> **Add controls and regression tests:** the valid case must pass; the minimal failing case must fail before the fix and pass after. Never apply a fix before proving the MRE preserves the original bug.

<escape>10.</escape> **Package for others to run:** file names, Java version, compile/run commands, key output, inputs, expected/actual, platform constraints, and exactly what was stripped from the original system.

### Short Decision Diagram

~~~text
Start with an observed failure
          |
          v
  Define the failure predicate
          |
          v
  Remove one component / shrink input
          |
          v
  Re-run the exact failure predicate
          |
     +----+-----------------+
     |                      |
Same failure?         Lost / changed?
     |                      |
    Yes                     No
     |                      |
 Keep reduction       Restore needed piece
     |                      |
     +----> Repeat until no useful reduction remains
                         |
                         v
       MRE + control + environment + commands + output
~~~

**Do not turn minimization into "gut-feel deletion" without tests.** A tiny deletion can alter processing order, drop a lock, remove duplicate data, or change JIT optimizations, making the bug vanish.

## 5. First Standalone Example: `Collectors.toMap` Hitting a Duplicate Key

This is a pure data-driven bug—**deterministically reproducible** without databases, networking, threads, or randomness.

Create **`DuplicateKeyRepro.java`**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class DuplicateKeyRepro {
    record Line(String sku, int quantity) {}

    static Map<String, Integer> totals(List<Line> lines) {
        return lines.stream().collect(
                Collectors.toMap(Line::sku, Line::quantity));
    }

    public static void main(String[] args) {
        List<Line> input = args.length > 0 && args[0].equals("bad")
                ? List.of(new Line("SKU-7", 1), new Line("SKU-7", 2))
                : List.of(new Line("SKU-7", 1));

        Map<String, Integer> result = totals(input);
        System.out.println("entries=" + result.size());
        System.out.println("SKU-7=" + result.get("SKU-7"));
    }
}
~~~

**Compile on Java 17+:**

~~~bash
javac --release 17 -encoding UTF-8 DuplicateKeyRepro.java
~~~

**Positive control — one line:**

~~~bash
java DuplicateKeyRepro good
~~~

Actual observed stdout:

~~~text
entries=1
SKU-7=1
~~~

**Negative/failing case — two duplicate-key lines:**

~~~bash
java DuplicateKeyRepro bad
~~~

Verified result:

- Process exits with **exit code 1** on the tested JVM.
- Root error is **`java.lang.IllegalStateException`**.
- Core message line in the stack trace:

~~~text
Exception in thread "main" java.lang.IllegalStateException: Duplicate key SKU-7 (attempted merging values 1 and 2)
~~~

**Do not copy exact stack frames/line numbers from another compile for brittle exact-string comparisons.** Line numbers, JDK internals, and shell wrappers can differ, yet the **contract that `Collectors.toMap(keyMapper, valueMapper)` throws `IllegalStateException` on duplicate keys** remains true in modern JDKs. In PowerShell, stderr redirection may prepend `java.exe :`; that prefix is **not** generated by `Collectors`.

### Why Do Just Two Records Preserve the Bug?

- Both records map to the key `"SKU-7"`.
- The two-argument `Collectors.toMap` overload **specifies no merge function**; when keys match per `Object.equals`, the collector throws `IllegalStateException`.
- Having 2,000 orders in a database does not matter **when** only 2 duplicate-key elements trigger the failure.
- With 1 record, there is no collision → passes.
- With 2 records having distinct keys, the collector sees no duplicate key → passes.

**Key distinction:** This is not a general claim that `HashMap` "forbids duplicates." A `Map` holds **one value per key**; it is specifically that overload of `Collectors.toMap` that chooses **throwing merge behavior** on collision. Other `toMap` overloads accept a merge function to handle collisions explicitly.

## 6. Verifying a Fix Without Masking the Original Bug

If the business requirement is genuinely to **sum quantities** across rows sharing `sku`, supply a merge function. Create **`DuplicateKeyFixed.java`**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class DuplicateKeyFixed {
    record Line(String sku, int quantity) {}

    public static void main(String[] args) {
        List<Line> lines = List.of(
                new Line("SKU-7", 1),
                new Line("SKU-7", 2));

        Map<String, Integer> totals = lines.stream().collect(
                Collectors.toMap(
                        Line::sku,
                        Line::quantity,
                        Integer::sum,
                        TreeMap::new));

        System.out.println("entries=" + totals.size());
        System.out.println("SKU-7=" + totals.get("SKU-7"));
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 DuplicateKeyFixed.java
java DuplicateKeyFixed
~~~

Verified stdout:

~~~text
entries=1
SKU-7=3
~~~

**Explanation:**

- `Integer::sum` is an **example policy merge function**; on duplicate keys, it adds 1 and 2.
- `TreeMap::new` selects a `Map` implementation so keys iterate in natural sorted order. It is not required to fix duplicate keys; it shows that choosing a `Map` type is an orthogonal decision.
- This fix is right only if the business contract **permits summing quantities**. If duplicate keys indicate invalid data, the proper fix may be **validating and returning a domain error**, never silently merging.
- Both the positive control and the old failing MRE should be retained as **regression tests**. Never delete a test just because the code was fixed.

**Safe sequence:** before fix → reproducer fails with **exact target error** → fix root cause → reproducer passes under the new policy → run broader regression suite. Skipping pre-fix verification risks "fixing" an unrelated symptom by coincidence.

## 7. Minimal Does Not Mean Semantically Oversimplified

There are three levels of reduction:

| Level | Example | Assessment |
| --- | --- | --- |
| **Too big** | HTTP server + database + JSON + thousands of rows + security filters | Reproducible, yet noisy and hard to hand off |
| **Proper MRE** | `List.of(Line("SKU-7", 1), Line("SKU-7", 2))` → `Collectors.toMap` | Preserves trigger condition, sufficient to prove |
| **Too small** | Just `throw new IllegalStateException("Duplicate key")` | Wrong: mimics the **message** instead of the collector bug |

Another **wrong reduction** example:

~~~java
// Wrong goal: throwing an exception resembling the error instead of preserving behavior.
throw new IllegalStateException("Duplicate key SKU-7");
~~~

This produces a stack trace, yet **no longer uses `Collectors.toMap` or duplicate-key mapping**. It neither proves the original bug nor validates a merge-policy fix.

**An MRE does not have to be 5 lines long.** If a bug requires 2 threads, a JVM flag, an entry point, a fixture file, or a specific dependency version, keeping them is correct. The goal is the **smallest artifact preserving the causal chain**, not shortest line count at any cost.

## 8. Input Minimization: Controlled Element Reduction

A large failing dataset may hold thousands of records. A simple strategy:

1. Define `sameFailure(input)` returning `true` only when the target bug still occurs.
2. Delete one record and re-run the predicate.
3. If still `true`, **keep the deletion**.
4. If `false`, **restore the record**.
5. Repeat until **no single record** can be deleted while keeping the failure.

This is **greedy single-element deletion**. The result is **1-minimal** under single-element removal: removing any single element from the final list loses the failure. **1-minimal does not guarantee a global minimum**, because sometimes **multiple elements must be deleted together** to reach an even smaller failing case.

### The Failure Predicate Must Be Tight Enough

In the demo below, only **one operation can throw `IllegalStateException` from a duplicate key**, so catching that class suits illustrating the algorithm. In real projects, **never catch `Throwable` and return `true` for any error**: deleting data can cause a brand-new `NullPointerException` from a broken fixture, tricking the minimizer into thinking it preserved "the same bug".

Inspect the **root cause, top application frame, and trigger signature**, while avoiding brittle dependence on line numbers or unstable exception message wording.

## 9. Second Standalone Program: Automatically Minimizing Input to 2 Records

Create **`InputMinimizer.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class InputMinimizer {
    record Line(String sku, int qty) {}

    static boolean sameFailure(List<Line> lines) {
        try {
            Map<String, Integer> ignored = lines.stream().collect(
                    Collectors.toMap(Line::sku, Line::qty));
            return false;
        } catch (IllegalStateException expectedDuplicate) {
            return true;
        }
    }

    static List<Line> minimize(List<Line> initial) {
        List<Line> current = new ArrayList<>(initial);
        boolean changed;
        do {
            changed = false;
            for (int i = 0; i < current.size(); i++) {
                List<Line> trial = new ArrayList<>(current);
                trial.remove(i);
                if (sameFailure(trial)) {
                    current = trial;
                    changed = true;
                    break;
                }
            }
        } while (changed);
        return current;
    }

    public static void main(String[] args) {
        List<Line> full = List.of(
                new Line("noise-1", 91),
                new Line("SKU-7", 1),
                new Line("noise-2", 92),
                new Line("SKU-7", 2),
                new Line("noise-3", 93),
                new Line("noise-4", 94));

        List<Line> small = minimize(full);
        boolean oneMinimal = true;
        for (int i = 0; i < small.size(); i++) {
            List<Line> withoutOne = new ArrayList<>(small);
            withoutOne.remove(i);
            if (sameFailure(withoutOne)) {
                oneMinimal = false;
            }
        }

        System.out.println("initialSize=" + full.size());
        System.out.println("originalFails=" + sameFailure(full));
        System.out.println("minimalSize=" + small.size());
        System.out.println("minimalFails=" + sameFailure(small));
        System.out.println("oneMinimal=" + oneMinimal);
        for (Line line : small) {
            System.out.println(line.sku() + ":" + line.qty());
        }
    }
}
~~~

Commands:

~~~bash
javac --release 17 -encoding UTF-8 InputMinimizer.java
java InputMinimizer
~~~

Verified stdout:

~~~text
initialSize=6
originalFails=true
minimalSize=2
minimalFails=true
oneMinimal=true
SKU-7:1
SKU-7:2
~~~

### Why Is the Result Size 2?

The four `noise-*` records cause no duplicate key, so each can be **deleted** while the failure persists. The two `SKU-7` records are the minimal condition for this bug: keeping only one eliminates the duplicate key.

**Understand the algorithm's limits:**

- It tries only **deleting one record**, not **shrinking individual fields** or **string/number values**.
- It is not optimal in test-invocation count on very large inputs; for big inputs, use **delta debugging (`ddmin`)** to split into chunks and test subsets/complements for fewer runs.
- For order-sensitive inputs, removal must **preserve the relative order of remaining elements**, as `ArrayList.remove(i)` does. Never sort the input and claim it is the same bug.
- If the predicate is slow or stateful, **isolate every test run** and clean up state so run $n$ does not taint run $n+1$.
- If the predicate treats any exception as "fail", it can produce **false minimization**: a tiny malformed input triggering an unrelated failure.
- `oneMinimal=true` proves only that **no single record can be removed** from the result; it does not prove no other 1- or 2-record input triggers a different error.

## 10. Delta Debugging with Repeated Runs: How Do You Know Reduction Is Valid?

Idea behind **`ddmin`**: partition input into chunks, test **each chunk or its complement**, and keep shrinking only when **the exact failure predicate** remains true. Increase or decrease granularity when current chunks cannot be removed.

Example reduction trace:

~~~text
[A, B, C, D, E, F, G, H]
          |
          | test [A,B,C,D] and [E,F,G,H], then complements
          v
[A,B,D,H]       (if same failure still holds)
          |
          | continue testing smaller chunks
          v
[B,H]           (if these are the two required conditions)
~~~

**This is an illustrative algorithm diagram**, not output from Section 9's `InputMinimizer`. On real data, chunks may carry internal dependencies; dropping a chunk must **keep the input valid and the environment identical**.

### Useful Stopping Criteria

- For records: no further record can be dropped without losing the failure (1-minimal).
- For strings: no further substring/character can be dropped, while **not breaking encoding/grammar** if the bug requires valid syntax.
- For AST/JSON: no valid field/node/predicate can be dropped while preserving the failure.
- For concurrency: no required thread, operation, or synchronization primitive can be dropped while preserving the failing interleaving.
- For dependencies: no library/module can be removed from the classpath while preserving the exact failure.
- For environment: pin down the option/JDK behavior **making the difference**, without changing multiple variables at once.

**Not every problem suits automated minimization**: if startup is costly, tests have real-world side effects, or state space is huge, start manually with a crisp predicate and run automated reduction strictly on isolated **test fixtures/sandboxes**.

## 11. Concurrency Bugs: "Fails Occasionally" Needs a Controlled Execution Schedule

A read–modify–write race can fail very rarely during normal runs:

~~~java
int snapshot = counter.value;  // read
int updated = snapshot + 1;    // calculate
counter.value = updated;       // write
~~~

Two threads executing those three steps **do not form an atomic increment**. Even if `value` is `volatile`, that provides only visibility/ordering; the **read–modify–write** sequence is still non-atomic.

Lost-update schedule:

~~~text
Initially: counter.value = 0

Thread A: read value -> 0
Thread B: read value -> 0
Thread A: write 0 + 1 -> 1
Thread B: write 0 + 1 -> 1

Expected after two increments: 2
Actual:                        1
~~~

A poor testing technique is adding `Thread.sleep(100)` hoping both threads align. **`sleep` never guarantees threads reach the exact point together**; fast or slow CI runners behave differently. Use **`CyclicBarrier`, `CountDownLatch`, `Phaser`, or test hooks** to force the critical interleaving.

## 12. Third Standalone Program: Reproducing Lost Update with `CyclicBarrier`

Create **`LostUpdateRepro.java`**:

~~~java
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class LostUpdateRepro {
    static final class Counter {
        volatile int value;
    }

    public static void main(String[] args) throws Exception {
        Counter broken = new Counter();
        CyclicBarrier afterRead = new CyclicBarrier(2);

        Runnable incrementWrong = () -> {
            int snapshot = broken.value;
            try {
                afterRead.await(5, TimeUnit.SECONDS);
            } catch (Exception e) {
                throw new IllegalStateException("Barrier failed", e);
            }
            broken.value = snapshot + 1;
        };

        Thread first = new Thread(incrementWrong, "increment-1");
        Thread second = new Thread(incrementWrong, "increment-2");
        first.start();
        second.start();
        first.join();
        second.join();

        System.out.println("expected=2");
        System.out.println("actual=" + broken.value);
        System.out.println("lostUpdateReproduced=" + (broken.value == 1));

        AtomicInteger fixed = new AtomicInteger();
        Thread fixedFirst = new Thread(fixed::incrementAndGet);
        Thread fixedSecond = new Thread(fixed::incrementAndGet);
        fixedFirst.start();
        fixedSecond.start();
        fixedFirst.join();
        fixedSecond.join();
        System.out.println("fixedActual=" + fixed.get());

        if (broken.value != 1 || fixed.get() != 2) {
            throw new AssertionError(
                    "Test did not reproduce the expected behavior");
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 LostUpdateRepro.java
java LostUpdateRepro
~~~

Verified stdout:

~~~text
expected=2
actual=1
lostUpdateReproduced=true
fixedActual=2
~~~

### Why Is This Schedule Deterministic?

1. `Thread A` and `Thread B` each **read `broken.value` before `afterRead.await(...)`**.
2. `CyclicBarrier(2)` releases both threads **only after both arrive**, so both have captured snapshot **0** before either writes.
3. After the barrier, each thread writes **`snapshot + 1`**, which is **1**, regardless of which runs first.
4. `join()` waits for both threads to finish before reading and printing the result.
5. `AtomicInteger.incrementAndGet()` provides an **atomic increment**, so the fixed version prints **2**.

This is an **MRE forcing a specific interleaving**, not a claim that every schedule of the original code outputs 1. Its purpose is proving **a valid schedule exists that loses an increment**. If the production bug involves extra conditions, ensure the harness does not strip out the real cause.

**Safety detail in the demo:** `await(5, TimeUnit.SECONDS)` prevents hanging forever if one thread fails to reach the barrier. Timeouts or broken barriers throw exceptions so the run is not falsely counted as passing. In real CI, capture exceptions from worker threads to report root causes rather than checking stdout alone, and bound `join` timeouts too.

### Do Not Treat "Adding `volatile`" as an Atomicity Fix

`volatile` provides visibility/ordering, **not** atomicity for `read + add + write`. For counters, `AtomicInteger` or a proper `synchronized`/`Lock` critical section is appropriate. Using `CyclicBarrier` in the reproducer is a **test-scheduling harness tool**, not a production business fix.

## 13. Machine-Specific Bugs: Make the Environment an Explicit Input

Not every bug shrinks to `List.of(...)`. Many depend on **environmental inputs** unstated in code:

| Environmental Factor | Common Symptom | How to Pin When Reproducing |
| --- | --- | --- |
| **JDK version/vendor** | Different APIs, provider behavior, JIT/GC | Record `java -version`, `javac -version`, and runtime flags |
| **Locale** | Different lowercasing, sorting, formatting | `Locale.ROOT` for machine keys or pass `Locale` explicitly |
| **Timezone** | Different date/time serialization or parsing | Pass `ZoneId`/`Clock`, record zone in tests |
| **Charset** | Different bytes, mojibake text | `StandardCharsets.UTF_8`, `javac -encoding UTF-8` |
| **File separator / case sensitivity** | Path works on one OS, fails on another | Use `Path`/`Files`, test real filesystems when needed |
| **Classpath / module path** | `NoClassDefFoundError`, different `ServiceLoader` | Pin dependencies, build commands, and module names |
| **Record / hash iteration order** | Unstable or order-dependent output | Fix input order; never assume `HashMap` iteration order |
| **Random seed** | Rare bug does not recur | Use explicit seed in tests; log failing seed |
| **Thread scheduling** | Lost updates, races, deadlocks | Barrier/latch/harness reproducing interleaving |
| **Network / database** | Timeouts, transaction isolation, collation | Deterministic fakes when valid; keep service/container if causal |
| **Heap / GC / JIT flags** | Fails only under optimization or pressure | Record real flags; test toggling one parameter at a time |
| **State / cache** | Fails only after a request sequence | Keep minimal sequence; reset state between runs |

**Avoid promising universal reproducibility:** state the exact scope, e.g., "reproduces on JDK 17/21 with locale `tr-TR`", or "requires PostgreSQL collation X". When the environment is causal, forcing it into a single pure Java file can **destroy the very bug under diagnosis**.

## 14. Fourth Standalone Program: Bug Caused by Default `Locale`

Many products use strings like `"TITLE"` to build machine keys. Zero-arg `String.toLowerCase()` uses the **default `Locale`**; the result for capital `I` in Turkish differs from en-US.

Create **`LocaleRepro.java`**:

~~~java
import java.util.Locale;

public class LocaleRepro {
    public static void main(String[] args) {
        String input = "TITLE";
        String environmentDependent = input.toLowerCase();
        String stable = input.toLowerCase(Locale.ROOT);

        System.out.println("defaultLocale="
                + Locale.getDefault().toLanguageTag());
        System.out.println("defaultEqualsTitle="
                + environmentDependent.equals("title"));
        System.out.println("containsDotlessI="
                + environmentDependent.contains("\u0131"));
        System.out.println("rootEqualsTitle="
                + stable.equals("title"));
    }
}
~~~

Compile:

~~~bash
javac --release 17 -encoding UTF-8 LocaleRepro.java
~~~

**Run A — English/US:**

~~~bash
java '-Duser.language=en' '-Duser.country=US' LocaleRepro
~~~

Verified stdout:

~~~text
defaultLocale=en-US
defaultEqualsTitle=true
containsDotlessI=false
rootEqualsTitle=true
~~~

**Run B — Turkish/TR:**

~~~bash
java '-Duser.language=tr' '-Duser.country=TR' LocaleRepro
~~~

Verified stdout:

~~~text
defaultLocale=tr-TR
defaultEqualsTitle=false
containsDotlessI=true
rootEqualsTitle=true
~~~

### Is This a Java Bug?

**No.** This is **correct locale-sensitive lowercasing per contract**. The bug is in an application that **uses default-locale-dependent output for an invariant machine key**.

**Fix per application contract:** If an identifier or canonical key must be locale-independent, use `toLowerCase(Locale.ROOT)`. For natural-language display text, a user-specific locale may be **desired**; do not apply `Locale.ROOT` blindly to all human-language rules.

**Reduction lesson:** From a bug reported as "only fails on servers in country X", retain **the input string, default `Locale`, and transformation**, stripping database/HTTP/schedulers. Then run two contrasting environments. Conclude causation only when changing **Locale** flips the outcome and the MRE preserves the exact phenomenon.

### JVM Flags and Shell Notes

- `-Duser.language`/`-Duser.country` options must appear **before the class name** in `java` invocations.
- Examples quote arguments such as `'-Duser.language=tr'` for safe handling in **PowerShell** (PowerShell parses dots and `=` specially in some arguments); these commands also work in standard shells.
- If a bug involves mutating the default locale **in-process** or multi-thread locale caching, run each case in a **fresh process** so prior runs do not leak state.

## 15. Layered Reduction: Data, Code, Dependencies, Then Environment

An effective order for Java backend services:

| Layer | Complex Form | Smaller Form to Try | What Must Not Be Lost |
| --- | --- | --- | --- |
| **UI/request** | Frontend, HTTP, auth gateway | Call service method directly | Inputs/headers/identity if relevant to the bug |
| **Serialization** | Large JSON/XML/Protobuf payload | Small fixture or Java object | Needed charset, normalization, field ordering |
| **Business logic** | Many classes, branching | One method with parameters | Failing branch |
| **Persistence** | DB repository/transactions | In-memory list or test DB | Isolation/collation/constraints if causal |
| **Concurrency** | Scheduled workers / thread pools | Two threads and a barrier | Critical interleaving / happens-before |
| **Runtime** | Many JVM flags/modules | Only impactful flags | Version, GC/JIT mode when bug depends on them |
| **Deployment** | Kubernetes / multiple services | Single process, then container if needed | OS/network/permissions/timezone if essential |

**Do not accidentally replace a broken environment with a working one while simplifying.** For instance, if a bug stems from **database transaction isolation**, replacing the DB with `List.of(...)` makes the bug vanish; the minimal MRE may require a **DB container + schema + two transactions**, not a single Java file.

### Rules for Substituting Mocks/Fakes

Mocks/fakes are appropriate when:

- They reproduce **identical return values** needed by the code.
- The bug occurs in logic **after** the dependency and does not rely on the dependency's timing or transaction semantics.
- The reproduction still matches the failure predicate.

Mocks/fakes are dangerous when:

- The mock returns records in a different order than the real DB.
- The mock response hides nulls, charsets, or parser quirks.
- Timing stubs eliminate the race condition under investigation.
- An in-memory DB has different isolation or collation from production RDBMS.

**Pragmatism:** When a dependency cannot be removed, keep it in a **small version-pinned container/service fixture**. A "complete" MRE prioritizes **preserving the true cause** over "zero dependencies".

## 16. Non-Deterministic Bugs: Replace Chance with Control

If a test fails 1 in 1,000 runs, there are two separate tasks:

1. **What is the faulty mechanism?** For example, a lost update from a non-atomic shared read–modify–write.
2. **How do we trigger that mechanism deliberately?** For example, two threads both reading the snapshot before a barrier, then both writing.

**Tactics by failure kind:**

| Kind | Reasoned Way to Increase Reproducibility |
| --- | --- |
| Thread race | `CyclicBarrier`/`CountDownLatch`/`Phaser` or test hooks to enforce ordering; do not rely on `sleep` |
| Random input | Log seed; pass `new Random(seed)` into code under test if API allows |
| Clock-sensitive | Inject `Clock.fixed(...)`/`Clock.offset(...)`; avoid scattered `Instant.now()` calls |
| Timezone | Pass `ZoneId.of(...)`, never rely implicitly on default zone |
| Locale | `Locale.ROOT` or `Locale.forLanguageTag(...)` per contract |
| Filesystem | Test with temp directories and explicit file names; clean up properly |
| Network delay | Simulate timeouts when logic is app-side; use local test servers/containers when network semantics matter |
| Classpath / class loading | Pin versions, clean build outputs, specify explicit module/classpath |
| GC/JIT | Keep exact `java -version`/VM flags; test on target runtime |
| Request sequence | Build a minimal exact sequence; reset process/state before each run |

**Do not make a test "deterministic" by altering the buggy algorithm** before reproducing it. The test harness may synchronize execution in **harness hooks**, while business code retains the faulty read–modify–write until the cause is proven.

**Do not use stress tests as a complete substitute for an MRE.** Stress tests uncover risks under long runs/concurrency; a deterministic MRE debugs a specific **interleaving**. Both **complement each other**.

## 17. Positive, Negative, and "Mutation Control" Tests

Every MRE should include at least:

- **Positive control:** Valid input, expected to pass. E.g., one `SKU-7` → `entries=1`.
- **Failing input:** Minimal input reproducing the original bug. E.g., two `SKU-7` → `IllegalStateException`.
- **One-change test:** Flip exactly **one property** in the failing input; e.g., change the second key to `SKU-8`. If the failure disappears, that proves duplicate keys are the causal trigger.
- **Post-fix regression test:** On the exact failing input, code follows the new contract (merges quantities or returns an explicit domain error).
- **Environment control:** Run identical source under two contrasting environments if locale/JDK/timezone is suspected.
- **Failure signature control:** When a minimizer detects a failure, assert the **exact exception/cause**, rather than treating any nonzero exit as the same bug.

### Example Adding an Assertion Without JUnit

This snippet is an **illustration inside a method**, using `DuplicateKeyRepro` on the same package/classpath:

~~~java
var two = java.util.List.of(
        new DuplicateKeyRepro.Line("SKU-7", 1),
        new DuplicateKeyRepro.Line("SKU-7", 2));

try {
    DuplicateKeyRepro.totals(two);
    throw new AssertionError("Expected duplicate-key failure");
} catch (IllegalStateException expected) {
    // Expected exception type from Collectors.toMap without a merge function.
}
~~~

**Do not catch `AssertionError` here.** If production code stops throwing the expected exception before a fix is applied while this test proves the bug, it must **fail the test**, not pass silently.

**After fixing**, replace the `throws` expectation with assertions on the business result, such as sum 3. If the business policy is "forbid duplicates", the test should assert the domain validation error rather than an implementation exception from the Stream API.

## 18. Designing Compile/Run Commands So Others Do Not Guess

**All sources in this lesson are standalone files in the default package:**

~~~text
repro/
  DuplicateKeyRepro.java
  DuplicateKeyFixed.java
  InputMinimizer.java
  LostUpdateRepro.java
  LocaleRepro.java
~~~

They use **Java SE APIs** and require no Maven/Gradle, Docker, or external dependencies for these cases.

**Compile the whole set:**

~~~bash
javac --release 17 -encoding UTF-8 DuplicateKeyRepro.java DuplicateKeyFixed.java InputMinimizer.java LostUpdateRepro.java LocaleRepro.java
~~~

**Run:**

~~~bash
java DuplicateKeyRepro good
java DuplicateKeyRepro bad
java DuplicateKeyFixed
java InputMinimizer
java LostUpdateRepro
java '-Duser.language=en' '-Duser.country=US' LocaleRepro
java '-Duser.language=tr' '-Duser.country=TR' LocaleRepro
~~~

**Note:** `java DuplicateKeyRepro bad` **intentionally throws an exception and exits nonzero**. In scripts with `set -e` or strict PowerShell `ErrorActionPreference`, document clearly that **this failure is expected**, or wrap it in a test harness catching the exception rather than aborting subsequent tests.

**JUnit is omitted in these examples** to avoid forcing learners to configure extra build tools or runners. In real projects using JUnit Jupiter or a maintained test library, write `assertThrows(IllegalStateException.class, ...)` and matching assertions with proper dependency versions; do not present JUnit code claiming it compiles with plain `javac`.

### What Does the Java Version Change?

- `record` in `DuplicateKeyRepro`/`InputMinimizer` became **standard syntax in Java 16**, so the lesson's sources target **Java 17+**.
- `Stream`, `Collectors.toMap`, `CyclicBarrier`, `AtomicInteger`, and `Locale.ROOT` are all stable APIs still used in modern Java.
- The topic sits under **Java 15** as part of the learning module; that does not mean `record` was final syntax in Java 15. To run strictly on Java 15, replace `record` with a regular class with constructor/getters; no legacy mechanism is needed.
- `javac --release 17` guarantees Java 17 source/API/bytecode compatibility, while runtime can be Java 17 or newer when compatible.

## 19. Packaging a Bug Report / MRE for Quick Review

A solid handoff format:

~~~text
Title: Collectors.toMap duplicate key fails on two rows

Environment:
  JDK: OpenJDK 24.0.2, javac --release 17
  OS: Windows (test run); code uses only Java SE APIs
  Dependencies: none
  Charset: UTF-8 for Java source

Files:
  DuplicateKeyRepro.java
  DuplicateKeyFixed.java

Commands:
  javac --release 17 -encoding UTF-8 DuplicateKeyRepro.java DuplicateKeyFixed.java
  java DuplicateKeyRepro good
  java DuplicateKeyRepro bad
  java DuplicateKeyFixed

Expected:
  Two SKU-7 quantities should sum to 3 if duplicate lines are allowed.

Actual, before fix:
  IllegalStateException: Duplicate key SKU-7
  Failing Java invocation exits nonzero.

Control:
  Single SKU-7 row -> entries=1, SKU-7=1.

After applying intended merge policy:
  entries=1, SKU-7=3.

Suspected cause:
  Collectors.toMap(keyMapper, valueMapper) rejects duplicate mapped keys.

Security:
  Uses synthetic SKU and quantities, no production data.
~~~

This is an **illustrative report template for the tested case**, not a file already committed in a repository. If a bug has security/sensitive scope, use appropriate triage channels; never paste tokens, private keys, or full production payloads into public issues.

### What to Include, What to Omit

**Include:** MRE source, synthetic input fixtures, 3–10 relevant exception/stack-trace lines, Java version/build, commands, observed outputs, test controls, and dependency manifests if needed.

**Omit:** the entire repository when avoidable, 20,000-line unfiltered stack traces, private env vars, customer data, tokens/cookies, keys, unproven claims ("definitely a JVM bug"), or screenshots from which commands cannot be copied.

**Reproducibility beats polish:** a short copy-pasteable README with source, input, and commands is far more useful than a long video lacking full code.

## 20. When Can You Not "Strip Out All Frameworks and Databases"?

Some bugs require a **multi-component** minimal environment:

### Transaction Isolation / Database Collation

If the same SQL query returns rows in a different order due to collation, or a bug occurs only when two transactions interleave, mocking with `List.of(...)` **can make the bug vanish**. Keep a DB with minimal version/schema, one seed fixture, transaction boundaries, and the real query.

### Serialization / Encoding

If a bug involves UTF-8, Unicode normalization, or a serializer, preserve the **raw bytes** and the failing encode/decode path. Converting into a `String` object too early can erase the byte-level trigger.

### Classpath / `ServiceLoader`

If a failure comes from provider discovery or dependency versions, keep minimal dependency artifacts and classpath/module-path commands. `NoSuchMethodError` often requires the exact **binary version mismatch** and cannot always be reduced to pure Java source while keeping the same error.

### Native / JVM GC / JIT

If behavior depends on JDK/OS/architecture/VM options, **do not drop critical flags**. Yet do not include 100 production JVM flags when only 1–2 matter: reduce via controlled A/B testing.

### Distributed Protocol / Race

If a bug occurs only when two services exchange messages in a specific sequence, keep **two endpoints and the minimal event order**, using a fake network or small Docker Compose fixture if needed. Do not replace distribution with a direct method call if doing so removes consistency/timeout conditions.

**Flexible MRE definition:** the fewest dependencies **that still reproduce the exact same failure**, not necessarily "a single Java file" in every case.

## 21. Bug Triage: Which Data Has the Highest Diagnostic Value?

| Data | Why It Helps |
| --- | --- |
| Exception class / root cause | Separates Java API, data, logic, I/O, and runtime errors |
| Nearest application stack frame | Narrows down suspect method/branch |
| Exact failing input | Eliminates unrelated variables |
| Expected vs. actual | Distinguishes a bug from intended library behavior |
| Java/JDK vendor/build | Distinguishes API support, messages, and runtime behavior |
| Dependency versions | Binary compatibility or different code paths |
| Locale / timezone / charset | Catches hidden inputs that alter outcomes |
| Thread schedule / synchronization | Reproduces intermittent races |
| JVM options / OS restrictions | Required for GC/JIT/native/FS/network bugs |
| Repro frequency | Measures reproducer reliability beyond a single lucky pass |
| Does the control input pass? | Proves the trigger is not a broken test harness |
| Run command + working directory | Lets others reproduce without guessing |
| Does the fix mutation pass? | Proves the fix rather than merely asserting "fixed" |

### When Multiple Exceptions Appear in Logs

The first exception visible in a log is not necessarily the **root cause**. For instance, an HTTP 500 may wrap an underlying `Caused by` `IllegalStateException` from Streams. When reducing, preserve the **root cause and call path** rather than forcing only the outer wrapper to appear.

However, do not strip the wrapper when **the wrapper's own behavior** is the bug (e.g., a retry policy catching the wrong exception type). An MRE must reflect the **question under diagnosis**, not a rigid rule of always deleting wrappers.

## 22. Common Mistakes When Shrinking a Reproducer

1. **Observing a symptom without a repeatable command.** Others cannot verify when a run passes or fails.
2. **Checking only nonzero exit codes.** Compilation or missing-dependency errors also look like "same bug".
3. **Catching `Throwable` and returning `true` in a minimizer.** Can latch onto a totally unrelated new exception.
4. **Asserting exact verbatim exception messages.** Wording is often an implementation detail across Java releases.
5. **Deleting duplicate records while testing.** The bug vanishes yet the author declares "reduced successfully".
6. **Replacing `Collectors.toMap` with `throw new IllegalStateException(...)`.** Mimics the message without keeping the bug.
7. **Reducing code and data simultaneously.** You lose track of which edit made the bug disappear.
8. **Mocking a dependency in a way that alters ordering/transactions.** Drops the bug's necessary condition.
9. **Fixing the bug while writing the MRE.** Leaves no failing baseline to prove reproduction.
10. **Omitting a positive control.** A reproducer that fails for every input may just have a broken harness.
11. **Using `Thread.sleep` to "synchronize" two threads.** Outcomes depend on scheduler timing and stay flaky.
12. **Assuming `volatile` makes `++` atomic.** Read–modify–write still loses updates.
13. **Omitting wait timeouts in concurrency tests.** A failure can hang CI indefinitely.
14. **Ignoring exceptions in worker threads.** `main` may print "pass" even though a worker crashed.
15. **Looping thousands of times without recording failure rate.** A 1-in-10,000 failure is not a reliable MRE without controlling the trigger.
16. **Reproducing a locale bug without recording default locale.** Others run under another language and never see it.
17. **Using default `String.toLowerCase()` for invariant identifiers.** Depends on user locale.
18. **Decoding bytes with the default charset.** Behavior varies by runtime/OS and corrupts raw inputs.
19. **Relying on `HashMap` iteration order.** No ordering contract exists there.
20. **Shrinking input while changing element order.** Can lose encounter-order-dependent bugs.
21. **Deleting all logs/stack traces.** Loses evidence needed to verify the exact failure signature.
22. **Testing on a different JDK without recording version.** May alter code paths or error messages.
23. **Pasting real production data into public issues.** Security breach; build a structurally equivalent synthetic fixture.
24. **Showing only an exception with no expected behavior.** Unclear whether it is a bug or intended contract.
25. **Minimizing line count at all costs.** Strips essential bug conditions; yields a useless MRE.
26. **Assuming 1-minimal is globally optimal.** Greedy minimizers do not guarantee a global minimum.
27. **Failing to reset state between trials.** Each trial gets polluted by prior runs' side effects.
28. **Jumping to "Java bug" upon seeing `IllegalStateException`.** Read the API contract and minimize the trigger first.
29. **Verifying a fix only on a positive input.** The prior failing input must become a regression test.
30. **Summarizing results without providing source/commands.** Others cannot verify independently.

## 23. Checking Reproducibility in CI and Across JDKs

Once you have an MRE:

1. **Cold start:** run in a fresh JVM process without relying on static state from earlier tests.
2. **Clean build:** compile sources with explicit commands; clear stale `.class` outputs in **your sandbox/test directory** if needed.
3. **Run controls:** positive input must pass; failing input must reproduce the exact failure.
4. **Test target JDKs:** if supporting 17/21/25, run on each target JDK and log version/vendor. Never treat one build's output as a guarantee for all builds.
5. **Pin dependencies:** in real Gradle/Maven projects, use version/lock files; the pure Java SE MREs here need none.
6. **Repeat flaky tests:** record run count and failure rate. Whenever possible, convert to deterministic events/barriers.
7. **Post-fix regression:** run the old failing test alongside the broader suite to catch new logic errors.
8. **Avoid destructive tests:** if the MRE touches DB/files/network, use test fixtures, temp directories, test accounts, and cleanup.
9. **Keep artifacts concise:** source, commands, core logs, seeds, environment, expected/actual—without discarding vital context.
10. **Document known limitations:** e.g., artificial thread interleaving proves lost-update possibility, **not that production always hits that exact schedule**.

### Counting Reproducibility Without a Test Framework

With `DuplicateKeyRepro`, run the positive and failing cases in separate processes. In Bash or PowerShell, check each invocation's exit code according to your shell and assert the failure signature. **Do not rely on a regex matching only the word `Exception` in stderr**; verify the exact exception type and relevant code path.

When migrating into JUnit (or an equivalent modern test runner), use direct assertions on exception class, stable message contracts, state/output, and datasets. Avoid mixing a "must fail" command into a shell pipeline that mistakes an **expected negative test** for an accidental build failure.

## 24. Tiered Practice Exercises

**Exercise 1 — Strip application layers.** An HTTP 500 has root cause `Collectors.toMap` duplicate key. **Pass** when HTTP and the database are removed from the reproducer while the collector still throws `IllegalStateException`.

**Exercise 2 — Positive control.** From two duplicate `SKU-7` records, remove one record. **Pass** when the single-record case passes and you confirm **key collision** is the trigger.

**Exercise 3 — Cause vs. symptom.** Replace `Collectors.toMap` with `throw new IllegalStateException(...)`. **Pass** when you explain why it is **not the same reproducer** despite a similar message.

**Exercise 4 — Merge-policy regression.** Use `Collectors.toMap(..., Integer::sum)`. **Pass** when quantities 1 and 2 yield 3, and you identify when business policy must **reject duplicates** instead of merging.

**Exercise 5 — Automated input reduction.** Run `InputMinimizer` after adding 10 noise records. **Pass** when only the two `SKU-7` records remain and `oneMinimal=true`.

**Exercise 6 — 1-minimal vs. global.** Explain why greedy deletion does not guarantee the globally shortest input. **Pass** when you give an example requiring **removing a group of elements together** to shrink further.

**Exercise 7 — Safe failure predicate.** Inject a `NumberFormatException` in a hypothetical parse step. **Pass** when the minimizer refuses to treat the new exception as the duplicate-key bug.

**Exercise 8 — Deterministic race.** Run `LostUpdateRepro`. **Pass** when `actual=1` despite two threads, and you explain how `CyclicBarrier` holds both snapshots at 0.

**Exercise 9 — Fix the race.** Replace read–modify–write with `AtomicInteger.incrementAndGet()` or a proper critical section. **Pass** when `expected=2`/`actual=2` in the fix, without assuming `volatile` suffices.

**Exercise 10 — Locale bug.** Run `LocaleRepro` with `en-US` and `tr-TR`. **Pass** when you see default `toLowerCase()` depends on locale while `toLowerCase(Locale.ROOT)` stays stable for machine identifiers under this policy.

**Exercise 11 — Timezone.** A date-parsing bug appears only in one timezone. **Pass** when tests inject `ZoneId`/`Clock` explicitly instead of relying on the test machine's local timezone.

**Exercise 12 — Charset.** A Vietnamese string corrupts across byte I/O. **Pass** when reduced to `byte[]` + encode/decode with `StandardCharsets.UTF_8` showing the byte discrepancy.

**Exercise 13 — Keep the DB when needed.** A transaction bug happens only under concurrent RDBMS updates. **Pass** when you recognize replacing the DB with `List.of(...)` destroys the transaction-isolation trigger.

**Exercise 14 — Handoff package.** Write a bug report under 1 page with Java version, files, commands, expected/actual, controls, and failure signature. **Pass** when someone else copies the fixture and reproduces without asking for missing essentials.

**Exercise 15 — Reliable CI negative test.** Use `DuplicateKeyRepro bad` as a negative test. **Pass** when the runner expects that exact exception rather than confusing it with compile failure or `NoClassDefFoundError`.

**Exercise 16 — Input privacy.** A production payload holds emails, tokens, and addresses. **Pass** when a synthetic fixture preserves relevant structure/lengths/encodings while scrubbing PII/secrets and still reproducing the bug.

**Exercise 17 — Over-trimming.** Dropping a JVM flag makes the bug vanish. **Pass** when you restore that flag in the MRE and prove causation via A/B runs.

**Exercise 18 — JDK upgrade.** A failure occurs on only one Java vendor/build. **Pass** when you test identical code/data across both versions and record the exact environment instead of calling it "random".

## 25. Final Checklist Before Submitting an MRE

| Question | Passing Criterion |
| --- | --- |
| Is the failure concrete? | Exception/logic mismatch with expected vs. actual |
| Are exact run commands included? | Complete `javac`/`java` or build-tool commands |
| Is source complete? | Class, imports, main/test method, and needed data |
| Uses supported APIs? | Stable Java SE, valid JDK target, no internal/legacy hacks |
| Java version/vendor listed? | `java -version`, `javac -version` |
| Positive control included? | Non-failing case passes |
| Failing case included? | Preserves **same bug** and is test-verified |
| Failure signature tight enough? | Not merely nonzero exit or broad `Throwable` |
| Input minimized? | No essential piece removable without losing the trigger |
| Important order/state preserved? | Yes, if the bug depends on it |
| Locale/timezone/seed pinned? | Yes, when they affect behavior |
| If concurrent? | Controlled interleaving / happens-before |
| If DB/network required? | Minimal fixture/container with pinned versions |
| Sensitive data scrubbed? | No PII/secrets/internal tokens |
| Output verified? | Exact stdout, core stack trace, and exit code |
| Regression test after fix? | Old failing input obeys the new contract |
| Limitations documented? | Never claims total determinism or portability unverified |

## 26. Official Sources and Further Study

- [Oracle Java SE 25 — Collectors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): two-arg `toMap` throws `IllegalStateException` on duplicate keys; three-arg overload accepts a merge policy.
- [Oracle Java SE 25 — CyclicBarrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): lets threads await each other at a barrier, with timed waits and memory-consistency effects.
- [Oracle Java SE 25 — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): `incrementAndGet()` performs an atomic increment.
- [Oracle Java SE 25 — java.util.concurrent package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): `happens-before` and synchronization utilities.
- [Java Language Specification SE 25, Chapter 17](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): threads, locks, volatile, data races, and memory model.
- [Oracle Java SE 25 — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `toLowerCase()` and `toLowerCase(Locale)`, including locale-sensitive examples.
- [Oracle Java SE 25 — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): default `Locale` and `Locale.ROOT`.
- [Oracle Java SE 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` and `-encoding`.
- [Oracle Java SE 25 — java command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): JVM system properties, version, diagnostics, and runtime options.
- [Oracle Java SE 25 — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): `start()`, `join()`, and threads of execution.
- [Oracle Java SE 25 — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): `record` is stable syntax since Java 16; article targets Java 17+.
- [Oracle Java SE 25 — StandardCharsets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): specifying UTF-8 explicitly instead of relying on default encoding.
- [JUnit User Guide](https://docs.junit.org/current/user-guide/): `assertThrows`, parameterized tests, and test execution; use only when your project configures the dependency, not required by the plain Java SE programs here.

**Remember:** Reducing a bug is not "deleting code until tiny", but preserving the **same failure predicate** after every removal of input, code, dependencies, or environment. A solid MRE includes a **minimal failing case, positive control, repeatable commands, Java/environment versions, and reliable output**. For concurrency bugs, control **interleaving**; for single-machine bugs, make **locale/timezone/charset/JDK flags** explicit inputs. Fix a bug only after building a reproducer, then **turn that exact reproducer into a regression test**.