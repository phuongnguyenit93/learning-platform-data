# The when clause and pattern variable scope

Pattern matching tests a type and extracts the matched value in a single expression. With switch, the when clause adds a condition so that a pattern matches only when the value also satisfies a business rule. A pattern variable declared in a case label has a defined scope: it is usable in the guard and the corresponding branch body, but does not automatically exist in other labels or after the switch statement.

Two parts of the Java language must be distinguished:

- Pattern matching with instanceof has been a permanent feature since Java 16; pattern variables follow flow scoping rules.
- Pattern matching for switch, including when guards, has been a permanent feature since Java 21. It can be used with reference type patterns without enabling preview.
- Extending patterns to primitive types in JDK 26 remains the fourth preview under JEP 530. This is a separate part and does not make when or reference-type pattern switches a preview feature.

## 1. What is when used for?

A guarded pattern label has the form:

~~~java
case Pattern p when booleanExpression -> action;
~~~

When switch evaluates this label, Java proceeds in order:

1. Check whether the selector value matches the pattern.
2. If the pattern matches, initialize the pattern variables declared in the pattern.
3. Evaluate the boolean expression after when.
4. If the guard is true, execute the case branch.
5. If the guard is false, continue evaluating the next case label.

Because pattern variables are initialized before the guard is evaluated, the guard can use those variables to inspect the data.

Simple example:

~~~java
static String describe(Object value) {
    return switch (value) {
        case String text when text.isBlank() -> "Empty string";
        case String text when text.length() <= 3 -> "Short string";
        case String text -> "String: " + text;
        default -> "Other value";
    };
}
~~~

If value is the string "   ", the String text pattern matches and the guard text.isBlank() returns true. If it is "Java", the first guard returns false, the second guard also returns false, and the final case String text label handles the value.

A guard is a boolean expression. It can call methods, combine multiple conditions with &&, ||, !, or use comparison operators. A guard is not a statement block for declaring local variables or executing multiple statements.

The when keyword follows a case label that has a pattern. It is not syntax for attaching a condition to a constant label like case 1.

## 2. Scope of pattern variables in switch

A variable declared in a case label's pattern is in scope only at locations where the pattern has definitely matched.

### 2.1. Variable is in scope in the guard

~~~java
case String text when text.length() >= 8 -> "Long";
~~~

text can be used inside the guard because Java evaluates the guard only after the String text pattern matches. Neither a manual cast nor a second type check is needed.

With record patterns, variables declared in nested components can also be used in the guard:

~~~java
record User(String name, String role) { }

static String describeUser(Object value) {
    return switch (value) {
        case User(String name, String role) when role.equals("admin") ->
            "Administrator: " + name;
        case User(String name, String role) ->
            "User: " + name;
        default -> "Not a User";
    };
}
~~~

In the first label, name and role are declared by the record pattern. Both are in scope for the guard and the branch returning the result. The component pattern String role does not match if the role component is null, so the guard will not call equals on a null value.

### 2.2. Variable is in scope in the corresponding case branch

With switch rules using ->, pattern variables are in scope in the expression, block, or throw statement on the right side of the arrow:

~~~java
static String format(Object value) {
    return switch (value) {
        case String text when !text.isBlank() -> {
            String normalized = text.strip();
            yield normalized.toUpperCase();
        }
        case String text -> "(no content)";
        default -> "(not a string)";
    };
}
~~~

The variable text of the first label is used in the guard and the first block. The variable text of the second label is a separate pattern declaration scoped to the second label and branch. The two variables share the same name but belong to independent branches, so they do not conflict.

Pattern variables are not in scope after the case branch ends, nor can they be used in subsequent case labels. The following example is invalid:

~~~java
switch (value) {
    case String text -> System.out.println(text);
    default -> System.out.println(text); // Error: text is out of scope
}
~~~

If you need to use the data after the switch, assign the result of the switch expression to a variable with appropriate scope, or return the value from the method.

Examples using reference type patterns and when can be compiled on JDK 21 or later without enabling preview:

~~~sh
javac PatternGuardDemo.java
java PatternGuardDemo
~~~

### 2.3. Switch statements using case ... : labels

Java still supports switch statements using colons. With a label declaring a pattern variable, the variable is in scope within the corresponding switch-labeled statement group.

~~~java
static void print(Object value) {
    switch (value) {
        case String text:
            System.out.println(text.strip());
            break;
        default:
            System.out.println("Not a string");
    }
}
~~~

