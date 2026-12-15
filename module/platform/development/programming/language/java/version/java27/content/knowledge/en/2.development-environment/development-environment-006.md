# Exploring Expressions and APIs with JShell

JShell is an interactive tool bundled with the JDK that lets you enter Java code snippets, compile them, and execute them immediately within a session. Instead of creating a class with a `main` method, compiling the entire program, and re-running after every change, you can test an expression, call an API method, inspect the result, and adjust immediately at the prompt.

With Java 27, JShell is useful for learning syntax, checking how an API behaves, quickly testing a small algorithm, or prototyping a snippet before bringing it into a project. This tool is suited for controlled exploration and experimentation; verifying application behavior still needs to happen in the actual project through builds, tests, and corresponding run configurations.

## 1. Preparing and Launching JShell

JShell is distributed with the JDK. Install JDK 27 and ensure the JDK's `bin` directory is in `PATH`, then verify the version:

```shell
java --version
jshell --version
```

If `jshell` is not recognized, check the installed JDK and the `PATH` environment variable. Installing only a standalone Java runtime does not provide the full set of JDK development tools.

Launch an interactive session:

```shell
jshell
```

You will see the `jshell>` prompt. Enter a Java expression to try immediately:

```text
jshell> 2 + 3
$1 ==> 5

jshell> "Java " + 27
$2 ==> "Java 27"

jshell> Math.max(12, 19)
$3 ==> 19
```

When an expression produces a value that you do not assign to a named variable, JShell stores the result in a temporary variable named such as `$1`, `$2`. The specific sequence number depends on the snippets run in the session. You can reuse that result in subsequent expressions, though for longer experiments it is better to give variables clear names.

To view the introduction and list of commands right inside the session:

```text
jshell> /help intro
jshell> /help
```

End the session with:

```text
jshell> /exit
```

JShell distinguishes two kinds of input:

- **Snippets** are Java code such as expressions, statements, variable declarations, methods, classes, and import statements.
- **JShell commands** begin with a forward slash `/` and manage the session or display information. For example: `/vars`, `/list`, `/reset`.

When a snippet is incomplete, JShell switches to the continuation prompt `...>`. Complete the code block, such as closing the curly brace of a method or class, and then JShell will evaluate the snippet.

## 2. Testing Expressions, Variables, and Statements

Expressions are the fastest way to check a calculation or an API call. You can try arithmetic operations, comparisons, logical operators, string manipulation, and method calls:

```text
jshell> 8 * (12 + 3)
$1 ==> 120

jshell> "  Java 27 and JShell  ".strip()
$2 ==> "Java 27 and JShell"

jshell> "Java".toLowerCase()
$3 ==> "java"
```

One snippet can declare a variable, and subsequent snippets can use it:

```text
jshell> int quantity = 3;
quantity ==> 3

jshell> double unitPrice = 125_000;
unitPrice ==> 125000.0

jshell> quantity * unitPrice
$1 ==> 375000.0
```

JShell also supports `var` to infer the type from the initializer value:

```java
var language = "Java";
var numbers = java.util.List.of(10, 20, 30);
numbers.stream().mapToInt(Integer::intValue).sum();
```

The result of the last expression is the sum of the elements. When you need to inspect a type, you can call `getClass()` on an object:

```java
language.getClass().getName();
numbers.getClass().getName();
```

The concrete class name of an object created by a library may be an implementation detail. When writing application code, rely on the published type and API contract rather than depending on an internal class name that inspection happens to reveal.

JShell accepts Java statements, declarations, and expressions. A trailing semicolon on a snippet is often added automatically by JShell once it determines the input is complete, but you should write semicolons in saved examples and snippets so code stays readable and consistent with project source code.

## 3. Declaring Methods and Types for Experimentation

You can declare a top-level method without creating a utility class:

```java
int calculateTotal(int unitPrice, int quantity) {
    return unitPrice * quantity;
}

calculateTotal(125_000, 3);
```

