# Variable Naming Rules and Differences from Anonymous Classes in Lambdas (Java 8)

## What Does This Lesson Solve?

When writing or refactoring lambdas, a common mistake is assuming you can simply replace `new Runnable() { ... }` with `() -> ...` without changing semantics. In reality, **lambdas and anonymous classes differ in variable scope, `this`, `super`, and the ability to declare members**. Both share the same rule for **captured local variables**: they must be `final` or *effectively final*.

This lesson belongs to the **Java 8 / Lambda** topic and focuses on Java rules that still apply in currently maintained JDKs. Examples run on modern JDKs while using Java 8 APIs and syntax so they can be checked with `javac --release 8`. You do not need to install an outdated runtime just to learn lambdas.

After this lesson, you will be able to: name lambda parameters validly, spot shadowing, explain captured variables, distinguish `this` in lambdas vs. anonymous classes, write runnable examples, and refactor while preserving behavior.

## 1. Lambda Parameter Naming Rules

A lambda implements behavior for a **functional interface** that has one abstract method according to language rules. The type of each lambda parameter is inferred from the *target type*, such as `IntUnaryOperator`, `IntBinaryOperator`, `Predicate<String>`, or `Runnable`.

~~~java
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;

// Statements placed inside a method.
IntUnaryOperator square = value -> value * value;
IntUnaryOperator next = (int value) -> value + 1;
IntBinaryOperator add = (left, right) -> left + right;
IntBinaryOperator multiply = (int left, int right) -> left * right;
~~~

**Syntax rules:**

- With **one type-inferred parameter**, parentheses can be omitted: `value -> value + 1`. Writing `(value) -> value + 1` is also valid.
- With **zero parameters**, write `() -> ...`. With **two or more parameters**, parentheses are required: `(left, right) -> ...`.
- If declaring explicit types, you must declare them **for all parameters**: `(int left, int right)`. Do not mix `(int left, right)` or `(left, int right)`.
- Parameters of the same lambda cannot share the same name: `(value, value) -> ...` is a compilation error.
- Names must be valid identifiers; pick `order`, `item`, `left`, `right` so their roles are clear. `x` or `n` is fine in very short math operations, but should be avoided in longer business logic.

~~~java
// ERROR ILLUSTRATION: removing // will fail to compile.
// IntBinaryOperator bad1 = (int a, b) -> a + b;
// IntBinaryOperator bad2 = (a, int b) -> a + b;
// IntBinaryOperator bad3 = (x, x) -> x + x;
~~~

**Version milestone:** `(var a, var b) -> ...` is a type-inferred variant added after Java 8 (Java 11) and is not used when targeting `--release 8`. The `_` unnamed parameter syntax from newer Java versions is also not Java 8 lambda parameter syntax. Do not use newer-version syntax to explain an example requiring Java 8 compatibility.

## 2. Lambdas Do Not Create a New Class-Like Scope

A lambda has its own parameters and block, yet **does not introduce an extra naming scope level like a class declaration does**. Therefore, if a local variable or method parameter is already in scope at the lambda site, you **cannot** reuse that exact name to declare a lambda parameter or a new local variable inside the lambda.

~~~java
import java.util.function.IntUnaryOperator;

// Inside a method:
int offset = 10;

// VALID: parameter has a different name; outer offset is read.
IntUnaryOperator plusOffset = number -> number + offset;

// INVALID: parameter name collides with local in enclosing scope.
// IntUnaryOperator wrong = offset -> offset + 1;

// INVALID: declaring a new local with the same name inside the lambda block.
// Runnable alsoWrong = () -> {
//     int offset = 99;
//     System.out.println(offset);
// };
~~~

Adding curly braces `{ ... }` does not remove outer variables from scope. With nested lambdas, a name from an outer lambda likewise cannot be redeclared in an inner lambda while their scopes overlap.

~~~java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

// Inside a method:
Function<Integer, IntUnaryOperator> good =
    base -> value -> base + value;

