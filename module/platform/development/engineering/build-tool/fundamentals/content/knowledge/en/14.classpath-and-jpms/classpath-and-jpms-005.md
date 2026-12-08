# Library Is Present Yet Lacks the Expected Method or Field

A perplexing error in Java applications occurs when the build finds a library—even compiling the source code successfully—yet at runtime throws `NoSuchMethodError` or `NoSuchFieldError`. Another scenario is when the IDE recognizes a class, yet the compiler reports that the target method cannot be found. These errors usually stem from **a mismatch between the actual API version seen by the compiler and the class version loaded at runtime**, or from the classpath/module path not containing the artifact the application expects.

Knowing that a library is "present" only indicates that Gradle or the JVM found some artifact or class. It does not guarantee that the artifact contains the right API version, variant, class, or module required by your source code. To fix the root cause, trace the dependency graph, compare compile-time against runtime, and determine precisely which class the JVM loads.

## 1. Two distinct scenarios: compiler cannot find the API vs. JVM cannot link the API

First, distinguish when the error occurs.

### Error immediately at compile time

For example, source code calls:

```java
client.sendAsync(request);
```

but the compiler reports:

```text
cannot find symbol
  symbol:   method sendAsync(Request)
  location: variable client of type ApiClient
```

This means the compiler cannot find a matching method in the API it is using on the compile classpath. Possible causes include:

- The declared dependency version is too old.
- The source code uses an API from another module that has not been added as a dependency.
- A class with the same name was accidentally imported from the wrong package.
- The method exists in another version, but the current compile configuration resolves a version without that method.
- The method has a different signature, such as different parameter types or generic types after type erasure.
- The method is inaccessible due to access modifiers or JPMS module boundaries.

The compiler detected the issue before generating bytecode, so the application cannot be built successfully under that configuration.

### Error at runtime after successful compilation

A more subtle case is when source code compiles cleanly, yet at runtime the JVM reports:

```text
java.lang.NoSuchMethodError: 'java.lang.String com.example.ApiClient.send(java.lang.String)'
```

`NoSuchMethodError` is a `LinkageError`. The bytecode references a method with a specific name and descriptor, but the actual class loaded by the JVM does not provide the matching method.

Example:

1. The compiler compiles the application against `api-client` version 2.0, which contains `send(String)`.
2. During packaging or execution, runtime loads `api-client` version 1.5, which does not yet have this method.
3. The JVM attempts to link the call in the bytecode to the loaded class.
4. Failing to find a method with the required descriptor, it throws `NoSuchMethodError`.

Diagram:

```mermaid
flowchart TD
    A[Compile classpath: api-client 2.0] --> B[Compiler sees send(String)]
    B --> C[Bytecode references send(String)]
    D[Runtime classpath: api-client 1.5] --> E[JVM loads older ApiClient]
    C --> F[Method linkage]
    E --> F
    F --> G[NoSuchMethodError]
```

This is a classic symptom of **binary incompatibility** between compiled bytecode and the class loaded at runtime.

## 2. Common linkage errors

Java has several errors related to the JVM linking bytecode with classes, methods, or fields. Recognizing the exact error name helps narrow down the cause.

| Error | Typical meaning | Example cause |
|---|---|---|
| `NoSuchMethodError` | Class loaded, but lacks the method name and descriptor required by bytecode | Compiled against new API, runtime loads old JAR |
| `NoSuchFieldError` | Class loaded, but lacks the field referenced by bytecode | Field removed or renamed across versions |
| `AbstractMethodError` | Call requires an implementation, but the actual class does not supply a compatible one | Interface/abstract API changed while old implementation is still loaded |
| `IncompatibleClassChangeError` | Class/interface structure or member access is incompatible with bytecode | Type changed from class to interface or vice versa; static/instance changed |
| `IllegalAccessError` | Bytecode attempts to access a class/member disallowed at runtime | Visibility or module boundary no longer permits access |
| `NoClassDefFoundError` | JVM needs a class but cannot find/load its definition at runtime | Dependency present at compile time is missing at runtime; or prior class initialization failed |
| `ClassNotFoundException` | Explicit class-loading API cannot find the requested class name | `Class.forName()` or class loader cannot locate the class |

`NoSuchMethodError` and `NoSuchFieldError` specifically match the scenario where the library is present but its API does not match. The other errors can appear in the same family of dependency/classpath issues, though they require specific diagnostics.

