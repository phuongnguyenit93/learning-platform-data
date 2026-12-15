# Socket Paths, the Default Filesystem, and Platform Length Limits

Unix-domain sockets are a same-host inter-process communication (IPC) mechanism using addresses tied to a local namespace instead of IP addresses and TCP ports. Since Java 16, NIO provides `UnixDomainSocketAddress` along with the ability to open `SocketChannel` and `ServerSocketChannel` with `StandardProtocolFamily.UNIX`.

A pathname-based Unix-domain socket address is tied to a path in the filesystem. Therefore, the server and client must agree on the same path, access permissions for the directory containing the socket must be managed properly, and the path must stay within limits supported by the operating system. Java does not specify a universal maximum pathname length across all platforms.

## 1. A Unix-Domain Socket Address Is a Path

Java represents a pathname address using `UnixDomainSocketAddress`:

```java
import java.net.UnixDomainSocketAddress;
import java.nio.file.Path;

Path socketPath = Path.of("/tmp/my-service.sock");
UnixDomainSocketAddress address = UnixDomainSocketAddress.of(socketPath);
```

`UnixDomainSocketAddress` is the address object used when binding or connecting. Creating a `Path` or `UnixDomainSocketAddress` does not automatically create a socket file, nor does it open a connection. The socket file is created by the operating system when the server binds successfully to the pathname address.

`Path.of(...)` creates a `Path` using the JVM's default filesystem. For ordinary Java applications running on an operating system, this is the right choice for referencing the pathname that the native Unix-domain socket provider will use. `UnixDomainSocketAddress.of(String)` also converts the string to a `Path` via the default filesystem. If an application uses a custom filesystem provider, do not assume a virtual path from that provider corresponds to a pathname visible to the operating system.

Do not pass a URI such as `file:///tmp/my-service.sock` into this API. Pass a filesystem path such as `/tmp/my-service.sock` or a `Path` created from that path.

## 2. Use Absolute Paths So Server and Client Agree

Relative paths are interpreted against a process's working directory. If the server and client are launched from two different directories, the same relative string can point to two different locations.

Normalize to an absolute path before creating the address:

```java
import java.net.UnixDomainSocketAddress;
import java.nio.file.Path;

Path socketPath = Path.of("run", "my-service.sock")
    .toAbsolutePath()
    .normalize();

UnixDomainSocketAddress address = UnixDomainSocketAddress.of(socketPath);
```

- `toAbsolutePath()` produces an absolute path relative to the current working directory if the original path is relative.
- `normalize()` syntactically removes `.` and `..` elements.
- `normalize()` does not check file existence and does not resolve symbolic links.

In production environments, retrieve the socket directory from stable deployment configuration, and use the same configuration for both server and client. Do not rely on an accidental working directory supplied by an IDE, service manager, or launch script.

## 3. Create the Parent Directory Before Binding

A socket pathname resides in the filesystem, so the parent directory must exist and the server process must have permission to create entries there:

```java
import java.io.IOException;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.net.StandardProtocolFamily;
import java.nio.file.Files;
import java.nio.file.Path;

class UnixSocketServerSetup {
    static void openServer(Path socketPath) throws IOException {
        Path absolutePath = socketPath.toAbsolutePath().normalize();
        Files.createDirectories(absolutePath.getParent());

        UnixDomainSocketAddress address = UnixDomainSocketAddress.of(absolutePath);

        try (ServerSocketChannel server = ServerSocketChannel.open(
                StandardProtocolFamily.UNIX)) {
            server.bind(address);
            // Server bound successfully; can accept connections here.
        }
    }
}
```

This is an illustrative setup snippet. In a real application, the server channel must stay open throughout the serving lifetime and call `accept()` during the server's lifecycle; closing the channel right after `bind()` terminates the listener.

`Files.createDirectories()` creates missing directories. It does not set a security policy on the directory. For internal sockets, place the socket in an application-owned directory and restrict access using appropriate permissions or ACLs. Avoid placing sockets in shared directories with broad write permissions where other processes could replace or hijack the pathname.

