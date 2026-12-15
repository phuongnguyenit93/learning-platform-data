# Runtime.Version.parse and Version String Validation

## 1. When Should You Use Runtime.Version.parse?

A Java application sometimes needs to read JDK version information from configuration files, diagnostic messages, an environment manifest, or compatibility requirements. Instead of manually splitting a string like `"21.0.2+13-LTS"` into pieces and guessing their meanings, Java provides the API:

~~~java
Runtime.Version version = Runtime.Version.parse("21.0.2+13-LTS");
~~~

`Runtime.Version.parse(String)` verifies that the string conforms to the **Java runtime version string** format and creates a `Runtime.Version` object to inspect and compare each component.

~~~java
System.out.println(version.feature()); // 21
System.out.println(version.interim()); // 0
System.out.println(version.update());  // 2
System.out.println(version.patch());   // 0
System.out.println(version.build().orElse(-1)); // 13
System.out.println(version.optional().orElse("")); // LTS
~~~

The `Runtime.version()` method is completely different: it returns an object describing the **running JVM**, rather than parsing a string supplied by the application.

**Version milestone:** the `Runtime.Version` class and `parse(String)` appeared in Java 9. Starting in Java 10, the time-based versioning model of **JEP 322** standardized the four component names `FEATURE`, `INTERIM`, `UPDATE`, `PATCH` and their corresponding accessors. Those APIs remain supported in modern Java. The sample program below runs on **Java 17+**.

**Important limitation:** successful parsing only proves the string is **syntactically valid**. It does not confirm that a JDK build actually exists, is still supported by its distributor, has patched all vulnerabilities, or is compatible with your project.

## 2. Grammar of the Version Number: VNUM

The core of the string is a **version number** (denoted `$VNUM`) consisting of integer components separated by dots.

~~~text
$FEATURE.$INTERIM.$UPDATE.$PATCH
~~~

The first four positions have meanings defined by JEP 322:

| Position | Name | Purpose |
| --- | --- | --- |
| 1 | `FEATURE` | Feature-release counter |
| 2 | `INTERIM` | Interim-release counter |
| 3 | `UPDATE` | Compatible update release counter |
| 4 | `PATCH` | Emergency patch release counter |
| 5 onward | Additional elements | Used by JDK implementors per their own conventions |

You do not have to supply all four positions. Absent trailing components have a logical value of `0` when read through the accessors.

~~~java
Runtime.Version featureOnly = Runtime.Version.parse("21");
Runtime.Version updated = Runtime.Version.parse("21.0.2");
Runtime.Version patched = Runtime.Version.parse("21.0.2.1");

System.out.println(featureOnly.update()); // 0
System.out.println(updated.update());     // 2
System.out.println(patched.patch());      // 1
~~~

### Formatting Conditions

According to the Javadoc and JEP 322, the `$VNUM` part has the pattern:

~~~text
[1-9][0-9]*((\.0)*\.[1-9][0-9]*)*
~~~

Meaning:

1. The first component is a **positive integer**; it cannot be `0`.
2. Elements are separated by a single dot `.`.
3. An element can be `0` or a positive number **with no leading zeros**.
4. The **last** element in the version number must be non-zero.
5. The sequence may be longer than four components, but each component must be representable as an `int`.
6. Spaces, negative signs, extra dots, or empty elements are invalid.

Examples of syntactically valid VNUM strings:

~~~text
10
17
21
21.0.1
21.0.2
21.0.2.1
21.2
21.0.0.1
21.0.2.1.5
~~~

**Note:** `21.2` or `21.0.2.1.5` are examples that **can be parsed syntactically**; this does not assert that JDK releases with those numbers were published.

### No Trailing Zeros

~~~text
21.0
21.0.0
21.0.2.0
~~~

All three strings above are not in the canonical form of a Java version number. The corresponding valid forms are `21`, `21`, and `21.0.2`.

