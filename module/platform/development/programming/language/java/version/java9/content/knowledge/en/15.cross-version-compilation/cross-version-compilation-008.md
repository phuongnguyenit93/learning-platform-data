# Testing on the Target Runtime After Successful Compilation

Successful compilation only confirms that source code can be compiled with the compiler, settings, and libraries present during the build. It does not prove that the program can start and operate properly in the Java environment where it will be deployed. Testing on the target runtime verifies that bytecode, dependent libraries, JVM options, and the execution environment are compatible with where the application actually runs.

The goal of this step is to run **the exact built artifact** using the target runtime, test critical functional flows, and catch errors that appear only when the JVM loads or executes the program.

## 1. Distinguishing Compilation from Execution

Compilation and execution verify two distinct sets of conditions:

| Phase | Primary Component | What Is Checked |
|---|---|---|
| Compilation | JDK compiler, e.g., javac | Syntax, types, API accessibility, and bytecode generation for the selected release |
| Execution | `java` command, JVM, and runtime libraries | Loading, verifying, linking, and executing bytecode; locating libraries; environment configuration and resources |

At runtime, the JVM must load classes, verify bytecode, link references to classes and methods, initialize classes, and only then execute application logic. A program can pass compilation yet fail at any of these stages.

Common causes:

- **Bytecode version mismatch:** the application or a dependency was compiled for a release newer than the runtime supports. The JVM may throw `UnsupportedClassVersionError`.
- **Missing class or dependency:** the classpath, module path, or deployment bundle lacks a required library. Depending on how classes are loaded, the error may be `ClassNotFoundException` or `NoClassDefFoundError`.
- **Incompatible API:** code was compiled against one library version, but at runtime a different version is loaded that lacks a method or field referenced during compilation. Common errors are `NoSuchMethodError` or `NoSuchFieldError`.
- **Environment differences:** configuration, environment variables, file permissions, TLS certificates, DNS, network ports, locale, timezone, or resource limits differ from the build environment.
- **Incompatible native library:** missing OS libraries or wrong CPU architecture, which can cause `UnsatisfiedLinkError`.

Thus, compilation success is a necessary condition; testing on the target runtime confirms runtime compatibility.

## 2. Identifying the Target Runtime

Before testing, explicitly document the environment the application must support:

1. **Java feature release:** e.g., Java 17 or Java 21. This is the primary version aligned across compiler, bytecode, and runtime.
2. **JDK/runtime distribution:** record the vendor and specific update version if the system depends on a particular distribution.
3. **Operating system and architecture:** e.g., Linux x86_64, Linux ARM64, or Windows x64.
4. **Packaging and launch method:** executable JAR, modular application, container image, or custom runtime image.
5. **JVM options and deployment configuration:** memory limits, system properties, environment variables, truststore, timezone, and startup flags.

If the application supports multiple Java releases, build a supported runtime matrix and run tests on each release. A single successful run on a developer machine does not represent every runtime in the matrix.

### Using --release When Compiling

With modern JDK compilers, the **--release** option is the clear way to pick the target release. For example:

~~~bash
javac --release 21 -d out src/RuntimeSmokeTest.java
~~~

This option controls accepted Java language level, generated class-file version, and permitted Java SE APIs for the target release. The compiler must be a version that supports the selected release.

**--release does not run the program.** It also does not guarantee that all third-party libraries, native libraries, reflection, configuration, or external services are compatible with the target runtime. Dependencies must still be verified and tested in the actual execution environment.

## 3. Post-Compilation Testing Workflow

A repeatable workflow should proceed in the following order:

1. **Lock down the target release.** Record the Java version, OS, architecture, and JVM settings the application must support.
2. **Compile for that release.** Use `--release` to govern bytecode and allowed Java SE APIs.
3. **Verify which runtime is actually invoked.** Use the absolute path to the target runtime's `java` executable or an explicit toolchain configuration. Do not rely solely on whichever `java` appears first on `PATH`.
4. **Run a smoke test.** Start the application or a minimal entry point to confirm the JVM can load and execute bytecode.
5. **Run unit and integration tests.** The test process must run on the target runtime; log the runtime version directly inside test logs for verification.
6. **Run the packaged artifact.** Launch the JAR or deployment package with that exact target runtime. Verify configuration, dependencies, and packaged resources together.
7. **Repeat across each supported runtime.** Record Java version, OS, test results, and failure logs for reproducibility.

