# DNS and the Name Resolution Process

When a learner opens `https://learn.academy.example/courses/71`, the browser must figure out **where to connect** before sending an HTTP request. Humans remember readable names, yet the network layer needs IP addresses and connection parameters. The **Domain Name System (DNS)** is the distributed system that looks up records tied to domain names—most notably mapping names to IPv4 and IPv6 addresses.

DNS is far more than a single lookup table sitting on every machine. It combines a **hierarchical namespace**, **zone delegation**, **authoritative servers**, **recursive resolvers**, **multiple caching layers**, **query/response protocols**, and defenses against errors, spoofing, and information leaks. One domain lookup can trigger queries across several servers—or **send zero traffic onto the Internet** when answers sit cached.

This lesson belongs to the **Networks and the Internet** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, tying together character/byte encoding, tree structures, lookup algorithms, caching, data correctness, OS processes, TCP/UDP, HTTP/TLS, and systems design. `.example` domains and IP blocks `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are **documentation examples only**, not live servers to probe.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain what problem DNS solves and distinguish **domain name**, **URL**, **IP address**, **port**, and **service**.
2. Describe the domain tree from the **root `.`**, TLDs, and **labels** down to **FQDNs** and **DNS zones**.
3. Distinguish **stub resolvers**, **recursive resolvers**, **caching resolvers**, and **authoritative name servers**.
4. Trace a full resolution step-by-step across **cache -> root -> TLD -> authoritative server**, including **delegation** and **glue** records.
5. Read common record types: **A, AAAA, CNAME, NS, SOA, MX, TXT, PTR, SRV, CAA, and HTTPS/SVCB**.
6. Understand how **TTL**, positive/negative caching, **NXDOMAIN**, **NODATA**, `SERVFAIL`, and timeouts shape real incidents.
7. Distinguish DNS over **UDP/TCP**, **EDNS(0)**, DNSSEC, DNS over TLS, and DNS over HTTPS.
8. Explain how DNSSEC validates authenticity and integrity of DNS data—and why **DNSSEC does not encrypt queries**.
9. Use `dig`, `nslookup`, `getent`, `Resolve-DnsName`, and Python `socket.getaddrinfo` for targeted diagnostics.
10. Design domain-based naming for web/API services while planning around IP migrations, CDNs, caching, DNS failures, and security risks.

## 1. What DNS Is—and What It Is Not

DNS is a distributed database and lookup protocol for **resource records (RRs)** organized by hierarchical names. Records can hold IP addresses, mail servers, authoritative name servers, DNSSEC keys, or service metadata.

### 1.1. A Domain Name Is Not Synonymous with One IP Address

A name such as `api.academy.example.` can:

- Hold **multiple A records** (IPv4) and **AAAA records** (IPv6).
- Point via **CNAME** to another canonical name before resolving to addresses.
- Return varying answers by time, client region, or authoritative routing policy.
- Exist with non-address records even when it has no A/AAAA records.

Conversely, one IP can host **many domain names**. HTTPS servers rely on higher-layer metadata such as SNI and HTTP `Host`/`:authority` to select the right certificate and application.

### 1.2. DNS Is Not a Search Engine

DNS does not search for pages containing "data structures exercises." It answers targeted lookups such as "what is the A record for this exact name?" per DNS rules. Web indexing belongs to search engines.

### 1.3. DNS Does Not Directly Return an Entire URL

Breaking down a URL:

```text
https://learn.academy.example:8443/courses/71?lang=vi
└scheme─┘└─────host─────────┘└port┘└────path/query─────┘
```

Normally, DNS resolves only the **host** (`learn.academy.example`). `https` picks the application protocol and TLS; `8443` sets an explicit port; `/courses/71?lang=vi` is parsed by the HTTP server. A/AAAA records hold none of those URL pieces.

Service-oriented records like **SRV** or **HTTPS/SVCB** can advertise endpoints or ALPN/transport hints where supported, yet **DNS never replaces URL parsing or HTTP**.

### 1.4. DNS Resolves Names—It Does Not Guarantee the Service Is Healthy

DNS returning a valid address never guarantees the server at that IP:

- Listens on the port the app needs.
- Isn't overloaded or under maintenance.
- Presents a TLS certificate valid for the hostname.
- Returns HTTP 200 instead of 404, 500, or 403.

Therefore, **DNS success ≠ TCP success ≠ TLS success ≠ HTTP success ≠ business success**.

## 2. Domain Structure: Root, Labels, and FQDNs

DNS organizes names as a tree whose labels are separated by dots:

```text
                          . (root)
                          │
                       example
                          │
                       academy
                      ┌───┴────────┐
                    learn         api
                      │
                    www (if any)
```

In `api.academy.example.`:

- The trailing `.` represents the **DNS root**.
- `example` sits directly under the root.
- `academy` is a child label under `example`.
- `api` is a child label under `academy.example.`.

Names read from **most specific label on the left** up toward the root on the right.

### 2.1. FQDNs and the Trailing Dot

A **Fully Qualified Domain Name (FQDN)** specifies an unambiguous absolute path from the DNS root, typically shown with a trailing dot:

```text
api.academy.example.
```

Browsers let users omit the trailing dot while still resolving the absolute name cleanly. Inside **zone files, DNS tools, and configs**, however, the trailing dot distinguishes an **absolute name** from a relative name that gets appended with `$ORIGIN`.

### 2.2. Relative Names and Search Suffixes

When a user types `printer` or `api`, the OS resolver may append local search suffixes—for example trying `api.internal.academy.example.`. Order and fallback behavior depend on **resolver policy, OS, and config**.

Never assume bare single-label queries go straight to the public root, and avoid relying on search suffixes for systems requiring reliable unambiguous service names.

### 2.3. Characters and Length Limits

In classic DNS wire format, each **label** is capped at **63 octets**, and an entire wire-encoded domain name is capped at **255 octets** (including length prefixes). Hostname syntax rules further restrict valid characters rather than allowing arbitrary symbols.

Traditional DNS matches ASCII letters case-insensitively (`Example.COM` matches `example.com`), though responses may preserve letter case under certain rules.

### 2.4. Internationalized Domain Names (IDNs)

Users may enter Unicode domains. Applications supporting **IDNA** normalize and encode eligible non-ASCII labels into ASCII-compatible Punycode prefixed with `xn--`.

Never write a naive `.lower()` or custom Unicode replacement and treat it as valid IDNA—normalization, validity rules, display policy, and homograph defenses require standard IDNA libraries.

## 3. Domain Tree vs. Zone Administrative Boundaries

A **domain** is a subtree of the global namespace. A **zone** is the concrete slice of DNS data managed together by a set of **authoritative servers** as an administrative delegation unit.

### 3.1. One Domain Can Span Multiple Child Zones

Example:

```text
academy.example.
├── learn.academy.example.
├── api.academy.example.
└── lab.academy.example.
    └── host1.lab.academy.example.
```

Admins can keep `learn` and `api` inside zone `academy.example.`, while **delegating** `lab.academy.example.` to separate authoritative name servers. Thus **zone** boundaries need not encompass the entire domain subtree.

### 3.2. Why Hierarchy Lets the Internet Scale

No single server stores every record on the Internet. Each server only needs to know **who to ask next** or serve the zone it holds authority over: root points to TLDs; TLDs point to delegated zones; authoritative servers answer for their zones.

**Distributed delegation** allows vast numbers of domains to operate independently.

### 3.3. Authoritative Does Not Automatically Mean Cryptographically Verified

An **authoritative** server answers per DNS delegation, which does not automatically mean responses are cryptographically signed. Data origin and integrity can be verified with **DNSSEC** when properly signed and validated—resolver validation policies still matter.

## 4. Components Involved in Name Resolution

| Component | Responsibility | Key Reminder |
| --- | --- | --- |
| **Application** | Requests endpoint addresses to connect | Usually calls OS/runtime APIs rather than querying root itself |
| **Stub resolver** | Receives app lookup, forwards to configured resolver | Offloads heavy recursive work to recursive resolvers |
| **OS/local caching resolver** | Applies hosts file, OS cache, search policy | Layering and cache rules differ across OSes |
| **Recursive resolver** | Answers recursively via cache or iterative queries | May enforce DNSSEC validation, filtering, or forwarding |
| **Root name servers** | Return delegations to TLD name servers | Do not store A/AAAA records for all websites |
| **TLD authoritative servers** | Return delegations for zones under that TLD | Return NS records and glue where needed |
| **Zone authoritative servers** | Return authoritative records for the zone | Do not normally perform recursion for outsiders |

### 4.1. Stub Resolvers Do Not Walk the Entire Tree

Calling `socket.getaddrinfo("learn.academy.example", 443)` in Python invokes the **OS/runtime name resolution layer**, which consults hosts files, local caches, DNS resolvers, or other configured sources—never querying root, TLD, and authoritative servers directly from Python code by default.

### 4.2. Recursive Resolvers Do the Heavy Lifting

A recursive resolver typically:

1. Checks valid cached answers.
2. Queries a root server if TLD servers aren't cached yet.
3. Follows delegation referrals down to TLD servers.
4. Follows referrals down to the zone's authoritative servers.
5. Collects answers, follows CNAMEs, or records negative responses.
6. Validates DNSSEC if configured, caches per TTL, and replies to the client.

When configured as a **forwarder**, it delegates recursive queries to an upstream resolver instead of walking the tree iteratively itself.

### 4.3. Authoritative DNS vs. Recursive DNS

**Authoritative** servers serve zone records they host. **Recursive** resolvers chase answers on behalf of clients and maintain caches. One software daemon can be configured for either role, yet separating the roles cleanly avoids operational bugs and security hazards.

Never expose an **open unauthenticated public recursive resolver** merely because you want to host authoritative DNS for your own domain.

## 5. End-to-End Sequence: From Website Name to IP Address

Suppose a browser needs the A record for `learn.academy.example.` with cold caches. This shows a **conceptual public DNS resolution flow** (`.example` is documentation-only, so no real live answer exists).

```mermaid
sequenceDiagram
    participant App as Browser / stub
    participant R as Recursive resolver
    participant Root as Root DNS
    participant TLD as TLD DNS
    participant Auth as Authoritative zone
    App->>R: A learn.academy.example. (recursive request)
    R->>Root: A learn.academy.example. (iterative)
    Root-->>R: Referral: TLD NS records
    R->>TLD: A learn.academy.example.
    TLD-->>R: Referral: zone NS records
    R->>Auth: A learn.academy.example.
    Auth-->>R: Answer: A 192.0.2.71; TTL
    R-->>App: Answer (per cache/validation policy)
