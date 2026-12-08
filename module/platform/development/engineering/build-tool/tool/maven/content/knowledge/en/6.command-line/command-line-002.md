# Running Maven from the Right Directory and Specifying the POM with `-f`

## 1. The Problem: A Maven Command Can Target the Wrong Project

Maven needs to know **which `pom.xml`** describes the project being built. By default, if you run `mvn clean verify` inside a directory containing `pom.xml`, Maven uses that POM. If you are in a different directory, an identical command may fail to find a project or pick up another project's POM.

Example:

```text
workspace/
├── service-a/
│   ├── pom.xml
│   └── src/main/java/...
├── service-b/
│   ├── pom.xml
│   └── src/main/java/...
└── notes/
    └── README.md
```

- In `workspace/service-a`, `mvn package` builds `service-a`.
- In `workspace/service-b`, `mvn package` builds `service-b`.
- In `workspace/notes`, `mvn package` typically fails because there is no `pom.xml`.
- In `workspace`, Maven does not automatically scan all subdirectories; to build a module, you must select the appropriate project or aggregator POM.

The question to answer before diagnosing any Maven error: **where is the terminal located, which POM was selected, and what is the build target?**

## 2. Distinguishing Three Path Concepts

| Concept | Meaning | Example when shell is in `workspace` |
| --- | --- | --- |
| Shell working directory (CWD) | Current directory of the terminal | `workspace/` |
| Selected POM | File Maven reads to understand the project | `workspace/service-a/pom.xml` |
| Project basedir | Root directory of the project containing the POM | `workspace/service-a/` |

If you run `mvn -f service-a/pom.xml package` from `workspace`, the **shell remains in `workspace`**, while Maven selects `service-a`'s POM and project basedir.

Default Maven outputs are located relative to the project basedir: sources at `src/main/java`, tests at `src/test/java`, and output at `target` under the project. Therefore, after building, the JAR file will be in `workspace/service-a/target`, not `workspace/target`.

Inside a POM, the expression `${project.basedir}` represents the basedir of the project currently being processed; `${project.build.directory}` typically points to that project's `target`. Do not confuse these two variables with the shell's CWD.

**Exception to note:** custom scripts or plugins with their own working directory configuration may resolve certain paths differently. When encountering a path error inside a plugin, read the documentation and configuration of **that specific plugin**.

## 3. The Traditional Approach: `cd` into the Directory Containing `pom.xml`

From a terminal in `workspace`:

```bash
cd service-a
mvn clean verify
```

On Windows PowerShell:

```powershell
Set-Location .\service-a
mvn clean verify
```

Check your current directory with `pwd` (Bash) or `Get-Location` (PowerShell). You can use `ls pom.xml` in Bash or `Get-ChildItem pom.xml` in PowerShell to confirm the POM file is in the current directory.

Tip: `mvn -version` only reports the Maven and JDK versions Maven is using; it **does not verify** that Maven is selecting the right POM. Check the POM location or specify the POM explicitly.

Using `cd` is very clear when working inside one project. However, for CI scripts or build tools invoked from a monorepo root, passing the POM path with `-f` is often more convenient.

## 4. `-f` and `--file`: Selecting a Project Without Changing the Shell Directory

The Maven CLI provides the syntax:

```text
-f, --file <path-to-POM-or-directory-containing-POM>
```

From `workspace`, the following commands select the same project if `service-a/pom.xml` exists:

```bash
mvn -f service-a/pom.xml clean verify
mvn --file service-a/pom.xml clean verify
mvn -f service-a clean verify
```

The `-f` option tells Maven **which POM to read**; the `clean verify` part tells Maven **what to execute**. `-f` does not automatically switch to the `verify` phase, nor does it download packages or rename artifacts on its own.

Illustrative commands:

| Command | Meaning |
| --- | --- |
| `mvn -f service-a/pom.xml validate` | Reads the selected POM and runs the default lifecycle up to validate |
| `mvn -f service-a/pom.xml test` | Runs up to the test phase of the selected project |
| `mvn -f service-a/pom.xml package` | Compiles/tests/packages according to plugin bindings |
| `mvn -f service-a/pom.xml clean verify` | Clean lifecycle followed by default lifecycle up to verify |
| `mvn -f service-a/pom.xml dependency:tree` | Invokes a Maven Dependency Plugin goal on the selected project |
| `mvn -f service-a/pom.xml help:effective-pom` | Prints the effective POM of the selected project |

