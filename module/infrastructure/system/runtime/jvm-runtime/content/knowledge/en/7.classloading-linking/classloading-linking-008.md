# Distinguishing `ClassNotFoundException` from `NoClassDefFoundError`

`ClassNotFoundException` and `NoClassDefFoundError` can both appear when the JVM cannot find a required class, yet they arise in different contexts. `ClassNotFoundException` is a checked exception typically thrown when a program requests loading a class via an API like `Class.forName()` or `ClassLoader.loadClass()` and the loader cannot find the class. `NoClassDefFoundError` is a `LinkageError`: the JVM needs a class definition to link or execute code but cannot supply that definition.

A common point of confusion is that a class can exist yet fail initialization. The first time a thread actively uses the class, the JVM may throw `ExceptionInInitializerError` (if the initializer fails with a non-`Error` exception). Subsequent uses may throw `NoClassDefFoundError` with a message like `Could not initialize class ...`. Therefore, not every `NoClassDefFoundError` means the `.class` file is missing.

This lesson belongs to the **Class Loading and Linking** chapter of the RUNTIME_JVM_RUNTIME module. You will distinguish the two errors by timing, mechanism, and cause, and then apply a workflow to inspect class loaders, classpath/module path, dependencies, and class initialization state.

After this lesson, you will be able to:

- Explain the differences in error hierarchy and originating context of the two exceptions.
- Distinguish an explicit class-loading request from the JVM needing a class to link bytecode.
- Identify the scenario where `NoClassDefFoundError` is caused by failed class initialization.
- Trace root causes from classpath, module path, transitive dependencies, class loaders, and artifact packaging.
- Use `Class.forName`, `ClassLoader.loadClass`, `jar`, `jdeps`, and class-loading logs for diagnosis.
- Distinguish these two errors from `ClassFormatError`, `VerifyError`, `UnsupportedClassVersionError`, and module access errors.

## 1. Quick Comparison

| Criterion | `ClassNotFoundException` | `NoClassDefFoundError` |
|---|---|---|
| Hierarchy | Checked exception; subclass of `ReflectiveOperationException`. | Error; subclass of `LinkageError`. |
| Common Context | Program requests loading a class via an API and the class loader cannot find the requested definition. | JVM needs an already-referenced class to link/execute but cannot find or define it; or the class previously failed initialization. |
| Where Commonly Seen | `Class.forName(name)`, `ClassLoader.loadClass(name)`. | Running bytecode referencing a missing class; resolving dependencies; reusing a class whose initialization failed. |
| Handling | Catch and handle as an anticipated class-loading outcome, if business logic permits. | Find the linkage/runtime cause; usually a configuration, packaging, compatibility, or initialization defect. |
| Operational Meaning | The class-loading API could not fulfill the request. | The application needs the class to proceed, yet the JVM cannot continue along that link. |

Remember two different questions:

- **Did the application actively ask a loader "load this class" and the loader failed to find it?** Usually `ClassNotFoundException`.
- **Does running bytecode need a class to continue, yet the JVM cannot define/link that class?** Usually `NoClassDefFoundError`.

This is a guiding heuristic, not a way to infer root cause solely from the error name. For `NoClassDefFoundError`, read the full message and `Caused by`, and verify which class is missing or which class failed initialization.

## 2. Where Does Class Loading Sit in the Class Lifecycle?

To understand both errors, place them in the JVM's class loading, linking, and initialization pipeline.

```mermaid
flowchart TD
    A[Request to use or load a class] --> B[Loading: locate and create Class]
    B --> C[Linking]
    C --> D[Verification]
    D --> E[Preparation]
    E --> F[Resolution]
    F --> G[Initialization]
    G --> H[Execute code]
    B -->|Not found when API requests| X[ClassNotFoundException]
    B -->|JVM cannot load referenced class| Y[NoClassDefFoundError]
    F -->|Linking symbolic reference fails| Y
    G -->|First-time initializer fails| Z[ExceptionInInitializerError or Error]
    Z -->|Class used later| Y2[NoClassDefFoundError: Could not initialize class]
```

