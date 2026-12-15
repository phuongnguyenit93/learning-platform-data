# Verifying Artifacts Do Not Reference APIs Beyond the Java 21 Baseline

When an application declares Java 21 as its minimum runtime version, the released artifact must run on Java 21 and must not depend on APIs introduced only in newer JDKs. Setting the bytecode target to 21 is not enough to guarantee that: a compiler can generate compatible class file versions while the code still references a method or class that only exists in a newer JDK if the build does not constrain the platform API.

The primary control is compiling with `--release 21`. This option simultaneously restricts allowed language syntax, Java SE and JDK APIs, and generates class files for Java 21. Afterward, CI must check dependencies and packaged artifacts, run tests on a real Java 21 runtime, and review dynamic code-loading or reflection paths that the compiler cannot verify.

## 1. Distinguishing Build JDK, API Baseline, and Minimum Runtime

These three concepts are related but not identical:

| Concept | Meaning | Example |
|---|---|---|
| Build JDK | JDK running Maven/Gradle/compiler in the pipeline | CI uses JDK 25 to build |
| API baseline | Platform API version that source and bytecode may reference | Java 21 |
| Minimum runtime | Lowest supported JVM version to run the artifact | Java 21 |

You can use a newer JDK to build an artifact that runs on Java 21, provided the compiler is properly configured with `--release 21` and plugins/annotation processors do not produce incompatible bytecode or references. Conversely, merely running Maven with JDK 21 does not guarantee the project has declared the right baseline if the build has multiple compiler tasks, generated sources, or separately compiled dependencies.

Specify the baseline in one shared place and apply it to all modules, source sets, test sources, and generated sources. If a module has a different baseline, express that exception explicitly rather than letting configuration implicitly inherit from a developer's machine.

## 2. Using `javac --release 21` as the Primary Gate

With `javac`, use:

```bash
javac --release 21 -d out src/main/java/com/example/App.java
```

`--release 21` instructs the compiler to:

- Apply Java 21 language rules.
- Allow only Java SE and JDK APIs published for release 21.
- Emit class files targeting Java 21.

If source code calls an API introduced only in JDK 22 or later, the compiler fails with an error instead of producing an artifact with references that cannot link on Java 21.

### Why are `-source 21` and `-target 21` not enough?

These two options control language level and class file version:

```bash
javac -source 21 -target 21 -d out src/main/java/com/example/App.java
```

When the compiler is running on a newer JDK, this option pair does not automatically restrict the platform API down to Java 21. Source code can compile to class file version 65 while still referencing a newer API; when run on Java 21, the application may throw `NoSuchMethodError`, `NoSuchFieldError`, or `NoClassDefFoundError`.

On JDK 9 and later, prefer `--release` instead of combining only `-source` and `-target`. Do not pass `--release` together with `-source` or `-target`, because `javac` does not allow combining these options.

## 3. Configuring the Maven Compiler Plugin

With Maven, declare the release in a project property so main and test sources share the same baseline:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

You can also configure it directly in the Maven Compiler Plugin if you want the enforcing plugin to be explicit:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>21</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Choose and pin a plugin version tested in your organization; do not let the build rely on an implicit version from a parent POM or the environment. If using the `maven.compiler.release` property, avoid declaring a different release value in an execution or profile that causes a module to unexpectedly compile against a different baseline.

### Checking both main and test sources

The Maven Compiler Plugin has `compile` and `testCompile` goals. Configuring `release` on the plugin applies to both phases per the respective configuration. This matters because test sources, test fixtures, or integration test code can also accidentally use APIs newer than Java 21; if tests only run on a newer JDK, the bug will be hidden.

If a module has its own configuration for `maven-compiler-plugin`, inspect all executions, profiles, and compiler arguments. Do not merely check the property in the root POM and conclude all submodules comply.

## 4. Configuring Gradle with Toolchain and `options.release`

Gradle has two complementary settings:

- Java toolchain selects the compiler/test/Javadoc JDK by desired version.
- `options.release` tells the compiler to adhere to the API and class-file baseline.

`build.gradle.kts` example:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

