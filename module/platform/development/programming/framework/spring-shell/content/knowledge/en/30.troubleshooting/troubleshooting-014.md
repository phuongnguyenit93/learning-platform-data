# NoSuchMethodError or ClassNotFoundException Due to Dependency Conflicts

A Spring Shell application can compile and package cleanly yet fail immediately at startup or when invoking a command. Errors such as `NoSuchMethodError`, `ClassNotFoundException`, and `NoClassDefFoundError` usually indicate that the runtime classpath differs from the compile-time classpath, a library is missing, or incompatible library versions are participating in the application together.

Do not fix these errors by randomly adding a JAR or bumping every dependency to the latest release. First determine which class or method failed, which JAR loaded that class, and which versions the dependency graph resolved. For Spring Shell, a critical step is keeping compatible generations aligned: Spring Shell 3.x belongs with Spring Boot 3/Spring Framework 6; Spring Shell 4.x requires Spring Boot 4/Spring Framework 7.

## Distinguish Common Errors

These exceptions/errors have similar names yet point to distinct situations:

| Error | Meaning | Common Causes |
|---|---|---|
| `NoSuchMethodError` | Running bytecode invokes a method whose descriptor does not exist on the loaded runtime class | Compiled against a newer API version while runtime loads an older JAR; mismatched module versions; duplicate class loaded from another JAR |
| `ClassNotFoundException` | An explicit class load by name such as `Class.forName()` or `ClassLoader.loadClass()` cannot find the class | Missing runtime dependency, typo in class name, classloader cannot see the module, or driver/provider missing from runtime classpath |
| `NoClassDefFoundError` | The JVM needs a class definition during execution and cannot find it | Dependency present at compile time but absent at runtime; JAR omitted from package; or class failed static initialization earlier |
| `NoSuchMethodException` | Reflection API cannot find a method matching the requested name/parameter types | Wrong method name, parameter types, or reflection lookup |
| `AbstractMethodError` | Code invokes an interface/abstract method, but the runtime class lacks a compatible implementation | Interface/abstract class and implementation were compiled against different API versions |
| `NoSuchFieldError` | Bytecode accesses a field that no longer exists on the runtime class | Compile and runtime use different versions of the class |
| `UnsupportedClassVersionError` | The JVM does not support the bytecode version of the class file | Running an artifact compiled with a newer JDK than the runtime JVM |

`NoSuchMethodError`, `NoClassDefFoundError`, `AbstractMethodError`, and `NoSuchFieldError` belong to `LinkageError`. `ClassNotFoundException` is thrown when loading a class by name fails. `NoSuchMethodException` is a checked reflection exception; do not confuse it with the runtime linkage error `NoSuchMethodError`.

### NoSuchMethodError: Method Exists at Compile Time but Disappears at Runtime

Suppose code compiles against a library API:

```java
package com.example.transport;

public class RequestClient {
    public void send(String endpoint, int timeoutSeconds) {
        // API in the newer version.
    }
}
```

Yet at runtime, the classloader loads an older version containing only:

```java
package com.example.transport;

public class RequestClient {
    public void send(String endpoint) {
        // Older API lacks the new overload.
    }
}
```

Caller code invoking `send(String, int)` compiled cleanly, but the JVM cannot find that method descriptor in the actually loaded class and throws `NoSuchMethodError`. The same occurs when Spring Shell modules, Spring Framework modules, or JLine modules come from mismatched version lines.

A method descriptor includes parameter types and return type. Inspecting only the method name in the IDE is not enough; compare exact method signatures between compile and runtime versions.

### ClassNotFoundException and NoClassDefFoundError

`ClassNotFoundException` typically appears when code requests loading a class by name:

```java
Class<?> driverClass = Class.forName("com.example.Driver");
```

If the class is absent from the classpath visible to that classloader, `Class.forName()` throws `ClassNotFoundException`. Check the class name, runtime dependencies, and the classloader performing the load.

