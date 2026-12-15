# Comparing Results Before and After Refactoring `switch` or `instanceof`

## 1. Problem: shorter code, but is the behavior still right?

Refactoring is changing **internal structure** while preserving **committed behavior**. In modern Java, two common refactorings are:

1. Converting a `switch` statement with a temporary variable, `break`, and `case` groups into a **`switch` expression** that directly returns a value via `->` or `yield`.
2. Converting an **`instanceof` + explicit cast** pair into **pattern matching for `instanceof`**, such as `value instanceof String text`.

Both can make code easier to read, yet **compiling cleanly does not prove the result has not changed**. Bugs often hide at the boundaries: a missed `case` branch, a misunderstood legacy fall-through, reordered `instanceof` conditions, `null` values, subtypes, exceptions, or an expression with side effects evaluated multiple times.

**Task:** Establish a way to **compare before/after results using an automated test suite** that checks return values as well as exceptions and meaningful side effects.

**Special Note on current knowledge:** `switch` expressions became official in **Java 14** (JEP 361); pattern matching for `instanceof` was previewed in Java 14, but became **official in Java 16** (JEP 394). Practical snippets here only use **Java 17+**, without preview flags or old experimental syntax such as `break value;`. Java 21+ pattern switch syntax is presented separately and not mixed into `--release 17` examples.

## 2. Precisely defining “preserving the result”

Two functions `before(input)` and `after(input)` can be considered equivalent within contract scope if all required observations match for every input in the committed domain.

What should be compared:

| Observation group | Example with `switch`/`instanceof` | How to verify |
| --- | --- | --- |
| Return value | `"OK"`, `"UNKNOWN"`, numbers, `null`, objects | `Objects.equals` or dedicated assertions |
| Selected branch | `case 200`, `default`, `instanceof String` | Test table per branch |
| Exceptions | Exception type and, if contractual, error code/message | Capture exception or `assertThrows` |
| Side effects | Selector evaluation count, state updates, service call counts | Spy/fake/counter, trace comparison |
| Ordering | Logging, sending events, calling dependencies in order | Compare ordered event lists |
| `null` | `instanceof null` returns false; `switch(String null)` may throw NPE | Explicit `null` tests |
| Object types | `String`, `Number`, subclasses, non-matching objects | Test multiple runtime types |
| Numeric boundaries and case groups | `Integer.MIN_VALUE`, `200`, `201`, `500` | Boundary/decision-table tests |
| Complex response data | Records, lists, maps, JSON | Compare by semantic contract, avoiding accidental identity checks |

**You do not always have to compare every byte:** stack traces and source line numbers will differ after refactoring; *helpful NullPointerException* messages can also change depending on the source expression. If the API guarantees the **exception type** and **business error code**, compare those properties. If the API truly commits to the error message, include the message in tests. Overly broad exception normalization (checking only “an exception was thrown”) can **mask an important regression**.

**Warning about comparing two implementations:** If the old version already had a bug, a “before equals after” test will preserve that exact bug. You also need an **independent source of truth**: business requirements, test fixtures, approved examples, or “golden” tests. That is why **differential testing** must be combined with expected-behavior tests.

## 3. `switch` statement to `switch` expression: subtle places that can change

### 3.1. Before refactoring

Example mapping HTTP-like status codes to display strings:

```java
static String oldStatus(int code) {
    String result;
    switch (code) {
        case 200:
        case 201:
            result = "OK";
            break;
        case 404:
            result = "MISSING";
            break;
        case 500:
            throw new IllegalStateException("REMOTE_ERROR");
        default:
            result = "UNKNOWN";
            break;
    }
    return result;
}
```

This is an **illustrative method** with complete logic; place it inside a class and add imports if using APIs outside `java.lang`. The pair `case 200: case 201:` is **two labels sharing one statement group**. It intentionally makes both 200 and 201 return `"OK"`.

### 3.2. After refactoring

```java
static String newStatus(int code) {
    return switch (code) {
        case 200, 201 -> "OK";
        case 404 -> "MISSING";
        case 500 -> throw new IllegalStateException("REMOTE_ERROR");
        default -> "UNKNOWN";
    };
}
```

A `switch` expression yields a value, so you can `return switch(...)` directly. The **`case ... ->`** form does not fall through. With `case 200, 201`, a single branch can carry **multiple labels**.

If a branch needs multiple statements before producing a value, use:

```java
default -> {
    String message = "UNKNOWN";
    yield message;
}
```

This is an **illustrative branch** inside a switch expression. `yield` returns a value for the **`switch` expression**, unlike a switch statement's `break` and a method's `return`.

### 3.3. A faulty refactor that easily slips past review

