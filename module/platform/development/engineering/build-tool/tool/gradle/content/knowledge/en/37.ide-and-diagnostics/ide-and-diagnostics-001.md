# Importing a Project into IntelliJ IDEA, Eclipse, or VS Code in Gradle

## 1. Objectives and Context

This lesson belongs to the **IDE and Diagnostics** group of the **Gradle Build Tool** topic. A Java project can build successfully with the Gradle Wrapper on the command line yet still encounter errors in an IDE: missing modules, JUnit not recognized, wrong classpath, Java 17 not detected, failed Gradle sync, or Java sources showing errors even though the Gradle compiler passed. Conversely, an IDE might allow Run Main to succeed due to a classpath manually added by the user while CI running Gradle fails.

**Importing a Gradle project** is the process by which the IDE uses the Gradle build model (Settings, plugins, subprojects, source sets, dependencies, and toolchains) to create the Java project model, source roots, libraries, Gradle tasks, and run/debug configurations. It is not simply opening a folder, nor does it prove that all Gradle tests pass.

Three integration approaches:

- **IntelliJ IDEA:** Built-in Gradle integration. Open the project root, use the Wrapper, and Sync Gradle Project.
- **Eclipse:** Use **Buildship** to import, refresh, and execute Gradle builds.
- **Visual Studio Code (VS Code):** Use **Extension Pack for Java** and **Gradle for Java** to import the model, run tasks, and explore dependencies.

Learning outcomes: open the correct Gradle root, configure the JVM running Gradle separately from the Java toolchain, import multiple subprojects, run Java 17/JUnit, know when to Sync/Refresh versus Build/Run, identify CLI/IDE error sources, manage generated metadata, and follow safe practices when opening untrusted build scripts.

## 2. Important Files in a Gradle Project

A typical Gradle multi-project build:

~~~text
gradle-ide-demo/
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── core/
│   ├── build.gradle.kts
│   └── src/...
└── app/
    ├── build.gradle.kts
    └── src/...
~~~

- `settings.gradle.kts` or `settings.gradle` is the entrypoint that defines the root name, modules, and included builds.
- `build.gradle.kts` or `build.gradle` defines plugins, dependencies, tasks, and toolchains for each project.
- The `gradlew`/`gradlew.bat`/`gradle/wrapper` set selects the Gradle distribution per project.
- `gradle/libs.versions.toml` may contain a version catalog, and `gradle.lockfile` locks dependencies when locking is used.
- Project `.gradle/` and `build/` hold local execution state/outputs, not the module graph definition.

**Gradle build scripts and the Wrapper are the source of truth.** IDE files such as `.idea/`, `*.iml`, `.project`, `.classpath`, and `.vscode/settings.json` serve the editor/workspace; changing the classpath there does not automatically update the Gradle model.

### 2.1. Subprojects and Included Builds Are Not the Same

~~~kotlin
rootProject.name = "gradle-ide-demo"
include(":core", ":app")
~~~

informs Gradle of two subprojects. Meanwhile:

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}
~~~

is a mechanism to register **an included Gradle build** to provide plugins, not a subproject named `:build-logic`. If the IDE does not see an internal plugin, check the root Settings and included build rather than replacing `includeBuild` with `include`.

## 3. How Does an IDE Obtain the Gradle Model?

Gradle provides the **Tooling API**, allowing IDEs to query the build model, source sets, dependencies, and execute Gradle tasks. IntelliJ IDEA and Eclipse Buildship integrations are based on the Tooling API; VS Code Gradle for Java uses the Gradle Build Server and related Gradle build tools.

~~~text
Open Gradle project root
       |
       v
Find Settings, Wrapper and module build files
       |
       v
Choose Gradle distribution + Gradle JVM
       |
       v
Load Gradle Tooling API / Gradle Build Server model
       |
       v
Resolve plugins, project graph and dependencies
       |
       v
Map source sets to IDE modules/Java projects
       |
       v
Editor indexing, completion, run/debug and tasks
       |
       v
User invokes :app:test / :app:run
~~~

**Sync/Refresh** updates the IDE model. **Build/Test/Run** executes Gradle tasks or the IDE runner. A Gradle project can import successfully even if test code fails; similarly, the CLI can run successfully while the IDE model has not yet been refreshed.

## 4. Distinguishing Gradle JVM, Java Toolchain, and IDE JDK

| Component | Role | Where to Check? |
| --- | --- | --- |
| Gradle Client JVM | Launches the Wrapper/Gradle client | `JAVA_HOME`, PATH, IDE launcher |
| Gradle Daemon JVM | Executes Gradle build logic, plugins, and tasks | Gradle JVM in IDE, `org.gradle.java.home`, Daemon JVM criteria |
| Java toolchain | JVM/JDK Gradle uses to compile/test/javadoc | `java.toolchain.languageVersion` |
| Project SDK/JRE/VS Code Java runtime | Java editor and/or IDE Run configuration | Project Settings/Installed JREs/Java Runtime |
| `options.release` | Java language/API/bytecode target | JavaCompile configuration |