~~~java
try {
    Runtime.Version.parse("21.0.2.0");
} catch (IllegalArgumentException expected) {
    System.out.println("trailing-zero rejected");
}
~~~

### Middle Zeros Must Be Kept

~~~text
21.0.2 -> INTERIM=0, UPDATE=2
21.2   -> INTERIM=2, UPDATE=0
~~~

The two strings have **different** meanings. Do not strip all `0` characters and assume you are normalizing a version string.

~~~java
var a = Runtime.Version.parse("21.0.2");
var b = Runtime.Version.parse("21.2");

System.out.println(a.interim()); // 0
System.out.println(a.update());  // 2
System.out.println(b.interim()); // 2
System.out.println(b.update());  // 0
~~~

### Leading Zeros in Elements Are Not Allowed

~~~text
021
21.01
21.0.02
21.00.2
~~~

`21.0.2` is valid because the second component is the single digit `0`, following the rules. `21.00.2` is invalid because `00` has a leading zero. Do not automatically strip these zeros when validating configuration data if policy requires properly formatted input.

## 3. Version String Structure: PRE, BUILD, and OPT

The version **number** is the numeric sequence. The version **string** may also carry metadata about pre-release status, build number, and optional information.

According to the `Runtime.Version` specification, a version string conforms to one of these forms:

~~~text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+-$OPT)?
~~~

The `?` in the notation means **that part is optional**.

| Component | Role | Example | Reading Method |
| --- | --- | --- | --- |
| `$VNUM` | Sequence of version numbers | `21.0.2` | `version()` and the four accessors |
| `$PRE` | Pre-release label | `ea` | `pre()` |
| `$BUILD` | Build number | `13` | `build()` |
| `$OPT` | Optional build information | `LTS` | `optional()` |

### 3.1. PRE Is Not INTERIM

~~~java
Runtime.Version early = Runtime.Version.parse("21-ea+3");

System.out.println(early.feature()); // 21
System.out.println(early.pre().orElse("")); // ea
System.out.println(early.build().orElse(-1)); // 3
~~~

`-ea` is a common pre-release indicator. It does not change `FEATURE` or `INTERIM`. The parser does not itself judge whether that build is acceptable for production use.

The `$PRE` part syntactically consists of ASCII alphanumeric characters, such as `ea` or `internal`. Many labels fit the syntax; do not assume all such labels were published in a real release.

### 3.2. BUILD Is Not UPDATE or PATCH

~~~java
var release = Runtime.Version.parse("21.0.2+13");

System.out.println(release.update()); // 2
System.out.println(release.patch());  // 0
System.out.println(release.build().orElse(-1)); // 13
~~~

The `+` sign introduces the build number. The number `13` here is **not** the fourth component of VNUM. A build number can be `0` or a positive integer without leading zeros.

~~~text
21+0    -> syntactically valid, BUILD=0
21+13   -> syntactically valid, BUILD=13
21+01   -> invalid: build number has a leading zero
~~~

### 3.3. OPT and the LTS Label

~~~java
var v = Runtime.Version.parse("21.0.2+13-LTS");

System.out.println(v.build().orElse(-1)); // 13
System.out.println(v.optional().orElse("")); // LTS
~~~

`$OPT` is additional metadata provided by the implementor. The `LTS` marker in a version string may be used to indicate long-term support status according to the distributor. However, **parsing `LTS` does not guarantee the support window, patching schedule, or licensing policy** of a given JDK package.

The format also allows optional metadata without a build number, such as `21+-LTS`. Do not enforce your own rule that "a plus sign must always be followed by a build number" if handling the full JEP 322 format.

### 3.4. Common Forms

~~~text
21
21.0.2
21.0.2.1
21-ea
21-ea+3
21.0.2+13
21.0.2+13-LTS
21+-LTS
~~~

`Runtime.Version.parse` checks structure according to the JDK specification; it does not connect to the internet and does not cross-check against release lists from Oracle, OpenJDK, or any other vendor.

## 4. Invalid Strings That Must Be Rejected

