# Meaning of FEATURE, INTERIM, UPDATE, and PATCH in the Java Version Model

## 1. Purpose and Java 10 context

Since **Java 10**, the JDK and Java SE platform have used a version-numbering model aligned with the time-based release cadence, standardized in **OpenJDK JEP 322 — Time-Based Release Versioning**. The first four components of a version number each have a distinct meaning:

~~~text
$FEATURE.$INTERIM.$UPDATE.$PATCH
~~~

This model still applies in modern Java. When reading strings such as `21`, `21.0.2`, or `21.0.2.1`, you must understand **each number's position**, rather than interpreting them like major/minor/patch triplets from other products.

**Illustrative examples, not claims about the JDK installed on your machine:**

| Version number | FEATURE | INTERIM | UPDATE | PATCH | Structural meaning |
| --- | ---: | ---: | ---: | ---: | --- |
| `21` | 21 | 0 | 0 | 0 | Feature release 21, with no other components written |
| `21.0.1` | 21 | 0 | 1 | 0 | First update release on feature line 21 |
| `21.0.2` | 21 | 0 | 2 | 0 | Second update release on feature line 21 |
| `21.0.2.1` | 21 | 0 | 2 | 1 | Emergency patch for update level 21.0.2 |
| `17.0.10` | 17 | 0 | 10 | 0 | Feature line 17, update counter 10 |
| `21.1` | 21 | 1 | 0 | 0 | Syntactic numeric form with INTERIM=1; does not imply such an actual JDK release existed |

**An important note:** an example version can **be parsed** without necessarily representing a JDK package ever released by a vendor. `Runtime.Version.parse` does not query a vendor's release repository; it only processes a **syntactically valid string**.

To inspect the JDK version actually used when running an application:

~~~java
// Java 10+, inside a method.
Runtime.Version runtime = Runtime.version();

System.out.println(runtime.feature());
System.out.println(runtime.interim());
System.out.println(runtime.update());
System.out.println(runtime.patch());
~~~

These four printed lines depend on **the running JVM**, so there is no single concrete numeric stdout across all machines. Section 10 provides a Java 17+ program using fixed sample version strings to produce exact, verifiable stdout.

## 2. FEATURE: counter for feature releases

**`FEATURE`** is the first element of the version number and increments with every **feature release**, regardless of whether few or many specific features are added.

~~~text
17
18
19
20
21
...
~~~

In OpenJDK's six-month release model:

- Feature releases typically arrive around **March** and **September**.
- The `FEATURE` counter increments from one feature release to the next.
- A feature release may add APIs, tools, language/JVM features, or other changes through the corresponding standardization process.
- Under published release policies, a feature release may include incompatible changes or removals announced through the proper process; do not treat every FEATURE increment as a minor bug-fix update.

For example, `17` and `21` are **two different FEATURE values**. The number `21` does not mean "version 2.1" or "21 patches." It is the release-line index under the Java model since JDK 10.

~~~java
Runtime.Version v = Runtime.Version.parse("21.0.2");

System.out.println(v.feature()); // 21
~~~

### FEATURE is different from application compatibility

If an application runs on a JDK with `feature() == 21`, that **does not prove** all of the application's libraries, bytecode, modules, and configuration are compatible with Java 21. Compatibility also depends on:

- Bytecode level of `.class` files and the `--release` used at compile time.
- Platform APIs invoked by the code.
- Module rules, reflective access, and behavioral changes.
- Bundled libraries, frameworks, and native dependencies.
- Choice of compiler, runtime image, and JVM flags.

`feature()` is a **platform version number**, not an automatic compatibility certificate.

### FEATURE and LTS are two separate pieces of information

Some JDK lines receive **long-term support (LTS)** from individual distributors, but `FEATURE` **does not encode** a distributor's support policy or expiration date. For instance, an application may select an LTS line under operational standards, but security update schedules, support scope, and distribution terms must be verified against **the specific vendor and product offering**.

Do not write logic like "`feature() % 4 == ...` means always LTS" or assume every vendor commits to identical support lifecycles.

## 3. INTERIM: counter reserved for interim releases

**`INTERIM`** is the second element. Under JEP 322, it is reserved for **interim releases** that may contain bug fixes and compatible enhancements without changing standard APIs, removing features, or introducing incompatible changes under that release group's contract.

This is a **capability designed into the general model**, **not a recurring interim-release cycle** taking place in OpenJDK's six-month cadence.