JShell records the method after successful declaration. You can call the method repeatedly with different inputs:

```java
calculateTotal(80_000, 2);
calculateTotal(150_000, 4);
```

This is useful when quickly testing edge cases, such as a quantity of 0 or a large value. If you want to test input validation, add checks directly inside the method:

```java
int calculateTotalChecked(int unitPrice, int quantity) {
    if (unitPrice < 0 || quantity < 0) {
        throw new IllegalArgumentException("Price and quantity must be non-negative");
    }
    return Math.multiplyExact(unitPrice, quantity);
}
```

JShell also lets you declare classes and records. The following example creates a small data type to explore component access:

```java
record Product(String name, int price) {}

var product = new Product("Keyboard", 1_200_000);
product.name();
product.price();
```

With records, components are accessed using accessors of the same name, such as `name()` and `price()`. This is a convenient way to test the API of an immutable data type without setting up an entire project.

You can inspect existing declarations with the following commands:

```text
jshell> /vars
jshell> /methods
jshell> /types
jshell> /imports
```

These commands help identify variables, methods, types, and imports created in the session. Use `/list` to view entered snippets; use `/list -all` when you need to see replaced, dropped, or startup snippets as well.

## 4. Exploring Java APIs with Imports and Tab Completion

A direct way to learn an API is to import the type you need, create a value, and call each method. For example, with the modern date-time API in `java.time`:

```java
import java.time.LocalDate;

var today = LocalDate.now();
today.plusDays(7);
today.getDayOfWeek();
today.isAfter(LocalDate.of(2020, 1, 1));
```

You can modify expressions to inspect each method's result, compare values, or combine them into a new expression. Experimenting this way helps you understand return types and how APIs work together before writing full source code.

JShell supports input completion using the **Tab** key. Type a variable or type name followed by a dot, then press Tab to see accessible members. For example, after creating `today`, type `today.` and press Tab. Completion also applies to command names, command options, and filenames when using `/open`.

To view loaded imports, run:

```text
jshell> /imports
```

By default, JShell loads a startup script with several commonly used imports, including packages such as `java.util`, `java.util.concurrent`, `java.util.function`, and `java.util.stream`. The `java.lang` package is always imported automatically by the Java language. Use `/list -start` to see startup snippets and `/imports` to check active imports in the session. When sharing an example or saving a script that needs to run reliably across environments, explicitly declare the imports the example depends on.

### Inspecting Method Signatures with Reflection

Tab completion is helpful during interactive exploration. When you need to filter a method list by name or inspect signatures, you can use the Reflection API:

```java
import java.util.Arrays;

Arrays.stream(String.class.getMethods())
    .filter(method -> method.getName().startsWith("strip"))
    .map(method -> method.toGenericString())
    .sorted()
    .toList();
```

The snippet above retrieves public methods of `String` whose names start with `strip`, converts them to signature strings, sorts them, and displays them as a list. This is a quick way to inspect method names, return types, and parameters without guessing from API names.

Two common Reflection methods have different scopes:

- `getMethods()` returns public methods of the type as well as inherited public methods.
- `getDeclaredMethods()` returns methods declared directly in the type, including non-public methods.

If your goal is to learn the public API callable by application code, start with `getMethods()`. Reflection displays structural information at runtime; it does not replace documentation explaining the API's meaning, preconditions, exceptions, and behavioral guarantees.

### Consulting Official API Documentation

Combine JShell with the Java API Specification for the exact JDK version. When you find a class or method to use, open its Javadoc to read the description, parameters, return values, exceptions, and compatibility notes. You can use the type and package name to locate the exact documentation page, such as `java.time.LocalDate`, `java.util.List`, or `java.lang.String`.

JShell helps answer "how does this code run with test data?", while Javadoc answers "what behavior does the API contract guarantee and how should it be used?". Use both before deciding to place an API call into source code.

## 5. Working with Collections and the Stream API

