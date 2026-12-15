# Compatibility Testing When Adding Behavior to Interfaces (Java 8 and Modern JDKs)

## 1. Objectives and Problem to Solve

A Java interface is a **public contract** between a library and implementing code. Since Java 8, API designers can add **default methods** to provide behavior directly inside an interface, often enabling old implementations to gain new functionality without writing methods themselves. Yet claiming "adding a default method is compatible" is only accurate when you **specify at which level it is compatible and what has been tested**.

This lesson focuses directly on **compatibility testing when adding behavior to interfaces**, rather than merely reviewing `default` syntax. You will learn how to:

- Distinguish **binary compatibility**, **source compatibility**, and **behavioral compatibility**.
- Design a test suite with **API v1 and v2**, keeping old client binaries untouched while swapping in the new library.
- Detect conflicts between default methods, differences when classes override, and runtime `IncompatibleClassChangeError` risks at invocation time.
- Test old callers, old implementations, code using lambdas/functional interfaces, and new callers.
- Build an evidence table and release criteria instead of relying on a single `mvn test` run or unit tests on one version.
- Use tools and examples **still applicable on maintained JDKs**. The main examples use Java 8 syntax and can run on modern JDKs with `javac --release 8` to verify target API/source/bytecode levels.

**Key principle:** Binary compatibility does not mean "every client recompiles cleanly," nor does it mean "runtime behavior remains identical." Java Language Specification (JLS) Chapter 13 defines binary rules; semantic changes require separate business tests.

## 2. Three Dimensions of Compatibility That Must Be Tested Separately

| Dimension | Question | Concrete evidence |
| --- | --- | --- |
| **Binary** | Do pre-compiled `.class` files of old clients/implementations still link and run when swapping in the new API jar **without recompiling the client**? | Keep v1 classes, swap only the v2 API jar, exercise old and affected call paths |
| **Source** | Does all **source code** of old clients/implementations still compile when using API v2? | Clean compile from old sources against v2 dependency, noting compiler/release |
| **Behavioral/contract** | Do results, exceptions, side effects, call ordering, concurrency, and business invariants still hold? | Regression/contract tests, boundary tests, integration tests before and after |

Example: interface v1 has only abstract `String normalize(String)`; v2 changes it to a default. Old class binaries may not break, yet if the v2 default uses a different trim/normalization rule than an older implementation, results for a client substituting implementations may change. **The compiler cannot verify business semantics.**

Similarly, adding a default method is usually a **binary-compatible** change under the JLS, yet can cause a **source collision** on recompilation, or cause an invocation on an existing binary to throw `IncompatibleClassChangeError` if two independent defaults become competing candidates. This is a specific distinction that belongs in a regression suite.

### Minimum Test Matrix

| Client/implementation | Interface/runtime supplied | Purpose |
| --- | --- | --- |
| v1 binary, **no rebuild** | API v1 | Known-good baseline |
| v1 binary, **no rebuild** | API v2 | Verify binary compatibility and old behavior |
| v1 source, **clean rebuild** | API v2 | Verify source compatibility, overloads/overrides/conflicts |
| v2 source and v2 implementation | API v2 | Verify new features, new contracts, exceptions |
| v2 binary, no rebuild | API v1 | Only if downgrade support is promised: verify expected failures/version bounds |

Do not run only the "v2 source + v2 API" row. If everything is always rebuilt together, several binary failures in deployed applications will go undetected.

## 3. Types of Changes to Classify Before Testing

### 3.1. Adding a Default Method to an Interface

~~~java
// API v1:
public interface MessageFormatter {
    String format(String text);
}

// API v2 (illustrative replacement version, not in the same file as v1):
public interface MessageFormatter {
    String format(String text);

    default String formatTrimmed(String text) {
        return format(text.trim());
    }
}
~~~

**Benefit:** An existing implementation that already provides `format` can typically inherit `formatTrimmed` from the default when running against API v2 without modifying code. **Risk:** another interface implemented by that class might also have a default with the same signature; resolution must be checked at both source level and when invoking old binaries.

