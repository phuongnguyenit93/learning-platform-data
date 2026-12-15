# `var` in Java's Lexical System

## 1. What is `var`, and why must it be understood in context?

Java 10 introduced `var` into local variable declaration syntax so the compiler can infer the type from the initializer expression. However, the topic **"`var` in Java's Lexical System"** is not just about shortening declaration statements. More importantly, it is about distinguishing **what role the word `var` plays when source code is tokenized**: when it acts as a contextual keyword, when it is a valid identifier, and when it cannot be used as a type name.

Desired outcomes:

- Distinguish identifier, reserved keyword, and contextual keyword.
- Recognize `var` in local-variable type declaration positions, lambda parameters, and related modern Java constructs.
- Explain why `int var = 5;` or a method named `var()` is valid while `class var {}` is invalid.
- Distinguish the lexical meaning of `var` from compile-time **static type** inference.
- Read, compile, and predict the output of Java 17+ examples, along with intentionally invalid cases.

This content uses only **rules still applicable in modern Java**. Recent editions of the Java Language Specification (JLS) standardized the term *contextual keyword*; therefore, be careful when reading descriptions from early Java 10 documentation.

## 2. From source code to tokens

The compiler does not directly understand the business meaning of a character sequence. It applies lexical rules to recognize elements such as identifiers, keywords, literals, operators, and separators; only afterward does it parse syntax and check semantics.

~~~text
Java source text (Unicode)
    ↓ process Unicode escapes / line terminators
Input character stream
    ↓ lexical analysis, skipping whitespace/comments as appropriate
Tokens: identifier / keyword / literal / operator / separator
    ↓ syntactic parsing by position
Declarations, expressions, methods, types, lambdas, patterns...
    ↓ semantic analysis and type checking
Valid program or compile error
~~~

Example:

~~~java
var count = 10;
~~~

| Source part | Role |
| --- | --- |
| `var` | **Contextual** keyword, recognized in the `LocalVariableType` position. |
| `count` | `Identifier` naming the variable. |
| `=` | Assignment operator. |
| `10` | Integer literal, in this example of type `int`. |
| `;` | Separator terminating the statement. |

**Tokenization and type inference are two separate steps.** Seeing `var` at the start of a declaration does not create a new data type. The compiler still has to determine the type of the initializer `10`, and then assign type `int` to `count` at compile time.

## 3. Where `var` sits among keywords and identifiers

### 3.1. Reserved keyword, contextual keyword, identifier

In the modern JLS, these concepts are distinguished as follows:

| Category | Examples | Key rule |
| --- | --- | --- |
| **Reserved keyword** | `class`, `int`, `return`, `final` | Cannot be used with that spelling as a regular identifier. |
| **Contextual keyword** | `var`, `record`, `yield` | Treated as a keyword in designated syntactic positions; elsewhere can act as an identifier according to applicable rules. |
| **Identifier** | `total`, `username`, sometimes `var` itself | Name used for variables, methods, packages, and allowed entities. |

According to **JLS `3.9`** of Java 25/26, `var` belongs to **ContextualKeyword**, not **ReservedKeyword**. Concluding that "`var` is a keyword forbidden in every naming position" is therefore **incorrect**.

Documentation from the Java 10 era may call `var` a *restricted type name* / *reserved type name* or phrase it as "not a keyword." Those phrasings aimed to emphasize that `var` is not reserved in every context. When describing the **modern Java specification**, the standard term is **contextual keyword**; it still preserves the crucial point that `var` is restricted when naming types.

### 3.2. `Identifier` vs. `TypeIdentifier`

An `Identifier` is a name built from characters Java permits at the start and continuation of an identifier. Java is case-sensitive, supports Unicode characters, and forbids an identifier from having the same spelling as a reserved keyword, a boolean literal, or the `null` literal.

