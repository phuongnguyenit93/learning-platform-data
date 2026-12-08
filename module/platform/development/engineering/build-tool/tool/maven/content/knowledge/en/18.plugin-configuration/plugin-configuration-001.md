# build/plugins and build/pluginManagement: Roles and Application

## 1. The Core Question: Declaring a Plugin to Run or Managing Shared Configuration?

In Maven, most of a build's work — copying resources, compiling Java, running tests, creating a JAR, checking code, packaging, and deploying — is performed by **plugin goals**. A `pom.xml` file has two important, easily confused locations:

- **`<build><plugins>`**: declares the build plugins **used in the project**, along with their configuration and `<executions>`, if any. An execution bound to a lifecycle can execute when Maven reaches the corresponding phase.
- **`<build><pluginManagement><plugins>`**: provides **default/managed versions, configuration, dependencies, and executions** for a plugin *when that plugin is used*. Placing an arbitrary plugin in `pluginManagement` **does not automatically activate its goals**.

This distinction is especially important when a project has a **parent POM** or a multi-module reactor. A company can manage the versions and policies of Compiler, Surefire, Checkstyle, JaCoCo, Shade, and others in the parent, while each module decides which plugins need to actually be applied.

**Short rule:**

> `pluginManagement` says "**if this plugin is used, use this version/configuration/execution**"; `plugins` says "**this project uses this plugin**". In addition, packaging can create **default lifecycle bindings**, so plugins such as Compiler/Jar/Surefire can still run without being explicitly written in `build/plugins`.

This default lifecycle exception is very important: you should not say "if there is no line in `<plugins>`, a plugin will never run." With `jar` packaging, Maven already binds several plugin goals to compile, test, and package.

### What will you be able to do after this lesson?

1. Correctly distinguish the roles of `build/plugins` and `build/pluginManagement`.
2. Explain **plugin, goal, execution, phase, and packaging lifecycle binding**.
3. Manage shared versions and build parameters in a parent POM without accidentally activating plugins in every module.
4. Apply a managed plugin using a minimal declaration in a child.
5. Know when Maven still runs the compiler even though the compiler only appears under `pluginManagement`.
6. Avoid duplicate goal runs, misconfigured execution IDs, or confusing plugin dependencies with project dependencies.
7. Use `help:effective-pom` and the build log to verify the actual plugin version, configuration, and execution.

## 2. Exact POM Structure

The two blocks are **siblings inside `<build>`**, not two equivalent ways of writing the same thing:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <!-- ... project metadata ... -->

    <build>
        <!-- Build plugins that the project declares to use -->
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>

        <!-- Managed versions and configurations -->
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.2.5</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

This is an **illustrative POM snippet**: it has comments in place of required elements such as `modelVersion/groupId/artifactId/version`, so it is not yet a standalone project. The nested structure is the focus.

In both locations, `<plugin>` typically accepts the following fields:

| Field | Function |
| --- | --- |
| `<groupId>` | Plugin group; for official plugins, usually `org.apache.maven.plugins` |
| `<artifactId>` | Plugin artifact name, such as `maven-compiler-plugin` |
| `<version>` | Plugin version; should be pinned for reproducible builds |
| `<configuration>` | Shared configuration at the **plugin level**; parameters must match what that goal/plugin supports |
| `<executions>` | One or more executions, with `id`/`phase`/`goals`/`configuration` |
| `<dependencies>` | Dependencies **of the plugin itself**, separate from project dependencies |
| `<inherited>` | Controls passing plugin configuration from parent to child in appropriate contexts |
| `<extensions>` | Allows the plugin to act as a build extension if needed; do not use arbitrarily |

You should declare `groupId` and `version` explicitly so others can read it easily, even though Maven has default rules for some official plugins.

## 3. Comparing `plugins` and `pluginManagement`

| Criterion | `build/plugins` | `build/pluginManagement` |
| --- | --- | --- |
| Purpose | Declares plugins used by the project | Manages version/configuration/executions when the plugin is used |
| Creates an arbitrary plugin execution by itself? | Yes, when the execution is validly bound | **No**, merely appearing in management is not enough |
| Can contain `<version>`? | Yes | Yes, commonly used to pin versions in the parent |
| Can contain `<configuration>`? | Yes | Yes, as default configuration applied when the plugin is active |
| Can contain `<executions>`? | Yes | Yes, but a managed execution only takes effect when the plugin is activated |
| Where is it usually placed? | Project POM, or parent when applying to children | Parent POM or current POM to centralize policy |
| Can a child override? | Yes, according to merge/inheritance rules | Yes, via a specific plugin declaration/configuration |
| Can both coexist? | Yes | Yes, and Maven merges the information when the plugin is used |