**Gradle 9.x requires JVM 17+ to run the Gradle Daemon.** If the IDE uses JDK 11 to run Gradle 9.x, the project may fail before Gradle selects the Java 17 toolchain. Older Gradle versions have a different compatibility matrix: always check against the **Gradle Wrapper in use**, rather than guessing from the newest JDK installed on the machine.

For example, a Gradle JVM of 21 and a Java 17 compiler toolchain can coexist if the Wrapper supports it; the compiler uses Java 17 and `--release 17` per the build script.

Gradle Daemon JVM criteria in `gradle/gradle-daemon-jvm.properties`, if present, have their own precedence over `JAVA_HOME` and `org.gradle.java.home`. Do not arbitrarily edit all three when encountering a JDK error.

### 4.1. Environment Check Commands

Linux/macOS:

~~~bash
java -version
javac -version
echo "$JAVA_HOME"
./gradlew --version
./gradlew -q javaToolchains
~~~

Windows PowerShell:

~~~powershell
java -version
javac -version
$env:JAVA_HOME
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
~~~

Gradle can only auto-download toolchains when the corresponding resolver/repositories are configured. An IDE Project SDK of 17 does not mean Gradle can automatically locate JDK 17 for tasks.

## 5. Complete Lab: Two Java 17 Modules

The same project for all three IDEs:

~~~text
gradle-ide-demo/
├── settings.gradle.kts
├── core/
│   ├── build.gradle.kts
│   └── src/main/java/demo/core/Greeter.java
├── app/
│   ├── build.gradle.kts
│   ├── src/main/java/demo/app/Main.java
│   └── src/test/java/demo/app/GreetingTest.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

Requires JDK 17, a valid Gradle Wrapper, and Maven Central or a mirror for JUnit. If creating a new repository without a Wrapper, use a trusted Gradle installation to run `gradle wrapper` at the team-approved version; verify and commit the Wrapper scripts/JAR/properties. In an existing project, use the existing Wrapper and do not download JARs from untrusted sources.

### 5.1. Root settings.gradle.kts

~~~kotlin
rootProject.name = "gradle-ide-demo"
include(":core", ":app")
~~~

The root does not need a `build.gradle.kts` in this example: each module has its own build script. When importing into an IDE, select the **gradle-ide-demo** folder, not `app/` alone.

### 5.2. core/build.gradle.kts — Java Library

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}
~~~

`java-library` provides Java source sets, compiler/JAR tasks, and the `api` and `implementation` configurations. The core module has no external dependencies, so it does not require a repository.

### 5.3. app/build.gradle.kts — Java Application + JUnit

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

dependencies {
    implementation(project(":core"))
    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}

application {
    mainClass.set("demo.app.Main")
}
~~~

`implementation(project(":core"))` creates a project-to-project relationship and is used by Gradle to build classpath and task dependency metadata. Do not add the core JAR manually in the IDE. JUnit BOM version 5.10.2 is pinned only as an example and is not claimed to be the latest; in enterprise environments, use mirrors and versions according to policy.

### 5.4. core/src/main/java/demo/core/Greeter.java

~~~java
package demo.core;

public final class Greeter {
    private Greeter() {
    }

    public static String message(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

### 5.5. app/src/main/java/demo/app/Main.java

~~~java
package demo.app;

import demo.core.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.message("Lan"));
    }
}
~~~

### 5.6. app/src/test/java/demo/app/GreetingTest.java

~~~java
package demo.app;

import demo.core.Greeter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {
    @Test
    void greetsVietnameseName() {
        assertEquals("Xin chào, Lan!", Greeter.message("Lan"));
    }
}
~~~

The JUnit test proves that Gradle has resolved JUnit dependencies along with the test source set and properly linked `app` with `core`.

## 6. Running the CLI Before Importing into the IDE

From the root folder:

Linux/macOS:

~~~bash
./gradlew --version
./gradlew projects --console=plain
./gradlew :core:build :app:test --console=plain
./gradlew :app:run --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects --console=plain
.\gradlew.bat :core:build :app:test --console=plain
.\gradlew.bat :app:run --console=plain
~~~

Expected results to verify: Gradle `projects` lists `:core` and `:app`; the JUnit test has one method that PASSES; Java Main prints **exactly one line**:

~~~text
Xin chào, Lan!
~~~

This is stdout printed by `demo.app.Main`, **not the full Gradle transcript**. Task headers, timings, and build cache statuses depend on the Gradle version and environment.

