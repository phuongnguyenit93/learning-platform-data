# Legacy Annotation Generations, the 3.x Model, and the 4.x Model

Spring Shell provides a foundation for building CLI applications using the Spring programming model. Instead of manually writing command-line parsers, type conversion mechanisms, help output, auto-completion, and interactive loops, the application declares commands and lets the framework handle the infrastructure. Business logic remains inside methods or command objects managed by the application.

The command declaration API has evolved across multiple generations. When reading older source code or upgrading an application, you need to distinguish three layers often grouped together as "legacy": Spring Shell 1.x CLI annotations, 2.x and 3.x Shell-style annotations, and the new annotation model introduced in 3.1.x. Spring Shell 4.x continues this new model while changing packages, naming conventions, and several runtime contracts.

| Generation | Typical Declaration Approach | Registration and Execution |
|---|---|---|
| Spring Shell 1.x | **CommandMarker**, **@CliCommand**, **@CliOption**, **@CliAvailabilityIndicator** | Detects command markers in the Spring context and maps annotated methods |
| Spring Shell 2.x to 3.0 | **@ShellComponent**, **@ShellMethod**, **@ShellOption** | Legacy annotations are converted into command registration metadata; from 2.1 onward, the **CommandRegistration** API is also available |
| Spring Shell 3.1 to 3.4 | **@Command**, **@Option**, and **CommandRegistration** API | Provides the new annotation model while keeping the legacy annotation model for compatibility; commands are managed via a command catalog |
| Spring Shell 4.x | **@Command**, **@Option**, **@Argument**, **@CommandGroup** | New annotations are standardized; the programmatic API uses **Command** and **CommandRegistry**; legacy annotations are removed |

## 1. Spring Shell 1.x: Early CLI Annotations

In the 1.x generation, a class providing commands was typically declared as a Spring bean using **@Component** and implemented the **CommandMarker** marker interface. This marker helped Spring Shell identify classes containing commands. Methods were annotated with **@CliCommand**, and parameters were described using **@CliOption**.

~~~java
import org.springframework.shell.core.CommandMarker;
import org.springframework.shell.core.annotation.CliAvailabilityIndicator;
import org.springframework.shell.core.annotation.CliCommand;
import org.springframework.shell.core.annotation.CliOption;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands implements CommandMarker {

    @CliCommand(value = "greet", help = "Send a greeting to someone.")
    public String greet(
            @CliOption(
                    key = { "name" },
                    mandatory = true,
                    help = "Name of the person to greet"
            ) String name) {
        return "Hello " + name;
    }

    @CliAvailabilityIndicator({ "greet" })
    public boolean isGreetAvailable() {
        return true;
    }
}
~~~

In this example:

- **CommandMarker** marks a class as capable of providing commands.
- **@CliCommand** defines the command name and help text. The command name is declared directly in the annotation rather than depending on the Java method name.
- **@CliOption** declares the parameter key, whether it is mandatory, and its help description.
- **@CliAvailabilityIndicator** determines whether a command is currently available. The application can use internal state to lock a command until the user completes a prerequisite step.

When running in the shell, the user can invoke the **greet** command and pass the **name** option. The method returns a string for the framework to display. This model leverages Spring Dependency Injection, but requires a marker interface and a dedicated set of CLI annotations.

When you encounter code using **CommandMarker** or **@CliCommand**, recognize it as the 1.x generation API. Do not mechanically rename **@CliCommand** to **@ShellMethod**: command organization, attribute names, and class discovery mechanisms changed between these two generations.

## 2. Spring Shell 2.x and the Legacy Annotation Model

In the next generation, Spring Shell moved to an annotation set more familiar to Spring applications:

- **@ShellComponent** marks a bean that can contain commands. This annotation is also a stereotype based on **@Component**.
- **@ShellMethod** marks a method that can be invoked from the shell. The **value** attribute describes the command; **key** specifies the command name and aliases.
- **@ShellOption** attaches to method parameters to declare option names, default values, and input handling behavior.

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class GreetingCommands {

    @ShellMethod(
            value = "Send a greeting to someone.",
            key = "greet"
    )
    public String greet(
            @ShellOption(
                    value = "--name",
                    defaultValue = "World"
            ) String name) {
        return "Hello " + name;
    }
}
~~~

