# Inspecting the Effective Command List After Spring Configuration

When a Spring Shell application starts, commands can come from many sources: annotated methods, beans registered via `CommandRegistration`, commands supplied by `CommandResolver`, and commands added via customizers. Therefore, looking at a single Java class or bean list is not enough to know which commands the runtime actually receives.

To inspect the outcome after Spring finishes configuring, examine the registry/catalog that Spring Shell uses to resolve commands. In Spring Shell 3.x, this component is `CommandCatalog`. From that list, you can inspect command names, descriptions, groups, hidden status, and current availability at inspection time.

## Learning Objectives

After this lesson, you will be able to:

- Explain the difference between a declared command, a registered command, and a currently invokable command.
- Identify command creation sources within a Spring context.
- Use Spring Shell 3.x's `CommandCatalog` to read the post-configuration command list.
- Distinguish registered commands, hidden commands, and temporarily unavailable commands.
- Check the impact of component scanning, profiles, customizers, and resolvers on the command list.
- Write tests verifying that expected commands are present in the registry.
- Recognize the registry inspection API changes when migrating to Spring Shell 4.x.

## 1. Why Inspect the Command List After Configuration?

A command can exist in source code yet fail to appear at runtime. For instance, the command class was missed by component scanning, enablement configuration was not loaded, the active profile excluded the bean, or the dependency containing the command is absent from the classpath.

Conversely, an application may register more commands than intended. A module added to the classpath, a customizer adding commands, or a resolver returning commands based on current state can all alter the effective list.

Distinguish four states:

1. **Declared:** the code has a method or object describing the command.
2. **Discovered by Spring:** the corresponding class or bean has been created in the ApplicationContext.
3. **Registered:** Spring Shell has placed the command into the catalog/registry for runtime resolution.
4. **Currently usable:** the command is registered and its availability condition permits execution.

For example, the `report download` command may be registered at application startup, yet become available only after the user connects to a server. The command still exists in the catalog while disconnected; its availability state changes with application state.

## 2. Command Sources in Spring Shell 3.x

In a Spring Shell 3.x application, the command list can be assembled from multiple sources.

### 2.1. Annotation-Declared Commands

The annotation model lets you mark methods inside a Spring-managed class:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class CustomerCommands {

    @Command(command = "customer list", description = "List customers")
    public String list() {
        return "Customer list";
    }
}
```

The class must be discovered by Spring and the command-annotation registration mechanism must be enabled. In Spring Boot applications, Spring Shell's auto-configuration handles this wiring. In manually configured contexts, enable and register targets as required by your minor version, such as via `@EnableCommand`.

A common mistake is configuring `@ComponentScan` with `excludeFilters` and accidentally excluding the package containing command classes. In that case the source code compiles, yet the registrar cannot discover targets to create commands.

### 2.2. `CommandRegistration` Beans

The programmatic model lets you define commands with `CommandRegistration`. In Spring Boot, beans of this type are added to the catalog by auto-configuration through default customizers.

Concise example of a command registration bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class ReportCommandConfiguration {

    @Bean
    CommandRegistration reportStatusCommand(
            CommandRegistration.BuilderSupplier builders) {
        return builders.get()
                .command("report status")
                .withTarget()
                    .function(context -> "Report service is ready")
                    .and()
                .build();
    }
}
```

The builder constructs command metadata and the execution target. In real applications, you can also declare descriptions, groups, options, aliases, validation, availability, and other rules.

### 2.3. `CommandCatalogCustomizer`

`CommandCatalogCustomizer` allows modifying the catalog during the configuration phase. This is a suitable place to add or adjust commands based on application configuration.

A customizer can call `commandCatalog.register(...)` to add registrations and `commandCatalog.unregister(...)` to remove them. Strictly control which commands are added so you avoid duplicate registrations or exposing development-only commands.

### 2.4. `CommandResolver`

`CommandResolver` enables creating dynamic command sets. For instance, an administration tool can provide different commands depending on the connected server or selected tenant.

With dynamic commands, the list can change with application state. The resolver runs during command resolution; if every resolve call hits a remote service or performs slow queries, shell responsiveness will suffer. Keep resolvers lightweight and avoid expensive work on every resolution.

## 3. `CommandCatalog` as the Inspection Point in Spring Shell 3.x

`CommandCatalog` defines the contract managing the `CommandRegistration` instances used by the shell. The catalog supports reading, registering, and unregistering commands.

The key method for inspecting the list is:

```java
Map<String, CommandRegistration> registrations =
        commandCatalog.getRegistrations();
```

