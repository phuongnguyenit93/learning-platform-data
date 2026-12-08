# Diagnosing Classpath Errors Before Blindly Changing Configuration

When a Java application reports a missing class, fails to load a method, or runs on a developer's machine yet fails on CI, the blame is often placed immediately on dependencies. Developers may rush to add a library, force a version, exclude a transitive dependency, or tweak the classpath. Such changes sometimes make the error vanish temporarily, yet they can also mask the true cause and introduce new bugs.

The classpath is the list of locations where the compiler or JVM looks up classes and resources. Classpath errors must be diagnosed by determining **which process is loading the class, which classpath it is using, where the class is located, and which version is actually loaded**. With the Java Platform Module System (JPMS), you must also determine whether classes reside on the classpath or the module path and whether modules read, export, or open the required packages.

## 1. What is the classpath and why does one project have multiple classpaths?

The classpath is the set of paths to directories containing compiled classes, JARs, or locations holding resources that Java tools search. A program can have different classpaths at different stages.

| Classpath | When is it used? | Example components |
|---|---|---|
| Compile classpath | Compiler compiles main source code. | APIs and libraries referenced by code in `src/main/java`. |
| Runtime classpath | JVM runs the application. | Application classes, runtime libraries, and resources needed at execution time. |
| Test compile classpath | Compiler compiles test code. | Main code, JUnit API, test libraries, and helpers. |
| Test runtime classpath | JVM runs tests. | Test classes, main classes, test engine, runtime libraries, and test resources. |
| Build logic/plugin classpath | Gradle initializes plugins or build logic. | Gradle plugins and dependencies those plugins require. |

A dependency can appear on the compile classpath without being on the runtime classpath, or vice versa. Consequently, `compileJava` succeeding does not prove the application has all required classes at runtime. Similarly, test compilation succeeding does not guarantee the test engine or runtime libraries are present when the `test` task runs.

In the Gradle Java Plugin, common configurations include:

| Configuration | Role |
|---|---|
| `implementation` | Dependencies used internally when compiling and running the module. |
| `api` | Dependencies belonging to the public API that consumers of a Java Library need to see on their compile classpath. |
| `compileOnly` | Dependencies needed to compile that are not placed onto the runtime classpath by this configuration. |
| `runtimeOnly` | Dependencies needed only at runtime. |
| `testImplementation` | Dependencies needed for test code and the test compile classpath. |
| `testRuntimeOnly` | Dependencies needed when running tests, such as a test engine or runtime adapter. |

For example, if source code directly calls a class in a library that is declared only as `runtimeOnly`, the compiler will not find that class. If a dependency is declared as `compileOnly` while the application genuinely needs that class at runtime, the JVM may report an error when loading or executing it.

### 1.1. The classpath is not the list of declared dependencies

The build file describes dependency requirements. The build tool resolves those requirements into a dependency graph, selects versions, picks variants, and constructs file collections for each configuration. The actual classpath is the result after resolution, not simply the `implementation` lines visible in the build script.

A library can be pulled onto the classpath transitively by another dependency. Conversely, a dependency declared in one configuration may not appear in the configuration being investigated. When an error occurs, inspect the exact configuration corresponding to the failing process.

## 2. Classifying errors before editing the build

Error messages usually indicate whether an error occurred during compilation, class loading, bytecode linkage, class initialization, or module access. Proper classification narrows down the root cause.