In the six-month model in effect:

~~~text
$INTERIM = 0
~~~

This slot is kept so the model can support another release cadence if release policy changes. Do not confuse `INTERIM` with quarterly security update releases.

### Why does a 0 appear in the middle of a version?

~~~text
21.0.2
   ^
   INTERIM = 0
~~~

This is an **intermediate `0`**, which must be preserved so `UPDATE` remains the third component. If you strip it out and turn `21.0.2` into `21.2`, you have turned `UPDATE=2` into `INTERIM=2`. The two numbers have **different meanings** and are not the same version.

~~~java
var update = Runtime.Version.parse("21.0.2");
var interimExample = Runtime.Version.parse("21.2");

System.out.println(update.interim()); // 0
System.out.println(update.update());  // 2

System.out.println(interimExample.interim()); // 2
System.out.println(interimExample.update());  // 0
~~~

`21.2` is used as a **numeric parsing example**, not a claim that an official JDK 21.2 exists. This is why you should never strip `0` components that sit **in the middle** of a version number.

### INTERIM is not minor in the old sense

The `Runtime.Version` methods `major()`, `minor()`, and `security()` still exist for compatibility with legacy code, but they have been **marked deprecated since Java 10** because the meaning of the version positions changed.

The style recommended by current Javadoc is:

~~~java
v.feature(); // Replaces major()
v.interim(); // Replaces minor()
v.update();  // Replaces security()
v.patch();   // Fourth component
~~~

Do not use `minor()` to read patch releases, because that value corresponds to INTERIM and in the current model is typically `0`.

## 4. UPDATE: counter for compatible update releases

**`UPDATE`** is the third element. An **update release** primarily contains compatible fixes: security vulnerabilities, regressions, or bugs in newly released features.

Examples within the same feature line:

~~~text
21       -> FEATURE=21, INTERIM=0, UPDATE=0, PATCH=0
21.0.1   -> FEATURE=21, INTERIM=0, UPDATE=1, PATCH=0
21.0.2   -> FEATURE=21, INTERIM=0, UPDATE=2, PATCH=0
21.0.3   -> FEATURE=21, INTERIM=0, UPDATE=3, PATCH=0
~~~

This is an **update counter value**, not a day or month indicator. `UPDATE=3` does not mean three vulnerabilities were fixed or that every release contains the same number of patches.

In the current JDK release cadence, updates are scheduled roughly one month after a feature release and on subsequent quarterly cycles. **A planned schedule does not guarantee your machine is automatically upgraded**: the distributor, update mechanism, deployment region, and enterprise policy still govern the actual version running.

~~~java
var v = Runtime.Version.parse("21.0.12");

System.out.println(v.feature()); // 21
System.out.println(v.interim()); // 0
System.out.println(v.update());  // 12
System.out.println(v.patch());   // 0
~~~

### UPDATE is not PATCH

A scheduled update may include security fixes or other compatible fixes; that is **UPDATE**, not that the fourth `PATCH` component must increment just because "security patch" appears in the release notes. Naming each release level accurately avoids confusing **the type of release cycle** with **the fix content**.

### UPDATE and "already safe" are not synonymous

Within the same FEATURE, a higher UPDATE is generally a newer release on that line. However, relying on `update()` alone is insufficient to conclude that a product is patched against all CVEs, supported until a given date, or running the vendor's proper build.

You must combine:

- Full version (including FEATURE/INTERIM/UPDATE/PATCH if present).
- Build and distributor information if binary differences matter.
- Release date and release notes/security advisories.
- Patch deployment policy and the actual JDK version running in production.

If an organization uses multiple JDK vendors, differences in builds and backports can matter; avoid over-inferring from the first three numbers.

## 5. PATCH: counter for emergency patch releases

**`PATCH`** is the fourth element and increments when an **emergency** release is needed to fix a critical issue (*emergency patch release*).

Example:

~~~text
21.0.2     -> PATCH = 0
21.0.2.1   -> PATCH = 1
~~~

`21.0.2.1` means: feature line 21, no interim, update 2, followed by emergency patch level 1. It does **not** mean a new feature release was issued, nor does it mean the update counter incremented to 3.

~~~java
var regular = Runtime.Version.parse("21.0.2");
var emergency = Runtime.Version.parse("21.0.2.1");