### Distinguishing linkage errors from reflection errors

If using reflection:

```java
ApiClient.class.getMethod("sendAsync", Request.class);
```

The reflection API can throw `NoSuchMethodException` if no method matches the requested name and parameters. This is a checked exception from the reflection API, distinct from `NoSuchMethodError` when the JVM fails to link a call recorded in bytecode.

If the method exists but the module does not open the package for reflection, you may encounter `InaccessibleObjectException` or a corresponding reflective access error. In that case, the issue is access permissions, not a missing method.

## 3. Why can the compile classpath and runtime classpath differ?

Gradle resolves dependencies per configuration. A Java project typically has configurations such as:

- `compileClasspath`: dependencies needed to compile main source code.
- `runtimeClasspath`: dependencies needed to run the main application.
- `testCompileClasspath`: dependencies needed to compile test code.
- `testRuntimeClasspath`: dependencies needed to run tests.

Configurations have inheritance relationships, yet they are not necessarily identical. For example:

- `compileOnly` can appear on the compile classpath without being included on the runtime classpath.
- `runtimeOnly` appears on the runtime classpath without appearing on the compile classpath.
- A custom configuration may use different dependencies or constraints than the main configurations.
- A dependency may be substituted or resolved differently based on variants, attributes, or rules.
- An application may package runtime dependencies via a separate mechanism whose contents do not match the runtime classpath Gradle resolved.

Example:

```groovy
dependencies {
    compileOnly 'com.example:api-client:2.0.0'
    runtimeOnly 'com.example:api-client:1.5.0'
}
```

This configuration lets the compiler see version 2.0.0 of the API while placing only version 1.5.0 into runtime. If the application calls a method present only in 2.0.0, a linkage error can occur at runtime.

This is an inappropriate configuration if both dependencies represent the same API module that the application needs consistently. In real projects, determine which dependency provides the API and use a compatible version across both compile and runtime.

### Dependency scopes in the Java Plugin

| Configuration | Role | Where is it present? |
|---|---|---|
| `implementation` | Dependency needed internally for project compilation and runtime | Corresponding compile and runtime classpaths |
| `api` | Dependency exposed through a Java Library's public API | Project compile/runtime and exposed to consumers |
| `compileOnly` | Needed at compile time but not automatically placed on runtime | Compile classpath |
| `runtimeOnly` | Needed only at runtime | Runtime classpath |
| `testImplementation` | Dependency used by test code | Test compile and test runtime per configuration |
| `testRuntimeOnly` | Needed only when executing tests | Test runtime classpath |

For instance, `compileOnly` makes sense when an API is supplied by a container or runtime environment that guarantees its presence, such as certain servlet APIs. It is unsuitable if the application itself needs the library at runtime and nothing else supplies it.

## 4. Version conflicts and transitive dependencies

A direct dependency can pull in transitive dependencies. For example:

```text
application
├── reporting-client:1.0
│   └── api-client:1.5
└── api-client:2.0
```

Both branches request the same `api-client` module but with different versions. Gradle resolves conflicts according to its dependency resolution rules. Under default rules, Gradle generally selects the highest requested version unless constraints, rich versions, `force`, substitutions, or other rules alter the outcome.

However, "higher version" does not mean "compatible with every library." A library may expect an older API, depend on changed behavior, or be binary-incompatible with the chosen version. Successful resolution only indicates that Gradle found a valid graph under its metadata and resolution rules; it does not prove that all method/field calls in bytecode are compatible.

### Checking who requested which version

Use `dependencyInsight`:

```bash
./gradlew dependencyInsight \
    --dependency api-client \
    --configuration runtimeClasspath
```

To compare compile and runtime:

```bash
./gradlew dependencyInsight --dependency api-client --configuration compileClasspath
./gradlew dependencyInsight --dependency api-client --configuration runtimeClasspath
```

This command helps determine:

- Which direct or transitive dependencies requested the module.
- Which versions were requested.
- Which version was ultimately selected.
- Which constraints, conflict resolution, or rules affected the outcome.
- Which dependency paths brought the module into the graph.

You can inspect the full graph of a configuration:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

Do not look solely at the `build.gradle` of the failing module. The actual version may be dictated by a transitive dependency declared in another project or by a build-wide platform/constraint.

## 5. API compatibility and binary compatibility

A library can retain the same artifact name while changing its API between versions. Distinguish two concepts:

- **Source compatibility:** does old source code still compile against the new library version?
- **Binary compatibility:** does bytecode compiled against an earlier version continue to link and run with the new version?

These two concepts are related but not identical. A change may require source edits even though old bytecode still runs; conversely, a change may prevent old bytecode from linking even though some new source code still compiles.

Example library version 1:

```java
package com.example;

public class ApiClient {
    public String send(String request) {
        return request;
    }
}
```

Application compiled against that API:

```java
ApiClient client = new ApiClient();
String result = client.send("hello");
```

Later, library version 2 changes the signature:

```java
package com.example;

public class ApiClient {
    public String send(Object request) {
        return String.valueOf(request);
    }
}
```

The method `send(Object)` does not have the same descriptor as `send(String)`. Old bytecode still references `send(String)`. If runtime loads the version 2 class, the JVM does not automatically treat `send(Object)` as a substitute for the compiled call, and may throw `NoSuchMethodError`.

Some API changes that can break binary compatibility:

- Deleting a public or protected method or field.
- Renaming a method or field.
- Changing parameter types or return types in a way that alters the descriptor.
- Changing an instance method to static or vice versa.
- Changing a class to an interface or an interface to a class.
- Altering the type hierarchy in a way that invalidates old bytecode.
- Changing abstract/concrete methods so old implementations no longer satisfy the new contract.
- Moving a class to another package or module without maintaining compatibility.

Not every source-level change breaks binary compatibility. For example, adding a new overload usually does not break existing callers if the original method remains intact. However, changes to default methods, generic signatures, bridge methods, or hierarchies can have complex consequences; rely on JVM compatibility rules and actual testing.

### A special detail about fields

`NoSuchFieldError` can happen when bytecode references a field that the runtime class no longer provides. However, certain `static final` constants that are compile-time constant expressions are inlined directly into client bytecode by the compiler. When the library changes the constant's value or removes the field, older clients may continue using the inlined value without throwing `NoSuchFieldError`. Thus, not all field changes manifest identically.

## 6. Duplicate class names and loading the wrong JAR

Another cause is having multiple JARs containing a class with the same fully qualified class name. For example, two libraries or two versions of the same library both contain:

```text
com/example/ApiClient.class
```

A class loader only loads one class definition per class name within a given namespace/class loader. With the traditional classpath, search order and class loader delegation can cause the JVM to load a version from a different JAR than the developer expected.

Consequences can include:

- Runtime loads an old class even though a new JAR is also on the classpath.
- A shaded library or fat JAR embeds a previously packaged copy of the class.
- A server/application container provides a different class via a parent class loader.
- A plugin or module uses its own class loader, resulting in different class versions in different namespaces.
- Duplicate classes packaged across multiple dependencies cause order-dependent behavior.

Do not fix this by simply adding yet another JAR to the classpath without identifying which class is loaded. Having multiple copies of the same class name can make the problem worse.

### Determining which source the JVM loads a class from

On modern Java, enable class-loading logs:

```bash
java -Xlog:class+load=info -jar app.jar
```

The logs show which source a class was loaded from (depending on the class loader and launch setup). On older environments, you can use:

```bash
java -verbose:class -jar app.jar
```

When running in an application server or container, inspect the class loader configuration of that environment; running `java -jar` locally may not accurately reproduce production class loading.

## 7. Inspecting the actual API inside a JAR

Once you know which JAR the runtime class comes from, inspect its contents and class signatures.

List archive contents:

```bash
jar tf api-client-1.5.0.jar
```

Inspect public methods and fields using `javap`:

```bash
javap -classpath api-client-1.5.0.jar -public com.example.ApiClient
```

You can inspect the compiled client's bytecode:

```bash
javap -classpath build/classes/java/main -c -verbose com.example.App
```

Look for method invocations and descriptors in the output. If the bytecode references a signature absent from the runtime class, you have pinpointed the incompatibility.

A useful investigative sequence:

1. Obtain the JAR path from which the JVM actually loads the class.
2. Use `javap` to inspect the class API in that JAR.
3. Inspect the application's class file to identify the referenced descriptor.
4. Compare against the JAR on the compile classpath.
5. Determine which dependency or packaging step introduced the different version at runtime.

## 8. Dependency substitution, exclusions, and fixing versions

Once you identify the offending module, fix the dependency graph intentionally.

### Aligning on a unified version

If the application and transitive dependencies require the same library, declare a verified version and use constraints/platforms to manage it:

```groovy
dependencies {
    implementation('com.example:api-client:2.0.0')

    constraints {
        implementation('com.example:api-client:2.0.0') {
            because 'The application uses methods introduced in API client 2.0.'
        }
    }
}
```

If multiple modules need the same set of versions, use an appropriate Gradle platform or BOM. Dependency constraints do not add modules to the graph by themselves; a dependency declaration is still required if the project uses the library directly.

### Excluding transitive dependencies when necessary

If a dependency pulls in an unwanted module and a compatible alternative is already provided, you can exclude the transitive dependency on the right edge:

```groovy
dependencies {
    implementation('com.example:legacy-integration:1.4.0') {
        exclude group: 'com.example', module: 'api-client'
    }

    implementation('com.example:api-client:2.0.0')
}
```

Exclude only when you clearly understand which API `legacy-integration` requires and know it can run with the retained version. Excluding does not magically make an old library compatible with a new API; it only alters the graph. If the old library calls a removed method, errors can still occur.

### Replacing a module (dependency substitution)

In some cases, you need to replace one module with another, such as migrating from an old artifact to a new one with a compatible API:

```groovy
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute module('com.example:old-client') using module('com.example:new-client:2.0.0')
    }
}
```

Substitution is a broad rule if applied across many configurations. Use it only when the two modules are genuinely interchangeable in API and runtime behavior. Successfully substituting coordinates does not guarantee binary compatibility.

### Do not use `force` as a default fix

You can force a version with `resolutionStrategy.force`, but it is generally a heavy-handed measure that does not express long-term policy well. First inspect `dependencyInsight`, identify the version source, and use appropriate constraints or platforms. If `force` is still needed, limit its scope and document the reason.

## 9. Inspecting the final artifact, not just the dependency graph

Even if `runtimeClasspath` resolves the right version, the deployed package can still contain a different JAR. This can happen when:

- A custom packaging task copies dependencies from a stale directory.
- A fat JAR/shaded JAR is built from a different set of inputs.
- A Docker image uses an older artifact left in the build context.
- A pipeline downloads an artifact from an earlier build or uses mutable container tags.
- An application server supplies a library via a parent class loader.
- A deploy script points to a directory or version different from the newly built output.

Therefore, after inspecting the Gradle graph, verify the package contents and execution environment.

For a plain JAR:

```bash
jar tf build/libs/application.jar
```

If dependencies are packaged as nested JARs (such as executable JARs from certain frameworks), inspect the archive layout and internal library directories. For container images, inspect the image digest, tag, filesystem, and launch command. Do not rely solely on mutable tags like `latest` to confirm a version.

Ensure the pipeline builds one artifact, validates that artifact, and deploys that exact artifact across environments. This prevents staging and production from running two different packages under the same version label.

## 10. Classpath and JPMS module path

Starting in Java 9, the Java Platform Module System (JPMS) adds the module path alongside the traditional classpath.

### Classpath

On the classpath, JARs and directories are supplied to the class loader via the classpath mechanism. Classes not belonging to a named module normally reside in the unnamed module. The classpath remains widely used for non-modularized applications and libraries.

### Module path

On the module path, the JVM searches for named modules. A module can declare:

- `requires`: modules it needs to read.
- `exports`: packages exposed to other modules.
- `opens`: packages permitting deep reflective access under JPMS rules.
- `uses` and `provides`: service consumer/provider declarations.

Example:

```java
module com.example.application {
    requires com.example.api;
    exports com.example.application;
}
```

If module `com.example.api` does not export the package containing the needed class, code in the application module cannot access it even though the JAR is on the module path. If `requires` is missing, the current module has no readability edge to the other module.

This is a **readability/accessibility** issue, which differs from a method not existing in the class.

### Module descriptor example

```java
module com.example.api {
    exports com.example.api.client;
}
```

Consuming module:

```java
module com.example.application {
    requires com.example.api;
}
```

If the package is exported and the module is required, code can access public types/members according to Java rules. However, if `send(String)` does not exist in the JAR version being used, JPMS cannot synthesize that method. `requires` and `exports` cannot fix a `NoSuchMethodError` caused by a version mismatch.

### Automatic modules

A JAR without `module-info.class` placed on the module path can become an automatic module. Its module name may come from the manifest `Automatic-Module-Name` or be derived from the JAR filename. For libraries used in modular systems, a stable module name in the manifest is preferable to one inferred from a filename.

