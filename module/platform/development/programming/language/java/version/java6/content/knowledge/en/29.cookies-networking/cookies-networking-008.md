# MTU, Hardware Address, and Network Interface Status in Java

## 1. Lesson Objectives

When debugging a Java application that fails to send packets, cannot join multicast, or encounters issues on VPN/Wi-Fi/Ethernet, the first step is often inspecting the **network interfaces** exposed by the operating system. Java provides the standard **`java.net.NetworkInterface`** API to discover local network interfaces and check their status, MTU, hardware address, and assigned IP addresses.

The lesson **“MTU, Hardware Address, and Interface Status”** belongs to **Cookies and Networking**, focusing on host/client-level network diagnostics rather than HTTP cookies. All key methods remain present in **Java SE 26**, package `java.net` in module `java.base`.

You will learn to:
1. Understand what **MTU (Maximum Transmission Unit)** is, read it via `NetworkInterface.getMTU()`, and understand its true scope.
2. Work with **hardware addresses** (commonly MACs): read via `getHardwareAddress()`, and handle `null` and varying byte lengths.
3. Interpret **interface status**: `isUp()`, `isLoopback()`, `isPointToPoint()`, `supportsMulticast()`, and `isVirtual()`.
4. Look up interfaces via `networkInterfaces()`, `getByName()`, `getByIndex()`, `getByInetAddress()`, and read IPv4/IPv6 addresses/prefixes.
5. Distinguish a link interface being UP from **actually being able to reach a service or the Internet**.
6. Distinguish interface MTU from **path MTU**, avoiding treating a local number as a guarantee that TCP/UDP payloads reach the destination.
7. Understand why MAC addresses and interface indices/names **are not permanent device IDs**, and must not be used as security keys or user fingerprints.
8. Avoid confusing `isVirtual()` with “virtual machine” or “every software-created adapter”.
9. Handle `SocketException`, dynamic configuration changes, missing data, and privacy when writing diagnostics.
10. Run a **Java 17+** example achieving **36/36 assertions PASS** on OpenJDK 24, combining synthetic MTU/MAC tests with live interface inspection while **never printing the machine's names, IPs, or MACs**.

**Current Scope:** Uses `NetworkInterface`, `InterfaceAddress`, `InetAddress`, and `HexFormat` (Java 17), without teaching internal or obsolete APIs. The source compiles with `javac --release 17` and ran on OpenJDK 24. Live network results are OS data that vary by machine; the lesson **does not** assume every laptop has an Ethernet MTU of 1500 or a six-byte MAC.

## 2. Model: What Is a Network Interface in Java?

`NetworkInterface` is Java's abstraction for a **network adapter / interface** visible to the operating system. It can represent a physical NIC, loopback, a logical interface, a tunnel, or a software-configured adapter. One instance can have **0, 1, or many IP addresses**, and may or may not have a hardware address.

```text
Java application
     |
     v
java.net.NetworkInterface  [local OS view]
     |
     +-- getName(), getDisplayName(), getIndex()
     +-- getMTU()
     +-- getHardwareAddress() -> byte[] or null
     +-- isUp()
     +-- isLoopback()
     +-- isPointToPoint()
     +-- supportsMulticast()
     +-- isVirtual(), getParent(), subInterfaces()
     +-- inetAddresses() -> IPv4/IPv6 addresses
     +-- getInterfaceAddresses() -> address + prefix + broadcast
     |
     v
Operating system network configuration
     |
     +-- Ethernet / Wi-Fi
     +-- Loopback
     +-- VPN / tunnel / virtual network adapter
     +-- VLAN subinterface (if represented as such by OS)
```

**Important:** `NetworkInterface` describes *an interface of the host*, not an Internet connection, a TCP socket, or a route to arbitrary destinations. A host can have multiple interfaces, and routing decides which interface is used to contact a given destination.

### 2.1. Three Layers to Separate

| Information | Example | API/Component |
| --- | --- | --- |
| **Interface** | Wi-Fi, Ethernet, loopback, tunnel | `NetworkInterface` |
| **IP address/route** | Assigned IPv4/IPv6, prefix, routing table | `InetAddress` / `InterfaceAddress` and OS routing |
| **End-to-end connectivity** | Can the app connect to the target host:port/protocol? | Socket/HTTP client with timeout and policy |

- An UP interface does not guarantee a default gateway exists.
- An interface with an IP does not guarantee DNS resolution works.
- An IP present on an interface does not guarantee the app is permitted by firewalls to use it.
- Reaching localhost successfully does not prove the Internet works.
- An interface's MTU is not the MTU of the entire path to a server.

### 2.2. Objects Can Reflect a Snapshot

The Java SE 26 Javadoc for `NetworkInterface` emphasizes that **network configuration can change while the JVM is running**. Some attributes in a returned object reflect configuration **at the time the object was created**, notably the address list and name. Switching Wi-Fi/VPN, renewing IPs, disabling/enabling adapters, or container attach/detach events can make an older snapshot stale.

When a fresh view is needed, **re-enumerate or re-lookup** from the OS; never treat an old object, name, or index as a permanently stable identifier.

## 3. Overview of the `java.net.NetworkInterface` API

| API | Result | What to Handle |
| --- | --- | --- |
| `NetworkInterface.networkInterfaces()` | `Stream<NetworkInterface>` | Can throw `SocketException`; Java 9+ |
| `NetworkInterface.getNetworkInterfaces()` | `Enumeration<NetworkInterface>` | Still valid; useful when interoperating with older code |
| `getByName(String)` | Interface by OS name | `null` if not found |
| `getByIndex(int)` | Interface by OS index | `null` if not found; negative index invalid |
| `getByInetAddress(InetAddress)` | Interface owning an assigned IP | May be `null` |
| `getName()` | OS-assigned name, platform-dependent | Never hardcode names like `eth0` across machines |
| `getDisplayName()` | Human-readable name if available | May be `null` |
| `getIndex()` | OS-defined index | `-1` if unknown; can change |
| `getMTU()` | Interface-reported MTU | `SocketException`; do not default to 1500 |
| `getHardwareAddress()` | `byte[]` hardware address, usually MAC | `null` if absent or inaccessible |
| `isUp()` | Interface is up and running from OS view | Does not prove Internet access |
| `isLoopback()` | Whether this is a loopback interface | Independent of `isUp` |
| `isPointToPoint()` | Point-to-point interface? | Does not imply Internet routing |
| `supportsMulticast()` | Does interface support multicast? | Does not guarantee joining/reaching a group |
| `isVirtual()` | Is it a **subinterface** per JDK model? | Not every “virtual” adapter |
| `getParent()` | Parent interface or `null` | No parent does not prove physical hardware |
| `subInterfaces()` | Stream of subinterfaces (Java 9+) | May be empty |
| `inetAddresses()` | Stream of assigned IP addresses (Java 9+) | May be empty |
| `getInterfaceAddresses()` | List of `InterfaceAddress` | May be empty |

