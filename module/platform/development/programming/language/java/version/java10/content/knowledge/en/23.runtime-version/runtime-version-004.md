# List of Numeric Version Components with `Runtime.Version.version()` (Java 10+)

## 1. Why Understand the "Numeric Components" of a Java Version?

When an application needs to log the JVM version, check the minimum Java version, or compare two releases, looking only at a string like `"21.0.1+12-LTS"` easily leads to mistakes. A version string has a **numeric part** and may have **early-access / build / additional identifier info**; not every character in the string is a version number.

Java provides the class `java.lang.Runtime.Version` to represent a version string of a Java SE implementation. The central method:

```java
public List<Integer> version()
```

returns **an unmodifiable list** of the integers appearing in the **version number** (`$VNUM`). This list:

- Has type `List<Integer>`.
- Contains **at least one element**: the `feature` number.
- Preserves the **left-to-right order** of the numeric components in `$VNUM`.
- Includes **middle 0s** if they are written in the version number.
- Does **not** automatically pad trailing 0s to make a four-element list.
- Does **not** contain `pre-release`, `build`, or `optional` parts.
- Does not allow adding, removing, or modifying elements through the returned list.

Example:

```java
Runtime.Version v = Runtime.Version.parse("21.0.1+12-LTS");
List<Integer> components = v.version();

System.out.println(components); // [21, 0, 1]
System.out.println(v.feature()); // 21
System.out.println(v.update());  // 1
```

The illustrative snippet requires `import java.util.List;`. The substring `+12-LTS` carries build/optional data, yet it **does not appear in `components`**.

This lesson sits in the **`Runtime.Version`** context of the Java 10 module. `Runtime.Version` first appeared in Java 9; the **`feature / interim / update / patch`** component naming model was adjusted by **Java 10's JEP 322**, and the APIs described below still apply in modern Java. This lesson does **not** use the deprecated legacy accessor names such as `major()`, `minor()`, or `security()`.

## 2. Learning Outcomes

After studying this lesson, you will be able to:

1. Read the return type and contract of `Runtime.Version.version()` accurately.
2. Distinguish `version string`, `version number`, and `List<Integer>`.
3. Interpret the four primary positions: `FEATURE`, `INTERIM`, `UPDATE`, and `PATCH`.
4. Understand why `"21.0.1"` produces `[21, 0, 1]` rather than `[21, 0, 1, 0]`.
5. Know that **middle** zeros are valid, whereas **trailing** zeros in a version number are invalid.
6. Use `feature()`, `interim()`, `update()`, and `patch()` to read named components with a default value of 0 when absent.
7. Iterate over the numeric list and check `size()` to avoid `IndexOutOfBoundsException`.
8. Understand that the list is **unmodifiable**, not a list for editing a version.
9. Distinguish `pre()`, `build()`, and `optional()` information from the numeric part.
10. Compare versions properly with `compareTo` instead of lexicographical string comparison.
11. Understand the difference between comparing **only the numeric part** and comparing **the entire Runtime.Version**.
12. Use `Runtime.version()` to observe the current JVM while testing with `Runtime.Version.parse(...)` on fixed strings.
13. Avoid assuming every Java version string has exactly four numbers or every digit carries the same meaning.
14. Recognize invalid version strings, limits of version gating, and pitfalls when using build metadata.
15. Run a Java 17+ program verifying all the cases above.

## 3. Distinguishing Version String and Version Number

A version string can consist of:

```text
21.0.1+12-LTS
│────┘│  └─ optional build information: LTS
│     └──── build number: 12
└────────── version number ($VNUM): 21.0.1
```

For the example above:

- `$VNUM`: `21.0.1`.
- Numeric components: `21`, `0`, `1`.
- `build()`: `Optional.of(12)`.
- `optional()`: `Optional.of("LTS")`.
- `pre()`: `Optional.empty()`.

`version()` only returns **`[21, 0, 1]`**. Although build number 12 is a number, it is **not a component of the version number**; it belongs to the separate build information part of the version string.

Another form:

```text
21-ea+7
│  │  └─ build = 7
│  └──── pre-release = ea
└─────── version number = 21
```

That is:

```java
var early = Runtime.Version.parse("21-ea+7");

System.out.println(early.version()); // [21]
System.out.println(early.pre().orElse("none")); // ea
System.out.println(early.build().orElse(-1));   // 7
```

The numeric list has only **one** element, even though the string ends with the number `7` in the build part.

**Rule:** do not "extract all digits with a regex" and call that the list of numeric components; `$VNUM` syntax and suffixes have distinct semantics.

## 4. The `version()` Contract: Ordered and Unmodifiable List

Signature in the Javadoc:

```java
public List<Integer> version()
```

Two important guarantees:

1. Returns an **unmodifiable** `List`.
2. The `List` **always contains at least one element** corresponding to the `feature version number`.

Example:

```java
Runtime.Version parsed = Runtime.Version.parse("17.0.8");
List<Integer> numbers = parsed.version();

System.out.println(numbers);        // [17, 0, 8]
System.out.println(numbers.size()); // 3
System.out.println(numbers.get(0)); // 17
System.out.println(numbers.get(2)); // 8
```

