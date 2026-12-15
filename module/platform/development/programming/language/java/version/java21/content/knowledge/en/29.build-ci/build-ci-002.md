# Synchronizing Compile, Test, Integration Test, and Packaging on Java 21

A reliable Java 21 pipeline needs to target the same Java level across the entire lifecycle: compiling source code, running unit tests, running integration tests, and building the deployable artifact. Setting source or target to 21 alone is not enough; the compiler might use newer APIs, tests might run on a different JVM, and the packaging step might accidentally pull output built by another JDK.

You should standardize on JDK 21 using toolchains or a controlled CI environment, set `--release 21` for the compiler, run tests on Java 21, execute integration tests in a mandatory lifecycle phase, and only package/publish artifacts after all checks pass. This article shows how to synchronize Maven and Gradle setups along with principles applicable to CI.

## 1. Distinguishing Build JDK, Compiler Target, and Runtime

There are three concepts in a pipeline that must be kept separate:

| Component | Role | What to control |
|---|---|---|
| JDK running the build tool | JVM executing Maven/Gradle, plugins, and part of the build logic | JDK version the CI agent uses to launch the build |
| Compiler/toolchain | JDK compiling main and test sources | Java 21-compatible compiler and target API/bytecode |
| Test/deployment runtime | JVM executing unit tests, integration tests, and the application | Actual runtime supporting the class files and APIs used by the application |

All three components can use the same JDK 21, which is the simplest and easiest configuration to control when upgrading to Java 21. Some build tools can run on a newer JDK while using a JDK 21 toolchain to compile or test; in that case, configure it explicitly and confirm that plugins are compatible with the JVM running the build.

In particular, `--release 21` does not select the JVM running Maven/Gradle, does not force tests to run on Java 21, and does not replace a toolchain. It restricts the Java APIs that can be referenced and emits bytecode targeting release 21.

## 2. Why Use `--release 21`?

During compilation, three options are commonly mentioned:

- `--source 21`: restricts the accepted language syntax.
- `--target 21`: generates class files for the Java 21 platform.
- `--release 21`: combines the source level, target class-file version, and the set of Java SE APIs supported in release 21.

For applications released for Java 21, `--release 21` is usually the most appropriate choice. If you only set source and target while the compiler runs on a newer JDK, code can accidentally reference APIs introduced only in a newer release and then fail to run on Java 21.

Example:

~~~bash
javac --release 21 -d out src/com/example/App.java
~~~

The generated class file has major version 65. A Java 21 runtime understands this class file; runtimes older than Java 21 are not guaranteed to run it.

You can inspect the class file:

~~~bash
javap -verbose out/com/example/App.class
~~~

In the output, look for `major version: 65`.

### `--release` does not control every dependency

`--release 21` applies to code compiled by `javac`. It does not guarantee:

- Third-party dependencies have Java 21-compatible bytecode.
- Annotation processors can run on the build JDK.
- Maven/Gradle plugins are compatible with the JDK running the build.
- Tests and integration tests are executed on Java 21.
- The production runtime has all required modules, native libraries, or configurations the application needs.

Therefore, dependencies, plugins, processors, and runtimes must still be verified separately.

## 3. Standardizing the JDK in CI Environments

Each job must explicitly select the JDK before running the build. Do not rely on the default JDK installed on the runner or implicitly configured environment variables.

An environment verification step should print:

~~~bash
java -version
javac -version
~~~

With Maven:

~~~bash
./mvnw --version
~~~

With Gradle:

~~~bash
./gradlew --version
~~~

These outputs confirm the JVM running the build tool. If using a toolchain different from the JVM running the build, also inspect the compiler/test launcher selected by the toolchain.

### Runner rules

1. Install JDK 21 from an organization-approved distribution.
2. Set `JAVA_HOME` and `PATH` to the right JDK before invoking the wrapper.
3. Use the Maven Wrapper or Gradle Wrapper committed to the repository.
4. Do not download an unpinned build tool version on every run.
5. Record the JDK vendor, full version, and build tool version in CI logs.
6. Key dependency caches on the build tool, JDK, and dependency lock/config; do not cache old build outputs across incompatible JDKs or commits.