// Invalid because the inner lambda redeclares "value" from the outer lambda:
// Function<Integer, IntUnaryOperator> bad =
//     value -> value -> value + 1;
~~~

### Case When a Name Matches an Object Field

**Fields are not like local variables.** A lambda parameter may have the same name as a field; in that case, the unqualified name refers to the parameter, while `this.fieldName` refers to the enclosing object's field, if the lambda is in an instance context.

~~~java
// Inside an instance method of a class with field: private int limit = 10;
IntUnaryOperator adjust = limit -> limit + this.limit;
~~~

This is an excerpt; in a `static` context, `this` cannot be used because there is no enclosing instance. Avoid intentionally naming parameters after fields if doing so could confuse readers between the two values.

## 3. Anonymous Classes Have Their Own Scope, So Shadowing Differs

An anonymous class is created with `new Interface() { ... }` or `new BaseClass(...) { ... }`. Inside it is a class declaration with its own members/methods. When declaring a method parameter inside an anonymous class, you can **reuse the name of an outer method's local variable**: the inner name shadows the outer name.

~~~java
import java.util.function.IntUnaryOperator;

// Inside a method:
int offset = 10;

IntUnaryOperator oldStyle = new IntUnaryOperator() {
    @Override
    public int applyAsInt(int offset) {  // VALID
        return offset + 1;              // offset is the parameter, not 10.
    }
};

// Cannot mechanically replace with:
// IntUnaryOperator wrong = offset -> offset + 1;

// Valid replacement preserving the previous computation:
IntUnaryOperator correct = number -> number + 1;
~~~

`oldStyle.applyAsInt(5)` and `correct.applyAsInt(5)` both return **6**. The anonymous class parameter is declared inside a nested class, so shadowing the outer local variable is allowed. When converting to a lambda, that parameter cannot be redeclared with the same name as an existing local in scope.

If you want to **use both variables**, you must avoid shadowing—for instance, naming the parameter `number` and writing `number + offset`. Note that local variables have no `this.offset` syntax: `this` is for instance members, not for accessing a shadowed outer local variable.

## 4. Captured Local Variables: Rules Applying to Both

Capture means a lambda or anonymous class reads a local variable/parameter declared in an outer scope. Java requires that local variable to be **`final` or effectively final**:

- `final`: declared unable to be reassigned.
- *Effectively final*: not marked `final`, yet never reassigned after valid initialization.

~~~java
import java.util.function.IntUnaryOperator;

// Inside a method:
int factor = 3; // effectively final

IntUnaryOperator byLambda = value -> value * factor;

IntUnaryOperator byAnonymous = new IntUnaryOperator() {
    @Override
    public int applyAsInt(int value) {
        return value * factor;
    }
};

// Uncommenting the line below makes both captures invalid:
// factor++;
~~~

**Pitfall 1:** This rule applies to **captured locals**, which does not mean every lambda parameter is automatically `final`. Ordinary parameters can be reassigned inside a lambda body, though doing so should be avoided as it harms readability.

**Pitfall 2:** An **effectively final local reference** can point to a still-mutable object. `list.add(...)` does not reassign `list`, whereas `list = new ArrayList<>()` is a reassignment.

~~~java
import java.util.ArrayList;
import java.util.List;

// Inside a method:
List<String> names = new ArrayList<String>();
Runnable append = () -> names.add("Lan");
append.run(); // Valid; names points to the same object.

// Invalid if uncommented: reassigning a captured local reference.
// names = new ArrayList<String>();
~~~

Do not assume from this that mutating an `ArrayList` from multiple threads is thread-safe. With Streams, callbacks, and asynchronous execution, avoid side effects on shared data; if shared state is required, use appropriate structures or synchronization mechanisms.

## 5. `this` and `super`: Semantic Differences When Refactoring

**Lambda:** in an instance method, `this` refers to the **enclosing class instance** where the lambda appears. `super`, fields, and unqualified method calls are resolved against the enclosing lexical context.

