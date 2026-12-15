# UnknownHostException: Distinguishing Resolution Failures from Failures After Obtaining an Address

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson helps you interpret `UnknownHostException` accurately in Java networking APIs, identify which step threw it, and distinguish it from TCP, TLS, or HTTP errors. Examples use APIs available since Java 18 and still applicable on modern JDKs.

When an application reports `UnknownHostException`, the usual assumption is "DNS could not find the server". That understanding is not accurate enough. This exception commonly appears when Java has no address for a hostname, yet it can also occur when a socket endpoint is still **unresolved**, or when byte data passed to `InetAddress.getByAddress` has an invalid length. Conversely, once an IP address is obtained and connection begins, failures typically belong to TCP, TLS, or the application protocol.

To handle errors properly, find **which API threw the exception**, whether **the input was a hostname or an already known IP**, and **which step the program had reached**. Do not classify errors solely by the message string.

## 1. Learning Objectives

After this lesson, you can:

1. Explain that `UnknownHostException` is an `IOException` and identify the situations where Java APIs can throw it.
2. Distinguish hostname lookup failures from unresolved endpoints and invalid IP byte inputs.
3. Distinguish `UnknownHostException` from TCP connection errors, timeouts, TLS errors, and HTTP errors.
4. Use `InetAddress.getAllByName` to separate the name resolution step from the connection step.
5. Understand negative DNS caching and why fixing a hostname/hosts entry might not immediately change results inside a JVM.
6. Build a diagnostic workflow based on evidence at each network layer.

## 2. What Does UnknownHostException Tell Us?

`java.net.UnknownHostException` extends `java.io.IOException`. Its general contract indicates that the IP address of a host could not be determined. However, the exception does not explain the root cause by itself:

- The name does not exist or has no matching address records.
- The resolver is unreachable, DNS/VPN/hosts has an issue, or the network environment is not ready.
- A custom resolver could not resolve the name and reported `UnknownHostException`.
- A socket operation received an unresolved `InetSocketAddress`.
- `InetAddress.getByAddress` received a byte array whose length is neither 4 nor 16.

Therefore, **do not immediately conclude that the domain definitely does not exist**. The exception may reflect a transient resolver state or the input contract of another API.

### 2.1. APIs That Can Throw UnknownHostException

| API / Situation | Meaning |
|---|---|
| `InetAddress.getByName(host)` | Could not determine an address for the input hostname |
| `InetAddress.getAllByName(host)` | Could not find a matching address set for the hostname |
| `InetAddress.getLocalHost()` | Could not resolve the local machine's hostname |
| `InetAddress.getByAddress(bytes)` | Byte array length is not 4 or 16 |
| `InetAddress.getByAddress(host, bytes)` | Invalid byte length; hostname is not verified |
| `Socket.connect(unresolvedEndpoint, timeout)` | The `InetSocketAddress` endpoint has no IP address yet |

The cases above do not share a single cause. For example, `getByAddress(new byte[8])` performs no DNS query yet still throws `UnknownHostException` due to invalid address data.

## 3. Distinguishing Errors by Stage

A direct HTTPS connection typically passes through these steps:

```mermaid
flowchart TD
    A["Hostname or IP input"] --> B["1. Hostname resolution / create InetAddress"]
    B -->|"No address"| X["UnknownHostException"]
    B --> C["2. TCP connect to IP:port"]
    C -->|"Refused / timeout / route"| Y["ConnectException / SocketTimeoutException / NoRouteToHostException"]
    C --> D["3. TLS handshake and endpoint verification"]
    D -->|"Certificate / handshake failure"| Z["SSLHandshakeException / SSLException"]
    D --> E["4. Send HTTP request"]
    E -->|"Server returns 4xx/5xx"| H["HttpResponse with status code"]
    E -->|"Request timeout"| T["HttpTimeoutException"]
    E --> R["5. Check body and business contract"]
```

The diagram assumes the client connects directly. If a proxy, service mesh, or gateway is used, the point of name resolution and TCP/TLS termination may differ. Even so, the diagnostic principle remains identifying which layer produced the error.

| Layer | What success proves | Common failures |
|---|---|---|
| Name resolution | The JVM could obtain one or more IPs for the hostname at that moment | `UnknownHostException` |
| TCP | Able to connect to the specific IP address and port | `ConnectException`, `SocketTimeoutException`, `NoRouteToHostException` |
| TLS | Handshake and secure endpoint verification succeeded per client config | `SSLHandshakeException`, `SSLException` |
| HTTP | HTTP server returned a response for the request | `4xx`/`5xx` status, or I/O/timeout error |
| Business logic | Response satisfies the application's data contract and conditions | Wrong schema, business status, or data |

