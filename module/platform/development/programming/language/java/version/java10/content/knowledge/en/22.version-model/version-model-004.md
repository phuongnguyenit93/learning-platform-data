# Pre-Release, Build Number, and Optional Information in the Java Version Model (Java 10+)

## 1. Lesson scope and key idea

Since **Java 10**, Java has used the release-cadence numbering model described in **JEP 322 — Time-Based Release Versioning**. A Java version has a **version-number part** and may include three optional components:

- **Pre-release — `PRE` (*pre-release identifier*)**: label for a release not yet officially released, e.g., `ea`.
- **Build number — `BUILD` (*build number*)**: sequence number of a promoted build, e.g., `19` after `+`.
- **Optional information — `OPT` (*optional build information*)**: additional description from the distributor/build, e.g., `LTS`.

Examples:

~~~text
10-ea+19
│  │  └── BUILD = 19
│  └───── PRE   = ea
└──────── VNUM  = 10

21.0.2+13-LTS
│      │  └──── OPT   = LTS
│      └─────── BUILD = 13
└────────────── VNUM  = 21.0.2

10+-LTS
│   └────────── OPT   = LTS
└────────────── VNUM  = 10
             No PRE, no BUILD
~~~

**Do not confuse them:** `-ea` attaches to **PRE**, `+19` attaches to **BUILD**, and `-LTS` after the build attaches to **OPT**. How parts are split depends on **position and the entire string's structure**, not merely looking for any `-`.

In current Java code, use **`Runtime.Version`** to read and compare these components accurately. The `Runtime.Version` class has existed since **Java 9**; Java 10 updated its semantics and added the accessors `feature()`, `interim()`, `update()`, and `patch()`. These APIs remain present in newer Java releases. Do not use the deprecated accessor names `major()`, `minor()`, or `security()` in new code.

## 2. Background: the version-number part and JEP 322

A version string consists of two layers of information:

1. **`VNUM`** — the version-number part, e.g., `10`, `10.0.2`, `21.0.2.1`.
2. **`PRE`**, **`BUILD`**, and **`OPT`** components, which may be present or absent depending on the release.

JEP 322 names the four main positions of the numeric part:

~~~text
$FEATURE.$INTERIM.$UPDATE.$PATCH
~~~

| Position | Current accessor | Meaning |
| --- | --- | --- |
| `FEATURE` | `feature()` | Feature release cycle number |
| `INTERIM` | `interim()` | Interim release number, if any |
| `UPDATE` | `update()` | Compatible update number, typically security/bug fixes |
| `PATCH` | `patch()` | Emergency patch number if released in that form |

Trailing components equal to `0` are **omitted when writing a version string**. Thus `21` is the standard form when the next three positions are 0; `21.0.2` includes an INTERIM of 0 to place UPDATE in the third position.

~~~java
Runtime.Version v = Runtime.Version.parse("21.0.2");

System.out.println(v.feature()); // 21
System.out.println(v.interim()); // 0
System.out.println(v.update());  // 2
System.out.println(v.patch());   // 0
~~~

This is an **illustrative snippet inside a method**. The accessors return `int`. If INTERIM/UPDATE/PATCH is not written, the corresponding accessor returns `0`.

**A middle 0 cannot be omitted.** For instance, `21.0.2` is not equivalent to `21.2`: in the former UPDATE is 2; in the latter INTERIM is 2.

**Trailing 0s must not be written redundantly.** Under the official syntax, `21.0.0` is invalid to pass to `Runtime.Version.parse` because the numeric part has unnecessary trailing 0s. Likewise, `021` is invalid due to a leading 0. `21.0.2` is valid because that 0 sits in the middle and is needed for the UPDATE position.

The numeric part distinguishes release and update cycles. **`PRE`, `BUILD`, and `OPT` sit outside these four numeric positions**, so `feature()` will never return an "EA label" or a build number.

## 3. Official syntax of a version string

Current Java SE describes **three forms** of version strings:

~~~text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+-$OPT)?
~~~

The `?` symbol in the notation indicates an **optional** component, not a literal `?` character in an actual version. `+` and `-` are literal delimiter characters.

Reading by example:

| String | VNUM | PRE | BUILD | OPT |
| --- | --- | --- | --- | --- |
| `10` | `10` | Absent | Absent | Absent |
| `10-ea` | `10` | `ea` | Absent | Absent |
| `10-ea+19` | `10` | `ea` | `19` | Absent |
| `10+19` | `10` | Absent | `19` | Absent |
| `10+19-LTS` | `10` | Absent | `19` | `LTS` |
| `10-ea-LTS` | `10` | `ea` | Absent | `LTS` |
| `10+-LTS` | `10` | Absent | Absent | `LTS` |
| `21.0.2+13-LTS` | `21.0.2` | Absent | `13` | `LTS` |

