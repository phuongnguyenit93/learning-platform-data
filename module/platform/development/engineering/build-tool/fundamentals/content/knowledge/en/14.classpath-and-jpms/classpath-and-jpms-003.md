# Why Compilation Succeeds Yet Libraries Are Still Missing at Runtime

A Java program can compile cleanly and still fail immediately upon startup with errors such as `ClassNotFoundException`, `NoClassDefFoundError`, or `NoSuchMethodError`. This typically happens because **the compile environment and the runtime environment do not use the same set of libraries**, or the built artifact does not carry the dependencies the application needs.

The compiler only needs to locate the types and APIs referenced in the source code during compilation. At runtime, the JVM must load all required classes along the actual execution flow from the classpath, module path, or container classloader. The two environments can differ in paths, versions, dependency scopes, packaging, and class-loading mechanisms.

This article explains the differences between the compile classpath and runtime classpath, how Maven and Gradle build these two dependency sets, the roles of the classpath and the Java Platform Module System (JPMS), and a workflow for finding the root cause when a build succeeds yet the application lacks libraries at runtime.

## 1. The compile classpath and runtime classpath are two different sets

The **compile classpath** is the set of directories and libraries the compiler uses to locate classes, interfaces, annotations, and types referenced in the source code.

The **runtime classpath** is the set of locations the JVM or classloader uses to look up classes when the application executes. It must include classes loaded across actual execution branches, including classes loaded dynamically via reflection, service providers, or configuration.

For example, source code calling a JSON library:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class Main {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        System.out.println(mapper.writeValueAsString("hello"));
    }
}
```

If `jackson-databind` is on the compile classpath, `javac` can locate `ObjectMapper` and compile `Main`. However, if the Jackson JAR is absent from the runtime classpath when running `java`, the JVM cannot load `ObjectMapper` and the program fails.

```text
Source code .java
     |
     v
Compile classpath
     |
     v
   javac  -------------------->  Main.class
                                      |
                                      v
                               Runtime classpath
                               / module path
                                      |
                                      v
                                     JVM
                                      |
                        loads classes and dependencies at runtime
```

Successful compilation only proves that the compiler found the types needed for that compilation step. It does not prove that those libraries exist in the released artifact or deployment environment.

### 1.1. A manual command-line reproduction example

Suppose the project directory has the structure:

```text
demo/
├── lib/
│   └── example-library.jar
├── src/
│   └── Main.java
└── out/
```

Compile with the library:

```bash
javac -cp lib/example-library.jar -d out src/Main.java
```

This command succeeds because the compiler finds the class in `example-library.jar`.

If you run without the library:

```bash
java -cp out Main
```

The JVM only searches in `out` and default Java platform locations. It does not automatically know that `lib/example-library.jar` was used during compilation.

Running properly:

```bash
# Linux/macOS
java -cp "out:lib/example-library.jar" Main

