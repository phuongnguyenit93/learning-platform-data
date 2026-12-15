# Inventorying Applications, Dependencies, Plugins, and Agents for Upgrade

## 1. Why Create an Inventory Before Upgrading?

Upgrading to Java 21 is not just changing the JDK version in a single build command. A system typically consists of multiple applications, background jobs, build tools, transitive libraries, plugins, Java agents, native libraries, and deployment environments. Even a single incompatible component can break the build, prevent an application from starting, or cause errors that only appear when a rarely used feature is exercised.

A migration inventory helps answer:

- Which JVM applications need to be moved to Java 21?
- Which JDK is each application currently built, tested, and run with?
- Which direct and transitive dependencies need verification or version upgrades?
- Do Maven/Gradle plugins, compilers, test runners, and annotation processors support the target JDK?
- Which agents, profilers, APMs, coverage tools, or native libraries are loaded into the JVM?
- Which components have been tested, which still lack evidence, and who owns them?

Create the inventory before modifying code to establish the scope and upgrade order. Avoid upgrading all dependencies at once before knowing which component actually causes failures; use the inventory to isolate changes and track compatibility evidence.

## 2. Scoping Applications and JVM Processes

First, list everything that actually runs on a JVM across development, testing, staging, and production environments. Do not look only for the main services.

| Category | Examples to Include in the Inventory |
|---|---|
| Long-running applications | REST APIs, workers, schedulers, consumers, batch services |
| Command-line applications | CLIs, migration utilities, data import/export tools, admin tools |
| Scheduled tasks | Cron jobs, ETL jobs, report generators, housekeeping jobs |
| Tests | Unit tests, integration tests, contract tests, performance tests |
| Build and release | Maven/Gradle processes, code generators, packaging/signing tasks |
| Operational tools | Migration tools, database tools, diagnostic utilities, deployment helpers |
| Embedded JVM components | Plugins running inside a host application, embedded servers, or scripting runtimes |

For each application, identify where the JVM is launched: systemd/service manager, container entrypoint, Kubernetes workload, application server, CI runner, IDE, or operational scripts. One application may have multiple processes with different JDKs and JVM arguments—for example, a process running the service and a process running a migration job.

Do not merge multiple processes into a single inventory row if they have different configurations, owners, or release lifecycles. A batch job running on a separate JDK may require a different upgrade plan from the API service in the same repository.

## 3. Distinguishing Build JDK, Toolchain, and Runtime JDK

A common cause of missed migration issues is confusing the JDK that runs the build with the JDK used for compilation and the JDK that runs the application.

| Component | Questions to Record |
|---|---|
| Build JVM | Which JDK runs the Maven/Gradle daemon or build process? |
| Compiler toolchain | Which `javac` compiles the source? Is a toolchain explicitly configured? |
| Source/API target | What are the source language level and Java API target? |
| Test JVM | Which JDK runs unit/integration tests? Are there forked test processes? |
| Runtime JVM | Which JDK vendor/build do production containers, VMs, or servers use? |
| Diagnostic JVM | Which JDK do JFR, profilers, attach tools, and operational scripts use? |

For example, the Gradle daemon may run on one JDK while the Java toolchain is configured to compile and run tests on JDK 21. Conversely, a successful build on a developer machine does not prove that production containers are using the right runtime.

When targeting Java 21, understand the role of `--release`:

```bash
javac --release 21 -d out src/main/java/example/App.java
```

`--release 21` selects the source rules, class-file target, and the set of Java SE APIs permitted for release 21. It is more useful than setting `-source` and `-target` separately when you need to ensure code does not accidentally reference APIs from a newer JDK. It does not select the runtime JDK used to deploy the application.

In Maven, check `maven-compiler-plugin` and the `release` configuration; in Gradle, check the Java toolchain and `options.release`. Also confirm that test tasks run on the intended target JDK. Do not simply change `JAVA_HOME` and assume every task already uses Java 21.

## 4. Inventorying Direct and Transitive Dependencies

The dependency inventory must include dependencies by scope/configuration, not only libraries imported in source code.

Categories to inspect:

- Runtime dependencies: frameworks, HTTP clients, JDBC drivers, ORMs, serialization, logging, and messaging clients.
- Compile-time dependencies: APIs, annotations, code-generation APIs, and libraries used during compilation.
- Test dependencies: JUnit, Mockito, MockK, test containers, mock servers, coverage, and assertion libraries.
- Annotation processors/compiler plugins: Lombok, MapStruct, Error Prone, Checker Framework, or custom processors.
- Build-time dependencies: code generators, shading, packaging, signing, bytecode enhancement, and documentation tools.
- Native/transitive dependencies: JNI/JNA libraries, platform-specific libraries, and dynamically loaded artifacts.

For each dependency, record the current version, target version, scope, source (direct/transitive), features used, Java 21 support evidence, and required action.

### 4.1. Inspecting the Dependency Graph with Maven

Print the project's dependency tree:

```bash
mvn dependency:tree
```

You can filter by scope or locate a specific artifact:

```bash
mvn dependency:tree -Dscope=runtime
mvn dependency:tree -Dscope=test
mvn dependency:tree -Dincludes=groupId:artifactId
```

When a library appears only in the test runtime, it does not necessarily need to be upgraded together with the application's runtime dependencies. Conversely, dependencies packaged into a fat JAR or container image must be verified against the exact deployed artifact.

### 4.2. Inspecting the Dependency Graph with Gradle

List the relevant configurations:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

Trace the origin of a dependency:

```bash
./gradlew dependencyInsight --dependency byte-buddy --configuration testRuntimeClasspath
```

On Windows, `gradlew.bat` can be used. Adjust the configuration names to match the actual project, because Android, plugins, integration tests, or custom source sets may have separate classpaths.

### 4.3. Do Not Rely Only on Declaration Files

The dependency tree shows relationships resolved by the build tool, but it may not reflect all deployed components. Also check:

- Fat JARs, shaded JARs, WAR/EAR archives, and `lib` directories inside images.
- Dependencies loaded by custom classloaders or plugin runtimes.
- JARs copied manually onto servers or mounted from volumes.
- Dependency lockfiles, BOMs, and version catalogs.
- SBOMs or artifact lists generated by release pipelines.

If there are multiple modules, create the inventory per deployable artifact. Do not take the root project's dependency tree and treat it as the complete dependency list of every service.

## 5. Checking Frameworks and Integrated Libraries

A library may compile with Java 21 and still fail at runtime due to reflection, bytecode generation, classloaders, TLS, serialization, or runtime behavioral changes. For each framework, check the release notes and compatibility matrix for the exact version.

Important categories:

| Category | Examples to Verify |
|---|---|
| Application frameworks | Spring, Jakarta EE runtime, Quarkus, Micronaut, or internal frameworks |
| Servers/containers | Servlet containers, application servers, embedded servers, and plugin containers |
| Databases | JDBC drivers, connection pools, ORMs, migration tools, and database clients |
| Messaging | Kafka/RabbitMQ clients, JMS implementations, and serialization formats |
| HTTP/networking | HTTP clients, Netty, TLS providers, proxy integrations, and DNS resolvers |
| Serialization | Jackson, JSON-B, protobuf, Avro, Kryo, or binary format libraries |
| Logging/metrics/tracing | SLF4J implementations, Log4j, OpenTelemetry, APM SDKs, and exporters |
| Security | Authentication providers, crypto providers, keystores/truststores, and SSO clients |
| Testing/mocking | JUnit, Mockito, MockK, Byte Buddy, ASM, and test runtimes |

Do not just check whether "the library supports Java 21." Verify the framework version, JDK support range, transitive dependency versions, and the features the application actually uses. A library may support JDK 21 while the older version currently used in the application is end-of-life or contains bugs fixed in newer releases.

## 6. Inventorying Maven/Gradle Plugins and Build Extensions

Builds can fail before source code is even compiled because a plugin or build extension runs on an incompatible new JDK.

### 6.1. Maven

Check both the Maven distribution/wrapper and plugins in `pom.xml`, parent POMs, profiles, plugin management, and extensions. Plugins that commonly need verification include:

- `maven-compiler-plugin`: compiler JDK, `release`, annotation processing.
- `maven-surefire-plugin` and `maven-failsafe-plugin`: test JVM, forking, module path, and providers.
- `maven-enforcer-plugin`: rules for JDK, Maven, and dependency convergence.
- `maven-jar-plugin`, `maven-war-plugin`, `maven-shade-plugin`: packaging and manifests.
- `maven-javadoc-plugin`: doclets and JDK API compatibility.
- `maven-checkstyle-plugin`, SpotBugs, PMD, and static analysis plugins.
- JaCoCo or other coverage plugins: agents and class-file instrumentation capability.
- Plugins generating sources/resources, ORM metamodels, protobuf, or client code.