| Message or error type | Where does it usually occur? | First thing to check |
|---|---|---|
| `package ... does not exist`, `cannot find symbol` | Compilation | Compile classpath, source sets, dependency scopes, and imports. |
| `ClassNotFoundException` | Runtime when code actively looks up a class by name | Class name, classloader, and runtime classpath of the calling process. |
| `NoClassDefFoundError` | Runtime when JVM needs a class but cannot define/load it | Missing class or transitive dependency; also check prior class initialization failures. |
| `NoSuchMethodError` | Bytecode linkage at runtime | Actual JAR version differs from compile-time version, or API is binary-incompatible. |
| `NoSuchFieldError` | Bytecode linkage at runtime | Loaded class version lacks the field expected by the caller. |
| `AbstractMethodError` | Runtime dispatch | Implementation is no longer compatible with the interface/abstract class the caller compiled against. |
| `IncompatibleClassChangeError` | Runtime linkage | Change in declared type, static/instance modifier, or class/interface structure between compile and runtime. |
| `UnsupportedClassVersionError` | JVM reading bytecode | Runtime JDK is too old for the class file version. |
| `ServiceConfigurationError` | Service loading | Provider missing from classpath/module path, invalid service declaration, or cannot be instantiated. |
| `FindException`, `ResolutionException` | JPMS module resolution | Module path, module name, `requires` dependencies, or module descriptors. |
| `IllegalAccessError` | JPMS or binary linkage | Package not exported or access permissions changed. |
| `InaccessibleObjectException` | Reflection with module encapsulation | Package not opened to the module performing reflection. |

An error name is only the initial clue. A stack trace can contain another root error in its `Caused by` chain. Look for the first meaningful exception in the cause chain rather than fixing only the final line.

## 3. Distinguishing common class errors

### 3.1. `ClassNotFoundException`

`ClassNotFoundException` typically occurs when a program requests loading a class by name, such as via `Class.forName`, `ClassLoader.loadClass`, or a framework/plugin performing class discovery.

Example:

```java
Class<?> driver = Class.forName("org.example.Driver");
```

If `org.example.Driver` is absent from the classpath used by that classloader, the call throws `ClassNotFoundException`.

Questions to answer:

- Is the class name spelled with the right package and letter case?
- Is the JAR containing the class on the process's runtime classpath?
- Which classloader is the framework using: context classloader, plugin classloader, or a library classloader?
- Was the class packaged into the final artifact?
- If loaded via `ServiceLoader` or reflection, are the provider name and discovery configuration correct?

This error does not automatically mean the dependency was omitted from the build file. The JAR may have been declared yet reside only on the compile classpath, or the specific classloader may not see it.

### 3.2. `NoClassDefFoundError`

`NoClassDefFoundError` occurs when the JVM needs a class definition and cannot locate, load, or use that definition. A common case is a class present at compile time yet missing from the runtime classpath.

For example, the application compiles against `common-core`, but the dependency was declared only as `compileOnly`. At runtime, the JVM needs `org.example.CommonType` while the JAR is missing from the runtime classpath.

However, `NoClassDefFoundError` can also appear after a class fails initialization. If a class's static initializer throws an exception, the first access may report `ExceptionInInitializerError`; subsequent attempts may cause the JVM to report `NoClassDefFoundError: Could not initialize class ...`. In that case, adding JARs to the classpath may be completely irrelevant. Find the initial initialization error in the logs.

### 3.3. `NoSuchMethodError` and linkage errors

`NoSuchMethodError` indicates that the caller's bytecode references a method, yet the class loaded by the JVM lacks a method with that signature. This typically occurs when:

- Code was compiled against a newer version while runtime loads an older version.
- Two transitive libraries require incompatible APIs.
- The classpath contains multiple JARs with the same class and the JVM loads the wrong copy.
- A dependency was forced or excluded, causing the runtime graph to diverge from the compile graph.

Example:

```text
Caller compiled against common-core 2.x
                 |
                 v
Runtime loads common-core 1.x
                 |
                 v
New method does not exist -> NoSuchMethodError
```

`NoSuchMethodError` is not properly fixed by randomly adding yet another JAR. Determine which API the caller expects and which artifact runtime loaded the class from.

Related errors such as `NoSuchFieldError`, `AbstractMethodError`, and `IncompatibleClassChangeError` are also signs of binary incompatibility. Compare the caller's bytecode with the actual class definition, paying attention to method signatures, fields, modifiers, and interface/class relationships.

