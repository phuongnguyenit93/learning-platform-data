# Suggesting Command Names, Subcommands, and Options on Tab Press

## 1. Autocompletion Helps Users Discover Commands

In a CLI application with many commands, it is difficult for users to remember the exact names of commands, subcommands, and options. Spring Shell integrates an autocompletion mechanism in the shell based on JLine. While typing a command, users press **Tab** to ask the shell to suggest the remaining part.

Completion helps:

- Discover registered commands.
- Complete multi-word command names, such as `user create` or `user disable`.
- Suggest valid options for the current command, for example `--email`, `--role`, or `--force`.
- Suggest option values such as deployment environments, statuses, enums, or file names.
- Reduce typos and help users become familiar with syntax without having to constantly open documentation.

Spring Shell 4.x provides default completion based on the text being typed. For dynamic or context-dependent values, an application can add a custom `CompletionProvider` for a command.

## 2. Trying Completion in the Interactive Shell

Suppose the application registers the following commands:

~~~text
user list
user create
user disable
user enable
~~~

When the user types part of a command name and presses Tab, the shell can display or complete the names that match the current prefix.

| Current input | Possible suggestions |
|---|---|
| `u` then press Tab | Commands starting with `u`, for example `user ...`. |
| `user ` then press Tab | Commands with the prefix `user`, for example `user list`, `user create`, `user disable`. |
| `user cr` then press Tab | `user create` if this is the only matching result. |
| `user create --` then press Tab | Options of `user create`, for example `--email`, `--role`. |

The exact result depends on the registered commands and the text currently in the buffer. If there is only one match, the shell can complete it directly; if there are multiple matches, the shell displays the choices for the user to continue typing.

### Example of Declaring Commands with Subcommands

In Spring Shell 4.x, you can declare a multi-part command name using the `name` attribute of `@Command`:

~~~java
package com.example.users;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class UserCommands {

    @Command(name = "user list", description = "List accounts")
    public String list() {
        return "Account list";
    }

    @Command(name = "user create", description = "Create a new account")
    public String create(
            @Option(longName = "email", required = true) String email,
            @Option(longName = "role", defaultValue = "USER") String role) {
        return "Created account " + email + " with role " + role;
    }

    @Command(name = "user disable", description = "Disable an account")
    public String disable(
            @Option(longName = "id", required = true) long id) {
        return "Disabled account " + id;
    }
}
~~~

When methods reside in a Spring bean and are discovered by Spring Shell, the commands appear in the command catalog. The default completion mechanism uses the registered commands to suggest matching names. You do not need to write a custom provider just to re-list static command names.

## 3. Suggesting Option Names

Once the shell recognizes a command, completion can suggest the options declared on that command. For example:

~~~text
shell:>user create --<Tab>
--email
--role
~~~

Options come from the command's metadata, so declare clear names and descriptions using `@Option`:

~~~java
@Command(name = "user create", description = "Create a new account")
public String create(
        @Option(longName = "email", required = true,
                description = "Email address of the account") String email,
        @Option(longName = "role", defaultValue = "USER",
                description = "Role of the account") UserRole role) {
    return "Created account " + email + " with role " + role;
}
~~~

Completion helps select option names; help (`help user create`) provides full descriptions and syntax. The two mechanisms complement each other: completion supports fast input, while help explains meaning and usage.

## 4. Suggesting Enum Values and File Names

Spring Shell 4.x includes several commonly used `CompletionProvider` implementations:

| Provider | Purpose |
|---|---|
| `DefaultCompletionProvider` | Provides default completion for options and enum-typed option values. |
| `EnumCompletionProvider` | Suggests constants of an enum; can prepend a prefix such as `--mode` before the value. |
| `FileNameCompletionProvider` | Suggests file and directory names on the current filesystem. |
| `CompositeCompletionProvider` | Combines multiple providers to return a unified set of proposals. |

Example enum describing the deployment mode:

~~~java
public enum DeployMode {
    ROLLING,
    BLUE_GREEN,
    RECREATE
}
~~~

Declaring a command with an enum option:

~~~java
@Command(name = "deploy start", description = "Start deployment")
public String start(
        @Option(longName = "mode", defaultValue = "ROLLING") DeployMode mode) {
    return "Deployment mode: " + mode;
}
~~~

`DefaultCompletionProvider` can obtain enum values from the parameter type to suggest when the user is typing the corresponding option. If you want to configure a dedicated provider for an enum, you can use `EnumCompletionProvider`:

~~~java
CompletionProvider modeCompletion =
        new EnumCompletionProvider(DeployMode.class, "--mode");
~~~

This provider generates proposals tied to the `--mode` option. Do not combine multiple providers that both suggest the same enum if doing so produces duplicate results.

For options that accept a path, you can use `FileNameCompletionProvider` to suggest files and directories. Path completion helps reduce typing errors, but the application must still verify permissions, existence, and file type before performing operations.

## 5. Custom CompletionProvider for Dynamic Values

Values to suggest sometimes come from configuration or changing data. For example, a deployment command needs to suggest environments currently allowed for deployment, such as `development`, `staging`, and `production`.

Spring Shell 4.x uses `CompletionProvider` at the command level. It is a functional interface that accepts a `CompletionContext` and returns a list of `CompletionProposal` instances. The context indicates the command, current option, typed words, and cursor position. Each proposal contains the text inserted into the command line; you can add a description or group to display more useful information.

### Declaring the Command

~~~java
package com.example.deploy;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DeployCommands {

    private final DeployService deployService;

    public DeployCommands(DeployService deployService) {
        this.deployService = deployService;
    }

    @Command(
            name = "deploy start",
            description = "Start application deployment",
            group = "Deployment",
            completionProvider = "deployCompletionProvider")
    public String start(
            @Option(longName = "environment", required = true,
                    description = "Target environment") String environment,
            @Option(longName = "mode", defaultValue = "ROLLING",
                    description = "Deployment strategy") DeployMode mode,
            @Option(longName = "config",
                    description = "Configuration file path") String config) {

        DeployReceipt receipt = deployService.start(environment, mode, config);
        return "Created deployment request " + receipt.requestId();
    }
}
~~~

### Registering the Provider

~~~java
package com.example.deploy;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.shell.core.command.completion.DefaultCompletionProvider;

@Configuration
public class DeployCompletionConfiguration {

    @Bean
    CompletionProvider deployCompletionProvider(EnvironmentCatalog environmentCatalog) {

        CompletionProvider environmentProvider = context -> {
            CommandOption option = context.getCommandOption();

            if (option == null || !"environment".equals(option.longName())) {
                return List.of();
            }

            return environmentCatalog.findDeployableEnvironments().stream()
                    .map(environment -> new CompletionProposal(
                            "--environment=" + environment)
                            .description("Environment " + environment))
                    .toList();
        };

        return new CompositeCompletionProvider(
                new DefaultCompletionProvider(),
                environmentProvider);
    }
}
~~~

In this example:

1. `@Command(completionProvider = "deployCompletionProvider")` references the provider bean by name.
2. `CompletionContext.getCommandOption()` indicates the option currently being completed. If the context is not attached to an option or the current option is not `environment`, the custom provider returns an empty list.
3. `EnvironmentCatalog` retrieves the list of environments currently permitted for deployment.
4. Each environment is converted into a `CompletionProposal`, containing the text to insert `--environment=<value>` and a display description.
5. `CompositeCompletionProvider` combines the custom provider with `DefaultCompletionProvider`, keeping the default suggestions for options and enums.

`EnvironmentCatalog` and `DeployService` are business components of the example application and need to be defined in the project. Keep completion queries fast and read-only; do not trigger deployments or mutate state simply because the user pressed Tab. If the environment list requires calling an external system, use a cache with a reasonable TTL and still re-validate the environment in `DeployService` when the command executes.

### Expected Result

When the user types:

~~~text
shell:>deploy start --environment=<Tab>
~~~

the shell can suggest values such as:

~~~text
--environment=development
--environment=staging
--environment=production
~~~

Then the user selects a value and continues typing `--mode`. Suggested values only assist with fast input; the service must still verify that the environment exists, is active, and the caller has permission to deploy.

