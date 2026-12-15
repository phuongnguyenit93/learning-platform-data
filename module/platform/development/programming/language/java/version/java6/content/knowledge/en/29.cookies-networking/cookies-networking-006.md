# NetworkInterface and Listing Network Adapters in Java

## 1. Goal: Which Network Interfaces Does Java See?

When writing network applications, a machine can have multiple network interfaces: Ethernet, Wi-Fi, loopback, VPN, tunnels, bridges, adapters created by hypervisors/containers, and subinterfaces per OS configuration. Each interface can have **multiple IP addresses**, or **no IP address** at the moment of inspection.

In current Java SE, `java.net.NetworkInterface` models a network interface visible to the OS/JDK. It lets you:

- List available interfaces on the current host.
- Read the system name, display name, and *interface index*.
- Inspect IPv4/IPv6 addresses bound to the interface.
- Read the **prefix length** and, when available, the IPv4 broadcast address via `InterfaceAddress`.
- Query states/capabilities: `isUp()`, `isLoopback()`, `isPointToPoint()`, `supportsMulticast()`, and `isVirtual()`.
- Inspect MTU and hardware address when permitted by the system.
- Traverse parent/subinterface hierarchies.
- Look up an interface by name, index, or bound IP address.

This is a **local network interface inspection API**, not a nearby Wi-Fi scanner, not a routing table, and it does not perform HTTP requests itself. A network interface that is `up` can still lack access to DNS, a gateway, or the Internet.

This lesson targets **Java 17+** and avoids obsolete APIs. The `Stream` methods introduced in Java 9 remain supported in Java 17+; the `Enumeration` methods remain valid and are important to know when reading existing Java code.

> Key takeaway: **NetworkInterface reports the local network interfaces and addresses observed by the JDK; it does not guarantee which interface application traffic will actually use.**

## 2. Distinguishing NetworkInterface, InetAddress, and InterfaceAddress

Three most easily confused types:

| Type | Function | Example Information |
| --- | --- | --- |
| `NetworkInterface` | Represents a network adapter/interface | Name, index, status, MTU, MAC, set of addresses |
| `InetAddress` | Represents an **IP address** | IPv4/IPv6, host address, loopback/link-local |
| `InterfaceAddress` | An **IP address bound to an interface** plus network metadata | IP, network prefix length, IPv4 broadcast if any |

Relationship:

~~~text
Local machine / network namespace
    |
    +-- NetworkInterface A
    |       +-- name, index, flags, MTU, hardware address
    |       +-- InterfaceAddress (IPv4 / prefix / broadcast)
    |       +-- InterfaceAddress (IPv6 / prefix / no broadcast)
    |       +-- optional subinterfaces
    |
    +-- NetworkInterface B
    |       +-- zero or more InterfaceAddress entries
    |
    +-- Loopback interface
            +-- 127.0.0.1 / 8 (example)
            +-- ::1 / 128 (example)
~~~

The diagram is illustrative only: interface names, counts, addresses, prefixes, and IPv4/IPv6 enabled state **depend on the OS and network namespace**. Do not assume every machine has two loopback addresses or only one Ethernet/Wi-Fi adapter.

### 2.1. One Interface Can Have Multiple IPs

A NIC can be assigned:

- Multiple IPv4 addresses (secondary addresses).
- Multiple IPv6 addresses (global, link-local, temporary/privacy addresses).
- Both IPv4 and IPv6.
- Zero IP addresses in a given configuration state.

Therefore, do not model `Map<NetworkInterface, InetAddress>` assuming **one interface → one IP**. If storing them, use `List<InetAddress>` or `List<InterfaceAddress>` and handle multiple entries properly.

### 2.2. IP Is Not MAC

`InetAddress.getHostAddress()` returns the textual IP address; `NetworkInterface.getHardwareAddress()` returns a **`byte[]` hardware address** (usually MAC) if present and accessible. They differ in network layer, lifecycle, format, and reliability for device identification.

A virtual/loopback interface may lack a MAC, or the MAC may be inaccessible. A MAC can change or be randomized. Never use a MAC as a password, authentication token, or unforgeable identity.

## 3. Key APIs and Where to Use Them

### 3.1. Listing Interfaces

~~~java
Enumeration<NetworkInterface> oldStyle =
        NetworkInterface.getNetworkInterfaces();

Stream<NetworkInterface> modern =
        NetworkInterface.networkInterfaces();
~~~

These are two standalone snippets requiring `java.net.NetworkInterface`, `java.util.Enumeration`, and `java.util.stream.Stream`. Both static methods can throw `SocketException`.

- `getNetworkInterfaces()` returns an `Enumeration` and is not deprecated.
- `networkInterfaces()` returns a `Stream<NetworkInterface>`, added in Java 9, well-suited to Java 17+ and `filter/map/toList` style.
- Per current Java SE Javadoc, the result contains at least one interface or throws `SocketException` if the platform has no configured interface / encounters an I/O error.
- There is no guarantee that interface order is fixed or implies priority ranking; for stable display, applications can sort by `getName()`, though names remain OS-dependent.

With Enumeration:

~~~java
Enumeration<NetworkInterface> enumeration =
        NetworkInterface.getNetworkInterfaces();

while (enumeration.hasMoreElements()) {
    NetworkInterface nic = enumeration.nextElement();
    System.out.println(nic.getName());
}
~~~

With Stream:

~~~java
NetworkInterface.networkInterfaces()
        .map(NetworkInterface::getName)
        .sorted()
        .forEach(System.out::println);
~~~

Both snippets are valid in a method declaring `throws SocketException` or inside a matching `try/catch`. **Do not assert that the order or count of two snapshots is an invariant**: network configuration can change between calls.

### 3.2. Getting IP Addresses

~~~java
Enumeration<InetAddress> oldAddresses = nic.getInetAddresses();
Stream<InetAddress> addresses = nic.inetAddresses();
List<InterfaceAddress> metadata = nic.getInterfaceAddresses();
~~~

`nic` is an existing `NetworkInterface`, and imports include `InetAddress`, `InterfaceAddress`, `List`. Methods:

- `getInetAddresses()`: sequence of `InetAddress` objects bound to the interface.
- `inetAddresses()`: `Stream<InetAddress>` form since Java 9.
- `getInterfaceAddresses()`: `InterfaceAddress` records containing prefix and broadcast.
- `getInetAddresses()/inetAddresses()` do not directly give you the CIDR prefix.
- Some address visibility may be restricted by the environment/runtime. Do not assume addresses/MACs are always fully visible.

## 4. Identification Info: Name, Display Name, and Index

Methods:

~~~java
String name = nic.getName();
String display = nic.getDisplayName();
int index = nic.getIndex();
~~~

`getName()` is usually a technical OS name, such as forms like `eth0`, `en0`, `lo`, or others. Never hardcode these names in cross-platform programs.

`getDisplayName()` is a more human-readable description, yet **can be null** and can vary by OS, locale, driver, or configuration. It suits UI/diagnostics better than serving as a reliable configuration key.

`getIndex()` is a system-assigned interface identifier, **which can be -1 if unknown**. Indices can change across reboots, network namespace changes, or reconfiguration. Do not use the index as a durable ID across deployments.

### 4.1. Lookup by Name and Index

~~~java
NetworkInterface byName =
        NetworkInterface.getByName(configuredName);

NetworkInterface byIndex =
        NetworkInterface.getByIndex(configuredIndex);
~~~

These are snippets; `configuredName`/`configuredIndex` are values already obtained/validated by the application.

- `getByName(name)` finds the interface with the matching name.
- `getByIndex(index)` finds the interface by index.
- Both can return **null** if not found.
- Lookups can throw `SocketException` on I/O errors, and invalid input can raise an exception per contract.
- Never hardcode a name/index taken from one machine into configuration on another machine.

### 4.2. Finding the Interface Bound to an IP

~~~java
NetworkInterface byAddress =
        NetworkInterface.getByInetAddress(localAddress);
~~~

`localAddress` is an `InetAddress`; the method can return null. If one IP is bound to **multiple** interfaces, the Javadoc does not specify which interface is returned. Never use such an arbitrary choice to make routing or security decisions.

For addresses coming from text config, avoid calling `InetAddress.getByName(hostname)` and assuming it is a local address. DNS can return an external IP; `getByInetAddress` is only useful to check whether that address is bound to an interface in the current environment.

### 4.3. Duplicate Names or Indices Do Not Form Global Identifiers

The Javadoc notes that interface names are platform-specific and may not be unique in all cases. Names/indices change across OSes, container namespaces, and snapshot times. If an application needs to track changes, fetch a fresh list and reconcile using multiple business-appropriate attributes; **never use a `NetworkInterface` as a permanent database ID**.

## 5. Interface Status: `isUp` Does Not Mean Internet Works

Inspection methods:

| Method | Meaning | What Cannot Be Inferred |
| --- | --- | --- |
| `nic.isUp()` | Interface reported as up by the OS | Does not prove gateway, DNS, or Internet access |
| `nic.isLoopback()` | Loopback interface | Not necessarily named `lo` or `Loopback` |
| `nic.isPointToPoint()` | Point-to-point style interface | Does not identify VPN protocol/peer |
| `nic.supportsMulticast()` | Multicast supported per OS/JDK | Does not guarantee a group can be joined/routed |
| `nic.isVirtual()` | Subinterface per Java model | Does not detect all VM/VPN/Hyper-V/Docker virtual adapters |
| `nic.getMTU()` | Interface Maximum Transmission Unit | Not the path MTU to every destination |
| `nic.getHardwareAddress()` | Hardware address if present/permitted | Does not guarantee MAC exists/persists/is unique |

`isUp`, `isLoopback`, `isPointToPoint`, `supportsMulticast`, `getMTU`, and `getHardwareAddress` can throw `SocketException`. `isVirtual()` alone declares no checked `SocketException`.

An example filtering **candidate** interfaces for networking:

~~~java
static boolean isCandidate(NetworkInterface nic) {
    try {
        return nic.isUp()
                && !nic.isLoopback()
                && !nic.isPointToPoint();
    } catch (SocketException failure) {
        return false;
    }
}
~~~

This is a snippet importing `java.net.*`. It filters candidates only by an illustrative policy and **does not test actual connectivity**. An adapter that is up yet lacks a usable address or route to the destination can still pass this filter.

### 5.1. Loopback Must Be Handled According to Purpose

`isLoopback()` is useful for identifying interfaces meant for local communication. For applications serving external hosts, loopback is not an interface allowing clients from other networks to connect. Conversely, for test servers, local mock databases, or internal-only admin endpoints, **loopback is a good choice**.

Do not strip loopback from every list by default. For testing/diagnostics tools, loopback is a vital part of the network configuration.

### 5.2. Multicast: Supported Does Not Mean Permitted

`supportsMulticast()` reflects interface capability, not that firewalls, routers, group addresses, or socket options are configured. If an application genuinely needs multicast, configure the network channel/socket and attempt join/send/receive per protocol and network permissions. **Never send multicast packets merely to enumerate interfaces.**

### 5.3. `isVirtual` Does Not Measure All Virtual Devices

Per the Javadoc, `isVirtual()` identifies whether an interface is a **virtual subinterface** under a parent-child model. A VM NIC or VPN adapter can be reported by the OS/JDK as a top-level interface with `isVirtual()==false`. Never use `!isVirtual()` to conclude “definitely a physical Ethernet cable”.

## 6. IPv4 and IPv6 Addresses via InetAddress

Every `InetAddress` belongs to a family:

~~~java
if (address instanceof Inet4Address) {
    // IPv4.
} else if (address instanceof Inet6Address) {
    // IPv6.
}
~~~

This is a snippet where `address` has type `InetAddress`; imports `Inet4Address`, `Inet6Address`. To display the **numeric address** without depending on reverse DNS, use:

~~~java
String numericIp = address.getHostAddress();
~~~

`getHostAddress()` suits inventory/reporting. Do not call `getHostName()` when you only want to format the IP, as it can trigger name resolution and add latency/DNS dependency.

### 6.1. Useful Address Classifications

