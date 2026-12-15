# Java 7 — Sockets and Multicast: MembershipKey, Network Interfaces, and Source Addresses

## 1. The Big Picture

When a host sends UDP multicast, it transmits a datagram to an **IP multicast group address and UDP port** rather than opening separate connections to each recipient. A receiving host must have a socket bound to the corresponding port, subscribe to the group on the **right network interface**, and have the network/OS deliver the datagram to that socket.

In Java NIO.2, `DatagramChannel` implements `MulticastChannel`. Calling `join(...)` returns a `MembershipKey`. This key does not hold packet contents; rather, it describes **a channel's membership for a group, a network interface, and optionally a sender source**.

This lesson focuses on three components:

- **MembershipKey:** metadata, `isValid()` state, `drop()`, changing memberships, and `block`/`unblock`.
- **NetworkInterface:** choosing the right interface for receiving multicast; distinguishing it from the outgoing interface configured via `IP_MULTICAST_IF`.
- **Source address:** distinguishing *Any-Source Multicast* (ASM) from *Source-Specific Multicast* (SSM); the source configured in `sourceAddress()` is not the sender of the most recent datagram.

These APIs appeared in Java 7 and **still apply in Java 17+**. Examples use the JDK 17 API without deprecated approaches.

### 1.1. IP, Port, and Membership Diagram

```text
Sender A 192.0.2.10:41000 -------\
                                  \
                                   >---- 239.255.42.99:5000
                                  /          IP group + UDP port
Sender B 198.51.100.20:42000 ---/                    |
                                                      v
                  Receiver host with NetworkInterface N
                       |
                       +-- DatagramChannel.bind(0.0.0.0:5000)
                       |
                       +-- join(239.255.42.99, N)
                       |       -> ASM key, receives from any valid source
                       |
                       +-- or join(239.255.42.99, N, senderA)
                               -> SSM key, only source IP A
```

`192.0.2.0/24` and `198.51.100.0/24` are **documentation example ranges**, not real senders on a network. Do not expect to receive packets from those addresses.

| Component | Meaning |
| --- | --- |
| Multicast group | Destination IP address shared by receivers |
| UDP port | Destination port of the datagram; belongs to socket bind/send, **not** a field on `MembershipKey` |
| `NetworkInterface` | Specific NIC the receiver uses to join the group |
| Source IP | Sender's IP; can be used for membership filtering |
| Source UDP port | Port of the incoming datagram; **not** part of the source-specific membership API |
| `MembershipKey` | Token describing and managing one membership of a channel |

**UDP does not guarantee complete, ordered, duplicate-free delivery or confirmation.** Membership only asks the OS to subscribe to the group and filter sources; it does not replace an application protocol.

## 2. APIs to Know

| API | Purpose |
| --- | --- |
| `DatagramChannel.open(StandardProtocolFamily.INET)` | Creates a UDP channel for IPv4 |
| `DatagramChannel.open(StandardProtocolFamily.INET6)` | Creates a UDP channel for IPv6 when supported |
| `DatagramChannel.bind(...)` | Binds the socket to a local UDP port |
| `MulticastChannel.join(group, interf)` | ASM membership on a network interface |
| `MulticastChannel.join(group, interf, source)` | SSM membership for a source IP |
| `MembershipKey.group()` | Returns the multicast group |
| `MembershipKey.networkInterface()` | Returns the joined network interface |
| `MembershipKey.channel()` | Returns the `MulticastChannel` that created the membership |
| `MembershipKey.sourceAddress()` | Source IP for SSM, or `null` for ASM |
| `MembershipKey.isValid()` | Whether the membership key has not yet been dropped/closed |
| `MembershipKey.drop()` | Leaves the specific membership |
| `MembershipKey.block(source)` | Blocks a source on an ASM key if supported by the OS |
| `MembershipKey.unblock(source)` | Unblocks a previously blocked source |
| `NetworkInterface.isUp()` | Whether the NIC is active according to the OS |
| `NetworkInterface.supportsMulticast()` | Whether the NIC is multicast-capable according to the OS |
| `StandardSocketOptions.SO_REUSEADDR` | Allows multiple sockets to bind the port per platform |
| `StandardSocketOptions.IP_MULTICAST_IF` | Chooses the NIC for **outbound multicast** |
| `StandardSocketOptions.IP_MULTICAST_TTL` | Sets IP multicast hop count limit |
| `StandardSocketOptions.IP_MULTICAST_LOOP` | Configures multicast local loopback |

`DatagramChannel` is also a `SelectableChannel`: it supports `configureBlocking(false)` and `Selector`. However, `MembershipKey` is not an asynchronous `CompletionHandler`; it only manages a **UDP channel's** membership.

## 3. Group Address and IP Type Must Be Valid

The IPv4 multicast range is **224.0.0.0/4**. Many addresses in that range have special purposes; real applications must pick groups per network planning. This lesson uses an example group:

