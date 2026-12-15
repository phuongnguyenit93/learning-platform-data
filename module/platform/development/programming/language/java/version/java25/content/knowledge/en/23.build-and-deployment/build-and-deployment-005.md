# Verifying JAR, Module, Runtime Image, and Container Packaging on JDK 25

A Java application may run fine inside an IDE yet fail after packaging due to missing dependencies, missing modules, unfound service providers, missing native libraries, or a runtime image lacking necessary locale data. When placing the application into a container, CPU/memory limits, file write permissions, and container stop signals also directly affect how the JVM operates.

This lesson belongs to the **Build and Deployment** chapter of the **Java 25** module (JAVA_VERSION_JAVA25), covering the topic **"Verifying JAR, module, runtime image, and container packaging on JDK 25."** Content progresses from JAR artifacts, module graphs, and dependency analysis to runtime images via jlink and application packages via jpackage, then inspects container images and JVM behavior under resource limits. Examples use JDK 25 tools and current packaging practices.

## 1. Choosing the right artifact type for the deployment model

Not every Java application needs a modular JAR or custom runtime. Choose the format based on how the application will be run and distributed:

| Output | Contents | When appropriate |
| --- | --- | --- |
| Executable JAR | Classes, resources, and a manifest specifying the main class | Application runs on an existing Java runtime |
| JAR + dependency directory | Main JAR and separate dependencies in a lib directory | Wanting to control, update, and inspect individual artifacts |
| Modular JAR | JAR with module-info.class declaring requires, exports, uses, provides | Application needs module boundaries and module resolution |
| Custom runtime image | JVM runtime containing only selected modules, created by jlink | Wanting to package a runtime tailored to the application |
| Self-contained application image/package | Launcher, application, and runtime packaged by jpackage | Distributing an application with OS-specific launchers or installers |
| Container image | Java artifact and runtime inside an OCI image | Deploying via Docker/Kubernetes or container platforms |

```mermaid
flowchart TD
    A["Source + dependencies"] --> B["Build and verify JAR"]
    B --> C{"Deployment target"}
    C -->|Existing JVM| D["JAR / modular JAR"]
    C -->|Custom runtime| E["jdeps + jlink"]
    C -->|Installer / app bundle| F["jpackage"]
    C -->|Container platform| G["OCI image"]
    E --> H["Test runtime image"]
    F --> H
    D --> I["Launch smoke test"]
    H --> J["Integration and platform tests"]
    G --> J
    I --> K["Release artifact"]
    J --> K
```

Each tool has a distinct role:

- **jar** creates, lists, validates, and describes JARs.
- **jdeps** analyzes dependencies across classes, packages, and modules.
- **jlink** links modules into a custom Java runtime image.
- **jpackage** creates an application image or native package with a bundled runtime.
- **Docker/BuildKit** packages artifacts into container images.

## 2. Executable JARs and manifests

A JAR is a ZIP-based archive that can contain classes, resources, and a META-INF directory. To run with java -jar, the manifest must include Main-Class pointing to the class containing the entry point.

Example MANIFEST.MF:

```text
Manifest-Version: 1.0
Main-Class: com.acme.shop.Main
```

Create an executable JAR from the compiled classes directory:

```bash
jar --create \
  --file build/shop-service.jar \
  --manifest build/MANIFEST.MF \
  -C build/classes .
```

Run the application:

```bash
java -jar build/shop-service.jar
```

java -jar uses the specified JAR as the source of user classes. External classpath settings such as -cp or -classpath are ignored in this mode. Therefore, if the application has separate dependency JARs, configure the manifest Class-Path or use an appropriate classpath/module launch method.

Example manifest with dependencies relative to the main JAR:

```text
Manifest-Version: 1.0
Main-Class: com.acme.shop.Main
Class-Path: lib/postgresql.jar lib/metrics-core.jar
```

Class-Path entries are resolved relative to the location of the JAR declaring them. Ensure the directory structure at deployment matches the manifest.

If you want to specify the classpath directly:

```bash
# Linux/macOS
java -cp "build/shop-service.jar:build/lib/*" com.acme.shop.Main

# Windows
java -cp "build\shop-service.jar;build\lib\*" com.acme.shop.Main
```

