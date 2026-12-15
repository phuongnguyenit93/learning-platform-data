# InetAddress.getByAddress(): Creating Address Objects from Bytes Without Name Lookup

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson focuses on `InetAddress.getByAddress(byte[])` and the `getByAddress(String, byte[])` overload, two long-standing APIs that remain useful on modern JDKs. Examples compile from **Java 18**; the scoped IPv6 section also uses APIs available since Java 18.

When IP data is already available as bytes—for instance, read from a binary protocol, network configuration, or an already parsed data structure—you do not need to turn it into a hostname string and call the resolver. `InetAddress.getByAddress` creates an address object directly from **4 IPv4 bytes** or **16 IPv6 bytes**. The method performs no reverse lookup and does not check whether that address is reachable.

This is a different contract from `getByName`: `getByName` accepts a hostname or IP literal as a string; `getByAddress` accepts raw address bytes. Choosing the right API avoids unnecessary lookups, handles byte ordering properly, and maintains a clear boundary between data parsing and network operations.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the contracts of `getByAddress(byte[])` and `getByAddress(String, byte[])`.
2. Identify the correct byte lengths for IPv4/IPv6 and the meaning of **network byte order**.
3. Convert IPv4 octets greater than 127 to Java `byte` without losing bits.
4. Distinguish creating an `InetAddress` from hostname resolution, reverse lookup, and socket connection.
5. Handle input data with length checks, null checks, and defensive byte copying.
6. Know when a scope ID/interface is needed for link-local IPv6 and the proper API to construct scoped addresses.

## 2. Two Overloads and Main Contract

`InetAddress` provides two overloads:

```java
public static InetAddress getByAddress(byte[] addr)
        throws UnknownHostException;

public static InetAddress getByAddress(String host, byte[] addr)
        throws UnknownHostException;
```

| Criterion | `getByAddress(byte[])` | `getByAddress(String, byte[])` |
|---|---|---|
| Input | Raw IP bytes | Application-supplied hostname and raw IP bytes |
| Valid length | 4 bytes (IPv4), 16 bytes (IPv6) | 4 bytes (IPv4), 16 bytes (IPv6) |
| System resolver | Not needed | Does not use resolver to verify address or hostname |
| Hostname validation | No hostname input | **Does not check hostname validity** |
| Result | `InetAddress` matching the address family | `InetAddress` with address and attached hostname |
| Primary error | `UnknownHostException` if address length is invalid | `UnknownHostException` if address length is invalid |
| Network effect | Does not open a socket, does not check reachability | Does not open a socket, does not check reachability |

The first method is appropriate when only an object representing the IP is needed. The second overload is useful when the program **already knows** the logical name associated with the address and wants to retain that name on the object; the passed name is not looked up to verify its relationship to the IP.

## 3. IP Bytes in Network Byte Order

The API documentation specifies that bytes are passed in **network byte order**: the highest-order byte comes first in the array. For IPv4, the four bytes correspond to the four octets from left to right.

Example with documentation address `192.0.2.10`:

```text
Address: 192.0.2.10
Bytes:   C0 00 02 0A
Decimal: 192, 0, 2, 10
```

In Java, `byte` is a signed 8-bit integer ranging from -128 to 127. Therefore, octet 192 must be written `(byte) 192`; all bits are preserved even though printing it directly shows a negative number.

```java
byte[] ipv4 = {
    (byte) 192, 0, 2, 10
};

InetAddress address = InetAddress.getByAddress(ipv4);
System.out.println(address.getHostAddress()); // 192.0.2.10
```

### 3.1. Reading Unsigned Octets

To display each byte as an IPv4 octet, use `Byte.toUnsignedInt`:

```java
import java.net.InetAddress;

byte[] bytes = InetAddress.getByAddress(
        new byte[] {(byte) 192, 0, 2, 10}).getAddress();

for (byte value : bytes) {
    System.out.println(Byte.toUnsignedInt(value));
}
// 192
// 0
// 2
// 10
```

The example creates an address from bytes and reads the object's bytes back. If byte data is already available, use `getByAddress` directly to avoid parsing strings.

