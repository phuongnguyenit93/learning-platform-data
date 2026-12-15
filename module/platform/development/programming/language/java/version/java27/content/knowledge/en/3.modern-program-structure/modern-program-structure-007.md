# Reading Compilation Errors, Stack Traces, and Debugging with an IDE

When developing Java 27 programs, you will commonly encounter three situations: the source code fails to compile, the program throws an exception at runtime, or the program runs normally yet produces the wrong result. Each situation requires a different investigation approach. Knowing how to read compiler messages, trace stack traces, and control execution with a debugger helps you find the true root cause instead of making trial-and-error edits across many lines of code.

This article presents practical workflows with JDK 27 and modern Java-capable IDEs, focusing on IntelliJ IDEA and Visual Studio Code. Menu names, keyboard shortcuts, and some capabilities may vary depending on the IDE version, extensions, and keymap in use.

## 1. Distinguishing Compile-Time Errors, Runtime Failures, and Logic Bugs

Before investigating, determine which stage the program is failing in.

| Issue Type | When It Occurs | Common Symptoms | How to Start Handling |
|---|---|---|---|
| Compile-time error | While the compiler checks source code | `error:`, `cannot find symbol`, `incompatible types`, syntax errors | Read the first diagnostic, open the exact file and line indicated, check data types, names, and statement syntax |
| Runtime failure | After the program compiles and begins executing | Exception or Error with a stack trace | Read the exception type and message, trace the stack frames and `Caused by` sections |
| Logic bug | Program still runs, but output or state is wrong | Not necessarily any error message or stack trace | Reproduce the scenario, set a breakpoint before the wrong result occurs, inspect values step by step |

A compile-time error prevents the program from launching. An exception can halt a thread or the entire application if left unhandled. Logic bugs are often harder to spot because the program may still terminate with a success exit code.

## 2. Reading Java Compiler Error Messages

`javac` reads Java source code and compiles it into class files that run on the JVM. When an error occurs, the compiler typically reports the file, line number, error category, and approximate position in the statement.

For example, suppose `Price.java` contains:

```java
public class Price {
    public static void main(String[] args) {
        int quantity = "3";
        System.out.println(quantity);
    }
}
```

When compiling, you will receive a diagnostic similar to:

```text
Price.java:3: error: incompatible types: String cannot be converted to int
        int quantity = "3";
                       ^^^
1 error
```

Read the message in this order:

1. `Price.java:3` indicates the file and line to inspect.
2. `error` indicates this is an error preventing compilation from completing.
3. `incompatible types` describes the problem category: the expression type on the right-hand side cannot be assigned to an `int` variable.
4. The `^` marker highlights the location the compiler draws attention to. It helps narrow down the spot, though the cause sometimes lies in an expression or declaration on a preceding line.

Fix it by intentionally converting the string to a number:

```java
public class Price {
    public static void main(String[] args) {
        int quantity = Integer.parseInt("3");
        System.out.println(quantity);
    }
}
```

If the data comes from a user or an external source, check for non-numeric strings. `Integer.parseInt` can throw `NumberFormatException`; successful compilation does not guarantee valid input data.

### Common Diagnostic Forms

| Message | Meaning | What to Check |
|---|---|---|
| `';' expected` or `')' expected` | Missing terminator or closing delimiter required by syntax | Check the indicated line and the expression immediately preceding it |
| `cannot find symbol` | Variable, method, class, or member name not found in the current scope | Check spelling, declarations, imports, access scope, and dependencies |
| `incompatible types` | Value cannot be assigned or passed to a parameter of the required type | Check actual type, declared type, and conversions |
| `method ... cannot be applied to given types` | No overload matches the number or types of arguments passed | Compare the method signature with each argument's type |
| `unreported exception ... must be caught or declared to be thrown` | A checked exception has not been handled or declared in `throws` | Decide whether to handle it locally or propagate responsibility to the caller |
| `package ... does not exist` | Compiler cannot find the required package or module | Check dependencies, class path, module path, and build configuration |
| `duplicate class` | A class definition with the same fully qualified name appears twice in compilation scope | Check source sets, packages, and files included in the build |

