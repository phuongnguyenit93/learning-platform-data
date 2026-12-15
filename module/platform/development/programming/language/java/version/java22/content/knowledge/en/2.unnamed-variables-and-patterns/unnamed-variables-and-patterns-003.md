# Unnamed Local Variable Declarations and Initializer Requirements

Starting in Java 22, you can declare a local variable using the underscore character `_` when the program needs to create a variable without needing to read its value. This syntax belongs to the **Unnamed Variables and Patterns** feature, standardized via JEP 456. In Java SE 22, this is a permanent feature, so programs do not need to enable preview features.

This lesson focuses on unnamed local variables and their initialization rules. The same `_` character is also used in unnamed patterns; patterns have their own data-matching rules and are not ordinary variable declarations.

## 1. What Is an Unnamed Local Variable?

An unnamed local variable is a variable that is declared and initialized without a name for the program to reference. Instead of naming it `result`, `item`, or `ignored`, we write `_`:

```java
int _ = calculateTotal();
```

The expression `calculateTotal()` is still executed and the return value is assigned to the unnamed variable. However, the program cannot read that value in subsequent statements because `_` does not create a referenceable name.

```java
int _ = calculateTotal();
System.out.println(_); // Compile error: cannot reference unnamed variable
```

`_` has been a reserved keyword in Java since Java 9. Since Java 22, it is allowed to appear in certain well-defined variable declaration and pattern contexts. You cannot use `_` as an arbitrary name for fields, method parameters, or constructor parameters.

Because an unnamed variable does not introduce a name into scope, the same block can contain multiple unnamed variables, even when their types differ:

```java
void process() {
    int _ = loadConfigurationVersion();
    String _ = readDiagnosticMessage();
    boolean _ = validateInput();
}
```

The declarations above are independent of each other. They do not cause name conflicts because no variable name is added to scope. This is useful when each operation needs to be performed without using its result.

## 2. Positions Where Unnamed Local Variables Can Be Declared

Java allows declaring unnamed local variables in the local variable declaration positions specified by the language:

| Position | Example | How the Value Is Provided |
| --- | --- | --- |
| Variable declaration statement in a block | `Order _ = loadOrder();` | Initializer expression on the right-hand side of `=` |
| Initialization section of a basic `for` loop | `for (int _ = begin(); ... )` | Initialization expression of the loop |
| Iteration variable of an enhanced `for` | `for (Order _ : orders)` | Current element of the iterable or array |
| Resource declaration in try-with-resources | `try (var _ = acquireLock())` | Resource-creation expression |
| Type pattern | `if (value instanceof String _)` | Value matched against the pattern |

The enhanced `for` example below counts the number of elements without needing the value of each element:

```java
static int countOrders(Iterable<Order> orders) {
    int count = 0;

    for (Order _ : orders) {
        count++;
    }

    return count;
}
```

On each iteration, the current element is assigned to the unnamed loop variable. The loop body only increments the counter, so a name like `order` is unnecessary.

In try-with-resources, an unnamed variable preserves the resource management mechanism. For instance, suppose `acquireLock()` returns a guard object that implements `AutoCloseable`:

```java
try (var _ = acquireLock()) {
    updateInventory();
}
```

Java calls `close()` on the resource upon exiting the block, even if the block terminates due to an exception. The program does not need a variable name if it does not directly call any other methods on the guard.

`catch` parameters and lambda parameters can also be unnamed, though they are distinct declaration contexts. For example:

```java
import java.util.function.BiConsumer;

class UnnamedParametersExample {
    void run() {
        try {
            performOptionalOperation();
        } catch (UnsupportedOperationException _) {
            // Ignore this exception type per application policy.
        }

        BiConsumer<String, Integer> logger = (_, code) ->
            System.out.println("Code: " + code);
    }

    void performOptionalOperation() { }
}
```

In a lambda, if an explicit type or `var` is declared for one parameter, the remaining parameters must follow the same formal declaration style under Java's lambda rules. Using `_` clearly indicates that the first parameter is accepted but unused.

## 3. Mandatory Initializer Rule

An important aspect of unnamed local variables is that in certain positions, the declaration must include an initializer expression. This rule is stricter than for named local variable declarations.

### 3.1. Block Declarations Must Have an Initializer

When declaring an unnamed local variable directly in a block, the variable must be initialized at the declaration:

```java
void example() {
    int _ = calculateValue();  // Valid
    String _ = readMessage();  // Valid

    // int _;                  // Compile error: missing initializer
}
```

For named variables, Java allows declaring first and assigning later, provided that every read is guaranteed to be assigned (definite assignment):

```java
void example() {
    int result;
    result = calculateValue();
    System.out.println(result);
}
```

This approach cannot be applied to unnamed variables. After the declaration, the program has no name to perform a subsequent assignment. Therefore, Java mandates that an unnamed declaration in a block have an initializer from the start.

### 3.2. Declarations in Basic `for` Initialization Must Also Have an Initializer

A similar rule applies to unnamed variables declared in the initialization section of a basic `for` loop:

```java
for (int _ = initializeCounter(); hasNext(); advance()) {
    processNext();
}
```

`initializeCounter()` is called exactly once when the loop starts. Its return value is assigned to the unnamed variable and is not used. The following declaration is invalid because it lacks an initializer:

```java
for (int _; hasNext(); advance()) { // Compile error
    processNext();
}
```

This rule applies specifically to unnamed declarations. With a named variable, omitting the initializer can be valid if the definite assignment rules are still satisfied.

### 3.3. Enhanced `for` and Try-with-Resources Have Their Own Initialization Rules

In an enhanced `for`, the value of the iteration variable is supplied by the element of the array or iterable on each iteration. Thus, the syntax has no `=` initializer:

```java
for (var _ : orders) {
    count++;
}
```

In try-with-resources, a resource declaration must have an initializer expression or reference an existing resource per try-with-resources syntax. For an unnamed resource, a declaration with an initializer is typically used:

```java
try (var _ = openResource()) {
    useOtherResources();
}
```

For patterns, values are matched and bound according to pattern matching rules. Unnamed patterns do not create variables to read, so they have no initializer expression in the manner of a local variable declaration statement.

## 4. Using Explicit Types and `var`

Unnamed variables can be declared with an explicit type or using `var` so the compiler infers the type from the initializer.

### 4.1. Declaring with an Explicit Type

When the data type is clear, it can be written directly:

```java
int _ = computeScore();
String _ = readLabel();
int[] _ = {10, 20, 30};
```

For array types, an array initializer can be used because the element type and array type are explicitly declared.

### 4.2. Declaring with `var`

`var` requires an initializer so the compiler can determine the type. This rule still applies when the variable name is `_`:

```java
var _ = computeScore();       // Inferred as int if the method returns int
var _ = readLabel();          // Inferred from the return type of readLabel()
var _ = new int[] {10, 20};   // Valid: initializer is an array creation expression
```

Declarations using `var` must obey the following restrictions:

- Declare only one variable per declarator; `var _ = 1, _ = 2;` and `var first = 1, second = 2;` are both invalid.
- Must have an initializer; `var _;` is invalid.
- Do not add square brackets to the variable declaration part, e.g. `var _[] = ...` is invalid.
- The initializer cannot be a standalone array initializer. `var _ = {1, 2};` is invalid; use `var _ = new int[] {1, 2};`.
- The type of the initializer must be inferable. `var _ = null;` is invalid because `null` provides no concrete type to infer.
- Standalone lambda expressions and method references also cannot serve as initializers for `var` because they require a target type; for example, `var _ = () -> 42;` is invalid.

These restrictions are general rules for local variables using `var`, not special exceptions for `_`.

## 5. What Happens When the Initializer Is Executed?

An unnamed variable does not suppress the side effects of the initializer expression. When the declaration statement is executed:

1. Java evaluates the initializer expression.
2. If the expression completes normally, its value is assigned to the unnamed variable.
3. The program cannot read the value via `_` in subsequent statements.
4. If the initializer throws an exception, the declaration statement completes abruptly with that exception.

Example:

```java
static int writeAuditRecord(Request request) {
    System.out.println("Audit request: " + request.id());
    return request.id().length();
}

void handle(Request request) {
    int _ = writeAuditRecord(request);
    continueProcessing(request);
}
```

`writeAuditRecord` still runs and writes the audit record. The returned `int` value is discarded. If the method throws an exception, `continueProcessing` will not run unless the exception is handled appropriately.

If a method call can be written directly as an expression statement and does not need a variable declaration, the shorter form is usually easier to read:

```java
writeAuditRecord(request);
```

Use an unnamed variable when the syntactic position requires a declaration or when the declaration clarifies the intent to discard the result, such as loop variables, resources, or unused parameters.

## 6. Key Takeaways

- `_` is a reserved keyword, not an ordinary variable name.
- Unnamed local variables are initialized but cannot be referenced in code.
- Multiple unnamed variables can be declared in the same scope because they do not create names that conflict.
- Unnamed declarations in a block and in basic `for` initialization must have an initializer.
- Enhanced `for` receives its value from the iterated element; try-with-resources initializes the resource via the resource expression.
- When using `var`, an initializer is always required and must provide enough information to infer the type; `var` allows only one declarator.
- Unnamed patterns also use `_`, but they have data-matching semantics and their own rules.
- The feature has been official since Java 22 under JEP 456; `--enable-preview` is not needed on Java 22 or later.

## References

- [JEP 456: Unnamed Variables & Patterns](https://openjdk.org/jeps/456)
- [Java SE 26 Language Guide — Unnamed Variables and Patterns](https://docs.oracle.com/en/java/javase/26/language/unnamed-variables-patterns.html)
- [Java Language Specification, Java SE 26 — §14.4 Local Variable Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.4)
- [Java Language Specification, Java SE 26 — §6.1 Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-6.html#jls-6.1)
- [Java SE 22 — Changes to the Java Language Specification for Unnamed Variables and Patterns](https://docs.oracle.com/en/java/javase/22/docs/specs/unnamed-jls.html)
