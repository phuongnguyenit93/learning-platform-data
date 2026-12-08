# DNS: Namespace, Recursive Queries, and Authoritative Resolution

When an application connects to `www.example.com`, it usually needs to know the corresponding IP address before it can open a network connection. DNS (Domain Name System) provides a hierarchical naming system and a distributed protocol to look up records associated with that name. DNS allows humans to use memorable names while computers continue to route and exchange data using IP addresses.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, DNS is a classic example of how a network-based application protocol, caching, and multiple servers coordinate. Its hierarchical structure enables the division of administrative authority; caching reduces latency and load; and recursive queries alongside authoritative resolution demonstrate how a request from an application can traverse multiple administrative domains.

## 1. What problem does DNS solve?

IP addresses are suitable for routing, but they are hard to memorize and can change when a service switches servers or providers. DNS creates a more stable naming layer for applications to look up addresses and many other types of information.

For example, when a user enters `www.example.com` into a browser, the system may need to query DNS for an `A` (IPv4) or `AAAA` (IPv6) record. The browser then uses the returned address to establish a connection. DNS does not transmit web page content; it answers questions about names and associated data.

DNS has several key characteristics:

- **Hierarchical:** the namespace is organized as a tree from the root down to subdomains.
- **Delegated:** each organization can manage a zone and delegate authority for subzones.
- **Distributed:** data resides across many name servers; there is no single database storing and serving all names.
- **Cached:** resolvers store answers for a period of time to reduce repeated queries.
- **Diverse records:** DNS stores IP addresses, name servers, mail servers, aliases, and many other types of service data.

## 2. Hierarchical namespace

The DNS namespace is a tree. Each node has a label; the full name of a node is formed by concatenating the labels from that node up to the root, from left to right.

For example, with the name `api.sales.example.com.`:

- `.` is the root of the entire namespace.
- `com` is the top-level domain (TLD).
- `example` is a direct subdomain of `com`.
- `sales` is a subdomain of `example`.
- `api` is the host or service name under `sales`.

The trailing dot represents the root. Therefore, `api.sales.example.com.` is an absolute fully qualified domain name (FQDN). When the trailing dot is omitted, many tools still interpret the name as absolute in normal query contexts; however, in zone files and DNS configurations, the trailing dot clearly distinguishes an absolute name from a name relative to `$ORIGIN`.

DNS names are case-insensitive: `WWW.EXAMPLE.COM` and `www.example.com` are the same name. Each label is limited to 63 octets; the entire name is limited to 255 octets in wire-encoded format. Internationalized Domain Names (IDNs) are represented in DNS using an ASCII-compatible encoding (A-label), usually prefixed with `xn--`.

### How do a domain and a zone differ?

These two concepts are related but not identical:

- **Domain:** a node in the name tree along with all names beneath it.
- **Zone (DNS administrative area):** a portion of the namespace served by an administrative entity with authoritative DNS data.

A domain can be managed in a single zone, or divided into multiple zones when a branch is delegated to another organization or system. For example, the `example.com.` zone can delegate `sales.example.com.` to a separate administrative group. In that case, the authoritative server for `example.com.` stores delegation information, while data inside `sales.example.com.` is managed by the child zone's servers.

The boundary between a parent zone and a child zone is called a zone cut. The parent zone publishes `NS` records pointing to the child zone's name servers. If a delegated name server's name resides inside the child zone itself (e.g., `ns1.sales.example.com.`), a resolver may need that server's address to continue querying. The parent zone then typically provides additional `A` or `AAAA` glue records to break this circular dependency.

## 3. Name servers and resolver roles

A name resolution request typically passes through several components:

1. **Stub resolver:** the client-side component, usually inside a system library or OS DNS service. It receives requests from applications and sends queries to a configured resolver.
2. **Recursive resolver:** a server providing recursive resolution service for clients. It can answer from cache or query other DNS servers itself to find the result.
3. **Root name server:** a server authoritative for the root zone `.`. It points the way to the corresponding TLD servers.
4. **TLD name server:** a server authoritative for a zone such as `.com` or `.vn`; it answers or points to the authoritative server of a domain registered beneath it.
5. **Authoritative name server:** a server holding authoritative data for a specific zone and answering based on that zone's data.

Recursive resolvers and authoritative name servers serve different purposes. A recursive resolver finds answers on behalf of clients and usually caches results. An authoritative server provides data for the zones it manages; it does not need to perform recursion for every external query.

