# Addresses, Ports, and Name Resolution Before Connecting

## Learning Objectives

In the **Networking** chapter of **RUNTIME_FUNDAMENTALS — Understanding Language-Independent Runtimes**, this lesson helps you:

1. Distinguish hostname, IP address, port, and transport protocol when identifying a network service.
2. Explain an endpoint and the role of source/destination addresses in a communication flow.
3. Describe the DNS name resolution process from a domain name to one or more IP addresses.
4. Understand DNS caching, TTL, A, AAAA, CNAME records, and factors that cause resolution results to vary.
5. Distinguish bind, listen, and connect; understand how a client chooses its source address and port.
6. Describe the steps that typically occur before and during establishing a TCP, UDP, or QUIC connection.
7. Diagnose name resolution, routing, port, firewall, proxy, and address-selection failures.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, not tied to a specific programming language. This lesson describes common networking concepts at the application, transport, and IP layers. Specific APIs and exact ordering may vary across operating systems, resolvers, network libraries, network configurations, and protocols.

## 1. Before Connecting, What Does a Program Need to Know?

When an application wants to communicate with a remote service, it typically starts from human-readable information such as:

~~~text
https://api.example.test:443/v1/items
~~~

From this URL-style address, the program needs to determine several components:

- **Hostname:** `api.example.test`.
- **Port:** `443`; if the URL omits a port, the application may use the scheme's default port.
- **Application protocol:** HTTPS in this example.
- **IP address:** one or more addresses that the hostname resolves to.
- **Transport protocol:** typically TCP for traditional HTTPS; HTTP/3 uses QUIC over UDP.
- **Routing and policy information:** interfaces, routes, proxies, firewalls, VPNs, and other configurations can affect the path.

The hostname helps humans and applications identify the service. The IP address helps the network layer route packets. The port helps the transport layer deliver data to the appropriate socket or service on the destination host.

**DNS resolves names into addresses; DNS does not establish connections itself.** After obtaining an address, the application or network library still has to select an address, create a socket, connect, and handle subsequent security/protocol steps.

## 2. Hostname and IP Address

### Hostname

A hostname is a name used to identify a machine or service endpoint within a namespace. Examples:

- `www.example.test`
- `api.internal.example.test`
- `database.service.local`

One hostname can resolve to multiple IP addresses. Multiple hostnames can also point to the same IP address, such as multiple websites served by a reverse proxy or load balancer.

A hostname does not necessarily correspond to a single physical machine. Behind a name may be a server cluster, CDN, anycast service, or infrastructure that changes by location and query time.

### IP Address

An IP address is an Internet Protocol layer address used to forward packets across networks. Two common versions:

| Type | Size | Illustrative Example | Notes |
| --- | --- | --- | --- |
| **IPv4** | 32 bits | 192.0.2.25 | Written as four decimal octets |
| **IPv6** | 128 bits | 2001:db8::25 | Written as hexadecimal groups |

Documentation example addresses such as `192.0.2.0/24` and `2001:db8::/32` are reserved for illustration, not public server addresses to connect to.

### Some Address Groups to Recognize

| Group | Meaning | Examples/Notes |
| --- | --- | --- |
| **Loopback** | Machine sends data to itself | IPv4 commonly uses 127.0.0.1; IPv6 uses ::1 |
| **Unspecified** | Address not specifying a particular interface/destination | IPv4 0.0.0.0; IPv6 :: |
| **Private / unique-local** | Used within private network scopes per each version's rules | Not publicly routed like normal Internet addresses |
| **Link-local** | Used on a single local network link | IPv4 typically in 169.254.0.0/16; IPv6 starts with fe80::/10 |
| **Multicast** | Sent to a group of recipients | IPv4 224.0.0.0/4; IPv6 ff00::/8 |
| **Public unicast** | Publicly routable address according to Internet policy | May still be blocked by firewalls or routes |

The address `0.0.0.0` when used in a bind operation typically means listening on all suitable IPv4 interfaces. It is not a normal destination address for a client to connect to a server. Similarly, `::` is typically the IPv6 wildcard in a bind context.

Loopback is only for communicating within the same machine. Connecting to `127.0.0.1` from another machine does not mean connecting to the remote server's loopback; each machine has its own loopback.

## 3. Ports and Transport Protocols

An IP address indicates which interface/host packets are directed toward at the network layer. **Port** helps the transport protocol identify which socket or service receives the data on that host.

TCP and UDP ports have a 16-bit number space, from 0 to 65535. Actual meaning depends on the transport protocol:

| Concept | Meaning |
| --- | --- |
| **TCP port** | Port in the TCP space |
| **UDP port** | Port in the UDP space |
| **Local port** | Port on the machine running the socket |
| **Remote port** | Port on the peer side |
| **Listening port** | Port where a server socket awaits incoming connections/data |
| **Ephemeral port** | Temporary port typically allocated by the OS for the client side |

TCP port 443 and UDP port 443 are two different transport endpoints. A service can use the same port number for both TCP and UDP if configuration allows; having the same port number does not make the two protocols the same.

### Port Categories

- **System/well-known ports:** the low port range reserved or registered for common services per IANA conventions and system policy.
- **Registered ports:** ports registered for specific applications/services.
- **Dynamic/private/ephemeral ports:** typically used for temporary client-side connections or private applications.

Exact boundaries and ephemeral ranges depend on registration conventions and OS configuration. Do not hard-code a single source port range across all platforms.

Some common examples:

| Service | Common Port | Protocol |
| --- | --- | --- |
| DNS | 53 | UDP and TCP |
| HTTP | 80 | Commonly TCP; variants/other protocols may differ |
| Traditional HTTPS | 443 | TCP |
| QUIC / HTTP/3 | Commonly 443 | UDP |
| SSH | 22 | TCP |

These ports are common conventions and do not guarantee every server uses the exact default port.

## 4. What Is an Endpoint?

A **network endpoint** is a communication point identified by the required address and protocol information. In the case of an IP socket, a common description is:

~~~text
transport protocol + IP address + port
~~~

Example:

~~~text
TCP, 203.0.113.10, port 443
UDP, 203.0.113.10, port 443
~~~

The two endpoints above are different because the transport protocols differ.

### What Tuple Identifies a TCP Connection?

A TCP connection is typically distinguished by a four-tuple:

~~~text
source IP
source port
destination IP
destination port
~~~

The TCP protocol provides the context for this four-tuple. Therefore, a client host can open multiple connections to the same server IP and port by using different source ports.

In practice, network namespaces, interfaces, NAT, proxies, and tunnel layers can complicate how endpoints are seen. The four-tuple above is a useful foundational model for understanding TCP sockets.

### Addresses in IPv6 and URLs

When writing an IPv6 address together with a port in endpoint or URL syntax, the address is typically enclosed in square brackets to distinguish IPv6 colons from the port separator.

~~~text
https://[2001:db8::25]:443/
~~~

If the brackets are omitted, a parser may be unable to determine which part is the address and which part is the port.

## 5. What Is Name Resolution?

**Name resolution** is the process of translating a name used by an application into address or identifier information that the system can use to continue communicating.

For Internet hostnames, DNS is the common mechanism. However, operating system name resolution may combine multiple sources:

- Application or library caches.
- Local `hosts` file.
- Resolver configuration and search domains.
- Network or organizational DNS resolvers.
- Local resolution mechanisms such as mDNS in some networks.
- Platform-specific service discovery mechanisms.

Therefore, an OS-level name lookup call does not necessarily send a DNS query over the network in every case.

### Name Resolution Is Not Connecting

~~~mermaid
flowchart TD
    A["Application has hostname"] --> B["Name resolution"]
    B --> C["One or more IPs"]
    C --> D["Select address and route"]
    D --> E["Create socket and connect"]
    E --> F["Establish transport"]
    F --> G["TLS / application protocol if needed"]
~~~

DNS may return a valid address, yet the connection can still fail due to routes, firewalls, server down, closed port, proxy, or TLS errors.

## 6. How DNS Works Conceptually

DNS is a hierarchical, distributed domain name system. A resolver can find an answer from cache or by querying DNS servers along the hierarchy.

Common roles:

- **Stub resolver:** component on the user/application machine that sends resolution requests to a configured resolver.
- **Recursive resolver:** receives requests on behalf of the client and finds the answer, typically leveraging caching.
- **Root name server:** points to the server managing the next top-level namespace.
- **TLD name server:** points to the authoritative server for a specific domain.
- **Authoritative name server:** provides authoritative DNS data for its zone.

~~~mermaid
sequenceDiagram
    participant A as Application / stub resolver
    participant R as Recursive resolver
    participant Root as Root DNS
    participant TLD as TLD DNS
    participant Auth as Authoritative DNS
    A->>R: Look up api.example.test
    R->>Root: Query server managing .test
    Root-->>R: Referral to TLD server
    R->>TLD: Query server for example.test
    TLD-->>R: Referral to authoritative server
    R->>Auth: Query record for api.example.test
    Auth-->>R: Return A/AAAA or CNAME
    R-->>A: Return result and TTL