**Anonymous class:** `this` refers to the **anonymous class instance**, because you are inside a method of a separate class. `super` refers to the anonymous class's superclass. To refer to the outer class instance, write `OuterClass.this`.

For example, if the enclosing class has field `label = "outer"` and the anonymous class has field `label = "anonymous"`, then:
- `this.label` inside the lambda is `outer`.
- `this.label` inside the anonymous class is `anonymous`.
- `OuterClass.this.label` inside the anonymous class is `outer`.

In a static method, a lambda does not create an enclosing instance for `this`; an anonymous instance created with `new` still has its own `this` inside its methods.

**Refactoring conclusion:** do not replace an anonymous class with a lambda via find-and-replace if the code uses `this`, `super`, unqualified fields/methods, or depends on object identity. Understand every reference before deciding behavioral equivalence.

## 6. Complete Practice Program Running on an Updated JDK

Create the file **`LambdaNames.java`** with UTF-8 encoding:

~~~java
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;

public class LambdaNames {
    private final String label = "outer";

    void demonstrate() {
        int offset = 10;

        // Lambda reads the outer offset variable.
        IntUnaryOperator lambda = number -> number + offset;

        // Anonymous class has a parameter with the same name as the outer local.
        IntUnaryOperator anonymous = new IntUnaryOperator() {
            @Override
            public int applyAsInt(int offset) {
                return offset + 1;
            }
        };

        System.out.println("lambda result = " + lambda.applyAsInt(5));
        System.out.println("anonymous result = " + anonymous.applyAsInt(5));

        Runnable lambdaThis = () ->
            System.out.println("lambda this = " + this.label);

        Runnable anonymousThis = new Runnable() {
            private final String label = "anonymous";

            @Override
            public void run() {
                System.out.println("anonymous this = " + this.label);
                System.out.println("enclosing this = "
                    + LambdaNames.this.label);
            }
        };

        lambdaThis.run();
        anonymousThis.run();

        IntBinaryOperator add = (left, right) -> left + right;
        System.out.println("sum = " + add.applyAsInt(2, 3));
    }

    public static void main(String[] args) {
        new LambdaNames().demonstrate();
    }
}
~~~

On a vendor-maintained JDK supporting `--release 8`:

~~~text
javac --release 8 -encoding UTF-8 LambdaNames.java
java LambdaNames
~~~

**Exact stdout, in order:**

~~~text
lambda result = 15
anonymous result = 6
lambda this = outer
anonymous this = anonymous
enclosing this = outer
sum = 5
~~~

**Explanation of numbers and names:**

1. The lambda receives `number=5`, adds local `offset=10` -> 15.
2. The anonymous class receives parameter `offset` with value 5, so `offset + 1` -> 6. It does not use the enclosing method's `offset`.
3. `this.label` in the lambda accesses `LambdaNames.label` -> `outer`.
4. `this.label` in the anonymous class accesses its own field -> `anonymous`.
5. `LambdaNames.this.label` explicitly points to the outer instance -> `outer`.
6. `IntBinaryOperator` receives 2 and 3 and computes `2 + 3 = 5`.

All code uses Java 8 APIs and compiles with `--release 8` on JDKs supporting that flag. Targeting Java 8 compilation is distinct from running a production application on an unpatched JVM 8. Runtime policy is an independent project decision.

## 7. Recognizing Errors and Fixing Root Causes

### A. Parameter Name Colliding with Outer Local

~~~java
// Inside a method:
int count = 4;
// IntUnaryOperator wrong = count -> count + 1; // shadowing error
IntUnaryOperator correct = value -> value + count;
~~~

### B. Redeclaring a Local Inside a Lambda Block

~~~java
// Inside a method:
String message = "outer";
// Runnable wrong = () -> { String message = "inner"; }; // error
Runnable correct = () -> {
    String text = message + " value";
    System.out.println(text);
};
~~~