JLS `3.8 defines a separate rule for **TypeIdentifier**. In modern Java:

~~~text
TypeIdentifier:
    Identifier but not:
    permits, record, sealed, var, yield
~~~

A **TypeIdentifier** is used as the name of a class, interface, generic type parameter, etc. Because `var` is excluded from `TypeIdentifier`:

- `var` can validly serve as a **variable name** or **method name**.
- `var` **is invalid as the name of a class, interface, record, enum, or type parameter**.
- The syntax `var name = expression;` does not use a type named `var`; it uses the language's **LocalVariableType** rule.

Distinguish two conditions: a character sequence may qualify as an identifier in one context, yet **fail to qualify as a TypeIdentifier** in a type-declaration context.

### 3.3. Contexts where `var` carries special syntactic meaning

In Java today, the grammar uses `var` at specific positions:

1. **`LocalVariableType`**: local variable declarations with inferred types, introduced in **Java 10**.
2. **`LambdaParameterType`**: lambda parameter type declarations using `var`, added in **Java 11**.
3. Certain inferred-type variable patterns in **nested record patterns**, built on local-variable grammar in newer Java (Java 21+).

Later sections illustrate each case, while the central focus throughout remains **lexical meaning and name distinctions**.

## 4. `var` in valid positions

### 4.1. `var` in a local variable type position

~~~java
// Statements inside a method body:
var title = "Java"; // String
var count = 10;     // int
final var limit = 3; // final int
~~~

Here the `var` token starts a local variable declaration. It tells the compiler to infer the type from the initializer expression. `final` retains its usual meaning of forbidding variable reassignment and does not create a special "`final var`" type.

### 4.2. `var` as a variable name

~~~java
// Inside a method body:
int var = 5;
System.out.println(var); // 5

var total = 10; // var is type-inference syntax, total is the variable name
~~~

`int var = 5;` is valid because `var` here is in a **variable-name position** and is treated as an identifier. The variable still carries the declared `int` type.

Notably, the following snippet is **valid**, even though it should not be used in production code due to poor readability:

~~~java
var var = 9;
System.out.println(var); // 9
~~~

The two `var` tokens perform two different roles in the same declaration:

- First `var`: contextual keyword at `LocalVariableType`.
- Second `var`: variable name (identifier).
- `9`: initializer giving the variable type `int`.

### 4.3. `var` as a method name

~~~java
class Calculations {
    static int var() {
        return 7;
    }
}
~~~

The method name `var` is valid. The call `var()` is recognized via method-invocation syntax; it differs from using a variable-name expression `var` without parentheses.

Inside another method, a local variable named `var` and a method call `var()` can coexist without ambiguity: Java distinguishes them by grammatical position and parentheses.

### 4.4. `var` can appear in package names

Package name components follow appropriate identifier rules, so having a component spelled `var` can be valid. However, naming a package that way is confusing and should not be chosen intentionally in new projects. This **does not** alter the `TypeIdentifier` restriction on class/interface names.

## 5. Why is `class var` invalid?

The lines below are **intentionally wrong**; they are error-identification examples, not a runnable program:

~~~java
// class var {}            // INVALID: class name requires TypeIdentifier
// interface var {}        // INVALID: interface name requires TypeIdentifier
// enum var { ACTIVE }     // INVALID: enum name requires TypeIdentifier
// record var(int x) {}    // INVALID: record name requires TypeIdentifier
// class Box<var> {}       // INVALID: generic type parameter name requires TypeIdentifier
~~~

Replace with valid, clearly meaningful type names:

~~~java
class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T getValue() {
        return value;
    }
}
~~~

The names `Box` and `T` both qualify as `TypeIdentifier`. The word `var` cannot be used in place of `T` to mean an "auto-inferred type parameter."

Nor can you replace a type name with `var` in positions that **do not support local-variable type inference**:

~~~java
class WrongPlaces {
    // private var id = 1;               // INVALID: field
    // static var shared = 10;           // INVALID: static field
    // public var calculate() { return 1; } // INVALID: return type
    // void process(var input) {}        // INVALID: regular method parameter
    // WrongPlaces(var id) {}            // INVALID: constructor parameter
}
~~~

These cases involve **both syntactic position and type rules**; they do not mean `var` is a reserved keyword like `class` or `int`.

## 6. Character sequence parsing: whitespace, token boundaries, and case sensitivity

### 6.1. `varName` is a single identifier

~~~java
var name = "An";  // first two tokens: var, name
int varName = 1;  // "varName" is a single identifier
int variable = 2; // "variable" is a single identifier
~~~

The lexer **does not** split `varName` into `var` + `Name`. Java uses the longest matching token rule; meanwhile, recognizing a contextual keyword requires valid context and token boundaries.

If you write:

~~~java
// varcount = 10;
~~~

this is an assignment to a name `varcount`, **not** a declaration `var count = 10;`. If `varcount` has not been declared, the compiler reports an undeclared variable error.

When declaring with `var`, the simple, correct, and readable way is to put a space between `var` and the variable name: `var count = 10;`.

### 6.2. `var` differs from `Var`

Java is case-sensitive:

~~~java
class Var {
    // The class name Var is valid because it differs from the lowercase string var.
}
~~~

Inside a method body of the class, you can write:

~~~java
Var first = new Var(); // Var is a class name
var second = new Var(); // var is inference syntax; second has type Var
~~~

There is no rule that automatically turns capitalized `Var` into the contextual keyword `var`.

### 6.3. The letters `var` inside strings and comments are not declaration tokens

~~~java
String label = "var"; // three characters of a String literal
// var inside a comment is just comment text
~~~

You should not check keyword usage by searching for every "var" substring in source code; an accurate analyzer must understand tokens and context.

## 7. Uses of `var` still valid in modern Java

### 7.1. Local variable declarations, loops, and resources

~~~java
// Illustrative statements placed inside a method:
var value = "Java"; // String

for (var index = 0; index < 2; index++) {
    System.out.println(index);
}

for (var item : java.util.List.of("A", "B")) {
    System.out.println(item);
}

try (var reader = new java.io.StringReader("OK")) {
    System.out.println((char) reader.read());
}
~~~

The snippet above illustrates syntactic positions where Java allows `var`. With `for-each`, the compiler knows the element type from the iterable or array type; no `= ...` initializer is needed in the loop header. With `try-with-resources`, the resource must satisfy language rules and I/O methods may require exception handling.

### 7.2. Lambdas with `var` parameter type (Java 11+)

~~~java
java.util.function.Function<String, Integer> length =
        (var text) -> text.length();
System.out.println(length.apply("Java")); // 4
~~~

`var` in `(var text)` is lambda parameter type syntax, **not** declaring a type named `var`. The lambda needs a context with a suitable functional type. When there are multiple parameters, use a consistent declaration style:

~~~java
java.util.function.BiFunction<Integer, Integer, Integer> add =
        (var left, var right) -> left + right;
System.out.println(add.apply(2, 3)); // 5

// (var left, int right) -> left + right
// INVALID: mixing var with explicit types in the same lambda parameter list.
~~~

The `var` lambda parameter feature belongs to Java 11 and should not be misattributed to Java 10.

### 7.3. `var` in nested record patterns (Java 21+)

Modern Java also supports type-inference syntax for components of record patterns:

~~~java
record Message(String text, int priority) {}

Object input = new Message("Java", 2);
if (input instanceof Message(var text, var priority)) {
    System.out.println(text + ": " + priority);
}
~~~

This is a **syntax-illustration snippet**: the record declaration must be placed in a valid position in the program and the statements inside an appropriate method/block. `var` infers the type of the pattern component (nested pattern), not a type name. Do not conflate this example with arbitrary top-level `instanceof var value`.

## 8. Lexical role does not override type-inference rules

Even when `var` is allowed at a syntactic position, a declaration can still be **invalid** because the initializer does not allow determining a type:

~~~java
var count = 10;            // valid: count has type int
count = 20;                // valid
// count = "twenty";       // INVALID: String cannot be assigned to int

// var unknown;           // INVALID: missing initializer
// var absent = null;     // INVALID: standalone null has no suitable type
// var values = {1, 2};   // INVALID: bare array initializer
// var fn = x -> x + 1;   // INVALID: lambda lacks target type
~~~

Other common errors and fixes:

| Intentionally invalid snippet | Reason | Fix |
| --- | --- | --- |
| `var a = 1, b = 2;` | `var` does not support declaring multiple variables in one statement. | `var a = 1; var b = 2;` |
| `var values[] = new int[2];` | `[]` cannot be appended after the variable name when using `var`. | `var values = new int[2];` |
| `var result = null;` | Cannot infer a type from standalone `null`. | `String result = null;` if that is the intent. |
| `var fn = String::length;` | Method reference has no target type. | `Function<String, Integer> fn = String::length;` |
| `var self = self + 1;` | Initializer self-references the variable being declared. | Initialize from an expression with existing data or declare an explicit type properly. |

The fact that Java remains statically typed is evident right in `var count = 10;`: `count` always has type `int` and does not turn into `String` upon assignment. There is no special runtime type named `var` akin to dynamically typed languages.

## 9. Complete demonstration program, runnable with Java 17+

Create a file named **`VarLexicalDemo.java`**:

~~~java
import java.util.function.Function;

public class VarLexicalDemo {
    // var is a valid method name.
    static int var() {
        return 7;
    }

    static int sameSpelling() {
        // first var: inferred type; second var: variable name.
        var var = 9;
        return var;
    }

    public static void main(String[] args) {
        var count = 2;
        int var = 5; // var is a variable name
        var total = count + var;
        var prefix = "Java";

        // Lambda var parameter requires Java 11+.
        Function<String, Integer> size = (var text) -> text.length();

        System.out.println("count=" + count);
        System.out.println("local named var=" + var);
        System.out.println("method named var=" + var());
        System.out.println("total=" + total);
        System.out.println("lambda length=" + size.apply(prefix));
        System.out.println("same spelling=" + sameSpelling());
    }
}
~~~

In the directory containing the file, run:

~~~bash
javac VarLexicalDemo.java
java VarLexicalDemo
~~~

**Exact stdout:**

~~~text
count=2
local named var=5
method named var=7
total=7
lambda length=4
same spelling=9
~~~

Explanation:

1. `var count = 2;` uses `var` in the `LocalVariableType` context; `count` has type `int`.
2. `int var = 5;` uses the word `var` as a valid variable name.
3. `var()` invokes the method named `var` and returns `7`.
4. `total` receives type `int` from the expression `count + var`.
5. `(var text)` is used with the functional interface `Function<String, Integer>` to infer `text` as `String`.
6. `var var = 9;` in `sameSpelling()` demonstrates that two identically spelled tokens can play two different syntactic roles.

The program produces deterministic output, independent of operating system or collection ordering. This is a standalone Java 17+ example that can be copied and executed; the snippets marked intentionally wrong in earlier sections are excluded from this file.

## 10. Compatibility and common misconceptions

One design reason for making `var` contextual was to limit impact on existing code with variable, method, or package names matching `var`. Those identifiers can remain valid when upgrading Java versions; code using `var` as a **type name**, however, must be renamed for compatibility with Java 10+.

| Misconception | Accurate fact |
| --- | --- |
| "`var` is a reserved keyword like `int`." | Under the modern JLS, `var` is a **contextual keyword**. |
| "You can write `class var` because `var` is not reserved in every context." | False: `var` is excluded from `TypeIdentifier`. |
| "`var` cannot be a variable or method name." | It can, though it hurts readability and should not be used for new names. |
| "`varName` starts with the `var` keyword." | `varName` is a single independent identifier. |
| "Capitalized `Var` behaves like `var`." | Java is case-sensitive; `Var` can be a valid class name. |
| "`var` creates dynamic typing." | Variables still receive a **static type** at compile time. |
| "Using `var` in a valid position works with any initializer." | No: missing initializer, standalone `null`, lambdas without a target type, etc. still fail. |
| "`var` in lambdas is a Java 10 feature." | `var` lambda parameter syntax was added in **Java 11**. |
| "My IDE highlights `var` like a keyword, so every use is a keyword." | Behavior depends on syntax and context, not editor syntax highlighting. |

In production code, even though Java permits `int var = 5;`, prefer meaningful variable names like `count`, `retryLimit`, and `sourcePath`. Use `var` in a type-inference position when the initializer makes the type obvious enough, such as `var users = new ArrayList<String>();`. When you want to emphasize an interface type in a variable's signature, an explicit type like `List<String> users = new ArrayList<>();` may be more readable.

## 11. Exercises and solutions

**Exercise 1.** Given the declarations:

~~~java
int var = 2;
var count = 3;
var varName = count + var;
~~~

Where does `var` act as a contextual keyword, and where as an identifier?

**Solution:** `var` in `int var` is a variable name; `var` at the start of the next two declarations is type-inference syntax. `varName` is a standalone identifier and is not split into `var` and `Name`.

**Exercise 2.** Classify:

~~~java
// class var {}        // (A)
// class Var {}        // (B)
// var var = 8;        // (C) inside a method
// int var = 8;        // (D) inside a method
~~~

**Solution:** (A) is invalid because `var` is not a `TypeIdentifier`; (B) is valid; (C) and (D) are each valid when considered independently and without redeclaring in the same scope.

**Exercise 3.** Why is `var name = null;` invalid while `String name = null;` can be valid?

**Solution:** With `var`, the compiler must infer the type from the initializer, whereas standalone `null` does not suffice for that rule. With `String`, the type is explicitly declared.

**Exercise 4.** Can a generic type parameter `T` be renamed to `var`?

**Solution:** No. Type parameter names require a `TypeIdentifier`, and `var` is excluded from that set of names.

**Exercise 5.** In the demonstration program, why can `var` and `var()` be used simultaneously?

**Solution:** Variable names and method names are interpreted according to distinct grammatical contexts; method calls use parentheses `()`.

**Exercise 6.** Which points are valid in Java versions newer than Java 10?

**Solution:** The declaration `var x = 1;` remains valid; `var` is a contextual keyword per the modern JLS; `var` in lambda parameters is supported since Java 11; `var` syntax in nested record patterns works in Java 21+.

## 12. Official technical resources

- [Java Language Specification 26 — Chapter 3, Lexical Structure (`3.8, `3.9)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-3.html): identifiers, contextual keywords, `TypeIdentifier`, tokenization rules.
- [Java Language Specification 26 — `14.4 Local Variable Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html): role of `LocalVariableType`, initializers, and errors when using `var`.
- [Java Language Specification 26 — `15.27 Lambda Expressions](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.27): lambda parameters and target types.
- [Oracle Java 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): how to apply `var` in Java code.
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): design of the feature from Java 10.

**Takeaway:** `var` is a **contextual keyword** in modern Java, recognized with special meaning in designated syntactic positions. A variable or method name can be `var`, but **a type name cannot be `var`**. Regardless of syntax, Java still performs static type checking at compile time.