# Valid Scope of the Underscore, Repeated Declarations, and Errors When Attempting to Read Unnamed Variables

Starting in Java 22, the single underscore character (`_`) can represent an unnamed variable or parameter in specific positions prescribed by Java. The value is still computed and initialized, but the program cannot reference that value by name. This is useful when syntax requires declaring a variable, yet the program body only needs the side effect or only needs to check the value's type.

This rule belongs to JEP 456, *Unnamed Variables & Patterns*. The feature has become an official part of Java SE 22, so code using `_` in valid contexts does not require enabling preview. Rules regarding declaration positions and referenceability remain preserved in modern Java.

## 1. `_` Is a Keyword with Restricted Usage Contexts

In Java, `_` is a reserved keyword, not an ordinary variable name. Java allows using it in certain declaration forms to clearly express that a value does not need to be named.

```java
String _ = loadConfiguration(); // Valid: unnamed local variable

String _cache = loadConfiguration(); // Valid: this is a multi-character identifier
```

Only the single underscore is a keyword. Identifiers such as `_cache`, `user_name`, or `value_` remain normal names under Java identifier rules.

A declaration using `_` still has a type and is still initialized. The difference is that it does not introduce a lookupable name into the program's name scope. Therefore, you cannot use `_` to read the value, reassign the value, or pass that value into another call.

## 2. Positions Allowed for Declaring Unnamed Variables

Java allows using `_` in the following declaration categories:

| Position | Example | Rule to Remember |
| --- | --- | --- |
| Local variable declaration in a block | `int _ = calculate();` | Must have an initializer. |
| Initialization section of a basic `for` loop | `for (int i = 0, _ = start(); ...)` | Unnamed variable must be initialized. |
| Iteration variable of an enhanced `for` | `for (Order _ : orders)` | Each element is assigned to the unnamed variable on each iteration. |
| Resource declaration of `try-with-resources` | `try (var _ = openFile())` | Resource must be initialized and must implement `AutoCloseable`. |
| Parameter of `catch` | `catch (IOException _)` | Exception is caught but cannot be read by name. |
| Lambda parameters | `(_, _) -> ...` | Multiple unnamed parameters are allowed. |
| Patterns | `instanceof String _`, `Point(_, _)` | Must follow the respective rules of type patterns and record patterns. |

The examples below illustrate usage in each position.

### 2.1. Local Variable in a Block

When you need to execute a call and intentionally discard the return value, an unnamed variable can be declared:

```java
static void removeNext(Queue<String> queue) {
    String _ = queue.remove();
    auditRemoval();
}
```

`queue.remove()` is still executed. If the queue is empty, the exception from `remove()` still occurs as normal. The `_` variable does not eliminate side effects and does not change how the initializer expression behaves.

For an unnamed local variable in a block, an initializer is mandatory:

```java
int _ = calculate(); // Valid
int _;                // Compile error: missing initializer
```

This rule differs from named local variables, which can be declared first and assigned later if the program guarantees definite assignment before reading. Unnamed variables have no case where they are read later, so Java requires initialization directly at declaration.

### 2.2. Initialization Section of a Basic `for` Loop

A declaration in the initialization section of `for` can also use `_`. For example, the program needs to call an initialization function before the loop without using its return value:

```java
for (int index = 0, _ = initializeBatch(); index < 3; index++) {
    process(index);
}
```

`initializeBatch()` runs exactly once when the loop begins. The `index` variable is used to control the loop; the `_` variable receives the return value but cannot be referenced. An unnamed variable in the initialization section of `for` must also have an initializer.

### 2.3. Iteration Variable of an Enhanced `for`

When only the iteration count or performing a side effect per element is needed, there is no need to name the current element:

```java
static int countOrders(List<Order> orders) {
    int count = 0;

    for (Order _ : orders) {
        count++;
    }

    return count;
}
```

On each iteration, Java takes the next element from `orders` and initializes the unnamed iteration variable. The loop body cannot read the current element through `_`. This style directly expresses that the element is merely iterated over, while what matters is the iteration count or side effects in the loop body.

