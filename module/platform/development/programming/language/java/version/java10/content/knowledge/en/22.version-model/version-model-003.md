# JDK Version String Structure: FEATURE, INTERIM, UPDATE, PATCH, and Metadata

> **Java 10 — Version Model.** Starting in Java 10, **JEP 322 — Time-Based Release Versioning** redefined the four main numeric components of Java SE/JDK versions as `FEATURE.INTERIM.UPDATE.PATCH` and kept a string format that can include **pre-release**, **build**, and **optional** information. This mechanism is still used on modern JDKs. This lesson teaches how to read, parse, compare, and validate versions with `Runtime.Version`, without using obsolete Java versioning conventions.

## 1. Learning outcomes

After this lesson, you can:

1. Distinguish the **version number** (`$VNUM`) from the **full version string** (`$VSTR`).
2. Explain the four components `FEATURE`, `INTERIM`, `UPDATE`, and `PATCH` under JEP 322, and understand the role of fifth and later numeric components if used by a distributor.
3. Read examples such as `21`, `21.0.2`, `21.0.2.1`, `21-ea+28`, `21.0.2+13-LTS`, and `21+-LTS` accurately.
4. Explain why middle `0` components can appear while **version numbers must not have a trailing `0` component**, and never use numbers with leading zeros.
5. Use `Runtime.Version.parse` to validate version strings, and `feature()`, `interim()`, `update()`, `patch()`, `pre()`, `build()`, `optional()`, and `version()` to read each part.
6. Compare properly with `compareTo`, `compareToIgnoreOptional`, and `equalsIgnoreOptional`, rather than comparing whole strings lexicographically.
7. Retrieve the **running** JRE version with `Runtime.version()`, distinguishing it from `javac`, build configuration, vendor info, release dates, and CLI banner text.
8. Design minimum-Java checks, early-access acceptance policies, and patch requirements without assuming a high FEATURE number alone guarantees safety.
9. Compile and run a complete Java program producing **29 deterministic lines of stdout** on JDK 17+.

## 2. Java 10 context: what changed and what stayed the same?

Java already had `Runtime.Version` and `Runtime.version()` starting in **Java 9**. **JEP 322** in Java 10 updated the version-number model to match the time-based release cycle, while introducing the new getters `feature()`, `interim()`, `update()`, and `patch()`.

Key points:

- **`FEATURE`** reflects a feature release cycle, not a "major compatibility version" in the old sense.
- **`INTERIM`** is reserved for an interim release class if the release model uses one. In the six-month release calendar described by JEP 322, this component is normally 0.
- **`UPDATE`** is for update releases fixing bugs, security issues, regressions, and discovered defects.
- **`PATCH`** is for emergency patches addressing critical issues.
- The **pre-release / build / optional** parts carry extra information about builds, early testing, or distributor-specific identification.

**You do not need to install JDK 10 to learn this content.** All examples using Java 17+ remain valid because the model and API continue to be maintained. Avoid using the legacy accessors `major()`, `minor()`, and `security()` in new code: they have been deprecated since Java 10; replace them with `feature()`, `interim()`, and `update()`.

### 2.1. The FEATURE number is not simply a count of features

`FEATURE=21` does not mean "exactly 21 new features." It is **the feature-release cycle counter**. The Java SE release line normally increments FEATURE on a six-month cadence. A version with a higher FEATURE may include API, language, or behavioral changes, but the number itself does not tell you all specific features.

Nor can you conclude that a JDK with the newest FEATURE automatically meets an enterprise's long-term support policy. Support/security policies depend on the distributor, actual updates, license, and patching schedule.

## 3. `$VNUM`: how is the version number structured?

According to JEP 322 and the `Runtime.Version` Javadoc, `$VNUM` is **one or more non-negative integers** separated by dots, where:
- The first component is a **positive** integer without a leading zero.
- Middle numeric components may be `0`.
- The last component of the version number **must not be 0**.
- Positive components have no leading zeros.
- The number of components may exceed four; the official meanings of **the first four components** are named by JEP 322.

Shape expression from Javadoc (this regex **illustrates the `$VNUM` part**, not a parser for the whole pre/build/optional string):

```regex
[1-9][0-9]*((\.0)*\.[1-9][0-9]*)*
```

Do not write a custom JDK parser based only on this regex when `Runtime.Version.parse` is already available. The regex primarily helps explain why **middle** `0`s are valid while **trailing** `0`s are rejected.

### 3.1. The four components with fixed meanings

| Component | Position in `$VNUM` | Interpretation under JEP 322 | Example |
| --- | ---: | --- | --- |
| `FEATURE` | 1 | Feature-release counter; incremented for each feature release | `21` in `21.0.2` |
| `INTERIM` | 2 | Counter for compatible interim releases if used by the model | `0` in `21.0.2` |
| `UPDATE` | 3 | Counter for update releases fixing bugs, security, and regressions | `2` in `21.0.2` |
| `PATCH` | 4 | Counter for emergency patch releases | `1` in `21.0.2.1` |
| Component 5+ | 5 onward | Reserved for additional needs of downstream implementors | `7` in `21.0.2.1.7` |

For `21.0.2+13`: **`FEATURE=21`, `INTERIM=0`, `UPDATE=2`, `PATCH=0`**. `+13` is the **build number**, not PATCH. Never treat the number after `+` as the fourth element of `$VNUM`.

For `21.0.2.1`: **`PATCH=1`**. Dots and plus signs carry different meanings.

### 3.2. Middle zero components and omitting trailing zeros

