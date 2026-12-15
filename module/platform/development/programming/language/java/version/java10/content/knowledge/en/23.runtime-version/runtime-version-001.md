# `Runtime.version()` and the Running JVM Version

*Parent topic: `Runtime.Version` — Java 10. This lesson explains how to retrieve, parse, and use the version of the Java environment executing the program itself, distinguishing the Java runtime version from the JVM implementation version and the JDK version used for compilation. It prioritizes APIs that still apply in modern Java; complete examples can be compiled and run on JDK 17 or later.*

## 1. Short Answer: What Is `Runtime.version()`?

The call:

```java
Runtime.Version version = Runtime.version();
```

returns an object of type **`java.lang.Runtime.Version`** describing the **Java Runtime Environment version of the running Java process**. The `Runtime.Version` class resides in `java.lang.Runtime`, so it can be accessed directly without an `import`.

If you only need to know the running **Java version line** to perform an appropriate check, use:

```java
int feature = Runtime.version().feature();
```

For example, when the process is running on JDK 17, `feature()` returns 17; when running on JDK 21, it returns 21. These are **examples**, not an assumption that your program is running on a fixed version. Each deployment or machine may have a different runtime.

**Important distinction:** The Javadoc defines `Runtime.version()` as the **Java Runtime Environment** version. It is the practical answer to "Which Java is running this program?", but it is not the exact name of the **JVM implementation** or all JVM build details. If you want metadata about the VM itself, also read system properties such as `java.vm.name`, `java.vm.vendor`, and `java.vm.version`.

`Runtime.version()` is a **static method**; it is not called on a `Runtime` object you create. `Runtime.getRuntime()` is a different API used to obtain the execution environment object for various resource/process tasks. You can use the syntax `Runtime.version()` directly.

## 2. Learning Objectives

After this lesson, you will:

1. Understand that `Runtime.version()` reads the version of the **current Java process**, not every Java installed on the machine.
2. Distinguish `Runtime.Version` from the strings `System.getProperty("java.version")` and `System.getProperty("java.vm.version")`.
3. Use the modern accessors `feature()`, `interim()`, `update()`, and `patch()`.
4. Understand the Java 10+ version-number scheme under JEP 322 and why trailing zero components are omitted.
5. Read `pre()`, `build()`, `optional()`, and `version()` with the proper `Optional` and `List<Integer>` types.
6. Parse valid version strings using `Runtime.Version.parse(...)` and recognize syntactically invalid strings.
7. Compare version numbers using `compareTo` instead of lexicographical string comparison.
8. Distinguish pre-release, build number, optional build information, and comparisons that ignore optional information.
9. Build minimum version requirement checks without confusing them with the ability to automatically use APIs that the source code cannot compile against.
10. Test programs according to actual runtime behavior, avoiding expected output hardcoded to a single JDK on the author's machine.

## 3. Java 9 and Java 10 Context

A historical fact that should be stated **accurately**:

- **`Runtime.version()` and `Runtime.Version` appeared in Java 9.**
- **Java 10** adopted the time-based numbering scheme under **JEP 322 — Time-Based Release Versioning**, with the components `FEATURE.INTERIM.UPDATE.PATCH`.
- The accessors `feature()`, `interim()`, `update()`, and `patch()` were added in **Java 10**, and **this is the group that should be used** in modern Java programs.
- The older accessors `major()`, `minor()`, and `security()` were **deprecated in Java 10** because their names no longer reflected the meaning of the new scheme. Do not use them as a teaching approach or a way to write new code.

It is necessary to distinguish "when a method was introduced" from "when the version numbering scheme was refined." A lesson in the Java 10 module about `Runtime.Version` does not mean claiming the entire API first appeared in Java 10.

### 3.1. Why Does the New Scheme Matter?

The values `feature`, `interim`, `update`, and `patch` describe the **role of a release** rather than simply "major/minor/security" as in the historical naming.

Illustrative examples:

```text
17          -> feature 17, interim 0, update 0, patch 0
17.0.10     -> feature 17, interim 0, update 10, patch 0
17.0.10+7   -> as above, with build number 7
21-ea+12    -> feature 21, pre-release "ea", build 12
```

These strings are **sample versions only** for learning; they do not imply the machine is running version 17 or 21.

## 4. Numeric Version Components

The conceptual format from Java 10 onward:

```text
$FEATURE.$INTERIM.$UPDATE.$PATCH
```

The first four components have specific meanings:

| Component | Accessor | Meaning |
| --- | --- | --- |
| `FEATURE` | `feature()` | Counter for feature releases |
| `INTERIM` | `interim()` | Counter for interim releases with compatible changes |
| `UPDATE` | `update()` | Counter for update releases fixing bugs, security issues, and regressions |
| `PATCH` | `patch()` | Counter for emergency patch releases |

All four accessors return **`int`**. If a component does not appear in the version string, the corresponding accessor returns **0** (except `feature`, which is always present).

### 4.1. Not Every Zero Component Appears in the String

A valid version number **has no trailing zero elements**. Therefore:

- `17` is valid, and has `interim() == 0`, `update() == 0`, `patch() == 0`.
- `17.0.10` is valid: the middle 0 is necessary to specify `update=10`.
- `17.0` or `17.0.0` is not a valid way to write a version number under `Runtime.Version.parse` rules because the trailing elements are 0.
- `17.0.10.0` also has a trailing zero element and is not a valid version number.
- `17.0.10+7` is valid and contains build number 7.

