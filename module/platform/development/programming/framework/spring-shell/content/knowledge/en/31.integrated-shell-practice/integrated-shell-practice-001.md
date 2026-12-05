# Building a Greeting CLI with Clear Options, Arguments, and Help

A small CLI is a good way to verify the entire path of a command: the user types a command name, the parser splits arguments and options, Spring Shell passes values into the method, the command validates the data, and then returns the result to the terminal. This practice exercise builds a greeting application with Spring Shell 4.x. Users can enter a name, choose a language, enable uppercase, and view help directly inside the shell.

The application has only one business command, greet. Although small, this command demonstrates the essential parts needed in an easy-to-use CLI: a memorable command name, a positional argument with a default value, options with long and short names, input validation, a short description, and a help section with examples.

## Practice Objectives

After this lesson, you can:

- Create a Spring Boot application with the Spring Shell starter.
- Register commands using @Component and @Command.
- Declare positional arguments using @Argument.
- Declare long and short options using @Option.
- Set a description, command group, and help text for a command.
- Understand how default values are applied when the user omits input.
- Parse command inputs containing spaces and quotes.
- Validate the name and language before generating a greeting.
- Use the built-in help command to view the command list and detailed instructions.
- Test commands using ShellTestClient.
- Run the application in the terminal and test valid and invalid scenarios.

## 1. Expected Result

The application provides the command:

~~~text
greet [name] [--language <vi|en>] [--uppercase]
~~~

Where:

| Component | Meaning | Default value |
|---|---|---|
| name | Name of the person to greet, positional argument | bạn |
| --language, -l | Language of the greeting | vi |
| --uppercase, -u | Convert the entire greeting to uppercase | false |

Examples:

~~~text
shell:> greet
Xin chào, bạn!

shell:> greet An
Xin chào, An!

shell:> greet "Nguyễn An" --language en
Hello, Nguyễn An!

shell:> greet Linh -l vi -u
XIN CHÀO, LINH!
~~~

The command also has built-in help:

~~~text
shell:> help
~~~

The help command lists the registered commands and their short descriptions. To view only the greeting command:

~~~text
shell:> help greet
~~~

The detailed help section displays the syntax, arguments, options, and descriptions declared in the annotations.

## 2. Create the Project and Add Dependencies

Create a Spring Boot application with a Java version compatible with the chosen Spring Shell version. Add the Spring Shell starter to Maven:

~~~xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter</artifactId>
    <version>4.0.3</version>
</dependency>
~~~

If the project already manages the Spring Shell version via dependency management or the corresponding BOM, omit the version tag in the dependency and let the version manager provide a consistent value. Do not mix Spring Shell modules from different versions.

The starter provides Spring Boot integration and standard commands, including help. If you use lower-level modules instead of the starter, ensure that the standard command components expected by the application are present.

Minimal source structure:

~~~text
src/
  main/
    java/
      com/example/greeting/
        GreetingApplication.java
        GreetingCommands.java
  test/
    java/
      com/example/greeting/
        GreetingCommandsTests.java
~~~

## 3. Create the Spring Boot Bootstrap Class

Create GreetingApplication.java:

~~~java
package com.example.greeting;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class GreetingApplication {

    public static void main(String[] args) {
        SpringApplication.run(GreetingApplication.class, args);
    }
}
~~~

@SpringBootApplication enables auto-configuration and component scanning from the package containing the bootstrap class downward. Because GreetingCommands is in the same package, Spring will detect the command bean when the application starts.

For a Spring Boot application, you do not need to manually add @EnableCommand to a component-scanned command class. If building a Spring application without Spring Boot, register command targets using @EnableCommand on a configuration class.

## 4. Write the Greeting Command

Create GreetingCommands.java:

~~~java
package com.example.greeting;

import java.util.Locale;