```java
InetAddress group = InetAddress.getByName("239.255.42.99");
if (!group.isMulticastAddress()) {
    throw new IllegalArgumentException("Expected multicast address");
}
```

This is a snippet inside a method importing `java.net.InetAddress` and handling relevant exceptions. The group is in **239.255.0.0/16**, an administratively scoped multicast range allocated within a network, not a global Internet address dedicated solely to this application.

For an IPv4 group, use a `StandardProtocolFamily.INET` channel. For an IPv6 group (in `ff00::/8`), use `INET6` and an appropriate interface/scope. The `MulticastChannel` Javadoc does not guarantee a channel created for one IP family can receive a group of another IP family.

### 3.1. SSM Source Must Be Unicast in the Same Family

The `source` of `join(group,interface,source)` must be a **unicast IP in the same address family** as `group`. For an IPv4 group, use an IPv4 unicast source. For IPv6, use an appropriate IPv6 unicast source; do not pass an IPv4 address or another multicast address as `source`.

The example `InetAddress.getByName("192.0.2.10")` is for documentation only. Production uses the real source IP of an authorized sender.

## 4. `NetworkInterface`: Choosing the Right Interface

A machine may have Ethernet, Wi-Fi, VPN, loopback, container virtual cards, or multiple physical NICs. Multicast subscriptions apply **per interface**, not automatically across the entire host.

Useful checks:

```java
boolean up = nic.isUp();
boolean multicastCapable = nic.supportsMulticast();
boolean loopback = nic.isLoopback();
int index = nic.getIndex();
String name = nic.getName();
```

This is a snippet inside a method where `nic` has been obtained from `NetworkInterface`; checks can throw `SocketException`.

### 4.1. Do Not Hardcode `eth0` or `wlan0`

`NetworkInterface.getByName("eth0")` may return `null` on Windows, macOS, containers, or Linux hosts with different NIC naming. Choose the interface from application config, a known local IP, or by iterating interfaces and checking:

1. `isUp() == true`.
2. `supportsMulticast() == true`.
3. Has an IP address in the same family as the group.
4. Has a valid network path between sender and receiver.
5. Does not belong to a virtual/VPN NIC on the wrong segment.

Do not default to the first NIC in the list in production: enumeration order is not a routing policy.

### 4.2. Iterating IPv4 Interfaces

```java
Enumeration<NetworkInterface> interfaces =
        NetworkInterface.getNetworkInterfaces();

if (interfaces != null) {
    for (NetworkInterface nic : Collections.list(interfaces)) {
        if (nic.isUp() && nic.supportsMulticast()) {
            boolean hasIPv4 = Collections.list(nic.getInetAddresses())
                    .stream().anyMatch(a -> a instanceof Inet4Address);
            if (hasIPv4) {
                System.out.println(nic.getName());
            }
        }
    }
}
```

This is a snippet inside a method requiring imports `NetworkInterface`, `Inet4Address`, `Enumeration`, `Collections`, and handling `SocketException`. Printing NIC names is only for discovery; the final NIC choice must be based on configuration/real infrastructure.

### 4.3. `supportsMulticast` Is Not a Network Health Check

Even when the OS reports that a NIC supports multicast, packets can still fail to arrive because:

- Switches/routers do not forward multicast or IGMP snooping/queriers are misconfigured.
- Firewalls, VPNs, Kubernetes, VMs, or cloud network policies block it.
- The sender picked the wrong outgoing interface or the actual source IP differs.
- Group **and** UDP port do not match.
- TTL/hop count is too small or the group address has restricted scope.
- IPv4/IPv6 family mismatch.
- Source filtering is unsupported by the OS/network.
- UDP packets are lost or the receive buffer is insufficient.

Therefore, use `supportsMulticast()` to check **local capability**, not to declare network connectivity healthy.

## 5. ASM — Receiving from Any Source: `join(group, interface)`

The call:

```java
MembershipKey membership = channel.join(group, nic);
```

creates/returns an **any-source membership**, meaning it receives datagrams sent to `group` on the joined interface without restricting to a single source IP in the `join` call.

Getters on a successful join:

```java
boolean valid = membership.isValid();
InetAddress joinedGroup = membership.group();
NetworkInterface joinedNic = membership.networkInterface();
MulticastChannel owner = membership.channel();
InetAddress source = membership.sourceAddress(); // null for ASM.
```

This is a snippet inside a method with an open `DatagramChannel channel` and valid `group`/`nic`, with corresponding imports.

### 5.1. ASM Does Not Mean Receiving Across All NICs

If a host has Wi-Fi and Ethernet, `join(group,wifi)` does not automatically register the same group on Ethernet. A channel can join multiple groups on multiple interfaces within OS/provider limits, with each membership tied to a specific interface.