# Windows
java -cp "out;lib/example-library.jar" Main
```

The classpath separator is a colon (`:`) on Linux/macOS and a semicolon (`;`) on Windows. When there are multiple JARs, include all required runtime dependencies on the classpath or use an appropriate wildcard.

### 1.2. The compiler does not load every class the program will use

The compiler checks static references in source code. Some classes are only looked up when the program runs, such as:

- Classes loaded via `Class.forName("com.example.Driver")`.
- Implementations discovered via `ServiceLoader`.
- JDBC drivers discovered via service providers.
- Plugins loaded from a plugin directory or custom classloader.
- Class names read from config files, XML, or a database.
- Rarely executed code branches that reference an optional class.

Because these class names may appear only as strings or metadata, the compiler will not necessarily detect that they are missing. A program may run through normal flows and only fail when a user triggers a specific feature.

## 2. Common causes

| Cause | Why compilation still succeeds | What happens at runtime |
|---|---|---|
| Dependency missing from runtime classpath | Dependency is present on compile classpath | JVM cannot find the class to load |
| Dependency scope is compile-only | Build tool excludes dependency from runtime graph | Application lacks the library during execution |
| Plain JAR does not contain dependencies | Compiler/build tool resolved dependencies for compilation | Only the application JAR is distributed; external libraries are missing |
| Launcher builds an incomplete classpath | IDE or build tool uses a full classpath | Script, service, or deployment command omits a JAR |
| Incorrect use of `java -jar` | Compilation used a separate classpath | `-cp` does not supplement the classpath like running a main class directly; manifest or proper packaging is required |
| Container-provided API missing in actual environment | Compilation used API JAR on build machine | Server lacks the API/implementation or provides an incompatible version |
| Difference between classpath and module path | Compilation located the module/API | JVM fails to resolve the module or module does not read/export the needed package |
| Incompatible runtime version | Compilation used an API from a newer version | Linkage errors such as `NoSuchMethodError` or `NoSuchFieldError` |
| Transitive dependency not properly declared/packaged | Compile classpath has the indirect dependency | Runtime lacks the required dependency |
| Classloader differences | Compilation used one unified classpath | Container/plugin loads classes from another loader or shadows them |

Before fixing, classify whether the error is "class not found," "module could not be resolved," or "class found but API version differs." These groups have different causes and solutions.

## 3. Distinguishing missing-class errors and incompatibility errors

### 3.1. `ClassNotFoundException`

`ClassNotFoundException` typically occurs when code requests loading a class by name and the classloader cannot find that class.

Example:

```java
Class<?> driver = Class.forName("org.postgresql.Driver");
```

If the PostgreSQL JDBC driver is not on the classpath used by that classloader, the call may throw `ClassNotFoundException`.

This error is common when using reflection, plugins, or configured class names. Find out which classloader is being used and whether the dependency exists in that classloader's scope.

### 3.2. `NoClassDefFoundError`

`NoClassDefFoundError` is a `LinkageError`. It typically occurs when the JVM needs to define or link a class but cannot find the required definition at runtime. A common cause is a dependency present at compile time but absent at runtime.

For example, `Main` was compiled with `example-library.jar`, but at runtime `Main` invokes a method using `com.example.Helper` while the JAR containing `Helper` is missing. The JVM may report:

```text
Exception in thread "main" java.lang.NoClassDefFoundError: com/example/Helper
```

Sometimes `NoClassDefFoundError` appears after a class previously failed during static initialization on its first load attempt. In that case, inspect the earlier stack trace and `Caused by` message, because the root error may be an exception in a static initializer rather than simply a missing JAR file.

### 3.3. `NoSuchMethodError` and `NoSuchFieldError`

These two errors typically indicate that the JVM found the class, but the loaded class lacks a method or field expected by the bytecode.

For example:

- Compiled against `library-api:2.0`, which has `newMethod()`.
- Runtime loads `library-api:1.0`, which lacks that method.
- The JVM throws `NoSuchMethodError` when the code calls the method.

This is a binary/version compatibility issue, not always a missing JAR. Determine which exact JAR file was loaded and why runtime selected that version.

### 3.4. `UnsupportedClassVersionError`

This error typically occurs when the Java runtime is older than the bytecode version generated by the compiler. The compiler may have run on a newer JDK while the server runs an older JRE/JDK.

Check:

```bash
java -version
javac -version
```

If using the Gradle or Maven Wrapper, also check the JVM running the build tool and compiler toolchain. You can use `javac --release` or compiler plugin settings to emit bytecode/APIs compatible with the target Java version, ensuring that your code and dependencies also support that version.

## 4. Maven: scopes determine whether a dependency is on the runtime classpath

Maven has several dependency scopes, each affecting compile/test/runtime classpaths as well as dependency propagation.

| Scope | Main compile | Application runtime | Test | Notes |
|---|---:|---:|---:|---|
| `compile` | Yes | Yes | Yes | Default scope; usually used for application dependencies |
| `provided` | Yes | Not in typical runtime classpath | Yes | Expected to be provided by the deployment environment |
| `runtime` | Not for typical main compile | Yes | Yes | Library needed at runtime without direct source references |
| `test` | Not for main compile | Not for application runtime | Yes | For testing only |
| `system` | Yes | Depends on configuration | Yes | Relies on local path, hard to reproduce, generally discouraged |

Configuration example:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
        <scope>compile</scope>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.4</version>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>6.0.0</version>
        <scope>provided</scope>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.0</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

In this example:

- Jackson is on both compile and runtime classpaths.
- The PostgreSQL driver is on the runtime classpath, even though the source code does not need to import driver classes directly.
- The Servlet API is on the compile/test classpaths, but is expected to be provided by the servlet container at runtime.
- JUnit is for tests only.

If a standalone application needs the PostgreSQL driver but the dependency is declared as `provided` or `test`, compilation may succeed while runtime lacks the driver. Choose the scope based on who owns providing the dependency for the application.

### 4.1. `provided` is not a way to "bundle a library into the JAR"

The `provided` scope describes a dependency present at compile and test time that is supplied by the runtime environment. With the Maven WAR Plugin, `provided` dependencies are normally excluded from `WEB-INF/lib`.

If the application does not run inside a container providing that dependency, change the scope or supply the library through another runtime mechanism. Simply marking it `provided` does not make the JVM automatically locate or download the library.

### 4.2. Transitive dependencies

A `compile` dependency can pull in transitive dependencies. Maven resolves the graph from the POMs of the artifacts. However, dependencies scoped as `provided` or `test` do not propagate transitively like `compile` under Maven's scope rules.

If an application depends on a library that itself has runtime dependencies, inspect the dependency graph and scopes after Maven mediation. Do not assume every library appearing in the compile tree automatically appears in the runtime tree.

## 5. Gradle: compileClasspath and runtimeClasspath

The Gradle Java plugin creates configurations to separate dependencies needed for compiling, running, and testing.

| Configuration | Main compile | Main runtime | Purpose |
|---|---:|---:|---|
| `implementation` | Yes | Yes | Dependency used in implementation and runtime |
| `api` (Java Library plugin) | Exposed to compile consumers | Included in runtime graph | Dependency belonging to the library's public API |
| `compileOnly` | Yes | No | Dependency needed only at compile time or provided externally at runtime |
| `compileOnlyApi` | Yes and exposed to compile consumers | Not added to runtime solely by this configuration | Compile-only types appearing in public API |
| `runtimeOnly` | Not for main compile | Yes | Drivers/providers needed at runtime |
| `testImplementation` | Not for main compile | Not for application runtime | Dependencies for tests |
| `testRuntimeOnly` | Not for test compile | Yes for test runtime | Dependencies needed only when executing tests |

Example:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    runtimeOnly("org.postgresql:postgresql:42.7.4")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}
```

