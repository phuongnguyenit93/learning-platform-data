# Class-Level Shared Settings on @Command in 3.x

In Spring Shell 3.x, the `@Command` annotation belongs to the new command declaration model. When placed on a method, it marks that method as a command eligible for registration. When placed on a class, `@Command` supplies a shared prefix and default settings used across the `@Command` methods inside that class.

Class-level declarations help organize related commands into a cohesive, consistently structured command set. For example, a customer management class can declare the `customer` prefix, the `Customer Management` help group, and a shared interaction mode; the methods inside then define `find`, `list`, and `count`. Users invoke `customer find` or `customer list` instead of specifying a separate full prefix on every operation.

This content focuses on the new annotation model in Spring Shell 3.1.x and later 3.x releases that support class-level `@Command`. Spring Shell 3.x also includes the legacy annotation model (`@ShellComponent`, `@ShellMethod`, and `@ShellOption`); those annotations follow separate configuration rules and should not be mixed with the `@Command` examples below.

## Two Scopes of @Command

In the 3.1.x API, `@Command` can be placed in two locations:

- **Class level (`TYPE`):** supplies a command prefix, alias prefix, and shared metadata for the command methods in the class.
- **Method level (`METHOD`):** defines a concrete command, its subcommand name, and command-specific metadata.

A class-level annotation does not create an executable command on its own. A command still requires a method annotated with `@Command` at the method level. The class containing those methods must be included in command registration via `@EnableCommand` or `@CommandScan`.

```mermaid
flowchart TD
    A[Class-level @Command] --> B[Prefix and default metadata]
    B --> C[Method @Command: find]
    B --> D[Method @Command: list]
    B --> E[Method @Command: count]
    C --> F[customer find]
    D --> G[customer list]
    E --> H[customer count]
```

The diagram above shows how a class-level prefix combines with method-level command names. Individual methods can override certain metadata such as `group` or `description` when they need to differ.

## Shareable Attributes

The `org.springframework.shell.command.annotation.Command` API in Spring Shell 3.1.x exposes the following attributes. Those supported at the class level act as default metadata for `@Command` methods in the same class.

| Attribute | Meaning at Class Level | How Method-Level Uses It |
|---|---|---|
| `command` | Shared command name prefix | Method command name is appended after this prefix |
| `alias` | Shared alias prefix | Method-level alias is combined with the class alias prefix |
| `group` | Default help group | Methods inherit the group; a method may override it |
| `description` | Default description | Methods inherit the description; a method may override it |
| `hidden` | Default hidden value in annotation metadata | The API describes class-level values as inherited by mapping methods; see the support note below |
| `interactionMode` | Default interaction mode | Mapping methods inherit this mode; specific methods can declare their own mode |

### Command Prefix

The `command` attribute accepts a string array. You can write a space-separated string or multiple array elements; segments are split and trimmed of whitespace. When declared at the class level, this value becomes the prefix for method-level command names.

```java
@Command(command = "customer")
class CustomerCommands {

    @Command(command = "find")
    public String find() {
        return "Find customer";
    }

    @Command(command = "list")
    public String list() {
        return "Customer list";
    }
}
```

The two resulting commands are named `customer find` and `customer list`. The class only sets the shared prefix; the final operation name is still defined on each method.

For multi-part prefixes, you can write:

```java
@Command(command = { "customer", "manage" })
class CustomerManagementCommands {

    @Command(command = "find")
    public String find() {
        return "Find customer";
    }
}
```

The resulting command name is `customer manage find`. This structure is useful when a CLI covers many functional domains and needs hierarchical command naming.

### Alias Prefix

Class-level `alias` acts as an alias prefix. It combines with aliases declared at the method level to form command aliases. Setting `alias` only on the class without declaring aliases on methods will not automatically generate aliases for every command.

```java
@Command(command = "customer", alias = "cust")
class CustomerCommands {

    @Command(command = "find", alias = "f")
    public String find() {
        return "Find customer";
    }
}
```

The primary command is `customer find`; the combined alias is `cust f`. A method can declare multiple aliases as an array. In that case, each alias behaves as an individual alternative following Spring Shell's alias rules.

Alias prefixes are handy when the primary command name is long but invoked frequently. Keep aliases short and memorable, and avoid creating aliases that collide with other commands.

### Shared Help Group

The `group` attribute determines which group a command appears under in the help listing. When set at the class level, `@Command` methods in the class inherit that group. If a particular command belongs in a different group, override it directly on the method.

```java
@Command(command = "customer", group = "Customer Management")
class CustomerCommands {

    @Command(command = "find")
    public String find() {
        return "Find customer";
    }

    @Command(command = "count", group = "Reports")
    public long count() {
        return 0L;
    }
}
```

`customer find` belongs to the `Customer Management` group, whereas `customer count` belongs to `Reports`. The `group` attribute only affects how commands are organized in help; it does not prepend anything to the command name.

### Default Description

Class-level `description` acts as a default description inherited by command methods in the class. A method can declare its own description so help accurately explains its specific function.

