# Exhaustiveness, boxing, unboxing, and null

Primitive type patterns extend Java's pattern matching to work with both primitive types and reference types. When testing a value with instanceof or case, Java can perform conversions between types if the conversion is safe and loses no information. Boxing, unboxing, conversion exactness checks, and null handling determine whether a value matches a pattern.

In JDK 26, this feature belongs to JEP 530 – Primitive Types in Patterns, instanceof, and switch (Fourth Preview). As of 2026-11-27, JDK 27 has reached GA, yet the feature remains in its fifth preview under JEP 532. Accordingly, the content below describes usage in JDK 26 and highlights the conditions that still need checking when moving to JDK 27. This is not yet a permanent language feature.

## 1. Feature scope and enabling preview

Java 26 permits using primitive types in patterns, in instanceof, and in switch selectors. Supported types include:

- Integral types: byte, short, char, int, long.
- Floating-point types: float, double.
- Logical type: boolean.

Primitive type patterns can be used at the top level and inside record patterns. instanceof can test conversions between primitive types and reference types, as well as between two primitive types. switch can accept new primitive types such as long, float, double, boolean, and their corresponding wrapper types.

Status distinction:

| Environment | JEP | Status |
|---|---|---|
| JDK 26 | JEP 530 | Fourth preview |
| JDK 27 | JEP 532 | Fifth preview, still in preview at time of writing |

Compile and run preview examples using the same JDK version. With JDK 26:

~~~powershell
javac --enable-preview --release 26 -d out src\Main.java
java --enable-preview -cp out Main
~~~

If moving to JDK 27, you must use the JDK 27 compiler and runtime and change the release to 27:

~~~powershell
javac --enable-preview --release 27 -d out src\Main.java
java --enable-preview -cp out Main
~~~

You cannot use JDK 27 with --release 26 to enable Java 26 preview. Preview flags are tied to the exact JDK version running the compiler and runtime. Already-standardized patterns on reference types remain ordinary Java language syntax; the primitive-type extensions in this lesson require preview flags.

## 2. Patterns match only when the conversion is exact

A pattern with a target type does not necessarily require the source type to be identical to the target type. Java evaluates a testing conversion from the source type to the type in the pattern. A conversion is considered exact if it loses no information and causes no exception. If the conversion is inexact, the pattern does not match.

This differs from regular casting. Numeric casts can truncate fractional parts, overflow range, or lose precision without throwing an exception. Pattern matching succeeds only if the value can convert while preserving all information.

Example:

~~~java
static void inspect(float value) {
    if (value instanceof float f) {
        System.out.println("float: " + f);
    }

    if (value instanceof double d) {
        System.out.println("double: " + d);
    }

    if (value instanceof int i) {
        System.out.println("exact int: " + i);
    }
}
~~~

With value = 1000.01f, the float f pattern matches because the types are the same. The double d pattern also matches because every float value can be represented exactly as a double. The int i pattern does not match because converting 1000.01f to 1000 would lose the fractional part.

With value = 1000.0f, the int i pattern can match because the converted value remains 1000. The fact that a numeric conversion can lose information in general does not mean every value fails; Java evaluates the actual value at runtime.

### Example of checking range before taking a narrower type

~~~java
static void inspectInt(int value) {
    if (value instanceof byte small) {
        // Executes only if value is within the byte range.
        System.out.println("byte: " + small);
    } else {
        System.out.println("Cannot convert to byte while preserving value");
    }
}
~~~

value = 42 matches byte small. value = 234 does not match because 234 cannot be represented as a byte without changing its value. The pattern both tests the condition and provides the variable small already typed as byte.

Do not use a cast (byte) value to replace this check if the requirement is to preserve the value. Casting turns 234 into a different byte value; the pattern succeeds only when the conversion is exact.

## 3. Boxing: from primitive values to reference type patterns

Boxing converts a primitive value into its corresponding wrapper object. In the testing context of pattern matching, Java can box and then perform a widening reference conversion to match a broader reference type.

~~~java
static void inspectPrimitive(int value) {
    if (value instanceof Integer boxed) {
        System.out.println("Integer: " + boxed);
    }

    if (value instanceof Number number) {
        System.out.println("Number: " + number);
    }

    if (value instanceof Object object) {
        System.out.println("Object: " + object);
    }
}
~~~

With value = 42, all three patterns match:

1. int is boxed into Integer, so the Integer boxed pattern matches.
2. The boxed value can undergo a widening reference conversion from Integer to Number.
3. The boxed value can also undergo a widening reference conversion to Object.