### 5.2. Does Repeated ASM Join Yield a New Key?

If the channel already holds a valid ASM membership for **the same group and NIC**, `join(group,nic)` returns **the existing `MembershipKey`**:

```java
MembershipKey first = channel.join(group, nic);
MembershipKey again = channel.join(group, nic);
System.out.println(first == again); // true if membership is still valid.
```

This is not "each join adds an independent subscriber." If two components borrow the same key and one calls `drop()`, the other's membership is removed too. Applications with multiple consumers must manage leases/ownership in their own layer.

### 5.3. Can ASM Filter Sources?

You can use `MembershipKey.block(source)`/`unblock(source)` **if the OS supports source filtering**. `sourceAddress()` of the ASM key remains `null`; blocking does not turn the key into SSM.

## 6. SSM — Only One Source: `join(group, interface, source)`

The call:

```java
MembershipKey fromA = channel.join(group, nic, sourceA);
```

represents receiving from source IP `sourceA` sent to `group` on `nic`. When successful, `fromA.sourceAddress().equals(sourceA)` is `true`.

Difference from ASM:

| Mode | Join Call | Meaning |
| --- | --- | --- |
| Any-source multicast (ASM) | `join(group,nic)` | Receives from sources sending to the matching group |
| Source-specific multicast (SSM) | `join(group,nic,sourceA)` | Receives from specific source IP A |

With SSM, you can call `join` again for another source B (same group/interface) to receive from A **or** B, with each source having its own key. Repeating a join for the exact same group/interface/source while the key is valid returns the existing key.

### 6.1. Source Filtering Is Optional

`join(group,nic,source)` may throw `UnsupportedOperationException` if the OS does not support multicast source filtering. Do not assume every host supporting ASM also supports SSM. Some environments require IGMPv3/MLDv2 and matching infrastructure config.

### 6.2. Do Not Mix ASM and SSM on the Same Group/Interface/Channel

If ASM is active:

```java
MembershipKey all = channel.join(group, nic);
channel.join(group, nic, sourceA); // IllegalStateException while ASM is active.
```

If SSM is active, joining ASM for the same group/interface on that channel also throws `IllegalStateException`. To switch modes, coordinate dropping old memberships first, then rejoin. Do not let two modules mutate shared memberships independently.

### 6.3. Source Is an IP, Not a Port or Identity

`sourceAddress()` describes the **configured** source IP for SSM. It contains no sender port, no password, identity, or signature, and is not the address of the most recently received datagram. To learn the actual source IP **and port** of a packet, inspect the `SocketAddress` returned by `DatagramChannel.receive(buffer)`.

## 7. `block` and `unblock`: Rejecting One Source on ASM

With an ASM key, you can block a source:

```java
MembershipKey all = channel.join(group, nic);
try {
    all.block(sourceA);
    // End of period where packets from A are unwanted.
    all.unblock(sourceA);
} catch (UnsupportedOperationException unsupported) {
    // No OS-level source filtering in this environment.
}
```

This is a snippet inside a method handling `IOException` from `block`/`join`. Filtering results can be affected by datagrams **already in the socket receive buffer before `block`**; there is no guarantee those packets are purged.

### 7.1. Blocking A Differs from Receiving Only A

- ASM + `block(A)`: receives from sources **except A**.
- SSM + `join(...,A)`: receives **only from A**.

Swapping these two meanings causes major bugs in allow-list applications.

### 7.2. Exception Warnings

- `block(source)` on an SSM key: `IllegalStateException`.
- `block(source)` on an invalid key: `IllegalStateException`.
- `block(source)` with a non-unicast source IP or mismatched family: `IllegalArgumentException`.
- `block(source)` if OS lacks source filtering: `UnsupportedOperationException`.
- `block(source)` when source is already blocked: no further effect.
- `unblock(source)` when source is not currently blocked or key is invalid: `IllegalStateException`.

There is no public API on `MembershipKey` to list all blocked sources. If an application updates policy dynamically, track the blocked set yourself and synchronize transitions.

### 7.3. `block` Is Not an Absolute Security Filter

IP-level filtering does not authenticate the sender. Source IPs can change via NAT/routing, some networks allow spoofing, and datagrams may already be buffered. For sensitive messages, verify identity and integrity at the protocol/application layer.

## 8. `MembershipKey`: Valid Lifecycle, Drop, Channel Close, Rejoin

```text
join() succeeds ──────────► MembershipKey VALID
                                  |
                     +------------+------------+
                     |                         |
                 key.drop()            channel.close()
                     |                         |
                     +------------+------------+
                                  |
                          MembershipKey INVALID
                                  |
                      Cannot revive the old key
                                  |
                 Channel still open? Can rejoin
                        and obtain a new key
```

Contract:

1. Key is valid upon creation.
2. `drop()` leaves the exact membership represented by the key.
3. `drop()` **does not** close the entire `DatagramChannel`.
4. Calling `drop()` again when already invalid is a no-op.
5. `DatagramChannel.close()` drops memberships and invalidates keys.
6. An invalid key **can never become valid again**, even after rejoining.
7. If the channel remains open, you can rejoin to get a new key, subject to OS allowance.
8. Getters `group()/channel()/networkInterface()/sourceAddress()` continue to return initial metadata even when the key is invalid.
9. Already-buffered datagrams may still reach the app after `drop`.
10. `isValid()==true` confirms **membership state**, not end-to-end multicast connectivity.

### 8.1. Lifecycle Across Multiple Components

If the same key is shared by components A and B, A calling `drop()` stops B from receiving the group. Use a `MulticastSubscriptionManager` holding ownership; consumers acquire/release leases, and only the manager decides to `drop` when no consumers remain. Java does not reference-count repeated joins automatically.

### 8.2. Concurrency Between `isValid` and `drop`

One thread might observe `isValid()==true` and another thread call `drop()` immediately after: an unlocked check does not guarantee membership survives for the next operation. Use a lock, serialized executor, or state machine when multiple threads coordinate `join`/`drop`/`block`/`unblock`/`close`.

## 9. Complete Java 17+ Example: Testing `MembershipKey` Lifecycle

The program below selects an active IPv4 multicast NIC. It **does not receive packets**; it only tests join, getters, drop, rejoin, and close so it does not depend on another host sending traffic.

**File: `MembershipLifecycleDemo.java`**

```java
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.SocketException;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.net.StandardSocketOptions;
import java.nio.channels.DatagramChannel;
import java.nio.channels.MembershipKey;
import java.util.Collections;
import java.util.Enumeration;

public class MembershipLifecycleDemo {
    static boolean hasIPv4(NetworkInterface nic) {
        return Collections.list(nic.getInetAddresses()).stream()
                .anyMatch(a -> a instanceof Inet4Address);
    }
    static NetworkInterface findInterface() throws SocketException {
        Enumeration<NetworkInterface> items = NetworkInterface.getNetworkInterfaces();
        if (items == null) return null;
        NetworkInterface fallback = null;
        for (NetworkInterface nic : Collections.list(items)) {
            if (nic.isUp() && nic.supportsMulticast() && hasIPv4(nic)) {
                if (!nic.isLoopback()) return nic;
                if (fallback == null) fallback = nic;
            }
        }
        return fallback;
    }

    public static void main(String[] args) throws Exception {
        NetworkInterface nic = findInterface();
        if (nic == null) {
            System.out.println("SKIPPED: no active multicast-capable IPv4 interface");
            return;
        }
        InetAddress group = InetAddress.getByName("239.255.42.99");
        MembershipKey original;
        try (DatagramChannel channel = DatagramChannel.open(StandardProtocolFamily.INET)) {
            channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            channel.bind(new InetSocketAddress(0));

            original = channel.join(group, nic);
            System.out.println("group is multicast = " + group.isMulticastAddress());
            System.out.println("membership valid = " + original.isValid());
            System.out.println("group matches = " + original.group().equals(group));
            System.out.println("interface matches = " + original.networkInterface().equals(nic));
            System.out.println("any-source key = " + (original.sourceAddress() == null));
            System.out.println("channel matches = " + (original.channel() == channel));
            System.out.println("repeated join same key = " + (channel.join(group, nic) == original));

            original.drop();
            System.out.println("valid after drop = " + original.isValid());
            original.drop(); // Idempotent after drop.
            MembershipKey replacement = channel.join(group, nic);
            System.out.println("rejoin yields fresh key = " +
                    (replacement != original && replacement.isValid()));
            System.out.println("old key remains invalid = " + !original.isValid());
            original = replacement;
        }
        System.out.println("valid after channel close = " + original.isValid());
    }
}
```

Compile and run:

```bash
javac --release 17 MembershipLifecycleDemo.java
java MembershipLifecycleDemo
```

**Verified stdout on JDK 24 on Windows with an IPv4 multicast NIC:**

```text
group is multicast = true
membership valid = true
group matches = true
interface matches = true
any-source key = true
channel matches = true
repeated join same key = true
valid after drop = false
rejoin yields fresh key = true
old key remains invalid = true
valid after channel close = false
```

If **no NIC is found**, the program prints:

```text
SKIPPED: no active multicast-capable IPv4 interface
```

If a qualifying NIC exists on paper yet the OS/network rejects the join, the program throws an exception. Do not silently print PASS when joining actually failed.

**Learning points:** the same key is returned when repeating a valid ASM join; `drop` invalidates; rejoining creates a new key rather than reviving the old one; closing the channel invalidates the last key. Port `0` is only an ephemeral port because this demo does not receive packets from the network.

## 10. Complete Java 17+ Example: ASM Block and SSM Source

