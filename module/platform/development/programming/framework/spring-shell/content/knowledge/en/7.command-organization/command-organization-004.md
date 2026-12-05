# Command Aliases and Supported API Conditions

An alias lets users invoke the same command by multiple names. For example, a customer lookup operation can be invoked as `customer find`, `customer get`, or `cust find`. These names all route to the same handler, allowing users to type a shorter name or continue using older syntax while the application renames commands.

Spring Shell provides several command registration models. How you declare aliases depends on the API your project uses: the legacy `@ShellMethod` annotation, the newer `@Command` annotation, or programmatic registration via `CommandRegistration`. These APIs have different syntax and name-composition rules; check your dependency version before copying examples.

Spring Shell supports building CLIs via command declarations, argument handling, validation, help, and completion. This article focuses on defining command aliases, distinguishing command aliases from option aliases, and the version conditions to check when choosing the right API.

After this article, you will be able to:

- Explain the purpose and design of command aliases.
- Declare multiple invocation names using `@ShellMethod(key = ...)` in the legacy model.
- Declare aliases using `@Command(alias = ...)` in the new Spring Shell 3.x annotation model.
- Register aliases using `CommandRegistration.Builder.withAlias()` in the 3.x programmatic model.
- Recognize key differences between Spring Shell 2.x, 3.x, and 4.x.
- Verify aliases, prevent name conflicts, and preserve compatibility when renaming commands.

## 1. What is a command alias?

A command has one primary behavior but can be invoked using multiple names. For example:

```text
customer find --id 42
customer get --id 42
cust find --id 42
```

If all three invocations are declared as aliases of the same command, Spring Shell routes them to the same target. Users can choose whichever form is convenient while the application maintains a single business implementation.

Aliases are commonly useful in three situations:

1. **Shorthand names:** provide a short name for a frequently used command, such as `cust list`.
2. **Backward compatibility:** keep the old name when a command is renamed, preventing immediate disruption to scripts and user habits.
3. **Memorable synonyms:** support familiar phrasing such as `show`, `get`, or `view` for the same read operation.

Avoid creating too many aliases. An overly long list of names makes the interface harder to learn and document, and increases the chance of colliding with other commands.

### Distinguishing command aliases from option aliases

These two kinds of aliases operate at different levels:

| Type | Example | Meaning |
|---|---|---|
| Command alias | `customer find` and `customer get` | Two command names invoking the same operation. |
| Option alias | `customer find -i 42` and `customer find --id 42` | Two option names passing the same parameter. |

In the legacy API, an option can declare multiple names via `@ShellOption(value = {"-i", "--id"})`. That configuration does not create an alias for the `customer find` command; it only allows two ways to write the `id` parameter.

Additionally, a Spring Shell command alias is part of the command catalog. It differs from aliases defined in Bash, PowerShell, or OS profile files. Operating system shell aliases do not automatically become Spring Shell commands and may not exist when the command runs in a script or another environment.

## 2. Legacy model: multiple keys in `@ShellMethod`

In the legacy API of Spring Shell 2.x and 3.x, command classes are annotated with `@ShellComponent`, and methods are annotated with `@ShellMethod`. The `key` attribute accepts one or more command names. When multiple keys are passed, each key is an independent invocation name for the same method.

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class CustomerCommands {

    @ShellMethod(
            value = "Find a customer by ID.",
            key = {"customer find", "customer get", "cust find"})
    public String find(
            @ShellOption(value = {"-i", "--id"}) long id) {
        return "Finding customer #" + id;
    }
}
```

The three keys above are three complete command names. Users can run:

```text
customer find --id 42
customer get --id 42
cust find -i 42
```

In all three cases, Spring Shell invokes the `find()` method and maps `id` identically. Names in `key` can contain multiple words; spaces separate command segments.

### Key rules to remember for `key`

- If `key` is omitted, Spring Shell derives the name from the method name, typically converting camelCase to kebab-case.
- If `key` has one value, that is the explicitly specified command name.
- If `key` has multiple values, each value is an alternative invocation name for the same method.
- Keys are complete names. There is no mechanism that automatically takes part of the first key as a prefix for the remaining keys.
- `@ShellMethod.value` remains the short command description, not an alias.

This model suits applications already using `@ShellComponent` and `@ShellMethod`. If your project has migrated to the newer annotation model or programmatic registration, use the corresponding mechanism rather than mixing both models on the same command.

## 3. New annotation model in Spring Shell 3.x: `@Command(alias = ...)`

Spring Shell added the new annotation model starting in the 3.1.x line. This model uses `@Command` in place of the legacy `@ShellComponent` and `@ShellMethod` annotations. In Spring Shell 3.x, the `command` attribute sets the command name, while `alias` declares alternative names.

Example of a command with multiple aliases:

```java
import org.springframework.shell.command.annotation.Command;

@Command
public class CustomerCommands {