**The easiest trap to fall into:** the string `10+-LTS` **contains no build number** despite having a `+` sign. Here, `+-` represents **OPT when neither PRE nor BUILD is present**. The Javadoc itself gives the example `10+-ea`: the `ea` label there is **OPT**, not PRE.

Conversely:

~~~text
10-ea          → PRE=ea, OPT absent
10+-ea         → PRE absent, OPT=ea
10-ea+19       → PRE=ea, BUILD=19
10+19-ea       → BUILD=19, OPT=ea
~~~

Two strings with the exact same `ea` text still carry **different API semantics** due to position: `pre()` returns a value only when it is genuinely the pre-release component.

### Syntax of each component

Under the `Runtime.Version` contract:

- **`PRE`**: one or more **ASCII letters or digits**; pattern `[a-zA-Z0-9]+`. Examples: `ea`, `internal`, `rc1`, `2`. Dots and hyphens **do not appear inside a single PRE**.
- **`BUILD`**: a non-negative decimal integer, **`0` or a number without leading zeros**. Examples: `0`, `13`, `142`. `+013` is not a valid build form.
- **`OPT`**: additional info string that may contain letters, digits, dots, or hyphens within Javadoc constraints. Examples: `LTS` or distributor build identifiers.

For external data, let `Runtime.Version.parse` enforce syntax and **catch exceptions** instead of writing custom parsers with `split("-")` or `split("+")`. Ad-hoc regexes can mis-split `10+-LTS` and `10-ea-LTS`.

## 4. `PRE` — pre-release identifier

**`PRE`** distinguishes a version not yet considered a final release from one without a pre-release label, given the same version-number part.

Examples:

~~~text
21-ea
21-ea+35
21-internal+4
21-rc1+12
21
~~~

`ea` commonly stands for **early access**; `internal` commonly denotes internal builds. However, `Runtime.Version` rules govern only **character format and comparison order**; there is no mandatory standard table mapping every label to a real-world release state.

### Reading `PRE` via the API

~~~java
Runtime.Version candidate =
        Runtime.Version.parse("21-ea+35");

System.out.println(candidate.pre().orElse("<none>")); // ea
System.out.println(candidate.build().orElse(-1));      // 35

Runtime.Version stable = Runtime.Version.parse("21");
System.out.println(stable.pre().isEmpty()); // true
~~~

`pre()` returns **`Optional<String>`**:

- Label present: returns an `Optional` containing the string, such as `ea`.
- Label absent: returns `Optional.empty()`.
- Never call `pre().get()` without first checking presence.

### Comparing a pre-release with a non-PRE version

Under `compareTo`, given **the same version-number part**, a string **with PRE** is considered **less than** a string without PRE:

~~~java
var early = Runtime.Version.parse("21-ea+35");
var release = Runtime.Version.parse("21");

System.out.println(early.compareTo(release) < 0); // true
~~~

This **does not mean** you should install a version with a higher number while it is EA. For example, `22-ea` still has a larger numeric part than `21` and compares greater than `21` in version order. **A "stable releases only" policy is a separate rule**; when needed, check `pre().isEmpty()` in addition to the minimum version number.

### Ordering between two PREs

When the version-number parts are equal and both have PRE:

- If both PRE strings contain only digits, compare **numerically**, e.g., `2` is less than `10`.
- An all-digit PRE is considered **less than** a non-all-digit PRE.
- Otherwise, compare **lexicographically** (alphabetical/string order), without imposing arbitrary release-stage orderings like "alpha → beta → rc."

~~~java
var p2 = Runtime.Version.parse("21-2");
var p10 = Runtime.Version.parse("21-10");
var pea = Runtime.Version.parse("21-ea");

System.out.println(p2.compareTo(p10) < 0); // true
System.out.println(p2.compareTo(pea) < 0); // true
~~~

**Do not treat `rc`, `beta`, `ea`, and `alpha` as release milestones with a fixed business ordering.** `Runtime.Version.compareTo` follows the Javadoc order accurately, without verifying whether a vendor actually uses those labels in a specific workflow.

## 5. `BUILD` — build number after `+`

**`BUILD`** is the **promoted build number** of the version. It appears after `+` when a numeric value is present:

~~~text
21+1           → BUILD=1
21+35          → BUILD=35
21-ea+35       → PRE=ea, BUILD=35
21.0.2+13-LTS  → BUILD=13, OPT=LTS
21+0           → BUILD=0, BUILD is still present
~~~

A build number is not:

- The feature version number `feature()`.
- The patch/update number `update()` or `patch()`.
- A release date or the vendor's commit identifier.
- An automatic indicator of security safety or GA status.

JEP 322/Javadoc state that build numbers **increment with promoted builds** and **reset when the VNUM part increments**. However, each vendor's distribution process may follow its own conventions; **you cannot infer from a build number that the program has received all security fixes**.

### Reading BUILD safely