```

### 5.1. Step 0 — Application Extracts Hostname

The browser parses the URL for the host. It may:

- Hit internal browser or OS caches.
- Apply proxy rules or private network policies.
- Query A, AAAA, and—where supported—**HTTPS/SVCB** records in parallel.

Hence **one page load rarely maps to exactly one UDP port 53 A query**.

### 5.2. Step 1 — Stub Sends Query to Recursive Resolver

The stub sends the **name, record type, class** (usually `IN`), and header flags to its configured recursive resolver—supplied by the OS, local network/ISP, corporate infrastructure, or user DoH/DoT settings.

### 5.3. Step 2 — Recursive Resolver Checks Cache

If a fresh A record sits in cache, the resolver returns it immediately. Otherwise, it reuses cached delegations (e.g., TLD servers) or starts from root servers as needed.

**Not every lookup hits root servers:** TLD and delegation NS entries typically stay cached for long intervals.

### 5.4. Step 3 — Root Refers to TLD

Root servers reply with **delegation NS records** (plus glue addresses if needed) pointing to the TLD servers—never storing individual website IPs.

### 5.5. Step 4 — TLD Refers to Delegated Zone

TLD servers return the NS delegation for the child zone, directing the resolver to the zone's authoritative servers.

### 5.6. Step 5 — Authoritative Server Answers

The authoritative server returns:

- Requested A/AAAA records.
- A CNAME directing the resolver to resolve the canonical target name.
- A **NODATA** or **NXDOMAIN** response with SOA authority metadata.
- DNSSEC signatures if requested and signed.

### 5.7. Step 6 — Resolver Caches & Replies; Client Connects

The resolver caches valid RRsets per TTL/policy and returns the answer to the stub. The application picks an IP, connects at the transport layer, and runs TLS/HTTP.

**DNS handles address discovery—not the TLS or HTTP session itself.**

## 6. Recursive vs. Iterative Queries: Who Walks the Tree?

Two query modes are contrasted:

- **Recursive query:** the client asks the resolver to return the final answer (or an error) rather than sending referrals back to the client.
- **Iterative query:** a DNS server returns the best answer it knows locally or a **referral** telling the querier which servers to ask next.

### 6.1. Typical Query Flow

```text
Stub ──(requests recursion)──► Recursive
                               │
                               ├─ asks Root (iterative)
                               ├─ asks TLD (iterative)
                               └─ asks authoritative (iterative)
Stub ◄──(final answer)───────── Recursive
```

An **authoritative server** routinely disables recursion (`RA=0`) for external clients—that matches its exact role.

### 6.2. The `RD` and `RA` Flags

In DNS headers:

- **`RD` (Recursion Desired):** client asks the server to recurse.
- **`RA` (Recursion Available):** server states whether it supports recursion.

Setting `RD=1` **does not force a server to recurse** if policy forbids it; authoritative servers reply with referrals or refuse recursion accordingly.

### 6.3. Recursive Forwarding

An office resolver can forward uncached queries to a corporate or ISP upstream resolver:

```text
Laptop → Local DNS → Upstream DNS → root/TLD/authoritative
```

Observing packets at one hop **never proves** the upstream resolver walked root/TLD directly—multiple forwarder and cache layers may sit upstream.

### 6.4. Why This Matters for Debugging

If the authoritative server returns the right A record when queried directly while a recursive resolver returns stale data, the issue lies in **caching, DNSSEC validation, or forwarding policy**—not the authoritative zone.

Conversely, flushing your laptop's local cache will never fix bad records hosted on the authoritative server.

## 7. Delegation, `NS`, and Glue: How Resolvers Descend Zones

**Delegation** is how a parent zone points resolvers to the **authoritative name servers of a child zone** via `NS` records at the zone cut.

### 7.1. A Circular Dependency Example

```text
academy.example.              parent zone
lab.academy.example.          delegated child zone
ns1.lab.academy.example.      name server inside child zone
```

If a resolver needs the IP of `ns1.lab.academy.example.` to query the `lab` zone, a chicken-and-egg loop arises:

```text
Want to query lab → need IP of ns1.lab
Want IP of ns1.lab → must query lab
```

### 7.2. Glue Solves the Bootstrap Loop

The parent zone includes **glue** address records in the Additional section for **in-bailiwick** name servers living inside the delegated zone:

```text
Parent referral:
  lab.academy.example.    NS    ns1.lab.academy.example.
  [glue] ns1.lab.academy.example. A 192.0.2.53
```

Glue gives the resolver **the IP needed to contact the child name server** without replacing authoritative records inside the child zone. Resolvers apply strict **bailiwick** rules before trusting or caching additional/glue records to prevent cache poisoning.

### 7.3. Not Every `NS` Requires Parent Glue

When a child zone's name servers live under an **out-of-bailiwick** domain outside that delegated zone, resolvers look up the NS hostname via its own hierarchy. Exact NS/glue setup follows registry and DNS operator rules.

### 7.4. Delegation Is Not `CNAME`

**`NS` at a zone cut** delegates administrative control to name servers. **`CNAME`** aliases one domain name to another inside DNS data. They do completely different jobs:

- Delegation: **where to find the authoritative servers**.
- `CNAME`: **which canonical name to look up instead**.

Replacing a delegation `NS` record with a `CNAME` breaks zone delegation completely.

## 8. Anatomy of a DNS Record

A standard Resource Record (RR) consists logically of:

```text
OWNER_NAME   TTL   CLASS   TYPE   RDATA
learn.academy.example.  300  IN  A  192.0.2.71
```

Fields:

- **Owner name:** domain name owning this record.
- **TTL (Time To Live):** cache lifetime in seconds.
- **CLASS:** typically `IN` for Internet.
- **TYPE:** `A`, `AAAA`, `MX`, `NS`, `CNAME`, etc.
- **RDATA:** type-specific record payload.

### 8.1. RRsets and Multiple Records

Records sharing the same **owner name, class, and type** form one **RRset**:

```dns
api.academy.example.  300  IN  A  192.0.2.10
api.academy.example.  300  IN  A  192.0.2.11
```

Those are **two A records inside a single RRset**, not two separate domains. DNS returns the RRset and clients decide which address to try per local policy.

Protocol caching operates per RRset rather than per isolated row; keep TTLs identical across all records in an RRset.

### 8.2. DNS Is Not a Global ACID Relational Table

Treat DNS as a distributed, eventually consistent record tree governed by TTLs—not an ACID SQL table with instant global commits.

Updating records involves **zone sync, serial propagation, cache TTL expiry, and replication delays** across authoritative servers and resolvers worldwide.

## 9. Common DNS Record Types

| Type | Primary Data | Typical Use | Common Misconception |
| --- | --- | --- | --- |
| **A** | IPv4 address | Reaching hosts over IPv4 | Does not include HTTP port numbers |
| **AAAA** | IPv6 address | Reaching hosts over IPv6 | Doesn't have to hit same backend as A |
| **CNAME** | Canonical target name | Pointing `www`/service aliases to target name | Cannot normally coexist with other records at same owner |
| **NS** | Authoritative name server hostname | Delegating zones, listing authoritative servers | Not the web server's IP itself |
| **SOA** | Zone authority metadata | Serial, secondary sync timers, negative TTL | Not the website homepage |
| **MX** | Priority + mail exchanger host | Email routing for a domain | Target is a hostname, not a URL |
| **TXT** | Arbitrary text strings | SPF, DKIM, domain ownership checks | DNS enforces no generic meaning on arbitrary TXT |
| **PTR** | Reverse-lookup hostname | IP -> name mapping in reverse DNS | Reverse name alone never proves identity |
| **SRV** | Priority, weight, port, target | Service discovery in supporting protocols | Standard web browsers don't query SRV for HTTP URLs |
| **CAA** | Allowed CA policy | Restricting which CAs can issue certs | Does not replace client TLS verification |
| **HTTPS/SVCB** | Service/endpoint metadata | ALPN, port, IP hints for supporting clients | Browser support and policy vary |
| **DNSKEY, DS, RRSIG** | DNSSEC cryptographic material | Authenticating DNS records | Does not encrypt DNS traffic |

One domain commonly holds many record types. **Never rely on `ANY` queries to inventory "every record"**: modern servers frequently return subsets or policy-restricted responses to `ANY`.

## 10. `A`, `AAAA`, and `CNAME` in Detail

### 10.1. `A` and `AAAA` Carry Zero HTTP Metadata

```dns
learn.academy.example.  300  IN  A     192.0.2.71
learn.academy.example.  300  IN  AAAA  2001:db8::71
```

Clients receive both families and choose per IPv4/IPv6 reachability and local policies. Publishing an `AAAA` record **does not guarantee IPv6 connectivity works cleanly** from every user's network.

### 10.2. `CNAME` Aliases One Name to Another

```dns
www.academy.example.         300  IN  CNAME  web-gateway.academy.example.
web-gateway.academy.example. 300  IN  A      192.0.2.71
```

Looking up `A` for `www.academy.example.` returns the `CNAME` chain, prompting resolution of `web-gateway.academy.example.` for IP addresses.

**Never mistake `CNAME` for an HTTP redirect:** the browser keeps `www.academy.example` in the URL bar, SNI, and HTTP `Host` header—it receives no HTTP 301 just because DNS used a `CNAME`.

### 10.3. `CNAME` Exclusivity Rule

In standard DNS, if an owner name holds a `CNAME`, it **cannot coexist with ordinary data records** (such as `A`, `MX`, `TXT`, `NS`, `SOA`) at that exact same owner name (aside from specific DNSSEC records). Because a zone apex *must* hold `SOA` and `NS`, a standard `CNAME` cannot sit at the zone apex.

Some managed DNS providers offer proprietary **`ALIAS`/`ANAME` or "CNAME flattening"** at the apex—provider-side logic that synthesizes `A`/`AAAA` answers on the fly, not a standard `CNAME` RR portable across all DNS servers.

### 10.4. `CNAME` Chains and Latency

```text
www.academy.example.
  → edge.academy.example.
  → gateway.other-example.example.
  → A/AAAA
