# Testing port in use, access permissions, and invalid addresses with UDP in Java 15+

## 1. Objective: knowing **why** a UDP socket cannot bind or send

When writing a UDP server with `DatagramSocket` or `DatagramChannel`, not every failure means "the port is already occupied". At least three categories of issues must be separated:

1. **Local port or address already in use:** another socket holds the same address/port combination and reuse options do not allow an additional socket.
2. **Access permissions or operational policies:** the OS, container, firewall, sandbox, network policy, or account configuration forbids an operation. These causes do not share a single error pattern across all systems.
3. **Invalid address/port:** port is out of range; destination address is unresolved; local address is not assigned to a host interface; or address family mismatches.

This lesson explains **how to create repeatable tests**, interpret exceptions accurately, inspect socket state, and separate Java API outcomes from OS/network restrictions. The complete example exchanges datagrams strictly on the **local machine's loopback**, without connecting to public networks.

**Version scope:** the standard APIs `java.net.DatagramSocket`, `java.nio.channels.DatagramChannel`, `InetSocketAddress`, and related exceptions work from Java 15 onward and remain supported in modern Java. Java 15 includes JEP 373 changing the JDK's UDP implementation; this does **not** mean port-permission or exception behaviors are new features introduced only in Java 15.

## 2. Identifying which operation failed: `bind`, `send`, or `receive`

First distinguish:

~~~text
New DatagramSocket (unbound)
      │
      ▼
bind(localAddress, localPort)   ← picks address/port ON THIS MACHINE
      │
      ▼
send(packet, remoteAddress)     ← sends to DESTINATION IP/port
      │
      ▼
receive(packet)                 ← waits for incoming datagrams on bound socket
~~~

- **`bind`** attaches the socket to a **local** address/port. Bind can fail if the port is already held, the address does not belong to the host, or OS permissions disallow it.
- **`send`** uses the **remote** address/port. A failed send does not prove the local port is busy; it can come from an unresolved destination address, oversized packet, routing error, policy, or I/O failure.
- **`receive`** waits for data. Getting no packet within timeout, a firewall dropping packets, or the peer not sending are distinct from bind failures.

In particular, UDP **does not** confirm receipt by the receiver: `send(...)` returning successfully **does not** mean the remote port has a listening process or that firewalls allowed the packet through.

### 2.1. "Port 0" is valid when binding

~~~java
InetAddress local = InetAddress.getLoopbackAddress();

try (DatagramSocket socket = new DatagramSocket(null)) {
    socket.bind(new InetSocketAddress(local, 0));
    System.out.println(socket.getLocalPort() > 0); // true when bind succeeds
}
~~~

This is an illustrative snippet in a context importing `java.net.*` or corresponding classes; `new DatagramSocket(null)` creates an **unbound** socket and `new InetSocketAddress(local, 0)` asks the OS to pick an ephemeral port. **Do not mistake 0 here for sending to remote port 0**. After binding, `getLocalPort()` returns the actual port (normally positive).

Using port 0 in tests avoids colliding with other services and avoids needing elevated privileges for a fixed port.

### 2.2. "Address `0.0.0.0`" differs from "`127.0.0.1`"

- `0.0.0.0` is the **IPv4 wildcard** when binding: generally representing all IPv4 interfaces on the host. It is not an arbitrary remote address to connect to.
- `127.0.0.1` is **IPv4 loopback**. `InetAddress.getLoopbackAddress()` returns an available loopback address in the JVM environment.
- Binding an IP **not assigned to a local interface** may be rejected by the OS even if no one uses the port.
- A socket bound to wildcard can conflict with a socket bound to a specific IP on the same port. Outcomes also depend on IPv4/IPv6, dual-stack, and reuse options.

Therefore, a "port in use" report should include **address family + local IP + port + reuse policy**, not just a port number.

## 3. Testing port-in-use without guessing PIDs

### 3.1. Controlled two-socket test procedure

Practical steps:

1. Create unbound socket A with `new DatagramSocket(null)`.
2. Set `SO_REUSEADDR=false` on A **before binding** to avoid intentional port sharing.
3. Bind A to loopback and **port 0** so the OS assigns a free port.
4. Keep A **open**, reading its actual port via `getLocalPort()`.
5. Create socket B also with `SO_REUSEADDR=false`; attempt to bind B to the **same loopback + port** as A.
6. Observe `SocketException`, typically `BindException`, from B if the OS rejects duplicate binding.

~~~java
InetAddress loopback = InetAddress.getLoopbackAddress();

try (DatagramSocket first = new DatagramSocket(null);
     DatagramSocket second = new DatagramSocket(null)) {
    first.setReuseAddress(false);
    second.setReuseAddress(false);

    first.bind(new InetSocketAddress(loopback, 0));
    int occupiedPort = first.getLocalPort();

    try {
        second.bind(new InetSocketAddress(loopback, occupiedPort));
        System.out.println("Host allows second bind under current policy");
    } catch (SocketException expected) {
        System.out.println("Second bind rejected: " +
                expected.getClass().getSimpleName());
    }
}
~~~

