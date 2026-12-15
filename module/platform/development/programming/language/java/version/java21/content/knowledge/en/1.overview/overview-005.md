# Defining Compatibility Requirements When an Application Still Runs on Java 21

Within the `JAVA_VERSION_JAVA21` (Java 21) module, continuing to operate an application on Java 21 must be treated as a verifiable engineering requirement. An application is considered compatible only when its source code, bytecode, libraries, packaging tools, and deployment environment all work properly on the chosen Java 21 runtime.

Java 21 is an LTS release. However, the duration of security patches and technical support depends on the JDK vendor and support plan in use. Therefore, compatibility requirements must specify the minimum Java version, JDK distribution, update level, operating system, and deployment architecture. You should not merely state loosely that the application "runs on Java 21."

## 1. Establishing Java 21 as the Minimum Runtime Baseline

Before changing source code or upgrading libraries, identify the exact environment the application must support:

- **Minimum runtime:** Is Java 21 the lowest version the application must run on? If so, every component packaged with the application must be compatible with this baseline.
- **JDK distribution:** Record the vendor and distribution in use, such as the OpenJDK distribution selected by the organization. Distributions of the same Java version generally have high API compatibility, yet may differ in update schedules, certificates, configuration, and platform support.
- **Update level:** Identify the approved Java 21 update level across development, testing, and production environments. Prioritize security updates that remain vendor-supported.
- **Deployment platform:** Specify the operating system, CPU architecture, container or application server environment, and any native libraries required by the application.
- **JVM configuration:** Record startup flags, memory limits, TLS settings, truststores, locale, timezone, and any Java agents in use.

Distinguish the JDK used to compile from the JVM used to run the application. Development machines may have multiple JDKs installed, while production containers or servers may use a different distribution. Compiling successfully on a development machine does not prove the application runs in production.

## 2. Locking Language, API, and Bytecode Levels to Java 21

When Java 21 is the minimum runtime, source code must be compiled at release level 21. The setup should simultaneously control language syntax, platform APIs, and bytecode format.

### Using `--release 21`

The `--release` option of `javac` sets the language level, bytecode level, and permitted Java API surface to the same version. This is a reliable way to avoid accidentally calling APIs that only exist in newer JDKs.

```bash
javac --release 21 -d out src/com/example/Main.java
```

In Maven, configure the release level for the Maven Compiler Plugin:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Verify that the project's Maven Compiler Plugin version supports the `maven.compiler.release` property and ensure all modules share the same baseline.

With the Gradle Kotlin DSL, declare the toolchain and release level for Java compilation tasks:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

The toolchain selects the appropriate JDK for Java tasks. Setting `options.release` enforces the API and bytecode level allowed in source code. For multi-module projects, check that the configuration applies to all modules containing Java code, including generated sources.

Setting `source` and `target` alone does not guarantee that source code only calls APIs present in Java 21. Therefore, with modern compilers, prefer `--release` or the build tool's equivalent setting.

### Verifying the Bytecode Version

Java 21 uses class file major version **65**. A Java 21 JVM cannot load class files compiled for a newer Java version. That situation typically triggers `UnsupportedClassVersionError` at application startup or when the class is first loaded.

You can inspect a class with `javap`:

```bash
javap -verbose com.example.Main
```

In the output, look for `major version: 65`. This is a useful bytecode check, though not sufficient on its own to prove compatibility: a library can still be compiled at bytecode level 65 while calling APIs absent in Java 21 via dynamic linking or reflection.

If using multi-release JARs, inspect both the base classes in the JAR and the classes under `META-INF/versions/`. Java 21 selects the implementation matching the runtime version; entries targeting newer versions do not replace the requirement that the base classes run on Java 21.

## 3. Evaluating the Entire Dependency Tree

Applications rarely consist solely of code written by the development team. Direct dependencies, transitive dependencies, frameworks, drivers, plugins, annotation processors, and Java agents can each impose their own runtime requirements.

For each component, verify:

1. Whether that version declares support for Java 21; distinguish the minimum required Java version from versions officially tested and supported by the vendor.
2. Whether the distributed bytecode can be loaded by a Java 21 JVM.
3. Whether the component calls APIs introduced after Java 21, relies on internal JDK APIs, or requires special reflection access.
4. Whether the component depends on native libraries, CPU architectures, operating systems, or specific system libraries.
5. Whether the framework version and its companion plugins support Java 21 in the application's actual configuration.

Do not inspect only directly declared dependencies. Inspect the resolved dependency tree actually packaged by the build, because a single transitive dependency can raise the minimum Java requirement of the entire application.

`jdeps` can help detect some dependencies on internal JDK APIs:

```bash
jdeps --jdk-internals --multi-release 21 app.jar
```

This output is useful for finding static references, though it does not detect every case of reflection access or runtime-generated behavior. If a library requires opening internal packages using JVM flags such as `--add-opens`, verify the reason, scope, and vendor support status. Prefer library versions that use supported public APIs.

### Distinguishing Build Tools from Built Artifacts

Maven, Gradle, build plugins, annotation processors, and code generators may run on a different JDK than the application's target JDK. Therefore, verify two things separately:

- Build tools and plugins run reliably on the JDK used in CI.
- Code and resources produced by the build remain compatible with Java 21.

An annotation processor running on a newer JDK might generate source code or bytecode exceeding the baseline if the project does not control output settings. Include generated code in the same compilation and verification pipeline as regular source code.