`List<Integer>` differs from `int[]`: call `numbers.get(0)` to access an element, not `numbers[0]`. Elements are boxed as `Integer`; when used in arithmetic, Java can automatically unbox them to `int`.

### The List Disallows Adding or Replacing Elements

```java
var numbers = Runtime.Version.parse("21.0.1").version();

// numbers.add(2);    // UnsupportedOperationException
// numbers.set(0, 99); // UnsupportedOperationException
```

These lines are commented out because they **throw exceptions at runtime**, not Java syntax errors. The standalone program in section 16 tests and catches both exceptions to confirm the contract.

Do not rely on a specific `List` implementation class or the identity of the list. If a piece of logic truly needs a **mutable** list for separate manipulation:

```java
var copy = new java.util.ArrayList<Integer>(
        Runtime.Version.parse("21.0.1").version());

copy.add(99); // Only modifies the copy, not Runtime.Version
```

Editing the copy does not create a new `Runtime.Version` and does not alter the running Java version.

### Can You Always Call `get(0)`?

Yes. The list always has at least one element. However, you **must not** assume `get(1)`, `get(2)`, or `get(3)` are all valid: if the string is only `"21"`, the list has just one element.

## 5. Four Named Components: `FEATURE.INTERIM.UPDATE.PATCH`

Under the time-based release model from Java 10, the first four positions of a version number have names:

```text
$FEATURE.$INTERIM.$UPDATE.$PATCH
    21  .   0   .   1   .   2
     │      │       │       │
     └──────┼───────┼───────┼─ Feature: feature release cycle
            └───────┼───────┼─ Interim: interim release
                    └───────┼─ Update: bug/security fixes and updates
                            └─ Patch: emergency patch
```

The diagram explains positional names; it does not indicate whether version `21.0.1.2` is a specific official distribution.

| List Position | Named Accessor | Primary Meaning | If Position Is Absent |
| --- | --- | --- | --- |
| `get(0)` | `feature()` | Feature release counter | Cannot be absent |
| `get(1)` | `interim()` | Interim release counter | Returns `0` via accessor |
| `get(2)` | `update()` | Update release counter | Returns `0` via accessor |
| `get(3)` | `patch()` | Emergency patch release counter | Returns `0` via accessor |

Example:

```java
var v = Runtime.Version.parse("21.0.1");

System.out.println(v.feature()); // 21
System.out.println(v.interim()); // 0
System.out.println(v.update());  // 1
System.out.println(v.patch());   // 0
```

Here:

- `version()` returns `[21, 0, 1]` (**3 elements**).
- `patch()` returns 0 because the fourth component is **absent**.
- `v.version().get(3)` will throw `IndexOutOfBoundsException`.

The two access styles have different contracts:

- Want a **value by name** and accept 0 when missing → `feature()/interim()/update()/patch()`.
- Want to know **which components were explicitly written** in `$VNUM` → `version()` and `size()`.

### Current Meaning of `INTERIM`

Under Java's six-month release model, interim is typically 0, and this position is reserved for potential future model changes. Do not use `interim()` to guess a "minor version" in arbitrary software numbering or equate it with SemVer compatibility levels of application libraries.

### Why Not Use `major()/minor()/security()`?

These accessors exist for historical compatibility but were **deprecated** after Java 10 changed the positional naming interpretation. This lesson only teaches the recommended **`feature()/interim()/update()/patch()`** accessors, avoiding writing new code based on old names and unsuitable semantics.

## 6. Table of Examples: How Does a Version Number Produce a List?

| Parsed String | `version()` | `feature()` | `interim()` | `update()` | `patch()` |
| --- | --- | ---: | ---: | ---: | ---: |
| `10` | `[10]` | 10 | 0 | 0 | 0 |
| `17.0.8` | `[17, 0, 8]` | 17 | 0 | 8 | 0 |
| `21.0.1` | `[21, 0, 1]` | 21 | 0 | 1 | 0 |
| `21.0.0.1` | `[21, 0, 0, 1]` | 21 | 0 | 0 | 1 |
| `21.0.1.2.3` | `[21, 0, 1, 2, 3]` | 21 | 0 | 1 | 2 |
| `21-ea+7` | `[21]` | 21 | 0 | 0 | 0 |
| `21.0.1+12-LTS` | `[21, 0, 1]` | 21 | 0 | 1 | 0 |

The table contains **illustrative parsing data**, without asserting that all those strings are names of officially released GA JDKs.

Specifically:

- `"10"` → one element, **not** `[10, 0, 0, 0]`.
- `"21.0.1"` → three elements, **not** four.
- `"21.0.0.1"` → retains the two intermediate zeros.
- `"21.0.1.2.3"` → **five elements**; the fifth element has distributor-defined meaning and must not be folded into `patch()`.
- `"21-ea+7"` → `pre` and `build` do not belong in the list.
- `"21.0.1+12-LTS"` → despite containing 12, the list has only three elements.

## 7. `$VNUM` Grammar: No Trailing Zeros

A version number is a sequence of non-negative integers separated by dots, with these constraints:

- The first element is **greater than 0**.
- Each element is either `0` or a positive integer **with no leading zeros**.
- **The last element must not be 0**.
- The list can be longer than four numbers; the first four have standard names, while later parts are reserved for downstream implementors.

