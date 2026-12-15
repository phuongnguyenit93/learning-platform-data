# Testing Unix-Domain Sockets and Installers on Each Target Platform

When a Java application uses Unix-domain sockets or is distributed via native installers, it must be tested on the exact operating system, architecture, and runtime where it will be deployed. Unix-domain sockets (AF_UNIX) provide inter-process communication on the same machine via a socket path; installers such as MSI, DEB, RPM, PKG, or DMG depend on the packaging platform and OS installation mechanisms.

Java 16 added Unix-domain socket channels through JEP 380 and promoted `jpackage` to a standard packaging tool. These APIs remain available in modern JDKs. However, Java 16 is a feature release past its regular support period; production projects should use an LTS JDK still maintained by the vendor while verifying support on the specific JDK, OS, and target architecture.

## 1. Defining the testing scope

Before building a test matrix, list the targets the product commits to supporting:

- Operating system and minimum version: Linux distribution, Windows build, macOS release.
- Process architecture: x64/AMD64 or ARM64/AArch64.
- JDK vendor, major version, patch release, and runtime architecture.
- Whether Unix-domain sockets are used; where the socket path is created and which processes connect.
- Package types: `app-image`, EXE/MSI, DEB/RPM, PKG/DMG.
- Installation mode: per-user or machine-wide, required privileges, and service/application account.
- Related native dependencies, Java agents, services, shortcuts, file associations, or OS configurations.

Example matrix:

| Target | UDS checks needed | Installer artifact to test |
|---|---|---|
| Linux x64, glibc | Socket path, Unix permissions, cleanup, and IPC | DEB or RPM depending on supported distros |
| Linux ARM64, glibc/musl | Architecture/libc-matched JDK and native dependencies; socket path | DEB/RPM or suitable application image |
| Windows x64 | OS/JDK AF_UNIX support, ACLs, and socket path | x64 EXE or MSI |
| Windows ARM64 | ARM64 JVM process or x64 emulation; matching native dependencies | EXE or MSI for the supported architecture |
| macOS ARM64 | Unix-domain sockets, directory permissions, and path length | PKG or application inside DMG |

You do not need to test every format on every operating system. Include in the matrix only the combinations the product actually ships and has verification environments for.

## 2. What are Unix-domain sockets in Java?

A Unix-domain socket is an IPC mechanism allowing two processes on the same host to exchange data via a socket address bound to a filesystem path. It does not use an IP address or TCP port. On supported platforms, this mechanism can reduce overhead compared to loopback TCP and allows filesystem permissions to restrict which processes can access the socket.

Starting in Java 16, the NIO API supports AF_UNIX via:

- `StandardProtocolFamily.UNIX` to select the protocol family.
- `UnixDomainSocketAddress` to represent an address using a `Path`.
- `ServerSocketChannel` to bind and accept connections.
- `SocketChannel` to connect, read, and write data.

Example opening a server channel:

```java
ServerSocketChannel server =
        ServerSocketChannel.open(StandardProtocolFamily.UNIX);
server.bind(UnixDomainSocketAddress.of(socketPath));
```

Example opening a client channel:

```java
SocketChannel client = SocketChannel.open(StandardProtocolFamily.UNIX);
client.connect(UnixDomainSocketAddress.of(socketPath));
```

The default overloads `SocketChannel.open()` and `ServerSocketChannel.open()` still create Internet sockets; you must select `StandardProtocolFamily.UNIX` or use the client overload taking a `UnixDomainSocketAddress`. JEP 380's UDS support provides stream sockets through NIO channels. Traditional `java.net.Socket`/`ServerSocket` APIs were not extended to support UDS; UDS datagrams and certain Unix-specific features are also outside the scope of this API.

## 3. Support depends on the OS and JDK

Do not assume every Unix-named operating system supports UDS in the exact same way. The JDK must include an implementation for that OS, the OS must provide corresponding AF_UNIX support, and the runtime must meet platform constraints.