If you use `compileOnly` for the PostgreSQL driver, the compiler can still compile code that references APIs provided by the driver, but the runtime classpath generated by Gradle will lack the driver. If the code relies on JDBC auto-discovery, the failure may only appear when opening a connection because no provider is found.

### 5.1. Inspecting both configurations

Run:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

The two dependency trees let you compare which libraries are present at compile time versus runtime. If a dependency appears in `compileClasspath` but is absent in `runtimeClasspath`, inspect its declared configuration and dependency propagation.

To see why a version was selected or where a dependency came from:

```bash
./gradlew dependencyInsight \
    --dependency postgresql \
    --configuration runtimeClasspath
```

This command focuses on one dependency within the specified configuration. It helps determine the selected version, graph paths, and selection reasons.

## 6. Build succeeds yet the JAR does not contain dependencies

A very common cause is confusing the runtime classpath with the contents of a JAR.

The standard `jar` task of the Gradle Java plugin and the Maven JAR Plugin normally package only the project's own classes and resources. By default, they do not embed all external dependencies inside the JAR.

Example Gradle project:

```kotlin
dependencies {
    implementation("com.google.guava:guava:33.3.1-jre")
}
```

Gradle knows Guava is a runtime dependency. However, `app.jar` produced by the standard `jar` task does not normally include Guava's classes. If you only copy `app.jar` to another machine and run:

```bash
java -jar app.jar
```

The JVM may report missing Guava classes because dependency JARs were not distributed and the manifest does not point to external libraries.

There are three common deployment approaches:

1. Distribute the application JAR alongside a `lib/` directory and construct the classpath when running.
2. Create a fat JAR/uber JAR or executable archive with a mechanism to load dependencies.
3. Deploy the application into a runtime environment or container that has an established convention for providing dependencies.

### 6.1. Distributing libraries in a `lib/` directory

Example distribution structure:

```text
distribution/
├── app.jar
├── lib/
│   ├── guava.jar
│   ├── jackson-databind.jar
│   └── jackson-core.jar
└── bin/
    └── run.sh
```

Running on Linux/macOS:

```bash
java -cp "app.jar:lib/*" com.example.Main
```

Running on Windows:

```bat
java -cp "app.jar;lib/*" com.example.Main
```

The `lib/*` wildcard places JARs located directly inside the `lib` directory on the classpath. It does not recursively search subdirectories.

### 6.2. `java -jar` and `-cp` do not combine the way many people think

When running a main class with a classpath:

```bash
java -cp "app.jar:lib/*" com.example.Main
```