System.out.println(regular.patch());      // 0
System.out.println(emergency.patch());    // 1
System.out.println(emergency.update());   // 2
~~~

### PATCH differs from UPDATE in purpose

| Criterion | UPDATE | PATCH |
| --- | --- | --- |
| Component | Third | Fourth |
| Release type | Compatible update release, usually scheduled | Emergency patch when needed |
| Typical content | Security, regressions, bug fixes | Critical issue requiring an out-of-cycle fix |
| Structural example | `21.0.3` | `21.0.2.1` |
| What must not be inferred? | Does not guarantee zero remaining vulnerabilities | Does not necessarily appear in every update cycle |

**Do not assume PATCH is always 0.** Although many releases use three-component names like `21.0.12`, the model allows a fourth component when needed. Conversely, do not manually append `.0` as a trailing component to every version string.

### When PATCH increments, do the other components stay the same?

In `21.0.2` → `21.0.2.1`, FEATURE/INTERIM/UPDATE remain unchanged and PATCH increments. By the model's rules, when a higher-order component increments, all following components are dropped to begin the next version line.

Example of **version numeric ordering**:

~~~text
21.0.2   < 21.0.2.1 < 21.0.3 < 22
~~~

This is a **numeric version** ordering relationship. When comparing EA/GA builds and metadata, you also need to understand the components after the version number in sections 7–8.

## 6. Trailing zeros are omitted, middle zeros are kept

Under JEP 322, numeric version components are valid non-negative integers without **leading zeros**, and a **version number has no trailing 0 components**.

This has two important consequences.

### 6.1. Missing trailing components have a logical value of 0

~~~text
21             -> FEATURE=21, INTERIM=0, UPDATE=0, PATCH=0
21.0.1         -> FEATURE=21, INTERIM=0, UPDATE=1, PATCH=0
21.0.2.1       -> FEATURE=21, INTERIM=0, UPDATE=2, PATCH=1
~~~

When read via `Runtime.Version`:

~~~java
var onlyFeature = Runtime.Version.parse("21");
var oneUpdate = Runtime.Version.parse("21.0.1");

System.out.println(onlyFeature.interim()); // 0
System.out.println(onlyFeature.update());  // 0
System.out.println(onlyFeature.patch());   // 0

System.out.println(oneUpdate.patch());     // 0
~~~

`21.0.1` is valid because `0` is in the middle while the final component is `1`.

### 6.2. Do not append trailing zeros to version numbers

The following illustrative strings are **not in canonical version-number form**:

~~~text
21.0
21.0.0
21.0.2.0
~~~

Replace them with `21`, `21`, and `21.0.2`, respectively. Do not assume "all four numbers are needed to be valid." On Java 17, `Runtime.Version.parse` validates version-string syntax and throws `IllegalArgumentException` for these malformed trailing-zero examples.

### 6.3. Do not omit middle zeros

~~~text
21.0.2     -> INTERIM=0, UPDATE=2
21.2       -> INTERIM=2, UPDATE=0
~~~

The two strings have different meanings and comparison order. If you build version strings by manual concatenation, preserve each component's **position** rather than calling `split` and dropping every element equal to `"0"`.

### 6.4. Fifth and subsequent components may exist

JEP 322 allows a fifth and subsequent elements for implementors/platforms to use under their own policies, such as downstream-distributor-specific patches. The four standard accessors `feature()/interim()/update()/patch()` retrieve only **the first four positions**; when you need the full numeric sequence, use `Runtime.Version.version()`.

Do not assign a universal international meaning to the fifth position, and do not conclude that two builds sharing the first four numbers are completely identical.

## 7. Distinguishing VERSION NUMBER from VERSION STRING

A **version number** consists of the positional numeric sequence; a **version string** may contain additional information.

General forms:

~~~text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+-$OPT)?
~~~

This expresses the forms supported by JEP 322; the `?` symbol means "optional," not a literal character to type. The components are:

| Component | Example | Meaning |
| --- | --- | --- |
| `$VNUM` | `21.0.2` | Version number sequence; first four positions are FEATURE/INTERIM/UPDATE/PATCH |
| `$PRE` | `ea` | Pre-release identifier, such as an early-access build |
| `$BUILD` | `13` | Build number |
| `$OPT` | `LTS` | Optional build information supplied by the implementor |

Examples:

~~~text
21
21.0.2
21.0.2+13
21.0.2+13-LTS
21-ea+3
21.0.2.1+1
~~~

