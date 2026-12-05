# Masking Sensitive Input Using Supported Component Capabilities

When a command needs to receive a password, API token, or another secret, asking the user to type the value directly on the command line can expose sensitive data. A value entered after the command name or an option can end up in shell history, script logs, process listings, or CI records. For interactive operations, Spring Shell 3.x provides **StringInput** to prompt for data directly in the terminal and mask the characters the user types.

This component allows setting a mask character via **setMaskCharacter()**. When masking is enabled, both the active input and the displayed result of the component use the replacement character, while the program still receives the raw value for processing. **ComponentFlow** also supports a similar configuration via **StringInputSpec.maskCharacter()**.

The key thing to remember is that character masking only protects what is shown on the terminal. The original value still exists in application memory and can leak if the command logs it, returns it as output, or uses a renderer that prints the raw value. This article explains how to use the component properly and how to keep secrets protected throughout downstream handling.

## 1. Why shouldn't secrets be passed as a normal option?

The following example passes a token directly on the command line:

~~~text
account connect --token=my-secret-token
~~~

This is convenient to type, but it can leave the value in:

- Terminal command history.
- Script or CI execution logs.
- Process argument lists depending on the OS and launch method.
- Command recording tools, telemetry, or support transcripts.
- Command histories shared in documentation or screenshots.

For commands that need to ask an operator for a secret, open a separate prompt after the command starts:

~~~text
account connect
API token: ***************
Account connected.
~~~

The user enters the token at the prompt. The terminal only displays mask characters, while the command uses the real value for authentication. Do not put tokens into command names, options, arguments, or documentation examples.

## 2. StringInput and the mask character

**StringInput** is a simple single-string input component. It takes the terminal, field name, and default value; it then runs the input loop and returns a **StringInputContext**.

To mask content, call:

~~~java
component.setMaskCharacter('*');
~~~

This method sets the mask character for both the input being typed and the result displayed by the component. For example, if the user types **s3cr3t**, the terminal displays asterisks instead of the real characters.

Important component APIs:

| API | Role |
|---|---|
| **StringInput** | Component that prompts the user to enter a string |
| **setMaskCharacter(Character)** | Chooses the character displayed in place of real characters |
| **run(StringInputContext)** | Runs the component and receives the result context |
| **getResultValue()** | Gets the original value for processing |
| **getMaskedInput()** | Gets the active input in masked form |
| **getMaskedResultValue()** | Gets the result in masked form |
| **hasMaskCharacter()** | Checks whether the component has a mask character configured |

These classes belong to the **org.springframework.shell.component** package in Spring Shell 3.x. **StringInputContext** is an interface nested inside **StringInput**.

## 3. Using StringInput to prompt for a token

In Spring Shell 3.x's command annotation model, you can extend **AbstractShellComponent** to access the shell-managed terminal, resource loader, and template executor.

The following example command prompts the user to enter an API token:

~~~java
import org.springframework.shell.component.StringInput;
import org.springframework.shell.component.StringInput.StringInputContext;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class AccountCommands extends AbstractShellComponent {

    private final AccountService accountService;

    public AccountCommands(AccountService accountService) {
        this.accountService = accountService;
    }

    @ShellMethod(
            key = "account connect",
            value = "Connect an account using an API token."
    )
    public String connect() {
        StringInput input = new StringInput(
                getTerminal(),
                "API token",
                null
        );
        input.setResourceLoader(getResourceLoader());
        input.setTemplateExecutor(getTemplateExecutor());
        input.setMaskCharacter('*');

        StringInputContext context =
                input.run(StringInputContext.empty());
        String token = context.getResultValue();

        if (token == null || token.isBlank()) {
            return "No API token entered.";
        }

        accountService.connect(token);
        return "Account connected.";
    }
}
~~~

The command creates the component with field name **API token**, attaches the shell's resource loader and template executor, and enables masking with an asterisk. After the user finishes, **getResultValue()** returns the original token for the service to authenticate.