The JVM uses the specified classpath to locate classes.

When running:

```bash
java -jar app.jar
```

The JVM uses the specified JAR as the launch source and reads the main class from the manifest. Standard command-line classpath options are not applied as in main-class execution mode. If the application needs external JARs, you can declare `Class-Path` in the manifest or use an appropriate launcher/packaging mechanism.

Manifest example:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Class-Path: lib/guava.jar lib/jackson-databind.jar lib/jackson-core.jar
```

Paths in the manifest are interpreted relative to the location of the JAR containing the manifest. The referenced JARs must still be distributed in the proper location; the manifest does not embed them inside `app.jar`.

### 6.3. Fat JARs and executable archives

A fat JAR/uber JAR bundles the application and runtime dependencies into a single package or a specialized archive layout. Common tools include:

- Maven Shade Plugin.
- Maven Assembly Plugin.
- Gradle Shadow Plugin.
- Spring Boot `bootJar`.

With a Spring Boot executable JAR, dependencies are typically placed in a dedicated archive layout loaded by the Spring Boot launcher. Therefore, do not assume every executable JAR shares the layout of a plain JAR.

When building a fat JAR, consider duplicate resources, `META-INF/services`, JAR signatures, licenses, native libraries, and classloaders. Simply adding a dependency to the build file is not enough; the packaging task/plugin must be configured for the target goal.

## 7. Launchers and deployment environments can lose the classpath

An application running in the IDE but failing when deployed often happens because the IDE builds a complete classpath from the build model, while the deployment script invokes a single JAR file.

For example, the IDE runs:

```text
java -cp app.jar;lib/a.jar;lib/b.jar com.example.Main
```

while the server script only runs:

```bash
java -jar app.jar
```

The two commands have different classpath environments. Succeeding in the IDE does not prove the deployment package contains all dependencies.

Places to inspect:

- `.sh`, `.bat`, PowerShell scripts, or service units launching the application.
- The `CLASSPATH` environment variable if used by the launcher.
- `-cp`, `-classpath`, `-jar`, `--module-path` flags.
- Current working directory and relative paths.
- Contents of the `lib/` directory in the deployment package.
- Classloader configuration of the application server/container.
- Dockerfile, image layers, and `ENTRYPOINT`/`CMD` commands.
- Pipeline configuration that copies artifacts to the target machine.

Do not rely on a global `CLASSPATH` as a default solution. Launch commands should explicitly specify required dependencies so they remain reproducible and debuggable.

## 8. Classpath in Java: directories, JARs, and class lookup order

The classpath is a list of locations that a classloader uses to look up classes and resources. A classpath entry can be:

- A root directory containing compiled packages/classes.
- A JAR or ZIP file containing classes and resources.
- A wildcard pointing to JARs directly inside a directory, using syntax supported by the launcher.

Example:

```bash
java -cp "build/classes:lib/*:config" com.example.Main
```

On Windows:

```bat
java -cp "build\classes;lib\*;config" com.example.Main
```

The directory path `build/classes` must be the package root. If a class is named `com.example.Main`, the file must reside at `build/classes/com/example/Main.class`.

When multiple JARs contain the same class name, classpath order and classloader policies can determine which class is loaded. This can lead to compiling against a newer version while runtime loads an older one.

### 8.1. Inspecting the classpath used by a process

You can print the JVM classpath:

```java
public class ShowClasspath {
    public static void main(String[] args) {
        System.out.println(System.getProperty("java.class.path"));
    }
}
```

Note that in modular environments or containers with custom classloaders, `java.class.path` does not reflect all modules or classloaders the application can access. It is useful evidence for the application classpath, not a complete map of every loadable class.

To see class-loading sources in modern Java:

```bash
java -Xlog:class+load=info -cp "app.jar:lib/*" com.example.Main
```

This log can show which JAR or location a class was loaded from. When running inside a container, configure JVM options on the server process and inspect the corresponding classloader.

## 9. Classloaders: having a JAR on disk does not mean a classloader sees it

The JVM does not locate classes by scanning every JAR on disk. Classes are only searched in the sources known to the active classloader.

In a typical Java application, the system/application classloader uses the classpath. In an application server, plugin framework, or modular environment, there can be multiple classloaders with distinct scopes.

Example:

```text
JVM
 |
 +-- Platform/Class Loader
 |
 +-- Application Class Loader
 |      +-- app.jar
 |      +-- lib/a.jar
 |      +-- lib/b.jar
 |
 +-- Server/Plugin Class Loader
        +-- server-api.jar
        +-- plugin-x.jar
