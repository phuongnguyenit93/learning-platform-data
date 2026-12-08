# Duplicate Class Names and the Impact of Classpath Order

A Java application is usually assembled from multiple class directories and many JARs. Each library can contain hundreds or thousands of classes. When the JVM needs to load a class, it must find the appropriate class definition from the sources provided to the class loader.

Problems arise when two sources both contain a class with the same fully qualified name—for example, both `library-a.jar` and `library-b.jar` contain `com.example.util.StringHelper`. In this case, classpath order and class loader policies can determine which definition gets used. The outcome may be that the application runs with an unexpected version, throws `NoSuchMethodError`, `NoSuchFieldError`, or `ClassCastException`, or fails only in a specific environment.

To understand this phenomenon, you must distinguish **class name**, **class identity in the JVM**, **classpath search order**, and **class loader delegation**. Classpath order is an important factor, though not the only factor deciding which class gets loaded.

## 1. What is the classpath?

The classpath is a list of locations used by the Java compiler, launcher, or class loader to locate classes and resources. Entries can be:

- Directories containing a package structure and `.class` files.
- JAR files containing class files and resources.
- Other JARs/directories added via launch configuration or build tools.

Example structure:

```text
application/
├── build/classes/java/main/
│   └── com/example/Application.class
└── lib/
    ├── commons.jar
    └── reporting.jar
```

When running the application, you can specify the classpath:

```bash
# Linux/macOS: classpath entries separated by :
java -cp "build/classes/java/main:lib/commons.jar:lib/reporting.jar" \
  com.example.Application
```

```powershell
# Windows: classpath entries separated by ;
java -cp "build\classes\java\main;lib\commons.jar;lib\reporting.jar" `
  com.example.Application
```

The classpath can be set via `-cp` or `-classpath`, the `CLASSPATH` environment variable, a JAR's manifest in certain launch modes, or a build tool. If `-cp` is specified on the command line, that value is used for that launch and overrides the environment classpath according to launcher rules.

In Gradle/Maven projects, users do not usually assemble the classpath manually. The build tool resolves dependencies and constructs the corresponding compile/runtime classpaths.

## 2. Fully qualified class names and class file paths

A Java class has a fully qualified class name consisting of its package and class name. For example:

```java
package com.example.util;

public class StringHelper {
}
```

The fully qualified name of the class is:

```text
com.example.util.StringHelper
```

When a class loader searches for this class in a classpath directory, it looks for the corresponding path:

```text
com/example/util/StringHelper.class
```

Inside a JAR, the entry has the same path:

```text
com/example/util/StringHelper.class
```

Therefore, if two JARs both contain this entry, they are supplying two binary definitions with the exact same fully qualified class name. The JVM does not treat them as two different classes merely because they reside in two different JAR files.

Example:

```text
lib-a.jar
└── com/example/util/StringHelper.class

lib-b.jar
└── com/example/util/StringHelper.class
```

If both JARs are on the same classpath and searched by the same class loader, one definition is typically found first and used for that class name. The remaining JAR does not automatically create a second class with the same name in the same class loader.

## 3. How does classpath entry order affect resolution?

When a class loader searches for a class across classpath entries, the search order of entries can decide which definition source gets chosen. With a standard application class loader, the classpath supplied to the launcher is searched in entry order after considering delegation to parent loaders.

Suppose:

```text
classpath = build/classes/java/main:lib-a.jar:lib-b.jar
```

Where:

- `lib-a.jar` contains `com.example.util.StringHelper` version 1.
- `lib-b.jar` contains the same class, but version 2.

When the application class loader searches for `com.example.util.StringHelper`, if the parent loader does not define that class, it searches the classpath in order. If the class is found in `lib-a.jar` first, the definition from `lib-a.jar` is typically loaded. Swapping the order of the two JARs can cause the definition from `lib-b.jar` to be chosen.

```text
Classpath A:
build/classes -> lib-a.jar -> lib-b.jar
                         |
                         +--> StringHelper version 1 is found first

Classpath B:
build/classes -> lib-b.jar -> lib-a.jar
                         |
                         +--> StringHelper version 2 is found first