**Application scenario:** the parent manages `maven-antrun-plugin` with a `validate` execution to print a message. Only the module that needs that step declares `maven-antrun-plugin` under `build/plugins`; modules that do not declare the plugin will not automatically run this execution.

However, with `maven-compiler-plugin` in a `jar` project, packaging already provides the `compiler:compile` lifecycle binding. Configuration/version in `pluginManagement` **can still apply to a plugin invoked by a default binding**. That does not contradict the rule that management does not automatically add an **arbitrary execution**.

## 4. Understanding plugin → goal → execution → phase

Maven has the concept of a **lifecycle phase**, such as `validate`, `compile`, `test`, `package`, and `verify`. Plugins provide **goals**. An `execution` specifies how and when to run a goal.

Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <executions>
        <execution>
            <id>print-build-banner</id>
            <phase>validate</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="Build configuration activated"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is a **plugin snippet** to place under `build/plugins` (or `build/pluginManagement/plugins` if you only want to manage it). Read it as follows:

- The `maven-antrun-plugin` plugin provides the `run` goal.
- `<id>print-build-banner</id>` identifies the execution so Maven can merge/override when a parent and profiles are present.
- `<phase>validate</phase>` binds the execution to the `validate` phase.
- `<goals><goal>run</goal>` selects the goal to execute.
- `<configuration><target><echo .../></target>` is the configuration for the AntRun goal.
- If the execution is in **`build/plugins`**, `mvn validate` will reach the `validate` phase and can run that goal.
- If this execution is **only** in `pluginManagement` and no mechanism uses the plugin yet, `mvn validate` **does not automatically activate** AntRun.

### Simply adding a plugin to `build/plugins` does not guarantee new behavior

A plugin might not be pre-bound to a lifecycle; if you only write:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
</plugin>
```

there is no specific execution/phase/goal for Maven to know when AntRun should run. Declaring it in `build/plugins` is a **condition for configuring/using the plugin**, but for goals without an appropriate lifecycle binding, you still need `<executions>` or to invoke the goal directly.

Conversely, `maven-compiler-plugin` is already bound by `jar` packaging at `compile` and `test-compile`. Simply adding an arbitrary `compiler:compile` execution without considering the default binding can cause compilation to run **twice**.

### Plugin-level vs. execution-level configuration

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <configuration>
        <!-- shared parameters for the plugin when appropriate -->
    </configuration>
    <executions>
        <execution>
            <id>custom-validate</id>
            <phase>validate</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="Execution-specific configuration"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
```

`<configuration>` **directly under `<plugin>`** provides shared configuration; `<configuration>` **inside `<execution>`** specializes it for that execution. The effective configuration is merged according to model/plugin rules, rather than simply replacing the entire block regardless of parameters.

## 5. Default Bindings from `packaging`: A Common Cause of Misunderstanding

Maven does not require you to write every plugin in the POM for a basic `jar` build to work. Packaging provides **default lifecycle bindings**:

| Phase | Goal typically bound for `jar` packaging |
| --- | --- |
| `process-resources` | `resources:resources` |
| `compile` | `compiler:compile` |
| `process-test-resources` | `resources:testResources` |
| `test-compile` | `compiler:testCompile` |
| `test` | `surefire:test` |
| `package` | `jar:jar` |
| `install` | `install:install` |
| `deploy` | `deploy:deploy` |

Therefore, if `pom.xml` has `<packaging>jar</packaging>`, `mvn package` will execute the phases prior to `package` along with their corresponding goals, even if the POM does not declare the compiler, resources, surefire, or jar plugin in `build/plugins`.

**Standard usage:** the parent can pin:

```xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
        </plugin>
    </plugins>
</pluginManagement>
```

When a `jar` child runs the lifecycle, the compiler and jar plugins can obtain their version/configuration from plugin management. **Management does not create a different lifecycle by itself**; it configures plugins already used by packaging.

Conversely, with `pom` packaging, the default lifecycle does not bind compile/JAR goals like a `jar` project does. A root aggregator/parent POM usually uses `pom` packaging and may only manage plugins, while `jar` children perform compilation and packaging.