HTTP `404` or `503` is not `UnknownHostException`: the HTTP server returned a response. Likewise, TCP connection refused does not mean the hostname failed to resolve; in many cases the application already obtained an IP and received a refusal on the target port.

## 4. Hostname Resolution Failures

### 4.1. Separating the Lookup Step

When the input is a hostname, use `getAllByName` to observe resolution:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

public class ResolveHost {
    public static void main(String[] args) {
        if (args.length != 1 || args[0].isBlank()) {
            throw new IllegalArgumentException("Non-blank hostname required");
        }

        String host = args[0];
        try {
            InetAddress[] addresses = InetAddress.getAllByName(host);
            System.out.println("Resolve OK: " + host);
            for (InetAddress address : addresses) {
                System.out.println(address.getHostAddress());
            }
        } catch (UnknownHostException e) {
            System.err.println("Resolve failed: " + host);
            System.err.println("Reason: " + e.getMessage());
        }
    }
}
```

Run:

```text
java ResolveHost.java localhost
java ResolveHost.java example.com
java ResolveHost.java no-such-host.invalid
```

`localhost` is typically configured locally. `example.com` requires an environment capable of resolving external names. The `.invalid` domain is reserved for invalid names and works well for examples, though a custom resolver could still apply its own policy. Do not treat a specific IP output for a public hostname as a fixed expectation.

### 4.2. UnknownHostException Is Not Necessarily DNS NXDOMAIN

Java resolves names through the resolver selected for the JVM. The default resolver may rely on OS configuration, the hosts file, and naming services; starting in Java 18, a custom `InetAddressResolverProvider` may be present. Hence `UnknownHostException` can occur when:

- the hostname has a typo or has no matching A/AAAA records;
- the hosts file lacks the expected mapping;
- the DNS server is unresponsive or unreachable;
- VPN, DNS search domain, or network namespace is not set up;
- a custom provider reports that the name cannot be resolved;
- the JVM is holding a failed result in its negative cache.

The exception does not provide enough evidence to distinguish NXDOMAIN, DNS timeout, hosts misconfiguration, or backend failure. Inspect the message, cause if present, resolver logs, and tests from the application's actual runtime environment.

### 4.3. IP Literals May Skip Hostname Lookup

`InetAddress.getByName("192.0.2.10")` or `getByName("2001:db8::10")` can parse an IP literal directly. When a string is a valid literal, no forward hostname lookup is needed. However, a malformed IP literal should not be treated as a valid hostname or used as a way to validate IPs.

If the program already has address bytes, `getByAddress` creates the object directly. Note that this API can throw `UnknownHostException` due to invalid byte length—a case unrelated to DNS.

## 5. Unresolved Endpoints Can Also Cause UnknownHostException

`InetSocketAddress` has **resolved** and **unresolved** states:

- `new InetSocketAddress(host, port)` tries to resolve the hostname when creating the endpoint. If it cannot resolve, the constructor can create an unresolved endpoint; check with `isUnresolved()`.
- `InetSocketAddress.createUnresolved(host, port)` proactively creates an unresolved endpoint without looking up the name at creation time.
- `new InetSocketAddress(InetAddress, port)` creates an endpoint from an existing address.

### 5.1. `Socket.connect` with an Unresolved Endpoint

`Socket.connect(SocketAddress, timeout)` requires an endpoint with an address. If the endpoint is an unresolved `InetSocketAddress`, the operation throws `UnknownHostException`. This error occurs because the endpoint has no IP to connect to; it does not mean `connect` just performed a successful DNS lookup and was refused by TCP.

```java
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.UnknownHostException;

public class UnresolvedEndpoint {
    public static void main(String[] args) {
        InetSocketAddress endpoint =
                InetSocketAddress.createUnresolved("api.example.test", 443);

        System.out.println("Unresolved: " + endpoint.isUnresolved()); // true

        try (Socket socket = new Socket()) {
            socket.connect(endpoint, 2_000);
        } catch (UnknownHostException e) {
            System.err.println(
                    "Endpoint has no IP to connect: " + e.getMessage());
        } catch (java.io.IOException e) {
            System.err.println("I/O error while connecting: " + e);
        }
    }
}
```

To use `Socket` directly, resolve the hostname first and create the endpoint with an `InetAddress`:

```java
InetAddress[] addresses = InetAddress.getAllByName("api.example.test");
InetSocketAddress endpoint =
        new InetSocketAddress(addresses[0], 443);

