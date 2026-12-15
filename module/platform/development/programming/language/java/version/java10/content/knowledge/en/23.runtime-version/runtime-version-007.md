# `Runtime.Version.compareToIgnoreOptional()` and Optional Information of a Java Version

## Objectives

`java.lang.Runtime.Version` represents a **Java platform version string** using structured components. When two versions need to be compared, this class provides:

- `compareTo(Runtime.Version)`: **full** comparison, including trailing optional info.
- `compareToIgnoreOptional(Runtime.Version)`: compares by the same rules while **ignoring only the `OPT` component** — optional build information.

Starting with **Java 10**, Java's version numbering scheme follows the time-based release model `FEATURE.INTERIM.UPDATE.PATCH` (JEP 322), which is still used in modern Java. The `Runtime.Version` class itself appeared in Java 9; one should not claim `compareToIgnoreOptional` only existed in Java 10 or was removed.

After this lesson, you will:

1. Separate `VNUM`, `PRE`, `BUILD`, and `OPT` in a valid version string.
2. Distinguish `build(): Optional<Integer>` from `optional(): Optional<String>`.
3. Know precisely that `compareToIgnoreOptional` **still evaluates** version numbers, pre-release, and build number.
4. Use `equalsIgnoreOptional` in line with comparison policy without confusing it with `equals`/`hashCode`.
5. Predict effects when sorting with `TreeSet`, `TreeMap`, checking minimum thresholds, and identifying builds.
6. Verify on Java 17+ with compilable code and verified stdout.

## 1. Version String Structure in Java 10+

According to the `Runtime.Version` Javadoc, a version string consists of a sequence of version numbers `VNUM`, optionally accompanied by early-release info `PRE`, build number `BUILD`, and extra info `OPT`. Three conceptual forms:

~~~text
VNUM(-PRE)?+BUILD(-OPT)?
VNUM-PRE(-OPT)?
VNUM+-OPT
~~~

The notation in those three lines only expresses structure, not a full regular expression. The `+` and `-` characters in real strings are **separators**, while `?` in the description indicates the preceding part may be absent.

| Part | Role | Example | Reading API |
| --- | --- | --- | --- |
| `VNUM` | Dot-separated version numbers | `17.0.8` | `version()`, `feature()`, `interim()`, `update()`, `patch()` |
| `PRE` | Pre-release information | `ea`, `internal` | `pre()` |
| `BUILD` | Build number | `7`, `12` | `build()` |
| `OPT` | Additional build information | `LTS`, `acme`, `zeta` | `optional()` |

Some **synthetic examples for learning the API**, without claiming any official JDK releases carry these labels:

~~~text
17                    VNUM only
17.0.8                VNUM with UPDATE
17-ea                 VNUM + PRE
17+7                  VNUM + BUILD
17.0.8+7-acme         VNUM + BUILD + OPT
17.0.8-ea+7-acme      VNUM + PRE + BUILD + OPT
17+-note              VNUM + OPT, without BUILD
17-ea-internal        VNUM + PRE + OPT, without BUILD
~~~

**Key takeaway:** `BUILD` and `OPT` are **not the same field**. When calling `compareToIgnoreOptional`, Java ignores the `OPT` part, **not** the entire `+BUILD`.

### Four Numeric Components of Java 10

~~~java
Runtime.Version v = Runtime.Version.parse("17.0.8+7-acme");

System.out.println(v.version()); // [17, 0, 8]
System.out.println(v.feature()); // 17
System.out.println(v.interim()); // 0
System.out.println(v.update());  // 8
System.out.println(v.patch());   // 0
~~~

- `feature`: feature release generation.
- `interim`: interim release index.
- `update`: update release index.
- `patch`: emergency fix index.

`version()` returns an unmodifiable `List<Integer>` consisting of the numeric parts **actually present in VNUM**. It does not append trailing zeros. Thus `version()` in the example is `[17, 0, 8]`, even though `patch()` returns 0.

The legacy-named accessors `major()`, `minor()`, and `security()` were **deprecated** when Java 10 clarified the version scheme. In new code, use `feature()`, `interim()`, `update()`, `patch()`.

## 2. `optional()` Differs from `build()` and `pre()`

The three key accessors have the signatures:

~~~java
Optional<String> pre()
Optional<Integer> build()
Optional<String> optional()
~~~

They all return `Optional` because the corresponding components **may be absent**. Yet their meanings differ:

~~~java
Runtime.Version tagged =
        Runtime.Version.parse("17.0.8+7-acme");

