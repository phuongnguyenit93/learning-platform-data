# Disabling or Replacing Built-In Commands Using Version-Supported Mechanisms

Spring Shell provides several built-in commands such as `help`, `clear`, `quit` or `exit`, `version`, and `script`. These commands help users look up usage, clear the screen, exit the shell, inspect the version, and run a script file. When an application needs a custom CLI experience, you can disable a built-in command or replace its behavior with an application implementation.

The replacement mechanism depends on the version. Spring Shell 3.4 provides marker interfaces such as `Help.Command` and `Script.Command`; a custom bean implementing the corresponding marker causes the default implementation to back off. Spring Shell 4 moves to the `Command` and `CommandRegistry` model: disable the built-in bean with a property, then register the replacement command. Do not carry over the 3.x marker interface override pattern directly into 4.x.

## 1. Identifying the Built-In Commands Group

Built-in commands are commonly categorized by purpose:

| Command | Purpose |
| --- | --- |
| `help` | Lists commands and displays usage instructions |
| `clear` | Clears the terminal screen |
| `quit`, `exit` | Ends the interactive shell loop |
| `version` | Displays the Spring Shell version and configured build info |
| `script` | Reads and sequentially executes commands from a file |
| `history` | Views or saves command history in versions that provide this command |
| `stacktrace` | Displays the stack trace of the most recent error in versions that provide this command |
| `completion` | Generates OS shell completion scripts in supported versions |

The actual list varies by release branch and added dependencies. Spring Shell 3.4.3 documentation lists `help`, `clear`, `exit`, `stacktrace`, `script`, `history`, `completion`, and `version`. Spring Shell 4.0.3 focuses on `help`, `clear`, `exit`, `version`, and `script`; several features that previously had standalone commands have changed or moved into other infrastructure. Therefore, check your exact version and inspect the commands present in your application's `help`. <Link url="https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/index.html" title="Built-In Commands — Spring Shell 3.4.3"/> · <Link url="https://docs.spring.io/spring-shell/reference/commands/builtin/index.html" title="Built-In Commands — Spring Shell 4.0.3"/>.

## 2. Distinguishing Disable, Hide, and Replace

These three operations produce different outcomes:

| Operation | Outcome | Can the user still invoke the command? |
| --- | --- | --- |
| Disable | Does not register the built-in implementation | No, unless another command with the same name is registered |
| Hide | Omitted from help or standard command listings | Yes, can still be invoked directly by name |
| Replace (override/replace) | Places the application's implementation in the built-in command's slot | Yes, with application-defined behavior |

For example, `hidden = true` is solely a display control. It is not a security mechanism and does not prevent the command from executing. If you need to eliminate `script`, disable the command using your version's mechanism; only consider hiding a command if you want to declutter help while still permitting internal invocation.

## 3. Spring Shell 3.4: Disabling a Built-In via Property

In Spring Shell 3.4, built-in commands can be disabled via a property named after the command:

```yaml
spring:
  shell:
    command:
      help:
        enabled: false
      script:
        enabled: false
      stacktrace:
        enabled: false
```

Property names follow `spring.shell.command.<command>.enabled`. For example, `spring.shell.command.help.enabled=false` disables the `help` command; `spring.shell.command.script.enabled=false` disables `script`. Properties can be set in `application.yml`, a dedicated profile, or passed via environment variables/startup arguments per Spring Boot configuration rules.

Example passing a startup argument:

```bash
java -jar app.jar --spring.shell.command.help.enabled=false
```

This property controls registration of the built-in command. If the application registers its own custom `help` command, the custom command can still appear according to the application's own configuration.

## 4. Spring Shell 3.4: Replacing via Marker Interface

Spring Shell 3.4 provides marker interfaces nested inside the built-in command classes. To replace a built-in, register a custom bean implementing the corresponding marker interface. The default implementation will back off.

Example replacing `help` with a help command following product conventions:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;
import org.springframework.shell.standard.commands.Help;

@ShellComponent
public class ProductHelpCommands implements Help.Command {

