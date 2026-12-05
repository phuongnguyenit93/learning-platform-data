# Checking Completion Generator Command Support by Version

Spring Shell provides several autocompletion mechanisms, though not every mechanism exists in every version. In particular, the built-in `completion bash` command previously used to generate Bash completion scripts in Spring Shell 3 was removed in Spring Shell 4. If you follow old guides with 4.x dependencies, that command is no longer provided by the framework.

Before configuring completion, determine the exact Spring Shell version resolved by Maven or Gradle. Then distinguish between two goals: suggestions when the user presses Tab inside the interactive shell, and generating scripts so an OS shell like Bash can autocomplete on the command line. Those two goals have different lifecycles and APIs.

## 1. Two Types of Completion to Check Separately

Spring Shell supports completion in two contexts:

| Type | Where does the user interact? | Mechanism |
|---|---|---|
| Interactive completion | Inside a running Spring Shell session; user types a command and presses Tab | The active shell asks providers to generate proposals for commands, options, or option values |
| OS shell completion | In Bash or an OS shell before the Spring Shell program starts | An OS shell integration script looks up commands and suggests tokens when the user presses Tab |

For example, when at the Spring Shell prompt:

```text
shell:>deploy --environment <Tab>
```

This is interactive completion. Spring Shell is running and can invoke Java providers to suggest `dev`, `staging`, or `prod`.

In Bash, the user can type the executable name before the program launches:

```bash
./admin-cli <Tab>
```

This is OS shell completion. Bash needs a completion function or script loaded into the shell. The `completion bash` command in Spring Shell 3 helped generate a script for this case.

Do not use the presence of one completion type to conclude the other is also supported. An application can have Tab completion inside a JLine session while having no command to generate a Bash script.

## 2. Identifying the Resolved Spring Shell Version

Reading the version in `pom.xml`, `build.gradle`, or a property is only the first step. Parent POMs, BOMs, dependency management, and transitive dependencies can determine the final version. Inspect the dependency graph of the exact module running the CLI.

### Maven

In the directory containing `pom.xml`, run:

```bash
# Linux or macOS
./mvnw dependency:tree -Dincludes=org.springframework.shell

# Windows
mvnw.cmd dependency:tree -Dincludes=org.springframework.shell
```

Look for `org.springframework.shell` artifacts, such as `spring-shell-core`, `spring-shell-jline`, or the starter used by the application. Record the resolved version and verify whether all Spring Shell artifacts belong to the same version line.

### Gradle

For the runtime classpath:

```bash
# Linux or macOS
./gradlew dependencyInsight \
    --dependency spring-shell-core \
    --configuration runtimeClasspath

# Windows
gradlew.bat dependencyInsight --dependency spring-shell-core --configuration runtimeClasspath
```

If the project does not declare `spring-shell-core` directly because it uses a starter, `dependencyInsight` still displays core as a transitive dependency. You can view the entire runtime graph with:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

### Record Version Details Before Consulting Docs

| Detail | What to record |
|---|---|
| Spring Shell | Actual version of `spring-shell-core` and starter |
| Shell runtime | Whether `spring-shell-jline` or a JLine provider is present |
| Build | Maven or Gradle, which BOM or dependency management controls the version |
| Completion target | Tab inside Spring Shell session or completion in Bash/Zsh |

Do not pull versions from the default documentation landing page if it does not match your dependency graph. The default page may point to a newer stable branch while your application still runs an older branch.

## 3. Support Matrix by Version

Spring Shell 3.3.4 and 3.4.x documentation describe the built-in command to generate Bash scripts. The Spring Shell 4 Migration Guide confirms the `completion` command was removed in v4.

| Version | Interactive completion | Built-in OS script generator command |
|---|---|---|
| Spring Shell 3.3.x | `CompletionResolver`, `ValueProvider`, `@ShellOption(valueProvider = ...)`, and per-option completion | Built-in `completion bash` command; 3.3.4 docs support Bash only |
| Spring Shell 3.4.x | Still uses the v3 completion model | Still includes built-in `completion bash` per 3.4.x docs |
| Spring Shell 4.0.0+ | Uses command-level `CompletionProvider`; providers can inspect multi-option context | `completion` command removed; applications configure integration with Bash, Zsh, or other shells themselves |
| Spring Shell 4.0.1+ | Adds `DefaultCompletionProvider` | Does not restore `completion bash` |
| Spring Shell 4.0.4 | Uses the v4 completion model | No built-in script generator command |

Spring Shell 4.0.4 is the stable release used as the baseline in this article's examples. Check the corresponding release and documentation if your project's dependencies are on another version.

## 4. Checking the `completion bash` Command in Spring Shell 3

In the 3.3 branch, the `completion` command has a `bash` subcommand to generate a script for Bash. Official documentation describes this as OS-level completion, currently implemented only for Bash.

