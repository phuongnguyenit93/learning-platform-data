# Reading Plugin Validation Warnings and Checking Maven Compatibility

## 1. Why Does a Build Succeed Yet Maven Emits Warnings?

Maven relies on **plugins** to compile, test, package, and execute extension steps. A plugin may still work today while using legacy Maven APIs, declaring plugin dependencies with improper scopes, invoking a deprecated goal, or receiving configuration parameters that are no longer recommended. These issues may not fail the build immediately, yet they **increase risk when upgrading Maven, Java, or the plugins themselves**.

Starting with Maven **3.9.x**, Maven includes a **Plugin Validation** mechanism to detect potential problems in plugins and how a project configures them. Maven 4 continues using this mechanism during ecosystem upgrades.

In the logs, you may see a summary line like:

~~~text
[WARNING] Plugin validation issues were detected in ... plugin(s)
~~~

The `...` above is an **illustrative placeholder**, not a fixed plugin count. Warnings can appear as goals execute or at the end of the build, depending on the Maven version and reporting mode.

**Key takeaways:**

- **`BUILD SUCCESS` + plugin validation warning** means the current build completed, yet Maven detected risks that warrant review; it **does not prove plugins are fully compatible with future Maven versions**.
- **`BUILD FAILURE`** requires reading the first error root cause: the plugin may fail to run, Maven/Java versions may be insufficient, the POM may be invalid, or a dependency/network error occurred. Do not assume every failure stems from Plugin Validation.
- **Seeing no warnings** also does not guarantee all plugins are compatible; Maven only checks issues recognized by the current version's validation rules at the active reporting level.

This lesson focuses on **reading warnings accurately**, identifying **who can fix them**, inspecting **which plugins are actually running**, comparing **Maven/JDK requirements**, and establishing a verification workflow before upgrading from Maven 3 to Maven 4.

## 2. Distinguishing Goal, Plugin, Maven Core, and Plugin Validation

| Concept | Role | Example |
| --- | --- | --- |
| **Maven Core** | Engine that reads POMs, resolves project models, lifecycles, plugins, and repositories. | Maven 3.9.x, Maven 3.10.x, or Maven 4.x as installed. |
| **Maven Plugin** | Artifact supplying goals to perform build work. | `maven-compiler-plugin`, `maven-surefire-plugin`. |
| **Plugin goal (Mojo)** | Specific task provided by a plugin. | `compiler:compile`, `surefire:test`. |
| **Plugin parameter** | Property used to configure a goal. | `release` on Compiler Plugin. |
| **Plugin descriptor** | Plugin metadata regarding goals, parameters, runtime requirements... | Usually inside `META-INF/maven/plugin.xml` of the plugin JAR. |
| **Plugin Validation** | Mechanism checking configuration issues and how plugins use Maven APIs. | Warning that a plugin uses deprecated APIs. |
| **POM/model validation** | Checks validity of the project model. | Duplicate plugin declaration in `build/plugins`. |

**Plugin Validation and POM/model validation are not synonymous.** A message like `build.plugins.plugin.(groupId:artifactId) must be unique` concerns POM structure; a message that a plugin uses deprecated Maven APIs concerns how the plugin was built. Newer Maven releases may tighten **model validation**, whereas `maven.plugin.validation` primarily controls **Plugin Validation reporting**.

Also do not confuse **plugin dependencies** with **project dependencies**. A plugin has its own classloader and dependency set. Adding a library to `project/dependencyManagement` **does not automatically fix an incorrectly scoped internal dependency of a Maven plugin**.

## 3. Two Groups of Plugin Validation Warnings: Internal and External

Per official Apache Maven documentation, Plugin Validation classifies issues by **where they can be fixed**.

### 3.1. Internal: Fixable in Project Configuration

**Internal issues (project-local)** relate to how **the project's POM uses a plugin**, such as:

- Invoking a **goal marked deprecated**.
- Configuring a **deprecated plugin parameter**.
- Attempting to set a value for a **read-only plugin parameter**.
- Using a configuration style incompatible with the goal's metadata/contract.

Project maintainers can usually address these by **editing `pom.xml`**, switching the goal/parameter to the option recommended in plugin documentation, or upgrading the plugin and updating its configuration accordingly.

A **schematic** log example:

~~~text
[WARNING] ... deprecated plugin goal/parameter ...
[WARNING] ... read-only plugin parameter ...
~~~

Specific goal or parameter names are omitted above to avoid wrongly labeling an actual parameter deprecated; **read the verbatim warning for the plugin you are using**. For deprecated parameter warnings, the first step is checking **goal documentation for the exact plugin version**, rather than deleting parameters by guesswork.

### 3.2. External: Issues Inside the Plugin Itself

