# CompletionContext and CompletionProposal by API Version

When a user presses Tab in an interactive Spring Shell session, the shell needs to know where the cursor is in the command line and which command is being typed. From that context, the completion provider generates proposals for the user to choose from. The two central types in this process are `CompletionContext` and `CompletionProposal`.

`CompletionContext` describes the incomplete command line at the cursor position. `CompletionProposal` describes a choice that can be inserted into the command line, along with presentation details such as a label, description, or category. Both types exist in Spring Shell 3.x and 4.x, but their packages, some accessors, and how providers are attached have changed significantly.

## Completion Processing Flow

Completion does not execute the command. It only helps the user complete a command name, option name, or parameter value before pressing Enter.

```mermaid
flowchart TD
    A[User types a partial command] --> B[Presses Tab]
    B --> C[Shell reads buffer and cursor position]
    C --> D[Creates CompletionContext]
    D --> E[CompletionProvider / resolver]
    E --> F[Reads context and fetches suggestion data]
    F --> G[Builds List of CompletionProposal]
    G --> H[Shell/JLine displays options]
    H --> I[User selects a proposal]
    I --> J[Value is inserted into buffer]
    J --> K[User continues typing or presses Enter]
```

For example, the user is typing:

```text
shell:>deploy --environment st
```

The provider can recognize that the cursor is at the value of the `--environment` option and return the choices `staging` and `staging-eu`. When the user chooses `staging`, the shell inserts that value into the buffer. The `deploy` command only executes when the user presses Enter.

## What Information Does CompletionContext Contain?

`CompletionContext` represents the buffer at the moment completion is requested. It contains not only the typed string but also the cursor position. As a result, a provider can distinguish whether the user is completing an option name, an option value, or a positional argument.

Key fields include:

| Element | Meaning |
|---|---|
| `words` | Words in the buffer, excluding the command name |
| `wordIndex` | Index of the word where the cursor is located |
| `position` | Cursor position inside the current word |
| Current command | The resolved command, if available |
| Current option | The option for which the user is entering a value, if available |
| `currentWord()` | Entire word containing the cursor; may return `null` if the cursor is after the last word |
| `currentWordUpToCursor()` | Portion of the word from the start of the word up to the cursor position |
| `upToCursor()` | Portion of the buffer from the start of the line up to the cursor position |
| `drop(n)` | Creates a new context as if the first `n` words in the words list were skipped |

`words` does not include the command name. This is helpful when a provider processes tokens after the command without having to strip the command name itself. The command and option fields may have no value when the user is completing at the start of the line or at a position not yet resolved by the parser; check for `null` before accessing them.

In the 4.x API, both `currentWord()` and `currentWordUpToCursor()` can return `null` when the cursor is after the last word. A provider should treat this case as an empty prefix or return an empty list, depending on the suggestion goal.

## Spring Shell 3.4.x API

In Spring Shell 3.4.3, `CompletionContext` and `CompletionProposal` reside in the `org.springframework.shell` package:

```java
import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
```

The main accessors on `CompletionContext` are:

```java
List<String> words = context.getWords();
int wordIndex = context.getWordIndex();
int position = context.getPosition();
CommandRegistration registration = context.getCommandRegistration();
CommandOption option = context.getCommandOption();

String currentWord = context.currentWord();
String typedPrefix = context.currentWordUpToCursor();
String bufferPrefix = context.upToCursor();
CompletionContext remaining = context.drop(1);
```

`getCommandRegistration()` provides the registration being processed; `getCommandOption()` provides the option associated with the completion position. In 3.x, `CommandOption` is an interface with JavaBean-style accessors such as `getLongNames()`, `getShortNames()`, `getCompletion()`, and `getType()`.

Example checking the current option:

```java
CommandOption option = context.getCommandOption();
if (option != null) {
    String[] longNames = option.getLongNames();
    // Use the option name to choose the set of values to suggest.
}
```

In 3.x, `CompletionContext` has a constructor taking `words`, `wordIndex`, `position`, `CommandRegistration`, and `CommandOption`. This constructor is useful when writing unit tests for a provider without launching a terminal.

## Spring Shell 4.0.x API

In Spring Shell 4.0.4, both classes move to the `org.springframework.shell.core.command.completion` package:

```java
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
```

Buffer and cursor details keep a similar usage pattern, while the command accessor changes:

```java
List<String> words = context.getWords();
int wordIndex = context.getWordIndex();
int position = context.getPosition();
Command command = context.getCommand();
CommandOption option = context.getCommandOption();

String currentWord = context.currentWord();
String typedPrefix = context.currentWordUpToCursor();
String bufferPrefix = context.upToCursor();
CompletionContext remaining = context.drop(1);
```

An important difference is that `getCommand()` replaces `getCommandRegistration()`. `Command` and `CommandOption` can be `null`, so a provider needs to check before reading metadata.

In 4.x, `CommandOption` is a record, and its accessors use component names such as `longName()`, `shortName()`, `description()`, `value()`, and `type()`:

```java
CommandOption option = context.getCommandOption();
if (option != null && "environment".equals(option.longName())) {
    String currentValue = option.value();
}
```

`value()` is the runtime value bound to the option in the context; it may not yet be present when the user has just started typing the option. Do not assume every completion invocation has a fully resolved command or option.

## Comparing CompletionContext Between 3.x and 4.x

| Item | Spring Shell 3.4.x | Spring Shell 4.0.x |
|---|---|---|
| Package | `org.springframework.shell` | `org.springframework.shell.core.command.completion` |
| Command class | `CommandRegistration` | `Command` |
| Get command | `getCommandRegistration()` | `getCommand()` |
| Get option | `getCommandOption()` | `getCommandOption()` |
| Get word list | `getWords()` | `getWords()` |
| Word index | `getWordIndex()` | `getWordIndex()` |
| Cursor position in word | `getPosition()` | `getPosition()` |
| Current word | `currentWord()` | `currentWord()` |
| Typed portion up to cursor | `currentWordUpToCursor()` | `currentWordUpToCursor()` |
| Buffer up to cursor | `upToCursor()` | `upToCursor()` |
| Skip leading words | `drop(int)` | `drop(int)` |

When upgrading, you must update both imports and the command accessor. Changing only the package while keeping `getCommandRegistration()` will not compile in 4.x.

## CompletionProposal Represents a Suggestion

`CompletionProposal` holds the value to be inserted into the buffer and metadata helping the shell present the suggestion. The basic constructor accepts a string:

```java
CompletionProposal proposal = new CompletionProposal("staging");
```

Key properties:

| Property | Role |
|---|---|
| `value` | Completion string inserted into the command line |
| `displayText` | Label displayed to the user; may differ from `value` |
| `description` | Short description of the choice |
| `category` | Group or category of the choice |
| `complete` | Completion status flag for the proposal |
| `dontQuote` | Flag requesting not to automatically quote the value |

Example creating a proposal with readable presentation:

```java
CompletionProposal proposal = new CompletionProposal("--environment=staging")
        .displayText("staging")
        .description("Pre-release testing environment")
        .category("Environment");
```

The user sees `staging` and the description, while the string inserted into the buffer is `--environment=staging`. This separates display content from actual syntax.

`dontQuote` is useful when a value must be kept as-is without the shell wrapping it in quotes. Enable this flag only after understanding the parser's quoting rules and confirming the value truly does not need quoting. For paths or names containing spaces, verify insertion behavior to avoid producing an invalid command line.

The API also provides `complete()` and `complete(boolean)` to read/set the proposal's completion flag. The Javadoc lists this flag without fully describing every UI effect across individual line readers. Unless specifically required, keep the default; when toggling this flag, test Tab behavior with the application's actual shell/JLine configuration.

## CompletionProposal in 3.x and 4.x

The properties of `CompletionProposal` remain largely unchanged between the two version lines, though the package changed:

| Item | Spring Shell 3.4.x | Spring Shell 4.0.x |
|---|---|---|
| Package | `org.springframework.shell.CompletionProposal` | `org.springframework.shell.core.command.completion.CompletionProposal` |
| Create proposal | `new CompletionProposal(value)` | `new CompletionProposal(value)` |
| Inserted value | `value()` / `value(String)` | `value()` / `value(String)` |
| Display label | `displayText()` / `displayText(String)` | `displayText()` / `displayText(String)` |
| Description | `description()` / `description(String)` | `description()` / `description(String)` |
| Category | `category()` / `category(String)` | `category()` / `category(String)` |
| Complete flag | `complete()` / `complete(boolean)` | `complete()` / `complete(boolean)` |
| Do not auto-quote | `dontQuote()` / `dontQuote(boolean)` | `dontQuote()` / `dontQuote(boolean)` |

