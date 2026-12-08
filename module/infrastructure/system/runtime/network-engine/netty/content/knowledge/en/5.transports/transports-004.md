# Verifying Native Transport Is Actually Available

> **Chapter: Transport**  
> **Context:** The `RUNTIME_NETWORK_ENGINE_NETTY` module focuses on building asynchronous network clients/servers with Netty. When choosing a transport for `EventLoopGroup` and `Channel`, you must verify epoll/kqueue usability in the actual runtime environment while retaining Java NIO capability. Knowledge of pipelines, codecs, `ByteBuf`, backpressure, TLS, and avoiding blocking the event loop applies to every transport.

## 1. "Native Transport Supported" and "Using Native Transport" Are Two Different Things

Netty has multiple transports implementing the same high-level interfaces such as `EventLoopGroup` and `Channel`. Common choices for TCP/UDP applications are:

| Transport | Typical platform | EventLoopGroup | TCP server Channel |
|---|---|---|---|
| Java NIO | Java across many OSes | `NioEventLoopGroup` | `NioServerSocketChannel` |
| Native epoll | Supported Linux | `EpollEventLoopGroup` | `EpollServerSocketChannel` |
| Native kqueue | Supported macOS and some BSDs | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` |

For TCP clients, the corresponding Channels are `NioSocketChannel`, `EpollSocketChannel`, and `KQueueSocketChannel`. For UDP they are `NioDatagramChannel`, `EpollDatagramChannel`, and `KQueueDatagramChannel` if the specific transport/version provides and supports those Channel types.

Native epoll/kqueue lets Netty use OS I/O mechanisms through a native library. However, **merely running on Linux/macOS or seeing the dependency in a build file does not prove the native transport is available**.

Four levels must be distinguished:

1. **Classes on classpath:** the app can load `io.netty.channel.epoll.Epoll` or `io.netty.channel.kqueue.KQueue` and related transport classes.
2. **Native library can load and initialize:** `Epoll.isAvailable()` or `KQueue.isAvailable()` returns `true` inside the running JVM/container.
3. **The app actually selects and initializes that transport:** bootstrap uses the matching `EventLoopGroup` and `Channel` pair; listener/client registers and binds/connects successfully.
4. **The transport meets operational requirements:** testing traffic, TLS, reconnects, ByteBuf, backpressure, and resource limits on the actual deployment environment.

A system at level (2) has not necessarily reached level (3): epoll may be available while startup code still instantiates `NioEventLoopGroup` and `NioServerSocketChannel`. Level (3) also does not say which transport is faster: that must be verified with metrics on the specific workload.

## 2. Conditions Determining Native Transport Usability

Netty uses platform-packaged native libraries. **All** of the following conditions can affect usability:

| Condition | Example | Consequence if wrong |
|---|---|---|
| OS and kernel | epoll on Linux; kqueue on supported macOS/FreeBSD | No matching native API |
| CPU architecture | `x86_64`, `aarch_64` depending on release | Cannot load library for the wrong architecture |
| Artifact and classifier | `linux-x86_64` vs. `linux-aarch_64` | Missing or loading the wrong JNI library |
| Netty version | `netty-common`, `netty-buffer`, transport, native modules | Class/native ABI or API conflicts |
| JVM distribution and runtime env | JDK, Docker image, libc, system permissions | Native load/initialization fails |
| Packaging method | Thin JAR, fat JAR, shaded JAR, container image | Native resource files may be omitted |
| Application lifecycle | Using matching group/channel and cleanup | Native present but code still uses NIO or fails startup |

**Verify where the application will actually run.** Results on a laptop do not substitute for results inside a Docker image, Kubernetes pod, ARM64 server, or another CI environment. Containers share the kernel with the host but have their own filesystem, system libraries, image architecture, and execution permissions.

Some common artifact/classifier pairs in the Netty 4.1.x ecosystem:

| Illustrative platform | Transport | Common classifier |
|---|---|---|
| Linux x86-64 | epoll | `linux-x86_64` |
| Linux ARM64 | epoll | `linux-aarch_64` |
| macOS Intel | kqueue | `osx-x86_64` |
| macOS Apple Silicon | kqueue | `osx-aarch_64` |
| Windows | Java NIO | No equivalent epoll/kqueue |

Classifier names, module splits, and supported OS scope must be checked against **the exact Netty version in use**. This illustrative table does not replace verifying real artifacts and calling `isAvailable()` at startup.

Do not lump `io_uring` into an assumption that "Netty native is always there": `io_uring` depends on the specific version line, module, and support level. This lesson focuses on the two familiar choices for Netty 4.1.x: epoll and kqueue.

## 3. Official APIs to Check epoll and kqueue

The directly meaningful check points are:

- `Epoll.isAvailable()`: Netty reports whether epoll can be used in the current JVM.
- `Epoll.unavailabilityCause()`: cause when epoll is not ready, useful for diagnostics.
- `KQueue.isAvailable()` and `KQueue.unavailabilityCause()`: equivalent for kqueue.

Do not simply write:

~~~java
boolean nativeEnabled =
    System.getProperty("os.name").toLowerCase().contains("linux");
~~~

This approach only guesses the operating system, ignoring CPU architecture, dependencies, JNI libraries, and runtime restrictions.

### 3.1. A simple probe program

Example using Netty 4.1.x APIs when the project has `Epoll` and `KQueue` classes on the classpath:

~~~java
import io.netty.channel.epoll.Epoll;
import io.netty.channel.kqueue.KQueue;

public final class NativeTransportProbe {
    public static void main(String[] args) {
        System.out.println(
            "OS=" + System.getProperty("os.name")
            + "; arch=" + System.getProperty("os.arch")
            + "; Java=" + System.getProperty("java.version")
        );

        boolean epoll = Epoll.isAvailable();
        boolean kqueue = KQueue.isAvailable();

        System.out.println("epoll available=" + epoll);
        if (!epoll) {
            System.out.println(
                "epoll reason=" + summarize(Epoll.unavailabilityCause()));
        }

        System.out.println("kqueue available=" + kqueue);
        if (!kqueue) {
            System.out.println(
                "kqueue reason=" + summarize(KQueue.unavailabilityCause()));
        }
    }

    private static String summarize(Throwable cause) {
        return cause == null
            ? "No cause reported"
            : cause.getClass().getName() + ": " + cause.getMessage();
    }
}
~~~

**Hypothetical** output on a Linux machine where native epoll loads successfully:

~~~text
OS=Linux; arch=amd64; Java=17.x
epoll available=true
kqueue available=false
kqueue reason=<unsupported or library load failure reason>
~~~

Hypothetical output when the native library is missing might look like:

~~~text
epoll available=false
epoll reason=java.lang.UnsatisfiedLinkError: ...
~~~

Do not infer the cause solely from the exception type; **inspect the message and actual cause chain**. Nor should a `false` result for epoll on Windows/macOS be treated as a deployment error: that is normal when the app has NIO fallback.

**Requirement to compile/run this code:** `Epoll` and `KQueue` classes must be on the classpath. If you only include the NIO JAR without native transport classes, direct references can cause compile errors or `NoClassDefFoundError`. In setups where native is completely optional, ensure transport classes are packaged for probing, or isolate probing/initialization into an optional integration module and choose NIO when that module is absent.

### 3.2. When `isAvailable() == false`, what next?

Do not throw an exception and halt every JVM just because one native transport is unsupported on the current platform. Define a **deployment policy**:

- **Automatic mode (`auto`):** log the reason, pick native if available and valid; otherwise pick NIO.
- **Required mode (`epoll` or `kqueue`):** if unavailable, abort startup with a contextual error. Avoid silently running NIO when SLAs or specific behaviors depend on native.
- **NIO mode (`nio`):** actively select NIO for testing/fallback or to ensure multi-OS portability.

Crucially, log **the selected transport**, not just the probe result.

## 4. Checking Dependencies and Native Classifiers

Applications can use `NioEventLoopGroup` with just standard Netty modules; epoll/kqueue require the corresponding transport modules and platform-specific native libraries.

### 4.1. Distinguishing Java classes from native library files

An artifact containing Java classes helps the project **compile** calls to `Epoll.isAvailable()`, but may not contain the JNI file for the OS to load. Conversely, a native classifier JAR must be compatible with the Java classes/Netty modules in use.

Examples of artifacts to recognize (version-dependent):

~~~text
io.netty:netty-transport-native-epoll
io.netty:netty-transport-native-kqueue
io.netty:netty-transport-classes-epoll
io.netty:netty-transport-classes-kqueue
io.netty:netty-transport
io.netty:netty-common
~~~

In some Netty 4.1 versions, Java classes are split into `netty-transport-classes-*` artifacts, while JNI libraries ship in native artifacts with classifiers. Therefore, inspect the **actual dependency tree** rather than guessing from one artifact name. Use a unified Netty BOM/version across modules to avoid conflicts.

Example Maven declaration with the native library for Linux x86-64, illustrating the structure (replace `YOUR_NETTY_VERSION` with the version in use):

~~~xml
<dependency>
  <groupId>io.netty</groupId>
  <artifactId>netty-transport-native-epoll</artifactId>
  <version>YOUR_NETTY_VERSION</version>
  <classifier>linux-x86_64</classifier>
</dependency>
~~~

Similarly, for kqueue on macOS ARM64, use artifact `netty-transport-native-kqueue` and classifier `osx-aarch_64` **if** the chosen release publishes that artifact. Class artifacts and common dependencies still need to be resolved properly by the build system.

Do not hardcode one classifier for every machine. An application running on both Linux x86-64 and ARM64 needs an appropriate packaging/deployment strategy: build images per architecture, declare supported classifiers, or use suitable profiles/runtime packaging.

### 4.2. How to verify in a project with a build system

With Maven, you can inspect dependencies after configuring the app:

~~~bash
mvn dependency:tree -Dincludes=io.netty
~~~

With Gradle, you can inspect the runtime classpath:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

These commands are guidelines for hands-on use in a project, **not proof** of having run successfully in this lesson. What needs checking is that the native/classifier artifact actually sits on the **runtime classpath**, not merely test or compile classpath.

Given a JAR file, you can list its contents to check for JNI resources:

~~~bash
jar tf path/to/netty-transport-native-epoll-PLATFORM.jar
~~~

Resource names and JAR structures vary by release. Do not rely on a single guessed path; if a missing native library is suspected, cross-reference the classifier JAR contents with the `unavailabilityCause()` log.

### 4.3. Fat JARs, shaded JARs, and container images

When packaging all dependencies into one large JAR, build plugins can mishandle or drop native resources. An application that runs fine in an IDE but fails from the deployed artifact needs checks on:

1. Are native libraries still present in the artifact after packaging?
2. Are multiple Netty versions competing on the runtime classpath?
3. Did a shade/relocation plugin rename packages or break JNI resource lookup?
4. Does the actual image have the CPU architecture/libc required by the native artifact?
5. Do startup logs reveal why native loading failed?

Verify by **starting the actual release image/artifact** intended for deployment, instead of relying solely on IDE tests.

## 5. Selecting Transport and Observable NIO Fallback

A valid selection must pair the **right EventLoopGroup with the right Channel class**. Never configure `EpollEventLoopGroup` with `NioServerSocketChannel` or vice versa arbitrarily; channel registration can be rejected due to transport incompatibility.

| Choice | Group | Server Channel | Child TCP Channel |
|---|---|---|---|
| NIO | `NioEventLoopGroup` | `NioServerSocketChannel` | `NioSocketChannel` |
| epoll | `EpollEventLoopGroup` | `EpollServerSocketChannel` | `EpollSocketChannel` |
| kqueue | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` | `KQueueSocketChannel` |