### 3.2. Producing IPv4 Bytes from an Integer

When a protocol stores IPv4 in 32 bits, bytes can be extracted in network byte order. `ByteBuffer` defaults to big-endian, though specifying it explicitly makes the contract clear to readers:

```java
import java.net.InetAddress;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public class AddressFromInt {
    public static void main(String[] args) throws Exception {
        int packed = 0xC000020A; // 192.0.2.10

        byte[] bytes = ByteBuffer.allocate(Integer.BYTES)
                .order(ByteOrder.BIG_ENDIAN)
                .putInt(packed)
                .array();

        InetAddress address = InetAddress.getByAddress(bytes);
        System.out.println(address.getHostAddress()); // 192.0.2.10
    }
}
```

Do not switch to little-endian when the source bytes are in network format. If data is written in a custom byte order of a file format or internal protocol, decode that format properly before calling `getByAddress`.

## 4. Creating IPv4 and IPv6 Addresses

### 4.1. IPv4 Example

```java
import java.net.Inet4Address;
import java.net.InetAddress;
import java.util.Arrays;

public class CreateIpv4 {
    public static void main(String[] args) throws Exception {
        byte[] raw = {
            (byte) 203, 0, 113, 7
        };

        InetAddress address = InetAddress.getByAddress(raw);

        System.out.println(address instanceof Inet4Address); // true
        System.out.println(address.getHostAddress());        // 203.0.113.7
        System.out.println(Arrays.toString(address.getAddress()));
    }
}
```

`203.0.113.0/24` is an IPv4 range reserved for documentation. The example address illustrates a first octet greater than 127; do not use it as a reachable Internet server.

### 4.2. IPv6 Example

IPv6 is 128 bits long, i.e., 16 bytes. For example, `2001:db8::10` is represented by:

```text
20 01 0D B8 00 00 00 00 00 00 00 00 00 00 00 10
```

```java
import java.net.Inet6Address;
import java.net.InetAddress;

public class CreateIpv6 {
    public static void main(String[] args) throws Exception {
        byte[] raw = {
            0x20, 0x01, 0x0d, (byte) 0xb8,
            0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x10
        };

        InetAddress address = InetAddress.getByAddress(raw);

        System.out.println(address instanceof Inet6Address); // true
        System.out.println(address.getHostAddress());
    }
}
```

Text output may use different IPv6 compression styles depending on the formatter, yet the address still represents the same 16 bytes. Do not compare IPv6 strings via text equality to check whether two addresses are equal; use `InetAddress.equals` or byte comparison.

### 4.3. Address Family Is Determined from Length

| Array length | Object type created | Meaning |
|---:|---|---|
| 4 | `Inet4Address` | IPv4 |
| 16 | `Inet6Address` | IPv6 |
| 0, 3, 5, 15, 17... | Cannot be created | `UnknownHostException` |

`getByAddress` does not accept CIDR notation like `192.0.2.0/24`, does not accept ports like `192.0.2.10:443`, and does not strip subnet masks. The input must be **the exact bytes of a single IP address**, not a string or endpoint structure.

## 5. The Hostname Overload: Attaching a Name, Not Verifying a Name

`getByAddress(String host, byte[] addr)` creates an address from bytes and stores the passed name:

```java
byte[] raw = {(byte) 192, 0, 2, 10};

InetAddress address =
        InetAddress.getByAddress("api.example.test", raw);

System.out.println(address.getHostAddress()); // 192.0.2.10
System.out.println(address.getHostName());    // api.example.test
```

The Javadoc contract explicitly states:

- The system resolver **is not called to check the validity of the address**.
- Neither is the hostname **checked for validity**.
- If the bytes are IPv4, it returns `Inet4Address`; if IPv6, it returns `Inet6Address`.
- The array must be 4 or 16 bytes.

This means an application can attach an arbitrary name to any IP:

```java
InetAddress labelled = InetAddress.getByAddress(
        "trusted-api.example.test",
        new byte[] {(byte) 192, 0, 2, 10});
```

That call **does not prove** `trusted-api.example.test` actually maps to `192.0.2.10`. Do not use this overload to authenticate DNS, prove hostname ownership, or establish security trust from the passed name. Only pass a hostname already determined by the application from a trusted source if you need to keep the name on the object.