Do not assume a so-called fat JAR or uber JAR automatically preserves all dependency metadata. Check for colliding resource names, service descriptors, signature files, license notices, and logging configurations after merging.

## 3. Modular JARs and module descriptors

A modular JAR contains module-info.class at the archive root. When placed on the module path, the JVM treats it as an explicit module and enforces its module descriptor. If the same JAR is placed on the classpath, it behaves like a non-modular JAR.

Example module-info.java for shop-service:

```java
module com.acme.shop {
    requires java.net.http;
    requires java.sql;

    exports com.acme.shop.api;
    exports com.acme.shop.spi;

    uses com.acme.shop.spi.PaymentProvider;
}
```

A provider module can declare:

```java
module com.acme.shop.payment.card {
    requires com.acme.shop;

    provides com.acme.shop.spi.PaymentProvider
        with com.acme.shop.payment.card.CardPaymentProvider;
}
```

Main directives:

| Directive | Purpose |
| --- | --- |
| requires | Declares a module dependency |
| requires transitive | Propagates the dependency to modules reading the current module |
| exports | Allows other modules to access public types in the package |
| opens | Permits deep reflection within the declared scope |
| uses | Declares that the module consumes a service |
| provides ... with ... | Declares that the module provides a service implementation |

Package the module after the compiler has produced module-info.class alongside the classes:

```bash
jar --create \
  --file build/mods/com.acme.shop.jar \
  --main-class com.acme.shop.Main \
  -C build/classes/com.acme.shop .
```

Run on the module path:

```bash
java --module-path "build/mods:build/lib" \
  --module com.acme.shop
```

On Windows, module-path uses semicolons instead of colons. Dependency modules must reside where the module resolver can locate them.

## 4. Inspecting JAR contents and descriptors

Do not merely check that the file exists. Verify that the archive contains the right classes, resources, manifest, and module descriptor.

```bash
jar --list --file build/shop-service.jar
jar --describe-module --file build/shop-service.jar
jar --validate --file build/shop-service.jar
```

Meaning:

- --list: lists entries in the archive.
- --describe-module: displays the module descriptor or derived automatic module name.
- --validate: checks the validity of JAR contents according to tool rules.

For executable JARs, inspect the manifest:

```bash
jar --extract --file build/shop-service.jar META-INF/MANIFEST.MF
```

After inspection, confirm:

- Manifest has the accurate Main-Class.
- Resources needed at runtime are packaged.
- No configuration files distributed with the application are missing.
- Dependency JARs are placed in the right location and are readable.
- Modular JARs have a valid module descriptor.
- Service descriptors or uses/provides declarations are intact.
- No configuration files contain secrets or production environment data.

If the JAR is signed, sign after completing all archive modifications. Modifying contents after signing invalidates the signature. Verify the signature on the final artifact:

```bash
jarsigner -verify -strict build/shop-service.jar
```

This command applies to signed artifacts; if the organization does not use JAR signing, enforce integrity via checksums and pipeline/container registry signatures per release policy.

## 5. Analyzing dependencies with jdeps

jdeps analyzes dependencies at the package/class level and supports module analysis. This is an important step before creating a runtime image because jlink only includes selected modules and their dependency closures in the runtime.

Analyze JDK dependencies of a classpath application:

```bash
jdeps --class-path "build/lib/*" \
  --print-module-deps \
  build/shop-service.jar
```

The output is a comma-separated list of JDK modules, which can be used as input for jlink --add-modules. For modular applications:

```bash
jdeps --module-path "build/mods:build/lib" \
  --check com.acme.shop

jdeps --module-path "build/mods:build/lib" \
  --print-module-deps \
  --module com.acme.shop
```

Other useful commands:

```bash
# View detailed dependencies
jdeps -verbose:package build/shop-service.jar

# Find references to JDK internal APIs
jdeps --jdk-internals build/shop-service.jar

# Generate a dependency diagram in DOT format
jdeps --dot-output build/jdeps-report build/shop-service.jar
```

### Limits of static analysis

