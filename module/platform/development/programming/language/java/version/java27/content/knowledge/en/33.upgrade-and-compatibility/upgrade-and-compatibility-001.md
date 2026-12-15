# Cataloging JDKs, Libraries, Frameworks, and Tools Requiring Compatibility When Upgrading to Java 27

Upgrading an application to **Java 27** is not just changing `JAVA_HOME` and recompiling. A system also depends on the JDK used to build, the runtime JDK, direct and transitive libraries, frameworks, build plugins, code generation tools, test runners, Java agents, native libraries, container images, and CI/CD infrastructure. Just one component that does not yet support Java 27 can prevent the application from starting, cause compilation failures, throw runtime errors, or alter business behavior.

This lesson belongs to the **Java 27 Upgrade and Compatibility** chapter, in the **Java 27 and Related Knowledge** track. The direct topic is **cataloging the components whose compatibility must be verified**, rather than automatically upgrading every dependency to the latest version.

**Scope principle:** only instruct and use APIs, tools, and techniques that remain current today; do not introduce deprecated or removed legacy mechanisms as recommended solutions. Configurations that have not been verified must be marked **unverified**, and must not be assumed to be compatible.

**Reference milestone:** Java 27 was released on **15/09/2026**. The official documentation used to verify changes is the **JDK 27 Release Notes** and the **Oracle JDK Migration Guide, Release 27**. Support status for libraries and frameworks changes over time, so always check the release notes and compatibility matrix for the exact version in use.

## 1. Why Do We Need a Catalog Before Modifying Code?

Suppose a Java service currently runs on JDK 21. The development team switches the container base image to JDK 27 and observes:

- Application code compiles successfully, but a code generation plugin does not recognize the new syntax or class-file format.
- Tests fail because the mocking or bytecode instrumentation tool does not recognize **class-file major version 71**.
- The IDE can run the application, but CI still uses an older JDK to build.
- A framework supports Java 27 in a newer release, but the project is locked to an older version.
- A Java agent attached to the JVM does not support the new runtime version.
- A native library is packaged only for Linux x64 while deployment requires Linux ARM64.
- The application runs, but date/time formatting, TLS, cryptography, or reflection behaves differently than before.

Without a catalog, every newly discovered error becomes a surprise. A good catalog helps answer:

1. **Which components are we using, at what versions, and where?**
2. **Based on what evidence is it compatible with Java 27?**
3. **Is that component direct or transitive, and which team owns it?**
4. **If incompatible, must it be upgraded, replaced, or reconfigured?**
5. **How do we prove it has been tested and can be rolled back?**

### 1.1. Inventory Scope Diagram

~~~text
                      Java Service
                           |
         +-----------------+------------------+
         |                 |                  |
    Source/code       Build and CI      Runtime/deploy
         |                 |                  |
  Source/bytecode      Maven/Gradle         JDK/JRE/JVM flags
  Libraries            Wrapper/plugin       Container image
  Framework            Compiler/test        Agent/profiler
  Code generation      Toolchains           Native libs/OS
         |                 |                  |
         +-----------------+------------------+
                           |
                 Compatibility inventory
          ID / Version / Owner / Evidence / Risk
                           |
                Test matrix / Decision / Gate
~~~

A catalog must contain **actionable information**, not just a list of library names without versions, environments, or support evidence.

## 2. Expected Output of an Inventory

At the end of the inventory step, the team needs at minimum:

- A list of **applications/modules** and the build/deploy path of each application.
- A list of **JDKs** in use: build, unit test, integration test, runtime, developer/IDE, CI, and container.
- A list of **frameworks and dependencies**: direct, transitive, conditional, runtime-only, and test-only.
- A list of **plugins/tools**: Maven/Gradle, compiler, annotation processor, code generator, linter, quality gate, coverage, bytecode transformer, packaging, and deployment.
- A list of **native integrations**: JNI, Foreign Function and Memory API, JNA, or operating system libraries if present.
- Evidence of **support level**: release notes, compatibility matrix, vendor guidance, or version-tagged test results.
- Status of each item: **confirmed**, **under test**, **needs update**, **blocked**, or **unknown**.
- Owner, priority level, next action, due date, and evidence links.
- A list of **tests to run** along with a rollback plan.

### 2.1. Do Not Confuse "Listed" with "Compatible"

| Status | Meaning |
|---|---|
| Discovered | Knows the component exists in the system |
| Version identified | Knows the exact artifact, version, and scope |
| Support claimed | Found matching vendor documentation |
| Tested | Successfully ran a representative workload on Java 27 |
| Ready for deployment | Passed all build, test, operational, security, and rollback gates |

A dependency may appear in the catalog without **having been verified at all**. Do not equate the number of filled entries with the upgrade readiness percentage.

## 3. Compatibility Dimensions to Distinguish

Compatibility is not a single attribute.

| Type | Core Question | Example |
|---|---|---|
| **Source compatibility** | Does the source code compile with the target compiler? | API changes, keywords, lint |
| **Binary compatibility** | Can the bytecode be read and linked by the runtime/linker? | `UnsupportedClassVersionError`, `NoSuchMethodError` |
| **Behavioral compatibility** | Does the same code preserve critical business behavior? | Date/time, locale, TLS, serialization |
| **Toolchain compatibility** | Do build/test/plugins run on JDK 27? | Maven/Gradle daemon, compiler, processor |
| **Framework/library compatibility** | Is the locked version guaranteed/tested on JDK 27? | Framework bootstrapping, reflection |
| **Operational compatibility** | Do images, agents, containers, and monitoring operate properly? | Startup flags, JFR agent, CDS |
| **Platform/ABI compatibility** | Does the native library support the OS/CPU/JDK and ABI? | Linux x64 and Linux ARM64 |
| **Supportability** | Does the vendor officially support it when issues arise? | Support matrix, maintenance policy |

An application may **build cleanly yet fail at runtime**, or run at runtime yet lack vendor support. Both situations must be recorded separately.

### 3.1. Running Old Bytecode on Java 27 vs. Recompiling for Java 27

There are at least three strategies:

1. **Change runtime only:** try running the artifact compiled for an older JDK on JDK 27.
2. **Change compiler/toolchain while keeping the old target:** compile with JDK 27 using `--release 21` if Java 21 support is still required.
3. **Change both runtime and target to 27:** compile with `--release 27`, emitting Java 27 bytecode and running only on runtimes that support the corresponding class-file version.

The Oracle Migration Guide recommends **trying to run the application on the new JDK before necessarily recompiling it**, then updating libraries, compiling, and running `jdeps` iteratively. This separates runtime errors from compiler/build-tool errors.

## 4. Setting the Baseline and Upgrade Target

Before listing dependencies, answer the following:

| Field | Illustrative Example |
|---|---|
| Application | `billing-service` |
| Source code in use | Specific commit/tag |
| Current runtime | Java 21 (example; must be verified on the real project) |
| Test target | Java 27 |
| Current bytecode target | Java 17/21/25 or actual value |
| Planned bytecode target | Keep old target or switch to 27 |
| Current JDK vendor/build | Vendor + full version/build |
| Target JDK vendor/build | Vendor + full version/build |
| OS/architectures to support | Actual Linux x64, ARM64, Windows, etc. |
| Rollout scope | Dev → CI → staging → canary → production |
| Responsible owner | Designated technical owner |
| Rollback criteria | Agreed recovery thresholds and conditions |

**Do not assume Java 21 is the baseline for every system.** That is only an example. An application may come from Java 8/11/17/25/26, and the migration steps depend on the starting point.

### 4.1. Separating Runtime JDK from Bytecode Target

- **JDK running the build tool**: the Java version executing Maven/Gradle.
- **Compiler/toolchain JDK**: the `javac` version actually performing compilation.
- **`--release`/bytecode target**: the minimum Java version expected for the output.
- **Test-execution JDK**: the runtime used for unit/integration tests.
- **Production JDK**: the runtime of the service in the deployment environment.

These five values **can differ**. Without separating them, a report stating "built with Java 27" does not indicate whether the application is actually running or tested on Java 27.

## 5. Inventorying JDKs Across All Environments