Main phases:

1. **Loading:** the JVM locates the binary representation of the class and creates the corresponding `Class` object in runtime.
2. **Verification:** checks that the class file has valid structure and bytecode per JVM rules.
3. **Preparation:** creates `static` fields and assigns default values per rules; static initialization values from source code are normally executed during initialization.
4. **Resolution:** converts symbolic references in the runtime constant pool into usable references, such as references to classes, fields, or methods. Resolution timing can be performed in ways permitted by the specification, so errors may surface when a reference is used rather than necessarily at startup.
5. **Initialization:** executes the class initialization method (`<clinit>`) to run `static` assignments and static initializers in the prescribed order.

`ClassNotFoundException` is usually associated with explicit loading requests from an API. `NoClassDefFoundError` usually appears when the JVM needs a class during loading/resolution/linkage or when the class is already in a failed-initialization state.

## 3. `ClassNotFoundException`: Unsuccessful Class-Loading Request

`ClassNotFoundException` is a checked exception. It typically appears when the program calls a class-loading API by name, yet the class loader used cannot find a matching definition.

### 3.1. `Class.forName()`

Example:

```java
try {
    Class<?> pluginClass = Class.forName("com.example.plugins.PdfExporter");
    System.out.println("Loaded: " + pluginClass.getName());
} catch (ClassNotFoundException ex) {
    System.err.println("Optional plugin is unavailable: " + ex.getMessage());
}
```

If `com.example.plugins.PdfExporter` is not visible to the loader used by `Class.forName(String)`, the API throws `ClassNotFoundException`. Because this is a checked exception, the compiler requires callers to catch it or declare `throws`.

Note: `Class.forName(String)` initializes the class by default after loading succeeds. If your intent is only to inspect or fetch metadata without running static initializers yet, use the overload:

```java
Class<?> pluginClass = Class.forName(
    "com.example.plugins.PdfExporter",
    false,
    Thread.currentThread().getContextClassLoader()
);
```

The `false` parameter requests not initializing the class yet. If the class is not found, `ClassNotFoundException` can still occur; if the class is found while its initializer has not run yet, errors inside the static initializer will not occur at this step.

### 3.2. `ClassLoader.loadClass()`

A class loader can be invoked directly:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();

try {
    Class<?> type = loader.loadClass("com.example.plugins.PdfExporter");
    System.out.println(type);
} catch (ClassNotFoundException ex) {
    // Loader could not find the class by the requested name.
}
```

`ClassLoader.loadClass()` normally loads the class without initializing it. Initialization takes place later upon an appropriate active use, such as instantiating an object or calling a static method per JVM rules.

`Class.forName(name, false, loader)` and `loader.loadClass(name)` both allow specifying a loader and avoiding actively initializing the class at load time. They are not identical in internal call paths, yet both are useful when separating class lookup from running static initializers.

### 3.3. Which Class Loader Is Used?

An application can have multiple class loaders. `Class.forName(String)` uses the loader associated with the calling class per API rules; `Thread.currentThread().getContextClassLoader()` returns the current thread's context class loader. Frameworks, application servers, plugin systems, and service discovery libraries commonly use the context class loader to locate application-supplied classes or resources.

If a class exists in one loader while the API is using a different loader, `ClassNotFoundException` can still occur. Therefore, when investigating, record:

- Binary name of the class, e.g., `com.example.plugins.PdfExporter`.
- Class loader used to load the class.
- Parent loader and delegation rules of that loader.
- Module or layer containing the class if the application uses the Java Platform Module System.
- Whether the class actually exists in the artifact/runtime image the process is running.

## 4. `NoClassDefFoundError`: The JVM Needs a Class but Cannot Link

`NoClassDefFoundError` extends `LinkageError`. It typically occurs when bytecode was compiled with a class available, yet the runtime environment cannot supply the needed definition when the JVM requires that class.

For example, an application is compiled against a library:

```java
package com.example;

