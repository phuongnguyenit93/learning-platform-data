# Extension Points vs. Command-Specific Business Logic

Spring Shell provides extension points that allow an application to customize how commands are recognized, checked for usability, suggested as input, parsed, and reported on errors. These extension points belong to the CLI infrastructure. A command's business logic should still reside in the command method and the services it invokes.

Separating these two concerns makes the application easier to test and evolve. A **CompletionProvider** can suggest deployment environments, yet it should not deploy the application. An **AvailabilityProvider** can check whether configuration is ready, yet it should not establish a slow network connection. An **ExitStatusExceptionMapper** can convert an exception into an exit status, yet it should not make business decisions on behalf of a service.

This lesson uses the Spring Shell 4.x API, with type names under the **org.springframework.shell.core** package. Several APIs in the 3.x line have different names or packages; do not mix examples from the two version lines within the same source class.

## 1. Two Kinds of Responsibilities in a CLI Application

A command typically has three parts:

1. **Command interface declaration:** name, description, help, options, arguments, default values, and input constraints.
2. **Shell extension points:** callbacks or components invoked by the framework to determine whether a command is available, what to suggest on Tab, which rules govern string parsing, or how exceptions map to exit statuses.
3. **Application logic:** the work the user actually requested, such as creating a backup, deploying a release, importing data, or checking business state.

For example, a **deploy** command might accept **--environment** and **--version**. Spring Shell parses these two values, checks input constraints, and invokes the command method. The command method forwards the request to **DeploymentService**. The service checks permissions, deployment state, release policy, and performs the work. Shell providers merely supply auxiliary information so the CLI operates smoothly and consistently.

| Responsibility | Question to answer | Where it belongs |
|---|---|---|
| Command declaration | What is the command named, what options does it take, and what does help show? | **@Command**, **@Option**, **@Argument** |
| Availability | Can the user invoke this command right now? | **AvailabilityProvider** |
| Completion | When the user presses Tab, what values should be suggested? | **CompletionProvider** |
| Input validation | Do values match the declared format and bounds? | Bean Validation on parameters |
| Exception mapping | Which message and exit status correspond to this exception? | **ExitStatusExceptionMapper** |
| Overall command set | Which commands should the application add or remove? | **CommandRegistryCustomizer**, **CommandRegistry** |
| Input syntax | Which rules parse the user-entered string? | **CommandParser** |
| Business logic | Is deployment permitted, and how is it executed? | Command adapter and application/domain service |

Not every entry in this table is an extension point at the same level. **@Command** and parameter annotations describe a single command; providers are callbacks a command can attach; **CommandParser** and **CommandRegistryCustomizer** affect the broader shell application configuration.

## 2. Execution Flow and Where Extension Points Sit

In Spring Shell 4, the runner receives input, the parser constructs a **ParsedInput**, the registry locates the matching command, and the executor orchestrates execution. When the command runs, **CommandContext** provides the parsed data, registry, input reader, and output writer.

~~~mermaid
flowchart TD
    A["ShellRunner receives a command line"] --> B["CommandParser"]
    B --> C["ParsedInput"]
    C --> D["CommandRegistry looks up command"]
    D --> E{"AvailabilityProvider"}
    E -->|Not ready| F["Report unavailable reason"]
    E -->|Ready| G["Map parameters and Bean Validation"]
    G --> H["Command method or Command.execute"]
    H --> I["Application service"]
    I --> J{"Outcome"}
    J -->|Success| K["Display output and ExitStatus"]
    J -->|Throws exception| L["ExitStatusExceptionMapper"]
    L --> M["Error message and exit status"]
    N["User presses Tab"] --> O["CompletionProvider"]
    O --> P["CompletionProposal"]
~~~

Completion is an assistive branch while the user is composing a command. It is typically invoked on Tab press in a JLine-based shell before the command executes. Availability is checked when the shell needs to determine whether a command can run in the current state. Bean Validation checks parameters before the command method runs. The exception mapper participates only when execution throws an exception.

The diagram illustrates logical responsibilities rather than guaranteeing an immutable internal order across every release. When relying on exact lifecycle details, consult the API documentation for the Spring Shell version your application uses.

