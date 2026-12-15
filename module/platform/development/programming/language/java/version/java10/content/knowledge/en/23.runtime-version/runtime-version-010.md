# Testing Official, Pre-Release, and Update Versions Using `Runtime.Version` (Java 10+)

## 1. Problem to Solve

A Java application may need to check the runtime version at startup, during compatibility test suites, or when evaluating a JDK before rolling it out. Common strings encountered:

```text
27-ea+5
27+1
27.0.1+9
25.0.5+8-LTS
```

They **do not carry the same meaning**:

- `27-ea+5` has the **pre-release identifier** `ea`, commonly standing for *early access*.
- `27+1` belongs to feature version 27, contains no pre-release marker, and has build number 1.
- `27.0.1+9` is an **update release** on feature line 27, with update number 1 and build number 9.
- `25.0.5+8-LTS` is a string with feature 25, update 5, build 8, and **optional build information** `LTS`.

If raw string comparison is used, code can confuse `"27-10"` with `"27-2"`, mistake `ea` for GA, or mistake `LTS` metadata for a vendor support commitment. Hence an API for parsing and comparing with a clear contract is needed.

Java provides `java.lang.Runtime.Version`. This class dates from **Java 9**; **Java 10**, via **JEP 322 — Time-Based Release Versioning**, clarified the meanings of `FEATURE.INTERIM.UPDATE.PATCH` and added the correspondingly named accessors.

**Lesson focus:** writing proper tests for **official releases (without pre-release markers)**, **pre-releases**, **updates**, **builds**, **optional metadata**, as well as valid and syntactically invalid strings. All APIs used here remain present in current Java.

### Expected Outcomes

After this lesson, you will be able to:

1. Parse version strings with `Runtime.Version.parse` and read meaningful fields.
2. Know when `pre().isPresent()` indicates a pre-release marker.
3. Write assertions for ordering `EA < non-PRE version` and `update > base feature without update on the same line`.
4. Compare `compareTo` and `compareToIgnoreOptional` properly without losing build-number distinctions.
5. Test invalid strings, syntax boundaries, and numeric values.
6. Avoid confusing version comparisons with LTS policy, SLA, security, licensing, or API compatibility.

## 2. Analyzing Modern Version String Structure

Under the current `Runtime.Version` Javadoc and JEP 322, the version number `$VNUM` is a dot-separated sequence of numbers. The four main components have specific meanings:

```text
$FEATURE.$INTERIM.$UPDATE.$PATCH
```

| Component | Meaning | Example in `27.0.1+9` |
| --- | --- | --- |
| `FEATURE` | Feature release counter; increments with each feature line release | `27` |
| `INTERIM` | Interim release counter if present | `0` |
| `UPDATE` | Compatible update release counter fixing bugs/security/regressions | `1` |
| `PATCH` | Emergency patch counter if present | `0` (absent) |

**Trailing zero components are omitted** in the canonical representation. Examples:

```text
27            -> feature 27, remaining components = 0
27.0.1        -> feature 27, interim 0, update 1
27.0.1.2      -> feature 27, interim 0, update 1, patch 2
```

Do not assume strings like `27.0` or `27.0.0` are valid alternative forms of `27`: a version number **must not end with a 0 element**. `Runtime.Version.parse("27.0")` throws `IllegalArgumentException`.

If a component is missing, the `interim()`, `update()`, and `patch()` accessors return `0`. There is no need to index into `version()` manually to guess components.

### 2.1. Suffixes: `PRE`, `BUILD`, and `OPT`

A version can contain additional information groups:

```text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+-$OPT)?
```

Meaning:

- `$PRE`: pre-release identifier, e.g., `ea` or `internal`; accessed via `pre()`.
- `$BUILD`: non-negative integer build number; accessed via `build()`.
- `$OPT`: optional build information, e.g., `LTS`; accessed via `optional()`.

Examples:

| String | `feature()` | `update()` | `pre()` | `build()` | `optional()` |
| --- | ---: | ---: | --- | ---: | --- |
| `27-ea+5` | 27 | 0 | `ea` | 5 | empty |
| `27+1` | 27 | 0 | empty | 1 | empty |
| `27.0.1+9` | 27 | 1 | empty | 9 | empty |
| `25.0.5+8-LTS` | 25 | 5 | empty | 8 | `LTS` |
| `27` | 27 | 0 | empty | empty | empty |

