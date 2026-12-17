# jlink and Creating a Runtime Image from Required Modules

## 1. What Problem Does jlink Solve?

A full JDK distribution provides many modules and tools, whereas a production application typically needs only a subset of them to run. Distributing the entire JDK with every service can bloat container images with modules, headers, man pages, and development tools that the process never uses.

**jlink** is a JDK tool for linking modules into a custom runtime image. Operators specify the required root modules; `jlink` resolves module dependencies and produces a runtime image capable of running the Java application without requiring a full JDK installed on the target machine.

The resulting runtime image can:

- Reduce the size of the distributed runtime.
- Reduce the size of certain container images.
- Reduce image transfer and storage time when the runtime accounts for a significant share.
- Limit the set of modules available in the execution environment.
- Standardize the runtime shipped with the application, avoiding reliance on a host-installed JDK.

`jlink` does not compile the application into a native executable. The runtime image still contains a Java runtime and executes bytecode on the JVM. It also does not remove non-JDK dependencies, does not shrink the heap proportionally to image size, and does not guarantee faster startup if the bottleneck lies in application initialization or I/O.

## 2. JDK Modules and Runtime Images

Since the Java Platform Module System (JPMS), the Java platform is divided into named modules with explicit dependencies. A module can export packages, require other modules, or declare services it uses/provides.

Examples of modules:

| Module | Typical functionality |
|---|---|
| `java.base` | Foundational APIs such as `java.lang`, `java.util`, `java.io`, and `java.net` |
| `java.logging` | Java Logging API |
| `java.sql` | JDBC API |
| `java.naming` | JNDI |
| `java.management` | JMX and Management API |
| `java.instrument` | Instrumentation API for agents |
| `jdk.crypto.ec` | Elliptic-curve cryptographic provider in the JDK |
| `jdk.jfr` | Java Flight Recorder API and related runtime components |
| `jdk.jcmd` | `jcmd` diagnostic tool in compatible JDK images |

Modular applications can declare dependencies in `module-info.java`. Classpath applications usually lack their own module descriptor, yet the libraries and JDK APIs they use still map to platform modules.

### 2.1. Root Modules and Dependency Closure

When invoking `jlink` with `--add-modules`, the passed list constitutes the root modules. `jlink` analyzes `requires` directives and adds transitive module dependencies needed to build a valid runtime image.

For example, selecting `java.sql` brings in modules required by `java.sql` per module resolution rules. You do not have to manually list every transitive dependency.

However, dependencies invoked via reflection, class names read from configuration, `ServiceLoader`, or native integration may not appear in the static dependency graph. The runtime builder must still verify actual features.

### 2.2. Runtime Images Do Not Include the Application by Default

`jlink` creates a runtime image from JDK modules. It does not automatically package the application JAR, configuration, third-party libraries, or application-specific native libraries.

Typically, the build pipeline builds the runtime image first, then packages the runtime image alongside the application artifact into a container or distribution directory.

## 3. Checking Available Modules in the JDK

Before creating an image, identify the source JDK:

~~~bash
java -version
jlink --version
java --list-modules
~~~

These commands confirm the runtime version and available module list. `jlink` typically pulls modules from the `jmods` directory of the corresponding JDK. Therefore, use `jlink` from the exact JDK build you want to standardize as the runtime.

Do not take `jlink` from a different JDK version or vendor and arbitrarily link modules. The runtime image must align with the JDK module set and target platform.

## 4. Identifying Modules Needed by the Application

Three information sources are commonly combined:

1. Module descriptors of the application and modular libraries.
2. Static dependency analysis via `jdeps`.
3. Testing dynamic features in a production-like environment.

### 4.1. Using jdeps as a Starting Point

For a classpath JAR, you can run:

~~~bash
jdeps --print-module-deps --ignore-missing-deps app.jar
~~~

Or inspect module dependencies in more detail:

~~~bash
jdeps --list-deps app.jar
~~~

`jdeps` analyzes bytecode and recognizable references to infer required JDK modules. For modular applications, it can also inspect module descriptors and the module path.

Do not treat `jdeps` output as an absolute exhaustive list. Static analysis can miss:

- Classes loaded via `Class.forName` with names from configuration files.
- Service providers discovered at runtime.
- JDBC drivers registered via service descriptors.
- Security providers or plugins loaded by configuration.
- Reflection and dynamic proxies.
- JNI/FFM and native libraries.
- Code paths invoked only in production.

If using `--ignore-missing-deps`, inspect warnings and address skipped dependencies. This flag does not make dependencies disappear; it merely lets analysis proceed when unresolved references exist.

