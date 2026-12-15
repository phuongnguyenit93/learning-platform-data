# `Runtime.Version.feature()`, `interim()`, `update()`, and `patch()` in Java 10+

*Java 10 topic — `Runtime.Version`. This lesson focuses on the four methods `feature()`, `interim()`, `update()`, and `patch()`, the meaning of each component in the Java 10+ time-based versioning model, how to read the actual JVM version, version parsing/comparison, and common points of confusion. The knowledge uses APIs still valid on Java 17+ and modern JDKs.*

## 1. Why Did Java 10 Need a New Way to Read Versions?

Starting in Java 10, the Java ecosystem uses a **time-based release versioning** scheme described in **JEP 322**. The first four parts of the version number carry specific meanings:

~~~text
$FEATURE.$INTERIM.$UPDATE.$PATCH
~~~

Example:

~~~text
17.0.10.1
│  │ │  └─ PATCH = 1
│  │ └──── UPDATE = 10
│  └────── INTERIM = 0
└───────── FEATURE = 17
~~~

Java 10 added four semantically clear accessor methods on `java.lang.Runtime.Version`:

~~~java
int feature = version.feature();
int interim = version.interim();
int update  = version.update();
int patch   = version.patch();
~~~

The components are **not interchangeable**:

- `feature()`: Java feature release / release line, e.g., `17`, `21`, `25`.
- `interim()`: interim release counter, typically `0` under the six-month release cadence used.
- `update()`: update release counter on the same feature line, e.g., `10` in `17.0.10`.
- `patch()`: emergency patch counter, corresponding to the fourth element when present.

**Important:** These are four **positionally defined integers in a version number**, not a Semantic Versioning (SemVer) model of major/minor/patch. Nor do they **measure feature counts**, **measure vulnerability counts**, or by themselves indicate whether a JDK is still supported by a vendor.

## 2. Two Entry-Point APIs: `Runtime.version()` and `Runtime.Version.parse(...)`

### 2.1. Reading the Version of the Running Java Runtime

~~~java
Runtime.Version actual = Runtime.version();

System.out.println(actual.feature());
System.out.println(actual.interim());
System.out.println(actual.update());
System.out.println(actual.patch());
~~~

`Runtime.version()` returns a `Runtime.Version` object describing the **Java runtime currently executing the program**. You do not need to parse output from `java --version`.

This is especially useful when application logic needs to check the **feature level of the running JVM**.

~~~java
if (Runtime.version().feature() < 17) {
    throw new IllegalStateException("Java 17+ is required");
}
~~~

In this example, the feature check only speaks to the **release line**; it does not prove that every Java 17 class/module/preview feature is automatically available when compiler/module configurations differ.

**Do not confuse:**

- `Runtime.version()` → the **running** runtime version.
- `javac --release 17` → compiles targeting the platform API and class format specified for Java 17 (if the compiler JDK supports that option).
- `javac -version` → the **compiler** version invoked in the terminal.
- `java --version` → the **launcher/runtime** version invoked in the terminal environment.

A program compiled with `--release 17` and run on JDK 24 still has `Runtime.version().feature() == 24` in that environment. The compiler option does not make the runtime pretend to be version 17.

### 2.2. Parsing a Valid Version String

~~~java
Runtime.Version parsed = Runtime.Version.parse("17.0.10.1");

System.out.println(parsed.feature()); // 17
System.out.println(parsed.interim()); // 0
System.out.println(parsed.update());  // 10
System.out.println(parsed.patch());   // 1
~~~

`Runtime.Version.parse(String)` accepts a **Java version string conforming to this class's grammar** and creates an object for querying or comparison.

This suits configuration data, JVM logs, or Java deployment metadata that **already follow the format**, rather than serving as a general parser for arbitrary library versions such as `1.2.3-SNAPSHOT` or `v1.2.3`.

**Distinguish real data from syntax examples:** Sample strings in this lesson may be hypothetical versions to illustrate structure. `parse(...)` only validates **syntax and numeric representability**, not whether a corresponding build was ever publicly released.

## 3. Meaning of the Four Components Under JEP 322

| Component | Position | Method | Value When Absent | Meaning |
| --- | ---: | --- | ---: | --- |
| `$FEATURE` | 1 | `feature()` | Cannot be absent | Feature release counter |
| `$INTERIM` | 2 | `interim()` | `0` | Interim release counter |
| `$UPDATE` | 3 | `update()` | `0` | Update release counter |
| `$PATCH` | 4 | `patch()` | `0` | Emergency patch release counter |

All four getters return `int` — **not `OptionalInt` or `Optional<Integer>`**. When the second, third, or fourth part does not appear in a valid version string, the corresponding getter returns **0**.

### 3.1. `feature()` — Counting Feature Releases

Examples:

~~~java
Runtime.Version.parse("17").feature();      // 17
Runtime.Version.parse("21.0.4").feature();   // 21
Runtime.Version.parse("25-ea+9").feature();  // 25
~~~

`feature()` indicates the Java release line, not that there are 17/21/25 features in that JDK. Under the periodic release model, this counter increments with each feature release; an update release on the same line does **not** change the feature counter.

A common valid usage is a **feature-level gate**:

~~~java
boolean isJava17OrNewer = Runtime.version().feature() >= 17;
~~~

Do not use `String.startsWith("17")` because that is text matching, not structured component parsing.

### 3.2. `interim()` — Interim Releases

JEP 322 reserves a slot for releases falling between a feature release and an update release. It supports a model that could include **compatible** releases containing fixes/enhancements without creating a new feature release.

