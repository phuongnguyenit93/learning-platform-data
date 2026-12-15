# Replacing Manual String Splitting with the `Runtime.Version` Contract (Java 10+)

## 1. Problem: Why Is `split(".")` or Grabbing the First Number Error-Prone?

When writing programs that need to check the running Java version, many developers manipulate the string directly:

```java
String version = System.getProperty("java.version");
// Do not rely on the assumption that the format is always "major.minor.patch".
String first = version.split("\\.")[0];
int number = Integer.parseInt(first);
```

This is an illustrative snippet inside a method. It is **not the recommended way** to obtain a modern Java version. With strings such as:

```text
17
17.0.10
17.0.10+7-LTS
21-ea+5
```

manual string splitting must handle `.`, `-`, `+`, pre-release labels, build numbers, and vendor optional parts on its own. It also easily confuses **text comparison** with **version comparison**: lexically, `"17.0.10"` is smaller than `"17.0.9"` when compared left-to-right, whereas numerically **update 10 is greater than update 9**.

Java provides an official object to solve this problem:

- `Runtime.version()`: retrieves version information of the **JVM actually running the program**.
- `Runtime.Version.parse(String)`: parses **a valid Java SE-conforming version string** into a structured object.
- Accessors `feature()`, `interim()`, `update()`, `patch()`, `pre()`, `build()`, and `optional()`.
- `compareTo` and `compareToIgnoreOptional` to compare by version ordering instead of alphabetical string ordering.

`Runtime.Version` is a class introduced in Java 9; the accessors `feature()`, `interim()`, `update()`, and `patch()` were added in **Java 10** to reflect the time-based release model. These APIs **remain applicable in modern Java**.

**Core message:** if you need the **feature version number** of the running Java, use `Runtime.version().feature()`; if you need to read **a standard-syntax Java version string**, use `Runtime.Version.parse(...)`. Do not split strings yourself only to reconstruct components the API already provides.

## 2. Distinguishing Two Sources: Real Runtime vs. Version String to Parse

### 2.1. Which JVM Version Is Running?

```java
Runtime.Version actual = Runtime.version();
int javaFeature = actual.feature();

System.out.println("Feature version: " + javaFeature);
```

This is a snippet inside a method. `Runtime.version()` returns version information of the **Java Runtime Environment executing the code**. On a machine running JDK 17, `feature()` is typically `17`; on a machine running JDK 21, it is `21`.

**Do not hardcode the output of `Runtime.version()` in multi-environment test documentation.** The result depends on the actual runtime selected by the `java` command. An application compiled on JDK 24 with `--release 17` yet run on JVM 21 will observe `feature() == 21`, not `17`.

### 2.2. Inspecting a Declared Version String?

```java
Runtime.Version declared =
        Runtime.Version.parse("17.0.10+7-LTS");

System.out.println(declared.feature()); // 17
System.out.println(declared.update());  // 10
```

This is an **object parsed from a string supplied by the application**, not a description of the currently running JVM. `Runtime.Version.parse` does not change the runtime, does not check whether that JDK is installed on the machine, and does not load any library.

Do not use `Runtime.version()` to verify the version of a **JAR dependency**: it only describes the JVM. Conversely, `parse("21")` does not mean the program is currently running Java 21.

## 3. Modern Java SE Version Contract

According to the `Runtime.Version` documentation, the first numeric components have the conceptual form:

```text
$FEATURE.$INTERIM.$UPDATE.$PATCH
```

| Component | Method | Meaning in Modern Model |
| --- | --- | --- |
| `FEATURE` | `feature()` | Feature release counter, e.g., `17`, `21` |
| `INTERIM` | `interim()` | Compatible interim release counter; typically `0` in the current release model |
| `UPDATE` | `update()` | Compatible update counter, potentially containing bug/security fixes |
| `PATCH` | `patch()` | Emergency patch counter when needed |
| Fifth numeric component onward | `version()` | May be used by implementors for custom patch info |

Example:

```java
Runtime.Version v = Runtime.Version.parse("17.0.10");

System.out.println(v.feature()); // 17
System.out.println(v.interim()); // 0
System.out.println(v.update());  // 10
System.out.println(v.patch());   // 0
```

**Important rule:** trailing numeric components equal to `0` **must not be written needlessly** in a valid version string. Thus:

- `17`: valid.
- `17.0.10`: valid; `interim() = 0`, `update() = 10`, `patch() = 0`.
- `17.0.10.1`: valid; `patch() = 1`.
- `17.0.0`: **invalid**, because it contains redundant trailing zeros.
- `17.0.010`: **invalid**, because `010` has a leading zero.

When an accessor's component is missing, `interim()`, `update()`, and `patch()` **return `0`**; you do not need to check list length and pad missing elements yourself.

