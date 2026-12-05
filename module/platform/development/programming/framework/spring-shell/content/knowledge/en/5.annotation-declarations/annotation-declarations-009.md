# Role of @EnableCommand When Using Spring Shell 4.x Without Boot

Spring Shell 4.x can run inside a plain Spring Framework application without Spring Boot. In that setup, the application must explicitly activate command discovery and registration. The `@EnableCommand` annotation fulfills that role: it imports Spring Shell's registrar and specifies which classes containing `@Command` methods should participate in the shell.

This lesson belongs to the **Annotation Declarations** chapter of Spring Shell. It focuses on why `@EnableCommand` is needed without Boot, how to declare candidate command classes, how to initialize the `ApplicationContext`, and how to run `ShellRunner`.

After this lesson, you will be able to:

- Explain why `@Command` alone is not enough to register commands in a non-Boot Spring Shell 4.x application.
- Describe the roles of `@EnableCommand` and `EnableCommandRegistrar`.
- Declare one or more command classes in `@EnableCommand`.
- Initialize a Spring context using `AnnotationConfigApplicationContext` and run the shell via `ShellRunner`.
- Distinguish how command discovery is activated in plain Spring Framework vs. Spring Boot applications.

## Context: Declaring a Command Is Not Registering a Command

In Spring Shell 4.x's annotation model, `@Command` marks a method as a command candidate. For example:

```java
@Component
class GreetingCommands {

    @Command(name = "hello")
    public String hello() {
        return "Hello!";
    }
}
```

The `hello()` method describes a command named `hello`. However, `@Command` only supplies metadata for Spring Shell to recognize the method. The application still needs a registration mechanism so commands enter the registry and become usable by the parser, help system, and shell runner.

In a Spring Boot application, Spring Shell's auto-configuration handles command discovery. When an application uses only Spring Framework, there is no Boot auto-configuration to perform that step. You must enable it explicitly using `@EnableCommand` on a configuration class or context bootstrap class.

This is a key distinction when designing non-Boot Spring Shell 4.x applications: **`@Command` describes commands; `@EnableCommand` activates registration for the classes containing those commands.**

## What Does `@EnableCommand` Do?

`@EnableCommand` resides in the package:

```java
org.springframework.shell.core.command.annotation.EnableCommand
```

In Spring Shell 4.x, this annotation has the following key characteristics:

| Characteristic | Meaning |
| --- | --- |
| `@Target(TYPE)` | Placed on type declarations, usually a configuration class or application class. |
| `@Retention(RUNTIME)` | Metadata stays available at runtime for Spring to read and process. |
| `@Import(EnableCommandRegistrar.class)` | Imports the registrar into Spring's configuration processing. |
| `@Component` | Allows the annotation to participate in Spring's component configuration model. |
| `value` of type `Class<?>[]` | Lists candidate classes containing commands to register. |

When Spring processes a class annotated with `@EnableCommand`, `EnableCommandRegistrar` registers the required bean definitions for the specified command classes. The registrar is an `ImportBeanDefinitionRegistrar`, extending `@Import` to register bean definitions while Spring builds the application context.

Responsibilities can be broken into three parts:

- `@Command` marks which methods are commands and supplies names, descriptions, groups, and other metadata.
- `@EnableCommand` specifies which command classes should enter the registration mechanism.
- `EnableCommandRegistrar` bridges the annotation metadata to bean definition registration so Spring Shell creates commands at runtime.

`value` accepts an array of classes. Example:

```java
@EnableCommand({GreetingCommands.class, ReportCommands.class})
class ShellConfiguration {
}
```

The declaration above specifies two candidate command classes. If an application has multiple command groups, list each class here so the registration scope remains explicit.

## Command Activation Flow in a Non-Boot Application

Without Spring Boot, initialization typically proceeds as follows:

```mermaid
flowchart TD
    A[Application creates AnnotationConfigApplicationContext] --> B[Spring reads class with @EnableCommand]
    B --> C[Imports EnableCommandRegistrar]
    C --> D[Registers specified command classes]
    D --> E[Spring builds commands from @Command methods]
    E --> F[CommandRegistry holds commands]
    F --> G[Retrieve ShellRunner from ApplicationContext]
    G --> H[ShellRunner.run args]
    H --> I[Parser and executor handle commands]
```

`@EnableCommand` is processed while the application context is created. Therefore, by the time `context.getBean(ShellRunner.class)` is called, the necessary Spring Shell components are already configured and the runner can access the command registry.

## Complete Example: Hello World Application