A good test suite needs both valid and invalid inputs:

| Input | Reason Invalid |
| --- | --- |
| Empty string | Missing FEATURE |
| `0` | First component must be positive |
| `021` | FEATURE has a leading zero |
| `21.01` | Component after dot has a leading zero |
| `21.0` | Trailing zero |
| `21.0.2.0` | Trailing zero |
| `21..2` | Empty component |
| `21.` | Ends with a dot |
| `.21` | Starts with a dot |
| `21.-2` | Negative number |
| `21+01` | BUILD has a leading zero |
| `21 ` | Contains whitespace outside the grammar |
| `2147483648` | Numeric component cannot be represented by `Integer` |

In syntactically invalid cases, `parse` throws `IllegalArgumentException`; if a number is too large, it can throw `NumberFormatException` per the Javadoc.

Do not write a custom string-splitting function with a simple regex and decide solely by counting dots. The syntax involves `PRE`, `BUILD`, `OPT`, middle zeros, and trailing zeros, so manual splitting easily gets things wrong.

### User Messages

If a user enters an invalid version string, clearly report example formats such as `21`, `21.0.2`, `21-ea+3` instead of silently altering it into a different version. Automatically calling `trim()`, stripping zeros, or rewriting separators should only be an **explicit, documented normalization policy** of the system.

## 5. Exception Handling for Runtime.Version.parse

Important exception types according to the Javadoc:

- `IllegalArgumentException`: the string cannot be interpreted as a valid version string.
- `NullPointerException`: the passed argument is `null`.
- `NumberFormatException`: a numeric element of VNUM or BUILD cannot be converted to `Integer`. `NumberFormatException` **extends `IllegalArgumentException`**.

~~~java
// Illustrative code inside a method, with input declared externally.
try {
    Runtime.Version version = Runtime.Version.parse(input);
    // Use version if parsing succeeds.
} catch (NumberFormatException overflow) {
    // Number too large to convert to Integer.
} catch (IllegalArgumentException invalid) {
    // Data does not match Java version syntax.
} catch (NullPointerException missing) {
    // Passed string is null.
}
~~~

**Catch order matters:** `NumberFormatException` must precede `IllegalArgumentException` if you want to handle it separately. If you only need to report "invalid version string," you can catch `IllegalArgumentException` for both syntax errors and numeric overflow.

### Syntax Validation Helper Using the Standard Parser

~~~java
static boolean isValidJavaVersionString(String text) {
    if (text == null) {
        return false;
    }

    try {
        Runtime.Version.parse(text);
        return true;
    } catch (IllegalArgumentException invalid) {
        return false;
    }
}
~~~

The helper returns `false` for null per the application-defined contract; `Runtime.Version.parse(null)` itself throws `NullPointerException` if called directly.

### Avoid Redundant Repeated Parsing

If you need to read multiple fields after validation, keep the parsed object:

~~~java
Runtime.Version parsed = Runtime.Version.parse(text);

int feature = parsed.feature();
int update = parsed.update();
String pre = parsed.pre().orElse("");
~~~

Do not call `parse(text)` repeatedly for each accessor. With untrusted input sources, the application can also impose a reasonable length limit (per its own policy) to avoid processing huge strings.

## 6. API for Reading Components After Parsing

### 6.1. FEATURE, INTERIM, UPDATE, and PATCH

~~~java
Runtime.Version v = Runtime.Version.parse("21.0.2.1");

System.out.println(v.feature()); // 21
System.out.println(v.interim()); // 0
System.out.println(v.update()); // 2
System.out.println(v.patch()); // 1
~~~

Each accessor returns an `int`. For omitted trailing elements (such as PATCH of `21.0.2`), the accessor returns `0`.

The older methods `major()`, `minor()`, and `security()` were marked **deprecated in Java 10** because they do not accurately reflect the current model. New code should use the four names above.

### 6.2. version() Only Returns Elements Present in VNUM

~~~java
Runtime.Version v = Runtime.Version.parse("21.0.2");