This is the Java SE release model since Java 10, **not a general SemVer rule for all software**. Do not use it to parse arbitrary Maven library or application version strings.

## 4. Version Strings Can Have Pre-Release, Build, and Optional Information

A Java version string may include these parts:

```text
17.0.10+7-LTS
|  |  | |  |
|  |  | |  +-- optional build information: LTS
|  |  | +----- build number: 7
|  +--+------- version number components
+-------------- feature: 17

21-ea+5
|  |  |
|  |  +-- build: 5
|  +----- pre-release: ea
+-------- feature: 21
```

The Javadoc lists the syntax families `$VNUM(-$PRE)?+$BUILD(-$OPT)?`, `$VNUM-$PRE(-$OPT)?`, and `$VNUM(+- $OPT)` with appropriate adjacent separators (the last pattern is literally written `$VNUM+-$OPT` without spaces). The additional components:

- **`pre()`:** `Optional<String>`, containing a pre-release label such as `ea`; may be absent.
- **`build()`:** `Optional<Integer>`, containing the build number; may be absent.
- **`optional()`:** `Optional<String>`, containing extra build description; may be absent.

Example:

```java
var v = Runtime.Version.parse("17.0.10+7-LTS");

System.out.println(v.version());               // [17, 0, 10]
System.out.println(v.pre().orElse("none"));    // none
System.out.println(v.build().orElse(-1));      // 7
System.out.println(v.optional().orElse("none")); // LTS
```

**Do not automatically interpret `LTS` in `optional()` as proof that the runtime is maintained, supported, or patched against all vulnerabilities by a vendor.** It is merely extra identifying text in the string. Actual support/security policy must be verified with the vendor, distribution channel, and update schedule.

Similarly, build `7` is not the `UPDATE` number and is not the "seventh security patch." Use the proper accessor for each.

## 5. Methods to Use and Return Data Types

| Current Method | Return Type | When to Use |
| --- | --- | --- |
| `Runtime.version()` | `Runtime.Version` | Get the running JVM version |
| `Runtime.Version.parse(String)` | `Runtime.Version` | Read a valid Java SE version string |
| `feature()` | `int` | Check the major Java feature release |
| `interim()` | `int` | Read the interim component, or 0 if absent |
| `update()` | `int` | Read the update counter, or 0 if absent |
| `patch()` | `int` | Read the patch counter, or 0 if absent |
| `version()` | unmodifiable `List<Integer>` | Read the entire numeric component sequence |
| `pre()` | `Optional<String>` | Inspect pre-release label, e.g., `ea` |
| `build()` | `Optional<Integer>` | Inspect build number |
| `optional()` | `Optional<String>` | Inspect additional build identification |
| `compareTo(Version)` | `int` | Compare using full version rules |
| `compareToIgnoreOptional(Version)` | `int` | Compare while ignoring `optional()` |
| `equals(Object)` | `boolean` | Compare all components distinguishing two versions |
| `equalsIgnoreOptional(Object)` | `boolean` | Compare while ignoring optional info |
| `toString()` | `String` | Get the string representation of the version |

The three older methods `major()`, `minor()`, and `security()` were **deprecated in Java 10**. In new code, **do not use** them as the standard; use `feature()`, `interim()`, and `update()`. The name `security()` is especially misleading because the third component today is an update counter, **not a security level**.

## 6. `version()` Is an Unmodifiable Numeric List

```java
Runtime.Version version =
        Runtime.Version.parse("17.0.10+7-LTS");

List<Integer> numbers = version.version();

System.out.println(numbers);      // [17, 0, 10]
System.out.println(numbers.size()); // 3
```

This snippet requires importing `java.util.List`; `Runtime` is in `java.lang`.

Points to note:

1. `version()` contains **only the numeric components actually present**; it does not append trailing `0`s just because the conceptual model has four slots.
2. The returned list is **unmodifiable**; calling `add` or `set` is invalid.
3. The list always has at least the `FEATURE` element, yet **does not promise elements at indices 2/3**.
4. Need feature/update/patch? Prefer the **named accessors**; avoid `version().get(2)` without knowing the sequence is long enough.
5. Numeric components **cannot be compared lexically as strings**: compare numerically element by element or use `compareTo` directly.

For example, `Runtime.Version.parse("21").version()` is `[21]`. Both `update()` and `patch()` return `0`, rather than reading from a non-existent index.

## 7. Why Is Lexicographical String Comparison Wrong?

String comparison in Java compares character by character, not by numbers:

```java
String a = "17.0.9";
String b = "17.0.10";

System.out.println(b.compareTo(a) > 0); // false
```

At the position after `"17.0."`, `'1'` from `"10"` comes before `'9'` from `"9"` in character order. That does not reflect the update counter's meaning.

`Runtime.Version` compares by **numeric components**, followed by pre-release, build number, and optional information:

```java
var a = Runtime.Version.parse("17.0.9");
var b = Runtime.Version.parse("17.0.10");

System.out.println(b.compareTo(a) > 0); // true
```

**Java rule to remember:** if the goal is knowing which Java version is greater under Java SE version ordering, use `compareTo` instead of `String.compareTo`, dot-splitting regexes with custom comparators, or character-by-character comparisons.

Do not compare `compareTo` results against exact values `1` or `-1`: the `Comparable` contract only guarantees **negative, 0, or positive**, not that the magnitude is 1. The safe pattern is `compareTo(...) < 0`, `== 0`, or `> 0`.

## 8. Comparison Rules of `Runtime.Version.compareTo`

According to the Javadoc, comparison proceeds through components in order of precedence:

1. **Version number**: compare numbers position by position; the version with a larger subcomponent wins.
2. **Pre-release identifier**: when version numbers match, a version with a pre-release is **less than** one without a pre-release.
3. **Build number**: when earlier components match, a version **without** a build number is less than one with a build; two build numbers compare numerically.
4. **Optional build information**: after remaining components, compare lexically; a version **with** optional information is considered greater than one without.

Example:

```java
var ea = Runtime.Version.parse("21-ea+5");
var released = Runtime.Version.parse("21+5");

System.out.println(ea.compareTo(released) < 0); // true
```

That indicates a pre-release ranks lower than a non-pre-release, **not** a promise that any particular build has stable features or is permitted in production.

Several comparisons under API rules:

```java
Runtime.Version.parse("17.0.10")
        .compareTo(Runtime.Version.parse("17.0.9")) > 0; // true

Runtime.Version.parse("17.0.10.1")
        .compareTo(Runtime.Version.parse("17.0.10")) > 0; // true

Runtime.Version.parse("17+7")
        .compareTo(Runtime.Version.parse("17")) > 0; // true
```

These are illustrative expressions inside a method. They show that **numbers in a version are not like characters in a string**; build also has a position in ordering when using `compareTo`.

**However, for a policy asking "does the runtime have Java 17 features?", you do not necessarily want to compare build/optional.** When only Java 17 APIs are required, checking `feature() >= 17` is usually better than picking an arbitrary build string and running a full comparison.

## 9. `compareToIgnoreOptional` and `equalsIgnoreOptional`

Some version strings differ in optional build information:

```java
var lts = Runtime.Version.parse("17.0.10+7-LTS");
var vendor = Runtime.Version.parse("17.0.10+7-vendor");
```

For them:

```java
System.out.println(lts.equals(vendor)); // false

System.out.println(
        lts.equalsIgnoreOptional(vendor)); // true

System.out.println(
        lts.compareToIgnoreOptional(vendor)); // 0
```

These are not two Java runtimes verified equivalent in every property; these calls **only compare versions under API-defined criteria**.

Pick a **consistent** method pair:

- If `optional()` matters to the problem, use `compareTo` and `equals`.
- If you only want to ignore optional build identity, use `compareToIgnoreOptional` and `equalsIgnoreOptional`.
- **`compareToIgnoreOptional` still evaluates version number, pre-release, and build number**. It does not mean "compare feature only" or "drop everything after the first number."

**Collection note:** `equalsIgnoreOptional` **does not replace** the class's `Object.equals` method. `HashSet` and `HashMap` still use `equals/hashCode` by default and do not merge two versions merely because `equalsIgnoreOptional` returns `true`. If business logic needs to group versions by a subset of fields, design a separate normalized key; do not assume HashMap will use a comparator or equals-ignore-optional.

Similarly, when sorting or keying in a `TreeSet` with an ignore-optional Comparator, two versions may be treated as duplicates under the comparator even though `equals` returns `false`. Only use this when it is an **intentionally accepted policy**.

## 10. Minimum JVM Policy: Prefer `Runtime.version().feature()`

An API or library may require Java 17 or later. If the requirement is genuinely the **feature level**, the direct check is:

```java
static void requireJava17() {
    int feature = Runtime.version().feature();
    if (feature < 17) {
        throw new IllegalStateException(
                "Application requires Java 17 or later");
    }
}
```

This is a method inside a Java class.

Advantages:

- No need to fetch `System.getProperty("java.version")` and split strings manually.
- Does not confuse update/build with feature.
- Clear semantics, easy to unit test when the policy is extracted into a function taking `Runtime.Version`.
- Independent of version-string character ordering.

A flexible testable version:

```java
static boolean supportsMinimumFeature(
        Runtime.Version running, int minimum) {
    Objects.requireNonNull(running, "running");
    return running.feature() >= minimum;
}
```

Requires `import java.util.Objects;`; code resides inside a class.

**Important limitation:** the feature number only answers which feature release the runtime is on. It does **not** automatically guarantee the program used the right class-file target, has every required module, dependency, native library, or JVM flag. To ensure real runtime compatibility, you must also configure `javac --release`, verify dependencies, and test on target JVMs.