try (Socket socket = new Socket()) {
    socket.connect(endpoint, 2_000);
}
```

This is only an example of a TCP connection to the first address. Real applications need to handle multiple addresses, overall timeouts, and fallback where appropriate.

### 5.2. `SocketChannel` Throws a Different Exception

With NIO `SocketChannel.connect`, passing an unresolved `InetSocketAddress` raises `java.nio.channels.UnresolvedAddressException` (an unchecked exception), not `UnknownHostException`. For the same endpoint state error, different APIs may use different exception types; read the exact contract of the method being called.

## 6. UnknownHostException from `getByAddress`: Byte Length Errors

`InetAddress.getByAddress(byte[])` does not resolve hostnames. It creates objects from IP bytes:

- 4 bytes → `Inet4Address`;
- 16 bytes → `Inet6Address`;
- any other length → `UnknownHostException`.

Example:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

public class InvalidAddressBytes {
    public static void main(String[] args) {
        byte[] invalid = new byte[8];
        try {
            InetAddress.getByAddress(invalid);
        } catch (UnknownHostException e) {
            System.out.println("Invalid IP byte length: " +
                    invalid.length);
        }
    }
}
```

This is an input data error, not a DNS error. If data comes from a packet or binary file, check offset, length, and network byte order before creating the address. Do not try to fix it by changing DNS servers.

## 7. After Obtaining an IP: Common TCP Errors

Once an `InetAddress` is obtained, connecting over TCP to the address/port can still fail.

| Exception | Typical meaning | Where to check |
|---|---|---|
| `ConnectException: Connection refused` | Endpoint refused connection; usually no listener on that port or active rejection policy | Check host/IP, port, listener, firewall, and service |
| `SocketTimeoutException` in `connect` | Could not establish connection within the allowed time limit | Check route, firewall, packet loss, backend, and timeout |
| `NoRouteToHostException` | Network stack reported no route to host or corresponding network error | Check route, gateway, subnet, VPN, and firewall |
| `BindException` | Failed to bind local address/port, e.g., port already in use or address not assigned to machine | Check local port, bind address, and interface |
| Other `SocketException` | General socket/network error | Read message/cause and socket state |

Example separating lookup and TCP. This is the body inside `main`; `InetAddress`, `Socket`, and `InetSocketAddress` belong to `java.net`:

```java
InetAddress[] addresses = InetAddress.getAllByName("localhost");

for (InetAddress address : addresses) {
    try (java.net.Socket socket = new java.net.Socket()) {
        socket.connect(
                new java.net.InetSocketAddress(address, 8000), 1_500);
        System.out.println("TCP OK: " + address.getHostAddress());
    } catch (java.net.SocketTimeoutException e) {
        System.out.println("TCP timeout: " + address.getHostAddress());
    } catch (java.net.ConnectException e) {
        System.out.println("TCP refused: " + address.getHostAddress());
    }
}
```

If `getAllByName` succeeds but both connections are refused, the failure is at the TCP/destination-port step rather than the hostname lookup step.

## 8. After TCP: TLS and HTTP Are Not Name Resolution Failures

### 8.1. TLS Handshake

If TCP connects but the certificate is untrusted, the hostname does not match SAN, or the two sides cannot agree on TLS parameters, the client may throw `SSLHandshakeException` or `SSLException`. At this stage a connection to an endpoint already exists; inspect the certificate, truststore, URL hostname, SNI, system clock, and TLS configuration.

Do not disable certificate or hostname verification to "fix" `UnknownHostException`. The two issues belong to different stages.

### 8.2. HTTP Status and Timeouts

With `HttpClient`:

- HTTP `404`, `401`, `503` are normally returned as an `HttpResponse` with a status code; they are not `UnknownHostException`.
- An overall request timeout can raise `HttpTimeoutException`.
- A connection establishment failure can raise `HttpConnectTimeoutException`.
- DNS, proxy, socket, or TLS errors may be wrapped inside an `IOException`; inspect the cause chain to find the root error.

Example checking status. The snippet below handles the response after `client` and `request` have been created:

```java
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

System.out.println("HTTP status: " + response.statusCode());
if (response.statusCode() == 503) {
    System.out.println("Server responded but reported not ready.");
}
```

