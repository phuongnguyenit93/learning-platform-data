# Verifying Behavior with Minimal Examples and Boundary Data (Java 14)

## Objectives

After this lesson, you will be able to: (1) translate a behavioral description into verifiable expected outcomes; (2) write short, standalone Java examples to distinguish correct and incorrect behavior; (3) choose typical, boundary, and out-of-domain inputs; (4) verify both return values and exceptions; (5) record clear enough evidence to reproduce and fix bugs.

This is a lasting Java skill. The main example uses a **switch expression**, syntax standardized in Java 14 and still supported on modern JDKs. The lesson does not rely on preview features or obsolete APIs.

## 1. What does verifying behavior actually verify?

**Observable behavior** is what a program commits to for specific inputs and state: return values, exceptions, data mutations, outputs, or side effects. When verifying, separate three things:

- **Expected rule (contract):** defined by problem requirements or API specifications, not derived by copying the algorithm under test.
- **Inputs and execution conditions:** values, data types, pre-call state, JDK version, and relevant dependencies.
- **Actual result:** value, exception type, message (if part of the contract), post-call state, and execution evidence.

A program printing plausible-looking output is not enough to prove correctness. Useful verification must answer: **For input X, what result is expected, why, and what would cause the check to fail?**

Example: a function takes an ISO day of the week from 1 (Monday) to 7 (Sunday). Our contract specifies 1–5 as workday, 6–7 as weekend, and numbers outside 1–7 must throw `IllegalArgumentException`. Returning "0 is a workday" is a bug even if the function runs without throwing an exception.

## 2. How to design a small, bug-catching check

1. **Write the contract first.** State the valid input domain, corresponding outputs/exceptions, rules for invalid values, and whether the function may mutate inputs or state. If the specification is unclear (for example, whether day 0 is normalized or rejected), clarify it before choosing expected results.
2. **Partition inputs into equivalence classes.** Values expected to follow the same rule can be represented by a few samples, while keeping branch transition points. For ISO days: 1–5, 6–7, less than 1, and greater than 7.
3. **Pick boundary values.** For a closed integer range [min, max], prioritize `min − 1`, `min`, `min + 1`, `max − 1`, `max`, `max + 1` *when those values are representable in the type used*. Internal group transition points are boundaries too: 5/6 in the day example.
4. **Build a minimal runnable example.** One class, one method under test, a few fixed inputs, and a clear comparison are usually enough to reproduce an issue. Remove keyboard input, networking, databases, wall-clock time, or random state unless those are what you are testing.
5. **Keep expected independent from actual.** Never call the function under test to compute the expected value. When the result is wrong, the check must fail loudly, for example by throwing `AssertionError`.
6. **Run, compare, and reproduce.** Record the command used, JDK version when relevant, failing input, expected, actual, or stack trace. After fixing, re-run both the previously failing input and the previously passing representative inputs.

You need **a few purposeful examples**, not just one "happy-path" input. Boundary test cases frequently catch `<`/`<=` bugs, swapped categories, missing `default` branches, exception-handling errors, or integer overflow.

## 3. Complete example: verifying a Java 14 switch expression

### Contract and test cases

Build the method `classifyIsoDay(int day)`:

| Input | Expected result | Role |
| --- | --- | --- |
| `1` | `WORKDAY` | Valid lower bound |
| `5` | `WORKDAY` | Immediately before group boundary |
| `6` | `WEEKEND` | Immediately after group boundary |
| `7` | `WEEKEND` | Valid upper bound |
| `0` | `IllegalArgumentException` | Immediately below valid range |
| `8` | `IllegalArgumentException` | Immediately above valid range |
| `-1` | `IllegalArgumentException` | Another negative input |

This example checks return values and **explicitly verifies expected exceptions**; an exception of the right type on an invalid case is a PASS. The exception message is also checked because *this example's contract* specifies it; for other APIs, check the message only if the specification truly commits to it.

Create the file **`BoundaryChecks.java`**:

```java
public final class BoundaryChecks {
    private BoundaryChecks() {
    }

    // Contract: 1..5 => WORKDAY, 6..7 => WEEKEND,
    // other integers => IllegalArgumentException.
    static String classifyIsoDay(int day) {
        return switch (day) {
            case 1, 2, 3, 4, 5 -> "WORKDAY";
            case 6, 7 -> "WEEKEND";
            default -> throw new IllegalArgumentException(
                    "isoDay must be from 1 to 7: " + day);
        };
    }

    private static void expectType(int day, String expected) {
        String actual = classifyIsoDay(day);
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "day=" + day + ", expected=" + expected
                    + ", actual=" + actual);
        }
        System.out.println("PASS day=" + day + " -> " + actual);
    }

    private static void expectInvalid(int day) {
        String expectedMessage = "isoDay must be from 1 to 7: " + day;
        try {
            classifyIsoDay(day);
            throw new AssertionError(
                    "Expected IllegalArgumentException for day=" + day);
        } catch (IllegalArgumentException ex) {
            if (!expectedMessage.equals(ex.getMessage())) {
                throw new AssertionError(
                        "Wrong exception message for day=" + day, ex);
            }
            System.out.println(
                    "PASS day=" + day + " -> IllegalArgumentException");
        }
    }

    public static void main(String[] args) {
        expectType(1, "WORKDAY");
        expectType(5, "WORKDAY");
        expectType(6, "WEEKEND");
        expectType(7, "WEEKEND");
        expectInvalid(0);
        expectInvalid(8);
        expectInvalid(-1);
        System.out.println("ALL 7 CHECKS PASSED");
    }
}
```

Compile and run from the directory containing the file, with **JDK 17+**:

```bash
javac --release 14 BoundaryChecks.java
java BoundaryChecks
```

The `--release 14` flag instructs the compiler to use the Java 14-compatible language level and API set for this example. It **does not replace** actually running on JDK 14 if you are investigating runtime differences between versions. If using JDK 14 directly, you can run `javac BoundaryChecks.java` followed by `java BoundaryChecks`.

**Expected stdout:**

```text
PASS day=1 -> WORKDAY
PASS day=5 -> WORKDAY
PASS day=6 -> WEEKEND
PASS day=7 -> WEEKEND
PASS day=0 -> IllegalArgumentException
PASS day=8 -> IllegalArgumentException
PASS day=-1 -> IllegalArgumentException
ALL 7 CHECKS PASSED
```

### Why does this example prove what needs to be tested?

- `switch` **returns a value**; the `->` arrow branches do not fall through to the next branch. This is the stable behavior of switch expressions since Java 14.
- `5` and `6` sit on opposite sides of the category change; testing only `2` and `7` would easily miss a boundary classification error.
- `0` and `8` sit right outside both ends of the allowed range; adding `-1` also checks the negative-number group.
- `expectType` uses fixed expected strings rather than computing expected by calling `classifyIsoDay`. A mismatch halts the program with `AssertionError`.
- `expectInvalid` fails if the method *does not throw* an exception or throws one with a different message than specified. A wrong exception type also causes the check to fail rather than being counted as a PASS.
- The line `ALL 7 CHECKS PASSED` executes only after all seven cases finish. This is runtime evidence for **the seven defined cases**, not proof that every possible input has been tested.

**Try introducing an intentional bug:** change `case 6, 7` to just `case 7`, letting `6` fall into `default`. Re-run; the `expectType(6, "WEEKEND")` check will fail. Restore the correct code after the experiment. A good verification check must catch the bug it claims to guard against.

## 4. Choosing boundary data by problem category

Do not apply the same input table to every API. Boundaries can be numeric limits, condition transitions, lengths, states, or special cases of a data type.

| Data type / behavior | Representative cases | What to confirm |
| --- | --- | --- |
| Bounded integer `0..100` | `-1, 0, 1, 99, 100, 101` | Whether boundary conditions include or exclude endpoints; rules for out-of-range values |
| Integer overflow | `Integer.MAX_VALUE + 1` | `int` addition can overflow and wrap around; if the contract requires overflow detection, use `Math.addExact` and assert `ArithmeticException` |
| Minimum integer | `Integer.MIN_VALUE` | `Math.abs(Integer.MIN_VALUE)` stays negative because the mathematical absolute value does not fit in `int`; consider widening to `long` before taking the absolute value |
| Strings | `null`, `""`, `" "`, single char, Unicode | Distinguish absent object, empty string, and whitespace-only string; `isEmpty()` differs from `isBlank()` |
| Collections / arrays | Empty, 1 element, multiple elements, index `-1` or `size` | Search behavior, out-of-bounds access, updates, element ordering |
| Floating-point | `0.0`, `-0.0`, `NaN`, infinity, values near threshold | Do not compare approximate values with `==` when rounding error exists; `NaN == NaN` is `false` |
| Date / time | End of month, leap year, day or timezone transitions | Use `java.time`; specify zone and validity rules explicitly, avoiding unnecessary dependence on the system clock |
| Object parameters | `null` and valid objects | Does the API allow `null` or throw an exception? Do not guess; read the contract |
| Immutable data | Lists created with `List.of(...)` | Disallows structural mutation and `null` elements; verify exceptions if part of requirements |
| State / operation order | Single call, repeated calls, out-of-order calls | Whether results depend on initial state, unintended mutations, or shared data |