`+13` is the **build number**, not `UPDATE=13`. `-ea` marks a pre-GA release, not `INTERIM`. `-LTS` after the build is **optional build information**, and does not become the fifth number of the version number.

~~~java
var release = Runtime.Version.parse("21.0.2+13-LTS");

System.out.println(release.feature());  // 21
System.out.println(release.interim());  // 0
System.out.println(release.update());   // 2
System.out.println(release.patch());    // 0
System.out.println(release.build().orElse(-1)); // 13
System.out.println(release.optional().orElse("")); // LTS
~~~

### LTS is distributor-supplied information

JEP 322 defines a convention allowing implementors to mark a long-term support line with `$OPT` information starting with `LTS`. However, **the presence or absence of `LTS` in a version string does not by itself prove support rights, patch schedules, terms of use, or equivalence across distributions**.

To make operational decisions (such as maintaining a JDK for 24 months), consult the vendor's official announcements, product scope, and security policies rather than just checking for `LTS` in a string.

### PRE differs from UPDATE/PATCH

~~~java
var early = Runtime.Version.parse("21-ea+3");

System.out.println(early.feature()); // 21
System.out.println(early.pre().orElse("")); // ea
System.out.println(early.build().orElse(-1)); // 3
~~~

`21-ea+3` is not `UPDATE=3`. The plus sign starts the build part; only the third component **inside `$VNUM`** is UPDATE.

## 8. Use Runtime.Version instead of string comparison

### 8.1. Reading the running JVM version

~~~java
Runtime.Version runtime = Runtime.version();

int feature = runtime.feature();
int interim = runtime.interim();
int update = runtime.update();
int patch = runtime.patch();
~~~

`Runtime.version()` returns a `Runtime.Version` object describing **the current runtime's** version. The value depends on the JDK/JRE executing the application; do not infer it from source file names or from `--release` at compile time.

You can run `java --version` in a terminal to see the corresponding runtime/VM build and distribution info. Its output is **live machine data** and should not be treated as a fixed "exact stdout" for a hypothetical example.

### 8.2. Parsing any syntactically valid string

~~~java
Runtime.Version parsed = Runtime.Version.parse("17.0.10");

System.out.println(parsed.feature()); // 17
System.out.println(parsed.interim()); // 0
System.out.println(parsed.update());  // 10
System.out.println(parsed.patch());   // 0
~~~

`parse(String)` only parses syntax. It **does not download a JDK**, contact a distributor's website, or **verify whether a release package actually exists or is currently supported**.

### 8.3. Do not compare lexicographically

Strings:

~~~text
"21.0.10"
"21.0.9"
~~~

When compared with `String.compareTo`, the character `'1'` of `10` is treated as smaller than `'9'`, leading to an incorrect version-number order.

~~~java
String a = "21.0.10";
String b = "21.0.9";

System.out.println(a.compareTo(b) > 0); // false — wrong for version order
System.out.println(
        Runtime.Version.parse(a)
                .compareTo(Runtime.Version.parse(b)) > 0
); // true — correct by numeric components
~~~

`Runtime.Version.compareTo` compares version components according to JDK rules. Do not use manual string comparisons when accurate version sorting is needed.

### 8.4. Ordering within the same FEATURE line

~~~java
var base = Runtime.Version.parse("21.0.2");
var emergency = Runtime.Version.parse("21.0.2.1");
var nextUpdate = Runtime.Version.parse("21.0.3");
var nextFeature = Runtime.Version.parse("22");

System.out.println(emergency.compareTo(base) > 0);        // true
System.out.println(nextUpdate.compareTo(emergency) > 0); // true
System.out.println(nextFeature.compareTo(nextUpdate) > 0); // true
~~~

Do not split strings into pieces and compare `UPDATE` in isolation. A version on a newer FEATURE can have UPDATE equal to 0 and still be newer than an older FEATURE with a large UPDATE.

### 8.5. Pre-release, build, and optional metadata

`Runtime.Version` provides:

~~~java
v.pre();      // Optional<String>
v.build();    // Optional<Integer>
v.optional(); // Optional<String>
~~~

When comparing two version strings, `compareTo` processes the relevant metadata according to the API rules. If you want to **ignore only the optional `$OPT` information**, use `compareToIgnoreOptional` or `equalsIgnoreOptional` instead of manually trimming the end of the string.

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13");

