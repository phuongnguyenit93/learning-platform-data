# `Runtime.version()` and `Runtime.Version` — Reading, Parsing, and Comparing Java Versions

**Topic:** API evolution from Java 9 to modern Java. This lesson focuses on `Runtime.version()` and the immutable class `java.lang.Runtime.Version`: how to read the running Java version, understand version-string components, compare versions, and make compatibility decisions. The Java examples use currently supported APIs and compile at Java 17+.

> **Key point:** `Runtime.version()` returns **the version of the Java runtime executing the program** as a `Runtime.Version` object. You can read `feature()`, `update()`, `pre()`, `build()`, or compare via `compareTo()` / `compareToIgnoreOptional()` instead of manually splitting the `"java.version"` string on dots.

## 1. Why Did Java Need a Structured Version API?

Previously, applications often relied on the `"java.version"` system property string and manually parsed dots, `_`, `-`, or a `1.` prefix. That approach was error-prone whenever version formatting changed and handled build, pre-release, or vendor metadata inconsistently. **Java 9** introduced `Runtime.version()`, the `Runtime.Version` class, and a new version-string scheme (JEP 223).

**Starting in Java 10**, Java adopted a time-based release model, clarifying the meaning of the `$FEATURE.$INTERIM.$UPDATE.$PATCH` fields (JEP 322). Consequently, current documentation recommends **`feature()` / `interim()` / `update()` / `patch()`**. The older accessors `major()` / `minor()` / `security()` have been **deprecated since Java 10**: do not treat them as the primary API for new code.

For example, a runtime might report:

```text
21.0.2+13-LTS
```

This is neither a floating-point number nor a string you can compare lexicographically. Each segment has its own meaning: `21` is the feature release, `0` is interim, `2` is update, `13` is build, and `LTS` is optional vendor-supplied metadata.

### Differences Among Three Concepts

| Concept | Example | Meaning |
| --- | --- | --- |
| **Current Java runtime** | `Runtime.version()` | Version of the JVM/JRE running **this very process**. |
| **A parsed Java version** | `Runtime.Version.parse("21.0.2+13-LTS")` | Data object representing a valid version string; **does not require** Java 21 to be installed on the machine. |
| **The compiler** | `javac --version` | Compiler version on PATH; may differ from the runtime executing the program. |

`Runtime.Version` is a **value-based class**: compare values using `equals(...)` or `compareTo(...)`; do not use `==` for version comparison and do not synchronize on its instances.

## 2. Current Version-String Pattern

The numeric portion normally follows this structure:

```text
$FEATURE.$INTERIM.$UPDATE.$PATCH
```

| Component | Meaning in Java 10+ | Example from `21.0.2` |
| --- | --- | --- |
| `$FEATURE` | Incremented for each new Java feature release. | `21` |
| `$INTERIM` | Reserved for compatible interim releases that do not change standard APIs under the scheme. | `0` |
| `$UPDATE` | Incremented for update releases fixing bugs, security issues, or regressions. | `2` |
| `$PATCH` | Reserved for emergency patch releases. | `0` if omitted |

Trailing `0` components are omitted. Therefore, **`21`** is a valid string with feature `21` and interim/update/patch equal to `0`. **`21.0.2`** is valid and `.version()` yields `[21, 0, 2]` — keeping the middle `0`. **`21.0.0` is invalid** syntactically because it ends with a `0` component; that version must be written as `21`.

Several valid examples under the schema:

```text
17
21.0.2
21.0.2+13
21.0.2+13-LTS
25-ea
25+8
25.0.1.1
```

A fifth and subsequent components may exist for implementation-specific extensions, so never assume every version string has at most four numbers. The dots in the string **do not** have decimal-point semantics.

### Trailing Parts of the Version String

Information beyond the version numbers is represented by **optional** components:

```text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+-$OPT)?
```

This is a simplified view of the valid forms in Javadoc, where:

- `$VNUM`: numeric portion such as `21.0.2`.
- `$PRE`: pre-release identifier, such as `ea` or `internal`.
- `$BUILD`: build number, such as `13`.
- `$OPT`: additional identifying information such as `LTS` or a vendor tag.