System.out.println(tagged.pre().isPresent());          // false
System.out.println(tagged.build().orElse(-1));          // 7
System.out.println(tagged.optional().orElse("(none)")); // acme
~~~

`build()` is the **integer** `7`; `optional()` is the **string** `"acme"`. When no extra part is present:

~~~java
Runtime.Version plain =
        Runtime.Version.parse("17.0.8+7");

System.out.println(plain.build().isPresent());    // true
System.out.println(plain.optional().isPresent()); // false
~~~

No `OPT` means `optional()` returns `Optional.empty()`, not an empty label filled in by Java. Avoid calling `optional().get()` unchecked because if absent it throws `NoSuchElementException`. Use `orElse`, `ifPresent`, `map`, or proper `Optional` handling.

### OPT Can Still Exist Without BUILD

~~~java
Runtime.Version v = Runtime.Version.parse("17+-note");

System.out.println(v.build().isPresent());       // false
System.out.println(v.optional().orElse("none"));  // note
~~~

Because the `VNUM+-OPT` form exists, do not deduce "if there is no build number, there cannot be optional info."

For the form with PRE and OPT:

~~~java
Runtime.Version v = Runtime.Version.parse("17-ea-internal");

System.out.println(v.pre().orElse("none"));      // ea
System.out.println(v.build().isPresent());       // false
System.out.println(v.optional().orElse("none")); // internal
~~~

This is why code that splits versions manually on `-` easily confuses **pre-release** with **optional build information**.

## 3. `compareTo()`: Full Rules

Signature:

~~~java
public int compareTo(Runtime.Version other)
~~~

The Javadoc specifies comparison precedence:

1. **`VNUM` sequence** — each numeric part compared **numerically**.
2. **`PRE`** — when VNUM is equal, a version with a pre-release label sorts **less than** one without a pre-release label.
3. **`BUILD`** — when the preceding two parts are equal, builds are compared numerically; absent build is **less than** present build.
4. **`OPT`** — finally compared lexicographically; if only one side has optional info, the side **without** it sorts smaller.

~~~java
var a = Runtime.Version.parse("17.0.8+7-acme");
var b = Runtime.Version.parse("17.0.8+7-zeta");

System.out.println(Integer.signum(a.compareTo(b))); // -1
~~~

VNUM, PRE, and BUILD are equal; `"acme"` precedes `"zeta"`, so `a` is less than `b` under **full** comparison.

**Do not check `compareTo(...) == -1` or `== 1` as a general guarantee.** The `int` return value only guarantees **negative, 0, or positive**. `Integer.signum` normalizes the result to `-1/0/1` for convenient printing or testing.

### One Side Missing `OPT`

~~~java
var plain = Runtime.Version.parse("17.0.8+7");
var tagged = Runtime.Version.parse("17.0.8+7-acme");

System.out.println(Integer.signum(plain.compareTo(tagged))); // -1
~~~

Being smaller is a **syntactic ordering** under the version-string contract, not a certification of build quality, patching, or security level.

### Different Build Numbers

~~~java
var build7 = Runtime.Version.parse("17.0.8+7-acme");
var build8 = Runtime.Version.parse("17.0.8+8-zeta");

System.out.println(Integer.signum(build7.compareTo(build8))); // -1
~~~

The number `7` is less than `8`; the optional suffix cannot override build order.

### Pre-Release vs. Official Release

~~~java
var early = Runtime.Version.parse("17.0.8-ea+7-acme");
var release = Runtime.Version.parse("17.0.8+7-acme");

System.out.println(Integer.signum(early.compareTo(release))); // -1
~~~

A version with PRE sorts lower than one without PRE given equal VNUMs. When comparing PRE labels, digit-only strings are compared numerically; non-purely-numeric strings are compared lexicographically with corresponding ordering per the Javadoc contract.

## 4. `compareToIgnoreOptional()`: Ignores **Only OPT**

Signature:

~~~java
public int compareToIgnoreOptional(Runtime.Version other)
~~~

This method performs the same comparison as `compareTo()` **except without considering the `OPT` part**, even when one side has optional info and the other does not.

It **still considers**:

- The `VNUM` numeric parts.
- The presence/content of the `PRE` pre-release label.
- The presence/numeric value of `BUILD`.

### When Only Optional Differs

~~~java
var a = Runtime.Version.parse("17.0.8+7-acme");
var b = Runtime.Version.parse("17.0.8+7-zeta");

