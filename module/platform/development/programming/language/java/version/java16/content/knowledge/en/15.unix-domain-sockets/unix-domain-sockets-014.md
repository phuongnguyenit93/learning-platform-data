# Socket Options via supportedOptions and Limitations of Legacy Socket Adapters

Unix-domain sockets in Java 16 are used through NIO channels such as `SocketChannel` and `ServerSocketChannel`, combined with `StandardProtocolFamily.UNIX` and `UnixDomainSocketAddress`. When you need to configure socket options, query the specific channel in use via `supportedOptions()` before calling `setOption()` or `getOption()`.

This is important because a standard socket option is not necessarily supported on every socket type, operating system, or channel provider. A Unix-domain socket is local communication, not a TCP connection; options tied to TCP do not naturally apply to it. Moreover, the legacy adapters `java.net.Socket` and `java.net.ServerSocket` cannot represent Unix-domain sockets. Work directly with NIO channels.

Java 16 added Unix-domain sockets to NIO; `NetworkChannel.supportedOptions()`, `getOption()`, and `setOption()` are pre-existing NIO APIs. This lesson focuses on applying them portably to Unix-domain channels.

## 1. Context of Unix-Domain Sockets in Java

Java 16 added Unix-domain socket support to NIO:

- `UnixDomainSocketAddress` represents a local socket address.
- `StandardProtocolFamily.UNIX` selects the Unix-domain protocol family.
- `SocketChannel` creates client-side connections.
- `ServerSocketChannel` binds an address and accepts connections.

Example creating an address and opening a channel:

```java
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.file.Path;

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(Path.of("/tmp/orders.sock"));

try (ServerSocketChannel server =
         ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
    server.bind(address);
    try (var accepted = server.accept()) {
        // Read and write via the accepted SocketChannel.
    }
}
```

A client connects from a separate thread or process:

```java
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(Path.of("/tmp/orders.sock"));

try (SocketChannel client =
         SocketChannel.open(StandardProtocolFamily.UNIX)) {
    client.connect(address);
    // Read and write via the channel.
}
```

The socket path must suit the operating system, filesystem permissions, and server lifecycle.

Despite the interface name `NetworkChannel`, NIO's option-configuration APIs are still used for these channels. The interface name does not turn a Unix-domain socket into a TCP/IP socket.

## 2. What Is a Socket Option?

A socket option is a parameter for configuring or querying a socket property. For instance, Java has standard options such as:

- `SO_RCVBUF`: receive buffer size.
- `SO_SNDBUF`: send buffer size.
- `SO_KEEPALIVE`: TCP-style connection keep-alive mechanism.
- `TCP_NODELAY`: controls TCP's Nagle algorithm.
- `SO_LINGER`: close behavior when unsent data remains, per the semantics of socket types supporting that option.
- `SO_REUSEADDR`: address reuse rules in cases supported by the operating system.

Standard constants live in `StandardSocketOptions`. They are shared option identifiers for Java APIs; the existence of a constant does not mean every channel supports that option.

For Unix-domain sockets, be especially careful with options carrying TCP/IP semantics. For instance, `TCP_NODELAY` only makes sense for TCP. Never attempt to set this option on a Unix-domain channel just because it exists in `StandardSocketOptions`.

## 3. supportedOptions() Reports What the Current Channel Supports

`NetworkChannel` defines the method:

```java
Set<SocketOption<?>> supportedOptions()
```

The method returns the set of options supported by the channel. Both `SocketChannel` and `ServerSocketChannel` support this method.

Example listing options advertised by a Unix-domain server channel:

```java
import java.net.StandardProtocolFamily;
import java.net.SocketOption;
import java.nio.channels.ServerSocketChannel;
import java.util.Set;

try (ServerSocketChannel server =
         ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    Set<SocketOption<?>> options = server.supportedOptions();

    options.stream()
        .map(SocketOption::name)
        .sorted()
        .forEach(System.out::println);
}
```

The result depends on the JDK, operating system, and running channel provider. Never write code assuming the option set is identical on every machine.

