# Variable Declaration Syntax with `var` and Initializer Expressions in Java

## 1. Objectives and scope

Since **Java 10**, `var` can be used to declare **local variables** when the compiler has enough information to infer the type from the **initializer expression**. This syntax continues to be supported in modern Java versions; it is a convenience feature of **statically typed Java**, not a dynamic typing mechanism.

After this lesson, you will be able to:

- Correctly write declarations such as `var identifier = expression;` and `final var identifier = expression;`.
- Explain why the initializer determines the type at compile time, while subsequent assignments do not change the type.
- Recognize valid initializers: literals, arithmetic/operations, method calls, object creation expressions, arrays, conditional expressions, and expressions with a clear target type.
- Recognize invalid or misleading initializers: missing initializer, bare `null`, lambda/method reference without a target type, `{...}` array initializers, and generic constructors using the diamond operator without sufficient information.
- Distinguish where `var` is allowed from field declarations, method parameters, return types, and other unsupported locations.
- Read/write a runnable Java 17+ demonstration program and verify its execution output.

**Scope limit:** This lesson focuses on **declaration syntax and initializer expressions**. Other Java 10 features are not prerequisites for understanding `var`. Only rules that remain valid in modern Java are covered.

## 2. Basic syntax

Local variable declaration syntax:

~~~java
var variableName = initializerExpression;
~~~

You can add `final` if you do not want the variable's reference/value to be reassigned after initialization:

~~~java
final var maxRetry = 3;
~~~

Explanation:

| Component | Role |
| --- | --- |
| `var` | Instructs the compiler to determine the local type based on the initializer. |
| `variableName` | A valid Java variable name, existing within the local scope of the declaration. |
| `=` | Assigns the initial value directly in the declaration statement. |
| `initializerExpression` | A **Java expression whose type can be determined** at compile time, such as `42`, `"hello"`, `new ArrayList<String>()`, or `factory.create()`. |
| `;` | Terminates a standard local declaration statement. |
| `final` (optional) | Prevents reassigning the variable itself after initialization; does not automatically make the referenced object deeply immutable. |

Comparing two declarations with equivalent types:

~~~java
String language = "Java";
var languageName = "Java"; // String inferred from the expression "Java"
~~~

If you write:

~~~java
var count = 5;  // int
count = 10;     // valid
// count = "10"; // compile error: cannot assign String to int
~~~

**Core rule:** the type is determined from the **initial initializer** and is statically checked. Java does not wait for subsequent assignments, operations on the variable, or runtime values to decide the type. Nor is `var` shorthand for `Object`.

The name `var` is a **restricted type name** in the Java grammar, not a keyword banned in every context. However, you should reserve variable names to convey meaning such as `count`, `path`, or `customers` rather than using the word `var` itself as a variable name.

## 3. Valid initializer expressions and inferred types

The compiler infers the type **from the type of the entire initializer**, rather than looking at a single word or literal appearing inside it. The examples below are assumed to sit inside the body of a Java method.

### 3.1. Literals and arithmetic operations

~~~java
var number = 10;             // int
var bigNumber = 10L;          // long
var fraction = 10.5;          // double
var rate = 10.5f;             // float
var enabled = true;           // boolean
var letter = 'A';             // char
var title = "Java 10";        // String
var sum = 3 + 4;              // int
var mixed = 3 + 4.0;          // double
var message = "count=" + 2;   // String
~~~

Importantly, numeric literals carry Java's default types: `10` has type `int`, `10L` has type `long`, `10.5` has type `double`. Therefore:

~~~java
var attempts = 1;   // int
// attempts = 1L;   // error: assigning long to int without an appropriate conversion

long attempts2 = 1; // valid due to widening conversion int -> long in an explicit declaration
~~~

If your business logic requires a specific type such as `long`, `short`, or `byte`, express it with the appropriate syntax or an explicit declaration. For instance, `var id = 1L;` infers `long`; `var flag = (byte) 1;` infers `byte`. Do not use `var` with literals if doing so makes it hard for readers to recognize the intended type.

### 3.2. Object creation with `new`

~~~java
var text = new StringBuilder("Java");          // StringBuilder
var names = new ArrayList<String>();           // ArrayList<String>
var lookup = new HashMap<String, Integer>();   // HashMap<String, Integer>
~~~

`var` often eliminates repeating long type names on both sides. However, the inferred type is **the type of the `new` expression**, such as `ArrayList<String>`, and is not automatically inferred as the broader `List<String>` interface.

When you want to declare by abstraction/interface from the start, an explicit type can communicate design intent more clearly:

~~~java
List<String> names = new ArrayList<>();
~~~