If you want to check a **minimum update on a specific Java line**, define a clear policy over feature, update, and patch; do not compare `update()` alone across Java 17 and Java 21 without checking feature.

## 11. Checking Pre-Release Before Policy Decisions

A Java string like `21-ea+5` carries pre-release info:

```java
Runtime.Version candidate =
        Runtime.Version.parse("21-ea+5");

boolean earlyAccess = candidate.pre().isPresent();
// true
```

An application may require not running on pre-releases if the product does not support them, by checking `pre().isEmpty()`. That is an **application policy**, not a rule forcing all Java programs to ban early access.

Illustrative example:

```java
static boolean acceptableForProduction(
        Runtime.Version version, int minFeature) {
    return version.feature() >= minFeature
            && version.pre().isEmpty();
}
```

Note that the condition above **does not check** whether the JDK is actually security-patched, vendor-supported, has all modules, or has an appropriate license/distribution. It only checks **minimum feature number and absence of a pre-release label**. Do not name a function `isSecure` when it lacks enough data to draw that conclusion.

When vendor or maintenance schedule control is needed, use deployment/distributor metadata and trusted update feeds outside `Runtime.Version`.

## 12. Malformed Inputs and Error-Handling Policies

`Runtime.Version.parse` requires a **valid Java version string under the API's rules**. If input is invalid, it does not try to guess intent the way a custom parser might.

Cases to distinguish:

| Input | Typical Behavior | Reason |
| --- | --- | --- |
| `"17"` | Valid | Feature only |
| `"17.0.10"` | Valid | Has interim and update |
| `"17.0.10+7-LTS"` | Valid | Has build and optional info |
| `"21-ea+5"` | Valid | Has pre-release and build |
| `"17.0.0"` | `IllegalArgumentException` | Redundant trailing `0` components |
| `"17.0.010"` | `IllegalArgumentException` | Number has leading zero |
| `"17-ea+"` | `IllegalArgumentException` | Has `+` without build |
| `"1.8.0_202"` | `IllegalArgumentException` | Outside current Java SE version-string syntax |
| `null` | `NullPointerException` | No string to parse |
| Numeric part exceeding `int` range | May throw `NumberFormatException` | Number not representable by Integer |

`NumberFormatException` is a subclass of `IllegalArgumentException`; when granular error classification is needed, catch the specific type first and the general one afterward. When you only want to report "invalid Java version string," catching `IllegalArgumentException` covers unparseable strings, while validating null at the boundary.

Example of a controlled parse method:

```java
static Runtime.Version parseConfiguredJavaVersion(String raw) {
    Objects.requireNonNull(raw, "javaVersion");
    if (raw.isBlank()) {
        throw new IllegalArgumentException(
                "javaVersion must not be blank");
    }
    try {
        return Runtime.Version.parse(raw);
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
                "Invalid Java version string", ex);
    }
}
```

This method requires `java.util.Objects`. It **does not automatically strip whitespace**, fix version numbers, or silently discard suffixes. If business rules allow trimming whitespace, make that **an explicit normalization step** and document the contract; for strict configuration input, immediate rejection may be preferable.

**Do not "fall back" to a small version like `8` or `17` on parse errors** and let runtime-dependent features keep running. That hides bad input and can push the system down an unsafe configuration path.

## 13. Do Not Try to Parse Raw `java -version` Stdout

The console command:

```bash
java --version
```

can print multiple lines including version, VM type, vendor, build string, and other descriptions. **That entire stdout block** is not a `$VSTR` under the `Runtime.Version.parse` contract.

Even `java.version` or `java.runtime.version` properties may have vendor- and release-dependent extra formatting. When code is running inside the JVM and only needs the **current runtime**, call directly:

```java
Runtime.Version running = Runtime.version();
```

If an **external tool outside Java** must read another JDK's version, use a structured data source or an extraction step adhering to that tool's contract. Only after obtaining a **valid Java version string** should you call `Runtime.Version.parse`. Do not treat `parse` as a universal parser for arbitrary log lines, Docker tags, banners, or package filenames.

**Examples distinguishing them:**

```text
17.0.10+7-LTS            <-- parseable Java version string
openjdk 17.0.10 2024...  <-- banner line, not a version string
jdk-17.0.10+7.zip        <-- filename, not a version string
```

Do not slice the "first three numbers" from a banner and guess the version. For verifying the runtime within the program itself, there is no need to parse a banner in the first place.

## 14. Java's Versioning Model Is Not General SemVer

`Runtime.Version` is designed for **Java SE Platform implementation version strings**. It is not a library for comparing every version string on the internet.

Examples of other data types that may have their own contracts:

- Maven artifact versions such as `1.2.3-SNAPSHOT`.
- Third-party Semantic Versioning such as `1.2.3-beta.1+build.45`.
- Docker image tags combining vendor, OS, architecture, and build.
- Git tag/release strings with a `v` prefix or custom labels.
- Security labels recorded in a CMDB or vendor update metadata.

Even when some strings from those ecosystems **happen to parse successfully**, their comparison order does not necessarily match the semantics of `Runtime.Version.compareTo`. Do not use an API merely because "it accepts dots and hyphens."

**Rule:** data representing a **Java SE version** → `Runtime.Version`. Version data from another system → use a parser/comparator following **that system's exact specification**.

## 15. Complete Java 17+ Program Requiring No External Libraries

Create the file `RuntimeVersionContractDemo.java`:

```java
import java.util.Objects;

public class RuntimeVersionContractDemo {

    static void require(boolean ok, String msg) {
        if (!ok) {
            throw new AssertionError(msg);
        }
    }

    static void expectInvalid(String value) {
        try {
            Runtime.Version.parse(value);
            throw new AssertionError(
                    "Accepted invalid version: " + value);
        } catch (IllegalArgumentException expected) {
            System.out.println("invalid=" + value);
        }
    }

    public static void main(String[] args) {
        var parsed = Runtime.Version.parse("17.0.10+7-LTS");

        System.out.println("full=" + parsed);
        System.out.println("numbers=" + parsed.version());
        System.out.println("feature=" + parsed.feature());
        System.out.println("interim=" + parsed.interim());
        System.out.println("update=" + parsed.update());
        System.out.println("patch=" + parsed.patch());
        System.out.println("pre="
                + parsed.pre().orElse("none"));
        System.out.println("build="
                + parsed.build().orElse(-1));
        System.out.println("optional="
                + parsed.optional().orElse("none"));

        require(parsed.feature() == 17
                && parsed.interim() == 0
                && parsed.update() == 10
                && parsed.patch() == 0
                && parsed.build().orElseThrow() == 7,
                "wrong version fields");

        var ea = Runtime.Version.parse("21-ea+5");
        var ga = Runtime.Version.parse("21+5");
        System.out.println("prerelease="
                + ea.pre().orElse("none"));
        System.out.println("eaLessThanGa="
                + (ea.compareTo(ga) < 0));
        require(ea.compareTo(ga) < 0,
                "EA ordering is incorrect");

        var oldUpdate = Runtime.Version.parse("17.0.9");
        var newUpdate = Runtime.Version.parse("17.0.10");
        System.out.println("numericCompare="
                + (newUpdate.compareTo(oldUpdate) > 0));
        System.out.println("lexicalCompare="
                + ("17.0.10".compareTo("17.0.9") > 0));
        require(newUpdate.compareTo(oldUpdate) > 0,
                "numeric version comparison failed");

        var vendor = Runtime.Version.parse(
                "17.0.10+7-vendor");
        System.out.println("equal="
                + parsed.equals(vendor));
        System.out.println("equalIgnoreOptional="
                + parsed.equalsIgnoreOptional(vendor));
        System.out.println("compareIgnoreOptional="
                + parsed.compareToIgnoreOptional(vendor));

        require(!parsed.equals(vendor)
                && parsed.equalsIgnoreOptional(vendor)
                && parsed.compareToIgnoreOptional(vendor) == 0,
                "optional build comparison failed");

        expectInvalid("17.0.0");
        expectInvalid("17.0.010");
        expectInvalid("17-ea+");
        expectInvalid("1.8.0_202");

        System.out.println("runningFeaturePositive="
                + (Runtime.version().feature() > 0));
        System.out.println("tests=PASS");
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac RuntimeVersionContractDemo.java
java RuntimeVersionContractDemo
```

Output verified on JDK 24, yet **independent of the host machine's specific feature number**:

```text
full=17.0.10+7-LTS
numbers=[17, 0, 10]
feature=17
interim=0
update=10
patch=0
pre=none
build=7
optional=LTS
prerelease=ea
eaLessThanGa=true
numericCompare=true
lexicalCompare=false
equal=false
equalIgnoreOptional=true
compareIgnoreOptional=0
invalid=17.0.0
invalid=17.0.010
invalid=17-ea+
invalid=1.8.0_202
runningFeaturePositive=true
tests=PASS
```

**How to understand each output group:**