    @ShellMethod(key = "help", value = "Display application usage guide")
    public String help(
            @ShellOption(defaultValue = "") String command) {

        if (command.isBlank()) {
            return "Command groups: project, environment, deployment. "
                    + "Use help <command> for detailed instructions.";
        }

        return "Instructions for command: " + command;
    }
}
```

`Help.Command` is a marker interface signaling to Spring Shell that the application supplies its own help implementation. The `@ShellMethod(key = "help")` method creates the command with the same name. The example body is illustrative; in a real application, pull descriptions and parameters from your command catalog or product help service.

Similarly, you can implement the marker interface for the command to replace:

| Built-in 3.4 | Marker interface |
| --- | --- |
| `help` | `Help.Command` |
| `clear` | `Clear.Command` |
| `quit` | `Quit.Command` |
| `script` | `Script.Command` |
| `history` | `History.Command` |
| `stacktrace` | `Stacktrace.Command` |
| `completion` | `Completion.Command` |
| `version` | `Version.Command` |

The marker interfaces reside in `org.springframework.shell.standard.commands`. Use the marker for the exact capability; implementing the wrong marker will not cause a different built-in implementation to back off. The API docs for `Help.Command`, `Clear.Command`, `Quit.Command`, `Script.Command`, and `History.Command` explicitly describe this back-off mechanism. <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Help.Command.html" title="Help.Command API"/> · <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Clear.Command.html" title="Clear.Command API"/> · <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Script.Command.html" title="Script.Command API"/>.

## 5. Spring Shell 3.4: Combining Disable and Replace

If you want to replace a built-in with a custom command, usually the marker interface and a command with the same name are all you need. If you want to remove the capability altogether, set `enabled=false`.

Example replacing `script` with a script runner that validates allowed directories:

```java
import java.io.File;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.commands.Script;

@ShellComponent
public class WorkspaceScriptCommands implements Script.Command {

    @ShellMethod(key = "script", value = "Run a script inside the workspace")
    public String script(File file) {
        if (!file.isFile()) {
            throw new IllegalArgumentException("Script file not found.");
        }
        if (!file.getAbsolutePath().startsWith("/workspace/")) {
            throw new IllegalArgumentException("Script must reside inside the workspace.");
        }
        return "Accepted script " + file.getName();
    }
}
```

This is a condensed example of the extension point; a real script runner needs to use the application's parser/command executor and handle encoding, comments, per-line errors, and exit codes. If you only want to tweak help output or clear behavior, do not rewrite the entire script execution engine.

## 6. Spring Shell 4.0.3: Disabling Built-Ins via Property

Spring Shell 4 moves commands to the `Command` API, and auto-configuration creates the built-in beans. In Spring Shell 4.0.3, `StandardCommandsAutoConfiguration` creates the `help`, `clear`, `version`, and `script` commands when their respective properties permit.

Example disabling `help` and `script`:

```yaml
spring:
  shell:
    command:
      help:
        enabled: false
      script:
        enabled: false
```

Properties checked by auto-configuration:

| Built-in in `StandardCommandsAutoConfiguration` 4.0.3 | Property |
| --- | --- |
| `help` | `spring.shell.command.help.enabled` |
| `clear` | `spring.shell.command.clear.enabled` |
| `version` | `spring.shell.command.version.enabled` |
| `script` | `spring.shell.command.script.enabled` |

By default, these properties are enabled when unconfigured. The `StandardCommandsAutoConfiguration` 4.0.3 API confirms each bean uses `@ConditionalOnProperty` with `havingValue=true` and `matchIfMissing=true`. <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/StandardCommandsAutoConfiguration.html" title="StandardCommandsAutoConfiguration API — 4.0.3"/>.

Do not assume every command shown in help is created by this class. `quit`/`exit` controls the interactive shell loop; JLine-dependent features may be provided by other auto-configurations. Identify the exact bean and property for your version before disabling anything.

## 7. Spring Shell 4.0.3: Replacing via a `Command` Bean

In Spring Shell 4, any bean of type `Command` is automatically added to `CommandRegistry`. When replacing a built-in, disable the default implementation via its property first, then register a custom command with the same name.

Example replacing `help` with a custom command:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
public class CustomHelpConfiguration {

    @Bean
    Command productHelpCommand() {
        return Command.builder()
                .name("help")
                .description("Display help according to product conventions")
                .execute(context -> {
                    context.outputWriter().println(
                            "Use help <command> to view instructions for each command.");
                });
    }
}
```

Combined with configuration:

```yaml
spring:
  shell:
    command:
      help:
        enabled: false
```

The property prevents the default help implementation from being created; the `productHelpCommand` bean supplies the application's `help` command. Without disabling the built-in, two commands with the same name can conflict when the registry initializes. The custom command should provide a description, help, options, and behavior matching the CLI contract published by your application.

Spring Shell 4 also supports the new annotation model with `@Command` on Spring bean methods. You can use annotations to build a replacement command; the same principle applies: disable the built-in first and ensure only one command is registered under that name. <Link url="https://docs.spring.io/spring-shell/reference/commands/registration.html" title="Command Registration — Spring Shell 4.0.3"/>.

## 8. Replacing Commands at Runtime with `CommandRegistry`

