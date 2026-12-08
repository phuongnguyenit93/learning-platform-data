# Packaging Native Artifacts by OS and CPU Architecture

## 1. Where Do Native Artifacts Appear in a Netty Application?

A Netty application written in Java can be compiled into bytecode and run on different operating systems. However, if the application chooses a **native transport** (such as *epoll* on Linux or *kqueue* on macOS), it additionally needs a library compiled for **the operating system and CPU architecture of the running process**.

For example, the same TCP gateway may be built on an Apple Silicon macOS machine, in a Linux x86-64 CI runner, and deployed to a Linux ARM64 container. The Java code stays largely identical, yet a JAR containing the native binary for `linux-x86_64` **does not replace** a JAR containing the binary for `linux-aarch_64`. If chosen incorrectly, the application may compile cleanly yet fail to load the library at runtime.

In the **Transport** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module, this lesson explains how to package native artifacts for asynchronous network clients/servers, select `EventLoopGroup` and `Channel`, and preserve compatibility with pipelines/codecs, `ByteBuf`, reference counting, backpressure, and TLS. The goal is to know how to choose the right dependencies for the **deployment platform**, verify the library actually loads, and decide when to use Java NIO as a fallback.

```text
io.netty:netty-transport-native-epoll:<version>:linux-x86_64
         └── artifactId ────────────────┘ └classifier┘

Java JAR: contains classes usable across compatible JVMs.
Native JAR: contains binaries dependent on OS / CPU / ABI.
```

**Key point:** the classifier is chosen according to the **application runtime environment**, not by default according to the developer machine or the CI runner's architecture.

## 2. Java NIO, epoll, and kqueue in Netty

Netty provides transports with a unified programming model but different OS integration mechanisms:

| Transport | Typical environment | EventLoopGroup | TCP server Channel | TCP client Channel |
| --- | --- | --- | --- | --- |
| Java NIO | JVMs on platforms supported by Java NIO | `NioEventLoopGroup` | `NioServerSocketChannel` | `NioSocketChannel` |
| Native epoll | Linux, with compatible binary/ABI | `EpollEventLoopGroup` | `EpollServerSocketChannel` | `EpollSocketChannel` |
| Native kqueue | macOS/BSD, with compatible binary/ABI | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` | `KQueueSocketChannel` |

For UDP, there are corresponding classes such as `NioDatagramChannel`, `EpollDatagramChannel`, and `KQueueDatagramChannel` if supported by the transport and release. Choosing a native transport does not change protocol semantics: **TCP is a byte stream; UDP preserves datagram boundaries**.

Java NIO is the easiest cross-platform deployment choice. On Linux, the JDK itself may also use epoll underneath to implement its selector; therefore choosing Netty native epoll **does not automatically mean higher performance**. Selection should be based on specific features, benchmarks, and operational requirements.

Do not mix mismatched event loop and channel types:

```java
// Compatible pairs:
new NioEventLoopGroup();   // uses NioServerSocketChannel
new EpollEventLoopGroup(); // uses EpollServerSocketChannel
new KQueueEventLoopGroup();// uses KQueueServerSocketChannel
```

If the event loop group is NIO while the channel is epoll, channel registration can fail. This is an application configuration error, distinct from a missing native binary error.

## 3. How Do Java Classes Differ from Native Binaries?

Several releases in the Netty 4.x line split *Java classes* and native binaries into separate modules:

| Component | Role |
| --- | --- |
| `netty-transport` | Common channel/API infrastructure |
| `netty-transport-classes-epoll` | Java classes to reference epoll |
| `netty-transport-native-epoll` with classifier | Epoll native binary |
| `netty-transport-classes-kqueue` | Java classes to reference kqueue |
| `netty-transport-native-kqueue` with classifier | Kqueue native binary |
| `netty-transport-native-unix-common` and other dependencies | Shared components for native transports depending on version |

Depending on the Netty version, module splits may vary. Inspect the dependency tree of **the exact Netty version actually used**.

The most common mistake: the project has the `Epoll` class so the code compiles, yet at runtime it lacks the JAR containing the native library. Conversely, having a JAR with the native binary without the classes module is also insufficient for the application to reference `EpollEventLoopGroup`.

Three questions must be distinguished:

1. **Compile:** are `Epoll`/`KQueue` classes on the compile classpath?
2. **Package:** is the native JAR with the right classifier on the runtime classpath and still inside the deployed artifact?
3. **Load:** can the JVM on the target system load the binary, including native/ABI dependencies?

Only when the third step succeeds can the native transport actually be instantiated and used.

## 4. Classifiers by OS and CPU

In Maven, a coordinate can include `groupId`, `artifactId`, `version`, `type`, and `classifier`. For native artifacts, the classifier distinguishes binary variants sharing the same artifactId/version.

| Target platform | Architecture | Example classifier | Typical native transport considered |
| --- | --- | --- | --- |
| Linux | x86-64 / AMD64 | `linux-x86_64` | epoll |
| Linux | ARM64 / AArch64 | `linux-aarch_64` | epoll |
| macOS | Intel x86-64 | `osx-x86_64` | kqueue |
| macOS | Apple Silicon ARM64 | `osx-aarch_64` | kqueue |
| Windows | x86-64 or ARM64 | epoll/kqueue not applicable | Java NIO |

These are **common names in Netty 4.x releases supporting the corresponding platforms**. Not every version/module publishes every variant. Verify that the exact artifact/version/classifier exists in the repository before using it.

Architecture strings do not necessarily match what the JVM reports. For instance, Java may report `os.arch=amd64` or `aarch64`, whereas classifier names commonly use `x86_64` and `aarch_64`. Do not naively concatenate `System.getProperty("os.name")` with `os.arch` and assume that produces the exact classifier name.

### Build platform differs from deployment platform

| Built on | Deployed to | Native dependency to consider |
| --- | --- | --- |
| Windows x86-64 | Linux x86-64 | epoll `linux-x86_64`, if native is desired |
| macOS ARM64 | Linux ARM64 | epoll `linux-aarch_64`, not a macOS classifier |
| Linux x86-64 CI | macOS ARM64 | kqueue `osx-aarch_64` |
| Linux x86-64 CI | Windows | Java NIO |

In Docker, consider the architecture of **the JDK inside the container and the runtime image**, especially with multi-architecture builds. If macOS uses Rosetta or containers use CPU emulation, the process architecture must also be verified rather than relying solely on physical CPU.

## 5. Maven: Configuring Dependencies per Target Platform

Below are **illustrative configuration snippets for Netty 4.x versions that split out classes-epoll/classes-kqueue modules**. Replace `YOUR_NETTY_VERSION` with a real Netty version verified by your project. Do not leave that placeholder literally when building.

Use the BOM to align Java module versions:

```xml
<properties>
    <netty.version>YOUR_NETTY_VERSION</netty.version>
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
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-codec</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-classes-epoll</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-classes-kqueue</artifactId>
    </dependency>
