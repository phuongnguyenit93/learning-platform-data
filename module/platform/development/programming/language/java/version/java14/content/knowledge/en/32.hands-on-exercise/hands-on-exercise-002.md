# Testing `yield`, `throw` Branches, and Mixed Result Types in Switch Expressions

## 1. Objective of This Hands-On Practice

Since **Java 14**, the `switch expression` has been a **standard** language construct under JEP 361. Unlike traditional `switch statements`, which primarily execute statements, a switch expression **produces a result** used in an assignment, method call, or larger expression. However, a branch can **throw an exception** instead of producing a result. Other valid branches can produce **different data types**.

The lesson **"Testing `yield`, `throw` Branches, and Mixed Result Types"** in the **Hands-On Practice** section focuses on three axes:

- **`yield`**: proving that every path produces the expected value, including arrow blocks, colon label groups, and conditionals inside blocks.
- **`throw`**: proving that error branches throw the exact **exception class**, carry the application-defined message, and do not continue executing another branch.
- **Mixed result types**: proving how the compiler and runtime handle `int`, `double`, and `String` when a switch expression has a target type of `Object`, `Number`, or uses type inference with `var`.

To ensure reliable results, this lesson includes a **complete Java 17+ program** that runs **26 assertions**, a **branch matrix**, four **examples the compiler must reject**, guidance on interpreting output, and self-check exercises.

**Special Note:** Only use Java rules still valid on Java 17 and modern JDKs. Switch expression syntax has been **standardized since Java 14**, does not use historical preview techniques, and does not rely on primitive switch selectors that remain in preview in some newer JDKs.

## 2. Reviewing Standard Syntax

### 2.1. Direct arrow expression

~~~java
int letters = switch (day) {
    case "MONDAY", "FRIDAY" -> 6;
    case "TUESDAY" -> 7;
    default -> 0;
};
~~~

This is a code snippet placed inside a method with a `String day` variable. With `case L -> expression;`, the expression itself produces the result; **no additional `yield` is needed**. Arrow cases do not automatically fall through to other cases.

### 2.2. Arrow block must `yield` when producing a result

~~~java
int letters = switch (day) {
    case "MONDAY" -> {
        int length = "MONDAY".length();
        yield length;
    }
    case "TUESDAY" -> 7;
    default -> 0;
};
~~~

When `->` is followed by a block `{ ... }`, you can write multiple statements, log, or branch before producing a value. `yield length;` **delivers the value to the enclosing switch expression**, rather than returning from the entire method. If a block can complete normally without `yield` or `throw`, the compiler reports an error.

### 2.3. Colon labels and `yield`

~~~java
String category = switch (code) {
    case 10:
    case 11:
        yield "PAIR";
    case 12:
        yield "ONE";
    default:
        yield "OTHER";
};
~~~

This is also a code snippet inside a method with `int code`. `case 10:` and `case 11:` are two labels sharing a single statement group. In a switch expression, `yield` produces the value; **`break;` cannot replace `yield`**. Testing must still cover **both inputs 10 and 11**, even though they share the same code block.

### 2.4. A `throw` branch does not produce a result

~~~java
String category = switch (code) {
    case 0 -> "READY";
    case 1 -> {
        String state = "RUNNING";
        yield state;
    }
    default -> throw new IllegalArgumentException(
            "unknown code: " + code);
};
~~~

`throw` is a valid abrupt completion for a branch. It **does not produce a `String` result type**, is not `yield null`, and does not fall through to `default` afterward. The caller receives the exception if no other handler catches it.

## 3. Type Rules: Poly Expressions and Standalone Expressions

The Java 17 JLS distinguishes two contexts:

- **Poly expression**: a switch expression in a position with a **target type** (such as assignment or invocation), where result expressions are checked for compatibility with the target.
- **Standalone expression**: the compiler infers the switch type from its result expressions; if all are numeric, **numeric promotion** applies; if mixed reference/primitive types are not purely numeric, boxing and **least upper bound** may be used.