Execution must not fall through from a preceding statement group into a label declaring a pattern variable. If that could happen, the program produces a compile error because the pattern variable might not be initialized. For new code, switch rules using -> are usually easier to read and avoid fall-through mistakes.

## 3. Distinguishing when in switch and flow scoping of instanceof

Since Java 16, instanceof can declare a pattern variable directly:

~~~java
if (value instanceof String text) {
    System.out.println(text.strip());
}
~~~

This is pattern matching for instanceof. It does not use the when keyword. Additional conditions are written with boolean operators, typically &&.

### 3.1. Variable is in scope in branches where a match is guaranteed

~~~java
if (value instanceof String text && !text.isBlank()) {
    System.out.println(text.strip());
}
~~~

The && operator evaluates its right-hand side only when its left-hand side is true. Therefore, when execution reaches !text.isBlank(), the String text pattern has matched and text is initialized.

Flow scoping also allows using the variable after a negated condition if the non-matching branch completes abruptly or exits:

~~~java
static int lengthOfText(Object value) {
    if (!(value instanceof String text)) {
        return -1;
    }

    // Here, value has definitely matched String text.
    return text.length();
}
~~~

When execution continues past the if statement, the condition !(value instanceof String text) must have been false; hence value instanceof String text is true. The compiler can prove that text is initialized on this path.

### 3.2. Why can a variable not be used on the right side of ||?

~~~java
if (value instanceof String text || text.isBlank()) {
    // Compile error
}
~~~

The right-hand side of || is evaluated when the left-hand side is false. In that case, value instanceof String text did not match and text has not been initialized. The compiler rejects the program because there is a path that could access an unassigned variable.

It can be rewritten depending on the goal:

~~~java
if (value instanceof String text && text.isBlank()) {
    System.out.println("Empty string");
}
~~~

This rule also explains how guards work in switch: a guard is evaluated only after the pattern of that same label has matched, so the pattern variable is in scope and initialized.

## 4. What happens when a guard is false?

A false guard means the current label does not match completely. Java continues testing subsequent labels in order of appearance.

~~~java
static String classify(String text) {
    return switch (text) {
        case String s when s.length() >= 10 -> "Long";
        case String s when s.length() >= 5 -> "Medium";
        case String s -> "Short";
    };
}
~~~

For a 7-character string, the first guard is false, the second guard is true, and the "Medium" branch is selected.

If a guard calls a method that throws an exception, the exception propagates outward according to normal rules. Java does not treat an exception as a false result to automatically try the next label. Therefore, guards should focus on clear check conditions and avoid operations with hard-to-control side effects.

## 5. Label ordering and pattern dominance

The compiler checks for cases where a later label can never be considered because a preceding label already covers every value it could match. This rule is called pattern label dominance.

Invalid example:

~~~java
static String describe(Object value) {
    return switch (value) {
        case Object obj -> "Object";
        case String text -> "String"; // Error: dominated by Object label
    };
}
~~~

Every String is an Object, so the first label already covers the second label.

An unguarded pattern can also dominate a guarded pattern of the same type if the unguarded pattern appears first:

~~~java
switch (value) {
    case String text -> System.out.println(text);
    case String text when text.isBlank() -> System.out.println("Blank"); // Error
}
~~~

Reverse the order so the guard is evaluated first:

~~~java
switch (value) {
    case String text when text.isBlank() -> System.out.println("Blank");
    case String text -> System.out.println(text);
    default -> System.out.println("Other");
}
~~~

Guarded patterns are generally not used to establish dominance over other labels because the compiler cannot in general prove the outcome of a guard expression. Even so, order labels in a clear sequence:

1. Specific constants.
2. Guarded patterns, from narrow to broad conditions.
3. Unguarded patterns covering the data type.
4. default if needed.

A guard that is a constant expression evaluating to true is treated as an unguarded label for dominance purposes. Do not use when true to bypass dominance rules.

## 6. Handling null in pattern switches

Reference type patterns do not match null. If the switch selector is null and there is no case null label, the switch statement or switch expression throws NullPointerException.

~~~java
static String describe(Object value) {
    return switch (value) {
        case null -> "No value";
        case String text when text.isBlank() -> "Empty string";
        case String text -> "String with content";
        default -> "Other type";
    };
}
~~~

Add case null when null is a valid input to handle. Do not rely on default to catch null. With component patterns inside records, also understand how nested patterns handle null: a type pattern for a reference component does not match null, so the whole record pattern may fail to match and later labels are evaluated.

## 7. Distinguishing stable features and Java 26 primitive patterns preview

Not every construct using when has the same release status.