jdeps cannot fully detect classes loaded via reflection, dynamically constructed class names, plugins outside the dependency graph, or all service providers discovered only at runtime. Native libraries must also be checked separately.

Therefore:

- Do not use --ignore-missing-deps to mask unresolved dependencies during a release step.
- Check provider modules and service loaders against actual configuration.
- Add dynamically loaded modules through controlled configuration.
- Run integration tests on the exact runtime image produced.

## 6. Creating a custom runtime image with jlink

jlink combines a set of modules along with their dependencies to create a Java runtime image. The runtime image is typically smaller than a full JDK because it omits the compiler, debugger, and unselected modules.

With a modular application:

```bash
jlink \
  --module-path "$JAVA_HOME/jmods:build/mods:build/lib" \
  --add-modules com.acme.shop \
  --bind-services \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output build/runtime
```

The module path in the example uses Linux/macOS colons. On Windows, use semicolons. The module path can contain JMODs, modular JARs, or exploded modules.

In this example, build/lib contains only explicit modular JARs. If a library is only an automatic module or a JAR without a module descriptor, do not put it on jlink's module path; keep the dependency outside the runtime image or replace it with a modularized version.

--add-modules selects root modules. jlink automatically includes transitive dependency modules. --bind-services tells the linker to include service provider modules and their dependencies in the runtime image.

For a classpath application, you can use jdeps --print-module-deps to identify required JDK modules, then create a runtime containing only those JDK modules:

```bash
jlink \
  --module-path "$JAVA_HOME/jmods" \
  --add-modules java.base,java.logging,java.sql,java.net.http \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output build/runtime
```

The list above is illustrative only. Replace it with the actual modules used by the application and its dependencies; the application JAR remains deployed outside the runtime image and runs via classpath.

### Automatic dependencies and modularization

jlink requires a module graph with explicit descriptors. A dependency that is only an automatic module or a classpath JAR can run with the standard launcher, but cannot be linked as an explicit module into a custom runtime image. If you hit this error:

1. Check whether the dependency has module-info.class.
2. Prefer a library version with an explicit module descriptor.
3. If the dependency cannot be modularized, keep it outside the runtime image and deploy via classpath/an appropriate JRE.
4. Do not fabricate a dummy module descriptor without verifying package exports, reflection, and service usage.

## 7. ServiceLoader and an important jpackage change in JDK 25

An application may work on a full JDK yet fail with ServiceConfigurationError or missing providers after creating a runtime image. The cause may be that service provider modules were omitted from the runtime image.

**Starting in JDK 25, jpackage no longer includes service bindings by default in the runtime image it creates.** This is a change from prior JDKs. If a modular application uses SPI or ServiceLoader, you must tell the linker to bind service providers.

With jlink, use:

```bash
jlink \
  --module-path "$JAVA_HOME/jmods:build/mods:build/lib" \
  --add-modules com.acme.shop \
  --bind-services \
  --output build/runtime
```

With jpackage, pass the option to jlink:

```bash
jpackage \
  --type app-image \
  --name shop-service \
  --module-path build/mods \
  --module com.acme.shop/com.acme.shop.Main \
  --jlink-options --bind-services
```

If you need to preserve other jpackage default options, pass the full option group in a single --jlink-options value, including:

```bash
jpackage \
  --type app-image \
  --name shop-service \
  --module-path build/mods \
  --module com.acme.shop/com.acme.shop.Main \
  --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services"
```

Do not rely solely on the packaging command succeeding. Launch the image and test each provider the application requires, such as JDBC drivers, security providers, logging providers, or payment plugins. --bind-services only resolves provider modules present on the module path; classpath dependencies and application service descriptors must still be packaged properly.

## 8. Adding runtime modules per application feature

Static dependency analysis may miss modules loaded via providers, reflection, or configuration. Check specific features:

| Feature | Modules that may be needed |
| --- | --- |
| JDBC and SQL | java.sql, corresponding JDBC driver module |
| HTTP client | java.net.http |
| TLS with elliptic curve algorithms | jdk.crypto.ec |
| PKCS#11/HSM | jdk.crypto.cryptoki if using this provider |
| JNDI/DNS | java.naming, jdk.naming.dns depending on provider used |
| JFR/recording | jdk.jfr, and management module if needed by the app |
| Non-default locales | jdk.localedata |

