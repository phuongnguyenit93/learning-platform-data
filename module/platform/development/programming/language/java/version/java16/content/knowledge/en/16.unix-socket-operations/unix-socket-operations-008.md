# Inspecting Support and Socket Option Differences Between Windows and Linux

Java 16 brings Unix-domain sockets (AF_UNIX) into the standard NIO APIs through JEP 380. This feature is available on Linux, macOS, and modern Windows. However, practical usability still depends on the operating system build, the JDK release, and which socket options a specific channel supports.

When deploying the same application on Windows and Linux, check three layers: whether the operating system has AF_UNIX; whether the JDK build implements the feature on that OS; and which options the channel in use supports. This lesson compares the important differences and shows how to inspect capabilities directly on the deployment runtime.

## 1. Support scope on Windows and Linux

| Environment | AF_UNIX support | Points to note |
| --- | --- | --- |
| Modern Linux | Yes | Supports pathname sockets and Linux filesystem permissions |
| macOS | Yes | Has Unix-domain sockets; extended options may differ from Linux |
| Windows 10 build 18362 or later | Yes per JDK 16 notes | Build 18362 corresponds to Windows 10 version 1903 |
| Windows Server 2019 with JDK 16 GA | Disabled in the initial JDK 16 release | Release Notes document an implementation bug on this platform |
| Windows Server 2019 with JDK 17 or later | The JDK 16 issue noted above is documented as resolved in JDK 17 | Still verify the JDK distribution and real environment |

The JDK 16 Release Notes state support on Linux, macOS, and Windows with build numbers from 18362 onward. The documentation also warns that some newer Windows builds may experience issues making it difficult for native tools such as Cygwin to access or delete socket files. A bug on Windows Server 2019 caused the feature to be disabled in the initial JDK 16 release; the release notes indicate the issue was resolved in JDK 17 and a future JDK 16 update.

If the application must still run on JDK 16, confirm the exact Windows build and JDK update release. With newer runtimes, still run a smoke test on the target environment before enabling Unix-domain sockets in production.

## 2. Same Java API, different pathnames

Java uses **UnixDomainSocketAddress** to represent an endpoint. Addresses are constructed from a **Path** or pathname string, but how paths are written depends on the default filesystem.

Linux example:

~~~java
Path socketPath = Path.of("/run/order-service/orders.sock");
UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(socketPath);
~~~

Windows example:

~~~java
Path socketPath = Path.of("C:/ProgramData/OrderService/orders.sock");
UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(socketPath);
~~~

Do not hard-code one pathname string for all operating systems. Take the directory from configuration and join components using **Path.resolve()**:

~~~java
Path socketDirectory = Path.of(configuredSocketDirectory);
Path socketPath = socketDirectory.resolve("orders.sock")
    .toAbsolutePath()
    .normalize();

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(socketPath);
~~~

This lets the default filesystem handle separators. The socket directory configuration still needs to differ by environment, such as **/run/...** on Linux and a dedicated directory under **ProgramData** on Windows.

Relative paths may be interpreted differently if the service runs with different working directories. For production applications, configure an explicit directory and convert to an absolute path before binding.

## 3. Socket file access permissions

A Unix-domain socket is tied to a pathname in the filesystem. When the server binds successfully, the operating system creates a socket file. Directory and socket file access permissions can restrict which processes may connect.

### Linux

Linux applies filesystem permissions to socket pathnames. The parent directory must allow processes to traverse and create the socket file; permissions on the socket file also affect whether clients can connect. Common practice is to create a dedicated directory for the service with restricted owner/group and mode.

Example preparing the directory on Linux:

~~~bash
install -d -m 0750 -o ordersvc -g ordergrp /run/order-service
~~~

The user and group must be created according to system policy. Do not open permissions broadly just to avoid connection errors.

### Windows

Windows uses filesystem ACLs instead of POSIX mode bits. JEP 380 notes that standard Windows filesystem access controls can be applied to restrict Unix-domain socket access by user or group.

Do not use **Files.setPosixFilePermissions()** as a universal solution across both operating systems. The POSIX attribute view may not be supported on Windows. On Windows, configure ACLs on the socket directory using appropriate administrative tools or APIs.