Some rules:

- Call `supportedOptions()` on the exact channel to be configured.
- Client channels and server channels may advertise different option sets.
- Call `getOption` or `setOption` only after verifying the option is in the supported set.
- Do not hardcode an option list inferred from one OS and apply it to every environment.

## 4. supportedOptions Is Not the Peer's Option List

The returned set of options describes the capabilities of the local channel created by the JDK/provider. It is not a negotiation protocol with the process at the other end.

For example, if the client channel supports `SO_RCVBUF`, that means the client can query or configure its local receive buffer. It does not prove the server supports the same option or uses the same buffer size.

With Unix-domain sockets, both ends usually live on the same machine, yet each channel maintains its own state and configuration. If the application requires a setting on both sides, each process must configure and verify its own side.

Do not infer any of the following from `supportedOptions()`:

- Whether the peer supports a particular option.
- Filesystem permissions on the socket path.
- Identity or privileges of the peer.
- The actual buffer size ultimately applied by the OS.
- Connection throughput or latency.

These are separate concerns requiring appropriate APIs or OS mechanisms.

## 5. Checking Before Calling setOption

`NetworkChannel.setOption(option, value)` sets an option's value on the channel. The safe pattern is to check the option first:

```java
import java.io.IOException;
import java.net.SocketOption;
import java.nio.channels.NetworkChannel;

static <T> boolean setIfSupported(
        NetworkChannel channel,
        SocketOption<T> option,
        T value) throws IOException {

    if (!channel.supportedOptions().contains(option)) {
        return false;
    }

    channel.setOption(option, value);
    return true;
}
```

The method returns `true` when the option is advertised as supported and setting it succeeded. It returns `false` if the channel does not support that option.

This works when the option is optional and the application has a fallback default. If the option is mandatory for the application, fail clearly rather than silently ignoring it:

```java
import java.io.IOException;
import java.net.SocketOption;
import java.nio.channels.NetworkChannel;

static <T> void requireAndSet(
        NetworkChannel channel,
        SocketOption<T> option,
        T value) throws IOException {

    if (!channel.supportedOptions().contains(option)) {
        throw new UnsupportedOperationException(
            "Socket option is required but unsupported: " + option.name()
        );
    }

    channel.setOption(option, value);
}
```

Do not catch `UnsupportedOperationException` and ignore every case. Decide upfront which options are optional and which are mandatory for correct behavior.

## 6. Example Configuring SO_RCVBUF When Supported

`SO_RCVBUF` is the receive buffer size option. You can try setting the desired size if the channel advertises support:

```java
import java.io.IOException;
import java.net.StandardSocketOptions;
import java.nio.channels.NetworkChannel;

static void configureReceiveBuffer(NetworkChannel channel)
        throws IOException {

    if (channel.supportedOptions()
            .contains(StandardSocketOptions.SO_RCVBUF)) {

        channel.setOption(
            StandardSocketOptions.SO_RCVBUF,
            64 * 1024
        );

        Integer effectiveSize =
            channel.getOption(StandardSocketOptions.SO_RCVBUF);

        System.out.println("Receive buffer: " + effectiveSize);
    } else {
        System.out.println("SO_RCVBUF is not supported by this channel");
    }
}
```

The requested value is 64 KiB in the example. The queried value may differ because the OS or provider may enforce its own limits and rules.

Therefore, if buffer size is a performance requirement, read the value back after configuring and measure the actual workload. Never assume `setOption` guarantees the OS applies the exact number passed in.

The same helper can be used for `SO_SNDBUF` if the channel supports it:

```java
if (channel.supportedOptions()
        .contains(StandardSocketOptions.SO_SNDBUF)) {
    channel.setOption(StandardSocketOptions.SO_SNDBUF, 64 * 1024);
}
```

Do not treat this example as a guarantee that every Unix-domain socket provider supports both buffer options.

## 7. Configuring Options for SocketChannel and ServerSocketChannel

Check options on the specific channel type being configured. For example:

```java
import java.net.StandardProtocolFamily;
import java.net.StandardSocketOptions;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(Path.of("/tmp/orders.sock"));

try (ServerSocketChannel server =
         ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    if (server.supportedOptions()
            .contains(StandardSocketOptions.SO_RCVBUF)) {
        server.setOption(StandardSocketOptions.SO_RCVBUF, 32 * 1024);
    }

    server.bind(address);
    try (SocketChannel accepted = server.accept()) {
        // Handle the accepted connection.
    }
}
```

On the client side, run the following separately in another process or thread:

```java
import java.net.StandardProtocolFamily;
import java.net.StandardSocketOptions;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(Path.of("/tmp/orders.sock"));

try (SocketChannel client =
         SocketChannel.open(StandardProtocolFamily.UNIX)) {

    if (client.supportedOptions()
            .contains(StandardSocketOptions.SO_RCVBUF)) {
        client.setOption(StandardSocketOptions.SO_RCVBUF, 32 * 1024);
    }

    client.connect(address);
    // Communicate via client channel.
}
```

Both sides inspect options independently. Never take the server's option set and reuse it for the client.

In a real application, the server binds and accepts while the client connects to the address the server is listening on. Option configuration is independent of data handling logic after connection.

## 8. Do Not Assume All StandardSocketOptions Apply to Unix-Domain Sockets

`StandardSocketOptions` contains options serving multiple socket types. Some are tied to TCP/IP, while others can have broader meaning depending on socket type and provider.

For example:

| Option | General meaning | Note for Unix-domain sockets |
|---|---|---|
| `SO_RCVBUF` | Receive buffer | Use only if the channel advertises support |
| `SO_SNDBUF` | Send buffer | Use only if the channel advertises support |
| `SO_KEEPALIVE` | TCP keep-alive | Does not implicitly apply to Unix-domain |
| `TCP_NODELAY` | Disable TCP Nagle | Has no TCP semantics on Unix-domain |
| `SO_REUSEADDR` | Address reuse rules | Do not infer filesystem address semantics |
| `SO_LINGER` | Close behavior with unsent data | Use only per provider support and semantics |

This table describes general intent, not a guaranteed support list. The set returned by `supportedOptions()` is the authority for whether a specific channel accepts an option.

In particular, `SO_REUSEADDR` does not replace Unix-domain socket pathname management rules. A socket path is a filesystem resource; pathname creation, deletion, and access permissions must be managed separately.

## 9. getOption Also Requires Support Checks

`getOption(option)` queries the current value. If the option is unsupported, calling it can throw `UnsupportedOperationException`. Therefore, check first:

```java
import java.io.IOException;
import java.net.StandardSocketOptions;
import java.nio.channels.NetworkChannel;

static void printReceiveBuffer(NetworkChannel channel)
        throws IOException {

    if (channel.supportedOptions()
            .contains(StandardSocketOptions.SO_RCVBUF)) {

        int receiveBuffer =
            channel.getOption(StandardSocketOptions.SO_RCVBUF);

        System.out.println(receiveBuffer);
    } else {
        System.out.println("Receive buffer option unavailable");
    }
}
```

`getOption` returns the data type matching the option. `SO_RCVBUF` and `SO_SNDBUF` use `Integer`; other options may use `Boolean` or other types defined by `SocketOption<T>`.

Do not convert all option values into strings and parse them back for configuration. Preserve the option's generic type so the compiler validates value types.

## 10. Distinguishing Unsupported Options from Invalid Values

These two errors indicate two distinct issues:

- Option not supported by the channel: `UnsupportedOperationException`.
- Option supported yet value invalid: typically `IllegalArgumentException`.

Additionally, the operation can encounter `IOException` if the OS cannot fulfill the request. If the channel is already closed, operations can throw `ClosedChannelException`, a subclass of `IOException`.

Example of a helper handling only the unsupported option case:

```java
if (channel.supportedOptions().contains(option)) {
    channel.setOption(option, value);
} else {
    // Apply default or report error per application policy.
}
```