```

This diagram only illustrates a multi-classloader model; actual parent-child hierarchies and delegation rules depend on the platform. A JAR can exist on the filesystem yet sit outside the scope of the classloader that needs it.

In container environments:

- The server may provide APIs via a parent classloader.
- An application may have its own classloader per deployment.
- Some servers apply configurable rules favoring server classes or application classes.
- Two copies of the same class name loaded by different classloaders can be treated as two distinct types by the JVM.

Therefore, when encountering incompatible cast errors or `ClassCastException` even though two classes have the exact same full name, inspect which classloader defined each class.

## 10. JPMS: the module path differs from the classpath

Starting in Java 9, the Java Platform Module System (JPMS) lets applications declare modules and explicit module dependencies. A module typically has a `module-info.java` file.

Example:

```java
module com.example.app {
    requires java.logging;
    requires com.example.library;
}
```

The `requires` declaration states that the module needs to read another module. When compiling and running an application under the module system, required modules must be found and resolved on the module path (or belong to the appropriate module system).

### 10.1. Compiling and running modules

Example structure:

```text
src/
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
```

Compiling with a module path:

```bash
javac --module-path lib \
      -d out \
      --module-source-path src \
      -m com.example.app
```

Running a module:

```bash
java --module-path "out:lib" \
     --module com.example.app/com.example.app.Main
```

On Windows, replace `:` in the module path with `;`.

If a library is on the classpath while the application declares `requires com.example.library`, the JVM module resolver will not treat the JAR on the classpath as a module named `com.example.library`. Place the corresponding module on the module path or adjust the classpath/module design properly.

### 10.2. Modules do not just need to exist; packages must also be read and exported

JPMS enforces rules for readability and accessibility:

- `requires` declares a read relationship between modules.
- `exports` makes a package public so other modules can access public types in that package.
- `opens` allows deep reflective access into a package under module rules.
- `requires transitive` passes readability of a dependency to downstream consuming modules.
- `requires static` denotes a dependency needed at compile time that may be omitted from resolution at runtime.

Example library module:

```java
module com.example.library {
    exports com.example.library.api;
}
```

Application module:

```java
module com.example.app {
    requires com.example.library;
}
```

If a package is not exported, other modules cannot access public APIs in that package even if the JAR is on the module path. When frameworks use reflection, `opens` or appropriate package-opening options may be required.

### 10.3. `requires static` and compiling cleanly yet missing a module at runtime

The declaration:

```java
module com.example.app {
    requires static com.example.optional;
}
```

allows a dependency module to be required at compile time without being mandatory in the module graph at runtime. This fits optional APIs used only when present.

However, if code actually invokes classes from the optional module on a runtime branch where that module is absent, the application can still fail when loading classes or resolving linkage. `requires static` does not make the dependency magically available; it only adjusts module resolution requirements.

### 10.4. Classpath and the unnamed module

JARs placed on the classpath belong to the unnamed module. Code in a named module can interact with the unnamed module according to JPMS rules, but a named module cannot use `requires` to depend on an unnamed module by an ordinary module name.

Many legacy libraries without `module-info.class` can be used on the module path as automatic modules, whose module names are derived from metadata or the JAR filename. Automatic module names can differ from Maven `artifactId`s; inspect the actual module name instead of guessing.

If a project mixes classpath and module path, identify which libraries are named modules, automatic modules, and classpath entries. Having a JAR "on the machine" is not enough; it must be placed in the right location to be visible to the resolver and classloader.

## 11. ServiceLoader and dynamically loaded dependencies

Some APIs discover implementations via service providers instead of referencing concrete classes in source code. For example, JDBC drivers or plugins can be discovered via `ServiceLoader`.

Source code:

```java
ServiceLoader<MyService> services = ServiceLoader.load(MyService.class);
for (MyService service : services) {
    service.execute();
}
```

The compiler only needs to know the `MyService` interface. Implementations can be supplied in a separate JAR and registered via `META-INF/services/...` metadata on the classpath, or via `provides ... with ...` declarations in a module descriptor.

If the API is present but the provider JAR is missing or its metadata was not packaged properly, compilation still succeeds while the service list may be empty or fail when loading the provider.

With the module system, a provider module can declare:

```java
module com.example.provider {
    requires com.example.api;
    provides com.example.api.MyService
        with com.example.provider.DefaultMyService;
}
```

The service-consuming module declares:

```java
module com.example.app {
    requires com.example.api;
    uses com.example.api.MyService;
}
```

When running a modular application, provider modules must also be resolved and present in the appropriate module layer. Compiling against the API module alone does not automatically add provider implementations at runtime.

## 12. Maven and Gradle: finding missing dependencies

When an application lacks a class, compare the compile and runtime dependency graphs.

### 12.1. Maven

View the dependency tree:

```bash
./mvnw dependency:tree
```

Filter for a specific dependency:

```bash
./mvnw dependency:tree -Dincludes=org.postgresql:postgresql
```

Generate the runtime classpath:

```bash
./mvnw dependency:build-classpath \
    -Dmdep.outputFile=runtime-classpath.txt
