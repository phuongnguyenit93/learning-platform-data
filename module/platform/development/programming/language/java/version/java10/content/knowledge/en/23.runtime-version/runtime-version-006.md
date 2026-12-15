# Java 10 — `Runtime.Version.compareTo()` and Version Comparison Rules

## 1. Lesson Objectives

A Java application sometimes needs to check whether the current JDK meets a version threshold, sort a list of runtimes for deployment, pick a newer update, or compare builds within the same release. Comparing plain **strings** like `"17.0.10".compareTo("17.0.2")` is wrong because character comparison does not understand that version components are numeric.

Java provides `java.lang.Runtime.Version` to represent and compare **Java SE/JDK version strings**. The primary method is:

```java
int result = left.compareTo(right);
```

This is a code snippet inside a method, with both variables of type `Runtime.Version`. Result:
- `result < 0`: `left` comes **before** `right` according to version rules;
- `result == 0`: the two versions are equivalent under full comparison;
- `result > 0`: `left` comes **after** `right`.

**Do not assume `compareTo()` always returns exactly `-1`, `0`, or `1`**. The `Comparable` contract only specifies the sign. If you want to print `-1/0/1` in examples, use `Integer.signum(result)`.

This lesson helps you:

1. Understand the history: `Runtime.Version` originated in **Java 9**, while the **FEATURE/INTERIM/UPDATE/PATCH** component naming model and new accessors were clarified in **Java 10** under JEP 322.
2. Understand the structure of `$VNUM`, `$PRE`, `$BUILD`, and `$OPT`.
3. Apply the **exact precedence order** of `compareTo()`, including pre-release, build number, and optional build info.
4. Distinguish `compareTo()` from `compareToIgnoreOptional()`, and `equals()` from `equalsIgnoreOptional()`.
5. Sort accurately and use `TreeSet`/`TreeMap` carefully when a comparator is inconsistent with `equals`.
6. Parse valid strings and reject malformed ones, especially trailing zeros and legacy Java 8-style versions.
7. Write runnable Java programs to test real runtime versions, required thresholds, pre-release data, and build data.

**Special Note:** only use APIs and rules that still apply in modern Java. Avoid the deprecated `major()/minor()/security()` accessors; use `feature()/interim()/update()/patch()` instead.

## 2. Distinguishing JDK Versions from Arbitrary Version Formats

`Runtime.Version` is a **versioning model for the Java SE Platform/JDK**, following the structured versioning defined by the JDK. It is **not** a general Semantic Versioning (SemVer) comparison library, not Maven `ComparableVersion`, and not a tool for comparing arbitrary OS or product release labels.

Meaningful examples in this class:

```text
10
17
17.0.1
17.0.10+7
17.0.10+7-LTS
21-ea+12
21+-vendor
```

**Do not assume** arbitrary product strings like `1.8.0_202`, `v21.0.1`, `21.0.0`, or `21.0.1-rc.1+meta` are accepted by `Runtime.Version.parse` or carry equivalent JDK version semantics.

### 2.1. Why Is a Dedicated API Needed?

Pure string comparison can produce wrong results:

```java
boolean wrong =
        "17.0.10".compareTo("17.0.2") < 0; // true

boolean correct =
        Runtime.Version.parse("17.0.10")
            .compareTo(Runtime.Version.parse("17.0.2")) > 0; // true
```

This is a snippet placed inside a method. `String.compareTo` compares lexicographically: `'1'` in `"10"` comes before `'2'`, so the string `"17.0.10"` is less than `"17.0.2"`. `Runtime.Version` understands each numeric component, so `10 > 2`.

Additionally, markers like `ea` (*early access*), build `+7`, and `-LTS` info all have dedicated comparison rules; they cannot be handled properly via `split("\\.")` followed by text comparison of the remainder.

## 3. Java 9 and Java 10 Context

The `Runtime.Version` class and `Runtime.Version.parse(String)` were introduced alongside the JDK 9 version-string scheme (JEP 223). Java 10 refined this into a time-based release model (JEP 322), renaming the leading numbers to:

```text
$FEATURE.$INTERIM.$UPDATE.$PATCH
```

| Component | Meaning in Java 10+ Model | API |
|---|---|---|
| `FEATURE` | Number incremented on each feature release | `feature()` |
| `INTERIM` | Number for interim releases, typically 0 under the six-month schedule | `interim()` |
| `UPDATE` | Number incremented on update releases | `update()` |
| `PATCH` | Number for emergency patch releases | `patch()` |
| Fifth element onward | May be reserved for downstream implementor-specific patches | `version()` |

For example, `17.0.10` has `FEATURE=17`, `INTERIM=0`, `UPDATE=10`, and `PATCH=0` because the last component is absent from the string. `patch()` returns 0 when absent.

APIs like `major()`, `minor()`, and `security()` were kept for compatibility yet **deprecated in Java 10**, because the old names no longer reflected the release standard. In new code, read `feature()`, `interim()`, `update()`, and `patch()`.

**Important:** `Runtime.Version` has existed since Java 9; this lesson does not claim Java 10 invented `compareTo()`. Its significance in the Java 10 scope is understanding the refined version model and applying `compareTo` with the right components.

## 4. Structure of a Valid Version String

According to the Javadoc, a version string consists of a **version number** and optional parts:

```text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+- $OPT)  // see note below
```

The last line in the schematic includes a space to make the tokens easy to see. **The actual syntax without whitespace** for optional-metadata-only is `$VNUM+-$OPT`, e.g., `17+-vendor`.

In practice:

```text
17.0.10+7-LTS
|_____| | |___|
 VNUM  |  OPT = LTS
        BUILD = 7

21-ea+12
|_||_||_|
VNUM PRE BUILD

21+-vendor
|_|  |_____|
VNUM   OPT (no BUILD)
```

### 4.1. `$VNUM` — Dot-Separated Sequence of Numbers