System.out.println(Integer.signum(a.compareTo(b)));               // -1
System.out.println(Integer.signum(a.compareToIgnoreOptional(b))); // 0
~~~

`compareTo` distinguishes the two labels. `compareToIgnoreOptional` sees identical VNUM/PRE/BUILD and returns 0.

### When One Version Has No OPT

~~~java
var plain = Runtime.Version.parse("17.0.8+7");
var tagged = Runtime.Version.parse("17.0.8+7-acme");

System.out.println(plain.compareToIgnoreOptional(tagged)); // 0
~~~

Missing `OPT` or differing `OPT` **makes no difference** to the result when only this part differs.

### When BUILD Differs — Still Must Distinguish

~~~java
var a = Runtime.Version.parse("17.0.8+7-acme");
var b = Runtime.Version.parse("17.0.8+8-zeta");

System.out.println(Integer.signum(a.compareToIgnoreOptional(b))); // -1
~~~

This is the **most important counterexample**: `IgnoreOptional` in the method name **does not mean ignoring the build number**. It still concludes build 7 is less than build 8.

### When PRE Differs — Still Must Distinguish

~~~java
var early = Runtime.Version.parse("17.0.8-ea+7-acme");
var release = Runtime.Version.parse("17.0.8+7-zeta");

System.out.println(Integer.signum(
        early.compareToIgnoreOptional(release)
)); // -1
~~~

Because the early-access version has `PRE`, it is lower than the release version. Ignoring `OPT` does not mean ignoring the pre-release label.

### When OPT Is Present Without BUILD

~~~java
var optionalOnly = Runtime.Version.parse("17+-note");
var plain = Runtime.Version.parse("17");

System.out.println(Integer.signum(optionalOnly.compareTo(plain))); // 1
System.out.println(optionalOnly.compareToIgnoreOptional(plain));   // 0
~~~

Neither has PRE/BUILD; the only difference is optional `note`. Full comparison distinguishes them, while ignore-optional comparison does not.

## 5. Comparison Table of Boundary Cases

Symbols `<`, `=`, `>` indicate the sign of the result, not a specific `int`.

| A | B | `compareTo` | `compareToIgnoreOptional` | Reason |
| --- | --- | --- | --- | --- |
| `17.0.8+7-acme` | `17.0.8+7-zeta` | `<` | `=` | Only `OPT` differs |
| `17.0.8+7` | `17.0.8+7-acme` | `<` | `=` | One side lacks `OPT` |
| `17+-note` | `17` | `>` | `=` | Has `OPT`, neither has `BUILD` |
| `17.0.8+7-acme` | `17.0.8+8-zeta` | `<` | `<` | Different `BUILD` numbers |
| `17.0.8-ea+7-x` | `17.0.8+7-y` | `<` | `<` | PRE vs no PRE |
| `17.0.8+7-x` | `17.0.9+1-y` | `<` | `<` | Different VNUM |
| `17+7-x` | `21+1-y` | `<` | `<` | Different FEATURE |
| `17+7-x` | `17+7-x` | `=` | `=` | All parts identical |

Read the table by this rule: **only when all significant components before OPT are equivalent can ignoring OPT turn a non-zero comparison into 0**. If there is already a discrepancy in VNUM, PRE, or BUILD, both methods yield the same ordering direction.

## 6. How Does `equalsIgnoreOptional()` Differ from `equals()`?

`Runtime.Version` has two corresponding equality checks:

~~~java
boolean equals(Object other)
boolean equalsIgnoreOptional(Object other)
~~~

- `equals()`: both objects represent the **exact same full version string**.
- `equalsIgnoreOptional()`: two versions are equal **when ignoring only OPT**.

~~~java
var acme = Runtime.Version.parse("17.0.8+7-acme");
var zeta = Runtime.Version.parse("17.0.8+7-zeta");

System.out.println(acme.equals(zeta));               // false
System.out.println(acme.equalsIgnoreOptional(zeta)); // true
~~~

The Javadoc states consistency:

~~~text
a.compareTo(b) == 0
    consistent with
a.equals(b) == true

a.compareToIgnoreOptional(b) == 0
    consistent with
a.equalsIgnoreOptional(b) == true
~~~

Therefore, **choose a consistent policy**:

| Purpose | Order Comparison | Equality Check |
| --- | --- | --- |
| Identify/sort full version strings | `compareTo` | `equals` |
| Equivalent comparison disregarding `OPT` labels | `compareToIgnoreOptional` | `equalsIgnoreOptional` |

