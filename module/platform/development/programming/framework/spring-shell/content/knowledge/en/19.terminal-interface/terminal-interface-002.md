# Customizing the Prompt with Version-Specific Extension Points

The prompt is what appears before the position where the user enters a command, such as `shell:>`. A well-chosen prompt can show the application name, the currently connected environment, or the current working state. Spring Shell provides the `PromptProvider` extension point so applications can determine the content and display style of the prompt.

In Spring Shell 3.4.x and 4.x, the primary extension point remains the `PromptProvider` interface in the `org.springframework.shell.jline` package. The interface has the `getPrompt()` method, which returns a JLine `AttributedString` and is called on every REPL cycle. The differences between the two branches mainly lie in how auto-configuration is organized and the packages of several related extension points, such as `TerminalCustomizer`.

## Where Is the Prompt Created in the Shell Loop?

When using a JLine-based shell with Spring Boot, Spring Shell asks `PromptProvider` to create the prompt before each time it waits for the user to enter a command. Therefore, the prompt can be dynamically computed from the current state of the application.

```mermaid
flowchart TD
    A[Shell completes a command] --> B[REPL prepares to read the next line]
    B --> C[PromptProvider.getPrompt()]
    C --> D[Returns JLine AttributedString]
    D --> E[JLine displays the prompt]
    E --> F[User enters a command]
    F --> G[Shell parses and executes]
    G --> A
```

`PromptProvider` only determines the prompt in the interactive REPL. It does not change command syntax, add options, verify permissions, or replace command output content. When the application runs a single command or script in non-interactive mode, there is no command-waiting cycle, so the prompt is typically not displayed.

## `PromptProvider` in Spring Shell 3.4.x

In the 3.4.x branch, the interface is located at:

```java
org.springframework.shell.jline.PromptProvider
```

Method to implement:

```java
AttributedString getPrompt();
```

`AttributedString` and `AttributedStyle` come from JLine. `AttributedString` contains text along with styling information such as foreground color or font style. The following example replaces the default prompt with a green `inventory:>`:

```java
import org.jline.utils.AttributedString;
import org.jline.utils.AttributedStyle;
import org.springframework.shell.jline.PromptProvider;
import org.springframework.stereotype.Component;

@Component
public class InventoryPromptProvider implements PromptProvider {

    @Override
    public AttributedString getPrompt() {
        return new AttributedString(
                "inventory:>",
                AttributedStyle.DEFAULT.foreground(AttributedStyle.GREEN));
    }
}
```

Spring Boot component scanning detects this bean. Spring Shell 3.4.x auto-configuration only creates the default `PromptProvider` when no bean of the same type exists, so the custom implementation replaces the default prompt.

If you want to declare it using Java configuration, you can return a `PromptProvider` bean:

```java
import org.jline.utils.AttributedString;
import org.jline.utils.AttributedStyle;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.jline.PromptProvider;

@Configuration
public class ShellPromptConfiguration {

    @Bean
    PromptProvider inventoryPromptProvider() {
        return () -> new AttributedString(
                "inventory:>",
                AttributedStyle.DEFAULT.foreground(AttributedStyle.GREEN));
    }
}
```

Because `PromptProvider` only has a single abstract method, you can use a lambda instead of a separate implementation class.

## `PromptProvider` in Spring Shell 4.x

In 4.x, `PromptProvider` still belongs to the `org.springframework.shell.jline` package, still returns `org.jline.utils.AttributedString` via `getPrompt()`, and is still called on every REPL cycle. Bean configuration example:

```java
import org.jline.utils.AttributedString;
import org.jline.utils.AttributedStyle;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.jline.PromptProvider;

@Configuration
public class ShellPromptConfiguration {

    @Bean
    PromptProvider myPromptProvider() {
        return () -> new AttributedString(
                "myprompt:>",
                AttributedStyle.DEFAULT.foreground(AttributedStyle.YELLOW));
    }
}
```

This is the approach illustrated in the Spring Shell 4.x documentation. When a custom bean is registered, auto-configuration does not create the default prompt provider because the default method has the `@ConditionalOnMissingBean(PromptProvider.class)` condition.

You can use a `@Component` class implementing `PromptProvider` just like in 3.4.x; the interface contract is unchanged. Using `@Bean` is suitable when you want to centralize shell configuration, while `@Component` is suitable when the prompt has its own state or dependencies and needs services injected.

## Comparing Extension Points Between 3.4.x and 4.x

| Component | Spring Shell 3.4.x | Spring Shell 4.x |
| --- | --- | --- |
| Prompt interface | `org.springframework.shell.jline.PromptProvider` | `org.springframework.shell.jline.PromptProvider` |
| Method | `getPrompt()` | `getPrompt()` |
| Return type | `org.jline.utils.AttributedString` | `org.jline.utils.AttributedString` |
| Registration | Spring bean, usually using `@Component` or `@Bean` | Spring bean, usually using `@Component` or `@Bean` |
| JLine auto-configuration | `org.springframework.shell.boot.JLineShellAutoConfiguration` | `org.springframework.shell.core.autoconfigure.JLineShellAutoConfiguration` |
| `TerminalCustomizer` | `org.springframework.shell.boot.TerminalCustomizer` | `org.springframework.shell.core.autoconfigure.TerminalCustomizer` |

