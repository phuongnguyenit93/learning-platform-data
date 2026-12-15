# pre(), build(), and optional() in Runtime.Version (Java 10+)

## 1. Problem: A Java Version Has Different Pieces of Information

When inspecting a JDK or JVM, you may encounter strings such as:

```text
10
10-ea
10+-ea
10-ea+5
17.0.10+7-LTS
21+35
```

All these strings look like "version numbers," but they **do not say the same thing**:

- `10` carries only a **version number**.
- `10-ea` has a **pre-release** label `ea`.
- `10+-ea` has **optional** information `ea`, and **no** pre-release label.
- `10-ea+5` carries both the pre-release label `ea` and **build number** `5`.
- `17.0.10+7-LTS` carries version number `17.0.10`, **build** `7`, and extra label `LTS`.
- `21+35` has FEATURE=21 and build=35, with no pre-release or optional data.

Since Java 9, `java.lang.Runtime.Version` has represented a structured version string. With the **time-based release versioning** model clarified in Java 10 (JEP 322), this class remains the standard way to **parse and compare Java versions** instead of splitting strings on `.`, `-`, and `+` by guesswork.

The three central methods are:

```java
java.util.Optional<String> pre = version.pre();
java.util.Optional<Integer> build = version.build();
java.util.Optional<String> extra = version.optional();
```

Here `version` is a validly created variable of type `Runtime.Version`. This is **an illustrative snippet inside a method body**, not a standalone program.

### Lesson Objectives

After this lesson you should be able to:

1. Distinguish **version number**, **pre-release identifier**, **build number**, and **optional metadata**.
2. Read the exact return types of `pre()`, `build()`, and `optional()`.
3. Reliably distinguish `10-ea` from `10+-ea`.
4. Avoid confusing `build()` with `feature()` or `update()`.
5. Use `Optional` safely when a component is absent.
6. Understand how pre/build/optional affect `compareTo()`, `compareToIgnoreOptional()`, `equals()`, and `equalsIgnoreOptional()`.
7. Distinguish a version **parsed from text** from the **actual running runtime** version.
8. Avoid inferring LTS contracts, stability, or security from a string label alone.

All concepts presented **remain applicable in modern Java**. The complete example can compile with `javac --release 10` and uses no deprecated Java accessors.

## 2. What Is Runtime.Version?

`Runtime.Version` is a nested class of `java.lang.Runtime` describing **a version string of a Java SE implementation**. You can obtain this object from two primary sources:

```java
// A. Version of the JVM currently running this code:
Runtime.Version actualRuntime = Runtime.version();

// B. A specific string to parse:
Runtime.Version example = Runtime.Version.parse("21.0.2+13-LTS");
```

The two approaches have different meanings:

- `Runtime.version()` reads the version of the **current runtime**.
- `Runtime.Version.parse(text)` only **parses the text you supply**. It does not verify that the corresponding JDK is installed, does not download any JDK, does not confirm the release actually exists, and does not verify a vendor support contract.

For example, parsing `"25.0.1+8-LTS"` on a JVM 17 or 24 **does not turn that JVM into Java 25**. It is a version-string representation, not a runtime switching facility.

Related accessors:

| API | Return Type | Content |
| --- | --- | --- |
| `feature()` | `int` | Feature release number, e.g., 21 |
| `interim()` | `int` | INTERIM part or 0 when absent |
| `update()` | `int` | UPDATE part or 0 when absent |
| `patch()` | `int` | PATCH part or 0 when absent |
| `version()` | `List<Integer>` | Sequence of **numeric** components, excluding pre/build/optional |
| **`pre()`** | **`Optional<String>`** | Pre-release label, when present |
| **`build()`** | **`Optional<Integer>`** | Build number, when present |
| **`optional()`** | **`Optional<String>`** | Additional build info, when present |
| `toString()` | `String` | Version representation string |

**Important note:** `version()` is not "everything in the version string"; it only contains the numeric sequence. To know whether `ea`, build, or an extra suffix is present, you must read the dedicated accessors.

## 3. Version String Grammar and Positions of pre/build/optional

According to the `Runtime.Version` Javadoc and JEP 322, a version string is formed from `$VNUM` (numeric version sequence) and optional parts in one of three forms:

```text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM+-$OPT
```

Where:

- `$VNUM`: dot-separated sequence of numbers; no **trailing** `0` component. The first four parts have roles FEATURE.INTERIM.UPDATE.PATCH.
- `$PRE`: pre-release identifier of ASCII letters and digits, e.g., `ea` or `internal`.
- `$BUILD`: a non-negative integer, e.g., `0`, `5`, or `35`; not the `UPDATE` release number.
- `$OPT`: additional build identifying information chosen by the implementor, e.g., `LTS` or `lab`.