Valid examples:

```text
10
17.0.8
21.0.1
21.0.0.1
21.0.1.2.3
```

Invalid examples:

```text
21.0         # ends with 0
17.0.0       # ends with 0
01           # first number has leading zero
21..1        # missing element between two dots
21.0.01      # element 01 has leading zero
```

**Why is `21.0.0.1` valid while `21.0.0` is not?** Because intermediate zeros indicate the exact position of the subsequent element. In `21.0.0.1`, the last element is `1`, not `0`. In `21.0.0`, the last element is 0, making it invalid under version-number syntax.

### Do Not Pad Missing Zeros Automatically

`version()` keeps **the elements represented in the string**. `patch() == 0` when absent does **not** mean there is a fourth element equal to 0 in the list. Do not write code like:

```java
var v = Runtime.Version.parse("21.0.1");

// Has 3 elements:
// v.version().get(3); // IndexOutOfBoundsException

int patch = v.patch(); // 0, valid
```

If you need a 4-number array to interface with an external schema, **you** can construct new data from the four named accessors. But distinguish that as an **application-normalized representation**, not the original `version()` content and not a valid version string if later joined into `"21.0.1.0"`.

## 8. What If There Are More Than Four Numeric Components?

JEP 322 defines the first four positions for the Java model, while **the fifth position onward** is left to distributors/downstream consumers.

Example:

```java
var v = Runtime.Version.parse("21.0.1.2.3");

System.out.println(v.version());        // [21, 0, 1, 2, 3]
System.out.println(v.version().size()); // 5
System.out.println(v.patch());          // 2
System.out.println(v.version().get(4)); // 3
```

The fifth element has index 4, **not** the value returned from `patch()`. The exact meaning of `3` is defined by the distribution; there is no universal rule that "it is always a hotfix" across all JDKs.

How to handle this in software:

- To know the Java feature/update/patch → use the named accessors.
- To store/display **the full numeric sequence** → use `version()`.
- For vendor-specific data at position 5 and beyond → only assign meaning after consulting the corresponding vendor's documentation.
- Do not write `if (list.size() == 4)` as a mandatory condition for every Java version.
- If your code only supports certain formats, check the input contract and report a clear error rather than silently dropping remaining parts.

## 9. `pre()`, `build()`, and `optional()` Are Separate Components

Beyond `$VNUM`, a version string can contain:

- **Pre-release identifier**: e.g., `ea` (early access).
- **Build number**: e.g., `+7` or `+12`.
- **Optional build information**: e.g., `-LTS` after an appropriate build part.

Current APIs:

| API | Return Type | Example |
| --- | --- | --- |
| `version()` | `List<Integer>` | `[21, 0, 1]` |
| `pre()` | `Optional<String>` | `Optional[ea]` or `Optional.empty` |
| `build()` | `Optional<Integer>` | `Optional[12]` or `Optional.empty` |
| `optional()` | `Optional<String>` | `Optional[LTS]` or `Optional.empty` |

Example:

```java
var ea = Runtime.Version.parse("21-ea+7");
System.out.println(ea.version());             // [21]
System.out.println(ea.pre().orElse("none"));   // ea
System.out.println(ea.build().orElse(-1));     // 7

var lts = Runtime.Version.parse("21.0.1+12-LTS");
System.out.println(lts.version());            // [21, 0, 1]
System.out.println(lts.pre().isEmpty());       // true
System.out.println(lts.build().orElse(-1));    // 12
System.out.println(lts.optional().orElse("none")); // LTS
```

**Do not concatenate numbers from `pre/build/optional` into `version()`.** That changes the semantics of the object. For example, `21-ea+7` is **not** the numeric sequence `[21, 7]`.

### `LTS` Info Is Not a Security Support Check Mechanism

The `optional()` string may contain distribution-identifying information such as `LTS`, but it does **not** by itself provide the maintenance schedule, support expiration date, or current vulnerability patch status of the JDK. Those details belong to the JDK vendor's policies and release channels.

## 10. Safe Reading: `List.get(index)` or Named Accessors?

### When You Need the Exact Sequence as Written

```java
Runtime.Version v = Runtime.Version.parse("21.0.1");
List<Integer> numbers = v.version();

for (int i = 0; i < numbers.size(); i++) {
    System.out.println(i + ": " + numbers.get(i));
}
```

Stdout:

```text
0: 21
1: 0
2: 1
```

Using the loop `i < numbers.size()` never goes out of bounds, whether the sequence has 1, 3, 4, or 5 elements. Java 10 introduced `var`, yet using the explicit `List<Integer>` type in the example is also completely valid in modern versions.

### When You Need One of the Four Main Roles

```java
Runtime.Version v = Runtime.Version.parse("21.0.1");

int feature = v.feature();
int update = v.update();
int patch = v.patch();

System.out.println(feature); // 21
System.out.println(update);  // 1
System.out.println(patch);   // 0
```

Thanks to the named accessors, the code does not need to manually handle the missing 4th component.

### If Business Logic Needs to Know "Was Patch Explicitly Written?"

