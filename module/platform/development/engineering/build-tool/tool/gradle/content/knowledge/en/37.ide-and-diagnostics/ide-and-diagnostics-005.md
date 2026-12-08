# Layer-by-Layer Diagnosis of Plugin, Repository, Dependency, and Toolchain Errors

**Topic:** Gradle Build Tool  
**Knowledge Group:** IDE and Diagnostics

## Learning Objectives

After this lesson, you will be able to:

1. Identify the **first failing layer** of a Gradle build instead of guessing version bumps or wiping caches blindly.
2. Distinguish errors in **Wrapper/Gradle runtime JVM**, **settings**, **plugin marker**, **plugin implementation**, **repository policy**, **dependency resolution**, **variant**, **Java toolchain**, **javac/runtime**, and **IDE sync**.
3. Explain why **`pluginManagement.repositories`** differs from **`dependencyResolutionManagement.repositories`**, **`buildscript.repositories`**, and **`publishing.repositories`**.
4. Read plugin ID/version, plugin marker coordinates, and implementation artifacts; distinguish core plugin **`application`** from external plugins requiring marker resolution.
5. Use **`RepositoriesMode.FAIL_ON_PROJECT_REPOS`** to catch repository injection; distinguish bad GAV, missing artifact, blocked group content-filter, HTTP 401/403, proxy, TLS, and repository stickiness.
6. Properly use **`projects`, `tasks`, `buildEnvironment`, `dependencies`, `dependencyInsight`, `resolvableConfigurations`, `outgoingVariants`, `javaToolchains`**, along with **`--stacktrace`**, **`--info`**, and **`--warning-mode all`**.
7. Distinguish **Client JVM**, **Gradle Daemon JVM**, **JavaCompiler/JavaLauncher toolchain**, and IDE **Gradle JVM**; understand why `JAVA_HOME` is not always the project's `javac` compiler.
8. Read **`compileClasspath`** and **`runtimeClasspath`**, and distinguish version conflicts, missing modules, variant mismatches, `compileOnly`/`runtimeOnly`, `NoClassDefFoundError`, and `NoSuchMethodError`.
9. Build a complete **Gradle Groovy DSL + Java 17** lab using a filesystem Maven repository, a Java 17 Seeder creating Maven POM/JAR, an application project, a `JavaExec` smoke task, and clear expected stdout.
10. Reproduce, diagnose, and fix sequentially: wrong plugin ID, missing repository artifact, wrong GAV, settings-forbidden repository, missing toolchain, `javac` missing symbol, and nonexistent task path.
11. Understand the limits of **`--offline`**, **`--refresh-dependencies`**, **`--rerun-tasks`**, **`--no-build-cache`**, **`--no-configuration-cache`**, and **`--stop`**.
12. Design a safe diagnostic runbook for local/CI/IDE and capture sufficient evidence without leaking secrets.

**Core rule:** Find the **first root-cause message at the earliest layer**; run only the reporting command for that layer, then apply a targeted fix. A plugins DSL error is not solved by application repositories; a Java toolchain error is not a `group:artifact:version` issue; red IDE highlights when the Gradle CLI PASSES do not prove the source code is broken.

## 1. Multi-Layer Diagnostic Model

~~~text
[0] Shell / Wrapper bootstrap
  gradlew, gradlew.bat, distribution ZIP, java executable
                 |
                 v
[1] JVM running Gradle
  Client / Daemon JVM, Gradle compatibility, JVM args
                 |
                 v
[2] settings.gradle
  pluginManagement, include, includeBuild, repository policy
                 |
                 v
[3] Plugin resolution / application
  core plugin, plugin marker, implementation class, extensions
                 |
                 v
[4] Repository routing / security
  URL, content filters, credentials, proxy, TLS
                 |
                 v
[5] Dependency graph / variant / artifact
  GAV, compileClasspath, runtimeClasspath, constraints
                 |
                 v
[6] Java toolchain
  JavaCompiler, JavaLauncher, JDK vendor, installation
                 |
                 v
[7] Task execution
  JavaCompile, Test, JavaExec, copy/generate/package
                 |
                 v
[8] IDE model/sync
  Tooling API, Gradle JVM, SDK, imported source sets
~~~

This is an **investigation priority order**, not a claim that Gradle resolves every dependency before any task runs. Gradle uses lazy configuration; a configuration may resolve only when a task needs it. Toolchains may be queried during configuration or execution; plugin resolution can happen right at settings evaluation.

### 1.1. Five Initial Diagnostic Questions

1. **What was the first command that failed?** Record the exact command, not just "build failed".
2. **Does the Gradle Wrapper run?** If `./gradlew --version` fails, do not jump to `dependencyInsight` yet.
3. **In which phase did the failure occur?** Initialization, configuration, resolution, or task execution?
4. **What does the message in `Caused by` say?** Module not found differs from TLS PKIX; missing toolchain differs from `javac cannot find symbol`.
5. **Which layer had the last change?** Wrapper version, `pluginManagement`, private repository, lockfile, Java toolchain, source code, or IDE Gradle JVM?

### 1.2. Common Symptoms

| Symptom | First Layer to Check | Do Not Try First |
|---|---|---|
| Permission denied on `./gradlew` | Shell/Wrapper | Bumping Maven dependency |
| `GradleWrapperMain` not found | Wrapper JAR/files | Adding Maven Central |
| Unsupported JVM to run Gradle | Daemon/client JDK | Editing Java imports |
| Plugin id/version was not found | Plugin marker repositories | Adding only project repositories |
| Failed to apply plugin | Plugin implementation/configuration | Wiping entire Gradle cache |
| Repository was added by project, forbidden | Repository policy | Dropping enforcement hastily |
| Could not find GAV | Repository/artifact | Changing Java `sourceCompatibility` |
| No matching variant | Consumer/producer attributes | Forcing an arbitrary version |
| No matching Java installation | Toolchain | Changing plugin ID |
| `error: cannot find symbol` | Java source/`compileClasspath` | Starting with TLS debugging |
| `UnsupportedClassVersionError` | Runtime bytecode/JDK | Changing Maven URL |
| `NoClassDefFoundError` / `NoSuchMethodError` | Runtime classpath | Looking only at `compileClasspath` |
| IDE sync fails yet CLI PASSES | IDE Gradle JVM/model/plugin | Claiming source code is broken |

Symptoms are hints for picking the first layer, not final conclusions.

## 2. Identifying the Failing Phase

Gradle has three primary phases:

~~~text
INITIALIZATION
  settings.gradle -> projects -> pluginManagement
CONFIGURATION
  build scripts -> plugins -> extensions -> tasks registration
EXECUTION
  selected tasks, inputs/outputs, compiler/tests/JavaExec
~~~

Some dependency resolution occurs on demand right before/during execution or when plugins configure; do not force every "Could not resolve" error into the same phase bucket.

### 2.1. Layered Probing Test

~~~bash
./gradlew --version
./gradlew help --stacktrace --console=plain
./gradlew projects --console=plain
./gradlew :app:tasks --all --console=plain
./gradlew :app:compileJava --stacktrace --console=plain
./gradlew :app:run --stacktrace --console=plain
~~~

How to read results:
- **`--version` FAILS:** Wrapper/JDK/runtime is broken.
- **`--version` PASSES but `help` FAILS:** settings, plugin resolution/application, or project configuration.
- **`help` PASSES but `:app:tasks` lacks `run`:** `app` did not apply the `application` plugin, or wrong project path.
- **`tasks` PASSES but `compileJava` FAILS:** `compileClasspath`, toolchain, or `javac` source.
- **`compileJava` PASSES but `run` FAILS:** `runtimeClasspath`, `mainClass`, `JavaLauncher`, or runtime behavior.

**Do not treat `help` PASSING as app/test PASSING.** `help` does not invoke Java `Main.main`.

### 2.2. `--dry-run` Does Not Execute Tasks

~~~bash
./gradlew :app:run --dry-run --console=plain
~~~

Used to inspect the expected task graph. It does not actually compile or run, does not print application stdout, and does not verify repository artifacts were properly downloaded in all cases. If the task graph is valid yet `javac` fails, run the real command.

### 2.3. `--stacktrace`, `--info`, and `--warning-mode all`

