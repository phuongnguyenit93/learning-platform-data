# ValueProvider Attached to @ShellOption in the 3.x Legacy Model

When a user enters an option and presses Tab, Spring Shell can suggest matching values to choose from instead of forcing them to remember and type everything. For example, an application deployment command has an `--environment` option; when the user starts typing `sta`, the shell can suggest `staging`. For a customer lookup command, the shell can suggest active customer codes matching the input typed so far.

In the legacy annotation model of Spring Shell 3.x, providing suggested values for a parameter is handled through the `ValueProvider` interface. You attach an implementation class to an option via the `valueProvider` attribute of `@ShellOption`. The provider receives a `CompletionContext` and returns a list of `CompletionProposal` instances; Spring Shell uses those proposals when handling completion in an interactive shell session.

`ValueProvider` only supplies input suggestions. It does not confirm that a value is valid, grant permission to use the value, or replace validation when the command executes. The command and service must still check the actual input, because users can manually type a value not in the list or invoke the command from a script.

After this lesson, you can:

- Explain the roles of `ValueProvider`, `CompletionContext`, and `CompletionProposal`.
- Write a provider implementing `complete()` to suggest values for an option.
- Register a provider as a Spring bean and attach it to `@ShellOption`.
- Filter proposals based on what the user is currently typing.
- Fetch suggestion data from a service or repository efficiently.
- Distinguish option value completion from command name and option name completion.
- Identify the limitations of `ValueProvider` in Spring Shell 3.x and the migration path when upgrading to 4.x.

