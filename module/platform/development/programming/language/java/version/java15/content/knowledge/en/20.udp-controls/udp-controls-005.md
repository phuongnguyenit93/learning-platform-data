# Multicast with DatagramChannel and NetworkInterface in Java 15+

## 1. Objectives

**IP multicast** enables a sender to transmit **one UDP datagram to a group address** so that sockets that have **joined the multicast group** on appropriate network interfaces can receive that datagram. It is not TCP, not UDP broadcast, and carries no promise that every member will receive a message.

In Java 15+, you can use the Java NIO API **`java.nio.channels.DatagramChannel`** together with **`java.net.NetworkInterface`**, **`MulticastChannel.join(...)`**, and **`MembershipKey`**. These APIs have existed since Java 7, remain supported in modern Java, and allow managing multicast with `ByteBuffer`, non-blocking I/O, and `Selector`.

This lesson answers the core questions:

1. How do **group**, **interface**, **local UDP port**, and **source IP** differ?
2. Why open `DatagramChannel.open(StandardProtocolFamily.INET)` for IPv4 groups or `INET6` for IPv6 groups?
3. In what order do you set `SO_REUSEADDR`, bind the **wildcard** address, and call `join(group, networkInterface)`?
4. What are the roles of `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, and `IP_MULTICAST_LOOP`?
5. How do you use `MembershipKey` to inspect membership, `drop`, `block`/`unblock`, or perform source-specific joins?
6. How do you send with `send(ByteBuffer, SocketAddress)` and receive with `receive(ByteBuffer)`, managing buffers, timeouts, and errors properly?
7. Why does multicast require **interface/routing/firewall** policies, and why must membership never be treated as proof that packets were received or senders authenticated?

**Scope:** presents only APIs and knowledge **that still apply today**, aligned with Java 15+ and modern JDKs. Examples are compiled with `--release 15` and should be run on a vendor-supported JDK.

## 2. IP multicast architecture: one sender, many receivers

With UDP unicast, a packet is sent to **one destination IP address**. With IP multicast, the destination is a **group address**; multiple applications/sockets on one or more machines can join the group to receive datagrams when the OS and network deliver them.

```text
                             UDP datagram
                             group 239.255.42.99:5000
       Sender  ─────────────────────┬──────────────────────┐
                                    │                      │
                          Multicast-aware network         │
                                    │                      │
                          Receiver A                 Receiver B
                          join(group, nicA)          join(group, nicB)
                          bind(*:5000)               bind(*:5000)