When migrating code, updating the `CompletionProposal` import is usually sufficient. However, you should still inspect where proposals are created to ensure `value` strings match the new provider mechanism and 4.x parser syntax.

## Spring Shell 3.x: Ways to Provide Proposals

In 3.x, completion is organized at multiple levels. The documentation describes three main approaches: shared resolvers, per-option completion in programmatic registration, and `ValueProvider` for legacy annotations.

### Shared CompletionResolver

`CompletionResolver` is an interface extending `CompletionProvider`, used for general-purpose resolvers that can apply across multiple commands. A resolver accepts a `CompletionContext` and returns a `List<CompletionProposal>`.

```java
import java.util.List;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.completion.CompletionResolver;
import org.springframework.stereotype.Component;

@Component
class EnvironmentCompletionResolver implements CompletionResolver {

    @Override
    public List<CompletionProposal> apply(CompletionContext context) {
        return List.of("dev", "staging", "production").stream()
                .map(value -> new CompletionProposal(value)
                        .category("Environment"))
                .toList();
    }
}
```

A bean-based resolver fits when a suggestion policy applies in multiple places. If a resolver should only affect a specific option or command, check context metadata before returning proposals so choices do not leak to other commands.

### Per-Option Completion in CommandRegistration

For commands registered with the builder, completion can be configured directly on an option:

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("deploy")
        .withOption()
            .longNames("environment")
            .completion(context -> List.of("dev", "staging", "production").stream()
                    .map(CompletionProposal::new)
                    .toList())
            .and()
        .build();
```

In this model, the completion function is attached directly to the option. This is a straightforward choice when the suggestion list depends only on the option being completed.

### ValueProvider with Legacy Annotations

In the legacy annotation model, `ValueProvider` supplies values for `@ShellOption(valueProvider = ...)`. The provider must be registered as a bean:

```java
import java.util.List;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.standard.ValueProvider;
import org.springframework.stereotype.Component;

@Component
class EnvironmentValueProvider implements ValueProvider {

    @Override
    public List<CompletionProposal> complete(CompletionContext context) {
        return List.of("dev", "staging", "production").stream()
                .map(CompletionProposal::new)
                .toList();
    }
}
```

Then attach the provider to the legacy option:

```java
@ShellMethod(value = "Deploy the application", key = "deploy")
public String deploy(
        @ShellOption(valueProvider = EnvironmentValueProvider.class)
        String environment) {
    return "Deploy to " + environment;
}
```

`ValueProvider` is part of the legacy annotation mechanism. The newer `@Command`/`@Option` annotation model in 3.4.x has no corresponding `valueProvider` attribute on `@Option`. If a command uses the new model and needs custom completion, use `CommandRegistration` or an appropriate resolver instead of adding legacy attributes to `@Option`.

## Spring Shell 4.x: Command-Level CompletionProvider

Spring Shell 4.x centralizes completion at the command level. `CompletionProvider` is a functional interface equivalent to `Function<CompletionContext, List<CompletionProposal>>`; it can be implemented with a class or a lambda.

Register the provider as a bean and reference the bean name from `@Command(completionProvider = "...")`:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.CompletionProposal;

@Configuration
class CompletionConfiguration {

    @Bean("environmentCompletionProvider")
    CompletionProvider environmentCompletionProvider() {
        return context -> List.of("dev", "staging", "production").stream()
                .map(value -> new CompletionProposal("--environment=" + value)
                        .displayText(value)
                        .description("Environment " + value)
                        .category("Environment"))
                .toList();
    }
}
```

Command referencing the provider:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class DeploymentCommands {

    @Command(
            name = "deploy",
            description = "Deploy the application",
            completionProvider = "environmentCompletionProvider"
    )
    public String deploy(
            @Option(longName = "environment") String environment) {
        return "Deploy to " + environment;
    }
}
```

With this approach, the provider is responsible for returning appropriate proposals for the command. In the programmatic model, a provider can be attached directly via `Command.Builder.completionProvider(...)`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Bean
Command deployCommand(CompletionProvider environmentCompletionProvider) {
    return Command.builder()
            .name("deploy")
            .completionProvider(environmentCompletionProvider)
            .execute(context -> "Deployment request received")
            .build();
}
```