The following two notations **do not have the same meaning**:

```text
27-ea     : has PRE equal to ea
27+-ea    : no PRE, has OPT equal to ea
```

**Do not detect pre-release by checking whether the whole string contains `ea`.** Use `pre()` because optional metadata strings can also contain matching characters.

### 2.2. `version()` Is the Numeric Sequence, Not All Metadata

```java
Runtime.Version v = Runtime.Version.parse("27.0.1+9");
System.out.println(v.version()); // [27, 0, 1]
```

`version()` returns an **unmodifiable** list of the numeric version elements. It **does not include** build, pre-release, or optional metadata. Do not modify this list and do not assume its length is always 4.

### 2.3. Why Avoid Old Accessor Names?

The older methods `major()`, `minor()`, and `security()` were **deprecated in Java 10** because the modern scheme carries different semantics. For new code, choose `feature()`, `interim()`, `update()`, and `patch()`, all of which are currently supported APIs.

This connects directly to the Special Note: **do not present deprecated accessors as recommended options for new projects**.

## 3. Defining the Test Case Before Writing Code

Before using `compareTo`, decide **which policy** you intend to test:

| Scenario | Appropriate Assertion | What Must NOT Be Inferred |
| --- | --- | --- |
| Parsing a pre-release version | `pre().orElse("").equals("ea")` | Whether the build has commercial support |
| Parsing a version without PRE | `pre().isEmpty()` | That the file was officially published as GA by a vendor |
| Comparing EA and non-PRE with same `VNUM` | `ea.compareTo(noPre) < 0` | That every tag containing `ea` is a pre-release |
| Checking an update | `v.update() == 1` | That the build definitely patched every CVE |
| Comparing same line: update 1 vs un-updated feature | `updated.compareTo(base) > 0` | How long or short different distributions provide support |
| Comparing build `+2` vs `+1` | `b2.compareTo(b1) > 0` | That a higher build number is always more secure |
| Ignoring `OPT` metadata | `compareToIgnoreOptional` and `equalsIgnoreOptional` | That build number or PRE are ignored too |
| Parsing invalid input | Catch exact `IllegalArgumentException` | That any arbitrary bytes/string are valid if containing digits |

**Important:** "GA" (*general availability*) describes actual release status. A parseable string **without PRE** is a **check on the representation**, not self-validation that the binary passed a vendor's GA release process. When real release verification is needed, check artifact, checksum/signature, release notes, and official distribution channels.

## 4. Testing Official and Pre-Release Versions

### 4.1. `ea` Is a Pre-Release Marker

```java
var ea = Runtime.Version.parse("27-ea+5");

System.out.println(ea.pre().orElse("none")); // ea
System.out.println(ea.build().orElse(-1));   // 5
```

These accessors return `Optional` because a version string **might not contain** the corresponding data. When PRE is absent, `pre()` is `Optional.empty()`, not the string literal `"GA"`.

### 4.2. Versions Without PRE

```java
var release = Runtime.Version.parse("27+1");

System.out.println(release.pre().isEmpty()); // true
```

In this lesson, `release` is **a string modeling an official version without PRE**, not confirmation that build `27+1` is a specific vendor release.

### 4.3. Pre-Release Precedes Non-PRE with the Same Version Number

```java
var ea = Runtime.Version.parse("27-ea+5");
var released = Runtime.Version.parse("27+1");

System.out.println(ea.compareTo(released) < 0); // true
```

Under `Runtime.Version.compareTo`: **when numeric version parts are equal**, a version **with PRE** is always less than a version **without PRE**. Thus an EA build with `+5` still comes before a non-PRE version with `+1`; never compare build numbers before pre-release.

**Precedence order:** compare version numbers → compare PRE → compare BUILD → compare OPT.

### 4.4. Numeric PRE and Alphabetic PRE Follow Different Rules

```java
var numeric2 = Runtime.Version.parse("27-2");
var numeric10 = Runtime.Version.parse("27-10");
var text = Runtime.Version.parse("27-ea");

System.out.println(numeric2.compareTo(numeric10) < 0); // true
System.out.println(numeric2.compareTo(text) < 0);      // true
```

- If **both PREs contain only digits**, they are compared **numerically**, so 2 is less than 10.
- A **numeric-only** PRE is less than a **non-numeric** PRE.
- For PREs that are not all-numeric, API **lexicographical** comparison applies.

