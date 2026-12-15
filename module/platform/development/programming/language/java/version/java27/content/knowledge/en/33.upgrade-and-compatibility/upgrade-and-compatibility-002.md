# Distinguishing Source, Binary, and Runtime Behavioral Compatibility

Upgrading Java, the JDK, or a library is not simply updating a version number and rerunning the build. An application may **recompile cleanly** yet previously released JARs fail to link; or an old JAR may still link normally yet **business results change** when running on the new runtime.

In the **Java 27 and Related Knowledge** module, this lesson belongs to the **Java 27 Upgrade and Compatibility** chapter. We distinguish three current compatibility dimensions according to the Java Language Specification (JLS), the Java Virtual Machine Specification (JVMS), and the JDK 27 migration guide:

1. **Source compatibility:** can existing source code still compile cleanly in the new language/API environment?
2. **Binary compatibility:** can previously compiled `.class` files still link against the new library/runtime version?
3. **Behavioral compatibility:** does the program still produce expected results, side effects, and operational characteristics under its contract?

These are three **different questions**, not three ways of referring to the same check. Techniques in this lesson use only Java SE features current in JDK 27; examples do not rely on legacy APIs or tools and do not require enabling preview features.

## 1. Why Is a "Green Build" Not Enough to Conclude Compatibility?

Suppose an ordering application consists of three parts:

- `checkout-app.jar`: application code built from source.
- `pricing-api.jar`: contract library against which the application compiles.
- JDK in the container: the runtime actually loading classes, executing code, reading timezone/locale data, and establishing TLS.

There are at least three ways changes can manifest:

```mermaid
flowchart TD
    OLD["Application previously ran correctly"] --> S{"Does current source\nrecompile?"}
    S --> B{"Does old binary\nlink with new library?"}
    B --> H{"Does post-upgrade behavior\nstill match the contract?"}
    H -- "All three pass" --> OK["Compatible within tested scope"]
    S -- "No" --> SC["Source incompatibility"]
    B -- "No" --> BC["Binary/linkage incompatibility"]
    H -- "No" --> HC["Behavioral incompatibility"]
```

In practice, these three checks do not always run in that exact order: an application that is **not recompiled** may still use old classes; a **recompiled** application may suffer behavioral changes even without linkage errors.

Typical examples:

| Change | Old source when recompiled | Old binary running with new library | Behavior |
|---|---|---|---|
| Adding an overload making `call(null)` ambiguous | May fail | Usually still links to the old method | May be unchanged |
| Changing method return type without keeping old descriptor | Some callers may still compile | Can throw `NoSuchMethodError` | Cannot check if linkage fails |
| Modifying only the algorithm inside a method | Still compiles | Still links | May differ |
| Removing a public method that is in use | Compile error | Can throw `NoSuchMethodError` | No result if error branch is hit |
| Changing timezone rules or locale data | Still compiles | Usually links | Formatting/date-time may differ |
| Replacing an internal API with another | May fail | May fail at runtime | Depends on executed paths |

**Initial takeaway:** "source-compatible," "binary-compatible," and "behavior-compatible" must always state **which consumer**, **which library/JDK versions**, **which OS/configuration**, and **which behavioral scope** are being compared.

## 2. Precise Definitions of the Three Concepts

### 2.1. Source Compatibility

A change is source-compatible with a specific body of source code if **existing source code can still be compiled** in the new language/API environment without errors caused by that change.

The check is typically:

```text
old source + new compiler/toolchain + new dependency API
    → javac / Gradle compileJava / Maven compile
    → succeeds or fails?
```

Key points:

- Adding a new overload can make a previously valid call site **ambiguous** even without deleting the old method.
- Source using simple names, wildcard imports, or name lookup can be affected when a library adds new types/methods.
- Changes to type parameters, generic bounds, `throws` checked exceptions, or annotation-processing contracts can affect compilation.
- The same source may compile under `--release 21` yet fail under a different source level or dependency API; record **compiler flags and dependency versions**.
- Source compatibility **does not mean** the compiler emits identical bytecode or that runtime outcomes stay the same.

### 2.2. Binary Compatibility

According to **JLS Chapter 13**, a change is binary-compatible with pre-existing binaries if binaries that **previously linked cleanly** continue to **link without error** after the change. The focus is **linkage of `.class` files**, not "rebuilding source."

```text
app.class compiled against library v1
    + library v2
    + JVM
    → does it still resolve the right fields/methods/classes and link?
```

Binaries store **symbolic references** such as class names, method names, and **method descriptors**. For example, bytecode might require:

```text
api/Formatter.title:()Ljava/lang/String;
```

If the new library only has a method of the same name returning `CharSequence`, the descriptor becomes:

```text
api/Formatter.title:()Ljava/lang/CharSequence;
```

Those are **two different descriptors** in the JVM. The fact that Java source code can assign either result to a `CharSequence` variable **does not** cause an existing binary to change the descriptor recorded in `.class`.

**Note:** Binary compatibility under the JLS does not guarantee that the library "works similarly" or throws no runtime exceptions. Many linkage errors appear **only when the JVM actually resolves or calls** the affected member, not necessarily at program startup.

### 2.3. Runtime Behavioral Compatibility

Behavioral compatibility asks whether **execution semantics** continue to meet expectations, including:

- Return values and input-handling rules.
- Exception types, timing, and contents.
- Side effects: file writes, HTTP requests, database updates, emitted events.
- Ordering, concurrency, thread safety, serialization.
- Locale/timezone-sensitive parsing/formatting, encoding, and Unicode.
- Compatibility of stored data or data exchanged with other services.
- Within SLO scope, performance, latency, memory, or GC time can be **operational constraints requiring testing**, even when not strictly language-semantics changes.

Verification requires **unit/integration/contract tests** and testing on the target runtime environment, not just `javac` and `java --version`.

For example, changing `isEligible(age)` from `age >= 18` to `age >= 21` **does not change the public API**, yet breaks the business contract if the system still requires a threshold of 18.

## 3. Summary Table: What Guarantees What?

| Check Result | Can Conclude | Cannot Conclude |
|---|---|---|
| Source recompiles cleanly | Tested source is compatible with the new compiler/API | Previously released binaries will definitely run properly |
| Old binary links with new JAR | No linkage errors in the exercised paths | Business rules, errors, serialization, and performance are unchanged |
| Unit tests all pass | Behavior covered by **those tests** remains correct | Every input, environment, and execution path is correct |
| No `NoSuchMethodError` seen | No method linkage error encountered in executed paths | No other member fails in unexercised code paths |
| `jdeps` reports no JDK internals | No dependencies found within the tool's static scope | No reflection/dynamic loading/JNI or behavioral breaks exist |
| `--release 21` compiles on JDK 27 | Source and JDK APIs used at compile time match the selected release | All third-party JARs run on JDK 21 or runtime is properly configured |
| All dependency versions locked | Version graph is controlled | Correct artifact bytes, absence of CVEs, or behavioral compatibility |

The **source**, **binary**, and **behavioral** dimensions can combine in multiple ways. For example, "source-incompatible yet binary-compatible" is entirely possible; this lesson proves it experimentally.