Do not split the string with `split("\\.")` and assume there are always four parts. One version may have only a single numeric component; another may also include `-ea` or `+7`. Use the defined accessors to read the needed components.

### 4.2. A Version Number Is Not Restricted to Four Numbers

According to the Javadoc, a version number may have **more than four components**; from the fifth element onward, usage depends on the implementor. Therefore, you should not enforce a regex that only accepts four parts and call every other version invalid, when `Runtime.Version` can represent a longer numeric sequence.

`version()` returns a `List<Integer>` of the numeric elements present; it does not append omitted trailing zeros just to make the list four elements long.

## 5. Program 1: Querying the Running Java Version Without Hardcoding Numbers

Create the file **`RunningRuntimeDemo.java`**:

```java
public class RunningRuntimeDemo {
    public static void main(String[] args) {
        Runtime.Version running = Runtime.version();

        System.out.println("type="
                + running.getClass().getSimpleName());
        System.out.println("featureAtLeast17="
                + (running.feature() >= 17));
        System.out.println("componentsNonnegative="
                + (running.interim() >= 0
                && running.update() >= 0
                && running.patch() >= 0));
        System.out.println("featureIsFirstElement="
                + (running.version().get(0) == running.feature()));
        System.out.println("runtimeSpecMatchesFeature="
                + Integer.toString(running.feature()).equals(
                        System.getProperty("java.specification.version")));
        System.out.println("vmVersionPresent="
                + (System.getProperty("java.vm.version") != null));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 RunningRuntimeDemo.java
java RunningRuntimeDemo
```

Stdout on a standardly configured Java SE 17+, with standard system properties intact:

```text
type=Version
featureAtLeast17=true
componentsNonnegative=true
featureIsFirstElement=true
runtimeSpecMatchesFeature=true
vmVersionPresent=true
```

Explanation:

1. `Runtime.version()` returns a `Runtime.Version`; the nested class name is `Version`.
2. Because the example requires running Java 17+, `featureAtLeast17` is `true` regardless of whether the runtime is 17, 21, or a newer release.
3. Version components are non-negative; `feature()` is the first element in the `version()` list.
4. `java.specification.version` in modern Java standards is the **feature element** of the runtime version, represented as a String.
5. `java.vm.version` is a standard system property containing the VM implementation version; the example only checks its presence without guessing the vendor name or build number.

**Do not hardcode the output to `feature=17`** when the program is compiled with `--release 17`. Depending on the JDK used to run it, `Runtime.version().feature()` may be a larger number.

### 5.1. If You Want to Print the Actual Machine Version

```java
var running = Runtime.version();

System.out.println("runtime=" + running);
System.out.println("feature=" + running.feature());
System.out.println("interim=" + running.interim());
System.out.println("update=" + running.update());
System.out.println("patch=" + running.patch());
System.out.println("pre=" + running.pre().orElse("none"));
System.out.println("build=" + running.build().map(Object::toString)
        .orElse("none"));
```

This is an illustrative snippet inside `main` or a method. **There is no fixed stdout valid for every machine**: one runtime may be on feature 17, another on feature 21, an early-access build has `pre()`, and different builds have their own build numbers. That is the real purpose of `Runtime.version()`: **querying the real environment**, not returning a sample string.

## 6. What Methods Does `Runtime.Version` Have?

| API | Return Type | Usage |
| --- | --- | --- |
| `Runtime.version()` | `Runtime.Version` | Get the Java runtime version of the current process |
| `feature()` | `int` | Feature release, e.g., 17 |
| `interim()` | `int` | Interim release or 0 |
| `update()` | `int` | Update release or 0 |
| `patch()` | `int` | Patch release or 0 |
| `version()` | `List<Integer>` | Sequence of numeric version components |
| `pre()` | `Optional<String>` | Pre-release identifier, if present |
| `build()` | `Optional<Integer>` | Build number, if present |
| `optional()` | `Optional<String>` | Additional build information, if present |
| `toString()` | `String` | Version string in standard format |
| `Runtime.Version.parse(String)` | `Runtime.Version` | Parse a valid version string |
| `compareTo(Version)` | `int` | Compare according to version rules, including optional info |
| `compareToIgnoreOptional(Version)` | `int` | Compare ignoring optional build information |
| `equals(Object)` | `boolean` | Equality based on the version string |
| `equalsIgnoreOptional(Object)` | `boolean` | Equality ignoring optional build information |

**`major()`, `minor()`, and `security()` may still appear when reading legacy code, but they have been deprecated since Java 10.** When writing new examples, use `feature()`, `interim()`, and `update()`. Do not call `security()` and interpret that number as the runtime's "security level": in the new scheme, the third component is the update counter.

### 6.1. `version()` Is Not a String and Is Not Always Four Elements Long

```java
var v = Runtime.Version.parse("17.0.10+7");
System.out.println(v.version()); // [17, 0, 10]
```

The list consists of the three numbers appearing in `VNUM`, without a trailing `0` for `patch`. `version()` returns an **unmodifiable** list; do not try to `add` elements to "update" the version. To analyze another version, create a new object with `parse`.