Do not sort pre-release strings with `String.compareTo` expecting identical results in all cases.

### 4.5. Misconceptions About `ea`

`Runtime.Version.parse("27-ea+5")` neither runs nor downloads an EA binary. It merely parses a string. Likewise, `Runtime.Version.parse("27")` does not prove whether a `27` artifact exists in a download repository in 2026.

For the real running runtime, use `Runtime.version()` to retrieve the version embedded in the build. Distribution/pre-release details should also be verified with `java --version`, vendor metadata, and release notes.

## 5. Testing Updates and Emergency Patches

### 5.1. Update Number Is Not Build Number

```java
var updated = Runtime.Version.parse("27.0.1+9");

System.out.println(updated.feature()); // 27
System.out.println(updated.interim()); // 0
System.out.println(updated.update());  // 1
System.out.println(updated.patch());   // 0
System.out.println(updated.build().orElse(-1)); // 9
```

`update=1` and `build=9` are **two separate components**. A `+9` build does not imply update number 9; it may be the 9th build of a release with update number 1.

### 5.2. Update Takes Precedence Over Build

```java
var base = Runtime.Version.parse("27+99");
var update1 = Runtime.Version.parse("27.0.1+1");

System.out.println(update1.compareTo(base) > 0); // true
```

Numeric version parts are compared first. Therefore `27.0.1` is greater than `27`, even though `27+99` has a higher build number. Do not compare version strings by picking the largest `BUILD` number.

### 5.3. Patch Number Is a Meaningful Component

```java
var update = Runtime.Version.parse("27.0.1+9");
var patched = Runtime.Version.parse("27.0.1.1+1");

System.out.println(patched.patch());             // 1
System.out.println(patched.compareTo(update) > 0); // true
```

`PATCH` is for emergency patch releases in the Java 10+ model. It follows `UPDATE` in the order of numeric version parts; **it does not mean every security patch must increment `PATCH`**. Normal update releases fix security bugs inside the `UPDATE` component.

### 5.4. Do Not Use Version Comparison in Place of Patch Auditing

`Runtime.Version.compareTo` only compares **version strings under Java rules**. It does not know:

- Which CVEs a vendor has backported;
- Which LTS lines still receive quarterly updates;
- Whether binaries from vendor A and vendor B share the same patch schedule;
- Policies, SLAs, support entitlements, or licenses;
- Whether the running image uses an approved update build.

To evaluate security posture, combine version/build info with **official advisories and release notes from the exact vendor**.

## 6. Comparing Build Numbers: An Easily Overlooked Detail

When numeric version and PRE match, `compareTo` examines build:

```java
var noBuild = Runtime.Version.parse("27");
var build1 = Runtime.Version.parse("27+1");
var build2 = Runtime.Version.parse("27+2");

System.out.println(noBuild.compareTo(build1) < 0); // true
System.out.println(build2.compareTo(build1) > 0);  // true
```

According to the Java API:

1. A version **without a build number** is considered less than a version **with a build number** when preceding components match.
2. If both have build numbers, compare **numerically**.
3. `+0` is a **syntactically valid** build number; do not equate "has build 0" with "no build."
4. A build number is **not** a release date, update count, or support commitment.

This means a `compareTo(...) > 0` check can succeed **solely due to differing build numbers**, rather than a new feature or update. When writing version gates, decide explicitly whether build numbers should factor in.

## 7. Optional Build Information: Why Are There Two Comparisons?

Suppose you have two version strings:

```text
25.0.5+8-LTS
25.0.5+8-CUSTOM
```

These two strings match completely on `FEATURE.INTERIM.UPDATE.PATCH` and `BUILD`; **only `OPT` differs**.

### 7.1. Full Comparison: `compareTo` and `equals`

```java
var lts = Runtime.Version.parse("25.0.5+8-LTS");
var custom = Runtime.Version.parse("25.0.5+8-CUSTOM");

System.out.println(lts.equals(custom)); // false
System.out.println(lts.compareTo(custom) == 0); // false
```

The `compareTo` contract includes optional build information; if preceding parts match, `OPT` is compared lexicographically. From this example you should not infer which build is "better" merely because `LTS` and `CUSTOM` differ alphabetically.

### 7.2. Ignoring Only `OPT`: `compareToIgnoreOptional` and `equalsIgnoreOptional`

