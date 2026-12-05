# Configuring Value Suggestions for the 3.x Annotation Model

When a user types a command in Spring Shell, pressing the Tab key can display matching values for the current option or argument. For example, when typing `deploy --environment `, the shell can suggest `dev`, `staging`, and `production`; when typing `project show --name `, the shell can suggest names of active projects.

In the legacy annotation model of Spring Shell 3.x, value suggestions for a parameter are configured using `ValueProvider` and the `valueProvider` attribute of `@ShellOption`. The provider receives a `CompletionContext` and returns a list of `CompletionProposal` instances. Spring Shell calls the provider when the user requests completion in the interactive shell.

This lesson focuses on attaching a provider to a parameter, registering providers as Spring beans, using built-in providers for enums and files, building dynamic suggestions from application data, and testing the results. It also distinguishes value suggestions from validation, type conversion, and OS shell completion.

## 1. Value Suggestions Help Users Enter Correct Parameters

A command may accept values from a known set:

~~~text
deploy --environment staging
report export --format csv
project show --name inventory-api
~~~

If users must memorize every value, they may mistype an environment name, format, or resource. Completion reduces memorization by displaying choices suited to the current cursor position.

For example, when typing:

~~~text
shell:> deploy --environment <TAB>
~~~

the shell can suggest:

~~~text
dev
staging
production
~~~

When typing:

~~~text
shell:> report export --format <TAB>
~~~

the shell can suggest:

~~~text
csv
json
xml
~~~

Completion improves discoverability of commands and parameter values. It does not guarantee by itself that a chosen value is valid or that the user has permission to use it. Commands still require validation and business checks at execution time.

## 2. Completion Components in Spring Shell 3.x

In the legacy annotation model, key types belong to `org.springframework.shell` and `org.springframework.shell.standard`:

| Component | Package | Role |
|---|---|---|
| `ValueProvider` | `org.springframework.shell.standard` | Contract for generating parameter suggestions |
| `CompletionContext` | `org.springframework.shell` | Provides command-line context at the Tab position |
| `CompletionProposal` | `org.springframework.shell` | Represents a suggested value |
| `@ShellOption` | `org.springframework.shell.standard` | Attaches a provider to a parameter |
| `@ShellMethod` | `org.springframework.shell.standard` | Declares a command method |

The `ValueProvider` contract is minimal:

~~~java
public interface ValueProvider {

    List<CompletionProposal> complete(
            CompletionContext completionContext);
}
~~~

Spring Shell passes a `CompletionContext` to the `complete` method. The provider returns a list of `CompletionProposal` items corresponding to the position where the user is typing.

General processing flow:

~~~mermaid
flowchart TD
    A["User presses Tab"] --> B["Spring Shell creates CompletionContext"]
    B --> C["Identifies parameter and ValueProvider"]
    C --> D["Calls complete(context)"]
    D --> E["Provider creates CompletionProposal items"]
    E --> F["JLine displays choices"]
    F --> G["User selects or continues typing"]
    G --> H["Command receives value at execution"]
~~~

For annotation-declared commands, the provider is specified directly on `@ShellOption` for the parameter needing suggestions.

## 3. Attaching ValueProvider to @ShellOption

Suppose a deployment command takes an environment name:

~~~java
@ShellComponent
public class DeploymentCommands {

    @ShellMethod(value = "Deploy the application.", key = "deploy")
    public String deploy(
            @ShellOption(
                    value = "--environment",
                    valueProvider = EnvironmentValueProvider.class)
            String environment) {

        return "Deploying to " + environment;
    }
}
~~~

The `valueProvider` attribute accepts a class implementing `ValueProvider`. When the user completes the value for `--environment`, Spring Shell uses the declared provider to obtain the suggestion list.

A simple provider can return a fixed set of values:

~~~java
@Component
public class EnvironmentValueProvider implements ValueProvider {

    @Override
    public List<CompletionProposal> complete(
            CompletionContext completionContext) {

        return List.of(
                new CompletionProposal("dev"),
                new CompletionProposal("staging"),
                new CompletionProposal("production"));
    }
}
~~~

Main imports:

~~~java
import java.util.List;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.standard.ValueProvider;
import org.springframework.stereotype.Component;
~~~

A custom `ValueProvider` used with annotation-based commands must be a Spring bean. You can register it with `@Component` as shown or with `@Bean`; if using `@Bean`, ensure the bean type matches the class referenced in `valueProvider` and do not register duplicate beans of the same provider.

## 4. Using Built-in Providers for Enums and Files

Spring Shell 3.x provides several `ValueProvider` implementations for common data types.

### 4.1. EnumValueProvider

`EnumValueProvider` generates suggestions from enum constants. For example:

~~~java
public enum ReportFormat {
    CSV,
    JSON,
    XML
}
~~~

Declaring the command:

~~~java
@ShellComponent
public class ReportCommands {

    @ShellMethod(value = "Export a report.", key = "report export")
    public String export(
            @ShellOption(
                    value = "--format",
                    valueProvider = EnumValueProvider.class)
            ReportFormat format) {

        return "Export format: " + format;
    }
}
~~~

The provider can suggest the enum values `CSV`, `JSON`, and `XML`. The method parameter remains typed as `ReportFormat`, so Spring Shell must still convert the selected value into the enum when the command executes.

If the application requires a different casing, such as `csv` instead of `CSV`, define the conversion rule clearly and test it against your version. Display suggestions and type conversion rules are related but distinct concerns.


In the standard Spring Shell 3.1 configuration, `StandardAPIAutoConfiguration` pre-registers beans for `EnumValueProvider` and `FileValueProvider`. When using the Spring Shell starter with default auto-configuration, you can reference these classes directly in `@ShellOption`; you do not need to create duplicate beans of the same type. If your application disables or replaces standard API auto-configuration, verify whether those provider beans are present.

### 4.2. FileValueProvider

`FileValueProvider` suggests names of local files and directories, either as absolute paths or relative to the current working directory.

Example:

~~~java
@ShellComponent
public class ImportCommands {

    @ShellMethod(value = "Import data from a file.", key = "data import")
    public String importData(
            @ShellOption(
                    value = "--file",
                    valueProvider = FileValueProvider.class)
            File file) {

        return "Importing " + file.getPath();
    }
}
~~~

When the user types `data import --file ` and presses Tab, the provider can suggest matching files and directories from the local filesystem.

File completion does not replace path checks. At execution time, the command still needs to verify that the file exists, its format is supported, and the user has permission to read it.

### 4.3. CommandValueProvider

`CommandValueProvider` generates suggestions from command names registered in `CommandCatalog`. This provider is useful when a parameter takes a command name, such as a command that runs a task or creates a shortcut.

`StandardAPIAutoConfiguration` also pre-registers `CommandValueProvider` as a bean and injects the `CommandCatalog` used by the shell. Therefore, in the default Spring Shell 3.1 configuration, you can use `CommandValueProvider.class` directly in `@ShellOption`. Do not instantiate a separate `CommandCatalog` to feed the provider, as its command list may not reflect the shell's actual catalog.

## 5. Building a Dynamic Provider from Application Data

Suggested values often change with current data. For example, the `project show` command should only suggest projects that are active or accessible to the user.

You can inject a service into the provider and query the matching list when needed.

Suppose a service returns project choices:

~~~java
import java.util.List;
import java.util.Locale;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.standard.ValueProvider;
import org.springframework.stereotype.Component;
~~~

~~~java
public record ProjectChoice(String name, String code) {
}
~~~

~~~java
public interface ProjectQueryService {

    List<ProjectChoice> findActiveProjectsByPrefix(String prefix, int limit);
}
~~~

Provider:

~~~java
@Component
public class ProjectNameValueProvider implements ValueProvider {

    private final ProjectQueryService projectQueryService;

    public ProjectNameValueProvider(
            ProjectQueryService projectQueryService) {
        this.projectQueryService = projectQueryService;
    }

    @Override
    public List<CompletionProposal> complete(
            CompletionContext completionContext) {

        String prefix = completionContext.currentWordUpToCursor();
        if (prefix == null) {
            prefix = "";
        }

        String normalizedPrefix = prefix.toLowerCase(Locale.ROOT);

        return projectQueryService.findActiveProjectsByPrefix(normalizedPrefix, 20).stream()
                .map(project -> new CompletionProposal(project.name())
                        .description(project.code())
                        .category("Project"))
                .toList();
    }
}
~~~