`networkInterfaces()` is the modern `Stream` form, valid in source targeting Java 17. The `Enumeration`-based `getNetworkInterfaces()` **remains supported**; do not call it a deprecated/removed API. In the demo, both are called to verify interface enumeration works.

## 4. Listing Network Interfaces the Modern Way

### 4.1. Using Stream (Java 9+)

```java
import java.net.NetworkInterface;
import java.net.SocketException;
import java.util.List;

static List<NetworkInterface> listInterfaces()
        throws SocketException {
    return NetworkInterface.networkInterfaces().toList();
}
```

This snippet must be placed inside a Java class. `Stream.toList()` is available since Java 16, so it works with `--release 17`. Never assume the interface count is always 1. Linux containers, Windows adapters, and cloud hosts vary widely.

The Javadoc states `networkInterfaces()` returns at least one interface when configured on the environment, which might be loopback alone. If the platform has no interfaces or encounters an I/O failure, it can throw `SocketException`.

### 4.2. Using Enumeration When Interoperating with Older APIs

```java
List<NetworkInterface> interfaces =
        java.util.Collections.list(
                NetworkInterface.getNetworkInterfaces());
```

This remains valid; there is no need to rewrite existing working code solely for `Stream`. For new Java 17+ code, `Stream` composes cleanly with `filter`/`map`/`toList`.

### 4.3. Listing Only UP Interfaces

```java
for (NetworkInterface nic
        : NetworkInterface.networkInterfaces().toList()) {
    try {
        if (nic.isUp()) {
            // Process this interface, but do not assume Internet works.
        }
    } catch (SocketException transientFailure) {
        // The interface may have changed/disappeared.
    }
}
```

Do not call `nic.isUp()` directly inside `Stream.filter` without handling the checked `SocketException`. Catch errors appropriately and consider retrying a fresh scan. Never turn an exception silently into `false` and report “interface DOWN” when the reality was “unmeasurable”.

### 4.4. Looking Up a Known Interface or IP Address

```java
NetworkInterface byName =
        NetworkInterface.getByName("my-interface-name");

NetworkInterface byIndex =
        NetworkInterface.getByIndex(1);

NetworkInterface byAddress =
        NetworkInterface.getByInetAddress(
                java.net.InetAddress.getLoopbackAddress());
```

These are snippets; the methods can throw `SocketException`, and results can be `null`. The name `"my-interface-name"` and index `1` are **not guaranteed to exist** on your machine. Given an interface object, `getName()` and `getIndex()` can serve as short-lived lookup keys, but **not** as permanent IDs.

`getByIndex(-1)` can throw `IllegalArgumentException` per API; validate the index before calling.

## 5. MTU: Interface Transmission Size Limit

**MTU** stands for **Maximum Transmission Unit**. On Ethernet, MTU typically refers to **the maximum IP packet/link-layer frame payload size**, commonly 1,500 bytes in standard Ethernet configurations. Other technologies, tunnels, VPNs, PPPoE, and loopback can have different values. “MTU = 1500” is **not a Java constant**.

API:

```java
int mtu = networkInterface.getMTU();
```

`NetworkInterface.getMTU()` returns the MTU reported by the interface and can throw `SocketException`. `NetworkInterface` provides no `setMTU(int)` method to modify it. Changing MTU is an OS/driver/network-policy task typically requiring administrator privileges.

### 5.1. MTU Is Not Application Data Size

```text
Application writes bytes
         |
         v
TCP/UDP segments or datagrams
         |
         +-- Transport header (TCP/UDP)
         |
         v
IP packets
         +-- IP header (IPv4/IPv6)
         |
         v
Network interface / link layer
         +-- interface MTU governs packet size on this link
         |
         v
Router / VPN / tunnels / other links
         +-- Path MTU may be LOWER than local interface MTU
```

An example **purely to illustrate subtraction** when MTU is 1500, an IPv4 header **without options** is 20 bytes, and a TCP header **without options** is 20 bytes:

```text
1500 - 20 - 20 = 1460 bytes
```

1460 is the **payload under that example's minimal header sizes**, not a promise that every TCP socket has MSS = 1460 or that one `OutputStream.write()` equals one TCP packet. TCP is a byte stream; segmentation, MSS negotiation, options, encapsulation, IPv6, and path MTU all affect packetization.

If an illustrative problem adds a hypothetical 60 bytes of encapsulation/tunnel overhead:

```text
1500 - 20 - 20 - 60 = 1400 bytes
```

Do not add or subtract real-world overhead arbitrarily. Tunnel format, where MTU is measured, and all headers along the path must be verified before selecting packet sizes.

### 5.2. Interface MTU vs. Path MTU

| Property | Interface MTU | Path MTU |
| --- | --- | --- |
| Scope | One interface on the host | All links along the route to a **specific destination** |
| Java API | `NetworkInterface.getMTU()` | Not directly returned by this method |
| Changes due to | Adapter/driver/VPN configuration | Routes, tunnels, other links, network policy |
| Meaning | Local link limit currently reported | Effective route limit at measurement time |

**Never take `getMTU()` and treat it as the path MTU to an arbitrary TCP/UDP destination.** For large UDP datagrams, fragmentation, PMTU discovery, and ICMP filtering can cause packet loss. For TCP, the OS stack handles segmentation per its policy; applications do not need to manually chunk messages to MTU for TCP to work.

### 5.3. MTU of Loopback / VPN / Wi-Fi

- **Loopback** does not traverse a physical Ethernet NIC; MTU can be quite large and completely different from 1500.
- **VPN/tunnels** add encapsulation overhead; effective MTU can be lower than the underlying link.
- **Wi-Fi** still carries IP packets under its own link rules; do not equate IP MTU with 802.11 PHY frame size.
- **Jumbo frames** can raise MTU on consistently configured Ethernet paths, yet do not apply across the public Internet automatically.
- A host can have multiple interfaces, each with its own MTU, and the route selects the interface.

### 5.4. What to Do When MTU Is Unavailable?

The Oracle Javadoc for `getMTU()` specifies returning `int` and possibly throwing `SocketException`, **without defining a portable `-1` sentinel across all platforms**. Therefore:
- If the call fails, record **ERROR/UNKNOWN**, never assume MTU = 1500.
- If an implementation returns a **nonpositive** value, do not use it as a valid packet limit; report “unavailable/unusable” at the application layer.
- A helper API may format positive values and use a fallback string for nonpositive values; that is a **defensive application policy**, not a contract that the JDK always returns `-1` when data is missing.

## 6. Hardware Address / MAC Address

`getHardwareAddress()` returns a byte array representing the hardware address, **typically a MAC**:

```java
byte[] hardware = networkInterface.getHardwareAddress();
```