import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(
            name = "greet",
            description = "Greet a person in the selected language.",
            group = "Greeting",
            help = "Display a greeting for a name. Examples: greet; "
                    + "greet An; greet \"Nguyễn An\" --language en; "
                    + "greet Linh -l vi -u")
    public String greet(
            @Argument(
                    index = 0,
                    description = "Name of the person to greet",
                    defaultValue = "bạn")
            String name,
            @Option(
                    shortName = 'l',
                    longName = "language",
                    description = "Greeting language: vi or en",
                    defaultValue = "vi")
            String language,
            @Option(
                    shortName = 'u',
                    longName = "uppercase",
                    description = "Convert the greeting to uppercase",
                    defaultValue = "false")
            boolean uppercase) {

        String normalizedName = name.strip();
        if (normalizedName.isBlank()) {
            throw new IllegalArgumentException(
                    "Name of the person to greet must not be blank.");
        }

        String message = switch (language.toLowerCase(Locale.ROOT)) {
            case "vi" -> "Xin chào, " + normalizedName + "!";
            case "en" -> "Hello, " + normalizedName + "!";
            default -> throw new IllegalArgumentException(
                    "Unsupported language: " + language
                            + ". Please choose vi or en.");
        };

        return uppercase ? message.toUpperCase(Locale.ROOT) : message;
    }
}
~~~

This is the entire business command of the practice exercise. The method returns a String; Spring Shell writes the return value to the shell output. Therefore, the command does not need to call System.out.println() itself.

### 4.1. Why Use @Component?

The @Component annotation registers GreetingCommands as a Spring bean. Spring Shell scans for methods annotated with @Command in eligible beans and creates the corresponding commands.

If the class is not managed by Spring, methods with @Command will not automatically appear in the shell. When a command does not show up in help, check package scanning and verify whether the class is registered as a bean.

### 4.2. Naming and Describing the Command

Annotation section:

~~~java
@Command(
        name = "greet",
        description = "Greet a person in the selected language.",
        group = "Greeting",
        help = "Display a greeting for a name. Examples: ...")
~~~

Each attribute has a specific purpose:

| Attribute | Purpose |
|---|---|
| name | The name users type to invoke the command |
| description | Short description shown in the help list |
| group | Group used to organize commands in the help documentation |
| help | Longer instructions, which can include usage examples |

group is a grouping label in help; it does not automatically add a prefix to the command syntax. Users still invoke greet, not greeting greet.

Command names should be short, stable, and use words that operators can easily remember. The description should clearly state what the command does. The help section can further explain how to combine options and provide copyable examples.

### 4.3. Declaring a Positional Argument with @Argument

The first argument:

~~~java
@Argument(
        index = 0,
        description = "Name of the person to greet",
        defaultValue = "bạn")
String name
~~~

@Argument is used for values identified by their position on the command line. index starts at 0:

- index = 0 is the first positional argument.
- index = 1 is the second positional argument.
- Subsequent arguments increment sequentially.

name has a defaultValue of bạn. Therefore, when the user only types greet, Spring Shell passes the default value into the name parameter.

When the user types greet An, the value An is used instead of the default.

Positional arguments fit a single natural value that appears frequently and is easy to understand from its position. If a command has multiple values that are easy to confuse, prefer clearly named options.

### 4.4. Declaring Options with @Option

The language option:

~~~java
@Option(
        shortName = 'l',
        longName = "language",
        description = "Greeting language: vi or en",
        defaultValue = "vi")
String language
~~~

The option has two ways to be invoked:

- Long form: --language vi
- Short form: -l vi

Named options help readers understand the meaning of a value even when a command has many parameters. shortName is a single character; longName is a readable long name.

The uppercase option:

~~~java
@Option(
        shortName = 'u',
        longName = "uppercase",
        description = "Convert the greeting to uppercase",
        defaultValue = "false")
boolean uppercase
~~~

This is a boolean option. It defaults to false so the greeting keeps its normal letter case. Users can enable the flag with:

~~~text
greet An --uppercase
greet An -u
~~~

An explicit boolean value can also be passed:

~~~text
greet An --uppercase=true
greet An --uppercase false
~~~

In Spring Shell 4.x syntax, a boolean option can be used as a flag without a value to set it to true. Other options require a value matching their data type.

## 5. Distinguishing Arguments and Options

Positional arguments and options both supply data to a command method, but users express them differently:

| Characteristic | Positional Argument | Option |
|---|---|---|
| Annotation | @Argument | @Option |
| Identification | Position in command | Option name |
| Example syntax | greet An | greet --language en |
| Default value | Can be declared | Can be declared |
| Short form | None | Optional, e.g. -l |
| Best suited for | Primary, simple value | Additional configuration or customizable values |

With the greet command:

~~~text
greet "Nguyễn An" --language en --uppercase
~~~

Nguyễn An is a positional argument. en is the value of the language option. uppercase is a boolean flag.

Spring Shell supports options and arguments in long/short syntax. Options and arguments can appear in different orders on the command line. However, to keep commands readable, maintain a consistent presentation in documentation and examples.

## 6. How the Parser Handles Values with Spaces