### 5.1. TCP server example selecting auto/epoll/kqueue/nio

The self-contained example below uses Java 11+ and Netty 4.1.x APIs. The project needs Java classes for all three transports and native libraries/classifiers for the platforms you want to enable. If a native class is completely absent, loading must be decoupled before using this program for cross-platform fallback.

Save as `TransportAwareEchoServer.java`:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.function.Supplier;

public final class TransportAwareEchoServer {
    private static final int PORT = 9000;
    private static final int WORKER_LOOPS = 2;
    private static final int MAX_LINE_BYTES = 8192;

    private static final class Choice {
        final String name;
        final Supplier<EventLoopGroup> newBoss;
        final Supplier<EventLoopGroup> newWorkers;
        final Class<? extends ServerChannel> serverChannel;

        Choice(
                String name,
                Supplier<EventLoopGroup> newBoss,
                Supplier<EventLoopGroup> newWorkers,
                Class<? extends ServerChannel> serverChannel) {
            this.name = name;
            this.newBoss = newBoss;
            this.newWorkers = newWorkers;
            this.serverChannel = serverChannel;
        }
    }

    private static Choice nio() {
        return new Choice(
            "nio",
            () -> new NioEventLoopGroup(1),
            () -> new NioEventLoopGroup(WORKER_LOOPS),
            NioServerSocketChannel.class
        );
    }