```java
// Behaviorally wrong: forgot code 201.
return switch (code) {
    case 200 -> "OK";
    case 404 -> "MISSING";
    case 500 -> throw new IllegalStateException("REMOTE_ERROR");
    default -> "UNKNOWN";
};
```

This is an **illustrative snippet** inside a method returning `String`, not standalone. Before refactoring, code 201 returned `"OK"`; after the broken change it falls into `default` and returns `"UNKNOWN"`. The compiler still accepts it because the `switch` has `default`.

**How to catch it:** include both 200 **and 201** in the test suite. Testing only 200 is not enough.

### 3.4. Fall-through, return, throw, and exhaustiveness

Currently applicable rules:

- `case ... ->` **does not fall through** to the next branch.
- `case ... :` in a switch statement **can fall through** without an appropriate `break`/`return`/`throw`.
- **Do not mistakenly convert intentional fall-through** into independent `->` branches or accidentally drop a processing step.
- `throw` is abnormal completion; when converting to a switch expression, preserve the exact exception type, condition, and business information.
- A switch expression must be **exhaustive** per language rules, yet having `default` and compiling still **does not prove** business logic is right.
- For exhaustive enums, an explicit `default` might not be needed; when an enum evolves in another library version, check compatibility policy and how new constants are handled.

**What to test:** every existing branch, every label in multi-label cases, the default branch, exception paths, boundary-adjacent inputs, and in-branch side effects.

### 3.5. `switch` does not only differ by return value

Sometimes a `switch` statement performs several actions before returning/exiting. For example:

```java
switch (level) {
    case 1:
        audit("first");
        // Intentional fall-through.
    case 2:
        audit("second");
        break;
    default:
        audit("other");
}
```

This is an **illustrative snippet**, with `level` and `audit(...)` declared externally. If `level=1`, the trace is `first,second`. Mechanically refactoring to `case 1 -> audit("first")` and `case 2 -> audit("second")` will **alter the trace**, even though each individual branch looks reasonable. For code with effects, use a **spy** to record call order alongside result tests.

## 4. `instanceof` + cast to pattern matching: keep both condition and scope

### 4.1. Before

```java
static String oldType(Object value) {
    if (value instanceof String) {
        String text = (String) value;
        return "S:" + text.strip().toUpperCase(Locale.ROOT);
    }
    if (value instanceof Number) {
        Number number = (Number) value;
        return "N:" + number.longValue();
    }
    return "OTHER";
}
```

This is an illustrative method requiring `import java.util.Locale;`. With `value=null`, both `instanceof` conditions are **false**; the function returns `"OTHER"`.

### 4.2. After

```java
static String newType(Object value) {
    if (value instanceof String text) {
        return "S:" + text.strip().toUpperCase(Locale.ROOT);
    }
    if (value instanceof Number number) {
        return "N:" + number.longValue();
    }
    return "OTHER";
}
```

The pattern variable `text` or `number` is bound **when the match succeeds**. No explicit cast is needed. `instanceof` against `null` still returns false. **Do not reorder branches just to make code look tidier** if multiple conditions could match the same object.

### 4.3. Mandatory cases to test

| Input | Expected branch | Illustrative result |
| --- | --- | --- |
| `null` | No match | `OTHER` |
| `""` | `String` | `S:` |
| `" hello "` | `String`, strip and uppercase | `S:HELLO` |
| `String` with Unicode whitespace | `String` | Same `strip()` and `Locale.ROOT` applied |
| `Integer.valueOf(7)` | `Number` | `N:7` |
| `Double.valueOf(2.5)` | `Number` | `N:2` if using `longValue()` |
| `Long.valueOf(8)` | `Number` | `N:8` |
| `BigDecimal("123.45")` | `Number` | `N:123` |
| `new StringBuilder("hi")` | Neither `String` nor `Number` | `OTHER` |
| `Boolean.TRUE` | No match | `OTHER` |

The `Number.longValue()` results follow the **existing numeric conversion rule**, not business rounding. **Do not change `longValue()` to `Math.round(...)`** while only intending to remove casts; that would change behavior.

### 4.4. Flow scoping, `&&`, `||`, and null

A pattern variable is not an “always in scope” variable. With:

```java
if (value instanceof String s && !s.isBlank()) {
    System.out.println(s.length());
}
```

Java knows `s` is definitely assigned on the right-hand side of `&&`, because the right-hand side is only evaluated when the left-hand side is `true`. This is an **illustrative snippet** inside a method with an appropriately typed `value`.

**Watch out:** if the old version had an `if (value instanceof String)` branch that handled **empty strings too**, changing it to `instanceof String s && !s.isBlank()` **adds a new business condition**. Testing `""`, whitespace-only strings, and Unicode characters will catch the regression.