public class ReportService {
    public void export() {
        PdfExporter exporter = new PdfExporter();
        exporter.write("report.pdf");
    }
}
```

At compile time, `PdfExporter` is in the dependencies, so `javac` produces `ReportService.class`. At runtime, however, if the JAR containing `PdfExporter` is missing from the classpath or invisible to the appropriate loader, the JVM may throw `NoClassDefFoundError` when execution reaches code needing this class.

### 4.1. Errors Can Surface Late

The JVM does not necessarily load every referenced class when the process starts. Certain classes are only loaded or symbolic references only resolved when the corresponding code branch runs. As a result:

- The application can start up cleanly.
- Endpoints or tasks not using the missing class continue working normally.
- The error only surfaces when a user triggers the feature requiring that class.

Do not conclude "the classpath is right" merely because the process started up. Run smoke tests across code paths using optional or rarely invoked dependencies.

### 4.2. Dependent Classes Can Also Be Missing

The primary class may be present while one of its own dependencies is absent. For example:

```text
Application
   └── ReportService
          └── PdfExporter
                 └── PdfFontRegistry
```

If `PdfExporter.class` is inside the JAR while `PdfFontRegistry.class` is missing, the error may mention `PdfFontRegistry` instead of `PdfExporter`. Check the class named in the error message and `Caused by` lines; do not inspect only the class directly referenced by your source code.

Transitive dependencies can disappear when:

- Build tools exclude a dependency from runtime scope or mark it optional.
- A fat JAR/shaded JAR fails to package a needed dependency.
- A container image copies only a subset of libraries.
- A launch script uses a different classpath than the test classpath.
- Two library versions get mixed or classpath ordering makes a loader see an incompatible artifact.
- A plugin or module is deployed in a different layer/loader than where the class is needed.

## 5. Special Case: The Class Was Found, Yet Initialization Failed

This is a major reason `NoClassDefFoundError` appears even though the class file exists.

Example:

```java
public class Configuration {
    static final String ENDPOINT;