~~~bash
./gradlew :app:run --stacktrace
./gradlew :app:run --info
./gradlew help --warning-mode all
~~~

- **`--stacktrace`:** exception hierarchy and `Caused by`.
- **`--info`:** extra info on tasks, caches, dependency/toolchain resolution.
- **`--warning-mode all`:** displays warnings and deprecations.
- **`--debug`:** use only when needed, as logs are very long and may include sensitive data.
- **`--scan`:** Build Scan is helpful for comparing CI vs. IDE, though check privacy policy before sharing.

Tip: copy the **first root-cause exception verbatim**, while saving a few context lines showing the requested configuration, project, and task.

## 3. Wrapper and Gradle Runtime Layer

### 3.1. What Does the Wrapper Include?

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

Example in **`gradle-wrapper.properties`**:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.0-bin.zip
~~~

This is an example version from the documentation. Real projects must pin a Wrapper version verified compatible with plugins and JDK. The Gradle Wrapper does not appear automatically when you create `build.gradle`; generate and commit Wrapper files through a trusted workflow.

### 3.2. First Checks

Linux/macOS:

~~~bash
java -version
javac -version
./gradlew --version
~~~

Windows PowerShell:

~~~powershell
java -version
javac -version
.\gradlew.bat --version
~~~

If `java` fails to run, check `JAVA_HOME`/`PATH`. If `javac` is missing, you may only have a JRE installed. If `./gradlew` gives permission denied on Unix, check the executable bit:

~~~bash
chmod +x gradlew
~~~

If `GradleWrapperMain` is missing, verify a genuine `gradle-wrapper.jar` from a trusted source is present in version control. Never copy an unknown JAR into the Wrapper.

### 3.3. Wrapper Distribution Download Errors

Possible causes:
- Wrong `distributionUrl` or server unavailable.
- Proxy/DNS/TLS/certificate chain.
- Corporate firewall.
- Gradle distribution bytes altered; checksum verification fails.
- `GRADLE_USER_HOME` permissions or disk full.
- Offline machine lacks the cached distribution.

**Right approach:** Verify the HTTPS URL and sha256 published from an independent source; fix CA/proxy/permissions. **Wrong approach:** disable TLS or update the checksum to match a suspicious file just to make the build run.

### 3.4. Compatibility Is Not Just the Gradle Number

Gradle runtime Java and Java toolchains have separate compatibility rules. Per Gradle 9.9 documentation, the JVM running Gradle requires a supported runtime (Java 17 or higher within this release's supported range). Having a Java 17 compiler toolchain **does not automatically make a daemon running on Java 11 valid**.

## 4. Client JVM, Daemon JVM, and Toolchain JVM

A build may use multiple JVMs:

~~~text
Shell -> Wrapper / Gradle Client JVM
            |
            v
       Gradle Daemon JVM
            |
            +-- JavaCompiler toolchain -> javac
            +-- JavaLauncher toolchain -> app/test Java
            +-- Javadoc toolchain
~~~

**`JAVA_HOME`:** affects the JVM launching the Wrapper/client in typical setups.  
**`org.gradle.java.home`:** can configure the JVM for the Gradle Daemon.  
**`gradle-daemon-jvm.properties`:** daemon JVM criteria, carrying its own precedence order when present.  
**`java.toolchain`:** selects compiler/launcher for project Java tasks.  
**IDE Gradle JVM:** may differ from the terminal and must be compatible with the Gradle distribution.

### 4.1. Daemon JVM and Compiler Toolchain Can Differ

For example, the Daemon JVM runs Java 21, while the project selects the Java 17 compiler:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

This can be **valid and intentional**. Conversely, if the Daemon runs Java 11 which is unsupported by Gradle 9.9, the build fails before the Java 17 toolchain is selected.

### 4.2. Checking Which Toolchains Gradle Sees

~~~bash
./gradlew --version
./gradlew -q javaToolchains
~~~

**`--version`** reports on Gradle and its runtime JVM. **`javaToolchains`** lists JDK installations detected by Gradle, including version, vendor, path, and JDK/JRE status depending on Gradle version.

If Gradle reports no Java 17 toolchain:
- Install JDK 17 per policy.
- Check installation paths and auto-detection.
- Check whether vendor or architecture filters are overly restrictive.
- If auto-provisioning is desired, configure an appropriate **toolchain resolver / download repository**.
- Do not assume Gradle automatically downloads every JDK without a configured resolver.
- Do not use a Maven dependency repository to download a compiler JDK.

### 4.3. Java 17 and `--release`

`JavaCompile` toolchain chooses the compiler; to restrict APIs to a specific release, you can also use:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
~~~

In a project already selecting the Java 17 toolchain, this setting reinforces target compatibility. Using both together is not strictly required in every build; **toolchain** and **`--release`** solve related yet distinct problems.

### 4.4. Compiler Error Differs from Toolchain Error

If it reports:

~~~text
error: cannot find symbol
symbol:   method source()
location: class Greeter
~~~

`javac` already ran and is checking APIs/sources. This is not evidence of a missing toolchain. Inspect the selected `compileClasspath` and Java sources.

If it reports:

~~~text
No matching Java installation found for languageVersion=17
~~~

then Gradle could not select or provision an appropriate compiler/launcher. Do not edit `group:artifact:version` when the problem is a JDK.

### 4.5. Runtime-Incompatible Bytecode

Some Java class major versions:

| Java release | Major |
|---|---|
| 8 | 52 |
| 11 | 55 |
| 17 | 61 |
| 21 | 65 |

Classes compiled for Java 21 (major 65) cannot run on a Java 17 JVM (max major 61). **`UnsupportedClassVersionError`** is a runtime compatibility error, distinct from `javac`'s `error: cannot find symbol`.

## 5. Plugin Resolution: Plugin ID and Marker Artifact

### 5.1. `pluginManagement` Is a Separate Scope

Example `settings.gradle`:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'demo'
~~~

And consumer:

~~~groovy
plugins {
    id 'com.example.quality' version '1.2.0'
}
~~~

This is an illustrative snippet only; `com.example.quality` may not be published. Gradle normally looks up a plugin marker module with GAV of the form:

~~~text
com.example.quality:
com.example.quality.gradle.plugin:
1.2.0
~~~

The marker points to the implementation JAR and its dependencies. Therefore **Plugin ... was not found** can arise from:
- Wrong plugin ID or version.
- Missing plugin marker in the plugin repository.
- Plugin implementation JAR or transitive dependency unavailable.
- Plugin Portal or private mirror unreachable.
- `pluginManagement` repositories missing the source.
- Local plugin in an included build not properly registered via `includeBuild`.

### 5.2. Gradle Core Plugins Do Not Need External Markers

~~~groovy
plugins {
    id 'java'
    id 'application'
}
~~~

`java` and `application` are Gradle core plugins. If they fail to apply, inspect configuration, Gradle version, or plugin conflicts; **do not** jump immediately to blaming network plugin markers.

### 5.3. Why Doesn't `app.repositories` Fix Plugin Errors?

~~~groovy
repositories {
    mavenCentral()
}
~~~

This block configures **project dependencies** when placed in a project's `build.gradle`. It **does not replace `pluginManagement.repositories`** for `plugins` DSL requests.

If an internal plugin lives in a custom Maven repository, declare that source in `pluginManagement`; ensure valid marker and implementation artifacts exist or use `resolutionStrategy.useModule` per your plugin architecture. Do not paste Maven Central into every scope just to experiment.

### 5.4. Local Plugins and Included Builds

If you maintain plugin source in **`build-logic`**, settings can declare:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
    repositories {
        gradlePluginPortal()
    }
}
~~~

However, the `build-logic` directory, settings, and build files must exist and declare the proper plugin ID and `implementationClass`. Do not add `includeBuild` pointing to nonexistent paths as a magic fix for plugin errors.

### 5.5. Plugin Found, Yet Apply Fails

When the exception says **Failed to apply plugin**:
- The plugin marker and JAR likely resolved successfully.
- The failure lies in **`Plugin.apply`**, Gradle API compatibility, extension/task registration, lifecycle, or plugin ordering.
- Read the root `Caused by` from `--stacktrace`.
- Cross-check the Gradle Wrapper version against plugin compatibility docs.
- Verify the plugin is applied to the proper project role.
- Do not add repositories when the error is an `IllegalArgumentException` inside the plugin implementation.

