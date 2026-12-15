# MembershipKey and the lifecycle of joining a UDP multicast group in Java

> **Scope:** Content belongs to the **UDP Controls** group of the Java 15 module. This lesson focuses on **`java.nio.channels.MembershipKey`**: obtaining a key from `DatagramChannel.join(...)`, checking `isValid()`, leaving a group with `drop()`, rejoining, closing the channel, and managing reception from all sources or specific sources using `block()/unblock()`. These are Java NIO APIs **stable since Java 7** and still supported on JDK 17, 21, 25 and beyond. Practical examples use **Java 17+**, without deprecated multicast overloads or obsolete network constructs.

## 1. Why does a UDP application need to "join a group"?

UDP is commonly used in **unicast** mode: one datagram is sent to **one destination IP address and one port**. IP **multicast**, on the other hand, lets one source send a datagram to a **group address**, while machines/applications that have joined the group on an appropriate interface can receive datagrams distributed to that group.

Example:

```text
                      Sender
                    192.0.2.10
                         |
                         |  UDP datagram
                         |  destination = 239.192.0.77:51000
                         v
                IP multicast network
                   /           \
                  /             \
             Receiver A       Receiver B
             joined           joined
             group G          group G
             on NIC A         on NIC B

         Receiver C not joined: has no membership
         requested by the program for group G.
```

This is a **conceptual diagram**, not a guarantee that every network delivers multicast. Operating systems, routers, IGMP (IPv4)/MLD (IPv6), firewalls, VLANs, and network interface configurations determine whether datagrams are actually delivered.

In Java NIO, the central statement is:

```java
MembershipKey key = channel.join(group, networkInterface);
```

- `channel` is a multicast-capable `DatagramChannel`.
- `group` is a **multicast IP address**, not a port, e.g., `239.192.0.77`.
- `networkInterface` is the **local** network interface joining the group.
- `key` is the object **representing the channel's membership** in that group on that interface.

You do **not** call `join` per datagram. One membership typically persists across many receives until the application calls `drop()` or closes the channel.

### "Group" differs from "port"

A multicast group is identified by a **multicast IP address**, whereas the UDP port specifies the **receiving application/endpoint**:

```text
group = 239.192.0.77        // multicast group address
port  = 51000               // UDP port the receiver binds
NIC   = Ethernet/Wi-Fi/...  // local interface joining the group
```

`MembershipKey` stores **group + interface + channel + optional source**; it **has no port property**. The port is attached to the **socket/channel via bind**, rather than granted by `MembershipKey`.

## 2. Java types/APIs to remember

| API | Primary role | Note |
| --- | --- | --- |
| `DatagramChannel` | NIO UDP channel to send, receive, and join multicast | Implements `MulticastChannel` |
| `MulticastChannel.join(group, interf)` | Joins group to receive from **any source** | Returns `MembershipKey` |
| `MulticastChannel.join(group, interf, source)` | Joins group only from **one source** | Returns a source-specific `MembershipKey` |
| `MembershipKey` | Token representing a membership | Hold the key to manage its lifecycle |
| `MembershipKey.isValid()` | Checks whether membership is still active | Does not guarantee the network is delivering packets |
| `MembershipKey.drop()` | Leaves the membership represented by the key | Key becomes permanently invalid |
| `MembershipKey.block(source)` | Blocks a source on an **any-source membership** | Depends on OS support for source filtering |
| `MembershipKey.unblock(source)` | Unblocks a previously blocked source | Does not work for a source never blocked |
| `MembershipKey.sourceAddress()` | Returns source if source-specific membership, otherwise `null` | Distinguishes the two membership kinds |
| `NetworkInterface` | Represents a local network interface | Choose an interface matching protocol family |
| `StandardSocketOptions.SO_REUSEADDR` | Address reuse option set before bind | Important when multiple receivers share a port |
| `StandardSocketOptions.IP_MULTICAST_IF` | Selects interface for **sending multicast outbound** | Does not replace the interface argument to `join` |
| `StandardProtocolFamily.INET` | Creates an IPv4 DatagramChannel | Choose family matching IPv4 multicast group |

**Do not confuse** `MembershipKey` with `Selector`'s `SelectionKey` or crypto's `KeyPair`: they are completely different kinds of "keys" for unrelated purposes.

## 3. Creating a channel and calling join in the right order

A standard template for IPv4 multicast:

```java
import java.net.*;
import java.nio.channels.*;

InetAddress group = InetAddress.getByName("239.192.0.77");
NetworkInterface ni = NetworkInterface.getByName("eth0");

try (DatagramChannel dc =
        DatagramChannel.open(StandardProtocolFamily.INET)) {
    dc.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    dc.bind(new InetSocketAddress(51000)); // wildcard:port
    MembershipKey key = dc.join(group, ni);

    // Here you can receive datagrams from the group.
    // Then leave the group intentionally.
    key.drop();
}
```

**This is a snippet**, not a standalone program. The name `"eth0"` is illustrative only: Windows, Linux, macOS, or containers have different interface names; if `getByName(...)` returns `null`, handle it rather than passing `null` into `join`. A runnable example that selects an interface is in Section 7.

Order to pay attention to:

1. **Choose protocol family:** `INET` for IPv4 groups, `INET6` for IPv6 groups. Do not rely on an IPv6 socket happening to support IPv4 groups on a particular OS.
2. **Create DatagramChannel:** `DatagramChannel.open(StandardProtocolFamily.INET)`.
3. **Configure `SO_REUSEADDR` before bind** if receiving multicast on a shared port. This is recommended by the `MulticastChannel` Javadoc.
4. **Bind socket to wildcard address and UDP port** per application policy, e.g., `new InetSocketAddress(51000)`.
5. **Join the group address** on a multicast-capable `NetworkInterface`.
6. **Keep the `MembershipKey`** to manage membership: inspect, block/unblock if needed, drop when stopping.
7. **Close the channel with try-with-resources** when the whole endpoint stops; closing automatically invalidates all remaining memberships.