```

The diagram only illustrates the concept: **a packet is not guaranteed to be replicated to every socket**. Actual conditions include network interface configuration, multicast routing/switches, OS, IGMP/MLD, firewalls, TTL/hop limits, network policies, and active membership.

### Components with distinct roles

| Component | In Java | Role |
| --- | --- | --- |
| **Multicast group IP** | `InetAddress group` | **Receiving group** address; not the IP of a single machine |
| **UDP port** | `InetSocketAddress(port)` | Port that the receiver **binds** to receive datagrams sent to that group/port |
| **Local interface** | `NetworkInterface ni` | Network interface on which this host **joins the group**; e.g., Ethernet/Wi-Fi card or another adapter |
| **Membership** | `MembershipKey` | Token representing a specific membership of **channel + group + interface**, optionally plus source IP |
| **Sender IP** | `SocketAddress` from `receive` | Source endpoint of each datagram; **not inherently a trusted identity** |
| **Outgoing interface** | `IP_MULTICAST_IF` | Network interface used to **send** multicast; not equivalent to joining to **receive** |

A single application can both send and receive. **A sender does not need to join the group to send.** A receiver needs an active membership on the appropriate interface, and the socket must bind the matching receive port.

### How does multicast differ from broadcast?

- **Unicast:** destination is one specific endpoint, e.g., `192.0.2.10:5000`.
- **IPv4 broadcast:** sends to the network/subnet broadcast address when permitted by the network; not based on a multicast group's `MembershipKey`.
- **Multicast:** sends to a **group IP**, and receivers opt in by joining the group; the network may use IGMP/MLD to learn delivery paths.

Do not use `SO_BROADCAST` in place of `join(...)`. `SO_BROADCAST` is not a prerequisite for sending multicast datagrams.

## 3. Group addresses: IPv4, IPv6, and scope

### 3.1. IPv4 multicast

IPv4 multicast uses the **224.0.0.0/4** range. Not every address in this range should be used arbitrarily: there are groups reserved for system protocols, allocated ranges/addresses, and specific operational requirements.

This lesson uses the illustrative address **`239.255.42.99`**, from the **administratively scoped IPv4 multicast (239.0.0.0/8)** range. This is an address for **experimenting inside networks you control**, not a global conflict-free group. In real products, organizations should **manage group addresses and ports** to avoid colliding with other applications.

```java
InetAddress group = InetAddress.getByName("239.255.42.99");
if (!group.isMulticastAddress()) {
    throw new IllegalArgumentException("Not a multicast address");
}
```

This is an illustrative snippet inside a method that declares `throws Exception` or handles `UnknownHostException`.

### 3.2. IPv6 multicast

IPv6 multicast uses addresses starting with **`ff00::/8`**. IPv6 multicast scope is encoded in the address (e.g., corresponding link-local/site-local scopes); link-local addresses require an **appropriate scope/interface**. For IPv6 groups, open the channel with `StandardProtocolFamily.INET6` and choose a `NetworkInterface` with a matching IPv6 address.

**Do not** use an IPv4 channel and assume it can join every IPv6 group. The Javadoc requires using the **protocol family** matching the group; mixing IPv4/IPv6 on a single socket is **OS/JDK-dependent** and not portable.

### 3.3. Multicast does not automatically traverse the Internet or routers

- Not every switch/router/VPN/cloud network supports IP multicast.
- **TTL/hop limit** bounds hop count; small values usually keep traffic on the local network, and are not a security mechanism.
- Local/administrative-scoped groups require matching network policies.
- Standard NAT and many cloud VPCs do not automatically route IP multicast across zones or over the Internet.
- `NetworkInterface.supportsMulticast() == true` only reports that the **interface is reported as multicast-capable**; it does not guarantee routers will forward group packets to the receiver.

**Verifying that the join API succeeded and verifying that datagrams are actually received are two different tests.**

## 4. NetworkInterface: selecting the exact ingress/egress interface of the machine

`java.net.NetworkInterface` represents a **physical or virtual** network interface. A machine may have Ethernet, Wi-Fi, VPN, bridges, container/VM adapters, and loopback; each interface has its own name/id, set of IP addresses, and status.

Key APIs:

| API | Meaning |
| --- | --- |
| `NetworkInterface.getNetworkInterfaces()` | Lists current interfaces |
| `NetworkInterface.getByName(String)` | Selects an interface by **OS name** |
| `NetworkInterface.getByInetAddress(InetAddress)` | Finds the interface owning a given local IP |
| `getName()` / `getDisplayName()` | Technical name / display name |
| `isUp()` | OS reports the interface is up |
| `supportsMulticast()` | OS reports multicast support |
| `isLoopback()` | Whether it is a loopback interface |
| `getInetAddresses()` | Lists IPv4/IPv6 addresses on the interface |
| `getIndex()` | Interface index, useful with IPv6 scoped addresses |

Example listing interfaces that are up and support multicast:

```java
for (NetworkInterface ni :
        java.util.Collections.list(NetworkInterface.getNetworkInterfaces())) {
    if (ni.isUp() && ni.supportsMulticast()) {
        System.out.println(ni.getName());
    }
}
```

This is an illustrative snippet requiring `import java.net.NetworkInterface` inside a method with `throws Exception`. Interface name output is **OS-dependent**, so do not hard-code `eth0`, `en0`, or Windows names in general instructions.

**Choose an interface based on the deployment environment**, rather than blindly taking the first element from the enumeration: the first interface could be a VPN, loopback, virtual bridge, or lack an appropriate IPv4/IPv6 address.

In the runnable example below, the `list` mode lists interfaces that are up, support multicast, **and have at least one IPv4 address**. The user then passes the chosen interface name to `join`, `receive`, or `send` mode.

**Network configuration can change while the JVM is running.** If an interface goes down, changes IP, or VPN settings change, the application must re-check/re-fetch interface info and plan to rejoin groups; do not assume an old membership stays active forever.

## 5. Standard sequence to receive IPv4 multicast

The `MulticastChannel` Javadoc recommends a more portable setup:

1. Open the channel with `DatagramChannel.open(StandardProtocolFamily.INET)` for an IPv4 group.
2. Call `setOption(StandardSocketOptions.SO_REUSEADDR, true)` **before binding** if multiple receivers share a group/port.
3. `bind(new InetSocketAddress(port))` to the **wildcard address** (all suitable local addresses), **not** necessarily to the group IP or a specific local IP.
4. Choose a `NetworkInterface ni` that supports multicast.
5. Call `MembershipKey key = channel.join(group, ni)` to register to receive datagrams sent to the group on that interface.
6. Use `channel.receive(ByteBuffer)` to receive; decode only the actual bytes read.
7. In `finally`, call `key.drop()` or close the channel to leave the group.

Code template:

```java
try (DatagramChannel channel =
         DatagramChannel.open(StandardProtocolFamily.INET)) {
    channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    channel.bind(new InetSocketAddress(5000)); // Wildcard: port 5000

    MembershipKey key = channel.join(group, ni);
    try {
        ByteBuffer buffer = ByteBuffer.allocate(2048);
        SocketAddress sender = channel.receive(buffer);
        buffer.flip();
        // Process exactly buffer.remaining() bytes and validate sender/payload.
    } finally {
        key.drop();
    }
}
```

This is an **illustrative snippet**, assuming variables `group` and `ni` and imports `java.net.*`, `java.nio.*`, `java.nio.channels.*`. In blocking mode, `receive` can **wait indefinitely** if no packet arrives, so the complete example uses `Selector`/timeout instead of unbounded blocking.

### 5.1. Why bind wildcard?

A multicast group address is a **logical packet destination**, not a network card's unicast address. When binding a socket to a **specific unicast address** instead of wildcard, the Javadoc warns that multicast reception can be **OS-dependent**. Wildcard bind + matching UDP port is generally more portable.

`new InetSocketAddress(port)` represents a wildcard local bind for `port`. If multiple receiver processes on the same host share the same group/port, set `SO_REUSEADDR` **before** binding. Some OSes also have `SO_REUSEPORT`, but it is **not guaranteed** to be supported on all platforms; do not rely on it by default or assume identical load balancing across OSes.

### 5.2. Does `join` actually "create the group"?

`channel.join(group, ni)` **does not create** a global multicast group or force all routers to route it immediately. It asks the OS to register membership on the chosen **interface**. Multiple receivers on multiple hosts can register for the same group; one channel can also join **multiple groups** or **the same group on multiple interfaces**, if supported by the OS/JVM.

**Successful join != guaranteed datagram reception.** Network routes, multicast snooping, firewalls, loopback behavior, and the sender using the right outgoing interface/TTL still determine actual delivery.

## 6. MembershipKey: join lifecycle, drop, and metadata

`MulticastChannel.join(group, ni)` returns a **`java.nio.channels.MembershipKey`**:

```java
MembershipKey key = channel.join(group, ni);

