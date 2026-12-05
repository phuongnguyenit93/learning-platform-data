# Verifying Command Registration and Effective Command Lists

## 1. Why Verify the Command List at Application Startup?

A command may be written in source code without actually appearing in Spring Shell. A command only works when the registration mechanism discovers the class or bean containing it, builds a `CommandRegistration`, and places that registration into the catalog used by the shell.

For example, a `ProjectCommands` class may contain `@ShellMethod`, yet if its package is excluded from component scanning, Spring will never create the bean. Similarly, a method annotated with `@Command` must be picked up by the annotation model's registration mechanism. A `CommandRegistration` declared in a configuration class also has no effect if that configuration bean is never loaded.

Verifying the effective command list catches these misconfigurations directly in tests, before a user opens the REPL and tries commands one by one.

## 2. Distinguishing Declared, Registered, and Executable Commands

When testing, distinguish between three states:

| State | Meaning | How to Verify |
|---|---|---|
| Declared | A method or configuration describing a command exists in source code | Code review or configuration tests. |
| Registered | A `CommandRegistration` exists in the catalog or is supplied by a resolver during shell resolution | Inspect `CommandCatalog` and test `CommandResolver`. |
| Executable | The command is present, not hidden, currently available, and its target runs properly | Check metadata, then invoke the command through the test client. |

A command can be registered yet unavailable because the user has not connected to a server. A command can also be registered yet marked hidden so it stays out of help and completion. Therefore, simply counting commands in the catalog is not enough to conclude that users can see or run all of them.

## 3. Command Registration Sources in Spring Shell 3.x

Spring Shell 3.x supports multiple ways of creating command registrations. Regardless of whether annotations or programmatic builders are used, the shell ultimately works with command registration structures.

### Legacy Annotations: `@ShellComponent` and `@ShellMethod`

This is the classic annotation model in Spring Shell 3.x applications:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ProjectCommands {

    @ShellMethod(key = "project list", value = "List projects")
    public String list(@ShellOption(value = "--owner", defaultValue = "all") String owner) {
        return "project-a, project-b";
    }

    @ShellMethod(key = "project create", value = "Create a project")
    public String create() {
        return "Project created";
    }
}
~~~

`@ShellComponent` marks a bean that can hold shell methods; `@ShellMethod` marks a method registered as a command. The class must be discovered by component scanning. If the command package is excluded via `excludeFilters`, the bean will not be created and its methods will not be registered.

If `key` is omitted, Spring Shell derives the command name from the method name. When testing the command list, assert on the actual command name in the registration rather than inferring it from class or bean names.

### Newer Annotation Model: `@Command`

Spring Shell 3.x also includes a newer annotation model in the `org.springframework.shell.command.annotation` package. Classes or methods annotated with `@Command` must be registered via `@EnableCommand` or an equivalent scanning mechanism.

~~~java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.EnableCommand;
import org.springframework.context.annotation.Configuration;

@Command(command = "diagnostics")
public class DiagnosticsCommands {

    @Command(command = "ping")
    public String ping() {
        return "pong";
    }
}

@Configuration
@EnableCommand(DiagnosticsCommands.class)
class ShellCommandConfiguration {
}
~~~

In a Spring Boot application, auto-configuration can handle registering command targets. In non-Boot applications or manual setups, explicitly declare the appropriate enable/scan mechanism. In tests, make sure to load the configuration containing `@EnableCommand`.

### Programmatic Registration with `CommandRegistration`

With the programmatic model, you can define registrations as beans:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class ProjectCommandConfiguration {

    @Bean
    CommandRegistration projectPing(
            CommandRegistration.BuilderSupplier builders) {
        return builders.get()
                .command("project ping")
                .description("Check project service")
                .group("Project")
                .withTarget()
                    .function(context -> "pong")
                    .and()
                .build();
    }
}
~~~

`CommandRegistration.BuilderSupplier` provides a builder pre-configured with the application's default customizers. Spring Shell auto-configuration uses `CommandCatalogCustomizer` to place `CommandRegistration` beans into the catalog.

