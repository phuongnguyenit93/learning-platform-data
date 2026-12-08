# ClassNotFoundException and NoClassDefFoundError in a Build Context

A Java application can compile cleanly and still fail immediately at runtime with a class-not-found error. Two common errors are **ClassNotFoundException** and **NoClassDefFoundError**. Both relate to the JVM or a class loader failing to provide a required class, yet they occur in different situations.

In a build context, the cause usually lies in differences between the compile classpath and runtime classpath, dependency scopes, artifact packaging, module configuration, or the deployment environment's class loaders. A library may be present during compilation yet omitted from the runnable package; a transitive dependency may be excluded; or a class may exist yet fail to initialize due to another missing dependency.

To handle this properly, read the exact error type, identify the class name the JVM could not find, locate the artifact that owns the class, and then inspect the dependency graph and classpath at the exact stage where the failure occurred. Simply tossing a random JAR onto the classpath can mask symptoms without fixing the root cause.

## 1. What Do These Two Errors Have in Common?

Java uses class loaders to load class definitions when the program needs them. A class can be loaded when:

- The JVM initializes the class containing the `main` method.
- Bytecode references a type that needs to be linked.
- The program calls `Class.forName` or `ClassLoader.loadClass`.
- A framework scans for components, plugins, or drivers.
- A service loader or dependency injection looks up implementations.
- The JVM needs to load a superclass, interface, or dependent type of another class.

If a required class cannot be found or linked, the program can fail before or during business logic execution.

Both errors share the outward symptom of a missing class, yet the exception/error type reveals how the class was requested:

| Type | Hierarchy | Typical situation |
| --- | --- | --- |
| **ClassNotFoundException** | Checked exception, extends Exception | Code requests loading a class by name, and the class loader cannot find that class. |
| **NoClassDefFoundError** | Error, belongs to LinkageError | The JVM needs the definition of a referenced class during linking or execution and cannot supply it; can also occur after prior class initialization failed. |

Do not treat the two as interchangeable spellings of the same error. How the class is loaded and when it occurs are critical when diagnosing.

## 2. What Is ClassNotFoundException?

**ClassNotFoundException** occurs when code asks a class loader to find a class by name, and the class loader cannot locate the corresponding class definition.

Example:

    public class PluginLoader {
        public static void main(String[] args) throws Exception {
            Class<?> type = Class.forName("com.example.plugins.CsvPlugin");
            System.out.println(type.getName());
        }
    }

If `com.example.plugins.CsvPlugin` is not on the classpath or not accessible by the class loader being used, calling `Class.forName` can throw `ClassNotFoundException`.

APIs that can throw this error:

- `Class.forName(String)`.
- `ClassLoader.loadClass(String)`.
- Certain framework or plugin APIs that perform class loading by name.

### Why does it commonly appear at runtime?

The compiler does not necessarily know every class name requested as a string. In the example above, `"com.example.plugins.CsvPlugin"` is a string literal. If source code does not directly reference the `CsvPlugin` type, the compiler may not require that class on the compile classpath.

The program still compiles, yet at runtime `Class.forName` asks the class loader to find the class. If the artifact containing the class is absent from the runtime classpath, the error appears.

### The class name must be fully qualified

`Class.forName` usually takes the fully qualified name including the package:

    Class.forName("com.example.plugins.CsvPlugin");

Not:

    Class.forName("CsvPlugin");

Unless the class actually lives in the default package, a class name string missing its package will not match. Java is also case-sensitive in class names; this is especially prone to causing errors when building on Windows and deploying to Linux.

## 3. What Is NoClassDefFoundError?

**NoClassDefFoundError** is an Error belonging to `LinkageError`. The JVM throws this error when it needs a class definition and cannot locate or use it during linking or execution.

Example:

    public class OrderService {
        private final PaymentClient client = new PaymentClient();

        public void pay() {
            client.charge();
        }
    }