Do not interpret `var names = new ArrayList<String>();` as an explicitly declared `List<String>`; it is a variable with compile-time type `ArrayList<String>` (even though `ArrayList` implements `List`).

### 3.3. Return values from method calls

~~~java
var names = List.of("An", "Binh"); // List<String>, List.of exists since Java 9
var first = names.get(0);         // String
var length = first.length();      // int
var stream = names.stream();      // Stream<String>
~~~

The compiler uses the **declared return type** of the method after applying generic inference, rather than guessing the type from the concrete runtime object.

For example, given:

~~~java
static CharSequence loadTitle() {
    return "Java";
}
~~~

then `var label = loadTitle();` has type `CharSequence`. Even though the actual object is a `String`, you cannot assume the variable `label` automatically exposes all methods specific to `String`.

**Note:** The `import` statements, methods, and declarations in this section are isolated syntax examples; a complete, runnable program is in section 8.

### 3.4. Arrays and conditional expressions

~~~java
var ids = new int[]{1, 2, 3};             // int[]
var words = new String[]{"A", "B"};       // String[]
var empty = new long[5];                 // long[]
var selected = true ? "left" : "right";  // String
var result = true ? 1 : 2L;             // long
~~~

With the conditional operator `condition ? left : right`, the inferred type follows Java's conditional operator typing rules, not always the type of the branch chosen at runtime. Thus `result` has type `long` regardless of which branch the condition evaluates to.

A bare array initializer like `{1, 2, 3}` **is not a standalone expression with enough type information to use directly after `var =`**. To use `var`, write `new int[]{1, 2, 3}`; or write the explicit array type name: `int[] ids = {1, 2, 3};`.

### 3.5. Explicit casts that provide type information

~~~java
var numeric = (long) 10;       // long
var sequence = (CharSequence) "Java"; // CharSequence
~~~

Even `var text = (String) null;` determines the type `String` through the cast. However, that statement produces a `null` value and is usually unclear; if you intentionally initialize a reference variable with `null`, writing `String text = null;` is easier to read. What is forbidden is **`var value = null;`**, because a standalone `null` has no suitable type to infer.

## 4. Why must the initializer provide a determinable type?

When encountering:

~~~java
var customer = lookupCustomer();
~~~

the compiler determines the result type of `lookupCustomer()` and uses it as the type of `customer`. This happens at **compile time**.

There are three practical consequences:

1. **An initializer is mandatory.** You cannot declare `var customer;` and assign later, even if all later assignments have the same type.
2. **The initializer must provide a type.** Bare `null`, standalone lambdas, and standalone method references do not have sufficient target types for `var` inference.
3. **Subsequent assignments must be compatible with the inferred type.** They do not change the variable's type.

Compare:

~~~java
String customer;
customer = "Mai"; // valid: type was explicitly declared

// var customer2; // invalid: var requires an initializer
~~~

Inside the initializer expression, the variable **being declared** also cannot be referenced to determine its own value:

~~~java
// var total = total + 1; // compile error: initializer references the variable itself
~~~

Initialize using an independent value/expression, or declare an explicit type when a different sequence of assignments is genuinely needed.

## 5. Invalid declaration forms: identifying and fixing them

The commented-out lines below are **intentionally invalid code** and must not be pasted verbatim into a program meant to compile:

| Invalid syntax | Reason | Correct form |
| --- | --- | --- |
| `var value;` | Missing initializer expression. | `var value = 1;` or `int value;` |
| `var value = null;` | The `null` type does not indicate a variable type. | `String value = null;` or a design that avoids `null`. |
| `var a = 1, b = 2;` | `var` cannot declare multiple variables in one statement. | `var a = 1; var b = 2;` |
| `var values[] = new int[3];` | `[]` brackets are not allowed after the variable name with `var`. | `var values = new int[3];` |
| `var values = {1, 2};` | Array initializer needs an explicit target type. | `var values = new int[]{1, 2};` |
| `var self = self + 1;` | Initializer expression references the variable being declared. | Initialize from an existing value or declare an explicit type and assign validly afterward. |
| `var action = x -> x + 1;` | Lambda lacks a target functional-interface type. | `Function<Integer, Integer> action = x -> x + 1;` |
| `var measure = String::length;` | Method reference lacks a target functional-interface type. | `Function<String, Integer> measure = String::length;` |

The rule for lambdas and method references does not mean you **cannot** use them with `var`. They must be placed in a context where the functional type is already determined:

~~~java
Function<String, Integer> lengthA = String::length;

// Valid: the cast gives the method reference a target type before var inference
var lengthB = (Function<String, Integer>) String::length;

System.out.println(lengthA.apply("Java")); // 4
System.out.println(lengthB.apply("Java")); // 4
~~~