The snippet above is illustrative (requires `import java.net.*;` inside a method with `throws Exception`). On JDK 24 and the lesson's test environment, socket B is rejected. **Identical message strings across Windows/Linux/macOS are not required**. `BindException` is a subclass of `SocketException`, while OS/JDK error messages can vary.

**Do not run two processes on an arbitrary hardcoded port and treat the result as a completely deterministic test**: the port might already be occupied beforehand, and differing reuse/interface settings can change the conclusion. The strategy where A binds port 0 and B tests A's exact port makes a cleaner test.

### 3.2. There is also the "re-binding the same socket" error

~~~java
try (DatagramSocket udp = new DatagramSocket(null)) {
    udp.bind(new InetSocketAddress(
            InetAddress.getLoopbackAddress(), 0));

    // A second udp.bind(...) will cause SocketException.
}
~~~

This is a **state error**: this socket is already bound. Do not misdiagnose it as "an unknown process is occupying the port". `udp.isBound()` helps distinguish this.

### 3.3. With `DatagramChannel`: `AlreadyBoundException` has its own meaning

~~~java
try (DatagramChannel channel = DatagramChannel.open()) {
    channel.bind(new InetSocketAddress(
            InetAddress.getLoopbackAddress(), 0));
    channel.bind(new InetSocketAddress(
            InetAddress.getLoopbackAddress(), 0)); // AlreadyBoundException
}
~~~

This is illustrative code with corresponding imports. `AlreadyBoundException` lives in `java.nio.channels` and is an **unchecked exception** thrown when binding **the exact same already-bound channel** again. If a **different channel** is rejected by the OS because another socket holds the port, that is normally an I/O error such as `BindException`. The two conditions should be recorded differently.

## 4. Exceptions to know and how to interpret them

| Java exception | Operation where it may occur | What can be inferred | What not to jump to concluding |
| --- | --- | --- | --- |
| `BindException` | `DatagramSocket.bind`, `DatagramChannel.bind` | OS failed to bind address/port | Not always solely "port busy"; could involve invalid/other local address |
| `SocketException` | Opening/binding/sending/receiving a datagram socket | Socket or bind failure; covers several OS errors | Insufficient alone to tell permission vs. port conflict |
| `AlreadyBoundException` | Calling bind again on the same `DatagramChannel` | This exact channel is already bound | Does not imply another process holds the port |
| `IllegalArgumentException` | Creating `InetSocketAddress` with port outside `0..65535` | Invalid port input | Not a network error or missing permission |
| `UnknownHostException` | Resolving hostname or creating `InetAddress` from bad byte length | Could not obtain a valid `InetAddress` | Not the same as OS rejecting a valid local IP bind |
| `UnresolvedAddressException` | Some NIO APIs like `DatagramChannel.send/connect` | Destination `InetSocketAddress` is unresolved | Not proof the remote port is closed |
| `UnsupportedAddressTypeException` | Some NIO operations with unsupported `SocketAddress`/family | Wrong address type for the channel | Not a port access-permission error |
| `ClosedChannelException` | Using channel after close | Channel is closed | Unrelated to whether another process holds the port |
| `SocketTimeoutException` | `DatagramSocket.receive` with timeout enabled | No datagram arrived in time | Does not prove missing bind permission or closed remote port |
| `PortUnreachableException` | Some operations on "connected" UDP | May have received ICMP destination/port unreachable | Java **does not guarantee** the OS will report this error |

**Note:** `DatagramSocket.bind(SocketAddress)` declares `SocketException` (and `IllegalArgumentException` for unsuitable SocketAddress types); `DatagramChannel.bind` specifies `AlreadyBoundException`, `ClosedChannelException`, and `IOException`. Match `catch` blocks to the exact API being called rather than copying NIO exception clauses verbatim onto `DatagramSocket`.

Do not build business logic by matching `exception.getMessage()` verbatim against English strings like `"Address already in use"`: messages vary by OS, locale, implementation, and error variant. Log exception type, target address/port, action (`bind/send/receive`), runtime version/config, and non-sensitive diagnostic info.

## 5. Invalid addresses and ports: building completely deterministic tests

### 5.1. Valid ports are `0..65535` in `InetSocketAddress`

~~~java
InetAddress loopback = InetAddress.getLoopbackAddress();

new InetSocketAddress(loopback, 0);      // Valid for bind, auto port
new InetSocketAddress(loopback, 65535);  // Valid in range

try {
    new InetSocketAddress(loopback, 65536);
} catch (IllegalArgumentException expected) {
    System.out.println("outside range");
}
~~~

