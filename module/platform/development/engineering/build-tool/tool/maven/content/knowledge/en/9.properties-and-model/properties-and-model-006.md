# Using `help:evaluate` to Inspect Actual Values in Maven

## 1. When Looking at the POM Is Not Enough to Know What Value Maven Uses

A Maven project can draw configuration from the current `pom.xml`, parent POM, properties in `<properties>`, active profiles, `-D` options on the command line, Maven Settings, and default values. Therefore, **the value Maven actually sees** can differ from what you read on a single line in the POM file.

Some practical questions:

- What version does the artifact have after inheriting from the parent POM?
- What final `groupId` and `artifactId` does Maven resolve?
- Where is the project's `target` directory located?
- Is the `maven.compiler.release` property evaluating to `17`, `21`, or something else?
- When running a build for a child module, which module does `project.version` reflect?
- Did a profile or command-line option alter the value being used?

The **Maven Help Plugin** provides the **`help:evaluate`** goal to evaluate **a single Maven expression** in the context of the selected project. This is a focused way to check before guessing configuration errors.

Most common command:

```bash
mvn help:evaluate -Dexpression=project.version
```

Compact form, convenient for scripts or when you only want the result:

```bash
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
```

If the POM has version `1.4.0-SNAPSHOT`, the second command can return a single value:

```text
1.4.0-SNAPSHOT
```

That is data evaluated by Maven, **not** a line manually copied from the POM.

## 2. Understanding `help:evaluate` and Passing Expressions Correctly

`help:evaluate` is a **goal of the Maven Help Plugin**, not a lifecycle phase. It evaluates an expression in Maven's context, capable of accessing project properties, certain Settings properties, system properties, and user properties where applicable.

Syntax pattern:

```text
mvn [Maven-options] help:evaluate -Dexpression=<expression-name>
```

There are four parts:

| Component | Example | Role |
| --- | --- | --- |
| `mvn` | `mvn` or the project's Maven Wrapper | Runs Maven |
| `help:evaluate` | `help:evaluate` | Goal of the Maven Help Plugin |
| `-Dexpression=...` | `-Dexpression=project.version` | Asks the goal to evaluate the specified expression |
| `-q -DforceStdout` | `-q -DforceStdout` | Reduces Maven logs and forces printing the value to stdout |

**Crucial syntax:** when using the `-Dexpression` parameter, pass the **expression name without the `${...}` wrapper**.

Correct:

```bash
mvn help:evaluate -Dexpression=project.version
mvn help:evaluate -Dexpression=project.build.directory
```

Do not pass it like this:

```bash
mvn help:evaluate -Dexpression=${project.version}
```

The last example does not match the `expression` parameter format and can be specially interpreted by the shell. The `${project.version}` syntax is normally used **inside a POM or in interactive expression entry mode**; the `-Dexpression` parameter just needs `project.version`.

If you run:

```bash
mvn help:evaluate
```

the Help Plugin can open **interactive mode**, prompting you to enter an expression at the prompt. There, the user can enter `${project.version}` per the plugin's prompt instructions. For automation/CI, prefer `-Dexpression=...` to avoid waiting for user input.

### `-q` and `-DforceStdout` Solve Two Different Things

- `-q` (quiet) is a **global Maven option** that suppresses `[INFO]` logs.
- `-DforceStdout` is a **parameter of the `help:evaluate` goal** (supported since Maven Help Plugin 3.1.0) that forces printing the result even when Maven runs in quiet mode.
- Using both makes it easy to pipe results into scripts, though the output still depends on expression resolvability, environment, and plugin version.

Do not use `-q` alone and then conclude a property is an empty string upon seeing blank output: `-q` itself may have hidden the output. Use `-DforceStdout` alongside `-q` and check the exit code when automating.

## 3. Complete Example: Java 17 Project with Easy-to-Verify Values

Create the following structure:

```text
model-check/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── App.java
```

**File `pom.xml`:**

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>model-check</artifactId>
    <version>1.4.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <app.channel>local</app.channel>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-help-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

**File `src/main/java/demo/App.java`:**

```java
package demo;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Model checked");
    }
}
```

This project uses JDK 17+ and a compatible Maven version (Maven Help Plugin 3.5.2 requires Maven 3.6.3+). On the first run, the Help Plugin may need to download the plugin/its dependencies from a repository. The exercise requires no external application dependencies.

From the `model-check/` directory, run sequentially:

```bash
mvn -version
mvn -q help:evaluate -Dexpression=project.groupId -DforceStdout
mvn -q help:evaluate -Dexpression=project.artifactId -DforceStdout
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
mvn -q help:evaluate -Dexpression=project.packaging -DforceStdout
```

Expected results for the **four corresponding `help:evaluate` commands**, in exact order:

```text
dev.example
model-check
1.4.0-SNAPSHOT
jar
```

The lines above represent **four independent Maven runs**, not a single command automatically printing four values. Trailing newline behavior and plugin download logs may vary by terminal; the **values** to verify are the ones listed.

Check custom-defined properties:

```bash
mvn -q help:evaluate -Dexpression=maven.compiler.release -DforceStdout
mvn -q help:evaluate -Dexpression=app.channel -DforceStdout
```

With the POM above, the expected results respectively are:

```text
17
local
```

The first command confirms the **Maven property value** `maven.compiler.release`, not that the JDK running Maven is actually 17. To find out which JDK Maven actually runs on, use `mvn -version` and, if needed, check `java -version` separately. The Java runtime version and the compilation property are two different concepts.

### Verifying the Application Actually Builds

Run:

```bash
mvn clean package
java -cp target/model-check-1.4.0-SNAPSHOT.jar demo.App
```

If the build succeeds, the stdout **of the Java application** is exactly:

```text
Model checked
```

The `java -cp` command uses the classpath and class name because the JAR in the example does not configure `Main-Class`. Do not assume `java -jar` works with this JAR.

Points to distinguish:

- `help:evaluate` only **reads and evaluates an expression**; it does not necessarily compile or test.
- `mvn clean package` invokes the build lifecycle and produces the artifact per configuration.
- Viewing `project.version` with the Help Plugin does not mean the entire build will succeed; compile, test, plugin, or dependency errors can still occur.

## 4. Useful Expressions for Inspecting Specific Values

| Expression | Typical Output | When to Use |
| --- | --- | --- |
| `project.groupId` | Group ID after Maven computes the project model | Suspecting parent inheritance or wrong dependency coordinates |
| `project.artifactId` | Artifact ID of the selected project | Checking whether the wrong module is being built |
| `project.version` | Final version of the project | Checking parent version, CI-friendly version, release |
| `project.packaging` | `jar`, `war`, `pom`, etc. | Wanting to know how the project is packaged |
| `project.name` | Display name of the project | Checking the descriptive name, not `artifactId` |
| `project.basedir` | Root path of the project | Which directory Maven picked the POM from |
| `project.build.directory` | Build output directory | Finding the exact `target` or customized output |
| `project.build.finalName` | Base name of the output file | Knowing the default or customized JAR/WAR name |
| `project.build.sourceDirectory` | Main source path | Checking if the project changed the `src/main/java` layout |
| `maven.compiler.release` | Property declared by POM/profile/CLI | Checking Java target configuration |
| `app.channel` | Optional property in the example | Checking an application-specific property |
| `settings.localRepository` | Local repository path when settings value applies | Inspecting the environment's repository configuration |
| `user.home` | Home directory in Java system properties | Diagnosing where Maven looks for user config files |

Properties involving paths and environments will **differ across machines**. For output paths, verify whether the path points to the right module or custom directory rather than expecting a fixed string.

Example:

```bash
mvn -q help:evaluate -Dexpression=project.basedir -DforceStdout
mvn -q help:evaluate -Dexpression=project.build.directory -DforceStdout
mvn -q help:evaluate -Dexpression=project.build.finalName -DforceStdout
```

If the project has not changed `<build><directory>` or `<finalName>`, the second result usually ends with `model-check/target` (or the corresponding Windows separator), and the third result is:

```text
model-check-1.4.0-SNAPSHOT
```

Do not conflate `finalName` with `artifactId`: the output filename can be customized without changing the artifact's GAV. When you need to know the exact final JAR file, cross-reference the packaging plugin configuration and actual post-build output.

## 5. When the Project Is in Another Directory: Combining with `-f`

`help:evaluate` needs to evaluate values in the **right project**. If your terminal is outside `model-check/`, specify the POM explicitly:

```bash
mvn -f model-check/pom.xml -q help:evaluate -Dexpression=project.version -DforceStdout
```

Assuming you are currently in the parent directory containing `model-check`, this command returns:

```text
1.4.0-SNAPSHOT
```

Here:

- `-f model-check/pom.xml` selects the right POM file.
- `-Dexpression=project.version` selects the value to inspect.
- `-q -DforceStdout` prints the value cleanly.

If there are multiple POMs in a repository, running `mvn help:evaluate ...` without paying attention to the CWD can easily make you read a value **from the wrong project**. This is a more dangerous source of error than a syntax error, because the command still returns a completely valid-looking value.

### Multi-Module Maven Projects

Suppose the structure is:

```text
shop/
├── pom.xml              # parent/aggregator
├── core/pom.xml          # core module
└── app/pom.xml           # app module
```

To inspect the version of the **app module**, the explicit way is:

```bash
mvn -f shop/app/pom.xml -q help:evaluate -Dexpression=project.version -DforceStdout
```

If the module inherits its version from the parent, Maven will attempt to build the module's effective model to evaluate the expression; the parent must be resolvable via `relativePath`/repository. Thus, an error when the parent is not found differs from the `project.version` property not existing.

When invoking a goal at the root aggregator across a multi-module reactor build, Maven may execute the goal for multiple projects in context, causing the output to no longer be a single value. When scripting to extract one value, target the exact POM/module with `-f` or proper reactor options; do not blindly assume the first line is the desired version.

## 6. Why Might the Actual Value Differ from the Line You Are Reading?

### 6.1. Inheritance from a Parent POM

A child POM may omit `<groupId>` or `<version>` and inherit them from its parent:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>shop-parent</artifactId>
        <version>2.3.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>shop-app</artifactId>
</project>
```

This is an **illustrative POM snippet with a matching parent**, which cannot build standalone if `shop-parent:2.3.0` does not exist/cannot be resolved. If inheritance is valid, `project.groupId` of `shop-app` is typically `dev.example` and `project.version` is `2.3.0`. Looking for `<version>` at the top level of the child POM and not finding it does not mean the project lacks a version.

Use:

```bash
mvn -f shop/app/pom.xml -q help:evaluate -Dexpression=project.version -DforceStdout
```

to obtain the inherited version in an environment where the parent resolves successfully.

### 6.2. Properties and Profiles

Example POM with a default value:

```xml
<properties>
    <app.channel>local</app.channel>
</properties>

<profiles>
    <profile>
        <id>staging</id>
        <properties>
            <app.channel>staging</app.channel>
        </properties>
    </profile>