```

Long `CNAME` chains increase uncached lookup round-trips and widen the blast radius if any link breaks. Resolvers guard against `CNAME` loops; configurations must never introduce alias cycles.

## 11. `MX`, `TXT`, `SRV`, `PTR`, and Service Metadata

### 11.1. `MX` Routes Domain Email

```dns
academy.example.       3600  IN  MX  10 mail1.academy.example.
academy.example.       3600  IN  MX  20 mail2.academy.example.
mail1.academy.example. 3600  IN  A   192.0.2.25
mail2.academy.example. 3600  IN  A   192.0.2.26
```

Lower **preference** numbers have higher priority under SMTP rules. Mail servers resolve the target hostname afterward to connect.

By standard rules, `MX` targets should point to canonical names with address records (**not `CNAME`s**). An `MX` record alone neither proves the mail server is online nor guarantees mail delivery.

### 11.2. `TXT` Carries Protocol-Specific Strings

```dns
academy.example.                 3600  IN TXT "v=spf1 -all"
_acme-challenge.academy.example.  300  IN TXT "illustrative-token"
```

`TXT` semantics belong entirely to the consuming protocol (SPF, DKIM, ACME validation, etc.)—DNS itself attaches no universal policy meaning to arbitrary text.

When verifying ownership via `TXT`, issue **scoped, time-bounded tokens** and never publish long-lived secrets in public DNS records.

### 11.3. `SRV`: Service Name, Protocol, and Port

```dns
_chat._tcp.academy.example. 300 IN SRV 10 20 5222 chat1.academy.example.
```

Fields after `SRV` are **priority, weight, port, target**. Supporting protocols use `SRV` for service discovery; **ordinary HTTP browsers do not query `SRV` for standard URLs**.

### 11.4. `PTR` and Reverse DNS

For IPv4 `192.0.2.71`, reverse DNS queries:

```text
71.2.0.192.in-addr.arpa.
```

A `PTR` record returns a configured hostname for that IP. Reverse DNS **does not prove the named domain owns the IP or is trustworthy**. Forward-confirmed reverse DNS (`PTR` -> `A`/`AAAA` match) checks consistency yet still never replaces cryptographic authentication.

IPv6 reverse DNS uses reversed hex nibbles under `ip6.arpa.`, not `in-addr.arpa.`.

### 11.5. `CAA` and `HTTPS`/`SVCB`

**`CAA`** lets domain owners declare **which Certificate Authorities may issue certificates** for that domain under CA issuance checks. It **does not encrypt traffic**, replace TLS certificates, or force clients to trust issued certs blindly.

**`HTTPS`/`SVCB`** supply service connection hints such as ALPN and IP hints for supporting clients, without removing the need for **TLS validation, DNS checks, authorization, and real connectivity**.

## 12. Zone File Format and `SOA`

Zone files represent authoritative zone data in traditional DNS software (exact tooling and reload mechanics vary by implementation).

### 12.1. Example Zone `academy.example.`

```dns
$ORIGIN academy.example.
$TTL 3600

@  IN SOA ns1.academy.example. hostmaster.academy.example. (
      2026112901 ; serial
      7200       ; refresh
      1800       ; retry
      1209600    ; expire
      300        ; minimum
)

@     IN NS   ns1.academy.example.
@     IN NS   ns2.academy.example.
ns1   IN A    192.0.2.53
ns2   IN A    198.51.100.53

learn IN A     192.0.2.71
learn IN AAAA  2001:db8::71
api   IN A     192.0.2.72
www   IN CNAME learn.academy.example.

@     IN MX 10 mail.academy.example.
mail  IN A     203.0.113.25
```

**Illustrative sample only**, not a live zone. Real deployments require parent delegation, reachable name servers, glue records where needed, access controls, multi-server consistency, and security policies.

### 12.2. `$ORIGIN` and Relative Names

Here:

- `@` expands to current `$ORIGIN` (`academy.example.`).
- `learn` without a trailing dot becomes relative to origin -> `learn.academy.example.`.
- `ns1.academy.example.` with a trailing dot stays absolute.

Omitting a trailing dot in `RDATA` hostnames (such as `mail.academy.example` instead of `mail.academy.example.`) accidentally turns it into `mail.academy.example.academy.example.`.

### 12.3. What Does `SOA` Hold?

**Start of Authority (`SOA`)** traditionally includes:

- `MNAME`: primary name server per zone model.
- `RNAME`: admin contact email encoded as domain syntax.
- `SERIAL`: zone version number obeying serial arithmetic rules.
- `REFRESH`, `RETRY`, `EXPIRE`: traditional secondary zone transfer timers.
- `MINIMUM`: now governs **negative caching** bounds under modern DNS rules.

Never interpret `SOA.MINIMUM` as forcing **every positive record in the zone** to have at least that TTL.

### 12.4. Serial Numbers and Zone Distribution

In primary/secondary setups, secondary servers sync via **zone transfers** (`AXFR`/`IXFR`) comparing `SOA` serial numbers.

**Zone transfers are not browser recursive lookups** and should be locked down by network ACLs and TSIG authentication. Pushing a new serial to authoritative servers never instantly invalidates recursive caches worldwide.

## 13. TTL and Positive Caching: Why DNS Edits Do Not Apply Instantly

DNS caches answers to cut lookup latency, shrink query load, and insulate authoritative servers from every client request. Each RRset carries a **TTL**, specifying how long resolvers may reuse it.

### 13.1. IP Change Timeline Example

At `t=0`:

```dns
learn.academy.example.  600  IN A 192.0.2.71
```

Recursive resolver `R` fetches and caches it. At `t=100` s, the admin updates authoritative DNS to:

```dns
learn.academy.example.  600  IN A 198.51.100.71
```

`R` keeps serving `192.0.2.71` until its cached copy expires per TTL and resolver policy. DNS has **no global push invalidation command** wiping every cache worldwide when a zone changes.

### 13.2. Cached TTL Counts Down

Cached responses display remaining seconds rather than original authoritative TTL:

```text
Authoritative initial TTL:   600 seconds
After 200 seconds in cache:  ~400 seconds remaining
After expiry:                re-queried or handled per policy
```

This reflects standard behavior; specific resolvers, browsers, and OSes may enforce **min/max TTL clamps, serve-stale rules, or independent app caches**.

### 13.3. Short TTL Does Not Guarantee Instant Cutover

A 30-second TTL limits compliant DNS cache lifetimes, yet:

- Apps may hold existing TCP/TLS connections open to the old IP.
- Clients cache names across browser, OS, and runtime pools.
- Resolvers may apply TTL floors or serve stale records.
- Secondary authoritative servers may lag slightly in syncing.
- Proxies, load balancers, or split DNS paths can differ.

Never promise "after changing DNS, everyone switches IPs in exactly 30 seconds."

### 13.4. Choosing TTLs as a Trade-Off

| Goal | Shorter TTL | Longer TTL |
| --- | --- | --- |
| Fast IP cutover | Helpful | Old caches linger longer |
| Lower authoritative query load | More frequent cache misses | Fewer queries |
| Resilience to authoritative outage | Higher dependency upon expiry | Cache serves longer if valid |
| Static endpoints | Rarely needed | Efficient |
| Data freshness | Tracks updates faster | Retains older values longer |

**TTL is a trade-off** among freshness, latency, authoritative load, and resilience—not "smaller is always better."

### 13.5. Planning an IP Migration

When migrating IPs on day D:

1. Ahead of D, lower TTL **early enough for prior high-TTL caches to expire**.
2. Confirm every authoritative server publishes the new lower TTL.
3. At cutover time, update the target A/AAAA records.
4. Keep the old endpoint running long enough to drain lingering traffic and connection pools.
5. Verify caches, DNSSEC, TLS certs, and live traffic before decommissioning the old endpoint.

No single timer guarantees zero stragglers across every client because **open connections** and layered caches obey separate lifecycles.

## 14. Negative Caching: Remembering "Not Found" Too

DNS caches not only positive answers like `A 192.0.2.71`, but also **negative responses** to avoid hammering authoritative servers for missing names or types.

### 14.1. `NXDOMAIN`: Name Does Not Exist

When an authoritative zone confirms `missing.academy.example.` has no records of any type, it returns **`RCODE NXDOMAIN`**.

Clients querying that name repeatedly will keep seeing `NXDOMAIN` from cache for a while **even after an admin adds the new record** on the authoritative server.

### 14.2. `NODATA`: Name Exists, Requested Record Type Missing

Suppose `learn.academy.example.` has an `A` record, yet **no `MX` record**. Querying `MX` returns:

```text
RCODE: NOERROR
Answer: no MX records for queried name
Authority: SOA / metadata as applicable
```

This is **`NOERROR`/`NODATA`**, distinct from **`NXDOMAIN`**: the name exists, just without records of the requested `QTYPE`.

### 14.3. Where Does Negative TTL Come From?

Under standardized DNS negative caching rules, negative TTL derives from the **`SOA` record in the Authority section** (comparing `SOA` RR TTL and `SOA.MINIMUM`) subject to resolver caps.

Never claim "`NXDOMAIN` lasts forever" or "missing names aren't cached." Pre-querying a hostname right before creating it triggers negative caching—explaining why newly created domains appear missing briefly.

### 14.4. Quick Response Code Table

| Response | Direct Meaning | Next Diagnostic Step |
| --- | --- | --- |
| Valid A/AAAA | RRset returned | Check IP, TTL, client connectivity |
| `CNAME` | Alias points elsewhere | Follow alias to canonical target |
| `NXDOMAIN` | Domain name does not exist | Check spelling, zone, delegation, negative cache |
| `NOERROR` + empty Answer | `NODATA` for queried type | Check if other record types exist |
| `SERVFAIL` | Server failed to resolve | Check upstream, DNSSEC, authoritative health, timeouts |
| `REFUSED` | Server policy rejected query | Check ACLs, recursion policy, client auth |
| No response | Network/timeout failure | Check connectivity, firewalls, port 53, service state |

**Browser error strings rarely map 1-to-1 to DNS RCODEs.** Always inspect DNS directly using proper DNS tools.

## 15. DNS Transport: UDP, TCP, `EDNS(0)`, and Large Responses

Traditional DNS runs on both **UDP 53** and **TCP 53**. Both are operationally essential—never configure firewalls assuming DNS uses "UDP only."

### 15.1. UDP Suits Small Queries

With UDP:

- Zero TCP handshake overhead.
- One request datagram -> one response datagram.
- Datagrams can **drop, arrive late, or be filtered**.
- Resolvers handle timeouts, retries, and server selection.

Queries match responses via protocol tuples and fields; never treat **16-bit Transaction ID alone** as strong anti-spoofing protection.

### 15.2. TCP Is Not Just for Zone Transfers

DNS relies on TCP for:

- Standard queries/responses when configured or needed.
- Retrying after a **truncated (`TC=1`) UDP response**.
- Large DNSSEC/multi-record payloads and zone transfers.

DNS over TCP prefixes each message with a **2-byte length header** because TCP is an unframed byte stream—never apply UDP datagram assumptions to TCP DNS.

### 15.3. `EDNS(0)`

**Extension Mechanisms for DNS (`EDNS(0)`)** extends classic DNS limits—for instance advertising supported UDP payload sizes above 512 bytes and carrying extension options.

It travels via an **`OPT` pseudo-RR** in the Additional section, not a stored zone record like `A` or `MX`.

EDNS does not remove Path MTU limits, IP fragmentation risks, or broken middleboxes. Oversized responses still fall back to TCP or should avoid excessive fragmentation.

### 15.4. The `TC` (Truncated) Flag

When a response exceeds the UDP message limit, the server sets **`TC=1`** so compliant clients retry over TCP.

Reading a short truncated UDP answer and concluding the authoritative zone lacks records—without checking `TC=1`—leads directly to false diagnoses.

### 15.5. DNS Message Sections

A typical DNS message holds:

```text
Header:
  ID, flags, section counts