`v.patch() == 0` cannot tell whether the fourth position **appeared explicitly**. Under a valid `$VNUM` format, the last element cannot be 0, so metadata checks should rely on **presence**:

```java
boolean hasExplicitFourthComponent =
        v.version().size() >= 4;
```

Whereas if you only need the patch **value**, use `patch()`.

### Do Not Access Fixed Indices When the List Is Not Long Enough

```java
var shortVersion = Runtime.Version.parse("10");

// shortVersion.version().get(2); // Throws IndexOutOfBoundsException
int update = shortVersion.update(); // 0
```

This is a common error if you assume a version number always consists of four parts.

## 11. Comparing Versions: Why Not Compare Strings Directly?

Lexicographical string comparison is not equivalent to numeric comparison:

```text
"21.0.9"
"21.0.10"
```

When comparing by characters, `'9'` is evaluated after `'1'` at the corresponding position; arithmetically, however, 9 is **less than** 10.

Use `Runtime.Version.compareTo`:

```java
var a = Runtime.Version.parse("21.0.9");
var b = Runtime.Version.parse("21.0.10");

System.out.println(a.compareTo(b) < 0); // true
```

The Javadoc describes version comparison in the following order:

1. Sequence of **numeric components**.
2. `pre-release` identifier.
3. `build` number.
4. `optional` information, unless using a method that explicitly ignores it.

Numbers are compared **by integer value**, left to right. If one sequence is shorter than another, the missing trailing elements of the shorter sequence are considered smaller than the corresponding elements of the longer sequence in comparison.

### Early-Release Example

```java
var preview = Runtime.Version.parse("21-ea+7");
var release = Runtime.Version.parse("21");

System.out.println(preview.version()); // [21]
System.out.println(release.version()); // [21]
System.out.println(preview.compareTo(release) < 0); // true
```

Even though the **numeric lists are identical**, the `pre-release` version sorts before the version without `pre-release` when comparing the full versions via the API.

**Do not compare `version().equals(...)` to conclude two Runtime.Versions are wholly equivalent.**

## 12. `compareToIgnoreOptional` and `equalsIgnoreOptional`

Optional build metadata can cause two objects with the same numeric sequence and build number to be distinguished by `compareTo`.

```java
var a = Runtime.Version.parse("21.0.1+12");
var b = Runtime.Version.parse("21.0.1+12-LTS");

System.out.println(a.version().equals(b.version())); // true
System.out.println(a.compareTo(b) < 0);              // true
System.out.println(a.compareToIgnoreOptional(b));    // 0
System.out.println(a.equalsIgnoreOptional(b));       // true
```

Meaning:

- `version()` for both objects is `[21, 0, 1]`.
- `compareTo` factors in `optional` and can therefore yield a non-zero result.
- `compareToIgnoreOptional` **only ignores optional build information**; it does not mean ignoring `pre`, `build`, or numeric components.
- `equalsIgnoreOptional` should be used correspondingly if you match objects under the ignore-optional rule.

Do not combine sorting by `compareToIgnoreOptional` with an inconsistent equality standard if application requirements demand consistency. In particular, `TreeSet` and `TreeMap` use the comparator to decide which elements/keys are "equal" inside the sorted structure.

### When to Use Which Comparison?

- Want ordering of the **full** version string → `compareTo`.
- Want to disregard optional vendor information → `compareToIgnoreOptional`.
- Want to check if numeric parts have the same written list → `version().equals(...)`, though **only examining the numeric part**.
- Want an exact match of the parsed version string object → `equals(...)`.

State business requirements explicitly rather than assuming all notions of equality are the same.

## 13. `Runtime.version()`: Getting the Version of the Running JVM

So far the examples used `Runtime.Version.parse("...")`. When you need the version **of the actual runtime**:

```java
Runtime.Version running = Runtime.version();

System.out.println(running.version());
System.out.println(running.feature());
```

**There is no fixed stdout** for those two lines: machines using JDK 17, 21, 26, or another runtime may return different version numbers, including the distribution's update, build, and optional parts.

### Writing Tests Independent of the Learner's Installed JDK

Instead of:

```java
// Not recommended for portable unit tests:
// assertEquals(List.of(17, 0, 10), Runtime.version().version());
```

check an invariant guaranteed by the Javadoc:

```java
var running = Runtime.version();
var list = running.version();

boolean nonEmpty = !list.isEmpty();
boolean firstIsFeature = list.get(0) == running.feature();
```

When testing parsing logic, use **fixed** test strings:

```java
var parsed = Runtime.Version.parse("21.0.1");
boolean correct = parsed.version().equals(
        java.util.List.of(21, 0, 1));
```

Distinguish two goals:

- **Unit tests for version-parsing logic**: `parse(...)` with fixed input → deterministic result.
- **Integration tests observing the JVM**: `Runtime.version()` → real result depends on runtime; assert only the compatibility conditions the application requires.

### JVM Version Is Not Compiler Target

A program compiled with `javac --release 17` can still run on a newer JDK. `Runtime.version()` reports the **executing runtime**, rather than automatically reporting `17` just because you used `--release 17`.

Do not use `Runtime.version()` to infer the version of a library, a class file loaded from elsewhere, or the Java language version selected by a developer in their IDE.