Do not fix only the highlighted character while ignoring the message. For example, a single missing brace can cause the compiler to report many cascading errors on subsequent lines. Fix the first structural error and recompile to see whether the remaining errors actually exist.

### Distinguishing Errors and Warnings

- **Error**: the compiler cannot produce a valid compilation output for the affected code.
- **Warning**: the compiler detects potentially problematic usage; by default warnings do not stop compilation unless the build enables an option like `-Werror`.
- **Note**: additional information, such as the compiler noting that certain operations use deprecated or unchecked APIs.

Warnings should still be reviewed. A warning about an unsafe cast, a deprecated API, or generic operations can foreshadow hard-to-find runtime bugs. Avoid suppressing all warnings just to make output look cleaner.

## 3. Using javac for Clearer Diagnostics

For small examples, you can invoke the compiler directly from the terminal. JDK 27 provides the following useful options:

| Option | Effect |
|---|---|
| `--release 27` | Compiles against Java SE 27 language rules and APIs, and generates class files targeting that release |
| `-Xdiags:verbose` | Selects the compiler's detailed diagnostic mode |
| `-Xlint:all` | Enables all lint warning groups |
| `-g` | Generates full debug information, including local variable info |
| `-d out` | Places generated class files into the `out` directory |

Example:

```bash
javac --release 27 -Xdiags:verbose -Xlint:all -g -d out src/Price.java
```

After compiling without errors, class files are placed in the output directory. You can run the program using the matching class path, for example:

```bash
java -cp out Price
```

`--release 27` is particularly helpful when the JDK used for compiling and the project's target Java version need to be explicitly specified. Do not combine `--release` with `--source` or `--target` in the same command; those options cannot be used together according to `javac` rules.

By default, `javac` generates line number and source filename information to support stack traces. The `-g` option adds debug information, including local variable names, helping debuggers display data in certain build configurations. If the project uses Maven or Gradle, check the build's compiler configuration rather than manually compiling a single file and concluding the entire project has been verified. Build tools also manage dependencies, source sets, annotation processors, and the module path.

For projects using build tools, run the project's own compilation task, such as:

```bash
# Gradle Wrapper
./gradlew compileJava

# Maven Wrapper
./mvnw compile
```

On Windows, use the corresponding wrapper scripts such as `gradlew.bat` or `mvnw.cmd`. Wrappers ensure the development team uses the build tool version configured by the project.

## 4. What Is a Stack Trace?

When a `Throwable` is created, it can capture a message, a cause, and a snapshot of the thread's stack frames at that point in time. When printing a stack trace, Java displays the throwable type, message, and relevant execution locations. A stack trace is thus a record of the method-call path leading to the exception.

Example:

```text
Exception in thread "main" java.lang.NullPointerException: Cannot invoke "String.trim()" because "rawName" is null
    at app.NameNormalizer.normalize(NameNormalizer.java:8)
    at app.CustomerService.register(CustomerService.java:24)
    at app.Main.main(Main.java:12)
```

Components to read:

- `Exception in thread "main"`: an unhandled exception escaped the `main` thread.
- `java.lang.NullPointerException`: the exception class indicating the error category.
- The message after the colon: describes the specific situation if the throwable carries a message.
- `at app.NameNormalizer.normalize(NameNormalizer.java:8)`: method, source file, and line number of a stack frame.
- Subsequent lines represent the methods that called into the current method.

Top stack frames are usually the calls closest to where the exception was created; lower frames are earlier callers. Use the package, class, method name, and line number to open the exact spot in source code. If `Native Method` or `Unknown Source` is displayed, file/line information is unavailable for that frame.

**The first line in application code is not necessarily the root cause.** It is typically the spot where the operation failed. Read the input data, callers, and cause chain as well to understand why that state occurred.