With `||`, you cannot use the pattern variable in parts executed regardless of branch, because the overall condition may be true while the pattern did not match. Java uses **flow-sensitive scope** to avoid reading an unassigned variable; reordering operators/expressions can also alter the order of side effects.

**Do not confuse pattern matching with allowing arbitrary casts:** `value instanceof String s` only matches if the runtime value is actually a `String`. `StringBuilder` implements `CharSequence`, but it is **not** a `String`. Changing the pattern to `CharSequence cs` **widens the matched set**, potentially breaking compatibility.

## 5. Implicit changes to verify when refactoring

### 5.1. `null`

- `null instanceof String` is `false`; pattern `null instanceof String s` is also `false`.
- With **classic `switch(String)`** in Java 17, `null` throws **`NullPointerException`** even when `default` is present. Converting statement to expression while adding `if (value == null) return "OTHER";` **changes behavior**, not just code aesthetics.
- From **Java 21**, Java supports `case null` in switch patterns via the standardized mechanism (JEP 441). If you intentionally add `case null`, document the contract change and update tests; do not treat it as a behavior-preserving refactor.
- For `Integer`, `Enum`, and nullable reference selectors, test similarly per the target Java version.

### 5.2. Strings and locale

- `switch(String)` matches string values by content, not `==` reference identity. Testing `new String("A")` guards against mistakenly refactoring to `if (s == "A")`.
- `toUpperCase()` without an explicit `Locale` can depend on the environment. In the test code, both versions use `Locale.ROOT` to lock the rule; do not accidentally switch between the two without reviewing impact.
- `strip()` and `trim()` are not identical for all kinds of Unicode whitespace. Changing them alongside cast removal can alter boundary values.
- Test empty strings, spaces, tabs, newlines, Unicode characters, casing data, and encoding if contractual.

### 5.3. Exceptions

Compare:
1. Never throw an exception where a value was previously returned.
2. Never return a value where an exception was previously thrown.
3. Same **exception type** for the same case.
4. Same error code or message if part of the contract.
5. Same side effects prior to throwing, if business-meaningful.

In a self-testing program, two outcomes can be wrapped as:

```java
record Outcome(boolean failed, String detail) {}
```

If code returns a value, `failed=false`; if it throws a `RuntimeException`, `failed=true` and `detail` holds normalized error info per **test policy**. **Do not catch `Throwable` unconditionally** and treat severe JVM errors (like `OutOfMemoryError`) as ordinary business outputs.

### 5.4. Side effects and evaluation order

A `switch` selector is evaluated according to specification order and evaluated once when entering the switch. However, **a refactor can accidentally duplicate this expression** into multiple branches or call an extra dependency.

Example:

```java
return switch (nextStatus()) {
    case 200 -> "OK";
    default -> "UNKNOWN";
};
```

This is an illustrative snippet where `nextStatus()` has a side effect. If the old logic called `nextStatus()` once, tests should confirm the new version also calls it once. This matters when reading a message queue, reading the clock, incrementing a counter, querying a database, or calling an API with side effects.

**Do not compare return values alone** when preceding operations matter. For async or concurrent code, distinguish contracts about **observable ordering** from unguaranteed thread scheduling details.

## 6. Designing a decision table before writing tests

Before converting code, record **each input branch and its expected outcome**. For example, for status mapping:

| Group | Input | Expected result/exception |
| --- | --- | --- |
| Grouped branch | 200 | `OK` |
| Grouped branch | 201 | `OK` |
| Not-found branch | 404 | `MISSING` |
| Throw branch | 500 | `IllegalStateException("REMOTE_ERROR")` |
| Default branch | 0, -1, 202, 409, 501 | `UNKNOWN` |
| `int` boundary values | `Integer.MIN_VALUE`, `Integer.MAX_VALUE` | `UNKNOWN` |

For `instanceof`, use the table in Section 4.3, adding subtypes/implementations that could match multiple branches and objects with business-invalid states.

**Case-selection rules:**
- Every individual branch, and **every label in a grouped case**.
- `default`/`else` and **non-matching** inputs.
- Boundary-adjacent values (e.g., 199/200/201/202).
- `null`, empty, whitespace, and Unicode.
- Exceptions, including failure paths.
- Subtypes/multiple interfaces where applicable.
- Inputs shared with legacy serialization/APIs if code lives in a library.
- Side effects/traces and idempotence where applicable.

Do not equate **high coverage** with behavioral equivalence. Branch coverage can reach 100% while a `case 201` label is missed if only 200 is tested to hit the success branch.

## 7. Complete Java 17+ example: intentional differential testing