1. `full` and `numbers`: the API accurately separates numeric parts, pre-release, build, and optional; the numeric list omits trailing zeros disallowed by syntax.
2. `feature/interim/update/patch`: named accessors convey exact component meanings; missing patch returns `0`.
3. `pre=none`, `build=7`, `optional=LTS`: only `build` and `optional` are present in the example.
4. `prerelease=ea` and `eaLessThanGa=true`: comparison understands pre-release/GA order.
5. `numericCompare=true` yet `lexicalCompare=false`: illustrates why String comparison is wrong.
6. `equal=false` and `equalIgnoreOptional=true`: two versions with differing optional info require choosing a consistent comparison policy.
7. The `invalid=...` lines only print when the API **rejects** bad input properly; otherwise `AssertionError` is thrown.
8. `runningFeaturePositive=true` only checks that the current JVM feature is a valid positive number, without hardcoding `24`.
9. `tests=PASS` prints only if all assertions pass.

**Testing note:** `Runtime.Version` itself dates from Java 9, while `feature()`/`interim()`/`update()`/`patch()` accessors were introduced in Java 10. The program uses Java 17+ for a modern learning environment and current APIs, without calling deprecated version methods.

## 16. Writing Unit Tests for Version-Dependent Logic

If an application genuinely needs to branch on the available JVM, separate policy from **reading the JVM version** so tests run with stable values.

Example:

```java
import java.util.Objects;

static boolean canRunFeature(
        Runtime.Version current, int minimumFeature) {

    Objects.requireNonNull(current, "current");
    return current.feature() >= minimumFeature
            && current.pre().isEmpty();
}
```

This method is **illustrative code inside a class**. The name "canRunFeature" here merely represents a policy checking **feature + non-pre-release**, without guaranteeing dependencies are packaged or all APIs work.

Test cases in JUnit Jupiter:

```java
assertFalse(canRunFeature(
        Runtime.Version.parse("17-ea+5"), 17));

assertTrue(canRunFeature(
        Runtime.Version.parse("17.0.10+7"), 17));

assertFalse(canRunFeature(
        Runtime.Version.parse("16.0.2"), 17));

assertTrue(canRunFeature(
        Runtime.Version.parse("21.0.2"), 17));
```

Requires JUnit Jupiter and static imports `assertFalse`/`assertTrue`; these are test snippets only, not a standalone program. These tests **do not need to change the current JVM** or mutate `System.setProperty("java.version",...)`; they use intentionally constructed `Runtime.Version` fixtures.

**Do not call `Runtime.version()` directly inside every assertion**, because tests may run on different JDKs in CI. At the final integration point, call `Runtime.version()` once where policy is evaluated and pass it into the handler.

When testing optional information:

```java
var a = Runtime.Version.parse("17.0.10+7-LTS");
var b = Runtime.Version.parse("17.0.10+7-vendor");

// assertFalse(a.equals(b));
// assertTrue(a.equalsIgnoreOptional(b));
// assertEquals(0, a.compareToIgnoreOptional(b));
```

Name tests after **policy intent**, not merely method names. For example, `ignoresVendorSuffixWhenComparingBuildLevel` expresses intent better than `testCompare`.

## 17. Testing and Logging in Real Systems

### 17.1. Purposeful Runtime Logging

When the program starts, it can log:

```java
Runtime.Version javaVersion = Runtime.version();

System.out.println(
        "javaFeature=" + javaVersion.feature());
System.out.println(
        "javaRuntimeVersion=" + javaVersion);
```

The `toString()` value depends on the real JVM; output is not fixed across environments. Use it for diagnosing deployment configuration. If vendor info is also needed, read appropriate properties like `java.vendor`, yet **do not infer that vendor is a component of `feature()`**.

### 17.2. Checking Patch/Update by Policy

If a specific requirement states "allow Java 17 only from update 10 onward," you can check feature equal to 17 and update at least 10:

```java
static boolean supportsJava17Update10OrNewer(
        Runtime.Version version) {

    if (version.feature() > 17) {
        return true;
    }
    return version.feature() == 17
            && version.update() >= 10
            && version.pre().isEmpty();
}
```

This is **only an example business condition**; it does not mean every JDK 17.0.10 has patched all CVEs, or that Java 18 shares a project's support policy. You need an **approved runtime matrix and real patching channels** from the vendor.

If policy compares full versions via `compareTo`, remember build/pre/optional affect it. For example, `17.0.10` vs `17.0.10+7` are not equal in ordering, and build numbers can introduce differences an enterprise does not care about. Before choosing a comparator, clarify whether you need to **compare feature, update, patch, build, or vendor-specific metadata**.

### 17.3. Difference Between Compiler Target and Real Runtime

An application compiled with:

```bash
javac --release 17 App.java
```

can run on a Java 17 JVM or newer if all application/dependency requirements suit. `Runtime.version().feature()` reflects the **running JVM**, not the `--release` flag used to produce class files.

To inspect the class-file major version, use a tool like `javap -verbose` on the artifact; **do not use `Runtime.version()` as a substitute for checking class-file target**.

## 18. The API Has a Contract, Yet Does Not Solve Every Compatibility Condition

`Runtime.Version` excels at two jobs:

1. **Retrieving the Java runtime version in a structured way**.
2. **Parsing and comparing valid Java version strings**.