## 5. Reading `Caused by`, `Suppressed`, and Abbreviated Frames

A higher-level exception can wrap a lower-level exception. For example, a service may want to express an error in business terms while the immediate cause is an I/O error:

```java
try {
    repository.load(orderId);
} catch (IOException cause) {
    throw new IllegalStateException(
            "Unable to load order " + orderId,
            cause
    );
}
```

The stack trace can show:

```text
java.lang.IllegalStateException: Unable to load order 42
    at app.OrderService.load(OrderService.java:31)
    at app.OrderController.show(OrderController.java:18)
Caused by: java.io.IOException: Connection timed out
    at app.OrderRepository.load(OrderRepository.java:57)
    ... 2 more
```

Meaning:

- The outermost exception (`IllegalStateException`) describes the error that the service layer exposes to its caller.
- `Caused by` points to the exception used as the cause of the outer exception. In the example, investigate the connection in the repository.
- `... 2 more` means the remaining two stack frames match the frames of the enclosing stack trace and are therefore abbreviated.

When creating a wrapping exception, preserve the cause:

```java
throw new IllegalStateException("Unable to load order " + orderId, cause);
```

If you only construct a new exception from `cause.getMessage()` or record only the message and discard the original throwable, you lose the exception type, original stack trace, and causal relationship. When crossing abstraction layers, add helpful context and pass the cause into the constructor.

### Suppressed Exceptions

`Suppressed` typically appears when multiple operations fail together and Java must choose one primary exception to propagate outward. A common scenario is `try`-with-resources: an exception inside the `try` body is propagated out, while an exception thrown when closing the resource is attached to the suppressed list.

```java
try (var reader = Files.newBufferedReader(path)) {
    process(reader);
}
```

If both `process(reader)` and `close()` fail, the stack trace can contain:

```text
java.io.IOException: Unable to process data
    at app.Importer.process(Importer.java:22)
    at app.Importer.run(Importer.java:14)
Suppressed: java.io.IOException: Unable to close resource
    at app.ReaderResource.close(ReaderResource.java:19)
```

Suppressed exceptions provide extra details about failures during cleanup. Do not overlook this section when errors involve files, streams, connections, or closeable resources.

### Traversing the Exception Chain via Java API

You can access a throwable's data inside an error-handling method:

```java
static void inspectException(Throwable exception) {
    System.err.println("Error: " + exception.getMessage());

    Throwable cause = exception.getCause();
    while (cause != null) {
        System.err.println("Cause: " + cause);
        cause = cause.getCause();
    }

    for (Throwable suppressed : exception.getSuppressed()) {
        System.err.println("Cleanup error: " + suppressed);
    }
}
```

This snippet demonstrates traversing direct causes and the suppressed list of the current exception. In real applications, use the application's logging framework to log the throwable with necessary context; avoid logging only `exception.getMessage()`, as that drops the stack trace.

## 6. Understanding Common Runtime Exceptions in Java

Familiar exception types and investigation directions:

| Exception | Common Scenario | What to Check |
|---|---|---|
| `NullPointerException` | Accessing a method or field through a `null` reference | Which variable is null, where the data originated, whether the method contract permits null |
| `IndexOutOfBoundsException` | Index outside the range of a collection or list | Index value, collection size, loop conditions |
| `ArrayIndexOutOfBoundsException` | Accessing an array with an invalid index | Array length and index calculation |
| `NumberFormatException` | Converting a string without a valid numeric format into a number | Input value, whitespace, separators, and formatting rules |
| `ClassCastException` | Casting an object to an incompatible type at runtime | Actual runtime type of the object, inheritance hierarchy, and generic boundaries |
| `IllegalArgumentException` | Method receives an argument outside its accepted domain | Input conditions and method contract |
| `IOException` | Error reading/writing or accessing a resource | Path, permissions, file state, network, or device |
| `ConcurrentModificationException` | Data structure detects improper modification during iteration | How the collection is modified inside a loop and synchronization mechanisms |