**Do not confuse them:** `<dependencyManagement>` manages versions/scopes of **project dependencies**; `<pluginManagement>` manages **build plugins**. Importing a BOM via `scope=import` does not bring the BOM's plugin management into the project.

## 6. Java 17 Hands-on Practice: Parent Manages, One Child Activates, One Child Does Not

This is an example that can be created in full on a machine with **JDK 17+ and Maven 3.6.3+**, using no external Java dependencies. On the first run, Maven may need to download the plugins from a repository/mirror.

### 6.1. Structure

```text
plugin-lab/
├── pom.xml
├── passive-app/
│   ├── pom.xml
│   └── src/main/java/dev/training/passive/Main.java
└── active-app/
    ├── pom.xml
    └── src/main/java/dev/training/active/Main.java
```

Goals:

- The root POM is both **parent** and **aggregator**, declaring `<modules>` and `<pluginManagement>`.
- Both children are `jar`, using the managed compiler plugin version/configuration via the default lifecycle.
- Only `active-app` declares `maven-antrun-plugin` under `<build><plugins>`.
- Root **only manages** the AntRun execution in `pluginManagement`, with no AntRun in `build/plugins`.
- Result: when running `validate`, only `active-app` has the AntRun echo log; both Java applications can still compile and run.

### 6.2. Root POM — `plugin-lab/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training</groupId>
    <artifactId>plugin-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>passive-app</module>
        <module>active-app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                    <configuration>
                        <release>${maven.compiler.release}</release>
                    </configuration>
                </plugin>

                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>

                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-antrun-plugin</artifactId>
                    <version>3.1.0</version>
                    <executions>
                        <execution>
                            <id>managed-validate-banner</id>
                            <phase>validate</phase>
                            <goals>
                                <goal>run</goal>
                            </goals>
                            <configuration>
                                <target>
                                    <echo message="MANAGED_BANNER: active-app"/>
                                </target>
                            </configuration>
                        </execution>
                    </executions>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Points to note:

1. The parent uses `<packaging>pom</packaging>` because it manages the build of multiple children; it does not produce a JAR for Java source itself.
2. `<pluginManagement>` **is not nested under `<plugins>`**, but directly under `<build>`.
3. Compiler and Jar Plugin have pinned versions in management; `jar` default lifecycle bindings can receive this configuration.
4. AntRun goal `run` has execution `managed-validate-banner` at the `validate` phase, but it is **still only a managed execution**.
5. The message `MANAGED_BANNER: active-app` is static text in the config: if another module activates AntRun with the same managed execution, it will also print that content. In this practice exercise, only `active-app` activates it.

### 6.3. Child that does not activate AntRun — `passive-app/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training</groupId>
        <artifactId>plugin-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>passive-app</artifactId>
    <packaging>jar</packaging>
</project>
```

The child **has no `<build><plugins>`** and does not declare AntRun. Yet it still has the compiler/JAR lifecycle because of `jar` packaging and receives management from the parent.

File `passive-app/src/main/java/dev/training/passive/Main.java`:

```java
package dev.training.passive;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Passive app ready");
    }
}
```

### 6.4. Child that activates AntRun — `active-app/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training</groupId>
        <artifactId>plugin-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>active-app</artifactId>
    <packaging>jar</packaging>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Notice that **`<version>`, `<executions>`, or `<configuration>` are not declared on AntRun in the child**. Maven takes these values from the `pluginManagement` inherited from the parent. This accurately illustrates the role of "managed defaults".

File `active-app/src/main/java/dev/training/active/Main.java`:

```java
package dev.training.active;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Active app ready");
    }
}
```

### 6.5. Running Maven by phase

From the `plugin-lab/` directory, run:

```bash
mvn -version
mvn -B -ntp clean verify
```

When Maven enters the `validate` phase:

- Root `plugin-lab` has `pom` packaging and only manages AntRun, so it does not print the managed banner itself.
- `passive-app` does not activate AntRun, so there is no project-requested AntRun execution.
- `active-app` declares AntRun in `build/plugins`, so the managed execution at `validate` is applied.

In the build log of `active-app`, you **expect to see a message containing**:

```text
MANAGED_BANNER: active-app
```

This is the **text content printed into the log by Ant `echo`**, not Maven's entire stdout: the terminal also includes plugin header lines, `[INFO]`, module names, and build status; log prefix formatting may vary by Maven/AntRun version.