Attaching the provider to the parameter:

~~~java
@ShellComponent
public class ProjectCommands {

    @ShellMethod(value = "Show a project.", key = "project show")
    public String show(
            @ShellOption(
                    value = "--name",
                    valueProvider = ProjectNameValueProvider.class)
            String projectName) {

        return "Showing project " + projectName;
    }
}
~~~

When the user types:

~~~text
shell:> project show --name inven<TAB>
~~~

the provider reads the text at the cursor, filters projects whose names start with `inven`, and returns at most 20 suggestions.

This example illustrates common practices:

- Inject a service to fetch data.
- Use `currentWordUpToCursor()` to read what the user is currently typing.
- Pass the prefix and result limit down to the service for efficient querying.
- Use `description` and `category` to provide extra context for each choice.

In a real application, the service should filter by prefix and limit results at the data source while applying the same data scope and access permissions as the current user. Never suggest resource names the user is not authorized to view.

## 6. Reading CompletionContext

`CompletionContext` describes the input line state when completion is requested. The Spring Shell 3.1.x API provides key members:

| Method | Meaning |
|---|---|
| `getWords()` | Words in the buffer, excluding the command name |
| `getWordIndex()` | Index of the current word |
| `getPosition()` | Cursor position within the current word |
| `currentWord()` | Entire word containing the cursor; may be `null` if the cursor is after the last word |
| `currentWordUpToCursor()` | Portion of the word from the start of the token up to the cursor position |
| `upToCursor()` | Buffer content up to the cursor position |
| `getCommandRegistration()` | Registration of the current command |
| `getCommandOption()` | Metadata of the current option if completion is in an option context |
| `drop(int)` | Creates a new context after skipping leading words |

For example, with the input line:

~~~text
project show --name inven
~~~

the provider can use `currentWordUpToCursor()` to obtain `inven`. If the user places the cursor in the middle of a token, this value reflects only the portion before the cursor, helping the provider filter suggestions for the position being edited.

Do not assume `getCommandOption()` is always non-`null` in every context. Providers should check the context before reading option metadata, especially when logic is shared or invoked from multiple places.

## 7. Customizing CompletionProposal

Each suggestion is represented by a `CompletionProposal`. The constructor takes the value to be inserted into the command line:

~~~java
new CompletionProposal("staging")
~~~

You can attach metadata:

~~~java
CompletionProposal proposal =
        new CompletionProposal("production")
                .displayText("production")
                .description("Official production deployment environment")
                .category("Environment");
~~~

Commonly used properties:

| Property | Role |
|---|---|
| `value` | Proposal content used to complete the input |
| `displayText` | Text displayed to the user |
| `description` | Additional description |
| `category` | Group/category for classifying proposals |
| `complete` | Metadata indicating whether the proposal completes the token |
| `dontQuote` | Controls whether to skip auto-quoting the proposal |

Example using a display label different from the inserted value:

~~~java
return List.of(
        new CompletionProposal("prod")
                .displayText("production")
                .description("Production environment")
                .category("Environment"));
~~~

When suggesting paths or values containing spaces, test how the shell quotes proposals against the actual parser. Do not manually add quotes inside `value` without confirming quoting rules, as the shell may handle quoting itself.

## 8. Multiple Choices and Context-Aware Logic

A command can have multiple options, each requiring its own suggestion set:

~~~java
@ShellComponent
public class DeploymentCommands {

    @ShellMethod(value = "Deploy an application.", key = "deploy")
    public String deploy(
            @ShellOption(
                    value = "--environment",
                    valueProvider = EnvironmentValueProvider.class)
            String environment,
            @ShellOption(
                    value = "--region",
                    valueProvider = RegionValueProvider.class)
            String region) {

        return "Deploying to " + environment + " in " + region;
    }
}
~~~

Each parameter is bound to its own `ValueProvider`. This is clean when suggestion lists are independent.