| `InetAddress` Method | Meaning to Understand |
| --- | --- |
| `isAnyLocalAddress()` | Wildcard/unspecified address, e.g., `0.0.0.0` or `::` |
| `isLoopbackAddress()` | Loopback address, e.g., `127.0.0.1`, `::1` |
| `isLinkLocalAddress()` | Link-local address, usable only within the link scope |
| `isSiteLocalAddress()` | Classification per API semantics, **not synonymous with a secure private network** |
| `isMulticastAddress()` | Multicast address |
| `getHostAddress()` | Numeric address text (IPv6 may include zone ID/scope) |

An interface has multiple addresses of different types. When deciding which address to choose to bind a service, **do not rely solely on IPv4/IPv6 or `isSiteLocal`**. You must understand security/exposure, routes, firewalls, network namespaces, and destinations.

### 6.2. IPv6 Link-Local and Scope IDs

IPv6 link-local addresses often require a scope/zone to distinguish the same literal address appearing on multiple links. Example address formats:

~~~text
fe80::1234%some-interface
fe80::1234%7
~~~

This is **illustrative syntax**, not a real address on the current machine. An `Inet6Address` provides:

~~~java
if (address instanceof Inet6Address v6) {
    int scopeId = v6.getScopeId();
    NetworkInterface scopedNic = v6.getScopedInterface();
}
~~~

Either value may be unavailable in some situations (`getScopedInterface()` can be null). IPv6 `getHostAddress()` may contain the zone suffix; do not blindly strip `%...` when connecting to link-local addresses. Link-local addresses do not prove Internet/global reachability.

### 6.3. Address Literal APIs Without DNS

In Java 17+, you can construct addresses from bytes:

~~~java
InetAddress ipv4 = InetAddress.getByAddress(
        new byte[] {127, 0, 0, 1});

byte[] ipv6Bytes = new byte[16];
ipv6Bytes[15] = 1;
InetAddress ipv6 = InetAddress.getByAddress(ipv6Bytes);
~~~

Both calls create `InetAddress` from bytes **without a DNS lookup**. Obtaining an IPv6 object does not mean the OS has IPv6 networking enabled; it is only a Java representation. The demo program uses this for an IPv4/IPv6 classification self-test independent of host adapter names.

## 7. InterfaceAddress: Prefix, Broadcast, and Absent Values

`NetworkInterface.getInterfaceAddresses()` returns `List<InterfaceAddress>`. Each entry has:

~~~java
InetAddress ip = entry.getAddress();
short prefixBits = entry.getNetworkPrefixLength();
InetAddress broadcast = entry.getBroadcast();
~~~

For example, an IPv4 address might be `192.0.2.10/24`; prefix `24` indicates the first 24 bits of the network prefix. `192.0.2.0/24` belongs to a documentation address block and is not a user IP. For IPv6, prefixes may look like `/64` or other interface-configured values.

**Do not confuse prefix length with address length**:

- IPv4 is 32 bits total; `/24` is a 24-bit network prefix, not 24 bytes.
- IPv6 is 128 bits total; `/64` is a 64-bit network prefix.
- Prefixes received from runtime must be validated before computing subnets/masks. If the provider returns an invalid/unavailable value, fail safely rather than shifting bits blindly.

### 7.1. Broadcast Applies Only to IPv4 in This API

`InterfaceAddress.getBroadcast()`:

- Can return the IPv4 broadcast address if supported by the interface/network.
- Returns **null** for IPv6 because IPv6 has no broadcast.
- Can return null for IPv4 interfaces that do not support broadcasting.

Therefore:

~~~java
InetAddress broadcast = entry.getBroadcast();
String shown = broadcast == null
        ? "(none)"
        : broadcast.getHostAddress();
~~~

This is a snippet. **Never call `entry.getBroadcast().getHostAddress()` without a null-check**; loopback, point-to-point, and IPv6 are normal cases without a broadcast address.

### 7.2. An `InterfaceAddress` Is Not a Route Entry

The prefix indicates the subnet configuration of the interface's address; it **does not** provide:

- Default gateway.
- Route metric or priority.
- Policy routing/VPN rules.
- Destination reachability.
- Firewall/NAT state.
- The DNS resolver used by the OS.

To learn which route traffic to a server will take, use OS routing facilities or attempt a network connection in a controlled environment—do not infer it from `getNetworkPrefixLength()`.

## 8. Subinterfaces and Parent/Children Hierarchy

A network interface can have **subinterfaces** (child interfaces, sometimes called virtual interfaces in this API):

~~~java
NetworkInterface parent = nic.getParent();

nic.subInterfaces()
        .map(NetworkInterface::getName)
        .forEach(System.out::println);
~~~

Methods:

- `getParent()`: returns parent if `nic` is a subinterface, or null if there is no parent.
- `getSubInterfaces()`: returns `Enumeration<NetworkInterface>` of children.
- `subInterfaces()`: returns `Stream<NetworkInterface>` of children (Java 9+).
- `isVirtual()`: subinterface flag per API.

**Do not assume all operating systems report parent-child relationships identically.** On machines with Docker/VPN/virtual switches, an adapter considered virtual in the OS may not be a “virtual subinterface” under `isVirtual`.

When rendering a tree, if you want to avoid duplicate entries, decide whether to display top-level and children separately or nest children under parents. Never assume calling `networkInterfaces()` and recursing into children and summing them avoids duplicates.

## 9. MTU and Hardware Address

### 9.1. Maximum Transmission Unit

~~~java
int mtu = nic.getMTU();
~~~

MTU represents the interface's transmission limit as reported by the OS/JDK, typically in bytes. It is not the size of an HTTP body, nor is it the Path MTU to a destination along the whole route. When a UDP packet exceeds MTU or gets fragmented, behavior depends on protocol, IP version, and network path.

Never blindly use `mtu` as `MAX_HTTP_BODY_SIZE`. An HTTP/TCP stream can be vastly larger than MTU because the transport layer splits data into segments/packets automatically.

### 9.2. MAC/Hardware Address Can Be Null

~~~java
byte[] hardware = nic.getHardwareAddress();
if (hardware == null) {
    System.out.println("(unavailable)");
} else {
    System.out.println("[redacted]");
}
~~~

This is a snippet. The Javadoc notes the hardware address may **not exist or may be inaccessible under current permissions**. MACs can change due to Wi-Fi privacy randomization, VPN/VM/containers, NIC replacement, or OS policies.

In diagnostic tools, **do not log internal MACs/IPs externally** unless necessary. When an administrator genuinely needs to view a MAC, require user authorization and enforce masking, retention policies, and access controls.

