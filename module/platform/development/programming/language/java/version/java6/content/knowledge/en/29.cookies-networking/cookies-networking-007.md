# InterfaceAddress, Broadcast, and Prefix Length in Java 17+

## 1. Overview: A Network Interface Can Have Multiple Addresses

The operating system can configure IPv4/IPv6 addresses for Ethernet, Wi-Fi, loopback, VPNs, tunnels, virtual interfaces, and containers. In Java, **`java.net.NetworkInterface`** represents a network interface, while **`java.net.InterfaceAddress`** represents **an IP address bound to that interface** along with subnet information.

This lesson focuses on three key properties:
- **`InterfaceAddress.getAddress()`:** the IP address of the assignment as an `InetAddress`.
- **`InterfaceAddress.getNetworkPrefixLength()`:** the number of leading bits defining the network prefix (CIDR notation `/24`, `/64`, etc.).
- **`InterfaceAddress.getBroadcast()`:** the IPv4 broadcast address reported by the platform, **if one exists**; IPv6 has no broadcast.

Example of a **hypothetical configuration**, not mandatory output on your machine:

```text
Interface: ethernet0
  IPv4:             192.168.10.42/24
  mask:             255.255.255.0
  network:          192.168.10.0
  IPv4 broadcast:   192.168.10.255 (when the link supports broadcast)

  IPv6:             2001:db8:abcd:12::42/64
  IPv6 broadcast:   none, getBroadcast() == null

Interface: lo
  IPv4:             127.0.0.1/... (per OS)
  IPv6:             ::1/128 or corresponding configuration
```

**Learning scope:** how to read network configuration accurately, compute CIDR with validation, distinguish broadcast from the last address of a network, understand IPv4 `/31` point-to-point and `/32` host exceptions, IPv6 link-local scope, and avoid wrong assumptions in Docker/VPN/cloud environments.

**Special Note:** only knowledge that remains valid on modern JDKs is used. `InterfaceAddress` has existed since Java 6, yet remains a live API in `java.base` in Java 17/21/25—not a removed class. The complete program uses Java 17-compatible language/APIs and was compiled with `javac --release 17`.

## 2. Distinguishing NetworkInterface, InterfaceAddress, and InetAddress

| API | Represents | Useful Methods |
| --- | --- | --- |
| `NetworkInterface` | Network card/interface seen by OS/JDK. | `getName()`, `getDisplayName()`, `getIndex()`, `getInterfaceAddresses()`, `isUp()`, `isLoopback()`, `isPointToPoint()`, `supportsMulticast()`. |
| `InterfaceAddress` | An IP assignment on an interface, with prefix and broadcast metadata. | `getAddress()`, `getNetworkPrefixLength()`, `getBroadcast()`. |
| `InetAddress` | An IP address; by itself it holds no NIC netmask. | `getHostAddress()`, `getAddress()`, `isLinkLocalAddress()`. |
| `Inet4Address` | IPv4, 4 bytes (32 bits). | `instanceof` check, reading raw bytes. |
| `Inet6Address` | IPv6, 16 bytes (128 bits), may have a zone. | `getScopeId()`, `getScopedInterface()`, `isLinkLocalAddress()`. |

An interface can have **0, 1, or many** `InterfaceAddress` entries. An IP solely as an `InetAddress` does not tell you whether the OS uses `/24` or `/27` on a given interface. To know the netmask/prefix of an address **configured on the machine**, read `InterfaceAddress` data rather than guessing from the IP or DNS.

### 2.1. Listing Address Assignments

```java
Enumeration<NetworkInterface> interfaces =
        NetworkInterface.getNetworkInterfaces();

if (interfaces != null) {
    while (interfaces.hasMoreElements()) {
        NetworkInterface nic = interfaces.nextElement();
        for (InterfaceAddress item : nic.getInterfaceAddresses()) {
            InetAddress ip = item.getAddress();
            short prefix = item.getNetworkPrefixLength();
            InetAddress broadcast = item.getBroadcast();
            // Distinguish IPv4/IPv6, check null/range before using.
        }
    }
}
```

**This is a snippet, not a standalone compilable file.** Required imports: `java.net.*` and `java.util.Enumeration`. `NetworkInterface.getNetworkInterfaces()` can throw `SocketException`, and can return `null` if no interfaces are found per contract. `getInterfaceAddresses()` can return an empty list.

Do not call `list.get(0)` without checking for emptiness, do not assume the first adapter is the Internet connection, and do not stop after the first IPv4 address: IPv6 and other temporary/VPN addresses may also be present.

### 2.2. How Does getInetAddresses() Differ?

`NetworkInterface.getInetAddresses()` and `inetAddresses()` return `InetAddress` values, suitable when you only want to list IPs. They **do not directly return prefix/broadcast**. If you need the network portion:

```java
for (InterfaceAddress item : nic.getInterfaceAddresses()) {
    InetAddress ip = item.getAddress();
    System.out.println(ip.getHostAddress()
            + "/" + item.getNetworkPrefixLength());
}
```

**Snippet:** the `nic` variable must be declared and imports added. When an application wants the **set of addresses actually configured on a NIC**, `getInterfaceAddresses()` is a better API than resolving the hostname with `InetAddress.getAllByName(...)`.

### 2.3. Do Not Instantiate InterfaceAddress via a Public Constructor

`InterfaceAddress` has no public constructor for applications to fabricate dummy assignments. To test CIDR logic, pass an `InetAddress` and `int prefix` into standalone functions; to test OS information, obtain real `InterfaceAddress` instances from `NetworkInterface`. Do not use internal reflection or access unexported JDK classes to assemble instances manually.