</dependencies>
```

Maven uses `${netty.version}` to read the value from `properties`. Modules like `netty-handler` must also be added when using `SslHandler` or corresponding handlers.

Next, create profiles for **Linux x86-64 target** and **macOS ARM64 target**:

```xml
<profiles>
    <profile>
        <id>native-linux-amd64</id>
        <dependencies>
            <dependency>
                <groupId>io.netty</groupId>
                <artifactId>netty-transport-native-epoll</artifactId>
                <version>YOUR_NETTY_VERSION</version>
                <classifier>linux-x86_64</classifier>
                <scope>runtime</scope>
            </dependency>
        </dependencies>
    </profile>

    <profile>
        <id>native-macos-arm64</id>
        <dependencies>
            <dependency>
                <groupId>io.netty</groupId>
                <artifactId>netty-transport-native-kqueue</artifactId>
                <version>YOUR_NETTY_VERSION</version>
                <classifier>osx-aarch_64</classifier>
                <scope>runtime</scope>
            </dependency>
        </dependencies>
    </profile>
</profiles>
```

You can add a Linux ARM64 profile using `netty-transport-native-epoll` and `linux-aarch_64`, or macOS Intel using `netty-transport-native-kqueue` and `osx-x86_64`, if supported by the actual release.

```bash
mvn -Pnative-linux-amd64 package
mvn -Pnative-macos-arm64 package
```

Maven profiles are typically activated in **target-specific pipelines**. Building the macOS profile on Linux may only resolve/package the dependency; that **is not** testing that native kqueue works on Linux. You must run smoke tests on the target macOS machine.

**Why declare an explicit version for classifier artifacts?** Maven dependency management matches coordinates including classifier and type. Depending on the BOM/module, a dependency with a classifier may require its own version. Writing the version explicitly and checking the tree helps avoid confusing resolution issues; most importantly, never mix Netty modules of different versions.

## 6. Gradle: Adding Native Binaries on runtimeClasspath

The example below uses **Groovy DSL**. It keeps Java classes on the compile classpath and only adds the binary when a target platform is selected:

```groovy
def nettyVersion = "YOUR_NETTY_VERSION"
def targetPlatform = providers.gradleProperty("targetPlatform").orNull