This snippet **does not attempt to bind port 65535**; it only tests address construction. Ports `1..65535` being type-valid **does not** mean the app has permission to bind them or that they are unused.

Negative ports, such as `-1`, are also rejected by the constructor with `IllegalArgumentException`. Validate configuration inputs before creating sockets and report clear config errors instead of repeatedly trying to bind an invalid port.

### 5.2. An `InetSocketAddress` can be "unresolved"

~~~java
InetSocketAddress target =
        InetSocketAddress.createUnresolved("never-resolved.invalid", 9999);

System.out.println(target.isUnresolved()); // true
~~~

`createUnresolved(...)` **intentionally skips DNS resolution**. Hence `isUnresolved()` returns `true` independently of network conditions. It is well suited for testing **missing IP resolution**, rather than querying a real hostname and hoping DNS fails across every environment.

With `DatagramChannel.send(ByteBuffer, SocketAddress)`, passing an unresolved `InetSocketAddress` triggers `UnresolvedAddressException`:

~~~java
try (DatagramChannel channel = DatagramChannel.open()) {
    InetSocketAddress unresolved =
            InetSocketAddress.createUnresolved("never-resolved.invalid", 9999);
    try {
        channel.send(ByteBuffer.wrap(new byte[]{1}), unresolved);
    } catch (UnresolvedAddressException expected) {
        System.out.println("Destination unresolved");
    }
}
~~~

This is an **API test**, sending no packets to the Internet: the address was created in an unresolved state. The code uses `ByteBuffer` and `DatagramChannel`/`UnresolvedAddressException` from NIO.

**Do not treat an unresolved hostname `String` as evidence a port is busy**: that is a destination address input error, not a local port `BindException`.

### 5.3. Wrong IP byte array length

~~~java
try {
    InetAddress.getByAddress(new byte[]{127, 0, 0});
} catch (UnknownHostException expected) {
    System.out.println("invalid IP bytes");
}
~~~

Three bytes cannot form a 4-byte IPv4 or 16-byte IPv6 address. `UnknownHostException` here is thrown **without any DNS involvement**. This is a stable unit test for invalid address inputs at the API level.

Note: malformed IP strings, nonexistent hostnames, and local addresses not assigned to an interface are **three distinct scenarios**. They do not necessarily produce the same exception.

### 5.4. Local address not belonging to the host

Suppose a machine only has loopback, yet the app tries:

~~~java
// Illustrative only; DO NOT run as a deterministic test across all hosts.
InetAddress requested = InetAddress.getByName("203.0.113.77");
try (DatagramSocket socket = new DatagramSocket(null)) {
    socket.bind(new InetSocketAddress(requested, 12345));
}
~~~

`203.0.113.0/24` is a documentation address block (TEST-NET-3). On normal machines without this address, binding is typically rejected by the OS with `SocketException`/`BindException`. **This remains host-configuration-dependent**: a host might have special routes/addresses/bind-nonlocal policies, so do not assert fixed stdout for this case.

In production, compare the **local bind IP** against addresses actually configured on interfaces via `NetworkInterface` APIs or trusted deployment configs, keeping in mind some environments intentionally allow binding non-local addresses. Simply **binding** an address does not automatically verify external network packet reception.

### 5.5. IPv4, IPv6, and address family

`127.0.0.1` is IPv4 loopback; `::1` is IPv6 loopback. If you open `DatagramChannel.open(StandardProtocolFamily.INET)` for IPv4 yet supply an IPv6 address, or pass an incompatible `SocketAddress` type, the operation may fail. Accurate, portable practice:

- Explicitly decide whether IPv4 or IPv6 is required.
- For NIO, select `StandardProtocolFamily.INET` or `INET6` per contract.
- Verify local/remote addresses match the family and are available in the container/host.
- Test on the actual target JDK/OS, rather than assuming dual-stack behavior is identical everywhere.

Do not conclude from a valid IPv6 literal that interfaces and the kernel have IPv6 enabled or can bind it on every deployment node.

## 6. Access permissions when binding UDP: how to test reliably?

**Missing permissions** is a different topic from **port in use** or **bad address**. Bind permissions depend on:

- Operating system and kernel configuration.
- User/UID, container user, and capabilities.
- Sandboxes, MAC policies like AppArmor/SELinux, network namespaces.
- Firewall or security group policies (primarily affecting packet flow, **not necessarily blocking bind**).
- Another process holding the port, which can sometimes produce OS messages easily mistaken for permission errors.

### 6.1. "Privileged" ports are an OS rule, not a JCA rule

On many Unix/Linux setups, binding low ports (traditionally **below 1024**) requires appropriate privileges/capabilities, such as `CAP_NET_BIND_SERVICE` on Linux. Yet this is **not a universal Java law**:

- Linux can adjust the unprivileged port threshold via `net.ipv4.ip_unprivileged_port_start`.
- Containers can be granted specific capabilities or run inside separate network namespaces.
- Windows and other OSes have different port/privilege rules.
- A low port can fail because it is **already in use**, not due to missing permissions.

