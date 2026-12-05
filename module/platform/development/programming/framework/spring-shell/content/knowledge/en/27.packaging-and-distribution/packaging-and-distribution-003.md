# Distinguishing JVM Arguments from Application or Command Arguments

When running a Spring Shell executable JAR, a single command line can contain several types of arguments: options for the Java launcher, JVM system properties, Spring Boot configuration, and Spring Shell command arguments. These look quite similar syntactically, but they are read at different times and by different components.

If you place `-Xmx` after the JAR name, the JVM does not treat it as heap configuration. If you place `--spring.profiles.active=staging` on the command line, Spring Boot may use it as an `Environment` property. If you pass `--project-id=orders`, Spring Shell may interpret it as an option for the command being executed. To package and operate a CLI properly, you need to know exactly which layer each argument belongs to.

## 1. Three Layers of Arguments in an Invocation Command

A JAR invocation command typically has the form:

```bash
java [JVM_OPTIONS] -jar app.jar [APPLICATION_ARGS]
```

Components:

| Component | Example | Processed By |
| --- | --- | --- |
| Java launcher options | `-Xms256m`, `-Xmx1g`, `--add-opens` | Java launcher and JVM |
| JVM system properties | `-Duser.timezone=UTC` | JVM; read by the application via `System.getProperty` or Spring `Environment` |
| Application arguments | `--spring.profiles.active=staging`, `deploy` | `main(String[])`, Spring Boot, and Spring Shell |
| Command arguments/options | `deploy --project-id=orders --dry-run` | Spring Shell command parser and command method |

The critical boundary lies at `-jar app.jar`. JVM options must precede `-jar`; tokens after the JAR name are passed to the application's `main(String[])`. This rule is enforced by the Java launcher. <Link url="https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html" title="The java Command — Java 17"/>.

## 2. Reading a Command from Left to Right

Consider an example using an environment variable to select a profile:

```bash
SPRING_PROFILES_ACTIVE=staging java -Xms256m -Xmx1g -Duser.timezone=UTC -jar spring-shell-app.jar deploy --project-id=orders --dry-run
```

Breakdown:

1. `java`: launches the Java launcher.
2. `-Xms256m`: initial JVM heap size.
3. `-Xmx1g`: maximum heap limit.
4. `-Duser.timezone=UTC`: sets a JVM system property.
5. `-jar spring-shell-app.jar`: runs the application packaged inside the JAR.
6. `SPRING_PROFILES_ACTIVE=staging`: environment variable bound by Spring Boot as a property.
7. `deploy`: command name executed by Spring Shell in non-interactive mode.
8. `--project-id=orders --dry-run`: options processed by the command parser.

All arguments after the JAR belong to `String[] args` received by `main`. Both Spring Boot and Spring Shell can inspect this same argument array for their own purposes. Therefore, do not assume a token after the JAR is only visible to a single framework.

## 3. Arguments for the Java Launcher and JVM

JVM options control how the Java process starts and operates. Common options include:

| Option | Effect | Example |
| --- | --- | --- |
| `-Xms` | Initial heap size | `-Xms256m` |
| `-Xmx` | Maximum heap size | `-Xmx1g` |
| `-Dname=value` | Sets a system property | `-Duser.timezone=UTC` |
| `-ea` | Enables Java assertions | `-ea` |
| `--add-opens` | Opens packages for reflection under the module system | `--add-opens=java.base/java.lang=ALL-UNNAMED` |
| `-XX:...` | Advanced HotSpot JVM options | `-XX:+UseG1GC` |

These options go before `-jar`:

```bash
java -Xmx1g -Duser.timezone=UTC -jar app.jar
```

If placed after the JAR name:

```bash
java -jar app.jar -Xmx1g -Duser.timezone=UTC
```

then `-Xmx1g` and `-Duser.timezone=UTC` become application arguments. The JVM has already started and does not go back to apply them. If Spring Shell has no matching command or option, these tokens can cause the command to fail with invalid syntax.