Do not infer `a.equals(b)` is true just because `a.compareToIgnoreOptional(b) == 0`. They are **two distinct notions of equivalence**, coexisting to serve different requirements.

## 7. `hashCode()` and Collections: An Easily Overlooked Trap

`Runtime.Version.hashCode()` is tied to **full `equals()`**. There is no `hashCodeIgnoreOptional()` in Java dedicated to `equalsIgnoreOptional()`.

### `HashSet` and `HashMap` Keep Two Builds Differing in OPT Separate

~~~java
var a = Runtime.Version.parse("17.0.8+7-acme");
var b = Runtime.Version.parse("17.0.8+7-zeta");

Set<Runtime.Version> set = new HashSet<>(List.of(a, b));

System.out.println(set.size()); // 2
~~~

Even though `a.equalsIgnoreOptional(b)` is true, `HashSet` still relies on normal `equals()`/`hashCode()`, so it does not merge them. `HashMap<Runtime.Version, V>` also distinguishes these two keys.

If you want to group builds by **logical version ignoring OPT**, create a logical key or grouping structure per business policy. Do not assume hash collections understand a separate `equalsIgnoreOptional` method.

### `TreeSet` Using Ignore-OPT Comparator Can Drop Labels

~~~java
var a = Runtime.Version.parse("17.0.8+7-acme");
var b = Runtime.Version.parse("17.0.8+7-zeta");

var full = new TreeSet<Runtime.Version>();
full.add(a);
full.add(b);

var ignoring = new TreeSet<Runtime.Version>(
        Runtime.Version::compareToIgnoreOptional
);
ignoring.add(a);
ignoring.add(b);

System.out.println(full.size());     // 2
System.out.println(ignoring.size()); // 1
~~~

`TreeSet` determines duplicate elements by the **comparator's result**. When the comparator returns 0, it keeps one element even when `equals()` between them is false.

Risks:

1. Losing an optional label that logs/audits/build inventory need to retain.
2. An `OPT`-ignoring comparator is **inconsistent with full `equals()`** when labels differ. The `TreeSet`/`SortedSet` Javadoc warns that a comparator inconsistent with equals may fail to obey the full `Set` contract.
3. A `TreeMap` using the same comparator can also treat two keys differing in `OPT` as the **same key**, overwriting or replacing values.

If the goal is preserving every artifact, use **natural ordering `compareTo()`** or a full key. Only use the ignore-optional comparator when **intentionally merging** versions differing in `OPT` is defined, tested, and documented.

## 8. Complete Java 17+ Program with Deterministic Stdout

Save the code to **`VersionOptionalKnowledgeDemo.java`**:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.TreeSet;

public class VersionOptionalKnowledgeDemo {
    private static void compare(
            String label, Runtime.Version a, Runtime.Version b) {

        System.out.println(label + " full sign: "
                + Integer.signum(a.compareTo(b)));
        System.out.println(label + " ignore sign: "
                + Integer.signum(a.compareToIgnoreOptional(b)));
        System.out.println(label + " equals: "
                + a.equals(b));
        System.out.println(label + " equalsIgnore: "
                + a.equalsIgnoreOptional(b));
    }

    public static void main(String[] args) {
        Runtime.Version acme =
                Runtime.Version.parse("17.0.8+7-acme");
        Runtime.Version zeta =
                Runtime.Version.parse("17.0.8+7-zeta");
        Runtime.Version noOpt =
                Runtime.Version.parse("17.0.8+7");

        System.out.println("version parts: " + acme.version());
        System.out.println("feature/interim/update/patch: "
                + acme.feature() + "/" + acme.interim() + "/"
                + acme.update() + "/" + acme.patch());
        System.out.println("pre: "
                + acme.pre().orElse("(none)"));
        System.out.println("build: "
                + acme.build().orElse(-1));
        System.out.println("optional: "
                + acme.optional().orElse("(none)"));
        System.out.println("plain optional present: "
                + noOpt.optional().isPresent());

        compare("different opt", acme, zeta);
        compare("missing opt", noOpt, acme);
        compare(
                "different build",
                acme,
                Runtime.Version.parse("17.0.8+8-zeta")
        );
        compare(
                "ea vs release",
                Runtime.Version.parse("17.0.8-ea+7-acme"),
                acme
        );
        compare(
                "optional no build",
                Runtime.Version.parse("17+-note"),
                Runtime.Version.parse("17")
        );

        var full = new TreeSet<Runtime.Version>();
        full.add(acme);
        full.add(zeta);

        var ignoring = new TreeSet<Runtime.Version>(
                Runtime.Version::compareToIgnoreOptional
        );
        ignoring.add(acme);
        ignoring.add(zeta);

        System.out.println("full TreeSet size: " + full.size());
        System.out.println("ignore TreeSet size: " + ignoring.size());
        System.out.println("HashSet size: "
                + new HashSet<>(List.of(acme, zeta)).size());

        System.out.println("Java 17+ supported: "
                + (Runtime.version().feature() >= 17));

        try {
            Runtime.Version.parse("17.0");
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid trailing zero: IllegalArgumentException"
            );
        }
    }
}
~~~

