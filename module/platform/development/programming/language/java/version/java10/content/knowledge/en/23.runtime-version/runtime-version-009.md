# Handling IllegalArgumentException When a Runtime.Version String Is Invalid

> **Java 10 — Runtime.Version.** This guide explains how to handle invalid inputs when calling `Runtime.Version.parse(String)` under the modern JDK version-string model (JEP 322), distinguishing **`IllegalArgumentException`**, **`NumberFormatException`**, and **`NullPointerException`**, and turning them into clear error messages at configuration or API boundaries. `Runtime.Version.parse` has existed since Java 9 and continues to be used on modern JDKs; Java 10 standardized the meaning of `FEATURE.INTERIM.UPDATE.PATCH`. Only use approaches compatible with supported JDKs, without relying on legacy Java versioning rules.

## 1. Objectives

After completing this lesson, you should know how to:

1. Read the `Runtime.Version.parse(String)` contract accurately and the three groups of exceptions it can raise.
2. Identify **syntactically valid** version strings and distinguish them from "an actual existing/supported/secure JDK release."
3. Recognize errors: empty strings, trailing zeros, leading zeros, missing components, misplaced `+`/`-`, banner text, and numeric parts exceeding the `Integer` range.
4. Understand **`NumberFormatException extends IllegalArgumentException`**, so catching `IllegalArgumentException` suffices if grouping parse errors; if categorizing them, catch the subclass first.
5. Understand that `null` throws **`NullPointerException`**, which is not caught by an `IllegalArgumentException` catch block by default.
6. Write validation APIs **without silently substituting values**: explicitly choose handling for null, blank, whitespace, malformed, overflow, logging, and error responses.
7. Know why you should not use `String.compareTo` or ad-hoc string splitting instead of `Runtime.Version`.
8. Build positive and negative tests with stable results independent of installed JDK, vendor, release date, or exception messages.
9. Run a standalone Java 17+ program with **27 lines of stdout** illustrating valid and error branches.

## 2. Background: JEP 322 and Runtime.Version

### 2.1. Why Did Java 10 Need a New Versioning Model?

Java 10 adopted **JEP 322 — Time-Based Release Versioning**, using the main numeric components:

```text
$FEATURE.$INTERIM.$UPDATE.$PATCH
```

- `FEATURE`: feature-release counter.
- `INTERIM`: compatible interim-release counter, if used by the model.
- `UPDATE`: update-release counter fixing bugs, security issues, and regressions.
- `PATCH`: emergency patch counter for critical issues.

Components from the fifth position onward may be used by downstream implementors. A valid version string **does not have to display all four components**: for instance, `21` and `21.0.2` are valid, whereas `21.0.0` is invalid because it ends with zero components.

`Runtime.Version` has existed since Java 9; the accessors `feature()`, `interim()`, `update()`, and `patch()` were added in Java 10 to express the JEP 322 model. Do not keep introducing deprecated `major()`, `minor()`, and `security()` in new code.

### 2.2. Structure of VNUM and VSTR

**`$VNUM`** is the numeric version part. Its formal pattern is presented in JEP 322 as:

```regex
[1-9][0-9]*((\.0)*\.[1-9][0-9]*)*
```

Meaning:
- The first component is **positive**, with no leading zero.
- Middle components may be 0.
- The **last** component must be non-zero.
- No empty component between two dots.
- Each numeric part and build number must fit within Java's `Integer` range since the parser returns `int` values.

**`$VSTR`** is the full version string, consisting of VNUM plus optional `PRE`, `BUILD`, and `OPT`:

```text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+-$OPT)?
```

Where:
- `$PRE`: pre-release identifier, e.g., `ea` or `internal`.
- `$BUILD`: build number; no leading zeros allowed, except `0` itself.
- `$OPT`: additional descriptive part, e.g., `LTS`.
- The `-` before `PRE` and the `-` before `OPT` **do not carry the same meaning**; the position of `+` governs how it is interpreted.

Examples:
- `21`: VNUM only.
- `21.0.2`: VNUM with FEATURE=21, INTERIM=0, UPDATE=2.
- `21.0.2.1`: adds PATCH=1.
- `21-ea+28`: PRE=ea, BUILD=28.
- `21.0.2+13-LTS`: BUILD=13 and OPT=LTS.
- `21+-LTS`: has OPT=LTS without BUILD.

These examples illustrate **parseable strings**, not that vendors have released all those builds publicly.

### 2.3. Why Not Hand-Roll a Parser with split?

If you only do:

```java
// INCORRECT ILLUSTRATIVE CODE — do not use as a version parser.
String[] parts = input.split("\\.");
int feature = Integer.parseInt(parts[0]);
```

you only extract part of FEATURE in simple cases. This approach fails to handle `21-ea+28`, `21.0.2+13-LTS`, trailing zeros, leading zeros, PRE/OPT syntax, or Java's comparison rules. Even default `split` handling of trailing empty segments is unsuitable for full-string validation.

**The right solution for Java version strings** is `Runtime.Version.parse(input)` and checking its documented exceptions. Regexes can help explain the syntax, but should not replace the standard parser in an application.

## 3. Exception Contract of Runtime.Version.parse

Signature:

```java
public static Runtime.Version parse(String s)
```

Current Java SE Javadoc lists three error cases:

| Situation | Exception | What to Understand |
| --- | --- | --- |
| String cannot be interpreted as a valid version | `IllegalArgumentException` | E.g., `21.0.0`, `021`, `21..2`, `21.0.2+03` |
| Numeric component or BUILD too large to represent in `Integer` | `NumberFormatException` | **Subclass of `IllegalArgumentException`**; can be caught separately if reporting "number too large" |
| Passing `null` | `NullPointerException` | **Not** a subclass of `IllegalArgumentException`; must be handled separately or checked before calling |

Actual hierarchy:

```text
RuntimeException
├── IllegalArgumentException
│   └── NumberFormatException
└── NullPointerException
```

Therefore:

```java
try {
    Runtime.Version version = Runtime.Version.parse(raw);
} catch (IllegalArgumentException ex) {
    // Also includes NumberFormatException.
}
```

This is **an illustrative snippet in a method having variable `raw`**, not a standalone program. It does **not** catch `raw == null` via the `IllegalArgumentException` branch.

### 3.1. When You Want to Distinguish NUMBER_OUT_OF_RANGE

```java
try {
    Runtime.Version v = Runtime.Version.parse(raw);
} catch (NumberFormatException ex) {
    // Numeric component or build number is too large.
} catch (IllegalArgumentException ex) {
    // Version string has invalid syntax.
}
```

You must place `catch (NumberFormatException)` **before** `catch (IllegalArgumentException)`. If `IllegalArgumentException` comes first, the subsequent subclass catch block becomes **unreachable** and the program fails to compile.

When you only need to know whether a string parses, a single `catch(IllegalArgumentException)` covers both groups; however, `null` still needs handling per explicit policy.

### 3.2. Do Not Catch Generic Exception and Silently Ignore

Anti-pattern example:

```java
try {
    return Runtime.Version.parse(raw);
} catch (Exception ex) {
    return Runtime.version();
}
```

This snippet sits inside a method returning `Runtime.Version` with variable `raw`. It is **dangerous** if minimum JDK version configuration must be accurate. Input `"021"` has an error yet is silently replaced by the running JVM's version, causing the application to **lose the original requirement**.

A fallback is valid only when the product **explicitly specifies it**: for example, an optional display field falling back to the current runtime when empty. For build config validation, runtime gating, or patch auditing, you should generally **reject** and display the offending input/error.

### 3.3. Do Not Depend on Exception Message Text

Do not write:

```java
if (ex.getMessage().contains("Invalid version string")) {
    // ...
}
```

Exact message text is not structured data guaranteed by the API to remain stable across all JDK releases, locales, or implementations. Tests should rely on **exception type** and **input conditions**.

If an application needs structured error codes, it should define `INVALID_VERSION_SYNTAX`, `NUMBER_OUT_OF_RANGE`, `NULL_INPUT`, etc. itself and return those codes stably.

## 4. Common Syntactically Invalid Strings

### 4.1. Positive and Negative Test Table

| Input | Accepted by Parser? | Reason |
| --- | --- | --- |
| `21` | Yes | VNUM with FEATURE only |
| `21.0.2` | Yes | Middle 0 is valid |
| `21.0.2.1` | Yes | PATCH=1 |
| `21.0.2+13-LTS` | Yes | BUILD=13, OPT=LTS |
| `21-ea+28` | Yes | PRE=ea, BUILD=28 |
| `21+-LTS` | Yes | OPT=LTS, no BUILD |
| `21.0` | No | **Final** 0 component |
| `21.0.0` | No | Trailing 0 components |
| `21.0.2.0` | No | Trailing PATCH 0 must be omitted |
| `021` | No | FEATURE has leading zero |
| `21.00.2` | No | Zero must be written `0`, not `00` |
| `0` | No | FEATURE must be positive |
| `21..2` | No | Empty numeric component |
| `21.0.2+03` | No | BUILD has leading zero |
| `21.0.2+` | No | Plus sign without valid build/optional content |
| `openjdk version 21` | No | Descriptive banner, not a `$VSTR` |
| `""` | No | Empty string |
| `null` (reference) | No | `NullPointerException` |
| `2147483648` | No | FEATURE exceeds `Integer.MAX_VALUE` |
| `21+2147483648` | No | BUILD exceeds `Integer.MAX_VALUE` |

This table addresses **string validity under Java grammar**, not verifying whether a JDK release exists. `Runtime.Version.parse("99")` can succeed even when JDK 99 does not exist on the machine. Verifying installed JDKs requires checking the appropriate metadata/runtime source, not merely running `parse`.

### 4.2. Middle Zeros vs. Trailing Zeros

Compare:

```text
21          ✓ valid
21.0.2      ✓ valid
21.0.2.1    ✓ valid

21.0       ✗ invalid: ends with 0
21.0.0     ✗ invalid: ends with 0
21.0.2.0   ✗ invalid: ends with 0
```

JEP 322 rule: **no unnecessary trailing 0 components in VNUM**. Middle zeros must be preserved when needed to express subsequent UPDATE or PATCH values. Do not automatically normalize every rejected input by stripping zeros: doing so can hide data bugs or turn a user's requirement into a different version.

### 4.3. Leading Zeros

`021`, `21.00.2`, and `21.0.2+03` are all invalid under this format. Reason:
- Positive components cannot have extra leading `0`s.
- A zero component is written as a single digit `0`.
- BUILD numbers cannot have leading zeros.

**Do not** use `Integer.parseInt` to accept `"021"` and store 21. The goal of `Runtime.Version.parse` is to **validate and interpret valid version strings**, not merely convert digits into an integer.

### 4.4. Separator Placement