If **key** is omitted, the method name is converted from camelCase to a hyphenated command name. For example, a **sayHello()** method can be invoked via **say-hello**. When you want stable command names for your public CLI API, declare **key** explicitly instead of relying on the method name.

**@ShellOption** allows overriding option names relative to Java parameter names, setting default values, and customizing parsing. Spring Shell also provides mechanisms for availability, validation, completion, and help. These annotations make commands quick to write and easy to read, fitting small applications or applications already using Spring Shell since 2.x.

### Architectural Shift in 2.1

Spring Shell 2.1 introduced **CommandRegistration** as a programmatic API for describing commands. Prior to this change, most command information was kept in **@ShellMethod** metadata, and the framework used reflection to invoke the method. The new design moved command definitions into a more explicit registration structure.

**CommandRegistration** lets you declare the command name, execution target, options, data types, parameter positions, and parsing rules. A registration can be provided as a Spring bean or registered dynamically via **CommandCatalog**. This enables applications to add or remove commands based on runtime state, instead of relying only on a fixed set of methods at startup.

~~~java
@Bean
CommandRegistration statusCommand() {
    return CommandRegistration.builder()
            .command("status")
            .withTarget()
                .function(context -> "Application is running")
                .and()
            .build();
}
~~~

Crucially, **@ShellMethod** and **@ShellOption** remained compatible. The framework translates the annotation model into registrations under the hood. Thus, starting from 2.1, there are two declaration approaches:

1. Annotation model: describes commands on Spring beans and methods.
2. Programmatic model: creates **CommandRegistration** directly to control command registration.

Version 2.1 also expanded terminal rendering, theming, and interactive UI components. Official GraalVM native image support was brought into the 3.x line; earlier experiments in 2.1 should not be interpreted as official support across the entire 2.x line.

## 3. Spring Shell 3.x: Two Annotation Models Coexisting

Spring Shell 3.x accompanies the Spring Boot 3 and Spring Framework 6 generation. For example, the 3.1.3 documentation uses JDK 17, Spring Boot 3.1.2, and Spring Framework 6.0.11. When choosing versions, cross-check your application's Spring Boot line and JDK rather than bumping Spring Shell alone.

In 3.x, two annotation models exist:

- **Legacy annotation model**: **@ShellComponent**, **@ShellMethod**, **@ShellOption**, and related annotations. They remain supported to give older applications time to migrate, but they are marked deprecated in the 3.x line.
- **New annotation model**: better supported starting in 3.1.x, using **@Command** and **@Option**. This model is designed to cover the capabilities of the **CommandRegistration** API and serves as the transition path toward 4.x.

### 3.1. The New Annotation Model

In 3.x, **@Command** can be placed on a method to mark a command. The annotation can also be placed on a class to declare a prefix or shared settings inherited by command methods within that class. **@Option** describes a method's named option.

~~~java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
@Command(command = "report", group = "Report commands")
public class ReportCommands {

    @Command(command = "show", description = "Display a report.")
    public String show(
            @Option(
                    longNames = "month",
                    shortNames = 'm',
                    required = true
            ) String month) {
        return "Displaying report for month " + month;
    }
}
~~~

With the class-level prefix **report** and method-level command **show**, users invoke **report show --month 2026-11**. In 3.x, the **longNames** and **shortNames** attributes are arrays, allowing multiple long or short names to be declared for the same option.

An important difference from the legacy model is that **@Command** does not automatically cause every class to be discovered. The application must enable command discovery using **@EnableCommand** or **@CommandScan**. With Spring Boot, you can place **@CommandScan** on the application class to scan command targets within the corresponding package scope. Without Spring Boot, you can specify target classes explicitly using **@EnableCommand**.

### 3.2. The Programmatic Model in 3.x

**CommandRegistration** remains the low-level API for describing commands. A registration holds the command name, execution target, and options. **CommandCatalog** manages the set of registrations known to the shell; the application can register or unregister a registration when system state changes.

~~~java
CommandRegistration exportCommand() {
    return CommandRegistration.builder()
            .command("export")
            .withOption()
                .longNames("format")
                .shortNames('f')
                .required()
                .and()
            .withTarget()
                .function(context -> {
                    String format = context.getOptionValue("format");
                    return "Exporting data in format " + format;
                })
                .and()
            .build();
}
~~~