A version number is a **non-empty** sequence of non-negative integers separated by dots:
- The first element **cannot be 0**;
- Numbers with **leading zeros** like `01` are disallowed;
- **The last element cannot be 0**;
- Intermediate 0s are allowed when needed to reach subsequent components.

Examples:

| String | Valid? | Explanation |
|---|---|---|
| `17` | Yes | FEATURE only |
| `17.0.1` | Yes | INTERIM=0, UPDATE=1 |
| `17.0.10` | Yes | UPDATE=10 |
| `17.0.10.1` | Yes | PATCH=1 |
| `17.0` | **No** | Last element is 0 |
| `17.0.0` | **No** | Last element is 0 |
| `17.01` | **No** | Leading zero |
| `0` | **No** | FEATURE must start non-zero |
| `17.0.0.1` | Yes | Zeros are in the middle, PATCH=1 |

Do not construct `17.0.0` out of SemVer habit, because the JDK version scheme requires **omitting trailing zero components**. This is a critical distinction when writing parsers or accepting versions from configuration.

### 4.2. `$PRE` — Pre-Release Identifier

`$PRE` is commonly `ea` (early access) or `internal`, though the syntax permits alphanumeric characters per Javadoc. Examples:

```text
21-ea
21-ea+12
21-2
21-10
```

`21-ea` comes **before** the non-PRE release `21`. The numbers `2` and `10` in PRE are compared **numerically**. Pre-release comparison is **not** simply calling `String.compareTo` in every case.

### 4.3. `$BUILD` — Build Number

`$BUILD` is a non-negative build number; for example:

```text
21+1
21+12
21-ea+12
21.0.1+10
```

Given the same numeric version and PRE, a higher build sorts after a lower build. When **only one side has BUILD**, the side with BUILD is considered **greater** than the side without BUILD under `compareTo`.

This is an easy point of confusion with **SemVer 2.0**: SemVer generally ignores build metadata for precedence, whereas `Runtime.Version.compareTo` **does compare BUILD**.

### 4.4. `$OPT` — Additional Build Information

`$OPT` is additional identifying info such as `LTS`, `vendor`, or implementor build labels:

```text
17.0.10+7-LTS
17.0.10+7-Vendor
17+-vendor
```

`optional()` returns the corresponding `Optional<String>`. `OPT` is compared **lexicographically** when using `compareTo()` and all preceding components are equal.

Understand that `LTS` in `OPT` is a **label**, not an automatic guarantee that the running binary holds a long-term support contract or vendor security updates. Support entitlement and product lifecycle must be verified per vendor/distribution.

## 5. `compareTo()` Rules — Precedence from Highest to Lowest

Under the `Runtime.Version.compareTo(Runtime.Version)` contract, comparison order is:

1. **Numeric component sequence (`VNUM`)**;
2. **Pre-release identifier (`PRE`)**;
3. **Build number (`BUILD`)**;
4. **Additional build info (`OPT`)**.

Once the **first differing** component is found, the result is decided right there. Later parts **cannot override** a difference in a higher-precedence part.

| Precedence | Example Pair | Result | Reason |
|---|---|---|---|
| 1 — VNUM | `17.0.2` vs `17.0.10` | `17.0.2 < 17.0.10` | Numeric comparison of 2 and 10 |
| 1 — VNUM | `17+999` vs `17.0.1` | `17+999 < 17.0.1` | Update 1 takes precedence over BUILD 999 |
| 2 — PRE | `17-ea` vs `17` | `17-ea < 17` | Having PRE is less than GA without PRE |
| 2 — PRE | `17-2` vs `17-10` | `17-2 < 17-10` | All-digit PRE is compared numerically |
| 2 — PRE | `17-10` vs `17-ea` | `17-10 < 17-ea` | Numeric PRE is less than non-numeric PRE |
| 3 — BUILD | `17` vs `17+1` | `17 < 17+1` | Absent BUILD is less than present BUILD |
| 3 — BUILD | `17+1` vs `17+2` | `17+1 < 17+2` | BUILD is compared numerically |
| 4 — OPT | `17+1` vs `17+1-LTS` | `17+1 < 17+1-LTS` | Absent OPT is less than present OPT |
| 4 — OPT | `17+1-LTS` vs `17+1-vendor` | `17+1-LTS < 17+1-vendor` | OPT is compared lexicographically, case-sensitively |

These conclusions describe **ordering under JDK version string structure**, not the safety, security, or recommended adoption of individual binaries. For instance, one `LTS` label sorting lexicographically higher than another **does not mean** that binary is better supported.

### 5.1. Comparing `VNUM` Numeric Components

Numeric components are compared position by position **from left to right**. Example:

```text
17.0.2  <  17.0.10
      2 <       10

17.0.10 < 17.1
    0   <    1      (INTERIM decides before UPDATE)
```

If one sequence is shorter than another, the missing components of the shorter sequence are treated as **less than** the corresponding components of the longer sequence, per the Javadoc.

**Do not append trailing zeros** to "pretty-print" before parsing; the JDK version scheme forbids `17.0` and `17.0.0`. If you want four fixed fields for other logic, read `feature()`/`interim()`/`update()`/`patch()` after valid parsing.

### 5.2. Comparing `PRE`

There are four cases:

1. One version has `PRE`, the other does not: the version **with PRE is smaller**.
2. Both PREs contain only digits: compared **numerically**.
3. One numeric PRE, one non-numeric PRE: the **numeric PRE is smaller**.
4. Both non-numeric: compared **lexicographically**.

This ordering does not match semantic orderings for arbitrary `alpha < beta < rc` labels in SemVer. If an application needs independent rules like `alpha < beta < rc` for product versions, `Runtime.Version` may not be the right tool.

### 5.3. Comparing `BUILD`

If preceding parts are equal:
- Absent BUILD < present BUILD;
- Both have BUILD → compare build numbers numerically;
- Do not assume `+999` can make a lower `VNUM` surpass a higher `VNUM`.

