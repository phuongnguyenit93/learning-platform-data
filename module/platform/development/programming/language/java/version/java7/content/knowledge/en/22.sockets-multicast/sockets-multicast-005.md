# Joining a Group with MulticastChannel in Java NIO.2

> **Goal:** Properly understand how to use `MulticastChannel.join(...)` to subscribe to UDP multicast, select a `NetworkInterface`, create a `DatagramChannel` for IPv4/IPv6, configure the socket before binding, track and leave groups via `MembershipKey`, filter sources with source-specific membership or `block`/`unblock` when supported by the platform, and test sending/receiving locally on the same host. This API has existed since Java 7 and **still applies in Java 17+**, not a legacy technique. All nine standalone Java 17 programs below were compiled and executed. OS/network-dependent outcomes are noted explicitly rather than promising identical output in every environment.

## 1. What Is Multicast and Why Do We "Join a Group"?

Ordinary UDP sends a datagram from a source to a single destination address (unicast) or broadcasts within a network scope. **IP multicast** lets a sender transmit datagrams to a **group address**. The OS/network delivers datagrams to hosts/interfaces that have registered to join that group, subject to multicast deployment capabilities.

```text
             UDP sender
                 |
                 | Datagram to 239.255.42.99:5000
                 v
          IP multicast group
            /      |       \
           /       |        \
   Host A:5000  Host B:5000  Host C:5000
   join on NIC1 join on NIC2  not joined
   can receive  can receive   does not automatically receive as member
```

**A multicast group is not a TCP connection.** There is no connect/accept session, no built-in guarantee of delivery, ordering, deduplication, or that every member receives every packet. UDP packets may be lost, blocked by firewalls/routers/containers, dropped by the host OS, or overflow the receive buffer.

### 1.1. Four Distinct Concepts

| Concept | Example | Role |
| --- | --- | --- |
| **Group address** | `239.255.42.99` | Shared IP multicast destination |
| **UDP port** | `5000` | Port the receiver binds and the sender sends to |
| **NetworkInterface** | Ethernet, Wi-Fi, or loopback NIC | Interface the host uses to join the group |
| **MembershipKey** | Result of `channel.join(group, nic)` | Token managing the exact membership on that channel/group/interface |

Changing any one of these factors can change reception behavior. Two processes joining the same **group** but binding different **ports** do not automatically receive the same UDP datagram. Different interfaces may belong to separate network segments/zones. A sender does not necessarily need to join a group to **send**, whereas a receiver generally must join the right group on the right interface to receive multicast.

### 1.2. IPv4 and IPv6 Multicast Addresses

- IPv4 multicast falls within `224.0.0.0/4`. Examples use `239.255.42.x`, part of the administratively scoped space; these are for lab use, **not an exclusive reservation** for one application.
- IPv6 multicast uses addresses starting with `ff00::/8`, with specific scopes/constraints; for example, `ff02::1` is a link-local IPv6 multicast group.
- Use `InetAddress.isMulticastAddress()` to verify **whether an address is multicast**, not to verify that the network provider will permit joining.
- `NetworkInterface` must be compatible with the address family and runtime environment. IPv6 link-local addresses have scope/interface requirements that must be configured properly.

Avoid assuming an IPv4 multicast group can be joined on `DatagramChannel.open(INET6)`; the Javadoc advises selecting a `ProtocolFamily` matching the address type.

## 2. `MulticastChannel` Is an Interface, Not a Class with `open()`

`java.nio.channels.MulticastChannel` is an **interface** extending `NetworkChannel`. The standard NIO.2 implementation provided by Java is `DatagramChannel`.

```java
DatagramChannel channel =
        DatagramChannel.open(StandardProtocolFamily.INET);
MulticastChannel membershipApi = channel;
```

This is a snippet requiring imports `java.nio.channels.DatagramChannel`, `MulticastChannel`, and `java.net.StandardProtocolFamily`, inside a method handling `IOException`. `DatagramChannel` is used when both `send`/`receive` are needed; `MulticastChannel` is the abstraction providing `join` and socket management.

### 2.1. Two `join` Overloads

```java
MembershipKey anySource = channel.join(group, networkInterface);

MembershipKey oneSource =
        channel.join(group, networkInterface, sourceAddress);
```

This is a snippet—**do not call both lines for the same group/interface on the same channel**: they illustrate **two alternative modes**. If an any-source membership already exists, creating a source-specific membership on the same group/interface throws `IllegalStateException`, and vice versa.

- `join(group,ni)`: **Any-Source Multicast (ASM)** — receives datagrams from any source sending to the group (subject to OS/network delivery).
- `join(group,ni,source)`: **Source-Specific Multicast (SSM)** — subscribes only to datagrams with a matching source address. Requires OS support for source filtering; may throw `UnsupportedOperationException`.

`join` returns a `MembershipKey` to manage group membership. **Do not** interpret that token as a new socket or a datagram: the channel remains the same channel, and the key only manages membership state.

### 2.2. Can You Join Multiple Groups or Interfaces?

Yes. Per the Javadoc, one channel can join multiple groups and the same group on multiple interfaces. However, implementations may limit the number of memberships. When an application uses multiple interfaces, store the tokens and clearly document which component owns each `{channel, group, interface, source}`.

## 3. Preparing a Suitable `NetworkInterface`

A hardcoded interface name like `eth0`, `wlan0`, or `en0` is not portable across Windows, Linux, macOS, containers, or CI. You can:
1. Read the interface name from deployment configuration;
2. Call `NetworkInterface.getByName(configuredName)` and check for non-null;
3. Check `isUp()`, `supportsMulticast()`, and an address of the matching IP family;
4. With multiple NICs: select the exact NIC belonging to the desired segment, avoiding "pick the first NIC" in real applications;
5. If no suitable NIC exists or the OS prevents joining: fail clearly rather than silently joining another NIC and receiving traffic from the wrong network.

### 3.1. Program 1 — Distinguishing Multicast Addresses, IPv4, and IPv6

Save `MulticastAddressKindsDemo.java`:

```java
import java.net.InetAddress;
import java.net.Inet4Address;
import java.net.Inet6Address;

public class MulticastAddressKindsDemo {
    public static void main(String[] args) throws Exception {
        InetAddress v4 = InetAddress.getByName("239.255.42.99");
        InetAddress host = InetAddress.getByName("192.0.2.11");
        InetAddress v6 = InetAddress.getByName("ff02::1");
        System.out.println("v4Group=" + v4.isMulticastAddress());
        System.out.println("v4Type=" + (v4 instanceof Inet4Address));
        System.out.println("unicastGroup=" + host.isMulticastAddress());
        System.out.println("v6Group=" + v6.isMulticastAddress());
        System.out.println("v6Type=" + (v6 instanceof Inet6Address));
    }
}
```