**Watch out for `-`:** in `25-ea`, `ea` is **pre-release**. In `25+-ea`, `ea` belongs to **optional metadata**. Parsing follows the grammar rules and cannot be classified simply by searching for any hyphen.

The `LTS` label in `21.0.2+13-LTS` is metadata, not independent proof that the runtime receives security support until a specific date. Product lifecycle policies belong to the distributor and support agreements.

## 3. Core `Runtime.Version` API

This class lives in `java.lang.Runtime`, so no extra import or Maven/Gradle dependency is required.

| API | Return Type | How to Understand It |
| --- | --- | --- |
| `Runtime.version()` | `Runtime.Version` | **Static** method on `Runtime`; info for the running runtime. |
| `Runtime.Version.parse(String)` | `Runtime.Version` | Parses a string under Java version syntax; throws an exception if invalid. |
| `v.feature()` | `int` | Feature release counter, e.g. `21`. |
| `v.interim()` | `int` | Interim component; returns `0` if absent. |
| `v.update()` | `int` | Update component; returns `0` if absent. |
| `v.patch()` | `int` | Patch component; returns `0` if absent. |
| `v.version()` | `List<Integer>` | Unmodifiable list of the numeric components in `$VNUM`. |
| `v.pre()` | `Optional<String>` | Pre-release tag, may be absent. |
| `v.build()` | `Optional<Integer>` | Build number, may be absent. |
| `v.optional()` | `Optional<String>` | Additional optional metadata, may be absent. |
| `v.compareTo(other)` | `int` | Compares across **all** ordered version components. |
| `v.compareToIgnoreOptional(other)` | `int` | Compares while **ignoring only `$OPT`**. |
| `v.equals(other)` | `boolean` | Checks full version value equality. |
| `v.equalsIgnoreOptional(other)` | `boolean` | Checks equality ignoring `$OPT`. |
| `v.toString()` | `String` | Returns the string representation of the version. |

The `feature/interim/update/patch` methods carry **`@since 10`**. In a Java 9 topic lesson, understanding this evolution is essential: the `Runtime.Version` API arrived in Java 9, while those accessors are the **recommended approach for Java 10 onward**. That is why the examples target Java 17+ instead of teaching the first-generation getters.

**Distinguish similar-looking names:**

```java
Runtime.Version current = Runtime.version();  // Current runtime version.
java.util.List<Integer> numbers = current.version(); // List of numeric parts.
```

`Runtime.version()` is a `static` method on `Runtime`; `current.version()` is an **instance** method on `Runtime.Version`.

### `Optional` Should Not Be Replaced with Fake Defaults

If `pre()` or `optional()` is absent, use `.isPresent()`, `.orElse(...)`, or handle the `Optional` explicitly. For `build()`, an absent build **does not mean** the actual build is `0`. `orElse(-1)` in the demo is solely for readable output; in policy logic, distinguish absence from an explicit number.

## 4. Standalone Java Example: Parsing, Reading Fields, and Comparing

Create `VersionDemo.java`:

```java
public class VersionDemo {
    public static void main(String[] args) {
        Runtime.Version v = Runtime.Version.parse("21.0.2+13-LTS");
        Runtime.Version other = Runtime.Version.parse("21.0.2+13-vendor");
        Runtime.Version ea = Runtime.Version.parse("25-ea");
        Runtime.Version final25 = Runtime.Version.parse("25");

        System.out.println("Numbers: " + v.version());
        System.out.println("Feature: " + v.feature());
        System.out.println("Interim: " + v.interim());
        System.out.println("Update: " + v.update());
        System.out.println("Patch: " + v.patch());
        System.out.println("Pre: " + v.pre().orElse("none"));
        System.out.println("Build: " + v.build().orElse(-1));
        System.out.println("Optional: " + v.optional().orElse("none"));
        System.out.println("Ignore optional equality: "
                + v.equalsIgnoreOptional(other));
        System.out.println("Strict equality: " + v.equals(other));
        System.out.println("Ignore optional order: "
                + v.compareToIgnoreOptional(other));
        System.out.println("Final after EA: "
                + (final25.compareTo(ea) > 0));

        try {
            Runtime.Version.parse("21.0.0");
            System.out.println("Bad input accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println("Trailing-zero rejected");
        }

        Runtime.Version current = Runtime.version();
        System.out.println("Runtime feature >= 17: "
                + (current.feature() >= 17));
        System.out.println("Minimum 21 reached: "
                + (current.compareToIgnoreOptional(
                        Runtime.Version.parse("21")) >= 0));
    }
}
```