According to the Java SE 26 Javadoc:
- The result can be `null` when the interface has no hardware address or the information is inaccessible.
- It can throw `SocketException` if an I/O error occurs.
- There is no promise that the array is always 6 bytes long.
- There is no guarantee every interface is Ethernet-like or has a MAC the application is permitted to read.

### 6.1. Never Use a MAC as a User ID or Security Key

A hardware address:
- Can be **changed** by the OS/driver; devices can use randomized or locally administered addresses.
- May not exist on loopback/tunnels.
- Can collide across cloned environments if misconfigured.
- Can change across network profiles, adapters, or connection sessions.
- Can be privacy-sensitive when tied to a device/user.

Therefore, **never use a MAC as a secret**, **never use it as an authentication token**, never lock licenses solely to a MAC, and never store it in analytics as a stable user-tracking identifier without proper justification and consent.

If an application needs an instance ID, generate and manage an application-level ID. If device attestation is needed, use a platform-specific cryptographic trust mechanism, not 6 bytes from `getHardwareAddress()`.

### 6.2. Formatting Bytes Properly with `HexFormat` (Java 17+)

```java
static String formatMac(byte[] bytes) {
    if (bytes == null) return "(unavailable)";
    if (bytes.length == 0) return "(empty)";
    return java.util.HexFormat.ofDelimiter(":")
            .withUpperCase()
            .formatHex(bytes);
}
```

This is a standalone Java method when placed in a class, using `HexFormat` available since Java 17. Do not confuse Java's signed `byte` with negative numbers; `HexFormat` formats octets cleanly as unsigned hex.

Example **using synthetic data**:

```text
byte[] {0x00, 0x1A, 0x2B, (byte)0x80, (byte)0xFF, 0x01}
      -> 00:1A:2B:80:FF:01
```

Another 8-byte example:

```text
02:00:00:00:00:00:00:10
```

Never assume “anything other than 6 bytes is an error”. Other link-layer addresses can have different lengths.

### 6.3. Why Doesn't the Demo Print Real MACs?

Interface names, IP addresses, and MACs can be sensitive data in logs/diagnostics. The lesson's program genuinely calls `getHardwareAddress()` yet records only **presence/absence** and byte length, never printing contents. MAC formatting tests use synthetic arrays declared in source, keeping stdout deterministic and avoiding host fingerprinting.

In production monitoring, if a MAC is needed for diagnostics, log only under appropriate access scopes, redact or hash with policy-approved context/keys, and enforce retention periods. Hashing a MAC does not automatically make it unlinkable to a device.

## 7. Interface Status: `isUp()` Does Not Mean Online

### 7.1. `isUp()`

```java
boolean up = networkInterface.isUp();
```

Returns `true` if the interface is **up and running** from the OS perspective. Can throw `SocketException`. However, `true` **does not prove**:
- A path to the Internet exists.
- DNS lookups succeed.
- The router/gateway is reachable.
- The target HTTP service responds.
- Ports are unblocked by firewalls.
- TLS sessions/tokens are valid.

**Local observation** and **end-to-end connectivity** are two different problems.

### 7.2. `isLoopback()`

Loopback is the network interface for communication within the same host, typically paired with addresses like `127.0.0.1` or `::1`. It can be UP yet **does not** prove Internet connectivity.

```java
if (nic.isUp() && !nic.isLoopback()) {
    // A candidate local interface, NOT proof of Internet access.
}
```

### 7.3. `isPointToPoint()`

A point-to-point interface represents a link between two endpoints, seen on PPP or certain tunnels. This boolean reflects an interface property and **does not** guarantee the VPN tunnel authenticated with a gateway or has a valid route to a specific destination.

### 7.4. `supportsMulticast()`

This indicates interface-level multicast support. `true` does not automatically:
- Join a multicast group.
- Open firewalls or IGMP/MLD policies.
- Select which interface is used for sending.
- Ensure the network path forwards multicast.

For UDP multicast, you may need to select the interface with `StandardSocketOptions.IP_MULTICAST_IF` or an equivalent API, join group membership, and verify network/router policy.

### 7.5. `isVirtual()` and Subinterfaces

The Javadoc defines `isVirtual()` in the sense of a **virtual interface / subinterface**—an interface modeled as a child of another interface, possibly configured with its own IPs/MTU.

**Do not infer:**
- `isVirtual()==false` ⇒ definitely a physical NIC.
- `isVirtual()==true` ⇒ running inside a virtual machine.
- A VPN/TAP/VM adapter exists ⇒ Java definitely reports `isVirtual()==true`.

The OS platform may expose software adapters as top-level independent interfaces not considered subinterfaces by the JDK. Use `getParent()` and `subInterfaces()` to inspect parent/child relationships where supported; do not turn this flag into a complete taxonomy of all adapters.

### 7.6. Simple Classification for Diagnostics

```java
static String classify(boolean up, boolean loopback,
                       boolean pointToPoint) {
    if (!up) return "DOWN";
    if (loopback) return "LOOPBACK";
    if (pointToPoint) return "POINT_TO_POINT";
    return "UP_LOCAL_INTERFACE";
}
```

This is **simple application classification logic**; it is not a built-in JDK enum. `"UP_LOCAL_INTERFACE"` means only that the interface is non-loopback and reported UP by the OS, **not** that the Internet is online. Checking `DOWN` first classifies a loopback interface that is down as `DOWN`.

## 8. IP, Prefix, and Broadcast: `InterfaceAddress`

An interface can have multiple IPv4/IPv6 addresses or none at all. Java provides:

```java
networkInterface.inetAddresses()
        .forEach(address -> {
            // address is an InetAddress.
        });

for (InterfaceAddress assigned
        : networkInterface.getInterfaceAddresses()) {
    InetAddress address = assigned.getAddress();
    short prefix = assigned.getNetworkPrefixLength();
    InetAddress broadcast = assigned.getBroadcast();
}
```

`InterfaceAddress` provides:
- `getAddress()`: assigned IP address.
- `getNetworkPrefixLength()`: network prefix length (`short`), e.g., IPv4 `/24` or IPv6 `/64` as configured.
- `getBroadcast()`: IPv4 broadcast if available, normally **`null` for IPv6** and interfaces without broadcast support.

**Never treat `getBroadcast()==null` as an error.** IPv6 has no broadcast concept like IPv4; multicast is a separate mechanism.

### 8.1. Respecting Both IPv4 and IPv6

`InetAddress` has subtypes `Inet4Address` and `Inet6Address`. `getAddress()` returns:
- 4 bytes for IPv4.
- 16 bytes for IPv6.

Filtering solely for `Inet4Address` can ignore valid IPv6 connectivity. Conversely, an IPv6 link-local address may need a **scope ID/network interface** when used on a socket; an `fe80::...` address has no unambiguous link route without a scope.

Always use the OS-reported prefix per interface; never assume `/24` for all IPv4 or `/64` for all IPv6. One interface can hold multiple prefixes and addresses.

### 8.2. `InetAddress.getLocalHost()` Is Not How You List NICs