A provider may operate both a recursive resolver service and authoritative DNS, but they remain two distinct logical roles. When configuring a server, it is necessary to know which role the service provides and whether recursion is permitted from clients.

## 4. Resource Records

DNS stores data as resource records (RRs). A basic RR has the following fields:

| Field | Meaning |
|---|---|
| Owner name | The name the record describes |
| TTL | The time in seconds a resolver may cache the record |
| Class | Data class; most commonly `IN` (Internet) |
| Type | Type of information, e.g., `A`, `AAAA`, `NS`, `MX` |
| RDATA | The record's data payload, depending on the RR type |

Common record types:

| Type | Purpose | Data example |
|---|---|---|
| `A` | Maps a name to an IPv4 address | `192.0.2.80` |
| `AAAA` | Maps a name to an IPv6 address | `2001:db8::80` |
| `CNAME` | Creates an alias pointing to another canonical name | `web.example.net.` |
| `NS` | Specifies an authoritative name server for a zone | `ns1.example.com.` |
| `SOA` | Contains administrative and version info for a zone | Primary NS, admin email in DNS name format, serial, and timers |
| `MX` | Specifies a mail exchanger for a domain, with priority | `10 mail.example.com.` |
| `TXT` | Stores text data for application-specific purposes | Verification strings or email policies |
| `PTR` | Maps an address in reverse DNS space back to a name | `host.example.com.` |
| `SRV` | Advertises a server for a service, with priority, weight, port, and target | `10 20 5060 sip.example.com.` |

`A` and `AAAA` are the standard records for address lookup. `CNAME` indicates that this name is an alias for another name; the resolver must continue resolving the target name to obtain the final data. Under standard DNS rules, an owner name with a `CNAME` cannot simultaneously hold other ordinary record types. Because a zone apex must have `SOA` and `NS` records, a standard `CNAME` cannot be placed at the zone apex.

### Partial zone data example

The following illustration describes several records in the `example.com.` zone. The addresses belong to documentation ranges per RFC 5737 and RFC 3849, not real public server addresses.

```dns
$ORIGIN example.com.
$TTL 3600

@       IN  SOA ns1.example.com. hostmaster.example.com. (
                2026112901 ; serial
                3600       ; refresh
                900        ; retry
                1209600    ; expire
                300        ; negative caching TTL field
        )

@       IN  NS      ns1.example.com.
@       IN  NS      ns2.example.com.
ns1     IN  A       192.0.2.53
ns2     IN  A       192.0.2.54
@       IN  MX  10  mail.example.com.
mail    IN  A       192.0.2.25
www     IN  A       192.0.2.80
www     IN  AAAA    2001:db8::80
blog    IN  CNAME   sites.example.net.
```

In the `SOA` record, the serial helps secondary servers recognize when the zone has been updated. `refresh`, `retry`, and `expire` control how secondary servers check and maintain their copy of the zone. The final field participates in determining the cache duration for negative responses according to negative caching rules; the effective TTL for a negative response is calculated by DNS rules rather than simply being the default TTL applied to all RRs.

## 5. DNS queries and two exchange modes

A DNS query contains the queried name (`QNAME`), record type (`QTYPE`), and class (`QCLASS`). For example, an application wanting the IPv4 address of `www.example.com.` queries type `A`; if it needs IPv6, it queries `AAAA`.

A DNS message has a header containing a transaction ID, flags, and item counts for the sections. The question section holds the query; a response may contain answer, authority, and additional sections. Records in the additional section often provide supporting data, such as glue addresses for delegated name servers.

### Recursive query

In a recursive query, the client asks the resolver to return either the final answer or a resolution error. The client does not have to query root, TLD, and authoritative servers itself. The stub resolver typically sets the `RD` (Recursion Desired) bit to indicate this request.

If a valid answer exists in cache, the recursive resolver can answer immediately. If not, it finds the answer itself by contacting other DNS servers. After receiving the result, the resolver replies to the client and usually caches appropriate RRs for subsequent queries.

### Iterative query

In an iterative query, the queried server returns the data it knows, or a referral pointing to servers closer to the authoritative zone. The querying party decides which server to query next.

For example, a root server does not need to know the address of every domain. For the query `www.example.com.`, it can return the list of `.com` NS records and necessary glue. The resolver then queries a `.com` server, receives a referral to `example.com.`, and then queries the authoritative server for `example.com.`.