Compile and run with JDK 17:

```bash
javac -encoding UTF-8 --release 17 MulticastAddressKindsDemo.java
java MulticastAddressKindsDemo
```

Observed stdout:

```text
v4Group=true
v4Type=true
unicastGroup=false
v6Group=true
v6Type=true
```

`192.0.2.11` is a TEST-NET documentation unicast address, not a group. `isMulticastAddress()` only checks the address class; it does not confirm the group is routed or supported by an interface.

### 3.2. Program 2 — Finding an IPv4-Capable Multicast Interface

Save `MulticastInterfaceSelectionDemo.java`:

```java
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.util.Enumeration;

public class MulticastInterfaceSelectionDemo {
    static boolean hasV4(NetworkInterface ni) {
        Enumeration<InetAddress> addresses = ni.getInetAddresses();
        while (addresses.hasMoreElements()) {
            if (addresses.nextElement() instanceof Inet4Address) return true;
        }
        return false;
    }
    static NetworkInterface choose() throws Exception {
        Enumeration<NetworkInterface> all = NetworkInterface.getNetworkInterfaces();
        if (all == null) return null;
        while (all.hasMoreElements()) {
            NetworkInterface ni = all.nextElement();
            if (ni.isUp() && ni.supportsMulticast() && hasV4(ni)) return ni;
        }
        return null;
    }
    public static void main(String[] args) throws Exception {
        NetworkInterface ni = choose();
        System.out.println("ipv4MulticastInterfaceFound=" + (ni != null));
        if (ni != null) {
            System.out.println("isUp=" + ni.isUp());
            System.out.println("supportsMulticast=" + ni.supportsMulticast());
            System.out.println("hasIPv4=" + hasV4(ni));
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 MulticastInterfaceSelectionDemo.java
java MulticastInterfaceSelectionDemo
```

**Actual stdout on the test machine:**

```text
ipv4MulticastInterfaceFound=true
isUp=true
supportsMulticast=true
hasIPv4=true
```

**Environment-dependent result:** on a runtime with no active multicast NIC, the first line may be `ipv4MulticastInterfaceFound=false` with none of the next three lines. That is not a Java compilation error. `supportsMulticast()` is an interface capability indicator; **it does not guarantee firewalls, routers, cloud fabrics, or containers allow packet reception**.

In production, prefer a verified configured NIC name rather than arbitrarily picking the first interface when VPN, Ethernet, Wi-Fi, and loopback coexist on the host.

## 4. Configuring `DatagramChannel` Before Joining

A typical IPv4 receiver:

```java
NetworkInterface ni = ...;  // Verified, suitable NIC
InetAddress group = InetAddress.getByName("239.255.42.99");
int port = 5000;

try (DatagramChannel receiver =
        DatagramChannel.open(StandardProtocolFamily.INET)) {
    receiver.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    receiver.bind(new InetSocketAddress(port)); // wildcard address
    MembershipKey key = receiver.join(group, ni);

    try {
        // receive via DatagramChannel; close when done.
    } finally {
        key.drop();
    }
}
```

This is a **snippet**, not a standalone runnable class. Imports from `java.net` and `java.nio.channels` are needed, inside a method handling `IOException`. `ni` must be chosen per deployment, not `null`.

### 4.1. Why Explicitly Specify `INET` or `INET6`?

`DatagramChannel.open(StandardProtocolFamily.INET)` creates an IPv4 socket; `INET6` creates IPv6 when supported. The Javadoc advises using a protocol family **of the same type** as the group address because mixing IPv4/IPv6 has platform-dependent behavior. Do not rely on implicit dual-stack and skip verification.

### 4.2. Why Bind to Wildcard?

`new InetSocketAddress(port)` uses the wildcard address. Per the `MulticastChannel` Javadoc, a receiver should bind wildcard; binding to a specific host address makes multicast reception **implementation-dependent**. Do not accidentally bind to a specific unicast IP and assume all group datagrams must arrive.

Port `0` is an ephemeral port often suitable for **tests**, whereas real group receiver applications must configure the **port agreed upon with the sender**. Joining a group by itself **does not select the sender's port**.

### 4.3. `SO_REUSEADDR` Must Be Set Before `bind`

`setOption(StandardSocketOptions.SO_REUSEADDR,true)` before bind allows multiple members/processes to bind the same address/port per OS semantics. The Javadoc notes enabling it before bind so multiple members can share the same address. Each OS still enforces its own permissions, reuse rules, and multicast delivery behavior; do not treat this option as a guarantee that all processes receive the same datagram.

### 4.4. `join` Does Not Replace `bind` or `receive`

`join(group,ni)` registers membership at the network layer. It **does not automatically read packets into a `ByteBuffer`** and does not spawn a listener thread. `DatagramChannel.receive(ByteBuffer)` is what reads datagrams from the socket. There is no "join succeeded = packet already received" mechanism.

## 5. `MembershipKey`: The Important Return Value of `join`

When `join` succeeds:

```java
MembershipKey key = channel.join(group, ni);

boolean active = key.isValid();
InetAddress joinedGroup = key.group();
NetworkInterface joinedInterface = key.networkInterface();
InetAddress chosenSource = key.sourceAddress();
MulticastChannel owner = key.channel();
```

This is a snippet with existing `channel`/`group`/`ni`. `MembershipKey` exposes:
- `isValid()`: whether membership is still valid.
- `group()`: group address.
- `networkInterface()`: assigned NIC.
- `channel()`: channel owning the membership.
- `sourceAddress()`: `null` for any-source; source address for source-specific.
- `drop()`: leaves membership; key becomes invalid.
- `block(source)` / `unblock(source)`: filters/restores a source on an any-source membership when supported by the OS.

The key **is not `AutoCloseable`**; do not use `try (MembershipKey key = ...)`. Place `key.drop()` in `finally`; closing the channel with `try-with-resources` also drops all remaining memberships on that channel.

### 5.1. A Dropped Membership Does Not Necessarily Flush Buffered Datagrams

The `MembershipKey.drop()` Javadoc states that after dropping, datagrams **already in the socket receive buffer** may still be received. Therefore, do not treat `drop()` as a way to wipe pending network data or guarantee no stale packets remain. If a clean protocol state is needed, handle buffering, epoch/session IDs, and late packets.

### 5.2. Repeated Joins on the Same Group/Interface

If a channel already holds a valid **any-source membership** for the **same group and NIC**, calling `join(group,ni)` again returns **the existing membership key** rather than creating duplicate memberships. After `drop()`, the old key is permanently invalid; rejoining can create a **new key**.