The returned map maps command names to `CommandRegistration` instances. The API returns a copy of the map; mutating this map does not register or remove commands from the catalog. To change the list, call `register(...)` or `unregister(...)` on `CommandCatalog`, or use an appropriate customizer.

In Boot applications, `CommandCatalog` is assembled from existing command registration components, resolvers, and customizers. Therefore, reading the catalog after ApplicationContext initialization completes is the right way to observe the outcome of Spring Shell configuration.

Do not simply call `ApplicationContext.getBeansOfType(CommandRegistration.class)` and treat that as the full command list. That only reveals beans of type `CommandRegistration`; commands created from annotations or other registration sources may not appear in that bean list. The catalog is the right central place to inspect registrations managed by the shell.

## 4. Writing a Component to Inspect the Command List

You can create a small service to read the catalog, sort entries, and normalize metadata into an easy-to-inspect structure.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

import org.springframework.shell.Availability;
import org.springframework.shell.command.CommandCatalog;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.stereotype.Component;

@Component
public class CommandCatalogInspector {

    private final CommandCatalog commandCatalog;

    public CommandCatalogInspector(CommandCatalog commandCatalog) {
        this.commandCatalog = commandCatalog;
    }

    public List<CommandInfo> snapshot() {
        return commandCatalog.getRegistrations().values().stream()
                .map(registration -> {
                    Availability availability = registration.getAvailability();
                    boolean available = availability.isAvailable();

                    return new CommandInfo(
                            registration.getCommand(),
                            Objects.toString(registration.getGroup(), ""),
                            Objects.toString(registration.getDescription(), ""),
                            registration.isHidden(),
                            available,
                            available ? "" : Objects.toString(availability.getReason(), "")
                    );
                })
                .sorted(Comparator.comparing(CommandInfo::command))
                .toList();
    }

    public String format() {
        List<CommandInfo> commands = snapshot();
        if (commands.isEmpty()) {
            return "No commands registered.";
        }

        return commands.stream()
                .map(command -> {
                    String group = command.group().isBlank()
                            ? "(no group)" : command.group();
                    String visibility = command.hidden() ? "hidden" : "visible";
                    String state = command.available()
                            ? "available"
                            : "unavailable: " + command.reason();

                    return command.command()
                            + " | " + group
                            + " | " + visibility
                            + " | " + state
                            + " | " + command.description();
                })
                .collect(Collectors.joining(System.lineSeparator()));
    }

    public record CommandInfo(
            String command,
            String group,
            String description,
            boolean hidden,
            boolean available,
            String reason) {
    }
}
```

`CommandCatalogInspector` neither registers nor mutates commands. It only reads the current snapshot, maps each `CommandRegistration` to a `CommandInfo`, and sorts by name so results are easy to compare.

The inspected fields mean:

| Field | Meaning |
|---|---|
| `getCommand()` | Command name typed by the user |
| `getGroup()` | Group used to organize commands |
| `getDescription()` | Command description |
| `isHidden()` | Whether the command is marked hidden |
| `getAvailability()` | Availability status at read time |
| `getAvailability().getReason()` | Reason when the command is currently unavailable |

### 4.1. Exposing the Inspector as a Terminal Command

If you want operators to run `commands list` directly, you can register a programmatic command backed by the inspector:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class CommandDiagnosticsConfiguration {

    @Bean
    CommandRegistration commandList(
            CommandCatalogInspector inspector,
            CommandRegistration.BuilderSupplier builders) {
        return builders.get()
                .command("commands list")
                .withTarget()
                    .function(context -> inspector.format())
                    .and()
                .build();
    }
}
```

In a Boot application, this `CommandRegistration` bean is added to the catalog by auto-configuration. After startup, you can type:

```text
shell:> commands list
customer list | Customer | visible | available | List customers
report status | Reports | visible | available | View report status
report download | Reports | visible | unavailable: you are not connected | Download report
internal refresh | Internal | hidden | available | Refresh internal configuration
commands list | (no group) | visible | available |
```

This is sample output. The actual list depends on commands registered in the application. The `commands list` command also appears in the catalog itself because it is a registered command.

## 5. Distinguishing Registered, Hidden, and Unavailable

Do not collapse all states into a single yes/no flag. These three concepts answer three distinct questions.

### 5.1. Registered

A command being present in `getRegistrations()` means the catalog holds a corresponding registration. This is what to confirm when troubleshooting a command that was not discovered after Spring configuration.

### 5.2. Hidden