For example, `17+999` is still less than `17.0.1` even though 999 > 1, because **`VNUM` is compared before BUILD**.

### 5.4. Comparing `OPT`

If `VNUM`, `PRE`, and `BUILD` are equal:
- Absent OPT < present OPT;
- Two OPT strings are compared **lexicographically**;
- `compareToIgnoreOptional()` **ignores only the OPT field**, not BUILD.

Example:

```text
17.0.10+7-LTS
17.0.10+7-Vendor
```

`compareTo` distinguishes the two versions due to differing `OPT`. `compareToIgnoreOptional` returns 0 because the only structural difference was ignored.

## 6. Complete Program 1 — Testing Every Comparison Rule

Save the file **`VersionOrderDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public class VersionOrderDemo {

    // Print -1, 0, +1; independent of the absolute magnitude of compareTo().
    static int sign(String left, String right) {
        return Integer.signum(Runtime.Version.parse(left)
                .compareTo(Runtime.Version.parse(right)));
    }

    public static void main(String[] args) {
        System.out.println("numeric=" +
                sign("17.0.2", "17.0.10"));
        System.out.println("preVsGA=" +
                sign("17-ea", "17"));
        System.out.println("numericPre=" +
                sign("17-2", "17-10"));
        System.out.println("numericVsAlphaPre=" +
                sign("17-10", "17-ea"));
        System.out.println("buildAbsent=" +
                sign("17", "17+1"));
        System.out.println("optionalAbsent=" +
                sign("17+1", "17+1-LTS"));
        System.out.println("versionBeforeBuild=" +
                sign("17.0.1", "17+999"));
        System.out.println("optionalLexical=" +
                sign("17+1-LTS", "17+1-vendor"));

        var versions = new ArrayList<Runtime.Version>();

        for (String text : List.of(
                "18", "17.0.1", "17+1-LTS", "17", "17+1",
                "17-ea", "17+-vendor")) {
            versions.add(Runtime.Version.parse(text));
        }

        versions.sort(Comparator.naturalOrder());
        System.out.println("sorted=" + versions);
    }
}
```

Compile and run with a JDK supporting target Java 10:

```bash
javac --release 10 VersionOrderDemo.java
java VersionOrderDemo
```

Or in a Java 17+ project:

```bash
javac --release 17 VersionOrderDemo.java
java VersionOrderDemo
```

**Exact verified stdout:**

```text
numeric=-1
preVsGA=-1
numericPre=-1
numericVsAlphaPre=-1
buildAbsent=-1
optionalAbsent=-1
versionBeforeBuild=1
optionalLexical=-1
sorted=[17-ea, 17, 17+-vendor, 17+1, 17+1-LTS, 17.0.1, 18]
```

### 6.1. Reading the Output

- `numeric=-1`: update 2 precedes update 10, even though `String.compareTo` would get it wrong.
- `preVsGA=-1`: `17-ea` comes before `17` without PRE.
- `numericPre=-1`: identifier `2` is less than `10` numerically.
- `numericVsAlphaPre=-1`: all-digit identifier precedes alphabetic identifier `ea`.
- `buildAbsent=-1`: `17` precedes `17+1` under full comparison.
- `optionalAbsent=-1`: `17+1` precedes `17+1-LTS`.
- `versionBeforeBuild=1`: `17.0.1` is **greater** than `17+999`; `VNUM` order decides before BUILD.
- `optionalLexical=-1`: `LTS` precedes `vendor` in lexical ordering.
- `sorted` shows the **overall** result on a set containing varied PRE, OPT, BUILD, and UPDATE values.

**Why is `17+-vendor` in the list?** This is valid syntax for having **OPT without BUILD**. It comes after `17` (due to OPT), yet before `17+1` (due to having no BUILD). Do not confuse `17+-vendor` with `17-ea`: the `+` character has a distinct structural meaning.

## 7. What Exactly Does `compareToIgnoreOptional()` Ignore?

The method:

```java
int result = left.compareToIgnoreOptional(right);
```

ignores **the `$OPT` component**, i.e., the additional build info string from `optional()`. It **still compares**:
- The `VNUM` sequence;
- `PRE`;
- **The BUILD number**.

Examples:

| Left | Right | `compareTo` | `compareToIgnoreOptional` |
|---|---|---|---|
| `17+7-LTS` | `17+7-Vendor` | Non-zero | **0** |
| `17+7-LTS` | `17+8-Vendor` | Less than 0 | Less than 0 |
| `17-ea+7-LTS` | `17+7-LTS` | Less than 0 | Less than 0 |
| `17+-foo` | `17` | Greater than 0 | **0** |
| `17.0.1+7-LTS` | `17+7-LTS` | Greater than 0 | Greater than 0 |

**Do not misunderstand** `compareToIgnoreOptional()` as "compare FEATURE only," "ignore all builds," or "ignore pre-release." `Optional` here refers to the `$OPT` component, not `java.util.Optional` or all optional parts of the string.

### 7.1. When to Use It?

- Comparing two JDKs that share the same version number, PRE, and BUILD, differing only in vendor label;
- Sorting releases under a contract that **does not care about extra build labels**;
- Matching an approved version threshold without letting `$OPT` create a difference.

Conversely, if you manage installations from multiple vendors and need to distinguish full build metadata for auditing or rollback, `compareTo()` may be more appropriate.

**Important:** both methods only provide a **technical ordering**. They do not determine which binary is safer, truly has LTS support, has backported security patches, or is compatible with a given library.

## 8. `equals()` and `equalsIgnoreOptional()`

The corresponding equality method pair:

```java
boolean exact = left.equals(right);
boolean withoutOptional = left.equalsIgnoreOptional(right);
```