Do not simply swap exception types or catch all exceptions just to keep the program running. Identify the operation's contract, the actual data, and the appropriate recovery path. Handle exceptions only where there is enough context to make a meaningful decision.

### Helpful NullPointerException

Modern JVMs can provide more detailed messages for JVM-thrown `NullPointerException` instances, for example:

```text
Cannot invoke "String.trim()" because "rawName" is null
```

The message identifies which operation failed and which reference had the `null` value. This is the Helpful NullPointerExceptions capability introduced in JEP 358 and available in modern JDKs. Exact messages depend on the expression, bytecode, and information the JVM can determine; exceptions instantiated directly by application code with custom messages will display those messages.

Example code causing the error:

```java
public final class NameNormalizer {
    public String normalize(String rawName) {
        return rawName.trim().toUpperCase(Locale.ROOT);
    }
}
```

If `rawName` is `null`, the `trim()` call fails. The fix depends on the data contract. If a name is mandatory, you can reject invalid input at the system boundary:

```java
public final class NameNormalizer {
    public String normalize(String rawName) {
        if (rawName == null || rawName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }

        return rawName.trim().toUpperCase(Locale.ROOT);
    }
}
```

This example requires adding `import java.util.Locale;`. Clear error messages tell callers the input is invalid; a debugger helps trace back how null data reached the method.

## 7. A Systematic Debugging Workflow

When encountering a bug, follow a repeatable workflow:

1. **Reproduce the failure:** record the actions, input data, environment, and steps that trigger the issue. A failure that cannot be reliably reproduced is difficult to verify as fixed.
2. **Identify the stage:** compile-time error, runtime exception, or wrong logical result. Pick the corresponding tool.
3. **Read the first evidence:** for the compiler, start from the first diagnostic; for runtime, start from the exception type and stack trace; for logic bugs, determine where the actual result diverges from the expected result.
4. **Narrow the scope:** open the relevant source frame or place a breakpoint near where the data first goes wrong. There is no need to step through the entire program from `main` if you already have a reliable location.
5. **Inspect state:** observe parameters, local variables, object fields, method return values, and the call stack.
6. **Follow execution flow:** use Step Over, Step Into, and Step Out to pinpoint the moment state transitions from valid to invalid.
7. **Fix the root cause:** update the logic or data contract at the responsible location; avoid merely masking exceptions.
8. **Re-run verification:** reproduce the failure scenario, run related tests, and check edge cases that could be affected.

Write down a hypothesis before editing, such as: "`rawName` becomes null after reading the customer profile." Then use breakpoints and watches to confirm or refute that hypothesis. This ensures every fix is backed by evidence.

## 8. Using the Debugger in an IDE

A debugger lets you pause program execution and inspect state right at the moment of execution. Popular modern Java IDEs provide core capabilities such as breakpoints, variable inspection, call stacks, step execution, expression evaluation, and pausing on exceptions.

### Essential Debugger Actions

| Action | Meaning | When to Use |
|---|---|---|
| Breakpoint | Pauses when execution reaches the marked location | Place before a suspicious line or where data enters a processing layer |
| Conditional breakpoint | Pauses only when a conditional expression evaluates to true | Large loops or failures occurring only for a specific ID |
| Exception breakpoint | Pauses when an exception of a specific type is thrown | Observing state where the exception originates, even if caught by another layer |
| Step Over | Executes the current line and stops at the next line without entering called methods | Skipping trusted methods and observing return values |
| Step Into | Enters the called method | Inspecting how a method computes values or mutates state |
| Step Out | Continues until exiting the current method and returns to its caller | Once you understand the method body or want to return to the calling layer |
| Continue/Resume | Continues until the next breakpoint or program termination | Moving to the next stopping point after finishing inspection |
| Variables / Watches | Displays variable values or watched expressions | Comparing values before and after an operation |
| Call Stack | Displays the call chain and lets you select frames to inspect | Identifying who called the current method and where arguments came from |
| Logpoint | Logs information when reached without pausing execution | Tracing loops or execution flow without continuous interruptions |