Each environment must record clearly how the JDK is selected.

| Usage Location | What to Collect | Common Risks |
|---|---|---|
| Developer workstation | Shell, IDE, and project SDK JDKs | `JAVA_HOME` differs from IDE SDK |
| Build agent | JDK running Maven/Gradle, resolved toolchain | CI still uses an old JDK |
| Unit test runner | Runtime executed by the test plugin | Test fork uses a different Java version |
| Integration test | JDK of app under test and auxiliary services | Tests verify only one side |
| Staging | Base image, runtime build, JVM flags | Image/tag drift |
| Production | Image digest, vendor, full JDK patch/build, CPU/OS | Differs from staging |
| Batch/scheduler | Java command, cron/job image, launcher | Scheduled jobs not yet updated |
| Native-image pipeline if used | Native image builder tool and runtime platform | Inconsistent with HotSpot JVM |

### 5.1. Basic Inspection Commands

~~~shell
java -version
java --version
javac -version
java -XshowSettings:properties -version
~~~

In `java -XshowSettings:properties -version`, inspect `java.home`, `java.version`, `java.vendor`, `os.name`, and `os.arch`. Read the command output logs rather than relying solely on environment variables.

In a Windows environment, check where the shell finds `java`:

~~~powershell
Get-Command java
Get-Command javac
$env:JAVA_HOME
~~~

On Linux/macOS:

~~~shell
command -v java
command -v javac
printf '%s\n' "$JAVA_HOME"
~~~

These commands are only for **observation**. Do not modify `PATH` or `JAVA_HOME` before recording the baseline.

### 5.2. Record the Full Build, Not Just "27"

Two JDKs may both display feature version `27` yet differ in vendor, patch update, build, or crypto/provider configuration. Record the full version output, vendor, and distribution source. When inventorying production JDKs, the version alone **is not sufficient** to determine support policy or licensing terms.

### 5.3. Managing Multiple JDKs in Parallel

During the upgrade phase, it may be necessary to keep both baseline and target JDKs for cross-testing. Use build-system JDK/toolchain pinning mechanisms, container image digests, or specific runner environments.

Do not replace the system-wide JDK and forget to document how to roll back. **The goal is reproducibility**, not forcing every developer to maintain a fragile manual setup.

## 6. Inventorying Compiler Targets and Class-File Compatibility

Java 27 uses **class-file major version 71** for regular bytecode generated at the Java 27 level. Older runtimes cannot read this new class-file version.

| Java release | Class-file major version |
|---|---:|
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |
| Java 26 | 70 |
| **Java 27** | **71** |

When an older runtime encounters a class with an unsupported major version, an error typically appears:

~~~text
java.lang.UnsupportedClassVersionError:
... has been compiled by a more recent version of the Java Runtime
~~~

Do not conclude "Java 27 is incompatible" when the error actually stems from **the build target configuration**: the build may have used `--release 27` while deployment still runs JDK 21.

### 6.1. Use `--release` Instead of Only source/target

~~~shell
javac --release 27 -encoding UTF-8 -d out src/Main.java
~~~

`--release` aligns the language level, class-file version, and **referencable Java SE platform APIs** for the target release. If a project must support Java 21 while compiling with JDK 27:

~~~shell
javac --release 21 -encoding UTF-8 -d out src/Main.java
~~~

`--release 21` does not guarantee that all third-party JARs are also compatible with Java 21; dependency bytecode and APIs must be checked separately.

Avoid setting `-source`/`-target` individually as a complete API-checking solution for an older Java release. Per Maven Compiler documentation, `--release` is the preferred mechanism when building against a target release's API.

### 6.2. Inspecting Actual Output

~~~shell
javap -verbose -classpath out Main
~~~

In the output, look for the line:

~~~text
major version: 71
~~~

This is the illustrative value for a class built targeting Java 27. A class inside a library may have a lower major version; **not every JAR on the classpath must be recompiled to major 71** to run on JDK 27.

### 6.3. Multi-release JARs

A JAR can contain classes under `META-INF/versions/…` so the JVM picks the appropriate part based on the runtime. During inventorying, identify this artifact type; inspect **the code path actually selected on JDK 27**, not just the classes at the JAR root.

`jdeps` provides the `--multi-release` option to analyze the exact target version. For libraries already packaged as multi-release JARs, read the metadata/manifest and vendor guidance before changing packaging.

## 7. Classifying Dependencies by Role

An application can use hundreds or thousands of dependencies once transitive dependencies are included. Do not list only the libraries developers remember by name.

| Group | Conceptual Examples | Why Check |
|---|---|---|
| Runtime library | JSON, logging, HTTP, database client | API, reflection, TLS, class loading |
| Framework | Web, DI, persistence, messaging | Bootstrapping, module/reflection, and support matrix |
| Direct dependency | Explicitly declared in build | Version actively chosen by the team |
| Transitive dependency | Pulled in by another dependency | May contain incompatible bytecode, CVEs, or APIs |
| Build-time dependency | Code generator, compiler plugin | Must run on the build JDK |
| Annotation processor | Lombok, MapStruct processor, Dagger, etc., if actually used | Interacts with compiler/JDK internals |
| Test-only dependency | JUnit, Mockito, Testcontainers, etc., if actually used | Test runner, bytecode agent, container |
| Runtime agent | APM, instrumentation, coverage agent | Hooks into JVM and class-file version |
| Native dependency | JNI/JNA/FFM, C/C++ libraries | OS/architecture, ABI, native access |
| Packaging/deployment | jlink, jpackage, Docker plugin, native-image | Produces artifacts and runtime images |
| Operability/security | TLS provider, metrics, logging appender | Startup, security, timezone, behavior |

**Example tool names in this lesson do not imply every project uses them.** Include in your system's catalog only components discovered from build/deploy/runtime or confirmed by an owner.

### 7.1. Direct and Transitive Dependencies Have Different Owners

A team may only directly swap `framework-starter`, yet that starter pulls in an older bytecode parser that still fails on Java 27. Record:

- Which dependency path brings it in.
- The **actually resolved** version after dependency management, BOMs, constraints, and conflict resolution.
- The scope/classifier/variant in use.
- The matching newer version managed by the framework/vendor.
- The owner of the action to upgrade or exclude the dependency.

Do not upgrade a single transitive dependency **against the BOM** without checking compatibility across the entire library suite.

## 8. Collecting Dependencies from Maven

In a Maven project, you can start with:

~~~shell
mvn --version
mvn dependency:tree
~~~

These commands are for **learners to run in their own Maven projects**; they are not evidence that every project uses Maven. When focusing on runtime scope, examine the configuration and classpath resolved by Maven; the default tree can contain multiple dependency scopes.

To display dependencies by scope/format:

~~~shell
mvn dependency:tree -Dscope=runtime
mvn dependency:tree -Dverbose
~~~

Support for and meaning of certain options depend on the **Maven Dependency Plugin** version. If an option is unavailable, check `mvn help:describe` or the plugin documentation for your exact version.

### 8.1. Distinguishing Declared POM Entries from Actual Versions Used

~~~xml
<dependencyManagement>
    <!-- A BOM can control the versions of many artifacts. -->
</dependencyManagement>

<dependencies>
    <!-- Some dependencies do not declare a version themselves. -->
</dependencies>
~~~

This XML snippet is only a conceptual diagram, **not a complete POM**.

A dependency that does not declare a version in `pom.xml` may inherit its version from a parent POM or BOM. The inventory must record the **resolved version**, not `unknown` simply because the source file omits a version number.

If the project uses multiple Maven profiles, scan using the **profiles actually activated** in CI and production builds.

### 8.2. Maven Build JDK and Compiler Target

~~~shell
mvn --version
~~~

Check the JDK running Maven. Then inspect the compiler plugin/property:

~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
</properties>
~~~

This snippet belongs in a real `pom.xml` with a compatible plugin, not as a standalone file. A single build can **run Maven on JDK 27 while using Maven Toolchains to compile with a different JDK**. Record both.

### 8.3. Do Not Blindly Upgrade Every Dependency