| `$VNUM` string | Valid? | Explanation |
| --- | --- | --- |
| `21` | Yes | FEATURE 21; the remaining getters return 0 |
| `21.0.2` | Yes | INTERIM 0 sits between FEATURE and UPDATE 2 |
| `21.0.2.1` | Yes | PATCH 1 |
| `21.0.2.1.7` | Yes | Extra component from a downstream distribution |
| `21.0` | No | Version number ends with a 0 component |
| `21.0.0` | No | Version number ends with 0 |
| `21.0.2.0` | No | Trailing PATCH equals 0; that part must be omitted |
| `021` | No | Positive component has a leading zero |
| `21.00.2` | No | Zero component must be written `0`, not `00` |
| `21..2` | No | Empty component between two dots |
| `0` | No | FEATURE cannot be 0 |

Read **version numbers** accurately: `21.0.2` and the conceptual `21.0.2.0` represent the same four numeric values once missing components are padded, yet **`21.0.2.0` is not a valid version string to pass to `parse`**. Never include trailing-zero strings in a list of accepted versions.

### 3.3. Why does `version()` return only the parts actually present in the string?

`Runtime.Version.parse("21").version()` returns the list `[21]`, not `[21, 0, 0, 0]`. Meanwhile:
- `feature() == 21`
- `interim() == 0`
- `update() == 0`
- `patch() == 0`

`version()` is **the list of numbers present in `$VNUM`**, and per the Javadoc it is an **unmodifiable List**. The `interim/update/patch` accessors return 0 if that part is absent. If a report needs four columns, use the four getters; if you need to preserve the published numeric structure, use `version()`.

Do not equate "missing elements in the list" with "an invalid parser version."

## 4. `$VSTR`: the full version string

A **version string** may contain:
- `$VNUM`: the version-number part.
- `$PRE`: **pre-release** info such as `ea` (*early access*).
- `$BUILD`: the promoted build number.
- `$OPT`: optional build/distributor info, such as `LTS`.

Valid forms are summarized in Javadoc:

```text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+-$OPT)?
```

In this notation:
- `$PRE`: alphanumeric string (`[a-zA-Z0-9]+`).
- `$BUILD`: non-negative integer **with no leading zeros** except `0` itself.
- `$OPT`: additional info consisting of letters, digits, hyphens, or dots as accepted by the Javadoc grammar.
- The `-` before `$PRE` **differs** from the `-` before `$OPT`, because position and `+` determine how parsing works.
- `$OPT` is optional; `$BUILD` may be absent in some forms.

### 4.1. Component breakdown table

| Illustrative string | `$VNUM` | `$PRE` | `$BUILD` | `$OPT` |
| --- | --- | --- | --- | --- |
| `21` | `21` | Absent | Absent | Absent |
| `21.0.2` | `21.0.2` | Absent | Absent | Absent |
| `21.0.2.1` | `21.0.2.1` | Absent | Absent | Absent |
| `21-ea` | `21` | `ea` | Absent | Absent |
| `21-ea+28` | `21` | `ea` | `28` | Absent |
| `21.0.2+13` | `21.0.2` | Absent | `13` | Absent |
| `21.0.2+13-LTS` | `21.0.2` | Absent | `13` | `LTS` |
| `21+-LTS` | `21` | Absent | Absent | `LTS` |

These strings are used as **parsing examples**. Acceptance by `parse` does not prove that an actual release exists with that exact build number, metadata, or distributor.

### 4.2. Distinguishing `21-ea` from `21+-ea`

Per the Javadoc:
- `21-ea`: `PRE=ea`, which is **pre-release** information.
- `21+-ea`: `OPT=ea`, which is **optional build information**.

Both contain `ea`, yet they **occupy different fields and behave differently when compared**. The `+` sign determines the syntactic region and must not be arbitrarily dropped or inserted when reconstructing version strings. This is also why you cannot split with `split("-")` and assume everything after a hyphen is a "pre-release label."

### 4.3. `LTS` is optional metadata, not a numeric component

`21.0.2+13-LTS` has `OPT=LTS`. Under JEP 322, implementors may prefix `OPT` with `LTS` to communicate that the release belongs to a line receiving long-term support from that distributor.

**Critical boundary:** the presence of `-LTS` **is not a Java SE contract guaranteeing the system has security patches, support entitlement, or a specific support duration**. Those must be verified with the distributor and organizational policy. Conversely, lacking an `-LTS` suffix is not enough by itself to conclude that the running JDK has no support from any vendor.

`$OPT` is version metadata, **not a PATCH or UPDATE number**. Do not check "newer" by comparing the character count of `LTS` or assuming a labeled version always outranks every unlabeled one.

## 5. Version strings and banners may look different

On a machine with a JDK installed, the following commands inspect actual information:

```bash
java --version
java -version
javac -version
```

- `java --version` / `java -version` report **the runtime invoked by that `java` command** along with runtime/VM description lines.
- `javac -version` reports **that `javac` compiler**.
- `Runtime.version()` reports the Java version **running inside the application's JVM**.
- `System.getProperty("java.version")` holds a runtime version representation configured by the JDK.
- `System.getProperty("java.version.date")` is the version date in ISO 8601 `YYYY-MM-DD` format, added by JEP 322.
- `System.getProperty("java.vendor.version")` may be set by the distributor; **do not assume it always has a value**.

**Never pass the entire banner from `java --version` directly into `Runtime.Version.parse`.** The banner often includes multiple lines, vendor names, VM names, and descriptive text. The parser API accepts a **version string**, not marketing info or installer filenames.

Similarly, a vendor's release package filename may include OS, architecture, JDK, or JRE labels. Do not assume a tar/zip/installer filename is an exact `$VSTR`.

