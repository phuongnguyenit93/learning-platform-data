# Distinguishing Input Suggestions from Value Validation

When a user types a Spring Shell command, pressing Tab can offer a list of values to choose from. For example, when typing `deploy --environment st`, the shell can suggest `staging`. However, a value appearing in the suggestion list is not guaranteed to remain valid when the command runs; conversely, the user can also manually type a value that does not appear in the list.

These are two distinct responsibilities: **autocompletion helps users discover and enter values faster**, whereas **validation decides whether the data is accepted**. A well-built CLI application needs both: helpful suggestions while typing and firm checks before changing data.

## 1. Completion and Validation Answer Two Different Questions

Suppose an application has a command to deploy a release:

```text
deploy --environment staging --version 2.5.0
```

Completion answers: "Given the text the user is typing, which values can be suggested to complete it?". Validation answers: "Does the final value submitted by the user satisfy the command and business rules?".

| Mechanism | Timing | Goal | Example |
| --- | --- | --- | --- |
| Autocompletion | While the user is typing and presses Tab | Suggest appropriate choices | Suggests `staging`, `production` |
| Parsing | When the shell parses the command line | Split command, options, and tokens | Recognizes `--environment` and `staging` |
| Type conversion | When binding tokens to Java parameters | Convert text to the target type | Converts `2` to `Integer`, `JSON` to enum |
| Validation | Before calling the command or in the business layer | Reject values violating rules | Environment name has invalid format |
| Authorization | When performing a protected action | Verify the caller has permission | User lacks permission to deploy to production |

Completion does not lock down the enterable set of values. Users can ignore suggestions, paste text from elsewhere, or invoke the command from a script. Therefore, never use a completion list as a mechanism to protect data or access rights.

## 2. How Autocompletion Works in Spring Shell

In a JLine-based interactive shell, users press Tab to request suggestions based on the command line entered so far. Spring Shell can suggest command names, options, enum values, files, and directories; applications can also supply dynamic suggestions driven by business data. <Link url="https://docs.spring.io/spring-shell/reference/commands/completion.html" title="Spring Shell 4.0.3 — Command Completion"/>.

Example experience:

```text
shell:>deploy --environment st<Tab>
staging
```

When the list contains multiple matches, JLine can display choices for the user to select or continue typing a longer prefix. The completion provider receives the current context and returns proposals. The provider does not execute commands, deploy applications, or persist changes to the system.

Interactive shell Tab completion must be distinguished from OS shell completion. An application invoked directly such as `java -jar app.jar deploy ...` in a script has no interactive input session for pressing Tab. Completion integration for Bash/Zsh/PowerShell is a separate mechanism per shell; do not assume Tab providers in JLine automatically generate completion scripts for every OS shell.

## 3. What Does a Completion Proposal Contain?

A basic suggestion is the string inserted into the command line. Spring Shell represents suggestions with `CompletionProposal`; beyond the value, a proposal can carry metadata helping users distinguish choices.

| Property | Meaning |
| --- | --- |
| `value` | Text inserted into the command line |
| `displayText` | Text displayed in the suggestion list |
| `description` | Short description of the choice |
| `category` | Group/category of the choice |
| `complete` | Proposal completion status flag |
| `dontQuote` | Controls auto-quoting for the value |

You do not need to populate every property for every suggestion. For an environment name, `value` might be `staging` while `description` is `Pre-release testing environment`. For file paths containing spaces, value quoting must match the parser and shell escaping rules.

## 4. Static Suggestions vs. Dynamic Suggestions

Static suggestions fit when the value set rarely changes and is known at compile time, such as an output format enum:

```java
public enum OutputFormat {
    TABLE,
    JSON,
    YAML
}
```

Spring Shell 4 provides `EnumCompletionProvider` to suggest enum constants. `FileNameCompletionProvider` suggests files and directories relative to the current working directory; `CompositeCompletionProvider` combines multiple providers. `DefaultCompletionProvider` handles default suggestions for enum options and option prefixes. <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/EnumCompletionProvider.html" title="EnumCompletionProvider API"/>.

