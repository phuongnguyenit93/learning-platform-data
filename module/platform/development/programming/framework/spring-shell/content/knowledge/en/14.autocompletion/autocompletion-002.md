# Distinguishing JLine Completion from OS Shell Completion

When pressing `Tab` while typing a command, users may see command names, options, enum values, or paths suggested. However, the `Tab` key itself does not decide which mechanism generates those suggestions. The component currently receiving keyboard input is what makes that decision.

In an interactive Spring Shell application, JLine can read the input line and ask Spring Shell to provide completion proposals. When the user is at a PowerShell, Bash, or Zsh prompt preparing to launch the program, the operating system shell handles completion instead. Both mechanisms can support the same CLI application, yet they operate at different times and in different scopes.

## Learning Objectives

After this lesson, you can:

- Distinguish between the terminal emulator, operating system shell, Spring Shell runtime, and JLine.
- Identify which component receives the `Tab` key at each stage of using a CLI.
- Explain how JLine completes commands, options, and values inside a Spring Shell session.
- Explain how Bash, PowerShell, or Zsh completes executable names and arguments before running the program.
- Distinguish an application's completion provider from completion scripts installed in the OS shell.
- Recognize the difference between interactive completion and completion when running a CLI in command-line mode.
- Design, implement, and test completion for the appropriate target environment.

## 1. Why Distinguish Between the Two Mechanisms?

Suppose a development team maintains a tool named `support-cli`. The tool provides an interactive session with commands such as `customer list`, `report export`, and `server connect`.

Users can press `Tab` in two different places:

**Before the application starts**, at the OS shell prompt:

```text
PS C:\tools> support-cli --<TAB>
```

or:

```text
$ support-cli --<TAB>
```

Here, PowerShell or Bash is parsing the command line. If the shell has a completion definition for `support-cli`, it can suggest startup options, file paths, or arguments supported by the program.

**After the application is running**, at the Spring Shell prompt:

```text
support:> customer <TAB>
```

Here, the Java process is receiving input. If the application uses JLine, JLine handles the `Tab` key and asks Spring Shell to find commands or values matching the current context.

Both situations share the same keystroke, yet they differ in the handling component, suggestion data source, quoting rules, and implementation approach.

## 2. Participating Components

| Component | Role | Generates completion? |
|---|---|---|
| Terminal emulator | Renders text, sends keystrokes and terminal data | Usually does not decide suggestion content |
| Operating system shell | Parses commands at the OS prompt and launches processes | Yes, via completion functions/scripts or its own integration mechanism |
| JVM and Spring Shell runtime | Manages application commands and executes business logic | Provides metadata and suggestion sources for application completion |
| JLine | Reads interactive lines, edits input, and invokes in-process completion | Yes, when the application uses a JLine-based shell |
| Completion provider | Produces lists of suggested values based on command context | Yes, but only when invoked by the corresponding completion mechanism |

A terminal emulator such as Windows Terminal or a Linux terminal mainly forwards keystrokes to the foreground process and renders output. It does not inherently know that `customer list` is a Spring Shell command or that `--profile` is an application option.

An OS shell such as PowerShell, Bash, or Zsh manages the command line used to launch programs. When a Java process runs interactively and reads input from the terminal, the parent shell is typically waiting for that process to exit. At that point, the parent shell does not parse each character the user types at the `support:>` prompt.

JLine operates inside the application process. It reads the input line, manages the cursor and history, and connects the `Tab` key to a completer. Spring Shell provides command information and completion proposals for JLine to present.

## 3. How Does JLine Completion Work?

In an interactive session using JLine, the basic flow is as follows:

```mermaid
flowchart TD
    U[User presses Tab at Spring Shell prompt] --> T[Terminal emulator sends key]
    T --> J[JLine LineReader receives input]
    J --> C[Completer analyzes cursor position and current line]
    C --> S[Spring Shell completion integration]
    S --> M[Command metadata, options, and completion provider]
    M --> P[List of completion proposals]
    P --> J
    J --> O[Display or insert candidates into input line]
```

For example, the user is typing:

```text
support:> customer <TAB>
```

Spring Shell can suggest commands starting with `customer`, such as:

```text
customer list
customer find
customer disable
```

Once the user enters the command name and moves on to options:

```text
support:> customer find --<TAB>
```

completion can suggest the options declared for the `customer find` command.