    private static Choice epoll() {
        return new Choice(
            "epoll",
            () -> new EpollEventLoopGroup(1),
            () -> new EpollEventLoopGroup(WORKER_LOOPS),
            EpollServerSocketChannel.class
        );
    }

    private static Choice kqueue() {
        return new Choice(
            "kqueue",
            () -> new KQueueEventLoopGroup(1),
            () -> new KQueueEventLoopGroup(WORKER_LOOPS),
            KQueueServerSocketChannel.class
        );
    }

    private static Choice choose(String mode) {
        switch (mode) {
            case "nio":
                return nio();
            case "epoll":
                if (!Epoll.isAvailable()) {
                    throw new IllegalStateException(
                        "Epoll was explicitly required",
                        Epoll.unavailabilityCause()
                    );
                }
                return epoll();
            case "kqueue":
                if (!KQueue.isAvailable()) {
                    throw new IllegalStateException(
                        "KQueue was explicitly required",
                        KQueue.unavailabilityCause()
                    );
                }
                return kqueue();
            case "auto":
                if (Epoll.isAvailable()) {
                    return epoll();
                }
                if (KQueue.isAvailable()) {
                    return kqueue();
                }
                System.err.println(
                    "Native transport unavailable; falling back to NIO."
                );
                System.err.println(
                    "epoll: " + Epoll.unavailabilityCause()
                );
                System.err.println(
                    "kqueue: " + KQueue.unavailabilityCause()
                );
                return nio();
            default:
                throw new IllegalArgumentException(
                    "app.transport must be auto, nio, epoll or kqueue: " + mode
                );
        }
    }

