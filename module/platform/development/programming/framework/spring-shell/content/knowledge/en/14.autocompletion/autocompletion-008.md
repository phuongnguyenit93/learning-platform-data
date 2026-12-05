# `FileNameCompletionProvider`, `EnumCompletionProvider`, and Composite Providers in 4.x

When users type a command in Spring Shell, they should not have to memorize every file path or every allowed option value. In an interactive shell using JLine, pressing `Tab` can display suggestions matching the cursor position. Spring Shell 4.x provides built-in completion providers to suggest file names, enum values, and combine multiple suggestion sources for the same command.

The three key components are `FileNameCompletionProvider`, `EnumCompletionProvider`, and `CompositeCompletionProvider`. The first searches local file names; the second emits enum constants; the third aggregates results from multiple providers. When a command has several options with different data types, you can combine them into a single command-level provider for a consistent autocompletion experience.

This article uses the Spring Shell 4.0.3 API in the `org.springframework.shell.core.command.completion` package. In Spring Shell 4, providers are attached at the command level; `ValueProvider` or `@ShellOption(valueProvider = ...)` from the older 3.x model are no longer the corresponding APIs.

## How Autocompletion Works

In a JLine-based interactive shell, the user types part of a command and presses `Tab`. Spring Shell inspects the current command-line text, cursor position, and the command/option being typed to ask the completion provider to generate suggestions.

```mermaid
flowchart TD
    A[User types a partial command] --> B[Presses Tab in JLine shell]
    B --> C[Creates CompletionContext]
    C --> D[CompletionProvider.apply(context)]
    D --> E[List of CompletionProposal]
    E --> F[JLine displays choices]
    F --> G[User selects or continues typing]
```

`CompletionProvider` is a functional interface with the contract:

```java
CompletionProvider extends Function<CompletionContext, List<CompletionProposal>>
```

In other words, a provider receives a `CompletionContext` and returns a list of `CompletionProposal` instances. The context provides information about the current buffer, the word at the cursor, the cursor position, and the relevant command and option. A proposal describes the suggested text along with display metadata or insertion behavior.

Autocompletion is a hint for the user—it does not replace parsing, type conversion, validation, or permission checks. Users can still manually type a value not in the list; the command must continue validating input at execution time.

## `FileNameCompletionProvider`: Suggesting Local Paths

`FileNameCompletionProvider` generates suggestions from local files. It can look up names by paths relative to the current working directory or by absolute paths. It fits options accepting a `File`, such as source files, configuration files, data import files, or output paths.

Example command accepting an input file:

```java
import java.io.File;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ImportCommands {

    private final ImportService importService;

    public ImportCommands(ImportService importService) {
        this.importService = importService;
    }

    @Command(
            name = "data import",
            description = "Import data from a file",
            completionProvider = "fileNameCompletionProvider")
    public String importFile(
            @Option(longName = "file", required = true,
                    description = "Path of the file to import") File file) {

        return importService.importFile(file);
    }
}
```

Registering the provider as a bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.FileNameCompletionProvider;

@Configuration
public class CompletionConfiguration {

    @Bean
    CompletionProvider fileNameCompletionProvider() {
        return new FileNameCompletionProvider();
    }
}
```

When the user types:

```text
data import --file ./data/
```

and presses `Tab`, the provider can suggest file or directory names under the current path. The user can select a directory and press `Tab` again to traverse deeper.

Key points to remember:

- The provider operates on the local filesystem of the Spring Shell process.
- Relative paths are resolved from the application's working directory.
- Users can type absolute paths when accessing locations outside the working directory.
- The provider only suggests path names; it does not open files, inspect contents, or guarantee the application has permission to read them.
- If the application runs inside a container, the working directory and filesystem visible from inside the container are what the provider uses.

`FileNameCompletionProvider` is not a file finder for remote machines or object storage. For S3, FTP, databases, or a custom document repository, write a custom provider querying the respective data source and returning only choices the user is permitted to see.

## `EnumCompletionProvider`: Suggesting Enum Constants

When an option accepts only a fixed set of values, an enum expresses that type contract in Java. `EnumCompletionProvider` reads the enum's constants and builds proposals for them.

Example report format enum:

```java
public enum ReportFormat {
    CSV,
    JSON,
    XML
}
```

Command accepting a `ReportFormat` value:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    private final ReportService reportService;

    public ReportCommands(ReportService reportService) {
        this.reportService = reportService;
    }

    @Command(
            name = "report export",
            description = "Export a report",
            completionProvider = "reportFormatCompletionProvider")
    public String export(
            @Option(longName = "format", required = true,
                    description = "Report export format") ReportFormat format) {

        return reportService.export(format);
    }
}
```