## 3. Details of the Three InterfaceAddress Methods

### 3.1. getAddress()

```java
InetAddress configuredIp = item.getAddress();
```

The result is either IPv4 or IPv6:
- `configuredIp instanceof Inet4Address`: IPv4, 32 bits.
- `configuredIp instanceof Inet6Address`: IPv6, 128 bits.
- `getHostAddress()` returns the numeric form without reverse DNS. `getHostName()` **may trigger DNS**, so avoid it for subnet math or fast inventory logging.
- `InetAddress.getAddress()` returns raw network-order bytes, ideal for bitwise operations.
- IPv6 link-local addresses may contain `%zone` in `getHostAddress()`.

**Do not** treat an IP bound to an interface as the public egress IP seen by external peers: NAT, VPNs, proxies, routes, and containers can change a connection's outbound path.

### 3.2. getNetworkPrefixLength()

```java
short prefixLength = item.getNetworkPrefixLength();
```

The prefix is the **number of leading contiguous 1 bits** in the subnet mask, not the number of bytes or hosts. Mathematical range:
- IPv4: `0 ≤ prefix ≤ 32`.
- IPv6: `0 ≤ prefix ≤ 128`.

Read the `short`, convert to `int`, and validate against the address family before shifting/masking. A `/24` prefix means 24 network bits + 8 host bits in IPv4. A `/64` prefix means 64 network bits + 64 remaining bits in IPv6. There is **no** rule that “all IPv4 is /24” or “all IPv6 is /64”.

### 3.3. getBroadcast()

```java
InetAddress reportedBroadcast = item.getBroadcast();
if (reportedBroadcast == null) {
    System.out.println("broadcast=none");
} else {
    System.out.println("broadcast="
            + reportedBroadcast.getHostAddress());
}
```

**Snippet:** the `item` variable is available inside the `getInterfaceAddresses()` loop.

According to the Java SE 17/25 Javadoc:
- **IPv6 has no broadcast address**, so `getBroadcast()` on an IPv6 assignment returns `null`.
- **Some IPv4 interfaces** also do not support broadcast; `getBroadcast()` can return null, such as on point-to-point/tunnel/loopback links depending on OS.
- A non-null value is **platform-reported metadata**, not a test guaranteeing UDP packets can reach every host.
- An OS may report broadcast metadata on loopback or virtual adapters even though usage differs from Ethernet; do not assert that all loopback entries must be null.

**Never replace `null` with `255.255.255.255` or with the last CIDR address and transmit packets blindly.** Actual IPv4 broadcast requires link/protocol support, socket permissions, firewall/router policies, and a valid purpose.

### 3.4. equals, hashCode, and toString

`InterfaceAddress.equals()` compares **address, prefix length, and broadcast**. Two assignments both having `192.168.10.42`, one `/24` and one `/27`, are not the same configuration. `hashCode()` follows the `equals` contract. `toString()` is helpful for debugging, but do not parse its output as a stable API, database schema, or wire format. Store individual fields, timestamp measurements, and interface identity when needed.

## 4. Computing IPv4 Subnets from CIDR

Example: `192.168.10.42/24`.

```text
IP:      192.168.10.42
Binary:  11000000 10101000 00001010 00101010
Mask:    11111111 11111111 11111111 00000000
Network: 11000000 10101000 00001010 00000000
Last:    11000000 10101000 00001010 11111111

Mask:           255.255.255.0
Network:        192.168.10.0
Last address:   192.168.10.255
```

Two formulas:
- **Network bytes** = `IP bytes AND mask bytes`.
- **Last IPv4 address** = `network bytes OR (NOT mask bytes)`, keeping within the 4 IPv4 bytes.

In a broadcast-capable IPv4 subnet such as typical Ethernet, the last address may indeed be the **directed broadcast address**. However, that is a **consequence of link type and policy**, not the universal definition of `getBroadcast()`.

### 4.1. Common Mask Table

| CIDR | IPv4 Netmask | Notes |
| --- | --- | --- |
| `/0` | `0.0.0.0` | Largest mathematical address set, not a LAN broadcast to the Internet. |
| `/8` | `255.0.0.0` | 8 network bits. |
| `/16` | `255.255.0.0` | 16 network bits. |
| `/20` | `255.255.240.0` | Subnet boundary splits the third octet. |
| `/24` | `255.255.255.0` | 8 host bits. |
| `/30` | `255.255.255.252` | 4 mathematical addresses. |
| `/31` | `255.255.255.254` | Two addresses, special on point-to-point links. |
| `/32` | `255.255.255.255` | Single host-specific address. |

Example `172.28.33.14/20` has:
- Mask `255.255.240.0`.
- Network `172.28.32.0`.
- Last IPv4 address `172.28.47.255`.

Because `/20` cuts **mid-octet**, do not arbitrarily zero out or set whole octets to `255`. Perform bitwise operations on `byte[]` as shown in the full program.

### 4.2. Java `byte` Is Signed, Yet Bitwise Math Still Works

`InetAddress.getAddress()` produces `byte[4]` or `byte[16]`. Java `byte` stores -128..127, yet the underlying bits are preserved. When building a mask:

```java
int highBits = 5;
byte maskByte = (byte) (0xff << (8 - highBits));
// 11111000 bitwise, equivalent to unsigned 248.
```

