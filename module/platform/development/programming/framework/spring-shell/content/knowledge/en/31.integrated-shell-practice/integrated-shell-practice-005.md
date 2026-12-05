# Providing Context-Dependent Value Suggestions Without Replacing Validation

In a real-world CLI, valid values for one option often depend on a previously entered option or the user's current state. For example, the list of deployment regions depends on whether the environment is **development**, **staging**, or **production**; the list of assignees depends on the project; Git branches depend on the selected repository.

Spring Shell 4.x lets you build such suggestions using a command-level **CompletionProvider**. The provider receives a **CompletionContext**, reads the current command-line state, and returns a list of **CompletionProposal** items. This allows suggestions to adapt to context instead of always displaying a static list.

Completion only helps users type faster and discover valid choices. Users can still manually type a value that was not suggested, invoke the command from non-interactive mode, or re-run an old command after data has changed. Therefore, the command and service must still re-verify inputs, permissions, and business rules at execution time.

This practice exercise builds a **deploy** command: users select an environment first, then receive a list of regions permitted for that environment. Upon execution, the service still verifies whether the region is allowed for the chosen environment.

## 1. Problem Context

Suppose a deployment management application has three environments:

| Environment | Allowed Regions (Example) |
| --- | --- |
| **DEVELOPMENT** | **local**, **ap-southeast-1** |
| **STAGING** | **ap-southeast-1**, **ap-southeast-2** |
| **PRODUCTION** | **ap-southeast-1**, **eu-west-1** |

The user types:

```text
deploy --environment=PRODUCTION --region=<Tab>
```

The shell should suggest:

```text
--region=ap-southeast-1
--region=eu-west-1
```

If the user switches the environment:

```text
deploy --environment=DEVELOPMENT --region=<Tab>
```

the suggestions update to:

```text
--region=local
--region=ap-southeast-1
```

The provider needs to know two things:

1. Which option's value is the cursor currently completing?
2. Which environment did the user enter earlier on the command line?

This is an example of context-dependent completion. The region list is queried from a catalog based on the environment and current user; the command must still validate the selection once invoked.

## 2. CompletionProvider in Spring Shell 4.x

In Spring Shell 4.x, **CompletionProvider** is a functional interface equivalent to a function taking a **CompletionContext** and returning a **List<CompletionProposal>**:

```java
@FunctionalInterface
public interface CompletionProvider
        extends Function<CompletionContext, List<CompletionProposal>> {
}
```

Commonly used classes reside in the **org.springframework.shell.core.command.completion** package:

| Component | Role |
| --- | --- |
| **CompletionProvider** | Contract for generating context-aware suggestions |
| **CompletionContext** | Describes the command line and cursor position when completion is triggered |
| **CompletionProposal** | A suggested value along with display metadata |
| **DefaultCompletionProvider** | Default suggestions, including enum values and option prefixes |
| **EnumCompletionProvider** | Suggests values of an enum |
| **FileNameCompletionProvider** | Suggests local file and directory names |
| **CompositeCompletionProvider** | Combines multiple providers |

A custom completion provider is declared as a Spring bean and then attached to a command method via the **completionProvider** attribute on **@Command**. For programmatically declared commands, attach the provider with **Command.Builder.completionProvider(...)**.

Tab completion is supplied by the JLine-backed shell. It supports interactive sessions; a command running non-interactively or from a script does not pause for the user to press Tab.

## 3. Reading CompletionContext

**CompletionContext** provides the information needed to decide on suggestions:

| Method | Meaning |
| --- | --- |
| **getWords()** | Tokens in the buffer, excluding the command name |
| **getWordIndex()** | Index of the word where the cursor currently sits |
| **getPosition()** | Cursor position inside the current word |
| **currentWord()** | Full word at the cursor position; may be null if cursor is past the last word |
| **currentWordUpToCursor()** | Portion of the current word preceding the cursor |
| **upToCursor()** | Buffer contents up to the cursor |
| **getCommand()** | Command being completed, if already identified |
| **getCommandOption()** | Option being completed, if applicable |

**getCommandOption()** is especially useful when one provider serves multiple options. The provider can check **isOptionEqual("region")** so it only produces suggestions while the user is completing region.

For example, with the line:

```text
deploy --environment=PRODUCTION --region=ap
```

the context holds the entered words and the current option. The provider can read **--environment=PRODUCTION** from **getWords()**, recognize the current option as **region**, and generate the corresponding region proposals.