A `throw` branch **does not contribute a value-producing result expression** to type determination.

| Context | Value branches | Testing implication |
|---|---|---|
| `Object result = switch (...)` | `7`, `2.5`, `"READY"` | Primitives are boxed; runtime types are `Integer`, `Double`, `String` |
| `Number number = switch (...)` | `10`, `2.5` | `Number` is the target type; the two runtime wrappers remain distinct |
| `var result = switch (...)` | `4`, `2.5` | Standalone numeric promotion yields `double`; branch 4 becomes `4.0` |
| `String text = switch (...)` | `"OK"`, `"OTHER"` | Every result expression must be compatible with `String` |
| `int count = switch (...)` | `0`, `1`, `throw ...` | `throw` need not produce an `int`; normal paths must produce an `int` |

### 3.1. `Object` target preserves multiple runtime types

~~~java
Object value = switch (code) {
    case 0 -> 7;
    case 1 -> 2.5;
    case 2 -> "READY";
    default -> throw new IllegalArgumentException("bad code");
};
~~~

If `code` is 0, the runtime object is `Integer(7)`; if 1, `Double(2.5)`; if 2, `String("READY")`. This **does not mean every mixed-type switch automatically has static type `Object`**. Here, **we explicitly chose `Object` as the target type** so all result expressions are compatible.

Do not use `value.toString()` as a type check: two values can print identically despite having different runtime types. Check values with `equals` and types with `getClass()` or `instanceof`.

### 3.2. `Number` target preserves each branch's boxing

~~~java
Number n = switch (code) {
    case 0 -> 10;
    case 1 -> 2.5;
    default -> throw new IllegalArgumentException("bad number code");
};
~~~

`10` is boxed into `Integer`, `2.5` into `Double`. Because the target type is `Number`, Java does not force both runtime objects to become `Double`. Testing the **runtime class** catches API contract changes caused by refactoring.

### 3.3. `var` with numeric results

~~~java
var n = switch (code) {
    case 0 -> 4;
    case 1 -> 2.5;
    default -> throw new IllegalArgumentException("bad number code");
};
~~~

`var` is inferred from the standalone switch expression. With `int` and `double`, the result is `double` via numeric promotion. The value for branch 0 will be `4.0`, unlike `Integer(4)` in an `Object`-target switch.

**Do not assume `var` always infers `Object` when branch types differ.** For result expressions of different reference types, the compiler may infer a least upper bound type, or even an intersection type. To keep APIs and tests clear, choose a domain-meaningful type or declare `Object`/`Number` when mixed types are truly required.

### 3.4. Not all types are compatible with the target

~~~java
String text = switch (code) {
    case 0 -> "OK";
    default -> 7;
};
~~~

This is an **intentionally invalid snippet**: `int` is incompatible with the target type `String`. Do not try to force `(String)(Object)7`, which merely defers the error to runtime. If you want text, use `Integer.toString(7)`; if the API truly allows numbers and strings, choose an appropriate target type or design a meaningful result type.

### 3.5. A switch with only `throw` is also invalid

~~~java
int number = switch (code) {
    case 0 -> throw new IllegalStateException();
    default -> throw new IllegalArgumentException();
};
~~~

In Java 17, a switch expression **must have at least one result expression**. If all branches only throw, the compiler rejects it even though all paths complete abruptly. For exception-only logic, a switch **statement** is appropriate; do not force a valueless switch expression.

## 4. Test Matrix to Cover

Before running code, clearly list inputs, outputs, runtime types, and side effects.

### 4.1. Paths of the `mixed` method

| `code` | Rule | Expected value | Runtime type | Trace |
|---|---|---|---|---|
| `0` | Arrow block `yield 7` | `7` | `Integer` | `i` |
| `1` | Arrow block `yield 2.5` | `2.5` | `Double` | `d` |
| `2` | Arrow block `yield "READY"` | `READY` | `String` | `t` |
| `3` | `throw IllegalArgumentException` | None | Exception | Unchanged |
| `99` | `default` yield | `OTHER` | `String` | `x` |