**External issues** are problems Maven detects **in the plugin implementation or plugin metadata**, for example:

- The plugin uses **older, deprecated Maven APIs** incompatible with Maven 4's direction.
- The plugin declares a dependency on a Maven Core artifact with an improper scope; for plugin authors, Maven Core APIs must use the proper scope, typically **`provided`**.
- The plugin relies on legacy mechanisms that Maven 4 may remove.

These are **not errors an end user can fix merely by changing a project property**. Typical resolution steps:

1. Identify the **`groupId:artifactId:version`** of the warned plugin.
2. Check for a newer plugin version compatible with your **current Maven/JDK**.
3. Upgrade the plugin version and re-run tests.
4. If the latest compatible version still triggers warnings, file an issue with minimal logs, Maven/JDK versions, and reproduction steps for **the plugin maintainers**.
5. When developing internal plugins, fix the plugin code/descriptor/dependencies per Maven plugin development APIs and guides.

**Never "fix" an external issue by changing application dependency scopes or randomly deleting the repository.** Those are two separate scopes.

### Responsibility Table

| Signal | Primary group | Who usually fixes it? | Resolution direction |
| --- | --- | --- | --- |
| Deprecated goal/parameter used by POM | **Internal** | Project team | Update configuration/goal per plugin docs. |
| POM sets a read-only plugin parameter | **Internal** | Project team | Remove non-compliant config and use supported inputs. |
| Plugin uses deprecated Maven APIs | **External** | Plugin author | Upgrade plugin or release a fixed plugin. |
| Plugin scopes Maven Core dependencies wrongly | **External** | Plugin author | Fix the **plugin's** POM and release a new version. |
| POM declares duplicate `groupId:artifactId` plugin | **POM/model validation** | Project team | Merge into a single plugin declaration. |
| Plugin requires higher Maven/JDK than running | **Compatibility/prerequisite** | Project team or build admins | Choose compatible version or perform controlled Maven/JDK upgrade. |
| Cannot download plugin from repository | **Resolution/network** | Project team/infra | Check repository, mirrors, credentials, artifact. |

Not every warning containing the word `plugin` is Plugin Validation. Read **the full message line**, issue category, and when it occurs.

## 4. Adjusting Verbosity with `maven.plugin.validation`

Apache Maven documents the `maven.plugin.validation` user property with **five modes**. Values are case-insensitive.

| Value | Display behavior |
| --- | --- |
| **`NONE`** | No Plugin Validation reporting. Only hides notices; **does not fix issues**. |
| **`INLINE`** | **Default in current Maven guidance:** reports Internal issues where they happen; does not list full External issues by default. |
| **`BRIEF`** | Reports Internal issues inline and lists plugins with External issues at the end of the build. |
| **`SUMMARY`** | Lists plugins with Internal/External issues at the end of the build. |
| **`VERBOSE`** | Reports detailed Internal and External issues at the end of the build. |

When investigating or preparing a Maven upgrade, **`VERBOSE` is usually most useful** because a Maven release defaulting to `INLINE` may hide risks inside plugin code.

~~~bash
mvn --version
mvn -B -ntp -Dmaven.plugin.validation=VERBOSE clean verify
~~~

The command runs a normal build up to `verify`, while asking Maven to output a detailed validation report. **It does not turn warnings into errors automatically.** Do not assume a build failed solely because the log contains `WARNING`, unless the pipeline enforces a dedicated policy.

Other usages:

~~~bash
mvn -B -ntp -Dmaven.plugin.validation=BRIEF verify
mvn -B -ntp -Dmaven.plugin.validation=SUMMARY verify
mvn -B -ntp -Dmaven.plugin.validation=INLINE verify
~~~

**Do not put this property inside `<properties>` of `pom.xml` expecting Maven Core to apply it.** Maven docs specify it as a user/CLI-oriented property; you can add arguments via **`.mvn/maven.config`** to standardize project invocations.

Example standalone **`.mvn/maven.config`** file contents:

~~~text
-Dmaven.plugin.validation=VERBOSE
~~~

In modern Maven, each line of `.mvn/maven.config` is an argument. This file causes Maven commands for the project to request `VERBOSE` mode when using that root config. Because it can produce long logs that vary across Maven versions, consider using it only in compatibility-check jobs or temporarily while debugging.

### Should You Use `NONE` to "Clean Up Logs"?

~~~bash
mvn -Dmaven.plugin.validation=NONE verify
~~~

This syntax **only hides validation reports**. It does not migrate old plugins to new Maven APIs, change the JDK, fix build errors, or **verify Maven 4 compatibility**. Use `NONE` only as a short-term operational decision once issues are logged; by default, prioritize fixing the root cause.

### Excluding Only a Known Plugin from Validation