Question:
  QNAME, QTYPE, QCLASS
Answer:
  Direct answer RRsets
Authority:
  Delegation NS / SOA metadata
Additional:
  Supporting glue / OPT pseudo-RR
```

Not every response populates all sections, and **Additional records are not automatically authoritative** for arbitrary names appearing inside them.

## 16. Reading a DNS Response at the Protocol Level

Simulated `dig`-like output:

```text
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 41234
;; flags: qr rd ra; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 1

;; QUESTION SECTION:
;learn.academy.example.    IN   A

;; ANSWER SECTION:
learn.academy.example.  240 IN A 192.0.2.71
```

**Illustrative example only**, not captured from a live command.

### 16.1. Common Flags and Fields

| Flag / Field | Basic Meaning | Note |
| --- | --- | --- |
| **`QR`** | Query (`0`) or Response (`1`) | `1` in responses |
| **`AA`** | Authoritative Answer | Does not mean DNSSEC-validated |
| **`TC`** | Truncated | May need TCP retry |
| **`RD`** | Recursion Desired | Client requests recursion |
| **`RA`** | Recursion Available | Server offers recursion |
| **`AD`** | Authenticated Data | Signals DNSSEC validation by responder per policy |
| **`CD`** | Checking Disabled | Client requests skipping DNSSEC validation |
| **`RCODE`** | Status code | `NOERROR`, `NXDOMAIN`, `SERVFAIL`, `REFUSED`, etc. |

### 16.2. Distinguishing `AA` and `AD`

`AA` marks responses coming straight from an authoritative server for that zone. `AD` indicates the validating resolver verified **DNSSEC signatures** along the trust chain.

Never interpret `AA=1` as "encrypted and unforgeable," and never blindly trust an untrusted responder's `AD` flag over an unauthenticated link.

### 16.3. TTL in Answers

`240` in the example shows current TTL at response time—often **remaining cache seconds**, not the original TTL set in the authoritative zone file.

### 16.4. Multi-Record Alias Responses

Querying `A` on an alias can return both links in one answer:

```text
www.academy.example.       CNAME learn.academy.example.
learn.academy.example.     A     192.0.2.71
```

Other times, responses contain only the `CNAME`, requiring the client/resolver to chase the target name separately. Never assume every response bundles the full terminal address chain.

## 17. From Resolver to Browser: Layers That Alter Outcomes

Opening `https://learn.academy.example` follows a multi-layer pipeline:

```mermaid
flowchart TD
    A["Browser parses URL"] --> B["Browser cache / policy / proxy"]
    B --> C["OS resolver API or custom resolver"]
    C --> D["Hosts, OS cache, search policy, or DNS"]
    D --> E["Select A/AAAA address & connection strategy"]
    E --> F["TCP or supported transport"]
    F --> G["TLS: verify certificate for hostname"]
    G --> H["HTTP: request with authority/path"]
    H --> I["Application / business data"]
```

### 17.1. The `hosts` File

Operating systems support a local `hosts` file overriding name lookups statically:

```text
192.0.2.71    learn.academy.example
```

When local resolution checks `hosts` before DNS, edits to authoritative DNS **have zero effect** on that machine. Exact order depends on OS, NSS, and runtime settings.

### 17.2. Browser and OS Caches

Applications maintain in-memory DNS caches on top of OS resolver caches and upstream recursive caches. Running "flush DNS cache" in **one layer** leaves other caches intact.

Through an HTTP proxy, **the proxy itself often performs the real DNS resolution**—meaning client-side `dig` sees a different resolver path than the browser traffic uses.

### 17.3. `getaddrinfo` Is Not "One `A` Query"

`getaddrinfo` integrates:

- OS name service sources (`hosts`, mDNS, DNS).
- Both IPv4 and IPv6 lookups.
- Address sorting/selection policy (RFC 6724).
- Local caching and search suffixes.

Hence `getaddrinfo` results need not match raw `dig ... A` output identically.

### 17.4. Happy Eyeballs and Dual-Stack Clients

When a host receives both `A` and `AAAA` records, modern browsers/clients use strategies like **Happy Eyeballs** to race IPv6 and IPv4 cleanly without hanging if one address family is broken. Exact delays and concurrency belong to **client policy**, not DNS itself.

### 17.5. DNS Returns an IP, Yet TLS Fails

The browser connects to the resolved IP, and the server presents a certificate for the wrong hostname or an expired cert. That is a **TLS validation failure**, not proof DNS failed.

DNSSEC (when deployed) signs **DNS records**, whereas TLS verifies the **application endpoint** and encrypts HTTP payloads.

## 18. DNS, CDNs, and Traffic Steering

CDNs and DNS load-balancing systems return **different IP answers** for one name depending on resolver location, region, time, and health telemetry.

### 18.1. One Name, Many Addresses

```dns
static.academy.example. 120 IN A 192.0.2.10
static.academy.example. 120 IN A 192.0.2.11
```

Multiple A records give clients candidate endpoints, yet DNS **never guarantees**:

- Every returned IP is healthy right now.
- Clients split load exactly 50/50.
- Successive requests hit different IPs.
- One user session sticks to one backend.

Applications rely on health checks, stateless backends, or real load balancers for those guarantees.

### 18.2. Why Users in Different Regions Get Different IPs

Authoritative GeoDNS/steering systems infer user location from the **recursive resolver's IP**—or an anonymized client prefix via **EDNS Client Subnet (ECS)** where enabled.

Answers still need not hit the geographically closest server if the user uses a distant resolver, unusual ISP peering, or cached entries.

### 18.3. ECS and Privacy Trade-Offs

ECS passes part of the client subnet toward authoritative servers to improve CDN steering, at the cost of exposing coarse client location/network prefixes and fragmenting recursive caches—balancing **privacy, cache efficiency, and routing locality**.

### 18.4. DNS Does Not Monitor Open Connections

Updating a DNS answer **never migrates already-open TCP sessions** onto a new IP. Client connection pools, proxies, and transport failover policies must handle endpoint rotation.

### 18.5. DNS Round-Robin Is Not Full Load Balancing

Rotating record order in authoritative responses gets skewed by intermediate caching, OS address sorting, and client connection reuse. Measure actual **backend load and error rates** instead of assuming `dig` order balances traffic evenly.

## 19. DNSSEC: Verifying Origin and Integrity of DNS Data

**DNS Security Extensions (DNSSEC)** add **cryptographic digital signatures** and a **chain of trust** to DNS records so validating resolvers verify RRsets came unaltered from the zone's authorized keys.

DNSSEC provides **data origin authentication and integrity**, not query encryption.

### 19.1. Core DNSSEC Record Types

| Type | Conceptual Role |
| --- | --- |
| **`DNSKEY`** | Publishes public verification keys for the zone |
| **`RRSIG`** | Digital signature covering an RRset |
| **`DS`** | Delegation Signer hash in parent zone linking trust to child's `DNSKEY` |
| **`NSEC` / `NSEC3`** | Authenticated denial of existence proving a name/type does not exist |

Unsigned zones omit these records and still resolve normally unless policy forbids unsigned responses.

### 19.2. The Chain of Trust

Simplified flow:

```mermaid
flowchart TD
    A["Trust anchor configured in validating resolver"] --> B["Verify root DNSKEY/RRSIG"]
    B --> C["Child DS record in parent zone"]
    C --> D["Child DNSKEY + RRSIG"]
    D --> E["Signed A/AAAA/MX... RRset"]
    E --> F["Data validated per policy"]
```

Validating resolvers start from a configured **trust anchor** (usually the DNS root key), checking signatures, algorithms, and validity windows at every delegation step. **Simply seeing an `RRSIG` in output never proves validation succeeded.**

### 19.3. DNSSEC Misconfigurations Cause Failures

If a parent holds a `DS` record yet the child's `DNSKEY`/`RRSIG` is missing, expired, or mismatched, a **validating resolver** rejects the answer as **bogus** and returns `SERVFAIL`.