System.out.println(a.equalsIgnoreOptional(b)); // true
System.out.println(a.compareToIgnoreOptional(b) == 0); // true
~~~

**Note:** `IgnoreOptional` does not mean "ignore everything after `+`" or "compare only FEATURE." It ignores **optional build information**, while pre-release and build numbers still follow their own rules. Consult the Javadoc when verifying a complex comparison policy.

## 9. Examples of version decisions in an application

### 9.1. Checking a minimum FEATURE requirement

If an application requires **APIs introduced in Java 17**, it can check the runtime:

~~~java
if (Runtime.version().feature() < 17) {
    throw new IllegalStateException(
            "This program requires Java 17 or newer");
}
~~~

This snippet is suitable when the business requirement is **no lower than Java 17 at the feature level**. However, it does not replace bytecode checks: if the class was compiled targeting Java 17, a much older JVM may reject loading the class with `UnsupportedClassVersionError` **before** ever reaching the `if` statement.

### 9.2. Requiring a specific update level

Suppose a distributor issues a security recommendation on the Java 21 line and you need to compare against `21.0.12`:

~~~java
Runtime.Version installed = Runtime.version();
Runtime.Version minimum = Runtime.Version.parse("21.0.12");

if (installed.feature() == 21
        && installed.compareTo(minimum) < 0) {
    System.err.println("Java 21 runtime is below the target update");
}
~~~

This snippet **only illustrates how to compare**; it is not an announcement that `21.0.12` is the current minimum security baseline. Before setting a threshold, verify the patch, build, vendor, and date against real advisories.

**Do not** set a simplistic condition like `installed.update() < 12` across **all FEATUREs**: a newer feature JDK can have `update() == 0`, which does not make it older than all JDK 21 releases.

### 9.3. Logging environment information

~~~java
Runtime.Version version = Runtime.version();

System.out.println("JDK version: " + version);
System.out.println("Feature level: " + version.feature());
~~~

When troubleshooting incidents, you can also log values from `System.getProperty("java.vendor")`, `System.getProperty("java.vendor.version")`, `System.getProperty("java.version.date")` if provided by the environment, and the output of `java --version`. Avoid logging unrelated sensitive configuration details.

`java.version.date` is a property added by JEP 322 that helps identify the planned/actual GA date of the release. It differs from `UPDATE` and should not be turned into a fifth numeric version element.

### 9.4. Java source/target differs from Runtime.Version

Three independent things:

- **Language**: source syntax supported by the compiler.
- **Bytecode**: class-file level supported by the JVM.
- **Runtime APIs and patches**: the actual runtime version executing.

~~~bash
# Example using a newer JDK to compile a program targeting Java 17:
javac --release 17 MyApp.java

# Inspect the runtime selected by PATH/JAVA_HOME when running:
java --version
~~~

`--release 17` restricts API/syntax/target to Java 17, but **does not automatically install the latest Java 17 security updates** on the host machine. The `javac` and `java` tools on `PATH` may also point to two different JDKs; verify both build and deployment environments.

## 10. Complete Java 17+ program with exact stdout

This file parses a set of **fixed version strings**, so the results do not depend on the latest JDK or installed distributor. Only the last line checks the runtime's feature level using `>= 17` when run as instructed.

Save the file as **`JavaVersionComponentsDemo.java`**:

~~~java
import java.util.List;

public class JavaVersionComponentsDemo {

    static String components(Runtime.Version version) {
        return version.feature() + "."
                + version.interim() + "."
                + version.update() + "."
                + version.patch();
    }

