# Parsing Version Strings with `Runtime.Version` (Java 10+)

## 1. Objectives and Expected Outcomes

When a Java program needs to inspect the JDK version, classify **early access** vs. **general availability** builds, read the **build number**, compare updates, and decide whether a version requirement is met, you should never split strings with `split("\\.")` and compare segments as strings.

Java provides **`java.lang.Runtime.Version`**, a dedicated type for representing, parsing, and comparing **Java SE/JDK version strings**. This API debuted in **Java 9**, and starting in **Java 10** — under **JEP 322: Time-Based Release Versioning** — gained accessors aligned with the time-based release model: `feature()`, `interim()`, `update()`, and `patch()`.

Example:

~~~java
Runtime.Version v = Runtime.Version.parse("17.0.10+7-LTS");

int feature = v.feature();                 // 17
int interim = v.interim();                 // 0
int update = v.update();                   // 10
int patch = v.patch();                     // 0

int build = v.build().orElse(-1);          // 7
String extra = v.optional().orElse("");   // "LTS"
~~~

This snippet **illustrates the API inside a method**, not a standalone Java program. Methods returning `Optional` are handled safely without calling `get()` when a component may be absent.

**Core takeaways:**

- Use **`Runtime.Version.parse(String)`** to parse **well-formed Java version strings**.
- Use **`feature()`, `interim()`, `update()`, `patch()`** to read numeric components under Java 10+ semantics.
- Use **`pre()`, `build()`, `optional()`** to read metadata appearing after the numeric part.
- Use **`compareTo()`** or **`compareToIgnoreOptional()`** instead of text comparison.
- Use **`Runtime.version()`** to inspect the **running** JVM's version, rather than regex-parsing `java -version`.
- When checking only the **language/API feature milestone**, **`Runtime.version().feature()`** works cleanly without build metadata skewing eligibility logic.
- **Do not use** `major()`, `minor()`, or `security()` in new code: they were marked **deprecated in Java 10** because their names no longer accurately describe the release model.

This lesson uses APIs still maintained in **Java SE 26** documentation and includes real verification on **JDK 24.0.2**, with source compiled via `javac --release 10`.

## 2. Distinguishing the Running JDK Version from `Runtime.Version` Instances

Two distinct calls:

~~~java
// The Java runtime version executing this process:
Runtime.Version running = Runtime.version();

// Any version parsed from a provided string:
Runtime.Version expected = Runtime.Version.parse("17.0.10+7-LTS");
~~~

- **`Runtime.version()`** queries the **current JVM**; each JDK environment can yield a different result.
- **`Runtime.Version.parse(...)`** constructs an object from **the string you supply**; you do not need a matching JDK installed.
- Parsing successfully **does not prove** such a JDK release was ever shipped, remains supported, or carries all patches.

For example, `Runtime.Version.parse("10.0.2+13-LTS")` is **syntactically valid**, yet **"LTS" in the input does not make Java 10 an actual LTS release**. Test suites can use synthetic strings to exercise the parser, but test fixtures must never be turned into support claims.

**Do not mix with application/library versions:** `Runtime.Version` is designed for **Java platform release strings**, not as a general parser for npm, Maven, Gradle, or arbitrary Semantic Versioning.

## 3. Why Did Java 10 Rename the Version Components?

Java's version scheme changed in JDK 9 under **JEP 223** and was refined in JDK 10 under **JEP 322** to fit time-based scheduled releases.

Pattern for the first four numeric components:

~~~text
$FEATURE.$INTERIM.$UPDATE.$PATCH
~~~

| Component | Current method | Meaning |
| --- | --- | --- |
| `FEATURE` | `feature()` | Feature-release counter; increments on each feature release under Java's cadence |
| `INTERIM` | `interim()` | Counter for interim releases bringing compatible fixes/enhancements without standard API changes |
| `UPDATE` | `update()` | Counter for update releases, typically containing security fixes, regressions, and bug fixes |
| `PATCH` | `patch()` | Counter for emergency patch releases addressing critical issues |

**Do not assume all four components are always printed.** A version like `17` has only `FEATURE` in the string, while the remaining accessors still return `0`.

Examples:

~~~text
10                    FEATURE=10, INTERIM=0, UPDATE=0, PATCH=0
10.0.2                FEATURE=10, INTERIM=0, UPDATE=2, PATCH=0
10.0.0.1              FEATURE=10, INTERIM=0, UPDATE=0, PATCH=1
17.0.10               FEATURE=17, INTERIM=0, UPDATE=10, PATCH=0
~~~

**Important API history:**

- `Runtime.Version` and `parse`/`version`/`pre`/`build`/`optional` date from Java 9.
- **`feature()`, `interim()`, `update()`, `patch()`** were added in Java 10.
- `major()`, `minor()`, and `security()` were deprecated in Java 10 because those names misled readers under the new update cadence.
- In modern Java code, prefer **`feature()/interim()/update()/patch()`**; do not teach `security()` or claim the third number increments exclusively for security patches.

**Note:** "feature version" **does not mean** every feature in that release is automatically usable in your code; modules, platforms, preview policies, and runtime environments still apply.

## 4. Numeric Part Grammar (`VNUM`)

Per Java SE 26 `Runtime.Version` Javadoc:

~~~text
VNUM = [1-9][0-9]*((\.0)*\.[1-9][0-9]*)*
~~~

Meaning:

1. The first component is a positive integer with no leading zero.
2. Components are separated by dots `.`.
3. Middle components may be `0`.
4. **The final component must not be `0`**; trailing zeros are omitted.
5. If more than four numeric components are present, the fifth and beyond hold implementation/vendor-specific patch information.
6. Each number must fit in an `int` during parsing; out-of-range numbers cause `NumberFormatException`.

Table:

