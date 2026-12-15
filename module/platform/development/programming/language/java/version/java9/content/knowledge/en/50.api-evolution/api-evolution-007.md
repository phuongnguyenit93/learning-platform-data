# Parsing and Comparing Versions via API Instead of Arbitrary String Splitting in Java

## 1. Why Do We Need a Version API?

Many applications need to decide **whether the running JDK has reached a certain version milestone**—for example, requiring Java 17 or newer, supporting only a tested JDK family, or displaying version info in diagnostic reports. Problems arise when code treats versions as ordinary strings:

```java
String a = "17.0.10";
String b = "17.0.8";
System.out.println(a.compareTo(b) > 0); // false: wrong version order
```

Lexicographical comparison places character `'1'` in component `10` before `'8'` in component `8`. In reality, update `17.0.10` is **newer** than `17.0.8`. Code like `split("\\.")` indexing fixed positions can also mishandle pre-release tags (`-ea`), build numbers (`+7`), optional metadata (`-LTS`), or versions with varying numbers of components.

Since **Java 9**, the JDK provides **`java.lang.Runtime.Version`**, a standard data type to:

- **Parse** strings following the **Java Runtime/JDK** version format via `Runtime.Version.parse(String)`.
- **Read** meaningful components via accessors instead of interpreting arbitrary character positions.
- **Compare** by version rules using `compareTo(...)` or `compareToIgnoreOptional(...)`.
- **Obtain the running JVM version** via `Runtime.version()`, instead of reading `java.version` and parsing it manually.

**Important scope:** `Runtime.Version` is designed for **Java runtime version strings**, not as a universal parser for arbitrary application versions, Maven, Docker, Git tags, or Semantic Versioning 2.0. Use it only for strings conforming to the JDK grammar.

### Three Different Questions

| Question | Appropriate API / Policy | Example |
| --- | --- | --- |
| Which Java feature release is the current JVM? | `Runtime.version().feature()` | `17`, `21`, `25` |
| Which version does a valid JDK string represent, and is it newer than another? | `Runtime.Version.parse(...)` then `compareTo(...)` | `17.0.10` is newer than `17.0.8` |
| Is a library/app using its own versioning newer? | Parser and rules **matching that library/app format** | Maven/SemVer; do not blindly use `Runtime.Version` |

## 2. Java 9 Introduced the API; Current JDKs Use `feature/interim/update/patch` Terminology

The `Runtime.Version` API arrived in **Java 9** alongside the **JEP 223** version scheme. When Java moved to a time-based release cadence, **JEP 322** (Java 10) adjusted the field meanings. Maintained JDKs use the component format:

```text
$FEATURE.$INTERIM.$UPDATE.$PATCH
```

Trailing parts equal to `0` are typically **omitted**; for example, `21` instead of `21.0.0`. Implementation extensions may exist alongside pre-release, build, and optional info suffixes.

| Component | Current API | Primary Meaning |
| --- | --- | --- |
| Feature | `feature()` | Feature release counter, e.g., `17`, `21` |
| Interim | `interim()` | Interim release counter with no standard API changes under version policy |
| Update | `update()` | Compatible update counter, typically including bug and security fixes |
| Patch | `patch()` | Emergency bug-fix release counter |
| Numeric list | `version()` | `List<Integer>` containing the numeric components actually present in the string |
| Pre-release | `pre()` | `Optional<String>`, e.g., `ea` |
| Build | `build()` | `Optional<Integer>`, e.g., `7` |
| Optional info | `optional()` | `Optional<String>`, e.g., `LTS` |

**Version-timeline difference:** the current accessor names `feature()`, `interim()`, `update()`, and `patch()` were introduced in Java 10. Older names like `major()`, `minor()`, and `security()` still appear on the API, yet **have been marked deprecated since Java 10** because their names no longer accurately describe the release schedule. For new Java 17+ code, use the current accessors. Do not copy code using `feature()` to compile against **original JDK 9** without re-evaluating that release's API level.

Example:

```java
Runtime.Version version = Runtime.Version.parse("17.0.8+7-LTS");

System.out.println(version.feature());          // 17
System.out.println(version.interim());          // 0
System.out.println(version.update());           // 8
System.out.println(version.patch());            // 0
System.out.println(version.version());          // [17, 0, 8]
System.out.println(version.build().orElse(-1)); // 7
System.out.println(version.optional().orElse("none")); // LTS
```

This is a **code snippet** meant to be placed inside a Java method, not a standalone program. Returning `patch() == 0` when the patch component is absent is standard API behavior; it does not require the original string to contain four numbers.