Filesystem permissions help restrict who can reach the endpoint, but Unix-domain sockets themselves do not automatically provide application authentication or payload encryption. If you need to verify peer identity, use platform-supported mechanisms and still enforce business authorization at the application layer.

## 4. Linux abstract namespace and the Java pathname API

Linux supports an abstract namespace for AF_UNIX. Addresses in this namespace are not ordinary socket files in the filesystem.

The standard Java API represents Unix-domain addresses using **Path** via **UnixDomainSocketAddress**. Therefore, cross-platform Java code should use pathname sockets. Do not design an application to depend on the Linux abstract namespace if the same code must run on Windows.

## 5. Pathname length limits

Both Linux and Windows have their own limits for AF_UNIX addresses. Java documentation describes the limit as typically around 100 bytes and platform-dependent; the limit is checked when the channel binds.

Do not use character count as an exact proxy for byte count, especially when paths contain non-ASCII characters. Choose short paths, avoid deep directory nesting, and test binding on the real OS.

Successfully creating a **UnixDomainSocketAddress** does not prove the pathname can be bound. Certain errors only surface at the **bind()** step.

## 6. Temporary directory when binding with a null address

A server can call **bind(null)** to ask the runtime to pick a unique socket pathname automatically. Java selects the temporary directory per system configuration; lookup order differs between Windows and Linux/macOS.

| Order | Linux and macOS | Windows |
| --- | --- | --- |
| 1 | System property **jdk.net.unixdomain.tmpdir** | System property **jdk.net.unixdomain.tmpdir** |
| 2 | **$JAVA_HOME/conf/net.properties** | **%JAVA_HOME%/conf/net.properties** |
| 3 | System property **java.io.tmpdir** | Environment variable **TEMP** |
| 4 | — | System property **java.io.tmpdir** |

The auto-generated socket name must still stay within the pathname length limit. If the default temporary directory is too long, you can configure **jdk.net.unixdomain.tmpdir** to a shorter directory with appropriate permissions.

Do not assume **java.io.tmpdir** is the sole source on Windows. If using **bind(null)**, inspect the actual local address via **getLocalAddress()** and verify access permissions on the chosen directory.

## 7. Socket options are determined by channel type

The key difference is not simply "Windows has option A, Linux has option B." The Java API defines a standard set of options per channel type; implementations may provide additional proprietary options. TCP options do not automatically apply to Unix-domain sockets.

### ServerSocketChannel

In Java 16, **ServerSocketChannel** using Unix-domain sockets supports the standard option:

| Option | Meaning |
| --- | --- |
| **SO_RCVBUF** | Socket receive buffer size |

Java SE 26 documentation continues to list **SO_RCVBUF** as the standard option for Unix-domain ServerSocketChannel. Do not assume TCP server **SO_REUSEADDR** also applies to Unix-domain servers.

### SocketChannel

In Java 16, **SocketChannel** using Unix-domain sockets supports:

| Option | Meaning |
| --- | --- |
| **SO_SNDBUF** | Send buffer size |
| **SO_RCVBUF** | Receive buffer size |

Java SE 17 and Java SE 26 documentation also list **SO_LINGER** for Unix-domain SocketChannel; per the API description, this option only takes effect when the channel is in blocking mode. When code must run on JDK 16, rely on JDK 16's option list. When deploying on newer JDKs, check that runtime's list again.

### TCP options you should not assume exist on UDS

| Option | Reason |
| --- | --- |
| **TCP_NODELAY** | Controls TCP's Nagle algorithm; Unix-domain sockets do not run over TCP |
| **SO_KEEPALIVE** | Not in the standard list for Unix-domain SocketChannel |
| **SO_REUSEADDR** | Present in Internet ServerSocketChannel, not in the standard list for Unix-domain ServerSocketChannel |

Options outside the standard list may be supported by an implementation, but should not be considered portable. Query **supportedOptions()** on the actual channel before calling **setOption()**.

## 8. Check supportedOptions() instead of hard-coding by OS

Ask the running channel itself:

~~~java
import java.net.StandardProtocolFamily;
import java.net.StandardSocketOptions;
import java.nio.channels.SocketChannel;