Two tiny examples of integer boundaries (these APIs remain current):

```java
int wrapped = Integer.MAX_VALUE + 1;
// wrapped == Integer.MIN_VALUE (int overflow)

long safe = Math.abs((long) Integer.MIN_VALUE);
// safe == 2147483648L

// Math.addExact(Integer.MAX_VALUE, 1)
// will throw ArithmeticException instead of silently overflowing.
```

This is an **illustrative snippet**, not a standalone Java program: you can place it inside a method to experiment. Note the cast to `long` **before** calling `Math.abs`; if you call `Math.abs(int)` first and cast afterward, the value is already wrong from the previous step.

For arithmetic boundaries, do not compute `max + 1` using the very type that cannot represent it when building an expected value. Use a wider type (when it has enough capacity), `BigInteger`, or assert the exception per the contract.

## 5. From minimal reproducers to reliable tests

**A minimal reproducer** should contain only the failing input, the call under investigation, and a check that can fail. When real code spans multiple layers, trim parts away while keeping the exact condition needed for the bug to surface. Record actual input values rather than just noting "fails occasionally."

**Compare programmatically, not just by eye:** `System.out.println` helps observation, but does not replace assertions. Java's `assert` keyword is disabled by default unless run with `-ea`. That is why the example explicitly throws `AssertionError`; it verifies directly when run with `java BoundaryChecks` as instructed. In real projects, you can translate the same contract and data table to JUnit Jupiter using parameterized tests and `assertThrows`; when using a framework, declare the dependency and run it with the project's test runner.

**Triage failures after a check:** if actual differs from expected, investigate whether the mistake is in the specification, test data, comparison logic, or code under test. Do not change expected values just to make a check pass. For exceptions, check both the exception type and the origin in the stack trace; sometimes the failure happens during test-data setup rather than in the branch under examination.

**Verify reproducibility:** record `java -version`, compile/run commands, a short source file, and the actual output. When behavior depends on the JDK version, test separately on the exact supported runtime. Testing across multiple versions is meaningful only when runtime behavior or compatibility is part of the requirement.

**Follow up after the minimal check:** integrate into the automated test suite, add a regression test for the fixed bug, test additional input partitions, and verify side effects if applicable. Minimal examples do not replace integration, concurrency, performance, or security testing when those properties are required.

## 6. Common mistakes and how to avoid them

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Testing only a normal value | Misses `<=`/`<` conditions and branching near boundaries | Test just below, right at, and just above boundaries |
| Not defining expected before running | Easy to treat arbitrary output as "correct" | Write the contract and expected table independently |
| Catching `Exception` too broadly and treating as PASS | Can mask an unrelated failure | Verify the exact exception type and contract-mandated details |
| Only printing results to console | Does not fail automatically when expected differs from actual | Use comparisons and assertions that always execute |
| Mixing up `null` with `""` or blank strings | Easily causes `NullPointerException` or misclassification | Separate groups clearly per the API contract |
| Depending on wall-clock time, locale, or random data | Results are not reliably repeatable | Fix inputs; supply `Clock`/`ZoneId` when needed |
| Claiming JDK compatibility from compilation alone | Compiling does not confirm runtime behavior | Run on the actual target runtime when required |
| Copying expected output from actual output | The check has no bug-detection power | Compute expected from business rules/specs independently |
| Changing multiple things before re-running | Hard to tell which edit changed the outcome | Make small edits, re-run the failing case and representative suite |

## 7. Self-practice and completion criteria

Write a function `shippingFee(int itemCount)` following a sample contract: quantity `< 0` throws `IllegalArgumentException`; `0` returns `0`; `1..4` returns `20_000`; `5` or more returns `0`. Draft the expected table **before** coding and verify at least the cases `-1, 0, 1, 4, 5, 6`. If users can pass very large quantities, also test `Integer.MAX_VALUE`; avoid unnecessary arithmetic that could overflow. This is an exercise in defining contracts and checking exact thresholds, not a real-world shipping fee rule.

A verification exercise is complete when it includes:

- A contract clearly stating valid/invalid inputs, expected results, and exceptions.
- At least one typical case, cases adjacent to every important boundary, and invalid inputs suited to the data type.
- Short compilable/runnable code, a check that reports failures automatically, and reproducible stdout or test results.
- Expected values independent of the code under test; when an intentional bug is injected into a boundary branch, the corresponding test must detect it.
- Whenever code changes, re-run the failing case and previously passing cases; if requirements depend on runtime, record and test the required JDK version.

Core mindset: **every minimal example must answer a clear question; every boundary input must target an error-prone assumption; every PASS must come from a real check.**