| String | Outcome | Reason |
| --- | --- | --- |
| `10` | Valid | `FEATURE=10` |
| `10.0.2` | Valid | Middle `0`, ends with `2` |
| `10.0.0.1` | Valid | Middle `0`s, ends with `1` |
| `10.0` | **Invalid** | Trailing zero |
| `10.0.0` | **Invalid** | Trailing zero |
| `10.01` | **Invalid** | Component `01` has a leading zero |
| `010` | **Invalid** | `FEATURE` starts with `0` |
| `0` | **Invalid** | `FEATURE` must be greater than `0` |
| `10..2` | **Invalid** | Missing numeric component |
| `10.2147483648` | **Overflow** | Component cannot be represented as `Integer` |

All of these cases were **verified** with `Runtime.Version.parse` on JDK 24.2. Notably, `10.0` is rejected rather than silently normalized to `10`. If you receive non-standard strings from external sources, do not silently rewrite them and present them as official JDK version info.

### `version()` Does Not Always Have Four Elements

~~~java
Runtime.Version.parse("10").version();       // [10]
Runtime.Version.parse("10.0.2").version();   // [10, 0, 2]
~~~

`version()` returns an **unmodifiable `List<Integer>`**. When `interim()` or `patch()` returns `0` because components are absent, **the list does not pad trailing zeros**.

Keeping this in mind avoids confusion when printing debug logs or persisting version components to a database.

## 5. Full Version String Grammar (`VSTR`)

Beyond `VNUM`, a version string can include **pre-release**, **build number**, and **optional build information**.

Per Java SE 26, the primary forms are:

~~~text
VNUM(-PRE)?+BUILD(-OPT)?
VNUM-PRE(-OPT)?
VNUM(+-OPT)?
~~~

Where:

- **`PRE`** is the pre-release identifier, consisting solely of Latin letters and digits, e.g., `ea`, `internal`.
- **`BUILD`** is a non-negative integer with no leading zeros (except standalone `0`).
- **`OPT`** is optional metadata consisting of letters/digits, hyphens, or dots within the Java grammar.

Verification table:

| Input | `pre()` | `build()` | `optional()` |
| --- | --- | --- | --- |
| `10` | Empty | Empty | Empty |
| `10-ea` | `ea` | Empty | Empty |
| `10-ea+13` | `ea` | `13` | Empty |
| `10-ea-internal` | `ea` | Empty | `internal` |
| `10+0` | Empty | `0` | Empty |
| `10+13` | Empty | `13` | Empty |
| `10+13-LTS` | Empty | `13` | `LTS` |
| `10+-ea` | Empty | Empty | `ea` |
| `17.0.10+7-LTS` | Empty | `7` | `LTS` |

All of these strings **parsed successfully** in tests on JDK 24.

### Subtle Difference: `10-ea` vs. `10+-ea`

- **`10-ea`**: the `-` immediately after the numeric part indicates `pre() = Optional["ea"]`.
- **`10+-ea`**: the `+-` combination denotes **optional information** without a build number; `optional() = Optional["ea"]`, while `pre()` is empty.

These two strings are **not synonymous**, even though both contain `ea`. Never build a custom parser checking `s.contains("-ea")` to detect early-access builds.

### Why Does `-LTS` Appear?

Per JEP 322, an implementer of a long-term-support JDK line **may** start `OPT` with `LTS` (e.g., `17.0.10+7-LTS`).

However:

- `optional() == "LTS"` metadata **does not certify** a vendor's current security-update policy.
- A **syntactically valid** string does not prove an official release or that a branch still receives patches.
- Vendors can publish `java.vendor.version` and product metadata outside the primary format.
- For support/security decisions, consult **release notes, build vendor, support agreements, and release dates**, not just a suffix.

## 6. Invalid Inputs

Verified examples:

~~~text
""                 -> NumberFormatException   (tested on JDK 24)
"010"              -> IllegalArgumentException
"10.0"             -> IllegalArgumentException
"10.0.0"           -> IllegalArgumentException
"10..2"            -> IllegalArgumentException
"10+01"            -> IllegalArgumentException
"10+"              -> IllegalArgumentException
"10-ea+"           -> IllegalArgumentException
"10-rc.1"          -> IllegalArgumentException
"v10"              -> IllegalArgumentException
"1.8.0_402"        -> IllegalArgumentException
"10.2147483648"    -> NumberFormatException
"10+2147483648"    -> NumberFormatException
null               -> NullPointerException
~~~

These are **observed results on JDK 24.0.2**; do not couple application logic to exact exception message text, which can change.

**API contract:**

- `IllegalArgumentException` when the string cannot be parsed as a valid version.
- `NumberFormatException` when a numeric component or build number does not fit in `Integer`. It is a **subclass of `IllegalArgumentException`**, so catching `IllegalArgumentException` catches it too.
- `NullPointerException` when input is `null`.

**Never call `Runtime.Version.parse` as an "auto-fix" step for bad inputs.** The parser expects well-formed input.

### Why Is `1.8.0_402` Rejected?

That is the **legacy** Java 8 format, which does not follow the Java 9+/10+ grammar. `Runtime.Version` **is not designed** to parse every historical Java version format. If a real system must accept multiple version schemas, build an explicit source classification and verified conversion policy instead of crudely stripping `"1.8_"` with regex without understanding vendor/version semantics.

**Specifically:** per the module's Special Note, the main guide uses the modern Java approach and does not recommend falling back to Java 8 `java.version` parsing by default.

## 7. Key Methods of `Runtime.Version`