### 5.3. Program 3 — Join / Drop / Rejoin / Close

Save `MulticastJoinDropDemo.java`:

```java
import java.net.*;
import java.nio.channels.*;
import java.util.Enumeration;
import java.io.IOException;

public class MulticastJoinDropDemo {
    static NetworkInterface choose() throws Exception {
        Enumeration<NetworkInterface> interfaces = NetworkInterface.getNetworkInterfaces();
        if (interfaces == null) return null;
        while (interfaces.hasMoreElements()) {
            NetworkInterface nic = interfaces.nextElement();
            if (!nic.isUp() || !nic.supportsMulticast()) continue;
            Enumeration<InetAddress> addresses = nic.getInetAddresses();
            while (addresses.hasMoreElements()) {
                if (addresses.nextElement() instanceof Inet4Address) return nic;
            }
        }
        return null;
    }
    public static void main(String[] args) throws Exception {
        NetworkInterface nic = choose();
        if (nic == null) {
            System.out.println("membership=SKIPPED_NO_MULTICAST_INTERFACE");
            return;
        }
        InetAddress group = InetAddress.getByName("239.255.42.99");
        try (DatagramChannel channel = DatagramChannel.open(StandardProtocolFamily.INET)) {
            channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            channel.bind(new InetSocketAddress(0)); // wildcard IPv4, ephemeral port
            try {
                MembershipKey key = channel.join(group, nic);
                System.out.println("membership=JOINED");
                System.out.println("validAfterJoin=" + key.isValid());
                System.out.println("anySource=" + (key.sourceAddress() == null));
                System.out.println("groupMatches=" + key.group().equals(group));
                System.out.println("interfaceMatches=" + key.networkInterface().equals(nic));
                System.out.println("channelMatches=" + (key.channel() == channel));
                MembershipKey repeat = channel.join(group, nic);
                System.out.println("sameKeyForRepeat=" + (repeat == key));
                key.drop();
                System.out.println("validAfterDrop=" + key.isValid());
                key.drop(); // dropping an invalid membership is a no-op
                MembershipKey rejoined = channel.join(group, nic);
                System.out.println("validAfterRejoin=" + rejoined.isValid());
                channel.close();
                System.out.println("validAfterClose=" + rejoined.isValid());
            } catch (IOException | UnsupportedOperationException | SecurityException e) {
                System.out.println("membership=SKIPPED_PLATFORM_OR_NETWORK");
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 MulticastJoinDropDemo.java
java MulticastJoinDropDemo
```

Stdout **verified on JDK 17 with a multicast-capable NIC**:

```text
membership=JOINED
validAfterJoin=true
anySource=true
groupMatches=true
interfaceMatches=true
channelMatches=true
sameKeyForRepeat=true
validAfterDrop=false
validAfterRejoin=true
validAfterClose=false
```

**Step-by-step explanation:**
1. `join` succeeds and the key is valid.
2. `sourceAddress()==null` indicates an **any-source membership**.
3. `group()`, `networkInterface()`, and `channel()` tie the key to the right group/NIC/channel.
4. Repeated join returns the same key while membership is active.
5. `drop` invalidates the key; calling `drop` again does not corrupt state.
6. Rejoining yields a new valid key.
7. `channel.close` automatically invalidates the final membership.

**If the environment has no multicast NIC**, the program prints `membership=SKIPPED_NO_MULTICAST_INTERFACE`. If OS/firewall/container forbids joining, the catch branch prints `membership=SKIPPED_PLATFORM_OR_NETWORK`. **Do not treat SKIPPED as a PASS for join behavior**; an integration environment supporting multicast is required to test the success path.

## 6. What Happens to `MembershipKey` When `DatagramChannel` Closes?

`MulticastChannel.close()` closes the socket and automatically drops active memberships. Per the Java contract, once close returns, all `MembershipKey`s associated with the channel become invalid. This differs from calling just `key.drop()`:
- `key.drop()` leaves **one membership**; the channel can remain open for other sends/receives.
- `channel.close()` stops **the entire channel**; all of its membership keys become invalid.

### 6.1. Program 4 — `close` Automatically Invalidates Keys

Save `MulticastKeyCloseDemo.java`:

```java
import java.net.*;
import java.nio.channels.*;
import java.util.Enumeration;
import java.io.IOException;

public class MulticastKeyCloseDemo {
    static NetworkInterface choose() throws Exception {
        Enumeration<NetworkInterface> all = NetworkInterface.getNetworkInterfaces();
        if (all == null) return null;
        while (all.hasMoreElements()) {
            NetworkInterface ni = all.nextElement();
            if (!ni.isUp() || !ni.supportsMulticast()) continue;
            Enumeration<InetAddress> addrs = ni.getInetAddresses();
            while (addrs.hasMoreElements())
                if (addrs.nextElement() instanceof Inet4Address) return ni;
        }
        return null;
    }
    public static void main(String[] args) throws Exception {
        NetworkInterface nic = choose();
        if (nic == null) {
            System.out.println("closeKey=SKIPPED_NO_INTERFACE");
            return;
        }
        try (DatagramChannel dc = DatagramChannel.open(StandardProtocolFamily.INET)) {
            dc.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            dc.bind(new InetSocketAddress(0));
            try {
                MembershipKey key =
                        dc.join(InetAddress.getByName("239.255.42.101"), nic);
                System.out.println("keyValidBeforeClose=" + key.isValid());
                dc.close();
                System.out.println("keyValidAfterClose=" + key.isValid());
            } catch (IOException | UnsupportedOperationException | SecurityException e) {
                System.out.println("closeKey=SKIPPED_PLATFORM_OR_NETWORK");
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 MulticastKeyCloseDemo.java
java MulticastKeyCloseDemo
```

Verified stdout:

```text
keyValidBeforeClose=true
keyValidAfterClose=false
```

When the channel is closed, the key becomes invalid even without an explicit `key.drop()`. When a channel is shared across multiple groups, closing the channel affects **every membership on it**, so resource ownership must be clear before closing.

## 7. Validating Group and Source Before Joining

The `MulticastChannel` Javadoc distinguishes:
- `IllegalArgumentException` if `group` is not multicast or has the wrong address family for the channel.
- For source-specific join, `source` must be **unicast** and share the same address type as `group`.
- `IllegalStateException` if mixing any-source and source-specific memberships on the same group/interface within one channel.
- `UnsupportedOperationException` when the platform lacks IP multicast/source filtering support.
- `ClosedChannelException` if joining on a closed channel.
- `IOException` when native join fails.
- `SecurityException` may occur under runtime-specific access control mechanisms.

