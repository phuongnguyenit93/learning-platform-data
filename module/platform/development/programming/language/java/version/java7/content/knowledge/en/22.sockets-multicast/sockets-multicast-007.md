# Sockets and Multicast in Java: Blocking a Source, Dropping Membership, and Closing the Channel

## 1. Goal and Practical Scenario

A Java service is receiving UDP multicast on group `239.255.42.231` from multiple senders. Over time, operations introduces three independent requirements:

1. **Temporarily stop receiving datagrams from one specific source address** because that source is sending excessive data, while keeping the group subscription active for other sources.
2. **Stop receiving data for a multicast group on a specific network interface**, while other group subscriptions on the same channel may need to remain active.
3. **Shut down the multicast receiver component completely**, releasing the socket/channel and every remaining subscription.

The three corresponding actions in Java NIO.2 are:

- **`MembershipKey.block(source)`**: blocks a source on a valid **any-source** registration, *if the operating system supports multicast source filtering*.
- **`MembershipKey.drop()`**: cancels **one membership** represented by the key; the key becomes permanently invalid.
- **`DatagramChannel.close()`**: closes **the entire channel**, automatically invalidating all memberships attached to that channel and releasing resources.

To **unblock** a blocked source, use `MembershipKey.unblock(source)`. To receive from only one source from the very start, use the **`join(group, interface, source)`** overload to create a **source-specific membership**, rather than creating an any-source membership and blocking huge numbers of other sources.

**Crucial distinction:** `block()` **is not** equivalent to `drop()`, and `drop()` **is not** equivalent to `channel.close()`. Blocking a source or dropping a membership also **does not** mean datagrams already sitting in the socket buffer disappear immediately.

`MulticastChannel`, `MembershipKey`, `DatagramChannel`, `block`, `unblock`, `drop`, and `join` have existed since **Java 7** and remain part of modern Java NIO.2. The complete example uses **Java 17+**, compiled with `javac --release 17 -Xlint:all -Werror`; stream-style `NetworkInterface.inetAddresses()` is a modern API, not syntax available in Java 7.

### After This Lesson, What Should You Be Able to Do?

- Explain accurately how a `MembershipKey` represents a group, interface, and source.
- Distinguish **ASM** (Any-Source Multicast) from **SSM** (Source-Specific Multicast).
- Know the validity conditions and platform limitations of `block`/`unblock`.
- Know when to use `drop`, when to use `close`, and when to rejoin.
- Handle errors and resource lifecycles properly without leaking cleanup.
- Design a receiver guarded against packets already buffered in the socket.
- Test code with a real Java program without needing to send application datagrams onto the network.
- Recognize the limits of multicast source filtering with respect to correctness and security.

## 2. Model: UDP Channel, Multicast Group, and MembershipKey

Java multicast in NIO.2 has three main components:

| Component | Role |
| --- | --- |
| `DatagramChannel` | UDP channel to bind, send/receive datagrams, join multicast groups, and close the socket |
| `MulticastChannel` | Interface supporting `join(group, iface)` and `join(group, iface, source)`; `DatagramChannel` implements this interface |
| `MembershipKey` | Token representing a specific registration, used for inspection, source filtering, or cancellation |

For instance, the same `DatagramChannel` can join two different groups on one interface, or the same group on multiple interfaces if supported by the provider. Each registration has an associated `MembershipKey`.

```text
DatagramChannel (UDP socket)
    |
    +-- MembershipKey A: group 239.255.42.231, interface eth0, any-source
    |       +-- block(192.0.2.23) if supported
    |       +-- unblock(192.0.2.23)
    |       +-- drop()
    |
    +-- MembershipKey B: group 239.255.42.232, interface eth0, any-source
    |       +-- drop()
    |
    +-- MembershipKey C: group 239.255.42.233, interface eth1, source X
            +-- drop()

channel.close()  => all still-valid A, B, C become invalid
```

This is a conceptual diagram, not a guarantee a machine always has `eth0/eth1` or supports joining all combinations simultaneously. Interface names depend on OS and network config; limits on group counts, permissions, and source filtering may apply.

### 2.1. Two-Argument ASM Registration

```java
MembershipKey key = channel.join(group, networkInterface);
```

This illustrative snippet sits inside a method handling `IOException`; `channel` is an open `DatagramChannel`, `group` is a multicast `InetAddress` matching the protocol family, and `networkInterface` is a suitable `NetworkInterface`.

The **`join(InetAddress group, NetworkInterface iface)`** overload creates a registration to **receive from any source address** sending to the group via that interface, subject to network delivery conditions. `key.sourceAddress()` returns **`null`** for this registration.

That is the key type on which you can call `block(source)` or `unblock(source)` **when the underlying OS supports source filtering**.

### 2.2. Three-Argument SSM Registration

```java
MembershipKey key =
        channel.join(group, networkInterface, allowedSource);
```

This illustrative snippet has three properly typed arguments inside a method handling `IOException`. This overload creates a registration receiving only from **source `allowedSource`**, also called a **source-specific membership**; `key.sourceAddress()` returns a non-`null` `InetAddress`.

**Do not call `block`/`unblock` on a source-specific key**: `block` here throws **`IllegalStateException`** per the contract. The SSM model is already a **join-time source allow-list**, unlike ASM paired with source-exclusion calls.

### 2.3. Do Not Mix ASM and SSM for the Same Group + Interface

Per the `MulticastChannel` contract:

- If a valid **ASM** registration already exists on the **(group, interface)** pair, creating an **SSM** one on that same pair can throw `IllegalStateException`.
- If valid **SSM** registrations already exist on that pair, joining **ASM** on that pair can throw `IllegalStateException`.
- You can join **multiple distinct SSM sources** for the same group/interface if supported, each returning its own key.
- Calling **the exact same ASM registration** for an existing group/interface typically returns **the same `MembershipKey`**, without creating two independent memberships.

Therefore, do not implement "source restriction" by mixing both key types on the same group/interface without managing ownership and state.

## 3. Properties of `MembershipKey`

After a successful `join`, `MembershipKey` provides:

| Method | Result | Note |
| --- | --- | --- |
| `key.channel()` | `MulticastChannel` that issued the membership | Still returns the channel even when key is invalid |
| `key.group()` | Multicast group `InetAddress` | Still returns group address even when key is invalid |
| `key.networkInterface()` | Registered `NetworkInterface` | Still returns interface even when key is invalid |
| `key.sourceAddress()` | Selected source, or `null` | `null` = any-source membership; distinct from `0.0.0.0` |
| `key.isValid()` | `boolean` | `true` while valid; `false` after `drop`/channel close |
| `key.block(source)` | Returns this `MembershipKey` if successful | Any-source only, and OS must support source filtering |
| `key.unblock(source)` | Returns this `MembershipKey` if successful | Source must currently be blocked |
| `key.drop()` | `void` | Cancels membership; calling again on invalid key has no effect |

