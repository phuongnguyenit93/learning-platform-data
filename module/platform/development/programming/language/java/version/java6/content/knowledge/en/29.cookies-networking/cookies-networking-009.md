# Cookies and Networking: Testing Multiple NICs, Missing Addresses, and Unsupported Platforms

## Learning Objectives

A Java application should never assume the host always has exactly one network card, one IPv4 address, one MAC address, or a ready Internet path. A single system can have **Ethernet, Wi-Fi, VPNs, tunnels, loopback, virtual adapters, and multiple IPv4/IPv6 addresses**. A card can be UP without an IP yet, have only link-local addresses, be disabled, be unplugged, or the OS/container may withhold full information.

Current Java provides **`java.net.NetworkInterface`**, `InetAddress`, `Inet4Address`, `Inet6Address`, and `InterfaceAddress` to query these details. Still, remember: **discovering network interfaces is not equivalent to verifying connectivity to a remote service**, and **the IP address seen by the application is not necessarily the source IP the OS picks for every destination**.

This lesson focuses on the three scenario groups in the title: **multiple NICs**, **missing addresses**, and **unsupported/unreadable platforms**. After completing it, you will be able to:

1. Enumerate interfaces via **`NetworkInterface.networkInterfaces()`** (Stream, Java 9+) or `getNetworkInterfaces()` (Enumeration).
2. Distinguish UP/DOWN interfaces, loopback, virtual subinterfaces, point-to-point, multicast, and **zero/multiple assigned IP addresses**.
3. Handle `getHardwareAddress()` returning **null** and `getInterfaceAddresses().getBroadcast()` returning **null**.
4. Never pick the first interface in the list when multiple candidates exist; design an **explicit preferred-name policy** or return **AMBIGUOUS**.
5. Distinguish **NO_INTERFACES**, **NO_ELIGIBLE_IPV4**, **INTERFACE_NOT_FOUND**, **DISCOVERY_ERROR**, and **UNSUPPORTED**.
6. Understand IPv4 link-local `169.254/16`, IPv6 link-local `fe80::/10`, IPv6 scope IDs, and **IPv6-only** setups.
7. Handle `SocketException`/`SecurityException` without jumping to “unsupported” or silently falling back to loopback.
8. Separate **OS discovery** from **pure selection logic** via an injectable interface so unit tests need no real hardware.
9. Run a **standalone Java 17+ program** covering 16 deterministic cases plus an optional real-NIC check via `--live`.
10. Design unit/integration/CI tests across Windows, macOS, Linux, VMs, containers, VPNs, and headless environments.
11. Distinguish inventory from OS routing, bind, connect, DNS, and TLS; understand races when NIC state changes after discovery.
12. Manage logging and device privacy: never expose IPs/MACs or fall back unsafely when an internal network is mandatory.

**Currency:** Examples use `NetworkInterface.networkInterfaces()` (Java 9+), `record`, and `Stream.toList()` (in Java 17). Compiled and run successfully on **OpenJDK 24.0.2 using `javac --release 17`**, verifying 16 deterministic output lines and a live probe. No deprecated APIs or OS-hardcoded tricks are used.

---

## 1. Understanding the Three Layers: Interface, IP, and Route

~~~text
               Multi-homed Java Machine
                        │
           ┌────────────┼───────────────┐
           │            │               │
        Ethernet       Wi-Fi           VPN
         [eth0]       [wlan0]         [tun0]
           │            │               │
        IPv4 A         IPv4 B       IPv4/IPv6 C
           │            │               │
           └────────────┴───────────────┘
                        │
             OS routing + policies
                        │
                Destination server
~~~

- **Interface:** a network adapter modeled by the OS/JVM; may be physical or virtual.
- **Address:** an IPv4/IPv6 address bound to an interface; an interface can have **0, 1, or many IPs**.
- **Route:** the OS decision for the path to a destination. There is no `NetworkInterface.getDefaultInternetInterface()` guaranteed to be right for all destinations.

For example, `eth0` and `wlan0` may both be UP with IPv4 addresses. The OS may choose Wi-Fi for the Internet, VPN for corporate networks, or Ethernet for another destination. Reading the card list and `isUp()` alone cannot determine the final route.

### 1.1. Valid vs. Invalid Conclusions

| Observation | Valid Conclusion | Invalid Conclusion |
| --- | --- | --- |
| Interface exists | JVM observed an adapter in the snapshot | Internet is working |
| `isUp()==true` | OS reports interface is up | Default route, DNS, TCP/TLS work |
| `inetAddresses().isEmpty()` | No IP in this snapshot | Machine permanently has no network |
| IPv6 only | No IPv4 in this snapshot | Machine cannot connect at all |
| `getHardwareAddress()==null` | MAC is absent or inaccessible | Adapter does not exist |
| Multiple IPv4s | Multiple local candidates exist | The first element is best |
| Has IPv6 `fe80::...` | Has an IPv6 link-local address | Usable on the public Internet |
| `SocketException` when listing | Discovery failed | Platform definitely unsupported |
| `isVirtual()==true` | Virtual subinterface per API | Every virtual network is unusable |
| `getIndex()==7` | OS currently reports index 7 | Index 7 is a permanent identity |

---

## 2. Currently Supported `NetworkInterface` APIs

### 2.1. Iterating Interfaces

~~~java
import java.net.NetworkInterface;
import java.net.SocketException;

// Illustrative snippet inside a method handling SocketException.
for (NetworkInterface nic : NetworkInterface.networkInterfaces().toList()) {
    System.out.println(nic.getName());
}
~~~

**`NetworkInterface.networkInterfaces()`** is the Java Stream API added in Java 9; **`getNetworkInterfaces()`** remains supported via `Enumeration`. In Java SE 26, `networkInterfaces()` can **throw `SocketException`** on OS I/O errors or if the platform has no configured network interface. Never assume `eth0` exists, and never swallow the error by returning `List.of()`.