Record the Maven Wrapper version and Maven runtime JDK. Plugins may be centrally managed in a parent POM or added via build extensions, so searching a single `pom.xml` is insufficient.

### 6.2. Gradle

Check the Gradle Wrapper, Gradle daemon JVM, Java toolchain, plugin DSL, legacy buildscript classpath, and internal custom plugins.

Common categories:

- Java/application/library plugins and compiler/test tasks.
- Kotlin/Groovy/Scala plugins if the build contains multiple JVM languages.
- Spring Boot, Shadow, application packaging, and distribution plugins.
- JaCoCo, test loggers, mutation testing, and static analysis plugins.
- Code generation, annotation processors, and bytecode enhancement.
- Custom Gradle plugins or convention plugins in `buildSrc`/included builds.

Check Gradle's compatibility matrix to confirm which version can run on JDK 21 and which version can use a Java 21 toolchain. These are two different conditions; a Gradle release may support a JDK 21 toolchain before the Gradle daemon itself can run on that JDK.

### 6.3. Build Plugins Are Also Managed Dependencies

Plugins often pull in bytecode libraries, ASM, Groovy, Kotlin, parsers, or their own agents. When a plugin fails on Java 21, determine whether the error comes from the plugin, a plugin dependency, the build daemon, or application source. Upgrading a plugin can also change the build process's dependency graph, so record the version and output of each attempt.

## 7. Inventorying Java Agents and Instrumentation Tools

Agents must be inventoried separately because they run inside or directly affect the JVM, and can instrument classes, observe runtime behavior, or alter execution semantics.

Look for agent loading mechanisms in scripts, manifests, container commands, service configurations, and CI:

| Mechanism | Indicator to Look For | Load Timing |
|---|---|---|
| Java startup agent | `-javaagent:/path/agent.jar` | At JVM startup, invokes `premain` |
| Native JVM TI agent | `-agentlib:name` or `-agentpath:/path/library` | At JVM startup |
| Dynamic Java agent | Attach API, `VirtualMachine.loadAgent`, `agentmain` | After JVM is already running |
| Dynamic native agent | Attach/serviceability tooling loading a native agent | After JVM is already running |

Common agents include APMs, tracing, profilers, code coverage, security monitoring, async profilers, test instrumentation, and mocking frameworks. Record the agent artifact, version, vendor, checksum/source, loading mechanism, target processes, and features that depend on the agent.

### 7.1. JEP 451 Considerations in Java 21

Java 21 emits warnings when a Java agent is dynamically loaded into a running JVM. Dynamic loading is still allowed by default in Java 21, but JEP 451 prepares for requiring explicit opt-in in a future release.

When a warning appears, record the path of the loaded JAR. Use the dependency graph, startup command, and traces to identify which library triggers the attach. `-Djdk.instrument.traceUsage` can help trace usage of the `java.lang.instrument` API:

```bash
java -Djdk.instrument.traceUsage=true -jar application.jar
```

If dynamic attach is a confirmed operational requirement on HotSpot, Java 21 allows enabling it explicitly:

```bash
java -XX:+EnableDynamicAgentLoading -jar application.jar
```

This is an opt-in for dynamic loading; it does not convert an agent into a startup agent. If an agent supports startup loading, prefer configuring it with `-javaagent` in JVM arguments and verify the vendor's guidance. Do not enable the flag just to hide warnings before knowing which agent is being loaded.

## 8. Checking Native Libraries and Platform-Dependent Components

Java 21 does not automatically make native dependencies compatible. If the application uses JNI, JNA, native transport, compression, crypto, database drivers with native components, or native agents, inspect them separately:

- Supported operating systems and CPU architectures (x64, ARM64, etc.).
- ABI, libc, and system native dependencies.
- Binary versions packaged or downloaded at runtime.
- `java.library.path`, environment variables, and library mount locations.
- Native agents loaded via `-agentlib`/`-agentpath`.
- Shutdown behavior, signals, thread attach/detach, and native memory.

A JAR may run on multiple JDKs while the native library inside it only provides binaries for certain OS/architectures. Therefore, the inventory must record both platform artifacts and production base images.

## 9. Finding JDK Internal APIs and Deprecated APIs