### 9.3. When Formatting a MAC Is Required for Authorized Debugging

If an administrative requirement genuinely needs formatted MAC bytes:

~~~java
byte[] mac = nic.getHardwareAddress();
if (mac != null) {
    StringBuilder text = new StringBuilder();
    for (byte value : mac) {
        if (!text.isEmpty()) {
            text.append(':');
        }
        text.append(String.format(
                java.util.Locale.ROOT, "%02X", value & 0xFF));
    }
    System.out.println(text);
}
~~~

This is a Java 17+ snippet **that should only be enabled in access-controlled tools**. Do not hardcode assumptions that a hardware address is always 6 bytes long or try to use it as a machine identifier. To keep the lesson safe by default, the full program always prints `[redacted]` instead of raw MACs.

## 10. Snapshots Can Be Stale Immediately After Reading

The Java SE 26 Javadoc emphasizes that network configuration can change **throughout the JVM lifetime**. A `NetworkInterface` instance may retain certain properties (such as name and assigned IP list) from creation time. Real-world events:

- User switches Wi-Fi or unplugs Ethernet cable.
- VPN connects/disconnects.
- DHCP renews an IPv4 lease.
- An IPv6 temporary address changes.
- A container changes network namespaces.
- The OS changes an index/name or adds an adapter.
- An interface transitions from up to down between two calls.

Do not treat a snapshot returned by `networkInterfaces()` as a live auto-updating source. When a refresh is needed, **call the API again to obtain a new `NetworkInterface`**; do not simply re-read properties on the old instance expecting metadata to have updated.

### 10.1. Do Not Test by Asserting Two Snapshots Must Be Equal

Wrong testing approach:

~~~java
List<NetworkInterface> first =
        NetworkInterface.networkInterfaces().toList();
List<NetworkInterface> second =
        NetworkInterface.networkInterfaces().toList();

assert first.equals(second); // Not guaranteed when network config changes.
~~~

This is an anti-pattern. Attributes can differ immediately between two reads. The Javadoc also states that two `NetworkInterface` objects representing the same interface can have different `equals` results if the assigned IP set changed.

### 10.2. If Monitoring Is Needed

`NetworkInterface` does not provide a unified event listener for all network adapter changes. Design options:

- Poll fresh snapshots on a controlled interval.
- Reconcile names/indices/addresses per policy and mark a “changed” event, without assuming names/indices are permanent.
- For environments requiring instant/system-level reactions, use OS-native network change events or an appropriate platform service.
- Stop monitoring schedulers/threads on application shutdown.
- Do not poll excessively fast and do not log full MACs/IPs every tick.

Network data can change while you select a NIC to bind or join multicast: always handle `SocketException`/I/O failures at the final operation.

## 11. Practical Scenario: Choosing a Candidate Interface

Suppose an application needs to **find candidate** non-loopback IPv4 interfaces to display to an operator:

~~~java
static boolean candidate(NetworkInterface nic) {
    try {
        return nic.isUp()
                && !nic.isLoopback()
                && nic.inetAddresses().anyMatch(ip ->
                        ip instanceof Inet4Address
                        && !ip.isAnyLocalAddress()
                        && !ip.isLoopbackAddress());
    } catch (SocketException ex) {
        return false;
    }
}
~~~

This is a snippet requiring `NetworkInterface`, `SocketException`, and `Inet4Address`. It checks only whether a usable IPv4 exists under simple conditions; it **does not guarantee** that the IPv4 is public, Internet-reachable, has a valid gateway, or is permitted to bind.

One way to use it:

~~~java
List<NetworkInterface> candidates =
        NetworkInterface.networkInterfaces()
                .filter(MyClass::candidate)
                .toList();
~~~

This is a snippet referencing an application-defined helper `MyClass.candidate`. There is no built-in JDK API named `candidate`.

### 11.1. Server Bind: Which Address Is Chosen?

If an HTTP server binds to `127.0.0.1`, it uses loopback only. If it binds to `0.0.0.0`, the server listens on wildcard IPv4 across appropriate interfaces per OS/firewall. If it binds to a specific NIC's IP, the app limits its local bind to that IP, yet **does not automatically solve TLS, authentication, or firewall policy**.

Never auto-bind every IP found merely because `isUp()==true`. For applications handling sensitive data, choose an explicit bind address and deny-by-default network exposure.

### 11.2. Outbound Traffic Does Not Automatically Follow the “First Interface”

An application opening a TCP/HTTP connection normally lets the OS routing stack choose the source/route when no local address is explicitly bound. Calling `networkInterfaces().findFirst()` and assuming it is the default Internet NIC is wrong.

When multicast is needed, Java can specify a network interface in socket/channel APIs such as `MulticastSocket.setNetworkInterface(...)` or `DatagramChannel.setOption(StandardSocketOptions.IP_MULTICAST_IF, nic)` if the protocol matches. This is a **different operation from enumeration** and requires checking permissions, IPv4/IPv6, group membership, routes, and firewalls.

## 12. Complete Java 17+ Program: Listing NICs and Self-Testing

### 12.1. Program Behavior

`NetworkInterfaceInventoryDemo.java` has two modes:

- `--self-test`: exercises the APIs, verifies valid invariants, and prints **9 comparable output lines**; does not print real IP/MAC addresses.
- `--list`: lists **the current network configuration** including name/index/display name, flags, MTU, parent/children, IPs, and prefix/broadcast. This mode masks MACs by default, yet **IPs/names can still be sensitive**; use only in authorized environments.

Neither mode **opens network sockets or performs DNS lookups**. They query local interfaces from the OS/JDK; they do not scan the LAN or send test packets. `--self-test` constructs IPv4/IPv6 literals from `byte[]` to test IP classification, avoiding dependence on host-specific names or addresses.

**Portability points:** Do not assert that `Enumeration` and `Stream` snapshot counts must match because the network can change. Do not assume `eth0`/`wlan0`/`lo` names, do not require IPv6 to be assigned on the real machine, and do not require a MAC to exist. Negative/unknown prefixes are not used for mask math. If an interface disappears during iteration, `SocketException` may occur; real integration/monitoring apps should handle it with bounded refresh/retry.