**Pay attention to separators**:

- A `-` **immediately after VNUM** in `10-ea` introduces **PRE**.
- A `+` immediately after VNUM in `21+35` introduces numeric **BUILD**.
- A `-` **after the BUILD number** in `17+35-LTS` introduces **OPT**.
- The sequence `+-` in `10+-ea` introduces **OPT** with **no BUILD**.
- If PRE is present without BUILD, the form `11-internal-lab` has PRE=`internal` and OPT=`lab`.

Therefore, `-` **does not always introduce a pre-release**. You must look at **where it appears in the string structure**.

### Component Positioning Examples

| String | `pre()` | `build()` | `optional()` |
| --- | --- | --- | --- |
| `10` | empty | empty | empty |
| `10-ea` | `ea` | empty | empty |
| `10+-ea` | empty | empty | `ea` |
| `10-ea+5` | `ea` | `5` | empty |
| `11-internal-lab` | `internal` | empty | `lab` |
| `17.0.10+7-LTS` | empty | `7` | `LTS` |
| `21+35` | empty | `35` | empty |
| `21.0.2+13-vendor` | empty | `13` | `vendor` |

These strings are **fixtures for learning the parsing API**; the existence of a valid string does not prove an official release with that identifier exists.

## 4. pre(): Identifying the Pre-Release Label

Signature:

```java
public java.util.Optional<String> pre()
```

`pre()` returns an `Optional<String>` containing the pre-release label if the string has a `$PRE` component. Otherwise, it returns `Optional.empty()`.

```java
Runtime.Version candidate = Runtime.Version.parse("21-ea+12");
System.out.println(candidate.pre().orElse("none")); // ea

Runtime.Version version = Runtime.Version.parse("21+12");
System.out.println(version.pre().orElse("none")); // none
```

`ea` is typically used for *early access*; `internal` is typically used for internal development builds. However, the specification allows any valid alphanumeric label and **does not force all providers to use the exact same word** for support status or release stage.

### When Pre-Release Is Present, What the API Guarantees

- For **parsing**, the label exists in `pre()`.
- For **version comparison**, given identical numeric components, a version **with PRE** is considered **less than** a version without PRE.
- An all-digit PRE label is compared numerically; a non-purely-numeric label uses lexicographical ordering per the `compareTo` contract.

Example:

```java
var early = Runtime.Version.parse("21-ea+20");
var general = Runtime.Version.parse("21+1");

System.out.println(early.compareTo(general) < 0); // true
```

Build 20 of the version with PRE **does not make it greater** than the non-PRE version with build 1, because comparison rules check PRE **before** BUILD.

### What You Should Not Infer from pre()

- `pre().isEmpty()` **does not by itself prove** an artifact is officially GA or vendor-supported.
- `pre()` is only version-string information; it **does not query release websites or digital signatures**.
- `ea` is not a standardized quality scale across all vendors.
- Looking at PRE alone is insufficient to determine whether a build is suitable for production deployment, licensing, or security.

If a system has a policy blocking pre-releases, that is **an application business rule**, which must be combined with vendor metadata, artifact provenance, and organization-approved release channels.

## 5. build(): Build Number of the Version String

Signature:

```java
public java.util.Optional<Integer> build()
```

When a version string has a `+$BUILD` part with a valid number, `build()` returns `Optional<Integer>`. If there is no build, the method returns an empty Optional.

```java
var a = Runtime.Version.parse("21+35");
System.out.println(a.build().orElse(-1)); // 35

var b = Runtime.Version.parse("21");
System.out.println(b.build().isPresent()); // false
```

**Do not confuse** `build()` with:

- `feature()`: feature release counter.
- `update()`: update release on a line.
- `patch()`: emergency patch counter.
- Class-file version / Java language target of `javac`.
- The build number of the running application itself (which can be completely different).

Example:

```java
Runtime.Version v = Runtime.Version.parse("17.0.10+7-LTS");

System.out.println(v.feature());  // 17
System.out.println(v.update());   // 10
System.out.println(v.build().orElse(-1)); // 7
```

Here `UPDATE=10` while `BUILD=7`. There is no equivalence such as "10th update means build number 10."

### Absent Build Is Not Build Zero

`Optional.empty()` represents the **absence of a BUILD component** in the string. It differs from a BUILD component with numeric value `0`, since the grammar allows `$BUILD=0`.

Parseable illustrative example:

```java
var noBuild = Runtime.Version.parse("21");
var buildZero = Runtime.Version.parse("21+0");

System.out.println(noBuild.build().isPresent()); // false
System.out.println(buildZero.build().orElse(-1)); // 0
```