dependencies {
    implementation platform("io.netty:netty-bom:$nettyVersion")
    implementation "io.netty:netty-transport"
    implementation "io.netty:netty-codec"
    implementation "io.netty:netty-transport-classes-epoll"
    implementation "io.netty:netty-transport-classes-kqueue"

    if (targetPlatform == "linux-x86_64") {
        runtimeOnly "io.netty:netty-transport-native-epoll:$nettyVersion:linux-x86_64"
    } else if (targetPlatform == "linux-aarch_64") {
        runtimeOnly "io.netty:netty-transport-native-epoll:$nettyVersion:linux-aarch_64"
    } else if (targetPlatform == "osx-aarch_64") {
        runtimeOnly "io.netty:netty-transport-native-kqueue:$nettyVersion:osx-aarch_64"
    }
}
```

```bash
./gradlew -PtargetPlatform=linux-x86_64 build
./gradlew -PtargetPlatform=linux-aarch_64 build
```

These parameters illustrate build architecture; real applications may choose profiles, variants, or convention plugins per pipeline. For **fat JARs, Docker images, and application distributions**, ensure runtime dependencies actually end up in the final artifact, because `runtimeOnly` only defines a Gradle configuration and does not by itself dictate how packaging plugins copy JARs.

## 7. Selecting Transport at Runtime: Availability and Fallback

Do not assume a native transport works just because the OS is Linux or macOS. The APIs:

- `Epoll.isAvailable()` and `Epoll.unavailabilityCause()`.
- `KQueue.isAvailable()` and `KQueue.unavailabilityCause()`.

allow the application to determine whether the native transport is available **in the running JVM**.

Selection template for a TCP server:

```java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class TransportSelection {
    public final String name;
    public final EventLoopGroup bossGroup;
    public final EventLoopGroup workerGroup;
    public final Class<? extends ServerChannel> serverChannel;

    private TransportSelection(
            String name,
            EventLoopGroup bossGroup,
            EventLoopGroup workerGroup,
            Class<? extends ServerChannel> serverChannel) {
        this.name = name;
        this.bossGroup = bossGroup;
        this.workerGroup = workerGroup;
        this.serverChannel = serverChannel;
    }

    public static TransportSelection choose() {
        if (Epoll.isAvailable()) {
            return new TransportSelection(
                "epoll",
                new EpollEventLoopGroup(1),
                new EpollEventLoopGroup(),
                EpollServerSocketChannel.class
            );
        }
        if (KQueue.isAvailable()) {
            return new TransportSelection(
                "kqueue",
                new KQueueEventLoopGroup(1),
                new KQueueEventLoopGroup(),
                KQueueServerSocketChannel.class
            );
        }
        return new TransportSelection(
            "nio",
            new NioEventLoopGroup(1),
            new NioEventLoopGroup(),
            NioServerSocketChannel.class
        );
    }

    public void shutdown() {
        bossGroup.shutdownGracefully();
        workerGroup.shutdownGracefully();
    }
}
```

Usage in server startup (assuming `ServerBootstrap`, `ChannelInitializer`, `SocketChannel`, and the codecs are imported):

```java
TransportSelection t = TransportSelection.choose();
try {
    ServerBootstrap bootstrap = new ServerBootstrap()
        .group(t.bossGroup, t.workerGroup)
        .channel(t.serverChannel)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline().addLast(
                    new LineBasedFrameDecoder(8192),
                    new StringDecoder(StandardCharsets.UTF_8),
                    new StringEncoder(StandardCharsets.UTF_8),
                    new SimpleChannelInboundHandler<String>() {
                        @Override
                        protected void channelRead0(
                                ChannelHandlerContext ctx, String text) {
                            ctx.writeAndFlush("ACK:" + text + "\n");
                        }
                    }
                );
            }
        });

    Channel listener = bootstrap.bind(9000).sync().channel();
    System.out.println("transport=" + t.name);
    listener.closeFuture().sync();
} finally {
    t.shutdown();
}
```

**Limitation of this pattern:** the project must have **epoll and kqueue classes on the runtime classpath** to reference them directly in code. If a classes module is completely absent, `NoClassDefFoundError` may occur before `isAvailable()` can return false. When building an optional plugin mechanism, isolate code depending on native classes or check for class presence before referencing them.

What differs across branches is **event loop + channel class**, while business pipeline, framing, and `ByteBuf` still use the same Netty APIs.

```java
System.out.println("os.name=" + System.getProperty("os.name"));
System.out.println("os.arch=" + System.getProperty("os.arch"));
System.out.println("Epoll available=" + Epoll.isAvailable());
if (!Epoll.isAvailable()) {
    System.out.println("Epoll reason=" + Epoll.unavailabilityCause());
}
System.out.println("KQueue available=" + KQueue.isAvailable());
if (!KQueue.isAvailable()) {
    System.out.println("KQueue reason=" + KQueue.unavailabilityCause());
}
```

For applications that **strictly require** epoll/kqueue for a specific native feature, fail fast with the cause message. For applications using native as an optional optimization, falling back to Java NIO is a reasonable choice, provided the actual transport is clearly recorded in logs/metrics.

## 8. How Are Native Files Packaged and Loaded?

Many Netty native JARs contain binaries under a resource path such as `META-INF/native`. When the transport initializes, Netty locates and loads the native library via the JVM's native loading mechanism; depending on platform/version, loading may require extracting the resource to a temporary directory.

```mermaid
flowchart TD
    C["CI builds for target OS/CPU"]
    R["Resolve artifact + classifier"]
    P["Package JAR or image"]
    J["Run JVM on target environment"]
    A{"Classes + binary + ABI<br/>compatible?"}
    N["Native transport available"]
    E["Native transport unavailable"]
    F{"Application policy?"}
    NIO["Fall back to Java NIO"]
    FAIL["Fail fast with cause"]
    C --> R --> P --> J --> A
    A -->|yes| N
    A -->|no| E --> F
    F -->|optional| NIO
    F -->|required| FAIL