Hypothetical example for clarity:

~~~java
Runtime.Version v = Runtime.Version.parse("21.1.2.3");

System.out.println(v.feature()); // 21
System.out.println(v.interim()); // 1
System.out.println(v.update());  // 2
System.out.println(v.patch());   // 3
~~~

**This is a syntactically valid string, not an assertion that an official JDK 21.1.2.3 exists.** Under the standard six-month JDK release cadence, `interim()` is mostly `0`. Do not assume the method is useless, removed, or safe to omit from future data parsers just because real-world data mostly shows `0`.

### 3.3. `update()` — Update Release Counter

Example:

~~~java
Runtime.Version v = Runtime.Version.parse("17.0.10");

System.out.println(v.feature()); // 17
System.out.println(v.interim()); // 0
System.out.println(v.update());  // 10
System.out.println(v.patch());   // 0
~~~

Update releases focus on bug fixes, regressions, and security issues in the release model. However, **you should not interpret the number `10` as 10 CVE patches**, 10 months since launch, or a "safety score" comparable across branches without context.

- `17.0.10` is update counter `10` on feature line 17.
- `21.0.2` is update counter `2` on feature line 21.
- Do not use `10 > 2` to say Java 17 is "newer" than Java 21: you must compare **full version numbers** or follow the security/support criteria of each release line.

### 3.4. `patch()` — Emergency Patches

Example:

~~~java
Runtime.Version v = Runtime.Version.parse("17.0.10.1");

System.out.println(v.feature()); // 17
System.out.println(v.interim()); // 0
System.out.println(v.update());  // 10
System.out.println(v.patch());   // 1
~~~

`patch()` reads the fourth part, reserved for emergency fixes in the JEP 322 scheme.

**Distinguish `patch` from `build`:** the number after `+` is not the fourth component. For example:

~~~java
Runtime.Version v = Runtime.Version.parse("17.0.10+7");

System.out.println(v.patch());                 // 0
System.out.println(v.build().orElse(-1));      // 7
~~~

In this string, `+7` is the **build number**, not `patch=7`. Many wrong answers stem from grabbing the "last" part of a version string without knowing whether it appears before or after `+`.

## 4. Why Is `17` Valid, While `17.0.0` Is Invalid?

JEP 322 requires that **the last numeric element must not be 0**. Components with value 0 **at the end** are **omitted from the string**.

Examples:

| String | `feature()` | `interim()` | `update()` | `patch()` | Valid? |
| --- | ---: | ---: | ---: | ---: | --- |
| `17` | 17 | 0 | 0 | 0 | Yes |
| `17.0.10` | 17 | 0 | 10 | 0 | Yes |
| `17.0.10.1` | 17 | 0 | 10 | 1 | Yes |
| `21.1` | 21 | 1 | 0 | 0 | Syntactically yes |
| `21.0.0.1` | 21 | 0 | 0 | 1 | Syntactically yes |
| `17.0` | — | — | — | — | No: trailing zero |
| `17.0.0` | — | — | — | — | No: trailing zero |
| `17.0.10.0` | — | — | — | — | No: trailing zero |
| `17.00.10` | — | — | — | — | No: number has leading zero |
| `17.0.10.` | — | — | — | — | No: trailing element missing |

Zeros **in the middle** are valid when needed to position a subsequent non-zero component:

~~~java
Runtime.Version.parse("21.0.0.1"); // Valid: patch=1
Runtime.Version.parse("17.0.10");  // Valid: update=10
~~~

By contrast, `Runtime.Version.parse("17.0.0")` will throw `IllegalArgumentException`; do not append `.0` segments to the end before parsing.

**Key distinction to keep separate:** A getter returns 0 for an **absent** component, yet the grammar does not allow writing all zero-valued trailing elements into the string.

### 4.1. The `version()` Method Shows Exactly Which Elements Are Present

~~~java
var v = Runtime.Version.parse("17.0.10");

System.out.println(v.version()); // [17, 0, 10]
System.out.println(v.patch());   // 0
~~~

`version()` returns an **unmodifiable** `List<Integer>` containing the numbers **actually present** in `$VNUM`. Thus, the list `[17, 0, 10]` has **3 elements**, while `patch()` still returns 0.

Do not blindly access `v.version().get(3)`; in the example above it causes `IndexOutOfBoundsException`, whereas the `patch()` getter is safe.

### 4.2. Versions May Have a Fifth Element or Beyond

The Javadoc permits version numbers with more than four elements; the first four have standardized meanings, while subsequent elements may be used by downstream JDK implementors for their own purposes.

Therefore, do **not** write parsing logic assuming `version().size() <= 4`. However, when your logic only needs the four core JEP 322 concepts, use the four explicit getters and understand that additional metadata may require its own policy.

Do not assume a fifth element is a new kind of `patch()` by official definition.

## 5. `Runtime.Version` Existed Since Java 9, but the Four Getters Came in Java 10

Important historical note to understand the API names:

- `java.lang.Runtime.Version` dates from Java 9; it is the class for representing and comparing runtime versions.
- `feature()`, `interim()`, `update()`, and `patch()` were introduced in Java 10 to clearly express the JEP 322 model.
- The older names `major()`, `minor()`, and `security()` were marked **deprecated in Java 10** because the old terminology did not describe the new scheme well.

When writing **new** educational material or applications, use:

~~~java
version.feature();
version.interim();
version.update();
version.patch();
~~~