The pattern variable has the declared reference type. For instance, boxed has type Integer, and number has type Number. This is a conversion during pattern testing; it does not mean the source variable value changes type or is replaced.

Boxing in pattern matching can also incur wrapper object creation or retrieval overhead. Avoid using patterns for repeated boxing inside high-performance loops when unnecessary. Measure performance on real workloads and let the JVM optimize appropriate cases.

## 4. Unboxing: from wrappers or references to primitive types

Unboxing extracts the primitive value inside a wrapper. After unboxing, the testing conversion can continue with a widening primitive conversion if that conversion is permitted.

~~~java
static void inspectWrapper(Integer boxed) {
    if (boxed instanceof int value) {
        System.out.println("int: " + value);
    }

    if (boxed instanceof long wider) {
        System.out.println("long: " + wider);
    }

    if (boxed instanceof double decimal) {
        System.out.println("double: " + decimal);
    }
}
~~~

If boxed is Integer.valueOf(42), all three patterns match:

- Integer is unboxed to int.
- int undergoes an exact widening conversion to long.
- int undergoes an exact widening conversion to double.

The pattern variable receives the converted value and has the exact type of the pattern. For example, wider has type long, not Integer.

### The static source type still matters

If a value has static type Object, a primitive pattern may need a checked narrowing reference conversion to the corresponding wrapper, followed by unboxing:

~~~java
static void inspectObject(Object value) {
    if (value instanceof int number) {
        System.out.println("Integer value: " + number);
    }
}
~~~

When value refers to Integer.valueOf(42), the pattern matches. If it refers to Long.valueOf(42L), the int number pattern does not match: testing from Object to int does not invoke Number.intValue() and does not arbitrarily pick a wrapper to convert numbers.

Do not assume that any numeric wrapper can unbox and convert to any primitive. The testing context for reference types only permits specified conversion chains, such as unboxing followed by widening primitive conversion. A narrowing primitive conversion after unboxing is not automatically added. Consider the static source type and actual wrapper kind before choosing a pattern.

### Comparing target-type instanceof and pattern instanceof

The two forms below serve different purposes:

~~~java
int value = 100;

if (value instanceof byte) {
    // Only checks whether converting to byte is exact.
    byte converted = (byte) value;
    System.out.println(converted);
}

if (value instanceof byte small) {
    // Checks and simultaneously creates a pattern variable of type byte.
    System.out.println(small);
}
~~~

value instanceof byte is a type comparison: the expression returns a boolean, creates no variable, and returns no converted value. value instanceof byte small is pattern matching: if the check succeeds, the variable small is initialized with the byte value.

Both use testing conversion rules. Neither permits lossy casts and treats the result as safe.

## 5. Exhaustiveness and unconditionally exact conversions

A pattern can be considered to cover an entire type if every value of that type matches. In the Java specification, the related concepts are a pattern unconditional for a type and an unconditionally exact conversion. The compiler uses these concepts when checking switch exhaustiveness and detecting patterns dominated by earlier patterns.

Some conversions are always type-wise exact:

- Identity conversion: from a type to itself.
- Exact widening primitive conversion: e.g., float to double, or int to long.
- Widening reference conversion: e.g., Integer to Number.
- Boxing conversion, and boxing followed by widening reference conversion.

Not every widening primitive conversion is always exact. Converting int to float can lose significant bits; converting long to double can also lose precision. Converting float to double always preserves the value.

Example of an exhaustive switch because every float value converts exactly to double:

~~~java
static String describe(float value) {
    return switch (value) {
        case double d -> "double value: " + d;
    };
}
~~~

Conversely, float to int can lose the fractional part or exceed range. Therefore, the pattern case int i does not cover all float values; a branch handling unmatched values is needed:

~~~java
static String describeAsInt(float value) {
    return switch (value) {
        case int i -> "Exact integer: " + i;
        default -> "Cannot convert to int while preserving value";
    };
}
~~~

Similarly, a case float f pattern does not cover all int values, because there are int values that cannot be represented exactly as float. Do not assume a widening conversion is always exact solely from the word widening.

### Constants can be checked for exactness at compile time

The specification also defines value-based unconditionally exact conversions. Some conversions can lose information for arbitrary values, yet if the source is a constant expression and the compiler proves that the specific value converts exactly, that conversion can be considered unconditionally exact for that constant.

For example, 42 can convert from int to byte exactly. However, that does not mean every int value converts exactly to byte. This distinction affects how the compiler detects a case label that is unreachable because it is already covered by an earlier pattern.

~~~java
static String classify(int value) {
    return switch (value) {
        case float f -> "Matched float pattern: " + f;
        default -> "Cannot convert exactly to float";
    };
}
~~~