### Why bind wildcard?

Per Java SE, a multicast receiver should **bind to wildcard** (e.g., IPv4 `0.0.0.0:port`), not necessarily to the group IP itself or a specific local IP. Binding the channel to a specific address makes multicast reception across platforms **implementation-specific**.

The port in `bind` must match the **destination UDP port** of datagrams you want to receive. Binding port `0` is fine for testing API/membership lifecycle since the OS picks a port, but to **receive from senders targeting a known fixed port**, the receiver normally must bind the protocol's exact port.

### `SO_REUSEADDR` is not a blanket permit to bind every port

If multiple programs join the same group and port, enabling `SO_REUSEADDR` **before bind** is recommended. However, exact behavior still depends on the OS and port policies; do not claim every socket will always share a port successfully. Do not use this option as a substitute for firewall configuration or infrastructure multicast distribution.

## 4. What information does MembershipKey store?

Current methods on `MembershipKey`:

```java
boolean isValid()
void drop()
MulticastChannel channel()
InetAddress group()
NetworkInterface networkInterface()
InetAddress sourceAddress()
MembershipKey block(InetAddress source) throws java.io.IOException
MembershipKey unblock(InetAddress source)
```

For a key returned by `dc.join(group, ni)`:

```java
boolean valid = key.isValid();
boolean sameGroup = key.group().equals(group);
boolean sameInterface = key.networkInterface().equals(ni);
boolean sameChannel = key.channel() == dc;
boolean anySource = key.sourceAddress() == null;
```

This is a **snippet** assuming valid `key`, `group`, `ni`, and `dc` from a join call. Typical results right after joining:

- `valid == true`.
- `sameGroup == true`.
- `sameInterface == true`.
- `sameChannel == true`.
- `anySource == true` because the two-argument overload creates a **non-source-specific** membership.

With the three-argument overload `dc.join(group, ni, source)`, `sourceAddress()` returns the chosen source `InetAddress`, no longer `null`.

### Metadata remains readable after the key becomes invalid

After `drop()` or after the channel is closed, the Javadoc still allows reading:

- `key.channel()`: still returns the corresponding channel.
- `key.group()`: still returns the group.
- `key.networkInterface()`: still returns the interface.
- `key.sourceAddress()`: still returns the source or `null`.

Those metadata values only describe the **previous membership**, not proof that the membership is still active. To check current validity, use `key.isValid()`.

**A `MembershipKey` is not a socket:** it has no separate `close()`; `drop()` leaves the membership, whereas `DatagramChannel.close()` releases the UDP endpoint.

## 5. Exact lifecycle: join → valid → drop/close → invalid

State diagram:

```text
DatagramChannel.open(...)
             |
             v
    Channel OPEN / not joined
             |
             | dc.join(group, ni)
             v
       MembershipKey A
       A.isValid() = true
             |
      +------+----------------------+
      |                             |
      | A.drop()                    | dc.close()
      v                             v
 A.isValid() = false          A.isValid() = false
      |                             |
      | channel may remain OPEN     | channel CLOSED
      v                             v
 dc.join(group, ni)            cannot rejoin
      |                        on same channel
      v
   MembershipKey B
   B.isValid() = true
   A.isValid() = false forever
```

Rules:

1. **Right after join succeeds**, the key is `valid`.
2. **`drop()`** leaves the membership represented by the key. Upon return, that key is **invalid**.
3. **`drop()` on an already invalid key** has no further effect (per Javadoc); it is designed to be safe in cleanup paths.
4. **Key invalidation is permanent**: there is no `revalidate()` or `join()` on the old key object. After `drop()`, to rejoin the group, call `dc.join(...)` and **keep the new key**.
5. **Closing the channel** invalidates **all membership keys** associated with that channel.
6. **`drop()` does not close the channel**: the channel can stay open, send/receive unicast, or join other groups.
7. **Closing the channel does not preserve memberships**: to resume after closing, create a new `DatagramChannel`, bind, and rejoin.

### State table

| Moment | `channel.isOpen()` | `key.isValid()` | Can key be used as membership? |
| --- | --- | --- | --- |
| Before join | `true` | No key yet | Not yet |
| Right after join succeeds | `true` | `true` | Yes |
| After `key.drop()` | `true` | `false` | No |
| Rejoined, holding `newKey` | `true` | Old `false`; new `true` | Use only new key |
| Channel closed (`close()`) | `false` | All keys `false` | No |
| Attempt `join` on closed channel | `false` | No new key | `ClosedChannelException` |

**Do not over-infer:** `key.isValid() == true` only means the key hasn't been dropped and the channel hasn't been closed. It **does not guarantee** packets will actually be received: multicast can be blocked by the network, firewall, or routers.

## 6. Does `drop()` immediately stop all already-sent datagrams?

Not necessarily. Java SE explicitly notes: **after drop**, the program **may still receive datagrams for the group** if they **were already sitting in the socket's receive buffer**. Likewise, after calling `block(source)`, datagrams from that source already in the buffer may still be returned by `receive()`.

Important consequences:

- `drop()` alters **group membership** for subsequent traffic, not a command to **flush the entire receive queue**.
- `key.isValid()==false` does not mean the buffer is empty.
- In sensitive applications, always validate the datagram's payload/source/session/business state **after receiving**.
- If you must switch data delivery profiles immediately, consider **closing the old channel and creating a new one** while controlling application queues, still ensuring clear transition and synchronization rules.
- Do not write tests requiring `receive()` to time out immediately after `drop()` under all network conditions. Already-queued packets can make such tests fail even when the API works properly.