### 5.6. Legacy `buildscript.repositories`

You may encounter legacy plugins loaded via:

~~~groovy
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath 'com.example:legacy-gradle-plugin:1.0.0'
    }
}
~~~

This is **buildscript classpath resolution**, separate from the application's `dependencies { implementation ... }`. If your organization uses internal plugins, inventory all scopes and do not assume one settings repository rule protects everything.

## 6. Repository Policy: URLs, Permissions, and Content Filters

A Groovy DSL settings file centralizing project repositories:

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}
~~~

**`FAIL_ON_PROJECT_REPOS`**: If a project or plugin adds repositories at project scope, Gradle fails configuration. This can be the intended enforcement of a security policy.

### 6.1. The Three `repositoriesMode` Values

| Mode | Meaning |
|---|---|
| **`PREFER_PROJECT`** | Project repositories take precedence when declared; usually the default |
| **`PREFER_SETTINGS`** | Settings repositories take precedence; warns if a project adds a repo |
| **`FAIL_ON_PROJECT_REPOS`** | Forbids projects/plugins from adding repos at project scope |

Do not turn off `FAIL_ON_PROJECT_REPOS` just to silence a plugin adding an unapproved source. Fix or move the repository declaration to align with settings policy.

### 6.2. Project, Plugin, Publishing, and Included Builds

| Where Declared | Purpose |
|---|---|
| `pluginManagement.repositories` | Plugin marker/implementation resolution |
| `dependencyResolutionManagement.repositories` | App/library project dependencies |
| `buildscript.repositories` | Legacy Gradle plugin/buildscript classpath |
| `publishing.repositories` | Target for uploading/releasing artifacts |
| included build settings | Plugins/dependencies of a separate included build |

Each scope must be reviewed independently. A plugin implementation module can reside in a different group from its marker group; filtering only the marker group is insufficient.

### 6.3. Common Repository Errors

| HTTP/Transport | Cause to Check |
|---|---|
| 401 | Missing or invalid credentials |
| 403 | Identity lacks permission |
| 404 | URL path/POM/JAR version absent |
| 407 | Proxy authentication |
| TLS PKIX | CA/certificate chain |
| Connection timeout | Network/firewall/DNS/proxy |
| Module not allowed by filter | Repository content ownership rule |
| Repository injection forbidden | `FAIL_ON_PROJECT_REPOS` |

Do not collapse every error into "wrong module version". When a private repository returns **401**, fix credentials/ACL rather than adding a public fallback with matching GAV.

### 6.4. `includeGroup` Differs from `exclusiveContent`

~~~groovy
repositories {
    maven {
        url = uri('https://repo.example.invalid/internal')
        content {
            includeGroup('com.example.internal')
        }
    }
    mavenCentral()
}
~~~

In this example, **`includeGroup`** only restricts the private repository here; it **does not automatically prevent** `mavenCentral` from serving the same group. For an exclusive internal namespace, use **`exclusiveContent`** in the appropriate scope or consistent exclusions on all public repositories.

~~~groovy
repositories {
    exclusiveContent {
        forRepository {
            maven {
                url = uri('https://repo.example.invalid/internal')
            }
        }
        filter {
            includeGroup('com.example.internal')
        }
    }
    mavenCentral()
}
~~~

The **`.invalid`** host is a placeholder with no real server. Do not run this example as a live network lab.

### 6.5. Repository Stickiness

The Gradle dependency cache stores metadata keyed by repository origin and applies repository stickiness. Reordering repositories does not always force artifacts to re-download from a different source. Use an isolated cache/user home when testing source routing, inspect logs and dependency verification, and **do not delete all of `~/.gradle`** as a first step.

## 7. Dependency Resolution: GAV, Versions, and Configurations

A Maven dependency request typically takes the form:

~~~text
group:artifact:version

edu.example.diagnostic:greeter:1.0.0
~~~

Gradle must find the right metadata/artifact in an approved source and select a version/variant compatible with the consumer.

### 7.1. Three Essential Reports

~~~bash
./gradlew :app:dependencies \
  --configuration compileClasspath --console=plain

./gradlew :app:dependencies \
  --configuration runtimeClasspath --console=plain

./gradlew :app:dependencyInsight \
  --dependency greeter \
  --configuration runtimeClasspath --console=plain
~~~

**`dependencies`** displays the dependency graph and selected versions; **`dependencyInsight`** explains why a particular module/version was selected. **Neither is a certificate of artifact provenance or checksums.**

### 7.2. Additional Reporting Tasks

~~~bash
./gradlew :app:resolvableConfigurations --console=plain
./gradlew :app:outgoingVariants --console=plain
./gradlew :app:buildEnvironment --console=plain
~~~

- **`resolvableConfigurations`:** resolvable configurations, attributes, and roles.
- **`outgoingVariants`:** variants published by a producer to consumers.
- **`buildEnvironment`:** legacy buildscript classpath dependencies, not `app.runtimeClasspath`.
- **`projects`/`tasks`:** whether the right projects/tasks are included and applied.

Reports depend on applied plugins and Gradle version; do not expect a project without a Java plugin to have `compileClasspath`.

### 7.3. Missing Module or Version Conflict?

**Missing module:** Cannot locate `group:artifact:version` in approved sources. Check GAV, POM/JAR, content filter, auth, proxy, and offline mode.

**Version conflict:** Multiple versions are requested; Gradle picks one via conflict resolution, constraints, platform BOM, locking, or force rules. Use `dependencyInsight`.

**Variant mismatch:** Module exists but attributes are incompatible (usage, category, library elements, Java target compatibility, capabilities, etc.). Use `outgoingVariants` and `resolvableConfigurations` instead of forcing an arbitrary version to bypass it.

### 7.4. `compileClasspath` vs. `runtimeClasspath`

- **`compileClasspath`:** APIs `javac` is allowed to see.
- **`runtimeClasspath`:** modules actually present when the app, `Test`, or `JavaExec` runs.
- **`compileOnly`:** not automatically included at runtime.
- **`runtimeOnly`:** runtime only.
- **`annotationProcessor`:** compile-time processors, distinct from `implementation`.
- **`api`** on `java-library`: public types exposed to downstream compilation.
- **`implementation`:** internal library dependencies.

An app can compile and PASS yet fail at runtime with **`NoClassDefFoundError`** because `runtimeClasspath` lacks the class. An app can compile against version A yet run against a different ABI JAR and throw **`NoSuchMethodError`**. Both errors require inspecting `runtimeClasspath`, not just `javac` logs.

### 7.5. Illustrative `dependencies` Report Tree

~~~text
+--- org.example:lib-a:1.0
|    \--- org.example:common:1.2 -> 1.4
\--- org.example:lib-b:2.0
     \--- org.example:common:1.4
~~~

The **`->`** mark means the selected version differs from the requested version. This is an **illustrative tree**, not lab output. Use `dependencyInsight` to learn the real reason; do not guess "the repo picked the highest version" in every case.

### 7.6. Do Not Mistake the Dependency Cache for the Remote Repository

Cached metadata can let an **`--offline`** build succeed even while the server is down. Conversely, a clean CI build can fail because the artifact is not yet cached. That is not evidence that task code differs.

## 8. Java Toolchain: Identifying Errors Accurately

In a Java build:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

If JDK 17 is requested but Gradle does not detect it:
- Check `./gradlew -q javaToolchains`.
- Check installation paths and vendor.
- Install the proper JDK or configure a trusted download resolver.
- Ensure the JVM running Gradle is compatible with the Wrapper version.
- Compare `JAVA_HOME`, `org.gradle.java.home`, and IDE Gradle JVM.
- Do not add a Maven dependency to "get `javac`".

### 8.1. `javac cannot find symbol` Does Not Prove a Missing JDK

If the compiler ran and reported a missing method:
- Check Java source calls and imports.
- Check the selected `compileClasspath` version.
- Check sources generated by `annotationProcessor`.
- Check public `api` vs. `implementation` dependency on the producer.