The second program tests both source-filtering modes on **two separate channels**, avoiding an ASM/SSM conflict on the same group/interface/channel.

**File: `SourceFilterDemo.java`**

```java
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.net.StandardSocketOptions;
import java.nio.channels.DatagramChannel;
import java.nio.channels.MembershipKey;
import java.util.Collections;

public class SourceFilterDemo {
    static NetworkInterface choose() throws Exception {
        var all = NetworkInterface.getNetworkInterfaces();
        if (all == null) return null;
        NetworkInterface fallback = null;
        for (NetworkInterface nic : Collections.list(all)) {
            if (!nic.isUp() || !nic.supportsMulticast()) continue;
            if (Collections.list(nic.getInetAddresses()).stream()
                    .noneMatch(a -> a instanceof Inet4Address)) continue;
            if (!nic.isLoopback()) return nic;
            fallback = nic;
        }
        return fallback;
    }
    public static void main(String[] args) throws Exception {
        NetworkInterface nic = choose();
        if (nic == null) {
            System.out.println("SKIPPED: no multicast IPv4 interface");
            return;
        }
        InetAddress group = InetAddress.getByName("239.255.42.100");
        InetAddress allowedSource = InetAddress.getByName("192.0.2.10");

        try (DatagramChannel receiver =
                DatagramChannel.open(StandardProtocolFamily.INET)) {
            receiver.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            receiver.bind(new InetSocketAddress(0));
            MembershipKey allSources = receiver.join(group, nic);
            try {
                allSources.block(allowedSource);
                System.out.println("ASM block result = " +
                        (allSources.sourceAddress() == null && allSources.isValid()));
                allSources.unblock(allowedSource);
                System.out.println("ASM unblocked = true");
            } catch (UnsupportedOperationException unsupported) {
                System.out.println("ASM source filtering unsupported");
            } finally {
                allSources.drop();
            }
        }

        try (DatagramChannel receiver =
                DatagramChannel.open(StandardProtocolFamily.INET)) {
            receiver.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            receiver.bind(new InetSocketAddress(0));
            try {
                MembershipKey onlySource = receiver.join(group, nic, allowedSource);
                System.out.println("SSM source matches = " +
                        allowedSource.equals(onlySource.sourceAddress()));
                System.out.println("SSM key valid = " + onlySource.isValid());
                try {
                    onlySource.block(allowedSource);
                    System.out.println("unexpected block success");
                } catch (IllegalStateException expected) {
                    System.out.println("SSM block rejected = true");
                }
                onlySource.drop();
            } catch (UnsupportedOperationException unsupported) {
                System.out.println("SSM source filtering unsupported");
            }
        }
    }
}
```

Compile and run:

```bash
javac --release 17 SourceFilterDemo.java
java SourceFilterDemo
```

**Verified stdout on Windows/JDK 24 with source filtering:**

```text
ASM block result = true
ASM unblocked = true
SSM source matches = true
SSM key valid = true
SSM block rejected = true
```

If the OS does not support source filtering, the respective branches may print `ASM source filtering unsupported` and/or `SSM source filtering unsupported`. If no suitable NIC exists, it prints `SKIPPED: no multicast IPv4 interface`.

The address `192.0.2.10` is only a **sample** source IP for the filter; the program does not send packets from that IP. If an `IOException` occurs during `join` due to the network/OS, the error propagates rather than pretending it was `UnsupportedOperationException`.

## 11. Receive Interface and Send Interface Are Two Separate Settings

Receiver:

```java
MembershipKey key = receiver.join(group, receiverNic);
```

Sender:

```java
sender.setOption(StandardSocketOptions.IP_MULTICAST_IF, senderNic);
```

`join` uses a NIC to **subscribe to receive a group**; `IP_MULTICAST_IF` on the **sender `DatagramChannel`** selects the NIC for **outbound** multicast datagrams. The two operations do not substitute for each other.

### 11.1. Sending Multicast via `DatagramChannel`

```java
try (DatagramChannel sender =
        DatagramChannel.open(StandardProtocolFamily.INET)) {
    sender.setOption(StandardSocketOptions.IP_MULTICAST_IF, senderNic);
    sender.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
    sender.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);
    ByteBuffer bytes = ByteBuffer.wrap(
            "hello".getBytes(StandardCharsets.UTF_8));
    sender.send(bytes, new InetSocketAddress(group, 5000));
}
```

This is a **snippet inside a method**, requiring `senderNic` as an IPv4-capable `NetworkInterface`, `group` as an IPv4 multicast address, imports `DatagramChannel`, `StandardProtocolFamily`, `StandardSocketOptions`, `ByteBuffer`, `StandardCharsets`, `InetSocketAddress`, and `IOException` handling.