Key principles:

- Modern Linux and macOS generally support Unix-domain sockets.
- Windows supports AF_UNIX on suitable Windows builds; verify the deployed Windows build and JDK vendor/version.
- If the protocol family is unsupported, opening the channel may throw `UnsupportedOperationException`.
- An `IOException` during bind/connect may indicate path errors, permissions, an existing socket, or environment issues; do not automatically treat every `IOException` as an unsupported platform.
- Run tests on the exact process architecture. Windows ARM64 running an x64 JDK via emulation is still an x64 process.

If UDS is a mandatory product requirement on a target, tests must not silently skip when that environment lacks support. If UDS is an optional feature and the application has a fallback transport, you can use a JUnit assumption to skip UDS tests on unsupported targets while testing the fallback path separately.

## 4. Differences to test with UDS

### Socket address and length limits

A UDS address is usually a filesystem path. Length limits depend on the OS and implementation, and are typically significantly shorter than regular file paths. On many platforms, the limit may be around roughly 100 bytes; do not treat this figure as a universal OS contract.

Use short, absolute, and stable socket paths. In particular, temp or user profile directories on Windows can make total paths longer than expected. If using a temporary directory, check the full path length after appending the socket name. The JDK has its own configuration for temporary directories of automatically bound sockets; for application-chosen socket paths, manage the path and OS limits directly.

### Socket file remaining after closing the channel

On systems using filesystem socket nodes, when a server channel closes, the socket file may remain on the filesystem. Subsequent binds to the same name will fail if the old socket file still exists. Applications need to clean up the socket path on shutdown and handle leftover files after a crash.

Only delete a known socket path inside a dedicated directory controlled by the application. Never delete an arbitrary externally configured path blindly, as it could point to a regular file or another process's data.

### Access permissions

On Unix, the permissions of the directory containing the socket and the socket node itself affect which processes can connect. On Windows, check ACLs and the service account. Do not place sockets inside the application installation directory if that directory is read-only or shared across multiple users.

### Same-host IPC only

UDS serves communication between processes on the same machine. Two containers can share a UDS if they run on the same host and mount the same volume containing the socket path. UDS does not replace connections between different hosts or across nodes in a cluster.

## 5. Example server/client exchanging data over UDS

The following example uses a fixed four-byte message to illustrate a `PING`/`PONG` round-trip. In a real protocol, design explicit message framing, because a single `read` or `write` on a stream channel does not guarantee processing an entire message.

```java
import java.io.EOFException;
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class UnixSocketRoundTrip {
    static void writeFully(SocketChannel channel, byte[] bytes)
            throws IOException {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }

    static byte[] readExactly(SocketChannel channel, int size)
            throws IOException {
        ByteBuffer buffer = ByteBuffer.allocate(size);
        while (buffer.hasRemaining()) {
            if (channel.read(buffer) < 0) {
                throw new EOFException("Peer closed before message completed");
            }
        }
        return buffer.array();
    }

    public static void main(String[] args) throws IOException {
        Path socketPath = Path.of(args[0]).toAbsolutePath();
        Files.createDirectories(socketPath.getParent());

        // Only delete leftover sockets in a dedicated directory controlled by the app.
        Files.deleteIfExists(socketPath);

        try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
            server.bind(UnixDomainSocketAddress.of(socketPath));

            try (SocketChannel peer = server.accept()) {
                byte[] request = readExactly(peer, 4);
                String text = new String(request, StandardCharsets.UTF_8);
                if (!text.equals("PING")) {
                    throw new IOException("Unexpected request: " + text);
                }
                writeFully(peer, "PONG".getBytes(StandardCharsets.UTF_8));
            }
        } finally {
            Files.deleteIfExists(socketPath);
        }
    }
}
```

Corresponding client:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