Do not assume the cursor is always at the end of the line. Users may move the cursor into the middle of a word to edit a command. When logic needs the text typed so far, use **currentWordUpToCursor()** or **upToCursor()** rather than always reading the whole string and treating it as complete.

## 4. Defining the Model and Command

First, declare the environment type:

```java
public enum Environment {
    DEVELOPMENT,
    STAGING,
    PRODUCTION
}
```

The command accepts environment, region, and artifact:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DeploymentCommands {

    private final DeploymentService deploymentService;

    public DeploymentCommands(DeploymentService deploymentService) {
        this.deploymentService = deploymentService;
    }

    @Command(
            name = "deploy",
            description = "Deploy an artifact to an environment",
            completionProvider = "deployCompletionProvider"
    )
    public String deploy(
            @Option(longName = "environment", required = true)
            @NotNull Environment environment,
            @Option(longName = "region", required = true)
            @NotBlank String region,
            @Option(longName = "artifact", required = true)
            @NotBlank String artifact) {

        deploymentService.deploy(environment, region, artifact);
        return "Submitted deployment of " + artifact
                + " to " + environment + " in " + region;
    }
}
```

Bean Validation annotations check basic conditions before the command method runs:

- **required = true** requires the user to supply the option.
- **@NotNull** requires environment to have a value.
- **@NotBlank** rejects empty or whitespace-only region or artifact values.
- The **Environment** type requires the value to convert to a valid enum constant.

Ensure the project includes a Jakarta Bean Validation implementation, typically provided via **spring-boot-starter-validation**. These constraints only check what they declare; they do not verify whether the region is permitted for the selected environment or current account.

## 5. Creating a Provider That Suggests Regions by Environment

Suppose the application has a catalog returning regions the current user is permitted to choose:

```java
public record RegionSuggestion(String code, String description) {
}

public interface RegionCatalog {

    List<RegionSuggestion> findAllowedForCurrentUser(Environment environment);
}
```

The provider uses **CompletionContext** to identify the option being completed, extract the environment from entered words, and query the catalog:

```java
import java.util.List;
import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.shell.core.command.completion.DefaultCompletionProvider;

@Configuration
public class DeploymentCompletionConfiguration {

    @Bean
    CompletionProvider deployCompletionProvider(RegionCatalog regionCatalog) {
        CompletionProvider regionProvider = context -> {
            CommandOption currentOption = context.getCommandOption();

            if (currentOption == null
                    || !currentOption.isOptionEqual("region")) {
                return List.of();
            }

            Environment environment = parseEnvironment(
                    optionValue(context.getWords(), "environment"));

            if (environment == null) {
                return List.of();
            }

            return regionCatalog.findAllowedForCurrentUser(environment)
                    .stream()
                    .map(region -> new CompletionProposal(
                            "--region=" + region.code())
                            .displayText(region.code())
                            .description(region.description())
                            .category("Region"))
                    .toList();
        };

        return new CompositeCompletionProvider(
                new DefaultCompletionProvider(),
                regionProvider
        );
    }

    private static Environment parseEnvironment(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        try {
            return Environment.valueOf(
                    value.trim().toUpperCase(Locale.ROOT));
        }
        catch (IllegalArgumentException ex) {
            return null;
        }
    }