~~~java
var built = Runtime.Version.parse("21.0.2+13-LTS");

System.out.println(built.build().orElse(-1)); // 13
System.out.println(built.optional().orElse("<none>")); // LTS

var noBuild = Runtime.Version.parse("21-ea");

System.out.println(noBuild.build().isEmpty()); // true
~~~

`build()` returns **`Optional<Integer>`**. **Absent BUILD** and **BUILD equal to `0`** are two distinct states:

~~~java
var absent = Runtime.Version.parse("21");
var zero = Runtime.Version.parse("21+0");

System.out.println(absent.build().isEmpty()); // true
System.out.println(zero.build().orElse(-1));  // 0
~~~

Do not write `build().orElse(0)` and assume "0 means no build" if the application needs to distinguish those two cases.

### BUILD in comparison ordering

When VNUM and PRE are identical:

- A version **without BUILD** compares **less than** a version with BUILD.
- Two present BUILDs are compared **as integers**.

~~~java
System.out.println(
        Runtime.Version.parse("21")
                .compareTo(Runtime.Version.parse("21+1")) < 0);
// true

System.out.println(
        Runtime.Version.parse("21+12")
                .compareTo(Runtime.Version.parse("21+13")) < 0);
// true
~~~

**Note on difference from Semantic Versioning (SemVer 2.0):** SemVer treats `+...` as build metadata that **does not affect precedence**, whereas Java's `Runtime.Version` model **does consider BUILD** in comparisons. Do not use SemVer rules from npm/Maven/other tools to explain `Runtime.Version.compareTo` results.

## 6. `OPT` — optional additional information

**`OPT`** is **optional identifying build information**. A runtime producer may use it to attach build-identifying info such as an `LTS` marker or internal build details.

Illustrative examples:

~~~text
21.0.2+13-LTS      → OPT=LTS
21.0.2+13-vendor   → OPT=vendor
21-ea-internal     → PRE=ea, OPT=internal, BUILD absent
21+-LTS            → OPT=LTS, both PRE and BUILD absent
~~~

**`OPT` is not PRE.** In `21+13-LTS`, `LTS` is optional additional info; it does not mean the release is a pre-release.

### How to read OPT

~~~java
var version = Runtime.Version.parse("21.0.2+13-LTS");

System.out.println(version.pre().isEmpty());      // true
System.out.println(version.build().orElse(-1));    // 13
System.out.println(version.optional().orElse("?")); // LTS
~~~

`optional()` returns **`Optional<String>`**. When OPT is absent, it returns `Optional.empty()`. The OPT string is not necessarily a status code fully standardized by Java: the API preserves **identifying information**, while specific policies depend on the producer.

### Meaning of the `LTS` label

In JEP 322, an implementor may prefix OPT with `LTS` to mark a release belonging to a line for which the implementor **provides long-term support**. For example, `11.0.2+13-LTS` is a syntax example used in the JEP.

However:

- `Runtime.Version.parse("21+13-LTS")` **only parses a string**; it does not verify that any real support contract exists.
- The `LTS` label **does not guarantee** that the build has the latest patches, has automatic updates, has a specific support duration, or is permitted under a particular license.
- To know the support lifecycle, security patch level, license, and update schedule, you must check **the JDK vendor** and corresponding release documentation.
- Do not infer that every runtime with the same feature number shares the same support policy.

### OPT can exist without a build

~~~java
var v = Runtime.Version.parse("21+-LTS");

System.out.println(v.pre().isEmpty()); // true
System.out.println(v.build().isEmpty()); // true
System.out.println(v.optional().orElse("<none>")); // LTS
~~~

This syntax is recognized by the Javadoc, is **not an error**, and **has no hidden build number**. The `+` in the `+-OPT` form is simply part of the delimiter syntax separating OPT.

## 7. When are PRE, BUILD, and OPT absent?

The getters return `Optional` rather than ambiguous default values:

| Version | `pre()` | `build()` | `optional()` |
| --- | --- | --- | --- |
| `10` | Empty | Empty | Empty |
| `10-ea` | `ea` | Empty | Empty |
| `10-ea+19` | `ea` | `19` | Empty |
| `10+19-LTS` | Empty | `19` | `LTS` |
| `10-ea-LTS` | `ea` | Empty | `LTS` |
| `10+-LTS` | Empty | Empty | `LTS` |
| `10+0` | Empty | `0` | Empty |

`Optional.empty()` means **the component did not appear** in the string. It does not mean Java parsed a specific default value:

- PRE absent: no pre-release label on the version string.
- BUILD absent: the string provides no build number.
- OPT absent: the string contains no additional identifying info.

**Avoid introducing `null` in presentation code when `Optional` can be used cleanly.** Example:

~~~java
var v = Runtime.Version.parse("21-ea+35");

String stage = v.pre().orElse("release");
String buildText = v.build()
        .map(Object::toString)
        .orElse("not specified");