`NoClassDefFoundError` typically happens when bytecode needs a class during execution and the JVM cannot find its definition. For example, the app compiled with a library, yet the dependency was scoped as `provided`, `test`, `compileOnly`, excluded, or omitted from the executable JAR.

Another case: the class failed earlier inside a static initializer. The first failure may log `ExceptionInInitializerError` with the root cause; subsequent references log `NoClassDefFoundError: Could not initialize class ...`. When seeing that message, find the very first exception in the logs rather than debugging only the later occurrence.

## Why Dependency Conflicts Happen

A Spring Shell library pulls in multiple dependencies such as Spring Boot, Spring Framework, JLine, Jackson, and SLF4J. An application may add another library pulling a different version of the same artifact. The build tool must reconcile those requests into a single final classpath.

Example dependency graph:

```text
customer-cli
├── spring-shell-starter:3.4.x
│   ├── spring-shell-core:3.4.x
│   ├── spring-context:6.2.x
│   └── jline-reader:3.x
└── legacy-admin-client
    ├── spring-context:5.3.x
    └── jline-reader:3.y
```

This diagram illustrates two branches requesting different versions. The final chosen version depends on Maven/Gradle resolution rules, BOMs, constraints, and project configuration. Even when the build tool picks one single version per artifact, that version can still be binary-incompatible with code compiled against the other branch.

Common causes:

- Pinning explicit versions on `spring-core`, `spring-context`, `spring-beans`, or `spring-boot` instead of letting the BOM manage them.
- Mixing Spring Shell 3.x with Spring Boot 4/Spring Framework 7 dependencies, or Spring Shell 4.x with Spring Boot 3/Spring Framework 6.
- An older library pulling in older Spring/JLine/Jackson versions.
- Excluding a transitive dependency while forgetting to supply a replacement at runtime.
- Using `compileOnly`, `provided`, or `test` scope for a dependency needed when running the executable JAR.
- IDE running stale classes from an output directory while CLI runs a newly built artifact, or vice versa.
- Distribution package holding stale JARs in `lib/`, an old Docker image, or a manually copied JAR.
- Two different JARs containing a class with the same fully qualified name; the classloader loads the wrong copy for the caller.
- A plugin, application server, or custom classloader loading a different dependency version than the application's classloader.

## Keep Spring Shell and Spring Boot Generations Aligned

Before editing dependencies, confirm the version line of the entire stack:

| Stack | Core Platform | Rule |
|---|---|---|
| Spring Shell 3.3.x | Spring Boot 3.3.x, Spring Framework 6.1.x | Keep Spring Shell modules on the 3.3.x line and use Boot 3.3 dependencies |
| Spring Shell 3.4.x | Spring Boot 3.4.x, Spring Framework 6.2.x | Keep Spring Shell modules on the 3.4.x line and use Boot 3.4 dependencies |
| Spring Shell 4.0.x | Spring Boot 4.x, Spring Framework 7.x | Upgrade Boot/Framework platform and Spring Shell modules together to 4.x |

The Spring Shell 4 migration guide requires Spring Boot 4 or higher and Spring Framework 7. It also recommends upgrading to the latest Spring Shell 3.4.x release before migrating to 4.x. Do not treat bumping `spring-shell-starter` alone as a complete migration.

### Maven Example Using a Consistent Version Set

For a Spring Shell 3.4.x project on Spring Boot 3.4.x, let the Spring Boot parent manage Boot/Framework dependencies and set the Spring Shell version explicitly:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.4.x</version>
    <relativePath/>
</parent>

<properties>
    <java.version>17</java.version>
    <spring-shell.version>3.4.x</spring-shell.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
        <version>${spring-shell.version}</version>
    </dependency>