If `OrderService` was compiled with `PaymentClient` present on the compile classpath, yet when running the JAR the JAR containing `PaymentClient` is missing from the runtime classpath, the JVM can throw `NoClassDefFoundError` when it needs to load or link that type.

The error can also appear when a class depends on another missing class. For instance, `PaymentClient` exists yet a type that `PaymentClient` needs is missing. When reading the stack trace, the class name in the message may be the missing dependent class rather than the class your application calls directly.

### When a class previously failed to initialize

Another important case: the first time the JVM initializes a class, its static initializer fails. The initial attempt can produce `ExceptionInInitializerError`. Afterward, if the program keeps requesting that class, the JVM can throw `NoClassDefFoundError` with a message like:

    Could not initialize class com.example.Configuration

Example:

    public class Configuration {
        static {
            if (System.getProperty("config.path") == null) {
                throw new IllegalStateException("Missing config.path");
            }
        }
    }

If the static initializer throws an exception, the JVM marks the class as failed to initialize. Subsequent uses can report `NoClassDefFoundError` even though the `.class` file still exists on the classpath.

Therefore, not every `NoClassDefFoundError` means the JAR containing that class is missing. Look for the first exception, especially `ExceptionInInitializerError` or a failure inside a static initializer.

## 4. Comparing ClassNotFoundException and NoClassDefFoundError

| Criterion | ClassNotFoundException | NoClassDefFoundError |
| --- | --- | --- |
| Kind | Checked exception | Error under LinkageError |
| Common situation | Loading a class by name via a class loader | JVM needs to link or use a referenced class |
| API examples | Class.forName, ClassLoader.loadClass | Bytecode linking, loading dependent types |
| Common causes | Class is outside the class loader's search scope | Class or dependency missing at runtime; class previously failed initialization |
| Can occur even if compile succeeds? | Yes, especially when class names are loaded dynamically | Yes, when compile classpath differs from runtime classpath |
| First investigation step | Locate where class loading is called and which class loader is used | Identify the missing class, runtime classpath, and prior initialization errors |

Easy-to-remember examples:

- Code calls `Class.forName("com.example.Driver")` yet the driver is not found: usually `ClassNotFoundException`.
- Bytecode needs `com.example.Driver` yet the JAR containing that class is missing at runtime: usually `NoClassDefFoundError`.
- Class `Configuration` exists yet its static initializer failed on first use: later uses can hit `NoClassDefFoundError` with a message saying it could not initialize the class.

## 5. Compile Classpath and Runtime Classpath Differ

This is the most important cause in a build context.

The compile classpath is the set of classes the compiler is allowed to see when compiling source code. The runtime classpath is the set of classes and resources the JVM can load when running the program or tests.

A dependency can be on the compile classpath yet absent from the runtime classpath. In that case, the compiler reports no error, yet the JVM cannot find the class at runtime.

Diagram:

    Java source code
         |
         v
    Compile classpath
         |
         v
      javac
         |
         v
       .class
         |
         v
    Runtime classpath
         |
         v
        JVM

If a library is only on the compile classpath, the emitted bytecode can still hold references to types from that library. The JVM needs the library when loading or executing the related code.

### Example

Suppose source code uses:

    import com.example.payment.PaymentClient;

The compiler finds `PaymentClient` because the dependency was declared for compilation. Yet when running:

    java -cp app.jar com.example.Main

if `app.jar` does not contain `PaymentClient` and the library JAR is not added to the classpath, the JVM can throw `NoClassDefFoundError`.

A proper build must ensure dependencies required at runtime are included on the runtime classpath or packaged appropriately.

## 6. Maven Dependency Scopes Can Create Classpath Gaps

Maven scopes decide which stages a dependency is used in and whether it is transitively propagated to consumers.

| Scope | Main source compile | Application runtime | Test | Common meaning |
| --- | --- | --- | --- | --- |
| compile | Yes | Yes | Yes | Standard dependency, transitive |
| provided | Yes | Usually supplied by environment | Yes | API supplied by container/runtime |
| runtime | Not used to compile main source | Yes | Yes | Library needed only at runtime |
| test | No | No | Yes | Used only for tests |
| system | Yes | Yes per config | Yes | Local JAR path; discouraged |