System.out.println(v.version()); // [21, 0, 2]
System.out.println(v.version().size()); // 3
System.out.println(v.patch()); // 0
~~~

The `version()` list is **unmodifiable** and does not insert `0` for absent trailing positions. Do not assume the list size is always four.

### 6.3. PRE, BUILD, and OPT Are Optional

~~~java
Runtime.Version v = Runtime.Version.parse("21-ea+3");

System.out.println(v.pre().orElse("none")); // ea
System.out.println(v.build().orElse(-1)); // 3
System.out.println(v.optional().orElse("none")); // none
~~~

`PRE`, `BUILD`, and `OPT` may be absent. Use `isPresent()` or `orElse(...)` instead of calling `get()` unchecked on an empty Optional.

### 6.4. Compared to the Running Version

~~~java
Runtime.Version running = Runtime.version();

System.out.println(running.feature());
System.out.println(running.update());
~~~

These values **depend on the running machine**, so there is no single concrete numeric stdout across all environments. The complete program below uses fixed sample strings to avoid depending on the actual installed JDK.

## 7. Comparing Runtime.Version Properly

### Do Not Compare Versions as Strings

~~~java
String newer = "21.0.10";
String older = "21.0.9";

System.out.println(newer.compareTo(older) > 0); // false
System.out.println(
        Runtime.Version.parse(newer).compareTo(
                Runtime.Version.parse(older)) > 0
); // true
~~~

`String.compareTo` compares characters in lexicographical order; it does not understand that the integer `10` must be greater than `9`. `Runtime.Version.compareTo` compares components according to JDK version semantics.

### PRE Gives Pre-GA Versions a Lower Order

~~~java
var early = Runtime.Version.parse("21-ea+3");
var release = Runtime.Version.parse("21");

System.out.println(early.compareTo(release) < 0); // true
~~~

With the same VNUM, a version with `PRE` is considered smaller than a version without `PRE`.

### Build and OPT Must Be Understood When Comparing

According to the Javadoc, `compareTo` evaluates the version number sequence, PRE, BUILD, and OPT metadata in order of precedence. Do not compare `update()` alone while ignoring FEATURE, PRE, or PATCH.

The following two versions differ in `OPT`:

~~~java
var withOpt = Runtime.Version.parse("21.0.2+13-LTS");
var withoutOpt = Runtime.Version.parse("21.0.2+13");

System.out.println(withOpt.equals(withoutOpt)); // false
System.out.println(
        withOpt.equalsIgnoreOptional(withoutOpt)
); // true
System.out.println(
        withOpt.compareToIgnoreOptional(withoutOpt) == 0
); // true
~~~

`compareToIgnoreOptional` only ignores **optional build information**; it does not mean ignoring `PRE` or BUILD. When using the result for sorting, pair it with the matching equality method (`equals` with `compareTo` or `equalsIgnoreOptional` with `compareToIgnoreOptional`).

### Do Not Infer Compatibility from compareTo

A higher version number may carry different API/JVM changes. `compareTo` gives **version string ordering**, not proof that an application will run or that a CVE has been addressed. To make deployment decisions, rely on FEATURE requirements, release notes, application tests, and distributor information.

## 8. Business Validation Is Still Needed After Parsing

`Runtime.Version.parse("21-ea+3")` succeeds because the syntax is valid. However, a system may want to run only on official JDK releases and reject pre-releases.

~~~java
// Illustrative code: application policy requires FEATURE >= 17
// and rejects any string that has a PRE part.
static Runtime.Version requireAllowed(String text) {
    Runtime.Version v = Runtime.Version.parse(text);

    if (v.feature() < 17) {
        throw new IllegalArgumentException("feature too old");
    }
    if (v.pre().isPresent()) {
        throw new IllegalArgumentException("pre-release denied");
    }
    return v;
}
~~~

These two conditions are **application-specific rules**. You should not describe `21-ea+3` as an "invalid version string" simply because policy disallows early-access builds.

