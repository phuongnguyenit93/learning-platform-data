# Distinguishing Maven Version, POM Version, and Plugin Version

A Maven project can simultaneously display numbers such as `3.9.x`, `4.0.0`, `1.2.0-SNAPSHOT`, `3.13.0`, and `17`. They belong to **different components**, do not need to match, and do not increment together. This article helps identify each number, where it is configured, how to inspect it, and the impact of upgrading it.

## 1. Map of Version Types

| Component | Example | Meaning | Where to view / configure? |
| --- | --- | --- | --- |
| **Maven runtime (Maven Core)** | `3.9.x` or `4.x` | Version of the Maven program actually executing the build | `mvn --version`; or the Maven Wrapper version pinned in `.mvn/wrapper/maven-wrapper.properties` |
| **POM model version** | `<modelVersion>4.0.0</modelVersion>` | Version of the **POM model/schema** that `pom.xml` follows | The `<modelVersion>` element of `pom.xml` |
| **Project / artifact version** | `<version>1.2.0-SNAPSHOT</version>` | Version of the product built and optionally published by the project | `<project><version>` or inherited from `<parent>` |
| **Plugin version** | `maven-compiler-plugin:3.13.0` | Version of the Maven extension tool executing a goal, e.g., compiling | `<build><plugins>`, `<pluginManagement>`, and effective POM |
| **Java release** (distinct from all four above) | `<maven.compiler.release>17</maven.compiler.release>` | Target Java API/language/bytecode version for the compiler | Property or compiler plugin configuration |

When people say "POM version," distinguish **`<modelVersion>`** (POM format) from **`<project><version>`** (artifact version). These two values are often referred to loosely by the same phrase, yet have completely different meanings.

## 2. Maven Version: The Program Executing the Build

Apache Maven is the program that reads the POM, plans the lifecycle, resolves dependencies, and invokes plugins. The following command shows which Maven version the terminal is using:

```bash
mvn --version
```

The output includes a line like `Apache Maven 3.9.x` or `Apache Maven 4.x`, along with Java runtime and operating system details. The actual value depends on the machine's installation and `PATH`.

If the project includes **Maven Wrapper**, prefer running the bundled script to use the Maven version agreed upon by the team:

```bash
# Linux/macOS
./mvnw --version

# Windows (Command Prompt/PowerShell)
mvnw.cmd --version
```

The wrapper fetches Maven according to `distributionUrl` in `.mvn/wrapper/maven-wrapper.properties`. The version of *Maven Wrapper / Wrapper Plugin* itself is also a separate component, not synonymous with the Maven distribution version it downloads. Therefore, `mvn --version` and `./mvnw --version` can report two different Maven versions.

**Key takeaway:** changing `<version>`, `<modelVersion>`, or the compiler plugin version in `pom.xml` **does not change** which Maven executable is invoked. To change the Maven runtime, update the local installation / CI toolchain or wrapper configuration and re-verify with `--version`.

## 3. POM Version: modelVersion vs. project.version

### 3.1. `<modelVersion>` Describes the POM Structure Format

For Maven 3 projects, the common POM structure is:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>vn.example</groupId>
  <artifactId>version-demo</artifactId>
  <version>1.2.0-SNAPSHOT</version>
</project>
```

The number `4.0.0` in `<modelVersion>` **does not mean the project is running Maven 4**, nor is it the release version of `version-demo`. A project running Maven 3 still uses POM model `4.0.0`.

**Regarding Maven 4:** Maven 4 still supports building model `4.0.0` POMs; model `4.1.0` is for build POMs using new Maven 4 features. A `4.1.0` POM requires tools that support that model, so do not change `4.0.0` to `4.1.0` merely to "bump the Maven version." Maven 4 typically generates a model `4.0.0` *consumer POM* when publishing to preserve ecosystem compatibility, with exceptions for features that cannot be downgraded.

### 3.2. `<project><version>` Is the Artifact Version

The three primary coordinates of an artifact are `groupId:artifactId:version`. In the example above, they form:

```text
vn.example:version-demo:1.2.0-SNAPSHOT
```

- `1.2.0-SNAPSHOT` is an in-development version; `1.2.0` typically denotes the corresponding release per team convention.
- When packaging a `jar`, the filename normally includes `artifactId` and `version`, e.g., `version-demo-1.2.0-SNAPSHOT.jar` (unless `finalName` is customized).
- A child project's `groupId` and `version` can be inherited from a parent POM; in that case they do not necessarily appear directly at the child `pom.xml` root.

`<parent><version>` is the **parent POM version** referenced by the project; `<dependency><version>` is a **dependent library version**; neither is Maven Core or the compiler plugin version. A single POM contains multiple `<version>` tags, so check the **full XML path** before drawing conclusions.

Example showing versions belonging to different entities:

```xml
<parent>
  <groupId>vn.example</groupId>
  <artifactId>company-parent</artifactId>
  <version>2.5.0</version>