Maven also runs the default goals of `jar` packaging such as compiler and jar packaging to produce:

```text
passive-app/target/passive-app-1.0.0.jar
active-app/target/active-app-1.0.0.jar
```

### 6.6. Running Java to confirm the projects compile

**Bash/Linux/macOS**, from `plugin-lab/`:

```bash
java -cp passive-app/target/passive-app-1.0.0.jar dev.training.passive.Main
java -cp active-app/target/active-app-1.0.0.jar dev.training.active.Main
```

**Exact stdout from the two Java programs in order of the two commands:**

```text
Passive app ready
Active app ready
```

**Windows PowerShell**:

```powershell
java -cp passive-app\target\passive-app-1.0.0.jar dev.training.passive.Main
java -cp active-app\target\active-app-1.0.0.jar dev.training.active.Main
```

Neither project configures `Main-Class` in the manifest; `java -cp ... <fully-qualified-class>` is the appropriate way. Do not assume `java -jar` works with these two JARs.

### 6.7. Testing separately to see the difference

From `plugin-lab/`:

```bash
mvn -B -ntp -pl passive-app validate
mvn -B -ntp -pl active-app validate
```

- The first command **should not** have `MANAGED_BANNER: active-app` from AntRun, because `passive-app` has not declared AntRun in `plugins`.
- The second command **should** have that message, because `active-app` activated AntRun.

If you do not see the banner in `active-app`, first check `help:effective-pom` and error logs: is the parent resolved properly, does the plugin have the `managed-validate-banner` execution configured, does the child POM actually declare AntRun, and did Maven run up to the `validate` phase?

## 7. Why Can `pluginManagement` Appear in the Effective POM Without Running?

Run from `plugin-lab/`:

```bash
mvn -f passive-app/pom.xml help:effective-pom
mvn -f active-app/pom.xml help:effective-pom
```

Compare:

- **Passive child:** the effective POM can display the parent's `pluginManagement`, including the AntRun configuration. The presence of management **does not mean AntRun will run** in the lifecycle.
- **Active child:** the effective POM has the AntRun plugin section being used with its managed configuration/executions merged; Maven has an execution bound to `validate`.
- **Both:** inherit `maven.compiler.release=17` and version management for the compiler/jar plugins; the `jar` packaging lifecycle still operates.

You can output the effective POM to a file for easier reading (place the file outside the directory to be committed if appropriate):

```bash
mvn -f passive-app/pom.xml help:effective-pom -Doutput=passive-effective-pom.xml
mvn -f active-app/pom.xml help:effective-pom -Doutput=active-effective-pom.xml
```

The `-Doutput` path is handled by the plugin relative to the invoking environment/working directory; you should not assume the file will appear in a fixed directory when invoked from another script. On Help Plugin versions that support it, `-Dverbose` can add source-origin hints for sections in the effective POM:

```bash
mvn -f active-app/pom.xml help:effective-pom -Dverbose
```

When inspecting, look for `maven-antrun-plugin`, `managed-validate-banner`, `maven-compiler-plugin`, and the versions `3.1.0` / `3.13.0`.

**Important:** the effective POM is the **effective configuration model**; it is not a log stating "this plugin ran at this moment." To know whether an execution actually ran, you must inspect the build log, output, and test/packaging results.

## 8. Parent POM and Inheritance: Managing Once for Many Modules

In an organization with many modules, the parent POM typically places plugin versions in `pluginManagement`:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

If children have `jar` packaging, Maven invokes compiler/surefire via the default lifecycle. Parent management ensures the same chosen versions and configuration are used, even when a child does not explicitly declare the plugin. For plugins **not belonging to a default binding**, the child actively declares them in `build/plugins` to receive the managed configuration.

### What if the parent has `build/plugins`?

If the parent POM declares a plugin with executions directly under `build/plugins`, that configuration **is typically inherited down to children** (unless `<inherited>false</inherited>` or other inheritance rules apply).

Example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.1.0</version>
            <executions>
                <execution>
                    <id>parent-always-run</id>
                    <phase>validate</phase>
                    <goals>
                        <goal>run</goal>
                    </goals>
                    <configuration>
                        <target>
                            <echo message="Parent build policy is active"/>
                        </target>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This is an **alternative illustrative POM snippet**; do not paste it verbatim into the practice example because it will change the comparison results. If placed in the parent's `build/plugins` without restricting inheritance, the execution can run in both children when they reach the `validate` phase. Unlike managing in `pluginManagement`, this approach is more **enforcing**.

