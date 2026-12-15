# Inventorying Dependencies, Build Tools, and JVM Configuration

Upgrading a JDK is not just changing `JAVA_HOME` or updating a Docker tag. A Java application may use one JDK to run Maven/Gradle, another JDK toolchain to compile, a different JVM to run tests, and a separate runtime image in production. If only a single "Java version" number is recorded, operations teams can easily upgrade the wrong component or miss a dependency that still relies on old APIs.

This lesson builds an inventory you can use before every JDK upgrade, especially when moving to JDK 27. The scope covers the JDK and vendor, toolchain, Maven/Gradle and plugins, dependencies and annotation processors, preview/incubator features, JDK internal APIs, JVM/GC flags, container/runtime images, and the CI environment. The goal is to determine **which component runs on which JDK, where configuration comes from, who owns it, and what evidence proves it**.

## 1. Principle: Inventory Each JVM, Do Not Record a Single Java Version

In a real pipeline, the following JVMs may differ:

```text
Developer machine / CI runner
       |
       +--> JVM running Maven or Gradle
       |       |
       |       +--> JDK toolchain running javac
       |       +--> JDK/JRE running unit tests and integration tests
       |       +--> JDK running javadoc, jlink, or jpackage
       |
       +--> JDK creating artifact / container build stage
                       |
                       v
              Production runtime image
                       |
                       +--> java runtime / jlink image
                       +--> Effective JVM flags and environment
```

For example, CI might run Gradle on JDK 21, use a JDK 27 toolchain to compile with `--release 17`, run tests on JDK 17, and package a container using a JDK 21 runtime. There is no contradiction in this configuration if it is intentionally designed and tested. However, if a team only records "the project uses Java 17," that information is insufficient to reproduce the build or production.

### Concepts That Must Be Separated

| Component | Question to Answer | Typical Evidence |
| --- | --- | --- |
| JVM running build tool | Which Java launches Maven/Gradle? | `mvn -version`, `./gradlew --version`, `JAVA_HOME`, IDE setting. |
| JDK compiler toolchain | Which `javac` actually compiles the source? | Maven `toolchains.xml`, compiler plugin config, Gradle Java toolchain. |
| `--release` | Which Java release do source/API/bytecode target? | `maven.compiler.release`, `options.release`. |
| JVM running tests | Which Java runs unit tests and integration tests? | Surefire/Failsafe toolchain, Gradle `Test.javaLauncher`, CI matrix. |
| Packaging JDK | Which JDK runs `jlink`, `jpackage`, signing, or packaging? | CI job, Docker build stage, toolchain config. |
| Production runtime | Which image/runtime runs the artifact? | Image digest, `java --version` in container, deployment manifest. |
| JVM flags | Which heap, GC, module access, and system properties are in effect? | Startup command, environment, `jcmd`, runtime logs. |

`--release 17` does not mean the build is running JDK 17. It instructs the compiler to produce Java 17-compatible class files and restricts source/API to Java 17. The compiler can still be JDK 27's `javac`.

## 2. Overall Inventory Table

Create one record for each separate service, worker, batch job, or executable. Do not merge multiple deployments with different runtimes into a single row.

| Group | Fields to Record | Risk If Omitted |
| --- | --- | --- |
| Installed JDK | Full version, vendor/distribution, build, OS, architecture, `java.home` | Different patches/vendors may differ in security fixes, providers, or native libraries. |
| Build launcher | JDK running Maven/Gradle, Maven/Gradle wrapper version, IDE JVM | Local and CI builds may run on different JDKs. |
| Compiler | Toolchain JDK, compiler plugin version, `--release`, source set/module | Compiling against wrong APIs or producing bytecode that cannot run on the target runtime. |
| Test | Test launcher JDK, test JVM args, test framework/agent | Unit tests pass on one JVM while production runs a different JVM. |
| Dependency | Compile/runtime/test dependencies, BOM, lockfile, native/JNI dependencies | Libraries or transitive dependencies may not yet support the new JDK. |
| Build plugins | Maven plugins, Gradle plugins, build extensions, wrapper | Old plugins may fail to run on the new JDK or build tool. |
| Annotation processor | Processor name/version/path, compiler options, generated sources | Processors may not be enabled or may execute unexpected code during the build. |
| Preview/incubator | Preview flags, incubator modules, source files/modules using them | Code only runs on the exact preview JDK or depends on unstable APIs. |
| Internal API | `sun.*`, `com.sun.*`, `jdk.internal.*`, module opens/exports | Internal APIs may be encapsulated, changed, or removed. |
| JVM configuration | `-Xms`, `-Xmx`, GC, `-XX`, `-D`, logging, agents | Heap/GC unsuitable for the workload or old flags ignored/removed. |
| Container/runtime | Base image, digest, JDK/JRE/jlink, OS/arch/libc, entrypoint | Build image and runtime image may not share the same assumptions about JDK or native dependencies. |
| CI/deployment | Runner image, JDK setup, secrets, deployment manifest, environment | Pipeline passes green while the artifact runs on a different environment. |
| Ownership | Team, verifier, check date, upgrade ticket | Unclear who can verify or resolve a risky dependency. |