Non-validating resolvers may still return the IP cleanly. Whenever "authoritative answers fine, recursive returns `SERVFAIL`," inspect **DNSSEC chains, `DS` matches, and signature validity**.

### 19.4. Authenticated Denial of Existence

DNSSEC proves absences as well as presences using `NSEC`/`NSEC3` records (**authenticated denial of existence**), blocking attackers from forging fake `NXDOMAIN` replies.

### 19.5. DNSSEC Does Not Encrypt and Does Not Replace TLS

DNSSEC:

- **Does not** hide queried domains from observers on plaintext DNS paths.
- **Does not** protect website content or credentials.
- **Does not** validate HTTP server TLS certificates.
- **Does not** prevent a compromised or malicious zone owner from signing bad IP records with valid keys.

DNSSEC and TLS solve **completely different security layers**.

## 20. DNS-over-TLS, DNS-over-HTTPS, and Privacy

Classic DNS over UDP/TCP 53 sends queries **in plaintext**. Encrypted DNS transports include:

- **DoT (DNS over TLS):** DNS wrapped in TLS, commonly TCP port 853.
- **DoH (DNS over HTTPS):** DNS queries tunneled over HTTPS/TLS to a DoH endpoint.
- **DoQ (DNS over QUIC):** DNS over QUIC where supported.

### 20.1. Encrypting Client-to-Resolver Does Not Hide the Whole Path

When a laptop uses DoH to recursive resolver `R`, the hop between laptop and `R` is encrypted. Yet `R` still **sees every queried domain** and typically queries authoritative servers upstream.

Thus DoH/DoT never mean "nobody knows which domains I look up."

### 20.2. Comparing Security Layers

| Mechanism | Protects | Does Not Protect by Itself |
| --- | --- | --- |
| **DNSSEC** | Authenticity/integrity of signed DNS records via trust chain | Query confidentiality or HTTPS payloads |
| **DoH / DoT / DoQ** | Client–resolver transport leg confidentiality & integrity | Unsigned authoritative accuracy upstream |
| **Website TLS** | Endpoint identity & encrypted HTTP session | Freshness of all clients' DNS caches |
| **VPN** | Tunnel between device and VPN gateway | DNS leaks bypassing VPN or logs at VPN provider |

### 20.3. Trusting Your Resolver

Encrypting traffic to resolver `R` shields queries from local Wi-Fi eavesdroppers while placing trust in `R`'s **logging, filtering, and privacy practices**.

### 20.4. Split DNS Bypass Risk

Corporate networks often host internal zones like `intranet.internal.example.` solely on internal resolvers. If a browser switches to an external public DoH provider, internal names may:

- Fail to resolve (`NXDOMAIN`).
- Leak internal domain names externally.
- Violate corporate access policies.

Browser DoH, OS DNS, VPN split-tunneling, and enterprise DNS must be engineered as **one coherent system**.

### 20.5. `QNAME` Minimization

Recursive resolvers using **`QNAME` minimization** send only the minimum needed suffix label to root and TLD servers during delegation traversal instead of leaking the full subdomain query to every hop.

This reduces upstream exposure while still revealing the queried name to the **final authoritative server and the recursive resolver itself**.

## 21. Cache Poisoning and Forged DNS Responses

**DNS cache poisoning** tricks a resolver into caching falsified records so subsequent clients receive attacker-chosen answers until caches expire.

### 21.1. Why It Is Dangerous

Redirected users may:

- Connect to unintended hosts.
- Hit connection or TLS certificate errors.
- Fall victim to phishing if combined with weak verification or other vulnerabilities.

Crucially, **strict TLS certificate validation** blocks spoofed servers lacking valid domain certificates from completing HTTPS handshakes. Poisoned DNS and broken TLS are **two distinct failures**.

### 21.2. Layered Defenses

- **DNSSEC validation** on signed domains.
- Source-port and Transaction ID randomization plus strict request/reply matching.
- **Bailiwick checks** refusing out-of-zone additional/glue records.
- Closing open unauthenticated recursive resolvers.
- Patching DNS daemons and monitoring anomalous zone edits.
- Enforcing strict **TLS/HTTPS certificate checks** at endpoints.

No single control replaces all others; layered defense is mandatory.

### 21.3. Never Blindly Cache Out-of-Bailiwick Glue

Glue records help bootstrap referrals, yet caching arbitrary third-party records from Additional sections invites classic poisoning attacks—hence strict **bailiwick** validation.

### 21.4. Encrypted DNS Does Not Fix Hijacked Authoritative Accounts

If an attacker compromises an admin's DNS control panel and alters the authoritative `A` record, DoH faithfully delivers the **attacker's poisoned IP** over HTTPS.

Protect DNS control planes with **strong MFA, least privilege, audit logs, change reviews, and tested recovery plans**.

## 22. DNS Rebinding and Internal Network Boundaries

**DNS rebinding** is an attack/risk class where an untrusted external domain shifts which IP it resolves to over time, tricking browsers or backend servers into reaching private internal addresses.

### 22.1. Web Backend SSRF Risks

A backend fetching user-submitted URLs might:

1. Resolve the hostname and check that the returned IP isn't private.
2. Open the actual HTTP connection (or follow a redirect), triggering a fresh DNS lookup.
3. This second lookup resolves to an internal IP or cloud metadata endpoint.

Checking the IP once upfront without binding the actual connected socket causes **Server-Side Request Forgery (SSRF)**.

### 22.2. High-Level Defenses

- Never treat external hostnames as proof of safe destination networks.
- Block internal, loopback, link-local, and metadata IP ranges consistently.
- Enforce checks on the **actual connected IP address**, including across redirects and re-resolutions.
- Use strict egress allowlists, outbound proxies, and network segmentation.
- Enforce proper auth at internal services.

Long TTLs alone never defeat DNS rebinding—solve it at the **network egress and connection boundary**.

### 22.3. Does DNSSEC Stop DNS Rebinding?

No. DNSSEC proves the attacker owns/signed their domain legitimately—it **never stops a valid zone owner from rotating IPs rapidly** toward private ranges.

## 23. DNS Amplification and Resolver Abuse

Because classic UDP DNS can return responses much larger than small queries, open or misconfigured servers with spoofed source IPs can be abused for **reflection/amplification DDoS attacks**.

### 23.1. Operator Responsibilities

- Never run public open recursive resolvers unnecessarily.
- Restrict recursion via ACLs or authenticated channels.
- Apply **Response Rate Limiting (RRL)** and abuse monitoring.
- Support anti-spoofing (BCP 38 / source address validation) where applicable.
- Keep UDP/EDNS sizes sensible to limit amplification factors.

**Never generate test attack floods against external networks**; keep diagnostics authorized and tightly bounded.

### 23.2. Open Recursive Resolver vs. Public Authoritative Server

A public authoritative server answering for its own domain is normal. An **open recursive resolver** recursing the whole Internet for arbitrary unauthenticated callers is an abuse hazard.

### 23.3. DNSSEC Alone Does Not Prevent DDoS

DNSSEC signatures actually increase response sizes slightly; it neither replaces caching, rate limits, anycast capacity, nor network DDoS mitigations.

## 24. Split-Horizon DNS, Private Names, and Service Discovery

Organizations often return different answers for the same domain depending on the caller's network:

```text
Employees over VPN:
  api.academy.example. → 10.20.0.10 (internal address per policy)

Public Internet users:
  api.academy.example. → 203.0.113.10 (illustrative public address)
```

This is **split-horizon DNS** serving view-specific answers.

### 24.1. Diagnostic Traps

An engineer querying public DNS sees the public IP while a VPN user hits `10.20.0.10`—both may be **working exactly as designed**.

When troubleshooting, always log:
- Client host/network context.
- Exact resolver queried.
- Any VPN, proxy, internal DNS, or conditional forwarder involved.
- Query name, record type, and timestamp.

### 24.2. mDNS and `.local` Names

**Multicast DNS (mDNS)** handles zero-config local LAN discovery (typically `.local.`), operating completely separately from global unicast recursive DNS.

`ping printer.local` working on a LAN says nothing about public Internet `.local.` delegation.

### 24.3. LLMNR and Local Name Sources

OSes may also consult **LLMNR**, NetBIOS, or local name backends with distinct security considerations—never lump every `getaddrinfo` lookup into "port 53 DNS."

### 24.4. Cluster Service Discovery

Container orchestrators run internal DNS for **service names** whose IPs churn with workloads:

- Names stay scoped **inside the cluster**.
- Internal caches, short TTLs, and virtual IPs (ClusterIPs) behave differently from public DNS.
- Health checks and load balancing live in cluster proxies rather than DNS alone.

Never expect cluster-internal service names to resolve from the public Internet.

## 25. Layer-by-Layer DNS Troubleshooting Workflow

When users report "the learning portal won't open," never jump straight to "DNS is broken." Isolate **where the chain failed**:

```mermaid
flowchart TD
    A["Cannot open service by hostname"] --> B{"Did app obtain an IP to try?"}
    B -- "No" --> C["Check resolver, hosts, cache, DNS query/RCODE"]
    C --> D{"What did resolver return?"}
    D -- "NXDOMAIN/NODATA" --> E["Check spelling, type, authoritative & negative cache"]
    D -- "SERVFAIL/timeout" --> F["Check resolver, DNSSEC, network, servers"]
    D -- "REFUSED" --> G["Check recursion ACL / permissions"]
    B -- "Yes" --> H{"Did transport connect succeed?"}
    H -- "No" --> I["Check IP, port, firewalls, routing, listener"]
    H -- "Yes" --> J{"Did TLS/HTTP/app succeed?"}
    J -- "No" --> K["Check cert, SNI, HTTP, auth, backend"]
    J -- "Yes" --> L["Verify data, user permissions & path"]
```

### 25.1. Collect Complete Evidence Upfront

Record:
- Exact hostname and **full URL** (including non-default ports).
- User OS, network/VPN, and timestamp.
- IPv4, IPv6, or dual-stack status.
- Active resolver, proxy, or browser DoH settings.
- Record type queried (`A`, `AAAA`, `MX`, `TXT`, `HTTPS`).
- RCODE/timeout and returned TTL.
- Comparison between recursive resolver and authoritative server.
- Transport/TLS/HTTP error if an IP was returned.

