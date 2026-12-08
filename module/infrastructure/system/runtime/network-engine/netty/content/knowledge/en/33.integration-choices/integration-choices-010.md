# Shading, Classpath, and Native Dependencies in Packaging

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous network clients and servers using Netty, working with `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports. When an application moves from a development machine to a server or container, an important question arises: how do you properly package the Java classes and native libraries Netty needs at runtime?

Three concepts are often mentioned together yet solve distinct problems:

- **Classpath** determines where the JVM looks for Java classes and resources.
- **Shading** bundles dependencies into the application artifact and can optionally rename packages to avoid conflicts.
- **Native dependencies** provide machine code tailored to the operating system and CPU architecture, commonly used by Netty for performance or OpenSSL/BoringSSL-backed TLS.

Getting any of these three wrong can cause an application to compile cleanly yet fail to start, fail only on specific machines, or silently run on a transport other than expected.

## 1. Tracing Dependencies from Compile Time to Runtime

A dependency may appear on the compile classpath yet be absent from the runtime classpath. That is why a program can compile cleanly and then throw `ClassNotFoundException` or `NoClassDefFoundError` at startup.

```mermaid
flowchart LR
    A[Source code] --> B[Compile classpath]
    B --> C[Application artifact]
    C --> D[Runtime classpath]
    D --> E[Java classloader]
    E --> F[Netty classes]
    F --> G[Native library loader]
    G --> H[OS and CPU]
```

The compile classpath holds classes the compiler needs for type checking and reference resolution. The runtime classpath must hold the actual classes loaded at runtime along with resources libraries require. With Netty, the runtime classpath may also contain native files packaged inside JARs for the library to extract and load into the process.

For instance, source code may reference `io.netty.channel.nio.NioEventLoopGroup` and `io.netty.channel.socket.nio.NioSocketChannel`. Those classes belong to their respective Netty modules. If the dependency is present only at compile time and omitted from the deployment package, the JVM cannot find them when instantiating event loops or channels.

Another failure mode occurs when Netty modules resolve to different versions. For example, `netty-transport` loads from one version while `netty-handler` comes from another. Classes may still be found, yet method signatures no longer match and the application hits `NoSuchMethodError`, `AbstractMethodError`, or similar linkage errors.

### Keeping Netty Module Versions Aligned

Netty is divided into multiple artifacts such as `netty-common`, `netty-buffer`, `netty-transport`, `netty-codec`, `netty-handler`, and specific transport modules. Manage versions centrally with the Netty BOM instead of declaring independent versions on each module.

Maven example:

```xml
<!-- Define netty.version in the project's version management configuration. -->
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
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-codec-http</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-handler</artifactId>
    </dependency>