### 7.1. Program 5 — Rejecting Unicast Group and Multicast Source

Save `MulticastInvalidGroupDemo.java`:

```java
import java.net.*;
import java.nio.channels.*;
import java.util.Enumeration;

public class MulticastInvalidGroupDemo {
    public static void main(String[] args) throws Exception {
        Enumeration<NetworkInterface> all = NetworkInterface.getNetworkInterfaces();
        if (all == null || !all.hasMoreElements()) {
            System.out.println("interface=UNAVAILABLE");
            return;
        }
        NetworkInterface nic = all.nextElement();
        try (DatagramChannel channel = DatagramChannel.open(StandardProtocolFamily.INET)) {
            try {
                channel.join(InetAddress.getByName("192.0.2.11"), nic);
                throw new AssertionError("unicast should not be accepted");
            } catch (IllegalArgumentException expected) {
                System.out.println("unicastJoin=IllegalArgumentException");
            }
            try {
                channel.join(InetAddress.getByName("239.255.42.99"), nic,
                        InetAddress.getByName("239.255.42.100"));
                throw new AssertionError("source must be unicast");
            } catch (IllegalArgumentException expected) {
                System.out.println("multicastSource=IllegalArgumentException");
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 MulticastInvalidGroupDemo.java
java MulticastInvalidGroupDemo
```

Verified stdout:

```text
unicastJoin=IllegalArgumentException
multicastSource=IllegalArgumentException
```

The program intentionally uses a TEST-NET unicast address as a group, and then tries using a multicast address as a **source filter**; both are invalid. This is an **API parameter check**, not sending network traffic. If the runtime has no `NetworkInterface` at all to check, the program reports `interface=UNAVAILABLE` rather than guessing a NIC.

## 8. Source-Specific Multicast: Subscribing Only to a Specific Source

With `join(group,ni,source)`, the membership receives datagrams from the specific `source` address sent to `group` (if supported by the OS/underlying network). This is a **source-address filter**, not sender authentication and not a guarantee against network spoofing.

Conditions:
- `group.isMulticastAddress()==true`.
- `source` is **unicast**, not a group/broadcast address;
- `source` and `group` share the same address family (IPv4/IPv4 or IPv6/IPv6);
- channel protocol family matches;
- interface supports multicast;
- platform supports source filtering for this join variant;
- no active any-source membership exists for the same group/interface on the channel.

One channel can hold multiple source-specific memberships for different sources on the same group/interface. The Javadoc describes these memberships as **cumulative**, and each returned key manages its corresponding registered source.

### 8.1. Program 6 — Creating a Source-Specific Membership

Save `MulticastSourceFilterDemo.java`:

```java
import java.net.*;
import java.nio.channels.*;
import java.util.Enumeration;
import java.io.IOException;

public class MulticastSourceFilterDemo {
    static NetworkInterface choose() throws Exception {
        Enumeration<NetworkInterface> all = NetworkInterface.getNetworkInterfaces();
        if (all == null) return null;
        while (all.hasMoreElements()) {
            NetworkInterface ni = all.nextElement();
            if (!ni.isUp() || !ni.supportsMulticast()) continue;
            Enumeration<InetAddress> addrs = ni.getInetAddresses();
            while (addrs.hasMoreElements())
                if (addrs.nextElement() instanceof Inet4Address) return ni;
        }
        return null;
    }
    public static void main(String[] args) throws Exception {
        NetworkInterface nic = choose();
        if (nic == null) {
            System.out.println("sourceFilter=SKIPPED_NO_INTERFACE");
            return;
        }
        InetAddress group = InetAddress.getByName("239.255.42.102");
        InetAddress source = InetAddress.getByName("192.0.2.1"); // TEST-NET unicast
        try (DatagramChannel channel = DatagramChannel.open(StandardProtocolFamily.INET)) {
            channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            channel.bind(new InetSocketAddress(0));
            try {
                MembershipKey key = channel.join(group, nic, source);
                System.out.println("sourceFilter=JOINED");
                System.out.println("sourceMatches=" + source.equals(key.sourceAddress()));
                System.out.println("valid=" + key.isValid());
                key.drop();
                System.out.println("validAfterDrop=" + key.isValid());
            } catch (IOException | UnsupportedOperationException | SecurityException e) {
                System.out.println("sourceFilter=SKIPPED_PLATFORM_OR_NETWORK");
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 MulticastSourceFilterDemo.java
java MulticastSourceFilterDemo
```

Stdout on the test environment:

```text
sourceFilter=JOINED
sourceMatches=true
valid=true
validAfterDrop=false
```

**Test limitation:** `192.0.2.1` is a TEST-NET address used solely as a filter value. This test **does not** create a sender with that address and **does not** prove datagrams from that address are actually delivered. It checks the join API/token state. On machines lacking source filtering, it prints `sourceFilter=SKIPPED_PLATFORM_OR_NETWORK`. Do not put a real source into production without verifying topology and trust.

## 9. `block(source)` / `unblock(source)` on Any-Source Membership

If an application joined any-source via `join(group,ni)` and the OS supports **source filtering**, the key can:
- `key.block(source)`: request not to receive datagrams from that source.
- `key.unblock(source)`: remove the block filter, allowing reception again.
- `key.isValid()` stays `true` during block/unblock; only `drop`/`close` invalidates it.

`block` and `unblock` **are not for source-specific keys**, because the source is already fixed for a source-specific membership. Calling `block` on an invalid key or a source-specific key throws `IllegalStateException`. Calling `unblock` when the source is not currently blocked also throws `IllegalStateException` per contract.

Important: the Javadoc allows datagrams **buffered before blocking** to still be received. Thus `block` is not a zero-leak security boundary, and IP filtering does not replace authentication/integrity verification.

### 9.1. Program 7 — Block Then Unblock

Save `MulticastBlockUnblockDemo.java`:

```java
import java.net.*;
import java.nio.channels.*;
import java.util.Enumeration;
import java.io.IOException;

public class MulticastBlockUnblockDemo {
    static NetworkInterface choose() throws Exception {
        Enumeration<NetworkInterface> all = NetworkInterface.getNetworkInterfaces();
        if (all == null) return null;
        while (all.hasMoreElements()) {
            NetworkInterface ni = all.nextElement();
            if (!ni.isUp() || !ni.supportsMulticast()) continue;
            Enumeration<InetAddress> a = ni.getInetAddresses();
            while (a.hasMoreElements())
                if (a.nextElement() instanceof Inet4Address) return ni;
        }
        return null;
    }
    public static void main(String[] args) throws Exception {
        NetworkInterface nic = choose();
        if (nic == null) {
            System.out.println("block=SKIPPED_NO_INTERFACE");
            return;
        }
        InetAddress group = InetAddress.getByName("239.255.42.104");
        InetAddress source = InetAddress.getByName("192.0.2.1");
        try (DatagramChannel channel = DatagramChannel.open(StandardProtocolFamily.INET)) {
            channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            channel.bind(new InetSocketAddress(0));
            try {
                MembershipKey key = channel.join(group, nic);
                try {
                    MembershipKey blocked = key.block(source);
                    System.out.println("blockSupported=true");
                    System.out.println("blockSameKey=" + (key == blocked));
                    MembershipKey restored = key.unblock(source);
                    System.out.println("unblockSameKey=" + (key == restored));
                } catch (UnsupportedOperationException capabilityMissing) {
                    System.out.println("blockSupported=false");
                } finally {
                    key.drop();
                }
            } catch (IOException | UnsupportedOperationException | SecurityException e) {
                System.out.println("block=SKIPPED_PLATFORM_OR_NETWORK");
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 MulticastBlockUnblockDemo.java
java MulticastBlockUnblockDemo
```

Verified stdout:

```text
blockSupported=true
blockSameKey=true
unblockSameKey=true
```

`block`/`unblock` return the same membership key. If the OS lacks source filtering for ASM keys, the corresponding branch prints `blockSupported=false`. If join fails, it prints `block=SKIPPED_PLATFORM_OR_NETWORK`. Do not treat **method existence** as proof every real interface supports it. These commands do not test data-plane delivery from the blocked IP.

## 10. Mixing Any-Source and Source-Specific on the Same Membership

Any-source and source-specific modes **cannot coexist** on the same channel/group/interface per the contract. To switch modes:
1. Keep the old membership key;
2. Call `key.drop()` to leave the group/filter;
3. Verify `!key.isValid()`;
4. Re-`join` using the appropriate overload;
5. Ensure no other sources still hold an incompatible membership.

### 10.1. Program 8 — `IllegalStateException` from Conflict

Save `MulticastConflictingMembershipDemo.java`:

```java
import java.net.*;
import java.nio.channels.*;
import java.util.Enumeration;
import java.io.IOException;

public class MulticastConflictingMembershipDemo {
    static NetworkInterface choose() throws Exception {
        Enumeration<NetworkInterface> all = NetworkInterface.getNetworkInterfaces();
        if (all == null) return null;
        while (all.hasMoreElements()) {
            NetworkInterface ni = all.nextElement();
            if (!ni.isUp() || !ni.supportsMulticast()) continue;
            Enumeration<InetAddress> a = ni.getInetAddresses();
            while (a.hasMoreElements())
                if (a.nextElement() instanceof Inet4Address) return ni;
        }
        return null;
    }
    public static void main(String[] args) throws Exception {
        NetworkInterface nic = choose();
        if (nic == null) {
            System.out.println("conflict=SKIPPED_NO_INTERFACE");
            return;
        }
        InetAddress group = InetAddress.getByName("239.255.42.105");
        InetAddress source = InetAddress.getByName("192.0.2.1");
        try (DatagramChannel channel = DatagramChannel.open(StandardProtocolFamily.INET)) {
            channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            channel.bind(new InetSocketAddress(0));
            try {
                MembershipKey allSources = channel.join(group, nic);
                try {
                    channel.join(group, nic, source);
                    throw new AssertionError("ASM and SSM should not mix for same group/NI");
                } catch (IllegalStateException expected) {
                    System.out.println("mixedMembership=IllegalStateException");
                } finally {
                    allSources.drop();
                }
            } catch (IOException | UnsupportedOperationException | SecurityException e) {
                System.out.println("conflict=SKIPPED_PLATFORM_OR_NETWORK");
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 MulticastConflictingMembershipDemo.java
java MulticastConflictingMembershipDemo
```

Verified stdout:

```text
mixedMembership=IllegalStateException
```

This outcome is an **intentional membership state error**, not an IP packet failure or missing socket data. If a program needs source filtering on a group already joined any-source, do not call SSM `join` for another source without first dropping the ASM membership.

## 11. Sending/Receiving UDP Multicast Is Distinct from Joining

A receiver must:
1. Open a `DatagramChannel` with the right address family;
2. Set `SO_REUSEADDR` before `bind` if multiple listeners/policy require it;
3. Bind **wildcard** to the expected receive port;
4. Join the group with the right `NetworkInterface` and keep the `MembershipKey`;
5. Use `receive(ByteBuffer)` (blocking or nonblocking) to get datagrams and sender source;
6. Handle payload, enforce size limits, and validate sender/protocol;
7. Drop membership/close the channel when stopping.

A sender must:
1. Open a `DatagramChannel` with the right protocol family;
2. Select the **outgoing** interface via `IP_MULTICAST_IF`;
3. Consider `IP_MULTICAST_TTL` and `IP_MULTICAST_LOOP`;
4. Call `send(buffer, new InetSocketAddress(group, port))`;
5. Check bytes sent/error status;
6. It does not need to join the group just to send.

### 11.1. Three Easily Confused Socket Options

| Option | Type | Role | Note |
| --- | --- | --- | --- |
| `SO_REUSEADDR` | `Boolean` | Allows multiple sockets to bind same address/port per OS policy | Enable **before bind** |
| `IP_MULTICAST_IF` | `NetworkInterface` | Interface **sending multicast** | Does not replace receiver's `join(group,ni)` argument |
| `IP_MULTICAST_TTL` | `Integer` `0..255` | IPv4 TTL / IPv6 hop-limit per provider | `0` usually prevents sending onto network but may allow local receive; **not a security boundary** |
| `IP_MULTICAST_LOOP` | `Boolean` | Enables multicast loopback on supporting systems | Detailed semantics depend on OS |

Do not confuse `IP_MULTICAST_IF` with "joining on every NIC"; it primarily configures the path of **outgoing datagrams**. In receiver code, the proper `NetworkInterface` must be passed to `join`.

### 11.2. Sending a Datagrams Does Not Guarantee Receiver Reception

`DatagramChannel.send` can return the number of bytes handed to the local stack, but **does not confirm one or more receivers received/read it**. UDP has no built-in ACK/ordering/retransmission. Real multicast networks depend on switch multicast snooping, routers/IGMP or IPv6 MLD, firewalls, routing, container capabilities, and NICs. Protocol design needs sequence numbers, replay policy, idempotency, or application-layer ACKs when reliability is required.

### 11.3. Program 9 — Join + Send and Receive on Loopback

This lab attempts to restrict scope **strictly to the local machine** by choosing the IPv4 loopback interface `127.0.0.1` and `IP_MULTICAST_TTL=0`. The program has a short deadline, uses nonblocking receive, and has a SKIPPED branch when the OS disallows multicast loopback.