**Standalone snippet.** When converting a byte to an octet number for printing, use `Byte.toUnsignedInt(b)` or `b & 0xff`. Never use `String.startsWith("192.168.10")` to test subnet membership: `192.168.100.3` would false-match, and a `/23` spans multiple octet values.

### 4.3. CIDR `/0`: Avoid Shift Overflow

For IPv4 `/0`:
- Mask `0.0.0.0`.
- Network `0.0.0.0`.
- Last IPv4 address (mathematically) `255.255.255.255`.

**Never write `1 << (32 - prefix)` with `int` to count addresses**, because `1 << 32` in Java wraps the shift distance and yields an unexpected result. Use `long`/`BigInteger` if counting is truly required, and remember mathematical address count **is not the same as usable host count**.

## 5. Crucial Exceptions: `/31` and `/32`

### 5.1. IPv4 `/31` Point-to-Point per RFC 3021

`192.0.2.10/31` has two addresses:
- First numerical address: `192.0.2.10`.
- Last numerical address: `192.0.2.11`.

On **point-to-point links**, RFC 3021 allows **both addresses to serve as host endpoints**. Do not treat `.11` as a directed broadcast for the link. This is why the formula “usable hosts = 2^(32-prefix) - 2” **does not apply unconditionally to `/31`**.

The sample program prints `p31First` and `p31Second`, intentionally **avoiding** calling it `p31Broadcast`. Prefix math gives only the two numerical endpoints; link semantics determine their purpose.

`192.0.2.0/24` is an IPv4 documentation block (RFC 5737), suitable for code examples **without sending network packets**.

### 5.2. IPv4 `/32` Host-Specific

`192.0.2.10/32`:
- Mask has all 32 bits set to 1.
- Network equals `192.0.2.10` itself.
- Last numerical address equals `192.0.2.10` itself.
- No dedicated directed broadcast exists inside a single-address range.

If the API reports null broadcast, do not fall back to using the last address as a broadcast. `/32` is commonly used for host routes or individual addresses, not multi-host LANs.

### 5.3. IPv4 Broadcast Has Multiple Contexts

- **Directed broadcast**: all host bits set to 1 in a broadcast-capable subnet, e.g., `192.168.10.255` for `192.168.10.0/24`.
- **Limited broadcast**: `255.255.255.255`, a special IPv4 address, not `getBroadcast()`'s result for every NIC.
- **No-broadcast link**: point-to-point, certain tunnels, specialized interfaces; `getBroadcast()` can be null.

Broadcast packets may be blocked by network devices/firewalls to prevent traffic amplification. `DatagramSocket.setBroadcast(true)` or `SO_BROADCAST` merely allows the socket to use that capability when permitted by OS/network; it **does not** guarantee packets are forwarded by routers or received by other hosts.

## 6. IPv6 Has No Broadcast: Prefix, Multicast, and Scope

### 6.1. IPv6 CIDR

`2001:db8:abcd:12::1/64` and `2001:db8:abcd:12::beef/64` share the same **64 network bits**. `2001:db8:abcd:13::1` is on a different `/64` network. `2001:db8::/32` is an IPv6 documentation prefix (RFC 3849), not an Internet address code should connect to.

For IPv6:
- `Inet6Address` is 16 bytes (128 bits).
- `getNetworkPrefixLength()` reports the actual OS-configured prefix.
- **`getBroadcast()` always returns null** per the `InterfaceAddress` Javadoc.
- `/64` is common, though not mandatory. `/128` represents a host-specific IPv6 address; other prefixes also exist.

IPv6 uses multicast instead of broadcast in protocols needing multi-destination communication. Do not treat `ff02::1` as a “broadcast” to expect from `getBroadcast()`; it is a **multicast group**, with different scoping and socket/API rules.

### 6.2. IPv6 Link-Local and Zone ID

An IPv6 link-local address like `fe80::1234` can appear on multiple interfaces and therefore needs a zone/scope:

```text
fe80::1234%eth0
fe80::1234%7
```

These are illustrative strings; zone names/numbers vary by OS. `Inet6Address.getScopeId()` returns the numeric scope if present; `getScopedInterface()` returns the bound interface when present; `getHostAddress()` may include `%zone`.

**Warning about prefix math:** the sample code computes the network with `InetAddress.getByAddress(maskedBytes)`. That works well for **bit-prefix comparison**, yet the resulting network address may **lose the zone/scope of the original IPv6 address**. Never use that result directly as a scoped link-local endpoint to open a socket.

### 6.3. Multicast Is Not Broadcast

- IPv6 multicast uses the `ff00::/8` space.
- `NetworkInterface.supportsMulticast()` is a separate capability, not an IPv4 broadcast check.
- IPv6 multicast requires group membership, scope/zone, and socket/network permissions.
- Having an IPv6 address on an interface does not guarantee all multicast traffic is permitted.

This lesson only **reads interface metadata and computes prefixes**; it does not send UDP broadcast or multicast packets. When writing real discovery, choose an explicit protocol/scope and policy—never transmit packets onto the network just to test formulas.

## 7. Live Data Is an OS-Dependent Snapshot

Common states:
- Ethernet/Wi-Fi has IPv4, IPv6, or both.
- Loopback has `127.0.0.1`, `::1`; prefix/metadata vary by platform.
- VPN/tunnel/bridge and virtual adapters can appear or disappear.
- An interface may exist without any IP assigned yet.
- IPv6 privacy addresses can rotate.
- Docker/containers run in different network namespaces from the host.
- IP/prefix settings can change right after `getInterfaceAddresses()` returns.

