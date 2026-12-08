# Passing Properties with -D and Shell Quoting in Maven

## 1. What Is -D Used For?

In Maven, the command-line option **`-Dname=value`** sets a **user property** for the current Maven run. Any POM, profile, or plugin that reads that property can use the value passed from the terminal.

~~~bash
mvn -Dbuild.environment=dev verify
mvn -Dmaven.compiler.release=17 compile
mvn -DskipTests=true package
~~~

The three commands above do not do the same thing: `build.environment` is a custom-named property that only has an effect if the project uses it; `maven.compiler.release` is a Maven Compiler Plugin property to configure the Java release level; `skipTests` is a Surefire property commonly used to skip running unit tests.

Common forms:

~~~text
mvn -Dname=value phase
mvn -Dname1=value1 -Dname2=value2 phase
mvn -Dflag plugin:goal
~~~

`-Dflag` without `=` is often treated by Maven as an enabled/`true` property, though its exact effect depends on how the plugin reads it. When clarity matters, write `-Dflag=true` or `-Dflag=false`.

**Most important rule:** Maven only sees the arguments after the **shell has parsed them**. If a value contains spaces and is not properly quoted, Maven receives multiple arguments instead of a single property.

Incorrect example:

~~~bash
mvn -Dgreeting=Hello Maven package
~~~

The shell typically passes two arguments `-Dgreeting=Hello` and `Maven`; Maven may report `Unknown lifecycle phase "Maven"`. In Bash/Zsh, the right way is:

~~~bash
mvn '-Dgreeting=Hello Maven' package
~~~

Here a single argument containing `-Dgreeting=Hello Maven` is passed to Maven. The outer quotes only instruct the shell and are normally **not** part of the value Maven receives.

## 2. Three Layers of Processing: Shell, Maven, and Plugin

~~~text
Command typed in terminal
  |
  +--> [1] Shell: splits arguments, expands variables, handles quotes/special chars
                     |
                     v
  +--> [2] Maven CLI: receives "-Dgreeting=Hello Maven"
                     |
                     v
              user property greeting = "Hello Maven"
                     |
                     v
  +--> [3] POM/profile/plugin: reads the property if configured to use it
                     |
                     v
              Corresponding build/test/package result
~~~

This explains three commonly misunderstood phenomena:

- A command is **accepted by the shell**, yet Maven complains about an unknown phase: the shell split arguments incorrectly.
- Maven **receives the right property**, yet the build does not change: the POM/plugin does not use that property, or outputs were not rebuilt.
- Maven uses a property during the build, yet a Java program run afterward does not see it via `System.getProperty`: those are two different property-passing processes.

Maven does not magically turn any arbitrary property name into an active configuration. `mvn -Dcolor=blue package` is only useful if the configuration actually references `color`.

## 3. User Properties in POM and Plugins

A POM can declare default values:

~~~xml
<properties>
    <demo.message>Hello default</demo.message>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

This is an **XML snippet inside `<project>`**, not a complete POM. When Maven needs to evaluate `${demo.message}`, the command:

~~~bash
mvn '-Ddemo.message=Hello Maven' package
~~~

typically allows the CLI user property to override the default value declared in the POM with the same name. However, **a plugin only changes behavior if its parameter or configuration reads that property**; do not generalize that every parameter can be overridden by guessing any name.

Practical examples:

| Command | What Is Requested | Notes |
| --- | --- | --- |
| `mvn -Dmaven.compiler.release=17 compile` | Compile targeting Java release 17. | JDK/plugin must support it; does not install JDK 17. |
| `mvn -Dtest=CalculatorTest test` | Ask Surefire to select tests matching the name. | Requires tests and Surefire configured/running. |
| `mvn -DskipTests=true package` | Skip Surefire unit test execution. | Test code may still be compiled. |
| `mvn -Dmaven.test.skip=true package` | Skip both test compilation and execution for supporting plugins. | Recognized by Compiler Plugin, Surefire, and related plugins. |
| `mvn -DskipITs=true verify` | Ask Failsafe to skip integration tests. | Behavior depends on Failsafe version and configuration. |
| `mvn -Dtarget.env=qa verify` | Set property `target.env` to `qa`. | Only activates a profile if the POM defines matching activation. |
| `mvn -Pqa verify` | Activate the profile with id `qa`. | Different from property `-Dtarget.env=qa`. |

Do not treat `-DskipTests` as proof that all tests (including integration tests) are disabled: newer Failsafe versions may use `skipITs` separately. Check documentation for your project's exact plugin versions.