**Warning:** `formatTrimmed(null)` throws `NullPointerException` due to `trim()`. This illustrates an explicit contract rather than silently "normalizing all data safely." If the public API previously had a specific null policy, tests must verify it to prevent silent behavioral drift.

### 3.2. Adding an Abstract Method

~~~java
// API v1:
interface Reader {
    String read();
}

// API v2 (illustrative, do not place in the same file):
interface Reader {
    String read();
    String checksum(); // New abstract method.
}
~~~

Under JLS binary-compatibility rules, adding an abstract method to an interface **does not break linking of old binaries solely because the new method exists**. However:

- Clean rebuilding an **existing concrete implementation** lacking `checksum()` will **fail to compile**.
- If a new call path invoking `checksum()` executes on an old binary implementation lacking a matching implementation, `AbstractMethodError` can occur at runtime.
- An interface that was a **functional interface** (one SAM) can lose its SAM status if you add a second independent abstract method; lambdas/method references targeting that interface will no longer compile. Tests must include lambda-using clients, not just `implements` classes.

Therefore, adding an abstract method is **not** a default strategy for extending libraries that aim to preserve source compatibility.

### 3.3. Adding a Static Method

~~~java
interface TextRules {
    static boolean isEmpty(String text) {
        return text == null || text.isEmpty();
    }
}
~~~

Interface static methods are called via `TextRules.isEmpty(...)`; they are **not** inherited as instance methods by classes that `implements TextRules`. Adding a static method creates no implementation obligation, yet you should still test API lookup/source compilation in case the new name causes confusion or interacts with overloads in real code.

### 3.4. Converting Abstract to Default, or Changing an Existing Default

~~~java
// v1:
interface Parser {
    String parse(String value);
}

// v2:
interface Parser {
    default String parse(String value) {
        return value.trim();
    }
}
~~~

Turning a method from abstract to default can ease implementation obligations for some classes, and the JLS considers this change **binary-compatible** in the defined sense; however, invocation-time default conflicts remain a risk. Conversely, altering the logic inside an existing default can preserve binary/source compatibility while **changing behavior**: null handling, locale, exceptions, return values, or side effects. Such risks only surface via contract tests.

### 3.5. Do Not Conflate with Other Changes

Deleting methods, renaming, changing parameter/return types, converting instance to static, changing accessibility, modifying hierarchies, or changing generic contracts are **fundamentally different** from simply adding a default. They can break source/binary/behavior in their own ways (e.g., `NoSuchMethodError`, `IllegalAccessError`, `VerifyError`). Do not misapply "adding a default is binary compatible" to those changes.

## 4. Default Selection Mechanics: Class Wins, More Specific Wins, Conflicts Must Be Resolved

When multiple candidate implementations share a signature, Java follows language rules for overriding and inheritance:

1. **A matching concrete method of a class/superclass** takes priority over an interface default method (commonly called *class wins*).
2. A subinterface overriding a superinterface method can supply a **more specific** implementation.
3. If a class implements **two independent interfaces** with override-equivalent defaults and no clear resolution, clean compilation normally fails: the class must **override**.
4. Two paths reaching **the exact same default declaration** through a diamond do not inherently create a conflict.

~~~java
interface Left {
    default String tag() {
        return "L";
    }
}

interface Right {
    default String tag() {
        return "R";
    }
}

// Error on fresh compile due to two independent defaults:
// class Broken implements Left, Right {}

// Correct: resolve the conflict explicitly.
class Resolved implements Left, Right {
    @Override
    public String tag() {
        return Left.super.tag() + Right.super.tag();
    }
}
~~~

**Note for old binaries:** JLS `13.5.7` explains that adding a default may not break **linking** of old binaries, yet a relevant invocation can still throw `IncompatibleClassChangeError` if a qualifying interface has two independent matching defaults. Therefore you must test **actual invocations**, not just class loading or tests that skip that method.