`NetworkInterface.getName()`, `getDisplayName()`, and `getIndex()` are not immutable identifiers across OSes or restarts. **Do not hardcode `eth0`, `en0`, or the first Ethernet port.** When using `isUp()`/`isLoopback()`/`isPointToPoint()`, remember they can throw `SocketException` and do not prove Internet connectivity.

**Never treat the first address with a broadcast as the default route.** `InterfaceAddress` does not return the gateway, DNS server, route metrics, egress IP, or VPN traversal permissions. OS routing/source-address selection governs where sockets go; use appropriate socket/routing APIs and real connectivity tests.

### 7.1. OS Broadcast Value vs. Calculated Last IP

`getBroadcast()` describes the value reported by the OS. `ipv4Last(address,prefix)` in the program below computes only the **last IPv4 address** according to the mask. Both values can coincide on a typical `/24` Ethernet link, yet **are not always semantically equivalent**. In `--live` mode, the code prints the actual `getBroadcast()` and does not substitute `ipv4Last` when null.

### 7.2. Do Not Treat Same-Subnet as Trusted

Two addresses sharing a bit-level network prefix:
- Does not mean they can communicate: firewalls, VLANs, routers, and network policies still apply.
- Does not mean the client is authenticated. IPs can be NATed/proxied, misconfigured, or spoofed in some scenarios.
- Does not mean the externally visible source IP resides on this NIC.

In secure systems, use **explicit identity, tokens, mTLS, or authentication/authorization policies**; subnet math is only one part of network policy, never a standalone trust decision.

## 8. Java 17+ Program: InterfaceAddressGuide.java

The complete program below has two modes:
- **No arguments:** CIDR calculations on IP literals, raising `AssertionError` on mismatch; **19 deterministic stdout lines**.
- **`--live`:** inspects live OS network interfaces, printing `InterfaceAddress` family, prefix, reported broadcast (or null), computed network, and IPv6 scope ID when present. Output is **non-deterministic** and may contain internal IPs.

The code was compiled with `javac --release 17` on JDK 24 to demonstrate Java 17 compatibility; it needs no third-party dependencies or permission to send network traffic.

### 8.1. Full Source Code

Save the file as **`InterfaceAddressGuide.java`** in UTF-8:

```java
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.SocketException;
import java.util.Enumeration;

public final class InterfaceAddressGuide {

    private static InetAddress ip(String literal) throws Exception {
        return InetAddress.getByName(literal);
    }

    private static int width(InetAddress address) {
        if (address instanceof Inet4Address) return 32;
        if (address instanceof Inet6Address) return 128;
        throw new IllegalArgumentException("Unknown IP family");
    }

    private static byte[] mask(InetAddress address, int prefix) {
        int bits = width(address);
        if (prefix < 0 || prefix > bits) {
            throw new IllegalArgumentException(
                    "prefix must be between 0 and " + bits);
        }
        byte[] mask = new byte[bits / 8];
        for (int i = 0; i < mask.length; i++) {
            int oneBits = Math.max(0, Math.min(8, prefix - i * 8));
            mask[i] = (byte) (oneBits == 0 ? 0
                    : (0xff << (8 - oneBits)));
        }
        return mask;
    }

    private static InetAddress network(InetAddress address, int prefix)
            throws Exception {
        byte[] addressBytes = address.getAddress();
        byte[] maskBytes = mask(address, prefix);
        for (int i = 0; i < addressBytes.length; i++) {
            addressBytes[i] &= maskBytes[i];
        }
        return InetAddress.getByAddress(addressBytes);
    }

    private static InetAddress ipv4Mask(Inet4Address address, int prefix)
            throws Exception {
        return InetAddress.getByAddress(mask(address, prefix));
    }

    // Last numerical IPv4 address; NOT always a usable broadcast destination.
    private static InetAddress ipv4Last(Inet4Address address, int prefix)
            throws Exception {
        byte[] start = network(address, prefix).getAddress();
        byte[] maskBytes = mask(address, prefix);
        for (int i = 0; i < start.length; i++) {
            start[i] |= (byte) ~maskBytes[i];
        }
        return InetAddress.getByAddress(start);
    }

    private static boolean sameSubnet(InetAddress a, InetAddress b, int prefix)
            throws Exception {
        if (width(a) != width(b)) return false;
        return network(a, prefix).equals(network(b, prefix));
    }

    private static void check(boolean ok, String description) {
        if (!ok) throw new AssertionError(description);
    }

    private static void demo() throws Exception {
        Inet4Address address =
                (Inet4Address) ip("192.168.10.42");
        int prefix = 24;

        String netmask = ipv4Mask(address, prefix).getHostAddress();
        String subnet = network(address, prefix).getHostAddress();
        String last = ipv4Last(address, prefix).getHostAddress();

        check(netmask.equals("255.255.255.0"), "mask /24");
        check(subnet.equals("192.168.10.0"), "network /24");
        check(last.equals("192.168.10.255"), "last /24");

        System.out.println("address=" + address.getHostAddress());
        System.out.println("prefix=" + prefix);
        System.out.println("netmask=" + netmask);
        System.out.println("network=" + subnet);
        System.out.println("lastAddress=" + last);
        System.out.println("sameIPv4Subnet="
                + sameSubnet(address, ip("192.168.10.200"), 24));
        System.out.println("differentIPv4Subnet="
                + sameSubnet(address, ip("192.168.11.1"), 24));

        Inet4Address pointToPoint = (Inet4Address) ip("192.0.2.10");
        System.out.println("p31First="
                + network(pointToPoint, 31).getHostAddress());
        System.out.println("p31Second="
                + ipv4Last(pointToPoint, 31).getHostAddress());
        System.out.println("p32Only="
                + network(pointToPoint, 32).getHostAddress());
        System.out.println("p0Mask="
                + ipv4Mask(pointToPoint, 0).getHostAddress());
        System.out.println("p0Network="
                + network(pointToPoint, 0).getHostAddress());

        InetAddress ipv6 = ip("2001:db8:abcd:12::1");
        check(ipv6 instanceof Inet6Address, "IPv6 literal");
        System.out.println("sameIPv6Prefix64="
                + sameSubnet(ipv6, ip("2001:db8:abcd:12::beef"), 64));
        System.out.println("differentIPv6Prefix64="
                + sameSubnet(ipv6, ip("2001:db8:abcd:13::1"), 64));
        System.out.println("ipv6NetworkIsV6="
                + (network(ipv6, 64) instanceof Inet6Address));
        System.out.println("ipv6Host128="
                + sameSubnet(ipv6, ip("2001:db8:abcd:12::1"), 128));
        System.out.println("ipv6DifferentHost128="
                + sameSubnet(ipv6, ip("2001:db8:abcd:12::2"), 128));

        boolean bad4 = false;
        boolean bad6 = false;
        try { network(address, 33); }
        catch (IllegalArgumentException expected) { bad4 = true; }
        try { network(ipv6, 129); }
        catch (IllegalArgumentException expected) { bad6 = true; }
        check(bad4 && bad6, "invalid prefix rejection");
        System.out.println("invalidIPv4PrefixRejected=" + bad4);
        System.out.println("invalidIPv6PrefixRejected=" + bad6);
    }

    private static void live() throws Exception {
        Enumeration<NetworkInterface> entries =
                NetworkInterface.getNetworkInterfaces();
        if (entries == null) {
            System.out.println("No visible interfaces");
            return;
        }
        while (entries.hasMoreElements()) {
            NetworkInterface nic = entries.nextElement();
            System.out.println("interface=" + nic.getName()
                    + " index=" + nic.getIndex()
                    + " display=" + nic.getDisplayName());

            for (InterfaceAddress item : nic.getInterfaceAddresses()) {
                InetAddress ip = item.getAddress();
                if (ip == null) continue;
                int prefix = item.getNetworkPrefixLength();
                InetAddress actualBroadcast = item.getBroadcast();
                String family = (ip instanceof Inet4Address)
                        ? "IPv4" : "IPv6";

                System.out.println("  family=" + family
                        + " ip=" + ip.getHostAddress()
                        + " prefix=/" + prefix
                        + " broadcast="
                        + (actualBroadcast == null
                            ? "none" : actualBroadcast.getHostAddress()));

                if (prefix >= 0 && prefix <= width(ip)) {
                    System.out.println("  network="
                            + network(ip, prefix).getHostAddress());
                } else {
                    System.out.println("  network=unknown");
                }
                if (ip instanceof Inet6Address v6 && v6.isLinkLocalAddress()) {
                    System.out.println("  ipv6ScopeId=" + v6.getScopeId());
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            demo();
        } else if (args.length == 1 && "--live".equals(args[0])) {
            live();
        } else {
            throw new IllegalArgumentException(
                    "Usage: java InterfaceAddressGuide [--live]");
        }
    }
}
```