Compile and run from the directory containing the file using JDK 17 or newer:

```bash
javac --release 17 VersionDemo.java
java VersionDemo
```

**Observed output on OpenJDK 24**:

```text
Numbers: [21, 0, 2]
Feature: 21
Interim: 0
Update: 2
Patch: 0
Pre: none
Build: 13
Optional: LTS
Ignore optional equality: true
Strict equality: false
Ignore optional order: 0
Final after EA: true
Trailing-zero rejected
Runtime feature >= 17: true
Minimum 21 reached: true
```

The last two lines **depend on the actual runtime executing the code**. For instance, `Minimum 21 reached` is `false` on Java 17 or Java 20, and `true` on Java 21 or newer with matching version comparisons. The earlier lines use fixed version strings and therefore produce deterministic output.

**What you just verified:**

1. `parse("21.0.2+13-LTS")` creates a valid version object; **the machine does not need JDK 21 installed** to parse it.
2. `version()` is `[21, 0, 2]`, while `patch()` is `0` because the trailing patch component was omitted.
3. `pre()` is absent, `build()` has `13`, and `optional()` is the string `LTS`.
4. `equalsIgnoreOptional(other)` is `true` because the two versions differ only in trailing optional metadata: `LTS` vs. `vendor`. `equals(other)` is `false` because it compares everything.
5. `compareToIgnoreOptional(...)` returns `0` even though the two optional parts differ.
6. The final release `25` orders after the pre-release `25-ea`.
7. `"21.0.0"` is rejected: having dots alone does not make a version string valid.
8. `Runtime.version()` reads **the executing runtime**, not the parsed value `v`.

## 5. Version Comparison Rules

`Runtime.Version` implements `Comparable<Runtime.Version>`; do **not** use `String.compareTo()` to compare Java versions. Components are compared in order:

1. **Version number**: numeric parts are compared position-by-position as integers rather than characters. Thus `21` is greater than `9`.
2. **Pre-release**: for identical version numbers, a version with a `pre` label orders **before** one without `pre` (final release).
3. **Build number**: when version numbers and pre-release match, build numbers are compared numerically; a version without a build orders before one with a build.
4. **Optional metadata**: `compareTo` also compares the optional component; `compareToIgnoreOptional` ignores it.

Examples:

| Comparison | Result | Reason |
| --- | --- | --- |
| `Runtime.Version.parse("9")` vs. `"21"` | `< 0` | Compares integers `9` and `21`, not characters. |
| `"21.0.1"` vs. `"21.0.2"` | `< 0` | Update `1` is less than `2`. |
| `"25-ea"` vs. `"25"` | `< 0` | Pre-release precedes the final release of the same number. |
| `"21.0.2"` vs. `"21.0.2+13"` | `< 0` | No-build version precedes version with a build when earlier parts match. |
| `"21.0.2+13-LTS"` vs. `"21.0.2+13-vendor"` | `compareTo` != `0` | Optional metadata differs. |
| The two versions on the row above | `compareToIgnoreOptional == 0` | Only `$OPT` (`LTS` and `vendor`) is ignored. |
| `"21.0.2"` vs. `"21.0.2.1"` | `< 0` | The right-hand side has a larger trailing patch component. |

**Key point:** `compareToIgnoreOptional` **still considers** version numbers, pre-release, and build numbers. Its name does **not** mean "ignore all suffixes." If your policy only checks the **feature release** (e.g., Java 17+), compare `feature()`; if you need a minimum update release, use a parsed `Runtime.Version` and decide explicitly whether builds matter.