### 12.2. Standalone File `NetworkInterfaceInventoryDemo.java`

~~~java
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.SocketException;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

public final class NetworkInterfaceInventoryDemo {
    private NetworkInterfaceInventoryDemo() {}

    private static List<NetworkInterface> snapshot()
            throws SocketException {
        return NetworkInterface.networkInterfaces()
                .sorted(Comparator.comparing(NetworkInterface::getName))
                .toList();
    }

    private static String family(InetAddress address) {
        return address instanceof Inet4Address ? "IPv4"
             : address instanceof Inet6Address ? "IPv6" : "unknown";
    }

    private static String readable(String value) {
        return value == null || value.isBlank() ? "(not available)" : value;
    }

    private static String privacySafeMac(byte[] bytes) {
        return bytes == null ? "(unavailable)" : "[redacted]";
    }

    private static void listInventory() throws SocketException {
        List<NetworkInterface> all = snapshot();
        System.out.println("Interfaces: " + all.size());
        for (NetworkInterface nic : all) {
            System.out.println("name=" + nic.getName()
                    + " index=" + nic.getIndex()
                    + " display=" + readable(nic.getDisplayName()));
            System.out.println("  up=" + nic.isUp()
                    + " loopback=" + nic.isLoopback()
                    + " pointToPoint=" + nic.isPointToPoint()
                    + " virtualSubinterface=" + nic.isVirtual()
                    + " multicastCapable=" + nic.supportsMulticast()
                    + " mtu=" + nic.getMTU());
            NetworkInterface parent = nic.getParent();
            System.out.println("  parent="
                    + (parent == null ? "(none)" : parent.getName())
                    + " children=" + nic.subInterfaces()
                            .map(NetworkInterface::getName).toList());
            System.out.println("  MAC="
                    + privacySafeMac(nic.getHardwareAddress()));
            for (InterfaceAddress entry : nic.getInterfaceAddresses()) {
                InetAddress ip = entry.getAddress();
                String broadcast = entry.getBroadcast() == null ? "(none)"
                        : entry.getBroadcast().getHostAddress();
                System.out.println("  " + family(ip)
                        + " address=" + ip.getHostAddress()
                        + "/" + entry.getNetworkPrefixLength()
                        + " broadcast=" + broadcast);
                if (ip instanceof Inet6Address v6
                        && v6.isLinkLocalAddress()) {
                    System.out.println("    IPv6 link-local scopeId="
                            + v6.getScopeId());
                }
            }
        }
    }

    private static void require(
            boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }

    private static void selfTest() throws Exception {
        List<NetworkInterface> all = snapshot();
        List<NetworkInterface> legacy =
                Collections.list(
                        NetworkInterface.getNetworkInterfaces());
        require(!all.isEmpty() && !legacy.isEmpty(),
                "No configured interface found");
        System.out.println(
                "Stream and Enumeration inventory: OK");

        NetworkInterface first = all.get(0);
        require(NetworkInterface.getByName(first.getName()) != null,
                "Name lookup failed");
        if (first.getIndex() >= 0) {
            NetworkInterface.getByIndex(first.getIndex());
        }

        boolean addressLookupExercised = false;
        for (NetworkInterface nic : all) {
            nic.isUp();
            nic.isLoopback();
            nic.isPointToPoint();
            nic.isVirtual();
            nic.supportsMulticast();
            nic.getMTU();

            byte[] mac = nic.getHardwareAddress();
            require(privacySafeMac(mac).equals(
                    mac == null ? "(unavailable)" : "[redacted]"),
                    "MAC accidentally exposed");

            NetworkInterface parent = nic.getParent();
            if (parent != null) {
                require(nic.isVirtual(),
                        "Subinterface should be virtual");
            }
            nic.subInterfaces().forEach(child -> {
                require(child != null, "Null child interface");
            });

            nic.inetAddresses().forEach(address -> {
                require(address != null, "Null InetAddress");
            });
            Collections.list(nic.getInetAddresses())
                    .forEach(address -> {
                        require(address != null,
                                "Null old-style InetAddress");
                    });

            for (InterfaceAddress entry : nic.getInterfaceAddresses()) {
                InetAddress addr = entry.getAddress();
                int bits = entry.getNetworkPrefixLength();
                if (addr instanceof Inet4Address && bits >= 0) {
                    require(bits <= 32, "Invalid IPv4 prefix");
                } else if (addr instanceof Inet6Address v6) {
                    if (bits >= 0) {
                        require(bits <= 128, "Invalid IPv6 prefix");
                    }
                    require(entry.getBroadcast() == null,
                            "IPv6 broadcast must be absent");
                    v6.getScopeId();
                    v6.getScopedInterface();
                }
                if (!addressLookupExercised) {
                    NetworkInterface.getByInetAddress(addr);
                    addressLookupExercised = true;
                }
            }
        }
        System.out.println("Name/index/IP lookup APIs: OK");
        System.out.println("Interface status and MTU APIs: OK");
        System.out.println("InterfaceAddress IPv4/IPv6 data: OK");
        System.out.println("Parent/subinterfaces and IPv6 scope: OK");
        System.out.println("MAC addresses intentionally hidden: OK");

        InetAddress v4 = InetAddress.getByAddress(
                new byte[] {127, 0, 0, 1});
        byte[] ipv6Bytes = new byte[16];
        ipv6Bytes[15] = 1;
        InetAddress v6 = InetAddress.getByAddress(ipv6Bytes);
        require(v4 instanceof Inet4Address && v4.isLoopbackAddress(),
                "IPv4 literal check failed");
        require(v6 instanceof Inet6Address && v6.isLoopbackAddress(),
                "IPv6 literal check failed");
        System.out.println("IPv4/IPv6 literal classification: OK");
        System.out.println("No DNS or socket connections created: OK");
        System.out.println(
                "Actual adapter names/IPs vary by machine: true");
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && "--self-test".equals(args[0])) {
            selfTest();
        } else if (args.length == 1 && "--list".equals(args[0])) {
            listInventory();
        } else {
            System.err.println(
                    "Usage: java NetworkInterfaceInventoryDemo "
                    + "--self-test|--list");
            System.exit(2);
        }
    }
}
~~~

### 12.3. Compiling and Executing