Maven provides property `maven.plugin.validation.excludes` to exclude a specifically identified plugin by **`groupId:artifactId:version`**:

~~~bash
mvn -B -ntp "-Dmaven.plugin.validation.excludes=vn.example:legacy-build-plugin:1.0.0" verify
~~~

The coordinates `vn.example:legacy-build-plugin:1.0.0` are **illustrative only**, not claiming this plugin exists. The exclude mechanism is an **exception for validation reporting**, not a way to skip the plugin in the lifecycle or suppress other warnings. If genuinely used, scope it to the exact version, document the reason, review date, and remediation plan; never use broad wildcards casually.

## 5. Reading Logs in the Right Order

When seeing warnings, do not immediately swap all plugin versions. Read in this order:

**Step 1 — actual tool versions running:**

~~~bash
mvn --version
java -version
~~~

`mvn --version` reports the Maven version and the Java runtime Maven uses. **The Java running Maven may differ from the Java found in another shell/IDE**, especially when multiple JDKs are installed or CI uses toolchains.

**Step 2 — distinguish warnings from build-stopping errors:**

~~~text
[WARNING] ...
[INFO] BUILD SUCCESS
~~~

or:

~~~text
[ERROR] ...
[INFO] BUILD FAILURE
~~~

These are only **abbreviated log shapes**. Build success does not erase risks; build failure is not automatically caused by Plugin Validation. If a build fails, read the **root cause** preceding `BUILD FAILURE`, not just the final line.

**Step 3 — identify the exact plugin named:** record **groupId, artifactId, version, goal, and execution ID** if provided by the log. For example, a goal line may look like:

~~~text
--- compiler:3.13.0:compile (default-compile) @ plugin-compat-demo ---
~~~

This line illustrates goal identification format, not a validation message, and does not guarantee your Maven version formats logs identically.

**Step 4 — classify the group:** warnings about POM goals/parameters are Internal; warnings about deprecated Maven APIs in the plugin are External; duplicate plugins are likely model validation.

**Step 5 — pick the appropriate fix:** update POM for Internal/model issues, upgrade or report to plugin authors for External issues, and inspect Maven/JDK requirements for version incompatibility signs.

**Step 6 — re-run the build and compare:** note which warnings disappeared, whether new warnings appeared, what plugin versions changed, and which tests actually ran.

### A Warning Can Come from an Indirect Plugin

Not every plugin appearing in a build was explicitly written by you in `build/plugins`. `jar`/`war` packaging, parent POMs, profiles, and lifecycle mappings can cause Maven to invoke default plugins. When a warning mentions an unfamiliar plugin, do not claim an application library "secretly invoked it"; inspect the **effective POM**, lifecycle/packaging, and goal logs.

## 6. Verifying the Exact Plugin Version Being Used

A Maven project can determine plugin versions in multiple places:

- `build/plugins/plugin/version` in the module itself.
- `build/pluginManagement/plugins` from the current POM or parent.
- Configurations introduced by active profiles.
- Bindings and version management from Maven Super POM or core for the running version.
- Direct goal invocation via plugin prefix or full coordinates.

**Pin versions of critical plugins** in the project/parent so you do not implicitly depend on Maven shifting default plugin versions.

### Viewing the Effective POM

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
mvn help:active-profiles
~~~

Inspect `build/plugins` and `build/pluginManagement`, along with merged `executions`, `configuration`, and `version`. **A plugin appearing only in `pluginManagement` does not prove its goal ran**; plugin management primarily sets versions/configurations when the plugin is used via binding/declaration.

In multi-module projects, check **the module actually running the goal**. A parent with `pom` packaging has different lifecycle bindings from a `jar` module; the parent's logs do not represent plugins inside every child.

### Using Help Plugin to Inspect Goals/Parameters

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0 -Dgoal=compile -Ddetail
~~~

Help Plugin describes the goal of **the exact specified plugin/version**: its purpose, parameters, defaults, and read-only/deprecated metadata if published by the plugin. This helps confirm whether the POM uses valid parameter and goal names.

**Limitations:** `help:describe` does not replace full Plugin Validation reports, does not test plugin code across Maven releases, and may need to download the plugin from a repository. Plugin HTML documentation, release notes, and plugin source code remain essential references for complex warnings.

### Direct Goal Invocation Differs from the Build Lifecycle

~~~bash
mvn compiler:compile
~~~

is not fully equivalent to:

~~~bash
mvn compile
~~~

The first invokes a goal directly, and prefix/version resolution may influence which plugin runs. The second traverses the lifecycle up to `compile` and runs bound goals. When investigating a warning seen in CI, **re-run the exact command line, phase, and profiles that produced the warning**, rather than substituting a command that only looks similar.