If you need to register or unregister commands dynamically at runtime, inject `CommandCatalog` and call `register(...)` or `unregister(...)`.

## 4. Reading the Effective Command List via CommandCatalog

In Spring Shell 3.x, `CommandCatalog` is the API managing `CommandRegistration` instances. You can inject the catalog into tests or diagnostic services:

~~~java
import java.util.Map;

import org.springframework.shell.command.CommandCatalog;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.stereotype.Component;

@Component
public class CommandInventory {

    private final CommandCatalog commandCatalog;

    public CommandInventory(CommandCatalog commandCatalog) {
        this.commandCatalog = commandCatalog;
    }

    public Map<String, CommandRegistration> registrations() {
        return commandCatalog.getRegistrations();
    }
}
~~~

`getRegistrations()` returns a map of registrations managed by the catalog, keyed by command name. The returned map is a copy; mutating it does not register or unregister commands in the catalog. To modify the catalog, call `register(...)` or `unregister(...)` directly on `CommandCatalog`.

You can extract and sort command names for deterministic output:

~~~java
import java.util.List;

public List<String> commandNames() {
    return commandCatalog.getRegistrations().values().stream()
            .map(CommandRegistration::getCommand)
            .sorted()
            .toList();
}
~~~

`getCommand()` returns the registered command name, which may contain multiple words like `project list`. Do not use class names or method names as test keys when the command explicitly specifies `key`/`command`.

## 5. Writing Tests to Verify Required Commands Are Registered

Here is a foundational test to verify the catalog once the Spring context initializes:

~~~java
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.command.CommandCatalog;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;

import static org.assertj.core.api.Assertions.assertThat;

@ShellTest
@ContextConfiguration(classes = ShellApplication.class)
class CommandRegistrationTests {

    @Autowired
    private CommandCatalog commandCatalog;

    @Test
    void requiredCommandsAreRegistered() {
        Map<String, CommandRegistration> registrations =
                commandCatalog.getRegistrations();

        assertThat(registrations)
                .containsKeys("project list", "project create", "project ping");
    }
}
~~~

`ShellApplication` is the application's main Spring Boot class or configuration where component scanning and command registration configurations are enabled. `@ShellTest` prepares the test infrastructure for Spring Shell.

Tests using `@ShellTest` require Spring Shell test support: `spring-shell-test` and `spring-shell-test-autoconfigure` in test scope. Examples using `await()` require Awaitility on the test classpath; if it is not already pulled in by your current test setup, declare it explicitly.

Prefer checking critical business commands with `containsKeys(...)` instead of hardcoding the exact total size of the catalog. The command count can vary with built-in commands, active profiles, feature flags, or properties enabling/disabling built-in commands.

## 6. Inspecting Metadata on Each Registration

`CommandRegistration` exposes multiple properties to verify that a command is configured accurately:

| Getter | Information |
|---|---|
| `getCommand()` | Command name. |
| `getDescription()` | Command description. |
| `getGroup()` | Group displayed in help. |
| `getOptions()` | List of options. |
| `getAliases()` | Command aliases. |
| `getAvailability()` | Current availability state. |
| `getInteractionMode()` | Declared interaction mode. |
| `isHidden()` | Whether the command is hidden. |

Example checking name, description, and options:

~~~java
@Test
void projectListHasExpectedMetadata() {
    CommandRegistration registration = commandCatalog.getRegistrations()
            .get("project list");

    assertThat(registration).isNotNull();
    assertThat(registration.getCommand()).isEqualTo("project list");
    assertThat(registration.getDescription()).isEqualTo("List projects");
    assertThat(registration.getGroup()).isEqualTo("Project");
    assertThat(registration.getOptions()).hasSize(1);
}
~~~

This test matches the `ProjectCommands` example in section 3: `project list` declares one `--owner` option. Adjust assertions to match your command's real contract. When you only need to confirm an option exists, checking option count or names is preferable to comparing full internal objects.

Metadata checks catch defects like blank descriptions, commands placed in the wrong group, unregistered options, or command keys diverging from user documentation.