### Is `isValid()` a synchronization primitive?

No. When multiple threads hold a key, one thread may check `isValid()==true` while another calls `drop()` or `close()` right afterward. For concurrent tools, manage lifecycle in a single owner or use appropriate synchronization to avoid *time-of-check/time-of-use* races.

`MembershipKey` does not replace a service's lifecycle coordinator or authorization checks on incoming packets.

## 7. Complete program: join, drop, rejoin, close

The example below **actually calls `DatagramChannel.join`**, reads metadata, tests drop and rejoin, and closes the channel. It needs no sender or network multicast delivery; thus the test focuses on **`MembershipKey` lifecycle** without depending on packet arrival timing.

The program requires an IPv4 interface that is **UP** and **reports multicast support**; some VMs, containers, or corporate networks may disallow membership even on an eligible-looking interface. That is an environmental constraint to handle explicitly rather than assuming every machine supports it.

### 7.1. File `MembershipLifecycleDemo.java`

```java
import java.io.IOException;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.StandardProtocolFamily;
import java.net.StandardSocketOptions;
import java.nio.channels.DatagramChannel;
import java.nio.channels.MembershipKey;
import java.util.Collections;

public class MembershipLifecycleDemo {
    static NetworkInterface findIPv4MulticastInterface()
            throws IOException {
        var interfaces = NetworkInterface.getNetworkInterfaces();
        if (interfaces == null) {
            return null;
        }
        for (NetworkInterface ni : Collections.list(interfaces)) {
            if (!ni.isUp() || !ni.supportsMulticast()) {
                continue;
            }
            boolean hasIPv4 = Collections.list(ni.getInetAddresses())
                    .stream()
                    .anyMatch(addr -> addr instanceof Inet4Address);
            if (hasIPv4) {
                return ni;
            }
        }
        return null;
    }

    public static void main(String[] args) throws Exception {
        NetworkInterface ni = findIPv4MulticastInterface();
        if (ni == null) {
            System.out.println("multicast.interfaceAvailable=false");
            return;
        }

        InetAddress group = InetAddress.getByName("239.192.0.77");
        MembershipKey keyOnClose;

        try (DatagramChannel dc =
                DatagramChannel.open(StandardProtocolFamily.INET)) {
            // Enable reuse before bind; port 0 fits lifecycle testing.
            dc.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            dc.bind(new InetSocketAddress(0));

            MembershipKey first = dc.join(group, ni);
            System.out.println("joined.valid=" + first.isValid());
            System.out.println("joined.group="
                    + first.group().equals(group));
            System.out.println("joined.interface="
                    + first.networkInterface().equals(ni));
            System.out.println("joined.channel="
                    + (first.channel() == dc));
            System.out.println("joined.anySource="
                    + (first.sourceAddress() == null));

            // Same group + interface: existing membership is reused.
            MembershipKey same = dc.join(group, ni);
            System.out.println("duplicate.valid=" + same.isValid());

            // Leave only the group; DatagramChannel stays open.
            first.drop();
            System.out.println("afterDrop.valid=" + first.isValid());
            System.out.println("afterDrop.channelOpen=" + dc.isOpen());

            // Join again after dropping: creates a new membership.
            MembershipKey renewed = dc.join(group, ni);
            System.out.println("rejoined.valid=" + renewed.isValid());
            System.out.println("old.staysInvalid=" + !first.isValid());

            // Do not drop renewed; let close() terminate membership.
            keyOnClose = renewed;
        } catch (IOException | UnsupportedOperationException ex) {
            // Multicast depends on OS/NIC; do not try to "patch" with legacy APIs.
            System.out.println("multicast.environmentUnsupported=true");
            return;
        }

        // try-with-resources has closed dc.
        System.out.println("afterClose.keyValid="
                + keyOnClose.isValid());
        System.out.println("afterClose.channelOpen="
                + keyOnClose.channel().isOpen());
    }
}
```

### 7.2. Compile and run

Use the exact filename `MembershipLifecycleDemo.java`. Use JDK 17+:

```bash
javac -encoding UTF-8 MembershipLifecycleDemo.java
java MembershipLifecycleDemo
```

**Stdout when the machine has a suitable IPv4 multicast interface and all joins succeed:**

```text
joined.valid=true
joined.group=true
joined.interface=true
joined.channel=true
joined.anySource=true
duplicate.valid=true
afterDrop.valid=false
afterDrop.channelOpen=true
rejoined.valid=true
old.staysInvalid=true
afterClose.keyValid=false
afterClose.channelOpen=false
```

The program prints booleans and **does not hard-code interface names or OS-assigned ports**, making successful output reproducible across many machines.

**Branch when no suitable interface exists:**

```text
multicast.interfaceAvailable=false
```

If the OS/NIC rejects open/bind/join, the program can print:

```text
multicast.environmentUnsupported=true
```

Depending on when the error occurs, some success lines may have already printed before this line; this is why **environment errors** should be distinguished from **lifecycle logic bugs**. For diagnostics, replace the catch branch with logging of the exception name and OS/network configuration; do not turn network errors into a fake "joined successfully" report.

### 7.3. Explaining the output

- `joined.valid=true`: token created by the first join and still valid.
- `joined.group=true`: key belongs to the chosen IPv4 multicast group.
- `joined.interface=true`: key is bound to the selected local `NetworkInterface`.
- `joined.channel=true`: key belongs to the exact `DatagramChannel`.
- `joined.anySource=true`: the two-argument overload receives datagrams from any source within OS filtering scope.
- `duplicate.valid=true`: calling `join(group, ni)` again while membership exists returns the existing membership. **Each call does not create an independent OS join.**
- `afterDrop.valid=false` yet `afterDrop.channelOpen=true`: leaving a group does not close the endpoint.
- `rejoined.valid=true`: calling `join` again after drop yields an active key.
- `old.staysInvalid=true`: a dropped key does not "revive" even if the same group/interface is rejoined.
- `afterClose.keyValid=false` and `afterClose.channelOpen=false`: closing the channel invalidates any un-dropped memberships.

