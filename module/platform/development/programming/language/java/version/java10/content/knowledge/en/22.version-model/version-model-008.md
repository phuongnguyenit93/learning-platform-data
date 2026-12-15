# Limitations of String-Based Version Comparison in Java 10

## 1. The core problem

Java versions can be represented as strings such as `"9"`, `"10"`, `"17.0.2"`, `"17.0.10"`, or `"21-ea"`. If an application compares them using `String.compareTo`, the result can be **the exact opposite of the actual version order**.

Example:

~~~java
System.out.println("9".compareTo("10") > 0); // true
~~~

`String.compareTo` says `"9"` is greater than `"10"` because the first character `'9'` is greater than `'1'`. Yet in Java versioning, **9 is older than 10**. There is no bug in `String.compareTo`; the bug is that the application uses **lexicographical order** instead of **version order**.

For Java 10+ and modern releases, the model in **JEP 322 — Time-Based Release Versioning** uses numeric components, pre-release labels, build numbers, and optional build information. Java provides the **`Runtime.Version`** class to parse and compare under this contract.

This lesson focuses on the **limitations of comparing versions as strings**, set in the context of the **Java 10 version model**. All recommended APIs remain in active use; deprecated API names are mentioned only so you know to **avoid them**.

### Learning objectives

- Distinguish lexicographical order from **numeric-component** order.
- Analyze bugs with `9/10`, `17.0.10/17.0.2`, `+2/+10`, and `-ea` versus final releases.
- Understand the `FEATURE.INTERIM.UPDATE.PATCH` components in Java 10+.
- Use `Runtime.Version.parse`, `compareTo`, and `compareToIgnoreOptional` with accurate semantics.
- Read the accessors `feature()`, `interim()`, `update()`, `patch()`, `pre()`, `build()`, and `optional()`.
- Understand how a Java version string differs from library SemVer, Maven labels, vendor distributions, or CLI output.
- Separate checking the running JVM version from guaranteeing API compatibility, bytecode, preview features, and security updates.
- Write Java 17+ tests whose stdout does not depend on a specific JVM version in a given environment.

## 2. What does `String.compareTo` do and not do?

`String.compareTo(String)` compares **UTF-16 code units** from left to right and returns a negative, zero, or positive integer by character order; it never parses strings into integers.

~~~text
"9"    starts with '9'
"10"   starts with '1'

'9' > '1'  ->  "9".compareTo("10") > 0
 9  < 10   ->  Runtime.Version("9") < Runtime.Version("10")
~~~

Examples that break:

| String A | String B | `String.compareTo` | Correct Java version order |
| --- | --- | --- | --- |
| `9` | `10` | A greater than B | A less than B |
| `10.0.10` | `10.0.2` | A less than B | A greater than B |
| `17.0.10` | `17.0.2` | A less than B | A greater than B |
| `21+2` | `21+10` | A greater than B | A less than B |
| `21-ea` | `21` | A greater than B | A less than B |

Example with updates:

~~~java
System.out.println("17.0.10".compareTo("17.0.2") < 0); // true
~~~

Upon reaching the part after `17.0.`, character comparison sees `'1' < '2'` and concludes `"17.0.10"` is smaller than `"17.0.2"`. Yet **update 10** must be greater than **update 2**.

### 2.1. Ignoring case does not fix it

`String.compareToIgnoreCase` is still a string comparison; it does not turn `"10"` into the number 10. `equalsIgnoreCase` likewise checks only character equality under case-folding rules and knows nothing about version order.

### 2.2. Checking string length does not fix it

A longer string may happen to be newer, but **that is not a valid rule**: `21-ea` is longer than `21` yet is a pre-release older than the final release. Dot count, character count, and suffix presence are insufficient to establish order.

### 2.3. Why is default `Collections.sort` also dangerous?

If you write:

~~~java
var versions = new java.util.ArrayList<>(
        java.util.List.of("9", "10", "17.0.2", "17.0.10"));
java.util.Collections.sort(versions);
System.out.println(versions);
~~~

you are asking to **sort Strings**, so it uses character order; there is no magic version detection. The result can place `10` before `9` or `17.0.10` before `17.0.2`, contrary to intent.

Merely switching from `Collections.sort` to `List.sort(String::compareTo)` does not change the comparator's nature.

## 3. Java version model since Java 10

Under **JEP 322**, a version number has the components:

~~~text
FEATURE.INTERIM.UPDATE.PATCH
~~~

| Component | Role in the time-based model | Method |
| --- | --- | --- |
| `FEATURE` | Feature release counter. | `feature()` |
| `INTERIM` | Interim release counter. | `interim()` |
| `UPDATE` | Update, bug-fix, and security release counter per branch. | `update()` |
| `PATCH` | Emergency patch release counter if issued. | `patch()` |