- `equals` distinguishes full versions, including `$OPT`;
- `equalsIgnoreOptional` treats two versions as equal when ignoring `$OPT`;
- `compareTo` and `equals` should be used under the **same policy**;
- `compareToIgnoreOptional` and `equalsIgnoreOptional` form a consistent pair.

**Do not** infer from `equalsIgnoreOptional` that two instances necessarily have equal hash codes. `hashCode()` follows full `equals`, not custom comparisons that omit metadata.

### 8.1. Important Rule for `TreeSet` and `TreeMap`

For ordered collections such as `TreeSet` and `TreeMap`, the **comparator determines equivalence of keys/elements**. If you supply the comparator `Runtime.Version::compareToIgnoreOptional`, versions differing only in `$OPT` will **be treated as duplicates** in those collections.

This might be the desired requirement (coalescing vendor labels), or it might drop records that needed separate tracking.

For `HashSet`/`HashMap`, key uniqueness is based on `equals` and `hashCode`, so there is **no** automatic mechanism to ignore `$OPT` simply because you called `equalsIgnoreOptional` elsewhere. Do not mix policies across collection types without understanding the consequences.

## 9. Complete Program 2 — Equality, BUILD/OPT, and Sorted Sets

Save the file **`VersionOptionalDemo.java`**:

```java
import java.util.Comparator;
import java.util.TreeSet;

public class VersionOptionalDemo {
    public static void main(String[] args) {
        Runtime.Version a =
                Runtime.Version.parse("17.0.10+7-LTS");
        Runtime.Version b =
                Runtime.Version.parse("17.0.10+7-Vendor");

        System.out.println("fullCompare=" +
                Integer.signum(a.compareTo(b)));
        System.out.println("ignoreOptionalCompare=" +
                Integer.signum(a.compareToIgnoreOptional(b)));
        System.out.println("fullEquals=" + a.equals(b));
        System.out.println("ignoreOptionalEquals=" +
                a.equalsIgnoreOptional(b));

        System.out.println("feature=" + a.feature());
        System.out.println("interim=" + a.interim());
        System.out.println("update=" + a.update());
        System.out.println("patch=" + a.patch());
        System.out.println("versionComponents=" + a.version());
        System.out.println("prePresent=" + a.pre().isPresent());
        System.out.println("build=" + a.build().orElse(-1));
        System.out.println("optional=" +
                a.optional().orElse("none"));

        var natural = new TreeSet<Runtime.Version>();
        natural.add(a);
        natural.add(b);

        var ignoringOptional = new TreeSet<Runtime.Version>(
                Runtime.Version::compareToIgnoreOptional);
        ignoringOptional.add(a);
        ignoringOptional.add(b);

        System.out.println("naturalSetSize=" + natural.size());
        System.out.println("ignoreOptionalSetSize=" +
                ignoringOptional.size());

        System.out.println("runtimeApiFeatureAtLeast10=" +
                (Runtime.version().feature() >= 10));
    }
}
```

Commands:

```bash
javac --release 10 VersionOptionalDemo.java
java VersionOptionalDemo
```

**Stdout on modern JDK with FEATURE at least 10:**

```text
fullCompare=-1
ignoreOptionalCompare=0
fullEquals=false
ignoreOptionalEquals=true
feature=17
interim=0
update=10
patch=0
versionComponents=[17, 0, 10]
prePresent=false
build=7
optional=LTS
naturalSetSize=2
ignoreOptionalSetSize=1
runtimeApiFeatureAtLeast10=true
```

The final line depends on the **running runtime**; on Java 10 or newer, it is `true`. If running on another JDK that does not meet a requirement, code should handle actual requirements; do not treat the parsed 17 in the example as the JVM's real version.

### 9.1. Explanation of Equality Output

- `a` and `b` share `17.0.10`, share BUILD `7`, and differ only in OPT `LTS` vs `Vendor`.
- `compareTo`: `LTS` is less than `Vendor` in lexical ordering, so `fullCompare=-1`.
- `compareToIgnoreOptional`: ignores the OPT difference, so it equals 0.
- `equals`: `false` because the full versions differ.
- `equalsIgnoreOptional`: `true` because they match when ignoring OPT.

### 9.2. Explanation of Getters

- `feature=17` is the first part;
- `interim=0` is the second part;
- `update=10` is the third part;
- `patch=0` because there is no patch element;
- `versionComponents=[17, 0, 10]` is the sequence **actually present in the version number**, without appending a trailing zero as a fourth element.
- `prePresent=false` because there is no `-ea` or other pre-release identifier.
- `build=7` is the number read via `Optional<Integer>`;
- `optional=LTS` is the metadata string read via `Optional<String>`.

`version()` returns an **unmodifiable** `List<Integer>`. Do not mutate that list directly to change the version; create/parse a new `Runtime.Version` from a valid version string if needed.

### 9.3. Why Does TreeSet Have Only One Element?

`naturalSetSize=2`: under full `compareTo`, the two values differ.

`ignoreOptionalSetSize=1`: the comparator treats them as equal when differing only in OPT; `TreeSet` retains one representative element. **Do not consider this a Java bug**. It is the consequence of choosing an ordering equivalent to `equalsIgnoreOptional`, which is **not consistent** with full `equals`.

If the application tracks multiple vendor builds and must not lose any, keep natural `compareTo` or an explicit key containing vendor/build metadata. If the application only wants one representative per base release/build, define a clear selection policy and report duplicates intentionally rather than silently relying on insertion order.

### 9.4. Why Avoid Hashing Based on `equalsIgnoreOptional`?

A hash key must use a consistent equality/hash policy. `Runtime.Version.hashCode()` is designed for full `equals`. If you need lookup by version **ignoring OPT**, define a separate canonical key reflecting VNUM/PRE/BUILD or an appropriate comparator/collection, instead of expecting `HashSet` to use `equalsIgnoreOptional` automatically.

## 10. Parsing and Validating Versions Before Comparison