    static {
        String value = System.getenv("SERVICE_ENDPOINT");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("SERVICE_ENDPOINT is required");
        }
        ENDPOINT = value;
    }
}
```

When `Configuration` is initialized for the first time and the environment variable is invalid, the static initializer completes abnormally.

Under initialization rules:

1. The JVM begins initializing `Configuration` upon the first active use.
2. `<clinit>` runs and throws `IllegalStateException`.
3. If the initial failure is not an `Error`, the JVM typically wraps it in `ExceptionInInitializerError` on that first initialization attempt.
4. The JVM marks class initialization as failed.
5. Subsequent active uses of that class may throw `NoClassDefFoundError` with the message `Could not initialize class ...`.

If the initializer throws an object from the `Error` hierarchy, first-time handling differs from ordinary exceptions; not every initializer failure is wrapped in `ExceptionInInitializerError`. The crucial point is that once initialization fails, the class is not re-initialized cleanly within the same defining class loader.

### Distinguishing Two Message Forms

| Common Message | Investigation Direction |
|---|---|
| `NoClassDefFoundError: com/example/PdfExporter` | Check class file, JAR, classpath/module path, loader, and transitive dependencies. |
| `NoClassDefFoundError: Could not initialize class com.example.Configuration` | Find the first usage, the original `ExceptionInInitializerError` or `Error`, and the failure inside the static initializer. |

If you inspect only the stack trace from the second usage, you will see `NoClassDefFoundError` while missing the root cause from the first initialization. Search earlier logs in the same process.

## 6. Class Identity and Multiple Class Loaders

In the JVM, a class's identity is not determined solely by its binary name. It can be expressed as the pair:

\[
\text{Class identity} = (\text{binary name}, \text{defining class loader})
\]

Two classes with the same name defined by two different class loaders can be two distinct runtime types. This is common in plugin systems, application servers, hot deployment, and environments with multiple library versions.

For example, two loaders both define `com.example.api.Message`. An object from loader A cannot necessarily be cast to `com.example.api.Message` defined by loader B. The consequence can be `ClassCastException` even though both displayed class names look identical.

### 6.1. Parent Delegation and Exceptions

Many standard class loaders follow the parent delegation model: ask the parent first, and only search locally if the parent cannot find the class. This is a common pattern, not a mandatory rule for every custom class loader. Some plugin loaders or application servers use child-first or custom rules.

Therefore, having a class inside a JAR does not guarantee the active loader will select that class. Another version in a parent loader may be picked first, or the current loader may not be permitted to see that JAR.

### 6.2. Context Class Loader

Some frameworks execute library code in their own class loader yet need to locate classes provided by the application. They may use the thread context class loader (TCCL). If the TCCL is set incorrectly, left null in a code path that does not handle null, or fails to point to the loader containing the plugin, API-based class lookup can fail.

When diagnosing `ClassNotFoundException` in a framework, check both the calling class's loader and the TCCL of the thread executing the request. Those two loaders can differ.

## 7. Module Path and Accessibility

Since Java 9, applications can run on the module path using the Java Platform Module System (JPMS). Classpath and module path have different resolution, readability, and export rules.

Not every module-related error is `ClassNotFoundException` or `NoClassDefFoundError`:

- A missing module during module resolution can make the launcher report a module resolution error before the application runs.
- A class invisible to a loader can lead to `ClassNotFoundException` in class-loading APIs.
- A class that is found yet violates cross-module access permissions can result in `IllegalAccessError`, `IllegalAccessException`, or `InaccessibleObjectException`, depending on the access mechanism.

Distinguish **not finding a class definition** from **finding a class yet lacking permission to access a member or package**. `--add-reads`, `--add-exports`, and `--add-opens` address specific module access situations; they are not a general fix for a missing JAR.

## 8. Distinguishing from Other Loading and Linking Errors

When a class loader finds bytes yet the class file cannot be used, the JVM may throw a different error. Reading the exact error type shortens investigation.

| Error | Typical Meaning | What to Check |
|---|---|---|
| `ClassNotFoundException` | Class-loading API could not find a definition for the requested name and loader. | Class name, loader, classpath/module path, and artifacts. |
| `NoClassDefFoundError` | JVM needed a class but could not define/link it, or the class previously failed initialization. | Missing dependencies, linkage, loaders, and earlier initialization logs. |
| `ClassFormatError` | Class file data does not conform to a valid JVM-accepted format. | Corrupted JAR, bytecode generator, packaging step, or overwritten file. |
| `UnsupportedClassVersionError` | Class file was compiled with a newer class-file version than the runtime supports. | Compile-time JDK version versus actual runtime JDK version. |
| `VerifyError` | Bytecode did not pass the verifier. | Compiler, bytecode enhancer/instrumentation, agent, and class file validity. |
| `IllegalAccessError` | Link to an existing class/member is invalid under runtime access rules. | Modifiers, API changes, module readability/exports, and class loaders. |
| `IncompatibleClassChangeError` | Type structure or member changed incompatibly with compiled class file. | Dependency versions, class/interface changes, or static/instance changes. |
| `ExceptionInInitializerError` | Static initialization failed on first initialization for wrapped exceptions. | Static initializer, configuration, environment variables, and dependencies called from the initializer. |

For example: an existing JAR compiled with a newer JDK typically produces `UnsupportedClassVersionError` and should not be treated as a missing class. A class with malformed bytecode can produce `VerifyError`, rather than every loader failure producing `ClassNotFoundException`.

## 9. Diagnostic Workflow for `ClassNotFoundException`

When encountering `ClassNotFoundException`, start from the API and loader that threw the error.

1. **Record the full class name.** Distinguish a binary name like `com.example.Plugin` from a file name or package path. With `Class.forName`, dot-separated binary names are standard.
2. **Identify the loading API.** Is it `Class.forName`, `ClassLoader.loadClass`, framework reflection, service discovery, or a plugin registry?
3. **Identify the class loader.** Record the caller's class loader, the loader passed to the API, and the TCCL if the framework uses TCCL.
4. **Inspect the artifact.** Search for the class inside JARs with `jar tf library.jar` or an equivalent tool.
5. **Inspect runtime classpath/module path.** Verify the actual launch command, manifest `Class-Path`, container image, and module layers.
6. **Check transitive dependencies.** The requested class may depend on another class that is not visible.
7. **Check naming and loader delegation.** See if a custom loader renames, filters packages, or prioritizes parent/child differently.

Example JAR inspection:

```bash
jar tf plugins.jar
```

Look for the entry corresponding to `com.example.plugins.PdfExporter`:

```text
com/example/plugins/PdfExporter.class
```

If the entry exists in the JAR, proceed to verify whether that JAR is actually on the process's classpath/module layer and whether the requesting loader has visibility to it.

## 10. Diagnostic Workflow for `NoClassDefFoundError`

`NoClassDefFoundError` must be investigated across both the named class and that class's history inside the process.

1. **Read the full message and cause.** Distinguish a missing class name from the `Could not initialize class` message.
2. **Find the first failure.** If it is an initialization failure, look for the earlier `ExceptionInInitializerError` or root `Error`.
3. **Identify the bytecode needing the class.** Read the stack trace to see which method uses the class; if needed, run `javap -c -v` on the caller class to locate the symbolic reference.
4. **Check the class and transitive dependencies.** Confirm both the named class and the classes it depends on are present in runtime artifacts.
5. **Check class loaders and class identity.** Identify the caller's defining loader and the loader resolving the dependency; verify the loaded class version.
6. **Check differences between compile and runtime.** Compare JARs, dependency versions, shading/relocation, and classpath order.
7. **Reproduce with the exact runtime.** Run with the exact same JDK, classpath/module path, and launch configuration as the failing environment.

If the message is `Could not initialize class`, adding JARs or adjusting classpath may not resolve the problem. You must fix the root cause inside `<clinit>` and restart the process so the class loads and initializes in a clean state.

## 11. Useful Investigation Tools

### 11.1. Verify Runtime and Command Line

```bash
java -version
```

With HotSpot, you can query a running process:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
```