Compile and run:

~~~bash
javac VersionOptionalKnowledgeDemo.java
java VersionOptionalKnowledgeDemo
~~~

Output **verified on the JDK**, independent of the current vendor/JVM label because all version pairs are fixtures:

~~~text
version parts: [17, 0, 8]
feature/interim/update/patch: 17/0/8/0
pre: (none)
build: 7
optional: acme
plain optional present: false
different opt full sign: -1
different opt ignore sign: 0
different opt equals: false
different opt equalsIgnore: true
missing opt full sign: -1
missing opt ignore sign: 0
missing opt equals: false
missing opt equalsIgnore: true
different build full sign: -1
different build ignore sign: -1
different build equals: false
different build equalsIgnore: false
ea vs release full sign: -1
ea vs release ignore sign: -1
ea vs release equals: false
ea vs release equalsIgnore: false
optional no build full sign: 1
optional no build ignore sign: 0
optional no build equals: false
optional no build equalsIgnore: true
full TreeSet size: 2
ignore TreeSet size: 1
HashSet size: 2
Java 17+ supported: true
invalid trailing zero: IllegalArgumentException
~~~

**Output explanation:**

1. VNUM actually has three parts; the patch accessor returns 0. `build=7`, `optional=acme` show they are distinct.
2. `different opt` / `missing opt`: full comparison differs, ignoring OPT compares to 0; `equalsIgnoreOptional` returns true.
3. `different build`: even with OPT ignored, BUILD=7 is still less than BUILD=8.
4. `ea vs release`: PRE=ea is lower than non-PRE; both comparisons yield negative values.
5. `optional no build`: `17+-note` and `17` both lack build, differing only in label. Ignoring the label yields 0.
6. Natural `TreeSet` keeps the two distinct strings, the ignore-OPT comparator collapses them to one, and `HashSet` keeps both.
7. `Runtime.version().feature() >= 17` is always true when executed on JDK 17+, without printing a specific runtime version.
8. `17.0` is an invalid version number because it ends with 0; the parser throws `IllegalArgumentException`.

## 9. Other Ordering Rules Worth Knowing

### Version Numbers Are Compared Numerically

~~~java
var eight = Runtime.Version.parse("17.0.8");
var ten = Runtime.Version.parse("17.0.10");

System.out.println(eight.compareToIgnoreOptional(ten) < 0);
// true
~~~

`8 < 10` by **numeric value**. String comparison `String.compareTo` can reach the wrong conclusion, so never use text comparison to decide Java versions.

If two numeric sequences differ in length, the element present on the longer side is compared according to Javadoc rules; `17.0.8` and `17.0.8.1` are not equivalent. The `OPT` part cannot reverse the ordering of VNUM.

### Pre-Release Differs from Release

- For equal VNUM, having PRE is always lower than not having PRE.
- Digit-only PRE is compared numerically.
- Alphabetic PRE is compared lexicographically.
- Numeric PRE is less than non-purely-numeric PRE at the PRE comparison step.

Do not look for `"ea"` at an arbitrary spot in the string: only `pre()` tells you whether that part is genuinely a pre-release.

### Build Number Still Matters

Absent BUILD sorts smaller than present BUILD if preceding components are equal. When both have BUILD, numbers are compared **numerically**. Therefore `17+7-zeta` is less than `17+12-acme` under both comparisons, even though `zeta` sorts after `acme` alphabetically.

### Optional Cannot Evaluate Support Status

Under JEP 322, an `OPT` label starting with `LTS` may indicate a line given long-term support by the implementor. However:

- This is not a guarantee of **currently being supported** at execution time.
- The `LTS` label does not replace checking vendor, support expiration, security advisories, or usage rights.
- Two builds with identical VNUM/BUILD but different optional info may differ in actual binary artifact, checksum, provenance, or packaging policy.

`compareToIgnoreOptional` is an **ordering policy**, not a check of binary or security equivalence.