Each inventory row should include four additional operational columns: **current value**, **target value**, **evidence source**, and **owner**. If unverified, record `UNKNOWN` along with the responsible owner and due date; do not guess from filenames or source code versions.

## 3. Inventorying Installed JDKs and the Shell Environment

First, identify the executables that the terminal actually finds. On Windows PowerShell:

```powershell
$env:JAVA_HOME
Get-Command java, javac, mvn, gradle -All |
    Format-Table Name, Source -AutoSize
where.exe java
where.exe javac

java --version
javac --version
java -XshowSettings:properties -version 2>&1 |
    Select-String 'java.home|java.vendor|java.version|java.runtime.version|java.vm.name|os.arch'
```

On Linux/macOS or a POSIX shell:

```bash
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
command -v java
command -v javac
type -a java javac

java --version
javac --version
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.home|java.vendor|java.version|java.runtime.version|java.vm.name|os.arch'
```

Record at a minimum:

- `java.version` and `java.runtime.version`: the feature/update/build version currently running.
- `java.vendor`: the vendor or distribution; this name does not always match the commercial name of the distribution.
- `java.vm.name`: the VM implementation, such as HotSpot or another VM.
- `java.home`: the runtime directory actually used by the launcher.
- `os.arch`, OS, and container/runner architecture: `x86_64`, `aarch64`, or the corresponding value.
- Actual paths of `java` and `javac`: avoid cases where `java` and `javac` come from two different JDKs in `PATH`.

`java --version` only confirms the executable invoked by the shell in the current environment. It does not prove that the compiler toolchain, test launcher, or production runtime uses the same JDK.

### Recording Patch and Vendor

Do not store only `27`. Record the full version, for example `27.0.1.1+4`, vendor, architecture, and distribution source. Oracle released JDK 27.0.1.1 GA on November 17, 2026; other vendors have their own build schedules and versioning schemes. When upgrading, use the security baseline and an update release still supported by the vendor at deployment time; do not pin to the initial GA release and neglect updates.

## 4. Identifying the Compiler JDK and `--release`

The compiler JDK determines the compiler implementation and available tools. `--release` determines the source language, platform APIs, and class-file target that the source is permitted to use.

```bash
# Compile with JDK 27 javac, but use only Java 17 language/API
javac --release 17 -d out src/main/java/com/example/App.java
```

The command above still runs JDK 27's `javac` if the executable on `PATH` belongs to JDK 27. The output bytecode targets Java 17, and the compiler prevents accidental calls to Java APIs newer than the selected release level.

Prefer `--release` for cross-compilation instead of setting only `-source` and `-target`. The `-source`/`-target` pair does not guarantee compilation against the exact APIs of the older JDK; it can produce class files with an older version number that still reference APIs only present in the newer JDK. The Oracle JDK 27 Migration Guide also recommends using `--release`.

Inventory the following items:

- `maven.compiler.release`, `maven.compiler.source`, `maven.compiler.target` in the POM or parent POM.
- `options.release`, `sourceCompatibility`, `targetCompatibility` in Gradle build scripts and convention plugins.
- Actual compiler JDK selected via Maven/Gradle toolchain.
- Whether each module/source set has its own target or shares one.
- Whether a multi-release JAR has `META-INF/versions/<n>` and separate compile configurations per release.
- Whether test sources, generated sources, and annotation processors share the same target as main sources.

Maven example:

```xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Gradle Kotlin DSL example:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}
```

If using a JDK 27 preview feature, you must compile with JDK 27 with `--enable-preview --release 27`, then run with JDK 27 with `--enable-preview`. Preview classes are not a way to produce portable artifacts for older Java runtimes. If using an incubator module, inventory the module and `--add-modules` flag separately; incubator is not synonymous with preview.

## 5. Inventorying Maven: Launcher, Wrapper, Toolchain, and Plugins

### 5.1. Verifying Which JDK Maven Is Running On

```bash
mvn --version
./mvnw --version
```

On Windows:

```powershell
mvn --version
.\mvnw.cmd --version
```

`mvn -version` or `mvnw.cmd -version` displays the Maven version, Java version, Java home, and OS. This is the JVM that launches Maven. Maven Toolchains can select a different JDK for the compiler, tests, Javadoc, or toolchain-aware plugins.