</dependencies>
```

In production projects, `${netty.version}` must be defined in one central version-management location using a tested Netty release. Never use placeholder values or mix different `4.1.x` versions across modules. A BOM keeps dependency management consistent; it does not automatically guarantee compatibility across every third-party library in the application.

Inspect the resolved dependency graph with:

```bash
mvn dependency:tree -Dincludes=io.netty
```

Check both direct and transitive dependencies. If another library pulls in an older Netty version, resolve it via dependency management or deliberate exclusions, then re-inspect the graph.

## 2. Choosing Distribution Packaging: Thin JAR vs. Fat JAR

The classpath tells the JVM how to find dependencies; the package format determines how dependencies are distributed.

| Packaging Approach | Typical Structure | When Appropriate | What to Verify |
|---|---|---|---|
| Thin JAR | Application JAR alone; dependencies sit in `lib/` or are provided by runtime | Servers with explicit deployment and dependency-management pipelines | Launch command must construct the right classpath; all dependencies must ship with the app |
| Fat JAR / uber JAR | Application classes and dependency contents merged into one JAR | Simple single-artifact distribution | Colliding resource paths, service descriptors, JAR signatures, and native resources must be handled properly |
| Container image | JARs and dependencies packaged inside an image with JRE/JDK and base OS | Consistent environment-matched service deployment | Image must match CPU architecture, system ABI, and packaged native libraries |

With a thin JAR, a common launch setup places dependencies in `lib/` and includes that entire directory on the classpath. Classpath syntax differs between Windows and Unix-like systems; launch scripts should construct platform-appropriate classpaths rather than assuming identical separators everywhere.

With a fat JAR, the packaging tool merges contents from many JARs. This is not mere file concatenation: multiple dependencies may share identical resource paths such as `META-INF/services/...`, configuration files, or metadata. If the tool blindly keeps only one copy, runtime behavior can change even though every class file is present.

## 3. What Problem Does Shading Solve?

Shading bundles dependencies into the application artifact and, if necessary, renames packages of certain dependencies. It serves two main goals:

1. Creating a convenient single deployment artifact, typically an uber JAR.
2. Isolating a third-party library from another version with the same name supplied by another application or plugin.

For example, two plugins inside the same process might require two incompatible versions of a JSON library. Relocation rewrites the package of the library bundled in one plugin to avoid class-name collisions.

Shading does not automatically fix every conflict. If two dependencies rely on the same native library, protocol, or global resource, renaming Java packages may not isolate them. Nor does shading replace version management and compatibility testing.

### Example Maven Shade Plugin Configuration

The configuration below demonstrates building an uber JAR, merging service descriptors, and setting `Main-Class` in the manifest:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>${maven-shade-plugin.version}</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <transformers>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer" />
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                        <mainClass>com.example.server.Main</mainClass>
                    </transformer>
                </transformers>
                <filters>
                    <filter>
                        <artifact>*:*</artifact>
                        <excludes>
                            <exclude>META-INF/*.SF</exclude>
                            <exclude>META-INF/*.DSA</exclude>
                            <exclude>META-INF/*.RSA</exclude>
                            <exclude>META-INF/*.EC</exclude>
                        </excludes>
                    </filter>
                </filters>
            </configuration>
        </execution>
    </executions>
</plugin>
```

`${maven-shade-plugin.version}` should be defined centrally in the project. `ServicesResourceTransformer` merges `META-INF/services/*` files so `ServiceLoader` providers are not lost when multiple JARs carry the same descriptor. `ManifestResourceTransformer` sets the entry-point class when running with `java -jar`.

Signature files such as `.SF`, `.DSA`, `.RSA`, or `.EC` validate original JAR contents. Because Shade modifies JAR contents, old signatures no longer validate the new artifact, so those signature files usually must be excluded from the shaded package. Excluding signatures does not mean dropping dependency license and notice obligations; preserve license notices per project distribution policy.

Never apply broad filters like excluding all of `META-INF/**` unchecked. That can strip service descriptors, metadata, or native resources Netty relies on. In particular, inspect `META-INF/native/**` inside the final artifact if the application uses native transports or native TLS.

### Relocation: Controlled Package Renaming

Example relocating a third-party library:

```xml
<relocations>
    <relocation>
        <pattern>com.vendor.codec</pattern>
        <shadedPattern>com.example.internal.vendor.codec</shadedPattern>
    </relocation>
</relocations>
```

After relocation, bytecode references the new package. However, class names stored as strings in configuration files, annotations, reflection calls, or service descriptors may require special handling. Inspect string-based class lookups alongside resources and metadata read at runtime.

For Netty, do not relocate the entire `io.netty` package by default. Netty has tightly coupled modules, platform detection, native library loading, and internal resources. Renaming part or all of Netty's namespace can break cross-module references or mismatch resource paths. Consider relocating Netty only when a concrete isolation requirement demands it, you thoroughly understand how your version loads native resources, and you test the final artifact on every target deployment platform.

Bytecode-analysis JAR minimization options also warrant caution. Classes loaded via reflection, `ServiceLoader`, configuration strings, or dynamic registries may appear unused to static analysis. When enabling minimization, test all dynamic loading paths and runtime-configured codecs/providers.

## 4. Native Dependencies in Netty

Netty can run on pure-Java NIO transport. On select platforms, Netty also supplies native transports to leverage OS APIs. Native transport and native TLS are two independent choices.

### NIO, epoll, and kqueue

| Transport | Primary Platforms | Characteristics |
|---|---|---|
| NIO | JVM platforms supporting Java NIO | Portable option, requires no separate native transport |
| epoll | Linux | Uses Linux epoll API; requires compatible native library |
| kqueue | macOS and supported BSD systems | Uses kqueue API; requires compatible native library |