### 3.4. `UnsupportedClassVersionError`

Class files compiled with a newer JDK cannot run on an older runtime. For instance, Java 21 class files placed into an application running on Java 17 trigger an unsupported class version error.

Check both the JDK used to compile and the JDK used to run the application. In Gradle, compiler toolchains and launchers can differ from the JVM running Gradle itself. Checking `JAVA_HOME` or `java -version` in a terminal is not enough if an IDE, service, or CI job launches the application using a different JDK.

## 4. Determining whether the error is compile, runtime, or test

Identify the exact failing process or task before modifying configurations.

### 4.1. Compile errors

If `compileJava` or `compileTestJava` fails with `package does not exist` or `cannot find symbol`, inspect the corresponding compile classpath. A dependency may be:

- Undeclared.
- Declared in the wrong configuration.
- Missing a compatible variant for the consumer.
- Excluded from the dependency graph.
- Resolved to a version lacking the needed class/API.

Do not add a dependency to `runtimeOnly` when the compiler is missing a class; runtime configurations do not alter the compile classpath.

### 4.2. Runtime errors

If compilation succeeds yet the application fails when run, inspect the runtime classpath of that exact task or process. A dependency might appear only on the compile classpath or might have been added manually by the IDE without being present in the Gradle application task.

Check:

- Does the runtime configuration contain the required JAR?
- Does the packaged artifact embed dependencies, or does the application expect external dependencies?
- Was a transitive dependency excluded?
- Do versions differ between compile and runtime?
- Does the actual JVM have the right classpath/launch configuration?

### 4.3. Test errors

If only tests fail, inspect `testRuntimeClasspath` and the test engine. Common situations include:

- Tests compile, yet the JUnit engine is missing at runtime.
- Tests pass in the IDE because the IDE adds libraries on its own, while the Gradle task lacks the corresponding dependency.
- A test framework or plugin uses a separate classloader.
- Test runtime loads a different version than application runtime.

Run tests with the Gradle Wrapper to reproduce the exact build environment:

```bash
./gradlew test --info --stacktrace
```

On Windows PowerShell:

```powershell
.\gradlew.bat test --info --stacktrace
```

## 5. Inspecting the dependency graph of the right configuration

In Gradle, the `dependencies` task prints the graph for the chosen configuration. Do not just look at `implementation` or the build file and guess the runtime graph.

Example viewing compile classpath:

```bash
./gradlew dependencies --configuration compileClasspath
```

Viewing runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Viewing test runtime classpath:

```bash
./gradlew dependencies --configuration testRuntimeClasspath
```

If a module was resolved to the wrong version, use `dependencyInsight`:

```bash
./gradlew dependencyInsight --dependency common-core --configuration runtimeClasspath
```

This command identifies:

- Which dependencies pull the module into the graph.
- Which versions are requested along each path.
- Which version was selected and why.
- Whether constraints, platforms, `force`, or rules influenced it.

You can switch the configuration to `compileClasspath` or `testRuntimeClasspath` to compare results. If the compile graph picks `2.2` while the runtime graph picks `1.8`, that is a strong clue for a linkage error.

### 5.1. Checking dependency declarations in the build script

Example:

```groovy
dependencies {
    implementation 'org.example:common-core:2.2.0'
    runtimeOnly 'org.example:database-driver:1.5.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}
```

If main code calls `common-core` APIs, `implementation` is appropriate. If a database driver is needed only at runtime, `runtimeOnly` can fit. If tests use JUnit, the test API belongs on the compile classpath and the matching engine/launcher belongs on the runtime classpath per framework setup.

Do not switch `implementation` to `api` merely to "try making it run." `api` is for dependencies belonging to the public API that consumers of a Java Library need on their compile classpath. If a library is used solely internally by the application, `implementation` is usually better.