If the project supports multiple JDKs, have a dedicated job for each target runtime. The main job producing the Java 21 artifact should compile and test against Java 21; compatibility jobs against newer JDKs can run in addition but must not replace the Java 21 job.

## 4. Configuring Maven for Java 21

With Maven, set the release level in shared configuration and pin plugin versions. The example below uses Maven Compiler Plugin and Surefire/Failsafe versions supporting Java 21; update to stable versions approved by your organization and keep versions explicit in the repository.

~~~xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>21</release>
                <encoding>UTF-8</encoding>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.4</version>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.5.4</version>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

The versions in the example are concrete reference points, not necessarily always the latest releases. Projects should manage plugin versions centrally, apply security updates, and verify compatibility before upgrading.

### Compile and unit tests

The Maven Compiler Plugin compiles main sources and test sources according to the release configuration. Surefire runs unit tests in the `test` phase. The test engine, such as JUnit Jupiter, must be declared in the project dependencies; configuring Surefire alone does not add a test framework.

Run:

~~~bash
./mvnw --batch-mode --no-transfer-progress clean test
~~~

This command cleans old output, compiles, and runs unit tests. It does not run Failsafe's integration test goals because the lifecycle stops at the `test` phase.

### Integration tests and verify

Failsafe runs integration tests in the `integration-test` phase and aggregates results in the `verify` phase. Run the lifecycle through `verify`:

~~~bash
./mvnw --batch-mode --no-transfer-progress clean verify
~~~

Do not run `mvn integration-test` by itself as the standard CI command if the workflow also needs the `post-integration-test` phase to clean up services or `verify` for Failsafe to assert results. `verify` executes the preceding phases in the Maven lifecycle, including `compile`, `test`, and `package`.

Note the lifecycle order: Maven creates the JAR/WAR in the `package` phase, before `integration-test`. Failsafe runs integration tests after the artifact has been created and reports final results at `verify`. Therefore, an artifact may exist in the `target` directory even if integration tests failed; CI must only publish the artifact when the entire `verify` command succeeds.

By naming convention, unit tests typically use the `Test` suffix, while integration tests can use `IT`, `ITCase`, or appropriate include/exclude configuration in Failsafe. What matters is that both groups are clearly separated and CI actually runs both.

### Maven Toolchains

If the build process runs on a different JDK but must use a JDK 21 compiler or test runner, configure Maven Toolchains and declare JDK 21 in the build environment's toolchain file. Do not commit absolute developer machine JDK paths into the repository. CI must provide the JDK at the expected location and confirm Maven selected that toolchain.

If there is no requirement to run Maven on a different JDK, the simplest approach is to run the Maven Wrapper itself with JDK 21 in CI and confirm via `./mvnw --version`.

## 5. Configuring the Gradle Java Toolchain

With Gradle, use the Java toolchain to select the JDK for compilation and testing. At the same time, set `options.release` to constrain the API and bytecode to Java 21.

Kotlin DSL example in `build.gradle.kts`:

~~~kotlin
import org.gradle.language.base.plugins.LifecycleBasePlugin

plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
    options.encoding = "UTF-8"
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
~~~

The Java toolchain lets Gradle choose JDK 21 for the compiler and test launcher. `options.release.set(21)` keeps the target API/bytecode explicit even if the build configuration changes later.

The Gradle Wrapper must use a supported version compatible with the JDK running Gradle. Gradle 8.5 and later support running Gradle on JDK 21; Java 21 toolchains are supported starting in Gradle 8.4. These are minimum support milestones, not a recommendation to keep the build tool on an old version. Upgrade the wrapper to a current stable release tested by the project.

### Separating integration tests with a source set

If the project needs a dedicated source set for integration tests, you can create a task and wire it into the `check` lifecycle:

~~~kotlin
val integrationTestSourceSet = sourceSets.create("integrationTest") {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += sourceSets.main.get().output
}

configurations[integrationTestSourceSet.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())
configurations[integrationTestSourceSet.runtimeOnlyConfigurationName]
    .extendsFrom(configurations.testRuntimeOnly.get())