## 4. Compatibility Must Specify Upgrade Direction and Scope

A library v2 can be **backward-compatible** with a client built on v1, yet that **does not automatically** mean library v1 supports a new client using v2 APIs.

| Perspective | Question |
|---|---|
| **Backward compatibility** | Does an old app/binary work with the new library/runtime? |
| **Forward compatibility** | Does a new app/binary work with an old library/runtime? |
| **Source backward compatibility** | Does old source compile against the new API? |
| **Binary backward compatibility** | Do old classes link against the new JAR? |
| **Behavioral compatibility** | Does the runtime contract hold for the direction and environment under test? |

Do not say "Java 27 is compatible with Java 21" as an unconditional guarantee for every application. Execution depends on bytecode target, APIs, JNI, reflection, libraries, flags, providers, OS, security defaults, and specification changes across releases.

**Compatibility is always conditional.** For instance, source compiled with `--release 27` emits Java 27 class files that a Java 21 JVM cannot understand. Conversely, Java 27 can generally run many older class files under the platform's compatibility commitments, but does not guarantee that every application relying on removed or modified APIs behaves identically.

## 5. Source Compatibility from the Compiler and Overload Resolution View

At compile time, Java selects a method overload based on the **static types of expressions**, method accessibility, type inference, varargs, and most-specific rules (JLS §15.12). The JVM **does not re-run source-level overload resolution** when an already compiled binary invokes a method.

Consider an API v1:

```java
public static String describe(Object value) {
    return "object";
}
```

Client calls:

```java
String label = Api.describe(null);
```

Source compiles because only one overload matches. But if API v2 adds **two equally specific, mutually incomparable overloads**:

```java
public static String describe(String value) {
    return "string";
}

public static String describe(Integer value) {
    return "integer";
}
```

when recompiling the old source, `describe(null)` becomes ambiguous between `describe(String)` and `describe(Integer)`. Meanwhile, the old binary continues calling `describe(Object)` if the old method is preserved.

This is a classic example: **adding public APIs is not always source-compatible for every caller**, even though adding an overload is considered binary-compatible by the JLS for prior binaries.

## 6. Binary Compatibility from the Class File and Linker View

When Java code is compiled, `.class` files contain a constant pool with symbolic references. Notable reference kinds include:

- `CONSTANT_Class`: class/interface name.
- `CONSTANT_Fieldref`: class, field name, and field descriptor.
- `CONSTANT_Methodref`/`CONSTANT_InterfaceMethodref`: owning type, method name, and method descriptor.
- `invokevirtual`, `invokestatic`, `invokeinterface`, `invokespecial`: how bytecode invokes methods.
- `getfield`/`getstatic`: how fields are accessed, with matching static/instance expectations.

A change that removes an old method descriptor can cause `NoSuchMethodError`. Switching between instance and static can cause `IncompatibleClassChangeError`. Changing a concrete method to abstract can lead to `AbstractMethodError` when called.

**Do not confuse source types with descriptors:** generics use **type erasure** for many runtime linkages, and the compiler may emit **bridge methods** to preserve polymorphism. Thus changing a generic signature does not always drop a descriptor, but changing erasure or deleting a bridge can break compiled clients.

### Using `javap` to Inspect the Bytecode Contract

Once you have `.class` files, JDK tools:

```bash
javap -classpath out/classes -s -p demo.api.Api
javap -classpath out/classes -c -v demo.app.Main
```

`-s` displays descriptors; `-c` displays bytecode; `-v` displays class-file details and the constant pool. This is an evidence-gathering diagnostic step, not a way to manually patch binary incompatibility.

## 7. Behavioral Compatibility: Same API, Different Results

A method preserving its exact name, parameters, and return type can still change behavior:

```java
// v1
public static boolean qualifies(int score) {
    return score >= 60;
}

// v2
public static boolean qualifies(int score) {
    return score >= 70;
}
```

Both share descriptor `(I)Z`; old source compiles and old binaries link. Yet `qualifies(65)` flips from `true` to `false`.

Forms of behavioral change often visible only at runtime:

- A parser rejects an input string previously accepted.
- Default charset, timezone database, or locale data changes processing/display.
- TLS provider, cipher/certificate policy, or external service endpoint changes.
- Collection elements are returned in a different order when the contract does not promise ordering.
- Timeout/retry changes cause side effects to repeat or stop early.
- Concurrency scheduling/threading exposes a previously hidden race condition.

**Do not blame every discrepancy on a JDK bug.** Many behavioral shifts come from dependencies, OS, runtime configuration, or the application itself. When investigating, maintain a **reproducible version and input matrix** to isolate which variable caused the difference.

## 8. Experiment A — Source Fails After Upgrade, Old Binary Still Runs

Goal: prove that **adding an overload** can make old source **fail to compile**, while a previously compiled binary still **links** against the new API.

Create these files:

```text
lab-source/
├── v1/demo/api/Selector.java
├── v2/demo/api/Selector.java
└── client/demo/app/Main.java
```

### API v1: Only One Overload

File `lab-source/v1/demo/api/Selector.java`:

```java
package demo.api;

public final class Selector {
    private Selector() {
    }

    public static String select(Object value) {
        return "Object overload";
    }
}
```

### API v2: Keep Old Method, Add Two Overloads

File `lab-source/v2/demo/api/Selector.java`:

```java
package demo.api;

public final class Selector {
    private Selector() {
    }

    public static String select(Object value) {
        return "Object overload";
    }

    public static String select(String value) {
        return "String overload";
    }

    public static String select(Integer value) {
        return "Integer overload";
    }
}
```

### Client with Unchanged Source

File `lab-source/client/demo/app/Main.java`:

```java
package demo.app;

import demo.api.Selector;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Selector.select(null));
    }
}
```

### Compile and Run Steps

Assuming JDK 27 and a Linux/macOS/Git Bash shell positioned in the directory containing `lab-source`:

```bash
mkdir -p lab-out/api-v1 lab-out/api-v2 lab-out/client lab-out/recompiled

javac --release 27 -d lab-out/api-v1 \
    lab-source/v1/demo/api/Selector.java

javac --release 27 -d lab-out/api-v2 \
    lab-source/v2/demo/api/Selector.java

jar --create --file lab-out/api-v1.jar -C lab-out/api-v1 .
jar --create --file lab-out/api-v2.jar -C lab-out/api-v2 .

# Compile client against API v1.
javac --release 27 -cp lab-out/api-v1.jar \
    -d lab-out/client lab-source/client/demo/app/Main.java

# Do not recompile client: swap only the library to v2.
java -cp "lab-out/client:lab-out/api-v2.jar" demo.app.Main

# Now try recompiling the exact same client source against API v2.
javac --release 27 -cp lab-out/api-v2.jar \
    -d lab-out/recompiled lab-source/client/demo/app/Main.java
```

When using **Windows PowerShell**, create directories with `New-Item -ItemType Directory -Force`, write `javac` on a single line or use PowerShell line continuation, and separate `-cp` entries with a **semicolon `;`** instead of a colon.