When calling 0, 1, 2, 99, and then 3 sequentially on the same `StringBuilder`, the trace must equal **`idtx`**. Testing the trace confirms that the error path does not accidentally run another branch or leave behind unwanted side effects.

### 4.2. Paths of the `grouped` method

| code | premium | Expected | What to verify |
|---|---|---|---|
| 10 | false | `PAIR` | First colon label |
| 11 | true | `PAIR` | Second colon label |
| 12 | true | `VIP` | `yield` inside `if` |
| 12 | false | `STANDARD` | `yield` on the remaining path |
| 13 | false | `IllegalStateException` | Throw branch |
| 100 | false | `OTHER` | Default |

A case with multiple labels and internal conditions **cannot be considered adequately tested** just because one arbitrary input to that case succeeds.

### 4.3. Numeric and enum

The `numeric` method uses target `Number`, testing both values **and** `Integer`/`Double` classes. The `promoted` method uses `var` and checks `4.0`/`2.5`. The `state` method switches on enum `NEW`/`DONE` without a default because the enum is exhaustively covered, while also testing that a `null` input in Java 17 throws `NullPointerException`.

## 5. Principles for Writing Reliable Tests

**First — value and type must be tested separately for mixed results.** `Integer(7)` and `Double(7.0)` can render identically in certain formats; checking the runtime class proves the API returns the exact type.

**Second — test `throw` branches using the exact exception class.** Catching any `Exception` and passing the test can accidentally accept a buggy `NullPointerException`. For application-created messages, you can assert the exact message. For JVM-generated messages, avoid brittle full-text assertions.

**Third — test defaults, enums, and conditional yield paths.** The Java compiler checks exhaustiveness, but does not replace behavioral testing of each case.

**Fourth — distinguish compile-time failures from runtime exceptions.** Code with invalid `yield` or incompatible target types cannot be tested with `assertThrows` because it will not even compile.

**Fifth — do not rely on Java `assert` by default to measure test suite correctness.** The `assert` keyword can be disabled unless running with `java -ea`. The exercise below uses a helper that explicitly throws `AssertionError` so checks always execute; in real projects, JUnit can be used.

## 6. Complete Java 17+ Program: 26 Assertions

Save the program as **`SwitchYieldMixedTest.java`**. This is a self-running class requiring no libraries outside the JDK. The code below was compiled and run with `javac --release 17`. `yield` branches, `throw`, type boxing/promotion, enums, and null are all verified with real comparisons.

~~~java
import java.util.Objects;

public final class SwitchYieldMixedTest {
    enum State { NEW, DONE }
    private static int assertions;

    static Object mixed(int code, StringBuilder trace) {
        return switch (code) {
            case 0 -> { trace.append("i"); yield 7; }
            case 1 -> { trace.append("d"); yield 2.5; }
            case 2 -> { trace.append("t"); yield "READY"; }
            case 3 -> throw new IllegalArgumentException("bad code: 3");
            default -> { trace.append("x"); yield "OTHER"; }
        };
    }

    static String grouped(int code, boolean premium) {
        return switch (code) {
            case 10:
            case 11:
                yield "PAIR";
            case 12:
                if (premium) {
                    yield "VIP";
                }
                yield "STANDARD";
            case 13:
                throw new IllegalStateException("blocked: 13");
            default:
                yield "OTHER";
        };
    }

    static Number numeric(int code) {
        return switch (code) {
            case 0 -> 10;
            case 1 -> 2.5;
            default -> throw new IllegalArgumentException("number: " + code);
        };
    }

    static double promoted(int code) {
        var result = switch (code) {
            case 0 -> 4;
            case 1 -> 2.5;
            default -> throw new IllegalArgumentException("promoted: " + code);
        };
        return result;
    }