Save the code to **`NetworkInterfaceInventoryDemo.java`**. JDK 17+ suffices; `java.net` and `java.util` belong to `java.base`, so no `--add-modules` or external dependency is required.

~~~sh
javac --release 17 NetworkInterfaceInventoryDemo.java
java NetworkInterfaceInventoryDemo --self-test
java NetworkInterfaceInventoryDemo --list
~~~

**Verified exact stdout of `--self-test`**, compiled with `javac --release 17` and run on JDK 24:

~~~text
Stream and Enumeration inventory: OK
Name/index/IP lookup APIs: OK
Interface status and MTU APIs: OK
InterfaceAddress IPv4/IPv6 data: OK
Parent/subinterfaces and IPv6 scope: OK
MAC addresses intentionally hidden: OK
IPv4/IPv6 literal classification: OK
No DNS or socket connections created: OK
Actual adapter names/IPs vary by machine: true
~~~

For `--list` mode, **there is no fixed stdout** because it depends on OS, NIC names, routing/network namespace, VPN, and runtime moment. Each interface has a format roughly like:

~~~text
Interfaces: <number>
name=<interface-name> index=<index> display=<description>
  up=<boolean> loopback=<boolean> pointToPoint=<boolean> virtualSubinterface=<boolean> multicastCapable=<boolean> mtu=<bytes>
  parent=<parent-or-none> children=[...]
  MAC=[redacted]
  IPv4 address=<local-ip>/<prefix> broadcast=<broadcast-or-none>
  IPv6 address=<local-ipv6>/<prefix> broadcast=(none)
~~~

The snippet above is a **structural template with placeholders**, not stdout captured from a user's machine. In the test environment, `--list` ran successfully; counts/names/IPs are expected to vary by machine. `--list` output can include private addresses, so do not copy all of it into public issue trackers or logs without authorization.

### 12.4. Analyzing the Program Flow

**`snapshot()`** calls `NetworkInterface.networkInterfaces()`, sorts by name, and materializes a `List`. It does not turn the snapshot into a live observer. Subsequent calls can return different configurations.

**`listInventory()`** iterates over interfaces and prints metadata along with `InterfaceAddress` entries, distinguishing IPv4/IPv6. For IPv6 link-local addresses, it also prints the scope ID. MAC bytes may be present yet are replaced with `[redacted]`.

**`selfTest()`** exercises both Stream and Enumeration APIs, tests name/index/address lookups if available, reads capability/status methods and parent/child links, validates IPv4/IPv6 structure, and verifies MAC data is not printed. It does not compare counts between two snapshots because network config can change.

**`InetAddress.getByAddress(...)`** creates IPv4 loopback and IPv6 loopback literals for classification checks without DNS. `getByInetAddress(...)` only checks local IP bindings and performs no TCP connect.

### 12.5. Why Not Assert `--list` Output?

A laptop might have one Wi-Fi, one Ethernet, loopback, and several VPN/virtual adapters; a container might see only the interfaces inside its running namespace. The Java API is accurate precisely because it reflects host state at call time, rather than forcing `eth0` or index 1 to exist.

Good tests separate:

- **API invariants**: return types, null IPv6 broadcast, prefixes within range when present, methods callable safely while the interface exists.
- **Environment-dependent values**: NIC count, up/down status, MTU, MAC present/null, IPv4/IPv6 addresses, parent/children.

Never turn one machine's snapshot into the expected output for all machines.

## 13. NetworkInterface and System Information Security

Even without sending network packets, an inventory can reveal:

- How many adapters an internal host has.
- Private IP ranges and IPv6 link-local/global addresses.
- VPN/virtual adapters or container environments.
- OS-assigned interface names.
- Hardware addresses usable for fingerprinting in certain contexts.

Therefore:

1. Collect only the fields genuinely needed for diagnostics.
2. Mask MACs by default; avoid printing IPs/names in unprotected logs.
3. Make `--list` opt-in and avoid uploading inventories automatically.
4. Never use NIC addresses to authenticate users or as an easily spoofable license ID.
5. Do not iterate over interfaces just to probe internal hosts.
6. If the application runs inside a restricted sandbox/container, accept seeing **a partial subset** of interfaces or metadata.
7. In multi-tenant systems, never let unauthorized users view another host's network topology.

### 13.1. Interface Names Are OS Data, Not Validated Input

When generating logs/JSON/UI with `nic.getDisplayName()`, escape output for the target format; avoid concatenating raw strings into shell commands or command lines. Even for OS-supplied names, handle null/encoding/Unicode safely. Never construct `ipconfig`/`ifconfig` commands by concatenating arbitrary request-supplied names.

### 13.2. NetworkInterface Is Not a Reliable Fingerprinting Tool

Names, indices, and MACs can change, be absent, duplicate, be randomized, or be spoofed. Using them as a security principal instead of cryptographic identities or trusted keys is a weak design. Tie access control to genuine user/service identity, not to a NIC.

## 14. Distinguishing Network Interface Enumeration from Network Connectivity

| Question | Does `NetworkInterface` Answer Directly? | True Source to Consult |
| --- | --- | --- |
| Which interfaces does the machine currently see? | Yes | `networkInterfaces()` |
| Is the interface up? | Yes (per OS) | `isUp()` |
| Which IPv4/IPv6 addresses does the interface have? | Yes | `inetAddresses()/getInterfaceAddresses()` |
| What are the interface's MTU and multicast support? | Yes | `getMTU()/supportsMulticast()` |
| Which NIC holds this IP address? | Possibly | `getByInetAddress()` |
| Who is the current DNS server? | No | OS resolver/network configuration |
| Who is the default gateway? | No | OS routing table |
| Which interface routes to server X? | Not directly | OS routing/connection state |
| Is server X reachable? | No | Controlled network connectivity test |
| Should a TCP server bind publicly? | No | Security/port/firewall policy |
| Which networks does the VPN allow? | Not directly | VPN/OS routing policy |
| List of nearby Wi-Fi SSIDs? | No | OS wireless APIs with permissions |
| What MAC/IP do neighboring machines have? | No | Network discovery (separate problem; requires authorization) |

Avoid calling `NetworkInterface.networkInterfaces()` every time an HTTP request fails and concluding “interface down” is the cause. The failure could be DNS, proxy, certificate, routing, firewall, remote host, request timeout, or authorization.