### Using provided when the runtime does not supply it

Example:

    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>6.0.0</version>
        <scope>provided</scope>
    </dependency>

`provided` scope fits when deploying the application into a servlet container that supplies the Servlet API. If you run the application as a standalone process without a container providing the API, the class may be missing at runtime.

### Using test scope for a dependency needed at runtime

If a library is declared with `test` scope yet application code needs it at runtime, the library will not be on the application's runtime classpath. Tests may pass because the test classpath includes test dependencies, yet the deployed application can fail.

### Transitive dependencies excluded

A dependency may be omitted via `exclusions` or `optional`. If the application needs a class living in an excluded dependency, declare the appropriate dependency explicitly.

Example:

    <dependency>
        <groupId>com.example</groupId>
        <artifactId>reporting-client</artifactId>
        <version>2.1.0</version>
        <exclusions>
            <exclusion>
                <groupId>com.example</groupId>
                <artifactId>shared-core</artifactId>
            </exclusion>
        </exclusions>
    </dependency>

If `reporting-client` needs `shared-core` at runtime and the application does not supply another version, a class-loading error can occur.

## 7. Dependency Configurations in Gradle

Gradle separates configurations used for compile and runtime.

Common configurations with the Java Plugin:

| Configuration | Role |
| --- | --- |
| implementation | Internal module dependency, used for compile and runtime |
| api | Dependency exposed on the API of a library module |
| compileOnly | Present at compile time, not automatically included at runtime |
| runtimeOnly | Needed only at runtime |
| testImplementation | Dependency of test code |
| testRuntimeOnly | Dependency needed only when running tests |

### compileOnly can cause missing classes at runtime

Example:

    dependencies {
        compileOnly 'com.example:payment-api:1.2.0'
    }

If application code uses `PaymentClient` from this dependency while the runtime does not supply the corresponding JAR, the JVM can throw `NoClassDefFoundError`.

`compileOnly` suits annotation APIs or APIs supplied by the runtime environment, provided the runtime genuinely supplies them.

### runtimeOnly for implementations loaded at runtime

Example JDBC driver:

    dependencies {
        runtimeOnly 'org.postgresql:postgresql:42.7.3'
    }

The driver can be loaded via `DriverManager` or a service provider. It is not necessarily needed for compilation if application code uses only the standard JDBC API supplied by the JDK.

If the driver is absent from the runtime classpath, the application may fail to find a suitable driver or load the implementation.

### Inspecting the appropriate configuration

To inspect the runtime classpath:

    ./gradlew dependencies --configuration runtimeClasspath

To inspect the compile classpath:

    ./gradlew dependencies --configuration compileClasspath

For tests:

    ./gradlew dependencies --configuration testRuntimeClasspath

If a dependency appears in `compileClasspath` yet is missing from `runtimeClasspath`, check whether it was declared as `compileOnly`, excluded, or not propagated as intended.

## 8. Why Do Tests Pass While the Deployed Application Fails?

The test runtime classpath usually contains more dependencies than the main artifact's runtime:

- Test frameworks and engines.
- Mocking libraries.
- Test fixtures.
- Dependencies declared only with `testImplementation` or `test` scope.
- Extra configurations added by test plugins.

A class can exist when running tests yet be absent from the application package. Therefore, passing tests do not prove the deployment package contains all needed dependencies.

Example:

    dependencies {
        testImplementation 'com.example:payment-sdk:3.0.0'
    }

Tests use `PaymentClient` and pass. Yet application code also calls `PaymentClient` at runtime, while the dependency is only in `testImplementation`. The production artifact lacks that library and can fail.

If a library is genuinely needed in production, declare it with `implementation` or `api` as appropriate. Do not rely on the test classpath to cover dependencies missing at runtime.