In the switch above, int values representable exactly as float match the pattern. Other values enter default. If you add a constant label already covered by a preceding pattern, the compiler may report a dominance error because that branch can never be selected.

Do not fix dominance errors by mechanically reordering labels. Check whether the earlier pattern genuinely covers the later label's value; if so, remove the redundant branch or rewrite the condition to express the intended value range clearly.

## 6. Wrappers, switch exhaustiveness, and null

Wrappers are reference types and can hold null. Primitives have no null value. This is an important difference when the compiler determines whether a switch is exhaustive.

The following example uses an Integer selector and a double primitive pattern:

~~~java
static String describe(Integer value) {
    return switch (value) {
        case null -> "No value";
        case double number -> "Value: " + number;
    };
}
~~~

For a non-null Integer, Java unboxes to int and then widens exactly to double. Thus, the pattern double number covers every non-null Integer value. The case null branch handles the remaining case.

The specification has a specific rule for exhaustiveness: a wrapper selector can be considered covered by a primitive type pattern when the conversion from the wrapper's corresponding primitive to the pattern's primitive type is type-based unconditionally exact. For example, Integer can be covered by case double number because int to double is always exact.

However, null is not in the value domain of a primitive type. A switch that the compiler considers exhaustive over the primitive domain can still encounter a MatchException if the wrapper selector is actually null at runtime. Therefore, when the selector has a reference type, handle null explicitly with case null if null is a valid input.

### default and case null have different roles

default handles values not matching other labels in the switch domain; it does not explicitly substitute for a case null branch on a reference selector. For nullable data, design the null branch directly in the switch:

~~~java
static String render(Integer value) {
    return switch (value) {
        case null -> "(empty)";
        case int number when number >= 0 -> "Non-negative: " + number;
        case int number -> "Negative: " + number;
    };
}
~~~

Here case int number unboxes the Integer value and initializes the primitive variable. when checks an additional condition on the pattern variable already typed as int. Because the null branch is handled separately, the guard never performs unboxing on a null value.

Do not use case null for a primitive selector. An int, long, float, or boolean variable cannot hold null. If a value can be missing, its source type is typically a wrapper or another reference type.

## 7. Null in instanceof and record patterns

### Top-level patterns do not match null

With instanceof, a null value matches neither reference type patterns nor primitive patterns:

~~~java
Integer missing = null;

System.out.println(missing instanceof Integer value); // false
System.out.println(missing instanceof int value);     // false
System.out.println(missing instanceof Number value);  // false
~~~

This differs from explicit unboxing:

~~~java
Integer missing = null;
int value = missing; // NullPointerException
~~~

In pattern matching, Java checks for null before performing a conversion requiring unboxing. If the source is null, the pattern does not match; no NullPointerException is raised just because the pattern has a primitive type.

If a pattern does not match, the pattern variable is uninitialized and can be used only in branches allowed by flow scoping rules. Never attempt to access a pattern variable outside the branch where the check succeeded.

### Record patterns have a specific null-matching rule for components

A top-level record pattern does not match if the record reference itself is null. However, a type pattern directly inside a record pattern's component list can match a null component if that pattern is unconditional for the component's static reference type.

~~~java
record Reading(Integer value) { }

static void inspectReading(Reading reading) {
    if (reading instanceof Reading(Integer value)) {
        // Integer pattern is unconditional for the Integer-typed component.
        // If the component is null, variable value is also initialized to null.
        System.out.println(value == null ? "Null component" : value);
    }

    if (reading instanceof Reading(int value)) {
        // Primitive pattern requires unboxing; null component does not match.
        System.out.println("Primitive value: " + value);
    }
}
~~~

The two checks produce different results when reading is new Reading(null):

- Reading(Integer value) matches because the reference type pattern Integer is unconditional for the component with static type Integer; this is the null-matching case of a nested type pattern.
- Reading(int value) does not match because null cannot be unboxed. The pattern fails normally and does not throw NullPointerException.

If the reading variable itself is null, neither record pattern matches. The null-matching rule above applies only to components inside a valid record instance.

Do not generalize this rule to every nested pattern. A reference pattern is null-matching only when it is unconditional for the static type of the corresponding component. If a pattern requires a type check or conversion that can fail, null is not automatically accepted.

## 8. Quick decision table