Example:

~~~text
21.0.2
│  │ └─ UPDATE = 2
│  └─── INTERIM = 0
└────── FEATURE = 21

PATCH omitted -> patch() = 0
~~~

**Do not confuse** these components with the `major.minor.patch` triple of SemVer libraries. JEP 322 uses a time-based release model and does not claim that incrementing `FEATURE` equals a SemVer major bump across every compatibility scenario.

### 3.1. Version numbers have no trailing zeros

Per the specification, a version number's numeric sequence **contains no trailing 0 elements**:

~~~text
21          valid
21.0.2      valid
21.0.2.1    valid
21.0.0      invalid for Runtime.Version.parse
17.0        invalid for Runtime.Version.parse
~~~

When a component is absent from the string, its getter returns 0:

~~~java
var version = Runtime.Version.parse("21.0.2");
System.out.println(version.interim()); // 0
System.out.println(version.patch());   // 0
~~~

`version.version()` returns the list of numbers **that appeared**, e.g., `[21, 0, 2]`, without appending trailing 0 elements. Do not pass a string ending in `.0` expecting Java to normalize it silently; `Runtime.Version.parse` is entitled to reject it.

### 3.2. Components beyond four positions

The first four components have standard names and meanings, yet Java versions may include extra components used by implementors. `Runtime.Version.compareTo` compares **numeric sequences**, not just four slots you split yourself.

~~~text
10.0.2 < 10.0.2.1
~~~

If two sequences match in all existing positions while one has an extra non-zero numeric component, the longer sequence is greater under the API's comparison rules.

## 4. Full syntax of a Java version string

Beyond the version number (`VNUM`), a string may carry **pre-release** (`PRE`), **build** (`BUILD`), and **optional build information** (`OPT`).

Primary forms defined by Javadoc:

~~~text
VNUM(-PRE)?+BUILD(-OPT)?
VNUM-PRE(-OPT)?
VNUM(+-OPT)?
~~~

Several valid strings:

~~~text
10
10-ea
10+2
10.0.2
10.0.2.1
17.0.10+7
21.0.2+13-LTS
21+-LTS
~~~

| Component | Example | Meaning |
| --- | --- | --- |
| `VNUM` | `21.0.2` | Numeric version sequence. |
| `PRE` | `ea` in `21-ea` | Pre-release label prior to general availability. |
| `BUILD` | `13` in `21.0.2+13` | Build number, compared **numerically**. |
| `OPT` | `LTS` in `21.0.2+13-LTS` | Optional additional build-identifying information. |

**String-splitting trap:** `-` can appear inside `PRE` or `OPT`; do not split at the first hyphen and assume everything after it is a pre-release label.

### 4.1. Precedence rules during comparison

Under `Runtime.Version.compareTo`, components are evaluated sequentially:

1. **Version numbers**, compared as integers position by position.
2. **Pre-release**: when version numbers match, a build with `PRE` is lower than one without `PRE`.
3. **Build number**: when prior parts match, builds are compared **numerically**.
4. **Optional build information**: evaluated last when using full `compareTo`.

`String.compareTo` knows none of the precedences above; it only scans characters left to right.

### 4.2. Pre-release does not mean "newer because the string is longer"

~~~java
var preview = Runtime.Version.parse("21-ea");
var ga = Runtime.Version.parse("21");

System.out.println(preview.compareTo(ga) < 0); // true
~~~

`String.compareTo` would place `"21-ea"` after `"21"` because the string is longer. Java's version model places pre-releases **before** final releases sharing the same version number.

The `-ea` label here is only **pre-release information**; it is not a switch that automatically enables preview features. Enabling preview language features has separate compile/runtime flags.

### 4.3. Build numbers also need numeric comparison

~~~java
var build2 = Runtime.Version.parse("21+2");
var build10 = Runtime.Version.parse("21+10");

System.out.println(build2.compareTo(build10) < 0); // true
~~~

String comparison sees character `'2'` greater than `'1'`, whereas `Runtime.Version` recognizes build 2 is less than build 10.

### 4.4. Numeric vs. alphanumeric pre-releases

Per Javadoc, all-digit pre-release identifiers are compared **numerically**; non-numeric identifiers are compared lexicographically. Numeric labels precede non-numeric labels under Java rules. Do not mechanically apply another library's SemVer rules to Java version strings.

## 5. Using `Runtime.Version` for its intended purpose

`Runtime.Version` is the standard class in `java.lang` representing Java SE implementation version strings, available since Java 9; Java 10 added the getters `feature()`, `interim()`, `update()`, and `patch()`.