</parent>
<!-- ... -->
<dependencies>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter-api</artifactId>
    <version>5.11.0</version>
    <scope>test</scope>
  </dependency>
</dependencies>
```

This is an **illustrative snippet**, not a complete POM. `2.5.0` belongs to the parent, `5.11.0` belongs to JUnit; they do not have to match the project version.

## 4. Plugin Version: The Tool Performing Each Build Task

Maven Core orchestrates the build, while **plugins** perform concrete work. For example:

- `maven-compiler-plugin`: compiles Java (`compile`, `testCompile`).
- `maven-surefire-plugin`: runs unit tests per plugin configuration.
- `maven-jar-plugin`: packages JARs.

Each plugin is an artifact with its own coordinates and **its own version**. `maven-compiler-plugin:3.13.0` does not mean Maven Core must be `3.13.0`; it simply means version `3.13.0` of the Compiler Plugin is used. A plugin can have its own minimum requirements for the Maven runtime and JDK. For instance, Compiler Plugin `3.13.0` requires Maven `3.6.3`+ and JDK `8`+ to run the plugin itself, while compiling Java 17 code still requires a suitable JDK/toolchain.

You should **pin plugin versions** for reproducible builds. If `<version>` is omitted from a plugin, Maven may pick a version via inherited config, `pluginManagement`, the super POM, lifecycle bindings, or plugin resolution rules; thus two different Maven environments could end up running different plugin versions.

### `<plugins>` and `<pluginManagement>`

- `<build><plugins>` declares plugins configured/participating in the project build.
- `<build><pluginManagement>` sets default versions/configurations for plugins when referenced or bound to the lifecycle; it **does not automatically create a new execution** for every listed plugin.
- Child projects can inherit managed versions from a parent and override them when needed.

The example below centrally manages the compiler plugin version and then references that plugin in the build:

```xml
<build>
  <pluginManagement>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </pluginManagement>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
    </plugin>
  </plugins>
</build>
```

This is an **XML snippet placed inside `<project>`**, not a standalone POM file.

## 5. Complete POM Example: Four Numbers Appearing Together

Assume the environment runs **Maven 3.9.x**, has **JDK 17**, and uses the following `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>vn.example</groupId>
  <artifactId>version-demo</artifactId>
  <version>1.2.0-SNAPSHOT</version>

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
    </plugins>
  </build>
</project>
```

Reading the example accurately:

1. **`Maven 3.9.x`**: assumed Maven runtime version, verified with `mvn --version`; not inside this POM.
2. **`<modelVersion>4.0.0</modelVersion>`**: Maven 3–compatible POM model.
3. **`<version>1.2.0-SNAPSHOT</version>`** under `<project>`: version of artifact `vn.example:version-demo`.
4. **`<version>3.13.0</version>`** under `maven-compiler-plugin`: version of the compiler plugin.
5. **`<maven.compiler.release>17</maven.compiler.release>`**: target Java release; **not** the Maven, model, or plugin version. Requires a compatible JDK to compile Java 17.

You can create `src/main/java/vn/example/App.java`:

```java
package vn.example;

public class App {
    public static void main(String[] args) {
        System.out.println("Hello Maven");
    }
}
```

Then, in the directory containing `pom.xml`:

```bash
mvn --version
mvn package
java -cp target/version-demo-1.2.0-SNAPSHOT.jar vn.example.App
```

If the build succeeds on JDK 17 using default JAR packaging, the `java` command prints exactly:

```text
Hello Maven
```

Note: `mvn package` logs, first-time plugin/dependency downloads, and the actual Maven version string depend on the environment, so there is no single fixed stdout to copy for Maven commands.

## 6. Inspecting Effective Versions

Run these commands in the project directory:

```bash
# Version of Maven executable invoked from PATH
mvn --version