The parser splits input into tokens by whitespace. If a value contains spaces, enclose the entire value in single or double quotes.

Valid examples:

~~~text
greet "Nguyễn An"
greet 'Nguyễn An'
greet --language en "Nguyễn An"
~~~

In these examples, the command receives name as a single string Nguyễn An.

If quotes are omitted:

~~~text
greet Nguyễn An
~~~

the parser may interpret Nguyễn and An as two separate arguments. Because the command currently declares only one name argument, that input no longer matches the contract.

You can use double quotes when the value contains a single quote and vice versa:

~~~text
greet "An's team"
greet 'An said "Hello"'
~~~

If you need to include the same quote character used as the delimiter inside the value, escape the quote with a backslash according to the parser rules. Do not rely mechanically on Bash or PowerShell quoting rules to infer how Spring Shell's internal parser handles strings; the two parsing layers can differ when commands are invoked from an external terminal.

## 7. Validating Input Data

An easy-to-use CLI must report clear errors when users pass invalid data. In this example there are two rules:

1. The name of the person to greet must not be empty or whitespace-only.
2. language only accepts vi or en.

Checking the name:

~~~java
String normalizedName = name.strip();
if (normalizedName.isBlank()) {
    throw new IllegalArgumentException(
            "Name of the person to greet must not be blank.");
}
~~~

strip() removes leading and trailing whitespace from the string. isBlank() detects empty strings or strings containing only whitespace.

Checking the language:

~~~java
String message = switch (language.toLowerCase(Locale.ROOT)) {
    case "vi" -> "Xin chào, " + normalizedName + "!";
    case "en" -> "Hello, " + normalizedName + "!";
    default -> throw new IllegalArgumentException(
            "Unsupported language: " + language
                    + ". Please choose vi or en.");
};
~~~

Locale.ROOT normalizes the language code independently of the host machine's default locale. If a user types EN or En, the command still accepts and processes it as en.

Validation runs before building the result. When input is invalid, the command throws IllegalArgumentException so Spring Shell handles the execution error and displays the message. Do not continue returning a response as if the operation succeeded.

In real-world commands, validation can be declared with Bean Validation annotations on parameters if the application already has the appropriate validation dependency. This exercise uses direct checks to make business rules explicit and avoid requiring extra dependencies.

## 8. Clear Help Directly in the Shell

Spring Shell's help is generated from command and parameter metadata. Declare descriptions at both the command level and the individual parameter level.

### 8.1. Command List

Type:

~~~text
help
~~~

Spring Shell displays the list of registered commands along with their short descriptions. Users can recognize what greet does without having to read the source code.

### 8.2. Detailed Help

Type:

~~~text
help greet
~~~

The detailed help pulls information from:

- @Command.description: short description.
- @Command.help: explanation and examples.
- @Argument.description: meaning of the name argument.
- @Option.description: meaning of language and uppercase.
- defaultValue: value used when input is omitted.

Formatting and section ordering may vary across versions or terminal themes. What matters is that the description content and syntax are clear and consistent with actual behavior.

### 8.3. Writing User-Oriented Help

A good help section should answer:

- What does the command do?
- Which arguments can or must be passed?
- Which options are available?
- What are the default values?
- Which values are accepted?
- Are there examples for common invocations?

The help example for greet clearly states the two supported languages and provides invocations including names with spaces. Users can copy the example and substitute their own name.

For annotation-declared commands like in this exercise, use the built-in help command to view instructions. Do not assume every command method automatically supports a --help or -h option; how those help flags are handled depends on the command type and registration mechanism.

## 9. Running the Application

From the project directory, run with Maven:

~~~bash
./mvnw spring-boot:run
~~~

On Windows:

~~~powershell
.\mvnw.cmd spring-boot:run
~~~

Once the shell starts, try the commands:

~~~text
greet
greet An
greet "Nguyễn An"
greet "Nguyễn An" --language en
greet Linh -l vi -u
help
help greet
~~~

If you want to run the packaged artifact:

~~~bash
./mvnw package
java -jar target/greeting-cli-0.0.1-SNAPSHOT.jar
~~~

The actual JAR filename depends on the artifactId and version in pom.xml. Replace the example path with the file built by your project.

## 10. Testing Error Cases

Try an unsupported language:

~~~text
greet An --language fr
~~~

The command should report that fr is not in the supported set of values and suggest vi or en.

Try a whitespace-only name:

~~~text
greet "   "
~~~