**Expected results:**

- Running the old client binary with API v2 prints `Object overload`.
- Recompiling the client source with API v2 **fails**, because `select(null)` is ambiguous between `select(String)` and `select(Integer)`.

To inspect which method the binary stored:

```bash
javap -classpath lab-out/client -c demo.app.Main
```

In the output, bytecode calls `demo/api/Selector.select:(Ljava/lang/Object;)Ljava/lang/String;` — the `Object` overload was decided by the compiler **back in v1**. After swapping the library, the JVM **does not redo overload resolution**.

**Classification:** *source-incompatible for this client*, yet *binary-compatible for this old binary*. Do not conclude that all Java source breaks when adding overloads; this happens only for calls that become ambiguous.

## 9. Experiment B — Source Still Compiles, Old Binary Fails to Link

Goal: prove that changing a method's **return type** can allow **client source to still compile** while the **old client binary throws `NoSuchMethodError`**.

Create a second directory layout, independent of Experiment A:

```text
lab-return/
├── v1/demo/api/Titles.java
├── v2/demo/api/Titles.java
└── client/demo/app/ReturnMain.java
```

### API v1: Method Returns `String`

File `lab-return/v1/demo/api/Titles.java`:

```java
package demo.api;

public final class Titles {
    private Titles() {
    }

    public static String title() {
        return "v1";
    }
}
```

### API v2: Method Returns `CharSequence`

File `lab-return/v2/demo/api/Titles.java`:

```java
package demo.api;

public final class Titles {
    private Titles() {
    }

    public static CharSequence title() {
        return "v2";
    }
}
```

### Client Using a Common Supertype

File `lab-return/client/demo/app/ReturnMain.java`:

```java
package demo.app;

import demo.api.Titles;

public final class ReturnMain {
    public static void main(String[] args) {
        CharSequence text = Titles.title();
        System.out.println(text);
    }
}
```

### Demonstration Steps

```bash
mkdir -p return-out/v1 return-out/v2 return-out/client return-out/recompiled

javac --release 27 -d return-out/v1 \
    lab-return/v1/demo/api/Titles.java
javac --release 27 -d return-out/v2 \
    lab-return/v2/demo/api/Titles.java

jar --create --file return-out/titles-v1.jar -C return-out/v1 .
jar --create --file return-out/titles-v2.jar -C return-out/v2 .

# Compile client against API v1, recording the String descriptor.
javac --release 27 -cp return-out/titles-v1.jar \
    -d return-out/client lab-return/client/demo/app/ReturnMain.java

# Run old binary with v1 library => prints v1.
java -cp "return-out/client:return-out/titles-v1.jar" demo.app.ReturnMain

# Run same old binary with v2 library => expected NoSuchMethodError.
java -cp "return-out/client:return-out/titles-v2.jar" demo.app.ReturnMain

# Recompile client source with API v2 => succeeds.
javac --release 27 -cp return-out/titles-v2.jar \
    -d return-out/recompiled lab-return/client/demo/app/ReturnMain.java

# Run new binary with API v2 => prints v2.
java -cp "return-out/recompiled:return-out/titles-v2.jar" demo.app.ReturnMain
```

**Windows reminder:** use `;` in `-cp` and PowerShell-appropriate directory creation.

### Why Does This Happen?

`javap -s` on the two versions shows the respective descriptors:

```text
// v1
title:()Ljava/lang/String;

// v2
title:()Ljava/lang/CharSequence;
```

In `ReturnMain` Java source, both `String` and `CharSequence` are assignable to a `CharSequence` variable. However, **the binary compiled against v1** looks specifically for a method returning `String`, which no longer exists in v2. When that call is linked/executed, it can throw `NoSuchMethodError`.

**Classification:** *source-compatible for this client* on recompilation, *binary-incompatible for the old client binary*. Never treat a successful `javac` run against API v2 as proof that **all previously released consumer JARs** still run.

### Why Not Just Keep Both Return Types for Compatibility?

In Java source, you cannot directly declare two methods differing only in return type. The compiler/runtime has techniques such as **bridge methods** for inheritance/generics/covariant returns, but that is no reason to assume every return-type change is safe. When designing library APIs, it is generally best to **preserve the old descriptor**, introduce a new method with a distinct name, or provide a clear migration phase.

## 10. Experiment C — Source and Binary Both Valid, Behavior Changed

Goal: change a **business rule** while preserving the method signature, showing that **source/binary compatibility does not guarantee behavior**.

Layout:

```text
lab-behavior/
├── v1/demo/api/Rules.java
├── v2/demo/api/Rules.java
└── client/demo/app/RuleMain.java
```

File `lab-behavior/v1/demo/api/Rules.java`:

```java
package demo.api;

public final class Rules {
    private Rules() {
    }

    public static boolean eligible(int score) {
        return score >= 60;
    }
}
```

File `lab-behavior/v2/demo/api/Rules.java`:

```java
package demo.api;

public final class Rules {
    private Rules() {
    }

    public static boolean eligible(int score) {
        return score >= 70;
    }
}
```

File `lab-behavior/client/demo/app/RuleMain.java`:

```java
package demo.app;

import demo.api.Rules;

public final class RuleMain {
    public static void main(String[] args) {
        int score = 65;
        System.out.println("Eligible: " + Rules.eligible(score));
    }
}
```

Commands on Linux/macOS/Git Bash:

```bash
mkdir -p behavior-out/v1 behavior-out/v2 behavior-out/client

javac --release 27 -d behavior-out/v1 \
    lab-behavior/v1/demo/api/Rules.java
javac --release 27 -d behavior-out/v2 \
    lab-behavior/v2/demo/api/Rules.java

jar --create --file behavior-out/rules-v1.jar -C behavior-out/v1 .
jar --create --file behavior-out/rules-v2.jar -C behavior-out/v2 .

javac --release 27 -cp behavior-out/rules-v1.jar \
    -d behavior-out/client lab-behavior/client/demo/app/RuleMain.java

java -cp "behavior-out/client:behavior-out/rules-v1.jar" demo.app.RuleMain
java -cp "behavior-out/client:behavior-out/rules-v2.jar" demo.app.RuleMain
```

Expected results:

| Runtime library | Output |
|---|---|
| `rules-v1.jar` | `Eligible: true` |
| `rules-v2.jar` | `Eligible: false` |

Neither `javac` nor the JVM linker has any reason to complain: `eligible(int)` still exists with descriptor `(I)Z`. Yet if the business contract states that a score of `65` must be accepted, the application has become **behavior-incompatible** after upgrading.

Detecting this requires a **contract test**, for example:

```java
// Illustrative assertion placed in test code:
if (!Rules.eligible(65)) {
    throw new AssertionError(
            "Business rule must not change in this release");
}
```

Tests must reflect **the stakeholder-approved contract**. If the new threshold is an intentional business change, the failing old test signals the need to update the contract, data, rollout, and communications — not necessarily to roll back the code.

## 11. Result Matrix Across the Three Experiments