Do not use a broad catch block that treats every configuration failure as "option unsupported." Out-of-range values, closed channels, and I/O errors must be handled according to their specific causes.

## 11. Limitations of Legacy Socket Adapters

NIO channels provide adapter methods such as `SocketChannel.socket()` and `ServerSocketChannel.socket()` to access the `java.net.Socket` or `java.net.ServerSocket` API for corresponding Internet sockets.

A Unix-domain socket is not an Internet protocol socket. Thus, for channels of family `StandardProtocolFamily.UNIX`, you cannot use these legacy adapters to obtain an equivalent `Socket` or `ServerSocket` object. Calling `socket()` throws `UnsupportedOperationException`.

Inappropriate example:

```java
import java.net.StandardProtocolFamily;
import java.nio.channels.SocketChannel;

try (SocketChannel channel =
         SocketChannel.open(StandardProtocolFamily.UNIX)) {

    channel.socket().setKeepAlive(true);
    // UnsupportedOperationException:
    // Unix-domain channels have no Internet Socket adapter.
}
```

Similarly, do not call `server.socket()` to get a `ServerSocket` for a Unix-domain server channel.

This is an API model boundary: legacy `java.net.Socket` and `java.net.ServerSocket` were designed for Internet sockets, whereas Unix-domain sockets use local `UnixDomainSocketAddress` addresses.

## 12. Use the NIO Channel API Instead of Adapters

For Unix-domain sockets, perform operations directly on channels:

| Need | Suitable API |
|---|---|
| Open client | `SocketChannel.open(StandardProtocolFamily.UNIX)` |
| Open server | `ServerSocketChannel.open(StandardProtocolFamily.UNIX)` |
| Connect | `SocketChannel.connect(UnixDomainSocketAddress)` |
| Bind server | `ServerSocketChannel.bind(UnixDomainSocketAddress)` |
| Accept connection | `ServerSocketChannel.accept()` |
| List options | `NetworkChannel.supportedOptions()` |
| Read option | `NetworkChannel.getOption(option)` |
| Set option | `NetworkChannel.setOption(option, value)` |
| Read data | `SocketChannel.read(ByteBuffer)` |
| Write data | `SocketChannel.write(ByteBuffer)` |

Do not call the `socket()` adapter to invoke methods like `setSoTimeout`, `setKeepAlive`, or `setTcpNoDelay`. Determine which options genuinely make sense for the channel type, verify support, and use the corresponding NIO APIs.

If a library accepts only `Socket` or `ServerSocket` without supporting NIO channels or Unix-domain sockets, you cannot automatically convert a Unix-domain channel into a compatible adapter. Choose an integration that supports Unix-domain sockets or adjust the application's API boundary.

## 13. Socket Options Do Not Replace Filesystem Permissions

A Unix-domain socket is typically bound to a pathname in the filesystem. The ability to bind or connect can depend on:

- Whether the directory containing the socket exists.
- Permissions to create files in that directory.
- The client process's access rights to the pathname.
- Stale sockets left over from a previous run.
- Ownership and OS security policies.

`supportedOptions()` does not check any of these conditions. A channel may support every option yet still fail to bind or connect because of filesystem permissions or pathname issues.

Similarly, `SO_RCVBUF` and `SO_SNDBUF` do not control who is allowed to connect to the socket. Manage filesystem permissions and socket path lifecycles as a separate part of deployment configuration.

## 14. Writing Portable Code

Portable programs do not assume all operating systems share the exact same set of options. Divide options into two groups:

- **Required:** if unsupported, the application cannot meet its requirements; fail fast with a clear message.
- **Optional:** if unsupported, use defaults or skip intentionally.

Example:

```java
import java.io.IOException;
import java.net.StandardSocketOptions;
import java.nio.channels.NetworkChannel;

static void configureChannel(NetworkChannel channel)
        throws IOException {

    if (!channel.supportedOptions()
            .contains(StandardSocketOptions.SO_RCVBUF)) {
        // Optional tuning option; use the OS default.
        return;
    }

    channel.setOption(StandardSocketOptions.SO_RCVBUF, 64 * 1024);

    int actual = channel.getOption(StandardSocketOptions.SO_RCVBUF);
    System.out.println("Effective receive buffer = " + actual);
}
```