## 3. Extension Points Attached to a Single Command

### 3.1. AvailabilityProvider: Checking Readiness Preconditions

A command may be registered yet not suitable to run. For instance, **download** only makes sense after the user connects to a server. **AvailabilityProvider** returns **Availability.available()** or **Availability.unavailable(reason)**.

~~~java
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Bean
AvailabilityProvider downloadAvailability(ConnectionService connectionService) {
    return () -> connectionService.isConnected()
            ? Availability.available()
            : Availability.unavailable("you are not connected");
}
~~~

Attach the provider to the command by bean name:

~~~java
@Command(
        name = "download",
        description = "Download data from the server.",
        availabilityProvider = "downloadAvailability"
)
public String download() {
    return downloadService.downloadLatest();
}
~~~

If the command is not ready, Spring Shell can explain why, such as **Command 'download' exists but is not currently available because you are not connected.** The reason should be a phrase that reads naturally after "because", lowercase and without a trailing period.

Availability fits operational preconditions that can be evaluated quickly: whether an endpoint is configured, whether a connection session exists, or whether a login session is still valid. A provider should be read-only, execute quickly, and avoid mutating state. Do not open network connections, create resources, or execute business workflows inside a provider.

Availability conditions also do not replace permission checks or business checks in the service. State can change immediately after the provider answers. For example, a user could lose deployment permission between when the shell displays the command as available and when the command actually runs. **DeploymentService** must still verify permissions and state again before writing changes.

### 3.2. CompletionProvider: Suggesting Input Values

**CompletionProvider** returns a list of **CompletionProposal** items based on the text the user is currently typing. Spring Shell includes built-in providers such as **EnumCompletionProvider**, **FileNameCompletionProvider**, and **CompositeCompletionProvider**.

For example, a deployment command can suggest configured environments:

~~~java
import java.util.List;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Bean
CompletionProvider environmentCompletion() {
    return context -> List.of(
            new CompletionProposal("--environment=dev"),
            new CompletionProposal("--environment=staging"),
            new CompletionProposal("--environment=prod")
    );
}
~~~

Attach the provider to the command:

~~~java
@Command(
        name = "deploy",
        completionProvider = "environmentCompletion"
)
public String deploy(
        @Option(longName = "environment", required = true) String environment) {
    return deploymentService.deploy(environment);
}
~~~

Suggestions are UI assistance, not a guarantee that values are valid at execution time. An environment could be disabled or user permissions could change after suggestions are generated. The service must still validate the actual value received.

A completion provider should return quickly and avoid making remote API calls on every Tab press. If the list comes from dynamic data, consider caching or a suitable local data source. Only use completion where it helps users discover choices; there is no need to write a custom provider when enum values or filenames are already handled by built-in providers.

### 3.3. Bean Validation: Checking Input Structure and Bounds

Spring Shell integrates Bean Validation to check constraints declared on command parameters before calling the method. For example, **@NotBlank** requires non-blank text, **@Size** bounds length, and **@Min** sets a minimum numeric value.

~~~java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "create-user", description = "Create a new user.")
public String createUser(
        @Option(longName = "username", required = true)
        @NotBlank
        @Size(min = 3, max = 40)
        String username,
        @Option(longName = "age", required = true)
        @Min(18)
        int age) {
    return userService.create(username, age);
}
~~~

These annotations describe input rules right at the command interface. If a parameter fails a constraint, the framework reports a validation error and does not invoke the command method.

Distinguish two rule groups:

- **Input constraints:** strings must not be blank, numbers must exceed a bound, lists must not exceed an element limit. These can be expressed with Bean Validation.
- **Business rules:** whether the username already exists, whether the caller has permission to create accounts, whether the organization's quota suffices. These conditions depend on business data and state, so they belong in the application/domain service.

For instance, **@Min(18)** can enforce a minimum age in the input contract. But if minimum age varies by country or account type, that rule likely needs checking in the service against the corresponding policy data. Do not force every business rule into parameter annotations.

### 3.4. ExitStatusExceptionMapper: Translating Exceptions to CLI Results