If suggestions for the second option depend on the first option, the provider can inspect `CompletionContext` and command metadata to determine the current context. However, do not rely on unparsed data or assume preceding options are always present. Handle the case where the user has not entered the dependent option yet by returning an empty list or an appropriate default list.

For example, the region list may vary by environment:

- `dev`: `local`, `dev-east`.
- `staging`: `stage-east`, `stage-west`.
- `production`: `prod-east`, `prod-west`.

The provider needs to read the environment value from the available context according to the version's API. If sufficient information is missing, return general choices or no suggestions rather than guessing.

## 9. Distinguishing Parameter Completion from Command Completion

Spring Shell 3.x has multiple completion mechanisms:

| Mechanism | Purpose | Configuration |
|---|---|---|
| `ValueProvider` | Suggests values for a parameter | `@ShellOption(valueProvider = ...)` |
| `CompletionResolver` | Shared suggestions across multiple commands | Register resolver bean |
| Completion on `CommandRegistration` | Suggests options in commands registered via builder | Configure completion on the option |
| `CommandValueProvider` | Suggests command names | Uses the command catalog |
| OS shell completion command | Suggests when typing commands directly in Bash | Generate and source completion script |

In this article, the focus is `ValueProvider` for legacy annotations. Do not confuse it with global `CompletionResolver` or OS shell completion.

Spring Shell 3.1 includes both the legacy annotation model and the newer annotation model. The `valueProvider` attribute sits on `@ShellOption` in the legacy model. The newer `@Command` annotation in 3.1 has no equivalent attribute; if registering commands via `CommandRegistration`, you can configure completion directly on the option via builder `.completion(...)`. The command-level completion API of Spring Shell 4.x is a different design and does not apply verbatim to 3.x annotations.

### 9.1. Shared CompletionResolver

A general-purpose resolver can be registered as a bean to provide shared suggestions across many situations. Spring Shell 3.x has `CompletionResolver`, an interface taking `CompletionContext` and returning a list of `CompletionProposal`.

High-level example:

~~~java
import java.util.List;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.completion.CompletionResolver;
import org.springframework.stereotype.Component;

@Component
public class CommonValueCompletionResolver implements CompletionResolver {

    @Override
    public List<CompletionProposal> apply(
            CompletionContext completionContext) {

        return List.of(
                new CompletionProposal("yes"),
                new CompletionProposal("no"));
    }
}
~~~

A shared resolver fits completion logic applicable across a broad scope. If only one parameter needs a dedicated list, attaching `ValueProvider` directly to `@ShellOption` is easier to understand and maintain.

### 9.2. OS Shell Completion

Completion at the Spring Shell prompt uses JLine and can invoke `ValueProvider` when the user presses Tab.

Completion when the user types commands directly in Bash is a different mechanism. Spring Shell 3.x provides the built-in `completion` command to generate a script for Bash. The 3.1.x documentation describes Bash as the supported command-line completion implementation at that time.

Therefore:

- `ValueProvider` serves value suggestions inside the interactive shell session.
- A Bash completion script serves suggestions at the Bash prompt before the command is sent to the process.
- When running a non-interactive script file, users normally supply values directly; there is no Tab interaction during script execution.

## 10. Designing Efficient and Safe Providers

A provider may be called repeatedly as the user moves the cursor or continues typing. Therefore, generating suggestions must be fast, bounded, and free of side effects.

### 10.1. Limiting Suggestion Counts

Do not return thousands of choices at once. Filter by prefix and cap the results:

~~~java
return service.findCandidates(prefix).stream()
        .limit(20)
        .map(CompletionProposal::new)
        .toList();
~~~

If the dataset is large, the service should filter by prefix and apply the limit directly at the data source instead of loading the entire list and filtering in Java.

### 10.2. Avoiding Slow Operations or Side Effects

Avoid:

- Executing write transactions inside a provider.
- Calling network APIs without timeouts.
- Scanning the entire filesystem on every Tab press.
- Opening new connections just to fetch suggestions.
- Performing business state updates.

If suggestion data comes from an external service, use a cache or a controlled refreshed data source. A provider should only read data and produce proposals.