This exercise creates a **single Java program** requiring no JUnit or external JDK dependencies. It holds both before and after refactorings and checks:

- `switch` on `int`: 13 selected cases and **5,000 pseudo-random inputs with a fixed seed**.
- Cases throwing `IllegalStateException` with business message.
- `instanceof`: 10 input types, including `null`, String, Number, and non-matching objects.
- `switch(String)`: 5 inputs, including `null` and a `new String("A")`.
- A selector with a side effect: each version reads the selector only once.
- An **intentionally broken** refactor: omitting `case 201`; tests must detect the discrepancy.

### 7.1. Full file `RefactoringCompatibilityDemo.java`

```java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Objects;
import java.util.Random;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import java.util.function.IntFunction;
import java.util.function.IntSupplier;

public class RefactoringCompatibilityDemo {
    record Outcome(boolean failed, String detail) {}

    static String beforeStatus(IntSupplier selector) {
        String result;
        switch (selector.getAsInt()) {
            case 200:
            case 201:
                result = "OK";
                break;
            case 404:
                result = "MISSING";
                break;
            case 500:
                throw new IllegalStateException("REMOTE_ERROR");
            default:
                result = "UNKNOWN";
                break;
        }
        return result;
    }

    static String afterStatus(IntSupplier selector) {
        return switch (selector.getAsInt()) {
            case 200, 201 -> "OK";
            case 404 -> "MISSING";
            case 500 -> throw new IllegalStateException("REMOTE_ERROR");
            default -> "UNKNOWN";
        };
    }

    static String oldStatus(int status) {
        return beforeStatus(() -> status);
    }

    static String newStatus(int status) {
        return afterStatus(() -> status);
    }

    static String brokenStatus(int status) {
        return switch (status) {
            case 200 -> "OK";
            case 404 -> "MISSING";
            case 500 -> throw new IllegalStateException("REMOTE_ERROR");
            default -> "UNKNOWN";
        };
    }

    static String oldType(Object value) {
        if (value instanceof String) {
            String text = (String) value;
            return "S:" + text.strip().toUpperCase(Locale.ROOT);
        }
        if (value instanceof Number) {
            Number number = (Number) value;
            return "N:" + number.longValue();
        }
        return "OTHER";
    }

    static String newType(Object value) {
        if (value instanceof String text) {
            return "S:" + text.strip().toUpperCase(Locale.ROOT);
        }
        if (value instanceof Number number) {
            return "N:" + number.longValue();
        }
        return "OTHER";
    }

    static String oldTextSwitch(String text) {
        switch (text) {
            case "A": return "ALPHA";
            case "B": return "BETA";
            default: return "OTHER";
        }
    }

    static String newTextSwitch(String text) {
        return switch (text) {
            case "A" -> "ALPHA";
            case "B" -> "BETA";
            default -> "OTHER";
        };
    }

    static Outcome observe(IntFunction<String> function, int input) {
        try {
            return new Outcome(false, function.apply(input));
        } catch (RuntimeException ex) {
            return new Outcome(true,
                    ex.getClass().getSimpleName() + ":" + ex.getMessage());
        }
    }

    static Outcome observeString(Function<String, String> function, String input) {
        try {
            return new Outcome(false, function.apply(input));
        } catch (RuntimeException ex) {
            return new Outcome(true, ex.getClass().getSimpleName());
        }
    }

    static void same(Object oldValue, Object newValue, String caseName) {
        if (!Objects.equals(oldValue, newValue)) {
            throw new AssertionError(caseName + ": before=" + oldValue
                    + ", after=" + newValue);
        }
    }

    public static void main(String[] args) {
        int[] boundaries = {
                Integer.MIN_VALUE, -1, 0, 199, 200, 201, 202,
                404, 409, 499, 500, 501, Integer.MAX_VALUE
        };
        for (int value : boundaries) {
            same(observe(RefactoringCompatibilityDemo::oldStatus, value),
                    observe(RefactoringCompatibilityDemo::newStatus, value),
                    "switch:" + value);
        }

        Random random = new Random(2026L);
        for (int i = 0; i < 5_000; i++) {
            int value = random.nextInt(2_001) - 1_000;
            same(observe(RefactoringCompatibilityDemo::oldStatus, value),
                    observe(RefactoringCompatibilityDemo::newStatus, value),
                    "random-switch:" + value);
        }

        Object[] objects = {
                null, "", " hello ", "\u2002x\u2002", Integer.valueOf(7),
                Double.valueOf(2.5), Long.valueOf(8),
                new BigDecimal("123.45"), new StringBuilder("hi"),
                Boolean.TRUE
        };
        for (int i = 0; i < objects.length; i++) {
            same(oldType(objects[i]), newType(objects[i]), "instanceof:" + i);
        }

        String[] texts = {null, "A", new String("A"), "B", "C"};
        for (String text : texts) {
            same(observeString(RefactoringCompatibilityDemo::oldTextSwitch, text),
                    observeString(RefactoringCompatibilityDemo::newTextSwitch, text),
                    "string-switch");
        }

        AtomicInteger beforeReads = new AtomicInteger();
        AtomicInteger afterReads = new AtomicInteger();
        same(beforeStatus(() -> {
                    beforeReads.incrementAndGet();
                    return 200;
                }),
                afterStatus(() -> {
                    afterReads.incrementAndGet();
                    return 200;
                }), "selector-value");
        same(1, beforeReads.get(), "old-selector-count");
        same(1, afterReads.get(), "new-selector-count");

        boolean regressionDetected = !Objects.equals(
                observe(RefactoringCompatibilityDemo::oldStatus, 201),
                observe(RefactoringCompatibilityDemo::brokenStatus, 201));
        same(true, regressionDetected, "intentional-regression");

        // Independent oracle from business requirements, not merely comparing two versions against each other.
        same("OK", newStatus(200), "golden-200");
        same("OK", newStatus(201), "golden-201");
        same("MISSING", newStatus(404), "golden-404");
        same("S:HELLO", newType(" hello "), "golden-type");
        same("ALPHA", newTextSwitch(new String("A")), "golden-string");

        System.out.println("fixedSwitchCases=" + boundaries.length);
        System.out.println("randomSwitchCases=5000");
        System.out.println("exception500=" +
                observe(RefactoringCompatibilityDemo::oldStatus, 500).detail());
        System.out.println("instanceofCases=" + objects.length);
        System.out.println("instanceofNull=" + newType(null));
        System.out.println("stringSwitchCases=" + texts.length);
        System.out.println("stringNullException=" +
                observeString(RefactoringCompatibilityDemo::oldTextSwitch, null).detail());
        System.out.println("selectorEvaluations=" + beforeReads.get()
                + "," + afterReads.get());
        System.out.println("intentionalRegressionDetected=" + regressionDetected);
        System.out.println("ALL_PASS");
    }
}
```