In a version string:
- `.` separates components of `$VNUM`.
- `-` can introduce `$PRE` or `$OPT` depending on context.
- `+` typically introduces `$BUILD` or the `+-$OPT` region.

For example, `21.0.2+13` has **BUILD 13**, while `21.0.2.13` has **PATCH 13**. Same digits, different meanings.

The string `21.0.2+` lacks valid BUILD/OPT and is rejected. Conversely, `21+-LTS` has the valid **`+-$OPT`** structure. Do not conclude "every `+` must be followed by digits," because the Javadoc includes the special `+-$OPT` form.

## 5. Overly Large Numbers: NumberFormatException Is Not a Typical Syntax Error

Java `int` has a maximum value of `2_147_483_647`. `Runtime.Version` represents each numeric component and BUILD as `Integer`. Inputs like:

```text
2147483648
21+2147483648
```

cannot store their corresponding parts in an `Integer`. Per Javadoc, `parse` throws `NumberFormatException`. Because it is a **subclass of `IllegalArgumentException`**, the following snippets behave differently:

```java
try {
    Runtime.Version.parse("2147483648");
} catch (NumberFormatException ex) {
    System.out.println("NUMBER_OUT_OF_RANGE");
}
```

```java
try {
    Runtime.Version.parse("2147483648");
} catch (IllegalArgumentException ex) {
    System.out.println("INVALID_VERSION"); // Also catches NumberFormatException
}
```

Both are illustrative snippets inside a method. When precise feedback is desired, the first branch is better; the second suits policies that only emit a single invalid-version error code.

**Do not** parse numbers with `Long.parseLong` and conclude `Runtime.Version` must accept them, because a value can exceed `Integer.MAX_VALUE` while still fitting in a `long`.

### 5.1. Grammar Error vs. Overflow Are Two Different Things

- `021`: wrong string **shape** due to leading zero.
- `2147483648`: syntactically shaped like positive digits, yet exceeds the numeric type limit.
- `21..2`: invalid due to missing component.
- `21+2147483648`: BUILD too large.

If the application displays input errors, use "invalid structure" for the first group and "component number too large" for the second. Avoid saying "this JDK is not yet supported" for a syntax error: a JDK might be unapproved even when its string is completely valid.

## 6. Null and Blank Are Application API Policy, Not Parser Policy

### 6.1. `null` Does Not Belong to IllegalArgumentException

`Runtime.Version.parse(null)` throws `NullPointerException`. Therefore:

```java
try {
    Runtime.Version.parse(raw);
} catch (IllegalArgumentException ex) {
    // Does NOT catch NullPointerException.
}
```

If `raw` might be null from JSON, environment, config, or another caller, **check it beforehand** and return a clear error code:

```java
if (raw == null) {
    throw new IllegalArgumentException(
            "jdk.version must be supplied");
}
```

This is an **API policy** converting null into a validation error, not changing the native behavior of `Runtime.Version.parse`.

### 6.2. Should You Trim Whitespace?

There is no requirement to silently alter input:
- `" 21"` and `"21 "` have whitespace outside the version string.
- `Runtime.Version.parse` takes a **version string**, not an entire command line with prefixes/suffixes.
- For inventory data or configuration requiring exact matches, **reject whitespace** and require fixing the source.
- If a UX input contract allows whitespace, you can call `strip()` before parsing, but state explicitly that this is **application normalization**, not an automatic feature of the parser.

In the lab below, a strict policy is chosen: `raw` is accepted only if it equals `raw.strip()`; otherwise it reports `SURROUNDING_WHITESPACE`. That makes whitespace handling explicit.

Do not use `strip()` to fix empty strings, leading zeros, trailing zeros, or malformed build parts. Those errors should be reported per contract and not silently adjusted.

### 6.3. Data from Environment Variables and Configuration Files

`System.getenv("JDK_VERSION")` can return `null` if the variable does not exist. This is common in CI/CD. You should:
1. Check whether the key exists.
2. Check whether the string is empty/blank.
3. Decide on whitespace normalization if permitted.
4. Parse with `Runtime.Version.parse`.
5. Apply minimum version policy.
6. Return a clear error if input is invalid while preserving the raw value for diagnostics.

Do not default a missing environment variable to the running JVM's version when policy intends to check a target JDK that may **differ** from the runtime of the process performing the check.

## 7. Two Error-Handling API Styles: Reject vs. Structured Result

### 7.1. REJECT Style: Throw While Preserving Cause

When a configuration file is required to hold a valid JDK string:

```java
static Runtime.Version requiredVersion(String raw) {
    if (raw == null || raw.isBlank()) {
        throw new IllegalArgumentException(
                "Required JDK version is missing");
    }
    try {
        return Runtime.Version.parse(raw);
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
                "Invalid JDK version string: " + raw, ex);
    }
}
```

This is an illustrative method placed **inside a Java class**. It returns a version or throws without swallowing exceptions. `new IllegalArgumentException(message, ex)` preserves the original cause (`getCause()`) for operator investigation.

Limitation: `null`/blank are merged into "missing," and overflow is not classified separately. If detailed breakdown is needed, use a structured result as shown next.

### 7.2. RESULT Style: Avoid Using Exceptions for Routine Valid/Invalid Input Branches

A validation service can return:

```text
OK                    -> parsed Runtime.Version
NULL_INPUT            -> raw == null
EMPTY_INPUT           -> raw.equals("")
SURROUNDING_WHITESPACE-> raw contains leading or trailing whitespace
INVALID_VERSION_SYNTAX-> Runtime.Version.parse threw IllegalArgumentException
NUMBER_OUT_OF_RANGE   -> Runtime.Version.parse threw NumberFormatException
```