The command result only reports that the operation succeeded. Do not concatenate the token into the return string and do not log the token. The component is responsible for displaying the prompt; the service only receives the data needed to perform the business logic.

If the application already has a command class extending **AbstractShellComponent**, you can reuse its helpers. Do not create a new terminal on every prompt because the component needs to use Spring Shell's current terminal.

## 4. Raw value and masked value in StringInputContext

**StringInputContext** provides both the original value and the masked value. The two serve different purposes:

| Method | Used For |
|---|---|
| **getResultValue()** | Passing the real value to a service or validation step |
| **getMaskedResultValue()** | Displaying the result without exposing content |
| **getInput()** | Reading the raw input while the component is running |
| **getMaskedInput()** | Displaying the masked input |
| **getMaskCharacter()** | Inspecting the currently configured mask character |

For example, when you need to confirm that the user entered a token without displaying the token itself:

~~~java
StringInputContext context = input.run(StringInputContext.empty());

String token = context.getResultValue();
String safePreview = context.getMaskedResultValue();

if (token == null || token.isBlank()) {
    return "Token must not be blank.";
}

accountService.connect(token);
return "Received details: " + safePreview;
~~~

In real commands, it is usually unnecessary to display the token again even in masked form. The example above merely illustrates the difference between the two accessors. If you need a confirmation message after authentication, use a neutral message such as **Account connected**.

Do not confuse **getMaskedResultValue()** with the value used for business logic. That value has already been replaced with mask characters and cannot be used for authentication.

## 5. Using masking in ComponentFlow

When a command needs to ask for several pieces of information in a workflow, **ComponentFlow** composes components into a flow. For sensitive strings, **StringInputSpec.maskCharacter()** sets the mask character directly in the builder configuration.

Example flow receiving a token:

~~~java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class AccountFlowCommands {

    private final ComponentFlow.Builder componentFlowBuilder;
    private final AccountService accountService;

    public AccountFlowCommands(
            ComponentFlow.Builder componentFlowBuilder,
            AccountService accountService) {
        this.componentFlowBuilder = componentFlowBuilder;
        this.accountService = accountService;
    }

    @ShellMethod(
            key = "account connect-wizard",
            value = "Connect an account through interactive steps."
    )
    public String connectWizard() {
        ComponentFlow flow = componentFlowBuilder.clone()
                .reset()
                .withStringInput("apiToken")
                    .name("API token")
                    .maskCharacter('*')
                    .and()
                .build();

        ComponentFlow.ComponentFlowResult result = flow.run();
        String token = result.getContext().get("apiToken", String.class);

        if (token == null || token.isBlank()) {
            return "No API token entered.";
        }

        accountService.connect(token);
        return "Account connected.";
    }
}
~~~

In the flow, **withStringInput("apiToken")** creates an input field with identifier **apiToken**. **name()** sets the display label; **maskCharacter('*')** enables masking; **and()** returns to the parent builder so more components can be added. Once the flow finishes, **getContext()** retrieves the shared context and **get("apiToken", String.class)** fetches the value stored under the ID.

By default, **StringInputSpec** automatically saves its result to **ComponentContext** under the component ID. If you change result storage with **storeResult(false)**, you cannot assume the value remains in the shared context; you must design how results are retrieved accordingly for that flow.

Use **ComponentFlow** when there are multiple steps such as choosing an environment, entering an account name, entering a token, and confirming. For a single secret prompt, **StringInput** is usually more concise.

## 6. Do not let a custom renderer expose values

Spring Shell allows replacing the default renderer with a function or template. This is useful when customizing the UI, but a renderer can defeat masking if it reads the wrong variables.

In **StringInputContext**, the accessor pairs have distinct meanings:

- **getInput()** and **getResultValue()** return raw data.
- **getMaskedInput()** and **getMaskedResultValue()** return masked data.

For sensitive fields, a custom renderer must only use the masked accessors. Do not render **getInput()**, **getResultValue()**, or template variables **input** and **resultValue** directly.

The following example illustrates safely choosing display content for a renderer:

~~~java
String visibleValue;