```

The `dependency:build-classpath` command requires the Maven Dependency Plugin. Check scopes and plugin configuration when outputting a specific classpath. For a WAR, inspect the archive contents:

```bash
jar --list --file target/order-web.war
```

Review the dependencies inside `WEB-INF/lib/` and compare them with what the container provides. For a plain JAR, do not expect all Maven dependencies to be inside the JAR file.

### 12.2. Gradle

Compare the two graphs:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

Check why a dependency was chosen:

```bash
./gradlew dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
```

Inspect tasks and output:

```bash
./gradlew tasks --all
jar --list --file build/libs/app.jar
```

If an application uses the Java Library plugin, distinguish dependencies exposed via `api` from internal ones via `implementation`. If a dependency is marked `compileOnly`, it will not automatically appear on the runtime classpath. If building a WAR, also inspect the WAR plugin's provided configuration.

## 13. Inspecting the actual artifact instead of just the build file

A build file expresses configuration intent. The produced artifact reveals the actual contents you will deploy.

For a JAR, list its contents:

```bash
jar --list --file build/libs/app.jar
```

Or use a ZIP tool to inspect the archive. Check:

- Are the main classes and required resources present?
- Are dependencies expected to be embedded in a fat JAR actually there?
- Are `META-INF/MANIFEST.MF` and `Main-Class` present?
- Is `Class-Path` present if using external dependent JARs?
- Are `META-INF/services/` or required module descriptors present?

For a WAR, inspect `WEB-INF/classes`, `WEB-INF/lib`, and metadata layout. For a Spring Boot executable JAR, examine its dedicated archive structure, such as `BOOT-INF/lib` and `BOOT-INF/classes`.

If the artifact is right yet the application still lacks libraries, check the launch command, classpath/module path, and classloader in the target environment.

## 14. Step-by-step investigation workflow

When receiving a missing-library error, gather evidence step by step:

**Step 1 — Record the exact error.** Capture the full name of the missing class/module and the initial stack trace. Distinguish `ClassNotFoundException`, `NoClassDefFoundError`, `FindException`, `NoSuchMethodError`, and `UnsupportedClassVersionError`.

**Step 2 — Determine when the error occurs.** Does it occur at startup, when invoking a feature, loading a plugin, opening a database connection, or when a framework scans components? Errors occurring only on specific execution branches may involve reflection or service providers.

**Step 3 — Inspect compile and runtime graphs.** Use Maven `dependency:tree`/`dependency:build-classpath` or Gradle `dependencies --configuration compileClasspath/runtimeClasspath`.

**Step 4 — Check scopes and versions.** Look for `provided`, `compileOnly`, `runtime`, `runtimeOnly`, `test`, and dependency exclusions. Check the actual resolved version after mediation/selection.

**Step 5 — Inspect the artifact.** List JAR/WAR contents and verify whether the library is distributed. Inspect the manifest, service metadata, and module descriptor if present.

**Step 6 — Check the launch command.** Verify `-cp`, `-jar`, `--module-path`, working directory, `lib/` folder, and script/service/Docker entrypoints.

**Step 7 — Inspect the actual runtime.** Verify the JDK/JRE, server/container, module graph, classloader, and loaded library versions.

**Step 8 — Fix the owning source and re-run.** Adjust dependency declarations, packaging, or deployment configuration in the proper place; then rebuild and verify the artifact/runtime.

Do not start by randomly adding more JARs to the classpath. That can mask configuration errors and create hard-to-detect version conflicts.

## 15. Symptom and first-check table

| Symptom | First place to check |
|---|---|
| `ClassNotFoundException: org.postgresql.Driver` | Is the driver on the runtime classpath? Is it declared `provided`, `compileOnly`, or missing from `lib/`? |
| `NoClassDefFoundError: com/fasterxml/...` | Is a runtime dependency or transitive dependency missing from the artifact/deployment? |
| `NoSuchMethodError` in a library | Which version is runtime loading? Are multiple versions on the classpath or in the container? |
| Runs in IDE but `java -jar` fails | IDE builds the full classpath; does the JAR have manifest `Class-Path` or fat packaging? |
| Runs with `java -cp` but `java -jar` fails | `-jar` does not use the command-line classpath in the usual way; inspect manifest/packaging |
| WAR runs on server A but fails on server B | Do the two containers provide the same APIs/versions and classloader policies? |
| `FindException: Module ... not found` | Is the module on `--module-path` and resolved? |
| `IllegalAccessError` or reflective access error | Does the module have appropriate `exports`/`opens`? Is internal JDK API used? |
| Provider not found | Inspect `META-INF/services`, `uses`/`provides`, and whether the provider JAR/module is in runtime |
| `UnsupportedClassVersionError` | Is the Java runtime new enough for the bytecode? |

## 16. Complete example: compilation succeeds yet JDBC driver is missing

Suppose an application uses the JDBC API:

```java
import java.sql.Connection;
import java.sql.DriverManager;