~~~

The diagram illustrates a recursive lookup when the cache does not yet have data. In practice, root/TLD/authoritative records may already be cached; DNS can also involve delegation, CNAME chains, DNSSEC, and many other optimizations. Clients typically only ask the recursive resolver rather than contacting each tier themselves.

## 7. Common DNS Records

| Record | Function | Example Meaning |
| --- | --- | --- |
| **A** | Maps hostname to IPv4 address | api.example.test → 192.0.2.25 |
| **AAAA** | Maps hostname to IPv6 address | api.example.test → 2001:db8::25 |
| **CNAME** | Alias pointing to another canonical name | www.example.test → edge.example.test |
| **NS** | Indicates authoritative name servers for a zone | Zone is served by declared NS records |
| **MX** | Indicates mail servers receiving email for a domain | Mail exchanger |
| **TXT** | Contains text data for application/policy purposes | SPF, domain verification, or metadata |
| **SRV** | Publishes host/port for a service by service name and transport | Service discovery in supporting systems |
| **PTR** | Reverse lookup from address to name via reverse DNS | IP → declared hostname |

A typical application connecting to a hostname may need A and AAAA records. CNAME does not contain the final address; the resolver continues following the target name to retrieve the appropriate record.

SRV is not automatically used by every connection API. The application or protocol must know how to look up and interpret this record.

### One Hostname Can Have Multiple Answers

A hostname can return:

- Multiple IPv4 addresses.
- Multiple IPv6 addresses.
- Both A and AAAA records.
- Different addresses depending on location, resolver, time, or DNS policy.

This supports load balancing, redundancy, CDNs, and dual-stack deployments. However, the application still needs to choose an address and handle cases where one address cannot be connected to.

## 8. DNS Cache and TTL

Resolvers typically cache DNS answers to reduce latency and query volume. **TTL (time to live)** indicates how long a record may be cached according to the value published by DNS before needing refresh per resolver policy.

Caches can exist in multiple places:

- Application or HTTP library.
- Stub resolver or local DNS service.
- Network recursive resolver.
- DNS forwarders or intermediate infrastructure.

Therefore, DNS changes are not necessarily visible to every client immediately. A client may still hold old results until the TTL expires or caches are refreshed; some applications also enforce their own cache policies.

### Negative Caching

Resolvers can also cache negative responses such as a nonexistent name (NXDOMAIN) or no data for the queried record type (NODATA), according to TTL and related rules. Consequently, right after creating a new record, some clients may still receive a cached negative result for a period of time.

### TTL Is Not Server Lifespan

DNS TTL does not tell you how long a server will stay alive, nor does it guarantee an address will keep working throughout the TTL. It is a caching guideline for DNS data; connecting to the IP can still fail at any time.

## 9. DNS Can Vary by Environment

The same hostname can yield different results because of:

- Split-horizon DNS: internal networks and the public Internet return different addresses.
- VPN: changes resolvers, search domains, or routes.
- GeoDNS/CDN: returns addresses close to the client or based on resolver location.
- Load balancing: returns a set of addresses or changes their order.
- Hosts file: overrides DNS results per system configuration.
- Search suffixes: short names may have search domains appended.
- Caching: older results remain valid per cache policy.

For example, `api.internal.example.test` might only resolve inside a corporate network or when a VPN is active. Failing to resolve outside that network does not necessarily mean public DNS is broken.

### DNSSEC, DoT, and DoH

These three concepts solve different problems:

- **DNSSEC:** enables verifying the authenticity and integrity of DNS data along a chain of trust; it does not encrypt query contents.
- **DNS over TLS (DoT):** transmits DNS queries over a TLS connection to a resolver, protecting the channel between client and resolver.
- **DNS over HTTPS (DoH):** sends DNS queries over HTTPS to a resolver.

DoT/DoH protects the transport channel to the resolver but does not itself prove the DNS answer originated legitimately under DNSSEC. DNSSEC authenticates data but does not hide queries. These mechanisms can be used in combination.

## 10. From Hostname to Address: What Must the Application Do?

A network library typically performs these conceptual steps:

1. Parse the URL or endpoint configuration.
2. Determine the hostname, port, scheme, and appropriate transport.
3. Call the name resolver to obtain one or more addresses.
4. Filter or sort addresses according to IPv4/IPv6 policy, routes, and support capabilities.
5. Create a socket with the corresponding address family and transport protocol.
6. Bind a source address/port if required by the application; otherwise, the OS usually chooses an appropriate source port when connecting.
7. Execute connect or initialize connectionless communication depending on transport.
8. Perform TLS or other security setup if required by the protocol.
9. Exchange data according to the application protocol.

Not every application writes these steps manually. HTTP libraries, database drivers, or networking runtimes may handle most of the work.

## 11. Bind, Listen, and Connect

Three common socket operations:

| Operation | Role | Typical Caller |
| --- | --- | --- |
| **bind** | Attaches a socket to a specific or wildcard local address/port | Server; sometimes client wanting a specific interface/source port |
| **listen** | Places a bound TCP socket into a state awaiting incoming connections | TCP server |
| **connect** | Requests establishing a connection to a remote endpoint, or sets a default peer for a datagram socket per API | Client |

### TCP Server

~~~text
Create socket
    -> bind(local address, port)
    -> listen()
    -> accept() when a connection arrives
    -> read/write data
~~~

A server typically binds a fixed port so clients know where to connect. Binding to a wildcard address can allow accepting connections across multiple suitable interfaces; binding to a specific IP restricts the receiving interface/address.

### TCP Client

~~~text
Resolve hostname
    -> select remote IP
    -> create socket
    -> bind local endpoint if needed
    -> connect(remote IP, remote port)
    -> exchange data
~~~

If the application does not bind a local port, the OS typically chooses an appropriate source address and ephemeral port automatically based on routing and network configuration.

## 12. TCP: Establishing a Connection After Having an Address

Once the client has the remote IP and port, TCP needs to establish a connection. The common model is the three-way handshake:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: TCP connection established
~~~

The handshake establishes connection state and required TCP parameters. It does not mean the application has completed authentication, TLS handshaking, or business data exchange.

With traditional HTTPS, after the TCP handshake there is usually a TLS handshake before protected HTTP exchange occurs. HTTP/3 uses QUIC over UDP and integrates security setup into the QUIC protocol; it does not go through a TCP handshake.

### Connections Can Fail at Many Steps

- DNS fails to find an address.
- No route to the destination address.
- Firewall or security group drops packets.
- No server listening on the port.
- Server refuses or is overloaded.
- TCP handshake times out or is reset.
- TLS certificate, hostname validation, or handshake fails.
- Application protocol incompatibility.

Knowing only “connect failed” is insufficient to conclude DNS is wrong. You must identify which step failed.

## 13. UDP and QUIC: Not TCP Connections

UDP does not establish a connection with a handshake like TCP. An application can send datagrams to a destination address and port; calling connect on a UDP socket typically only sets a default peer and address filter for the socket's send/receive operations rather than performing a UDP handshake with the server.

UDP does not inherently guarantee:

- Packet delivery to the destination.
- Packets arriving in send order.
- Absence of duplicate packets.
- Congestion control or retransmission at the UDP layer.

Applications or protocols running on top must handle those requirements themselves if needed.

**QUIC** is a transport protocol running over UDP that provides mechanisms such as connection setup, encryption, streams, and congestion control at the QUIC layer. HTTP/3 uses QUIC. Thus, UDP port 443 can serve HTTP/3 while TCP 443 serves traditional HTTPS on the same hostname.

## 14. Choosing Between IPv4 and IPv6

If the resolver returns both A and AAAA records, the application must decide the order in which to try addresses. Some systems prefer IPv6, while others follow OS or library address-selection policies.

Influencing factors:

- Whether an address has a working route.
- Machine interfaces and IPv4/IPv6 configuration.
- Firewalls and network policies.
- Connection latency to each address.
- Order of addresses returned by the resolver.
- Client preference and fallback policies.

### Happy Eyeballs

Happy Eyeballs is a family of techniques that helps dual-stack clients avoid waiting too long when one address family performs poorly. The common idea is to attempt IPv6 and IPv4 addresses with coordinated ordering/delays; once one connection succeeds, the client uses that connection and cancels unnecessary remaining attempts.

~~~mermaid
flowchart TD
    A["Receive IPv6 and IPv4 list"] --> B["Sort by policy"]
    B --> C["Try preferred address"]
    C --> D{"Connection succeeded?"}
    D -->|Yes| E["Use successful connection"]
    D -->|Not yet, delay threshold exceeded| F["Try address from other family"]
    F --> G{"A connection succeeded?"}
    G -->|Yes| E
    G -->|No| H["Keep trying / fail on deadline"]
