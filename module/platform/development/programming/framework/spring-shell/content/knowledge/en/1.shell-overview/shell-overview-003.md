# The Read–Eval–Print Loop in a REPL

REPL stands for *Read–Eval–Print Loop*: read a command line, parse and execute that command, print the result, and loop back to wait for the next line. This is how an interactive command-line application works: users enter commands at a prompt, receive immediate feedback in the terminal, and continue working without restarting the application after each command.

Spring Shell provides the foundation for building this type of application with Spring. Developers declare commands, describe arguments, add conversion and validation, and let Spring Shell connect terminal input to the corresponding command. Within the Spring Shell module, the REPL is the basis for understanding how commands are received and executed; topics such as help, auto-completion, output formatting, scripting, exit codes, testing, and packaging extend individual parts of that flow.

## How does the REPL operate?

An interactive session typically begins after the Spring application starts and commands have been registered. Spring Shell displays a prompt and waits for the user to enter a line. That line goes through the steps of reading, parsing, argument conversion and validation, command execution, and result handling for display. Once finished, the shell displays the prompt again and waits for the next command.

```mermaid
flowchart TD
    A[Start application and register commands] --> B[Display prompt, read a line]
    B --> C{Exit session requested?}
    C -- Yes --> Z[End interactive session]
    C -- No --> D[Parse command line]
    D --> E[Identify command and arguments]
    E --> F[Convert types and validate data]
    F --> G[Execute command method]
    G --> H[Handle result or error]
    H --> I[Display feedback in terminal]
    I --> B
    D -. Syntax error or unknown command .-> J[Prepare error message]
    E -. Argument binding error .-> J
    F -. Invalid data .-> J
    G -. Execution error .-> J
    J --> I
```

The diagram shows the conceptual flow. Specific error handling details, prompt rendering, and exit conditions depend on the application's configuration and Spring Shell version.

## 1. Read — reading input

In the *Read* step, the shell waits for the user to enter a command and passes the received line of text to the processor. The prompt indicates that the application is ready to accept commands. For example, `app:>` might be an application's prompt; the user types `greet --name Lan` after that prompt.

The input to the REPL is the command line entered by the user during the interactive session. A line can contain a command name, options, and their values. Users may need to enclose a value in quotes if it contains spaces, such as `report --title "November Revenue"`. How quotes are parsed specifically is determined by the shell's command-line parser.

Read only receives text. At this stage, the shell does not yet know whether the command exists or whether the values entered by the user have the right types. Those checks belong to the subsequent steps.

## 2. Parse — analyzing and resolving the command

In the *Parse* step, Spring Shell breaks the line just read into meaningful components: command name, options, arguments, and corresponding values. Then the shell looks up a registered command whose key matches the command name entered by the user.

For example, the line:

```text
greet --name Lan
```

can be interpreted as:

| Component | Value |
|---|---|
| Command name | `greet` |
| Option name | `--name` |
| Argument value | `Lan` |

If the user enters an unregistered command name, the shell cannot select a handler method and must return an appropriate message. If the syntax is invalid, such as a missing value for a required option, the error is detected during parsing or argument binding.

After identifying the command, Spring Shell binds the input values to the handler method's parameters. Depending on how the command is declared, arguments can be passed via named options or positionally. Default values allow the command to continue working when the user omits an optional parameter.

## 3. Convert and validate — type conversion and argument validation

The command line is read as text, whereas a Java method might require `int`, `long`, `boolean`, a date, or another data type. Spring Shell works with a conversion mechanism to transform input values into the parameter types declared by the command.

For example, a command accepting `--quantity 5` can convert the string `"5"` into an integer before invoking the method. If the user enters `--quantity many`, the conversion fails and the command should not receive an invalid numeric value.

Type conversion and validation address two different questions:

- **Type conversion:** Can the text value be represented as the data type required by the parameter?
- **Validation:** Does the converted value satisfy the application's rules? For example, quantity must be greater than 0 or product code must not be blank.

Validation can be performed via validation mechanisms configured in the application or within the handler logic itself. Successful conversion should not be treated as proof that the data is valid for the business domain. The number `-2` converts cleanly to an `int`, yet may violate a rule requiring quantity to be positive.

## 4. Eval — executing the command

Once the command has been identified and the required arguments have been bound, converted, and validated, Spring Shell invokes the corresponding Java method. That method typically delegates to a service to perform business logic, such as looking up data, creating a record, or computing a result.

A command should serve as the interaction entry point: accepting parameters, calling the business layer, and preparing output suitable for CLI users. Placing business logic in services enables logic to be reused and tested independently of how users enter commands.

Example of declaring a simple command using annotations:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class GreetingCommands {

    @ShellMethod(key = "greet", value = "Send a greeting")
    public String greet(
            @ShellOption(value = "--name", defaultValue = "friend") String name) {
        return "Hello, " + name + "!";
    }
}
```

`@ShellComponent` marks a bean containing Spring Shell commands. `@ShellMethod` registers the method with the key `greet`, while `@ShellOption` describes the `--name` option and its default value when omitted by the user. When the user runs the command, Spring Shell binds input to the `name` parameter and invokes the method.

In a real application, a command method can receive a service via Spring's dependency injection mechanism:

```java
@ShellComponent
public class ProductCommands {

    private final ProductService productService;

    public ProductCommands(ProductService productService) {
        this.productService = productService;
    }