When the cursor is at the value position:

```text
support:> customer find --status <TAB>
```

the application can suggest statuses such as `active`, `disabled`, or `pending` if a matching completion source has been configured.

JLine is responsible for interacting with the input line and displaying candidates. Spring Shell understands command and option structure and supplies the appropriate information. The application's completion provider can contribute business data such as environment names, customer IDs, or deployment profiles.

## 4. Suggestion Sources in Spring Shell

In-app completion can draw data from multiple sources:

- **Command metadata:** registered command names, aliases, and options.
- **Data types:** enum values or types with a defined set of choices.
- **Filesystem:** files and directories at the current location.
- **Business data:** environments, tenants, cluster names, or resource IDs.
- **Session state:** values depending on the connected user, selected workspace, or login state.

For example, the `deploy` command has an `--environment` option. When the user presses `Tab` at the option's value, the application can propose `dev`, `staging`, and `production`.

In Spring Shell 3.x, completion can be built via `CompletionContext` and `CompletionProposal`. With programmatic command registration, completion can be attached per option; with the legacy annotation model, `ValueProvider` supplies values for options. The exact API depends on the command model and minor version.

In Spring Shell 4.x, completion is organized at the command level via `CompletionProvider`. The 4.x documentation includes built-in providers such as `EnumCompletionProvider`, `FileNameCompletionProvider`, and `CompositeCompletionProvider`; custom providers can be registered as beans and referenced from `@Command`. See the [Spring Shell 4.0.4 completion documentation](https://docs.spring.io/spring-shell/reference/commands/completion.html).

Abbreviated example using the 4.x annotation model:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.stereotype.Component;

@Component
public class DeploymentCommands {

    @Command(
            name = "deploy",
            description = "Deploy the application",
            completionProvider = "environmentCompletionProvider")
    public String deploy(
            @Option(longName = "environment") String environment) {
        return "Deploying to " + environment;
    }
}

@Component
class DeploymentCompletionConfiguration {

    @Bean
    CompletionProvider environmentCompletionProvider() {
        return context -> List.of(
                new CompletionProposal("dev"),
                new CompletionProposal("staging"),
                new CompletionProposal("production"));
    }
}
```

This is a static provider example to illustrate the contract. In a real application, the environment list may be read from configuration or a service. The provider only generates suggestions; the command must still check whether the environment exists and whether the user has permission to deploy at execution time.

## 5. How Does OS Shell Completion Work?

The OS shell completes the command line before the process is launched. Each shell has its own registration mechanism:

| OS shell | Common mechanism |
|---|---|
| Bash | Completion functions and `complete`, typically loaded from a completion script |
| Zsh | Completion functions and completion definitions loaded into the completion system |
| PowerShell | `Register-ArgumentCompleter` or a module supplying an argument completer |
| Fish | Completion definitions using Fish syntax |

For example, Bash can register a function to suggest options for the `support-cli` executable:

```bash
_support_cli_complete() {
    local current="${COMP_WORDS[COMP_CWORD]}"
    COMPREPLY=( $(compgen -W "--help --version --config" -- "$current") )
}

complete -F _support_cli_complete support-cli
```

This is a Bash completion function. The user loads the script into Bash; when typing `support-cli --` and pressing `Tab`, Bash invokes `_support_cli_complete` and displays the defined options.

The function above only demonstrates static completion for executable-level options. It does not call JLine, cannot access the `support:>` prompt, and does not automatically know Spring Shell's internal command list.

For PowerShell, you can register a completer with `Register-ArgumentCompleter`. For Zsh or Fish, you must use their respective completion formats. A Bash script does not automatically work in PowerShell or Zsh.

## 6. Spring Shell Can Support OS Shell Completion

Spring Shell 3.x distinguishes interactive session completion from command-line completion. In the 3.4.1 documentation, interactive completion uses completion context and proposals inside the running shell; command-line completion requires integrating with an OS shell such as Bash. The documentation also notes current command-line completion support for Bash.

Spring Shell 3.x provides the built-in `completion` command to generate scripts usable with OS shells. The built-in command documentation describes the Bash implementation and how to use the `bash` subcommand. This is useful when users want suggestions directly at the OS prompt or when the application is used as a command-line tool without opening a REPL.

General workflow:

1. Run the application with the built-in command that generates the completion script.
2. Save the generated script to a location matching user or system configuration.
3. Source the script in Bash configuration or install it according to the environment's completion mechanism.
4. Open a new shell or reload configuration.
5. Type the executable name and press `Tab` to verify candidates.

Generating a script does not mean the script is automatically installed into every shell on the machine. Users still need to source or install the script according to the target shell's mechanism. For PowerShell, Zsh, or Fish, confirm whether the Spring Shell version supports them directly or whether you need to write a custom completion definition.

See [Completion in Spring Shell 3.4.1](https://docs.spring.io/spring-shell/reference/completion.html) and [built-in completion command](https://docs.spring.io/spring-shell/reference/commands/builtin/completion.html).

## 7. Comparing JLine Completion and OS Shell Completion

| Criterion | JLine completion | OS shell completion |
|---|---|---|
| Timing | After the Spring Shell application is running and receiving input | Before the executable or command is launched |
| Component receiving `Tab` | JLine inside the Java process | Bash, Zsh, PowerShell, Fish, etc. |
| Syntax understanding scope | Commands and options inside the Spring Shell session | Executable syntax and arguments known to the outer shell |
| Candidate source | Spring Shell metadata, completion providers, application state | Completion scripts, functions, modules, or helper programs |
| Context | Prompt such as `support:>` | Prompt such as `$` or `PS C:\>` |
| Quoting/escaping rules | Application's parser and terminal integration | OS shell's quoting/escaping rules |
| Setup | JLine/Spring Shell dependencies and configuration | Script or module loaded/installed in the user's shell |
| Platform scope | Follows JLine and supported terminals | Shell-specific; scripts are usually not portable across Bash, PowerShell, Zsh, and Fish |
| Running non-interactive scripts | No `Tab` interaction inside a REPL session | Can complete while the user composes the script or command in the shell before running |

The core difference is where command-line parsing takes place. JLine operates inside the application; the OS shell operates outside the application.

## 8. Both Mechanisms Can Coexist

A well-designed CLI can provide both layers of completion.

**At the OS shell:** users get suggestions for the executable name, startup options, configuration paths, or arguments used to choose the execution mode.

**At the Spring Shell prompt:** users get suggestions for business commands, command options, enum values, resource names, or data dependent on application state.

Example:

```text
# Bash completes the executable and startup option
$ support-cli --config ./<TAB>

# After the application starts, JLine completes internal commands
support:> customer <TAB>

# JLine continues completing option values
support:> deploy --environment <TAB>
```

These lines illustrate two interaction layers. A Bash completion script does not automatically invoke completion providers inside the REPL. To share a candidate list, the development team needs a shared data source or protocol, then wires it separately to each mechanism.

For example, the environment list can reside in a shared service or configuration file. JLine's completion provider reads that list in-process. A Bash completion function can invoke a dedicated completion mode on the executable to fetch candidates. Both adapters share the same data while still formatting output as required by each shell.

## 9. Distinguishing Completion from Parsing and Validation

Completion only suggests values that may be used. It does not guarantee that a value remains valid when the command executes.

For example, a provider suggests the `production` environment. Later, the environment is disabled or the user loses access permissions. The user can still type `production` manually, or a stale candidate may remain on the command line. The command must re-check status and permissions when running.

| Mechanism | Question answered |
|---|---|
| Completion | What values can the user enter next? |
| Parser | How is the command line split into command, options, and arguments? |
| Conversion | Which Java type is each token converted to? |
| Validation | Does the value satisfy input constraints? |
| Authorization/business logic | Is the user allowed to perform the action with the current data? |

Do not use completion as a security boundary. Omitting a value from the suggestion list does not prevent a user from typing it directly. Permission checks and business rules must happen in the service or corresponding domain layer.

## 10. Quoting and Escaping Differ Between the Two Layers

When a candidate contains spaces or special characters, the completion mechanism must insert text matching the parser of whichever layer receives the command line.

For example, a file name:

```text
monthly sales report.csv
```

At the Spring Shell prompt, JLine completion must coordinate with Spring Shell's parser to insert the candidate so that when the user presses Enter, the parser treats it as a single value.

At the Bash prompt, the completion function must produce candidates according to Bash's quoting and escaping rules. The exact same string may need different escaping in Bash, PowerShell, and JLine.

Do not copy a string escaped for Bash and use it directly in JLine, or vice versa. Candidates should represent the logical value; each environment's adapter is responsible for turning it into valid text.

## 11. Designing an Effective Completion Provider

Completion is often called repeatedly while the user presses `Tab` or keeps typing. A provider needs to return results quickly and reliably.

A good provider should:

- Use `CompletionContext` to understand the command, option, and current text.
- Query only the data needed for the cursor position.
- Limit the number of candidates when the dataset is large.
- Sort results using predictable rules.
- Avoid slow remote API calls on every `Tab` press.
- Use a time-bounded cache when data changes infrequently.
- Perform no business side effects or state mutations.
- Return candidates compatible with the environment's parser and escaping rules.

If there are tens of thousands of customers, do not load the entire list on every completion. Filter by the current prefix, use a bounded query, or require the user to type more characters before querying.

If a provider calls a remote service, set a short timeout and handle errors gracefully. When the data source is unavailable, return an empty list or the latest cached candidate set according to your chosen policy; never let a suggestion lookup hang the entire shell session.

## 12. Completion in Interactive and Non-Interactive Modes

JLine completion belongs to the interactive input experience. When the application runs a single command and exits, or reads commands from a script, there is no line-input session for the user to press `Tab`.

For example, a script might run:

```bash
support-cli report export --format csv --output ./reports/daily.csv
```

While the script executes, the application receives the already-supplied input and processes the command. There is no interactive completion at that moment.

OS shell completion is still useful before running the script: users can press `Tab` while composing the command in the terminal. Once the script runs, however, command lines must be complete and deterministic. If you want IDEs or tools to auto-generate commands, provide help, command specifications, or a metadata export mode instead of relying on JLine.

## 13. Spring Shell Version Notes

### Spring Shell 3.x

Spring Shell 3.4.1 documentation describes two kinds of completion:

- Interactive completion inside the running shell, using completion context and proposals. Programmatic command registration can attach completion per option; the legacy annotation model uses `ValueProvider` for option values.
- Command-line completion integrated with the OS shell. The documentation notes Bash support and includes the built-in `completion` command to generate scripts.

When using 3.x, distinguish completion inside the REPL from scripts generated to load into Bash. They are not the same setup mechanism.

### Spring Shell 4.x

In 4.x, command completion is reorganized around command-level `CompletionProvider`. The JLine-based shell supports completion with the `Tab` key; the default provider handles commands and options, while custom providers can return context-aware candidates.

An important dependency change: `spring-shell-core` no longer depends on JLine. By default, core uses `java.io.Console`; if you want the JLine experience, including completion in the JLine-based shell, you must add the `spring-shell-jline` module. Therefore, simply upgrading the core version does not guarantee the same JLine experience as before. See the [Spring Shell 4.x migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide).

Completion APIs and packages also changed between 3.x and 4.x. Always consult documentation for the exact minor version rather than copying `ValueProvider` or `CompletionProvider` from an older model into a new project.

## 14. Testing JLine Completion

Testing in-app completion requires verifying both the provider and its integration with the input line.

**Provider unit tests:** invoke the provider with an appropriate completion context and assert the candidate list, ordering, or result limit.

**Command integration tests:** initialize the Spring context, register commands and providers, and verify that completion is attached to the right command or option.

**Interactive tests:** use a virtual terminal or version-appropriate test support to send input containing `Tab`, then verify that candidates are inserted or displayed as expected.

Cases to test:

- Prefix matching no candidates.
- Only one matching candidate.
- Multiple candidates sharing a prefix.
- Candidates containing spaces or characters needing escaping.
- Provider with no data or encountering an error.
- Candidates depending on application state.
- Stale candidates where the user still enters a value manually.

## 15. Testing OS Shell Completion

Completion scripts must be tested in the shell they support. For Bash, verify that the script is loaded, the function is registered for the right executable, and candidates are returned based on the current command line.

Test cases:

- Typing part of the executable name.
- Typing a prefix of an executable-level option.
- Typing an option requiring a value and checking candidate values if supported by the script.
- Testing paths containing spaces.
- Testing when the executable is not yet in `PATH`.
- Testing after installing or upgrading the completion script.
- Testing in a fresh shell after loading configuration.

For PowerShell, verify that the argument completer is registered in the session or profile. For Zsh and Fish, verify that the completion definition is loaded according to each shell's mechanism.

Do not use JLine tests to conclude that Bash completion works. Conversely, Bash suggesting the right options does not prove JLine is configured inside the Spring Shell session.

## 16. Common Errors

### Pressing `Tab` at the Spring Shell prompt produces no suggestions

Check whether the application is running a JLine-based shell, whether the JLine dependency is present, whether another key binding overrides `Tab`, and whether commands/providers are properly registered. For Spring Shell 4.x, check that the `spring-shell-jline` module has been added if you want to use JLine.

### Pressing `Tab` in PowerShell or Bash only shows files and directories

The OS shell does not yet have a completion definition for the executable. Install or load the corresponding completion script. A completion provider inside Spring Shell does not automatically register functions in Bash or PowerShell.

### JLine works, but Bash does not suggest internal commands

JLine completion runs inside the process. Bash needs its own completion script or OS shell integration. Check Spring Shell 3.x's built-in `completion` command if your version and environment support it.

### Bash works, but PowerShell does not

A Bash script is not a PowerShell argument completer. You need to write or install a dedicated completion module for PowerShell if you want to support that shell.

### Candidates appear, but quotes are inserted incorrectly

Check the parser and escaping rules of the current environment. Candidates generated for JLine should not be reused verbatim for Bash or PowerShell.

### Completion is slow or hangs the prompt

Check whether the provider calls a remote API, runs unbounded queries, or loads full datasets. Filter by prefix, limit results, cache appropriately, and set timeouts.

### Candidates are no longer valid at execution time

Completion is only a point-in-time hint. Re-run validation, availability checks, and authorization when the command is invoked.

## 17. Selection and Implementation Checklist

- [ ] Determined whether users need completion at the Spring Shell prompt or the OS shell prompt.
- [ ] Identified which component receives the `Tab` key.
- [ ] If using JLine, added and configured JLine integration matching the version.
- [ ] If using an OS shell, selected the target shell and corresponding completion definition.
- [ ] Provider only generates suggestions and performs no business logic.
- [ ] Candidates are filtered by the current command, option, and prefix.
- [ ] Dynamic data uses appropriate timeouts, caching, or result limits.
- [ ] Quoting/escaping rules match the parser receiving the candidates.
- [ ] Validation and authorization still run when the command executes.
- [ ] Separate tests exist for JLine and OS shell completion.
- [ ] Completion script installation documentation clearly states how to load or register it.
- [ ] Verified APIs against the exact Spring Shell minor version.

## 18. Self-Check

**Question 1.** When at the `support:>` prompt and pressing `Tab`, which component handles completion in a JLine-based application?

**Answer hint:** JLine receives the keystroke and invokes the completer; Spring Shell provides command metadata and context-aware completion proposals.

**Question 2.** When at `PS C:\>` and typing `support-cli --`, which component handles completion?

**Answer hint:** PowerShell handles completion through the argument completer or module registered for the executable.

**Question 3.** Does a Spring Shell completion provider automatically install completion into Bash?

**Answer hint:** No. The provider serves in-app completion. The OS shell requires its own completion script or integration; Spring Shell 3.x includes a built-in `completion` command for Bash per its version documentation.

**Question 4.** Why doesn't JLine completion work when the application runs a single command and exits?

**Answer hint:** Because there is no interactive line-input session to receive the `Tab` key. The application processes the passed-in input and exits.

**Question 5.** What should you note in Spring Shell 4.x if you want to use JLine completion?

**Answer hint:** Core no longer pulls in JLine as a default dependency. You must add the `spring-shell-jline` module to use the JLine-based shell and its completion.

## Conclusion

JLine completion and OS shell completion serve two distinct stages. JLine completes commands, options, and values inside a running Spring Shell session. Bash, PowerShell, Zsh, or Fish completes executables and arguments at the OS prompt before the process starts.

Spring Shell can provide metadata and providers to generate in-app suggestions while also supporting OS shell integration depending on version and platform. Clearly identify where the `Tab` key is handled, choose the right adapter, test each layer separately, and keep validation at execution time. When done properly, completion helps users enter commands faster without blurring the boundary between the application and the OS shell.

## References

- [Spring Shell 3.4.1 — Completion](https://docs.spring.io/spring-shell/reference/completion.html)
- [Spring Shell 3.3.4 — Built-in completion command](https://docs.spring.io/spring-shell/reference/commands/builtin/completion.html)
- [Spring Shell 4.0.4 — Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html)
- [Spring Shell 4.x — Migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