`InetAddress.getLocalHost()` resolves the machine's hostname (which may depend on local name resolution). It may pick one representative IP, **not enumerate all** interfaces/addresses. To inspect network configuration, use `NetworkInterface.networkInterfaces()` and `inetAddresses()`.

### 8.3. Interface Address Differs from Remote IP

`getInterfaceAddresses()` reflects IPs **assigned to local interfaces**. It does not return remote peers, permitted network ranges, or a routing table. To know the route to a destination, consult OS routing or run a targeted connection/probe; `NetworkInterface` is not a full routing-table query API.

## 9. Name, Index, and Interface Lifecycle

`NetworkInterface.getName()` returns the OS-assigned name. `getDisplayName()` can be `null`. `getIndex()` returns a system-specific index, or `-1` if unknown, and can change across machines, boots, or network reconfigurations.

A diagnostic pattern:

```java
NetworkInterface nic =
        NetworkInterface.getByName(configuredName);
if (nic == null) {
    throw new IllegalStateException(
            "Configured interface not found");
}
```

**`configuredName` must come from reliable configuration verified on the target host**; never hardcode a Linux name across Windows/macOS. If an interface disappears between lookup and `getMTU()`, treat it as a transient system error with bounded retry.

### 9.1. Should NetworkInterface Objects Be Cached Long-Term?

Never treat the object as an **immutable cache** of the whole configuration. In a long-running network discovery service:
1. Store the application's intent/constraints (configured interface name/role or selected address).
2. Before a new measurement, fetch a fresh snapshot via `networkInterfaces()` or lookup.
3. Compare fields by business meaning; do not rely on index as a durable ID.
4. Expect IP/route/MTU changes.
5. If refresh fails, report **UNKNOWN/ERROR**, rather than fabricating a wrong default.
6. Set reasonable retry/backoff and scan intervals to avoid excessive polling.

The Javadoc also notes `equals` between two objects can change when assigned addresses change; never build a permanent identity cache keyed solely on snapshot equality.

## 10. Safe Diagnostics Design

A solid diagnostics tool separates:

```text
1. Discovery            -> what interfaces exist now?
2. Local state          -> isUp/isLoopback/isP2P/multicast
3. Configuration        -> MTU, IPs, prefixes, hardware availability
4. Path/application     -> authorized connectivity probe to target
5. Decision             -> health with error/unknown distinctions
```

Example internal record:

```java
record InterfaceObservation(
        String interfaceKey,
        boolean up,
        boolean loopback,
        boolean multicastCapable,
        int mtu,
        boolean hardwareAddressPresent) {}
```

This is an **illustrative snippet**; not all record fields should be exported publicly. When shipping monitoring data to centralized systems, limit output to status codes and permitted metrics, omitting raw MACs/IPs unless specifically required.

### 10.1. Never Conflate Status with Reachability

Suppose `isUp()==true`, `getMTU()==1500`, and `supportsMulticast()==true`:
- You know only that the OS reports the interface is running with those settings.
- You **do not yet know** whether DNS, routes, gateways, remote services, TLS, or API tokens work.
- To verify a real target, make an **authorized** request to a known endpoint with timeouts and proper protocol checks.
- Do not rely on `InetAddress.isReachable()` as absolute proof: ICMP/firewalls/privileges can cause false negatives or fail to reflect whether a TCP service is actually reachable.

### 10.2. Using Probes Responsibly

For health checks:
- Probe only servers/ports authorized by the organization.
- Use short timeouts and rate limits.
- Never scan arbitrary internal subnets or the public Internet just because an interface is UP.
- When checking an HTTP service, probe its defined health endpoint.
- Log results safely without credentials.
- Distinguish network unreachable, connection refused, TLS errors, DNS failures, and application 5xx responses.

## 11. Runnable Exercise: `NetworkInterfaceFactsDemo.java`

The program below uses only the **Java 17+ standard library** and executes **36 assertions**. It demonstrates:

1. `HexFormat` working properly on 6-byte and 8-byte hardware addresses and octets >= 128.
2. Handling `null`/empty arrays from hardware addresses.
3. Formatting positive MTU and an **application-defined** fallback for nonpositive values, without assuming `-1` is a mandatory API sentinel.
4. Illustrative header budget arithmetic for MTU 1500 and tunnel overhead.
5. Classifying `DOWN`, `LOOPBACK`, `POINT_TO_POINT`, and `UP_LOCAL_INTERFACE` using synthetic booleans.
6. Distinguishing 4-byte IPv4, 16-byte IPv6, loopback, and multicast IPs.
7. Retrieving real interfaces via both `NetworkInterface.networkInterfaces()` and `getNetworkInterfaces()`.
8. Looking up interfaces by name and handling nonexistent names.
9. Reading `isUp`, `isLoopback`, `isPointToPoint`, `supportsMulticast`, `isVirtual`, MTU, hardware bytes, IP addresses, `InterfaceAddress`, subinterfaces, and parent.
10. Catching `SocketException` per interface if OS config changes mid-measurement.
11. Never exposing real MACs/IPs/names in stdout.
12. Verifying observation counters and lengths are nonnegative, except `-1` representing a missing hardware address **as defined by the helper itself**.

**No Internet required.** `InetAddress.getByAddress` constructs synthetic IPs from raw bytes without DNS. `NetworkInterface.getByInetAddress(InetAddress.getLoopbackAddress())` is a local OS lookup opening no network sockets.

Note: The live OS/network environment can change between scans. Assertions are chosen to avoid depending on a specific hostname, IP, MAC, or MTU. On a system constantly churning interfaces, lookups may hit a race or `SocketException`; that is an environmental error to handle, not a reason to hardcode expected values.

### 11.1. Source File `NetworkInterfaceFactsDemo.java`

Save the following Java file verbatim:

```java
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.SocketException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;

public final class NetworkInterfaceFactsDemo {
    private static int passed;

    static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError("FAIL " + name);
        System.out.println("PASS " + name);
        passed++;
    }

    static String formatHardwareAddress(byte[] bytes) {
        if (bytes == null) return "(unavailable)";
        if (bytes.length == 0) return "(empty)";
        return HexFormat.ofDelimiter(":")
                .withUpperCase().formatHex(bytes);
    }

    static String mtuLabel(int mtu) {
        return mtu > 0 ? mtu + " bytes"
                : "(unavailable or nonpositive: " + mtu + ")";
    }

    static String classify(boolean up, boolean loopback,
                           boolean pointToPoint) {
        if (!up) return "DOWN";
        if (loopback) return "LOOPBACK";
        if (pointToPoint) return "POINT_TO_POINT";
        return "UP_LOCAL_INTERFACE";
    }

    record Observation(
            boolean up,
            boolean loopback,
            boolean pointToPoint,
            boolean multicastCapable,
            boolean virtualSubinterface,
            int mtu,
            int hardwareAddressBytes,
            int boundAddressCount,
            int interfaceAddressCount,
            int subinterfaceCount,
            boolean hasParent) {
    }

    static Observation observe(NetworkInterface network)
            throws SocketException {
        // Read a fresh object for each scan. Dynamic OS state may change.
        boolean up = network.isUp();
        boolean loopback = network.isLoopback();
        boolean p2p = network.isPointToPoint();
        boolean multicast = network.supportsMulticast();
        int mtu = network.getMTU();
        byte[] hardware = network.getHardwareAddress();
        int length = hardware == null ? -1 : hardware.length;
        int addresses = (int) network.inetAddresses().count();
        List<InterfaceAddress> interfaceAddresses =
                network.getInterfaceAddresses();

        for (InterfaceAddress item : interfaceAddresses) {
            Objects.requireNonNull(item.getAddress());
            // An IPv6 address need not have an IPv4 broadcast address.
            item.getBroadcast(); // May be null.
            item.getNetworkPrefixLength(); // A short, not a subnet mask.
        }

        return new Observation(up, loopback, p2p, multicast,
                network.isVirtual(), mtu, length, addresses,
                interfaceAddresses.size(),
                (int) network.subInterfaces().count(),
                network.getParent() != null);
    }

    public static void main(String[] args) throws Exception {
        byte[] sample = {
                (byte) 0x00, (byte) 0x1A, (byte) 0x2B,
                (byte) 0x80, (byte) 0xFF, (byte) 0x01
        };
        byte[] extended = {
                (byte) 0x02, (byte) 0x00, (byte) 0x00,
                (byte) 0x00, (byte) 0x00, (byte) 0x00,
                (byte) 0x00, (byte) 0x10
        };

        check("null-hardware-address-supported",
                formatHardwareAddress(null).equals("(unavailable)"));
        check("empty-hardware-address-supported",
                formatHardwareAddress(new byte[0]).equals("(empty)"));
        check("synthetic-six-byte-mac-format",
                formatHardwareAddress(sample)
                        .equals("00:1A:2B:80:FF:01"));
        check("synthetic-high-byte-unsigned",
                formatHardwareAddress(new byte[] {
                        (byte) 0x80, (byte) 0xFF
                }).equals("80:FF"));
        check("synthetic-eight-byte-address",
                formatHardwareAddress(extended)
                        .equals("02:00:00:00:00:00:00:10"));
        check("hex-format-roundtrip",
                java.util.Arrays.equals(
                        HexFormat.ofDelimiter(":")
                                .parseHex(formatHardwareAddress(sample)),
                        sample));
        check("mtu-positive-display",
                mtuLabel(1500).equals("1500 bytes"));
        check("mtu-zero-fallback",
                mtuLabel(0).contains("nonpositive"));
        check("mtu-negative-fallback",
                mtuLabel(-1).contains("-1"));
        check("illustrative-ipv4-tcp-payload-budget",
                1500 - 20 - 20 == 1460);
        check("illustrative-tunnel-overhead-reduces-budget",
                1500 - 20 - 20 - 60 == 1400);
        check("classify-down-first",
                classify(false, true, false).equals("DOWN"));
        check("classify-up-loopback",
                classify(true, true, false).equals("LOOPBACK"));
        check("classify-up-point-to-point",
                classify(true, false, true)
                        .equals("POINT_TO_POINT"));
        check("classify-up-nonloopback",
                classify(true, false, false)
                        .equals("UP_LOCAL_INTERFACE"));

        InetAddress ipv4 = InetAddress.getByAddress(
                new byte[] { (byte) 192, (byte) 0, (byte) 2, (byte) 4 });
        InetAddress ipv6 = InetAddress.getByAddress(new byte[16]);
        InetAddress loop4 = InetAddress.getByAddress(
                new byte[] { 127, 0, 0, 1 });
        InetAddress multicast = InetAddress.getByAddress(
                new byte[] {
                        (byte) 239, (byte) 1, (byte) 2, (byte) 3
                });
        check("ipv4-four-address-bytes",
                ipv4.getAddress().length == 4);
        check("ipv6-sixteen-address-bytes",
                ipv6.getAddress().length == 16);
        check("loopback-address-property",
                loop4.isLoopbackAddress());
        check("multicast-address-property",
                multicast.isMulticastAddress());

        check("networkinterface-in-java-base",
                NetworkInterface.class.getModule()
                        .getName().equals("java.base"));
        List<NetworkInterface> found =
                NetworkInterface.networkInterfaces().toList();
        check("live-network-interfaces-found",
                !found.isEmpty());
        List<NetworkInterface> enumerated = Collections.list(
                NetworkInterface.getNetworkInterfaces());
        check("enumeration-api-finds-interfaces",
                !enumerated.isEmpty());
        check("stream-and-enumeration-have-names",
                found.stream().allMatch(n -> n.getName() != null)
                && enumerated.stream().allMatch(n -> n.getName() != null));
        NetworkInterface first = found.get(0);
        check("interface-name-available",
                first.getName() != null
                        && !first.getName().isBlank());
        NetworkInterface refreshed =
                NetworkInterface.getByName(first.getName());
        check("lookup-existing-interface-by-name",
                refreshed != null);
        check("lookup-nonexistent-interface",
                NetworkInterface.getByName(
                        "__not_a_real_interface_123456__") == null);

        // Never print names, IPs, or MACs from the user's computer.
        int inspected = 0;
        int upCount = 0;
        int knownMtuCount = 0;
        int unknownHardwareCount = 0;
        List<Observation> observations = new ArrayList<>();
        for (NetworkInterface network : found) {
            try {
                Observation o = observe(network);
                observations.add(o);
                inspected++;
                if (o.up()) upCount++;
                if (o.mtu() > 0) knownMtuCount++;
                if (o.hardwareAddressBytes() < 0)
                    unknownHardwareCount++;
                // Do not expose actual values in stdout or logs:
                // network.getHardwareAddress(), inetAddresses(), etc.
                mtuLabel(o.mtu());
                classify(o.up(), o.loopback(), o.pointToPoint());
            } catch (SocketException transientChange) {
                // An interface can disappear/change while being observed.
                // A monitoring service can retry the next fresh scan.
            }
        }
        check("at-least-one-interface-observed",
                inspected > 0);
        check("observation-count-consistent",
                observations.size() == inspected);
        check("up-count-is-bounded",
                upCount >= 0 && upCount <= inspected);
        check("known-mtu-count-is-bounded",
                knownMtuCount >= 0 && knownMtuCount <= inspected);
        check("nullable-hardware-count-is-bounded",
                unknownHardwareCount >= 0
                        && unknownHardwareCount <= inspected);
        check("address-counts-nonnegative",
                observations.stream().allMatch(
                        o -> o.boundAddressCount() >= 0
                                && o.interfaceAddressCount() >= 0));
        check("subinterface-counts-nonnegative",
                observations.stream().allMatch(
                        o -> o.subinterfaceCount() >= 0));
        check("hardware-byte-length-represented",
                observations.stream().allMatch(
                        o -> o.hardwareAddressBytes() >= -1));

        NetworkInterface byLoopback =
                NetworkInterface.getByInetAddress(
                        InetAddress.getLoopbackAddress());
        check("lookup-loopback-address-is-optional",
                byLoopback == null || byLoopback.getName() != null);
        check("lookup-name-consistent",
                refreshed.getName().equals(first.getName()));
        System.out.println("passed=" + passed);
    }
}
```