When running a Spring Shell 3.3.x or 3.4.x application, you can inspect the built-in command list with:

```text
shell:>help
```

The list may include an entry:

```text
completion bash    Generate bash completion script
```

Try invoking:

```text
shell:>completion bash
```

This command generates the Bash script content. Save and integrate the script according to your team's shell deployment approach, then open a new Bash session or reload configuration to verify completion at the OS prompt.

If the command does not appear in `help`, check the resolved version before concluding the feature does not exist. The application might be running v4, built-in commands might be disabled by configuration, or a different packaging configuration might be active. `help` is a useful runtime check, but the dependency graph is the authoritative source for determining the version.

## 5. Why Not Call `completion bash` in Spring Shell 4?

Spring Shell 4 removed the built-in `completion` command. The Migration Guide explicitly states that configuring completion is left to users based on their preferred shell such as Bash or Zsh.

Therefore, when running Spring Shell 4:

```text
shell:>help
```

do not expect the built-in command list to contain `completion bash`. The command:

```text
shell:>completion bash
```

will not be recognized by Spring Shell 4 unless your own application explicitly registers a command with that name.

Removing the command does not mean the framework removed all interactive completion. Spring Shell 4 still supports completion in the JLine-based shell, though provider APIs and configuration changed. Generating scripts for Bash/Zsh is the separate responsibility of your application or your chosen shell integration tool.

## 6. Interactive Completion in Spring Shell 3

In Spring Shell 3, completion can be provided at the option level. With the annotation model, `ValueProvider` is attached to `@ShellOption`:

```java
import java.util.List;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellOption;
import org.springframework.shell.standard.ValueProvider;
import org.springframework.stereotype.Component;

@Component
class EnvironmentValues implements ValueProvider {

    @Override
    public List<CompletionProposal> complete(CompletionContext context) {
        return List.of(
                new CompletionProposal("dev"),
                new CompletionProposal("staging"),
                new CompletionProposal("prod"));
    }
}

@ShellComponent
class DeploymentCommands {

    @ShellMethod("Deploy the application")
    public String deploy(
            @ShellOption(valueProvider = EnvironmentValues.class) String environment) {
        return "Deploy to " + environment;
    }
}
```

In v3, a provider accepts `CompletionContext` and returns a list of `CompletionProposal` instances. For annotation-based commands, `ValueProvider` must be registered as a bean. Programmatic `CommandRegistration` can also declare completion directly on options via the builder API.

Alongside per-option providers, v3 also has `CompletionResolver` for handling shared suggestions. This model works well when each option has an independent value set, but struggles when suggestions depend simultaneously on multiple options of the same command.

The `ShellMethod`, `ShellOption`, and `ValueProvider` APIs in the example above belong to the v3 model. Do not copy those imports or annotations verbatim into Spring Shell 4.

## 7. Interactive Completion in Spring Shell 4

Spring Shell 4 moves to command-level providers. The new interface is:

```java
org.springframework.shell.core.command.completion.CompletionProvider
```

`CompletionProvider` is a functional interface taking `CompletionContext` and returning `List<CompletionProposal>`. The provider is registered as a Spring bean, then bound to a command method via the `completionProvider` attribute of `@Command`.

Example:

```java
import java.util.List;

import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.EnumCompletionProvider;
import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

enum Environment {
    DEV, STAGING, PROD
}

@Configuration
class DeploymentCompletionConfiguration {

    @Bean
    CompletionProvider deploymentCompletionProvider() {
        CompletionProvider environmentProvider =
                new EnumCompletionProvider(Environment.class, "--environment");

        CompletionProvider projectProvider = context -> {
            var option = context.getCommandOption();
            if (option != null && option.isOptionEqual("project")) {
                return List.of(
                        new CompletionProposal("--project=alpha"),
                        new CompletionProposal("--project=beta"));
            }
            return List.of();
        };

        return new CompositeCompletionProvider(environmentProvider, projectProvider);
    }
}
```

