# Migrating Completion, Availability, and Exception Mapping to the New APIs

Spring Shell 4.0 redesigns how commands and their extensions are declared. Three areas that commonly require updates when upgrading from 3.4.x are command completion suggestions (completion), conditions under which a command can run (availability), and how exceptions are mapped to exit status.

In Spring Shell 3, completion was typically declared per option, availability used separate annotations or methods, and exception handling was spread across multiple APIs. Spring Shell 4 consolidates these customizations into each command's contract: `CompletionProvider`, `AvailabilityProvider`, and `ExitStatusExceptionMapper`.

This guide focuses on those three changes. Before migrating, upgrade the application to the latest Spring Shell 3.4.x release to address deprecations and intermediate changes. Spring Shell 4 is based on Spring Framework 7 and requires Spring Boot 4 or later; upgrade the underlying dependency platform accordingly before modifying command APIs.

## 1. Old-to-New API Mapping Table

| Feature | Spring Shell 3.4.x | Spring Shell 4.x |
|---|---|---|
| Per-option value suggestions | `ValueProvider`, `@ShellOption(valueProvider = ...)`, `@OptionValues` | Command-level `CompletionProvider`, attached via `@Command(completionProvider = "...")` |
| Enum and file suggestions | `EnumValueProvider`, `FileValueProvider` | `EnumCompletionProvider`, `FileNameCompletionProvider` |
| Combining multiple suggestion sources | Per-option providers/resolvers | `CompositeCompletionProvider` |
| Command-annotation availability | `@CommandAvailability(provider = "...")` | `availabilityProvider` attribute on `@Command` |
| Availability for legacy `@ShellMethod` | `@ShellMethodAvailability` or `<commandName>Availability()` method | Migrate command to `@Command` and use `availabilityProvider` |
| Availability return type | `Availability` | `Availability` |
| Exception handling | `CommandExceptionResolver`, `CommandHandlingResult`, `@ExceptionResolver`, `@ExitCode` | `ExitStatusExceptionMapper` returning `ExitStatus` |
| Builder exit code mapping | `withErrorHandling().resolver(...)`, `withExitCode().map(...)` | `Command.Builder.exitStatusExceptionMapper(...)` |
| Command status | Separate exit code/result APIs | `ExitStatus(code, description)` |

Package names also changed. In Spring Shell 4, the new command APIs reside under `org.springframework.shell.core.command`; completion and availability have their own subpackages. Do not just rename imports and keep the old organization: move the logic to the new command level.

## 2. Migrating Completion from ValueProvider to CompletionProvider

### Approach in Spring Shell 3

For commands declared with `@ShellMethod`, each option could specify a `ValueProvider` via `@ShellOption(valueProvider = ...)`. The provider receives `CompletionContext` and returns a list of `CompletionProposal`.

Example provider suggesting project names:

~~~java
import java.util.List;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.standard.ValueProvider;
import org.springframework.stereotype.Component;

@Component
class ProjectNameValueProvider implements ValueProvider {

    private final ProjectCatalog projectCatalog;

    ProjectNameValueProvider(ProjectCatalog projectCatalog) {
        this.projectCatalog = projectCatalog;
    }

    @Override
    public List<CompletionProposal> complete(CompletionContext context) {
        return projectCatalog.findProjectNames().stream()
                .map(CompletionProposal::new)
                .toList();
    }
}
~~~

Command attaching the provider to an option:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class ProjectCommands {

    @ShellMethod(key = "project deploy")
    public void deploy(
            @ShellOption(
                    value = "--name",
                    valueProvider = ProjectNameValueProvider.class)
            String projectName) {
        // Deploy project.
    }
}
~~~

With builder-based command registration, completion was likewise configured per option. That approach is straightforward when suggested values are independent, but awkward to coordinate when one option's suggestions depend on another option.

### Approach in Spring Shell 4

Spring Shell 4 uses command-level `CompletionProvider`. The provider receives the full `CompletionContext`, allowing it to inspect already-entered words, the current word, the command, and the option being completed. As a result, a single provider can generate suggestions based on multiple options on the same command line.

Declaring the command and provider:

~~~java
import java.util.List;
import java.util.Objects;

import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.stereotype.Component;

@Component
class ProjectCommands {

    @Command(
            name = "project deploy",
            completionProvider = "projectDeployCompletion")
    public void deploy(
            @Option(longName = "name") String projectName,
            @Option(longName = "include-archived") boolean includeArchived) {
        // Deploy project.
    }