Action names and shortcuts may differ across IDEs and keymaps. Rely on the action labels in the Debug tool window if your machine's shortcuts do not match examples.

### Practicing with IntelliJ IDEA

1. Open the Java project and verify that the Project SDK and run configuration use JDK 27.
2. Open the file containing the line to investigate. Click in the left gutter next to an executable line number to set a line breakpoint.
3. Select the application's Run/Debug configuration and launch with **Debug**.
4. When the program pauses, inspect **Variables** to examine local variables and fields; inspect **Frames/Call Stack** to see the execution path to the current location.
5. Use **Step Over** to step past the current line, **Step Into** to enter a method, and **Step Out** to return to the caller.
6. Add expressions to **Watches** or use Evaluate Expression to check a value within the selected frame.
7. If you need to pause right when an exception is thrown, open breakpoint configuration and add a **Java Exception Breakpoint** for the exception type to monitor.

IntelliJ IDEA also supports conditional breakpoints and logpoints. Use a condition when only certain invocations fail; use a logpoint when you want to log values without pausing the program. Exact features and shortcuts depend on version and keymap.

### Practicing with Visual Studio Code

1. Install **Extension Pack for Java**, which includes the **Debugger for Java** extension.
2. Open the Java project folder and wait for the extension to finish loading the project.
3. Set a breakpoint by clicking in the gutter next to the line where you want to pause.
4. Open **Run and Debug**, pick an appropriate configuration, or use the Debug Java command on `main()` when the extension recognizes the entry point.
5. Press `F5` to start the debug session.
6. When the program pauses, inspect **VARIABLES**, **CALL STACK**, and **DEBUG CONSOLE**.
7. Use Step Over, Step Into, Step Out, or Continue on the debug toolbar to control execution.

For applications needing command-line arguments, environment variables, or custom launch settings, create or edit `.vscode/launch.json` following the Debugger for Java guide. If the program reads keyboard input, select an appropriate terminal because VS Code's default Debug Console does not accept interactive input.

## 9. Hands-On Root Cause Investigation with Breakpoints

Suppose a program normalizes customer names but occasionally throws a `NullPointerException`. Start with a breakpoint where the data is received:

```java
public final class CustomerService {
    private final NameNormalizer normalizer = new NameNormalizer();

    public String register(String rawName) {
        String normalizedName = normalizer.normalize(rawName);
        return "Registered: " + normalizedName;
    }
}
```

Set a breakpoint on the line calling `normalizer.normalize(rawName)`, then run the program with the failing scenario.

At the breakpoint:

1. Check the value of `rawName`. If it is already `null`, the cause occurred before `normalize` was called.
2. Inspect the Call Stack to identify the caller passing the argument into `register`.
3. Select the caller's frame to inspect its corresponding variables or parameters. If needed, set a breakpoint where the data is read or transformed.
4. Step through execution to pinpoint the first statement producing the invalid value.
5. Fix at the right place: validate data at the receiving boundary, enforce the contract, or adjust null handling per business requirements.

If `rawName` usually has a value and only a specific customer fails, use a conditional breakpoint with an appropriate condition, such as checking a customer ID or `rawName == null`. The condition must use valid variable names present in the breakpoint's scope.

### Tracking Loops and Changing Data

For bugs appearing after many loop iterations, an ordinary breakpoint may force you to press Continue repeatedly. Use a conditional breakpoint to pause when the index reaches a value of interest, or a logpoint to record values on each pass.

For example, with the snippet:

```java
for (int index = 0; index < orders.size(); index++) {
    total += orders.get(index).amount();
}
```

You can set the condition `index == 25` to inspect the element on the 26th iteration, or track `orders.get(index).amount()` using a watch/logpoint. Ensure conditional expressions do not mutate data.

### Debugging Multiple Threads