Common classes include `NioEventLoopGroup` and `NioSocketChannel` for NIO; `EpollEventLoopGroup`, `EpollSocketChannel`, and `EpollServerSocketChannel` for epoll; `KQueueEventLoopGroup` and matching channels for kqueue.

Native transports are not mandatory for Netty to work. If no compatible native library is available, NIO remains a sensible fallback for many services. Choose native transports only when real-workload measurements prove a clear benefit and deployment environments provide the exact matching binary.

### Declaring epoll for the Deployment Platform

Example dependency for Linux x86-64:

```xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport-native-epoll</artifactId>
    <classifier>linux-x86_64</classifier>
</dependency>
```

This example targets one specific deployment platform. The classifier must match the OS and CPU architecture where the application runs. Different Netty releases may support different classifiers; inspect artifacts for your exact managed version. A Linux x86-64 build is not a universal native package for Windows, macOS, or Linux ARM64.

If source code directly references `Epoll*` classes, the dependency must exist on the compile classpath. If the application wants optional native transport per environment without coupling directly to platform classes, extract transport selection into a separate module or controlled abstraction/provider. Define explicitly how providers are discovered and how fallback behaves.

### Selecting epoll When Available, Falling Back to NIO

The example below selects a transport for a TCP server. It assumes the epoll dependency is present on the classpath; loading the native library may still fail on the current host platform.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class TcpServer {
    public static void start(int port) throws InterruptedException {
        EventLoopGroup bossGroup;
        EventLoopGroup workerGroup;
        Class<? extends ServerChannel> serverChannelClass;

        if (Epoll.isAvailable()) {
            bossGroup = new EpollEventLoopGroup(1);
            workerGroup = new EpollEventLoopGroup();
            serverChannelClass = EpollServerSocketChannel.class;
        } else {
            Throwable cause = Epoll.unavailabilityCause();
            System.err.println("Epoll unavailable; using NIO: " + cause);
            bossGroup = new NioEventLoopGroup(1);
            workerGroup = new NioEventLoopGroup();
            serverChannelClass = NioServerSocketChannel.class;
        }

        try {
            Channel server = new ServerBootstrap()
                    .group(bossGroup, workerGroup)
                    .channel(serverChannelClass)
                    // .childHandler(...) configures the pipeline for new connections
                    .bind(port)
                    .sync()
                    .channel();

            server.closeFuture().sync();
        } finally {
            workerGroup.shutdownGracefully().syncUninterruptibly();
            bossGroup.shutdownGracefully().syncUninterruptibly();
        }
    }

    private TcpServer() {
    }
}
```

In a complete application, configure `.childHandler(...)` to set up each connection's pipeline. For datagram or client channels, select the corresponding channel classes rather than the server socket class shown here.

`Epoll.isAvailable()` checks whether Netty can use epoll in the current process. When `false`, `Epoll.unavailabilityCause()` exposes the reason for logging. Explicitly log the selected transport at startup; if production expects epoll yet silently falls back to NIO, detect that via logs or metrics.

### Native TLS Is a Separate Choice

Netty supports TLS via the JDK provider or an OpenSSL/BoringSSL-backed provider via `netty-tcnative`. Using epoll does not imply TLS uses OpenSSL; conversely, native TLS can be paired with NIO transport.

Example selecting the TLS provider by availability:

```java
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

SslProvider provider = OpenSsl.isAvailable()
        ? SslProvider.OPENSSL
        : SslProvider.JDK;

SslContext sslContext = SslContextBuilder.forServer(certificateFile, privateKeyFile)
        .sslProvider(provider)
        .build();