Older applications may depend on internal classes such as `sun.*`, `com.sun.*`, or APIs outside the Java SE stability contract. JDK strong encapsulation was tightened in earlier releases; when moving to Java 21, reflective or compile-time accesses to internals may continue to fail or require module access configuration.

You can use `jdeps` to locate dependencies on JDK internal APIs:

```bash
jdeps --jdk-internals --multi-release 21 path/to/application.jar
```

You can use `jdeprscan` to scan for deprecated API usage against the target release:

```bash
jdeprscan --release 21 --for-removal path/to/application.jar
```

Static analysis tools have limitations: string-based reflection, service loading, dynamically loaded classes, generated code, or native code may not be fully detected. Supplement them with source searches, runtime tests, and logs.

If `--add-exports` or `--add-opens` is temporarily needed, document the module/package, reason, owning dependency, and removal plan. These configure module access permissions, not proof that a dependency is compatible long-term. Prefer public APIs or library versions that have replaced internal access.

## 10. Inventorying Preview Features and Incubator APIs

Java 21 includes several preview or incubator features. If code or dependencies use them, document this explicitly because preview APIs are tied to a specific release and may change or be removed.

In Java 21, examples include preview features such as String Templates, Structured Concurrency, Scoped Values, Unnamed Patterns and Variables, and the Foreign Function & Memory API; the Vector API is in incubator status. Features finalized in Java 21 such as Record Patterns and Pattern Matching for `switch` do not require `--enable-preview`.

Check:

- Does the source use preview APIs or syntax?
- Do compiler tasks specify `--enable-preview`?
- Do test/runtime processes specify the matching `--enable-preview`?
- Do dependencies contain bytecode or APIs depending on preview/incubator features?
- Will upgrading to another JDK release require rewriting or recompiling that code?

Do not enable `--enable-preview` broadly just to make a build pass. Enable it only when a preview feature is intentionally part of the application, and record the risk of needing updates when changing JDK releases.

## 11. Checking Runtime Images, Containers, and Deployment Configurations

The inventory must reach the exact deployed artifact. Verify:

- Base image and JDK distribution/version tag.
- Actual image digest or package version; avoid recording only floating tags.
- Startup command, `JAVA_HOME`, `PATH`, and JVM arguments.
- Environment variables, truststores, keystores, and security providers.
- CPU/memory limits, container user, filesystem, and write permissions.
- Liveness/readiness probes, graceful shutdown, and signal handling.
- Database migration scripts, init containers, sidecars, and one-off jobs.

A pipeline may build with Java 21 while the production image still uses an older JDK if the Dockerfile or deployment manifest is not updated. Likewise, the runtime image may be moved to Java 21 while a sidecar or migration job still uses a separate image with another JDK.

## 12. Migration Inventory Template

Store the inventory in the team's migration tracking system so that it has owners, statuses, and evidence. Each row should correspond to a component that can be upgraded or verified independently.

| Field | Contents |
|---|---|
| Component ID | Unique name of the application, module, dependency, plugin, or agent |
| Component type | Application / dependency / build plugin / agent / native / runtime image |
| Owner | Responsible team or person |
| Current version | Current JDK/library/plugin/agent version |
| Target version | Version or compatibility target to use |
| Scope | Build / compile / test / runtime / production / CI |
| Usage | Feature or module using the component |
| Java 21 evidence | Compatibility matrix, release notes, vendor support, or test results |
| Action | Keep / upgrade / replace / remove / investigate |
| Validation | Build, test, smoke, integration, load, or startup tests |
| Status | Not started / investigating / ready / validated / blocked |
| Evidence link | Logs, reports, PRs, SBOMs, or vendor documentation |

Illustrative example:

| Component | Type/scope | Current | Target/action | Validation |
|---|---|---|---|---|
| `catalog-api` | Application/runtime | JDK 17 | Run on JDK 21 | Startup + integration + load test |
| `jdbc-driver` | Runtime dependency | Current version | Verify Java 21 support; upgrade if needed | Database integration test |
| `maven-surefire-plugin` | Build/test plugin | Current version | Verify test fork on JDK 21 | Unit + integration test |
| `byte-buddy-agent` | Test agent | Current version | Verify attach/startup behavior per framework | Tests with inline mocking |
| `native-transport` | Native dependency | Current binary | Verify OS/architecture and ABI | Container smoke test |

