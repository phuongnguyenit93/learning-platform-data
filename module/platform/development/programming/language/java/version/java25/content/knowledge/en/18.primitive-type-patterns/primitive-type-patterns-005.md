# Analyzing Exhaustiveness, Branch Ordering, and Unreachable Branches

## 1. Feature Scope and Status

**Primitive Types in Patterns, instanceof, and switch** extends pattern matching so primitive types such as byte, short, int, long, char, float, double, and boolean can participate in patterns. As a result, programs can test values, attempt safe conversions, and branch by data type without writing manual cast chains.

Distinguish status by JDK release:

| Release | JEP | Status |
| --- | --- | --- |
| Java 23 | JEP 455 | First preview |
| Java 24 | JEP 488 | Second preview |
| **Java 25** | **JEP 507** | **Third preview** |
| **Java 26** | **JEP 530** | **Fourth preview** |

At the time of writing, the feature remains **preview** in Java 26; it has not yet become permanent Java syntax. Java 25 has the third preview. Java 26 continues refining exact conversion and dominance rules, so code accepted in Java 25 may be rejected when compiled with the Java 26 preview. [JEP 507](https://openjdk.org/jeps/507) · [JEP 530](https://openjdk.org/jeps/530) · [Java Language Changes by Release](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html)

This lesson belongs to the **Primitive Type Patterns** chapter of the **JAVA_VERSION_JAVA25** module, with the direct title **"Analyzing Exhaustiveness, Branch Ordering, and Unreachable Branches"**. The goal is to understand how the compiler determines whether a switch covers the entire value domain, why a branch gets shadowed by an earlier branch, and how to order patterns so every case needing handling is reachable.

### After This Lesson, You Will Be Able To

1. Explain primitive patterns and testing conversions.
2. Distinguish exact conversions from lossy conversions.
3. Determine when a switch expression or enhanced switch statement is exhaustive.
4. Order narrow and wide patterns in a valid sequence.
5. Detect dominance and unreachable branches at compile time.
6. Understand the impact of when, default, null, and record patterns.
7. Distinguish Java 25 preview rules from changes in the Java 26 preview.

## 2. How Do Primitive Patterns Work?

In Java prior to this feature, type patterns declared variables of reference types. Preview primitive patterns allow patterns to declare primitive-typed variables and let instanceof/switch check conversions between primitive types.

Example:

~~~java
int value = 42;

if (value instanceof byte small) {
    System.out.println("Value is within byte range: " + small);
} else {
    System.out.println("Cannot be represented exactly as byte");
}
~~~

With value equal to 42, the conversion from int to byte is exact, so the pattern matches. If value equals 1000, the conversion loses information, so the pattern does not match; Java does not silently truncate the byte like a regular cast.

Key point: pattern matching checks **whether an exact conversion is possible**, not merely whether a syntactic cast exists.

## 3. Testing Conversion and Exactness

A testing conversion is a conversion used when comparing a value against a type in instanceof or pattern switch. The conversion counts as a match only when the result loses no information and throws no exception.

| Conversion | Example | Result |
| --- | --- | --- |
| Exact widening | byte → int | Always exact |
| Value-dependent exact narrowing | int 42 → byte | Exact |
| Range-lossy narrowing | int 1000 → byte | Inexact |
| Potentially precision-lossy widening | large int → float | May be inexact |
| Unboxing from non-null Integer | Integer → int | Can match |
| Unboxing from null Integer | Integer → int | Does not match |

Example with two values:

~~~java
static String byteCheck(int value) {
    if (value instanceof byte b) {
        return "byte: " + b;
    }
    return "outside byte range";
}
~~~

- byteCheck(42) returns byte: 42.
- byteCheck(1000) returns outside byte range.

Do not replace the pattern with (byte) value when the goal is range checking. A cast can lose information while still returning a value; a pattern matches only when the conversion is exact.

### Forms of Information Loss

A conversion can be inexact due to:

- Loss of magnitude: the converted value has a different magnitude.
- Loss of precision: significant bits are rounded or discarded.
- Loss of range: the value falls outside the target type's representation range.
- Loss of sign: the value changes sign, such as converting a large char to short.

For floating-point types, pay particular attention to the fact that int to float, long to float, or long to double can round. Do not conclude that widening always means exact.

## 4. What Does an Exhaustive Switch Mean?

A switch is **exhaustive** when the set of unguarded case labels covers the entire domain of possible selector values, or the switch has an appropriate default label.

Exhaustiveness matters because:

- A switch expression must produce a result for every valid selector value.
- An enhanced switch statement must also be exhaustive.
- The compiler can catch missing branches at compile time rather than letting the program skip the case at runtime.

A traditional switch statement using only constants on basic selector types such as int may not be an enhanced switch and retains legacy compatibility rules that do not mandate exhaustiveness. When using patterns or new primitive selectors, apply the exhaustiveness rules of enhanced switches.

### Covering with Unguarded Patterns

For an int selector, pattern int i covers the entire int domain. Pattern byte b covers only int values convertible exactly to byte.

~~~java
static String classify(int value) {
    return switch (value) {
        case byte b  -> "byte";
        case short s -> "short";
        case int i   -> "int";
    };
}
~~~

The switch above is exhaustive because the final branch case int i accepts all remaining int values. The earlier two branches handle smaller domains.

If case int i is omitted, the switch is non-exhaustive: many int values cannot convert exactly to short.

~~~java
static String incomplete(int value) {
    return switch (value) {
        case byte b  -> "byte";
        case short s -> "short";
        // Compile-time error: does not cover all int values
    };
}
~~~

You can add default to cover the remainder, but when the selector is primitive and a pattern has the widest matching type, that pattern often expresses intent more clearly.

## 5. Covering the boolean Domain

The boolean domain has only two values. A switch on a boolean selector can be covered with the two constants true and false:

~~~java
static String describe(boolean enabled) {
    return switch (enabled) {
        case true  -> "enabled";
        case false -> "disabled";
    };
}
~~~

These two branches already cover every boolean value; default is unnecessary.

You can use primitive pattern boolean b to match the entire selector domain, though when distinguishing two states, the two constants express intent more clearly.

Do not add a redundant default after already having both true and false; the specification considers that redundant and may report a compile error.

## 6. Covering long, float, and double Domains

Primitive patterns allow using these types as selectors and patterns in the preview.

Example with long:

~~~java
static String classifyLong(long value) {
    return switch (value) {
        case int i  -> "exactly representable as int";
        case long l -> "must keep as long";
    };
}
~~~

Pattern int i matches only if the long value lies within the int range and converts without loss. Pattern long l is the catch-all pattern for the remainder, since the selector already has type long.

Example with double:

~~~java
static String classifyDouble(double value) {
    return switch (value) {
        case float f  -> "exactly representable as float";
        case double d -> "must keep as double";
    };
}
~~~

double to float can lose precision. Therefore, case float f matches only values that convert to float exactly. case double d covers all remaining double values.

Do not order case double d before case float f: pattern double matches every value of a double selector, leaving no reachable values for the later float branch.

## 7. Branch Ordering: From Narrow Range to Wide Range

For an int selector, the patterns byte, short, and int have nested matching domains:

- Every byte value converts exactly to short.
- Every short value converts exactly to int.
- The reverse does not hold for the entire domain.

Hence, the valid order is **byte → short → int**.

~~~java
static String bucket(int value) {
    return switch (value) {
        case byte b  -> "byte group";
        case short s -> "short group";
        case int i   -> "int group";
    };
}
~~~

Output:

| value | Selected branch | Reason |
| ---: | --- | --- |
| 12 | byte | Converts exactly to byte |
| 500 | short | Not in byte, yet fits in short |
| 100_000 | int | Cannot convert exactly to short |

This is how to read branch ordering by value domain rather than merely by type name. Reversing the order lets a wider pattern capture every value intended for a narrower pattern below it.

## 8. Dominance: When One Branch Shadows Subsequent Branches

A switch label is **dominated** when every value that could match that label already matches an earlier unguarded label. This is a compile-time error; the compiler does not wait until runtime to catch an unreachable branch.

Example with reference patterns:

~~~java
static String describe(Object value) {
    return switch (value) {
        case Object o -> "object";
        case String s -> "string"; // Compile-time error: dominated
    };
}
~~~

Every non-null String is also an Object, so the preceding case Object o already matches every value that case String s could receive.

Example with primitive patterns:

~~~java
static String describe(int value) {
    return switch (value) {
        case int i  -> "int";
        case byte b -> "byte"; // Compile-time error: dominated
    };
}
~~~

case int i matches every int selector value, including all values convertible exactly to byte.

Another case:

~~~java
static String describe(int value) {
    return switch (value) {
        case short s -> "short";
        case byte b  -> "byte"; // Compile-time error: dominated
        case int i   -> "int";
    };
}
~~~

Every byte value converts exactly to short. Therefore, the preceding short branch already consumes the entire domain that the subsequent byte branch could match.

### Self-Check Rule

Before adding a pattern, ask:

1. Does every value the new pattern can accept belong to the domain of an earlier pattern?
2. Is that earlier pattern unguarded?
3. Is the conversion from the selector/value type to the earlier pattern type always exact across the entire domain of the new pattern?

If the answer to all three is yes, the new branch is dominated.

## 9. Primitive Patterns and Case Constants

Constants and patterns match differently:

- case 42 compares against the exact constant value.
- case byte b attempts to convert the selector value to byte; it can match many different values if the conversion is exact.

When a special value needs custom handling, place the constant before wider patterns:

~~~java
static String describe(int value) {
    return switch (value) {
        case 42       -> "special value";
        case byte b   -> "value representable as byte";
        case short s  -> "value representable as short";
        case int i    -> "remaining int value";
    };
}
~~~

For value equal to 42, the constant branch is selected first. For other byte values, the byte branch handles them. Subsequent branches handle the remaining domains.

### Notable Change in Java 26

JEP 530 added the concept of **value-based unconditionally exact conversion** to dominance checking. The compiler can determine that a specific constant converts exactly to the type of an earlier pattern, even when that conversion is not exact for all values of the source type.

Example:

~~~java
static String classify(int value) {
    return switch (value) {
        case byte b -> "byte";
        case 42     -> "forty-two";
        case int i  -> "int";
    };
}
~~~

In the Java 26 preview, case 42 is considered dominated: constant 42 converts exactly to byte, so it already matched the preceding case byte b branch. This illustrates how a switch accepted by Java 25 preview rules can be rejected by Java 26 preview rules.

When you want special handling for 42, place the constant before the pattern:

~~~java
static String classify(int value) {
    return switch (value) {
        case 42     -> "forty-two";
        case byte b -> "byte";
        case int i  -> "int";
    };
}
~~~

Do not rely on an older compiler accepting a branch to assume that branch can actually execute. Always recompile with the exact target preview JDK.

## 10. when Guards and Ordering of Conditional Branches

A when guard adds a condition after the pattern matches. Guards split a type domain into smaller logical ranges.

~~~java
static String classify(Integer value) {
    return switch (value) {
        case null -> "missing";
        case Integer n when n < 0 -> "negative";
        case Integer n when n == 0 -> "zero";
        case Integer n -> "positive";
    };
}
~~~

This ordering is valid because:

- null is handled explicitly.
- Guarded patterns accept only values satisfying the condition.
- The unguarded Integer n pattern afterward handles the remainder.

A guarded pattern does not necessarily dominate an unguarded pattern of the same type, because the guard can evaluate to false. Thus, placing conditional branches before a catch-all branch is valid.

Conversely, if an unguarded pattern comes first, a later guarded pattern of the same type is dominated:

~~~java
switch (value) {
    case Integer n -> "integer";
    case Integer n when n < 0 -> "negative"; // Compile-time error
}
~~~

The first Integer n already captures every non-null Integer value; the negative-check branch below it has no chance to run.

A guard that is the constant expression true is treated as unguarded for this rule. Do not use when true to bypass dominance.

### Guards Do Not Replace Catch-All Coverage

Patterns with non-constant-true guards cannot be used to prove a switch is exhaustive. Because a guard can evaluate to false, an unguarded pattern or default must handle the remainder.

## 11. Record Patterns with Primitive-Typed Components

Primitive patterns can also appear inside record patterns. This lets you inspect structured data while simultaneously checking component value domains.

~~~java
record Measurement(int code, long ticks) {}

static String describe(Measurement measurement) {
    return switch (measurement) {
        case null -> "missing";
        case Measurement(byte code, int ticks) ->
                "compact: code=" + code + ", ticks=" + ticks;
        case Measurement(int code, long ticks) ->
                "general: code=" + code + ", ticks=" + ticks;
    };
}
~~~

In the first branch:

- code must convert exactly from int to byte.
- ticks must convert exactly from long to int.
- If either component fails exact conversion, the entire record pattern fails to match.

The second branch uses the exact component types of the record, so it handles remaining cases. case null is needed because a record pattern does not match a null reference.

Do not place Measurement(int code, long ticks) before narrower patterns; that broad record pattern would match all records that could match the compact branch.

## 12. null, Wrapper Types, and Unboxing

A primitive selector cannot be null. Wrapper selectors such as Integer, Long, and Boolean are reference types and can hold null.

A primitive pattern on a wrapper may require unboxing. If the value is null, unboxing fails and the primitive pattern does not match. If the application must handle null, write an explicit branch:

~~~java
static String describe(Integer value) {
    return switch (value) {
        case null -> "null";
        case int n -> "integer: " + n;
    };
}
~~~

Do not assume case int n also accepts null simply because the selector type is Integer. A primitive pattern is not a null branch.

With wrapper types, check domain coverage and null separately. A pattern covering every non-null value does not necessarily cover the entire domain of a reference selector.

## 13. default, case null, and Placement in a switch Block

default is the catch-all branch, but ordering rules apply when combined with patterns:

- default cannot be placed before a pattern case.
- default cannot be placed before case null.
- case null, default if used must be the final label.
- For traditional constant-only switches, Java retains certain legacy allowances for placing default before constants for compatibility; do not apply that exception to pattern switches.

Readable style:

~~~java
static String describe(Object value) {
    return switch (value) {
        case null -> "null";
        case String s -> "text";
        case Number n -> "number";
        default -> "other";
    };
}
~~~

If using case null, default, this label must appear last with no labels following it.

Do not use default to mask a dominated pattern. The compiler still checks dominance; a catch-all branch does not make a dominated branch valid.

## 14. Arrow Rules and Fall-Through in Colon-Style Switches

New examples should prefer arrow switch rules. Each rule executes only the selected branch and never automatically falls through to the next branch.

With colon-style statement groups, execution can fall through into the next group unless terminated by break, return, or another completion mechanism. When a pattern branch declares a variable, fall-through can allow execution to reach a statement where the pattern variable is uninitialized; the compiler rejects such unsafe constructs.

Preferred style:

~~~java
switch (value) {
    case Integer n -> System.out.println("integer " + n);
    case Long n -> System.out.println("long " + n);
    default -> System.out.println("other");
}
~~~

When reading older colon-style case code, check both dominance and fall-through flow. These are two distinct errors: dominance means a label can never be the first label to match; fall-through means execution can enter a statement with an uninitialized pattern variable.

## 15. Distinguishing Dominance, Exhaustiveness, and Compatibility Errors

| Error Type | Symptom | Fix |
| --- | --- | --- |
| Dominated label | Later pattern/constant is already covered by an earlier branch | Move specific branch earlier or remove redundant branch |
| Non-exhaustive switch | Selector values remain with no matching branch | Add covering pattern, default, or missing cases |
| Incompatible pattern | No testing conversion from selector/component to pattern type | Choose a compatible pattern type |
| Insufficient guarded coverage | Only guarded patterns exist, which can return false | Add an unguarded branch for the remainder |
| Unhandled null | Wrapper/reference selector can be null | Add case null or an explicit null-handling policy |
| Preview feature disabled | Compiler/runtime rejects preview syntax | Enable preview with matching JDK release |

A switch can be exhaustive yet still contain a dominated branch. Conversely, a switch with no dominated branch can still be non-exhaustive. These two checks answer two different questions.

## 16. Compiling and Running the Matching Preview Release

Primitive patterns are not final in Java 25 or Java 26. Preview must be enabled at both compile time and runtime.

On JDK 25, use JDK 25 itself:

~~~bash
javac --enable-preview --release 25 -Xlint:preview PrimitivePatternsDemo.java
java --enable-preview PrimitivePatternsDemo
~~~

On JDK 26, use JDK 26's fourth preview:

~~~bash
javac --enable-preview --release 26 -Xlint:preview PrimitivePatternsDemo.java
java --enable-preview PrimitivePatternsDemo
~~~

Do not take preview bytecode produced by one release and run it on another release. Preview features are tied to specific releases; when upgrading the JDK, recompile and re-test all code using preview features.

If deploying production applications, carefully weigh the risk of preview dependencies: syntax and rules can change in the next release. Do not expose preview features in public APIs or shared libraries unless you accept the upgrade and recompilation costs.

## 17. Key Changes Moving from Java 25 to Java 26

Java 25 uses JEP 507 (third preview). Java 26 uses JEP 530 (fourth preview), in which:

1. Unconditionally exact conversion definitions are clarified into type-based and value-based categories.
2. Dominance rules are extended to constants that the compiler proves convert exactly to a pattern's type based on the constant's specific value.
3. Some branches accepted by the older preview compiler may become compile-time errors.

For example, case byte b before case 42 in a switch with an int selector:

- Pattern byte does not cover all ints.
- Yet constant value 42 converts exactly to byte.
- Java 26 can determine that case 42 is already captured by case byte b; the subsequent constant branch is dominated.
- If 42 needs separate handling, place case 42 before the byte pattern.

When upgrading, do not merely verify whether the program runs. Run the compiler with the exact release's preview enabled to catch newly dominated branches or changes in exhaustiveness.

## 18. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using a cast to test value range | A cast can lose information yet still return a value | Use a primitive pattern to check exact conversion |
| Placing case int before case byte | Pattern int matches every int selector value | Place narrower patterns before wider patterns |
| Placing case short before case byte | Every byte value converts exactly to short | Reorder to byte then short |
| Omitting a catch-all branch | Switch expression / enhanced switch is non-exhaustive | Add a covering pattern or default |
| Using a guard instead of a catch-all branch | Guards can evaluate to false and do not cover the remainder | Add an unguarded pattern |
| Placing an unguarded pattern before a guarded pattern of the same type | The first pattern already matches the entire domain of the second | Move the guarded pattern earlier |
| Forgetting to handle null for wrappers | Primitive patterns do not match null | Add case null |
| Assuming JDK 25 and 26 share identical dominance rules | JEP 530 tightens constant analysis | Recompile using the matching release |
| Omitting --enable-preview | The feature is not final | Enable preview at compile and run time |
| Running preview bytecode across releases | Previews are not portable across JDK releases | Recompile with the target JDK |

## 19. Lab: Analyzing a Switch with Dominated Branches

### Context

A decoder receives integer codes. The team wants to classify codes into three ranges: representable as byte, representable as short, and remaining int values. Certain special codes need dedicated branches.

### Tasks

1. Write a switch expression with byte, short, and int patterns.
2. Check whether the switch is exhaustive and explain why.
3. Try moving short before byte; explain the compile-time error.
4. Place case 42 before case byte b and verify the special branch is chosen.
5. Try placing case 42 after case byte b; compare the Java 25 preview compiler result with Java 26 preview.
6. Add a when-guarded pattern before an unguarded pattern of the same type.
7. Swap the guarded/unguarded branches and observe dominance.
8. Write a record pattern with an int component tested for conversion to byte.
9. Add case null for a wrapper selector and explain why primitive patterns do not match null.
10. Compile with JDK 25 and JDK 26 using their respective preview flags; record diagnostic differences.

### Self-Assessment Questions

1. How does a primitive pattern differ from a normal cast?
2. Under what condition does a testing conversion match?
3. Why can case byte match a subset of an int selector's values?
4. Which pattern covers the entire int selector domain?
5. When is a switch statement considered an enhanced switch?
6. Why must a switch expression be exhaustive?
7. How does dominance differ from non-exhaustiveness?
8. Why does case int before case byte cause an error?
9. How does a when guard affect exhaustiveness?
10. Why does an unguarded pattern before a guarded pattern of the same type make the guarded pattern unreachable?
11. Does a primitive pattern on Integer match null?
12. How does JEP 530 change constant dominance analysis?
13. Why must preview code be recompiled when moving from JDK 25 to JDK 26?

## 20. Review Checklist for Switches with Primitive Patterns

- [ ] Confirmed the exact JDK release and preview version.
- [ ] Enabled --enable-preview at both compile time and runtime.
- [ ] Identified the exact selector type.
- [ ] Every pattern has a valid testing conversion from the selector or record component.
- [ ] Checked exactness, especially for narrowing and floating-point conversions.
- [ ] Narrower patterns are placed before wider patterns.
- [ ] No unguarded pattern dominates a subsequent pattern.
- [ ] Special constants are placed before patterns that could match their values.
- [ ] Guards are not relied upon as the sole covering branch.
- [ ] Switch expressions and enhanced switch statements are exhaustive.
- [ ] Wrapper/reference selectors have an explicit null-handling policy.
- [ ] default follows pattern labels; case null, default is last.
- [ ] Colon-style switches have been checked for fall-through and definite assignment.
- [ ] Recompiled with the target release's preview enabled.
- [ ] Reviewed dominance changes when moving from JEP 507 to JEP 530.

**Completion criteria:** learners can prove a switch covers the entire selector domain, explain pattern ordering based on testing conversions, and identify dominated branches. Learners also know that primitive patterns remain preview in Java 26, apply the proper flags, and re-verify constant branches when migrating from Java 25 preview to Java 26.

## 21. Official Documentation

- [JEP 507 — Primitive Types in Patterns, instanceof, and switch (Third Preview)](https://openjdk.org/jeps/507): preview scope in Java 25.
- [Java SE 25 — Primitive Types in Patterns, instanceof, and switch JLS](https://docs.oracle.com/en/java/javase/25/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): testing conversion, switch compatibility, dominance, exhaustiveness, and pattern properties in the third preview.
- [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530): exactness and dominance changes in Java 26.
- [Java SE 26 — Primitive Types in Patterns, instanceof, and switch JLS](https://docs.oracle.com/en/java/javase/26/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): fourth preview rules and value-based unconditionally exact conversions.
- [Java SE 26 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/26/language/safe-casting-instanceof-switch.html): explanation of safe casting and exactness.
- [Java Language Changes by Release — Java SE 26](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): confirms the feature remains preview in Java 26.
- [Oracle — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/26/language/preview-language-and-vm-features.html): how to compile and run preview features.

When applying this documentation to Java 25 code, follow JEP 507 and the third preview JLS. When upgrading to Java 26, use JEP 530 and the fourth preview JLS to re-verify dominance, exactness, and exhaustiveness. Do not treat a preview as stable syntax before an official release makes the feature permanent.