    public static void main(String[] args) {
        Runtime.Version featureOnly =
                Runtime.Version.parse("21");
        Runtime.Version updated =
                Runtime.Version.parse("21.0.2");
        Runtime.Version emergency =
                Runtime.Version.parse("21.0.2.1");

        System.out.println("featureOnly="
                + components(featureOnly));
        System.out.println("updated="
                + components(updated));
        System.out.println("emergency="
                + components(emergency));

        System.out.println("updateParts="
                + updated.version());
        System.out.println("omittedAreZero="
                + (featureOnly.interim() == 0
                        && featureOnly.update() == 0
                        && featureOnly.patch() == 0));

        Runtime.Version conceptualInterim =
                Runtime.Version.parse("21.2");
        System.out.println("interimExample="
                + components(conceptualInterim));
        System.out.println("updateNotInterim="
                + (updated.update() == 2
                        && updated.interim() == 0));

        Runtime.Version nextUpdate =
                Runtime.Version.parse("21.0.3");
        Runtime.Version nextFeature =
                Runtime.Version.parse("22");

        System.out.println("patchNewerThanUpdate="
                + (emergency.compareTo(updated) > 0));
        System.out.println("nextUpdateNewerThanPatch="
                + (nextUpdate.compareTo(emergency) > 0));
        System.out.println("nextFeatureNewer="
                + (nextFeature.compareTo(nextUpdate) > 0));

        String textA = "21.0.10";
        String textB = "21.0.9";

        System.out.println("lexicalSaysNewer="
                + (textA.compareTo(textB) > 0));
        System.out.println("numericSaysNewer="
                + (Runtime.Version.parse(textA).compareTo(
                        Runtime.Version.parse(textB)) > 0));

        Runtime.Version withOptional =
                Runtime.Version.parse("21.0.2+13-LTS");
        Runtime.Version withoutOptional =
                Runtime.Version.parse("21.0.2+13");

        System.out.println("build="
                + withOptional.build().orElse(-1));
        System.out.println("optional="
                + withOptional.optional().orElse(""));
        System.out.println("sameIgnoringOptional="
                + withOptional.equalsIgnoreOptional(
                        withoutOptional));
        System.out.println("compareIgnoringOptional="
                + (withOptional.compareToIgnoreOptional(
                        withoutOptional) == 0));

        Runtime.Version earlyAccess =
                Runtime.Version.parse("21-ea+3");
        System.out.println("preRelease="
                + earlyAccess.pre().orElse(""));
        System.out.println("preBuild="
                + earlyAccess.build().orElse(-1));

        boolean trailingZeroRejected = false;
        try {
            Runtime.Version.parse("21.0.2.0");
        } catch (IllegalArgumentException expected) {
            trailingZeroRejected = true;
        }
        System.out.println("trailingZeroRejected="
                + trailingZeroRejected);

        System.out.println("runtimeAtLeast17="
                + (Runtime.version().feature() >= 17));
    }
}
~~~

Compile and run commands on JDK 17 or newer:

~~~bash
javac --release 17 JavaVersionComponentsDemo.java
java JavaVersionComponentsDemo
~~~

**Exact stdout on JDK 17+ per the Runtime.Version contract:**

~~~text
featureOnly=21.0.0.0
updated=21.0.2.0
emergency=21.0.2.1
updateParts=[21, 0, 2]
omittedAreZero=true
interimExample=21.2.0.0
updateNotInterim=true
patchNewerThanUpdate=true
nextUpdateNewerThanPatch=true
nextFeatureNewer=true
lexicalSaysNewer=false
numericSaysNewer=true
build=13
optional=LTS
sameIgnoringOptional=true
compareIgnoringOptional=true
preRelease=ea
preBuild=3
trailingZeroRejected=true
runtimeAtLeast17=true
~~~

### Output explanation

1. The `components` helper **deliberately prints all four positions** for learning clarity, so `21` appears as `21.0.0.0` **in the demo output**. That is not a canonical version string to feed into `parse` or publish; standard version numbers still omit trailing `0`s.
2. `updated.version()` returns the list of numeric components **explicitly written** in the version number: `[21, 0, 2]`, without padding to four elements simply because four accessors exist.
3. `interimExample=21.2.0.0` shows how the accessors read `21.2`: INTERIM=2, UPDATE=0. This is a **syntactic example**, not an announcement of an actual release.
4. `emergency` is newer than `updated` numerically, and `21.0.3` is newer than `21.0.2.1`. `22` is a higher FEATURE than versions in the `21` line.
5. Comparing `"21.0.10"` with `"21.0.9"` via `String.compareTo` yields the wrong conclusion about version numbers; `Runtime.Version.compareTo` handles integer positions properly.
6. `+13` is read by `build()`; `LTS` is read by `optional()`; `equalsIgnoreOptional` and `compareToIgnoreOptional` treat two strings with the same version numbers and build as equivalent when ignoring optional metadata.
7. `21-ea+3` produces `preRelease=ea` and `preBuild=3`; the 3 here is **not** UPDATE.
8. The string `21.0.2.0` has an invalid trailing zero under the version-number rules, so `Runtime.Version.parse` throws `IllegalArgumentException`.
9. `runtimeAtLeast17=true` is guaranteed only **when meeting the requirement of running on JDK 17+**. On a real machine, `Runtime.version()` returns the version of the running JVM, not `21` from the sample string.