```

Failures can stem from the wrong classifier, a JAR missing from the runtime classpath, missing shared libraries, incompatible libc, or a native extraction directory lacking write/execute permissions. In hardened containers or read-only filesystems, verify the environment works with the loader mechanism in use; avoid loosening permissions recklessly.

### 8.1. Thin JAR with separate dependencies

An easily inspectable layout:

```text
app/
  app.jar
  lib/
    netty-common-<version>.jar
    netty-buffer-<version>.jar
    netty-transport-<version>.jar
    netty-transport-classes-epoll-<version>.jar
    netty-transport-native-epoll-<version>-linux-x86_64.jar
    ... other required libraries ...
```

This is an **illustrative model**, not an exhaustive list of all dependencies. Keeping native JARs intact and using an appropriate classpath/launcher can simplify resource inspection.

### 8.2. Fat JAR, shaded JAR, and resource filtering

When using Maven Shade, Gradle Shadow, or repackaging plugins, verify:

1. `META-INF/native` resources inside the native JAR still exist in the final artifact.
2. No resource filtering/exclusion rule or duplicate-file overwrite caused the binary to disappear.
3. Class/library *relocation* did not break the native loading mechanism.
4. Java modules and native binaries have matching compatible versions.
5. Run **the final packaged artifact**, not just the IDE classpath.

A dependency tree that looks right does not prove the published artifact still contains the native binary.

## 9. Multi-Architecture Docker, glibc, and musl

### 9.1. Images for AMD64 and ARM64

Two typical targets:

```text
linux/amd64:
  Linux x86-64 base image + x86-64 JDK
  + native epoll classifier linux-x86_64

linux/arm64:
  Linux ARM64 base image + ARM64 JDK
  + native epoll classifier linux-aarch_64