    @Command(command = "customer find",
            alias = {"customer get", "cust find"},
            description = "Find a customer by ID.")
    public String find() {
        return "Finding customer.";
    }
}
```

In this example, `customer find` is the primary name; `customer get` and `cust find` are two aliases. Each element of the `alias` array is an alternative name. For multi-word aliases, you can write the full name in one string as shown above.

### Using a class-level prefix

In Spring Shell 3.x, `@Command` can be placed at the class level to share a prefix and configuration with the command methods inside. A class-level alias serves as a prefix for method-level aliases:

```java
import org.springframework.shell.command.annotation.Command;

@Command(command = "customer", alias = "cust")
public class CustomerCommands {

    @Command(command = "find", alias = "get",
            description = "Find a customer by ID.")
    public String find() {
        return "Finding customer.";
    }
}
```

The primary name is `customer find`; the alias resolves to `cust get`. The class level supplies the prefix, while the method level supplies the subcommand and corresponding alias.

There is an easy-to-miss rule: if you declare an alias only at the class level without declaring an alias on the method, the class-level alias does not automatically generate an alternative name for every command. The class-level alias acts as a prefix when a method-level alias is declared. Check this case if `help` does not show or the shell does not accept an alternative name as expected.

### Enabling command registration in the new annotation model

In Spring Shell 3.x, placing `@Command` on classes and methods alone is not enough to register targets. You must enable command discovery with `@EnableCommand` or `@CommandScan`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.EnableCommand;

@Configuration
@EnableCommand(CustomerCommands.class)
public class ShellCommandConfiguration {
}
```

Or use `@CommandScan` on your application configuration to scan command targets within the selected package scope. This is a registration prerequisite for the new annotation model in Spring Shell 3.x. If you omit this step, commands and aliases may not appear in the command catalog even when annotations are written correctly.

## 4. Programmatic model in Spring Shell 3.x: `withAlias()`