### 10.3. Do Not Expose Sensitive Data

A suggestion list is also a form of data output. Do not include in completion:

- Resources the user is not authorized to view.
- Tokens, passwords, or secrets.
- Internal paths that must not be disclosed.
- Unrelated account names or personal data.

Enforce the same access scope for completion and command execution. Even though the provider only suggests values, the command must still verify permissions upon receiving the value.

### 10.4. Providers Should Be Stateless

A `ValueProvider` is typically managed as a Spring bean and reused. Do not store the prefix or results of a previous call in mutable fields. Use local variables inside `complete()` so calls do not interfere with one another.

## 11. Completion Does Not Replace Validation and Conversion

Suggestions only help users pick a value. Users can still manually type a value not in the list.

For example, the provider suggests:

~~~text
dev
staging
production
~~~

Yet the user can still enter:

~~~text
deploy --environment test
~~~

Thus, the command or service must check whether `test` is supported.

Distinguish clearly:

| Mechanism | Responsibility |
|---|---|
| Completion | Suggests enterable values |
| Conversion | Converts strings to Java types |
| Validation | Checks format and input constraints |
| Authorization | Verifies the user has permission to act |
| Business logic | Executes business operations with validated data |

Do not treat a completion list as a security whitelist. Suggestion lists can become stale or incomplete, and the command must still protect itself at execution time.

## 12. Testing ValueProvider

Providers should be tested in isolation first, then integration-tested with Spring Shell.

### 12.1. Unit Tests

Example testing a static provider:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;

import static org.assertj.core.api.Assertions.assertThat;

class EnvironmentValueProviderTests {

    private final EnvironmentValueProvider provider =
            new EnvironmentValueProvider();

    @Test
    void returnsKnownEnvironments() {
        CompletionContext context = new CompletionContext(
                List.of(""), 0, 0, null, null);
        List<CompletionProposal> proposals =
                provider.complete(context);

        assertThat(proposals)
                .extracting(CompletionProposal::value)
                .contains("dev", "staging", "production");
    }
}
~~~

The `CompletionContext` constructor takes the list of words in the buffer (excluding the command name), word index, cursor position, command registration, and current option. The test above uses a minimal context because the static provider does not read command metadata. For providers depending on options or prefixes, build a context with corresponding data and test both empty prefixes and typed prefixes.

### 12.2. Testing Dynamic Providers

For providers backed by a service, mock the service to verify:

- Only active resources are proposed.
- Prefix filtering works properly.
- Result counts do not exceed the limit.
- An empty list is returned when there are no matches.
- Resources outside the permission scope are not returned.
- Service errors are handled according to policy.

### 12.3. Integration Testing in the Shell

Integration tests should verify:

1. `@ShellComponent` is discovered.
2. Command methods are registered.
3. `@ShellOption` references the correct provider class.
4. The provider exists as a bean in the `ApplicationContext`.
5. Completion is invoked for the right parameter.
6. Proposals display the expected values and metadata.
7. Selected values still go through conversion and validation at execution time.

A unit test calling `complete()` directly does not prove Spring Shell wired the provider to the parameter. Include tests covering the actual annotation configuration or verify manually with Tab at the prompt.

## 13. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Pressing Tab yields no suggestions | Provider is not registered as a bean | Use `@Component` or `@Bean` |
| Suggestions appear on the wrong parameter | `valueProvider` placed on the wrong `@ShellOption` | Check annotations on each parameter |
| Provider returns a list but shell ignores it | Provider class is not properly managed by Spring | Check `ApplicationContext` and component scan |
| Provider always returns stale data | Caching data without refresh | Define refresh or cache policy |
| Too many suggestions | Not filtering by prefix or limiting results | Filter by input and set a limit |
| Slow suggestions | Provider queries large datasets or calls network services | Optimize queries, add timeouts, or cache |
| Suggested value fails to execute | Completion does not match conversion or validation | Inspect the entire execution pipeline |
| File provider finds no files | Working directory differs from expectation | Check working directory and permissions |
| Enum suggestions differ in expected casing | Enum constants and conversion rules are inconsistent | Standardize display and conversion rules |
| Bash has no completion | Completion script not generated or not sourced | Use built-in `completion bash` per version docs |