~~~java
Runtime.Version a = Runtime.Version.parse("17.0.2");
Runtime.Version b = Runtime.Version.parse("17.0.10");

System.out.println(a.compareTo(b) < 0); // true
~~~

For two valid strings, `compareTo` returns a result **matching version ordering**, not `String` lexicographical order.

A helper method:

~~~java
static boolean isAtLeast(String actual, String required) {
    Runtime.Version a = Runtime.Version.parse(actual);
    Runtime.Version b = Runtime.Version.parse(required);
    return a.compareTo(b) >= 0;
}
~~~

Use this method when input strings **genuinely follow JDK version syntax**, and business policy accepts ordering that includes pre-release, build, and optional build information.

### 5.1. `compareTo` guarantees only negative / 0 / positive sign

Do not write:

~~~java
// ANTI-PATTERN:
boolean older = a.compareTo(b) == -1;
~~~

Java does not guarantee every comparator returns only -1, 0, or 1. Write:

~~~java
boolean older = a.compareTo(b) < 0;
boolean sameOrder = a.compareTo(b) == 0;
boolean newer = a.compareTo(b) > 0;
~~~

This applies to `Comparable`/`Comparator` in general, not only `Runtime.Version`.

### 5.2. `equals` and `==` are not synonymous

`Runtime.Version` is a **value-based class**. Two instances describing the same version may be separate objects yet hold the same value.

~~~java
var a = Runtime.Version.parse("21.0.2");
var b = Runtime.Version.parse("21.0.2");
System.out.println(a.equals(b)); // true
~~~

Never use `a == b` to check version equality; never use a version object as a synchronization lock. Choose `equals` or `compareTo` according to your data contract.

### 5.3. Reading version info with explicit types

~~~java
var release = Runtime.Version.parse("21.0.2+13-LTS");

System.out.println(release.feature());               // 21
System.out.println(release.interim());               // 0
System.out.println(release.update());                // 2
System.out.println(release.patch());                 // 0
System.out.println(release.version());               // [21, 0, 2]
System.out.println(release.pre().orElse("(none)"));   // (none)
System.out.println(release.build().orElse(-1));       // 13
System.out.println(release.optional().orElse("none"));// LTS
~~~

| Method | Return type | Meaning |
| --- | --- | --- |
| `feature()` | `int` | Feature counter. |
| `interim()` | `int` | Interim counter; 0 if absent. |
| `update()` | `int` | Update counter; 0 if absent. |
| `patch()` | `int` | Patch counter; 0 if absent. |
| `version()` | `List<Integer>` | Numeric sequence of the version number, unmodifiable. |
| `pre()` | `Optional<String>` | Pre-release identifier, if present. |
| `build()` | `Optional<Integer>` | Build number, if present. |
| `optional()` | `Optional<String>` | Optional build information, if present. |

Do not call `pre().get()`, `build().get()`, or `optional().get()` without knowing whether the `Optional` holds a value. `Optional.empty()` is a normal state for this metadata.

## 6. `compareToIgnoreOptional` and `equalsIgnoreOptional`

Suppose two builds share the same version number and build number but have different optional metadata:

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-Custom");

System.out.println(a.equals(b));               // false
System.out.println(a.equalsIgnoreOptional(b)); // true
~~~

Under full `Runtime.Version.compareTo`, `OPT` is compared lexicographically after earlier parts, so the two strings are not equal under `equals`. When using `compareToIgnoreOptional`, Java **ignores only the optional build information**:

~~~java
System.out.println(a.compareToIgnoreOptional(b) == 0); // true
~~~

**Do not misread the method name:** `compareToIgnoreOptional` does **not** mean "ignore everything after the version number." It **still evaluates**:

- Version numbers.
- Pre-release labels.
- Build numbers.

It ignores only `OPT`. A version `21-ea` and `21` **still differ** under `compareToIgnoreOptional` because `ea` is a pre-release label.

### 6.1. Choosing the comparator per business policy

Use `compareTo` when you want to preserve **the full ordering** including optional build metadata. Use `compareToIgnoreOptional` when inputs differ only by additional labels and you **have decided** those labels should not affect comparison results.

Inventory, forensics, build management, and vendor-specific diagnostics may need to store and compare **full metadata**. Do not discard `OPT` simply because it looks decorative.

### 6.2. Caution with `TreeSet` and `TreeMap`

Ordered collections use their comparator to decide when two keys are considered duplicates:

~~~java
var versions = new java.util.TreeSet<Runtime.Version>(
        Runtime.Version::compareToIgnoreOptional);