Therefore, do not use `build().orElse(0)` and treat 0 as "no build" when the application needs to preserve the distinction. Use `isPresent()`, `map(...)`, or a result model storing both presence/absence state.

### Build Number Is Not an Update Tally

The Javadoc notes that the build number increments across promoted builds and resets per rules when the VNUM part changes. Do not use BUILD to deduce security patch counts, resolved CVEs, stability level, or total commits. To know what is inside a release, read the release notes and security advisories of that **exact distribution**.

## 6. optional(): Additional Build Information

Signature:

```java
public java.util.Optional<String> optional()
```

`optional()` returns the `$OPT` part if present. It is **additional identifying information** about the build, for example:

```java
var release = Runtime.Version.parse("17.0.10+7-LTS");
System.out.println(release.optional().orElse("none")); // LTS

var internal = Runtime.Version.parse("11-internal-lab");
System.out.println(internal.optional().orElse("none")); // lab
```

Key points:

- `$OPT` does not belong to the four elements FEATURE/INTERIM/UPDATE/PATCH.
- `$OPT` is **not necessarily a pre-release label**.
- `$OPT` may hold vendor/implementor-supplied info; there is no fixed universal value set shared across every distribution.
- Only when **the string actually has an optional part** is `optional().isPresent()` true.

### optional() Can Exist While build() Is Empty

Special case:

```java
var v = Runtime.Version.parse("10+-ea");

System.out.println(v.pre().orElse("none"));      // none
System.out.println(v.build().isPresent());        // false
System.out.println(v.optional().orElse("none"));  // ea
```

`10+-ea` has OPT=`ea` and no PRE. Do not write code saying "if the string contains `ea`, it is definitely a pre-release." Structural position matters more than substring occurrence.

### Meaning of the LTS Label in optional

JEP 322 describes a convention whereby implementors may place `LTS` in the optional info for long-term-supported lines. Example:

```text
21.0.2+13-LTS
```

At the parsing level, the information is simply:

```text
pre = absent
build = 13
optional = LTS
```

It is **not a long-term support certificate**. Actual support duration, commercial terms, security updates, and artifact distribution depend on the vendor, JDK line, support program, and time of inspection.

**Do not use** `version.optional().orElse("").contains("LTS")` as the sole criterion for selecting a production runtime. A distribution may have different support cycles or present metadata differently. Rely on the exact vendor's support roadmap.

## 7. Extremely Error-Prone Case: 10-ea and 10+-ea

Compare two strings:

```java
var x = Runtime.Version.parse("10-ea");
var y = Runtime.Version.parse("10+-ea");
```

Results:

| Question | `10-ea` | `10+-ea` |
| --- | --- | --- |
| Has PRE label? | Yes: `ea` | No |
| Has BUILD? | No | No |
| Has OPT? | No | Yes: `ea` |
| `pre().isPresent()` | `true` | `false` |
| `optional().isPresent()` | `false` | `true` |

This is an example explicitly highlighted in the `Runtime.Version` Javadoc. Even though both strings contain the exact letters `ea`, their **structural meanings differ**.

Anti-pattern:

```java
boolean isEarly = version.toString().contains("ea");
```

This fails to distinguish PRE from OPT; it can even falsely match an extra string used by a build creator for another purpose.

If you want to check the PRE label itself:

```java
boolean hasEaPreLabel = version.pre()
        .map("ea"::equals)
        .orElse(false);
```

This is only a **feature check on parsed metadata**, not a substitute for verifying release channels or deployment policy.

## 8. Handling the Three Optionals Safely and with the Right Types

All three methods **never return `null`**; instead they return an `Optional` object that may or may not contain a value.

Important difference in generic type:

```java
java.util.Optional<String> pre = version.pre();
java.util.Optional<Integer> build = version.build();
java.util.Optional<String> extra = version.optional();
```

Because `build()` is `Optional<Integer>`, the following **does not compile**:

```java
// WRONG:
// String label = version.build().orElse("unknown");
// Expected Integer, not String.
```

Correct way to convert to a string:

```java
String label = version.build()
        .map(String::valueOf)
        .orElse("unknown");
```

If you want to log a parsed version:

```java
static String metadata(Runtime.Version version) {
    String pre = version.pre().orElse("-");
    String build = version.build()
            .map(String::valueOf)
            .orElse("-");
    String optional = version.optional().orElse("-");

    return "pre=" + pre + ", build=" + build
            + ", optional=" + optional;
}
```

This is an illustrative method to place in a class, callable with a valid `Version` object.

### Do Not Call Optional.get() Unconditionally

```java
// Can throw NoSuchElementException if build is absent:
// int n = version.build().get();
```

Better alternatives:

```java
version.build().ifPresent(n -> System.out.println("build=" + n));
```

Or:

```java
int n = version.build()
        .orElseThrow(() -> new IllegalArgumentException(
                "Build number is required by this operation"));
```

Only use `orElseThrow` when **business logic genuinely requires** a build number. A version string without BUILD can still be valid, like `"10"`; missing build is **not a parse error by default**.

### Do Not Equate Missing Values with Empty Strings

By grammar, a present metadata field must contain a valid value. `Optional.empty()` from `pre()/build()/optional()` means **that component is absent**, not an empty String "filled in by default" by the parser.

Data policies may output `"<absent>"` or `"none"` for display, but remember that this is an **application-chosen label**, not part of the original version.

## 9. Comparing Versions: Why Can optional() Change the Result?

`Runtime.Version` provides two main ways to compare:

```java
int full = a.compareTo(b);
int withoutExtra = a.compareToIgnoreOptional(b);
```

Per the Javadoc, `compareTo()` checks in order:

1. Sequence of **version numbers**.
2. **Pre-release identifier**.
3. **Build number**.
4. **Optional information**.

Specifically:

- A version with PRE comes **before** a version without PRE if the numeric sequences are equal.
- All-numeric PRE labels are compared numerically; non-purely-numeric labels are compared lexicographically.
- A version **without BUILD** is less than a version with BUILD if preceding parts are equal.
- OPT is compared lexicographically; a version with OPT is greater than a version without OPT if preceding parts are equal.

The `compareToIgnoreOptional` form keeps the comparison logic above **while ignoring only the OPT component**. It still evaluates **version numbers, PRE, and BUILD**.

### Example of Two Builds Differing Only in OPT

```java
Runtime.Version a = Runtime.Version.parse("21.0.2+13-LTS");
Runtime.Version b = Runtime.Version.parse("21.0.2+13-vendor");

System.out.println(a.equals(b));                     // false
System.out.println(a.equalsIgnoreOptional(b));       // true
System.out.println(a.compareTo(b) != 0);             // true
System.out.println(a.compareToIgnoreOptional(b) == 0); // true
```

Both versions have the same VNUM and BUILD, and no PRE; only OPT differs. Thus:

- **Full version** comparison shows the two strings are not wholly identical.
- **Ignore-optional** comparison shows the remaining parts are equivalent per the API.

This is useful when you want to compare release lines and builds by defined rules while ignoring descriptive extra labels. However, it does **not** mean the two binary artifacts are identical or have the same security content.

### When BUILD Differs, They Still Differ After Ignore-Optional

```java
var x = Runtime.Version.parse("21+13-LTS");
var y = Runtime.Version.parse("21+14-vendor");

System.out.println(x.compareToIgnoreOptional(y) < 0); // true
```

Because BUILD=13 differs from BUILD=14, ignoring OPT does not make the two versions equal.

### When PRE Differs, They Also Still Differ

```java
var ea = Runtime.Version.parse("21-ea+20-LTS");
var ga = Runtime.Version.parse("21+1-vendor");

System.out.println(ea.compareToIgnoreOptional(ga) < 0); // true
```

Even ignoring `LTS`/`vendor`, the version with PRE still precedes the version without PRE.

## 10. equals() and equalsIgnoreOptional(): Do Not Mix Up with hashCode

The two methods:

```java
boolean exactlyEqual = a.equals(b);
boolean equalExceptOpt = a.equalsIgnoreOptional(b);
```

have **different contracts**:

- `equals(...)` compares versions according to the **entire version string** the objects represent.
- `equalsIgnoreOptional(...)` ignores **only optional build information**.
- `compareTo(...)` is consistent with `equals(...)`.
- `compareToIgnoreOptional(...)` is consistent with `equalsIgnoreOptional(...)`.

**Do not treat `equalsIgnoreOptional` as if it were object `equals` when building keys for `HashMap<Runtime.Version,...>` or `HashSet<Runtime.Version>`.** Hash structures use full `equals()/hashCode()`; two Versions with different OPT remain distinct keys under the object contract.

If an application truly needs to group versions that are "equal ignoring OPT," define a **custom normalized key** matching policy (e.g., retaining version numbers, PRE, BUILD and dropping OPT) or a purposefully designed comparator. Ensure `equals` and `hashCode` of the normalized key type are consistent.

`Runtime.Version` is a **value-based class**. Do not rely on `==`, identity hash code, or synchronization locks on a Version instance; use the value comparisons provided by the API.

## 11. Version Number, Build, Pre, and Optional All Have Semantic Limits

Several false assumptions to avoid when designing testing or deployment policies:

| Information | What It Tells You | **What It Does Not Automatically Tell You** |
| --- | --- | --- |
| `feature()` | Java feature line, e.g., 21 | All APIs work on a specific vendor |
| `update()` | Update counter on the line | Number of CVEs fixed or absolute safety level |
| `pre()` | Pre-release label if present | Externally verified GA/support status |
| `build()` | Build number if present in string | Cross-vendor release order, quality, or artifact checksum |
| `optional()` | Additional info label | LTS contract, trusted supply chain, or support end date |
| `toString()` | Full version string represented by object | Proof of which build is installed or which vendor supplied the binary |

A version string **is not a certificate** of authenticity, support entitlement, licensing, or security. Those must be established from signed artifacts, download/registry sources, SBOMs, changelogs, advisories, roadmaps, and organizational policies as needed.

You can use version metadata in diagnostic logs, yet to verify runtime provenance/reproducibility, you generally also need **vendor, distribution, image digest, build ID, or package metadata**. Storing just `"21.0.2+13"` is insufficient to prove two JVMs from two vendors are the exact same binary.

## 12. Complete Java 10+ Program and Verified Stdout

Create the file **`RuntimeVersionMetadataDemo.java`**:

```java
public final class RuntimeVersionMetadataDemo {
    static void inspect(String text) {
        Runtime.Version v = Runtime.Version.parse(text);
        String pre = v.pre().orElse("<absent>");
        String build = v.build().map(String::valueOf).orElse("<absent>");
        String optional = v.optional().orElse("<absent>");
        System.out.println(text + " -> pre=" + pre
                + ", build=" + build
                + ", optional=" + optional);
    }

    public static void main(String[] args) {
        inspect("10");
        inspect("10-ea");
        inspect("10+-ea");
        inspect("10-ea+5");
        inspect("11-internal-lab");
        inspect("17.0.10+7-LTS");
        inspect("21+35");

        Runtime.Version a = Runtime.Version.parse("21.0.2+13-LTS");
        Runtime.Version b = Runtime.Version.parse("21.0.2+13-vendor");
        System.out.println("equalsFull=" + a.equals(b));
        System.out.println("equalsIgnoreOptional=" + a.equalsIgnoreOptional(b));
        System.out.println("compareFullNonzero=" + (a.compareTo(b) != 0));
        System.out.println("compareIgnoreOptionalZero="
                + (a.compareToIgnoreOptional(b) == 0));

        Runtime.Version early = Runtime.Version.parse("21-ea+20");
        Runtime.Version ga = Runtime.Version.parse("21+1");
        System.out.println("earlyLessThanGA=" + (early.compareTo(ga) < 0));

        Runtime.Version build13 = Runtime.Version.parse("21+13");
        Runtime.Version build14 = Runtime.Version.parse("21+14");
        System.out.println("build13LessThan14=" + (build13.compareTo(build14) < 0));
        System.out.println("noBuildLessThanBuild=" +
                (Runtime.Version.parse("21").compareTo(build13) < 0));
        System.out.println("versionNumbersOnly=" + a.version());
        System.out.println("feature=" + a.feature() + ", update=" + a.update());

        System.out.println("runtimeFeaturePositive=" + (Runtime.version().feature() >= 10));

        try {
            Runtime.Version.parse("21.0.0");
            System.out.println("badSyntax=unexpected success");
        } catch (IllegalArgumentException ex) {
            System.out.println("badSyntax=IllegalArgumentException");
        }
    }
}
```

Compile with a JDK supporting `--release 10`:

```bash
javac --release 10 RuntimeVersionMetadataDemo.java
java RuntimeVersionMetadataDemo
```

**Exact stdout verified by compiling and running:**

```text
10 -> pre=<absent>, build=<absent>, optional=<absent>
10-ea -> pre=ea, build=<absent>, optional=<absent>
10+-ea -> pre=<absent>, build=<absent>, optional=ea
10-ea+5 -> pre=ea, build=5, optional=<absent>
11-internal-lab -> pre=internal, build=<absent>, optional=lab
17.0.10+7-LTS -> pre=<absent>, build=7, optional=LTS
21+35 -> pre=<absent>, build=35, optional=<absent>
equalsFull=false
equalsIgnoreOptional=true
compareFullNonzero=true
compareIgnoreOptionalZero=true
earlyLessThanGA=true
build13LessThan14=true
noBuildLessThanBuild=true
versionNumbersOnly=[21, 0, 2]
feature=21, update=2
runtimeFeaturePositive=true
badSyntax=IllegalArgumentException
```

### Result Analysis