Architecturally, the annotation model is a convenient declaration syntax for application developers; the registration model represents commands in the structure used by the runtime. Both feed into command parsing and execution. Therefore, **@Command** should not be viewed as a separate runtime from **CommandRegistration** in 3.x.

~~~mermaid
flowchart TD
    A["Annotation model<br/>legacy or new"] --> C["Command registration"]
    B["Programmatic model<br/>CommandRegistration"] --> C
    C --> D["CommandCatalog"]
    E["User command line"] --> F["Command parser"]
    D --> G["Resolve command and target"]
    F --> G
    G --> H["Execute method or function"]
    H --> I["Result displayed in shell"]
~~~

The new model solved a practical issue with legacy annotations: new capabilities often had to be added to the registration API first, and only later represented via the old annotations. Version 3.1.x created a new annotation set so features could stay synchronized with registration without breaking applications still using **@ShellMethod**.

### 3.3. Which Model Should You Use in a 3.x Project?

For new code on 3.1–3.4, prefer **@Command** and **@Option** when commands have a static structure declared on Spring beans. Choose **CommandRegistration** when you need to create commands dynamically, control options at a fine-grained level, or build a custom runtime integration layer.

For existing applications using **@ShellComponent**, **@ShellMethod**, and **@ShellOption**, you can maintain them on 3.x during the transition period. However, avoid adding new commands using the legacy model, as these annotations are deprecated in 3.x and removed in 4.x.

## 4. Spring Shell 4.x: Standardized Command Model

Spring Shell 4 is a major version with compatibility changes. The 4.x line is based on Spring Framework 7 and requires Spring Boot 4 or higher when integrated with Spring Boot. The official migration guide recommends upgrading applications to the latest 3.4.x release before moving to 4.x to reduce the number of simultaneous changes.

### 4.1. Legacy Annotations Removed

**@ShellComponent**, **@ShellMethod**, **@ShellOption**, and related annotations were removed in 4.x. Source code still importing these types will not compile after upgrading the dependency. Migrate to **@Command**, **@Option**, **@Argument**, and annotations under the **org.springframework.shell.core.command.annotation** package.

The new model establishes clearer rules:

- **@Command** is placed only on command methods. The class declaring the method must be a Spring bean, such as via **@Component** or **@Service**.
- The **command** attribute of **@Command** in 3.x is renamed to **name** in 4.x.
- **@Command** is no longer placed on classes to declare a prefix. Use **@CommandGroup(prefix = ..., name = ...)** to group commands within the same class.
- **@Option** uses single-valued **shortName** and **longName** instead of the array-based **shortNames** and **longNames** from 3.x.
- **@Argument(index = ...)** describes positional parameters. **@Arguments** can collect multiple remaining arguments into an array or collection.

~~~java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;

@CommandGroup(prefix = "report", name = "Report commands")
public class ReportCommands {

    @Command(name = "show", description = "Display a report.")
    public String show(
            @Argument(index = 0, description = "Reporting period") String period,
            @Option(
                    shortName = 'v',
                    longName = "verbose",
                    description = "Display detailed information"
            ) boolean verbose) {
        if (verbose) {
            return "Displaying detailed report for " + period;
        }
        return "Displaying report for " + period;
    }
}
~~~

**@CommandGroup** is also a Spring component stereotype. The **report** prefix applies to the command methods in the class, so the command takes the form **report show 2026-11 --verbose**. If a command needs a different group, a separate group can be declared at the method level.

### 4.2. Command Discovery and Command Registration

With Spring Boot 4, command scanning is enabled automatically via auto-configuration. You do not need to declare **@CommandScan** as in 3.x. When running Spring Framework without Spring Boot, you still need to enable discovery using **@EnableCommand**.

The programmatic API was also redesigned. Replacing **CommandRegistration** and **CommandCatalog** from 3.x, 4.x uses:

- **Command**: the contract for a command. Its **execute(CommandContext)** method runs the command and returns an **ExitStatus**.
- **Command.Builder**: creates commands via a builder, declaring name, description, options, and execution logic.
- **CommandRegistry**: stores the set of commands callable by the shell; supports dynamically registering or unregistering commands.
- **CommandParser** and **CommandExecutor**: parses input and coordinates execution of the resolved command.