### 6.2. `pre()`, `build()`, and `optional()` May All Be Absent

`Runtime.Version` does not assume every runtime has a pre-release identifier, a build number, or vendor optional text.

```java
var stable = Runtime.Version.parse("17.0.10+7");

System.out.println(stable.pre().orElse("none"));       // none
System.out.println(stable.build().orElse(-1));         // 7
System.out.println(stable.optional().orElse("none"));  // none
```

Avoid calling `.get()` unchecked on an `Optional` because it can throw `NoSuchElementException`. For optional data, use `orElse(...)` or `ifPresent(...)` to display information conditionally.

## 7. Numeric Part, Pre-Release, Build, and Optional Text

A version string can carry information beyond the numeric part, following this conceptual pattern:

```text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+- $OPT)?
```

This is only a schematic for reading the parts; the space in the last line is for readability and is **not** valid literal syntax. A valid literal example is `17+-vendor` if you want optional build information without a build number.

| Item | Example | Meaning |
| --- | --- | --- |
| `VNUM` | `17.0.10` | Sequence of version numbers |
| `PRE` | `ea` | Pre-release identifier such as early access |
| `BUILD` | `7` | Build number within a release line |
| `OPT` | `vendor.1` | Additional build identifying information |

Some valid strings to understand:

```text
17.0.10
17.0.10+7
21-ea
21-ea+12
17.0.10+7-vendor.1
17+-vendor.1
```

Do not mistake `optional()` for required information or an "update number." `optional` is additional text according to the version string scheme; `update()` is the third numeric part of `VNUM`.

## 8. Program 2: Parsing a Sample Version and Reading Components Accurately

Create the file **`ParsedVersionDemo.java`**:

```java
public class ParsedVersionDemo {
    public static void main(String[] args) {
        var version = Runtime.Version.parse("17.0.10+7");

        System.out.println("feature=" + version.feature());
        System.out.println("interim=" + version.interim());
        System.out.println("update=" + version.update());
        System.out.println("patch=" + version.patch());
        System.out.println("list=" + version.version());
        System.out.println("build=" + version.build().orElse(-1));
        System.out.println("pre=" + version.pre().orElse("none"));
        System.out.println("optional="
                + version.optional().orElse("none"));
        System.out.println("string=" + version);
    }
}
```

Compile/run:

```bash
javac --release 17 ParsedVersionDemo.java
java ParsedVersionDemo
```

Stdout is **deterministic** because the example parses a string literal rather than reading the real runtime:

```text
feature=17
interim=0
update=10
patch=0
list=[17, 0, 10]
build=7
pre=none
optional=none
string=17.0.10+7
```

Why can we write fixed stdout here when we should not do so in the `Runtime.version()` demo?

- `Runtime.Version.parse("17.0.10+7")` parses **the exact string written in the source**, so the component values can be determined beforehand.
- `Runtime.version()` queries the runtime of the machine running the program, so it depends on the environment.
- Both return the same **type** `Runtime.Version`, but their **data sources** differ.

**`parse` does not change the running JVM version.** Calling `Runtime.Version.parse("99")` only creates an object describing the version string "99"; it does not install Java 99, upgrade the process version, or make new APIs appear.

## 9. Comparing Versions with `compareTo`, Not Lexicographical Comparison

A common trap is:

```java
String a = "17.0.9";
String b = "17.0.10";

// a.compareTo(b) compares characters, not version numbers.
```

Lexicographical String comparison **does not** produce the correct version number order in all cases: in the update component, `"10"` and `"9"` differ in length/digits. Do not use `String.compareTo` to determine which update is newer.

Correct:

```java
var a = Runtime.Version.parse("17.0.9");
var b = Runtime.Version.parse("17.0.10");

boolean bIsNewer = b.compareTo(a) > 0;
```

`compareTo` compares the numeric parts by numeric value, then evaluates pre-release, build, and optional build information according to the Javadoc rules.

### 9.1. Pre-Release Precedes the Official Release

A version with `-ea` (early access) is considered **lower** than the same version number without a pre-release identifier.

```java
var early = Runtime.Version.parse("21-ea+12");
var release = Runtime.Version.parse("21+12");

System.out.println(early.compareTo(release) < 0); // true
```

Use the version rules instead of stripping `-ea` manually or comparing only `feature()` when the true requirement is a "stable release."

### 9.2. Build Number Is Also a Compared Component

According to `Runtime.Version.compareTo`, a version **without a build number** is considered less than a version with the same other components that **has a build number**; if both have build numbers, the build numbers are compared numerically. The `optional` part has its own comparison rules.

However, **syntactic version ordering does not prove that a vendor's build contains a specific security patch**. When checking a CVE or operational support, you must verify against the advisory, vendor, and patch list of that specific distribution.

## 10. `compareToIgnoreOptional` Is an Intentional Choice

Two strings:

```text
17.0.10+7-A
17.0.10+7-B
```

have the same version number `17.0.10`, the same build `7`, but different optional build information `A` and `B`.

According to `Runtime.Version`:

- `equals(...)` takes optional information into account, so the two Versions are **different**.
- `equalsIgnoreOptional(...)` ignores the `OPT` field, so the two Versions are **considered equal**.
- `compareToIgnoreOptional(...)` also ignores `OPT`, returning **0**.
- `compareTo(...)` can distinguish the two optional texts by ordering.