| Source type | Target pattern | Conversion mechanism | When it matches |
|---|---|---|---|
| int | Integer i | Boxing | Always matches valid int values |
| int | Number n | Boxing then widening reference | Always matches valid int values |
| Non-null Integer | int i | Unboxing | Matches; extracts primitive value |
| Non-null Integer | long l | Unboxing then widening | Matches; int converts to long exactly |
| Null Integer | int i | Unboxing not performed | Does not match |
| float | double d | Exact widening primitive | Always matches |
| float | int i | Narrowing primitive | Matches only if no information is lost |
| int | byte b | Narrowing primitive | Matches only if value is within byte range |
| int | float f | Widening primitive that may lose precision | Matches only if specific value is represented exactly |
| Object holding Integer | int i | Checked narrowing reference to Integer, then unboxing | Matches if object is actually an Integer and non-null |
| Object holding Long | int i | No valid testing conversion from Object to int via Long | Does not match |

This table covers typical cases. For a complex expression, first determine the static type of the expression, then trace the testing conversion chain allowed by the JLS.

## 9. Common errors and troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Compiler reports preview feature disabled | Preview was not enabled when compiling | Use --enable-preview and --release of the same JDK version |
| Runtime reports preview feature not enabled | Preview enabled only in compiler | Add --enable-preview when running |
| Primitive pattern fails to match despite being castable | Normal cast loses information | Use pattern matching and check exactness conditions |
| Null Integer does not match int pattern | Unboxing cannot be performed on null | Check for null or add case null in switch |
| Wrapper switch treated as exhaustive by compiler but throws MatchException | Primitive-pattern exhaustiveness does not include null | Add a case null branch |
| Long does not match int pattern | Unboxing long then narrowing to int is not a permitted testing conversion for reference sources | Use a pattern matching the source type, or convert and validate explicitly in business logic |
| Case label reported as dominated | Earlier pattern already covers the later pattern or constant value | Review unconditionality, exactness, and label order |
| Record pattern fails to match when component is null | Nested pattern is not null-matching for the component type | Choose an unconditional reference pattern if null must be retained, or handle null separately |

## 10. Verification lab exercise

Create a Java 26 class that compiles and runs with preview enabled. Record the output of each test to distinguish false results, compile errors, and exceptions.

1. Declare an int variable with value 42; test Integer, Number, and Object patterns. Explain boxing and widening reference conversion.
2. Declare an Integer with value 42; test int, long, and double patterns. Identify unboxing and widening steps.
3. Change the Integer to null. Verify that instanceof int i returns false, then compare with assigning int n = boxed to observe the difference in null behavior.
4. Declare an Object referencing an Integer, then a Long. Test instanceof int i and explain the role of the actual wrapper type.
5. Use a float with a fractional part and a float representing an exact integer. Test the int i pattern; note when the conversion is exact.
6. Use ints inside and outside the byte range. Test instanceof byte b and compare with casting (byte) value.
7. Write a switch taking float, using case double d, and explain why the pattern covers the entire selector.
8. Write a switch taking float with case int i and default. Test exact integers, numbers with fractional parts, infinity, and NaN.
9. Write a switch taking Integer with case null and case double d. Remove the null branch in a separate test and observe the behavior when the selector is null.
10. Create record Reading(Integer value). Compare Reading(Integer value) and Reading(int value) when the component is an integer, null, and when the record reference is null.
11. Test a switch with a pattern covering a specific constant placed after it. Read the compiler's dominance message and explain why the later label cannot be selected.
12. Compile and run using JDK 26 with preview flags. If testing JDK 27, use JDK 27's own preview and note the corresponding release.

**Completion criteria:** able to explain testing conversions and exactness; distinguish boxing from unboxing; know that primitive patterns can receive values from wrappers while null is not unboxed; distinguish instanceof type comparison from pattern matching; explain unconditional patterns, switch exhaustiveness, and dominance; properly handle null in switches and nested record patterns.

## 11. Official references

- [JEP 530: Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530) — scope of changes in JDK 26.
- [Java 26 JLS: Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/26/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — testing conversions, exactness, pattern matching, null-matching, dominance, and exhaustiveness.
- [Java 26: Type Patterns](https://docs.oracle.com/en/java/javase/26/language/type-patterns.html) — primitive type pattern examples and boxing/unboxing in pattern matching.
- [Java 26: Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/26/language/safe-casting-instanceof-switch.html) — testing safe conversions between types.
- [Java 26: Record Patterns](https://docs.oracle.com/en/java/javase/26/language/record-patterns.html) — pattern matching on record components and primitive component patterns.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — JEP 532 status, fifth preview in JDK 27.
- [Java 27 Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — language status by release.

The JLS is the authoritative source for determining whether a conversion is valid or exact. Guides help explain examples, while release notes confirm the preview status of each JDK. When upgrading, re-check the JEP and JLS for the exact version rather than assuming a preview has become a permanent feature.