Dynamic suggestions fit when data comes from configuration, a project catalog, an environment list, or resources the current user is allowed to access. For instance, environments may be created or deactivated while the application is running; hence the list should be fetched from a service rather than hard-coded.

## 5. Creating a `CompletionProvider` in Spring Shell 4.x

In Spring Shell 4, `CompletionProvider` is a functional interface accepting `CompletionContext` and returning `List<CompletionProposal>`. You can register the provider as a Spring bean and reference the bean name from the `completionProvider` attribute of `@Command`.

Suppose the application has a service supplying the list of active environments:

```java
import java.util.List;

public interface EnvironmentCatalog {

    List<String> activeEnvironmentNames();

    boolean isActive(String environment);
}
```

Provider filtering environments by the prefix the user is typing:

```java
import java.util.List;
import java.util.Optional;
import org.springframework.shell.core.command.completion.CompletionContext;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.stereotype.Component;

@Component("environmentCompletion")
public class EnvironmentCompletionProvider implements CompletionProvider {

    private final EnvironmentCatalog catalog;

    public EnvironmentCompletionProvider(EnvironmentCatalog catalog) {
        this.catalog = catalog;
    }

    @Override
    public List<CompletionProposal> apply(CompletionContext context) {
        String prefix = Optional.ofNullable(context.currentWordUpToCursor())
                .orElse("");
        int equalsIndex = prefix.lastIndexOf('=');
        if (equalsIndex >= 0) {
            prefix = prefix.substring(equalsIndex + 1);
        }

        return catalog.activeEnvironmentNames().stream()
                .filter(name -> name.regionMatches(
                        true, 0, prefix, 0, prefix.length()))
                .sorted()
                .map(name -> new CompletionProposal(name)
                        .description("Active environment"))
                .toList();
    }
}
```

In a real command with multiple options, the provider should also inspect `context.getCommandOption()` to determine which option is being completed and select the corresponding suggestion list. For example, `--environment` needs environment names while `--region` needs region codes. If using a single shared command-level provider, distinguish those two contexts so you do not emit wrong suggestions for an option.

Attaching the provider to the command:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DeploymentCommands {

    private final DeploymentService deploymentService;

    public DeploymentCommands(DeploymentService deploymentService) {
        this.deploymentService = deploymentService;
    }

    @Command(name = "deploy", completionProvider = "environmentCompletion")
    public String deploy(
            @Option(longName = "environment")
            @NotBlank
            @Pattern(regexp = "[a-z][a-z0-9-]*") String environment) {

        deploymentService.deploy(environment);
        return "Sent deployment request to " + environment;
    }
}
```

`@Command` points to the command-level completion bean. When a command has multiple parameters needing different suggestions, the provider must inspect the current context to return only matching proposals. The validation annotations in the example serve as the format-checking layer; `DeploymentService` must still verify that the environment is active and the caller is permitted to deploy.

## 6. Completion in Spring Shell 3.x

Spring Shell 3.x has different ways to configure completion depending on the command registration model.

**Programmatic registration** allows configuring completion directly on an option:

```java
import java.util.List;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.shell.CompletionProposal;
// EnvironmentCatalog and DeploymentService are business types of the application.

CommandRegistration.builder()
        .command("deploy")
        .withOption()
            .longNames("environment")
            .completion(context -> catalog.activeEnvironmentNames().stream()
                    .map(CompletionProposal::new)
                    .toList())
            .and()
        .withTarget()
            .function(context -> {
                String environment = context.getOptionValue("environment");
                deploymentService.deploy(environment);
                return "Sent deployment request to " + environment;
            })
            .and()
        .build();