## 9. Dependency Present in the Graph Yet Missing from the Artifact

A successfully resolved dependency does not mean its JAR was embedded into the main artifact.

For instance, Gradle or Maven normally builds a thin JAR containing only the project's own classes and resources. Dependencies remain separate and must be supplied via the classpath or another distribution mechanism.

### Running a thin JAR

The command:

    java -jar app.jar

only works if the manifest and packaging provide sufficient classpath information, or if the JAR is self-contained with all needed classes. If a thin JAR does not declare dependencies, the JVM may fail to locate external classes.

One way to run with separate dependencies:

    java -cp "app.jar;lib/*" com.example.Main

On Linux/macOS, the classpath separator is typically a colon:

    java -cp "app.jar:lib/*" com.example.Main

The classpath separator on Windows is a semicolon; on Unix-like systems it is a colon.

### Fat JAR or uber JAR

A fat JAR/uber JAR packages the application together with its dependencies in a structure supported by a plugin. For example, a Spring Boot executable JAR usually places dependencies in `BOOT-INF/lib` and uses a dedicated launcher to set up the class loader.

If the packaging plugin did not run, was misconfigured, or excluded dependencies, the final JAR can lack classes even when the build-time dependency graph was complete.

Inspect the contents of the final artifact, not just the dependency report.

## 10. Inspecting JAR Contents and Classpath

### Listing JAR contents

Use the command:

    jar tf app.jar

Look for the needed class, e.g.:

    com/example/payment/PaymentClient.class

If that class is not inside the main JAR, check whether it belongs in a separate dependency JAR or needs to be packaged into the fat JAR.

### Checking the manifest

You can inspect the manifest using:

    jar xf app.jar META-INF/MANIFEST.MF

Then read:

    META-INF/MANIFEST.MF

For traditional executable JARs, the `Main-Class` attribute specifies the entry point class. The `Class-Path` attribute can list dependent JARs by relative URL. Other packaging mechanisms such as Spring Boot have their own launchers and layout.

### Checking the runtime classpath

When running via a script, service, or container, examine the exact command line and environment variables:

- `-cp` or `-classpath` arguments.
- `CLASSPATH` variable if used.
- Working directory affecting relative paths.
- Manifest `Class-Path`.
- `lib` directory and which JARs are actually present.
- Class loader or launcher provided by the framework.

Do not inspect only the classpath in the IDE. The IDE may automatically add dependencies that deployment scripts or direct `java` commands lack.

## 11. Transitive Dependencies and Version Conflicts

A class can be missing because a transitive dependency was omitted from runtime or the chosen version is incompatible.

Example:

    application
       +----> reporting-client
       |          +----> shared-core:1.8
       |
       +----> http-adapter
                  +----> shared-core:2.0

The build tool picks one version per resolution rules. If the chosen version lacks a class or method needed by another library, a linkage error can occur.

`NoClassDefFoundError` can appear when a dependent class is missing. If the class exists yet its API is incompatible, other errors like `NoSuchMethodError` or `AbstractMethodError` may appear.

### Maven

View the dependency tree:

    mvn dependency:tree

Filter to the relevant dependency:

    mvn dependency:tree -Dincludes=com.example:shared-core

Inspect runtime scope:

    mvn dependency:tree -Dscope=runtime

Check the chosen version, exclusions, and scope. If a dependency is needed at runtime yet was excluded, explicitly declare a compatible version or adjust exclusions.

### Gradle

Inspect the runtime graph:

    ./gradlew dependencies --configuration runtimeClasspath

Explain a module:

    ./gradlew dependencyInsight --dependency shared-core --configuration runtimeClasspath

`dependencyInsight` shows requested versions, the chosen version, and why it was selected. If the module is absent from `runtimeClasspath`, trace back through declared configurations and exclusion rules.

## 12. Which Classes Can a Class Loader See?

Even when a JAR exists on the machine, the class loader performing the request may still be unable to see it.