### 6.1. Compiling Java 17 Without Gradle

To verify the Java sources independently:

Linux/macOS:

~~~bash
mkdir -p out
javac -encoding UTF-8 --release 17 \
  -d out \
  core/src/main/java/demo/core/Greeter.java \
  app/src/main/java/demo/app/Main.java
java -cp out demo.app.Main
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -encoding UTF-8 --release 17 -d out `
  core\src\main\java\demo\core\Greeter.java `
  app\src\main\java\demo\app\Main.java
java -cp out demo.app.Main
~~~

**Exact stdout:** `Xin chào, Lan!`. Note when retyping the Windows command above: PowerShell's line continuation character is a backtick, not a `\` character; the Markdown editor will render each backtick accordingly. The `javac/java` commands only verify the Java sources and **do not verify Gradle JUnit, the Tooling API, or IDE import**.

### 6.2. CLI Fails Before IDE

~~~bash
./gradlew :app:test --stacktrace --console=plain
./gradlew :app:test --info --console=plain
~~~

If the CLI fails due to a missing dependency, plugin resolution, Java compiler, or toolchain issue, fix the Gradle model before invalidating IDE caches. If the CLI PASSES but the IDE shows red errors, move on to checking IDE sync, JDK, and the language server.

## 7. IntelliJ IDEA: Standard Import

IntelliJ IDEA supports Gradle directly and **does not require running `gradle idea`**.

### 7.1. Steps

1. Open IntelliJ IDEA and select **Open** or File → Open.
2. Select the **gradle-ide-demo/ root** containing `settings.gradle.kts` and `gradlew`.
3. If the IDE prompts Trust Project, only trust after reviewing the sources and build scripts; Gradle import can execute plugin code.
4. If the IDE detects multiple build configurations (Maven/Gradle/Eclipse), choose Gradle.
5. Let the IDE use the Gradle Wrapper distribution specified by the project.
6. Choose a **Gradle JVM** compatible with the Wrapper; in this lab, use JDK 17.
7. Wait for sync and project indexing, and check the Gradle/Build tool window if errors occur.
8. Verify that the linked Gradle project shows the `core`/`app` modules and their tasks.

### 7.2. Important Settings

~~~text
Settings / Preferences
  -> Build, Execution, Deployment
  -> Build Tools
  -> Gradle
~~~

In recent IntelliJ versions, the **Distribution** field offers the Wrapper option from `gradle-wrapper.properties`. Some older versions show **Use Gradle from**. Avoid choosing a local Gradle with a different version. Check the Gradle JVM, and do not confuse it with the Project SDK or Java toolchain.

If the Gradle tool window does not appear, the project may not be linked yet. Use **Link Gradle Project** in the Gradle tool window or right-click the build script to Import Gradle Project depending on your UI version.

### 7.3. Post-Import Checks

- The Project tool window shows `core` and `app` with Java source roots and test sources.
- `import demo.core.Greeter;` in `Main.java` is not unresolved.
- `org.junit.jupiter.api.Test` in `GreetingTest.java` is recognized.
- The Gradle tool window lists `:app:run`, `:app:test`, and `:core:build`.

### 7.4. Sync Gradle Project After Changes

After editing `settings.gradle.kts`, `build.gradle.kts`, or changing plugins/dependencies, run **Sync Gradle Project** or **Sync All Gradle Projects** from the Gradle tool window. IntelliJ may also auto-sync on build script changes.

**Sync** updates the IDE model; **Build Project** runs Gradle or the internal builder depending on Settings; **Run** can be the Java launcher or a Gradle delegated task. They do not replace one another.

### 7.5. Running the Application/Tests

From the Gradle tool window, select the app `run` and `test` tasks. Or in the IDE Terminal:

~~~bash
./gradlew :app:run --console=plain
./gradlew :app:test --console=plain
~~~

Java Main prints `Xin chào, Lan!`; the JUnit test is expected to PASS. Right-clicking `Main.main` → Run may execute using the IntelliJ launcher, which can differ from Gradle in working directory/classpath/args. To match CI, choose **Build and run using Gradle** and use Gradle tests/delegated runs.

### 7.6. Do Not Use IDE-Only Dependencies

Adding a library via Project Structure without updating Gradle `dependencies` can be lost on the next reimport. If `./gradlew :app:test` fails, edit the Gradle build script first instead of merely adding a JAR in IntelliJ.

### 7.7. Legacy idea Plugin

Gradle has an `idea` plugin that generates `.ipr/.iml`, but with native IntelliJ Gradle integration there is no need to run `./gradlew idea`. Gradle 9.x also deprecates many IDE metadata generation tasks. Some legacy projects with custom model settings require separate migration; do not turn the old workflow into a mandatory import step for new projects.