System.out.println(key.isValid());          // true right after join
System.out.println(key.group().equals(group));
System.out.println(key.networkInterface().equals(ni));
System.out.println(key.sourceAddress());     // null for any-source join

key.drop();
System.out.println(key.isValid());          // false after drop
```

This is an illustrative snippet assuming prepared variables. `MembershipKey` has these APIs:

| API | Meaning |
| --- | --- |
| `isValid()` | Whether the membership is still valid |
| `drop()` | Leaves the membership; the key becomes invalid |
| `channel()` | The channel on which the membership was created |
| `group()` | The multicast group address |
| `networkInterface()` | The membership's interface |
| `sourceAddress()` | `null` for **any-source membership**; unicast address if source-specific |
| `block(source)` / `unblock(source)` | Filters source IP on an **any-source** key, when supported by the OS |

**`key.drop()` does not close `DatagramChannel`.** You can keep using the channel for other datagrams or join groups again. When the channel closes, associated memberships are also dropped and keys become invalid.

**Drop does not guarantee clearing already-queued packets.** The Javadoc notes that after dropping, datagrams already sitting in the receive buffer may still be read. If the application needs session boundaries, use message IDs/sequences and data validation rather than only checking `isValid()`.

### 6.1. Calling `join(group, ni)` multiple times

For the **same group and same interface** when an **any-source membership** already exists, calling `join(group, ni)` again on the **same channel** typically returns the `MembershipKey` representing that existing membership. Do not think each call creates an "independent subscriber" on the same channel.

If the channel already has **source-specific memberships** for that group/interface, requesting an **any-source membership** may throw `IllegalStateException`. The reverse is also true. This preserves filter consistency.

If an application needs different filtering policies, organize channels/memberships clearly; avoid mixing any-source and source-specific on the same `(group, interface)` of the same channel.

## 7. Network options when sending multicast

For the **sender**, three important options:

| Option | Type | Role |
| --- | --- | --- |
| `StandardSocketOptions.IP_MULTICAST_IF` | `NetworkInterface` | Selects the **outgoing interface** used to send multicast |
| `StandardSocketOptions.IP_MULTICAST_TTL` | `Integer` | Hop count / IP TTL for multicast; for IPv4, usually a small value to limit scope |
| `StandardSocketOptions.IP_MULTICAST_LOOP` | `Boolean` | Whether multicast datagrams may loop back to local receivers; **exact semantics are OS-dependent** |

IPv4 sender configuration:

```java
try (DatagramChannel sender =
         DatagramChannel.open(StandardProtocolFamily.INET)) {
    sender.setOption(StandardSocketOptions.IP_MULTICAST_IF, ni);
    sender.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
    sender.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);

    ByteBuffer data = StandardCharsets.UTF_8.encode("hello-multicast");
    int sent = sender.send(
        data, new InetSocketAddress(group, 5000));
}
```

This is an illustrative snippet; it requires imports `java.net.*`, `java.nio.*`, `java.nio.channels.*`, `java.nio.charset.StandardCharsets`, and `group`/`ni` variables. **No join is needed to send.**

### Very important notes

- `IP_MULTICAST_IF` affects the **outbound path**. It does not replace `join(group, ni)`, which is needed to **receive**.
- `IP_MULTICAST_TTL = 1` typically limits packets to the local subnet/link (in IPv6, the corresponding hop limit); **not a security boundary** or guarantee packets cannot be observed.
- `IP_MULTICAST_LOOP = true` allows loopback capability, though the Javadoc notes the exact effect is **system dependent**. You can join successfully and still not receive self-sent datagrams locally.
- The return value of `send(...)` is the **number of bytes sent** from the ByteBuffer. It is not the number of receivers, packets delivered to peers, or an ACK.
- Sending a datagram does not guarantee a receiver has joined, does not guarantee switches/routers forward it, and does not guarantee the app receives/parses it.

**In practical testing**, a Windows host may `join` successfully on the loopback interface yet fail with `Network is unreachable` when calling `send` to a multicast group via that interface. That is a routing/OS issue, not proof that Java's `join` method is broken. Pick a real suitable network interface, check routes/firewalls, and retry in an environment where multicast is enabled.

## 8. Runnable Java 15+ program: list, join/drop, receive, and send

The program uses **one file** and **four modes** so it does not depend on hardcoded interface names:

- `list`: prints interfaces that are up, support multicast, and have IPv4.
- `join <ifname>`: opens channel, binds, joins group, then drops; **deterministic stdout** if join succeeds.
- `receive <ifname> <port>`: joins group on the chosen port, waits up to 5 seconds for a packet via `Selector`.
- `send <ifname> <port> <text>`: sends **one** UDP multicast datagram to the group/port.

### 8.1. File `MulticastNioDemo.java`

```java
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public final class MulticastNioDemo {
    private static final String GROUP = "239.255.42.99";

    private static NetworkInterface requireInterface(String name) throws Exception {
        NetworkInterface ni = NetworkInterface.getByName(name);
        if (ni == null || !ni.isUp() || !ni.supportsMulticast()) {
            throw new IllegalArgumentException(
                    "Interface missing, down, or without multicast: " + name);
        }
        boolean ipv4 = Collections.list(ni.getInetAddresses()).stream()
                .anyMatch(a -> a instanceof Inet4Address);
        if (!ipv4) {
            throw new IllegalArgumentException(
                    "Interface has no IPv4 address: " + name);
        }
        return ni;
    }

    private static void listInterfaces() throws Exception {
        for (NetworkInterface ni : Collections.list(
                NetworkInterface.getNetworkInterfaces())) {
            if (ni.isUp() && ni.supportsMulticast()
                    && Collections.list(ni.getInetAddresses()).stream()
                    .anyMatch(a -> a instanceof Inet4Address)) {
                System.out.println(ni.getName());
            }
        }
    }

    private static void runMembership(NetworkInterface ni) throws Exception {
        InetAddress group = InetAddress.getByName(GROUP);
        try (DatagramChannel channel =
                DatagramChannel.open(StandardProtocolFamily.INET)) {
            channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            channel.bind(new InetSocketAddress(0)); // Wildcard; ephemeral port.
            channel.setOption(StandardSocketOptions.IP_MULTICAST_IF, ni);
            channel.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
            channel.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);
            MembershipKey key = channel.join(group, ni);
            try {
                System.out.println("groupMatches=" + key.group().equals(group));
                System.out.println("interfaceMatches="
                        + key.networkInterface().equals(ni));
                System.out.println("sourceSpecific="
                        + (key.sourceAddress() != null));
                System.out.println("joined=" + key.isValid());
            } finally {
                key.drop();
                System.out.println("afterDrop=" + key.isValid());
            }
        }
    }

    private static void receive(NetworkInterface ni, int port) throws Exception {
        InetAddress group = InetAddress.getByName(GROUP);
        try (DatagramChannel channel =
                DatagramChannel.open(StandardProtocolFamily.INET)) {
            channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            channel.bind(new InetSocketAddress(port)); // Wildcard + port.
            channel.setOption(StandardSocketOptions.IP_MULTICAST_IF, ni);

            MembershipKey key = channel.join(group, ni);
            try {
                channel.configureBlocking(false);
                try (Selector selector = Selector.open()) {
                    channel.register(selector, SelectionKey.OP_READ);
                    System.out.println("listening=" + GROUP + ":" + port);
                    if (selector.select(5000) == 0) {
                        System.out.println("noDatagramWithin5s");
                    } else {
                        ByteBuffer buffer = ByteBuffer.allocate(2048);
                        SocketAddress sender = channel.receive(buffer);
                        if (sender != null) {
                            buffer.flip();
                            System.out.println("message="
                                    + StandardCharsets.UTF_8.decode(buffer));
                            System.out.println("sourceKnown="
                                    + (sender != null));
                        }
                    }
                }
            } finally {
                key.drop();
            }
        }
    }

    private static void send(NetworkInterface ni, int port, String message)
            throws Exception {
        try (DatagramChannel channel =
                DatagramChannel.open(StandardProtocolFamily.INET)) {
            channel.setOption(StandardSocketOptions.IP_MULTICAST_IF, ni);
            channel.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
            channel.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);

            ByteBuffer buffer = StandardCharsets.UTF_8.encode(message);
            int sent = channel.send(buffer,
                    new InetSocketAddress(
                            InetAddress.getByName(GROUP), port));
            System.out.println("sentBytes=" + sent);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && "list".equals(args[0])) {
            listInterfaces();
            return;
        }
        if (args.length < 2) {
            System.out.println(
                "Usage: list | join <ifname> | receive <ifname> <port> "
                + "| send <ifname> <port> <text>");
            return;
        }
        NetworkInterface ni = requireInterface(args[1]);
        switch (args[0]) {
            case "join":
                if (args.length != 2) {
                    throw new IllegalArgumentException("join <ifname>");
                }
                runMembership(ni);
                break;
            case "receive":
                if (args.length != 3) {
                    throw new IllegalArgumentException(
                            "receive <ifname> <port>");
                }
                receive(ni, Integer.parseInt(args[2]));
                break;
            case "send":
                if (args.length != 4) {
                    throw new IllegalArgumentException(
                            "send <ifname> <port> <text>");
                }
                send(ni, Integer.parseInt(args[2]), args[3]);
                break;
            default:
                throw new IllegalArgumentException("Unknown mode");
        }
    }
}
```

This program uses Java SE APIs already present in Java 15: `DatagramChannel`, `MembershipKey`, `NetworkInterface`, `Selector`, `StandardSocketOptions`, `StandardProtocolFamily`, and `ByteBuffer`. It does not use preview APIs, external libraries, or `sun.*` internal classes.

### 8.2. Compile

In the directory containing the file, use a JDK still supported in your environment whose `javac` accepts `--release 15`:

```bash
javac --release 15 -encoding UTF-8 MulticastNioDemo.java
```

### 8.3. List interfaces and test membership

```bash
java MulticastNioDemo list
```

Output depends on the OS; for example `eth0` on Linux or a Java/Windows-assigned name. Pick a **real name from the output** capable of IPv4 multicast. Do not copy `eth0` blindly onto every machine.

Replace `<ifname>` in the commands below with the real name — for instance on a machine with interface `eth0`:

```bash
java MulticastNioDemo join eth0
```

**Exact stdout if the interface and OS allow joining successfully:**

```text
groupMatches=true
interfaceMatches=true
sourceSpecific=false
joined=true
afterDrop=false
```

These five lines were verified by running Java 15-compatible code on **OpenJDK 24** with an interface that permits joining. On machines without a multicast-capable interface, or where the OS/firewall blocks membership, the program may throw an exception and **not** print all those lines; that is an environmental limitation and must not be marked as a fake PASS.

Explanation:

- `groupMatches=true`: `MembershipKey.group()` is the joined address `239.255.42.99`.
- `interfaceMatches=true`: membership is tied to the `NetworkInterface` chosen by the user.
- `sourceSpecific=false`: `join(group, ni)` receives from **any valid source in the group**, so `sourceAddress() == null`.
- `joined=true`: the key is valid right after joining.
- `afterDrop=false`: `drop()` invalidates the key; the program closes the channel upon exiting `try-with-resources`.

**Why bind port 0?** `0` lets the OS assign an ephemeral port; `join` mode only tests membership lifecycle and does not receive packets. This keeps output independent of the ephemeral port number.

### 8.4. Testing send/receive from two terminals

Choose an unused test port, e.g., `48994`. Use **the same multicast group, UDP port, and an interface capable of routing multicast**.

**Terminal A — start the receiver first:**

```bash
java MulticastNioDemo receive eth0 48994
```

When bind/join succeed, the program prints:

```text
listening=239.255.42.99:48994
```

It waits up to about 5 seconds for a packet (because `receive` mode calls `Selector.select(5000)`).

**Terminal B — send promptly before 5 seconds expire:**

```bash
java MulticastNioDemo send eth0 48994 hello-multicast
```

If the sender transmits 15 bytes successfully, Terminal B prints:

```text
sentBytes=15
```

**If multicast is delivered and the receiver gets it in time**, Terminal A can additionally print:

```text
message=hello-multicast
sourceKnown=true
```

**If no datagram is ready within 5 seconds**, Terminal A prints:

```text
noDatagramWithin5s
```

**Important note:** send/receive output is **network-dependent**; no single stdout is guaranteed across all machines. In the Windows test environment used to verify compilation/membership, `join` succeeded, but multicast loopback did not deliver datagrams back to the receiver; on the loopback interface, attempting to send could even fail with `Network is unreachable`. Hence this is a **networking lab exercise**, not a unit test allowed to assume packet delivery is guaranteed.

To test actual network reception more reliably, use two machines on **a multicast-enabled LAN** or a properly administered test network, checking TTL, firewalls, IGMP snooping, and interface routing.

### 8.5. Why use Selector instead of blocking receive?

- `channel.configureBlocking(false)` puts the channel in non-blocking mode.
- `channel.register(selector, SelectionKey.OP_READ)` registers interest in readable data.
- `selector.select(5000)` waits up to about 5 seconds; it does not generate packets.
- When select reports an event, `channel.receive(buffer)` retrieves a datagram if present; in non-blocking mode, `receive` can return `null` if no packet is available at the exact moment of the call.
- `buffer.flip()` switches from writing into the buffer to reading/decoding, preventing decoding unread capacity bytes.
- `StandardCharsets.UTF_8.decode(buffer)` decodes only the remaining data in the buffer, not excess capacity bytes.

**In production applications**, use a multi-iteration **event loop**, inspect all selected keys, handle spurious wakeups and consecutive packets, and integrate deadlines/interrupts/close. The example is capped at one datagram to illustrate the API, not a full multicast server.

### 8.6. Buffer size and datagram handling

`ByteBuffer.allocate(2048)` provides up to 2048 bytes in the example. If a datagram is larger than remaining bytes, `DatagramChannel.receive` **may copy the leading part and discard the remainder** per the Javadoc. UDP does not split a long message across multiple `receive` calls like a TCP stream.

Applications need to:

1. Enforce a maximum message **size limit** (ideally below real MTU to avoid IP fragmentation where appropriate).
2. Validate byte count read, protocol version/length fields, and charset/encoding.
3. Avoid processing unauthenticated, oversized, or quota-exceeding payloads.
4. Not rely on packet order; provide message IDs, sequence numbers, and timeouts/retries if business logic requires them.

## 9. Any-source multicast (ASM) and source-specific multicast (SSM)

### 9.1. ASM — receive from any sender in the group

`join(group, ni)` is **any-source multicast**: the receiver accepts datagrams sent to the group from reachable senders within network scope. `key.sourceAddress()` returns `null`.

If the platform supports **source filtering**, on a **non-source-specific** membership key, you can block/unblock a source IP:

```java
MembershipKey key = channel.join(group, ni);
try {
    key.block(sourceIp);   // Block datagrams from the specified source IP.
    // ...
    key.unblock(sourceIp); // Unblock only if previously blocked.
} finally {
    key.drop();
}
```

This is an **illustrative snippet**; `sourceIp` must be a **unicast address** of the same IPv4/IPv6 family as the group, variables must be valid, and the OS must support filtering. `key.block` can throw `UnsupportedOperationException`; `unblock` can throw `IllegalStateException` if the source was not blocked or the key is invalid.

**Block does not guarantee flushing old packets**: datagrams from the newly blocked source may already sit in the receive buffer and still be received. OS-level source filtering does not replace payload authentication.

### 9.2. SSM — receive only from a chosen source

You can join a group with a **specific source IP**:

```java
MembershipKey sourceKey =
        channel.join(group, ni, trustedSenderIp);