## 14. Feature Version Checks: Necessary but Not Sufficient for All Compatibility Checks

A common need is checking a minimum Java feature level:

```java
boolean suitableFeature = Runtime.version().feature() >= 17;
```

This check is **a condition on the runtime feature number**, useful for displaying a message or choosing a runtime deployment branch.

However, understand that:

- It **does not replace** compiling the application for a matching `--release`.
- It does not automatically guarantee that every class, method, or library used by the code exists in the runtime.
- It does not guarantee the JDK has the latest security patches installed.
- It does not evaluate the vendor's support/LTS policy.
- If bytecode directly references an API absent on a lower runtime, the application can still fail with load/link errors before a check runs properly.
- An application supporting multiple Java feature levels needs a proper compilation, class-loading, and integration-testing strategy.

`feature()` is great for reading the feature number, not a catch-all tool for confirming system-wide compatibility.

### When Handling a Specific Update

`Runtime.Version.parse("17.0.12").update()` returns 12. Yet checking a minimum update level may also require considering patch, vendor, release date, and product policy. Avoid hardcoding a string check like `"17.0.12"` if runtimes with additional build/optional suffixes are still acceptable to the application.

## 15. Do Not Split a Version String with `split("\\.")` and Guess

An error-prone approach:

```java
String text = "21.0.1+12-LTS";
// String[] parts = text.split("\\.");
// parts[2] == "1+12-LTS", NOT a pure integer!
```

The `+12-LTS` suffix sits next to the last numeric component, so `Integer.parseInt(parts[2])` will throw `NumberFormatException`. Furthermore, the number of elements can be 1, 3, 4, 5..., and the grammar forbids trailing zeros.

**Instead:**

```java
Runtime.Version parsed = Runtime.Version.parse(text);
List<Integer> parts = parsed.version();
```

The `parse` Javadoc performs official version string syntax checking. Calling `Integer.parseInt` token by token or writing a custom regex should not replace the standard API when handling **Java SE Platform version strings**.

### Distinguishing from Library Semantic Versioning

`Runtime.Version` represents **Java SE Platform implementation version strings** per Java grammar, not a general SemVer parser for arbitrary libraries like `1.2.3-alpha.1+meta`. Despite surface similarities with dots and suffixes, rules can differ—especially regarding build metadata comparison or component definitions.

If handling versions of other products (Maven packages, REST APIs, package.json), follow that product's own specification; do not automatically apply `Runtime.Version.parse` to all version string styles.

## 16. Standalone Java 17+ Program for Verification

Create the file **`RuntimeVersionComponentsDemo.java`**:

```java
import java.util.List;

public class RuntimeVersionComponentsDemo {
    static Runtime.Version parse(String text) {
        return Runtime.Version.parse(text);
    }

    static boolean rejects(String text) {
        try {
            parse(text);
            return false;
        } catch (IllegalArgumentException expected) {
            return true;
        }
    }

    public static void main(String[] args) {
        var ten = parse("10");
        var update = parse("21.0.1");
        var patched = parse("21.0.0.1");
        var extended = parse("21.0.1.2.3");
        var early = parse("21-ea+7");
        var vendor = parse("21.0.1+12-LTS");

        System.out.println("tenList=" + ten.version());
        System.out.println("updateList=" + update.version());
        System.out.println("patchedList=" + patched.version());
        System.out.println("extendedList=" + extended.version());
        System.out.println("updateListSize=" + update.version().size());
        System.out.println("firstComponent=" + update.version().get(0));
        System.out.println("namedUpdate="
                + update.feature() + "/" + update.interim()
                + "/" + update.update() + "/" + update.patch());
        System.out.println("namedTen="
                + ten.feature() + "/" + ten.interim()
                + "/" + ten.update() + "/" + ten.patch());
        System.out.println("namedPatched="
                + patched.feature() + "/" + patched.interim()
                + "/" + patched.update() + "/" + patched.patch());
        System.out.println("fifthComponent=" + extended.version().get(4));

        System.out.println("earlyList=" + early.version());
        System.out.println("earlyPre=" + early.pre().orElse("none"));
        System.out.println("earlyBuild=" + early.build().orElse(-1));
        System.out.println("vendorList=" + vendor.version());
        System.out.println("vendorBuild=" + vendor.build().orElse(-1));
        System.out.println("vendorOptional="
                + vendor.optional().orElse("none"));
        System.out.println("sameNumericList="
                + update.version().equals(vendor.version()));
        System.out.println("wholeVersionEqual="
                + update.equals(vendor));

        boolean addBlocked = false;
        boolean setBlocked = false;
        try {
            update.version().add(99);
        } catch (UnsupportedOperationException expected) {
            addBlocked = true;
        }
        try {
            update.version().set(0, 99);
        } catch (UnsupportedOperationException expected) {
            setBlocked = true;
        }
        System.out.println("addBlocked=" + addBlocked);
        System.out.println("setBlocked=" + setBlocked);

        boolean shortIndexBlocked = false;
        try {
            ten.version().get(1);
        } catch (IndexOutOfBoundsException expected) {
            shortIndexBlocked = true;
        }
        System.out.println("shortIndexBlocked=" + shortIndexBlocked);
        System.out.println("internalZerosAllowed="
                + patched.version().equals(List.of(21, 0, 0, 1)));

        String[] invalid = {"21.0", "17.0.0", "01", "21..1", "21.0.01"};
        int invalidCount = 0;
        for (var text : invalid) {
            if (rejects(text)) {
                invalidCount++;
            }
        }
        System.out.println("invalidCount=" + invalidCount);
        System.out.println("numericOrdering="
                + (parse("21.0.9").compareTo(parse("21.0.10")) < 0));
        System.out.println("earlyBeforeGA="
                + (early.compareTo(parse("21")) < 0));

        var baseBuild = parse("21.0.1+12");
        System.out.println("optionalAffectsCompare="
                + (baseBuild.compareTo(vendor) < 0));
        System.out.println("ignoreOptionalCompare="
                + (baseBuild.compareToIgnoreOptional(vendor) == 0));
        System.out.println("ignoreOptionalEquals="
                + baseBuild.equalsIgnoreOptional(vendor));

        System.out.println("featureThresholdTrue="
                + (parse("17.0.12").feature() >= 17));
        System.out.println("featureThresholdFalse="
                + (parse("11").feature() >= 17));
        var running = Runtime.version();
        System.out.println("runtimeNonEmpty="
                + !running.version().isEmpty());
        System.out.println("runtimeFirstEqualsFeature="
                + (running.version().get(0) == running.feature()));
        System.out.println("vendorText=" + vendor.toString());
    }
}
```