**Practical tip:** in a service, keep both the `DatagramChannel` and active `MembershipKey`s indexed by group/interface/source. When changing groups, drop **the right key** and update the registry; never keep invalid keys around for reuse.

## 8. Any-Source Multicast (ASM) vs. Source-Specific Multicast (SSM)

Java NIO distinguishes two membership types:

| Type | Call | `sourceAddress()` | Meaning |
| --- | --- | --- | --- |
| Any-Source Multicast (**ASM**) | `dc.join(group, ni)` | `null` | Receives datagrams sent to the group from **any source address** delivered by the network |
| Source-Specific Multicast (**SSM**) | `dc.join(group, ni, source)` | Given `source` | Joins only to receive datagrams from **one unicast source address** |
| ASM + source block | `asmKey.block(source)` | Still `null` | Blocks a specific source, if OS supports source filtering |

**ASM does not require block/unblock.** Calling `join(group, ni)` alone suffices to create a non-source-specific membership; whether packets arrive depends on the network.

**SSM does not mean cryptographic source authentication.** Network-layer source IPs can be spoofed in some environments, and membership does not verify application identity or data signatures. If the protocol requires source guarantees, use appropriate application/cryptographic checks.

### 8.1. SSM: `join(group, ni, source)`

Specify an explicit unicast IPv4 source:

```java
InetAddress group = InetAddress.getByName("239.192.0.77");
InetAddress source = InetAddress.getByName("192.0.2.10");
MembershipKey sourceKey = dc.join(group, ni, source);

boolean onlyOneSource = sourceKey.sourceAddress().equals(source);
```

This is a snippet: `dc` and `ni` must already be created with matching family, and the OS must **support source-specific multicast**. `192.0.2.10` is a TEST-NET documentation address used to illustrate the API, **not a live public source from which the program will receive packets**. In real deployments, replace it with the actual sender's unicast IP.

Javadoc rules:

- Source must be a **unicast address**, never a multicast group address.
- Source and group must share the same address family (IPv4 with IPv4, IPv6 with IPv6).
- If a source-specific membership already exists for the same group/interface/source, joining again may return that membership's key.
- You can add **other sources** on the same group/interface via additional `join(group, ni, anotherSource)` calls; memberships are **cumulative** for the selected sources.
- `drop()` on a source-specific key leaves membership only for **that source**.
- If the OS does not support source filtering, SSM calls may throw `UnsupportedOperationException`.

### 8.2. Do not mix ASM and SSM on the same group/interface of one channel

The `MulticastChannel` Javadoc forbids using both membership kinds **simultaneously on the same group and interface** of a channel.

- Already have `dc.join(group, ni)` → calling `dc.join(group, ni, source)` throws `IllegalStateException`.
- Already have SSM for that group/interface → calling `dc.join(group, ni)` throws `IllegalStateException`.
- To switch modes, **drop conflicting memberships first** and then join in the new mode; do not assume calling the other overload automatically switches modes.

**Do not overgeneralize** that different groups or different interfaces on the same channel are forbidden. One channel can join **multiple groups** and even the same group on **multiple interfaces** if the system supports it.

## 9. `block(source)` and `unblock(source)`: source filtering on ASM

With a key from `join(group, ni)`, if the OS supports source filtering:

```java
InetAddress source = InetAddress.getByName("192.0.2.10");
asmKey.block(source);
asmKey.unblock(source);
```

This is a snippet, with `asmKey` being a valid ASM key. When filtering sources, do not assume every platform supports it.

**`block(source)`:**

- Returns the same `MembershipKey` on success.
- Blocks datagrams from an IPv4/IPv6 source matching the group's family.
- If the source is **already blocked**, calling it again has no additional effect.
- If the key is **source-specific** or already invalid, throws `IllegalStateException`.
- If the OS does not support source filtering, throws `UnsupportedOperationException`.
- If the source is not unicast or differs in family, throws `IllegalArgumentException`.
- May throw `IOException` on system errors; **do not** assume blocking succeeded when an exception occurs.

**`unblock(source)`:**

- Only valid for a source **already blocked** on that membership.
- If the source was not blocked, or the key is invalid, throws `IllegalStateException`.
- Returns the key itself on success.
- Does not mean "allow all sources everywhere": it only removes one specific block rule on the membership.

### Source filtering does not flush datagrams already in the buffer

After `block(source)`, the OS may still deliver datagrams **already queued before the call**. Thus, never use `block` as a substitute for data authentication or clearing application receive state.

### Capability differences

| Situation | Appropriate API | Note |
| --- | --- | --- |
| Accept all sources | `join(group, ni)` | ASM |
| Accept only one source | `join(group, ni, source)` | SSM, needs OS support |
| ASM but want to exclude one source | `asmKey.block(source)` | Needs source filtering |
| Stop excluding a blocked source | `asmKey.unblock(source)` | Do not call if never blocked |
| Leave group completely on ASM key | `asmKey.drop()` | Does not close channel |
| Leave membership of one SSM source | `sourceKey.drop()` | Does not necessarily drop other SSM sources |
| Stop all memberships on channel | `channel.close()` | All corresponding keys become invalid |

## 10. Source filtering example handling platform conditions

The example below illustrates **ASM block/unblock operations** and **attempting an SSM join** on a **separate** channel so membership types do not conflict. It includes branches reporting platform-dependent support rather than promising identical output on every machine.