Keeping the exact same artifact across test runs ensures results reflect the built bytecode. If each release requires its own artifact, label each artifact clearly with its release and test that exact artifact.

## 4. Runtime Smoke Test Example

Create **src/RuntimeSmokeTest.java**:

~~~java
public final class RuntimeSmokeTest {
    public static void main(String[] args) {
        int actual = Runtime.version().feature();
        int expected = Integer.parseInt(
            System.getProperty("expected.java.feature", "21")
        );

        if (actual != expected) {
            throw new IllegalStateException(
                "Expected Java " + expected + " but running on Java " + actual
            );
        }

        System.out.println("Runtime feature: " + actual);
        System.out.println("Smoke test: PASS");
    }
}
~~~

This example reads the running JVM's feature release and compares it against the expected release. It helps catch cases where the `java` command points to the wrong runtime. This is a runtime verification smoke test; it does not replace application business tests.

Suppose **BUILD_JDK_HOME** points to the JDK used for building and **TARGET_JAVA_HOME** points to the Java 21 runtime under test. The build JDK must support `--release 21`.

On Linux or macOS:

~~~bash
mkdir -p out
"$BUILD_JDK_HOME/bin/javac" --release 21 -d out src/RuntimeSmokeTest.java
"$TARGET_JAVA_HOME/bin/java" -version
"$TARGET_JAVA_HOME/bin/java" -Dexpected.java.feature=21 -cp out RuntimeSmokeTest
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
& "$env:BUILD_JDK_HOME/bin/javac.exe" --release 21 -d out src/RuntimeSmokeTest.java
& "$env:TARGET_JAVA_HOME/bin/java.exe" -version
& "$env:TARGET_JAVA_HOME/bin/java.exe" -Dexpected.java.feature=21 -cp out RuntimeSmokeTest
~~~

When run on Java 21, the program's stdout is:

~~~text
Runtime feature: 21
Smoke test: PASS
~~~

The **java -version** command also prints details of the invoked runtime. Exact output depends on the vendor and installed update. If the actual runtime is not Java 21, the smoke test aborts with `IllegalStateException`, reporting both the expected and actual releases.

In real projects, this check can be placed in test setup or startup logging to record the runtime. If product policy permits multiple releases, replace the condition with the published support rule—such as verifying the runtime is no lower than the minimum release—and still run tests on every supported release.

## 5. Testing Actual Artifacts and Dependencies

After the smoke test, run the application the way it is deployed:

- For an executable JAR, use the target runtime's `java` executable to run **java -jar application.jar**.
- For classpath-based applications, verify all required dependencies are on the classpath and the right versions are resolved.
- For modular applications, inspect the module path, module descriptors, and required modules.
- For applications using `ServiceLoader` or reflection, exercise actual class-loading paths and provider configurations.
- For applications using JDBC, messaging, HTTP clients, or external SDKs, run integration tests against service and driver versions matching deployment.

Pay close attention to transitive dependencies. Application source code may be compiled with `--release 21`, yet a bundled library may contain class files requiring a newer runtime. In that case, the application can still fail when the JVM loads that library.

Tools such as **jdeps** assist with static dependency analysis of JARs:

~~~bash
jdeps --multi-release 21 --ignore-missing-deps -summary application.jar
~~~

The output helps identify dependencies on Java packages and modules. Static analysis does not replace launching the application and exercising real execution paths.

## 6. Behavioral Areas to Test

Test scope should closely reflect how the application operates:

- **Startup and class loading:** entry point, classpath/module path, logging setup, dependency injection, and `ServiceLoader`.
- **Core business flows:** critical read, write, data-processing, and error-handling operations.
- **External connectivity:** DNS, HTTP/TLS, databases, message brokers, proxies, certificates, and timeouts.
- **Filesystem:** paths, read/write permissions, working directory, temporary files, and disk space.
- **Data and locale environment:** encoding, locale, timezone, date/time formatting, and system properties.
- **JVM resources:** heap, container memory limits, threads, GC, startup time, and shutdown behavior.
- **Native integration:** native libraries, CPU architecture, and required OS packages.
- **Operations:** health checks, logs, metrics, application shutdown signals, and restart behavior.

An application that starts cleanly can still fail when handling requests, loading large datasets, connecting to services, or shutting down. Smoke tests must therefore be paired with unit and integration tests covering representative critical flows.

## 7. Integrating into Maven, Gradle, and CI

### Maven

Declare the target release in Maven Compiler Plugin configuration:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
~~~

If the compiler JDK and the runtime executing tests differ, explicitly configure toolchains for both compilation and test execution. During tests, log `Runtime.version()` from inside the test suite to confirm the actual JVM.

### Gradle

Configure the Java toolchain and compilation release as follows:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
~~~

Java toolchains let Gradle pick the appropriate JDK for Java tasks. Still verify the test process runtime and deployment runtime, especially when pipelines mix multiple JDKs or containers.

### CI Pipeline

In CI, create jobs or a matrix for each target runtime. Each job should:

1. Print the active Java version and executable path.
2. Build the artifact for the declared release.
3. Run unit and integration tests using the job's runtime.
4. Launch the packaged application with that exact runtime.
5. Preserve logs, test reports, and environment details upon failure.

If the product deploys via containers, run tests on the same base image or an equivalent runtime image used in production. Pin image versions so subsequent runs can reproduce the exact environment.

## 8. Diagnosing Common Failures

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| `UnsupportedClassVersionError` | Application or dependency class compiled for a release newer than the runtime | Check running runtime, build release, and dependency bytecode |
| `ClassNotFoundException` | Class-loading mechanism cannot locate requested class name | Inspect classpath, module path, and reflection configuration |
| `NoClassDefFoundError` | JVM needs a class yet cannot load or initialize it | Check dependencies, earlier initialization failures, and full logs |
| `NoSuchMethodError` or `NoSuchFieldError` | Runtime class version differs from compile-time version | Inspect dependency tree and actual library versions |
| `UnsatisfiedLinkError` | Missing native library or binary for wrong OS/architecture | Check native libraries, load paths, and CPU architecture |
| Fails only in deployment environment | Differences in configuration, permissions, network, TLS, timezone, or resource limits | Compare configs and run tests in a production-equivalent environment |

Helpful commands for identifying runtime and bytecode:

~~~bash
java -version
java -XshowSettings:properties -version
javap -verbose -classpath out RuntimeSmokeTest
~~~

In `javap` output, the **major version** field indicates the class-file version. For instance, Java 21 class files have major version 65. This inspects bytecode; running on the target runtime remains the final verification step.

On Windows, use **where.exe java** to list `java` executables found on `PATH`. On Linux or macOS, use **command -v java**. To eliminate ambiguity, invoke the target runtime's executable directly by its path.

When investigating failures, save the entire stack trace and runtime details. Do not look only at the final error line: the root cause often lies in a nested exception or an earlier class initialization failure.

## 9. Acceptance Checklist

- [ ] Target Java release, distribution, OS, and architecture identified.
- [ ] Compiler configured with appropriate `--release`.
- [ ] Verified the exact `java` executable used for testing.
- [ ] Smoke test confirms the expected runtime feature release.
- [ ] Unit and integration tests executed on the target runtime.
- [ ] Direct and transitive dependencies are compatible with the target release.
- [ ] Packaged artifact launched on the target runtime.
- [ ] Configuration, connectivity, filesystem permissions, and relevant JVM resources verified.
- [ ] Executed across every runtime in the support matrix.
- [ ] Logs and environment details are sufficient to reproduce failures.

**Completion criteria:** the artifact is compiled for the selected release, runs successfully on the target runtime, and passes tests representative of its functionality and deployment environment. Results must be tied to a specific Java version and environment so they remain verifiable.