    @ShellMethod(key = "product-find", value = "Find a product by code")
    public String find(@ShellOption("--code") String code) {
        Product product = productService.findByCode(code);
        return product == null
                ? "Product not found: " + code
                : product.toString();
    }
}
```

This example illustrates separating commands from business logic; `ProductService` and `Product` are application-defined types. How missing data is handled should align with the service contract in the actual project.

## 5. Print — processing and displaying results

After the command method finishes running, its return value is passed to the shell's result-handling mechanism to be displayed in the terminal. In the `greet` example, the method returns a string, so the user sees the greeting text itself. For commands returning other data types, the application may need appropriate formatting or result handlers so the information is readable.

Not every command needs to return data. A command may perform an action and report the outcome, or produce no displayed content. What matters is designing clear feedback: users need to know whether the operation completed, what data was returned, or why the operation could not be performed.

Example of an interactive session:

```text
app:> greet --name Lan
Hello, Lan!
app:> greet
Hello, friend!
app:>
```

In the first invocation, the value `Lan` is passed to the `name` parameter. In the second invocation, the user omits `--name`, so the default value `friend` is used. After the result is displayed, the shell returns to the prompt to accept a new command.

## 6. Loop — returning to wait for the next command

After the print step, the *Loop* phase returns the interactive session to a state waiting for input. Each new command line goes through the same pipeline. As a result, users can execute multiple operations within the same session and observe feedback after each operation.

The loop usually ends when the user invokes an exit command, the input stream ends, or the application is asked to stop. In terminal environments, the end-of-input signal may vary across operating systems and how the application is launched. Therefore, user documentation should clearly state the exit mechanisms supported by the application.

A REPL does not automatically preserve every local variable between command invocations. Each method call is a new execution. If the application needs to maintain state across commands—such as a current selection, an active filter, or a session context—that state must be explicitly managed in a bean or appropriate storage component. You should also consider bean lifecycles and the possibility of multiple operations accessing that state.

## Error handling in the loop

Errors can occur at multiple stages. Identifying the exact stage helps produce useful messages and decide whether the user can correct the command and retry.

| Stage | Example | Appropriate response |
|---|---|---|
| Parsing | Command name does not exist or invalid syntax | Indicate the command/syntax issue and suggest the correct invocation |
| Argument binding and conversion | `--quantity many` when the parameter requires an integer | Clearly name the option or value that could not be converted |
| Validation | Quantity is `0` when business logic requires a positive number | Explain the data rule that must be satisfied |
| Execution | Service cannot find a record or cannot reach the data system | Return an appropriate business or operational error message |
| Result handling | No suitable formatter for the returned data type | Adjust result representation or configure result handling |

In an interactive session configured to recover from errors, the shell can display a message and return to the prompt so the user can enter another command. However, do not assume every error is recoverable: fatal errors, initialization failures, or unhandled exceptions can cause the application to stop. You need to design and test the application's error-handling policy rather than relying on a general assumption.

Error messages should help the user fix their next action. Avoid simply printing long stack traces for routine input mistakes; at the same time, technical logs should retain enough detail for operators to investigate system errors. Sensitive information such as passwords, tokens, or personal data should not appear in output or logs.

## Interactive REPL and running scripts

A REPL is commonly associated with interactive mode: the application displays a prompt and waits for the user to enter one line at a time. Spring Shell can also be used in automated command execution or script-based input scenarios. In such cases, input data is supplied via a prepared stream and the user does not necessarily see a prompt after each command.

Both execution modes can share the same commands and business logic, though their operational requirements differ:

| Aspect | Interactive session | Script or non-interactive execution |
|---|---|---|
| Input source | User typing in the terminal | File, pipeline, or startup arguments depending on integration |
| Feedback | Displayed immediately for the user to read | Needs a stable format for downstream tools to process if any |
| On error | User can edit and re-enter the command | Must explicitly define whether to stop, continue, or log errors |
| Termination | User invokes exit command or closes input | Process finishes according to execution flow and exit code policy |

Do not rely on a user reading prompts or answering interactive questions when commands run automatically. A command used in scripts needs explicit arguments, predictable output, and clearly defined error/exit-code rules. This is the foundation for building a CLI that is both convenient for humans and integrable into automated workflows.

## How to verify a command across the REPL steps

When developing a new command, check the boundaries of the loop step by step:

1. **Input:** enter a valid command, a nonexistent command, and values containing spaces to verify how the shell reads the line.
2. **Parsing and parameter binding:** test named options, positional arguments if supported by the command, default values, and missing arguments.
3. **Conversion and validation:** test both valid and invalid types; also verify business rules such as quantity bounds.
4. **Execution:** verify the command calls the right service and passes the right data.
5. **Display:** check success output, empty results, and errors with understandable messages.
6. **Looping and termination:** run multiple commands sequentially to detect leaked state between invocations, then verify how the session exits.

You can unit-test service business logic independently, test command methods with mocked services, and run integration tests against the shell to verify command-line parsing and output rendering. Each type of test answers a different question: is the business logic correct, does the command coordinate properly, and does the entire path from terminal to output behave as expected?

Once you understand the read–eval–print loop, you can trace a command from the moment the user types it until feedback is received. This perspective also helps pinpoint where to add validation, help, auto-completion, error handling, or output formatting in a Spring Shell application.