## 4. Server and Client Must Use the Same Pathname

The example below illustrates a server binding and a client connecting using the same `Path`. The server accepts one connection, reads some data, and closes:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

class UnixDomainSocketExample {
    private static final Path SOCKET_PATH = Path.of(
        System.getProperty("java.io.tmpdir"), "my-service", "service.sock"
    ).toAbsolutePath().normalize();

    static void runServer() throws IOException {
        Files.createDirectories(SOCKET_PATH.getParent());
        boolean bound = false;

        try (ServerSocketChannel server = ServerSocketChannel.open(
                StandardProtocolFamily.UNIX)) {
            server.bind(UnixDomainSocketAddress.of(SOCKET_PATH));
            bound = true;

            try (SocketChannel client = server.accept()) {
                ByteBuffer buffer = ByteBuffer.allocate(256);
                int bytesRead = client.read(buffer);
                if (bytesRead > 0) {
                    buffer.flip();
                    System.out.println(StandardCharsets.UTF_8.decode(buffer));
                }
            }
        } finally {
            // Only delete the pathname if this run bound successfully.
            if (bound) {
                Files.deleteIfExists(SOCKET_PATH);
            }
        }
    }

    static void runClient() throws IOException {
        try (SocketChannel client = SocketChannel.open(StandardProtocolFamily.UNIX)) {
            client.connect(UnixDomainSocketAddress.of(SOCKET_PATH));
            ByteBuffer message = StandardCharsets.UTF_8.encode("hello from client");
            while (message.hasRemaining()) {
                client.write(message);
            }
        }
    }
}
```

Run `runServer()` in one process first, then run `runClient()` in another process. Both must use the same absolute pathname. This example reads only once for illustration; real protocols need framing, partial-read handling, timeouts, peer authentication, and a loop serving multiple clients.

## 5. A Socket Pathname Is a Filesystem Entry Requiring Lifecycle Management

Upon binding successfully to a pathname, the operating system creates a socket entry at that path. Closing `ServerSocketChannel` releases the listener, yet the pathname may remain in the filesystem on Unix systems. Consequently, the server needs a policy to clean up the socket file when stopping.

A safe sequence typically is:

1. Choose a dedicated directory managed by the application.
2. Specify a stable pathname and ensure no collision with other servers.
3. Mark the process as owning the pathname only after binding succeeds.
4. When stopping, close `ServerSocketChannel` first.
5. Only delete a pathname that this process truly owns.

Do not blindly call `Files.deleteIfExists(socketPath)` before binding. If the pathname belongs to a running server, deleting that entry can break new connections to the active server. Java NIO does not provide a portable operation to verify with certainty that an arbitrary pathname is a socket owned by the current application; rely on dedicated directories, access permissions, and process management mechanisms.

If binding fails because the pathname already exists, determine the cause: another server might be active, or it might be a leftover entry from a previous run. Clean up an old entry only after verifying its owning server is no longer running and the deletion occurs in an application-controlled directory.

## 6. Default Filesystem vs. Paths from Custom Providers

`Path` is Java NIO's filesystem abstraction. A `Path` can come from the default filesystem or from another provider. However, Unix-domain sockets are a native OS resource; the pathname used by a socket address must be meaningful to the operating system's filesystem namespace.

For standard applications, use `Path.of(...)` or `FileSystems.getDefault().getPath(...)` to construct paths belonging to the default filesystem:

```java
import java.nio.file.FileSystems;
import java.nio.file.Path;

Path defaultPath = FileSystems.getDefault()
    .getPath("/var/run/my-service.sock");