- `IP_MULTICAST_IF`: outgoing multicast interface.
- `IP_MULTICAST_TTL`: hop limit; e.g., `1` to restrict transmission scope.
- `IP_MULTICAST_LOOP`: configures multicast loopback, subject to platform capability and settings.
- `new InetSocketAddress(group,5000)`: **group IP + destination UDP port**, distinct from `MembershipKey.sourceAddress()`.

Calling `send` successfully does not mean any receivers got the data. Do not treat UDP `send` as an application acknowledgment.

### 11.2. The Real Sender Source May Not Be What You Expect

The outbound packet's source IP and source UDP port depend on the NIC, binding, and OS routing. `MembershipKey.sourceAddress()` does not configure a sender's source IP; it is a receiver-side filter in SSM mode.

When receiving a packet, `DatagramChannel.receive(buffer)` returns the `SocketAddress` of the packet's **actual source**. Usually this is an `InetSocketAddress` for IP sockets, from which you read `getAddress()` and `getPort()`. Do not use key metadata to infer the actual sender's address/port.

## 12. Port, Wildcard Bind, and `SO_REUSEADDR`

To receive datagrams sent to `239.255.42.99:5000`, a receiver typically must:

1. Open a `DatagramChannel` with the matching protocol family.
2. Enable `SO_REUSEADDR` **before bind** if multiple sockets share the port.
3. Bind to **wildcard** and UDP port `5000`.
4. Join the group on the appropriate NIC.
5. Call `receive(buffer)` and process datagrams (with timeout/cancellation).

```java
try (DatagramChannel receiver =
        DatagramChannel.open(StandardProtocolFamily.INET)) {
    receiver.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    receiver.bind(new InetSocketAddress(5000));
    MembershipKey key = receiver.join(group, nic);
    try {
        ByteBuffer buffer = ByteBuffer.allocate(2048);
        SocketAddress actualSender = receiver.receive(buffer);
        buffer.flip();
        // Inspect actualSender and parse buffer per protocol.
    } finally {
        key.drop();
    }
}
```

This is a **snippet inside a method**, not an integration example with fixed stdout. Without a sender, `receive` in blocking mode **can wait indefinitely**. Production requires `Selector`/nonblocking mode or a read-stopping policy. `new InetSocketAddress(5000)` binds the wildcard port; binding a specific local address makes multicast reception **implementation-specific**, per the `MulticastChannel` Javadoc.

### 12.1. Nonblocking Receive

With `receiver.configureBlocking(false)`, `receive(buffer)` can return `null` when no packet is available. That does not mean EOF; do not busy-spin. Use `Selector`/readiness or a proper waiting mechanism.

### 12.2. Why Does the Key Not Have a Port?

Membership is described by group/interface/source; the UDP port is set on the socket/destination address. If multiple groups are joined on the same socket/port, `receive` only tells you the datagram's source; you cannot automatically infer the destination group from a key when a socket holds multiple memberships. When distinction is required, separate channels/ports, include payload metadata, or use provider-supported capabilities.

## 13. IPv4, IPv6, IGMP, MLD, and OS Limitations

For IPv4 multicast, the OS/network typically uses IGMP to manage memberships on the network; for IPv6, MLD. Source filtering generally requires matching OS/provider and network support. Java provides the API, but cannot guarantee all switches, routers, firewalls, hypervisors, or cloud fabrics pass multicast.

For IPv6:

- Choose `StandardProtocolFamily.INET6` and an IPv6 multicast group.
- Choose a `NetworkInterface` with a suitable IPv6 address/scope.
- Source-specific filters IPv6 **unicast** addresses.
- For link-local multicast, pay attention to interface index/scope; the same address string on a different interface can have a different context.
- Do not convert an IPv4 address to IPv6 and assume source filtering behaves identically.

**Do not treat a successful join as proof packets will arrive.** Testing delivery requires a real sender, matching group/port, interface and TTL, observing `receive`, and verifying payload and sequence numbers if needed.

## 14. Errors and Exceptions

| Situation | Exception/Behavior |
| --- | --- |
| Group is not IP multicast | `IllegalArgumentException` |
| Group does not match channel family | `IllegalArgumentException` or matching capability error |
| SSM source is not unicast/same family | `IllegalArgumentException` |
| Source filtering unsupported | `UnsupportedOperationException` |
| Multicast unsupported by platform | `UnsupportedOperationException` |
| Join on a closed channel | `ClosedChannelException` |
| Mixing ASM and SSM on same group/interface/channel | `IllegalStateException` |
| `block` on SSM key or invalid key | `IllegalStateException` |
| `unblock` on unblocked source or invalid key | `IllegalStateException` |
| `block` source with wrong address type | `IllegalArgumentException` |
| Join/block fails due to I/O or OS error | `IOException` for join/block with checked I/O |
| Dropping an already invalid key | No effect |
| Interface by name does not exist | `NetworkInterface.getByName(...)` may return `null` |
| NIC is down / non-multicast | Should not attempt join if capability check fails |
| Nonblocking `receive` has no datagram | `receive(...) == null` |
| No packet arrives on right group/port | Blocking `receive` may wait; use a deadline |