This helps avoid inspecting the classpath of a different JDK or service than the failing process.

### 11.2. Enable Class-Loading Logs

On HotSpot JDK 9 and later, unified logging records class loading events:

```bash
java -Xlog:class+load=info -jar service.jar
```

On older JDKs, a commonly used option is:

```bash
java -verbose:class -jar service.jar
```

Logs show which classes are loaded and their origins as reported by the runtime. Syntax and detail levels depend on the version; class-loading logs can be very large, so enable them purposefully.

### 11.3. Inspect JAR Contents and Dependencies

```bash
jar tf application.jar
jdeps --missing-deps --class-path "lib/*" application.jar
```

`jar tf` lists entries in a JAR. `jdeps --missing-deps` helps uncover unresolved dependencies when analyzing the given artifact and classpath. Static tools do not replace inspecting runtime class loaders, reflection, service loading, or dynamically named dependencies.

### 11.4. Inspect Class Files

```bash
javap -classpath "lib/*" -verbose com.example.ReportService
```

`javap` lets you inspect the constant pool, descriptors, and symbolic references in a class file. When suspecting runtime is using an old artifact, run it on the exact deployed JAR or extract the class from the production artifact to compare.

## 12. Reproducing Both Errors

### 12.1. Reproducing `ClassNotFoundException`