### C. Reassigning a Captured Local Variable

~~~java
// Inside a method:
int offset = 7;
// IntUnaryOperator wrong = n -> n + offset;
// offset++; // If both lines are uncommented, compilation fails.
final int stableOffset = offset;
IntUnaryOperator correct = n -> n + stableOffset;
~~~

### D. Mixing Parameter Types and Names

~~~java
// Invalid: IntBinaryOperator wrong = (int first, second) -> first + second;
IntBinaryOperator good1 = (first, second) -> first + second;
IntBinaryOperator good2 = (int first, int second) -> first + second;
~~~

### E. Replacing an Anonymous Class with a Lambda Changes `this`

~~~java
// Inside an instance method:
// Runnable original = new Runnable() {
//     @Override public void run() {
//         System.out.println(this.toString()); // anonymous instance
//     }
// };
// Runnable replaced = () -> System.out.println(this.toString());
// "this" is now the enclosing class instance, not the same object.
~~~

The snippets in Section 7 are **excerpts to place inside a method**, requiring imports for used types; lines starting with `//` intentionally illustrate **code that becomes invalid if uncommented**. The program in Section 6 is the standalone runnable file with full output.

## 8. Comparing Lambdas and Anonymous Classes

| Criterion | Lambda | Anonymous class |
| --- | --- | --- |
| Target type | Functional interface | Can implement an interface or extend a class |
| Parameter name matching outer local | Not allowed when scopes overlap | Allowed inside a nested class method |
| Capturing outer locals | `final`/effectively final | Also `final`/effectively final |
| `this` in instance context | Enclosing class instance | Anonymous class instance |
| `super` | Enclosing class context | Superclass of the anonymous class |
| Declaring extra fields/methods | No class body | Can have its own fields/methods |
| Object identity guarantee | Do not rely on identity/allocation per evaluation | `new` creates an anonymous class instance |
| Best suited for | Concise behavior for a SAM | Needing own state, extending a class, overriding multiple methods |

When a callback simply represents a transformation or condition, a lambda is usually more readable. If simply forwarding parameters to an existing method, consider a method reference (`System.out::println`). If dedicated instance state or multiple methods are needed, an anonymous class or named class may be more sensible. **Do not take syntactic brevity as proof of behavioral equivalence.**

## 9. Self-Assessment Exercises

1. Write `int base = 7;` and a lambda with parameter `base`; explain the error, then rename the parameter to `value`. Set the body to `value * 2 + base`, test `value=3`; the result must be **13**.
2. In the main example, rename the anonymous class method parameter from `offset` to `number`, and change its body to `number + offset`; for input 5, the output changes from **6** to **15**. Explain the origin of both values.
3. Add `offset++;` before declaring the lambda; analyze why `offset` is no longer effectively final and why the anonymous class, if it captured that local, would also have to obey the rule.
4. Compare the output of `this.label` and `LambdaNames.this.label`; explain why the meaning of `this` changes when switching from an anonymous class to a lambda.
5. Create a two-parameter lambda `(int left, int right)` and try changing it to `(int left, right)`; use type inference rules to explain the compile error.
6. Run `javac --release 8` and `java` on a maintained JDK, compare stdout with Section 6; distinguish bytecode/API compatibility from whether an old runtime still receives security updates.

**Completion criteria:** You can spot variable naming and capture errors at compile time, know what `this` points to, and refactor an anonymous class into a lambda while preserving behavior and readability.

## Authoritative Specification Documents

- Java Language Specification, SE 25, §15.27 Lambda Expressions: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27
- JLS, §6.3 Scope of a Declaration and §6.4 Shadowing and Obscuring: https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4
- JLS, §15.9.5 Anonymous Class Declarations: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.9.5
- Java Compiler `javac`, `--release`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html

The links point to currently applicable specifications and compiler documentation; features newer than Java 8 are explicitly noted so syntaxes across versions are not mixed.