### 2.4. Resources in `try-with-resources`

Unnamed resources are suitable when opening a resource to trigger an action or check, without needing to call methods on the resource inside the block:

```java
static void checkFile(Path path) throws IOException {
    try (var _ = Files.newInputStream(path)) {
        // Being able to open the file suffices for this check.
    }
}
```

The initializer is still executed. Upon leaving `try`, Java automatically closes the resource just like a named resource. The resource type must be a subtype of `AutoCloseable`.

A resource specification can declare multiple unnamed resources:

```java
try (var _ = openInput();
     var _ = openOutput()) {
    transferData();
}
```

Both resources are initialized and closed according to `try-with-resources` rules. Having both use `_` creates no name conflict.

### 2.5. `catch` Parameters

If the program only needs to react when a type of exception occurs without inspecting the exception details, an unnamed `catch` parameter can be used:

```java
static int parseOrDefault(String input) {
    try {
        return Integer.parseInt(input);
    } catch (NumberFormatException _) {
        return 0;
    }
}
```

`NumberFormatException` is still caught and control flow still enters the `catch` block. The program simply has no name to read exception details such as message or cause. If you need to log or analyze the exception, give it a meaningful name like `exception`.

### 2.6. Lambda Parameters

A lambda can declare one or more unnamed parameters:

```java
BiFunction<String, Integer, String> ignoredArguments = (_, _) -> "processed";
```

Both arguments are still passed into the lambda and still have types determined by the target type. The lambda body simply does not reference them.

If explicit types are declared for parameters, all parameters must use explicit types:

```java
BiFunction<String, Integer, String> ignoredArguments =
        (String _, Integer _) -> "processed";
```

Do not mix explicitly typed parameters with type-inferred parameters in the same lambda:

```java
// Compile error: mixing explicitly typed and type-inferred parameters
BiFunction<String, Integer, String> invalid =
        (String _, _) -> "processed";
```

## 3. Scope of Unnamed Variables and Repeated Declarations

A named local variable introduces an identifier into a name scope. Java enforces scope and shadowing rules to prevent two declarations with the same name from causing ambiguity. An unnamed declaration using `_` does not introduce an identifier into that name scope.

Because there is no name to look up or shadow, multiple unnamed variables can appear in the same block or the same declaration scope. The following example is valid:

```java
static List<Caller> selectEveryFifth(Queue<Caller> queue, int prizes) {
    List<Caller> winners = new ArrayList<>();

    try {
        while (prizes > 0) {
            Caller _ = queue.remove();
            Caller _ = queue.remove();
            Caller _ = queue.remove();
            Caller _ = queue.remove();
            winners.add(queue.remove());
            prizes--;
        }
    } catch (NoSuchElementException _) {
        // Queue has run out of elements.
    }

    return winners;
}
```

All four `Caller _` declarations in the same block are valid. Each call to `queue.remove()` still takes an element out; the program simply discards the values of those four elements. This is an important difference compared to repeating an ordinary variable name.

| Declaration | Result | Reason |
| --- | --- | --- |
| `int count = 1; int count = 2;` in the same block | Error | Two declarations introduce the same identifier `count` in a scope where that is disallowed. |
| `int _ = first(); int _ = second();` in the same block | Valid | Does not declare a lookupable identifier. |
| `(_, _) -> "ok"` | Valid | Both lambda parameters are unnamed. |
| `try (var _ = first(); var _ = second()) { ... }` | Valid | Resource specification allows multiple unnamed resources. |

This does not mean Java permits redeclaring any variable. Standard rules still apply to named identifiers. For instance, you cannot declare two variables with the same name `count` in the same scope just by changing one of them to `_` in a later usage expression.

## 4. Attempting to Read or Assign an Unnamed Variable Causes a Compile Error

`_` is a keyword used in allowed declaration or pattern positions. It is not a variable name that can appear in expressions. Therefore, the following forms are invalid:

```java
static void invalidExamples() {
    int _ = calculate();

    System.out.println(_); // Error: cannot read unnamed variable
    _ = 10;                // Error: no variable named _ to assign to
}
```

