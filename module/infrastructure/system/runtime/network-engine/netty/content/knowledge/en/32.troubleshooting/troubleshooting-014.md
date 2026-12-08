# Native Library Errors Due to Platform, Architecture, or Dependencies

Netty can use native code to provide OS-optimized transports or TLS powered by OpenSSL/BoringSSL. When a native library is incompatible with the host running the application, the JVM may fail to load the library, fail to initialize the transport, or throw errors when creating a `Channel`. These errors commonly appear when moving an application across dev machines, servers, or containers, or when changing JDK and dependency versions.

This article focuses on identifying the exact error class, inspecting packaged native artifacts, comparing architectures and system libraries, and choosing the right fix. In Netty, NIO is the highly portable pure-Java transport; epoll, kqueue, and OpenSSL are native options that must be verified against the deployment environment.

## 1. Where Do Native Libraries Fit into Netty?

Netty has several common native components:

| Component | Purpose | Environment requirements |
|---|---|---|
| Epoll transport | Uses Linux epoll APIs for sockets and event loops | Linux, CPU architecture, and ABI matching the packaged binary |
| KQueue transport | Uses kqueue on macOS and certain BSD systems | OS and architecture supported by the artifact |
| OpenSSL/BoringSSL provider | Provides TLS via native provider instead of JDK provider | Compatible native tcnative and required system dependencies |
| NIO transport | Uses standard Java networking APIs | JVM and OS with NIO support; requires no Netty native transport |

An application can run Netty without epoll, kqueue, or OpenSSL. Native components are needed only when the application explicitly selects those transports or native TLS providers. Therefore, before fixing an error, pinpoint which component is being loaded: native transport, native TLS, or another native library used by the application.

Classes like `Epoll`, `EpollEventLoopGroup`, `EpollSocketChannel`, and `EpollServerSocketChannel` belong to epoll transport. `KQueue` and `KQueue...` classes belong to kqueue transport. For TLS, `OpenSsl` reports native provider availability. These availability checkers let the application log why native support is unavailable before deciding on a fallback transport or provider.

## 2. Recognizing Error Categories from Messages

Do not assume every `UnsatisfiedLinkError` shares the same cause. Read the entire stack trace, especially the first `Caused by` and messages emitted by `NativeLibraryLoader`.

| Symptom | Common cause | Direction to check |
|---|---|---|
| `NoClassDefFoundError` or `ClassNotFoundException` for `io.netty.channel.epoll...` | Missing Java artifact containing epoll classes on runtime classpath | Check runtime dependencies and excluded transitive dependencies |
| `UnsatisfiedLinkError` loading `netty_transport_native_epoll` or `netty_tcnative` | Missing native binary, wrong classifier, extraction failure, or loader cannot find library | Inspect JAR, loader logs, temp directory, and classifier |
| `wrong ELF class` or binary format mismatch error | 32-bit/64-bit binary or format does not match the process | Compare `os.arch`, JVM architecture, and native file architecture |
| `GLIBC_2.xx not found` | Binary requires a newer glibc version than available in runtime | Check glibc on image or target machine and binary build origin |
| `libc.so.6 not found`, `Error loading shared library` | Missing libc or dependent shared libraries; common on minimal or Alpine/musl images | Check libc, dependent libraries, and matching artifact variants |
| `failed to map segment` or error loading file in temp directory | Permissions, `noexec` mount, security policy, or unsuitable temp filesystem | Check `java.io.tmpdir`, write permissions, and execute/load permissions |
| `NoSuchMethodError` across `io.netty...` classes | Netty modules at mismatched versions or skewed transitive dependencies | Inspect dependency tree and align versions |
| `Channel` creation error due to incompatible event loop | Mixing an `EventLoopGroup` of one transport with a `Channel` class of another | Ensure group and channel belong to the same NIO, epoll, or kqueue family |

The JVM error message may report only the final point of failure rather than the root cause. For instance, `UnsatisfiedLinkError` can appear even when the `.so` file was found, because a system library that file depends on is missing. Inspect both loader logs and the binary's dynamic dependencies.

## 3. Checking the Actual Platform and Architecture

What matters is the environment of the running JVM process, not merely the build machine. An application packaged on an x86-64 machine might deploy onto ARM64; a JDK inside a container might differ in architecture from the host; a Linux image might use glibc or musl.

On Linux, gather details using:

```bash
uname -s
uname -m
ldd --version
java -XshowSettings:properties -version 2>&1 | grep -E 'os.name|os.arch|java.version|java.home'
```

`uname -m` describes the kernel/host architecture, while `os.arch` describes the architecture reported by the JVM. When running containers, execute checks inside the exact container and production image. With multi-layer runtimes or multi-arch images, verify the exact image pulled onto the deployment node.