Consequently, **do not write tests asserting that binding port 80 must fail on every machine**. To test permissions, construct a **controlled environment** (unprivileged user, known OS policy, verified unused target port, valid local address), then compare outcomes before/after policy changes or when running under an authorized account.

### 6.2. Controlled permission test

Suggested workflow in a test container/VM:

1. Pick an allowed **local** port and IP for testing; verify no other process uses that port. Do not test on live production services.
2. Record current user/UID, privileges/capabilities, network namespace, and bind policy.
3. Run the same probe program under an **unauthorized user or policy**, recording the `bind` outcome and OS error.
4. Re-run under an **intentionally authorized policy** in the test environment.
5. Confirm the cause is **permission policy** via OS logs/errno/config, not solely from `SocketException.getMessage()`.
6. After testing, stop processes, close sockets, and revert temporary privilege/capability changes.

**Important:** never "fix" permission errors by running the whole application as admin/root unless required by architecture. Prefer unprivileged ports, proxies/reverse proxies, minimal capabilities, or proper deployment policies. With UDP, typical TCP/HTTP reverse proxies do not natively forward UDP; an appropriate protocol layer or UDP proxy is needed.

### 6.3. Security Manager is not a modern way to test UDP permissions

Older Java materials describe `java.lang.SecurityManager` and `SocketPermission` to allow or deny network operations inside the JVM. **Do not use this approach for modern lessons**: JDK 24 **permanently disabled the Security Manager** (JEP 486), following deprecation in prior releases. Calling `System.setSecurityManager(...)` **is no longer a UDP permission solution in current Java**.

Instead, test using **OS/container network policies**, users/capabilities, firewalls, and application configuration. When business-level permissions are needed (which client may send which packets, or use which endpoints), implement authentication/authorization in the protocol itself; **never** treat `bind` success as proof a client is authorized.

### 6.4. Firewalls and inbound UDP differ from bind failures

A UDP server can exhibit:

~~~text
bind=SUCCESS
send=SUCCESS
receive=TIMEOUT
~~~

Causes may be nobody sending, firewall blocking inbound traffic, NAT/routing, packet loss, app sending to the wrong IP/family/port, or protocol errors. **Do not** conclude `bind` lacked permissions when bind already succeeded.

Conversely, successfully binding `0.0.0.0` does not guarantee the host can receive external traffic. Inspect the network layer: which address is listening, inbound policies, container port mappings, routes, source/destination, packet counters, and controlled test sends from an appropriate host.

`PortUnreachableException` on connected datagrams is not guaranteed by the JVM whenever the target lacks a listener. Thus **never use the absence of this exception** as proof a remote port has a running service.

## 7. Port and permission probe code: do not assign root cause from a single exception

A short probe (included in the Section 9 program) takes **a port from the command line** and tries binding **loopback**:

~~~java
static void probeLoopbackPort(String userPort) {
    try {
        int port = Integer.parseInt(userPort);
        try (DatagramSocket probe = new DatagramSocket(null)) {
            probe.setReuseAddress(false);
            probe.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), port));
            System.out.println("manualProbe=BOUND");
        }
    } catch (IllegalArgumentException invalidInput) {
        System.out.println("manualProbe=INVALID_PORT");
    } catch (SocketException socketFailure) {
        System.out.println("manualProbe=SOCKET_ERROR");
    }
}
~~~

This is **a complete method that needs to be placed inside a class**, with `import java.net.*;`.

- `manualProbe=BOUND`: able to bind a local socket under current configuration. **Does not** prove external packets can reach the host.
- `manualProbe=INVALID_PORT`: input failed to parse as an integer or is outside `0..65535`.
- `manualProbe=SOCKET_ERROR`: socket rejected by OS/JDK due to a socket error. **Insufficient data alone** to distinguish port busy, permission denied, or invalid local address; correlate with exception/OS logs and test setup.

The probe binds only to **loopback**. For interface-specific permissions, run a separate test with the **verified** IP/interface and corresponding policy.

**Do not assert raw exception messages in fixed test outputs**: `getMessage()` varies across platforms. In real operational logs, record sanitized messages alongside exception class names and target address/port.

## 8. Two ways to inspect socket state for diagnostics

### 8.1. In Java: `isBound`, `getLocalAddress`, and `getLocalPort`

~~~java
try (DatagramSocket socket = new DatagramSocket(null)) {
    System.out.println(socket.isBound());    // false

    socket.bind(new InetSocketAddress(
            InetAddress.getLoopbackAddress(), 0));

    System.out.println(socket.isBound());    // true
    System.out.println(socket.getLocalPort() > 0); // true
}
~~~

`isBound()` is **per-socket** state, not a machine-wide list of occupied ports. `getLocalPort()` returns the actual bound port, yet after closing it may return `-1`. Do not build health checks around post-`close()` getters without understanding the API contract.