public class UnixSocketClient {
    public static void main(String[] args) throws IOException {
        Path socketPath = Path.of(args[0]).toAbsolutePath();

        try (SocketChannel client =
                     SocketChannel.open(StandardProtocolFamily.UNIX)) {
            client.connect(UnixDomainSocketAddress.of(socketPath));

            ByteBuffer request = ByteBuffer.wrap(
                    "PING".getBytes(StandardCharsets.UTF_8));
            while (request.hasRemaining()) {
                client.write(request);
            }

            ByteBuffer response = ByteBuffer.allocate(4);
            while (response.hasRemaining()) {
                if (client.read(response) < 0) {
                    throw new IOException("Server closed before response completed");
                }
            }
            response.flip();
            System.out.println(StandardCharsets.UTF_8.decode(response));
        }
    }
}
```

Run the server first, then run the client with the same socket path. The expected client output is `PONG`. For production, add timeouts, client authentication per your application security model, message size limits, multi-client handling, and controlled shutdown.

## 6. Testing UDS with JUnit Jupiter

An integration test should create a private temporary directory, bind the server, connect a client, verify bidirectional data, and confirm the socket file is cleaned up after the test. The example below uses two tasks to run the server and client concurrently:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.EOFException;
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class UnixDomainSocketTest {
    private static void writeFully(SocketChannel channel, String value)
            throws IOException {
        ByteBuffer buffer = ByteBuffer.wrap(
                value.getBytes(StandardCharsets.UTF_8));
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }

    private static String readExactly(SocketChannel channel, int size)
            throws IOException {
        ByteBuffer buffer = ByteBuffer.allocate(size);
        while (buffer.hasRemaining()) {
            if (channel.read(buffer) < 0) {
                throw new EOFException("Unexpected end of stream");
            }
        }
        return new String(buffer.array(), StandardCharsets.UTF_8);
    }

    @Test
    void serverAndClientExchangeMessage() throws Exception {
        Path directory = Files.createTempDirectory("uds-");
        Path socketPath = directory.resolve("s.sock");
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
            server.bind(UnixDomainSocketAddress.of(socketPath));

            Future<?> serverTask = pool.submit(() -> {
                try (SocketChannel peer = server.accept()) {
                    assertEquals("PING", readExactly(peer, 4));
                    writeFully(peer, "PONG");
                }
                return null;
            });

            Future<String> clientTask = pool.submit(() -> {
                try (SocketChannel client =
                             SocketChannel.open(StandardProtocolFamily.UNIX)) {
                    client.connect(UnixDomainSocketAddress.of(socketPath));
                    writeFully(client, "PING");
                    return readExactly(client, 4);
                }
            });

            serverTask.get(5, TimeUnit.SECONDS);
            assertEquals("PONG", clientTask.get(5, TimeUnit.SECONDS));
        } finally {
            pool.shutdownNow();
            Files.deleteIfExists(socketPath);
            Files.deleteIfExists(directory);
        }
    }
}
```

This test should run on targets where the product commits to supporting UDS. If CI uses a temporary directory with an overly long path, configure a shorter test temp root; socket path limits are OS-dependent and can fail tests even when the API is supported. When UDS is mandatory, failures to open/bind/connect must fail the job so the team addresses them, rather than silently turning into skipped tests.

## 7. UDS test cases beyond round-trip

| Case | How to test | Expected outcome to verify |
|---|---|---|
| Unsupported platform | Open channel with `StandardProtocolFamily.UNIX` on declared targets | Reliably detects unsupported platform; fallback works if designed |
| Socket path already exists | Create socket, close server, then re-bind same path | Application safely cleans up leftover socket |
| Path too long | Run with path near OS limit | Application reports clear error or picks shorter path |
| Access permissions | Connect as permitted user/group and unauthorized user | ACLs/permissions block unauthorized callers |
| Normal shutdown | Stop server via shutdown hook or lifecycle manager | Channel closes and socket path is cleaned up |
| Crash/restart | Kill server abnormally and restart | Stale socket is detected and handled safely |
| Multiple clients | Open multiple concurrent clients | Server handles concurrency and resource limits cleanly |
| Non-blocking/Selector | If app uses selectors, test register/read/write readiness | Do not assume Internet socket options apply to UDS |
| Containers on same host | Two containers mount a shared volume containing socket | Client connects and volume permissions are right |
| Different hosts/nodes | Attempt connection over UDS | Confirm this is not an inter-host transport; use TCP/network transport if needed |