If the JAR you chose lacks that method, fix the source/API or pick a reviewed dependency version; **do not** disable the Java toolchain.

### 8.2. Runtime Bytecode Version

Common class file major versions:
- Java 8: 52.
- Java 11: 55.
- Java 17: 61.
- Java 21: 65.

If major version 65 bytecode runs on a Java 17 runtime, **`UnsupportedClassVersionError`** occurs. Fix the `JavaLauncher`/runtime or compile for a compatible target rather than switching repositories randomly.

## 9. IDE Sync: Why Does It Differ from the Command Line?

IDEs like IntelliJ IDEA and Eclipse/Buildship typically use the **Gradle Tooling API** to import the project model. The IDE may run Gradle on a different JVM than the shell and maintain cached source sets and indexes.

### 9.1. CLI PASSES, Yet IDE Shows Red Errors

Check:
1. Does the IDE use the **Gradle Wrapper** or global Gradle?
2. Is the IDE **Gradle JVM** compatible with the Wrapper version and aligned with CLI intent?
3. Do Project SDK, Module SDK, and language level match the Java toolchain?
4. Is the IDE linked to the proper root containing `settings.gradle`?
5. Did you Reload/Sync Gradle after modifying settings or build files?
6. Are generated sources and annotation processors recognized by the IDE?
7. Does the IDE Gradle sync log show a plugin error absent from the CLI?
8. Is the IDE cache/index stale?

If `./gradlew :app:compileJava` PASSES while the editor is red, prioritize **Gradle sync / IDE indexing** rather than changing dependencies randomly. Only invalidate/reindex IDE caches after confirming the CLI source model is sound.

### 9.2. IDE Run PASSES, Yet Gradle `test` FAILS

The IDE may use a separate classpath, Java launcher, working directory, env vars, or test runner. Compare:
- Main/test class.
- Gradle `testRuntimeClasspath`/`runtimeClasspath`.
- Gradle JVM/toolchain vs. IDE JDK.
- Environment variables / Java system properties.
- Test fixture and resource directories.
- Working directory.
- Test filters and reports.

**IDE test PASS does not substitute for CI Gradle test PASS.** Always run the exact Gradle task to compare results.

### 9.3. Android Builds Differ from a Java JVM Lab

Android Gradle Plugin has its own **AGP–Gradle–JDK** matrix, Android SDK, `compileSdk`, variants, and plugin model. This lab is pure Java 17 JVM; for Android, always consult the exact AGP version compatibility matrix before upgrading Gradle or the JDK.

## 10. Diagnostic Tools Reference Table

| Command | Use When | Does Not Directly Solve |
|---|---|---|
| `./gradlew --version` | Gradle/runtime JVM/Wrapper | Wrong GAV |
| `./gradlew help --stacktrace` | Settings/plugin/config errors | Java runtime behavior |
| `./gradlew projects` | Wrong module path/include | JAR checksum |
| `./gradlew :app:tasks --all` | Missing `run`/`check` task | Repository credentials |
| `./gradlew :app:buildEnvironment` | Buildscript classpath | App `runtimeClasspath` |
| `./gradlew :app:dependencies --configuration compileClasspath` | `javac` dependencies | Plugin marker origin |
| `./gradlew :app:dependencies --configuration runtimeClasspath` | Runtime dependencies | Whether tasks executed |
| `./gradlew :app:dependencyInsight --dependency greeter --configuration runtimeClasspath` | Version selection | Bytes provenance |
| `./gradlew :app:resolvableConfigurations` | Config attributes/roles | Java source error |
| `./gradlew :app:outgoingVariants` | Producer variants | Remote registry ACL |
| `./gradlew -q javaToolchains` | JDK availability/vendor/path | Missing Maven module |
| `./gradlew :app:run --dry-run` | Task graph | Main stdout |
| `./gradlew :app:run --stacktrace` | Exception chain | Auto-fixing root cause |
| `./gradlew :app:run --info` | Resolution/task info | Sharing unredacted logs |
| `./gradlew help --warning-mode all` | Deprecations | Auto-upgrading plugins |
| `./gradlew --stop` | Stopping the Gradle daemon | Clearing artifact cache |
| `./gradlew :app:run --offline` | Testing cached/local dependency behavior | Whether remote server is up |
| `./gradlew :app:run --refresh-dependencies` | Refreshing resolution metadata/artifact checks | Java compile syntax |
| `./gradlew :app:run --rerun-tasks` | Forcing task reruns | Re-selecting a GAV |
| `./gradlew :app:run --no-build-cache` | Disabling task output cache | Disabling up-to-date checks |
| `./gradlew :app:run --no-configuration-cache` | Disabling configuration cache reuse | Fixing wrong plugin ID |

**Warning:** `--debug` and `--scan` may reveal system details, project paths, logs, or sensitive data. Check policies before sharing Build Scans or logs outside the team.

## 11. Full Lab: Layer-by-Layer Failures with a Completely Offline Internal Artifact

Create **`diagnostic-layers-lab`**, consisting of:
- Root `settings.gradle` centralizing a local Maven repository.
- **`app`**, a Java 17 Gradle application project.
- Maven library GAV **`edu.example.diagnostic:greeter:1.0.0`** built by a Java 17 program under your control.
- Java application calling **`Greeter.source()`**.
- Task **`smokeCheck`** using `JavaExec` to run an assertion from the test source set.
- After establishing the baseline, controlled single edits demonstrate failures at each separate layer.

### 11.1. Requirements

- Full JDK 17 (`java`, `javac`).
- Compatible Gradle Wrapper, e.g., a Gradle 9.x release supporting JVM 17.
- No third-party Java dependencies needed; `JavaCompiler` and `JarOutputStream` are part of the JDK.
- No Maven Central access needed to resolve the lab's library.
- The Wrapper distribution may need network access if not yet cached on first run.
- Only edit and run fault experiments on a copy of the project; never apply broken configurations to production.

### 11.2. Directory Tree

~~~text
diagnostic-layers-lab/
├── settings.gradle
├── gradlew                       # once Wrapper is generated
├── gradlew.bat
├── gradle/wrapper/...
├── tools/
│   └── SeedLocalRepository.java
├── repos/training/              # generated by Seeder
│   └── edu/example/diagnostic/greeter/1.0.0/
│       ├── greeter-1.0.0.pom
│       └── greeter-1.0.0.jar
└── app/
    ├── build.gradle
    ├── src/main/java/demo/app/Main.java
    └── src/test/java/demo/app/AppCheck.java
~~~

### 11.3. `settings.gradle` (Groovy DSL)

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'diagnostic-layers-lab'
include 'app'

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        maven {
            name = 'TrainingLocal'
            url = uri(new File(settingsDir, 'repos/training'))

            content {
                includeGroup('edu.example.diagnostic')
            }
        }
    }
}
~~~

Significance:
- `application` is a core plugin, so the baseline needs no plugin marker download.
- `dependencyResolutionManagement` points only to the local Maven repository; `app` adds none of its own.
- The group filter matches the exact GAV the Seeder will generate.
- `FAIL_ON_PROJECT_REPOS` makes repository injection errors clearly observable.
- If the Seeder has not generated the POM/JAR yet, dependency resolution fails at the right layer.

### 11.4. `app/build.gradle`

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation 'edu.example.diagnostic:greeter:1.0.0'
}

tasks.register('smokeCheck', JavaExec) {
    group = 'verification'
    description = 'Verifies local Maven dependency at runtime'
    classpath = sourceSets.test.runtimeClasspath
    mainClass = 'demo.app.AppCheck'
}

tasks.named('check') {
    dependsOn tasks.named('smokeCheck')
}
~~~

- `application` provides the **`run`** task.
- Java toolchain 17 applies to compilation and plugin-supported Java launcher tasks.
- `JavaExec` `smokeCheck` runs a class in the test source set without needing JUnit.
- `check` `dependsOn` `smokeCheck` so `:app:check` verifies actual runtime behavior.
- No `repositories` block inside the project.

### 11.5. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import edu.example.diagnostic.Greeter;

public final class Main {
    private Main() {
    }

    public static String report() {
        return "status=READY\nsource=" + Greeter.source();
    }

    public static void main(String[] args) {
        System.out.println(report());
    }
}
~~~