These rows are only examples of how to record entries. Fill in versions and verification results from your project's actual dependency graph and artifacts; do not infer target versions from the examples.

## 13. Post-Inventory Verification Matrix

Do not mark a component as "compatible" solely because the build succeeded. Choose tests matching the scope of use:

| Scope | Minimum Evidence |
|---|---|
| Build tool/plugin | Clean build on JDK 21; compilation and packaging complete |
| Unit/test dependency | All relevant tests run on the right test JVM; agent warnings/errors explained |
| Runtime dependency | Startup, class loading, reflection, serialization, and core business flows work |
| Database/messaging/HTTP | Integration tests with actual drivers/clients and dependencies |
| Native/agent | Loads successfully on target OS/architecture; instrumentation functions properly |
| Container/deployment | Image has the right JDK, startup command, health checks, graceful shutdown, and system permissions |
| Production behavior | Canary/smoke, error rate, latency, GC, and resource metrics meet criteria |

For components used only on a rare branch, add tests that trigger that branch. A standard startup test cannot confirm that a lazily loaded native library or agent will work.

## 14. Step-by-Step Inventory Process

1. **List deployables**: services, workers, batch jobs, CLIs, test runtimes, and operational tools.
2. **Record JDK per process**: build JVM, compiler toolchain, test JVM, and production runtime.
3. **Export dependency graphs**: direct/transitive across compile, runtime, test, and custom configurations.
4. **List build plugins**: Maven/Gradle wrappers, plugins, extensions, annotation processors, and custom build logic.
5. **Find agents**: startup flags, Attach API, JEP 451 warnings, profilers, APMs, coverage, and mocking.
6. **Find native/internal/preview usage**: JNI/JNA, JDK internals, deprecated APIs, preview/incubator usage, and module access flags.
7. **Inspect deployment artifacts**: JARs/WARs/images, startup scripts, base images, environment, and deployment manifests.
8. **Cross-check compatibility evidence**: support matrices, release notes, issue trackers, and JDK 21 test runs.
9. **Assign owners and actions**: upgrade, replace, remove, or investigate; record blockers and related dependencies.
10. **Run scoped validation**: build, unit/integration tests, native/agent smoke tests, deployment checks, and performance baselines.

## 15. Inventory Completion Checklist

Before moving to the upgrade phase, confirm:

- [ ] All JVM applications, jobs, CLIs, and test processes are listed.
- [ ] Build JDK, compiler toolchain, test JVM, and production runtime are recorded separately.
- [ ] Direct/transitive dependencies are checked across every scope/configuration.
- [ ] Packaged artifacts and dynamically loaded dependencies are inspected.
- [ ] Maven/Gradle wrappers, plugins, extensions, and annotation processors are listed.
- [ ] Java agents, native agents, and each agent's loading mechanism are listed.
- [ ] Dynamic attach warnings under JEP 451 have been investigated if present.
- [ ] Native libraries, JDK internal APIs, and preview/incubator usage have been reviewed.
- [ ] Container images, startup flags, truststores, and deployment scripts are verified.
- [ ] Each component has an owner, action, status, and Java 21 evidence.
- [ ] Incompatible components or components lacking sufficient evidence are flagged as blockers.

## 16. Official References

- [Java SE 21 Migration Guide](https://docs.oracle.com/en/java/javase/21/migrate/): changes to check when moving applications to JDK 21.
- [Java SE 21 `jdeps` tool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html): analyze dependencies and JDK internal APIs.
- [Java SE 21 `jdeprscan` tool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeprscan.html): scan for deprecated API usage.
- [Java SE 21 `javac` tool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html): `--release`, source, and target platform.
- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451): warnings and policy for dynamic agent loading.
- [Java SE 21 Instrumentation API](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/package-summary.html): startup and dynamic Java agents.
- [Java SE 21 Attach API](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html): attaching to a running JVM.
- [Gradle Java compatibility](https://docs.gradle.org/current/userguide/compatibility.html): distinguishing the Java version used to run Gradle from the Java toolchain.

A good migration inventory covers the full path from build to runtime: applications, JDKs/toolchains, dependencies, plugins, agents, native libraries, and deployment images. When each component has an owner, current version, target, Java 21 compatibility evidence, and specific verification steps, the team can upgrade in a controlled manner, resolve blockers in the right place, and avoid missing bugs that only surface in tests or production.