`build.gradle` example:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
```

The toolchain selects the JDK 21 compiler; `options.release` makes each compile task's API baseline explicit. If the organization intentionally builds with a newer JDK compiler while still targeting Java 21, you can select a newer toolchain and keep `options.release = 21`. Even then, tests must still run on a real JDK 21.

Do not configure only `compileJava`. With multiple source sets, plugins, or custom `JavaCompile` tasks, use `configureEach` to apply the release to all `JavaCompile` tasks, then verify the task graph in CI. For Kotlin, Scala, or other compiler plugins, configure their corresponding target/API compatibility settings; `options.release` only controls `JavaCompile` tasks.

### `sourceCompatibility` and `targetCompatibility`

`sourceCompatibility` and `targetCompatibility` still appear in many legacy builds, but do not fully replace `options.release` when you need to block APIs newer than the baseline. Do not rely on these two properties as the Java 21 API gate.

## 5. Checking Artifact Class-File Versions

Java 21 class files have major version `65`. If a normal class in the artifact has a major version higher than 65 and is loaded by Java 21, the JVM can throw `UnsupportedClassVersionError`.

You can inspect a class with `javap`:

```bash
javap -verbose -classpath target/classes com.example.App
```

In the output, look for:

```text
major version: 65
```

Or inspect a class inside a JAR:

```bash
javap -verbose -classpath target/application.jar com.example.App
```

Checking the major version is a useful step to catch dependencies or generated bytecode compiled for a newer JVM. However, major version 65 only indicates the bytecode format fits Java 21; it does not prove every referenced method/class exists in Java 21. A version 65 class can still accidentally call a newer API if compiled without API restriction.

Therefore, do not use class-file version checks as a substitute for `--release 21` or integration tests on Java 21.

## 6. Inspecting Packaged Dependencies

`--release 21` protects sources compiled inside the project. It does not recompile or automatically validate every dependency JAR fetched from repositories. An external library may:

- Be built with a class-file version newer than 65 and fail to load on Java 21.
- Have class-file version 65 while referencing methods/classes only in newer JDKs.
- Use reflection, `MethodHandles`, `ServiceLoader`, JNI, or dynamic class loading invisible to the application compiler.
- Execute incompatible code only on a rare feature branch skipped by typical tests.

Consequently, CI must inspect the dependency graph, actual artifacts, and runtime behavior on Java 21. Review the dependency tree and verify library versions claim Java 21 support; do not rely solely on the library resolving or compiling.

### Maven: inspecting the dependency tree

```bash
mvn dependency:tree
```

For dependencies with multiple versions or multiple transitive paths, determine the final version selected by Maven. If you need to exclude or pin a version, do so in dependency management and re-test the entire application.

### Gradle: inspecting resolved dependencies

```bash
./gradlew dependencies --configuration runtimeClasspath
```

To find why a dependency was selected:

```bash
./gradlew dependencyInsight \
  --dependency some-library \
  --configuration runtimeClasspath
```

Evaluate both runtime dependencies and plugins/agents loaded in production. A library present only on the runtime classpath can still introduce newer APIs on the execution path even when main sources were compiled with `--release 21`.

## 7. Using `jdeps` Within Its Scope

`jdeps` analyzes dependencies at the class/package/module level and can detect references to JDK internal APIs. For a Java 21 artifact, you can run:

```bash
# Check dependencies on JDK internal APIs
jdeps --multi-release 21 --jdk-internals target/application.jar

# View module dependencies in Java 21 mode
jdeps --multi-release 21 --recursive --summary target/application.jar