~~~java
// Illustrative snippet with the same idea, using Enumeration:
java.util.Enumeration<NetworkInterface> entries =
        NetworkInterface.getNetworkInterfaces();
while (entries.hasMoreElements()) {
    NetworkInterface nic = entries.nextElement();
    // Process interface.
}
~~~

**Both forms are current**; choose whichever fits the codebase. Never rely on enumeration order as a priority ranking.

### 2.2. Properties and Potential Errors

| API | Meaning | Notes |
| --- | --- | --- |
| `getName()` | OS-supplied interface name | Non-portable / unstable |
| `getDisplayName()` | Display name | Can be null |
| `getIndex()` | OS index | -1 if unknown, can change |
| `isUp()` | OS reports UP | Can throw `SocketException` |
| `isLoopback()` | Whether loopback interface | Can throw `SocketException` |
| `isVirtual()` | Virtual subinterface per API | Does not cover all virtual VPNs/NICs |
| `isPointToPoint()` | Point-to-point interface | Can throw `SocketException` |
| `supportsMulticast()` | Supports multicast | Does not prove join succeeds |
| `getMTU()` | Interface MTU | Not path MTU to every remote |
| `getHardwareAddress()` | Hardware/MAC address | Can be null or `SocketException` |
| `inetAddresses()` | Stream of assigned `InetAddress` | May be empty |
| `getInterfaceAddresses()` | IPs with prefix and broadcast | List may be empty; broadcast null |
| `getParent()/subInterfaces()` | Child interface relationships | OS-dependent |

Every property can reflect a **snapshot at retrieval time**. Java SE 26 notes that interface configuration can change after the object is created. With DHCP renewal, VPN connect/disconnect, or hotplug, **re-discover** when fresh state is required.

### 2.3. Lookup by Name/Index/IP

~~~java
// Illustrative snippet; name/index here apply only when they actually exist.
NetworkInterface byName = NetworkInterface.getByName("eth0");
NetworkInterface byIndex = NetworkInterface.getByIndex(2);
NetworkInterface byIp = NetworkInterface.getByInetAddress(
        java.net.InetAddress.getByAddress(new byte[]{127, 0, 0, 1}));
~~~

- `getByName()` returns **null** if not found; `"eth0"` does not exist on all OSes.
- `getByIndex()` returns null if the index does not exist; **negative index throws `IllegalArgumentException`**.
- `getByInetAddress()` returns null when the IP is not found; if multiple interfaces share that address, **no specific interface is guaranteed**.
- Never treat name/index/MAC as a permanent device identity across restarts without re-validating.

### 2.4. `getInterfaceAddresses()` Holds Prefix and Broadcast

~~~java
// Illustrative snippet: nic is already available in the method.
for (java.net.InterfaceAddress info : nic.getInterfaceAddresses()) {
    java.net.InetAddress ip = info.getAddress();
    short prefix = info.getNetworkPrefixLength();
    java.net.InetAddress broadcast = info.getBroadcast();
    if (broadcast != null) {
        // Only certain IPv4 networks have broadcast.
    }
}
~~~

**IPv6 has no broadcast address**; even IPv4 on point-to-point interfaces can return null broadcast. Prefix/broadcast do not replace the OS routing table or “default gateway”.

---

## 3. Handling Machines with Multiple NICs and Multiple Addresses

### 3.1. Why Is `findFirst()` Error-Prone?

~~~java
// COUNTEREXAMPLE: not a policy for choosing a "primary" interface.
NetworkInterface chosen = NetworkInterface.networkInterfaces()
        .findFirst()
        .orElseThrow();
~~~

Enumeration order can vary by machine, OS, container network namespace, VPN, JVM version, and hotplugging. The first element can even be **loopback**, a DOWN interface, or one with no IP. Even `isUp()==true` **does not prove Internet connectivity**.

### 3.2. Proper Selection Policy Depends on Purpose

- **Diagnostic inventory:** return **all** interfaces/addresses with their status rather than picking one card.
- **App requiring a VPN:** require an explicit interface/policy and **fail closed** when the VPN cannot be verified.
- **Auto-discovering a unique local IPv4:** select only if **after filtering exactly one candidate remains**.
- **Normal TCP/HTTP applications:** often do not need manual NIC selection; let **OS routing** pick the local address per destination.
- **Multicast:** interface choice also depends on multicast capability, group scope, and socket behavior.
- **Listener bind:** configure loopback/wildcard/specific local address per security exposure, never picking by first MAC.

If **two** interfaces pass filtering, return **AMBIGUOUS** instead of picking arbitrarily. Even one interface with two IPv4 addresses can produce two candidates.

### 3.3. `isVirtual` Is Not an Absolute Exclusion Flag

A virtual subinterface can be the right network path for an application. Meanwhile, some VPN/VM adapters are not marked “virtual” in the exact way an application expects from OS/JDK flags. Therefore, **do not blindly reject all `isVirtual()==true`** without an explicit policy.

### 3.4. Do Not Rank by MAC Presence

MAC can be null because an interface lacks a hardware address, lacks permissions, or is a tunnel. A NIC without a MAC can still hold an IP and be a valid candidate. MACs can also be randomized/spoofed and are not an absolute device identity.

---

## 4. Missing IPv4 Addresses and IPv6-Only Environments

### 4.1. An Interface May Have No Addresses

An interface that is UP yet still awaiting a DHCP lease, unconfigured, or a freshly created tunnel can have an empty `inetAddresses()` stream.

~~~java
// Illustrative snippet.
boolean hasAnyIp = nic.inetAddresses().findAny().isPresent();
if (!hasAnyIp) {
    // No IP address in this snapshot.
}
~~~

Never call `.findFirst().get()` on a potentially empty stream/collection. Never use `0.0.0.0` as a “real machine address”; it means **wildcard/unspecified** in socket contexts.