String opt = v.optional().orElse("none");
~~~

This is an **illustrative code snippet inside a method**. In particular, `pre().isEmpty()` should not be interpreted as distributor verification of a commercial release; it states only that the string has no PRE.

## 8. How `Runtime.Version` compares components

The `Runtime.Version.compareTo` Javadoc specifies comparing in precedence order **from left to right**:

1. **VNUM numeric part**, component by component.
2. **PRE**, if the numeric parts are equal.
3. **BUILD**, if PREs are also equal.
4. **OPT**, if all three preceding groups are equal.

### Step 1: numeric part first

~~~text
21.0.1+99    <   21.0.2
21.0.2       <   22-ea
~~~

These examples only illustrate **version-number ordering**. Build 99 of `21.0.1` cannot make it greater than `21.0.2` under Java's algorithm, because VNUM is compared first.

### Step 2: PRE

For the same VNUM, having PRE < lacking PRE. Between two PREs, comparison follows the numeric/lexicographic rules in section 4.

~~~text
21-ea+99     <   21
21-2         <   21-10
21-2         <   21-ea
~~~

### Step 3: BUILD

For the same VNUM and PRE, lacking BUILD < having BUILD; two numeric BUILDs are compared numerically:

~~~text
21           <   21+1
21+12        <   21+13
21-ea+2      <   21-ea+10
~~~

### Step 4: OPT

This is what causes two versions with **the same VNUM, PRE, and BUILD** to still differ under `compareTo`:

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-vendor");

System.out.println(a.equals(b)); // false
System.out.println(a.compareTo(b) != 0); // true
~~~

OPT is compared **lexicographically**, and when only one side has OPT, the side **with OPT** is considered greater than the one without.

**Do not use this ordering as a quality or security ranking of JDK producers.** Java defines how to compare version strings, not a leaderboard of vendors or operational stability.

### Use the matching comparison and equality methods

- `compareTo(other)` pairs with `equals(other)`: considers OPT.
- `compareToIgnoreOptional(other)` pairs with `equalsIgnoreOptional(other)`: **ignores OPT**.

If you use a comparison method in a `TreeSet`/`TreeMap` to determine duplicates and ordering, be clear about your application's definition of equality. `equalsIgnoreOptional` does not alter the object's default `equals`/`hashCode`.

## 9. `compareToIgnoreOptional` and `equalsIgnoreOptional`

These two methods are especially useful when an application wants to compare Java versions **excluding the optional build-identifying string**.

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-vendor");

System.out.println(a.equalsIgnoreOptional(b)); // true
System.out.println(a.equals(b));               // false

System.out.println(a.compareToIgnoreOptional(b)); // 0
System.out.println(a.compareTo(b) != 0);           // true
~~~

**Only OPT is ignored**, not everything after `+`. For example:

~~~java
var build12 = Runtime.Version.parse("21+12-LTS");
var build13 = Runtime.Version.parse("21+13-vendor");

System.out.println(
        build12.compareToIgnoreOptional(build13) < 0);
// true: BUILD=12 is less than BUILD=13.
~~~

When **the distributor does not matter but build numbers still need comparing**, using the `IgnoreOptional` pair matches its name. If business logic **does not care about BUILD either**, compare the exact required components yourself; `compareToIgnoreOptional` **still compares BUILD**.

### Avoid using `==`

`Runtime.Version` is a **value-based class**. Never use identity/reference equality `==` or synchronize on the object itself. Check value equality using `equals` or `equalsIgnoreOptional` as appropriate.

## 10. Complete Java program: extracting components, comparing, handling errors

The program below does not depend on the version installed on the machine because it **parses fixed example strings**. Save it as **`VersionPartsDemo.java`**:

~~~java
public class VersionPartsDemo {

    private static void show(String text) {
        Runtime.Version v = Runtime.Version.parse(text);

        System.out.println(text
                + " => num=" + v.version()
                + ",pre=" + v.pre().orElse("<none>")
                + ",build=" + v.build()
                        .map(Object::toString).orElse("<none>")
                + ",optional=" + v.optional().orElse("<none>"));
    }

    private static void bad(String label, String text) {
        try {
            Runtime.Version.parse(text);
            System.out.println(label + "=unexpected");
        } catch (IllegalArgumentException ex) {
            System.out.println(label + "=rejected");
        }
    }