Suppose an application looks up a plugin by name:

```java
public class PluginLoaderDemo {
    public static void main(String[] args) {
        String name = "demo.plugins.PdfPlugin";

        try {
            Class<?> plugin = Class.forName(name, false,
                    Thread.currentThread().getContextClassLoader());
            System.out.println("Found: " + plugin.getName());
        } catch (ClassNotFoundException ex) {
            System.out.println("Plugin is not installed: " + name);
        }
    }
}
```

Compile `PluginLoaderDemo` without needing `PdfPlugin` present, then run in an environment without the plugin. Because the class name is only requested via the API, the loader cannot find the class and `ClassNotFoundException` is thrown for the program to handle as an uninstalled optional plugin.

This can be normal behavior if the plugin is genuinely optional. If the plugin is a required dependency, merely logging and continuing can hide deployment errors; fail fast with a clear configuration message instead.

### 12.2. Reproducing `NoClassDefFoundError`

Create two classes:

```java
package demo;

public class MissingService {
    public void run() {
        System.out.println("service is running");
    }
}
```

```java
package demo;

public class DirectReferenceDemo {
    public static void main(String[] args) {
        new MissingService().run();
    }
}
```

Compile both classes successfully. When constructing a test runtime classpath, include only `DirectReferenceDemo.class` and omit `MissingService.class`. When execution reaches the code needing `MissingService`, the JVM cannot supply the class referenced in bytecode and can throw `NoClassDefFoundError`.

In real environments, the equivalent scenario can be caused by a JAR missing from an image, wrong dependency scope, or a class loader lacking visibility to the artifact. An explicit `Class.forName()` call is not needed to encounter this error.

### 12.3. Reproducing an Initialization Failure Leading to `NoClassDefFoundError`

```java
public class BrokenConfiguration {
    static {
        if (System.getProperty("app.mode") == null) {
            throw new IllegalStateException("app.mode is required");
        }
    }

    static void start() {
        System.out.println("started");
    }
}
```

If the program actively uses `BrokenConfiguration.start()` without `-Dapp.mode` set, the first initialization fails. The first attempt typically shows `ExceptionInInitializerError` with a root cause of `IllegalStateException`. If the program continues and tries to use that class again, the JVM can throw `NoClassDefFoundError: Could not initialize class BrokenConfiguration`.

To observe the full sequence accurately, log the first usage as well; inspecting only the second error will miss the root cause.

## 13. Prevention in Builds and Deployments

Many class-loading errors only surface when artifacts are packaged or deployed. Incorporate dependency checks into the pipeline.

- Declare accurate scopes for dependencies needed at runtime; do not leave required libraries solely in compile/test scope.
- Inspect JAR or fat JAR contents after building, especially regarding shading, relocation, and resource/service descriptors.
- Use the same classpath/module path strategy between test and production.
- Run smoke tests for branches using plugins, reflection, JDBC drivers, logging providers, and dynamically loaded libraries.
- Log the JDK vendor/version and artifact versions at startup.
- Avoid static initializers performing I/O or depending on complex environment configuration where possible; use explicit initialization so failures can be reported and retried per application policy.
- When using custom class loaders, clearly define parent delegation, which packages are child-first, and class loader ownership.

