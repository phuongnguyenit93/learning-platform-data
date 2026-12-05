# Suggestions Based on Other Options and Session State

Autocompletion is most helpful when suggestions adapt to what the user has already entered. For example, when the user chooses the `prod` environment, the deployment command should only suggest regions belonging to production. If the user has not yet entered the `--environment` option, the application can use the environment currently selected in the shell session.

Spring Shell 4.x allows building this kind of suggestion using `CompletionProvider`. The provider receives a `CompletionContext`, inspects the already-entered tokens, and identifies the current option; at the same time, it can be defined as a Spring bean to inject services that read session state or business data.

This lesson uses the declarative API model of Spring Shell 4.x. The focus is combining three information sources: previously entered options, the token currently being completed, and the current application state.

The Tab examples in this article apply to the JLine-based interactive shell. Command-line completion in the OS shell is a separate integration flow depending on the OS shell and its completion mechanism.

## 1. When Are Context-Dependent Suggestions Needed?

Static suggestions work well when the value set is always identical. For example, a `--format` option can suggest `json`, `csv`, and `yaml` regardless of how the command is called.

Context-dependent suggestions are appropriate when valid values change based on another choice or current state:

| Context | Suggestion that needs to change |
|---|---|
| `--environment=prod` | Only suggest regions belonging to production |
| `--project=alpha` | Only suggest branches of project alpha |
| Workspace selected in session | Suggest resources belonging to that workspace |
| Logged in with a restricted-permission account | Only suggest resources the account is allowed to access |
| Cluster selected | Suggest namespaces belonging to the selected cluster |
| No environment selected yet | Use the session default environment or require selecting an environment first |

For example, the user types:

```text
deploy --environment=prod --region=<Tab>
```

If the `prod` environment has regions `us-east-1` and `eu-central-1`, the provider can suggest exactly those two values. When the user switches to `staging`, the list updates accordingly.

Suggestions only assist data discovery. The command must still re-validate the value at execution time, because state or access permissions may change after the user picks a suggestion.

## 2. What Information Does CompletionContext Provide?

`CompletionProvider` receives a `CompletionContext` object. This object describes the cursor position and the text the user is typing when pressing Tab.

Commonly used members:

| API | Purpose |
|---|---|
| `getWords()` | List of tokens in the buffer, excluding the command name |
| `getWordIndex()` | Index of the current token in the list |
| `getPosition()` | Cursor position inside the current token |
| `currentWord()` | Entire token at the cursor position; may be `null` if the cursor is after the last token |
| `currentWordUpToCursor()` | Portion of the token from the start up to the cursor position |
| `getCommandOption()` | Option currently being completed, if any |
| `getCommand()` | Current command, if any |
| `drop(int)` | Creates a new context after skipping leading tokens |

Crucially, `getWords()` holds the raw tokens the user entered, not an object containing all bound Java parameters. To find out what value `--environment` has, the provider must scan tokens before the cursor position and interpret the option syntax.

Example buffer:

```text
deploy --environment=prod --region=us
```

When the cursor is on `--region=us`, the provider can:

1. Read `getCommandOption()` to see that the current option is `region`.
2. Read `getWords()` to find the previously entered `environment` option.
3. Read `currentWordUpToCursor()` to see the user has typed the prefix `us`.
4. Fetch the region list corresponding to the `prod` environment.
5. Return only suggestions matching the `us` prefix.

`CompletionContext` is designed for the current Tab press. Do not assume it is a snapshot of every value already bound to the command method.

## 3. Declaring CompletionProvider for a Command

In the annotation model, `@Command` has a `completionProvider` attribute. This attribute takes the name of the bean supplying suggestions.