A command that automatically suggests newer versions is only a **source of hints**, not proof of compatibility. For frameworks managed by a BOM, blanket upgrades can break version constraints.

Proper workflow:

1. Identify the artifact and resolved version.
2. Check the maintainer's compatibility notes and release notes.
3. Pick a version on a vendor-supported branch.
4. Inspect the dependency graph after the change.
5. Run tests on JDK 27 and the target runtime.

## 9. Collecting Dependencies and Toolchains from Gradle

In a Gradle project:

~~~shell
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency some-library --configuration runtimeClasspath
~~~

The configuration name `runtimeClasspath` is common for the Java/JVM plugin; an Android or Kotlin Multiplatform project may have different configurations. `dependencyInsight` requires the actual module name instead of `some-library`.

On Windows, the wrapper may be `gradlew.bat`. Prefer the wrapper committed to the repository to use the controlled Gradle version.

### 9.1. Java 27 and Gradle: Check Both Daemon and Toolchain

According to the **Gradle Compatibility Matrix**, Java 27 is supported for running Gradle and using toolchains starting from **Gradle 9.8.0**; Gradle 9.8.0 was released on **24/09/2026**. This is a confirmed fact from official documentation, not speculation.

Example Gradle Kotlin DSL using a toolchain:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}
~~~

The toolchain above determines the JDK selected for toolchain-aware Java tasks; it **does not automatically prove that every Gradle plugin in the project supports Java 27**. Even the Gradle 9.8.0 release notes caution that some third-party tools may not yet be compatible with Java 27.

Record separately:

- Gradle wrapper version.
- JDK running the Gradle daemon.
- JDK/toolchain compiling source code.
- JDK running tests/workers if configured separately.
- Version and support status of each Gradle plugin.
- Version of Kotlin/Groovy/Android plugins if used by the project.

### 9.2. Do Not Conclude Older Gradle Versions Support JDK 27

An older Gradle version may partially use a newer JDK toolchain, but **it should not be labeled SUPPORTED when the compatibility matrix does not confirm it**. For Java 27, the minimum officially evidenced requirement is Gradle 9.8.0 for running the daemon and toolchains. For specific plugin versions, cross-check the plugin's release notes.

## 10. Inventorying Frameworks and BOMs

Frameworks typically have a **supported platform version**, not just an isolated dependency. The catalog must reflect the combination of framework, runtime, and related modules.

Framework families that may exist in a project (record only if actually used):

- Spring Framework and Spring Boot.
- Quarkus.
- Micronaut.
- Jakarta EE runtime/application server.
- Helidon, Vert.x, and equivalent JVM frameworks.
- Hibernate ORM, JPA providers, and migration frameworks.
- gRPC, Netty, and HTTP/networking libraries.
- Apache Camel, Kafka clients, or messaging libraries.

Do not write generically "Spring supports Java 27" without the **specific product line and version**. For example, Spring Framework X and Spring Boot Y may have different support matrices and BOMs.

### 10.1. Questions to Answer for Each Framework

1. **What version is currently running**, and which BOM manages it?
2. What are the vendor-published **minimum Java** and **maximum tested Java** versions?
3. Does it support **running on Java 27**, or also **compiling targeting 27**?
4. Which application server, servlet API, or persistence provider version is required?
5. Are there changes to APIs, namespaces, bytecode generation, reflection, or proxy generation?
6. Are auxiliary starters/modules aligned with the supported version branch?
7. Does it require native-image/JNI or tools outside the core framework?
8. Is the support policy still active for the current version?

### 10.2. A Framework That "Starts" Is Not Necessarily Supported

A successful startup test is **smoke-test** evidence, but it does not replace a vendor support statement or end-to-end tests for real workloads. Conversely, a vendor may claim support while the project still fails due to configuration or another plugin.

Record both **vendor support evidence** and **local test result** in separate fields; do not choose one over the other.

## 11. Inventorying Compilation, Code-Generation, and Bytecode-Processing Tools

A group very easily overlooked is tools that directly interact with the compiler or class files.

| Tool Category | Examples if Used by Project | What to Verify |
|---|---|---|
| Compiler | `javac`, compiler plugin, Kotlin/Scala/Groovy compiler | Does it accept Java 27 source/target and build runtime? |
| Annotation processor | Lombok, MapStruct processor, Dagger processor | Does it support the current compiler/JDK version? |
| Code generator | OpenAPI Generator, protobuf/Avro generator, jOOQ codegen | Which JDK does the tool use; is generated source valid? |
| Bytecode reader/writer | ASM, Byte Buddy, Javassist | Does it understand class-file major 71 and related attributes? |
| Coverage | JaCoCo and equivalent agents | Does it instrument Java 27 classes? |
| Mocking | Mockito and bytecode mock makers | Does it generate valid classes/proxies? |
| Static analysis | Checkstyle, PMD, SpotBugs, Error Prone | Does its parser/compiler integration support the new language/class-file? |
| Packaging | Maven Shade, Gradle Shadow, Spring Boot repackage | Does it read/write JAR metadata and bytecode properly? |
| Framework enhancer | Hibernate enhancer, dependency injection proxy tools | Does it work with Java 27 runtime/bytecode? |

**Tool and product names must not be automatically assumed to support Java 27.** Projects typically update class-file support per release.

### 11.1. Multiple Sources of Bytecode

An application may compile Java code targeting 27 while simultaneously:

- Compiling Kotlin to a lower JVM bytecode target.
- Generating classes via runtime proxies.
- Instrumenting bytecode during test execution.
- Rewriting classes via an agent or plugin.
- Packaging multi-release JARs.
- Dynamically loading classes from external plugins.

A successful build **is not enough** to confirm that every bytecode generation or reading path supports major version 71.

### 11.2. Checking Annotation Processing

Processors execute in the build/compiler context and sometimes access compiler internals. An outdated processor can break **before the application is compiled**.

In the catalog, record:

- Processor artifact/version.
- Compiler JDK.
- Version of the plugin invoking the processor.
- Support matrix/release notes.
- Whether it uses JDK internal APIs or reflective access.
- Upgrade path and compilation tests for generated code.

Do not resolve issues by permanently adding sweeping `--add-opens` flags if a current processor release already supports Java 27.
## 12. Inventorying Test Tools and Integration Testing

Test infrastructure can fail on JDK 27 even when production code runs correctly. Separate **test execution tools** from **libraries under test**.

| Category | Examples if Present | Compatibility Point |
|---|---|---|
| Unit test engine | JUnit Jupiter, TestNG | Which JDK does the runner/engine run on? |
| Test launcher | Maven Surefire/Failsafe, Gradle Test task | Does the forked JVM use Java 27? |
| Mock/spy | Mockito, Byte Buddy | Creates/instruments classes with major 71? |
| Coverage | JaCoCo, coverage agents | Recognizes class-file and JVM runtime? |
| Integration test | Testcontainers, embedded broker/database | Docker/OS/container, client/protocol compatibility |
| Contract test | Pact, Spring Cloud Contract, equivalent tools | Plugin, generator, runtime, and schema |
| HTTP/UI test | REST client, Selenium/Playwright if used | JDK client, browser/driver, or API |
| Load test | Gatling, JMeter, k6 if used | Runner JVM (if any), plugins, TLS, and drivers |
| Mutation test | PIT or equivalent | Instrumentation/bytecode compatibility |

Do not assign a blanket `PASS` label to everything just because `mvn test` succeeded on a developer's machine. Review CI test profiles, integration tests with external services, and real runners separately.

### 12.1. Checking the Test Process JVM

A build may have:

- JDK 27 running Maven/Gradle.
- JDK 21 selected by a toolchain for compilation.
- A separate Java executable used by the test plugin to fork tests.
- A JVM 27 container for the application under test.
- JVM 17 running another test tool or mock server.

Record **every runtime that affects the conclusion**. If the forked test process still runs Java 21, a `PASS` result has not verified Java 27 behavior.

### 12.2. Distinguishing Three Verification Tiers

1. **Compile-time test:** test sources compile.
2. **Runtime test:** unit tests actually execute on Java 27.
3. **Integration/e2e test:** the application with real dependencies interacts properly with databases, queues, TLS, and external services in a production-like environment.