API:

```java
Runtime.Version version = Runtime.Version.parse(text);
```

`parse` requires a string matching the JDK version format. If invalid, it throws `IllegalArgumentException`. When input is `null`, handle `NullPointerException` per API/library contract instead of letting unvalidated input pass through.

Common errors:

1. **Trailing 0:** `17.0`, `17.0.0` are invalid.
2. **Legacy Java 8 naming:** `1.8.0_202` is not a JEP 322-style string.
3. **Arbitrary letter prefixes:** `v17.0.10` is not automatically a JDK version string.
4. **Malformed build/metadata:** `+BUILD` must be a valid number; not every SemVer `+metadata` string works directly.
5. **Overly large / unparseable numbers:** elements have API representation limits; report configuration errors instead of coercing to an arbitrary number.
6. **Using `split("\\.")` to parse everything:** fails on `-ea`, `+7`, or `-LTS`.

### 10.1. Do Not Turn Invalid Data into a Fake Version

Anti-pattern example:

```java
try {
    return Runtime.Version.parse(configuredVersion);
} catch (IllegalArgumentException ignored) {
    return Runtime.Version.parse("1");
}
```

This is a snippet assuming a method returning `Runtime.Version`. If a configuration error is serious, falling back to `1` hides the cause and causes compatibility checks to misbehave. Report clearly which input was invalid and require configuration in an actually accepted version scheme.

If a system must support legacy `1.8.0_202` as well, build a **conversion adapter tested with explicit rules** or use a version parser supporting that format, rather than forcing `Runtime.Version.parse` to understand everything.

## 11. Complete Program 3 — Testing Parsing and Minimum Thresholds

Save the file **`VersionValidationDemo.java`**:

```java
import java.util.List;

public class VersionValidationDemo {

    static boolean valid(String text) {
        try {
            Runtime.Version.parse(text);
            return true;
        } catch (IllegalArgumentException exception) {
            return false;
        }
    }

    static boolean minimum(
            Runtime.Version current,
            Runtime.Version required) {
        return current.compareToIgnoreOptional(required) >= 0;
    }

    public static void main(String[] args) {
        System.out.println("valid17Update=" +
                valid("17.0.10+7"));
        System.out.println("valid17Ea=" +
                valid("17-ea+3"));
        System.out.println("trailingZeroRejected=" +
                !valid("17.0"));
        System.out.println("allTrailingZeroRejected=" +
                !valid("17.0.0"));
        System.out.println("legacyFormatRejected=" +
                !valid("1.8.0_202"));

        var required = Runtime.Version.parse("17");
        System.out.println("eaBelowGa=" +
                !minimum(Runtime.Version.parse("17-ea"),
                         required));
        System.out.println("updateAboveGa=" +
                minimum(Runtime.Version.parse("17.0.10+7-LTS"),
                        required));
        System.out.println("stable17=" +
                minimum(Runtime.Version.parse("17"), required));

        List<String> original = List.of(
                "17.0.2", "17.0.10", "17-ea");
        System.out.println("stringCompareWrong=" +
                ("17.0.10".compareTo("17.0.2") < 0));
        System.out.println("versionCompareCorrect=" +
                (Runtime.Version.parse("17.0.10")
                    .compareTo(Runtime.Version.parse("17.0.2")) > 0));
    }
}
```

```bash
javac --release 10 VersionValidationDemo.java
java VersionValidationDemo
```

**Exact stdout:**

```text
valid17Update=true
valid17Ea=true
trailingZeroRejected=true
allTrailingZeroRejected=true
legacyFormatRejected=true
eaBelowGa=true
updateAboveGa=true
stable17=true
stringCompareWrong=true
versionCompareCorrect=true
```

### 11.1. Meaning

- `valid17Update=true` because `17.0.10+7` is properly formatted.
- `valid17Ea=true` because `17-ea+3` has syntactically valid pre-release and build.
- `trailingZeroRejected=true`, `allTrailingZeroRejected=true` because `17.0` and `17.0.0` violate `VNUM` rules.
- `legacyFormatRejected=true` because `1.8.0_202` is an old Java version format, not a JDK 10+ `VSTR`.
- `eaBelowGa=true` because `17-ea` has PRE, sorting before `17` without PRE.
- `updateAboveGa=true` and `stable17=true` because those versions are not below the `17` threshold.
- The last two lines highlight the string-comparison mistake and how `Runtime.Version` handles numeric components properly.

### 11.2. When to Use `minimum(...)` as Shown?

The `minimum` function is a policy example: checking **full release order while ignoring OPT labels**. It works when the system has an exact threshold such as `17.0.10+7` and does not care about extra label strings.

However, if the requirement is **"JDK feature 17 or newer to use a Java API"**, then checking:

```java
boolean featureAtLeast17 =
        Runtime.version().feature() >= 17;
```

is clearer because it states the **FEATURE** condition directly. Still, consider preview APIs, module presence, early-access support policy, and true software requirements: the FEATURE number does **not** guarantee every optional feature, native component, or vendor capability is installed.

If the requirement is **not to run on an early-access release of that same FEATURE**, add a release-policy check based on `pre()` and compare against the corresponding GA threshold. `Runtime.version().feature() >= 17` can be true on `17-ea`, yet `17-ea` sorts **before** `17` under `compareTo`.

## 12. `Runtime.version()` Differs from `Runtime.Version.parse(...)`

`Runtime.Version.parse("17")` creates an object representing the **supplied string**, independent of whichever JVM is running.

`Runtime.version()` returns the version **of the current Java runtime**. Example:

```java
Runtime.Version actualRuntime = Runtime.version();
System.out.println(actualRuntime.feature());
```

This is a standalone code snippet inside a method. **Do not hardcode stdout** because the result must match the machine's actual JDK.

Use cases:
- Intentional feature gating;
- Logging runtime diagnostics to aid incident investigation;
- Checking the program's minimum threshold;
- Selecting code paths when genuinely supporting multiple JDKs.