### 4.2. Module Descriptors

For modular applications, `module-info.java` describes static dependencies:

~~~java
module com.example.orders {
    requires java.logging;
    requires java.sql;

    exports com.example.orders.api;
}
~~~

`requires` declarations express module dependencies at the module-system level. Still, code may use reflection or service loading; inspect dynamic loading paths as well.

### 4.3. Feature-Based Verification

List the features the application uses and verify the runtime image includes corresponding modules:

| Feature | Modules to review |
|---|---|
| JDBC | `java.sql` and third-party modules/drivers |
| JNDI | `java.naming` |
| JMX | `java.management`; may also need `jdk.management` |
| Java agent | `java.instrument` |
| JFR | `jdk.jfr` |
| TLS using EC ciphers/keys | `jdk.crypto.ec` |
| XML APIs and parsers | Relevant JDK modules and actual providers |
| AWT/Swing or fonts | `java.desktop` and required system resources |
| Extended locales | `jdk.localedata` |

This is a verification checklist, not a mandatory mapping for every application. Providers and libraries can alter the actual modules required.

## 5. Creating a Minimal Runtime Image

Example for an application using logging and JDBC:

~~~bash
jlink \
  --add-modules java.base,java.logging,java.sql \
  --output runtime-image
~~~

`jlink` resolves module dependencies and creates the `runtime-image` directory. You can run Java from the generated image:

~~~bash
./runtime-image/bin/java -version
./runtime-image/bin/java --list-modules
~~~

On Windows, the executable resides in `bin` as `java.exe`. Paths and shell syntax vary by operating system.

### 5.1. Selecting Root Modules

Start with the module list inferred from `jdeps`, module descriptors, and feature requirements. Then add verified dynamic modules.

Do not add every module just to silence errors if the goal is a minimal runtime. Conversely, do not omit a module simply because a basic smoke test did not touch that feature.

### 5.2. Using Aggregate Modules

Aggregate modules such as `java.se` bundle many Java SE modules. Choosing an aggregate module simplifies configuration, though the runtime image will be larger than a tailored module list.

This is a reasonable choice when compatibility outweighs size or when the exact module set cannot yet be pinpointed. Once operational data is available, you can narrow it down and re-test.

## 6. Options to Reduce Runtime Image Size

`jlink` offers options to strip documentation or information unnecessary for normal runtime.

| Option | Effect | Notes |
|---|---|---|
| `--strip-debug` | Strips debug information from supported components | Can affect deep debugging capability |
| `--no-man-pages` | Excludes man pages | Does not affect normal Java execution |
| `--no-header-files` | Excludes C header files | Suitable for runtimes not used for JNI development |
| `--compress=2` | Compresses runtime resources at supported levels | May trade CPU/space at access time |
| `--strip-native-commands` | Strips certain unneeded native commands | Check operational tooling before omitting |
| `--include-locales` | Keeps only specified locales in supported configurations | Requires `jdk.localedata` and an accurate locale list |

Example:

~~~bash
jlink \
  --add-modules java.base,java.logging,java.sql \
  --strip-debug \
  --no-man-pages \
  --no-header-files \
  --compress=2 \
  --output runtime-image
~~~

Options can vary across JDK versions/vendors. Check `jlink --help` on the exact JDK used for building.

### 6.1. Compression and Startup

Compressing the runtime image can reduce storage/transfer size, though it may increase decompression or resource access work depending on deployment. Do not infer that a smaller image always makes process startup faster.

Measure image size, pull time, startup, and CPU separately. In environments where images are already cached on nodes, pull gains may be smaller than during scale-out to fresh nodes.

### 6.2. Locale Data

Some applications require extended locale data to format dates, numbers, currencies, or collations. If a runtime image is made too small and lacks `jdk.localedata` or needed locales, behavior can differ between development and production.

If using `--include-locales`, verify all actually supported locales. Do not strip locales based solely on the container's default language.

## 7. Service Binding and ServiceLoader

The Java service provider mechanism allows modules to declare services and providers. Applications can discover providers at runtime via `ServiceLoader`.

`jlink`'s `--bind-services` option instructs the tool to link required providers per service binding when building the runtime image. This can pull additional provider modules into the image.

Example:

~~~bash
jlink \
  --add-modules java.base,java.sql \
  --bind-services \
  --output runtime-with-services
~~~

Do not enable `--bind-services` blindly. It can pull in extra modules and bloat the image. Inspect which providers are discovered, which ones the app truly needs, and dependency service descriptors.