If you need to use the value later, give the variable a name:

```java
int result = calculate();
System.out.println(result);
```

You cannot use `_` as an ordinary parameter or field:

```java
class InvalidDeclarations {
    private int _;           // Error: field must have an identifier

    void process(int _) {    // Error: method parameter must have an identifier
    }
}

record Point(int _) { }      // Error: record component must have an identifier
```

Constructor parameters must also have names. `_` is not a general shorthand to omit names for arbitrary variables or parameters in Java.

An unnamed declaration in a block or basic `for` cannot omit its initializer:

```java
int _;                         // Error

for (int _; hasNext(); step()) { // Error
    process();
}
```

With `var`, type inference rules still apply: it must have an initializer and only one declarator in that declaration.

```java
var _ = calculate();       // Valid
var _ = first(), _ = next(); // Error: var does not allow multiple declarators
```

## 5. Distinguishing Unnamed Variables from Unnamed Patterns

JEP 456 covers both unnamed variables and unnamed patterns. Both use `_`, yet they serve different roles.

### 5.1. Type Patterns with an Unnamed Variable

In a type pattern, the type is still checked, while the program does not keep the value under an accessible name:

```java
static boolean isText(Object value) {
    if (value instanceof String _) {
        return true;
    }
    return false;
}
```

`instanceof String _` still checks whether `value` is a `String`. When matched, there is no `String` variable to read inside the block. The same form can also be used in `switch` patterns:

```java
static String describe(Object value) {
    return switch (value) {
        case String _ -> "text";
        case Integer _ -> "number";
        default -> "other";
    };
}
```

### 5.2. Unnamed Patterns in Record Patterns

In a record pattern, `_` can replace the entire type pattern of a component when the program does not need to check or use that component:

```java
record Point(int x, int y) { }

static boolean isPoint(Object value) {
    return value instanceof Point(_, _);
}
```

Both components of `Point` are still extracted to match the record pattern, yet no pattern variables are created. This unnamed pattern matches the corresponding component even when that component has the value `null`.

If you want to check the component's type without needing to use its value, keep the type pattern and omit the name:

```java
record ColoredPoint(Point point, String color) { }

static boolean hasTextColor(Object value) {
    return value instanceof ColoredPoint(_, String _);
}
```

In this example, the first component is ignored completely; the second component must match `String`, while the string value is not kept under any name.

You cannot use a bare unnamed pattern as a top-level pattern:

```java
if (value instanceof _) { // Compile error
    // ...
}
```

Standalone `_` can only be used as an unnamed pattern in the component list of a record pattern. For a top-level type pattern, you must write the type, such as `value instanceof String _`.

## 6. Key Points to Remember When Applying

- Use `_` when the value genuinely does not need to be referenced. If you need to log, inspect, return, or pass the value elsewhere, give it a meaningful name.
- Unnamed declarations still evaluate their initializer. Exceptions, side effects, and resource-closing rules still operate normally.
- Multiple `_` declarations can coexist in a block, lambda parameter list, or resource specification because they create no identifier.
- Unnamed variables cannot be read or reassigned via `_`. This keyword is only valid in declaration or pattern positions permitted by the language.
- Unnamed variables in blocks and basic `for` loops must have an initializer. Enhanced `for`, `catch`, lambdas, and patterns are initialized via their respective constructs' mechanisms.
- Distinguish `String _` from `_` in record patterns: the first still checks the type; the second ignores the component without creating a pattern variable.
- JEP 456 is an official feature since Java 22. `--enable-preview` is not required when compiling Java 22 or newer programs using these rules.

## References

- [JEP 456: Unnamed Variables & Patterns](https://openjdk.org/jeps/456)
- [Oracle Java SE 27 — Unnamed Variables and Patterns](https://docs.oracle.com/en/java/javase/27/language/unnamed-variables-patterns.html)
- [Java Language Specification, Java SE 27 — Chapter 6: Names](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-6.html)
- [Java Language Specification, Java SE 27 — Chapter 14: Blocks, Statements, and Patterns](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html)
- [Java Language Specification, Java SE 27 — Full specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/index.html)