### When to use `<inherited>false</inherited>`?

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <inherited>false</inherited>
    <!-- configuration used exclusively in the parent -->
</plugin>
```

The snippet above illustrates the inheritance-control option at the **plugin level**; `<inherited>false</inherited>` can be used to prevent passing a plugin configuration from parent to child. An `<execution>` also has an `<inherited>` option in the plugin execution model.

Do not use this option as a cure-all for every misbehaving plugin run: you need to distinguish whether you genuinely want the plugin in the parent, only want to manage its version, or only want to activate it in certain children.

### Aggregator vs. Parent

Root `plugin-lab/pom.xml` both has `<modules>` and is used by children as `<parent>`:

- `<modules>` determines which modules are included in the **reactor** when running a build from the root.
- `<parent>` determines **POM inheritance**.
- `<pluginManagement>` does not create reactor dependencies or determine build order.

A module can participate in an aggregator while inheriting from a different parent. A project can also use a parent POM published in a remote repository without participating in any reactor alongside that parent.

## 9. When a Child Overrides Managed Configuration

`pluginManagement` is a **reusable default configuration**, not an immutable law. A child can add or override fields.

Suppose the parent manages the Compiler Plugin:

```xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</pluginManagement>
```

If a child requires Java 21 and the environment actually provides the corresponding JDK/toolchain, the child can explicitly configure:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <release>21</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is only an **illustrative snippet**; do not use it with the JDK 17 example running above. Maven can take **plugin version `3.13.0` from parent management**, while the `release` parameter in the child overrides the managed value appropriately.

**Note:** `<release>21</release>` does not mean JDK 17 suddenly becomes able to produce Java 21 bytecode. Without a matching toolchain/JDK, the build will fail with an error like "release version 21 not supported".

### Merging complex configurations

Maven has rules for merging DOM configurations between parent/child or management/usage. For nested XML elements, attributes like `combine.self="override"` and `combine.children="append"` are sometimes used to control how merging behaves instead of assuming the entire config is replaced.

Illustrative example of overriding a configuration section:

```xml
<configuration combine.self="override">
    <release>17</release>
</configuration>
```

This snippet must be placed inside the proper plugin structure, not as a standalone POM. Do not use combine directives arbitrarily; read the **effective POM** and verify plugin behavior after making changes.

## 10. Execution ID: Same Name Merges, Different Name Creates Another Execution

A plugin can have multiple executions:

```xml
<executions>
    <execution>
        <id>quality-main</id>
        <phase>verify</phase>
        <goals>
            <goal>check</goal>
        </goals>
    </execution>
</executions>
```

This illustrative snippet is **only valid when the specific plugin has a `check` goal**, not a standalone runnable execution.

In inheritance:

- Executions with the **same `id`** in parent and child are merged/the child can override the appropriate fields, depending on structure and merge rules.
- Executions with **different `id`s** typically remain separate, which can cause **two goals to both run** if they are bound to the same phase.
- If `id` is omitted, Maven has a default ID mechanism; when you need to override intentionally, declare an explicit ID.

Example managed by parent:

```xml
<execution>
    <id>managed-validate-banner</id>
    <phase>validate</phase>
    <goals><goal>run</goal></goals>
    <configuration>
        <target><echo message="Parent banner"/></target>
    </configuration>
</execution>
```

A child that activates the plugin and wants to change the message of **this exact execution** can declare the **same ID**:

```xml
<execution>
    <id>managed-validate-banner</id>
    <configuration>
        <target><echo message="Child banner"/></target>
    </configuration>