    public static void main(String[] args) throws InterruptedException {
        String mode = System.getProperty("app.transport", "auto")
            .trim().toLowerCase(Locale.ROOT);

        System.out.println(
            "os=" + System.getProperty("os.name")
            + ", arch=" + System.getProperty("os.arch")
            + ", epollAvailable=" + Epoll.isAvailable()
            + ", kqueueAvailable=" + KQueue.isAvailable()
        );

        Choice choice = choose(mode);
        EventLoopGroup boss = null;
        EventLoopGroup workers = null;

        try {
            boss = choice.newBoss.get();
            workers = choice.newWorkers.get();

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(choice.serverChannel)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String line) {
                                    ctx.writeAndFlush(line + "\n")
                                       .addListener(
                                           ChannelFutureListener.CLOSE_ON_FAILURE
                                       );
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable error) {
                                    ctx.close();
                                }
                            });
                    }
                });

            Channel listener = bootstrap.bind("127.0.0.1", PORT)
                .sync().channel();

            // Print once on the main thread for verification purposes.
            System.out.println(
                "selectedTransport=" + choice.name
                + ", listenerChannel=" + listener.getClass().getName()
                + ", listenerEventLoop=" + listener.eventLoop()
                    .getClass().getName()
            );

            listener.closeFuture().sync();
        } finally {
            // Clean up any created groups if a later step fails.
            if (boss != null) {
                boss.shutdownGracefully().syncUninterruptibly();
            }
            if (workers != null) {
                workers.shutdownGracefully().syncUninterruptibly();
            }
        }
    }
}
~~~