public class DatabaseCheck {
    public static void main(String[] args) throws Exception {
        try (Connection connection = DriverManager.getConnection(
                "jdbc:postgresql://localhost:5432/app",
                "app",
                "secret")) {
            System.out.println(connection.isValid(2));
        }
    }
}
```

The source code only references `java.sql`, an API belonging to the Java platform. The compiler does not need the PostgreSQL driver to compile this code. However, at runtime, JDBC needs to find a suitable driver for the `jdbc:postgresql:` URL. If the driver is absent from the runtime classpath, `DriverManager` may report that no suitable driver was found.

Maven should declare the driver as a runtime dependency:

```xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.4</version>
    <scope>runtime</scope>
</dependency>
```

Gradle:

```kotlin
dependencies {
    runtimeOnly("org.postgresql:postgresql:42.7.4")
}
```

The build tool will include the driver in the runtime dependency graph. However, if you build a plain JAR and copy only the application JAR to another machine, the driver must still be distributed separately or embedded with appropriate packaging. A correct dependency graph does not automatically guarantee the deployed file contains every library.

## 17. Complete example: container-provided Servlet API

A servlet using `jakarta.servlet` needs the API at compile time. The project can declare Maven scope `provided` or Gradle `compileOnly`/corresponding WAR provided configuration.

Maven:

```xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
```

Successful compilation is expected. When packaging a WAR, the API normally does not reside in `WEB-INF/lib`; the container must supply a compatible API and implementation. If the WAR is deployed to a server that does not support Jakarta Servlet 6 or has an incompatible classloader configuration, the application may fail even though compilation succeeded.

In this case, the proper solution may be choosing a compatible container or adjusting the target API version. Arbitrarily bundling the Servlet API into the WAR can conflict with the API supplied by the server.

## 18. Key takeaways

- The compile classpath and runtime classpath are two distinct dependency sets.
- The compiler only verifies the types needed for compilation; it does not ensure libraries are distributed at runtime.
- Maven scopes `provided`, `test`, and Gradle `compileOnly` can omit dependencies from the application runtime classpath.
- Maven `runtime` and Gradle `runtimeOnly` are for dependencies needed at runtime that are not needed on the main compile classpath.
- Plain JARs do not contain all dependencies by default; a `lib/` folder, manifest classpath, fat JAR, or environment-provided libraries are required.
- `java -jar` uses the manifest and does not apply `-cp` like main-class execution mode.
- The classpath and module path are different lookup/resolution mechanisms; JPMS also has `requires`, `exports`, `opens`, `uses`, and `provides`.
- `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError`, and `FindException` point to different categories of root causes.
- The dependency graph, actual artifact, launch command, and runtime classloader must all be inspected.

When a program compiles cleanly yet lacks a library at runtime, trace the entire path of the dependency: where it is declared, whether it is on the compile classpath, whether it is in the runtime graph, how it is packaged or provided by the environment, and whether the classloader/module resolver can see it. Checking those steps reveals where to fix the issue without adding JARs by guesswork.