Each tier must have its own command/log/build ID; do not merge different results into a single cell.

## 13. Inventorying IDEs, Developer Tooling, and Helper Scripts

The toolchain does not live only in CI. When upgrading to Java 27, the development team also uses:

- IntelliJ IDEA, Eclipse, Apache NetBeans, or the actual IDE in use.
- Java Language Server, debugger, profiler, and editor integrations.
- Maven/Gradle integration inside the IDE.
- Code formatters, import organizers, static analysis, and source generation.
- SDK manager/JDK discovery and IDE project SDK.
- Shell scripts, PowerShell, launchers, `.env` files, and Docker Compose.
- Git hooks and pre-commit tools.
- Standalone Java tools sometimes invoked by scripts without appearing in the dependency graph.

### 13.1. An IDE May Run on One JDK While Building with Another

For example, record simultaneously:

| Component | JDK in Use |
|---|---|
| IDE runtime | JDK bundled or configured for the IDE |
| Project SDK | Project-level JDK |
| Maven/Gradle importer | JDK per IDE settings |
| Gradle daemon | JVM running Gradle |
| Compiler toolchain | Java 27 or another version |
| Test runner | Actual JVM when running tests |

An IDE may recognize Java 27 syntax while its bundled Gradle plugin does not yet support it. Conversely, CLI builds may succeed while the IDE reports parser errors on new syntax. Both are distinct inventory items.

### 13.2. Recording Evidence with Exact IDE/Plugin Versions

Do not record "IDE updated" without the product name, version, plugin, and verification date. An extension or code-style tool can update independently of the IDE.

**Do not infer from Java source support that all source analysis tools are supported.** Linters and formatters often have their own parser lifecycles.

## 14. Scanning JDK Internal APIs, Deprecated APIs, and Module Dependencies

Beyond third-party dependencies, an application may depend on internal JDK APIs or deprecated/removed APIs.

Current JDK tools useful for inspection include:

- **`jdeps`**: analyzes class/module dependencies; has a mode to detect JDK internal APIs.
- **`jdeprscan`**: detects references to deprecated Java SE APIs within the tool's supported scope.
- **`javap`**: inspects class-file versions and class structures.
- **`jar`**: inspects JAR metadata, module descriptors, and manifests.
- **`java --version`**: confirms the target runtime.

### 14.1. Detecting JDK Internal APIs

Example with a standard application JAR and dependency JARs in a `lib` directory:

~~~shell
jdeps --jdk-internals --recursive --class-path "lib/*" app.jar
~~~

This is a **command template to adjust for the actual artifact layout**. If the application uses the module path, has multiple JARs/modules, or nests dependencies inside a fat JAR, adjust how classpath/modulepath are supplied to the tool.

`jdeps` is static analysis. It **cannot fully detect** classes or methods created or loaded via reflection, service loaders, native code, bytecode generation, or runtime plugins.

### 14.2. Checking Deprecated Java SE APIs

~~~shell
jdeprscan --release 27 --class-path "lib/*" app.jar
~~~

This generates a list of APIs that may need replacement under future policies. **Deprecated does not mean removed**: do not automatically flag every warning as a blocker. Record the deprecation level, whether `forRemoval` is set, the code scope, and the remediation plan.

For APIs that were already **removed** before Java 27, the application may fail at compile or link time; consult the JDK 27 Migration Guide and release notes step-by-step from baseline to target.

### 14.3. Analyzing Multi-Release JARs

~~~shell
jdeps --multi-release 27 --jdk-internals --class-path "lib/*" app.jar
~~~

The `--multi-release 27` option is useful when a JAR contains classes under `META-INF/versions/...`. Remember to inspect **the class version selected when executing on JDK 27**, not just the root classes.

### 14.4. Do Not Stop at Static Scan Results

A library may use reflection into closed JDK packages or instrument bytecode at runtime. `jdeps` may not detect those paths. Supplement with:

- Runtime logs during startup/tests on JDK 27.
- Tests covering rarely executed code paths.
- Reviews of agents, mockers, proxy frameworks, and annotation processors.
- Audits of existing `--add-opens` and `--add-exports` flags.
- Checking vendor upgrade guides for mentions of strong encapsulation.

## 15. Inventorying JVM Options and Behavioral Changes

Many migration issues come from **runtime configuration**, not libraries.

### 15.1. Flag Groups to Inventory

| Group | What to Record |
|---|---|
| Memory | `-Xms`, `-Xmx`, heap/non-heap/native memory settings |
| GC | Collector, tuning flags, GC logging |
| Module encapsulation | `--add-opens`, `--add-exports`, `--add-reads` |
| Native access | `--enable-native-access`, `--illegal-native-access` |
| Agents | `-javaagent`, `-agentlib`, `-agentpath` |
| Preview | `--enable-preview` if preview features are actually used |
| TLS/security | Keystore/truststore, security properties, providers |
| Locale/timezone | `user.timezone`, locale/charset, and data policies |
| Observability | JFR, unified logging, diagnostics |
| Startup | Class path/module path, main module/class, argument files |

Do not copy all old JVM flags into Java 27 and treat them as a standard configuration. Some flags may be removed, have changed defaults, or no longer be appropriate. Check the **JDK 27 Release Notes** and **Migration Guide** to verify each important flag.

### 15.2. Detecting "Runs, But Still Risky"

For example, startup logs contain warnings about native access or module access, yet the application still starts. A warning is **evidence requiring evaluation**, not a `PASS` to ignore indefinitely.

Similarly, adding `--add-opens=java.base/...=ALL-UNNAMED` may temporarily work around a reflection error, but it does not confirm that the framework/library officially supports JDK 27. Look for compatible releases to gradually reduce unnecessary broadened access.

### 15.3. Native Access in Modern Java

When an application calls restricted FFM/JNI methods or loads native libraries, `--enable-native-access=<module>` or `ALL-UNNAMED` may be required. To check for undeclared access dependencies, consider running tests in this mode:

~~~shell
java --illegal-native-access=deny -jar app.jar
~~~

**This diagnostic command can cause the application to fail if illegal native access remains**, so do not apply it directly to untested production environments. When legitimate native access is needed, grant it to the authorized module.

### 15.4. Final-Field Mutation and Reflective Access

The JDK 27 Migration Guide covers **restrictions on mutating final fields**, alongside access permission and native code changes. When an application uses serializers, ORMs, dependency injection, or complex reflection, read **the actual JDK 27 guidance and warnings**. Do not assume a generic workaround merely by opening modules.

Inventory which components require reflective access and for what specific purpose; seek library updates before adding broad permission flags.

## 16. Inventorying Security, Locale, and Data Behavior

Even when build and smoke tests pass, behavioral changes can still affect data or communication with other systems.

| Domain | Risks to Check |
|---|---|
| TLS/PKI | Changes in protocols, ciphers, providers, or truststores |
| Certificate | Certificate chains, signature algorithms, expiry |
| Locale/CLDR | Formatting of numbers, dates, region names |
| Timezone | Timezone database updates |
| Charset | File/console encoding, assumptions about default charset |
| Date/time | Are serialization, parsing, and formatting locale/timezone-dependent? |
| JDBC/data types | Drivers and timestamp/decimal mappings |
| Serialization | JSON/XML/Protobuf/Java serialization if used by the system |
| Reflection | Private member access, proxies, module boundaries |
| ServiceLoader | Module service provider resolution |
| Logging | Timestamps, encoders, async appenders |
| Permissions | Native access, security providers, file/network permissions |

For example: two systems running the same code with different timezone data versions installed can produce different historical or local-time conversions. Do not treat that as merely a "formatter bug" if business logic persists timestamp values.

### 16.1. Behavioral Verification Method

- Save **golden test cases** from the baseline for formats requiring stability.
- Re-run under JDK 27 with identical inputs and explicit timezone/locale settings.
- Distinguish **valid changes under updated standards** from **business regressions**.
- Review upstream release notes before adjusting tests to pass.

Do not alter test expectations just to make them PASS without evaluating the impact of the change.