## 3. Structure of a JDK Version String

A JEP 322 version string has a primary numeric part, optionally followed by a pre-release identifier, build number, and additional metadata. Typical examples:

| String | Meaning |
| --- | --- |
| `17` | Feature release 17, no update/build declared |
| `17.0.8` | Feature 17, interim 0, update 8 |
| `17.0.8+7` | Same version line with build number 7 |
| `17.0.8+7-LTS` | Build number 7 and optional info `LTS` |
| `21-ea` | Version 21 pre-release (early access), not the final release |
| `21-ea+18` | Pre-release 21 with build number 18 |
| `21+35` | Feature 21 with build number 35 |

Simple diagram:

```text
17.0.8+7-LTS
│  │ │ │ └──── optional build information
│  │ │ └────── build = 7
│  │ └──────── update = 8
│  └────────── interim = 0
└───────────── feature = 17
```

When parsing a string, **do not assign meaning based on the dot count**. For instance, `17` has only one numeric component, yet `interim()`, `update()`, and `patch()` still return `0`. `version()` holds the list of numeric components actually present in the string; it can hold more than four components under implementer conventions.

Some common strings **do not follow the current JDK grammar**:

- `1.8.0_381` — legacy Java 8 format with an underscore.
- `v21.0.2` — custom `v` prefix added.
- `17.0.0` — ends with redundant zero components, violating `$VNUM` rules.
- `21.0.1-alpha.1` — SemVer-style pre-release that does not follow JDK `$PRE` syntax.

`Runtime.Version.parse(...)` throws **`IllegalArgumentException`** on invalid strings; do not blindly strip prefixes or suffixes before understanding the source. To handle Java 8 versions or other ecosystems' version strings, use a parser built for that format and a clearly designed conversion policy.

### Standard Names and Metadata Do Not Guarantee Compatibility

Two JDKs sharing `feature() == 21` may still differ in build, update level, vendor, licensing, or implementation characteristics. The `optional()` field can hold implementer-chosen labels: **do not** treat `LTS` in the string as sole proof of commercial support terms, patch policy, or security posture of a JDK build.

## 4. Parsing and Reading Versions with the Right API

### 4.1. Parsing a String Known to Be a JDK Version

```java
Runtime.Version target = Runtime.Version.parse("21.0.2+13");

int feature = target.feature();               // 21
int update = target.update();                 // 2
boolean hasBuild = target.build().isPresent();// true
```

Use `parse` for data from configuration, manifests, or metadata whose contract **defines it as a Java runtime version**. For external input, handle errors, enforce length limits, and report invalid strings clearly instead of letting a parser failure become an unexplained crash.

### 4.2. Getting the Executing JVM Version

```java
Runtime.Version current = Runtime.version();

System.out.println("Feature = " + current.feature());
System.out.println("Pre-release = " + current.pre().orElse("none"));
System.out.println("Full JDK version = " + current);
```

This snippet's output **depends on the running JDK**; do not hardcode stdout as though every machine runs Java 21. This is a cleaner, more direct choice than `System.getProperty("java.version").split("\\.")`.

Some environments run on a different JDK than the one used for compilation. `Runtime.version()` only reports the **current runtime**; it does not reveal what bytecode target `javac --release` selected, does not guarantee an optional module/provider is present, and cannot replace testing against the APIs actually used.

### 4.3. Working with `Optional`

`pre()`, `build()`, and `optional()` all return `Optional`:

```java
Runtime.Version v = Runtime.Version.parse("21-ea");
System.out.println(v.pre().orElse("final release"));
System.out.println(v.build().orElse(-1));
```

Output:

```text
ea
-1
```

`Optional.empty()` is a valid state: if there is no `+BUILD`, never call `build().get()` unchecked. Note that **`pre()` differs from `optional()`**: `21-ea` has pre-release `ea`, whereas `21+35-LTS` has optional information `LTS` and no pre-release.

## 5. Comparison Rules of `Runtime.Version`

### 5.1. Component-by-Component Numeric Comparison, Not Lexicographical

`Runtime.Version` implements `Comparable<Runtime.Version>`. For `a.compareTo(b)`:

- **Negative** result: `a` comes before `b`.
- **0**: the two objects have equivalent ordering under the active rules.
- **Positive** result: `a` comes after `b`.

**Do not check exact return values like `compareTo(...) == 1`**, because the `Comparable` contract guarantees only the sign. Use `> 0`, `< 0`, or `== 0`.