## 7. Distinguishing Hidden from Unavailable

These two states carry distinct meanings:

| State | Registration Exists? | Shown in Help/Completion? | Can Be Invoked? |
|---|---|---|---|
| Normal and available command | Yes | Yes | Yes. |
| Unavailable command | Yes | May still appear alongside an unavailability reason | Cannot execute until the condition is satisfied. |
| Hidden command | Yes | Omitted from help and completion lists | Still invocable if the name is known and no other guard blocks it. |
| Unregistered | No | No | No. |

You can set `hidden` on a programmatic `CommandRegistration` or via the `hidden` attribute of the newer `@Command` annotation. Never treat hiding a command as an authorization or security boundary. If a command mutates sensitive data, still enforce permissions at the business layer.

Availability can change dynamically based on application state. For instance, `project deploy` is only available after the user connects to a target environment:

Below is an excerpt from a `@Configuration` bean; `connected` represents state updated by the application's connection flow, and `deployProject()` represents the deployment service call.

~~~java
import org.springframework.shell.Availability;

private boolean connected;

@Bean
CommandRegistration deployCommand(CommandRegistration.BuilderSupplier builders) {
    return builders.get()
            .command("project deploy")
            .description("Deploy project")
            .availability(() -> connected
                    ? Availability.available()
                    : Availability.unavailable("Not connected to target environment"))
            .withTarget()
                .consumer(context -> deployProject())
                .and()
            .build();
}
~~~

When testing availability, establish the application state before reading `getAvailability()`:

~~~java
@Test
void deployCommandIsUnavailableBeforeConnection() {
    CommandRegistration registration = commandCatalog.getRegistrations()
            .get("project deploy");

    assertThat(registration.getAvailability().isAvailable()).isFalse();
    assertThat(registration.getAvailability().getReason())
            .contains("Not connected");
}
~~~

Another test should connect to the environment and confirm the command becomes available. Do not mark a test as failed simply because a registered command is currently unavailable; that may be the exact expected business behavior.

## 8. Checking the List Displayed by Help

The catalog verifies registrations. The `help` command verifies what users actually see after the shell applies visibility, grouping, and availability rules.

Spring Shell provides `ShellTestClient` to run the shell in tests. Using a non-interactive session, you can run `help` and inspect the screen:

~~~java
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.NonInteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;

import static org.awaitility.Awaitility.await;

@ShellTest
@ContextConfiguration(classes = ShellApplication.class)
class CommandHelpTests {

    @Autowired
    private ShellTestClient shellTestClient;

    @Test
    void helpListsVisibleProjectCommands() {
        NonInteractiveShellSession session = shellTestClient
                .nonInteractive("help")
                .run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() -> {
            ShellAssertions.assertThat(session.screen())
                    .containsText("project list")
                    .containsText("project create");
        });
    }
}
~~~

Awaitility waits for the output to settle before running assertions. This is helpful because shell tests emulate a terminal and screen updates can happen asynchronously.

If a command is hidden, verify that its registration exists in the catalog while its name does not appear in `help` output. If a command is unavailable, verify both its displayed reason and availability state rather than merely searching for the command name string.

## 9. Verifying That Commands Actually Execute

A registration can exist in the catalog while its target is still misconfigured. Run the command through `ShellTestClient` to verify that the parser, target, and output work together.

~~~java
@Test
void projectListCanBeInvoked() {
    NonInteractiveShellSession session = shellTestClient
            .nonInteractive("project list")
            .run();

    await().atMost(2, TimeUnit.SECONDS).untilAsserted(() -> {
        ShellAssertions.assertThat(session.screen())
                .containsText("project-a");
    });
}
~~~

This test confirms that the command not only exists in the catalog, but can also be resolved by the shell, invoke its target, and display output. For commands accepting options, test both with and without options, using valid and invalid values.

For commands requiring interactive input, use `shellTestClient.interactive().run()` and write key sequences into the session. For non-interactive commands, `nonInteractive("command name", "--option", "value")` is better suited.