```java
@Command(
        command = "customer",
        description = "Customer management operations"
)
class CustomerCommands {

    @Command(command = "list")
    public String list() {
        return "Customer list";
    }

    @Command(
            command = "find",
            description = "Find a customer by identifier"
    )
    public String find() {
        return "Customer details";
    }
}
```

`customer list` inherits the class-level description. `customer find` uses the method's own description. Write short descriptions with clear actions and outcomes so users understand the command when running `help`.

### Interaction Mode

`interactionMode` indicates which shell execution mode a command suits. The 3.x API defines these values:

- `InteractionMode.ALL`: the command is suitable for both modes.
- `InteractionMode.INTERACTIVE`: the command is intended for interactive sessions where the shell waits for further user input.
- `InteractionMode.NONINTERACTIVE`: the command is intended for non-interactive runs, typically processing arguments passed at startup and exiting.

Example setting a shared interaction mode for a group of commands:

```java
import org.springframework.shell.context.InteractionMode;

@Command(
        command = "session",
        interactionMode = InteractionMode.INTERACTIVE
)
class SessionCommands {

    @Command(command = "status")
    public String status() {
        return "Current session status";
    }

    @Command(command = "reset")
    public String reset() {
        return "Session reset";
    }
}
```

Both commands in the `session` group inherit the interactive mode. This hints to the shell which commands fit the active mode; it does not replace business-state checks such as whether a user has logged in or connected to a server.

### The hidden Attribute and Important Limitations

The 3.1.x annotation API includes a `hidden` attribute, and the API docs note that class-level metadata is inherited by mapping methods. However, the Spring Shell 3.x Hidden Command feature documentation explicitly states that hiding commands is not yet supported for annotation-based configuration. Therefore, do not rely on `@Command(hidden = true)` to guarantee a command is hidden across all 3.x releases. If hiding a command is strictly required, verify the exact release and use programmatic registration via `CommandRegistration` with the `hidden` configuration supported by that version.

Even when a command is hidden from help listings and autocompletion, hiding is not an authorization mechanism. If users know the command name, they may still be able to invoke it in configurations that support hidden commands. Enforce access control in your security layer or business logic.

## Complete Example: Customer Command Group

The following example combines class-level prefix, alias, help group, description, and interaction mode. Individual methods provide specific operations and override the description or group where needed.

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.shell.context.InteractionMode;

@Command(
        command = "customer",
        alias = "cust",
        group = "Customer Management",
        description = "Customer management operations",
        interactionMode = InteractionMode.INTERACTIVE
)
class CustomerCommands {

    private final CustomerService customerService;

    CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(
            command = "find",
            alias = "f",
            description = "Find customer by ID"
    )
    public String find(@Option(longNames = "id") String id) {
        return customerService.findById(id)
                .map(Customer::toString)
                .orElse("Customer not found: " + id);
    }

    @Command(command = "list")
    public String list() {
        return customerService.findAll().toString();
    }

    @Command(command = "count", group = "Reports")
    public long count() {
        return customerService.count();
    }
}
```

`CustomerService` and `Customer` are domain types defined by the application. Constructor injection provides the service to the command class; data queries live in the service so they can be reused and tested independently.

Resulting declarations:

| Command | Alias | Group | Description |
|---|---|---|---|
| `customer find` | `cust f` | Customer Management | Find customer by ID |
| `customer list` | No alias from class prefix | Customer Management | Customer management operations |
| `customer count` | No alias from class prefix | Reports | Customer management operations |

Notice that class-level `alias` only acts as a prefix for method-level aliases. `customer list` and `customer count` do not automatically get `cust list` or `cust count` unless those methods declare their own aliases.

## Registering Command Classes

Declaring `@Command` does not automatically register every annotated class. The application must select target classes for Spring Shell using `@EnableCommand` or `@CommandScan`.

### Selecting Specific Classes with @EnableCommand

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.EnableCommand;

@Configuration
@EnableCommand(CustomerCommands.class)
class ShellCommandConfiguration {
}
```

This approach fits when you want to specify explicitly which command classes enter the shell. You can list multiple classes in `@EnableCommand` when an application has several command groups.

### Scanning Packages with @CommandScan

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.shell.command.annotation.CommandScan;