### 4.2. IPv6-Only Can Still Have Network Access

~~~java
// Illustrative address classification snippet.
if (ip instanceof java.net.Inet4Address) {
    // IPv4.
} else if (ip instanceof java.net.Inet6Address) {
    // IPv6, may need scope ID if link-local.
}
~~~

If policy requires **IPv4**, an IPv6-only NIC should yield **NO_ELIGIBLE_IPV4**, never “the machine has no network”. For IPv6-capable services, design an explicit IPv6 selector honoring domain, multicast, link-local, and global scope rules.

### 4.3. IPv4 Link-Local `169.254/16`

`InetAddress.isLinkLocalAddress()` identifies link-local addresses such as `169.254.x.x`. These are scoped to the local link and are **not a default choice for advertising Internet-accessible services**. However, for devices on the same local link, an application might intentionally want link-local; there is no single universal filter for every case.

### 4.4. IPv6 Link-Local and Scope IDs

IPv6 `fe80::/10` is link-local and may need a zone/scope ID to disambiguate the interface:

~~~text
fe80::1%7       (numeric scope 7)
fe80::1%eth0    (interface name scope)
~~~

Java supports `Inet6Address.getScopeId()` and `getScopedInterface()`. The example in this lesson constructs a synthetic `fe80::1%7` from bytes; **scope 7 does not need to exist in the OS to build the object**, and is not a usable destination without a matching interface.

~~~java
// Illustrative snippet opening no connection.
byte[] raw = new byte[16];
raw[0] = (byte) 0xfe;
raw[1] = (byte) 0x80;
raw[15] = 1;
java.net.Inet6Address sample =
        java.net.Inet6Address.getByAddress(null, raw, 7);
System.out.println(sample.isLinkLocalAddress()); // true
System.out.println(sample.getScopeId());         // 7
~~~

---

## 5. Unsupported Platforms, Permission Errors, and SocketException

### 5.1. Do Not Infer a Single Root Cause from One Exception

Per Java SE 26, `NetworkInterface.networkInterfaces()` can throw `SocketException` due to **an I/O error or the platform lacking at least one configured interface**. Real causes include restricted network namespaces, transient OS errors, missing interfaces, hotplugging, native API failures, or permission problems.

**From `SocketException` alone, you cannot conclude “the OS does not support this feature”.** Use a general status like **DISCOVERY_ERROR**, preserve the exception cause in controlled logs, and retry only when appropriate.

~~~java
// Illustrative boundary snippet.
try {
    var observed = NetworkInterface.networkInterfaces().toList();
} catch (SocketException failure) {
    // Fail closed or report unavailable; retain cause for diagnostics.
}
~~~

### 5.2. `UnsupportedOperationException` Has Meaning Only Within Your Abstraction

An optional platform-specific adapter built by the application itself can intentionally `throw new UnsupportedOperationException("not supported")`; then status **UNSUPPORTED** has clear meaning in that adapter's contract. **Never assume the standard `NetworkInterface` API will always throw this exception when unsupported.** For standard discovery, `SocketException` remains the case to handle.

### 5.3. Distinguishing No Interfaces from Discovery Failure

~~~text
NO_INTERFACES:
    Fake source returns List.of() or custom provider reports empty.

NO_ELIGIBLE_IPV4:
    Inventory exists, but no IPv4 satisfies the policy.

DISCOVERY_ERROR:
    OS/protected operation throws SocketException/SecurityException.

UNSUPPORTED:
    A specific optional adapter explicitly reports the feature is unsupported.
~~~

In the JDK API, when there are no configured interfaces, discovery **can throw `SocketException` rather than returning an empty list**. `NO_INTERFACES` in unit tests represents a simulated edge case of the abstraction, not a guarantee that every runtime behaves that way.

### 5.4. Never Turn Failures into a Loopback Fallback

An application required to route over a corporate VPN will **leak data** if failing to find the VPN silently falls back to public Wi-Fi. Security-sensitive operations must **fail closed**, never substituting `127.0.0.1` or an arbitrary NIC for a missing address.

### 5.5. Bounded Retries

If a card is awaiting a DHCP lease or VPN reconnect, retry with bounded backoff. On each retry, **fetch a fresh `NetworkInterface` snapshot**, rather than reusing stale objects indefinitely. Enforce an overall timeout and cancellation; never sleep indefinitely on an HTTP request thread.

---

## 6. Structuring Code for Testability

`NetworkInterface` is a **final class**, awkward to mock directly. Instead, map OS data into an internal DTO **`Adapter`**, then unit test selection logic against fake snapshots.

~~~text
Production                    Unit tests
NetworkInterface              Fake List<Adapter>
       │                           │
       ▼                           ▼
    readSystem()             () -> fakeList
       │                           │
       └──────────┬────────────────┘
                  ▼
           AdapterSource
                  ▼
       choose(adapters, preferredName)
           pure selection
                  ▼
    SELECTED / AMBIGUOUS / NO_ELIGIBLE_IPV4 /
    INTERFACE_NOT_FOUND / DISCOVERY_ERROR / UNSUPPORTED
~~~

This pattern keeps CI green even without Wi-Fi or network access; no real NIC creation/removal is required. Only optional integration tests call the OS `NetworkInterface`.

**An `Adapter` record is purely a snapshot:** it does not represent a DNS resolver, OS route, durable MAC identity, socket connection, or a still-live network. Using `List.copyOf` freezes the address list per record and keeps unit tests stable.

---

## 7. Complete Java 17+ Program: 16 Scenarios and Live Probe

Save the code below as **`NetworkInterfaceEdgeCasesDemo.java`**. No Maven, Gradle, or external dependencies are needed. The program opens no network connections to fake IPs; the **`192.0.2.0/24`** and **`198.51.100.0/24`** blocks are reserved for documentation per RFC 5737.

### 7.1. Source: `NetworkInterfaceEdgeCasesDemo.java`