### 5.1. Attached Name and Later Reverse Lookups

The following three methods have different contracts:

| API | Behavior |
|---|---|
| `getHostAddress()` | Returns IP string; no reverse lookup. |
| `getHostName()` | If the object was created with a hostname, returns the remembered hostname; if no name is present, may perform a reverse lookup. |
| `getCanonicalHostName()` | Uses the system resolver to attempt a reverse lookup; if no fully qualified name is found, returns the IP string. |

Example with an object created using the host overload:

```java
InetAddress named = InetAddress.getByAddress(
        "api.example.test",
        new byte[] {(byte) 192, 0, 2, 10});

System.out.println(named.getHostName()); // Attached name
System.out.println(named.getHostAddress()); // IP
// getCanonicalHostName() can still perform a reverse lookup.
```

With `getByAddress(byte[])`, no hostname is attached. Creating the object itself does not block and does not perform a reverse lookup; if `getHostName` or `getCanonicalHostName` is called later, a reverse lookup may occur. Therefore, when you want to observe the IP without triggering lookups, use `getHostAddress`.

## 6. Input Data and Error Handling

### 6.1. Null and Length Validation Before Creation

The API throws `UnknownHostException` if the byte array has an invalid length. At the application layer, validate inputs early to report errors close to the data source:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Objects;

public class RawAddressFactory {
    public static InetAddress fromBytes(byte[] input)
            throws UnknownHostException {
        Objects.requireNonNull(input, "input");

        if (input.length != 4 && input.length != 16) {
            throw new IllegalArgumentException(
                    "IP address must be 4 bytes or 16 bytes");
        }

        // Copy if data comes from a mutable buffer/array that may be reused.
        byte[] stableBytes = input.clone();
        return InetAddress.getByAddress(stableBytes);
    }
}
```

`Objects.requireNonNull` fails clearly if the caller passes `null`. The example proactively clones the input bytes to decouple the address lifecycle from a mutable buffer the caller might reuse. This is defensive data protection at application boundaries, especially useful when reading from packet buffers or shared memory.

### 6.2. Distinguishing Format Errors from Network Errors

| Situation | Outcome |
|---|---|
| 4-byte array | Creates IPv4 object |
| 16-byte array | Creates IPv6 object |
| Array of another length | `UnknownHostException` from API (or custom validation error if application checks first) |
| `null` input | Should be checked beforehand; e.g., using `Objects.requireNonNull` |
| Unassigned or unroutable IP | `getByAddress` still creates the object; errors can only occur in subsequent network operations |
| IP blocked by firewall | Does not affect object creation; connections may fail |

`UnknownHostException` in this case refers to an **invalid byte length**, not DNS failing to find a hostname. This is an important difference from `getByName`.

## 7. Link-Local IPv6 and Interface Scope

A link-local IPv6 address (typically in `fe80::/10`) is only meaningful on a specific network link. The same address string can exist on multiple interfaces, so when creating a link-local address for use, you sometimes must specify the interface or scope ID.

`InetAddress.getByAddress(byte[])` accepts only address bytes, not a scope parameter; an IPv6 object created this way carries no interface scope. For link-local IPv6 requiring a scope, use the overloads on `Inet6Address`:

```java
import java.net.Inet6Address;
import java.net.NetworkInterface;

// interface must be an appropriate local interface with a valid scope ID.
NetworkInterface networkInterface =
        NetworkInterface.getByName("eth0");
if (networkInterface == null) {
    throw new IllegalStateException("Interface eth0 not found");
}

byte[] linkLocal = {
        (byte) 0xfe, (byte) 0x80,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1
};

Inet6Address scoped = Inet6Address.getByAddress(
        null, linkLocal, networkInterface);