~~~

Not all clients implement the exact same algorithm or delay intervals. Do not hand-roll connection racing logic if the library/runtime already provides a tested mechanism.

## 15. How Do NAT, Firewalls, Proxies, and Routes Affect Connections?

DNS returns a destination address, but the actual path still depends on the network:

- **Routing:** routing tables decide which interface/gateway packets are sent through.
- **Firewall:** policies can allow or block traffic by address, port, protocol, and connection state.
- **NAT:** intermediate devices can translate source or destination addresses/ports when forwarding packets.
- **Proxy:** the client may connect to a proxy; the proxy itself connects to the destination hostname.
- **VPN/tunnel:** alters routes and may also change resolvers.
- **Load balancer:** one IP/hostname can represent many backends.

With an HTTP proxy, depending on mode, the hostname may be resolved on the client or on the proxy. If the proxy receives a hostname in a CONNECT request or HTTP request, the proxy may perform name resolution itself. Therefore, DNS results on the client machine are not always the backend address used by the final connection.

## 16. Common Errors and How to Distinguish Them

| Symptom | Possible Failing Layer | Investigation Direction |
| --- | --- | --- |
| Hostname fails to resolve | Hosts/resolver/DNS/search domain | Check name, resolver, records, VPN, and cache |
| Resolves to stale IP | DNS cache/TTL or application cache | Compare resolvers, TTL, and client cache |
| Name resolves, but connect times out | Route/firewall/server/network | Check routes, reachability, firewall, and server |
| Connection refused | Destination may be reachable, but no listener or rejected | Check service bind/listen, port, and policy |
| IPv6 fails, but IPv4 works | Route/firewall/dual-stack selection | Check AAAA, IPv6 routes, and fallback |
| Connects, but TLS fails | TLS/certificate/SNI/hostname | Check cert names, trust chain, and system clock |
| Fails only when VPN is on | Resolver, route, split DNS, or VPN policy | Compare configs before/after VPN |
| Client sees a different IP than another host | GeoDNS, different resolver, split-horizon, or cache | Compare resolver source and access network |
| Proxy works, but direct connection fails | Network policy or proxy-side resolution | Check proxy config and where DNS lookup occurs |

### Diagnostic Sequence

1. Confirm the hostname, scheme, and port are correct.
2. Check name resolution in the exact environment running the application.
3. Record all A/AAAA/CNAME records and TTLs returned by the resolver.
4. Determine which address the application actually selected.
5. Check the route and interface being used.
6. Check TCP/UDP and the destination port according to the protocol.
7. Check listeners, firewalls, NAT, and proxies.
8. If transport is established, check TLS and the application protocol.
9. Compare results across local machine, container, server, and VPN network if applicable.

Do not simply run a DNS command on a development machine and conclude that an application in a container or production receives the same result. Resolvers and network namespaces may differ.

## 17. Security and Reliability in Name Resolution

Domain names and addresses can change over time or across environments. Applications must watch out for:

- **Hostname validation:** when using TLS, validate the service name against the certificate instead of trusting only the resolved IP address.
- **DNS rebinding:** do not assume a hostname always points to the same set of addresses; systems accepting requests targeting untrusted hostnames must check the destination address and access policy at connection time.
- **Cache lifetime:** caching too long can keep stale addresses; caching too briefly increases queries and resolver dependency.
- **Redirects and retries:** each redirect or retry may lead to a different hostname/address; reapply security policies.
- **Proxy trust:** know clearly whether DNS is resolved at the client or proxy, and the proxy authentication policy.
- **Private/internal address policy:** public services must validate destination addresses after resolution if there is risk of being abused to access internal resources.

DNSSEC, TLS, and network policies address different parts of reliability. No single mechanism replaces authenticating service identity and checking access permissions.

## 18. Comprehensive Examples

### Example A — Application Calling an API by Hostname

An application needs to call `api.example.test` over HTTPS:

1. Parse the URL and determine default port 443.
2. Resolver looks up A/AAAA, possibly using cache.
3. Client chooses an address according to dual-stack policy.
4. OS chooses route and source address/port.
5. Client establishes TCP to IP:443.
6. TLS validates certificate against hostname `api.example.test`.
7. Application sends HTTP request.

If DNS succeeds but TCP times out, the fault may lie in routing/firewall/server. If TCP succeeds but TLS reports a name mismatch, inspect the certificate and hostname validation.

### Example B — Internal-Only Service