Do not write tests requiring the option set to equal an exact hardcoded list on every platform. Instead, verify that the application handles both cases cleanly: when the option is supported and when it is unsupported.

If the application has specific deployment requirements, test on the actual operating system and JDK that will run in production.

## 15. Common Mistakes

**Calling setOption without checking supportedOptions.** A standard option may not be supported on Unix-domain channels. Check on the specific channel before setting.

**Assuming StandardSocketOptions means every socket supports them.** This is a set of standard option identifiers, not a guarantee of support across all transports.

**Using TCP_NODELAY for Unix-domain sockets.** This option is meaningful for TCP. Do not apply it as a blanket optimization for every socket type.

**Calling socket().setSoTimeout() on Unix-domain channels.** Legacy Socket adapters cannot represent Unix-domain sockets. Use NIO channels and a timeout mechanism matching your I/O model.

**Using the server's option set to configure the client.** Each channel can advertise different capabilities. Check each channel separately.

**Assuming local channel options reveal what the peer supports.** supportedOptions describes only the local channel, not a peer negotiation mechanism.

**Treating a successful setOption as a guarantee that the effective value equals the requested value.** The OS may adjust it. Read back with getOption when you need the active value.

**Using SO_REUSEADDR to handle leftover socket pathnames.** This option does not replace socket file management and filesystem permissions.

**Catching all exceptions and ignoring them.** Distinguish unsupported options, invalid values, closed channels, and I/O errors so the application reacts appropriately.

**Attempting to convert a Unix-domain channel into java.net.Socket.** Legacy adapters are solely for Internet protocol sockets; stay on the NIO channel API.

## 16. Key Takeaways

- Unix-domain sockets in Java 16 use `SocketChannel` and `ServerSocketChannel` with `StandardProtocolFamily.UNIX`.
- Both channels expose `supportedOptions()`, `getOption()`, and `setOption()` via the NIO API.
- `supportedOptions()` returns the options supported by the current channel; do not assume identical lists across platforms.
- Check an option before calling `getOption()` or `setOption()`.
- Distinguish optional options from required options to decide whether to skip or fail fast.
- `StandardSocketOptions` contains options for many socket types; not all are appropriate for Unix-domain sockets.
- A local channel's option set does not reveal the peer's configuration or capabilities.
- Set values may be adjusted by the OS; read them back via `getOption()` when needed.
- `SocketChannel.socket()` and `ServerSocketChannel.socket()` do not provide Internet socket adapters for Unix-domain channels; calling them can throw `UnsupportedOperationException`.
- Use NIO channels directly for connect, bind, accept, read, write, and option configuration.
- Socket options do not replace filesystem permissions or Unix-domain socket pathname management.

When configuring Unix-domain sockets, treat `supportedOptions()` as the source of truth for the running channel. Check before setting or reading options, separate TCP options from those usable with Unix-domain sockets, and keep all operations on the NIO channel API rather than relying on legacy `Socket` adapters.

## References

- [JEP 380 – Unix-Domain Socket Channels](https://openjdk.org/jeps/380) — Unix-domain socket support added in Java 16.
- [Java SE 16 API – NetworkChannel](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/NetworkChannel.html) — `supportedOptions()`, `getOption()`, and `setOption()`.
- [Java SE 16 API – SocketChannel](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SocketChannel.html) — client channel and `socket()` adapter limitations.
- [Java SE 16 API – ServerSocketChannel](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/ServerSocketChannel.html) — server channel and `socket()` adapter limitations.
- [Java SE 16 API – StandardSocketOptions](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/net/StandardSocketOptions.html) — standard socket options and value types.
- [Java SE 16 API – UnixDomainSocketAddress](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/net/UnixDomainSocketAddress.html) — Unix-domain socket address.