    public static void main(String[] args) {
        show("10-ea");
        show("10-ea+19");
        show("10+19-LTS");
        show("10-ea-LTS");
        show("10+-LTS");
        show("10.0.2+13-LTS");
        show("10+0");

        Runtime.Version v =
                Runtime.Version.parse("21.0.2.1-ea+13-vendor");

        System.out.println("feature=" + v.feature());
        System.out.println("interim=" + v.interim());
        System.out.println("update=" + v.update());
        System.out.println("patch=" + v.patch());
        System.out.println("pre=" + v.pre().orElse("none"));
        System.out.println("build=" + v.build().orElse(-1));
        System.out.println("optional=" + v.optional().orElse("none"));

        System.out.println("eaBeforeGA="
                + (Runtime.Version.parse("21-ea+30")
                .compareTo(Runtime.Version.parse("21+1")) < 0));

        System.out.println("releaseBeforeBuilt="
                + (Runtime.Version.parse("21")
                .compareTo(Runtime.Version.parse("21+1")) < 0));

        System.out.println("build12Before13="
                + (Runtime.Version.parse("21+12")
                .compareTo(Runtime.Version.parse("21+13")) < 0));

        Runtime.Version a =
                Runtime.Version.parse("21.0.2+13-LTS");
        Runtime.Version b =
                Runtime.Version.parse("21.0.2+13-vendor");

        System.out.println("sameIgnoreOptional="
                + a.equalsIgnoreOptional(b));
        System.out.println("sameStrict=" + a.equals(b));
        System.out.println("compareIgnoreOptional="
                + a.compareToIgnoreOptional(b));
        System.out.println("compareStrictNonzero="
                + (a.compareTo(b) != 0));

        System.out.println("numericPreLess="
                + (Runtime.Version.parse("21-2")
                .compareTo(Runtime.Version.parse("21-10")) < 0));
        System.out.println("numericBeforeAlpha="
                + (Runtime.Version.parse("21-2")
                .compareTo(Runtime.Version.parse("21-ea")) < 0));

        System.out.println("runtimeFeaturePositive="
                + (Runtime.version().feature() > 0));

        bad("trailingZero", "21.0.0");
        bad("leadingZero", "021");
        bad("emptyBuild", "21+");

        try {
            Runtime.Version.parse(null);
        } catch (NullPointerException ex) {
            System.out.println("nullVersion=NPE");
        }
    }
}
~~~

Compile and run with **JDK 17+**. The modern APIs in the example are compatible with **Java 10+**:

~~~bash
javac VersionPartsDemo.java
java VersionPartsDemo
~~~

**`stdout` verified with JDK 24:**

~~~text
10-ea => num=[10],pre=ea,build=<none>,optional=<none>
10-ea+19 => num=[10],pre=ea,build=19,optional=<none>
10+19-LTS => num=[10],pre=<none>,build=19,optional=LTS
10-ea-LTS => num=[10],pre=ea,build=<none>,optional=LTS
10+-LTS => num=[10],pre=<none>,build=<none>,optional=LTS
10.0.2+13-LTS => num=[10, 0, 2],pre=<none>,build=13,optional=LTS
10+0 => num=[10],pre=<none>,build=0,optional=<none>
feature=21
interim=0
update=2
patch=1
pre=ea
build=13
optional=vendor
eaBeforeGA=true
releaseBeforeBuilt=true
build12Before13=true
sameIgnoreOptional=true
sameStrict=false
compareIgnoreOptional=0
compareStrictNonzero=true
numericPreLess=true
numericBeforeAlpha=true
runtimeFeaturePositive=true
trailingZero=rejected
leadingZero=rejected
emptyBuild=rejected
nullVersion=NPE
~~~

**Explanation of key results:**

1. The first seven lines break down **all grammatical cases**: PRE only, PRE+BUILD, BUILD+OPT, PRE+OPT, OPT only, update release with BUILD+OPT, and BUILD=0.
2. For `21.0.2.1-ea+13-vendor`, the four numeric components are `21/0/2/1`, PRE is `ea`, BUILD is `13`, and OPT is `vendor`.
3. `eaBeforeGA=true`: within feature 21, a version with PRE is less than one without PRE.
4. `releaseBeforeBuilt=true`: when all prior parts match, missing BUILD is less than present BUILD under `Runtime.Version` rules.
5. `sameIgnoreOptional=true` and `compareIgnoreOptional=0`: two strings differing only in OPT are considered equivalent when ignoring OPT.
6. `sameStrict=false` and `compareStrictNonzero=true`: default rules still distinguish OPT.
7. `numericPreLess=true` and `numericBeforeAlpha=true`: all-numeric PRE has its own comparison rules.
8. `runtimeFeaturePositive=true`: checks the real runtime without **hard-coding** the host machine's Java number.
9. `trailingZero=rejected`, `leadingZero=rejected`, `emptyBuild=rejected`: syntactically invalid sample strings are rejected.
10. `nullVersion=NPE`: passing `null` to `parse` is rejected with `NullPointerException`.

**The test uses fixed string values** so it does not depend on a specific runtime version. The single line reading the live runtime checks a basic property without printing the feature number, preventing machine-dependent output.

## 11. Currently running runtime and strings reported by tools

To read the version of the **running JVM**, there is no need to parse terminal screen output manually:

~~~java
Runtime.Version running = Runtime.version();

int feature = running.feature();
int update = running.update();

String prerelease = running.pre().orElse("<none>");
String build = running.build()
        .map(Object::toString)
        .orElse("<not supplied>");
String extra = running.optional().orElse("<none>");
~~~

This is an **illustrative snippet inside a method**. `Runtime.version()` obtains the `Runtime.Version` of the real environment, unlike `Runtime.Version.parse("21+13")`—the `parse` method merely **reads an example string**, without finding or installing any corresponding JVM.

### Ways to check during operations

In the terminal:

~~~bash
java --version
java --full-version
~~~

In Java:

~~~java
System.out.println(Runtime.version());
System.out.println(System.getProperty("java.version"));
System.out.println(System.getProperty("java.runtime.version"));
System.out.println(System.getProperty("java.vendor"));
~~~

Output depends on **the specific JDK/JRE distribution**, so you should not put a rigid stdout snippet in documentation and assume it holds in every environment.

- `java --version` displays the identification line and runtime details depending on the implementor.
- `java --full-version` provides full version info according to the launcher.
- `java.version` is the version property of the Java runtime.
- `java.runtime.version` usually provides a fuller runtime build version.
- `java.vendor` is the vendor name; it is **not OPT**.

**Do not parse the whole `java --version` line with `Runtime.Version.parse`.** That line can include runtime name, release date, LTS tag, VM info, and vendor. `parse` takes **one valid version string**, not the launcher's entire banner message.

When Java code needs to know the running Java feature, **`Runtime.version().feature()` is direct and clear**, avoiding manual dot-splitting and `int` parsing.

## 12. `java.version`, `java.runtime.version`, and vendor info

The same JDK installation may expose:

- **Platform version number** to identify the Java feature/update.
- **Runtime version string** carrying build details.
- **Optional info** inside the build version.
- **Vendor-specific product version**, if provided.

JEP 322 added the `java.vendor.version` property so implementors can publish a **vendor-specific product version**; it is not synonymous with `Runtime.Version.optional()`.

~~~java
String vendor = System.getProperty("java.vendor");
String vendorVersion = System.getProperty("java.vendor.version");

String runtimeVersion =
        System.getProperty("java.runtime.version");
~~~

`vendorVersion` may be unset; do not assume it always has a value. When printing logs or gathering incident support data, recording **vendor, runtime version, and feature/update** together can be more useful than recording only an optional label.

**Distinguish the three fields:**

| Field | Question it answers |
| --- | --- |
| `Runtime.version().build()` | What is the build number, if the version string includes BUILD? |
| `Runtime.version().optional()` | Is any additional info string attached in the version string? |
| `System.getProperty("java.vendor.version")` | Does the vendor declare a separate product version outside the Runtime.Version string? |

Do not equate runtime names with Java feature codes. Two vendors can share the same feature/update while differing in build numbers, OPT tagging, support policies, and maintenance schedules.

### `LTS` and support policies

If `optional().orElse("")` starts with `LTS`, you can read it as **the implementor included that label in metadata**. However, this is not an independent certificate guaranteeing support validity. Use the specific vendor's information and release docs when making update, security, or compliance decisions.

Do not conclude "no `OPT=LTS` means this Java build receives no long-term support from anyone," because metadata and distribution policies vary.

## 13. Checking Java version requirements pragmatically

### Checking an API requiring a minimum Java feature

If a feature is available starting in Java 17, you can check:

~~~java
boolean hasRequiredFeature =
        Runtime.version().feature() >= 17;
~~~

However, a version check **does not replace** compiling with the right `--release` or checking runtime dependencies. A library may require a specific API introduced in another update or restricted by modules, vendor, or execution environment.

In a build pipeline, specify the target explicitly:

~~~bash
javac --release 17 MyProgram.java
~~~

`--release` limits target language and APIs to the release supported by the compiler; it helps avoid accidentally compiling a program meant for Java 17 using APIs available only in newer releases. The snippet assumes `MyProgram.java` exists. That is compile-time compatibility control, not a mechanism for picking the running JDK runtime.

### Checking whether a runtime is pre-release

~~~java
Runtime.Version running = Runtime.version();

boolean hasPreReleaseLabel = running.pre().isPresent();
~~~

When application policy forbids running on pre-release builds, `pre().isEmpty()` can serve as part of the check. **Do not conclude that the absence of a PRE label alone proves the runtime is security-certified by the vendor**, as other operational support conditions exist.

### Comparing against a specific threshold

~~~java
var minimum = Runtime.Version.parse("21.0.2");
var current = Runtime.version();

boolean notOlderThanMinimum =
        current.compareToIgnoreOptional(minimum) >= 0;
~~~

This call compares numeric parts, PRE, and BUILD per Java rules **while ignoring OPT**. Be careful, however:

- If the threshold has a build number, a release with the same VNUM **without a build** may compare as smaller.
- A `22-ea` build has a larger VNUM than `21`; if EA is disallowed, check **`current.pre().isEmpty()`** separately.
- `compareToIgnoreOptional` still inspects build; if the goal is solely feature/update, compare the exact numeric fields needed.
- Security patch level **cannot be fully verified** simply by comparing version strings, especially when vendors backport patches.

**Good rule:** separate the two questions "does the runtime have the expected API version?" and "is the running distribution properly maintained and patched?"—they do not have the same answer.

## 14. Invalid strings and `parse` exceptions

`Runtime.Version.parse(String)` enforces strict syntax. It does **not** accept every string that looks like a version number.

Examples:

| Input | Result |
| --- | --- |
| `"21"` | Valid |
| `"21.0.2"` | Valid |
| `"21-ea+35"` | Valid |
| `"21+0"` | Valid; BUILD=0 |
| `"21+-LTS"` | Valid; OPT only |
| `"21.0.0"` | Invalid: trailing zero elements |
| `"021"` | Invalid: leading zero |
| `"21+"` | Invalid: missing build/OPT |
| `"21.0.2+013"` | Invalid: build number has leading zero |
| `null` | `NullPointerException` |

Exceptions per Javadoc:

- **`IllegalArgumentException`**: the string cannot be interpreted as a valid version string.
- **`NullPointerException`**: argument `s` is null.
- **`NumberFormatException`**: a numeric version component or BUILD exceeds the range of an `Integer`. Note that `NumberFormatException` is a **subclass of `IllegalArgumentException`**.

Input handling example:

~~~java
String userInput = "21.0.2+13-LTS";

try {
    Runtime.Version parsed = Runtime.Version.parse(userInput);
    System.out.println(parsed.feature());
} catch (NumberFormatException ex) {
    System.err.println("Version component exceeds int range");
} catch (IllegalArgumentException ex) {
    System.err.println("Invalid Java version string");
}
~~~

This is an **illustrative snippet inside a method**. If you want to classify `null` separately, check for `null` or catch `NullPointerException`. Do not rely on **exception message text** as a stable API.

### Valid parsing does not mean the version actually exists

~~~java
Runtime.Version fictional =
        Runtime.Version.parse("987-ea+12");
~~~

A syntactically valid string parses into an object. That **does not verify that JDK version 987 has been released**, signed by a vendor, or has trusted downloads. `parse` is a parser and comparison utility, **not a query against a Java release repository**.

Nor should you use this parser for Maven/Gradle versions, container image tags, or Semantic Versioning outside Java's model, even if strings look similar.

## 15. Common mistakes

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "`-ea` is always OPT." | In `21-ea`, it is PRE. | Check position across the full string; differs from `21+-ea`. |
| "Every `+` is always followed by BUILD." | `21+-LTS` has OPT but no BUILD. | Account for the `+-$OPT` syntax form. |
| "`+13-LTS` has BUILD equal to `13-LTS`." | BUILD is only the integer `13`. | `LTS` sits in OPT. |
| "BUILD is like UPDATE or PATCH." | BUILD sits outside VNUM, not in numeric position 3/4. | Use `build()`, `update()`, `patch()` separately. |
| "`+0` means no BUILD." | BUILD=0 is still present. | Distinguish `Optional.of(0)` from `Optional.empty()`. |
| "`+` metadata is ignored in sorting like SemVer." | Java `Runtime.Version` **compares BUILD**. | Follow Java rules rather than inferring from SemVer. |
| "`compareToIgnoreOptional` ignores everything after `+`." | It ignores only OPT, **not BUILD**. | Pick the comparator matching your goal. |
| "Two versions with the same feature are identical." | UPDATE/PATCH/BUILD/PRE/OPT can differ. | Choose fields to compare per specific policy. |
| "`LTS` guarantees the latest release with security patches." | OPT is optional info set by the producer. | Verify support lifecycle with the vendor. |
| "`Runtime.Version.parse` queries the installed release." | It only interprets the input String. | Use `Runtime.version()` for the current JVM. |
| "`Runtime.version()` is the compiler version." | It is the running runtime version. | Check build tools and `--release` target separately. |
| "Splitting on `-` is enough." | There are PRE, OPT, and `+-OPT` forms. | Use `Runtime.Version.parse`. |
| "`major()`/`minor()`/`security()` are the modern approach." | Those accessors have been deprecated since Java 10. | Use `feature()`, `interim()`, `update()`, `patch()`. |
| "Any `21.0.0` is a standard Java string." | VNUM has no trailing zeros. | Use `21` or the corresponding valid form. |
| "A `Version` can be used as a monitor with `synchronized`." | `Runtime.Version` is value-based. | Use a separate lock object when synchronization is needed. |

## 16. Self-check exercises

### Exercise 1: split components