| Experiment | Recompile client source on API v2 | Run old client binary with API v2 | Preserves old behavior? |
|---|---|---|---|
| A — add `select(String)` and `select(Integer)` | **FAIL**: ambiguous invocation | **PASS**: calls `select(Object)` | Yes, for the demonstrated input/logic |
| B — `String title()` → `CharSequence title()` | **PASS** | **FAIL**: `NoSuchMethodError` | Result not reached due to linkage failure |
| C — threshold `60` → `70` | **PASS** | **PASS** | **FAIL** for score `65` |

These outcomes **do not depend** on which new language features Java 27 introduces; they are core rules of the Java type system, class files, method descriptors, and linkage that continue to apply. Using JDK 27 keeps verification within the lesson's scope, though the takeaway applies when upgrading **any** Java library.

### Experiment Limitations

- Each experiment puts exactly **one API version** on the runtime classpath to avoid duplicate-class errors.
- Examples use the **classpath** without `module-info.java` to highlight source/binary/behavior before introducing JPMS rules.
- The `javac` and `java` commands in this document are for learners to run themselves; during Markdown authoring, **no build or Content QA execution was run**.
- Failures may manifest as exceptions only when the corresponding code executes. With insufficient test coverage, errors can remain latent.
- When running on Windows, the classpath separator is `;`, not `:` as on Linux/macOS.

## 12. When Upgrading the JDK Itself: Source Level, Class-File Version, and Runtime Version

Upgrading from an older JDK to **Java 27** differs from bumping a single third-party library version. Three configuration variables must be distinguished:

| Variable | Controls | Example |
|---|---|---|
| **Compiler JDK** | Which `javac` version performs compilation | `javac 27` |
| **Target release** | Language, platform APIs, and class-file target via `--release` | `javac --release 21 ...` |
| **Runtime JDK** | JVM and standard library executing class files | `java 21` or `java 27` |

### `--release` Is the Right Choice When Targeting a Supported Java Release

For example, a JDK 27 compiler can compile Java source using only Java 21 platform APIs:

```bash
javac --release 21 -d out/target21 src/demo/Main.java
```

If the source relies on an API introduced only after Java 21, the command **must fail at compile time** instead of producing class files incompatible with the target platform. The `--release` flag simultaneously configures the source language level, target class-file version, and Java SE API set used during compilation.

Conversely:

```bash
javac --release 27 -d out/target27 src/demo/Main.java
```

can emit class files requiring Java 27. A Java 21 JVM **cannot run** Java 27 class files by default. An overly old runtime will throw `UnsupportedClassVersionError`.

**Limitation:** `--release` controls **platform JDK** APIs; it does not guarantee that every **third-party dependency** on your classpath is compatible with the target runtime. If a third-party JAR was built with a higher class-file version or uses APIs unsupported by the target runtime, deployment can still fail. Testing on the **actual runtime** is mandatory.

### Class-File Major Version

Common milestones:

| Java | Class-file major version |
|---|---:|
| Java 8 | 52 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |
| Java 27 | 71 |

Inspect a file with:

```bash
javap -verbose -classpath out/target27 demo.Main
```

Look for `major version: 71` when a class is compiled targeting Java 27 normally. Major version indicates **bytecode loadability**, not behavioral compatibility or the JVM patch level.

### Why Not Set Only `-source` and `-target`?

`-source` selects language rules; `-target` selects the class-file format. Combining just those two flags **does not automatically restrict source from referencing newer APIs in the compiling JDK**. For modern Java cross-compilation, prefer `--release` whenever targeting a Java SE release supported by `javac`.

Some libraries ship **multi-release JARs** or native/FFM dependencies. In those cases, inspect the exact variant/entry selected by the target JVM rather than checking only the class-file version of a single entry.

## 13. JDK 27: Reading Release Notes by Impact Category

Oracle JDK 27 Release Notes (initial release date **15/09/2026**) explicitly categorize notable items into **source**, **binary**, and **behavioral** compatibility. A single release can change language, APIs, and system behavior in different areas. Do not treat the new-features list as a list of guaranteed compatibility failures.

Some **published JDK 27** examples for test planning:

| Change / Scope | Risks to Consider | How to Verify |
|---|---|---|
| **IANA 2026b** timezone data | Representation of certain historical/future timestamps by region may change | Regression tests for time zones, DST, business calendars |
| **G1** becomes the default GC in remaining environments | Throughput, pauses, and heap usage may differ due to GC policy | Measure latency/throughput/GC with real workloads and actual GC flags |
| **Compact Object Headers** on by default on applicable HotSpot | Object size and layout/performance may shift | Benchmarks and capacity tests; avoid assuming internal layout |
| **TLS 1.3 post-quantum hybrid key exchange** | Negotiation/compatibility with endpoints, proxies, and network appliances | TLS integration tests against real services, keeping certificate validation |
| Removed APIs or runtime behaviors noted in release notes | Compile/runtime breaks in affected API/tool areas | Cross-check each CSR/advisory against app dependencies and code paths |

JDK 27 **preview/incubator** items are not used in this lesson's examples, adhering to the requirement to cover only stable/current knowledge. When upgrading enterprise systems, preview features should likewise not be pulled into the production baseline merely to bypass a migration issue.

**Scope caution:** not all HotSpot/Oracle JDK changes are identical across every distribution, CPU architecture, OS, or JVM configuration. For instance, if an application explicitly configures a GC, a default GC change may not affect that area. Always identify the specific **vendor/update/build** of each environment.

### "Different Behavior" Does Not Always Mean "Bug"

A timezone database update reflecting a country's legislative change is **platform-valid**, yet may still cause an application's reports or payment schedules to differ from previously stored data. It is the application team's responsibility to align handling with business stakeholders and users, rather than concluding the new timezone data is wrong.

## 14. API Transformations Frequently Misclassified

JLS Chapter 13 describes changes that are or are not guaranteed binary-compatible for classes and interfaces.

| Library Change | Source Compatibility | Binary Compatibility | What to Check |
|---|---|---|---|
| **Add method with a new name** | Usually preserved | Usually preserved | Naming/inheritance conflicts or new behavior? |
| **Add overload** | May cause ambiguous calls on recompile | Does not alter overload chosen by old binaries | `null`, method references, varargs, generics |
| **Remove/rename public method** | Callers using old method fail to compile | Old clients can throw `NoSuchMethodError` | All released consumers |
| **Change parameter or return type** | Depends on caller/source and conversions | Can change descriptor, breaking linkage | `javap -s`, binary compatibility tool |
| **Change instance method to static or vice versa** | May alter legality of calls | Can throw `IncompatibleClassChangeError` | Method invocation bytecodes |
| **Change concrete method to abstract** | Clients/implementations may need updates | Can throw `AbstractMethodError` when called | Existing implementations |
| **Reduce visibility public → private** | Callers fail to compile | Can throw `IllegalAccessError` on resolution | Access flags, JPMS, reflection |
| **Modify method body only** | Usually still compiles | Preserves descriptor/linkage | Behavior, exceptions, perf, security |
| **Change `public static final` compile-time constant** | Source usually compiles | Not necessarily a linkage error | Value may have been **inlined** into old clients by the compiler |
| **Add enum constant** | Usually compiles when using old enum | Can be binary-compatible | Switch exhaustiveness and consumer behavior |
| **Change record components** | Callers using constructor/accessors may fail | Can change constructor/accessor descriptors | Deconstruction patterns, serialization/schema |
| **Change sealed hierarchy** | Exhaustive pattern switches may fail to recompile | Specific impact per JLS transformation rules | Review all variants/runtime cases |