## Cross-Option Completion in 4.x

One benefit of a command-level provider is the ability to inspect multiple options at once. For example, the list of recipient names can depend on the selected gender:

- If `--gender FEMALE`, suggest `Alice` and `Eve`.
- If `--gender MALE`, suggest `Bob` and `Charlie`.

The provider can inspect the option currently being completed via `getCommandOption()` and read the words typed before the cursor via `getWords()`:

```java
import java.util.List;

import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;

class HelloCompletionProvider implements CompletionProvider {

    @Override
    public List<CompletionProposal> apply(CompletionContext context) {
        CommandOption option = context.getCommandOption();
        if (option == null || option.longName() == null) {
            return List.of();
        }

        if ("gender".equals(option.longName())) {
            return List.of("MALE", "FEMALE").stream()
                    .map(value -> new CompletionProposal("--gender=" + value)
                            .displayText(value)
                            .category("Gender"))
                    .toList();
        }

        if ("name".equals(option.longName())) {
            String gender = previousOptionValue(context, "gender");
            List<String> names = "FEMALE".equalsIgnoreCase(gender)
                    ? List.of("Alice", "Eve")
                    : List.of("Bob", "Charlie");

            return names.stream()
                    .map(value -> new CompletionProposal("--name=" + value)
                            .displayText(value)
                            .description("Suggested name")
                            .category("Name"))
                    .toList();
        }

        return List.of();
    }

    private String previousOptionValue(CompletionContext context, String optionName) {
        List<String> words = context.getWords();
        int end = Math.min(context.getWordIndex(), words.size());
        String option = "--" + optionName;

        for (int i = 0; i < end; i++) {
            String word = words.get(i);
            if (word.startsWith(option + "=")) {
                return word.substring((option + "=").length());
            }
            if (word.equals(option) && i + 1 < end) {
                return words.get(i + 1);
            }
        }
        return null;
    }
}
```

The `previousOptionValue()` helper only illustrates how to read an option typed before the cursor position from context tokens. If the application supports aliases, short option names, multiple quoting styles, or special syntax, extend the helper according to the actual parser or use `CommandOption` metadata when available.

The provider returns the full token such as `--name=Alice`, while `displayText` shows only `Alice`. This lets users choose a concise value while the shell still inserts valid option syntax.

## Built-in Providers in 4.x

Spring Shell 4.x provides several reusable providers:

| Provider | Purpose |
|---|---|
| `DefaultCompletionProvider` | Suggests enum options and option names matching the prefix in context |
| `EnumCompletionProvider` | Suggests constants of an enum; can prepend a prefix for `key=value` format |
| `FileNameCompletionProvider` | Suggests file and directory names from the working directory |
| `CompositeCompletionProvider` | Combines multiple providers into one provider |

Example combining an enum provider and a custom provider:

```java
import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.EnumCompletionProvider;

@Bean("helloCompletionProvider")
CompletionProvider helloCompletionProvider() {
    CompletionProvider genderProvider =
            new EnumCompletionProvider(Gender.class, "--gender");

    CompletionProvider nameProvider = context -> List.of(
            new CompletionProposal("--name=Bob"),
            new CompletionProposal("--name=Alice")
    );

    return new CompositeCompletionProvider(nameProvider, genderProvider);
}
```

`EnumCompletionProvider` is useful when an option takes an enum and you do not want to manually write out the value list. `FileNameCompletionProvider` fits file path options. `CompositeCompletionProvider` lets you combine independent suggestion sources.

## Comparing 3.x and 4.x Completion Models

| Item | Spring Shell 3.4.x | Spring Shell 4.0.x |
|---|---|---|
| Context/Proposal package | `org.springframework.shell` | `org.springframework.shell.core.command.completion` |
| Provider package | `org.springframework.shell.completion` | `org.springframework.shell.core.command.completion` |
| Main providers | `CompletionProvider`, `CompletionResolver` | `CompletionProvider` |
| Programmatic per-option completion | `CommandRegistration.OptionSpec.completion(...)` | Command-level provider |
| Legacy annotations | `@ShellOption(valueProvider = ...)` with `ValueProvider` | Removed |
| New annotation model | `@Command`/`@Option`; no dedicated completion provider attribute on `@Option` | `@Command(completionProvider = "beanName")` |
| Programmatic command | `CommandRegistration` | `Command.Builder.completionProvider(...)` |
| Cross-option completion | Limited because completion is attached per option | Command-level provider can inspect other entered options |
| Enum/file providers | `EnumValueProvider`, `FileValueProvider` | `EnumCompletionProvider`, `FileNameCompletionProvider` |