#### How to read the example

- `app.transport=auto`: prefers epoll if available, then kqueue, then NIO. This is **the example's selection policy**, not an algorithm Netty automatically applies to every app.
- `app.transport=epoll` or `kqueue`: mandatory requirement; if not ready, startup throws an error with `unavailabilityCause()`.
- `app.transport=nio`: always picks NIO classes, useful for baseline comparison or as a rescue config.
- `Choice` tightly binds **the same transport type** to boss/worker groups and server channel class, preventing accidental mixing of incompatible pairs.
- After `bind(...).sync()`, it logs `selectedTransport` and **the actual listener class**. This provides additional evidence that the app is using the right Channel.
- `sync()` on the `main` thread waits for startup/shutdown; do not put blocking calls inside `channelRead0` running on the event loop.
- The pipeline uses `LineBasedFrameDecoder`, `StringDecoder`, and `StringEncoder`, so responses are line-delimited when the client sends a newline. Transport does not replace framing, codecs, or message management.
- This is a server for demonstration; production requires managing child connections, quotas, authentication/TLS as needed, idle timeouts, metrics, overload protection, and shutdown policies.

The example does not "fall back after every bind error." If port 9000 is already taken, TLS credentials are wrong, socket config is invalid, or a startup bug occurs, silently retrying with NIO would hide the problem. You should **fail fast and preserve diagnostics** for errors other than "native transport unavailable."

#### Why include both the probe and a listener class check?

An application might print `epollAvailable=true` yet still pick an NIO config due to an environment variable or initialization branch. Logging `selectedTransport=...` along with `listenerChannel=...` helps verify the configuration **actually used**. For deeper verification, you can observe the accepted child channel class once in a test environment and check that server/client exchange data successfully.

## 6. Smoke Test to Verify the Transport Really Works

Probing is only the first step. After native is reported available, run a **smoke test on the exact deployment image and environment**:

1. Start the app with `-Dapp.transport=epoll` (Linux), or `kqueue` on supported OSes. Mandatory mode ensures the program fails clearly if native cannot be used.
2. Log OS, CPU architecture, Java/Netty versions, selected transport, listener class, and event loop class.
3. Bind the listener to a test port; open a TCP connection from a client and send at least one valid frame.
4. Read the response, send an oversized frame, close the connection abruptly, and test connect/disconnect multiple times.
5. Re-run with `-Dapp.transport=nio` on the same workload to ensure fallback still works.

A minimal Java client (using blocking sockets inside a **test program**, without affecting the non-blocking server):

~~~java
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class EchoSmokeClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);
            byte[] request = "ping\n".getBytes(StandardCharsets.UTF_8);
            socket.getOutputStream().write(request);
            socket.getOutputStream().flush();

            // Server echoes back exact "ping\n" = 5 bytes.
            byte[] reply = socket.getInputStream().readNBytes(5);
            String text = new String(reply, StandardCharsets.UTF_8);
            if (!"ping\n".equals(text)) {
                throw new AssertionError("Unexpected response: " + text);
            }
            System.out.println("Smoke test OK: " + text.trim());
        }
    }
}
~~~

`Smoke test OK: ping` proves that **the demo's connection path and pipeline** work. Only when combined with startup logs of the group/channel and mandatory native mode do you have clear proof that the application actually used the native transport in that run.