    static String state(State state) {
        return switch (state) {
            case NEW -> "new";
            case DONE -> "done";
        };
    }

    static void equal(Object expected, Object actual, String label) {
        assertions++;
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                    label + " expected=" + expected + " actual=" + actual);
        }
    }

    static void sameType(Class<?> expected, Object value, String label) {
        assertions++;
        if (value == null || value.getClass() != expected) {
            throw new AssertionError(
                    label + " expectedType=" + expected.getName());
        }
    }

    static void throwsExactly(Class<? extends Throwable> expected,
                              String expectedMessage, Runnable action) {
        assertions++;
        try {
            action.run();
        } catch (Throwable actual) {
            if (actual.getClass() == expected
                    && (expectedMessage == null
                        || Objects.equals(expectedMessage, actual.getMessage()))) {
                return;
            }
            throw new AssertionError("wrong exception: " + actual, actual);
        }
        throw new AssertionError("expected " + expected.getSimpleName());
    }

    public static void main(String[] args) {
        StringBuilder trace = new StringBuilder();
        Object i = mixed(0, trace);
        Object d = mixed(1, trace);
        Object t = mixed(2, trace);
        Object x = mixed(99, trace);

        equal(7, i, "int value");
        sameType(Integer.class, i, "int type");
        equal(2.5, d, "decimal value");
        sameType(Double.class, d, "decimal type");
        equal("READY", t, "text value");
        sameType(String.class, t, "text type");
        equal("OTHER", x, "fallback value");
        throwsExactly(IllegalArgumentException.class, "bad code: 3",
                () -> mixed(3, trace));
        equal("idtx", trace.toString(), "yield/throw trace");

        equal("PAIR", grouped(10, false), "colon 10");
        equal("PAIR", grouped(11, true), "colon 11");
        equal("VIP", grouped(12, true), "nested first yield");
        equal("STANDARD", grouped(12, false), "nested second yield");
        equal("OTHER", grouped(100, false), "colon fallback");
        throwsExactly(IllegalStateException.class, "blocked: 13",
                () -> grouped(13, false));

        Number n0 = numeric(0);
        Number n1 = numeric(1);
        equal(10, n0, "poly int");
        sameType(Integer.class, n0, "poly Integer");
        equal(2.5, n1, "poly double");
        sameType(Double.class, n1, "poly Double");
        throwsExactly(IllegalArgumentException.class, "number: 9",
                () -> numeric(9));

        equal(4.0, promoted(0), "numeric promoted int");
        equal(2.5, promoted(1), "numeric promoted double");
        throwsExactly(IllegalArgumentException.class, "promoted: 9",
                () -> promoted(9));

        equal("new", state(State.NEW), "enum new");
        equal("done", state(State.DONE), "enum done");
        throwsExactly(NullPointerException.class, null, () -> state(null));

        System.out.println("mixed=" + i.getClass().getSimpleName() + ":"
                + i + "," + d.getClass().getSimpleName() + ":" + d
                + "," + t.getClass().getSimpleName() + ":" + t);
        System.out.println("trace=" + trace);
        System.out.println("numeric=" + n0.getClass().getSimpleName()
                + "," + n1.getClass().getSimpleName());
        System.out.println("promoted=" + promoted(0) + "," + promoted(1));
        System.out.println("grouped=" + grouped(10, false) + ","
                + grouped(12, true) + "," + grouped(12, false));
        System.out.println(
                "exceptions=IllegalArgumentException,IllegalStateException,NullPointerException");
        System.out.println("PASS assertions=" + assertions);
    }
}
~~~

### Compile and Run Commands

~~~bash
javac --release 17 SwitchYieldMixedTest.java
java SwitchYieldMixedTest
~~~

No preview features need to be enabled. Run from the directory containing the source, with `javac` and `java` from a suitable JDK on `PATH`. If a check fails, the helper throws `AssertionError` and will not print the final `PASS` line.

### Actual Verified Stdout