```

With multi-platform images, CI can build both variants and combine them into a manifest. Each variant needs a base image, JDK, and native dependency matching **the target image**. Do not rely solely on `uname -m` on the build host when cross-building.

### 9.2. Linux x86-64 alone is not enough to guarantee ABI

On Linux, even with the same CPU architecture, different runtime C libraries can cause binary loading failures. In particular, Debian/Ubuntu typically use **glibc**, while Alpine Linux typically uses **musl**.

| Condition | Must confirm |
| --- | --- |
| Kernel/OS | Binary is published for the exact OS and supported environment |
| CPU architecture | x86-64 or AArch64, the architecture of **the JVM process** |
| libc/ABI | glibc, musl, or other libraries/ABIs required by the binary |
| Dynamic dependencies | Dynamic shared libraries and minimum versions are present |
| Filesystem/permissions | Native resources can be found, extracted, and loaded |
| Netty version | Java classes/native binaries have a compatible version set |

**Do not invent classifiers** like `linux-musl-x86_64` without checking whether the exact artifact/version has been published. If no compatible binary exists, choose a base image with a matching libc or use Java NIO.

### 9.3. Minimum diagnostic information

Inside the JVM:

```java
System.out.println(System.getProperty("os.name"));
System.out.println(System.getProperty("os.arch"));
System.out.println(System.getProperty("java.version"));
```

On the actual Linux/container environment:

```bash
uname -s
uname -m
ldd --version
```

Note that `ldd` may be absent or display output differently across minimal images. Use a libc detection method appropriate for the environment.

## 10. Distinguishing Native Transport from Native TLS

Native transport and native SSL/TLS are not the same dependency:

| Component | Role | Example |
| --- | --- | --- |
| Native epoll/kqueue | Handles socket/event I/O | `netty-transport-native-epoll` / `netty-transport-native-kqueue` |
| Netty TLS handler | Integrates encryption/decryption into pipeline | `SslHandler`, `SslContext` |
| TLS provider | TLS engine implementation | `SslProvider.JDK` or `SslProvider.OPENSSL` if native provider available |

You can use **NIO + native TLS**, or **epoll + JDK TLS**. `Epoll` availability does not prove `OpenSsl` is available.

`netty-tcnative` or `netty-tcnative-boringssl-static` are artifacts related to native TLS. Their versions **may follow their own versioning scheme**; do not blindly set the native TLS version equal to `netty.version`. Look up the compatibility matrix for your Netty version and corresponding platform classifier.

```java
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslProvider;

SslProvider provider = OpenSsl.isAvailable()
        ? SslProvider.OPENSSL
        : SslProvider.JDK;