Collections and Streams are well suited for practicing expressions, lambdas, and method references. For example, create a list and filter elements by a condition:

```java
import java.util.List;

var scores = List.of(6, 8, 9, 5, 10);

scores.stream()
    .filter(score -> score >= 8)
    .toList();
```

You can transform each element or compute aggregates over the stream:

```java
scores.stream()
    .mapToInt(Integer::intValue)
    .average()
    .orElse(0.0);
```

These expressions let you experiment step by step: change the predicate in `filter`, swap the transformation in `map`, or inspect the result type of the terminal operation. `Stream.toList()` returns an unmodifiable list; if you need a mutable collection, choose a collection method suited to that requirement rather than assuming every stream result supports adding or removing elements.

You can also explore an object's API step by step:

```java
var selectedScores = scores.stream().filter(score -> score >= 8).toList();
selectedScores.size();
selectedScores.contains(10);
selectedScores.get(0);
```

This approach checks both the return values and the methods available on the resulting type.

## 6. Hands-On Practice: Creating and Exploring a Small API

The following exercise combines records, collections, Streams, and Reflection. Enter each snippet in order within the same JShell session.

**Step 1: Declare the data type**

```java
import java.util.List;
import java.util.Arrays;

record Task(String title, int estimateMinutes, boolean done) {}
```

**Step 2: Create test data**

```java
var tasks = List.of(
    new Task("Read API documentation", 30, false),
    new Task("Try JShell expressions", 20, true),
    new Task("Write unit tests", 45, false)
);
```

**Step 3: Filter incomplete tasks**

```java
var pendingTasks = tasks.stream()
    .filter(task -> !task.done())
    .toList();

pendingTasks;
```

**Step 4: Sum estimated time**

```java
var remainingMinutes = pendingTasks.stream()
    .mapToInt(Task::estimateMinutes)
    .sum();

remainingMinutes;
```

The result is `75`, corresponding to 30 + 45 minutes for the two incomplete tasks.

**Step 5: Inspect the record structure**

```java
Arrays.stream(Task.class.getRecordComponents())
    .map(component ->
        component.getName() + ": " + component.getType().getSimpleName())
    .toList();
```

The output shows the name and type of each record component. Try changing a data type, adding a component, or changing the filter condition and observe the impact on dependent snippets.

**Step 6: Inspect the type's methods**

```java
Arrays.stream(Task.class.getMethods())
    .filter(method -> method.getDeclaringClass() == Task.class)
    .map(method -> method.toGenericString())
    .sorted()
    .toList();
```

You will see the accessors generated by the record along with methods declared on the record. When you need deeper insight into a method, cross-reference this signature with the corresponding Java API documentation.

## 7. Using Project Libraries and Classes

JShell can access compiled classes and JAR libraries via the class path. For example, if a project has compiled classes in `build/classes/java/main` and libraries in `libs`, you can launch JShell with the class path:

**Windows:**

```powershell
jshell --class-path "build/classes/java/main;libs/example.jar"
```

**Linux or macOS:**

```shell
jshell --class-path "build/classes/java/main:libs/example.jar"
```

After launching, import the package of the class to test just as in Java source code:

```java
import com.example.service.PriceCalculator;
var calculator = new PriceCalculator();
```

Class path entries must point to directories containing compiled class files or to JAR files containing the packages to access. Code in the unnamed package (without a package declaration) cannot be accessed from JShell; organize classes into named packages to use them from this tool.

You can change the class path within a session using the `/env` command:

```text
jshell> /env --class-path "build/classes/java/main;libs/example.jar"
jshell> /env
```

The `/env` command displays the current environment configuration. When changing environment options, JShell resets the execution state and replays active snippets. Therefore, save any snippets you want to keep before changing the environment; runtime state created interactively in a session should not be treated as persistent data.

For modular applications, you can set the module path and specify modules to resolve:

```shell
jshell --module-path mods --add-modules com.example.app
```