### 5.1. Example of reading the runtime in a program

```java
Runtime.Version running = Runtime.version();
System.out.println("Running Java feature: " + running.feature());
System.out.println("Full runtime version: " + running);
System.out.println("Version date: "
        + System.getProperty("java.version.date"));
System.out.println("Vendor: " + System.getProperty("java.vendor"));
```

This is a **snippet inside a method**; actual values depend on the running JDK, so **no single fixed stdout can be given for every machine**. In the main lab, we only print a condition independent of the exact JDK 17+ feature number, while version structures are built from known constant strings.

### 5.2. Do not compare `java.version` with `Runtime.version().toString()` as a universal check

For example, on one JDK, `Runtime.version()` might contain build metadata while `System.getProperty("java.version")` shows a shorter version number. That does not mean the runtime has a different feature. Check **the contract of each property**.

If the goal is checking the feature version, use `Runtime.version().feature()`. If the goal is reporting a specific build, use `Runtime.version().toString()` along with vendor/date where appropriate. Do not concatenate `java.version` with `java.vendor.version` and assume the result is a valid `$VSTR`.

### 5.3. Running Java and compiling Java may differ

In a build environment, `java` and `javac` on `PATH` may point to different JDKs; build tools like Maven/Gradle may also use a **toolchain** different from the user's shell. To debug:
- Check both `java --version` and `javac -version`.
- Identify the JDK actually used by the build runner and runtime container.
- When bytecode must stay compatible with a Java feature level, use `javac --release N` in build config rather than setting only source level and assuming any runtime JVM can run it.
- Do not assume "we are running the new FEATURE JDK" merely because another JDK is installed somewhere on the machine.

## 6. `Runtime.Version` API: reading fields instead of slicing strings

`Runtime.Version` is the class representing versions with parsing, comparison, and field accessors. Although **the class has existed since Java 9**, the four accessors `feature/interim/update/patch` were added in Java 10 to reflect JEP 322 clearly.

| Method | Return type | Role |
| --- | --- | --- |
| `Runtime.Version.parse(String)` | `Runtime.Version` | Parse and validate a version string per the grammar |
| `Runtime.version()` | `Runtime.Version` | Obtain the current Java runtime version |
| `feature()` | `int` | FEATURE number |
| `interim()` | `int` | INTERIM number, or 0 if absent |
| `update()` | `int` | UPDATE number, or 0 if absent |
| `patch()` | `int` | PATCH number, or 0 if absent |
| `version()` | Unmodifiable `List<Integer>` | Numeric components actually present in `$VNUM` |
| `pre()` | `Optional<String>` | Pre-release ID, if present |
| `build()` | `Optional<Integer>` | Build number, if present |
| `optional()` | `Optional<String>` | Additional optional build info, if present |
| `compareTo(Version)` | `int` | Full precedence comparison |
| `compareToIgnoreOptional(Version)` | `int` | Comparison ignoring `$OPT` |
| `equals(Object)` | `boolean` | Full version equality |
| `equalsIgnoreOptional(Object)` | `boolean` | Equality ignoring `$OPT` |
| `toString()` | `String` | String representation of the version |

Example:

```java
var v = Runtime.Version.parse("21.0.2+13-LTS");

int feature = v.feature();          // 21
int interim = v.interim();          // 0
int update = v.update();            // 2
int patch = v.patch();              // 0
var build = v.build();              // Optional containing 13
var pre = v.pre();                  // Optional.empty()
var optional = v.optional();        // Optional containing "LTS"
var components = v.version();       // [21, 0, 2]
```

This code is an example **inside a method**. `build()` and `optional()` return `Optional` because that info **is not guaranteed to be present**. Never call `v.build().get()` unless you are sure a build exists.

### 6.1. How to write minimum-version checks

If an application requires a JVM with Java FEATURE at least 17:

```java
if (Runtime.version().feature() < 17) {
    throw new IllegalStateException(
            "This application requires Java 17 or newer");
}
```

This check inspects **the running feature level**, not update numbers or security patches. When an application uses APIs available only from a given FEATURE onward, ensure **both the actual runtime** and **compiler configuration** match. If a class is compiled with too-new bytecode and run on an older JVM, an error can occur before the check above even executes.

For minimum checks that include UPDATE, express the policy explicitly—for example, "within the same FEATURE, require at least UPDATE X"—rather than assembling strings for lexicographical comparison.

### 6.2. Do not choose deprecated getters in new code

Prior to JEP 322, `major()`/`minor()`/`security()` carried different historical meanings. They have been **deprecated since Java 10** while remaining for compatibility. Modern lessons should use:
- `feature()` instead of `major()`.
- `interim()` instead of `minor()`.
- `update()` instead of `security()`.
- `patch()` for emergency patches.

Do not treat `update()` as a generic "security score"; it is a **release counter**, while actual security posture depends on the vendor and patches.

## 7. Comparing versions: component numbers, not text

### 7.1. Why does lexicographical comparison fail?

`"21.0.10".compareTo("21.0.9")` as a string yields a result contrary to numeric rules because `'1'` in `10` is less than `'9'`. `Runtime.Version`, however, compares each component **as an integer**:

```java
Runtime.Version a = Runtime.Version.parse("21.0.10");
Runtime.Version b = Runtime.Version.parse("21.0.9");

System.out.println(a.compareTo(b) > 0); // true
```

The same applies when PATCH, PRE, BUILD, and OPT are present. Do not split strings on dots and compare integers manually, because `+...` and `-...` parts have distinct semantics.

### 7.2. Precedence order of `compareTo`

Javadoc specifies checking in order:

1. **Numeric components** in `$VNUM` by position and numeric value.
2. **Pre-release `$PRE`:** a version with PRE is considered **less than** the same version number without PRE.
3. **Build number `$BUILD`:** absent BUILD is considered less than present BUILD; if both exist, compare numerically.
4. **Optional information `$OPT`:** compared lexicographically; if earlier fields are equal, having OPT is considered greater than not having OPT.

Verified examples:

```java
var ea = Runtime.Version.parse("21-ea+28");
var ga = Runtime.Version.parse("21");
System.out.println(ea.compareTo(ga) < 0); // true

var patch = Runtime.Version.parse("21.0.2.1");
var update = Runtime.Version.parse("21.0.2");
System.out.println(patch.compareTo(update) > 0); // true

var withBuild = Runtime.Version.parse("21.0.2+13");
System.out.println(
        withBuild.compareTo(update) > 0); // true
```

**Warning:** the ordering defined by `Runtime.Version.compareTo` is an ordering for **Java version strings**, not all rules of SemVer 2.0.0. In particular, **BUILD and OPT affect comparisons** in this Java API. Do not take a generic SemVer library and assume it produces identical results everywhere.

### 7.3. `compareToIgnoreOptional` and `equalsIgnoreOptional`

When two versions differ only in `$OPT` information:

```java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13");

System.out.println(a.equals(b));                         // false
System.out.println(a.equalsIgnoreOptional(b));           // true
System.out.println(a.compareToIgnoreOptional(b) == 0);   // true
```

`equalsIgnoreOptional` ignores only **optional build information**, **not** `$PRE`, `$BUILD`, or `$VNUM`. If the application needs to distinguish actual builds, use `equals`/`compareTo`; if it only wants to ignore vendor labels, use the `IgnoreOptional` pair consistently.

Do not pass `compareToIgnoreOptional` as a `TreeSet` comparator while also checking "duplicates" with `equals` and expecting identical equality semantics. The comparator considers two versions differing only in `$OPT` equal even though `equals` does not; design collection semantics intentionally.

### 7.4. Early access cannot be filtered out by FEATURE alone

Both `21-ea+28` and `21` have `feature() == 21`. However, `pre()` in the first holds `"ea"`, while the second is empty.

If an application requires a **stable GA release**, checking `feature() >= 21` alone is insufficient. Add policy checks for `pre().isPresent()`, vendor choice, actual stable release status, and runtime environment. `pre().isEmpty()` states that **no pre-release marker is present** in the version, but does not replace product quality or support verification.

## 8. Which syntax is valid and what exceptions occur?

`Runtime.Version.parse(String)` validates the entire string against the JDK grammar. Javadoc specifies:

- **`IllegalArgumentException`** if the string cannot be interpreted as a valid version.
- **`NullPointerException`** if the input is `null`.
- **`NumberFormatException`** if a numeric component or build number cannot be represented as an `Integer`. This is a subtype of `IllegalArgumentException`.

Examples of intentionally invalid inputs:

| Input | Problem |
| --- | --- |
| `""` | Empty string |
| `021` | FEATURE has a leading zero |
| `21.0` | `$VNUM` has a trailing zero |
| `21.0.0` | `$VNUM` has trailing zeros |
| `21..2` | A middle component is empty |
| `21.0.2+03` | BUILD has a leading zero |
| `999999999999999999999999` | Numeric component exceeds `Integer` range |

One way to handle validation at a config boundary:

```java
static Runtime.Version parseVersionOrReject(String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException(
                "JDK version must not be blank");
    }
    try {
        return Runtime.Version.parse(value);
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
                "Unsupported JDK version string: " + value, ex);
    }
}
```

This is **an illustrative method inside a class**. Properly classifying invalid syntax is not the same as a version being lower than required. `"21.0.0"` is **syntactically invalid** input; do not silently rewrite it into `"21"` when users/CI expect strict string validation.

### 8.1. Limits of `parse`

A successful `Runtime.Version.parse("21.0.2+13-LTS")` call shows only that the string is **well-formed**, without proving that:
- Any distributor actually released that exact build.
- That build exists on the user's machine.
- That build is approved by the organization.
- That build receives the latest security patches or has a support contract.
- The string came from a trusted source.

You can even parse a **future** version or a version with no corresponding distribution, as long as the string is syntactically valid.

## 9. Data that must not be mistaken for a standard version string

### 9.1. `java.version.date` is a **date**, not `$VNUM`

`System.getProperty("java.version.date")` uses the ISO `YYYY-MM-DD` format. It indicates the release date to help identify when the release shipped; it does not replace `UPDATE`/`PATCH` numbers. If you need to parse the date, use `java.time.LocalDate.parse` on valid data, not `Runtime.Version.parse`.

A more recently released JDK is not necessarily the only one receiving security support, because LTS lines receive multiple updates. Do not compare two `java.version.date` strings from different FEATUREs and infer compatibility or support guarantees.

### 9.2. `java.vendor.version` belongs to the vendor's product

Distributors may define their own product version string, exposed through `java.vendor.version` if present. That property **is not necessarily a valid Java SE `$VSTR`**.

For instance, a vendor might use a year/month product number. `Runtime.Version.parse` is not required to parse vendor-specific formats. When managing inventory, store separately:
- `Runtime.version().toString()`.
- `java.vendor`.
- `java.vendor.version` if present.
- `java.version.date`.
- Platform/architecture and distribution source according to organizational inventory rules.

Do not merge everything into a single string and compare as text.

### 9.3. Compiler, class-file, and runtime versions are three concepts