## 10. Testing Dynamic Registration and Unregistration

`CommandCatalog` lets you register or unregister commands while the application is running. Tests must clean up dynamic registrations afterward so they do not affect other tests:

~~~java
import org.springframework.shell.command.CommandRegistration;

@Test
void commandCanBeRegisteredAndUnregisteredDynamically() {
    CommandRegistration diagnostic = CommandRegistration.builder()
            .command("diagnostics ping")
            .description("Check diagnostics status")
            .withTarget()
                .function(context -> "pong")
                .and()
            .build();

    try {
        commandCatalog.register(diagnostic);

        assertThat(commandCatalog.getRegistrations())
                .containsKey("diagnostics ping");
    }
    finally {
        commandCatalog.unregister("diagnostics ping");
    }

    assertThat(commandCatalog.getRegistrations())
            .doesNotContainKey("diagnostics ping");
}
~~~

Do not try to insert commands into the map returned by `getRegistrations()`. That map is only a copy. Registration must call `commandCatalog.register(...)`; removal must call `commandCatalog.unregister(...)`.

In real applications, only register or unregister commands dynamically when business state genuinely requires it. Avoid mutating the catalog from too many places, as it becomes hard to track the active command list over time.

## 11. Testing CommandCatalogCustomizer and CommandResolver

These two extension points address different needs.

**`CommandCatalogCustomizer`** modifies the catalog during configuration. For instance, an application might register shared diagnostic commands:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.command.CommandCatalogCustomizer;
import org.springframework.shell.command.CommandRegistration;

@Bean
CommandCatalogCustomizer diagnosticsCustomizer(
        CommandRegistration.BuilderSupplier builders) {
    return catalog -> {
        CommandRegistration registration = builders.get()
                .command("diagnostics version")
                .description("Display application version")
                .withTarget()
                    .function(context -> "1.0.0")
                    .and()
                .build();

        catalog.register(registration);
    };
}
~~~

Tests should verify that the command added by the customizer appears in `getRegistrations()` once the context initializes.

**`CommandResolver`** supplies registrations dynamically according to runtime state. For example, certain commands may only exist when the application is connected to a remote target environment:

~~~java
import java.util.List;

import org.springframework.shell.command.CommandRegistration;
import org.springframework.shell.command.CommandResolver;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommandResolver implements CommandResolver {

    private final ConnectionState connectionState;
    private final CommandRegistration remoteStatus;

    public RemoteCommandResolver(ConnectionState connectionState) {
        this.connectionState = connectionState;
        this.remoteStatus = CommandRegistration.builder()
                .command("remote status")
                .description("View remote environment status")
                .withTarget()
                    .function(context -> "connected")
                    .and()
                .build();
    }

    @Override
    public List<CommandRegistration> resolve() {
        return connectionState.isConnected()
                ? List.of(remoteStatus)
                : List.of();
    }
}
~~~

`CommandResolver.resolve()` is called whenever the shell needs to resolve commands. Never perform slow network requests or heavy operations inside a resolver, as that degrades command input responsiveness. If you need to check remote state, update `ConnectionState` on a separate thread and let the resolver read a fast snapshot.

For a resolver, write two kinds of tests:

1. Unit tests calling `resolve()` directly with connection state toggled on and off.
2. Integration tests using `ShellTestClient` to verify that `remote status` resolves when connected and fails to resolve when disconnected.

Do not rely solely on a single read of `CommandCatalog.getRegistrations()` to draw conclusions about resolver-supplied commands. Test both the resolver output and the shell's actual resolution behavior.