### 11.6. `app/src/test/java/demo/app/AppCheck.java`

~~~java
package demo.app;

public final class AppCheck {
    private AppCheck() {
    }

    public static void main(String[] args) {
        String expected = "status=READY\nsource=local-maven";

        if (!expected.equals(Main.report())) {
            throw new AssertionError("Unexpected dependency source");
        }

        System.out.println("check=PASS");
    }
}
~~~

`AppCheck` performs a real assertion, not just a `println`. If the library returns a different string, `smokeCheck` fails.

### 11.7. `tools/SeedLocalRepository.java`

Builds the JAR and Maven POM using the Java 17 standard library without downloading external code:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;

import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

public final class SeedLocalRepository {
    private SeedLocalRepository() {
    }

    public static void main(String[] args) throws Exception {
        Path temp = Files.createTempDirectory("gradle-layers-");
        Path javaFile = temp.resolve(
                "src/edu/example/diagnostic/Greeter.java"
        );
        Path classes = temp.resolve("classes");
        Files.createDirectories(javaFile.getParent());
        Files.createDirectories(classes);

        String source = """
                package edu.example.diagnostic;

                public final class Greeter {
                    private Greeter() {
                    }

                    public static String source() {
                        return "local-maven";
                    }
                }
                """;

        Files.writeString(
                javaFile, source, StandardCharsets.UTF_8
        );

        JavaCompiler compiler =
                ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Need a JDK with JavaCompiler"
            );
        }

        int result = compiler.run(
                null, null, null,
                "--release", "17",
                "-encoding", "UTF-8",
                "-d", classes.toString(),
                javaFile.toString()
        );
        if (result != 0) {
            throw new IllegalStateException(
                    "javac exit code " + result
            );
        }

        Path module = Path.of(
                "repos/training/edu/example/diagnostic/"
                    + "greeter/1.0.0"
        );
        Files.createDirectories(module);

        Path jar = module.resolve("greeter-1.0.0.jar");
        Path bytecode = classes.resolve(
                "edu/example/diagnostic/Greeter.class"
        );

        try (JarOutputStream output =
                new JarOutputStream(Files.newOutputStream(jar))) {
            JarEntry entry = new JarEntry(
                    "edu/example/diagnostic/Greeter.class"
            );
            entry.setTime(0L);
            output.putNextEntry(entry);
            Files.copy(bytecode, output);
            output.closeEntry();
        }

        String pom = """
                <?xml version="1.0" encoding="UTF-8"?>
                <project xmlns="http://maven.apache.org/POM/4.0.0">
                  <modelVersion>4.0.0</modelVersion>
                  <groupId>edu.example.diagnostic</groupId>
                  <artifactId>greeter</artifactId>
                  <version>1.0.0</version>
                  <packaging>jar</packaging>
                </project>
                """;

        Files.writeString(
                module.resolve("greeter-1.0.0.pom"),
                pom,
                StandardCharsets.UTF_8
        );

        System.out.println("seed=OK");
    }
}
~~~

**Code review checks:** 
- `JavaCompiler` from **`ToolProvider`** requires a full JDK, not a JRE lacking `javac`.
- `--release 17` pins the compiled API/bytecode target.
- POM path follows the Maven `group/artifact/version` layout.
- `JarOutputStream` writes the exact `Greeter.class` entry.
- `Greeter.source()` merely returns a constant `String`, completely benign.
- The Seeder prints exactly one line **`seed=OK`** upon completion.

### 11.8. Compiling the Seeder on Linux/macOS

~~~bash
mkdir -p tools/classes
javac --release 17 -encoding UTF-8 \
  -d tools/classes tools/SeedLocalRepository.java

java -cp tools/classes SeedLocalRepository
~~~

**Exact stdout:**

~~~text
seed=OK
~~~

### 11.9. Compiling the Seeder on Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force tools\classes | Out-Null
javac --release 17 -encoding UTF-8 -d tools\classes tools\SeedLocalRepository.java
java -cp tools\classes SeedLocalRepository
~~~

**Stdout:**

~~~text
seed=OK
~~~

### 11.10. Verifying the JAR/POM

Linux/macOS:

~~~bash
jar --list --file \
  repos/training/edu/example/diagnostic/greeter/1.0.0/greeter-1.0.0.jar
~~~

Windows PowerShell:

~~~powershell
jar --list --file repos\training\edu\example\diagnostic\greeter\1.0.0\greeter-1.0.0.jar
~~~

Required entry:

~~~text
edu/example/diagnostic/Greeter.class
~~~

If missing, inspect the Seeder stdout, exit code, and JDK before moving on to Gradle repository resolution.

### 11.11. Running Gradle Reports Sequentially

~~~bash
./gradlew --version
./gradlew help --console=plain
./gradlew projects --console=plain
./gradlew :app:tasks --all --console=plain

./gradlew :app:dependencies \
  --configuration compileClasspath --console=plain

./gradlew :app:dependencies \
  --configuration runtimeClasspath --console=plain

./gradlew :app:dependencyInsight \
  --dependency greeter \
  --configuration runtimeClasspath --console=plain

./gradlew -q javaToolchains
./gradlew :app:run --quiet
./gradlew :app:smokeCheck --quiet
./gradlew :app:check --console=plain
~~~

**Stdout of `app/Main.main` alone when running `:app:run --quiet`:**

~~~text
status=READY
source=local-maven
~~~

**Stdout of `AppCheck.main` alone when running `:app:smokeCheck --quiet`:**

~~~text
check=PASS
~~~

Gradle `:app:check` may print task outcomes, `BUILD SUCCESSFUL`, and console logs; do not mix those into the Java stdout.

### 11.12. Windows PowerShell

~~~powershell
.\gradlew.bat --version
.\gradlew.bat help --console=plain
.\gradlew.bat projects --console=plain
.\gradlew.bat :app:tasks --all --console=plain
.\gradlew.bat :app:dependencies --configuration runtimeClasspath
.\gradlew.bat :app:dependencyInsight --dependency greeter --configuration runtimeClasspath
.\gradlew.bat -q javaToolchains
.\gradlew.bat :app:run --quiet
.\gradlew.bat :app:smokeCheck --quiet
~~~

PowerShell runs the batch Wrapper **`.\gradlew.bat`**; do not invoke `./gradlew` shell script unless using Bash or WSL.

## 12. Verifying Independently with Standalone `javac`/`java`

After running the Seeder, you can prove the Java source and JAR work **outside Gradle**. This check helps when Gradle compilation fails and you want to verify whether the fault lies in the repository or toolchain.

### 12.1. Linux/macOS

~~~bash
mkdir -p build/manual

javac --release 17 \
  -cp repos/training/edu/example/diagnostic/greeter/1.0.0/greeter-1.0.0.jar \
  -d build/manual \
  app/src/main/java/demo/app/Main.java

java -cp "build/manual:repos/training/edu/example/diagnostic/greeter/1.0.0/greeter-1.0.0.jar" \
  demo.app.Main
~~~

**Stdout:**

~~~text
status=READY
source=local-maven
~~~

### 12.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force build\manual | Out-Null
javac --release 17 -cp repos\training\edu\example\diagnostic\greeter\1.0.0\greeter-1.0.0.jar -d build\manual app\src\main\java\demo\app\Main.java
java -cp "build\manual;repos\training\edu\example\diagnostic\greeter\1.0.0\greeter-1.0.0.jar" demo.app.Main
~~~

Windows separates classpath entries with **`;`**, Linux/macOS with **`:`**. Manual compilation does not replace Gradle task graph or repository policy tests, yet helps isolate a single layer.

## 13. Controlled Fault Injection Tests

**Change only one thing per test, inside a copy of the lab.** After observing the failure, revert it and re-run `:app:run` and `:app:smokeCheck`. Each scenario explains the failure layer, investigative command, and remediation; none require contacting untrusted external services.

### 13.1. Wrong Plugin ID: Plugin Resolution

In `app/build.gradle`, temporarily change:

~~~groovy
plugins {
    id 'application'
    id 'edu.example.plugin-does-not-exist' version '0.0.1'
}
~~~

Run:

~~~bash
./gradlew help --stacktrace --console=plain
~~~

