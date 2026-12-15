# Checking the JDK Across Terminal, IDE, Build, and Tests

A Java project can use multiple JDKs within a single workflow: the terminal selects the `java` command via `PATH`, the IDE has its project JDK, Maven or Gradle has a JVM running the build tool itself and a separate compilation toolchain, while the test process may run on yet another JVM. Therefore, seeing `java --version` return the expected version is not enough to conclude that the entire environment is using the right JDK.

This hands-on guide helps identify the actual JDK at each layer, verify the ability to compile and run a program, and synchronize the configuration with the Java version required by the project. The examples use Java 26 as the target level; if a project targets a different level, replace `26` with the corresponding version.

## 1. Distinguishing Where the JDK Is Selected

| Component | Role | Primary Check Method |
|---|---|---|
| Installed JDK on machine | Development toolkit, including the JVM and tools such as `java`, `javac`, `jshell` | Check executable paths and `JAVA_HOME` |
| Terminal | Runs commands according to the directory order in the current shell's `PATH` | `java --version`, `javac --version`, `where.exe`, or `type -a` |
| IDE | Provides the JDK for code analysis, compilation, or running applications per IDE settings | Project SDK, module SDK, compiler, and run configuration |
| Maven/Gradle | JVM running the build tool itself; can select a separate compilation JDK via toolchain | `mvnw -v`, `gradlew --version`, toolchain configuration |
| Test JVM | JVM executing the tests; may differ from the JVM running Maven/Gradle | Inspect `java.home` and `java.version` directly inside a test |

A JDK is the appropriate choice for a development environment. Modern JDK distributions already contain the runtime needed to run Java applications; there is no need to look for a standalone JRE package for standard development workflows.

Three concepts need to be distinguished:

- `JAVA_HOME` is an environment variable pointing to the JDK root directory. The path does not end with `bin`.
- `PATH` determines which `java` or `javac` executable the shell finds first. If another JDK appears before `JAVA_HOME/bin`, the `java` command may still run that JDK.
- A toolchain is a build configuration used to select the JDK for compilation or test execution tasks. The toolchain can differ from the JDK running Maven or Gradle itself.

## 2. Identifying Which JDK the Terminal Is Using

Open a new terminal after installing a JDK or modifying environment variables. Run the following commands and record the returned versions and paths.

### Windows PowerShell

~~~powershell
java --version
javac --version

$env:JAVA_HOME
Get-Command java, javac -All | Format-Table Name, CommandType, Source -AutoSize
where.exe java
where.exe javac

$env:Path -split ';'

java -XshowSettings:properties -version 2>&1 |
    Select-String 'java.home|java.version|java.vendor'
~~~

`Get-Command` shows how PowerShell resolves command names; `where.exe` lists executables found on `PATH`. If multiple results appear, the shell typically uses the first one. Compare that path against the JDK directory that `JAVA_HOME` points to.

### Linux and macOS (Bash/Zsh)

~~~sh
java --version
javac --version

printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
type -a java
type -a javac
printf '%s\n' "$PATH" | tr ':' '\n'

java -XshowSettings:properties -version 2>&1 |
    grep -E 'java.home|java.version|java.vendor'
~~~

On macOS, you can list the JDKs recognized by the system using:

~~~sh
/usr/libexec/java_home -V
~~~

`java.home` indicates the actual runtime directory of the JVM that was just launched. Combine this information with the paths of `java` and `javac` to detect cases where the runtime and compiler come from two different JDK installations.

### How to Interpret the Results

- `java --version` confirms the JVM version invoked from the terminal.
- `javac --version` confirms the compiler version invoked from the terminal.
- `java.vendor` indicates the JDK distribution vendor.
- `java.home` indicates the location of the running runtime.
- `JAVA_HOME` shows the value of the environment variable, but by itself does not prove that the `java` command is using that directory.

If `java` and `javac` differ in version, check the `PATH` order and installed JDKs. Set `JAVA_HOME` to point to the desired JDK root directory, place the corresponding `bin` directory earlier in `PATH`, open a new terminal, and verify again. Avoid changing environment variables in only one terminal window and assuming the IDE or build processes have automatically picked up the new configuration.

## 3. Compiling and Running a Verification Program

Create `EnvCheck.java` with the following contents:

~~~java
public class EnvCheck {
    public static void main(String[] args) {
        System.out.println("Runtime version: " + Runtime.version());
        System.out.println("Java version: " + System.getProperty("java.version"));
        System.out.println("Java home: " + System.getProperty("java.home"));
        System.out.println("Java vendor: " + System.getProperty("java.vendor"));
    }
}
~~~

Create an output directory and compile targeting Java 26:

~~~sh
mkdir -p out
javac --release 26 -d out EnvCheck.java
java -cp out EnvCheck
~~~

In PowerShell, you can create the directory with:

~~~powershell
New-Item -ItemType Directory -Force out
javac --release 26 -d out EnvCheck.java
java -cp out EnvCheck
~~~

The output indicates whether the compiler can compile code against the Java 26 APIs and bytecode level, and shows the actual JVM running the program. The `javac --release 26` command requires a compiler that supports release 26, typically JDK 26 or a newer JDK that supports this release level.

`--release` constrains the language version, bytecode version, and Java SE APIs allowed during compilation. It does not choose which JVM runs the program. Therefore, if compilation succeeds but the program runs on a runtime that is too old, the application can still fail. Checking `java -version` and the `java.home` printed at runtime are two separate checks that must be performed.

For Java 26 source code that uses preview features, you must use the JDK of that exact release and enable preview at both compile time and runtime. In actual practice, replace `EnvCheck.java` with a class that uses the preview syntax or API of the exercise; the following commands illustrate how to pass the flags:

~~~sh
javac --enable-preview --release 26 -d out EnvCheck.java
java --enable-preview -cp out EnvCheck
~~~

The preview flags must also be passed accordingly to the compiler and the test JVM if the tests use preview features. A release's preview features are tied to that specific release; you cannot use JDK 26 preview flags to enable Java 26 preview features on a later JDK release. Only enable preview when a lesson or project actually requires it; code using finalized features does not need this flag.

For incubator APIs such as the Vector API, verify that the module exists in the exact JDK being used and pass the `--add-modules` option to the compiler, application JVM, and test JVM according to that JDK's documentation. For example, the Vector API module is named `jdk.incubator.vector` in releases that provide this API. Module names, APIs, and incubator status can change across JDK releases; `--release` does not turn an incubator API into a stable Java SE API. Rely only on the target JDK's documentation and keep the compilation, runtime, and test JDKs compatible with the selected module.

## 4. Cross-Checking the JDK in Your IDE

An IDE can store its own configuration, so terminal output does not represent the project's configuration. Check the JDK used for the project, the build tool, and each run configuration.

### IntelliJ IDEA

Check the following locations:

1. **Project Structure → Project**: check the Project SDK and language level.
2. **Project Structure → Modules**: check each module's SDK if a module has its own configuration.
3. **Settings → Build, Execution, Deployment → Build Tools → Gradle**: check the Gradle JVM when the project uses Gradle.
4. **Settings → Build Tools → Maven → Runner**: check the JRE used to run Maven.
5. **Run/Debug Configurations**: check the JRE of the application or test run configuration.

Project SDK, Gradle JVM, and the JRE in a run configuration serve different purposes. Do not assume they are all synchronized solely from the Project SDK field.

### Visual Studio Code

With the Java Extension Pack, check the runtime configuration in Settings or `settings.json`:

- `java.jdt.ls.java.home` selects the JDK running the Java language server.
- `java.configuration.runtimes` declares the JDKs available for projects and their corresponding Java levels.

The JDK running the language server is not automatically the JVM used to run the application. If the project uses Maven or Gradle, continue checking the wrapper and build toolchain as well.

### Eclipse

In **Preferences → Java → Installed JREs**, register the installed JDKs and select the appropriate one. Also check:

- **Java → Compiler**: compiler compliance level.
- **Java → Installed JREs → Execution Environments**: mapping of Java execution environments to registered JDKs.
- **Run Configurations → JRE**: runtime for the application or tests.

After changing the configuration, rebuild the project and execute an actual run configuration to confirm the IDE is using the right JDK.

## 5. Checking Maven

Use the project's Maven Wrapper to see which JVM is running Maven:

~~~sh
./mvnw -v
~~~

On Windows:

~~~powershell
.\mvnw.cmd -v
~~~

The output displays the Maven version, Java version, and Java home. Prefer the wrapper committed with the project so team members and CI use the same Maven version. Running `mvn -v` only checks the globally installed Maven; its result may differ from the wrapper. Ensure the Maven Wrapper version and project plugins are compatible with the chosen JDK.

Set the target Java level in `pom.xml` using the `maven.compiler.release` property:

~~~xml
<properties>
    <maven.compiler.release>26</maven.compiler.release>
</properties>
~~~

Ensure the project uses a `maven-compiler-plugin` version that supports the `release` property. When you need to select a compilation JDK different from the JVM running Maven, configure Maven Toolchains and the corresponding toolchain according to the documentation for the plugin version in use. In that case, distinguish:

- Maven's JVM: shown in `mvnw -v` output.
- JDK selected by the compiler plugin: depends on toolchain configuration.
- Test JVM: usually follows the environment running Maven, unless plugin configuration or a toolchain selects another JVM.

If the build succeeds but tests run on an unexpected JDK, inspect the Surefire/Failsafe configuration, JVM forking, and related toolchains instead of only changing `JAVA_HOME`.

## 6. Checking Gradle

Use the project's Gradle Wrapper:

~~~sh
./gradlew --version
~~~

On Windows:

~~~powershell
.\gradlew.bat --version
~~~

The output provides Gradle, Launcher JVM, and Daemon JVM information. In an IDE, the Gradle JVM can be configured separately. If the project uses the Java plugin and Gradle supports toolchains, you can inspect detected JDKs with:

~~~sh
./gradlew javaToolchains
~~~

In `build.gradle.kts`, configure the toolchain for Java tasks and the target API/bytecode level:

~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(26)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 26
}
~~~

The toolchain selects the JDK for the compiler. `options.release` restricts the API and target Java version. These two settings solve two related problems and do not replace each other. The Gradle Daemon still requires a JVM compatible with the Gradle version in use; check the Gradle–JDK compatibility matrix and the project's plugin versions when upgrading.

If you want to explicitly specify the JVM for test tasks, you can configure the launcher:

~~~kotlin
tasks.withType<Test>().configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(26)
    }
}
~~~

After changing the configuration, re-run the wrapper and inspect the task logs. If Gradle runs from an IDE, check the Gradle JVM setting in the IDE because it can differ from the terminal. Also distinguish the Gradle Daemon JVM from the JDK toolchain used by the compiler or test tasks.

## 7. Verifying the JVM Executing Tests

A project can compile with JDK 26 yet run tests on a different JDK. To identify the actual JVM, temporarily add the following lines to a running test:

~~~java
System.out.println("test java.version = " + System.getProperty("java.version"));
System.out.println("test java.home = " + System.getProperty("java.home"));
System.out.println("test java.vendor = " + System.getProperty("java.vendor"));
System.out.println("test feature = " + Runtime.version().feature());
~~~

Run the test the same way it is normally executed: from the terminal via the wrapper and from the IDE if the team uses both. Compare the output between the two runs. If the test framework captures `stdout`, temporarily enable standard output display in the test runner configuration or use the debugger to inspect the values.

With Gradle, check the `Test` task's launcher. With Maven, check the Surefire/Failsafe configuration, fork mode, and toolchain if present. When tests run in CI, log the Java version and JDK path inside the job to catch differences between local machines and the CI environment.

## 8. Diagnosing Common Issues

| Symptom | Common Cause | What to Check |
|---|---|---|
| `java --version` and `javac --version` differ | `PATH` points to multiple JDKs or the two executables come from different locations | Check `where.exe`/`type -a`, `PATH` order, and `JAVA_HOME` |
| Terminal uses the right JDK but IDE uses the wrong one | IDE still holds an old Project SDK, module SDK, or run configuration | Check each JDK setting in the IDE and re-run |
| `mvnw -v` differs from `java --version` | Maven was launched with a different JDK than the `java` command in the terminal | Check Java home in Maven output and runner/toolchain settings |
| `gradlew --version` differs from `java --version` | Gradle Daemon or IDE Gradle JVM uses a different JDK | Check Launcher JVM, Daemon JVM, and `org.gradle.java.home` if set |
| Build compiles but application throws `UnsupportedClassVersionError` | Application JVM is older than the compiled bytecode level | Check the JVM of the run configuration, container, or deployment host |
| Compilation fails because an API does not exist at the release level | Code calls an API newer than the selected `--release` level | Check the required API and choose a release level matching deployment requirements |
| Tests produce different results between IDE and terminal | The two runners select different JVMs, environment variables, or test arguments | Print `java.version`/`java.home` inside the test and compare configurations |
| Java 26 project does not recognize preview features | Missing preview flags or using a JDK of the wrong release | Check the JDK, compiler arguments, and test/run JVM arguments |

An effective diagnostic sequence proceeds in order: identify the terminal executables, identify the build tool's JVM, identify the compilation JDK toolchain, and then identify the application and test runtime JVMs. Change one setting at a time and re-run the corresponding check to know exactly which layer was fixed.

## 9. Pre-Project Checklist

- [ ] A JDK matching the project's requirements and support policy is installed.
- [ ] `JAVA_HOME` points to the desired JDK root directory.
- [ ] `java` and `javac` in the terminal come from the expected JDK.
- [ ] `java.home`, `java.version`, and `java.vendor` have been verified.
- [ ] Project SDK, module SDK, and run configurations in the IDE have been verified.
- [ ] Maven Wrapper or Gradle Wrapper runs on the selected JDK.
- [ ] The build tool uses the right JDK for compilation via toolchain configuration when needed.
- [ ] The release level matches the project's target Java version.
- [ ] The JVM running tests has been verified independently.
- [ ] Preview features or incubator modules are enabled only when the project actually needs them and are configured properly for compile, run, and test.
- [ ] Local machines and CI use reproducible JDK configurations, without relying on whatever default JDK happens to be installed on the host.

Once these steps are complete, you can clearly identify which JDK is being used at every stage. This helps prevent version mismatch errors between compiler and runtime while establishing a stable foundation before practicing specific Java 26 APIs and features.