## 7. Checking Compatibility Across Multiple Axes

A plugin runs properly only when **the full set of environment and API conditions** aligns. Do not compare just a single version number.

| Axis | What to verify | Example failure |
| --- | --- | --- |
| **Maven runtime** | What minimum Maven version does the plugin require? | New plugin requires Maven 4, CI still runs Maven 3. |
| **Java running Maven** | What minimum JDK does the plugin require? | Plugin compiled with Java 17 yet Maven runs on JDK 11. |
| **Project Java target** | Which `maven.compiler.release` and toolchain? | JDK running Maven does not support `--release 21`. |
| **Maven API compatibility** | Does the plugin use deprecated/removed APIs? | External warning in Plugin Validation; Maven 4 removes old APIs. |
| **Plugin descriptor** | Are goals, parameters, and required Maven/Java versions valid? | Goal not found or parameter deprecated/read-only. |
| **Plugin dependencies** | Does the plugin scope Maven Core dependencies properly? | External issue or classloader conflict. |
| **Project POM/model** | Duplicate plugins, valid goal/parameter config? | Newer Maven is stricter and rejects the model. |
| **Extensions and toolchains** | Build extensions compatible with new Maven; JDK toolchain exists? | Extension loads yet fails to initialize; required toolchain missing. |

### Maven's Java Runtime vs. the Application's Java Release

In the POM:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

This is a **configuration snippet**, meaning Maven Compiler Plugin compiles sources targeting Java 17 when a suitable compiler is available. It **does not** automatically make the Maven process run on JDK 17 or guarantee all plugins run on every JDK.

If `mvn --version` shows Maven running on Java 11 while a new plugin requires Java 17, setting `maven.compiler.release=17` **will not satisfy the Java requirement to execute that plugin**. You must pick a suitable JDK to run Maven or a plugin version supporting the current Java. Maven Toolchains can supply another JDK to certain plugin tasks, yet it does not switch Maven's own JVM and cannot fix every plugin prerequisite.

### Checking the System Requirements Table for the Exact Plugin Version

Official documentation pages for Apache Maven plugins usually include **Plugin Info → System Requirements**, listing minimum Maven/JDK requirements and requirement history per release.

For example, **Maven Compiler Plugin** documentation notes that versions **3.13.0–3.16.0** require at least Maven **3.6.3** and JDK **8** to run the plugin, whereas the **4.x beta** branch requires Maven 4 RC and Java 17. Those are **requirements of the plugin itself**, not implying a Java 17 project can compile with JDK 8 or that every 4.x plugin works on Maven 3.

Thus, when choosing a plugin version:

1. Identify the plugin version used in logs/effective POM.
2. Open the **documentation page for that exact branch/version** of the plugin.
3. Read minimum **Maven** and **JDK** requirements.
4. Compare against `mvn --version` locally **and in CI**.
5. Read release notes when changing major plugin versions, as goal/parameter behavior can change.
6. Build/test on the real target environment.

**Do not blindly upgrade a plugin to the latest version while ignoring System Requirements.** Having the same plugin name does not mean every major version is compatible with older Maven releases.

## 8. Runnable Java 17 Example: Using Pinned Plugin Versions and Verifying

This example intentionally uses **explicit plugin versions** and a simple Java class. It lets you practice verification commands **without fabricating fake warnings**: on compatible Maven versions with clean plugins, there may be **zero Plugin Validation warnings**, which is a normal result.

Requirements: JDK 17+, Maven 3.9.x or a Maven release compatible with the chosen plugins, and ability to download JUnit and Maven plugins from configured repositories.

Structure:

~~~text
plugin-compat-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/plugincheck/Main.java
    └── test/java/vn/example/plugincheck/MainTest.java
~~~

### 8.1. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>plugin-compat-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>check-maven-and-java-runtime</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9,)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Explanation:

- Compiler Plugin `3.13.0` uses `maven.compiler.release=17`; the running Maven still needs a suitable JDK/Toolchain to compile Java 17.
- Surefire `3.2.5` runs JUnit Jupiter at `test`; JAR Plugin `3.4.2` builds a plain JAR.
- Enforcer `3.6.3` binds the `enforce` goal to `validate`; **`requireMavenVersion`** and **`requireJavaVersion`** reject the build if the environment is below Maven 3.9+ or Java 17+.
- Those two Enforcer rules are **project-declared environment policy checks**, **not Maven Core Plugin Validation**. They intentionally trigger `BUILD FAILURE`, whereas Plugin Validation may emit only WARNINGs.
- These are pinned illustrative versions for reproducibility, **not claiming to be the latest** when the reader practices.

### 8.2. `src/main/java/vn/example/plugincheck/Main.java`