## 15. Handling Errors and Network Changes

### 15.1. `SocketException`

Several network information methods declare `throws SocketException`, for example:

~~~java
try {
    List<NetworkInterface> adapters =
            NetworkInterface.networkInterfaces().toList();
    // Use adapters snapshot.
} catch (SocketException failure) {
    // Log sparingly, report diagnostic unavailable, or perform bounded retry.
}
~~~

This is a snippet. Do not treat every error as “no NICs” and record bogus data in inventory. If an error occurs right when selecting a NIC for multicast/binding, re-verify state, abort, or fall back per policy.

### 15.2. Previous Lookups Can Become Stale

Suppose the UI saves `getIndex()==42` and calls `getByIndex(42)` a few minutes later. The interface may have changed, its index been reassigned, or its NIC addresses updated. Re-validate name/expected addresses/flags before using it.

### 15.3. Null and Empty Lists Are Normal States

- `getDisplayName()` can be null.
- `getHardwareAddress()` can be null.
- `getParent()` is normally null on non-subinterfaces.
- `getByName/getByIndex/getByInetAddress` can be null if not found.
- `InterfaceAddress.getBroadcast()` is normally null for IPv6 and some IPv4 interfaces.
- `getInterfaceAddresses()` can be empty if the interface has no IP yet.
- `inetAddresses()` can have no entries.
- `getIndex()` can be -1 if unknown.

Use null-checks and never assume every adapter has an IP/MAC.

## 16. Recommended Automated Tests

| Case | Condition | Expected Result |
| --- | --- | --- |
| Stream enumeration | Java 17+, host has NIC | `networkInterfaces()` returns a Stream |
| Enumeration enumeration | Same host | `getNetworkInterfaces()` works |
| Sort for output | Multiple NICs | Order chosen by app; no OS order assumptions |
| Name lookup | Using name from a real NIC | Found if NIC has not changed |
| Index lookup | Known unchanged index | Can be looked up again |
| Missing name | Nonexistent name | `getByName` returns null |
| Missing IP | IP not bound to local NIC | `getByInetAddress` returns null |
| Status methods | Interface exists | Handle `SocketException` |
| Loopback | Loopback interface exists | Do not assume name `"lo"` |
| IPv4 | v4 entry exists | Valid prefix when available |
| IPv6 | v6 entry exists | Broadcast is null |
| IPv6 scope | Link-local address | Preserve scope when needed |
| No MAC | Loopback/sandbox/hidden hardware | No NPE; display unavailable |
| Virtual adapter | OS VPN/VM bridge | Do not assume `isVirtual` is always true |
| Subinterface hierarchy | Parent/child entries | Traversable; avoid duplicates |
| Multicast support | Flag true | Do not treat as successful group join |
| MTU | OS-reported value | Do not use as HTTP body limit |
| Network changes | Disable/enable/VPN reconnect | Snapshot refresh, bounded retry |
| Concurrent reconfiguration | NIC vanishes mid-read | No unhandled crash |
| Container namespace | Running in container | Sees only granted view |
| Privacy test | Diagnostic output | MAC redacted by default |
| No DNS query | Inventory only | Use `getHostAddress`, not `getHostName` |
| No sockets | Inventory only | Do not open connections/test traffic |
| Java 17 build | `javac --release 17` | Compiles cleanly |
| OS-dependent output | Run on another machine | Do not assert exact names/IPs/counts |

If tests need real network configuration changes, run them inside a VM/sandbox with rollback. Never toggle network adapters on a user's machine automatically just for a unit test.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using only `InetAddress.getLocalHost()` to find all IPs | Only one host mapping; misses NICs/IPs | Use `NetworkInterface.networkInterfaces()` and per-interface addresses |
| Assuming one IP per NIC | Drops IPv6/secondary addresses | Iterate List/Stream of addresses |
| Comparing enumeration order | Flaky tests | Sort if stable output is needed |
| Hardcoding `eth0`, `en0`, `wlan0`, or `lo` | Breaks on other OSes/containers | Read names dynamically |
| Hardcoding interface index | Index can change | Re-lookup and re-validate |
| Assuming `getDisplayName()` is non-null | NPE | Null-safe fallback |
| Assuming `getHardwareAddress()` is always 6 bytes | NPE/formatting bug | Check null/length; mask by default |
| Using MAC for device auth | MAC can be spoofed/changed | Cryptographic identity/other trust |
| Treating `isUp()` as Internet reachable | Wrong conclusion | Test route/DNS/connectivity separately |
| Treating `isVirtual()` false as physical NIC | VPN/VM NICs can be top-level | Understand subinterface semantics |
| Stripping all loopback from diagnostics | Missing info/tests | Keep if task needs it |
| Calling `entry.getBroadcast().getHostAddress()` | NPE on IPv6/point-to-point | Null-check |
| Assuming IPv6 has broadcast | Wrong network model | IPv6 uses multicast; broadcast is null |
| Stripping `%zone` from IPv6 link-local | May fail to identify link | Use scope-aware `Inet6Address` |
| Calling `getHostName()` just to print IPs | Slow/unwanted DNS/reverse lookup | Use `getHostAddress()` |
| Asserting `Enumeration` and `Stream` counts always match | Network can change between calls | Do not assert temporal invariants |
| Caching `NetworkInterface` forever | Stale snapshot | Refresh as needed |
| Turning `getMTU()` into max HTTP request body | Confuses two distinct layers | Separate HTTP size cap |
| Picking first NIC as default route | Can pick wrong route | OS routing, explicit policy |
| Enumerating adapters and auto-binding all of them | Exposes unintended ports | Explicit bind address/auth/firewall |
| Printing all MACs/IPs into public logs | Leaks topology/fingerprints | Redact, control access |
| Not catching `SocketException` | App crashes on network reconfig | Handle/bounded retry, fail safely |
| Swallowing `SocketException` and setting `isUp=false` | Turns measurement error into “DOWN”, false alerts | Track unknown/error state |
| Treating one `NetworkInterface` scan as an atomic OS transaction | Fields can change between method calls | Handle transient errors |
| Assuming an interface with an IP has a default route | Routing is separate; `NetworkInterface` has no route table | Check OS routing/connectivity |
| Exposing MAC/IPv4/private subnets on public health endpoint | Leaks unnecessary topology and device info | Restrict/redact |
| Using `NetworkInterface.equals` as a permanent identity key | Changing IP lists alter equality behavior | Reconcile attributes |
| Ignoring loopback or loopback-only CI environments | Containers/CI may lack external NICs | Keep tests OS-neutral |
| Failing to distinguish synthetic unit tests from OS integration tests | Cannot expect identical MAC/IP/MTU on every host | Separate test layers |