## 17. Inventorying Native Libraries, JNI, FFM, and Machine Architecture

A native dependency has multiple dimensions that a Maven coordinate alone does not fully describe:

| Field to Record | Example Content |
|---|---|
| Java wrapper artifact | Name/version of the Java library if any |
| Native binary | `.so`, `.dylib`, `.dll` files |
| Download source | Package, container, vendor release |
| OS/architecture | Linux x64/ARM64, Windows x64, macOS ARM64, etc. |
| ABI / libc | glibc/musl or actual runtime requirements |
| Loading mechanism | JNI, JNA, FFM, `System.loadLibrary` |
| Native permission | Which module requires native access |
| Runtime test | Library loads, API calls succeed, safe shutdown |
| Ownership | Who releases and updates the native binary |

A Java wrapper claiming "Java 27 support" **does not mean** every bundled native binary supports your production OS/CPU.

### 17.1. Context on FFM and JNI

- **FFM API** is the current standard API, finalized in Java 22; uses components in `java.lang.foreign`.
- **JNI** remains supported, though native operations must adhere to modern JDK permission mechanisms.
- Native code can crash the JVM or corrupt memory if pointers/ABIs are mismatched.
- When upgrading the JDK, check native access warnings, callbacks, direct buffers, library loading, and cleanup.

Do not propose rewriting all JNI to FFM just to upgrade to Java 27 when existing JNI code is still supported and verified. Changing binding technologies is **a separate project** requiring its own cost/risk assessment.

## 18. Inventorying CI/CD, Containers, Runtime Images, and Deployment Environments

A successful system upgrade must flow from source to production artifact.

~~~text
Source → Build image/runner → Compile & Test → Artifact
                                    |
                                    v
                              Docker/OCI image
                                    |
                          Staging → Canary → Prod
                                    |
                              Actual JDK runtime
~~~

### 18.1. Items to Record in the Catalog

- GitHub Actions, GitLab CI, Jenkins, Azure Pipelines, or the actual CI system.
- Runner OS/architecture/JDK provisioning.
- Maven/Gradle wrapper version and build cache.
- Multi-stage Dockerfile: JDK in the **build stage** and JRE/JDK in the **runtime stage**.
- Artifact repository, container registry, and image digest.
- Docker/Kubernetes manifests, Helm values, entrypoint/startup flags.
- `jlink` runtime image, `jpackage` app image, or native executable if present.
- APM JVM agents, monitoring sidecars, or startup scripts.
- SBOM/CVE/signature scanners for dependencies and images.
- Batch tasks and scheduled jobs outside the main HTTP deployment path.

### 18.2. Multi-Stage Dockerfiles May Use Two Different Java Versions

~~~dockerfile
# Structural illustration, NOT a ready-to-build Dockerfile:
FROM <trusted-jdk-27-build-image> AS build
# ... build artifact here ...

FROM <trusted-jdk-27-runtime-image>
# ... copy the exact artifact and runtime configuration ...
~~~

Bracketed strings are placeholders, not real image names. When deploying, use a trusted vendor image with Java 27, matching version/architecture, and **pin the digest** if reproducible builds are needed. Do not rely solely on mutable tags.

### 18.3. Application Runtime Differs from Tool Runtime

A CI pipeline may use JDK 27 to build while running an SBOM generation tool on another JDK; this is not necessarily wrong. What matters is knowing **which tool runs on which JDK** and whether the tool supports the input's runtime/bytecode.

If the container image omits `javac`, `jdeps`, or `jcmd`, do not force scanning inside the production runtime. Perform static analysis and diagnostics in an appropriate build/test environment, keeping the production runtime minimal.

## 19. SBOMs, Lockfiles, and Catalog Completeness

A **Software Bill of Materials (SBOM)** lists software components, versions, and dependency relationships of an artifact. An SBOM is a strong input for the catalog, but **it alone is not enough** to prove Java 27 compatibility.

Distinguish between:

- **Declared dependencies:** dependencies declared in source/build files.
- **Resolved dependencies:** actual artifacts selected after BOM/constraints/conflict resolution.
- **Packaged dependencies:** libraries actually embedded inside the JAR/image.
- **Loaded dependencies:** code actually loaded at runtime, which may also include plugins/agents/native binaries.
- **Transitive dependencies:** dependencies pulled in from other dependencies.

A build-generated SBOM may omit dynamically loaded resources or system libraries. Conversely, an image SBOM may contain OS packages unrelated to Java bytecode that are nonetheless critical for native bindings.

### 19.1. Locking and Tracing Artifacts

A good catalog ties entries to:

- GAV coordinates (Maven) or corresponding module/variant (Gradle).
- Exact version or hash/digest.
- Repository/registry and download source.
- License/maintenance status when needed.
- Checksum or signature policy.
- Direct/transitive relationships and which component pulled the dependency in.

Do not write simply "library X version latest": `latest` cannot produce a reproducible build.

## 20. Sample Schema for a Compatibility Catalog

The catalog can be stored as a spreadsheet, CSV, YAML, issue tracker, or table in a documentation repository. No single format is mandatory, but it must have identifying keys and verification evidence.

| Field | Meaning |
|---|---|
| `component_id` | Stable, unique ID for the inventory item |
| `service` | Service/module using it |
| `category` | JDK, dependency, framework, plugin, test, agent, native, etc. |
| `coordinates` | Maven GAV, image digest, tool name, or native binary |
| `scope` | compile/runtime/test/build/CI/production |
| `current_version` | Resolved/currently running version |
| `target_version` | Planned version after upgrade |
| `jdk_context` | Build JDK, test JDK, runtime JDK, or combination |
| `platform` | OS/architecture if applicable |
| `dependency_path` | Why the component is present |
| `compatibility_claim` | Vendor supported / limited / unknown |
| `evidence_uri` | Release note / compatibility matrix / test ticket |
| `evidence_checked_at` | Date the evidence was checked |
| `local_test_result` | Not run / PASS / FAIL with run ID |
| `risk` | Severity/impact level |
| `status` | Processing status |
| `owner` | Responsible person/team |
| `next_action` | Next action and completion criteria |
| `deadline` | Target date |
| `notes` | Limitations, assumptions, blockers |

### 20.1. CSV Example of the Schema

~~~csv
component_id,service,category,coordinates,scope,current_version,target_version,jdk_context,platform,status,owner,evidence_uri
jdk-runtime,billing-service,JDK,<runtime-image-digest>,production,<verify>,27,runtime,linux-amd64,NEEDS_TEST,platform-team,<release-note-link>
build-gradle,billing-service,build-tool,Gradle-wrapper,build,<verify>,9.8.0,daemon,linux-amd64,NEEDS_TEST,build-team,https://docs.gradle.org/current/userguide/compatibility.html
web-framework,billing-service,framework,<artifact-coordinate>,runtime,<verify>,<approved-version>,runtime,linux-amd64,UNKNOWN,service-team,<vendor-matrix-link>
bytecode-agent,billing-service,agent,<agent-coordinate>,runtime,<verify>,<approved-version>,runtime,linux-amd64,UNKNOWN,observability-team,<agent-release-note>
~~~

**This is illustrative data, not the scan result of a real project.** Bracketed values are placeholders to be replaced after real observation. Specifically, Gradle 9.8.0 is a confirmed milestone supporting Java 27, yet the sample project remains `NEEDS_TEST` until testing actually runs.

### 20.2. A Single Component May Have Multiple Records

If a library with the same coordinates is used by two services with different runtimes, scopes, or owners, two records linked to the same base `component_id` may be needed. Each record must clearly state **which environment is being evaluated**.

Do not merge a runtime `javaagent` and a test dependency onto the same row if they have different compatibility requirements.

## 21. Support Evidence and Source Quality

Not all information carries the same evidentiary value.

| Evidence | Value | Limitations |
|---|---|---|
| Official vendor compatibility matrix | Strong for vendor-committed support scope | May be limited by version/OS |
| Release notes for the exact version | Confirms changes and upgrade requirements | Does not guarantee every scenario |
| Official migration guide | Shows upgrade path and risks | Must be checked against actual configuration |
| Upstream project's CI results on JDK 27 | Supplemental test data | May not cover your workload |
| Internal tests on Java 27 | Strong for the tested configuration | Not itself a vendor support statement |
| Community issues/forums | Hints at root causes and workarounds | Not official confirmation |
| Latest dependency on a registry | Shows a version exists | **Does not prove JDK 27 support** |