## 10. Using in Applications: When to Ignore Optional, When Not To?

| Scenario | Consideration | Reason |
| --- | --- | --- |
| Checking if JVM has Java feature 17+ | `Runtime.version().feature() >= 17` | No need to compare `OPT` labels |
| Comparing full version strings for inventory | `compareTo()`, `equals()`, `toString()` | Avoids losing information |
| Comparing update milestones where policy ignores `OPT` | `compareToIgnoreOptional()` | Still evaluates VNUM/PRE/BUILD |
| Checking same version milestone ignoring labels | `equalsIgnoreOptional()` | Consistent with comparator |
| Identifying a specific artifact or vendor build | Retain `OPT` and provenance metadata | Do not merge distinct builds |
| Full version sorting in `TreeSet` | Natural order `compareTo()` | Avoids dropping elements |
| Using `TreeSet` as a set of OPT-ignored milestones | Ignore-OPT comparator, **if intentional** | Must accept merging and equals-inconsistency warning |
| Key in `HashMap` | Full `equals/hashCode` | HashMap has no ignore-OPT policy |
| Comparing Maven, SemVer, or custom library versions | Parser/policy of that version system | `Runtime.Version` does not handle all versions |

### When You Only Need to Check the Current Java Feature

~~~java
int feature = Runtime.version().feature();

if (feature >= 17) {
    // JVM has feature version at least 17.
}
~~~

This is code **inside a method**. Do not rely on `System.getProperty("java.version").compareTo("17")`; that is string comparison, not structured version comparison.

### When You Need a Specific Update/Build Threshold

~~~java
Runtime.Version minimum =
        Runtime.Version.parse("17.0.8+7");

Runtime.Version actual =
        Runtime.version();

boolean meetsThreshold =
        actual.compareToIgnoreOptional(minimum) >= 0;
~~~

The snippet illustrates the comparison; it does not guarantee **feature compatibility, security patches, or distributor equivalence**. If policy needs PRE/BUILD included, the comparison above fits version ordering; if policy needs to verify `OPT` labels or vendors, add dedicated checks instead of ignoring them.

A build with backported security patches might not have a version number that compares like another vendor's release. Never judge runtime safety by version comparison alone.

## 11. `Runtime.version()` Is Not the Same as `Runtime.Version.parse(...)`

~~~java
Runtime.Version running = Runtime.version();

Runtime.Version fixture =
        Runtime.Version.parse("17.0.8+7-acme");
~~~

- `Runtime.version()` reflects the **running Java runtime**.
- `Runtime.Version.parse(String)` constructs a version from the **supplied string**, without requiring that version to exist or be installed on the machine.

In unit tests, use explicit fixtures so tests do not break when CI upgrades from JDK 17 to JDK 21 or newer.

~~~java
var a = Runtime.Version.parse("17.0.8+7-acme");
var b = Runtime.Version.parse("17.0.8+7-zeta");

boolean sameIgnoringOpt =
        a.compareToIgnoreOptional(b) == 0;

// sameIgnoringOpt is always true on a compliant Java API.
~~~

Do not print `Runtime.version().toString()` and assert a fixed stdout if you do not control the runtime. The complete program in this lesson only prints a boolean guaranteed true on Java 17+.

## 12. Malformed Parsing and Exception Handling

A valid version number obeys important rules:

- Numeric components cannot have invalid leading zeros.
- VNUM starts with a positive number.
- The **last** element of VNUM cannot be 0.
- VNUM may be longer than four numeric parts, even though the first four have primary semantic names.
- PRE/BUILD/OPT must follow the positions and syntax defined by `Runtime.Version.parse`.

Examples:

~~~java
Runtime.Version.parse("17");           // valid
Runtime.Version.parse("17.0.8");       // valid
Runtime.Version.parse("17.0.8+7-LTS"); // valid

// Error: VNUM ends with 0.
// Runtime.Version.parse("17.0");

// Error: 00 is a numeric part with a leading zero.
// Runtime.Version.parse("17.00.8");
~~~

With data coming from users or configuration files, `parse` can throw `IllegalArgumentException` if the string is malformed. `compareTo` and `compareToIgnoreOptional` throw `NullPointerException` if the other version argument is `null`.

~~~java
static Runtime.Version parseRequiredVersion(String raw) {
    try {
        return Runtime.Version.parse(raw);
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
                "Invalid version string", ex
        );
    }
}
~~~