    private static String optionValue(
            List<String> words,
            String longName) {

        String option = "--" + longName;
        String prefix = option + "=";

        for (int i = 0; i < words.size(); i++) {
            String word = words.get(i);

            if (word.startsWith(prefix)) {
                return word.substring(prefix.length());
            }

            if (word.equals(option) && i + 1 < words.size()) {
                return words.get(i + 1);
            }
        }

        return null;
    }
}
```

Three important points in this provider:

1. **Check the current option.** The provider returns regions only when **getCommandOption()** is the **region** option. When the user is completing an option name or a different option, the provider returns an empty list.
2. **Read entered context.** The **optionValue(...)** helper supports both **--environment=PRODUCTION** and **--environment PRODUCTION**.
3. **Filter by context and user.** The catalog returns only regions allowed to be suggested for the current environment and user.

**DefaultCompletionProvider** is composed in to retain default suggestions such as option names and enum values. **CompositeCompletionProvider** invokes multiple providers and merges their results. If you want full control over all suggestions, omit the default provider and provide a list tailored to the command.

**CompletionProposal** takes the value to insert into the command line. **displayText**, **description**, and **category** make the suggestions easier to understand. In the example, the inserted value is **--region=ap-southeast-1**, while the displayed text is the region code.

## 6. Observing Tab Behavior

After registering the command and provider, users can try:

```text
shell:>deploy --environment=DEVELOPMENT --region=<Tab>
```

The shell presents the regions allowed by the catalog in the development environment. If the user types:

```text
shell:>deploy --environment=PRODUCTION --region=<Tab>
```

the provider returns regions belonging to the production environment.

When no environment has been entered yet:

```text
shell:>deploy --region=<Tab>
```

the provider returns an empty list because there is not enough context to select regions. The user needs to specify an environment first.

If the user enters an invalid environment or a region whose access was revoked, the provider can also return an empty list. This is safe behavior: do not guess an environment and do not surface choices the catalog has not confirmed.

Completion is a command-authoring aid. It does not change command syntax and does not automatically populate missing required options.

## 7. Separating Suggestions from Business Validation

This is the most important principle of the practice exercise:

**Completion answers "Which values might the user want to choose?". Validation answers "Is the submitted value actually valid and permitted to execute?".**

These two questions differ in purpose and timing:

| Completion | Validation |
| --- | --- |
| Runs when the user requests suggestions, typically via Tab | Runs when the command is executed |
| May return only a narrowed subset | Must inspect the actual submitted value |
| May rely on cache or recent data | Must rely on current rules and live state |
| Does not prevent the user from typing another value | Has authority to reject invalid values |
| Assists discovery and fast entry | Protects correctness and access control |

For example, the provider may suggest **ap-southeast-1** for production. Yet between the moment the user presses Tab and the moment the command executes, permissions or deployment policy may change. The service must re-verify:

```java
import org.springframework.stereotype.Service;

@Service
public class DeploymentService {

    private final DeploymentPolicy deploymentPolicy;
    private final DeploymentExecutor deploymentExecutor;
    private final CurrentUser currentUser;

    public DeploymentService(
            DeploymentPolicy deploymentPolicy,
            DeploymentExecutor deploymentExecutor,
            CurrentUser currentUser) {
        this.deploymentPolicy = deploymentPolicy;
        this.deploymentExecutor = deploymentExecutor;
        this.currentUser = currentUser;
    }