Java can have multiple class loaders:

- Bootstrap class loader: loads core platform classes.
- Platform class loader: loads additional platform modules.
- Application class loader: usually loads classes from the application classpath.
- Custom class loaders: frameworks, plugin systems, or containers can create separate loaders.

An application server may have a separate class loader per web application. A plugin framework may use dedicated loaders to isolate dependencies. A JAR on the main application's classpath is not guaranteed to be visible to child loaders or plugin loaders in every direction.

### Context class loader

Some frameworks use the thread context class loader to look up providers, resources, or implementations. If code runs on a thread whose context class loader differs from the expected loader, `Class.forName` or `ServiceLoader` may fail to locate the class.

Example:

    ClassLoader loader = Thread.currentThread().getContextClassLoader();
    Class<?> type = loader.loadClass("com.example.plugins.CsvPlugin");

If the loader does not have visibility into the JAR containing `CsvPlugin`, the call can throw `ClassNotFoundException`.

When investigating plugins or application servers, identify which loader is performing the load, rather than just checking whether the JAR exists somewhere.

## 13. JPMS and the Module Path

The Java Platform Module System adds the module path and readability/exports rules. A class can exist inside a module, yet the current module may not read that module or the package may not be exported as required.

Errors from module access are often `FindException`, `LayerInstantiationException`, `IllegalAccessError`, or module-related errors, rather than necessarily `ClassNotFoundException`/`NoClassDefFoundError`. Still, misconfiguring the module path can also prevent modules or classes from being found during startup.

When an application uses `module-info.java`, check:

- Does the module path contain the needed modules?
- Is the module name exact as requested?
- Is the module resolved in the current configuration?
- Does `requires` declare the needed module?
- Is the package exported/opened as required?
- Is there confusion between classpath and module path?

Do not fix every class-loading error by moving all dependencies onto the classpath. Determine whether the project runs on the classpath or module path and read the specific module message.

## 14. ClassNotFoundException Due to Frameworks or Service Loading

Some libraries do not reference implementations directly in bytecode; instead, they look up classes by name or through a service provider.

Example:

    Class.forName("org.postgresql.Driver");

If the JDBC driver is absent from the runtime classpath, the call can throw `ClassNotFoundException`.

Modern libraries often auto-register JDBC drivers via the Service Provider Interface. In that case, application code might not call `Class.forName` directly. Still, the driver JAR and its service metadata file must exist in the runtime artifact/classpath.

Similarly, `ServiceLoader`:

    ServiceLoader<MyPlugin> plugins = ServiceLoader.load(MyPlugin.class);

requires the implementation and appropriate provider metadata. If the provider is missing or the class loader cannot see it, the framework may fail to locate any implementation. Some frameworks throw their own exception instead of `ClassNotFoundException`.

When a framework reports it cannot find a plugin, driver, or provider, inspect all of:

- The implementation JAR.
- `META-INF/services` files.
- The class loader used to discover providers.
- Whether fat JAR/shaded JAR packaging preserved or merged service metadata properly.

## 15. Annotation Processors and Compile-Only Dependencies

Some libraries are needed only during compilation, such as annotation processors. They can be declared on the annotation processor path rather than the runtime classpath.

Example Lombok:

    dependencies {
        compileOnly 'org.projectlombok:lombok:1.18.32'
        annotationProcessor 'org.projectlombok:lombok:1.18.32'
    }

Lombok processes annotations during compilation and is usually not needed at runtime. If an annotation library is used solely for code generation, its absence at runtime is normal.

However, if application code directly uses a runtime class from a library declared `compileOnly`, the runtime will lack that class. Distinguish dependencies that solely serve the compiler from dependencies needed by bytecode or frameworks at runtime.

## 16. Errors Due to Packaging or Shading

Plugins that create fat JARs, shaded JARs, or executable archives can:

- Omit a dependency from the package.
- Exclude a dependency via filters.
- Rename packages through relocation.
- Fail to merge service metadata properly.
- Overwrite resources or the manifest.
- Produce a different artifact from the one the deployment pipeline deploys.

For example, the Maven Shade Plugin can relocate:

    <relocations>
        <relocation>
            <pattern>com.example.internal</pattern>
            <shadedPattern>com.example.app.internal</shadedPattern>
        </relocation>
    </relocations>

If code or metadata still references the old class name after the class was relocated, class loading can fail. Relocation needs to cover bytecode references as well as certain metadata/config files containing class names.

With Spring Boot executable JARs, dependencies normally live inside `BOOT-INF/lib` and are handled by the launcher. You cannot assume every dependency class must sit at the root of the JAR.

Check the final generated artifact with `jar tf`, read the manifest, and verify the exact file deployed. Artifacts in `target/`, `build/libs/`, and the uploaded artifact may not match if the pipeline has a separate repackage or copy step.

## 17. Reading the Stack Trace in the Proper Order

When encountering an error, find:

1. The exception/error type on the first line.
2. The fully qualified name of the missing class.
3. The first line of application or framework code requesting that class.
4. Nested causes.
5. Any preceding `ExceptionInInitializerError`.
6. Whether the error occurs during tests, application startup, feature invocation, or plugin loading.

Example:

    Exception in thread "main" java.lang.NoClassDefFoundError: com/example/PaymentClient
        at com.example.app.Main.main(Main.java:12)
    Caused by: java.lang.ClassNotFoundException: com.example.PaymentClient
        at java.base/jdk.internal.loader.BuiltinClassLoader.loadClass(...)

The stack trace shows the JVM could not locate `PaymentClient`. The cause shows the class loader failed to find the class. Next, determine which artifact provides the class and why that artifact is absent from the runtime classpath.

Some messages contain slashes instead of dots in the class name, such as `com/example/PaymentClient`. This is how the JVM formats internal names in certain linkage errors.

## 18. Useful Diagnostic Commands

### Maven

View dependency tree:

    mvn dependency:tree

View only runtime dependencies:

    mvn dependency:tree -Dscope=runtime

Filter a single artifact:

    mvn dependency:tree -Dincludes=com.example:payment-client

Inspect the generated runtime classpath:

    mvn dependency:build-classpath -Dmdep.outputFile=runtime-classpath.txt

View effective POM:

    mvn help:effective-pom

Run with verbose logs:

    mvn -X test

Note: `dependency:build-classpath` only builds a classpath list from dependencies according to plugin configuration; verify the right scope and module. It does not prove the final packaged artifact contains all libraries.

### Gradle

View runtime dependencies:

    ./gradlew dependencies --configuration runtimeClasspath

View test runtime dependencies:

    ./gradlew dependencies --configuration testRuntimeClasspath

Explain a module:

    ./gradlew dependencyInsight --dependency payment-client --configuration runtimeClasspath

Run task with logs:

    ./gradlew run --info

View project tasks:

    ./gradlew tasks

If a project uses the `application` plugin, the `run` task normally configures the runtime classpath per application configuration. If running the main class manually with `java -cp`, make sure the constructed classpath matches that configuration.

### Inspecting JARs

    jar tf payment-client.jar

Search for a specific class:

    jar tf payment-client.jar | findstr PaymentClient

On Linux/macOS, use `grep` instead of `findstr`.

### Tracing class loading

On JDK 9 and newer:

    java -Xlog:class+load=info -cp "app.jar;lib/*" com.example.Main

On older JDKs:

    java -verbose:class -cp "app.jar;lib/*" com.example.Main

Class loading logs help identify where classes are loaded from and whether the JVM attempted to find the class. Output can be very long; filter by the package or class name under investigation.

## 19. Example: Maven Compiles Successfully yet Runtime Lacks Dependency

Suppose a project uses `PaymentClient`:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>payment-sdk</artifactId>
            <version>3.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