## 14. Practice Lab: Suggesting Environments and Projects

Build a Spring Shell 3.x application with the command:

~~~text
deploy --environment <value> --project <name>
~~~

Requirements:

1. Create `EnvironmentValueProvider` returning `dev`, `staging`, `production`.
2. Attach the provider to `--environment` via `@ShellOption(valueProvider = ...)`.
3. Create `ProjectNameValueProvider` fetching active projects from `ProjectQueryService`.
4. Filter project suggestions by the prefix the user typed.
5. Limit to at most 20 results.
6. Add `description` or `category` to each proposal.
7. Register both providers as Spring beans.
8. Test providers with an empty prefix and a concrete prefix.
9. Verify the command still rejects an invalid environment.
10. Press Tab in the interactive shell to confirm the experience.

Expected scenario:

~~~text
shell:> deploy --environment <TAB>
dev
staging
production

shell:> deploy --project inven<TAB>
inventory-api
inventory-worker

shell:> deploy --environment production --project inventory-api
Deploying inventory-api to production
~~~

Add a permission check so the provider only suggests projects the current user is allowed to deploy.

## 15. Completion Configuration Checklist

- [ ] Confirmed the 3.x legacy annotation model in use.
- [ ] Declared commands with `@ShellComponent` and `@ShellMethod`.
- [ ] Attached `valueProvider` on the exact `@ShellOption`.
- [ ] Provider implements `ValueProvider.complete(CompletionContext)`.
- [ ] Provider returns `List<CompletionProposal>`.
- [ ] Provider is registered as a Spring bean.
- [ ] Used `EnumValueProvider` or `FileValueProvider` when appropriate.
- [ ] Read prefix and cursor position from `CompletionContext`.
- [ ] Filtered and limited proposal counts.
- [ ] Added display text, description, or category where needed.
- [ ] Kept provider fast, stateless, and free of side effects.
- [ ] Did not suggest data the user is not authorized to view.
- [ ] Checked selected values via conversion and validation.
- [ ] Distinguished REPL completion from Bash completion.
- [ ] Added unit tests and integration tests for the provider.

## 16. Conclusion

In the legacy annotation model of Spring Shell 3.x, parameter value suggestions are configured with `@ShellOption(valueProvider = ...)`. The provider class implements `ValueProvider`, receives a `CompletionContext`, and returns `CompletionProposal` items. The provider must be registered as a Spring bean so Spring Shell can invoke it when the user presses Tab.

You can use `EnumValueProvider` for enums, `FileValueProvider` for local files, or build dynamic providers backed by application services. Providers should filter by prefix, cap result counts, respond quickly, and respect access permissions.

Completion only assists input. Selected values must still pass through conversion, validation, authorization, and business logic before the command performs any action. Test both the standalone provider and its shell integration to ensure suggestions appear on the right parameters.

## References

- [Spring Shell 3.1.0 Reference: Completion](https://docs.spring.io/spring-shell/docs/3.1.0/docs/index.html)
- [Spring Shell 3.1.6 Reference: Completion](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1 API: `ValueProvider`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ValueProvider.html)
- [Spring Shell 3.1 API: `CompletionResolver`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/completion/CompletionResolver.html)
- [Spring Shell 3.1 API: `ShellOption`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellOption.html)
- [Spring Shell 3.1 API: `CompletionContext`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/CompletionContext.html)
- [Spring Shell 3.1 API: `CompletionProposal`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/CompletionProposal.html)
- [Spring Shell 3.1 API: `EnumValueProvider`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/EnumValueProvider.html)
- [Spring Shell 3.1 API: `FileValueProvider`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/FileValueProvider.html)
- [Spring Shell 3.1 API: `CommandValueProvider`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/CommandValueProvider.html)
- [Spring Shell 3.1 API: `StandardAPIAutoConfiguration`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/boot/StandardAPIAutoConfiguration.html)
- [Spring Shell 3.4 Reference: Completion](https://docs.spring.io/spring-shell/reference/completion.html)
- [Spring Shell v4 Migration Guide: Command completion](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