## 6. Identifying which JAR actually contains the class

Once you know the target class name, find the artifact containing that class. A fully qualified class name such as `org.example.Driver` maps to a path inside a JAR:

```text
org/example/Driver.class
```

Use `jar tf` to list contents:

```bash
jar tf path/to/library.jar
```

Search for a specific class on Windows:

```powershell
jar tf path\to\library.jar | Select-String 'org/example/Driver.class'
```

If the class is absent from the JAR, the selected dependency may not be the expected artifact, the class may have moved to another module, or it may exist only in another variant.

### 6.1. Inspecting class signatures with `javap`

When hitting `NoSuchMethodError`, inspect the class file in the runtime JAR:

```bash
javap -classpath path/to/library.jar org.example.CommonType
```

To inspect detailed signatures:

```bash
javap -classpath path/to/library.jar -p -s org.example.CommonType
```

Compare the method descriptor against the method required by the caller. You can use `javap -verbose` to inspect the constant pool and bytecode details if deeper investigation is needed.

### 6.2. Checking for JARs with duplicate classes

Two JARs can contain classes with the same fully qualified name. This frequently happens when:

- A library was repackaged inside another JAR.
- A project uses both a new module and an old shaded/uber JAR.
- An older dependency remains inside a `lib` folder or IDE classpath.
- Two artifacts with different coordinates contain overlapping packages/classes.

When duplicate classes exist, the outcome depends on the classloader and search order. Do not rely on JAR order to decide which version wins. Remove the duplicate source, pick one artifact to own the class, or use intentional shading/relocation.

## 7. Seeing where the classloader loaded the class from

The declared classpath is not necessarily where the JVM actually loaded a class from, especially when multiple classloaders, plugin frameworks, application servers, or IDEs are involved.

In Java code, you can print a class's code source location:

```java
Class<?> type = org.example.CommonType.class;

System.out.println("Class: " + type.getName());
System.out.println("Loader: " + type.getClassLoader());
System.out.println("Source: " + type.getProtectionDomain()
        .getCodeSource()
        .getLocation());
System.out.println("Module: " + type.getModule());
```

`CodeSource` can reveal which directory or JAR loaded the class. Some classes loaded by bootstrap/platform loaders or defined by special environments may lack a `CodeSource`; in those cases, the value can be `null`.

### 7.1. Enabling class-loading logs

On JDK 9 and later:

```bash
java -Xlog:class+load=info -jar app.jar
```

On JDK 8:

```bash
java -verbose:class -jar app.jar
```

Logs display loaded classes and their sources. You can filter logs by class name:

```bash
java -Xlog:class+load=info -jar app.jar 2>&1 | grep 'org.example.CommonType'
```

On PowerShell:

```powershell
java -Xlog:class+load=info -jar app.jar 2>&1 | Select-String 'org.example.CommonType'
```

This verifies which class the JVM actually loaded, which is useful when suspecting multiple versions or different classloaders on the classpath.

## 8. Checking the running process's classpath

If the application runs via `java -cp`, inspect the exact classpath string supplied by the launch command:

```bash
java -cp "build/classes/java/main:libs/*" com.example.Main
```

On Windows, the classpath separator is `;`; on Unix-like systems, it is usually `:`.

```powershell
java -cp "build\classes\java\main;libs\*" com.example.Main
```

When using `-jar`, the JVM gets its launch classpath from the JAR manifest (such as the `Class-Path` attribute if present). When using `-jar`, do not assume an external `-cp` flag supplements the classpath as when running a main class directly.

For applications launched via scripts, service managers, containers, or IDEs, capture the exact command that environment executes. `java -version` in a terminal only reports the Java found in the current terminal; it does not prove a service or IDE uses the same JDK and classpath.

## 9. Distinguishing classpath from JPMS module path

Starting in Java 9, JPMS adds the module system. An application can use the traditional classpath, the module path, or a combination of both under launcher and module rules.