### Aligning Comparison and Equality Checks

- Pair `compareTo()` with `equals()` when all fields, including vendor optional metadata, are significant.
- Pair `compareToIgnoreOptional()` with `equalsIgnoreOptional()` if you have decided `$OPT` does not matter to your policy.
- Do not store `Runtime.Version` in a `HashSet` assuming `equalsIgnoreOptional()` semantics: standard collections use `equals()` and `hashCode()`, which compare **everything**. If you need different grouping rules, build a canonical key or comparator matching the data structure.
- Never use `==` to compare two `Runtime.Version` objects; the class has **value-based**, not identity-based, semantics.

## 6. When Is `feature()` Enough, and When Are Update/Build Needed?

**Scenario A — minimum Java 17 to run an application:**

```java
Runtime.Version running = Runtime.version();
if (running.feature() < 17) {
    throw new IllegalStateException(
            "Application needs Java 17 or newer");
}
```

This is an **illustrative snippet** inside a method. It is useful when you only need to check the Java **feature line** and the application is genuinely built to run on those releases. This check does not by itself verify security patches or distribution support status.

**Scenario B — requiring a minimum update release:**

```java
Runtime.Version current = Runtime.version();
Runtime.Version minimum = Runtime.Version.parse("21.0.2");

if (current.compareToIgnoreOptional(minimum) < 0) {
    throw new IllegalStateException("Runtime update is too old");
}
```

This illustrative snippet runs inside a method. The logic treats `21.0.2+BUILD` versions as not lower than `21.0.2`, because build is compared **after** the numeric parts. However, by version ordering it also accepts feature releases newer than 21: that may be right for a *minimum version*, yet unsuitable if you need to pin **one specific Java family**.

If the policy is **requires Java 21 with update >= 2**, check `feature()` **and** `update()` explicitly:

```java
Runtime.Version v = Runtime.version();
boolean isRequestedFamily = v.feature() == 21;
boolean updateEnough = v.update() >= 2;
boolean accepted = isRequestedFamily && updateEnough && v.pre().isEmpty();
```

This snippet intentionally restricts to feature 21 and excludes pre-releases; **it does not by itself guarantee** a specific vendor build has patched all CVEs. Security policies must reference runtime vendor advisories, release dates, configuration, and patch systems.

**Scenario C — runtime-conditional behavior:**

```java
Runtime.Version v = Runtime.version();
if (v.feature() >= 21) {
    System.out.println("Runtime is in the Java 21+ family");
}
```

This can adjust logging or select a code path already validly compiled for the runtime. However, if the program **directly references** a Java 21-only API or syntax in source compiled with `javac --release 17`, errors occur **at compile time** before the condition ever runs. A runtime check cannot conjure new APIs onto an older JDK.

## 7. Relating `Runtime.version()`, `java --version`, and `System.getProperty`

In practice, Java versions appear in several places:

```bash
java --version
javac --version
```

And in Java code:

```java
Runtime.Version current = Runtime.version();
String javaVersion = System.getProperty("java.version");
String vendor = System.getProperty("java.vendor");
String javaHome = System.getProperty("java.home");
```

| Source | What Does It Describe? | When to Use? |
| --- | --- | --- |
| `Runtime.version()` | Version object **of the running runtime**. | Structured comparisons, minimum-version checks. |
| `System.getProperty("java.version")` | Java runtime version string. | Logging/diagnostics or compatibility with legacy code. |
| `System.getProperty("java.version.date")` | Release date string (if present, per JDK contract). | Diagnostics/supporting policy; does not replace real update checks. |
| `System.getProperty("java.vendor")` | Java runtime distributor. | Tracking deployment environments. |
| `System.getProperty("java.vendor.version")` | Vendor-specific version string, may be absent. | Vendor-specific diagnostics. |
| `java --version` | Version of the `java` executable invoked in the terminal. | Checking the shell's PATH/installation. |
| `javac --version` | Version of the compiler invoked in the terminal. | Checking the build toolchain. |