### 7.2. Compile and run commands

Using a **full JDK 17 or newer**, in the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 RefactoringCompatibilityDemo.java
java RefactoringCompatibilityDemo
```

**Expected output on JDK 17+ for the program above:**

```text
fixedSwitchCases=13
randomSwitchCases=5000
exception500=IllegalStateException:REMOTE_ERROR
instanceofCases=10
instanceofNull=OTHER
stringSwitchCases=5
stringNullException=NullPointerException
selectorEvaluations=1,1
intentionalRegressionDetected=true
ALL_PASS
```

**Verified output:** an equivalent program covering the methods and comparison checks was **compiled with `javac --release 17` and executed on a modern JDK** producing these exact ten lines. The additional "golden" assertions in the listing compare against verified values; they emit no extra stdout on success.

If any discrepancy occurs, `same(...)` throws `AssertionError` with the case name and the two compared values. On failure, **no `ALL_PASS` line appears**; the `java` process exits unsuccessfully.

### 7.3. Why does the test structure use `Outcome`?

Status 500 in `switch` **must throw** `IllegalStateException("REMOTE_ERROR")`. If one version returns `"UNKNOWN"` instead of throwing, comparing only output strings of other cases would miss the regression.

`observe(...)` turns:
- A successful call into `Outcome(false, value)`.
- A `RuntimeException` into `Outcome(true, "ClassName:message")`.

Because `Outcome` is a `record` (official feature from Java 16), `Objects.equals` structurally compares both fields directly. In the `switch(String)` test with `null`, `observeString(...)` intentionally normalizes to the **exception class name** (NPE) without comparing **source-context-dependent NPE messages**.

**Note:** Catching `RuntimeException` is only suitable for **recording an expected result in tests**, not as a general exception policy for production APIs. Do not broadly catch `Throwable` and mask critical system errors.

### 7.4. Why have both fixed and random cases?

- **13 fixed cases:** guarantee critical branches such as 200, 201, 404, 500 are called, along with `int` min/max and boundary-adjacent values.
- **5,000 pseudo-random cases:** expand test coverage with `new Random(2026L)`; a fixed seed keeps tests repeatable and debuggable.
- **Golden assertions:** key results are checked against **independent requirements**, not just “both versions return the same thing”.
- **Mutation/negative check:** `brokenStatus` drops 201; `intentionalRegressionDetected=true` proves the test suite actually catches a typical bug.
- **Side-effect counters:** both versions evaluate the selector exactly **once** as expected.

**Do not rely only on randomness:** `nextInt(...)` distribution might never hit a rare branch, so randomness **does not replace** branch/boundary tables. Conversely, 13 fixed cases alone do not replace real data cases or broad-domain properties.

### 7.5. Practical `instanceof` testing

The `objects` array contains:

- `null`, empty string, string with whitespace, string with Unicode space.
- Concrete subclasses of `Number`: `Integer`, `Double`, `Long`, `BigDecimal`.
- `StringBuilder`, an object that could be mistakenly matched as `String` if the pattern were widened to `CharSequence`.
- `Boolean` belonging to no branch.

When both versions return the same value, differential testing **PASSES**. If a refactor accidentally reorders branches or changes `Number.longValue()` to another conversion, several cases will catch it. In production, add the actual classes/interfaces of your system.

### 7.6. Testing `switch(String)`

`texts` contains:
- `null` to verify `NullPointerException` in both Java 17 versions.
- `"A"` and `new String("A")` to verify **string-content** matching rather than identity.
- `"B"` and `"C"` to test the remaining case and default.

If migrating to Java 21+ and wanting `case null`, **separate that into an intentional behavioral change**, add a new golden test to the contract, and update requirements before changing code.

## 8. From demo to JUnit/CI testing in real projects

The program above uses `AssertionError` to **avoid external library dependencies**. In a modern Java project with an automated test suite, the same strategy can be applied via **JUnit Jupiter 5** or the team's test runner.

### 8.1. Designing parameterized tests

Mental flow:

```text
given input
  |
  +--> before(input) --> Prior Outcome
  |
  +--> after(input)  --> New Outcome
                              |
                              v
                    assertEquivalent(...)
                              |
                              v
                 assertExpectedFromContract(...)
