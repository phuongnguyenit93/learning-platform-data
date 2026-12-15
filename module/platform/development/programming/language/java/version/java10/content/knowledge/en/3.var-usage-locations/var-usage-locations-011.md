# Restriction on Initializer Expressions Referencing the Variable Being Declared with `var` (Java 10+)

## 1. Goal and Core Rule

Starting in Java 10, `var` enables the compiler to **infer the static type of a local variable from its initializer expression**. However, **the initializer expression of a variable declared with `var` must not contain a reference to the variable itself being declared**. This restriction is enforced at **compile time**; the program can never reach that line to produce a runtime error.

Per the Java Language Specification (JLS), section *Local Variable Declarations*, a `var` declaration is a compile-time error if its initializer contains a reference to the variable being declared. This rule still applies in modern Java, including JDK 17+.

After this lesson, you should be able to distinguish:
- **Self-reference inside the initializer**: `var x = x + 1;` — prohibited.
- **Referencing another already initialized variable**: `var y = x + 1;` — valid if `x` has a value and the operation is type-valid.
- **Reusing the same variable after declaration**: `var x = 1; x = x + 1;` — valid because initialization has finished.
- **Accessing a same-named field** via `this.field` or `ClassName.field`: this refers to an object/class member, **not** to the local variable being declared.

This rule is the focus of this lesson. Other `var` restrictions such as `var x = null` or missing initializers are separate rules and should not be confused with the self-reference error.

## 2. Prohibited Self-Reference Examples

The snippets below **intentionally fail to compile**, used solely for error recognition; do not include them in the runnable program later.

~~~java
// Wrong 1: using x itself to produce the initial value for x
var x = x;

// Wrong 2: using x in an addition expression
var x = x + 1;

// Wrong 3: even assigning to x inside the initializer
var x = (x = 10);

// Wrong 4: passing x as a method argument
var x = Integer.toString(x);

// Wrong 5: using x in a branch of a conditional expression
var x = true ? 10 : x;
~~~

Each line is an **independent example**; they are not five declarations of the same name `x` in one block. Running `javac` on a file containing these invalid declarations will fail compilation. Exact error messages may vary across compiler versions and tools; do not rely on verbatim message text to identify the rule.

Most notable is:

~~~java
var number = (number = 10); // Invalid
~~~

At first glance, the assignment expression on the right seems to set `10` into `number`. Yet `var`'s rule **forbids the initializer from containing any reference to the variable being declared**, including a reference on the left-hand side of a nested assignment. This is not a valid variable-initialization trick.

Increment/decrement syntax creates no exception either:

~~~java
var counter = ++counter; // Invalid
var counter = counter++; // Invalid
~~~

Each line here is also a separate example. Declaring `var` does not default the variable to `0` and let you increment it to `1`; **Java local variables do not receive default values automatically** like class fields do.

## 3. Why Does the Error Happen at Compile Time?

For a valid declaration:

~~~java
var amount = 100;      // Compiler infers int
var label = "Java";    // Compiler infers String
~~~

The compiler determines the type of the right-hand expression and assigns that static type to the variable. Writing `var` omits having the programmer type the type name, yet **does not mean the type is decided dynamically at runtime**.

For:

~~~java
var amount = amount + 1; // Wrong: initializer uses amount itself
~~~

The right-hand side attempts to access the very variable being created. The JLS states a direct constraint: a `var` declaration's initializer cannot contain a reference to that variable. The compiler therefore rejects the declaration; it neither needs nor is allowed to guess an initial value or type for the variable.

Do not oversimplify this as Java "never being able to infer a type from any assignment." For example:

~~~java
var amount = (amount = 100); // Still wrong, even though 100 has type int
~~~

In this case, the assignment itself appears to carry type information, yet it **still violates the ban on referencing the variable inside its initializer**. The language rule alone suffices to flag an error, regardless of how a compiler orders its internal analysis phases.

### Difference from the Definite Assignment Rule

Java also enforces **definite assignment**: before reading a local variable's value, the compiler must prove the variable has been assigned along every execution path reaching that read.

The following example uses an explicit type and is still invalid:

~~~java
int count = count + 1; // Wrong: reads count before a value is assigned
~~~

Hence, **merely changing `var` to `int` does not fix ordinary self-reference**. You must change how the initial value is produced, for example:

~~~java
int count = 0;
count = count + 1;
~~~

Important distinction:
- For `var`, the JLS enforces a **dedicated ban** on any reference to the variable within its initializer.
- For explicit types, data-type rules and definite assignment still apply; each expression must be evaluated under Java's rules.
- Both checks happen at compile time, yet they are **not identical**. Do not assume every nested assignment with an explicit type behaves the same as with `var`.

## 4. Proper Fixes Depending on Intent

### Approach 1: Initialize from an Independent Value, Then Update

~~~java
var counter = 0;      // int
counter = counter + 1; // Valid
counter++;             // Valid
System.out.println(counter); // 2
~~~

At declaration time, `counter` receives `0` from an expression that does not reference itself. Updates in subsequent statements are valid because the variable is already initialized.