It is not a validator for all JVM capabilities. For example:

- A runtime has the right feature level, yet a third-party dependency was built for a newer feature.
- A module must be packaged or configured additionally.
- A feature requires flags, native libraries, or OS conditions.
- A pre-release build is distributed differently from stable releases.
- A JDK has a high version number yet lacks security patches for that specific distribution line.
- A class-file target mismatches the actual JVM.

Therefore:

- Use `Runtime.version()` to retrieve **JVM** info when needed.
- Use `Runtime.Version.parse` for **Java SE version strings** with verified source and format.
- Use `--release` in builds to control language + JDK API + class-file version.
- Test on the **actual target JVMs** with real dependencies and packaging.
- Rely on vendor documentation for support/security info, rather than inferring safety from `optional()`.

## 19. Value-Based Class: Compare by Value, Do Not Lock on Identity

The Javadoc describes `Runtime.Version` as a **value-based class**. This means instances representing the same value should be treated as interchangeable via `equals`.

```java
var one = Runtime.Version.parse("17.0.10");
var two = Runtime.Version.parse("17.0.10");

System.out.println(one.equals(two)); // true
```

**Do not use `one == two` to test version equality**, because object identity is not a contract to rely on.

In particular, **do not synchronize with `synchronized(versionObject)`**. The Javadoc warns that identity-sensitive operations on value-based instances can behave unpredictably. If a lock is needed in a multithreaded application, use a separate lock object or proper synchronization mechanism, never the version object as a monitor.

Because `Runtime.Version` only carries version data, code branching on versions can use immutable objects and runtime values directly without inventing mutable state to "remember" regex-split parts.

## 20. Common Mistakes and How to Handle Them

| Incorrect Understanding/Code | Problem | Recommended Practice |
| --- | --- | --- |
| `System.getProperty("java.version").split("\\.")` then grab first element | Depends on string format; build/pre-release suffixes can break parsing | `Runtime.version().feature()` |
| Comparing `"17.0.10"` and `"17.0.9"` with `String.compareTo` | Compares characters, not numbers | `Runtime.Version.parse(...).compareTo(...)` |
| Splitting `17.0.10+7-LTS` on dots then `Integer.parseInt` | Build and optional parts are not parsed properly | `feature()`/`update()`/`build()`/`optional()` |
| Calling `version().get(2)` without checking length | `"17"` has only one numeric component | `update()` returns 0 if absent |
| Confusing `build()` with `update()` | Build number differs from update counter | Use semantically appropriate accessors |
| Using `major()` or `security()` in new code | Deprecated since Java 10; names do not reflect the new model | Use `feature()`, `update()` |
| Accepting `17.0.0` as a canonical string | Version numbers cannot have trailing zeros | Use `17` or a valid string |
| Assuming `Runtime.Version.parse` accepts any `java --version` banner | Banners include words and extra descriptions | Only parse a valid Java version string |
| Parsing Maven/Gradle library versions with `Runtime.Version` | Java SE version is not general SemVer | Use ecosystem-specific tools |
| Using `equalsIgnoreOptional` as `equals` in default HashSet | HashSet uses `equals/hashCode` | Design an appropriate key/comparator per policy |
| Misreading `compareToIgnoreOptional` as "ignore all suffixes" | Only ignores **`optional()`**, still counts pre/build | State comparison scope explicitly |
| Relying on `optional()=="LTS"` to conclude all CVEs are patched | Optional is only identifying metadata | Check actual vendor/support/advisories |
| Treating `Runtime.version().feature()==17` as guarantee the whole app works | Does not verify dependencies, runtime flags, modules, bytecode | Build with `--release` + test on real JVM |
| Checking Java feature by text comparison `"9">"17"` | Lexical differs from numeric | Use `feature()` |
| Checking `compareTo` result expecting exact `1` | Comparator only promises negative/0/positive | Use `<0` / `==0` / `>0` |
| Synchronizing on a `Runtime.Version` object | Value-based class is unsuitable as monitor | Use a separate lock |

## 21. Self-Check Exercises

### Exercise 1: Accessors

```java
var version = Runtime.Version.parse("21.0.2+13");
```

**Question:** What are the values of `feature()`, `interim()`, `update()`, `patch()`, and `build()`?

**Answer:** `21`, `0`, `2`, `0`, and `Optional.of(13)`. Missing patch returns `0`; `13` after `+` is **build**, not patch/update.

### Exercise 2: "17.0.10" and "17.0.9"

```java
var a = Runtime.Version.parse("17.0.10");
var b = Runtime.Version.parse("17.0.9");
```

**Question:** Is `a.compareTo(b) > 0` or `< 0`?

**Answer:** `> 0` because comparing **numeric** components gives 10 greater than 9. Do not compare strings directly alphabetically.