// Use provider when building an appropriate SslContext.
// Certificates, trust, hostname verification, and TLS policies
// must still be configured according to your actual threat model.
```

When native SSL fails to load, `OpenSsl.unavailabilityCause()` provides diagnostic details. Do not try to fix TLS errors merely by changing the TCP channel type.

## 11. Verifying Artifacts and Running Tests on the Target Environment

### 11.1. Inspecting resolved dependencies

With Maven:

```bash
mvn dependency:tree -Dincludes=io.netty
mvn dependency:build-classpath
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency netty-transport-native-epoll
```

Confirm the right modules, right versions, right classifiers, right runtime scope, no conflicting duplicate Netty sets, and no lost native resources during packaging.

### 11.2. Running real smoke tests

On **the exact OS, CPU architecture, and base image to be deployed**, perform:

1. Record JVM/OS details and verify `Epoll.isAvailable()` or `KQueue.isAvailable()`.
2. If unavailable, record `unavailabilityCause()` instead of guessing.
3. Create compatible event loop group and channel, bind a TCP/UDP port, and exchange real data.
4. Verify decoders/encoders and timeout policies behave the same as under NIO.
5. If using TLS, test handshakes separately and check `OpenSsl.isAvailable()` if native TLS is selected.
6. Close channels/groups and check for no leaked threads, descriptors, or `ByteBuf`s.

**EmbeddedChannel does not test native packaging.** It runs the pipeline/handlers inside JVM memory, which is very helpful for framing, codecs, and reference counting, but does not open kernel sockets or verify epoll/kqueue loaded properly. Integration tests with real sockets are required.

## 12. Cross-Platform Testing Matrix

| Deployment environment | Reasonable expectation | Mandatory test |
| --- | --- | --- |
| Compatible Linux AMD64 glibc | epoll with `linux-x86_64` if packaged | Native available + TCP smoke test |
| Compatible Linux ARM64 glibc | epoll with `linux-aarch_64` if artifact published | Native available on ARM64 |
| macOS Intel | kqueue with `osx-x86_64` if artifact published | Native available + TCP smoke test |
| macOS Apple Silicon | kqueue with `osx-aarch_64` if artifact published | Native available on ARM64 |
| Windows | Java NIO | NIO server/client runs normally |
| Linux musl / restricted image | NIO or verified native binary | Test native loading inside real image |

If SLAs or infrastructure config **mandate native**, tests must fail when runtime falls back unexpectedly. If native is solely an optimization, tests must verify monitored fallback still serves the protocol properly.

## 13. Common Errors

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `Epoll.isAvailable() == false` on Linux | Missing JAR, wrong classifier, ABI or loader error | Print `unavailabilityCause()`, inspect runtime classpath and image |
| `KQueue.isAvailable() == false` on macOS ARM64 | Only Intel artifact present, missing native, or incompatible binary | Check JVM arch and `osx-aarch_64` artifact |
| `NoClassDefFoundError` for `Epoll`/`KQueue` | Missing classes module at runtime | Add classes module with right version/scope |
| `UnsatisfiedLinkError` | Native binary failed to load | Check `META-INF/native`, ABI, system dependencies, permissions |
| Build succeeds but container fails | CI OS/CPU/libc differs from target | Build/deploy per target, smoke-test final image |
| Alpine fails, Debian works | Libc or native dependency difference | Verify binary supports musl; consider base image or NIO |
| Bind error after switching NIO to epoll | EventLoopGroup and Channel mismatch | Choose compatible pair |
| Fat JAR has code but lacks native | Resources filtered/overwritten | Inspect final artifact, fix packaging config |
| TLS fails even though epoll works | Separate TLS provider/cert/trust configuration | Check `OpenSsl.isAvailable()` and handshake |
| Handler slow even with native available | CPU, blocking tasks, outbound queue | Measure event loop latency, `ByteBuf`, backpressure, and downstream services |

Separate **native loading errors at startup** from **business or performance errors after the server is running**. Swapping codecs, increasing backlog, or changing allocators will not solve loading a binary for the wrong architecture.

## 14. Real-World Scenario: Gateway Running on Linux AMD64 and ARM64

A Netty gateway receives TCP frames from thousands of devices, authenticates them, updates state, and sends ACKs. Developers use Windows/macOS; production has Linux AMD64 and ARM64 nodes.

Deployment workflow:

1. **Keep a shared pipeline.** `ChannelInitializer` configures framing decoder, authentication handler, ACK codec, and TLS if needed. Do not rewrite handlers when switching transports.
2. **Isolate transport selection.** A single class selects compatible `EventLoopGroup`/`Channel`, checks `Epoll.isAvailable()`, and chooses fallback or fail-fast as required.
3. **Build two images.** The Linux AMD64 image includes the `linux-x86_64` native binary; the ARM64 image includes `linux-aarch_64` when a compatible artifact exists.
4. **Inspect packaging.** Check resolved dependencies and native resources in the published artifact, not only the IDE classpath.
5. **Smoke-test on the exact CPU/image.** Bind the port, send a frame split across multiple TCP reads, receive ACK, close sockets and event loop groups.
6. **Bound load.** Once native works, still bound frame sizes, `ByteBuf` memory, write queues, blocking task count, and monitor `isWritable()`. Native transport does not eliminate backpressure.

This deployment approach lets you switch CPU platforms without changing the protocol contract.

## 15. Self-Check Questions and Practice

1. Why can a Java application compile on Windows yet still see `Epoll.isAvailable()` return false in Linux production?
2. When building on Apple Silicon Mac to run in a Linux ARM64 container, which native artifact do you pick, and based on whose architecture?
3. Is having `EpollServerSocketChannel` on the classpath enough to use epoll?
4. Why must `EpollEventLoopGroup` be matched with `EpollServerSocketChannel`?
5. Does a native dependency resolved successfully by Maven prove the binary exists in the final fat JAR?
6. Why might Linux x86-64 on Alpine hit a native error even with the `linux-x86_64` classifier?
7. Distinguish `Epoll.isAvailable()` and `OpenSsl.isAvailable()`. How do these two APIs answer two different questions?
8. Why can `EmbeddedChannel` not confirm that native epoll/kqueue was packaged correctly?
9. When native is a strict requirement, why can silently falling back to NIO violate the deployment contract?
10. What must a CI matrix run to verify release artifacts for Linux AMD64 and Linux ARM64?

**Practice:** add `TransportSelection.choose()` to the TCP echo server, log the selected transport type, package per target classifier, and run a smoke test on compatible Linux and in an NIO fallback environment. Try removing the native JAR from the runtime classpath, observe `unavailabilityCause()`, and verify the app executes the fallback/fail-fast policy properly. Continue using `EmbeddedChannel` to test codecs so you see the exact scope covered by pipeline tests.

## 16. Key Takeaways

**Native artifacts depend on the runtime OS, CPU, and ABI**, even though most Netty code is Java. When using epoll/kqueue, pick classifiers per target, manage module versions uniformly, verify both classes and native binaries on the runtime classpath, preserve `META-INF/native` in the final artifact, and actually call `isAvailable()` on the target system. Java NIO is a fitting cross-platform choice when native is unavailable. Transport selection is independent of the application protocol and most of the pipeline; managing `ByteBuf`, avoiding blocking the event loop, backpressure, TLS, and real connection testing remain design/operational responsibilities.