~~~java
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.SocketException;
import java.net.UnknownHostException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class NetworkInterfaceEdgeCasesDemo {
    enum Status {
        SELECTED, AMBIGUOUS, NO_INTERFACES, NO_ELIGIBLE_IPV4,
        INTERFACE_NOT_FOUND, DISCOVERY_ERROR, UNSUPPORTED
    }

    record Adapter(String name, int index, boolean up, boolean loopback,
                   boolean virtual, boolean macAvailable,
                   List<InetAddress> addresses) {
        Adapter {
            addresses = List.copyOf(addresses);
        }
    }

    record Decision(Status status, String detail) {
        @Override public String toString() {
            return status + (detail.isEmpty() ? "" : ":" + detail);
        }
    }

    @FunctionalInterface
    interface AdapterSource {
        List<Adapter> load() throws SocketException;
    }

    static InetAddress ipv4(int a, int b, int c, int d)
            throws UnknownHostException {
        return InetAddress.getByAddress(
                new byte[] {(byte) a, (byte) b, (byte) c, (byte) d});
    }

    static Inet6Address ipv6LinkLocal(int scope) throws UnknownHostException {
        byte[] raw = new byte[16];
        raw[0] = (byte) 0xfe;
        raw[1] = (byte) 0x80;
        raw[15] = 1;
        return Inet6Address.getByAddress(null, raw, scope);
    }

    static boolean eligibleIpv4(InetAddress ip) {
        return ip instanceof Inet4Address
                && !ip.isAnyLocalAddress()
                && !ip.isLoopbackAddress()
                && !ip.isLinkLocalAddress()
                && !ip.isMulticastAddress();
    }

    static Decision choose(List<Adapter> all, String requestedName) {
        if (all == null || all.isEmpty())
            return new Decision(Status.NO_INTERFACES, "");

        List<Adapter> relevant = all;
        if (requestedName != null && !requestedName.isBlank()) {
            relevant = all.stream()
                    .filter(a -> requestedName.equals(a.name()))
                    .toList();
            if (relevant.isEmpty())
                return new Decision(Status.INTERFACE_NOT_FOUND, "");
        }

        record Match(String name, Inet4Address address) {}
        List<Match> matches = new ArrayList<>();
        for (Adapter adapter : relevant) {
            if (!adapter.up() || adapter.loopback()) continue;
            // isVirtual is NOT a reliable proxy for "bad" network access.
            for (InetAddress ip : adapter.addresses()) {
                if (eligibleIpv4(ip)) {
                    matches.add(new Match(adapter.name(), (Inet4Address) ip));
                }
            }
        }
        if (matches.isEmpty())
            return new Decision(Status.NO_ELIGIBLE_IPV4, "");
        if (matches.size() != 1)
            return new Decision(Status.AMBIGUOUS, "");

        Match one = matches.get(0);
        return new Decision(Status.SELECTED,
                one.name() + "@" + one.address().getHostAddress());
    }

    static Decision safelyChoose(AdapterSource source, String requestedName) {
        try {
            return choose(source.load(), requestedName);
        } catch (UnsupportedOperationException unsupported) {
            return new Decision(Status.UNSUPPORTED, "");
        } catch (SocketException | SecurityException unavailable) {
            // SocketException also covers no configured NIC on some platforms.
            // It does not prove one specific cause.
            return new Decision(Status.DISCOVERY_ERROR, "");
        }
    }

    static List<Adapter> readSystem() throws SocketException {
        List<Adapter> result = new ArrayList<>();
        for (NetworkInterface networkInterface :
                NetworkInterface.networkInterfaces().toList()) {
            try {
                result.add(new Adapter(
                        networkInterface.getName(),
                        networkInterface.getIndex(),
                        networkInterface.isUp(),
                        networkInterface.isLoopback(),
                        networkInterface.isVirtual(),
                        networkInterface.getHardwareAddress() != null,
                        networkInterface.inetAddresses().toList()));
            } catch (SocketException | SecurityException failure) {
                SocketException wrapped = new SocketException(
                        "Cannot inspect all network adapters");
                wrapped.initCause(failure);
                throw wrapped; // Fail closed: no partial silent selection.
            }
        }
        return List.copyOf(result);
    }

    static Adapter fake(String name, boolean up, boolean loopback,
                        boolean virtual, boolean macAvailable,
                        InetAddress... addresses) {
        return new Adapter(name, 1, up, loopback, virtual, macAvailable,
                List.of(addresses));
    }

    public static void main(String[] args) throws Exception {
        Adapter cable = fake("eth0", true, false, false, false,
                ipv4(192, 0, 2, 10));
        Adapter wifi = fake("wlan0", true, false, false, true,
                ipv4(192, 0, 2, 20));
        List<Adapter> two = List.of(cable, wifi);
        System.out.println("twoInterfaces=" + choose(two, null));
        System.out.println("preferWifi=" + choose(two, "wlan0"));
        System.out.println("preferMissing=" + choose(two, "not-here"));
        System.out.println("emptyInventory=" + choose(List.of(), null));
        System.out.println("noAddresses=" + choose(
                List.of(fake("eth0", true, false, false, false)), null));
        System.out.println("ipv6Only=" + choose(List.of(
                fake("eth0", true, false, false, false, ipv6LinkLocal(7))), null));
        System.out.println("downOnly=" + choose(List.of(
                fake("eth0", false, false, false, true,
                        ipv4(192, 0, 2, 10))), null));
        System.out.println("loopbackOnly=" + choose(List.of(
                fake("lo", true, true, false, false,
                        ipv4(127, 0, 0, 1))), null));
        System.out.println("ipv4LinkLocal=" + choose(List.of(
                fake("eth0", true, false, false, false,
                        ipv4(169, 254, 1, 2))), null));
        System.out.println("noMacStillSelectable=" +
                choose(List.of(cable), null));
        System.out.println("virtualAllowedByPolicy=" + choose(List.of(
                fake("vlan1", true, false, true, false,
                        ipv4(198, 51, 100, 9))), null));
        System.out.println("unsupportedProvider=" + safelyChoose(
                () -> { throw new UnsupportedOperationException("unsupported"); },
                null));
        System.out.println("socketError=" + safelyChoose(
                () -> { throw new SocketException("no interface"); }, null));
        System.out.println("securityError=" + safelyChoose(
                () -> { throw new SecurityException("not permitted"); }, null));
        Inet6Address scoped = ipv6LinkLocal(7);
        System.out.println("linkLocalIpv6=" + scoped.isLinkLocalAddress());
        System.out.println("ipv6ScopeId=" + scoped.getScopeId());

        // Optional real inventory smoke test. No MAC/IP details are printed.
        if (args.length > 0 && "--live".equals(args[0])) {
            String preferred = args.length > 1 ? args[1] : null;
            Decision live = safelyChoose(
                    NetworkInterfaceEdgeCasesDemo::readSystem, preferred);
            System.out.println("liveStatus=" + live.status());
        }
    }
}
~~~