The following example uses plain Spring Framework, without `SpringApplication`, `@SpringBootApplication`, or Boot auto-configuration.

```java
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.shell.core.ShellRunner;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.EnableCommand;
import org.springframework.shell.core.command.annotation.Option;

@EnableCommand(SpringShellApplication.class)
public class SpringShellApplication {

    public static void main(String[] args) throws Exception {
        try (var context = new AnnotationConfigApplicationContext(
                SpringShellApplication.class)) {
            ShellRunner runner = context.getBean(ShellRunner.class);
            runner.run(args);
        }
    }

    @Command(
            name = "hello",
            description = "Send a greeting",
            group = "Greetings")
    public void sayHello(
            @Option(
                    shortName = 'n',
                    longName = "name",
                    description = "Name of the greeting recipient",
                    defaultValue = "World") String name) {
        System.out.println("Hello " + name + "!");
    }
}
```

Key components:

1. `@EnableCommand(SpringShellApplication.class)` specifies the application class itself as the class containing commands to register.
2. `@Command` marks `sayHello()` as a command named `hello`.
3. `@Option` declares the `--name` option, `-n` short alias, and default value `World`.
4. `AnnotationConfigApplicationContext` builds the Spring container from the configuration class passed to its constructor.
5. `context.getBean(ShellRunner.class)` retrieves the runner provided by Spring Shell's configuration.
6. `runner.run(args)` starts the shell or executes a command based on startup arguments.

Running the application with no command arguments opens the interactive shell via the default runner. At the prompt, you can type:

```text
help
hello
Hello World!
hello --name Lan
Hello Lan!
exit
```

When passing a command at startup, the runner can execute in non-interactive mode depending on the arguments supplied:

```bash
java -cp "<classpath>" com.example.SpringShellApplication hello --name Lan
```

`<classpath>` in the example represents the classpath prepared by your build tool or runtime environment. Packaging and classpath construction belong to the project's build setup; `@EnableCommand`'s role remains activating command registration inside the Spring context.

## Registering Multiple Command Classes

When commands are split by functional domain, organize each group into a dedicated Spring bean class. A configuration class lists the groups to activate:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.annotation.EnableCommand;

@Configuration
@EnableCommand({UserCommands.class, ReportCommands.class})
class ShellConfiguration {
}
```

A single command class can contain multiple methods:

```java
import org.springframework.stereotype.Component;
import org.springframework.shell.core.command.annotation.Command;

@Component
class UserCommands {

    @Command(name = "user list", description = "List users")
    public String list() {
        return "User list";
    }

    @Command(name = "user count", description = "Count users")
    public int count() {
        return 3;
    }
}
```

In this example, `UserCommands` and `ReportCommands` are the command classes selected for the shell. These classes must be Spring-managed so command methods can use dependency injection and application services. You can use component scanning or another bean registration mechanism suited to your context structure. Avoid excluding command packages from component scanning when relying on component scanning to instantiate those beans.

If a command class needs a service, inject it via constructor injection like any standard Spring bean:

```java
@Component
class ReportCommands {

    private final ReportService reportService;

    ReportCommands(ReportService reportService) {
        this.reportService = reportService;
    }