### 8.2. Compiling and Running

```bash
javac --release 17 -encoding UTF-8 InterfaceAddressGuide.java
java InterfaceAddressGuide
java InterfaceAddressGuide --live
```

No Maven, Gradle, special network permissions, or non-JDK libraries are needed. `InetAddress.getByName` in the demo receives only **fixed numeric IP literals**, requiring no external DNS access. `--live` only **reads network interface metadata**; it opens no TCP connections and sends no broadcast packets.

**Interface/address order, display names, and scope IDs vary by OS**, so do not assert fixed values on `--live`. A better approach is asserting invariants: null IPv6 broadcast, prefix within family range when reported valid by OS, empty interface lists tolerated, and string addresses never treated as trust tokens.

### 8.3. Verified Stdout in Default Mode

The program **compiled cleanly with `--release 17` and ran on OpenJDK 24**. Fixed output consists of **19 lines**:

```text
address=192.168.10.42
prefix=24
netmask=255.255.255.0
network=192.168.10.0
lastAddress=192.168.10.255
sameIPv4Subnet=true
differentIPv4Subnet=false
p31First=192.0.2.10
p31Second=192.0.2.11
p32Only=192.0.2.10
p0Mask=0.0.0.0
p0Network=0.0.0.0
sameIPv6Prefix64=true
differentIPv6Prefix64=false
ipv6NetworkIsV6=true
ipv6Host128=true
ipv6DifferentHost128=false
invalidIPv4PrefixRejected=true
invalidIPv6PrefixRejected=true
```

Explanation:
- `netmask/network/lastAddress`: `/24` mask/network/last address calculated accurately.
- `sameIPv4Subnet` and `differentIPv4Subnet`: membership checked via prefix bits instead of strings.
- `p31First/Second`: two mathematical `/31` addresses; **never labels the last address as broadcast**.
- `p32Only`: `/32` is a single address.
- `p0Mask` and `p0Network`: `/0` computed without bit-shift errors.
- `sameIPv6Prefix64`/`differentIPv6Prefix64`: compares the first 64 IPv6 bits.
- `ipv6Host128`/`ipv6DifferentHost128`: `/128` matches an exact single host.
- Invalid prefixes `33` for IPv4 and `129` for IPv6 are rejected with `IllegalArgumentException`.

