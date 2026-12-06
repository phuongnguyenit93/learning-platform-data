# Checking Language Specifications and API Status on Your Active JDK

## Learning Objectives

When encountering a feature that first appeared in Java 5 such as **generics, enums, annotations, enhanced for, autoboxing/unboxing, varargs**, or an API like `EnumSet`, `ExecutorService`, `Future`, `ReentrantLock`, `AtomicInteger`, a developer needs to answer three distinct questions:

1. **What does the language specify?** Where are valid syntax, type rules, conversions, and memory synchronization defined?
2. **What does the target version's standard library provide?** Does that class or method exist, and is it marked deprecated or slated for removal?
3. **Is the application genuinely compatible with the JDK/JRE it will run on?** Does the active compiler check against the exact Java version that must be supported?

This lesson presents **a method for looking up and verifying information using authoritative sources**. Java 5 techniques remain useful in modern Java; the status of **each individual API and method** must be checked against a specific JDK version. Do not use the latest version of documentation to assume the application is running on that version.

## 1. Knowing Where to Look for Answers

| Question | Authoritative source to read | Next verification step |
| --- | --- | --- |
| What does `List<String>` mean; why do generics undergo type erasure? | **Java Language Specification (JLS)**, especially §4 and §5 | Compile an example and inspect `unchecked`/`rawtypes` warnings |
| How do `enum`, `@interface`, the `for (T x : ...)` loop, and `int...` work? | **JLS**: language rules and type checking | `javac --release <N>` |
| What are the `happens-before` relationships of `volatile` and `synchronized`? | **JLS §17** (Java Memory Model) | Also read memory contracts in the Javadoc of concurrency APIs |
| Are `EnumSet`, `Future.get()`, and `AtomicInteger.getAndIncrement()` available on target Java? | **Java SE API Documentation (Javadoc)** for the exact version | `javac --release <N>` and run tests on the target JDK |
| Is the API already deprecated or scheduled for removal? | Member Javadoc, **Deprecated List** page, migration guides | `-Xlint:deprecation,removal`, `jdeprscan` |
| Does compiled code use internal JDK APIs? | `jdeps` documentation and publicly exported APIs | `jdeps --jdk-internals` |
| Is bytecode/JVM behavior guaranteed? | **Java Virtual Machine Specification (JVMS)** for the same version | `javap` and testing on the target runtime |

**JLS** defines *Java language* rules; **JVMS** defines class file format and virtual machine behavior; **Javadoc** defines the library's *API contract*. A piece of code with valid syntax under the JLS can still fail if it calls a method not yet added in the Java version supported by the product.

Authoritative lookup portals:

- [Java SE Language/Virtual Machine Specifications Index](https://docs.oracle.com/javase/specs/) — pick the right Java SE release.
- [Java SE Documentation by Version](https://docs.oracle.com/en/java/javase/) — API Documentation, JDK tools, migration guides, and release notes.
- [OpenJDK JEP Index](https://openjdk.org/jeps/0) — track proposals, release milestones, and preview/incubator status; **do not** use JEPs in place of released specifications and Javadoc.

At the time of writing (December 2026), the specification portal already has **Java SE 27**. Example links in this lesson point to release 27 to illustrate how to read them; when working on a project, select the exact release 17, 21, 25, 27… matching the real system. Do not guess the version from a project name.

## 2. Identifying the Actual JDK Before Looking Up Docs

Run in the **exact terminal or build environment** used for the project:

```sh
java --version
javac --version
```

If you suspect multiple JDKs are installed on the machine, check the executable paths. On Windows:

```powershell
where.exe java
where.exe javac
$env:JAVA_HOME
```

On Linux/macOS:

```sh
command -v java
command -v javac
echo "$JAVA_HOME"
```

Distinguish three important values:

- **Compile JDK:** from which directory is `javac` actually running?
- **Runtime JDK:** which Java version does the server, container, or CI/CD process actually run?
- **Minimum supported version:** for example, a project builds on JDK 27 while the product still has to run on Java 17.

Record these three values before concluding compatibility. If they differ, use the **minimum supported version** as the baseline for API lookup and compatible compilation, then test on the target runtime.

Note: `java --version` is syntax from Java 9 and above; `java -version` is also widely usable. Running `javac --help` shows which `--release` versions are **actually supported by the current compiler**. Do not assume a modern JDK still accepts `--release 5`.

## 3. Finding Language Rules in the JLS

Open [JLS Java SE 27](https://docs.oracle.com/javase/specs/jls/se27/html/index.html) or choose another release from the specifications index page. Use the chapter table of contents, section numbers (§), and "See Java Language Specification" links in Javadoc to jump to the exact rule.

| Topic still used in modern Java | JLS reference location | What to look for |
| --- | --- | --- |
| **Generics, bounded type parameters, wildcards** | [§4.4–4.8](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.4), [§8.1.2](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.1.2) | Type bounds, parameterized types, **type erasure**, raw types |
| **Enum** | [§8.9](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.9) | Enum constants, constructors, inheritance, and enum restrictions |
| **Annotation** | [§9.6](https://docs.oracle.com/javase/specs/jls/se27/html/jls-9.html#jls-9.6) | Annotation declarations; `@Target`, `@Retention`, `@Deprecated` |
| **Enhanced for** (for-each) | [§14.14.2](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.14.2) | Loop expansion over arrays or `Iterable` |
| **Autoboxing / unboxing** | [§5.1.7–5.1.8](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html#jls-5.1.7) | Conversions between primitives and wrappers; error when unboxing `null` |
| **Varargs** | [§8.4.1](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.4.1), [§15.12.2.4](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.12.2.4) | Variable-arity parameters; overload method selection |
| **Java Memory Model** | [§17.4–17.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.4) | `happens-before`, visibility of changes across threads, `final` semantics |

Example of reading *rules* instead of relying on guesswork:

```java
import java.util.ArrayList;
import java.util.List;

class GenericsCheck {
    static int total(List<Integer> numbers) {
        int sum = 0;
        for (int number : numbers) { // unboxing Integer -> int
            sum += number;
        }
        return sum;
    }

    public static void main(String[] args) {
        List<Integer> values = new ArrayList<>();
        values.add(1);  // boxing int -> Integer
        values.add(2);
        System.out.println(total(values)); // 3
    }
}
```

- Check [JLS §4.6](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.6) to see what **type erasure** is; `List<Integer>` does not mean a separate runtime type holding `Integer` in every position.
- Check [JLS §14.14.2](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.14.2) to understand how enhanced for handles `Iterable`.
- Check [JLS §5.1.8](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html#jls-5.1.8) if wondering why a `null` element can throw `NullPointerException` when unboxed to `int`.

**Practical rule:** when debating "Does Java allow this operation?", cite the exact **JLS version + section number + rule paragraph**, then verify with a minimal example. Do not rely solely on a blog post or answer written for a different JDK.

## 4. Checking API Status in the Right JDK's Javadoc

Take a common scenario: you want to use `EnumSet` to store states as enums and `AtomicInteger` to count safely across multiple threads.

1. Open [Javadoc Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/index.html) or the target version's Javadoc.
2. Find the exact **fully qualified name**: `java.util.EnumSet` and `java.util.concurrent.atomic.AtomicInteger`.
3. Read the **class description**, usage conditions, **Since** section, deprecation info if present, and links to JLS rules.
4. Scroll down to the **exact method or constructor needed**: read parameters, return value, throws, *Since*, *Deprecated*, "API Note", "Implementation Requirements", and "Memory effects"/"Memory consistency effects".
5. If an API is deprecated or newly introduced, check the **Deprecated List** and document the replacement behavior on the target release.

Official source examples:

- [`EnumSet` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/EnumSet.html): *Since: 1.5*, specialized set for an enum type; has specific notes on synchronization when multiple threads modify concurrently.
- [`AtomicInteger` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): *Since: 1.5*, operations on an `int` value with atomic semantics; read the **memory effects** contract of each method.
- [`ExecutorService` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): interface exists since **1.5**, while members added later have their own *Since*.
- [`Future` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): interface exists since Java 5; some default methods like `state()` only have **Since: 19**.

Easy-to-miss pitfall: **`Since: 1.5` at the class level does not mean every method of the class existed in Java 5**. For example, `ExecutorService.close()` states *Since: 19* even though `ExecutorService` exists since 1.5. If the product must run on Java 17, using `close()` simply because `ExecutorService` says "Since: 1.5" is wrong. Check the **specific member** and compare against the minimum version.

Beyond API status, you must also read the **behavioral contract**. For instance, `ExecutorService` Javadoc describes *happens-before* relationships between actions before submitting a task, actions inside the task, and retrieving the result from `Future.get()`. This is the basis for reasoning about thread safety, along with [JLS §17.4.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.4.5); do not infer thread safety merely from the name "concurrent".

### Reading "Since", "Deprecated", and "for removal" Correctly

| Indicator | Exact meaning | Action |
| --- | --- | --- |
| Named in target release's Javadoc with no deprecation warning | API is currently provided and **not marked deprecated on the page being read** | Verify contract, member details, and compile with `--release` |
| `Since: 1.5` (or another version) | Element was introduced in that release; **does not** mean it exists forever or remains unchanged | Compare against the project's minimum Java level |
| `@Deprecated` / "Deprecated" label | Discouraged for continued use; may still compile/run on the release being viewed | Read rationale and replacement API; plan migration |
| `@Deprecated(forRemoval = true)` / "Deprecated, for removal" | Intended to be removed in a future release; **not** a guaranteed removal date | Prioritize replacing and monitor release/migration notes |
| No longer present in target release's API docs, or release notes confirm removal | API may no longer exist in that release | Check name/module, verify with `--release` and migration guide |
| Preview or incubating | API/feature does not yet carry the same stability commitment as finalized APIs | Check specific guide, enablement flags, and status per release |
| Name in an internal JDK namespace, outside exported public APIs | Should not be treated as a compatibility contract across releases | Use `jdeps --jdk-internals` to detect dependencies |

**Two occurrences of "since" are not synonymous:**

- **`@since` in Javadoc** → when an API was **introduced**; displayed on the page under the **Since** label.
- **`@Deprecated(since = "N")`** → when the element **began being deprecated**; the `since` and `forRemoval` attributes of `@Deprecated` were added in **Java 9**, even though `@Deprecated` itself has existed since Java 5.

Do not deduce that an API is about to be removed solely from the `Deprecated` label; nor should `forRemoval = false` be taken as a promise to keep an API forever. Verification sources are [Javadoc `@Deprecated`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Deprecated.html), [Deprecated List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html), and migration guides for the relevant versions.

## 5. Using JDK Tools to Verify

Documentation helps understand the **contract**, while compiling and analyzing code verifies **what the real project depends on**. The commands below run with the JDK identified in section 2.

### 5.1. `javac --release`: Checking Language, Bytecode, and APIs of the Target Version

Given a file `GenericsCheck.java` as in section 3, wanting the application to support Java 17:

```sh
javac --release 17 -Xlint:unchecked,rawtypes,deprecation,removal,varargs -d out GenericsCheck.java
java -cp out GenericsCheck
```

Explanation:

- `--release 17` forces the compiler to apply language rules, emit class files, and check **platform APIs** matching Java 17. This is useful when building with a JDK newer than the Java version to be deployed.
- `-Xlint:unchecked,rawtypes` flags unsafe generic usage; `-Xlint:varargs` surfaces warnings related to unsafe varargs declarations where applicable.
- `-Xlint:deprecation,removal` reports calls to APIs marked deprecated or deprecated for removal.
- `-d out` places compiled class files into the output directory; `java -cp out ...` is only a test run on the **currently selected Java**.

**Do not** confuse standalone `-source` and `-target` with `--release`: selecting only syntax/class file version is **not enough** to guarantee the APIs used belong to the target Java version. At the same time, `--release` **does not guarantee** third-party library compatibility, correct runtime configuration, or that the application passes all tests. If `javac` reports the target version is unsupported, check `javac --help` and choose an appropriate toolchain; do not arbitrarily drop constraints.

Source: [`javac` Guide Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

### 5.2. `jdeprscan`: Scanning Compiled Code for Deprecated JDK APIs

When you already have a JAR or directory of `.class` files:

```sh
jdeprscan application.jar
jdeprscan --for-removal application.jar
jdeprscan --list --for-removal
```

- The first command finds references to deprecated **Java SE** APIs known to the current `jdeprscan` tool.
- `--for-removal` filters only APIs flagged for planned removal; `--list` lists APIs within the scan scope and **does not** scan application files.
- `--class-path` can be used if the JAR needs external dependencies; paths are separated by `;` on Windows and `:` on Linux/macOS.
- The tool **does not** report deprecated APIs defined by third-party libraries; nor does it replace source analysis, runtime testing, or checking calls made via reflection.

Source: [`jdeprscan` Guide Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html).

### 5.3. `jdeps` and `javap`: Inspecting Dependencies and Compiled Signatures

```sh
jdeps --jdk-internals application.jar
javap -public java.util.concurrent.atomic.AtomicInteger
```

- `jdeps --jdk-internals` finds bytecode dependencies on **JDK internal APIs**, which are not standard public usage contracts; supply classpath/module-path when the application requires them.
- `javap -public` lists public member signatures as seen from the current JDK; `javap -v` can be used when deeper class file metadata inspection is needed.
- Neither tool **replaces** Javadoc: signatures do not tell the full meaning of a method, memory effects, or replacement advice.

Source: [`jdeps` Guide Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html).

## 6. Practice: Deciding Whether a Java 5 API Can Be Used on Java 17

**Scenario:** the development team uses a newer JDK to compile, yet the product requires Java 17. You need an enum set, an atomic counter, and a task returning a result via `Future`.

### Step 1 — Clearly Separate Language Features and APIs

- `enum`, generic `Set<Priority>`, enhanced for, and autoboxing: **JLS** rules.
- `EnumSet.of(...)`, `AtomicInteger.incrementAndGet()`, `ExecutorService.submit(...)`, `Future.get()`: **per-member Javadoc** contracts.
- When shared variables are updated or task results are read: read concurrency library Javadoc and **JLS §17.4**.

### Step 2 — Read Javadoc for the Exact Target Version

Look up the elements in **[Java SE 17 API Documentation](https://docs.oracle.com/en/java/javase/17/docs/api/index.html)**, checking class, method, *Since*, and deprecation status. With the methods present in the Java 17 API, you can write:

```java
import java.util.EnumSet;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class Java5ApiCheck {
    enum Priority { LOW, HIGH }

    public static void main(String[] args) throws Exception {
        Set<Priority> allowed = EnumSet.of(Priority.HIGH);
        AtomicInteger counter = new AtomicInteger();

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<Integer> result = pool.submit(() -> {
                counter.incrementAndGet();
                return allowed.size();
            });
            System.out.println("Allowed = " + result.get());
            System.out.println("Completed = " + counter.get());
        } finally {
            pool.shutdown();
        }
    }
}
```

**Scope explanation:** `enum`, `EnumSet`, `AtomicInteger`, `ExecutorService`, and `Future` originate from Java 5; the lambda expression `() -> ...` in the example was introduced in **Java 8**, which is valid because the **runtime target is Java 17**. If you only want to demonstrate Java 5 syntax, replace the lambda with `new java.util.concurrent.Callable<Integer>() { public Integer call() { ... } }`. Note that the example uses `shutdown()`; `ExecutorService.close()` has *Since: 19*, so it must not be used when compiling to support Java 17.

### Step 3 — Compile for the Target Version

```sh
javac --release 17 -Xlint:all -d out Java5ApiCheck.java
java -cp out Java5ApiCheck
```

Expected output of the example:

```text
Allowed = 1
Completed = 1
```

The decisive point is **building cleanly with `--release 17`**, and then the application must be **run/tested on an actual Java 17 runtime**. Running `java` from a newer JDK only proves behavior on that newer JDK.

### Step 4 — Checking Changes When Upgrading the JDK

When moving the target from 17 to a newer version:

1. Open Javadoc and the Deprecated List page **of the new version**.
2. Review release notes/migration guides for APIs whose status changed or that were removed.
3. Recompile with `--release` for the target version, enabling needed `-Xlint` checks.
4. Run `jdeprscan` and `jdeps --jdk-internals` on the built artifact.
5. Run tests on the intended deployment runtime; verify changes in behavior, modules, and dependencies.

This workflow allows confirming compatibility by **version and evidence**, avoiding hastily labeling "Java 5 = old, shouldn't use" for mechanisms that remain foundational in modern Java.

## 7. Common Mistakes and How to Handle Them

| Wrong claim | Proper verification |
| --- | --- |
| "Generics are from Java 5, so this part is already obsolete." | Check target JLS: generics/type erasure remain core rules; avoid raw types in new code and enable `unchecked` warnings. |
| "If a class existed since 1.5, every method runs on Java 8/17." | Read **Since on the method itself**; e.g. `ExecutorService.close()` only exists since 19. |
| "The machine has JDK 27, so the code will run on Java 17." | Compile with `--release 17`, check dependencies, run on actual Java 17. |
| "`@Deprecated` means the API has been removed." | Check `forRemoval`, JDK version, Deprecated List, and release notes; deprecation ≠ removal. |
| "No warnings means the API is definitely safe long-term." | Check target Javadoc, enable lint, scan binaries, read API contracts; not every risk is caught by the compiler. |
| "`AtomicInteger` means every operation around it is thread-safe." | Only operations and memory effects guaranteed by the API are backed; sequences of separate operations do not automatically form an atomic transaction. |
| "The latest Javadoc page or JEP is the specification for the production version." | Pick the released JLS/Javadoc matching the **target runtime**; JEPs provide context and feature progression. |
| "`jdeprscan` checks all libraries." | It focuses on deprecated **Java SE APIs**; check external dependencies with separate documentation and tools. |

## 8. Self-Check Exercises

**Exercise A — A language rule:** in your active JLS version, find the definitions of `type erasure` (§4.6) and `unboxing conversion` (§5.1.8). Explain why `List<Integer>` provides compile-time type checking, and why `Integer n = null; int x = n;` can throw `NullPointerException`.

**Exercise B — A specific method:** compare `ExecutorService` Javadoc between Java 17 and Java 27. Record the *Since* of the interface and of `close()`; explain why `try (ExecutorService pool = ...)` is not a compatible choice when compiling with `--release 17`.

**Exercise C — An upgrade check:** pick a project JAR, identify the runtime JDK, run `jdeprscan --for-removal` and `jdeps --jdk-internals`, then cross-check each finding against Javadoc/release notes. If the tool reports missing dependencies, add the classpath before concluding "no issues".

**Completion criteria:** for any feature or API, you can briefly record **(1) target JDK version, (2) official source URL and section number or signature, (3) status and member Since, (4) compile/scan/test results**, along with the limits of the check.

## Official Reference Sources

1. [Java SE Specifications — choose the appropriate JLS/JVMS version](https://docs.oracle.com/javase/specs/).
2. [JLS Java SE 27, Chapter 4: Types, Values, and Variables](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html); [Chapter 5: Conversions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html); [Chapter 17: Threads and Locks](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html).
3. [Java SE 27 API Documentation](https://docs.oracle.com/en/java/javase/27/docs/api/index.html) and [Deprecated List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html).
4. [Java SE 27: `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html), [`jdeprscan`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html), [`jdeps`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html).
5. [How to Deprecate APIs — Java SE 26](https://docs.oracle.com/en/java/javase/26/core/how-deprecate-apis.html), explaining `@Deprecated`, `@deprecated`, and `forRemoval`.
6. [Java SE 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html) — comparing changes when updating environments.