</profiles>
```

These are **configuration snippets placed inside `<project>`**, not a standalone POM. If the `staging` profile is applied properly, Maven can evaluate:

```bash
mvn -q help:evaluate -Dexpression=app.channel -DforceStdout
mvn -Pstaging -q help:evaluate -Dexpression=app.channel -DforceStdout
```

Expected actual values in those two cases are `local` and `staging` respectively, **assuming no other profiles or user properties override them**. Precedence and configuration merging must be examined if multiple sources set the same property name.

One way to verify profiles is:

```bash
mvn help:active-profiles
```

This command tells you which profiles are active; then run `help:evaluate` under the **exact same options, environment, and POM** to check the value. Do not compare two runs using different profiles and conclude Maven miscalculated.

### 6.3. Command-Line User Properties

Many build settings can be controlled with `-Dkey=value`. For example, if the POM uses the `app.channel` property, the command:

```bash
mvn -q help:evaluate -Dexpression=app.channel -DforceStdout -Dapp.channel=ci
```

typically shows `ci` in the user-property context of that invocation. **The `-Dexpression` parameter is only a Help Plugin parameter**; it does not change `project.version` or `app.channel`, whereas `-Dapp.channel=ci` is an extra user-supplied value passed to Maven.

For complex resolution paths, do not conclude from a single expression alone that every plugin uses that value. Inspect the actual plugin configuration received, plugin version, and activation conditions.

## 7. Scripts Needing Only the Value: Quiet, Stdout, and Exit Code

When extracting a version to tag an artifact or feed a CI step, avoid having to grep out `[INFO]` log lines.

**Bash / Linux / macOS:**

```bash
VERSION="$(mvn -q help:evaluate -Dexpression=project.version -DforceStdout)"
printf '%s\n' "$VERSION"
```

If the Maven command returns a non-zero exit code, a real script should stop and handle the failure rather than treating an empty variable as a valid version. When builds depend on networked repositories, the first run might download the plugin; in CI, pin the Maven Help Plugin version and control repository access.

**PowerShell:**

```powershell
$projectVersion = (& mvn -q help:evaluate '-Dexpression=project.version' '-DforceStdout' | Out-String).Trim()
$projectVersion
```

In PowerShell, the native executable's exit code can be checked via `$LASTEXITCODE` after invocation. Strict automation must check for success before using `$projectVersion`. When there are multiple modules or nonexistent expressions, do not force taking the first line as a workaround.

If a tool **only** accepts a file path to store output, the Help Plugin also has `-Doutput=<file>`. However, writing a file during `evaluate` differs from printing the value to stdout; in simple scripts, `-q -DforceStdout` is usually enough.

### Should You Invoke the Goal Using Full Coordinates?

If you want to avoid relying on plugin prefix resolution or implicit version resolution, you can invoke the goal with pinned full coordinates:

```bash
mvn -q org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=project.version -DforceStdout
```

This is useful in automated environments because it specifies the exact plugin and version. In the sample POM above, Help Plugin `3.5.2` is already declared, so `mvn help:evaluate` also uses the version specified in that project.

## 8. How Does `help:evaluate` Differ from `help:effective-pom` and `help:effective-settings`?

| Tool | Question Answered | Scope |
| --- | --- | --- |
| `help:evaluate` | "What does the `project.version` expression currently evaluate to?" | One specific value |
| `help:effective-pom` | "After parent, profiles, and plugin/dependency management, what does the POM model look like?" | Overall POM picture |
| `help:effective-settings` | "What effective settings is Maven using?" | Settings model from config sources |
| `help:active-profiles` | "Which profiles are currently active?" | Profile status |
| `mvn -version` | "Which Maven and Java runtime versions are running?" | Tooling environment |

If you only need to confirm `project.artifactId`, `help:evaluate` is concise and easy to automate. If the value is unexpected, broaden to `help:effective-pom` or inspect active profiles to find where it was defined.

Examples:

```bash
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
mvn help:effective-pom
mvn help:active-profiles
```

An expression evaluating successfully does not mean the POM satisfies all business rules, or that every dependency/plugin downloaded and ran cleanly. `help:evaluate` is a **model/property inspection tool**, not a replacement for `mvn test`, `mvn verify`, or `mvn dependency:tree`.

## 9. When an Expression Errors or Produces Unexpected Results

### Case 1: Expression Does Not Exist

Example:

```bash
mvn help:evaluate -Dexpression=does.not.exist
```

The plugin may output something like `null object or invalid expression` or an unevaluated result depending on version/conditions. This usually means Maven could not find a matching expression in the current context. Do not assume a default of "0" or an empty string without understanding the source.

Check spelling, selected POM, profiles, parent, and property sources. Do not assume every key in an XML file automatically exposes an expression with a name you invented.

### Case 2: Result Comes from the Wrong Project

You are standing at a monorepo root or in another module, so `project.version` has a value, but it belongs to a **different project**. Check `project.artifactId` and `project.basedir`, then run with `-f path/to/pom.xml`.

```bash
mvn -q help:evaluate -Dexpression=project.artifactId -DforceStdout
mvn -q help:evaluate -Dexpression=project.basedir -DforceStdout
```

### Case 3: Output Is Empty Because of `-q`

If you use `-q` but forget `-DforceStdout`, output may be suppressed. Fix it by adding `-DforceStdout` or removing `-q` to inspect full messages.

### Case 4: Error Downloading Maven Help Plugin

This may be due to network, mirrors, internal repositories, permissions, credentials, or plugin version. That is a **plugin resolution/environment error**, not definitive proof that the expression is wrong. Check `mvn -version`, `settings.xml`, repositories, and error logs; you do not need to wipe all of `~/.m2/repository` when a single artifact/plugin has an issue.

### Case 5: Value Does Not Match the POM You Are Viewing

Examine the ordering and merging across parent, `<properties>`, profiles, user properties, settings, and defaults. Run `help:effective-pom` and compare against the source POM; intentionally toggle profiles rather than editing blindly.

### Case 6: Command Works Interactively but Script Hangs

If `-Dexpression` is omitted, the goal may wait for keyboard input. In CI/scripts, always pass a specific expression and handle the exit code.

### Case 7: You Need to Inspect an Application Runtime Value

`help:evaluate` knows **Maven build-time** expressions. It does **not** access runtime state of a Spring Boot bean, an API return value, or Java variables that only exist after the app starts. If you need actual runtime config, use application observability tools or appropriately scoped tests.

## 10. Workflow for Verifying an Actual Value

When faced with the question "What value X is Maven currently using?", proceed in order:

1. **Select the right project:** be in the directory with `pom.xml` or pass `mvn -f path/to/pom.xml`.
2. **Choose a suitable expression:** e.g., `project.version`, `project.build.directory`, or `maven.compiler.release`.
3. **Run the evaluation command:** `mvn -q help:evaluate -Dexpression=... -DforceStdout`.
4. **Compare with expectations and declaration sources:** current POM, parent, profiles, `-D`, and settings.
5. **If the value is unexpected:** inspect `help:effective-pom`, `help:active-profiles`, or relevant plugin configuration.
6. **If you need to prove build behavior:** run an actual phase like `mvn test` or `mvn clean verify`, and inspect output files/test reports. A right value alone does not guarantee all build steps succeed.

### Self-Check Exercises

Given the POM:

```xml
<groupId>dev.example</groupId>
<artifactId>catalog-service</artifactId>
<version>0.8.0-SNAPSHOT</version>
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