## 4. Verifying Java Features and Runtime Configuration

APIs finalized in Java 21 can be used when the project compiles with release 21. However, preview features have their own rules: preview must be enabled both when compiling and when running on the exact matching Java version. Bytecode using Java 21 preview features carries no compatibility commitment with subsequent Java releases. For applications requiring long-term stability, use preview features only with an explicit technical decision and controlled runtime environment.

Beyond bytecode, review startup configuration and actual runtime behavior:

- **JVM flags:** confirm that all `-X` and `-XX` options in use are supported in the chosen Java 21 distribution. Check options related to memory, garbage collection, error dumps, and logging.
- **Container memory:** verify heap and process memory limits align with container or server limits. Do not infer required memory solely from developer machine settings.
- **TLS and certificates:** check protocol versions, cipher suites, truststores, certificates, and required cryptographic providers when connecting to external services.
- **Java agents:** verify that monitoring, tracing, profiling, or bytecode instrumentation agents have versions supporting Java 21. Agents can alter class loading even if application code itself is compatible.
- **Native code:** verify JNI/JNA and native libraries against the exact OS, CPU architecture, and system library environment.
- **Integrated services:** check database drivers, message brokers, application servers, and frameworks against each vendor's support matrix.

These checks must run in an environment close to production. Results from a different Java 21 distribution or another OS do not automatically prove the actual deployment combination is supported.

## 5. Building a Verifiable Compatibility Matrix

Capturing requirements in a matrix gives development, operations, and QA teams a shared set of acceptance criteria.

| Component | Requirement to Verify | Evidence to Retain |
|---|---|---|
| Runtime | Java 21 is the minimum version; specify vendor and update level | `java --version` output, image or server configuration |
| Compilation | Source code and APIs constrained to release 21 | Toolchain settings, `--release 21`, build output |
| Bytecode | Classes in the artifact can be loaded by JVM 21 | Class file check results and tests on Java 21 |
| Libraries | All direct and transitive dependencies support Java 21 | Dependency tree, vendor support documentation |
| Build | Build tools, plugins, and processors run in CI | Maven/Gradle versions, build JDK, and CI logs |
| Auxiliary runtime | Agents, drivers, and native libraries match the environment | Version inventory and integration test results |
| Deployment | Valid JVM flags, memory, TLS, and system settings | Deployment configuration and smoke test results |

The matrix should state the supported scope explicitly. For example, "Java 21" may be insufficient if the product is tested only with one JDK distribution, one CPU architecture, or one specific container base image.

## 6. Pre-Release Verification Workflow

You can apply the following workflow whenever upgrading dependencies, frameworks, build plugins, or changing the execution environment:

1. **Record the baseline:** identify the Java 21 distribution, update level, OS, architecture, and JVM configuration of the target environment.
2. **Lock compilation settings:** use the appropriate JDK toolchain and set `--release 21` for all Java modules.
3. **Audit dependencies:** analyze the resolved dependency tree and confirm minimum Java requirements, bytecode, APIs, and native libraries for every critical component.
4. **Inspect artifacts:** verify bytecode and packaged JARs; pay attention to multi-release JARs, generated code, and agents.
5. **Run tests on Java 21:** execute unit tests, integration tests, and startup tests using the exact distribution or image planned for deployment.
6. **Verify operational behavior:** check TLS connections, drivers, logging, monitoring, memory, and critical business flows in a production-like environment.
7. **Archive evidence:** save build configurations, version lists, test logs, and confirmed platform boundaries so future upgrades can compare against them.

For example, a development team might use a newer JDK on local machines while still having to produce artifacts that run on Java 21. Setting `--release 21` instructs the compiler to constrain the source code's APIs and bytecode. Afterward, the team still needs to inspect the dependency tree and run the full test suite on Java 21, because the compiler cannot guarantee that every packaged library is compatible.

## 7. Recognizing and Troubleshooting Common Compatibility Errors

| Symptom | Possible Cause | Verification Steps |
|---|---|---|
| `UnsupportedClassVersionError` | A class was compiled for a Java version newer than 21 | Inspect class files, dependencies, and compiler config; recompile owned code with release 21 or choose a library version supporting Java 21 |
| `NoSuchMethodError` or `NoClassDefFoundError` | Referenced API is absent at runtime or runtime library version differs from compile time | Cross-check dependency tree, runtime JAR versions, and platform APIs used |
| `IllegalAccessError` or reflection failures | Library accesses an unexported internal package or member | Check library version, instrumentation, and JVM flags; prefer versions using public APIs |
| Application starts but fails during business logic | Component is loaded only on a specific flow, or runtime config / integrated service is incompatible | Add integration tests for that flow in a production-like Java 21 environment |
| Error appears only inside containers | Differences in JDK distribution, architecture, certificates, memory limits, or system libraries | Inspect the actual image, `java --version`, JVM configuration, and native libraries |

An error message is only the starting point for investigation. Identify the offending class or component, the actual version loaded, and the conditions triggering the failure before concluding the root cause.

## Conclusion

To keep an application running reliably on Java 21, treat Java 21 as an end-to-end baseline from compilation through deployment: lock APIs and bytecode with release 21, verify all dependencies support this runtime, check JVM flags and native platforms, and run tests on the actual Java 21 environment. A compatibility requirement is meaningful only when backed by concrete versions and repeatable test evidence.
