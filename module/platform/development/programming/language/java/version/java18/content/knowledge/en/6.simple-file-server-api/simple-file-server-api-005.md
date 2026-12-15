# `InetSocketAddress`: Choosing Loopback Explicitly and Avoiding Accidental All-Interface Binding

> **Chapter:** SimpleFileServer API  
> **Learning module:** `JAVA_VERSION_JAVA18` — `SimpleFileServer` was added in Java 18 and accepts an `InetSocketAddress`; `InetSocketAddress`/`InetAddress` themselves are foundational APIs from earlier JDKs that remain applicable on modern JDKs.  
> **Goal:** Know how to choose a bind address for `SimpleFileServer.createFileServer(...)`, distinguish loopback from wildcard addresses, understand IPv4/IPv6 implications, and verify the address/port the server actually listens on.

## 1. The bind address determines access scope

When creating an HTTP server, beyond choosing a port, the application must choose the **local IP address** on which the server will listen. Two servers using the same port `8080` but bound to different addresses can have very different access scopes:

- Binding to **loopback**: clients on the same machine (same network namespace) can connect via the loopback interface. Other machines on the network cannot connect directly to this machine's loopback address.
- Binding to **wildcard/any-local**: the server listens on all applicable local network interface addresses of the machine, rather than restricting to one specific address.

This distinction is especially important when using `SimpleFileServer`: the Javadoc states this tool is for **testing, development, and debugging**. If you only want to view files on your development machine, choose loopback explicitly to avoid accidentally exposing the directory to the network.

`InetSocketAddress` represents an **IP address (or hostname) + port** pair. This object is passed to `SimpleFileServer.createFileServer(addr, rootDirectory, outputLevel)`; the server is bound to that address.

## 2. Creating addresses: loopback and wildcard

### 2.1. A surprising constructor: `new InetSocketAddress(port)`

This very short snippet frequently appears in examples:

```java
InetSocketAddress address = new InetSocketAddress(8080);
```

This constructor creates an address with the **wildcard address**. It does **not** mean listen only on `localhost`. When used as a bind address, wildcard allows the server to accept connections on all suitable local network interfaces.

Similarly, the overload taking `InetAddress` when passed `null` also selects wildcard:

```java
InetSocketAddress address =
        new InetSocketAddress((InetAddress) null, 8080);
```

The cast `(InetAddress)` is needed when writing `null` because constructors exist taking `String` and `InetAddress`. Neither example above is an **appropriate choice** if access must be restricted to the local machine.

### 2.2. Choosing loopback explicitly

The `InetAddress.getLoopbackAddress()` API returns a loopback address. According to the Javadoc, this address can be IPv4 `127.0.0.1` or IPv6 `::1`, depending on the environment:

```java
InetAddress loopback = InetAddress.getLoopbackAddress();
InetSocketAddress address = new InetSocketAddress(loopback, 8080);
```

This is a clean choice that does not depend on how the `localhost` hostname resolves between IPv4 and IPv6. If the application needs to pin a specific address family:

```java
// Pin IPv4 loopback:
InetAddress ipv4Loopback = InetAddress.getByName("127.0.0.1");
InetSocketAddress ipv4Address =
        new InetSocketAddress(ipv4Loopback, 8080);

// Pin IPv6 loopback:
InetAddress ipv6Loopback = InetAddress.getByName("::1");
InetSocketAddress ipv6Address =
        new InetSocketAddress(ipv6Loopback, 8080);
```

`getByName` declares `UnknownHostException`; in the snippets above, the strings are IP literals so no DNS query is needed. Using `InetAddress.getLoopbackAddress()` is suitable when you do not need to force the application onto IPv4 or IPv6 specifically.

### 2.3. Quick comparison