> This article uses only the legacy APIs `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and `org.springframework.shell.standard.ValueProvider` from Spring Shell 3.x. Do not apply them verbatim to the newer annotation model or Spring Shell 4.x.

## 1. Where Does ValueProvider Fit In?

In a legacy command, `@ShellOption` describes the option bound to a method parameter. When the option has the `valueProvider` attribute, Spring Shell knows which class is responsible for producing the list of suggested values for that parameter.

High-level processing flow:

~~~mermaid
flowchart TD
    A[User types command] --> B[Types part of option value]
    B --> C[Presses Tab]
    C --> D[Spring Shell creates CompletionContext]
    D --> E[Calls ValueProvider.complete]
    E --> F[Provider returns List of CompletionProposal]
    F --> G[Shell displays or inserts proposal]
    G --> H[User selects or continues typing]
    H --> I[Executes command]
    I --> J[Command and service still validate input]
~~~

Each component has a distinct responsibility:

| Component | Responsibility |
|---|---|
| `@ShellOption(valueProvider = ...)` | Specifies the provider for a parameter in a legacy command |
| `ValueProvider` | Generates a list of suggestible values |
| `CompletionContext` | Provides information about the current input buffer, cursor position, command, and option |
| `CompletionProposal` | Represents a suggested value that can be displayed and inserted into the command line |
| Spring bean container | Supplies the provider instance to Spring Shell |

The provider is called during completion, not when the command executes. Users may press Tab multiple times while editing the same line, so `complete()` must be fast, repeatable, and free of side effects.

`ValueProvider` serves completion inside an interactive shell session, where the user is typing and pressing Tab. Operating system command-line completion, such as suggestions when typing `java -jar app.jar ...` in Bash, is a separate mechanism requiring OS shell integration via the built-in `completion` command. Do not assume that registering a `ValueProvider` automatically generates completion scripts for Bash or PowerShell.

In addition, `ValueProvider` supplies **option values**. Suggesting option names like `--environment` belongs to the command catalog's option-name completion mechanism; that is a separate responsibility.

## 2. The ValueProvider Contract

The `ValueProvider` interface has a single method:

~~~java
public interface ValueProvider {
    List<CompletionProposal> complete(CompletionContext completionContext);
}
~~~

The method takes a `CompletionContext` and returns a list of `CompletionProposal` instances. When there are no matching values, return an empty list:

~~~java
return List.of();
~~~

Do not return `null`, as the shell expects a result list to process. If the provider encounters an error while querying data, handle it according to your application's policy: log appropriately and return an empty list if safe suggestions cannot be produced; never turn a completion failure into a write operation or data mutation.

The key types live in these packages:

~~~java
import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.standard.ValueProvider;
~~~

A `CompletionProposal` can be constructed simply with a string constructor:

~~~java
new CompletionProposal("staging")
~~~

This string is the value suggested for input. When additional display details are needed, the version's proposal API can provide metadata such as a description or category; the basic examples in this article pass only the value to keep the code clear.

## 3. Registering a Provider as a Spring Bean

Spring Shell needs to retrieve the provider from the application context. Implementing the interface and referencing the class in the annotation is not enough if that instance is not registered as a bean.

The common approach is to use `@Component`:

~~~java
import java.util.List;
import java.util.Locale;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.standard.ValueProvider;
import org.springframework.stereotype.Component;

@Component
public class EnvironmentValueProvider implements ValueProvider {

    private static final List<String> ENVIRONMENTS =
            List.of("development", "test", "staging", "production");

    @Override
    public List<CompletionProposal> complete(CompletionContext context) {
        String prefix = context.currentWordUpToCursor();
        if (prefix == null) {
            prefix = "";
        }

        String normalizedPrefix = prefix.toLowerCase(Locale.ROOT);

        return ENVIRONMENTS.stream()
                .filter(value -> value.toLowerCase(Locale.ROOT)
                        .startsWith(normalizedPrefix))
                .map(CompletionProposal::new)
                .toList();
    }
}
~~~

`@Component` registers `EnvironmentValueProvider` as a bean if the class's package is within component scanning scope. If the project does not enable component scanning for that package, you can declare a bean with `@Bean` in a configuration class.

The provider above uses a static list for illustration. For environment-dependent data, obtain the list from an injected service rather than querying a database or calling an API directly from terminal code inside the provider.

## 4. Attaching the Provider to @ShellOption

Once the provider is a bean, reference its class in the `valueProvider` attribute:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class DeploymentCommands {

    @ShellMethod(key = "deploy create", value = "Create a deployment request.")
    public String create(
            @ShellOption(
                    value = {"-e", "--environment"},
                    valueProvider = EnvironmentValueProvider.class,
                    help = "Target deployment environment.") String environment) {
        return "Received deployment request for " + environment;
    }
}
~~~

Now the user can type a partial value and press Tab:

~~~text
shell:>deploy create --environment sta<Tab>
~~~

The provider filters the list by the prefix `sta` and returns `staging`. Exact display behavior—whether the candidate is auto-inserted or shown in a list—depends on the terminal/JLine and the application's completion configuration.

`valueProvider` applies only to the annotated parameter. If a command has three options requiring custom suggestions, each option can reference its own provider. In the legacy model, providers are attached at the parameter level, so logic is typically split per option.

## 5. Reading CompletionContext to Understand Current Input

`CompletionContext` represents the buffer state when completion is requested. In Spring Shell 3.x, useful methods include:

| Method | Meaning |
|---|---|
| `getWords()` | Words in the buffer, excluding the command name |
| `getWordIndex()` | Index of the word where the cursor is positioned |
| `getPosition()` | Cursor position within the current word |
| `currentWord()` | Entire current word; may be `null` if the cursor is after the last word |
| `currentWordUpToCursor()` | Portion of the current word from the start of the word to the cursor position |
| `upToCursor()` | Portion of the buffer from the start of the line to the cursor position |
| `getCommandOption()` | Metadata for the current option |
| `getCommandRegistration()` | Registration of the command being completed |

For example, when the user is typing:

~~~text
deploy create --environment sta
~~~

`currentWordUpToCursor()` typically returns the portion being typed at the cursor position, in this case `sta`. The provider can use that string to filter proposals.

Do not manually parse the entire line by splitting on spaces if you only need the current prefix. The parser must handle quotes, escapes, and option syntax; `CompletionContext` already provides the relevant fields for the provider to use. When you need to inspect previously entered words, read `getWords()` and check indices/bounds before accessing elements.

## 6. Dynamic Suggestions from a Service

A static environment list works well for a small example. In real applications, a command may need to suggest customer codes, project names, branch names, or existing resources. A provider can inject a Spring service to fetch data.

Suppose the application has a service returning active customer codes matching a prefix:

~~~java
public interface CustomerQueryService {
    List<String> findActiveCodesStartingWith(String prefix, int limit);
}
~~~

Provider using the service:

~~~java
import java.util.List;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.standard.ValueProvider;
import org.springframework.stereotype.Component;

@Component
public class CustomerCodeValueProvider implements ValueProvider {

    private final CustomerQueryService customerQueryService;

    public CustomerCodeValueProvider(CustomerQueryService customerQueryService) {
        this.customerQueryService = customerQueryService;
    }

    @Override
    public List<CompletionProposal> complete(CompletionContext context) {
        String prefix = context.currentWordUpToCursor();
        if (prefix == null) {
            prefix = "";
        }

        return customerQueryService
                .findActiveCodesStartingWith(prefix, 20)
                .stream()
                .map(CompletionProposal::new)
                .toList();
    }
}
~~~

Attaching the provider to the parameter:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @ShellMethod(key = "customer show", value = "Display customer information.")
    public String show(
            @ShellOption(value = "--code",
                    valueProvider = CustomerCodeValueProvider.class) String code) {
        return customerService.describe(code);
    }
}
~~~

Here, the provider queries at most 20 matching codes. Limiting results prevents completion from loading an oversized list every time the user presses Tab. The service can leverage indexes, caching, or database filtering to reduce latency.

### Principles When Querying Suggestion Data

- Read data only; do not create, update, or delete records.
- Limit the number of returned results.
- Filter by prefix to avoid returning the entire dataset.
- Avoid slow synchronous network API calls on every Tab press.
- If data changes infrequently, consider caching with an appropriate expiration time.
- Handle cases where the user lacks permission to view data or the service is temporarily unavailable.
- Never include tokens, secrets, or sensitive data in candidates or logs.

Completion may be called repeatedly as the user moves the cursor or continues typing. Therefore, providers should be inexpensive and never assume each invocation corresponds to a command execution.

## 7. Distinguishing ValueProvider from Built-in Providers

Spring Shell 3.x includes several built-in `ValueProvider` implementations:

| Provider | Purpose |
|---|---|
| `EnumValueProvider` | Suggests values of an enum type |
| `FileValueProvider` | Suggests local file names, by absolute path or relative to the current working directory |
| `CommandValueProvider` | Suggests names of registered commands |

If built-in behavior meets your requirements, prefer it over writing a custom provider. Custom providers are appropriate when the list depends on application data, policies, or custom conditions.

Enum example:

~~~java
public enum DeploymentRegion {
    AP_SOUTHEAST_1,
    AP_NORTHEAST_1,
    EU_WEST_1
}
~~~

For an enum parameter, `EnumValueProvider` can propose valid constants. For an option accepting a file, `FileValueProvider` helps suggest file names on the local filesystem. Built-in providers still only assist quick selection; the command must handle errors if the file is deleted or permissions change before execution.

## 8. ValueProvider Is Not Validation

A suggestion is merely a convenient choice. The user can still manually enter any value:

~~~text
deploy create --environment unknown-env
~~~

If `unknown-env` is invalid, the command must reject it at execution time. Never assume the passed value is guaranteed to be in the list returned by the provider.

Validation should live in the command or service, depending on the rule:

~~~java
public String create(String environment) {
    if (!environmentService.isSupported(environment)) {
        throw new IllegalArgumentException(
                "Unsupported environment: " + environment);
    }
    deploymentService.create(environment);
    return "Created deployment request for " + environment;
}
~~~

If environment rules are shared by a REST API, batch job, or message consumer, place the check in the service/domain layer so all callers enforce the same rule. The provider only helps users discover usable values at input time.

Suggestion lists can also become stale. A customer code suggested at 10:00 might be disabled before the user presses Enter. The service must re-check state at execution time.

## 9. Limitations of the 3.x Legacy Model

In the legacy model, `ValueProvider` is declared per `@ShellOption`. This works well when each option has an independent suggestion list. However, when one option needs suggestions based on multiple other options, coordinating data becomes awkward because providers are bound individually to parameters.

For example, the list of deployment versions might depend on the selected project:

~~~text
deploy create --project payments --version <Tab>
~~~

The provider for `--version` may have to inspect preceding tokens in `CompletionContext` and deduce the project itself. Parsing complex command state manually makes code brittle with respect to input syntax and hard to maintain. If completion needs to coordinate multiple options, consider redesigning the command or upgrading to a centralized completion mechanism.

In Spring Shell 3.x, the programmatic `CommandRegistration` model can configure completion directly per option using the `.completion(...)` callback. This mechanism differs from `ValueProvider` attached to `@ShellOption`; do not mix both approaches in a single example and assume they share the same lifecycle.

## 10. Differences When Upgrading to Spring Shell 4.x

Spring Shell 4.x removes legacy annotations such as `@ShellComponent`, `@ShellMethod`, and `@ShellOption`. Consequently, `@ShellOption(valueProvider = ...)` is no longer a valid way to declare completion in version 4.x.

In Spring Shell 4.x, completion is centralized at the command level via `CompletionProvider`. The provider receives the command's completion context and can inspect the current option and related data to build proposals. This design supports multi-option dependent completion better than the per-option model of legacy 3.x.

When upgrading:

1. Replace legacy commands with the `@Command`, `@Option` model and corresponding 4.x APIs.
2. Move candidate-generation logic from `ValueProvider.complete(...)` to `CompletionProvider`.
3. Review how the current option and command state are retrieved from the new completion context.
4. Re-test quoting, candidate insertion, and multi-option completion.
5. Do not retain `org.springframework.shell.standard.ValueProvider` or `@ShellOption` imports in 4.x code.

Consult the migration guide and API docs for your exact Spring Shell version before converting; packages, context types, and completion registration have changed.

## 11. Testing ValueProvider

Test the provider separately with these cases:

| Case | Simulated input | Expected result |
|---|---|---|
| No prefix entered | Current string is empty | Returns a bounded list of default values |
| Matching prefix | `sta` | Returns only values starting with `sta` |
| No matching values | `xyz` | Returns an empty list |
| Different casing | `STA` | Result follows the provider's case-insensitivity policy |
| Cursor in middle of word | Prefix up to cursor position | Suggestions based on the portion before the cursor |
| Service unavailable | Query raises an expected error | Provider handles per policy without triggering business operations |
| Very large list | Many thousands of candidates | Results are capped and queries are optimized |

You can mock `CompletionContext` to unit-test prefix-filtering logic without starting a terminal:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.List;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;

CompletionContext context = mock(CompletionContext.class);
when(context.currentWordUpToCursor()).thenReturn("sta");

List<CompletionProposal> proposals = provider.complete(context);

assertThat(proposals)
        .extracting(CompletionProposal::value)
        .containsExactly("staging");
~~~

Beyond unit tests, perform manual checks in the interactive shell: type part of an option and press Tab, choose a candidate, press Enter, and confirm the command receives the right value. Unit tests verify provider logic; interactive checks verify that the parser, JLine, and bean registration work together properly.

## 12. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Pressing Tab shows no suggestions | Provider not registered as a bean or not attached to the right parameter | Check `@Component`/`@Bean`, component scan, and `valueProvider` |
| Cannot instantiate provider | Provider constructor needs a dependency whose bean is not configured | Register the dependency and provider in the application context |
| Provider runs but list is empty | Prefix filter mismatch, missing data, or query returns empty | Log result counts at debug level and inspect `currentWordUpToCursor()` |
| Duplicate candidates | Data source contains duplicate values | Deduplicate before creating `CompletionProposal` items |
| Pressing Tab slows down the shell | Synchronous DB/API query or returning too many results | Filter, limit, cache, and optimize queries |
| Suggested value is rejected by command | Suggestions are not validation or data changed | Re-validate in the service at execution time |
| Provider stops working after upgrading to 4.x | Legacy `@ShellOption` and `ValueProvider` were removed | Migrate to `CompletionProvider` in the 4.x model |
| Values with spaces are inserted incorrectly | Candidate includes inappropriate quotes/escapes | Return raw values; let the parser and completion handle quoting per the API |

## 13. Implementation Checklist

- The project uses Spring Shell 3.x and the legacy annotation model.
- The provider properly implements `org.springframework.shell.standard.ValueProvider`.
- The `complete(CompletionContext)` method returns `List<CompletionProposal>`.
- The provider is registered as a Spring bean.
- `@ShellOption(valueProvider = ProviderClass.class)` is placed on the right parameter.
- Candidates reflect the actual value to insert, not just a display label.
- The list is filtered by what the user is typing and bounded in size.
- The provider is fast, read-only, and safe to invoke repeatedly.
- The command/service still validates values at execution time.
- Tested in an interactive shell with actual Tab presses.
- Planned migration to `CompletionProvider` if upgrading to 4.x.

## 14. Practice Exercise

Create a `deploy create` command with these options:

1. `--environment`: suggest `development`, `test`, `staging`, `production` using `EnvironmentValueProvider`.
2. `--region`: suggest deployment regions using a custom provider or `EnumValueProvider`.
3. `--project`: suggest active project codes from `ProjectQueryService`.
4. Limit the project list to 20 results and filter by the typed prefix.
5. Register each provider as a Spring bean and attach it properly to `@ShellOption`.
6. Press Tab with matching and non-matching prefixes; test uppercase/lowercase.
7. Manually type an unsupported environment and confirm the command/service still rejects it.
8. Write unit tests for filtering logic and an integration test or manual verification for the full Tab flow.
9. Explain the difficulties if `--region` must depend on `--environment`, and propose how to organize completion when upgrading to Spring Shell 4.x.

## References

- [Spring Shell 3.3 – Completion](https://docs.spring.io/spring-shell/reference/3.3/completion.html): `ValueProvider`, `CompletionContext`, `CompletionProposal`, and attaching providers to `@ShellOption`.
- [Spring Shell 3.3 – ValueProvider API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/ValueProvider.html): `complete(CompletionContext)` contract.
- [Spring Shell 3.3 – CompletionContext API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/CompletionContext.html): buffer info, current word, cursor position, command, and option.
- [Spring Shell 3.3 – ShellOption API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/ShellOption.html): `valueProvider` attribute of the legacy annotation.
- [Spring Shell 4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): shift from per-option completion to command-level `CompletionProvider`.