val integrationTest by tasks.registering(Test::class) {
    description = "Runs integration tests."
    group = LifecycleBasePlugin.VERIFICATION_GROUP
    dependsOn(integrationTestSourceSet.classesTaskName)
    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath
    shouldRunAfter(tasks.test)
    useJUnitPlatform()
}

tasks.named("check") {
    dependsOn(integrationTest)
}
~~~

This source set creates separate compile/runtime configurations and inherits the required test dependencies. You can add Testcontainers, drivers, or fixtures specific to integration tests without pulling those dependencies into the production runtime.

With Gradle, `check` runs unit tests and verification tasks attached to it. `build` includes `check` and `assemble`, so it is usually the appropriate lifecycle for CI to both verify and package.

## 6. Separating Unit Tests and Integration Tests

Unit tests and integration tests have different goals, costs, and dependencies:

| Criterion | Unit test | Integration test |
|---|---|---|
| Scope | A single class or small unit | Multiple real components working together |
| External dependencies | Usually uses fakes/mocks | May use real databases, brokers, HTTP services, or filesystems |
| Duration | Fast, run frequently | Slower, requires environment startup and teardown |
| Stability | Must be independent, deterministic | Requires controlling readiness, timeouts, ports, and data |
| Place in CI | Every commit/PR | Every PR or pipeline per project policy |

Unit tests should verify logic, edge cases, and error handling without starting external infrastructure. Integration tests verify real communication between components, runtime configuration, schemas, and dependency behavior.

### Configuring the integration environment

When integration tests require a database or message broker:

- Use an ephemeral instance, container, or dedicated service for the job.
- Pin dependency images/versions for reproducible results.
- Wait for health checks/readiness before running tests.
- Create a dedicated database/schema or topic per job; avoid sharing data across pipelines.
- Set timeouts on connections and operations so tests do not hang indefinitely.
- Clean up resources in teardown/finally, even when tests fail.
- Never use production credentials in CI.

If using Testcontainers, confirm a Docker/container runtime is available on the runner and that the Testcontainers version is compatible with JDK 21. If the runner does not support containers, use CI-provided service containers or a dedicated integration environment.

### Avoid order-dependent integration tests

Tests should create their own required data and clean up afterward. Do not let test B pass only after test A has created a record. When running in parallel, use separate schemas/databases/namespaces or key data per test to avoid race conditions.

## 7. Ensuring Integration Tests Run on the Right Java 21

A common mistake is compiling with Java 21 while forked tests run on a different JDK. This can prevent tests from catching Java 21 runtime bugs or cause CI to pass on a newer JDK while production runs Java 21.

Verify:

1. The JVM running Maven/Gradle.
2. The JDK selected by the toolchain for compilation.
3. The JVM launcher used by Surefire/Failsafe or Gradle `Test`.
4. The JVM running the application in integration tests, if tests launch a separate process/container.
5. The actual JVM of the deployment image or environment.

With Maven, if CI already launches the Maven Wrapper with JDK 21, Surefire and Failsafe normally use that JVM unless configured with a different toolchain or fork settings. With Gradle, the toolchain configured in the Java plugin is used for compile and test tasks.

If integration tests launch the application via a Docker image, inspect the runtime base image and run smoke tests on that exact image. Testing on the runner's JVM does not prove the production image also uses the right Java.

## 8. Packaging the Artifact After Verification

Java artifacts are typically JARs or WARs. The packaging step must use outputs from the same build; avoid running a separate build command after tests with a different JDK or different dependencies. With Maven, `package` happens before `integration-test` in the lifecycle; with Gradle, `assemble` and verification can be scheduled independently. In both cases, CI must only publish the artifact when every mandatory check succeeds.

With Maven:

~~~bash
./mvnw --batch-mode --no-transfer-progress clean verify
~~~

The JAR is typically created in `target/`. With Gradle:

~~~bash
./gradlew --no-daemon clean build
~~~

The JAR is typically created in `build/libs/`.

### Inspecting the artifact

After packaging, verify:

- The artifact name, version, and type match the release.
- The manifest contains required attributes, such as `Main-Class` when building an executable JAR.
- Target class files have major version 65 if the artifact is compiled for Java 21.
- Runtime dependencies are packaged or supplied according to the deployment strategy.
- No test reports, temporary files, private keys, passwords, or secrets are inside the artifact.
- A smoke test can launch the artifact with Java 21 in a production-equivalent environment.

You can inspect JAR contents:

~~~bash
jar --list --file target/application.jar
javap -verbose -classpath target/application.jar com.example.Application
~~~

Replace the path and class name to match the actual artifact. For Gradle applications, change the path to the file in `build/libs/`.

### Test classpath is not necessarily the packaged artifact

Default integration tests may run against the test classpath containing class outputs and dependencies, rather than launching the final JAR/WAR file itself. If your goal is to confirm the packaged artifact is runnable, add a dedicated smoke test: launch the packaged JAR/container, wait for the health endpoint or verify primary behavior, and then stop the process.

## 9. Synchronizing Packaging and Runtime Configuration

Compiling properly for Java 21 is not enough if the runtime image is missing necessary components. Synchronize:

- JDK/JRE runtime version and vendor per policy.
- Base image and OS libraries.
- JVM flags, system properties, and environment variables.
- Required modules if using a custom runtime image.
- Native libraries and CPU architecture.
- Timezone, locale, encoding, and certificate trust store.
- Configuration files mounted at deploy time, without embedding secrets in the JAR.

If building a custom runtime image with `jlink`, verify the module closure and run integration/smoke tests on the generated image. `jlink` only packages runtime modules; it does not automatically ensure every native dependency or OS configuration is present.

Do not assume an artifact will run on every JDK just because the class file version is 65. The application may also depend on specific APIs, modules, providers, native code, or runtime behaviors.

## 10. Reproducible Builds and Dependency Management

To ensure two builds from the same source produce nearly identical outputs:

- Use a wrapper and pin the build tool version.
- Lock dependency versions; avoid dynamic versions like `latest` or uncontrolled ranges.
- Manage plugin versions explicitly.
- Use dependency locking or dependency management appropriate to your build tool.
- Set encoding and locale consistently.
- Configure archive timestamps/file ordering using your build tool's reproducible build support.
- Avoid putting build time, hostnames, secrets, or random environment data into artifacts unless required.

Maven supports the `project.build.outputTimestamp` property to standardize archive timestamps:

~~~xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~

The value should be fixed according to the project's build policy; do not substitute the build execution time. With Gradle, check the archive task configuration and dependency locking for the Gradle version in use.

Reproducible builds help verify artifacts, compare results between CI and developer machines, and reduce unnecessary differences across releases.

## 11. Reference CI Pipeline

A Java 21 pipeline can be structured into the following steps:

~~~text
Checkout source
      |
      v
Select JDK 21 + build wrapper
      |
      v
Print java/javac/build-tool versions
      |
      v
Resolve locked dependencies
      |
      v
Compile main + test sources (--release 21)
      |
      v
Run unit tests
      |
      v
Create package artifact
      |
      v
Start integration dependencies
      |
      v
Run integration tests on Java 21
      |
      v
Smoke test packaged artifact
      |
      v
Publish reports + artifact only if all checks pass
~~~

With Maven, the typical CI command is:

~~~bash
./mvnw --batch-mode --no-transfer-progress clean verify
~~~

With Gradle:

~~~bash
./gradlew --no-daemon clean build
~~~

These commands only guarantee integration tests run if the lifecycle/plugins/tasks are configured properly. CI must archive test reports and fail the job if compilation, unit tests, integration tests, or package/smoke tests fail.

### Build the artifact once, promote the same artifact

Once the pipeline produces a tested artifact, publish that exact artifact to the repository and promote the same digest through staging/production. Do not rebuild separately per environment, as a new build may pick up different dependencies, timestamps, JDKs, or configurations.

If runtime configuration varies by environment, keep configuration external to the artifact and manage it via deployment configuration/secret manager. Record the artifact checksum or digest to trace the exact binary deployed.

## 12. Preview Features and Java 21