try (SocketChannel channel =
         SocketChannel.open(StandardProtocolFamily.UNIX)) {

    var supported = channel.supportedOptions();

    if (supported.contains(StandardSocketOptions.SO_SNDBUF)) {
        channel.setOption(StandardSocketOptions.SO_SNDBUF, 64 * 1024);
    }

    if (supported.contains(StandardSocketOptions.SO_RCVBUF)) {
        channel.setOption(StandardSocketOptions.SO_RCVBUF, 64 * 1024);
    }
}
~~~

For the server, open a **ServerSocketChannel** with **StandardProtocolFamily.UNIX** and query **supportedOptions()** on that server channel. Do not use SocketChannel's option list to infer ServerSocketChannel's list.

The buffer size actually applied by the operating system may differ from the requested value due to kernel or implementation limits. If reading back via **getOption()**, treat it as the runtime-returned value, not a guarantee that every OS uses the same buffer size.

## 9. SO_PEERCRED is an extended option, not portable like standard options

JDK 16 added **ExtendedSocketOptions.SO_PEERCRED** in the **jdk.net** module. This option returns a **UnixDomainPrincipal**, representing the peer's user and group credentials at connect or accept time.

This is an extended and platform-dependent option:

- On Unix-like systems, implementations may provide peer credential information.
- Do not assume Windows provides the same mechanism or Unix-style user/group data.
- The option is read-only; **setOption()** cannot be used to change credentials.
- Only read it on connected or accepted channels; reading on an unconnected channel can throw SocketException.
- Check **supportedOptions()** before calling **getOption()**.

Example checking capability on an accepted channel:

~~~java
import java.net.SocketOption;
import java.nio.channels.SocketChannel;
import jdk.net.ExtendedSocketOptions;
import jdk.net.UnixDomainPrincipal;

SocketOption<UnixDomainPrincipal> peerCred =
    ExtendedSocketOptions.SO_PEERCRED;

if (acceptedChannel.supportedOptions().contains(peerCred)) {
    UnixDomainPrincipal peer = acceptedChannel.getOption(peerCred);
    System.out.println(peer.user().getName());
    System.out.println(peer.group().getName());
}
~~~

In projects using module descriptors, declare a dependency on the **jdk.net** module. Do not make mandatory authentication logic depend on SO_PEERCRED if the application needs to run on Windows. Design an application authentication mechanism that works across all target platforms.

## 10. Verify support on the target runtime

Compiling successfully only confirms the API exists in the compile-time JDK. It does not prove the deployment OS and runtime can open, bind, and connect Unix-domain sockets.

You can check protocol family open capability:

~~~java
import java.net.StandardProtocolFamily;
import java.nio.channels.ServerSocketChannel;

try (ServerSocketChannel server =
         ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    System.out.println("UNIX family is available");
    System.out.println(server.supportedOptions());
}
~~~

If the runtime does not support the protocol family, opening can throw **UnsupportedOperationException**. If you encounter **IOException**, inspect the cause returned by the OS or provider.

To verify end-to-end, run a smoke test on the actual deployment machine:

1. Create a short pathname in the configured directory.
2. Open a ServerSocketChannel with the UNIX family and bind.
3. Open a UNIX SocketChannel from a client and connect.
4. Send a small payload and read it back on the server side.
5. Close channels and clean up the test-created socket file.
6. Re-run the test under the exact production user/service account.

The test must run with the exact same JDK distribution, OS build, user identity, and filesystem mounts as the real service. A test run in a terminal with administrator/root privileges does not prove the service account has the same permissions.

## 11. Differences when running in containers and WSL

Unix-domain sockets can be used to communicate between two containers if both see the pathname through a shared volume. Simply having the same path string in two containers is not enough; they must map to the same socket file and have appropriate access permissions.

On Linux, consider mount namespaces, user namespaces, owner/group, and directory/socket modes. If containers run with different UIDs/GIDs, access permissions may differ from testing on the host.

On Windows, verify volumes, ACLs, and the actual Windows runtime. With WSL, distinguish a JVM running in the Linux environment from a JVM running natively on Windows. The two processes may use different filesystem namespaces and permission mechanisms; do not assume identical pathnames mean they automatically see the same endpoint.