### 8.2. In NIO: `DatagramChannel.getLocalAddress()`

~~~java
try (DatagramChannel channel = DatagramChannel.open()) {
    System.out.println(channel.getLocalAddress() == null); // true before bind
    channel.bind(new InetSocketAddress(
            InetAddress.getLoopbackAddress(), 0));
    System.out.println(channel.getLocalAddress() != null); // true
}
~~~

This reflects the channel's state. With `NetworkChannel.bind(null)`, the system can auto-assign address/port. Calling `bind` **twice** on the same channel produces `AlreadyBoundException`, which is a separate case, not a DNS or firewall error.

### 8.3. In the OS: inspecting ports in use

The diagnostic commands below are **read-only**; use them in environments you are authorized to administer. Match the **same network namespace/host/container** as the Java process.

**Windows PowerShell:**

~~~powershell
Get-NetUDPEndpoint -LocalPort 12345
~~~

Or:

~~~powershell
netstat -ano -p udp
~~~

**Linux:**

~~~bash
ss -lunp
~~~

Some commands require elevated privileges to display full PID/process info. **Not seeing a port in the output** does not prove it is "permanently free": a process might have just bound/closed, run in another namespace, or output lacked visibility permissions. Avoid killing processes merely by port number match; verify process/owner per operational procedures.

Notably, UDP has no `LISTEN`/`ESTABLISHED` states like TCP. Tools may show `UNCONN` or another column; **do not apply TCP port-scanning logic directly to UDP**.

## 9. Complete Java 15+/17+ program, offline tests

The program **`UdpBindDiagnosticsDemo.java`** performs all of the following deterministic checks:

- Rejects ports `65536` and `-1` with `IllegalArgumentException`.
- Rejects a 3-byte IP array with `UnknownHostException`.
- Creates an unresolved `InetSocketAddress` with `createUnresolved`, verifying NIO `UnresolvedAddressException`.
- Holds a UDP socket on loopback with an **ephemeral port**, tries re-binding the same socket, and tries binding a second socket to the same port with reuse disabled.
- Sends/receives a UTF-8 datagram **on loopback**, using a timeout so the test never hangs indefinitely.
- Re-binds the same `DatagramChannel` to verify `AlreadyBoundException`.
- Includes an **optional** CLI probe accepting a port for manual testing in controlled environments.

**Do not** try to force a permission failure in the default run: OS permissions cannot be simulated portably using current standard Java APIs. Permission tests should run in a dedicated configured environment per Section 6.

~~~java
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.channels.AlreadyBoundException;
import java.nio.channels.DatagramChannel;
import java.nio.channels.UnresolvedAddressException;
import java.nio.charset.StandardCharsets;

public class UdpBindDiagnosticsDemo {
    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();

        boolean highPortRejected = false;
        try {
            new InetSocketAddress(loopback, 65_536);
        } catch (IllegalArgumentException expected) {
            highPortRejected = true;
        }
        boolean negativePortRejected = false;
        try {
            new InetSocketAddress(loopback, -1);
        } catch (IllegalArgumentException expected) {
            negativePortRejected = true;
        }
        boolean badAddressBytesRejected = false;
        try {
            InetAddress.getByAddress(new byte[]{127, 0, 0});
        } catch (UnknownHostException expected) {
            badAddressBytesRejected = true;
        }
        System.out.println("highPortRejected=" + highPortRejected);
        System.out.println("negativePortRejected=" + negativePortRejected);
        System.out.println("badAddressBytesRejected=" + badAddressBytesRejected);

        InetSocketAddress unresolved =
                InetSocketAddress.createUnresolved("never-resolved.invalid", 9999);
        boolean unresolvedFlag = unresolved.isUnresolved();
        boolean channelUnresolvedRejected = false;
        try (DatagramChannel channel = DatagramChannel.open()) {
            try {
                channel.send(ByteBuffer.wrap(new byte[]{1}), unresolved);
            } catch (UnresolvedAddressException expected) {
                channelUnresolvedRejected = true;
            }
        }
        System.out.println("unresolvedFlag=" + unresolvedFlag);
        System.out.println("channelUnresolvedRejected=" + channelUnresolvedRejected);