### 25.2. Step 1 — Verify Spelling and Format

Check:

```text
learn.academy.example.       full FQDN
learn.academy.example        typically treated as full name, API-dependent
learn                        may trigger search suffix expansion
learne.academy.example.      typo
```

For IDNs, check Punycode (`xn--...`) output too—a typo yields a completely legitimate **`NXDOMAIN`**.

### 25.3. Step 2 — Query the Exact Resolver the App Uses

If a browser uses private DoH while you run `dig` against the OS DHCP resolver, you are testing **two different DNS paths**. Match the resolver first.

### 25.4. Step 3 — Compare Recursive vs. Authoritative Answers

If authoritative DNS holds the new IP while the recursive resolver still returns the old IP, inspect:
- Remaining cache TTL.
- Out-of-sync secondary authoritative servers.
- Upstream CNAME chains or intermediate forwarder caches.
- Split-horizon policies.

If authoritative servers themselves return old data, **flushing laptop caches fixes nothing**.

### 25.5. Step 4 — Inspect DNSSEC If `SERVFAIL` Appears

When authoritative servers answer cleanly yet validating resolvers return `SERVFAIL`, check:
- `DS` records in parent vs. `DNSKEY` in child.
- Expired or future-dated `RRSIG` timestamps.
- Broken key rollovers.
- System clock accuracy on the validating resolver.

Only disable DNSSEC validation **temporarily in controlled diagnostics** to confirm the hypothesis—fix the real signing/chain error rather than leaving validation off.

### 25.6. Step 5 — If DNS Is Sound, Move Up the Stack

Right IP + TCP timeout points to routing, firewalls, or downed hosts. TCP connect + TLS mismatch points to certificates/SNI. HTTP 404 points to web routing—not DNS.

## 26. `dig`: Targeted DNS Queries

`dig` is standard on systems with DNS utilities. Commands below **show syntax only**—none were executed while writing this text.

### 26.1. Querying `A`, `AAAA`, `MX`, `NS`, and `TXT`

```bash
dig example.com A
dig example.com AAAA
dig example.com MX
dig example.com NS
dig example.com TXT
```

Inspect systematically:
1. **`QUESTION SECTION`:** right name and type?
2. **`status` / `RCODE`:** `NOERROR`, `NXDOMAIN`, `SERVFAIL`?
3. **`ANSWER SECTION`:** returned records.
4. **`AUTHORITY`/`ADDITIONAL`:** referrals, SOA, glue, EDNS OPT.
5. **TTL and flags:** remaining cache TTL, `aa`, `ad`, `tc`, `rd`, `ra`.

### 26.2. Querying a Specific Resolver

```bash
# Use a DNS resolver you are authorized to query.
dig @192.0.2.53 learn.academy.example. A
```

`192.0.2.53` is a **documentation IP**; substitute an authorized organizational or lab resolver during real diagnostics.

### 26.3. Querying Authoritative Servers Directly

```bash
# Where ns1 is an actual authoritative server in scope:
dig @ns1.academy.example. learn.academy.example. A +norecurse
```

`+norecurse` sets `RD=0` to confirm authoritative data vs. referrals via `AA`, Answer, and `RCODE`. When diagnosing delegation loops, pass the authoritative server's verified IP directly instead of relying on resolving `ns1`'s hostname first.

### 26.4. `+trace`

```bash
dig +trace example.com A
```

`+trace` walks delegations iteratively from root down, yet **does not mirror a browser's exact lookup path** (it bypasses local caches, forwarders, and DoH, and fails where firewalls block direct outbound port 53 to Internet authoritative servers).

### 26.5. Forcing TCP

```bash
dig +tcp example.com A
```

Compare UDP vs. TCP replies to spot firewalls blocking TCP/53 or broken UDP fragmentation, while avoiding generalizing from one sample across differing paths.

### 26.6. Inspecting DNSSEC Records

```bash
dig +dnssec example.com A
dig example.com DS
dig example.com DNSKEY
```

`+dnssec` requests `RRSIG` records via EDNS; remember seeing `RRSIG` bytes alone does not validate signatures—you need a validating resolver or DNSSEC verification tool.

### 26.7. Short Output

```bash
dig +short example.com A
```

Handy in quick checks, yet **strips RCODE, flags, Authority, and TTL**—always omit `+short` when debugging failures.

### 26.8. Never Use `ANY` to Inventory Records

```bash
# DO NOT rely on ANY to enumerate all records.
dig example.com ANY
```

Query specific record types individually or inspect authoritative zone sources/APIs directly. Missing `MX`/`TXT` in an `ANY` reply proves nothing.

## 27. `nslookup` and OS-Specific Utilities

Different tools walk **different OS resolution paths**. Choose the right tool for the exact question.

### 27.1. `nslookup`

```bash
nslookup example.com
nslookup -type=MX example.com
```

Available across platforms, though output formatting varies and it generally queries DNS servers directly rather than honoring every OS `hosts`/NSS/browser cache rule.

### 27.2. Linux: Inspecting OS Name Resolution

```bash
# On glibc/NSS systems with getent:
getent ahosts example.com

# On systemd-resolved systems:
resolvectl status
resolvectl query example.com
```

`getent` walks the OS NSS stack (including `hosts` and mDNS), often differing from raw `dig`. `resolvectl` applies specifically to `systemd-resolved`. Never edit `/etc/resolv.conf` blindly when an OS network manager regenerates it dynamically.

### 27.3. Windows: `Resolve-DnsName` and DNS Client Cache

```powershell
# PowerShell cmdlet on Windows:
Resolve-DnsName -Name example.com -Type A
Resolve-DnsName -Name example.com -Type AAAA

# Inspect local DNS client cache and interface resolvers:
ipconfig /displaydns
ipconfig /all
```

Note browser DoH or HTTP proxies bypass the Windows OS DNS cache shown by `ipconfig /displaydns`.

### 27.4. macOS: Checking Resolver Configuration

```bash
scutil --dns

# Query a hostname via macOS system resolution:
dscacheutil -q host -a name example.com
```

macOS uses its own scoping and `mDNSResponder` cache—never expect Linux-only tools like `resolvectl` or `getent` natively.

### 27.5. Treat Cache Flushing as State-Altering

Inspect **TTLs, authoritative records, and recursive caches first**. Flushing local caches helps isolate where stale records live, yet never fixes authoritative zones or migrates already-open TCP connections.

## 28. Python Standard Library Name Resolution

Python's `socket.getaddrinfo` invokes the host OS/runtime name resolution stack.

### 28.1. `getaddrinfo` Example

```python
import socket


def resolve_web_endpoints(hostname: str, port: int = 443):
    return socket.getaddrinfo(
        hostname,
        port,
        family=socket.AF_UNSPEC,
        type=socket.SOCK_STREAM,
    )


if __name__ == "__main__":
    # example.com is a documentation domain;
    # real output depends on runtime environment and timing.
    try:
        endpoints = resolve_web_endpoints("example.com")
    except socket.gaierror as exc:
        print("Name resolution failed:", exc)
    else:
        for family, socktype, proto, canonname, sockaddr in endpoints:
            print(family, socktype, proto, sockaddr)
```

**No fixed IP output is assumed here**; this snippet teaches the API shape.

### 28.2. Why `AF_UNSPEC`?

`AF_UNSPEC` lets the OS return both IPv4 (`AF_INET`) and IPv6 (`AF_INET6`) candidate endpoints per system preference, and `SOCK_STREAM` targets TCP-style stream endpoints. Returned ordering follows OS policy rather than guaranteeing the first item is fastest everywhere.

### 28.3. Limits of `gethostbyname`

`socket.gethostbyname` is legacy IPv4-only. Modern dual-stack Python software should use `socket.getaddrinfo`.

### 28.4. Does `getaddrinfo` Return DNS TTLs?

No—`socket.getaddrinfo` **exposes no DNS TTL, RCODE, Authority, or Additional metadata**. Use a dedicated DNS library (such as `dnspython`) when protocol-level inspection is needed.

If `getaddrinfo` succeeds when `dig` fails, check **`hosts`, OS caches, or resolver search paths**.

### 28.5. Never Cache Resolved IPs Forever in App Memory

Broken anti-pattern:

```python
# ANTI-PATTERN when target hosts rotate IPs:
#
# IP_BY_HOST = {}
# def get_ip_once(host):
#     if host not in IP_BY_HOST:
#         IP_BY_HOST[host] = socket.gethostbyname(host)
#     return IP_BY_HOST[host]  # Never expires, IPv4-only.
```

An unbounded permanent dict locks your app onto retired backend IPs indefinitely. Either rely on OS/HTTP-client resolution and bounded connection lifetimes or honor **TTLs, multi-IP failover, and clean refresh policies**.

### 28.6. Python Does Not Automatically Use DoH

Calling `socket.getaddrinfo` uses standard OS resolution, **not DoH**—even if you plan to make an `https://` request afterward. Direct DoH requires an explicit DoH client library plus matching trust policies.

## 29. DNS Latency, Caching, and App Performance

DNS latency spans:
- Browser/OS cache check.
- Recursive resolver cache check.
- Iterative root/TLD/authoritative round-trips on cache miss.
- `CNAME` chains and `A`/`AAAA`/`HTTPS` queries.
- DNSSEC validation and DoH/DoT TLS handshakes.
- Retries and timeouts across packet drops.

### 29.1. Simple Cache Hit/Miss Expected Latency Model

Given cache hit rate \(h\), hit latency \(L_h\), and miss latency \(L_m\):

$$
E[L]=h L_h+(1-h)L_m.
$$

Hypothetical numbers:

```text
h       = 0.90
L_hit   = 2 ms
L_miss  = 80 ms

E[L] = 0.9×2 + 0.1×80 = 9.8 ms
```

This illustrates **why caching lowers average delay**, while omitting tail latencies, parallel queries, alias chains, and queuing interactions.

### 29.2. TTL vs. Cache Hit Rate Is Non-Linear

Cutting TTL from 600 s to 60 s increases upstream queries depending on **traffic arrival distributions, active client counts, and cache tiers**—rarely an exact 10x multiplier everywhere.