Returned data should hold both the **value** on success and the **error code** on failure. This works well for UI forms, CI jobs, REST endpoints, and auditing. There is no need to invent a custom exception for every parser error when a result object meets the need.

In the lab, `record Outcome(Runtime.Version value, String reason)` is used with `value == null` indicating failure. In larger systems, replace `reason` with an enum such as `VersionError.NULL_INPUT`/`VersionError.INVALID_VERSION_SYNTAX` to prevent string typos; you can also retain source field, index, application-layer message, and severity.

### 7.3. Policy Rejection Does Not Mean JDK Support Policy

A string can parse cleanly yet be **disallowed** in production:
- `21-ea+28` is syntactically valid, yet usually disallowed if only GA releases are accepted.
- `21.0.2+13-LTS` is syntactically valid, yet not necessarily a patch level approved by the organization.
- `99` may be syntactically valid yet does not denote an actually downloadable/installable JDK.
- `17` is valid yet may fall below the product's minimum version.

Therefore, APIs should separate:

```text
validate syntax -> parse Runtime.Version -> check product requirements
                                  |
                                  +-- feature minimum?
                                  +-- pre-release allowed?
                                  +-- vendor allowed?
                                  +-- update/build patch policy?
                                  +-- actual installed runtime?
```

**Do not** treat `IllegalArgumentException` from the parser as the only case needing handling to ensure compatibility, safety, or operations.

## 8. Runnable Program: Classifying Errors and Checking Valid Versions

### 8.1. Environment Requirements

Use a supported and patched JDK **17+**, such as JDK 21 or 25 per project policy. The program uses `record` (Java 16+) and `String.strip()` (Java 11+), along with `Runtime.Version`.

Verify:

```bash
java -version
javac -version
```

Save all the following code as **`InvalidVersionLab.java`**:

```java
public class InvalidVersionLab {
    // Structured result: value is non-null when parsing succeeds.
    record Outcome(Runtime.Version value, String reason) {
        boolean accepted() {
            return value != null;
        }

        String describe() {
            return accepted()
                    ? "OK " + value.toString()
                    : reason;
        }
    }

    static Outcome parseConfiguration(String raw) {
        // Null and whitespace policies are handled before parsing.
        if (raw == null) {
            return new Outcome(null, "NULL_INPUT");
        }
        if (raw.isEmpty()) {
            return new Outcome(null, "EMPTY_INPUT");
        }
        if (!raw.equals(raw.strip())) {
            return new Outcome(null, "SURROUNDING_WHITESPACE");
        }

        try {
            return new Outcome(
                    Runtime.Version.parse(raw), null);
        } catch (NumberFormatException ex) {
            // Catch subclass first.
            return new Outcome(
                    null, "NUMBER_OUT_OF_RANGE");
        } catch (IllegalArgumentException ex) {
            return new Outcome(
                    null, "INVALID_VERSION_SYNTAX");
        }
    }

    static void show(String name, String raw) {
        System.out.println(name + ": "
                + parseConfiguration(raw).describe());
    }

    public static void main(String[] args) {
        // Valid strings.
        show("feature only", "21");
        show("with update", "21.0.2");
        show("with patch", "21.0.2.1");
        show("early access", "21-ea+28");
        show("build and optional", "21.0.2+13-LTS");
        show("optional without build", "21+-LTS");

        // Violate VNUM/VSTR grammar.
        show("trailing zero", "21.0.0");
        show("leading zero", "021");
        show("zero feature", "0");
        show("empty segment", "21..2");
        show("leading zero build", "21.0.2+03");
        show("empty build", "21.0.2+");
        show("banner not version", "openjdk version 21");

        // Application-defined policies.
        show("surrounding whitespace", " 21 ");
        show("empty", "");
        show("null", null);

        // Components exceeding Integer.MAX_VALUE.
        show("feature overflow", "2147483648");
        show("build overflow", "21+2147483648");

        // Inspect a validated value.
        Runtime.Version v =
                parseConfiguration("21.0.2+13-LTS").value();
        System.out.println("feature: " + v.feature());
        System.out.println("interim: " + v.interim());
        System.out.println("update: " + v.update());
        System.out.println("patch: " + v.patch());
        System.out.println("build: "
                + v.build().orElse(-1));
        System.out.println("optional: "
                + v.optional().orElse("none"));

        // Compare numeric structure, not String.compareTo.
        System.out.println("numeric 10 above 9: "
                + (Runtime.Version.parse("21.0.10")
                    .compareTo(
                            Runtime.Version.parse("21.0.9")) > 0));

        // Demonstrate raw null throws a different exception.
        try {
            Runtime.Version.parse(null);
        } catch (NullPointerException ex) {
            System.out.println(
                    "raw null exception: NullPointerException");
        }

        // NumberFormatException is a subclass of IllegalArgumentException.
        System.out.println(
                "NumberFormatException is IllegalArgumentException: "
                    + (new NumberFormatException()
                            instanceof IllegalArgumentException));
    }
}
```

### 8.2. Compile and Run

In the directory containing the file:

```bash
javac InvalidVersionLab.java
java InvalidVersionLab
```

### 8.3. Exact Stdout — 27 Lines