Avoid using in new code:

~~~java
// Deprecated historical names; shown only to recognize legacy code.
version.major();
version.minor();
version.security();
~~~

The three legacy calls still exist for compatibility, with their meanings mapped to the corresponding components; using them in a modern guide can easily mislead learners into interpreting `major/minor/security` under old semantics.

**Specifically:** `security()` does not mean "return security level" — in the Java 10 model, it is the deprecated name for the `update()` position. Never design a security check by calling a method named `security()` and comparing its value.

## 6. Version Number vs. Full Version String

A Java version string may contain three groups of information beyond `$VNUM`:

~~~text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+- $OPT)?
~~~

The last line here is written with a space for visual clarity; **the actual syntax has no space** and is `$VNUM(+-$OPT)?`. Refer to the valid examples below.

Information types:

| Part | Example | Method | Return Type |
| --- | --- | --- | --- |
| Version number | `17.0.10.1` | `version()` and four getters | `List<Integer>`, `int` |
| Pre-release | `-ea` in `21-ea+12` | `pre()` | `Optional<String>` |
| Build number | `+12` in `21-ea+12` | `build()` | `Optional<Integer>` |
| Optional build information | `-LTS` in `17.0.10+7-LTS` | `optional()` | `Optional<String>` |

Example:

~~~java
var v = Runtime.Version.parse("21-ea+12");

System.out.println(v.feature());          // 21
System.out.println(v.interim());          // 0
System.out.println(v.update());           // 0
System.out.println(v.patch());            // 0
System.out.println(v.pre().orElse("none")); // ea
System.out.println(v.build().orElse(-1));   // 12
~~~

The numeric getters do not include `ea` or `build=12`. `21-ea+12` and `21` both have `feature=21`, yet they are **not** at the same release stability level: the early-access build has `pre=ea`.

### 6.1. Stable vs. Early-Access Releases

~~~java
var ea = Runtime.Version.parse("21-ea+12");
var ga = Runtime.Version.parse("21");

System.out.println(ea.compareTo(ga) < 0); // true
~~~

`Runtime.Version.compareTo` enforces the precedence rule that **pre-release comes before a release without pre-release** when version numbers are equal. That is why checking only `feature()` is insufficient if the goal is to **verify a GA line stable enough for production**.

### 6.2. Build Number Is Not Patch Number

~~~java
var v = Runtime.Version.parse("17.0.10+7");

System.out.println(v.update()); // 10
System.out.println(v.patch());  // 0
System.out.println(v.build());  // Optional[7]
~~~

When displaying build information for operations, you may need `toString()` or `build()`. But when you only want to check feature/update/patch, use the named getters instead of splitting on dots in a string carrying a `+7` suffix.

### 6.3. Optional Information and the LTS Label

~~~java
var v = Runtime.Version.parse("17.0.10+7-LTS");

System.out.println(v.optional().orElse("none")); // LTS
~~~

`-LTS` here belongs to `$OPT`. It is **not a fifth number** in `$VNUM`. Nor does an implementor-supplied optional label **by itself guarantee** that your JVM is receiving support, has the latest CVE fixes, or holds a vendor support entitlement.

An administrative system should verify vendor, update cycle, support policy, and actual advisories rather than concluding solely from a label in the string.

## 7. Comparing Version Numbers: Do Not Use String Lexicographical Order

### 7.1. Common Mistake

~~~java
String a = "17.0.10";
String b = "17.0.2";

System.out.println(a.compareTo(b) > 0); // false
~~~

Character-based comparison sees `'1'` before `'2'` at the update position, so it does not reflect the **numerical** order of the components.

### 7.2. Use `Runtime.Version.compareTo`

~~~java
var first = Runtime.Version.parse("17.0.10");
var second = Runtime.Version.parse("17.0.2");

System.out.println(first.compareTo(second) > 0); // true
~~~

`compareTo` understands version structure, comparing numeric elements left-to-right and then checking pre-release, build number, and optional build information per contract.

Examples of numeric component ordering:

~~~text
17.0.2      < 17.0.10
17.0.10     < 17.0.10.1
17.0.10     < 17.1
17.0.10     < 21
21          < 21.0.0.1
~~~

An absent component is considered smaller than an extra component on the other side under the Javadoc rules for comparing numeric sequences. `17.0.10` is lower than `17.0.10.1` because the second has `patch=1`.

### 7.3. Pre-Release, Build, and Optional Also Participate in Comparison

`compareTo` does not only compare the four getters. When numeric versions are equal, it inspects:

1. Pre-release identifiers.
2. Build number.
3. Optional build information.

Examples:

~~~java
Version.parse("21-ea+12").compareTo(Version.parse("21")) < 0
Version.parse("17+7").compareTo(Version.parse("17")) > 0
~~~

These are expressions placed inside a class that imports `java.lang.Runtime.Version`, not a standalone Java file. The ordering is defined by the API; do not apply SemVer rules from another library and assume Java uses the same rules for every suffix.

### 7.4. `compareToIgnoreOptional` Only Ignores Optional Build Info

~~~java
var withLabel = Runtime.Version.parse("17.0.10+7-LTS");
var withoutLabel = Runtime.Version.parse("17.0.10+7");

System.out.println(withLabel.equals(withoutLabel)); // false
System.out.println(withLabel.equalsIgnoreOptional(withoutLabel)); // true
System.out.println(withLabel.compareToIgnoreOptional(withoutLabel)); // 0
~~~

