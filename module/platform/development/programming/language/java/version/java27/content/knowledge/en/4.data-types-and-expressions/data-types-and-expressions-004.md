# Local-Variable Type Inference with var

Java is a statically typed language: a variable's type is determined at compile time and does not automatically change while the program runs. Since Java 10, you can use `var` in eligible local variable declarations so the compiler infers the type from the initializer expression. This feature is called *Local-Variable Type Inference* and was standardized via JEP 286.

In Java 27, `var` remains part of the current Java language. It helps reduce repetitive type declarations, especially when the type is already clear on the right-hand side. `var` does not turn Java into a dynamically typed language, does not bypass type checking, and does not allow a variable to arbitrarily accept values of any type.

## 1. Syntax and how it works

Basic syntax:

```java
var variableName = initializer;
```

The compiler determines the variable's type from the type of the initializer expression. Once inferred, the variable is treated as if you had written that type explicitly.

```java
var quantity = 12;              // int
var unitPrice = 19.95;          // double
var enabled = true;             // boolean
var language = "Java";          // String
var names = java.util.List.of("An", "Binh"); // List<String>
```

The types above are determined right at compile time. For instance, `quantity` has type `int`, and `language` has type `String`. You can reassign a value compatible with the inferred type, but you cannot assign a value of an incompatible type:

```java
var message = "Hello";
message = "Hello, Java 27"; // Valid: still String

// message = 27;             // Compilation error: int is not String
```

Remember that the type is inferred once from the initializer expression. The compiler does not wait for subsequent assignments to find a common type for the variable.

### `var` is not a new data type

`var` is not the name of a data type like `int`, `String`, or `List`. It is a contextual keyword: the compiler recognizes it as a signal requesting type inference in declaration positions specified by the language. It instructs the compiler to determine the actual type from the initializer expression or from the corresponding pattern context.

Therefore, the following declarations have the same static typing semantics (expressed differently):

```java
int count = 5;
var anotherCount = 5; // anotherCount also has type int
```

Both variables have the static type `int`. No object of type `var` is created at runtime.

## 2. Where var can be used

In Java 27, `var` is allowed in local variable declaration positions specified by the language. Common cases include:

| Position | Example |
|---|---|
| Local variable in a block | `var name = "Java"; ` |
| Initialization variable in a traditional `for` loop | `for (var i = 0; i < 3; i++) {}` |
| Element variable in an enhanced `for` | `for (var item : items) {}` |
| Resource variable in try-with-resources | `try (var reader = Files.newBufferedReader(path)) {}` |
| Component of a record pattern | `candidate instanceof User(var name)` |

Complete example:

```java
import java.util.List;

var languages = List.of("Java", "Kotlin", "Scala");

for (var language : languages) {
    System.out.println(language);
}

for (var index = 0; index < languages.size(); index++) {
    System.out.println(index + ": " + languages.get(index));
}
```

In the first loop, `language` is inferred as `String`. In the second loop, `index` is inferred as `int`.

With try-with-resources, the variable's type is inferred from the resource expression:

```java
import java.nio.file.Files;
import java.nio.file.Path;

var path = Path.of("notes.txt");

try (var reader = Files.newBufferedReader(path)) {
    var firstLine = reader.readLine();
    System.out.println(firstLine);
}
```

Here, `path` has type `Path`, `reader` has type `BufferedReader`, and `firstLine` has type `String`. Normal automatic resource-closing rules of try-with-resources still apply as usual.

Java 27 also allows `var` in a type pattern nested directly in the component list of a record pattern. The pattern variable's type is inferred from the corresponding record component type:

```java
record User(String name) {}

Object candidate = new User("Lan");
if (candidate instanceof User(var name)) {
    System.out.println(name.toUpperCase()); // name has type String
}
```

This is specific to record component patterns. `var` cannot be used in a top-level type pattern, such as `candidate instanceof var user`.

## 3. Where var cannot be used

`var` does not replace declared types in every position in Java. Do not use it to declare fields, method parameters, constructor parameters, or method return types.

```java
class Account {
    // var balance = 0; // Invalid: fields require an explicit type

    private int balance = 0;

    // void deposit(var amount) {} // Invalid: method parameter
    void deposit(int amount) {
        var updatedBalance = balance + amount; // Valid: local variable
        balance = updatedBalance;
    }

    // var getBalance() { return balance; } // Invalid
    int getBalance() {
        return balance;
    }
}
```

Lambda parameters have a special rule: since Java 11, you can write `var` for the parameters of a lambda with an inferred type. This is the *Local-Variable Syntax for Lambda Parameters* feature (JEP 323), and it does not mean arbitrary method parameters are allowed to use `var`.

```java
import java.util.function.BiFunction;

BiFunction<String, String, String> join =
    (var left, var right) -> left + right;
```

The types of `left` and `right` are inferred from the target functional interface `BiFunction<String, String, String>`. Within a single lambda parameter list, you must consistently use one syntactic form: all parameters without types, all with `var`, or all with explicit types. Do not mix these forms.

## 4. Rules for type inference from the initializer expression