Do not enable preview features just to build a standard Java 21 project. Finalized features in Java 21 work directly with `--release 21`, without `--enable-preview`.

If the project intentionally uses a Java 21 preview feature, preview must be enabled both at compile time and at runtime on the exact matching release. Preview class files of one release are not considered compatible artifacts to run on other releases. This increases CI and deployment complexity; only use them when there is an explicit technical decision accepting the lifecycle limits of preview APIs.

For production applications requiring stable upgrade paths, prefer finalized APIs with no preview dependencies.

## 13. Common Configuration Mistakes

| Configuration or action | Problem | Fix |
|---|---|---|
| Setting only `source=21` and `target=21` | Code may reference APIs newer than Java 21 if compiler runs on newer JDK | Use `--release 21` |
| Using only `--release 21` | Does not force test or build-tool JVM to be Java 21 | Configure JDK/toolchain and verify runtime |
| CI uses the runner's default JDK | Builds change when the runner image updates | Install/select JDK 21 explicitly and log versions |
| Running `mvn test` then publishing artifact | Failsafe integration tests may not have run | Use the `mvn verify` lifecycle |
| Running `mvn package` and assuming it is verified | Lifecycle has not run the `verify` phase | Run `mvn verify` |
| Gradle has `integrationTest` task not wired to `check` | `build` may skip integration tests | Wire task to `check` or the CI lifecycle |
| Compiling on Java 21 with an older Docker base image | Runtime cannot load class file version 65 | Use Java 21+ runtime and smoke test the image |
| Tests only run on a newer JDK | May miss Java 21 runtime issues | Run primary tests on Java 21 |
| Rebuilding artifact per environment on deploy | Staging and production binaries are no longer identical | Promote the same artifact/digest |
| Putting secrets in resources or manifest | Secrets are stored inside the artifact and may leak | Inject secrets at runtime from a secret manager |

## 14. Pre-Merge Checklist for a Java 21 Pipeline

- [ ] JDK running the build tool is defined and logged in CI.
- [ ] Maven Wrapper/Gradle Wrapper is committed and version-pinned.
- [ ] Compiler uses `--release 21`.
- [ ] Both main and test sources compile successfully.
- [ ] Unit tests run on Java 21.
- [ ] Integration tests are wired into a mandatory lifecycle phase and run on Java 21.
- [ ] External dependencies are started, readiness-checked, and torn down cleanly.
- [ ] Plugins, annotation processors, and dependencies support the target JDK.
- [ ] Package is published only after `verify`/`check` and smoke tests succeed.
- [ ] Artifact has the right class file version and contains no secrets or test files.
- [ ] Runtime image/deployment uses Java 21+ and is tested.
- [ ] CI archives test reports, build logs, checksums/digests, and artifacts.
- [ ] Staging/production promote the exact tested artifact.

## 15. Summary

To synchronize builds and CI on Java 21, separately control the JDK running the build tool, the compiler/toolchain, and the JVM running tests/deployment. Use `--release 21` to constrain APIs and bytecode, configure toolchains for compilation/testing, separate unit tests from integration tests, and ensure integration tests run in a mandatory CI lifecycle phase.

With Maven, use Surefire for unit tests, Failsafe for integration tests, and run `clean verify`. With Gradle, use the Java toolchain, set `options.release = 21`, attach integration tests to `check`, and run `clean build`. Only publish artifacts after checks succeed; smoke test the packaged JAR or image and promote the same artifact across environments.

## References

- [Java SE 21 — javac](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html) — `--release`, `source`, `target`, and compiler options.
- [Java SE 21 — java launcher](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html) — runtime selection and JVM options.
- [Maven Compiler Plugin — Setting the --release of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html) — configuring release in Maven.
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/) — running unit tests in the Maven lifecycle.
- [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/) — running integration tests and asserting results in the `verify` phase.
- [Maven Toolchains Guide](https://maven.apache.org/guides/mini/guide-using-toolchains.html) — selecting a JDK toolchain independent of the JVM running Maven.
- [Gradle Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — selecting the JDK for compile and test.
- [Gradle Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — source sets, test task, `check`, and build lifecycle.
- [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) — pinning the Gradle version used in CI.