```

This illustrative snippet uses `trustedSenderIp` as a **unicast source IP** matching the group's address family. This key has a non-`null` `sourceAddress()`. This join suits **source-specific multicast** when the network/OS supports IGMPv3 (IPv4) or MLDv2 (IPv6) with matching source reception.

`join(group, ni, source)` may throw `UnsupportedOperationException` if the OS lacks source filtering. Do not casually catch the exception and fall back to ASM **without reviewing security requirements**: ASM accepts from many more sources, changing the policy.

One channel can register **multiple source-specific memberships** for the same group/interface to receive from a set of source IPs; these memberships are cumulative. However, you cannot mix any-source and source-specific for the same group/interface on one channel: the Javadoc specifies `IllegalStateException` on conflict.

### 9.3. Source IP filtering is not end-to-end security

Even SSM is primarily a **network-layer** multicast source selection mechanism, not cryptographic confirmation that content comes from an authenticated identity. Depending on the environment, source IP spoofing and replay can still be concerns.

If payloads are sensitive, use **message authentication**, anti-replay, authorization, and encryption suited for groups, along with **group key distribution/revocation**. Do not treat `key.sourceAddress().equals(ip)` as sender authentication.

## 10. Relationship between multicast and `connect()/disconnect()`

`DatagramChannel` can be `connect(remotePeer)`ed to send/receive datagrams only with **one remote endpoint**; `read/write` work only when connected. However, **multicast membership is not created via connect**.

| Operation | Meaning |
| --- | --- |
| `channel.join(group, ni)` | Joins a **multicast group** on an interface to enable receiving multicast |
| `channel.connect(remote)` | Constrains the socket to **one remote IP + port**, filtering endpoints and enabling `read/write` |
| `channel.disconnect()` | Removes remote endpoint association; does not automatically drop multicast membership |
| `key.drop()` | Cancels **one multicast membership** on the channel; does not close the channel |
| `channel.close()` | Closes the channel; all associated memberships are invalidated |

**Do not use `connect(groupAddress)` as a substitute for `join`.** To receive datagrams sent to a group, join on an interface, bind the right port, and ensure network multicast works.

For a multicast receiver handling multiple senders, typically **leave the channel unconnected** and use `receive(ByteBuffer)` to obtain each packet's sender address. A sender can use `send(ByteBuffer, groupSocketAddress)` while unconnected.

## 11. Choosing an interface with multiple NICs, VPNs, or containers

Common issues:

- Machine has both Wi-Fi and Ethernet: sender transmits on interface A while receiver joins the group on interface B; packets may not reach each other.
- Docker/VM/VPN adds virtual interfaces; `supportsMulticast()` may return `true` while network virtualization does not forward multicast across boundaries.
- Network routes or group memberships are blocked by firewalls/switches/IGMP snooping.
- Machine has both IPv4 and IPv6: channel family and group family mismatch.
- Interface index, IP, or up/down state changes while the app runs, rendering previously joined memberships ineffective.
- Local multicast loopback is handled differently across OSes; `IP_MULTICAST_LOOP=true` does not guarantee self-delivery.

### Diagnostic procedure

1. Use `list` mode to inspect candidate interfaces.
2. Verify the actual interface has a matching IPv4/IPv6 address, is `isUp()`, and `supportsMulticast()`.
3. Run `join` mode. If it succeeds, **only conclude that the membership API works on that interface**, not that routing or reception works.
4. Start `receive` before `send` on the same group/port/interface; ensure the receiver has not timed out.
5. If the sender throws `Network is unreachable`, inspect routes/adapters/outgoing interface; switch to an interface with a valid multicast route.
6. If `send` returns bytes but the receiver times out, inspect firewalls, `IP_MULTICAST_LOOP`, IGMP/MLD, switch snooping, TTL/hop limit, and whether packet sources match the network.
7. If packets arrive with garbled content, check `ByteBuffer` position/limit, charset, length, and application protocol, rather than decoding full capacity.
8. Inspect production networks with authorized OS/router observability tools, rather than writing an unbounded packet-capture app or flooding multicast into out-of-scope networks.

## 12. Common errors and causes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `IllegalArgumentException` in `join` | `group` is not a multicast address, wrong IP family, or invalid source IP | Use a valid group, open matching `INET/INET6`, unicast source of same family |
| `UnsupportedOperationException` | Platform lacks multicast/source filtering or corresponding protocol family | Verify OS/network/provider; with SSM do not fall back to ASM against policy |
| `IllegalStateException` in `join` | Mixing any-source and source-specific memberships for the same group/interface | Pick one mode per (channel, group, interface) or use separate channels |
| `IllegalStateException` in `block/unblock` | Invalid key, SSM key, or source not blocked before calling unblock | Check `isValid()`/`sourceAddress()` and block state |
| `Network is unreachable` or `SocketException` on send | Network interface/route cannot reach multicast destination | Choose right interface, route, family; do not blame decoding code |
| `BindException: Address already in use` | Port already in use, `SO_REUSEADDR` set after bind, or OS policy | Set `SO_REUSEADDR` before bind; check port/processes |
| `receive` returns `null` | Non-blocking channel with no datagram ready yet | Wait via `Selector`/event loop; do not dereference null |
| `Selector.select(timeout) == 0` | No read event within deadline | Check sender, multicast delivery, firewall, port, and TTL |
| Wrong `StandardSocketOptions.IP_MULTICAST_IF` | Sending via a different NIC than receiver/multicast network | Pick the right `NetworkInterface` and check routes |
| `MembershipKey.isValid() == false` | Dropped or channel closed | Rejoin if channel is still open, or open a new channel |
| Still receiving datagrams after `drop` | Packets already queued in receive buffer | Do not treat `drop` as a flush; check generation/session |
| Truncated datagram | `ByteBuffer` lacks enough remaining bytes | Design reasonable payload limits and buffer sizes |
| `NotYetConnectedException` on `read/write` | Unconnected channel | Use `send/receive` or connect intentionally |
| Receiver receives one source then "loses" others | Channel was `connect`ed to a remote peer | Use an unconnected receiver and `join` the proper group |
| IPv6 fails while IPv4 works | Wrong `INET6`, scope id/interface, or network policy | Pick IPv6 group, `INET6` family, and matching IPv6 interface |
| Only one receiver receives across multiple processes | OS socket reuse/multicast delivery is platform-dependent | Configure `SO_REUSEADDR` before bind and verify actual deployment |
| Receiver gets "unexpected" packets | Multiple senders in group or unauthenticated data | Validate sender, message version, key ID, MAC/signature, and replay protection |

## 13. Multicast security and proper operations

**Multicast is an IP-layer distribution mechanism**, not a private channel:

- **No authentication:** anyone able to send to the group can inject UDP packets into the system depending on environment.
- **No encryption:** group members or traffic observers can read payloads if the protocol is unencrypted.
- **No replay protection:** packets can be replayed. Apps need appropriate nonce/sequence/timestamp policies.
- **No reliability:** packets can be lost, duplicated, delayed, or reordered; if needed, design an application-layer protocol.
- **No automatic backpressure like TCP:** if senders transmit too fast, receivers or the network can overload.
- **No built-in group membership authorization in Java:** `join` does not prove a user is authorized to access content.

When data is valuable or sensitive:

1. Choose appropriate group scope and TTL in coordination with network policy; do not treat TTL as a security boundary.
2. Restrict senders/receivers using firewalls, network ACLs, and proper network segmentation.
3. Use **encryption and message authentication** via a suitable group protocol, managing group keys and rotation/revocation.
4. Include source ID/key ID, sequence, nonce, and verify integrity before processing data.
5. Limit message sizes, join counts, receive buffers, and processing rates to mitigate DoS.
6. Log essential metadata while avoiding secrets or sensitive payloads.
7. Do not rely on fixed `NetworkInterface.getName()` values across VMs/VPNs/environments; allow interface configuration and revalidation.

If the system lacks multicast routing yet needs to fan out events to many clients, consider a publish/subscribe system, message broker, or appropriate unicast fan-out mechanism. **Do not** default to multicast for every application merely because it appears to reduce send calls.

## 14. Self-check checklist

- [ ] Is the group a **valid multicast IP**, allocated/managed for the application, avoiding reserved groups?
- [ ] Does `DatagramChannel.open(StandardProtocolFamily.INET/INET6)` match the IPv4/IPv6 group?
- [ ] Is the interface chosen by **name/configuration**, `isUp()`, and `supportsMulticast()`, with the matching IP family?
- [ ] Does the receiver call `setOption(SO_REUSEADDR, true)` **before** wildcard `bind(port)`?
- [ ] Does the receiver call `join(group, ni)` and hold `MembershipKey` until leaving the group?
- [ ] Have you distinguished **`IP_MULTICAST_IF` = outgoing interface** from `join(..., ni) = incoming group membership`?
- [ ] Have you set TTL/hop limit per routing scope and noted that `IP_MULTICAST_LOOP` is OS-dependent?
- [ ] Does the sender use `channel.send(buffer, group:port)`, without assuming it must join to send?
- [ ] Does the receiver use `receive`/Selector in the proper blocking mode, handling `null` and buffer `flip()`?
- [ ] Are datagrams validated for length, source, protocol version, session, and authentication before use?
- [ ] When using source filtering, does the OS support SSM/block/unblock? Did you avoid mixing ASM and SSM for the same group/interface?
- [ ] When calling `key.drop()`, have you accounted for queued datagrams and cleanup in `finally`?
- [ ] Have you tested **membership lifecycle** independently of **datagram delivery**, rather than forcing a unit test to "always receive" on every OS?
- [ ] When deploying, have you checked switches/routers/firewalls/IGMP/MLD/VPN/containers and set up proper logs/metrics?
- [ ] When data is sensitive, have you used appropriate encryption/authentication and replay protection?

## 15. Official documentation still in use

- **Java SE 15 `java.nio.channels.DatagramChannel`** — `open(INET/INET6)`, `bind`, `send`, `receive`, and NIO APIs: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/nio/channels/DatagramChannel.html
- **Java SE 25 `DatagramChannel`** — modern API specification: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html
- **Java SE 15 `MulticastChannel`** — `join(group, interface)`, source-specific join, and configuration requirements: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/nio/channels/MulticastChannel.html
- **Modern Java SE `MulticastChannel`** — group multicast and source filtering: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/MulticastChannel.html
- **Java SE 15 `MembershipKey`** — `isValid`, `drop`, `block`, `unblock`: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/nio/channels/MembershipKey.html
- **Modern Java SE `NetworkInterface`** — interface discovery, `supportsMulticast()`, IP addresses, and status: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/NetworkInterface.html
- **Modern Java SE `StandardSocketOptions`** — `SO_REUSEADDR`, `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/StandardSocketOptions.html
- **RFC 1112 — Host Extensions for IP Multicasting**, IPv4 multicast model: https://www.rfc-editor.org/rfc/rfc1112
- **RFC 2365 — Administratively Scoped IP Multicast**, 239.0.0.0/8 scope: https://www.rfc-editor.org/rfc/rfc2365
- **RFC 3376 — IGMPv3**, IPv4 source filtering: https://www.rfc-editor.org/rfc/rfc3376
- **RFC 3810 — Multicast Listener Discovery Version 2 (MLDv2)**, IPv6 multicast listener/source filtering: https://www.rfc-editor.org/rfc/rfc3810
- **RFC 8085 — UDP Usage Guidelines**, UDP limits and operational rules: https://www.rfc-editor.org/rfc/rfc8085

**Conclusion:** With Java 15+, the standard pattern for receiving IP multicast is **pick the right `NetworkInterface` → open `DatagramChannel` matching the IP family → enable `SO_REUSEADDR` before wildcard bind → `join(group, ni)` → call `receive(ByteBuffer)` → `MembershipKey.drop()` when finished**. For senders, set `IP_MULTICAST_IF` and TTL/hop limit, then `send` to group/port. These APIs still apply in modern Java, while **routing, delivery, and authentication** remain distinct responsibilities of the OS, network, and application.