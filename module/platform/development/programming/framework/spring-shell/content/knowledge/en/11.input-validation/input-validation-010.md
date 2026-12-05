# Actionable Error Messages Without Exposing Sensitive Information

Error messages in a command-line application should help users understand what happened and how to proceed. When entering a bad date, users need to know the accepted format; when missing a required option, they need to know the option name; when an operation fails due to a business rule, they need to know which condition was not met. A helpful message provides only the information needed to fix the problem.

Error messages are also part of the security boundary. User input can contain passwords, tokens, access codes, personal data, internal paths, or business data. Printing raw input, full exception contents, or stack traces to the terminal can expose data to bystanders, centralized logs, terminal history, or CI systems.

Spring Shell integrates Jakarta Bean Validation to check command parameters before invoking the handler method. The framework can display the offending option alongside the constraint message; the application can customize messages using the `message` attribute and message bundles. For business errors occurring during execution, Spring Shell 4.x provides `ExitStatusExceptionMapper` to map exceptions to appropriate command statuses and messages.

## What Should a Good Error Message Say?

A message should provide three pieces of information:

1. **Location:** which field, option, or operation has an issue.
2. **Fixable cause:** which condition the value violated, expressed in user-facing language.
3. **How to fix:** accepted format, value range, or next action.

Examples:

| Unhelpful Message | More Actionable Message |
| --- | --- |
| `Invalid input` | `--date: use yyyy-MM-dd format, e.g. 2026-11-26.` |
| `Error: size` | `--name: enter a name between 2 and 80 characters long.` |
| `Missing argument` | `Missing --customer-code. Pass the customer code, e.g. --customer-code CUS-123456.` |
| `Operation failed` | `Cannot cancel order in its current state. Check the order status and try again.` |
| `Authentication exception` | `Unable to authenticate with the provided credentials. Please verify your login information.` |

Messages should be specific enough without going too far. There is no need to explain Java class structures, database table names, or internal algorithms. For errors with multiple possible causes, tell the user what they can check next rather than guessing an unconfirmed root cause.

## Distinguishing Input Errors from Execution Errors

Not every error should be displayed the same way. Identifying which stage produced the error helps select the right message.

| Error Type | Example | Information to Display |
| --- | --- | --- |
| Missing or bad syntax | Missing `--customer-code`, misspelled option name | Correct option name or syntax; suggest `help` when appropriate |
| Type conversion | `--limit many` when an integer is expected | Option name, expected data type, and valid example |
| Bean Validation | Blank name, note too long, password too short | Option name and constraint phrased in plain language |
| Business rule | Cannot cancel a shipped order | Unmet business condition and next step |
| Authentication or authorization | Invalid credentials, user not allowed to perform action | Safe response without revealing account data or internal permissions |
| Infrastructure or unexpected failure | Cannot connect to database, programming bug | Generic message and reference ID if available; technical details stay in secured logs |

For example, the string `abc` failing to convert to an integer is a conversion error. The number `-5` converts cleanly yet violates a positive-number constraint. The number `5` may be valid input while the operation still fails because inventory only has two units left. Do not display all three cases with one generic `Invalid value` message.

## Customizing Bean Validation Messages

Spring Shell checks constraints on command parameters before the command method executes. In Spring Shell 4.x, default validation errors display the option name and constraint message while returning the `USAGE_ERROR` status.