### 10.1. Program 3: Comparing Numbers, Early Access, and Build

Create **`CompareVersionDemo.java`**:

```java
public class CompareVersionDemo {
    public static void main(String[] args) {
        var oldVersion = Runtime.Version.parse("17.0.9+9");
        var newVersion = Runtime.Version.parse("17.0.10+7");

        var early = Runtime.Version.parse("21-ea+12");
        var stable = Runtime.Version.parse("21+12");

        var buildA = Runtime.Version.parse("17.0.10+7-A");
        var buildB = Runtime.Version.parse("17.0.10+7-B");

        System.out.println("numeric="
                + (newVersion.compareTo(oldVersion) > 0));
        System.out.println("eaBeforeStable="
                + (early.compareTo(stable) < 0));
        System.out.println("equalsOptional="
                + buildA.equals(buildB));
        System.out.println("equalsIgnoreOptional="
                + buildA.equalsIgnoreOptional(buildB));
        System.out.println("compareIgnoreOptional="
                + buildA.compareToIgnoreOptional(buildB));
        System.out.println("compareOptional="
                + (buildA.compareTo(buildB) < 0));
    }
}
```

Run:

```bash
javac --release 17 CompareVersionDemo.java
java CompareVersionDemo
```

Stdout:

```text
numeric=true
eaBeforeStable=true
equalsOptional=false
equalsIgnoreOptional=true
compareIgnoreOptional=0
compareOptional=true
```

**Distinction:** `equalsIgnoreOptional` and `compareToIgnoreOptional` **only ignore the optional build information field**, not all information beyond `feature`. `build()` is still a meaningful component; `pre()` is still meaningful. If you only want to ask "is this the same feature release?", compare `feature()` directly rather than redefining the ignore-optional methods.

When using sorted collections like `TreeSet` or `TreeMap`, remember that the comparator decides what counts as the "same key" in that set/map. If you choose `compareToIgnoreOptional`, two versions differing only in `OPT` may be treated as equivalent in the sorted collection; choose the comparator according to your actual needs. Do not use `equalsIgnoreOptional` with a standard `HashSet` and expect it to change default `equals/hashCode` behavior automatically.

## 11. Malformed Version Strings and Exceptions from `parse`

`Runtime.Version.parse(String)` is not a general parser for **every historical way Java versions were written or every text printed by a vendor**. It accepts a **version string conforming to the `Runtime.Version` grammar**.

Examples:

| String | Validly Parsed? | Why |
| --- | --- | --- |
| `17` | Yes | Single feature element |
| `17.0.10+7` | Yes | Valid numeric sequence and build |
| `21-ea+12` | Yes | Valid pre-release and build |
| `17.0` | No | Ends with a 0 element |
| `17.0.01` | No | Element `01` has a leading zero |
| `1.8.0_362` | No | Does not belong to the Java 10+ version string grammar |
| `"Java version 17"` | No | Contains words and spaces not in valid form |
| `null` | No | `parse(null)` throws `NullPointerException` |

In addition to `IllegalArgumentException` for unparseable strings, the Javadoc also documents `NumberFormatException` when a numeric element or build number exceeds the range representable by `Integer`. This is a distinct error branch worth knowing when processing external input.

**Do not** try to replace parse errors by manually splitting the String and calling `Integer.parseInt` on each component: you would have to reimplement pre-release, build, and optional text rules yourself.

### 11.1. Program 4: Catching Invalid Formats

Create the file **`InvalidVersionDemo.java`**:

```java
import java.util.List;

public class InvalidVersionDemo {
    public static void main(String[] args) {
        for (var value : List.of(
                "17.0", "17.0.01", "1.8.0_362")) {
            try {
                Runtime.Version.parse(value);
                System.out.println("accepted=" + value);
            } catch (IllegalArgumentException ex) {
                System.out.println("rejected=" + value);
            }
        }
    }
}
```

Run:

```bash
javac --release 17 InvalidVersionDemo.java
java InvalidVersionDemo
```

Stdout:

```text
rejected=17.0
rejected=17.0.01
rejected=1.8.0_362
```

`NumberFormatException` is a subclass of `IllegalArgumentException`, so it also falls into this catch branch if an out-of-range number is encountered. The example only uses fixed inputs to illustrate the grammar; with user input, you should provide clear error messages and bound input size to avoid processing unbounded data.

## 12. How Does `Runtime.version()` Differ from `System.getProperty("java.version")`?

Two common approaches:

```java
Runtime.Version running = Runtime.version();

String property = System.getProperty("java.version");
```

| Criterion | `Runtime.version()` | `System.getProperty("java.version")` |
| --- | --- | --- |
| Return type | `Runtime.Version` | `String` (or `null` if the property was removed/missing) |
| Purpose | Structured version information | Property describing the Java runtime version |
| Reading `feature` | `running.feature()` | Must parse a valid string or read the specification property |
| Comparing updates | `compareTo(...)` | Should not compare Strings directly |
| Value source | Running runtime API | System properties table that can be modified by code |
| VM implementation details | Not a dedicated VM vendor API | Also check `java.vm.version`, `java.vm.name`, `java.vm.vendor` |