Here `Function` is `java.util.function.Function`. In application code, writing the explicit interface name is usually more readable than casting just to keep the word `var`.

## 6. Allowed scope for using `var`

In Java 10 and modern versions, `var` is used in appropriate local variable declaration positions:

~~~java
// Inside a method or block:
var city = "Ha Noi";

// In a traditional for loop:
for (var index = 0; index < 3; index++) {
    System.out.println(index);
}

// In a for-each loop:
for (var name : List.of("An", "Binh")) {
    System.out.println(name);
}

// In a try-with-resources resource:
try (var reader = new java.io.StringReader("Java")) {
    System.out.println((char) reader.read());
}
~~~

The `try-with-resources` example is illustrative and uses only the standard library; `StringReader` supports `AutoCloseable` via `Reader`. In the `for` loop, `index` is inferred as `int`; in `for-each`, `name` is inferred as `String`.

Do not use `var` in place of a return type, class field, or regular method parameter:

~~~java
class InvalidExamples {
    // private var code = 10;             // INVALID: instance field
    // static var shared = "x";           // INVALID: static field
    // var getCount() { return 10; }     // INVALID: return type
    // void print(var value) {}           // INVALID: method parameter
    // InvalidExamples(var id) {}         // INVALID: constructor parameter
}
~~~

These are **error-illustration lines**, commented out so they do not cause syntax errors if you copy the example. Java 11 added `var` syntax for parameters of certain lambdas when an inference context exists, but that was a post-Java 10 change and **does not make `var` usable for regular method parameters**.

**Variable scope** still follows normal Java rules: a local variable is only accessible within its enclosing block/scope; `var` does not automatically give a variable class-wide scope.

## 7. Inferred types with generics, diamond, and readability

### 7.1. Avoiding unintended `Object` inference

~~~java
var loose = new ArrayList<>();       // ArrayList<Object>
loose.add("A");
loose.add(123);                      // valid because the list accepts Object

var strict = new ArrayList<String>(); // ArrayList<String>
strict.add("A");
// strict.add(123);                   // error: Integer is not a String
~~~

When using `new ArrayList<>()`, the diamond operator `<>` needs context to infer the type argument. After `var`, there is no explicit type name on the left-hand side to guide it, so in this example the element type is inferred as `Object`. Do not assume the compiler will guess `String` from `add` calls **after** the declaration.

If you want to declare via an interface with an explicit generic argument:

~~~java
List<String> strict = new ArrayList<>();
~~~

Or if using `var` because the right-hand side is already clear:

~~~java
var strict = new ArrayList<String>();
~~~

The two snippets above are **two alternative choices**; do not place both in the same scope under the same name `strict`.

### 7.2. When should you write the explicit type?

| Situation | Typically readable declaration |
| --- | --- |
| Right-hand side clearly indicates the type | `var names = new ArrayList<String>();` |
| Factory return value is less obvious and type matters | `List<Customer> customers = repository.findAll();` |
| Want to type by interface | `Map<String, Integer> counts = new HashMap<>();` |
| Numeric literal must have a specific domain type | `long timeoutMillis = 1000;` or `var timeoutMillis = 1000L;` |
| Data may hold `null` or lacks an initial value | Declare an explicit type; consider `Optional` or a `null`-avoiding design. |
| Lambda/method reference needs a target type | `Function<String, Integer> length = String::length;` |

Principle: use `var` to **remove syntactic repetition** while preserving the variable's meaning. The variable name should convey its role (`retryCount`, `usersById`, `sourcePath`), and the initializer should stay close to the declaration so readers can see the type.

### 7.3. `final var` does not make an object deeply immutable

~~~java
final var colors = new ArrayList<String>();
colors.add("red"); // valid: mutates the object's contents
// colors = new ArrayList<String>(); // invalid: reassigning a final variable
~~~

`final` locks **variable reassignment**, and does not forbid calling mutating methods on the object. If you require an unmodifiable collection, choose an appropriate structure/API such as `List.of(...)` or `List.copyOf(...)` with suitable element data. These APIs remain valuable in modern Java, but they solve the problem of **collection unmodifiability**, which is distinct from **`var` type inference**.

## 8. Complete compilable and runnable example (Java 17+)