The command should report that the name must not be blank.

Try passing an option without a value:

~~~text
greet An --language
~~~

The parser will report a syntax error or missing option value before the command runs. This is an error at the syntax boundary, distinct from validation errors detected by the command method itself.

Distinguish the two error groups:

| Group | Example | Where Handled |
|---|---|---|
| Syntax error | Missing --language value, unknown option | Command parser and framework |
| Business error | language=fr, whitespace-only name | Validation logic inside the command |

Error messages should help users understand which part to fix. Avoid letting internal errors such as NullPointerException become the normal response for invalid input.

## 11. Testing Commands with ShellTestClient

Spring Shell provides test utilities to send commands as if a user typed them into the shell and inspect the output.

To use @ShellTest, add the Spring Shell test modules with the same version as the starter:

~~~xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-test</artifactId>
    <version>4.0.3</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-test-autoconfigure</artifactId>
    <version>4.0.3</version>
    <scope>test</scope>
</dependency>
~~~

At the same time, the project needs appropriate Spring/JUnit testing dependencies, typically provided via spring-boot-starter-test.

Create GreetingCommandsTests.java:

~~~java
package com.example.greeting;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;

@ShellTest
@ContextConfiguration(classes = GreetingApplication.class)
class GreetingCommandsTests {

    @Autowired
    ShellTestClient client;

    @Test
    void usesDefaultNameAndLanguage() throws Exception {
        ShellScreen screen = client.sendCommand("greet");

        ShellAssertions.assertThat(screen)
                .containsText("Xin chào, bạn!");
    }

    @Test
    void acceptsNameAndLanguageOption() throws Exception {
        ShellScreen screen = client.sendCommand(
                "greet \"Nguyễn An\" --language en");

        ShellAssertions.assertThat(screen)
                .containsText("Hello, Nguyễn An!");
    }

    @Test
    void acceptsShortBooleanOption() throws Exception {
        ShellScreen screen = client.sendCommand("greet Linh -l vi -u");

        ShellAssertions.assertThat(screen)
                .containsText("XIN CHÀO, LINH!");
    }

    @Test
    void exposesDetailedHelp() throws Exception {
        ShellScreen screen = client.sendCommand("help greet");

        ShellAssertions.assertThat(screen)
                .containsText("greet")
                .containsText("--language")
                .containsText("--uppercase");
    }
}
~~~

@ShellTest sets up a test context for Spring Shell. @ContextConfiguration specifies the application containing the commands. ShellTestClient sends a command string and returns a ShellScreen to assert its contents.

These tests verify four key contracts:

- Omitting name and language uses the defaults.
- An argument containing spaces can be passed together with a long option.
- Short options and boolean flags can be used.
- Detailed help displays the command along with its options.

If you want to test validation errors, you can send invalid input and verify that the shell displays the corresponding diagnostic. Avoid coupling tests to exact full-message wording or stack traces if they are not part of the public contract.

## 12. Reading Test Results and Fixing Common Issues

### Command does not appear in help

Check:

- Whether the command class has @Component or is registered as a bean.
- Whether the command's package is within the component scan scope.
- Whether the method has the @Command annotation.
- Whether the application is running the right Spring context.

### Command name differs from expected

Check the name attribute in @Command. If name is omitted, Spring Shell may use the method name as the command name. For CLIs with a public contract, declaring name explicitly prevents unintended changes when renaming a Java method.

### The name argument does not capture the full name

Enclose the entire value containing spaces in single or double quotes:

~~~text
greet "Nguyễn An"
~~~

### Option is not recognized

Check longName and shortName in @Option. Long names are invoked with two hyphens; short names use one hyphen and a single character.

### Boolean option is always false

Check the default value and how the flag is invoked. In this example, use --uppercase or -u to enable it. If passing an explicit value, use true or false.

### Help is missing explanations

Check description and help on @Command, and description on each @Argument/@Option. Short descriptions and long help serve different roles; do not leave everything blank and expect help to infer business meaning automatically.

### Test cannot find ShellTestClient

Check that both spring-shell-test and spring-shell-test-autoconfigure are in test scope with the same version as the Spring Shell starter. Check package imports for org.springframework.shell.test and org.springframework.shell.test.autoconfigure.

## 13. Extending the Practice Exercise

Once the basic command works, try the following changes:

**Exercise A — Add a New Language**

Add language ja with a Japanese greeting. Update validation, option description, and help to reflect the new set of values. Write a test for the ja value.