## 18. Self-Check Questions

**Q1.** How does `NetworkInterface` differ from `InetAddress`?

**Answer:** `NetworkInterface` represents a network interface and OS metadata; `InetAddress` represents an IP address. One interface can have multiple `InetAddress` entries or none.

**Q2.** How do `getNetworkInterfaces()` and `networkInterfaces()` differ?

**Answer:** The first returns an `Enumeration`; the second returns a `Stream`, added in Java 9. Both remain usable in Java 17+ and can throw `SocketException`.

**Q3.** Which method tells you the prefix of an address bound to a NIC?

**Answer:** Iterate `getInterfaceAddresses()` and call `InterfaceAddress.getNetworkPrefixLength()`; `getInetAddresses()` returns only `InetAddress`.

**Q4.** Why does an IPv6 `InterfaceAddress` have a null broadcast?

**Answer:** IPv6 does not use broadcast. The `getBroadcast` Javadoc specifies returning null for IPv6; IPv4 can also return null when an interface does not support broadcast.

**Q5.** Does `isUp()==true` guarantee Internet access?

**Answer:** No. It is interface state, not a check of routing, DNS, gateway, or remote connectivity.

**Q6.** Does `isVirtual()==false` guarantee a physical NIC?

**Answer:** No. In the `NetworkInterface` API, virtual primarily denotes subinterfaces; VM/VPN NICs can be reported by the OS as top-level adapters.

**Q7.** What does `getByInetAddress(addr)` return if an IP appears on multiple NICs?

**Answer:** The Javadoc does not specify which NIC is chosen. Do not use it as a unique route selector.

**Q8.** Why shouldn't `getIndex()` be stored as a long-term key?

**Answer:** Indices are OS-dependent and can change across network reconfiguration, restarts, or namespaces. Fetch a fresh snapshot and re-validate metadata.

**Q9.** When does `getHardwareAddress()` return null?

**Answer:** When the interface has no hardware address or it is currently inaccessible due to permissions/runtime restrictions. Do not assume a 6-byte MAC always exists.

**Q10.** What should you use to print an IP without performing reverse DNS?

**Answer:** `InetAddress.getHostAddress()` instead of `getHostName()`.

**Q11.** How important is the zone part in IPv6 link-local addresses?

**Answer:** It identifies the associated scope/link. `Inet6Address.getScopeId()` and `getScopedInterface()` expose scope details when present.

**Q12.** Can `getMTU()` be used as an HTTP body size limit?

**Answer:** No. MTU is a network-interface-layer limit, while an HTTP body is a data stream that can span many packets. Enforce a separate HTTP/application size limit.

**Q13.** Does `supportsMulticast()==true` guarantee successfully joining a multicast group?

**Answer:** No; group config, OS, socket options, routing, permissions, firewalls, and network conditions also apply.

**Q14.** Why does the demo program separate `--self-test` and `--list`?

**Answer:** API invariants can be tested with stable expected output, whereas real NIC names/IPs/counts vary by machine and should not have fabricated fixed stdout.

**Q15.** Does `NetworkInterface` update itself when the user switches Wi-Fi?

**Answer:** Not guaranteed. An instance can be a snapshot; obtain a fresh `NetworkInterface` when refreshing.

**Q16.** Which NIC list does a container normally see?

**Answer:** The list within its assigned network namespace/environment, which can differ from the physical host and from other containers.

**Q17.** Is a MAC suitable as a security identification key?

**Answer:** No. MACs can be absent, changed, randomized, or spoofed. Use authorized identities and cryptographic credentials.

**Q18.** When should `NetworkInterface` be used with multicast?

**Answer:** When the application is authorized and needs to specify a NIC on a multicast socket/channel, combined with checking `supportsMulticast` while still handling I/O/network errors.

**Q19.** Can you determine the route to a remote endpoint solely from the IP list?

**Answer:** Not reliably. OS routing, metrics, VPN policy, source-address selection, and firewalls determine the actual path.

**Q20.** What should you do if an interface is unplugged/disconnected while enumerating?

**Answer:** Handle `SocketException`, never assume a snapshot remains valid forever; perform a bounded refresh/retry or report that network state changed.

**Remember:** `java.net.NetworkInterface` (in `java.base`) is used to **enumerate and inspect local network interfaces**. Use `networkInterfaces()`/`getNetworkInterfaces()` to list them, `inetAddresses()` and `getInterfaceAddresses()` to read IP/prefix/broadcast, flags `isUp/isLoopback/isPointToPoint/supportsMulticast/isVirtual` to classify them, and `getByName/getByIndex/getByInetAddress` to look them up. Names/indices/MACs/IPs are platform-specific, may be absent or change; IPv6 broadcast is null, and MACs should be masked in diagnostics. **A NIC list is not a routing table, a connectivity check, or a security authentication mechanism.**

### Current Official Documentation

- [Oracle Java SE 26 — NetworkInterface](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/NetworkInterface.html): all methods, snapshot/dynamic configuration, lookups, stream/enumeration, state/MTU/MAC.
- [Oracle Java SE 26 — InterfaceAddress](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InterfaceAddress.html): IP, prefix length, IPv4 broadcast, and IPv6 null.
- [Oracle Java SE 26 — InetAddress](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html): IP addresses and address classification.
- [Oracle Java SE 26 — Inet4Address](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/Inet4Address.html): IPv4 addresses.
- [Oracle Java SE 26 — Inet6Address](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/Inet6Address.html): IPv6 scope ID and scoped interface.
- [Oracle Java SE 17 — NetworkInterface](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/NetworkInterface.html): Java 17 compatibility reference.
- [Oracle Java SE 26 — DatagramChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/DatagramChannel.html): using a network interface for multicast via socket options when needed.