        boolean sameSocketSecondBindRejected = false;
        boolean usedPortRejected = false;
        boolean udpLoopback = false;
        boolean receiverBound = false;
        try (DatagramSocket receiver = new DatagramSocket(null);
             DatagramSocket competitor = new DatagramSocket(null);
             DatagramSocket sender = new DatagramSocket(null)) {
            receiver.setReuseAddress(false);
            competitor.setReuseAddress(false);
            receiver.bind(new InetSocketAddress(loopback, 0));
            receiverBound = receiver.isBound() && receiver.getLocalPort() > 0;
            InetSocketAddress occupied =
                    new InetSocketAddress(loopback, receiver.getLocalPort());

            try {
                receiver.bind(new InetSocketAddress(loopback, 0));
            } catch (SocketException expected) {
                sameSocketSecondBindRejected = true;
            }
            try {
                competitor.bind(occupied);
            } catch (SocketException expected) {
                usedPortRejected = true;
            }
            sender.bind(new InetSocketAddress(loopback, 0));
            receiver.setSoTimeout(2000);
            byte[] outgoing = "UDP an toàn 🌱".getBytes(StandardCharsets.UTF_8);
            sender.send(new DatagramPacket(outgoing, outgoing.length, occupied));
            byte[] buffer = new byte[128];
            DatagramPacket incoming = new DatagramPacket(buffer, buffer.length);
            receiver.receive(incoming);
            udpLoopback = "UDP an toàn 🌱".equals(
                    new String(incoming.getData(), incoming.getOffset(),
                            incoming.getLength(), StandardCharsets.UTF_8));
        }
        System.out.println("receiverBound=" + receiverBound);
        System.out.println("sameSocketSecondBindRejected=" +
                sameSocketSecondBindRejected);
        System.out.println("usedPortRejected=" + usedPortRejected);
        System.out.println("udpLoopback=" + udpLoopback);

        boolean channelSecondBindRejected = false;
        try (DatagramChannel channel = DatagramChannel.open()) {
            channel.bind(new InetSocketAddress(loopback, 0));
            try {
                channel.bind(new InetSocketAddress(loopback, 0));
            } catch (AlreadyBoundException expected) {
                channelSecondBindRejected = true;
            }
        }
        System.out.println("channelSecondBindRejected=" +
                channelSecondBindRejected);
        System.out.println("checks=" +
                (highPortRejected && negativePortRejected
                 && badAddressBytesRejected && unresolvedFlag
                 && channelUnresolvedRejected && receiverBound
                 && sameSocketSecondBindRejected && usedPortRejected
                 && udpLoopback && channelSecondBindRejected));

        // Optional manual probe: java UdpBindDiagnosticsDemo 0
        if (args.length == 1) {
            probeLoopbackPort(args[0]);
        }
    }

    static void probeLoopbackPort(String userPort) {
        try {
            int port = Integer.parseInt(userPort);
            try (DatagramSocket probe = new DatagramSocket(null)) {
                probe.setReuseAddress(false);
                probe.bind(new InetSocketAddress(
                        InetAddress.getLoopbackAddress(), port));
                System.out.println("manualProbe=BOUND");
            }
        } catch (IllegalArgumentException invalidInput) {
            System.out.println("manualProbe=INVALID_PORT");
        } catch (SocketException socketFailure) {
            System.out.println("manualProbe=SOCKET_ERROR");
        }
    }
}
~~~

### 9.1. Compile and run

Save the code in **`UdpBindDiagnosticsDemo.java`** using UTF-8 encoding:

~~~bash
javac --release 17 -encoding UTF-8 UdpBindDiagnosticsDemo.java
java UdpBindDiagnosticsDemo
~~~

Verified with both `javac --release 15` and `javac --release 17`, running on JDK 24. **Exact stdout of the default run in the test environment:**

~~~text
highPortRejected=true
negativePortRejected=true
badAddressBytesRejected=true
unresolvedFlag=true
channelUnresolvedRejected=true
receiverBound=true
sameSocketSecondBindRejected=true
usedPortRejected=true
udpLoopback=true
channelSecondBindRejected=true
checks=true
~~~

**Explanation of each result:**

- `highPortRejected/negativePortRejected=true`: valid range checks on `InetSocketAddress` constructor run before any bind occurs.
- `badAddressBytesRejected=true`: invalid-length IP byte array is rejected at the address API without depending on DNS.
- `unresolvedFlag=true`: `createUnresolved` intentionally creates an unresolved address.
- `channelUnresolvedRejected=true`: `DatagramChannel.send` rejects the unresolved target without sending packets onto external networks.
- `receiverBound=true`: socket A acquired an OS-assigned local port and remains open.
- `sameSocketSecondBindRejected=true`: cannot bind **the same `DatagramSocket`** again.
- `usedPortRejected=true`: socket B is rejected when attempting to claim A's loopback + port with reuse disabled on the **tested OS/JDK**. On specialized OS configurations, port-sharing behavior can differ; inspect actual results.
- `udpLoopback=true`: UTF-8 packet sent/received locally; if none arrives within 2 seconds, `receive` throws `SocketTimeoutException` instead of hanging forever.
- `channelSecondBindRejected=true`: binding the same `DatagramChannel` twice produces `AlreadyBoundException`.
- `checks=true`: all checks in the program succeeded **in the verified run**.

### 9.2. Manual port probe

Run with argument `0` (bind an auto-assigned port):