`javac -version` can report the Java FEATURE used to compile. `Runtime.version()` reflects the running Java runtime. Meanwhile, the **class-file major version** (e.g., 61 for Java 17) uses a separate numbering scheme; it is not JDK `FEATURE=61`.

Do not pass class-file versions into `Runtime.Version.parse` to infer the JDK feature. When analyzing bytecode, use tools and classes suited for the class-file format.

## 10. Complete, runnable Java program

### 10.1. Preparation

Use **JDK 17+ actively supported/patched by a vendor**; practice on JDK 21 or 25 according to environment policy. Version numbers in the code such as `21` or `21.0.2+13-LTS` are **test fixtures** and do not have to match the installed JDK version.

```bash
java -version
javac -version
```

Create a file named **`VersionStringLab.java`** with the following content:

```java
public class VersionStringLab {
    static void reject(String value, String label) {
        try {
            Runtime.Version.parse(value);
            System.out.println(label + ": false");
        } catch (IllegalArgumentException ex) {
            System.out.println(label + ": true");
        }
    }

    public static void main(String[] args) {
        Runtime.Version full =
                Runtime.Version.parse("21.0.2+13-LTS");
        Runtime.Version plainBuild =
                Runtime.Version.parse("21.0.2+13");
        Runtime.Version bare =
                Runtime.Version.parse("21");
        Runtime.Version preview =
                Runtime.Version.parse("21-ea+28");
        Runtime.Version patched =
                Runtime.Version.parse("21.0.2.1");

        // Version number and the four JEP 322 accessors.
        System.out.println("version components: "
                + full.version());
        System.out.println("feature: " + full.feature());
        System.out.println("interim: " + full.interim());
        System.out.println("update: " + full.update());
        System.out.println("patch: " + full.patch());
        System.out.println("pre: "
                + full.pre().orElse("none"));
        System.out.println("build: "
                + full.build().orElse(-1));
        System.out.println("optional: "
                + full.optional().orElse("none"));

        // Absent components are not padded into the List.
        System.out.println("bare version components: "
                + bare.version());
        System.out.println("bare update accessor: "
                + bare.update());

        // Pre-release and comparison rules.
        System.out.println("EA identifier: "
                + preview.pre().orElse("none"));
        System.out.println("EA before GA: "
                + (preview.compareTo(bare) < 0));
        System.out.println("numeric 10 > 9: "
                + (Runtime.Version.parse("21.0.10")
                        .compareTo(
                                Runtime.Version.parse("21.0.9")) > 0));
        System.out.println("patch > update: "
                + (patched.compareTo(
                        Runtime.Version.parse("21.0.2")) > 0));
        System.out.println("build > no build: "
                + (plainBuild.compareTo(
                        Runtime.Version.parse("21.0.2")) > 0));

        // Different OPT can be intentionally ignored.
        System.out.println("optional affects equals: "
                + full.equals(plainBuild));
        System.out.println("ignore optional equals: "
                + full.equalsIgnoreOptional(plainBuild));
        System.out.println("ignore optional compare: "
                + (full.compareToIgnoreOptional(plainBuild) == 0));
        System.out.println("optional > none: "
                + (full.compareTo(plainBuild) > 0));

        // Only require JDK 17+ suitable for running the lab.
        System.out.println("runtime feature >= 17: "
                + (Runtime.version().feature() >= 17));

        // Invalid inputs must be rejected, not silently fixed.
        reject("21.0.0", "reject trailing zero");
        reject("021", "reject leading zero");
        reject("21..2", "reject missing component");
        reject("21.0.2+03", "reject leading zero build");
        reject("", "reject empty input");

        try {
            Runtime.Version.parse(null);
        } catch (NullPointerException ex) {
            System.out.println("null input: NullPointerException");
        }

        // Optional information can exist even without a build.
        Runtime.Version optionalOnly =
                Runtime.Version.parse("21+-LTS");
        System.out.println("optional without build: "
                + optionalOnly.optional().orElse("none"));
        System.out.println("build absent with optional: "
                + optionalOnly.build().isEmpty());

        // Fifth component reserved for downstream implementors.
        Runtime.Version extended =
                Runtime.Version.parse("21.0.2.1.7");
        System.out.println("extended numeric component count: "
                + extended.version().size());
    }
}
```

### 10.2. Compile and run

In the directory containing the file:

```bash
javac VersionStringLab.java
java VersionStringLab
```

### 10.3. Standard stdout (29 lines)

```text
version components: [21, 0, 2]
feature: 21
interim: 0
update: 2
patch: 0
pre: none
build: 13
optional: LTS
bare version components: [21]
bare update accessor: 0
EA identifier: ea
EA before GA: true
numeric 10 > 9: true
patch > update: true
build > no build: true
optional affects equals: false
ignore optional equals: true
ignore optional compare: true
optional > none: true
runtime feature >= 17: true
reject trailing zero: true
reject leading zero: true
reject missing component: true
reject leading zero build: true
reject empty input: true
null input: NullPointerException
optional without build: LTS
build absent with optional: true
extended numeric component count: 5
```

This output **does not print the running Java number**, aside from the JDK 17+ condition noted above. Therefore it does not change with vendor name, actual build, or runtime update date. Most of the output comes from `Runtime.Version.parse` processing fixed fixtures and has been verified with JShell on a modern JDK.

### 10.4. Explanation of key lines

**Lines 1–8:** `21.0.2+13-LTS` is parsed into `$VNUM=21.0.2`, FEATURE 21, INTERIM 0, UPDATE 2, PATCH 0. `pre()` is empty, `build()` holds 13, and `optional()` holds `LTS`.