Example:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(name = "customer register", description = "Register a customer")
    public String register(
            @Option(longName = "name", required = true)
            @NotBlank(message = "Please enter customer name.")
            @Size(min = 2, max = 80,
                    message = "Customer name must be between {min} and {max} characters long.")
            String name) {

        customerService.register(name);
        return "Customer registered.";
    }
}
```

When the name is invalid, the user receives feedback tied to `--name` with the defined message. `register(...)` is not called until the parameter passes validation.

The `message` attribute works well for short, one-off messages. When multiple commands share the same rule or the application supports multiple languages, move messages into a message bundle to avoid duplicating text in source code.

### Using Message Keys

Instead of hardcoding text directly in annotations, use message keys:

```java
@NotBlank(message = "{customer.name.required}")
@Size(min = 2, max = 80, message = "{customer.name.size}")
String name
```

In Spring Boot, the application's `MessageSource` is used when resolving keys in constraint messages. Example `messages.properties` file:

```properties
customer.name.required=Please enter customer name.
customer.name.size=Customer name must be between {min} and {max} characters long.
customer.code.required=Please enter customer code.
customer.code.format=Customer code must match the format CUS-123456.
```

If the application supports multiple languages, provide files such as `messages_vi.properties` and `messages_en.properties`. Spring Boot selects the message bundle according to the configured locale. Constraint placeholders such as `{min}` and `{max}` are interpolated by Bean Validation from annotation attributes.

Message keys should describe the field and condition—such as `customer.name.size`—rather than using an overly generic key like `invalid.input`. Clear keys let the team refine wording or localize content without editing command logic.

## Presenting Errors Without Echoing Input Values

Do not include user-entered values in error messages unless there is a clear reason and the value is known to be safe. For sensitive data, never print the raw value back.

Data types to avoid echoing include:

- Passwords, PINs, one-time verification codes, access tokens, refresh tokens, and API keys.
- Card numbers, payment details, personal identification numbers, or sensitive customer data.
- File contents that may contain secrets, connection strings, authorization headers, or payloads.
- Absolute paths, hostnames, schema/table names, or internal infrastructure details when unnecessary.
- Queries, SQL statements, HTTP headers, or configuration details that reveal system internals.

For example, this message is unsafe:

```text
Password 'P@ssw0rd-123' does not meet the minimum length.
```

A safer message:

```text
--password: password must be between 12 and 64 characters long.
```

The second message states the condition to fix without displaying the password value. Similarly, for an invalid verification code, simply report `Verification code is invalid or expired.` instead of printing back the code the user entered.

### Note Differences Across Spring Shell Versions

Check the actual output of the version you deploy. Spring Shell 4.0.4 documentation shows validation errors displaying only the option and constraint message, without printing the password value. Spring Shell 3.4.1 documentation includes an example that also displays the rejected value in parentheses. Applications upgrading from 3.x must re-verify display behavior and never assume every version automatically masks values.

Even when the current version does not echo values, keep custom messages safe. Never build custom validator or exception messages by concatenating raw input values directly into error strings.

Beyond error output, passing secrets as command-line arguments can leave traces in terminal history or process argument lists depending on the environment. For passwords and tokens, use masked interactive prompts, secret stores, or appropriate credential providers rather than asking users to type secrets directly on the command line.

## Example: Safe Password Change Command

The example below checks length without returning the password to the terminal:

```java
import jakarta.validation.constraints.Size;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class AccountCommands {

    private final AccountService accountService;

    public AccountCommands(AccountService accountService) {
        this.accountService = accountService;
    }

    @Command(name = "account change-password", description = "Change password")
    public String changePassword(
            @Option(longName = "password", required = true)
            @Size(min = 12, max = 64,
                    message = "Password must be between {min} and {max} characters long.")
            String password) {

        accountService.changePassword(password);
        return "Password updated.";
    }
}
```

Never return `password`, log it, or include it in error messages. In production applications, consider accepting secrets through a masked input prompt. The example above focuses on keeping validation messages free of sensitive values.

## Business Error Messages and `ExitStatusExceptionMapper`

Validation rejects data before the command method runs. Business errors usually occur when the command calls an application service, such as an account not existing or an operation being denied. Spring Shell 4.x provides `ExitStatusExceptionMapper` to map exceptions into an `ExitStatus`, containing a command status code and a displayable description.

Example creating a mapper:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
public class CommandErrorConfiguration {

    @Bean
    ExitStatusExceptionMapper accountErrorMapper() {
        return exception -> {
            if (exception instanceof AccountNotFoundException) {
                return new ExitStatus(4, "Account not found.");
            }
            if (exception instanceof DuplicateAccountException) {
                return new ExitStatus(3, "Account already exists.");
            }
            return new ExitStatus(1,
                    "Unable to complete operation. Please try again or contact support.");
        };
    }
}
```

Attach the mapper to a command by bean name:

```java
@Command(
        name = "account create",
        description = "Create an account",
        exitStatusExceptionMapper = "accountErrorMapper")
public String create(@Option(longName = "email", required = true) String email) {
    accountService.create(email);
    return "Account created.";
}
```

The mapper displays only curated information. Never pass `exception.getMessage()` blindly to users, because exceptions can contain SQL, internal paths, raw input values, or infrastructure details. Categorize known exceptions and map them to stable messages.

For unexpected exceptions, a generic message tells the user the operation failed without exposing implementation details. Diagnostic details belong in secured logs with a correlation ID for operations teams to inspect.

`ExitStatusExceptionMapper` handles exceptions thrown during command execution. Parameter validation errors may be handled by Spring Shell's validation result handler before the method runs; do not assume this mapper replaces all parser or validation error messages.

In Spring Shell 3.x, exception mapping uses the legacy `CommandExceptionResolver` and `CommandHandlingResult` APIs. Do not copy 4.x `ExitStatusExceptionMapper` examples into a 3.x project; use the API matching your version or migrate according to the official guide.

Note that `ExitStatus` describes command status. It differs from the JVM process exit code. Configuring a mapper does not automatically determine the final process exit code across every execution mode; if the CLI is invoked from scripts, test both command status and process exit code according to your runner and application configuration.

## Separating User-Facing Messages from Technical Logs

The terminal and logs serve two different audiences:

| Channel | Goal | Appropriate Content |
| --- | --- | --- |
| Terminal | Help users fix errors or decide next steps | Option names, valid conditions, remediation steps, reference ID |
| Application log | Help developers/ops investigate | Exception type, error code, correlation ID, controlled stack trace |
| Script / CI | Inform calling process of outcome | Stable exit code and short, machine-friendly message |

Do not write the exact same detailed string to every channel. Terminal output does not need stack traces. Logs must not store passwords, tokens, or full command lines if they could contain secrets.

Safer log example:

```java
log.warn("Account command rejected: code={}, referenceId={}",
        "ACCOUNT_NOT_FOUND", referenceId);
```

For unexpected failures, a stack trace may be needed for diagnosis. Before logging a full exception, ensure the exception message and attached data contain no secrets or personal data. If that cannot be guaranteed, log the error type, error code, and reference ID, keeping sensitive diagnostics in an access-controlled diagnostic store.

Avoid these patterns:

```java
// Unsafe: may log exposed tokens or user data.
log.error("Command failed with input " + token, exception);

// Unsafe: exception message may contain SQL or sensitive data.
return "Error: " + exception.getMessage();
```

## Avoiding Information Disclosure Through Message Differences

In sensitive authentication or lookup flows, differing error messages can reveal whether an account or resource exists.

For instance, a login flow should not respond with:

```text
This email was not found in the system.
```

for a non-existent account and:

```text
Incorrect password for this account.
```

for an existing account. Those two messages help an enumerator identify valid email addresses. Use one uniform response:

```text
Unable to sign in with the provided credentials.
```

Similarly, when a user lacks permission to access a resource, consider a generic message if confirming the resource's existence is itself sensitive. Choose messaging based on the application's threat model and operational requirements.

## Testing Error Messages and Security

Do not merely assert that a command returns an error. Inspect output content to ensure messages are actionable and contain no sensitive data.

| Case | What to Verify |
| --- | --- |
| Missing required option | Names the option and proper invocation syntax |
| Invalid format | States expected format and a valid example |
| `@Size` violation | States min/max bounds without echoing raw value |
| Password fails constraint | No password appears in output, logs, or success messages |
| Invalid token | Neither full nor partial token is printed to terminal |
| Non-existent account | Message does not disclose info beyond allowed policy |
| Known business exception | Mapper returns a stable message and appropriate status code |
| Unexpected exception | Terminal does not show stack traces, SQL, or internal paths |
| Script execution | Exit code verified alongside error message |
| Spring Shell version upgrade | Re-verify default validation output and value-echoing behavior |

A security test should supply an easily searchable canary string in input—such as `SECRET-DO-NOT-PRINT`—then assert that the string never appears in captured output or logs. Never use real production passwords or tokens in tests.

## Common Mistakes

| Practice | Risk | How to Adjust |
| --- | --- | --- |
| Concatenating input values into validation messages | May leak passwords, tokens, or PII | Reference only option names and constraints |
| Displaying `exception.getMessage()` for all errors | Exceptions can contain SQL, paths, or internal details | Map known exceptions to safe messages |
| Printing stack traces to the terminal | Users see unnecessary implementation details | Send diagnostics to secured logs |
| Using one `Invalid input` message for all errors | Users do not know how to fix input | State the field, condition, and how to correct it |
| Using generic message keys for all fields | Hard to understand and translate accurately | Scope keys by field and constraint |
| Assuming Spring Shell always masks input values | Behavior can vary across versions | Test actual output on the deployed version |
| Logging full raw commands for troubleshooting | Commands may contain secrets in options | Scrub or omit sensitive options before logging |
| Returning distinct messages for existing vs. missing accounts | Aids account enumeration | Use generic responses in sensitive flows |
| Checking only terminal output | Secrets can still be written to logs or shell history | Test all channels that persist data |

## Error Message Design Workflow

1. Categorize the error: syntax, conversion, validation, business rule, auth, or infrastructure.
2. Identify the minimum information the user needs to fix the mistake.
3. Write a concise message tied to the option or action stating the valid condition.
4. Verify the message does not echo passwords, tokens, PII, or internal data.
5. Use `message` or message bundles for Bean Validation; use `ExitStatusExceptionMapper` for known execution exceptions.
6. Route diagnostic details to controlled logs linked by a reference ID.
7. Test output, logs, command status, and process exit codes on the exact Spring Shell version.

Well-crafted error messages help users resolve problems on their own without needing implementation details. Separating terminal-facing guidance from internal diagnostics keeps a Spring Shell application both easy to operate and less likely to leak sensitive information through output, exceptions, and logs.

## References

- [Option Validation – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Option Validation – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/options/validation.html)
- [Exception Handling – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Validation – Spring Boot 4.2](https://docs.spring.io/spring-boot/reference/io/validation.html)
- [Java Bean Validation – Spring Framework 7](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [ExitStatus – Spring Shell 4.0.3 API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html)
- [ExitStatusExceptionMapper – Spring Shell 4.0.3 API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/exit/ExitStatusExceptionMapper.html)