If the runtime image needs specific locale data:

```bash
jlink \
  --module-path "$JAVA_HOME/jmods:build/mods" \
  --add-modules com.acme.shop,jdk.localedata \
  --include-locales=vi,en \
  --bind-services \
  --output build/runtime
```

--include-locales requires the jdk.localedata module. Do not include arbitrary locales; select the locales the product genuinely supports and test date, number, currency formatting, and collation.

Native libraries/JNI, fonts, CA certificates, timezone data, and OS files are not guaranteed solely by selecting JDK modules. Verify these dependencies separately on the exact OS/architecture of the runtime.

## 9. Verifying the runtime image after creation

A small runtime image is not necessarily a valid runtime image. Inspect the module list and run the application from that exact image:

```bash
build/runtime/bin/java --version
build/runtime/bin/java --list-modules
build/runtime/bin/java --module com.acme.shop/com.acme.shop.Main
```

If it is a classpath application:

```bash
build/runtime/bin/java \
  -cp "build/shop-service.jar:build/lib/*" \
  com.acme.shop.Main
```

Mandatory checks:

- The application starts and passes readiness.
- Database drivers, logging, security providers, and SPI providers are found.
- TLS handshakes, truststore, and certificates work.
- Locales, timezone, fonts, and charsets match product data.
- Configuration files, keystores, truststores, and resources load from expected paths.
- Native libraries load on the target architecture.
- Shutdown hooks, logs, and metrics still function.
- Required diagnostic capabilities remain available in the runtime image.

A jlink-generated runtime image is an artifact that must be updated alongside the application. When upgrading the JDK or dependencies, regenerate and re-test the image; do not reuse an old runtime image merely because the new application JAR compiled.

## 10. Using jpackage to create an application image or installer

jpackage creates a self-contained application image bundling runtime and application. From an application image, installers such as DEB/RPM on Linux, EXE/MSI on Windows, or PKG/DMG on macOS can be created depending on the platform.

For a modular application:

```bash
jpackage \
  --type app-image \
  --name shop-service \
  --app-version 1.0.0 \
  --module-path build/mods \
  --module com.acme.shop/com.acme.shop.Main \
  --jlink-options --bind-services \
  --dest build/package
```

For a non-modular application:

```bash
jpackage \
  --type app-image \
  --name shop-service \
  --input build/package-input \
  --main-jar shop-service.jar \
  --main-class com.acme.shop.Main \
  --jlink-options --bind-services \
  --dest build/package
```

The build/package-input directory must contain the main JAR and files to distribute. If there are separate dependency JARs, configure the manifest Class-Path or an appropriate launcher so they are located inside the application image.

jpackage uses jlink to create the runtime if --runtime-image is not passed. If you already built and tested a custom runtime:

```bash
jpackage \
  --type app-image \
  --name shop-service \
  --module-path build/mods \
  --module com.acme.shop/com.acme.shop.Main \
  --runtime-image build/runtime \
  --dest build/package
```

### Difference between jlink and jpackage

| Tool | Output | Responsibility |
| --- | --- | --- |
| jlink | Java runtime image | Selects and links modules into a runtime |
| jpackage | Application image or native installer | Bundles runtime with the application, creates launcher/package |

jpackage does not support cross-platform native package building. Build packages on the target OS/architecture. For example, DEB/RPM must be built on appropriate Linux, MSI/EXE on Windows, and DMG/PKG on macOS. Runtime images containing native code must also be built for the target platform.

## 11. Preparing reproducible artifacts and images

A runnable package is not sufficient for reliable releases. You need to know the exact sources, dependencies, and toolchain that produced the artifact.

Principles:

- Pin JDK vendor/build, Maven/Gradle wrappers, and plugin versions in the build.
- Pin dependency versions; avoid floating versions or uncontrolled snapshots in releases.
- Store the dependency graph and checksum of the final JAR.
- Use build-tool reproducible-build settings to minimize differences from timestamps/archive ordering.
- Generate an SBOM for artifacts and container images.
- Scan dependencies and images before release.
- Sign artifacts/images per organizational release procedures.
- Use immutable image tags or digests for production.
- Store build metadata, source revision, and test results alongside the release.