`compareToIgnoreOptional` **only ignores `$OPT`** (optional build information). It does **not** automatically ignore `$BUILD` or `$PRE`, and does not turn `17.0.10` into `17.0.10.1`.

Use consistent pairs:

- `compareTo` ↔ `equals`.
- `compareToIgnoreOptional` ↔ `equalsIgnoreOptional`.

Do not replace `equals(Object)` with comparing strings after stripping suffixes by arbitrary rules; that can violate the contract when version numbers or build details differ.

## 8. Complete Java 17+ Program, Compiled and Verified

The program prints the getters for each string type, compares update/patch, pre-release, build, and optional metadata, and checks several strings violating the grammar. It uses **hypothetical** versions to demonstrate `interim/patch` ordering, without claiming every number in the examples was an actual release.

~~~java
// File: RuntimeVersionPartsDemo.java
import java.lang.Runtime.Version;
import java.util.List;

public class RuntimeVersionPartsDemo {
    static void show(String text) {
        Version version = Version.parse(text);
        System.out.printf(
                "%s -> feature=%d interim=%d update=%d patch=%d parts=%s%n",
                text,
                version.feature(),
                version.interim(),
                version.update(),
                version.patch(),
                version.version());
    }

    public static void main(String[] args) {
        for (String s : List.of(
                "17", "17.0.10", "17.0.10.1",
                "21.1.2.3", "21.0.0.1")) {
            show(s);
        }

        Version oldUpdate = Version.parse("17.0.2");
        Version newUpdate = Version.parse("17.0.10");
        System.out.println("17.0.10 newer than 17.0.2 = "
                + (newUpdate.compareTo(oldUpdate) > 0));
        System.out.println("patch newer than update = "
                + (Version.parse("17.0.10.1").compareTo(newUpdate) > 0));
        System.out.println("feature gate >= 17 = "
                + (Runtime.version().feature() >= 17));

        Version ea = Version.parse("21-ea+12");
        Version ga = Version.parse("21");
        System.out.println("early access older than GA = "
                + (ea.compareTo(ga) < 0));
        System.out.println("EA pre = " + ea.pre().orElse("none"));
        System.out.println("EA build = " + ea.build().orElse(-1));

        Version withOptional = Version.parse("17.0.10+7-LTS");
        Version withoutOptional = Version.parse("17.0.10+7");
        System.out.println("optional info = "
                + withOptional.optional().orElse("none"));
        System.out.println("full equality = "
                + withOptional.equals(withoutOptional));
        System.out.println("ignore optional equality = "
                + withOptional.equalsIgnoreOptional(withoutOptional));
        System.out.println("ignore optional comparison = "
                + withOptional.compareToIgnoreOptional(withoutOptional));

        System.out.println("number parts count = "
                + newUpdate.version().size());
        System.out.println("absent patch = " + newUpdate.patch());
        System.out.println("release17 with build is ordered later than bare = "
                + (Version.parse("17+7").compareTo(Version.parse("17")) > 0));

        for (String bad : List.of(
                "17.0.0", "17.00.1", "1.8.0_402", "17.0.10.")) {
            try {
                Version.parse(bad);
                System.out.println("invalid " + bad + " = accepted");
            } catch (IllegalArgumentException expected) {
                System.out.println("invalid " + bad + " = rejected");
            }
        }
    }
}
~~~

Save with the exact filename `RuntimeVersionPartsDemo.java` and run with Java 17+:

~~~bash
javac --release 17 RuntimeVersionPartsDemo.java
java RuntimeVersionPartsDemo
~~~

**Stdout verified on JDK 24, compiled targeting Java 17:**

~~~text
17 -> feature=17 interim=0 update=0 patch=0 parts=[17]
17.0.10 -> feature=17 interim=0 update=10 patch=0 parts=[17, 0, 10]
17.0.10.1 -> feature=17 interim=0 update=10 patch=1 parts=[17, 0, 10, 1]
21.1.2.3 -> feature=21 interim=1 update=2 patch=3 parts=[21, 1, 2, 3]
21.0.0.1 -> feature=21 interim=0 update=0 patch=1 parts=[21, 0, 0, 1]
17.0.10 newer than 17.0.2 = true
patch newer than update = true
feature gate >= 17 = true
early access older than GA = true
EA pre = ea
EA build = 12
optional info = LTS
full equality = false
ignore optional equality = true
ignore optional comparison = 0
number parts count = 3
absent patch = 0
release17 with build is ordered later than bare = true
invalid 17.0.0 = rejected
invalid 17.00.1 = rejected
invalid 1.8.0_402 = rejected
invalid 17.0.10. = rejected
~~~

### Explanation of Results by Group

**Group 1 — Four getters:** `17` only has the feature element, yet interim/update/patch are still 0. `17.0.10` has update=10, patch=0. `17.0.10.1` has patch=1. `21.1.2.3` illustrates all four elements without implying it is a real release. `21.0.0.1` is valid because patch is non-zero even though the middle of the string contains two zeros.

**Group 2 — Numeric comparison:** `compareTo` uses integers for each component, so `17.0.10 > 17.0.2`, unlike string comparison; `17.0.10.1 > 17.0.10` because patch=1. `Runtime.version().feature() >= 17` is true in a Java 17+ execution environment.

**Group 3 — Early access:** `pre=ea` and `build=12` are metadata of `21-ea+12`, while the four numeric getters still reflect feature 21 and the rest as 0. Comparing `ea` with `GA` shows that a version with pre-release precedes a version without pre-release having the same version number.