Provider:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.EnumCompletionProvider;

@Bean
CompletionProvider reportFormatCompletionProvider() {
    return new EnumCompletionProvider(ReportFormat.class);
}
```

When the user types `report export --format ` and presses `Tab`, the provider proposes the enum values such as `CSV`, `JSON`, and `XML`. After selection, Spring Shell still converts the entered value to `ReportFormat` through the command's binding and conversion mechanism.

### Adding a Prefix to Enum Values

The `EnumCompletionProvider` constructor has an overload accepting a prefix:

```java
new EnumCompletionProvider(ReportFormat.class, "--format")
```

The prefix is prepended before each enum constant. This is helpful when the proposal needs to include both the option name and value in key/value form. Spring Shell's official example uses `new EnumCompletionProvider(Gender.class, "--gender")` to create prefixed suggestions for the `gender` option.

Verify the inserted string in the terminal against your command's option syntax and the version in use. If the provider is used inside a composite for multiple options, ensure the prefix matches the right option so enum suggestions do not appear at other input positions.

### `DefaultCompletionProvider` and Enums

Since Spring Shell 4.0.1, `DefaultCompletionProvider` supports suggesting values for enum-typed options and building prefixes for option names based on the current input context. If you only need default behavior, check whether the default provider already covers your need. `EnumCompletionProvider` is useful when you want a dedicated provider, explicitly choose an enum, or combine it with other suggestion sources.

## `CompositeCompletionProvider`: Combining Multiple Suggestion Sources

`CompositeCompletionProvider` accepts one or more `CompletionProvider` instances via a varargs constructor:

```java
new CompositeCompletionProvider(provider1, provider2, provider3)
```

The composite provider implements the `CompletionProvider` contract and combines results from its member providers. This allows a command to provide suggestions for multiple data types through a single bean.

Example combining preset name suggestions and a format enum:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.EnumCompletionProvider;

@Bean
CompletionProvider exportCompletionProvider() {
    CompletionProvider nameCompletionProvider = context -> List.of(
            new CompletionProposal("--name=nightly")
                    .displayText("nightly")
                    .description("Nightly export build"),
            new CompletionProposal("--name=release")
                    .displayText("release")
                    .description("Release export build")
    );

    CompletionProvider formatCompletionProvider =
            new EnumCompletionProvider(ReportFormat.class, "--format");

    return new CompositeCompletionProvider(
            nameCompletionProvider,
            formatCompletionProvider);
}
```

Attaching the bean to the command:

```java
@Command(
        name = "report export",
        description = "Export a report",
        completionProvider = "exportCompletionProvider")
public String export(
        @Option(longName = "name") String name,
        @Option(longName = "format") ReportFormat format) {
    return reportService.export(name, format);
}
```

This example demonstrates one provider for preset names and one provider for enum values. In a real application, have each member provider check `CompletionContext` so it only suggests when the user is completing the corresponding option. That prevents preset and enum lists from mixing together.

### Combining File and Enum by Current Option

`CompletionContext` provides `getCommandOption()` to identify the current option. `CommandOption` provides `longName()` and `type()`. You can use this information to route to the appropriate provider:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.EnumCompletionProvider;
import org.springframework.shell.core.command.completion.FileNameCompletionProvider;