When commands vary by plugins, modules, or features toggled during a session, Spring Shell 4 provides `CommandRegistry` to register and unregister commands at runtime. The registry can look up commands by name, register new commands, and unregister existing ones.

Example replacing the `help` command after the shell has initialized:

```java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.stereotype.Component;

@Component
public class RuntimeCommandSwitcher {

    private final CommandRegistry registry;

    public RuntimeCommandSwitcher(CommandRegistry registry) {
        this.registry = registry;
    }

    public void replaceHelp(Command replacement) {
        Command current = registry.getCommandByName("help");
        if (current != null) {
            registry.unregisterCommand(current);
        }
        registry.registerCommand(replacement);
    }
}
```

Order matters: fetch the current command, unregister it, then register the replacement command. This avoids keeping two implementations with the same name in the registry. `CommandRegistry` is automatically populated by Spring Shell from `Command` beans in the application context; only use runtime manipulation when you genuinely need to alter the command set mid-run. <Link url="https://javadoc.io/static/org.springframework.shell/spring-shell-core/4.0.3/org/springframework/shell/core/command/CommandRegistry.html" title="CommandRegistry API — 4.0.3"/>.

If the replacement command is also declared as a `Command` bean, Spring Shell registers that bean automatically at startup. Do not call `registerCommand` a second time for the same bean after the registry has already loaded it, unless you intentionally unregistered it and are running a controlled re-registration flow.

## 9. Distinguishing `hidden` from Disable

Spring Shell lets you hide commands from the help listing. In Spring Shell 4, you can use `@Command(hidden = true)` or the hidden property on `Command.Builder`; 3.x programmatic APIs also have a `hidden` flag.

Example:

```java
@Command(name = "internal-diagnostics", hidden = true)
public String diagnostics() {
    return "Diagnostic information";
}
```

A hidden command can still be invoked if the user knows its name and has access. Therefore:

- Use `hidden` to reduce clutter in help.
- Use `enabled=false` or unregistering to remove a command from the registry.
- Use permission checks in the service layer to protect sensitive actions.

Do not treat hiding a command as an authorization layer.

## 10. Special Notes for `quit` and `exit`

`quit`/`exit` controls the interactive loop. If you remove the ability to leave the shell, users may be forced to kill the process from the terminal. Therefore, only alter this behavior when the product offers another explicit session-exit mechanism.

In Spring Shell 3.4.3, the API provides the `Quit.Command` marker and `spring.shell.command.quit.enabled=false`; it can be replaced or disabled via 3.x built-in mechanisms. In Spring Shell 4.0.3, built-in docs list `exit`, yet `StandardCommandsAutoConfiguration` 4.0.3 does not create a quit bean alongside help/clear/version/script. 4.0.4 docs add that `spring.shell.command.quit.enabled=false` only excludes `quit` from the registry in non-interactive mode; it does not affect the interactive shell, where `quit`/`exit` continues to work so users can exit. Do not apply 4.0.4 guidance to 4.0.3 without verifying the exact release. <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Quit.Command.html" title="Quit.Command API — 3.4.3"/> · <Link url="https://docs.spring.io/spring-shell/reference/commands/builtin/exit.html" title="Exit — Spring Shell 4.0.4"/>.

## 11. Key Differences Between Spring Shell 3.4 and 4.0.3

| Topic | Spring Shell 3.4.3 | Spring Shell 4.0.3 |
| --- | --- | --- |
| Command model | Legacy `@ShellMethod`, programmatic `CommandRegistration`, and new annotation model | `@Command` on Spring beans or `Command` beans |
| Overriding built-ins | Bean implementing a marker interface such as `Help.Command`; standard bean backs off | Disable built-in via property, then register a custom `Command` with the same name |
| Disabling built-ins | `spring.shell.command.<name>.enabled=false` | Properties supported by each built-in auto-config, e.g. help/clear/version/script |
| Dynamic registration | Relies on 3.x command registration mechanisms | `CommandRegistry.registerCommand` and `unregisterCommand` |
| Hiding commands | `hidden` flag in registration | `@Command(hidden = true)` or builder |
| Exit/quit | `Quit.Command` marker and quit property | Controls the interactive shell; check exact version before modifying |

Spring Shell 4 is an API redesign. The marker interfaces in `org.springframework.shell.standard.commands` belong to the 3.x model and are not the general replacement approach in 4.x. The migration guide describes the new command model and how commands are defined via `Command.Builder`/`CommandRegistry`. <Link url="https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide" title="Spring Shell v4 Migration Guide"/>.

## 12. Verifying After Disabling or Replacing