1. **Three empty values on `10`**: valid; not a parser failure.
2. **`10-ea`**: PRE=`ea`, BUILD and OPT absent.
3. **`10+-ea`**: no PRE, no BUILD, OPT=`ea`. This is the most important comparison pair in the lesson.
4. **`10-ea+5`**: PRE=`ea` and BUILD=5, with no OPT.
5. **`11-internal-lab`**: PRE=`internal`, OPT=`lab` even with no BUILD.
6. **`17.0.10+7-LTS`**: BUILD=7 and OPT=`LTS`. `UPDATE=10` belongs to VNUM, not BUILD.
7. **`equalsFull=false` while `equalsIgnoreOptional=true`**: two versions differing only in OPT; full comparison vs. ignore-OPT comparison must be chosen intentionally.
8. **`earlyLessThanGA=true`**: PRE label is evaluated before BUILD in comparison.
9. **`build13LessThan14=true` and `noBuildLessThanBuild=true`**: BUILD is compared numerically, and absence of BUILD also has an ordering rule.
10. **`versionNumbersOnly=[21, 0, 2]`**: the `version()` accessor does not return `13` or `LTS`; those two items are read via separate accessors.
11. **`runtimeFeaturePositive=true`**: the program is running on a JDK recent enough to execute code compiled for Java 10. This is not the actual version number; to see it exactly, print `Runtime.version()`.
12. **`badSyntax=IllegalArgumentException`**: `21.0.0` is invalid because version numbers may not have trailing zero components.

In the program, `<absent>` is **a label chosen by the example for `Optional.empty`**, not part of a real version string. Versions like `21.0.2+13-vendor` are valid parsing samples, with no implication that a specific vendor released that artifact.

## 13. parse() Failure: Invalid Syntax Differs from Missing Metadata

`Runtime.Version.parse(String)` is designed to parse a version string **valid under Java grammar**. If the string is invalid, it does not return an empty object and let you inspect PRE/BUILD/OPT; it throws an exception.

Example:

```java
try {
    Runtime.Version.parse("21.0.0");
} catch (IllegalArgumentException invalid) {
    System.out.println("Invalid version syntax");
}
```

Error groups to recognize per Javadoc:

- Empty string, missing numeric VERSION part, or malformed `+/-` structure: `IllegalArgumentException`.
- Passing `null`: `NullPointerException`.
- Numeric version or build part exceeding `Integer` range: `NumberFormatException` (a subclass of `IllegalArgumentException`).

For example, `21.0.0` is invalid because `VNUM` does not allow trailing zeros. The string `21.0.2` has `0` **in the middle** and ends with 2, so it is valid.

**Distinguish two states:**

1. `parse("21")` succeeds, and then `pre()/build()/optional()` are all empty — **valid version, metadata absent**.
2. `parse("21.0.0")` throws an exception — **invalid version string**.

Do not treat both as "version has no build" since one of them is an input data error.

### Do Not Hand-Roll a Parser with split When the Standard API Exists

Anti-pattern:

```java
// Insufficient for the full grammar:
String[] pieces = text.split("-");
String[] nums = pieces[0].split("\\.");
```

This struggles to distinguish `10-ea`, `10+-ea`, `10-ea+5`, and `21+35-LTS`, and forces you to handle integers, ordering, optional metadata, and syntax errors yourself. For **Java runtime version strings**, prefer `Runtime.Version.parse(text)` and its accessors.

Do not apply this parser to every software "version": Maven artifact versions, a library's SemVer, or custom Docker tags may use different rules. `Runtime.Version` describes **Java platform implementation version strings**, not a universal parser for every version format outside this ecosystem.

## 14. Practical Example: Creating a Diagnostic Label for the Current Runtime

During application startup or health diagnostics, you can read:

```java
static String runtimeLabel() {
    Runtime.Version v = Runtime.version();
    String buildText = v.build()
            .map(String::valueOf)
            .orElse("not reported");
    String preText = v.pre().orElse("none");
    String optionalText = v.optional().orElse("none");

    return "feature=" + v.feature()
            + ", update=" + v.update()
            + ", pre=" + preText
            + ", build=" + buildText
            + ", optional=" + optionalText;
}
```

This helper **does not replace** other information like vendor, deployment environment, or package ID, yet makes triaging "which feature/update/build is running" much easier.

If you need to store the original version string, use:

```java
String fullVersion = Runtime.version().toString();
```

And when checking via CLI:

```bash
java --version
javac --version
```

remember that `java` (runtime) and `javac` (compiler) on `PATH` may point to different installations. When running in a container, gather info **inside the running container or service**, not only from a developer workstation.

### Separating Build Environment and Runtime

`javac --release 10` restricts the language level, class-file format, and Java SE APIs the compiler permits; it does **not** prove a Java 10 JVM is running the program. `Runtime.version()` speaks to the actual current runtime. When real compatibility verification is required, run tests on the target JDKs per project policy.

For applications relying on newer features, `feature()` can assist version checks, yet before restricting or enabling a feature you still need to check **actual API availability**, preview/flags, OS, and vendor. The OPTIONAL string is not a standard Java SE feature flag.