File `MembershipFilteringDemo.java`:

```java
import java.io.IOException;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.StandardProtocolFamily;
import java.net.StandardSocketOptions;
import java.nio.channels.DatagramChannel;
import java.nio.channels.MembershipKey;
import java.util.Collections;

public class MembershipFilteringDemo {
    static NetworkInterface findInterface() throws IOException {
        var interfaces = NetworkInterface.getNetworkInterfaces();
        if (interfaces == null) {
            return null;
        }
        for (NetworkInterface ni : Collections.list(interfaces)) {
            if (ni.isUp() && ni.supportsMulticast()
                    && Collections.list(ni.getInetAddresses()).stream()
                        .anyMatch(ip -> ip instanceof Inet4Address)) {
                return ni;
            }
        }
        return null;
    }

    static DatagramChannel newReceiver() throws IOException {
        DatagramChannel dc =
                DatagramChannel.open(StandardProtocolFamily.INET);
        try {
            dc.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            dc.bind(new InetSocketAddress(0));
            return dc;
        } catch (IOException | RuntimeException ex) {
            dc.close();
            throw ex;
        }
    }

    public static void main(String[] args) throws Exception {
        NetworkInterface ni = findInterface();
        if (ni == null) {
            System.out.println("multicast.interfaceAvailable=false");
            return;
        }

        InetAddress group = InetAddress.getByName("239.192.0.77");
        // TEST-NET only illustrates source syntax; not a real sender.
        InetAddress source = InetAddress.getByName("192.0.2.10");

        try (DatagramChannel asm = newReceiver()) {
            MembershipKey allSources = asm.join(group, ni);
            System.out.println("asm.sourceIsNull="
                    + (allSources.sourceAddress() == null));

            try {
                allSources.block(source);
                allSources.unblock(source);
                System.out.println("asm.blockRoundTrip=true");
            } catch (UnsupportedOperationException ex) {
                System.out.println("asm.filterSupported=false");
            } finally {
                allSources.drop();
            }
        } catch (IOException | UnsupportedOperationException ex) {
            System.out.println("asm.joinUnavailable=true");
        }

        // Separate channel: do not mix ASM/SSM membership types
        // on the same group+interface of the same channel.
        try (DatagramChannel ssm = newReceiver()) {
            MembershipKey oneSource = ssm.join(group, ni, source);
            try {
                System.out.println("ssm.sourceMatches="
                        + source.equals(oneSource.sourceAddress()));
            } finally {
                oneSource.drop();
            }
        } catch (IOException | UnsupportedOperationException ex) {
            System.out.println("ssm.unavailable=true");
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 MembershipFilteringDemo.java
java MembershipFilteringDemo
```

If the OS/NIC supports multicast and source filtering for both modes, expected stdout:

```text
asm.sourceIsNull=true
asm.blockRoundTrip=true
ssm.sourceMatches=true
```

If source filtering is unsupported, a valid output can be:

```text
asm.sourceIsNull=true
asm.filterSupported=false
ssm.unavailable=true
```

These are **two conditional scenarios**, not two guaranteed outputs across every OS. A system may support ASM block without SSM or vice versa; initial join may fail and take the `asm.joinUnavailable` branch; or no eligible interface may exist.

**On error handling:** The program catches **platform-dependent** exceptions relevant to the learning objective. If `block` or `unblock` encounters `IOException`, the exception propagates out of `main` (still properly cleaned up), distinguishing **I/O errors** from **unsupported features**. In real products, log details and manage retry/backoff per policy.

## 11. Selecting NetworkInterface properly

`NetworkInterface` is not just a name string. It represents a specific OS network card or virtual interface.

Ways to look it up:

```java
NetworkInterface ni = NetworkInterface.getByName("eth0");
```

Or when a local address is known:

```java
NetworkInterface ni = NetworkInterface.getByInetAddress(
        InetAddress.getByName("192.168.1.20"));
```

Both snippets assume the name/IP actually exists on the machine. Either call can return `null`; do not write production programs hardcoding `"eth0"` since Windows or containers often have different names.

Useful checks:

```java
boolean up = ni.isUp();
boolean supports = ni.supportsMulticast();
boolean hasIpv4 = Collections.list(ni.getInetAddresses()).stream()
        .anyMatch(a -> a instanceof Inet4Address);
```

This snippet assumes `ni` was checked non-null and imports `java.net.*`, `java.util.Collections`. `isUp()`/`supportsMulticast()` may require handling `SocketException` (a subtype of `IOException`).

**Do not equate:**

- Interface exists != interface is UP.
- `supportsMulticast() == true` != routers, firewalls, or OS will allow joining or delivering packets.
- Interface passed to `join` to **receive** != interface selected via `IP_MULTICAST_IF` to **send**.
- IPv4 loopback exists != every OS allows receiving multicast on loopback.
- Selecting one interface on a multi-homed host != receivers automatically join all interfaces.

If a service uses multiple NICs, configure them explicitly and track `MembershipKey`s per `NetworkInterface`. Some deployments need to join the same group multiple times on different interfaces. Those are distinct memberships, and each interface's key must be dropped properly.

## 12. `IP_MULTICAST_IF`, TTL, and multicast loopback

Three important options in `StandardSocketOptions`:

| Option | Meaning | How does it relate to membership? |
| --- | --- | --- |
| `IP_MULTICAST_IF` | Chooses interface used when **sending multicast outbound** | Does not automatically join receiving group |
| `IP_MULTICAST_TTL` | Limits IPv4 multicast hop count; context-dependent for IPv6 | Does not determine whether a key is valid or invalid |
| `IP_MULTICAST_LOOP` | Controls multicast looping back to listeners on the sending host if platform supports it | Affects local send/receive tests, does not replace `join` |