Attaching the provider to the command:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class DeploymentCommands {

    @Command(
            name = "deploy",
            description = "Deploy the application",
            completionProvider = "deploymentCompletionProvider")
    public String deploy(
            @Option(longName = "environment") Environment environment,
            @Option(longName = "project") String project) {
        return "Deploy " + project + " to " + environment;
    }
}
```

In this example, `EnumCompletionProvider` proposes enum values for the `--environment` option. `projectProvider` inspects the current option in `CompletionContext` and proposes project names. `CompositeCompletionProvider` combines multiple providers for the same command.

In the programmatic model, you can attach a provider using `Command.Builder.completionProvider(...)`. This replaces v3's per-option completion configuration.

## 8. API Differences to Check When Upgrading

| Spring Shell 3 | Spring Shell 4 | Notes |
|---|---|---|
| `ValueProvider` | `CompletionProvider` | Shifts from per-option value provider to command-level provider |
| `@ShellOption(valueProvider = ...)` | `@Command(completionProvider = "beanName")` | Binds provider to the command method |
| `EnumValueProvider` | `EnumCompletionProvider` | Built-in class renamed |
| `FileValueProvider` | `FileNameCompletionProvider` | Built-in class renamed |
| `@OptionValues` (if present in old code) | Removed | Do not use this annotation in v4 |
| `CommandRegistration` per-option completion | `Command.Builder.completionProvider(...)` | Configuration moved to command-level provider |
| Built-in `completion bash` | Gone | Integrate OS shell completion yourself |

`CompletionProvider` gives access to the entire command's `CompletionContext`, including the current option and words already entered by the user. This enables cross-option dependent suggestions, such as a project list changing based on `--environment`.

Certain built-in v4 providers have specific version milestones:

- `EnumCompletionProvider` available since `4.0.0`.
- `CompositeCompletionProvider` available since `4.0.0`.
- `DefaultCompletionProvider` available since `4.0.1`; this provider supports suggestions for enum options and context-based option prefixing.

When code fails to compile due to missing classes, check the package and Javadoc version. Do not simply rename classes while keeping v3's `@ShellOption` provider binding.

## 9. Tab Completion in v4 Requires a JLine-Based Shell

Spring Shell 4 separates core from JLine. By default, core can use `SystemShellRunner` based on `java.io.Console`; this runner provides basic console functionality without advanced features like history, Tab completion, and rich text.

To use interactive Tab completion, the application needs a JLine-based shell. In v4, you can add `spring-shell-jline` or use a Spring Shell starter that integrates the appropriate JLine provider.

Verify dependencies:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.shell,org.jline
```

With Gradle:

```bash
./gradlew dependencyInsight --dependency spring-shell-jline --configuration runtimeClasspath
```

Once you confirm the JLine runner is active, run the application in a real terminal and test pressing Tab at various positions:

```text
shell:>dep<Tab>
shell:>deploy --environment <Tab>
shell:>deploy --project=<Tab>
```

If `CompletionProvider` is already declared yet Tab does not respond, check the shell runner and JLine dependency before modifying provider logic. A Java provider will not automatically turn `SystemShellRunner` into a JLine shell.

## 10. Step-by-Step Support Verification Workflow

Follow these steps in order to avoid confusing version mismatches with configuration bugs:

1. **Resolve the version:** use Maven or Gradle to determine the actual `spring-shell-core` version.
2. **Open the matching documentation:** check Reference Documentation and Javadoc for that exact version branch.
3. **Check built-in commands:** run `help` and see whether `completion bash` exists.
4. **Clarify the goal:** determine whether you need interactive Tab or script completion for Bash/Zsh.
5. **Verify runtime:** if Tab is needed, confirm a JLine-based shell is running.
6. **Verify API:** v3 uses `ValueProvider`/`@ShellOption`; v4 uses `CompletionProvider`/`@Command`.
7. **Verify behavior:** test completion with real inputs, including command prefixes, options, and option values.

Decision flowchart:

```mermaid
flowchart TD
    A[Spring Shell version identified?] -->|No| B[Inspect dependency tree]
    B --> C{Resolved version}
    A -->|Yes| C
    C -->|3.x| D{Completion target?}
    C -->|4.x| E{Completion target?}
    D -->|Bash script| F[Use built-in completion bash]
    D -->|Interactive Tab| G[Use v3 completion API]
    E -->|Bash / Zsh script| H[Configure shell integration manually]
    E -->|Interactive Tab| I{Running JLine shell?}
    I -->|No| J[Add spring-shell-jline or JLine starter]
    J --> K[Use command-level CompletionProvider]
    I -->|Yes| K
    F --> L[Test in target shell]
    G --> L
    H --> L
    K --> L
```

## 11. Testing Commands and Providers

Completion testing should be split into three layers:

**Version API checks:** build the project to verify classes, packages, and annotations exist in dependencies. For instance, if v4 code still imports `org.springframework.shell.standard.ValueProvider`, the compiler will fail because that API belongs to the v3 model.

**Provider logic checks:** invoke the provider with `CompletionContext` instances representing each input position and verify the returned `CompletionProposal` list. Test the current option, typed prefixes, and empty-proposal cases.

**Shell integration tests:** run the application with the real runner. For interactive completion, use JLine and press Tab. For v3 Bash completion, run `completion bash`, save the script, and source it in Bash to test completing the executable name along with commands/options.

Suggested test matrix:

| Case | How to test | Expected result |
|---|---|---|
| Spring Shell 3.3.x, Bash | Invoke `completion bash` | Outputs Bash script content |
| Spring Shell 3.3.x, interactive | Press Tab on an option value with `ValueProvider` | Displays values returned by the provider |
| Spring Shell 4.x, built-in command | Run `help` and look for `completion bash` | Built-in command does not exist |
| Spring Shell 4.x, v4 API | Build a command using `CompletionProvider` | Compiles cleanly with the right packages |
| Spring Shell 4.x, SystemShellRunner | Press Tab | No advanced Tab completion features |
| Spring Shell 4.x, JLine runner | Press Tab on commands and options | Displays matching proposals |
| Spring Shell 4.x, Bash integration | Test custom shell script | Bash completion works per the app's script |

When writing automated tests, do not merely assert that the provider returns a non-empty list. Assert the exact values, the exact option, and that no suggestions from other contexts leak in.

## 12. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `completion bash` reports command not found | Application uses Spring Shell 4 | Do not invoke the built-in generator; consult the migration guide and configure OS shell integration yourself |
| v4 code cannot find `ValueProvider` | Using v3 completion API | Switch to `CompletionProvider` and `@Command.completionProvider` |
| `@ShellOption(valueProvider = ...)` fails to compile | Legacy annotation does not exist in v4 | Use `@Option` and a command-level provider |
| `EnumValueProvider` not found | Class renamed in v4 | Use `EnumCompletionProvider` |
| `FileValueProvider` not found | Class renamed in v4 | Use `FileNameCompletionProvider` |
| Provider is valid but Tab does not respond | Running `SystemShellRunner` or missing JLine | Check `spring-shell-jline` and the active runner |
| Suggestions only work for one option, ignoring others | Provider designed with v3 model or inspecting only one option | Use `CompletionContext` inside a v4 command-level provider |
| Javadoc page lacks the expected class | Viewing wrong branch or version | Cross-check dependency tree version against Javadoc URL branch |
| `help` does not show expected command | Command disabled, hidden, or unregistered | Check configuration and command registry; never infer version solely from `help` |

## 13. Practice Exercise

You are assigned to maintain a CLI upgraded from Spring Shell 3.3.4 to 4.0.4. Users report that the `completion bash` command no longer runs and value suggestions for the `--environment` option stopped working.

Perform the following tasks:

1. Check Maven or Gradle to confirm the actual version of `spring-shell-core`.
2. Run `help` on the 3.3.4 application (or consult 3.3.4 docs) and confirm the role of `completion bash`.
3. Cross-reference the v4 Migration Guide and document why the built-in command was removed.
4. Locate all `ValueProvider`, `@ShellOption(valueProvider = ...)`, and `@OptionValues` usages in the legacy code.
5. Migrate the necessary logic to a command-level `CompletionProvider`.
6. Use `EnumCompletionProvider` for the `--environment` option and verify the version milestone of this provider.
7. Confirm the runtime uses a JLine-based shell before testing Tab completion.
8. Propose how to supply Bash completion after the upgrade, explicitly noting which scripts or integrations the application must manage itself.
9. Write tests for the provider and an integration test in the JLine shell.

**Deliverables:** a v3/v4 API comparison table, dependency tree output, new provider code, Tab test results, and a replacement plan for the Bash script.

## 14. Checklist Before Concluding Completion Is Supported

- [ ] Checked the resolved `spring-shell-core` version.
- [ ] Opened documentation and Javadoc matching that exact version branch.
- [ ] Determined whether interactive Tab or OS shell completion is needed.
- [ ] For Spring Shell 3.x, verified the `completion bash` command and its Bash-only scope.
- [ ] For Spring Shell 4.x, did not assume the built-in `completion` command still exists.
- [ ] For v4, migrated providers from `ValueProvider` to `CompletionProvider`.
- [ ] Migrated configuration from `@ShellOption(valueProvider = ...)` to `@Command(completionProvider = ...)`.
- [ ] Replaced legacy `EnumValueProvider`/`FileValueProvider` classes with their v4 counterparts.
- [ ] If Tab is needed, verified the application runs a JLine-based shell.
- [ ] If Bash/Zsh completion is needed in v4, prepared an app-managed shell integration plan.
- [ ] Tested the provider across multiple input contexts and verified in a real runtime.

## References

- [Spring Shell 3.3.4 — Completion](https://docs.spring.io/spring-shell/reference/3.3/completion.html)
- [Spring Shell 3.3.4 — Built-in `completion` command](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/completion.html)
- [Spring Shell 3.4.3 — Completion](https://docs.spring.io/spring-shell/reference/3.4/completion.html)
- [Spring Shell 4 — Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html)
- [Spring Shell v4 Migration Guide — Command Completion and removal of `completion`](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell API — `CompletionProvider`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html)
- [Spring Shell API — `DefaultCompletionProvider`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/DefaultCompletionProvider.html)
- [Spring Shell API — `Command`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