Given:

~~~text
21.0.2-ea+13-LTS
~~~

Identify VNUM, PRE, BUILD, and OPT.

**Answer:** VNUM=`21.0.2`, PRE=`ea`, BUILD=`13`, OPT=`LTS`. `feature()=21`, `interim()=0`, `update()=2`, `patch()=0`.

### Exercise 2: two strings with the same `ea` marker

Compare `21-ea` and `21+-ea`: how do `pre()` and `optional()` differ?

**Answer:** For `21-ea`, `pre()=ea` and `optional()` is empty. For `21+-ea`, `pre()` is empty and `optional()=ea`. Same symbol, yet **position determines semantics**.

### Exercise 3: missing build vs. build 0

Do `21` and `21+0` have the same `build()`?

**Answer:** No. `Runtime.Version.parse("21").build()` is `Optional.empty()`; `Runtime.Version.parse("21+0").build()` holds `0`.

### Exercise 4: comparing PRE with non-PRE

Under `compareTo`, is `21-ea+35` or `21` considered greater?

**Answer:** `21` is greater because for equal VNUM, a version with PRE is considered less than a version without PRE.

### Exercise 5: comparing BUILD

Between `21+9` and `21+10`, which version is greater in Java?

**Answer:** `21+10` is greater. BUILD is compared numerically, not lexicographically as strings `9` and `10`.

### Exercise 6: ignoring OPT

~~~java
var a = Runtime.Version.parse("21.0.2+13-LTS");
var b = Runtime.Version.parse("21.0.2+13-vendor");
~~~

What do `a.equals(b)` and `a.equalsIgnoreOptional(b)` return?

**Answer:** `false` and `true`. They differ in OPT while matching in all remaining components.

### Exercise 7: does `compareToIgnoreOptional` ignore BUILD?

~~~java
var a = Runtime.Version.parse("21+12-LTS");
var b = Runtime.Version.parse("21+13-vendor");
~~~

**Answer:** No. `a.compareToIgnoreOptional(b) < 0` is still `true` because BUILD 12 is less than 13.

### Exercise 8: choosing the API for the real JVM version

Between `Runtime.Version.parse("21")` and `Runtime.version()`, which retrieves the version of **the running environment**?

**Answer:** `Runtime.version()`. `parse("21")` only creates a value representing the string `21`.

### Exercise 9: evaluating an `LTS` label

If `Runtime.version().optional()` returns a string starting with `LTS`, can you be confident all security updates are present?

**Answer:** No. The label only shows build metadata was attached; you need the implementor's support policy, update schedule, and actual advisories.

### Exercise 10: spotting invalid strings

Among `21+0`, `21.0.2`, `021`, `21.0.0`, and `21+-LTS`, which ones does `Runtime.Version.parse` accept?

**Answer:** `21+0`, `21.0.2`, and `21+-LTS`. `021` has a leading zero; `21.0.0` has trailing zeros in the numeric part.

## 17. Summary

- The version model since **Java 10 (JEP 322)** separates **VNUM** from optional **PRE**, **BUILD**, and **OPT** components.
- `PRE` describes **pre-release**, e.g., `ea`; `BUILD` is a **non-negative integer build number**; `OPT` is **optional build-identifying info** such as `LTS`.
- Despite sharing `ea`, `21-ea` (PRE) and `21+-ea` (OPT) have **different meanings**.
- Use **`Runtime.Version.parse`** to read strings under the standard grammar, and `pre()`, `build()`, `optional()` to retrieve `Optional` values.
- `Runtime.Version.compareTo` compares **VNUM → PRE → BUILD → OPT**; `compareToIgnoreOptional` ignores only **OPT**, not BUILD.
- `feature()`, `interim()`, `update()`, and `patch()` are the current accessors; avoid the names deprecated in Java 10.
- `Runtime.version()` gives the version of **the running JVM**; `parse(...)` merely interprets a string.
- `LTS` in OPT and BUILD numbers **do not replace** verifying support, security updates, or distributor policies.
- **Do not treat Java's syntax as identical to SemVer**: Java has distinct rules for BUILD and comparison order.

### Authoritative references currently in force

1. [Java SE 26 — `Runtime.Version`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html): VNUM/PRE/BUILD/OPT grammar, `parse`, `pre`, `build`, `optional`, and `compareTo`/`compareToIgnoreOptional` rules.
2. [Java SE 26 — `Runtime.version()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html#version()): reading the executing runtime's version.
3. [OpenJDK — JEP 322: Time-Based Release Versioning](https://openjdk.org/jeps/322): Java 10 context, four FEATURE/INTERIM/UPDATE/PATCH slots, and OPT support such as the LTS label.
4. [JEP 322 — full reference draft](https://cr.openjdk.org/~mr/jdk/jeps/322-time-based-release-versioning.html): examples, launcher display, and vendor properties.