Compile and run commands:

```bash
javac --release 17 -encoding UTF-8 RuntimeVersionComponentsDemo.java
java RuntimeVersionComponentsDemo
```

**Exact stdout:**

```text
tenList=[10]
updateList=[21, 0, 1]
patchedList=[21, 0, 0, 1]
extendedList=[21, 0, 1, 2, 3]
updateListSize=3
firstComponent=21
namedUpdate=21/0/1/0
namedTen=10/0/0/0
namedPatched=21/0/0/1
fifthComponent=3
earlyList=[21]
earlyPre=ea
earlyBuild=7
vendorList=[21, 0, 1]
vendorBuild=12
vendorOptional=LTS
sameNumericList=true
wholeVersionEqual=false
addBlocked=true
setBlocked=true
shortIndexBlocked=true
internalZerosAllowed=true
invalidCount=5
numericOrdering=true
earlyBeforeGA=true
optionalAffectsCompare=true
ignoreOptionalCompare=true
ignoreOptionalEquals=true
featureThresholdTrue=true
featureThresholdFalse=false
runtimeNonEmpty=true
runtimeFirstEqualsFeature=true
vendorText=21.0.1+12-LTS
```

### Analysis of the Program's Result Groups

**Group 1 — numeric list and positions:**

- `tenList=[10]`: only one numeric component.
- `updateList=[21, 0, 1]`: has three components, without padding a trailing `0`.
- `patchedList=[21, 0, 0, 1]`: two middle zeros are preserved.
- `extendedList=[21, 0, 1, 2, 3]`: has a fifth component, so `fifthComponent=3`.
- `namedUpdate=21/0/1/0` and `namedTen=10/0/0/0`: named accessors return 0 when the corresponding component is absent.

**Group 2 — difference between numbers and metadata:**

- `earlyList=[21]`, `earlyPre=ea`, `earlyBuild=7`: pre-release and build do not go into the numeric list.
- `vendorList=[21, 0, 1]`, `vendorBuild=12`, `vendorOptional=LTS`: both build 12 and LTS sit outside the list.
- `sameNumericList=true` yet `wholeVersionEqual=false`: having the same numeric sequence does **not** mean the entire version string is the same.

**Group 3 — immutability and indexing:**

- `addBlocked=true` and `setBlocked=true`: the `version()` list cannot be mutated through the `List` API.
- `shortIndexBlocked=true`: `get(1)` on a version with only `[10]` is invalid.
- `internalZerosAllowed=true`: `21.0.0.1` remains a valid version number.

**Group 4 — validity and comparison:**

- `invalidCount=5` confirms five strings are rejected under no-trailing-zero / no-leading-zero and valid-dot rules.
- `numericOrdering=true`: `21.0.9` is less than `21.0.10` numerically.
- `earlyBeforeGA=true`: `21-ea+7` sorts before `21` even though both have `version() = [21]`.
- `optionalAffectsCompare=true`, `ignoreOptionalCompare=true`, `ignoreOptionalEquals=true`: only the requested comparison ignores optional metadata.

**Group 5 — feature check and runtime observation:**

- `featureThresholdTrue=true` for `17.0.12` and `featureThresholdFalse=false` for `11` illustrate the minimum feature condition.
- `runtimeNonEmpty=true` and `runtimeFirstEqualsFeature=true` rely on API invariants without guessing what the current version is.
- `vendorText=21.0.1+12-LTS` shows that `toString()` represents **the entire version string**, not just the numbers.

The program does not depend on time, OS, locale, file contents, or the JVM version used to run it, aside from needing Java 17+ to compile the syntax in the example.

## 17. Common Errors and How to Fix Them

### Error A: Thinking `version()` Always Has Four Elements