## 6. How CompletionProvider Recognizes Context

`CompletionContext` provides useful information:

| Method | Meaning |
|---|---|
| `getWords()` | List of words in the buffer, excluding the words that form the command name. |
| `getWordIndex()` | Index of the word where the cursor is positioned. |
| `getPosition()` | Cursor position within the current word. |
| `currentWord()` | Full word at the cursor position; may be `null` if the cursor is after the last word. |
| `currentWordUpToCursor()` | Portion of the current word from the start of the word up to the cursor position. |
| `getCommand()` | The command being completed, if already identified. |
| `getCommandOption()` | Metadata of the current option, if the cursor is in an option context. |
| `upToCursor()` | Buffer contents from the beginning up to the cursor position. |

For example, a provider can use `getCommandOption().longName()` to decide the list of values to suggest. For commands with multiple interdependent options, `getWords()` and `upToCursor()` can help inspect choices the user previously entered.

Do not assume `getCommand()` or `getCommandOption()` are always non-`null`. When the user has only typed a command prefix or is in the middle of a token not yet parsed into an option, the provider must handle the case where metadata is absent.

## 7. Combining Multiple Providers

A command may require multiple types of suggestions. For example:

- `--environment`: environments from `EnvironmentCatalog`.
- `--mode`: `DeployMode` enum values.
- `--config`: configuration file name.

Suppose the `deploy start` command also declares an optional `--config` option to accept a file path. You can combine providers using `CompositeCompletionProvider`. The following code is an extended version replacing the `deployCompletionProvider` bean in section 5; register only one bean with this name in the application:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.shell.core.command.completion.DefaultCompletionProvider;
import org.springframework.shell.core.command.completion.FileNameCompletionProvider;

@Bean
CompletionProvider deployCompletionProvider(EnvironmentCatalog catalog) {
    CompletionProvider environmentProvider = context ->
            context.getCommandOption() != null
                    && "environment".equals(context.getCommandOption().longName())
                    ? catalog.findDeployableEnvironments().stream()
                            .map(value -> new CompletionProposal("--environment=" + value))
                            .toList()
                    : List.of();

    FileNameCompletionProvider fileNameProvider = new FileNameCompletionProvider();
    CompletionProvider fileProvider = context ->
            context.getCommandOption() != null
                    && "config".equals(context.getCommandOption().longName())
                    ? fileNameProvider.apply(context)
                    : List.of();

    return new CompositeCompletionProvider(
            new DefaultCompletionProvider(),
            environmentProvider,
            fileProvider);
}
~~~

Providers inside a composite receive the same `CompletionContext`; their results are aggregated into the final proposals. Therefore, each custom provider should check the exact option or context it is responsible for and return an empty list when unrelated. Avoid having multiple providers generate identical proposals.

## 8. Completion with Commands Declared via Builder

If an application defines commands using the programmatic API, you can attach a provider via `Command.Builder.completionProvider(...)`:

~~~java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Bean
Command deployStartCommand(CompletionProvider deployCompletionProvider,
        DeployService deployService) {

    return Command.builder()
            .name("deploy start")
            .description("Start application deployment")
            .options(
                    CommandOption.with()
                            .longName("environment")
                            .description("Target environment")
                            .required(true)
                            .type(String.class)
                            .build(),
                    CommandOption.with()
                            .longName("mode")
                            .description("Deployment strategy")
                            .defaultValue("ROLLING")
                            .type(DeployMode.class)
                            .build(),
                    CommandOption.with()
                            .longName("config")
                            .description("Configuration file path")
                            .type(String.class)
                            .build())
            .completionProvider(deployCompletionProvider)
            .execute(context -> {
                String environment = context.getOptionByName("environment").value();
                String mode = context.getOptionByName("mode").value();
                String config = context.getOptionByName("config").value();
                DeployReceipt receipt = deployService.start(
                        environment, DeployMode.valueOf(mode), config);
                context.outputWriter().println(
                        "Created deployment request " + receipt.requestId());
            });
}
~~~