**Group 4 — Optional:** `17.0.10+7-LTS` differs from `17.0.10+7` if compared fully with `equals`, but `equalsIgnoreOptional` is true and `compareToIgnoreOptional` is 0. That is how the API manages optional suffixes separately.

**Group 5 — No automatic padding of patch into the list:** `newUpdate.version().size()` is 3, yet `newUpdate.patch()` still returns 0. The list represents **present** components; the getter provides a logical 0 when absent.

**Group 6 — Builds:** `17+7` has build info and orders after `17` per the `compareTo` contract. `+7` is not `patch=7`.

**Group 7 — Invalid strings:** `17.0.0` is invalid because of trailing zeros, `17.00.1` has a leading zero, `1.8.0_402` is outside the JEP 322 grammar, and `17.0.10.` has an empty element. On the tested JDK, `Version.parse` rejects all four with `IllegalArgumentException`.

**Reproducibility note:** The program only prints results whose expectations are stable on JDK 17+, avoiding printing `Runtime.version().toString()` directly because that string varies across machines and vendors. The real runtime call is only checked against the `>= 17` threshold, matching the sample runtime requirement.

## 9. Rules for Use in Real Applications

### 9.1. Checking a Minimum Feature Version

An application that only supports JDK 17 or later can check at startup:

~~~java
static void requireJavaFeature(int minFeature) {
    var current = Runtime.version();
    if (current.feature() < minFeature) {
        throw new IllegalStateException(
                "Requires Java " + minFeature
                + "+; current runtime: " + current);
    }
}
~~~

This is a method inside a class; no imports are needed for `java.lang.Runtime` or `IllegalStateException`. It uses `feature()` instead of slicing characters from the `java.version` string.

However, `Runtime.version().feature() >= 17` **does not guarantee that every API/library/module the application wants to use exists**. You also need the proper compiler target, module dependencies, JDK/JRE distribution, and corresponding feature flags. For instance, preview features have their own policy and are not automatically enabled by a higher version.

### 9.2. Checking a Minimum Including Update/Patch

If an application's policy requires a specific minimum Java release, you can use:

~~~java
Runtime.Version minimum = Runtime.Version.parse("17.0.10");

if (Runtime.version().compareTo(minimum) < 0) {
    throw new IllegalStateException(
            "Java runtime is older than required minimum");
}
~~~

This is a **version-number check**, not an automated security-support auditing tool. Operations personnel must specify the minimum according to the actual release line/version and relevant support/security advisories.

**Be careful with `compareTo`:** equal numeric versions differing in `pre`/`build`/`optional` still have an order per contract. When policy requires **GA/stable** and a minimum update, you must check `pre().isEmpty()` if applicable, along with appropriate numeric comparison logic. Never judge "sufficiently secure" simply by comparing against a `$VNUM` string lexicographically.

### 9.3. For an Update on the Same Release Line

You can express the requirement "line 17 and update 10 or higher" with a named predicate:

~~~java
static boolean hasRequired17Update(Runtime.Version v) {
    return v.feature() == 17
            && v.interim() == 0
            && (v.update() > 10
                    || (v.update() == 10 && v.patch() >= 0))
            && v.pre().isEmpty();
}
~~~

This is **illustrative code showing how to separate components**, not a complete security policy. Because `patch()` is always non-negative for valid versions, the `patch() >= 0` branch in the example adds no actual constraint; in a real application, simplify it to `v.update() >= 10` and only use `patch()` if policy requires a specific patch threshold, such as at least patch 1 on update 10.

If multiple JDK lines are supported in parallel, a fixed condition for feature 17 will not work for feature 21/25 JVMs. Design a **per-line** minimum version list or standardize via the organization's runtime management.

### 9.4. Checking a Specific Patch Requirement

Hypothetical example where policy requires at least `17.0.10.1` on line `17`:

~~~java
var required = Runtime.Version.parse("17.0.10.1");
var current = Runtime.version();

boolean qualifies = current.compareTo(required) >= 0;
~~~

This policy compares the full version number ordering but cannot replace verifying the actual vendor/build and security patchset. Use it only when the requirement is clearly defined. In particular, a vendor may backport a fix into its own build stream; a bare version number is not a guarantee of all integrated patches.

## 10. Checking GA, EA, and Build Metadata

### 10.1. `pre()` Is Not a Component Inside `$VNUM`

~~~java
var version = Runtime.Version.parse("21-ea+12");

System.out.println(version.feature());    // 21
System.out.println(version.pre());        // Optional[ea]
~~~

An EA build has the same feature counter as GA. If policy requires a stable release, **do not use `feature()` alone** to check. You must inspect `pre()` or the deployment's GA provenance source.

### 10.2. `build()` Is Not the Update Number

~~~java
var version = Runtime.Version.parse("17.0.10+7");

System.out.println(version.update());     // 10
System.out.println(version.patch());      // 0
System.out.println(version.build());      // Optional[7]
~~~

Do not treat `+7` as patch 7. If two builds with the same `$VNUM` have different build numbers, `compareTo` can distinguish them per contract.

### 10.3. `optional()` and Vendor Information

~~~java
var version = Runtime.Version.parse("17.0.10+7-LTS");

System.out.println(version.optional().orElse("")); // LTS
~~~

Do not mix optional build info with feature/interim/update/patch. `equalsIgnoreOptional` can be used when business logic wants to compare versions **ignoring optional metadata**, but if you need to distinguish distributions/vendors, ignoring metadata can discard critical information.