Check the wrapper:

```text
.mvn/wrapper/maven-wrapper.properties
mvnw
mvnw.cmd
```

Record `distributionUrl`, `wrapperUrl` if present, the checksum of the Maven distribution, and the wrapper version. The wrapper pins the Maven distribution; it **does not automatically pin the compiler JDK or production JDK**.

### 5.2. Identifying Which JDK Maven Toolchains Selects

Maven Toolchains allows the build to use a JDK independent of the JVM running Maven. The two components to check are the `maven-toolchains-plugin` configuration in the POM and the `toolchains.xml` file on the build machine, typically at `${user.home}/.m2/toolchains.xml`.

Example configuration requesting JDK 27 from a chosen vendor:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-toolchains-plugin</artifactId>
  <version>3.3.0</version>
  <executions>
    <execution>
      <goals>
        <goal>toolchain</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <toolchains>
      <jdk>
        <version>27</version>
        <vendor>temurin</vendor>
      </jdk>
    </toolchains>
  </configuration>
</plugin>
```

The `toolchains.xml` file maps version/vendor criteria to a JDK installation directory:

```xml
<toolchains>
  <toolchain>
    <type>jdk</type>
    <provides>
      <version>27</version>
      <vendor>temurin</vendor>
    </provides>
    <configuration>
      <jdkHome>/opt/jdks/temurin-27</jdkHome>
    </configuration>
  </toolchain>
</toolchains>
```

The `version` and `vendor` values in toolchains are matching tokens, not a signature verification or certification mechanism for the JDK directory. The build team must still verify the contents of `jdkHome`, vendor, patch, and architecture. The toolchains file usually lives outside the repository, so document how CI provisions it.

Note on version matching: if the toolchains file is auto-generated with a full version such as `27.0.1.1+4`, requesting `<version>27</version>` may not match because Maven compares version tokens. Use a version range such as `<version>[27,28)</version>` if you want to accept any release within feature release 27; you must still verify the actual patch/vendor from the installed JDK.

Compiler plugin, Surefire, Failsafe, and Javadoc plugin may have separate toolchain configurations depending on their version. Check whether a toolchain selected at the build level is overridden by a plugin using `jdkToolchain`.

### 5.3. Inventorying Dependencies and Plugins

Useful commands:

```bash
# Effective POM: parent, profiles, properties, and plugins after Maven merges them
./mvnw help:effective-pom -Doutput=target/effective-pom.xml

# Dependency tree; also inspect transitive dependencies
./mvnw dependency:tree -Dverbose

# View runtime dependencies only
./mvnw dependency:tree -Dscope=runtime

# View build plugins/dependencies in the effective POM
./mvnw help:effective-pom
```

Read the parent POM, BOM, Maven profiles, `pluginManagement`, build extensions, and directly declared plugins. `dependency:tree` does not replace inventorying Maven plugins: compiler plugin, Surefire, Failsafe, Enforcer, Shade/Assembly, Javadoc, Jib, and internal plugins have their own lifecycles.

Record:

- Maven version and wrapper distribution.
- Compiler plugin version, compiler JDK, release target, and compiler arguments.
- Surefire/Failsafe version, test JVM/toolchain, fork mode, and `argLine`.
- Annotation processor dependencies, processor classes, and processor paths.
- Maven extensions in `.mvn/extensions.xml`.
- Parent POM/BOM and centrally managed dependency versions.
- Whether plugin versions are pinned or left to Maven's defaults.

Do not take a plugin version from an old example and assume it works with JDK 27. Check the compatibility matrix and release notes of each plugin in use.

## 6. Inventorying Gradle: Wrapper, Client JVM, Daemon JVM, and Toolchains

Gradle can use multiple JVMs within a single build:

| JVM | Role | Selection Source |
| --- | --- | --- |
| Gradle client JVM | Runs the wrapper/client when invoking `gradlew` | `JAVA_HOME`, `PATH`, or IDE. |
| Gradle daemon JVM | Runs the build engine, project configuration, and tasks | Daemon JVM criteria, `org.gradle.java.home`, Tooling API, or client launch JVM. |
| Java compiler toolchain | Runs `javac` for `JavaCompile` tasks | `java.toolchain` or per-task `JavaCompiler`. |
| Test/JavaExec launcher | Runs tests or applications in tasks | `Test.javaLauncher`, `JavaExec.javaLauncher`. |
| Javadoc toolchain | Runs `javadoc` | `Javadoc.javadocTool`. |

Run the following commands:

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration annotationProcessor
./gradlew buildEnvironment
```

On Windows, use `gradlew.bat` instead of `./gradlew`.

Inspect these files:

```text
gradle/wrapper/gradle-wrapper.properties
gradle/gradle-daemon-jvm.properties
gradle/libs.versions.toml
gradle.lockfile (if dependency locking is enabled)
gradle/verification-metadata.xml (if dependency verification is used)
gradle.properties
build.gradle / build.gradle.kts
settings.gradle / settings.gradle.kts
```

`gradlew --version` confirms the Gradle distribution and JVM environment for the current invocation. `javaToolchains` lists the toolchains Gradle detects. With current Gradle, `gradle/gradle-daemon-jvm.properties` can pin the daemon JVM version/vendor and should be committed so developers and CI use the same criteria. This file is separate from `java { toolchain { ... } }`, which controls the compiler/test/Javadoc per task.

Kotlin DSL example:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

In this example, the compiler toolchain is JDK 27, the bytecode/API target is Java 17, and the test launcher is Java 21. These are three independent values and must be clearly recorded in the inventory.

For plugins, inspect `plugins {}`, plugin markers/versions, `buildscript` classpath, convention plugins in `buildSrc` or included builds, and version catalogs. The `dependencies` commands do not always show full plugin resolution; `buildEnvironment` helps inspect the buildscript classpath. Use `dependencyInsight` to trace why a transitive dependency was selected:

```bash
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

## 7. Inventorying Annotation Processors and Code Generators

Annotation processors, compiler plugins, and code generators are part of the **build toolchain**. They can execute code during the build process and generate sources/resources. Do not treat them as ordinary runtime dependencies.

Check:

- Maven 3 / Compiler Plugin 3.x: `annotationProcessorPaths`, `annotationProcessors`, compiler arguments, and `proc`.
- Maven 4 / Compiler Plugin 4.x: processor dependencies with type `processor`, `classpath-processor`, or `modular-processor`.
- Gradle: `annotationProcessor`, `testAnnotationProcessor`, and per-source-set processor paths.
- External generators outside the compiler: OpenAPI/Swagger, protobuf, gRPC, Avro, QueryDSL, MapStruct, Lombok, Kotlin KAPT/KSP, and internal source-generating plugins.

JDK 23 and later no longer scan the classpath by default and automatically run every annotation processor. Processors must be configured explicitly. Pin versions, specify allowed processors, and verify processor compatibility with the target compiler JDK. On Maven 4/Compiler Plugin 4.x, processor dependency types are the new mechanism; the older `annotationProcessorPaths` configuration from plugin 3.x is marked deprecated in plugin 4.x.

A processor inventory should include columns for: processor class name, artifact/version, processor path, main/test source set, compiler JDK, output directory, owner, and rationale. Also record whether generated sources are committed to Git or generated on every build.

## 8. Preview Features, Incubator Modules, and Module Flags

Do not lump all "experimental" flags into one category. Preview features and incubator APIs have different lifecycles and activation mechanisms.

| Type | Indicators in Source/Build | Typical Activation | Risk |
| --- | --- | --- | --- |
| Preview language/API feature | JEP marked Preview; compiler reports preview feature usage | `javac --enable-preview --release 27`; runtime `java --enable-preview` | Tied to the exact JDK release; may change or be withdrawn. |
| Incubator module/API | `jdk.incubator.*` package/module, JEP marked Incubator | `--add-modules jdk.incubator.<name>` at compile/run; module descriptor may `requires` that module | API may change significantly or be removed before finalization. |
| Stable Java SE API | Present in Java SE API specification | No preview flag needed | Still requires checking deprecated/removed APIs and behavior changes. |
| JDK internal API | `sun.*`, `com.sun.*`, or `jdk.internal.*` not publicly exported | May have temporary `--add-exports`/`--add-opens` | Not an API contract; may be encapsulated or changed. |

Search across the repository and pipeline:

```bash
grep -RInE -- '--enable-preview|--add-modules|jdk\.incubator\.|--add-exports|--add-opens|--patch-module' \
  pom.xml .mvn gradle build.gradle* settings.gradle* src .github Dockerfile* 2>/dev/null
```

On PowerShell:

```powershell
Get-ChildItem -Recurse -File |
  Select-String -Pattern '--enable-preview|--add-modules|jdk\.incubator\.|--add-exports|--add-opens|--patch-module'