Do not assume the order in `implements Left, Right` decides the implementation; Java does not select defaults by declaration order. If your application has third-party implementations outside your control, add coverage using adapters/fixtures simulating them.

## 5. Designing Targeted Regression/Contract Tests

### 5.1. Capture v1 Behavior Before Modifying the Interface

For each public API slated to receive a default, record:

- Existing methods, relevant JVM signatures, and generic bounds;
- Valid inputs, boundary inputs, nulls if allowed by contract, and encoding/locale/timezone if relevant;
- Outputs, exception types, side-effect states, call ordering, and invocation counts;
- Direct implementations, subclasses, multi-interface classes, adapters, and proxies/mocks in use;
- Functional interface targets used by lambdas or method references;
- Concurrency, serialization/ABI, or reflection if the product genuinely depends on them.

A contract test should describe **observable behavior** rather than private details or implementation text. If class internals are refactored while behavior stays valid, tests should not fail solely because a helper name changed.

### 5.2. Test Suite for the New Default

For v2 with `formatTrimmed`, verify at minimum:

1. A v1 implementation that does not override the new method still works with the default;
2. A v2 implementation that overrides the new method actually dispatches to the override;
3. `formatTrimmed` calls `format` on **the same instance**, without creating a substitute object;
4. Results remain correct for strings with/without whitespace and empty strings;
5. Nulls are handled according to **API policy** (throw an exception or return a fallback), never guessed;
6. Exceptions from `format` are not swallowed or turned into false successes;
7. Concurrent code does not become unsafe if the new default invokes additional stateful operations.

If the new API routes results through services/DB/network, also test idempotency, retries, timeouts, and side effects. That is behavioral compatibility, not the compiler's responsibility.

### 5.3. Dedicated Suite for Inheritance/Overriding

An interface can be used in multiple shapes; test the following fixtures:

| Fixture | What to verify |
| --- | --- |
| Concrete class directly `implements` one interface | Inherits new default without mandatory implementation |
| Concrete class already having a matching method | Class method/override is selected; output is accurate |
| Subinterface overriding default | Uses specialized implementation; does not accidentally call parent |
| Class implementing two independent interfaces with colliding defaults | Compile-time conflict or explicit override |
| Diamond reaching the same root default declaration | Not conflated with two independent defaults |
| Lambda assigned to `@FunctionalInterface` | Adding default leaves SAM intact; adding independent abstract breaks it |
| Binary-only v1 implementation | Runs when v2 API is supplied, without rebuilding |
| Runtime classpath differing from compile classpath | Detects mismatched jars/duplicate classes, `NoSuchMethodError`, and invocation errors if present |

### 5.4. Distinguishing Negative and Positive Tests

**Positive** tests use valid source and expect compilation/execution to succeed. **Negative** tests use intentionally invalid fixtures and expect the compiler to reject them, such as a class failing to override two independent defaults. Do not mix both into a single source file and cause CI to fail continuously without labeling it a negative test.

A reliable negative test should assert a **non-zero exit code**, without hardcoding compiler error wording across versions or locales. For runtime failures, check the exception type and triggering scenario rather than matching a stack-trace string.

## 6. Standalone Runnable Example: Verifying Inheritance, Overriding, and Conflict Resolution