Create a file named **`VarInitializerDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.function.Function;

public class VarInitializerDemo {
    public static void main(String[] args) {
        var quantity = 2;                            // int
        var price = 3.5;                             // double
        var language = "Java";                       // String

        var topics = new ArrayList<String>();       // ArrayList<String>
        topics.add(language);
        topics.add("var");

        var topicCount = topics.size();              // int
        var tags = new String[]{"type", "init"};     // String[]
        var upper = (Function<String, String>)
                String::toUpperCase;                 // Function<String, String>

        final var version = 10;                      // int, cannot be reassigned

        System.out.println("quantity=" + quantity);
        System.out.println("price=" + price);
        System.out.println("topics=" + topics);
        System.out.println("topicCount=" + topicCount);
        System.out.println("tags=" + Arrays.toString(tags));
        System.out.println("upper=" + upper.apply(topics.get(1)));
        System.out.println("version=" + version);
    }
}
~~~

In the directory containing the file, run:

~~~bash
javac VarInitializerDemo.java
java VarInitializerDemo
~~~

**Standard output (stdout):**

~~~text
quantity=2
price=3.5
topics=[Java, var]
topicCount=2
tags=[type, init]
upper=VAR
version=10
~~~

Step-by-step explanation:

1. The literals `2`, `3.5`, and `"Java"` have types `int`, `double`, and `String`; `var` preserves those types.
2. `new ArrayList<String>()` produces an expression of type `ArrayList<String>`; subsequent `add` calls accept only `String`.
3. `topics.size()` returns `int`, so `topicCount` is `int`.
4. `new String[]{...}` is an array creation expression with type `String[]`, unlike a standalone `{...}` array initializer.
5. Casting `(Function<String, String>)` supplies the target type for `String::toUpperCase`, allowing `upper` to be inferred.
6. `final var version = 10;` infers `int` while forbidding reassignment of `version`.

The example uses stable standard library APIs and runs on Java 17 or newer JDKs. It also uses only Java 10-compatible syntax. When compiling with a modern JDK and needing to verify Java 10 API/bytecode compatibility, you can run `javac --release 10 VarInitializerDemo.java` **if the `javac` version in use still supports target 10**.

## 9. Short self-check exercises

**Exercise 1.** Determine the compile-time types of the following variables:

~~~java
var a = 1;
var b = 1L;
var c = 1 + 2.0;
var d = new int[]{1, 2};
var e = java.util.List.of("x", "y");
~~~

**Answer:** `a` is `int`; `b` is `long`; `c` is `double`; `d` is `int[]`; `e` is `List<String>`.

**Exercise 2.** Spot the three errors in the following snippet:

~~~java
// Intentionally invalid code, do not run:
var x;
var y = null;
var z = {1, 2, 3};
~~~

**Answer:** `x` lacks an initializer; `y` is initialized with standalone `null`; `z` uses a bare array initializer without a target type. Possible fixes:

~~~java
var x = 0;
String y = null;
var z = new int[]{1, 2, 3};
~~~

**Exercise 3.** Why are these two lines not equivalent in data type?

~~~java
var first = new ArrayList<>();
var second = new ArrayList<String>();
~~~

**Answer:** `first` infers `ArrayList<Object>`; `second` infers `ArrayList<String>`. Statements after the declaration do not retroactively determine the type argument for `first`.

**Exercise 4.** After `var number = 5;`, can you write `number = 7L;`? If not, how do you fix it?

**Answer:** No; `number` has type `int`. If you need to store a `long`, initialize with `var number = 5L;` or use `long number = 5;`.

**Exercise 5.** Does `final var names = new ArrayList<String>();` allow `names.add("A");`?

**Answer:** Yes; `final` forbids reassigning `names`, not mutating the state of the `ArrayList` that the variable references.

## 10. Project application checklist

- [ ] `var` is in a valid local declaration position.
- [ ] Exactly **one** variable is declared and has an initializer right in the statement.
- [ ] The initializer has a determinable type: not bare `null`, a lambda/method reference without a target type, or a bare array initializer.
- [ ] The variable being declared is not referenced inside its own initializer.
- [ ] The inferred type matches intent, especially for numeric literals, method return types, generics, and diamond `<>`.
- [ ] If a `List`/`Map` abstraction or clear domain type is needed, consider writing the explicit type name.
- [ ] The variable name and initializer expression are clear enough that readers do not have to guess the type.
- [ ] If `final` is present, the distinction between being unable to **reassign the variable** and unable to **mutate the object** is understood.

## 11. Authoritative references

- [Oracle Java 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): where to use `var` and readability guidelines.
- [Java Language Specification 17 — `14.4` Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.4): compilation conditions, initializers, and type inference.
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): design rationale and feature scope since Java 10.
- [OpenJDK FAQ for JEP 286](https://cr.openjdk.org/~briangoetz/jep-286/lvti-faq.html): explanation of diamond, initializers, `final var`, and inference limits.

These core rules continue to apply in modern Java: **variables are statically typed, the initializer determines the type, and `var` is only justified when it makes the code clearer**.