```

The search command is only a screening step. Also inspect CI workflows, shell scripts, Docker `ENTRYPOINT`, Helm values, Kubernetes `command`/`args`, systemd units, and environment variables in deployment environments. `--add-exports` opens module-level package access; `--add-opens` opens a package for deep reflection at runtime. Record the source module, package, target module, and call sites requiring access.

For JDK 27 preview features, the flag must appear at both compile time and runtime, including the test JVM if tests run preview code. Previews from JDK 26 cannot automatically be used when running JDK 27; code must be migrated according to the JEP and recompiled with the matching JDK. For incubator modules, `--add-modules` is not synonymous with `--enable-preview`; do not add the preview flag if the feature is only an incubator module.

## 9. Inventorying JDK Internal APIs and APIs Scheduled for Removal

Internal APIs may work on one JDK release and fail on another. They do not carry compatibility guarantees like Java SE APIs. Find static dependencies in compiled artifacts with `jdeps`:

```bash
# Analyze internal JDK APIs in a JAR
jdeps --jdk-internals --recursive app.jar

# Inspect module dependencies usable to build a runtime image
jdeps --print-module-deps --recursive app.jar

# Analyze a multi-release JAR for the target release
jdeps --multi-release 27 --jdk-internals --recursive app.jar
```

`jdeps` analyzes bytecode dependencies; it cannot completely find every call made via reflection, dynamically generated class names, JNI, or external configuration. The Oracle JDK 27 Migration Guide emphasizes that reflective access to internal APIs may not be detected by `jdeps`. Therefore, combine source searches, dependency checks, and runtime tests. Some `com.sun.*` packages contain exported APIs; only flag a dependency as internal when it is not exported/supported in the corresponding JDK API, rather than assuming every `com.sun`-prefixed package is internal.

Scan for deprecated Java SE APIs, especially APIs marked for removal:

```bash
# Scan the artifact and appropriate dependency classpath
jdeprscan --for-removal --class-path "lib/*" app.jar

# List APIs marked for removal in Java SE 27
jdeprscan --release 27 -l --for-removal
```

`jdeprscan` only reports deprecated APIs belonging to Java SE; it does not report deprecated APIs of third-party libraries. Review dependency changelogs separately. When upgrading, also cross-check JDK 27's Removed APIs section because several APIs were removed in JDK 26/27 rather than merely deprecated.

If `--add-exports` or `--add-opens` remains, record the module/package, target module, call site, reason, owner, and removal target date. These are narrow workarounds, not a way to turn an internal API into a stable API. The `--illegal-access` flag is obsolete and ignored; do not keep it as a solution for strong encapsulation.

## 10. Inventorying JVM Flags and Configuration Sources

JVM flags can originate from multiple layers. Do not read only the Dockerfile or the final `java` command.

| Source | Configuration to Inspect |
| --- | --- |
| Command line | `-Xms`, `-Xmx`, `-XX:*`, `-D*`, `-Xlog`, `--add-opens`, `--enable-preview`. |
| Java launcher environment | `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`. |
| Wrapper/service script | `JAVA_OPTS` if expanded by the script, `exec java` arguments, shell entrypoint. |
| Maven | `MAVEN_OPTS`, `.mvn/jvm.config`, `.mvn/maven.config`, `MAVEN_ARGS`. |
| Gradle | `GRADLE_OPTS`, `JAVA_OPTS`, `org.gradle.jvmargs`, `org.gradle.java.home`. |
| Gradle user home/IDE | `gradle.properties`, Gradle JVM in IDE, Tooling API, daemon JVM criteria. |
| Container/orchestrator | Docker `ENTRYPOINT`/`CMD`, environment, Kubernetes `command`/`args`, Helm values, ConfigMap/Secret. |
| Service manager | systemd unit, environment file, Windows service wrapper, or cloud runtime configuration. |

The JDK 27 launcher reads `JDK_JAVA_OPTIONS` and prepends those arguments before the command line. `JAVA_TOOL_OPTIONS` can also inject JVM options when the VM is created. Consequently, the startup command in source control may not represent the full effective runtime configuration.

Do not record secret values in the inventory or public logs. `-D` may contain application-defined tokens/passwords; `jcmd VM.command_line` and `VM.system_properties` can expose sensitive data. Store redacted versions and handle raw artifacts according to security policy.

### 10.1. Inspecting Flags of a Running JVM

On a host or inside a container with JDK tools:

```bash
# List visible JVMs
jcmd -l