### 21.1. Citation Rules in the Catalog

Each row should record **URL + check date + the version referenced by the documentation**. For example, "Gradle supports Java 27" must specify the **Gradle 9.8.0 and above** milestone, rather than pointing to a generic homepage while omitting version limits.

If vendor docs only state "Java 21+" without confirming Java 27 in a compatibility matrix, depending on project policy you may mark `UNDER_TEST` rather than `SUPPORTED_CONFIRMED`. Do not infer that a plus sign always means every future major version has been tested.

### 21.2. Public Information vs. Your Deployment Information

Release notes are public evidence; test logs are internal evidence. A good catalog links both without placing tokens, paths containing secrets, sensitive environment variable contents, or proprietary data into broadly shared documents.

## 22. Workflow Statuses: Separating Support Claims from Test Results

A simple status workflow can be used:

~~~text
DISCOVERED
    |
    v
VERSION_IDENTIFIED
    |
    +--> SUPPORTED_BY_VENDOR
    |          |
    |          v
    |       NEEDS_TEST
    |          |
    |     +----+-----+
    |     |          |
    |    PASS       FAIL
    |     |          |
    |     v          v
    |  VERIFIED    BLOCKED
    |
    +--> UNKNOWN / UNSUPPORTED
               |
        investigate/update/replace
               |
               v
            NEEDS_TEST
~~~

The statuses above **are not enums provided by the JDK**; they are project management suggestions.

Maintain **two separate fields**:

- `vendor_support_status`: confirmed / unconfirmed / unknown.
- `local_test_status`: not run / PASS / FAIL / BLOCKED.

This prevents a passing internal test from being misinterpreted as official vendor support, or a vendor claim from causing tests to be skipped.

### 22.1. Risk Levels

| Level | Example Criteria | Action |
|---|---|---|
| P0 — Blocker | App fails to build/start; data corruption/security; no workaround | Block rollout |
| P1 — High | Core framework/DB driver/agent/native unknown or critical test failure | Assign owner and fix plan before production |
| P2 — Medium | Auxiliary build/test tool, bounded risk with workaround | Verify and track before gate |
| P3 — Low | Lint/warning with no release impact based on evidenced assessment | Log and schedule appropriately |

Prioritization is not based solely on dependency count. **A single runtime agent can carry higher risk than hundreds of already verified utility libraries.**

## 23. Multi-Layered Inventory Collection Process

Follow this order to reduce omissions:

1. **Lock the baseline:** application version, current JDK, vendor, build ID, deployment topology.
2. **Scope services/modules:** which Java processes fall within the upgrade scope?
3. **Identify the build system:** Maven/Gradle wrappers, toolchains, plugins, and profiles.
4. **Export the dependency graph:** direct, transitive, runtime/test/build.
5. **Record frameworks/BOMs:** resolved versions and exact support branches.
6. **Record code generation/bytecode:** processors, language compilers, mocking/coverage/agents.
7. **Record native integration:** JNI/FFM/JNA, binaries, OS/CPU/ABI.
8. **Record CI/CD/containers:** build/runtime images, manifests, JDK flags, sidecars.
9. **Scan JDK internals/deprecations:** `jdeps`, `jdeprscan`, and release notes.
10. **Cross-check vendor evidence:** support matrix of each component.
11. **Create a test matrix:** compile, unit, integration, startup, performance/security.
12. **Assign owners/actions:** never leave items `UNKNOWN` permanently.
13. **Execute trials, attach run IDs/logs:** update status based on evidence.
14. **Lock the catalog to the build artifact:** include revision/digest for traceability.

### 23.1. Do Not Rely Solely on a Single Scan Tool

A dependency report tool typically cannot see:

- Image OS packages.
- Java agents added via `JAVA_TOOL_OPTIONS`.
- Native libraries loaded at runtime.
- Plugins loaded from a path or URL.
- JVM startup flags from Kubernetes manifests.
- Standalone tools installed by CI jobs outside build files.
- Other JDKs used to run separate test suites.

Therefore, the catalog must combine **static graphs, runtime observation, deployment manifests, and owner confirmation**.
## 24. Practical Example: Cataloging a Hypothetical System

Suppose an application **`orders-api`** currently runs Java 21 and is preparing to test Java 27. The system has:

- A JVM web service packaged as an OCI container.
- A Maven build, a web/ORM framework, and a JDBC driver.
- JSON, logging, and HTTP client libraries.
- An annotation processor and a coverage agent.
- Integration tests using a database container.
- An APM Java agent in production.
- A batch job using the same application libraries.

This is a **hypothetical scenario**; unconfirmed coordinates and versions must be gathered from a real project, not fabricated.

### 24.1. Initial Item List

| ID | Category | Current Version | Target/Condition | Required Evidence | Status |
|---|---|---|---|---|---|
| JDK-CI | JDK build | Check runner | JDK 27 | `mvn --version` log, JDK vendor/build | DISCOVERED |
| JDK-APP | JDK runtime | Example Java 21 | Java 27 | Image digest, startup log | DISCOVERED |
| MVN-CORE | Build tool | Check wrapper | Version running on JDK 27 | Release notes + build test | UNKNOWN |
| MVN-COMPILER | Build plugin | Pull from effective POM | `--release` per target | Plugin support + compile log | UNKNOWN |
| WEB-FW | Framework | Pull resolved version | Vendor-confirmed version | Compatibility matrix | UNKNOWN |
| ORM | Persistence | Pull resolved version | Java 27 compatible | Release notes + DB test | UNKNOWN |
| JDBC | Database driver | Pull resolved version | Supported driver | Vendor matrix + connection test | UNKNOWN |
| JSON | Library | Pull resolved version | Same schema | Tests + release notes | UNKNOWN |
| APT | Annotation processor | Pull processor version | Compile JDK 27 | Compile/generated-code test | UNKNOWN |
| COV | Coverage agent | Pull agent version | Class-file major 71 | Agent release + coverage test | UNKNOWN |
| APM | Runtime agent | Pull agent version | JDK 27 runtime | Vendor support + startup/telemetry | UNKNOWN |
| DB-TEST | Integration test | Check runner/container | Java 27 test path | CI log + DB integration | UNKNOWN |
| BATCH | Batch runtime | Check image/job | Java 27 | Job execution + schedule | UNKNOWN |

Do not mark a framework or driver as "Java 27 compatible" without verifying its version. **An accurate `UNKNOWN` status is more useful than a fabricated `PASS`.**

### 24.2. Attaching Dependency Provenance

Suppose a bytecode library is not declared directly but pulled in by the framework. The catalog must include the path:

~~~text
orders-api
  └── web-framework-starter (direct)
        └── runtime-proxy-library (transitive)
              └── bytecode-library (transitive)
~~~

The tree above only illustrates relationships; it does not represent a real framework stack. When opening a remediation ticket, note that the final version may be managed by a BOM and the **starter/framework owner** must inspect it before overriding the bytecode library.

### 24.3. Dividing Ownership

| Owner | Responsibilities |
|---|---|
| Platform/runtime team | JDK distributions, container runtime, JVM flags |
| Build/Developer Experience | Maven/Gradle wrapper, compiler, CI runners |
| Application team | Framework, app libraries, source compatibility |
| Test/QA team | Test frameworks, coverage, integration matrix |
| Observability team | APM/monitoring/profiler agents |
| Security team | JDK security changes, dependency vulnerabilities, TLS |
| Operations/SRE | Deploy pipeline, rollout, canary, rollback, dashboards |
| Vendor/license owner if any | Support policy of runtime/commercial dependencies |

This is a reference division of duties. In small projects, one person may hold multiple roles; **each item still needs one ultimately accountable owner**.

## 25. Verifying Evidence on Exact Versions, Not Just Product Names

### 25.1. Examples of Milestones That Can Be Recorded Immediately