**Distinguish unsupported errors from configuration errors.** `UnsupportedOperationException` reports missing capability; `IOException` may indicate interface/routing/permission issues; `IllegalStateException` usually indicates misuse of key/mode in the program. Do not catch all exceptions and report "multicast unsupported."

## 15. Operational Risks

### 15.1. Picking the Wrong NIC

A host has multiple interfaces; picking the first NIC even if it is a VPN or virtual adapter can make `join` succeed while packets never arrive. Allow NIC configuration, log ID, IP family, status, and NIC name—without logging sensitive data.

### 15.2. Source Filtering Is Not Authentication

SSM/`block` relies on source IP, not user identity. If an allowed source can be spoofed/re-addressed or an attacker reaches the network, you still need message integrity and authentication at the application layer when risk is material. SSM does not encrypt content.

### 15.3. Datagrams Already in the Buffer

Calling `block` or `drop` does not mean old packets already sitting in the receive buffer are cleared. On policy transitions, the app may need to inspect sequence/version/source of received packets and manage transitions cleanly.

### 15.4. Port, TTL, NAT, and Firewall

A sender on the right group but wrong UDP port will not reach the app. Low TTL, routers not forwarding multicast, unsupported NAT/cloud fabrics, or blocking firewalls all lose data. `key.isValid()` cannot diagnose any of these issues.

### 15.5. Concurrency and Ownership

Multiple threads can race on `join`/`drop` and changing block lists. A key can be dropped while another thread sees it as valid. The app needs an owner/state machine, synchronized policy updates, and coordinated cleanup; avoid "each request joins and drops" when sharing the same channel/group.

## 16. Review Checklist

- [ ] Verified group is a multicast IP and within the planned range?
- [ ] Channel opened with `INET` or `INET6` matching the group?
- [ ] `NetworkInterface` selected from config/infrastructure rather than non-portable hardcoded NIC names?
- [ ] Interface `isUp()`, `supportsMulticast()`, and has matching IP family?
- [ ] Understood multicast capability does not guarantee end-to-end delivery?
- [ ] Receiver bound to the target UDP port, typically wildcard?
- [ ] If `SO_REUSEADDR` is needed, was it set **before bind**?
- [ ] Clearly distinguished ASM and SSM?
- [ ] ASM `sourceAddress()==null` handled properly?
- [ ] SSM source is unicast in the same family as the group?
- [ ] Avoided mixing ASM/SSM on the same group/interface/channel?
- [ ] Handled `UnsupportedOperationException` for source filtering?
- [ ] Avoided silently falling back from SSM to ASM if policy requires fail-closed?
- [ ] `block`/`unblock` used only on ASM keys, with blocked sources tracked?
- [ ] Avoided treating `drop` as closing the entire channel?
- [ ] Avoided reusing invalid keys after `drop`/`close`?
- [ ] When rejoining, used the new key without expecting the old key to become valid?
- [ ] Shared subscriptions use owner/leases before dropping?
- [ ] Outbound interface configured separately via `IP_MULTICAST_IF`?
- [ ] Sender sends to matching group + UDP port, with environment-appropriate TTL/loopback?
- [ ] On `receive`, read actual sender from `SocketAddress` rather than guessing from `MembershipKey`?
- [ ] Application handles UDP loss, duplication, and message integrity?
- [ ] Timeout/`Selector` present on receiver when no packets arrive?
- [ ] Verified actual OS/router/firewall/VPN/cloud multicast support?
- [ ] Tests do not strictly assert every datagram loops back on loopback?
- [ ] Metrics exist for join/drop failures and packets received per source/interface?
- [ ] Separate authentication/validation exists if source IP is insufficiently secure?

## 17. Common Misconceptions

**1.** "`join(group,nic)` means join every NIC." — False; one specific NIC.

**2.** "`MembershipKey` contains the UDP port." — False; socket bind/destination holds the port.

**3.** "`sourceAddress` is the IP of whoever sent the last packet." — False; it is the configured IP filter for SSM.

**4.** "`sourceAddress` null means the key is broken." — False; that is a valid ASM key.

**5.** "`supportsMulticast` true means the network will forward packets." — False; routers, firewalls, TTL, port, and sender still matter.

**6.** "`IP_MULTICAST_IF` replaces `join`." — False; `IP_MULTICAST_IF` is the outgoing interface.

**7.** "Calling `join` twice on the same group/interface creates separate subscribers." — False for ASM on the same channel; returns the existing key.

**8.** "`drop` also closes the channel." — False; it only removes the membership.

**9.** "Rejoining revives the old key." — False; the old key is permanently invalid.

**10.** "Closing the channel does not affect `MembershipKey`." — False; keys become invalid.