## 4. Bash and Zsh: Quote the Entire -Dkey=value

In Bash/Zsh on Linux/macOS, there are two common quote styles:

- **Single quotes** `'...'`: preserve literal content; do not expand variables like `$name` or wildcards like `*` inside.
- **Double quotes** `"..."`: group into one argument while still expanding expressions like `$name` or command substitutions.

Example with spaces in the value:

~~~bash
./mvnw '-Dgreeting=Hello Maven' package
./mvnw "-Dgreeting=Hello Maven" package
~~~

Both lines pass a single argument `-Dgreeting=Hello Maven` when there are no special expressions to expand.

Example showing variable expansion difference:

~~~bash
person=Lan
./mvnw "-Dgreeting=Hello $person" package
./mvnw '-Dgreeting=Hello $person' package
~~~

- The double-quoted line passes `Hello Lan` (the shell expands `$person`).
- The single-quoted line passes the literal `Hello $person` (the shell does not expand variables).

For URLs with `&` and `?` or patterns with `*`, quoting prevents the shell from interpreting them as operators or wildcards:

~~~bash
./mvnw '-Dservice.url=https://example.org/search?q=java&lang=vi' package
./mvnw '-Dfile.pattern=*.java' package
~~~

When quotes must appear **inside the value**, distinguish them from the quotes wrapping the argument. For instance, Bash can keep literal double quotes inside single quotes:

~~~bash
./mvnw '-Dlabel=He said "Hello"' package
~~~

This passes a value containing `"` characters. If quotes, JSON, regexes, or shell expansions nest across multiple layers, prefer putting the data in a valid configuration file and passing a simple file path.