~~~bash
java UdpBindDiagnosticsDemo 0
~~~

Besides the 11 default lines, the program prints:

~~~text
manualProbe=BOUND
~~~

Run with an invalid port:

~~~bash
java UdpBindDiagnosticsDemo 70000
~~~

Besides the 11 default lines, the program prints:

~~~text
manualProbe=INVALID_PORT
~~~

Both commands above were also verified on JDK 24. When passing a fixed port (e.g., `12345`), the outcome is **environment-dependent**: either `BOUND` or `SOCKET_ERROR`. **Do not** hardcode a fixed expected verdict in unit tests for a specific port unless OS conditions are controlled.

To test **missing permissions**, run the probe inside a **test container/VM** with a planned port/policy as described in Section 6, recording OS and account details separately. Never attempt to bind ports of live user-facing applications.

## 10. Situations commonly misdiagnosed

### 10.1. Bound yet receiving no packets

~~~text
isBound() == true
getLocalPort() > 0
receive() → SocketTimeoutException
~~~

Simply no datagram may have arrived, packets were blocked, sent to the wrong address/port, or the sender never called send. Do not conclude the port is held by another process solely from a timeout.

**How to verify:** send a controlled datagram from another process on the **same machine** to the exact loopback + port, checking source/destination, packet length, timeout, and decode result.

### 10.2. Send succeeds yet server is not running

UDP establishes no connection and requires no transport-layer ACK. A sender can call `send` successfully even when no application listens at the destination. If the app must verify the service is live, design an **application-level response/health probe** with timeouts and correlation IDs, rather than relying on `send` return status.

### 10.3. High port still reports permission denied

Permission restrictions can come from container sandboxes, SELinux/AppArmor, endpoint policies, OS rules, or runtime configs — **not only low ports**. Also check which process holds the port and bind IP. Do not guess every high-port error is a `BindException` from a busy port.

### 10.4. Binding to another host's IP

`bind(localAddress, port)` requires a **local address**, not the remote peer's address. Peer addresses belong in `send`/`connect` per the API. Passing the target server's IP into `bind` is a design error that typically causes "Cannot assign requested address".

### 10.5. Forgetting `close` causing port conflicts in later tests

If a test opens a socket without closing it, subsequent tests may fail because the port really is still held. Use `try-with-resources`, avoid storing sockets in unmanaged global static fields, and avoid keeping sockets open past test lifetime. The demo uses `try-with-resources` for every socket/channel.

### 10.6. `SO_REUSEADDR`/`SO_REUSEPORT` alter "port busy" behavior

These options have OS-, bind-, and scenario-dependent semantics. `SO_REUSEADDR` and `SO_REUSEPORT` **do not mean** "every UDP socket can bind the same port and every one receives all packets". If a test requires exclusivity, configure reuse intentionally **before binding**, and check the target platform's actual rules.

### 10.7. Treating error messages as a stable API

Never match fixed phrases like `"Permission denied"` or `"Address already in use"` to drive definite conclusions. Those are OS/provider implementation details. Define **application error categories** such as `INVALID_CONFIGURATION`, `BIND_FAILED`, `ADDRESS_UNRESOLVED`, and `TIMEOUT` once verified conditions hold; log the underlying exception for investigation.

### 10.8. Treating loopback tests as production permission verification

Loopback tests code and socket states without external network factors. It **does not** simulate inbound firewalls, container port mappings, cloud security groups, broadcast/multicast, or physical NIC bind permissions. Add integration tests matching real deployment topology.

## 11. Recommended test matrix

| Test case | Setup | Expected outcome / interpretation |
| --- | --- | --- |
| Bind valid ephemeral port | `DatagramSocket(null)` then bind loopback:0 | `isBound=true`; `getLocalPort()>0` |
| Re-bind same DatagramSocket | Already-bound socket | `SocketException` |
| Re-bind same DatagramChannel | Already-bound channel | `AlreadyBoundException` |
| Port held by socket A | Keep A open; B binds same loopback + port; reuse off | Usually `SocketException`/`BindException`, OS-dependent |
| Port 65536 or -1 | Construct `InetSocketAddress` | `IllegalArgumentException` |
| Wrong IPv4 byte length | `InetAddress.getByAddress` with 3 bytes | `UnknownHostException` |
| Unresolved target | `createUnresolved` + NIO `send` | `UnresolvedAddressException` |
| Local IP not assigned to host | Run in sandbox with controlled config | OS may reject bind; do not hardcode exception subclass name |
| Missing bind permission | Restricted OS user/policy in VM/container | Record OS error, verify via policy; do not mock with Security Manager |
| Permitted port | Same config under authorized account/policy and free port | Bind succeeds; does not prove external UDP can reach it |
| Firewall blocks inbound | Valid bind, controlled test from external source | May time out/drop despite successful bind |
| Mismatched IPv4/IPv6 bind | Intentionally wrong address family | Behavior depends on JDK/OS; log types and config |
| UDP loopback roundtrip | Same-host sender/receiver, matching port | Exact bytes and packet length received |
| Closed socket | Call send/bind after close | Socket/IO error per API; not a port conflict |