### 10.4. `Runtime.Version` Is a Value-Based Class

The Javadoc describes `Runtime.Version` as a **value-based class**: compare values using `equals`/`compareTo`, and do not rely on `==`, identity hash codes, or `synchronized(version)`. Two objects with the same logical version information may be treated as equivalent by value without sharing the same reference.

## 11. Distinguishing Java Versions from Library and OS Versions

`Runtime.Version` only defines syntax and semantics for **Java runtime / Java SE version strings**, not a parser for all of the following:

- Maven artifact versions, e.g., `1.2.3-SNAPSHOT`.
- NPM package semver, e.g., `1.2.3-beta.1`.
- Docker image tags or OS-specific suffixes.
- Custom backend product versions defined by a development team.
- Legacy `java -version` strings that may carry syntax incompatible with JEP 322.
- Unstructured metadata lines in manifests.

If you need to parse a library version, use a type/parser matching **that library's own version contract**, rather than forcing every string through `Runtime.Version.parse`.

For example, the historical string `1.8.0_402` is **not a valid string under JEP 322**, as confirmed by the Java 17 compiled example in section 8 where `Version.parse` rejected it. Modern guidance does not need the deprecated `major/minor/security` APIs to parse those strings.

### 11.1. Do Not Measure Versions Using Custom Regular Expressions

Weak approach:

~~~java
String[] fields = System.getProperty("java.version").split("\\.");
int update = Integer.parseInt(fields[2]);
~~~

This snippet illustrates an **error-prone approach** that should not be used. On a runtime whose version is simply `17`, `fields[2]` does not exist. With a `+build` suffix, `fields[2]` might not consist purely of digits. For version strings with a standard API, use `Runtime.version()` or `Runtime.Version.parse`, then call the proper getter.

### 11.2. Do Not Rely on String Length

`"17.0.10"` is longer than `"21"`, yet not greater in version order. Comparing string lengths, zero-padding, hand-rolled regexes, or splitting by dots and comparing strings are all avoidable sources of bugs.

## 12. Error Cases of `parse(String)` and Safe Handling

The Javadoc for `Runtime.Version.parse` specifies:

- `IllegalArgumentException` if the string cannot be interpreted as a valid version string.
- `NullPointerException` if the input is `null`.
- `NumberFormatException` if an element or build number exceeds the range representable by `Integer`. Note that `NumberFormatException` is a subtype of `IllegalArgumentException`.

Example:

~~~java
try {
    var v = Runtime.Version.parse(input);
    // Process valid v.
} catch (IllegalArgumentException invalidVersion) {
    // Report invalid configuration or input data error depending on context.
}
~~~

This is **a code snippet inside a method**, requiring a variable `input`. If you want to distinguish null from grammar errors, validate null first and then catch `IllegalArgumentException`.

### 12.1. Strings with Trailing Zeros

~~~java
Runtime.Version.parse("17.0.0"); // IllegalArgumentException
~~~

Do not attempt to fix this with a generic auto-trim rule when you do not control the source contract. If input comes from a legacy system, define a **controlled, tested format conversion step**; do not let a parser silently guess version names.

### 12.2. Numbers Too Large

A component outside the `int` range can raise `NumberFormatException`. Avoid catching this exception and forcing it to 0: the input genuinely cannot be represented by the chosen API.

### 12.3. Untrusted External Data

If a client sends an arbitrary version string, you can limit its length before parsing and report clear errors. A string matching the grammar **does not prove the client is actually running that version**; the string may be self-reported by the client. For security/runtime requirements, authenticated sources and policy still matter.

## 13. Designing Meaningful Tests

To ensure reliable version-management code, test the following categories of cases:

| Category | Example | What to Assert |
| --- | --- | --- |
| Feature only | `"17"` | Four getters `17,0,0,0` |
| With update | `"17.0.10"` | `update=10`, `patch=0` |
| With patch | `"17.0.10.1"` | `patch=1` |
| Hypothetical interim | `"21.1.2.3"` | `interim=1` |
| Middle zeros | `"21.0.0.1"` | Valid because trailing number is non-zero |
| Trailing zeros | `"17.0.0"` | Parse rejected |
| Leading zero | `"17.00.1"` | Parse rejected |
| Pre-release | `"21-ea+12"` | `pre=ea`, build=12, precedes GA |
| Optional | `"17.0.10+7-LTS"` | `optional=LTS`, ignoreOptional behaves meaningfully |
| Two-digit update | `"17.0.10"` vs `"17.0.2"` | Numeric comparison: 10 > 2 |
| Actual Java runtime | `Runtime.version()` | Feature matches **runtime** of test host, without hardcoding a number |
| Build metadata | `"17+7"` vs `"17"` | `compareTo` considers build |
| Legacy style | `"1.8.0_402"` | Not a valid new version string |

**Portability:** Avoid hardcoding `Runtime.version().feature() == 24` in unit tests that must run across multiple JDKs. Separate `Version.parse` parser tests on fixed strings from actual runtime tests. The program in section 8 followed that principle.

### 13.1. Do Not Write Tests Relying on Custom Vendor Output

A runtime may carry vendor-specific build info, optional info, or labels. What needs testing is the **semantics of the getters and business logic**, not that every vendor produces the same `Runtime.version().toString()`.

When operational requirements demand a specific build, specify requirements by **distribution/vendor/build** and verify from a trusted source. `Runtime.Version` helps parse and compare structure, but it does not replace a vendor's approved patch list.