Module names must match actual modules. Inside JShell, use `/env` to view configuration or `/help context` to look up environment option guidance.

## 8. Managing, Saving, and Reloading Snippets

A JShell session often contains many snippets. The following commands help track and manage them:

| Command | Purpose |
|---|---|
| `/vars` | List active variables and their values |
| `/methods` | List methods declared in the session |
| `/types` | List declared types |
| `/imports` | List current imports |
| `/list` | List active snippets |
| `/list -all` | List startup, failed, replaced, and dropped snippets as well |
| `/drop <id>` | Drop a snippet by ID |
| `/edit` | Open an editor to modify snippets |
| `/save <file>` | Save snippets to a file |
| `/open <file>` | Load snippets from a file into the current session |
| `/env` | View the session's environment configuration |
| `/reset` | Clear entered snippets and restart the session |
| `/exit` | Exit JShell |

Example of saving tested snippets:

```text
jshell> /save api-exploration.jsh
```

In another session, reload the file with:

```text
jshell> /open api-exploration.jsh
```

Script files can contain both Java snippets and JShell commands. You can also pass a file when launching the tool. For examples you plan to share, save the required imports and dependency declarations alongside the expressions so others can reproduce the results.

To view more detailed feedback after each input, launch in verbose mode:

```shell
jshell -v
```

Or switch the feedback mode inside a session:

```text
jshell> /set feedback verbose
```

If you need to start fresh, use `/reset`. This command removes entered snippets and re-runs the startup script; save anything you want to keep before resetting.

## 9. Handling Errors During Exploration

JShell displays compilation errors when a snippet is invalid and displays exceptions when compiled code encounters a runtime error. These two kinds of errors help identify issues in syntax, data types, parameters, or input data.

For example, the following call throws `NumberFormatException` because the string does not represent a valid integer:

```java
Integer.parseInt("Java");
```

You can test exception handling directly in the session:

```java
try {
    Integer.parseInt("Java");
} catch (NumberFormatException exception) {
    System.out.println(exception.getMessage());
}
```

If JShell switches to the `...>` prompt, the current input is still incomplete. Check parentheses, braces, and quotation marks before typing further. If an expression depends on an undeclared variable or type, create the declaration snippet first and then re-run the expression.

Some limitations to keep in mind:

- JShell evaluates snippets against the running JDK. Verify `jshell --version` if behavior differs from the project environment.
- External libraries must be on the class path or module path; JShell does not automatically infer all project dependencies and build settings.
- `/env` may reset execution state when changing environment options. Save snippets before changing configuration.
- Experiments in the REPL do not replace automated tests, integration checks, performance evaluations, or verifying behavior under the actual deployment configuration.
- When inspecting via Reflection, rely on public APIs and Javadoc; do not depend on internal library implementation classes.

## 10. Recommended API Exploration Workflow

When approaching an unfamiliar API, you can follow this sequence:

1. Verify the right JDK and launch JShell using that version.
2. Import the class or package to investigate.
3. Construct a small value using a constructor or factory method described in the documentation.
4. Call each method with easy-to-verify data; observe the return type and value.
5. Use Tab completion to discover accessible members; use `/vars`, `/methods`, and `/types` to inspect session state.
6. When method signatures are needed, use Reflection selectively and cross-reference with the JDK 27 Javadoc.
7. Save useful snippets with `/save`, then move stabilized code into the project and write appropriate tests.

## References

- [Java Shell User’s Guide — Release 27](https://docs.oracle.com/en/java/javase/27/jshell/index.html): official guide to JShell.
- [JShell Commands](https://docs.oracle.com/en/java/javase/27/jshell/commands.html): session management commands, Tab completion, and viewing snippets.
- [JShell External Code](https://docs.oracle.com/en/java/javase/27/jshell/external-code.html): configuring class path and module path to access external code.
- [Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/): official Javadoc documentation for Java SE and JDK APIs.
- [The jshell Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jshell.html): command-line launch syntax and tool options.