This is a **subnet math test**, not proof that real IPs belong to the same physical LAN or have connectivity.

### 8.4. Live Mode: Machine-Dependent Output

Command:

```bash
java InterfaceAddressGuide --live
```

Below is a **hypothetical sample, not fixed executed stdout**:

```text
interface=ethernet0 index=5 display=Ethernet Adapter
  family=IPv4 ip=192.168.10.42 prefix=/24 broadcast=192.168.10.255
  network=192.168.10.0
  family=IPv6 ip=fe80:0:0:0:1:2:3:4%ethernet0 prefix=/64 broadcast=none
  network=fe80:0:0:0:0:0:0:0
  ipv6ScopeId=5
interface=lo index=1 display=Loopback
  family=IPv6 ip=0:0:0:0:0:0:0:1 prefix=/128 broadcast=none
  network=0:0:0:0:0:0:0:1
```

**Actual verification:** `--live` was run in a Windows environment and listed interfaces with and without IPs, IPv4/IPv6, some IPv4 broadcast metadata, and IPv6 link-local addresses with scope IDs. The lesson avoids copying the test machine's real addresses/adapter names so as not to disclose network configuration.

An interface may print only the `interface=...` line without any `family=...`, because `getInterfaceAddresses()` returns an empty list. An IPv4 loopback may report a broadcast address depending on the OS even though it shouldn't be sent onto a LAN; do not enforce an assumption that loopback is always null. For IPv6, `broadcast=none` is the expected result.

### 8.5. Why Does the Source Code Compute Network Itself Yet Take Broadcast from the OS?

`network(ip,prefix)` expresses standard CIDR math, useful for testing and display. However, `actualBroadcast = item.getBroadcast()` is data **actually reported by the platform**. When `actualBroadcast == null`, the program does not compute a “fallback broadcast” to substitute, because there is no guarantee the interface supports broadcast.

When computing an IPv6 network from raw bytes, the new result can lose its scope; never use that network address directly as a link-local socket target without preserving zone/interface.

## 9. Real-World Use Cases and Practical Limits

### 9.1. Inspecting Interfaces on the Host Running Java

An internal tool can display:
- List of interface names/indices/displayNames.
- IPv4/IPv6 assignments.
- Prefix lengths and OS-reported IPv4 broadcasts.
- Whether IPv6 link-local zone/scope IDs are present.
- Present virtual, VPN, container, and loopback interfaces.

However, this list **is not a routing table**. It provides no default gateway, DNS server, NAT egress IP, route metrics, or path to a remote server. Nor does `NetworkInterface.isUp()` prove Internet connectivity.

### 9.2. Checking Subnet Membership

Given two `InetAddress` values of the same family and a valid prefix:

```text
sameSubnet(A, B, prefix)
  = network(A, prefix).equals(network(B, prefix))
```

This is a **bit-level** comparison:
- `192.168.10.42` and `192.168.10.200` share a `/24`.
- `192.168.10.42` and `192.168.11.1` differ in `/24`.
- `2001:db8:abcd:12::1` and `2001:db8:abcd:12::beef` share a `/64`.

Do not confuse this with “the two hosts can actually reach each other” or “are authorized”. Firewalls, VLANs, NAT, routing/proxies, and authentication are separate layers.

### 9.3. When Is Sending UDP Broadcast Reasonable?

If an application wants discovery on a broadcast-capable IPv4 LAN:
1. Identify the right interface/address per permissions and network policy.
2. Use **`InterfaceAddress.getBroadcast()`**, never arbitrarily computing the last address when metadata is null.
3. Verify interface/link and OS `SO_BROADCAST`, rate limits, and firewalls.
4. Validate responses for valid sources/formats; never trust arbitrary UDP replies.
5. Avoid sending directed broadcasts across routers without permission; modern networks usually block them to curb amplification.

There is no reason to transmit broadcast packets in unit tests for prefix math. IPv6 discovery needs multicast with explicit scope/group; `getBroadcast()` cannot be used for IPv6.

### 9.4. Protecting Network Information

Adapter names, internal IPs, VPN/interface indices, and scope IDs can reveal topology. For diagnostic endpoints:
- Grant access only to authenticated operators.
- Never log or copy full `--live` output to public pages.
- Redact when needed; never use MAC/IP as a secret.
- Never expose an API letting clients arbitrarily scan networks or send broadcasts.
- When using subnet rules as part of firewall/network ACLs, inspect proxies/NAT/true source address and retain identity/authorization layers.

### 9.5. Dynamic Configuration and Refreshing

DHCP/VPN, IPv6 temporary addresses, and cloud/container network namespaces can alter the list of address assignments. An `InterfaceAddress` is an **observation at call time**, not a guarantee it still exists on the interface seconds later. In long-running programs, refresh on events or bounded intervals and handle configuration changes. Never cache indefinitely and use it to authorize clients or bind sockets.

## 10. Testing: Deterministic and Platform-Dependent