This is an **illustrative method inside a class**, not a standalone program. In environments with untrusted input, do not dump raw input verbatim into logs or public error messages if it may contain sensitive data.

### Do Not `split("-")` or `split("+")` to Simulate IgnoreOptional

~~~java
// Conceptually wrong: take everything before '-' as the version.
// String simplified = text.split("-")[0];
~~~

`-` can introduce **PRE**, a component that must **be kept in ignore-OPT comparison**. It can also appear within `OPT`. `+` can introduce BUILD or the `+-OPT` sequence. Therefore, arbitrary string slicing cannot accurately replicate Java's algorithm.

**Solution:** parse the version with `Runtime.Version.parse`, then call `compareToIgnoreOptional` directly.

## 13. Cases That Need Testing

A good test suite isolates **each component**:

| Test | Expected `compareToIgnoreOptional` | Expected `compareTo` |
| --- | --- | --- |
| Same VNUM/PRE/BUILD, different OPT | 0 | Non-zero |
| Same VNUM/PRE/BUILD, OPT absent on one side | 0 | Non-zero |
| BUILD 7 vs BUILD 8 | Non-zero | Non-zero |
| PRE vs no PRE | Non-zero | Non-zero |
| Different VNUM | Non-zero | Non-zero |
| All components identical | 0 | 0 |
| Has OPT without BUILD | Ignores OPT | Still considers OPT |
| Invalid string `17.0` | Fails to parse | `IllegalArgumentException` |
| Compare with `null` | `NullPointerException` | `NullPointerException` |

Also test **consistency with equalsIgnoreOptional**:

~~~java
Runtime.Version a =
        Runtime.Version.parse("17.0.8+7-acme");
Runtime.Version b =
        Runtime.Version.parse("17.0.8+7-zeta");

if ((a.compareToIgnoreOptional(b) == 0)
        != a.equalsIgnoreOptional(b)) {
    throw new AssertionError("Comparison inconsistent");
}
~~~

Other properties worth testing if using a comparator for sorting:

1. Antisymmetry of sign: `sign(compare(a,b)) == -sign(compare(b,a))`.
2. Transitivity of ordering.
3. Are all cases where the comparator returns 0 **intentionally** treated as equivalent by the application?
4. Does the remaining element count in `TreeSet` match the problem's intent?

Do not use `equalsIgnoreOptional` returning true to assert that two Versions must have equal `hashCode`s: the object's hashCode contract is tied to full `equals`.

## 14. Common Mistakes

| Misconception | Where It Fails | How to Fix |
| --- | --- | --- |
| "Ignore optional means ignore the whole build." | BUILD differs from OPT; build numbers are still compared. | Test `+7` vs `+8`. |
| "Without BUILD, OPT cannot exist." | The `VNUM+-OPT` form is valid. | Use `optional()` and `build()` separately. |
| "Ignoring optional also ignores PRE." | PRE is a higher-precedence comparison component. | Test `-ea` vs release. |
| "`compareToIgnoreOptional==0` implies `equals==true`." | `equals` compares all of OPT. | Use `equalsIgnoreOptional`. |
| "`HashSet` merges too when `equalsIgnoreOptional` is true." | HashSet uses normal equals/hashCode. | Design a separate logical key. |
| "`TreeSet` with ignore-OPT comparator still keeps all builds." | Comparator returning 0 makes Set merge them. | Natural order when full artifacts are needed. |
| "`compareTo` always returns -1 or 1." | Only guarantees negative/0/positive. | Use `Integer.signum`. |
| "Comparing `String` is enough." | Lexicographical fails on numbers 8 and 10. | Parse into `Runtime.Version`. |
| "Splitting at `-` removes OPT." | `-` also introduces PRE. | Use the standard API. |
| "`optional().get()` always has data." | `OPT` can be absent. | Use `orElse`/`ifPresent`. |
| "`optional()` is the build number." | `optional` is String; build is Integer. | Read the right accessor. |
| "`LTS` in OPT proves it is currently secure." | It is an extra label; verify with distributor. | Check advisories/support separately. |
| "Use `Runtime.Version` for all SemVer versions." | Java syntax/comparison differs from library schemes. | Use an appropriate version policy. |
| "`Runtime.Version.parse` checks installed JDKs." | It only parses strings. | Use `Runtime.version()` when needed. |
| "`major/minor/security` are recommended in new code." | Those names are deprecated per JEP 322. | Use `feature/interim/update/patch`. |
| "Identity comparison `==` is enough." | `Runtime.Version` is a value-based class. | Use `equals` or `equalsIgnoreOptional`. |