The type of a `var` variable is determined from the initializer expression evaluated on its own, without a target type from a surrounding assignment. This rule explains several cases that easily cause confusion.

### Primitive types and reference types

```java
var count = 10;                   // int
var largeCount = 10L;             // long
var ratio = 0.75;                 // double
var preciseRatio = 0.75f;         // float
var active = false;               // boolean
var title = "Java";               // String
var createdAt = java.time.Instant.now(); // Instant
```

The type of the literal and the return type of the expression directly affect the inferred result. For example, `10` is an `int` literal, while `10L` is a `long` literal.

```java
var integerDivision = 1 / 2;       // int, value 0
var floatingDivision = 1.0 / 2;    // double, value 0.5
```

`var` does not automatically turn integer division into floating-point division. If you need a decimal result, use a floating-point operand or cast intentionally.

### Generic type inference

The compiler combines generic call type inference with local-variable type inference:

```java
import java.util.ArrayList;
import java.util.List;

var names = List.of("An", "Binh");
// Inferred type: List<String>

var scores = new ArrayList<Integer>();
// Inferred type: ArrayList<Integer>

var empty = new ArrayList<>();
// Inferred type: ArrayList<Object>
```

The last case often surprises developers. When using the diamond operator `<>` without a target type, the compiler cannot infer `String`, `Integer`, or another element type from a `var` variable; the element type is inferred as `Object`.

If you already know the desired element type, specify it explicitly:

```java
var emptyNames = new ArrayList<String>();
emptyNames.add("An");
```

Or declare the interface type explicitly when that is the contract the code should express:

```java
List<String> names = new ArrayList<>();
```

### Expressions returning intersection types or non-denotable types

Some expressions can produce complex inferred types that you cannot write concisely using a normal type name. For example, an anonymous class can declare its own additional methods:

```java
var worker = new Object() {
    void execute() {
        System.out.println("Working");
    }
};

worker.execute();
```

The type of `worker` is the anonymous class type inferred from the initializer expression. If you declared the variable explicitly with `Object`, you could only invoke members of `Object` through that variable. This case shows that `var` can sometimes retain specific type information that a broader explicit type would lose.

Do not use this technique merely to expose unnecessary implementation details. Prefer public API types and clear contracts when designing application code.

## 5. Invalid initialization cases

For a local variable declaration written as `var name = expression`, the initializer expression must supply enough information for the compiler to determine the type. The following cases are invalid:

| Syntax | Reason |
|---|---|
| `var count;` | No initializer expression to infer the type |
| `var value = null;` | `null` does not provide a specific type |
| `var a = 1, b = 2;` | A `var` declaration cannot have multiple declarators |
| `var values[] = new int[3];` | Array brackets cannot be placed on the variable name |
| `var values = {1, 2, 3};` | Array initializer lacks a target array type |
| `var result = () -> "ok";` | Lambda requires a target functional type |
| `var length = String::length;` | Method reference requires a target functional type |
| `var self = (self = 1);` | The initializer expression cannot reference the variable itself |

Rewrite them using forms that have a definite type:

```java
String value = null;

var values = new int[] {1, 2, 3};

var result = (java.util.function.Supplier<String>) () -> "ok";

var length = (java.util.function.ToIntFunction<String>) String::length;
```

For lambdas and method references, a usually more readable approach is declaring the target functional type explicitly:

```java
java.util.function.Supplier<String> result = () -> "ok";
java.util.function.ToIntFunction<String> length = String::length;
```

When the initializer expression is `null`, you can also cast to supply a reference type:

```java
var nullableName = (String) null; // Type String
```

However, if a variable may have no value, consider representing that state with an appropriate API such as `Optional<T>`, rather than initializing to `null` just to use `var`.

## 6. Combining var with final

You can combine `var` and `final` to require that the variable not be reassigned after initialization:

```java
final var maximumAttempts = 3;
// maximumAttempts = 4; // Compilation error
```

`final` only restricts reassigning the variable. If the variable references an object with mutable state, that object can still be updated:

```java
final var names = new ArrayList<String>();
names.add("An"); // Valid: modifies object state

// names = new ArrayList<>(); // Error: reassigning a final variable
```

Therefore, `final var` is not synonymous with an immutable object. Object immutability depends on the object's type design and API.

## 7. Comparing var with explicit type declarations

Both declarations below are valid, but they express different intentions:

```java
List<String> names = new ArrayList<>();

var otherNames = new ArrayList<String>();
```

| Criterion | Explicit type | `var` |
|---|---|---|
| Type visibility | Written directly in the declaration | Compiler infers from the initializer |
| Type checking | Static at compile time | Static at compile time |
| Variable type | Exactly the declared type | The type inferred from the initializer |
| Level of abstraction expressed | Can choose an interface or supertype | Typically retains the concrete type of the initializer |
| Appropriate when | The type is an important part of design intent | The type is already clear from the initializer expression |

In the first example, the variable `names` is declared using the `List<String>` interface. Code using the variable only depends on the `List` contract. In the second example, `otherNames` has type `ArrayList<String>`, so the variable type exposes the concrete implementation directly.