**ExitStatusExceptionMapper** receives an exception thrown during execution and returns an **ExitStatus** containing a code and description. Mappers help the application present errors uniformly to users and automated scripts.

~~~java
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Bean
ExitStatusExceptionMapper deployExitMapper() {
    return exception -> {
        if (exception instanceof DeploymentConflictException) {
            return new ExitStatus(20, "deployment conflict");
        }
        return ExitStatus.EXECUTION_ERROR;
    };
}
~~~

A command can reference the mapper by bean name:

~~~java
@Command(
        name = "deploy",
        exitStatusExceptionMapper = "deployExitMapper"
)
public String deploy(
        @Option(longName = "version", required = true) String version) {
    return deploymentService.deploy(version);
}
~~~

The mapper is responsible for translating errors to the CLI contract. It should not swallow exceptions and pretend success, perform rollbacks itself, or contain logic deciding whether deployment is allowed. Transactions and data consistency belong in the service or persistence layer. The mapper merely defines how an already-occurred error is represented externally.

If different commands require distinct error mappings, attach separate mappers per command. If you want all commands to share one rule, design a shared policy and verify how Spring Shell configures mappers in your version; do not create multiple beans with conflicting names or rely on unguaranteed ordering.

### 3.5. CommandContext: Resources of the Current Invocation

**CommandContext** carries information for the current command invocation:

- **parsedInput()** returns the parsed input data.
- **commandRegistry()** provides access to the registry.
- **inputReader()** reads user input.
- **outputWriter()** writes content to the shell.
- **getOptionByName**, **getOptionByLongName**, **getOptionByShortName**, and **getArgumentByIndex** retrieve parsed options or arguments.

~~~java
@Command(name = "confirm-delete")
public void confirmDelete(
        @Option(longName = "id", required = true) String id,
        CommandContext context) throws Exception {

    String answer = context.inputReader()
            .readInput("Delete record " + id + "? (yes/no): ");

    if ("yes".equalsIgnoreCase(answer)) {
        recordService.delete(id);
        context.outputWriter().println("Deleted record " + id);
    }
    else {
        context.outputWriter().println("Operation cancelled");
    }
}
~~~

The context is the bridge between the command and the shell environment. It is not a place to store long-lived business state. If multiple commands share a connection state or configuration, place that state in a dedicated service or management component.

**InputReader** is helpful when prompting for additional input or reading passwords in an interactive session. However, a command invoked from a script or non-interactive mode should not depend on interactive prompts that an automated caller cannot answer. For automated tasks, prefer passing all options and arguments on the command line; use interactive prompts only when the command genuinely requires an interactive user session.

## 4. Application-Wide Extension Points

### 4.1. CommandRegistryCustomizer: Customizing the Command Set

**CommandRegistry** stores the commands that the shell application can invoke. Spring Shell automatically populates the registry with commands defined in the application context. The application can dynamically register or unregister commands via the registry.

**CommandRegistryCustomizer** is a callback for customizing the registry. The following example adds an application-level diagnostics command:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.autoconfigure.CommandRegistryCustomizer;
import org.springframework.shell.core.command.Command;

@Bean
CommandRegistryCustomizer registerDiagnosticsCommand() {
    return registry -> registry.registerCommand(
            Command.builder()
                    .name("diagnostics")
                    .description("Display diagnostic information.")
                    .execute(context -> "CLI is running")
                    .build()
    );
}
~~~

This is the right place to adjust the global command set at application startup, such as adding commands from optional modules or removing commands not packaged in a particular deployment profile. Once the registry is active, the **CommandRegistry** API also supports registering and removing commands.

Do not rely on hiding or removing commands as the sole security mechanism. A command missing from help could still be invoked via another path if registered elsewhere; resource access permissions must still be verified in the service. The registry controls which commands the shell exposes, whereas the service decides whether the caller is authorized to perform the action.

### 4.2. CommandParser: Changing Input Parsing Rules

**CommandParser** takes an input string and returns **ParsedInput**. The default parser supports command names, subcommands, options, and arguments using Spring Shell's syntax. Spring Shell 4 allows an application to supply a custom parser as a bean if the default syntax does not meet requirements.