| API | Return type | Purpose |
| --- | --- | --- |
| `Runtime.Version.parse(String)` | `Runtime.Version` | Parses a version string |
| `Runtime.version()` | `Runtime.Version` | Running JVM's version |
| `feature()` | `int` | Feature release number |
| `interim()` | `int` | Interim release component or `0` |
| `update()` | `int` | Update release component or `0` |
| `patch()` | `int` | Emergency patch component or `0` |
| `version()` | `List<Integer>` | **Unmodifiable** list of numbers in `VNUM` |
| `pre()` | `Optional<String>` | Pre-release identifier |
| `build()` | `Optional<Integer>` | Build number |
| `optional()` | `Optional<String>` | Optional build metadata |
| `compareTo(Version)` | `int` | Compares all components in precedence order |
| `compareToIgnoreOptional(Version)` | `int` | Ignores **`OPT`**, still compares numeric/`pre`/`build` |
| `equals(Object)` | `boolean` | Complete equality of two version strings |
| `equalsIgnoreOptional(Object)` | `boolean` | Compares two versions ignoring `OPT` |
| `toString()` | `String` | Returns string representation of version |

**Do not use `major()/minor()/security()` in new code.** They remain only for backward compatibility with older callers; their names and semantics easily mislead learners about Java updates.

### `Optional` Tip

Never assume build and suffix are always present:

~~~java
Runtime.Version v = Runtime.Version.parse("10");
int build = v.build().orElse(-1);            // -1
String pre = v.pre().orElse("<none>");       // "<none>"
String extra = v.optional().orElse("");     // ""
~~~

`build()` returns `Optional<Integer>`, not `int`; `pre()` and `optional()` return `Optional<String>`.

**Never call `v.build().get()` unconditionally** — for `"10"`, the `Optional` is empty and `get()` throws `NoSuchElementException`.

## 8. Complete Runnable Hands-on Program: `VersionParsingDemo.java`

The following is a **standalone Java program** demonstrating the key techniques:

- Parsing a version with numbers, build, and `OPT`.
- Reading all of `feature/interim/update/patch` and `version()`.
- Distinguishing pre-release, build, and optional.
- Comparing properly via `Runtime.Version` and sorting in order.
- Testing invalid inputs and catching exceptions intentionally.
- Verifying the `version()` list is unmodifiable.
- Checking the running JVM's version **without hardcoding the machine's version**.