If IPC across Windows-native and WSL environments is needed, verify compatibility of the exact Windows, WSL, and JDK versions with an integration test. When no shared filesystem endpoint is supported, choose another suitable transport.

## 12. Cross-platform option selection and configuration workflow

1. Identify the OS build, architecture, JDK version, and JDK vendor.
2. Open a UNIX channel in a startup probe to confirm the protocol family is supported.
3. Choose a short, absolute pathname taken from OS-specific configuration.
4. Prepare the socket directory with appropriate Linux permissions or Windows ACLs.
5. Query **supportedOptions()** on the exact channel type.
6. Configure only options present in the supported set.
7. Use **SO_PEERCRED** only if the runtime reports support and the application has an appropriate authentication fallback.
8. Run a bind/connect/read/write smoke test under the service account.
9. Log OS version, JDK version, pathname, and required capabilities; avoid logging sensitive peer information.
10. Re-test when upgrading the JDK or changing the Windows build/Linux distribution.

Do not build a rigid configuration table based solely on OS name and assume every Windows machine or every Linux distribution is identical. **supportedOptions()** and smoke tests reveal the actual capabilities of a specific runtime.

## 13. Summary table for Windows and Linux

| Topic | Linux | Windows |
| --- | --- | --- |
| AF_UNIX | Long-standing support on modern Linux | Supported on modern Windows; JDK 16 has specific build thresholds and exceptions |
| Path | Typically **/run/...** or configured directory | Typically **C:/ProgramData/...** or configured directory |
| Filesystem permissions | POSIX owner/group/mode and ACLs depending on system | Windows ACLs |
| Abstract namespace | Supported by kernel, but not a portable pathname address in the Java API | No equivalent Linux abstract namespace semantics |
| Peer credentials | Can be queried via extended option if JDK/provider supports it | Do not assume Unix-style SO_PEERCRED exists |
| Standard socket options | By channel type in Java API; providers may have extended options | Same Java contract by channel type; actual capabilities must be checked |
| Path length | Kernel/platform-dependent limit | Windows/JDK implementation-dependent limit |
| Temporary directory on bind(null) | Prefers jdk.net.unixdomain.tmpdir then java.io.tmpdir | Also checks TEMP before java.io.tmpdir |
| Operational tools | chmod, chown, ACLs, and Linux tools | ACLs, PowerShell, and Windows tools |

## 14. Conclusion

Java 16 brings Unix-domain sockets into the NIO API on Linux, macOS, and modern Windows. However, JDK 16's Windows support history has a notable exception: Windows Server 2019 had the feature disabled in the initial JDK 16 release; the issue was noted as resolved in JDK 17. When deploying, verify both the OS build and JDK build rather than just checking that code compiles.

The standard socket option set is determined by channel type. UDS ServerSocketChannel supports SO_RCVBUF; JDK 16 UDS SocketChannel supports SO_SNDBUF and SO_RCVBUF, while JDK 17+ documentation also lists SO_LINGER. SO_PEERCRED is an extended, platform-dependent option and should not be used as a portable authentication mechanism for Windows.

Use short pathnames, configure permissions using POSIX on Linux or ACLs on Windows, inspect **supportedOptions()**, and run smoke tests with the exact runtime and service account. These steps help maintain a single Java codebase while still respecting real operating system differences.

## References

- [JEP 380: Unix-Domain Socket Channels](https://openjdk.org/jeps/380)
- [Inside Java: JEP 380 — Unix domain socket channels](https://inside.java/2021/02/03/jep380-unix-domain-sockets-channels/)
- [JDK 16 Release Notes — Incomplete Support for Unix Domain Sockets in Windows 2019 Server](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [SocketChannel — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [ServerSocketChannel — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/ServerSocketChannel.html)
- [SocketChannel — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [SocketChannel — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [ExtendedSocketOptions — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/jdk.net/jdk/net/ExtendedSocketOptions.html)
- [Networking System Properties — Java SE 16](https://docs.oracle.com/en/java/javase/16/core/networking-properties.html)