A custom parser affects every command that uses it. Therefore, replace the parser only when the application genuinely has a CLI-wide syntactic requirement, such as compatibility with an existing command format. If only one command has special value formatting, use an appropriately typed option/argument and handle it in the command or service.

The parser's job is syntax parsing—not querying databases, checking business permissions, or running commands. It should be deterministic: the same input string and configuration must yield the same parsed result. Customizing the parser must also be tested with quoting, escaping, hyphenated options, and arguments with spaces to avoid breaking existing commands.

### 4.3. Runner, Input, and Interactive UI

The runner controls how the shell receives input. Spring Shell 4 provides interactive and non-interactive runners; JLine adds line editing, history, and completion for compatible terminals. These are application-level operational choices, not logic belonging to a single command.

If a command needs to gather multi-step guided input, you can use **ComponentFlow** and Spring Shell's interactive components. For example, a wizard can prompt for an endpoint, pick an environment, confirm the action, and pass the selected values to a service. These components organize the input experience; they must not replace authorization checks, business validation, or transaction logic.

Keep a crisp boundary among the three layers: the runner receives input, the command coordinates interaction, and the service performs the work. Consequently, the service can be invoked from another command, a background job, or a test without launching a terminal.

## 5. Where Should Business Logic Live?

Consider an application deployment command. Each responsibility has its rightful place:

| Task | Responsible component |
|---|---|
| Define **deploy --environment --version** and help | **@Command** method, **@Option** |
| Suggest **dev**, **staging**, **prod** on Tab | **CompletionProvider** |
| Report that credentials are not configured | **AvailabilityProvider** |
| Check whether an option is blank or has invalid length | Bean Validation |
| Verify the user has permission to deploy to production | **DeploymentService** or authorization service |
| Verify the version is released and the environment allows deployment | **DeploymentService** |
| Execute the deployment and record the result | **DeploymentService** and domain components |
| Translate **DeploymentConflictException** into a recognizable exit code | **ExitStatusExceptionMapper** |
| Add or remove admin commands by application profile | **CommandRegistryCustomizer** |

A command method should act as a thin adapter:

~~~java
@Component
class DeploymentCommands {

    private final DeploymentService deploymentService;

    DeploymentCommands(DeploymentService deploymentService) {
        this.deploymentService = deploymentService;
    }

    @Command(name = "deploy", description = "Deploy a version.")
    public String deploy(
            @Option(longName = "environment", required = true) String environment,
            @Option(longName = "version", required = true) String version) {

        DeploymentResult result =
                deploymentService.deploy(environment, version);

        return "Deployed " + result.version()
                + " to " + result.environment();
    }
}
~~~

The method receives data parsed by the shell, invokes the service, and formats the result. The service does not need to know whether the command came from JLine, a script, or another component. If the application later adds a REST API for deployment, the exact same service can be reused.

Do not stuff business logic into a provider simply because the provider can access Spring beans. Providers are invoked when the UI needs information, may run multiple times, and can execute before the user actually invokes a command. Putting side effects inside a provider risks triggering actions when the user is merely browsing suggestions.

## 6. Signs of Misusing an Extension Point

- **Provider performs actions:** pressing Tab or checking availability opens connections, writes data, or triggers a deployment. Move side effects into the command/service.
- **Availability replaces authorization:** the command displays as unavailable, so the service skips permission checks. Keep permission checks in the service because state can change after availability was evaluated.
- **Completion treated as validation:** the service accepts any value merely because it appeared in suggestions. Re-validate values at execution time.
- **Parser contains business logic:** the parser queries the database to decide which options are valid. The parser should handle syntax only; data validation belongs in the service.
- **Exception mapper mutates data:** the mapper catches an exception and manually rolls back or retries the operation. Handle transactions and retries in the appropriate business layer; the mapper only turns exceptions into CLI outcomes.
- **Command method contains the entire system:** the method parses, checks permissions, calls multiple repositories, manages transactions, and formats output. Extract business logic into services for reuse and independent testing.
- **Registry used as a security wall:** commands are hidden while services skip authorization. Hiding commands only improves UX and interface exposure.
- **Premature parser customization:** one command's special rule forces changes to the entire CLI syntax. First try expressing it with named options, positional arguments, or subcommands.