If signing a JAR with jarsigner, do so after the final shade/repackage/archive-update step. If signing a container image, sign the exact tested image digest; do not rebuild the image after signing and use the new digest.

## 12. Choosing a base image for a Java 25 container

There are two common approaches:

| Runtime in container | Advantages | What to check |
| --- | --- | --- |
| JDK vendor JRE image | Simple, easy to update, suitable for standard classpath or modular apps | Choose exact JDK 25 vendor/build, OS, architecture, and apply security patches |
| Custom runtime from jlink | Contains only needed modules, can reduce footprint | Must verify SPI, locale, TLS, native libraries, CA certificates, and OS compatibility |

Do not include the entire build-stage JDK in the production image if the application only needs a runtime. Use multi-stage builds to separate compiler/build tools from the runtime.

When selecting a base image:

- Use a JDK 25 image supported by the organization.
- Pin image digests in the release pipeline for reproducible builds.
- Choose a base image with libc and native libraries compatible with the runtime image.
- Ensure CA certificates and timezone data are present if the application needs TLS/timezones.
- Choose an image matching the deployment node's OS/architecture.
- Do not include credentials, private keys, or .env files in the build context or image layers.

## 13. Multi-stage Dockerfile for shop-service

The example below uses Maven Wrapper and a JRE image in the runtime stage. Replace illustrative image tags with tags/digests approved in the pipeline:

```dockerfile
# syntax=docker/dockerfile:1

FROM eclipse-temurin:25-jdk AS build
WORKDIR /workspace

COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN ./mvnw -B dependency:go-offline

COPY src/ src/
RUN ./mvnw -B package

FROM eclipse-temurin:25-jre AS runtime
WORKDIR /app

COPY --from=build --chown=10001:10001 \
     /workspace/target/shop-service.jar \
     /app/shop-service.jar

USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/shop-service.jar"]
```

Benefits of multi-stage builds:

- Compiler, Maven, and source tree exist only in the build stage.
- The runtime image receives only the artifact needed to run.
- Dependency caching can be separated from source code to improve build efficiency.
- Tests can be run in a separate stage before creating the runtime stage.

If using Gradle Wrapper, apply the same principle: build in a stage with a JDK, and copy only the JAR/runtime image to the final stage. Do not copy .gradle directories, Maven caches, or credentials into the runtime image.

Example .dockerignore:

```text
.git
.idea
.vscode
target
build
.env
.env.*
*.pem
*.key
*.p12
*.jks
```

Do not accidentally exclude JARs or resources needed for packaging. .dockerignore must be verified against the actual build structure.

### Using a custom jlink runtime in a container

If choosing a custom runtime, create the runtime image in the build stage with the exact JDK 25 and copy the runtime and application modules to the final stage. The final base image must be OS/libc/architecture-compatible with the generated runtime. Do not copy a Linux runtime to Windows or ARM64 to x86-64.

Before optimizing image size, compare image size, startup time, ability to apply security patches, and incident diagnostic capability.

## 14. JVM container awareness and memory budget

On Linux, JDK 25 enables container support by default. HotSpot can detect the memory limit and CPU allocation given to the container to adjust ergonomics.

Inspect container detection details:

```bash
java -Xlog:os+container=trace -version
```

If the JVM does not detect cgroup limits accurately, check the kernel/container runtime version and how orchestration sets resource limits before overriding with JVM flags.

### Heap is not the entire memory limit

Container memory also needs room for:

- Java heap.
- Metaspace and class metadata.
- Thread stacks.
- Direct buffers and native allocations.
- JIT code cache.
- GC structures, JVM runtime, and native libraries.
- Agents, profilers, and JNI libraries.

JDK 25 sets MaxRAMPercentage by default to 25% of the RAM detected by the JVM to compute maximum heap. This can be tuned once workload is measured:

```bash
java -XX:MaxRAMPercentage=65 \
  -jar shop-service.jar
```