    public void deploy(
            Environment environment,
            String region,
            String artifact) {

        deploymentPolicy.requireAllowed(
                currentUser.id(),
                environment,
                region
        );

        deploymentExecutor.deploy(environment, region, artifact);
    }
}
```

**DeploymentPolicy.requireAllowed(...)** must re-verify business conditions:

- The region exists.
- The region is supported in the selected environment.
- The current user has permission to deploy to that region.
- The environment is open for deployments.
- The artifact exists and satisfies release policies.

Do not treat the output of CompletionProvider as proof that the command is allowed to run. Do not pass the suggestion list into the service so the service skips permission or current-state checks.

## 8. Which Checks Belong in Each Layer

A command can use multiple complementary validation layers:

| Layer | Example | Timing |
| --- | --- | --- |
| Parser/converter | **PRODUCTION** converted into **Environment** enum | During command parsing |
| Bean Validation | **@NotNull**, **@NotBlank**, **@Size**, **@Pattern** | Before the command method executes |
| Domain validation | Region belongs to environment and artifact is valid | Inside the business service |
| Authorization | User is permitted to deploy to the region | During business execution |
| State validation | Environment is not locked or frozen | Immediately before side effects |

For example, **@NotBlank** can reject an empty string, but it cannot know on its own whether a region belongs to the chosen environment. A simple parameter constraint also cannot replace access-control checks based on the current user.

Even if you use a custom Bean Validation constraint to check cross-field relationships, the service still needs protection whenever significant side effects occur. Validation at the command boundary improves error messages; the service boundary protects business invariants even when called from another path.

## 9. Combining Built-In Providers

Not every list requires a custom provider:

| Data Type | Suitable Provider | Example |
| --- | --- | --- |
| Fixed enum | **EnumCompletionProvider** | Environment, status, log level |
| File paths | **FileNameCompletionProvider** | Config files, script files |
| Default hints and enum options | **DefaultCompletionProvider** | Option names, enum values |
| Multiple suggestion sources | **CompositeCompletionProvider** | Enum combined with dynamic list |
| Data depending on an earlier option | Custom **CompletionProvider** | Region by environment, user by project |

Standalone enum suggestion example:

```java
@Bean
CompletionProvider environmentCompletionProvider() {
    return new EnumCompletionProvider(
            Environment.class,
            "--environment"
    );
}
```

File name suggestion example:

```java
@Bean
CompletionProvider configFileCompletionProvider() {
    return new FileNameCompletionProvider();
}
```

If a command needs multiple suggestion types, compose them:

```java
return new CompositeCompletionProvider(
        new EnumCompletionProvider(Environment.class, "--environment"),
        regionCompletionProvider,
        artifactCompletionProvider
);
```

Each provider should own a clear group of values. Check **getCommandOption()** so a provider does not suggest values for the wrong option.

## 10. Suggesting Dynamic Data from a Database or Service

In practice, data may come from a database or internal API:

- Projects in the current workspace.
- Users eligible to be assigned to a project.
- Artifacts built and stored in a registry.
- Regions enabled for a tenant.
- Branches existing in the selected repository.

A provider can inject Spring services like any other bean:

```java
@Bean
CompletionProvider projectCompletionProvider(ProjectCatalog projectCatalog) {
    return context -> {
        CommandOption option = context.getCommandOption();
        if (option == null || !option.isOptionEqual("project")) {
            return List.of();
        }

        return projectCatalog.findVisibleToCurrentUser()
                .stream()
                .map(project -> new CompletionProposal(
                        "--project=" + project.id())
                        .displayText(project.name())
                        .description(project.id())
                        .category("Project"))
                .toList();
    };
}
```

In a multi-tenant application, **findVisibleToCurrentUser()** must restrict data by the current principal and tenant. Do not return all project names, usernames, or sensitive resources to every user merely because completion was invoked.

### Provider Performance

Completion can be invoked repeatedly while the user types and moves the cursor. Pressing Tab once should not trigger slow queries or a cascade of external service calls.

Apply these practices:

- Query only when the cursor is on the exact option needing suggestions.
- Use the current prefix to limit result sets when lists are large.
- Cap the number of returned proposals and sort results by relevance.
- Cache slowly changing catalogs with an appropriate TTL.
- Set timeouts on remote data queries.
- Return an empty list or clear fallback if the suggestion source is temporarily unavailable.
- Do not log sensitive data or the entire command buffer.

Caching serves suggestions only. When the command executes, the service still checks the latest state.

## 11. Handling Prefixes and Partially Typed Values

A completion provider can receive an incomplete word. For example:

```text
deploy --environment=PRODUCTION --region=ap
```

The user expects results starting with **ap**. There are two approaches:

1. Return all valid regions and let the completion engine filter by the current token.
2. Read **currentWordUpToCursor()** and filter the list directly inside the provider.

For small lists, the first approach is simple. For large lists, prefix filtering inside the service or catalog reduces proposal count.

If filtering manually, extract the prefix matching the command syntax in use. For example, when the cursor is at **--region=ap**, the portion to match is **ap**, whereas **--region=** is the syntax prefix. Do not compare the entire token against the region code.

When the user places the cursor mid-word, use the text before the cursor to build suggestions. Avoid slicing at a fixed character index because option values vary in length or options may be written in **--region ap** form.

## 12. Testing Completion and Validation

Test the provider and service independently:

### Testing the Provider

- Completing **region** with **DEVELOPMENT** entered: returns only development regions.
- Completing **region** with **PRODUCTION** entered: returns only production regions.
- No environment entered yet: returns an empty list.
- Invalid environment: does not throw unnecessary errors; returns an empty list.
- Completing **environment**: region provider does not return region suggestions.
- Completing another option: region provider does not interfere.
- Different users: catalog returns only data that user is allowed to see.
- Current prefix: results match what the user has typed so far.

### Testing Validation

- Valid region for the selected environment: command proceeds.
- Existing region not belonging to the environment: service rejects it.
- Region belongs to the environment but user lacks permission: service rejects it.
- Previously suggested region whose permission was revoked before execution: service rejects it.
- User manually types a region outside the suggested list: service still validates and rejects if invalid.
- Missing/invalid environment or artifact: Bean Validation rejects before the command runs.

### Testing the Command

Use **@ShellTest** and **ShellTestClient** to verify command parsing and execution:

```java
@ShellTest
@ContextConfiguration(classes = DeploymentApplication.class)
class DeploymentCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void rejectsRegionNotAllowedForEnvironment() {
        assertThatThrownBy(() -> client.sendCommand(
                "deploy --environment=DEVELOPMENT "
                        + "--region=eu-west-1 --artifact=portal:1.0"))
                .hasMessageContaining("region");
    }
}
```

The exact message and exception type depend on the application's exception mapping. Tests should confirm the command does not invoke **DeploymentExecutor** when policy rejects the call. You can mock the service or use a fake policy to verify no side effects occur.

**ShellTestClient** tests the command execution path and does not replace interactive Tab completion testing on JLine. For providers, include unit tests invoking the provider with representative **CompletionContext** instances and an integration test running the JLine shell in a terminal-capable environment.

## 13. Differences from Spring Shell 3.x

Spring Shell 3.x typically declared per-option completion via **ValueProvider** and **@ShellOption(valueProvider = ...)**. That works well for static lists but makes it hard to build suggestions that cross-depend on multiple options within the same command.

Spring Shell 4 moves completion to a centralized command-level model:

| Spring Shell 3.x | Spring Shell 4.x |
| --- | --- |
| **ValueProvider** | **CompletionProvider** |
| **@ShellOption(valueProvider = ...)** | **@Command(completionProvider = "beanName")** |
| Suggestions bound per option | Provider receives the command's full **CompletionContext** |
| **@OptionValues** | Removed |
| Multiple per-option providers | Composable via **CompositeCompletionProvider** |

The 4.x migration guide notes that completion was centralized at the command level to overcome the old model's limitation: per-option providers lacked sufficient ability to coordinate state across options.

When upgrading, do not merely rename **ValueProvider** to **CompletionProvider**. Migrate the logic into a provider that receives the full context, inspects the current option, and reads entered words to construct appropriate suggestions.

## 14. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| No suggestions appear on Tab | Running with a runner that lacks JLine completion | Check the JLine shell/runner |
| Provider always returns an empty list | **getCommandOption()** is not the option the provider handles | Check option name and **isOptionEqual(...)** |
| Regions do not change when environment changes | Provider reads the wrong token or uses a shared cached list | Re-read **getWords()** and filter by environment |
| Suggestions work only for **--env=value** | Helper only handles equals-sign syntax | Support **--env value** as well |
| Suggestions leak another user's resources | Catalog does not filter by principal/tenant | Filter inside the suggestion query service |
| Command still accepts unsuggested values | Completion is not validation | Re-check in Bean Validation and the service |
| User selects an old suggestion and command fails | State changed after completion | Re-validate immediately before side effects |
| Tab completion is slow | Remote or database query on every Tab press | Scope queries, cache, and set timeouts |
| Provider suggests values for the wrong option | Missing **getCommandOption()** check | Return proposals only for the matching option |
| Unit tests pass but Tab does not work | Not tested against a real JLine terminal | Add an interactive integration/smoke test |

## 15. Implementation Checklist

- Identify which options need suggestions dependent on other options.
- Use **CompletionContext.getCommandOption()** to identify the current option.
- Use **getWords()** or the buffer before the cursor to read entered context.
- Declare the provider as a Spring bean.
- Attach the provider via **@Command(completionProvider = "...")**.
- Use **DefaultCompletionProvider**, **EnumCompletionProvider**, or **FileNameCompletionProvider** for common needs.
- Combine multiple providers with **CompositeCompletionProvider**.
- Build **CompletionProposal** objects with appropriate value, display text, and description.
- Filter suggestions by the current user and tenant.
- Bound latency, result count, and remote queries.
- Use Bean Validation for basic parameter constraints.
- Enforce domain rules and authorization in the service at execution time.
- Never treat a suggested value as a validated value.
- Test provider, command, and policy in separate layers.
- Verify Tab completion in a JLine interactive shell.

## 16. Practice Exercise

Extend the **deploy** command to suggest artifacts based on environment and project:

1. Add a **--project** option.
2. When the user enters a project, suggest only artifacts belonging to that project.
3. When the environment is production, suggest only artifacts marked release-ready.
4. Show the artifact name in **displayText** and the version in **description**.
5. Do not suggest artifacts belonging to other tenants.
6. When the command executes, re-verify that the artifact still exists, belongs to the project, and is permitted for production deployment.
7. Write a test confirming that a stale revoked artifact is still rejected even if it previously appeared in completion.

**Completion criteria:** changing project or environment updates the suggestion list; users can manually type values outside the list, yet the service rejects policy violations; no side effects occur when validation or authorization fails.

## References

- [Spring Shell 4.0.3 — Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html)
- [Spring Shell 4.0.3 — CompletionProvider API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html)
- [Spring Shell 4.0.3 — CompletionContext API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionContext.html)
- [Spring Shell 4.0.3 — CompletionProposal API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProposal.html)
- [Spring Shell 4.0.3 — CommandOption API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html)
- [Spring Shell 4.0.3 — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Spring Shell — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