Running `-Dapp.transport=nio` verifies the same protocol along the fallback path. Do not treat a tiny echo test as proof that native is faster or production-ready.

### 6.1. Checking UDP if the application uses UDP

For UDP, match the transport group and `DatagramChannel` consistently: e.g., `EpollEventLoopGroup` with `EpollDatagramChannel` when supported; similarly for kqueue and NIO. Smoke tests must send/receive real **datagrams**, not just bind a TCP listener.

UDP does not guarantee reliability or ordering, and datagrams can be lost. Checking native availability does not replace testing MTU limits, datagram sizes, codecs, throughput, drop rates, and message-handling policies.

### 6.2. TLS and ByteBuf do not change their nature when switching transports

Netty pipelines can still use `SslHandler`, codecs, and business handlers across compatible transports. However, when TLS is enabled, you must test handshakes/certificates, timeouts, connection closes, and encryption performance on **real configurations**. Epoll/kqueue availability does not automatically make TLS secure or faster.

With `ByteBuf`, you must still follow `retain()`/`release()`, ownership, buffer limits, and backpressure rules. Native transports do not exempt you from this responsibility; direct-memory pressure and slow-reading clients can still be bottlenecks.

## 7. Verification in CI/CD, Docker, and Kubernetes

A common weak spot is checking native on the **build machine** and then shipping the artifact to a **runtime machine** with a different environment.

Example verification matrix:

| Runtime environment | Expected target | What to verify |
|---|---|---|
| Linux x86-64 container | epoll or NIO if native absent | x86-64 image, JAR with matching classifier, probe + bind |
| Linux ARM64 container | epoll or NIO | ARM64 JAR, matching ABI/libc, runtime classpath |
| macOS Intel/ARM64 | kqueue or NIO | Matching classifier, probe + bind |
| Windows | NIO for epoll/kqueue | `auto` falls back to NIO without startup errors |
| Kubernetes multi-arch nodes | Policy may differ per node | Per-pod transport logs, smoke test on exact pod/arch |

**Repeatable deployment steps:**

- Build with a unified Netty version set, check dependency resolution, and avoid two competing Netty versions.
- Package the native classifier matching the architecture; if using multi-arch images, test every variant.
- At startup, publish the chosen transport as low-cardinality metadata/metric (e.g., `transport=epoll`, `transport=nio`).
- For workloads requiring epoll, use mandatory mode and ensure clear readiness/startup failure when native is unavailable.
- For workloads accepting NIO, allow auto fallback but emit warning logs/stats so operators know performance may differ.
- After rollout, inspect pod logs, connection error rates, p95/p99 latency, CPU, memory, connection counts, and timeouts.

Do not use `os.name` or `os.arch` as the final standalone proof. These two properties describe the platform according to the JVM and do not verify successful native library loading.

## 8. Analyzing Why Native Is Unavailable

When `isAvailable()` returns false, inspect `unavailabilityCause()` first. Then collect at minimum: JVM platform, runtime classpath, Netty version, artifacts with classifiers, and the packaging/deployment path.

| Symptom | Cause to inspect | Handling approach |
|---|---|---|
| `NoClassDefFoundError` for `Epoll`/`KQueue` | Java classes module missing at compile/runtime or stripped from artifact | Check dependency tree and artifact contents; add matching classes module |
| `UnsatisfiedLinkError` on JNI library | Wrong classifier, missing native resource, incompatible ABI/libc, bad packaging | Check real OS/arch, classifier, image build, and resources |
| `isAvailable() == false` on another platform | Native transport does not support that OS | Choose NIO; treat as expected fallback if designed for it |
| `isAvailable() == true` but listener is NIO | Bootstrap logic picks NIO, config flag overridden | Log mode, selected choice, actual group, and channel class |
| Bind/registration failure | Mismatched group/channel types, port taken, bind permissions, resource limits | Check pairing, cause, and environment; do not silently mask with fallback |
| Fails only when running fat JAR | Native resources omitted or relocation broke loading | Compare IDE classpath vs. release artifact; check shade config |
| Fails only on ARM64 | Wrong-architecture classifier artifact or wrong CPU image | Select ARM64 artifact with matching version, build multi-arch images |
| Native runs but p99 is worse than NIO | Workload differs from expectation, event loop blocked, queue/TLS/GC | Benchmark identical workload; profile, measure event-loop latency |
| Native works on host, not in container | Libraries/permissions/libc/image differ from host | Probe and smoke-test inside container; read actual load cause |