To avoid depending on Maven, Gradle, or test frameworks, create **`InterfaceEvolutionChecks.java`** (UTF-8). The code runs on a modern JDK and uses only Java 8 features:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class InterfaceEvolutionChecks {
    interface Sink {
        void write(String value);

        default String normalize(String value) {
            return value.trim();
        }

        default void writeNormalized(String value) {
            write(normalize(value));
        }
    }

    static class Collector implements Sink {
        final List<String> values = new ArrayList<String>();

        @Override
        public void write(String value) {
            values.add(value);
        }
    }

    static final class LoudCollector extends Collector {
        @Override
        public String normalize(String value) {
            return value.trim().toUpperCase(Locale.ROOT);
        }
    }

    interface Named {
        default String id() {
            return "base";
        }
    }

    interface Detailed extends Named {
        @Override
        default String id() {
            return "detail";
        }
    }

    static final class Item implements Detailed {
    }

    interface Left {
        default String stamp() {
            return "L";
        }
    }

    interface Right {
        default String stamp() {
            return "R";
        }
    }

    static final class Both implements Left, Right {
        @Override
        public String stamp() {
            return Left.super.stamp() + Right.super.stamp();
        }
    }

    @FunctionalInterface
    interface Transformer {
        String transform(String value);

        default String kind() {
            return "default";
        }
    }

    public static void main(String[] args) {
        Collector oldStyle = new Collector();
        oldStyle.writeNormalized("  A ");
        System.out.println("inherited: " + oldStyle.values);

        LoudCollector overridden = new LoudCollector();
        overridden.writeNormalized("  b ");
        System.out.println("override: " + overridden.values);

        System.out.println("subinterface: " + new Item().id());
        System.out.println("conflict resolved: " + new Both().stamp());

        Transformer transformer = value ->
            value.toUpperCase(Locale.ROOT);

        System.out.println("functional: "
            + transformer.transform("ok") + "/" + transformer.kind());

        if (!oldStyle.values.equals(Arrays.asList("A"))
                || !overridden.values.equals(Arrays.asList("B"))
                || !"detail".equals(new Item().id())
                || !"LR".equals(new Both().stamp())
                || !"OK".equals(transformer.transform("ok"))) {
            throw new AssertionError("Interface contract changed");
        }
        System.out.println("checks: PASS");
    }
}
~~~

Compile on a maintained JDK supporting target 8:

~~~text
javac --release 8 -encoding UTF-8 InterfaceEvolutionChecks.java
java InterfaceEvolutionChecks
~~~

**Exact stdout (6 lines):**

~~~text
inherited: [A]
override: [B]
subinterface: detail
conflict resolved: LR
functional: OK/default
checks: PASS
~~~

**Why is this correct?**

1. `Collector` does not override `normalize`/`writeNormalized`, so it inherits both defaults: `"  A "` → `"A"`.
2. `LoudCollector` overrides `normalize`: default `writeNormalized` invokes the virtual method on the `LoudCollector` instance itself, so `"  b "` → `"B"`.
3. `Detailed` specializes default `Named.id` to `"detail"`.
4. `Both` must override `stamp` because of two independent defaults; it uses `Left.super` and `Right.super` explicitly, returning `"LR"`.
5. `Transformer` remains a functional interface because only `transform` is abstract and `kind` is default; the lambda works normally.
6. The `AssertionError` checks assert part of the contract. If violated, the program will not print `checks: PASS`.

This example tests **behavioral/source** aspects in a single API snapshot. It **does not replace the two-version binary test** in the next section, because the compiler builds all types together here.

## 7. Most Important Practice: Testing v1 Binaries Against v2 Interfaces

To prove binary compatibility, **keep pre-compiled v1 clients and implementations untouched**. Replace only the interface jar/classes with v2, then run. Work in a separate practice directory so versions never mix in the same output directory.

### 7.1. Directory Structure

~~~text
compat-lab/
  v1/
    src/sample/Formatter.java
    src/sample/LegacyFormatter.java
    src/sample/Client.java
    out/                     (created by javac)
  v2/
    src/sample/Formatter.java
    src/sample/ClientV2.java
    out/                     (created by javac)
~~~

Both `Formatter.java` files share the same class and package name yet reside in **separate directories**; never pass both source files to the same compile command.

### 7.2. API and Implementation v1

**`v1/src/sample/Formatter.java`**

~~~java
package sample;

public interface Formatter {
    String format(String text);
}
~~~

**`v1/src/sample/LegacyFormatter.java`**

~~~java
package sample;

public final class LegacyFormatter implements Formatter {
    @Override
    public String format(String text) {
        return "[" + text + "]";
    }
}
~~~

**`v1/src/sample/Client.java`**

~~~java
package sample;

