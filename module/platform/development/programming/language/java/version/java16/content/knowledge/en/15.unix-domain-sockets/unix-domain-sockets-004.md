# UnixDomainSocketAddress.of with Path or String

**UnixDomainSocketAddress** is the address type used for Unix-domain sockets, added in Java 16 alongside support for Unix-domain socket channels. This address encapsulates a file-system path that the server uses to bind and the client uses to connect. The two factory methods **of(Path)** and **of(String)** create the same kind of address, differing in how the input is represented and which errors may arise.

Use **of(Path)** when the program is already working with **Path**, needs to combine a directory and socket filename, or wants to normalize the path before creating the address. Use **of(String)** when the path comes from string-based configuration. Both only create an address object; they do not create the socket file itself, open a channel, or verify that a server exists.

## 1. What Does UnixDomainSocketAddress Represent?

Unix-domain sockets support communication between processes on the same host. Unlike TCP sockets, which are typically identified by an IP address and port, a Unix-domain socket is identified by a filesystem pathname.

For example, an application might use the socket path:

~~~text
/run/order-service/orders.sock
~~~

The server binds the socket to this path. The client uses the same path to connect to the server. The path must be resolved within the filesystem of the machine running both processes.

In Java, the address type is:

~~~java
java.net.UnixDomainSocketAddress
~~~

This is a subclass of **SocketAddress**, introduced in Java 16. It provides:

- **of(String pathname):** creates an address from a path string.
- **of(Path path):** creates an address from a Path.
- **getPath():** retrieves the Path encapsulated by the address.
- **equals()** and **hashCode():** compares addresses based on the path.
- **toString():** returns the string representation of the path.

**UnixDomainSocketAddress** only describes an address. To actually communicate, you still need a **ServerSocketChannel** or **SocketChannel** opened with the **UNIX** protocol family.

## 2. Creating an Address with of(String)

The simplest way is passing the path directly as a string:

~~~java
import java.net.UnixDomainSocketAddress;

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of("/run/order-service/orders.sock");
~~~

The string is converted to a **Path** using the JVM's default filesystem. The API throws:

- **NullPointerException** if pathname is null.
- **InvalidPathException** if the string cannot be converted into a valid Path according to the default filesystem.

**of(String)** is suitable when the path is read from a configuration file or environment variable:

~~~java
String configuredPath = System.getenv("ORDER_SOCKET_PATH");

if (configuredPath == null || configuredPath.isBlank()) {
    throw new IllegalStateException("ORDER_SOCKET_PATH is required");
}

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(configuredPath);
~~~

Checking for a blank configuration in this example is an application policy. The API itself allows an empty pathname, so do not confuse an application configuration rule with a mandatory precondition of the factory method.

Do not build path strings by manually concatenating slashes or backslashes. If you need to join components, use **Path** so the default filesystem handles separators and path rules.

## 3. Creating an Address with of(Path)

When you already have a **Path**, pass that object directly:

~~~java
import java.net.UnixDomainSocketAddress;
import java.nio.file.Path;

Path socketPath =
    Path.of("/run/order-service", "orders.sock");

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(socketPath);
~~~

**Path.of(...)** is the modern way to create a Path since Java 11. The multi-part form lets you join a directory and filename without manually handling separators.

Using **of(Path)** is helpful when the application needs to process the path beforehand:

~~~java
Path socketPath = Path.of(
    System.getProperty("user.dir"),
    "run",
    "orders.sock"
);

Path normalizedPath = socketPath.toAbsolutePath().normalize();

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(normalizedPath);
~~~

In the example:

- **toAbsolutePath()** converts a relative path to an absolute path based on the current working directory.
- **normalize()** removes redundant name elements according to filesystem rules, such as single dots and certain name-with-double-dot pairs.
- **of(Path)** wraps the prepared path into a socket address.

**normalize()** is a syntactic path operation; it does not access the filesystem and does not verify whether a file or directory exists. **toAbsolutePath()** also does not create directories. If the application needs the parent directory, create and check the directory separately before binding.

### Path Filesystem Requirement

The **Path** passed to **of(Path)** must belong to the **system-default file system**. If the path comes from another filesystem provider, such as a ZIP filesystem, the factory method throws **IllegalArgumentException**.

For example, you cannot take a path from a ZIP filesystem and pass it directly into a Unix socket address:

~~~java
// A Path from another filesystem provider is not suitable
// UnixDomainSocketAddress.of(pathInsideZip);
~~~

The reason is that Unix-domain sockets are tied to the operating system's filesystem, not a virtual path inside a custom provider.

If the path is created with **Path.of(...)** or **FileSystems.getDefault().getPath(...)**, it belongs to the default filesystem and satisfies this requirement.

## 4. Comparing the Two Overloads

| Criterion | of(String) | of(Path) |
| --- | --- | --- |
| Input | Pathname string | Path object |
| Path conversion | Factory converts string to Path | Uses existing path |
| Null check | NullPointerException | NullPointerException |
| Specific error | InvalidPathException if the string is invalid | IllegalArgumentException if Path is not from the default filesystem |
| Suitable when | Reading path from config or string input | Joining, normalizing, and managing paths with NIO |
| Creates socket file | No | No |
| Connects or binds | No | No |