### 8.1. Causes should be logged with their cause chain

A loader error may be wrapped inside another exception. In test environments, besides a summary line, preserve a bounded **exception chain/stack trace** without leaking sensitive information. Simply printing:

~~~text
native epoll: false
~~~

is not enough to decide whether to change classifiers, fix dependencies, or use NIO.

Do not "fix" this by catching `Throwable` and ignoring everything. Serious JVM errors, programming bugs, or non-transport bootstrap failures must be surfaced and handled according to their own policies.

### 8.2. Do not blindly instantiate native before knowing transport availability

A risky pattern:

~~~java
// Wrong: may fail immediately on machines without epoll support.
EventLoopGroup group = new EpollEventLoopGroup();
~~~

Safer pattern (assuming native Java classes are on the runtime classpath):

~~~java
EventLoopGroup group = Epoll.isAvailable()
    ? new EpollEventLoopGroup()
    : new NioEventLoopGroup();
~~~

This condensed snippet only illustrates **selecting the group**. The app must still select a Channel from the same transport and call `shutdownGracefully()` on shutdown. The full example in section 5 does all three.

## 9. Is Native Transport Guaranteed to Be Faster Than NIO?

No. Native transports can offer specialized socket/notification options and bring improvements on suitable workloads. However, final speed depends on:

- Traffic patterns: many idle connections, many small messages, large frames, or slow-reading clients;
- Codecs and data copying/parsing overhead;
- TLS handshakes, CPU, memory, and direct/heap buffer choices;
- Event loop utilization, task queues, and blocking handlers;
- Network stack, kernel, container quotas, downstream resources;
- Backpressure behavior and how the app handles connection churn.

A fair benchmark should hold constant the protocol, codecs, TLS mode, frame size, client count, CPU/memory limits, JVM flags, and downstream conditions. Change only the transport and collect:

| Metric Group | What to track |
|---|---|
| Correctness | Bind/connect success, echo/response, read/write errors, reconnects |
| Latency | p50/p95/p99 and timeouts at normal/high load |
| Throughput | Requests/s, messages/s, bytes/s, new connections/s |
| CPU | Process CPU, thread/event-loop CPU, system CPU |
| Memory | Heap, direct memory, pending outbound bytes, GC |
| Load throttling | `Channel.isWritable()`, queue backlog, slow-reading clients |
| Security | TLS handshake errors, certificate validation, timeouts |

If `auto` selects NIO in a new environment, that is not necessarily an incident. However, if production requires native to meet measured SLAs, fallback must be clearly visible, trigger alerts, or be locked down with mandatory `transport=epoll`/`kqueue`.

## 10. Common Misconceptions and Bad Choices

- **"Linux means epoll will definitely work."** Insufficient. You need the classifier/library, API probe, and actual group/channel verification.
- **"Adding the native dependency makes Netty automatically switch all channels to native."** Not by default. Code must select matching `EventLoopGroup` and `Channel`, or use a framework with a verified selection mechanism.
- **"`isAvailable() == true` proves the server is using epoll."** That only verifies the native loader; you must inspect the bootstrap and actual listener/child channels.
- **"Probe passed on my laptop so Docker/Kubernetes will too."** Runtime classpath, OS/CPU/libc, and filesystem may differ.
- **"Native transport fixes EventLoop stalls."** Blocking handlers still stall other channels sharing the event loop.
- **"Native transport automatically manages TLS and backpressure."** The app must still configure TLS, control `ByteBuf`, quotas, and queues.
- **"Falling back after any exception is safe."** It can hide bind errors, misconfigurations, or bugs; fall back only intentionally according to policy.
- **"Native runs faster in every benchmark."** No valid conclusion can be made without measuring the same workload and criteria.