Save as **`VersionParsingDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class VersionParsingDemo {
    public static void main(String[] args) {
        Runtime.Version v =
                Runtime.Version.parse("10.0.2+13-LTS");

        System.out.println("original=" + v);
        System.out.println("feature=" + v.feature());
        System.out.println("interim=" + v.interim());
        System.out.println("update=" + v.update());
        System.out.println("patch=" + v.patch());
        System.out.println("versionNumbers=" + v.version());
        System.out.println("pre=" + v.pre().orElse("<none>"));
        System.out.println("build="
                + v.build().map(Object::toString).orElse("<none>"));
        System.out.println("optional="
                + v.optional().orElse("<none>"));

        Runtime.Version early = Runtime.Version.parse("10-ea");
        Runtime.Version ga = Runtime.Version.parse("10");
        Runtime.Version built = Runtime.Version.parse("10+13");
        Runtime.Version longTerm =
                Runtime.Version.parse("10+13-LTS");
        Runtime.Version optionalOnly =
                Runtime.Version.parse("10+-ea");

        System.out.println("earlyBeforeGA="
                + (early.compareTo(ga) < 0));
        System.out.println("gaBeforeBuild="
                + (ga.compareTo(built) < 0));
        System.out.println("buildNineBeforeTen="
                + (Runtime.Version.parse("10+9")
                        .compareTo(Runtime.Version.parse("10+10")) < 0));
        System.out.println("compareFullDifferent="
                + (built.compareTo(longTerm) != 0));
        System.out.println("equalsFull="
                + built.equals(longTerm));
        System.out.println("equalsIgnoreOptional="
                + built.equalsIgnoreOptional(longTerm));
        System.out.println("compareIgnoreOptional="
                + built.compareToIgnoreOptional(longTerm));
        System.out.println("optOnlyPre="
                + optionalOnly.pre().orElse("<none>"));
        System.out.println("optOnlyOptional="
                + optionalOnly.optional().orElse("<none>"));
        System.out.println("numericCompare="
                + (Runtime.Version.parse("10.0.4")
                        .compareTo(Runtime.Version.parse("10.1.2")) < 0));
        System.out.println("patchPresent="
                + Runtime.Version.parse("10.0.0.1").patch());

        List<Runtime.Version> values = new ArrayList<>();
        for (String s : new String[] {
                "10.0.2+13", "10", "10-ea", "10.0.2+12",
                "10.0.2+13-LTS"}) {
            values.add(Runtime.Version.parse(s));
        }
        Collections.sort(values);
        System.out.println("sorted=" + values);

        for (String invalid : new String[] {
                "", "010", "10.0", "10..2", "10+01", "10 ",
                "10.2147483648", "10+2147483648"
        }) {
            try {
                Runtime.Version.parse(invalid);
                System.out.println(
                        "invalidUnexpectedlyParsed=" + invalid);
            } catch (IllegalArgumentException e) {
                System.out.println("invalid[" + invalid + "]="
                        + e.getClass().getSimpleName());
            }
        }
        try {
            Runtime.Version.parse(null);
        } catch (NullPointerException e) {
            System.out.println("nullInput=NullPointerException");
        }
        try {
            v.version().add(99);
        } catch (UnsupportedOperationException e) {
            System.out.println("versionListUnmodifiable=true");
        }
        System.out.println("runtimeAtLeast10="
                + (Runtime.version().feature() >= 10));
    }
}
~~~

**Explanation of design choices:**

- All fixed input versions in the example ensure **deterministic stdout** on JDK 10+.
- `Runtime.version()` is used only in `feature() >= 10`, so this boolean outputs `true` on any JVM 10+; we avoid printing `Runtime.version().toString()` directly since it depends on the installed JDK.
- `longTerm` in the demo is merely a variable name illustrating the `LTS` suffix; **`10+13-LTS` is a syntax test string, not confirmation that Java 10 has real LTS support**.
- We check the sign of `compareTo` with `< 0` and `!= 0` rather than expecting exact integers. The API guarantees only **negative, 0, or positive**, not specifically `-1` or `1`.
- `Collections.sort(values)` uses `Runtime.Version.compareTo` via natural ordering.
- Exception tests print only **exception class names**; message text has no fixed guaranteed format.

## 9. Compiling for Java 10 and Running

With a JDK whose `javac` supports release 10:

~~~bash
mkdir out10
javac --release 10 -encoding UTF-8 -d out10 VersionParsingDemo.java
java -cp out10 VersionParsingDemo
~~~

`mkdir out10` creates the output directory (run when the folder does not yet exist). `--release 10` constrains **syntax, bytecode, and platform APIs** to Java 10.

**Experiment:** the code above was genuinely compiled with **`javac 24.0.2 --release 10`**, executed on JDK 24 **twice with identical output**, and `javap -verbose` confirmed:

~~~text
major version: 54
~~~

That is the class-file major version for **Java 10**. However, the experiment **did not install a separate Java 10 JVM to execute it**; it verified Java 10 source API/bytecode compatibility and execution on JDK 24.

### Stdout Verified Twice on JDK 24

~~~text
original=10.0.2+13-LTS
feature=10
interim=0
update=2
patch=0
versionNumbers=[10, 0, 2]
pre=<none>
build=13
optional=LTS
earlyBeforeGA=true
gaBeforeBuild=true
buildNineBeforeTen=true
compareFullDifferent=true
equalsFull=false
equalsIgnoreOptional=true
compareIgnoreOptional=0
optOnlyPre=<none>
optOnlyOptional=ea
numericCompare=true
patchPresent=1
sorted=[10-ea, 10, 10.0.2+12, 10.0.2+13, 10.0.2+13-LTS]
invalid[]=NumberFormatException
invalid[010]=IllegalArgumentException
invalid[10.0]=IllegalArgumentException
invalid[10..2]=IllegalArgumentException
invalid[10+01]=IllegalArgumentException
invalid[10 ]=IllegalArgumentException
invalid[10.2147483648]=NumberFormatException
invalid[10+2147483648]=NumberFormatException
nullInput=NullPointerException
versionListUnmodifiable=true
runtimeAtLeast10=true
~~~

### Reading the Output

- `feature=10`, `interim=0`, `update=2`, `patch=0`: parsed from `10.0.2`.
- `versionNumbers=[10, 0, 2]`: actual numeric list from input, **without appending `patch=0`**.
- `pre=<none>`: test string `10.0.2+13-LTS` has no pre-release.
- `build=13`: integer following `+`.
- `optional=LTS`: metadata trailing build.
- `earlyBeforeGA=true`: `10-ea` orders before `10`.
- `gaBeforeBuild=true`: per `Runtime.Version.compareTo` rules, `10` without a build is less than `10+13`.
- `buildNineBeforeTen=true`: builds are compared **numerically**, so `9 < 10`.
- `equalsFull=false` and `equalsIgnoreOptional=true`: differ solely in `OPT`.
- `compareIgnoreOptional=0`: ignores only `OPT`, not pre-release or build.
- `optOnlyPre=<none>` and `optOnlyOptional=ea` confirm `10+-ea` differs from `10-ea`.
- `numericCompare=true`: `10.0.4` is less than `10.1.2` component-wise.
- `patchPresent=1`: `10.0.0.1` has a patch component.
- `sorted` line shows natural ordering per the API.
- `invalid` lines verify how the parser rejects malformed syntax and numeric overflow.
- `versionListUnmodifiable=true`: `version()` returns an unmodifiable list.
- `runtimeAtLeast10=true`: true for the lab's JDK 24 JVM, without leaking a machine-specific version string.

## 10. The `compareTo` Algorithm — Not String Comparison

Java SE 26 Javadoc defines precedence when comparing two `Runtime.Version` instances as:

1. **Version number sequence** (numbers of `VNUM`).
2. **Pre-release identifier (`PRE`)**.
3. **Build number (`BUILD`)**.
4. **Optional build information (`OPT`)**, unless calling a method that ignores it.

### 10.1. Numbers First, Not Lexicographical Order

~~~java
Runtime.Version a = Runtime.Version.parse("10.0.9");
Runtime.Version b = Runtime.Version.parse("10.0.10");

boolean older = a.compareTo(b) < 0; // true
~~~

If you ran `"10.0.9".compareTo("10.0.10")`, lexicographical comparison would give the opposite answer because `'9'` follows `'1'`. The version parser compares **integers**.

### 10.2. When Leading Numbers Match

~~~text
10.0.2  < 10.0.2.1
10.0.4  < 10.1.2
10      < 10.0.2
~~~

When the first sequence is shorter, missing components are treated as smaller than the corresponding components of the longer sequence per `Runtime.Version` rules. Never concatenate digits or compare strings like `"10.0.2"` vs. `"10.0.2.1"`.

### 10.3. Pre-Release Orders Lower Than Absence of `PRE`

~~~text
10-ea < 10
10-ea+13 < 10+13
~~~

Per Javadoc, two all-digit pre-release identifiers compare numerically, while non-numeric identifiers compare lexicographically; numeric identifiers are considered lower than non-numeric identifiers. **These are `java.lang.Runtime.Version` rules**, so do not assume they match another product's SemVer spec identically.

### 10.4. Build Numbers Also Participate in Ordering

~~~text
10 < 10+1 < 10+9 < 10+10
~~~

Build numbers compare as **integers**, not strings.

### 10.5. `OPT` Comes Last

~~~text
10+13 < 10+13-LTS
~~~

When everything else is equal, a version **with optional metadata** orders greater than one without. When both have `OPT`, Java compares metadata lexicographically.

**Warning:** this ordering reflects **API comparator semantics** and must not be interpreted as meaning an `LTS` suffix makes a build "more securely supported" or more patched.

## 11. `compareToIgnoreOptional` Ignores Only One Part

Two strings:

~~~text
10+13
10+13-LTS
~~~

differ only in `OPT`.

~~~java
Runtime.Version a = Runtime.Version.parse("10+13");
Runtime.Version b = Runtime.Version.parse("10+13-LTS");

boolean sameFull = a.equals(b);                  // false
boolean sameWithoutOpt = a.equalsIgnoreOptional(b); // true
int c = a.compareToIgnoreOptional(b);           // 0
~~~

**`compareToIgnoreOptional` does not ignore all metadata**; it ignores **only `OPT`**, while still comparing:

- `VNUM` (feature/interim/update/patch and extra components).
- `PRE` (early access).
- `BUILD`.

Examples:

~~~text
10+13  and 10+14     -> DIFFERENT under compareToIgnoreOptional
10-ea  and 10        -> DIFFERENT under compareToIgnoreOptional
10+13  and 10+13-LTS -> EQUAL under compareToIgnoreOptional
~~~

When comparing two builds of the same release, you may want to ignore vendor-specific suffixes; use `compareToIgnoreOptional` **consistently** with `equalsIgnoreOptional`.

**Never drop `equalsIgnoreOptional` casually into `HashSet` or `HashMap` as a substitute for `equals`.** `hashCode()` is bound to `equals(Object)`, not an arbitrary normalization ignoring metadata. If you need a normalized key ignoring `OPT`, design a separate key type with consistent `equals`/`hashCode`.

## 12. `Runtime.Version` Is a Value-Based Class

Java SE 26 docs explicitly note `Runtime.Version` is a **value-based class**. Accordingly:

- Treat `Version` objects representing the same value as **equal via `equals`**.
- Do not rely on `==` to test whether two parses return the same object.
- Do not use `Version` objects as `synchronized` monitors or for `wait`/`notify`.
- Do not base logic on `System.identityHashCode(version)`.

Correct example:

~~~java
Runtime.Version a = Runtime.Version.parse("10.0.2+13");
Runtime.Version b = Runtime.Version.parse("10.0.2+13");

boolean sameVersion = a.equals(b); // true
~~~

**Never assert `a == b` will always be true or false**, because identity is not part of the contract applications may rely on for value-based classes.

## 13. Safe Parse Error Handling at System Boundaries

Version data can come from configuration files, manifests, API requests, diagnostics, or external machines. A production program must decide explicitly:

1. Is `null` accepted?
2. Should whitespace be trimmed, or strictly rejected?
3. Must invalid syntax be distinguished from numeric overflow?
4. Are input length limits and safe logging enforced?
5. Is a Java platform version matching this grammar required, or a different version scheme?

A simple wrapper function:

~~~java
import java.util.Optional;

public final class VersionInput {
    private VersionInput() { }

    public static Optional<Runtime.Version> tryParse(String text) {
        if (text == null) {
            return Optional.empty();
        }
        try {
            return Optional.of(Runtime.Version.parse(text));
        } catch (IllegalArgumentException ex) {
            return Optional.empty();
        }
    }
}
~~~

This is **a complete compilable class**, though **without `main`/stdout**. It enforces **strict** rules: `" 10 "` is rejected rather than silently fixed with `trim()`.

If a product allows user-supplied whitespace, explicitly call `text.strip()` before parsing **on JDK 11+** (or `trim()` with appropriate semantics when targeting Java 10). Document that as **an application data-sanitizing rule**, not automatic parser behavior.

**Never catch `Exception` and silently turn every system error into "invalid version."** In the wrapper above, `IllegalArgumentException` covers `NumberFormatException` for numeric overflow, while `null` is handled upfront. Other errors should not be masked.

### Distinguishing Parse Failure from "Does Not Meet Requirement"

- `parse("10.0")` fails: **invalid input**.
- `parse("10.0.2")` succeeds yet is below requirement `17`: **valid but ineligible**.
- `Runtime.version()` on a modern JDK reports a higher version: **observed runtime version**, not proof that an arbitrary dependency works.

Do not collapse all three states into a single boolean in diagnostics when operators need to know whether to fix input or upgrade the runtime.

## 14. Checking Feature Level by Java Release

If you require **feature version ≥ 17**, the appropriate condition is:

~~~java
if (Runtime.version().feature() < 17) {
    throw new IllegalStateException(
            "This application requires Java feature release 17 or later");
}
~~~

This snippet fits **inside a method**; the surrounding source must compile against a minimum runtime supporting the API. On Java 10+, `feature()` is available.

### Why Not Always Use `compareTo("17")`?

Suppose the runtime is `17-ea`. Under `compareTo`, the pre-release orders **before** GA `17`, even though `feature() == 17`. If your policy checks only **language feature level**, `feature()` works; if it requires **GA releases**, check `pre().isEmpty()` and separate support policies.

~~~java
Runtime.Version current = Runtime.version();

boolean hasFeatureLevel = current.feature() >= 17;
boolean isGaLike = current.pre().isEmpty();
~~~

**Never claim "an empty `pre()` proves an officially released, supported GA build."** It is merely an indicator in the version string. Verify vendor, build, and support status separately.

### When Requiring a Specific Update Level

For instance, a policy requiring Java 17.0.10 or newer within a **verified family/vendor**:

~~~java
Runtime.Version minimum =
        Runtime.Version.parse("17.0.10");

Runtime.Version candidate =
        Runtime.Version.parse("17.0.11");

boolean newer = candidate.compareTo(minimum) >= 0; // true
~~~

**Warning:** Java version comparison **does not prove** every security fix is included across every vendor build, because downstream vendors may backport or add patches under their own policies. For compliance/security, consult **JDK vendor advisories, release dates, and patch manifests**.

## 15. Reading the Current Running Version Properly

Standard API:

~~~java
Runtime.Version running = Runtime.version();

System.out.println(running.feature());
System.out.println(running.update());
System.out.println(running.pre().orElse("<none>"));
~~~

Here stdout **depends on the running runtime**, so this lesson does not fabricate a fixed output.

Alternatives to distinguish:

| Source | Purpose | Limitation |
| --- | --- | --- |
| `Runtime.version()` | Current JVM's version object | For Java platform versions, not other libraries |
| `System.getProperty("java.version")` | JVM version string as a property | Must confirm format matches before parsing |
| `System.getProperty("java.runtime.version")` | Runtime build identification string | May include vendor/build details; not a general SemVer string |
| `java --version` in shell | Inspecting launcher and OS environment | **Human-readable output**, not clean input for `Runtime.Version.parse` |
| `java.version.date` | GA/release date metadata | Does not replace version components |
| `java.vendor.version` | Vendor-supplied string if present | May not follow `Runtime.Version` grammar |

**Prefer `Runtime.version()` when inside a Java process.** Never spawn a subprocess just to run `java -version` and regex-extract digits when the Java runtime already provides a typed version API.

## 16. Why Not Use `String.compareTo`?

Strings:

~~~text
10.0.9
10.0.10
~~~

With lexicographical comparison:

~~~java
"10.0.9".compareTo("10.0.10")
~~~

character `9` compares greater than `1`, leading to the wrong version order.

Correct:

~~~java
Runtime.Version a = Runtime.Version.parse("10.0.9");
Runtime.Version b = Runtime.Version.parse("10.0.10");

if (a.compareTo(b) < 0) {
    System.out.println("older");
}
~~~

**Stdout when placed inside a method and run:**

~~~text
older
~~~

Although an application could write a custom numeric comparator, hand-rolled parsing easily misses **`PRE`/`BUILD`/`OPT`**, fifth+ numeric components, trailing-zero rules, numeric overflow, and syntax errors. For modern Java version strings, **use the standard API**.

## 17. Sorting Versions

Given a list:

~~~java
List<Runtime.Version> versions = new ArrayList<>();

for (String s : new String[]{
        "10.0.2+13", "10", "10-ea",
        "10.0.2+12", "10.0.2+13-LTS"}) {
    versions.add(Runtime.Version.parse(s));
}

Collections.sort(versions);
System.out.println(versions);
~~~

This is a **code snippet inside a method**, with imports `java.util.List`, `ArrayList`, and `Collections`.

**Verified stdout:**

~~~text
[10-ea, 10, 10.0.2+12, 10.0.2+13, 10.0.2+13-LTS]
~~~

**When you want to ignore `OPT` metadata in ordering**, pick a consistent comparator:

~~~java
versions.sort(Runtime.Version::compareToIgnoreOptional);
~~~

**Note:** a comparator ignoring `OPT` can return `0` for two objects where `equals` returns `false`. In a `TreeSet` or `TreeMap`, that treats two strings differing only in optional metadata as the same key under the comparator. Use that only when **genuinely intended as policy**, and document deduplication logic explicitly.

## 18. Version Strings with a Fifth Numeric Component

Java SE 26 `Runtime.Version` allows `VNUM` of **arbitrary length** subject to syntax and `int` rules. The first four components carry standard `feature/interim/update/patch` semantics; **the fifth component onward** is reserved for Java platform implementers to denote custom patches/revisions.

Illustrative example:

~~~text
17.0.10.2.5
~~~

When valid:

~~~java
Runtime.Version v =
        Runtime.Version.parse("17.0.10.2.5");

System.out.println(v.feature());  // 17
System.out.println(v.interim());  // 0
System.out.println(v.update());   // 10
System.out.println(v.patch());    // 2
System.out.println(v.version());  // [17, 0, 10, 2, 5]
~~~

**This is an illustrative snippet**, not claiming this is an actual released JDK build. Use `version()` when you must inspect components beyond the first four, and never invent meanings like "security level" for vendor-specific positions.

## 19. Comparison with Application Semantic Versioning

Many ecosystems use SemVer strings like `1.2.3-beta.2+build.4`. **Do not assume `Runtime.Version`'s parser accepts all such strings**, because grammar and comparison rules differ.

| Aspect | `Runtime.Version` for Java platform | A SemVer library |
| --- | --- | --- |
| Numeric structure | JEP 322 `FEATURE.INTERIM.UPDATE.PATCH` | Typically `major.minor.patch` |
| Component count | 1, 3, 4, or more, with trailing-zero rejection | Depends on SemVer spec/library |
| Pre-release | `-ea`, `-internal`, and Java-allowed forms | May allow dots inside identifiers |
| Build metadata | `+BUILD` with numeric build counter | Usually free-form `+metadata` |
| Comparison | Java compares `VNUM` then `PRE`/`BUILD`/`OPT` | Different SemVer rules, especially metadata ordering |
| Appropriate input | JDK / Java runtime release strings | Application/library SemVer strings |

**Never use `Runtime.Version` to replace Maven `ComparableVersion`, Gradle module version parsers, or dedicated SemVer libraries.** Restrict it to its intended domain.

Boundary example: `1.8.0_402` is a historical Java format rejected by current `Runtime.Version.parse`; that is not a bug when the API is used as designed.

## 20. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`Runtime.Version` only appeared in Java 10." | The class arrived in Java 9; `feature/interim/update/patch` arrived in Java 10. |
| "`feature()` is just `major()`, so keep using `major()`." | `major()` was deprecated in Java 10; use `feature()` for the modern release model. |
| "Every version must have 4 numeric parts." | `10` is valid; missing accessors return `0`. |
| "`10.0` normalizes to `10`." | `10.0` is rejected by `parse` because of the trailing zero. |
| "`10-ea` and `10+-ea` are the same." | The first has `PRE`, the second has `OPT`. |
| "`10+13-LTS` proves JDK 10 LTS." | Syntactically valid string, yet suffix does not prove release or support status. |
| "`compareToIgnoreOptional` ignores `PRE`, `BUILD`, and `OPT`." | It ignores only `OPT`, still comparing `PRE` and `BUILD`. |
| "`String.compareTo` suffices for comparing versions." | Fails on numeric components like `10.0.9` vs. `10.0.10`. |
| "`version()` is always a fixed 4-element list." | List reflects actual `VNUM` elements present and is unmodifiable. |
| "`build()` always has a number." | Returns `Optional<Integer>`, which may be empty. |
| "Non-empty `optional()` means pre-release." | `optional()` differs from `pre()`. |
| "`parse(null)` behaves like parsing an empty string." | `null` throws NPE; empty string is invalid number/syntax. |
| "`NumberFormatException` is completely separate from `IllegalArgumentException`." | NFE is a subclass of IAE. |
| "`compareTo` always returns `-1`, `0`, or `1`." | The API guarantees only negative, `0`, or positive. |
| "Two equal versions must be the same `==` object." | Value-based class; use `equals`. |
| "Having `LTS` means all security fixes are present." | Version metadata does not replace release notes or support policy. |
| "Code compiled with `--release 10` is tested on JVM 10." | Compilation target and runtime testing are two separate steps. |
| "The parser handles any product version." | Domain is Java platform version strings, not arbitrary SemVer. |
| "The third component was named `security` so it only bumps on security patches." | Java 10 uses `update()` because update releases include more than security fixes. |

## 21. Troubleshooting Common Errors

### 21.1. `IllegalArgumentException` When Parsing

Check whether input contains:

- Leading zeros: `010`, `10.01`.
- Trailing zeros: `10.0`, `10.0.0`.
- Bad separators: `10..2`.
- Build number with leading zero: `10+01`.
- Trailing `+` with nothing after: `10+`.
- Invalid pre-release syntax: `10-rc.1`.
- Stray whitespace: `" 10 "`.
- Non-Java-9+ scheme: `1.8.0_402`.

**Do not strip dots or punctuation haphazardly** to force the parser to accept invalid strings. If legacy formats must be supported, build a dedicated tested adapter module.

### 21.2. `NumberFormatException`

A `VNUM` or `BUILD` number is too large for `Integer`:

~~~text
10.2147483648
10+2147483648
~~~

Bound input length when data arrives externally and log structured errors without dumping untrusted payloads. `Runtime.Version` enforces numeric bounds itself; no need for `Double`, `BigDecimal`, or custom numeric parsing just to compare Java versions.

### 21.3. `NullPointerException`

`Runtime.Version.parse(null)` does not return an empty `Optional`; it throws NPE. Validate for `null` **before** calling.

### 21.4. `NoSuchMethodError: Runtime.Version.feature()` on Very Old Runtimes

`feature()` was introduced in Java 10. If a class was compiled without targeting an older API level and runs on a pre-Java 10 runtime, the method will not exist. For code targeting Java 10+, use `javac --release 10` to lock platform APIs and bytecode, and run tests on the actual target runtime when compatibility is required.

### 21.5. Errors from Parsing `java -version`

Launcher output contains vendor names, release dates, VM names, and custom formatting; it **is not a single normalized version string suitable for passing directly to `parse`**. Inside a Java process, use `Runtime.version()`. For external tools, use structured metadata sources or extract versions per that tool's exact contract.

## 22. Self-Check Exercises

### Exercise 1 — Parsing `feature`

**Prompt:** Parse `"10.0.2+13"`. What are `feature()`, `interim()`, and `update()`?

**Answer:** `10`, `0`, `2`.

### Exercise 2 — `patch`

**Prompt:** What is `patch()` for `"10.0.0.1"`?

**Answer:** `1`. This is a valid `VNUM` because the last component is non-zero.

### Exercise 3 — Missing Components

**Prompt:** What are `Runtime.Version.parse("17").patch()` and `.version()`?

**Answer:** `patch() == 0`; `version() == [17]`.

### Exercise 4 — Trailing Zero

**Prompt:** Why is `"17.0.0"` invalid?

**Answer:** `VNUM` cannot have trailing zero components; `17` alone represents the numeric part with no non-zero update/patch components.

### Exercise 5 — Early Access

**Prompt:** For `"17-ea"`, what is `pre()`, and is it greater than `"17"`?

**Answer:** `pre() = "ea"`; per `compareTo`, a version with `PRE` orders **lower** than one without `PRE`.

### Exercise 6 — Optional-Only

**Prompt:** For `"10+-ea"`, is `pre()` equal to `ea`?

**Answer:** No. `pre()` is empty; `optional()` contains `ea`.

### Exercise 7 — Build

**Prompt:** Between `"10+9"` and `"10+10"`, which is greater?

**Answer:** `10+10`; build numbers compare numerically, not lexicographically.

### Exercise 8 — Metadata

**Prompt:** Are `"10+13"` and `"10+13-LTS"` equal under `equalsIgnoreOptional`?

**Answer:** Yes; however `equals` returns `false`.

### Exercise 9 — Comparing Updates

**Prompt:** Between `"17.0.9"` and `"17.0.10"`, which is newer per the API?

**Answer:** `17.0.10`, because `10 > 9` in the update component.

### Exercise 10 — Parse Exceptions

**Prompt:** What does `parse("010")` throw? What about `parse(null)`?

**Answer:** Invalid `"010"` throws `IllegalArgumentException`; `null` throws `NullPointerException`.

### Exercise 11 — Numeric Overflow

**Prompt:** What happens on `parse("17+2147483648")`?

**Answer:** `NumberFormatException` because the build number exceeds `Integer.MAX_VALUE`.

### Exercise 12 — Feature Eligibility

**Prompt:** How do you check that the running JVM has at least Java 21 feature level without depending on build metadata?

**Answer:** `Runtime.version().feature() >= 21`. Evaluate GA/security/support policies separately.

### Exercise 13 — Unmodifiable List

**Prompt:** Can you execute `v.version().add(99)`?

**Answer:** No; `version()` returns an unmodifiable `List`, throwing `UnsupportedOperationException` on modification.

### Exercise 14 — LTS Support

**Prompt:** Why can't `optional() == "LTS"` prove a JDK has all security patches?

**Answer:** `LTS` is vendor/build metadata; support status and patches must be verified via vendor release notes and support contracts, not the parser.

### Exercise 15 — `compareToIgnoreOptional`

**Prompt:** Does `compareToIgnoreOptional` between `10-ea` and `10` return `0` by ignoring metadata?

**Answer:** No. `PRE` is still compared; only `OPT` is ignored.

### Exercise 16 — Preferring the Real Runtime Version

**Prompt:** How do `Runtime.version()` and `Runtime.Version.parse("26")` differ?

**Answer:** `Runtime.version()` reads the running JVM's version; `parse("26")` merely builds an object from a string without proving the current runtime is JDK 26.

### Exercise 17 — Class-File Compatibility

**Prompt:** Compiling `VersionParsingDemo` with `--release 10` produces which class major version?

**Answer:** **54**, verified via `javap` on JDK 24.

### Exercise 18 — Version String Scheme

**Prompt:** Does `Runtime.Version.parse("1.8.0_402")` work?

**Answer:** Not under the Java 9+/10+ grammar; a separate adapter is needed if legacy formats must be parsed.

## 23. Testing and Implementation Checklist

- [ ] Confirmed input is a **Java platform version string**, not an arbitrary product SemVer.
- [ ] For the running JVM, preferred **`Runtime.version()`**.
- [ ] For string inputs, used **`Runtime.Version.parse(String)`**.
- [ ] Understood `FEATURE.INTERIM.UPDATE.PATCH` and omission of trailing zeros.
- [ ] Avoided deprecated `major/minor/security` accessors in new code.
- [ ] Handled `Optional` safely for `pre/build/optional`.
- [ ] Distinguished `10-ea` from `10+-ea`.
- [ ] Did not treat `LTS` as certified security/support status.
- [ ] Used `compareTo` or `compareToIgnoreOptional` per policy.
- [ ] Avoided `String.compareTo` on numeric version parts.
- [ ] Did not mix `equals` with `equalsIgnoreOptional` or `TreeSet` comparators in ways that silently drop entries.
- [ ] Avoided identity checks or `synchronized(version)` on this value-based class.
- [ ] Handled `null` and whitespace policy before parsing.
- [ ] Explicitly caught syntax and numeric-overflow errors.
- [ ] Tested valid and invalid inputs from real data.
- [ ] For feature gating, used `feature()` rather than forcing `compareTo` with build metadata.
- [ ] For security/support requirements, checked vendor release notes, builds, and patch policies.
- [ ] For Java 10 compatibility, used `javac --release 10` on a supporting JDK compiler.
- [ ] Verified bytecode major version 54 and ran smoke tests on target runtimes when required.
- [ ] Logged structured version fields instead of raw human-readable launcher output.

## 24. Summary

**`Runtime.Version` is the standard Java API for parsing, comparing, and reading metadata from modern Java SE/JDK version strings.** Introduced in Java 9 and updated for Java 10's release model under JEP 322, it adds `feature()`, `interim()`, `update()`, and `patch()`.

A version string may contain only `VNUM` or include `PRE`, `BUILD`, and `OPT`. These components **cannot be handled reliably by dot-splitting and lexicographical comparison**. The standard API validates syntax, compares numeric parts, orders pre-release/build/optional properly, and returns explicit `Optional` values.

**To inspect the current JVM, use `Runtime.version()`.** To parse a string, use `Runtime.Version.parse(...)` with proper error handling. Use `compareToIgnoreOptional` only when you intentionally want to ignore `OPT`—never confuse it with ignoring pre-release or build numbers.

Finally, **valid parsing does not prove a JDK build is supported**, an `LTS` suffix does not guarantee security updates, and compiling with `--release 10` does not substitute for testing on the target runtime.

### Official Current References

1. [Oracle Java SE 26 — `Runtime.Version` Javadoc](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html): `VNUM`/`VSTR` grammar, parse exceptions, `feature/interim/update/patch` accessors, `version()/pre()/build()/optional()`, `compareTo`, and value-based behavior.
2. [Oracle Java SE 26 — `Runtime` Javadoc](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html#version()): `Runtime.version()` returning the running JVM's version.
3. [OpenJDK — JEP 322: Time-Based Release Versioning](https://cr.openjdk.org/~mr/jdk/jeps/322-time-based-release-versioning.html): `FEATURE.INTERIM.UPDATE.PATCH` semantics and Java 10 API updates.
4. [OpenJDK — JEP 223: New Version-String Scheme](https://openjdk.org/jeps/223): origin of the Java 9 version-string scheme.
5. [Oracle Java SE 10 — `Runtime.Version` Javadoc](https://docs.oracle.com/javase/10/docs/api/java.base/java/lang/Runtime.Version.html): new accessors marked `Since: 10` and Java 10 deprecations.
6. [Oracle Java SE 26 — `javac` command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `--release 10` when supported for targeting Java 10 source/API/class-files.
7. [Oracle Java SE 26 — JVM Specification, class-file versions](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/se4/html/jvms-4.html): bytecode format and class-file version numbers.
8. [Oracle Java Migration Guide — New Version-String Scheme](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html): Java 10 JEP 322 versioning adjustments versus Java 8 format.