Thus, a commonly confused point is: **clients typically use recursive queries to a recursive resolver, while the recursive resolver typically uses iterative queries to the authoritative server hierarchy**. This common deployment pattern keeps clients simple and distributes responsibility according to the DNS structure.

## 6. How does authoritative resolution work?

Suppose a client needs the IPv4 address of `www.example.com.` and the recursive resolver does not have the result cached. A typical resolution flow is as follows:

```mermaid
sequenceDiagram
    participant C as Stub resolver
    participant R as Recursive resolver
    participant Root as Root server
    participant TLD as .com server
    participant Auth as Authoritative server
    C->>R: Query A www.example.com (RD=1)
    R->>Root: Query A www.example.com (iterative)
    Root-->>R: Referral: .com NS (+ glue if needed)
    R->>TLD: Query A www.example.com
    TLD-->>R: Referral: example.com NS (+ glue if needed)
    R->>Auth: Query A www.example.com
    Auth-->>R: Authoritative answer: A 192.0.2.80
    R-->>C: Final answer (cached per TTL)
```

The steps can be explained as follows:

1. The stub resolver sends a recursive query to its configured recursive resolver, such as an ISP, enterprise, or public DNS resolver.
2. The resolver checks its cache. If no valid RR exists, it starts from the root or uses cached delegation information to query an appropriate server.
3. The root server returns a referral to the `.com` TLD name servers. The referral typically contains `NS` RRs; `A`/`AAAA` glue may appear in the additional section when needed to locate the name server's address.
4. The resolver queries a `.com` server. The TLD server returns a referral to the authoritative name servers of `example.com.`.
5. The resolver queries the authoritative server of `example.com.`. This server looks up the zone data and returns the `A` RR if the name has one.
6. The resolver returns the answer to the stub resolver and caches the data according to its TTL. The application receives the address to continue connecting.

Root and TLD servers usually return referrals rather than the final web server address. The authoritative server of the zone holding the record is the source that returns the original data for that name. If `www.example.com.` is a CNAME, the authoritative server returns the CNAME; the resolver continues resolving the target name until it gets a suitable result or encounters an error.

### Delegation and glue records

Suppose `example.com.` delegates to `ns1.example.com.`. To query `ns1.example.com.`, the resolver needs to know that name server's IP address. If it had to query the authoritative server of `example.com.` to learn that address, the resolver would fall into a circular dependency: needing the server to find the server's own address.

The parent zone can publish glue records for name server names located inside the child zone. Glue is auxiliary data helping the resolver reach the delegated server; it does not replace the authoritative address records residing in the child zone. The resolver can verify or update this address by querying the child zone's authoritative server once contact is established.

### Important flags in a DNS response

Several flags help interpret query results:

| Flag | Name | Meaning |
|---|---|---|
| `RD` | Recursion Desired | The querying party requests recursive processing |
| `RA` | Recursion Available | The server indicates it provides recursion |
| `AA` | Authoritative Answer | The answer is marked as authoritative for the queried name |
| `TC` | Truncated | The response was truncated; the querying party may need to retry over TCP |
| `AD` | Authenticated Data | The resolver confirms the data passed its DNSSEC validation |

`RD` reflects the client's request; `RA` reflects the server's recursion capability. `AA` indicates the authority of the answer, not that the server performed recursion. A recursive resolver answering from cache normally does not set `AA`, even though the data originally came from an authoritative server. `AD` is only meaningful in the context of a resolver performing DNSSEC validation where the client trusts that resolver.

## 7. Caching, TTL, and negative responses

If every query had to go from root to authoritative server, DNS would generate many round trips and increase load on the distributed system. Caching allows recursive resolvers to keep RRs for a period of time and reuse results.

**TTL (Time To Live)** is the duration in seconds that an RR may be cached. When a resolver caches an RR, it decrements the TTL over the storage duration. When the TTL expires, the resolver must fetch the data again before continuing to use it as a fresh answer.

TTL creates a trade-off:

- A long TTL reduces repeated queries and often lowers latency, but changes on the authoritative zone can take longer to reflect in caches.
- A short TTL helps changes become visible sooner, but increases query volume and load on resolvers and authoritative servers.

