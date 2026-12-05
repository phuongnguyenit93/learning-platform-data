# Prompt and Context Information to Display

## 1. Prompts Help Users Know Where They Are Operating

The prompt is the text that appears before the command input position. It signals to the user that the shell is waiting for a command and can display important session context information.

The default Spring Shell prompt looks like:

~~~text
shell:>
~~~

For an administration application, the prompt can be more useful if it indicates the current environment and connection status:

~~~text
[development | connected] admin:>
~~~

Or when switching to the production environment:

~~~text
[production | connected] admin:>
~~~

Operators immediately see the selected environment before running a command that affects data. A prompt should be short, stable, and display only the information that helps prevent accidental operations.

## 2. What Information Should Be Displayed?

Choose the information based on the tasks the CLI supports. An administration prompt usually only needs a few components:

| Information | Example | When Is It Useful? |
|---|---|---|
| Application name or role | `admin` | When a terminal can open multiple CLI tools. |
| Selected environment | `development`, `staging`, `production` | When commands can affect multiple environments. |
| Workspace or project | `billing`, `catalog` | When the user works across multiple projects. |
| Connection status | `connected`, `offline` | When commands depend on a connected session. |
| Short user or tenant name | `operator`, `team-a` | When distinguishing operational context and this information is allowed to be shown. |

There is no need to put everything into the prompt. If a piece of information is long, changes constantly, or is only useful in certain situations, display it via a `status`, `context`, or `whoami` command.

Example of a short prompt:

~~~text
[prod | billing | connected] admin:>
~~~

Detailed information can be viewed with a command:

~~~text
admin:>context show
User: operator
Environment: production
Workspace: billing
Connection: connected
Last checked: 2026-11-26T14:20:00Z
~~~

The prompt and context-viewing commands complement each other: the prompt displays critical signals right where commands are entered; status commands provide details when the user needs to inspect them.

## 3. Customizing the Prompt with PromptProvider in Spring Shell 4.x

When using a JLine-based shell, Spring Shell allows customizing the prompt by implementing `PromptProvider` in the `org.springframework.shell.jline` package.

This interface has the method:

~~~java
org.jline.utils.AttributedString getPrompt();
~~~

`getPrompt()` is called on each REPL cycle to determine the prompt to display. Therefore, the prompt can change according to the session state after each command.

Simple example:

~~~java
import org.jline.utils.AttributedString;
import org.jline.utils.AttributedStyle;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.jline.PromptProvider;

@Configuration
public class ShellPromptConfiguration {

    @Bean
    PromptProvider promptProvider() {
        return () -> new AttributedString(
                "admin:>",
                AttributedStyle.DEFAULT.foreground(AttributedStyle.YELLOW));
    }
}
~~~

The `PromptProvider` bean replaces the default prompt provided by JLine auto-configuration. Spring Shell 4.x only creates the default prompt provider when the application context does not already have another `PromptProvider` bean.

`AttributedString` is a JLine type that lets you attach styles such as text color. You should use this API instead of manually concatenating ANSI codes into the prompt string; JLine manages rendering attributes on the terminal.

## 4. Creating a Dynamic Prompt from Session Context

In real-world applications, the prompt often retrieves information from a service holding the current context. For example, the service below stores the environment, workspace, and connection status using an immutable snapshot:

~~~java
package com.example.cli;

import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Component;

@Component
public class ShellSessionContext {

    private final AtomicReference<Snapshot> current =
            new AtomicReference<>(new Snapshot("development", "default", false));

    public Snapshot snapshot() {
        return current.get();
    }

    public void selectEnvironment(String environment) {
        current.updateAndGet(old ->
                new Snapshot(environment, old.workspace(), old.connected()));
    }

    public void selectWorkspace(String workspace) {
        current.updateAndGet(old ->
                new Snapshot(old.environment(), workspace, old.connected()));
    }

    public void setConnected(boolean connected) {
        current.updateAndGet(old ->
                new Snapshot(old.environment(), old.workspace(), connected));
    }

    public record Snapshot(
            String environment,
            String workspace,
            boolean connected) {
    }
}
~~~

`AtomicReference` makes replacing the snapshot thread-safe when the state is updated from multiple threads. On each change, the service creates a new snapshot instead of mutating individual fields on an object being read by the prompt.

Create a `PromptProvider` using that snapshot:

The example below is an expanded version replacing the simple `promptProvider()` bean from the previous section; an application should only register one `PromptProvider` bean.

~~~java
package com.example.cli;