This example illustrates where to configure the provider in the builder. When defining a programmatic command, you must also declare option metadata using `CommandOption` or the corresponding builder API so the parser and completion know which options exist. Do not attach only a provider while omitting the command's option declarations.

## 9. Completion in the Interactive Shell and the OS Shell

Tab completion in this article refers to completion in the **JLine-based interactive shell**. When users run the application in non-interactive mode by passing commands as process arguments, there is no JLine session to handle Tab presses.

Spring Shell 4.x has also removed the built-in `completion` command used to generate completion scripts for the operating system. If you want command completion directly in Bash or Zsh, you must configure integration according to the completion mechanism of the user's chosen OS shell. That is a separate configuration flow from `CompletionProvider` in a JLine session.

## 10. Common Errors

**Pressing Tab produces no suggestions:** check whether the application is running the JLine-based shell and whether the command has been registered. Completion in this article does not work in a non-interactive process without an interactive input session.

**Command name does not appear:** check whether the class containing the `@Command` method is a Spring bean and lies within component scanning scope. Verify that `name` is declared properly and not unintentionally hidden.

**Option is not suggested:** verify that the option is declared with `@Option` or the corresponding programmatic metadata. The option name in the command must match the registered name.

**Dynamic values do not appear:** check that `@Command` references the exact `completionProvider` bean name, the provider returns a list of `CompletionProposal`, and `getCommandOption()` receives the expected option. If the provider returns an empty list, JLine has no custom values to display.

**Suggestions appear on another option:** the provider is not checking the context. Inspect `context.getCommandOption()` and only return proposals when the current option belongs to the provider's responsibility.

**Duplicate suggestions:** multiple providers are proposing the same values. Separate responsibilities clearly or filter duplicate proposals before returning the result.

**Pressing Tab slows down the application:** the provider is calling a database or network service for too long. Reduce query frequency, limit the number of proposals, and consider caching read-only data. Never execute business operations inside a provider.

**Using legacy Spring Shell 3.x APIs:** Spring Shell 4.x uses command-level `CompletionProvider` and the `completionProvider` attribute of `@Command`. `ValueProvider` and `@ShellOption(valueProvider = ...)` belong to the legacy model; `@OptionValues` has been removed. Check the version before copying examples from 3.x documentation.

## 11. Completion Implementation Workflow

When adding suggestions for a command, follow these steps in order:

1. Register the command with clear names and options.
2. Test default completion for command names, subcommand names, and options.
3. Identify which options need suggestions for enum values, files, or dynamic data.
4. Use `DefaultCompletionProvider`, `EnumCompletionProvider`, or `FileNameCompletionProvider` where appropriate.
5. Write a custom `CompletionProvider` for dynamic data and attach it with `@Command(completionProvider = "...")`.
6. Use `CompositeCompletionProvider` when combining multiple suggestion sources.
7. Verify that the provider handles context properly, does not return suggestions for other options, and performs no side effects.
8. Test cases with no matches, multiple matches, partial prefixes, and temporarily unavailable data sources.

## Conclusion

Spring Shell 4.x provides default completion for commands and options in the JLine-based shell, helping users discover command names, subcommands, and syntax with the Tab key. When value suggestions are needed, you can use built-in providers for enums and file names or create a custom `CompletionProvider` based on `CompletionContext`. Combining multiple sources with `CompositeCompletionProvider` enables a command to support both default suggestions and dynamic data. Completion only assists with input; commands and services must still validate all values before executing business logic.

## References

- [Spring Shell 4.0.3 – Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html)
- [Spring Shell 4.0.3 API – CompletionProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html)
- [Spring Shell 4.0.4 API – CompletionContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionContext.html)
- [Spring Shell 4.0.4 API – CompletionProposal](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProposal.html)
- [Spring Shell 4.0.4 API – DefaultCompletionProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/DefaultCompletionProvider.html)
- [Spring Shell 4.0.4 API – EnumCompletionProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/EnumCompletionProvider.html)
- [Spring Shell 4.0.4 API – CompositeCompletionProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompositeCompletionProvider.html)
- [Spring Shell – v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