Example:

```java
Runtime.Version older = Runtime.Version.parse("17.0.8");
Runtime.Version newer = Runtime.Version.parse("17.0.10");
boolean newerRelease = newer.compareTo(older) > 0; // true
```

The number `10` is greater than `8` in the update component, regardless of character order in the raw strings. When comparing numeric sequences of differing lengths, additional components are also evaluated per JDK rules.

### 5.2. Pre-Releases Order Before Final Releases

```java
Runtime.Version early = Runtime.Version.parse("21-ea");
Runtime.Version generalAvailability = Runtime.Version.parse("21");
boolean earlyIsBeforeFinal = early.compareTo(generalAvailability) < 0;
// true
```

`21-ea` cannot be treated as equivalent to `21` merely because `feature()` matches. If a service supports only final releases, check `pre().isEmpty()` as well; checking `feature() >= 21` alone will accidentally accept `21-ea`.

Within the pre-release segment, all-digit identifiers are compared numerically; alphanumeric and numeric rules follow the JDK specification. **Do not write custom comparators comparing `-` or `.` characters or packing numbers into `major*100+minor`.**

### 5.3. Build Numbers and Optional Information Can Also Affect Ordering

After version numbers and pre-release, `compareTo` examines the **build number**, then **optional build information**. Example:

```java
Runtime.Version withoutBuild = Runtime.Version.parse("21");
Runtime.Version withBuild = Runtime.Version.parse("21+1");
System.out.println(withBuild.compareTo(withoutBuild) > 0); // true
```

A version with a build number orders after a version with the same numeric parts and no build number, per the JDK contract. This **differs** from common interpretations of SemVer 2.0, where build metadata does not affect version precedence.

There are two main pairs of methods:

| Ordering and Equality | Considers Build Number? | Considers Optional Information? |
| --- | --- | --- |
| `compareTo(...)`, `equals(...)` | Yes | Yes |
| `compareToIgnoreOptional(...)`, `equalsIgnoreOptional(...)` | Yes | **No** |

Example:

```java
Runtime.Version a = Runtime.Version.parse("21.0.1+12-LTS");
Runtime.Version b = Runtime.Version.parse("21.0.1+12-vendor");

System.out.println(a.equals(b));                     // false
System.out.println(a.equalsIgnoreOptional(b));       // true
System.out.println(a.compareToIgnoreOptional(b) == 0);// true
```

The `IgnoreOptional` pair **ignores only optional information** and **does not ignore build numbers**. If you want to compare **feature/update while ignoring builds entirely**, define an explicit policy based on numeric fields or normalize the data as required. Do not misread `compareToIgnoreOptional` as "ignore all metadata."

**Keep comparison and equality pairs consistent:** `compareTo()` goes with `equals()`, and `compareToIgnoreOptional()` goes with `equalsIgnoreOptional()`. Using a `TreeSet` with an optional-ignoring comparator alongside a `HashSet` using default `equals/hashCode` can yield inconsistent duplicate behavior; pick one uniform version-identity rule for your domain.

### 5.4. Which Comparison Fits Which Requirement?

| Requirement | Approach |
| --- | --- |
| Is the JDK newer than an official release milestone? | `actual.compareTo(required) >= 0`, if build/pre semantics fit |
| Is the JDK specifically Java 17 or 21? | `actual.feature() == 17` or `== 21` |
| Requires only Java feature 17 or higher | `Runtime.version().feature() >= 17` |
| Same release numbers and build, ignoring vendor suffix | `equalsIgnoreOptional` / `compareToIgnoreOptional` |
| Accept only GA releases, reject early access | Also check `actual.pre().isEmpty()` |
| Check whether a security fix was backported | Use the **vendor's policy/advisory**, not generic version comparison |
| Compare Maven/SemVer artifacts, dependency ranges, app versions | Use the parser/comparator of **that versioning system** |

## 6. Complete Java 17+ Program: Parsing, Reading Attributes, Comparing

Create **`JavaVersionApiDemo.java`** with the following code. Version strings are fixed so stdout can be verified independently of which JDK the learner is running:

```java
public final class JavaVersionApiDemo {
    public static void main(String[] args) {
        Runtime.Version older =
            Runtime.Version.parse("17.0.8+7");
        Runtime.Version newer =
            Runtime.Version.parse("17.0.10+7");

        // Read fields using current JDK 10+ API and semantics.
        System.out.println("Feature: " + newer.feature());
        System.out.println("Interim: " + newer.interim());
        System.out.println("Update: " + newer.update());
        System.out.println("Patch: " + newer.patch());
        System.out.println("Build: " + newer.build().orElse(-1));
        System.out.println("Number parts: " + newer.version());

        // Direct string comparison gives the wrong answer for update 10 vs 8.
        boolean wrongTextOrder =
            "17.0.10".compareTo("17.0.8") > 0;
        boolean correctVersionOrder =
            newer.compareTo(older) > 0;
        System.out.println("Text order newer: " + wrongTextOrder);
        System.out.println("API order newer: " + correctVersionOrder);

        Runtime.Version early = Runtime.Version.parse("21-ea");
        Runtime.Version finalRelease = Runtime.Version.parse("21");
        System.out.println("EA before GA: "
            + (early.compareTo(finalRelease) < 0));

        Runtime.Version build = Runtime.Version.parse("21+1");
        System.out.println("Build affects order: "
            + (build.compareTo(finalRelease) > 0));

        Runtime.Version vendorA =
            Runtime.Version.parse("21.0.1+12-LTS");
        Runtime.Version vendorB =
            Runtime.Version.parse("21.0.1+12-vendor");

        System.out.println("Exact equals: "
            + vendorA.equals(vendorB));
        System.out.println("Ignore optional equals: "
            + vendorA.equalsIgnoreOptional(vendorB));
        System.out.println("Ignore optional compare: "
            + (vendorA.compareToIgnoreOptional(vendorB) == 0));
        System.out.println("Optional metadata: "
            + vendorA.optional().orElse("none"));

        // Legacy Java 8 format does not follow this JDK version scheme.
        try {
            Runtime.Version.parse("1.8.0_381");
            System.out.println("Old format rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Old format rejected: true");
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 JavaVersionApiDemo.java
java JavaVersionApiDemo
```