# Replace <pid> with the PID of the process to inspect
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.system_properties
jcmd <pid> GC.heap_info
```

`VM.command_line` displays the launch command, `VM.flags -all` shows current flag values, `VM.system_properties` shows system properties, and `GC.heap_info` provides heap information. `jcmd` must run on the same machine and under the same effective user/group as the JVM. In containers, the PID namespace may differ from the host; if processes are not visible, run the tool inside the container or use the appropriate PID namespace. Minimal runtime images may not include `jcmd`.

When you need to see flags selected by startup ergonomics:

```bash
java -XX:+PrintCommandLineFlags -version
```

This shows flags chosen by JVM ergonomics; it does not replace `jcmd` for reading the configuration of a running production process.

### 10.2. GC and Memory in Containers

Record:

- Selected collector and related flags: G1, Parallel, ZGC, or another collector supported by the JDK/runtime.
- `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage`, `-XX:InitialRAMPercentage` if set.
- `-XX:MaxMetaspaceSize`, direct memory, thread stack, code cache, and native memory tracking if configured.
- GC logging, log rotation, JFR recording, heap dump path, and `OnOutOfMemoryError` handler.
- CPU quota, memory limit/request, cgroup/container runtime, and `-XX:ActiveProcessorCount` if set.

In HotSpot JDK 27, G1 is the default collector. Do not add `-XX:+UseG1GC` out of habit without a specific requirement; record the actual collector and force a selection only when workload benchmarks prove it necessary. `-XX` options are HotSpot-specific, not Java SE APIs, and can change between VM releases.

On Linux, HotSpot container support is enabled by default so the JVM detects the memory and processor resources allocated to the container. JDK 27 documents the default `-XX:MaxRAMPercentage` as 25%. Do not treat 25% as optimal sizing for every service; record the effective value and measure within real container limits. Heap must not occupy all container memory because the JVM also needs metaspace, code cache, direct/native buffers, thread stacks, native libraries, and memory-mapped regions.

To diagnose container detection:

```bash
java -Xlog:os+container=trace -version
```

And to inspect GC during trial runs:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

Prefer unified logging `-Xlog` on current JDKs. Do not copy legacy GC flags that were deprecated, obsolete, or removed from scripts of earlier JDKs. Run the application with JDK 27 and check startup warnings; a warning about an obsolete option means that setting may be ignored.

## 11. Inventorying Containers and Production Runtime Images

Separate the build image from the runtime image. The build stage can contain the JDK, Maven/Gradle, compiler, sources, and test tools; the runtime stage needs only the runtime and artifact. Do not assume the JDK in the build stage is the production runtime.

Example multi-stage structure:

```dockerfile
ARG BUILD_IMAGE=eclipse-temurin:27-jdk
ARG RUNTIME_IMAGE=eclipse-temurin:27-jre

FROM ${BUILD_IMAGE} AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw --batch-mode verify

FROM ${RUNTIME_IMAGE} AS runtime
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

This structure is illustrative; in deployment, pin images by digest or your organization's immutable tag mechanism, choose a specific vendor/OS/architecture, and update digests per security policy. Do not use a floating tag without recording the deployed digest.

Inventory these fields:

- Build-stage and runtime-stage images, registry, tag, and digest.
- JDK/JRE/custom `jlink` image; vendor, patch, OS, architecture, and libc.
- Entrypoint, command, working directory, user UID/GID, and environment.
- CPU/memory requests/limits, writable/read-only filesystem, temporary directory, and mounted volumes.
- CA certificates, timezone data, locales, fonts, native libraries, and agents needed at runtime.
- Runtime flags, environment variables, secrets injection, and health/readiness probes.
- SBOM, image scans, base-image update policy, and how images are rebuilt when the JDK receives security updates.

A JRE/runtime image may lack `javac`, `jcmd`, `jmap`, or other diagnostic tools. If the production image lacks tools, establish beforehand how diagnostics will be collected via a sidecar/ephemeral debug container, host tooling, JFR, or a compatible diagnostic image. Do not add the full JDK just to run one check command without evaluating cost and attack surface.

### 11.1. Inspecting Actual Images and Runtimes

```bash
# Image metadata and architecture
docker image inspect registry.example.com/team/app:27

# Entrypoint, command, and image ID of a running container
docker inspect <container> --format '{{.Image}} {{json .Config.Entrypoint}} {{json .Config.Cmd}}'

# Verify Java inside the container
docker exec <container> java --version
```

If the image has no shell or `java` is not on `PATH`, use the image's exact entrypoint/runtime path or inspect the manifest and build metadata. Do not infer the runtime version solely from the Dockerfile because deployments can override the image, command, args, or environment.

### 11.2. Custom Runtime Images with `jlink`

For modular applications, `jdeps --print-module-deps` can help identify the JDK modules needed for a runtime image. After verifying service providers, reflection, resource bundles, and dynamically loaded modules, create the image with `jlink`:

```bash
# Suggest a list of modules to review
jdeps --print-module-deps --recursive app.jar

# Example creating a runtime image after confirming the module list
jlink \
  --add-modules java.base,java.logging,java.sql \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output runtime-image

runtime-image/bin/java --version
runtime-image/bin/java --list-modules
```

The module list above is only an example. Do not copy it verbatim without checking against your application. `jdeps` does not automatically detect every module used via reflection or dynamic class names. `jlink` produces a runtime image tied to a specific JDK, OS, and architecture; the deployment team must update the image when the JDK receives security patches.