### 3.1. A Key Is a Registration Token, Not a Packet

`MembershipKey` **does not contain datagrams** and does not represent a specific message. To receive bytes, use `DatagramChannel.receive(ByteBuffer)` or `read` when connected per contract.

The registration key describes **permission to receive from a group/interface/source**, not a queue object holding all arrived packets.

### 3.2. `isValid()` Does Not Guarantee the Network Still Delivers Packets

`key.isValid() == true` only says the membership key remains valid in channel management; it does not confirm:

- The NIC is physically connected and carries group traffic.
- Routers/switches/firewalls are forwarding datagrams.
- There is no packet loss in the network or socket buffer.
- The sender is still transmitting data.
- Every filter is behaving accurately per business expectations.
- Packets from unblocked sources definitely reach the application.

To prove network traffic works, you need a sender–receiver test, sequence numbers, packet-loss monitoring, and environment-appropriate interface/port controls.

### 3.3. Metadata Remains Available After Invalidation

Even after `key.drop()` or `channel.close()`, the getters `channel/group/networkInterface/sourceAddress` **can still supply metadata** per the API contract. Do not infer from a getter returning an object that the membership is still active.

**Only use `key.isValid()` for liveness state**, while handling races if multiple threads concurrently drop/close.

## 4. Blocking a Source: `MembershipKey.block(source)`

### 4.1. When Should You Block?

Suppose an ASM receiver receives from multiple senders. There is one sender `192.0.2.23` from which the system wants to stop receiving datagrams, while continuing to receive from other senders.

```java
if (key.isValid() && key.sourceAddress() == null) {
    key.block(excludedSource);
}
```

This is an **illustrative snippet inside a method handling `IOException`**, with `key` and `excludedSource` already declared. Only when the underlying OS supports source filtering and the address pair matches the protocol family can the call succeed.

**`block(source)` does not invalidate the membership.** The receiver remains a member of the group/interface; the system only updates the excluded-source list for this ASM registration.

### 4.2. Source Address Rules

`source` must be a valid **unicast** address in the **same IP family** as the multicast group:

- IPv4 group → IPv4 unicast source.
- IPv6 group → IPv6 unicast source.
- `source` must not be a multicast address.
- `source` must not have a different address family from `group`.

If violated, `block` can throw **`IllegalArgumentException`**.

```java
InetAddress group = InetAddress.getByName("239.255.42.231");
InetAddress source = InetAddress.getByName("192.0.2.23");
```

This is an IPv4 address example: `group` is in the multicast range; `192.0.2.23` is in **TEST-NET-1, a range reserved for documentation and testing**, not advice to block a real host or an address to send packets to.

In real deployments, select sources from validated protocol sender addresses; never pass unvalidated host strings straight into network policy.

### 4.3. OS Support Requirements for Source Filtering

Multicast source filtering depends on OS/network multicast mechanisms, typically IGMPv3 for IPv4 or MLDv2 for IPv6. However, the existence of the Java API **does not guarantee** your OS or network interface fully supports it.

`key.block(source)` can throw:

- `UnsupportedOperationException`: underlying OS does not support source filtering.
- `IOException`: native I/O related to source filtering failed.
- `IllegalArgumentException`: source address is not unicast or wrong family.
- `IllegalStateException`: key is already invalid or is source-specific.

**Do not use `supportedOptions()` to conclude `MembershipKey.block` definitely works.** `supportedOptions()` lists socket options, whereas source filtering is a **multicast membership** and OS capability. You must handle the `block` call itself and test against the runtime.

### 4.4. Blocking the Same Source Twice

If a source is already blocked and you call `block(source)` again on the same key, the API contract specifies that the call **has no new effect**. This makes the intent "this source is blocked" idempotent.

```java
key.block(source);
key.block(source); // If the first succeeded, the second has no additional effect.
```

This snippet requires a valid ASM key, OS source filtering support, and handling `IOException`/runtime exceptions.

### 4.5. Blocking Does Not Clear Already-Buffered Datagrams

Per the `MembershipKey.block` contract, **after blocking, datagrams from the blocked source may still be received** because those packets **already entered the socket's receive buffer before the filter took effect**.

Consequences:

- `block(source)` **is not a socket-buffer drain/clear operation**.
- If `receive` returned a packet prior to `block`, business logic must decide whether to process or discard it.
- If product policy requires strictly rejecting a source immediately at processing time, **check the sender address at the application layer** using a safely updated policy, even when OS filtering is enabled.
- If sender authentication is needed, an IP address does not replace signatures/MACs, tokens, or proper content verification.

A system with security requirements should not rely on IP multicast filtering as its **sole security control**.

## 5. Unblocking a Source: `MembershipKey.unblock(source)`

`unblock(source)` allows a previously blocked source to be received again under the ASM membership:

```java
key.block(source);
// ... once policy allows the sender again:
key.unblock(source);
```

This is an illustrative snippet inside a method handling `IOException` for `block`, with valid `key`/`source`.

### 5.1. `unblock` Does Not Mean "Clear All Filters"

`unblock(source)` only cancels the block state for **that exact source**. If both `sourceA` and `sourceB` were blocked, unblocking `sourceA` does not automatically unblock `sourceB`.

### 5.2. You Cannot Unblock an Unblocked Source

Per the API, `unblock(source)` throws **`IllegalStateException`** when the source is not currently blocked **or** the key is invalid. This differs from `block`: calling `block` repeatedly on an already-blocked source has no effect, whereas calling `unblock` again after already unblocking **is not idempotent**.

Example:

```java
key.block(source);
key.unblock(source);
key.unblock(source); // IllegalStateException.
```

This example intentionally demonstrates an invalid operation on the final line; it is not a sequence to copy verbatim into production.

### 5.3. An Unblocked Source Does Not Guarantee New Packets

Unblocking only changes the filter condition; it does not tell the sender to retransmit lost datagrams. UDP multicast does not guarantee delivery, ordering, or replay. If the application requires complete data, add sequence IDs, gap detection, and recovery at the protocol layer.

### 5.4. Races and Application State

If multiple threads call `block`/`unblock` from a continuously updated policy table, do not assume any two calls execute in the expected order. Better yet, have a **membership-owning component** and feed policy updates through a queue or coordinating lock. The application policy table must be safely synchronized with packet acceptance/rejection logic.

## 6. Leaving Membership: `MembershipKey.drop()`

`key.drop()` requests leaving the membership represented by the key:

```java
key.drop();
boolean valid = key.isValid(); // false after drop.
```