According to official documentation published in September 2026:

- **JDK 27:** has release notes and a migration guide corresponding to the 15/09/2026 release.
- **Gradle:** starting from **9.8.0**, supports Java 27 for the **Gradle daemon and Java toolchains** per the compatibility matrix and release notes.
- **Maven Compiler Plugin:** supports configuring `--release` to restrict language, bytecode, and APIs to a compiler-supported Java release.

These are **evidence about the stated products or capabilities**, not proof that a specific project uses the exact version or passes tests.

### 25.2. Examples of Insufficient Evidence

The following claims **are insufficient** without specific verification:

- "Every Spring Boot version runs on Java 27."
- "The project's current Lombok version definitely works because the app built on Java 21."
- "All versions of Mockito/JaCoCo/ASM understand bytecode version 71."
- "Every Gradle plugin will work because the Gradle daemon supports Java 27."
- "A native binary for Linux x64 will definitely run on Linux ARM64."
- "The build passed, so the production Java agent is also compatible."

Mark `UNKNOWN`, attach the vendor matrix, and test the exact combination instead of guessing a version number.

## 26. Minimum Compatibility Test Matrix

Distinguish two axes:

1. **JDK running the application:** baseline and Java 27.
2. **Artifact/build target:** current version and planned post-upgrade version.

A reference experiment matrix:

| Experiment | Build JDK / target | Runtime | Goal |
|---|---|---|---|
| Baseline | Current configuration | Current JDK | Establish control metrics |
| Runtime-only | Old artifact, no rebuild | **JDK 27** | Detect runtime startup/behavior issues |
| Rebuild, old target | **JDK 27 / old `--release`** | Old JDK and/or JDK 27 | Verify compiler/toolchain while keeping binary target |
| Rebuild, target 27 | **JDK 27 / `--release 27`** | **JDK 27** | Verify new code and bytecode target |
| CI integration | Managed build | **JDK 27** | Verify DB, queue, HTTP, TLS, agents |
| Staging/canary | Target image/digest | **JDK 27** | Confirm rollout/metrics/rollback |

**Do not run a major-71 artifact on JDK 21** and log `FAIL` as an unexpected bug to fix: that is a predictable bytecode compatibility boundary.

### 26.1. You Do Not Need to Switch the Target to 27 Immediately

If the goal is to verify production running on a Java 27 runtime while retaining Java 21 support for certain clients or other environments, you can temporarily **keep `--release 21`**. However:

- The JDK 27 compiler may surface new errors.
- Dependency JARs may have higher class targets.
- Runtime behavior can still differ.
- Do not use APIs introduced only in Java 27 if the target must run on Java 21.

Record the **target policy** in the catalog; do not conflate upgrading the runtime with raising the language level.

## 27. Verification Suite Before Declaring "READY"

| Gate | Evidence | If Not Met |
|---|---|---|
| G1 — Complete inventory | List of JDKs, direct/transitive libraries, frameworks, build/test/agent/native | Do not start rollout |
| G2 — Vendor support | Versions and support matrix links for critical components | Investigate, change version, or accept risk with approval |
| G3 — Build | Reproducible build on the selected toolchain | Fix compiler/plugin/processor |
| G4 — Unit tests | Test suite actually runs on JDK 27 | Fix behavior or dependency |
| G5 — Integration tests | Equivalent database, HTTP, queue, external services | Analyze protocol/driver/framework |
| G6 — Runtime startup | App, agents, and native libs start up and shut down cleanly | Block rollout |
| G7 — Security | TLS, certs, auth, data/permission behavior | Block rollout if critical risk |
| G8 — Operational | Logs, metrics, traces, health probes, container rollout | Block rollout if observability is missing |
| G9 — Performance | Latency/throughput/GC/CPU within acceptable thresholds | Investigate regression |
| G10 — Recovery | Rollback/restore tested in an appropriate environment | Hold broad rollout |

Gates require **owner, run ID, test date, commit, JDK build, and artifact digest**. Do not rely solely on a `PASS` checkbox with no logs or context.

### 27.1. A Successful Startup Is Not Enough

An application may start up yet fail when:

- A request hits a rare serialization code path.
- A driver handles timestamps or timezones.
- Proxies/mocking generate bytecode dynamically.
- A Java agent instruments a class when the first endpoint is called.
- A native library is lazy-loaded in a batch job.
- A TLS handshake occurs with a partner using a specific algorithm/protocol.

Therefore, tests must reflect **actually critical product paths**, not only the health endpoint.

## 28. Reversible Phased Upgrade Strategy

A sound plan can be divided into:

1. **Survey:** inspect runtime/build metadata and the dependency graph; build the catalog.
2. **Clear obvious risks:** upgrade components already identified as lacking JDK 27 support.
3. **Runtime trial:** test running the current artifact on Java 27 in a test environment.
4. **Build/toolchain trial:** configure compiler/test JDKs, keeping or raising the target as decided.
5. **Full testing:** unit, integration, security, performance, and operational tests.
6. **Staging:** target image with a specific digest, comparing metrics against baseline.
7. **Canary:** limited rollout with defined criteria and alerts.
8. **Expand:** gradual rollout as gates pass.
9. **Post-deployment monitoring:** incidents, memory, GC, latency, errors, agents/telemetry.
10. **Closure:** update the catalog, archive evidence, and finalize new operational runbooks.

**The essence of this lesson is building the catalog to support those steps**, not performing automated deployment.

### 28.1. The Rollback Plan Must Be Documented from the Start

When upgrading the JDK, rollback may mean reverting to the old image; however, if database schemas, protocols, or serialization formats change at the same time, simply rolling back the image **may not suffice**.

Inventory dependencies with **one-way migrations** and decide whether to decouple them from the JDK upgrade.

## 29. Automating Catalog Maintenance

A catalog written manually once will quickly become stale as the dependency graph, container images, or CI workflows evolve.

Appropriate automation capabilities:

- Export the dependency tree or SBOM on every significant build.
- Tie a **commit SHA/build ID** to each catalog snapshot.
- Diff **resolved** versions between two builds.
- Alert when a new library/agent appears without an owner.
- Cross-check image digests and JDK versions from the artifact/deploy pipeline.
- Link CI test runs to components/statuses.
- Monitor upstream release notes for critical blockers.
- Periodically re-verify vendor evidence when support matrices change.

### 29.1. Do Not Automatically Flip UNKNOWN to PASS

A script can detect that a newer library version exists, but **it cannot infer Java 27 support from a version number** without corresponding rules and evidence sources.

Automation should:

- Flag `NEEDS_REVIEW` when a dependency changes.
- Deterministically update hashes/coordinates/versions.
- Let owners evaluate compatibility claims.
- Mark local tests `PASS` only with valid test results.
- Never overwrite manual risk decisions without an audit trail.

### 29.2. Pipeline Rule When Encountering a New Component

~~~text
Dependency graph changes
           |
           v
Artifact not yet in inventory?
      |                  |
     Yes                 No
      |                  |
      v                  v
DISCOVERED         Update version/evidence
      |                  |
      +--------+---------+
               |
        Await owner review
               |
         Test on JDK 27
               |
     PASS / FAIL / BLOCKED
~~~

This rule prevents newly introduced dependencies from becoming silent changes right before production.