</execution>
```

These two snippets are examples of **elements inside `<executions>` of the same plugin**, not for standalone use. Maven merges by ID, keeping/supplementing non-overridden fields according to effective configuration. Inspect `help:effective-pom` to confirm the actual phase/goal, because details can depend on merging and other configurations.

### Watch out for `default-compile`, `default-testCompile`, and `default-cli`

Some executions come from default lifecycle bindings, with IDs like `default-compile` or `default-testCompile`. When you need to customize a default execution specifically, you can declare that same ID in the plugin configuration. Direct CLI goal invocation also has its own execution ID mechanism such as `default-cli` or the `plugin:goal@executionId` syntax in compatible Maven versions.

**Do not** add a new `compiler:compile` execution with a different ID to `compile` when `jar` packaging already provides the compiler goal by default. Doing so can cause Maven to compile twice; adjust the configuration/ID of the existing execution or use plugin-level configuration for simple needs.

## 11. Common Real-World Configuration Patterns

### Pattern A — Manage versions in parent, activate when needed

Parent:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>example-task</id>
                        <phase>validate</phase>
                        <goals><goal>run</goal></goals>
                        <configuration>
                            <target><echo message="Task from parent"/></target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

Child that **needs** the task:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

Children that **do not need** it do not add that plugin. This design fits when only some modules run code generation, special packaging, static analysis, or deploy-specific tasks.

### Pattern B — Apply a plugin/execution to every child via the parent

Place the plugin directly under the parent's `build/plugins` (with default inheritance). Use this when a policy must run consistently in every module: for example, license checking, code quality, or verification. However, remember to evaluate the parent's `pom` packaging, because the root itself may also run the bound execution if not appropriately scoped.

**Choose Pattern B intentionally**; if a plugin does not apply to all modules, it is usually better to manage it in `pluginManagement` and let the needed modules declare it in `plugins`.

### Pattern C — Use default lifecycle plugins, manage versions in parent

Plugins like Compiler, Resources, Surefire, and Jar are invoked through the `jar` lifecycle. A `pluginManagement` section in the parent can pin versions and shared configurations without children having to redeclare them:

```xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration><release>17</release></configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
        </plugin>
    </plugins>
</pluginManagement>
```

This does **not** mean every type of automated test already has an appropriate execution: if you use Maven Failsafe for integration tests, the `integration-test`/`verify` executions still need separate configuration to actually run.

## 12. Why Not Confuse This with Dependency Management or Plugin Dependencies?

A project has two main classpaths to distinguish:

1. **Project dependencies**: libraries that the application uses to compile/test/run.
2. **Plugin dependencies**: libraries that a Maven plugin needs to execute the plugin's own goal.

For example, declaring a project dependency:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
```

does not cause the Compiler Plugin to change its own version.

Conversely, a dependency nested **inside a plugin**:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <dependencies>
        <!-- plugin-specific dependencies, if legitimately needed -->
    </dependencies>