**Lines 9–10:** `21` has numeric components `[21]`, yet `update()` still returns 0. This is why you must not read the third position via `version().get(2)` without checking size.

**Lines 11–12:** `21-ea+28` has `pre=ea` and sorts before `21`, which lacks a pre-release marker. Do not equate the two merely because `feature() == 21`.

**Lines 13–15:** `21.0.10` is **numerically** greater than `21.0.9`, `21.0.2.1` is greater than `21.0.2` by PATCH, and `21.0.2+13` is greater than `21.0.2` under `compareTo`'s BUILD rule.

**Lines 16–19:** Two strings with matching numbers and build but different `OPT` are not equal under `equals`; they are equal under `equalsIgnoreOptional` and compare equal under `compareToIgnoreOptional`. In a full comparison, having `OPT` sorts after lacking `OPT` when earlier fields are equal.

**Line 20:** The lab requires JDK 17+, so `Runtime.version().feature() >= 17` is `true`. This checks that a suitable feature is running, not that the build is free of vulnerabilities.

**Lines 21–25:** Inputs with trailing zeros, leading zeros, empty components, malformed BUILD, or empty strings are rejected by `parse` with `IllegalArgumentException`. `reject` prints `true` when it catches the invalid case.

**Line 26:** `null` input throws `NullPointerException`, caught separately; do not treat it as a valid version.

**Lines 27–28:** `21+-LTS` is a form with `OPT` and no `BUILD`. `build().isEmpty() == true` proves that optional metadata and build numbers are independent fields.

**Line 29:** `21.0.2.1.7` has five numeric parts; the first four correspond to `FEATURE/INTERIM/UPDATE/PATCH`, while the fifth is reserved for downstream consumers.

## 11. Practical application: checking minimum JDK version

### 11.1. When only a minimum Java feature is needed

An application using APIs added in Java FEATURE 21 can check:

```java
static void requireFeatureAtLeast(int minimum) {
    int running = Runtime.version().feature();
    if (running < minimum) {
        throw new IllegalStateException(
                "Required Java feature >= " + minimum
                + ", current feature: " + running);
    }
}
```

This is an **illustrative snippet** placed inside a class. The check only runs if the JVM can load the class; proper build/deployment configuration is still required. A class compiled to incompatible bytecode cannot be rescued by a check in `main` when an older JVM refuses to load the class.

### 11.2. Constraining updates within a FEATURE branch

If a project knows **a specific Java branch** requires at least update `21.0.2`, state explicitly "within FEATURE 21, must be at least 21.0.2" and define the policy for newer FEATUREs:

```java
static boolean meetsMinimum(Runtime.Version running) {
    Runtime.Version minimum =
            Runtime.Version.parse("21.0.2");
    return running.feature() > minimum.feature()
            || (running.feature() == minimum.feature()
                    && running.compareTo(minimum) >= 0);
}
```

**Note:** `compareTo` also considers PRE/BUILD/OPT. If a business rule cares only about FEATURE/UPDATE/PATCH and must **exclude EA builds**, check individual components, verify `pre().isEmpty()`, and validate against vendor release policies. Do not assume `compareTo >= 0` is always a sufficient security policy.

Updates on other branches follow **separate release/security schedules**. Do not infer that JDK FEATURE 25 always satisfies the minimum update policy of FEATURE 21 via a single numeric comparison.

### 11.3. Policy on pre-releases

If production forbids EA versions:

```java
Runtime.Version running = Runtime.version();
if (running.pre().isPresent()) {
    throw new IllegalStateException(
            "Pre-release Java runtime is not allowed");
}
```

This condition reads the **PRE marker**, not a substring scan for `"-ea"` on a bundle name. A vendor may include custom metadata; inspect `java.vendor` and distribution manifests as well if policy requires, rather than inferring everything from `OPT`.

### 11.4. Difference between API threshold and support SLA

Two constraints must be managed separately:
- **API/bytecode compatibility:** check FEATURE, toolchain, `--release`, and preview features if any.
- **Patch level and support:** check UPDATE/PATCH, date, distributor, and approved build lists.

`-LTS` is an implementor metadata marker and does not replace a support contract. A sound policy can use an allowlist of vendors plus approved versions/builds rather than "seeing `LTS` in the output means it is safe."

## 12. Designing parsers, comparators, and logging for JDK management tools

### 12.1. A processing pipeline should separate four steps

```text
Receive trusted version string / installation scan
             |
             v
Runtime.Version.parse(...)
             |
   +---------+----------+
   | parse fail         | parse success
   v                    v
Report syntax error  Read feature/interim/update/patch
                       |
                       v
                 Read pre/build/optional
                       |
                       v
                  Apply policy
             (min version, EA, vendor)
                       |
                       v
                  Report clearly
               requested / parsed /
               runtime / vendor / date
```

The parsed result should be stored as a `Runtime.Version` (or a domain structure if vendor/support info is also needed), **not merely stored as a string and split to grab the third token**. That preserves `PRE/BUILD/OPT` information.

### 12.2. Caution when sorting or using as map keys

`Runtime.Version` is a **value-based class**. Never use instances for synchronization via `synchronized(version)` or distinguish versions using object identity `==`. Use `equals` and `hashCode` for full equality.

If you build a `TreeSet` with `compareToIgnoreOptional`, two versions differing only in `OPT` become **the same element according to the comparator**, even though `equals` still reports false. That may be intentional if you want to deduplicate ignoring vendor labels, but it must be an explicit policy. Do not mix a comparator and an `equals` check with conflicting semantics without reason.

### 12.3. Protect inputs and do not invent data