~~~text
mixed=Integer:7,Double:2.5,String:READY
trace=idtx
numeric=Integer,Double
promoted=4.0,2.5
grouped=PAIR,VIP,STANDARD
exceptions=IllegalArgumentException,IllegalStateException,NullPointerException
PASS assertions=26
~~~

**Number of assertions** verified:

| Group | Values/branches/types | Checks |
|---|---|---:|
| `mixed` | int/double/text, types, fallback, throw, and trace | 9 |
| `grouped` | Two labels, two yield paths, fallback, throw | 6 |
| `numeric` | Two values, two runtime wrapper types, throw | 5 |
| `promoted` | 4.0, 2.5, and throw | 3 |
| `state` | NEW, DONE, and null | 3 |
| **Total** | | **26** |

### Why does the exception helper pass `null` for `expectedMessage`?

In `throwsExactly`, the parameter `expectedMessage == null` means **do not check the message**, not an expectation that the exception's message must actually be null. A JVM-generated `NullPointerException` may contain a **Helpful NPE message**, which varies across compilers/JDKs. When testing `state(null)`, what matters is the exact exception type; the specific message is not managed by the application.

### Why does `trace` matter?

Four successful calls `mixed(0,1,2,99)` append `i`, `d`, `t`, `x`. After `mixed(3, trace)` throws an error, `trace` must remain unchanged. If `default` ran after `throw`, if branches were misrouted, or if the code had extra side effects, one of the checks would fail.

### Difference between `numeric` and `promoted`

`numeric(0)` returns a `Number` holding an `Integer`, while `promoted(0)` returns a primitive `double` equal to `4.0`. Both are valid; do not refactor `Number` to `var` and assume the runtime type contract stays the same.

### Enum exhaustiveness

`State` has only `NEW` and `DONE`, so `state(State)` can omit `default` in Java 17. If a constant is added to the enum and the code is recompiled, the compiler forces you to handle all branches. If a binary enum changes without recompiling dependent code, runtime behavior can differ; proper versioning and regression tests are needed.

## 7. Examples the Compiler Must Reject

The executable test suite above passed. To verify **invalid rules**, create **four separate files**, run `javac --release 17` on each, and expect a **non-zero exit code**. The examples below are intentionally invalid code and **must not be placed into the runnable file**.

### 7.1. Do not use `break` with a value

Save `InvalidBreak.java`:

~~~java
class InvalidBreak {
    static int bad(int x) {
        return switch (x) {
            case 0: break 7;
            default: yield 8;
        };
    }
}
~~~

In Java 17+ switch expressions, the syntax `break 7;` is **invalid**. The way to return a result in a colon group is `yield 7;`. This is a test rejecting old inapplicable syntax, not an instruction to use a legacy feature.

### 7.2. Arrow block missing `yield`

Save `InvalidMissingYield.java`:

~~~java
class InvalidMissingYield {
    static int bad(int x) {
        return switch (x) {
            case 0 -> {
                System.out.println("side effect");
            }
            default -> 1;
        };
    }
}
~~~

The compiler rejects this because the block has a path that **completes normally without providing a value**. One diagnostic observed from `javac` is `switch rule completes without providing a value`. Fix it with `yield 0;` after the side effect, or `throw` if the branch genuinely represents a business error.

### 7.3. Mixed result incompatible with target `String`

Save `InvalidMixedTarget.java`:

~~~java
class InvalidMixedTarget {
    static String bad(int x) {
        return switch (x) {
            case 0 -> "text";
            default -> 7;
        };
    }
}
~~~

Result expression `7` cannot be assigned to a `String` target. If you want text, use `Integer.toString(7)`; if the API is genuinely mixed, choose a type that permits mixed results and test runtime types.

### 7.4. All branches only `throw`

Save `InvalidNoValue.java`:

~~~java
class InvalidNoValue {
    static int bad(int x) {
        return switch (x) {
            case 0 -> throw new IllegalStateException();
            default -> throw new IllegalArgumentException();
        };
    }
}
~~~

