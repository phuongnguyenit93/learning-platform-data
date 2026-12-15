# Restriction on Multiple Variables in a Single `var` Declaration (Java 10+)

## 1. Core Rule

In Java, when using `var` to **infer the type of a local variable from an initializer expression**, each **declaration** may introduce only **one variable**. You cannot use commas to declare multiple variables in the same `var` statement, even if all of them have the same value type.

~~~java
var first = 1;                 // Valid: one variable with an initializer
var second = 2;                // Valid: a separate declaration

// INVALID: the examples below do not compile.
// var a = 1, b = 2;
// var name = "Java", year = 10;
// final var min = 1, max = 5;
~~~

Here a **declaration** is a variable declaration construct, while the **initializer expression** is the value on the right-hand side of `=`. For example, `var a = 1, b = 2;` has two *variable declarators* (`a = 1` and `b = 2`), so it is invalid. Having both values be `int` does **not** create an exception.

This rule began in Java 10 and **remains enforced by the Java Language Specification in modern Java versions**. It is a compile-time error, not a runtime error; the typical compiler message is:

~~~text
'var' is not allowed in a compound declaration
~~~

The restriction applies to **the number of variables in a single `var` declaration**, not the total number of variables allowed in a method, a block, or a line of text. Writing two declarations separated by `;` is valid, even if placed on the same line (discouraged for readability).

## 2. Comparison with Explicit Type Declarations

Declarations using an **explicit type** can still use commas to declare multiple variables of the same type:

~~~java
int left = 1, right = 2;           // Valid: same int type
String firstName = "An", lastName = "Nguyen"; // Valid: same String type
~~~

In this form, the type written at the beginning applies to all declared variables. For instance, in `int a = 1, b = 2;`, both `a` and `b` are `int`.

If you want to use `var`, you must **separate each declaration**:

~~~java
var left = 1;       // int
var right = 2;      // int

var firstName = "An";      // String
var attemptCount = 10;     // int
~~~

Separating them also allows each variable to have a different inferred type. `var` is not dynamic typing: after inference, each variable retains a static type checked by the compiler like an ordinary declaration.

| Intent | Valid Form | Invalid Form |
| --- | --- | --- |
| Two `int` variables in one declaration | `int a = 1, b = 2;` | `var a = 1, b = 2;` |
| Two independently inferred variables | `var a = 1; var b = 2;` | `var a = 1, b = 2;` |
| Two variables of different types | `var a = 1; var b = "hi";` | `var a = 1, b = "hi";` |
| Two local `final` variables | `final var a = 1; final var b = 2;` | `final var a = 1, b = 2;` |

`final` restricts **reassigning a variable**, yet it does not lift the "one variable per `var` declaration" rule.

## 3. Inside Traditional `for` Loops

The initialization part of a `for` loop can contain a local variable declaration. Consequently, `var`'s restriction applies there as well.

~~~java
// DOES NOT COMPILE: one var declaration contains two variables.
// for (var i = 0, j = 5; i < j; i++, j--) {
//     System.out.println(i + ":" + j);
// }
~~~

If both variables share the same type, use an explicit type:

~~~java
for (int i = 0, j = 5; i < j; i++, j--) {
    System.out.println(i + ":" + j);
}
~~~

Output:

~~~text
0:5
1:4
2:3
~~~

The part `int i = 0, j = 5` is valid because it uses the explicit type `int`. The part `i++, j--` **remains valid**: the comma there separates **update expressions**, rather than introducing extra variables in a `var` declaration. These are two different syntactic positions.

If you want type inference for both, declare them separately before the loop:

~~~java
var i = 0;
var j = 5;
for (; i < j; i++, j--) {
    System.out.println(i + ":" + j);
}
~~~

Note the scope difference: declaring `int i, j` directly inside `for` limits both variables to the loop's scope; declaring `var i` and `var j` outside keeps them alive in the enclosing block's scope after the loop ends.

In `for-each` loops, each loop variable declaration also has a single variable; this syntax is valid:

~~~java
for (var value : java.util.List.of(2, 4, 6)) {
    System.out.println(value);
}
~~~

There is no `for (var key, value : entries)` syntax to declare two loop variables simultaneously. If you need both keys and values from a `Map`, you can iterate over each `Map.Entry<K, V>` and call `entry.getKey()` and `entry.getValue()`.