| Capability | Status |
|---|---|
| Pattern matching with instanceof | Permanent since Java 16 (JEP 394) |
| Pattern matching for switch and when guards with reference type patterns | Permanent since Java 21 (JEP 441) |
| Record patterns | Permanent since Java 21 (JEP 440) |
| Top-level primitive type patterns, primitive instanceof, and primitive patterns in record/switch | Fourth preview in Java 26 (JEP 530) |

The following example illustrates a guarded primitive pattern. Place this method in PrimitivePatternDemo.java:

~~~java
public class PrimitivePatternDemo {
    static String bucket(int value) {
        return switch (value) {
            case int n when n < 0 -> "Negative";
            case int n when n == 0 -> "Zero";
            case int n -> "Positive";
        };
    }

    public static void main(String[] args) {
        System.out.println(bucket(-2));
        System.out.println(bucket(0));
        System.out.println(bucket(5));
    }
}
~~~

In JDK 26, the case int n syntax with a primitive selector belongs to the JEP 530 preview. To test on Java 26 specifically, compile and run using JDK 26:

~~~sh
javac --enable-preview --release 26 PrimitivePatternDemo.java
java --enable-preview PrimitivePatternDemo
~~~

Enable preview only in learning or experimental environments. Preview features are tied to a specific JDK version; code compiled with JDK 26 preview carries no compatibility guarantee with JDK 27 or JDK 28.

**Feature lifecycle update:** JDK 26 ships primitive patterns as its fourth preview. On 2026-11-11, the Java team announced stopping development of this feature, withdrawing the draft JEP for the next preview, and planning to remove the primitive-pattern preview from JDK 28. Therefore, treat primitive pattern syntax as something to recognize when reading or testing code targeting JDK 26 specifically; do not design new APIs or production code depending on it. The rules for when with reference type patterns and instanceof flow scoping remain permanent features and continue to apply independently.

## 8. Common errors

| Symptom | Cause | Fix |
|---|---|---|
| Cannot use variable in when | Variable was not declared by that label's own pattern or variable name was misspelled | Declare the variable in the pattern before when |
| Using pattern variable in next label | Variable scope belongs only to that label and its corresponding branch | Declare a separate pattern in the label that needs it |
| Using variable on right side of \|\| in instanceof | Right side may execute when the pattern did not match | Use && or an early-return structure |
| Label reported as dominated by compiler | Preceding label already covers all values of the following label | Reorder labels; place narrow/guarded patterns before broad patterns |
| Guard does not run | Pattern did not match, so guard was not evaluated | Check pattern type and structure first |
| Guard throws NullPointerException | Guard invokes a method on a component that may be null | Use an appropriate pattern or check null before calling |
| Switch receives null and throws NPE | Missing case null label | Add case null if null is a valid input |
| Primitive pattern reports preview disabled | Used JEP 530 syntax without enabling preview for the right JDK | Only in Java 26 experiments, pass --enable-preview --release 26 for compile and --enable-preview for run |

## 9. Application checklist

- [ ] Determine whether the pattern in use is a stable reference type pattern or a preview primitive pattern.
- [ ] Use when for guards in case pattern labels; use &&/|| for instanceof conditions.
- [ ] Reference a pattern variable only where control flow guarantees the pattern matched.
- [ ] Keep pattern variables within the guard and branch body of the exact case label.
- [ ] Place guarded patterns before unguarded patterns that could cover them.
- [ ] Check dominance whenever the compiler reports an unreachable label.
- [ ] Handle null explicitly in switch selectors of reference types.
- [ ] Do not assume default handles null.
- [ ] Do not enable preview for stable reference-type pattern switches or instanceof.
- [ ] Do not depend on primitive-pattern preview in production code; if reading experimental Java 26 code, check the exact JDK and preview flags.

## References

- [Java SE 26 — Pattern Matching with switch](https://docs.oracle.com/en/java/javase/26/language/pattern-matching-switch.html): when guards, dominance, pattern variable scope, null case labels.
- [Java SE 26 — Pattern Matching with instanceof](https://docs.oracle.com/en/java/javase/26/language/pattern-matching-instanceof.html): flow scoping and pattern variable scope.
- [Java SE 26 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): distinguishing permanent and preview features by release.
- [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394): permanent feature since Java 16.
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440): record patterns permanent since Java 21.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): pattern switch and guarded patterns permanent since Java 21.
- [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530): preview status of primitive patterns in Java 26.
- [OpenJDK: Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/): announcement of stopping development and planned removal of primitive-pattern preview from JDK 28.