The JLS requires a switch expression to have at least **one result expression**. If the goal is purely to choose an exception to throw, use a switch statement instead of forcing a nonexistent result.

### Verifying with `javac`

~~~bash
javac --release 17 InvalidBreak.java
javac --release 17 InvalidMissingYield.java
javac --release 17 InvalidMixedTarget.java
javac --release 17 InvalidNoValue.java
~~~

**All of these commands are expected to fail.** All four cases were tested and `javac --release 17` returned a non-zero exit code for each. Full compiler messages may vary by release, OS, and line numbers; a negative-test harness should check the exit code and a stable diagnostic substring rather than hardcoding the full output including paths and line numbers.

**Separate the two testing levels:** compile-time invalid code cannot be tested with `assertThrows` at runtime because it cannot produce bytecode to run. Only for valid source does runtime testing verify values, side effects, and exceptions.

## 8. When Using JUnit in a Project

The 26-assertion program runs with the JDK alone. Real projects typically already use JUnit Jupiter to organize many tests, run them on CI, and report per-method results. With the appropriate JUnit dependency, you can create **`SwitchYieldMixedJUnitTest.java`** in the same package:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SwitchYieldMixedJUnitTest {
    @Test
    void mixedValueAndType() {
        Object value = SwitchYieldMixedTest.mixed(
                1, new StringBuilder());
        assertEquals(2.5, value);
        assertInstanceOf(Double.class, value);
    }

    @Test
    void throwsExpectedClassAndMessage() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> SwitchYieldMixedTest.mixed(
                        3, new StringBuilder()));
        assertEquals("bad code: 3", error.getMessage());
    }

    @Test
    void checksBothYieldPaths() {
        assertEquals("VIP",
                SwitchYieldMixedTest.grouped(12, true));
        assertEquals("STANDARD",
                SwitchYieldMixedTest.grouped(12, false));
    }
}
~~~

This is a **framework integration example**, **not code run during the JDK-only verification**: it requires JUnit Jupiter in dependencies and a Maven/Gradle/JUnit Platform test runner. The static methods in the demo class are package-private, so the test file must be in **the same package** (or the API deliberately adjusted). Your test build configuration determines the supported JUnit version; do not assume the Java standard library provides `@Test` or `assertThrows`.

**Benefits of moving to JUnit:** easy case separation, parameterized tests for selector values, CI reports, and straightforward branch coverage measurement. However, a high coverage percentage alone does not prove the **runtime type** or **exception message** is correct; explicit contract assertions remain necessary.

## 9. Handling Edge Cases

### 9.1. Null selector in Java 17

With the enum switch in this lesson:

~~~java
String stateLabel = switch (state) {
    case NEW -> "new";
    case DONE -> "done";
};
~~~

If selector `state` is null on Java 17, a `NullPointerException` occurs. `default` does not catch null automatically. Newer Java versions support stable `case null` in certain switch forms, but do not introduce out-of-scope syntax into a Java 17 example and claim no extra configuration is needed.

### 9.2. Exhaustiveness does not replace branch testing

The compiler requires a switch expression to cover required cases, but it does not know whether `case 12` should return VIP or STANDARD. Therefore, the test matrix needs at least one input for each label/conditional path, one input for default, and an input that throws an exception.

### 9.3. A `throw` can occur before `yield`

~~~java
case 5 -> {
    recordAudit();
    yield createResult();
}
~~~

This example is **illustrative only**, assuming methods `recordAudit` and `createResult` exist. If `recordAudit()` throws an exception, `yield` does not execute. An additional test in a real application should simulate a dependency failure inside a branch and verify that no incorrect result is produced. Do not test only exceptions written directly after `->`.

### 9.4. `yield` does not bypass method control-flow rules