Multi-line commands in Bash/Zsh use `\` **at the very end of the line**, with no trailing spaces:

~~~bash
./mvnw \
  '-Dgreeting=Hello Maven' \
  -Dbuild.number=42 \
  clean verify
~~~

In interactive Bash/Zsh, `!` can trigger history expansion; to preserve literals containing `!`, single quotes are usually safer than double quotes.

## 5. PowerShell: Quoting and .cmd Files on Windows

PowerShell shares a rule with Bash: **single quotes** keep literals, **double quotes** expand variables. However, PowerShell uses the **backtick** as its escape character, and on Windows you must account for the `.cmd`/`.bat` script layer.

If the repository includes Maven Wrapper:

~~~powershell
.\mvnw.cmd --version
.\mvnw.cmd '-Dbuild.environment=dev' verify
.\mvnw.cmd '-Dgreeting=Hello Maven' package
~~~

If the machine uses a system Maven installation instead of the Wrapper, `mvn.cmd` can be used on Windows.

PowerShell variable expansion examples:

~~~powershell
$person = 'Lan'
.\mvnw.cmd "-Dgreeting=Hello $person" package
.\mvnw.cmd '-Dgreeting=Hello $person' package
.\mvnw.cmd "-Dgreeting=Hello $env:USERNAME" package
~~~

- Double quotes in the first line expand `$person` to `Lan`.
- Single quotes keep the literal string `$person`.
- `$env:USERNAME` is PowerShell syntax for reading an environment variable.

If the path to the script contains spaces, use the call operator `&`:

~~~powershell
& 'C:\Projects\Java Demo\mvnw.cmd' '-Dgreeting=Hello Maven' package
~~~

**Important difference to remember:** PowerShell 7.3+ changed native argument passing compared to Windows PowerShell 5.1; `mvnw.cmd` may pass through `cmd.exe` and be re-parsed differently from an `.exe`. Therefore, for values containing multiple quotes, `%...%`, `!`, `&`, or `^`, always verify what value Maven actually receives rather than assuming Bash syntax behaves identically in PowerShell just because both have single quotes.

PowerShell has the stop-parsing token `--%` on Windows, but it is **not a Maven option** and has limitations with variables and escaping, so avoid putting it by default in cross-platform commands. For multi-line commands in PowerShell, use a backtick at the end of the line; do not use Bash's `\`. A clear single-line command is usually easier to maintain.

## 6. CMD: Use Double Quotes; Single Quotes Do Not Protect Spaces

Windows Command Prompt (`cmd.exe`) uses **double quotes** `"..."` to group arguments with spaces; single quotes `'...'` generally do not act as quotes.

~~~bat
mvnw.cmd "-Dgreeting=Hello Maven" package
mvnw.cmd "-Doutput.dir=C:\Build Reports" package
~~~

Do not copy `'-Dgreeting=Hello Maven'` verbatim from Bash to CMD; the single quotes may end up inside the value or fail to protect the argument.

CMD interprets several special characters (`&`, `|`, `<`, `>`, `^`, parentheses) and expands variables like `%USERNAME%`:

~~~bat
mvnw.cmd "-Duser.name=%USERNAME%" package
~~~

`%USERNAME%` can be expanded by CMD **even inside double quotes**. When delayed expansion is enabled, `!NAME!` can also be evaluated. Additionally, some escaping rules differ between interactive CMD commands and `.bat` scripts; do not guess how to pass `%` or `!` solely from Bash examples.

Multi-line commands in CMD can use `^` at the end of the line:

~~~bat
mvnw.cmd ^
  "-Dgreeting=Hello Maven" ^
  -Dbuild.number=42 ^
  clean verify
~~~

Comparing the same value across shells:

| Shell | How to Write | Notes |
| --- | --- | --- |
| Bash/Zsh | `./mvnw '-Dgreeting=Hello Maven' package` | Single quotes keep literals; double quotes can expand variables. |
| PowerShell | `.\mvnw.cmd '-Dgreeting=Hello Maven' package` | Single quotes are literal; test complex strings due to `.cmd` wrapper layer on Windows. |
| CMD | `mvnw.cmd "-Dgreeting=Hello Maven" package` | Double quotes group arguments; `%NAME%` can still expand. |

## 7. Java 17 Example: Observing a Maven Property in Build Output

This example demonstrates `-Ddemo.message` flowing from the shell through Maven into an application resource. It uses the Maven Resources Plugin with **filtering** to substitute property values at build time. No libraries outside the Java Standard Library are needed.

Structure:

~~~text
maven-properties-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── org/example/MessageApp.java
        └── resources/
            └── app.properties
~~~

Complete `pom.xml` file:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example</groupId>
    <artifactId>maven-properties-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.message>Hello default</demo.message>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
            </resource>
        </resources>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

File `src/main/resources/app.properties`:

~~~properties
build.message=${demo.message}
~~~

File `src/main/java/org/example/MessageApp.java`:

~~~java
package org.example;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class MessageApp {
    private MessageApp() {
    }

    public static void main(String[] args) throws Exception {
        Properties props = new Properties();
        try (InputStream input = MessageApp.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing app.properties");
            }
            props.load(new InputStreamReader(input, StandardCharsets.UTF_8));
        }

        System.out.println("build.message=" + props.getProperty("build.message"));
        System.out.println("runtime.mode=" + System.getProperty("runtime.mode", "(unset)"));
    }
}
~~~

Run in **Bash/Zsh** from the directory containing `pom.xml`:

~~~bash
mvn -B -ntp '-Ddemo.message=Hello Maven' clean package
java -Druntime.mode=dev -cp target/classes org.example.MessageApp
~~~

**Exact stdout of the `java` command alone**:

~~~text
build.message=Hello Maven
runtime.mode=dev
~~~

Here:

1. Maven receives `demo.message=Hello Maven`.
2. The Resources Plugin resolves `${demo.message}` and generates `target/classes/app.properties` with `build.message=Hello Maven`.
3. `MessageApp` reads the filtered resource and prints the result.
4. `runtime.mode=dev` **is supplied to the JVM by the `java` command**, not by `-Ddemo.message` during the Maven build.

On Windows PowerShell (with Maven installed):

~~~powershell
mvn.cmd '-Ddemo.message=Hello Maven' -B -ntp clean package
java -Druntime.mode=dev -cp target/classes org.example.MessageApp
~~~

On Windows CMD:

~~~bat
mvn.cmd "-Ddemo.message=Hello Maven" -B -ntp clean package
java -Druntime.mode=dev -cp target/classes org.example.MessageApp
~~~

If the project uses Maven Wrapper, replace `mvn` with `./mvnw` in Bash/Zsh and `mvn.cmd` with `.\mvnw.cmd` on Windows.

When building **without passing** the property:

~~~bash
mvn -B -ntp clean package
java -cp target/classes org.example.MessageApp
~~~

Stdout of the Java command:

~~~text
build.message=Hello default
runtime.mode=(unset)
~~~

Note: to observe a change in the resource value, you must **rebuild** after changing `-Ddemo.message`. Rerunning only the `java` command without rebuilding still reads the resource generated by the previous build. This example uses valid Java 17 code with consistent class names and source paths; Maven may need to download plugins on the first build if they are not cached.

## 8. Checking What Property Maven Received with help:evaluate

The Maven Help Plugin supports the `help:evaluate` goal. Bash example:

~~~bash
mvn -q '-Dgreeting=Hello Maven' -Dexpression=greeting -DforceStdout help:evaluate
~~~

PowerShell:

~~~powershell
mvn.cmd -q '-Dgreeting=Hello Maven' -Dexpression=greeting -DforceStdout help:evaluate
~~~

CMD:

~~~bat
mvn.cmd -q "-Dgreeting=Hello Maven" -Dexpression=greeting -DforceStdout help:evaluate
~~~

If the command succeeds and the argument was passed properly, the **evaluated value** is `Hello Maven`. `-q` reduces logging; `-DforceStdout` instructs the Help Plugin to print the value to stdout. Maven itself may emit extra warnings or metadata depending on the environment, so do not match the entire stdout of Maven against a fixed log string.

This is a critical check when you suspect PowerShell/`cmd.exe` stripped quotes, split spaces, or expanded variables. Any other property can be inspected by replacing `-Dexpression=greeting` with the property name you want to check.

If `help:evaluate` fails to run because the Help Plugin cannot be downloaded, check plugin/repository configuration and network connectivity; do **not** automatically blame quoting.

## 9. How Is Maven -D Different from Java -D?

Both Maven and the Java launcher accept the `-D` syntax, but the meaning depends on **which program receives the argument**:

~~~text
mvn -Ddemo.message=Hello package
    -> User property for the Maven run (POM/plugins)

java -Druntime.mode=dev -cp target/classes org.example.MessageApp
    -> JVM system property for the application process
~~~

Therefore:

- `mvn -Dfoo=bar package` **does not mean** the application run after the build will automatically see `System.getProperty("foo")` equal to `bar`.
- If a Maven plugin spawns a child JVM to run tests or the app, you must configure the **child JVM system properties parameter** for that plugin rather than guessing from the Maven CLI.
- JVM options **running Maven itself** are usually placed in `MAVEN_OPTS` or `.mvn/jvm.config` depending on launcher and Maven version. That is separate from `-D` user properties passed to the Maven CLI.
- To bake a value into an artifact at build time, the POM/plugin needs a mechanism like resource filtering; section 7 demonstrates that exact flow.

**Security consequence:** Never pass tokens, passwords, or secrets as `-Dpassword=...` on the command line where they can be recorded in shell history, CI logs, or process lists. Use secret management mechanisms supported by your build/CI system.

## 10. Empty Values, Special Characters, and Multi-Layer Escaping

| Case | Meaning or How to Handle |
| --- | --- |
| `-Dflag=true` | Explicitly supplies the string `true` to a boolean property/plugin. |
| `-Dflag=false` | Explicitly supplies the string `false` when disabling an option. |
| `-Dflag` | Shorthand form; behavior depends on parser/plugin, avoid overusing in docs requiring precision. |
| `'-Dmsg='` in Bash/PowerShell | Attempts to pass an explicit empty value; verify whether the plugin distinguishes empty vs. unset. |
| `"-Dmsg="` in CMD | CMD-style quoting for a property with an empty value. |
| Value `a b` | Quote the **entire** `-Dkey=a b` according to shell rules. |
| Value containing `&`/`|`/`;` | Quote so the shell does not treat them as operators; test complex cases with `.cmd` files. |
| Value containing `$` in Bash/PowerShell | Single quotes preserve literals; double quotes expand variables. |
| Value containing `%NAME%` in CMD | Double quotes **do not prevent** `%NAME%` variable expansion. |
| Value containing JSON/regex/nested quotes | Consider a config file, because escaping varies across shells and launchers. |

Note that single and double quotes are **not literal data characters by default**: in most examples they just group arguments. To pass **actual quote characters** inside a value, escape them per shell rules, and on Windows also account for the `.cmd` parsing layer.

In `pom.xml`, expressions like `${property.name}` are evaluated by Maven when reading/configuring the POM or plugins; however, if you type that exact syntax in a **Bash/PowerShell command line**, the shell may interpret it first. Do not paste XML expressions straight into a terminal expecting literal treatment.

## 11. Passing -D in CI or Build Scripts

CI needs to know which shell it is running. Example GitHub Actions workflow on an Ubuntu runner with a committed Maven Wrapper:

~~~yaml
name: Maven CLI properties
on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Run Maven verify
        run: ./mvnw -B -ntp '-Dbuild.environment=ci' clean verify
~~~

Maven Wrapper ensures CI uses the Maven version specified by the project; Java 17 is provided by `setup-java`. The `build.environment` property affects the build only if a plugin/POM uses it.

If passing via an environment variable in Bash:

~~~yaml
- name: Build selected environment
  env:
    TARGET_ENV: staging
  run: ./mvnw -B -ntp "-Dbuild.environment=$TARGET_ENV" verify
~~~

On a Windows PowerShell runner, the variable syntax is `$env:TARGET_ENV`, while CMD uses `%TARGET_ENV%`. Do not copy Unix syntax directly onto a Windows runner.

If multiple builds of a project share the same defaults, declare them in `<properties>` or a POM profile. `.mvn/maven.config` also supports configuring Maven CLI options for a project, but it is **not a shell script**; option splitting, quoting, and parsing behavior can vary across Maven versions. Do not put multi-layered quoted strings there without testing against the exact Maven/Wrapper version.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| `Unknown lifecycle phase "Maven"` | `-Dgreeting=Hello Maven` was split at the space. | Quote the entire argument and rerun. |
| Received value is only `Hello` | Shell/launcher split the argument. | Check with `help:evaluate` before checking the POM. |
| In Bash, `$USER` turns into username | Double quotes let the shell expand the variable. | Use single quotes if you want the literal. |
| Single quotes in CMD still fail | CMD does not treat `'...'` as quotes. | Use `"-Dkey=value with spaces"`. |
| Value with `%USERNAME%` changes on Windows | CMD expands variables even inside double quotes. | Avoid passing complex literals via `.cmd`; verify launcher/shell. |
| PowerShell 5.1 and 7.x give different results | Native argument passing and `.cmd` layer behave differently. | Check exact version, quote the full argument, use `help:evaluate`. |
| `-Dfoo=bar` runs but build does not change | Plugin does not read `foo` or build was not rerun cleanly. | Check plugin config/effective POM and actual outputs. |
| `System.getProperty("foo")` in app is `null` | Property was passed to Maven, not the app JVM. | Use `java -Dfoo=bar` or configure plugin/runtime. |
| `-DskipTests` does not disable integration tests | Surefire and Failsafe use different properties. | Check docs for the exact version and properties like `skipITs`. |
| Multi-line command gets cut off | Wrong shell line-continuation character. | Bash/Zsh `\`; PowerShell backtick; CMD `^`. |

Diagnostic workflow: confirm whether you are using **Bash, Zsh, PowerShell, or CMD** → verify the command quotes the entire property → use `help:evaluate` to inspect the value → verify the POM/plugin uses the property → rebuild and check outputs. Never print secret values into logs while testing.

## 13. Self-Check Questions

1. In Bash, why can `mvn -Dtitle=Hello World package` fail?  
   **Answer:** `World` becomes a separate argument/phase. Fix it with `mvn '-Dtitle=Hello World' package`.
2. How do `'-Dtitle=Hello $person'` and `"-Dtitle=Hello $person"` differ in PowerShell?  
   **Answer:** Single quotes keep `$person` literal; double quotes expand the variable. With `.cmd` you may also need to verify parsing at the Windows layer.
3. In CMD, does `'-Dtitle=Hello World'` protect the space?  
   **Answer:** No. Use `"-Dtitle=Hello World"`.
4. Does `mvn -Dtarget.env=qa verify` automatically activate profile `qa`?  
   **Answer:** No. It only activates if the POM defines matching activation; `-Pqa` is how you select a profile by id.
5. Why doesn't `mvn -Druntime.mode=dev package` guarantee `System.getProperty("runtime.mode")` returns `dev` in the app?  
   **Answer:** That command sets a Maven user property at build time, whereas an application JVM system property must be passed at runtime or via a suitable forked plugin configuration.
6. Why use Maven Wrapper and `help:evaluate` in CI?  
   **Answer:** Wrapper keeps the Maven version consistent, and the Help Plugin diagnoses whether a property arrives at Maven intact after shell parsing.

## 14. References

- [Apache Maven — CLI Options Reference](https://maven.apache.org/ref/4-LATEST/compat/maven-embedder/cli.html).
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html).
- [Maven Compiler Plugin — Release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html).
- [Maven Surefire Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html).
- [Maven Help Plugin — help:evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html).
- [Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html).
- [Microsoft Learn — PowerShell about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing).
- [Microsoft Learn — PowerShell about_Quoting_Rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules).
- [Microsoft Learn — cmd.exe](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).

**Key takeaway:** `-D` is the mechanism to set a **Maven user property**. The shell decides what arrives at Maven as a single argument; the POM/plugin decides what effect the property has. Use the right quotes for Bash/Zsh, PowerShell, or CMD, verify values with `help:evaluate`, and distinguish Maven `-D` from JVM `-D` system properties.