</dependencies>
```

`3.4.x` is a placeholder denoting the version line; replace it with the actual chosen patch release and verify that release's JDK requirements. Do not copy the literal string `3.4.x` into a POM. If the project does not use `spring-boot-starter-parent`, import the `spring-boot-dependencies` BOM in `dependencyManagement` and follow the same version management rule.

Do not declare individual versions for `spring-core`, `spring-context`, `spring-beans`, `spring-expression`, or other Spring Framework modules without a verified compatibility reason. The Spring Boot BOM is a curated dependency set tested with that Spring Boot release; overriding individual versions can break that compatibility.

### Gradle Example Using Spring Boot Dependency Management

When using the Spring Boot Gradle plugin, the plugin can import the corresponding BOM. Declare Spring Shell on the matching version line:

```kotlin
plugins {
    id("java")
    id("org.springframework.boot") version "3.4.x"
}

extra["springShellVersion"] = "3.4.x"

dependencies {
    implementation("org.springframework.shell:spring-shell-starter:${property("springShellVersion")}")
}
```

Replace placeholders with real patch versions. If using Gradle's native BOM support instead of the dependency management plugin, import `spring-boot-dependencies` via `platform(...)` and let the BOM manage the dependencies it owns. The Spring Shell version still needs to be declared per Spring Shell docs if the Boot BOM does not manage that artifact.

Do not use `resolutionStrategy.force` to force every dependency to one version merely to silence build warnings. A newer version can still be binary-incompatible with libraries compiled against older or newer APIs.

## Step 1: Read the First Exception and Identify the Class/Method

When encountering an error, capture:

1. The very first exception/error, not only the tail of the stack trace.
2. The class or method name mentioned in the message.
3. The caller class at the first relevant frame in application or library code.
4. Whether the failure happens at startup, during bean creation, or while executing a specific command.
5. Differences between working and failing environments: JDK, command line, IDE, container, and artifact.

Example:

```text
java.lang.NoSuchMethodError:
  'void org.springframework.core.SomeType.someMethod(java.lang.String)'
    at org.springframework.shell.SomeComponent.initialize(SomeComponent.java:42)
```

Read up the stack trace to trace the call chain, but start investigating from the class/method named in the error itself. Do not inspect only the caller class; the class loaded at runtime is what must be verified.

If logs show `NoClassDefFoundError: Could not initialize class`, search for the first appearance of that class in the logs to uncover the initial static initialization error.

## Step 2: Inspect the Dependency Graph with Maven

Run dependency tree inside the exact module producing the executable JAR:

```bash
./mvnw dependency:tree -Dverbose
```

Filter groups related to Spring, Spring Boot, Spring Shell, and JLine:

```bash
./mvnw dependency:tree -Dverbose \
  -Dincludes=org.springframework.shell:*,org.springframework.boot:*,org.springframework:*,org.jline:*
```

`-Dverbose` tells the Maven Dependency Plugin to display nodes omitted due to dependency mediation. Inspect the tree for:

- Two versions of the same artifact requested along different branches.
- An artifact resolved to a version different from the one a caller library compiled against.
- Omitted or excluded dependencies.
- Spring Shell, Spring Framework, or JLine modules from mismatched version families.
- Dependency scopes absent from the runtime classpath.

Inspect the effective POM to see which versions the BOM/parent applied:

```bash
./mvnw help:effective-pom
```

You can dump the runtime classpath to compare against actual launch arguments:

```bash
./mvnw dependency:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt
```

In multi-module Maven builds, run these commands in the module producing the failing artifact and verify that module's dependency tree. A parent module's dependency tree does not necessarily match the executable module's runtime classpath.

### Enable Dependency Convergence Checks

Maven Enforcer provides the `dependencyConvergence` rule to detect when the same artifact is requested at multiple versions in the dependency tree:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-enforcer-plugin</artifactId>
            <executions>
                <execution>
                    <id>enforce-dependency-convergence</id>
                    <goals>
                        <goal>enforce</goal>
                    </goals>
                    <configuration>
                        <rules>
                            <dependencyConvergence/>
                        </rules>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This rule detects version divergence early during builds. It does not prove two artifacts are API-compatible, nor does it replace runtime testing. If intentional exceptions exist, document the excluded artifact/scope and rationale rather than disabling the rule project-wide.

## Step 3: Inspect the Dependency Graph with Gradle

Print the runtime classpath dependency tree:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Trace why a specific artifact version was chosen:

```bash
./gradlew dependencyInsight \
  --dependency spring-shell-core \
  --configuration runtimeClasspath