## 15. Comparing and Grouping Versions: Choosing the Right Policy

Suppose a system receives three strings from various sources:

```text
21.0.2+13-LTS
21.0.2+13-vendor
21.0.2+14-vendor
```

There are three distinct questions:

**A. "Are the full version strings identical?"**

Use `equals()`. `+13-LTS` and `+13-vendor` are treated as **different**.

**B. "Same VERSION + PRE + BUILD, ignoring extra label?"**

Use `equalsIgnoreOptional()` or `compareToIgnoreOptional() == 0`. `+13-LTS` and `+13-vendor` are considered equivalent **under this comparison**, while `+14-vendor` remains different.

**C. "Do the two binaries have identical contents and identical support policies?"**

**Cannot be decided from those methods alone.** You need artifact metadata, vendor, checksum/signature, and maintenance information from an authoritative source.

Choosing wrongly among A/B/C easily causes bugs:

- Using full-metadata comparison to decide whether a security update is newer can be disrupted by unrelated OPT strings.
- Using `compareIgnoreOptional` for exact binary identification can hide a vendor difference the project actually cares about.
- Comparing only `feature()` and ignoring `update()` treats two different security patch levels on the same line as equal.
- Treating `optional().isPresent()` as "newer" in terms of support; the comparator only defines **version ordering**, not maintenance status or safety.

Pick the comparator based on **data intent**, not whichever result looks easiest to read.

## 16. Common Mistakes

**Mistake 1 — Thinking any `ea` in the string is a pre-release.** `10+-ea` has OPT=`ea`, empty PRE. Use `pre()`.

**Mistake 2 — Thinking all three accessors return String.** `build()` returns `Optional<Integer>`, not `Optional<String>`.

**Mistake 3 — Calling `get()` when Optional may be empty.** Version `10` is valid yet has no PRE/BUILD/OPT; unconditional `get()` can throw `NoSuchElementException`.

**Mistake 4 — Writing `build().orElse(0)` and treating 0 as "no build".** BUILD=0 can be valid. Preserve the Optional if you need to distinguish them.

**Mistake 5 — Treating `build()` as UPDATE.** `17.0.10+7-LTS` has UPDATE=10 but BUILD=7.

**Mistake 6 — Thinking `optional()` can only be `LTS`.** It is extra build data and may carry other strings.

**Mistake 7 — Treating the `LTS` label as a valid support contract everywhere.** Support policies must be verified with the specific vendor/distribution.

**Mistake 8 — Equating `equalsIgnoreOptional()` with `equals()`.** Ignore-OPT comparison cannot replace object equality in HashMap/HashSet.

**Mistake 9 — Thinking `compareToIgnoreOptional` also ignores build.** No. It **only** ignores OPT; PRE and BUILD are still compared.

**Mistake 10 — Comparing build/pre by appearance in the string or `String.compareTo`.** Use `Runtime.Version.compareTo` or the appropriate accessors. For PRE, comparison rules also distinguish all-digit strings from others.

**Mistake 11 — Thinking `Runtime.Version.parse(...)` tells you the actual runtime.** No, it parses the passed string. Use `Runtime.version()`.

**Mistake 12 — Thinking a string with a build is a GA JDK.** No. `10-ea+5` has both a pre-release and a build.

**Mistake 13 — Splitting strings on `-` while ignoring `+-`.** Easily misclassifies OPT as PRE.

**Mistake 14 — Equating parser failure with missing metadata.** `21` parses cleanly with empty BUILD; `21.0.0` is invalid.

**Mistake 15 — Using Version objects as synchronization locks or comparing with `==`.** `Runtime.Version` is value-based; use value comparisons.

**Mistake 16 — Storing only the Java version string and treating it as proof of provenance.** When artifact assurance is needed, verify the exact vendor/build binary/image.

## 17. Code Review and Testing Checklist

- [ ] Clearly verify the data being read is a **Java runtime version string**, not an arbitrary library's SemVer.
- [ ] `Runtime.Version.parse` is used for text parsing, and `Runtime.version()` for obtaining the actual JVM.
- [ ] VNUM is distinguished from PRE, BUILD, and OPT.
- [ ] `10-ea` is not confused with `10+-ea`.
- [ ] `Optional.empty()` is handled properly for each method.
- [ ] `build()` is used as `Optional<Integer>`, not String.
- [ ] 0 is not used unconditionally as a sentinel when BUILD=0 must be distinguished.
- [ ] BUILD is not confused with FEATURE/UPDATE/PATCH.
- [ ] With `equalsIgnoreOptional`, it is explicitly clear why OPT is irrelevant to the business question.
- [ ] For hash keys or binary identifiers, appropriate `equals()/hashCode()` semantics or a custom key are still used.
- [ ] Versions are compared via standard APIs, not raw character ordering.
- [ ] LTS or support level is not decided solely from `optional()`.
- [ ] Valid inputs lacking metadata and syntactically invalid inputs are both tested.
- [ ] Cases with PRE+BUILD, BUILD+OPT, and PRE+OPT without BUILD are tested.
- [ ] Logs/diagnostics use the **actual process's** runtime, not another machine's.
- [ ] Deployment plans still verify JDK vendor, artifact ID, and release notes.