### 7.2. Compiling and Running

~~~bash
javac -encoding UTF-8 --release 17 NetworkInterfaceEdgeCasesDemo.java
java NetworkInterfaceEdgeCasesDemo
~~~

To test the **real** network inventory (without printing IPs/MACs):

~~~bash
java NetworkInterfaceEdgeCasesDemo --live
~~~

To test selection by an operator-specified NIC name (replace with a real name on your machine):

~~~bash
java NetworkInterfaceEdgeCasesDemo --live eth0
~~~

`--live` results vary by OS, JDK, permissions, NICs, VPN, and runtime network namespace. Windows/macOS machines are not expected to have `eth0`. The live check is purely a **smoke test**, not a unit test with a fixed status.

### 7.3. Verified Stdout (16 Lines)

~~~text
twoInterfaces=AMBIGUOUS
preferWifi=SELECTED:wlan0@192.0.2.20
preferMissing=INTERFACE_NOT_FOUND
emptyInventory=NO_INTERFACES
noAddresses=NO_ELIGIBLE_IPV4
ipv6Only=NO_ELIGIBLE_IPV4
downOnly=NO_ELIGIBLE_IPV4
loopbackOnly=NO_ELIGIBLE_IPV4
ipv4LinkLocal=NO_ELIGIBLE_IPV4
noMacStillSelectable=SELECTED:eth0@192.0.2.10
virtualAllowedByPolicy=SELECTED:vlan1@198.51.100.9
unsupportedProvider=UNSUPPORTED
socketError=DISCOVERY_ERROR
securityError=DISCOVERY_ERROR
linkLocalIpv6=true
ipv6ScopeId=7
~~~

**Actual test run:** Compiled using `javac --release 17` on OpenJDK 24.0.2, executed, and verified **all 16 lines above verbatim**. Running `--live` also succeeded; the trailing `liveStatus` line was checked to be a valid enum value, **never hardcoded**.

An example live value you might see (not expected on every machine):

~~~text
liveStatus=AMBIGUOUS
~~~

Sample addresses come from documentation IP ranges; the code opens no connections to them, constructing `InetAddress` objects purely from bytes.

### 7.4. Interpreting Each Case

| Output | Meaning |
| --- | --- |
| `twoInterfaces=AMBIGUOUS` | Fake Ethernet and Wi-Fi both have eligible IPv4s; does not pick arbitrarily |
| `preferWifi=SELECTED...` | Explicit name picks Wi-Fi; exactly one IPv4 remains |
| `preferMissing=INTERFACE_NOT_FOUND` | Configured name does not exist |
| `emptyInventory=NO_INTERFACES` | Empty fake source, no crash |
| `noAddresses=NO_ELIGIBLE_IPV4` | NIC exists yet has no IP assigned |
| `ipv6Only=NO_ELIGIBLE_IPV4` | NIC has IPv6, yet this selector requires IPv4 |
| `downOnly=NO_ELIGIBLE_IPV4` | NIC has an IP yet OS reports DOWN |
| `loopbackOnly=NO_ELIGIBLE_IPV4` | `127.0.0.1` IPv4 does not pass the rule |
| `ipv4LinkLocal=NO_ELIGIBLE_IPV4` | `169.254.x.x` IPv4 excluded by example policy |
| `noMacStillSelectable=SELECTED...` | MAC is optional, not a selection condition |
| `virtualAllowedByPolicy=SELECTED...` | Virtual subinterface is not automatically excluded |
| `unsupportedProvider=UNSUPPORTED` | Fake provider explicitly signals unsupported |
| `socketError=DISCOVERY_ERROR` | `SocketException` alone does not prove platform unsupported |
| `securityError=DISCOVERY_ERROR` | Access to info not permitted |
| `linkLocalIpv6=true` | Synthetic `fe80` is IPv6 link-local |
| `ipv6ScopeId=7` | Synthetic scope ID 7, requiring no real interface 7 |

**Note on `NO_INTERFACES`:** Here the fake source returns an empty list. Standard `NetworkInterface.networkInterfaces()` in the JDK can throw `SocketException` when no interfaces are configured. Therefore, do not write integration tests forcing both to behave identically.

### 7.5. Sample Code Limitations

- The selector covers only **local IPv4 inventory** per explicit rules; it does not choose OS routes.
- `macAvailable` is observational metadata, not a condition.
- `isVirtual` by itself is not a reason to reject an interface.
- Does not test DNS, routes, Internet, or remote services.
- Has no global IPv6 selector; `ipv6Only` yields a status.
- A single NIC with multiple IPv4s will also produce `AMBIGUOUS`.
- Does not guarantee the source snapshot stays fresh when the app binds/connects.
- `Adapter` records use `List.copyOf` and have no durable device identity.
- `readSystem()` fails closed if any NIC fails to read required fields; a diagnostic-only app might choose to return partial data with warnings instead of rejecting everything.
- `main` never prints real device raw IPs/MACs; only synthetic test IPs are shown.
- `Status.UNSUPPORTED` is the contract of the fake/optional provider, not an exception promised by every OS.