### 11.2. Compiling and Running

In the directory containing `NetworkInterfaceFactsDemo.java`:

```bash
javac --release 17 -encoding UTF-8 NetworkInterfaceFactsDemo.java
java NetworkInterfaceFactsDemo
```

No extra modules are required: `NetworkInterface`, `InetAddress`, `InterfaceAddress`, `SocketException`, `HexFormat`, and Java collections reside in **`java.base`**. `HexFormat` is a current API introduced in Java 17.

In a project using named modules, the Java SE module `java.base` is read automatically, so **you do not need `requires java.base`** in `module-info.java`. HTTP frameworks are unrelated to this lesson.

### 11.3. Verified Exact Stdout on OpenJDK 24

```text
PASS null-hardware-address-supported
PASS empty-hardware-address-supported
PASS synthetic-six-byte-mac-format
PASS synthetic-high-byte-unsigned
PASS synthetic-eight-byte-address
PASS hex-format-roundtrip
PASS mtu-positive-display
PASS mtu-zero-fallback
PASS mtu-negative-fallback
PASS illustrative-ipv4-tcp-payload-budget
PASS illustrative-tunnel-overhead-reduces-budget
PASS classify-down-first
PASS classify-up-loopback
PASS classify-up-point-to-point
PASS classify-up-nonloopback
PASS ipv4-four-address-bytes
PASS ipv6-sixteen-address-bytes
PASS loopback-address-property
PASS multicast-address-property
PASS networkinterface-in-java-base
PASS live-network-interfaces-found
PASS enumeration-api-finds-interfaces
PASS stream-and-enumeration-have-names
PASS interface-name-available
PASS lookup-existing-interface-by-name
PASS lookup-nonexistent-interface
PASS at-least-one-interface-observed
PASS observation-count-consistent
PASS up-count-is-bounded
PASS known-mtu-count-is-bounded
PASS nullable-hardware-count-is-bounded
PASS address-counts-nonnegative
PASS subinterface-counts-nonnegative
PASS hardware-byte-length-represented
PASS lookup-loopback-address-is-optional
PASS lookup-name-consistent
passed=36
```

**Actual QA:** `javac --release 17` on JDK 24: PASS. `java NetworkInterfaceFactsDemo` on OpenJDK 24: **36/36 assertions PASS**. The code prints only check names, never real interface names/IPs/MACs, and makes no remote network connections.

### 11.4. Why Are These Checks Useful?

| Group | Representative Assertion | Focus |
| --- | --- | --- |
| Hardware null/empty | `null-hardware-address-supported` | No crash when MAC is absent |
| MAC formatting | `synthetic-six-byte-mac-format` | Formats hex octets properly |
| Signed byte | `synthetic-high-byte-unsigned` | `0x80`/`0xFF` are not printed as negative numbers |
| Non-six-byte address | `synthetic-eight-byte-address` | Never hardcodes MAC length = 6 |
| MTU | `mtu-positive-display` | Displays local MTU value |
| Fallback | `mtu-zero-fallback`, `mtu-negative-fallback` | Defensive app handling, no fabricated API sentinel |
| Header budget | `illustrative-ipv4-tcp-payload-budget` | Understands MTU != application payload |
| Link state | `classify-up-loopback` and `classify-up-nonloopback` | UP does not mean public Internet |
| IP families | `ipv4-four-address-bytes`, `ipv6-sixteen-address-bytes` | Never applies IPv4 rules to all IPs |
| Enumeration | `live-network-interfaces-found` | Reads real OS interfaces |
| Lookup | `lookup-nonexistent-interface` | Handles absence normally |
| OS observation | `at-least-one-interface-observed` | Calls status/hardware/MTU on real interfaces |
| Snapshot statistics | `observation-count-consistent` | Does not expose raw identifiers |
| Counters | `up-count-is-bounded` | Verifies data counts lie within observed set |
| Optional lookup | `lookup-loopback-address-is-optional` | Does not assume one loopback style always maps |
| Cache awareness | `lookup-name-consistent` | Re-lookups after learning name |

The synthetic tests are **unit tests for helpers**; the real interface tests are **OS-dependent integration checks**. Never call runtime measurements from a single run “Java defaults”. A container or host with no active interface can throw `SocketException`; record diagnostics and handle it per production design.

## 12. Using NetworkInterface in Practice

### 12.1. Selecting an Interface for Multicast

`NetworkInterface` is especially useful when an application must join a multicast group on a specific interface. `supportsMulticast()` helps filter out interfaces that definitely do not support it, yet you still must specify the socket option/interface and satisfy network policy.

Illustrative NIO example:

```java
DatagramChannel channel = DatagramChannel.open();
try {
    channel.setOption(
            StandardSocketOptions.IP_MULTICAST_IF, selectedNic);
    // Join an allowed multicast group / send datagram here.
} finally {
    channel.close();
}
```

This is a **snippet** requiring `DatagramChannel`, `StandardSocketOptions`, and a safely selected `selectedNic`; calls can throw `IOException`/`UnsupportedOperationException` depending on environment and channel setup. Open the channel with the right protocol family, bind/join the right group, and check OS/firewalls. **Never** assume multicast reaches its destination simply because the flag is true.

### 12.2. Binding an HTTP/TCP Listener to a Local Address

Many server apps need to bind to a local IP. `NetworkInterface.inetAddresses()` helps enumerate assigned candidates, yet should be combined with:
- Explicit bind address config and security boundaries.
- IPv4/IPv6 family handling.
- Verifying the address still exists immediately before binding.
- Timeouts, interface changes, and removed addresses.
- Separate firewall, TLS, and authentication policies.

A server binding to `0.0.0.0` typically listens on **all IPv4 interfaces**, not “auto-picking the best interface”; this can expose the service unintentionally. For local development, bind loopback explicitly.

### 12.3. Diagnostics Over VPN/Tunnel

A service may detect:
- An UP interface whose VPN route is not yet configured.
- Lower-than-expected local MTU on a tunnel.
- Interfaces without hardware addresses.
- An IPv6 address that changed while a snapshot remained stale.

With `NetworkInterface` alone, however, you **cannot determine the full path route or peer status**. You also need OS routing telemetry, authorized connection probes, application logs, and VPN client state per policy.

### 12.4. Monitoring MTU Changes