Source code:

    import com.example.payment.PaymentClient;

    public class Main {
        public static void main(String[] args) {
            new PaymentClient().charge();
        }
    }

Maven compiles successfully because a `provided` dependency is on the compile classpath. Yet when running:

    java -cp target/app.jar com.example.Main

if the environment does not supply `payment-sdk`, the JVM can throw `NoClassDefFoundError`.

Investigation steps:

1. Confirm the scope of `payment-sdk` in the POM.
2. Check `mvn dependency:tree -Dscope=runtime`.
3. Check whether the deployment artifact contains or references `payment-sdk`.
4. Determine whether the runtime supplies this library.
5. If the application must bundle the dependency itself, switch scope to `compile` or use an appropriate packaging configuration.
6. Re-run tests and inspect the final artifact.

Do not mechanically switch `provided` to `compile` if the deployment environment actually provides the library. In that case, verify whether the library version on the container/server is compatible.

## 20. Example: Gradle compileOnly Causes Failure at Runtime

Suppose `build.gradle`:

    plugins {
        id 'application'
    }

    dependencies {
        compileOnly 'com.example:payment-sdk:3.0.0'
    }

Source code uses `PaymentClient`. Compilation succeeds because the dependency is on `compileClasspath`. However, the application's `runtimeClasspath` lacks `payment-sdk`.

Check:

    ./gradlew dependencies --configuration compileClasspath
    ./gradlew dependencies --configuration runtimeClasspath

If the library must be present at runtime, declare:

    dependencies {
        implementation 'com.example:payment-sdk:3.0.0'
    }

If it is only needed at runtime and not for compilation, `runtimeOnly` can be used. Choose the configuration based on how source code and the application use the library.

## 21. Example: ClassNotFoundException from Loading a Plugin by Name

Suppose an application has configuration:

    plugin.class=com.example.plugins.CsvPlugin

And code:

    String pluginName = properties.getProperty("plugin.class");
    Class<?> pluginType = Class.forName(pluginName);

If the plugin JAR is not placed in the plugins directory or not added to the class loader, the application can throw `ClassNotFoundException`.

When plugins are loaded from a separate directory, adding the JAR to the application classpath may be insufficient if the plugin loader uses its own `URLClassLoader`. Check:

- Plugin directory path.
- Does the JAR exist and is it readable?
- Are the package and class name accurate?
- Which class loader executes `loadClass`?
- Does the plugin have its own transitive dependencies?
- Is the plugin API provided by the application compatible?

When using `URLClassLoader`, check the actual URLs and file access permissions. Avoid assuming the working directory is always the directory containing the application.

## 22. Example: NoClassDefFoundError Due to Static Initialization

Suppose:

    public class Settings {
        static final String ENDPOINT = loadEndpoint();

        private static String loadEndpoint() {
            String value = System.getenv("PAYMENT_ENDPOINT");
            if (value == null) {
                throw new IllegalStateException("PAYMENT_ENDPOINT is required");
            }
            return value;
        }
    }

If the environment variable does not exist, the first time the JVM initializes `Settings` it can throw `ExceptionInInitializerError` caused by `IllegalStateException`. If code continues referencing `Settings` afterward, you may see:

    NoClassDefFoundError: Could not initialize class com.example.Settings

In this case, the `Settings.class` file is not missing. The cause is that static initialization failed. Find the first error in the log and fix the environment configuration or initialization logic.

Do not just add JARs or alter the classpath when the message includes `Could not initialize class`.

## 23. Common Causes and Remedies