After `drop()` returns, the key becomes **invalid**. You cannot reuse the old key to restore membership. If the application wants to join the same group/interface again, call `channel.join(...)` to obtain **a new key**.

### 6.1. One Key, One Registration

When there are multiple memberships on the same `DatagramChannel`:

- `keyA.drop()` stops membership A.
- Other memberships B/C are not automatically invalidated just because A was dropped.
- `DatagramChannel` stays **open** and can send/receive datagrams appropriate to its remaining state.
- If no memberships remain, the channel is still an open UDP socket: it can receive bound unicast datagrams or perform other protocol work depending on configuration.

**`drop()` does not close the channel.**

### 6.2. ASM vs. SSM on `drop`

- **ASM key**: `drop` cancels receiving from **all sources** for that group/interface.
- **SSM key**: `drop` cancels receiving from that key's **specific source**; another SSM key for another source can remain valid.

One SSM group/interface can have multiple source-specific keys. Calling `drop` on one SSM key does not delete all source-specific memberships for that group.

### 6.3. Repeated `drop()` Calls Are Safe for Key State

Once a key is invalid, calling `drop()` again **has no effect**. An invalid key stays **invalid forever** — even if you later rejoin the same group/interface.

```java
MembershipKey first = channel.join(group, networkInterface);
first.drop();
first.drop(); // No additional effect.
MembershipKey second = channel.join(group, networkInterface);
// first remains invalid; second is the active registration, if join succeeded.
```

This is an illustrative snippet inside a method with an open `channel` handling `IOException`. Never retain an old key as a reference to an "active registration" simply because the group/interface matches.

### 6.4. Buffered Packets May Still Arrive After `drop`

`MembershipKey.drop` documentation emphasizes that **after drop, datagrams from the left group may still be received** because they were already present in the receive buffer. Therefore, do not assume "once dropped, no packet for that group will ever be seen" from a `receive` immediately afterward.

If policy must be enforced strictly at the application boundary, verify source/group/application identity per protocol capabilities, and transition the receiver out of accepting new work before cleanup.

### 6.5. When Is `drop` Better Than `close`?

Use `drop` when:

- A consumer unsubscribes from one topic/group.
- The application still needs to keep the UDP socket and other memberships alive.
- You want to change group/interface while reusing the socket.
- You are testing unsubscribing and resubscribing to a group.

Use `close` when the entire subsystem is shutting down or no other owner uses the socket.

## 7. Closing the Channel: `DatagramChannel.close()`

When `channel.close()` runs:

- The UDP channel closes.
- All memberships still attached to the channel are **dropped**, and their `MembershipKey`s become invalid.
- Socket resources are released per channel and OS lifecycle.
- Subsequent I/O operations fail per the `Channel`/`DatagramChannel` contract.
- To receive again later, you must **open a new channel**, rebind/rejoin, create new keys, and reconfigure options and receiver state.

```java
DatagramChannel channel = DatagramChannel.open();
try {
    // Bind, join, receive, process.
} finally {
    channel.close();
}
```

This is an illustrative pattern inside a method handling `IOException`; the real example below uses `try-with-resources` to reduce the risk of forgetting `close`.

### 7.1. Try-with-Resources Is the Foundational Choice

```java
try (DatagramChannel channel = DatagramChannel.open()) {
    // Join group and use MembershipKey within this scope.
}
// Exiting scope closes the channel.
```

`DatagramChannel` implements `AutoCloseable`/`Closeable` via the channel hierarchy. `try-with-resources` calls `close` even if code inside the block throws an exception.

If multiple memberships exist inside the same block, it is not strictly necessary to call `drop()` on every key **just to avoid leaks when closing the entire channel**: `close` already invalidates them all. Still, an **explicit `drop`** is helpful when business logic requires leaving a group **before** the channel ends, or to make intent explicit.

### 7.2. Closing the Channel Differs from Interrupting the Receiver Thread

If one thread is blocked in `DatagramChannel.receive(...)`, closing the channel from another thread triggers channel I/O interruption/close semantics and can terminate the wait with an appropriate exception. Do not write code assuming `drop` or `block` will automatically wake a blocked `receive` when no packets are arriving.

If the application needs controlled consumer shutdown, clarify:

1. Who owns the channel?
2. Who holds and manipulates the `MembershipKey`?
3. Is there one receiver thread or multiple threads?
4. On shutdown, should all new packets be discarded, or should the queue be drained?
5. If a thread is blocking, how are close, non-blocking `Selector`, or coordination mechanisms used?
6. After close, does the owner wait for workers to finish using `join`/`await` with a deadline?

**`close()` and Java thread `join()/await` are two separate steps**: closing the resource does not by itself prove the whole application has finished processing packets.

### 7.3. Do Not Keep Using an Old Membership Key After Close

Example:

```java
MembershipKey active;
try (DatagramChannel channel = DatagramChannel.open()) {
    // active = channel.join(...);
}
// active.isValid() will be false if active was joined to this channel.
```

This is a sketch snippet, since `active` must be initialized from `join` and parameter variables are omitted. Never retain a key to reuse after leaving the scope.

### 7.4. Repeated Closing and Ownership

A closed channel cannot be reopened via `join`. `close()` is an idempotent cleanup operation per the channel contract, yet applications should still designate one primary owner rather than letting multiple components arbitrarily close a shared channel while others still need it.

## 8. Comparison Table of the Three Main Operations

| Requirement | `block(source)` | `drop()` | `channel.close()` |
| --- | --- | --- | --- |
| Scope | One source on **one ASM membership** | One membership | All memberships and socket of the channel |
| Membership key afterward | Stays valid | Invalid | All keys of the channel become invalid |
| Receive from other sources in same group | Can continue | No longer via that membership | No, channel is closed |
| Other groups on same channel | Not cancelled | Not cancelled just by dropping this key | Cancelled |
| Reversible? | `unblock(source)` if key valid and source blocked | Must `join` again for a new key | Must open a new channel and rejoin |
| Requires OS source filtering? | **Yes** | Not a source-filtering mechanism | Not a source-filtering mechanism |
| Can buffered packets remain? | **Yes** | **Yes** | Closed channel cannot be used to keep receiving |
| Emits application multicast datagram? | No | No | No |
| Best suited for | Blocking one sender | Leaving one group/source subscription | Shutting down the whole receiver |

### 8.1. `unblock` Is a Fourth Operation, Not "Undo Drop"

`unblock(source)` only removes a source block on a **still-valid** ASM key. After `drop` or `close`, the key is invalid; `unblock` cannot revive a membership. To re-subscribe, call the appropriate `join` overload.

### 8.2. "Leaving a Membership" Does Not Clear the Business Policy Table