## 4. System Property -D vs. Spring Boot Property --

Both of the following can set a Spring property:

```bash
java -Dspring.profiles.active=staging -jar app.jar
```

```bash
java -jar app.jar --spring.profiles.active=staging
```

However, the property sources differ:

- `-Dspring.profiles.active=staging` creates a Java system property before the application runs.
- `--spring.profiles.active=staging` is an application argument. By default, Spring Boot converts option arguments starting with `--` into properties in `Environment`.

Spring Boot command-line properties have higher precedence than system properties and configuration files. Thus, if the same key is set in multiple sources, the command-line value can override values from files or `-D`. <Link url="https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html" title="Externalized Configuration — Spring Boot 3.4"/>.

Do not confuse `-D` with `--`. One is Java launcher syntax; the other is the application property convention recognized by Spring Boot.

When running non-interactive commands, note that application arguments after the JAR are also inputs to Spring Shell. If you put `--spring.profiles.active=staging` in the same token list as the command, that token acts both as a Boot property and can enter command-line construction. To keep invocations predictable, prefer selecting profiles via environment variables or `-D` system properties before the JAR; only use Boot command-line properties after the JAR once you have verified the runner and how the application separates arguments.

## 5. Spring Boot's ApplicationArguments

Spring Boot provides the `ApplicationArguments` bean to read arguments passed into `SpringApplication.run(...)`. This interface distinguishes:

| API | Value |
| --- | --- |
| `getSourceArgs()` | Original raw argument array |
| `getOptionNames()` | Names of options formatted as `--key` or `--key=value` |
| `containsOption(name)` | Checks whether an option is present |
| `getOptionValues(name)` | Retrieves the list of values for an option |
| `getNonOptionArgs()` | Arguments not formatted as options |

Example:

```java
import org.springframework.boot.ApplicationArguments;
import org.springframework.stereotype.Component;

@Component
public class StartupArgumentInspector {

    public StartupArgumentInspector(ApplicationArguments arguments) {
        System.out.println("Raw: "
                + String.join(" ", arguments.getSourceArgs()));
        System.out.println("Profile option: "
                + arguments.getOptionValues("spring.profiles.active"));
        System.out.println("Non-option args: "
                + arguments.getNonOptionArgs());
    }
}
```

With the command:

```bash
java -jar app.jar --spring.profiles.active=staging deploy
```

Spring Boot can read `spring.profiles.active` from option arguments and `deploy` from non-option arguments. `ApplicationArguments` is useful when an application needs to inspect startup arguments or write an `ApplicationRunner`/`CommandLineRunner`. It does not replace Spring Shell's command parser. <Link url="https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/ApplicationArguments.html" title="ApplicationArguments API — Spring Boot 3.4"/>.

## 6. Spring Shell Command Arguments

Spring Shell has two main modes of operation:

- **Non-interactive:** receives a command and its options from application arguments, executes the command, and exits.
- **Interactive:** opens a shell for users to enter multiple commands in a session.

In Spring Shell 3.4, `ShellApplicationRunner` receives Spring Boot's `ApplicationArguments` and selects the appropriate `ShellRunner`. `NonInteractiveShellRunner` converts application arguments into a command line for execution. Starting in the 3.3 line, only `NonInteractiveShellRunner` is enabled by default; interactive and script runners can be enabled via their corresponding properties. <Link url="https://docs.spring.io/spring-shell/reference/3.4/execution.html" title="Execution — Spring Shell 3.4.3"/> · <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/NonInteractiveShellRunner.html" title="NonInteractiveShellRunner API — Spring Shell 3.4"/>.