if (context.getResultValue() != null) {
    visibleValue = context.getMaskedResultValue();
}
else {
    visibleValue = context.getMaskedInput();
}
~~~

If a custom template is needed, use the **maskedInput** and **maskedResultValue** variables provided in StringInput's context. Do not put raw values into debug properties, messages, or component error text.

A custom renderer should also avoid displaying a default value if that default value contains sensitive information. Best practice is not to configure a secret as a default value in the first place.

## 7. Masking does not encrypt or wipe secrets from memory

The mask character only alters how the component draws data in the terminal. It does not encrypt the value and does not remove the original value from JVM memory.

After the component finishes:

- **getResultValue()** still returns the original string.
- The service receives the original string to authenticate or call APIs.
- Java Strings are immutable; the application cannot safely overwrite the contents of a String after use.
- A debugger, heap dump, or log that accidentally prints the value can still expose the secret.
- The number of mask characters typically reveals the approximate length of the entered data.

Therefore, keep the token's lifetime as short as possible. Do not store the token in a singleton command field, cache, unnecessary session state, or a long-lived flow object. Do not call **toString()** on the context and log it.

If security requirements strictly mandate actively zeroing out memory holding a secret, **StringInput** does not provide that guarantee because the result is a **String**. In that case, use a specialized input mechanism returning mutable memory that can be managed and wiped as required by the system.

## 8. Never include secrets in output, logs, or error messages

The following examples leak secrets even though the component masked input during entry:

~~~java
// Do not return secret to the screen
return "Entered token: " + context.getResultValue();

// Do not write secret to logs
logger.info("Connecting with token {}", context.getResultValue());

// Do not include secret in error messages
throw new IllegalStateException(
        "Invalid token: " + context.getResultValue()
);
~~~

Return messages without including the value:

~~~java
try {
    accountService.connect(context.getResultValue());
    return "Account connected.";
}
catch (InvalidCredentialException ex) {
    logger.warn("Account authentication failed.");
    return "Unable to authenticate. Please check the token and try again.";
}
~~~

If you need to correlate logs with an operation, use a request ID or non-sensitive account ID. Do not use the token, part of the token, or a self-made hash of the token as a correlation key without an appropriate security policy.

## 9. Only use interactive components when an interactive terminal is available

**StringInput** and **ComponentFlow** are components that prompt a user in a terminal. They require an interactive input session to read keystrokes. Do not call them in batch jobs or scripts where no user is present to answer.

| Environment | Appropriate Handling |
|---|---|
| Operator running REPL in a terminal | Use StringInput or ComponentFlow with masking |
| Command invoked from CI without a TTY | Obtain secret from CI secret store or environment credential provider |
| Automated script | Pass a secure secret reference or inject credentials from the environment; do not open a blocking prompt |
| Automated tests | Use a terminal test client or test component context; do not write real secrets to test logs |

Do not commit secrets in script files stored in the repository. Do not pass tokens in command arguments merely to skip prompts if doing so exposes the token in process lists or command history.

If a command only makes sense interactively, declare the appropriate interactive mode in the command model. If the command also needs to support automation, separate the interactive flow from the automated flow and clearly define the credential source for each mode.

## 10. Testing masking behavior

Tests should verify both aspects: the component supplies the original value for business logic, and the rendered display does not contain the original value.

You can test the context accessors:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.shell.component.StringInput.StringInputContext;

class StringInputMaskTests {

    @Test
    void keepsRawResultForLogicAndMaskedResultForDisplay() {
        StringInputContext context =
                StringInputContext.of(null, '*');
        context.setResultValue("s3cr3t");

        assertThat(context.getResultValue()).isEqualTo("s3cr3t");
        assertThat(context.getMaskedResultValue()).isEqualTo("******");
        assertThat(context.getMaskedResultValue()).doesNotContain("s3cr3t");
    }
}
~~~

This is a unit test for context behavior and does not replace testing the component running inside a terminal. Add integration tests to verify:

1. The component actually calls **setMaskCharacter()** with the expected character.
2. While the user types, the screen does not display the original token.
3. After completion, the component's result display remains masked.
4. The command passes the original value to the service without returning that value in output.
5. Logs and exception messages contain no secret.
6. When the component is cancelled or input is empty, the command handles the state properly.
7. In non-interactive runs, the command does not hang waiting for a prompt.
8. Custom renderers only use **getMaskedInput()** and **getMaskedResultValue()**.

Spring Shell 3.3 includes **ShellTestClient** and **ShellTest** for testing shell sessions. You can run an interactive session in a test, send simulated input strings, and inspect the screen after the component finishes. Use dummy secrets like **test-token-123**; never use real credentials in test fixtures or logs.

## 11. Common mistakes

| Symptom | Cause | How to Fix |
|---|---|---|
| User still sees token while typing | Did not call **setMaskCharacter()** or **maskCharacter()** | Enable masking on the right StringInput |
| Token exposed after pressing Enter | Renderer displays raw value | Use **getMaskedResultValue()** |
| Token exposed in custom prompt | Renderer reads **getInput()** | Use **getMaskedInput()** |
| Command prints token back to terminal | Concatenated **getResultValue()** into return string | Return only neutral messages |
| Logs contain token | Logged context or raw value | Scrub log data and log only correlation IDs |
| Cannot retrieve value in flow | Wrong ID or **storeResult** disabled | Use the exact ID and check result storage settings |
| Component hangs forever in CI | Command opens prompt in a non-TTY environment | Use credential sources designed for automation |
| Secret already populated before user types | Set a secret as the default value | Never use default values for sensitive fields |
| Assuming masking wipes secret from JVM | Confusing display protection with memory encryption | Keep scope short and apply proper secret management |

## 12. Checklist for using StringInput with sensitive data

- [ ] Use **StringInput** or **ComponentFlow** instead of an option directly holding a secret.
- [ ] Set **setMaskCharacter()** or **maskCharacter()** before running the component.
- [ ] Do not set a secret as the default value.
- [ ] Use **getResultValue()** only to pass data to the necessary service.
- [ ] Use **getMaskedInput()** and **getMaskedResultValue()** when displaying output.
- [ ] Never use raw **getInput()** or **getResultValue()** in custom renderers.
- [ ] Never write secrets into logs, exceptions, output, metrics, or audit events.
- [ ] Do not hold the context or secret in long-lived fields.
- [ ] Handle cancelled input, empty strings, and non-interactive terminals separately.
- [ ] Use dummy secrets in tests and assert the screen never contains the raw value.
- [ ] Remember that masking does not encrypt data or guarantee memory erasure.

Spring Shell's masking capability helps operators enter sensitive data without displaying its contents in the terminal. Protection is only complete when the command continues safeguarding the original value across renderers, logs, outputs, exceptions, and the processing lifecycle.

## References

- [Spring Shell 3.3.4 — String Input](https://docs.spring.io/spring-shell/reference/3.3/components/ui/stringinput.html) — string input component and sensitive data masking options.
- [Spring Shell 3.3.4 — Component Render](https://docs.spring.io/spring-shell/reference/3.3/components/ui/render.html) — custom renderers and component contexts.
- [Spring Shell 3.3.4 — Flow](https://docs.spring.io/spring-shell/reference/3.3/components/flow/index.html) — combining multiple components into a flow.
- [Spring Shell 3.3.0 API — StringInput](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/StringInput.html) — constructors, run, and setMaskCharacter.
- [Spring Shell 3.3.0 API — StringInputContext](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/StringInput.StringInputContext.html) — raw value, masked input, and masked result.
- [Spring Shell 3.3.0 API — StringInputSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/StringInputSpec.html) — maskCharacter in the ComponentFlow builder.
- [Spring Shell 3.3.0 API — ComponentFlow.ComponentFlowResult](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html) — flow result context.
- [Spring Shell 3.3.0 API — ComponentContext](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/context/ComponentContext.html) — retrieving values by ID and data type.
- [Spring Shell 3.3.0 API — ShellTestClient](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.html) — testing interactive and non-interactive shell sessions.