**Expected:** Gradle reports it cannot resolve the plugin ID/version/marker. If the Plugin Portal is reachable, Gradle may perform a lookup; this is not part of the offline baseline.

**Resolution:** Check plugin ID/version and `pluginManagement.repositories`/`includeBuild`. **Do not** add `mavenCentral` to application project repositories to fix the `plugins` DSL.

### 13.2. Forbidden Repository Injection

In `app/build.gradle`, temporarily add:

~~~groovy
repositories {
    mavenCentral()
}
~~~

Run:

~~~bash
./gradlew help --stacktrace --console=plain
~~~

**Expected:** Configuration fails due to **`FAIL_ON_PROJECT_REPOS`**. This is the policy working as intended.

**Resolution:** Remove project repositories and declare approved sources in `settings` if genuinely needed. Never bypass enforcement without review.

### 13.3. Wrong Dependency Version

Temporarily edit:

~~~groovy
dependencies {
    implementation 'edu.example.diagnostic:greeter:9.9.9'
}
~~~

Run:

~~~bash
./gradlew :app:compileJava --stacktrace --info
~~~

**Expected:** The local repo only contains version `1.0.0`, so version `9.9.9` cannot resolve. Plugin application already succeeded; the failure is at **GAV/artifact resolution**, not the Java toolchain.

### 13.4. Wrong Repository Directory

Temporarily change the settings repository URL:

~~~groovy
maven {
    name = 'TrainingLocal'
    url = uri(new File(settingsDir, 'repos/not-existing'))
    content {
        includeGroup('edu.example.diagnostic')
    }
}
~~~

Run a build with a temporary Gradle User Home and clean repository to avoid cached origin entries. Without the artifact, resolution must fail. **Do not** "fix" it by adding a public repository containing an internal GAV.

### 13.5. Requesting an Unavailable Toolchain

In `app/build.gradle`:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(99)
    }
}
~~~

**99 is intentionally invalid to trigger the error**, not a recommended Java version. Run:

~~~bash
./gradlew -q javaToolchains
./gradlew :app:compileJava --stacktrace --info
~~~

Without JDK 99 and without a resolver that can provision it, Gradle reports a missing toolchain. Restore version to 17 and ensure JDK 17 is available.

**Do not** change dependency versions to fix this.

### 13.6. Java API Compile Error

Temporarily edit `Main.report()`:

~~~java
return "status=READY\nsource=" + Greeter.unknownMethod();
~~~

Run:

~~~bash
./gradlew :app:compileJava --stacktrace
~~~

**Expected:** `javac` error: `cannot find symbol method unknownMethod()`. This is a **source/API** failure with the JAR present, not a plugin marker or TLS error.

Restore **`Greeter.source()`**.

### 13.7. Nonexistent `:app:run` Task

Temporarily replace `application` with `java`:

~~~groovy
plugins {
    id 'java'
}
~~~

Run:

~~~bash
./gradlew :app:run --stacktrace
~~~

The `java` plugin does not create the Application **`run`** task, so the failure is **task model / plugin selection**. No JVM or repository changes are needed.

### 13.8. Wrapper Cannot Find `java`

In an isolated test shell, if `JAVA_HOME` points to a bogus path with no `java` executable, the Wrapper script fails **before settings**. Never modify system-wide `JAVA_HOME` to test on your main machine; only test in a disposable shell.

After restoring `JAVA_HOME`, run `java -version`, `javac -version`, and `./gradlew --version`. Once all three PASS, continue from `settings`.

### 13.9. Runtime Failure Even Though Compile PASSES

Conceptual scenario: if `compileClasspath` includes `Greeter.source()` yet `runtimeClasspath` resolves a different JAR lacking that method, `JavaExec` throws **`NoSuchMethodError`**. If the class is completely absent at runtime, it throws **`NoClassDefFoundError`**.

The baseline lab intentionally avoids swapping the runtime JAR to avoid caching two artifacts under the same GAV in the Gradle dependency cache. In real incidents, compare `runtimeClasspath`/`compileClasspath` and verification metadata instead of blindly running **`--refresh-dependencies`**.

## 14. Using Flags Properly When Suspecting Cache or Environment Issues

| Flag | What It Does | What It Does Not Do |
|---|---|---|
| **`--refresh-dependencies`** | Refreshes resolution metadata/artifact checks | Does not fix wrong plugin IDs or Java syntax errors |
| **`--offline`** | Avoids remote network resolution | Does not synthesize missing cached artifacts |
| **`--rerun-tasks`** | Forces tasks to re-execute when applicable | Does not change the selected dependency GAV |
| **`--no-build-cache`** | Skips task output build cache | Does not disable `UP-TO-DATE` checks |
| **`--no-configuration-cache`** | Does not reuse configuration state | Does not add a JDK toolchain |
| **`--stop`** | Stops the Gradle daemon | Does not delete remote repo caches |
| **`--stacktrace`** | Shows exception chains | Does not fix source code |
| **`--info`** | Logs extra task/resolution context | Should not be shared raw if it contains secrets |
| **`--warning-mode all`** | Shows warnings and deprecations | Does not auto-upgrade plugins |
| **`--dry-run`** | Prints the task graph | Does not execute Java `Main.main` |

If a task reports `UP-TO-DATE` and you want to verify the task action runs for real, use `--rerun-tasks` deliberately. If a remote artifact resolves to the wrong version due to a lockfile, fix the lock/dependency policy; `--rerun-tasks` does not alter the dependency graph.

### 14.1. When Is `--refresh-dependencies` Useful?

- A changing/`SNAPSHOT` artifact was updated.
- Module metadata was just published.
- A repository or proxy previously returned stale/broken metadata.
- You need to inspect whether the local cache has a stale or incorrect origin.

**Do not automatically delete `~/.gradle`**. The dependency cache retains repository origin metadata; preserve that evidence when investigating an artifact from an untrusted source.

### 14.2. When Is `--no-configuration-cache` Useful?

If a task action violates Configuration Cache requirements or a plugin holds unsupported state, disabling the cache temporarily helps compare behavior. That is a diagnostic workaround; the durable fix is updating the plugin/task model—avoid holding `Project` references inside task actions and use managed task inputs/outputs where appropriate.

### 14.3. When Is `--stop` Useful?

When changing Daemon JVM criteria/JVM args or when a daemon is hung, stopping the daemon ensures the new configuration takes effect. Do not treat `--stop` as a fix for every `ModuleNotFoundException`.

## 15. Ordered Checklist for Plugin Failures

1. Is the plugin ID **core** or **external**?
2. If external, is that version actually published?
3. Is the plugin request in the `plugins` DSL or legacy `buildscript.classpath`?
4. Does **`pluginManagement.repositories`** include an approved source?
5. Does the plugin marker have the right GAV?
6. Which implementation artifact does the marker POM point to?
7. Are the implementation JAR and transitives available with proper permissions?
8. If it is a local plugin, is `includeBuild('build-logic')` using the right path?
9. Is the plugin applied to the proper project role?
10. Does the plugin require another plugin to be applied first?
11. Is the Gradle Wrapper version compatible with the plugin API?
12. Did the failure occur during marker resolution or inside `Plugin.apply`?
13. Is project repository injection blocked by settings?
14. Does the IDE use the same Gradle Wrapper and Gradle JVM?
15. Can it be reproduced with `./gradlew help --stacktrace`?

**Anti-pattern:** adding `afterEvaluate { ... }` to fix plugin not found. Plugin markers must resolve **before** callbacks are registered; `afterEvaluate` never resolves missing plugin sources.

## 16. Ordered Checklist for Dependency Failures

1. Is this an external GAV or a `project(':module')` dependency?
2. Does the project/configuration exist and is it resolvable?
3. Is the error on `compileClasspath`, `runtimeClasspath`, or `annotationProcessor`?
4. Are GAV `group`/`artifact`/`version` exact?
5. Are the POM, Gradle Module Metadata, and JAR present in the repository?
6. Are repository URL, TLS, credentials, and ACL accurate?
7. Do content `include`/`exclude` rules permit the namespace?
8. Did dynamic versions, constraints, platform BOMs, or locking select a different version?
9. Are there duplicate modules, capabilities, or variants?
10. Are Java target compatibility attributes valid?
11. Is `api` vs. `implementation` separation hiding a type from the consumer?
12. Was `compileOnly` mistakenly used for a library needed at runtime?
13. Are annotation processors declared in the right configuration?
14. Is Maven Local or an old cached origin selecting the wrong artifact?
15. Did dependency verification checksum or signature checks mismatch?
16. Did you run `dependencyInsight` on the right configuration?
17. Is there a negative test verifying missing trusted private modules fail closed?
18. Did you test in a clean CI workspace so local cache does not hide the bug?