**Readable ordering:** `mvn -f path/to/pom.xml <phase-or-goal>`. Do not put the POM path into a goal name, and do not confuse `-f` with `-D` (defining a property), `-o` (offline), or `-pl` (selecting reactor modules).

### Relative Paths

The path after `-f` is interpreted relative to the **directory from which Maven is invoked**. Suppose you are in `workspace`:

```bash
mvn -f service-a/pom.xml verify
```

If you are in `workspace/service-a/src`, you must change it to:

```bash
mvn -f ../pom.xml verify
```

You cannot keep `-f service-a/pom.xml` in every CWD and expect Maven to always find the same file. This is a common cause of `Non-readable POM` errors.

### Absolute Paths and Spaces

Absolute paths do not depend on the CWD. Bash example:

```bash
mvn -f /opt/workspace/service-a/pom.xml clean verify
```

PowerShell example:

```powershell
mvn -f 'C:\work\workspace\service-a\pom.xml' clean verify
```

Wrap paths containing spaces in quotes:

```bash
mvn -f "projects/My Java App/pom.xml" clean verify
```

```powershell
mvn -f 'C:\work\My Java App\pom.xml' clean verify
```

Do not put `-f` and the path inside the same quoted string; Maven needs to receive the option and its value as valid separate arguments.

## 5. Java 17 Example Buildable from Outside the Project Directory

Create the structure:

```text
workspace/
└── hello-maven/
    ├── pom.xml
    └── src/main/java/demo/Hello.java
```

File `workspace/hello-maven/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>hello-maven</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

File `workspace/hello-maven/src/main/java/demo/Hello.java`:

```java
package demo;

public final class Hello {
    private Hello() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from Maven -f");
    }
}
```

Requires JDK 17+, Maven, and permission to download plugins if not cached. From `workspace`, run:

```bash
mvn -version
mvn -f hello-maven/pom.xml clean package
java -cp hello-maven/target/hello-maven-1.0.0.jar demo.Hello
```

When the build succeeds, the **exact stdout of the Java program** is:

```text
Hello from Maven -f
```

From `workspace/hello-maven`, the equivalent commands are:

```bash
mvn clean package
java -cp target/hello-maven-1.0.0.jar demo.Hello
```

`java -cp` runs the `demo.Hello` class because the standard JAR in this example does not yet declare `Main-Class` in its manifest. `mvn package` only packages; it does not start the Java program automatically.

Verify the exact output layout:

```text
workspace/hello-maven/target/
├── classes/demo/Hello.class
└── hello-maven-1.0.0.jar
```

Other metadata/plugin files may also appear in `target`. If after invoking Maven from `workspace` you mistakenly look for `workspace/target/hello-maven-1.0.0.jar`, you might think the build produced no file, even though the artifact was actually written to the project basedir.

## 6. Multi-Module Projects: `-f`, `-pl`, and `-am`

Suppose there is an aggregator POM:

```text
workspace/shop/
├── pom.xml
├── core/
│   └── pom.xml
└── app/
    └── pom.xml
```

`shop/pom.xml` typically uses `<packaging>pom</packaging>` and declares `<modules>`. From `workspace`:

```bash
mvn -f shop/pom.xml clean verify
```

Maven constructs the **reactor** from the root aggregator, inspecting the declared modules and dependencies between them.

If you only want to build `app` and the reactor modules required by `app`:

```bash
mvn -f shop/pom.xml -pl app -am verify
```

Here `-f` selects the **root POM**, `-pl` (`--projects`) selects **modules in the reactor**, and `-am` (`--also-make`) adds the modules that the selected module depends on.

Distinguish this from:

```bash
mvn -f shop/app/pom.xml verify
```

The second command selects **`app`'s POM directly**, so it does not automatically build the sibling `core` module. If `app` depends on a `core` artifact not yet present in local/remote repositories, the build may fail to resolve that dependency. In this situation, selecting the root POM with `-pl app -am` is usually better when the aggregator POM includes those modules.

**Parent POM and aggregator POM are not the same relationship.** `<parent>` establishes configuration inheritance; `<modules>` establishes aggregation. One POM can serve as both, but merely inheriting a parent does not automatically bring sibling modules into the reactor.

### Maven Wrapper

If a project provides `mvnw`/`mvnw.cmd`, it ensures the project's configured Maven version is used. Wrapper and `-f` solve two different problems: **selecting the Maven executable** and **selecting the POM**. For example, from the project root:

```bash
./mvnw clean verify
```

PowerShell:

```powershell
.\mvnw.cmd clean verify
```

Do not assume that running `mvn -f ...` automatically activates Maven Wrapper; the `mvn` command uses whichever Maven the shell finds on `PATH`.

## 7. Plugin/Script Directories Can Be Surprising

Paths using Maven properties like:

```xml
<configuration>
    <inputDirectory>${project.basedir}/specs</inputDirectory>
    <outputDirectory>${project.build.directory}/generated</outputDirectory>