## 8. Eclipse IDE: Buildship

**Buildship Gradle Integration** allows Eclipse to import Gradle projects via the Gradle Tooling API. If Eclipse lacks a Gradle Import option, check Buildship in the Eclipse Marketplace or an organization-approved Eclipse IDE for Java Developers package.

### 8.1. Import

1. File → Import...
2. Choose **Gradle → Existing Gradle Project**.
3. Point the root directory to `gradle-ide-demo/`, not just `app`.
4. Choose the Gradle Wrapper distribution when the wizard prompts for a selection.
5. Choose the appropriate Gradle JDK and Gradle User Home.
6. Click Finish and wait for the Gradle model and dependencies to import.
7. Check Project Explorer, Problems, Console, and the Gradle Tasks/Executions views.

**General → Existing Projects into Workspace** only reads standard Eclipse project metadata and does not guarantee a Buildship-linked Gradle model.

### 8.2. Gradle JDK and Java JRE

~~~text
Window -> Preferences -> Gradle -> Gradle JDK
Window -> Preferences -> Java -> Installed JREs
~~~

Paths and labels may vary by Eclipse version. The Gradle JVM must be compatible with the Wrapper, and the Java toolchain in the Gradle script still governs the compile/test JDK. Eclipse JDT compiler compliance or Installed JRE settings do not automatically replace `java.toolchain`.

### 8.3. Refresh Gradle Project

After modifying Gradle build scripts or adding a module:

~~~text
Project Explorer -> right-click Gradle project
  -> Gradle -> Refresh Gradle Project
~~~

**Buildship Refresh** updates the Gradle model and dependencies. Eclipse **Project → Clean** only affects Eclipse builder state and does not replace a refresh.

### 8.4. Run/Test

In the Gradle Tasks view or Run As → Gradle Task (depending on Buildship version), run `:app:run`, `:app:test`, and `:core:build`. Verify `Xin chào, Lan!`, the test report, and task success.

Eclipse **Build Automatically** may only use the JDT incremental builder and does not necessarily run Gradle verification or code-generation tasks. When verifying for CI, run Gradle Tasks or the CLI.

### 8.5. Legacy eclipse Plugin

The Gradle `eclipse` plugin generates `.project/.classpath` in the legacy style. Modern Buildship import does not require `./gradlew eclipse`; the file-generation tasks of the `eclipse` plugin are deprecated in Gradle 9.x. Do not treat Eclipse seeing `.project` as proof of a successful Buildship import.

## 9. Visual Studio Code: Extension Pack for Java + Gradle for Java

VS Code is an editor, so the Gradle Java experience depends on extensions:

- **Extension Pack for Java:** Java Language Server, Project Management, Java Debugger, Java Test support.
- **Gradle for Java** (extension ID `vscjava.vscode-gradle`): Gradle project discovery, Gradle tasks explorer, dependencies, and Gradle Build Server.

According to current VS Code documentation, the Gradle Build Server is used by default when Gradle for Java is installed; the `java.gradle.buildServer.enabled` setting can toggle it. The extension supports Gradle **Java projects** and does not replace Android Studio for Android Gradle projects.

### 9.1. Import

1. Install Extensions from a trusted source.
2. File → Open Folder...
3. Select the **gradle-ide-demo/ root** containing `settings.gradle.kts` and the Wrapper.
4. Only select Trust Workspace after reviewing the build scripts and plugins.
5. Check the JDK runtime of the Java extensions.
6. Wait for the Java/Gradle model import; inspect the **JAVA PROJECTS** and **Gradle Tasks** views.
7. Run `:app:run` and `:app:test` from the Gradle tasks UI or integrated Terminal.

Project discovery can recognize Wrapper scripts and build files; `gradle.nestedProjects` is intended for nested independent projects and does not need to be enabled separately for `:core` and `:app` already included by Settings.

### 9.2. Gradle Build Server Setting

~~~json
{
  "java.gradle.buildServer.enabled": true
}
~~~

This is a JSON settings fragment and only needs to be placed in `.vscode/settings.json` if the extension version supports it and you have a reason to adjust it. Do not assume every Gradle import issue is caused by this setting: check the Java and Gradle Output panels first.

### 9.3. Java Runtime

Use Command Palette → **Java: Configure Java Runtime**. The following JSON fragment **contains a placeholder** and the path must be replaced with an actual JDK path:

~~~json
{
  "java.configuration.runtimes": [
    {
      "name": "JavaSE-17",
      "path": "/path/to/installed/jdk-17",
      "default": true
    }
  ]
}
~~~

