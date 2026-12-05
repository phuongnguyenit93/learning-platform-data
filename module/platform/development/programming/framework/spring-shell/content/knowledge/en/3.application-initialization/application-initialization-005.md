# Writing and Running Your First Greeting Command

## 1. Objectives

In this lesson, we create a small Spring Shell application with a `hello` command. When the user invokes the command, the application returns a greeting and can accept a name via the `--name` option.

After completing this lesson, you will know how to:

- Create a Spring Boot project with Spring Shell.
- Declare a command in a Spring-managed bean using the `@Command` annotation.
- Accept options with `@Option` and set a default value.
- Launch the shell, invoke a command, view help, and exit the interactive session.
- Run a command in non-interactive mode when calling it from a script.

The examples use the Spring Shell 4.x annotation API. This version uses `@Command`, `@Option`, and `@Argument`; the older `@ShellComponent`, `@ShellMethod`, and `@ShellOption` annotations belong to the previous model and are no longer used in 4.x.

## 2. Creating a Spring Shell Project

The fastest approach is to create a Spring Boot project from [Spring Initializr](https://start.spring.io/), choose Java, Maven or Gradle, select a compatible Spring Boot version, and add the **Spring Shell** dependency. Initializr generates the build configuration and entry-point class for the application.

If you already have an existing project, you can add the Spring Shell starter in Maven:

~~~xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter</artifactId>
    <version>4.0.3</version>
</dependency>
~~~

`spring-shell-starter` provides the core Spring Shell modules and pulls in `spring-boot-starter`. If your project uses Spring Shell's dependency management or BOM, declare the version in the BOM and omit `<version>` on the dependency so modules are managed consistently.

This example uses Spring Shell 4.0.3 to demonstrate the API. When creating a new project, check the compatibility matrix for your chosen Spring Shell and Spring Boot versions; do not arbitrarily mix different major versions.

A simple package structure could look like this:

~~~text
src/main/java
└── com/example/greetings
    ├── GreetingApplication.java
    └── GreetingCommands.java
~~~

Place the command class in the same package as or a subpackage of the `@SpringBootApplication` class so component scanning can find the bean.

## 3. Creating the Application Entry Point

Create the `GreetingApplication` class:

~~~java
package com.example.greetings;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class GreetingApplication {

    public static void main(String[] args) {
        SpringApplication.run(GreetingApplication.class, args);
    }
}
~~~

`@SpringBootApplication` enables auto-configuration and component scanning for the current package and its subpackages. `SpringApplication.run(...)` creates the Spring application context, initializes beans, and activates the shell runner configured by the starter.

In a Spring Boot application with Spring Shell 4.x, commands are discovered automatically. You do not need to add `@EnableCommand` for this example. That annotation is used when configuring a Spring application manually without Spring Boot.

## 4. Writing the `hello` Command

Create the `GreetingCommands` class in the same package:

~~~java
package com.example.greetings;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(
            name = "hello",
            description = "Send a greeting to a person",
            group = "Greetings",
            help = "Display a greeting. You can pass a name with --name or -n.")
    public String sayHello(
            @Option(
                    shortName = 'n',
                    longName = "name",
                    description = "Name of the person to greet",
                    defaultValue = "World") String name) {
        return "Hello " + name + "!";
    }
}
~~~

The `sayHello` method is registered as a command by Spring Shell thanks to the `@Command` annotation. Main attributes:

| Declaration | Meaning |
|---|---|
| `@Component` | Registers the `GreetingCommands` class as a Spring bean so Spring Shell can discover command methods. |
| `name = "hello"` | The name the user types in the shell. |
| `description` | Short description shown in the help listing. |
| `group = "Greetings"` | Command group in the help section. |
| `help` | More detailed guidance for the command. |
| `@Option` | Declares a named value the user can pass in. |
| `shortName = 'n'` | Short alias of the option, invoked with `-n`. |
| `longName = "name"` | Full name of the option, invoked with `--name`. |
| `defaultValue = "World"` | Value used when the caller omits the option. |

The method returns a `String`. Spring Shell sends the returned value to the shell output. For simple commands, this lets you focus on the output content without managing a writer manually. When finer control over output is needed, you can accept `CommandContext` and use `outputWriter()`.

## 5. Starting and Invoking the Command in the Interactive Shell

Run the application from the project directory using the Maven Wrapper on Windows:

~~~powershell
.\mvnw.cmd spring-boot:run
~~~

On macOS or Linux:

~~~bash
./mvnw spring-boot:run
~~~

Once the application finishes starting up, Spring Shell opens an interactive session and displays a command prompt. Depending on the terminal, the prompt may show the application name or look like `shell:>`.

Try the following commands:

~~~text
shell:>help
~~~

The `help` command displays a list of available commands. Within it, the `Greetings` group will contain the `hello` command with the short description you declared.

Invoke the command without passing a name:

~~~text
shell:>hello
Hello World!
~~~