## 4. Distinguishing Commas in Declarations from Commas in Expressions

**Not every comma to the right of `var` is prohibited.** Java only forbids multiple *declarators* within the **same declaration** typed with `var`.

~~~java
var numbers = java.util.List.of(1, 2, 3);     // Valid: one variable numbers
var point = new int[] {10, 20};               // Valid: one variable point
var pair = java.util.Map.entry("code", 200);   // Valid: one variable pair
~~~

In these examples, the commas separate **method arguments** or **array elements** inside the initializer expression. They do not declare additional variables.

Conversely:

~~~java
// DOES NOT COMPILE because the comma separates two variables.
// var numbers = java.util.List.of(1, 2), other = java.util.List.of(3, 4);
~~~

The question to check when reading code is: *After the comma, is Java starting a second variable declaration, or simply continuing the initializer expression of the same variable?*

## 5. Complete Runnable Program

Save as **`VarDeclarationLimitDemo.java`**:

~~~java
import java.util.List;

public class VarDeclarationLimitDemo {
    public static void main(String[] args) {
        var first = 1;
        var second = 2;
        var words = List.of("Java", "10");

        System.out.println("sum=" + (first + second));
        System.out.println("words=" + words);

        // Two variables in one declaration using an explicit type.
        for (int i = 0, j = 3; i < j; i++, j--) {
            System.out.println("pair=" + i + "," + j);
        }

        // One inferred loop variable.
        for (var word : words) {
            System.out.println("word=" + word);
        }
    }
}
~~~

Compile and run with JDK 17+ (the program also works from Java 10 onward):

~~~bash
javac VarDeclarationLimitDemo.java
java VarDeclarationLimitDemo
~~~

Exact `stdout`:

~~~text
sum=3
words=[Java, 10]
pair=0,3
pair=1,2
word=Java
word=10
~~~

Why are there no errors? `first`, `second`, and `words` are three **separate** `var` declarations; `i` and `j` use the explicit type `int` in one `for` declaration; and `word` is a single loop variable.

## 6. Fixing Compiler Errors About Compound `var` Declarations

If you encounter `'var' is not allowed in a compound declaration`, locate the statement declaring multiple variable names under one `var`. Choose one of two fixes:

**Option A — Keep `var`, split the declarations:** suitable when each variable needs independent type inference.

~~~java
// Instead of: var min = 1, max = 10;
var min = 1;
var max = 10;
~~~

**Option B — Use an explicit type, keep the compound declaration:** suitable when the variables genuinely share a type and the compound form stays clear.

~~~java
int min = 1, max = 10;
~~~

If reassignment must be prevented, choose `final var min = 1; final var max = 10;` or `final int min = 1, max = 10;`. Both obey the declaration rules.

**Common thinking errors:**

- "Both expressions return `int`, so `var a = 1, b = 2;` should work." False: the restriction checks the **number of variables**, not whether they share a type.
- "All commas are forbidden when using `var`." False: `var list = List.of("a", "b");` is completely valid because it declares only one variable.
- "You can put `var` in any declaration position just like `int`." False: `var` is mainly for local variable type inference in Java-permitted locations, such as blocks, `for` headers, or `for-each`.
- "`final var` is an exception allowing multiple variables." False: `final` does not alter this rule.

## 7. Self-Check Questions

Identify which lines are valid and why (evaluate each line independently):

~~~java
// A
var x = 1, y = 2;

// B
int x = 1, y = 2;

// C
var list = List.of(1, 2);

// D
final var x = 1, y = 2;

// E
var x = 1; var y = 2;
~~~

**Answer:** A is invalid (two variables in one `var` declaration); B is valid (`int` allows compound declarations); C is valid assuming `import java.util.List;` (only one variable; the comma belongs to the argument list); D is invalid (adding `final` does not change the restriction); E is valid (two `var` declarations separated by `;`, though putting them on separate lines improves readability).

**Remember:** With `var`, **one declaration = one variable with an initializer expression**. To declare multiple variables, split them into multiple `var` statements or write an explicit type when appropriate.

### Official Reference

- [Java Language Specification, §14.4 — Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.4): explicitly specifies a compile-time error when a `var` declaration has more than one *VariableDeclarator*.