versions.add(Runtime.Version.parse("21.0.2+13-LTS"));
versions.add(Runtime.Version.parse("21.0.2+13-Custom"));

System.out.println(versions.size()); // 1
~~~

Because the comparator ignores `OPT`, those two versions count as **duplicates under the comparator**, even though full `equals` returns `false`. If your goal is keeping every distinct vendor build, do not use an optional-ignoring comparator as the key order of a sorted set or map.

Use **`equalsIgnoreOptional`** when checking equivalence under the same policy as `compareToIgnoreOptional`; use `equals` when policy requires the complete version string.

## 7. Why is manual `split` on version strings so error-prone?

An anti-pattern:

~~~java
// ANTI-PATTERN: fails to handle JDK version string suffixes.
int feature = Integer.parseInt(versionText.split("\\.")[0]);
~~~

It may work on `21.0.2`, yet:

- `21-ea` has no dot; the first token is `21-ea`, which fails integer parsing.
- `21+13` has a build suffix immediately after the feature number.
- `21.0.2+13-LTS` requires parsing numbers and pre-release/build/optional per the grammar.
- `21.0.0` is **invalid** under JDK version grammar, though many homegrown parsers accept it.
- Extracting only the feature is insufficient when comparing two updates `17.0.2` and `17.0.10`.
- Component count may exceed four; logic reading only "the first three numbers" can lose ordering.

Do not use a hastily written regex in place of `Runtime.Version.parse` when Java versions themselves are the data being handled.

### 7.1. Invalid inputs must be reported clearly

`Runtime.Version.parse(String)` can throw:

| Exception | When |
| --- | --- |
| `IllegalArgumentException` | The string cannot be interpreted as a valid Java version. |
| `NumberFormatException` | A numeric component exceeds `Integer` range; this is a subclass of `IllegalArgumentException`. |
| `NullPointerException` | Argument `s` is `null`. |

Examples of invalid strings:

~~~text
17.0.0
21+01
1.8.0_321
abc
~~~

Those strings are shown solely to **illustrate validation**, not as guidance to use legacy version formats.

A contextual error-reporting helper:

~~~java
static Runtime.Version parseRequired(String value) {
    java.util.Objects.requireNonNull(value, "value");
    try {
        return Runtime.Version.parse(value);
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
                "Invalid Java runtime version: " + value, ex);
    }
}
~~~

Never swallow every error and silently return "version 0" or "latest"; an uncontracted fallback can silently subvert deployment policies.

### 7.2. The standard parser is not a universal version parser

`Runtime.Version.parse` does not arbitrarily accept:

- Full multi-line output of `java --version`.
- Any string prefixed with `v` formatted by another system.
- Maven, npm, Docker image, package, or internal release labels.
- Product-name prefixes, commit hashes, build dates, or marketing text.
- A SemVer string with pre-release/build labels outside Java's grammar.

Each input format must be parsed under **its own specification**. Never "guess" by randomly stripping `-`, `+`, or letters from strings.

## 8. Getting the running JVM version via `Runtime.version()`

If the goal is querying the **Java runtime version of the current process itself**, Java provides a structured API:

~~~java
Runtime.Version running = Runtime.version();
int feature = running.feature();
~~~

There is no need to read `System.getProperty("java.version")` and compare characters, nor to parse full `java -version` stdout.

A simple requirement check:

~~~java
boolean atLeast17 = Runtime.version().feature() >= 17;
~~~

This is a **feature-counter check**, suitable when business logic asks only for a minimum feature release. If you need to compare updates, patches, pre-releases, or builds, use the structured fields and appropriate policy.

### 8.1. The current runtime is not the version of every related tool

`Runtime.version()` tells you **the JVM executing this code**, without guaranteeing that:

- `javac` is configured to the same JDK.
- The IDE or build tool uses the same JVM as the production app.
- The application's bytecode target was set to the right version.
- Every dependency supports that runtime.
- APIs in modules not bundled into a custom runtime image are present.
- Preview features are enabled via the required flags.

When defining a **runtime support matrix**, manage compile target, class-file version, dependency compatibility, and real testing across supported JVMs.

### 8.2. Do not parse the full `java --version` output

The CLI command typically prints implementation name, release date, build, and VM details across multiple lines. The entire output **is not a Java version string** under `Runtime.Version.parse` grammar.

In Java code, use `Runtime.version()`. In CI/scripts, use structured sources or extract the version field under its contract; never compare whole stdout blocks with `String.compareTo`.

## 9. Java version ordering is insufficient to determine compatibility

A higher feature counter does not automatically promise that **all older applications** run properly under every configuration.