~~~java
package vn.example.plugincheck;

public final class Main {
    private Main() {
    }

    public static int add(int a, int b) {
        return a + b;
    }

    public static void main(String[] args) {
        System.out.println("Plugin compatibility OK: " + add(2, 3));
    }
}
~~~

### 8.3. `src/test/java/vn/example/plugincheck/MainTest.java`

~~~java
package vn.example.plugincheck;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, Main.add(2, 3));
    }
}
~~~

### 8.4. Build, Validation, and Reliable stdout

From `plugin-compat-demo`:

~~~bash
mvn --version
mvn -B -ntp -Dmaven.plugin.validation=VERBOSE clean verify
java -cp target/classes vn.example.plugincheck.Main
~~~

When Maven/JDK/plugins/repositories match and tests pass, the build produces compiled classes and Surefire reports; the **exact stdout of the final Java command alone** is:

~~~text
Plugin compatibility OK: 5
~~~

Maven compile/test/build **does not invoke `Main.main` automatically**; the final Java command prints that line. Running from `target/classes` needs no JUnit at runtime since `Main` uses only JDK APIs.

If Plugin Validation finds no issues across invoked plugins, no validation warning may appear. **Do not manufacture a fake warning to "finish the lesson"**: the goal is knowing how to read real warnings when environments/plugins need fixing.

### 8.5. Verifying the Active Goal

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0 -Dgoal=compile -Ddetail
~~~

Compare plugin versions in the effective POM with actual goal lines in the build. If placing the sample POM under another parent, versions/configurations may merge per inheritance/management rules, so inspect results at the running module.

## 9. Faulty Configuration Example: Duplicate Plugin Declarations

Plugin Validation is not the only warning category that matters when upgrading Maven. **POM model validation** can also report duplicate plugin declarations.

Suppose a project's `build/plugins` has **two blocks with the same groupId/artifactId**:

~~~xml
<plugins>
    <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
    </plugin>
    <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <configuration>
            <release>17</release>
        </configuration>
    </plugin>
</plugins>
~~~

This is an **intentionally faulty snippet**; **do not use it to replace the working POM in Section 8**. Maven 3.9.x may warn about duplicate plugins; newer releases can reject the model or treat it as a fatal error. Notably, **Maven 3.10.0** release notes describe tightening POM validation so certain earlier warnings become failures.

Fix by **merging**:

~~~xml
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
~~~

Lessons to learn:

- **Each plugin should have only one entry per `groupId:artifactId`** within the same `build/plugins` list.
- You can have **multiple executions** inside the same plugin entry with distinct execution IDs, instead of creating duplicate plugin entries.
- Understand POM inheritance when both parent and child configure a plugin; Maven has valid cross-POM merging rules. That is **different** from declaring two duplicate entries in the same list.
- Never use `maven.plugin.validation=NONE` to "fix" duplicate POM entries: suppressing plugin validation **does not fix the POM model**.

## 10. How to Handle Warnings Coming from the Plugin Itself

Suppose a `VERBOSE` report flags a plugin using deprecated Maven APIs. An effective sequence:

1. **Identify the plugin**: full coordinates, Maven/JDK versions, executing goal, warning log.
2. **Look for a fixed plugin version** compatible with current Maven. Read release notes, changelogs, and the compatibility table of **that exact version**.
3. **Upgrade the version cleanly**: pin it in the POM/parent and re-run tests. Avoid changing Maven/JDK/all plugin versions simultaneously, which makes it hard to tell what fixed the issue.
4. **If the warning persists** on the latest compatible release, file an issue with maintainers: provide a minimal reproducer, redacted logs, Maven/JDK versions, and expected behavior.
5. **If the plugin is unmaintained**, consider replacing it with a maintained plugin, or deferring a major Maven upgrade if the risk is unacceptable.
6. **Only when you understand and accept the risk**, consider `maven.plugin.validation.excludes` as a reporting exception. Excluding does not guarantee the plugin keeps working once Maven removes the old API.

### If You Are a Maven Plugin Author

For internally developed plugins, address the issue from the **plugin project**, not the consuming application's POM:

- Use Maven Plugin Tools / Maven Plugin Plugin to generate descriptors with valid goals, parameters, defaults, and metadata.
- Do not rely on deprecated Maven Core APIs when a supported public replacement exists.
- Maven Core artifacts/APIs in the plugin POM should use the appropriate scope, typically `provided`, avoiding pulling conflicting Maven Core copies into the plugin classloader.
- Audit plugin source annotations, injection, thread safety, and compatibility requirements.
- Run integration tests against all claimed Maven versions; check especially for legacy Maven 2 mechanisms removed in Maven 4, such as outdated dependency injection.
- Publish clear release notes and **System Requirements** so users know minimum Maven/JDK versions.