</plugin>
```

is not equivalent to adding that dependency to the application code's classpath. The snippet above illustrates structure, not a complete plugin dependency configuration.

A project's **`<dependencyManagement>` mechanism is not guaranteed to manage a plugin's transitive dependencies**. If an error belongs to the plugin classpath, check the plugin version, plugin dependency declarations, Maven/plugin compatibility, and plugin repositories.

## 13. Distinguishing Direct Plugin Goal Invocation from Running a Lifecycle

Two commands:

```bash
mvn clean verify
mvn org.apache.maven.plugins:maven-antrun-plugin:3.1.0:run
```

do not mean the same thing:

- `mvn clean verify` runs lifecycle phases up to `verify` (and the `clean` lifecycle), including goals bound by packaging and POM executions.
- The second command **directly invokes a goal** of the AntRun Plugin. It does not automatically run all phases prior to `verify`. The goal may need appropriate configuration; when invoked directly, which execution/configuration is chosen depends on how you declare it and how Maven handles `default-cli` or execution IDs.
- To run a specific configured execution, Maven supports the `plugin:goal@executionId` syntax in compatible versions, though you need to understand the actual plugin configuration.

Example:

```bash
mvn -f active-app/pom.xml validate
mvn -f active-app/pom.xml help:effective-pom
```

In this example, the `validate` command runs the bound AntRun execution; `help:effective-pom` only **displays the model**, which is not equivalent to executing the build goals.

### Plugin prefix and version

`mvn compiler:compile` uses prefix resolution; if you want to pin the exact plugin:

```bash
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile
```

The fully qualified form avoids prefix/version ambiguity, but **still does not automatically run all lifecycle prerequisites**. Therefore, normally choose phases like `mvn compile`/`mvn test`/`mvn verify` so Maven performs the build order properly; only invoke a goal directly when you know why.

## 14. Checking Which Plugin Version Is Being Used

Useful commands:

```bash
mvn help:effective-pom
mvn help:effective-pom -Dverbose
mvn help:active-profiles
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail
```

- **Effective POM**: inspects inheritance/merge information of `build/plugins` and `pluginManagement`; sees effective versions and executions.
- **Verbose effective POM**: in supporting plugin versions, comments can help trace configuration sources from parent/profile/POM.
- **Active profiles**: profiles can add plugins or alter configuration.
- **`help:describe`**: views plugin goals/parameters; very useful when parameter names in `configuration` are unclear.

For the hands-on lab, compare the two children using:

```bash
mvn -f passive-app/pom.xml help:effective-pom
mvn -f active-app/pom.xml help:effective-pom
mvn -B -ntp -pl passive-app validate
mvn -B -ntp -pl active-app validate
```

If an execution does not seem to run, check whether it:

1. Exists only under `pluginManagement` or has the plugin already activated?
2. Has `<goals>`, and does that goal actually belong to the plugin?
3. Has a suitable `<phase>` or does the goal have a default phase binding?
4. Has the build reached that phase?
5. Has `<inherited>false</inherited>` or a profile blocked/altered the configuration?
6. Was merged/overridden by an execution `id` with the same name?
7. Are you looking at the right module and actual POM?

When needed, use `mvn -e` for stack traces or `mvn -X` to debug plugin resolution/execution. Do not post raw debug logs containing file paths, private repository URLs, or secrets in public places.

## 15. Common Errors and How to Handle Them

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Plugin declared in `pluginManagement` but does not run | Only managed; no plugin usage/binding yet | Add the plugin to `build/plugins` when needed; for custom goals, configure an execution |
| Module unexpectedly runs a plugin | Parent declared plugin/execution in `build/plugins` and it was inherited | Check parent, `inherited`, effective POM, and profiles |
| Maven Compiler still runs even though child has no `plugins` | Default lifecycle binding of `jar` packaging | This is correct behavior; use `pluginManagement` to manage version/config |
| Wrong plugin version | Version not pinned, parent override, profile, or effective management differs from expectation | Check effective POM and intentionally pin plugin version |
| `No plugin found for prefix` | Prefix/`pluginGroups`/`pluginRepositories` or metadata resolution issue | Check plugin repo/settings; try full plugin coordinates |
| `PluginResolutionException` | Plugin artifact/dependencies cannot be resolved | Check `pluginRepositories`, mirrors, permissions, and network |
| Plugin executes twice | Goal already has a default lifecycle binding, and a custom execution or different IDs were added | Inspect executions and lifecycle mapping |
| Child does not override properly | Config merge, mismatched execution ID, or parent inheritance | Use the right `id`, check effective POM and `combine.*` if needed |
| Changing `dependencyManagement` does not affect plugin | Two different mechanisms | Change `pluginManagement`/`build/plugins` |
| Module only uses Maven 17? | Confusing JDK version, compiler target, and Maven version | Check `mvn -version`, `java -version`, `release`/toolchains |
| Plugin runs when invoking goal directly but not during `verify` | Goal not bound to a phase or plugin not activated | Create an execution with appropriate `phase`/`goals` |
| Plugin configuration has no effect | Parameter placed at wrong level or unsupported by goal | Check `help:describe`/plugin docs and effective POM |

**Do not "fix" a non-running plugin by copying all of `pluginManagement` into `plugins` across every module.** That easily creates duplicate executions, unwanted lifecycle changes, and higher maintenance costs. Determine which modules need to run the plugin first.

## 16. Designing a Responsible Parent POM

A stable parent POM should usually:

1. **Pin plugin versions** in `pluginManagement` so CI/laptops do not depend on versions chosen automatically by Maven. Prefer plugin versions tested by the organization.
2. **Manage Java release/encoding** and parameters that do not differ across modules.
3. Place optional plugins in `pluginManagement`, letting children declare `build/plugins` when needed.
4. Intentionally place mandatory policies for all children in `build/plugins`, and understand the effect of inheritance.
5. Do not bind optional goals to overly early phases if they slow down or fail builds on modules that do not need them.
6. Keep **execution IDs clearly named**, allowing controlled child overrides.
7. Do not declare the same plugin twice in a single `build/plugins` list; Maven 3 may warn and Maven 4 may treat this as an error.
8. Run `help:effective-pom` and build smoke tests on both modules that use and do not use the plugin when upgrading the parent.
9. Separate dependency version policy (`dependencyManagement`/BOM) from plugin version policy (`pluginManagement`) when teams have different upgrade cycles.
10. Document which plugins actually run in each lifecycle phase and which plugins are only managed.

**Regarding security:** a plugin activated in CI can execute code and access the filesystem/network under the runner's permissions. Do not add unfamiliar plugins to `build/plugins` just to silence a warning; vet the plugin source and version, restrict CI permissions, and do not grant secrets to untrusted jobs.

## 17. Self-Check Exercises

**Exercise 1:** The parent only has:

```xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.1.0</version>
            <executions>
                <execution>
                    <id>x</id>
                    <phase>validate</phase>
                    <goals><goal>run</goal></goals>
                    <configuration>
                        <target><echo message="HELLO"/></target>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</pluginManagement>