| Construction | Address meaning | Expected scope when binding server |
| --- | --- | --- |
| `new InetSocketAddress(8080)` | Wildcard/any-local | All applicable local network interfaces; not restricted to localhost. |
| `new InetSocketAddress((InetAddress) null, 8080)` | Wildcard/any-local | Same as the port-only constructor. |
| `new InetSocketAddress(InetAddress.getLoopbackAddress(), 8080)` | IPv4 or IPv6 loopback | Only clients on the same machine can connect directly via loopback. |
| `new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 8080)` | IPv4 loopback | Listens only on the IPv4 loopback address. |
| `new InetSocketAddress(InetAddress.getByName("::1"), 8080)` | IPv6 loopback | Listens only on the IPv6 loopback address. |
| `new InetSocketAddress("localhost", 8080)` | Hostname to resolve | Usually loopback per machine config, but depends on hostname resolution. |
| `new InetSocketAddress(InetAddress.getLocalHost(), 8080)` | Host address per machine config | May be a LAN IP; not synonymous with loopback. |

**Rule of thumb:** if you want to restrict the server to the development machine, use `InetAddress.getLoopbackAddress()` or an explicitly chosen loopback literal. Never assume the port-only constructor is safe for local-only use.

## 3. How do wildcard and loopback addresses differ?

### Wildcard / any-local

Wildcard is a special address indicating **no specific interface address is specified**. When used as a bind target, it asks the OS to accept connections to the server across applicable local interfaces. Common representations are:

- IPv4: `0.0.0.0`.
- IPv6: `::` (unspecified address).

Do not think of wildcard as an address that remote clients can connect to directly. Clients typically connect to a specific IP of the server machine, such as a LAN IP; wildcard is an instruction for the bind operation.

### Loopback

Loopback is the host's internal network interface:

- IPv4 loopback: `127.0.0.1` (within the `127.0.0.0/8` range).
- IPv6 loopback: `::1`.

Packets sent to loopback return within the local machine's network stack. Other machines cannot use `127.0.0.1` or `::1` to reach a server on your machine; these addresses always refer to whichever machine is sending the request.

```text
Local machine only:

Local client ───────► 127.0.0.1:8080 / [::1]:8080
                           │
                           ▼
                    HTTP server

Wildcard bind:

Local client ───────► loopback IP ───────┐
LAN client ─────────► LAN IP ────────────┼──► HTTP server :8080
Network client ─────► matching IP ───────┘    (if routing/firewall permits)
```

The diagram only illustrates bind scope. Actual reachability also depends on interface configuration, routing, firewalls, network policies, and OS socket settings.

## 4. Java example: SimpleFileServer listening only on loopback

This example uses `InetAddress.getLoopbackAddress()` to avoid accidentally binding wildcard. Port `0` lets the OS pick an available port; after the factory creates the server, `getAddress()` reveals the bound address and actual port. The server still requires calling `start()` explicitly.

Create a `public` directory and place a `hello.txt` file inside it before running. Save the program as `LoopbackFileServer.java`:

```java
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;

import java.io.IOException;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;

public class LoopbackFileServer {
    public static void main(String[] args) throws IOException {
        Path root = Path.of("public").toAbsolutePath().normalize();
        if (!Files.isDirectory(root) || !Files.isReadable(root)) {
            throw new IllegalArgumentException(
                    "public directory does not exist or is not readable: " + root);
        }

        // Explicitly choose loopback, not new InetSocketAddress(port).
        InetAddress loopback = InetAddress.getLoopbackAddress();
        InetSocketAddress address = new InetSocketAddress(loopback, 0);

        HttpServer server = SimpleFileServer.createFileServer(
                address, root, OutputLevel.INFO);

        // Verify the actual address/port the server bound to.
        InetSocketAddress bound = server.getAddress();
        InetAddress boundIp = bound.getAddress();
        if (boundIp == null || !boundIp.isLoopbackAddress()
                || boundIp.isAnyLocalAddress()) {
            throw new IllegalStateException(
                    "Server did not bind to loopback: " + bound);
        }

        server.start();

        // Print syntactically valid URL for IPv4 or IPv6 loopback.
        String host = boundIp.getHostAddress();
        if (boundIp instanceof Inet6Address) {
            host = "[" + host + "]";
        }
        System.out.println("Serving directory: " + root);
        System.out.println("URL: http://" + host + ":" + bound.getPort() + "/");
        System.out.println("Press Enter to stop...");

        try {
            System.in.read();
        } finally {
            server.stop(1);
        }
    }
}
```