    @Bean
    CompletionProvider projectDeployCompletion(ProjectCatalog projectCatalog) {
        return context -> {
            String prefix = Objects.requireNonNullElse(
                    context.currentWord(), "");
            boolean includeArchived =
                    context.getWords().contains("--include-archived");

            return projectCatalog.suggestProjectNames(
                            prefix, includeArchived)
                    .stream()
                    .map(name -> new CompletionProposal("--name=" + name))
                    .toList();
        };
    }
}
~~~

In this example, the provider inspects the entered words to decide whether to include archived projects in the list. `currentWord()` supplies the word at the cursor position; `getWords()` supplies the words in the buffer, excluding the command name. `CompletionProposal` represents a complete suggestion that the shell can insert into the command line.

The bean name is referenced by the `completionProvider` attribute of `@Command`. The bean can be a lambda as in the example, or a separate class implementing `CompletionProvider` if the logic is complex and needs independent unit testing.

### Using Built-in Providers

Spring Shell 4 provides common built-in providers:

| Provider | Purpose |
|---|---|
| `EnumCompletionProvider` | Suggests enum values |
| `FileNameCompletionProvider` | Suggests files and directories from the working directory |
| `CompositeCompletionProvider` | Combines multiple providers |

Example combining providers for an enum and user names:

~~~java
import java.util.List;

import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.EnumCompletionProvider;

@Bean
CompletionProvider greetingCompletion() {
    CompletionProvider genderProvider =
            new EnumCompletionProvider(Gender.class, "--gender");

    CompletionProvider nameProvider = context -> List.of(
            new CompletionProposal("--name=Lan"),
            new CompletionProposal("--name=Minh"));

    return new CompositeCompletionProvider(
            nameProvider, genderProvider);
}
~~~

When using enums, verify that the option name passed to `EnumCompletionProvider` matches the `@Option`'s `longName`. For file paths, use `FileNameCompletionProvider` rather than scanning directories manually.

### Completion APIs to Remove When Upgrading

- Remove custom classes that only implement `ValueProvider`; move the logic to `CompletionProvider`.
- Remove the `valueProvider` attribute from `@ShellOption` when migrating to the new command model.
- Remove `@OptionValues`; this annotation is no longer used in Spring Shell 4.
- Replace `EnumValueProvider` with `EnumCompletionProvider`.
- Replace `FileValueProvider` with `FileNameCompletionProvider`.
- Note that the built-in `completion` command has been removed in Spring Shell 4. `CompletionProvider` drives suggestions inside the interactive shell; generating completion scripts for Bash, Zsh, or other OS shells must follow each shell's own mechanism.

Do not create a separate `CompletionProvider` for each option when they can share logic. A command-level provider sees the full context and avoids duplicating beans.

## 3. Moving Availability to a @Command Attribute

Availability indicates whether a command can execute in the current state. For example, `project deploy` only runs after the user has logged into a server or selected a workspace.

### Approach in Spring Shell 3

In Spring Shell 3's new command annotation model, you could place `@CommandAvailability` on a command method and specify the bean providing availability status:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.Availability;
import org.springframework.shell.AvailabilityProvider;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.CommandAvailability;

@Command(command = "project deploy")
@CommandAvailability(provider = "deployAvailability")
public void deploy() {
    // Deploy project.
}

@Bean
AvailabilityProvider deployAvailability() {
    return () -> connected
            ? Availability.available()
            : Availability.unavailable("you are not connected");
}
~~~

If the application still used legacy `@ShellMethod`, availability was usually determined by a method returning `Availability`, such as `deployAvailability()`, or specified via `@ShellMethodAvailability`.

### Approach in Spring Shell 4

In Spring Shell 4, `@Command` has an `availabilityProvider` attribute. No separate `@CommandAvailability` annotation is needed:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;
import org.springframework.stereotype.Component;

@Component
class ProjectCommands {

    private boolean connected;

    @Command(name = "project connect")
    public void connect() {
        // Perform connection.
        connected = true;
    }

    @Command(
            name = "project deploy",
            availabilityProvider = "deployAvailability")
    public void deploy() {
        // Deploy project.
    }