```

**The legacy annotation model** uses `ValueProvider` together with `@ShellOption(valueProvider = ...)`:

```java
import java.util.List;
import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;
import org.springframework.shell.standard.ValueProvider;
import org.springframework.stereotype.Component;

@Component
public class EnvironmentValueProvider implements ValueProvider {

    private final EnvironmentCatalog catalog;

    public EnvironmentValueProvider(EnvironmentCatalog catalog) {
        this.catalog = catalog;
    }

    @Override
    public List<CompletionProposal> complete(CompletionContext context) {
        return catalog.activeEnvironmentNames().stream()
                .map(CompletionProposal::new)
                .toList();
    }
}
```

Legacy command referencing the provider by class:

```java
@ShellComponent
public class LegacyDeploymentCommands {

    private final DeploymentService deploymentService;

    public LegacyDeploymentCommands(DeploymentService deploymentService) {
        this.deploymentService = deploymentService;
    }

    @ShellMethod("Deploy to environment")
    public String deploy(
            @ShellOption(value = "--environment",
                    valueProvider = EnvironmentValueProvider.class)
            String environment) {
        deploymentService.deploy(environment);
        return "Sent deployment request to " + environment;
    }
}
```

**The newer annotation model** in 3.x provides `@OptionValues` to reference a `CompletionProvider` bean by name:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.shell.command.annotation.OptionValues;
import org.springframework.stereotype.Component;

@Component
public class AnnotationDeploymentCommands {

    private final DeploymentService deploymentService;

    public AnnotationDeploymentCommands(DeploymentService deploymentService) {
        this.deploymentService = deploymentService;
    }

    @Command(command = "deploy")
    public String deploy(
            @Option(longNames = "environment")
            @OptionValues(provider = "environmentCompletion") String environment) {
        deploymentService.deploy(environment);
        return "Sent deployment request to " + environment;
    }
}
```

Completion bean declared in a configuration class:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.completion.CompletionProvider;

@Configuration
public class CompletionConfiguration {

@Bean
CompletionProvider environmentCompletion(EnvironmentCatalog catalog) {
    return context -> catalog.activeEnvironmentNames().stream()
            .map(CompletionProposal::new)
            .toList();
}
}
```

Spring Shell 3.x also includes `CompletionResolver` for registering shared resolvers. Choose APIs matching the command model in use; do not mix `ValueProvider` from the legacy model with annotations or packages from Spring Shell 4. <Link url="https://docs.spring.io/spring-shell/reference/completion.html" title="Spring Shell 3.4.1 — Completion"/>.

## 7. Completion Is Not Validation

Suppose a provider suggests three environments:

```text
development
staging
production
```

That list is merely the set of values suggested when the user pressed Tab. The user can still type:

```text
deploy --environment preproduction
```

If `preproduction` is invalid, the command must reject it during validation or service checks. Never assume that because a user did not pick from the completion list, the parser will automatically block that value.

Reasons completion cannot guarantee validity:

- Users can type or paste values without using Tab.
- Scripts and CI call commands directly without any completion step.
- Data may change after the provider generates suggestions.
- A provider may return only a subset to avoid an overly long list.
- Completion may intentionally omit rare values or values only other users may see.

Completion should help users select quickly; validation and business logic must make the final decision.

## 8. Format Checking with Bean Validation

Spring Shell integrates Bean Validation to enforce constraints on command parameters before invoking the method. For example, `@NotBlank` rejects empty or whitespace-only strings; `@Pattern` restricts syntax; `@Size` limits length. <Link url="https://docs.spring.io/spring-shell/reference/commands/validation.html" title="Spring Shell 4.0.3 — Option Validation"/>.

Example validating environment name format:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "deploy", completionProvider = "environmentCompletion")
public String deploy(
        @Option(longName = "environment")
        @NotBlank
        @Size(min = 2, max = 30)
        @Pattern(regexp = "[a-z][a-z0-9-]*") String environment) {

    deploymentService.deploy(environment);
    return "Sent deployment request to " + environment;
}
```