## 14. Comparing the Four Getters with `version()`, `pre()`, `build()`, and `optional()`

| API | Return Type | When to Use |
| --- | --- | --- |
| `feature()` | `int` | Check feature release |
| `interim()` | `int` | Read interim counter |
| `update()` | `int` | Read update counter |
| `patch()` | `int` | Read emergency patch counter |
| `version()` | unmodifiable `List<Integer>` | Need all present numeric components, including fifth onward |
| `pre()` | `Optional<String>` | Distinguish EA from non-pre-release |
| `build()` | `Optional<Integer>` | Retrieve build number after `+` |
| `optional()` | `Optional<String>` | Retrieve optional trailing info |
| `compareTo(...)` | `int` | Full comparison |
| `compareToIgnoreOptional(...)` | `int` | Comparison ignoring optional build info |

**Why do the getters return 0 instead of Optional?** The four logical positional components always have meaning in the scheme, even when a shortened string omits trailing zeros. `feature` is mandatory; missing interim/update/patch are treated as 0. Conversely, pre/build/optional are metadata that are **genuinely present or absent**, so they use `Optional`.

## 15. Misconceptions and Pitfalls to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "`feature()` is the total number of new Java features." | No; it is the feature-release counter. |
| "`interim()` always returns 0 by API design." | Usually 0 in common releases, but the API allows non-zero values per grammar. |
| "`update()` is the number of CVEs fixed." | No; it is the update-release counter. |
| "`patch()` gets the number after the `+` sign." | No; patch is the fourth numeric part before `+`. |
| "`17.0.10` has patch 10." | No; update=10, patch=0. |
| "`17.0.10.1` has update=1." | No; update=10, patch=1. |
| "A valid version always has exactly four elements." | No; trailing zeros can be omitted or a fifth element may be used by implementors. |
| "To get getter patch=0, you must write `.0` at the end." | No; trailing zeros must not be written under the new grammar. |
| "`17.0.0` is an equivalent form of `17` accepted by `Version.parse`." | No; the last element cannot be zero. |
| "`version().size()` is always 4." | No; `17.0.10` only has 3 elements. |
| "`version().get(3)` and `patch()` are always identically accessible." | No; `get(3)` can fail if the element is missing; `patch()` returns 0. |
| "Use `String.compareTo` to sort Java versions." | Wrong, e.g., 17.0.10 vs 17.0.2. |
| "`major()`, `minor()`, `security()` are the preferred APIs for new code." | Deprecated since Java 10; use the four semantically updated getters. |
| "`Runtime.version()` reads the `javac --release` target." | No; it reads the running Java runtime. |
| "`feature>=21` guarantees GA without needing to check `pre`." | An EA build can have the same feature; check `pre` per policy. |
| "`compareToIgnoreOptional` ignores all metadata." | Only ignores optional build info, not build/pre. |
| "An LTS label in optional proves the runtime has every latest security fix." | No; vendor, support line, and actual advisories still matter. |
| "`Version.parse` verifies that a release actually exists." | No; it validates grammar and numbers per API. |
| "Use `Runtime.Version` to parse all kinds of library versions." | No; this is the Java SE/JDK schema. |
| "A higher update on an older line is always safer than a new feature." | Such conclusions cannot be drawn from a single component. |
| "`Runtime.Version` objects can safely be used as locks." | It is a value-based class and should not be relied on for identity/synchronization. |

## 16. Questions and Exercises with Solutions

### Exercise 1 — Feature Only

~~~java
var v = Runtime.Version.parse("21");
~~~

**Question:** What values do the four getters return?

**Answer:** `feature=21`, `interim=0`, `update=0`, `patch=0`. Zeros do not need to appear in the string.

### Exercise 2 — Update Number

~~~java
var v = Runtime.Version.parse("17.0.10");
~~~

**Answer:** `feature=17`, `interim=0`, `update=10`, `patch=0`.

### Exercise 3 — Patch Number

~~~java
var v = Runtime.Version.parse("17.0.10.1");
~~~

**Answer:** `patch=1`; `update=10`. Do not swap the two fields.

### Exercise 4 — Interim

~~~java
var v = Runtime.Version.parse("21.1.2.3");
~~~

**Answer:** `interim=1`, `update=2`, `patch=3`. This is a grammar demonstration string, not proof of a corresponding public JDK release.

### Exercise 5 — Middle Zeros

~~~java
var v = Runtime.Version.parse("21.0.0.1");
~~~

**Answer:** Valid. The middle zeros position `patch=1`. The rule forbids zeros **in the last element**, not internal zeros.

### Exercise 6 — Trailing Zeros

~~~java
Runtime.Version.parse("21.0.0");
~~~

**Answer:** `IllegalArgumentException` because the version number has trailing zeros. Use `"21"` if the three following components are 0.

### Exercise 7 — Build or Patch?

~~~java
var v = Runtime.Version.parse("17.0.10+7");
~~~

**Answer:** `patch=0`, `build().orElse(-1)=7`. `+7` is not an emergency patch.

### Exercise 8 — Early Access

~~~java
var v = Runtime.Version.parse("21-ea+12");
~~~

**Answer:** `feature=21`, `pre=ea`, `build=12`. The EA version sorts before GA `21` when compared with `compareTo`.

### Exercise 9 — String Comparison

`"17.0.10"` and `"17.0.2"`: which is greater?

**Answer:** `17.0.10` is greater because update 10 > 2. Use `Version.parse(...).compareTo(...)`, not `String.compareTo`.