@Bean
CompletionProvider artifactCompletionProvider() {
    FileNameCompletionProvider fileNames = new FileNameCompletionProvider();
    EnumCompletionProvider formats =
            new EnumCompletionProvider(ReportFormat.class, "--format");

    CompletionProvider fileOptionProvider = context -> {
        CommandOption option = context.getCommandOption();
        if (option == null || !"file".equals(option.longName())) {
            return List.of();
        }
        return fileNames.apply(context);
    };

    CompletionProvider formatOptionProvider = context -> {
        CommandOption option = context.getCommandOption();
        if (option == null || !"format".equals(option.longName())) {
            return List.of();
        }
        return formats.apply(context);
    };

    return new CompositeCompletionProvider(
            fileOptionProvider,
            formatOptionProvider);
}
```

Corresponding command:

```java
@Command(
        name = "artifact publish",
        description = "Publish an artifact",
        completionProvider = "artifactCompletionProvider")
public String publish(
        @Option(longName = "file", description = "Artifact file") File file,
        @Option(longName = "format", description = "Artifact format") ReportFormat format) {

    return artifactService.publish(file, format);
}
```

When the cursor is on the value of `--file`, the file provider is called. When the cursor is on the value of `--format`, the enum provider is called. Each wrapper returns an empty list when the current option is outside its scope. The composite takes these wrappers and merges the generated proposals.

This is a clean composition pattern for commands with multiple options. If there is only a single file option or a single enum option, registering the corresponding provider directly is usually simpler.

## Registering a Provider with a Command

### Commands Declared with Annotations

In the 4.x annotation model, `@Command` has a `completionProvider` attribute taking a bean name. The provider must be registered in the Spring `ApplicationContext`:

```java
@Bean
CompletionProvider fileNameCompletionProvider() {
    return new FileNameCompletionProvider();
}
```

Then:

```java
@Command(
        name = "data import",
        completionProvider = "fileNameCompletionProvider")
public String importFile(@Option(longName = "file") File file) {
    // ...
}
```

The name in `completionProvider` must match the bean name. If the bean is declared with a `@Bean` method, the default name is the method name; if a different name is set via `@Bean("...")`, the annotation must reference that exact name.

### Commands Registered with the Programmatic API

For commands built with `Command.Builder`, you can attach a provider directly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Bean
Command reportStatusCommand(CompletionProvider reportCompletionProvider) {
    return Command.builder()
            .name("report status")
            .description("Display report status")
            .completionProvider(reportCompletionProvider)
            .execute((CommandContext context) ->
                    context.outputWriter().println("Report service is ready"));
}
```

This is useful when commands are constructed with the Java builder instead of annotations. You can reuse a provider bean or create a specialized provider for that command.

## Customizing `CompletionProposal`

Each suggestion is represented by a `CompletionProposal`. The constructor accepts the value to be inserted into the command line:

```java
new CompletionProposal("--name=nightly")
```

Beyond `value`, a proposal can carry metadata:

| Property | Role |
| --- | --- |
| `value` | Text inserted into the command line when the suggestion is selected |
| `displayText` | Label displayed in the suggestion list |
| `description` | Additional description for the suggestion |
| `category` | Group or category of the suggestion |
| `dontQuote` | Indicates the proposal should not be automatically quoted |

Example creating a suggestion with a label and description:

```java
CompletionProposal proposal = new CompletionProposal("--name=nightly")
        .displayText("nightly")
        .description("Nightly export build")
        .category("Preset");
```

`value` should use syntax the command actually accepts. `displayText` can be shorter and more readable than the inserted value. For paths or strings with spaces, let the parser/JLine handle quoting per its rules; set `dontQuote(true)` only when you are certain the value can be inserted verbatim without quoting.

## When to Use Built-in Providers vs. Writing a Custom Provider?