The v4 migration guide explicitly notes that 3.x completion was isolated per option, making it difficult when one proposal depended on another option. In 4.x, completion is centralized at the command level so providers can inspect the full context and produce cross-option proposals.

## Interactive Completion vs. OS Shell Completion

Do not confuse completion inside a Spring Shell session with operating system shell completion:

- **Interactive completion:** the user is at the Spring Shell prompt and presses Tab. Spring Shell/JLine creates a `CompletionContext`, invokes the provider, and displays `CompletionProposal` items.
- **Command-line completion:** the user is in Bash or an OS shell and wants that shell to suggest program names/arguments before the application is launched. This mechanism requires integration scripts for the OS shell.

Spring Shell 3.4.1 documentation notes command-line completion support for Bash through the built-in `completion` command. In the v4 migration guide, the `completion` command has been removed; configuring completion for Bash, Zsh, or other shells is handled by the project maintainers according to the target shell. `CompletionContext` and `CompletionProposal` primarily serve interactive suggestion flows inside the application.

## Designing Fast and Safe Providers

A provider may be called repeatedly as the user moves the cursor or presses Tab consecutively. Therefore, design it as a lightweight, repeatable function:

1. **Read context, do not mutate context.** Use `getWords()`, `currentWordUpToCursor()`, and option metadata to decide proposals.
2. **Filter by prefix.** Only return values starting with what the user has typed, avoiding overly long lists.
3. **Limit result counts.** If there are thousands of resources, return a suitable top subset instead of loading everything.
4. **Avoid slow queries on every Tab press.** Do not make multiple network API calls or heavy database queries inside a provider; use caches or time-bounded services.
5. **Do not mutate business state.** Providers only suggest values; they must not connect, log in, create resources, or execute commands.
6. **Do not leak sensitive data.** Only suggest values that the current user is permitted to see.
7. **Return an empty list when context is insufficient.** If the environment or current command/option is unknown, do not guess data.
8. **Keep `value` valid.** The inserted value must use syntax the parser accepts, even if `displayText` is shorter.

Completion does not replace validation or authorization. A value may appear in suggestions and still need re-validation when the command executes, because data can change between suggestion time and the moment the user presses Enter.

## Testing CompletionContext and CompletionProposal

Test the provider independently of the terminal first, then run integration tests with the shell:

| Case | What to verify |
|---|---|
| Empty buffer | Provider throws no errors and returns a reasonable or empty list |
| User types a partial prefix | Only matching proposals are returned |
| Cursor in the middle of a word | Provider uses `currentWordUpToCursor()` rather than assuming the cursor is always at the end |
| Cursor after the last word | Handles `currentWord() == null` |
| Completing an option | `getCommandOption()` is null-checked and the option is identified accurately |
| Dependent option already entered | Provider uses values before the cursor to filter proposals |
| Value contains spaces | Proposal is quoted/escaped properly for the parser |
| Value contains `=` or hyphens | `value` string is inserted cleanly without being misread as another option |
| No matching data | Returns an empty list without throwing exceptions |
| Data or permissions change | Provider does not expose data the user is not allowed to see |

### Unit Testing the Provider

Unit tests can instantiate `CompletionContext` directly. The 3.x constructor takes `CommandRegistration`; the 4.x constructor takes `Command`. Use the constructor and option type matching the version under test.