```java
System.out.println(lts.equalsIgnoreOptional(custom));         // true
System.out.println(lts.compareToIgnoreOptional(custom) == 0); // true
```

Crucially, **only `OPT` is ignored**. Numeric version parts, PRE, and BUILD **are still evaluated**. Do not describe `compareToIgnoreOptional` as "compare only major version."

When the requirement is two runtimes having the **exact same feature/update/build yet different vendor-specific optional labels**, these methods can be helpful.

### 7.3. Why Must Consistent Pairs Be Used?

The Javadoc recommends pairing:

- `compareTo` with `equals`;
- `compareToIgnoreOptional` with `equalsIgnoreOptional`.

If you construct a `TreeSet<Runtime.Version>` with an ignore-optional comparator, two versions differing in `OPT` are treated as the **same key** in comparison order. Meanwhile, `HashSet` and `HashMap` rely on full `equals`/`hashCode` and do not apply `equalsIgnoreOptional` automatically.

Do not call an ad-hoc `equalsIgnoreOptional` and assume standard collections also treat the two objects as equal. When you need a business key comprising only feature/update/build, define a **custom key type** with matching equality/hash semantics.

## 8. `LTS` in Version Strings: Metadata, Not a Support API

`LTS` can appear in the `OPT` part:

```java
var version = Runtime.Version.parse("25.0.5+8-LTS");

System.out.println(version.optional().orElse("none")); // LTS
```

However, **there is no `Runtime.Version.isSupportedByVendor()` API** or automatic indicator of maintenance duration. `LTS` in a version string is information an implementor may attach to a build, not a paid support certificate.

To determine whether a Java line suits deployment:

- Verify the **distribution/vendor** (Oracle JDK, Eclipse Temurin, Amazon Corretto, Azul Zulu, etc.);
- Check LTS/non-LTS status and the **exact vendor's EOL schedule**;
- Check **actual update/build** for which patches are included;
- Check **OS/architecture**, license, and support entitlement;
- Cross-check policy at deployment time.

The newest feature version does not necessarily have the **longest support horizon**. That information lies outside `Runtime.Version`'s contract.

## 9. Testing Parsing of Syntactically Invalid Input

`Runtime.Version.parse(String)` has a clear error contract:

- `IllegalArgumentException`: the string cannot be interpreted as a valid version string.
- `NullPointerException`: the argument is `null`.
- `NumberFormatException`: a numeric version/build part cannot be represented as an `Integer`.

`NumberFormatException` is a subclass of `IllegalArgumentException`, yet when classifying input errors by root cause, consider all three scenarios.

### 9.1. Basic Invalid Cases

| Input | Reason |
| --- | --- |
| `27.0` | Version number ends with a 0 element |
| `027` | Numeric version element has a leading 0 |
| `27..1` | Empty component between two dots |
| `27-ea+` | Has `+` without a valid build number |
| `27-ea+abc` | Build number is non-numeric |
| `-ea` | Missing version number part |
| empty string | Missing feature number |
| `null` | Not a String object; throws `NullPointerException` |

**Do not collapse everything into a single error type if the application contract must distinguish null input from malformed input.**

### 9.2. Writing a Helper Expecting Rejection

```java
private static void rejected(String value) {
    try {
        Runtime.Version.parse(value);
        throw new AssertionError("Expected invalid: " + value);
    } catch (IllegalArgumentException expected) {
        System.out.println("REJECT " + value);
    }
}
```

This method **intentionally accepts only inputs expected to throw `IllegalArgumentException`**. Because `AssertionError` is **not** an `IllegalArgumentException`, if the parser accepts an invalid string, the test fails properly rather than swallowing the assertion error.

For `null`, use a separate test:

```java
try {
    Runtime.Version.parse(null);
    throw new AssertionError("Expected NullPointerException");
} catch (NullPointerException expected) {
    System.out.println("nullRejected=true");
}
```

This is an in-method snippet; the program in section 11 focuses on short invalid string cases using four verified inputs.

### 9.3. Testing Overflow Separately

If a numeric element exceeds `Integer.MAX_VALUE`, the parser can throw `NumberFormatException` per contract. When building an endpoint accepting external version strings, do not assume digit-only strings are safe; bound length and handle parse errors appropriately.

**Do not use `Runtime.Version.parse` to parse arbitrary semantic versioning of other libraries.** `Runtime.Version` syntax is the Java platform version-string scheme, not a general SemVer parser for `1.2.3-beta.4+metadata` of any package.