Once you locate the native JAR, inspect its contents and binary format:

```bash
jar tf netty-transport-native-epoll.jar | grep -E 'META-INF/native|\.so$'
file /path/to/libnetty_transport_native_epoll_x86_64.so
ldd /path/to/libnetty_transport_native_epoll_x86_64.so
```

Filenames above are illustrative; resource and binary names vary by module, version, and architecture. `ldd` reveals missing dynamic libraries. For deeper inspection, `readelf -d` shows the `NEEDED` entries required by the binary.

On macOS, use `uname -m` and `file` to distinguish Intel from Apple Silicon binaries. On Windows, inspect JVM and DLL architectures using tools suited to your build environment. Never treat OS name or architecture from a dev workstation as proof for production runtime.

## 4. Checking Dependencies and Native Classifiers

All Netty modules should align on the exact same version. When a transitive dependency pulls `netty-transport` at a different version from `netty-handler` or `netty-transport-native-epoll`, the application can suffer linkage errors, missing methods, or inconsistent behavior.

With Maven, inspect the actual dependency tree:

```bash
mvn dependency:tree -Dincludes=io.netty
```

Check runtime scope, exclusions, and transitive dependencies. A dependency present on the compile classpath is not guaranteed to exist in the runtime image or final deployment package.

Use the Netty BOM to manage versions centrally:

```xml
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
```

Then declare the required Netty modules without manually pinning conflicting versions. For native transports, the artifact must carry binaries matching the runtime OS and architecture. For example, an epoll dependency for a Linux x86-64 target looks like:

```xml
<dependency>
  <groupId>io.netty</groupId>
  <artifactId>netty-transport-native-epoll</artifactId>
  <classifier>linux-x86_64</classifier>
</dependency>
```

This classifier is an example for one specific target. Look up the published artifacts for your exact Netty version and deployment target; do not copy a dev machine's classifier across all environments. For kqueue, tcnative, or other architectures, artifact/classifier names and support scopes can differ across versions.

When building a multi-platform distribution, decide how to ship native binaries: bundle required variants, produce target-specific artifacts, or use NIO/JDK TLS to maintain one portable package. If bundling multiple native variants, verify resource selection and ensure packaging steps do not overwrite identically named files.

## 5. Checking Whether Netty Can Load the Native Transport

Netty provides APIs to check availability and retrieve the unavailability cause. Logging this cause at startup separates native loading failures from downstream server configuration bugs.

Example choosing epoll when available, otherwise falling back to NIO:

```java
EventLoopGroup bossGroup;
EventLoopGroup workerGroup;
Class<? extends ServerChannel> serverChannelClass;

if (Epoll.isAvailable()) {
    bossGroup = new EpollEventLoopGroup(1);
    workerGroup = new EpollEventLoopGroup();
    serverChannelClass = EpollServerSocketChannel.class;
} else {
    Throwable cause = Epoll.unavailabilityCause();
    logger.warn("Epoll unavailable; falling back to NIO", cause);
    bossGroup = new NioEventLoopGroup(1);
    workerGroup = new NioEventLoopGroup();
    serverChannelClass = NioServerSocketChannel.class;
}

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(serverChannelClass);
```

This covers transport selection; the application still needs handler setup, bind, shutdown, and lifecycle cleanup of `EventLoopGroup`. For clients, choose matching `SocketChannel` classes. If operations policy mandates epoll, treat `Epoll.isAvailable()` returning `false` as an intentional startup failure rather than silently falling back to NIO.

For kqueue, apply the same pattern with `KQueue.isAvailable()`, `KQueue.unavailabilityCause()`, `KQueueEventLoopGroup`, and `KQueue...Channel` classes. Never mix `EpollEventLoopGroup` with `NioServerSocketChannel`, or `NioEventLoopGroup` with `EpollSocketChannel`. Event loop and channel must belong to the same transport family.

## 6. Checking Native TLS and OpenSSL

Netty can use the JDK provider or the OpenSSL provider via tcnative. If errors appear only when building `SslContext`, identify which TLS provider is selected before investigating TCP transport.

You can check native OpenSSL availability as follows:

```java
if (OpenSsl.isAvailable()) {
    logger.info("Netty native OpenSSL available: {}", OpenSsl.versionString());
} else {
    logger.warn("Netty native OpenSSL unavailable", OpenSsl.unavailabilityCause());
}
```

If there is no strict requirement for a native provider, explicitly choose the JDK provider:

```java
SslContext context = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .build();
```

When OpenSSL is required, verify the exact `netty-tcnative` artifact, classifier, architecture, libc, and required dynamic libraries. Do not check merely for the JAR's presence: a JAR can sit on the classpath while the binary inside cannot execute on the target image. Also distinguish native provider errors from certificate, hostname verification, trust store, or TLS setting errors; those can occur even after the provider loads successfully.