Compile and run on JDK 18 or later:

```bash
javac LoopbackFileServer.java
java LoopbackFileServer
```

The program prints a URL, for example:

```text
URL: http://127.0.0.1:54321/
```

Or if the JDK picks IPv6:

```text
URL: http://[0:0:0:0:0:0:0:1]:54321/
```

Use the exact printed URL to test:

```bash
curl -i http://127.0.0.1:54321/hello.txt
curl -I http://127.0.0.1:54321/hello.txt
```

Replace the address and port in the command with the values printed by the program. For IPv6, keep square brackets around the address, e.g. `curl -i "http://[::1]:54321/hello.txt"`. Press Enter in the Java terminal to call `server.stop(1)`.

**Why print the bound address?** `InetAddress.getLoopbackAddress()` can return IPv4 or IPv6. A client attempting to connect to `127.0.0.1` will not reach a socket bound only to `::1` in an environment that does not map the two address families. Using the literal reported by the server avoids confusion between the two families.

## 5. Configuring the address according to your needs

### 5.1. Allow only the current machine

This is the recommended choice for demos, UI testing, or temporarily sharing a development directory:

```java
InetSocketAddress address = new InetSocketAddress(
        InetAddress.getLoopbackAddress(), 8080);
HttpServer server = SimpleFileServer.createFileServer(
        address, root, OutputLevel.INFO);
server.start();
```

If you want consistent IPv4 results, use:

```java
InetSocketAddress address = new InetSocketAddress(
        InetAddress.getByName("127.0.0.1"), 8080);
```

If you want IPv6 loopback only, replace it with `InetAddress.getByName("::1")`. When pinning one address family, clients must connect using the same family and the OS must support the corresponding loopback.

### 5.2. Allow devices on the LAN to connect

If another device on the local network genuinely needs access, bind to a **specific LAN address** of the server machine rather than defaulting to wildcard:

```java
InetAddress lanAddress = InetAddress.getByName("192.168.1.20"); // Example; replace with real IP
InetSocketAddress address = new InetSocketAddress(lanAddress, 8080);
HttpServer server = SimpleFileServer.createFileServer(
        address, root, OutputLevel.INFO);
server.start();
```

`192.168.1.20` is just an example. Determine the IPv4/IPv6 address assigned to the interface you intend to serve on the host; if the address changes via DHCP, update the configuration. The firewall must also allow connections on the chosen port.

Binding to a LAN IP restricts the server to that interface/address, but **any device with a network path to that IP** can attempt to connect if firewall and network policies permit. This does not automatically add authentication or authorization to the file server.

### 5.3. When should wildcard be used?

Use wildcard only when the requirement is genuinely to listen on all suitable interfaces:

```java
// Equivalent wildcard meaning of the port-only constructor:
InetSocketAddress address = new InetSocketAddress(8080);
```

JDK documentation examples for `SimpleFileServer` may use `new InetSocketAddress(8080)` for brevity. That is fine for an example wanting default binding, but learners must understand this is **wildcard**, not loopback. When copying into a local development tool, replace it with a loopback address if network sharing is not needed.

## 6. Common misconceptions

| Code / assumption | Problem | Correct choice |
| --- | --- | --- |
| `new InetSocketAddress(8080)` is assumed to be localhost | The port-only constructor uses the wildcard address. | Pass `InetAddress.getLoopbackAddress()` for local-only access. |
| `new InetSocketAddress((InetAddress) null, 8080)` | `null` is also interpreted as wildcard. | Do not pass null when interface restriction is needed. |
| `InetAddress.getLocalHost()` is treated as loopback | The local host address is often a LAN interface IP or resolved hostname. | Use `getLoopbackAddress()` to get loopback. |
| `localhost` is always IPv4 | The hostname may resolve to IPv4 or IPv6 depending on resolver/machine configuration. | Use `InetAddress.getLoopbackAddress()` or a specific literal; print the actual server address. |
| Bind `0.0.0.0` then use URL `http://0.0.0.0:8080` from a client | Wildcard is a bind directive, not a standard destination address for clients. | Use loopback or a specific interface IP as the target URL. |
| Firewall is enabled so wildcard is fine | A firewall may block some connections, but does not change the scope of addresses the socket binds to. | Choose the right bind address first, then configure firewall rules as needed. |
| Binding loopback means nobody else can connect | Other processes/users on the same host can still connect to a loopback service. | Limit served data; add authentication if the app needs protection even from local access. |