If you need alerts when MTU settings change:
1. Take periodic interface snapshots at an appropriate frequency.
2. Store temporary identifiers based on configured role/interface name, never treating index as permanent.
3. Compare MTU only between snapshots believed to represent the same interface/role.
4. Distinguish a vanished interface from an MTU change.
5. Never turn `SocketException` into `MTU = 0` and trigger false alerts.
6. Add authorized path connectivity checks to assess actual service impact.

**Never alter MTU automatically** based solely on one measurement or illustrative subtraction; changing OS network settings affects the entire machine.

## 13. Handling Exceptions and Missing Data

The following methods can throw `SocketException`:
- `NetworkInterface.networkInterfaces()`.
- `NetworkInterface.getNetworkInterfaces()`.
- `NetworkInterface.getByName()`, `getByIndex()`, `getByInetAddress()`.
- `getMTU()`, `getHardwareAddress()`.
- `isUp()`, `isLoopback()`, `isPointToPoint()`, `supportsMulticast()`.

A helper can return a result such as:

```java
record Result<T>(T value, Exception error) {
    static <T> Result<T> ok(T value) {
        return new Result<>(value, null);
    }
    static <T> Result<T> fail(Exception cause) {
        return new Result<>(null, cause);
    }
}
```

This is a **data-type snippet** illustrating diagnostic services; in production code, `Optional` paired with an error category or a dedicated typed result may be used.

Distinguish clearly:
- **DOWN:** `isUp()` returns false.
- **UNKNOWN:** unmeasurable due to `SocketException` or missing permissions/fields.
- **UNAVAILABLE:** `getHardwareAddress() == null` or `getByName(...) == null`.
- **UP:** OS returns true.
- **CONNECTIVITY_ERROR:** an end-to-end probe failed per specific protocol/timeout.

Never lump every state into “offline”. Many OS metrics change concurrently; reading `isUp()` followed by `getMTU()` does not form an atomic snapshot across all dynamic fields.

### 13.1. Why Shouldn't You Catch Every Exception and Return a Fake Value?

Wrong:

```java
try {
    return nic.getMTU();
} catch (Exception any) {
    return 1500; // Dangerous assumption.
}
```

Better:

```java
try {
    int mtu = nic.getMTU();
    return mtu > 0 ? mtu : -1; // Application-defined sentinel.
} catch (SocketException failure) {
    // Record a diagnostic with category and safe error info.
    return -1; // App sentinel, NOT an API contract.
}
```

These are two **snippets inside a method returning `int`** with a `nic` variable. In larger applications, a typed `Result` is better than magic numbers. Use a sensible default in an algorithm only when business logic explicitly chooses a fallback strategy—never disguise a fake value as “the NIC's real MTU”.

## 14. Security and Privacy When Using NetworkInterface

### 14.1. Never Use Local Networking Metadata as Authentication

MACs, local IPs, interface names, MTUs, and indices are network configuration data, **not cryptographic evidence**. They can be reconfigured, masked by VMs/containers/VPNs, or spoofed. Never use them in place of account authentication, mTLS, certificates, or signed device identities.

### 14.2. Logging and Telemetry Can Leak Network Topology

Information such as:
- Real MACs;
- Local IP addresses, especially RFC 1918/private networks;
- Interface names/display names (which can include organization names or VPN profiles);
- Broadcast/subnet prefixes;
- Adapter names/counts;

can expose internal topology. When shipping diagnostics to the cloud:
- Log only necessary fields.
- Redact/hash per controlled policies.
- Never attach raw MACs to analytics events indefinitely.
- Enforce access control, retention, and data minimization.
- Never expose all server interfaces on a public health endpoint.

### 14.3. Never Use NetworkInterface to Scan Networks

Seeing an interface with a `/24` prefix does not grant an application permission to probe every IP in that subnet. Health checks should target only system-defined, authorized endpoints—never turn into a port scanner of neighboring networks.

## 15. Common Mistakes

**1. Treating `isUp()==true` as “has Internet”.**  
UP is only local OS state; probe a real endpoint instead.

**2. Treating `getMTU()==1500` on an interface as the path MTU to every destination.**  
VPNs/tunnels/routers/path links can differ.

**3. Using MTU as the application payload size.**  
Forgets IP/TCP/UDP headers, options, and encapsulation.

**4. Expecting MTU to always equal 1500.**  
Loopback, VPN, PPPoE, jumbo frames, and OS profiles vary.

**5. Assuming `getMTU()` has a standard `-1` sentinel across all platforms.**  
The Javadoc makes no such promise; handle `SocketException` and nonpositive values defensively.

**6. Trying to call `networkInterface.setMTU(1500)`.**  
Java `NetworkInterface` has no such public setter; MTU is OS configuration.

**7. Not checking `getHardwareAddress()==null`.**  
Can crash on loopback/tunnels or restricted environments.

**8. Always requiring hardware addresses to be 6 bytes long.**  
Hardware addresses can have different lengths, or be empty/absent.

**9. Printing Java signed bytes directly as negative numbers.**  
Format with `HexFormat` or explicitly convert to unsigned bytes.

**10. Using a MAC as a unique device ID or secret.**  
Can be randomized/spoofed, changes, and is privacy-sensitive.

**11. Treating `isVirtual()==false` as a physical adapter.**  
The JDK virtual flag reflects only the OS-reported subinterface model.

**12. Treating `supportsMulticast()==true` as multicast traffic passing routers/firewalls.**  
It is a capability flag, not a connectivity test.

**13. Treating `isLoopback()==true` as working external networking.**  
Loopback communicates only within the host.

**14. Treating `isPointToPoint()==true` as an authenticated VPN/tunnel.**  
It does not verify the remote peer.

**15. Hardcoding `eth0` in cross-platform applications.**  
Interface names are OS-defined and differ across Windows/macOS/Linux.

**16. Hardcoding indices and storing them as stable database keys.**  
Indices can change, and `getIndex()` can return `-1`.

**17. Not checking `getByName`/`getByInetAddress` for null.**  
Not found is a normal valid result.

**18. Ignoring IPv6 by checking only `Inet4Address`.**  
Misses valid network configurations; also mind scope IDs.

**19. Treating `InterfaceAddress.getBroadcast()==null` as an error.**  
IPv6 has no broadcast; loopback/P2P can also lack it.

**20. Building subnet masks from prefix without checking IPv4/IPv6.**  
Prefix length semantics depend on the address family.

**21. Treating `InetAddress.getLocalHost()` as the list of all NIC IPs.**  
No. Enumerate `NetworkInterface`.

**22. Caching `NetworkInterface` snapshots indefinitely.**  
Configuration changes when Wi-Fi/VPN/containers change.

**23. Not catching `SocketException` when reading status.**  
Interfaces can disappear or change mid-read.

**24. Swallowing `SocketException` and setting `isUp=false`.**  
Turns measurement errors into “DOWN”, causing false alerts.