```

When building tests:
1. Preserve the **previous version** in a branch/commit or use a reference implementation not modified simultaneously.
2. Create **named test fixtures**, e.g. `status_200_success`, `status_201_success`, `status_500_throws`.
3. Use parameterized tests (`@MethodSource`, `@CsvSource`, or appropriate framework) so each input reports individually.
4. For exceptions, check `assertThrows` and defined business properties without depending on full stack traces unless contractual.
5. For stateful code, run each case on **independent objects/fixtures in identical initial state**.
6. For side effects, use fakes/spies recording traces and compare **ordering**.
7. For random/property-based testing, log **seed and failing input** for quick reproduction.
8. For public APIs, also test source and binary compatibility if refactoring touches signatures/modules; behavioral equivalence **does not automatically prove API compatibility**.

**You do not necessarily keep old code duplicated forever in production:** you can maintain a **golden corpus** from the previous release, storing input→outcome and state in test fixtures. Still, fixtures must be updated only **when an approved business change occurs**, never merely overwriting expected values to turn failing tests green.

### 8.2. Why is 100% branch coverage still not enough?

A test suite with only `status=200` already exercises the “OK” branch of the old code. After forgetting `case 201`, the “OK” branch of the new code is still exercised. Coverage can be high while **case 201** is broken.

Supplement with:
- **Decision-table coverage** for every label and label group.
- **Boundary-value testing** for domain-edge values.
- **Mutation testing** to see whether the test suite catches removing a case.
- **Differential testing** old/new across large input counts.
- **Property tests** for logical invariants (e.g., same status group gives same result, null behaves per contract).
- **Snapshot/approval tests** when output is structured; avoid snapshotting random/uncommitted details.

### 8.3. Testing the test suite against its own blind spots

A test that only compares `before(input)` with `after(input)` **without ever asserting a specific right value** can PASS even if both are broken together. That is why the demo adds:

```java
same("OK", newStatus(200), "golden-200");
same("OK", newStatus(201), "golden-201");
same("MISSING", newStatus(404), "golden-404");
same("S:HELLO", newType(" hello "), "golden-type");
```

This is an **illustrative snippet taken from `main`**. The values on the left must originate from **business requirements**, never generated automatically from the `after` version under test.

### 8.4. Testing with state and I/O

For code that writes logs, files, databases, or emits events, **matching return values may not be enough**. Given the same input:

- Configure two identical fixtures and isolate data before/after.
- Capture emitted events or write commands and compare by contract order/meaning.
- Inspect final state, call counts, and key data.
- Use fake clocks, random seeds, and fake dependencies to prevent nondeterminism.
- Do not compare uncommitted values verbatim such as wall-clock timestamps, random UUIDs, or thread scheduling.
- For races/concurrency, add dedicated tests or stress tests; do not let refactoring change locking/synchronization without reason.

## 9. Java version differences to watch

### Java 14: official `switch` expressions

Java 14 standardized `switch` expressions and `yield` in JEP 361. Current guidance should use:

```java
int result = switch (code) {
    case 1 -> 10;
    default -> {
        yield 0;
    }
};
```

This is an **illustrative snippet inside a method** with an appropriately typed `code`; do not use `break 10;` from earlier preview iterations.

### Java 16: official pattern matching `instanceof`

Syntax:

```java
if (value instanceof String s) {
    System.out.println(s.length());
}
```

became an **official feature in Java 16** and continues in Java 17+. It needs no `--enable-preview`; the main example compiles with `--release 17`.

### Java 21+: pattern matching for `switch`

Java 21 standardized pattern matching for `switch` (JEP 441), introducing new labels and `case null`. Illustrative Java 21+ example:

```java
static String classify(Object value) {
    return switch (value) {
        case null -> "NULL";
        case String s when s.isBlank() -> "BLANK";
        case String s -> "TEXT";
        default -> "OTHER";
    };
}
```

This snippet **is not part of the `--release 17` code in Section 7**. When converting from an `if-else instanceof` chain to a Java 21+ pattern switch, verify **ordering and pattern dominance/coverage, guards, null, type/case grouping**, and side effects. This is **no longer a simple 1:1 syntax conversion**, making the matrix cases in Section 6 even more critical.

## 10. Common refactoring mistakes and how to catch them

| Mistake | Behavior that may change | Test to add |
| --- | --- | --- |
| Dropping `case 201` when merging labels | 201 falls into default | Test every value in the group |
| Changing `case :` to `case ->` and forgetting intentional fall-through | Action in subsequent branch is lost | Compare trace and result |
| Replacing `break` with `yield` in the wrong place | Code fails to compile or returns wrong value | Compile + branch output tests |
| Adding `default` returning a new value | Masks missing-case or changes fallback | Golden tests, enum evolution |
| Turning an exception into a fallback value | Callers no longer observe prior error | `assertThrows`/Outcome tests |
| Changing business exception type or message | Breaks observable contract | Assert committed class, code, message |
| Evaluating selector an extra time during refactor | Increases side effects and cost | Spy/counter on selector calls |
| Converting `if (value instanceof String)` to `if (value instanceof String s && !s.isBlank())` | Empty strings switch branch | Test empty and blank strings |
| Changing `String` to `CharSequence` | Also captures `StringBuilder` | Test interface-implementing types |
| Reordering `instanceof` branches with subtype relations | Different branch selected | Test subtype objects |
| Replacing `longValue()` with `intValue()`/`round()` | Large numbers/decimals produce different values | Numeric boundary tests |
| Replacing `strip()` with `trim()` | Unicode whitespace differs | Test Unicode whitespace |
| Forgetting `null` with `instanceof` | Mistakenly assuming null matches pattern | Test `null` |
| Adding null handling to `switch(String)` absent in old code | NPE becomes a new return value | Test null + exception type |
| Using `==` instead of `switch` string matching | `new String("A")` fails to match | Test two objects with equal content |
| Converting `switch` expression to nested ternary with wrong precedence | Changes evaluation order or result type | Test side effects and type boundaries |
| Testing only happy path | No evidence for default/error paths | Error, boundary, null branches |
| Testing only unseeded randomness | Failures hard to reproduce | Fixed seed, print failing input |
| Relying only on coverage | Specific case dropped while branch still ran | Decision-table + mutation |
| Comparing only before/after | Can preserve old bugs | Independent golden/business tests |
| Comparing full stack trace after refactor | False positive failures from changed line numbers | Normalize per contract |
| Using Java 14 preview code in modern builds | Outdated code or fails to compile | Use official Java 17+ features |

## 11. Exercises with answers

**Question 1.** Why is compiling cleanly after converting a `switch` statement to an expression not enough?  
**Answer:** The compiler does not know every legacy business rule; case labels can be missed, or default, exceptions, or side effects changed while syntax remains valid.

**Question 2.** What rule does `case 200: case 201:` convert to when both return `OK`?  
**Answer:** `case 200, 201 -> "OK";`, with tests covering both 200 and 201.

**Question 3.** In a switch expression, why does `yield` differ from `break`?  
**Answer:** `yield` supplies the value of the switch expression, whereas `break` exits a switch statement/loop under current semantics.

**Question 4.** Can you conclude `case 0 -> ...` is a switch expression?  
**Answer:** No. Switch **statements** also support arrow rules; check whether the switch is being used as an expression yielding a value.

**Question 5.** What does `value instanceof String s` return when `value=null`?  
**Answer:** `false`; the pattern variable is not assigned/in scope in the true branch.

**Question 6.** Old code accepted any String; new code adds `&& !s.isBlank()`. Are they equivalent?  
**Answer:** No, empty/whitespace-only Strings change branch. This is a behavioral change requiring separate approval.

**Question 7.** With `default` in a Java 17 `switch(String)`, does `null` enter `default`?  
**Answer:** No. A null selector throws `NullPointerException` in a classic switch; tests must capture the exception.

**Question 8.** Why is testing `new String("A")` useful?  
**Answer:** It catches an incorrect refactor from **string content** matching to `==` reference comparison.

**Question 9.** What must refactoring tests compare besides the return value?  
**Answer:** Exceptions, side effects, operation ordering, state mutations, expression evaluation counts, and business error details if contractual.

**Question 10.** Does a fixed-seed random test replace boundary tests?  
**Answer:** No. Randomness can miss rare cases; explicit boundary values and decision tables are needed.

**Question 11.** Why are golden expected results needed in addition to comparing before/after?  
**Answer:** Both could be wrong together. Golden tests independently verify business requirements.

**Question 12.** What is the significance of `intentionalRegressionDetected=true` in the demo?  
**Answer:** The comparison suite detected that broken `brokenStatus` dropped case 201, proving it does not merely confirm two implementations always agree.

**Question 13.** If refactoring reorders `instanceof` conditions, what must be tested?  
**Answer:** Objects with subtypes/multiple implemented interfaces, null, and values matching each branch to detect altered branch selection.

**Question 14.** From which Java version is pattern matching `instanceof` an official feature?  
**Answer:** Java 16; in Java 17+ it needs no preview flags.

**Question 15.** When using a Java 21 pattern switch with `case null`, is it always a behavior-preserving refactor from a Java 17 String switch?  
**Answer:** No. If old code threw NPE on null and new code returns a value, that is a contract change; test and approve separately.

## 12. Practical workflow before merging a PR

A concise, auditable workflow:

1. **Freeze the contract**: document behavior to preserve (outputs, errors, side effects, null).
2. **Collect permitted real inputs** or sanitized fixtures without putting private data into repo/test logs.
3. **Build a decision table** covering every case/branch, default, errors, null, and boundaries.
4. **Run tests before refactoring**; if tests are already failing, clarify legacy bugs so they are not mistaken for new regressions.
5. **Refactor in small steps**: switch statement → expression or instanceof + cast → pattern. Do not mix in unrelated business changes.
6. **Run tests after refactoring**, comparing differential and golden expectations; verify side effects and exception types.
7. **Add random/property-based and mutation tests** proportional to risk; save seeds and minimal failing inputs.
8. **Verify builds against the target JDK**, e.g. `javac --release 17`, without accidentally using newer JDK preview features.
9. **Run CI/linter/static analysis** and code review; keep changes readable without needlessly opening permissions/modules.
10. **Merge with evidence**: list of cases, test results, JDK versions, remaining risks, and rationale for any behavioral change.

At minimum, a structural change should answer: “**With which inputs did we prove identical results, which exceptions and side effects did we check, and which cases remain uncovered?**”

## 13. Summary and official documentation

**Principle:** To prove a `switch` or `instanceof` refactoring did not alter behavior, do not judge merely by shorter code. Combine **decision tables + before/after comparison + independent business expectations + error/side-effect checks + boundary and seeded random cases**. The Java 17+ snippets in this lesson use **already official syntax**, relying on neither preview nor legacy APIs.

**Official, currently applicable documentation:**

- [Oracle Java SE 14 — Switch Expressions](https://docs.oracle.com/en/java/javase/14/language/switch-expressions.html): `switch` expressions, `case ... ->`, `yield` standardized from Java 14.
- [Oracle Java SE 16 — Pattern Matching for instanceof](https://docs.oracle.com/en/java/javase/16/language/pattern-matching-instanceof-operator.html): pattern type test syntax, cast, and flow scoping official from Java 16.
- [Oracle Java SE 17 — JLS `14.11 switch statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.11): switch statements, case labels, fall-through, and language rules.
- [Oracle Java SE 17 — JLS `15.28 switch expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.28): `switch` expressions, values, and evaluation rules.
- [Oracle Java SE 17 — JLS `15.20.2 instanceof](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.20.2): match conditions, null, and type patterns.
- [Oracle Java SE 17 — JLS `6.3 Pattern Variable Scope](https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.3): flow scoping of pattern variables.
- [Oracle Java SE 21 — JLS Switch Blocks](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11): `case null` and pattern switch syntax.
- [Oracle Java SE 23 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/23/language/switch-expressions-and-statements.html): official guide on exhaustiveness and modern branch forms.