## 10. Building Meaningful Test Suites

A good test checks both **cause** and **effect**, rather than merely printing a version string.

### 10.1. Testing with Stable Values

Use **fixed** version strings constructed by the test:

```java
Runtime.Version.parse("27-ea+5");
Runtime.Version.parse("27+1");
Runtime.Version.parse("27.0.1+9");
```

Because test data is controlled, assertions on `Runtime.Version` remain stable on any JDK obeying the API. They do not depend on the CI host's real version or vendor.

### 10.2. Testing the Real Runtime While Avoiding Fixed Expected Values

```java
Runtime.Version running = Runtime.version();
System.out.println(running.feature() >= 17);
```

In a test suite running on **JDK 17+**, the line above prints `true`, yet it **does not hardcode the feature number to 17**, because CI might run JDK 21, 25, or 27.

If a test has a specific requirement, such as "run only on Java 21+," use `feature() >= 21` alongside appropriate build-tool runtime configuration. Do not assume `feature() >= 21` verifies all APIs/features are enabled, especially with preview/incubator modules.

### 10.3. Testing Version Gates Without Swallowing Errors

A fail-fast helper:

```java
static void requireFeatureAtLeast(int minimumFeature) {
    var runtime = Runtime.version();
    if (runtime.feature() < minimumFeature) {
        throw new IllegalStateException(
                "Requires Java " + minimumFeature
                + "+, running " + runtime);
    }
}
```

This is an illustrative method, not a complete program. It only checks the **feature counter**; if a system requires a patched **update release**, add version requirements and vendor-specific advisories rather than relying solely on this helper.

### 10.4. Avoid Direct String Comparison

**Wrong:**

```java
boolean newer = "27.0.1".compareTo("27") > 0;
```

Some simple pairs happen to succeed by coincidence, yet lexicographical ordering cannot be relied upon for numeric version components. For instance, `"27-10"` and `"27-2"` have lexicographical order opposite to **numeric PRE** order under `Runtime.Version`.

**Right:**

```java
boolean newer = Runtime.Version.parse("27.0.1")
        .compareTo(Runtime.Version.parse("27")) > 0;
```

This comparison follows the Java contract rather than ad-hoc string logic.

## 11. Standalone Java 17+ Program: Testing GA, EA, Update, Build, Optional, and Parse Errors

Save all the code in **`RuntimeVersion293.java`**:

```java
import java.util.List;

public class RuntimeVersion293 {
    private static void ok(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        System.out.println("PASS " + name);
    }

    private static void rejected(String value) {
        try {
            Runtime.Version.parse(value);
            throw new AssertionError("Expected invalid: " + value);
        } catch (IllegalArgumentException expected) {
            System.out.println("REJECT " + value);
        }
    }

    public static void main(String[] args) {
        var ea = Runtime.Version.parse("27-ea+5");
        var ga = Runtime.Version.parse("27+1");
        var update = Runtime.Version.parse("27.0.1+9");
        var lts = Runtime.Version.parse("25.0.5+8-LTS");
        var sameBase = Runtime.Version.parse("25.0.5+8-CUSTOM");

        ok("eaMarker", ea.pre().orElse("").equals("ea"));
        ok("gaHasNoPre", ga.pre().isEmpty());
        ok("eaBeforeGa", ea.compareTo(ga) < 0);
        ok("updateAfterGa", update.compareTo(ga) > 0);
        ok("updateNumbers", update.feature() == 27 && update.interim() == 0
                && update.update() == 1 && update.patch() == 0);
        ok("buildPresent", update.build().orElse(-1) == 9);
        ok("versionList", update.version().equals(List.of(27, 0, 1)));
        ok("missingBuildLess", Runtime.Version.parse("27").compareTo(ga) < 0);
        ok("numericPre", Runtime.Version.parse("27-2").compareTo(Runtime.Version.parse("27-10")) < 0);
        ok("numericVsTextPre", Runtime.Version.parse("27-2").compareTo(Runtime.Version.parse("27-ea")) < 0);
        ok("buildOrder", Runtime.Version.parse("27+2").compareTo(Runtime.Version.parse("27+1")) > 0);
        ok("strictDifferentOptional", !lts.equals(sameBase));
        ok("strictComparisonOptional", lts.compareTo(sameBase) != 0);
        ok("ignoreOptionalEqual", lts.equalsIgnoreOptional(sameBase));
        ok("ignoreOptionalComparison", lts.compareToIgnoreOptional(sameBase) == 0);
        ok("ltsIsMetadata", lts.optional().orElse("").equals("LTS"));
        ok("eaBuild", ea.build().orElse(-1) == 5);
        ok("runtimeAtLeast17", Runtime.version().feature() >= 17);
        rejected("27.0");
        rejected("027");
        rejected("27..1");
        rejected("27-ea+");
    }
}
```