### Approach 2: Use Another Existing Variable

~~~java
var original = 10;
var increased = original + 5;  // increased is inferred as int
System.out.println(increased); // 15
~~~

The initializer for `increased` only reads `original`, a different variable that is already initialized. There is no self-reference.

If the source variable has not been assigned yet, a **definite assignment** error can still occur:

~~~java
int original;
// var increased = original + 5; // Wrong: original has not been assigned yet
original = 10;
var increased = original + 5;    // Valid
~~~

This is a separate issue from `increased` referencing itself.

### Approach 3: Compute the Value in an Independent Method

~~~java
static int initialValue() {
    return 40;
}

// Inside another method:
var answer = initialValue() + 2; // int, equals 42
~~~

The snippet above **illustrates the context of a class having `initialValue()` and a method containing the `answer` declaration**. It is valid because the initializer does not reference `answer`; calling another method simply supplies a value of a known type.

If iterative calculation is needed until a condition is met, declare the initial value before the loop and update it inside subsequent steps:

~~~java
var sum = 0;
for (var i = 1; i <= 3; i++) {
    sum += i;
}
System.out.println(sum); // 6
~~~

The `for` loop's `i` is also initialized independently with `1` before being used in the condition and update step.

## 5. Easily Confused Case: Field and Local Variable with the Same Name

Suppose a class has a field `score`. If inside a method you write:

~~~java
class ScoreExample {
    private int score = 20;

    void print() {
        // var score = score + 1; // Wrong: score here does not resolve to the field
    }
}
~~~

The local variable `score` in the declaration shadows the same-named field in its scope. Writing `score` on the right-hand side can reference the local variable being declared; do not expect the compiler to automatically pick the field to complete the initializer.

The clear and valid way:

~~~java
class ScoreExample {
    private int score = 20;

    void print() {
        var score = this.score + 1; // Read the field using this.score
        System.out.println(score); // 21
    }
}
~~~

Here:
- `score` on the left is the **new local variable**.
- `this.score` on the right is the **object's field**, not that local variable.
- The expression `this.score + 1` has type `int`, so `var score` is inferred as `int`.

For a `static` field, you can use the class name:

~~~java
class LimitExample {
    private static final int LIMIT = 100;

    void print() {
        var limit = LimitExample.LIMIT - 1;
        System.out.println(limit); // 99
    }
}
~~~

Choosing distinct names, or explicitly using `this.field`/`ClassName.field`, prevents readers from confusing a **new declaration** with **reading existing state**.

## 6. Complete, Immediately Runnable Java 17+ Example

Create **VarSelfReferenceDemo.java** with the following content:

~~~java
public class VarSelfReferenceDemo {
    private int score = 20;
    private static final int DEFAULT_BONUS = 5;

    private static int doubleValue(int value) {
        return value * 2;
    }

    private void demonstrate() {
        var base = 10;                   // Infers int
        var total = base + 3;            // Reads another existing variable
        total = total + 2;               // Reads total again after initialization
        var doubled = doubleValue(total); // No self-reference

        var score = this.score + 1;      // Reads same-named field via this
        var bonus = VarSelfReferenceDemo.DEFAULT_BONUS;

        var label = "Java";
        label = label + " 10";           // Updates after initialization

        System.out.println("base = " + base);
        System.out.println("total = " + total);
        System.out.println("doubled = " + doubled);
        System.out.println("field score = " + this.score);
        System.out.println("local score = " + score);
        System.out.println("bonus = " + bonus);
        System.out.println("label = " + label);
    }

    public static void main(String[] args) {
        new VarSelfReferenceDemo().demonstrate();
    }
}
~~~

Open a terminal in the folder containing the file using JDK 17 or higher:

~~~bash
javac VarSelfReferenceDemo.java
java VarSelfReferenceDemo
~~~

**Exact output:**

~~~text
base = 10
total = 15
doubled = 30
field score = 20
local score = 21
bonus = 5
label = Java 10
~~~

Explanation:
1. `base` and `total` are both inferred as `int`; `total` relies on **another variable** `base`.
2. `total = total + 2` is valid because it comes **after** declaring and initializing `total`.
3. `doubled` is created from a method's return value, without referencing `doubled` itself inside the initializer.
4. `var score = this.score + 1` reads field `score = 20` and creates a local variable holding `21`.
5. `var bonus = VarSelfReferenceDemo.DEFAULT_BONUS` reads a declared static field. There is no self-reference to `bonus`.
6. `label` is inferred as `String` and later updated with a string of the same type. `var` does not make types dynamically change.

This example depends on no external libraries or preview features.

## 7. Hidden References Inside Complex Expressions Are Also Prohibited

The JLS condition is that **the initializer contains a reference to the variable being declared**, not solely when the variable sits directly after `=`.

The following examples **intentionally fail to compile**, evaluated line by line independently:

~~~java
var result = Math.max(1, result);          // Inside argument list
var result = (result == 0) ? 1 : 2;        // Inside condition
var result = (result = 100);               // On the left of a nested assignment
var result = Integer.valueOf(result);      // Inside factory call
var result = (Runnable) () -> System.out.println(result);
                                            // Inside a lambda within the initializer
~~~

The lambda line in particular also involves lambda local-variable capture rules. Even though casting the lambda to `Runnable` provides a **target functional interface**, it still contains a reference to `result` itself inside its initializer, making it invalid.

A valid way to write it if the goal is simply creating and running a task:

~~~java
var message = "ready";
var task = (Runnable) () -> System.out.println(message);
task.run(); // ready
~~~

Here, `task`'s initializer references a **different** variable `message`, which is already initialized. `message` is never reassigned, so it satisfies the *effectively final* requirement for local variables captured by a lambda. `task` is inferred as `Runnable` from the explicit cast.

**Note:** if you just need a lambda, a more readable declaration is usually `Runnable task = () -> System.out.println(message);`, because writing `var task = () -> ...` directly has no target functional interface and fails a different type inference rule as well.

## 8. Distinguishing Self-Reference from Other `var` Errors

| Declaration Snippet | Outcome | Explanation |
| --- | --- | --- |
| `var n = n + 1;` | Compile-time error | Initializer contains a reference to `n` itself |
| `var n = (n = 1);` | Compile-time error | Self-reference in a nested assignment is still forbidden |
| `var n = 1; n++;` | Valid | `n` is used only after it has been initialized |
| `var a = 1; var b = a + 1;` | Valid | `b` uses a different variable `a` |
| `var n = null;` | Compile-time error | Cannot infer a type from an expression of null type; **not** a self-reference error |
| `var n;` | Compile-time error | Missing initializer expression |
| `var n = new int[]{1, 2};` | Valid | Array creation expression has type `int[]`, no self-reference |
| `var n = this.score;` | Valid in an instance method with matching `score` field | Reads the object's field, not local variable `n` |
| `var n = n == null ? 1 : 2;` | Compile-time error | Even though branches return a concrete type, the initializer still references `n` |

Both **`var` and explicit types obey static type checking**. They do not turn Java into a dynamically typed language. The key takeaways here are the specific ban on `var` initializers and the principle of reading a local variable only after it holds a valid value.

### A Case Requiring Name and Scope Checks

Example with a field and local variable of the same name:

~~~java
class OrderExample {
    private int amount = 12;

    void demonstrate() {
        // var amount = amount + 1; // Wrong: references the local variable being declared
        var amount = this.amount + 1; // Right: field and local are distinct
        System.out.println(amount);   // 13
    }
}
~~~

In `OrderExample`, only the uncommented line compiles. Placing both same-named declarations in the same block would also trigger a duplicate variable declaration error; that is why the invalid example is commented out.

## 9. Code-Reading Exercises

**Exercise 1.** Which snippet compiles?

~~~java
// A (independent):
var count = count + 1;

// B (independent):
var count = 1;
count = count + 1;
~~~

**Answer:** Only B. In A, the initializer references the new variable itself; B starts with `1` and reuses `count` afterward.

**Exercise 2.** Why does this line still fail, even though the right-hand side contains constant `42`?

~~~java
var answer = (answer = 42);
~~~

**Answer:** The initializer contains a reference to `answer`. The JLS forbids even self-assignment inside the initializer, preventing it from being used to "trick" type inference.

**Exercise 3.** Is this snippet valid?

~~~java
var first = 4;
var second = first * 3;
second = second + first;
System.out.println(second);
~~~

**Answer:** Yes. Both `first` and `second` infer `int`; stdout is `16`. `second` is reused only in a statement after initialization.

**Exercise 4.** In an instance method of a class with field `price`, what should you write to create a local variable `price` one unit higher than the field?

~~~java
var price = this.price + 1;
~~~

**Answer:** Use `this.price` to refer specifically to the field; `price` on the left is the local variable being declared.

**Exercise 5.** Is `var value = null;` an example of self-reference?

**Answer:** No. It is a failure to infer a type from a standalone `null`. Identifying the distinct cause leads to the proper fix: replace the initializer with a sufficiently typed expression, or choose an explicit type for a reference variable that needs to accept `null`.

## 10. Takeaways for Writing Modern Java

- With `var`, **the entire initializer expression must be independent of the variable being declared**.
- Use a literal, method result, object creation expression, explicitly qualified field, or **another already initialized variable** to compute the first value.
- If you want to update based on an earlier value, finish initialization first and then write `x = ...x...`, `x++`, or `x += ...`.
- Local variables do not get default values merely from using `var`; type checking and definite assignment are never bypassed.
- When a field and local variable share a name, use `this.field` or `ClassName.field` as appropriate to avoid accidental self-reference.

**Specification sources for reference:** [Java Language Specification, §14.4 – Local Variable Declarations (Java 17)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.4) and [§16 – Definite Assignment](https://docs.oracle.com/javase/specs/jls/se17/html/jls-16.html). The core rules covered here remain present in newer Java specifications.