UDS is a stream, so the protocol must define its own framing such as message length, delimiter, or fixed-size frames. A single `read` does not necessarily receive the whole payload; a single `write` may also write fewer bytes than requested. Tests should simulate partial reads/writes and mid-stream connection closes.

## 8. Socket permissions and placement in installed applications

Do not create sockets inside the application installation directory. Installers may place the application image in `Program Files`, `/opt`, or `/Applications`, where the user running the application lacks write permissions. Sockets should reside in a runtime directory or temp/data directory appropriate for the user/service.

When designing socket placement:

- Use a dedicated directory with appropriate ownership and permissions.
- On Unix, restrict directory and socket permissions by user/group; avoid making parent directories world-writable to untrusted users.
- On Windows, verify ACLs for the directory and socket path.
- Do not include sensitive data in socket path names.
- Do not trust a socket path merely because the file exists; verify the owning process and state before cleanup.
- Check `java.io.tmpdir`, service directories, and read-only filesystem policies.
- For containers, mount a volume with appropriate write permissions for server and client; paths in both containers must point to the same socket file on the shared volume.

If the application uses auto-bound sockets, check JDK configuration related to the UDS temporary directory and inspect the actual path. For application-managed socket paths, pass the path explicitly via configuration and validate length before binding.

## 9. jpackage and artifact types to test

`jpackage` packages a Java application into an application image or OS-native installer. An application image is the right step for testing the launcher and runtime before creating an installer. Installers must be built on the target platform; `jpackage` does not offer cross-platform capabilities to build Windows packages on Linux or macOS packages on Windows.

Common formats:

| Platform | jpackage format | What to test |
|---|---|---|
| Windows | EXE, MSI | Per-user/per-machine install, UAC, shortcuts, registry, file associations, signing |
| Linux | DEB, RPM | Package dependencies, install/remove/upgrade via package manager, desktop entry, and file permissions |
| macOS | PKG, app inside DMG | Bundle layout, code signing, Gatekeeper, notarization, and access permissions |

Helper tools required to build installers vary by JDK and OS. For instance, Windows packaging may require WiX; Linux needs DEB/RPM tools such as `fakeroot` or `rpm-build`; macOS needs Xcode command line tools for certain signing tasks. Check the `jpackage` documentation for your exact JDK before configuring runners.

## 10. Building an application image before building an installer

First, build the application image:

```sh
jpackage \
  --type app-image \
  --name LocalAgent \
  --input build/input \
  --main-jar local-agent.jar \
  --app-version 2.1.0 \
  --dest build/app-image
```

Run the launcher inside the application image to verify:

- The application starts and locates the embedded runtime.
- Resources, configuration files, and native dependencies are present.
- The application writes data to permitted locations, not into a read-only installation directory.
- Unix-domain sockets bind/connect on the target and socket paths are cleaned up.
- Logging, shutdown, and business functionality work.

Once the application image meets requirements, build the installer on the matching platform's runner. Illustrative commands:

Windows:

```powershell
jpackage --type msi --name LocalAgent `
  --app-image build\app-image\LocalAgent `
  --app-version 2.1.0 --dest dist
```

Linux Debian:

```sh
jpackage --type deb \
  --name local-agent \
  --app-image build/app-image/LocalAgent \
  --app-version 2.1.0 \
  --dest dist
```

macOS:

```sh
jpackage --type dmg \
  --name LocalAgent \
  --app-image build/app-image/LocalAgent.app \
  --app-version 2.1.0 \
  --dest dist
```