**Note:** `javac --release 10` affects the API/language target at **compile time**; it does not make a program running on JDK 24 report `Runtime.version().feature() == 10`. Compilation target 10 and actual runtime are two separate things.

Distinguish:
- **Build target:** language/API version permitted by the compiler.
- **Runtime version:** actual JVM executing the bytecode.
- **Dependency requirements:** external libraries/modules requiring specific versions and capabilities.

Do not use any one of the three to infer the other two without verification.

## 13. Sorting Versions and Selecting the Latest

`Runtime.Version` implements `Comparable<Runtime.Version>`, so you can use:

```java
var versions = new java.util.ArrayList<Runtime.Version>();
versions.add(Runtime.Version.parse("17.0.2"));
versions.add(Runtime.Version.parse("17.0.10"));
versions.add(Runtime.Version.parse("17-ea"));

versions.sort(java.util.Comparator.naturalOrder());
```

This is a snippet inside a method. Under the natural comparator, the list becomes `[17-ea, 17.0.2, 17.0.10]`, because `PRE` and UPDATE are compared in the proper order.

When grabbing the last element of the sorted list, clarify what "latest" means:
- Greatest by **version ordering**;
- Or **the version with the newest backported security patches**;
- Or **a vendor-supported release**;
- Or **the newest build on the same LTS branch**.

`compareTo` only answers the first question. It **does not** read security data, actual release dates, vendor policies, or support status.

### 13.1. Comparator Notes in Map/Set

`TreeSet<Runtime.Version>` uses its comparator to determine duplicate elements. If you use:

```java
var set = new java.util.TreeSet<Runtime.Version>(
        Runtime.Version::compareToIgnoreOptional);
```

two versions differing only in OPT may be treated as one. The same holds for `TreeMap`: keys for which the comparator returns 0 are considered equivalent keys, risking overwriting entries.

If you need both to preserve all vendor builds and to group by VNUM/PRE/BUILD:
- Keep the full version as the primary key;
- Use a separate **group key** for the ignore-OPT policy;
- Or use a domain-appropriate `Map<GroupKey, List<BuildInfo>>` structure.

Do not rely on arbitrary insertion order to pick a representative. If a single version is needed, define an explicit vendor/build priority policy.

### 13.2. Do Not Use `compareTo` as a Vendor Identification ID

Two binaries with identical version number/build strings can still be packaged by different vendors and contain different components. `Runtime.Version` does not hold all metadata about vendor, OS, architecture, build flags, or modules. When managing installations, record the additional necessary info; version ordering is only one piece of identity.

## 14. Why Is SemVer Not Completely Identical to Java Runtime.Version?

Even though both have numeric parts, pre-release, and metadata, **the rules are not completely identical**:

| Aspect | `Runtime.Version` for JDK | SemVer 2.0 |
|---|---|---|
| Main numbers | `FEATURE.INTERIM.UPDATE.PATCH` and possibly more than four components | `MAJOR.MINOR.PATCH` |
| Trailing zeros | Disallows `17.0`, `17.0.0` as valid `VNUM` | SemVer requires all three main numbers, e.g., `17.0.0` |
| Pre-release | PRE is a single identifier; numeric compares numerically, numeric < non-numeric | Has dot-separated pre-release identifiers with distinct rules |
| Build | `+BUILD` is **numeric** and compared in `compareTo` | Build metadata after `+` does not affect precedence |
| Optional metadata | `$OPT` can follow build or take form `+-OPT` | Build metadata differs in syntax and semantics |
| Purpose | Java SE/JDK version strings | Product/software versioning under SemVer |

Therefore, you should not parse arbitrary `"1.2.3-rc.1+meta"` strings with `Runtime.Version.parse` or apply this comparator to arbitrary dependency versions.

In particular, in SemVer `1.2.3+build.7` and `1.2.3+build.8` have **equal precedence**. In `Runtime.Version`, `17+7` and `17+8` **have different ordering**, because BUILD is a compared number.

**Right tool for the right version scheme:** use `Runtime.Version` for standard JDK strings, and use the comparator/version library defined for Maven/Gradle/SemVer or product versioning when that is the requirement.

## 15. Edge Cases to Verify

### 15.1. `null` and Exceptions

`compareTo(null)` or `compareToIgnoreOptional(null)` throws `NullPointerException` per Javadoc. Do not treat null as a lowest version or empty string unless the application has defined an explicit rule.

Example inside a method:

```java
Runtime.Version current = Runtime.version();
if (requiredVersion == null) {
    throw new IllegalArgumentException("requiredVersion is missing");
}
boolean compatible =
        current.compareToIgnoreOptional(requiredVersion) >= 0;
```

This snippet assumes `requiredVersion` is of type `Runtime.Version`. Validating inputs before calling yields clearer business error messages.

### 15.2. Return Value of `compareTo()`

Do not write:

```java
if (a.compareTo(b) == 1) {
    // Wrong if assuming +1 covers every "greater" case.
}
```

Replace with:

```java
if (a.compareTo(b) > 0) {
    // a comes after b under version ordering.
}
```

These snippets assume `a` and `b` are `Runtime.Version`. If you need a fixed number for tests/demos, use `Integer.signum(a.compareTo(b))`.

### 15.3. Pre-Release Is Not GA

`17-ea` is less than `17`, even though both have `feature() == 17`. If the system disallows EA, check `pre()` or compare against the policy's GA threshold.

### 15.4. Build Number Is a Number, Not a Security Update

`17+40` is not automatically "safer than" `17.0.10+7` merely because build 40 is larger than 7. `VNUM` is compared first. Build numbers typically describe builds within a release series; assessing CVEs, backports, and security patches requires separate vendor/distribution data.

### 15.5. `LTS` and OPT Strings Are Not Support Verification