## 11. Practice Exercises

### Exercise 1 — Classify probe results

For each situation below, choose the startup behavior and explain:

1. Windows: `Epoll.isAvailable() == false`; application runs in `auto` mode.
2. Linux x86-64: `Epoll.isAvailable() == false`; `unavailabilityCause()` reports native library load failure; application requires epoll.
3. Linux x86-64: `Epoll.isAvailable() == true` but startup logs `listenerChannel=...NioServerSocketChannel`.
4. macOS ARM64: `KQueue.isAvailable() == true`; `KQueueServerSocketChannel` binds successfully.
5. Linux ARM64: native artifact packages the x86-64 classifier; program requires epoll.

**Hint:** distinguish unsupported platform, missing dependency, native loaded successfully, native actually selected, and mandatory/fallback modes.

### Exercise 2 — Test the same app in three modes

Deploy the `TransportAwareEchoServer` example with matching dependencies/classifiers. Run with:

~~~text
-Dapp.transport=nio
-Dapp.transport=auto
-Dapp.transport=epoll     (only on Linux with epoll available)
~~~

Record for each run: `os.name`, `os.arch`, `Epoll.isAvailable`/`KQueue.isAvailable` results, selected transport, listener class, smoke test result, and failure message (if any). If testing on supported macOS, replace epoll with kqueue for mandatory mode.

### Exercise 3 — Diagnose native failure in a container

A service runs fine in an IDE but prints `epoll available=false` inside a container. Write an investigation procedure of at most eight steps, covering image architecture, native classifier, runtime classpath, `unavailabilityCause()` logs, JAR packaging, and a smoke test inside the actual container.

**Requirement:** do not suggest "force `EpollEventLoopGroup` and see if it runs" when `isAvailable()` is false.

### Exercise 4 — Operational policies

Design two policies:

- Service A prioritizes stability and cross-platform support; native is only an optional acceleration choice.
- Service B has been load-tested and proven that epoll configuration is mandatory to meet production SLAs.

Specify `auto`/`epoll` modes, logging, metrics, startup fail conditions, release tests, and the resolution when an ARM64 pod lacks a matching native library.

## 12. Checklist Before Deploying Native Transport to Production

- [ ] Native transport classes and artifact match the Netty version and have the right classifier for target OS/CPU.
- [ ] Checked dependency tree and actual deployed artifact, not just the IDE environment.
- [ ] Called `Epoll.isAvailable()` / `KQueue.isAvailable()` in the actual runtime environment.
- [ ] When unavailable, inspected `unavailabilityCause()` and applied a clear fallback/fail-fast policy.
- [ ] Boss/worker `EventLoopGroup` and `Channel` belong to the same transport type.
- [ ] Logged the **selected** transport and listener class (and child channel if needed) after successful bind.
- [ ] Smoke-tested connect, read/write, EOF/errors, timeouts, malformed frames, and NIO fallback.
- [ ] Configured TLS policies, `ByteBuf` management, backpressure, connection/queue limits, and zero blocking on the event loop.
- [ ] Compared native against NIO on the same workload before claiming performance gains.
- [ ] Put operational observability and shutdown/cleanup procedures in place for all groups/channels.

**Conclusion:** verifying that a native transport is "actually available" must combine a **runtime probe**, **correct artifact/classifier**, **compatible group/channel initialization**, and a **smoke test on the deployment environment**. `Epoll.isAvailable()` or `KQueue.isAvailable()` is an important starting point, while proof that the app is *using* native lies in bootstrap configuration and the actual Channel/EventLoop instances created. NIO fallback preserves cross-platform capability when chosen deliberately and monitored.