If an application maintains a map of banned sources, calling `drop()` does not automatically clear that map. Conversely, when rejoining a group and receiving a new key, filters previously placed on the old key must not be assumed to carry over automatically to the new key.

Maintain the "desired policy" at the application level, and reapply it if a new membership is created. If the OS lacks source filtering, you can filter sender addresses at the application layer as needed, though this **does not save bandwidth/network traffic** like OS-level filtering and is not sender authentication.

## 9. Exceptions to Handle Properly

### 9.1. During `join`

`channel.join(group, iface)` and `join(group, iface, source)` can fail with:

- `IllegalArgumentException` if `group` is not multicast, protocol family is wrong, or source-specific address is not unicast/wrong family.
- `IllegalStateException` if ASM/SSM registrations conflict on the same group/interface.
- `UnsupportedOperationException` if the environment lacks multicast/source-specific filtering.
- `ClosedChannelException` if the channel is closed.
- `IOException` from the operating system.
- `SecurityException` in Java/provider environments enforcing matching access control.

Do not turn all these errors into "group does not exist." The cause may be configuration, provider, permissions, socket state, or lifecycle.

### 9.2. During `block`

| Type | Cause |
| --- | --- |
| `IllegalArgumentException` | Source is not unicast or wrong address family |
| `IllegalStateException` | Membership is SSM or key is invalid |
| `UnsupportedOperationException` | Native OS does not support source filtering |
| `IOException` | I/O error updating filter |

A `key.isValid()` precheck before `block` helps diagnostics, **but does not replace error handling**: another thread could drop/close the key right after the check.

### 9.3. During `unblock`

Per its API signature, `unblock(source)` declares no checked `IOException`; it can throw `IllegalStateException` when the source is not blocked or the key is invalid. Do not call `unblock` on an SSM key thinking it selects SSM sources: SSM does not use `block`/`unblock`.

### 9.4. During `drop` or `close`

`drop()` declares no checked exception and has no effect when the key is invalid. `DatagramChannel.close()` can throw `IOException` per its contract. Thus `try-with-resources` helps cleanup, but you still must not swallow close failures if the application needs to know shutdown succeeded.

### 9.5. Do Not Classify Errors by Exception Message Strings

Error messages can vary across OS, JDK, and locale. Prefer **exception type** and context: group/interface, ASM/SSM membership mode, source validity, whether the channel is closed, and stop policy.

## 10. Choosing the Right Interface and Protocol Family

### 10.1. IPv4 / IPv6

Joining a multicast group requires the matching family:

```java
try (DatagramChannel channel =
        DatagramChannel.open(StandardProtocolFamily.INET)) {
    // Use IPv4 group/source and an IPv4-capable NetworkInterface.
}
```

This is an illustrative snippet inside a method with `throws IOException`. `StandardProtocolFamily.INET` corresponds to IPv4. For IPv6 groups, consider `StandardProtocolFamily.INET6` and an IPv6-capable interface. Do not assume an IPv6 channel can join an IPv4 group on every OS.

### 10.2. Wildcard Address Binding

To receive multicast, the `MulticastChannel` documentation recommends binding the socket to the **wildcard address**; binding to a specific address makes multicast packet reception implementation-dependent.

```java
channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
channel.bind(new InetSocketAddress(0));
```

This is an illustrative snippet with an already-open IPv4 channel. Port `0` lets the OS choose an ephemeral port, suitable for lifecycle testing **without sending/receiving business traffic**. Real receivers must bind the exact port the sender uses, and configure `SO_REUSEADDR`/`SO_REUSEPORT` according to OS and multi-process needs.

Do not assume binding port `0` alone lets you receive multicast from a real system: senders typically transmit to a fixed port.

### 10.3. Choosing `NetworkInterface`

One way to discover interfaces:

```java
for (NetworkInterface iface :
        java.util.Collections.list(NetworkInterface.getNetworkInterfaces())) {
    if (iface.isUp() && iface.supportsMulticast()) {
        System.out.println(iface.getName());
    }
}
```

This is an illustrative snippet inside a method handling `SocketException`; the interface also needs the right protocol family and suitable interface address. Machines may have multiple NICs/VPNs/bridges and different loopbacks. **`supportsMulticast()==true` does not guarantee multicast routing exists to the desired group**.

Production applications should use explicit interface configuration rather than picking "the first NIC" from enumeration. The runnable example in Section 11 picks a qualifying NIC to test the API, not as an optimal interface-selection model for all environments.

### 10.4. Sending TTL and Outgoing Interface Do Not Replace Membership Filtering

`IP_MULTICAST_IF` selects the interface for **sending** multicast; `IP_MULTICAST_TTL` sets the hop-limit scope for sent datagrams. They are not substitutes for `MembershipKey.block`/`unblock`/`drop`.

**`SO_BROADCAST` is not multicast membership either**: UDP broadcast differs from UDP multicast. Do not use `setOption(SO_BROADCAST,true)` as a way to join a group.

## 11. Complete Java 17+ Example, Run with Real Multicast Membership

The following example uses an active **multicast-capable IPv4 network interface**. It does not send **application datagrams**; however, `join`/`drop` can trigger **network-layer membership control messages** (such as IGMP), so run it only on a network where testing is permitted.

Program goals:

1. Find an interface that is `isUp()`, `supportsMulticast()`, not loopback, and has a suitable unicast IPv4 address.
2. If no suitable interface exists, print **SKIPPED** instead of pretending multicast was tested.
3. Open an IPv4 `DatagramChannel`, enable `SO_REUSEADDR`, and bind an ephemeral port.
4. Join ASM group `239.255.42.231` and verify `isValid()`, `sourceAddress()==null`, group, interface, and channel.
5. Join the exact same group/interface again to verify it returns the same still-valid key.
6. Call `block` for sample address `192.0.2.23`; if native filtering is supported, call `block` a second time to verify idempotence, then `unblock`. A second `unblock` must throw `IllegalStateException`.
7. If the OS lacks filtering or native I/O fails, report **UNAVAILABLE** so the demo continues lifecycle checks. In production, **distinguish `UnsupportedOperationException` from `IOException`** to take appropriate action.
8. `drop()` the key, verify it is invalid; a second `drop` has no effect; metadata on the invalid key remains queryable.
9. Call `block` on the invalid key and verify `IllegalStateException`.
10. Rejoin and obtain a **new key**, not reusing the old key.
11. Exit `try-with-resources` to close `DatagramChannel` and verify the new key is invalid.

**Portability:** `source filtering = SUPPORTED` depends on the OS, kernel, and network interface. This test does not verify real sender traffic because it sends no packets; it verifies API call behavior and key states.

### 11.1. Complete Code: `MulticastMembershipDemo.java`