## 30. Common Inventory Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Recording only JDK name "27" | Unknown vendor/patch/build | Record full runtime fingerprint |
| Reading only `pom.xml` | Misses BOMs and transitive versions | Export resolved dependency tree |
| Reading only `build.gradle` | Misses constraints and variants | Use `dependencies`/`dependencyInsight` |
| Not checking the test JDK | Unit tests may still run on an old JVM | Record JVM of the test process |
| Checking only core framework | Starters/processors/agents remain outdated | Audit the entire ecosystem |
| Assuming Gradle 9.8 solves all plugins | Third-party plugins may lack support | Check vendor matrix per plugin |
| Forgetting annotation processors | Compiler fails before building the app | Record processors/versions |
| Forgetting coverage/agents | Test or prod fails class instrumentation | Test agents on JDK 27 |
| Not scanning native binaries | Crashes or `UnsatisfiedLinkError` on other OS/CPU | Record every binary/ABI |
| Overusing `--add-opens` | Masks incompatible dependencies | Update libraries and log temporary exceptions |
| Confusing bytecode target with runtime | `UnsupportedClassVersionError` | Check `--release` and test JVM |
| Ignoring multi-release JARs | Analyzes the wrong executed classes | Check metadata and `jdeps --multi-release` |
| Running only smoke tests | Misses critical code paths | Unit/integration/e2e/operational gates |
| Marking PASS because vendor claims support | Misses project configuration errors | Record vendor claim and local test separately |
| Marking PASS because internal tests run | Unknown vendor support policy | Attach support matrix |
| Omitting evidence timestamps | Catalog becomes outdated without notice | Record check date/link/release |
| Upgrading every library to latest | Version conflicts, BOM mismatches | Plan upgrades with evidence |
| Forgetting container digests | Builds/deploys not reproducible | Pin and log image digests |
| No rollback designed | Unable to revert when failures occur | Test rollback before rollout |
| Treating native access warnings as PASS | Risk of rejection under stricter policies | Evaluate and grant explicit permissions |
| No owner assigned | `UNKNOWN` items persist indefinitely | Assign accountable owner |

## 31. Collection Checklist Before Testing Java 27

- [ ] Have all services, workers, batch jobs, and Java processes in scope been listed?
- [ ] Have the baseline JDK and Java 27 target been recorded for every environment?
- [ ] Have the actual JDK vendor/build and OS/architecture been recorded?
- [ ] Have build JDK, compiler toolchain, test JDK, and runtime JDK been distinguished?
- [ ] Have the actual `--release` and class-file version been identified?
- [ ] Is there a dependency graph of **resolved versions**, not just source declarations?
- [ ] Have direct/transitive status and scope/variant/BOM/constraints been recorded?
- [ ] Have framework, application server, ORM, and database driver exact versions been checked?
- [ ] Have compiler plugins, annotation processors, and code generators been checked?
- [ ] Have ASM/Byte Buddy/JaCoCo/Mockito or actual bytecode-generating tools been checked?
- [ ] Have Java agents, profilers, monitoring, and test runners been checked?
- [ ] Have JNI/FFM/JNA/native binaries and OS/CPU/ABI been identified?
- [ ] Have build/runtime images, runner JDKs, and Kubernetes startup flags been checked?
- [ ] Have JDK internal/deprecated APIs been scanned and the migration guide reviewed?
- [ ] Have reflection, native access, TLS, locale/timezone, and serialization been checked?
- [ ] Does every component have an assigned owner and clear status?
- [ ] Are there exact-version support evidence URLs with check dates?
- [ ] Are vendor support claims separated from internal test results?
- [ ] Is there a list of blockers, next actions, and deadlines?
- [ ] Is there a baseline/Java 27 test matrix with run IDs/logs/digests?
- [ ] Are there testable rollout and rollback plans?
- [ ] Is the catalog snapshot linked to a source revision and artifact?
- [ ] Are no versions or frameworks marked "compatible" without evidence?

## 32. Practical Exercises

### Exercise 1: Build a Runtime Fingerprint

On a Java application you control, record:

~~~shell
java --version
javac -version
~~~

If using Maven, also record:

~~~shell
mvn --version
mvn dependency:tree
~~~

If using Gradle, record:

~~~shell
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
~~~

**Requirement:** explain the differences among the shell JDK, build daemon, compiler toolchain, test JVM, and runtime image. Do not modify build files if the current goal is solely baseline collection.

### Exercise 2: Trace a Transitive Dependency

Pick a real bytecode or JSON library present in the dependency graph. Record its version, scope, dependency path, and the version chosen by the BOM/constraints.

**Question:** Why does updating only a direct version in POM/Gradle not necessarily change the resolved version of a transitive dependency?

### Exercise 3: Cross-Check Support Matrices

Select three components in the project: a framework, a compiler/codegen tool, and a runtime agent. Find the official release notes or compatibility matrix for each component.

**Requirement:** distinguish `SUPPORTED_BY_VENDOR`, `UNKNOWN`, and `UNSUPPORTED` using exact evidence; do not use the mere existence of a newer version as proof.

### Exercise 4: Test Three JDK/Bytecode Modes

Test in sequence:

1. Baseline artifact on the current runtime.
2. Baseline artifact on Java 27.
3. Recompile on Java 27 with the project-approved target and run tests.

**Question:** Which experiment separates runtime errors from source/compile errors? Why can major version 71 not run on a Java 21 runtime?

### Exercise 5: Categorize Risks

Create a 10-item table. Include at least: JDK runtime, framework, JDBC driver, annotation processor, coverage agent, APM agent, container image, and native binary if any.

Assign owner, risk, evidence, and next action to each item. Do not mark `READY` without a matching test run.

### Exercise 6: Conduct a Readiness Review

Write a hypothetical report for a service:

~~~text
Service: <service>
Current JDK: <vendor/build>
Target JDK: <vendor/build 27>
Current bytecode target: <release>
Planned target: <release>
Dependency snapshot: <build-id/SBOM>
Framework/vendor compatibility: <links>
Build/test results: <CI run ids>
Runtime image digest: <digest>
Critical blockers: <list>
Owners: <names/teams>
Rollout gates: <list>
Rollback: <validated procedure>
Decision: READY / NOT_READY / CONDITIONAL
~~~

Use `READY` only when evidence is complete per project standards. If logs or compatibility claims are missing, mark `UNKNOWN`/`NOT_READY` rather than guessing.

## 33. Summary

- Upgrading to Java 27 is **a full toolchain and runtime problem**, not just Java source code.
- The catalog must cover **build JDK, compiler target, test JVM, runtime JDK, direct/transitive dependencies, frameworks, build plugins, codegen, test/agent/native components, and deployment**.
- **Class-file major version 71** is the Java 27 bytecode format; build targets and runtimes must be compatible.
- When compiling for a specific release, prefer **`--release`** to control the target language, bytecode, and Java SE APIs.
- **Gradle 9.8.0** has official confirmation of Java 27 support for the daemon and toolchains; support for third-party Gradle plugins must be verified separately.
- Never assume arbitrary versions of frameworks, compiler plugins, bytecode tools, or native libraries support Java 27.
- Use **`jdeps`, `jdeprscan`, and dependency trees/SBOMs** as inputs, without forgetting reflection, agents, native libraries, flags, and containers.
- An item may be **vendor-supported while internal tests still fail**, or vice versa; keep the two statuses separate.
- A good catalog tracks **owner, risk, evidence URI/date, next action, and test runs** per component.
- Verify **source, binary, behavioral, toolchain, operational, and security compatibility** before rollout.
- Store snapshots by build ID/artifact digest and **design rollback** from the very beginning.
- Every compatibility conclusion must rest on **actual versions and verifiable evidence**, not assumptions.

## 34. Official References

### Java 27 and Inspection Tools

- [Oracle JDK Migration Guide — Release 27](https://docs.oracle.com/en/java/javase/27/migrate/index.html)
- [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html)
- [Oracle JDK 27 Release Notes — 15 September 2026](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Oracle JDK 27 — jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html)
- [Oracle JDK 27 — jdeprscan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html)
- [Oracle JDK 27 — javap](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html)
- [Java SE 27 — ClassFile API and major version 71](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)

### Build Tools and Dependency Management

- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html)
- [Gradle 9.8.0 Release Notes — Support for Java 27](https://docs.gradle.org/9.8.0/release-notes.html)
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html)
- [Apache Maven — Compiler Plugin: Setting --release](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/set-compiler-release.html)
- [Apache Maven — Dependency Plugin: dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven — Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/)
- [CycloneDX — SBOM Specification](https://cyclonedx.org/specification/)

### How to Apply These References

These links are **starting points for verification**. For Spring Boot, Quarkus, Micronaut, Hibernate, Kotlin, Scala, Lombok, Mockito, JaCoCo, APM, and other products, locate the release notes and compatibility matrix **for the exact version used by your project**. No static general table can replace version-specific evidence across the entire Java ecosystem.