```java
var v = Runtime.Version.parse("21");
int patch = v.version().get(3); // IndexOutOfBoundsException
```

**Fix:** `v.patch()` if you need the default 0 patch value, or check `size()` before reading an index.

### Error B: Appending Zeros to the List and Calling It the Original Version Number

`[21, 0, 1]` differs from `[21, 0, 1, 0]` in length. `"21.0.1.0"` is also **invalid** syntactically due to the trailing zero.

**Fix:** keep the original list intact; if an internal schema needs four numbers, build a new representation from the accessors and explicitly mark it as normalized data.

### Error C: Mistaking the Build Number for the Fourth Element

`21.0.1+12` has `version()=[21,0,1]` and `build()=12`, **not** `patch()=12`.

**Fix:** read `build()` separately via `Optional<Integer>`.

### Error D: Thinking `21-ea+7` Contains Two Version Numbers `21` and `7`

`7` is the build number, not a VNUM component. **Fix:** distinguish `version()` and `build()`.

### Error E: Mutating the List to Change the Current Java Version

`Runtime.Version.version()` returns an unmodifiable list; `add`/`set`/`remove` are unsupported.

**Fix:** treat `Runtime.Version` as a descriptive value. If you need a temporary mutable list, copy it with `new ArrayList<>(v.version())`; do not use the copy thinking you modified the Runtime.

### Error F: Comparing `"21.0.9"` and `"21.0.10"` Lexicographically

Lexicographical comparison can be numerically wrong. **Fix:** use `Runtime.Version.compareTo`, not `String.compareTo`.

### Error G: Comparing `version()` Equality and Claiming Two JDKs Are Identical

`21-ea+7` and `21` have identical numeric lists but different pre-release states.

**Fix:** use `Runtime.Version.equals` or `compareTo` when the full version string must be considered.

### Error H: Confusing `compareToIgnoreOptional` with Ignoring All Suffixes

This method only ignores **optional build information**, not `pre`, `build`, or numeric components.

**Fix:** read the contract carefully and use `equalsIgnoreOptional` correspondingly.

### Error I: Calling `get(4)` and Always Interpreting It as a Patch Number

Positions 5 onward are reserved for downstream implementors, with no universal application semantics.

**Fix:** interpret them only according to the specific distribution's documentation.

### Error J: Reading `Runtime.version()` and Asserting a Fixed JDK in a Unit Test

When run on a different JDK, the test will fail despite correct logic. **Fix:** `Runtime.Version.parse("21.0.1")` for deterministic tests; `Runtime.version()` for integration/environment telemetry.

### Error K: Using Old Accessor Names with Old Semantics

`major()/minor()/security()` are legacy accessors deprecated after JEP 322; do not use them in new code.

**Fix:** `feature()/interim()/update()/patch()`.

### Error L: Assuming `feature() >= 17` Proves Full Application Compatibility

The feature condition does not check compile target, class loading, actual APIs, dependencies, or security patch status.

**Fix:** combine `--release`, toolchain, integration tests, and dependency/runtime policies.

### Error M: Using `Runtime.Version` to Parse All Software Versions

The Java version string specification is not necessarily compatible with SemVer or custom library formats.

**Fix:** use parsers matching each domain's specification.

### Error N: Failing to Handle Invalid Version Input

`Runtime.Version.parse("21.0")` throws `IllegalArgumentException`; it does not strip the trailing zero to help you out.

**Fix:** validate input and handle parse errors clearly. Do not silently alter strings if a malformed version code is an error that should be reported.

## 18. Checklist for Reading Numeric Components in Production Software

1. **Is the data source a Java version or another library's version?** Use the right parser.
2. **Do you need the running Java or a hypothetical string?** `Runtime.version()` vs `Runtime.Version.parse`.
3. **Have you distinguished `$VNUM` from `pre/build/optional`?**
4. **Are you assuming a fixed four numbers?** `version().size()` can differ from 4.
5. **Are you using `get(0)` properly and checking indices 1+?**
6. **Do you remember that a version without patch returns 0 via the accessor while the list contains no patch element?**
7. **Do you preserve intermediate zeros when recording version numbers?**
8. **Do you avoid appending trailing zeros to version strings?**
9. **Are you using `feature()/interim()/update()/patch()` instead of deprecated accessors?**
10. **Do you allow a fifth component per vendor policy?**
11. **Do you avoid mutating the unmodifiable list?**
12. **Do you compare numbers with `compareTo` instead of string comparison?**
13. **Do you account for pre-release in compatibility conditions?**
14. **Do you know exactly when to ignore optional build info during comparisons?**
15. **Do you use `Runtime.Version.equals` when full identity is needed?**
16. **Do you use `Runtime.version()` for observational data without hardcoding host-version expectations in tests?**
17. **Do you validate parse errors and bound input size from untrusted sources?**
18. **Do you keep the feature number separate from security/LTS/compatibility claims?**
19. **Do you present distribution build version metadata accurately?**
20. **Do you test short, update, patch, pre-release, build, optional, extra, and invalid cases?**

## 19. Exercises and Answers

**Question 1.** What list does `Runtime.Version.parse("21.0.1").version()` return?