**Test tier classification:**

- **Deterministic unit tests:** out-of-range ports, invalid address bytes, unresolved address creation, second bind on same object.
- **Local integration tests:** two sockets contending for a port, UDP loopback, `SO_REUSEADDR`.
- **Environment/security tests:** low ports/permissions, container capabilities, firewalls, non-local bind, dual-stack, IPv6.

Avoid turning OS-dependent checks into "must be `true` on every CI runner". CI runners on Linux, Windows, containers, or different kernel versions can behave differently; verify **the proper contract and capabilities** on the target environment.

## 12. Ordered UDP troubleshooting workflow

When a Java service reports it cannot open a UDP listener:

1. **Record the failing operation** (`new DatagramSocket`, `bind`, `send`, or `receive`), stack trace, and exception type.
2. **Verify configuration:** is port within `0..65535`, is local IP truly a host IP of the matching family, and was a remote IP mistakenly passed to local bind?
3. **Check program state:** is the socket/channel already bound/closed, or is code calling bind a second time?
4. **Check port occupancy in the right network namespace** using OS tools and inspect owning processes; check wildcard vs. loopback and reuse settings.
5. **Check permissions:** account, capabilities, OS/container policies; do not infer permissions solely from port numbers or message strings.
6. **Reproduce on loopback with port 0** to prove core code works independently of production ports.
7. If bind succeeds yet packets do not arrive, **inspect the network layer:** firewalls, network policies, source/dest, packet loss, IPv4/IPv6, routing, and packet length.
8. If DNS/unresolved, inspect hostname resolution prior to `send/connect` rather than treating it as a local bind failure.
9. **Never auto-increment ports in production** to mask a permission/config problem; a service must bind its contracted port.
10. **Close resources** after every test and revert any temporary OS/policy overrides granted for testing.

## 13. Self-check questions

**Question 1.** Does `BindException` always mean "another process is using the port"?  
**No.** It reports a bind failure from the OS/JDK; causes can include local address/port issues and system constraints. Correlate local address, socket state, and OS data.

**Question 2.** Why does the port-in-use test use `new DatagramSocket(null)` and port 0?  
Because it creates an unbound socket to configure reuse first, lets the OS assign a free real port, and then has the second socket attempt **the exact port already held by A**.

**Question 3.** What exception does binding a `DatagramChannel` twice throw?  
**`AlreadyBoundException`** when re-binding the same already-bound channel. It is not a TCP connection or hostname exception.

**Question 4.** Are port `-1` or `65536` permission-denied errors?  
**No.** They are out of range, and `InetSocketAddress` throws `IllegalArgumentException` immediately at construction time.

**Question 5.** Why not write a test asserting "binding port 80 must fail" to prove permissions?  
Low-port permissions **depend on OS/user/capabilities/kernel configuration**, and port 80 might even already be occupied by another process; no single outcome applies across all machines.

**Question 6.** Can `System.setSecurityManager` be used to simulate blocked networking in modern Java?  
**No.** Starting in JDK 24, the Security Manager is permanently disabled; use OS/container policies and controlled test environments instead.

**Question 7.** Does a successful `DatagramSocket.send` prove the remote service received the packet?  
**No.** UDP has no transport-layer ACK; verify via application protocol if needed.

**Question 8.** Why is `InetSocketAddress.createUnresolved(...)` useful for unit tests?  
Because it creates an **unresolved target deterministically**, without depending on whether DNS is working.

## 14. Currently valid official documentation

- Oracle Java SE 25, **`DatagramSocket`**, `bind`, `isBound`, `getLocalPort`, `setReuseAddress`, and exceptions: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramSocket.html
- Oracle Java SE 25, **`DatagramChannel`**, `bind/send/receive`, `AlreadyBoundException`, and `UnresolvedAddressException`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html
- Oracle Java SE 25, **`InetSocketAddress`**, ports `0..65535`, `createUnresolved`, and `isUnresolved`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetSocketAddress.html
- Oracle Java SE 25, **`InetAddress`**, `getByAddress(byte[])`, and `getLoopbackAddress()`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html
- Oracle Java SE 25, **`BindException` / `SocketException`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/BindException.html
- Oracle Java SE 25, **`AlreadyBoundException`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/AlreadyBoundException.html
- OpenJDK, **JEP 373 — Reimplement the Legacy DatagramSocket API** (Java 15): https://openjdk.org/jeps/373
- OpenJDK, **JEP 486 — Permanently Disable the Security Manager** (JDK 24): https://openjdk.org/jeps/486
- Oracle Java SE 24, **The Security Manager Is Permanently Disabled**: https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html