Status `503` indicates the HTTP server returned a response; check service readiness and dependencies. It does not prove DNS failed.

## 9. Caching Successful and Failed Results

`InetAddress` caches both successful and failed lookups. Negative caching can cause a recently fixed hostname to keep throwing `UnknownHostException` for a period of time.

| Security property | Meaning |
|---|---|
| `networkaddress.cache.ttl` | Duration to cache successful resolution results, in seconds |
| `networkaddress.cache.negative.ttl` | Duration to cache failed resolution results, in seconds |
| `networkaddress.cache.stale.ttl` | On supporting JDKs, policy for using stale successful results when refresh fails |

These are **Java security properties**, not ordinary system properties. Do not assume `-Dnetworkaddress.cache.negative.ttl=0` or `System.setProperty` configures the cache. Configure them via the security properties file/security configuration per your JDK and before the first lookup.

When diagnosing:

1. Check the hostname, hosts, DNS, VPN, and resolver provider.
2. Record the timestamp of the first error and the time since the last configuration change.
3. Verify security properties and JVM state; when testing config changes, use a fresh process.
4. Do not conclude negative caching is the sole cause without evidence from logs/configuration.

## 10. Evidence-Based Diagnostic Workflow

When an application reports a network error, proceed in order:

1. **Identify the throwing API:** `getByName`, `getAllByName`, `getLocalHost`, `getByAddress`, `Socket.connect`, or the HTTP client?
2. **Check the input type:** hostname, IP literal, byte array, or unresolved `InetSocketAddress`?
3. **Isolate lookup:** if a hostname, call `getAllByName` in the same JVM/environment and log the received IPs. Do not log sensitive data.
4. **Isolate TCP:** use the resolved IP and probe the exact port with a timeout; if multiple IPs exist, record each IP's result.
5. **Isolate TLS:** verify URL hostname, SAN, CA chain, SNI, and handshake.
6. **Isolate HTTP:** observe status, redirects, headers, and body per the endpoint contract.
7. **Check caching and infrastructure:** negative cache, hosts, DNS, VPN, proxy, container/network namespace.

### Quick Decision Table

| Observed evidence | Cause group to investigate first |
|---|---|
| `getAllByName(host)` throws `UnknownHostException` | Resolver, hostname, hosts/DNS, provider, negative cache |
| `getAllByName` returns IP, `Socket.connect` reports `Connection refused` | Listener, port, firewall, or target service |
| `getAllByName` returns IP, `Socket.connect` times out | Route, firewall, packet loss, backend, or timeout |
| TCP succeeds, TLS handshake fails | Certificate, hostname verification, truststore, SNI, TLS config |
| TLS succeeds, HTTP returns `401`/`404`/`503` | Authentication, route/path, readiness, or server logic |
| `getByAddress` throws `UnknownHostException` with an 8-byte array | Invalid IP data length |
| `Socket.connect` throws `UnknownHostException` with an unresolved endpoint | Endpoint does not have an IP address yet |

## 11. Self-Check Exercises

1. Does `UnknownHostException` always prove a DNS server returned NXDOMAIN? Explain.
2. Why can `InetAddress.getByAddress(new byte[8])` throw `UnknownHostException` without calling DNS?
3. What state does `InetSocketAddress.createUnresolved` create? How does `Socket.connect` react?
4. Which exception does `SocketChannel.connect` use for an unresolved endpoint?
5. The hostname resolves, but TCP reports connection refused. Which layer should you inspect?
6. TCP succeeds, but TLS reports hostname mismatch. Why is this not a DNS error?
7. How does HTTP `503` differ from `UnknownHostException`?
8. How can negative caching cause errors to persist after fixing hosts/DNS?

**Completion criteria:** You can trace the exception back to the exact API and stage, distinguish hostname lookup failures from data errors or unresolved endpoints, and choose the next verification step based on evidence rather than guessing from the exception name.

## 12. Authoritative References

- [UnknownHostException — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/UnknownHostException.html): contract and inheritance hierarchy.
- [InetAddress — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): hostname lookup, literal addresses, byte addresses, and caching.
- [InetSocketAddress — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetSocketAddress.html): resolved/unresolved states and `createUnresolved`.
- [Socket — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/Socket.html): `connect`, timeouts, and exceptions for unresolved endpoints.
- [SocketChannel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/channels/SocketChannel.html): `connect` and `UnresolvedAddressException`.
- [Networking Properties — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/doc-files/net-properties.html): name resolution cache configuration.
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): custom resolver added in Java 18.