If using `jpackage`, record the JDK used to build the package and the bundled runtime image. `jpackage` builds platform-specific packages; Windows, Linux, and macOS packages must be built on their respective platforms.

## 12. Inventorying CI and Deployment Environments

CI may use runner images that differ from developer laptops and production. Each job should record:

- Runner/agent image, OS version, architecture, and container digest.
- JDK distribution, full version, patch, vendor, and installation method.
- Maven/Gradle wrapper version, build tool JVM, and project toolchain.
- Compiler release, preview/incubator flags, processor paths, and test runtime.
- Caches for JDK, dependencies, Maven local repository, or Gradle user home.
- Environment variables affecting JVM/build, secrets injection, and startup scripts.
- Produced artifact/container digest and deployed digest.

GitHub Actions example using `setup-java` to install JDK 27:

```yaml
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '27'
          cache: maven
      - name: Show build JVM
        run: java --version && mvn --version
      - name: Verify
        run: ./mvnw --batch-mode verify
```

This example illustrates JDK declaration and does not replace your organization's policies for pinning action SHAs, runner images, and JDK patches. If using `.java-version` or `java-version-file`, verify the file contents and ensure the setup action actually reads the right file.

When multiple runtimes must be tested, use a CI matrix covering supported versions, such as the lowest committed runtime, target runtime, and newer JDK to catch compatibility warnings:

```yaml
strategy:
  matrix:
    runtime-java: ['17', '21', '27']
steps:
  - uses: actions/checkout@v7
  - uses: actions/setup-java@v6
    with:
      distribution: temurin
      java-version: ${{ matrix.runtime-java }}
  - run: java --version
  - run: ./mvnw --batch-mode verify
```

This matrix runs build/test on each JDK in the matrix. If you want to fix the compiler to JDK 27 while running tests on each runtime, install both JDKs in the job and configure compiler and test toolchains separately; do not let changing `JAVA_HOME` accidentally change the compiler as well. Record which JDK runs the tests; do not treat compiling with JDK 27 as proof of JDK 17/21 production compatibility.

## 13. Sample Inventory Template Per Service

Copy the following table into the service's upgrade record. Every value must have evidence and an owner.

| Item | Current | Target | Evidence / Path | Owner | Risk / Status |
| --- | --- | --- | --- | --- | --- |
| Developer JDK |  |  | `java --version`, `java.home` |  |  |
| CI runner JDK |  |  | Workflow/runner image |  |  |
| JVM running Maven/Gradle |  |  | `mvn -version`, `gradlew --version` |  |  |
| Compiler JDK toolchain |  |  | `toolchains.xml` / Gradle toolchain |  |  |
| `--release` target |  |  | POM/build script |  |  |
| Test JVM |  |  | Surefire/Failsafe/Test launcher |  |  |
| Maven/Gradle wrapper |  |  | Wrapper properties |  |  |
| Build plugins |  |  | Effective POM/build files |  |  |
| Runtime dependencies |  |  | Dependency tree/lockfile |  |  |
| Annotation processors |  |  | Processor path/configuration |  |  |
| Preview features |  |  | Compiler args/runtime args |  |  |
| Incubator modules |  |  | Module descriptor/flags |  |  |
| JDK internal APIs |  |  | `jdeps --jdk-internals` |  |  |
| Deprecated for removal |  |  | `jdeprscan` |  |  |
| `--add-opens`/`--add-exports` |  |  | Startup config |  |  |
| JVM/GC flags |  |  | `jcmd VM.flags -all` |  |  |
| JVM properties/env |  |  | `jcmd VM.system_properties`, env |  |  |
| Container base image |  |  | Dockerfile/image digest |  |  |
| Production runtime |  |  | Runtime `java --version` |  |  |
| Production resources |  |  | CPU/memory limits |  |  |
| CI/deploy artifact |  |  | Build record/deploy manifest |  |  |

### Risk Classification

| Level | Criteria | Action |
| --- | --- | --- |
| Blocker | API removed, processor fails to run, bytecode exceeds runtime, preview incompatible, JVM fails to start. | Do not release until a fix and passing tests prove resolution. |
| High | Internal APIs, broad `--add-opens`, incubator/preview in production, plugins/processors with unconfirmed support. | Assign owner, mitigation plan, test matrix, and due date. |
| Medium | JDK/toolchain mismatch between CI and developers, unpinned plugins, legacy GC flags, outdated container base image. | Standardize during upgrade and track drift. |
| Low | Intentional divergence that is documented and covered by tests. | Retain, document rationale, and review periodically. |

## 14. Pre-Upgrade Inventory Process