| Question | Appropriate data/mechanism |
| --- | --- |
| Which feature release is the current JVM? | `Runtime.version().feature()`. |
| How do two Java versions under JEP 322 order? | `Runtime.Version.compareTo`. |
| Can two builds differing only in `OPT` be treated as equivalent by policy? | `compareToIgnoreOptional` and `equalsIgnoreOptional`. |
| Does an app compiled for Java 17 run on 17? | Configure `javac --release` and run integration tests. |
| Is a specific module/API provided? | Check module, API availability, and runtime configuration. |
| Is a preview feature available? | Version + matching compile/run preview configuration. |
| Does the JDK have a specific security patch? | Vendor advisory, update/backport release, and relevant configuration. |
| Which library artifact version is newer? | Version semantics of that library ecosystem. |

### 9.1. Why is a feature version not a security certificate?

An update on an older Java branch may receive vendor-backported patches. A newer Java branch may follow a different support policy or lack updates in a given distribution channel.

Consequently, `Runtime.Version.compareTo` helps **establish order under the JDK model**, yet it is not "sole proof" that a JVM addresses a **specific CVE**, carries LTS support, or meets organizational compliance standards.

### 9.2. A version number is not sufficient for source/binary compatibility

Do not toggle features purely by checking the feature number. For example, code calling a new API needs a compatible compiler target; a class file compiled for a higher version **cannot even load on a lower JVM**, failing before the program reaches a `Runtime.version()` check.

When supporting multiple JVMs, organize packaging and testing for those environments rather than adding an `if (feature >= 17)` inside a class compiled with an incompatible class-file format.

## 10. `Runtime.Version` does not replace comparators for other ecosystems

Many versioning schemes exist:

| Version source | Example | Should `Runtime.Version` be used? |
| --- | --- | --- |
| Java/JDK under JEP 322 | `21.0.2+13-LTS` | **Yes**, if syntactically valid. |
| SemVer library | `1.2.3-alpha.1+meta` | **Not by default**; grammar and precedence differ. |
| Maven artifact version | `2.0.0-RC1` | Needs Maven/artifact policy comparator. |
| Docker image tag | `release-2024-01` | Tags can be arbitrary identifiers. |
| Android API level | API level integer | Evaluate under API-level semantics. |
| Internal release | `build_2024_11` | Use that system's own contract. |

When comparing dependency versions, rely on dependency-management tooling or a semantically appropriate comparator library. **A String with digits and dots is not necessarily a Java version string.**

### 10.1. Zero-padding is not a general solution

One might consider turning `9` into `09`, keeping `10` as `10`, and comparing Strings. This works only under very narrow assumptions about component width, component count, and absence of suffixes. It fails for pre-release, build, optional metadata, or invalid syntax.

Once you are able to normalize components accurately, representing them as a **structured version type** is far clearer.

### 10.2. Custom comparators using subtraction can overflow

~~~java
// ANTI-PATTERN if two numbers can be very large:
int result = leftFeature - rightFeature;
~~~

Use `Integer.compare(leftFeature, rightFeature)` if you genuinely need to compare integers. For Java version strings, use the standard `Runtime.Version.compareTo` comparator so you never reimplement pre/build/optional logic yourself.

## 11. Complete, verified Java 17+ program

This program compares the same two strings in each pair **lexicographically** and **version-aware**, extracts components, checks optional metadata, and catches parser errors. Outputs do not depend on a specific JVM build except for the two checks explicitly noting Java 17+.

Create **`JavaVersionComparisonDemo.java`**:

~~~java
import java.util.List;

public class JavaVersionComparisonDemo {
    static Runtime.Version v(String text) {
        return Runtime.Version.parse(text);
    }

    static String symbol(int comparison) {
        return comparison < 0 ? "<" : comparison > 0 ? ">" : "=";
    }

    static void compare(String left, String right) {
        System.out.println(left + " ? " + right + " : text=" +
                symbol(left.compareTo(right)) + ", version=" +
                symbol(v(left).compareTo(v(right))));
    }