The output uses the default value `World` because the `--name` option was not provided.

Pass a name using the full option:

~~~text
shell:>hello --name=Lan
Hello Lan!
~~~

Or use the short name:

~~~text
shell:>hello -n=Minh
Hello Minh!
~~~

You can also request help specifically for the command:

~~~text
shell:>help hello
~~~

The help output shows the description, syntax, and options supported by the command. This is why it is good practice to provide clear `description` and `help` text right when declaring a command.

When you want to end the interactive session, enter `exit` or `quit` if these built-in commands are enabled in the application's default configuration.

## 6. Running a Command Once from a Script

An interactive shell is suitable when users want to enter multiple commands consecutively. For scripts or pipelines, you usually need to invoke a single command, receive the output, and exit the process. Spring Shell 4.x runs in interactive mode by default; you can switch to non-interactive mode with configuration:

~~~properties
spring.shell.interactive.enabled=false
~~~

Place that property in `src/main/resources/application.properties`, then package the application:

~~~powershell
.\mvnw.cmd clean package
~~~

Run the command by passing its name and options after the JAR filename:

~~~powershell
java -jar target/greetings-0.0.1-SNAPSHOT.jar hello --name=Lan
~~~

The application executes the `hello` command, prints the greeting, and exits. The actual JAR filename depends on your project's `artifactId` and `version`; replace `greetings-0.0.1-SNAPSHOT.jar` with the filename generated in the `target` directory.

If you want to return to an interactive shell session, re-enable the property:

~~~properties
spring.shell.interactive.enabled=true
~~~

Choose only the execution mode that matches how the application is used. An interactive session serves users working directly; non-interactive mode suits commands invoked from scripts, CI, or another process.

## 7. Tracing the Command Execution Flow

When the user enters `hello --name=Lan`, you can visualize the main steps as follows:

~~~mermaid
flowchart TD
    A[User enters hello --name=Lan] --> B[Shell reads the command line]
    B --> C[Parse command name and options]
    C --> D[Look up command hello]
    D --> E[Pass value Lan into parameter name]
    E --> F[Execute sayHello]
    F --> G[Return Hello Lan!]
    G --> H[Shell displays output]
~~~

Spring Shell handles reading the command line, finding the command, and mapping options to method parameters. Your application code only needs to focus on producing the greeting. When the option is omitted, the declared default value is passed into the `name` parameter.

## 8. Common Errors

**Command does not appear in `help`:** check whether the command class is annotated with `@Component` or an appropriate Spring stereotype; check whether the class lies within the component scanning scope of `@SpringBootApplication`. If the command package lies outside the entry-point class's package tree, adjust the package or scanning configuration accordingly.

**Annotation not found:** confirm the dependency is Spring Shell 4.x and import from the `org.springframework.shell.core.command.annotation` package. Do not import `org.springframework.shell.standard.ShellMethod` or `ShellComponent` from the older model.

**Option name mismatch:** the value in `longName` is invoked with two hyphens, such as `--name`; the value in `shortName` is invoked with a single hyphen, such as `-n`.

**No output even though the command ran:** for methods returning `String`, verify the method returns the expected content. If the command uses `CommandContext`, write via `commandContext.outputWriter()` and flush the writer when necessary.

**Application stays in the terminal waiting for input:** this is normal behavior when interactive mode is enabled. If the command needs to run once from a script, configure `spring.shell.interactive.enabled=false` and pass the command via startup arguments.

**Test task hangs:** when testing a Spring Shell application by initializing the full Spring Boot context, the interactive runner may wait for terminal input. For non-interactive tests, configure `spring.shell.interactive.enabled=false` and pass the command under test via test arguments; for testing individual commands, prefer Spring Shell's testing utilities.

## 9. Hands-On Exercises

1. Change the default value of `name` from `World` to your own name. Invoke `hello` without passing any options and observe the result.
2. Modify `description` and `help`, then run `help` and `help hello` to check the help content.
3. Add a `goodbye` command that returns a farewell message and place it in the `Greetings` group.
4. Run `hello --name=Lan` in interactive mode, then switch to non-interactive mode and invoke the same command from the terminal.
5. Try removing `@Component` from the command class to observe the command disappearing from the help list; restore the annotation when finished.

## Conclusion

Your first Spring Shell 4.x command can be created by placing `@Command` on a method inside a Spring bean. `@Option` maps user-supplied values to Java parameters, while the method's return value is displayed in the shell. When running with Spring Boot, the starter initializes the shell and discovers commands automatically. Starting from this `hello` example, you have the foundation to add arguments, validation, help, completion, and business operations in subsequent lessons.

## References

- [Spring Shell 4.x – Getting Started](https://docs.spring.io/spring-shell/reference/getting-started.html)
- [Spring Shell 4.x – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.x – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.x – Building and Starters](https://docs.spring.io/spring-shell/reference/building.html)
- [Spring Shell – v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