| Need | Suitable provider | Reason |
| --- | --- | --- |
| Select a local file or directory | `FileNameCompletionProvider` | Searches paths relative to working directory or absolute path |
| Select an enum value | `EnumCompletionProvider` | Proposes enum constants and can prepend a prefix |
| A command has multiple suggestion sources | `CompositeCompletionProvider` | Combines multiple providers into one |
| Static preset suggestions | Lambda `CompletionProvider` | Easily creates `CompletionProposal` items |
| Suggest customer codes from a service | Custom provider | Controlled querying of business data |
| Suggestions depend on another option | Custom provider using `CompletionContext` | Can inspect the current option and already-entered buffer |

Do not write a custom provider if a built-in provider already satisfies your needs. Custom providers should be used when the suggestion list depends on business data, the current user, application state, or another option.

## Writing a Custom Provider with `CompletionContext`

`CompletionContext` exposes useful methods such as:

- `getWords()`: words in the buffer, excluding the command name parts.
- `getWordIndex()`: index of the word containing the cursor.
- `getPosition()`: cursor position inside the current word.
- `currentWord()`: entire current word, or `null` if the cursor is after the last word.
- `currentWordUpToCursor()`: portion of the current word up to the cursor position.
- `getCommandOption()`: option associated with the completion position, if any.
- `getCommand()`: current command, if already identified.

Example provider suggesting environment names:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Bean
CompletionProvider environmentCompletionProvider() {
    return context -> {
        String current = context.currentWordUpToCursor();

        return List.of("development", "staging", "production").stream()
                .filter(value -> current == null || value.startsWith(current))
                .map(value -> new CompletionProposal(value)
                        .description("Environment " + value))
                .toList();
    };
}
```

For suggestions depending on users or external data, query only the small amount of data needed. Do not call slow network APIs or query the entire data store every time the user presses `Tab`; completion must respond quickly so typing is not disrupted.

## Version Notes: 3.x vs. 4.x

Spring Shell 4 changes the completion model compared to 3.x:

| Spring Shell 3.x | Spring Shell 4.x |
| --- | --- |
| `FileValueProvider` | `FileNameCompletionProvider` |
| `EnumValueProvider` | `EnumCompletionProvider` |
| `ValueProvider` attached individually on `@ShellOption` | `CompletionProvider` attached at command level via `@Command(completionProvider = "...")` |
| Per-option completion | Completion centralized at command level, able to inspect cross-option context |
| `@ShellOption(valueProvider = ...)` and `@OptionValues` in 3.x models | Completion moved to command-level provider; `@OptionValues` removed |

In 3.x, option completion was typically declared per option using `ValueProvider` or `CompletionResolver`. In 4.x, providers are attached at the command level so they can be composed and produce multi-option dependent suggestions. Therefore, when migrating, do not merely rename `FileValueProvider` to `FileNameCompletionProvider`; reorganize provider registration and structure per command.

`DefaultCompletionProvider` appeared in 4.0.1 and provides suggestions for enum options as well as context-based option prefixing. If a command uses a custom provider, test both value suggestions and option name suggestions in your application's version.

## Security and Suggestion Quality

Completion can inadvertently disclose data if a provider returns overly broad lists. Apply these principles:

- Only suggest files or directories within paths the user is authorized to access.
- For business data, filter by the current user's permissions before creating proposals.
- Never place passwords, tokens, secrets, or sensitive personal data in proposals.
- Never treat a value's presence in completion as proof that the user is authorized to use it.
- Keep providers fast and avoid unbounded queries.
- Test paths with spaces, special characters, and relative/absolute paths.
- Handle missing or inaccessible filesystems by returning an empty list or appropriate error without crashing the shell loop.

In particular, `FileNameCompletionProvider` suggests based on the filesystem visible to the process. In server or container environments, consider whether listing file names could expose directory structures or internal data names.

## Testing Completion Providers

Test providers standalone first, then test them through the interactive shell.

| Case | What to verify |
| --- | --- |
| File provider with relative path | Suggestions match expected working directory |
| File provider with absolute path | Appropriate paths are suggested |
| Missing file or inaccessible directory | Does not break the shell; handled according to policy |
| Enum provider | Generates proposals for all expected enum values |
| Enum provider with prefix | Proposal values include the right option prefix |
| Composite provider | Results from member providers are combined |
| Option-routing provider | Files do not appear when completing an enum and vice versa |
| Proposal metadata | `value`, `displayText`, `description`, `category` are accurate |
| Quoting | Values with spaces are inserted and quoted properly |
| Bean registration | Provider name on `@Command` matches the actual bean |
| JLine integration | Pressing Tab in the shell yields the right suggestions and allows selecting a proposal |

Example testing the enum provider:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.EnumCompletionProvider;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void enumProviderOffersEveryReportFormat() {
    CompletionProvider provider =
            new EnumCompletionProvider(ReportFormat.class);

    CompletionContext context = new CompletionContext(
            List.of("--format"), 0, 0, null, null);

    List<CompletionProposal> proposals = provider.apply(context);

    assertThat(proposals)
            .extracting(CompletionProposal::value)
            .contains("CSV", "JSON", "XML");
}
```