```java
import java.io.IOException;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.SocketException;
import java.net.StandardProtocolFamily;
import java.net.StandardSocketOptions;
import java.nio.channels.DatagramChannel;
import java.nio.channels.MembershipKey;
import java.util.Enumeration;

public final class MulticastMembershipDemo {
    private static void check(boolean ok, String why) {
        if (!ok) throw new AssertionError(why);
    }

    private static NetworkInterface suitableInterface() throws SocketException {
        Enumeration<NetworkInterface> entries =
                NetworkInterface.getNetworkInterfaces();
        if (entries == null) return null;

        while (entries.hasMoreElements()) {
            NetworkInterface nic = entries.nextElement();
            if (!nic.isUp() || !nic.supportsMulticast() || nic.isLoopback()) {
                continue;
            }
            boolean ipv4 = nic.inetAddresses().anyMatch(
                    address -> address instanceof Inet4Address
                            && !address.isLoopbackAddress());
            if (ipv4) return nic;
        }
        return null;
    }

    public static void main(String[] args) throws Exception {
        NetworkInterface nic = suitableInterface();
        if (nic == null) {
            System.out.println("integration = SKIPPED_NO_MULTICAST_INTERFACE");
            return;
        }

        InetAddress group = InetAddress.getByName("239.255.42.231");
        InetAddress excluded = InetAddress.getByName("192.0.2.23");

        MembershipKey afterClose;
        try (DatagramChannel channel =
                DatagramChannel.open(StandardProtocolFamily.INET)) {
            channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            channel.bind(new InetSocketAddress(0));

            MembershipKey key = channel.join(group, nic);
            check(key.isValid(), "initial key");
            check(key.sourceAddress() == null, "any-source membership");
            check(key.group().equals(group), "group");
            check(key.networkInterface().equals(nic), "interface");
            check(key.channel() == channel, "channel identity");
            System.out.println("any-source valid = true");
            System.out.println("metadata = PASS");

            MembershipKey repeated = channel.join(group, nic);
            check(repeated == key, "repeated join returns key");
            System.out.println("same join reused = true");

            boolean filterSupported;
            try {
                check(key.block(excluded) == key, "block return key");
                check(key.block(excluded) == key, "duplicate block");
                check(key.unblock(excluded) == key, "unblock return key");
                try {
                    key.unblock(excluded);
                    throw new AssertionError("duplicate unblock must fail");
                } catch (IllegalStateException expected) {
                    System.out.println("duplicate unblock rejected = true");
                }
                filterSupported = true;
            } catch (UnsupportedOperationException unsupported) {
                filterSupported = false;
            } catch (IOException filteringError) {
                filterSupported = false;
            }

            System.out.println("source filtering = "
                    + (filterSupported ? "SUPPORTED" : "UNAVAILABLE"));

            key.drop();
            check(!key.isValid(), "key invalid after drop");
            key.drop();
            check(!key.isValid(), "drop idempotent");
            check(key.channel() == channel && key.group().equals(group)
                    && key.networkInterface().equals(nic),
                    "metadata after drop");
            System.out.println("drop invalidates key = true");
            System.out.println("drop idempotent = true");

            try {
                key.block(excluded);
                throw new AssertionError("invalid key must not filter");
            } catch (IllegalStateException expected) {
                System.out.println("block invalid key rejected = true");
            }

            MembershipKey next = channel.join(group, nic);
            check(next.isValid() && next != key,
                    "new membership after drop");
            System.out.println("rejoin valid new key = true");
            afterClose = next;
        }

        check(!afterClose.isValid(), "close invalidates key");
        System.out.println("close invalidates key = true");
        System.out.println("checks = PASS");
    }
}
```

Compile and run with **JDK 17+**:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 MulticastMembershipDemo.java
java MulticastMembershipDemo
```

### 11.2. Stdout from an Actual Run on Windows/JDK 17

In the tested environment, there was an IPv4 multicast-capable NIC with source filtering support. The output was:

```text
any-source valid = true
metadata = PASS
same join reused = true
duplicate unblock rejected = true
source filtering = SUPPORTED
drop invalidates key = true
drop idempotent = true
block invalid key rejected = true
rejoin valid new key = true
close invalidates key = true
checks = PASS
```

**This is the specific result on the test machine**, not invariant output across every environment. Without an interface, the program prints `integration = SKIPPED_NO_MULTICAST_INTERFACE`; if multicast is supported without source filtering, it can print `source filtering = UNAVAILABLE` and still complete the lifecycle checks.

### 11.3. Why Not Send Datagrams?

To verify `MembershipKey.block`/`unblock`/`drop`/`close` and key state, sending an application packet onto the network is unnecessary. This reduces the risk of unintended side effects in the demo. However, **`join`/`drop` still interact with the network stack**, so run only in permitted environments and do not mistake this for a pure in-memory unit test.

To verify that a source **is actually filtered out from traffic**, run an integration test with managed sender/receiver, authorized interfaces and addresses, sequence numbers, and policy checks. Some already-buffered datagrams may still be received after `block`/`drop`.

### 11.4. Why Use `192.0.2.23`?

This address belongs to **TEST-NET-1** reserved for documentation, used purely as a same-family unicast address argument in the demo. No packets are sent to it, nor is it assumed to be an existing sender on the network.

In production, sources must come from real configured/registered policies and be validated.

### 11.5. Why Does Rejoining the Same Group/Interface Return the Old Key?

When an ASM membership already exists, an identical ASM join request does not create an additional separate membership. The API returns the key representing the existing registration. Before calling `drop`, you must account for **all components using that key**. Do not assume two join calls create two independent reference-counted registrations.

### 11.6. Why Doesn't a Second `drop` Throw an Error?

Per contract, dropping an invalid key **has no effect**. This differs from calling `unblock` twice: the second call finds the source no longer blocked and throws `IllegalStateException`.

### 11.7. Why Must a New Key Be Used After Rejoin?

An invalid key **can never become valid again**. Rejoining the same group/interface returns a new membership token. Every application map/callback/policy object must update to the new key. The demo verifies `next != key`.

### 11.8. Why Is the Key Invalid After Close?

`DatagramChannel.close()` closes the socket and cancels remaining memberships. The `MembershipKey` object saved in `afterClose` can still be queried with `isValid()`, returning `false`. It cannot be reused to receive datagrams or `block`/`unblock`; to operate again, open a new channel and rejoin.

### 11.9. Note on Error Handling in the Demo

To keep testing `drop`/`close` on OSes lacking filtering, the example groups **`UnsupportedOperationException` and `IOException`** in the isolated filter-check branch into `UNAVAILABLE`. This is a **demo choice**, not a production error-classification rule. Real applications should record OS unsupported (eligible for fallback) separately from I/O errors (which may require alerting/retry), rather than treating them as identical.

## 12. Additional Example: SSM and Why `block` Is Invalid

If you want to receive from only one specific source from the start, use:

```java
InetAddress group = InetAddress.getByName("239.255.42.232");
InetAddress allowed = InetAddress.getByName("192.0.2.23");