```

A `jar` child does not have AntRun in `build/plugins`. Does running `mvn validate` automatically run AntRun?

**Answer:** No, because AntRun is only **managed** and has no default lifecycle binding for AntRun in `jar` packaging. To run this execution, declare the AntRun plugin in the child's `build/plugins` (or an equivalent usage configuration). This is a plugin management snippet, not a full POM.

**Exercise 2:** A `jar` child does not declare `maven-compiler-plugin` in `build/plugins`, but the parent's `pluginManagement` pins Compiler `3.13.0` with release `17`. Does running `mvn compile` compile Java?

**Answer:** Yes, according to the default lifecycle binding of `jar` packaging. The managed version/config is used for the compiler when Maven executes that plugin. This assumes JDK/toolchain and plugin compatibility, valid source, and successful dependency resolution.

**Exercise 3:** The parent declares an AntRun execution in `build/plugins` without setting `<inherited>false</inherited>`. The child does not declare AntRun itself. Can that plugin run in the child?

**Answer:** Yes. The parent's `build/plugins` is normally inherited, including executions per Maven model rules. Inspect the effective POM to be certain in your specific situation.

**Exercise 4:** A plugin has two executions with different `id`s, both binding the same goal to `validate`. Can the goal run twice?

**Answer:** Yes. Two distinct executions can both participate in the lifecycle. If you intend to override an execution from the parent, intentionally use the same ID and verify the effective POM.

**Exercise 5:** You want to apply JaCoCo/Checkstyle to some modules but not the entire reactor. What should you do?

**Answer:** Place the managed version/config/executions in the parent's `pluginManagement`, and let the selected children declare the plugin in `build/plugins`; or use an appropriate profile/parent if the policy differs. Do not enforce an execution in the parent's `build/plugins` and expect every child to opt out on its own.

## 18. Checklist Before Concluding a Plugin Configuration Is Correct

- [ ] Is the plugin declared in the right place: `build/plugins` or `build/pluginManagement/plugins`?
- [ ] Know whether the plugin is invoked by a **default lifecycle binding** or by a **custom execution**.
- [ ] Every important plugin has a pinned version, not relying on an arbitrary version.
- [ ] If it is an optional plugin, have the modules that need it declared the plugin in `build/plugins`?
- [ ] Does the execution have an appropriate `id`, `goals`, and `phase`?
- [ ] Is there a risk of a goal running twice due to default binding plus custom execution?
- [ ] Are plugin-level configuration and execution-level configuration placed in the right spots?
- [ ] Have parent inheritance, `<inherited>`, active profiles, and merge rules been accounted for?
- [ ] `dependencyManagement`/BOM is not confused with `pluginManagement`.
- [ ] Plugin dependencies are not confused with application classpath dependencies.
- [ ] Compared `help:effective-pom` against the build log in the right module.
- [ ] Checked `mvn -version` and Java release/toolchain when encountering compiler errors.
- [ ] Ran `mvn clean verify` and verified appropriate output/tests after changing policy.

**Remember:** `build/plugins` is where you **use build plugins** and configure desired executions; `build/pluginManagement` is where you **manage parameters that will be applied when a plugin is used**. Plugins **already bound by packaging by default** (such as Compiler for `jar`) can still execute and receive configuration from management. To know precisely what a build runs, inspect **effective POM + lifecycle mapping + build log**, not just by counting plugin lines in the POM.

## Official Apache Maven Documentation

- [POM Reference — Build, Plugins, Plugin Management](https://maven.apache.org/pom.html)
- [Guide to Configuring Plug-ins — Configuration, Executions, Inheritance](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Introduction to the Build Lifecycle — Default Bindings by Packaging](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Guide to Configuring Default Mojo Executions](https://maven.apache.org/guides/mini/guide-default-execution-ids.html)
- [Maven AntRun Plugin — Configuring Ant Tasks](https://maven.apache.org/plugins/maven-antrun-plugin/usage.html)
- [Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