**Exact stdout** (independent of the machine's `Runtime.version()`):

```text
Feature: 17
Interim: 0
Update: 10
Patch: 0
Build: 7
Number parts: [17, 0, 10]
Text order newer: false
API order newer: true
EA before GA: true
Build affects order: true
Exact equals: false
Ignore optional equals: true
Ignore optional compare: true
Optional metadata: LTS
Old format rejected: true
```

Core behaviors verified on current JDKs: `Runtime.Version.parse("17.0.10+7")` produces feature `17` and update `10`; `compareTo(...)` avoids lexicographical errors; the `-ea` suffix orders before the release without pre-release; `equalsIgnoreOptional` matches strings with identical build numbers and differing optional info as expected.

### Why Didn't the Example "Read `java.version` and Split"?

Because `Runtime.version()` already provides a standard data type and `Runtime.Version.parse` implements the exact grammar. Moreover, the code uses fixed strings to demonstrate **comparison rules**; if it used `Runtime.version()` in the verification lines, learners running JDK 17, 21, or 25 would see different stdout and could not compare against the expected output.

For real data, pass the version to check into a function taking `Runtime.Version` and returning a decision, instead of mixing parsing, policy, and formatting across multiple places.

## 7. Checking JVM Version at Application Startup

### 7.1. Requiring Only a Minimum Feature Release

For example, a library requiring Java **17 or newer**:

```java
// Snippet placed in main() or configuration validation.
Runtime.Version running = Runtime.version();

if (running.feature() < 17) {
    throw new IllegalStateException(
        "Requires Java 17+, current: " + running
    );
}
```

On a JDK able to compile this snippet, the condition has clear meaning. However, if an application **is compiled for Java 17** and launched on a Java 11 JVM, the JVM normally rejects the class file before `main()` runs (`UnsupportedClassVersionError`). Thus, **checks inside `main` do not replace** setting the right `--release`, launcher metadata, or deployment policy.

### 7.2. Requiring a Specific Update Milestone

If an organization's policy requires at least `17.0.8`:

```java
Runtime.Version current = Runtime.version();
Runtime.Version minimum = Runtime.Version.parse("17.0.8");

if (current.compareTo(minimum) < 0) {
    throw new IllegalStateException(
        "JDK is too old: " + current + ", required: " + minimum
    );
}
```

This is purely **JDK version ordering comparison**. Do not assume vendor A's `17.0.8` always matches vendor B's security patches or commercial support. Enforcing CVE policies requires vendor, build, advisory, and patch-history data, because vendors can **backport** security fixes.

If a policy cares only about the **update version** and intentionally ignores build numbers and optional suffixes, express that rule explicitly (for example checking `feature()`, `interim()`, `update()`, `patch()`) instead of silently calling `compareToIgnoreOptional()` assuming it ignores build numbers too.

### 7.3. Blocking Pre-Releases When Stable Releases Are Mandatory

```java
Runtime.Version running = Runtime.version();
boolean stableEnough = running.feature() >= 21
    && running.pre().isEmpty();

if (!stableEnough) {
    throw new IllegalStateException(
        "Requires stable JDK 21+ release: " + running
    );
}
```

This is an **example policy**, not a universal rule that every service must require Java 21. Checking only `feature() >= 21` accepts `21-ea`, whereas a "GA only" requirement needs to check `pre()`. Depending on policy, pre-releases of higher feature lines may or may not be acceptable.

### 7.4. Separating Version Checks from Business Logic

A testable design:

```java
// Illustrative helper method, not a standalone program.
static boolean hasRequiredJdk(Runtime.Version current,
                              Runtime.Version minimum,
                              boolean allowPrerelease) {
    return current.compareTo(minimum) >= 0
        && (allowPrerelease || current.pre().isEmpty());
}
```

The caller decides error messages, logging, control flow, and acceptance thresholds. The check itself depends only on `Runtime.Version`, allowing unit tests with synthetic versions without spinning up multiple JVMs.

## 8. Distinguishing JVM, Module, and External Software Versions

### 8.1. `Runtime.Version` Is for JDK Runtime Versions

`Runtime.version()` provides the JVM version; `Runtime.Version.parse(String)` parses strings conforming to the **JDK version scheme**. That is the subject of this lesson.

When you receive inputs like:

```text
my-library-1.2.3-SNAPSHOT.jar
v2.1.0
1.0.0-alpha.1+sha.123
2026.11-build-abc
```

do not assume `Runtime.Version.parse` will accept them or compare them **according to your business rules**. Some strings may accidentally parse yet sort differently from Maven or SemVer rules. The `+BUILD` token in JDKs, for example, affects `compareTo`, whereas **SemVer 2.0 build metadata does not affect version precedence**.

### 8.2. Module Versions Have Their Own API

The Java Module System (JPMS) has `java.lang.module.ModuleDescriptor.Version`, a separate version type designed for **module descriptors**. It has its own `parse(...)` and `compareTo(...)` with distinct semantics. **Do not arbitrarily convert** between `ModuleDescriptor.Version` and `Runtime.Version`, even though both are version types with `parse`.

If an application genuinely needs to compare versions in module metadata, use the module API and read its ordering contract. To resolve Maven dependency versions, use Maven/Gradle's version resolution/comparison mechanisms or an appropriate library. Using a **domain-appropriate** parser matters more than reaching for a JDK API just because it is named `Version`.

### 8.3. Version, Vendor, Features, and Patches Are Independent Axes

A system can run Java 21 while lacking an optional module, cryptographic provider, native library, or needed preview feature. Conversely, a JDK with a lower update number might already include a vendor-backported fix. Therefore:

- Use `Runtime.Version` to answer **version numbers**.
- Use class/module/feature/capability probes to confirm a feature is actually **available**.
- Use vendor documentation/advisories and deployment evidence for **security, support status, and patches**.

Do not infer all three dimensions from a version string alone.

## 9. Common Mistakes When Handling Versions

| Mistake | Why Is It Wrong? | Appropriate Approach |
| --- | --- | --- |
| `"17.0.10".compareTo("17.0.8")` | Compares characters instead of numbers | Parse into `Runtime.Version` and compare |
| `java.version.split("\\.")` with fixed indexes | Strings may contain `-ea`, `+build`, optional info, or fewer parts | `Runtime.version()`, `parse`, current accessors |
| Stripping everything before `+` and comparing | Discards build numbers even when policy may care | Decide explicitly via API/policy whether build matters |
| Treating `compareToIgnoreOptional` as ignoring builds too | Ignores only `$OPT`; still evaluates `$BUILD` | Use the method's exact semantics |
| `compareTo(...) == 1` to test newer | `Comparable` guarantees only sign | `compareTo(...) > 0` |
| Using `==` to compare two `Runtime.Version` instances | Compares reference identity instead of value | `equals(...)` or `compareTo(...) == 0` |
| Calling `build().get()` unchecked | Not every version includes a build number | `orElse(...)` or `isPresent()` |
| Checking `feature()` and treating `21-ea` as GA | Ignores pre-release status | Check `pre()` and release policy |
| Using `major()/minor()/security()` in new code | Deprecated; names no longer fit JEP 322 | `feature()/interim()/update()/patch()` |
| Passing `1.8.0_381` to `Runtime.Version.parse` | Legacy Java 8 format does not match the new schema | Use an appropriate parser for the old format |
| Using `Runtime.Version` for Git tags or Maven versions | Grammar and ordering may differ | Use the comparator for that version scheme |
| Assuming higher feature JDK means zero CVEs | Vendor patches and backports vary | Verify advisories, builds, vendors, and deployment |
| Using a version check instead of `javac --release` | Runtime checks do not constrain bytecode or target APIs | Configure build targets properly and test on target JVMs |

### Parser Errors Must Be Handled at Data Boundaries

```java
// Illustrative helper: use only for strings declared to be JDK versions.
static Runtime.Version parseRequiredJdkVersion(String text) {
    if (text == null || text.length() > 128) {
        throw new IllegalArgumentException("Invalid version string");
    }
    try {
        return Runtime.Version.parse(text);
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
            "Invalid Java runtime version format: " + text, ex
        );
    }
}
```

The `128` limit is an **illustrative application policy**, not a standard limit of `Runtime.Version.parse`. Do not call `trim()` or strip suffixes to "fix" uncontracted input; if the source allows surrounding whitespace, define an approved normalization step explicitly and test edge cases.

## 10. Recommended Test Suite

A feature selecting JDK runtimes or enforcing release milestones should cover:

1. **Component counts:** `17`, `17.0.8`, `17.0.8.1`, and versions with implementer-added numeric components.
2. **Numeric ordering:** `17.0.10 > 17.0.8` despite reversed string order; `21 > 17.0.99`.
3. **Pre-release:** `21-ea < 21`; stability rules reject `pre()` when GA is required.
4. **Build and optional info:** `21+1 > 21` under `compareTo`; `equalsIgnoreOptional` holds when only optional suffixes differ.
5. **Empty optionals:** `pre()/build()/optional()` can all be absent without throwing `NoSuchElementException`.
6. **Invalid strings:** legacy Java 8, `v`-prefixed strings, wrong separators, trailing zero components, `null`.
7. **Domain separation:** do not parse arbitrary Git tags or Maven versions as JDK versions.
8. **Deployment runtime verification:** actual target host, custom runtime image, and actual vendor/build, rather than assuming the IDE's JDK.
9. **Comparison and equality pairs:** optional-ignoring comparators must match identity logic to avoid surprises in maps/sets.
10. **Security rules:** milestone enforcement for updates must consult real release/advisory data, including vendor backports.

In unit tests, construct objects with `Runtime.Version.parse` using fixed strings. Do not test numeric ordering against `Runtime.version()`, since that value changes whenever CI upgrades its JDK.

## 11. Long-Term Adoption and References

**Approach aligned with current APIs:** when comparing runtime versions, use `Runtime.version()` or `Runtime.Version.parse(...)` to obtain standard objects; use `feature()` and explicit accessors for policy conditions; apply `compareTo` or `compareToIgnoreOptional` consistently; handle parser errors and distinguish early-access/build states. This remains resilient even as version strings grow additional components.

For new Java 17+ code, **do not use deprecated accessors** solely to preserve Java 9-era calls. When true JVM 9 support is required, evaluate the API surface present in Java 9 separately and compile/test against that target; an API's introduction in Java 9 does not mean every current accessor name existed in Java 9.

Official documentation:

- [Java SE 25 — Runtime.Version API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.Version.html): `parse`, `feature`, `compareTo`, `compareToIgnoreOptional`, `equalsIgnoreOptional`, grammar, and examples.
- [Java SE 25 — Runtime API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html): `Runtime.version()` and runtime info.
- [OpenJDK JEP 223 — New Version-String Scheme](https://openjdk.org/jeps/223): origin of the Java 9 mechanism.
- [OpenJDK JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322): field-name revision from Java 10 onward.
- [Java SE 25 — ModuleDescriptor.Version](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleDescriptor.Version.html): version type for Java modules, with its own semantics.
- [Oracle Migration Guide — New Version-String Scheme](https://docs.oracle.com/en/java/javase/25/migrate/migrating-from-jdk-8-later-jdk-releases.html): guide to migrating from legacy conventions to the current scheme.

This lesson applies to the **current JDK version scheme** and APIs maintained by modern JDKs; manual string splitting, reliance on legacy accessor names, or comparing mismatched formats with one generic comparator are discouraged.