| Cause | Symptom | Remedy |
| --- | --- | --- |
| Dependency only on compile classpath | Compile passes, runtime lacks class | Check Maven scope or Gradle `compileOnly`; declare appropriate runtime dependency |
| Test-only dependency | Tests pass yet deployed app fails | Move dependency needed in production into the main configuration |
| Transitive dependency excluded/optional | A class from a sub-library is missing | Inspect dependency tree and declare the needed dependency |
| Packaged artifact missing JAR | Present in dependency graph yet missing in runtime package | Check thin/fat JAR, manifest, repackage plugin, and `lib` folder |
| Running with wrong classpath | IDE runs fine, command line fails | Compare run command and actual `runtimeClasspath` |
| Wrong name/package/case | `Class.forName` cannot find class | Use fully qualified name and verify case sensitivity |
| Separate plugin/class loader | JAR exists yet loader cannot see it | Inspect loader, URLs, plugin directory, and context class loader |
| Missing dependency of a dependency | Main class present yet dependent type missing | Read stack trace and runtime dependency graph |
| Static initializer failed | `NoClassDefFoundError: Could not initialize class` | Find initial `ExceptionInInitializerError` and fix cause |
| Wrong shading/relocation | Class or service metadata no longer has right name | Check shade config, relocations, and `META-INF/services` |
| Module path/readability | Module resolution or access error | Check module path, `requires`, `exports`, and module names |
| Wrong JAR version | Class present yet binary incompatible | Check selected version and other `LinkageError` failures |

## 24. Systematic Investigation Workflow

When encountering `ClassNotFoundException` or `NoClassDefFoundError`, proceed in order:

1. **Record the exact error:** exception/error type, class name, cause, and first stack trace.
2. **Identify the timing:** compile, test, application startup, feature call, or plugin loading.
3. **Identify the artifact owning the class:** find which JAR holds the package/class.
4. **Check the compile classpath:** is the dependency visible to the compiler?
5. **Check the runtime classpath:** is the dependency supplied at runtime?
6. **Check the dependency graph:** scope, configuration, version, exclusions, and transitive dependencies.
7. **Check the final artifact:** does the JAR/WAR/container contain or reference the right dependency?
8. **Check class loaders/modules:** which loader looks up the class, classpath or module path?
9. **Check class initialization:** was there a prior `ExceptionInInitializerError` or config error?
10. **Re-run in the right environment:** use command line and runtime matching deployment, not just the IDE.

A useful approach is to start from the class name in the error, locate the artifact containing the class, then work backward to the dependency declaring that artifact. Do not start by throwing all JARs onto the classpath, as that can mask a broken dependency graph or version conflict.

## 25. Preventing Errors in CI and Release Pipelines

To reduce missing-class errors appearing only after builds:

- Use scopes/configurations matching when the dependency is needed.
- Inspect `runtimeClasspath` rather than only `compileClasspath`.
- Run tests and smoke tests against the packaged artifact, not just from the IDE.
- Inspect the final JAR/WAR/container in CI.
- Use dependency trees to catch exclusions and conflicts.
- Pin dependency and plugin versions.
- Do not rely on dependencies accidentally present on a developer's machine.
- Verify classpath and environment variables in deployment scripts.
- For plugins, verify class loaders and service metadata.
- For JPMS applications, verify module paths and module descriptors.

A pipeline can include these steps:

    Compile
       |
       v
    Unit tests
       |
       v
    Package artifact
       |
       v
    Inspect package/runtime dependencies
       |
       v
    Launch smoke test from packaged artifact
       |
       v
    Publish/deploy

Smoke tests should run using the exact startup method used by the deployment environment. If production runs `java -jar` or a container image, test that exact artifact or image rather than only running the main class with an IDE-generated classpath.

## 26. Conclusion

`ClassNotFoundException` typically occurs when a class loader is asked to load a class by name and cannot find it. `NoClassDefFoundError` typically occurs when the JVM needs a class definition for linking or execution and cannot supply it; it can also appear after a class's static initialization fails.

In Java builds, common causes are compile classpath differing from runtime classpath, unsuitable dependency scopes, excluded transitive dependencies, packaged artifacts missing libraries, or a class loader lacking visibility to the JAR. Read the stack trace, identify the class and artifact, compare compile/runtime dependency graphs, inspect final package contents, and run smoke tests from the actual deployment artifact. Tracing the chain this way fixes the root cause rather than randomly adding JARs by trial and error.