These constraints only verify the shape of the string. They do not know whether the `staging` environment is currently active in the catalog or whether the current user is allowed to deploy there. With Spring Shell, a matching Bean Validation implementation must be on the classpath for constraints to be enforced.

## 9. Checking Dynamic Values in the Service

Dynamic value lists often depend on stored data or current permissions. An environment suggested at 10:00 might be disabled at 10:05. Therefore, the service must re-check before mutating system state.

```java
import org.springframework.stereotype.Service;

@Service
public class DeploymentService {

    private final EnvironmentCatalog catalog;
    private final DeploymentAuthorization authorization;
    private final DeploymentClient client;

    public DeploymentService(
            EnvironmentCatalog catalog,
            DeploymentAuthorization authorization,
            DeploymentClient client) {
        this.catalog = catalog;
        this.authorization = authorization;
        this.client = client;
    }

    public void deploy(String environment) {
        if (!catalog.isActive(environment)) {
            throw new IllegalArgumentException(
                    "Environment does not exist or is inactive: " + environment);
        }
        authorization.requireDeployPermission(environment);
        client.deploy(environment);
    }
}
```

The service verifies current state and access rights right at the business boundary. If data can change concurrently, the deployment operation must also handle errors occurring between the check and calling the target system. Never use a completion provider to perform authorization checks in place of the service.

## 10. Type Conversion Is Also a Separate Step

After parsing, Spring Shell converts tokens into parameter types. If an option has an enum type, the value must convert to an enum constant; if an option is numeric, the string must convert to a number. This is type conversion, not completion.

Example:

```java
public enum OutputFormat {
    TABLE,
    JSON,
    YAML
}

@Command(name = "export")
public String export(@Option(longName = "format") OutputFormat format) {
    return "Format: " + format;
}
```

`EnumCompletionProvider` can suggest `TABLE`, `JSON`, and `YAML`. The enum converter will reject a string that cannot map to an enum constant. However, if the application only allows `JSON` in batch mode, that rule still requires validation or a service check. Successful conversion to a Java type does not prove the value fits business state.

## 11. Designing Helpful and Safe Completion

A good provider should:

- Filter by the typed prefix instead of returning an entire large catalog.
- Suggest only values the current user can use or view.
- Sort results consistently and limit proposal counts when data is large.
- Return an empty list when there are no matches instead of emitting unrelated values.
- Use descriptions to distinguish values with similar names.
- Avoid slow network calls or heavy queries on every Tab press; consider time-bounded caching when data fits.
- Never include secrets, tokens, passwords, or unauthorized resources in proposals.

If a provider needs the current project, region, or user state, retrieve it from an appropriate context/service. Do not rely on global static variables that can leak data across sessions. Also avoid logging entire command lines if they may contain secrets.

## 12. Completion in Interactive and Non-Interactive Modes

| Environment | Input style | Role of completion |
| --- | --- | --- |
| JLine interactive shell | User types line by line and presses Tab | Completion provider proposes commands, options, and values |
| IDE console | Depends on whether the console forwards Tab and supports terminal features | May be restricted; test in a real terminal |
| Single command run from terminal | Command and arguments passed directly at launch | No command-input loop to press Tab |
| Script/CI | Arguments generated by script or pipeline | Does not rely on completion; validation must work independently |

Accordingly, commands need clear error messages when run non-interactively. Script users need to know which option failed, which values are accepted, and which exit code is returned. Completion is a convenience for interactive shell input.

## 13. Testing Completion and Validation Separately

Do not use a single test to claim both completion and validation are correct. The two mechanisms have different inputs, timing, and outcomes.

**Provider unit tests** verify:

- An empty prefix returns permitted choices.
- The `st` prefix returns only values starting with `st`.
- No matches returns an empty list.
- Proposals have accurate `value` and description.
- Unauthorized items do not appear in suggestions.
- The provider performs no writes or deployments.