Hostname `database.service.local` only resolves when VPN is active. The VPN provides internal resolvers and search domains. When VPN is off, the client may fail to resolve the name or resolve it to a different result.

This may be expected configuration behavior. Inspect the resolver and routes of the application's runtime environment rather than assuming public DNS should know this hostname.

### Example C — One Hostname Returning Multiple Addresses

`api.example.test` returns two IPv4 addresses and two IPv6 addresses. The client may try one address first, fall back to another, or use Happy Eyeballs. One unresponsive IP does not necessarily make the entire service unreachable.

The application should have an overall deadline and per-address attempt time limits; if trying sequentially without bounds, a request could be prolonged by a single failing address.

### Example D — TCP 443 and UDP 443

A hostname serves HTTPS over TCP 443 and HTTP/3 over QUIC/UDP 443. A firewall allows only TCP 443, so traditional HTTPS works while HTTP/3 cannot be established. The client may fall back to TCP if the implementation supports it.

Checking “is port 443 open” without specifying TCP or UDP is insufficient.

## 19. Practical Principles

1. **Separate name, IP, port, and protocol:** each component answers a different question.
2. **Do not equate DNS with connecting:** successful resolution only supplies target information.
3. **Account for multiple addresses:** a hostname may have multiple A/AAAA records and results can change.
4. **Understand cache and TTL:** results across machines or resolvers can differ.
5. **Use appropriate resolver APIs:** let the OS/runtime handle hosts, search domains, and network policies when needed.
6. **Distinguish bind/listen/connect:** servers and clients have different endpoint roles.
7. **Account for ephemeral ports:** clients usually do not need to pick a fixed source port manually.
8. **Specify TCP or UDP:** the same port number does not mean the same transport.
9. **Set deadlines and fallbacks:** handle multiple addresses, IPv4/IPv6, and transient errors with bounds.
10. **Validate hostnames:** TLS must verify service identity against the expected name.
11. **Test in the right environment:** containers, VPNs, proxies, and production may use different resolvers/routes than a dev machine.
12. **Diagnose layer by layer:** resolver → address selection → route → transport → TLS → application protocol.

## 20. Self-Check Exercises

**Question 1.** How do hostname, IP address, and port differ in role?

**Answer hint:** Hostname is the service identifier name; IP enables routing at the network layer; port identifies the socket/service at the transport layer.

**Question 2.** Does DNS returning an IP address mean connecting to the service will succeed?

**Answer hint:** No. Routing, firewall, listener, transport handshake, TLS, and application protocol can still fail.

**Question 3.** How do A and AAAA records differ?

**Answer hint:** A maps a name to an IPv4 address; AAAA maps a name to an IPv6 address.

**Question 4.** What does DNS TTL mean?

**Answer hint:** It indicates how long DNS data may be cached per resolver policy; it does not guarantee the server or IP stays operational during that time.

**Question 5.** Why might the same hostname resolve differently on two machines?

**Answer hint:** Resolvers, caches, hosts files, VPNs, split-horizon DNS, search domains, GeoDNS/CDN, or query times may differ.

**Question 6.** Does a client need to manually pick a local port for every TCP connection?

**Answer hint:** Usually no. If no local endpoint is bound, the OS typically chooses an appropriate source address and ephemeral port automatically.

**Question 7.** Does calling connect on a UDP socket perform a UDP handshake with the server?

**Answer hint:** No. It typically sets a default peer/address filter for the socket; UDP has no connection handshake like TCP.

**Question 8.** Why can TCP 443 work while UDP 443 fails?

**Answer hint:** A firewall or route may allow TCP while blocking UDP; the two protocols have separate states and policies.

**Question 9.** If a hostname resolves but TLS reports a certificate name mismatch, what should be checked?

**Answer hint:** Check the URL hostname, SNI, certificate SAN/trust chain, proxies or load balancers, and the service's certificate configuration.

## 21. Key Takeaways

To connect to a service, a program typically needs to determine **hostname, IP address, port, and transport protocol**. DNS or the name resolver translates names into one or more addresses; results can be affected by records, TTL, caching, hosts files, VPNs, split-horizon DNS, and resolver location. A single hostname does not necessarily map to a single IP or a single server.

After resolution, the client still must select an address, determine the route, create a socket, and establish TCP or appropriate UDP/QUIC communication; TLS and the application protocol may follow. **Successful name resolution does not prove an endpoint is reachable**, and the same port number does not mean TCP and UDP are the same service. When diagnosing, step sequentially through resolver, selected address, route, transport, TLS, and application.