public final class Client {
    public static void main(String[] args) {
        Formatter formatter = new LegacyFormatter();
        System.out.println(formatter.format("A"));
    }
}
~~~

From the `compat-lab` directory (with the `src` directories created above):

~~~text
javac --release 8 -d v1/out v1/src/sample/Formatter.java v1/src/sample/LegacyFormatter.java v1/src/sample/Client.java
java -cp v1/out sample.Client
~~~

Output:

~~~text
[A]
~~~

Keep all `v1/out` bytecode untouched; **do not re-run `javac` to overwrite these files** when testing against v2.

### 7.3. API v2 Adding a Default

**`v2/src/sample/Formatter.java`**

~~~java
package sample;

public interface Formatter {
    String format(String text);

    default String formatTrimmed(String text) {
        return format(text.trim());
    }
}
~~~

**`v2/src/sample/ClientV2.java`**

~~~java
package sample;

public final class ClientV2 {
    public static void main(String[] args) {
        Formatter formatter = new LegacyFormatter();
        System.out.println(formatter.formatTrimmed(" B "));
    }
}
~~~

Compile **only API v2**, without rebuilding the old `LegacyFormatter` or `Client` classes:

~~~text
javac --release 8 -d v2/out v2/src/sample/Formatter.java
~~~

On Linux/macOS, the `classpath` separator is a colon `:`; on Windows, it is a semicolon `;`. All examples below use Linux/macOS; when running in PowerShell/Windows, replace `v2/out:v1/out` with `v2/out;v1/out` (quote the entire argument if needed).

**Test 1 — old binary client + new interface:**

~~~text
java -cp v2/out:v1/out sample.Client
~~~

Expected stdout:

~~~text
[A]
~~~

The classloader locates v2 `sample.Formatter` first because `v2/out` appears earlier on the classpath, while still using `LegacyFormatter.class` and `Client.class` from `v1/out`. The old output is preserved, showing **the old call in this fixture** is compatible in this test case.

**Test 2 — new caller + old binary implementation:**

~~~text
javac --release 8 -cp v2/out:v1/out -d v2/out v2/src/sample/ClientV2.java
java -cp v2/out:v1/out sample.ClientV2
~~~

Expected stdout:

~~~text
[B]
~~~

Here `ClientV2` invokes default `formatTrimmed` on the old binary `LegacyFormatter`. The default is inherited via the v2 interface and dispatches back to the virtual `format` method of the old implementation, so `" B "` is trimmed to `"B"` and formatted as `"[B]"`.

**Important regarding scope of conclusions:** These two tests only prove behavior **for this specific fixture**. You cannot extrapolate from them that every external plugin/client is safe. Repeat with real implementations and interface combinations in your product.

### 7.4. Testing a New Client with an Old Runtime When Required

If `ClientV2` calls `formatTrimmed` yet the runtime only contains the v1 interface, invoking a method missing from the old runtime API can throw `NoSuchMethodError`. This does not contradict "v1 binary runs on v2 API": you reversed the version combination. Test this only if your application promises **v2 clients run on v1 libraries**; normally, clear minimum dependency versions should be enforced.

To test accurately, put `ClientV2.class` in a **separate** output directory and place the v1 API first on the classpath; do not pretend to test a v1 runtime while accidentally leaving v2 `Formatter.class` ahead on the same classpath.

### 7.5. Why Must Output/Classpath Be Separated?

If a build tool automatically rebuilds everything whenever an interface changes, or the classpath contains both v1 and v2 `Formatter.class` without verifying order, the test stops answering the binary compatibility question. In real CI:

- Publish v1 artifacts and archive checksummed binary test fixtures;
- Compile v1 clients against **v1 dependencies**, preserving `.class`/jars;
- Run those clients with v2 dependencies without rebuilding the clients;
- In a separate job, clean compile old sources against v2 dependencies;
- Audit actual classpath/dependency resolution to prevent duplicate classes or transitive jars pulling wrong versions.

## 8. Two Risk Examples Requiring Negative Tests

