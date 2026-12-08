# Choosing Compatible Netty Version, Java, and Library Modules

> **Chapter:** Netty Overview  
> **Scope:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with EventLoop, Channel, handler pipelines, codecs, TCP/UDP; working with ByteBuf, reference counting, backpressure, TLS, and EmbeddedChannel testing.

A Netty application can compile cleanly yet fail immediately at runtime because **Netty JARs are from mismatched versions**, the runtime Java version is older than the compiled Java version, or native libraries do not match the operating system and CPU architecture. Therefore, before writing a server, you must pick a **compatible combination** of Netty version, JDK, core modules, auxiliary libraries, and deployment environment.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Select a Netty release line supported for your project lifecycle, distinguishing stable releases from experimental ones.
2. Distinguish **minimum Java supported by the library**, **compilation JDK**, and **runtime JRE/JDK executing the application**.
3. Choose the right artifacts such as `netty-transport`, `netty-codec`, `netty-handler`, `netty-codec-http`, and native transports.
4. Use `netty-bom` to align versions in Maven or Gradle and detect version-mismatched transitive dependencies.
5. Verify compatibility across TCP/UDP, TLS, Linux/macOS/Windows, and prepare for upgrading from Netty 4.1 to 4.2.

## 2. Choose the Netty Line Before Choosing a Version Number