The target of `yield` is the **innermost enclosing switch expression**, not an `if` statement or a Java method. Do not arbitrarily use `return`, `break`, or `continue` inside a block in place of producing a result. With nested switch expressions, determine which expression each `yield` belongs to; hard-to-read code should be extracted into a small helper method with an explicit type.

### 9.5. Returning `null` as a result

With an `Object` or `String` target type, `yield null;` may be valid under the type system, but the caller must handle null; `result.getClass()` will throw NPE. If the business domain forbids null, use `throw` or a result type that explicitly expresses the state instead of returning an unexpected null.

### 9.6. Avoid designing APIs with arbitrary mixed result types

This exercise uses `Object` to demonstrate boxing and type inference. In real projects, if callers constantly have to check `instanceof Integer`/`Double`/`String`, consider returning a record/sealed domain result (if that fits the model) or normalizing cases to a single concrete type. The goal is a clear API contract, not making switches unpredictable in type.

## 10. Common Mistakes and Fixes

| Error | Symptom | Fix |
|---|---|---|
| Arrow block only logs and ends | Compile error due to missing result | `yield` or `throw` |
| `break 7;` in switch expression | Compile error | `yield 7;` |
| Using `break;` to return a result | Fails to produce a value | Use `yield value;` |
| Using `return` in a rule block instead of `yield` | Invalid control flow | Use `yield` |
| No result expression at all | Compiler rejects throw-only switch | Use a switch statement when only throwing |
| Target `String` but branch returns `int` | Incompatible result type | Convert types properly or change target type |
| Assuming `var` is always `Object` | Wrong type inference | Check numeric promotion/LUB |
| Assuming `Number` is always `Double` | Wrong runtime wrapper | Test `Integer` and `Double` |
| Testing only one label in a colon group | Incomplete coverage | Test all required labels |
| Testing only `premium=true` | Misses the other yield path | Test both true and false |
| Catching any exception and marking PASS | Can hide bugs | Check exact class and intentional message |
| Requiring JVM NPE message to be null | Flaky tests across JDKs | Check NPE class, do not hardcode message |
| Assuming `default` catches null in Java 17 | Potential NPE | Test null per contract |
| Using Java `assert` keyword without `-ea` | Tests do not run | JUnit or a helper throwing `AssertionError` |
| Testing non-compilable code with runtime asserts | Cannot run | Separate negative compilation tests |
| Trusting compiler diagnostics match across all JDKs | Flaky CI | Check exit code and stable patterns |
| Changing enum constants without recompiling/testing | Potential behavior mismatch | Recompile and update test cases |
| Using mixed `Object` type in every API | Messy caller casting | Choose a clear domain result type |
| Using new preview switch features with `--release 17` | Compile failure | Use stable syntax matching source target |

## 11. Pre-Completion Testing Checklist

- [ ] Created the exact file `SwitchYieldMixedTest.java` with a public class of the same name.
- [ ] Compiled cleanly with `javac --release 17`.
- [ ] Ran `java SwitchYieldMixedTest` and saw `PASS assertions=26`.
- [ ] Tested arrow expressions and arrow blocks with `yield`.
- [ ] Tested colon form with two shared labels.
- [ ] Tested two different `yield` paths under the `premium` condition.
- [ ] Tested `throw` branches with exact exception classes.
- [ ] Verified application-authored messages where applicable.
- [ ] Did not hardcode JVM Helpful NPE messages.
- [ ] Tested default/fallback paths.
- [ ] Tested runtime `Integer`/`Double`/`String` under `Object` target.
- [ ] Tested `Integer`/`Double` under `Number` target.
- [ ] Tested numeric promotion under `var`.
- [ ] Tested exhaustive enum and null selector under Java 17.
- [ ] Tested that trace/side effects remain unchanged after `throw`.
- [ ] Compiled invalid samples separately and confirmed `javac` returns non-zero.
- [ ] Did not place negative samples inside the runnable file.
- [ ] If using JUnit, declared dependencies and ran via an actual test runner.
- [ ] Updated the test matrix when adding cases/enum constants.
- [ ] Did not confuse compile-time checks with runtime exception tests.