```

Also inspect Spring Framework or JLine dependencies if implicated in the stack trace:

```bash
./gradlew dependencyInsight \
  --dependency spring-context \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency jline-reader \
  --configuration runtimeClasspath
```

`dependencyInsight` shows which dependencies pull in the artifact, which versions were requested, which version won, and why. By default Gradle resolves version conflicts by choosing the highest requested version unless constraints, rules, or rich versions change the outcome. Highest does not automatically mean compatible with every caller.

Compare `compileClasspath` and `runtimeClasspath` if the failure appears only after packaging:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

If a dependency appears on compile classpath but is missing from runtime classpath, check `compileOnly`, `runtimeOnly`, exclusions, and custom configurations. If the chosen version differs between the two configurations, look for dependencies present only at runtime.

You can configure Gradle to fail on version conflicts during development:

```kotlin
configurations.configureEach {
    resolutionStrategy {
        failOnVersionConflict()
    }
}
```

This policy halts the build early so the team resolves conflicts explicitly. Do not use it as a substitute for BOMs/constraints, and avoid blindly forcing versions.

## Step 4: Identify the JAR Actually Supplying the Class

The dependency tree shows what the build tool resolved. The JVM can still load a class from somewhere else due to launchers, executable archives, plugins, or custom classloaders.

### Inspect Class Origin in Java Code

Print the classloader and `CodeSource` of a suspect class:

```java
import java.security.CodeSource;