Similarly:

- The parser does not verify that a release **actually exists**.
- The parser does not automatically check **CVE/security advisories**.
- The parser does not check the **LTS support window**.
- The parser does not check **bytecode and library compatibility** of the program.
- The parser does not confirm that a version in a configuration file is the machine's actual runtime.

If you need to verify a distributor or patch, combine an appropriate release-notes/catalog source with `Runtime.version()` from the real environment. Do not conflate failure to reach an information source with "version syntax invalid."

### Configured Version vs. Running Version

~~~java
Runtime.Version required = Runtime.Version.parse("17");
Runtime.Version running = Runtime.version();

if (running.feature() < required.feature()) {
    throw new IllegalStateException("Java feature is too old");
}
~~~

This is a **runtime check** when code can execute up to the condition. If the class was already compiled to Java 17 bytecode, an older JVM can throw `UnsupportedClassVersionError` before the method is even called. `javac --release 17` and `Runtime.version()` answer two different questions: **compiling for an API/bytecode target** and **the actual JVM version at runtime**.

## 9. Complete Java 17+ Program with Deterministic Stdout

The program uses fixed strings, so it does not depend on whether JDK 17, 21, or a newer version is installed. It verifies:

- Parsing FEATURE/UPDATE/PATCH.
- PRE/BUILD/OPT.
- Numeric vs. lexicographical comparison.
- Comparison ignoring optional metadata.
- Enforcing policies banning pre-releases and low FEATURE versions.
- Rejecting invalid inputs, null, and numbers exceeding `Integer.MAX_VALUE`.
- Unmodifiability of the `version()` list.

Save the file with the exact name **`VersionStringValidationDemo.java`**:

~~~java
import java.util.List;

public class VersionStringValidationDemo {

    static String parts(Runtime.Version v) {
        return v.feature() + "|"
                + v.interim() + "|"
                + v.update() + "|"
                + v.patch();
    }