This table is **not an absolute rulebook** for every API transformation. For class/interface inheritance, bridges, overrides, constants, sealed/record/enum types, and JPMS, consult the exact subsections of JLS 13 and test with real clients.

### Compile-Time Constants Can Cause Old Binaries to Use Stale Data

API v1:

```java
public final class Flags {
    public static final String MODE = "old";
}
```

API v2:

```java
public final class Flags {
    public static final String MODE = "new";
}
```

If `Flags.MODE` is a **constant variable** (`static final` String initialized with a constant expression), the compiler can embed the value `"old"` **directly** into the bytecode of an old client. Swapping only the library JAR to v2 leaves the old client reading `"old"` without any linkage error; only recompiling the client reveals `"new"`.

This is a **behavioral/version-skew trap**. Do not use public compile-time constants for configuration values expected to change across releases while assuming old binary consumers will pick up the new value automatically.

## 15. Generic Types, Erased Signatures, and Bridge Methods

When designing APIs with generics, consider two perspectives:

- **Source type checking:** the compiler validates generic bounds/type inference and may emit warnings or errors when generic APIs change.
- **Runtime linkage:** the JVM largely operates on **erased descriptors** and compiler-generated synthetic bridge methods needed to preserve polymorphism.

Example:

```java
interface Converter<T> {
    T convert(T input);
}

final class StringConverter implements Converter<String> {
    @Override
    public String convert(String input) {
        return input.trim();
    }
}
```

The compiler may emit a bridge method for `StringConverter` matching the erasure of `Converter<T>.convert`. Inspect with:

```bash
javap -p -c -v demo.StringConverter
```

once the class has been compiled onto the appropriate classpath; `demo.StringConverter` here is an illustrative name for a practice package structure.

**Do not strip or "optimize away" bridge bytecode through careless packaging steps.** If an old binary invokes the existing descriptor, removing it can cause linkage errors. When modifying generic signatures or type bounds, use binary API analysis tools and integration tests rather than reading source alone.

## 16. JPMS, Classpath, and Reflective Access Can Break Runtime Compatibility

Since Java 9, **JPMS** introduces module boundaries:

- `requires` governs readability between named modules.
- `exports` permits access to public packages/types per module rules.
- `opens` permits reflective access where needed.

A JAR may download cleanly via Maven/Gradle yet remain **unusable** when run on the module path if the module is not resolved or a package is not exported. This is a **module configuration/access** failure, not necessarily a version mediation issue.

Example descriptor:

```java
module com.example.orders {
    requires java.net.http;
    requires com.example.contracts;
}
```

The compiler/runtime must find those named modules in a valid module graph; `requires` **does not** download dependencies from the Internet or embed Maven versions inside `module-info.java`.

### Reflection and Strong Encapsulation

A framework may use reflection to open constructors or fields that application source never imports directly. After a JDK upgrade, reflective access into internal/non-opened packages can fail with `InaccessibleObjectException` even though source compiles and public methods still link.

Sustainable remediation order:

1. Upgrade the framework/library to a version supporting the target JDK.
2. Use supported public APIs rather than JDK internals.
3. Open only the necessary packages via `opens` or bounded contract configuration.
4. Use `--add-opens` **narrowly and temporarily** during investigation or transition, never as a permanent blanket fix for all packages.

Do not use obsolete unconditional access flags from older Java guides to "fix" errors. Java 27's module architecture and access boundaries must be respected rather than broadly disabled.

## 17. ClassLoaders and Which Artifact Version Is Actually Loaded

Even when the dependency graph has the right versions, the JVM can load a different class than expected if the environment contains:

- Two JARs with the same binary class name on the classpath.
- A container/server supplying its own JAR.
- A fat JAR containing shaded copies or nested JARs.
- A custom class loader or plugin loader with its own search order.
- A module path configured differently from the build/test command.

When encountering `NoSuchMethodError`, do not look only at `pom.xml` or `build.gradle.kts`; find **the exact class loaded at runtime**.

### Observing Class Loading in the JVM

```bash
java -Xlog:class+load=info -cp "app.jar:lib/*" com.example.Main
```

This is a diagnostic command structure, not a runnable command without real `app.jar`, `lib`, and main class. The output can show which JAR/module each loaded class came from. Filter/log appropriately to avoid excessive volume and sensitive data exposure.

`Class.getProtectionDomain().getCodeSource()` can also help observe a class's code source in some environments, though it may not be available in all loaders and **does not** replace class-loading tracing.

If using multi-release JARs, check the entry/class **actually** chosen by the runtime for the Java version, not just the base entry. Verify packaging and runtime variants before diagnosing an API/binary mismatch.

## 18. Serialization, Protocols, and Data: Behavioral Compatibility Beyond `.class`

Source and binaries can be completely valid while an application still fails to exchange data with an older version due to **schema/protocol** changes.

Examples:

| Component | Change | Problem |
|---|---|---|
| JSON REST API | Field renamed or meaning of `null` changed | Old consumer parses differently or fails |
| Database schema | Added `NOT NULL` column without default | Old app version cannot write rows |
| Serialized Java object | Changed data layout, `serialVersionUID`, or filter | Can throw `InvalidClassException`/mis-deserialize |
| Messaging | Changed event type/order or schema compatibility | Consumer on old version misprocesses events |
| TLS | Changed cipher list/provider/certificate policy | Connections rejected despite valid source/binary |
| Timezone/locale | Updated rules/formatting | Calendars, amounts, day/month names, or display strings differ |

**Java Object Serialization** still exists in the platform, but should not be chosen by default for untrusted input. For external data exchange, prefer formats/protocols with explicit schemas and controlled compatibility policies; if Java serialization must be used, apply current input-filtering mechanisms and security reviews.

### Stepwise Schema Migration

When servers and clients deploy at different times:

1. Add new fields so old consumers can still read payloads when supported by the protocol.
2. Read/accept both old and new formats during the transition window where appropriate.
3. Deploy the version supporting both sides first.
4. Monitor data/consumers still using the old format.
5. Remove the old schema only after evidence shows all relevant clients have migrated.

This is an example of **distributed behavioral compatibility across versions**, which cannot be proved with `javac` or a bytecode checker alone.

## 19. Current JDK Tools for Investigating Compatibility

The JDK provides several tools, though **each answers only part of the question**:

| Tool / Command | Purpose | Limitations |
|---|---|---|
| `java --version`, `javac --version` | Verify the actual runtime/compiler JDK | Does not prove application compatibility |
| `javac --release N` | Check source and Java SE APIs against target release | Does not verify third-party runtimes |
| `javap -s -p` | View method/field descriptors | Does not verify business behavior |
| `javap -c -v` | View bytecode, constant pool, class version | Does not automatically detect all API breaks |
| `jdeps --jdk-internals` | Find static dependencies on JDK internal APIs | May miss reflection/dynamic loading |
| `jdeprscan` | Find usage of deprecated Java SE APIs | Not a scanner for all error sources/behaviors |
| `jar --describe-module` | Inspect module descriptor/automatic module details of a JAR | Does not replace runtime module resolution |
| `java --show-module-resolution` | Observe the module graph resolved at launch | Does not verify program logic |
| `java -Xlog:class+load=info` | Observe which classes are loaded from where | Can be very verbose; needs filtering |
| Maven/Gradle dependency report | Confirm selected versions/variants/classpath | Does not reveal all runtime behaviors |
| Unit/integration/contract tests | Observe behavior along covered paths | Does not prove all inputs/conditions |
| JFR/metrics/profiling | Compare CPU/GC/latency/resource behavior | Does not automatically detect API incompatibility |

Illustrative commands on an existing application JAR:

```bash
# Identify class files and JDK modules referenced by the artifact.
jdeps --jdk-internals app.jar

# Find APIs deprecated for removal within scan scope.
jdeprscan --for-removal app.jar

# Inspect module descriptor or automatic module metadata.
jar --describe-module --file app.jar
```

`app.jar` is a placeholder to replace with a real artifact. `jar --describe-module` can fail on invalid artifacts or unsuitable packaging; do not assume a fat JAR or nested JAR reflects the full JPMS graph.

**Rule:** static analysis tools detect risk indicators, but cannot replace **running the application under the real runtime and configuration**. Reflection, native code, service providers, and class loading by string name can leave gaps in static analysis.

## 20. Identifying Errors by Compatibility Layer

| Symptom | Common Issue Layer | What to Investigate |
|---|---|---|
| `cannot find symbol` | Source / compile | Removed method/class, imports, API/scope |
| `reference to method is ambiguous` | Source / overload | New overload, `null`, varargs, generics |
| `incompatible types` | Source / type checking | Return type, bounds, inference, annotation processors |
| `NoSuchMethodError` | Binary/linkage | Method descriptor, loaded JAR/class version |
| `NoSuchFieldError` | Binary/linkage | Field descriptor/name, loaded class |
| `IncompatibleClassChangeError` | Binary/linkage | Class/interface/static/instance change or structural change |
| `AbstractMethodError` | Binary/linkage | Old implementation lacking invoked method |
| `IllegalAccessError` | Binary/linkage/access | Access modifier or module access during linkage |
| `UnsupportedClassVersionError` | Classfile/runtime mismatch | JDK target vs. runtime version |
| `InaccessibleObjectException` | Reflection/module access | JPMS exports/opens, library internals |
| `InvalidClassException` | Serialization schema mismatch | `serialVersionUID`/serialization contract |
| Test output differs, no exception | Behavioral | Contract, locale/tzdb, inputs, algorithm, concurrency |
| CPU/GC increases post-upgrade | Runtime operational behavior | GC policy, JIT, heap settings, workload/host |
| HTTPS handshake fails | Runtime/configuration behavior | TLS policies, provider, cipher, truststore, endpoint |

The exceptions above are **hints**, not rigid classifications. For instance, `InaccessibleObjectException` is thrown at runtime when reflection is denied, but the root cause may be an un-upgraded library using internal APIs.

### A Linkage Error Can Stay Hidden Across Multiple Test Runs

The JVM does not necessarily resolve every method reference of every class at startup. If tests do not invoke the affected code path, `NoSuchMethodError` may surface only in production when a rare feature runs. Therefore, run integration tests on **paths relying on libraries**, rather than only confirming process startup.

## 21. Migration Must Not Be Equated with Removing Every Old API

An API marked **deprecated** can still exist and function in JDK 27; deprecation can be directional guidance rather than "unusable." However, APIs marked **deprecated for removal** carry higher risk in future JDK releases.

Process:

1. Identify deprecated APIs and their actual usage scope.
2. Read the release notes/migration guide for the **exact JDK version**.
3. Find a public, long-term supported replacement.
4. Migrate source and tests to the new contract.
5. Evaluate unsupported dependencies separately; upgrade or replace libraries.
6. Test **binary consumers that cannot yet be recompiled**.

For instance, an old application heavily dependent on JDK internal packages should not be maintained via broad access-opening flags. Java 27 enforces current encapsulation boundaries and provides replacement APIs for common tasks. Continuing to rely on internal APIs risks source/runtime breakage in subsequent upgrades.

When reading older Java guides, separate information **meant only to explain migration errors** from **techniques recommended for new development**. In this Java 27 lesson, prioritize currently supported standard APIs, avoiding preview features or hacks that bypass module rules.

## 22. Controlled Investigation: Do Not Change Multiple Variables at Once

When upgrading a Java 21 or Java 25 application to Java 27, a single PR often pulls in:

- A new JDK build.
- A new Maven/Gradle wrapper/plugin.
- One or more updated frameworks/libraries.
- A different base image/container and OS packages.
- Changed GC/TLS flags or deployment environment.

If everything changes simultaneously, it is very hard to pinpoint what altered a behavioral test. Compare using an **independent-variable matrix**.

Example:

| Case | Application code | Dependencies | Runtime | Purpose |
|---|---|---|---|---|
| A — Baseline | Old source/binary | Old libraries | Supported old JDK | Record current behavior |
| B — Runtime-only | Old binary | Old libraries | JDK 27 | Isolate runtime/JDK issues |
| C — Dependency-only | Matching source/binary | New libraries | Old JDK if supported | Isolate library issues |
| D — Recompile | Old source recompiled | New libraries | JDK 27 | Verify source compatibility |
| E — Release candidate | Updated source | New libraries | JDK 27 and production image | Verify full contract |

Not every cell in the matrix is feasible: a new dependency may **require JDK 27** and cannot run on the older JDK. Mark cells explicitly as "unsupported/infeasible" rather than faking a PASS.

What matters is having a **comparative baseline and traceable changes**, not running meaningless combinations.

## 23. Compatibility Pipeline for Libraries Published to Third Parties

When maintaining a Java library used by multiple teams, two consumer groups must be protected:

- **Source consumers:** teams rebuilding from source against the new version.
- **Binary consumers:** teams compiled against the old library who only swap the JAR at runtime.

A reliable pipeline should include these stages:

```mermaid
flowchart TD
    A["Library v1 + fixtures/client binaries"] --> B["Build library v2"]
    B --> C["Recompile client source on v2"]
    B --> D["Run old client binary with library v2"]
    B --> E["Compare public API / descriptors"]
    C --> F{"Source still valid?"}
    D --> G{"Binary links cleanly?"}
    E --> H["Triage API changes"]
    F --> I["Contract + integration tests"]
    G --> I
    H --> I
    I --> J["Compare behavior + perf + schema"]
    J --> K["Release gate / versioning policy"]
```