    public static void main(String[] args) {
        compare("9", "10");
        compare("10.0.10", "10.0.2");
        compare("17.0.10", "17.0.2");
        compare("21+2", "21+10");
        compare("21-ea", "21");
        compare("10.0.2", "10.0.2.1");

        Runtime.Version release = v("21.0.2+13-LTS");
        System.out.println("feature=" + release.feature());
        System.out.println("interim=" + release.interim());
        System.out.println("update=" + release.update());
        System.out.println("patch=" + release.patch());
        System.out.println("numbers=" + release.version());
        System.out.println("pre=" + release.pre().orElse("(none)"));
        System.out.println("build=" + release.build().orElse(-1));
        System.out.println("optional=" + release.optional().orElse("(none)"));

        Runtime.Version vendorA = v("21.0.2+13-LTS");
        Runtime.Version vendorB = v("21.0.2+13-Custom");
        System.out.println("vendor full-equal=" + vendorA.equals(vendorB));
        System.out.println("vendor ignore-optional-equal=" +
                vendorA.equalsIgnoreOptional(vendorB));
        System.out.println("vendor compareTo=" +
                symbol(vendorA.compareTo(vendorB)));
        System.out.println("vendor compare-ignore-optional=" +
                symbol(vendorA.compareToIgnoreOptional(vendorB)));

        for (String input : List.of(
                "17.0.0", "1.8.0_321", "21+01", "abc")) {
            try {
                v(input);
                System.out.println("parsed unexpected: " + input);
            } catch (IllegalArgumentException ex) {
                System.out.println("invalid=" + input);
            }
        }

        System.out.println("running-feature-positive=" +
                (Runtime.version().feature() > 0));
        System.out.println("at-least-17=" +
                (Runtime.version().compareTo(v("17")) >= 0));
    }
}
~~~

Compile and run commands:

~~~bash
javac -encoding UTF-8 JavaVersionComparisonDemo.java
java JavaVersionComparisonDemo
~~~

**Stdout verified with JDK 24:**

~~~text
9 ? 10 : text=>, version=<
10.0.10 ? 10.0.2 : text=<, version=>
17.0.10 ? 17.0.2 : text=<, version=>
21+2 ? 21+10 : text=>, version=<
21-ea ? 21 : text=>, version=<
10.0.2 ? 10.0.2.1 : text=<, version=<
feature=21
interim=0
update=2
patch=0
numbers=[21, 0, 2]
pre=(none)
build=13
optional=LTS
vendor full-equal=false
vendor ignore-optional-equal=true
vendor compareTo=>
vendor compare-ignore-optional==
invalid=17.0.0
invalid=1.8.0_321
invalid=21+01
invalid=abc
running-feature-positive=true
at-least-17=true
~~~

### 11.1. Meaning of key lines

- `9 ? 10 : text=>, version=<`: String comparison orders versions backwards due to character order.
- `17.0.10 ? 17.0.2 : text=<, version=>`: update 10 is greater than update 2.
- `21+2 ? 21+10 : text=>, version=<`: build numbers are compared numerically.
- `21-ea ? 21 : text=>, version=<`: pre-release is lower than the final release.
- `numbers=[21, 0, 2]`: numeric components actually present in the string.
- `vendor full-equal=false`, `vendor ignore-optional-equal=true`: same version/build, differing optional metadata.
- `vendor compareTo=>`, `vendor compare-ignore-optional==`: illustrates two comparators with **different policies**.
- `invalid=...`: parser rejects strings not conforming to Java version syntax.
- `at-least-17=true`: true on the tested JDK 24 and any Java 17+ JVM supporting this code; **do not generalize** across all JVM environments.

The `symbol` helper maps comparator results to `<`, `=`, `>` so it never assumes `compareTo` returns exactly -1 or +1.

## 12. Applying to real-world code

### 12.1. Checking a minimum feature requirement

~~~java
static void requireFeatureAtLeast(int requiredFeature) {
    int current = Runtime.version().feature();
    if (current < requiredFeature) {
        throw new IllegalStateException(
                "Requires Java feature " + requiredFeature
                        + ", current feature " + current);
    }
}
~~~

This checks **the feature number**, not a sufficient condition for compatibility if compiled classes cannot run on an older JVM. When shipping multi-Java libraries, configure builds and test against a support matrix.

### 12.2. Checking a structured minimum update

~~~java
var minimum = Runtime.Version.parse("17.0.10");
boolean meetsVersionOrder =
        Runtime.version().compareTo(minimum) >= 0;
~~~

If policy permits **only the 17 branch**, check `Runtime.version().feature() == 17` as well. Otherwise, higher branches also pass the comparator threshold.

For a specific vulnerability, a comparator alone cannot confirm it is patched; check vendor bulletins/patch matrices.

### 12.3. Sorting a list of Java version strings

~~~java
var versions = new java.util.ArrayList<>(
        java.util.List.of("17.0.10", "17.0.2", "21", "9", "10")
);

versions.sort(
        java.util.Comparator.comparing(Runtime.Version::parse)
);

System.out.println(versions);
// [9, 10, 17.0.2, 17.0.10, 21]
~~~

This example is valid only when input strings are **syntactically valid Java version strings**. For large lists, parse and cache `Runtime.Version` instances rather than re-parsing inside the comparator.

### 12.4. Data policies should remain cleanly separated