App-image paths may differ across platforms and JDK versions. Use the actual directory produced by `jpackage --type app-image`. To build an RPM, use `--type rpm` on a Linux runner with the required packaging tools.

## 11. Testing installation on Windows

For EXE/MSI, test on a clean Windows VM for each supported architecture. Verify:

- The installer opens and completes with appropriate privileges; distinguish per-user and machine-wide installs.
- Installation path, app name, shortcuts, and menu items are accurate.
- File associations and launcher work if provided by the product.
- The bundled runtime runs on the right architecture; `java.home` and `os.arch` inside the app reflect the expected runtime.
- Native DLLs and all dependencies load successfully.
- The application runs under a standard account without requiring Administrator privileges after installation.
- The UDS path resides in a user/service directory with proper ACLs, not in a read-only install directory.
- Upgrading from a previous version preserves user data and updates the right files.
- Uninstalling removes installer-managed components and retains user data per product policy.
- Authenticode signatures are valid and OS warnings are handled per distribution channel.

If shipping both Windows x64 and ARM64, test each package's exact JDK/runtime and native DLLs. An ARM64 machine can run an x64 JDK via emulation; that does not replace testing with a native ARM64 JDK if the product claims native ARM64 support.

## 12. Testing installation on Linux

DEB and RPM packages should be installed on the distros/versions in your support matrix. Do not inspect only `dpkg-deb --info` or `rpm -qpl`; install the package using the package manager and run the application afterward.

Example on Debian/Ubuntu:

```sh
sudo apt install ./local-agent_2.1.0_amd64.deb
```

Example on RPM-based systems:

```sh
sudo dnf install ./local-agent-2.1.0-1.x86_64.rpm
```

Cases to verify:

- Package dependencies are declared properly and resolved by the package manager.
- Installed files, launcher, desktop entry, icon, and menu items are accurate.
- File and directory owner/mode permissions are appropriate.
- The application runs as a normal user and can write to required data/runtime directories.
- Socket files are created in an appropriate runtime directory, not in `/opt` if the user lacks permissions.
- Removing and upgrading via the package manager leaves behind no unwanted socket files or data.
- DEB/RPM packages are built for the right architecture and distro packaging system.

If the application requires a systemd service or service manager integration, test units/services separately per distro and operational policy; do not assume `jpackage` automatically creates every service integration the product needs.

## 13. Testing installation on macOS

On macOS, test the PKG or app inside the DMG on a clean machine for each supported architecture. Verify:

- The app bundle has the right structure and embedded runtime.
- The launcher runs on the minimum declared macOS version.
- Directory permissions, sandbox/privacy permissions, and data locations are appropriate.
- The UDS path has an acceptable length and the socket is cleaned up when the app stops.
- Native `.dylib` files match the architecture and are signed as required.
- Code signatures are valid; non-App Store distribution packages satisfy current notarization/Gatekeeper requirements.
- Upgrades replace the app bundle properly without deleting user data.
- Uninstalling removes the bundle and auxiliary components according to product instructions.

`jpackage` provides macOS signing options, though notarization and trusted distribution also depend on your Developer ID account, certificates, and current Apple requirements. Test the actual distribution flow on a clean machine, not just whether the packaging command succeeds.

## 14. Testing upgrades, uninstallation, and user data

Installer testing does not end at the first installation. For each platform, run a test sequence:

1. Install the new version on a clean machine.
2. Launch for the first time, verifying runtime, config, and permissions.
3. Run business features, including UDS if used.
4. Create user data and custom configuration.
5. Install an upgrade over the previous version.
6. Verify launcher, runtime, native dependencies, and data remain intact.
7. Uninstall according to instructions.
8. Confirm installer-managed files are removed; user data is retained or removed per published policy.
9. Reinstall and verify the application handles any leftover socket paths or runtime directories.