**Exercise B — Add a Title Option**

Add a --title option to prepend an honorific before the greeted person's name. For example:

~~~text
greet An --title "chị"
~~~

The result could be:

~~~text
Xin chào, chị An!
~~~

Clearly decide whether title has a default value and update the help section.

**Exercise C — Add an Inverse Option**

Add --lowercase to convert the output to lowercase. Define the behavior when the user passes both --uppercase and --lowercase. You can reject the conflicting combination with validation or define a clear precedence rule.

**Exercise D — Greet Multiple People**

Create a greet-many command that accepts multiple name arguments using @Arguments. Use String.join to build a greeting for multiple people. Read the @Arguments API documentation to understand how remaining command-line tokens are collected and how the arity attribute works.

**Exercise E — Make Help Friendlier**

Rewrite the help text to include examples for:

- Default greeting.
- English greeting.
- Name containing spaces.
- Uppercase mode.

Then verify help greet in tests.

## 14. Principles for Designing Easy-to-Use Commands

A good command should:

- Have a short, meaningful, and stable name.
- Use arguments for primary positional data and options for additional configuration.
- Set defaultValue intentionally and document defaults in help.
- Provide memorable short options while avoiding duplicates within the same command.
- Clearly state valid values in description.
- Report validation errors in language close to the user.
- Not force users to guess parameter order when named options can be used.
- Provide copyable examples.
- Be tested for both successful behavior and invalid input.

Do not add options just because the framework supports them. Every new option increases the number of combinations users must understand and the development team must maintain.

## 15. Completion Checklist

- [ ] The project has compatible Spring Boot and spring-shell-starter versions.
- [ ] The bootstrap class has @SpringBootApplication.
- [ ] The command class is registered as a Spring bean.
- [ ] The command has a clear name greet.
- [ ] The command has description, group, and help.
- [ ] The greeted person's name is a positional argument with a description and default.
- [ ] language is an option with a long name, short name, description, and default.
- [ ] uppercase is a boolean option with default false.
- [ ] Blank names are rejected.
- [ ] Only vi and en are accepted.
- [ ] Names with spaces are passed in quotes.
- [ ] help lists the command.
- [ ] help greet displays usage instructions and parameters.
- [ ] Tests verify defaults, long options, short options, and help.
- [ ] The application runs via Maven or a packaged JAR.

## 16. Self-Check

**Question 1.** Which annotation marks a method as a Spring Shell 4.x command?

**Suggested answer:** @Command. The method must belong to a Spring bean discovered in the application context.

**Question 2.** What is the difference between @Argument and @Option?

**Suggested answer:** @Argument receives a value by position; @Option receives a value by long name or short name.

**Question 3.** What number does the index of @Argument start from?

**Suggested answer:** It starts from 0.

**Question 4.** In the example, why does greet not require passing a name?

**Suggested answer:** The name argument has defaultValue set to bạn, so Spring Shell supplies the default value when the user omits the argument.

**Question 5.** How do you enable the boolean option uppercase?

**Suggested answer:** Type --uppercase or -u. You can also pass --uppercase=true explicitly.

**Question 6.** Which command is used to view detailed help for greet?

**Suggested answer:** help greet.

**Question 7.** Why must Nguyễn An be placed in quotes?

**Suggested answer:** The parser splits input by whitespace. Quotes make the entire phrase containing spaces a single argument.

**Question 8.** Which Spring Shell test client is used to send commands in tests?

**Suggested answer:** ShellTestClient; sendCommand() accepts a command string and returns a ShellScreen to inspect with ShellAssertions.

## Conclusion

This practice exercise built a complete greeting CLI using Spring Shell 4.x. The greet command accepts a name via @Argument, accepts language and uppercase mode via @Option, validates data before generating output, and returns a String for the shell to display.

Help is generated from the command description, parameter descriptions, and examples in the help attribute. Users can run help to view the command list and help greet to read specific invocation details. Finally, ShellTestClient verifies the default execution path, long options, short options, and help output. This provides a foundation for expanding the CLI to multiple commands while keeping syntax consistent and self-discoverable.

## References

- [Spring Shell 4.0.3 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.0.3 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.0.3 — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Spring Shell 4.0.3 — Option Help](https://docs.spring.io/spring-shell/reference/commands/help.html)
- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Shell 4.0.3 — Command annotation API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell 4.0.3 — Argument annotation API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html)
- [Spring Shell 4.0.3 — Option annotation API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