Example:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DeploymentCommands {

    private final DeploymentSession session;

    public DeploymentCommands(DeploymentSession session) {
        this.session = session;
    }

    @Command(
        name = "environment use",
        description = "Select deployment environment"
    )
    public String useEnvironment(
            @Option(longName = "name", required = true)
            String name) {
        session.selectEnvironment(name);
        return "Selected environment: " + name;
    }

    @Command(
        name = "deploy",
        description = "Deploy the application",
        completionProvider = "deployCompletionProvider"
    )
    public String deploy(
            @Option(longName = "environment")
            String environment,
            @Option(longName = "region")
            String region) {

        String selectedEnvironment = environment != null
            ? environment
            : session.selectedEnvironment();

        if (selectedEnvironment == null || selectedEnvironment.isBlank()) {
            throw new IllegalStateException("Please select an environment before deploying");
        }

        return "Deploying to "
            + selectedEnvironment + "/" + region;
    }
}
```

`@Command` references the bean named `deployCompletionProvider`. That bean will be declared in Spring configuration and receive required services through dependency injection.

In this example, the `environment use` command updates the currently selected environment in the session. The `deploy` command can accept `--environment` explicitly or fall back to the previously selected session environment.

## 4. Reading Option Values Entered Before the Cursor

The provider needs to find the value of `--environment` in the buffer. Spring Shell provides tokens via `CompletionContext.getWords()`, so you can write a small helper to parse two common option forms:

```text
--environment=prod
--environment prod
```

Example helper:

```java
import java.util.List;

import org.springframework.shell.core.command.completion.CompletionContext;

private static String optionValueBeforeCursor(
        CompletionContext context,
        String optionName) {

    List<String> words = context.getWords();
    int end = Math.max(
        0,
        Math.min(context.getWordIndex(), words.size())
    );

    String option = "--" + optionName;
    String equalsPrefix = option + "=";

    // Scan backwards so the most recently entered value takes precedence.
    for (int i = end - 1; i >= 0; i--) {
        String word = words.get(i);

        if (word.startsWith(equalsPrefix)) {
            return word.substring(equalsPrefix.length());
        }

        if (word.equals(option) && i + 1 < end) {
            return words.get(i + 1);
        }
    }

    return null;
}
```

The helper scans only tokens preceding the current token. That way, if the user is typing `--region=`, the incomplete portion of the current option is not misread as an already-chosen value.

The helper above supports long option names. If the command also supports short options like `-e`, add recognition for that alias and test both forms. For options that can appear multiple times, the last occurrence wins in this helper; your application's repeated-option rule should be documented consistently.

## 5. Combining Other Options with Session State

Suppose the application has three environments:

| Environment | Region |
|---|---|
| `dev` | `local`, `eu-west-1` |
| `staging` | `eu-west-1`, `ap-southeast-1` |
| `prod` | `us-east-1`, `eu-central-1` |

The provider selects the environment in order:

1. If the user entered `--environment`, use that value.
2. If the option was not entered, use the environment selected in the session.
3. If neither is available, return no region suggestions.

A simple bean storing session state:

```java
import org.springframework.stereotype.Component;

@Component
public class DeploymentSession {

    private volatile String selectedEnvironment;

    public String selectedEnvironment() {
        return selectedEnvironment;
    }

    public void selectEnvironment(String environment) {
        this.selectedEnvironment = environment;
    }
}
```

A service supplying region data:

```java
import java.util.List;
import java.util.Locale;
import java.util.Map;

import org.springframework.stereotype.Component;

@Component
public class RegionCatalog {

    private final Map<String, List<String>> regionsByEnvironment = Map.of(
        "dev", List.of("local", "eu-west-1"),
        "staging", List.of("eu-west-1", "ap-southeast-1"),
        "prod", List.of("us-east-1", "eu-central-1")
    );