    @Bean
    AvailabilityProvider deployAvailability() {
        return () -> connected
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
~~~

`AvailabilityProvider` is a functional interface supplying `Availability`. When a command is unavailable, return `Availability.unavailable(reason)` with a concise reason that reads naturally inside the shell's message. When the state is valid, return `Availability.available()`.

The reason should be a natural, lowercase phrase without a trailing period, because the shell appends it after "because". For example, `you are not connected` reads much better than a full sentence ending with a period.

### Migrating from ShellMethodAvailability

If old code relies on a method naming convention such as `deployAvailability()` or uses `@ShellMethodAvailability`:

1. Migrate the command from `@ShellMethod` to a method annotated with `@Command`.
2. Move the state-checking logic into a bean implementing `AvailabilityProvider`.
3. Attach the bean with `@Command(availabilityProvider = "deployAvailability")`.
4. Delete the old availability method and legacy annotation once no references remain.

A single `AvailabilityProvider` can be shared across multiple commands if they depend on the same state. If each command has distinct rules, create separate providers so the unavailable reason accurately reflects each condition.

### Availability Does Not Replace Business Validation

Availability improves user experience by signaling upfront that a command cannot run yet. Business services must still check critical preconditions at execution time, because state can change between when the shell displays suggestions and when the user invokes the command.

For example, a provider may check whether a connection has been established, yet the deployment service should still verify the session remains valid and the user has permission to perform the operation.

## 4. Migrating Exception Mapping to ExitStatusExceptionMapper

Spring Shell 3 split error handling across multiple APIs:

- `CommandExceptionResolver` takes an exception and returns `CommandHandlingResult`.
- `CommandHandlingResult` could hold a message and an exit code.
- `CommandExitCode` described functions mapping exceptions to integer exit codes.
- For annotated commands, `@ExceptionResolver` could handle exceptions; `@ExitCode` specified the exit code for the handler.
- For builders, `.withErrorHandling().resolver(...)` and `.withExitCode().map(...)` were two separate configuration branches.

Spring Shell 4 unifies the contract onto a single result type `ExitStatus` and a single mapper `ExitStatusExceptionMapper`.

### Approach in Spring Shell 3

An old resolver could return both a message and an exit code:

~~~java
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;

class ProjectExceptionResolver implements CommandExceptionResolver {

    @Override
    public CommandHandlingResult resolve(Exception exception) {
        if (exception instanceof ProjectNotFoundException) {
            return CommandHandlingResult.of(
                    "Project was not found", 4);
        }
        return null;
    }
}
~~~

A resolver could be registered as a global bean or attached to a `CommandRegistration`. With annotated commands, an `@ExceptionResolver` method could return `CommandHandlingResult`, `String`, or `void`, combined with `@ExitCode` to set the exit code.

### Approach in Spring Shell 4

`ExitStatusExceptionMapper` accepts an `Exception` and returns an `ExitStatus`. `ExitStatus` is a record containing two fields: `code` and `description`.

~~~java
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;
import org.springframework.stereotype.Component;

@Component
class ProjectExitStatusExceptionMapper
        implements ExitStatusExceptionMapper {

    @Override
    public ExitStatus apply(Exception exception) {
        if (exception instanceof ProjectNotFoundException) {
            return new ExitStatus(4, "Project was not found");
        }
        if (exception instanceof ProjectPermissionException) {
            return new ExitStatus(5, "Permission denied");
        }
        return ExitStatus.EXECUTION_ERROR;
    }
}
~~~

Attach the mapper to the command by bean name:

~~~java
@Command(
        name = "project deploy",
        exitStatusExceptionMapper = "projectExitStatusExceptionMapper")
public void deploy(@Option(longName = "name") String projectName) {
    projectService.deploy(projectName);
}
~~~

The mapper can also be declared as a lambda bean:

~~~java
@Bean
ExitStatusExceptionMapper projectExitStatusExceptionMapper() {
    return exception -> {
        if (exception instanceof ProjectNotFoundException) {
            return new ExitStatus(4, "Project was not found");
        }
        return ExitStatus.EXECUTION_ERROR;
    };
}
~~~

If registering commands programmatically, set the mapper directly via `Command.Builder.exitStatusExceptionMapper(...)`. One mapper can be reused across multiple commands if they share the same error code convention; if individual commands need different messages, attach separate mappers to avoid overly broad mappings.

### Choosing the Right ExitStatus

Spring Shell 4 provides built-in status constants:

| Constant | Meaning |
|---|---|
| `ExitStatus.OK` | Command completed successfully |
| `ExitStatus.USAGE_ERROR` | Invalid command invocation |
| `ExitStatus.AVAILABILITY_ERROR` | Command is currently unavailable |
| `ExitStatus.EXECUTION_ERROR` | Error during execution |

When a custom code is needed, construct `new ExitStatus(code, description)`. Choose stable codes and concise descriptions so scripts, CI, or operators can handle them consistently.

### Distinguish Command Status from Process Exit Code

`ExitStatusExceptionMapper` maps exceptions to a command's status. Spring Shell 4 documentation explicitly notes that command status is distinct from the JVM process exit code; configuring the mapper alone does not configure the process exit code.

If scripts or CI rely on the process exit code, separately verify your application's runner/entry point and run process-level integration tests. Do not assume that returning `ExitStatus(4, ...)` from a mapper guarantees every launch mode exits the JVM with code `4`.

## 5. Migrating Annotation-Based Exception Resolvers

If a 3.x application used resolver methods:

~~~java
@ExceptionResolver
@ExitCode(code = 5)
String handlePermissionError(ProjectPermissionException exception) {
    return "Permission denied";
}
~~~

Move the exception classification logic into an `ExitStatusExceptionMapper`:

~~~java
@Bean
ExitStatusExceptionMapper projectExceptionMapper() {
    return exception -> {
        if (exception instanceof ProjectPermissionException) {
            return new ExitStatus(5, "Permission denied");
        }
        return ExitStatus.EXECUTION_ERROR;
    };
}
~~~

Then reference the bean from `@Command(exitStatusExceptionMapper = "projectExceptionMapper")`. If multiple commands share the same error policy, they can reference the same mapper bean.

Do not convert an `@ExceptionResolver` method into a new `@Command`. An exception mapper is a component that processes error outcomes, not a command for users to invoke directly.

## 6. Migrating Builder-Based Command Registrations

In programmatic command registration in Spring Shell 3, availability, completion, and exception handling could live in different builder branches. Old example:

~~~java
CommandRegistration.builder()
        .command("project deploy")
        .withErrorHandling()
            .resolver(projectExceptionResolver)
            .and()
        .withExitCode()
            .map(ProjectNotFoundException.class, 4)
            .and()
        .build();
~~~

In Spring Shell 4, commands are built with `Command.Builder`; providers are attached directly to the command:

~~~java
Command.builder()
        .name("project deploy")
        .availabilityProvider(deployAvailability)
        .completionProvider(projectCompletion)
        .exitStatusExceptionMapper(projectExitStatusMapper)
        .execute(context -> {
            // Execute command.
            return ExitStatus.OK;
        });
~~~

The snippet above shows where the three new APIs attach. When migrating a real command, preserve the parser, options, and business execution according to version 4's `Command.Builder` model, then attach the appropriate providers. Do not retain `withErrorHandling()` or `withExitCode()` branches from the 3.x builder.

## 7. Per-Command Migration Checklist

For each command that currently has completion, availability, or exception resolvers, go through these steps in order:

1. Record the command name, options, and current behavior.
2. List any `ValueProvider`, `@OptionValues`, `EnumValueProvider`, and `FileValueProvider` currently in use.
3. Create a command-level `CompletionProvider`; move old suggestions into the new provider.
4. Check whether the new provider needs to inspect other options in `CompletionContext`.
5. Migrate `@CommandAvailability` or `@ShellMethodAvailability` to `AvailabilityProvider`.
6. Attach the provider via `@Command(availabilityProvider = "...")`.
7. List all `CommandExceptionResolver`, `@ExceptionResolver` methods, `@ExitCode`, and `CommandExitCode` mappings.
8. Move mapping logic into `ExitStatusExceptionMapper`.
9. Attach the mapper via `@Command(exitStatusExceptionMapper = "...")` or `Command.Builder`.
10. Remove old imports, annotations, beans, and dependencies once no references remain.
11. Test both available and unavailable states, completion across options, and all exception branches.
12. Separately test the process exit code if the command is invoked by scripts or CI.

## 8. Common Upgrade Errors

| Symptom | Cause | Fix |
|---|---|---|
| `ValueProvider` not found | Old completion API was replaced | Use `CompletionProvider` in the new completion package |
| `@OptionValues` no longer exists | Annotation was removed | Move suggestion logic to a command-level provider |
| Suggestions do not appear after migration | Bean not attached via `completionProvider` or wrong bean name | Check `@Command` and the provider bean |
| Provider only suggests for one option | Old logic still assumes per-option completion | Read full `CompletionContext` to consider related context |
| `EnumValueProvider` not found | API name changed | Use `EnumCompletionProvider` |
| `FileValueProvider` not found | API name changed | Use `FileNameCompletionProvider` |
| `@CommandAvailability` not recognized | Old annotation was merged into `@Command` | Use `availabilityProvider` |
| Command is always unavailable | Provider returns `Availability.unavailable(...)` or bean state is not updated | Check session state and conditions in the provider |
| Errors no longer map to old codes | Old resolver not migrated to the new mapper | Use `ExitStatusExceptionMapper` and return `ExitStatus` |
| `CommandHandlingResult` no longer exists | 3.x error handling contract was replaced | Return `ExitStatus(code, description)` |
| Mapper is not applied | `@Command` references the wrong bean name | Check bean name and context |
| Exit status is right but script gets a different code | Confusing command status with process exit code | Test runner and JVM at the process level |
| Fails to compile after upgrade | Old API imports remain or baseline dependencies not upgraded | Search for old symbols and verify Spring Boot 4/Spring Framework 7 compatibility |

## 9. Testing After Migration

### Completion

- Press Tab at each option and confirm accurate suggestions.
- Test completion when other options have already been entered.
- Test empty prefixes and partial prefixes.
- Test enum values, file paths, and composite providers.
- Confirm proposals insert valid option syntax without erasing already-entered words.

### Availability

- Before connecting, the command is blocked with an understandable reason.
- After connecting, the command becomes available.
- When the session expires or state is revoked, the command becomes unavailable again.
- Business services still verify critical preconditions during execution.

### Exception Mapping

- Business exceptions map to the expected `ExitStatus.code()`.
- Error descriptions are appropriate and do not leak sensitive data.
- Unclassified exceptions fall into the chosen default error status.
- Sharing a mapper across multiple commands does not unintentionally alter per-command rules.
- If the CLI serves scripts/CI, test the actual process exit code separately from `ExitStatus`.

## 10. Safe Upgrade Roadmap

Do not upgrade all commands, dependencies, and error policies at once in one hard-to-review change. A verifiable roadmap:

1. Upgrade Spring Shell 3 to the latest 3.4.x release and resolve deprecations.
2. Upgrade Spring Boot/Spring Framework to versions compatible with Spring Shell 4.
3. Migrate one representative command that includes completion, availability, and exception mapping.
4. Run command tests and process-level tests for that command.
5. Migrate the remaining commands following the same pattern.
6. Remove old APIs once all references have been replaced.
7. Run the entire test suite and verify scripts/CI.

Keep a stable error code table during migration so existing scripts do not break unexpectedly. If you want to change codes or messages, treat that as a separate contract change and update CLI usage docs.

## 11. Practice Exercise

Suppose a project management application has three commands:

- `project connect`: establishes a connection session.
- `project deploy`: only runs when connected; `--name` option provides completion from the project list.
- `project delete`: if the project does not exist, returns a business error with a custom code.

Perform the following:

1. Migrate `ProjectNameValueProvider` from 3.x to a command-level `CompletionProvider`.
2. Make completion for `--name` adapt based on the `--include-archived` option.
3. Migrate availability from `@CommandAvailability` to `@Command(availabilityProvider = "...")`.
4. Migrate `CommandExceptionResolver` to `ExitStatusExceptionMapper`.
5. Attach the mapper to `project delete` using the `exitStatusExceptionMapper` attribute.
6. Test completion, connection state, project-not-found error, and default status.
7. Run the application exactly as CI invokes it and verify the process exit code.

After the exercise, explain why completion and availability belong to the command, why `ExitStatus` contains both a code and a description, and why process exit codes must be tested independently.

## References

- [Spring Shell – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell 3.4 – Completion](https://docs.spring.io/spring-shell/reference/3.4/completion.html)
- [Spring Shell 3.4 – Command Availability](https://docs.spring.io/spring-shell/reference/3.4/commands/availability.html)
- [Spring Shell 3.4 – Exception Resolving](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/resolving.html)
- [Spring Shell 3.4 – Exit Code Mappings](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/mappings.html)
- [Spring Shell 4.0.3 – Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html)
- [Spring Shell 4.0.3 – Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell 4.0.3 – Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.0.3 API – CompletionProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html)
- [Spring Shell 4.0.3 API – ExitStatus](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html)