| Test | Input | Expected Result |
| --- | --- | --- |
| IPv4 `/24` | `192.168.10.42/24` | Mask `255.255.255.0`; network `192.168.10.0`; last `192.168.10.255`. |
| IPv4 `/20` | `172.28.33.14/20` | Mask `255.255.240.0`; network `172.28.32.0`; last `172.28.47.255`. |
| IPv4 `/31` | `192.0.2.10/31` | Two endpoints `.10`, `.11`; do not label point-to-point as broadcast. |
| IPv4 `/32` | `192.0.2.10/32` | Network = last = IP itself. |
| IPv4 `/0` | `192.0.2.10/0` | Mask/network `0.0.0.0`, no overflow. |
| Invalid IPv4 | `-1` or `33` | Reject. |
| IPv6 `/64` | `2001:db8:abcd:12::1` | Same prefix as `...:12::beef`, different from `...:13::1`. |
| IPv6 `/128` | Two addresses differing in host bits | Not in same `/128`. |
| Invalid IPv6 | `-1` or `129` | Reject. |
| IPv6 OS metadata | `InterfaceAddress` from IPv6 | `getBroadcast() == null`. |
| Non-broadcast IPv4 | Tunnel/point-to-point/OS-specific NIC | Null-safe; no fabricated fallback. |
| Interface without IP | Virtual/filter interface | Empty list accepted. |
| IPv6 link-local | `fe80::...%zone` | Scope reported when present; do not strip zone when opening sockets. |
| Multiple addresses | NIC with IPv4 + IPv6, multiple IPv6 temporary | Iterate all assignments. |
| OS network changes | VPN connect/disconnect, DHCP update | Refresh; do not assume immutable snapshot. |
| Security | `--live` mode printing IPs | Log/display only within authorized access boundaries. |

**Unit tests** should use fixed IP literals and assertions like the no-argument section. **Integration tests** for `--live` should check invariants rather than asserting exact interface names, ordering, prefixes, or real addresses: CI environments across Windows/Linux/containers differ.

### 10.1. Property-Based Testing Checklist

For any IPv4 address and prefix `p` in `0..32`:
- Mask has exact `p` leading 1 bits from the left.
- `network(ip,p)` has all host bits set to 0.
- `sameSubnet(ip,ip,p)` is always true.
- For `p=32`, network equals `ip`.
- For `p=0`, network equals `0.0.0.0`.
- `ipv4Last` preserves network bits and sets all host bits to 1.

For IPv6 prefix `p` in `0..128`:
- Construct the mask across **16 bytes**, never shifting a 32-bit integer.
- Network has all host bits set to 0.
- `p=128` preserves the address; `p=0` sets all bits to 0.
- Broadcast does not exist; never synthesize an equivalent by ORing host bits.

### 10.2. Testable Layering

Because `InterfaceAddress` has no public constructor, a testable design separates:
- Pure CIDR functions accepting `InetAddress` + prefix; tested directly with literals.
- An OS adapter using `NetworkInterface.getInterfaceAddresses()` and mapping fields into immutable DTOs.
- Controlled-environment adapter integration tests.
- UI/diagnostics rendering only normalized data protected by user permissions.

No reflective fabrication of JDK internals is needed for testing.

## 11. Common Mistakes

| Mistake | Why Wrong | Fix |
| --- | --- | --- |
| Fetching an IP via `InetAddress` and thinking you have the netmask. | `InetAddress` does not carry the NIC prefix. | Read `InterfaceAddress`. |
| Defaulting every IPv4 to `/24`. | OS can assign `/8`, `/20`, `/30`, `/31`, `/32`, ... | Read `getNetworkPrefixLength()`. |
| Defaulting IPv6 to `/64`. | `/128` and other prefixes exist. | Read prefix and validate `0..128`. |
| Unconditionally calling `getBroadcast().getHostAddress()`. | IPv6 and some IPv4 return null. | Null-check and distinguish family. |
| Treating last address as broadcast on every prefix. | `/31` and `/32` have special semantics. | Call it `lastAddress`; real broadcast comes from OS/link. |
| Using `255.255.255.255` as fallback. | Not every subnet's directed broadcast. | Do not send blindly to an unverified fallback. |
| Using `String.startsWith` to check subnet membership. | Fails on non-byte boundaries and IPv6 strings. | Bitmask on raw IP bytes. |
| Using `1 << 32` to count addresses. | Java shift distance wrapping and `int` overflow. | Use `long`/`BigInteger` if counting is needed. |
| Mixing IPv4 and IPv6 under one mask. | 32-bit vs. 128-bit width. | Check `Inet4Address`/`Inet6Address`. |
| Assuming `getInterfaceAddresses().get(0)` always exists. | An interface may have no IP assigned. | Iterate list; handle empty lists. |
| Treating the first interface as the default route. | OS route selection is independent. | Inspect actual routes/sockets. |
| Using `isUp` as an Internet health check. | Interface up does not prove remote reachability. | Probe path/remote service. |
| Using `getHostName()` to print numeric IPs. | Can trigger reverse DNS. | Use `getHostAddress()`. |
| Stripping IPv6 zone/scope when connecting link-local. | Cannot tell which interface to use. | Preserve scope/interface. |
| Treating `supportsMulticast` as broadcast. | Two distinct network capabilities. | Pick the right protocol and API. |
| Hardcoding `eth0` in tests. | OS/VM/containers change adapter names. | Test invariants. |
| Caching IP/prefix indefinitely. | DHCP/VPN/IPv6 privacy can change them. | Refresh per lifecycle. |
| Using same-subnet as authn/authz. | Does not prove identity. | Independent authentication and authorization. |
| Publishing IP inventories in public logs. | Reveals topology/VPNs. | Redact and restrict access. |

## 12. FAQ

**1. Is `InterfaceAddress` still usable in Java 17 and Java 25?**

Yes. `java.net.InterfaceAddress` remains officially documented and used with `NetworkInterface`. It is not a deprecated or removed legacy API.

**2. Is there a public constructor for `InterfaceAddress`?**