## 15. Self-Check Exercises

### Exercise 1 — Two Builds Differing Only in Label

~~~java
var x = Runtime.Version.parse("21+12-LTS");
var y = Runtime.Version.parse("21+12-vendor");
~~~

Determine `x.compareToIgnoreOptional(y) == 0`, `x.equals(y)`, `x.equalsIgnoreOptional(y)`.

**Answer:** `true`, `false`, `true`. Both have the same VNUM/BUILD, differing only in OPT.

### Exercise 2 — How Much Does BUILD Matter?

~~~java
var x = Runtime.Version.parse("21+12-LTS");
var y = Runtime.Version.parse("21+13-vendor");
~~~

Does `x.compareToIgnoreOptional(y)` equal 0?

**Answer:** No. BUILD=12 is less than BUILD=13, yielding a negative result. The method only ignores **OPT**.

### Exercise 3 — PRE Is Not Ignored

~~~java
var x = Runtime.Version.parse("21-ea+12-LTS");
var y = Runtime.Version.parse("21+12-vendor");
~~~

**Answer:** `x.compareToIgnoreOptional(y) < 0` because a version with PRE sorts before a version without PRE having the same VNUM.

### Exercise 4 — Empty Optional

~~~java
var v = Runtime.Version.parse("21+12");

System.out.println(v.optional().isPresent());
System.out.println(v.build().orElse(-1));
~~~

**Stdout:**

~~~text
false
12
~~~

### Exercise 5 — `TreeSet` and `HashSet`

~~~java
var a = Runtime.Version.parse("17+7-first");
var b = Runtime.Version.parse("17+7-second");
~~~

What sizes do a standard `HashSet` and a `TreeSet` with comparator `Runtime.Version::compareToIgnoreOptional` have if both `a` and `b` are added?

**Answer:** `HashSet` has 2, `TreeSet` with ignore-OPT comparator has 1. If every artifact must be recorded, this `TreeSet` choice is unsuitable.

### Exercise 6 — Checking Feature

An application requires Java feature 17 or higher. What is the recommended way?

**Answer:** `Runtime.version().feature() >= 17`. Do not compare `java.version` strings lexicographically and no need to inspect `OPT` if only checking feature.

### Exercise 7 — OPT Present Without BUILD

~~~java
var v = Runtime.Version.parse("21+-note");
~~~

**Answer:** `v.optional().orElse("none")` returns `"note"`; `v.build().isPresent()` returns `false`. Their presence is independent.

## 16. Summary and Official Documentation

- `Runtime.Version` is the API for Java version strings, since Java 9 and still current.
- Java 10 explicitly defined `FEATURE.INTERIM.UPDATE.PATCH`; use `feature()`, `interim()`, `update()`, `patch()`, avoiding deprecated accessors.
- **`compareTo()` compares VNUM → PRE → BUILD → OPT.**
- **`compareToIgnoreOptional()` still compares VNUM, PRE, BUILD; it only ignores OPT.**
- `build()` returns `Optional<Integer>`, `optional()` returns `Optional<String>`; `OPT` can appear even without a BUILD number.
- `compareToIgnoreOptional() == 0` aligns with `equalsIgnoreOptional()`, **not** implying full `equals()` is true.
- `HashSet` uses full `equals/hashCode`; `TreeSet` with an ignore-optional comparator can merge differently labeled builds.
- `Runtime.version()` reads the real runtime; `Runtime.Version.parse` builds fixtures from strings.
- Only use version comparison to enforce **version ordering policy**; do not use it in place of verifying binary provenance, support status, or security patches.

Applicable official documentation:

- [Java SE 17 — `Runtime.Version`, `optional`, `compareToIgnoreOptional`, `equalsIgnoreOptional`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.Version.html)
- [Java SE 10 — `Runtime.Version`](https://docs.oracle.com/javase/10/docs/api/java/lang/Runtime.Version.html)
- [Java SE 17 — `Runtime.version()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html#version())
- [Java SE 17 — `TreeSet`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/TreeSet.html)
- [OpenJDK — JEP 322: Time-Based Release Versioning](https://openjdk.org/jeps/322)

**Conclusion:** If you want two Java versions **differing only in `OPT` metadata** to be treated as equivalent, use `compareToIgnoreOptional()` together with `equalsIgnoreOptional()`. But do not overlook `PRE`, do not forget `BUILD`, and do not let an ignore-OPT ordering drop distinct builds that the system needs to track.