Example command:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class DeploymentCommands {

    @ShellMethod(key = "deploy", value = "Deploy a project")
    public String deploy(
            @ShellOption(value = "--project-id") String projectId,
            @ShellOption(value = "--dry-run", defaultValue = "false") boolean dryRun) {

        if (dryRun) {
            return "Dry run deployment for project " + projectId;
        }
        return "Deployment request submitted for project " + projectId;
    }
}
```

Invoking the command:

```bash
java -jar app.jar deploy --project-id=orders --dry-run
```

`deploy` is the command name. `--project-id` and `--dry-run` are command options. They appear after the JAR because the command is part of the application arguments.

## 7. A Single --... Token Can Be Parsed by Multiple Layers

By default, Spring Boot treats option application arguments starting with `--` as command-line properties. Spring Shell also uses the `--` prefix for command options. Consequently, a token after the JAR can both appear in `ApplicationArguments`/`Environment` and be forwarded by Spring Shell to the command parser.

Example:

```bash
java -jar app.jar deploy --project-id=orders
```

Boot can create the property `project-id=orders`; Spring Shell can use that token to bind the `projectId` parameter of the `deploy` command. This does not mean the two frameworks share one parser or one contract.

To avoid conflicts:

- Reserve the `spring.*`, `logging.*`, and configuration key namespaces for Spring Boot.
- Use distinct business option names, such as `--project-id`, `--dry-run`, and `--output-file`.
- Avoid naming command options identically to configuration properties that the application reads from `Environment`.
- Inspect `ApplicationArguments` and test actual commands whenever renaming options.
- If you do not want Spring Boot to add command-line properties to `Environment`, you can call `SpringApplication.setAddCommandLineProperties(false)`; however, evaluate the impact on the entire startup configuration before disabling it.

## 8. Do Not Confuse Application Properties with Command Options

Suppose an application has the property:

```yaml
deployment:
  default-project: orders
```

And a command has the option:

```text
deploy --project-id=payments
```

The two values serve different purposes:

- `deployment.default-project` is application configuration, bound into a bean or read via `Environment`.
- `--project-id=payments` is user input supplied for a specific command invocation.

A command may treat the option as an override for the current run, or fall back to the default configuration when the option is omitted. Express that rule clearly in code:

```java
@ShellMethod(key = "deploy")
public String deploy(
        @ShellOption(value = "--project-id", defaultValue = ShellOption.NULL)
        String projectId) {

    String effectiveProjectId =
            projectId != null ? projectId : targetProperties.defaultProject();
    return deploymentService.deploy(effectiveProjectId);
}
```

The example above illustrates a command choosing its default configuration when an option is absent. Check the `@ShellOption` API of your Spring Shell version if you want to use a sentinel like `ShellOption.NULL`; you can replace it with an explicit default or a wrapper class to represent an omitted value.

## 9. Passing Arguments in Maven spring-boot:run

During development, `mvn spring-boot:run` runs the application through the Maven plugin. The plugin separates JVM arguments from application arguments:

| Plugin Property | Used For |
| --- | --- |
| `jvmArguments` | JVM options, such as `-Xmx512m`, `-D...` |
| `arguments` | Array of arguments passed to the application |
| `commandlineArguments` | Application arguments string; when present, takes precedence over `arguments` |
| `profiles` | Shortcut for selecting Spring profiles |
| `environmentVariables` | Environment variables for the forked process |

Example configuration in `pom.xml`:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <configuration>
        <jvmArguments>
            -Xmx512m -Duser.timezone=UTC
        </jvmArguments>
        <arguments>
            <argument>deploy</argument>
            <argument>--project-id=orders</argument>
            <argument>--dry-run</argument>
        </arguments>
    </configuration>
</plugin>
```

Or pass user properties at runtime:

```bash
mvn spring-boot:run -Dspring-boot.run.jvmArguments="-Xmx512m -Duser.timezone=UTC" -Dspring-boot.run.arguments="deploy --project-id=orders --dry-run"
```

The `-Dspring-boot.run...` flags in the command above are Maven user properties used to configure the plugin. They do not mean the application receives a system property with the same name. The plugin launches the application in a forked process and provides separate parameters for JVM arguments and application arguments. <Link url="https://docs.spring.io/spring-boot/3.4/maven-plugin/run.html" title="Running your Application with Maven — Spring Boot 3.4"/>.

