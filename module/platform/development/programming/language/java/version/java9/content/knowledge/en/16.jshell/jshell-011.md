# Embedding the JShell API, Reading SnippetEvent, and Diagnostics

JShell is not only a REPL program running in the terminal. Since Java 9, the JDK provides an API in the `jdk.jshell` module so a Java application can create a JShell session, submit source code for evaluation, and receive results, snippet statuses, exceptions, and compiler diagnostics. This embedding approach is useful when building Java learning tools, interactive consoles, API sandboxes, or code-evaluation features in an IDE.

This API belongs to the JDK module `jdk.jshell`, not the foundational `java.base` module. The runtime environment must include that module; a custom runtime built with `jlink` needs to include `jdk.jshell` if the application uses the API.

## 1. Preparing the Module and Program

For a classpath project, compile and run using a JDK that includes JShell:

```bash
javac --add-modules jdk.jshell JshellApiDemo.java
java --add-modules jdk.jshell JshellApiDemo
```

For a modular project, declare the dependency in `module-info.java`:

```java
module demo {
    requires jdk.jshell;
}
```

If the compiler reports that `jdk.jshell` cannot be found, verify that you are using a JDK rather than a stripped-down runtime and whether the module is being resolved.

Key types to know:

- `JShell`: manages a code evaluation session and the state of snippets.
- `Snippet`: represents a unit of code submitted to the session, such as a variable, method, or class declaration, or an expression.
- `SnippetEvent`: notifies about the result or status change of a snippet.
- `Diag`: describes a warning or error detected during parsing or compilation.

## 2. Creating and Managing a JShell Session

The shortest way to create a session is `JShell.create()`. Each JShell instance holds its own state: variables, imports, methods, and types declared in that session.

```java
import jdk.jshell.JShell;

public class SimpleSession {
    public static void main(String[] args) {
        try (JShell shell = JShell.create()) {
            shell.eval("int price = 120;");
            shell.eval("price * 2").forEach(event ->
                    System.out.println(event.value()));
        }
    }
}
```

Output:

```text
240
```

`JShell` implements `AutoCloseable`, so use try-with-resources to close the session and release execution resources when finished.

When you need to control the snippet input/output streams, you can create a session with the builder:

```java
JShell shell = JShell.builder()
        .in(inputStream)
        .out(outputStream)
        .err(errorStream)
        .build();
```

These streams are useful when integrating JShell into an application UI instead of letting evaluated code write directly to the default streams. The builder also provides options to configure the compiler and execution engine; only configure them when the application has specific requirements.

If snippets need external libraries, add JARs to the session classpath with `shell.addToClasspath(path)` before evaluating code that uses those libraries. The path must point to a readable library in the JShell execution environment.

## 3. Evaluating Code and Receiving SnippetEvent

The central method is:

```java
List<SnippetEvent> events = shell.eval("int total = 10;");
```

`eval(String)` accepts the snippet source code and returns a list of `SnippetEvent` objects. The list may contain multiple events: in addition to the newly submitted snippet, JShell may also report related snippets whose statuses changed due to the new definition.

Therefore, iterate over the entire list instead of assuming every call returns only one event:

```java
for (SnippetEvent event : shell.eval("total * 2")) {
    System.out.println(event.value());
}
```

Important properties of `SnippetEvent`:

| Member | Meaning |
|---|---|
| `snippet()` | The created or affected snippet; you can read `id()`, `source()`, `kind()`, `subKind()`. |
| `previousStatus()` | The status of the snippet before the event. |
| `status()` | The new status after processing. |
| `value()` | The resulting value if evaluation produced a value; may be `null`. |
| `exception()` | The exception thrown during execution, if any. |
| `causeSnippet()` | The snippet that caused this snippet's status change; typically `null` for direct events. |
| `isSignatureChange()` | Indicates whether the snippet's signature changed. |

### Statuses to Recognize

Status is represented by `Snippet.Status`, not a single boolean flag:

- `VALID`: the snippet is valid.
- `RECOVERABLE_DEFINED` and `RECOVERABLE_NOT_DEFINED`: recoverable states when unresolved dependencies are added later.
- `REJECTED`: the snippet was rejected, typically due to a compilation error.
- `OVERWRITTEN`: an old definition was replaced by a new definition.
- `DROPPED`: the snippet was removed from the session.
- `NONEXISTENT`: the snippet does not yet exist in the session.

For general classification, `Snippet.Status` also provides `isActive()` and `isDefined()`. These two methods are more reliable than inferring status from display strings.

## 4. Reading Diagnostics from a Snippet

`SnippetEvent.status()` indicates the overall status. To find out why the compiler rejected a snippet, use:

```java
shell.diagnostics(event.snippet())
```

The method returns `Stream<Diag>`. Each `Diag` provides details about an error or warning:

- `isError()`: distinguishes errors from warnings.
- `getCode()`: the diagnostic identifier code from the compiler.
- `getMessage(Locale.ROOT)`: the message text in the chosen locale.
- `getStartPosition()`, `getEndPosition()`, and `getPosition()`: diagnostic positions within the snippet source.
- `Diag.NOPOS`: value indicating that position information is unavailable.

Example:

```java
shell.diagnostics(event.snippet()).forEach(diag -> {
    String severity = diag.isError() ? "ERROR" : "WARNING";
    System.out.println(severity + ": "
            + diag.getMessage(Locale.ROOT));
    System.out.println("code=" + diag.getCode());
    System.out.println("range="
            + diag.getStartPosition() + ".."
            + diag.getEndPosition());
});
```

Do not use message text or compiler codes as fixed business keys. Wording can change across JDK versions and locales; rely on status, `isError()`, and positions to build user feedback.

## 5. Distinguishing Compilation Errors from Runtime Exceptions

These two cases travel through different information paths:

**Compilation errors:** for example, using an undeclared variable. The snippet typically has status `REJECTED`; `shell.diagnostics(snippet)` provides the error and corresponding position.

**Runtime exceptions:** for example, division by zero. The code still compiles, so the snippet can have status `VALID`, while `event.exception()` holds the exception thrown during execution. With `EvalException`, you can retrieve the original exception class name via `getExceptionClassName()`.

In addition, `UnresolvedReferenceException` represents the case where a declaration depends on an unresolved reference; `getSnippet()` identifies the related declaration. Do not conclude that empty diagnostics mean the snippet necessarily ran successfully: check `exception()` as well.

## 6. Complete Example: Evaluating Snippets, Reading Events and Diagnostics

Create the file `JshellApiDemo.java`:

```java
import java.util.Locale;
import jdk.jshell.Diag;
import jdk.jshell.EvalException;
import jdk.jshell.JShell;
import jdk.jshell.Snippet;
import jdk.jshell.SnippetEvent;

public class JshellApiDemo {
    private static void evaluate(JShell shell, String source) {
        System.out.println(">>> " + source);

        for (SnippetEvent event : shell.eval(source)) {
            Snippet snippet = event.snippet();

            System.out.printf(
                    "id=%s kind=%s previous=%s status=%s%n",
                    snippet.id(),
                    snippet.kind(),
                    event.previousStatus(),
                    event.status());

            if (event.value() != null) {
                System.out.println("value=" + event.value());
            }

            if (event.causeSnippet() != null) {
                System.out.println(
                        "cause=" + event.causeSnippet().source());
            }

            if (event.exception() != null) {
                System.out.println(
                        "exception="
                                + event.exception().getClass()
                                        .getSimpleName());

                if (event.exception() instanceof EvalException evalException) {
                    System.out.println(
                            "exceptionType="
                                    + evalException.getExceptionClassName());
                }
            }

            shell.diagnostics(snippet).forEach(diag -> {
                String severity = diag.isError() ? "ERROR" : "WARNING";
                String position = diag.getStartPosition() == Diag.NOPOS
                        ? "position unavailable"
                        : diag.getStartPosition()
                                + ".." + diag.getEndPosition();

                System.out.printf(
                        "diagnostic %s [%s] %s: %s%n",
                        severity,
                        diag.getCode(),
                        position,
                        diag.getMessage(Locale.ROOT));
            });
        }
    }

    public static void main(String[] args) {
        try (JShell shell = JShell.create()) {
            evaluate(shell, "int count = 3;");
            evaluate(shell, "count * 2");
            evaluate(shell, "int invalid = missingName + 1;");
            evaluate(shell, "int crash = 10 / 0;");
        }
    }
}
```