| Mechanism | Purpose |
|---|---|
| Classpath (`-cp` or `--class-path`) | Loads classes from the classpath; classes not inside a named module typically belong to the corresponding classloader's unnamed module. |
| Module path (`--module-path`) | Finds modules with module descriptors or automatic modules and constructs the module graph. |
| `module-info.java` | Declares module name, `requires` dependencies, `exports`, `opens`, and other directives. |

Module descriptor example:

```java
module com.example.app {
    requires java.sql;
    requires com.example.common;

    exports com.example.api;
}
```

`requires` specifies that the module needs to read another module. `exports` exposes packages for other modules to access under JPMS rules. `opens` grants reflective access within the declared scope.

A JAR on the classpath is typically treated as part of the unnamed module. This differs from a named module on the module path, where readability and package encapsulation are explicitly enforced.

### 9.1. Module errors are not always missing-JAR errors

Example errors:

- `Module ... not found`: the required module is absent from the module path or the module name is wrong.
- `Module ... does not read ...`: the current module lacks the necessary readability relationship.
- `Package ... is not visible`: the package is not exported to the accessing module.
- `IllegalAccessError`: bytecode attempts to access a member disallowed by module rules or binary compatibility changes.
- `InaccessibleObjectException`: reflection attempts to access a member inside an unopened package.

In these cases, adding JARs to the classpath may not resolve anything. Check the module graph and directives in `module-info.java`.

### 9.2. Inspecting module resolution

When running a modular application:

```bash
java --show-module-resolution --module-path mods:libs --module com.example.app/com.example.Main
```

On Windows, replace the path separator with `;`:

```powershell
java --show-module-resolution --module-path "mods;libs" --module com.example.app/com.example.Main
```

Logs display which modules are resolved and where they were found. You can use `jar --describe-module` to inspect a JAR's module name and descriptor:

```bash
jar --describe-module --file path/to/library.jar
```

If a JAR lacks `module-info.class`, it may become an automatic module when placed on the module path, with its module name derived from metadata or the JAR name. Do not guess module names from filenames; use the tool to check the actual result.

### 9.3. `jdeps` for analyzing module/package relationships

`jdeps` analyzes dependencies at the class, package, and module levels:

```bash
jdeps --summary path/to/app.jar
```

To inspect module dependencies:

```bash
jdeps --print-module-deps path/to/app.jar
```

For modular applications, `jdeps --check` with the module path can inspect module descriptors and dependencies. `jdeps` is a static analysis tool; it does not replace running the application with the actual classpath/module path.

## 10. Checking resources and ServiceLoader

Not every "not found" error involves `.class` files. Frameworks often look up config files or resources via the classpath.

Example:

```java
try (var stream = Main.class.getResourceAsStream("/config/app.yml")) {
    if (stream == null) {
        throw new IllegalStateException("Missing config/app.yml");
    }
}
```

Resources can be missing because:

- The file is in the wrong source set or wrong resources directory.
- The resource-processing task failed to copy the file into output.
- The final JAR does not contain the resource.
- Absolute vs. relative resource paths were confused.
- Multiple JARs contain resources with the same name and classloader order yields an unexpected result.

Inspect JAR contents with `jar tf` and check outputs of `processResources` or `processTestResources`.

### 10.1. ServiceLoader

Java `ServiceLoader` discovers providers by service type. On the traditional classpath, providers are normally declared in:

```text
META-INF/services/<fully-qualified-service-interface>
```

Example:

```text
META-INF/services/com.example.spi.PaymentProvider
```

This file contains implementation class names. If the file was not packaged, the provider is missing from the runtime classpath, or the implementation cannot be instantiated, the program may find no service or throw `ServiceConfigurationError`.

With named modules, providers can be declared in `module-info.java` via `provides ... with ...`. When investigating, know whether the application uses the classpath or module path so you inspect the right service declaration mechanism.