For optional plugins, catch `ClassNotFoundException` at the plugin loading boundary and emit a clear message. For required dependencies, do not swallow the error and let the application continue in a degraded state.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Both errors only differ by name; both mean the class file is missing. | `ClassNotFoundException` typically comes from explicit class-loading APIs; `NoClassDefFoundError` is a linkage error when the JVM needs a class. |
| `NoClassDefFoundError` always means the JAR lacks that class. | It can also report that the class previously failed initialization. |
| `Class.forName()` only loads the class without running static initializers. | `Class.forName(String)` initializes the class by default; only the overload with `initialize=false` separates loading from initialization. |
| `ClassLoader.loadClass()` always initializes the class. | Normally it loads the class without initializing it; initialization happens upon an appropriate active use. |
| If the application starts up, all dependencies are present. | Class loading/resolution can occur lazily when a code branch executes. |
| If a class is inside a JAR, every loader sees it. | Visibility depends on the loader, delegation, classpath/module path, and layers. |
| Two classes with the same name are always the same runtime type. | Class identity also depends on the defining class loader. |
| Module access errors are always `ClassNotFoundException`. | They may be module resolution errors or access errors like `IllegalAccessError`/`InaccessibleObjectException`. |
| Just catch `NoClassDefFoundError` so the application keeps running. | It is a `LinkageError`; you must find and fix the runtime cause rather than recovering by catching it by default. |

## 15. Quick Decision Workflow

When encountering a class-related error, follow this sequence:

1. **If it is `ClassNotFoundException`:** find the loading API and the loader passed in; check binary name, TCCL, classpath/module path, and the JAR containing the class.
2. **If it is `NoClassDefFoundError` naming a class:** identify which class the JVM cannot define, check transitive dependencies, and inspect the caller's class loader.
3. **If it is `NoClassDefFoundError: Could not initialize class`:** locate the first initialization attempt, read the `ExceptionInInitializerError` or root `Error`, and fix the static initializer/configuration.
4. **If it is `ClassFormatError`, `VerifyError`, or `UnsupportedClassVersionError`:** check the class file, bytecode instrumentation, and compiler/runtime versions rather than just fixing the classpath.
5. **If it is an access/module error:** check module readability, exports/opens, and member access permissions.
6. **Reproduce with the exact runtime artifact:** use the same JDK, classpath/module path, class loaders, and deployment configuration.

## 16. Self-Check

**Scenario 1:** An optional plugin is loaded with `Class.forName("plugins.PdfPlugin")`, yet the plugin JAR is not installed. Which error is typically received?

**Hint:** `ClassNotFoundException`, because the program asked the loader to load the class by name and can handle the plugin being absent.

**Scenario 2:** An application compiled against `PaymentClient`, yet the JAR containing this class is missing from the runtime image. When code creating `PaymentClient` runs, which error is typically seen?

**Hint:** `NoClassDefFoundError`, because bytecode needs a class that the JVM cannot supply a definition for.

**Scenario 3:** `Configuration` has a static initializer throwing `IllegalStateException`. What errors can appear on the first use and on subsequent uses?

**Hint:** The first attempt typically throws `ExceptionInInitializerError` (if the cause is a non-`Error` exception); subsequent uses may throw `NoClassDefFoundError: Could not initialize class ...`.

**Scenario 4:** `Class.forName(name, false, loader)` succeeds. Can you conclude the static initializer has run?

**Hint:** No. The `false` argument requests not initializing the class at this step.

**Scenario 5:** A JAR contains the class, yet `ClassLoader.loadClass()` still throws `ClassNotFoundException`. What must be checked?

**Hint:** The actual loader, parent delegation/custom policy, classpath/module layer, and binary name; presence inside a JAR does not prove the active loader can see that JAR.

**Scenario 6:** The JVM reports `NoClassDefFoundError: Could not initialize class`. Should you simply add a JAR to the classpath?

**Hint:** Do not jump to concluding a missing JAR. Find the first initialization attempt and the root cause inside the static initializer.

## Conclusion

`ClassNotFoundException` typically indicates an unsuccessful explicit class-loading request via an API/class loader. `NoClassDefFoundError` indicates the JVM needed a class to link or execute but could not supply its definition, or that the class entered a failed-initialization state. To diagnose accurately, identify the API and loader, inspect artifacts and transitive dependencies, separate loading from initialization, and check earlier errors. This approach distinguishes optional plugin absences from mandatory deployment failures, while avoiding classpath guesswork when the real cause lies in a static initializer or module access.