**11.** "ASM `block(A)` is equivalent to SSM `join(A)`." — False; `block` excludes A, whereas SSM receives only A.

**12.** "`block` can be used on an SSM key." — False; throws `IllegalStateException`.

**13.** "`unblock` on an unblocked source is a no-op." — False; throws `IllegalStateException`.

**14.** "SSM is always supported if ASM works." — False; depends on OS source filtering.

**15.** "Filtering source IP also filters source UDP port." — False; the filter API operates only on source IP address.

**16.** "After `drop`, no old packets remain in the receive buffer." — False; they may still remain.

**17.** "Valid key means data is actively arriving." — False; it is not a network health check.

**18.** "An IPv6 group on an IPv4 `INET` channel will definitely work." — No portable guarantee.

**19.** "Source IP is enough to authenticate the sender." — False; validation/authentication is required.

**20.** "UDP multicast guarantees no packet loss." — False; UDP is best-effort.

## 18. Self-Check Questions

**1.** What is `MembershipKey`? — A token representing a channel's multicast membership.

**2.** What does `group()` return? — The multicast group address.

**3.** What does `networkInterface()` return? — The NIC joined to the group.

**4.** What does `channel()` return? — The `MulticastChannel` that created the key.

**5.** What does `sourceAddress()==null` mean? — Any-source membership.

**6.** What does `sourceAddress()!=null` mean? — Source-specific membership for that IP.

**7.** Which `join` overload does ASM use? — `join(group,interface)`.

**8.** Which `join` overload does SSM use? — `join(group,interface,source)`.

**9.** What kind of address must an SSM source be? — Unicast in the same IP family as the group.

**10.** Can SSM be unsupported by the OS? — Yes; `UnsupportedOperationException`.

**11.** Can ASM and SSM for the same group/interface on one channel be mixed? — No.

**12.** Which key is `block(source)` for? — ASM, if supported by the OS.

**13.** What does `block` on an SSM key cause? — `IllegalStateException`.

**14.** What does `unblock` on an unblocked source cause? — `IllegalStateException`.

**15.** What does a repeated ASM `join` on the same channel/group/interface return? — The same currently valid key.

**16.** Does `drop()` close the channel? — No.

**17.** Does calling `drop()` twice revive the key? — No.

**18.** Which key is used when rejoining after `drop`? — A new key.

**19.** What does closing the channel do to keys? — Invalidates them.

**20.** Does `isValid()` indicate the network will definitely deliver packets? — No; only membership lifecycle.

**21.** Why is choosing the right NIC important? — Joins apply per specific interface; network segments/routes differ.

**22.** Which option selects the outgoing interface? — `IP_MULTICAST_IF`.

**23.** What must the receiver bind? — The target UDP port, typically on wildcard address.

**24.** What does `send` require? — Payload along with the multicast group IP and UDP port.

**25.** Where is the packet's real source obtained? — From the `SocketAddress` returned by `DatagramChannel.receive()`.

**26.** Which group type uses `INET`? — IPv4.

**27.** Why must multicast be tested in a real environment? — Depends on IGMP/MLD, NIC, OS, routers, firewalls, and VPNs.

**28.** Does a source filter replace message authentication? — No.

## 19. Applicable Official Documentation

- [Java SE 17 — MembershipKey](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/MembershipKey.html): `group`/`networkInterface`/`channel`/`sourceAddress`, `isValid`, `drop`, `block`, `unblock`.
- [Java SE 17 — MulticastChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/MulticastChannel.html): ASM/SSM `join` and platform requirements.
- [Java SE 17 — DatagramChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/DatagramChannel.html): `send`, `receive`, `bind`, `DatagramChannel.open(family)`.
- [Java SE 17 — NetworkInterface](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/NetworkInterface.html): selecting/checking NICs.
- [Java SE 17 — StandardSocketOptions](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/StandardSocketOptions.html): `SO_REUSEADDR`, `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP`.
- [Java SE 17 — InetAddress](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html): multicast and address family.
- [RFC 2365 — Administratively Scoped IP Multicast](https://www.rfc-editor.org/rfc/rfc2365): administratively scoped multicast group ranges.
- [RFC 4607 — Source-Specific Multicast](https://www.rfc-editor.org/rfc/rfc4607): SSM and sender sources.

**Remember:** `MembershipKey` manages the exact membership of **group + `NetworkInterface` + optional source IP**. ASM returns `sourceAddress()==null`; SSM receives only the specified source IP when supported by the OS. `block`/`unblock` applies only to ASM and also depends on source filtering support. `drop` or closing the channel permanently invalidates the key; to participate again, call `join` to get a new key. The **receiving** interface is selected at `join`, the **sending** interface is selected via `IP_MULTICAST_IF`, and the UDP port belongs to bind/send, **not** `MembershipKey`.