# Effective project artifact version after inheritance/interpolation
mvn help:evaluate -Dexpression=project.version -q -DforceStdout

# Effective POM after merging parent, profiles, pluginManagement...
mvn help:effective-pom -Doutput=effective-pom.xml
```

With the standalone POM from Section 5, `help:evaluate` returns `1.2.0-SNAPSHOT` (when the help plugin executes normally). Open `effective-pom.xml` to inspect actual plugin versions, especially when a project uses a parent POM, profiles, default lifecycle bindings, or `pluginManagement`. If using the Wrapper, replace `mvn` with `./mvnw` on Unix or `mvnw.cmd` on Windows in these commands.

**Caution:** `mvn --version` only reports Maven/Core and the running Java; it does not list versions of all plugins. `help:effective-pom` shows the effective POM, yet a plugin invoked directly on the CLI with full coordinates such as `org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile` can specify its own version right on the command line.

## 7. When Should Each Number Be Changed?

| Goal | Right place to change | What to verify |
| --- | --- | --- |
| Update Maven used locally / in CI | Maven installation, `PATH`, or Wrapper `distributionUrl` | `mvn --version` or `mvnw --version`, JDK version running Maven |
| Release a new artifact | `<project><version>` or project release management process | `groupId:artifactId:version`, referencing dependencies, and generated artifact filename |
| Use Maven 4–specific POM features | Migrate to Maven 4, then consider POM model `4.1.0` | Maven runtime/JDK, POM syntax, tool compatibility |
| Upgrade compiler/test/package plugin | `<plugin><version>` or managed version in `pluginManagement` | Minimum Maven/JDK requirements, behavior changes, and build output |
| Change Java language/API target | `<maven.compiler.release>` or `<configuration><release>` | Actual JDK/toolchain used, runtime compatibility on target Java |

When upgrading from Maven 3 to Maven 4, **you do not need** to bump `modelVersion` to `4.1.0` unless you are using new POM features; also check Maven Core's Java requirements and plugin compatibility. Upgrading a plugin can break an old build even if `<modelVersion>` and `<project><version>` remain unchanged.

## 8. Common Misconceptions

- **"`modelVersion` is `4.0.0`, so we are using Maven 4."** False: Maven 3 normally uses model `4.0.0`; check `mvn --version`.
- **"Changing `<project><version>` upgrades Maven."** False: it changes artifact identity, not the runtime.
- **"Compiler plugin `3.13.0` must run on Maven `3.13.0`."** False: plugins and Core have separate release tracks; check the plugin's *System Requirements*.
- **"`maven.compiler.release=17` means Maven version 17."** False: that is the target Java release.
- **"Just upgrading Maven upgrades every plugin too."** False: plugin versions may be pinned in the POM/parent; inspect the effective POM.
- **"Adding a plugin to `pluginManagement` always makes its goal run."** False: execution still depends on lifecycle bindings, `<plugins>`, and executions.
- **"Every `<version>` tag is the project version."** False: check whether it belongs to `parent`, `dependency`, `plugin`, or root `project`.
- **"Bumping `modelVersion` to `4.1.0` lets Maven 3 use new features."** False: model `4.1.0` features require Maven 4 support.

## 9. Quick Self-Check Exercise

A machine reports `Apache Maven 3.9.x` when running `mvn --version`; `pom.xml` has `<modelVersion>4.0.0</modelVersion>`, root `<version>2.1.0</version>`, and `maven-surefire-plugin` at `3.5.2`. Which four versions correspond to runtime, POM model, artifact, and plugin?

**Answer:** Maven runtime = `3.9.x`; POM model = `4.0.0`; artifact = `2.1.0`; Surefire plugin = `3.5.2`. Each number is managed independently according to its purpose.

## Official Documentation

- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — What's New in Maven 4](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/mavenwrapper.html)
- [Apache Maven — Compiler Plugin 3.13.0](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.13.0/plugin-info.html)