**Remember:** `dependencyInsight` explains **why a version was selected**, not **who published the JAR** or whether the bytes are authentic. When suspecting supply-chain tampering, use dependency verification/provenance and incident response.

## 17. Ordered Checklist for Toolchain Failures

1. Does `./gradlew --version` show a JVM supported by the Gradle version?
2. Do `java -version` and `javac -version` run?
3. Which JDKs does `./gradlew -q javaToolchains` list?
4. Which version does the Java toolchain spec request?
5. Are vendor or implementation filters too strict?
6. Under which path is the JDK installed, and does Gradle scan that path?
7. Is a toolchain download resolver configured if auto-provisioning is needed?
8. Does CI allow internet access or toolchain provisioning?
9. Does the IDE Gradle JVM differ from the terminal Daemon JVM?
10. Do `org.gradle.java.home` or daemon criteria override it?
11. Do plugins override `JavaCompile.javaCompiler` or `JavaExec.javaLauncher`?
12. Does the bytecode major version exceed the runtime target?
13. Is `options.release` compatible with the target APIs?
14. Is the error a missing toolchain or `javac cannot find symbol`?
15. Is another service process on CI using an older JDK version?

**Do not treat a single JDK as the answer for every layer.** The JVM running Gradle and the Java compiler toolchain can differ intentionally.

## 18. Troubleshooting 24 Real-World Scenarios

### 1 — `./gradlew` Permission denied

**Layer:** Shell/Wrapper. Check executable mode and run `chmod +x` on Unix. Do not touch POMs.

### 2 — `GradleWrapperMain` not found

**Layer:** Wrapper files. Restore a trusted `gradle-wrapper.jar` and verify integrity/commit.

### 3 — Gradle runtime does not support Java version

**Layer:** Daemon/client JVM. Check the compatibility matrix and Wrapper version; switch the JVM running Gradle per policy.

### 4 — External plugin not found

**Layer:** Plugin marker. Check plugin ID/version, `pluginManagement` repositories, and marker publication.

### 5 — Plugin marker exists but implementation fails to download

**Layer:** Plugin implementation dependency. Check implementation GAV/transitives, repositories, and permissions.

### 6 — Plugin apply throws extension error

**Layer:** Plugin configuration. Read `Caused by`, Gradle API version, plugin ordering, and typed extensions.

### 7 — Project repo injection blocked

**Layer:** Settings repository policy. Move the approved repo into settings rather than disabling enforcement unconditionally.

### 8 — GAV missing

**Layer:** Artifact resolution. Check group/name/version/POM/JAR and approved repos.

### 9 — Private Maven 401/403

**Layer:** Auth/ACL. Check CI secrets/permissions; do not add a public fallback.

### 10 — `PKIX path building failed`

**Layer:** TLS/CA. Fix certificate/proxy trust chains; never disable TLS verification.

### 11 — Maven module exists yet `--offline` fails

**Layer:** Local cache; offline builds do not fetch missing remote artifacts. Allow online access per policy when needed.

### 12 — `dependencyInsight` does not show expected module

**Layer:** Wrong configuration, project, or module query. Check the `dependencies` tree and selected configuration.

### 13 — Higher version selected than requested

**Layer:** Dependency conflict/constraints/platform. Use `dependencyInsight`; do not blindly force a version.

### 14 — No matching variant

**Layer:** Attribute matching. Compare consumer attributes and producer `outgoingVariants`.

### 15 — `javac cannot find symbol`

**Layer:** Source/API/`compileClasspath`. Check imports, method signatures, codegen, and JAR APIs.

### 16 — No matching Java installation

**Layer:** Toolchain resolver. Check `javaToolchains`, version/vendor/provisioning.

### 17 — `UnsupportedClassVersionError`

**Layer:** Bytecode/runtime JVM. Pick the proper `JavaLauncher` or compile with a compatible target.

### 18 — `NoClassDefFoundError`

**Layer:** Runtime classpath. Check `runtimeOnly`/`compileOnly` and the selected JAR.

### 19 — `NoSuchMethodError`

**Layer:** Runtime binary API mismatch. Compare `compileClasspath` vs. `runtimeClasspath`/locks.

### 20 — IDE is red, `./gradlew compileJava` PASSES

**Layer:** IDE sync/SDK/index. Pick the right Wrapper/JVM, reload Gradle, and check source roots.

### 21 — IDE Run PASSES, `:app:check` FAILS

**Layer:** Different launcher, classpath, working directory, or test runner. Compare runtime environment and tests.

### 22 — Daemon JVM differs from `JAVA_HOME`

**Layer:** `org.gradle.java.home`, Daemon criteria, or IDE Tooling API. Check precedence rules.

### 23 — Configuration Cache reports task action reads `Project`

**Layer:** Custom task design. Use managed `@Input`/`@Output` properties and `Provider` wiring instead of disabling cache permanently.

### 24 — `--refresh-dependencies` does not fix wrong plugin ID

**Layer:** Wrong diagnostic flag. Fix the plugin marker/source properly; refreshing dependencies will not create an unpublished plugin.

## 19. CI Incident Runbook

A reproducible CI failure report should record:

- **Git commit SHA** and branch/PR reference.
- **Command** and **task path**.
- **Gradle Wrapper version**.
- **Gradle runtime JVM** and **toolchain version/vendor**.
- OS/architecture/CI runner class.
- Layer classification and **root `Caused by`**.
- Exact requested plugin ID or GAV (if permitted).
- Configuration: `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, `pluginManagement`, etc.
- Approved repository category/host redacted per policy.
- Comparison between **local/IDE and CI**.
- Diagnostic commands attempted and each command's result.
- Cache state/flags affecting reproduction.
- Test reports / task outcomes.
- Applied fix and passing re-run command.

Never post credentials, authenticated URLs, access tokens, or unredacted logs to public issues or Build Scans. A checksum/signature mismatch or suspected dependency confusion may be a **supply-chain incident**: stop and verify from an independent source rather than updating hashes to match a suspicious artifact.

### 19.1. Ordered Reproduction

~~~bash
./gradlew --version
./gradlew help --stacktrace --console=plain
./gradlew projects --console=plain
./gradlew :app:dependencies \
  --configuration runtimeClasspath --console=plain
./gradlew -q javaToolchains
./gradlew :app:compileJava --stacktrace --console=plain
./gradlew :app:run --stacktrace --console=plain
~~~

Do not run dozens of unrelated commands if an early step clearly fails; advance to the next layer only after the earlier layer is verified sound.

### 19.2. CI Gates by Layer

| Gate | When Needed |
|---|---|
| Wrapper URL/integrity verification | Every CI run |
| Gradle/JDK version check | CI image updates |
| `./gradlew help` | Settings/plugins sanity |
| `./gradlew projects` | Multi-module include validation |
| Plugin source/marker verification | Changes to `pluginManagement`/`build-logic` |
| Dependency verification/locking | Changes to repos/versions |
| `javaToolchains` inventory | Changes to JDK/toolchain resolver |
| `compileJava` + tests | PRs per impact policy |
| Runtime smoke/integration | Main/release |
| IDE sync validation if automated | IDE/plugin integration changes |

## 20. Pre-Closure Diagnostic Checklist

1. Recorded the exact command and first error?
2. Separated Wrapper, JVM, plugin, repository, dependency, toolchain, source, and IDE layers?
3. Gradle Wrapper is pinned and runnable?
4. Client/Daemon JVM has a compatible version?
5. `settings.gradle` includes the right projects?
6. Plugin ID, version, marker, and source are valid?
7. Plugin applies cleanly without missing extensions?
8. Repository policy sits in the proper resolution scope?
9. Project repository injection is handled properly?
10. Private repository TLS, credentials, and ACL are valid?
11. GAV, POM, JAR, and metadata come from approved sources?
12. `compileClasspath` and `runtimeClasspath` inspected separately?
13. Version conflicts, constraints, and locking explained?
14. Consumer and producer variants compatible?
15. `javaToolchains` lists the required JDK/toolchain?
16. Compiler error accurately traced to source/API rather than blamed on toolchain?
17. Runtime class file and API versions compatible?
18. IDE import uses the right Wrapper and Gradle JVM?
19. Cache flags used with their true semantics?
20. Avoided wiping caches or disabling security unnecessarily?
21. Re-ran the exact originally failing command?
22. Smoke/tests actually executed and PASSED?
23. Logs redacted of private paths and secrets?
24. Brief runbook/fix note documented for the team?

## 21. Exercises and Answers

**Exercise 1.** Why shouldn't you run `dependencyInsight` if `./gradlew --version` already fails?  
**Answer:** Gradle has not even bootstrapped/started its runtime cleanly, so dependency reporting cannot run reliably.

**Exercise 2.** Does adding `mavenCentral` to `app.repositories` fix `Plugin not found` in the `plugins` DSL?  
**Answer:** No; check `pluginManagement.repositories`, the marker, and the version.

**Exercise 3.** Does the `application` plugin need to download a marker from the Plugin Portal?  
**Answer:** No, it is a core Gradle plugin.

**Exercise 4.** What is the marker GAV for `com.example.quality` version `1.2.0`?  
**Answer:** `com.example.quality:com.example.quality.gradle.plugin:1.2.0`.

**Exercise 5.** The plugin marker exists, yet `Plugin.apply` fails—is that still a marker-resolution error?  
**Answer:** No; inspect the plugin implementation/configuration stacktrace.

**Exercise 6.** What does `FAIL_ON_PROJECT_REPOS` do?  
**Answer:** Forbids projects/plugins from adding repositories in the project dependency scope without altering `pluginManagement` policy.

**Exercise 7.** If a GAV is missing in the local Maven lab, what should you check?  
**Answer:** The Seeder, POM/JAR path, `group`/`artifact`/`version`, and settings repositories/filters.

**Exercise 8.** Do `--refresh-dependencies` and `--rerun-tasks` do the same thing?  
**Answer:** No; the first refreshes dependency resolution, while the second forces task execution.

**Exercise 9.** Does `--no-build-cache` disable `UP-TO-DATE`?  
**Answer:** No; `UP-TO-DATE` checks are independent of the Build Cache.

**Exercise 10.** Do `--version` and `javaToolchains` answer the same question?  
**Answer:** No; one reports the Gradle runtime, while the other inventories JDK toolchains.

**Exercise 11.** Daemon runs Java 21, toolchain is 17—is that necessarily wrong?  
**Answer:** No; that can be an intentional configuration.

**Exercise 12.** If `JAVA_HOME=17` is set, is the task compiler guaranteed to be Java 17?  
**Answer:** No; toolchain specs, Gradle Daemon settings, IDE settings, or plugins may select differently.

**Exercise 13.** Does `cannot find symbol` necessarily mean a missing JDK?  
**Answer:** No; source code, APIs, and `compileClasspath` are usually where to investigate.

**Exercise 14.** Should a variant mismatch be fixed by forcing an arbitrary version?  
**Answer:** No; inspect attributes and producer variants.

**Exercise 15.** Compile PASSES, run throws `NoClassDefFoundError`—what should you inspect?  
**Answer:** `runtimeClasspath` and packaging/runtime dependencies.

**Exercise 16.** Where does `greeter:1.0.0` come from in the lab?  
**Answer:** The local Maven repository `repos/training` created by `SeedLocalRepository`.

**Exercise 17.** Before running the Seeder, at which layer does `app:run` fail?  
**Answer:** Dependency/artifact resolution, because the local repo lacks the POM/JAR.

**Exercise 18.** Does changing the `greeter` version to `9.9.9` break the core `application` plugin?  
**Answer:** No; the GAV simply fails to resolve in the repo holding `1.0.0`.

**Exercise 19.** What happens when `app` adds `repositories` under `FAIL_ON_PROJECT_REPOS`?  
**Answer:** Configuration fails per repository policy.

**Exercise 20.** If you only apply the `java` plugin, does `:app:run` exist automatically?  
**Answer:** No; the `application` plugin provides the `run` task.

**Exercise 21.** Can a Java 17 runtime load class major version 65?  
**Answer:** No, 65 is Java 21 bytecode.

**Exercise 22.** Can IDE Run PASS substitute for Gradle `test` PASS?  
**Answer:** No; classpaths, JVMs, and test runners can differ.

**Exercise 23.** IDE sync fails while CLI PASSES—what three things do you compare first?  
**Answer:** Wrapper distribution, IDE Gradle JVM, and the IDE sync error/root project model.

**Exercise 24.** Why shouldn't you delete `~/.gradle` right away?  
**Answer:** You risk losing diagnostic evidence, incurring long downloads, and still not fixing the real source, API, or policy bug.

**Exercise 25.** Does `--offline` PASS prove remote repository TLS is currently healthy?  
**Answer:** No; the build may be using cached or local artifacts.

**Exercise 26.** Does `dependencyInsight` prove an artifact's checksum and provenance?  
**Answer:** No; separate dependency verification and source auditing are needed.

**Exercise 27.** On internal repo 401, should you add a public fallback?  
**Answer:** No; fix credentials and ACLs for the trusted source.

**Exercise 28.** On a checksum mismatch, what must you NOT do?  
**Answer:** Do not update verification metadata to match a suspicious artifact or disable verification.

**Exercise 29.** Does `--dry-run :app:run` execute `Main.main`?  
**Answer:** No; it only shows the task graph.

**Exercise 30.** What does a good ticket need when CI fails differently from local?  
**Answer:** Commit, command, Gradle/JDK/toolchain, selected configuration/GAV, redacted logs, failing task, and reproduction steps.

## 22. Official References

- [Gradle User Manual — Troubleshooting Builds](https://docs.gradle.org/current/userguide/troubleshooting.html): failure classification, stacktraces, Build Scans, and environment.
- [Gradle User Manual — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `help`/`projects`/`tasks`/`dependencies`/`dependencyInsight`/`buildEnvironment`.
- [Gradle User Manual — Gradle Command Line](https://docs.gradle.org/current/userguide/gradle_command_line.html): flags, `--refresh-dependencies`, `--offline`, `--dry-run`, `--info`.
- [Gradle User Manual — Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): Wrapper files, distribution, integrity, and version pins.
- [Gradle User Manual — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): supported Gradle runtime and Java versions.
- [Gradle User Manual — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): client/daemon JVM and criteria.
- [Gradle User Manual — Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): `JavaCompiler`/`JavaLauncher`, detection/provisioning, `javaToolchains`.
- [Gradle User Manual — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): plugin marker artifacts, `pluginManagement`/`includeBuild`.
- [Gradle User Manual — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_adv.html): plugin vs. project dependency scopes.
- [Gradle User Manual — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `RepositoriesMode` policy.
- [Gradle User Manual — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencyInsight`/constraints/selected versions.
- [Gradle User Manual — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): consumer/producer attributes and variant matching.
- [Gradle User Manual — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): offline, cache origin, and refresh.
- [Gradle User Manual — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verification metadata and integrity.
- [Gradle User Manual — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration model reuse.
- [Gradle User Manual — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` classpath.
- [Gradle User Manual — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): test source sets and `Test` tasks.
- [Gradle User Manual — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): Gradle properties, `JAVA_HOME`, environment precedence.

**Remember:** Follow the layers **Wrapper/runtime JVM → settings/plugin marker → plugin implementation → repository policy → dependency/variant → toolchain → javac/runtime → IDE sync**. No single command answers every question: `--version` tells you the Gradle JVM, `dependencyInsight` explains the selected module, `javaToolchains` inventories JDKs, `compileJava` verifies API/sources, and `:app:run` verifies runtime. Never disable TLS/verification, add arbitrary public repositories, or wipe system-wide caches; fix the cause at the right layer and re-run both the failing command and behavioral tests.