### Recommended Verification Steps

1. **Capture the API baseline:** save public/protected signatures/descriptors or binary API checker output for v1.
2. **Compile source consumers:** use the new compiler/JDK and dependencies; log compiler errors.
3. **Preserve old binary consumers:** build fixtures from v1 and retain `.class`/JARs; run them against v2 **without recompiling**.
4. **Diff binary API:** detect removed methods, changed return/parameter types, visibility, static/instance shifts, and interface/record/sealed changes.
5. **Run contract tests:** verify outputs, exceptions, serialization, and protocol semantics.
6. **Test the ecosystem:** module path, reflection, test frameworks, plugins, and containers.
7. **Run on the exact deployment JDK:** including vendor/update, flags, timezone, locale, and TLS.
8. **Review versioning:** breaking changes require migration guides and an appropriate release policy; do not bump only a patch number.
9. **Archive evidence:** dependency graphs, tool versions, compiled binaries, logs, test results, and release decisions.

API checking tools such as **Revapi**, **japicmp**, or similar signature checkers may be used **once organizationally approved and version-pinned**. They detect breaking binary/source API changes, though they cannot prove behavioral compatibility on their own.

## 24. Deployed Applications: Test the Actual Artifact, Not Just Source

For end applications, CI typically compiles all application and test code together, making it easy to overlook **internal JARs previously compiled against older APIs**.

A practical runtime checklist:

- Exact artifact hashes/coordinates for every dependency in the runtime graph.
- No duplicate-class JARs on the classpath.
- No modules or automatic modules omitted from required layers.
- Service providers supplied via `uses/provides` or `META-INF/services` along the execution path.
- Native libraries/FFM integration tested on the right CPU/OS/ABI.
- Framework reflection/bytecode generation working under current JPMS rules.
- Schemas, serialized caches, event formats, and HTTP clients remaining compatible.
- CPU/GC, memory footprint, startup latency, and resource limits observed on the production image.
- Old JVM flags reviewed against release notes; no removed flags kept blindly.

**A passing build in CI does not confirm which JAR runs in production.** Link source commit → dependency graph → artifact digest → runtime image → deployed instance. In systems with multiple microservices, also verify compatibility between service versions deployed at different times.

## 25. Pre-Upgrade Test Matrix for Java 27

A thorough verification strategy should include both **expected success conditions** and **deliberate failure conditions**:

| Scenario | Input / Setup | What to Observe |
|---|---|---|
| Source compatible | Old client source + library v2 | Compiler PASSES with exact compiler flags |
| Source fails due to overload | Experiment A, calling `select(null)` with API v2 | Compiler reports ambiguity |
| Binary compatible | Client binary compiled on API v1 + API v2 keeping old descriptor | Runs and calls old method cleanly |
| Binary fails due to return type | Experiment B, old binary + API v2 | `NoSuchMethodError` on invocation |
| Behavioral mismatch | Experiment C, score `65` | Result flips `true → false` and contract test flags difference |
| Removed API | Public v1 method absent in v2 | Source recompile fails; old binary may fail linkage |
| Static ↔ instance | Library changes method declaration kind | Expect `IncompatibleClassChangeError` when path executes |
| Constant inlining | Changed value of public `static final String` | Old client binary may retain previous value |
| Java 27 classfile on old runtime | Compiled with `--release 27`, run on Java 21 JVM | Expected `UnsupportedClassVersionError` |
| Java 21 target from compiler 27 | `javac --release 21` with Java SE 21 APIs | Corresponding source/standard APIs compile cleanly |
| New JDK API dependency in target 21 | Source uses post-Java-21 API | Target-21 compiler must report an error |
| Reflection into non-open package | Framework accesses private member | Identify access failure and proper configuration |
| Module resolution | Launch on module path with `module-info.java` | Modules resolve and exports/opens work properly |
| Runtime dependency conflict | Two JARs with same class, or build/runtime pick different versions | Identify actual loaded class and triage |
| Old-new serialization | Read payloads created by an earlier version | Schema/contract, exceptions, and data are valid |
| Locale/timezone | Fixtures with DST, time zones, and fixed locales | Snapshots/contracts evaluated when tzdb changes |
| TLS and HTTP | Connect to controlled test endpoints/proxies | Handshake and validation policies still hold |
| GC/performance | Representative workload before/after on identical resources | P95/P99 latency, throughput, pauses, memory |
| Image release | Deploy canary using exact digest | Runtime JDK/version matches approved artifact |

**Never run tests deliberately triggering binary/classfile errors in production.** Use temporary directories, fixture JARs, and isolated test runtimes. Tests must clearly specify expected **FAIL** conditions so illustrative errors are not mistaken for unexplained regressions.

### Measuring Behavioral Compatibility with Meaningful Tests

A good test captures **the contract users care about**. For example, instead of only asserting `format(date) != null`, construct date/time fixtures with DST zones/locales, pin the timezone data version, and specify expected outcomes under the updated policy.

For APIs returning collections, do not assert ordering if the API does not guarantee order; conversely, if a UI or wire protocol **promises** order, assert it explicitly. A behavioral test must not accidentally turn unpromised implementation details into a permanent contract.

## 26. When a Break Is Found, Which Remediation to Choose?

| Finding | Preferred Remediation | What to Avoid |
|---|---|---|
| Source ambiguous after adding overload | Fix call site with explicit cast/type or adjust API design | Breaking older library semantics just to silence the compiler |
| Old binary throws `NoSuchMethodError` | Restore old method descriptor or release breaking API with clear migration | Recompiling only one module and assuming all consumers caught up |
| `IllegalAccessError` / `InaccessibleObjectException` | Adjust public API/module openness appropriately, upgrade framework | Opening all JDK internals indefinitely |
| Java runtime does not support classfile | Run the right JVM or compile with appropriate `--release` | Renaming the JAR or ignoring the error |
| Business rule changed | Finalize contract, add compatibility mode/version if needed | Treating a passing build as sufficient |
| Timezone/locale data updated | Confirm data expectations, handle stored data and tests | Forcing users onto outdated display strings when laws changed |
| TLS handshake changed | Inspect truststore/certs/endpoints, configure supported TLS | Disabling certificate validation |
| Runtime performance degraded | Benchmark, profile, tune GC/heap with evidence | Raising heap blindly or using removed flags |
| Transitive library incompatible | Align graph/constraints/BOM, upgrade upstream, run integration tests | Unconditionally excluding transitive dependencies |
| Customers run old binaries | Keep binary API during transition or provide migration plan/version | Shipping a breaking change as a "minor" patch |

### Not Every Discrepancy Calls for a Rollback

If a behavioral change **is required by regulation or a security patch**, rolling back may reintroduce risk. Base the decision on impact, availability of a compatibility layer, feature flags, or schema rollout — not simply "it ran like before."

Conversely, if a breaking change **was unintentional**, fixing the API to preserve the old descriptor/behavior is usually far more predictable than forcing every consumer to rebuild immediately.

## 27. Practical Exercises