Maven 4 docs recommend JSR-330 instead of older dependency injection mechanisms removed in Maven 4. Plugins built on removed APIs can escalate from early warnings into runtime errors upon upgrade.

## 11. Maven 3.9.x, Maven 3.10.x, and Maven 4: Upgrade Notes

### Maven 3.9.x: Observing and Classifying Warnings

Maven 3.9.x added many plugin checks, with default display behavior tuned across minor releases. Per Maven 3.9.3 release notes, default mode reverted to **inline** reporting, focusing on project configuration issues; External issues are not printed in full by default.

Therefore, to assess upgrade risk, **do not simply run `mvn verify` and see few warnings**. Run **`-Dmaven.plugin.validation=VERBOSE`** and read both Internal and External sections.

### Maven 3.10.x: Stricter POM Validation

In Maven 3.10.0 release notes, Maven describes stricter POM checks: POMs containing **duplicate plugin entries, duplicate dependency entries, or invalid repository IDs** can fail instead of only emitting warnings as in some 3.9.x releases.

**That is POM/model validation**, not to be confused with plugin implementation warnings. When a project passes on Maven 3.9 yet fails on 3.10, inspect model/duplicate/coordinate errors first before looking at Plugin Validation. Never disable validation long-term when the POM model is genuinely invalid.

### Maven 4: Preparing with a Verified Build

Maven 4 introduces major API and lifecycle/model changes; older Maven 2-era plugins or plugins using removed injection mechanisms may fail to run. Maven guides recommend:

1. **Prepare**: stabilize the build on a supported Maven 3 release; upgrade plugins to the latest Maven 3-compatible versions; resolve warnings.
2. **Test in parallel**: build with Maven 4 RC and required JDK (modern Maven 4 builds use Java 17+); track plugin-specific issues.
3. **Cut over officially** only after CI, plugin executions, tests, packaging, and deployment are verified, then adopt new Maven 4 capabilities.

**Do not automatically upgrade plugins to 4.x branches before upgrading Maven Core**: many 4.x major plugin releases require Maven 4 RC and Java 17. A project running Maven 3 needs Maven 3-compatible plugin versions, even if 4.x plugins offer newer features.

### Recommended Verification Matrix

| Environment | Objective |
| --- | --- |
| Team's current Maven 3.x + JDK 17 | Maintain working operational baseline. |
| Target Maven 3.x upgrade + JDK 17 | Catch stricter POM/model validation and plugin/runtime differences. |
| Team-selected Maven 4 RC + JDK 17+ | Surface API/plugin/goal/config risks before deciding to migrate. |
| Other JDKs supported by product (if any) | Verify plugin runtime requirements and bytecode/tests match. |

**Never assume the latest Maven or plugin version from memory.** Verify exact versions from `mvn --version`, Apache Maven Releases, and release notes at upgrade time, and record them in CI results.

## 12. CI: Checking Compatibility Without Hiding Failures

A verification CI job can run:

~~~bash
mvn -B -ntp -Dmaven.plugin.validation=VERBOSE clean verify
~~~

If the repo includes Maven Wrapper, use the wrapper to lock Maven Core:

~~~bash
./mvnw -B -ntp -Dmaven.plugin.validation=VERBOSE clean verify
~~~

Windows PowerShell:

~~~powershell
.\mvnw.cmd -B -ntp -Dmaven.plugin.validation=VERBOSE clean verify
~~~

**Helpful CI practices:**

- Store logs/build scans per security policy; pinpoint exact Plugin Validation issues rather than merely counting `[WARNING]` strings.
- Use Maven Wrapper / Maven version policy so local and CI never silently run different Maven versions.
- Pin plugin versions, yet **update periodically with testing** instead of leaving old plugins frozen indefinitely.
- Run both `mvn test`/`verify` and packaging steps if warned plugins operate in later phases.
- In multi-module projects, cover all modules/packagings (`jar`, `war`, `pom`) and profiles used in CI; a build running only `validate` may never invoke plugins needing verification.
- Some warnings appear only when the plugin **executes**; run the real pipeline's lifecycles, profiles, and goals.
- Evaluate **Maven 4 `--fail-on-severity`** in supported environments if the team wants to fail builds by severity level; that is a log-handling policy, **not a substitute for fixing root causes**.
- If a new warning carries high risk, pause major Maven/plugin upgrades until an action owner and remediation plan are assigned.

### Do Not Treat Every WARNING as the Same Failure

Maven logs can contain warnings from the compiler, tests, resolver, checksums, POM model, or Plugin Validation. A pipeline grepping naively for `WARNING` invites false positives or misses other issues. Group warnings by **source, warning type, and severity**, and incorporate them into your team's quality policy.