The Java extension setting does not guarantee the Gradle Daemon JVM is identical. Compare against `JAVA_HOME`, the Wrapper, and Gradle extension/Build Server logs if CLI behavior differs from VS Code.

### 9.4. Running Tasks and Verification

~~~bash
./gradlew :app:run --console=plain
./gradlew :app:test --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:run --console=plain
.\gradlew.bat :app:test --console=plain
~~~

Java Main prints exactly `Xin chào, Lan!`.

### 9.5. Refreshing and Fixing a Stale Index

If Java imports/dependencies remain red after editing Gradle:

1. Save `settings.gradle.kts` / `build.gradle.kts`.
2. Command Palette → **Java: Import Java projects in workspace**.
3. Wait and review Java/Gradle Output logs.
4. If needed, run **Java: Clean Java Language Server Workspace** and reload the window as prompted by the extension.
5. Check the Gradle Tasks view and CLI `./gradlew projects`.
6. Only when backed by evidence, adjust Gradle Build Server settings or resolve runtime conflicts.

**Do not delete the Gradle User Home `~/.gradle`** merely because Java Language Server indexing is stale. The Java `sourcePaths` setting also does not replace Gradle source-set declarations in a managed project.

## 10. Comparison Table Across the Three IDEs

| Item | IntelliJ IDEA | Eclipse Buildship | VS Code |
| --- | --- | --- | --- |
| Import | File → Open root | File → Import → Gradle → Existing Gradle Project | File → Open Folder root |
| Gradle integration | Built-in | Buildship | Gradle for Java |
| Java tooling | IDEA project modules/indexer | Eclipse JDT | Java Language Server |
| Gradle version | Distribution = Wrapper | Wrapper distribution | Project Wrapper via extension |
| Gradle JVM | Gradle Settings | Preferences → Gradle → Gradle JDK | Java/Gradle extension JVM selection |
| Reload model | Sync Gradle Project | Gradle → Refresh Gradle Project | Java: Import Java projects in workspace |
| Tasks | Gradle tool window | Gradle Tasks | Gradle Tasks explorer |
| Code/test run | IDE runner or Gradle | Eclipse runner or Gradle | Java debugger or Gradle |
| Index stale | Gradle sync/IDE indexer | Buildship refresh/JDT | Java language server clean |
| Source of truth | Gradle model | Gradle model | Gradle model |

Menus may change across IDE versions, but the import, sync, and source model workflow remains the same.

## 11. When to Sync/Refresh vs. When to Build/Test?

**Sync/Refresh** when:
- Adding or removing modules in `settings.gradle.kts`.
- Changing dependencies, plugins, repositories, or source sets.
- Adding a Java toolchain, test suite, convention plugin, or included build.
- Changing the Wrapper version, version catalog, or Gradle configuration.
- Checking out a branch with changes to Gradle build scripts.

**Build/Test/Run** when:
- Modifying Java sources and wanting to verify bytecode/runtime behavior.
- Running annotation processing or code generation.
- Verifying JUnit assertions and Gradle verification.
- Running `:app:run`, `:app:test`, or `:core:jar`.

A successful IDE sync **does not** prove Java/JUnit tasks pass. A successful Eclipse JDT Build Automatically run also does not guarantee custom Gradle plugin tasks have executed.

## 12. Diagnosing via CLI First

Useful commands:

~~~bash
./gradlew --version
./gradlew projects --console=plain
./gradlew :app:tasks --all --console=plain
./gradlew :app:dependencies --configuration compileClasspath --console=plain
./gradlew :app:dependencies --configuration testRuntimeClasspath --console=plain
./gradlew :app:dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath --console=plain
./gradlew :app:test --stacktrace --console=plain
./gradlew :app:test --info --console=plain
./gradlew :app:test --dry-run --console=plain
~~~

**`--dry-run` does not execute task actions or tests**: it only shows the Gradle task graph. To prove JUnit PASSES, you must run the actual tests and inspect the Gradle Test outcome/report.

### 12.1. CLI Fails and IDE Fails

Likely the Gradle build itself has a real error: missing source/module, dependency resolution failure, compiler/JDK error, plugin resolution failure, private repository credentials, or build script exception. Fix the Gradle model/sources first.

### 12.2. CLI Passes but IDE Fails

Check:
- Did the IDE open the correct root?
- Is it using the Gradle Wrapper distribution or a different local Gradle?
- Is the Gradle JVM/Daemon JVM compatible?
- Did the IDE Sync/Refresh after changes?
- Have Java source set mappings and dependency classpaths been picked up?
- Does the IDE have offline mode, proxy/TLS settings, or a different Gradle User Home path than the CLI?
- Is Java indexing/workspace state stale?
- Does the IDE Run/Test runner differ from Gradle delegated tasks?

## 13. Module, Classpath, and Dependency Errors