After changing configuration, test the registry, help output, and execution behavior. Checking help alone is insufficient because a hidden command can still be invoked directly.

Recommended test matrix:

| Check | Expected outcome |
| --- | --- |
| `help` after disabling a built-in | The disabled command no longer appears in the list |
| Invoke the disabled command name | Parser reports command not found if no replacement implementation exists |
| Invoke the command after replacement | Custom implementation executes |
| `help <command>` | Displays description and options of the new implementation |
| Command aliases | No unintended old aliases remain; new aliases work properly |
| `--help` or `-h` | Help behavior remains consistent if supported by the command |
| Scripts using the disabled command | Script reports a clear error or is updated to the new command |
| Runtime unregister/register | Old command is absent from the registry and new command is invocable |
| Quit/exit | Users still have a designed way to terminate the shell |

In Spring Shell 4, you can inspect the registry via `getCommandByName` and `getCommands`, and run commands with the version's test support. When using Spring Boot, also verify that properties load in the right profile; when running the JAR, confirm profiles/arguments in the deployment environment match what was tested.

## 13. Common Mistakes

| Symptom | Cause | How to fix |
| --- | --- | --- |
| Default command still appears | Wrong property name, wrong profile, or set after auto-configuration ran | Inspect `spring.shell.command.<name>.enabled` in Environment at startup |
| Two commands with the same name conflict | Registered custom command without disabling the built-in | Disable the built-in before adding the replacement implementation |
| Marker interface has no effect in 4.x | Using 3.x override pattern on the new API | Use properties and `Command` beans/registry |
| Command vanishes from help yet still runs | Only set `hidden = true` | Disable via property or unregister the command |
| Replacing help loses parameter documentation | New implementation only prints a generic message | Build help from command metadata or preserve `help <command>` syntax |
| Old scripts fail to run | Script depends on a command that was just disabled or renamed | Update scripts and CLI docs together |
| Cannot disable `quit` in interactive mode | Quit/exit is retained by the shell to exit the loop | Keep the exit mechanism; check behavior for your exact Spring Shell version |
| Runtime registry contains duplicate commands | Registered replacement without unregistering the old command | Unregister the current command before registering the new one |

## 14. Comprehensive Hands-on Exercise

Create a project management CLI with custom help and a strict script policy:

1. Identify your Spring Shell version and list the built-ins present in `help`.
2. In Spring Shell 3.4, implement `Help.Command` and build a `help` command formatted per product conventions.
3. Disable `script` with `spring.shell.command.script.enabled=false` if product policy prohibits running arbitrary scripts.
4. In Spring Shell 4.0.3, disable built-in `help` via property and register a `Command` bean with the same name.
5. Create a `CommandRegistry` switcher to swap the `help` command when a help plugin is enabled or disabled during a session.
6. Mark a diagnostic command as hidden and confirm it can still be invoked when the user knows its name.
7. Test `help`, `help <command>`, command aliases, old scripts, and exiting the shell.
8. Write integration tests for both the built-in disabled configuration and the replacement implementation.

Upon completion, you should be able to explain the difference between disable, hide, and override; why Spring Shell 3.4 uses marker interfaces; how Spring Shell 4 manages commands through the registry; and why you must test both help output and direct command invocation.

## 15. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Identification | Know which built-ins exist in the version being used |
| Disable | Can disable a command using the properly named property |
| Override 3.x | Use the right marker interface so the standard implementation backs off |
| Replace 4.x | Register a `Command` bean after disabling the default implementation |
| Registry | Unregister old commands and register new ones in the right sequence |
| Hidden | Distinguish hiding a command from disabling a command |
| Exit | Keep shell exit behavior suitable for the version and mode |
| Testing | Verify help, invocation, aliases, scripts, and registry |

## References

- [Spring Shell 3.4.3 — Built-In Commands](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/index.html)
- [Spring Shell 3.4.3 — `Help.Command`](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Help.Command.html)
- [Spring Shell 3.4.3 — `Clear.Command`](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Clear.Command.html)
- [Spring Shell 3.4.3 — `Script.Command`](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Script.Command.html)
- [Spring Shell 3.4.3 — `Quit.Command`](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Quit.Command.html)
- [Spring Shell 4.0.3 — Built-In Commands](https://docs.spring.io/spring-shell/reference/commands/builtin/index.html)
- [Spring Shell 4.0.3 — StandardCommandsAutoConfiguration](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/StandardCommandsAutoConfiguration.html)
- [Spring Shell 4.0.3 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.0.3 — CommandRegistry API](https://javadoc.io/static/org.springframework.shell/spring-shell-core/4.0.3/org/springframework/shell/core/command/CommandRegistry.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