### 29.3. DNS Latency vs. HTTP Latency

Persistent HTTP/2 and HTTP/3 connections avoid resolving DNS before **every single HTTP request**. Conversely, open TCP/TLS sessions ignore subsequent DNS TTL expirations until connections close and reconnect.

### 29.4. `CNAME` Chains and Multi-Lookup Costs

Deep uncached alias chains add round-trips. Even so, optimize DNS only when profiling proves **resolution is a real latency bottleneck** rather than slow DB queries or backend CPU.

### 29.5. DNS Availability During Outages

While valid cached answers still hold TTL, clients keep connecting even during an authoritative outage until caches expire. Some resolvers support **serve-stale** during upstream outages by explicit configuration—never assume stale records persist everywhere indefinitely.

## 30. Design Case Study: DNS for a Learning Platform

Suppose a platform operates:

- `learn.academy.example.`: student web app.
- `api.academy.example.`: primary API.
- `static.academy.example.`: static media via CDN.
- `mail.academy.example.`: outbound/inbound mail.
- `internal-api.academy.example.`: internal worker/staff endpoint.

### 30.1. Conceptual Architecture Diagram

```mermaid
flowchart TD
    U["Learner / browser"] --> R["Configured recursive resolver"]
    R --> D["Authoritative DNS for academy.example"]
    D -->|"learn/api"| P["Public IP / endpoint"]
    D -->|"static"| C["CDN name / edge address"]
    U -->|"HTTPS post-resolution"| P
    U -->|"HTTPS post-resolution"| C
    I["Internal worker"] --> IR["Internal split-DNS resolver"]
    IR --> B["Internal API / DB service"]
```

Arrows indicate **logical relationships**—actual queries hit intermediate caches, forwarders, and delegations along the way.

### 30.2. Public Naming Decisions

- Give public web and API endpoints clear hostnames and valid TLS certificates.
- For CDN-backed `static`, plan `CNAME`/apex flattening cleanly.
- Plan TTL drops, health checks, and dual-running overlap during backend IP swaps.
- Never hardcode backend IPs into mobile or web clients.

### 30.3. Internal Naming Decisions

- Serve private internal names via split-horizon or private DNS.
- Never treat private DNS visibility as a **substitute for authentication/authorization**.
- Coordinate VPN, DoH, and browser policies so internal names do not leak or fail resolution.
- Protect internal APIs with mTLS, service identities, and RBAC.

### 30.4. Dependency and Resilience Rules

Services must never assume:
- DNS returns only one static IP.
- Returning an IP guarantees the backend is healthy.
- TTL expiry switches every client instantaneously.
- Every resolver obeys identical caching/stale rules.

Instead, build **connection timeouts, bounded retries, and idempotency keys** for side-effecting requests.

### 30.5. DNS Governance and Access Control

For sensitive DNS infrastructure:
1. Enforce strong MFA on DNS management accounts.
2. Separate production zone permissions cleanly.
3. Require code/config review, versioning, and audit trails.
4. Validate zone syntax and propagation across all authoritative servers.
5. Keep documented rollback snapshots of old records.
6. Monitor `NXDOMAIN`, `SERVFAIL`, DNSSEC errors, and unexpected zone edits.

DNS sits on the **critical path of almost every service**—a tiny zone or delegation error hits harder than most single-API bugs.

## 31. Three Incident Scenarios and Root-Cause Analysis

### Scenario A — Newly Created `quiz.academy.example.` Still Returns `NXDOMAIN`

**Hypothetical evidence:**

```text
Updated authoritative: quiz.academy.example. A 192.0.2.80
Recursive R1:          NXDOMAIN
Recursive R2:          A 192.0.2.80
```

**Hypothesis:** `R1` cached a prior `NXDOMAIN` whose negative TTL hasn't expired yet—or `R1` uses a different split-DNS/forwarder view, or secondary authoritative servers haven't synced.

**Investigation:**
1. Query every authoritative server directly and compare `SOA` serials and records.
2. Inspect `RCODE` and `SOA` in `R1`'s negative response.
3. Compare `R1` vs. `R2` policies and remaining negative TTLs.
4. Wait out negative expiry or refresh controlled internal caches.

**Never wave hands saying "the Internet hasn't propagated yet."** Name the exact cache tier or un-synced authoritative node.

### Scenario B — `dig` Returns the Right `A` Record, Browser Fails to Load

**Hypothetical evidence:**

```text
dig:      NOERROR, A 192.0.2.71
browser:  NET::ERR_CERT_COMMON_NAME_INVALID (illustrative)
```

**Hypothesis:** DNS resolved the configured IP cleanly, yet the endpoint's TLS certificate does not match the hostname (or hit the wrong virtual host/proxy).

**Investigation:** check SNI, certificate SANs, target port, TLS termination, CDN/proxy routing, and URL hostname. Do not touch DNS when the real fault is **TLS certificate setup on the endpoint**.

### Scenario C — Authoritative Answers Fine, One Resolver Always Returns `SERVFAIL`

**Hypothetical evidence:**

```text
Authoritative:       returns A RRset + DNSSEC records
Validating resolver: SERVFAIL
Other resolver:      may return A per non-validating policy
```

**Hypothesis:** broken DNSSEC chain (`DS`/`DNSKEY` mismatch, expired `RRSIG`, bad key rollover) or network/EDNS transport failure.

**Investigation:** inspect parent `DS`, child `DNSKEY`/`RRSIG` validity windows, network/EDNS replies, and resolver validation logs. Fix the signing/chain issue rather than turning off DNSSEC everywhere.

### 31.4. Essential Details to Log in DNS Incident Reports

- Exact timestamp with timezone.
- Resolver queried, server IP, and query tool.
- Exact domain name, `QTYPE`, `RCODE`, TTL, flags.
- Relevant Answer/Authority/Additional sections.
- Authoritative vs. recursive comparison.
- Whether failure sits in DNS, TCP, TLS, HTTP, or app logic.
- Configuration changes made, timestamps, and post-change verification.

Mask sensitive internal hostnames or private details before sharing externally.

## 32. Self-Practice Exercises with Suggested Answers

### Exercise 1 — URL Breakdown

Given `https://learn.academy.example:8443/courses/71`, which component is looked up in DNS? Does DNS return `/courses/71`?

**Answer:** DNS resolves hostname `learn.academy.example`. DNS does not return path `/courses/71`—the HTTP layer handles paths after connecting, and explicit port `8443` stays outside `A`/`AAAA` records.

### Exercise 2 — Domain Name and Multiple IPs

A domain has two `A` records and one `AAAA` record. Is DNS misconfigured because "every domain must have one IP"?

**Answer:** No. One `A` RRset can list multiple IPv4 addresses alongside an `AAAA` RRset for IPv6. Clients choose among them per policy and reachability.

### Exercise 3 — FQDNs and Trailing Dots

Explain the trailing dot in `api.academy.example.`. If you write bare `api` inside a zone file with `$ORIGIN academy.example.`, what full name does it become?

**Answer:** The trailing dot anchors an absolute FQDN to the DNS root. Un-dotted `api` is relative to `$ORIGIN`, expanding to `api.academy.example.`.

### Exercise 4 — Domains vs. Zones

`lab.academy.example.` is delegated to another operations team. Must it still live inside the `academy.example.` zone file?

**Answer:** No. Domain describes the namespace tree; zone describes the authoritative management boundary. Delegation splits `lab.academy.example.` into its own child zone.

### Exercise 5 — Resolver Roles

An app calls `getaddrinfo`; the OS stub resolver queries a recursive resolver. Who queries root/TLD/authoritative servers on a cache miss?

**Answer:** The recursive resolver (or its configured upstream forwarders), not the Python app itself.

### Exercise 6 — Does Root Store Every Website?

Why don't root DNS servers store `A` records for millions of websites?

**Answer:** Hierarchical delegation: root directs resolvers to TLD name servers, TLDs direct to zone name servers, and authoritative servers hold zone records.

### Exercise 7 — Glue Records

Zone `lab.academy.example.` uses name server `ns1.lab.academy.example.`. Why might the parent zone need a glue record?

**Answer:** The name server sits inside the delegated subdomain itself. Without parent glue, resolvers hit a circular loop needing to query `lab.academy.example.` to find the IP of `lab.academy.example.`'s own name server.

### Exercise 8 — `NS` vs. `CNAME`

A team wants to delegate `lab.academy.example.` to separate servers and proposes replacing `NS` with `CNAME`. Does that work?

**Answer:** No. `NS` performs authoritative zone delegation; `CNAME` aliases names and never delegates zone authority.

### Exercise 9 — `CNAME` vs. HTTP Redirect

`www.academy.example.` has a `CNAME` to `learn.academy.example.`. Will browsers automatically receive HTTP 301 and rewrite the URL bar to `learn.academy.example`?

**Answer:** No. `CNAME` resolves at DNS level without changing the browser's URL or HTTP `Host` header; HTTP redirects happen at the application layer.

### Exercise 10 — `CNAME` at Zone Apex

Why can't you place a standard `CNAME` at `academy.example.` alongside the zone apex `SOA` and `NS` records?

**Answer:** Traditional DNS forbids a `CNAME` from coexisting with ordinary data records like `SOA`/`NS` at the exact same owner name. Managed DNS providers use proprietary `ALIAS`/`ANAME`/flattening features to work around this.

### Exercise 11 — TTL Expiration

A resolver fetches an `A` RRset with TTL 600 s at `t=0`. The authoritative server updates it at `t=100`. Can the resolver still serve the old IP at `t=200`?

**Answer:** Yes, while cached TTL remains valid; authoritative edits never push-flush remote caches.

### Exercise 12 — Negative Caching

A user queries `new.academy.example.` before creation and gets `NXDOMAIN`. Moments later the `A` record is added. Why does that resolver still return `NXDOMAIN`?

**Answer:** It cached the `NXDOMAIN` response per negative caching rules (`SOA.MINIMUM`). Check authoritative servers and negative cache TTL.

### Exercise 13 — `NXDOMAIN` vs. `NODATA`