`optional().orElse("none")` may return `LTS`. Do not rely on that string alone to determine support contracts, licensing, or update cadence, as vendors may format metadata differently.

### 15.6. Version Is a Value-Based Class

`Runtime.Version` is described in the Javadoc as **value-based**. Do not use identity-sensitive operations like `==` in place of `equals`, do not synchronize with `synchronized(version)`, and do not rely on `System.identityHashCode(version)`. Use the comparison/equality methods provided by the API.

## 16. Testing the Comparison Rules

A proper test suite should cover **every precedence tier**:

| Case | What to Assert |
|---|---|
| Numeric update `17.0.2` vs `17.0.10` | Negative result |
| PRE vs GA `17-ea` vs `17` | Negative result |
| PRE numeric `17-2` vs `17-10` | Negative result |
| PRE numeric vs alpha `17-10` vs `17-ea` | Negative result |
| BUILD absent vs present | `17 < 17+1` |
| OPT absent vs present | `17+1 < 17+1-LTS` |
| VNUM dominates build | `17.0.1 > 17+999` |
| Full vs ignore OPT | One non-zero, one zero |
| `equals` vs `equalsIgnoreOptional` | Differ when only OPT differs |
| Invalid trailing zeros | `parse("17.0")` throws `IllegalArgumentException` |
| Legacy format | `parse("1.8.0_202")` is rejected |
| Null compare | `compareTo(null)` throws `NullPointerException` |
| Sorted collection | Ignore-OPT comparator can collapse keys |

### 16.1. Pure Java Tests, Without JUnit

Example sign-checking method (snippet inside a class):

```java
static void assertLess(String a, String b) {
    var left = Runtime.Version.parse(a);
    var right = Runtime.Version.parse(b);
    if (left.compareTo(right) >= 0) {
        throw new AssertionError(a + " must be before " + b);
    }
}
```

Calls:

```java
assertLess("17.0.2", "17.0.10");
assertLess("17-ea", "17");
assertLess("17+1", "17+1-LTS");
```

This is a snippet to place inside a class along with the method; not a standalone file. With JUnit 5, you can use `assertTrue(left.compareTo(right) < 0)`, `assertEquals(0, left.compareToIgnoreOptional(right))`, or `assertThrows(IllegalArgumentException.class, () -> Runtime.Version.parse("17.0"))`.

Do not assert **the exact message string** of default exceptions, as that is not guaranteed to remain unchanged across all JDK releases.

### 16.2. Testing Comparator Consistency

If you write a custom comparator prioritizing vendor labels, pre-releases, or capabilities, test:
- Antisymmetry of sign;
- Transitivity;
- Equivalence rules;
- No reliance on mutable data;
- Whether or not it is consistent with `equals` if used in sorted sets/maps.

If a comparator returns 0 for two objects that `equals` distinguishes, intentionally accept the effect in `TreeSet/TreeMap` or use a different key.

## 17. Common Mistakes and Fixes

| Mistake | Correct Practice |
|---|---|
| Comparing `"17.0.10"` and `"17.0.2"` with `String.compareTo` | Parse and use `Runtime.Version.compareTo` |
| Thinking `compareTo` only returns `-1/0/1` | Check `<0`/`==0`/`>0` or use `Integer.signum` |
| Assuming `17-ea` equals `17` due to same FEATURE | PRE comes before GA; do a full comparison |
| Thinking numeric PRE `10` is less than `2` alphabetically | All-digit PRE compares numerically |
| Thinking `+BUILD` does not affect order like SemVer | BUILD is compared, after VNUM and PRE |
| Thinking `compareToIgnoreOptional` ignores BUILD too | Only ignores OPT; still compares BUILD |
| Thinking `17.0` or `17.0.0` is valid format | No. VNUM forbids trailing zeros |
| Parsing `1.8.0_202` as Java 10+ VSTR | Need an adapter or dedicated parser for legacy versions |
| Using `major()/minor()/security()` in new code | Use `feature()/interim()/update()/patch()` |
| Putting ignore-OPT in `TreeSet` without noticing count drops | Choose comparator/key per explicit policy |
| Using `equalsIgnoreOptional` expecting `HashSet` to ignore OPT too | Hash-based collections use full `equals/hashCode` |
| Treating `LTS` in OPT as guaranteed real support | Verify vendor/support policy outside the string |
| Using `feature() >= 17` and assuming it is definitely GA | Check `pre()` if EA is disallowed |
| Treating a higher BUILD number as a newer security patch | Compare VNUM first; security requires separate data |
| Using `Runtime.Version` for arbitrary SemVer | Pick parser/comparator matching the version scheme |
| Using `==` with `Runtime.Version` | Value-based class; use `equals` or comparator |
| Calling `Runtime.version()` expecting it to depend on `javac --release` | It is the **running** JVM version, not compile target |

## 18. Code Review Checklist

- [ ] Is the data truly a JDK/Java SE version string under JEP 322?
- [ ] Is `Runtime.Version.parse` used instead of plain String comparison?
- [ ] Is `IllegalArgumentException` handled for malformed input?
- [ ] Is null checked if data comes from config/HTTP?
- [ ] Are FEATURE, INTERIM, UPDATE, PATCH, and build parts distinguished?
- [ ] Are deprecated accessors `major/minor/security` avoided?
- [ ] Is it understood that `PRE` precedes non-PRE releases?
- [ ] Is numeric ordering used for numeric sequences and numeric PRE?
- [ ] Is BUILD compared after PRE rather than ignored?
- [ ] When using `compareToIgnoreOptional`, is it explicitly noted that only OPT is ignored?
- [ ] When used as keys in `TreeSet`/`TreeMap`, could the comparator merge builds from different vendors?
- [ ] Does the equality policy match the chosen comparator?
- [ ] If checking a FEATURE threshold, is `feature()` clearer and more appropriate?
- [ ] Is early-access checked when policy requires GA?
- [ ] Is the actual runtime version distinguished from build target and config-parsed versions?
- [ ] Is reliance on the `LTS` label to assert support/security avoided?
- [ ] Do tests cover trailing zeros, pre-release, build, optional, and numeric ordering?