@SpringBootApplication
@CommandScan
public class Application {
    public static void main(String[] args) {
        org.springframework.boot.SpringApplication.run(Application.class, args);
    }
}
```

When no package is specified, `@CommandScan` scans from the package of the annotated class and its subpackages. You can set `basePackages` or `basePackageClasses` to restrict the scan scope. Place the application class in an appropriate root package so command classes are discovered.

If a command does not appear, check `@EnableCommand`/`@CommandScan` configuration, package scope, and scan conditions first. Seeing `@Command` on a class in source code alone does not prove Spring Shell registered its methods.

## Relationship Between Class-Level and Method-Level

| Case | Outcome |
|---|---|
| `@Command` on class only | Supplies default metadata; no executable command method yet |
| `@Command` on method only | Registers command per method configuration, with no class prefix |
| Both class and method have `command` | Class name becomes prefix, method name is appended after it |
| Both class and method have `alias` | Method alias is combined with the class alias prefix |
| Both class and method have `group` | Method uses its own group if declared; otherwise inherits class group |
| Both class and method have `description` | Method uses its own description if declared; otherwise inherits class description |
| Class-level `interactionMode` | Mapping methods in the class inherit the declared interaction mode |

Do not confuse `group` with `command`: `group` organizes help, whereas `command` builds the invocation name structure. Likewise, `alias` is an alternative invocation name, not a new help group.

## Comparison with Legacy Annotations in Spring Shell 3.x

Spring Shell 3.x maintains two annotation models during the transition period:

| Aspect | New Annotation Model | Legacy Annotations |
|---|---|---|
| Marking command methods | `@Command` | `@ShellMethod` |
| Arguments/options | `@Argument`, `@Option` | Method parameters and `@ShellOption` |
| Setting class-level prefix | `@Command(command = "...")` | No class-level `@Command`; declare `key` on methods |
| Help group | `group` in `@Command` | `@ShellCommandGroup` on class/package or `group` in `@ShellMethod` |
| Target registration | `@EnableCommand`, `@CommandScan` | Legacy bean detection mechanism, usually with `@ShellComponent` |

If a project uses `@ShellComponent` and `@ShellMethod`, you cannot simply add `@Command(command = "customer")` on the class to turn legacy methods into subcommands. Migrate methods to the new annotation model group by group, or stay consistently on the legacy mechanism.

## Testing Shared Configuration

Verify actual command behavior in the shell rather than checking annotations solely via reflection. An integration test suite can verify:

1. The command class is registered and `@Command` methods appear in help.
2. Prefixed full names, such as `customer find`, invoke successfully.
3. Combined aliases, such as `cust f`, invoke the exact same operation.
4. Methods inherit class-level `group` and `description`.
5. Methods with their own `group` or `description` use the overridden metadata.
6. Commands specify an `interactionMode` compatible with the running shell mode.
7. Classes outside `@EnableCommand` or `@CommandScan` scope are not unexpectedly registered.

Expected sample shell session:

```text
shell:>customer find --id C1024
Customer details C1024

shell:>cust f --id C1024
Customer details C1024

shell:>customer list
[Customer list]

shell:>help customer find
NAME
    customer find - Find customer by ID
```

When testing group and description metadata, inspect `help` output or use Spring Shell's version-specific testing API. Calling `CustomerCommands.find()` directly does not test target discovery, prefix concatenation, alias registration, or how help renders metadata.

## Common Errors and Troubleshooting

| Symptom | Possible Cause | Fix |
|---|---|---|
| Only `find` works, not `customer find` | Method is not in a prefixed class or class-level annotation was not processed | Check the `org.springframework.shell.command.annotation.Command` import and annotation placement |
| No commands from the class appear | Class was not selected by `@EnableCommand`/`@CommandScan` | Check target registration configuration and package scope |
| Alias `cust f` does not work | Method lacks an alias or alias prefix did not combine as expected | Declare aliases on both class and method; verify in `help`/completion |
| Every command shows the shared description despite needing custom ones | Method did not declare its own `description` | Add a specific description on each method that needs to differ |
| Command appears in the wrong help group | Method-level `group` overrides class group, or class group was not applied | Check metadata at both levels and inspect `help` output |
| Command only works in one mode | `interactionMode` restricts execution mode | Check the active mode and inherited metadata |
| Import cannot resolve `@Command` | Accidentally using legacy package or API from another major version | Check Spring Shell 3.1.x+ dependencies and imports |

## Version Notes

The new `@Command` model was introduced starting in the Spring Shell 3.1.x line. Examples in this guide use the `command` attribute and the `org.springframework.shell.command.annotation` package. In Spring Shell 4.x, the annotation API was reorganized; current examples may use the `name` attribute and the `org.springframework.shell.core.command.annotation` package. Do not copy 4.x examples verbatim into a 3.x project without checking the API.

When upgrading versions, check the actual Spring Shell dependency, open the matching Javadoc, and run integration tests covering command names, aliases, help output, and interaction modes. In particular, do not treat the presence of an attribute in Javadoc as a guarantee that every feature is implemented for the annotation model in all 3.x releases; `hidden` is one case where checking the feature documentation notes is essential.

## References

- [Spring Shell 3.1.x API — Command annotation](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/annotation/Command.html): TYPE/METHOD targets and the meaning of each attribute.
- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html): the new annotation model, `@EnableCommand`, and `@CommandScan`.
- [Spring Shell 3.2 Annotation](https://docs.spring.io/spring-shell/reference/3.2/commands/registration/annotation.html): placing `@Command` on classes and methods.
- [Spring Shell 3.2 Alias](https://docs.spring.io/spring-shell/reference/3.2/commands/alias.html): combining class-level and method-level aliases.
- [Spring Shell 3.2 Hidden Command](https://docs.spring.io/spring-shell/reference/3.2/commands/hidden.html): limitations of hidden commands in the annotation model.