Do not store databases, logs, or user configurations inside the installation directory if the installer can replace the entire directory on upgrade. Separating application files from user data makes upgrades and uninstallations much more predictable.

## 15. Integrating UDS into installer tests

If the application uses UDS to communicate between launcher, service, helper processes, or sidecars, test UDS after installation using the product's actual account and runtime paths.

Key scenarios:

- The application is installed in both default and custom locations.
- A normal user launches the app; the socket is created where the user has permissions.
- A service runs under its own account; clients only have access according to policy.
- The application is killed/crashes and restarts; stale sockets are handled.
- Upgrading while the service is running is blocked or coordinated cleanly.
- Uninstalling while the app is stopped leaves no app-created socket files behind.
- Long user profile/temp paths or paths with Unicode characters are tested.
- Windows ARM64/x64 emulation uses the runtime and native dependencies matching the process architecture.
- Container deployments use shared volumes if processes sit in different containers on the same host.

If the application supports TCP fallback when UDS is unavailable, test both modes and confirm configuration does not accidentally open a TCP listener when the product allows local IPC only.

## 16. CI matrix and artifact management

`jpackage` must run on the platform matching the package type to be created. Organize CI with native jobs per OS; if supporting multiple architectures, choose runners and JDK/runtimes matching the package architecture. A shared JAR can be built in a separate job and passed to the packaging jobs.

Example high-level matrix:

| CI job | Tasks |
|---|---|
| Linux x64 | UDS integration tests, build app-image, DEB/RPM if distro supports |
| Linux ARM64 | UDS tests on ARM64, check native dependencies, and build ARM64 packages |
| Windows x64 | UDS tests, app-image, x64 EXE/MSI, signing, and install tests |
| Windows ARM64 | UDS tests, app-image, architecture-matched packages, and native DLL checks |
| macOS ARM64 | UDS tests, app bundle, PKG/DMG, signing/notarization tests |

For each artifact, store metadata including JDK vendor/version, OS version, CPU architecture, package type, installer toolchain, checksums, and test results. Do not take a Windows app-image artifact to package a Linux installer or vice versa.

Installers and runtimes must be re-tested when upgrading JDK patches, base OSes, or native dependencies. Pinning toolchains enables reproducible builds, yet you must still schedule security updates and re-run the full smoke/integration test suite.

## 17. Takeaways

- Java 16+ UDS uses `SocketChannel`/`ServerSocketChannel` with `StandardProtocolFamily.UNIX` and `UnixDomainSocketAddress`.
- UDS is stream IPC on the same host; it does not replace TCP for cross-host communication.
- Verify support per specific JDK, OS, and build; do not skip tests on targets the product commits to supporting.
- Socket files can persist after the server channel closes; clean them up inside an app-controlled directory.
- Test path lengths, permissions/ACLs, stale sockets, shutdown, and multiple clients.
- `jpackage --type app-image` is the step for testing launcher/runtime before building installers.
- Native installers must be created on the matching platform; test the exact EXE/MSI, DEB/RPM, or PKG/DMG.
- Test fresh installs, upgrades, uninstalls, user permissions, signatures, and user data.
- When an app uses UDS, run post-install tests using the actual production account and runtime paths.
- Use a maintained LTS JDK; UDS APIs and `jpackage` continue to apply on modern JDKs.

## References

- [JEP 380: Unix-Domain Socket Channels](https://openjdk.org/jeps/380) — UDS scope and goals in Java 16.
- [JDK 25 NIO Channels API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/package-summary.html) — current channel APIs.
- [JDK 25 SocketChannel API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/SocketChannel.html) — socket channel support and UDS options.
- [Unix-domain socket channels: Inside Java](https://inside.java/2021/02/03/jep380-unix-domain-sockets-channels/) — client/server examples, socket file lifecycle, and limits.
- [JDK 25 jpackage Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html) — platform build requirements, installer formats, and application images.
- [JDK 25 jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html) — package types and packaging options.