Compile and run on **JDK 17+**:

```bash
javac --release 17 -encoding UTF-8 RuntimeVersion293.java
java RuntimeVersion293
```

**Exact stdout:**

```text
PASS eaMarker
PASS gaHasNoPre
PASS eaBeforeGa
PASS updateAfterGa
PASS updateNumbers
PASS buildPresent
PASS versionList
PASS missingBuildLess
PASS numericPre
PASS numericVsTextPre
PASS buildOrder
PASS strictDifferentOptional
PASS strictComparisonOptional
PASS ignoreOptionalEqual
PASS ignoreOptionalComparison
PASS ltsIsMetadata
PASS eaBuild
PASS runtimeAtLeast17
REJECT 27.0
REJECT 027
REJECT 27..1
REJECT 27-ea+
```

### Interpreting the Test Suite

- **`eaMarker` / `gaHasNoPre`:** checks `PRE` presence via the accessor rather than manual string searching.
- **`eaBeforeGa`:** even though EA has build `5` and the non-PRE string has build `1`, pre-release still sorts first.
- **`updateAfterGa` / `updateNumbers`:** the update counter is part of the version number, taking precedence over build in comparison order.
- **`buildPresent` / `buildOrder` / `missingBuildLess`:** verifies BUILD value and both present/absent build rules.
- **`versionList`:** numeric version list has three parts `[27, 0, 1]`, without `+9`.
- **`numericPre` / `numericVsTextPre`:** both rules for numeric PREs.
- **`strictDifferentOptional` / `strictComparisonOptional`:** full comparison evaluates `LTS`/`CUSTOM`.
- **`ignoreOptionalEqual` / `ignoreOptionalComparison`:** two versions differing only in `OPT` are treated as equal when ignoring optional metadata.
- **`ltsIsMetadata`:** confirms `LTS` is stored in `optional()`, not as a boolean SLA.
- **`eaBuild`:** pre-releases can still carry build numbers.
- **`runtimeAtLeast17`:** verifies the environment is JDK 17+, without hardcoding a specific runtime number.
- **`REJECT ...`:** four invalid strings are genuinely rejected; the helper only prints `REJECT` after catching the expected exception.

The program uses **stable APIs**, compiles with `javac --release 17`, and uses no preview features. The version strings `27-ea+5`, `27+1`, `27.0.1+9` are **syntactically valid test fixtures**, not assertions about real vendor release status.

## 12. When Testing in JUnit or CI

In a project with a test library like JUnit Jupiter, shift from `System.out.println` to explicit assertions:

```java
// JUnit 5/Jupiter illustration, NOT a standalone file.
// @Test/assertTrue/assertThrows imports are provided by the test project.

@Test
void prereleaseComesBeforeNoPrerelease() {
    var early = Runtime.Version.parse("27-ea+5");
    var noPre = Runtime.Version.parse("27+1");
    assertTrue(early.compareTo(noPre) < 0);
}

@Test
void malformedVersionIsRejected() {
    assertThrows(IllegalArgumentException.class,
            () -> Runtime.Version.parse("27.0"));
}
```

**Note:** `@Test` and `assertThrows` are not in Java SE; JUnit dependencies and appropriate imports are required. The snippet in this section is not a standalone runnable program. The pure Java SE example in section 11 needs no external libraries.

CI checks should fall into distinct categories:

1. **Version parsing tests:** test the parser with fixed fixtures, machine-independent.
2. **Runtime feature checks:** confirm the execution/build environment has the required feature level.
3. **Binary/security checks:** verify real artifacts, vendor builds, checksums/advisories, without substituting `Runtime.Version.compareTo`.
4. **Compatibility tests:** run the application on target JDKs/distributions, including libraries, native code, and relevant modules.

### 12.1. Intentionally Testing Against Pre-Release Builds

If a pipeline genuinely tests on EA builds, distinguish:

- **Parser tests:** parse `"27-ea+5"` on any JDK 17+ runtime; no EA JDK installation needed.
- **Running the program on an EA JDK:** launch with the **actual EA binary** and inspect `Runtime.version().pre()`, feature, build, and artifact identity.
- **Behavior tests:** test actual API/bytecode/runtime behavior on that build.

Passing a parser test does not prove your program ran on an EA build. **Those are two separate testing goals.**

### 12.2. Testing When Upgrading Versions

When upgrading a runtime from one update to a newer update:

- verify the real build's `FEATURE`/`UPDATE`/`BUILD` numbers;
- review release notes and security advisories from the distribution in use;
- run the regression test suite on the new runtime;
- triage API issues, library issues, config changes, locale data, TLS, GC, or module system differences;
- perform controlled rollback if needed, without indefinitely keeping an old binary missing security updates.

Do not use the rule "`Runtime.Version.compareTo(old) > 0` means everything is safe" as a substitute for acceptance testing.

## 13. Boundaries on Comparison and Value-Based Classes

### 13.1. `Runtime.Version` Is Value-Based

Current Javadoc describes `Runtime.Version` as a **value-based class**. Developers should treat instances with equal values as interchangeable, without relying on reference identity.

**Do not use:**

```java
var a = Runtime.Version.parse("27+1");
var b = Runtime.Version.parse("27+1");

// Do not use a == b to check if versions are equal.
// Do not use System.identityHashCode(a) as a version identifier.
// Do not use synchronized (a) as a synchronization strategy.
```

**Use:**

```java
System.out.println(a.equals(b)); // true
```

If a synchronization lock is needed, use a dedicated lock object owned by the application, never a value-based object.

### 13.2. `compareTo` Gives Version Order, Not an Absolute Release Timeline

Different builds may be produced in different environments. A positive `compareTo` result only describes **ordering under the scheme**, without confirming release dates or which patches a vendor deployed.

If you need a real timeline, consult artifact metadata/release notes. If you need a business constraint like "approved up to update 25.0.5," tie it to a specific vendor identifier and update policy.

### 13.3. `equalsIgnoreOptional` Does Not Imply a Hash Key

`equalsIgnoreOptional` ignores `OPT`, yet the object's standard `equals`/`hashCode` still covers the full version string. Do not rely on `equalsIgnoreOptional` alone when storing keys in `HashMap` or `HashSet` if expecting versions differing only in `OPT` to merge.

When a different equivalence key is needed, design a dedicated value object (e.g., fields feature, interim, update, patch, pre, build) and implement equality/hash consistent with the requirement.

## 14. Common Mistakes

**Mistake 1 — Comparing version strings directly with `String.compareTo`.**  
For numeric PREs, lexicographical order and numeric order can differ. `Runtime.Version.compareTo` has its own contract.

**Mistake 2 — Treating `27.0` as the full form of `27`.**  
Not valid modern Java version-number syntax: cannot end with 0.

**Mistake 3 — Searching anywhere in the string for `"ea"` to detect pre-release.**  
`OPT` metadata can contain `ea`. Use `pre()`.

**Mistake 4 — Treating `+9` as update 9.**  
`+9` is the build number; update is the third part of the version number.

**Mistake 5 — Comparing BUILD before PRE or UPDATE.**  
Violates `Runtime.Version.compareTo`. Compare version-number, PRE, BUILD, then OPT.

**Mistake 6 — Assuming `compareToIgnoreOptional` ignores BUILD too.**  
It only ignores `OPT`. BUILD still participates in ordering.

**Mistake 7 — Using `LTS` metadata as a support certificate.**  
Build labels do not establish SLA, licensing, EOL dates, or current security patches.

**Mistake 8 — Treating a version string without PRE as proof of vendor GA.**  
The parser only knows syntax. Verify official artifacts/release notes.

**Mistake 9 — Assuming all invalid inputs throw the same exception type.**  
Malformed strings generally throw `IllegalArgumentException`; `null` input throws `NullPointerException`; overflowing numbers raise `NumberFormatException`.

**Mistake 10 — Using `Runtime.Version` for arbitrary SemVer.**  
Java runtime version syntax does not match all SemVer variants of npm, Maven, or other libraries.

**Mistake 11 — Relying on `==` or `synchronized(version)` locks.**  
`Runtime.Version` is value-based; use value equality and dedicated lock objects.