### 13.1. `core` Is Not Visible in the IDE

CLI:

~~~bash
./gradlew projects --console=plain
~~~

If `:core` is missing, fix `include(":core", ":app")` at the proper root. If the CLI sees it but the IDE does not, open the proper root and refresh the Gradle project; do not add a module manually as a substitute for Gradle import.

### 13.2. JUnit Imports Are Red

Check that JUnit is declared in `app/build.gradle.kts` under `testImplementation`, along with the test runtime launcher, repository/mirror, and `app/src/test/java`. Run `./gradlew :app:test` and the dependency report, then sync the IDE. Do not put JUnit into production `implementation` just because the Java test editor has not refreshed.

### 13.3. Project Dependency `Greeter` Is Not Recognized

Check `implementation(project(":core"))`, the root include, the exact Java package `demo.core`, and file path `core/src/main/java/demo/core/Greeter.java`. If CLI compilation passes while the IDE is red, the Gradle project model in the IDE is stale rather than the Java library being wrong.

### 13.4. Plugin Not Found Differs from Maven JUnit Not Found

Gradle plugins may resolve via `pluginManagement.repositories` or an included plugin build; Java/JUnit libraries resolve via module `repositories`. For instance, a plugin ID missing from plugin repositories will fail right at configuration, even if Maven Central has all JUnit dependencies. Classify the failure accurately before fixing it.

## 14. JVM/Toolchain Errors

`Unsupported class file major version` or Gradle Daemon startup failures can stem from the IDE's Gradle JVM differing from the CLI's. `No matching toolchains found` indicates Gradle cannot locate a suitable target JDK; it cannot be fixed by editing Java source code.

Sequence:
1. `./gradlew --version` to inspect the CLI Gradle/Daemon/JVM.
2. Check the Wrapper properties version.
3. Check the Gradle JVM in IDEA/Buildship/VS Code.
4. Inspect `JAVA_HOME`, `org.gradle.java.home`, and Daemon JVM criteria if present.
5. `./gradlew -q javaToolchains` to confirm JDK 17 is detected.
6. Sync the IDE after setting the correct JVM.
7. Re-run `:app:compileJava` and `:app:test`.

Do not assume Java toolchain 17 automatically lets Gradle 9.x run on Java 11. Likewise, do not assume a Gradle Daemon JVM of 21 automatically forces a Java 21 source target when `options.release.set(17)` is configured.

## 15. Network, Proxy, Offline Mode, and Maven Repositories

IDE Gradle import may download the Wrapper distribution, plugin markers/implementations, JUnit/other Maven libraries, and source attachments.

Common errors:

~~~text
Could not resolve all files ...
Plugin [id: ...] was not found ...
PKIX path building failed ...
Connection timed out
407 Proxy Authentication Required
401 Unauthorized / 403 Forbidden
~~~

Resolution: check the CLI, Gradle Wrapper distribution URL, repositories/mirrors, `pluginManagement`, proxy, and certificates. If offline mode is enabled and dependencies are not yet cached, allow online resolution through a trusted source. Do not disable TLS verification or checksum/dependency verification just to make import "quick".

`--refresh-dependencies` can help when the Gradle metadata cache is stale, but it should not be used on every build; it is not a fix for JVM or IDE indexing issues. Do not add `mavenLocal()` indiscriminately, as it can make local builds depend on artifacts that exist only on one machine and not in CI.

## 16. Annotation Processors and Generated Source Code

Projects using Lombok, MapStruct, or custom code generators may report missing Java classes in the IDE even when the Gradle CLI passes:

- Declare annotation processors in the proper Gradle configuration.
- Gradle tasks producing generated sources need clear output directory and dependency wiring.
- Sync the IDE to update generated source roots.
- IntelliJ can delegate build/run to Gradle so processors execute properly.
- In Eclipse Buildship, refresh and check JDT/APT settings when needed.
- In VS Code, check Gradle Build Server / Java Language Server mapping.
- Do not copy generated code from `build/generated` into `src/main/java` as a long-term workaround.

## 17. Git, IDE Files, and Security

Sample `.gitignore` for the lab (adjust according to team policy):