Both overloads create the exact same type of **UnixDomainSocketAddress**. Choose the overload based on the data type the program already holds, not because one overload creates a different kind of socket or has different communication performance.

Example with the same path:

~~~java
Path path = Path.of("/run/order-service/orders.sock");

UnixDomainSocketAddress fromPath =
    UnixDomainSocketAddress.of(path);

UnixDomainSocketAddress fromString =
    UnixDomainSocketAddress.of(path.toString());

System.out.println(fromPath.equals(fromString)); // true
~~~

Two addresses are equal when the paths they wrap are equal according to **Path.equals()**. This is a path comparison, not a check for whether two names actually point to the same filesystem object after resolving symbolic links.

## 5. Relative and Absolute Paths

Both overloads can create an address from a relative path. However, for long-running services, relative paths are error-prone because they depend on the process's working directory.

For example:

~~~java
UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of("run/orders.sock");
~~~

If the server and client are launched from two different working directories, the same string may be interpreted as two different locations. Connections will not reach the socket file bound by the server.

For service configuration, it is usually best to use an absolute path or construct an absolute path from a well-defined configured directory:

~~~java
Path socketPath = Path.of(
    System.getProperty("user.dir"),
    "run",
    "orders.sock"
).toAbsolutePath().normalize();

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(socketPath);
~~~

Remember that **user.dir** reflects the process's working directory. If the execution environment changes the working directory, the result can change too. In production, configure the socket directory explicitly instead of relying on an arbitrary launch location.

Do not call **toRealPath()** merely to build an address for an unbound socket: that method requires the path to exist. For a socket file that will be created upon binding, prepare the parent directory and use **toAbsolutePath().normalize()** if needed.

## 6. Empty Path and Unnamed Addresses

The API allows an empty pathname:

~~~java
UnixDomainSocketAddress unnamed =
    UnixDomainSocketAddress.of("");
~~~

A **UnixDomainSocketAddress** with an empty path represents an unnamed address. This is not a standard socket filename for server and client to configure and connect to.

In the channel API, a client socket bound implicitly during connect can have an unnamed local address. For a server, calling **bind(null)** asks the system to automatically assign a socket address; you can retrieve the assigned address via **getLocalAddress()**.

Example:

~~~java
try (var server =
         java.nio.channels.ServerSocketChannel.open(
             java.net.StandardProtocolFamily.UNIX)) {

    server.bind(null);

    UnixDomainSocketAddress assigned =
        (UnixDomainSocketAddress) server.getLocalAddress();

    System.out.println(assigned.getPath());
}
~~~

Automatic address assignment is useful when the application does not need to advertise a fixed pathname. If other clients must connect, the application must communicate the assigned path to clients via an appropriate mechanism.

Do not replace **bind(null)** by passing **UnixDomainSocketAddress.of("")** by default for a server. Use the proper automatic-binding mechanism described in **ServerSocketChannel**.

## 7. Using an Address Created from Path to Bind a Server

The example below creates an address from a **Path** and binds a server channel:

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.file.Path;

public class UnixServer {
    public static void main(String[] args) throws IOException {
        Path socketPath =
            Path.of("/run/order-service/orders.sock");

        UnixDomainSocketAddress address =
            UnixDomainSocketAddress.of(socketPath);

        try (ServerSocketChannel server =
                 ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

            server.bind(address);
            System.out.println("Listening at " + address);

            try (var client = server.accept()) {
                // Read and write data via the client channel.
            }
        }
    }
}
~~~

Main steps:

1. Choose a filesystem path dedicated to the socket.
2. Create a **UnixDomainSocketAddress** from the path.
3. Open a **ServerSocketChannel** with **StandardProtocolFamily.UNIX**.
4. Call **bind(address)** to bind the socket to the pathname.
5. Call **accept()** to receive connections.

The parent directory must exist and the process must have proper permissions to create the socket file. If the path is already in use by another socket or the OS denies the operation, **bind** may fail with **IOException**.

Successfully creating a **UnixDomainSocketAddress** does not guarantee binding will succeed. The factory method does not check filesystem permissions, whether the path is already taken, or platform support.

## 8. Using an Address Created from String to Connect a Client

A client can receive the pathname from configuration and create the address via **of(String)**:

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;

public class UnixClient {
    public static void main(String[] args) throws IOException {
        String socketName = "/run/order-service/orders.sock";

        UnixDomainSocketAddress address =
            UnixDomainSocketAddress.of(socketName);

        try (SocketChannel client =
                 SocketChannel.open(StandardProtocolFamily.UNIX)) {

            client.connect(address);

            // Send and receive data via the client channel.
        }
    }
}
~~~

**SocketChannel** must be opened with the **UNIX** protocol family to work with Unix-domain sockets. **connect(address)** establishes a connection to the socket server listening at that path.

If the pathname has no corresponding socket server, the path is wrong, or access permissions are insufficient, connecting may throw **IOException**. The factory method only checks conversion of the string to a path, not whether a server is listening.