`System.getProperty(...)` is useful for logging or configuration interaction, but for version checks you should prefer the structured object. An application can alter system properties with `System.setProperty`; **changing `java.version` after startup does not upgrade the JVM**, does not load a new runtime, and does not turn `Runtime.version()` into the fake version the program just wrote to the property.

### 12.1. Reading the JVM Name, Version, and Vendor

Standard properties:

| Property | Meaning |
| --- | --- |
| `java.version` | Java Runtime Environment version |
| `java.specification.version` | Specification version, corresponding to the runtime's feature element |
| `java.vm.version` | Java Virtual Machine **implementation** version |
| `java.vm.specification.version` | JVM specification version; the runtime's feature element |
| `java.vm.name` | Java Virtual Machine implementation name |
| `java.vm.vendor` | JVM implementation vendor |
| `java.vendor` | Runtime vendor |
| `java.home` | Installation directory of the Java runtime used by the process |

Example program **`JvmPropertiesDemo.java`**:

```java
public class JvmPropertiesDemo {
    public static void main(String[] args) {
        System.out.println("runtime=" + Runtime.version());
        System.out.println("java.version="
                + System.getProperty("java.version"));
        System.out.println("java.vm.version="
                + System.getProperty("java.vm.version"));
        System.out.println("java.vm.name="
                + System.getProperty("java.vm.name"));
        System.out.println("java.vm.vendor="
                + System.getProperty("java.vm.vendor"));
        System.out.println("java.home="
                + System.getProperty("java.home"));
    }
}
```

Run:

```bash
javac --release 17 JvmPropertiesDemo.java
java JvmPropertiesDemo
```

**There is no exact common stdout across all systems.** These lines depend on the running JDK/JRE, vendor, build, and installation path. The lesson does not print a sample "Java 17" and call it required output.

**Accurate phrasing:** `Runtime.version()` returns the executing **Java runtime** version, commonly used to identify the feature/update served by the process's JVM; `java.vm.version` is the **VM implementation's own version string**. They can have different formats, and the two strings should not be required to be identical.

## 13. The Running Runtime Differs from the JDK Used to Compile

Real-world scenario:

1. On a development machine, you use JDK 21 to invoke `javac --release 17`.
2. The `.class` files are generated at Java 17 compatibility level.
3. On another machine, the same artifact runs on Java 17, 21, or a newer compatible Java runtime.
4. `Runtime.version().feature()` reflects the **runtime of that process**, not the compiling JDK and not the `--release 17` number.

**A `javac --release 17` command does not lock `Runtime.version().feature()` to 17.** It is a compilation option that determines the Java 17 API and bytecode target for the compiled sources, not an instruction forcing the execution machine to use JDK 17.

Conversely, if a class was compiled targeting Java 21 but loaded by a JVM supporting only Java 17, an `UnsupportedClassVersionError` can occur immediately at class-loading time, before code like `if (Runtime.version().feature() >= 21)` inside that class ever gets a chance to run.

### 13.1. Java Used in the Terminal May Differ from Java Running a Service

```bash
java -version
javac -version
```

These are environment diagnostic commands. They may invoke executables found on the current terminal's `PATH`, while a Java service was launched from a different JDK path, container image, or runtime.

To know which Java is **actually running inside the application**, log `Runtime.version()` and, when needed, `java.home`/`java.vm.*` directly from that process. Do not infer a service's runtime solely from `java -version` output in a separate terminal.

### 13.2. One Host Can Have Multiple Java Processes

`Runtime.version()` does not search for the "newest Java installed on the machine." It does not scan the registry, `JAVA_HOME`, SDK managers, or multiple Java installation directories. Each running Java process has its own associated runtime; two services on the same host can easily report different `Runtime.Version` values.

To observe another process, you need monitoring/diagnostic tools or telemetry from that process itself; `Runtime.version()` in application A is not an API for querying all other running JVMs.

## 14. Safe Minimum Version Checks

Some application features may require a minimum feature release.

Example code running on Java 17+:

```java
static void requireJava17OrLater() {
    int feature = Runtime.version().feature();
    if (feature < 17) {
        throw new IllegalStateException(
                "Requires Java 17+, running " + feature);
    }
}
```

This is an illustrative method to be placed inside a class. It only checks the condition; it cannot turn a Java 11 JVM into Java 17 or make it understand Java 17 bytecode.

If your goal is **API availability**, check the version according to the Java release that introduced the API and ensure your code compiles and runs as designed. In a new application that only supports Java 17+, repeating `>= 17` checks everywhere may be unnecessary; build and deployment configuration are the primary sources of control.

### 14.1. Checking a Specific Update

```java
Runtime.Version minimum =
        Runtime.Version.parse("17.0.10");

boolean meetsMinimum =
        Runtime.version().compareTo(minimum) >= 0;
```

This compares the *entire version* according to the `Runtime.Version` grammar, not string comparison. However, a real-world requirement such as "patched for CVE X" is not just a `17.0.10` comparison; vendor distributions may backport fixes, apply patches differently, or have separate builds. When making security decisions, consult vendor advisories and patch policies rather than just comparing generic Java versions.

If you only want to check the minimum feature, `feature()` is simpler and less affected by build details. If you need to distinguish pre-releases, `compareTo` under the version rules behaves differently from comparing `feature()` alone.