## 10. Passing Arguments in Gradle bootRun

The Gradle Spring Boot plugin also distinguishes application arguments from JVM arguments.

You can configure the task:

```groovy
tasks.named("bootRun") {
    jvmArgs = ["-Xmx512m", "-Duser.timezone=UTC"]
    args = ["deploy", "--project-id=orders", "--dry-run"]
}
```

Then run:

```bash
./gradlew bootRun
```

Or pass only application arguments on the command line:

```bash
./gradlew bootRun --args="deploy --project-id=orders --dry-run"
```

`--args` is an option of the Gradle `bootRun` task, not a JVM option. To pass JVM options, configure `jvmArgs` on the task or use Gradle's appropriate run configuration. Do not put `-Xmx` inside `--args`, because it would then be passed to the application's `main(String[])`.

## 11. Using Environment Variables for JVM Options

When deploying on servers or containers, you may need to supply JVM options without modifying the launch command. Java supports the `JDK_JAVA_OPTIONS` launcher environment variable; its contents are prepended to the Java launcher command line.

Linux/macOS example:

```bash
export JDK_JAVA_OPTIONS="-Xmx1g -Duser.timezone=UTC"
java -jar app.jar deploy --project-id=orders
```

`JAVA_TOOL_OPTIONS` is also recognized by the JVM to add options during VM creation. The two variables differ in scope and processing timing; choose one mechanism according to your organization's operational standards and avoid setting the same flag in multiple places, which makes troubleshooting harder.

Application configuration variables such as `SPRING_PROFILES_ACTIVE`, on the other hand, are environment variables that Spring Boot binds into `Environment`:

```bash
export SPRING_PROFILES_ACTIVE=staging
java -Xmx1g -jar app.jar deploy --project-id=orders
```

Do not use `JDK_JAVA_OPTIONS` to pass command names or business options. Do not use `SPRING_PROFILES_ACTIVE` to change JVM heap size.

## 12. Passing Arguments in Docker

In a Docker image, `ENTRYPOINT` typically fixes the Java launcher and JAR, while `CMD` provides default application arguments:

```dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["deploy", "--project-id=orders", "--dry-run"]
```

When running the container:

```bash
docker run --rm my-cli
```

Docker appends the elements of `CMD` after `ENTRYPOINT`, so they become application arguments. You can override the default command:

```bash
docker run --rm my-cli deploy --project-id=payments
```

If JVM options are needed, place them in `ENTRYPOINT` or use a standardized wrapper script/JVM environment variable. Do not append `-Xmx` to the end of the `docker run` command, as it will become an application argument.

## 13. Quoting and Whitespace in Arguments

A value containing spaces must be passed by the shell as a single argument. Example:

Linux/macOS:

```bash
java -jar app.jar project create --name "Order Service"
```

PowerShell:

```powershell
java -jar app.jar project create --name "Order Service"
```

In Java, the command method will receive a single value `Order Service` if the parser and shell quoting are configured properly. If quotes are omitted, the shell may pass `Order` and `Service` as two separate tokens.

Do not confuse terminal quotes with Spring Shell syntax. The OS shell handles token grouping before Java receives `String[] args`; Spring Shell then applies its own parser. When an intermediate script is involved, verify both how the script quotes arguments and how the command parser interprets tokens.

## 14. File Arguments and Java Argument Files

The Java launcher supports argument files via `@filename`. The file holds launcher options and helps avoid overly long command lines:

```text
# jvm.args
-Xmx1g
-Duser.timezone=UTC
-ea
```

Run:

```bash
java @jvm.args -jar app.jar deploy --project-id=orders
```

This argument file is read by the Java launcher before running the application. It is meant for JVM options. If you need to store application arguments or Spring Shell commands, use a dedicated application script file or Spring Shell's script runner mechanism; do not place them into a JVM argument file expecting Java to turn them into command arguments.