Constructive review suggestion:

> "This logic compares `String`s, so `17.0.10` can rank lower than `17.0.2`. Use `Runtime.Version.parse` and `compareTo`; if you want to disregard vendor labels in OPT, use `compareToIgnoreOptional` deliberately."

Another comment:

> "`compareToIgnoreOptional` is used in `TreeSet`, so two JDKs differing only by `-LTS`/`-Vendor` will be treated as the same key. If both builds must be tracked, keep the full comparator or add a vendor key."

Avoid suggesting:

> "Just split the string at the plus sign and compare lexicographically for simplicity."

That drops BUILD, misinterprets PRE, and breaks numeric ordering.

## 19. Exercises with Answers

**Question 1.** Do `"17.0.10".compareTo("17.0.2")` and `Runtime.Version.compareTo` give the same direction?

**Answer:** No. String comparison gives `17.0.10 < 17.0.2`, whereas proper version ordering is `17.0.10 > 17.0.2`.

**Question 2.** Which is greater: `17-ea` or `17`?

**Answer:** `17` is greater because a version without PRE comes after a version with PRE.

**Question 3.** Which is greater: `17-2` or `17-10`?

**Answer:** `17-10` is greater because all-digit PREs are compared numerically.

**Question 4.** Which is greater: `17-10` or `17-ea`?

**Answer:** `17-ea` is greater because numeric PRE is considered smaller than non-numeric PRE.

**Question 5.** Which is greater under `compareTo`: `17` or `17+1`?

**Answer:** `17+1` is greater; a version with BUILD comes after one without BUILD when VNUM/PRE match.

**Question 6.** Which is greater: `17.0.1` or `17+999`?

**Answer:** `17.0.1` is greater. `VNUM` is compared before BUILD.

**Question 7.** Are `17+7-LTS` and `17+7-Vendor` equal under `compareToIgnoreOptional`?

**Answer:** Yes, the result is 0 because only OPT differs. Under full `compareTo`, they differ.

**Question 8.** If `17+7-LTS` and `17+8-LTS` differ in BUILD, does `compareToIgnoreOptional` return 0?

**Answer:** No. It **still** evaluates BUILD.

**Question 9.** Is `Runtime.Version.parse("17.0")` valid?

**Answer:** No, because a version number cannot have a trailing zero element.

**Question 10.** Can `Runtime.Version.parse("1.8.0_202")` be used to compare Java 8 versions under JDK 10 rules?

**Answer:** No. That is a legacy-style string; you need an adapter or version parser with its own contract.

**Question 11.** What does `Runtime.Version.parse("17.0.10+7-LTS").update()` return?

**Answer:** `10`.

**Question 12.** What does `Runtime.Version.parse("17.0.10+7-LTS").patch()` return?

**Answer:** `0` because PATCH is absent.

**Question 13.** Why can a `TreeSet` using `Runtime.Version::compareToIgnoreOptional` reduce the element count?

**Answer:** Because the comparator returns 0 for versions differing only in OPT and `TreeSet` treats them as the same element.

**Question 14.** Does `equalsIgnoreOptional` make `HashSet` automatically ignore vendor labels?

**Answer:** No; `HashSet` relies on the key's default `equals/hashCode`.

**Question 15.** Does `Runtime.version()` depend on the value passed to `javac --release` at compile time?

**Answer:** It returns the version of the running runtime, not the build target.

**Question 16.** To ensure FEATURE is at least 17, is `current.feature() >= 17` enough to guarantee GA?

**Answer:** Not yet. If policy forbids early access, check `pre()` or compare against the GA release.

**Question 17.** Does `LTS` in OPT prove a release is supported by the vendor for a specific period?

**Answer:** No. It is metadata; verify support information from the vendor/distribution.

**Question 18.** Should `Runtime.Version` be used to compare `1.2.3-rc.1+meta` under SemVer 2.0?

**Answer:** Not by default. Java JDK version schemes and comparators differ from SemVer; use a tool matching the scheme.

## 20. Official Documentation

- [Oracle JDK 10 — `Runtime.Version`](https://docs.oracle.com/javase/10/docs/api/java/lang/Runtime.Version.html): class, version syntax, full `compareTo` ordering, `compareToIgnoreOptional`, equality, and component meanings.
- [Oracle Java SE 21 — `Runtime.Version`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runtime.Version.html): confirms the APIs and semantics remain applicable in modern Java.
- [OpenJDK JEP 223 — New Version-String Scheme](https://openjdk.org/jeps/223): foundation of the version-string model introduced in Java 9.
- [OpenJDK JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322): Java 10's FEATURE/INTERIM/UPDATE/PATCH model, comparison, and accessor naming.
- [Oracle Java SE 21 — `Runtime`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runtime.html): `Runtime.version()` to obtain the running Java Runtime version.
- [Oracle Java SE 21 — `Comparable`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Comparable.html): sign contract of `compareTo` and consistency with equality.
- [Oracle Java SE 21 — `TreeSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html): impact of the comparator on element uniqueness.
- [Semantic Versioning 2.0.0](https://semver.org/): software versioning standard to distinguish from the JDK version scheme.

**Takeaway:** `Runtime.Version.compareTo()` compares **VNUM → PRE → BUILD → OPT**, rather than comparing Java strings character by character. `compareToIgnoreOptional()` **only ignores OPT**, not BUILD. In Java 10+, read `feature()/interim()/update()/patch()` instead of deprecated accessors. When using sorted collections, compatibility thresholds, or vendor metadata, choose your comparison policy explicitly and write tests for edge cases; **version ordering does not by itself verify security, LTS support, or real-world compatibility**.