1. **Lock runtime scope:** list every service, job, CLI, test runner, worker, and deployed image.
2. **Collect actual versions:** run version commands on developer machines, CI, build tools, and production containers; record vendor, patch, and architecture.
3. **Read build configurations:** inspect wrappers, POM/Gradle builds, toolchains, compiler release, plugins, processors, and lockfiles.
4. **Scan for JDK risks:** run `jdeps`, `jdeprscan`, and search for preview/incubator/internal APIs and module flags.
5. **Collect JVM flags:** inspect configuration sources, command lines, and `jcmd` on live processes; verify GC, heap, and container awareness.
6. **Inspect runtime images:** confirm image digests, Java version inside, entrypoint, resources, and native dependencies.
7. **Build a test matrix:** compile with target JDK/toolchain, test on supported runtimes, and run integration tests on an equivalent production image.
8. **Record decisions:** every discrepancy must have an owner, resolution plan, test evidence, and review date.

Do not start by switching every JDK to the same version. First know which version executes each stage; then decide whether to unify them or maintain different toolchains/runtimes for compatibility reasons.

## 15. Completion Checklist

- [ ] Recorded JDK vendor, full version, patch, architecture, and `java.home`.
- [ ] Identified the JVM running Maven/Gradle and the JDK compiler toolchain.
- [ ] Recorded the `--release` target without confusing it with the compiler JDK version.
- [ ] Checked the JDKs running unit tests, integration tests, Javadoc, and packaging.
- [ ] Pinned the Maven/Gradle wrapper and build plugin versions.
- [ ] Inventoried compile/runtime/test dependencies, BOM, lockfile, and native dependencies.
- [ ] Listed annotation processors, code generators, and processor paths.
- [ ] Searched for `--enable-preview`, `jdk.incubator.*`, `--add-opens`, `--add-exports`, and `--patch-module`.
- [ ] Ran `jdeps --jdk-internals` and `jdeprscan` on appropriate artifacts.
- [ ] Collected JVM flags, GC, heap, system properties, and environment sources.
- [ ] Checked container memory/CPU detection and accounted for native memory headroom.
- [ ] Recorded build image, runtime image, digest, OS/architecture, and entrypoint.
- [ ] Verified the actual Java version in the production runtime.
- [ ] Recorded CI runner, JDK setup, matrix, caches, and artifact digests.
- [ ] Assigned each risk an owner, severity, plan, and verification evidence.

## References

- [Oracle Java SE 27 – JDK Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html): upgrade process, compatibility, third-party libraries, `--release`, internal APIs, and `jdeps`.
- [Oracle Java SE 27 – `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, `--enable-preview`, annotation processing, processor paths, and `JDK_JAVAC_OPTIONS`.
- [Oracle Java SE 27 – `java`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): launcher options, `JDK_JAVA_OPTIONS`, container support, GC, heap, and unified logging.
- [Oracle Java SE 27 – `jdeps`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): dependency analysis, `--jdk-internals`, `--print-module-deps`, and multi-release JARs.
- [Oracle Java SE 27 – `jdeprscan`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): scanning deprecated Java SE APIs.
- [Oracle Java SE 27 – Removed APIs](https://docs.oracle.com/en/java/javase/27/migrate/removed-apis.html): removed APIs and APIs deprecated/proposed for removal across JDK releases.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), [JDK 27.0.1.1 Release Notes](https://www.oracle.com/java/technologies/javase/27-0-1-1-relnotes.html), and [Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): patches, compatibility changes, and security updates. As of November 29, 2026, Oracle published JDK 27.0.1.1+4 on November 17, 2026.
- [Apache Maven – Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains): JDK toolchains independent of the JVM running Maven, and `toolchains.xml`.
- [Apache Maven – Maven Wrapper](https://maven.apache.org/tools/wrapper/): pinning the Maven distribution in a project.
- [Apache Maven Compiler Plugin 4.x – Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html): distinguishing Maven 3/Compiler Plugin 3.x and Maven 4/Compiler Plugin 4.x.
- [Gradle – Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html): compiler toolchain, test launcher, Javadoc tool, and `--release`.
- [Gradle – Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): client JVM, daemon JVM, and `gradle-daemon-jvm.properties`.
- [GitHub Actions – actions/setup-java](https://github.com/actions/setup-java): installing JDKs, Java version files, matrices, and Maven toolchains.
- [Oracle Java SE 27 – `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): inspecting command lines, VM flags, properties, heap, and native memory of running processes.
- [Oracle Java SE 27 – Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): JFR, JMC, and production diagnostic tools.
- [Oracle Java SE 27 – `jpackage`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html): packaging applications along with a runtime image.
- [Docker – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating the build environment from the runtime image to reduce size and attack surface.