## 7. Testing Each Boundary

Tests should verify that each extension point performs only its assigned role:

1. **Command logic:** invokes the application service with parsed data and returns an appropriate message or result. The service can be tested without starting the shell.
2. **AvailabilityProvider:** when disconnected, returns unavailable with a clear reason; once connected, returns available. Verify the provider does not open connections or mutate state.
3. **CompletionProvider:** partial typed input produces appropriate proposals; the provider does not execute commands or write data.
4. **Bean Validation:** blank, oversized, or out-of-bounds parameters are rejected before the command method is called.
5. **ExitStatusExceptionMapper:** each important exception type maps to the expected code and description; unrecognized errors have a clear fallback.
6. **CommandRegistryCustomizer:** commands are added or removed according to configuration; no duplicate command names are registered.
7. **CommandParser:** standard syntax continues working after customization; test quotes, escapes, options, and arguments.
8. **Execution modes:** commands work in both interactive terminals and scripts/non-interactive mode. Commands requiring **InputReader** must be tested separately because scripts cannot interactively answer arbitrary prompts.

In integration tests, use Spring Shell's testing utilities to send commands and assert output. Also unit-test providers directly as ordinary functions/services to isolate whether a bug sits in the hook or in business logic. When a command fails, determine whether it is a syntax, validation, availability, business, or exit-status mapping error; these categories carry different meanings for users and scripts calling the CLI.

## 8. API Name Differences Between 3.x and 4.x

When maintaining an application across versions, watch for several renamed APIs:

| Concept | Spring Shell 3.x | Spring Shell 4.x |
|---|---|---|
| Programmatic command registration | **CommandRegistration** | **Command** / **Command.Builder** |
| Command collection | **CommandCatalog** | **CommandRegistry** |
| Catalog customization | **CommandCatalogCustomizer** | **CommandRegistryCustomizer** |
| Input suggestions | **ValueProvider**, **CompletionResolver** depending on model | **CompletionProvider** |
| Availability in new annotations | **@CommandAvailability** and **AvailabilityProvider** | **availabilityProvider** attribute on **@Command** |
| Error mapping | **CommandExceptionResolver** | **ExitStatusExceptionMapper** |
| Parser | Parsing mechanism per 3.x registration model | **CommandParser** |

Releases may continue adding APIs, so consult documentation for your exact minor/patch version before migrating code. In particular, do not copy a 3.x **CommandCatalogCustomizer** example and mechanically rename classes; the contracts and command types managed by the registry changed in 4.x.

## 9. Deciding Whether an Extension Is Needed

Before introducing an extension bean, answer three questions:

- Does the behavior belong solely to one command? If yes, prefer metadata or a provider attached directly to that command.
- Does the behavior apply to all commands or alter how the entire CLI works? If yes, consider an application-level parser or registry customizer.
- Does the behavior mutate data, check permissions, or execute a business workflow? If yes, place it in an application/domain service and invoke that service from the command.

If Spring Shell's default behavior already meets your needs, no extra extension point is necessary. A command may only need **@Command**, **@Option**/**@Argument** parameters, and a service call. Extend only when a concrete requirement cannot be solved with default metadata and behavior.

## References

- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) — annotation model, programmatic model, and **CommandRegistry**.
- [Spring Shell — Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html) — **AvailabilityProvider** and command availability preconditions.
- [Spring Shell — Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html) — **CompletionProvider** and **CompletionProposal**.
- [Spring Shell — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html) — Bean Validation prior to command execution.
- [Spring Shell — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html) — **ExitStatusExceptionMapper** and exit codes.
- [Spring Shell — Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html) — **CommandContext**, input reader, and output writer.
- [Spring Shell — Reading Input](https://docs.spring.io/spring-shell/reference/commands/reading.html) — reading input inside commands.
- [Spring Shell — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) — option/argument parsing rules and customizing **CommandParser**.
- [Spring Shell API — CommandRegistryCustomizer](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/CommandRegistryCustomizer.html) — registry customization hook.