The point to watch out for during migration is that the imports for auto-configuration and `TerminalCustomizer` change packages. `PromptProvider` keeps its old package. Therefore, prompt implementation code can usually be reused almost verbatim when upgrading from 3.4.x to 4.x; double-check JLine dependencies and related imports if the project has custom terminal configuration.

## Distinguishing `PromptProvider` and `TerminalCustomizer`

These two extension points operate on two different layers:

- `PromptProvider` creates the text and style of the prompt string displayed before the input line.
- `TerminalCustomizer` receives a `TerminalBuilder` to customize how JLine creates the terminal, such as configuring the terminal at the builder level.

Example of registering `TerminalCustomizer` in Spring Shell 4.x:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.autoconfigure.TerminalCustomizer;

@Configuration
public class TerminalConfiguration {

    @Bean
    TerminalCustomizer terminalCustomizer() {
        return builder -> builder.system(true);
    }
}
```

This example only illustrates where to register the callback. Choose `TerminalBuilder` properties based on the deployment environment and actual requirements. If the goal is simply to change `shell:>` to `myapp:>`, there is no need to customize the terminal builder; use `PromptProvider`.

In Spring Shell 3.4.x, `TerminalCustomizer` is in the `org.springframework.shell.boot` package. In 4.x, the interface moves to `org.springframework.shell.core.autoconfigure`. Do not confuse this package change with `PromptProvider`, which does not change packages between the two branches.

## Creating a Prompt with the Application Name and Environment

A prompt can let users know which environment they are operating on. For example:

```text
shop[development]> 
shop[staging]> 
shop[production]> 
```

The implementation class can read state from an injected service:

```java
import org.jline.utils.AttributedString;
import org.jline.utils.AttributedStyle;
import org.springframework.shell.jline.PromptProvider;
import org.springframework.stereotype.Component;

@Component
public class EnvironmentPromptProvider implements PromptProvider {

    private final EnvironmentState environmentState;

    public EnvironmentPromptProvider(EnvironmentState environmentState) {
        this.environmentState = environmentState;
    }

    @Override
    public AttributedString getPrompt() {
        String environment = environmentState.currentName();

        AttributedStyle style = "production".equalsIgnoreCase(environment)
                ? AttributedStyle.DEFAULT.foreground(AttributedStyle.RED)
                : AttributedStyle.DEFAULT.foreground(AttributedStyle.GREEN);

        return new AttributedString(
                "shop[" + environment + "]> ", style);
    }
}
```

The prompt displays in red when the application is in production and green in the remaining environments. Color is only a supplementary indicator; the environment name must still be displayed in text so users do not rely solely on terminal colors.

If the service needs to make network calls or query data to determine the environment, you should not perform that work inside `getPrompt()`. This method is called on every REPL cycle; a slow operation will delay the prompt from appearing after each command. Read cached state in the service or update the state using events when the connection changes.

## Updating the Prompt via Events

A dynamic prompt can change after the application connects to a server or switches environments. Use events to update the state, and then have `getPrompt()` only read the current value.

```java
import java.util.concurrent.atomic.AtomicReference;

import org.jline.utils.AttributedString;
import org.jline.utils.AttributedStyle;
import org.springframework.context.event.EventListener;
import org.springframework.shell.jline.PromptProvider;
import org.springframework.stereotype.Component;

@Component
public class ConnectionPromptProvider implements PromptProvider {

    private final AtomicReference<String> host =
            new AtomicReference<>("disconnected");

    @EventListener
    public void onConnectionChanged(ConnectionChangedEvent event) {
        host.set(event.connected() ? event.host() : "disconnected");
    }

    @Override
    public AttributedString getPrompt() {
        String currentHost = host.get();
        AttributedStyle style = "disconnected".equals(currentHost)
                ? AttributedStyle.DEFAULT.foreground(AttributedStyle.RED)
                : AttributedStyle.DEFAULT.foreground(AttributedStyle.GREEN);

        return new AttributedString("shop[" + currentHost + "]> ", style);
    }
}
```

`AtomicReference` ensures thread-safe updates from the event thread and reads on the REPL thread. `getPrompt()` only reads existing state without waiting for events or calling external services. `ConnectionChangedEvent` is an application event; you can replace it with whatever event or state holder the project is using.

Do not put passwords, access tokens, connection strings, or personal data into the prompt. Prompts appear repeatedly on screen and may be saved in terminal recordings or screenshots.

## Colors and Text Styles with `AttributedString`

JLine `AttributedString` allows combining text content and `AttributedStyle`. Some basic colors can be used via `AttributedStyle`:

```java
AttributedStyle.DEFAULT.foreground(AttributedStyle.GREEN)
AttributedStyle.DEFAULT.foreground(AttributedStyle.YELLOW)
AttributedStyle.DEFAULT.foreground(AttributedStyle.RED)
```

Example of creating a prompt with the application name and environment in yellow:

```java
AttributedString prompt = new AttributedString(
        "shop[staging]> ",
        AttributedStyle.DEFAULT
                .foreground(AttributedStyle.YELLOW)
                .bold());