~~~text
JDK runtime version       -> Runtime.Version
Feature-only gate         -> Runtime.version().feature()
Dependency SemVer         -> ecosystem parser/comparator
Build artifact identifier -> separate metadata
Security patch decision   -> vendor advisory + exact build
~~~

Do not create a method named `compareAnyVersion` that applies the same logic to every data type listed above.

## 13. Testing strategy

Pairs to include in unit tests:

| A | B | `Runtime.Version.compareTo` |
| --- | --- | --- |
| `9` | `10` | `A < B` |
| `10.0.10` | `10.0.2` | `A > B` |
| `17.0.10` | `17.0.2` | `A > B` |
| `21+2` | `21+10` | `A < B` |
| `21-ea` | `21` | `A < B` |
| `10.0.2` | `10.0.2.1` | `A < B` |

Also test:

- Parser rejects `17.0.0`, `21+01`, and non-Java-version strings.
- `feature()`/`interim()`/`update()`/`patch()` return the right values when components are absent.
- `pre()`/`build()`/`optional()` are present or empty as expected.
- `compareToIgnoreOptional` does not ignore `PRE` or `BUILD`.
- `equalsIgnoreOptional` and `equals` are applied consistently with policy.
- A `TreeSet` with an optional-ignoring comparator retains only one of the values treated as duplicates.
- Test against real JVM data without hard-coding a fixed CI machine version string.

### 13.1. Rules of a valid comparator

For custom comparators, consistency and transitivity are required:

- If `a < b` and `b < c`, then `a < c`.
- Comparing `a` to `b` has the opposite sign of comparing `b` to `a`.
- The same two unchanged values yield consistent results.
- `compare(a, b) == 0` must align with data-equality policy.

`Runtime.Version` already implements these rules under Java's version specification. Manually splitting and comparing fields while forgetting pre/build/optional can introduce subtle bugs.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `String.compareTo` on Java versions. | Reverses ordering of multi-digit components. | `Runtime.Version.parse` + `compareTo`. |
| Using `compareToIgnoreCase`. | Changes only casing, not version logic. | Choose a spec-compliant comparator. |
| Thinking `21-ea` is greater than `21`. | Pre-release treated as newer than GA. | Follow JDK `PRE` rules. |
| Treating build `+2` as greater than `+10`. | Compares characters, not numbers. | Let `Runtime.Version` compare builds. |
| Forcing everything into three numbers with `split`. | Loses pre-release, build, metadata, and extra components. | Parser/typed getters. |
| Treating `17.0.0` as a valid JDK version string. | `Runtime.Version.parse` rejects it. | Use canonical form. |
| Using deprecated `major`/`minor`/`security` getters. | Old names do not reflect Java 10 model. | `feature`/`interim`/`update`. |
| Assuming `compareToIgnoreOptional` drops all suffixes. | May mistakenly ignore pre-release/build. | It ignores only `OPT`. |
| Checking `compareTo(...) == -1`. | Violates `Comparator` contract. | Check sign `< 0`. |
| Comparing `Runtime.Version` with `==`. | Compares object references of a value-based class. | `equals` or comparator. |
| Using `Runtime.Version` for library SemVer. | Different version grammars. | Ecosystem-specific comparator. |
| Using feature version to claim security patching. | Vendor/backport/patch data may differ. | Advisories and build metadata. |
| Believing runtime feature alone guarantees API/bytecode runs. | Modules/flags/dependencies/compile target still matter. | Real compatibility tests. |
| Subtracting two numbers in a custom comparator. | Can integer-overflow. | `Integer.compare`. |

## 15. Exercises with answers

**Q1.** Why is `"9".compareTo("10") > 0` true while Java 9 is older than Java 10?

**Answer:** String comparison compares `'9'` and `'1'`, not integers 9 and 10. Use `Runtime.Version.parse("9").compareTo(Runtime.Version.parse("10")) < 0`.

**Q2.** Compare `17.0.2` and `17.0.10` properly.

**Answer:** `17.0.2 < 17.0.10` because update 2 is less than update 10; `String.compareTo` reverses them.

**Q3.** `21-ea` and `21`: which comes first?

**Answer:** `21-ea` is lower than `21`, which lacks a pre-release label.

**Q4.** Is build `21+2` newer than `21+10`?

**Answer:** No. Build 2 < build 10; never compare only the first digit of the build component.

**Q5.** For `Runtime.Version.parse("21.0.2+13-LTS")`, what do the getters return?

**Answer:** `feature=21`, `interim=0`, `update=2`, `patch=0`, `version=[21, 0, 2]`, `build=13`, `optional="LTS"`, `pre` absent.

**Q6.** Is `Runtime.Version.parse("17.0.0")` valid?