If Plugin Validation warnings appear alongside `BUILD SUCCESS`, track them on a technical remediation list; whether to block a release depends on risk and policy, rather than assuming Maven failed the build itself.

## 13. Common Error Table and How to Read Them

| Symptom | Issue type | What to check |
| --- | --- | --- |
| `Plugin validation issues were detected` | Plugin Validation | Enable `VERBOSE`; see whether plugin/issue is Internal or External. |
| Deprecated plugin goal/parameter | Internal | Check documentation and switch to supported goal/parameter. |
| Read-only plugin parameter | Internal | Remove config violating metadata; find valid property placement. |
| Plugin uses deprecated Maven APIs | External | Update to compatible plugin; if persistent, report to maintainer. |
| Plugin dependency on Maven Core with inappropriate scope | External | Plugin author fixes plugin POM/dependencies; user upgrades plugin. |
| Duplicate declaration of plugin | POM/model validation | Merge duplicate plugin entries; do not treat as plugin code warning. |
| `requires Maven version ...` | Runtime prerequisites | Check plugin System Requirements and active Maven; pick compatible version. |
| `UnsupportedClassVersionError` | Java runtime/bytecode | Check JDK running Maven and plugin bytecode; update JDK or plugin. |
| `release version 21 not supported` | Java compiler/toolchain | Actual JDK compiling must support `--release 21`; check toolchain. |
| `No plugin found for prefix ...` | Plugin prefix resolution | Check prefix spelling, plugin groups, plugin repositories, and metadata. |
| `PluginResolutionException` | Repository/resolution | Check plugin artifact/version, mirrors, credentials, network. |
| `MojoExecutionException`/`MojoFailureException` | Plugin goal runtime | Read root cause; do not assume Plugin Validation caused it. |
| Warning occurs only on CI | Environment mismatch | Compare Maven/JDK, profiles, settings, plugin versions, effective POM. |
| External warning absent in default mode | Display verbosity | Pass `-Dmaven.plugin.validation=VERBOSE`. |
| Build still fails with `NONE` enabled | Real failure unrelated to reporting | Read ERROR root cause; inspect plugin/POM/prerequisites. |

**Diagnose by evidence:** record exact warning lines, goal/execution, plugin coordinates, and active Maven/JDK; **never "fix" issues by wiping the entire cache or deleting dependencies at random**.

## 14. When Deeper Logs Are Needed

If `VERBOSE` still leaves unclear which dependency/API/goal failed:

~~~bash
mvn -X -B -ntp clean verify
~~~

`-X` enables debug logging, helping trace plugin realms/classloaders, parameters, repositories, and error details. **Never share raw logs publicly**: internal paths, repository URLs, user configurations, or sensitive data can appear.

Combine with:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
mvn help:active-profiles
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0 -Dgoal=compile -Ddetail
~~~

With Maven Wrapper, substitute the appropriate wrapper script. When suspecting a plugin came from a parent, the effective POM and execution logs provide concrete evidence. For internal organization plugins, also inspect the plugin descriptor and test in a minimal reproducer project.

**Do not edit `effective-pom.xml`**: it is Help Plugin output for inspecting the model, not a source POM. To apply fixes, locate the right `pom.xml` of the module/parent/profile managing the plugin.

## 15. End-to-End Workflow from Warning to Resolution

A review workflow can include:

1. **Capture**: copy the exact warning (redacting sensitive data), Maven version, JDK version, OS/CI, plugin coordinates, goal, and phase.
2. **Classify**: Internal, External, POM/model validation, prerequisite error, or unrelated warning.
3. **Assign owner**: application team fixes Internal/POM; plugin maintainer fixes External; build platform team handles Maven/JDK or CI policy.
4. **Cross-check plugin docs**: System Requirements for exact version, goal/parameter metadata, and release notes.
5. **Apply smallest sufficient fix**: update POM, upgrade the specific plugin, or adjust Maven/JDK; avoid upgrading everything at once.
6. **Verify**: run the same command with `VERBOSE`, confirm the warning vanished or is accounted for, and confirm tests/packaging/app remain valid.
7. **Run version matrix** if targeting a major Maven/JDK upgrade.
8. **Review exclusions/suppression**: if `NONE` or `excludes` were used, set an expiry and removal plan.
9. **Record conclusion**: fixed version, CI results, remaining warnings, and accepted risks if any.

A warning can be scheduled for remediation if the plugin still runs properly and the team is not migrating Maven majors yet. However, **never treat warnings as permanently harmless**: Plugin Validation exists to warn early about behaviors that may break in future Maven versions.

## 16. Misconceptions to Avoid

**"`BUILD SUCCESS` means zero compatibility issues."** False: plugin validation can emit warnings even while the current build completes.