</configuration>
```

are an **illustrative configuration snippet** for plugins supporting those parameters, not a standalone POM configuration. They explicitly anchor paths relative to the project.

If a plugin spawns an external process or allows configuring its own working directory, that process's CWD may differ from the project basedir. Read the plugin documentation rather than guessing. Avoid hardcoding absolute paths like `C:\Users\someone\Desktop\output` in shared POMs because teammates and CI do not have that path.

For CI, two common strategies are:

1. Set the step working directory to the folder containing `pom.xml`, then run `mvn clean verify`.
2. Keep CI at the workspace root and invoke `mvn -f project/pom.xml clean verify`.

For stability when a script is invoked from multiple locations, resolve the absolute POM path from the workspace root or script location and pass it with `-f`. This reduces dependence on how a user opens their terminal.

## 8. Diagnosing Errors Caused by Wrong POM or Wrong Directory

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `The goal you specified requires a project ... but there is no POM` | Running in a directory without a POM | Check `pwd`/`Get-Location`, move to root, or use `-f` |
| `Non-readable POM` or `The specified file does not exist` | Wrong path, missing quotes, no read permissions | Check path from CWD, verify existence, quote path |
| Build finishes but JAR is missing | Looking in `target` under the CWD by mistake | Check `${project.basedir}/target` |
| Built the wrong application | Multiple POMs exist and the wrong project was selected | Use `-f` accurately, verify project name/version in Maven log |
| Submodule cannot find another module's artifact | Running submodule standalone when internal dependency is not installed | Use root aggregator + `-pl`/`-am` when a suitable reactor exists |
| IDE builds fine while terminal fails | IDE and terminal choose different POMs, JDKs, profiles, or Maven versions | Compare project root, `mvn -version`, effective POM, and options |
| Script has wrong relative paths | Script/plugin uses a different working directory than expected | Check basedir and the plugin/script working directory |

To verify paths in Bash:

```bash
pwd
ls service-a/pom.xml
mvn -f service-a/pom.xml validate
```

In PowerShell:

```powershell
Get-Location
Test-Path .\service-a\pom.xml
mvn -f '.\service-a\pom.xml' validate
```

`validate` confirms that Maven can read the project and run the initial phase, though it **does not guarantee** that compilation, tests, or packaging will succeed.

To inspect the effective configuration after inheritance, try `mvn -f service-a/pom.xml help:effective-pom`. If you suspect multiple modules, inspect the aggregator POM and its actual `<modules>` before using `-pl`.

## 9. Checklist and Self-Check Questions

- [ ] Where is the shell currently located?
- [ ] What is the exact path of the POM I intend to build?
- [ ] Is the relative path used with `-f` valid from the current CWD?
- [ ] Are paths with spaces properly quoted?
- [ ] Is Maven using the intended JDK and Maven executable?
- [ ] Do I want to build a standalone project or a multi-module reactor?
- [ ] Have I chosen the right phase/goal: `test`, `verify`, `package`, `dependency:tree`, etc.?
- [ ] Am I looking for outputs in the `target` directory of the right project?
- [ ] Does any script or plugin have its own working directory that needs configuration?

**Self-check:** if the shell is in `workspace`, the project is in `workspace/service-a`, and the command is `mvn -f service-a/pom.xml package`, which POM does Maven read and where does it write outputs? **Answer:** Maven reads `workspace/service-a/pom.xml`; under default configuration, outputs go to `workspace/service-a/target`. The shell does not change its working directory after Maven finishes.

**Key takeaway:** `cd` changes the **terminal's** directory; `-f` selects **Maven's POM**; `-pl` selects modules in the **reactor**; `-am` pulls in required reactor dependencies. Mastering those four distinctions prevents most "running Maven from the wrong place" errors.

## References

- [Apache Maven — CLI Options Reference](https://maven.apache.org/ref/current/maven-embedder/cli.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