## 12. Self-Check Knowledge Quiz

**Question 1.** Does `case 1 -> 10;` need `yield`?

**Answer:** No. The expression after the arrow is directly the result expression of the switch expression.

**Question 2.** Is `case 1 -> { System.out.println("x"); }` valid if the switch must return `int`?

**Answer:** No. The block completes normally without producing a value; it requires `yield` or `throw`.

**Question 3.** Is `case 1 -> throw new IllegalArgumentException();` valid in a switch returning `String`?

**Answer:** Yes. `throw` completes abruptly, so no `String` value is required.

**Question 4.** Can a Java 17 switch expression have only `throw` branches?

**Answer:** No. A switch expression must have at least one result expression.

**Question 5.** Does `String text = switch(x) { case 0 -> "OK"; default -> 7; };` compile?

**Answer:** No. Result `int` is incompatible with target `String`.

**Question 6.** What runtime types does `Number n = switch(x){case 0 -> 10;default -> 2.5;};` preserve?

**Answer:** `Integer` and `Double` for the respective branches.

**Question 7.** What type does `var n = switch(x){case 0 -> 4;default -> 2.5;};` infer?

**Answer:** `double`, due to numeric promotion in a standalone switch expression.

**Question 8.** Why must both `grouped(12,true)` and `grouped(12,false)` be tested?

**Answer:** Because they are two distinct `yield` paths inside the same case.

**Question 9.** Why shouldn't you require the Helpful NPE message to be empty?

**Answer:** The JVM can generate different messages depending on the JDK and context; the NPE type is the contract to test here.

**Question 10.** When an enum covers every constant, is `default` required?

**Answer:** Not required in Java 17; the compiler verifies exhaustiveness.

**Question 11.** Should code that fails to compile due to missing `yield` be tested with `assertThrows`?

**Answer:** No. It must be checked at compile time with `javac`, typically expecting a non-zero exit code.

**Question 12.** Why might a correct output value still not prove the type is correct?

**Answer:** The same text representation can come from different runtime types; with mixed results, check both value and class.

**Question 13.** Do Java `assert` and JUnit `assertEquals` always execute the same way?

**Answer:** No. Java `assert` can be disabled if `-ea` is not passed; JUnit assertions execute inside the test runner.

**Question 14.** Why shouldn't you assume `Object` is always inferred by the compiler when using `var`?

**Answer:** Because numeric promotion and least-upper-bound inference have specific rules depending on the result expressions; for example, `int`/`double` infers `double`.

## 13. References

- [Oracle Java SE 17 — Switch Expressions](https://docs.oracle.com/en/java/javase/17/language/switch-expressions-and-statements.html): arrow/colon, yield, throw, exhaustiveness.
- [JLS Java SE 17 — §15.28 Switch Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.28): result expressions, poly/standalone type, numeric promotion, runtime evaluation.
- [JLS Java SE 17 — §14.11 Switch Statements](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.11): switch labels, colon groups, and distinguishing statements from expressions.
- [JLS Java SE 17 — §14.21 Yield Statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.21): yield target, control transfer, and valid restrictions.
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): making switch expressions a standard feature in Java 14.
- [Oracle Java SE 26 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/26/language/switch-expressions-statements.html): confirms core syntax continues to be maintained; preview features of newer JDKs are not used in this lesson.
- [JUnit 5 User Guide](https://docs.junit.org/5.13.4/user-guide/): reference for migrating self-contained tests to a CI test framework.

**Takeaway:** `yield` returns a result from a rule block/colon group, `throw` terminates a branch abruptly, and the **type of a switch expression** depends on target typing or standalone inference. You must test values, runtime types, exceptions, defaults, internal yield paths, and compile-time errors. The 26-assertion test suite along with the four negative compilation cases demonstrate how to do this using standard Java available from Java 14 onward.