**Mistake 12 — Testing the parser and claiming the new runtime was tested.**  
`parse("27-ea+5")` does not launch JDK 27 EA. Testing a new runtime requires actually running on that binary.

## 15. Self-Check Questions

**Question 1.** What is the value of `Runtime.Version.parse("27-ea+5").pre()`?  
**Answer:** An `Optional` containing `"ea"`. `build()` contains `5`.

**Question 2.** What does `Runtime.Version.parse("27+1").pre().isEmpty()` mean?  
**Answer:** The string has no pre-release marker; it is not yet proof that a vendor released a corresponding GA artifact.

**Question 3.** Why is `27-ea+5` less than `27+1` under `compareTo`?  
**Answer:** Both have version number `27`, yet pre-release precedes non-PRE versions; BUILD is compared only afterward.

**Question 4.** Comparing `27.0.1+1` with `27+99`, which is greater?  
**Answer:** `27.0.1+1` is greater due to update number 1, even though the base version's build is 99.

**Question 5.** Between `27-2` and `27-10`, which is smaller?  
**Answer:** `27-2` is smaller because both PREs are numeric and compared numerically, not lexicographically.

**Question 6.** Are `25.0.5+8-LTS` and `25.0.5+8-CUSTOM` equal?  
**Answer:** `equals` is `false` because `OPT` differs. `equalsIgnoreOptional` is `true` because the rest matches.

**Question 7.** What will `Runtime.Version.parse("27.0")` do?  
**Answer:** Throw `IllegalArgumentException` because the version number ends with a 0 element.

**Question 8.** Does `Runtime.Version.parse(null)` return `Optional.empty()`?  
**Answer:** No. `parse` returns `Runtime.Version` or throws an exception; `null` throws `NullPointerException`.

**Question 9.** Does `compareToIgnoreOptional` ignore `+BUILD`?  
**Answer:** No. It only ignores the `OPT` metadata part.

**Question 10.** If `Runtime.version().feature() == 27`, can you conclude that runtime is LTS?  
**Answer:** No. The feature number does not represent vendor support lifecycle. Check the release channel and support policy of the binary in use.

## 16. Takeaways

1. `Runtime.Version` is the API for parsing and comparing **Java platform** version strings, present since Java 9 and updated with new accessor names in **Java 10/JEP 322**.
2. Use `feature()`, `interim()`, `update()`, `patch()`, `pre()`, `build()`, `optional()`; avoid deprecated `major/minor/security` accessors in new code.
3. Distinguish **pre-release markers** from **`OPT` metadata**. `27-ea` and `27+-ea` have different meanings.
4. `compareTo` compares **version numbers → PRE → BUILD → OPT** in order. With equal version numbers, a version with PRE is less than one without PRE.
5. **Update** differs from **build** and **patch**. `27.0.1+9` has update 1 and build 9.
6. `compareToIgnoreOptional`/`equalsIgnoreOptional` **only ignore `OPT`**, and should be paired properly to maintain consistent semantics.
7. Test malformed strings for `IllegalArgumentException`, null input for `NullPointerException`, and numbers exceeding `Integer` range for `NumberFormatException` per contract.
8. Testing the parser on fixtures is **not equivalent** to testing a real JDK binary. Runtime testing and maintenance/vendor policies are separate concerns.
9. `Runtime.Version` is a **value-based class**: do not rely on identity, and do not use it as a lock.
10. These principles still apply on current JDKs; Java 17+ sample code accurately illustrates Java 10+ mechanics without requiring preview features.

## Official Reference Documentation Still Applicable

- OpenJDK JEP 322 — **Time-Based Release Versioning**, delivered in JDK 10: https://openjdk.org/jeps/322
- Java SE 26 API — **`Runtime.Version`**, version syntax, `pre/build/optional`, `compareTo`, `compareToIgnoreOptional`, `equalsIgnoreOptional`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html
- Java SE 27 API — **`Runtime.Version`** (verifying contracts remain supported): https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.Version.html
- Java SE 26 API — **`Runtime.version()`**, current runtime: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html
- Oracle Java SE 26 Installation Guide — **Version-String Format**: https://docs.oracle.com/en/java/javase/26/install/version-string-format.html
- Oracle Java SE Support Roadmap — distinguishing feature releases, LTS, and vendor lifecycles: https://www.oracle.com/java/technologies/java-se-support-roadmap.html