65% is an illustrative value only, not a recommended default. Leave headroom for native memory, thread stacks, direct buffers, and spikes; monitor RSS/container working set alongside heap usage to avoid OOMKill.

To inspect JVM CPU detection:

```bash
java -XshowSettings:system -version
```

Only use -XX:ActiveProcessorCount when an intentional override is needed after measuring and verifying the CPU limit visible to the JVM. Do not hardcode a fixed CPU count for all containers if orchestration can vary quotas.

## 15. Permissions, stop signals, and container observability

Production containers should run with least privilege and have clear shutdown behavior.

### Running non-root

The Dockerfile should declare a non-root user:

```dockerfile
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/shop-service.jar"]
```

Ensure writable directories have proper ownership/permissions. If the application only logs to stdout/stderr and does not need to write to the application directory, keep most of the filesystem read-only. If temp files are needed, mount a writable /tmp volume and set java.io.tmpdir explicitly.

Do not bake secrets into the image. Inject secrets via a secret manager or platform secret mount, restrict read permissions, and rotate per policy.

### PID 1 and graceful shutdown

Use the exec form for ENTRYPOINT:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/shop-service.jar"]
```

Exec form allows the Java process to receive signals directly from the container runtime. Upon receiving SIGTERM, the JVM can run shutdown hooks. The application should stop accepting new requests, finish or cancel in-flight work, close pools/connections, and flush data within the platform's termination grace period.

If using a shell entrypoint, the script must exec the Java process rather than letting the shell remain PID 1 and swallow signals.

### Health, logs, and diagnostics

- Use readiness probes to indicate the application is ready to receive traffic.
- Use liveness probes to detect a hung process; avoid overly sensitive liveness checks that cause restart loops.
- Use startup probes for applications with long startup times.
- Write structured logs to stdout/stderr for platform collection.
- Export metrics and traces via the application's observability mechanisms.
- Retain necessary JFR/GC diagnostics; custom runtimes must contain the modules needed by the chosen tools.
- Verify CA certificates, timezone, locale, and DNS inside the exact final image.

Do not rely on shell, ps, curl, or package managers in the final image if they are not installed. Check health via application endpoints or platform-managed probes.

## 16. Checking compatibility by OS, architecture, and runtime image

Runtime images and native dependencies are platform-dependent. Building once on an x64 machine does not prove the artifact runs on ARM64 or on a base image with a different libc.

| Check dimension | Question |
| --- | --- |
| JDK vendor/build | Was the runtime image built from the exact approved JDK 25 build? |
| OS/libc | Is the runtime image compatible with the final base image? |
| Architecture | Do the artifact and native libraries match x86-64/ARM64? |
| Module graph | Are required modules, service providers, and locale data complete? |
| Dependencies | Are classpath/module path dependencies and resources complete? |
| Security | Are CA certificates, truststore, file permissions, and user configured properly? |
| Container resources | Does the JVM see the right memory/CPU limits? |
| Lifecycle | Do SIGTERM, readiness, liveness, and shutdown hooks work? |
| Operations | Can logs, metrics, JFR/GC diagnostics, and crash reports be collected? |

If releasing multi-architecture images, build the corresponding runtime image for each target platform and run smoke/integration tests on the exact architecture. Do not treat a container registry multi-arch manifest as proof that the native artifacts inside are compatible.

## 17. Hands-on lab: packaging and deploying shop-service on JDK 25

### Context

shop-service is a Spring Boot/Java 25 application with a REST API, JDBC, an HTTP client, logging, an SPI payment provider, and Vietnamese/English locale resources. The team wants to produce an executable JAR, evaluate a modular runtime image, and deploy a container image free of JDK build tools.

### Tasks

1. **Lock toolchain:** record JDK 25 vendor/build, Maven/Gradle Wrapper, builder OS, and architecture.
2. **Create artifact:** build JAR from source; check manifest, main class, resources, and dependency packaging.
3. **Inspect JAR:** run jar --list, jar --validate, and jar --describe-module.
4. **Analyze dependencies:** run jdeps --print-module-deps, --check, and --jdk-internals; note reflection/service/native parts needing manual checks.
5. **Check modules:** if using a modular JAR, confirm requires, uses, provides, exports, and module path.
6. **Create runtime image:** run jlink with the verified module graph; add jdk.localedata for required locales and --bind-services for SPI provider modules.
7. **Test runtime image:** run --list-modules, start the app, connect JDBC, make a TLS request, and confirm PaymentProvider is discovered.
8. **Create application image:** run jpackage; pass --jlink-options --bind-services if service binding is needed.
9. **Create container:** use a multi-stage build, approved runtime JRE/JDK image, non-root user, and exec-form entrypoint.
10. **Test resource limits:** run the container with representative memory/CPU quotas; observe container logs and JVM container detection.
11. **Test lifecycle:** readiness/liveness, SIGTERM, graceful shutdown, temp directory, read-only filesystem, and CA certificates.
12. **Verify artifact:** checksum, SBOM, signature/image digest, and build metadata.
13. **Test platforms:** run smoke/integration tests on every supported OS/architecture.
14. **Handover:** save command lines, module list, image digest, test results, and rollback instructions.

### Report template

| Item | Result | Status |
| --- | --- | --- |
| JDK 25 vendor/build | Not recorded | Not checked |
| Application JAR/manifest | Not created | Not checked |
| Dependency graph/jdeps | Not analyzed | Not checked |
| Module descriptor | Not verified | Not checked |
| Runtime image module list | Not created | Not checked |
| ServiceLoader providers | Not checked | Not checked |
| Locale/TLS/JDBC/native | Not checked | Not checked |
| jpackage application image | Not created | Not checked |
| Container base image/digest | Not recorded | Not checked |
| Non-root/entrypoint | Not checked | Not checked |
| Memory/CPU limits | Not measured | Not checked |
| Graceful shutdown/probes | Not checked | Not checked |
| SBOM/checksum/signature | Not created | Not checked |
| OS/architecture matrix | Not run | Not checked |

Do not fill predicted numbers into the report. Record actual module lists, image digests, command lines, JDK builds, and test outputs.

### Completion criteria

- Can distinguish executable JAR, modular JAR, runtime image, application image, and container image.
- Verified manifest, module descriptor, and dependency graph.
- Created a runtime image with necessary modules and service providers.
- Remembered the JDK 25 change: jpackage does not bind services by default.
- Successfully launched the application from a standalone runtime image.
- Container holds only the required runtime, runs non-root, and handles SIGTERM properly.
- JVM accurately detects container CPU/memory limits.
- Tested TLS, locale, JDBC, SPI, health probes, and graceful shutdown.
- Have checksum/SBOM/image digest and an OS/architecture matrix for the release.

## References

- [Oracle JDK 25 — The jar Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html): creating, listing, validating, and describing modular JARs.
- [Oracle JDK 25 — JAR File Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html): manifest, Main-Class, Class-Path, modular JARs, and multi-release JARs.
- [Oracle JDK 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): launching JAR/module, classpath, container support, and JVM options.
- [Oracle JDK 25 — The jdeps Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): dependency analysis and --print-module-deps.
- [Oracle JDK 25 — The jlink Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html): module path, --add-modules, --bind-services, locales, and runtime images.
- [Oracle JDK 25 — The jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): application images, native packages, and runtime options.
- [Oracle JDK 25 — Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): runtime requirements and service binding behavior in JDK 25.
- [Oracle JDK 25 Release Notes — jpackage service bindings](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): change not to bind services by default starting in JDK 25.
- [Oracle JDK 25 — The jnativescan Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jnativescan.html): analyzing native functionality when an application uses native access.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating build stages from runtime images.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): non-root users, exec-form entrypoints, and how to build images.

**Conclusion:** Java 25 packaging requires verifying the entire path from JAR to runtime image and container. Inspect manifests/module descriptors, use jdeps to understand dependencies, use jlink to build tailored runtimes, and jpackage when an application bundle is needed. In particular, starting in JDK 25, explicitly enable service binding if modular applications use SPI. Finally, verify containers across exact OS/architecture, non-root user, signal handling, and CPU/memory limits; only release artifacts that pass smoke, integration, and operational checks.