static void printClassOrigin(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    CodeSource source = type.getProtectionDomain() == null
            ? null
            : type.getProtectionDomain().getCodeSource();

    String location = source == null
            ? "<unknown>"
            : source.getLocation().toExternalForm();

    System.err.printf("class=%s loader=%s source=%s%n",
            type.getName(), loader, location);
}
```

Call it on relevant classes—such as the failing Spring Shell, Spring Framework, or third-party class. `CodeSource` can be `null` for certain classloaders or specially loaded classes; in that case enable JVM class-loading logs.

### Enable JVM Class-Loading Logs

On JDK 9 and newer:

```bash
java -Xlog:class+load=info -jar target/customer-cli.jar
```

On JDK 8:

```bash
java -verbose:class -jar target/customer-cli.jar
```

Output can be very long. Filter by the suspect class name with `grep`, `Select-String`, or your environment's log tooling. Confirm which JAR loaded the class and which classloader defined it.

### Inspect the Spring Boot Executable JAR

Spring Boot executable JARs normally bundle dependencies under `BOOT-INF/lib/`. List packaged libraries:

```bash
jar tf target/customer-cli.jar | grep 'BOOT-INF/lib/'
```

In PowerShell:

```powershell
jar tf .\target\customer-cli.jar | Select-String 'BOOT-INF/lib/'
```

Look for JARs with suspicious names or versions. Also inspect any `lib/` directory in release bundles, Docker images, and launcher scripts. A valid executable JAR will not help if users are actually launching an old JAR or a launcher pointing to another directory.

### Inspect Methods Inside a JAR with javap

When `NoSuchMethodError` names a specific class and method, run `javap` on the suspect JAR to verify the actual method signature:

```bash
javap -classpath path/to/library.jar -p -s com.example.transport.RequestClient
```

`-p` shows non-public members as well; `-s` prints JVM descriptors. Compare the descriptor against what the caller compiled with to identify which API version is actually loaded.

## Step 5: Fix the Root Cause Instead of Forcing Versions

After locating the conflicting dependency branch, choose an appropriate fix:

1. Use the matching Spring Boot BOM/parent for your active Spring Shell generation.
2. Align a consistent Spring Shell version across the starter and related modules.
3. Remove Spring Framework/Spring Boot version overrides lacking verified justification.
4. Upgrade old libraries pulling incompatible dependencies to compatible releases.
5. When exclusions are needed, exclude only the identified transitive dependency and declare a replacement with the proper scope and version.
6. Ensure dependencies needed at runtime are not scoped as `provided`, `test`, or `compileOnly`.
7. Remove manually copied JARs, stale launcher classpaths, and duplicate dependencies in deployment directories.
8. Rebuild the artifact from the updated configuration and verify package contents.

### Exclude a Dependency Only When a Replacement Is Known

Suppose an old library pulls in an incompatible Spring module. You can exclude that transitive dependency from the old branch, but only after confirming another compatible version is supplied at runtime:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>2.1.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.springframework</groupId>
            <artifactId>spring-context</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

An exclusion only removes a dependency edge in the graph; it does not supply a replacement library. If no other dependency provides a compatible `spring-context`, the app may shift from `NoSuchMethodError` to `ClassNotFoundException` or `NoClassDefFoundError`.

### Do Not Fix by Dropping Random JARs Into lib/

Copying another JAR into `lib/` or `BOOT-INF/lib/` can make the classloader pick a different copy and mask symptoms on one machine. If an archive contains two JARs defining the same class, behavior depends on ordering/classloaders and becomes hard to reproduce. Fix the dependency graph, rebuild the archive, and verify only one compatible class definition exists at runtime.

## Step 6: Clean Build and Verify the Real Artifact

After changing dependencies:

```bash
./mvnw clean verify
java -jar target/customer-cli.jar version
```

Or with Gradle:

```bash
./gradlew clean build
java -jar build/libs/customer-cli.jar version
```

The artifact path depends on project name and version. Test the exact JAR just built—never an old file in a release folder or IDE cache.

Verify additionally:

- Dependency tree shows no unintended version divergence beyond documented exceptions.
- Runtime classpath holds all required dependencies.
- Executable JAR bundles the expected nested libraries.
- `CodeSource`/class-loading logs confirm classes load from the intended JARs.
- Startup, `help`, `version`, and the previously failing command all run cleanly.
- Tests execute against the same runtime configuration as the shipped artifact.

Do not wipe your entire Maven/Gradle cache as a first step. `clean` removes stale project build outputs; caches should only be cleared when evidence shows a corrupted cached artifact or stale repository metadata.

## Special Scenarios

### Works in IDE but Fails with java -jar

The IDE may assemble a classpath from module compile/test scopes that differs from the executable JAR. Inspect dependency scopes, `runtimeClasspath`, nested `BOOT-INF/lib`, and the artifact path used by your launcher. Never assume a green IDE run proves the packaged runtime is valid.

### Works with java -jar but Fails in Container

Containers may run an outdated image, bind-mount over `lib/`, or point `ENTRYPOINT` at a different artifact. Verify the image digest, actual JAR file, Java runtime, and class-loading origin inside the container.

### ClassCastException with the Same Class Name on Both Sides

Messages like `com.example.Type cannot be cast to com.example.Type` usually indicate two definitions of the same class loaded by two distinct classloaders. Check `Class.getClassLoader()` on both objects, remove duplicate JARs, and review plugin/application-server classloader boundaries.

### NoClassDefFoundError: Could not initialize class

Find the very first exception in the logs. A config reading error, missing native library, exception inside a static initializer, or dependency failure during startup can abort class initialization. Afterward the JVM reports the class could not be initialized; adding dependencies matching only the final message may miss the initial cause.

### Failures Appearing Only After Upgrading Spring Shell 3 to 4

Spring Shell 4 introduces major platform and API changes. The migration guide requires Boot 4+/Framework 7 and recommends upgrading to the latest Spring Shell 3.4.x first. Migrate incrementally, update starters/modules, adapt changed packages/APIs, and run both compile and runtime tests. Never keep part of Spring Framework 6 while another part moves to Framework 7.

## Error and Resolution Matrix

| Symptom | Check First | Resolution |
|---|---|---|
| `NoSuchMethodError` in Spring Shell/Spring Framework | Which JAR actually supplies the class and method descriptor | Align Spring Shell/Boot/Framework; remove version overrides or stale JARs |
| `ClassNotFoundException` in `Class.forName()` | Class name and performing classloader | Fix name/provider or add dependency to runtime classpath |
| `NoClassDefFoundError` during bean creation | Runtime dependencies and scope/exclusions | Add missing dependency to runtime; inspect nested JAR |
| `NoClassDefFoundError: Could not initialize class` | First exception during static initialization | Fix initial startup failure and restart cleanly |
| `AbstractMethodError` | Which versions supply interface and implementation | Update implementation to match API version |
| `NoSuchFieldError` | Field in runtime JAR vs. caller expectation | Align versions of class provider and caller |
| `ClassCastException: X cannot be cast to X` | Classloader and CodeSource of both classes | Remove duplicate JAR or fix classloader boundaries |
| `UnsupportedClassVersionError` | Build Java version vs. runtime JVM | Upgrade runtime JVM or adjust compilation target |
| Build passes yet executable JAR fails | `runtimeClasspath` and `BOOT-INF/lib` | Fix scopes, packaging, and verify packaged artifact |
| Fails only in container | Actual image/JAR/volume/ENTRYPOINT | Rebuild image and confirm the right artifact launches |

## Diagnostic Checklist

1. Record the very first exception and the named class/method.
2. Identify whether the error is `NoSuchMethodError`, `ClassNotFoundException`, `NoClassDefFoundError`, or another type.
3. Verify actual Spring Shell, Spring Boot, Spring Framework, and JDK versions.
4. Run Maven `dependency:tree -Dverbose` or Gradle `dependencies`/`dependencyInsight`.
5. Compare compile classpath against runtime classpath.
6. Identify which JAR actually loads the class via `CodeSource` or JVM class-loading logs.
7. Check nested JARs, `lib/` directories, launchers, Docker images, and custom classpaths.
8. Align versions via BOM/constraints; remove unnecessary overrides.
9. Exclude dependencies only when a replacement with proper runtime scope is provided.
10. Clean build, inspect the executable artifact, and re-run the failing command.
11. Add dependency convergence/version conflict checks to catch issues early.
12. Document the version matrix and rationale for any required exclusions or overrides.

When facing linkage errors, the dependency graph shows what the build tool selected; class-loading diagnostics show what the JVM actually used. Comparing the two pinpoints the offending library precisely. From there, align versions via the platform BOM, fix scopes/exclusions or remove duplicate JARs, and re-verify the executable artifact in the target deployment environment.

## References

- [Spring Shell 3.3 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): Spring Boot 3.3/Spring Framework 6 platform and starter dependency.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): Spring Boot 4+/Spring Framework 7 requirements and upgrade path from Spring Shell 3.4.x.
- [Spring Boot 3.4 — Build Systems](https://docs.spring.io/spring-boot/3.4/reference/using/build-systems.html): curated dependency list, BOM, and cautions on overriding dependency versions.
- [Spring Boot 3.4 — Managing Dependencies with Gradle](https://docs.spring.io/spring-boot/3.4/gradle-plugin/managing-dependencies.html): importing the BOM via Gradle plugin or native BOM support.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): displaying dependency graphs, omitted nodes, and output formats.
- [Apache Maven Enforcer — Dependency Convergence](https://maven.apache.org/components/enforcer/enforcer-rules/dependencyConvergence.html): detecting multiple requested versions of the same artifact.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight` for tracing selected versions and origins.
- [Gradle — Dependency Constraints and Conflict Resolution](https://docs.gradle.org/current/userguide/dependency_constraints_conflicts.html): how Gradle resolves version/capability conflicts and constraints.
- [Java SE — NoSuchMethodError](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/NoSuchMethodError.html): called method no longer exists in the runtime class.
- [Java SE — ClassNotFoundException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassNotFoundException.html): class not found when loading by name.
- [Java SE — NoClassDefFoundError](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/NoClassDefFoundError.html): JVM/classloader cannot find a class definition at runtime.
- [Java SE — LinkageError](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LinkageError.html): error family when a dependency class changes incompatibly after the caller was compiled.