This is an **excerpt** that must sit inside a valid POM (cannot run standalone). Assume no parent/profile/user property alters those values.

**Question 1:** Which expression lets you check the artifact's version?

```bash
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
```

Expected value: `0.8.0-SNAPSHOT`.

**Question 2:** Which expression lets you check the Java release configured in the POM?

```bash
mvn -q help:evaluate -Dexpression=maven.compiler.release -DforceStdout
```

Expected value: `17`. This is a **property value**, not proof that `java -version` uses JDK 17.

**Question 3:** How do you know you are evaluating the right module?

```bash
mvn -q help:evaluate -Dexpression=project.artifactId -DforceStdout
mvn -q help:evaluate -Dexpression=project.basedir -DforceStdout
```

Expected `project.artifactId` is `catalog-service`; `basedir` is the path where the module resides.

## 11. Mistakes to Avoid

**"You can pass `-Dexpression=${project.version}` because that's how it's written in the POM."** The Help Plugin's `expression` parameter expects the name **`project.version`** without `${...}`.

**"`-q` alone gives clean stdout."** In quiet mode, the result can be hidden. Add `-DforceStdout` and check the exit code when scripting.

**"`help:evaluate` builds the project itself."** This is a plugin goal to evaluate an expression; it does not automatically run the compile/test/package sequence.

**"The value visible in the child POM is always the effective value."** Parent, profiles, and user properties can produce a different value. Use Help Plugin to observe and effective POM to trace the source.

**"`project.version` is the Maven/JDK version."** It is the artifact/project version. `mvn -version` shows the Maven/JDK running Maven; `maven.compiler.release` specifies the Java compilation target via property.

**"If no value shows up, just treat it as a valid null."** No. Check the expression, project, profiles, logs, and plugin version before using it in automation.

**"Invoking Help Plugin at the aggregator always prints only one value."** Not necessarily; it depends on the scope of projects Maven executes the goal against. When you need one value, specify the exact POM/module.

## 12. Immediate-Use Checklist

- [ ] Standing in the right project or passed `-f` accurately.
- [ ] Expression has no `${...}` braces inside `-Dexpression`.
- [ ] For clean stdout, using `-q -DforceStdout` with a Help Plugin version that supports it.
- [ ] Know whether the expression belongs to `project.*`, Maven property, Settings, or system property.
- [ ] Accounted for parent POM, active profiles, and other `-D` flags.
- [ ] For path values, cross-checked project `basedir` and the actual filesystem.
- [ ] For scripts/CI, checked exit code and valid data before use.
- [ ] When a value is right yet the build still fails, continue inspecting plugin execution, dependencies, and the real lifecycle.

**Remember:** `help:evaluate` lets you ask Maven **"what does this expression currently evaluate to?"** Pass `-Dexpression=project.version` to pick the question; use `-q -DforceStdout` to read a clean answer; use `-f` when selecting the right project. This is a small step, yet especially valuable for verifying real configuration instead of guessing from a single line in the POM.

## Official Documentation

- [Maven Help Plugin — help:evaluate (3.5.2)](https://maven.apache.org/components/plugins-archives/maven-help-plugin-3.5.2/evaluate-mojo.html)
- [Maven Help Plugin — Usage](https://maven.apache.org/plugins/maven-help-plugin/usage.html)
- [Maven POM Reference](https://maven.apache.org/pom.html)
- [Maven Settings Reference](https://maven.apache.org/settings.html)
- [Maven Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