### 14.2. Feature Support Is More Than Just a Feature Number

`Runtime.version().feature() >= 17` does not prove that every class or module is available, every preview feature is enabled, every native library is compatible, or every permission is granted. For example:

- A `jlink` runtime image may not contain the module you want to use.
- Preview features may require enabling flags and matching compilation/runtime conditions.
- Third-party library APIs depend on the library version, not automatically on the Java feature level.
- A VM capability may depend on configuration flags, CPU architecture, providers, or the environment.

**A version gate is a useful necessary condition, not a check for every capability.** For a specific capability, check the corresponding module/API/configuration and probe supported operations where appropriate.

### 14.3. Do Not Use a Version Gate to Guard Uncompilable Code

The following conceptual example **does not work** if you compile with a `--release` that lacks the API you reference:

```java
// Suppose SomeFutureApi only exists in a higher Java version
if (Runtime.version().feature() >= 99) {
    SomeFutureApi.doSomething();
}
```

This is **pseudocode illustrating a conceptual mistake**, not a real Java SE class. The compiler still has to resolve `SomeFutureApi` at compile time. An `if` condition cannot hide an unresolved symbol or incompatible bytecode.

If you truly need an artifact that runs across multiple feature releases, choose an explicit compatibility strategy: APIs common to the lower target, conditionally loaded adapters, controlled reflection when justified, or a multi-release JAR by contract — not simply putting new APIs inside an `if` branch.

## 15. Related Errors and Exceptions

| Situation | What to Know |
| --- | --- |
| `Runtime.version()` | Returns the `Runtime.Version` object of the current runtime |
| `Runtime.Version.parse("17.0.10+7")` | Returns a valid sample version object |
| `Runtime.Version.parse("17.0")` | `IllegalArgumentException` due to invalid version string |
| `Runtime.Version.parse(null)` | `NullPointerException` |
| `parse` with overly large numeric part | `NumberFormatException` per contract |
| `v.pre().get()` when no pre-release is present | `NoSuchElementException` from `Optional.get` |
| `v.version().add(999)` | `UnsupportedOperationException` because the list is unmodifiable |
| `v.compareTo(null)` | `NullPointerException` |
| `Runtime.version().feature()` | Returns the runtime's feature, not the compiler's |
| `System.getProperty("java.vm.version")` | Returns JVM metadata as a String, not automatically a `Runtime.Version` |

### 15.1. `Runtime.Version` Is a Value-Based Class

The Javadoc describes `Runtime.Version` as a **value-based class**. Focus on **value**, not object identity as a contract.

```java
var a = Runtime.Version.parse("17.0.10+7");
var b = Runtime.Version.parse("17.0.10+7");

System.out.println(a.equals(b)); // true
```

Do not use `a == b` to conclude two versions are the same; do not use value-based objects as monitors for `synchronized`. When comparison is needed, use `equals` or the comparators defined by the API.

### 15.2. Do Not Modify Standard System Properties to "Simulate" an Upgrade

```java
System.setProperty("java.version", "99");
```

This call **does not** change the process runtime. It only alters a value in the property table depending on environment conditions. Java docs warn that modifying standard system properties after startup can produce unpredictable results in APIs that rely on those values. For tests that need to simulate versions, extract version-comparison logic into a function that accepts a parsed `Runtime.Version` object instead of mutating `java.version`.

## 16. Separating Runtime Reading from Policy Testing

An easily testable structure:

```java
// Illustrative snippet inside a class:
static boolean supportsFeature(
        Runtime.Version actual, int minimumFeature) {
    return actual.feature() >= minimumFeature;
}
```

In production:

```java
boolean ok = supportsFeature(Runtime.version(), 17);
```

In tests:

```java
boolean testOld = supportsFeature(
        Runtime.Version.parse("11.0.20"), 17); // false

boolean testNew = supportsFeature(
        Runtime.Version.parse("21.0.2"), 17);  // true
```

Illustrative code inside a method. This approach lets you test logic on **sample versions** without re-running on an older JVM or mutating global properties. However, to verify **actual runtime compatibility**, you should still run integration/build tests on all declared supported JDKs.

A common mistake is calling `Runtime.version()` directly everywhere, making it hard to test branches for feature levels lower than your development machine's runtime. Isolating the environment dependency to one place or passing `Runtime.Version` into helpers makes code easier to verify.

## 17. Reading Versions via Command Line or Programmatic API?

| Goal | Tool/API | Limitation |
| --- | --- | --- |
| Query runtime **inside the process** | `Runtime.version()` | Says nothing about other Java processes |
| Read specific VM name/version | `java.vm.name`, `java.vm.version` | Strings depend on vendor/build |
| See JDK command used by terminal | `java -version` | May differ from a service's runtime |
| See compiler in terminal | `javac -version` | Not proof of a service's runtime |
| Compile for another Java feature | `javac --release N` | Does not force the running JVM to be version N |
| Parse an existing version string | `Runtime.Version.parse` | Only parses the grammar supported by the API |
| Compare releases | `Runtime.Version.compareTo` | Does not replace vendor compatibility policy |
| Get feature number | `Runtime.version().feature()` | Does not automatically verify module/preview/library availability |

### 17.1. Diagnostic Logging at Startup

An application can log once at startup:

```java
System.out.println("Java runtime: " + Runtime.version());
System.out.println("JVM: " + System.getProperty("java.vm.name"));
System.out.println("JVM version: "
        + System.getProperty("java.vm.version"));
```

In production, use a logger instead of `System.out` according to project standards. Vendor/build details can help debug environment differences. However, logs should not include all environment variables, `java.class.path`, or paths containing sensitive data unnecessarily.

## 18. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`Runtime.version()` returns the JDK version used to compile." | No: it returns the **running** Java runtime version |
| "Running `javac --release 17` means `Runtime.version().feature()` is always 17." | No: Java 17-compatible bytecode can run on a newer runtime |
| "`Runtime.version()` was first created in Java 10." | False: introduced in Java 9; modern accessors/scheme are associated with Java 10 |
| "`Runtime.version()` only returns a String." | False: returns `Runtime.Version` |
| "`Runtime.Version.parse("21")` switches the running JVM to Java 21." | False: only creates a version object |
| "`major()/minor()/security()` are the new recommended methods." | False: deprecated in Java 10; use `feature()/interim()/update()` |
| "`17.0.10` has `interim==10`." | False: `interim=0`, `update=10` |
| "`17` must be written as `17.0.0.0`." | False: trailing zero elements are not allowed in a version number |
| "`version()` always has four elements." | False: it only contains the components present |
| "`pre()`/`build()` are always present." | False: they are `Optional` |
| "Version `21-ea` is equivalent to the official `21` release." | No: a pre-release compares lower than a release without a pre-release |
| "`String.compareTo` is enough to compare 17.0.9 and 17.0.10." | No: parse and compare numerically |
| "`compareToIgnoreOptional` also ignores the build number." | No: it only ignores optional build information |
| "`equalsIgnoreOptional` makes `HashSet` automatically ignore optional." | No: the collection's default equals/hashCode is unchanged |
| "`java.version` and `java.vm.version` must be identical." | No: the two system properties have different meanings |
| "You can set `java.version=99` to make the app run on Java 99." | No: it does not upgrade the runtime |
| "`java -version` in the terminal describes every Java service on the host." | No: services may use different JDKs |
| "`feature>=N` guarantees every API, module, and preview feature is available." | No: you must check target, modules, configuration, and deployment |
| "A higher version is guaranteed to have patched every CVE." | No: you need advisory/vendor info and actual patches |
| "The build number is the update number." | No: `build()` and `update()` are different |
| "`Runtime.Version` can be modified in place via the `version()` list." | No: the list is unmodifiable |
| "Any JDK 8 version text can be passed straight to `parse`." | No: the new grammar does not accept every historical format |

## 19. Practice Exercises and Solutions

### Exercise 1 — Real Runtime

```java
var version = Runtime.version();
var n = version.feature();
```

What does `n` represent?

**Answer:** The feature release of the **Java runtime running this process**. Not the compiling JDK or a hardcoded Java number.

### Exercise 2 — Sample String

```java
var v = Runtime.Version.parse("17.0.10+7");
```

What are `v.feature()`, `v.interim()`, `v.update()`, `v.patch()`, and `v.build()`?

**Answer:** `17`, `0`, `10`, `0` respectively; `v.build()` is an `Optional<Integer>` with value 7. `v.version()` returns `[17, 0, 10]`.

### Exercise 3 — Omitted Zeros

Is `Runtime.Version.parse("17.0")` valid?

**Answer:** No, because the last element of the version number is 0. Use `"17"` to represent feature 17 with the remaining components equal to 0.

### Exercise 4 — String vs. Object

```java
var raw = System.getProperty("java.version");
var typed = Runtime.version();
```

What is the difference?

**Answer:** `raw` is a `String` retrieved from system properties; `typed` is a `Runtime.Version` with accessors and comparators. Do not compare version strings lexicographically to determine release order.

### Exercise 5 — Comparing Updates

Between `17.0.9` and `17.0.10`, which is newer?

**Answer:**

```java
var older = Runtime.Version.parse("17.0.9");
var newer = Runtime.Version.parse("17.0.10");

boolean newerIsGreater = newer.compareTo(older) > 0; // true
```

`Runtime.Version` compares numerically, not by string characters.

### Exercise 6 — Early Access

How does `21-ea+12` compare to `21+12`?

**Answer:** `Runtime.Version.parse("21-ea+12").compareTo(Runtime.Version.parse("21+12")) < 0` is `true`. A pre-release is less than a non-pre-release with the same numeric part.

### Exercise 7 — Ignoring Optional Build Information

Are `17.0.10+7-A` and `17.0.10+7-B` equal?

**Answer:** `equals` returns false, `equalsIgnoreOptional` returns true, and `compareToIgnoreOptional` returns 0. Build number `7` is still evaluated; only the differing optional suffix is ignored.

### Exercise 8 — Minimum Version

You want to require Java 17+ when the application starts. What is an appropriate expression?

**Answer:** `Runtime.version().feature() >= 17`. It checks the current runtime version; you still must compile with the appropriate target and have proper deployment configuration.

### Exercise 9 — Checking VM Vendor

Does `Runtime.version()` tell you the exact JVM name and vendor?

**Answer:** That is not the primary purpose of the API. Read `System.getProperty("java.vm.name")`, `java.vm.vendor`, and `java.vm.version` for JVM implementation metadata; results depend on the vendor.