Changing a record on an authoritative server does not immediately purge cached copies everywhere. If an old RR still has remaining TTL, some users may continue receiving the old value until the cache expires. During a service migration, administrators typically lower the TTL beforehand, wait for the old TTL to expire, and only then change the address; after stabilizing, they can raise the TTL again.

Resolvers also cache negative responses:

- **NXDOMAIN:** the queried name does not exist according to authoritative data.
- **NODATA:** the name exists, but has no RRset of the queried type. The response usually has status `NOERROR` while the answer section lacks the requested record type; the SOA in the authority section helps determine negative caching.

Negative caching reduces repeated queries for non-existent names or absent RR types. Under DNS negative caching mechanisms, the cache duration for a negative response is determined from the SOA's TTL and the SOA MINIMUM field according to standard rules. This also explains why a newly created record may still fail to resolve immediately if a resolver previously cached an NXDOMAIN.

Beyond the recursive resolver's cache, the operating system, browser, or application may maintain separate caches. When diagnosing issues, it is important to identify which cache is answering and whether caches need to be flushed or allowed to expire.

## 8. DNSSEC: authenticating DNS data

Traditional DNS does not inherently provide cryptographic proof that a received RR truly matches data authorized by the zone owner. Attackers can attempt to spoof responses or poison caches to make users receive wrong addresses.

DNSSEC adds digital signatures and a chain of trust to DNS data:

- `DNSKEY` publishes the zone's public key.
- `RRSIG` contains the signature for an RRset.
- `DS` in the parent zone creates a verifiable link to the child zone's key.
- `NSEC` or `NSEC3` provides verifiable proof that a name or RRset does not exist.

A validating resolver starts from a trust anchor, typically the DNSSEC root key, and verifies the chain from root through parent zones down to the child zone. When signatures and links are valid, the resolver can mark the data as authenticated. If data cannot be validated, a validating resolver usually returns an error instead of accepting forged data.

DNSSEC provides origin authentication and integrity for DNS data; it **does not encrypt** query contents and does not hide domain names from on-path observers. Nor does DNSSEC prove that content at the IP address is safe or trustworthy; it proves that the DNS data was signed by a trusted key chain.

## 9. How does DNS use UDP, TCP, and encrypted protocols?

Traditional DNS uses port 53 over both UDP and TCP:

- UDP is commonly used for regular queries and responses because of low setup overhead.
- TCP is used when large responses must be transmitted or when a UDP response is marked `TC`; TCP is also used for operations such as zone transfers.
- EDNS(0) allows peers to advertise extension capabilities, including the UDP payload size a receiver can accept. If a response is still too large or cannot be suitably transmitted over UDP, the resolver can retry over TCP.

Modern DNS also offers transport encryption options:

| Protocol | How it works | Key significance |
|---|---|---|
| DNS over TLS (DoT) | Encapsulates DNS in TLS, typically using port 853 | Encrypts exchanges between client and resolver |
| DNS over HTTPS (DoH) | Sends DNS messages over HTTPS | Allows DNS to traverse HTTPS infrastructure, typically on port 443 |
| DNS over QUIC (DoQ) | Transports DNS over QUIC | Provides a QUIC-based encrypted DNS channel |

DoT and DoH protect the exchange between the client and the chosen resolver, but do not automatically encrypt every hop from the resolver to authoritative servers in traditional DNS. The resolver still sees the queried name. DNSSEC and encrypted DNS solve different problems: DNSSEC authenticates DNS data; DoT/DoH/DoQ protect the transport channel to the resolver.

## 10. Diagnosing DNS with practical tools

On Linux and macOS, `dig` is a useful tool for sending DNS queries and inspecting detailed responses. For example:

```bash
# Query IPv4 address
dig www.example.com A

# Query IPv6 address
dig www.example.com AAAA

# Query a specific recursive resolver
dig @1.1.1.1 www.example.com A

# Trace the resolution chain from the root
dig +trace www.example.com A

# Query an authoritative server directly without requesting recursion
dig @192.0.2.53 www.example.com A +norecurse

# Display DNSSEC information in the query
dig www.example.com A +dnssec

# Reverse lookup an IPv4 address
dig -x 192.0.2.80

# Force TCP
dig +tcp www.example.com A
```

In the examples, `192.0.2.53` is an illustrative address from a documentation range; replace it with the actual IP of an identified authoritative server. On Windows, `nslookup` can be used for quick checks:

```powershell
nslookup -type=A www.example.com
nslookup -type=NS example.com
nslookup www.example.com 192.0.2.53
```

When reading results, pay attention to statuses like `NOERROR` and `NXDOMAIN`, the answer, authority, and additional sections, the TTL, and header flags. With `dig +trace`, observe each referral to see whether resolution stops at root, TLD, or authoritative servers. When querying an authoritative server directly, `AA` is typically set when the answer comes from that zone's authoritative data.

### Common troubleshooting scenarios

| Symptom | Possible cause | How to check |
|---|---|---|
| Domain fails to resolve at all resolvers | Incorrect records, missing delegation, or zone not loaded | Check `SOA`, `NS`, `A`/`AAAA`, and `dig +trace` |
| One resolver returns old address, another returns new address | Cache TTL has not expired or authoritative servers are out of sync | Compare TTLs, query each authoritative server directly |
| Query receives `NXDOMAIN` right after creating a new name | Resolver holds negative cache or name was misconfigured | Inspect authoritative zone and wait for negative TTL expiration |
| Returns `SERVFAIL` | Upstream query failure, DNSSEC validation error, timeout, or authoritative server issue | Use `dig +trace`, `dig +dnssec`, compare other resolvers, and check authoritative status |
| Browser reaches site by IP but not by name | DNS error, resolver configuration, cache, or search suffix | Check name resolution at the OS and application levels |
| Resolves on one network but not another | Split-horizon DNS, VPN, firewall, or different resolver policies | Compare configured DNS servers and query from each network |

Do not conclude that every connection failure is a DNS failure. DNS may resolve the right address while a TCP/QUIC connection still fails due to routing, firewall rules, the target service, or TLS certificates. Inspect each layer: name resolution, address reachability, connection establishment, and application response.

## 11. DNS in distributed systems and service operations

DNS is distributed across both data and administrative responsibility. Root, TLD, and organizational zones are operated by many independent entities. Delegation lets each entity modify data within its own scope without a single central database updating every name on the Internet.

A zone usually has multiple authoritative name servers to improve availability. Secondary servers can receive copies of the zone via zone transfer mechanisms such as AXFR or IXFR. Large-scale DNS providers may also use anycast to advertise the same IP address from multiple points of presence; network routing directs queries to an appropriate location based on current paths.

DNS also supports several operational techniques:

- **Load distribution:** a name can have multiple address records; a resolver or client can choose one address from the result set. Actual selection depends on the resolver, client, and application.
- **Service redirection:** changing RRs to point a name to new infrastructure. TTL determines how long caches may retain the old address.
- **Internal and public separation:** split-horizon DNS can return different data depending on the network or resolver, such as internal hostnames resolving only inside a VPN.
- **Service discovery:** records like `SRV` publish target and port information for certain application protocols.

DNS is not a real-time server health check mechanism. If an address goes down, its DNS record can remain in caches until the TTL expires; automatically removing unhealthy servers requires a health check system and an appropriate record update mechanism. Similarly, having multiple `A`/`AAAA` addresses does not guarantee even load distribution across all clients.

In terms of performance, caching reduces query count and wait times; short TTLs enable faster changes at the cost of higher load; and multiple referral hops on cold caches increase initial latency. For reliability, maintain accurate delegation, multiple authoritative servers, zone sync monitoring, administrative account protection, and DNSSEC error monitoring if the zone is signed.

## 12. Connecting the concepts

When an application requests `www.example.com.`, the stub resolver forwards the question to a recursive resolver. The resolver uses its cache or traverses the root → TLD → authoritative hierarchy to find the RRs. Delegation lets a parent zone grant authority to a child zone; RRs supply the data; TTL governs caching duration; and DNSSEC enables verification of data authenticity.

These mechanisms connect directly to computer systems foundations:

- DNS uses transport protocols and network ports, so it can encounter timeouts, packet loss, fragmentation, or routing failures.
- DNS caching is a form of time-bounded temporary storage; it improves performance but introduces propagation delay when data changes.
- Delegation and authoritative servers exemplify separation of responsibilities in distributed systems.
- Multiple name servers, zone transfers, anycast, and DNSSEC contribute to availability and reliability.

When analyzing an incident, first determine **which resolver the client is querying**, **whether the resolver is answering from cache or an authoritative server**, and **which zone the name is delegated to**. These three questions usually quickly isolate configuration, caching, delegation, or DNS infrastructure issues.
