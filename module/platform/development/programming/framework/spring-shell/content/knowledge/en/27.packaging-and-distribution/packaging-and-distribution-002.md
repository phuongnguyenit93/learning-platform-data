# Running with java -jar and Passing Arguments Containing Spaces

After packaging Spring Shell into an executable JAR, users can invoke commands directly from Bash, PowerShell, Windows Command Prompt, or an automation script. When a parameter contains spaces, it must be passed as a single argument through every layer: the terminal shell, the Java launcher, and Spring Shell's command parser.

For example, the customer name `Nguyễn Văn An` must arrive at the command method as a single value. If spaces split it into multiple arguments, the command may receive incorrect data or report excess arguments.

## 1. Creating an Executable JAR

Spring Shell is typically packaged with Spring Boot. The executable JAR contains the application and required dependencies; the manifest specifies the entry point for `java -jar` to launch.

With Maven, `spring-boot-maven-plugin` is needed to execute the `repackage` goal. If the project uses `spring-boot-starter-parent`, this execution is already preconfigured when the plugin is declared:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

If not using the Spring Boot parent, declare an execution with the `repackage` goal and set the plugin version to match the project's Spring Boot version. With Gradle, the Spring Boot plugin provides the `bootJar` task. A plain JAR without the appropriate manifest/loader may fail to run with `java -jar`.

With Maven Wrapper:

~~~bash
./mvnw clean package
~~~

With Gradle Wrapper:

~~~bash
./gradlew clean bootJar
~~~

After building, the JAR is typically located in `target/` for Maven or `build/libs/` for Gradle. The file name depends on `artifactId`, `version`, and the project configuration.

For example:

~~~text
target/admin-cli-1.0.0.jar
~~~

Check the Java runtime before running:

~~~text
java -version
~~~

The runtime must meet the minimum Java version required by the built Spring Boot/Spring Shell application.

## 2. Structure of the java -jar Command

General syntax of the Java launcher:

~~~text
java [JVM_OPTIONS] -jar JAR_FILE [APPLICATION_ARGUMENTS...]
~~~

Each part has a distinct role:

| Part | Role | Example |
|---|---|---|
| `java` | Starts the JVM | `java` |
| `JVM_OPTIONS` | Configures the JVM before the application runs | `-Xmx512m`, `-Dfile.encoding=UTF-8` |
| `-jar` | Instructs Java to run the application from a JAR | `-jar` |
| `JAR_FILE` | Path to the executable JAR | `target/admin-cli.jar` |
| `APPLICATION_ARGUMENTS` | Arguments forwarded to the application | `greet --name "Nguyễn Văn An"` |

Example:

~~~bash
java -Xmx512m -Dfile.encoding=UTF-8 -jar target/admin-cli-1.0.0.jar help
~~~

JVM options must precede `-jar`. Tokens after the JAR name are passed into the application via `main(String[] args)`.

If the JAR path contains spaces, enclose that path separately in quotes:

~~~bash
java -jar "build/release files/admin-cli-1.0.0.jar" help
~~~

The JAR path and the command's values are separate arguments; each argument may need to be quoted individually.

## 3. Running Spring Shell Commands in Non-Interactive Mode

Spring Shell 3.3.x and later enable only `NonInteractiveShellRunner` by default. Therefore, when passing a command after the JAR name, the application runs the command and then exits instead of opening a REPL.

Example:

~~~bash
java -jar target/admin-cli-1.0.0.jar help
java -jar target/admin-cli-1.0.0.jar version
java -jar target/admin-cli-1.0.0.jar greet --name Lan
~~~

If you want to open an interactive REPL when running without passing a command, enable the interactive runner:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
~~~

This property can be placed in `application.yml` or the deployment environment configuration. Do not confuse `spring.shell.interactive.enabled` with a business option of a command.

## 4. Creating an Example Command with a Space-Containing Value

The following command accepts a `--name` option and returns the exact string received:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class GreetingCommands {

    @ShellMethod(key = "greet", value = "Greet a person")
    public String greet(
            @ShellOption(value = "--name") String name) {
        return "Hello, " + name;
    }
}
~~~

In the REPL, you can enter:

~~~text
shell:>greet --name "Nguyễn Văn An"
Hello, Nguyễn Văn An
~~~

Spring Shell supports both single quotes and double quotes to wrap values containing spaces. The outer quotes are stripped by the parser; the inner content becomes the parameter value.

## 5. Passing a Value with Spaces from the Terminal

When invoking `java -jar`, the terminal shell processes quotes first. Quotes in Bash, PowerShell, or `cmd.exe` are responsible for keeping words together as a single argument when invoking a native program.

General example:

~~~text
java -jar target/admin-cli-1.0.0.jar greet --name "Nguyễn Văn An"
~~~

After the terminal processes the command, Java receives application arguments equivalent to:

~~~text
args[0] = "greet"
args[1] = "--name"
args[2] = "Nguyễn Văn An"
~~~

The third argument is a single string with spaces, not three separate arguments `Nguyễn`, `Văn`, and `An`. `NonInteractiveShellRunner` converts the application arguments into a command for Spring Shell to parse and execute.

In normal usage, wrap the entire value containing spaces in a pair of terminal quotes. Do not wrap the entire command in quotes if you want the terminal to pass the command, option, and value separately.

## 6. Bash and POSIX-Compatible Shells

In Bash, Zsh, or POSIX shells, double quotes preserve spaces within the same argument:

~~~bash
java -jar "target/admin-cli-1.0.0.jar" greet --name "Nguyễn Văn An"
~~~

Single quotes preserve literal content without expanding variables or expressions:

~~~bash
java -jar "target/admin-cli-1.0.0.jar" greet --name 'Nguyễn Văn An'
~~~

If the value contains `$`, backticks, or `!`, single quotes are usually more predictable because Bash does not perform variable expansion or history expansion inside them:

~~~bash
java -jar "target/admin-cli-1.0.0.jar" greet --name 'An $ Minh'
~~~

If you need a single quote inside a single-quoted string, close the string, add an escaped single quote, and reopen the string:

~~~bash
java -jar "target/admin-cli-1.0.0.jar" greet --name 'O'\''Brien'
~~~

The value received by the application is `O'Brien`.

## 7. PowerShell

PowerShell uses single quotes for literal strings and double quotes for expandable strings:

~~~powershell
java -jar "target/admin-cli-1.0.0.jar" greet --name 'Nguyễn Văn An'
~~~

If you want PowerShell variable interpolation:

~~~powershell
$customerName = 'Nguyễn Văn An'
java -jar "target/admin-cli-1.0.0.jar" greet --name "$customerName"
~~~

If the value contains a single quote, double the single quote inside the literal:

~~~powershell
java -jar "target/admin-cli-1.0.0.jar" greet --name 'O''Brien'
~~~

PowerShell 7.3 changed how arguments are passed to native programs compared to Windows PowerShell 5.1. If a script relies on nested quotes, test it on the exact PowerShell version used in deployment. Avoid using `--%` as a general workaround for scripts with variables, as this token stops parsing the rest of the line according to PowerShell rules.

## 8. Windows Command Prompt (cmd.exe)

In `cmd.exe`, use double quotes to preserve paths or values containing spaces:

~~~bat
java -jar "target\admin-cli-1.0.0.jar" greet --name "Nguyễn Văn An"
~~~

With Windows paths:

~~~bat
java -jar "C:\Program Files\Company Tools\admin-cli.jar" import --file "C:\Users\Lan Nguyen\Documents\monthly report.csv"
~~~

Double quotes preserve both the JAR path and the file path as individual arguments. Characters such as `&`, `|`, `<`, and `>` have special meaning in `cmd.exe`; wrap values containing them in double quotes and verify the result in the exact script context being run.

Note that `%NAME%` can still be expanded as an environment variable by `cmd.exe` even inside double quotes. If you need to pass a literal `%` in a batch file, handle it according to batch escaping rules.

## 9. Distinguishing the Two Layers of Quote Parsing

When invoking the application from a terminal, there are two distinct parsers involved:

1. The OS shell parses the command line and builds the argument list for the Java process.
2. Spring Shell parses the command and options after `NonInteractiveShellRunner` converts the application arguments into command input.

Quotes at the first layer let the OS shell keep spaces within a single argument. Quotes following Spring Shell syntax help the parser recognize a command value containing spaces. The default non-interactive runner converts application arguments into a command and preserves arguments containing spaces when constructing the command input.

Example:

~~~bash
java -jar target/admin-cli-1.0.0.jar greet --name "Nguyễn Văn An"
~~~

The terminal keeps `Nguyễn Văn An` as one argument. The runner turns that argument into a quoted value for Spring Shell's parser. The command receives a single string.

If the application registers a custom `NonInteractiveShellRunnerCustomizer` or alters how `commandsFromArgs` constructs commands, re-verify the quoting rules of the custom mapping. The mapping must preserve boundaries between commands, options, and values containing spaces.

## 10. Options with Spaces and Positional Arguments

Spring Shell supports options with separated name and value:

~~~text
greet --name "Nguyễn Văn An"
~~~

And options with assignment syntax:

~~~text
greet --name="Nguyễn Văn An"
~~~

When invoking across multiple operating systems, the separated name-and-value form is generally easier to read and verify:

~~~bash
java -jar target/admin-cli-1.0.0.jar greet --name "Nguyễn Văn An"
~~~

If the command takes a positional argument instead of an option, quote the entire value:

~~~bash
java -jar target/admin-cli-1.0.0.jar greet "Nguyễn Văn An"
~~~

Only use positional invocation when the command is declared with a corresponding positional argument. For commands with multiple parameters, named options help avoid positional confusion.

## 11. Values with Quotes or Special Characters

In Spring Shell command syntax, you can use one quote style to wrap a value containing the other quote style:

~~~text
greet --name 'He said "Hello"'
greet --name "I'm here!"
~~~

If the value needs to contain the same quote character used to wrap it, escape that quote with a backslash per parser rules:

~~~text
greet --name "He said \"Hello\""
greet --name 'I\'m here!'
~~~

When invoked from Bash, PowerShell, or `cmd.exe`, escape characters must also pass through the terminal parser before reaching Java. Therefore, for values with multiple quotes, `$`, backticks, `!`, `&`, or `|`, test the command on the exact target shell and OS. If you need to repeat complex invocations, use `ProcessBuilder` or a tested script rather than manually concatenating command strings.

## 12. Passing Windows Paths with Spaces

A path like:

~~~text
C:\Users\Lan Nguyen\Documents\monthly report.csv
~~~

contains spaces in two places. When passing it to a command, enclose the entire path in a pair of quotes:

~~~powershell
java -jar "C:\Program Files\Company Tools\admin-cli.jar" import --file "C:\Users\Lan Nguyen\Documents\monthly report.csv"
~~~

To avoid confusion between backslashes in paths and parser escape backslashes, you can use forward slashes in Windows paths:

~~~powershell
java -jar "C:/Program Files/Company Tools/admin-cli.jar" import --file "C:/Users/Lan Nguyen/Documents/monthly report.csv"
~~~

Java NIO accepts forward slashes on Windows. Upon receiving the path, the application should convert it to a `Path` using `Path.of(value)` or `Paths.get(value)` and validate file conditions according to business rules.

## 13. Distinguishing JVM Options from Command Options

Option placement determines which program receives it:

~~~bash
java -Dspring.profiles.active=prod -Xmx512m -jar target/admin-cli-1.0.0.jar report export --file "C:/Reports/monthly report.csv"
~~~

- `-Dspring.profiles.active=prod` is a JVM system property and must precede `-jar`.
- `-Xmx512m` is a JVM memory option and must also precede `-jar`.
- `report export --file ...` is the Spring Shell command and option, placed after the JAR name.

If `-Dspring.profiles.active=prod` is placed after the JAR name, it becomes an application argument rather than a JVM option. For Spring Boot configuration, use system properties before `-jar` or environment variables like `SPRING_PROFILES_ACTIVE`; do not assume every `--key=value` after the JAR will be treated as Spring Boot configuration, as Spring Shell may interpret them as command input.

Environment variable example:

~~~bash
SPRING_PROFILES_ACTIVE=prod java -jar target/admin-cli-1.0.0.jar report export --file "C:/Reports/monthly report.csv"
~~~

In PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = 'prod'
java -jar "target/admin-cli-1.0.0.jar" report export --file "C:/Reports/monthly report.csv"
~~~

## 14. Invoking the JAR from a Java Program via ProcessBuilder

If another Java application needs to launch the Spring Shell CLI, use `ProcessBuilder` with each argument as a separate element. Do not concatenate the whole command into a single string and add quotes manually:

~~~java
import java.nio.file.Path;

Process process = new ProcessBuilder(
        "java",
        "-jar",
        Path.of("build", "libs", "admin-cli-1.0.0.jar").toString(),
        "greet",
        "--name",
        "Nguyễn Văn An"
).inheritIO().start();

int exitCode = process.waitFor();
~~~

Each element in the list is a distinct argument. `ProcessBuilder` automatically translates that list into the appropriate OS process invocation, so your code does not need to handle quoting rules for Bash, PowerShell, or `cmd.exe`.

In production applications:

- Check `exitCode` after the process terminates.
- If not using `inheritIO()`, read stdout and stderr to prevent the child process from blocking when buffers fill up.
- Set a timeout if the command may run for a long time.
- Use an absolute JAR path or resolve it from a well-defined installation directory.
- Never concatenate untrusted user input into a shell string and execute it via `cmd /c` or `sh -c`.

## 15. When Should You Use a Script File?

If you need to pass multiple commands, many quoted values, or a long sequence of operations, a Spring Shell script file is easier to verify than a complex `java -jar` one-liner.

Example contents of `deploy.shell`:

~~~text
login --profile production
report export --name "Monthly report" --file "C:/Reports/monthly report.csv"
cache refresh --region "Asia Pacific"
~~~

Spring Shell 3.4 includes `ScriptShellRunner`; its enabled/disabled state is controlled by `spring.shell.script.enabled`. When the script runner is enabled, you can invoke a script file using the `@` prefix:

~~~bash
java --disable-@files -jar target/admin-cli-1.0.0.jar @deploy.shell
~~~

One caveat: the Java launcher also uses the `@file` prefix for its own argument files and may expand that file before invoking the application. The `--disable-@files` option disables this expansion, allowing Spring Shell to receive `@deploy.shell` and pass it to `ScriptShellRunner`.

Inside a script, each line is Spring Shell command input and thus uses Spring Shell parser quoting syntax. Check `spring.shell.script.enabled` in your deployment configuration; do not assume the script runner is enabled by default alongside the non-interactive runner.

## 16. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Command receives `Nguyễn` instead of `Nguyễn Văn An` | OS shell split the value at spaces | Wrap the entire value in shell quotes |
| `java` reports JAR not found | JAR path contains spaces and is unquoted | Wrap the JAR path separately in quotes |
| Application opens REPL instead of running command | Incorrect runner or interactive configuration | Check `spring.shell.interactive.enabled` and `spring.shell.noninteractive.enabled` |
| Command reports excess arguments | Value with spaces was split into multiple tokens | Check terminal argument boundaries and runner mapping |
| Value with `$` is altered in Bash | Double quotes allowed shell variable expansion | Use single quotes if a literal string is needed |
| Value with `$name` is interpolated in PowerShell | Double quotes used | Use single quotes or escape per PowerShell rules |
| `&` or `|` splits the command in `cmd.exe` | Characters have shell control meaning | Quote and test in `cmd.exe`; consider `ProcessBuilder` |
| Windows path is malformed | Backslashes treated as parser escapes or path is unquoted | Use quotes and consider `/` in paths |
| `-D...` has no effect | JVM option placed after the JAR name | Move the JVM option before `-jar` |
| Script `@deploy.shell` does not run | Script runner is disabled or file not found | Enable `spring.shell.script.enabled` and verify the path |
| Different results between dev machine and CI | Different shells, PowerShell versions, or working directories | Test the command in the exact target environment and use explicit paths |

## 17. Pre-Distribution Checklist

Before publishing instructions for running the CLI, verify:

1. The executable JAR is produced by the build and runs with `java -jar`.
2. Documentation states the minimum Java runtime version.
3. JAR paths containing spaces are properly quoted.
4. Commands with positional arguments containing spaces are tested.
5. Commands with options containing spaces are tested.
6. Bash, PowerShell, and `cmd.exe` examples follow each shell's quoting rules.
7. JVM options appear before `-jar`; command options appear after the JAR name.
8. Interactive/non-interactive configuration is clearly documented.
9. The script runner is enabled if documentation instructs users to use script files.
10. Calling scripts or programs check the process exit code.
11. Values containing special characters are tested in the actual target environment.
12. Untrusted input is never concatenated into shell commands for execution.

## 18. Practice Exercise

Create a `report export` command accepting:

- `--name`: report name, which may contain spaces.
- `--file`: destination file path, which may contain spaces.

Example command:

~~~text
report export --name "Monthly report Q4" --file "C:/Reports/Monthly report Q4.csv"
~~~

Steps:

1. Build the executable JAR with Maven or Gradle.
2. Run the command from Bash with report name `Monthly report Q4`.
3. Run it again from PowerShell and `cmd.exe`.
4. Test placing the JAR in a directory whose path contains spaces.
5. Add a system property using `-D` and confirm it is read in the application.
6. Invoke the JAR via `ProcessBuilder`, passing the report name as a separate element.
7. Test a script file with at least two commands and check the script runner configuration.
8. Verify that the command receives the exact string, the file is created at the right location, and the exit code reflects the outcome.

After the exercise, make sure you can explain the difference between quotes used when invoking the Java process and quotes used within Spring Shell command syntax.

## References

- [Spring Shell 3.4.3 – Getting Started](https://docs.spring.io/spring-shell/reference/3.4/getting-started.html)
- [Spring Shell 3.4.3 – Execution and Shell Runners](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Spring Shell 3.4 API – NonInteractiveShellRunner](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/NonInteractiveShellRunner.html)
- [Spring Boot 3.5 – Packaging Executable Archives](https://docs.spring.io/spring-boot/3.5/maven-plugin/packaging.html)
- [Java 17 Launcher – java command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [PowerShell – about_Quoting_Rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules)
- [PowerShell – about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing)
- [Spring Shell 3.4 – Script Runner Configuration](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