Example of creating a command using the builder:

~~~java
@Bean
Command statusCommand() {
    return Command.builder()
            .name("status")
            .execute(context -> {
                context.outputWriter().println("CLI ready");
            });
}
~~~

In 4.x, beans of type **Command** are automatically added to **CommandRegistry**. The **execute** contract returns **ExitStatus**, making exit codes and outcome descriptions clearer. Exception-to-exit-code mapping uses **ExitStatusExceptionMapper**, which replaces **CommandExceptionResolver** from 3.x.

~~~mermaid
flowchart TD
    A["User enters command"] --> B["ShellRunner"]
    B --> C["CommandParser"]
    C --> D["CommandRegistry"]
    D --> E["CommandExecutor"]
    E --> F["Command.execute(CommandContext)"]
    F --> G["ExitStatus and output"]
~~~

### 4.3. Clearer Separation Between Core and Terminal Adapters

In 4.x, **spring-shell-core** no longer depends directly on Spring Boot or JLine:

- If using Spring Boot, add the Spring Shell starter or configure **spring-shell-core-autoconfigure**.
- If you need JLine's advanced terminal experience, add the **spring-shell-jline** dependency.
- If you only need a basic console, **SystemShellRunner** uses the JDK's **java.io.Console** and does not require JLine.
- **NonInteractiveShellRunner** serves commands executed from command-line arguments, scripts, and automation pipelines.

Runners represent different ways of operating the shell. An application context selects a single **ShellRunner** to run at a time. By default, 4.x runs in interactive mode; set **spring.shell.interactive.enabled=false** to run non-interactively. In non-interactive mode, the application accepts commands from startup arguments, executes them, and terminates. Commands are no longer marked individually as interactive-only or non-interactive-only via **InteractionMode** as in 3.x.

This separation prevents command processing from being tied to a specific terminal library. In exchange, when upgrading from 3.x, you need to check your JLine dependency and runner configuration rather than assuming all legacy terminal capabilities remain bundled in core.

## 5. Quick Reference When Reading or Migrating Code

| In 1.x or 2.x–3.x Code | Approach in 4.x |
|---|---|
| **CommandMarker** and **@CliCommand** | Create a Spring bean and annotate methods with **@Command** |
| **@CliOption** | Use **@Option** for named options or **@Argument** for positional parameters |
| **@ShellComponent** and **@ShellMethod** | Use a bean containing **@Command** methods |
| **@ShellOption** | Use **@Option** or **@Argument** depending on input syntax |
| **@Command(command = "show")** from 3.x | **@Command(name = "show")** |
| **@Command(command = "report")** on a class in 3.x | **@CommandGroup(prefix = "report", name = "...")** |
| **@Option(longNames = "verbose", shortNames = 'v')** from 3.x | **@Option(longName = "verbose", shortName = 'v')** |
| **@CommandScan** in a Spring Boot 3.x app | Remove this annotation; Spring Boot 4 enables command scanning automatically |
| **@EnableCommand** in a non-Boot app | Continue using **@EnableCommand** to enable command discovery |
| **@OptionValues** | Use **CompletionProvider** at the command level |
| **@CommandAvailability** | Declare **availabilityProvider** on **@Command** |
| **CommandRegistration** and **CommandCatalog** | Use **Command**, **Command.Builder**, and **CommandRegistry** |
| **CommandExceptionResolver** and **CommandHandlingResult** | Use **ExitStatusExceptionMapper** and **ExitStatus** |
| **InteractionMode** on commands | Choose interactive or non-interactive mode at shell startup |

Migration steps should be carried out in the following order:

1. **Lock a compatible foundation.** Spring Shell 4 requires Spring Framework 7 and Spring Boot 4 or higher when using Boot. Before upgrading, update your 3.x project to the latest 3.4.x branch as recommended by the migration guide.
2. **Update dependencies.** Check the starter in use, the auto-configuration module name, and the JLine dependency. **spring-shell-autoconfigure** was renamed to **spring-shell-core-autoconfigure**; standard modules were merged into core, and table support moved into JLine.
3. **Replace legacy annotations.** Convert each command from **@ShellMethod** to a **@Command** method; classify parameters into **@Option** or **@Argument**. Update imports to **org.springframework.shell.core.command.annotation**.
4. **Update naming attributes.** Rename **command** to **name**, **longNames** to **longName**, and **shortNames** to **shortName**. If an older class used **@Command** to set a prefix or group, switch to **@CommandGroup**.
5. **Fix command discovery.** Remove **@CommandScan** in Spring Boot 4 applications. For non-Boot applications, keep **@EnableCommand**.
6. **Review extension points.** Migrate completion, availability, and exception mapping to the new providers/APIs. Check APIs removed in the migration guide, especially **@OptionValues**, **CommandExceptionResolver**, and **InteractionMode**.
7. **Select a runner and test real behavior.** Determine whether the application needs a basic console, JLine, or non-interactive mode; test interactive commands, direct startup argument invocations, and scripts if your project supports those flows.

Upgrading should not be treated as a simple import replacement. Several changes affect command syntax, command grouping, discovery, completion, exit codes, and runner selection. After migrating, re-verify help output and any commands invoked by scripts or external systems.

### Notes on GraalVM Native Image

The migration guide currently notes that, as of Spring Shell 4.0.0, annotation-based command registration is not yet supported for GraalVM native compilation; programmatic command declaration is the supported path within the stated limitations. If your application requires a native image, check the issues and release notes for your exact deployment version before deciding on a command architecture. Do not infer native image compatibility merely because the application runs on the JVM.

## 6. Choosing a Model by Version and Needs

- **Maintaining a 1.x application:** keep the legacy API until a clear upgrade plan is in place. When migrating, refactor marker interfaces, command names, and options rather than swapping annotations one-for-one.
- **Maintaining a 2.x or 3.0 application:** legacy Shell annotations help preserve compatibility. For projects needing long-term extensibility, upgrade to an appropriate 3.x line first and then move commands to the new annotation model or programmatic registration.
- **Developing on 3.1–3.4:** prefer **@Command** and **@Option** for statically declared commands; use **CommandRegistration** when dynamic registration or low-level configuration control is needed. Avoid adding new code that depends on deprecated annotations.
- **Developing or upgrading on 4.x:** use the new annotation package and **Command**/**CommandRegistry** APIs. Choose **@CommandGroup** for command groups; choose the programmatic model when dynamic registration or native image requirements demand it.

At the time of writing on 2026-11-26, Spring Shell 4.0.4 has been released. The development team announced that the 4.x line has moved to maintenance mode and is expected to continue receiving bug fixes, security updates, and dependency upgrades through December 2027. For new projects, verify your Spring Boot, Spring Framework, JDK versions, and current support policies before locking dependencies.

The key when reading code across multiple generations of Spring Shell is identifying the exact API layer: the `Cli` annotation family belongs to 1.x; the `Shell` annotation family is the legacy model retained in 2.x and 3.x; the new **@Command** appeared in 3.1.x and continues in 4.x with new packages and contracts. This distinction determines how commands are declared, discovered, registered, and executed.

## References

- [Spring Shell 1.1.0 Reference Documentation](https://docs.spring.io/spring-shell/docs/1.1.x/reference/pdf/spring-shell-reference.pdf) — **CommandMarker**, **@CliCommand**, **@CliOption**, and availability indicators.
- [Spring Shell 2.1.0 is now available](https://spring.io/blog/2022/07/25/spring-shell-2-1-0-is-now-available/) — introduction of **CommandRegistration**, dynamic registration, theming, and UI components.
- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — distinguishing the legacy annotation model, new annotation model, and programmatic model.
- [Spring Shell 3.3 Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html) — how **@ShellComponent** and **@ShellMethod** create commands.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — breaking changes, new packages, command grouping, registration, runners, and native images.
- [Spring Shell 4 Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) — annotation-based registration, programmatic registration, and **CommandRegistry**.
- [Spring Shell 4 Execution](https://docs.spring.io/spring-shell/reference/execution.html) — **ShellRunner** and interactive/non-interactive modes.
- [Spring Shell 4.0.4 available now](https://spring.io/blog/2026/11/19/spring-shell-4-0-4-available-now/) — release version and maintenance timeline for the 4.x line.