Example channel sending to a group:

```java
DatagramChannel sender =
        DatagramChannel.open(StandardProtocolFamily.INET);

try (sender) {
    sender.setOption(StandardSocketOptions.IP_MULTICAST_IF, ni);
    sender.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
    byte[] bytes = "hello".getBytes(StandardCharsets.UTF_8);
    sender.send(ByteBuffer.wrap(bytes),
            new InetSocketAddress(group, 51000));
}
```

This snippet requires `ni`/`group` and imports `java.net.*`, `java.nio.ByteBuffer`, `java.nio.charset.StandardCharsets`, and `java.nio.channels.DatagramChannel`. It demonstrates **multicast sending**. A sender **does not need to join the group** just to send. Do not conclude from `send` returning that a receiver received the packet; UDP still does not guarantee delivery.

For an actual receiver:

```java
try (DatagramChannel receiver =
        DatagramChannel.open(StandardProtocolFamily.INET)) {
    receiver.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    receiver.bind(new InetSocketAddress(51000));
    MembershipKey key = receiver.join(group, ni);
    // receive(ByteBuffer) will block unless configured nonblocking.
    // Read packets and process per protocol.
    key.drop();
}
```

This is a snippet, not a complete program. `DatagramChannel.receive(...)` uses `ByteBuffer` and controls blocking/non-blocking differently from `DatagramSocket.receive(DatagramPacket)`. Do not apply one API's receive pattern to the other without proper adaptation.

### Choose TTL deliberately

A small TTL can limit multicast scope, but does not replace trust boundaries. Routers/network policies may disallow multicast forwarding even when TTL permits it. In same-host tests, `IP_MULTICAST_LOOP` can also be OS-dependent, so avoid treating loopback delivery as a guaranteed part of lifecycle examples.

## 13. Lifecycle in applications with multiple groups/sources

A service may participate in:

```text
DatagramChannel dc
   |
   +-- MembershipKey K1: group G1, NIC A, any-source
   |
   +-- MembershipKey K2: group G2, NIC A, source S1
   |
   +-- MembershipKey K3: group G2, NIC A, source S2
   |
   +-- MembershipKey K4: group G1, NIC B, any-source
```

The diagram shows a valid **membership model** if the system supports those groups/interfaces/sources.

- Dropping `K1` does not automatically drop `K2`, `K3`, or `K4`.
- Dropping `K2` does not cancel `K3`'s membership for source `S2`.
- Same group on **different interfaces** creates separate memberships.
- `close()` on `dc` invalidates all of `K1..K4`.
- An invalid key cannot be treated as active even if a registry still holds the object.
- Rejoining the same group after drop returns a **new membership key**; update the registry accordingly.

### Registry design suggestion

A multi-group application can maintain a map keyed by a logical tuple:

```text
MembershipId = (group IP, interface identity, source IP or ANY)
MembershipEntry = (DatagramChannel, MembershipKey, policy/profile)
```

When receiving a configuration update command:

1. Identify target group/interface/source.
2. If a valid key already exists for it, apply the application's idempotent policy.
3. If switching modes ASM ↔ SSM, drop conflicting memberships **before** joining in the new mode.
4. Call `join` and store the new key only if the call succeeds.
5. On service shutdown, drop remaining valid keys if per-group cleanup is needed, then close the channel via try-with-resources / lifecycle manager.
6. Prevent other threads from calling `block`/`unblock`/`join` on a closing channel; use appropriate coordination/synchronization.

**OS-level scope note:** other sockets on the same host may also subscribe to that group. Dropping a key only manages the corresponding channel's membership; do not treat it as removing the group from the whole network or disconnecting other applications.

## 14. Stopping receivers and resources safely

`MembershipKey.drop()` and `DatagramChannel.close()` operate at two different levels:

- **Drop a membership:** leave one group/source on an still-open channel.
- **Close the channel:** close the UDP endpoint, invalidating all memberships on the channel and ending all I/O capability on that channel.

Server lifecycle:

```text
SERVICE START
  |
  v
open DatagramChannel
  |
  v
configure options -> bind
  |
  v
join required groups -> save MembershipKeys
  |
  v
RECEIVE / PROCESS (per application policy)
  |
  +-- reconfigure one group --> drop old key --> join new key
  |
  v
SERVICE STOP
  |
  +-- stop/coordinate workers
  +-- optionally drop remaining valid memberships
  +-- close DatagramChannel
  |
  v
ALL KEYS INVALID, ENDPOINT CLOSED
```

Do not rely on the garbage collector to release sockets. Use **try-with-resources**, `close()`, or an explicit lifecycle manager.

### If a thread is waiting in `receive()`

Closing the channel can terminate a blocked I/O operation with a channel-close-related exception, such as `AsynchronousCloseException` depending on timing. Do not rely on `drop()` as a guaranteed way to wake a thread blocked in `receive`; the membership is dropped, yet the channel remains open and no new datagrams may arrive.

To stop a receive loop cleanly, you can use:

- `DatagramChannel.configureBlocking(false)` paired with `Selector`.
- Closing the channel from the coordinating thread.
- A "wakeup"/control channel or stop flag per architecture.

If using `Selector`, remember that `SelectionKey` handles **I/O event registration**, **completely distinct from `MembershipKey`**. Cancelling a `SelectionKey` does not leave a multicast group; closing the channel invalidates membership keys.

### After drop, must the channel be closed right away?

Not necessarily. You can reuse the channel for another group, receive unicast datagrams, or send datagrams. However, if the service has truly finished, close the channel to release OS resources. **Do not keep a channel open indefinitely just because keys are already invalid.**

## 15. Common exceptions and diagnostics