Save `MulticastLoopbackDemo.java`:

```java
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.*;
import java.util.concurrent.TimeUnit;
import java.io.IOException;

public class MulticastLoopbackDemo {
    public static void main(String[] args) throws Exception {
        NetworkInterface loopback =
                NetworkInterface.getByInetAddress(InetAddress.getByName("127.0.0.1"));
        if (loopback == null || !loopback.isUp() || !loopback.supportsMulticast()) {
            System.out.println("loopbackTest=SKIPPED_INTERFACE_UNSUPPORTED");
            return;
        }
        InetAddress group = InetAddress.getByName("239.255.42.103");
        try (DatagramChannel receiver = DatagramChannel.open(StandardProtocolFamily.INET);
             DatagramChannel sender = DatagramChannel.open(StandardProtocolFamily.INET)) {
            receiver.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            receiver.bind(new InetSocketAddress(0));
            sender.bind(new InetSocketAddress(0));
            sender.setOption(StandardSocketOptions.IP_MULTICAST_IF, loopback);
            sender.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);
            sender.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 0);
            try {
                MembershipKey key = receiver.join(group, loopback);
                receiver.configureBlocking(false);
                int port = ((InetSocketAddress) receiver.getLocalAddress()).getPort();
                ByteBuffer send = ByteBuffer.wrap("ping".getBytes(StandardCharsets.UTF_8));
                int sent = sender.send(send, new InetSocketAddress(group, port));
                boolean received = false;
                long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(1500);
                ByteBuffer dst = ByteBuffer.allocate(64);
                while (System.nanoTime() < deadline) {
                    dst.clear();
                    SocketAddress from = receiver.receive(dst);
                    if (from != null) {
                        dst.flip();
                        received = "ping".equals(StandardCharsets.UTF_8.decode(dst).toString());
                        if (received) break;
                    }
                    Thread.sleep(10);
                }
                System.out.println("join=SUCCESS");
                System.out.println("sentBytes=" + sent);
                System.out.println("delivery=" + (received ? "RECEIVED" : "NOT_OBSERVED"));
                key.drop();
            } catch (IOException | UnsupportedOperationException | SecurityException e) {
                System.out.println("loopbackTest=SKIPPED_PLATFORM_OR_NETWORK");
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 MulticastLoopbackDemo.java
java MulticastLoopbackDemo
```

**Actual stdout in the test environment:**

```text
join=SUCCESS
sentBytes=4
delivery=RECEIVED
```

**Environment dependency:** if the loopback interface does not support multicast, the machine may print `loopbackTest=SKIPPED_INTERFACE_UNSUPPORTED`; if socket operations are blocked, it prints `loopbackTest=SKIPPED_PLATFORM_OR_NETWORK`; if join/send succeed but the packet does not arrive within the test deadline, it prints `delivery=NOT_OBSERVED`. Do not infer that a successful loopback test guarantees multicast works across hosts/subnets on a production network.

**Why `IP_MULTICAST_TTL=0`?** This lab intends local-only sending; `TTL=0` does not emit onto the network in typical IP multicast semantics, though loopback behavior can differ by OS. It **is not a security boundary**. Do not use this lab to prove network security or measure packet-delivery SLAs. On real networks, choose TTL/hop limit based on topology and network policy.

### 11.4. Blocking and Nonblocking Receive

`DatagramChannel` can block by default on `receive` in blocking mode. In the demo, `receiver.configureBlocking(false)` lets `receive` return `null` when no datagram is available, and the loop uses `System.nanoTime` for a deadline. Real applications should use a `Selector`/event loop or deadline-aware I/O model instead of continuous `Thread.sleep(10)` polling. Do not write unbounded blocking `receive` calls when clean shutdown is required.

## 12. `MulticastChannel` and `MembershipKey` in Production Code

A real receiver can follow these steps:

```text
Config group + port + interface name
     |
     v
Validate group address/family + interface isUp/supportsMulticast
     |
     v
DatagramChannel.open(INET/INET6)
     |
     v
SO_REUSEADDR=true (before bind) -> bind(wildcard, port)
     |
     v
join(group, NetworkInterface) -> MembershipKey
     |
     v
receive loop / Selector + protocol validation
     |
     v
stop signal -> key.drop() -> channel.close()
```

### 12.1. Lifecycle Ownership Should Be Explicit

- The component that **creates** the channel is the default owner for the channel and its cleanup.
- `MembershipKey` should be held in a sufficiently long-lived field/context, not created and discarded if active `drop` is needed.
- Dropping a membership does not close the `DatagramChannel`; the channel may still join other groups.
- Closing the `DatagramChannel` invalidates **all** keys attached to it.
- When reconfiguring group/interface, drop the old key before rejoining in another mode; never reuse an invalid key.
- Do not close a channel shared with another module when you only want to leave one group.
- Exceptions from `join` should be classified and never treated as success.
- On partial initialization failure: `try-with-resources` ensures the socket is closed, avoiding port/file-descriptor leaks.

### 12.2. Do Not Re-"join" After Every Packet

Group membership typically lives as long as the listener/service. There is no need to call `join` for every datagram, and repeated ASM joins yield the same key. The application should maintain membership until configuration changes or the receiver stops.

### 12.3. Multiple Groups on One Channel

You can join groups A and B on the same `DatagramChannel`, yet datagrams still arrive at **the same receive socket/port**; an application needing to know which logical group a packet belongs to must rely on metadata/transport design and protocol framing, rather than assuming `receive` returns the destination group as a field across implementations. The `receive` call returns the **sender address** (`SocketAddress`), not the matching `MembershipKey`.

### 12.4. Multi-Homed Hosts and IPv6

A server with Ethernet, Wi-Fi, VPN, Docker bridge, and loopback may have multiple interfaces reporting multicast-capable. Choose the interface matching the business network, not by enumeration order. For scope-aware IPv6 multicast, verify interface zone and address scope; do not hardcode `ff02::1` and assume all NICs share the same link.

## 13. What `MulticastChannel` Does NOT Promise