## 15. Spring Shell Script Runner and Command Line

Spring Shell 3.4 includes `NonInteractiveShellRunner`, `InteractiveShellRunner`, and `ScriptShellRunner`. The 3.4.3 documentation notes that starting from 3.3.x, only the non-interactive runner is enabled by default; the interactive and script runners must be enabled via configuration:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    script:
      enabled: true
```

`NonInteractiveShellRunner` provides `setCommandsFromArgs(...)` to convert application arguments into one or more command lines. The API accepts a raw `String[]` and produces a list of commands, such as `history --file myHistory.txt`. This is a Spring Shell mechanism, distinct from Spring Boot adding `--key=value` to `Environment`.

`ScriptShellRunner` looks for application arguments starting with `@` and treats the remainder as the path to a script file to execute. For example, when the script runner is enabled:

```bash
java -jar app.jar @deploy.commands
```

This is a Spring Shell convention after the JAR. It differs from the Java launcher argument file `@jvm.args` placed before `-jar`; token position determines which component reads the file. <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/ScriptShellRunner.html" title="ScriptShellRunner API — Spring Shell 3.4.3"/>.

When distributing a CLI, decide clearly:

- Run one command and exit: non-interactive.
- Open a prompt for users to run multiple commands: interactive.
- Run a sequence of commands from a file: script runner.

Do not enable all runners simultaneously without understanding their ordering and selection conditions. Check `spring.shell.interactive.enabled`, `spring.shell.noninteractive.enabled`, and `spring.shell.script.enabled` according to the configuration of the version in use.

## 16. Inspecting the Actual Arguments Received by the Application

When a command behaves unexpectedly, determine at which layer the argument was processed. You can temporarily log safely from `ApplicationArguments`:

```java
import org.springframework.boot.ApplicationArguments;
import org.springframework.stereotype.Component;

@Component
public class ArgumentDiagnostics {