| Operation | Error/situation | Typical result | Resolution |
| --- | --- | --- | --- |
| `join(nonMulticastAddress, ni)` | `group` is not multicast | `IllegalArgumentException` | Check `group.isMulticastAddress()` |
| `join(groupIPv6, ni)` on IPv4 channel | Wrong protocol family | `IllegalArgumentException` or platform limit | Open `DatagramChannel.open(INET6)` for IPv6 groups |
| `join(group, ni)` on closed channel | Channel closed | `ClosedChannelException` | Create a new channel, bind/rejoin |
| `join(group, ni)` when platform lacks multicast | Socket/OS unsupported | `UnsupportedOperationException` | Check NIC, OS, and deployment policy |
| `join(group, ni)` and OS error occurs | Cannot join group/interface | `IOException` | Log cause, interface, group, and runtime |
| `join(group, ni, source)` when source filtering unsupported | SSM unavailable in OS | `UnsupportedOperationException` | Do not pretend SSM works; evaluate fallback policy |
| `join(group, ni, source)` with multicast source or wrong family | Invalid source | `IllegalArgumentException` | Source must be unicast, same IPv4/IPv6 family |
| Mixing ASM/SSM on same group/interface | Conflicting membership modes | `IllegalStateException` | Drop conflicting key first, switch modes intentionally |
| `block(source)` on SSM key | `block` invalid on source-specific key | `IllegalStateException` | Use right join overload or ASM key |
| `block(source)` when key is invalid | Key dropped / channel closed | `IllegalStateException` | Do not reuse old keys |
| `block(source)` and OS lacks source filtering | Filter unsupported | `UnsupportedOperationException` | Change config/policy; do not silently skip filtering |
| `unblock(source)` when not blocked | Source not in blocked set | `IllegalStateException` | Only unblock sources successfully blocked |
| `unblock(source)` on invalid key | Key no longer valid | `IllegalStateException` | Rejoin and obtain a new key |
| `drop()` when key is already invalid | Membership already left | No further effect | Safe for idempotent cleanup |
| `receive` still sees packets after `drop` | Datagram already in receive buffer | Can occur | Validate at application layer; do not demand instant empty queue |
| `SO_REUSEADDR` enabled yet bind fails | OS policy / port conflict | `IOException` | Check bind address/port and other sockets |
| No packets seen despite `isValid()==true` | Firewall, router, IGMP/MLD, NIC, TTL, source filter | Not necessarily an exception | Diagnose actual network; do not equate with invalid key |

**Error diagnostics:** log group IP, interface name/ID, local UDP port, membership mode, source if present, channel/key state, and exception type. Do not log sensitive payloads or business secrets just to determine why join failed.

### Do not use source filtering as authentication

SSM/ASM source filtering relies on **network-layer source address** information. It is not cryptographic identity verification; never use `sourceAddress()`, `block`, or `unblock` instead of digital signatures, tokens, authentication codes, or business authorization checks.

## 16. Testing: what should and should not be hardcoded?

### Stable, meaningful checks

After **join succeeds**:

```java
assert key.isValid();
assert key.group().equals(group);
assert key.networkInterface().equals(ni);
assert key.channel() == dc;
assert key.sourceAddress() == null; // ASM
```

These are illustrative **assert statements** with variables created in a test and assertions enabled (`-ea`) when run with `java`.

After `drop`:

```java
key.drop();
assert !key.isValid();
assert dc.isOpen();
```

After `close`:

```java
dc.close();
assert !newestKey.isValid();
assert !dc.isOpen();
```

This snippet assumes `newestKey` was still valid before closing the channel.

### Unstable assumptions

**Do not** write tests depending on:

- Network interface names like `eth0`, `Ethernet 2`, `en0`.
- The ephemeral port chosen by the OS in `bind(0)`.
- Exact timing of multicast datagram arrival after join.
- The OS/router always permitting multicast over loopback.
- Every kernel/network stack supporting source filtering.
- The packet queue being immediately empty right after drop/block.
- Every container/CI runner having multicast routing.
- TTL/loopback guaranteeing datagrams reach every receiver in the system.

### Recommended testing approach

1. **Pure logic tests:** verify group/interface/source policy, registry, and app state without over-mocking OS multicast.
2. **Conditional integration test:** run `MembershipLifecycleDemo` on a machine supporting IPv4 multicast and verify valid/invalid transitions.
3. **Dedicated source-filtering integration test:** run `MembershipFilteringDemo` if the OS supports IGMPv3/MLDv2 and the network allows it.
4. **E2E network test:** configure real sender/receiver, monitor route/firewall/port/TTL, verify received datagrams, and record test conditions.
5. **Cleanup test:** drop and close, verifying keys become invalid and channels close without depending on GC timing.

## 17. Exercises with answers

**Exercise 1.** Where is a `MembershipKey` created from?

**Answer:** From `MulticastChannel.join(...)`, implemented by `DatagramChannel`. Application code does not call `new MembershipKey()`.

**Exercise 2.** An ASM key was just created; what is `isValid()`?

**Answer:** `true` after joining succeeds, until dropped or the channel closes.

**Exercise 3.** Does `key.drop()` close `DatagramChannel`?

**Answer:** No. It only leaves the membership represented by the key. `dc.isOpen()` remains `true` if the channel has not been closed for another reason.

**Exercise 4.** After `drop()` and calling `join` again on the same group/interface, does the old key become valid?

**Answer:** No. The old key is permanently invalid; the second join creates a new membership key.

**Exercise 5.** How does `channel.close()` affect the channel's membership keys?

**Answer:** All remaining keys belonging to the channel become invalid. A closed channel cannot be used to rejoin.

**Exercise 6.** What does `key.sourceAddress()==null` indicate?