## 11. An ordered diagnostic workflow

Rather than changing dependencies as soon as an error appears, gather evidence in order.

### Step 1: Record the environment and reproduction command

Record:

- The exact Gradle, IDE, service, or container command executed.
- The failing task or main class.
- The Gradle Wrapper version and the JVM running Gradle.
- Actual compiler JDK and runtime JDK.
- Operating system and CI/local environment.
- The complete stack trace, especially the first `Caused by` block.

Commands to check Gradle/JVM:

```bash
./gradlew --version
java -version
javac -version
```

If the application is launched from an IDE or service, verify the JDK in that exact configuration.

### Step 2: Identify the failing stage

Ask whether the error occurs in `compileJava`, `test`, `run`, during packaging, or after deployment. The stage dictates which configuration to inspect. Do not use `runtimeClasspath` to explain a compile error when the compile task uses `compileClasspath`.

### Step 3: Classify the exception

Distinguish missing classes, method linkage errors, class initialization errors, bytecode version errors, resource errors, and JPMS errors. Locate the first exception in the cause chain.

### Step 4: Inspect the dependency graph of the right configuration

Run `dependencies` and `dependencyInsight` for `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, or the corresponding configuration. Identify which module and version were selected.

### Step 5: Verify the actual artifact

Use `jar tf` to look for classes/resources. Use `javap` to inspect class signatures. If possible, print `CodeSource` or enable class-loading logs to see which JAR the JVM loads the class from.

### Step 6: Inspect the process's classpath/module path

Check the actual launch command, manifest, `-cp`, `--class-path`, `--module-path`, and module descriptors. Do not assume a Gradle task's classpath matches the classpath in an IDE or service.

### Step 7: Change configuration only once the cause is clear

Pick the smallest change backed by evidence: fix dependency scope, update a version, remove duplicate dependencies, add a missing runtime library, fix a resource path, or update a module descriptor. Then re-run the minimal task to confirm and run the necessary tests/builds.

## 12. Examples of investigating common scenarios

### 12.1. Compilation succeeds yet runtime throws `ClassNotFoundException`

Suppose the project uses reflection to load `org.example.Driver`. The compiler does not require this class because the class name is passed as a `String`, so compilation succeeds even if the driver is absent from the runtime classpath.

Check:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency driver --configuration runtimeClasspath
```

If the driver was declared only in `compileOnly` or omitted entirely, add the dependency to the proper runtime configuration. If the driver is supplied by a container, confirm the container actually provides that class before bundling it into the application.

### 12.2. Runtime throws `NoSuchMethodError`

Suppose `library-a` was compiled with `common-core:2.2`, yet the runtime graph selected `common-core:1.8` due to a constraint or `force`. Check:

```bash
./gradlew dependencyInsight --dependency common-core --configuration compileClasspath
./gradlew dependencyInsight --dependency common-core --configuration runtimeClasspath
```

Then identify the runtime JAR via class-loading logs and inspect the method with `javap`. If the runtime graph indeed selects an older version, trace which path pulled in that version, constraint, force, or dependency substitution. Upgrade the version only after verifying consumers are compatible.

### 12.3. Tests pass in the IDE yet fail under Gradle

The IDE may add test engines or libraries to the classpath using its own settings. Run `./gradlew test --info --stacktrace`, inspect `testRuntimeClasspath`, and check engine dependencies. If only the test engine is missing, declare the right `testRuntimeOnly` for your framework. Do not add every IDE library to the application's `implementation`.

### 12.4. Application throws `UnsupportedClassVersionError` on the server

Inspect the JDK version running the server, the class file version of the failing class, and the compiler's `options.release`. If the product must run on Java 17, configure the compiler accordingly and test the artifact on a Java 17 runtime. Do not simply change `JAVA_HOME` on your development machine and assume the server was updated.

### 12.5. `InaccessibleObjectException` after upgrading the JDK