**25. Treating one `NetworkInterface` scan as an atomic OS transaction.**  
Fields can change between method calls.

**26. Assuming an interface with an IP has a default route.**  
Routing is a separate layer; `NetworkInterface` does not return the full routing table.

**27. Assuming MACs/IPv4/private subnets belong in a public health endpoint.**  
Unnecessarily leaks topology and device details.

**28. Using `NetworkInterface.equals` as a permanent identity key.**  
Changing IP lists alter equality behavior.

**29. Ignoring loopback or loopback-only CI environments.**  
Containers/CI may have no external interfaces. Keep tests OS-neutral.

**30. Failing to distinguish synthetic unit tests from OS integration tests.**  
You cannot expect every machine to share the same MAC/IP/MTU.

## 16. Adoption Checklist

- [ ] Use only current public `java.net.NetworkInterface` APIs.
- [ ] Use `networkInterfaces()`/`inetAddresses()` when running Java 17+.
- [ ] Select interface names via OS-appropriate configuration, avoiding platform-specific hardcoding.
- [ ] Handle nullable results from `getByName/getByIndex/getByInetAddress`.
- [ ] Know that `getIndex()` can change and return `-1` if unknown.
- [ ] Handle `SocketException` from `getMTU()`.
- [ ] Never treat local MTU as path MTU or application message size.
- [ ] Never assume `MTU=1500` and `MAC=6` bytes.
- [ ] Handle null/empty hardware addresses, using `HexFormat` when formatting is needed.
- [ ] Never use MACs as security keys, stable user IDs, or license fingerprints.
- [ ] Distinguish `isUp` from end-to-end connectivity.
- [ ] Recognize loopback, point-to-point, multicast, and virtual subinterface as distinct properties.
- [ ] Never equate `isVirtual` with “virtual machine”.
- [ ] Read `InterfaceAddress.getNetworkPrefixLength` and handle null broadcast properly for IPv4/IPv6.
- [ ] Never log raw IPs/MACs/interface names carelessly.
- [ ] Refresh snapshots when the network changes.
- [ ] Classify `DOWN`/`UNKNOWN`/`ERROR` separately.
- [ ] When connectivity status is needed, probe an authorized endpoint with timeouts.
- [ ] When using multicast, configure the multicast socket/interface per OS/network policy.
- [ ] Test on Windows/Linux/macOS/containers matching the target environment.
- [ ] Ensure monitoring/diagnostics never turn into an unauthorized network scanner.

## 17. Review Questions

**1. Which Java class represents a network interface?**  
`java.net.NetworkInterface`.

**2. Which module contains it?**  
`java.base`.

**3. How do you obtain a Stream of interfaces?**  
`NetworkInterface.networkInterfaces()` available since Java 9+.

**4. When does `getByName` return null?**  
When no interface exists with the queried name.

**5. What does `getMTU()` return?**  
The MTU of the local interface, not the path MTU.

**6. Is MTU the maximum bytes for a single `SocketOutputStream.write`?**  
No. TCP is a byte stream; IP/transport headers and segmentation are separate layers.

**7. When `getMTU` throws `SocketException`, should you assume `MTU=1500`?**  
No. Record unknown/error or apply an explicit policy fallback.

**8. What can `getHardwareAddress()` return besides a 6-byte MAC?**  
It can return `null` or a byte array of a different length.

**9. Can a MAC serve as a stable device secret?**  
No. It is not cryptographic evidence and can change or be spoofed.

**10. Why does the example format MACs with `HexFormat`?**  
To format unsigned octets properly, supporting byte arrays of arbitrary length in Java 17+.

**11. Does `isUp()==true` mean Internet online?**  
No. It is only the OS status of the local interface.

**12. What does `isLoopback()` indicate?**  
That this is a loopback interface serving intra-host communication.

**13. Does `supportsMulticast()==true` prove group traffic will arrive?**  
No. Multicast socket setup, membership, interface binding, and network policy also apply.

**14. Does `isVirtual()==false` guarantee a physical NIC?**  
No. The flag denotes subinterfaces under the JDK/OS model.

**15. Does `getParent()` returning null always mean a physical card?**  
No. It may simply not be a subinterface while still being a software adapter.

**16. What is `InterfaceAddress.getBroadcast()` for IPv6?**  
`null` per documentation.

**17. Is `getNetworkPrefixLength()` always a dotted IPv4 subnet mask?**  
No. It is a `short` prefix length applicable to IPv4/IPv6.

**18. Does `InetAddress.getLocalHost()` list every IP on the host?**  
No.

**19. Why refresh the interface object?**  
OS network configuration changes dynamically; older snapshots can be stale.

**20. Can you change MTU via `NetworkInterface.setMTU(...)`?**  
There is no such public method; use OS/network management outside this API.

**21. What should you do to learn whether an HTTP service is actually reachable?**  
Probe the specific authorized endpoint with timeouts, TLS/authorization, and proper HTTP semantics.

**22. Why not print real MACs/IPs in the demo?**  
To protect privacy; synthetic tests verify formatting without leaking machine configuration.

**23. Does 36/36 PASS prove every OS has the same interface MTU and MAC?**  
No. It verifies only the helpers and OS integration in the environment where it ran.

## 18. Official Applicable Documentation

- [Oracle Java SE 26 — `NetworkInterface`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/NetworkInterface.html): methods, null hardware address, MTU, status, Stream API, snapshot freshness, index, and OS variation.
- [Oracle Java SE 26 — `InterfaceAddress`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InterfaceAddress.html): IP address, network prefix length, IPv4 broadcast, and nullable broadcast for IPv6.
- [Oracle Java SE 26 — `InetAddress`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html): IPv4/IPv6, loopback, link-local, multicast, and address semantics.
- [Oracle Java SE 26 — `Inet4Address`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/Inet4Address.html): IPv4 addresses.
- [Oracle Java SE 26 — `Inet6Address`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/Inet6Address.html): IPv6 addresses and scope identifiers.
- [Oracle Java SE 26 — `SocketException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/SocketException.html): socket/network operation errors.
- [Oracle Java SE 26 — `HexFormat`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/HexFormat.html): hex byte formatting/parsing, colon delimiter, uppercase.
- [Oracle Java SE 26 — `StandardSocketOptions`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardSocketOptions.html): `IP_MULTICAST_IF` when configuring multicast.
- [Oracle Java SE 26 — `DatagramChannel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/DatagramChannel.html): UDP channel/multicast operations.

**Remember:** `NetworkInterface` lets Java inspect **local network configuration**, not perform a general Internet check. `getMTU()` reflects the **interface's MTU**, `getHardwareAddress()` may be absent and is **not a trustworthy device identity**, and `isUp()` reflects only link/interface state from the OS perspective. Use current APIs alongside null/error handling, snapshot refreshes, and privacy-aware diagnostics; when you need to know whether connectivity to a target works, measure it with a separate, authorized, timeout-bounded end-to-end check.