No. Obtain instances from `NetworkInterface.getInterfaceAddresses()`; when you only need CIDR math, pass a standalone `InetAddress` and prefix.

**3. Does a `/24` prefix mean 24 hosts?**

No. It means 24 network bits out of 32 IPv4 bits, leaving 8 bits for the host portion. Usable host count depends on link/subnet semantics.

**4. Why can't `/20` be calculated by taking the first 2 octets and zeroing the rest?**

Because 20 bits means the third octet holds 4 network bits. For example, `172.28.33.14/20` has network `172.28.32.0`.

**5. Does IPv6 have a broadcast address?**

No; `getBroadcast()` returns null for IPv6. Multicast is a different concept.

**6. Does `getBroadcast()` returning null mean the interface is down?**

No. It could be IPv6, point-to-point, or an IPv4 link without broadcast. To check up/down, call `NetworkInterface.isUp()` and handle `SocketException`.

**7. Can the last IPv4 address always be used for UDP broadcast?**

Only if the network/link/configuration genuinely defines it as broadcast and policy permits. Never infer it purely from arithmetic, especially for `/31` or `/32`.

**8. Why can `/31` use both addresses?**

RFC 3021 defines both endpoints on point-to-point links; there is no directed broadcast on that link.

**9. Why does `/32` have no dedicated broadcast?**

The range consists of a single address; it typically represents a single host route/assignment, not a LAN broadcast network.

**10. What do `%eth0` or `%5` mean in IPv6 link-local addresses?**

They are zone/scope identifiers bound to an interface; certain link-local connections require them to avoid ambiguity.

**11. Can `getNetworkInterfaces()` return null?**

Yes, per contract if no interfaces are found. `InterfaceAddress` lists can also be empty; code must handle both.

**12. Can I retrieve the default gateway from `InterfaceAddress`?**

No. `InterfaceAddress` holds only IP assignment/prefix/broadcast; routing tables and gateways are not exposed by this API.

**13. Why does `--live` output differ between Windows/Linux/containers?**

Because OS adapters, VPNs, routing/namespaces, IPv6 settings, drivers, and network state differ. Never hardcode expected names/IPs.

**14. Should unit tests send real broadcast packets?**

No; test CIDR math using IP literals. Sending real broadcast packets impacts networks and may be blocked by firewalls.

**15. Is IPv6 `/128` always loopback?**

No. `::1/128` is loopback, while any other IPv6 address can also be configured as `/128` for a host-specific address.

**16. Can `sameSubnet` be used to authorize all local clients?**

No. Subnet membership never replaces identity authentication, especially with NAT, proxies, spoofing, or shared networks.

## 13. Practical Checklist

- [ ] Retrieve IP assignments from `NetworkInterface.getInterfaceAddresses()`.
- [ ] Iterate across all interfaces and addresses; handle null/empty cases.
- [ ] Use `Inet4Address`/`Inet6Address` instead of guessing address family from strings.
- [ ] Read the real prefix via `getNetworkPrefixLength()` and validate `0..32` or `0..128`.
- [ ] For IPv4 mask/network/last, perform bitwise operations on raw bytes.
- [ ] Read reported broadcast via `getBroadcast()` and check for null.
- [ ] Never assign a broadcast to IPv6; understand separate multicast/zone scope.
- [ ] Never call the last numerical IP a directed broadcast on `/31` or `/32`.
- [ ] Never treat an IP assignment as the default gateway, Internet route, or public NAT address.
- [ ] Never choose an interface by first index/name for outbound traffic.
- [ ] Expect DHCP/VPN/containers/IPv6 temporary address changes and refresh snapshots.
- [ ] Never use subnet membership to replace authentication/authorization.
- [ ] Never print network inventories to public logs/telemetry.
- [ ] Unit test CIDR with literals; integration test against the OS using invariants.
- [ ] Compile with `javac --release 17` and test behavior on the actual target JDK/OS.

## 14. Official Documentation

- [Java SE 17 — InterfaceAddress](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InterfaceAddress.html): `getAddress`, `getBroadcast`, `getNetworkPrefixLength`, `equals`/`hashCode`.
- [Java SE 25 — InterfaceAddress](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InterfaceAddress.html): confirms the API and absence of IPv6 broadcast on modern JDKs.
- [Java SE 17 — NetworkInterface](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/NetworkInterface.html): `getNetworkInterfaces`, `getInterfaceAddresses`, and interface flags.
- [Java SE 17 — InetAddress](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html): network-order bytes, host-address text.
- [Java SE 17 — Inet4Address](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/Inet4Address.html).
- [Java SE 17 — Inet6Address](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/Inet6Address.html): scoped interface/zone ID.
- [Java SE 17 — DatagramSocket](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/DatagramSocket.html): UDP broadcast option if an application genuinely requires it.
- [RFC 3021 — Using 31-Bit Prefixes on IPv4 Point-to-Point Links](https://www.rfc-editor.org/rfc/rfc3021): the `/31` exception.
- [RFC 4632 — Classless Inter-domain Routing (CIDR)](https://www.rfc-editor.org/rfc/rfc4632): CIDR notation/network prefixes.
- [RFC 4291 — IPv6 Addressing Architecture](https://www.rfc-editor.org/rfc/rfc4291): IPv6 unicast, anycast, multicast.
- [RFC 3849 — IPv6 documentation prefix](https://www.rfc-editor.org/rfc/rfc3849): `2001:db8::/32`.
- [RFC 5737 — IPv4 documentation address blocks](https://www.rfc-editor.org/rfc/rfc5737): `192.0.2.0/24`.