## 11. Common mistakes when reading version strings

| Misconception or bad practice | Why it is wrong | Correct approach |
| --- | --- | --- |
| "`21.0.2` has minor=2." | The third component is UPDATE, while INTERIM=0 | Read `feature/interim/update/patch` |
| "`INTERIM` is the next quarter." | There is no regular interim cycle in the six-month model | Understand INTERIM as a reserved counter for interim releases |
| "`UPDATE` is an unscheduled hotfix." | UPDATE is usually a scheduled compatible update; PATCH is for emergencies | Distinguish the purpose of each position |
| "`PATCH` existed in Java 10 but is no longer used." | JEP 322 still includes PATCH for emergency releases | Still parse/read `patch()` |
| "`21` must be written as `21.0.0.0`." | Canonical version numbers have no trailing zeros | Use `21` |
| "All `0`s can be stripped." | Removing middle `0`s shifts component positions | Keep `21.0.2`, do not turn it into `21.2` |
| "`+13` means update 13." | `+BUILD` is build metadata, outside `$VNUM` | Read `build()` separately |
| "`-ea` means interim release." | `PRE` is a pre-release label, not INTERIM | Read `pre()` separately |
| "`-LTS` guarantees support until a specific date." | Vendor metadata does not replace a support contract | Read the vendor's schedule and terms |
| "`major()/minor()/security()` are the standard names for modern Java." | Those names have been deprecated since Java 10 | Prefer `feature()/interim()/update()` |
| "Comparing two versions with `String.compareTo` is enough." | Character-by-character order does not compare numeric components | Use `Runtime.Version.compareTo` |
| "`parse` only accepts JDK versions that were actually released." | The parser checks syntax, not a release registry | Separate valid parsing from release verification |
| "A higher update is always newer across all FEATUREs." | Must compare FEATURE first | Compare full `Runtime.Version` objects |
| "A JDK with a newer FEATURE has all CVEs patched." | Patch status depends on full version/build/vendor | Check advisories and actually deployed builds |
| "`--release 17` turns the runtime into Java 17." | The compiler flag does not change the executing JVM | Check `java --version` and `Runtime.version()` separately |
| "Append `.0` at the end to normalize output and re-parse it." | Trailing zeros are non-canonical | Keep the original `toString()` or format solely for display |

### Do not parse `java.version` with raw string splitting when an API exists

~~~java
// Do not write a custom parser using arbitrary indexOf/split:
String versionText = System.getProperty("java.version");

// On JDK 10+, use directly:
Runtime.Version version = Runtime.version();
~~~

`System.getProperty("java.version")` remains useful for display/diagnostics, but if the goal is accurately obtaining the modern version components, `Runtime.version()` provides clearly named accessors. For **version strings from external sources** conforming to the JDK format, use `Runtime.Version.parse` and handle `IllegalArgumentException` if the input is invalid.

Do not apply this parser to an **arbitrary library version**: not every product or dependency follows the JDK `FEATURE.INTERIM.UPDATE.PATCH` format.

## 12. Implementation and testing checklist

### When inspecting the running JVM

1. Call `Runtime.version()` to obtain the object describing the actual runtime.
2. Read `feature()` to identify the Java line; do not use the legacy `major()` name in new code.
3. Read `interim()`, `update()`, and `patch()` when exact fix levels matter.
4. When needing to distinguish builds or pre-releases, read `build()`, `pre()`, and `optional()`.
5. Retain appropriate JDK vendor and release-date information for diagnostics, especially with multiple distributions.
6. Do not equate a version with guarantees about LTS support, binary compatibility, or security posture.
7. When enforcing a minimum supported version, compare all relevant components via `compareTo`, not string comparison.
8. Verify that the Java versions in containers, build machines, and production hosts match expectations.

### When parsing a string supplied by a user or partner

1. Verify whether it is a **JDK version string** under JEP 322.
2. Do not strip middle `0`s, and do not append trailing `0`s.
3. Call `Runtime.Version.parse(text)` inside invalid-input handling.
4. Distinguish `$VNUM` from `$PRE` / `$BUILD` / `$OPT`.
5. Do not conclude that a syntactically parseable version necessarily corresponds to an existing release.
6. Define a policy for handling pre-release and optional metadata during comparisons.
7. Do not turn metadata/vendor details into UPDATE/PATCH numbers.
8. Write test cases for `21.0.9`, `21.0.10`, and `21.0.2.1` to catch string-comparison bugs.