~~~gitignore
.gradle/
build/
core/build/
app/build/
out/
.idea/workspace.xml
*.iml
.metadata/
.vscode/*.log
~~~

It is not strictly necessary to ignore all of `.idea/`, `.vscode/`, or Eclipse `.settings/`: some teams commit shared code style, launch configs, and compiler preferences. Only commit reviewed files that contain no machine-specific secret paths. The Wrapper, Settings, build scripts, and dependency locking/verification generally belong under version control.

**Gradle import can execute build scripts and plugins.** When the IDE prompts Trust Project / Workspace Trust, weigh the risk. Do not run an unknown Gradle repository with production credentials. Pin and verify the Wrapper distribution; if using `distributionSha256Sum`, use an authentic checksum. Do not disable TLS, dependency verification, or source trust because IDE import fails. Use a secret store or Gradle-approved credential mechanism instead of hard-coding passwords.

## 18. Common Errors and Prioritization

| Symptom | Common Cause | First Step |
| --- | --- | --- |
| IntelliJ has no Gradle tool window | Project not yet linked | Link/import Gradle root |
| Eclipse has no Gradle import option | Missing Buildship | Install/enable trusted Buildship |
| VS Code treats project as unmanaged folder | Missing extension or wrong root opened | Install Java/Gradle extensions, Open Folder root |
| Only `app` visible, `core` missing | Opened wrong directory or Settings missing include | `./gradlew projects` |
| IDE Java/JUnit imports red, CLI passes | Stale sync/index | Refresh model, Java language server |
| Both IDE and CLI fail | Real Gradle build failure | `--stacktrace`, build script/dependency |
| Unsupported class file | Incompatible Gradle JVM | Select JVM matching Wrapper |
| No matching Java toolchain | Missing Java 17 JDK/resolver | Install/configure toolchain |
| Plugin not found | Plugin ID/repo/includeBuild | Check `pluginManagement` |
| PKIX/407/401/403 | Cert/proxy/credentials | Fix trusted network config |
| Offline import fails | Missing cached dependencies | Disable offline when approved network is available |
| IntelliJ Run differs from Gradle run | Different IDE launcher/classpath/JVM | Delegate to Gradle, compare args |
| Eclipse Clean does not update classpath | Needs Buildship refresh | Gradle → Refresh Gradle Project |
| VS Code still red after refresh | Stale Language Server state | Java: Clean Java Language Server Workspace |
| Tests pass in IDE but CI fails | IDE-only configuration | Verify Gradle `:app:test` |
| Slow Gradle import | Network, plugins, indexing, many modules | Read IDE/Gradle logs before deleting caches |
| Missing generated classes | Annotation processing/source mapping | Gradle delegated compile + IDE sync |

Do not use "Invalidate Caches" as a first reflex. Distinguish between IDE indexer state, project-local Gradle history, and the Gradle User Home dependency cache before intervening.

## 19. Practice Exercises

**Exercise 1 — IntelliJ:** Import the root, select Wrapper/JDK 17, verify the Gradle tool window shows `core` and `app`, and run app `run` and `test`. Expect the line `Xin chào, Lan!` and JUnit PASS.

**Exercise 2 — Eclipse:** File → Import → Gradle → Existing Gradle Project, select the root, refresh after changing a dependency, and run Gradle task `:app:run`. Expect behavior equivalent to the CLI.

**Exercise 3 — VS Code:** Install Java Extension Pack + Gradle for Java, open the root, check JAVA PROJECTS / Gradle Tasks, and run app `test` and `run`. If `core` is missing, check root Settings / Java import.

**Exercise 4 — Add a module:** In a copy of the lab, create `tools/build.gradle.kts` with the Java plugin and add `include(":tools")` to root Settings. Run `./gradlew projects` and Sync/Refresh all three IDEs. Expect all three to recognize `:tools`.

**Exercise 5 — Debug JDK mismatch:** In a sandbox using Gradle 9.x, try selecting a Gradle JVM below Java 17 and read the error. Restore a compatible JDK; verify the Java 17 toolchain is still used for compilation.

**Exercise 6 — Compare IDE runner and Gradle runner:** Run `demo.app.Main` from a Java Run configuration and then `./gradlew :app:run`. If outputs differ, check working directory, JVM args, environment variables, and classpath.

## 20. Review Questions

**1.** Does the Gradle Wrapper help avoid installing Gradle globally? — Yes, for a project with a complete Wrapper and a trusted distribution URL.

**2.** Why open the root instead of the `app` folder? — Because root Settings contains the module graph and project dependencies.

**3.** Does a successful Sync prove JUnit tests PASS? — No, the tests must actually be executed.

**4.** Does IntelliJ require running `gradle idea`? — No, it has native Gradle import.

**5.** Which plugin does Eclipse use? — Buildship.

**6.** Which extensions does VS Code need? — Extension Pack for Java and Gradle for Java.

**7.** Can Gradle 9.x run the Daemon on JVM 11 when compiling with toolchain 17? — No, the Daemon must use JVM 17+.

**8.** Can the Gradle JVM JDK 21 and Java toolchain 17 differ? — Yes, if the Wrapper supports it.

**9.** In which module are JUnit test dependencies declared? — App `testImplementation` and test runtime per the Gradle build script.

**10.** The CLI PASSES, but IntelliJ JUnit imports are red—what should you do? — Sync the Gradle project/JDK/indexing first; do not add JARs manually.

**11.** Does Eclipse Project Clean replace Gradle Refresh? — No.

**12.** Is the VS Code Java Language Server cache the Gradle dependency cache? — No.

**13.** Does `--dry-run` prove tests PASS? — No, task actions are not executed.

**14.** What does the lab's Java Main print? — `Xin chào, Lan!` followed by a newline.

**15.** Why are IDE-only dependencies dangerous? — CLI/CI and subsequent reimports will not have those changes.

**16.** Should you disable TLS on a PKIX error? — No, fix the valid CA/proxy/repositories instead.

**17.** Is importing an unknown Gradle repository as safe as opening a text file? — No, build scripts and plugins can execute code.

**18.** Why are file-generation tasks from the `idea`/`eclipse` plugins unnecessary? — Modern IDEs import directly, and old metadata-generation tasks are deprecated in Gradle 9.x.

## 21. Post-Import Checklist

- [ ] Opened the correct root containing Settings and Wrapper.
- [ ] Wrapper is trusted and selects the proper Gradle distribution.
- [ ] CLI `./gradlew --version` and `./gradlew projects` run cleanly.
- [ ] Gradle Daemon JVM is compatible and Java 17 toolchain is recognized by Gradle.
- [ ] IDE recognizes both `:core` and `:app`, source sets, and JUnit dependencies.
- [ ] Sync/Refresh was executed after modifying Gradle scripts.
- [ ] `./gradlew :app:test` PASSES.
- [ ] `./gradlew :app:run` prints `Xin chào, Lan!`.
- [ ] IDE-only classpaths are not used as the source of truth.
- [ ] Legacy metadata-generation tasks are not used as the default import step.
- [ ] TLS or dependency verification was not disabled to fix import.
- [ ] When CLI and IDE differ, runner, JVM, classpath, and IDE index were checked.
- [ ] IDE metadata shared in Git is intentional and exposes no secrets.
- [ ] Results are reproducible on CI using the same Gradle Wrapper.

## 22. Official Documentation

1. Gradle — Gradle in IDEs: https://docs.gradle.org/current/userguide/gradle_ides.html
2. Gradle — Third-party integration: https://docs.gradle.org/current/userguide/third_party_integration.html
3. Gradle — Tooling API: https://docs.gradle.org/current/userguide/tooling_api.html
4. Gradle — Gradle Wrapper: https://docs.gradle.org/current/userguide/gradle_wrapper.html
5. Gradle — Compatibility matrix: https://docs.gradle.org/current/userguide/compatibility.html
6. Gradle — Java toolchains: https://docs.gradle.org/current/userguide/toolchains.html
7. Gradle — Gradle Daemon: https://docs.gradle.org/current/userguide/gradle_daemon.html
8. Gradle — Multi-project builds: https://docs.gradle.org/current/userguide/multi_project_builds.html
9. Gradle — Java plugin: https://docs.gradle.org/current/userguide/java_plugin.html
10. Gradle — IDE metadata deprecations: https://docs.gradle.org/current/userguide/upgrading_version_9.html
11. IntelliJ IDEA — Gradle integration: https://www.jetbrains.com/help/idea/gradle.html
12. IntelliJ IDEA — Gradle settings: https://www.jetbrains.com/help/idea/gradle-settings.html
13. IntelliJ IDEA — Gradle projects: https://www.jetbrains.com/help/idea/work-with-gradle-projects.html
14. Eclipse Buildship: https://projects.eclipse.org/projects/tools.buildship
15. Eclipse — Importing existing projects: https://help.eclipse.org/latest/topic/org.eclipse.platform.doc.user/tasks/tasks-importproject.htm
16. VS Code — Java build tools: https://code.visualstudio.com/docs/java/java-build
17. VS Code — Java project management: https://code.visualstudio.com/docs/java/java-project
18. VS Code Gradle for Java extension: https://marketplace.visualstudio.com/items?itemName=vscjava.vscode-gradle
19. VS Code Gradle extension source: https://github.com/microsoft/vscode-gradle

**Regarding versions:** Gradle `/current/` documentation and IDE menus may change over time. Apply guidance according to your actual Gradle Wrapper, Java toolchain, and IDE/extension versions. Gradle 9.x and the deprecations of metadata-generation tasks are important points, though they do not mean IntelliJ or Eclipse lose the ability to import Gradle projects.

**Conclusion:** A properly imported Gradle project is one where **the IDE displays modules, dependencies, source sets, and tasks according to the Gradle model**, uses a valid Wrapper/JDK, can Sync/Refresh when build scripts change, and reproduces Java/JUnit behavior via CLI and CI.