```text
feature only: OK 21
with update: OK 21.0.2
with patch: OK 21.0.2.1
early access: OK 21-ea+28
build and optional: OK 21.0.2+13-LTS
optional without build: OK 21+-LTS
trailing zero: INVALID_VERSION_SYNTAX
leading zero: INVALID_VERSION_SYNTAX
zero feature: INVALID_VERSION_SYNTAX
empty segment: INVALID_VERSION_SYNTAX
leading zero build: INVALID_VERSION_SYNTAX
empty build: INVALID_VERSION_SYNTAX
banner not version: INVALID_VERSION_SYNTAX
surrounding whitespace: SURROUNDING_WHITESPACE
empty: EMPTY_INPUT
null: NULL_INPUT
feature overflow: NUMBER_OUT_OF_RANGE
build overflow: NUMBER_OUT_OF_RANGE
feature: 21
interim: 0
update: 2
patch: 0
build: 13
optional: LTS
numeric 10 above 9: true
raw null exception: NullPointerException
NumberFormatException is IllegalArgumentException: true
```

This output relies on **fixed fixture strings**, without printing the actual JDK version installed on the machine. Every JDK 17+ complying with current `Runtime.Version` can run the example; on the tested JDK, **all 27 lines match exactly**.

### 8.4. Explanation of Valid Data Group

- `feature only: OK 21`: VNUM with only FEATURE is valid.
- `with update: OK 21.0.2`: INTERIM 0 between FEATURE and UPDATE 2 is valid.
- `with patch: OK 21.0.2.1`: PATCH 1 follows the third dot.
- `early access: OK 21-ea+28`: PRE=ea, BUILD=28.
- `build and optional: OK 21.0.2+13-LTS`: BUILD=13, OPT=LTS.
- `optional without build: OK 21+-LTS`: one of the VSTR forms having OPT without BUILD.

For applications permitting version-object construction for comparison, all of these pass **syntax**. If policy rejects EA or has not approved a build with LTS metadata, add business checks after parsing.

### 8.5. Explanation of Syntax Error Group

- `trailing zero`: `21.0.0` is invalid because the final VNUM component is 0.
- `leading zero`: `021` is invalid because FEATURE has an extra leading zero.
- `zero feature`: `0` is invalid because FEATURE must be positive.
- `empty segment`: `21..2` is missing a part between dots.
- `leading zero build`: `21.0.2+03` has a malformed build number.
- `empty build`: `21.0.2+` is missing the component after `+`.
- `banner not version`: `openjdk version 21` is descriptive text, not a VSTR.

All these inputs are mapped by `parseConfiguration` to `INVALID_VERSION_SYNTAX` because `Runtime.Version.parse` throws `IllegalArgumentException`. These are **application-chosen error codes**, not JDK-supplied enum constants.

### 8.6. Explanation of Null, Whitespace, and Overflow

- `surrounding whitespace`: the lab chose a policy not to `strip` and accept values; it returns `SURROUNDING_WHITESPACE` prior to parsing.
- `empty` and `null`: two distinct input categories, returning `EMPTY_INPUT` and `NULL_INPUT` respectively.
- `feature overflow` and `build overflow`: `2147483648` exceeds `Integer.MAX_VALUE`, so `parse` throws `NumberFormatException` and the helper classifies them as `NUMBER_OUT_OF_RANGE`.

**Do not lump null fields and overflowing numbers into "JDK version too old."** They are input errors distinct from minimum-version policy.

### 8.7. Explanation of Version Fields Read After Parsing

`Runtime.Version.parse("21.0.2+13-LTS")` has:
- FEATURE=21, INTERIM=0, UPDATE=2, PATCH=0.
- BUILD=13.
- OPTIONAL=LTS.

The number 13 **is not PATCH** because it follows `+`. `patch() == 0` is accurate because VNUM has no PATCH component.

The line `numeric 10 above 9: true` confirms `21.0.10` is greater than `21.0.9` under `Runtime.Version.compareTo`. Comparing the two strings character by character would yield the wrong result.

The last two lines show `parse(null)` throws `NullPointerException`, while `NumberFormatException` belongs to the `IllegalArgumentException` branch.

## 9. Writing Unit Tests with JUnit Jupiter

The program in section 8 runs **with no external libraries**. When a project already includes **JUnit Jupiter** in its build, write unit tests against the application's own validation class.