---

## 8. Production: Snapshot Refresh, Per-Interface Errors, and Safe Selection

### 8.1. Network Configuration Changes During the JVM Lifetime

~~~text
T0: app sees VPN UP, local IP A
T1: user disconnects VPN
T2: DHCP/VPN reconnect assigns IP B
T3: app still holds snapshot IP A
T4: bind/connect on IP A fails
~~~

`NetworkInterface` is designed as a snapshot. When fresh data is needed, re-lookup via `getByName`, `getByIndex`, or full enumeration. **Never cache indefinitely** expecting properties to auto-update when the OS changes routes/IPs.

Furthermore, even right after fetching a fresh snapshot, a race can still occur before binding. When creating sockets or connecting remotely, handle `BindException`, `ConnectException`, `NoRouteToHostException`, `SocketTimeoutException`, and other I/O errors in context.

### 8.2. Interface-Level Errors: Fail Closed or Partial?

If `getHardwareAddress()` on one adapter throws `SocketException`, yet the app only needs IPv4 addresses for UI display, it can record **MAC unavailable** and continue with the IPs (after handling genuine errors).

Conversely, if an application requires a **complete and consistent** inventory for a security decision, proceeding with partial data can be dangerous. `readSystem()` in the demo chooses to **fail closed**, translating to `DISCOVERY_ERROR`. That is a **policy choice**; `NetworkInterface` does not force every app to abort when one getter fails.

### 8.3. Do Not Mask Exceptions with an Empty List

~~~java
// COUNTEREXAMPLE: do not do this if callers need to know the cause.
List<NetworkInterface> readInterfaces() {
    try {
        return NetworkInterface.networkInterfaces().toList();
    } catch (SocketException ignored) {
        return List.of(); // Hides that discovery failed.
    }
}
~~~

If an API should return a result instead of throwing, design a **sealed result type / enum status with error metadata**, never conflating “genuinely no NICs” with “inaccessible” or “unsupported provider”.

### 8.4. Do Not Catch All `RuntimeException`

A `NullPointerException`, `ClassCastException`, or other programming bug does not mean “platform unsupported”. Catch only **the specific exceptions defined by your abstraction**. The demo catches `UnsupportedOperationException` from the optional source and `SocketException`/`SecurityException` at the discovery boundary—never every `RuntimeException`.

### 8.5. Logging and Privacy

Interface names, IPs, MAC addresses, VPN identifiers, and network topology can be sensitive internal/device data. In public APIs and CI logs, prefer logging:

~~~text
event=network_discovery_failed
status=DISCOVERY_ERROR
requestedInterface=<redacted>
correlationId=<redacted>
~~~

This is an illustrative log sample, not demo stdout. Record NIC/IP/MAC identities only when genuinely needed under an approved security/retention policy. Never “run the whole app as admin/root” just to read a MAC when the use case only needs an IP.

---

## 9. Multi-Interface Networks and Real Connectivity Requirements

### 9.1. `NetworkInterface` Does Not Replace Connectivity Testing

An UP interface with an IPv4 address does not guarantee:

- A default route exists.
- DNS resolves the target hostname.
- Firewalls allow TCP/UDP.
- The destination server is running.
- TLS certificates/hostnames are valid.
- No captive portal/proxy interferes.
- VPN split-tunneling routes to the target subnet.

When evaluating service connectivity, use an **authorized test target**, timeouts, and the real protocol (TCP/TLS/HTTP). Avoid using `InetAddress.isReachable()` as sufficient proof that an HTTP service works; it can depend on ICMP, firewalls, and OS privileges.

### 9.2. Binding a Listening Address Differs from Choosing an Egress Interface

~~~java
// Illustrative loopback server snippet in Java 17+.
try (java.net.ServerSocket server =
        new java.net.ServerSocket(
                0, 50, java.net.InetAddress.getLoopbackAddress())) {
    int port = server.getLocalPort();
    // Local-only listener; remote machines cannot connect directly.
}
~~~

Binding `0.0.0.0` or `::` lets the program listen across multiple local interfaces per OS policy. This **increases exposure**, requiring network/firewall/TLS/auth controls. Do not assume wildcard means “primary NIC”.

### 9.3. Routing Depends on Destination

A machine might route:

~~~text
Destination corporate.internal → VPN
Destination public.example     → Ethernet/Wi-Fi
Destination metadata.local     → blocked by network policy
~~~

OS routing and source-address selection determine the interface for each destination. If an app selects a NIC from inventory to reach a user-supplied URL, it still needs **destination allowlists, SSRF protection, and HTTPS/hostname verification**, not just card selection.

### 9.4. Never Default to Falling Back to Public Networks

For an application required to use a VPN, if the VPN is absent or lacks an IP, **never silently fall back to Ethernet/Wi-Fi**. Proper handling is rejecting the operation, reporting status clearly to the operator, and retrying when policy permits.

---

## 10. Cross-Platform Test Matrix

### 10.1. Offline Unit Tests