**Validation integration tests** pass values directly into the command without using the completion list. Test empty strings, invalid patterns, non-existent values, and valid values. Confirm the command does not invoke the service when Bean Validation fails.

**Service integration tests** verify that an environment deactivated after suggestion is still rejected, and an unauthorized user cannot deploy even if they know the environment name.

**End-to-end tests** use an interactive JLine/terminal to confirm Tab displays proposals. For scripts, run the JAR with hand-typed arguments and confirm validation works without completion.

Spring Shell 4 provides `ShellTestClient`, `ShellScreen`, and `ShellAssertions` to simulate command input and assert output. They are useful for execution behavior; Tab key behavior should still be verified in an environment with an appropriate JLine terminal. <Link url="https://docs.spring.io/spring-shell/reference/testing.html" title="Spring Shell 4.0.3 — Testing"/>.

## 14. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Tab shows no suggestions | Application is not running with a JLine shell or provider is not attached | Check runner/dependencies and command configuration |
| Suggestions not filtered by prefix | Provider ignores `CompletionContext` | Filter using the current word up to the cursor |
| Users can still run values outside the list | Only completion was implemented, without validation | Add Bean Validation and service-level checks |
| Suggestions include resources user cannot view | Provider pulls global catalog without permission filtering | Filter by current user/session |
| Suggested values are stale | Data changed after completion ran | Re-check state when the command executes |
| Provider slows down the shell | Network queries or full data loads on every Tab press | Filter at source, cap results, use appropriate caching |
| Completion API fails to compile after upgrade | Mixing 3.x `ValueProvider` with 4.x `CompletionProvider` | Update packages and provider attachment for the version |
| Script gets no suggestions | Tab completion is only for interactive shells | Write scripts with explicit values and rely on validation |

## 15. Comprehensive Practice Lab

Build a `deploy` command with environment name completion and independent validation:

1. Create `EnvironmentCatalog` returning the list of active environments.
2. Create a completion provider filtering environment names by the prefix the user types.
3. Attach the provider to the command using the Spring Shell API of your project version.
4. Add `@NotBlank`, `@Size`, or `@Pattern` to validate environment name format.
5. In `DeploymentService`, check that the environment is still active and the user has deploy permission.
6. Press Tab to see suggestions `development`, `staging`, `production`.
7. Manually type an invalid-format name and a valid-format but non-existent name; confirm both are rejected at the appropriate layer.
8. Run the command in a script with one valid value and one invalid value, confirming validation still works without Tab.
9. Write unit tests for the provider, integration tests for validation and the service, plus end-to-end tests for the interactive shell.

After this lab, you should be able to explain why suggestions are not an allowlist, why validation must run even when the user picks a suggestion, and why the service must still verify permissions and current state.

## 16. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Concepts | Distinguish completion, parsing, conversion, validation, and authorization |
| Completion provider | Read context and return proposals matching the prefix |
| Versions | Use `ValueProvider`/per-option completion properly in 3.x or `CompletionProvider` in 4.x |
| Dynamic suggestions | Filter by catalog and current user's permissions |
| Validation | Reject invalid input even when the user skips Tab or types manually |
| Business logic | Re-check state and permissions inside the service |
| Execution mode | Distinguish JLine interactive mode from non-interactive command/script runs |
| Testing | Maintain separate tests for provider, validation, and service |

## References

- [Spring Shell 3.4.1 — Completion](https://docs.spring.io/spring-shell/reference/completion.html)
- [Spring Shell 3.4.3 — `ValueProvider` API](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/standard/ValueProvider.html)
- [Spring Shell 3.1 — `@OptionValues` API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/annotation/OptionValues.html)
- [Spring Shell 4.0.3 — Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html)
- [Spring Shell 4.0.3 — `CompletionProvider` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html)
- [Spring Shell 4.0.3 — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