This error may occur because a framework reflects into a package in a named module that is not opened. Identify the source module and caller module, then consult the framework documentation and module descriptor. `--add-opens` can serve as a transitional workaround when genuinely needed, though upgrading the framework or scoping module openness appropriately is preferable. Do not blindly add `--add-opens` across packages without knowing which package is being accessed.

## 13. Changes that easily make errors worse

Some seemingly quick fixes can hide the root cause:

- **Adding every JAR to the classpath:** can create duplicate classes, version conflicts, and mask dependency graph errors.
- **Using `force` immediately:** may fix one branch while breaking another consumer or making the runtime graph diverge from the compile graph.
- **Excluding dependencies without checking who uses them:** can strip out transitive classes needed at runtime.
- **Switching `implementation` to `api` arbitrarily:** leaks dependencies into the library's public compile API and widens consumer classpaths.
- **Switching a dependency to `runtimeOnly` to silence compile issues:** cannot supply APIs to the compiler.
- **Using `--add-opens` for every package:** hides module/reflection compatibility issues and weakens encapsulation.
- **Relying on JAR order:** the classloader may load an overlapping class from an unintended artifact; outcomes can vary across environments.
- **Clearing caches before collecting evidence:** can erase clues about resolved artifacts or yield a reproduction differing from the failing environment. Refresh caches only with good reason.

Classpath changes should be justified by the graph and actual artifacts. If you do not know which class is missing or which JAR is being loaded, adding a dependency is blind trial-and-error, not diagnosis.

## 14. Investigation tools

| Tool/command | What is it used for? |
|---|---|
| `./gradlew dependencies --configuration ...` | View the dependency graph of a configuration. |
| `./gradlew dependencyInsight --dependency ... --configuration ...` | Find requesting paths and why a version was selected. |
| `./gradlew tasks --all` | List available tasks to locate the right compile/test/run tasks. |
| `./gradlew test --info --stacktrace` | View detailed logs and stack traces of the test task. |
| `jar tf file.jar` | List classes and resources inside a JAR. |
| `javap -classpath ... ClassName` | Inspect API/signatures of a compiled class. |
| `java -Xlog:class+load=info ...` | Track classes loaded by the JVM and their loading sources. |
| `jar --describe-module --file ...` | Inspect a JAR's module name and descriptor. |
| `jdeps --summary ...` | Analyze dependencies at package/module granularity. |
| `java --show-module-resolution ...` | Observe JPMS module resolution. |

Each tool answers a distinct question. The dependency graph shows which artifacts Gradle intends to put into a configuration; `jar tf` shows what an artifact contains; class-loading logs show what the JVM loaded; `javap` shows which APIs the class actually provides. Combining these pieces of evidence pinpoints the exact discrepancy.

## 15. Pre-fix diagnostic checklist

- [ ] Identified the exact failing command and process.
- [ ] Recorded JDK/Gradle versions of the actual execution environment.
- [ ] Read the cause chain and classified the exception.
- [ ] Identified whether the error lies in compile, runtime, test, or JPMS resolution/access.
- [ ] Inspected the right configuration (`compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, etc.).
- [ ] Located the requesting dependency paths and the actual selected version.
- [ ] Verified that the JAR contains the required class or resource.
- [ ] Identified the classloader and loaded class origin if suspecting duplicates or version mismatches.
- [ ] Checked classpath vs. module path if the project uses JPMS.
- [ ] Chosen a small, explainable, verifiable change.

Effective classpath error diagnosis begins with the exception and the actual process, then traces through configurations, the dependency graph, artifacts, and classloaders. When using JPMS, also inspect the module graph along with `requires`, `exports`, and `opens` directives. Only after knowing which class is missing or mismatched, which JAR is being loaded, and at which stage the error occurs should you modify dependency scopes, versions, or module configurations. An evidence-driven approach keeps builds stable and avoids blind changes that introduce new errors.