| Case | Fake Input | Result |
| --- | --- | --- |
| Multiple UP cards | `eth0`+`wlan0` with IPv4 | `AMBIGUOUS` |
| Valid preferred name | `wlan0` | `SELECTED` |
| Missing preferred name | `not-here` | `INTERFACE_NOT_FOUND` |
| Empty list | `List.of()` | `NO_INTERFACES` |
| Card with no IP | empty addresses | `NO_ELIGIBLE_IPV4` |
| IPv6 only | `fe80::1%7` | `NO_ELIGIBLE_IPV4` per policy |
| Card DOWN | IP present, `up=false` | `NO_ELIGIBLE_IPV4` |
| Loopback only | `127.0.0.1` | `NO_ELIGIBLE_IPV4` |
| IPv4 link-local | `169.254.1.2` | `NO_ELIGIBLE_IPV4` |
| `MAC=null` | Valid IP | `SELECTED` |
| Virtual subinterface | Valid IP | `SELECTED` |
| Unsupported provider | throws `UnsupportedOperationException` | `UNSUPPORTED` |
| Cannot read OS | throws `SocketException` | `DISCOVERY_ERROR` |
| Insufficient permission | throws `SecurityException` | `DISCOVERY_ERROR` |
| IPv6 link-local | synthetic `fe80` | `true` |
| IPv6 scope | synthetic `scope7` | `7` |

**These tests need no real NICs.** In CI, run them regularly as unit tests.

### 10.2. Conditional Integration Tests

With `--live`, do not assert the host has `eth0`, a specific IPv4/IPv6, a non-null MAC, or a fixed interface count. Assert only:

- The program does not crash.
- If discovery succeeds, the status belongs to the defined enum.
- If access is restricted, `DISCOVERY_ERROR` is returned instead of NPE.
- Raw IPs/MACs are not logged in unauthorized environments.
- A configured interface can be selected if the test fixture guarantees it exists.

To test a DOWN NIC or an IPv6-only setup on a real OS, use a **preconfigured test VM/container/network namespace**, avoiding modifying production networks.

### 10.3. Different Platforms

- **Linux:** names can be `eth0`, `ens...`, `enp...`, `lo`, `veth...`, `tun...`. Containers have their own network namespaces.
- **Windows:** adapter names/indices depend on config; Wi-Fi/Hyper-V/VPN may be present or absent.
- **macOS:** `en0`, `en1`, `lo0`, `utun...`, bridges, and scoped IPv6; never assume `en0` is always Wi-Fi.
- **Headless CI:** may have only loopback or no permitted network. Unit tests must still pass.

### 10.4. Do Not Use DNS in Address Unit Tests

~~~java
// COUNTEREXAMPLE: depends on DNS and network.
java.net.InetAddress ip = java.net.InetAddress.getByName("example.com");
~~~

To construct a fake `InetAddress`, use raw bytes:

~~~java
// Illustrative snippet: 192.0.2.10 is a documentation IP.
java.net.InetAddress fake =
        java.net.InetAddress.getByAddress(
                new byte[]{(byte) 192, 0, 2, 10});
~~~

This keeps unit tests independent of DNS caches, hosts files, IPv4/IPv6 preferences, and remote network availability.

### 10.5. Additional Cases to Test

- One UP NIC with **two IPv4s**: selector returns `AMBIGUOUS` even if `preferredName` matches.
- Same name across multiple `Adapter` records; do not assume names are unique across all sources.
- Invalid name/index; `-1` must not be passed to `getByIndex`.
- IPv4 multicast address not selected as local unicast.
- `InetAddress.isAnyLocalAddress` true for `0.0.0.0`.
- IPv6 global vs. unique-local vs. link-local.
- IPv6 link-local with unspecified scope.
- `getHardwareAddress()==null` while the interface remains functional.
- `getInterfaceAddresses()` returning empty or null broadcast.
- `isUp` changing between two reads.
- `SocketException` on one attribute of one NIC.
- Preferred interface vanishing between discovery and bind.
- User config requiring VPN when no VPN NIC exists: fail closed.
- Multiple concurrent requests/threads querying NICs without busy polling.
- Different network namespaces/permissions between CI and production.
- Live case with missing permissions yielding proper status instead of elevating to root.
- Listener bind on loopback vs. wildcard having intended exposure.

---

## 11. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Picking `findFirst()` from `networkInterfaces` | Wrong NIC chosen | Explicit policy / `AMBIGUOUS` |
| Hardcoding `eth0`/`en0` | Non-portable | Configured name / runtime lookup |
| Accepting only one IP per NIC | Misses multi-address setups | Iterate all addresses |
| No IPv4 = no network | Wrong for IPv6-only | Return `NO_ELIGIBLE_IPV4` |
| Interface UP = Internet ready | Ignores routing/DNS | Destination connectivity test |
| Null MAC = error | Missing MAC can be valid | Treat as optional |
| `isVirtual` true = always bad | VPN/tunnels may be needed | Use-case-driven policy |
| `SocketException` = unsupported | Insufficient evidence | `DISCOVERY_ERROR` + cause |
| `getByName` null then dereference | `NullPointerException` | Check for null |
| `getByIndex(-1)` | `IllegalArgumentException` | Validate index |
| Using broadcast on IPv6 | Broadcast is null | Null-check |
| Using IPv6 `fe80` without scope | Ambiguous interface | Validate scope |
| Caching NIC object forever | Stale snapshot | Refresh |
| Infinite network retries | Hangs / excessive logs | Bounded backoff |
| Catching `RuntimeException` and swallowing | Masks programming bugs | Catch exact exceptions |
| Discovery failure → fallback public Wi-Fi | Can leak over wrong route | Fail closed |
| Unit tests depending on real NICs | Flaky CI | Fake `AdapterSource` |
| Tests querying Internet DNS | Non-deterministic | `InetAddress.getByAddress` |
| Printing raw MAC/IP in public logs | Leaks network topology | Redaction / status-only |
| Picking NIC instead of asking OS route | Wrong destination path | Separate route/connection policy |
| Not testing bind after selection | Race when NIC vanishes | Handle `BindException`/`SocketException` |

---

## 12. Practice Exercises