    public ArgumentDiagnostics(ApplicationArguments arguments) {
        System.out.println("Source argument count: "
                + arguments.getSourceArgs().length);
        System.out.println("Option names: "
                + arguments.getOptionNames());
        System.out.println("Non-option arguments: "
                + arguments.getNonOptionArgs());
    }
}
```

Never log tokens, passwords, or secrets if commands accept them via options. When JVM-level diagnostics are needed, use `jcmd <pid> VM.command_line` or an appropriate monitoring tool; restrict access because command lines may contain sensitive data.

Once you confirm the arguments reach the application, next check command registration, option names, data types, and OS shell quoting rules.

## 17. Quick Comparison Table

| Need | How to Pass | Placement |
| --- | --- | --- |
| Increase maximum heap | `-Xmx1g` | Before `-jar` |
| Set a Java system property | `-Duser.timezone=UTC` | Before `-jar` |
| Open a Java module package | `--add-opens=...` | Before `-jar` |
| Select a Spring profile | `SPRING_PROFILES_ACTIVE=staging` or `-Dspring.profiles.active=staging` | Environment or before `-jar` |
| Select config for a single run | `SPRING_CONFIG_LOCATION=...` or `-Dspring.config.location=...` | Environment or before `-jar` |
| Invoke a command | `deploy` | After JAR |
| Pass a command option | `--project-id=orders` | After command name |
| Pass a string with spaces | `"Order Service"` | After JAR, quoted per shell |
| Pass JVM args with Maven | `spring-boot.run.jvmArguments` | Maven plugin property |
| Pass app args with Maven | `spring-boot.run.arguments` | Maven plugin property |
| Pass app args with Gradle | `bootRun --args="..."` | Gradle task option |
| Run a Spring Shell 3.4 script file | `@deploy.commands` | After JAR, when script runner is enabled |
| Use a Java launcher argument file | `@jvm.args` | Before `-jar` |

## 18. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Heap does not increase despite passing `-Xmx` | `-Xmx` placed after the JAR name | Move `-Xmx` before `-jar` |
| `-Dfoo=bar` does not appear in System properties | `-D` placed after the JAR name | Place `-D` before `-jar` or use the appropriate Spring Boot property |
| Spring profile is not activated | Mistakenly used `-D` after JAR or misspelled property name | Use `-Dspring.profiles.active=...` before JAR or `--spring.profiles.active=...` after JAR |
| Command not found | Application arguments were not converted into a command by the runner | Check the runner and command syntax |
| Command option treated as Boot configuration | Option name collides with an application property | Namespace commands clearly and inspect `Environment` |
| Works via Maven but not when running JAR | Arguments set in plugin config were not mapped to JAR invocation | Compare `jvmArguments` vs. `arguments` and placement after `-jar` |
| Gradle does not apply heap option | Placed `-Xmx` inside `--args` | Configure `jvmArgs` on `bootRun` |
| Value with spaces gets split | Improper quoting in shell or wrapper script | Quote the value as a single token |
| Script runner does not execute | `spring.shell.script.enabled` is not enabled | Check the Spring Shell 3.4 runner configuration |

## 19. Comprehensive Practice Exercise

Package a CLI with a `deploy` command and verify each layer of arguments:

1. Create a Spring Boot executable JAR containing Spring Shell 3.4.3.
2. Create a `deploy` command accepting `--project-id`, `--dry-run`, and a value that may contain spaces.
3. Run the JAR with `-Xmx512m` and `-Duser.timezone=UTC` before `-jar`.
4. Select a profile using the `SPRING_PROFILES_ACTIVE=staging` environment variable or `-Dspring.profiles.active=staging` before the JAR name.
5. Invoke the command `deploy --project-id=orders --dry-run`.
6. Inject `ApplicationArguments` and observe `getSourceArgs`, `getOptionNames`, and `getNonOptionArgs`.
7. Try placing `-Xmx` after the JAR and explain why the JVM does not apply it.
8. Run the same command via `mvn spring-boot:run`, separating `jvmArguments` and `arguments`.
9. Run via `./gradlew bootRun --args=...`, configuring JVM args separately.
10. Create a Docker image with a Java `ENTRYPOINT` and a default `CMD` command; test overriding the command during `docker run`.
11. Write a process test to verify that the command receives the expected options and returns the expected exit code.
12. Enable the script runner, execute a command file with `@deploy.commands`, and contrast it with the Java launcher argument file `@jvm.args`.

## 20. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Java launcher | Correctly identifies the `-jar` boundary and JVM option placement |
| JVM properties | Distinguishes `-D` from application properties |
| Spring Boot | Understands `ApplicationArguments` and the command-line property source |
| Spring Shell | Understands non-interactive, interactive, and script runners |
| Command parsing | Passes command names, arguments, and options accurately |
| Build tools | Distinguishes Maven `jvmArguments`/`arguments` and Gradle `jvmArgs`/`--args` |
| Containers | Understands `ENTRYPOINT`, `CMD`, and application arguments |
| Quoting | Properly passes values containing spaces |
| Diagnostics | Can inspect raw args, option names, and non-option args |
| Distribution | Produces clear, repeatable, and maintainable launch commands |

## References

- [Java 17 — The java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Spring Boot 3.4 — Externalized Configuration](https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html)
- [Spring Boot 3.4 — Application Arguments](https://docs.spring.io/spring-boot/3.4/reference/features/spring-application.html)
- [Spring Boot 3.4 — Running with Maven](https://docs.spring.io/spring-boot/3.4/maven-plugin/run.html)
- [Spring Boot 3.4 — Running with Gradle](https://docs.spring.io/spring-boot/3.4/gradle-plugin/running.html)
- [Spring Shell 3.4.3 — Execution](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Spring Shell 3.4.3 — NonInteractiveShellRunner API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/NonInteractiveShellRunner.html)