**Question 2.** What is the Java type of the `version()` list, and can `set(0, ...)` be called on it?

**Question 3.** How many elements does `Runtime.Version.parse("10").version()` have? What is `patch()`?

**Question 4.** Why is `Runtime.Version.parse("17.0.0")` invalid while `Runtime.Version.parse("21.0.0.1")` is valid?

**Question 5.** How many components does `21.0.1.2.3` have? Which number does `patch()` return?

**Question 6.** For `21-ea+7`, what do `version()`, `pre()`, and `build()` mean?

**Question 7.** Does `21.0.1+12-LTS` include `12` in the numeric list?

**Question 8.** If you only need the minimum Java feature number, should you pick `version().get(0)` or `feature()`?

**Question 9.** If you need the order between `21.0.9` and `21.0.10`, should you use `String.compareTo` or `Runtime.Version.compareTo`?

**Question 10.** Do `21-ea+7` and `21` have the same `version()`? Are they equivalent as whole versions?

**Question 11.** Does `compareToIgnoreOptional` ignore pre-release and build number?

**Question 12.** Does `Runtime.version()` always return `[17]` if the class was compiled with `--release 17`?

**Question 13.** Does `feature() >= 21` guarantee all APIs and dependencies in the program are compatible?

**Question 14.** Why shouldn't `Runtime.Version` be used as a SemVer parser for arbitrary libraries?

**Question 15.** Given `Runtime.Version.parse("21.0.1")`, what do calling `version().get(3)` and `patch()` return?

**Question 16.** In what case can `equalsIgnoreOptional` and `equals` differ?

**Question 17.** Does the fifth element of `21.0.1.2.3` have a fixed meaning across all JDKs?

**Question 18.** When testing the correctness of `version()`, should you rely on self-parsed strings or the real JVM's value?

**Answers:**

1. `[21, 0, 1]`.
2. An unmodifiable `List<Integer>`; `set` causes `UnsupportedOperationException`.
3. One element `[10]`; `patch() == 0` because the patch component is absent.
4. **Trailing** zeros are forbidden; **middle** zeros are allowed when followed by a non-zero element.
5. Five elements; `patch() == 2`, while `3` is the fifth element.
6. `version()=[21]`, `pre()=ea`, `build()=7`; `ea` and `7` do not belong to VNUM.
7. No; the list is `[21,0,1]`, and build is 12.
8. Both give the first number, but `feature()` expresses intent clearly and does not rely on an index.
9. `Runtime.Version.compareTo` because it compares numerically, not by character.
10. Same `[21]` list, but different pre-release state; not wholly equivalent.
11. No. It only ignores optional build information.
12. No. `Runtime.version()` reflects the **running JVM**.
13. No; you also need to check compile target, APIs, runtime, dependencies, and support.
14. Because each system has its own version grammar and comparison rules.
15. `get(3)` throws `IndexOutOfBoundsException`; `patch()` returns `0`.
16. When differing only in optional build metadata, e.g., `21.0.1+12` and `21.0.1+12-LTS`.
17. No; positions from the fifth onward are left to downstream implementations.
18. Use `Runtime.Version.parse` on fixed strings for deterministic tests; use `Runtime.version()` for integration observation.

## 20. Summary and Official Sources (Still Applicable Knowledge)

- `Runtime.Version.version()` returns an **unmodifiable `List<Integer>`**, always containing at least one element.
- The list only contains numbers in **`$VNUM`**; it does **not** contain `pre`, `build`, or `optional`.
- The four standard positions are **`FEATURE.INTERIM.UPDATE.PATCH`**; use the named accessors `feature()/interim()/update()/patch()`.
- Version numbers **have no trailing zeros**. Middle zeros remain valid. The list does not pad out to four positions.
- Elements from the fifth onward may be defined by downstream implementors; do not assign universal meaning.
- `version()` cannot be mutated. If you need an application-owned mutable list, create a copy.
- `Runtime.Version.compareTo` compares numeric components and metadata per contract; do not replace it with string comparison.
- `Runtime.version()` retrieves the running JVM version; `Runtime.Version.parse` is suited for tests with fixed inputs.
- `Runtime.Version` dates from Java 9, component naming under JEP 322 was applied from Java 10 onward and remains current. Do not use deprecated legacy accessors.
- A version number alone does not provide security patch status, LTS policy, or application compatibility guarantees.

Official sources:

1. [Java SE 26 — `Runtime.Version`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.Version.html): `version()`, `parse`, the four numeric accessors, `pre/build/optional`, comparison, and unmodifiability.
2. [Java SE 26 — `Runtime.version()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html#version()): reading the version of the running JVM.
3. [Oracle Java SE 26 — Version-String Format](https://docs.oracle.com/en/java/javase/26/install/version-string-format.html): `$FEATURE.$INTERIM.$UPDATE.$PATCH` structure, no-trailing-zero rule, and update/patch positions.
4. [JEP 322 — Time-Based Release Versioning](https://cr.openjdk.org/~mr/jdk/jeps/322-time-based-release-versioning.html): time-based version number model, named accessors, and positions reserved for downstream implementors.
5. [Java SE 26 — `List`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html): index access and `UnsupportedOperationException` on mutating operations over unmodifiable lists.