### Exercise 10 — Security Builds

You want to verify that the runtime has patched a critical CVE. Is `feature() >= 17` enough?

**Answer:** No. Feature does not indicate whether an update/build includes a specific patch. You need the distributor's advisory, the corresponding update/build, and configuration/operational verification.

### Exercise 11 — Testing Across Multiple Java Versions

An artifact compiled with `--release 17` is run on Java 21. What does `Runtime.version().feature()` return?

**Answer:** It returns `21` on that Java 21 runtime, not `17` just because of the compilation target. If class-loading issues occur, check the class-file version and compatibility first.

### Exercise 12 — Modifying System Properties

Does `System.setProperty("java.version","99")` make `Runtime.version().feature()` return 99?

**Answer:** No. That operation only changes a standard system property (and is also discouraged for simulating a runtime). `Runtime.version()` describes the actual runtime; to test version logic, pass a `Runtime.Version.parse("99")` into an isolated test function.

### Exercise 13 — Optional Build

Is `Runtime.Version.parse("17").build().get()` safe?

**Answer:** No. `"17"` has no build number; `build()` is an empty Optional, and `get()` throws `NoSuchElementException`. Use `orElse(...)` or `ifPresent(...)`.

### Exercise 14 — Parsing Historical Versions

Why is `Runtime.Version.parse("1.8.0_362")` not a good way to check for Java 8?

**Answer:** That is a legacy-style string that does not conform to the `Runtime.Version` grammar of Java 9+ / Java 10+; to support real Java 8 compatibility, you need a separate build/runtime strategy, and Java 8 does not have `Runtime.version()`.

## 20. Pre-Production Project Checklist

1. **Do you want the current process's Java or a JDK installed on the machine?** `Runtime.version()` only returns the current process's runtime.
2. **Do you need the feature number or the whole version?** Use `feature()` for the Java branch, `compareTo` if other parts are needed.
3. **Have you distinguished the Java runtime version from the JVM implementation version?** Use `java.vm.*` when VM-specific details are needed.
4. **Do you understand `Runtime.version()` is static?** Do not instantiate `new Runtime()`.
5. **Are you using modern accessors?** Prefer `feature`, `interim`, `update`, `patch`; avoid deprecated `major`, `minor`, `security`.
6. **Are you hardcoding runtime output in tests?** Check invariants or parse sample versions instead.
7. **Are you confusing `--release` with the Java used to run?** They are two separate layers.
8. **Are you comparing with `String.compareTo`?** Use `Runtime.Version.compareTo`.
9. **Do you need to distinguish pre-releases?** `pre()` and the comparator matter.
10. **Do you need the build number?** `build()` can be empty.
11. **Do you need optional build metadata?** `optional()` is distinct from `update()`.
12. **Are you pairing comparison and equality methods properly?** `compareToIgnoreOptional` goes with `equalsIgnoreOptional`.
13. **Are you assuming `version()` always has four elements?** No; use accessors for absent numbers.
14. **Have you handled invalid parse strings?** `IllegalArgumentException`, `NullPointerException`, and out-of-range numbers.
15. **Are you using `parse` expecting to switch the environment to a new runtime?** `parse` only creates an object.
16. **Is a version gate backed by an actual build target?** An `if` branch cannot make a higher-version class compile.
17. **Could a runtime image lack modules or preview configuration?** A version number alone is not enough to guarantee capability.
18. **Do you have security/patching requirements?** Consult vendor advisories, not just the feature number.
19. **Do you have multiple Java installations or containers?** Collect information directly from each process.
20. **Are you logging appropriate metadata?** `Runtime.version()`, `java.vm.name`, and `java.vm.version` are useful; avoid over-logging sensitive data.
21. **Are you using a value-based class as a synchronization lock?** No; compare by value, not by identity.
22. **Are you writing version-simulation tests by mutating global system properties?** Prefer injecting a sample `Runtime.Version`.

## 21. Summary

**`Runtime.version()` returns a `Runtime.Version` reflecting the Java runtime version executing your own process.** When you need to identify the Java line, use `feature()`; when you need to read update or patch numbers, use `interim()`, `update()`, and `patch()`. These are the modern APIs of the Java 10+ scheme; do not use the deprecated `major()/minor()/security()`.

`Runtime.Version.parse` lets you create and validate a version from a valid string; `compareTo` knows how to compare numeric components, pre-release, build, and optional text. `Runtime.version()` differs from `parse` in that it **queries the real runtime**, rather than reading an example. For specific **JVM implementation** details, also use `java.vm.version`, `java.vm.name`, and `java.vm.vendor`.

**Do not treat the running JVM version as the compiler version or as every JDK installed on the machine.** Check the version in the exact process, test on real runtimes, understand the limits of version gates, and keep compatibility/security policies separate.

### Official API Documentation

- [Runtime.version() — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html)
- [Runtime.Version — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.Version.html)
- [System properties — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html)
- [JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322)
- [Oracle Java SE 17 — Version String Format](https://docs.oracle.com/en/java/javase/17/install/version-string-format.html)
- [Oracle Java SE 17 — Migrating from JDK 8](https://docs.oracle.com/en/java/javase/17/migrate/migrating-jdk-8-later-jdk-releases.html)