    public List<String> regionsFor(String environment) {
        if (environment == null || environment.isBlank()) {
            return List.of();
        }

        String key = environment.trim().toLowerCase(Locale.ROOT);
        return regionsByEnvironment.getOrDefault(key, List.of());
    }
}
```

In a real system, `RegionCatalog` might read deployment configuration, a repository, or an infrastructure management API. The provider should simply call a service responsible for providing the matching list.

## 6. Writing a Provider That Filters by Option and Typed Prefix

Here is the piece combining `CompletionContext`, `DeploymentSession`, and `RegionCatalog`:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Configuration
public class DeploymentCompletionConfiguration {

    @Bean("deployCompletionProvider")
    public CompletionProvider deployCompletionProvider(
            RegionCatalog regionCatalog,
            DeploymentSession session) {

        return context -> {
            CommandOption currentOption = context.getCommandOption();

            if (currentOption == null
                    || !"region".equals(currentOption.longName())) {
                return List.of();
            }

            String explicitEnvironment =
                optionValueBeforeCursor(context, "environment");
            String effectiveEnvironment = explicitEnvironment != null
                ? explicitEnvironment
                : session.selectedEnvironment();

            if (effectiveEnvironment == null || effectiveEnvironment.isBlank()) {
                return List.of();
            }

            String currentWord = context.currentWordUpToCursor();
            String prefix = valuePrefix(currentWord);

            boolean currentWordHasOptionName =
                currentWord != null
                    && currentWord.startsWith("--region=");

            return regionCatalog.regionsFor(effectiveEnvironment).stream()
                .filter(region -> region.startsWith(prefix))
                .map(region -> {
                    String proposalValue = currentWordHasOptionName
                        ? "--region=" + region
                        : region;

                    return new CompletionProposal(proposalValue)
                        .description("Region of " + effectiveEnvironment);
                })
                .toList();
        };
    }

    private static String optionValueBeforeCursor(
            CompletionContext context,
            String optionName) {

        List<String> words = context.getWords();
        int end = Math.max(
            0,
            Math.min(context.getWordIndex(), words.size())
        );

        String option = "--" + optionName;
        String equalsPrefix = option + "=";

        for (int i = end - 1; i >= 0; i--) {
            String word = words.get(i);

            if (word.startsWith(equalsPrefix)) {
                return word.substring(equalsPrefix.length());
            }

            if (word.equals(option) && i + 1 < end) {
                return words.get(i + 1);
            }
        }

        return null;
    }

    private static String valuePrefix(String currentWord) {
        if (currentWord == null) {
            return "";
        }

        int equalsIndex = currentWord.indexOf('=');
        return equalsIndex >= 0
            ? currentWord.substring(equalsIndex + 1)
            : currentWord;
    }
}
```

The provider performs four steps:

- Confirms that the option being completed is `region`.
- Reads `environment` from previously entered tokens; if absent, falls back to the environment in `DeploymentSession`.
- Extracts the prefix the user is typing to filter the region list.
- Returns `CompletionProposal` items containing the value to insert and a short description.

Example when the user has selected `prod` in the session:

```text
environment use --name=prod
deploy --region=<Tab>
```

Suggestions:

```text
--region=us-east-1
--region=eu-central-1
```

If the user specifies the environment directly in the command:

```text
deploy --environment=staging --region=<Tab>
```

the provider uses `staging` from the buffer, suggesting:

```text
--region=eu-west-1
--region=ap-southeast-1
```

If the user continues typing a prefix:

```text
deploy --environment=prod --region=us<Tab>
```

the provider returns only regions matching the `us` prefix.

This example demonstrates the `--region=value` option form. If your application needs to support completion when users write `--region value`, test how JLine replaces the current token in your version and adjust `CompletionProposal` accordingly. Do not assume both input styles insert suggestions identically without checking in a real terminal.

## 7. Using Session State Without Explicit Options

Not every command should require the user to repeat already-chosen context. A CLI can store the current workspace, project, environment, or account in a session-management service.

Example:

```text
workspace use --name=platform
project use --name=learning-api
deploy --region=<Tab>
```

If the current project belongs to the `staging` environment, the provider can pull the environment from session state and suggest the corresponding regions.

The precedence order should be clear:

| Source | When used |
|---|---|
| Current option in buffer | User explicitly overrides default state for this invocation |
| Session state | User omitted the option and previously selected a value |
| Configured default value | Application has a documented default |
| No value | Return an empty list or prompt to select the parent value first |

Never silently pick an undocumented default value. If a missing environment prevents accurate suggestions, return an empty list or instruct the user to pick an environment first.

### 7.1. Isolating State Across Multiple Users

The `DeploymentSession` example above is a Spring singleton, so state is shared within the same `ApplicationContext`. This fits a CLI running locally for a single user.

If the shell serves multiple users or concurrent sessions, do not store user-specific choices in a shared singleton. Store them per session ID, authenticated principal, or per-user context. Otherwise, one user may receive suggestions based on another user's workspace or project.

## 8. Combining Dynamic Providers with Built-in Providers

Spring Shell provides several built-in providers:

| Provider | Purpose |
|---|---|
| `EnumCompletionProvider` | Suggests enum values |
| `FileNameCompletionProvider` | Suggests file and directory names |
| `CompositeCompletionProvider` | Combines multiple providers |
| `DefaultCompletionProvider` | Provides default context-based option and enum suggestions |

If a command has both fixed enum values and state-dependent values, you can combine providers using `CompositeCompletionProvider`.

Example using the Spring Shell 4.x API:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.shell.core.command.completion.EnumCompletionProvider;

enum ExportFormat {
    CSV, JSON, YAML
}

@Configuration
class ExportCompletionConfiguration {

    @Bean
    CompletionProvider exportCompletionProvider() {
        CompletionProvider formatProvider =
            new EnumCompletionProvider(ExportFormat.class, "--format");

        CompletionProvider destinationProvider = context ->
            List.of(
                new CompletionProposal("--destination=local"),
                new CompletionProposal("--destination=remote")
            );

        return new CompositeCompletionProvider(
            formatProvider,
            destinationProvider
        );
    }
}
```

When composing multiple providers, avoid returning duplicate or conflicting suggestions. Dynamic providers can also be added to the same composite if each provider has a clear scope of responsibility.

## 9. CompletionProposal Metadata

`CompletionProposal` holds more than just the string inserted into the command line. It also supports metadata to make suggestions easier to understand in the UI.

| Property | Meaning |
|---|---|
| `value` | Text inserted into the command line |
| `displayText` | Text displayed in the suggestion list |
| `description` | Short description of the suggestion |
| `category` | Suggestion group |
| `dontQuote` | Controls skipping automatic quoting for the value |

Example:

```java
new CompletionProposal("--region=eu-central-1")
    .displayText("eu-central-1")
    .description("Production region in Europe")
    .category("Production");
```

The inserted value remains `--region=eu-central-1`, while the user sees the short region name and description. Metadata is especially useful when a list contains multiple resources with similar names.

If a value contains spaces or special characters, let the parser and quoting mechanism handle it according to the shell's rules. Set `dontQuote(true)` only when the application is certain the value can be inserted verbatim.

## 10. Using CompletionProvider with Command.Builder

The programmatic model also supports completion providers. Instead of specifying a bean name in `@Command`, you can pass the provider directly to the builder:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Configuration
class DeployCommandConfiguration {

    @Bean
    Command deployCommand(CompletionProvider deployCompletionProvider) {
        CommandOption environmentOption = CommandOption.with()
            .longName("environment")
            .type(String.class)
            .build();

        CommandOption regionOption = CommandOption.with()
            .longName("region")
            .type(String.class)
            .build();

        return Command.builder()
            .name("deploy")
            .description("Deploy the application")
            .options(environmentOption, regionOption)
            .completionProvider(deployCompletionProvider)
            .execute(context -> "Deploying...");
    }
}
```

This fits commands created via Java configuration or built dynamically. Proposal logic remains inside `CompletionProvider`, so the same provider can be reused across annotated and programmatic commands when the contract matches.

## 11. Performance, Security, and Consistency

Completion may be called repeatedly as the user presses Tab. Therefore, design the provider as a fast read operation:

**Avoid slow API calls on every Tab press.** If data is needed from an external system, use a service with a sensible timeout, short-lived cache, or synchronized local data. Do not make the terminal wait just to render suggestions.

**Do not mutate state inside a provider.** Completion only proposes values. Selecting an environment, project, or workspace must be performed by a command or another explicit action.

**Filter by access permissions.** Only suggest resources the current user is permitted to view and choose. Suggestions can otherwise leak internal project, namespace, or resource names.

**Read state from a single source of truth.** If the command uses `DeploymentSession` to determine the default environment, the provider should read from the same source. Avoid having one state in completion and another in the command handler.

**Re-validate at execution time.** A user might pick a suggestion and state could change before the command executes. The business service must re-verify that the resource still exists, is available, and the user has permission to use it.

**Handle unavailable data.** If the lookup service fails or there is no matching environment, return an empty list and log at an appropriate level. Never turn a lookup failure into fake suggestion entries.

## 12. Testing Context-Aware Providers

Test environment-selection and region-filtering rules separately, then run integration tests with the shell to confirm values are inserted properly.