**Answer:** The membership is **any-source** (receives from any source per network conditions), not source-specific.

**Exercise 7.** To receive only from IP `192.0.2.10`, which overload should be used?

**Answer:** `dc.join(group, ni, source)` with `source` being a **unicast** address in the same IPv4/IPv6 family, when the OS supports source filtering. The TEST-NET address in the lesson is illustrative only, not a real sender.

**Exercise 8.** Already joined SSM for a group/interface; can you immediately join ASM on the same group/interface?

**Answer:** No. `join(group, ni)` throws `IllegalStateException` while a conflicting source-specific membership exists; to switch, drop the old membership first and rejoin in the new mode.

**Exercise 9.** Can `block(source)` be used on an SSM key?

**Answer:** No. `block` is only for valid ASM keys when the OS supports source filtering; on an SSM key it throws `IllegalStateException`.

**Exercise 10.** What happens when calling `unblock(source)` for a source that was never blocked?

**Answer:** Throws `IllegalStateException`. Only use after `block(source)` succeeded.

**Exercise 11.** Does `key.isValid()==true` guarantee a datagram from a sender will be received?

**Answer:** No. It only means the membership has not been dropped/closed; datagram delivery depends on the network, OS, IGMP/MLD, firewalls, and routing.

**Exercise 12.** Why are datagrams sometimes still received after `drop`?

**Answer:** Because some datagrams may have already entered the receive buffer prior to the drop operation and are still read out.

**Exercise 13.** One channel joined two different groups; does dropping group A's key leave group B?

**Answer:** No. Memberships are independent; group B's key remains valid if the channel is still open and B has not been dropped.

**Exercise 14.** Does `IP_MULTICAST_IF` automatically create a membership to receive from the group?

**Answer:** No. It selects the outbound multicast sending interface. To receive, you must `join(group, ni)` and bind the appropriate endpoint.

**Exercise 15.** When a receiver on multiple NICs needs to receive the same group, what must be done?

**Answer:** Join the group on each suitable `NetworkInterface` via separate `join` calls, keep individual keys, and manage drop/close per design. One join on NIC A does not automatically join all other NICs.

**Exercise 16.** Can a key also identify the UDP port?

**Answer:** Not directly. `MembershipKey` stores group, interface, channel, and source (if any); the UDP port is bind state of the channel/socket.

**Exercise 17.** Does every call to `join(group, ni)` when a membership already exists create another independent membership?

**Answer:** No. Per the Javadoc, rejoining the same group/interface while an any-source membership exists returns the key representing the existing membership.

**Exercise 18.** Why is a valid key insufficient to trust that a packet came from an authenticated identity?

**Answer:** Membership/filtering operates at the IP layer, creating no proof of application identity or data signature. Separate application-layer security checks must be applied.

### Pre-production checklist

- [ ] I know `MembershipKey` is returned by `DatagramChannel.join`.
- [ ] I know how `isValid`, `drop`, and `close` affect membership differently.
- [ ] I do not reuse invalid keys after rejoining.
- [ ] I understand group IP, interface, and local UDP port are independent components.
- [ ] I select the matching `StandardProtocolFamily.INET`/`INET6`.
- [ ] I enable `SO_REUSEADDR` before bind when sharing a port is needed.
- [ ] I distinguish ASM/SSM keys via `sourceAddress()`.
- [ ] I do not mix ASM and SSM on the same group/interface of one channel.
- [ ] I only call `block`/`unblock` on valid ASM keys with valid sources and OS support.
- [ ] I know drop/block do not guarantee immediately flushing queued datagrams.
- [ ] I do not confuse `IP_MULTICAST_IF` with `join`'s interface parameter.
- [ ] I do not use multicast membership as a sender authentication mechanism.
- [ ] I have a lifecycle manager to drop keys on config changes and close channels when the service stops.
- [ ] I do not hardcode interface names or assume every OS supports multicast.
- [ ] I run the examples on JDK 17+ and account for platform-dependent branches.

## 18. Supported official documentation

1. [Oracle Java SE 25 — `MembershipKey`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/MembershipKey.html): `isValid`, `drop`, `block`, `unblock`, `channel`, `group`, `networkInterface`, `sourceAddress`.
2. [Oracle Java SE 25 — `MulticastChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/MulticastChannel.html): both `join` overloads, ASM/SSM, compatibility constraints, `SO_REUSEADDR` option, and effect of `close`.
3. [Oracle Java SE 25 — `DatagramChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html): `open`, `bind`, `receive`, `send`, `close`, socket options.
4. [Oracle Java SE 25 — `NetworkInterface`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/NetworkInterface.html): `getNetworkInterfaces`, `isUp`, `supportsMulticast`, `getInetAddresses`.
5. [Oracle Java SE 25 — `StandardSocketOptions`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/StandardSocketOptions.html): `SO_REUSEADDR`, `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP`.
6. [RFC 1112 — Host Extensions for IP Multicasting](https://www.rfc-editor.org/rfc/rfc1112): foundational IP multicast model.
7. [RFC 3376 — IGMPv3](https://www.rfc-editor.org/rfc/rfc3376) and [RFC 3810 — MLDv2](https://www.rfc-editor.org/rfc/rfc3810): membership/source filtering mechanisms in their respective infrastructures.

**Summary:** `MembershipKey` is **a token for a channel's multicast membership on a group/interface**, optionally tied to a source. `join(...)` creates or returns an existing membership; `isValid()` reports whether the key remains valid; `drop()` leaves only that membership, while `DatagramChannel.close()` invalidates all memberships on the channel. To rejoin after dropping, call `join` to get a new key. For specific sources, use the SSM overload or `block/unblock` on an ASM key when supported by the OS; never treat key validity as a guarantee that datagrams will arrive or are authenticated.