    @Command(name = "report summary")
    public String summary() {
        return reportService.createSummary();
    }
}
```

This keeps command methods acting as adapters between the CLI and services. Command registration does not alter how Spring manages application dependencies.

## How `@EnableCommand` Differs from Spring Boot

Both application styles use the same `@Command` declaration model, but they differ in how registration is activated:

| Aspect | Plain Spring Framework | Spring Boot |
| --- | --- | --- |
| Creating the application context | `AnnotationConfigApplicationContext` or suitable Spring context | `SpringApplication.run(...)` |
| Command discovery | Explicitly enabled via `@EnableCommand` | Handled by Spring Shell auto-configuration |
| Registering command classes | List candidate classes in `@EnableCommand` | Driven by Boot/Spring Shell discovery configuration |
| Running the shell | Retrieve `ShellRunner` and call `run(args)` in startup code | Runner is integrated into the application startup lifecycle via auto-configuration |

In Spring Shell 4.x, when using Spring Boot, you do not need to add `@EnableCommand` just to enable command discovery. In non-Boot applications, you must enable this mechanism so commands get registered. Do not copy Boot auto-configuration expectations into a plain Spring Framework application and assume the corresponding beans will appear automatically.

## Default Runner and Choosing JLine

Spring Shell 4.x provides `ShellRunner` as the interface for running the shell. When using the `@EnableCommand` model, the default interactive runner is `SystemShellRunner`, backed by the JDK's `java.io.Console`. This allows running a basic shell without adding JLine.

If the application needs advanced terminal features such as command history, rich tab completion, and JLine-powered terminal rendering, add the `spring-shell-jline` module and configure the appropriate JLine runner. This is an input-UI choice; it does not change `@EnableCommand`'s role in registering commands.

Distinguish the two responsibilities:

- `@EnableCommand` activates registration of command methods.
- `ShellRunner` determines how input is read and dispatches command execution.

If the context has commands but no `ShellRunner`, check your runner configuration and shell dependencies. If the runner starts but sees no commands, check `@EnableCommand` and the candidate class list.

## Dependencies and Versions Without Boot

Spring Shell 4.x builds on Spring Framework 7. The `spring-shell-core` module no longer depends on Spring Boot; thus, core components can be used directly in plain Spring Framework applications.

In principle, the project needs:

- The `spring-shell-core` module at Spring Shell 4.x.
- Spring Context and compatible Spring Framework modules to create the application context.
- `spring-shell-jline` if you want to use a JLine-based runner.

You do not need a Spring Boot starter just to use `@EnableCommand`. If the application uses other Spring libraries, align them with the Spring Framework 7 version set chosen by your project. When upgrading Spring Shell versions, cross-check the BOM or release notes to maintain compatibility between Spring Shell and Spring Framework.

## Common Errors When `@EnableCommand` Is Missing or Misconfigured

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Command does not appear in `help` | `@EnableCommand` is missing in a plain Spring Framework application. | Check the configuration class passed into `AnnotationConfigApplicationContext`. |
| Command method has `@Command` but is never invoked | Containing class is absent from candidate list or not managed by Spring. | Check `@EnableCommand`'s `value` and the bean definition of the command class. |
| `ShellRunner` cannot be retrieved from context | Shell configuration is not enabled or wrong core dependency. | Check annotation imports, `spring-shell-core` version, and context startup errors. |
| Annotation not found at compile time | Imported old API package by mistake. | Use Spring Shell 4.x's `org.springframework.shell.core.command.annotation` package. |
| Examples with `@ShellComponent` or `@ShellMethod` fail to compile | Using legacy annotations removed in Spring Shell 4.x. | Migrate to `@Command`, `@Option`, `@Argument`, and the new annotations. |
| Command is undiscovered despite annotations enabled | Command class excluded from component scan or bean not registered. | Check `@Component`, `@ComponentScan`, `excludeFilters`, and candidate classes. |
| Shell lacks expected JLine features | Application is using only the default Console-based runner. | Add `spring-shell-jline` and configure the JLine runner. |

## Configuration Verification Steps

When a command is missing or the shell fails to start, inspect in order:

1. Confirm Spring Shell 4.x and Spring Framework 7 dependencies resolve compatibly.
2. Confirm the context bootstrap class has `@EnableCommand`.
3. Confirm classes containing `@Command` methods are listed in `@EnableCommand`.
4. Confirm command classes exist as beans in the application context.
5. Create `AnnotationConfigApplicationContext` and verify the context starts cleanly.
6. Retrieve `ShellRunner` from the context and execute `runner.run(args)`.
7. Run `help` to confirm the commands appear in the registry.

If the first steps succeed yet commands still do not appear, check startup logs and annotation package imports. In Spring Shell 4.x, use the `org.springframework.shell.core.command.annotation` package to avoid mixing APIs from older versions.

## Key Takeaways

In a Spring Shell 4.x application without Spring Boot, `@EnableCommand` is the activation point for command discovery and registration. This annotation imports `EnableCommandRegistrar` and specifies candidate classes containing `@Command` methods. After the application context initializes, `ShellRunner` uses the registered commands to accept input and dispatch execution.

Spring Boot auto-configures this discovery step when appropriate auto-configuration is present. With plain Spring Framework, developers explicitly declare `@EnableCommand`, initialize the context, and invoke `ShellRunner`. Understanding the boundary between declaring commands, registering commands, and running the shell keeps configuration clean and easy to troubleshoot.

## References

- [Spring Shell 4.0.4 — Getting Started](https://docs.spring.io/spring-shell/reference/getting-started.html): plain Spring Framework example with `@EnableCommand`, `AnnotationConfigApplicationContext`, and `ShellRunner`.
- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html): registering commands via annotations and the role of `@EnableCommand`.
- [Spring Shell 4.0.3 API — EnableCommand](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/EnableCommand.html): target, retention, registrar, and `value` attribute.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): differences between Spring Shell 3.x and 4.x, auto-registration in Boot, and `@EnableCommand` requirement without Boot.