In multi-threaded applications, each thread has its own call stack. When the debugger pauses the application, select the appropriate thread in the Threads list and then select the matching frame to view variables. Do not assume the `main` thread's stack trace describes the entire application's activity. For data-race issues, observe where shared fields are read/written, execution ordering, and synchronization conditions.

## 10. Ensuring the IDE and Build Use the Same Java Configuration

A common source of confusion is compiling with JDK 27 in the terminal while the IDE or build tool uses a different JDK. When that happens, warnings and errors shown in the editor may not match actual build results.

Check the related settings:

- **Project SDK/JDK:** the JDK used to analyze and run the project in the IDE.
- **Language level:** the Java syntax level permitted by the editor in the project.
- **Compiler release:** the target Java version for which the build produces class files and checks APIs.
- **Gradle JVM:** the JDK running the Gradle daemon; must match the Gradle version and project configuration.
- **Maven JDK/Runner JRE:** the JDK the IDE uses to run Maven, if Maven is invoked from the IDE.
- **Run/Debug configuration:** main class, classpath/module path, program arguments, VM options, and environment variables.

After changing settings, reload the project or sync the build tool if prompted by the IDE, then re-run the build task. If the terminal and IDE produce different results, compare the actual JDK, compiler release, dependencies, and run configuration before editing source code.

## 11. Mistakes to Avoid When Investigating Bugs

- **Looking only at the last line of a stack trace:** you may miss the root exception in `Caused by` or secondary errors in `Suppressed`.
- **Editing the highlighted line without reading the diagnostic:** the caret only shows where the compiler localized the issue; the cause may lie in a related expression or declaration.
- **Catching `Exception` and ignoring it:** the program may continue in an invalid state and erase clues to the root cause.
- **Logging only the message without the throwable:** logs lose the stack trace needed to trace the call path.
- **Setting breakpoints on too many lines:** debugging sessions become slow and unfocused. Start from a single evidence-backed location.
- **Evaluating expressions with side effects in Watches/Evaluate:** calling a method can mutate state or trigger I/O, distorting the symptom under investigation. Prefer read-only expressions.
- **Not checking the selected thread/frame:** displayed values belong to the current frame; selecting the wrong thread or frame easily leads to false conclusions.
- **Assuming an IDE build pass means all checks pass:** still run the project's actual build tasks and tests.
- **Fixing a bug without re-running the reproduction case:** always confirm the original failure is gone and check related cases.

## 12. Official References

- [Oracle — The `javac` Command (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): diagnostic structure, `--release`, `-Xdiags`, `-Xlint`, `-g`, and how the compiler operates.
- [Oracle — `Throwable` (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Throwable.html): stack traces, causes, suppressed exceptions, and error-inspection APIs.
- [Oracle — `NullPointerException` (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/NullPointerException.html): NPE conditions and detailed messages.
- [OpenJDK — JEP 358: Helpful NullPointerExceptions](https://openjdk.org/jeps/358): design of detailed NPE messages in the JVM.
- [JetBrains — Debug code](https://www.jetbrains.com/help/idea/debugging-code.html): debugging workflow in IntelliJ IDEA.
- [JetBrains — Breakpoints](https://www.jetbrains.com/help/idea/using-breakpoints.html): line, method, field, exception, conditional breakpoints, and logpoints.
- [JetBrains — Step through the program](https://www.jetbrains.com/help/idea/stepping-through-the-program.html): Step Over, Step Into, and Step Out.
- [Visual Studio Code — Running and debugging Java](https://code.visualstudio.com/docs/java/java-debugging): Debugger for Java, launch configuration, breakpoints, variables, call stack, and debug console.

When reading errors, treat diagnostics or stack traces as evidence for forming hypotheses. The compiler identifies invalid source conditions; stack traces reveal the call path leading to an exception; the debugger lets you inspect data at the exact moment in time. Combining all three with a clear reproduction case helps you locate and fix the root cause of bugs in Java 27 programs.