`ServiceLoader` can also discover providers from third-party libraries on the classpath. `jlink` does not automatically package all those dependency JARs.

## 8. Launchers for the Application

A runtime image can include a custom launcher script to invoke Java with the proper classpath, module path, and main class.

Example Linux script:

~~~bash
#!/bin/sh
APP_HOME="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
exec "$APP_HOME/runtime/bin/java" \
  -cp "$APP_HOME/app/app.jar:$APP_HOME/app/lib/*" \
  com.example.Main "$@"
~~~

Scripts must adjust separators per OS. Windows uses semicolons in classpaths; Linux/macOS typically use colons.

For modular applications, you can use the module path and main module:

~~~bash
runtime-image/bin/java \
  --module-path app-modules \
  --module com.example.orders/com.example.orders.Main
~~~

`jlink` also supports launcher options for modules in appropriate configurations. Use accurate `module/main class` syntax and verify the generated command.

### 8.1. Passing JVM Options

The launcher should allow configuring heap, GC, logging, JFR, and system properties per environment. Avoid hard-coding production values into the runtime image if they must adapt to container limits or workloads.

Example:

~~~bash
exec "$JAVA_HOME/bin/java" \
  -XX:MaxRAMPercentage=65 \
  -Xlog:gc*:file=/var/log/app/gc.log:time,uptime,level,tags \
  -jar "$APP_HOME/app.jar"
~~~

The heap percentage value is illustrative. Leave headroom for Metaspace, thread stacks, direct buffers, code cache, and native memory.

## 9. Native Libraries and Platform Compatibility

`jlink` builds a runtime image for the platform supported by the source JDK. The runtime image contains native libraries for the JVM and corresponding JDK modules.

If the application uses JNI/FFM or third-party native libraries, copy the right binaries into the final image and ensure compatibility:

- OS and ABI.
- CPU architecture.
- Required `libc` or runtime libraries.
- Shared library dependencies.
- Read/execute permissions and loader paths.

A runtime image built on Linux cannot be assumed usable on Windows. An image for x86-64 cannot be assumed usable on ARM64.

### 9.1. Inspecting Dynamic Libraries

On Linux, tools like `ldd` can inspect shared library dependencies of native executables/libraries. Never run `ldd` on untrusted binaries; for untrusted artifacts, use safer ELF analysis tools per security policy.

In minimal containers, missing `libc` compatibility, CA certificates, or native libraries can prevent the JVM or application libraries from starting even when all Java modules are present.

### 9.2. TLS and Security Providers

HTTPS applications may require matching security providers and algorithms. For example, some TLS key exchanges or certificates using elliptic curves require the provider in `jdk.crypto.ec`.

If a provider is missing, certain TLS endpoints can fail while others still succeed. Test TLS against production's actual certificates, ciphers, and protocols.

Do not arbitrarily drop security providers or alter `java.security` just to save a few MB of runtime image size.

## 10. Diagnostics in Minimal Runtime Images

A runtime image contains only linked modules. Diagnostic tools like `jcmd`, `jstack`, `jmap`, or `jfr` may be absent if corresponding modules or tools are not included in the image.

Before removing JDK tools, check whether production workflows require:

- Thread dumps during deadlocks or starvation.
- Heap dumps upon `OutOfMemoryError`.
- JFR recordings to analyze CPU, allocation, and threads.
- GC logs to analyze pauses and memory pressure.
- Diagnostic attach via `jcmd`.

You can add appropriate tool modules to the runtime image or provide a diagnostics container/image compatible with the process. Attach workflows also depend on permissions, namespaces, filesystems, and JDK build.

Do not assume any arbitrary `jcmd` from another JDK can safely attach to any JVM. Tools and target runtimes should be compatible.

## 11. Verifying the Runtime Image After Creation

A runtime image that builds cleanly does not prove the production application runs properly. Multi-layer verification is needed.

### 11.1. Verify the Module Set

~~~bash
runtime-image/bin/java --list-modules
~~~

Compare the list against required modules. If the application needs extra runtime tools, verify their corresponding modules.

### 11.2. Run Smoke Tests

~~~bash
runtime-image/bin/java \
  -cp "app.jar:lib/*" \
  com.example.Main
~~~

Smoke tests must exercise critical features: configuration, logging, TLS, databases, serialization, service providers, reflection, and native libraries if used.

### 11.3. Run Integration Tests

Verify:

- Startup and readiness.
- Primary APIs or jobs.
- JDBC drivers and database connectivity.
- TLS trust store and providers.
- Locale/date/number formatting.
- JMX/metrics/APM agents if used.
- JFR/GC logging/thread dumps per operational runbooks.
- Shutdown signals and cleanup.

Test on the final runtime image, not only on the JDK build stage.

### 11.4. Using Logs When Modules Are Missing

When a class or provider is missing, errors can surface as `ClassNotFoundException`, `NoClassDefFoundError`, `ServiceConfigurationError`, or provider-specific errors.

Read stack traces and class loading logs to identify missing classes/modules. Do not add every module by guesswork; pinpoint the dependency and rebuild the image.

## 12. jlink in Multi-Stage Container Builds

A common pattern uses a full JDK in the build stage and a custom runtime image in the final stage.

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY . .
RUN ./mvnw -q package
RUN jdeps --print-module-deps --ignore-missing-deps target/app.jar > modules.txt
RUN jlink --add-modules "$(cat modules.txt),jdk.crypto.ec" \
    --strip-debug --no-man-pages --no-header-files \
    --output /opt/runtime

FROM debian:bookworm-slim
WORKDIR /app
COPY --from=build /opt/runtime /opt/java
COPY --from=build /src/target/app.jar /app/app.jar
ENTRYPOINT ["/opt/java/bin/java", "-jar", "/app/app.jar"]
~~~

This is a structural example, not a verbatim Dockerfile. The module list from `jdeps` must be reviewed; appending `jdk.crypto.ec` is valid only when the app needs that provider. Copy required dependency JARs, native libraries, CA certificates, and resources into the final stage.

### 12.1. Keeping Build and Runtime Consistent

Use the same JDK vendor/version/build for `jdeps` and `jlink`. The final image should use a base OS compatible with the runtime image and native libraries.

If building on one OS and running on another, verify ABI and native dependencies. For multi-architecture images, build separate runtime images per architecture.

### 12.2. Leveraging Cache Without Reusing Stale Module Lists

You can separate dependency resolution and application compilation into layers for caching. Yet whenever dependencies or the JDK change, module analysis and `jlink` output must be regenerated.

Store the module list with build metadata so reviewers know which dependencies produced the runtime image.

## 13. Measuring jlink Benefits

Do not compare only runtime directory size. Measure the full distribution and operation lifecycle:

| Metric | Meaning |
|---|---|
| Runtime image size | Size of the custom runtime |
| Container image size | Total image including OS, runtime, app, and dependencies |
| Compressed transfer size | Actual data transferred across registry/network |
| Image pull duration | Time to download image onto a node |
| Process-to-ready | Time from process creation to readiness |
| First-request latency | Detects lazy initialization or cold paths |
| RSS/PSS | Process memory and shared portion |
| Heap/native memory | Memory usage inside JVM and native libraries |
| Build duration | Cost of generating the runtime image |

If the runtime image shrinks by 100 MB yet the container image shrinks by only 5 MB because application dependencies dominate, distribution savings may be smaller than expected.

### 13.1. Comparing Under Equivalent Conditions

1. Use the same application artifact and dependencies.
2. Use the same JDK vendor/build and container limits.
3. Keep JVM flags and startup configuration unchanged.
4. Compare image size and compressed transfer size.
5. Measure cold pull and warm cache separately.
6. Measure readiness and first request multiple times.
7. Measure throughput/latency after warm-up.
8. Verify diagnostics and security behavior.

`jlink` mainly changes the set of distributed modules. If the runtime module set does not affect hot code paths, steady-state performance may remain virtually unchanged.

## 14. Common Errors When Using jlink

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| Runtime image fails to build | Non-existent module or unresolved dependency | Check JDK module list and `jlink` error |
| App reports missing class | Missing module or JAR dependency | Stack trace, `jdeps`, class loading |
| `ServiceLoader` finds no provider | Provider module not linked or missing JAR/provider | Service descriptor, `--bind-services`, runtime classpath |
| HTTPS/TLS fails on some algorithms | Missing security provider or CA certificates | Provider list, `jdk.crypto.ec`, trust store |
| Incorrect locale formatting | Missing locale data | `jdk.localedata` and locale configuration |
| Native library fails to load | Missing binary or wrong ABI/dependencies | OS loader, `ldd`, architecture |
| Cannot capture thread/heap dumps | Runtime image lacks tool or attach blocked | `jdk.jcmd`, permissions, and namespaces |
| Smaller image, unchanged startup | Bottleneck in app initialization or remote I/O | Startup markers, JFR, readiness timing |
| Works locally, fails in container | Missing OS library, CA, permissions, or filesystem | Final image integration test |