`isHidden()` indicates the command is marked hidden. This attribute serves how command lists are organized and displayed. A hidden command is still a registration in the catalog; therefore, when auditing the full configuration, do not exclude it from audit reports.

If the goal is producing a user-friendly listing for end users, you can filter out hidden commands. If the goal is diagnosing configuration, keep them and clearly flag their `hidden` status.

### 5.3. Currently Unavailable

Spring Shell lets commands provide an `Availability` status. A command may be registered yet temporarily unable to run due to application state.

For example, `download` is only available when the user is connected:

```java
Availability availability = connected
        ? Availability.available()
        : Availability.unavailable("you are not connected");
```

With programmatic registration, status can be supplied via `availability(...)` using a `Supplier<Availability>`. With the annotation model, availability providers can be declared using the mechanism supported by your version.

When displaying the list, keep unavailable commands and explain the reason. Leaving them out of diagnostic reports can mislead operators into thinking a command was never registered or was lost by component scanning.

## 6. Checking the Impact of Spring Configuration

The command list is the combined result of Spring configuration and Spring Shell configuration. When a command is missing or extra, check in the following order.

### 6.1. Component Scanning and Command Targets

For the annotation model, verify the command class is picked up in the ApplicationContext and not excluded by `excludeFilters`, scan packages, or module settings. Then verify the target registration mechanism is enabled.

A class annotated with `@Component` whose command methods were not registered can still exist as an ordinary bean. Inspect the catalog to confirm the command is actually present.

### 6.2. Profiles and Bean Conditions

`@Profile`, `@ConditionalOnProperty`, and other configuration conditions can make command beans appear only in certain environments. As a result, the list on a developer machine can differ from production.

When inspecting, record active profiles and properties. Integration tests should boot contexts with the same profiles and settings used by the target environment.

### 6.3. Command Registration Beans and Customizers

Check whether `CommandRegistration` beans were created and which customizers added or removed registrations. If a command is built programmatically, dependency errors or bean conditions can prevent it from appearing in the catalog.

### 6.4. Dynamic Resolvers

If the application uses `CommandResolver`, commands may depend on runtime state. Inspect resolver output under the corresponding state and verify real command resolution. Do not treat a startup snapshot as an immutable list for the entire shell session.

## 7. Testing the Post-Configuration Command List

Integration tests should assert that critical commands exist in the catalog once Spring builds the context. This catches scan, profile, or programmatic registration errors early.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.shell.command.CommandCatalog;

@SpringBootTest
class CommandRegistrationTests {

    @Autowired
    private CommandCatalog commandCatalog;

    @Test
    void registersCustomerListCommand() {
        assertTrue(commandCatalog.getRegistrations().containsKey("customer list"));
    }
}
```

This example checks one specific command. Projects can add further checks:

| Case | What to Verify |
|---|---|
| Required command | Corresponding key exists in the catalog |
| Profile-specific command | Present or absent accurately per active profile |
| Hidden command | Registered and `isHidden()` returns `true` |
| State-dependent command | Availability reflects current state |
| Programmatic command | Bean is placed into the catalog |
| Dynamic command | Resolver returns the command for the configured state |
| Duplicate-named command | Startup or registration detects conflicts per version rules |

Do not check only command count. The count can remain unchanged while one command silently replaces another. Check important command names, required metadata, and availability status.

## 8. Why `help` and `CommandCatalog` Can Present Different Views

The `help` command serves end users: it presents commands according to the shell UI and active configuration. The catalog serves registration management and resolution.

The two views can differ because:

- A command is marked hidden.
- A command is currently unavailable.
- A command only applies to a specific interaction mode.
- Help is customized via templates or formatting settings.
- A resolver generates dynamic commands based on state at resolution time.

Therefore, when a user reports that a command is missing from `help`, check the catalog first to determine whether the command is registered. Then check hidden flags, availability, interaction mode, and help rendering.

## 9. Common Errors

### Command Exists in Source but Not in Catalog

Check whether Spring detects the command class, enablement configuration is loaded, and the package is not excluded from component scanning. For programmatic registration, inspect the `CommandRegistration` bean and its bean conditions.

### Command Is in Catalog but Cannot Run

Check `getAvailability()` and the unavailability reason. If the command depends on a connection, permission, or session state, transition the application to the required state before invoking.

### Command Is in Catalog but Not in Help

Check the hidden flag, availability, interaction mode, and help templates. Never conclude a command is unregistered solely from the help screen.

### `getBeansOfType(CommandRegistration.class)` Misses Commands

This bean list does not represent every registration source. Read `CommandCatalog` to see the registrations managed by the shell.

### Command List Differs Between Test and Production

Compare active profiles, properties, dependencies, and dynamic resolvers. Ensure integration tests use configuration matching the target environment.

### Mutating the Returned Map Does Not Change Commands

`getRegistrations()` returns a copy. Use `register(...)` or `unregister(...)` on the catalog, or configure an appropriate customizer.

## 10. Notes When Using Spring Shell 4.x

The `CommandCatalog` and `CommandRegistration` examples in this article target the Spring Shell 3.x line. In Spring Shell 4.x, the programmatic API was redesigned: `CommandRegistry` is the command management point and commands are represented by `Command`.

In 4.x, you can read the command set via `CommandRegistry.getCommands()`. If you only need a formatted string of available, non-hidden commands, `Utils.formatAvailableCommands(commandRegistry)` provides built-in formatting.

Example:

```java
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.shell.core.utils.Utils;
import org.springframework.stereotype.Component;