    static boolean isValid(String text) {
        if (text == null) {
            return false;
        }
        try {
            Runtime.Version.parse(text);
            return true;
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    static Runtime.Version requireAllowed(String text) {
        Runtime.Version v = Runtime.Version.parse(text);
        if (v.feature() < 17) {
            throw new IllegalArgumentException("feature too old");
        }
        if (v.pre().isPresent()) {
            throw new IllegalArgumentException("pre-release denied");
        }
        return v;
    }

    public static void main(String[] args) {
        var onlyFeature = Runtime.Version.parse("21");
        var updated = Runtime.Version.parse("21.0.2");
        var patched = Runtime.Version.parse("21.0.2.1");

        System.out.println("onlyFeature=" + parts(onlyFeature));
        System.out.println("updated=" + parts(updated));
        System.out.println("patched=" + parts(patched));
        System.out.println("numericParts=" + updated.version());

        var early = Runtime.Version.parse("21-ea+3");
        System.out.println("pre=" + early.pre().orElse("none"));
        System.out.println("preBuild=" + early.build().orElse(-1));

        var withOpt = Runtime.Version.parse("21.0.2+13-LTS");
        var withoutOpt = Runtime.Version.parse("21.0.2+13");

        System.out.println("build=" + withOpt.build().orElse(-1));
        System.out.println("optional="
                + withOpt.optional().orElse("none"));
        System.out.println("fullEqual=" + withOpt.equals(withoutOpt));
        System.out.println("ignoreOptionalEqual="
                + withOpt.equalsIgnoreOptional(withoutOpt));

        System.out.println("numericGreater="
                + (Runtime.Version.parse("21.0.10").compareTo(
                        Runtime.Version.parse("21.0.9")) > 0));
        System.out.println("lexicalGreater="
                + ("21.0.10".compareTo("21.0.9") > 0));
        System.out.println("earlyLessThanGA="
                + (early.compareTo(onlyFeature) < 0));

        System.out.println("validExample=" + isValid("21.0.2"));
        System.out.println("policyAccepted="
                + (requireAllowed("21.0.2").feature() == 21));

        try {
            requireAllowed("21-ea+3");
        } catch (IllegalArgumentException expected) {
            System.out.println("preDenied=true");
        }

        try {
            requireAllowed("11.0.2");
        } catch (IllegalArgumentException expected) {
            System.out.println("featureDenied=true");
        }

        var invalid = List.of(
                "0", "021", "21.0",
                "21.0.2.0", "21..2", "21+01"
        );
        int rejected = 0;
        for (String text : invalid) {
            if (!isValid(text)) {
                rejected++;
            }
        }
        System.out.println("invalidRejected=" + rejected);
        System.out.println("nullRejected=" + !isValid(null));

        boolean overflowRejected = false;
        try {
            Runtime.Version.parse("2147483648");
        } catch (NumberFormatException expected) {
            overflowRejected = true;
        }
        System.out.println("overflowRejected="
                + overflowRejected);

        boolean immutable = false;
        try {
            updated.version().add(100);
        } catch (UnsupportedOperationException expected) {
            immutable = true;
        }
        System.out.println("partsImmutable=" + immutable);
    }
}
~~~

Compile/run on JDK 17 or later:

~~~bash
javac --release 17 VersionStringValidationDemo.java
java VersionStringValidationDemo
~~~

**Exact stdout:**

~~~text
onlyFeature=21|0|0|0
updated=21|0|2|0
patched=21|0|2|1
numericParts=[21, 0, 2]
pre=ea
preBuild=3
build=13
optional=LTS
fullEqual=false
ignoreOptionalEqual=true
numericGreater=true
lexicalGreater=false
earlyLessThanGA=true
validExample=true
policyAccepted=true
preDenied=true
featureDenied=true
invalidRejected=6
nullRejected=true
overflowRejected=true
partsImmutable=true
~~~

### Explanation of Each Result Group

1. `parts` is a **helper formatted for learning**, printing all four accessors. `21|0|0|0` is not a canonical version string; the input to the parser was `21`.
2. `numericParts` only contains the numeric components actually present in VNUM `21.0.2`, without adding PATCH=0.
3. `21-ea+3` has `PRE=ea`, `BUILD=3`. The number `3` is not confused with UPDATE or PATCH.
4. Two Versions with the same VNUM and BUILD but different `OPT` yield `fullEqual=false` and `ignoreOptionalEqual=true`.
5. `numericGreater=true` while `lexicalGreater=false` demonstrates that string comparison is wrong for version numbers with differing digit counts.
6. Pre-release compares lower than a non-PRE version with the same VNUM, so `earlyLessThanGA=true`.
7. `validExample` and `policyAccepted` are both true; conversely, `preDenied` and `featureDenied` are cases that are **validly parsed but violate policy**.
8. Six invalid inputs are rejected. The helper treats null as invalid itself, whereas calling `Runtime.Version.parse(null)` directly throws `NullPointerException`.
9. The numeric value `2147483648` exceeds `Integer.MAX_VALUE`, leading to `NumberFormatException` per the parse contract.
10. `version()` returns an unmodifiable list, so `add` throws `UnsupportedOperationException`.

The program does not rely on the real `Runtime.version()` to generate output, requires no network or external libraries, and does not claim the sample strings are real released JDK versions.

## 10. Input Testing: Recommended Test Matrix

| Group | Input | Expected |
| --- | --- | --- |
| Single FEATURE | `21` | Parses; trailing elements default to 0 |
| UPDATE | `21.0.2` | Parses; update=2 |
| PATCH | `21.0.2.1` | Parses; patch=1 |
| PRE | `21-ea` | Parses; pre=ea |
| PRE and BUILD | `21-ea+3` | Parses; build=3 |
| BUILD and OPT | `21.0.2+13-LTS` | Parses; build=13, opt=LTS |
| BUILD equal to 0 | `21+0` | Valid |
| Multi-position VNUM | `21.0.2.1.5` | Syntactically valid |
| FEATURE=0 | `0` | IllegalArgumentException |
| Leading zero | `021`, `21.01` | IllegalArgumentException |
| Trailing zero | `21.0`, `21.0.2.0` | IllegalArgumentException |
| Consecutive dots | `21..2` | IllegalArgumentException |
| BUILD with leading zero | `21+01` | IllegalArgumentException |
| Empty | `""` | IllegalArgumentException |
| Null | `null` | NullPointerException |
| Numeric overflow | `2147483648` | NumberFormatException |
| Policy-banned pre-release | `21-ea` | Parses successfully; rejected by business validation |

**Testing exceptions:** assert the **exception type** rather than asserting that the JDK's default message text remains identical verbatim across all releases. For application APIs, you can create custom domain errors with stable messages and error codes for callers.

### Strings with Whitespace

The parser does not accept `" 21"` or `"21 "` under the standard grammar. If an application wants to tolerate accidental user whitespace, calling `trim()` before parsing is an **intentional normalization decision**, not the behavior of `Runtime.Version.parse`.

~~~java
// Apply only when the input contract permits stripping leading/trailing whitespace.
String clean = rawInput.trim();
Runtime.Version parsed = Runtime.Version.parse(clean);
~~~

You should not automatically convert `21.0.2.0` to `21.0.2` without recording a format error, especially in verification and deployment workflows.

## 11. Common Mistakes

| Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| `parse(String)` only appeared in Java 10 | It existed in Java 9; Java 10 added the primary model/accessor names | Know the API timeline accurately and apply JEP 322 rules |
| `21.0.2.0` is the required four-number form | Trailing zeros are disallowed in VNUM | Use `21.0.2` |
| `21.2` is the same as `21.0.2` | INTERIM and UPDATE are different positions | Keep middle zeros |
| `+13` means UPDATE=13 | BUILD is outside the version number | Read `build()` |
| `-ea` is PATCH | PRE is pre-release metadata | Read `pre()` |
| The parser verifies real JDK releases | The parser only checks format | Verify release/vendor when needed |
| `LTS` guarantees support until a specific date | Metadata carries no support policy | Check distributor documentation |
| `String.compareTo` is enough to sort versions | It compares characters, not numeric components | Use `Runtime.Version.compareTo` |
| `version()` always has exactly four elements | The list only contains present elements | Use accessors for omitted elements |
| Catching `IllegalArgumentException` covers null | NullPointerException is a different type | Check/handle null separately |
| NumberFormatException is unrelated to IllegalArgumentException | It is a subclass | Catch the specific type first if needed |
| Parseable means guaranteed runnable | Bytecode, APIs, libraries, and config still matter | Test real compatibility |
| `Runtime.version()` reads user-supplied config | It returns the running runtime version | Use `parse(text)` for config strings |
| The Java parser fits every library's SemVer | Rules differ across ecosystems | Choose the parser matching the source standard |
| Writing a simple regex to replace the parser | Easy to break PRE/BUILD/OPT and zero rules | Use the standard JDK parser |

## 12. Code Review Checklist

1. Confirm the input is a Java Platform version string under JEP 322, not an arbitrary library version.
2. Use `Runtime.Version.parse(text)` when reading strings, and `Runtime.version()` when inspecting the running JVM.
3. Ensure no leading zeros on components, no trailing zeros in VNUM, and no stripping of middle zeros.
4. Check and handle null inputs per the method contract.
5. Handle `IllegalArgumentException` and `NumberFormatException` at the required level of granularity.
6. Parse once and retain the `Version` object to read multiple accessors.
7. Read `feature()`, `interim()`, `update()`, `patch()`, and `pre/build/optional` accurately.
8. Avoid the older deprecated accessors; do not use `minor` under pre-Java 10 semantics.
9. When comparing, use `compareTo` or `compareToIgnoreOptional` according to policy, never String comparison.
10. Use version strings only for **syntax/metadata**, without inferring that a release exists.
11. Enforce business policy after parsing: minimum FEATURE, PRE allowed/disallowed, vendor, and support status.
12. For patch/security thresholds, consult actual builds, vendors, and advisories before deciding.
13. Test thoroughly: valid VNUM, PRE/BUILD/OPT, trailing/leading zeros, malformed dots, null, overflow.
14. If caching or reporting parsed results, retain all needed information rather than keeping only FEATURE.
15. For untrusted input, apply an appropriate length limit before parsing to avoid processing oversized strings.

### Self-Assessment Questions

**Question 1.** What do the four main accessors return for `Runtime.Version.parse("21.0.2")`?

**Answer:** `feature=21`, `interim=0`, `update=2`, `patch=0`.

**Question 2.** Is `Runtime.Version.parse("21.0.2.0")` valid?

**Answer:** No, because VNUM does not allow trailing zeros.

**Question 3.** Is `21.2` a shorthand for `21.0.2`?

**Answer:** No; the second number is INTERIM, and the third number is UPDATE.

**Question 4.** Does `21-ea+3` have UPDATE=3?

**Answer:** No. `PRE=ea` and `BUILD=3`, while UPDATE is absent and therefore equals 0.

**Question 5.** What does `Runtime.Version.parse(null)` throw?

**Answer:** `NullPointerException`.

**Question 6.** What does a number exceeding `Integer.MAX_VALUE` cause?

**Answer:** `NumberFormatException` according to the Javadoc.

**Question 7.** Why shouldn't `"21.0.10".compareTo("21.0.9")` be used?

**Answer:** Because character-based string comparison produces a different result from integer ordering; use `Runtime.Version.compareTo`.

**Question 8.** Does `Runtime.Version.parse("21-ea")` succeeding mean every application must accept EA builds?

**Answer:** No; the parser only checks syntax. Applications can reject them via a `pre().isPresent()` policy.

**Question 9.** What is `version().size()` for `Runtime.Version.parse("21")`?

**Answer:** `1`, even though accessors after FEATURE return 0.

**Question 10.** When should you use `compareToIgnoreOptional`?

**Answer:** When you want to compare versions while ignoring only the `OPT` part of optional metadata, still considering VNUM/PRE/BUILD.

**Question 11.** Does successfully parsing `"21.0.2+13-LTS"` prove this version is still receiving vendor security patches?

**Answer:** No. You must check support policies, release notes, and advisories from the specific distributor.

**Question 12.** How do you obtain the actual running JVM version?

**Answer:** Call `Runtime.version()`. `parse("21")` only reads an application-supplied string and neither affects nor verifies the real environment.

## 13. Official Documentation Still Applicable

- [Oracle Java SE 17 — Runtime.Version](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.Version.html): version number/string grammar, `parse`, exceptions, accessors, comparison, and `version()`.
- [Oracle Java SE 26 — Runtime.Version](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html): modern Javadoc confirming the APIs listed above remain supported.
- [OpenJDK JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322): the FEATURE/INTERIM/UPDATE/PATCH model from Java 10 and version string forms.
- [Oracle Java SE 17 — Runtime.version()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html#version()): API for obtaining the real JVM version at runtime.
- [Oracle Java SE 17 — NumberFormatException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/NumberFormatException.html): case where a numeric component does not fit in the integer range.
- [Oracle Java SE 17 — Java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `java --version` command for diagnosing the actual runtime.
- [Oracle Java SE 17 — javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): `--release` to select the language/API level and class-file version during compilation.

**Summary:** `Runtime.Version.parse(String)` is the standard parser when you need to validate **Java Platform version string syntax** and turn it into an inspectable and comparable object. Preserve positional numeric semantics, distinguish VNUM from PRE/BUILD/OPT, and handle null inputs and malformed numbers clearly. After parsing, evaluate **application policy** and **actual support/deployment readiness** separately instead of treating every syntactically valid string as a version fit for use.