1. Run the program and explain all 16 output lines.
2. Run `java NetworkInterfaceEdgeCasesDemo --live`; note the status without publishing MAC/IPs.
3. Change `preferredName` from `wlan0` to `not-here`, proving `INTERFACE_NOT_FOUND`.
4. Add a second IPv4 to `eth0`: with `preferredName=eth0`, why is it still `AMBIGUOUS`?
5. Write an `IPv6Selector` so IPv6-only cases are not overlooked.
6. Create a synthetic IPv6 link-local with scope 7; explain why the scope does not prove a real interface has that index.
7. Allow IPv4 link-local in a use case serving only devices on the same link.
8. Test a DOWN NIC that still has an IPv4; confirm it is not auto-selected.
9. Add a loopback adapter and an Ethernet adapter; verify the policy excludes loopback.
10. Create 3 UP NICs with only one having IPv4; verify `SELECTED`.
11. Test a missing MAC on an interface with IPv4; confirm no error occurs.
12. Create a fake virtual subinterface and explain why it shouldn't be excluded unconditionally.
13. Inject `UnsupportedOperationException`; see that `UNSUPPORTED` belongs only to the fake source contract.
14. Inject `SocketException` and verify `DISCOVERY_ERROR` without guessing the cause.
15. Inject `SecurityException` and verify it never leaks into `SELECTED`.
16. Read `InterfaceAddress` on a real machine and handle `getBroadcast()==null`.
17. Compare `getByName`/`getByIndex`/`getByInetAddress` with real OS inputs and null-checks.
18. Write an offline test proving selection does not depend on interface ordering.
19. Design diagnostics carrying exception causes without logging IPs/MACs.
20. Implement bounded retries with a deadline for DHCP pending IP assignment; refresh on each attempt.
21. Simulate hot-unplugging between discovery and bind inside a test VM.
22. Write a unit test for one NIC holding 2 IPv4 addresses and 1 IPv6 address.
23. Inspect the difference between `isVirtual` and a real VPN/`tun` interface.
24. Draft a VPN-mandatory policy: if absent or not UP, fail closed.
25. Bind a loopback listener with `ServerSocket` without needing an Ethernet IP.
26. Build an IPv6-only integration fixture inside a container namespace.
27. Compare Mac/Windows/Linux network names/indices in a test environment.
28. Write a report distinguishing successful inventory from successful connectivity to a test-fixture-controlled HTTPS server.

---

## 13. Pre-Production Checklist

- [ ] Use current `NetworkInterface` APIs; never assume Ethernet always exists.
- [ ] Distinguish network inventory, local IP, routing, and connectivity.
- [ ] Define a policy for multi-NIC/multi-IP hosts rather than picking the first element.
- [ ] Use an explicit preferred name when business logic mandates a specific interface.
- [ ] Never use MAC or index as a unique durable identity.
- [ ] Handle UP/DOWN, loopback, virtual, and multicast per use case.
- [ ] Never require `getHardwareAddress()` to be non-null.
- [ ] Never call `getBroadcast()` on IPv6 and dereference null.
- [ ] Handle empty addresses, IPv6-only, and scoped link-local addresses.
- [ ] Never confuse `NO_ELIGIBLE_IPV4` with total loss of networking.
- [ ] Never confuse `SocketException` with guaranteed “unsupported”.
- [ ] Separate `NO_INTERFACES`/`NO_ELIGIBLE`/`DISCOVERY_ERROR`/`UNSUPPORTED`.
- [ ] Fail closed on security-sensitive bindings; never silently fall back to Wi-Fi.
- [ ] Never swallow `IOException`/`SecurityException` into an empty list.
- [ ] Refresh snapshots when DHCP/VPN/hotplug changes occur.
- [ ] Handle bind/connect errors even immediately after picking a NIC.
- [ ] Enforce bounded retry/backoff and deadlines when the network is not ready.
- [ ] Use a fake `AdapterSource` in unit tests instead of depending on real hardware.
- [ ] Test multiple NICs, missing IPs, IPv6-only, DOWN, loopback, link-local, and null MAC.
- [ ] Test unsupported provider, discovery I/O errors, and permission denied.
- [ ] Keep live smoke tests free of hardcoded NIC/IP/OS-specific statuses.
- [ ] Use documentation-only addresses in unit tests.
- [ ] Never log raw IPs/MACs/network topology in public logs.
- [ ] Never open real network connections solely to test selection logic.
- [ ] Use authorized targets, timeouts, and proper TLS for connectivity tests.
- [ ] Never base network validation/authorization solely on `isUp`.

## Conclusion

**Multiple NICs, missing addresses, and platforms withholding network information are cases that require deliberate design.** `NetworkInterface` provides a current snapshot of adapters and IPs, yet knows neither the right default route for all destinations nor whether Internet access works.

When policy demands a single address, **select by configuration or return `AMBIGUOUS`** if multiple candidates exist; **`NO_ELIGIBLE_IPV4`** when no matching IPv4 exists, and **`DISCOVERY_ERROR`** when the OS API fails. A null MAC is not an error; IPv6-only does not mean no network; IPv6 link-local needs a scope. For VPN or security-constrained traffic, **fail closed** rather than falling back unsafely.

For reliable testing, **decouple OS discovery from pure selection algorithms** using an injectable adapter/source. The Java 17+ program in this lesson verified 16 offline scenarios and a live probe on OpenJDK 24.0.2; this same approach keeps cross-platform CI independent of physical NICs.

**Current Official Documentation and Standards:**

- [NetworkInterface — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/NetworkInterface.html)
- [NetworkInterface — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/NetworkInterface.html)
- [InterfaceAddress — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InterfaceAddress.html)
- [InetAddress — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html)
- [Inet4Address — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/Inet4Address.html)
- [Inet6Address — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/Inet6Address.html)
- [SocketException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/SocketException.html)
- [ServerSocket — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/ServerSocket.html)
- [RFC 5737 — IPv4 documentation address blocks](https://www.rfc-editor.org/rfc/rfc5737)
- [RFC 3849 — IPv6 documentation prefix](https://www.rfc-editor.org/rfc/rfc3849)
- [RFC 4007 — IPv6 scoped address architecture](https://www.rfc-editor.org/rfc/rfc4007)