### Checking the address before start

`InetAddress` provides useful inspection methods:

```java
InetAddress ip = address.getAddress();
System.out.println("Address = " + ip.getHostAddress());
System.out.println("Loopback = " + ip.isLoopbackAddress());
System.out.println("Wildcard = " + ip.isAnyLocalAddress());
```

For a local-only setup, expect `isLoopbackAddress()` to be `true` and `isAnyLocalAddress()` to be `false`. You can re-verify after the factory binds:

```java
InetSocketAddress bound = server.getAddress();
InetAddress actual = bound.getAddress();
if (actual == null || !actual.isLoopbackAddress()
        || actual.isAnyLocalAddress()) {
    throw new IllegalStateException("Unexpected bind address: " + bound);
}
```

This check catches misconfigurations early. It does not replace choosing the right address from the start, nor does it replace firewall checks or content access controls.

## 7. Containers and virtual machines

Loopback is always tied to the **network namespace/host running the process**:

- If Java runs directly on a laptop, `127.0.0.1` is the laptop's loopback.
- If Java runs inside a Docker container with its own network namespace, `127.0.0.1` is the **container's** loopback, not the host's loopback address.
- If Java runs inside a virtual machine, loopback is the loopback inside that VM.

Therefore, an application binding loopback inside a container might not be reachable from the host via typical port publishing, depending on container/network configuration. If the host or another container needs access, design the bind address and port mapping explicitly. Do not switch blindly to wildcard when hitting a connection error; determine which network namespace the client resides in and which address must be served.

## 8. Self-check exercises

1. Does `new InetSocketAddress(8080)` create a wildcard or a loopback address? How does the Javadoc describe this constructor?
2. Why is `new InetSocketAddress(InetAddress.getLoopbackAddress(), 8080)` suitable for a file server serving only on a personal machine?
3. Does `InetAddress.getLoopbackAddress()` always return `127.0.0.1`? When does a client need an IPv6 URL with square brackets?
4. What is the difference between `InetAddress.getLocalHost()` and `InetAddress.getLoopbackAddress()`?
5. Why does enabling a firewall not replace binding to the right address?
6. If you want a phone on the LAN to reach the server, should you bind loopback, wildcard, or a specific LAN IP? What else must be checked?
7. What does `InetSocketAddress((InetAddress) null, port)` mean?
8. Why is loopback not synonymous with authenticating users on the same machine?

**Hands-on exercise:** run the `LoopbackFileServer` example with port `0`; use the printed URL to access `hello.txt`. Then replace the address with `new InetSocketAddress(8080)`, print `server.getAddress()`, observe `isAnyLocalAddress()`, and compare bind scopes. Restore loopback afterward. If testing from a LAN device, do so only on a controlled test network and use the specific LAN IP.

## Official references

- [Oracle JDK 27 — `InetSocketAddress`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetSocketAddress.html): constructors, wildcard address, port `0`, hostname resolution, and `getAddress()`.
- [Oracle JDK 27 — `InetAddress`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): wildcard/any-local, loopback, `getLoopbackAddress()`, `isAnyLocalAddress()`, and `isLoopbackAddress()`.
- [Oracle JDK 27 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): server bound to the supplied address, factory methods, and testing/development/debugging scope.
- [Oracle JDK 27 — `HttpServer`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): bind address, `getAddress()`, `start()`, and `stop(delay)`.