### Self-assessment exercises

**Q1.** What are FEATURE, INTERIM, UPDATE, and PATCH for `21.0.2`?

**Answer:** `21, 0, 2, 0`. PATCH is absent from the string, but the accessor returns `0`.

**Q2.** Is `21.2` the same as `21.0.2`?

**Answer:** No. `21.2` has INTERIM=2 and UPDATE=0; `21.0.2` has INTERIM=0 and UPDATE=2.

**Q3.** In the six-month JDK release model, what value does INTERIM normally have?

**Answer:** `0`. The slot is reserved for models with interim releases, not a counter for quarterly update releases.

**Q4.** What does `21.0.2.1` represent?

**Answer:** FEATURE 21, INTERIM 0, UPDATE 2, PATCH 1; PATCH is used for an emergency patch release.

**Q5.** Why not write `21.0.2.0` so there are always four numbers?

**Answer:** Standard version numbers forbid trailing `0` components. Its canonical form is `21.0.2`.

**Q6.** Does `21.0.2+13-LTS` have UPDATE=13?

**Answer:** No. UPDATE=2; build=13; `LTS` is optional metadata.

**Q7.** Does `21-ea+3` have PATCH or UPDATE equal to 3?

**Answer:** No. FEATURE=21, INTERIM/UPDATE/PATCH=0; `ea` is the pre-release identifier and `3` is the build number.

**Q8.** Why is `"21.0.10".compareTo("21.0.9")` inappropriate?

**Answer:** Because lexicographical character comparison does not compare integer components. Use `Runtime.Version.parse(...).compareTo(...)`.

**Q9.** Does `Runtime.Version.parse("21.2")` prove that JDK 21.2 was ever released?

**Answer:** No. `parse` only validates and parses the version format; it does not check release history.

**Q10.** Should new code from Java 10 onward call `major()` or `feature()`?

**Answer:** `feature()`, because `major()` is deprecated and its name does not reflect the time-based release model.

**Q11.** If `Runtime.version().feature()` returns `21`, is that enough to conclude the runtime has received security updates?

**Answer:** No. You also need UPDATE/PATCH, build, vendor, release notes, and the deployment's support schedule.

**Q12.** Does PATCH mean "every bug fix increments PATCH"?

**Answer:** No. UPDATE releases normally carry regular bug and security fixes; under the model, PATCH is for emergency patch releases addressing critical issues.

## 13. Authoritative references still in force

- [OpenJDK JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322): official design document from Java 10 defining FEATURE/INTERIM/UPDATE/PATCH, zero rules, pre-release/build/optional, and `Runtime.Version` API changes.
- [Oracle Java SE 26 — Runtime.Version](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html): modern specification for `feature()`, `interim()`, `update()`, `patch()`, `parse`, `version`, `compareTo`, `build`, `pre`, `optional`, and deprecated legacy methods.
- [Oracle Java SE 17 — Runtime.Version](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.Version.html): exact API contract matching the Java 17+ demo program's target.
- [Oracle Java SE 25 — JDK Installation Guide, Version-String Format](https://docs.oracle.com/en/java/javase/25/install/version-string-format.html): explains the feature release cadence, INTERIM=0, scheduled updates, emergency patches, and no-trailing-zero rule.
- [Oracle Java SE 17 — Version-String Format](https://docs.oracle.com/en/java/javase/17/install/version-string-format.html): four-component model applied on the Java 17 line.
- [Oracle Java SE 17 — Runtime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html#version()): API to retrieve the currently running JVM's version.
- [Oracle Java SE 17 — java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `--version` and `-version` options to inspect the JVM used at execution time.
- [Oracle Java SE 17 — javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): explains `--release` to compile against the API and target of a specified Java release.

**Conclusion:** in Java 10+ under JEP 322, **FEATURE** counts feature releases, **INTERIM** is reserved for interim releases (currently 0 in the six-month cadence), **UPDATE** counts compatible update releases, and **PATCH** counts emergency patches. Trailing `0`s are omitted while middle `0`s must be kept to position UPDATE/PATCH accurately. Use `Runtime.Version` instead of custom parsers or string comparisons, and distinguish the version number from `$PRE`, `$BUILD`, and `$OPT` when analyzing real JDKs.