**Snapshot as of 30/11/2026:** Netty released `4.2.21.Final` on 16/11/2026; the 4.1 branch had `4.1.141.Final` on the same day. Netty announced **4.1 will reach End of Life on 01/07/2027**. This is a reference point at the time of writing; when starting a new project or applying security updates, check the [Netty news/release announcements](https://netty.io/news/) and [Maven Central](https://central.sonatype.com/artifact/io.netty/netty-bom/versions) to pick the latest patch permitted for deployment.

| Line | Status and Meaning | When to Choose? |
| --- | --- | --- |
| **4.2.x.Final** | Stable branch recommended by the Netty project for new deployments; receives features and patches. | **Default choice** for new TCP/UDP applications, provided integrated libraries/frameworks are compatible. |
| **4.1.x.Final** | Maintenance branch, primarily receiving bug and security fixes; announced EOL date is **01/07/2027**. | Existing systems still tied to 4.1; plan migration to 4.2. |
| **4.0.x, 3.x** | End of support lifecycle. | Do not use for new projects; legacy apps need a replacement plan. |
| **5.0 Alpha / snapshot** | Experimental versions, not a stable upgrade path for production apps. | Research or intentional experimentation only; do not assume `5.x` is preferred just because the number is higher. |

`Final` denotes a stable release label. `Alpha`, `Beta`, `RC`, and `SNAPSHOT` indicate development or pre-release stages, not default choices for production environments. **Never automatically grab the highest version of every line and mix them on the same classpath.** Netty 4.1 and 4.2 share many package names and must not coexist on an application's classpath.

### Short Decision Workflow

~~~mermaid
flowchart TD
    A["Where will the Netty app run?"] --> B{"Does a higher-level framework or library manage Netty?"}
    B -->|Yes| C["Check the framework's support matrix and BOM"]
    B -->|No| D["Prefer a supported Netty 4.2.Final branch"]
    C --> E["Pick the Netty set supported by the integration"]
    D --> E
    E --> F{"Do Java and OS/CPU meet requirements?"}
    F -->|No| G["Adjust Java, OS, or transport option"]
    F -->|Yes| H["Align BOM, select modules and transport"]
    G --> F
    H --> I["Inspect dependency tree, build, and run runtime tests"]
~~~

For example, an application writing directly against Netty on Java 17 can choose Netty 4.2.21.Final at the date noted above. Conversely, an application using Spring Boot, Reactor Netty, Vert.x, or gRPC must check the version supported by that ecosystem before overriding the BOM. Higher-level libraries may use internal APIs or expect a specific Netty version; a successful compile is not enough to confirm runtime compatibility.

## 3. Java: Minimum Requirements Differ from Operational Choices

| Case | Java Level / Note | Practical Decision |
| --- | --- | --- |
| Netty **4.2** core | **Java 8 or higher**. | Java 8 works in terms of Netty compatibility, but new projects should choose an organization-supported LTS JDK such as Java 17 or 21 when compatible with other dependencies. |
| Netty **4.1** core | Historically 4.1 has a minimum bytecode level of Java 6; that is a technical floor, **not a recommendation to run Java 6**. | Check the minimum Java version of both frameworks and supporting libraries. |
| Netty **4.2 + io_uring** | **Java 9 or higher** for the `io_uring` transport, in addition to Linux/kernel requirements. | Choose a modern JDK and verify APIs/native libraries and target hosts before enabling. |
| Netty **4.2 + epoll/kqueue** | Meeting core JDK version is not enough: matching OS, architecture, native binaries, and libc are required where applicable. | Start with NIO, then evaluate native transports separately. |
| Apps using **JPMS** (`module-info.java`) | Requires Java 9+ to run on the module path; Netty 4.2 provides explicit JPMS modules. | Verify module names, `requires`, native libraries, and runtime flags. |

Three Java versions to record in your design:

- **Build JDK:** Java used to run Maven or Gradle and compile code.
- **Target bytecode:** class file level set via `--release` or `maven.compiler.release`; e.g., 17.
- **Runtime JDK:** Java actually present in the Docker image, server, or test/CI runner.

For example, building with JDK 21 and `--release 17` produces Java 17-compatible bytecode, **provided every library and API used is also Java 17-compatible**. Conversely, compiling for Java 21 while running on Java 17 readily triggers `UnsupportedClassVersionError`. Setting the JDK version only in the IDE while overlooking the CI pipeline JDK or runtime container image is a common configuration mistake.

For TLS, compatibility also depends on JDK capabilities and TLS providers (JDK TLS vs. OpenSSL/BoringSSL via `netty-tcnative`). Especially when using HTTP/2, verify ALPN, cipher suites, and TLS protocol versions on the **actual runtime**, rather than inferring solely from the minimum Java version.

## 4. Map of Netty Modules

Netty is split into multiple Maven artifacts under group `io.netty`. Artifacts have transitive dependencies, so declare directly only what the application **actually needs** and let the build tool resolve the rest.

| Artifact | Role | Example Use |
| --- | --- | --- |
| `netty-common` | Common utilities, executors, reference counting, internal infra. | Pulled in transitively by other modules. |
| `netty-buffer` | `ByteBuf`, `ByteBufAllocator`, and buffer management. | Processing binary frames, zero-copy, or leak detection. |
| `netty-transport` | `Channel`, `EventLoop`, bootstraps, TCP/UDP with Java NIO, and `EmbeddedChannel`. | Basic network clients/servers, pipeline testing. |
| `netty-resolver` / `netty-resolver-dns` | Address resolution, asynchronous DNS when needed. | Clients connecting to hostnames, custom DNS. |
| `netty-codec` | Codec infrastructure and frame decoders/encoders like `ByteToMessageDecoder`. | Custom TCP protocols, delimiter or length-field protocols. |
| `netty-handler` | Additional handlers, including `SslHandler` and timeout/traffic shaping. | TLS, idle timeouts, pipeline interaction management. |
| `netty-codec-http` | HTTP/1.1, request/response codecs, related WebSocket support. | Building HTTP servers/clients or WebSocket upgrades. |
| `netty-codec-http2` | Frames and connection handlers for HTTP/2. | HTTP/2, gRPC integrations at compatible versions. |
| `netty-codec-mqtt`, `netty-codec-dns`, etc. | Specialized protocol codecs. | Add only when specific protocol requirements exist. |
| `netty-transport-native-epoll` | Linux native transport based on epoll. | Linux optimization after measuring performance. |
| `netty-transport-native-kqueue` | macOS/BSD native transport based on kqueue. | Optimization on matching platforms. |
| `netty-transport-native-io_uring` | `io_uring` native transport in **Netty 4.2**. | Compatible Linux and Java 9+, requires dedicated verification. |
| `netty-pkitesting` | Certificate-generation utilities for **testing**, introduced in 4.2. | Testing TLS/certificate chains; not a default production runtime component. |

**Common combinations:**

1. **TCP/UDP with custom codecs:** `netty-transport` + `netty-codec`; add `netty-handler` when needing TLS, timeouts, or corresponding handlers.
2. **HTTP/1.1 and WebSocket:** add `netty-codec-http` on top of transport and handlers.
3. **HTTP/2:** add `netty-codec-http2`; always verify TLS/ALPN requirements and upper-level application libraries.
4. **Custom DNS client:** add `netty-resolver-dns`.
5. **Native transport:** add platform-matching artifacts/classes and native JARs; do **not** swap out NIO transport blindly if the runtime does not support it.

`netty-all` is convenient for quick experiments because it bundles many Netty parts under one dependency. For systems needing footprint control, dependency auditing, and clean transitive management, use **BOM + specific artifacts**. `netty-all` also does not guarantee that native binaries for every platform will be available at runtime.

## 5. Maven: One BOM, Many Version-Aligned Artifacts

The example below targets a Java 17 project using TCP codecs, TLS, and optional HTTP/1.1. Version `4.2.21.Final` is simply a **snapshot verified on 30/11/2026**; when deploying, review newer patches and compatibility with your project's frameworks.

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <netty.version>4.2.21.Final</netty.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.netty</groupId>
            <artifactId>netty-bom</artifactId>
            <version>${netty.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <!-- TCP/UDP, EventLoop, Channel, EmbeddedChannel -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport</artifactId>
    </dependency>

    <!-- Frame decoders/encoders, ByteToMessageDecoder -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-codec</artifactId>
    </dependency>

    <!-- TLS, timeouts, built-in handlers -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-handler</artifactId>
    </dependency>

    <!-- Add only if application handles HTTP/1.1 -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-codec-http</artifactId>
    </dependency>
</dependencies>
~~~

Meaning:

- `dependencyManagement` **manages versions**; importing the BOM alone does not bring `netty-transport` or `netty-handler` into the project.
- Selected dependencies **omit individual versions**: Maven pulls the version declared in `netty-bom`.
- `netty-buffer`, `netty-common`, and other needed dependencies may be pulled transitively. You may declare an artifact directly if your source code uses it and you want the dependency explicit.
- When applying a patch release, update **one** `netty.version`; then re-verify the entire dependency tree.
- The Netty BOM primarily manages artifacts listed in the BOM; it **does not guarantee** that libraries from other ecosystems (e.g., incubator modules, framework libraries, or third-party codecs) are automatically compatible.

If the project already includes a framework BOM, do not blindly import the Netty BOM on top. First determine which BOM governs final versions and consult the framework's compatibility docs; if an override is needed for a security patch, re-test all integrated libraries.

## 6. Gradle (Kotlin DSL): Same Principle

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

dependencies {
    implementation(platform("io.netty:netty-bom:4.2.21.Final"))
    implementation("io.netty:netty-transport")
    implementation("io.netty:netty-codec")
    implementation("io.netty:netty-handler")

    // Remove the line below if not using HTTP/1.1
    implementation("io.netty:netty-codec-http")
}
~~~

Gradle `platform(...)` imports version constraints from the BOM. If a project has multiple platforms or dependencies imposing different versions, inspect the **resolved versions** in `runtimeClasspath`, not just `build.gradle.kts`. `enforcedPlatform(...)` enforces versions more aggressively but can break higher-level libraries; use it only when you understand the conflicts it creates.

**Both Maven and Gradle need a single source of truth for the Netty version** per application. Never set `4.2.x` for `netty-handler` while letting another dependency pull `4.1.x` just because the build didn't fail.

## 7. Selecting Transport by OS and Native Libraries

`NIO` is a solid first choice for cross-platform applications. Native transports can deliver notable gains under certain loads, yet you must verify OS, CPU, libc, container environment, and workload characteristics.

| Transport | Runtime | Needs Native JAR / Classifier? | When to Consider? |
| --- | --- | --- | --- |
| **Java NIO** | Windows, Linux, macOS with supported JVM | No native transport JAR needed. | Starting development, cross-platform CI, default before benchmarking. |
| **epoll** | Linux and matching native build | Yes, e.g., `linux-x86_64` or `linux-aarch_64`. | High-connection Linux servers after benchmarking against NIO. |
| **kqueue** | Compatible macOS/BSD | Yes, e.g., `osx-x86_64` or `osx-aarch_64` where artifacts provide it. | Services running on corresponding platforms. |
| **io_uring (4.2)** | Linux supporting `io_uring`, **Java 9+** | Yes, add matching architecture artifact/classifier. | When `io_uring` traits are needed and kernel/container/native support is verified. |

Maven example for **Linux x86_64 + epoll**, building on the BOM in Section 5:

~~~xml
<dependencies>
    <!-- API/classes for epoll -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-native-epoll</artifactId>
    </dependency>

    <!-- Native binary matching OS/CPU, used at runtime -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-native-epoll</artifactId>
        <classifier>linux-x86_64</classifier>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

The `classifier` identifies the native variant. A Linux Docker image running on ARM64 **cannot** use a `linux-x86_64` JAR and expect the JVM to translate architectures. On Alpine Linux using musl libc, official Netty Linux native binaries are built against **glibc**, so they must not be assumed compatible with musl. For Netty 4.2, migration docs cite a minimum glibc baseline of **2.17** for native transports; always verify the specific release and target image, because a release can alter underlying library requirements. For example, Netty 4.2.21 fixed an unintended glibc requirement bump in 4.2.20.

Snippet selecting epoll with fallback to NIO:

~~~java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollIoHandler;
import io.netty.channel.nio.NioIoHandler;

EventLoopGroup group = Epoll.isAvailable()
    ? new MultiThreadIoEventLoopGroup(EpollIoHandler.newFactory())
    : new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());

// When pairing with ServerBootstrap, pick matching channel class:
// epoll: EpollServerSocketChannel.class
// NIO:   NioServerSocketChannel.class
// At application shutdown: group.shutdownGracefully()
~~~

This example uses the API recommended in Netty 4.2; in 4.1 applications the EventLoopGroup API differs. When using epoll, check `Epoll.isAvailable()` and inspect `Epoll.unavailabilityCause()`; do not rely solely on the OS name containing Linux. Ensure the `Channel` type matches the `EventLoopGroup` transport.

For UDP, use `NioDatagramChannel` for NIO or the corresponding native transport's DatagramChannel; do not use TCP `SocketChannel`. Choosing a native transport is an I/O decision—it does not automatically solve backpressure, ByteBuf leaks, or blocking the EventLoop.

## 8. TLS, JPMS, and Auxiliary Modules Requiring Separate Verification

### TLS and Cryptography Providers

`netty-handler` contains classes such as `SslHandler` and `SslContextBuilder`. Applications can start with JDK-provided TLS. If using OpenSSL/BoringSSL, you will introduce `netty-tcnative` or `netty-tcnative-boringssl-static` with a **different release schedule from Netty core** and potentially needing native classifiers. In that case:

1. Verify the `tcnative` version recommended by the BOM/Netty and check that the artifact provides binaries for the current OS/CPU.
2. Run real TLS handshakes with the target certificate chain, SNI, hostname verification, protocols/ciphers, and ALPN.
3. Test both valid connection paths and rejection of invalid certificates; never disable hostname verification just to make tests pass.

When moving from Netty 4.1 to 4.2, **TLS clients enable hostname verification by default** (defaulting to `HTTPS` instead of `null`). This fixes previously insecure behavior yet can expose certificate or domain-name issues in legacy systems. Explicitly configure `SslContextBuilder.endpointIdentificationAlgorithm("HTTPS")` and fix certificates/SNI before upgrading.

### Java Platform Module System

Netty 4.2 transitions from automatic modules to explicit JPMS modules. Projects using `module-info.java` must place appropriate JARs on the **module path** and declare required `requires` clauses, such as `io.netty.transport`, `io.netty.codec`, or `io.netty.handler` per code usage. Module names should be verified against the exact JARs packaged; classpath and module path differ in classloading and access rules. If a project only uses the classpath, there is no need to add `module-info.java` to use Netty.

### Codecs or Native Libraries Outside Core

Do not assume `netty-bom` aligns every related library. Protobuf, BouncyCastle, tcnative, QUIC/HTTP3, and `io.netty.incubator` artifacts (if a framework still uses them) must be cross-checked **per Netty version and per integrated library**. For instance, the Netty 4.2 guide notes BouncyCastle artifact changes from `*-jdk15on` to `*-jdk18on`, Protobuf updates, and `netty-codec` being split into multiple interdependent JARs.

## 9. Controlled Upgrade from Netty 4.1 → 4.2

Netty 4.2 is largely API-compatible with 4.1, yet it is **not** a trivial version-number bump. There are changes in TLS behavior, memory allocators, native transports, and dependencies. Roll out in order:

1. **Snapshot current state:** record Java runtime, current Netty 4.1 version, dependency tree, native classifiers, TLS provider, throughput, heap/direct memory, and connection counts prior to upgrading.
2. **Update 4.1 to a current maintenance patch** and ensure all components share the same line and patch; resolve existing deprecation warnings and bugs first.
3. **Verify TLS client hostnames:** explicitly configure `endpointIdentificationAlgorithm("HTTPS")` on applicable clients and validate certificate chains/SNI.
4. **Keep the old allocator in the first upgrade pass:** set `-Dio.netty.allocator.type=pooled` to minimize simultaneous changes. Netty 4.2 changes the default to `adaptive`, whereas 4.1 defaulted to `pooled`.
5. **Bump the BOM to 4.2.Final all at once:** verify no 4.1 artifacts remain in `runtimeClasspath`; update integrated frameworks/clients.
6. **Fix incompatibilities:** `netty-codec` splits into submodules; review BouncyCastle/Protobuf dependencies, JPMS, and glibc/natives. If using `netty-incubator-transport-io_uring`, migrate to `netty-transport-native-io_uring` and 4.2's `IoUring*` APIs; this is not a simple artifact rename.
7. **Run staged tests and rollout:** TCP, UDP, TLS, HTTP if used, `EmbeddedChannel` tests, ByteBuf leak checks, error handling, backpressure, native loading, and soak tests.
8. **Evaluate the adaptive allocator in a separate pass:** remove the `pooled` flag once stable, and compare direct memory, GC, latency, and throughput. If your workload performs better on `pooled`, keep `pooled`.

For example, in Netty 4.1 you often see `new NioEventLoopGroup()`; in 4.2 the newly recommended API is `new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory())`. The older pattern may still work yet is deprecated in the new line. When updating, check that `Bootstrap.channel(...)` uses the matching transport type.

## 10. Verifying Dependencies and Runtime Before Handoff

**Goal of verification:** ensure the application actually runs with the selected libraries on the intended Java version and target machines.

~~~bash
# Verify JDK on build machine or container
java -version
mvn -version

# Maven: display Netty artifacts and resolved versions
mvn dependency:tree -Dincludes=io.netty

# Gradle: inspect actual runtime classpath and why a version was chosen
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency netty-transport --configuration runtimeClasspath
~~~

On Windows you can use `gradlew.bat`. In Gradle, inspect both `compileClasspath` and `runtimeClasspath` when needed. Output should prove:

- Core Netty artifacts at runtime resolve to the exact **same version** of the chosen line.
- No mix of 4.1/4.2 variants exists on the classpath, nor shaded libraries obscuring conflicts.
- No unintended `SNAPSHOT`, `Alpha`, or hard-pinned dependencies appear.
- Runtime Java meets the bytecode target; native artifacts match OS, CPU, and libc if used.
- Higher-level libraries (Reactor Netty, gRPC, etc.) are verified against the final version.

### Smoke Test Without Opening Network Ports

`EmbeddedChannel` verifies core/codec modules are present and a pipeline handles a simple frame. The snippet below consumes `ByteBuf` cleanly:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;

import java.nio.charset.StandardCharsets;

public class NettyDependencySmokeTest {
    public static void main(String[] args) {
        EmbeddedChannel channel =
            new EmbeddedChannel(new LineBasedFrameDecoder(1024));
        try {
            ByteBuf input = Unpooled.copiedBuffer("ping\n", StandardCharsets.UTF_8);
            channel.writeInbound(input); // Decoder takes ownership/releases input.

            ByteBuf frame = channel.readInbound();
            if (frame == null) {
                throw new AssertionError("Failed to decode frame");
            }
            try {
                String value = frame.toString(StandardCharsets.UTF_8);
                if (!"ping".equals(value)) {
                    throw new AssertionError("Unexpected content: " + value);
                }
                System.out.println("Netty codec OK: " + value);
            } finally {
                frame.release(); // Receiver owns frame and must release it.
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This snippet checks basic Netty classes and codecs; it **does not prove** native transports, DNS, TLS, or benchmark performance. For native transports, run an integration test on the target host/container (checking `Epoll.isAvailable()` or equivalent) plus a real connection test. For TLS, test both valid certificates and hostname-mismatch certificates; for backpressure, apply enough load to observe `Channel.isWritable()`, outbound queues, and latency.

### Compatibility Troubleshooting Table

| Symptom | Likely Cause | Check / Resolution |
| --- | --- | --- |
| `NoSuchMethodError` / `NoSuchFieldError` | Mismatched Netty JAR versions or framework compiled against a different API. | Print dependency tree and trace which JAR provides the class; align BOM/framework and re-test. |
| `ClassNotFoundException` / `NoClassDefFoundError` | Missing codec/handler/native module or dependency excluded from runtime. | Check artifacts, scopes, and `runtimeClasspath`. |
| `UnsupportedClassVersionError` | Runtime Java is older than compiled bytecode. | Compare `java -version` on runtime host against target bytecode and libraries. |
| `UnsatisfiedLinkError` or `Epoll.isAvailable() == false` | Missing native binary, wrong classifier/CPU, incompatible kernel/libc, or environment permissions. | Inspect `unavailabilityCause()` and verify OS/CPU/image; fall back to NIO where appropriate. |
| TLS handshake/hostname verification fails after upgrade | Incompatible cert, SNI, hostname, or TLS provider; 4.2 enables client hostname verification by default. | Verify endpoint, chain, cert SANs, ALPN, and TLS config. |
| `IllegalReferenceCountException` / leak warnings | `ByteBuf` double-released, used after release, or never released. | Audit buffer ownership and handlers; use leak detector/tests. Not necessarily a version bug. |
| Fails only when running on module path | JPMS configuration or module access rules differ from classpath. | Check module descriptors, `requires`, and module-compatible dependencies. |

## 11. Selection Scenarios and Practice

**Scenario A — New TCP server, developed on Windows, deployed on Linux, Java 17.** Choose a supported Netty 4.2.Final, use the BOM with `netty-transport`, `netty-codec`, and `netty-handler` if TLS/timeouts are needed. Implement **NIO first** so the program runs across both dev and CI environments; benchmark epoll once baseline metrics exist.

**Scenario B — Legacy TCP client using Netty 4.1, Java 8, must stay operational.** Java 8 is not a technical blocker for Netty 4.2 core; blockers may lie in other frameworks or dependencies. Plan to update 4.1 to the latest suitable maintenance patch, standardize TLS client verification, align the BOM, and migrate to 4.2 before 4.1 EOL.

**Scenario C — Linux ARM64 gateway wanting to use epoll.** Select the matching ARM64 native classifier and confirm the system uses compatible glibc. Do not blindly copy `linux-x86_64` from Maven examples; always test on a real ARM64 image.

**Scenario D — Project using Reactor Netty/gRPC already depending on Netty 4.1.** Do not add `netty-bom:4.2.x` to force the entire app immediately. First consult the compatibility matrix of the framework version in use and plan upgrading the framework or integrated libraries together.

**Self-check exercises:**

1. Create a decision table for a Java 21 TCP/UDP server running on Linux x86_64 and Windows: Netty version, minimal modules, default transport, optional native transport, and fallback strategy.
2. Create a Maven or Gradle config with the BOM; add a framing codec, inspect resolved dependencies, and run the `EmbeddedChannel` example on CI's Java runtime.
3. Simulate upgrading 4.1 to 4.2 in a TLS client application: point out every change to verify regarding hostname verification, allocator, native classifiers, and transitive libraries.

**Completion criteria:** you can explain *why* a given set of versions and modules work together, produce an aligned dependency tree, verify valid Java levels, and pass at least one runtime test. Picking the right artifacts is only the first step; a stable Netty system also requires proper ByteBuf management, never blocking the EventLoop, backpressure control, and sound TLS setup.

## 12. Official References

- [Netty — Release announcements](https://netty.io/news/) and [Netty 4.2.21.Final, 16/11/2026](https://netty.io/news/2026/11/16/4-2-21-Final.html).
- [Netty — 4.1 EOL announcement on 01/07/2027](https://netty.io/news/2026/09/09/4-1-EOL-announcement.html).
- [Netty 4.2 Migration Guide](https://netty.io/wiki/netty-4.2-migration-guide.html): Java, TLS, allocator, io_uring, codecs, JPMS, and upgrade process.
- [Netty — Native transports](https://netty.io/wiki/native-transports.html): classifiers and platform limitations.
- [Netty on GitHub — System requirements](https://github.com/netty/netty) and [Netty BOM on Maven Central](https://central.sonatype.com/artifact/io.netty/netty-bom).

> **Note on timing:** Version examples in this lesson reflect information as of **30/11/2026**. When applying to real projects, pick current patch releases from official sources and re-verify the entire dependency tree before deploying to production.