```

Do not take a `Path` from a ZIP filesystem, in-memory filesystem, or custom provider and assume the Unix socket provider can bind to it. Those providers model private namespaces inside the JVM, not necessarily pathnames the kernel uses for AF_UNIX.

`UnixDomainSocketAddress.of(Path)` accepts a `Path` and represents it as an address. For clear compatibility with OS socket pathnames, construct the path from the default filesystem and resolve an absolute path.

## 7. Pathname Length Limits Depend on the Operating System

Java does not define a universal character or byte limit for Unix-domain socket pathnames. The actual limit depends on the native socket address structure, the operating system, and how the platform encodes pathnames.

For instance, Unix systems typically have a fixed-size pathname field in the `sockaddr_un` structure, yet the exact size and string termination rules vary across Linux, macOS, and other systems. Java 16's `ServerSocketChannel` documentation notes that the implementation limit is typically close to and generally no less than roughly 100 bytes; this is only a general guideline, not a guarantee across every OS or JDK. Do not take a number from one platform and apply it to every environment.

Points to note:

- The limit generally relates to the number of bytes in the native pathname, not simply `String.length()`.
- Unicode characters can occupy multiple bytes in the OS encoding.
- The full path includes the parent directories; a short socket name can still exceed the limit if directories are deeply nested.
- Container temporary directories or deployment environments may have long prefixes.
- The operating system or provider may reject bind/connect with a pathname-too-long error.

Do not check length with `path.toString().length()` and treat that as portable proof that the pathname is valid. `String.length()` counts UTF-16 code units, whereas native APIs may enforce byte limits in the platform encoding. Using short ASCII names and short parent directories reduces risk, yet you must still verify on target operating systems.

## 8. Choosing a Short, Stable Socket Location with Proper Permissions

Do not assume `java.io.tmpdir` always yields a sufficiently short pathname. In containers or CI environments, its value may contain multiple directory components. Configure the socket directory explicitly and consider the total path length.

Example retrieving the directory from application configuration:

```java
import java.nio.file.Path;

class SocketPathConfig {
    static Path socketPath(String configuredDirectory) {
        return Path.of(configuredDirectory, "svc.sock")
            .toAbsolutePath()
            .normalize();
    }
}
```

Deployment principles:

- Prefer a dedicated directory with a short, stable name.
- Ensure the server user has permission to create the socket entry and client users have access rights per OS policy.
- Restrict read/write permissions on the parent directory to prevent untrusted processes from replacing the socket pathname.
- Do not hardcode `/tmp` if the application must run across different Unix systems or environments with different directory conventions.
- Test binding and connecting on each supported platform.

If using POSIX permission APIs such as `PosixFilePermissions`, treat them as platform-optional; not every filesystem or OS supports POSIX attributes. For cross-platform systems, use ACLs and deployment permissions matching the actual environment.

## 9. Automatic Binding and the JDK-Selected Temporary Directory

`ServerSocketChannel.bind(null)` lets the JDK automatically choose a unique pathname in the system's temporary directory. After binding, you can get the actual address with `getLocalAddress()` and cast it to `UnixDomainSocketAddress` to inspect the chosen pathname:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.file.Files;
import java.nio.file.Path;

class AutomaticallyBoundServer {
    static void open() throws IOException {
        Path socketPath = null;
        try {
            try (ServerSocketChannel server = ServerSocketChannel.open(
                    StandardProtocolFamily.UNIX)) {
                server.bind(null);
                UnixDomainSocketAddress actualAddress =
                    (UnixDomainSocketAddress) server.getLocalAddress();
                socketPath = actualAddress.getPath();

                System.out.println(socketPath);
                // Keep the server open during actual serving lifetime.
            }
        } finally {
            if (socketPath != null) {
                Files.deleteIfExists(socketPath);
            }
        }
    }
}
```

An automatically created socket file persists after the channel closes and needs cleanup per application lifecycle. Auto-generated paths are also subject to platform pathname limits; an overly long temporary directory can cause binding to fail.