You can use **SocketChannel.open(address)** to open a channel and connect directly to the address. When passing a **UnixDomainSocketAddress**, the API uses the **UNIX** protocol family. Explicitly opening the channel as in the example above makes it clear to readers which socket type is being used.

## 9. Retrieving Path and Comparing Addresses

After creating an address, use **getPath()** to retrieve the encapsulated path:

~~~java
Path path = Path.of("/run/order-service/orders.sock");

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(path);

Path storedPath = address.getPath();

System.out.println(storedPath);
System.out.println(address);
~~~

**getPath()** returns the address's path. **toString()** returns the string representation of the path; if the address is unnamed, the string may be empty.

Two addresses can be compared:

~~~java
UnixDomainSocketAddress first =
    UnixDomainSocketAddress.of("/run/order-service/orders.sock");

UnixDomainSocketAddress second =
    UnixDomainSocketAddress.of(
        Path.of("/run/order-service", "orders.sock")
    );

if (first.equals(second)) {
    System.out.println("Same path representation");
}
~~~

**equals()** compares the path field. Do not use this comparison to check whether a socket server exists, is bound, or can be connected to. To verify connection status, you must perform the corresponding channel operations.

## 10. Length Limits and Socket File Lifecycle

Unix-domain socket pathname length is limited by the operating system and implementation. The limit is typically around 100 bytes, though it varies across platforms. This limit is checked when the channel binds, not when calling **UnixDomainSocketAddress.of(...)**.

Because the limit is measured in bytes and is system-dependent, do not assume a fixed character count is valid on every platform. Shorter paths are easier to deploy across different environments.

When a server binds to a Unix-domain socket pathname, the OS creates a corresponding socket file. This file persists after the channel closes; before re-binding the same name, the old socket file must be deleted.

Example cleanup after the server has stopped:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

Path socketPath = Path.of("/run/order-service/orders.sock");

// Only delete after confirming the socket belongs to a stopped instance.
Files.deleteIfExists(socketPath);
~~~

Do not delete a pathname currently used by another server. In a real application, cleanup must be tied to socket file ownership and the shutdown procedure. Avoid blindly deleting a configured path that might belong to another process.

## 11. Common Errors When Creating and Using Addresses

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| NullPointerException | Passing null to of(String) or of(Path) | Validate configuration before creating the address |
| InvalidPathException | String is invalid for the default filesystem | Check input path and separators |
| IllegalArgumentException | Path belongs to a non-default filesystem provider | Create Path using the default filesystem |
| Address created successfully, yet bind fails | Parent directory missing, insufficient permissions, path already in use, or path too long | Check filesystem, permissions, stale sockets, and platform limits |
| Client cannot connect | Wrong path, server not yet bound, or insufficient permissions | Verify server, absolute path, and filesystem permissions |
| Re-binding same path fails after server closes | Stale socket file still exists | Delete old socket file once certain the owning instance has stopped |
| Server and client use the same string yet miss each other | Different working directories cause relative path to resolve differently | Use a consistently configured absolute path |
| Platform does not support UNIX protocol family | Provider or OS lacks Unix-domain channel support | Check runtime support and handle UnsupportedOperationException |

## 12. Which Overload Should You Choose?

Use **of(String)** when the input value is inherently a string, such as environment configuration:

~~~java
UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(configuredSocketPath);
~~~

Use **of(Path)** when the program needs to join, inspect, or normalize paths via NIO:

~~~java
Path socketPath = socketDirectory.resolve("orders.sock")
    .toAbsolutePath()
    .normalize();

UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(socketPath);
~~~

In an application where multiple components share one socket, create the **Path** once in the configuration layer, resolve the absolute path, and pass the **UnixDomainSocketAddress** or **Path** to the components that need it. This prevents the server and client from interpreting strings differently.

There is no difference in address type or protocol between the two overloads. The difference lies solely in the input data type and the corresponding validation checks.

## 13. Conclusion

**UnixDomainSocketAddress.of(String)** creates an address from a pathname string, fitting paths from configuration. **UnixDomainSocketAddress.of(Path)** is used when the program already manages paths with NIO and needs to join or normalize paths. Both have existed since Java 16 and create an address object for Unix-domain sockets.

Remember that **of(Path)** accepts only paths belonging to the default filesystem; **of(String)** can throw **InvalidPathException** if the string is invalid. An empty path represents an unnamed address, relative paths depend on the working directory, and length limits are verified only on bind. Creating an address neither creates a socket file nor connects to a server. After creating it, use channels with the **UNIX** protocol family to bind or connect, while managing access permissions and socket file lifecycles.

## References

- [UnixDomainSocketAddress — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/net/UnixDomainSocketAddress.html)
- [UnixDomainSocketAddress — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/UnixDomainSocketAddress.html)
- [JEP 380: Unix-Domain Socket Channels](https://openjdk.org/jeps/380)
- [ServerSocketChannel — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/ServerSocketChannel.html)
- [SocketChannel — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [java.nio.channels — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/package-summary.html)
- [Path — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/file/Path.html)