### Exercise 10 — Optional LTS

Are `Version.parse("17.0.10+7-LTS")` and `Version.parse("17.0.10+7")` equal via `equals`?

**Answer:** Not under full `equals`; however, `equalsIgnoreOptional` returns true and `compareToIgnoreOptional` returns 0 because `$OPT` is ignored. `build=7` still matters.

### Exercise 11 — Getting the Fourth Element Directly from `version()`

~~~java
var v = Runtime.Version.parse("17.0.10");
var fourth = v.version().get(3);
~~~

**Answer:** Throws `IndexOutOfBoundsException` because the list only has 3 elements. Use `v.patch()` to safely get 0.

### Exercise 12 — Runtime Feature vs. Compiler

Compiled with JDK 24 using `javac --release 17`, then run with JDK 24's `java`. What does `Runtime.version().feature()` return?

**Answer:** `24`, because that is the executing runtime version. `--release 17` does not change the running JVM version. If run on JDK 17, the result will be 17.

### Exercise 13 — Parsing Legacy Strings

~~~java
Runtime.Version.parse("1.8.0_402");
~~~

**Answer:** This string does not follow the modern JEP 322 version format, so it is rejected. If a real application must support legacy data, write a converter tailored to its source and contract rather than recommending a deprecated API as a general solution.

### Exercise 14 — Checking Null Input

~~~java
Runtime.Version.parse(null);
~~~

**Answer:** `NullPointerException`. Validate required input before parsing if you want a friendly configuration error message.

### Exercise 15 — Distinguishing Parser from Real Releases

Does `Runtime.Version.parse("21.1.2.3")` succeeding prove that version was released by a vendor?

**Answer:** No. The parser only checks syntax, without consulting any real release catalog.

### Exercise 16 — Security Policy

An application is running on a version with `feature=17` and `update=10`. Can you conclude the JVM has all the latest security fixes?

**Answer:** No. You must consider patch, build, vendor, timing, backported fixes, and real security/update advisories. The four getters only encode numeric version components.

## 17. Checklist for Learners and Code Review

- [ ] Are you using `Runtime.version()` to get the real runtime version instead of manually parsing `java.version`?
- [ ] Are you using `feature()`, `interim()`, `update()`, and `patch()` according to JEP 322 semantics?
- [ ] Do you understand `update()` is the third element and `patch()` is the fourth?
- [ ] Do you understand getters return 0 when interim/update/patch are absent, without requiring four-number strings?
- [ ] Do you remember the grammar forbids trailing zeros, e.g., `17.0.0` is invalid?
- [ ] Do you remember `17.0.10` has list `[17,0,10]`, so `get(3)` cannot be called?
- [ ] Do you distinguish `+7` build number from patch number?
- [ ] Do you distinguish `-ea` pre-release from feature level?
- [ ] Do you check `pre()` when policy requires GA/stable?
- [ ] Do you use `Version.compareTo` instead of `String.compareTo` when numeric version ordering is needed?
- [ ] When ignoring optional info, do you use `compareToIgnoreOptional`/`equalsIgnoreOptional` consistently?
- [ ] Do you avoid deprecated `major()`, `minor()`, `security()` in new code?
- [ ] Do you distinguish Java versions from library versions using other formats?
- [ ] Do you know `parse` does not verify whether a release actually exists?
- [ ] Do you distinguish compiler source/target version from runtime version?
- [ ] Do you avoid using version numbers as absolute proof of security patch status?
- [ ] If a minimum update is required, do you check feature line, pre-release, and appropriate build/vendor policy?
- [ ] Do you test feature-only, update, patch, interim, build, EA, optional, and malformed strings?
- [ ] Do you avoid hardcoding the CI machine's version in stdout when programs must run across multiple JDKs?
- [ ] Do you treat `Runtime.Version` as a value-based object, avoiding using it as a monitor lock or comparing identity?

## 18. Official Documentation Still in Effect

- [Java SE 25 API — `Runtime.Version`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.Version.html): `$FEATURE.$INTERIM.$UPDATE.$PATCH` model, `feature/interim/update/patch` getters (Since: 10), `version()`, `parse`, `pre/build/optional`, `compareTo`, and `equalsIgnoreOptional` rules.
- [Java SE 17 API — `Runtime.Version`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.Version.html): confirms these methods are present in Java 17 and the section 8 program runs with `--release 17`.
- [Java SE API — `Runtime.version()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#version()): retrieves version info of the runtime executing the program.
- [JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322): four components, time-based release cadence, and new naming definitions from Java 10.
- [Oracle Java Version-String Format](https://docs.oracle.com/en/java/javase/25/install/version-string-format.html): how to read Java 10+ version strings, trailing-zero omission rules, and update/patch positions.
- [Java SE API — `System.getProperty`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#getProperty(java.lang.String)): retrieving runtime properties when truly necessary, though `Runtime.version()` is better suited for structured checks.
- [Java SE API — `Optional`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): handling absent `pre()`, `build()`, and `optional()` metadata without arbitrary nulls.

**Conclusion:** `Runtime.Version` turns Java version strings into structured values. `feature()`, `interim()`, `update()`, and `patch()` retrieve the **first four numeric components**, returning `0` for absent elements after feature. The `+BUILD` and `-OPT` parts **are not patch**. To compare accurately, use `compareTo`, not String comparison; to inspect the real environment, use `Runtime.version()`. When evaluating support/security, you need vendor data and update policies beyond those four numbers — never turn a version getter into an absolute judgment of safety.