In environments with multiple JDKs/JREs, `java --version` in the terminal may **differ** from the runtime actually used by your IDE, service wrapper, build system, or container. When diagnosing production bugs, log `Runtime.version()`, `java.vendor`, and `java.home` from **within the application process itself**, avoiding assumptions based on another machine.

**Important distinction:** `Runtime.Version.parse("25")` only constructs valid Java 25 version data; it does not upgrade the JVM and does not prove code can call Java 25 APIs while running on Java 17.

## 8. Handling Parse Errors and Invalid Input

`Runtime.Version.parse(String)` **validates syntax**; it does not look for an installed Java runtime on the machine. A syntactically valid string might represent an unreleased version or an example label; parsing successfully does not prove it actually exists.

Cases to consider:

| Input / Issue | Behavior / Note |
| --- | --- |
| `parse("21")` | Valid. |
| `parse("21.0.2+13-LTS")` | Valid. |
| `parse("21.0.0")` | Invalid due to trailing zero in `$VNUM`. |
| `parse("21.01")` | Invalid due to leading zero in a numeric component. |
| `parse("version 21")` | Invalid because it contains a prefix outside the grammar. |
| `parse(null)` | Throws `NullPointerException`. |
| A component too large for `Integer` | Can throw `NumberFormatException`. |
| Arbitrary string like `"v1.2.3"` from another system | Does not conform to the Java runtime version format by default. |

Defensive code when accepting version strings from configuration:

```java
static Runtime.Version parseConfiguredVersion(String text) {
    try {
        return Runtime.Version.parse(text);
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
                "Invalid Java version configuration: " + text, ex);
    }
}
```

This is a **standalone method to place inside a Java class**; call it from a valid configuration handler. `NumberFormatException` is a subtype of `IllegalArgumentException`, so this catch block also handles oversized integer components. A `null` input must be handled separately if input can be null.

**Do not sanitize input by arbitrarily stripping everything after `-` or `+` before parsing:** doing so can turn a pre-release into a stable release, drop build numbers, or misread meaning. If you receive verbose `java --version` output, use the **structured API inside the Java process**; if you must parse external logs, explicitly define the format and origin.

## 9. Java Versions and Compatibility Across Compilation and Deployment

Newcomers often fall into the trap of "newer runtime means it definitely runs" or "having `Runtime.version()` lets me use every modern API." Separate at least four layers:

1. **Source language level:** what syntax the `.java` file uses; `--release` constrains the language level and platform APIs the compiler allows.
2. **Class-file version:** compiled bytecode requires a minimum JVM able to load it. If the runtime is too old, `UnsupportedClassVersionError` occurs.
3. **API availability:** a method/class may only appear in a newer JDK; even if bytecode loads, calling a nonexistent API can throw `NoSuchMethodError`/`NoClassDefFoundError` depending on compilation and deployment.
4. **Runtime behavior and dependencies:** libraries/JNI/drivers/agents, native OS, module access, preview features, and platform changes can all affect execution. `feature() >= 17` does not replace integration tests.

**Recommended practice:** If targeting Java 17+, compile with:

```bash
javac --release 17 VersionDemo.java
```

Then actually run tests on the supported JDKs, including at least the baseline and other target lines. `--release` prevents Java 17 sources from referencing platform APIs added only in newer Java releases, while `Runtime.version()` lets the application observe the running runtime.

For libraries targeting multiple Java feature releases, you can use multi-release JARs or branch implementations when genuinely needed, yet `Runtime.version()` is only a **selection signal**. Do not rely on an `if` condition to let a class containing incompatible bytecode/APIs load on an older JVM.

## 10. Common Misconceptions