1. **Does not promise reliable delivery:** UDP multicast has packet loss, duplicates, reordering, congestion.
2. **Does not promise routing:** IGMP/MLD/multicast routing depend on infrastructure; the public Internet usually does not forward arbitrary multicast.
3. **Does not promise security:** IP multicast is unencrypted, unauthenticated, and IP-based membership filtering is not proof of identity.
4. **Does not promise same group means same port:** Bind port must match where the sender sends.
5. **Does not promise same-port reuse on every OS:** `SO_REUSEADDR` has platform differences.
6. **Does not promise binding a unicast IP receives the group:** bind wildcard.
7. **Does not promise cross-family join:** use `INET` for IPv4, `INET6` for IPv6.
8. **Does not promise identical `IP_MULTICAST_LOOP`/TTL across OSes:** test on target environment.
9. **Does not promise `drop` clears the receive buffer:** old datagrams may remain.
10. **Does not promise `block`/`unblock` is always supported:** source filtering is optional.
11. **Does not promise successful `join` means sender traffic exists:** you need an active sender, route, and event loop.
12. **Does not promise large datagrams are safe:** MTU/fragmentation, truncated buffers, payload quotas.
13. **Does not promise `NetworkInterface.supportsMulticast` proves firewalls permit traffic:** it is only a capability signal.
14. **Does not promise senders cannot spoof IPs:** protect integrity/replay at the application layer.
15. **Does not promise `close` immediately leaves the group on every router:** OS/IGMP/MLD have their own propagation timings.

### 13.1. Do Not Trust Source Address for Authentication

`MembershipKey.sourceAddress` and `block`/`unblock` filter by source IP, but they do not prove the sender is a legitimate partner. A sensitive multicast network needs segmentation, proper ACLs, message-format validation, authentication/signatures/MACs where applicable, replay detection, rate limits, and keeping secrets out of payload logs.

### 13.2. Do Not Treat TTL as Access Control

`IP_MULTICAST_TTL` limits propagation scope by hops, not cryptographically protecting content. Another machine on the same segment can still listen to multicast if the environment allows it. Security must be designed at the network/application layer.

### 13.3. Do Not Arbitrarily Send Packets onto Production Just to "Test Join"

Test on loopback or a dedicated test VLAN first. Use agreed group/ports, avoiding multicast ranges reserved for control-plane or routing protocols. The fixture here uses `239.255.42.x` for lab use and `TTL=0`, avoiding dependence on routers or other hosts.

## 14. Common Error Handling

| Exception / Symptom | Common Reason | How to Handle |
| --- | --- | --- |
| `IllegalArgumentException` | Group not multicast; source not unicast; wrong address family | Validate parameters before `join` |
| `IllegalStateException` | Mixing ASM/SSM on same group/interface; blocking invalid key | Drop proper membership or switch mode |
| `UnsupportedOperationException` | OS/provider lacks multicast/source filtering | Detect capability, fall back or fail |
| `ClosedChannelException` | Joining on a closed `DatagramChannel` | Create new channel per ownership |
| `IOException` | Native join/bind or network failure | Check NIC, permissions, firewall, OS logs |
| `SecurityException` | Runtime/environment security policy blocks network | Do not bypass |
| `BindException` | Port already in use or reuse disallowed | Choose appropriate port/reuse policy |
| `NullPointerException` | Passing null group/interface when API forbids | Validate config |
| `NetworkInterface` is `null` | Interface name does not exist | Report config error; do not pick randomly |
| `supportsMulticast()==false` | NIC lacks multicast capability | Use suitable NIC or report unsupported |
| `receive` returns `null` in nonblocking mode | No packet in socket yet | Use `Selector`/deadline; do not treat `null` as error |
| `receive` blocks forever | No packet and blocking mode | Nonblocking/event loop/shutdown control |
| `key.isValid()==false` | Dropped or channel closed | Do not reuse key; rejoin if needed |
| Packets do not arrive | Wrong group/port/NIC, TTL/loop, firewall/router, or loss | Layer-by-layer diagnostics |
| Packets arrive truncated | `ByteBuffer` too small or fragmentation loss | Bound sizes, protocol framing, check packet lengths |

### 14.1. Diagnose in Order

When a receiver has "joined yet receives nothing":
1. Log group address, protocol family, port, **interface name**, socket bind address.
2. Check `InetAddress.isMulticastAddress()` and NIC `isUp()/supportsMulticast()`.
3. Is the receiver bound wildcard, with `SO_REUSEADDR` set before bind?
4. Is the sender transmitting to the exact group **and exact UDP port**?
5. Does the sender's `IP_MULTICAST_IF` point to the right interface/network?
6. Are `IP_MULTICAST_TTL`, scope, and loopback reasonable?
7. Do OS/container/firewall/router/IGMP/MLD permit the packet?
8. Is the receiver blocking, nonblocking, or dropping packets due to a small buffer?
9. Is `MembershipKey.isValid()` still `true`?
10. If SSM, does `sourceAddress` match the actual datagram sender's IP?
11. Is the app blocking the source via `MembershipKey.block` or filtering at the application layer?
12. If everything checks out, test on a controlled test VLAN or loopback and document environment-specific limitations.

## 15. Code Review Checklist

1. Is `DatagramChannel` implementing `MulticastChannel` used per the API?
2. Is `StandardProtocolFamily.INET` or `INET6` chosen appropriately?
3. Is `group.isMulticastAddress()` validated?
4. Are group/port/NIC configured from deployment rather than hardcoded for production?
5. Is the NIC `isUp()`, `supportsMulticast()`, and matching the address family?
6. Did you avoid picking the first NIC on a multi-homed server if it may be the wrong network?
7. Is `SO_REUSEADDR` enabled before bind when multiple receivers share a port?
8. Does the receiver bind wildcard rather than a specific unicast IP?
9. Does the receiver port match where the sender sends?
10. Is `channel.join(group, ni)` called on the right interface?
11. Is the `MembershipKey` stored and `isValid()` checked?
12. When the group is no longer needed, is `drop()` or owner-driven `close()` called?
13. Is it understood that `drop` does not necessarily clear the socket receive buffer?
14. Is it understood that `close` invalidates all keys of the channel?
15. Did you avoid rejoining after every packet?
16. Did you avoid mixing ASM and SSM for the same group/interface?
17. Is the source-specific address unicast and the same address family?
18. Is `UnsupportedOperationException` handled if source filtering is unavailable?
19. Is it understood that `block`/`unblock` is not a security barrier?
20. Does the sender set `IP_MULTICAST_IF` to the right interface?
21. Are TTL/hop-limit scoped properly and not used as an ACL?
22. Is `IP_MULTICAST_LOOP` tested per OS?
23. Is `DatagramChannel.receive` used properly for blocking/nonblocking mode?
24. Is there a deadline/`Selector` so it never hangs forever?
25. Are payloads bounded and datagram loss/duplication/reordering handled?
26. Are protocol-level authentication and replay protection present if data is sensitive?
27. Are `IllegalArgument`/`IllegalState`/`IO`/`Unsupported`/`Closed` errors classified?
28. Are `DatagramChannel` and `MembershipKey` cleaned up on all error branches?
29. Has it been tested on target OS/container/NIC matching the topology?
30. Are only current Java APIs used, avoiding ambiguous legacy multicast calls?