Compile and run:

```bash
javac --add-modules jdk.jshell JshellApiDemo.java
java --add-modules jdk.jshell JshellApiDemo
```

Excerpt of output on JDK 24.0.2:

```text
>>> int count = 3;
id=1 kind=VAR previous=NONEXISTENT status=VALID
value=3
>>> count * 2
id=2 kind=VAR previous=NONEXISTENT status=VALID
value=6
>>> int invalid = missingName + 1;
id=3 kind=VAR previous=NONEXISTENT status=REJECTED
diagnostic ERROR [...] 14..25: cannot find symbol
>>> int crash = 10 / 0;
id=4 kind=VAR previous=NONEXISTENT status=VALID
exception=EvalException
exceptionType=java.lang.ArithmeticException
```

Full compiler messages may vary across JDK versions. The key point is that an undefined variable error produces diagnostics and status `REJECTED`, whereas division by 0 passes compilation but produces an `EvalException` at runtime.

## 7. Events of Dependent Snippets

A single evaluation can change the status of existing snippets. For example, redefining a variable that a method references:

```java
try (JShell shell = JShell.create()) {
    shell.eval("int base = 1;");
    shell.eval("int twice() { return base * 2; }");

    for (SnippetEvent event : shell.eval("int base = 4;")) {
        String cause = event.causeSnippet() == null
                ? "-"
                : event.causeSnippet().source();

        System.out.printf(
                "snippet=%s | %s -> %s | cause=%s%n",
                event.snippet().source(),
                event.previousStatus(),
                event.status(),
                cause);
    }
}
```

The event list may contain the newly entered snippet and the old replaced snippet. For events caused by dependency effects, `causeSnippet()` helps identify which snippet triggered the change. This is why an integrating application should process every event and not just read the first element.

## 8. Processing Workflow in an Application

An integration flow typically has these steps:

1. Create a `JShell` for the interactive session and configure I/O streams if the UI needs to capture output separately.
2. Submit a snippet via `eval(source)`.
3. Iterate over all returned `SnippetEvent` instances; record the snippet, previous/new status, value, and causing snippet if present.
4. Read `diagnostics(snippet)` to display compilation errors or warnings.
5. Check `exception()` to handle runtime exceptions.
6. Close the session with `close()` when the user finishes.

If you need to display session state, JShell also provides streams such as `snippets()`, `variables()`, `methods()`, `types()`, and `imports()`. They allow an application to retrieve lists of snippets by kind without having to re-parse the entire source history itself.

## 9. Deployment Considerations

- **Do not treat JShell as a security sandbox.** Evaluated code can perform operations with the permissions of the runtime environment. Do not pass untrusted code into the same process that has access to secrets or critical resources; if running user code is necessary, isolate it via OS or container mechanisms and enforce resource limits.
- **Do not ignore dependent events.** Redefining a variable, method, or type can affect other snippets in the same session.
- **Do not confuse diagnostics with exceptions.** Diagnostics describe parsing/compilation issues; exceptions reflect errors during execution.
- **Do not keep JShell open indefinitely after a session ends.** Close the session to free resources and avoid accidentally reusing stale state.
- **Verify modules in the deployment environment.** A custom runtime may not include `jdk.jshell`, even if the application compiled successfully on a full JDK.
- **Do not rely on error message wording.** Use status, error kind, diagnostic codes, and positions to build logic; message text should be displayed as helpful information for the user.

The JShell API turns the snippet evaluator into a component that can be integrated into Java applications. By reading `SnippetEvent`, `Diag`, and `exception()` together, a program can distinguish valid code, compiler errors, runtime errors, and changes propagated to dependent snippets.