**"Every `[WARNING]` in Maven is Plugin Validation."** False: there are POM validation, compiler warnings, metadata/repository warnings, and many other sources.

**"A plugin validation warning means the plugin will definitely crash in Maven 4."** False: warnings indicate risks detected by validation checks, not an exhaustive test across every version.

**"No warnings in `INLINE` means no External issues."** False: default `INLINE` mode does not print full External issues.

**"Enabling `VERBOSE` fails the build if warnings exist."** False: `VERBOSE` is **reporting verbosity**, not a fail-on-warning policy.

**"Setting `maven.plugin.validation=NONE` in the POM fixes the error."** False: validation control is not a supported POM property, and `NONE` only hides display.

**"Adding a dependency to the app's `dependencyManagement` fixes a Maven plugin scoping Maven Core wrongly."** False: that is a plugin implementation issue.

**"`maven.compiler.release=17` makes Maven run on JDK 17."** False: check `mvn --version` and toolchains.

**"Upgrading a plugin to the highest number is always best."** False: major plugin releases may require newer Maven/JDK versions.

**"Duplicate plugin declaration is just a harmless warning."** False: newer POM model validation can turn it into a build-breaking error; merge duplicate entries.

**"If a plugin isn't declared in the POM, Maven doesn't use it."** False: packaging/lifecycle bindings or parents can bring plugins into the build.

**"One `mvn validate` run tests every plugin."** False: plugins used only in `test`/`package`/`verify` may not execute yet.

## 17. Self-Check Exercises

**Exercise 1 — Baseline.** Set up the Section 8 project, run `mvn -B -ntp -Dmaven.plugin.validation=VERBOSE clean verify` and `java -cp target/classes vn.example.plugincheck.Main`. Confirm program stdout is **Plugin compatibility OK: 5**.

**Exercise 2 — Inspect plugin version.** Run `help:effective-pom` and `help:describe` for Compiler Plugin, confirm version `3.13.0`, and read parameters of the `compile` goal.

**Exercise 3 — Classify warnings.** Given a hypothetical log with two warnings—"deprecated goal" and "plugin uses deprecated Maven API"—identify which the project team fixes via the POM and which the plugin maintainer must fix upstream.

**Exercise 4 — Log levels.** Compare `INLINE`, `BRIEF`, and `VERBOSE` in a project whose plugins actually emit warnings. Explain why zero warnings in default mode does not prove all plugins are clean.

**Exercise 5 — Check Java.** Compare `java -version`, `mvn --version`, and `maven.compiler.release`. Explain a scenario where Java target 17 does not mean Maven runs on JDK 17.

**Exercise 6 — Duplicate plugin.** In a **backed-up** test project, intentionally declare Compiler Plugin twice in the same `build/plugins`, observe the warning/error depending on Maven version, then merge back into a single entry; never do this on a production branch.

**Exercise 7 — Maven 4.** Use a CI matrix with stable Maven 3 and a chosen Maven 4 RC, pinning branch-appropriate plugin versions; log all Internal/External issues before deciding on an official upgrade.

### Summary

**Read plugin validation through three questions:** (1) Which Maven/Java/plugin versions are running? (2) Does the issue belong to **project configuration (Internal)** or **the plugin itself (External)**? (3) Should the fix go in the POM, a plugin upgrade, or the runtime/environment? Enable **`-Dmaven.plugin.validation=VERBOSE`** to surface more detail, keeping in mind it is a **reporting mode**, not a fix.

A trustworthy compatibility process always relies on **controlled plugin versions, version-matched System Requirements, real tests, and a Maven/JDK upgrade matrix**. Warnings should be understood and resolved at their source rather than hidden to make logs look clean.

### Official Documentation

- [Apache Maven — Plugin Validation](https://maven.apache.org/guides/plugins/validation/)
- [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [Apache Maven — What's New in Maven 4](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Maven 3.9.3 Release Notes](https://maven.apache.org/docs/3.9.3/release-notes.html)
- [Apache Maven — Maven 3.10.0 Release Notes](https://maven.apache.org/docs/3.10.0/release-notes.html)
- [Apache Maven — Maven Plugins Compatibility Plan](https://maven.apache.org/developers/compatibility-plan.html)
- [Apache Maven Compiler Plugin — Plugin Info & System Requirements](https://maven.apache.org/plugins/maven-compiler-plugin/plugin-info.html)
- [Apache Maven Help Plugin — help:describe](https://maven.apache.org/components/plugins/maven-help-plugin/describe-mojo.html)
- [Apache Maven Enforcer Plugin — requireMavenVersion](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html)
- [Apache Maven Enforcer Plugin — requireJavaVersion](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html)