import org.jline.utils.AttributedString;
import org.jline.utils.AttributedStyle;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.jline.PromptProvider;

@Configuration
public class ShellPromptConfiguration {

    @Bean
    PromptProvider promptProvider(ShellSessionContext sessionContext) {
        return () -> {
            ShellSessionContext.Snapshot state = sessionContext.snapshot();

            String connection = state.connected() ? "connected" : "offline";
            String prompt = "[" + state.environment()
                    + " | " + state.workspace()
                    + " | " + connection + "] admin:> ";

            AttributedStyle style = state.connected()
                    ? AttributedStyle.DEFAULT.foreground(AttributedStyle.GREEN)
                    : AttributedStyle.DEFAULT.foreground(AttributedStyle.YELLOW);

            return new AttributedString(prompt, style);
        };
    }
}
~~~

When the initial state is disconnected, the prompt might look like:

~~~text
[development | default | offline] admin:>
~~~

After a connection command succeeds and calls `sessionContext.setConnected(true)`, the prompt in the next REPL cycle will be:

~~~text
[development | default | connected] admin:>
~~~

In the example, yellow indicates the disconnected state and green indicates connected. Color is only a supplementary signal; the text `connected` or `offline` must still be clear enough when the terminal does not display colors.

## 5. Updating Context When the User Switches Environments

A dynamic prompt is only useful if commands properly update the shared state. Example of a command to switch environments:

~~~java
package com.example.cli;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class EnvironmentCommands {

    private final ShellSessionContext sessionContext;
    private final EnvironmentService environmentService;

    public EnvironmentCommands(
            ShellSessionContext sessionContext,
            EnvironmentService environmentService) {
        this.sessionContext = sessionContext;
        this.environmentService = environmentService;
    }

    @Command(name = "environment use", description = "Select working environment")
    public String use(
            @Option(longName = "name", required = true) String name) {

        environmentService.validateAndSelect(name);
        sessionContext.selectEnvironment(name);
        return "Switched to environment " + name;
    }
}
~~~

`EnvironmentService` is the business service in the example application. Update `ShellSessionContext` only after selecting the environment succeeds. If the command rejects the environment, the prompt must continue displaying the previously active environment.

Example session:

~~~text
[development | default | connected] admin:>environment use --name=staging
Switched to environment staging
[staging | default | connected] admin:>
~~~

This helps users confirm the new context immediately after the command finishes.

## 6. PromptProvider Only Applies to the JLine-Based Shell

`PromptProvider` belongs to the `org.springframework.shell.jline` package and returns JLine's `AttributedString` type. It is used by `JLineInputProvider` in the JLine-based interactive shell.

Therefore:

- When the application has JLine integration and runs in interactive mode, the custom `PromptProvider` bean determines the prompt.
- When the application uses `SystemShellRunner` based on `java.io.Console` without JLine, `PromptProvider` does not control that runner's prompt.
- In non-interactive mode, the runner receives a command or script and terminates, with no REPL cycle to display a prompt.

If you want to use `PromptProvider`, make sure the `spring-shell-jline` module is on the classpath. If the project's starter already includes this module, do not add a duplicate dependency. When you need a minimal interactive shell without JLine, accept `SystemShellRunner`'s default prompt or organize an input layer suited to your application's architecture.

## 7. Distinguishing the Prompt from Output and Status Information

The prompt is only the prefix before the command input line. It should not be used to display full logs, long progress updates, or business messages.

| Component | Should Be Used For | Example |
|---|---|---|
| Prompt | Short context needed before every command | `[staging | connected] admin:>` |
| Command output | Result of the command just executed | `Configuration updated` |
| Status command | Detailed information that can change | `context show`, `system status` |
| Log | Technical diagnostics and event history | Connection errors, response times, stack traces |

If a command needs to display multiple lines, use `CommandContext.outputWriter()` to write output managed by the shell. If status information is too long, put it in a dedicated command so users can request it on demand.

## 8. Design Principles for User-Friendly Prompts

**Keep the prompt short.** A single line of a few dozen characters is usually easier to read than a long prompt containing many attributes. Put less frequently used information into the `context show` command.

**Place the environment in a prominent position.** If commands can modify production data, display the environment name right at the start of the prompt. You can use a warning color for production, but always keep the word `production` so it does not rely on color perception.

**Use meaningful status labels.** `connected`, `offline`, `read-only`, or `expired` are easier to understand than an unexplained symbol.

**Update after the operation succeeds.** Commands that switch environments or connections must update the context service after confirming the operation has completed.