Example:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class VersionValidationTest {
    @Test
    void parsesFeatureAndUpdate() {
        Runtime.Version v =
                Runtime.Version.parse("21.0.2");

        assertEquals(21, v.feature());
        assertEquals(0, v.interim());
        assertEquals(2, v.update());
        assertEquals(0, v.patch());
    }

    @Test
    void rejectsTrailingZero() {
        assertThrows(IllegalArgumentException.class,
                () -> Runtime.Version.parse("21.0.0"));
    }

    @Test
    void rejectsLeadingZeroInBuild() {
        assertThrows(IllegalArgumentException.class,
                () -> Runtime.Version.parse("21+03"));
    }

    @Test
    void detectsNumericOverflow() {
        assertThrows(NumberFormatException.class,
                () -> Runtime.Version.parse("2147483648"));
    }

    @Test
    void rejectsNullSeparately() {
        assertThrows(NullPointerException.class,
                () -> Runtime.Version.parse(null));
    }

    @Test
    void comparesNumbersNotText() {
        Runtime.Version a =
                Runtime.Version.parse("21.0.10");
        Runtime.Version b =
                Runtime.Version.parse("21.0.9");

        assertTrue(a.compareTo(b) > 0);
    }
}
```

This is a **JUnit test class**, requiring Jupiter dependencies and a test runner; it cannot be run with just `javac VersionValidationTest.java` on a bare JDK. It uses JDK APIs without assuming exact exception message strings.

If you want to test the lab's `parseConfiguration`, leverage test package visibility or extract the validator function into a separate class. Then assert:
- `parseConfiguration(null).reason()` is `NULL_INPUT`.
- `parseConfiguration(" 21 ").reason()` is `SURROUNDING_WHITESPACE`.
- `parseConfiguration("2147483648").reason()` is `NUMBER_OUT_OF_RANGE`.
- `parseConfiguration("21").accepted()` is `true`.

Do not assert that `ex.toString()` contains an exact fixed translation or message string.

## 10. Validation Policy Decisions in Real Systems

### 10.1. Configuration Gate: Should Reject Invalid Input

A deployment configuration file has `requiredJavaVersion`. If `"021"` violates the grammar, return a concrete error:

```text
CONFIGURATION_INVALID
field: requiredJavaVersion
reason: INVALID_VERSION_SYNTAX
provided: 021
expected: Java Runtime.Version string (for example 21 or 21.0.2)
```

This is an **example application error format**, not built-in JDK exception text. Because the value is short and non-sensitive, it can be logged for debugging if security policy allows; for arbitrary user input, bound length and strip control characters before logging.

**Do not** silently turn `"021"` into `"21"` without agreement. A CI job may need to catch data errors rather than accidentally running the wrong runtime.

### 10.2. Validation Does Not Prove the JDK Release Actually Exists

`Runtime.Version.parse("99")` succeeds merely because the structure is a positive FEATURE number. It **does not download JDK 99**, does not check the filesystem, does not verify any vendor ships that build, and does not guarantee the application can run on that version.

To check the running runtime:

```java
Runtime.Version running = Runtime.version();
int currentFeature = running.feature();
```

This is an illustrative snippet inside a method. In CI toolchains, the runtime executing the tool may differ from the JDK building the project. Always verify the exact `java`, `javac`, and toolchain paths.

### 10.3. A Valid String Can Still Fail the Minimum Version

If policy requires Java FEATURE at least 21:

```java
Runtime.Version parsed = Runtime.Version.parse(raw);
if (parsed.feature() < 21) {
    throw new IllegalArgumentException(
            "Java feature level is below required 21");
}
```

This is an illustrative snippet inside a method, assuming `raw` is non-null and grammatically valid. The exception here is **thrown by the application itself**, not a parse failure.

Do not misreport an application-thrown `IllegalArgumentException` from minimum-version policy as "malformed string structure." Use distinct error codes such as `INVALID_VERSION_SYNTAX` and `MINIMUM_FEATURE_NOT_MET`.

### 10.4. Banning Pre-Release/EA in Production

`21-ea+28` is a valid version string. However, if production only allows GA:

```java
Runtime.Version parsed = Runtime.Version.parse(raw);
if (parsed.pre().isPresent()) {
    throw new IllegalArgumentException(
            "Pre-release runtime is not allowed");
}
```

This is a dedicated business check; do not alter `Runtime.Version.parse` to reject valid `PRE`. Nor does `pre().isEmpty()` prove the vendor still supports that version; cross-check patch and release policies.

### 10.5. Build/Optional Metadata Is Not a Version Security Score

`21.0.2+13-LTS` has `BUILD=13` and `OPT=LTS`. Do not treat:
- `BUILD 13` as PATCH 13.
- `-LTS` as a security certificate.
- Two versions with the same FEATURE as guaranteed to have the same patch level.
- A runtime with a higher FEATURE as always better supported by the organization.

Version metadata helps identify a build, yet compliance workflows also require vendor, security updates, release schedules, and support policies.

### 10.6. If Fallback Is Accepted, Make It Explicit

A content preview screen might be permitted to fall back to a default version. In that case, record both fields:

```text
requested_version: "21.0.0"
validation_result: INVALID_VERSION_SYNTAX
effective_version: "21"
fallback_reason: "Invalid input; using configured default"
```

This illustrates a product contract. If fallback affects JDK installation, compilation, security checks, or critical operational settings, you should generally **REJECT** rather than silently swapping versions.

## 11. When Should You Not Catch IllegalArgumentException?

### 11.1. Do Not Catch Too Broadly Around a Large Block

Example:

```java
try {
    configureDatabase();
    Runtime.Version version = Runtime.Version.parse(raw);
    deployApplication(version);
} catch (IllegalArgumentException ex) {
    report("Invalid JDK version");
}
```

This is **non-standalone pseudocode** with undefined helper methods. An `IllegalArgumentException` from `configureDatabase` or `deployApplication` could be misattributed as a version error. Instead, **narrow the try/catch strictly around `Runtime.Version.parse(raw)`**, and perform subsequent steps in a separate scope.

### 11.2. Do Not Catch NullPointerException Application-Wide to "Fix Input"

Even though `Runtime.Version.parse(null)` throws `NullPointerException`, do not write:

```java
try {
    // A large processing flow...
} catch (NullPointerException ex) {
    // Treat every failure as a missing version.
}
```

This masks programming bugs in unrelated places. Check `raw == null` at the input boundary with error code `NULL_INPUT`. If you genuinely catch `NullPointerException` around a single call, keep the scope tight and contextualized.

### 11.3. Do Not Use Parse Exceptions to Replace Business Policy

A valid string below the minimum version is a **policy failure**, not a parse failure. A valid string with unapproved vendor metadata also needs handling under its own rule.

Separate the layers:
- **Input validation:** null, empty, whitespace.
- **Java grammar parse:** `Runtime.Version.parse`.
- **Runtime compatibility:** feature, pre-release, class-file format, API availability.
- **Operations/compliance:** vendor, update/patch, support schedule, and patches.

Each layer should have clear error codes to help users fix the exact root cause.

## 12. Frequently Asked Questions

### 12.1. Does `catch(IllegalArgumentException)` Catch `NumberFormatException`?

**Yes.** `NumberFormatException` extends `IllegalArgumentException`. If you want a specific "component too large" message, put `catch(NumberFormatException)` before `catch(IllegalArgumentException)`. If you only want one "invalid version" message, a single `IllegalArgumentException` branch may suffice.

### 12.2. Does `Runtime.Version.parse(null)` Return `Optional.empty()`?

**No.** The method returns `Runtime.Version` directly on success, and throws `NullPointerException` for null. To make an API non-throwing at a boundary, write a wrapper returning `Optional`, `Either`, or a result object per your design.

### 12.3. Does `Runtime.Version.parse("21.0.0")` Automatically Convert to `21`?

**No.** `$VNUM` forbids trailing 0 components; the parser throws `IllegalArgumentException`. Do not silently "fix" this error by stripping trailing zeros.

### 12.4. Can You Extract `FEATURE` Alone Using `input.split("\\.")[0]`?

You should not use that as a valid version checker. On `21-ea`, the first token also contains `-ea`, and on invalid inputs you might extract a number while ignoring errors later in the string. Parse the whole string first, then call `feature()`.

### 12.5. Can You Use `try/catch` to Guess Whether a Distributor Released a JDK?

No. Parsing only checks grammar and integer bounds. To verify an actual build exists, rely on vendor-published release feeds or installed JDK runtimes.

### 12.6. Can You Call `System.getProperty("java.version")` and Parse It?

You can, though you should distinguish the system property's value from `Runtime.version()`. `Runtime.version()` is the direct API for obtaining the current JVM's version object. Some distributions may format the `java.version` property shorter than the full version string containing BUILD/OPT.

### 12.7. Once Parsed Validly, Can You Compare Versions as Strings?

You shouldn't. `"21.0.10"` comes after `"21.0.9"` numerically, yet `String.compareTo` compares character by character. Use `Runtime.Version.compareTo`, and consider `compareToIgnoreOptional` if optional metadata should be ignored.

### 12.8. Could `NumberFormatException` Come from My Policy Code Instead of the Parser?

Yes, if you also call `Integer.parseInt` or custom parsers. Therefore, only catch `NumberFormatException` tightly around `Runtime.Version.parse` in this validation section so the cause is unambiguous. Do not wrap a long block with multiple numeric conversions and blame everything on JDK version errors.

## 13. Exercises with Answers

### Exercise 1 — Looking Up Exceptions

```java
Runtime.Version.parse("21.0.0");
```

**Answer:** `IllegalArgumentException` because `$VNUM` has a trailing 0 component. Do not normalize the input automatically.

### Exercise 2 — Distinguishing Middle Zeros

Is `Runtime.Version.parse("21.0.2")` valid? What do the getters return?

**Answer:** Yes. `feature() == 21`, `interim() == 0`, `update() == 2`, and `patch() == 0`. The middle 0 is required to represent UPDATE=2.

### Exercise 3 — Leading Zero in FEATURE

Is `Runtime.Version.parse("021")` valid, even though `Integer.parseInt("021") == 21`?

**Answer:** No. JDK grammar forbids leading zeros. `Integer.parseInt` is not equivalent to the version parser.

### Exercise 4 — Leading Zero in BUILD

Is `Runtime.Version.parse("21.0.2+03")` valid?

**Answer:** No. `BUILD` is a non-negative integer with no leading zeros allowed, except `0` itself. The parser rejects it.

### Exercise 5 — Overflow and Exception Hierarchy

What does `Runtime.Version.parse("2147483648")` throw? Will `catch(IllegalArgumentException)` catch it?

**Answer:** Throws `NumberFormatException` because the value exceeds `Integer.MAX_VALUE`. Yes, because `NumberFormatException` is a subclass of `IllegalArgumentException`.

### Exercise 6 — Null Argument

Does `Runtime.Version.parse(null)` enter `catch(IllegalArgumentException)`?

**Answer:** No. It throws `NullPointerException`, which is not a subtype of `IllegalArgumentException`. Handle null at the boundary.

### Exercise 7 — Valid String Content Yet Disallowed

`"21-ea+28"` parses successfully. Is it eligible for production deployment when policy bans EA?

**Answer:** No. The parser accepts valid grammar. Policy must check `pre().isPresent()` and reject pre-releases if required.

### Exercise 8 — Banner Is Not a Version

Why does `Runtime.Version.parse("openjdk version 21")` fail?

**Answer:** It is descriptive text, not a `$VSTR`. Obtain version strings via the proper API/source rather than capturing an entire banner.

### Exercise 9 — Result Object

In the lab, what error does `parseConfiguration(" 21 ")` return? Is it detected by the Java parser or by policy?

**Answer:** `SURROUNDING_WHITESPACE`. This is an **application-level choice**, returned before `Runtime.Version.parse` is called. Another application could permit `strip` if policy allows.

### Exercise 10 — Uninstalled vs. Unsupported Numbers

`Runtime.Version.parse("99")` succeeds; can you conclude JDK 99 is installed and receiving patches?

**Answer:** No. Parsing only proves the string is valid. Check actual installed JDKs, vendor, release notes, and support policies.

### Exercise 11 — Proper Catch Ordering

```java
try {
    Runtime.Version.parse(raw);
} catch (IllegalArgumentException ex) {
    // A
} catch (NumberFormatException ex) {
    // B
}
```

**Answer:** Does not compile because `NumberFormatException` is a subtype already caught by branch A. Reverse the order so the subclass comes before the superclass, or catch only `IllegalArgumentException` if differentiation is unnecessary.

### Exercise 12 — Checking Minimum Version

`Runtime.Version.parse("17")` is valid, yet the product requires FEATURE 21 or higher. How should this error be classified?

**Answer:** **`MINIMUM_FEATURE_NOT_MET`** or an equivalent policy code, not `INVALID_VERSION_SYNTAX`. Parsing succeeded.

### Exercise 13 — Preserving the Cause

Why use `new IllegalArgumentException("Invalid version: " + raw, ex)` when wrapping a parser error?

**Answer:** Preserves the original `cause`, useful for debugging and triage. Avoid logging overly long raw inputs or secrets in logs/exceptions without sanitization.

### Exercise 14 — Comparing After Parsing

Between `21.0.10` and `21.0.9`, which version is greater? Why not use `String.compareTo`?

**Answer:** `21.0.10` is greater under `Runtime.Version.compareTo` because UPDATE 10 is greater than UPDATE 9. String comparison checks characters and can yield the wrong order.

### Exercise 15 — Version Number vs. Build

For `21.0.2+13`, what is `patch()`? What is `build()`?

**Answer:** `patch() == 0`, `build().orElse(-1) == 13`. The `+` sign does not represent PATCH.

### Exercise 16 — Environment-Independent Unit Tests

Why is `assertEquals(21, Runtime.version().feature())` not portable?

**Answer:** Because the current JVM could be JDK 17, 21, 25, or newer. Unit tests for parsers should use fixtures like `Runtime.Version.parse("21.0.2")`; runtime compatibility tests should verify actual constraints like `feature() >= 17` if appropriate for supported environments.

## 14. Code Review Checklist

- [ ] Only call `Runtime.Version.parse` with a **version string**, not full CLI banners, URLs, or installer filenames.
- [ ] Use JEP 322 structure: FEATURE.INTERIM.UPDATE.PATCH; do not introduce deprecated accessor names in new code.
- [ ] Check for `null` before parsing if structured validation errors are desired.
- [ ] Decide explicitly whether `""`, blank, or leading/trailing whitespace are accepted.
- [ ] Use `Runtime.Version.parse` as the single parser for JDK grammar; do not split manually and pass invalid strings.
- [ ] Know that **middle** zeros are valid, whereas VNUM has no **trailing** 0 components.
- [ ] Reject leading zeros in numeric components or BUILD.
- [ ] Catch `NumberFormatException` **before** `IllegalArgumentException` if classifying overflow separately.
- [ ] Do not expect `catch(IllegalArgumentException)` to catch `NullPointerException`.
- [ ] Narrow the catch scope tightly around the parse call so exceptions from other application code are not masked.
- [ ] Do not rely on `getMessage()` text in tests or business logic.
- [ ] If wrapping errors, preserve `cause` and safely bounded input source context.
- [ ] Do not auto-correct grammatically invalid input into valid versions without an explicit policy.
- [ ] Do not treat parse success as a guarantee that a JDK exists, is installed, is supported, or is secure.
- [ ] Separate grammar validation from minimum FEATURE, EA/GA policy, vendor, and security updates.
- [ ] Use `compareTo` instead of comparing versions as text strings.
- [ ] Test positive fixtures, invalid syntax, overflow, null, and whitespace.
- [ ] Do not hardcode the exact running Runtime version in unit tests.
- [ ] Run `InvalidVersionLab.java` and verify all **27 lines of stdout**.

## 15. Conclusion

**`Runtime.Version.parse(String)` validates JDK version strings against modern grammar, not Java's installation or security status.** If the string is syntactically invalid, it throws `IllegalArgumentException`; if a numeric component or BUILD is too large for `Integer`, it throws `NumberFormatException` (a subclass of `IllegalArgumentException`); if the input is `null`, it throws `NullPointerException`.

When building APIs or CI/CD tools, handle null/blank separately, parse inside a narrow try/catch scope, return structured error codes, avoid silently repairing malformed strings, and enforce operational policies **after parsing succeeds**. These principles apply well to modern JDKs and remain useful even as Java's release cadence evolves.

## Official Reference Documentation

- [Oracle Java SE 25 — Runtime.Version](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.Version.html): `$VNUM/$VSTR` grammar, `parse(String)`, `IllegalArgumentException`, `NumberFormatException`, `NullPointerException`, getters, and comparators.
- [OpenJDK JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322): Java 10 FEATURE.INTERIM.UPDATE.PATCH model and PRE/BUILD/OPT parts.
- [Oracle Java SE 25 — Runtime.version](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#version()): obtaining the version object of the running JVM.
- [Oracle Java SE 25 — IllegalArgumentException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IllegalArgumentException.html): exception for invalid arguments.
- [Oracle Java SE 25 — NumberFormatException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/NumberFormatException.html): numeric conversion error and inheritance relationship with `IllegalArgumentException`.
- [Oracle Java SE 25 — NullPointerException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/NullPointerException.html): null parameter case.
- [Oracle Java SE 25 — Runtime.Version.parse](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.Version.html#parse(java.lang.String)): direct reference for `parse` calls and exception conditions.