```

If you want multiple segments with different styles, use JLine's `AttributedStringBuilder` to concatenate styled parts instead of manually concatenating ANSI codes into strings. This helps JLine manage display attributes and text length better.

You should avoid using too many colors or symbols in the prompt. The prompt is repeated after every command; a short and readable string helps users focus on input.

## Prompt in Interactive and Non-Interactive Modes

The prompt is part of the interactive command input loop. When the shell runs in interactive mode with JLine, `PromptProvider` is queried on every cycle to display the new prompt.

In non-interactive mode, the runner reads a command or script without waiting for the user to enter lines one by one. Because there is no REPL prompt, you should not rely on `PromptProvider` to print status information for a batch job. Use a logger, command output, or result messages suited to the execution mode.

If the same application supports both modes, test the prompt when running the JAR in a real terminal and test script output separately. Do not treat the absence of a prompt in CI as a `PromptProvider` bug if the application is running in non-interactive mode.

## Testing the Prompt Provider

You can test `PromptProvider` like a regular bean, then run integration tests with JLine to confirm Spring Shell uses the right bean.

| Case | What to Verify |
| --- | --- |
| Static prompt | Returned content has the right application name and ending delimiter |
| Styled prompt | Colors/styles created with `AttributedStyle` match expectations |
| Environment-based prompt | Changing service state updates the prompt content in the next cycle |
| Event-based prompt | Connect/disconnect events update the displayed state |
| Multiple `PromptProvider` beans | Only one bean is injected for JLine or there is an explicit selection |
| Terminal without color support | Content remains readable when colors are not displayed |
| Interactive mode | Prompt appears after the shell starts and after every command |
| Non-interactive mode | Script runs independently of the prompt |
| Performance | `getPrompt()` does not call network services or slow queries |
| Security | No passwords, tokens, or sensitive data in the prompt |

When integration testing, run the application with a JLine terminal or corresponding test harness. A unit test calling `getPrompt()` only verifies string construction logic; it does not prove that auto-configuration chose the right bean or that the prompt is displayed in the REPL.

## Common Mistakes

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Using `TerminalCustomizer` to change prompt text | Customizing the terminal builder does not directly create the prompt | Use `PromptProvider` |
| Importing `PromptProvider` from another package | Fails to compile or is not recognized by JLine | Use `org.springframework.shell.jline.PromptProvider` in both 3.x and 4.x |
| Using the 3.x `TerminalCustomizer` package in 4.x | Interface not found | Use `org.springframework.shell.core.autoconfigure.TerminalCustomizer` in 4.x |
| Multiple `PromptProvider` beans | Spring may fail to choose a bean to inject | Keep a single bean or explicitly designate a primary bean |
| Making network queries in `getPrompt()` | Every REPL cycle may become slow | Read cached state and update via events |
| Manually concatenating ANSI codes | May display incorrectly or miscalculate string length | Use `AttributedString` and `AttributedStyle` |
| Displaying secrets in the prompt | Information may leak via terminal history or screen recordings | Only display non-sensitive state |
| Expecting a prompt when running a script | Non-interactive runner has no REPL input cycle | Print status via separate output/logs |

## Workflow for Customizing the Prompt

1. Identify the Spring Shell version and confirm the application uses a JLine-based interactive shell.
2. Create a `PromptProvider` bean from the `org.springframework.shell.jline` package.
3. Return an `AttributedString` from `getPrompt()`; use `AttributedStyle` to add color if needed.
4. If the prompt depends on state, inject a state holder or update a cache via events.
5. Keep `getPrompt()` fast, with no I/O or network queries.
6. Verify only one `PromptProvider` is selected in the Spring context.
7. Test the interactive REPL, non-interactive scripts, and terminals without color support.

In Spring Shell 3.4.x and 4.x, `PromptProvider` remains the extension point for controlling the prompt. When upgrading, the prompt implementation usually does not need changes; pay attention to the auto-configuration and `TerminalCustomizer` packages if the application customizes the terminal at a lower level. A short prompt with useful status that updates quickly helps users recognize their working environment without changing the command contract.

## References

- [Custom Prompt – Spring Shell 4.0.2](https://docs.spring.io/spring-shell/reference/customization/custom-prompt.html)
- [PromptProvider API – Spring Shell 4.0.2](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/PromptProvider.html)
- [PromptProvider API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/PromptProvider.html)
- [JLineShellAutoConfiguration API – Spring Shell 4.0.2](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/JLineShellAutoConfiguration.html)
- [JLineShellAutoConfiguration API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/boot/JLineShellAutoConfiguration.html)
- [TerminalCustomizer API – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/TerminalCustomizer.html)
- [TerminalCustomizer API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/boot/TerminalCustomizer.html)