### 8.1. Adding a Default Creates a Conflict

Version v1:

~~~java
interface Greeter {
    // Does not have hello() yet.
}

interface Badge {
    default String hello() {
        return "badge";
    }
}

// Under v1, this class is valid:
class DualService implements Greeter, Badge {
}
~~~

Version v2 of `Greeter`:

~~~java
interface Greeter {
    default String hello() {
        return "greeter";
    }
}

// On clean compile of DualService implements Greeter, Badge,
// two independent defaults can conflict; an explicit override is required.
~~~

One way to resolve the source conflict:

~~~java
class DualService implements Greeter, Badge {
    @Override
    public String hello() {
        return Greeter.super.hello(); // Or the appropriate business choice.
    }
}
~~~

The snippets above are **alternative versions** and must not be combined in one source file. If you keep the v1 binary and swap in the new `Greeter`, an error will not necessarily appear right at class loading; the conflict can surface **when invoking the method** through a qualifying interface as described in JLS `13.5.7`, throwing `IncompatibleClassChangeError`. Tests must actually invoke the affected paths and distinguish compile-time errors from invocation-time errors.

### 8.2. Adding an Abstract Method Breaks Old Implementation Sources

~~~java
// v1:
interface Job {
    void run();
}

// v2:
interface Job {
    void run();
    void cancel(); // New abstract method.
}

// Old class:
// class OldJob implements Job {
//     @Override public void run() { }
// }
~~~

`OldJob` is valid under v1; on a clean compile against v2, `cancel` is missing. A client that only calls `run` on an old binary can still run with v2, yet calling the new method on that instance risks `AbstractMethodError`. If `Job` is used as a functional interface, adding a second abstract method also renders assignments like `Job j = () -> ...` invalid when compiling against v2.

**Options:** Add a default with sensible semantics, create an extending **subinterface** for the expanded contract, or release a major version with a clear migration path. Do not add a dummy default `return null` just to appease the compiler if that return value is wrong for business logic.

## 9. Automating CI by Assurance Layer

A minimal pipeline should separate jobs with clear goals:

~~~text
1. baseline-v1:
   - build API v1 + v1 client/implementation fixtures
   - run contract tests on v1
   - archive immutable artifacts (jar/.class) and expected outputs

2. binary-compat-v2:
   - build API v2
   - run untouched v1 client/implementation artifacts against API v2
   - execute old methods and affected default paths
   - fail on linkage/invocation errors or wrong behavior

3. source-compat-v2:
   - clean compile v1 sources against API v2
   - test compile fixtures: overrides, multiple interfaces, lambdas/SAMs
   - negative tests confirming genuine conflicts are rejected by the compiler

4. behavior-v2:
   - unit/contract/integration tests on v2
   - boundary inputs, nulls, exceptions, side effects, concurrency
   - verify overrides and subinterfaces behave properly

5. packaging-and-release:
   - verify actual runtime/classpath, dependency convergence
   - document compatible versions and deployment policies
~~~

No special tools are required to understand this methodology: `javac`, `java`, and fixture files are enough to prove both primary dimensions. For large projects, run jobs via maintained Maven/Gradle/JUnit setups to manage dependencies and reporting; never rely on build caches as a substitute for **clean rebuild** checks or **unrebuilt old binary** tests.

### Division of Tool Responsibilities

| Tool | What it helps with | What it does NOT prove alone |
| --- | --- | --- |
| `javac --release N` | Verifies source/API/bytecode compatibility with N | Does not guarantee patched old runtimes or external dependency compatibility |
| `java -cp ...` with v1 binary fixtures | Tests linking and execution behavior on real version combinations | Does not prove every external implementation is safe |
| `javap -public`/`javap -s` | Inspects compiled method descriptors/APIs | Does not verify business logic or side effects |
| JUnit Jupiter (JUnit 5+) | Runs contract/regression tests and assertions | Does not test binary compatibility if tests always rebuild clients |
| Maven/Gradle dependency tools | Detects wrong library version selection/duplicates | Does not replace runtime invocation tests |
| `jdeps` | Analyzes bytecode dependencies | Not a complete verdict on source/binary/behavioral compatibility |