## 12. Common Reasons Commands Fail to Appear

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `@ShellComponent` class missing from catalog | Package is outside component scan or excluded | Check the application class package and `ComponentScan`. |
| Method does not become a command | Missing `@ShellMethod` or annotation placed incorrectly | Inspect the method and its enclosing class. |
| `@Command` is not registered | Missing `@EnableCommand` or corresponding scan config | Verify the configurations loaded in the test. |
| Programmatic command missing | `CommandRegistration` bean or configuration not created | Check profiles, conditions, and context configuration. |
| Customizer-added command missing | `CommandCatalogCustomizer` is not a Spring bean or not loaded | Check the bean and inspect the catalog after context startup. |
| Dynamic command appears inconsistently | `CommandResolver` returns lists based on current state | Test `resolve()` under each state. |
| Command is in catalog but missing from help | Registration is marked hidden | Check `isHidden()`. |
| Command appears in help but fails to run | Current availability is unavailable or target fails | Check `getAvailability()` and invoke via the test client. |
| Command name in test differs from runtime | Multi-word `key`/`command` or default name derived from method | Inspect `getCommand()` on the registration. |

In addition, built-in commands can be enabled or disabled via configuration. Avoid writing tests that depend on a fixed total command count unless the test controls all properties and extension points.

## 13. Recommended Test Suite for Command Lists

A solid test suite covers multiple layers:

| Scope | What to Verify |
|---|---|
| Catalog | Required business commands are registered. |
| Metadata | Names, descriptions, groups, options, and aliases match expectations. |
| Hidden | Internal commands are hidden from help/completion as intended. |
| Availability | Commands transition between available and unavailable based on conditions. |
| Help | User-facing commands appear in the `help` listing. |
| Invocation | Commands are resolved by the parser, invoke targets, and return expected output. |
| Dynamic registration | `register` and `unregister` update the catalog as expected. |
| Resolver | Dynamic command lists reflect runtime state without slowing down resolution. |
| Configuration | Profiles, properties, and component scans produce the right command list per configuration. |

Test both the default configuration and major profiles or feature flags. For each profile, assert only on the commands belonging to that profile's contract; never compare total registration counts across environments with differing built-in commands.

## 14. Pre-Release Checklist

- [ ] Every class with command annotations is created as a Spring bean or properly enabled.
- [ ] All `CommandRegistration` beans are loaded into the application context.
- [ ] Required `CommandCatalogCustomizer` beans have executed.
- [ ] All `CommandResolver` implementations return the expected list per runtime state.
- [ ] Required commands are present in `CommandCatalog.getRegistrations()`.
- [ ] Command names, descriptions, groups, and options are accurate.
- [ ] Hidden commands do not appear unintentionally.
- [ ] Availability states and unavailability reasons are verified.
- [ ] Help displays the exact commands users should see.
- [ ] Critical commands execute successfully through `ShellTestClient`.
- [ ] Tests do not depend on a hardcoded total number of built-in commands.
- [ ] Dynamic registration tests always unregister commands upon completion.

## Conclusion

In Spring Shell 3.x, verifying the effective command list should start with `CommandCatalog.getRegistrations()`. This map reveals every `CommandRegistration` managed by the catalog and exposes metadata to test names, descriptions, groups, options, aliases, hidden flags, and availability. Next, use `ShellTestClient` to verify that `help` renders properly and commands actually execute. For dynamic commands, test `CommandResolver.resolve()` separately alongside shell resolution behavior. Combining catalog, metadata, help, and invocation tests catches component scan mistakes, missing enablement configuration, wrong conditions, and unavailable commands early.

## References

- [Spring Shell 3.4 – Command Registration](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/registration.html)
- [Spring Shell 3.4 – Command Catalog](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/commandcatalog.html)
- [Spring Shell 3.4 API – CommandCatalog](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandCatalog.html)
- [Spring Shell 3.4 API – CommandRegistration](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.html)
- [Spring Shell 3.4 API – CommandRegistration.Builder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.Builder.html)
- [Spring Shell 3.4 API – Command annotation](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Command.html)
- [Spring Shell 3.4 API – EnableCommand annotation](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/EnableCommand.html)
- [Spring Shell 3.4 API – CommandResolver](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandResolver.html)
- [Spring Shell 3.4 API – CommandCatalogCustomizer](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandCatalogCustomizer.html)
- [Spring Shell 3.4 API – Availability](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/Availability.html)
- [Spring Shell 3.4 – Testing Basics](https://docs.spring.io/spring-shell/reference/3.4/testing/basics.html)