```

The interface name `eth0` is only a common Linux example; actual names vary by OS and machine. Verify the interface exists before calling. The overload accepting `NetworkInterface` throws `UnknownHostException` if the interface has no valid scope ID for that address type. An overload taking an integer scope ID also exists, but the scope number must match the running machine; never copy a scope ID from another machine.

Global IPv6 addresses generally do not need an interface scope. Do not arbitrarily attach a scope to every IPv6 address.

## 8. Creating an InetAddress Does Not Mean a Connection Succeeds

`getByAddress` only creates an **address value**:

```mermaid
flowchart TD
    A["Byte array from input data"] --> B["Check 4 or 16 bytes"]
    B --> C["InetAddress.getByAddress"]
    C --> D["Inet4Address or Inet6Address object"]
    D --> E["Application can inspect/log address"]
    D --> F["Socket / DatagramSocket / HTTP client"]
    F --> G["Connect or send packets over the network"]
```

Creating the object does not:

- Send a DNS or reverse DNS query.
- Open a TCP connection.
- Send a UDP packet.
- Check whether the IP is assigned to a host.
- Check firewalls, routes, ports, TLS, or service health.
- Authenticate the hostname attached via the host overload.

To make a TCP connection, you must use a socket with an address and port:

```java
InetAddress address = InetAddress.getByAddress(
        new byte[] {(byte) 192, 0, 2, 10});

try (java.net.Socket socket = new java.net.Socket()) {
    socket.connect(new java.net.InetSocketAddress(address, 443), 2_000);
    System.out.println("TCP connected");
}
```

This example only illustrates the connection step; `192.0.2.0/24` is reserved for documentation, so do not expect a live Internet connection to succeed. For HTTPS, the application must also establish TLS and verify the hostname against the URL/certificate; do not use the name attached via `getByAddress(host, bytes)` as authentication evidence.

## 9. When Should You Use getByAddress?

| Scenario | Appropriate API | Reason |
|---|---|---|
| IPv4/IPv6 bytes already parsed from a binary protocol | `InetAddress.getByAddress(byte[])` | Creates object directly, no hostname lookup |
| Need to preserve a hostname determined from a trusted source | `InetAddress.getByAddress(host, byte[])` | Attaches name to object; does not verify name/IP relationship |
| Only have a hostname and need to find its IP | `InetAddress.getByName` / `getAllByName` | That is the task of name resolution |
| Only have a literal string and Java 22+ baseline | `InetAddress.ofLiteral` | Parses IP literal string without hostname lookup |
| Need link-local IPv6 with an interface | `Inet6Address.getByAddress(host, bytes, networkInterface)` | Attaches scope ID matching the interface |
| Need to test TCP/TLS/HTTP | `Socket` / `HttpClient` or protocol-appropriate client | `InetAddress` is only an address, not a connection |

Do not use `getByAddress` as a replacement for an IP string parser if data is still text; do not use `getByName` if you already have exact IP bytes and do not need a hostname lookup.

## 10. Self-Check Exercises

1. Why does `InetAddress.getByAddress(byte[])` require 4 or 16 bytes?
2. Where does network byte order place the most significant byte?
3. Why must IPv4 octet 203 be written as `(byte) 203` in a Java array?
4. Does `getByAddress("api.example.test", bytes)` verify that the hostname maps to the passed bytes?
5. Does `getByAddress(byte[])` perform a reverse lookup at creation time? Which methods may trigger a reverse lookup later?
6. Why does `UnknownHostException` here not necessarily relate to DNS?
7. Why might a link-local IPv6 address need an interface scope?
8. After creating an `InetAddress` successfully, what remaining steps are required to establish an HTTPS connection to a service?

**Completion criteria:** You can extract bytes from a data structure, verify length and byte order, construct the right `Inet4Address`/`Inet6Address`, explain why attaching a hostname does not verify DNS, and separate address object creation from network connection activity.

## 11. Authoritative References

- [InetAddress — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): `getByAddress(byte[])` contract, hostname overload, network byte order, and reverse lookup.
- [InetAddress — Java SE 18 API](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/InetAddress.html): confirms `getByAddress` overloads exist in the Java 18 baseline.
- [Inet6Address — Java SE 18 API](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/Inet6Address.html): creating scoped IPv6 addresses by `NetworkInterface` or scope ID.
- [OpenJDK InetAddress source](https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/java/net/InetAddress.java): verify current implementation and notes regarding the original hostname.