The directory used for automatic binding can be configured via the `jdk.net.unixdomain.tmpdir` networking property in `conf/net.properties`, or overridden with the system property of the same name when launching the JVM, such as `-Djdk.net.unixdomain.tmpdir=/run/myapp`. If no directory is determined from this property, some platforms fall back to `java.io.tmpdir`. This configuration applies to automatically chosen addresses; it does not shorten explicit pathnames passed by the application into `bind(address)`. Choose an existing, short directory with appropriate permissions.

For a client `SocketChannel` connecting without calling `bind()` first, the local Unix-domain socket is implicitly bound as an unnamed address; it does not create a socket pathname. The temporary directory properties above do not affect this implicit bind.

## 10. Pathname Sockets vs. the Linux Abstract Namespace

Linux has a concept of an abstract Unix-domain socket namespace, where addresses are not represented by a regular pathname entry. This is a Linux-specific feature and not the portable pathname model targeted by `UnixDomainSocketAddress`.

Java's standard `UnixDomainSocketAddress` API represents addresses based on `Path`. Do not design cross-platform applications assuming every operating system supports the abstract namespace or special encodings to access it. If an application needs a platform-specific native feature, evaluate APIs and compatibility specifically for that platform.

## 11. Testing Paths and Bind/Connect Errors

When testing, use a temporary directory created by the test and delete it after the server closes. Do not share a single fixed pathname across parallel test runs.

Example creating a temporary path:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class TemporarySocketPath {
    static Path createSocketPath() throws IOException {
        Path directory = Files.createTempDirectory("uds-");
        return directory.resolve("s.sock").toAbsolutePath().normalize();
    }
}
```

The temporary directory should be cleaned up after closing the server and client. Because pathname limits differ by platform, integration tests should run on target operating systems and verify actual bind/connect errors rather than just checking string lengths in the JVM.

Cases to test:

- Server and client using the same absolute pathname.
- Parent directory missing or process lacking access permissions.
- Pathname already in use by another server.
- Pathname exceeding platform limits.
- Cleaning up the socket file after the listener closes.
- Two tests or two instances not accidentally sharing a socket pathname.

Unix-domain sockets are a platform-dependent feature. Tests can use JUnit assumptions/conditions to skip on unsupported environments, yet you should maintain at least one CI job on every platform the product claims to support.

## 12. Key Points to Remember

- `UnixDomainSocketAddress` represents a pathname address; creating an address does not create a socket file.
- `Path.of(...)` uses the default filesystem; prefer default-filesystem paths for native socket pathnames.
- Use normalized absolute paths so server and client resolve the same address.
- Create the parent directory and manage permissions/ACLs before binding.
- Only delete a socket pathname that the process bound and owns; never blindly delete an entry used by another server.
- Java does not specify a portable maximum pathname length; limits depend on the OS and native encoding.
- Full path length, byte count, and temporary directories all affect bind/connect capability.
- The Linux abstract namespace is platform-specific and should not be treated as a portable Java pathname.
- `bind(null)` automatically selects a temporary pathname; `jdk.net.unixdomain.tmpdir` and the `java.io.tmpdir` fallback affect the chosen directory.
- A client connecting without calling `bind()` first uses an unnamed local socket, creating no pathname.
- Test on target operating systems instead of relying on a single fixed length number.

Treat a Unix-domain socket pathname as an OS resource with a clear lifecycle and access permissions. Pick an absolute path from the default filesystem, keep paths short, manage binding and cleanup carefully, and verify limits on every deployment platform.

## References

- [UnixDomainSocketAddress – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/net/UnixDomainSocketAddress.html)
- [UnixDomainSocketAddress – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/UnixDomainSocketAddress.html)
- [StandardProtocolFamily – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html)
- [ServerSocketChannel – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/ServerSocketChannel.html)
- [SocketChannel – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [ServerSocketChannel – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html)
- [Networking Properties: Unix domain sockets – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/doc-files/net-properties.html)
- [JEP 380: Unix-Domain Socket Channels](https://openjdk.org/jeps/380)