When reading a JDK distribution's manifest, metadata may follow a custom format. Call `Runtime.Version.parse` only if the input **is truly a Java version string**. Do not pass the entire `java --version` output, a zip filename, or a `javac ...` command string and expect the parser to extract the version.

If parsing fails, return the input error and data source; do not "retry" by stripping arbitrary characters until parsing succeeds. Trimming strings like that can silently turn another product's input into a wrong Java version.

### 12.4. Sufficient logging without hard-coding the environment

You can log:
- `feature/interim/update/patch`.
- `pre/build/optional` if present.
- `java.vendor`, `java.vendor.version` if available.
- `java.version.date` to aid inventory tracking.
- Observation date and task runtime/container ID per the logging system.

Not all of these properties are formatted to be parsed as `Runtime.Version`. Do not log secrets from paths, environment variables, or credentials when collecting runtime metadata.

## 13. Common mistakes and how to fix them

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Treating `21.0.2+13` as FEATURE=21, UPDATE=2, PATCH=13 | The number after `+` is BUILD | Use `patch()` and `build()` separately |
| Treating `21.0.2.1` as build 1 | The component after the third dot is PATCH | Use `patch()` |
| Writing `21.0.0` to express feature 21 | `$VNUM` has no trailing zeros | Write `21` |
| Writing `021` or `21.0.2+03` | Leading zeros are invalid | Normalize inputs at the source; use standard syntax |
| Comparing `"21.0.10"` and `"21.0.9"` with `String.compareTo` | Wrong numeric ordering | `Runtime.Version.compareTo` |
| Treating `-ea` and `+-ea` as synonymous | One is PRE, the other is OPT | Parse via `Runtime.Version.parse` |
| Assuming build metadata does not affect `compareTo` | Java orders BUILD and OPT | Read the `compareTo` contract; do not blindly apply SemVer |
| Assuming `equalsIgnoreOptional` ignores BUILD | It ignores only OPT | Choose the comparison matching policy |
| Thinking `Runtime.Version` began in Java 10 | The class dates from Java 9 | Distinguish the base API from the new Java 10 getters |
| Continuing to use `major/minor/security` in new code | Deprecated names that fail to express the time-based model | Use `feature/interim/update` |
| Calling `version().get(2)` on `"21"` | The list has only 1 element | Use `update()` when 0 is needed if absent |
| Calling `build().get()` without checking | BUILD is `Optional` | Use `orElse` or `isPresent` |
| Treating `-LTS` as self-proving support | Distributor-supplied metadata | Check support schedule and vendor policy separately |
| Checking only `feature()` to exclude EA | EA and GA can share the same FEATURE | Check `pre()` and release policy |
| Passing the entire `java --version` banner to `parse` | The parser takes VSTR, not the banner | Extract version data from a contracted source |
| Strictly matching `java.version` against `Runtime.version().toString()` | One representation may omit BUILD/OPT | Compare the right field or use `Runtime.version()` |
| Assuming build JDK and runtime JDK must match | Different toolchains/paths may be used | Check `javac -version`, `java --version`, actual runtime |
| Assuming higher FEATURE is always newer on security | Branches, vendors, and update dates differ | Follow specific patch policies and release dates |
| Hard-coding `Runtime.version().feature() == 21` in labs | The reader's machine may run a different JDK | Use fixtures for output and check minimum version |

## 14. Practice exercises with answers

### Exercise 1 — Parse a string

```text
21.0.2+13-LTS
```

**Question:** FEATURE, INTERIM, UPDATE, PATCH, BUILD, OPT?

**Answer:** FEATURE=21, INTERIM=0, UPDATE=2, PATCH=0 (no PATCH component in the string), BUILD=13, OPT=LTS. No PRE.

### Exercise 2 — How does `21.0.2.1` differ from `21.0.2+1`?

**Answer:** `21.0.2.1` has **PATCH=1**, BUILD absent. `21.0.2+1` has **PATCH=0**, BUILD=1. Never swap `.` and `+`.

### Exercise 3 — Leading zero and trailing zero

Among `21`, `21.0.2`, `21.0`, and `021`, which are valid VNUMs?

**Answer:** `21` and `21.0.2`. `21.0` has a trailing zero; `021` has a leading zero.

### Exercise 4 — Numeric list and accessor

```java
Runtime.Version v = Runtime.Version.parse("21");
```

**Question:** What do `v.version()` and `v.update()` return?

**Answer:** `version()` returns `[21]`, and `update()` returns `0`. The API does not pad zeros into the List, whereas getters return zero when a component is absent.

### Exercise 5 — Pre-release and GA

Do `21-ea+28` and `21` have the same FEATURE? Which comes first under `compareTo`?

**Answer:** Both share FEATURE 21. `21-ea+28` has PRE=ea, so it comes before `21` under `Runtime.Version.compareTo`.

### Exercise 6 — Numeric comparison

`21.0.10` and `21.0.9`: use `String.compareTo` or `Runtime.Version.compareTo`?

**Answer:** Use `Runtime.Version.compareTo`; `21.0.10` is greater because 10 is numerically greater than 9.

### Exercise 7 — BUILD and OPT

```text
21.0.2+13-LTS
21.0.2+13
```

**Question:** Are the two versions equal under `equals` and `equalsIgnoreOptional`?

**Answer:** `equals` returns `false` because OPT differs. `equalsIgnoreOptional` returns `true`, matching `compareToIgnoreOptional() == 0`.

### Exercise 8 — Optional without build

Does `Runtime.Version.parse("21+-LTS")` have a BUILD?

**Answer:** No. `build().isEmpty()` is `true`, and `optional().orElse("none")` is `LTS`. Do not infer BUILD=0.