# Detect unresolved dependency classes
jdeps --multi-release 21 --missing-deps target/application.jar
```

If the artifact needs external libraries to resolve dependencies, pass the corresponding classpath using `--class-path`.

### `jdeps` is not a complete API-baseline checker

`jdeps --jdk-internals` looks for dependencies on JDK internal APIs such as `sun.*` packages or other internal APIs. It does not fully answer the question "does the artifact call any public method added only after Java 21?".

`jdeps` dependency analysis primarily shows which classes/packages/modules bytecode references. It is not a substitute for checking every method/field reference against Java 21 API signatures; nor does it fully detect reflection, string-constructed class names, JNI, or dynamically loaded code. Therefore:

- Use `--release 21` to block project source code from calling newer platform APIs.
- Use `jdeps` to scan dependencies, missing classes, and JDK internal APIs.
- Use an appropriate dependency metadata/API compatibility scanner if you need to check third-party library bytecode at the method/field level.
- Run integration tests on Java 21 to exercise real code paths.

Do not report a passing `jdeps --jdk-internals` check as proof that the entire artifact uses only Java 21 APIs.

### When dependency bytecode needs API signature scanning

An API-signature checker can provide supplemental checks for compiled classes, especially when auditing third-party libraries whose sources are not compiled in the current build. For example, Animal Sniffer has a `build` goal to create signatures from a Java runtime and a `check` goal to check compiled classes.

With a Java 21 baseline, the signature used for checking must be generated from an approved JDK 21 and contain only permitted platform APIs. Do not take an older signature and treat it as Java 21; nor should you generate signatures from the entire implementation classpath unfiltered, as the runtime may include internal classes outside the public API contract. Store the signature as a versioned build input with checksums and its own update process.

Animal Sniffer ignores classes/methods defined in dependencies by default. To scan dependencies, explicitly configure `ignoreDependencies` and evaluate false positives as well as the actual scope of classes analyzed. Test the scanner with a class referencing a post-Java-21 API to verify the gate genuinely rejects it. This is a supplemental layer; `--release 21`, `jdeps`, and runtime tests on JDK 21 are still required.

## 8. Notes on Multi-Release JARs

Multi-release JARs can contain multiple versions of a class in the same artifact, placed under `META-INF/versions/<N>/`. The JVM selects the class version appropriate for the runtime. Thus, when inspecting a multi-release JAR for Java 21, analyze it from the Java 21 perspective.

```bash
jdeps --multi-release 21 --recursive --summary target/library.jar
```

Classes in the base and versioned entries can have different major versions. An entry reserved for Java 22 or higher will not be selected by JVM 21, so you cannot simply scan the entire JAR and treat every higher-version class as an error. Conversely, base entries and entries with versions no higher than 21 must be compatible with Java 21.

If the project itself builds a multi-release JAR, you need to:

1. Compile base classes with `--release 8`, `--release 17`, or the lowest baseline the artifact declares support for, depending on library design.
2. Compile the `META-INF/versions/21` portion with `--release 21`.
3. Set the manifest entry `Multi-Release: true`.
4. Inspect JAR contents and run tests on each supported runtime.

For artifacts supporting only Java 21, do not create a multi-release JAR unless there is a specific compatibility reason. A standard JAR with base classes compiled with `--release 21` is easier to verify and deploy.

## 9. Running Tests and Smoke Tests on the Actual Java 21 Runtime

The compiler checks source code; testing on Java 21 checks the artifact in the environment customers will run. CI should have at least one job using JDK 21 to execute tests, not just build on the latest JDK.

Maven command examples:

```bash
java -version
mvn -B clean verify
java -jar target/application.jar --version
```

With Gradle:

```bash
java -version
./gradlew clean check
java -jar build/libs/application.jar --version
```

The `--version` command is only an illustrative smoke test if the application supports that option. Replace it with a startup/health check command suited to the real application.

If the build JDK differs from the test runtime JDK, log both versions in CI logs. Ensure test tasks actually run on the Java 21 toolchain or Java 21 runtime, rather than accidentally running on the JVM launching the Gradle/Maven daemon.

Tests should cover code paths using external libraries, serializers, drivers, plugins, agents, reflection, and service providers. Bugs involving APIs newer than the baseline often appear only when that class or method is loaded/executed; a simple startup test cannot cover every branch.

## 10. Designing a CI Pipeline That Fails on Baseline Violations

A baseline pipeline can be structured in this order:

```text
Checkout source
      |
Resolve pinned build tools and dependencies
      |
Compile all Java source with --release 21
      |
Run unit tests
      |
Package JAR / distribution
      |
Inspect class-file versions and JAR contents
      |
Run jdeps checks (missing deps and JDK internals)
      |
Run tests and smoke checks on Java 21 runtime
      |