The `CompletionContext` constructor accepts a word list, word index, cursor position, command, and option. In provider unit tests, construct contexts matching the scenario under test. For `FileNameCompletionProvider`, use a dedicated test directory with a few sample files and folders so test outputs remain deterministic.

## Common Errors

| Error | Consequence | Resolution |
| --- | --- | --- |
| Using `FileValueProvider` in 4.x | Legacy API no longer exists | Use `FileNameCompletionProvider` |
| Using `EnumValueProvider` in 4.x | Legacy API no longer exists | Use `EnumCompletionProvider` |
| Attaching provider to each `@Option` the old way | Does not match the 4.x command-level completion model | Register a bean and reference it via `@Command(completionProvider = ...)` |
| Forgetting to register provider as a bean | Spring Shell cannot find the provider name | Create the bean and check the referenced name |
| Composite does not distinguish current option | Suggestions from multiple sources mix together | Use `CompletionContext` to route providers |
| Suggesting overly large datasets | Pressing Tab becomes slow and hard to pick from | Filter by prefix, limit result counts |
| Suggesting data without permission checks | May expose file names or resource identifiers | Filter by permissions before building proposals |
| Believing completion replaces validation | Users can still enter other values | Re-validate in the command/application service |
| Setting `dontQuote(true)` arbitrarily | Values with spaces may be split into multiple tokens | Disable quoting only when the value is genuinely safe |

## Workflow for Implementing Command Completion

1. Identify each option needing suggestions: file, enum, preset, or dynamic data.
2. Use `FileNameCompletionProvider` for local file paths and `EnumCompletionProvider` for enums.
3. Create a provider bean and attach its bean name to `@Command(completionProvider = ...)`.
4. If the command needs multiple sources, use `CompositeCompletionProvider`.
5. Inspect `CompletionContext` so each provider acts only on its intended option.
6. Create `CompletionProposal` instances with valid insertion values and clear metadata.
7. Test the provider independently, along with access controls, quoting, and the Tab experience in JLine.

When used properly, these three providers let a command suggest file paths, enum values, and multiple data sources in a unified experience. Placing the provider at the command level helps Spring Shell understand the full input context, while `CompositeCompletionProvider` allows assembling specialized suggestion sources while keeping each one focused on a single kind of data.

## References

- [Command Completion – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/commands/completion.html)
- [CompletionProvider API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html)
- [FileNameCompletionProvider API – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/FileNameCompletionProvider.html)
- [EnumCompletionProvider API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/EnumCompletionProvider.html)
- [CompositeCompletionProvider API – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompositeCompletionProvider.html)
- [CompletionContext API – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionContext.html)
- [CompletionProposal API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProposal.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