## 16. Self-Check Questions with Answers

**1.** Is `MulticastChannel` a class instantiated via `open`?  
**Answer:** No, it is an interface; `DatagramChannel` is the standard implementation.

**2.** Must a sender join a group before sending multicast?  
**Answer:** Not required; a sender can `send` to the group/port.

**3.** Does a receiver joining a group automatically read into a `ByteBuffer`?  
**Answer:** No; `receive`/an I/O event loop is still needed.

**4.** What does `join(group,ni)` return?  
**Answer:** An any-source `MembershipKey`.

**5.** What does `MembershipKey.sourceAddress()==null` mean?  
**Answer:** An any-source membership, not restricted to a fixed source.

**6.** What does `key.drop()` do?  
**Answer:** Leaves the membership; the key becomes invalid, while the channel may stay open.

**7.** How does `channel.close()` affect keys?  
**Answer:** All membership keys of the channel become invalid.

**8.** Does joining the same group/interface a second time while the key is active create a different key?  
**Answer:** For an existing any-source membership, it returns the key representing that membership.

**9.** When should `SO_REUSEADDR` be set?  
**Answer:** Before `bind` if multiple listeners need the same port.

**10.** What should a receiver bind to?  
**Answer:** Wildcard address with the receive port.

**11.** Which side does `IP_MULTICAST_IF` affect?  
**Answer:** Selects the outgoing multicast interface; it does not replace `join(group,ni)`.

**12.** Does `IP_MULTICAST_TTL=0` make messages private?  
**Answer:** No; it is a scope/hop mechanism, not security.

**13.** What kind of source does `join(group,ni,source)` require?  
**Answer:** A unicast address of the same family as the group, with OS filtering support.

**14.** Can both ASM and SSM be joined on the same group/ni/channel?  
**Answer:** No; it can throw `IllegalStateException`.

**15.** Is `key.block(source)` always available?  
**Answer:** No; it depends on OS source filtering support.

**16.** Can old packets still be received after `drop`?  
**Answer:** Yes, if datagrams were already in the receive buffer.

**17.** Does `supportsMulticast()==true` prove routing/firewalls are configured properly?  
**Answer:** No.

**18.** What is needed to run IPv6 multicast?  
**Answer:** An `INET6` channel, properly scoped IPv6 multicast group, suitable NIC, and OS/network support.

**19.** Does UDP multicast guarantee each packet is delivered exactly once?  
**Answer:** No; packets can be lost, duplicated, or reordered.

**20.** What address does `receive(ByteBuffer)` return?  
**Answer:** The sender's source address; it does not automatically return the `MembershipKey`/group the packet belonged to.

## 17. Hands-On Exercises

### A. Verify Multicast Addresses

Run `MulticastAddressKindsDemo`, replace the IPv4 group with another unicast address, and predict `isMulticastAddress()`.

### B. List Qualifying NICs

Run `MulticastInterfaceSelectionDemo` on host and container; compare `supportsMulticast` and IPv4/IPv6 address types. Do not hardcode the first NIC for production.

### C. Join/Drop/Rejoin Cycle

Run `MulticastJoinDropDemo`, record key validity, `sameKeyForRepeat`, and the effect of close. When SKIPPED, record which environment condition was not met.

### D. Channel Close Invalidates Key

Run `MulticastKeyCloseDemo`. Explain why `key.drop()` is unnecessary when the channel closes and why close can affect multiple groups.

### E. Invalid Arguments

Run `MulticastInvalidGroupDemo` and explain the two `IllegalArgumentException` cases.

### F. SSM and Source Filtering

Run `MulticastSourceFilterDemo` with a TEST-NET source; distinguish API acceptance from data-plane delivery. Design a sender test with a real source IP only within a test VLAN.

### G. `block`/`unblock`

Run `MulticastBlockUnblockDemo`, compare the supported and unsupported branches, and explain why `block` does not guarantee removing already-buffered datagrams.

### H. Mixing ASM/SSM

Run `MulticastConflictingMembershipDemo`, then reverse the order: SSM first, then try ASM. Predict `IllegalStateException` and resolve it by dropping the right key.

### I. Loopback Test

Run `MulticastLoopbackDemo` and observe `RECEIVED`/`NOT_OBSERVED`/`SKIPPED`; do not force every OS to have the same output. Explain the role of `TTL=0` and the loopback NIC.

### J. Two Receivers on the Same Port

In an isolated test environment, create two `DatagramChannel`s, enable `SO_REUSEADDR` before binding the same port, and join the same group. Observe how packets are distributed on that OS; do not conclude every system behaves identically.

### K. Nonblocking Receive + Selector

Replace the demo's sleep polling with a `Selector`, keeping a deadline and cleanup so the JVM does not hang when no packets arrive.

### L. Multicast Protocol Layer

Design a message format with version, `senderId`, `sequenceNumber`, bounded payload, and authentication tag; handle datagram duplication/loss/reordering without trusting source IP as identity.

## 18. Official Documentation

- [Java SE 17 — MulticastChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/MulticastChannel.html): `join`, platform dependencies, protocol family, wildcard bind, and `SO_REUSEADDR`.
- [Java SE 17 — DatagramChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/DatagramChannel.html): `open`, `bind`, `send`, `receive`, multicast socket options.
- [Java SE 17 — MembershipKey](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/MembershipKey.html): `group`, `sourceAddress`, `interface`, `channel`, `isValid`, `drop`, `block`, `unblock`.
- [Java SE 17 — NetworkInterface](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/NetworkInterface.html): `getByName`, `getNetworkInterfaces`, `isUp`, `supportsMulticast`, addresses.
- [Java SE 17 — StandardSocketOptions](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/StandardSocketOptions.html): `SO_REUSEADDR`, `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP`.
- [Java SE 17 — StandardProtocolFamily](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/StandardProtocolFamily.html): `INET` and `INET6`.
- [Java SE 17 — InetAddress](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html): `isMulticastAddress`.
- [Java SE 17 — ByteBuffer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): buffer position/limit in `send`/`receive`.

**Remember:** `MulticastChannel` is the **group-joining** API, `DatagramChannel` is the UDP channel executing send/receive, `NetworkInterface` specifies where to join, `MembershipKey` manages membership, and `drop` leaves the group. Use the right address family, set `SO_REUSEADDR` before wildcard bind, configure `IP_MULTICAST_IF` when sending, distinguish ASM from SSM, handle missing source filtering, and always close resources by ownership. Multicast is **best effort**, depends on the network environment, and provides no automatic authentication or delivery guarantee.