## 15. Security and Operating Runtime Images

A minimal runtime image reduces distributed modules and packages, though it does not automatically secure an application. You must:

- Apply JDK security fixes and rebuild the runtime image.
- Select minimal modules based on actual features, avoiding arbitrary removal of security providers.
- Verify CA certificates and trust stores.
- Run processes as a non-privileged user where appropriate.
- Ensure log, temp, and dump directories have proper permissions.
- Exclude compilers, source, secrets, or build credentials from the final image.
- Scan the OS base image, native libraries, JARs, and runtime.
- Retain an SBOM or module/dependency manifest for traceability.

When upgrading the JDK, rebuild the runtime image from the new JDK, run smoke/integration tests, and re-benchmark.

## 16. Repeatable Workflow for Creating a Runtime Image

1. Lock JDK vendor/version/build and target OS/architecture.
2. Build application artifacts and dependencies.
3. Read module descriptors and run `jdeps`.
4. Add verified dynamic dependencies.
5. Decide whether to include `--bind-services`, locale data, and diagnostic modules.
6. Create the runtime image with `jlink`.
7. Package runtime, application JAR, dependencies, and native libraries.
8. Run smoke/integration tests inside the final image.
9. Verify TLS, locales, service providers, native calls, and diagnostics.
10. Measure image size, pull time, readiness, memory, and steady state.
11. Record the module list, JDK build, command line, and image digest.
12. Rebuild the image whenever JDK, dependencies, or target platform change.

~~~mermaid
flowchart TD
    A[Lock JDK and target platform] --> B[Build app and dependencies]
    B --> C[jdeps and module descriptors]
    C --> D[Review dynamic dependencies]
    D --> E[jlink builds runtime image]
    E --> F[Package final image]
    F --> G[Smoke and integration tests]
    G --> H{All features working?}
    H -->|No| I[Add module or native dependency]
    I --> E
    H -->|Yes| J[Measure size, startup, memory, and steady state]
    J --> K[Version artifact and deploy]
~~~

## 17. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| `jlink` compiles Java into a native executable | `jlink` builds a runtime image containing the JVM and selected modules |
| `jlink` automatically packages application JARs | Applications and dependencies must be packaged separately |
| `jdeps` always finds every required module | Reflection, `ServiceLoader`, and dynamic loading can be missed |
| Adding `java.base` alone runs every application | Applications may need many other modules and providers |
| `--bind-services` always produces a better image | It may pull in unneeded provider modules |
| Smaller image means proportionally lower RSS | Runtime distribution size differs from process memory footprint |
| A Linux runtime image works on Windows/ARM | Images depend on OS, architecture, and native ABI |
| Dropping JDK tools has no production impact | You may lose local `jcmd`/JFR/diagnostics capability |
| Missing modules should be fixed by adding all modules | Identify specific dependencies and rebuild the image in a controlled way |
| Building a runtime image cleanly means the app is compatible | Dynamic features, TLS, locales, native libraries, and diagnostics must be tested |

## 18. Self-Check Questions

1. What artifact does `jlink` produce, and how does it differ from Native Image?
2. What are root modules and dependency closure?
3. What can `jdeps` analyze, and which dependencies can it miss?
4. Why do reflection and `ServiceLoader` require dedicated testing?
5. When should an aggregate module like `java.se` be used?
6. What do `--strip-debug`, `--no-man-pages`, `--no-header-files`, and `--compress` affect?
7. What does `--bind-services` do, and why can it enlarge the runtime image?
8. Why must TLS, locales, and native libraries be verified on the final image?
9. When should `jdk.jfr` or `jdk.jcmd` be included in the runtime image?
10. How do you design a multi-stage build to create reproducible runtime images?
11. Which metrics prove `jlink` benefits distribution and startup?
12. Design a troubleshooting workflow when an app runs on a full JDK but fails on a minimal runtime image.

## 19. Key Takeaways

`jlink` links JDK modules into a custom runtime image; it still runs bytecode on the JVM and does not package application dependencies automatically. Identify modules using module descriptors, `jdeps`, and dynamic feature testing; pay special attention to reflection, `ServiceLoader`, TLS providers, locales, JNI/FFM, and diagnostics. Compression/documentation-stripping flags shrink distribution size without guaranteeing RSS or steady-state improvements. Runtime images depend on JDK build, OS, architecture, and native ABI. Build images in a repeatable pipeline, test inside the final container image, store the module manifest, and measure image size, pull time, readiness, first request, memory, and steady state before deployment.