try (DatagramChannel dc =
        DatagramChannel.open(StandardProtocolFamily.INET)) {
    dc.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    dc.bind(new InetSocketAddress(0));

    MembershipKey ssm = dc.join(group, nic, allowed);
    try {
        System.out.println(ssm.sourceAddress().equals(allowed));
        try {
            ssm.block(allowed); // IllegalStateException on SSM key.
        } catch (IllegalStateException expected) {
            System.out.println("SSM cannot block another source");
        }
    } finally {
        ssm.drop();
    }
}
```

This is an **illustrative snippet inside a method handling `IOException`**, with `nic` as a real IPv4 `NetworkInterface` that is `isUp` and multicast-capable. If the platform lacks source-specific filtering, `join(group,nic,allowed)` may throw `UnsupportedOperationException` before returning a key.

In a separate Java 17 test run with a supporting interface, `join` returned an SSM key with matching `sourceAddress`, `ssm.block(...)` threw `IllegalStateException`, and `ssm.drop()` invalidated the key. This was a **second test**, not a branch executed inside `MulticastMembershipDemo.java` in Section 11.

### 12.1. Why Not Use ASM and Block Everything Except One Source?

To build a single-source allow-list, you cannot know every other source on the Internet/network in advance; a block-list cannot cover all possible sender addresses. When the OS supports it, SSM via `join(group, iface, source)` expresses **allow one source** much more cleanly.

ASM + `block(source)` is suited for **excluding specific known sources**, not an absolute source allow-list. If a feature requires source-based policy while the OS lacks SSM, the application needs a fallback and additional security checks rather than assuming ASM filtering is equivalent.

### 12.2. Can You Have Multiple SSM Keys for Multiple Sources?

`MulticastChannel.join(group, iface, source)` supports subscribing to multiple different sources for the same group/interface per contract when supported by the platform. Each key represents one source. To stop receiving from one source, call `drop()` on that source's key; keys for other sources are not dropped that way.

### 12.3. Never `unblock` SSM to Add a Source

`unblock(source)` only applies to a source blocked **via `block` on an ASM key**. To allow a new source in SSM, join a source-specific membership for that source (if not already present). To remove a source, drop that source's key.

## 13. Designing a Real Component with Clear Ownership

A production receiver can manage state with a structure like:

```text
ReceiverOwner
  - DatagramChannel socket
  - Map<GroupInterface, MembershipKey> asmMemberships
  - Map<GroupInterfaceSource, MembershipKey> ssmMemberships
  - DesiredSourcePolicy policyStore
  - ReceiverWorker
  - ShutdownState