If the goal is programming to an interface, an explicit type can communicate intent better. If the initializer type is already obvious and there is no need to restrict the API via a supertype, `var` reduces type-name repetition.

## 8. Practical guidelines for readable code

Suppose `Customer` is a domain type already declared in the project. Use `var` when the variable name and initializer expression let the reader recognize the type without tracing through multiple layers of code:

```java
import java.nio.file.Path;
import java.util.List;

var customer = new Customer("C001", "Lan");
var filePath = Path.of("config/app.properties");
var names = List.of("An", "Binh", "Chi");
```

Consider declaring an explicit type when the initializer expression does not clearly show the type or when the type is key information for understanding the domain logic:

```java
// The method's return type may not be obvious to readers
var result = service.process(input);

// Declare the contract type explicitly if it makes code easier to understand
ProcessResult result = service.process(input);
```

Useful guidelines:

- Use `var` when the type is immediately recognizable from the right-hand side, such as a `new` expression, literal, or clearly named factory method.
- Use explicit types when expressing an abstraction, such as `List`, `Map`, an interface, or a supertype that the rest of the code should depend on.
- Choose meaningful variable names. `var` removes type information from the left-hand side, making variable names and context even more important.
- Avoid `var` when the initializer expression is complex, generic types are hard to predict, or the result depends on chained method calls.
- Do not use `var` solely to shorten a line if doing so makes the data type harder for readers to understand.
- Keep generic element types explicit when the diamond operator might unexpectedly infer `Object`.

There is no rule forcing every local variable to use `var` or to spell out the full type. Choose whichever declaration best clarifies the intent and the type that the rest of the code needs to use.

## 9. Practice: type inference in an order-processing snippet

Create an order-processing example to observe different inferred types. The code uses current Java APIs:

```java
import java.util.List;
import java.util.Comparator;

record Order(String code, int quantity, double unitPrice) {}

var orders = List.of(
    new Order("A001", 2, 120.0),
    new Order("A002", 1, 75.0),
    new Order("A003", 5, 40.0)
);

var availableOrders = orders.stream()
    .filter(order -> order.quantity() > 0)
    .toList();

var totalValue = availableOrders.stream()
    .mapToDouble(order -> order.quantity() * order.unitPrice())
    .sum();

var highestValueOrder = availableOrders.stream()
    .max(Comparator.comparingDouble(
        order -> order.quantity() * order.unitPrice()))
    .orElseThrow();
```

Types inferred by the compiler:

| Variable | Inferred type |
|---|---|
| `orders` | `List<Order>` |
| `availableOrders` | `List<Order>` |
| `totalValue` | `double` |
| `highestValueOrder` | `Order` |

You can verify by assigning to variables with compatible explicit types:

```java
List<Order> checkedOrders = orders;
double checkedTotal = totalValue;
Order checkedOrder = highestValueOrder;
```

The assignments above are accepted if the inferred types are compatible with the target types. If you change an element type or return type in the snippet, the compiler rechecks all related assignments and method calls.

### Self-check exercises

1. For the declaration `var count = 10;`, what is the type of `count`?
2. For the declaration `var values = new ArrayList<>();`, what element type is inferred?
3. Why does `var message = null;` fail to compile?
4. Can a field be declared with `var` in a class?
5. In the expression `var result = 1 / 2;`, what are the type and value of `result`?
6. When should an explicit interface type be used instead of `var`?

**Suggested answers:**

1. `int`, because the literal `10` has type `int`.
2. `Object`, because there is no target type to infer the generic argument of the diamond operator.
3. Because `null` does not provide a concrete type for the compiler to determine the variable's type.
4. No. `var` is for local variable declarations permitted by the language.
5. `int`, value `0`, because both operands are integers.
6. When you want to express an API contract or restrict code to depend on an interface/supertype rather than a concrete implementation type.

## 10. Summary

`var` lets the compiler infer the static type of a local variable from its initializer expression. The inferred type remains fixed for that variable throughout its scope; Java's type checking, conversion, and assignment rules still apply.

When using `var`, check three things: whether the initializer expression provides enough type information, whether the inferred type matches your intent, and whether omitting the explicit type makes the code harder to read. Using `var` selectively keeps code concise while preserving Java's type safety.

## References

- [Java Language Specification, Java SE 27 — §3.9 Keywords](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-3.html#jls-3.9): specifies `var` as a contextual keyword and the contexts where it is recognized.
- [Java Language Specification, Java SE 27 — §14.4 Local Variable Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.4): local variable declaration syntax, restrictions on `var`, and how types are determined.
- [Java Language Specification, Java SE 27 — §14.4.1 Local Variable Declarators and Types](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.4.1): rules for type inference from the initializer.
- [Java Language Specification, Java SE 27 — §14.30.1 Kinds of Patterns](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.30.1): restrictions on `var` in top-level type patterns and type inference in record patterns.
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): confirms the history of Local Variable Type Inference and `var` syntax in lambdas.
- [JEP 286: Local-Variable Type Inference](https://openjdk.org/jeps/286): design and scope of local-variable type inference, introduced in Java 10.
- [JEP 323: Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): `var` syntax for lambda parameters, introduced in Java 11.