```

Place this code inside the server's TLS initialization with actual certificate paths. When OpenSSL is unavailable, the JDK provider serves as fallback; the application must still verify TLS versions, cipher suites, certificates, private keys, and security policies. Never treat `OpenSsl.isAvailable()` returning `true` as proof that TLS configuration is secure or compliant.

When using `netty-tcnative-boringssl-static` or platform-classified tcnative artifacts, verify how your exact version is published and which platforms are supported. Native TLS has its own lifecycle and binaries; an epoll dependency does not supply it.

## 5. Environmental Conditions Affecting Native Libraries

Having the right classifier name is still not enough to guarantee a native library loads. Consider the full runtime environment:

- **OS and CPU architecture:** Linux x86-64, Linux ARM64, and macOS ARM64 require matching binaries. Never assume build-host architecture matches target runtime hosts.
- **ABI and libc:** glibc-based Linux images and musl-based images may be incompatible with the same binary. Check ABI requirements for the native artifact and final base image.
- **Filesystem permissions:** Netty may extract native resources into a temporary directory before loading. Non-writable directories, `noexec` mount restrictions, or locked-down containers can break this step.
- **Classloaders:** plugin hosts or application servers may load multiple Netty copies across separate classloaders. That can trigger class conflicts and native-library loading issues.
- **Actual deployed artifacts:** having a dependency on a developer machine does not prove it made it into the container image or release directory.

Specifically, inspect native resources after shading and after building container images. A native dependency present in the dependency tree yet stripped by a packaging filter from the final JAR cannot load at runtime.

## 6. Choosing Packaging Configurations by Application Type

| Context | Typical Suitable Setup | Rationale and Trade-offs |
|---|---|---|
| Netty service deployed on one fixed Linux platform | Thin JAR or container image, manage Netty with BOM, add matching epoll classifier if benchmarks justify it | Clean dependency graph inspection; native binaries tie to target platform |
| Multi-OS application | Thin JAR defaulting to NIO; package native transports per target distribution if needed | Reduces risk of loading wrong native binaries; requires managing multiple distribution variants if native is enabled |
| Single-JAR deployment requirement | Fat JAR via Shade, merge service descriptors, preserve native resources | Simple distribution; requires thorough verification of merged contents |
| Plugin running in a host with conflicting dependency versions | Isolate third-party dependencies via classloaders or selective relocation | Reduces package collisions; increases reflection, service, and native-loading complexity |
| Service requiring native TLS | Add appropriate tcnative, verify actual provider and JDK fallback | TLS provider controlled independently from transport; binary must match host environment |

A pragmatic rule of thumb is starting with NIO and pure-Java dependencies. Then measure CPU, connection count, latency, and throughput in a production-like environment. If epoll or native TLS yields clear measurable gains, add the matching native artifact for each target deployment and maintain either a fallback path or fail-fast startup per operational policy.

If native transport is mandatory for the system, silent fallback can mask misconfigured deployments. In that case, check at startup and fail fast with a clear message when native transport is unavailable. If native transport is only an optional optimization, falling back to NIO keeps the app portable across more environments.

## 7. Pre-Release Artifact Verification Workflow

Verify at three levels: dependency graph, package contents, and runtime. Each step answers a different question.

### Step 1: Inspect the Dependency Graph

```bash
mvn dependency:tree -Dincludes=io.netty
```

Confirm Netty modules resolve to the same version line. Verify native classifiers match the deployment target and no unexpected exclusions exist.

### Step 2: Inspect JAR Contents

```bash
jar tf target/application.jar
```

For fat JARs, check Netty classes, service descriptors, and required native resource paths. If your packager places dependencies in subdirectories or uses a custom executable JAR layout, inspect using that layout's structure.

### Step 3: Run the Final Artifact in the Target Environment

Execute the exact release artifact inside the target image or OS. Do not test solely from an IDE or Maven's classpath, as both can supply dependencies missing from the final package.

At startup, log:

- Resolved Netty version.
- Selected transport: NIO, epoll, or kqueue.
- Unavailability cause if native transport is unavailable.
- Selected TLS provider: JDK or OpenSSL.
- Java version, OS, and runtime architecture.

### Step 4: Test Real Behavior

Run smoke tests for both connection establishment and teardown. For TCP servers, verify bind, accept, read/write, timeouts, and shutdown. For UDP, verify sending/receiving datagrams and address handling. With TLS, verify handshakes, certificate validation, hostname verification, and invalid certificate rejection.

Also test on every image flavor and architecture the product commits to supporting. A test passing on Linux x86-64 does not verify compatibility with ARM64 or Alpine images.

## 8. Diagnosing Common Packaging Errors

| Symptom | Possible Cause | How to Verify and Fix |
|---|---|---|
| `ClassNotFoundException` | Class missing from runtime classpath or omitted from artifact | Check launch command, dependency tree, and JAR contents; add missing runtime dependency |
| `NoClassDefFoundError` | Missing dependency, or earlier class initialization failed | Read root cause in stack trace; check static initializer and native-loading errors |
| `NoSuchMethodError` / `AbstractMethodError` | Modules or libraries compiled against incompatible versions | Inspect dependency graph, BOM, and transitive dependencies; align versions and rebuild |
| `UnsatisfiedLinkError` | Native library missing, wrong arch/ABI, failed to extract, or failed to load | Inspect `unavailabilityCause()`, classifier, libc, temp dir permissions, and `META-INF/native/**` |
| `Epoll.isAvailable()` returns `false` | Unsupported platform or native library failed to load | Log `Epoll.unavailabilityCause()`; verify environment and decide fallback vs. fail-fast |
| `ServiceLoader` misses providers after shading | Service descriptor overwritten or dropped from uber JAR | Add `ServicesResourceTransformer`; inspect `META-INF/services/*` in final artifact |
| App works in IDE but fails via JAR | IDE supplies broader classpath than release package | Run built artifact using exact production command; check contents and manifest |
| Errors appear only inside containers | Base image, CPU arch, libc, filesystem permissions, or temp dir differ from build host | Test inside the exact final image; verify ABI and native extraction/load permissions |

Do not treat `UnsatisfiedLinkError` by blindly stuffing multiple classifiers into one package. First identify the exact runtime platform and native artifact Netty looks for. Bundling multiple incompatible binaries bloats artifacts and complicates diagnostics.

## 9. Packaging Mistakes to Avoid

**Mixing Netty versions.** Declaring individual module versions or letting transitive dependencies decide can yield an inconsistent graph. Use the BOM and verify the graph after every dependency edit.

**Treating shading as a universal conflict cure.** Relocation only rewrites class names and references visible to static analysis. Reflection, service descriptors, resources, and native libraries still require verification.

**Stripping all metadata when creating fat JARs.** Files inside `META-INF` affect service discovery, licenses, multi-release JARs, and native loading. Exclude only entries confirmed unnecessary.

**Packaging natives based on the build host.** Build hosts and runtime hosts often differ in OS or CPU. Pick classifiers for the target deployment, not the local build environment arbitrarily.

**Assuming native transport is always faster.** Performance depends on workload, event loop tuning, message sizes, connection counts, pipeline design, and OS limits. Benchmark representative load first.

**Unobserved fallbacks.** If an app expects epoll yet runs NIO, checking only that the server bound successfully misses operational differences. Log and emit metrics for the actual transport and provider in use.

## 10. Applied Exercise

A Netty-based TCP service runs fine on a developer laptop, yet fails to locate the TLS provider when packaged as an uber JAR. On a Linux x86-64 host, the app also reports epoll unavailable and falls back to NIO.

Plan an investigation in the following order:

1. Print the dependency tree and confirm all Netty modules resolve to the same version.
2. Inspect `META-INF/services/*` inside the uber JAR to see if service descriptors were overwritten or dropped.
3. Inspect Shade configuration, especially transformers and filters touching `META-INF/**`.
4. Verify tcnative and native epoll dependencies use the right artifacts/classifiers for Linux x86-64.
5. Check native resources inside the final JAR, temporary directory permissions, and the cause returned by `Epoll.unavailabilityCause()`.
6. Re-run the final artifact inside the actual production container, logging the active TLS provider and transport.

The findings must isolate three separate questions: whether Java providers are discovered via service metadata, whether native TLS loads, and whether native epoll matches the running Linux environment. All three can fail together in one deployment yet must be verified independently.

## 11. Takeaways for Netty Packaging Design

The classpath governs which classes the JVM sees; shading governs how dependencies are bundled and optionally renamed; native dependencies determine whether the process can load machine code matching the OS and CPU. These three layers interact, yet none replaces the others.

Align versions via the BOM, preserve required resources when shading, match native artifacts to target platforms, and test the exact final artifact in the real runtime. For transport and TLS, always observe the active provider and decide explicitly when fallback is acceptable. Doing so keeps Netty packaging consistent, diagnosable, and repeatable across every supported environment.