### Exercise 9 — Invalid input

Why is `Runtime.Version.parse("21.0.2+03")` rejected?

**Answer:** The BUILD number has a leading zero. A well-formed build number string must be `3`, not `03`.

### Exercise 10 — LTS and security

A JDK has a string ending in `-LTS`. Is that sufficient proof that all vulnerabilities are patched and the company will receive support until a specific date?

**Answer:** Not yet. OPT is distributor metadata. You must check the vendor, update/patch version, release schedule, security advisories, and support contract.

### Exercise 11 — Compiler vs. runtime

`javac -version` reports one FEATURE while `Runtime.version().feature()` in the application reports another. What could cause this?

**Answer:** Compiler and runtime are using different paths/toolchains, or the build/container selects a different JDK than the shell. Inspect both the compile-time JDK and the runtime JVM rather than guessing from a single command.

### Exercise 12 — Policy forbidding EA

Does a gate checking only `Runtime.version().feature() >= 21` block `21-ea+28`?

**Answer:** No, because the EA build also has FEATURE 21. Add a `pre().isEmpty()` check if PRE must be absent, and consult release/vendor policy when stability is required.

### Exercise 13 — Fifth component

How many elements does `Runtime.Version.parse("21.0.2.1.7").version()` have? Does `7` mean PATCH?

**Answer:** It has 5 elements. PATCH is the fourth component, equal to `1`; the fifth component is reserved for downstream implementors and is not named PATCH in JEP 322's four-part model.

### Exercise 14 — Date and version

`java.version.date` has the form `2025-10-21`; should you pass that date string to `Runtime.Version.parse`?

**Answer:** No. That is an ISO `YYYY-MM-DD` date, not a JDK VSTR. Use `LocalDate.parse` if date processing is needed, and do not treat the year as a JDK FEATURE.

### Exercise 15 — Comparison using IgnoreOptional comparator

If a `TreeSet` uses `Runtime.Version::compareToIgnoreOptional`, can it treat `21.0.2+13-LTS` and `21.0.2+13` as the same element?

**Answer:** Yes, because the comparator returns `0` even though `equals` returns false. Decide explicitly whether you want to ignore OPT labels when deduplicating; do not mix this comparator with `equals` assumptions.

## 15. Project adoption checklist

- [ ] Read JEP 322 and clearly distinguish `$VNUM` from `$VSTR`.
- [ ] Know that FEATURE/INTERIM/UPDATE/PATCH carry Java 10+ meanings and numbers in BUILD/OPT do not turn into PATCH.
- [ ] Never write trailing `0` components; never write leading zeros in numeric components or BUILD.
- [ ] Use `Runtime.Version.parse` instead of writing manual split/regex parsers for full VSTRs.
- [ ] Use `feature/interim/update/patch`; do not introduce deprecated accessors in new code.
- [ ] Read `pre/build/optional` via `Optional`, checking for presence.
- [ ] Understand that an EA build can share the same FEATURE as a GA release.
- [ ] Use `compareTo` to compare Java versions per the JDK contract.
- [ ] Use `compareToIgnoreOptional` **together with** `equalsIgnoreOptional` when intentionally excluding OPT.
- [ ] Do not assume SemVer build-metadata irrelevance applies to `Runtime.Version.compareTo`.
- [ ] Do not rely on an `LTS` suffix to draw conclusions about support/security.
- [ ] Call `Runtime.version()` to inspect the running runtime; do not pass the entire `java --version` banner as parser input.
- [ ] Distinguish runtime, compiler/toolchain, vendor version, version date, and class-file version.
- [ ] Use fixtures in unit tests; do not hard-code the exact current JDK runtime.
- [ ] Maintain separate policies for minimum feature, minimum update, EA/GA, vendor, and patches.
- [ ] Do not rely on identity or synchronization on the `Runtime.Version` value-based class.
- [ ] Run `VersionStringLab.java` on JDK 17+ and verify the **29 lines of stdout**.

## 16. Key takeaways

**Modern JDK version numbers are structured as `FEATURE.INTERIM.UPDATE.PATCH` (JEP 322 from Java 10); full strings may also carry `-PRE`, `+BUILD`, and `-OPT` under the `Runtime.Version` grammar.** Trailing `0` components are omitted, metadata after `+` is not PATCH, and comparisons must follow component order rather than character string order.

Use `Runtime.version()` when you need to inspect the running JVM and `Runtime.Version.parse` when validating version strings. Having `-LTS` or a higher FEATURE in a string does not by itself guarantee vendor patching or support policies. This Java 10 knowledge **continues to apply on modern JDKs**.

## 17. Official documentation

- [OpenJDK JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322): meaning of FEATURE, INTERIM, UPDATE, PATCH; grammar, build/optional, time-based policy, and system properties.
- [Oracle Java SE 25 API — Runtime.Version](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.Version.html): version number/string syntax, `parse`, accessors, `compareTo`, `compareToIgnoreOptional`, and exceptions.
- [Oracle Java SE 25 API — Runtime.version()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#version()): current Java runtime version.
- [Oracle JDK 25 Installation Guide — Version-String Format](https://docs.oracle.com/en/java/javase/25/install/version-string-format.html): version model since JDK 10, version-number examples, and trailing zeros.
- [Oracle Java SE 25 API — System.getProperties()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#getProperties()): `java.version`, `java.version.date`, `java.vendor`, and `java.vendor.version`.
- [OpenJDK JEP 223 — New Version-String Scheme](https://openjdk.org/jeps/223): origin of `Runtime.Version` in Java 9; background reference only, as modern code uses JEP 322 semantics.