## 18. Self-Check Questions and Answers

**Question 1.** What does `Runtime.Version.parse("10").build()` return?

**Answer:** `Optional.empty()`. Having no BUILD does not make `10` an invalid version string.

**Question 2.** Do `pre()` and `optional()` have the same return type?

**Answer:** Yes, both are `Optional<String>`; however, they carry **two different positions/semantics** in a version string.

**Question 3.** Does `build()` return `Optional<String>` or `Optional<Integer>`?

**Answer:** `Optional<Integer>`, because the build number is an integer according to version-string grammar.

**Question 4.** `10-ea` and `10+-ea` both contain `ea`. Do they have the same PRE?

**Answer:** No. `10-ea` has PRE=`ea`; `10+-ea` has empty PRE and OPT=`ea`.

**Question 5.** In `17.0.10+7-LTS`, what do 10 and 7 mean?

**Answer:** `10` is UPDATE, inside the version number; `7` is BUILD, after the plus sign.

**Question 6.** If `optional()` contains `LTS`, can we conclude the vendor must supply patches for exactly 8 more years?

**Answer:** No. Optional metadata does not dictate support durations/terms. You must check the vendor's roadmap and policy.

**Question 7.** Why can `21-ea+20` sort before `21+1`?

**Answer:** When VNUM is equal, PRE is evaluated before BUILD. A version with PRE precedes a version without PRE, regardless of build 20 being greater than 1.

**Question 8.** Does `equalsIgnoreOptional()` ignore the BUILD number?

**Answer:** No. It only ignores OPT. Two versions with different BUILD numbers remain unequal.

**Question 9.** `equalsIgnoreOptional()` returns true, yet `HashSet<Runtime.Version>` still contains two elements. Is Java buggy?

**Answer:** No. HashSet uses full `equals()/hashCode()`; it does not use `equalsIgnoreOptional()`.

**Question 10.** Does `Runtime.Version.parse("21.0.0")` succeed and return UPDATE=0?

**Answer:** No. Version numbers may not have trailing zeros; this string is invalid and the parser throws an exception.

**Question 11.** To print BUILD or `"not supplied"` from `Optional<Integer>`, what syntax is correct?

**Answer:** `version.build().map(String::valueOf).orElse("not supplied")`.

**Question 12.** Should `version.toString().contains("ea")` be used to detect PRE?

**Answer:** No. OPT can contain `ea`; use `version.pre()` with an appropriate label policy.

**Question 13.** Does `Runtime.Version.parse("25.0.1+8-LTS")` make the process run Java 25?

**Answer:** No. It only parses a String. `Runtime.version()` returns the version of the currently running JVM.

**Question 14.** Given two JDKs with identical feature/update/build but different vendor metadata, are the two binaries guaranteed to be identical?

**Answer:** No. A Java Version object does not verify binary artifacts, vendors, digital signatures, or security patch contents.

## 19. Official Documentation Still Applicable

- [Java SE 25 — Runtime.Version](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.Version.html): PRE/BUILD/OPT grammar, `pre()/build()/optional()` methods, `compareToIgnoreOptional()`, and `equalsIgnoreOptional()`.
- [Java SE 25 — Runtime.version()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#version()): obtaining the real runtime version.
- [OpenJDK — JEP 322: Time-Based Release Versioning](https://openjdk.org/jeps/322): FEATURE.INTERIM.UPDATE.PATCH model and version string rules from Java 10.
- [Java SE 25 — Optional<T>](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): safely handling present/absent metadata components.
- [Java SE 25 — Comparable<T>](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Comparable.html): well-defined ordering contract, avoiding ad-hoc version string comparisons.
- [Java SE 25 — Object.equals/hashCode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html): why `equalsIgnoreOptional` is not the object equality used by hash-based collections.

**Conclusion:** `Runtime.Version.pre()` returns the **pre-release** label if present, `build()` returns the **build number** if present, and `optional()` returns **additional build information** if present. All three use `Optional` and can be empty in a completely valid Java version string. Understanding `-`, `+`, and `+-` precisely, along with the difference between full comparison and ignoring OPT, lets you inspect Java runtimes according to contract — without confusing pre-release, build metadata, and support policies.