If you use automated API-comparison tools (such as maintained bytecode/API diff tools), treat results as **supporting signals** and verify risky cases with runnable fixtures. Never advertise a single tool as an absolute guarantee; Java semantics and product tests remain the ultimate authority.

## 10. Specific Test Scenarios Not to Miss

### A. A Class Already Has Its Own Method Matching the New Signature

If an old implementation already had `public String formatTrimmed(String)` before v2 added the same method as a default, the **class** method normally takes priority for that instance. Source may still compile, yet the new default **will not run** on that class. Tests must verify the class method's behavior still satisfies the new contract, not merely check for zero compile errors.

### B. Deep or Wide Interface Hierarchies

A client may implement multiple interfaces indirectly through superclasses or subinterfaces. Test realistic inheritance graphs: two competing defaults, a subinterface overriding one default, a diamond inheriting **the same declaration**, and a class with a concrete method.

### C. Overloads and Type Inference

Adding a new overload or default method can make client source calls passing `null`, lambdas, or method references become **ambiguous** on recompile, even though old bytecode retains the method descriptor selected at earlier compile time. Write a test for each overload-sensitive call site when an API has concurrently applicable overloads.

### D. Checked Exceptions

If a default method calls an abstract method that `throws IOException`, the default body must catch it or declare `throws IOException` accordingly. Test checked-exception contract compatibility on overrides/recompiles. A `throws` change might not affect bytecode linkage directly, yet still impacts source compilation and caller error handling.

### E. Unintended Side-Effect Changes to Legacy Logic

Adding a default often defines new behavior in terms of existing abstract methods. If it changes the order, count, or context of calls to old methods, implementations with side effects (DB writes, auditing, caching, locking...) can be affected. Test invocation counts and before/after state, not just return values.

### F. Nulls and Collection/Stream Contracts

A new default might call `trim` on null, iterate an unmodifiable collection, or build a lazy pipeline. The presence of a default on an interface **does not** guarantee every implementation shares the same mutability or concurrency guarantees. For example, default methods on `Map` or `Collection` carry contract-specific obligations and exceptions; do not treat them all as having one uniform behavior.

### G. Runtime and Dependencies Differing from Build Environments

A library can compile on a new JDK while running on a target JDK missing APIs; transitive dependencies can pull two versions of the same library; multi-service deployments can upgrade asynchronously. Test **the actual supported runtime and dependency graph**, not just one developer's IDE/JDK.

### H. Performance and Concurrency Regressions

A new default that increases call counts, allocations, or locking can make features functionally correct yet slow or unstable. Measure baselines and run concurrency/integration tests where real risks exist; avoid claiming "full compatibility" from unit tests alone.

## 11. Release Evaluation Checklist

Before releasing API v2, review against evidence-backed questions:

- [ ] Did the API change **only** add methods, or did it also alter signatures, inheritance, visibility, return types, generic bounds, or exception contracts?
- [ ] Were API v1, v1 client binaries, and expected outputs archived without accidental rebuilds?
- [ ] Did v1 client binaries run against API v2 on supported runtimes, covering affected methods and hierarchies?
- [ ] Did v1 implementation/client sources clean-compile against API v2?
- [ ] Were colliding same-signature defaults tested with an override/migration plan?
- [ ] Were old implementations that already had a method matching the new signature tested for dispatch selection and behavior?
- [ ] Are old lambdas/method references targeting the interface still valid, especially if an abstract method was added?
- [ ] Do contract tests cover nulls, boundary inputs, exceptions, call order, state, and side effects?
- [ ] Were new callers and new default methods tested against v1 implementations?
- [ ] Does CI verify the deployed dependency/classpath so API v1 and v2 are not accidentally mixed?
- [ ] Are support boundaries documented: target JDK, library versions, and migration guides?
- [ ] If third-party interfaces/implementations exist, were representative fixtures chosen and remaining coverage gaps stated clearly?