```

This can cause the exact same source code to behave differently solely because the JAR order on the classpath changed.

### 3.1. Classpath order is not always the whole rule

Before searching the application classpath, a class loader may query its parent loader under the delegation model. Thus, a class can be loaded from the JDK or a parent loader before the application classpath is even consulted.

In addition:

- Custom class loaders may use a child-first policy or custom search rules.
- Some frameworks and module containers manage class loaders per application, plugin, or module.
- Once a class has been loaded by a class loader, changing classpath order afterward does not cause the JVM to automatically replace the loaded class.
- Classpath wildcards such as `lib/*` do not guarantee a fixed expansion order for JARs.

Therefore, to conclude where a class comes from, inspect the class loader and the actual source of the class rather than merely reading the `-cp` string.

## 4. Are two classes with the same name actually the same class?

In the JVM, the identity of a class is determined by its **binary name and defining class loader**. This can be expressed as:

```text
Class identity = (binary name, defining class loader)
```

For example:

```text
com.example.Plugin defined by Loader A
com.example.Plugin defined by Loader B
```

These two classes share the same binary name but have different defining class loaders, so the JVM treats them as two distinct types.

Conversely, if two JARs both contain `com.example.Plugin` and both are searched through the same class loader, the class loader typically defines the class only once for that binary name. The first source found usually determines which bytecode is used.

This explains two categories of situations:

1. **Duplicate class in the same class loader:** one definition shadows the other according to search order.
2. **Same class name in different class loaders:** both can be loaded, but their objects and types are not directly compatible simply because their names match.

## 5. Class loader delegation

The JVM uses class loaders to load class definitions. The common model is parent delegation: when a loader needs a class, it asks its parent loader to try loading it first; if the parent cannot find it, the current loader searches its own sources.

General diagram:

```text
Application Class Loader
          |
          | requests class
          v
Platform Class Loader
          |
          | requests class
          v
Bootstrap Class Loader
          |
          v
Core platform classes loaded
```

In practice, the call begins at the application loader and delegation walks up the parent chain; if the parents cannot find it, lookup returns to the child loader to search itself. The diagram above illustrates the parent relationship, not top-down execution order.

Common loaders in a modern JVM:

- **Bootstrap class loader:** loads core Java platform classes. It is implemented at the runtime level and may be represented as `null` when calling `Class.getClassLoader()` on classes defined by the bootstrap loader.
- **Platform class loader:** loads JDK platform modules and classes.
- **Application class loader:** loads application classes from the standard classpath.
- **Custom class loader:** created by applications or frameworks to load classes from custom sources such as plugins, networks, encrypted archives, or module directories.

Parent delegation gives priority to platform classes and prevents an application from accidentally replacing core classes with a definition of the same name.

### 5.1. Parent-first and child-first

**Parent-first** is the policy of asking the parent to attempt loading a class first. This is the common model for standard class loaders.

**Child-first** is the policy where the child loader searches its own sources first and asks the parent only if not found. Some plugin frameworks or application servers use child-first for certain packages to isolate library versions.

Child-first allows two applications to use different versions of a library within the same process, but it increases complexity. If the child class loader defines a type expected by a parent API, type compatibility errors can occur.

Frameworks typically enforce exceptions for platform packages such as `java.*`, or APIs that must be shared between the container and applications. Do not write a custom child-first loader without fully understanding API boundaries and class loader lifecycles.

### 5.2. Class loaders and class visibility scope

A class loader can find classes within its own sources and delegation chain. A child loader can normally see classes defined by its parent, but a parent does not automatically see classes defined only by a child loader.

Example:

```text
Parent loader
  └── framework-api.jar

Plugin loader A
  ├── plugin-a.jar
  └── plugin-a-library.jar

Plugin loader B
  ├── plugin-b.jar
  └── plugin-b-library.jar
```

Two plugins can use two versions of a library if loaders are designed to isolate them. However, types exchanged across plugin boundaries should come from a shared API defined by the parent loader. If plugin A and plugin B pass around an object whose type was defined independently by each loader, the JVM may reject casting even though the class names look identical.

## 6. Loaded classes do not change when the classpath changes

Within the same class loader, a binary name is defined once. Once a class is loaded, replacing a JAR on disk or altering the classpath string does not make the loader automatically reload another definition for the same class name.

For example, suppose the application loaded `com.example.Service` from `service-v1.jar`. Afterward, another process replaces the JAR file on disk with a new version. The class existing in the JVM remains the previously loaded definition. To use the new definition, you normally must restart the JVM or use an explicitly designed new-classloader or hot-reload mechanism.

This is why updating a JAR file in a running application's directory does not mean the new code is in effect.

## 7. Consequences of loading the wrong class version

Two JARs can contain the same class name with different APIs.

Suppose version 1:

```java
package com.example.api;

public class Formatter {
    public String format(String value) {
        return value;
    }
}
```

Version 2 adds a method:

```java
package com.example.api;

public class Formatter {
    public String format(String value) {
        return value.trim();
    }

    public String format(String value, boolean uppercase) {
        return uppercase ? value.toUpperCase() : value;
    }
}
```

The application is compiled against version 2 and calls:

```java
formatter.format("hello", true);
```

At runtime, however, the classpath places the version 1 JAR first. The compiler emitted bytecode containing a call to the two-parameter method, whereas the loaded class lacks that method. When the call is linked or executed, the JVM may throw:

```text
java.lang.NoSuchMethodError
```

Common related errors:

| Error | Possible cause related to class version |
|---|---|
| `NoSuchMethodError` | Bytecode calls a method missing from the loaded class |
| `NoSuchFieldError` | Bytecode accesses a field missing from the loaded class |
| `AbstractMethodError` | Loaded implementation fails to provide a compatible implementation for the invoked method |
| `IncompatibleClassChangeError` | Incompatible structural change between the compiled class and loaded class |
| `ClassCastException` | Object does not belong to target type; may occur when the same class name is defined by different loaders |
| `LinkageError` | Family of errors for incompatible class/method/field linkage |

Not every instance of these errors is caused by classpath order. However, when an error appears after swapping JARs or differs between local and CI, inspect the actual class version loaded.

## 8. Duplicate resources are also affected by classpath order

The classpath contains not only class files but also resources such as:

- `application.properties`.
- `META-INF/services/...`.
- Logging configuration files.
- Templates, schemas, and data packaged in JARs.

Two JARs can contain a resource at the same path, for example:

```text
config/default.properties
```

When calling `ClassLoader.getResource(...)`, the class loader typically returns the first matching resource according to its delegation and search rules. Thus, classpath order can cause an application to read the wrong configuration file or template.

If you want to list multiple resources with the same name, use `getResources(...)`:

```java
import java.net.URL;
import java.util.Enumeration;

ClassLoader loader = Thread.currentThread().getContextClassLoader();
Enumeration<URL> resources = loader.getResources("config/default.properties");

while (resources.hasMoreElements()) {
    System.out.println(resources.nextElement());
}
```

This code lets you inspect the discovered resource URLs. Enumeration order depends on the class loader and resource sources; do not rely on that order if the application needs to merge configurations using custom rules.

### 8.1. `ServiceLoader` and multiple service descriptor files

Java SPI typically uses files under `META-INF/services/` to register implementations. Multiple JARs can each supply a descriptor for an interface. `ServiceLoader` is designed to discover providers across descriptors visible through the class loader, so this case may need to read multiple resources rather than only taking the first file.

Example:

```java
ServiceLoader<PaymentProvider> providers =
    ServiceLoader.load(PaymentProvider.class);

for (PaymentProvider provider : providers) {
    System.out.println(provider.name());
}
```

When packaging JARs into a fat JAR, ensure resource merging does not overwrite `META-INF/services` files from other libraries. Several plugins provide strategies to merge service descriptors.

## 9. Wildcard classpaths and non-deterministic order

The Java launcher supports a wildcard for JARs in a directory:

```bash
java -cp "lib/*:build/classes/java/main" com.example.Application
```

On Windows, use `;` as the separator:

```powershell
java -cp "lib\*;build\classes\java\main" com.example.Application
```

The `lib/*` wildcard lets the launcher place matching JARs in the directory onto the classpath. However, the expansion order of those JARs is not guaranteed to follow a fixed order.

Therefore, if two JARs in `lib/` contain the same class, do not rely on a wildcard to decide which JAR wins. Resolve the conflict or construct a classpath with an explicit order.

## 10. Manifest `Class-Path` in JARs

A JAR's manifest can declare a `Class-Path` attribute to reference additional related JARs or directories. Example:

```text
Manifest-Version: 1.0
Main-Class: com.example.Application
Class-Path: lib/commons.jar lib/reporting.jar
```

When the launcher uses a JAR in a mode that supports the manifest class path, the declared URLs can be added to the search scope. Relative paths are interpreted relative to the location of the JAR containing the manifest.

Manifest class paths have their own URL and space-separation rules; do not use `:` or `;` as in command-line classpath strings. When investigating an application run via `java -jar`, check both `Main-Class` and `Class-Path` in the manifest.

You can inspect the manifest with:

```bash
jar --list --file application.jar
jar --describe-module --file application.jar
```

The second command pertains to module metadata and may not be needed for every JAR. To read the manifest, extract it or use an appropriate JDK tool to inspect `META-INF/MANIFEST.MF` inside the archive.

## 11. Compile classpath and runtime classpath

A project can compile cleanly yet run with a different classpath. In that situation, the compiler saw one version of an API while the JVM loaded another version.

Example:

```text
Compile classpath:
  api-v2.jar
  support.jar

Runtime classpath:
  api-v1.jar
  support.jar
```

If source code calls a method present only in `api-v2.jar`, compilation succeeds. Yet runtime loads `api-v1.jar`, resulting in `NoSuchMethodError` when that method is called.

In Gradle, compile and runtime classpaths are represented by separate configurations such as `compileClasspath` and `runtimeClasspath`. You can inspect them with:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

To see why a version was selected:

```bash
./gradlew dependencyInsight \
  --dependency api-library \
  --configuration runtimeClasspath
```

In Maven, use the dependency tree and appropriate plugin goals to inspect the dependency graph. Check both scopes and how plugins package runtime dependencies.

## 12. Classpaths in Gradle and Maven

In build-tool projects, classpaths are normally generated automatically from source sets and dependency configurations.

### 12.1. Gradle

With the Java plugin, common configurations are:

| Configuration | Role |
|---|---|
| `compileClasspath` | Classpath used to compile the main source set |
| `runtimeClasspath` | Classpath used when running the application/tests depending on source set |
| `testCompileClasspath` | Test compile classpath |
| `testRuntimeClasspath` | Test runtime classpath |

Dependencies declared in `implementation`, `api`, `compileOnly`, or `runtimeOnly` participate in classpaths according to plugin and variant rules. If two dependencies supply the same binary name, inspect the dependency graph and actual artifact contents.

Gradle resolves version conflicts within the same module coordinates, but it does not automatically know that two artifacts with different coordinates contain the same class. For example, `com.vendor:legacy-utils` and `org.other:compat-utils` might both package `com.example.util.StringHelper`. Both modules can remain in the graph because their coordinates differ, leading to duplicate classes.

### 12.2. Maven

Maven dependency mediation resolves version conflicts by dependency coordinates, such as two dependency paths requesting different versions of the same `groupId:artifactId`. However, if two artifacts with different coordinates both contain the same binary class name, Maven does not necessarily detect or remove that duplicate class.

Therefore, `mvn dependency:tree` is a starting point to understand the graph, but it is not enough to catch every duplicate class. You may need to inspect JAR contents or use a duplicate-class checking plugin.

## 13. Observing where a class is loaded from

When you suspect the JVM is loading the wrong JAR, inspect the origin of the class at runtime.

### 13.1. Printing the definition origin from Java code

```java
public final class ClassOrigin {
    public static void print(Class<?> type) {
        System.out.println("Class: " + type.getName());
        System.out.println("Loader: " + type.getClassLoader());

        var protectionDomain = type.getProtectionDomain();
        var codeSource = protectionDomain == null
            ? null
            : protectionDomain.getCodeSource();

        System.out.println(
            "Location: " +
            (codeSource == null ? "unknown/bootstrap" : codeSource.getLocation())
        );
    }
}
```

`Class.getClassLoader()` shows the defining loader; for classes defined by the bootstrap loader, the value may be `null`. `ProtectionDomain.getCodeSource()` may have no value or may not provide a location in some environments, so the code should handle `null`.

You can call:

```java
ClassOrigin.print(com.example.util.StringHelper.class);
```

The output identifies which directory or JAR the class came from when the runtime provides a `CodeSource`.

### 13.2. Enabling class-loading logs

On Java 9 and later:

```bash
java -Xlog:class+load=info -cp "app.jar:lib/*" com.example.Application
```

Logs can show each loaded class and its source. The classpath syntax in this example uses `:` for Linux/macOS; on Windows use `;`.

On Java 8:

```bash
java -verbose:class -cp "app.jar;lib/*" com.example.Application
```

Logging options can produce large output. When investigating, filter logs by package or class name using an appropriate shell tool.

### 13.3. Inspecting JAR contents

List the contents of a JAR:

```bash
jar tf lib-a.jar
```

Search for a specific class:

```bash
jar tf lib-a.jar | grep 'com/example/util/StringHelper.class'
```

On PowerShell:

```powershell
jar tf .\lib-a.jar | Select-String 'com/example/util/StringHelper.class'
```

Repeat for suspected JARs. If the same entry appears in multiple artifacts, determine why both dependencies are present.

### 13.4. Inspecting with `javap`

You can inspect a class's method signatures on a specific classpath:

```bash
javap -classpath lib-a.jar -p com.example.util.StringHelper
javap -classpath lib-b.jar -p com.example.util.StringHelper
```

Compare outputs to spot API differences. `javap` only inspects the definition found on the classpath passed to the command; it does not by itself prove the runtime application loaded that exact definition.

## 14. Duplicate classes and how to resolve them

When two different artifacts contain the same binary name, resolve the issue at the dependency source instead of relying on classpath order.

Common solutions:

1. **Remove redundant dependencies:** if an older JAR is pulled in via another module and is no longer needed, exclude it from the graph.
2. **Align on one unified version:** if two dependency paths request different versions of the same module, use constraints, dependency management, or appropriate resolution rules.
3. **Replace overlapping libraries:** choose one official artifact instead of two forks containing the same packages/classes.
4. **Relocate/shade packages:** if you genuinely need to package two libraries sharing class names, rename one library's package using shading/relocation so binary names no longer collide.
5. **Separate class loaders:** in plugin/container architectures, isolate dependencies by loader if multiple versions are genuinely needed in the same process.
6. **Fix publication:** if a library accidentally publishes classes already present in another dependency, fix the output artifact or dependency metadata.

### 14.1. Excluding transitive dependencies

In Gradle, you can exclude a module pulled in through a dependency:

```groovy
dependencies {
    implementation('com.example:reporting-library:2.0.0') {
        exclude group: 'org.legacy', module: 'legacy-utils'
    }
}
```

In Maven:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>reporting-library</artifactId>
  <version>2.0.0</version>
  <exclusions>
    <exclusion>
      <groupId>org.legacy</groupId>
      <artifactId>legacy-utils</artifactId>
    </exclusion>
  </exclusions>
</dependency>
```

Excluding is only appropriate when the excluded dependency is no longer needed or has been replaced by a compatible one. If the library requires that class at runtime, removing it can cause `ClassNotFoundException` or `NoClassDefFoundError`.

### 14.2. Dependency version conflict vs. duplicate class

Two situations must be distinguished:

| Situation | Example | Common resolution |
|---|---|---|
| Same coordinates, different versions | `com.example:util:1.0` and `com.example:util:2.0` | Version conflict resolution, constraints, dependency management |
| Different coordinates, same binary class | `com.vendor:util-a` and `org.fork:util-b` both contain `com.example.Util` | Exclude, replace artifact, relocate, or separate class loaders |

Build tools normally resolve the first case using dependency metadata. The second case requires inspecting artifact contents because dependency coordinates do not reveal overlapping classes.

## 15. Package sealing and related issues

A JAR manifest can declare package sealing, requiring classes belonging to a package to be loaded from the same code source within a class loader according to sealing rules. If the same package is loaded from multiple JARs in violation of the sealing policy, the JVM may throw `SecurityException` when defining a class.

This is a different mechanism from two JARs containing the same class. Even when classes have different names, sharing a package can still cause combining multiple sources to fail under sealing.

When encountering sealed-package errors, inspect `Sealed: true` or package-specific attributes in the JAR's `META-INF/MANIFEST.MF`. Do not attempt to fix it by arbitrarily reordering the classpath; identify which package is sealed and which artifact should be the sole code source.

## 16. Classpath and JPMS module path

Starting in Java 9, the Java Platform Module System (JPMS) introduced the module path. The classpath and module path serve different roles.

| Classpath | Module path |
|---|---|
| Classes usually belong to the corresponding class loader's unnamed module | Modules are identified by a module descriptor or automatic module name |
| No mandatory module descriptor | Modules have names and module metadata |
| Does not enforce module readability/exports like named modules | Enforces `requires`, `exports`, `opens`, and module resolution rules |
| Duplicate classes can be shadowed by class loader/search order | Module resolution uses rules for module names, readability, packages, and version metadata; it is not a JAR selection mechanism by classpath order |

### 16.1. Classpath in applications using JPMS

Classes placed on the classpath belong to the unnamed module of the corresponding class loader. They lack `module-info.class` to declare a module name and exports. When an application combines the classpath and module path, understand the boundary between the unnamed module and named modules.

### 16.2. Module path and module resolution

On the module path, the JVM/launcher locates named modules and resolves the module graph based on descriptors, `requires`, exports, and JPMS rules. Two modules cannot arbitrarily share the same package in a way that creates a split package within a typical layer/module configuration; the module system has checks to detect invalid configurations.

A JAR without `module-info.class` can be treated as an automatic module when placed on the module path, typically taking its name from `Automatic-Module-Name` in the manifest or inferred from the JAR filename under module naming rules. Automatic modules have compatibility behavior different from explicit named modules and generally read other modules more broadly.

### 16.3. Do not use classpath ordering to fix module path errors

If an error involves module resolution, `requires`, `exports`, split packages, or module names, changing JAR order on the classpath will usually not properly resolve the issue. Inspect the module path, module descriptors, and launch command.

You can inspect a JAR's module metadata with:

```bash
jar --describe-module --file library.jar
```

If the JAR is not an explicit module, the tool may display automatic module info or an appropriate message depending on the JDK version and archive contents.

## 17. Classpath order in common environments

### 17.1. Command line

With an explicit list:

```bash
java -cp "classes:lib-a.jar:lib-b.jar" com.example.Application
```

the order of entries is explicitly shown in the classpath string. When investigating a conflict, you can temporarily swap two JARs to confirm a hypothesis about which class gets found first, but that is strictly a diagnostic test, not a long-term architectural fix.

### 17.2. Gradle

Gradle builds the runtime classpath from the dependency graph and resolved artifacts. Do not manually pass JARs to `-cp` to mask a dependency conflict that the build script has not modeled. Inspect `runtimeClasspath`, `dependencyInsight`, and the actual artifacts.

### 17.3. Maven

Maven builds classpaths through dependency resolution and plugins. Dependency order on the classpath can be affected by the dependency graph and how plugins assemble the classpath. Do not assume reordering `<dependencies>` is a stable way to choose between duplicate classes.

### 17.4. Application servers and plugin frameworks

Application servers may have separate class loaders for the server, applications, modules, or plugins. Parent-first or child-first policies may be configurable. When deploying to a server, read the class-loading policy of that specific server; a simple `java` command-line classpath does not fully describe that environment.

## 18. Duplicate class diagnostic workflow

When you suspect a class is being loaded from the wrong JAR, follow these steps:

1. **Identify the binary name:** note the full class name from the stack trace or code.
2. **List the dependency graph:** use Gradle `dependencies`/`dependencyInsight` or Maven `dependency:tree`.
3. **Find duplicate class entries:** run `jar tf` on suspected JARs and search for the corresponding `.class` path.
4. **Compare APIs:** run `javap` on each artifact to inspect differences in methods/fields.
5. **Observe runtime origin:** print `Class.getClassLoader()` and `ProtectionDomain.getCodeSource()` or enable class-loading logs.
6. **Check compile/runtime classpaths:** verify the compiler and JVM are using compatible versions.
7. **Check loader delegation:** if using a framework or container, determine whether it is parent-first or child-first and which loader defines the class.
8. **Check duplicate resources:** if the error involves config or SPI, enumerate `getResources(...)` and inspect archive merging.
9. **Fix the dependency graph or packaging:** remove redundant dependencies, unify versions, relocate packages, or separate class loaders as appropriate.
10. **Test in the real environment:** confirm CI, containers, and production load the right artifact after the fix.

## 19. Common errors

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| `NoSuchMethodError` after deployment | Runtime loads an older JAR than compile time | Check class origin, runtime classpath, and artifact versions |
| Runs locally but fails on CI | Different classpath order or dependency graph | Compare runtime classpaths and class-loading logs |
| Two JARs contain the same class entry | Dependencies with different coordinates package overlapping packages/classes | Trace dependency paths and remove/relocate one copy |
| `ClassCastException` even though two classes print the same name | Two different defining class loaders | Print `getClassLoader()` and inspect loader boundaries |
| `ClassNotFoundException` | Class absent from the searching loader's scope or loader cannot see the source | Inspect classpath, loader, and class origin |
| `NoClassDefFoundError` | Required class missing or prior load/initialization failure | Read root cause in stack trace and check runtime dependencies |
| Wrong config file read from JAR | Resource at the same path appears multiple times | Use `getResources()` and inspect classpath order |
| SPI provider lost after fat JAR packaging | `META-INF/services` overwritten instead of merged | Configure merging of service descriptors in packaging plugin |
| `SecurityException: sealing violation` | Package is sealed yet class in same package comes from another code source | Inspect manifest and package sealing |
| Module resolution reports split package | Two named modules contain a conflicting package in the module layer | Inspect module path and module descriptors |

## 20. Prevention principles

- Avoid putting multiple artifacts containing the same binary class name onto the runtime classpath.
- Use explicit dependency coordinates and versions; do not rely on JAR order to select versions.
- Keep compile classpath and runtime classpath compatible.
- Do not rely on the expansion order of the `lib/*` wildcard.
- Inspect class origin when an error occurs only in one environment.
- Use dependency constraints, locking, and repository metadata to control versions.
- Exclude dependencies only after verifying they do not remove needed classes.
- Use shading/relocation when you truly must package two libraries with overlapping packages.
- Design plugin class loaders with a clear shared API if version isolation is required.
- When using JPMS, resolve module resolution errors via module path and descriptors, not classpath ordering tricks.
- Check for duplicate resources and SPI descriptors when building fat JARs.

## 21. Conclusion

Classpath order can determine which class definition source is found first when the same class loader loads a binary name. However, the actual outcome also depends on parent delegation, custom class loaders, previously loaded classes, and how the launcher or build tool constructs the classpath.

Two JARs containing the same class do not automatically create two independent types in the same class loader. If two different class loaders define the same binary name, the JVM treats them as two distinct types because the defining loader is part of class identity. Duplicate resources can also cause an application to read the wrong configuration or lose service providers during packaging.

When encountering class version errors, inspect the dependency graph, JAR contents, compile/runtime classpaths, and actual class origins in the JVM. Fixing the dependency graph or class loader boundaries yields much more stable results than merely shuffling JAR order. With JPMS, distinguish the classpath from the module path because module resolution has its own rules.