## 7. Checking the Extraction Directory and Packaging

Netty often reads native libraries from JAR resources and extracts them to the filesystem before asking the JVM to load them. Consequently, the environment may find the JAR yet still fail if the temp directory is not writable, the filesystem is mounted `noexec`, or security policies block library loading.

Verify the following under the exact user and container running the JVM:

- Value of `java.io.tmpdir`, available disk space, and process write permissions.
- Logs from `io.netty.util.internal.NativeLibraryLoader` showing which resource was located and which extraction/load step failed.
- If a dedicated extraction path is needed, evaluate the `io.netty.native.workdir` system property and ensure that directory exists with proper permissions.
- Whether dynamic dependencies of `.so`/`.dylib`/`.dll` files are installed and on the OS loader search path.
- Whether the production image preserves native JARs and `META-INF/native` resources after packaging.

If using the Maven Shade Plugin or fat-JAR tools, verify native resources are not stripped or overwritten. Relocating Netty packages must also be tested against the native loader of that exact Netty version. Never manually rename or copy `.so` files into arbitrary paths to mask classifier mismatches; that produces brittle setups that work on one machine yet cannot be reproduced elsewhere.

## 8. Ordered Troubleshooting Procedure

When hitting a native error in a specific environment, proceed step by step:

1. **Record the environment:** Netty version, JDK, OS, `os.arch`, container architecture, libc, and image tag. Save the startup command and full stack trace.
2. **Identify the failing component:** epoll, kqueue, OpenSSL/tcnative, or another native library. Use Netty's availability and unavailability-cause APIs.
3. **Classify the failure:** missing Java classes, missing binary, architecture/ABI mismatch, missing shared library, extraction error, version conflict, or mismatched channel/event-loop pairing.
4. **Check runtime dependencies:** inspect the dependency tree and packaged artifact contents. Confirm native modules and classifiers are genuinely present at runtime.
5. **Compare binary against runtime:** verify binary format, architecture, libc, and `NEEDED` libraries inside the exact image and user running the app.
6. **Fix the root cause:** align Netty versions, choose the right classifier, install required system libraries, fix temp directory permissions, or adjust packaging config.
7. **Select a fallback if appropriate:** use NIO for transport or the JDK provider for TLS if application requirements permit. Log the actually selected transport/provider clearly.
8. **Retest on the target:** start the server/client, open connections, exchange data, close connections, and confirm native loading succeeds without errors. Test on every supported architecture/image.

Do not patch the issue by copying an arbitrary `.so` file from another machine into the container. Binaries must be built/published for the exact ABI, architecture, libc, and dependency versions. Prefer official artifacts, version-locked dependencies, and reproducible images.

## 9. Investigation Example: Failure Occurring Only Inside Containers

Suppose a server runs fine on an x86-64 Linux dev workstation yet fails to load native epoll when deployed into an Alpine image. A sound investigation workflow is:

1. Verify what `os.arch` the JVM inside the container actually reports; do not assume it from the host machine.
2. Inspect `mvn dependency:tree -Dincludes=io.netty` and the final JAR to confirm `netty-transport-native-epoll` and its classifier were packaged.
3. Read `Epoll.unavailabilityCause()` and `NativeLibraryLoader` logs; look for messages about libc or missing shared libraries.
4. Run `file` and `ldd` on the extracted native binary to determine its format and missing dependencies.
5. If the binary requires glibc while the image provides musl, pick a supported compatible artifact/runtime, switch to a matching base image, or switch to NIO if epoll is not mandatory.
6. Re-run tests inside the final runtime image, not only inside the Dockerfile build stage.

A crucial point is that build stages and runtime stages often use different base images. Build success does not guarantee the native library loads in the final runtime image.

## 10. Preventing Recurrence

- Manage all Netty modules under one unified version and review the dependency tree whenever upgrading frameworks or third-party libraries.
- Define a supported target matrix: OS, CPU, JDK, libc, and enabled transports/providers.
- For multi-platform packages, inspect native resources after shading, repackaging, or building container images.
- Add startup checks for mandatory transports/providers; log provider versions and unavailability causes when falling back.
- Run smoke tests on every production image/architecture, covering connect paths, TLS handshakes, and shutdown.
- Track security updates for Netty, tcnative, OpenSSL/BoringSSL, and system libraries; update synchronously and retest on target platforms.
- Preserve build metadata, classifiers, and image digests so failures from any deployment remain reproducible.

A healthy native setup must be verified on the exact target runtime. When native binaries cannot be guaranteed across all targets, NIO and JDK TLS provide a clean, portable baseline while still letting the application use Netty's core components.