A change only meets **release criteria** when all checks tied to product commitments pass. A few sample tests do not prove "no external Java code anywhere has conflicts"; state the verified compatibility scope explicitly.

## 12. Exercises with Guided Answers

**Exercise 1 — Distinguishing three types of compatibility.** Suppose you add `default String trimAndFormat(String)`. Write one example of each risk: a source conflict when a class uses two interfaces, a binary invocation conflict, and a behavioral change caused by null. Guided answer: these are **three independent questions** that cannot be inferred from a single compile test.

**Exercise 2 — Running a true binary test.** Follow Section 7, record output of `sample.Client` with v1 API and with v2 API; both must be `[A]`. Do not modify v1 `LegacyFormatter.class` or `Client.class`.

**Exercise 3 — New client running with old implementation.** Compile `ClientV2` against the v2 API, run it with v1 `LegacyFormatter.class` and v2 `Formatter.class` using the right classpath. Expect `[B]`; explain why `formatTrimmed` calls back into the old `format`.

**Exercise 4 — Intentionally adding an abstract method.** On a v1 interface with one abstract method, add a second abstract method. Verify that the old class fails to compile when rebuilt against v2 and lambdas targeting that interface are no longer functional. Distinguish the source error from `AbstractMethodError` when an old binary is actually invoked via the new method.

**Exercise 5 — Independent conflict.** Create two interfaces each having default `label()`, and a class implementing both; try compiling to observe the error. Write an explicit override `Left.super.label()` or combine both when business rules allow.

**Exercise 6 — Changing a default's implementation.** v1 default returns `text.trim()`, v2 changes to uppercase (or alters null handling). Build a contract test that catches the changed output even though the binary still links.

**Exercise 7 — Class wins.** Create a class that has `public String formatTrimmed(String)` before adding a default with the same signature to the interface. Test both source rebuild and old binary; prove the class method is chosen and verify it satisfies the new policy.

**Exercise 8 — Testing method overloads with null.** Suppose v1 has `send(String)` and v2 adds `send(Integer)`. Test a `send(null)` call site on recompilation; interpret the ambiguity error and why v1 bytecode still records a call to a specific descriptor.

**Exercise 9 — Designing CI.** Write a pipeline with three separate jobs: `v1-baseline`, `binary-v1-on-v2`, and `source-v1-on-v2`. Attach a contract regression suite. Explain why "v2-only tests" are insufficient.

**Exercise 10 — Critiquing a claim.** Someone says: "The JLS says adding a default is binary compatible, so we can release without testing old clients." Point out the counterexample in `13.5.7` and propose invocation + clean compile + behavioral testing.

**Success criteria:** You accurately distinguish source/binary/behavioral compatibility, understand Java's default method rule limits, run Section 6's code producing six lines of output, perform the two-version binary mixing exercise in Section 7, and propose a release/CI plan backed by verifiable evidence.

## 13. Official Documentation and Currently Applicable Rules

- Java Language Specification, Java SE 25, **Chapter 13 Binary Compatibility** and `13.5.7 Interface Method Declarations`: https://docs.oracle.com/javase/specs/jls/se25/html/jls-13.html#jls-13.5.7
- JLS, `13.2 What Binary Compatibility Is and Is Not`: https://docs.oracle.com/javase/specs/jls/se25/html/jls-13.html#jls-13.2
- JLS, `9.4 Interface Method Declarations` and `9.4.1 Method Overriding by (and in) Interfaces`: https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1
- JLS, `15.12 Method Invocation Expressions` (overload/target selection): https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12
- JDK compiler `javac --release`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html

**Takeaway:** Adding behavior to an interface is an **API evolution** activity, not merely adding a few lines of source and running a single test. Every compatibility claim must specify **which versions, which classpath combinations, which test types, and which observable behaviors** were verified. Preserve old API/client regression fixtures, verify both compilation and runtime invocation, and evaluate semantics with contract tests on maintained JDKs.