@Component
public class CommandListReporter {

    private final CommandRegistry commandRegistry;

    public CommandListReporter(CommandRegistry commandRegistry) {
        this.commandRegistry = commandRegistry;
    }

    public String availableCommands() {
        return Utils.formatAvailableCommands(commandRegistry);
    }
}
```

Do not use 3.x's `org.springframework.shell.command.CommandCatalog` import in a 4.x application. When upgrading, consult the migration guide and API reference for your exact minor version because command types, registries, and initialization all changed.

## 11. Command List Verification Checklist

- [ ] Application has finished initializing the Spring ApplicationContext.
- [ ] Inspecting the active context's `CommandCatalog` in Spring Shell 3.x.
- [ ] Annotated command classes are discovered and registered by Spring.
- [ ] `CommandRegistration` beans are created under the expected profiles and conditions.
- [ ] Customizers and resolvers are verified if the application uses them.
- [ ] The list is sorted and cross-checked for critical command names.
- [ ] The `hidden` flag is distinguished from unavailable status.
- [ ] `Availability` reasons are recorded when commands cannot run yet.
- [ ] Integration tests use profiles and properties matching the target environment.
- [ ] If using Spring Shell 4.x, verify via `CommandRegistry` and corresponding 4.x APIs.

## 12. Self-Check Questions

**Question 1.** Why can't you just look up `CommandRegistration` beans to know all effective commands?

**Answer hint:** Commands can also be registered from annotation targets, resolvers, or customizers. `CommandCatalog` is the management point holding registrations used by Spring Shell.

**Question 2.** What type does `CommandCatalog.getRegistrations()` return, and can that map be used to register new commands?

**Answer hint:** It returns a copy of `Map<String, CommandRegistration>`. To alter the catalog, call `register(...)` or `unregister(...)` on the catalog.

**Question 3.** What does it mean when a command is in the catalog yet `getAvailability().isAvailable()` returns `false`?

**Answer hint:** The command is registered, but its current usage condition is not met. You can read `getReason()` to see why.

**Question 4.** Why can the command list in a test environment differ from production?

**Answer hint:** Profiles, properties, dependencies, bean creation conditions, and resolver states may differ between environments.

**Question 5.** Which API is used to inspect the command registry in Spring Shell 4.x?

**Answer hint:** Use `CommandRegistry`, which provides the command set via `getCommands()`; `Utils.formatAvailableCommands(...)` formats the list of available, non-hidden commands.

## Conclusion

To know which commands Spring Shell actually manages after Spring configuration, inspect the runtime catalog/registry rather than just reading source code or bean lists. In Spring Shell 3.x, `CommandCatalog.getRegistrations()` provides a map of `CommandRegistration` instances along with metadata to inspect names, groups, descriptions, hidden state, and usability.

Distinguish registered commands from currently available commands, check the effects of component scanning, profiles, customizers, and resolvers, and protect the expected list with integration tests. When moving to Spring Shell 4.x, use `CommandRegistry` and the corresponding new APIs to avoid mixing the two registry models.

## References

- [Spring Shell 3.4 — Command Catalog API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandCatalog.html)
- [Spring Shell 3.4 — CommandRegistration API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.html)
- [Spring Shell 3.4 — Command Catalog and Resolvers](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/appendices/techintro/commandcatalog.html)
- [Spring Shell 4.x — CommandRegistry API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html)
- [Spring Shell 4.x — Utils API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/utils/Utils.html)
- [Spring Shell — Migration guide 4.x](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