With Spring Shell 4.x, you can verify provider output directly:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Test
void suggestsEnvironmentValues() {
    CompletionProvider provider = context -> List.of(
            new CompletionProposal("--environment=staging"));

    CommandOption option = CommandOption.with()
            .longName("environment")
            .type(String.class)
            .build();

    CompletionContext context = new CompletionContext(
            List.of("--environment=st"),
            0,
            16,
            null,
            option);

    List<CompletionProposal> proposals = provider.apply(context);

    assertThat(proposals)
            .extracting(CompletionProposal::value)
            .contains("--environment=staging");
}
```

This example shows how to verify proposal data without creating a terminal. In real tests, align `wordIndex` and `position` with the simulated buffer; if the provider reads command metadata, pass the corresponding `Command` as well.

### Integration Testing in the Shell

Unit tests do not verify whether JLine displays and inserts candidates properly. Maintain integration tests for critical flows:

1. Type a command and press Tab at the command name position.
2. Type `--environment=` and press Tab to view environment values.
3. Select an environment, then complete `--resource=` and confirm only resources belonging to that environment appear.
4. Select a proposal containing spaces or special characters and confirm the parser receives the correct value after insertion.
5. Verify that completion does not invoke the target command and causes no business state changes.

## Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `getCommandRegistration()` fails to compile in 4.x | API changed to `getCommand()` | Update accessor and import 4.x packages |
| `CompletionContext` or `CompletionProposal` not found | Using 3.x package in a 4.x project or vice versa | Check version and namespace |
| Provider is not invoked | Bean not registered or not attached to command/option | Check `completionProvider` bean name or registration configuration |
| `getCommandOption()` returns null | Cursor is not on an option value or parser has not resolved the option | Check for null and also handle command-level completion |
| Suggestion does not replace the right token | `value` does not match expected parser syntax | Return the full token to insert; configure `displayText` separately |
| Value with spaces is inserted incorrectly | Incompatible quoting/escaping | Check `dontQuote` and parser behavior; do not disable quoting unnecessarily |
| Cross-option completion fails in 3.x | 3.x attaches providers per option | Use a resolver or move to a command-level provider in 4.x |
| Provider slows down the terminal | Heavy data query on every Tab press | Cache, limit results, and optimize queries |
| `@ShellOption(valueProvider=...)` no longer compiles | Running Spring Shell 4.x | Migrate to `@Command(completionProvider=...)` and `CompletionProvider` |
| `EnumValueProvider` does not exist | Built-in provider renamed in 4.x | Use `EnumCompletionProvider` |

## Completion Implementation Workflow

When adding completion to a command, follow this sequence:

1. Identify the Spring Shell version and command model in use.
2. Decide whether completion applies at the command level or only to a single option.
3. Read `CompletionContext` to determine the current word, cursor position, command, and option.
4. Create `CompletionProposal` instances with syntactically valid `value`; add display text and description if needed.
5. Attach the provider via the version's API: resolver/option completion/`ValueProvider` in 3.x or command-level `CompletionProvider` in 4.x.
6. Keep the provider fast, free of side effects, and restricted to data the user is allowed to see.
7. Write unit tests for prefixes, cursor positions, dependent options, and empty-result cases.
8. Test Tab behavior in the shell to confirm suggestions are displayed and inserted properly.

Separating context, provider, and proposal lets suggestion logic be tested independently of the terminal. At the same time, tracking the exact API for your version avoids errors caused by packages, getters, or registration models that changed between Spring Shell 3.x and 4.x.

## References

- [Spring Shell 3.4.1 — Completion](https://docs.spring.io/spring-shell/reference/completion.html): interactive completion flow, global resolvers, per-option completion, and Bash completion.
- [Spring Shell 3.4.3 API — CompletionContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/CompletionContext.html): words, cursor position, registration, and option.
- [Spring Shell 3.4.3 API — CompletionProposal](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/CompletionProposal.html): proposal value and metadata.
- [Spring Shell 3.4.3 API — CompletionProvider](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/completion/CompletionProvider.html): 3.x provider contract.
- [Spring Shell 3.4.3 API — CompletionResolver](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/completion/CompletionResolver.html): shared resolver.
- [Spring Shell 3.4.3 API — ValueProvider](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/ValueProvider.html): provider for legacy annotations.
- [Spring Shell 4.0.4 — Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html): command-level provider, annotation and programmatic configuration.
- [Spring Shell 4.0.4 API — CompletionContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionContext.html): context for the buffer and current command.
- [Spring Shell 4.0.4 API — CompletionProposal](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProposal.html): value, display text, description, category, and completion flags.
- [Spring Shell 4.0.4 API — CompletionProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html): functional interface taking context and returning a list of proposals.
- [Spring Shell 4.0.4 API — Command annotation](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html): `completionProvider` attribute.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): shift from per-option completion in 3.x to command-level providers in 4.x; removal of `ValueProvider` and legacy Bash completion generator command.