`learn.academy.example.` has an `A` record but no `MX` record. Querying `MX` returns `NOERROR` with an empty Answer section. Is that `NXDOMAIN`?

**Answer:** No—that is **`NODATA`** (the name exists, only that requested record type is absent).

### Exercise 14 — `SERVFAIL` Under DNSSEC

A validating resolver returns `SERVFAIL`, while authoritative DNS returns both `A` and `RRSIG`. Can we assume DNSSEC is valid simply because an `RRSIG` is present?

**Answer:** No. The signature may be expired/invalid, or the `DS`/`DNSKEY` trust chain may be broken, or network/EDNS transport failed. Inspect validation and signatures directly.

### Exercise 15 — UDP Truncation and TCP

A UDP DNS response arrives with `TC=1`. What should the client do? Is TCP 53 used exclusively for zone transfers?

**Answer:** Retry over TCP per protocol. TCP 53 also serves normal queries/large responses, not only zone transfers.

### Exercise 16 — `EDNS(0)`

What does `EDNS(0)` add to DNS? Does it eliminate all MTU and IP fragmentation issues?

**Answer:** It adds extension mechanisms including larger advertised UDP buffer sizes and options, yet never removes network Path MTU caps or fragmentation risks.

### Exercise 17 — DNSSEC vs. HTTPS

DNSSEC validated the `A` record cleanly. Can a browser skip verifying the website's TLS certificate?

**Answer:** No. DNSSEC secures DNS record integrity; TLS authenticates the web server endpoint and encrypts application payloads.

### Exercise 18 — DoH Privacy Scope

If a laptop uses DoH to resolver `R`, can `R` still see which domains the user looks up?

**Answer:** Yes. DoH encrypts only the client-to-`R` link—`R` sees every query and still contacts upstream servers.

### Exercise 19 — `CAA` Records

Does adding a `CAA` record replace installing a valid TLS certificate or checking it on clients?

**Answer:** No. `CAA` governs CA issuance policy; it never replaces TLS server certificates or validation.

### Exercise 20 — IPv6 Failures with Both `A` and `AAAA`

A browser receives both `A` and `AAAA` records, and IPv6 connectivity is broken on that Wi-Fi network. Will every dual-stack client always fail completely?

**Answer:** No. Happy Eyeballs clients fall back across address families cleanly, though behavior varies with client implementation and network timeouts.

### Exercise 21 — Split-Horizon DNS Over VPN

A VPN laptop resolves `api.academy.example.` to a private IP while an external machine resolves a public IP via `dig`. Is one of them definitely broken?

**Answer:** No—split-horizon DNS intentionally serves view-specific answers depending on resolver and network scope.

### Exercise 22 — Browser Differs from `dig`

OS `dig` returns the new IP while the browser keeps hitting the old IP. Name three possible causes.

**Hints:** browser internal DNS cache, persistent open TCP/TLS connections, browser private DoH/proxy settings, forwarder cache, or un-expired alias records.

### Exercise 23 — DNS Poisoning vs. TLS

An attacker poisons a resolver's cache with a fake IP. Why does proper HTTPS certificate validation remain a vital defense?

**Answer:** Clients require a valid CA-signed certificate matching the URL hostname—spoofing DNS alone gives the attacker no valid private key/certificate for that domain.

### Exercise 24 — DNS Rebinding in Backends

A backend checks user-supplied URLs by resolving hostname upfront, then later hits an internal IP on redirect/re-resolve. What is the risk and general defense?

**Answer:** SSRF against internal services. Validate and pin the **actual connected IP address**, enforce strict egress allowlists, re-check redirects, and require strong auth internally.

### Exercise 25 — Latency Model Calculation

Given cache hit rate `h=0.8`, hit time 3 ms, and miss time 53 ms, compute simple expected latency `E[L]`.

**Answer:** `0.8×3 + 0.2×53 = 2.4 + 10.6 = 13` ms (ideal expected value, excluding tail spikes).

### Exercise 26 — IP Cutover Plan

A platform moves its website to a new IP tomorrow. Outline a migration plan minimizing stale-TTL outages.

**Hints:** lower TTL well ahead of cutover; confirm all authoritative servers sync serials; verify new backend + TLS certs; update DNS; keep old endpoint alive through drain window; monitor logs/errors/caches; retire old host only when traffic drains safely.

### Exercise 27 — Picking Diagnostic Commands

You need to inspect recursive `MX` results, check authoritative `NS` delegation, and trace delegations. Which `dig` commands help?

**Hints:** `dig example.com MX`, `dig example.com NS`, and `dig +trace example.com A` (noting `+trace` bypasses local browser caches/DoH/forwarders).

### Exercise 28 — `hosts` Override

A machine maps a domain inside its local `hosts` file. Will editing the authoritative `A` record change `getaddrinfo` on that machine immediately?

**Answer:** No—if OS policy prioritizes `hosts`, the local static mapping overrides DNS indefinitely.

### Exercise 29 — One Hostname, Multiple Ports

`api.academy.example.` resolves cleanly, HTTPS port 443 fails, while port 8443 works. Is DNS necessarily broken?

**Answer:** Unlikely. `A` records carry zero port info—check URL port, firewall rules, server listeners, TLS config, and proxies.

### Exercise 30 — Designing DNS Monitoring

Propose monitoring checks for a multi-region platform using CDN steering, DNSSEC, and an internal VPN API.

**Hints:** monitor `NXDOMAIN`/`SERVFAIL`/timeouts per resolver, hit rates/latencies, DNSSEC chain validation, authoritative serial consistency, external vs. VPN resolution views, actual TLS/HTTP health checks, and zone-change audit alerts—not merely ICMP `ping`.

## 33. DNS Design and Operations Checklist

1. **Clear naming:** domains, zones, FQDNs, RR types, and public/private views clearly defined?
2. **Admin security:** MFA, least-privilege roles, change review, and audit logs on DNS control planes?
3. **Delegation:** parent `NS` and required in-bailiwick glue records accurate?
4. **Authoritative consistency:** all authoritative servers serving identical up-to-date zone data?
5. **`SOA`/serial:** serial increments and secondary transfers verified?
6. **`A`/`AAAA`:** pointing to right services, networks, and deployment stages?
7. **`CNAME`:** free of loops and apex conflicts?
8. **`MX`/`TXT`/`SRV`:** formatted cleanly per application specs without confusing hostnames with URLs?
9. **TTL:** tuned for churn/load/resilience, with pre-cutover lowering planned?
10. **Negative caching:** accounted for `NXDOMAIN`/`NODATA` retention when provisioning new names?
11. **Resolver stack:** accounted for OS, browser DoH, VPN, and proxy forwarders?
12. **Dual-stack:** verified both `A` and `AAAA` reachability independently?
13. **Transport:** UDP 53, TCP 53, EDNS(0), and `TC=1` fallback working cleanly?
14. **DNSSEC:** `DS`/`DNSKEY`/`RRSIG`/`NSEC` chains monitored and rotated safely?
15. **Privacy:** resolver selection, ECS policy, query logging, and DoH/DoT reviewed?
16. **Security:** recursion locked down, anti-poisoning active, strict TLS validation at endpoints?
17. **Abuse defense:** rate limits, ACLs, and anti-amplification measures active?
18. **Proxies/CDNs:** clear which component resolves names and selects origins?
19. **Service health:** never treating DNS answers as TCP/TLS/HTTP health checks?
20. **Client resilience:** multi-IP fallback, timeouts, bounded connection pooling?
21. **Migrations:** overlap drain periods and rollback snapshots prepared?
22. **Monitoring:** multi-vantage queries checking RCODEs separately from HTTP statuses?
23. **Split-DNS consistency:** private discovery and authorization boundaries cleanly separated?
24. **Capacity:** confirmed short TTLs don't overload resolvers/authoritative servers?
25. **Diagnostics:** capture name, `QTYPE`, resolver IP, timestamp, RCODE, TTL, flags, and authoritative baseline?
26. **Testing:** tested IP flips, fresh hostnames, bogus DNSSEC, dual-stack failure, and timeouts?
27. **Backend SSRF defense:** checked egress IP pinning across redirects/re-resolutions?
28. **Zero false trust:** never granting authorization purely because a private DNS entry exists?

## 34. Summary: Name Resolution Is a Chain of Contracts

DNS bridges **human-friendly names** to **network/service metadata** via a distributed hierarchical database. Apps call stub resolvers; recursive resolvers serve cached answers or walk delegations across root, TLD, and authoritative servers. Zones hold typed resource records—`A`, `AAAA`, `CNAME`, `NS`, `SOA`, `MX`, `TXT`, and more—serving distinct roles rather than a static 1-to-1 name-to-IP table.

**TTLs and negative caching** explain why zone edits and fresh names don't propagate instantaneously worldwide. **`NXDOMAIN`** differs from **`NODATA`**; `SERVFAIL` often signals upstream or DNSSEC trouble; and a valid `A` record never guarantees TCP, TLS, or HTTP works. Systematic diagnosis inspects **name -> resolver -> cache -> delegation -> authoritative -> transport -> connection -> application logic** in order.

**DNSSEC** authenticates DNS record integrity along a cryptographic trust chain, while **DoT/DoH/DoQ** encrypt client–resolver transport—neither replaces **website TLS**, authorization, recursion ACLs, SSRF defenses, or DNS admin account security.

For learning platforms combining APIs, CDNs, internal workers, and VPNs, solid DNS engineering balances **correctness, caching efficiency, smooth IP rotation, privacy, security, and resilience**. When incidents strike, never stop at "did DNS update?"—ask **which layer returned the answer, under what policy, and which link in the connection chain actually failed**.

**Key Takeaways:** **DNS resolves names through a hierarchy of zones, delegations, authoritative servers, and caches.** The typical flow runs **app/stub -> recursive resolver -> root/TLD/authoritative as needed -> RRsets & TTL -> app endpoint selection**. **`CNAME` is not an HTTP redirect; `NXDOMAIN` is not `NODATA`; DNSSEC is not encryption; DoH is not website TLS; and a valid IP never guarantees a healthy service.** Understanding these boundaries makes building, operating, and debugging Internet software far more reliable.