When registering commands with `CommandRegistration`, aliases can be created through `withAlias()`. Each call to `withAlias()` opens an alias configuration; `command(...)` sets the alias name and `and()` returns to the main builder.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class CustomerCommandConfiguration {

    @Bean
    CommandRegistration customerFindCommand() {
        return CommandRegistration.builder()
                .command("customer", "find")
                .description("Find a customer by ID.")
                .withAlias()
                    .command("customer", "get")
                    .and()
                .withAlias()
                    .command("cust", "find")
                    .and()
                .withTarget()
                    .function(context -> "Finding customer.")
                    .and()
                .build();
    }
}
```

The primary command is `customer find`; the two aliases are `customer get` and `cust find`. Each `withAlias()` block creates one distinct alias. In `AliasSpec`, the elements passed to `command(String...)` are joined into a single multi-word name. Therefore, `.command("cust", "find")` creates one alias `cust find`, not two single aliases `cust` and `find`.

If you need three aliases, declare three `withAlias()` blocks. This explicit style helps readers see the exact names being created and avoids confusing the tokens of a multi-word name with a list of separate aliases.

## 5. Comparing APIs and version support conditions

Not every alias example works in every Spring Shell version. The following table helps choose the right implementation:

| API | Spring Shell 2.x | Spring Shell 3.x | Spring Shell 4.x |
|---|---|---|---|
| `@ShellMethod(key = {...})` | Available, legacy model | Available, part of the deprecated legacy model | Removed |
| `@Command(command = ..., alias = ...)` | Not in 2.x | Available from 3.1.x; supports class- and method-level aliases | `@Command(name = ..., alias = ...)` is method-level only; use `@CommandGroup` for prefix/group |
| `CommandRegistration.withAlias()` | No 3.x API | Available in 3.x programmatic model | Programmatic model redesigned around `Command` and `CommandRegistry` |

Key differences:

- **Spring Shell 2.x:** if using annotations, declare multiple keys in `@ShellMethod`. Do not copy 3.x `@Command(alias = ...)` into a 2.x project.
- **Spring Shell 3.x:** both the legacy API and the new model exist. `@ShellMethod` still works in 3.x releases but is marked legacy/deprecated; `@Command` and `CommandRegistration` are the newer options.
- **Spring Shell 4.x:** legacy annotations such as `@ShellComponent`, `@ShellMethod`, and `@ShellOption` have been removed. New annotations live in package `org.springframework.shell.core.command.annotation`; the `command` attribute changed to `name`, and `@Command` can no longer be placed at the class level. Use `@CommandGroup` when a shared prefix and group are needed.
- **Programmatic 4.x:** the command registration API was redesigned around `Command` and `CommandRegistry`; do not assume the 3.x `CommandRegistration` builder remains unchanged.

Before choosing an example, check the actual `spring-shell` version in Maven or Gradle, the package imports resolved by your IDE, and the matching API documentation. Do not rely solely on the Spring Boot version because a project may manage Spring Shell through a BOM or separate dependency management.

## 6. Choose a consistent model for your project

If existing code uses `@ShellComponent` and `@ShellMethod`, the smallest change is adding aliases to the `key` array. If the project already uses Spring Shell 3.x's new `@Command` model, declare `alias` at the appropriate class or method level. If commands are created via `CommandRegistration`, use `withAlias()`.

Do not define the same command across multiple models just to add aliases. Mixing multiple registration paths can introduce duplicate names in the command catalog, making it hard for maintainers to determine which target gets invoked. Pick one mechanism as the registration source for that command and verify the result after Spring starts up.

A helpful naming convention:

1. Keep one canonical primary name following a consistent structure, such as `customer find`.
2. Choose short aliases that remain meaningful, such as `cust find`.
3. When renaming, keep the old name as an alias during a transition period if script compatibility is needed.
4. Document aliases in CLI docs and usage examples.
5. Schedule removal of old aliases once users and scripts have migrated to the new name.

## 7. Verify aliases after registration

After starting the application, run `help` to confirm the primary command is registered. Detailed help lets you check syntax and descriptions. However, do not assume every help template renders all aliases in the same format; invoke each name directly to confirm behavior.

Example manual checks:

```text
help
help customer find
customer find --id 42
customer get --id 42
cust find --id 42
```

With the programmatic model, you can write integration tests to invoke each name through the test client or test harness supported by your Spring Shell version. Every name should route to the same target and accept equivalent parameters.

Items to verify:

- Primary command invokes the expected target.
- Every alias invokes the same target as the primary command.
- Multi-word aliases work with the expected token order.
- Options and option aliases behave identically across all command names.
- No alias collides with another command or another command's alias.
- Each command is registered once, with no unintended duplicate targets.
- Existing scripts using the old name continue working during the compatibility window.

## 8. Handling conflicts and renaming commands

Aliases must be unique across the command catalog. If two commands claim the same name, resolution can become ambiguous or fail registration depending on the mechanism and version. Do not rely on bean initialization order to determine which target wins.

When renaming `customer search` to `customer find`, you can roll out the change in steps:

1. Make `customer find` the primary name.
2. Add `customer search` as a transitional alias.
3. Update documentation and examples to prefer the new name.
4. Log or track usage if you need to know whether the old alias is still called.
5. Announce when the old alias will be removed.
6. Remove the alias once scripts and users have migrated.

Do not change the target or domain behavior simply because you added an alias. An alias is an alternative way to call the same operation; if two names require different behavior, declare two separate commands and separate their logic accordingly.

## 9. Common issues

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Alias in `@ShellMethod` does not run | Key is missing from the array or multi-word name was typed incorrectly | Check all `key` values and invoke the exact sequence. |
| `@Command(alias = ...)` is not registered | `@EnableCommand` or `@CommandScan` is not enabled in Spring Shell 3.x | Add the target registration mechanism for the new annotation model. |
| Class-level alias does not work | Alias declared only at class level while the method has no corresponding alias | Declare a method-level alias following prefix-composition rules. |
| `withAlias()` produces unexpected names | Elements of `command(String...)` mistaken for multiple separate aliases | Use one `withAlias()` block per alias and pass multi-word tokens in that block. |
| Import errors after upgrading to 4.x | Package changed and legacy API was removed | Use Spring Shell 4.x annotations and packages; change `command` to `name`. |
| Command runs the wrong target | Primary name or alias duplicates across registrations | Find and remove duplicate names in the command catalog. |
| Alias runs but options are not recognized | Confused command alias with option alias or option syntax mismatch | Verify command keys/aliases separately from each option's metadata. |

## 10. Hands-on exercise

Create a customer management command whose primary name is `customer find`. Complete the exercise using the API your project uses:

1. Add aliases `customer get` and `cust find`.
2. Keep the `--id` option and its `-i` alias for the customer identifier.
3. Invoke all three names with the same ID and verify they run the same handler.
4. Check `help` and detailed command help after startup.
5. Try declaring an alias that collides with another command name and observe how the application detects the conflict; then remove the conflict.
6. Rename the primary command from `customer find` to `customer lookup`, keeping `customer find` as a compatibility alias.
7. Record the API, package imports, and Spring Shell version in your project to explain why that alias syntax is supported.

Once finished, you should be able to explain how a command alias differs from an option alias, how each API defines aliases, and what changes are required when upgrading Spring Shell versions.

## References

- [Spring Shell 3.3 – Alias](https://docs.spring.io/spring-shell/reference/3.3/commands/alias.html): declaring aliases with `CommandRegistration` and `@Command`.
- [Spring Shell 3.3 – Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html): multiple keys in `@ShellMethod` and legacy API behavior.
- [Spring Shell 3.3 – Annotation Registration](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/annotation.html): `@Command`, `@EnableCommand`, and `@CommandScan`.
- [CommandRegistration.AliasSpec API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandRegistration.AliasSpec.html): configuring aliases in the 3.x programmatic model.
- [Spring Shell 4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): breaking changes when upgrading from 3.x to 4.x.