### Exercise 3: Pre-Release vs. Non-Pre-Release

```java
var a = Runtime.Version.parse("21-ea+5");
var b = Runtime.Version.parse("21+5");
```

**Question:** Which is smaller?

**Answer:** `a.compareTo(b) < 0` because a version with pre-release sorts before one without pre-release given equal version numbers.

### Exercise 4: Two Different Build Identities

```java
var a = Runtime.Version.parse("17.0.10+7-LTS");
var b = Runtime.Version.parse("17.0.10+7-vendor");
```

**Question:** What are `a.equals(b)` and `a.equalsIgnoreOptional(b)`?

**Answer:** `false` and `true` respectively. `compareToIgnoreOptional` also returns `0`. Only optional differs; that does not assert both builds share the same vendor, security updates, or packaging.

### Exercise 5: Parsing Non-Conforming Input

```java
Runtime.Version.parse("17.0.0");
```

**Question:** Does the API fix the string to `17`?

**Answer:** No. Under the version-string contract, trailing zero elements are invalid; the API throws `IllegalArgumentException`. If an application wishes to normalize user data, it needs an explicit normalization step defined by the application itself, rather than attributing auto-correction behavior to `parse`.

### Exercise 6: Runtime and Target

**Question:** A program is compiled with `javac --release 17` and run on JDK 21. What is `Runtime.version().feature()`?

**Answer:** `21`, because it describes the **actual running runtime**. `--release 17` is a build-time constraint and does not change the executing JVM's version.

### Exercise 7: Another Library's Version

**Question:** Should `"1.2.3-beta.1+meta"` from a SemVer-compliant library be passed straight into `Runtime.Version.parse` for comparison?

**Answer:** No. `Runtime.Version` uses Java SE implementation version rules; another versioning system needs a parser and comparator following that system's specification.

## 22. Checklist When Replacing Manual Version String-Splitting Logic

1. **Classify source:** inspecting the real runtime or parsing a Java version string from configuration?
2. **Real runtime:** prefer `Runtime.version()`; if only the feature version is needed, use `feature()`.
3. **Configuration string:** check null/blank and call `Runtime.Version.parse`; do not guess syntax.
4. **Stop using deprecated accessors:** choose `feature()/interim()/update()/patch()`.
5. **Do not manually parse trailing digits:** use `pre()/build()/optional()` with proper `Optional` types.
6. **Pick comparison mode:** `compareTo` or `compareToIgnoreOptional` depending on whether optional build information matters.
7. **Check minimum feature:** typically use `feature() >= N`, not lexical String checks.
8. **Invalid inputs:** handle `IllegalArgumentException` and null rather than silently falling back to an arbitrary version.
9. **Testing updates 9 vs 10:** assert proper numeric ordering.
10. **Testing pre-release, build, optional info:** ensure comparator matches policy.
11. **Do not parse whole Java launcher banners:** only parse a contract-compliant string.
12. **Do not use `Runtime.Version` for other SemVer packages** unless conventions are proven compatible.
13. **Do not treat version metadata as a security certificate:** verify vendor, patches, and support from proper sources.
14. **When an application must run on older JVMs:** control `--release`, dependencies, and test on target JVMs.
15. **Use value equality, avoid identity/synchronization:** `Runtime.Version` is a value-based class.

## Conclusion

**`Runtime.Version` replaces manual Java version string slicing** with a structured contract: `feature`, `interim`, `update`, `patch`, `pre`, `build`, `optional`, and version-aware comparison rules. For the running JVM, `Runtime.version().feature()` is the direct way to retrieve the feature release; for valid Java SE version strings, `Runtime.Version.parse` handles syntax and provides semantic accessors.

Do not use `String.compareTo` or hand-rolled `split` regexes to infer update/build order, do not use deprecated accessors, and do not treat version strings as absolute proof of compatibility or security. These APIs from Java 9/10 **remain the current choice in modern Java**, aligning with learning Java 10 without relying on legacy techniques.

## Official Reference Documentation

- [Java SE 26 — `Runtime.Version`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html): version number/string syntax, `parse`, `feature/interim/update/patch`, `pre/build/optional`, `compareTo` and `compareToIgnoreOptional`, deprecated methods, value-based contract.
- [Java SE 26 — `Runtime.version()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html#version()): retrieving version info of the executing runtime.
- [OpenJDK JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322): foundation of the `FEATURE.INTERIM.UPDATE.PATCH` model from Java 10.
- [OpenJDK JEP 223 — New Version-String Scheme](https://openjdk.org/jeps/223): version-string structure and pre-release/build metadata.
- [Java SE 26 — `Optional`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html): working safely with `pre()`, `build()`, and `optional()`.
- [Java SE 26 — `Comparable`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Comparable.html): rules for negative, zero, and positive return values in comparisons.