**Answer:** No. Version numbers have no trailing zero components. Use `"17"` to represent a version with subsequent components equal to 0.

**Q7.** Does `compareToIgnoreOptional` ignore the `-ea` label?

**Answer:** No, because `-ea` is `PRE`. It ignores only `OPT` information; numeric parts, pre-release, and build number are still compared.

**Q8.** Why can a `TreeSet` using an optional-ignoring comparator drop a vendor build?

**Answer:** The comparator returns 0 for two versions differing only in `OPT`, so `TreeSet` treats them as the same element under the comparator. If all vendor builds must be preserved, pick another policy.

**Q9.** What should you use to check that the running JVM feature is Java 17 or newer?

**Answer:** `Runtime.version().feature() >= 17`. You must still verify class files, preview flags, modules, and dependencies separately.

**Q10.** Should `Runtime.Version.parse` be used to compare Maven releases `1.2.3-RC1` and `1.2.3`?

**Answer:** Not by default. Use a parser/comparator matching Maven or the specific library's semantics.

**Q11.** If build `A` has a smaller feature than build `B`, can you conclude `B` has patched a given CVE?

**Answer:** No. You need the vendor's security bulletin and exact update; the feature counter is not a security certificate.

**Q12.** Does `compareTo` returning `-3` violate the contract?

**Answer:** No. The contract requires only negative/zero/positive. Check `a.compareTo(b) < 0` instead of `== -1`.

## 16. Adoption checklist

- [ ] I am sure the input data is a **Java/JDK version string**, not a SemVer string or other tag.
- [ ] I use `Runtime.Version.parse` when comparing JDK version strings.
- [ ] I do not use `String.compareTo` or `compareToIgnoreCase` to choose a newer Java version.
- [ ] I understand `FEATURE.INTERIM.UPDATE.PATCH` and the Java 10+ meanings.
- [ ] I do not use deprecated version getters in new code.
- [ ] I handle pre-release/build/optional intentionally according to policy.
- [ ] I do not mistake `compareToIgnoreOptional` for ignoring all suffixes.
- [ ] I do not treat `21.0.0` as a standard JDK format for parsing.
- [ ] I catch/report invalid inputs instead of silently substituting arbitrary versions.
- [ ] I use `Runtime.version()` when only the current process's JVM is needed.
- [ ] When checking only feature, I do not infer bytecode or preview/module compatibility.
- [ ] I do not use version ordering as sole proof of security/LTS status.
- [ ] I do not apply `Runtime.Version` to dependencies using other version grammars.
- [ ] I check comparator results by sign, never exact ±1.
- [ ] I avoid reference equality and synchronization on `Runtime.Version` instances.
- [ ] I test pairs covering numeric updates, builds, pre-releases, and optional metadata.
- [ ] I explicitly specify equivalence policy in `TreeSet`/`TreeMap` if using an optional-ignoring comparator.

## 17. Official references still in force

1. [Oracle Java SE 26 — `Runtime.Version`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html): version grammar, `parse`, `compareTo`, `compareToIgnoreOptional`, numeric components, pre/build/optional, and value-based behavior.
2. [OpenJDK JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322): definition of `FEATURE.INTERIM.UPDATE.PATCH` since Java 10 and rationale for the time-based model.
3. [Oracle Java SE 26 — `Runtime.version()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html#version()): retrieving the currently running Java runtime version.
4. [Oracle Java SE 26 — `String.compareTo`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#compareTo(java.lang.String)): lexicographical ordering of `String`.
5. [Oracle Java SE 26 — `Comparable`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Comparable.html): meaning of negative/zero/positive values and natural ordering.
6. [Oracle Java SE 26 — `Comparator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html): key-based comparators and ordering rules.
7. [Oracle Java SE 26 — `TreeSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeSet.html): comparator impact on duplicate detection in sorted sets.
8. [Oracle Java SE 26 — `Optional`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html): reading pre/build/optional components that may be absent.
9. [OpenJDK JEP 223 — New Version-String Scheme](https://openjdk.org/jeps/223): foundation of the version grammar refined by JEP 322.

**Conclusion:** `String.compareTo` uses character order and **does not understand version numbers**. It can misorder `"9"`/`"10"`, updates `"17.0.10"`/`"17.0.2"`, builds `"+2"`/`"+10"`, or preview versions `"21-ea"`. For Java version strings under the Java 10+ model, use **`Runtime.Version.parse` with `compareTo`**; if only checking the current JVM's feature, use **`Runtime.version().feature()`**. Versions from other libraries/ecosystems must be compared with **their own rules**, and version ordering never substitutes for compatibility or security-patch evaluation.