| Misconception | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| "`Runtime.version()` returns a `String`." | It returns `Runtime.Version`. | Call structured accessors, or `toString()` when logging. |
| "`Runtime.Version.parse("21")` requires JDK 21 installed." | Parsing processes data; it does not launch another JVM. | Use `parse` for version literals; use `Runtime.version()` for the running JVM. |
| "Java 9 had `feature()`." | That accessor was added in Java 10. | Teach current APIs and set a Java 17+ baseline. |
| "`major()/minor()/security()` are the modern choice." | Those three methods have been deprecated since Java 10. | Use `feature()/interim()/update()/patch()`. |
| "You can use `String.compareTo()` for `"9"` and `"21"`." | Lexicographical order differs from numeric order. | Use `Version.compareTo(...)`. |
| "`version()` always returns exactly 4 numbers." | Trailing zero parts are omitted; extension parts may exist. | Use named accessors or handle lists of varying length. |
| "`compareToIgnoreOptional()` ignores build and pre-release too." | It only ignores `$OPT`. | Choose the comparison level matching your policy. |
| "`LTS` in `optional()` guarantees the vendor still provides support." | Metadata does not replace support lifecycles/announcements. | Verify support policies with the vendor. |
| "`pre().isEmpty()` means the version is secure." | Lacking a pre-release tag does not prove security patches are present. | Track specific updates and advisories. |
| "Use `==` to compare versions." | `Runtime.Version` is value-based. | Use `equals()` or `compareTo()`. |
| "`java --version` in the shell is the service's runtime." | PATH, IDE, or container may use a different Java installation. | Log `Runtime.version()` inside the service. |
| "`Runtime.version()` enables new APIs on old JVMs." | Checking version does not change compilation or class loading. | Compile, package, and test against your baseline and target JDKs. |

## 11. Exercises and Knowledge Check

1. Parse `"17.0.12+7"` and state `feature`, `interim`, `update`, `patch`, `build`, and `pre`. Why does `version()` contain only three numbers?
2. Compare `"21-ea"` and `"21"` with `compareTo`. Why can code that checks only `feature() == 21` accept pre-releases?
3. Do `"21.0.2+13-LTS"` and `"21.0.2+13-vendor"` differ according to `equals()`? What about `equalsIgnoreOptional()`?
4. Why is `"21.0.0"` invalid as a version string, yet `Runtime.Version.parse("21").update()` still returns `0`?
5. A library requires Java 17+ and compiles with `javac --release 17`. Besides comparing `feature()`, what else must be checked when packaging and deploying?
6. When production logs `Runtime.version() == 21.0.2+13` while the shell reports `java --version` as JDK 25, what should you investigate first?
7. For a policy that compares only "numeric version" and ignores vendor suffixes, can you immediately use `compareToIgnoreOptional()`? Think through how the method still treats pre-release and build numbers.

**Answer guide:** (1) `17,0,12,0,7` and `pre` absent, because the trailing zero patch number is omitted; (2) EA precedes GA for the same feature, so check `pre()` when policy requires GA; (3) `equals` differs, `equalsIgnoreOptional` is equal; (4) the grammar forbids trailing zeros even though accessors default omitted fields to zero; (5) API/classfile/runtime/dependencies; (6) the service's toolchain and PATH differ from the shell; (7) it ignores only optional vendor metadata, not build or pre-release.

## 12. Authoritative, Applicable Documentation

- [Oracle Java SE 26 — `java.lang.Runtime`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html) — `Runtime.version()` returning `Runtime.Version`.
- [Oracle Java SE 26 — `Runtime.Version`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html) — grammar, accessors, parsing, comparison, and value-based semantics.
- [Oracle Java SE 27 — Version-String Format](https://docs.oracle.com/en/java/javase/27/install/version-string-format.html) — current `$FEATURE.$INTERIM.$UPDATE.$PATCH` scheme.
- [Oracle Java SE 27 — Migrating from JDK 8](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — history of version-scheme changes from JDK 9 to JDK 10+.
- [OpenJDK JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322) — rationale for transitioning to `feature/interim/update/patch`.
- [Oracle Java SE 17 — `Runtime.Version`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.Version.html) — baseline API sufficient to run the examples.

**Key takeaway:** To read the running Java version, use `Runtime.version()`; to handle another version, use `Runtime.Version.parse(...)`. When comparing, decide whether you care about **feature**, **update**, **pre-release**, **build**, or **optional metadata**, and pick the matching API. There is no need to write a manual version-string parser or rely on deprecated getters.