**Do not make network calls in getPrompt().** `getPrompt()` is called on every REPL cycle. Read an in-memory snapshot or fast cache; do not query remote servers or slow databases every time the prompt appears.

**Do not treat the prompt as a source of authorization.** Displayed state can become stale immediately after it is rendered. Services must still re-verify permissions, environment, and connection status before performing critical operations.

**Do not display secrets.** Do not put passwords, access tokens, refresh tokens, private keys, connection strings, or sensitive personal data into the prompt. Prompts can appear in terminal screenshots, session recordings, or support logs.

## 9. TerminalCustomizer Has a Different Role from PromptProvider

Spring Shell 4.x also provides `TerminalCustomizer` in the `org.springframework.shell.core.autoconfigure` package. This is a callback that allows customizing JLine's `TerminalBuilder` before the terminal is created.

Distinguishing the two extension points:

- `PromptProvider` determines the content and style of the prompt on each REPL cycle.
- `TerminalCustomizer` customizes terminal creation configuration, such as terminal builder properties.

Do not use `TerminalCustomizer` just to change the prompt text. For customizing the prompt, `PromptProvider` is the right API for the job.

## 10. Testing the Prompt and Context State

You should test the provider as a standalone component as well as test the experience in an interactive terminal.

Cases to verify:

1. The initial prompt displays the correct default environment and workspace.
2. When the connection status changes from `offline` to `connected`, the prompt in the next cycle reflects the new status.
3. When the user switches environments successfully, the prompt displays the new environment.
4. When the environment switch command fails, the prompt keeps the old environment.
5. The prompt does not call network services or slow data queries each time `getPrompt()` runs.
6. The prompt remains meaningful when terminal colors are not supported.
7. There are no tokens, passwords, or sensitive data in the prompt content.
8. Test JLine interactive mode, SystemShellRunner, and non-interactive mode separately to confirm the exact scope of application.

Unit test example for prompt content:

~~~java
package com.example.cli;

import org.jline.utils.AttributedString;
import org.springframework.shell.jline.PromptProvider;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void promptShouldShowCurrentEnvironmentAndConnection() {
    ShellSessionContext context = new ShellSessionContext();
    context.selectEnvironment("staging");
    context.setConnected(true);

    PromptProvider provider = () -> {
        ShellSessionContext.Snapshot state = context.snapshot();
        return new AttributedString("[" + state.environment()
                + " | " + (state.connected() ? "connected" : "offline")
                + "] admin:>");
    };

    assertThat(provider.getPrompt().toString())
            .contains("staging", "connected");
}
~~~

This test illustrates the principle of checking content independently of color codes. In a real project, you should move the prompt-building logic into a separate class so it can be unit tested directly and use the exact `PromptProvider` bean registered by the application.

## 11. Workflow for Implementing a Context-Aware Prompt

1. Identify which information helps users avoid accidental operations.
2. Choose a prompt format that is short, readable, and understandable without color.
3. Create a service that holds a snapshot of the shell session context.
4. Register a `PromptProvider` bean if the application uses a JLine-based shell.
5. Update the snapshot after commands that switch environments, workspaces, or connection status succeed.
6. Keep `getPrompt()` fast, read-only, and free of side effects.
7. Display details via a status command instead of lengthening the prompt.
8. Test state transitions and runner scope.

## Conclusion

A good prompt lets users quickly know which environment, workspace, and status the application is in. In Spring Shell 4.x running with JLine, you can register a `PromptProvider` to return an `AttributedString` on each REPL cycle, combined with a service storing a context snapshot so the prompt updates across the session. Keep the prompt short, update it after successful operations, avoid slow system calls in `getPrompt()`, and never display secret data. For long information or detailed inspection, provide a dedicated status command.

## References

- [Spring Shell 4.x – Custom Prompt](https://docs.spring.io/spring-shell/reference/customization/custom-prompt.html)
- [Spring Shell 4.0.4 API – PromptProvider](https://docs.spring.io/spring-shell/docs/current/api/org/springframework/shell/jline/PromptProvider.html)
- [Spring Shell API – JLineShellAutoConfiguration](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/JLineShellAutoConfiguration.html)
- [Spring Shell API – TerminalCustomizer](https://docs.spring.io/spring-shell/reference/4.0-SNAPSHOT/api/org/springframework/shell/core/autoconfigure/TerminalCustomizer.html)
- [Spring Shell 4.x – Execution](https://docs.spring.io/spring-shell/reference/execution.html)