**Exercise 1 — Distinguish three layers.** For a library changing `calculateTax(int)` from formula A to formula B while keeping the signature, classify source/binary/behavior. Identify the tests required to detect the impact.

**Exercise 2 — Source incompatibility.** Run Experiment A: compile `Selector.select(null)` against API v1, swap the JAR to v2, then recompile source against v2. Capture the ambiguity error and explain why the old binary still selects `select(Object)`.

**Exercise 3 — Fix source properly.** After Exercise 2, test `Selector.select((Object) null)`, `Selector.select((String) null)`, and `Selector.select((Integer) null)`. Compare results and determine which cast preserves v1 behavior.

**Exercise 4 — Binary incompatibility.** Run Experiment B; use `javap -s` to compare the `String` descriptor with `CharSequence`. Explain why client source still recompiles while old classes throw `NoSuchMethodError`.

**Exercise 5 — Behavioral incompatibility.** Run Experiment C and write tests for scores `59`, `60`, `65`, `70`. Identify which inputs distinguish the two business rules.

**Exercise 6 — Class-file version.** Compile a simple class with `--release 21` and `--release 27` on JDK 27, and inspect the classfile major version using `javap -verbose`. Explain why Java 21 cannot run a target-27 classfile.

**Exercise 7 — Library upgrade.** Suppose `report-core` is built against `json-parser:3.0`, but the application runtime resolves `json-parser:2.0`. Read a `NoSuchMethodError` stack trace and outline how to inspect the dependency graph, classload origin, metadata, and runtime packaging.

**Exercise 8 — JPMS/reflection.** Write a public API module and a consumer module. Remove `exports` from the API package, then attempt reflective access into a package that is not `opens`. Classify source/module access vs. runtime reflection failures.

**Exercise 9 — Public constant.** Create `public static final String VERSION = "one"` in v1 and `"two"` in v2. Compile a client against v1, run with v2, compare with recompiling the client; explain constant inlining.

**Exercise 10 — JDK 27 migration.** From Java 27 release notes, pick one behavioral change such as timezone data, default GC, or TLS negotiation. Design a test or benchmark proving whether your application is affected.

**Exercise 11 — Compatibility gate.** Draft a CI plan including source recompilation, old-binary/new-library testing, binary API diff, behavioral contract tests, runtime deploy smoke tests, and performance baselines. Specify who reviews each failure kind.

**Exercise 12 — Schema rolling upgrade.** Describe two service versions exchanging JSON. Add a new field to the response, then rename an old field. Propose a backward-compatible rollout while old and new consumers coexist.

**Exercise 13 — Tool verification.** Run `jdeps --jdk-internals` and `jdeprscan` on an appropriate test JAR. Explain why clean output alone does not prove application reflection and behavior are safe.

**Exercise 14 — Release decision.** A JDK update patches a security vulnerability but changes TLS behavior with an older proxy. Design a security-compliant solution without disabling certificate verification just to pass tests.

## 28. Code Review / Migration Review Checklist

### Source Checks

- [ ] Identified compiler JDK, `--release`, dependency APIs, and annotation processors?
- [ ] Recompiled **old source consumers** against the new library/JDK?
- [ ] Checked overload ambiguity, type inference, generics, imports, and module exports?
- [ ] Source uses only current standard APIs, avoiding JDK internals/preview per policy?
- [ ] Distinguished compiler/toolchain compatibility from runtime compatibility?

### Binary Checks

- [ ] Saved/retained **old client binaries**, without accidentally recompiling before testing?
- [ ] Compared public APIs and critical method/field descriptors?
- [ ] Checked return types, parameter types, access modifiers, static/instance, abstract/concrete?
- [ ] Checked bridge methods, constant inlining, and record/sealed/enum API evolution if used?
- [ ] Ran old consumer JARs against the new library and checked for linkage errors?
- [ ] Classfile major version matches the JVM target?
- [ ] Verified exact JARs/classes/modules loaded, avoiding duplicate classes?

### Behavioral and Environmental Checks

- [ ] Documented contracts for outputs, exceptions, side effects, schemas, and protocols?
- [ ] Integration/contract tests cover main and rare paths?
- [ ] Compared locale/timezone/Unicode/TLS behavior with real data/configurations?
- [ ] Module path, reflection, native code, and service providers tested in the real environment?
- [ ] GC/heap/latency/throughput compared on a representative workload?
- [ ] Distinguished valid changes from security/legal updates vs. regressions?
- [ ] Tested canary with exact-digest artifacts/runtimes and rollback/migration policy?

### Diagnostics and Handoff

- [ ] Every PASS/FAIL records exact **source, binary, runtime, and library versions**?
- [ ] Saved logs, stack traces, dependency graphs, API diffs, test results, and test environments?
- [ ] Breaking changes have release notes, migration guides, and a versioning policy?
- [ ] Did not use a "green build" as the sole proof of compatibility?
- [ ] Did not keep security-disabling flags or encapsulation hacks as permanent solutions?

## 29. Official References

### Java Specifications and JDK 27

- [Java Language Specification SE 27 — Chapter 13: Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se27/html/jls-13.html): defines binary compatibility, method result type changes, overloading, generics, interfaces, enums, records, and sealed types.
- [Java Language Specification SE 27 — §15.12 Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.12): overload resolution and most-specific method selection at compile time.
- [Java Virtual Machine Specification SE 27 — Chapter 4: The class File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html): constant pool, method/field descriptors, class-file versions.
- [Java Virtual Machine Specification SE 27 — Chapter 5: Loading, Linking, and Initializing](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-5.html): resolution and linkage.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): new changes, compatibility issues, timezone data, GC, TLS, and source/binary/behavioral categorization.
- [Oracle JDK Migration Guide, Release 27](https://docs.oracle.com/en/java/javase/27/migrate/index.html): preparation/migration steps, removed APIs/tools, and security impacts.
- [Java SE 27 API Documentation](https://docs.oracle.com/en/java/javase/27/docs/api/index.html): current public APIs.

### JDK 27 Diagnostic Tools

- [`javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, source/target, and compile options.
- [`javap`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html): method/field descriptors, bytecode, constant pool.
- [`jdeps`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): JDK internals and dependency analysis.
- [`jdeprscan`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): identifying usage of deprecated Java SE APIs.
- [`jar`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html): inspecting modular JAR descriptors.
- [`java`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): launching the JVM, module resolution, and unified logging.
- [`UnsupportedClassVersionError`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/UnsupportedClassVersionError.html), [`NoSuchMethodError`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/NoSuchMethodError.html), [`IncompatibleClassChangeError`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/IncompatibleClassChangeError.html): diagnosing linkage/bytecode errors.

**Conclusion:** With Java 27, **source compatibility** asks whether old code can recompile, **binary compatibility** asks whether old `.class` files can link against new APIs, and **runtime behavioral compatibility** asks whether the program continues fulfilling its contract and operational constraints. The three dimensions **do not imply one another**. To upgrade safely, **maintain a baseline**, **test both source and binary consumers**, **compare behavioral contracts**, **verify exact artifacts/runtimes**, and roll out changes through an auditable release and monitoring process.