```

This is a conceptual model, not built-in Java classes. Its purpose is to avoid scattering `join`/`drop`/`close` across many places where state diverges or one component accidentally closes another component's channel.

### 13.1. Workflow for Blocking a Source

1. Operator requests blocking a valid source.
2. Verify authorization to modify policy and normalize the IPv4/IPv6 address.
3. Locate the ASM membership for the target group/interface.
4. Persist intent in the policy store if the app must preserve it across restarts.
5. If supported by the OS, call `key.block(source)`; handle `IllegalStateException`/`UnsupportedOperationException`/`IOException`.
6. Enable **supplementary application-layer filtering** if datagrams already in the queue must be blocked immediately.
7. Monitor accepted/rejected packet metrics and receiver health.
8. When policy changes, `unblock` the blocked source or update SSM memberships per protocol.

### 13.2. Workflow for Leaving a Group

1. Mark the group/interface as no longer subscribed.
2. Stop forwarding new datagrams of that group to downstream processing per policy.
3. Call `key.drop()`, verifying `!key.isValid()` if needed.
4. Remove the key from the tracking map; never keep an invalid reference.
5. Do not assume the socket buffer is completely empty.
6. Other memberships remain intact as long as the channel stays open.

### 13.3. Workflow for Full Shutdown

1. Owner transitions to `STOP_REQUESTED`, refusing new subscriptions.
2. Signal the receiver worker to stop via a thread-safe mechanism.
3. Close the channel via `close()` or exiting `try-with-resources`; all memberships become invalid.
4. Worker catches valid close/interruption exceptions per shutdown policy without masking unexpected errors.
5. Wait for the worker to finish with a timeout/deadline.
6. Clean up queues, buffers, downstream resources, and state before reporting `STOPPED`.
7. If restarting, open a new channel, rebind, rejoin groups, and **reapply the desired policy**; never reuse old keys.

### 13.4. When Multiple Threads Use the Channel

Membership methods might be invoked from multiple threads; `drop`/`close` can race with `block`/`unblock` or `receive`. Do not let arbitrary threads mutate freely; designate an owner/command queue to serialize membership changes when needed and synchronize policy state.

Even with a `key.isValid()` precheck, another thread may close the channel right after the check. Thus always handle exceptions on `block`/`unblock`/`join` directly and do not rely on "checked = guaranteed to succeed."

### 13.5. Relationship Between Keys and the Socket Buffer

The receiver may have already read a datagram, or packets may sit in the socket receive buffer when policy changes. OS-level `block`/`drop` **does not establish a transactional barrier** between packets received before and after the call.

If the app needs strict policy ordering by timestamp/version, tag policies with versions and classify packets at the application boundary. When strong correctness is required, the protocol needs sequence/source identity fields and proper authentication; inspecting source IP alone may not suffice.

## 14. Scope and Security: Multicast Filtering Is Not Access Control

Multicast source filtering helps manage **packet reception by IP address** at the OS level when supported, but:

- Source IPs can be spoofed in unprotected network environments.
- Data from a blocked sender may already sit in the receive buffer.
- Filtering policy may be unsupported by the OS; fallbacks must be decided deliberately.
- `drop()`/`close()` change membership/socket state, not data already emitted to consumers or downstream.
- There is no delivery or recovery guarantee for lost UDP packets.
- A multicast group has no built-in encryption or authentication.

If the system transmits sensitive data, design access control, message authentication, and encryption per permitted protocols; do not promote `key.block(source)` as a complete network-defense tool.

### 14.1. Do Not Infer Traffic Security from Group Address

The group `239.255.42.231` in the demo is just an IPv4 multicast address for testing. In real systems, group/port/interface selection must consider network segmentation and multicast routing policy. Never send test datagrams to an unmanaged group or a port used by an active service.

### 14.2. Present `NetworkInterface` Does Not Guarantee Operation

`supportsMulticast()==true` is a NIC/provider capability flag; it does not guarantee IGMP/MLD, switches, firewalls, multicast routing, and TTL are properly configured. Run integration tests with sender and receiver in a managed network before relying on an OS's filter.

## 15. Common Mistakes

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| `block(source)` leaves the multicast group | It only filters one source on an ASM membership | Use `drop` to leave membership |
| `block` closes the socket | The channel stays open | `channel.close` closes the entire channel |
| Because `block` is in the API, every OS supports it | Source filtering is an optional native capability | Catch `UnsupportedOperationException` and test |
| `supportedOptions` has multicast options, so `block` will work | Socket options differ from membership filtering capability | Test the `block` API directly |
| `block` on an SSM key adds a blocked source | SSM forbids `block` | Use ASM + `block` or SSM `join` per source |
| `sourceAddress()==null` means the sender has a null IP | `null` is a property of ASM membership | Do not confuse key metadata with packet sender |
| Calling `unblock` twice behaves like calling `block` twice | The second call typically throws `IllegalStateException` | Track policy/source state |
| Calling `drop` multiple times throws an error | Dropping an invalid key has no effect | Suitable for idempotent cleanup |
| An invalid key can be reset by `join` on the same object | `MembershipKey` has no revive mechanism | Rejoin on the channel and take the new key |
| Dropping one key stops all groups | Scope is only that key's membership | Closing the channel invalidates all keys |
| Closing the channel keeps `MembershipKey` usable | Keys become invalid when the channel closes | Open a new channel and rejoin |
| Receiving no packets immediately means the source was blocked | There might simply be no sender/routing | Verify the API and traffic tests separately |
| After `block`, packets from the old source can never arrive | Packets may already be buffered | Enforce policy filter at the app boundary |
| After `drop`, packets from the left group can never appear | Packets may already be buffered | Do not equate `drop` with clearing the buffer |
| `key.isValid()` proves the network works | It only tracks key lifecycle | Test sender/receiver and packet delivery |
| IP filtering replaces authentication | IP is not strong security evidence | Authenticate messages and enforce policy |
| One up NIC is enough to join any multicast group | Family, permissions, routes, and OS support still matter | Validate NIC/group/port |
| IPv4 group with IPv6 source in `block` | Family mismatch | Same protocol family |
| Source is a multicast address | Must be unicast | Validate source before `block`/SSM `join` |
| SSM `join` succeeding means ASM source filtering also works | Both modes have distinct semantics | Verify each API and state |
| Repeated ASM `join` creates two independent keys | Returns the key representing the existing membership | Manage owner per group-interface |
| `close` replaces all worker cleanup | Closing the resource does not mean tasks/queues finished | Join/await workers and clean up |
| Blocking a source in the OS prevents loss of valid packets | Buffers/OS/network can still drop packets | Metrics and recovery protocol |
| `SO_BROADCAST` is all you need for multicast | Broadcast differs from multicast | Use `join` + `MembershipKey` |
| Picking the first interface for production | May be a VPN/bridge/wrong route | Select interface from config |
| No need to handle `IOException` on `block` | API can fail due to native I/O | Propagate, log error, apply appropriate fallback |
| All demo outputs must be identical | NIC/OS/filters vary | Distinguish environment-dependent results |
| `drop`/`close` sends an application datagram to "unsubscribe" | Not an application data protocol | Actions may trigger control-plane messages |
| Disabling source filters requires restarting the whole JVM | You can coordinate memberships or app-level policy | Design fallback and resource lifecycle |

## 16. Exercises with Answers

### Exercise 1 — Three Actions

A receiver wants to pause source `S1` while continuing to receive source `S2` in the same group. Should it use `block`, `drop`, or `close`?

**Answer:** If the key is **ASM** and the OS supports source filtering, use `key.block(S1)`. `drop` cancels the group/interface membership, and `close` closes the entire socket.

### Exercise 2 — Source-Specific Key

A key has `sourceAddress()!=null`. Should you call `key.block(S2)` on it?

**Answer:** No. That is a source-specific key; `block` on it throws `IllegalStateException`. To maintain an allow-list of sources, use `join(group,iface,source)` itself and manage SSM keys.

### Exercise 3 — Valid Source Address

The group is IPv4 `239.255.42.231`, but the source passed to `block` is an IPv6 address. What happens?

**Answer:** `IllegalArgumentException`, because the source does not share the same IP address type as the group. The source must also be unicast, not a multicast address.

### Exercise 4 — Platform Capability

`key.block(S1)` throws `UnsupportedOperationException`. Can you check `supportedOptions()` to "enable" source filtering?

**Answer:** No. Source filtering is an OS/native multicast membership capability, not a socket option you can add to a `Set`. You need an acceptable fallback, suitable deployment environment, and optionally application-layer sender filtering.

### Exercise 5 — Calling `block` Twice

`key.block(S1)` succeeded, and you call `key.block(S1)` again. What is the result per the contract?

**Answer:** If `S1` is already blocked, the repeated `block` has no additional effect. It does not stack two filters requiring two unblocks.

### Exercise 6 — Calling `unblock` Twice

`key.block(S1)` then `key.unblock(S1)` succeeded. Then `unblock(S1)` is called again. What happens?

**Answer:** `IllegalStateException`, because `S1` is no longer blocked; this differs from repeated `block` behavior.

### Exercise 7 — Dropping One Group

A `DatagramChannel` joins two groups on the same NIC with keys A and B. Does calling `A.drop()` automatically invalidate B?

**Answer:** No. `drop` cancels membership A. B can remain valid as long as the channel stays open and no other lifecycle event occurs.

### Exercise 8 — Closing the Whole Channel

A `DatagramChannel` has two keys A and B. Once `channel.close()` returns, what is their state?

**Answer:** All channel memberships are cancelled; both A and B are invalid. To join again, a new channel must be opened.

### Exercise 9 — Rejoining

`key.drop()` then `channel.join(group,iface)` succeeds. Should you keep the old key to call `block`?

**Answer:** No. The old key is permanently invalid. You must use the **new key** returned by `join`.

### Exercise 10 — Packets After `block`

A source was just blocked, yet `receive()` still sees a packet from that source. Is the Java API definitely broken?

**Answer:** No. The packet may have been buffered before `block` took effect. Classify packets at the app boundary if strict policy is needed, and test source filtering in a real environment.

### Exercise 11 — Packets After `drop`

A group was just dropped, yet one more datagram for that group is read from the socket. Why?

**Answer:** The packet may already have been in the socket receive buffer. `drop` does not clear buffers or undo already-received packets.

### Exercise 12 — Comparing ASM and SSM

An application wants to receive only from source A and none of the others. Should it create ASM and block thousands of addresses, or SSM `join` A?

**Answer:** If the platform supports SSM, use `join(group, iface, A)` to create a source-specific key. ASM + block-list can only exclude known sources, not serve as an Internet-wide allow-list.

### Exercise 13 — Rejoining ASM

A valid ASM key already exists for group/interface, and code calls `join(group,iface)` again. Does it necessarily create a new independent registration?

**Answer:** No. Per contract, if already an ASM member for that group/interface, Java returns the key representing the existing membership. Both components must coordinate ownership before calling `drop`.

### Exercise 14 — Filter Is Not a Firewall

Can `key.block(source)` serve as the sole authentication barrier against malicious senders?

**Answer:** No. It is an OS-dependent address-based source filter, buffered packets can still reach the app, and source IPs can be spoofed in some environments. Sensitive data requires protocol-level authentication/encryption.

### Exercise 15 — NIC Supports Multicast

`nic.supportsMulticast()==true`, yet the receiver receives no packets. Does that prove the key is invalid?

**Answer:** No. Check bind/port, group, interface, firewall, IGMP/MLD, TTL/routing, sender, and network. `key.isValid()` reflects lifecycle, not end-to-end packet delivery.

### Exercise 16 — Clean Shutdown

An application uses a receiver thread blocked in `receive`; the owner calls `channel.close()` and immediately reports "all packets processed." What is wrong?

**Answer:** Closing the channel invalidates memberships, but does not guarantee downstream queues/workers have finished all tasks. Wait for the receiver and processing pipeline to terminate with a deadline and shutdown state.

### Exercise 17 — Demo Output Limits

A machine has no multicast-capable NIC and the program prints `SKIPPED_NO_MULTICAST_INTERFACE`. Can you report that real `block`/`unblock` was tested?

**Answer:** No. That is an **intentional skip**, avoiding false positives. A supporting environment is required to integration-test real keys; state logic can be unit tested separately.

### Exercise 18 — Source Mode

`key.sourceAddress()==null`, and the code treats that as "receiver has not joined the group." Is that right?

**Answer:** No. `null` means the key is **ASM (any-source)**. Check `key.isValid()` and join state to determine if membership is active.

### Exercise 19 — Source-Specific and ASM Conflict

A channel already joined ASM group G on interface I. Code then calls `join(G,I,sourceA)`. Is it guaranteed to succeed?

**Answer:** No. ASM and SSM on the same group/interface pair can conflict and throw `IllegalStateException`. Choose one mode or drop the old configuration before rejoining per policy.

### Exercise 20 — Choosing the Right Operation

You want to leave one group while keeping the channel open for unicast and other groups. What should you call?

**Answer:** `key.drop()` for that membership. Do not call `channel.close()`, whose scope is broader than required.

## 17. Implementation and Testing Checklist

- [ ] Clearly decide whether the receiver uses **ASM** or **SSM**.
- [ ] Use `DatagramChannel` and `MulticastChannel.join` to get a real membership key.
- [ ] Choose the matching IPv4/IPv6 family for group and source.
- [ ] Select an active `NetworkInterface` that supports multicast and matches the route.
- [ ] Bind to the desired wildcard/port, configuring reuse before bind when needed.
- [ ] Understand `MembershipKey.sourceAddress()==null` means ASM, not unjoined.
- [ ] Use `block(source)` only on valid ASM keys when supported by the OS.
- [ ] Use only **unicast sources of the same family** as the multicast group.
- [ ] Catch `IllegalArgumentException`, `IllegalStateException`, `UnsupportedOperationException`, and `IOException` distinctly on `block`.
- [ ] Understand repeated `block` on the same source is a no-op, whereas `unblock` when not blocked throws `IllegalStateException`.
- [ ] Do not use `supportedOptions` as proof of source filtering.
- [ ] Do not assume `block`/`drop` immediately discards already-buffered datagrams.
- [ ] Use `drop` to leave one membership without closing other memberships.
- [ ] Use `close` to stop the entire socket and invalidate all keys.
- [ ] Never use an invalid key after `drop`/`close`; rejoin to get a new key.
- [ ] Separate desired source policy from transient `MembershipKey` state and reapply after restart.
- [ ] Control ownership and contention when multiple threads handle memberships/receive.
- [ ] If an allow-list of a few sources is needed, consider SSM `join` per source when OS supports it.
- [ ] Do not turn OS filtering into the sole security mechanism.
- [ ] Run integration tests on authorized NICs/groups/networks; never send packets onto unauthorized networks.
- [ ] If no supporting NIC exists, tests may SKIP rather than reporting a fake PASS.
- [ ] Test `join`, source filter supported/unsupported, `block`/`unblock`, duplicate `unblock`, `drop`/idempotence, rejoin, and `close`.
- [ ] Test packet buffering separately with controlled sender/receiver if required by business logic.
- [ ] Close the channel with `try-with-resources` and await worker/task shutdown when needed.
- [ ] Understand core Java 7 APIs remain current; complete examples use JDK 17+.

## 18. Official Java Documentation

- [Java SE 17 — MulticastChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/MulticastChannel.html): ASM/SSM `join`, OS limits, network interface requirements, and `close`.
- [Java SE 17 — MembershipKey](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/MembershipKey.html): `block`, `unblock`, `drop`, `sourceAddress`, `isValid`, and the buffered-datagram caveat.
- [Java SE 17 — DatagramChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/DatagramChannel.html): UDP receive/send, bind, protocol family, and lifecycle.
- [Java SE 17 — NetworkInterface](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/NetworkInterface.html): checking NIC state, multicast support, and IP addresses.
- [Java SE 17 — StandardSocketOptions](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/StandardSocketOptions.html): `SO_REUSEADDR`, `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, and related socket options.

## 19. Summary

In Java NIO.2, the trio **`MembershipKey.block(source)`**, **`MembershipKey.drop()`**, and **`DatagramChannel.close()`** addresses **three distinct scopes**: excluding one sender from an ASM membership (if supported by the OS), canceling a single membership, and closing the entire socket along with all memberships.

`unblock(source)` only removes a blocked state on a still-valid key; it **does not** revive a key after `drop`/`close`. When you only want to receive from a specific source, the **source-specific multicast** model via `join(group,interface,source)` is better suited than maintaining a source block-list on ASM, if supported by the platform.

For code to work reliably in practice, choose the right protocol family/interface and bind properly; distinguish key state from the network's packet delivery capability; handle OS-dependent exceptions; never assume already-buffered datagrams vanish right after `block`/`drop`; and keep clear lifecycle ownership for the channel and receiver workers. **All of this knowledge originates from Java 7 and still applies in modern Java**, without needing obsolete multicast APIs.