Publish artifact only if every required gate passes
```

Gates should have clear outcomes:

| Gate | PASS condition | On FAIL |
|---|---|---|
| Compile baseline | Every `JavaCompile` uses release 21 | Fix source or compiler task configuration |
| Dependency review | Dependencies have appropriate runtime support; no class files exceed runtime | Upgrade/swap dependency or remove incompatible module |
| Artifact inspection | Base classes and entries selected by Java 21 have compatible bytecode | Fix target or package multi-release JAR structure properly |
| `jdeps` | No missing dependencies or unapproved JDK internal APIs | Replace internal APIs, add missing dependencies, or fix module path |
| Java 21 tests | Unit/integration/smoke tests run on actual JDK 21 | Fix runtime bugs or adjust dependencies |
| Publish gate | All mandatory gates succeed | Do not publish artifact |

Do not turn warnings into PASS if policy requires failure. If a special dependency exception must be granted, record the exception with owner, scope, justification, and review date.

## 11. Limitations Compile-Time Checks Cannot Solve

Even when all sources use `--release 21`, an artifact can still hit issues outside compile-time APIs:

- Reflection accessing classes or methods by string name.
- JNI/native libraries depending on OS, architecture, or ABI.
- Java agents or plugins loaded after application startup.
- Service providers or implementations discovered at runtime.
- Dependencies loaded from a plugin directory or custom class loader.
- Code depending on JDK vendor behavior/bugs rather than the API contract.
- Preview features or JVM flags not enabled on the target runtime.

For reflection, document permitted classes/members and test on JDK 21. For JNI, build native binaries for the target OS/architecture and run tests on the matching image. For agents/plugins, check manifests, class-file versions, dependency APIs, and loading policies on the target JVM.

`--release 21` also does not guarantee that every third-party library supports Java 21. It only controls compilation of sources within compiler tasks that receive that option. You must verify dependency support matrices and runtime behavior separately.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting only `source` and `target` to 21 | Sources can still reference newer APIs if compiler runs on a newer JDK | Use `--release 21` |
| Checking only class major version 65 | Bytecode may still call methods present only on newer JDKs | Combine release compile, dependency review, and tests on Java 21 |
| Running tests only on a newer build JDK | Newer APIs may exist in the test JVM but not on runtime 21 | Have a dedicated test job on JDK 21 |
| Assuming `jdeps --jdk-internals` checks the entire API baseline | Misses public methods/fields added after Java 21 | Use the right tool for each kind of check |
| Ignoring runtime dependencies | Dependencies may be built with newer bytecode/APIs | Inspect the dependency graph and run integration tests |
| Failing to configure generated sources/custom compile tasks | Some classes get compiled with a different release | Apply settings to all compiler tasks and inspect the task graph |
| Scanning a multi-release JAR without choosing a runtime view | Falsely flags classes intended for newer runtimes | Use `jdeps --multi-release 21` and check entries selected by Java 21 |
| Running only a startup smoke test | Rare code paths may still call newer APIs | Cover features, serializers, plugins, and integration paths |

## 13. Java 21 Artifact Checklist

1. Declare Java 21 as the runtime baseline in documentation and build configuration.
2. Configure `javac --release 21` via Maven Compiler Plugin or all Gradle `JavaCompile` tasks.
3. Do not rely solely on `sourceCompatibility`/`targetCompatibility` or `-source`/`-target`.
4. Verify test sources, generated sources, and custom compiler tasks also use release 21.
5. Inspect the dependency graph and verify library versions support the Java 21 runtime.
6. Check class-file versions; understand that major version 65 is necessary but not sufficient.
7. For multi-release JARs, analyze from the Java 21 view.
8. Run `jdeps --multi-release 21 --missing-deps` and `--jdk-internals` per project policy.
9. Do not treat `jdeps` as a complete method-level API baseline checker.
10. Run unit, integration, and smoke tests on the actual Java 21 runtime.
11. Verify reflection, JNI, agents, plugins, `ServiceLoader`, and dynamically loaded code.
12. Publish artifacts only when all mandatory gates PASS; save the JDK version, dependency tree, and check results alongside the build.

## Official References

- [Oracle Java SE 21 — The javac Command (`--release`)](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)
- [Oracle Java SE 21 — The jdeps Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html)
- [Oracle Java SE 21 — The javap Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javap.html)
- [Oracle Java SE 21 Migration Guide — Run jdeps on Your Code](https://docs.oracle.com/en/java/javase/21/migrate/preparing-migration.html)
- [Apache Maven Compiler Plugin — Setting the `--release` of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven — Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains)
- [MojoHaus Animal Sniffer — Generating signatures of the Java Runtime](https://www.mojohaus.org/animal-sniffer/animal-sniffer-maven-plugin/examples/generating-java-signatures.html)
- [MojoHaus Animal Sniffer — Checking a project against API signatures](https://www.mojohaus.org/animal-sniffer/animal-sniffer-maven-plugin/examples/checking-signatures.html)
- [Gradle — Building Java Projects and Targeting a Specific Java Version](https://docs.gradle.org/current/userguide/building_java_projects.html)
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html)