A basic scenario table:

| Scenario | Expected result |
|---|---|
| Buffer has `--environment=prod` | Suggests regions of `prod` |
| Buffer has `--environment staging` | Suggests regions of `staging` |
| No environment option, but session selected `dev` | Suggests regions of `dev` |
| No option and session has no selected environment | No region suggestions |
| Typed `--region=us` | Only suggests values starting with `us` |
| Completing another option | Region provider returns an empty list |
| Environment does not exist | No suggestions |
| User lacks permission for a region | That region does not appear |

You can extract the option-reading helper into its own function and test it with buffers:

```text
--environment=prod --region=
--environment prod --region=
--environment=staging --region=eu
--environment=prod --region=us
```

Beyond unit tests, run the real shell and press Tab at each position. This confirms `CompletionContext`, `getCommandOption()`, and `CompletionProposal` contents cooperate properly with your version's parser/JLine.

## 13. Common Errors

**Using a static list for all states.** Users may receive regions that do not belong to the selected environment. Filter by entered options or session state.

**Misreading the current token as a completed option.** When the user is typing `--region=`, that token does not yet hold a complete value. Only scan tokens before `getWordIndex()` when looking up dependent options.

**Assuming CompletionContext holds bound Java parameters.** `getWords()` gives raw tokens in the buffer. The provider must interpret needed options from those tokens.

**Not checking the current option.** If the provider returns region suggestions while the user is completing another option, the output becomes noisy. Check `getCommandOption()` before creating proposals.

**Ignoring the prefix the user typed.** When the user enters `--region=us`, return only regions starting with `us` instead of the full list.

**Reading state from a singleton in a multi-user app.** One user's choice can affect another user's suggestions. Store state per session or principal.

**Performing business operations inside a provider.** Completion can be invoked many times. Providers should only read data and return proposals.

**Not checking permissions and data at execution time.** Suggestions are not authorization. The command must re-check before acting.

**Returning insertion strings in the wrong position/format.** With `--region=value`, the provider may need to return both option and value. With `--region value`, insertion behavior can differ. Verify in a real terminal.

## 14. Implementation Checklist

- [ ] Identified which option determines another option's suggestion list.
- [ ] Determined whether session state can serve as a default value.
- [ ] Attached `completionProvider` to `@Command` or `Command.Builder`.
- [ ] Registered the provider as a Spring bean if using annotations.
- [ ] Used `CompletionContext.getCommandOption()` to identify the current option.
- [ ] Used `getWords()` and `getWordIndex()` to read tokens before the cursor.
- [ ] Handled both `--option=value` and `--option value` if the CLI contract supports both.
- [ ] Used `currentWordUpToCursor()` to filter by prefix.
- [ ] Returned `CompletionProposal` items with syntactically valid insertion values.
- [ ] Scoped session state appropriately per user.
- [ ] Kept the provider fast, read-only, and free of side effects.
- [ ] Filtered resources by access permissions.
- [ ] Re-validated options and permissions in the command/service at execution time.
- [ ] Tested varied option orders, missing values, and session states.
- [ ] Tested pressing Tab in a real terminal to verify insertion behavior.

## 15. Official References

- [Spring Shell 4.x — Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html): declaring `CompletionProvider`, completion beans, built-in providers, and `CompositeCompletionProvider`.
- [Spring Shell 4.x API — CompletionContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionContext.html): `getWords()`, `getWordIndex()`, `getCommandOption()`, `currentWordUpToCursor()`, and buffer details.
- [Spring Shell 4.x API — CompletionProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html): contract accepting `CompletionContext` and returning a list of `CompletionProposal`.
- [Spring Shell 4.x API — CompletionProposal](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProposal.html): proposal value, display text, description, and metadata.
- [Spring Shell 4.x API — Command annotation](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html): `completionProvider` attribute linking a command to a bean.
- [Spring Shell 4.x API — Command.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.Builder.html): `completionProvider(...)` method in the programmatic model.

A good completion provider knows more than just which characters the user is currently typing. It also understands previously entered choices and the current application state. Read context from `CompletionContext`, fetch session data via an appropriate service, filter suggestions by permissions and prefix, and let the command re-validate before executing.