Automatic modules have different rules from named modules: they read other modules and export their own packages under automatic module rules. Even so, module names and split packages still require careful management.

## 11. Do not confuse API errors with JPMS errors

A library present on the module path yet inaccessible causes different errors than a missing method.

| Symptom | Cause category | Inspection direction |
|---|---|---|
| `NoSuchMethodError` | Class loaded, but method descriptor does not exist | Compare compile/runtime JARs, check versions and class loading |
| `NoSuchFieldError` | Field referenced by bytecode does not exist in runtime class | Compare APIs/fields across JARs |
| `package ... is not visible` at compile time | Module does not export package or module is not read | Inspect `requires` and `exports` |
| `module ... does not read ...` or module resolution failure | Missing module relationship or module cannot be resolved | Inspect `module-info.java` and module path |
| `IllegalAccessError` | Runtime access denied by access control or module boundary | Inspect public access, exports, and module graph |
| `InaccessibleObjectException` | Deep reflection blocked because module did not open package | Inspect `opens` or intentional package-opening options |
| `ClassNotFoundException` | Class-loading API cannot find the class | Inspect classloader and runtime artifact |
| `NoClassDefFoundError` | JVM cannot define/load the needed class | Inspect runtime dependencies, class initialization, and classloader |

If the error states a package is not exported, adding a newer dependency version will not solve it. If the error is `NoSuchMethodError`, adding `--add-exports` will not create the missing method. Read the first exception and the root cause in the stack trace carefully.

### `exports` and `opens`

`exports` allows other modules to access public types in the package under JPMS rules. `opens` allows deep reflection into the package in situations permitted by the module. Example:

```java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.serializer;
}
```

Open only the necessary packages. Do not open entire modules with broad JVM flags without reason, as doing so weakens module boundaries.

## 12. Configuring the module path with Gradle

With the Gradle Java Plugin, you can enable module path inference so Gradle recognizes modules and places appropriate dependencies on the module path:

```kotlin
java {
    modularity.inferModulePath.set(true)
}
```

A modular project needs `module-info.java` in its source set and matching module dependencies. Example layout:

```text
src/main/java/
├── module-info.java
└── com/example/application/Main.java
```

A simple `module-info.java`:

```java
module com.example.application {
    requires java.net.http;
    requires com.example.api;
    exports com.example.application;
}
```

Enabling module path inference does not replace declaring `requires`, `exports`, or verifying module names. Gradle can place dependencies onto the module path, but module descriptors still govern readability and package visibility.

If a project combines modular JARs and legacy non-modular libraries, determine which libraries are named modules, automatic modules, or placed on the classpath. Consistent configuration across compile, test, and runtime helps prevent errors that appear in only one stage.

## 13. Diagnostic workflow from exception to dependency

When encountering "library is present yet lacks method/field," follow this sequence:

1. **Identify the stage:** did the compiler report `cannot find symbol`, or did the JVM throw `NoSuchMethodError`/`NoSuchFieldError` at runtime?
2. **Record class and signature:** read the full exception, including class, method/field, and descriptor if present.
3. **Identify the runtime class:** use class-loading logs or inspect the classloader to see which JAR loaded the class.
4. **Inspect the API inside the JAR:** use `javap -public` to see which methods/fields are actually present.
5. **Compare configurations:** run `dependencyInsight` for `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, and `testRuntimeClasspath` as needed.
6. **Trace transitive dependencies:** find which path pulls an older version or different artifact into the graph.
7. **Inspect the final package:** check whether the deployed JAR/fat JAR/container contains the right artifact.
8. **Check JPMS:** if the error involves visibility or readability, inspect `module-info.java`, the module path, and exports/opens.
9. **Fix the root source:** unify versions, adjust constraints/platforms, remove inappropriate dependencies, or update dependent libraries.
10. **Rebuild and re-run in the same environment:** verify the new artifact is actually used.

Commonly useful commands:

```bash
./gradlew dependencyInsight --dependency api-client --configuration compileClasspath
./gradlew dependencyInsight --dependency api-client --configuration runtimeClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew clean test
./gradlew build
```

When you need to know where a class is loaded from:

```bash
java -Xlog:class+load=info -jar build/libs/application.jar
```

When you need to inspect an API inside a JAR:

```bash
javap -classpath path/to/api-client.jar -public com.example.ApiClient
```

`clean` can help if you suspect stale outputs are being reused, but deleting build outputs does not fix a broken dependency graph. Address the root cause first and use clean as a rebuild step when needed.

## 14. Preventing errors with clear dependency management

You can reduce the risk of API mismatches with the following practices:

- Use explicit versions for direct dependencies.
- Use BOMs or Gradle platforms when an ecosystem requires version alignment.
- Use dependency constraints to enforce acceptable versions for critical modules.
- Enable dependency locking when reproducible builds and version change reviews are needed.
- Avoid dynamic versions in release builds without a clear control policy.
- Restrict `compileOnly` for libraries genuinely needed at runtime.
- Never intentionally let compile classpath and runtime classpath use incompatible API versions.
- Use `dependencyInsight` during conflicts instead of guessing from direct declarations.
- Inspect the final artifact and image digest before deploying.
- Test library compatibility at runtime rather than relying solely on successful compilation.
- With JPMS, maintain clear `module-info.java` files and module names.
- Avoid packaging multiple versions or multiple copies of classes with the same name in one application.

For internal libraries, maintain a semantic versioning policy and check binary compatibility before releasing. A binary-breaking change should be treated as a major change or accompanied by a clear migration plan.

## 15. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Successful Gradle resolution means APIs are definitely compatible | Resolution only builds a graph valid per metadata and rules; JVM linkage can still fail. |
| Having a dependency in `build.gradle` means the JVM loads that exact JAR | Runtime classpath, fat JARs, containers, and environment classloaders can differ. |
| `NoSuchMethodError` means the dependency is completely missing | The class was usually loaded, but lacks the method descriptor required by bytecode. |
| Adding the new JAR to the classpath always fixes the error | The JVM may still load the other class; find the actual class source and avoid duplicate classes. |
| `compileOnly` is equivalent to `implementation` | `compileOnly` does not place the dependency on the runtime classpath automatically. |
| Excluding a dependency always makes an old library compatible | Excluding only changes the graph; the library may still call an API that no longer exists. |
| `requires` in JPMS adds methods or changes versions | `requires` only establishes readability between modules; it does not alter class APIs. |
| `exports` and `opens` are the same | `exports` allows normal type access; `opens` allows deep reflection under module rules. |
| Bumping a version is always safe | Newer versions can alter APIs or behavior; compatibility must be verified. |

## 16. Comprehensive example: compilation succeeds yet runtime fails

Suppose a project has the following dependencies:

```groovy
dependencies {
    compileOnly 'com.example:api-client:2.0.0'
    runtimeOnly 'com.example:api-client:1.5.0'
}
```

The application calls a new API:

```java
package com.example.app;

import com.example.client.ApiClient;

public class Main {
    public static void main(String[] args) {
        ApiClient client = new ApiClient();
        System.out.println(client.sendAsync("hello"));
    }
}
```

If `sendAsync(String)` exists only in version 2.0.0, the compiler sees the method and generates bytecode. At runtime, only version 1.5.0 is present; the JVM loads the older `ApiClient` and fails to find the method. The result is `NoSuchMethodError`.

An appropriate fix might be:

```groovy
dependencies {
    implementation 'com.example:api-client:2.0.0'
}
```

Then check:

```bash
./gradlew dependencyInsight --dependency api-client --configuration compileClasspath
./gradlew dependencyInsight --dependency api-client --configuration runtimeClasspath
```

Both configurations should reflect a consistent API version. Next, rebuild the artifact, verify the JAR or container contains the right dependency, and re-run the application in the target environment.

If a transitive dependency keeps pulling in another version, inspect `dependencyInsight`, platforms/constraints, and the compatibility of the library pulling that dependency. Do not simply force a version while ignoring whether the consuming library is genuinely compatible.

## 17. Principles to remember

When the compiler cannot find a method or field, inspect the compile classpath and the API the compiler sees. When the application compiles yet the JVM throws `NoSuchMethodError` or `NoSuchFieldError`, suspect binary incompatibility or a runtime class differing from the one used during compilation. Compare compile/runtime configurations, trace transitive dependencies with `dependencyInsight`, inspect actual JARs with `javap`, and identify the loaded class using class-loading logs.

Classpath and JPMS module path also differ regarding module readability, package exports, and reflection opens. A missing-method error is an API/linkage issue; a non-visible package or unreadable module error is a module access issue. Distinguishing these two categories accurately helps choose the right fix: aligning artifacts/versions when APIs diverge, or updating module descriptors and module path configuration when JPMS boundaries deny access.
