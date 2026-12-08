# JSSE, OpenSSL, and Native Packaging Conditions

A Netty server can use TLS without writing a single direct call to `SSLEngine.wrap()` or `SSLEngine.unwrap()`. Typically, an application configures `SslContext`, places `SslHandler` at the head of `ChannelPipeline`, and lets Netty encrypt and decrypt traffic passing over the connection. Yet choosing a **TLS provider** strongly affects how an application is built, containerized into Docker, deployed across platforms, monitored for native memory, and diagnosed on startup failures.

In Netty 4.x, two implementation families must be distinguished: **JSSE/JDK** backed by Java's `javax.net.ssl.SSLEngine`, and **OpenSSL-based providers** integrated by Netty via JNI/tcnative (which may use OpenSSL or BoringSSL depending on the native artifact). Simply adding a JAR to the classpath does not guarantee the native provider works: operating system, CPU architecture, ABI, native libraries, Netty release, and JNI loading permissions must all align.

This lesson belongs to the **TLS and Transport Security** chapter in the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module covers asynchronous network clients and servers with Netty, exploring `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP; with special emphasis on `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel`, and avoiding EventLoop blocking. Here we focus on **JSSE, OpenSSL, and native packaging conditions**: when to choose each provider, how to build and package safely, proper `SslContext`/`SslHandler` lifecycles, verifying ALPN, SNI, hostname verification/mTLS, and validating the choice in real runtime environments.

## 1. Where Does TLS Sit in Netty?

TLS operates on the transport channel, below HTTP/WebSocket/custom protocol logic yet above raw TCP bytes. In a Netty pipeline, `SslHandler` must observe **inbound ciphertext** before application decoders and must process **outbound plaintext** before bytes reach the socket.

~~~text
                        Netty TCP Channel
                              |
Encrypted TCP inbound         v
                        +------------+
                        | SslHandler |  JSSE or OpenSSL engine
                        +------------+
                              |
                          plaintext
                              v
                      +---------------+
                      | HTTP/codec/   |
                      | frame decoder |
                      +---------------+
                              |
                              v
                      +---------------+
                      | Business logic|
                      +---------------+

Outbound flows in reverse:
Business -> app encoder -> SslHandler -> encrypted TCP.
~~~

Example placing `SslHandler` in the right order:

~~~java
SslHandler ssl = sslContext.newHandler(channel.alloc());
channel.pipeline().addFirst("ssl", ssl);

// Protocol codecs sit AFTER TLS in the inbound direction.
channel.pipeline().addLast("applicationDecoder", appDecoder);
channel.pipeline().addLast("applicationHandler", appHandler);
~~~

This snippet illustrates ordering, with `sslContext`/`channel`/`appDecoder`/`appHandler` supplied by the application. Never place an HTTP decoder before `SslHandler` on an HTTPS listener; HTTP parsers cannot understand TLS ciphertext.

**TLS provides handshakes, record framing, encryption, peer certificate verification, and `close_notify`; it is not equivalent to application authentication or authorization.** A TLS server certificate helps clients verify the right server when checking hostnames and chains, yet a valid request over TLS still requires separate access control.

### Objects and Responsibilities

| Component | Responsibility |
|---|---|
| `SslContext` | Reusable TLS configuration and resources used to build handlers/engines for multiple Channels |
| `SslContextBuilder` | Builds contexts with certificate/key/trust, provider, protocols, and ALPN |
| `SslHandler` | Coordinates `SSLEngine`/TLS records on `ChannelPipeline` |
| `SSLEngine` | TLS engine interface; implemented by JSSE or Netty/native engine |
| `SslProvider.JDK` | Selects the JDK/JSSE provider |
| `SslProvider.OPENSSL` | Selects the OpenSSL-based provider when native engine is available |
| `SslProvider.OPENSSL_REFCNT` | OpenSSL-based context requiring explicit reference-count lifecycle management |
| `OpenSsl.isAvailable()` | Checks whether Netty's native OpenSSL provider is usable |
| `OpenSsl.unavailabilityCause()` | Diagnostic reason if the native provider is unavailable |
| `SslHandshakeCompletionEvent` | Event signaling handshake success or failure |
| `ApplicationProtocolNegotiationHandler` | Routes pipeline setup after ALPN, e.g., HTTP/2 vs. HTTP/1.1 |

`SslContext` is normally initialized at startup and reused; `SslHandler` is created **per Channel**. Never create a shared `SslHandler` across all connections, because it maintains per-connection TLS session/engine state.

## 2. JSSE/JDK and OpenSSL Share a Role Yet Differ in Implementation

Netty does not force every service to use native TLS.

| Aspect | JSSE / `SslProvider.JDK` | OpenSSL / `SslProvider.OPENSSL` |
|---|---|---|
| Engine | Java `SSLEngine` from JDK/security provider | Netty engine integrating native library via JNI/tcnative |
| Netty native TLS dependency | Does not require `netty-tcnative` | Requires a compatible native runtime that loads cleanly |
| Cross-platform portability | Depends on JDK/platform, generally easier to deploy | Depends on JAR classifier, OS, CPU, ABI, native deps |
| TLS patch management | Primarily follows installed JDK/provider | Follows packaged Netty/tcnative + OpenSSL/BoringSSL build |
| Native memory | JDK may still allocate native memory; not zero | Adds native SSL state/allocator allocations needing monitoring |
| ALPN, TLS versions, cipher suites | Depends on JDK/security provider/version | Depends on native library version and Netty |
| Performance | Can be very fast depending on JDK/hardware/workload | Can benefit certain workloads; not guaranteed faster |
| Deployment complexity | Fewer packaging variables beyond JDK | More runtime and supply-chain variables |
| Refcount | Does not require releasing native OpenSSL context like REFCNT variant | `OPENSSL_REFCNT` requires explicit lifecycle release |

### JSSE Does Not Mean Pure-Java Cryptography

`JSSE` is Java's TLS API/framework; underlying security providers can leverage hardware acceleration or native intrinsics at lower layers. Thus you should never conclude "JDK is always slow" or "native is always fast" from the label alone.

### OpenSSL in Netty Does Not Shell Out to the OpenSSL CLI

Using `SslProvider.OPENSSL` means Netty drives a **native TLS engine** via JNI, not spawning `openssl s_server` as a subprocess. Application APIs remain `SslContext`/`SslHandler` integrated into Netty's `EventLoop` and pipeline.

### Where Does BoringSSL Fit?

A common native TLS distribution is `netty-tcnative-boringssl-static`: it bundles tcnative linked with **BoringSSL** inside a prebuilt native artifact for a target platform. This remains a **native/JNI** solution, not a pure-Java library; "static" describes how the crypto library is linked/packaged, not that one binary runs on every OS/CPU.

Do not treat OpenSSL and BoringSSL as identical binaries or sharing the same update lifecycle. Always validate behavior against **the exact library loaded at runtime**.

## 3. Selecting a TLS Provider with SslContextBuilder

Example creating a server context with configuration-supplied key and certificate chain:

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;
import javax.net.ssl.SSLException;

public final class ServerTls {
    private ServerTls() {}

    public static SslContext create(
            File certificateChainPem,
            File privateKeyPem,
            SslProvider provider) throws SSLException {

        return SslContextBuilder
                .forServer(certificateChainPem, privateKeyPem)
                .sslProvider(provider)
                .protocols("TLSv1.3", "TLSv1.2")
                .build();
    }
}
~~~

`certificateChainPem` must contain a valid chain per TLS requirements and `privateKeyPem` is the matching private key. File paths come from deployment configuration, never from client input. Keys may be supplied via keystores/HSMs/secret managers with appropriate APIs; the PEM example clarifies provider selection.

**Do not omit `sslProvider(...)` when infrastructure behavior must be deterministic.** Depending on Netty and config, the builder may default based on native availability. A differently packaged container could silently switch providers. When security, ALPN, or compliance policies are fixed, choose the provider explicitly and fail startup if prerequisites are missing.

### Policy-Driven Provider Selection

~~~java
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslProvider;

enum TlsMode {
    JDK_ONLY,
    NATIVE_REQUIRED,
    NATIVE_PREFERRED
}

static SslProvider selectProvider(TlsMode mode) {
    return switch (mode) {
        case JDK_ONLY -> SslProvider.JDK;

        case NATIVE_REQUIRED -> {
            if (!OpenSsl.isAvailable()) {
                IllegalStateException error =
                        new IllegalStateException(
                                "Native TLS is required but unavailable");
                Throwable cause = OpenSsl.unavailabilityCause();
                if (cause != null) {
                    error.initCause(cause);
                }
                throw error;
            }
            yield SslProvider.OPENSSL;
        }

        case NATIVE_PREFERRED ->
                OpenSsl.isAvailable()
                        ? SslProvider.OPENSSL
                        : SslProvider.JDK;
    };
}
~~~

In production, automatic fallback should exist only when policy **permits** it and both providers are thoroughly tested; never silently fall back from native to JDK if doing so alters ALPN, cipher policies, or compliance obligations.

**Native availability does not guarantee every feature works.** `OpenSsl.isAvailable()` checks general native availability. TLSv1.3, cipher suites, ALPN, OCSP, cipher ordering, hostname verification, or private key types must still be checked against the exact runtime version.

### `OPENSSL_REFCNT` Provider and Ownership

`SslProvider.OPENSSL_REFCNT` enables reference-counted native SSL contexts in supported Netty 4.x releases. When using it, define clearly who **owns the context** and who releases it once all dependent Channels have stopped.

~~~text
Application owner
       |
       v
Shared SslContext (OPENSSL_REFCNT)
       |
       +--> Channel A SslHandler/SSLEngine
       +--> Channel B SslHandler/SSLEngine
       +--> Channel C SslHandler/SSLEngine
       |
       v
Stop accepting + drain/close Channels A/B/C
       |
       v
Owner releases SslContext exactly once
~~~

Never release a shared context immediately after `newHandler(...)` while Channels may still be handshaking or using it. Do not attempt to call `release()` on classes that do not implement `ReferenceCounted`. You may use `ReferenceCountUtil.release(context)` once the lifecycle is clear; it safely no-ops for non-reference-counted objects, yet **cannot fix premature release bugs**.

## 4. Native TLS Differs from Native Transport

Within Netty's ecosystem, multiple components carry "native" in their names yet live at different layers:

| Artifact / Feature | Purpose | Must Be Used Together? |
|---|---|---|
| `netty-tcnative` / `netty-tcnative-boringssl-static` | TLS engine via JNI | Independent of epoll/kqueue |
| `netty-transport-native-epoll` | Native Linux EventLoop/Channel transport | Can use JDK TLS |
| `netty-transport-native-kqueue` | Native EventLoop/Channel transport on supported platforms | Can use JDK TLS |
| `NioSocketChannel` / `NioEventLoopGroup` | Java NIO TCP transport | Can still use native OpenSSL TLS |
| `SslHandler` | TLS state in pipeline | Works with either JSSE or native TLS provider |

A Netty server running `NioServerSocketChannel` on Linux **can still use `SslProvider.OPENSSL`** if `tcnative` is loaded. Conversely, a server using `epoll` can cleanly use `SslProvider.JDK`. **Do not add `epoll` and assume OpenSSL is ready**; verify native SSL separately.

## 5. Conditions Required for the Native Provider to Work

Declaring a Maven/Gradle dependency is **necessary but not sufficient**. Native TLS requires the entire compatibility chain:

~~~text
Maven / Gradle dependency
     |
     v
Correct netty-tcnative artifact type and version
     |
     v
Runtime classpath actually contains JNI resources
     |
     v
Matching OS + CPU architecture + ABI/libc
     |
     v
Loader has permission to extract/load native binary
     |
     v
Required native dynamic linker symbols available
     |
     v
Compatible Netty handler / tcnative ABI
     |
     v
OpenSsl.isAvailable() == true
     |
     v
Selected TLS protocols/ciphers/ALPN supported
     |
     v
SslContextBuilder.build() succeeds
     |
     v
Real TLS handshake succeeds
~~~

### 5.1. Operating System and CPU Architecture

A native binary built for `linux-x86_64` will not run natively on `linux-aarch_64`, macOS, or Windows. Check runtime `os.name`, `os.arch`, container architecture, and the exact classifiers published for your chosen `tcnative` version.

Example matrix to verify:

| Runtime | Requirements That Must Match |
|---|---|
| Linux x86-64 | Linux native binary for matching architecture, libc/runtime ABI |
| Linux ARM64 | Native binary for AArch64/ARM64; never copy x86-64 |
| macOS Intel | Corresponding macOS artifact, signing/loader constraints if any |
| macOS Apple Silicon | macOS ARM64; do not rely on x86-64 under native ARM64 runtimes |
| Windows x86-64 | Architecture-matching DLL and runtime loader |
| Linux musl/Alpine | Requires musl-compatible binary or supported base image/toolchain |

**Common failure trap:** `alpine` Docker images use `musl` libc, while standard binaries are built for `glibc`. Even when an artifact says "static" and embeds BoringSSL, it can still depend on OS ABI details and fail to load in the container. Test binary compatibility directly or use a verified base image.

### 5.2. JVM Architecture and Native Loader

A 64-bit JVM cannot arbitrarily load 32-bit native libraries. The process user also needs read/extract permissions, and the system must allow loading extracted shared libraries. Environments mounted `noexec` on temp directories can break loading when Netty extracts binaries there. Configure native library workdirs/loaders per your Netty version and security policy rather than opening dangerous permissions across the entire filesystem.

### 5.3. Netty and `netty-tcnative` Versions

Never blindly copy the `netty-handler` version onto `netty-tcnative`. The two artifacts follow distinct versioning and release cadences. Pick a **released and compatibility-tested version pair**, pin them in dependency management, and prevent multiple `tcnative` versions from appearing on the runtime classpath simultaneously.

Especially when frameworks like Spring, Quarkus, or Vert.x pull Netty transitively, inspect which versions actually resolve at runtime. A native binary may load yet fail due to API mismatches during handshakes.

### 5.4. Native Dynamic Dependencies

When using a variant dynamically linked against system OpenSSL, the host/container OpenSSL library and runtime dependencies must match what the loader expects. Other packaging variants embed BoringSSL to eliminate external `libssl` dependencies, though OS/ABI and JNI constraints still apply.

**Never fix load errors by downloading random `libssl.so` files from the Internet**, dropping them into `/usr/lib`, or disabling signature/security checks. Choose artifacts from trusted provenance with current patches and versions aligned to your OS image.

## 6. Choosing Artifacts: `tcnative` and `boringssl-static`

### 6.1. Static BoringSSL Distribution

A common option:

~~~xml
<dependencies>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-handler</artifactId>
        <version>PINNED_NETTY_VERSION</version>
    </dependency>

    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-tcnative-boringssl-static</artifactId>
        <version>PINNED_COMPATIBLE_TCNATIVE_VERSION</version>
        <!-- Let the build system select a published and tested
             runtime platform classifier when needed. -->
    </dependency>
</dependencies>
~~~

**Both versions here are intentional placeholders**, not literal paste-ready values. Real projects must pin actual versions using dependency management aligned to the Netty stack and published artifacts/classifiers for the target OS/architecture. Some distributions use a multi-platform uber-artifact while others use per-platform classifiers; inspect the actual resolved dependency contents.

Example platform-specific dependency once the classifier is verified:

~~~xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-tcnative-boringssl-static</artifactId>
    <version>PINNED_COMPATIBLE_TCNATIVE_VERSION</version>
    <classifier>linux-x86_64</classifier>
</dependency>
~~~

`linux-x86_64` illustrates a common classifier and **does not** guarantee every version publishes every classifier or supports every Linux image. For multi-arch images, build/publish architecture-specific dependencies per image or use a verified multi-platform package.

### 6.2. Dynamic OpenSSL Distribution

`netty-tcnative` artifacts without statically bundled BoringSSL may require host/container native OpenSSL libraries and dependencies depending on build and classifier. This suits organizations enforcing OS-level OpenSSL patching, at the cost of extra operational checks:

- Does the host/container OpenSSL version match the JNI wrapper?
- Are CVE patches rolled out along with the image/library?
- Does the loader resolve the intended `libssl` and `libcrypto`?
- Are there conflicts with other native libraries in the same process?
- Do build and runtime architectures align?
- Are handshakes/ALPN/certificates tested after every base image update?

Never assume "dynamic" automatically picks up the OS OpenSSL cleanly. Consult the build/packaging documentation of your exact `tcnative` version to know what is linked and loaded.

### 6.3. What Is Needed When Using JSSE Only?

When choosing `SslProvider.JDK`, you can run Netty TLS handlers on an appropriate JDK **without `netty-tcnative`**. This is often a clean baseline for services wanting fewer native packaging variables. Still maintain a patched JDK, properly configured security providers, valid trust stores/certificates, and tests covering ALPN and TLS versions.

## 7. Fat JARs, Shading, and `META-INF/native` Resources

Common packaging approaches include Spring Boot executable JARs, shaded/uber-JARs, lib directories, layered Docker images, and `native-image`. Seeing a dependency on the compile classpath does not guarantee the loader can locate native resources inside the final artifact.

~~~text
Build-time dependency tree
    |
    v
Packaging / shading / repackaging
    |
    +-- Java classes
    +-- META-INF/native/**  <-- native binaries/resources
    +-- Service metadata
    +-- Manifest / module metadata
    |
    v
Runtime classloader extracts native resource
    |
    v
System.load / JNI loader
~~~

### Common Packaging Failures

- Accidentally excluding `META-INF/native/**` to shrink JAR size.
- "Minimize JAR" stripping classes or resources loaded via reflection or native loaders.
- Shading/relocating JNI-sensitive packages without Netty-supported relocation rules.
- Colliding two `netty-tcnative` versions with identically named native binaries.
- Packaging only x86-64 binaries and deploying onto ARM64.
- Untested nested-JAR classloader/resource extraction.
- Testing only inside an IDE (full dependency classpath) rather than the final artifact.
- Multi-stage Docker builds copying the JAR while omitting native dependencies or OS libraries.
- `noexec` temp mounts blocking extraction/loading of native files.

**There is no universal "shade everything and it works" recipe** across frameworks. Build **the exact production artifact** and run `OpenSsl.isAvailable()` plus a real handshake smoke test inside the target image.

### Safe Approach for Fat JARs

1. Keep dependency trees controlled and avoid duplicate Netty versions.
2. Never strip `META-INF/native/**` automatically.
3. Inspect the final artifact after repackaging to confirm native resources remain intact.
4. If relocation is necessary, follow guidance compatible with your exact Netty/tcnative version.
5. Run the application using the exact production command/entrypoint.
6. Test across every target architecture.
7. Record provenance/SBOM for native binaries to track CVE patches.
8. Define explicit fallback policies instead of accidentally ignoring native failures just because JDK works.

### Conditions for Extracting Native Resources

Netty can extract native libraries from the classpath into a working directory before loading them. Read-only filesystems, `noexec` mounts, or restricted containers can cause `OpenSsl.isAvailable()` to return `false` even when the JAR is valid.

When resolving this, select a directory with least-privilege permissions consistent with container policy, consulting version-specific workdir configuration docs. Never grant root privileges or disable sandboxing just to bypass a packaging issue; prefer supported image and loader configurations.

## 8. Docker/Kubernetes: The Image Is Part of the TLS Provider

A critical rule: "Builds cleanly on a laptop" does not verify native TLS on Kubernetes.

~~~text
Developer laptop:
  Windows / macOS, x86_64
  JDK 17
  IDE includes all dependencies

Production:
  Linux container ARM64 or x86_64
  Minimal base image (glibc or musl)
  JDK/JRE runtime image
  Read-only root / noexec temp
  Different cert mount / permissions

=> Native availability can be different.
~~~

### Container Image Checklist

| Item | What to Verify |
|---|---|
| Base image | OS, libc, and runtime libs match native binary |
| Architecture | Image/manifest and dependency classifier match x86-64/ARM64 |
| JDK runtime | Version, protocols, and security policy tested |
| Native resources | JAR/image includes the right JNI files |
| Loader access | Read/extract permissions sufficient, no `noexec` block |
| Certificates | Secret mounts have right permissions and paths |
| Trust roots | Environment-appropriate trust store kept up to date |
| Container memory | Heap, direct/native TLS contexts, allocators, thread stacks |
| Seccomp/AppArmor | Does not block required loader operations |
| Supply chain | Pinned digests, vulnerability scanning, SBOM |
| Startup checks | Log provider, `OpenSsl` availability, ALPN/protocol support |
| End-to-end check | Real TLS handshake with hostname/cert validation |

### Never Hardcode Windows/macOS Paths Into Linux Containers

Certificate and key paths must come from deployment config or secret mounts inside the container filesystem. Never commit private keys to source/JARs or log PEM contents. With Secret Managers/HSMs, verify which `KeyManagerFactory`/engine types the Netty provider supports; not all native providers support the same key types or hardware handles.

### Memory Inside Containers

`-Xmx` bounds only Java heap, not total native process memory. Large numbers of TLS connections consume direct `ByteBuf`, native SSL state, TLS packet buffers, thread stacks, and allocator pools. With tight pod memory limits, pods can be `OOMKilled` without Java ever throwing `OutOfMemoryError: Java heap space`.

Measure **RSS/container working set**, heap, direct allocator usage, native engine memory, active Channels, and peak handshake concurrency. Cap concurrent connections/handshakes, in-flight requests, and outbound queues as needed; switching JSSE → OpenSSL does not eliminate resource costs.

## 9. ALPN, HTTP/2, and Differences Across Providers

HTTP/2 over TLS uses **ALPN** (Application-Layer Protocol Negotiation) to pick `h2` or `http/1.1` during the TLS handshake. Both JDK JSSE and native providers can support ALPN depending on JDK, provider, and native version.

Netty supports configuring `ApplicationProtocolConfig`:

~~~java
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;

static SslContext h2ServerContext(
        File cert, File key, SslProvider provider) throws Exception {

    ApplicationProtocolConfig alpn = new ApplicationProtocolConfig(
            ApplicationProtocolConfig.Protocol.ALPN,
            ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
            ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
            ApplicationProtocolNames.HTTP_2,
            ApplicationProtocolNames.HTTP_1_1);

    return SslContextBuilder.forServer(cert, key)
            .sslProvider(provider)
            .protocols("TLSv1.3", "TLSv1.2")
            .applicationProtocolConfig(alpn)
            .build();
}
~~~

This snippet configures negotiation only and **does not build a full HTTP/2 pipeline**. In Netty, use `ApplicationProtocolNegotiationHandler` after the handshake to install `Http2FrameCodec` or `HttpServerCodec` for the selected protocol:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;

final class AlpnRouter extends ApplicationProtocolNegotiationHandler {

    AlpnRouter() {
        super(ApplicationProtocolNames.HTTP_1_1);
    }

    @Override
    protected void configurePipeline(
            ChannelHandlerContext ctx, String protocol) {

        if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
            ctx.pipeline().addLast(
                    "h2Codec",
                    Http2FrameCodecBuilder.forServer().build());

            // Production: add multiplexing + stream handlers
            // in proper order before accepting requests.
            return;
        }

        if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
            ctx.pipeline().addLast(
                    "http1Codec", new HttpServerCodec());

            // Production: add bounded HTTP aggregator/router.
            return;
        }

        throw new IllegalStateException(
                "Unsupported negotiated ALPN: " + protocol);
    }
}
~~~

This is a **codec-selection sketch**, not a full HTTP/2/HTTP/1.1 server: stream multiplexing, handlers, and protocol policies are still required. `ApplicationProtocolNegotiationHandler` must follow `SslHandler` on the inbound path, and HTTP responses must never be sent before protocol negotiation finishes.

### Do Not Check `isAvailable` Alone

- JDK 17 includes standard JSSE/ALPN, yet actual providers and configs determine capabilities.
- Older native libraries may lack TLS versions, protocols, or ciphers required by the service.
- Providers differ in cipher suite lists, defaults, and behavioral quirks.
- HTTP/2 imposes specific TLS/cipher/h2 negotiation rules; never let a fallback create a mismatched connection assuming "TLS works so send HTTP/2 anyway."
- **ALPN negotiation success** neither substitutes for authorization nor guarantees the HTTP/2 codec was wired properly.

For example, if a server requires HTTP/2-only yet `AlpnRouter` defaults to `http/1.1` fallback, policy permits an unintended protocol. Use explicit configuration and reject mismatched negotiated protocols.

## 10. SNI: Selecting Certificates by Hostname, Not Socket IP

When an HTTPS listener serves multiple domains, the server can inspect **SNI (Server Name Indication)** in `ClientHello` to select the right `SslContext`/certificate. Netty provides `SniHandler` with domain mapping.

~~~text
Client connects TCP to 203.0.113.10:443
             |
             v
TLS ClientHello includes SNI: api.example.test
             |
             v
SniHandler
    |
    +-- api.example.test -> SslContext A (certificate A)
    |
    +-- dashboard.example.test -> SslContext B (certificate B)
    |
    +-- fallback -> configured default SslContext
             |
             v
TLS handshake / ALPN / application pipeline
~~~

SNI **is not authentication**, and clients can supply arbitrary SNI values. It lets the server select certificates and TLS settings per domain, while HTTP request authorization must still validate authenticated identity and `Host` policy.

Example configuration:

~~~java
import io.netty.handler.ssl.SniHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.util.DomainNameMapping;
import io.netty.util.DomainNameMappingBuilder;

static SniHandler newSniHandler(
        SslContext defaultContext, SslContext apiContext) {

    DomainNameMapping<SslContext> contexts =
            new DomainNameMappingBuilder<>(defaultContext)
                    .add("api.example.test", apiContext)
                    .build();

    return new SniHandler(contexts);
}
~~~

When using SNI, place `SniHandler` at the head of the pipeline **in place of an initial fixed `SslHandler`**, as it selects the context and replaces itself with the corresponding `SslHandler` after reading `ClientHello`. Never stack both a fixed `SslHandler` and `SniHandler` redundantly for the same TLS layer.

**Critical lifecycle rule:** the mapping holds contexts shared across many Channels. With `OPENSSL_REFCNT`, never release a context in the mapping while active connections or handshakes still use it. During certificate rotation, build a new context, swap the mapping safely, drain old references, and release by ownership rather than mutating keys underneath live engines.

## 11. TLS Client: Trust Chain and Hostname Verification

For HTTPS/TLS clients, **encrypting** data without verifying certificate and hostname leaves connections open to man-in-the-middle attacks. Both checks are required:

1. Verify the certificate chain back to appropriate trust anchors.
2. Verify the certificate matches the **target DNS hostname** the application intends to contact.

When building a Netty client handler:

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;

import javax.net.ssl.SSLParameters;

static SslHandler createVerifiedClientHandler(
        SslContext clientContext,
        io.netty.buffer.ByteBufAllocator allocator,
        String expectedDnsHost,
        int port) {

    // peerHost supports SNI/host-bound TLS behavior.
    SslHandler handler = clientContext.newHandler(
            allocator, expectedDnsHost, port);

    SSLParameters params = handler.engine().getSSLParameters();
    params.setEndpointIdentificationAlgorithm("HTTPS");
    handler.engine().setSSLParameters(params);

    return handler;
}
~~~

`expectedDnsHost` must be the trusted or policy-selected target host, never an arbitrary hostname extracted from a response. When connecting to an IP while expecting a DNS certificate, pass the expected DNS host and supply the connect address separately. SNI and endpoint identification support on native engines can vary by Netty/provider version, so **test mismatched hostnames on the exact target provider**.

Example client context:

~~~java
SslContext clientContext = SslContextBuilder
        .forClient()
        .sslProvider(SslProvider.JDK) // Or verified native provider.
        .protocols("TLSv1.3", "TLSv1.2")
        .build();
~~~

`forClient()` does not prove "hostname verification is enabled" across all APIs and providers. Configure endpoint identification, preserve host context, and test certificate mismatches. Never disable hostname verification to work around an expired or wrong-SAN certificate; fix the certificate or trust policy.

### Never Use `InsecureTrustManagerFactory` in Production

~~~java
// INTENTIONALLY OMITTED IN PRODUCTION:
// .trustManager(InsecureTrustManagerFactory.INSTANCE)
~~~

Trusting every certificate reduces TLS to unauthenticated encryption, allowing network attackers to impersonate endpoints with arbitrary certificates. For internal systems, use an internal CA or managed pinning/trust policy rather than trust-all.

## 12. mTLS: Authenticating Client Certificates Over TLS

With **mutual TLS**, in addition to presenting its own certificate, the server requires clients to present a valid certificate. Netty's `SslContextBuilder` supports `ClientAuth.REQUIRE` on servers:

~~~java
import io.netty.handler.ssl.ClientAuth;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;

static SslContext mtlsServer(
        File serverChain,
        File serverPrivateKey,
        File trustedClientCa,
        SslProvider provider) throws Exception {

    return SslContextBuilder
            .forServer(serverChain, serverPrivateKey)
            .sslProvider(provider)
            .trustManager(trustedClientCa)
            .clientAuth(ClientAuth.REQUIRE)
            .protocols("TLSv1.3", "TLSv1.2")
            .build();
}
~~~

The client requires its own certificate and key for server verification:

~~~java
static SslContext mtlsClient(
        File clientChain,
        File clientPrivateKey,
        File trustedServerCa,
        SslProvider provider) throws Exception {

    return SslContextBuilder
            .forClient()
            .sslProvider(provider)
            .trustManager(trustedServerCa)
            .keyManager(clientChain, clientPrivateKey)
            .protocols("TLSv1.3", "TLSv1.2")
            .build();
}
~~~

You must **verify the client certificate's subject/SAN/issuer and map it to specific principals and permissions**. `ClientAuth.REQUIRE` does not mean every certificate signed by an internal CA can call every API. Policies are needed for revocation, expiration, rotation, authorization, and auditing.

In large systems, mTLS handshakes add CPU and certificate validation cost. Bound handshake concurrency, timeouts, and logging to mitigate connection floods; never block the EventLoop with synchronous DB queries during identity checks.

## 13. Netty 4.x Example: TLS Echo Server with Explicit Provider

This example uses Java 17 and Netty 4.x, intentionally binding **loopback** to illustrate provider selection without exposing a public service. Startup acquires `SslContext` via `ServerTls.create(...)` from section 3; each Channel gets its own `SslHandler`. The echo handles a **TCP byte stream** without assuming message boundaries.

### 13.1. Observing Handshakes via User Events

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

final class HandshakeObserver extends ChannelInboundHandlerAdapter {

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event instanceof SslHandshakeCompletionEvent tls) {
            if (!tls.isSuccess()) {
                // Production: record handshake failure metrics by reason code;
                // log with sampling, never log secrets or private keys.
                ctx.close();
            } else {
                // TLS handshake finished. Application auth/authorization
                // remains an independent step, not automatically granted.
            }
        }

        ctx.fireUserEventTriggered(event);
    }
}
~~~

`SslHandshakeCompletionEvent` signals TLS handshake completion, not a valid HTTP request or authenticated application user. Even with mTLS, a certificate validated by a trust manager must still be mapped to a principal with appropriate permissions.

**Never call `sslHandler.handshakeFuture().sync()` inside an EventLoop callback.** That can block the very thread driving handshake I/O. Use asynchronous listeners or events; only startup/control threads should await `sync()` when needed.

### 13.2. Byte Echo with Proper Reference Counting

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class TlsByteStreamEcho
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf inbound) {

        // inbound is auto-released after callback.
        // Retained view outlives callback for outbound write.
        ctx.writeAndFlush(inbound.retainedDuplicate())
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

TLS record boundaries do not become application message boundaries. This handler echoes raw bytes received over TLS; to send length-prefixed application messages, place frame decoders/encoders **after `SslHandler`**.

`SimpleChannelInboundHandler` auto-releases inbound `ByteBuf`. `retainedDuplicate()` increments the reference count so the outbound write remains valid; do not release the retained view right after `writeAndFlush`, because ownership transferred to the Netty outbound pipeline.

### 13.3. Bootstrap, Handshake Timeout, and Context Shutdown

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.ssl.SslHandler;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.io.File;

public final class TlsEchoServer {
    private TlsEchoServer() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Need certificate-chain.pem and private-key.pem");
        }

        // JDK baseline: does not require netty-tcnative.
        // For native-required, call selectProvider(...) and fail-fast.
        SslProvider provider = SslProvider.JDK;

        SslContext tlsContext = ServerTls.create(
                new File(args[0]), new File(args[1]), provider);

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        ChannelGroup clients =
                new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
        Channel listener = null;

        try {
            listener = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            clients.add(ch);

                            SslHandler ssl =
                                    tlsContext.newHandler(ch.alloc());
                            ssl.setHandshakeTimeoutMillis(10_000);

                            ChannelPipeline p = ch.pipeline();
                            p.addLast("ssl", ssl);
                            p.addLast("tlsEvent",
                                    new HandshakeObserver());
                            p.addLast("echo",
                                    new TlsByteStreamEcho());
                        }
                    })
                    .bind("127.0.0.1", 8443)
                    .sync()  // Wait only on startup/main thread.
                    .channel();

            System.out.println("TLS echo: 127.0.0.1:8443");
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().sync();
            }

            // Child Channels must finish before releasing
            // ref-counted native contexts.
            clients.close().awaitUninterruptibly();
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();

            // JDK/plain objects: no-op; OPENSSL_REFCNT:
            // context owner releases exactly once.
            ReferenceCountUtil.release(tlsContext);
        }
    }
}
~~~

This is a **learning pattern**, not a complete production server. It omits application auth, connection/handshake quotas, bounded application queues, and graceful business draining. `ChannelGroup.close().awaitUninterruptibly()` runs on the startup/control thread, never inside an EventLoop callback.

`SslContext` is built **once at startup** and reused by many Channels. `SslHandler`/engines are created **per child Channel** because they store TLS session state and negotiated keys. Never build a fresh context per accept; doing so wastes CPU/native memory and complicates cleanup.

With `OPENSSL_REFCNT`, verify lifecycle semantics against your exact Netty version; `ReferenceCountUtil.release(context)` does not protect you if a Channel still holds a reference. With SNI mappings and certificate hot-reload, multiple context generations may coexist; release each generation only once zero Channels remain on it.

## 14. Handshake Timeouts, `close_notify`, and Connection Teardown

TLS handshakes can stall due to slow networks, overloaded hosts, or malicious clients. An incomplete TLS connection still consumes a TCP socket, Channel, state, and CPU.

~~~text
TCP accept
    |
    v
Admission (global/per-source quota)
    |
    v
SslHandler handshake
    |
    +---- fail / timeout ----> close Channel, return quota lease
    |
    +---- success ----------> protocol/ALPN, user authentication
    |
    v
Application data
    |
    v
TLS close_notify / transport close
    |
    v
ChannelInactive -> cleanup
~~~

Enforce **concurrent handshake limits**, timeouts, and rate limits before performing heavy work like mTLS authorization or backend queries. `ssl.setHandshakeTimeoutMillis(10_000)` here is illustrative and should be tuned to RTT and SLAs. Never treat timeouts as a substitute for resource budgets.

### TLS `close_notify` Is Not Just TCP Close

TLS defines `close_notify` to signal the end of encrypted data. `SslHandler` manages TLS record/engine shutdown depending on Netty and provider behavior; calling `ctx.close()` at the application layer should not be assumed to always complete an ideal `close_notify` exchange.

For normal shutdown, define behavior for draining, pending writes, `close_notify` flush deadlines, and peer read timeouts. For fatal security/protocol errors, connections can close faster. Never write raw TLS alert bytes from business handlers, and never wait synchronously on a TLS close future inside the EventLoop.

### Error Events Are Not Always Attacks

Handshake failures can result from expired certificates, wrong SANs, missing mTLS client certs, cipher/protocol mismatches, incompatible ALPN, plaintext sent to a TLS port, or abrupt disconnects. Classify errors with metrics and sampled logs; do not treat every failure as malicious and accidentally block legitimate clients.

## 15. Performance and Memory: Is Native Faster Than JSSE?

**There is no universal answer.** Native OpenSSL/BoringSSL can offer advantages on some workloads; modern JDKs/JIT/hardware crypto can also perform very well. Key factors include:

| Variable | Impact |
|---|---|
| TLS 1.2/1.3 and ciphers | Different handshake and record code paths |
| CPU AES-NI/ARM crypto support | AES-GCM vs. ChaCha20 have different trade-offs |
| RSA/ECDSA and certificate chain | Handshake signing/verification cost |
| Concurrent handshakes | CPU bursts, native state, latency |
| Connection lifetime | Whether handshake cost amortizes |
| TLS record/message size | Many small records increase overhead |
| JDK/provider/native versions | Intrinsics, bugs, feature support |
| Heap vs. direct `ByteBuf` | Memory copy and allocator pressure |
| EventLoop count | Scheduling and contention |
| Network RTT/bandwidth | Bottleneck may not be TLS at all |
| ALPN/http2 multiplexing | Multiple streams per connection |
| mTLS/rotation | Trust validation and certificate lifecycle |

Benchmark using **identical protocols, ciphers, payload mixes, and environments**. Never compare "JSSE on a debug laptop" against "OpenSSL in a production build."

### Memory Is Not Just Heap

~~~text
TLS server process memory
  |
  +--> Java heap: Channel objects, app sessions, handlers
  +--> Direct ByteBuf memory / Netty pools
  +--> Native SSL engine state and working buffers
  +--> TLS packet/application buffers
  +--> TLS session caches / security provider state
  +--> Thread stacks and event-loop allocations
  +--> Application queues and backend buffers
~~~

`-Xmx` does not cap native/direct memory. In containers, processes can be `OOMKilled` when RSS exceeds the memory limit even while Java heap remains mostly free. Monitor active TLS Channels, heap/direct/native allocations, allocator pools, RSS, EventLoop lag, and outbound pending bytes.

### Backpressure Is Still Required After Enabling TLS

`Channel.isWritable()` and `WriteBufferWaterMark` signal Netty outbound buffer pressure, yet do not automatically stop the application from allocating millions of `ByteBuf`s before checking. Use bounded producer queues and cap in-flight requests/work. TLS records add overhead; plaintext bytes, ciphertext bytes, and socket buffer bytes are distinct measurements.

**Never block the EventLoop** with `handshakeFuture().sync()`, blocking JDBC, or file I/O when initializing per-Channel SSL contexts. For JSSE delegated tasks, configure executors/Netty APIs appropriately for your version with bounded queues while preserving handshake ordering.

## 16. Runtime Diagnostic Tools for Native TLS

To verify the runtime rather than just the Maven classpath, use `OpenSsl.isAvailable()` and `OpenSsl.unavailabilityCause()`.

~~~java
import io.netty.handler.ssl.OpenSsl;

public final class NativeTlsProbe {

    public static void main(String[] args) {
        boolean available = OpenSsl.isAvailable();

        System.out.println(
                "Netty native TLS available: " + available);

        if (available) {
            System.out.println(
                    "Native TLS version: " + OpenSsl.versionString());
        } else {
            Throwable cause = OpenSsl.unavailabilityCause();
            System.out.println(
                    "Unavailable cause: " +
                    (cause == null
                        ? "not reported"
                        : cause.getClass().getName()
                          + ": " + cause.getMessage()));
        }
    }
}
~~~

Run this probe **inside the final image/JAR and production entrypoint**. Do not test only in the IDE, where classpath, OS, and native loader environments can differ completely. `OpenSsl.isAvailable()` verifies the overall provider, **not** that TLS 1.3, ALPN, specific cipher suites, or specific certificates/keys work.

| Symptom | Possible Cause | Remediation |
|---|---|---|
| `OpenSsl.isAvailable() == false` | Missing/incompatible JNI artifact or loader error | Inspect unavailability cause, classifier, and image |
| `UnsatisfiedLinkError` | Native binary or dependency failed to load | Check architecture, ABI, loader paths |
| `GLIBC_... not found` | Image libc incompatible with binary | Use matching image or native build |
| Wrong ELF class/machine | JDK/native mismatch in 32/64-bit or CPU | Align architecture, image, and classifier |
| `Permission denied` on load | File extraction/workdir/`noexec` restriction | Configure workdir and minimal permissions |
| Multiple Netty/tcnative versions on classpath | Linkage/ABI conflict | Pin/exclude dependencies cleanly |
| `SslContextBuilder.build()` fails | Key/cert/cipher/protocol/provider mismatch | Check config and provider capabilities |
| Native available in IDE, false in Docker | Different artifacts/images/runtimes | Test final artifact inside container |
| TLS handshake reports `handshake_failure` | Cert/mTLS/cipher/protocol/ALPN mismatch | Test real peer/provider with sampled diagnostics |
| RSS spikes after enabling native | SSL state/queues/allocator/reference leak | Measure active Channels, direct/native/RSS, and cleanup |
| `h2` fails to negotiate | ALPN or peer protocol misconfiguration | Inspect ALPN result and routing |

### Never Fix Native Load Failures by Weakening TLS

Never disable hostname verification, use trust-all, downgrade to SSLv3/TLSv1, switch a TLS listener to plaintext, or pull `libssl.so` from untrusted sources. Fix the binary/ABI/loader issue or apply an approved, tested fallback policy.

If only the JDK provider is permitted, you **do not need** `tcnative` for TLS. If native is required, fail fast at startup reporting the exact dependency/runtime issue instead of silently falling back.

## 17. Testing Provider Selection with JUnit 5

Separate policy selection from the business server for straightforward verification:

~~~java
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslProvider;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class TlsProviderSelectionTest {

    @Test
    void jdkOnlyDoesNotRequireNative() {
        assertEquals(
                SslProvider.JDK,
                selectProvider(TlsMode.JDK_ONLY));
    }

    @Test
    void nativeRequiredMustBeAvailableOrFail() {
        if (OpenSsl.isAvailable()) {
            assertEquals(
                    SslProvider.OPENSSL,
                    selectProvider(TlsMode.NATIVE_REQUIRED));
        } else {
            assertThrows(
                    IllegalStateException.class,
                    () -> selectProvider(TlsMode.NATIVE_REQUIRED));
        }
    }

    @Test
    void nativePreferredFallsBackPerPolicy() {
        assertEquals(
                OpenSsl.isAvailable()
                    ? SslProvider.OPENSSL
                    : SslProvider.JDK,
                selectProvider(TlsMode.NATIVE_PREFERRED));
    }
}
~~~

`TlsMode` and `selectProvider(...)` were declared in section 3; when integrating into a project, place them in a class/helper with suitable visibility. This test validates policy logic, **not** that the native engine can handshake with real certificates.

### 17.1. Building a JDK SslContext in Tests

~~~java
import io.netty.buffer.UnpooledByteBufAllocator;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.ssl.util.SelfSignedCertificate;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JdkTlsContextTest {

    @Test
    void jdkProviderBuildsServerEngine() throws Exception {
        SelfSignedCertificate cert =
                new SelfSignedCertificate("localhost");

        SslContext context = null;
        try {
            context = SslContextBuilder
                    .forServer(
                            cert.certificate(), cert.privateKey())
                    .sslProvider(SslProvider.JDK)
                    .protocols("TLSv1.3", "TLSv1.2")
                    .build();

            SslHandler ssl = context.newHandler(
                    UnpooledByteBufAllocator.DEFAULT);

            assertFalse(ssl.engine().getUseClientMode());
            ssl.engine().closeOutbound();
        } finally {
            ReferenceCountUtil.release(context);
            cert.delete();
        }
    }
}
~~~

`SelfSignedCertificate` is suitable only for tests/demos; tests using it may depend on JDK certificate-generation capabilities or available test providers. Production requires proper CA/certificate chains and secrets management. This tests context/engine construction and **does not** execute a TLS handshake.

### 17.2. Testing Handshake State with EmbeddedChannel Without Pretending to Test Cryptography

You can unit-test post-handshake application logic with a gate:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import io.netty.util.ReferenceCountUtil;

final class TlsReadyGate extends ChannelInboundHandlerAdapter {
    private boolean ready;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) {
        if (event instanceof SslHandshakeCompletionEvent e) {
            ready = e.isSuccess();
            if (!ready) {
                ctx.close();
            }
        }
        ctx.fireUserEventTriggered(event);
    }

    @Override
    public void channelRead(
            ChannelHandlerContext ctx, Object msg) {
        if (!ready) {
            ReferenceCountUtil.release(msg);
            ctx.close();
            return;
        }
        ctx.fireChannelRead(msg);
    }
}
~~~

JUnit 5/`EmbeddedChannel`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import org.junit.jupiter.api.Test;

import javax.net.ssl.SSLHandshakeException;
import static org.junit.jupiter.api.Assertions.*;

class TlsReadyGateTest {

    @Test
    void dataBeforeHandshakeIsReleased() {
        EmbeddedChannel ch =
                new EmbeddedChannel(new TlsReadyGate());
        ByteBuf input =
                Unpooled.wrappedBuffer(new byte[] {1, 2});

        try {
            ch.writeInbound(input);
            assertFalse(ch.isActive());
            assertEquals(0, input.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void dataAfterHandshakeIsForwarded() {
        EmbeddedChannel ch =
                new EmbeddedChannel(new TlsReadyGate());

        try {
            ch.pipeline().fireUserEventTriggered(
                    SslHandshakeCompletionEvent.SUCCESS);

            ByteBuf input =
                    Unpooled.wrappedBuffer(new byte[] {3, 4});
            assertTrue(ch.writeInbound(input));

            ByteBuf forwarded = ch.readInbound();
            assertSame(input, forwarded);
            forwarded.release();
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void handshakeFailureClosesChannel() {
        EmbeddedChannel ch =
                new EmbeddedChannel(new TlsReadyGate());

        try {
            ch.pipeline().fireUserEventTriggered(
                    new SslHandshakeCompletionEvent(
                            new SSLHandshakeException(
                                    "test-only handshake rejection")));
            assertFalse(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

These tests fire synthetic `SslHandshakeCompletionEvent` instances and therefore **do not** verify wire TLS, native loaders, ciphers, or certificate validation. They verify application event handling and ownership. In a real pipeline, `SslHandler` normally forwards plaintext to business handlers only after the handshake; this gate adds defense-in-depth and lifecycle testability.

## 18. Real TLS Integration Tests: JDK and OpenSSL Interop

A loopback test should:

1. Generate a server certificate with SAN matching the test hostname (`localhost`).
2. Configure the server `SslContext` with the provider under test.
3. Configure the client with matching trust roots—**never trust-all**.
4. Pass the expected DNS host to client `newHandler(alloc, host, port)` and enable `HTTPS` endpoint identification per actual API/provider support.
5. Wait asynchronously for `SslHandshakeCompletionEvent` or handshake future.
6. After success, send application bytes and verify echo/HTTP responses.
7. Test wrong hostname, unknown CA, expired certificate, and missing mTLS client cert—confirming safe failure.
8. Test ALPN choosing `h2`/`http/1.1` and post-handshake pipeline routing.
9. Test SNI selecting the right certificate on a multi-domain listener.
10. Test handshake timeouts, abrupt disconnects, and native context cleanup.
11. Test bidirectional TLS 1.2/1.3 and policy-allowed ciphers.
12. Run inside the **final JAR/container** on the actual target OS/CPU architecture.

| Server | Client | Purpose |
|---|---|---|
| JDK | JDK | Baseline for trust, hostname, ciphers |
| Native | JDK | OpenSSL/BoringSSL ↔ JSSE interoperability |
| JDK | Native | Native client ALPN/SNI/hostname behavior |
| Native | Native | Native engine in both directions |
| JDK/native + mTLS | JDK/native client cert | Certificate validation + authorization |
| JDK/native + `h2` | `h2`-capable client | ALPN result and HTTP/2 frames |
| Any | Wrong hostname/cert | Handshake fails per policy |
| Any | Slow-handshaking client | Timeout and resource release |

Never use `OpenSsl.isAvailable()` as a substitute for these tests. It is only the first check; many failures occur during context construction, cipher selection, chain verification, or real TLS handshakes.

## 19. FIPS, Secret Management, and `native-image`

### FIPS Is Not Automatic Just Because You Use OpenSSL

If FIPS compliance or certified crypto modules are required, you need evidence of a **certified module/build**, exact version, approved mode, cryptographic boundaries, and algorithm policies. Neither `SslProvider.OPENSSL` nor a BoringSSL artifact automatically guarantees FIPS compliance.

Never use a provider name as compliance proof. For strict security invariants, use an architecturally approved crypto module/configuration, fail startup if the environment does not match, and record audit evidence.

### Private Keys, Trust, and Rotation

- Never commit private keys to repositories or JARs.
- Never log PEMs, keystore passwords, or tokens.
- Use secret mounts, HSMs, or keystores with least-privilege permissions.
- Avoid loading private keys per connection.
- On certificate/CA rotation, build a new context and swap mappings in a controlled manner.
- Retain old contexts for active Channels and release native references only after draining.
- Check cross-tenant boundaries for SNI and authorization.
- Verify SANs and trust paths via integration tests before rollout.

### `native-image` Differs from `netty-tcnative`

`netty-tcnative` supplies a JNI TLS provider for JVM applications. `native-image` (AOT binaries) compiles an application into an OS executable with distinct reflection, resource, and JNI requirements. The two concepts are **not synonymous**; using native OpenSSL inside `native-image` requires verifying framework and Netty-version support, toolchains, and runtime behavior separately.

## 20. Case Study: Changing the Docker Base Image Made Native TLS Disappear

A Netty service used the OpenSSL-based provider on Linux. Operations switched the container base image from Debian/Ubuntu to Alpine to reduce image size. CI built the JAR cleanly, yet new pods reported:

~~~text
Netty native TLS available: false
UnsatisfiedLinkError: native library could not be loaded
~~~

Likely causes:

1. The JAR and Java classes are all still intact.
2. The new base image uses **musl**, whereas the native library requires **glibc**.
3. The JNI loader cannot load the binary or its runtime dependencies.
4. With a `native-required` policy, startup fails; with an uncontrolled fallback, the provider may silently flip to JDK.
5. Changing providers can shift ALPN, cipher, CPU, and RSS behavior.

Remediation:

- Identify the architecture, ABI, and libc of the new image.
- Select a compatible binary/classifier or revert to a verified base image.
- Test `OpenSsl.isAvailable()` and real handshakes/ALPN inside the final image.
- Pin dependency versions and track SBOM/certificate resources.
- Never randomly copy `libssl.so`/`libc.so` into containers.
- Use canary deployments and readiness checks verifying real TLS functionality, not merely an open TCP port.
- If JDK fallback is permitted, record the active provider and benchmark functional/performance equivalence.

**Lesson:** changing a Docker base image changes the runtime operating conditions of your TLS provider, not merely image disk size.

## 21. Common Anti-Patterns

| Mistake | Consequence | Fix |
|---|---|---|
| Having `tcnative` JAR means native always works | JNI loader/ABI may fail | Check `OpenSsl.isAvailable()` in the final runtime |
| Using Linux x86-64 native lib on ARM64 | Architecture mismatch | Match platform artifact and image |
| Using a glibc binary on musl unchecked | Native load failure | Use matching image or build |
| Shading JAR and stripping `META-INF/native` | Resource loading failure | Keep native resources and test final artifact |
| Two Netty/tcnative versions on classpath | ABI/linkage conflict | Align dependency management |
| Optional native with ambiguous fallback | Inconsistent behavior across environments | Choose `JDK_ONLY`/`NATIVE_REQUIRED`/`NATIVE_PREFERRED` explicitly |
| Using `OPENSSL_REFCNT` without releasing | Native context memory leak | Owner releases after closing dependent Channels |
| Releasing context right inside `initChannel` | Use-after-release during handshake | Maintain clear shared context lifecycle |
| Building `SslContext` per connection | Wastes CPU/memory, hard to clean up | Build once at startup or per generation |
| Sharing `SslHandler` across Channels | Corrupts/mixes TLS session state | New handler per Channel |
| Placing HTTP codec before TLS | Decodes ciphertext as HTTP | `SslHandler` at head of inbound pipeline |
| Using trust-all to fix certificate errors | MITM vulnerability | Proper trust chain + hostname verification |
| Treating SNI as user authentication | SNI is client-supplied | Proper app authentication and authorization |
| Granting all permissions for any valid mTLS cert | Role/tenant boundaries bypassed | Map principals and enforce ACLs |
| Monitoring only heap when using native SSL | Misses direct/native/RSS growth | Monitor full process memory |
| Blocking EventLoop with `handshakeFuture.sync()` | Stalls or deadlocks | Async listeners/events |
| Assuming `epoll` brings native SSL automatically | Wrong dependency layer | Manage `tcnative` independently |
| Treating `OPENSSL` as automatic FIPS compliance | Lacks compliance evidence | Certified module and approved mode |
| Treating TLS handshake as business ACK | Broken semantics | Application responses and idempotency |
| Downgrading TLS to legacy protocols on handshake fail | Loses security | Fix client/provider/valid certificates |

## 22. Deployment Checklist

- Is `SslProvider` chosen explicitly with an approved fallback policy?
- Was `OpenSsl.isAvailable()` verified inside the exact final image?
- Are certificates/keys/trust matched to the provider and supporting policy TLSv1.2/TLSv1.3?
- Are ALPN `h2`, hostname verification, and SNI tested if used?
- Are mTLS client certificate tests present if required?
- Does the native classifier match OS/arch/ABI/libc?
- Does `META-INF/native` remain intact in the final shaded/fat JAR?
- Are Netty/`tcnative` versions pinned and compatibility-tested?
- Do container filesystem and loader permissions comply with security policy?
- Have cross-provider handshakes been tested in the real image?
- Is `SslContext` initialized at startup with a dedicated `SslHandler` per Channel?
- Does `SslHandler` precede application codecs?
- If using `OPENSSL_REFCNT`, who releases the shared context and when?
- Are handshake timeouts, concurrent handshake limits, and connection admission in place?
- Does the EventLoop avoid blocking certificate/DB/file I/O?
- Are outbound producers/queues bounded with backpressure?
- Are RSS, heap/direct/native memory, EventLoop lag, and handshake failures monitored?
- Are certificate rotation/CA updates and rollbacks defined?
- Is SBOM/CVE scanning active for OpenSSL/BoringSSL/native distributions?
- Are `close_notify`/shutdown, mid-handshake disconnects, and reference cleanup tested?
- If FIPS is required, is concrete compliance evidence documented?
- Are canary rollouts and alerts configured if provider/ALPN diverges from expectations?
- Are trust-all and disabled hostname validation excluded from production?

### Self-Check Questions

1. **What is JSSE in Netty?** TLS backed by Java's `SSLEngine`/security providers.
2. **How is the OpenSSL provider integrated in Netty?** Via JNI/tcnative.
3. **Does choosing the JDK provider require `netty-tcnative`?** No.
4. **What does `OpenSsl.isAvailable()` tell you?** Whether the native TLS provider is available at runtime.
5. **Does native availability prove TLS 1.3/ALPN/cert support works?** No.
6. **Does `boringssl-static` run on every OS/arch?** No, matching binary/ABI compatibility is still required.
7. **Why can Alpine break older Linux artifacts?** Differences between musl and glibc.
8. **Why can fat JARs break JNI?** Native resources may be filtered, relocated, or packed improperly.
9. **Does native `epoll` automatically enable native TLS?** No.
10. **Can one `SslHandler` be shared across multiple Channels?** No; the TLS engine holds per-session state.
11. **Should `SslContext` be built on every accept?** Normally no.
12. **What requires attention with `OPENSSL_REFCNT`?** Context ownership/refcount and release timing.
13. **What does ALPN do?** Selects an application protocol like `h2` during the TLS handshake.
14. **Is SNI user authentication?** No.
15. **Why verify hostnames beyond the certificate chain?** To confirm the certificate belongs to the expected endpoint.
16. **Does mTLS replace authorization?** No.
17. **Can trust-all ever be used in production?** No.
18. **Does `-Xmx` cap all native SSL memory?** No.
19. **Does a handshake timeout replace global connection quotas?** No.
20. **Can you wait on `handshakeFuture.sync()` inside an EventLoop callback?** No.
21. **Can `NioSocketChannel` use `OPENSSL`?** Yes, native transport and native TLS are independent.
22. **Does OpenSSL automatically guarantee FIPS compliance?** No.
23. **Is `native-image` the same as `netty-tcnative`?** No, they are two distinct mechanisms.
24. **What is required for final verification of native TLS in Docker?** Availability probe, context build, and a real handshake.
25. **Does a successful TLS write future prove a business transaction committed?** No.

**Key takeaway:** Netty TLS uses `SslContext` + `SslHandler` regardless of provider. **JSSE/JDK** usually simplifies native packaging; **OpenSSL/BoringSSL via tcnative** requires compatible native artifacts, versions, OS/CPU/ABI/libc, loaders, and final container images. A Maven dependency alone does not prove native TLS works: check `OpenSsl.isAvailable()`, build contexts, test ALPN/hostname/mTLS, and run real handshakes inside the exact production artifact. Never release `OPENSSL_REFCNT` before Channels drain, never block the EventLoop, never use trust-all or weaken TLS to work around packaging bugs, and always monitor heap, direct, native, and RSS memory when changing providers.
