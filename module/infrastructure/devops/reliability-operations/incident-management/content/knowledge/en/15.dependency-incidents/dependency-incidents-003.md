# Checking DNS, TLS, Connectivity, and Timeouts on the Call Path

> **Chapter:** Dependency Incidents  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** At 08:12, prepaid payment completion drops in region A. Checkout logs numerous 504s and Payment Adapter reports “upstream timeout,” yet the payment provider's status page remains green. Half the running pods continue calling the API successfully while newly started pods hit name resolution failures. After the network team changes egress settings, some requests clear DNS but stall during the TLS handshake. One engineer proposes raising timeouts to 60 seconds; another proposes shifting all traffic to provider B. Both options can cause new fallout if you do not yet know **which phase requests are stuck in** and whether transactions **were already approved externally**.

In dependency incidents, “cannot reach upstream” is a **symptom**, not a root cause. A request traverses multiple layers: domain name, resolver/cache, routing, network connection, TLS, proxy, connection pool, request/response, and business persistence. Errors or timeouts at each layer have **different checks, owners, and remedies**.

This lesson equips learners in **DEVOPS_INCIDENT_MANAGEMENT** to trace incidents from detection → impact classification → Incident Command → investigation → mitigation → recovery verification, while communicating with accurate confidence, improving runbooks, and running blameless drills.

**Learning outcomes:** After this lesson, learners will be able to:

1. Map a request path accurately and distinguish DNS resolution, TCP/QUIC connect, TLS handshake, request send, waiting for first byte, and receiving response.
2. Distinguish **NXDOMAIN, SERVFAIL, DNS timeout, wrong records, TTL/cache, split-horizon**, and the limits of DNS checks.
3. Inspect **TLS trust chains, SNI, ALPN, hostnames, cert expiration, mTLS, system clock, and TLS policies** without disabling verification.
4. Identify **connection refused, reset, SYN timeout, NAT/conntrack exhaustion, egress ACL, proxy, pool starvation**, and the difference between network reachability and business processing capability.
5. Design **timeout budgets, deadlines, per-attempt timeouts, retry/backoff/jitter** across multi-hop chains and side-effect risks.
6. Gather evidence by phase, error origin, region, version, instance, egress, and telemetry freshness before blaming a vendor.
7. Conduct **read-only/synthetic** checks with defined scope, authority, and stop conditions to locate breaks; understand limits of `dig`, `curl`, `openssl`, and traces.
8. Coordinate multiple owners in incidents involving shared DNS/network/Identity, record falsifiable hypotheses, and verify recovery via user outcomes.

## 1. What does the “call path” consist of?

For a typical external HTTP API, the flow includes:

1. **Application** reads the endpoint from config and picks account, region, and API version.
2. **Resolver** looks up addresses from hostname; caches/hosts files/service discovery may participate.
3. **Client** selects IPv4/IPv6, proxy/egress address, and opens a TCP connection—or QUIC/UDP for HTTP/3.
4. **TLS handshake** verifies server identity, certificates, SNI/ALPN, and optionally authenticates the client via mTLS.
5. **HTTP request** is sent over the connection; destination app and intermediate hops process it.
6. **Response** returns, or the connection closes/resets/times out.
7. **Business application** checks the result, writes to DB, emits events, and completes the user journey.

This flow may traverse **sidecars/service meshes, load balancers, gateways, DNS forwarders, NAT, CDNs, WAFs, egress proxies, or private endpoints**. You must know *which hops requests actually traverse*, rather than guessing from an older design diagram.

### 1.1. Phase diagram

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as App / SDK
    participant R as DNS resolver
    participant E as Egress / Proxy
    participant P as Provider endpoint
    participant D as DB / business state
    U->>A: Business request
    A->>R: Resolve hostname
    R-->>A: A/AAAA/CNAME or error
    A->>E: Establish connection
    E->>P: TCP SYN / QUIC path
    P-->>E: Transport established
    E->>P: TLS handshake (SNI, cert, ALPN)
    P-->>E: TLS authenticated
    A->>P: HTTP request over tunnel/connection
    P-->>A: Response / stream / reset
    A->>D: Persist result / reconcile
    D-->>U: Journey outcome
~~~

**This is a logical diagram**; it does not depict every exact handshake across every proxy setup. For example, TLS may terminate at an edge/proxy and re-establish a separate TLS connection to origin; QUIC/HTTP/3 combines setup differently from traditional TCP+TLS; and connections may be **reused**, so not every request repeats DNS/connect/TLS.

### 1.2. A request can fail at many points

| Phase | Components that can fail | Symptoms | Conclusions to avoid jumping to |
| --- | --- | --- | --- |
| **Endpoint selection** | Service config, feature flag, region routing | Calling wrong hostname/account | “Vendor down” |
| **Name resolution** | Stub resolver, cache, recursive/authoritative DNS | NXDOMAIN, SERVFAIL, DNS timeout | Target API is broken |
| **Connection setup** | Routing, firewall, NAT, proxy, server listener | SYN timeout, refused, reset | TLS/certificate is wrong |
| **TLS** | CA chain, hostname, SNI, clock, mTLS | Certificate verify, handshake failure | HTTP request was already sent |
| **Request write** | Socket, proxy, protocol | Broken connection/partial write | Provider definitely never got the request |
| **Response wait/read** | Server processing, queue, proxy, idle timeout | Read timeout, 502/504, reset | Provider definitely did not commit |
| **Business commit** | Adapter, DB, events, callbacks | 200 from provider yet missing order | User succeeded |

**Where the error is seen** (e.g., Checkout returns 504) differs from **where it originated** (e.g., adapter hit its own deadline, egress proxy emitted 504, or provider actually returned 504).

## 2. Multi-hop requests and boundaries of responsibility

A “prepaid order” journey may depend on internal Checkout API, internal Payment Adapter, shared DNS and egress, TLS at the vendor endpoint, an external PSP, and Order Database. The vendor operates its endpoint; Platform operates part of the network; Payments owns SDK, keys, timeouts/retries; Data owns order/payment state consistency.

| Layer | Common owner | What to record in the dependency catalog |
| --- | --- | --- |
| **Business API / SDK** | Internal service/integration owner | `service_id`, version, timeout, retry, idempotency, source route |
| **Service discovery / DNS** | Platform, cloud, or DNS provider; often multiple parties | zone, hostname, resolver chain, split-horizon, TTL, namespace/region |
| **Proxy / egress / NAT** | Network/Platform or managed provider | Route, egress IP, ACL, connection limits, pool, subnet/AZ |
| **TLS / trust / mTLS** | Security, integration owner, and provider | CA/trust store, cert rotation, SNI, ALPN, client identity |
| **Provider API** | Vendor + internal vendor liaison | endpoint, method, region/account, status/support route, rate limits |
| **Data / callback** | Data + integration owner; provider for outbound callbacks | transaction reference, durable inbox/outbox, reconciliation |

**Shared responsibility does not mean ambiguous responsibility:** Each party must be able to answer for the observations and state they manage. An external endpoint returning slowly may be a vendor bug; our client can still amplify it into a retry storm.

## 3. Diagnosis starts from users and data sources

In Incident Management, severity is never inferred from the raw count of NXDOMAINs or TLS errors alone. First establish **which journeys are failing**, to what extent, and for how long.

### 3.1. Initial triage questions

1. **Who is affected?** Region, tenant, customer segment, app version, transaction type, new vs. existing sessions.
2. **What is failing?** New login, payment authorize/capture, order creation, read-only query, SMS send, or DB update?
3. **Since when?** Estimated first impact, alert detected, nearby network/certificate/release changes; clear timezones?
4. **Is the data trustworthy?** Latest timestamp, sampling, missing collectors/regions, volume, and denominators.
5. **At which phase do failures occur?** DNS, connect, TLS, write, read, proxy HTTP status, or business commit?
6. **What shared dependencies exist?** DNS resolver, egress, NAT, SSO, CA/KMS, service mesh, cloud region?
7. **What is the data risk?** Might write/payment requests have committed at the provider before client timeouts?
8. **Who owns what?** Consumer owner, platform/network, DNS, security/cert, vendor liaison, and IC per policy?

Root cause does not need to be proven before declaring an incident. If user impact meets policy thresholds, responders **declare/coordinate first**, then systematically falsify hypotheses.

### 3.2. Recording three scope layers

| Layer | Example | Meaning |
| --- | --- | --- |
| **Observed impact** | 27% of valid paid-checkout requests failing in region A on fresh dashboard | Observed |
| **Potential blast radius** | Two other services also use region A DNS/egress | Potentially affected; needs verification |
| **Unknown exposure** | Low-traffic customers, background jobs, region B on failover | Insufficient evidence yet |

**Do not state “the whole PSP is broken”** when timeouts appear only from one egress. Conversely, do not state “only Checkout is failing” if telemetry for other services is stale.

## 4. DNS: name resolution is not a single simple step

DNS (Domain Name System) translates names into records suitable for service routing. In real applications, resolution may pass through:

**Application cache → OS stub resolver → local caching resolver → recursive resolver → forwarding zone → authoritative nameservers**.

Kubernetes can add CoreDNS, search domains, and `ndots`; service meshes/clouds may use private DNS, split-horizon, or environment-specific discovery. Clients sometimes reuse existing IP addresses from connection pools, so **not every HTTP request performs a DNS query**.

### 4.1. Relevant record types

| Record/mechanism | Role | Incidents it can cause |
| --- | --- | --- |
| **A** | IPv4 for hostname | Points to stale/wrong or unreachable IP |
| **AAAA** | IPv6 for hostname | Some clients select non-working IPv6 |
| **CNAME** | Alias to another name | Broken chain, missing target, multi-TTL caching |
| **SRV** | Service/port discovery in SRV-enabled systems | Wrong target/priority/port |
| **TXT** | Policy verification/metadata for integrations | Auth/config integration fails verification |
| **NS/SOA** | Zone authority and metadata | Wrong delegation/split-horizon |
| **DNSSEC** | DNS data authentication where deployed | Validation failure, chain of trust, clock/signed zone issues |
| **TTL/cache** | Permitted record caching window | Unsynchronized IP transitions; lingering negative caches |

**Not all API clients support SRV or enforce DNSSEC.** Record checks must match actual configuration rather than running arbitrary query lists and treating any absent record as broken.

### 4.2. NXDOMAIN, NOERROR/NODATA, SERVFAIL, REFUSED, and timeouts

| DNS result | Common interpretation | What to check |
| --- | --- | --- |
| **NOERROR + answer** | Resolver returned valid records for the queried type | Are IP/target right for region, env, TTL? |
| **NOERROR with no records of requested type (NODATA)** | Name may exist yet lacks A/AAAA or queried type | Record type, dual stack, CNAME chain, search suffixes |
| **NXDOMAIN** | Queried name does not exist per resolver's answer | Hostname/search domain, zone, negative cache, split-horizon |
| **SERVFAIL** | Resolver could not complete query processing | Upstream recursive/forwarder, DNSSEC validation, network, authoritative error |
| **REFUSED** | Server rejected query per policy | ACL, source IP, zone/recursion policy |
| **Timeout/no answer** | Client received no reply within budget | UDP/TCP reachability, resolver saturation, packet loss, client timeout |
| **Wrong/stale IP returned** | Answer received yet path mismatches current deployment | TTL, cache, split-horizon, record update, resolver path |

**NXDOMAIN does not mean the network is down**: the resolver successfully returned a negative response. **SERVFAIL does not mean the hostname does not exist.** **DNS timeouts do not prove the authoritative server is down**, as local resolvers or the network path may be failing.

### 4.3. Distinguish configured hostname from actual queried name

An app configured for `payment.example.test` may have search suffixes appended by the resolver or be called as a relative name. A log saying “lookup payment” is insufficient to confirm the actual QNAME/FQDN. Verify:

- Exact configured endpoint, environment, namespace, and trailing-dot/absolute semantics where needed.
- DNS search domains, `ndots`, resolver list, and how the runtime library picks resolvers.
- A/AAAA, CNAME, and TTL as actually received by the client; is IPv6 present?
- Overlapping private/public zones (split-horizon), conditional forwarding, and account/network paths.
- Negative caching after NXDOMAIN and caches in app, OS, proxy, or service mesh.

**Do not edit production DNS configs based on lookups from a laptop on a different network.** Local resolver answers depend on location, view, identity, and connectivity path.

## 5. TTL, caching, negative caching, and DNS change convergence

Changing a DNS record does not move all clients immediately. At the same moment:

- One instance holds an **old TCP/TLS connection** and does not re-resolve.
- Another instance holds a **positive DNS cache** until TTL expires.
- A new client sees only a **negative-cached NXDOMAIN** stored before the record existed.
- Resolvers A and B have **different views**, or only one side of a forwarding chain updated.
- Some clients prefer AAAA/IPv6 while others pick A/IPv4 or run Happy Eyeballs.

### 5.1. Why does impact appear only on new pods?

Suppose old pods keep connections open to the vendor API while new pods must resolve the hostname. When DNS forwarding degrades, new pods fail to connect while old pods continue calling over existing sockets. Checking only old pods can miss a **startup-time dependency**.

### 5.2. Measuring DNS change convergence properly

| Measurement | What to watch |
| --- | --- |
| **Resolver-level answers** | A/AAAA answers, RCODE, TTL at resolvers serving production |
| **Client-level name resolution** | Which resolver does the app/library actually use, and does it cache? |
| **Connection reuse** | How long are sockets held; do they still target old IPs? |
| **Traffic destination** | Which IPs/regions do live requests actually reach post-change? |
| **End-to-end journey** | Are journeys succeeding across cohorts, not just lookups? |
| **Error during convergence** | DNS/connect/TLS error rates over time |

Low TTLs do not guarantee every client obeys them strictly: apps, proxies, connection pools, and resolvers each behave differently. **Never promise traffic shifts equal to TTL** without measuring client behavior.

### 5.3. Risks of flushing caches or forcing resolvers

Flushing cluster-wide DNS caches or switching resolvers can trigger a **thundering herd**, overload DNS, and mask the root cause. Changing records for all consumers can widen the blast radius. Changes need scope, owner, approval, before/after checks, and stop conditions. During an incident, prefer **one pod/canary/read-only** testing before broader shifts where appropriate.

## 6. DNS verification workflow from the failing environment

A DNS check is valuable only when recording **query source, resolver, QNAME, QTYPE, timestamp, result, and where the real client runs**.

### 6.1. Sequence

1. **Confirm lookup errors in the app:** exception class, exact hostname, and request/correlation ID—do not guess from 504s.
2. **Pick an equivalent test location:** same region/network/namespace/pod role or authorized diagnostic host.
3. **Inspect the resolver the client uses:** OS config, stub, proxy, CoreDNS/forwarder, and caching layer.
4. **Query the right QNAME and record types:** A, AAAA, CNAME as relevant, against both default and approved specific resolvers.
5. **Compare multiple sources:** old vs. new pods, region A vs. B, resolver A vs. B; note env, cache, and egress differences.
6. **Check the resolver chain:** if authoritative is right yet recursive is wrong, suspect cache/forwarder/validation; if all are wrong, inspect zone/delegation/policy.
7. **Record evidence and owner:** RCODE, TTL, response time, source, timestamp, and test limitations.

### 6.2. Read-only diagnostic command examples (illustrative)

The names **api.example.invalid** and **192.0.2.53** are placeholders, not live endpoints. Run only in authorized environments without tokens/secrets. Commands may need adjustment for actual OS and tools.

~~~sh
# Inspect records via default resolver (DNS test only, does not verify HTTP)
dig api.example.invalid A
dig api.example.invalid AAAA

# Compare against an organization-approved resolver
dig @192.0.2.53 api.example.invalid A

# Observe RCODE, answer/TTL, and query time from dig output
dig +time=2 +tries=1 api.example.invalid A

# Check OS-level name resolution interface, if available
getent ahosts api.example.invalid
~~~

**Important limitations:**

- **`dig`** usually queries DNS directly; **`getent`** goes through OS name resolution (NSS on Linux) and may differ from app runtimes.
- Do not use **`dig +trace`** as truth for private/split-horizon zones; public Internet authoritative queries do not know private views.
- Querying public resolvers may **not represent production** and can even leak internal names; use only approved resolvers matching the right view.
- Do not use **`/etc/hosts` overrides** or hardcode production IPs to “shortcut” without authority, TLS/SNI checks, and data dependency checks.
- A valid DNS answer **does not prove** TCP/TLS connectivity or business outcomes succeeded.

### 6.3. Sample DNS results table

| Test source | Resolver | QNAME/QTYPE | RCODE | Answer/TTL | Time | Scoped conclusion |
| --- | --- | --- | --- | --- | --- | --- |
| Old pod region A | Internal resolver A | api.../A | NOERROR | Old IP, TTL remaining | 12 ms | May be using old cache/route |
| New pod region A | Internal resolver A | api.../A | SERVFAIL | None | 210 ms | Needs forwarding/validation investigation |
| New pod region B | Internal resolver B | api.../A | NOERROR | New IP | 18 ms | Region B differs; does not prove provider healthy |

Numbers are hypothetical. Use **real records with timestamps and scope** in incident records; do not post internal hostnames or private IPs in public channels if policy prohibits it.

## 7. TLS: Being able to connect does not mean being able to authenticate

TLS establishes a protected channel and verifies identity appropriately. For standard HTTPS, the TLS handshake negotiates version/cipher, presents the server certificate, and verifies the trust chain and hostname; deployments may also use **SNI**, **ALPN**, session resumption, and **mutual TLS (mTLS)** to authenticate the client.

### 7.1. Common TLS checks

| Component | Role | Common failures |
| --- | --- | --- |
| **SNI (Server Name Indication)** | Helps server/proxy choose virtual host and cert by hostname | Wrong hostname cert returned or misrouted |
| **Certificate hostname / SAN** | Verifies destination name matches certificate | Hostname mismatch |
| **CA chain/trust store** | Validates trusted signer/cert | Unknown CA, missing intermediate, outdated trust store |
| **Certificate validity** | Certificate within valid time bounds | Expired, not yet valid; clock skew |
| **TLS version/cipher suites** | Both sides agree on supported algorithms and version | Protocol version/cipher mismatch |
| **ALPN** | Selects application protocol (`h2`, `http/1.1`, etc.) | Negotiation/proxy incompatibility |
| **mTLS client certificate** | Server requires client identity | Missing/expired client cert, wrong private key/permissions |
| **Revocation/OCSP per policy** | Handles cert revocation status if enforced | Stapling, reachability, validation policy issues |
| **Session reuse/resumption** | Reduces handshake overhead | Fails only on new connections or after rotation |

**TLS handshake success does not prove the HTTP API succeeded.** The server may still return 403 for account permissions, 5xx on backend failures, or internal DB commits may fail.

### 7.2. SNI and Host header are different

- **SNI** is sent during the TLS handshake to select identity/virtual host before HTTP.
- **HTTP Host header or `:authority`** belongs to the HTTP layer, sent after TLS and used for request routing.

A proxy may establish TLS to one name and send a different `Host`/`:authority`. Changing the `Host` header alone will not fix certificate errors if SNI/verified hostname remain mismatched. When diagnosing, know the **TLS verification hostname, SNI, destination address, and HTTP authority**; never disable certificate verification to bypass errors.

### 7.3. Why do TLS failures appear only after a rollout?

Old pods may retain cached TLS sessions or older trust stores; new pods use a newer/older base image CA bundle; proxies change SNI/ALPN; client SDKs upgrade TLS stacks or the provider recently rotated certificates. Checking only “is the cert expired?” misses **CA chain, hostname, mTLS policy, or ALPN** failures.

### 7.4. Recording exactly where TLS terminates

A request may traverse:

**Client —TLS→ Edge —TLS or HTTP→ App —TLS→ Egress Proxy —TLS→ Provider**.

Each segment has its own **certificates, trust stores, SNI, client identities, and owners**. A TLS error on **app → provider** is not a public certificate failure on **client → edge**. Runbook diagrams should label each **connection segment** so teams investigate the right hop.

## 8. Safe TLS verification workflow

### 8.1. Verification steps

1. Identify **actual hostname, resolved IP, port, source region, proxy route, and TLS termination point**.
2. Separate **DNS/connect failures** from TLS alerts/verification failures; if TCP fails, do not blame certificates yet.
3. Record **SNI, expected verify name, certificate SAN/issuer/expiry, chain, and client trust store**.
4. Verify **TLS version, ciphers, ALPN, and mTLS requirements** against the contract.
5. Compare stable/canary, old/new pods, and runtime versions under controlled conditions.
6. Check certificate/CA rotation timestamps, system clocks/NTP, and gateway/proxy changes.
7. Test from an **authorized, read-only** source keeping TLS verification enabled per policy and logging no secrets.

### 8.2. Reference command examples

~~~sh
# Exploratory TLS check for an authorized hostname; send no credentials.
# Replace <HOST> and <PORT> with approved targets.
openssl s_client -connect api.example.invalid:443 -servername api.example.invalid -verify_return_error

# Verify certificate hostname if supported by OpenSSL version.
openssl s_client -connect api.example.invalid:443 -servername api.example.invalid -verify_hostname api.example.invalid -verify_return_error
~~~

**Note:** `s_client` uses OpenSSL's own trust store and verification behavior, which **does not necessarily match** Java, Go, Node, browsers, sidecars, or app SDKs. Seeing `Verify return code: 0` from CLI tools **does not replace** real client TLS validation, especially when mTLS, proxies, or ALPN differ. Some environments mandate egress proxies, so direct connections from a test host may not follow production paths.

### 8.3. What never to do as a “quick TLS fix”

- Never enable options that **skip TLS certificate verification** in production just to get an HTTP 200.
- Never paste private keys or client certificates into chat, tickets, logs, or personal laptops.
- Never replace system-wide trust roots or open mTLS configs without authority and blast radius review.
- Never force mismatched IP/Host/SNI combinations to “trick” a gateway without Security and service owner approval.
- Never assume a certificate swap is harmless when a service mesh or shared ingress serves many consumers.

If a vendor's certificate is genuinely broken, engage the vendor liaison and evaluate **safe functional degradation**, never trading away security to hide an incident.

## 9. Network connectivity: TCP, QUIC, and distinct failure modes

After DNS, the client needs a **transport path to the destination IP**. For typical HTTP/1.1 or HTTP/2, transport uses TCP; HTTP/3 uses QUIC over UDP. Failure models differ; do not apply “TCP connect succeeded” to every QUIC request.

### 9.1. TCP connect is not an application response

- **SYN timeout:** TCP handshake does not finish within budget; can stem from packet loss, firewall drops, routing, unreachable server, or overload.
- **Connection refused (RST on connect):** Destination or intermediary actively refuses; suggests no listener or a reject policy, though you must identify **who emitted the RST**.
- **Connection reset after connect:** Server, proxy, firewall, or endpoint closed the socket; inspect timing and which side sent the reset.
- **Connected yet no response:** Possible server queueing, app lock, proxy buffering, pool starvation, or client timeout; being able to “ping” explains nothing about business logic.
- **Packet loss/retransmissions:** Inflates tail latency, potentially per AZ, route, MTU/path, or load; check matching telemetry.

**Successful ping/ICMP does not prove TCP 443 works**, since ICMP follows different policies and paths; **failed ping does not prove an API is unreachable**, as ICMP is often legitimately blocked.

### 9.2. QUIC/HTTP/3

QUIC runs over UDP and integrates TLS 1.3 into the transport handshake, rather than “TCP connect then TLS handshake” like HTTP/2 over TCP. When HTTP/3 fails while HTTP/2 succeeds, check **UDP filtering, QUIC policies, proxy support, ALPN, and fallback behavior**. Do not assume switching to HTTP/2 is always safe or feature-equivalent; verify the contract and actual client.

### 9.3. Paths can be asymmetric

Requests may leave via egress A while replies return via a different route; stateful firewalls or NAT can drop or reset asymmetric flows. An external API may accept connections only from allowlisted egress IP subnets. Testing from a personal laptop or CI runner proves nothing about production connectivity.

## 10. NAT, firewalls, conntrack, and connection pools

An external dependency may report “timeout” when the bottleneck actually sits in **shared outbound infrastructure** inside your organization.

### 10.1. Common bottlenecks

| Source | Mechanism | Manifestation |
| --- | --- | --- |
| **NAT port exhaustion** | Too many connections/destination tuples exhaust available source ports | Connect timeouts/resets rise at high concurrency |
| **Conntrack table pressure** | Device/node lacks session-tracking slots | Packet drops or erratic connection failures |
| **Firewall/ACL** | New rule blocks source/destination/port | Only one subnet/region fails, via timeout or rejection |
| **Proxy connection cap** | Shared proxy hits session/backend connection limit | 503/502/timeouts across several consumers |
| **Client pool exhaustion** | Thread/connection pool cannot lease a socket on time | Stuck waiting on local pool; upstream never saw the request |
| **Ephemeral port pressure** | Client runs out of local ports for new connections | Connect/bind errors depending on runtime/OS |
| **DNS/proxy sidecar overload** | Shared sidecar/resolver saturates | Elevated tail latency across multiple dependencies |
| **MTU/path issue** | Large handshake packets or payloads fail | Small connections succeed while large requests hang |

### 10.2. Separating “waiting for pool” from “waiting for provider”

Suppose an HTTP client times out after 3 seconds, spending the first 2.7 seconds **waiting on the internal connection pool** and only 0.3 seconds talking to the provider. An aggregate log saying “PSP timeout” misleads investigators. Telemetry must break down:

**pool_wait → DNS (when needed) → connect → TLS → request_write → server/first_byte → response_read → business_commit**.

Because DNS/connect/TLS often happen **at connection creation** rather than per request, monitor both **connection lifecycle** and **request lifecycle**.

### 10.3. Assessing shared egress

If multiple apps calling external APIs time out after a NAT change, that is a **candidate common-mode failure**. Do not jump to assuming all vendors broke: slice by egress IP, subnet, AZ, NAT metrics, connection churn, retries, and unrelated external APIs. The IC should bring in the **Network/Platform owner** and consumer owners to measure user impact separately.

## 11. HTTP/1.1, HTTP/2, gRPC, and connection reuse

A client may open many HTTP/1.1 connections, multiplex streams over HTTP/2, or use gRPC with distinct deadlines and status codes. On failure:

- **HTTP/2 stream reset** differs from TCP connection reset; one stream can fail while the underlying connection stays open.
- **gRPC `DEADLINE_EXCEEDED`** is a client/server deadline status; **it does not by itself reveal network phase or commit state**.
- **Connection reuse** sends new requests over existing connections to old IPs/endpoints even after DNS changes.
- **Mismatched idle timeouts** across LB, proxy, server, and client can cause resets on the first request after an idle period.
- **GOAWAY/draining** can be a normal part of rollouts, yet unsafe client retries can impact business state.
- **Head-of-line blocking** and stream/connection caps can inflate tail latency even when the upstream server is not globally overloaded.

**Do not switch clients randomly between HTTP/1.1, HTTP/2, and HTTP/3** without knowing contracts, proxies, and telemetry paths. For gRPC, record method, deadline, status code, trailers, and stream lifecycle.

## 12. Timeouts are multiple clocks, not one number

Each layer can enforce a distinct timeout:

| Timeout/deadline | Purpose | When expired you may see |
| --- | --- | --- |
| **DNS lookup timeout** | Bound waiting on domain resolution | DNS timeout/lookup failure |
| **Pool acquisition timeout** | Bound waiting to borrow a client connection | Pool exhausted/lease timeout |
| **Connect timeout** | Bound transport setup | Connect timeout, route/ACL hypothesis |
| **TLS handshake timeout** | Bound TLS negotiation/verification | Handshake timeout/error |
| **Write timeout** | Bound sending request body | Partial send or broken connection |
| **Response-header / first-byte timeout** | Bound waiting for initial reply | Read/response timeout, backend/proxy hypothesis |
| **Read/idle timeout** | Bound gaps between incoming data | Stream idle timeout; possibly partial response |
| **Per-attempt timeout** | Bound a single attempt | Retries may repeat if policy allows |
| **Overall deadline** | Bound total duration of an operation/request | `DEADLINE_EXCEEDED` or app-level timeout |
| **Gateway/ingress timeout** | Protect an intermediate hop | Gateway/proxy-emitted 504 |
| **Business deadline** | Limit how long users wait or business validity lasts | Request rejected/degraded even if API finishes late |

### 12.1. Relationships among clocks

The **overall deadline** encompasses local queueing, DNS/connect/TLS, multiple attempts, backoff, and result persistence. Setting every hop's timeout to 30 seconds can subject requests to **multiple 30-second waits**, far exceeding user patience.

Hypothetical example for a journey with a **6-second deadline**:

- App validation + pool wait: 0.5 seconds.
- DNS/connect/TLS when needed: 1 second.
- Provider attempt: 3 seconds.
- Budget for DB update/response: 1 second.
- Safety margin: 0.5 seconds.

Not every request executes these steps sequentially, and real tail latencies do not simply add linearly. Still, the **reasonable worst-case total** should stay within the journey target whenever possible. Never set child timeouts equal to the full parent deadline while permitting sequential retries.

### 12.2. Distinguish timeout from cancellation

A client may **stop waiting** when a deadline expires, yet the provider or DB may **continue processing** if cancellation is not propagated and honored by protocol/app logic. Client cancellation is not proof the provider rolled back a transaction. For side-effecting operations, enforce **status queries, idempotency, and reconciliation**.

## 13. Designing timeout budgets across multi-service paths

Suppose an order journey traverses:

**Edge → Checkout → Payment Adapter → PSP → Order Database → client response.**

If Edge has an 8-second deadline while Checkout calls Payment Adapter with a 10-second timeout, a late reply from Payment Adapter can arrive **after Edge has given up**. The user sees a timeout while PSP approved payment and Order DB may have/is committing the order.

### 13.1. Top-down budgeting principles

1. **Set the end-to-end deadline** based on user outcomes/SLOs and approved product limits.
2. **Allocate remaining budget** across hops, including queue wait, DNS/connect/TLS, upstream processing, data persistence, response, and margin.
3. **Propagate remaining deadline** to child calls where protocols/SDKs support it; do not mint longer fresh deadlines deeper in the stack.
4. **Reserve room for controlled termination**: persist UNKNOWN state, durable events, and return clear status to the user.
5. **Constrain retries inside the same overall budget**, counting backoff, jitter, and pool waits.
6. **Separate read-only/idempotent from write-side-effect operations**; use distinct retry policies.
7. **Measure latency distributions** and phase breakdowns rather than picking timeouts from mean latency.

### 13.2. Timeline illustrating mismatched budgets

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge (5s deadline)
    participant A as Checkout (8s upstream)
    participant P as PSP
    participant D as Order DB
    C->>E: Create prepaid order
    E->>A: Request
    A->>P: Authorize payment
    Note over P: PSP processes slowly
    E-->>C: 504 after 5 seconds
    P-->>A: Authorized at 6 seconds
    A->>D: Attempt order commit
    Note over A,D: Client stopped waiting; final state may be unclear
~~~

This diagram illustrates one scenario; depending on design, client cancellation may abort or continue downstream work. **Do not assume** PSP/DB definitely completed as drawn without verifying evidence.

### 13.3. Budget checklist

| Component | Deadlines/timeouts to know | Metrics to track |
| --- | --- | --- |
| Client/mobile | User-facing timeout, retry policy | User retry rate, duplicate intents |
| Edge/API gateway | Request timeout, idle timeout, retry policy | 504 origin, upstream duration |
| Checkout | Overall deadline and local wait time | Request queue age, remaining time |
| Payment Adapter | Pool wait, connect/TLS, per-attempt, overall | Per-phase timings, attempts/operation |
| PSP | Contracted timeout/latency, status query semantics | Provider request IDs, processing state |
| Order DB | Transaction/lock timeout, commit semantics | Commit success, lock wait, transaction IDs |

**There is no universal “standard” timeout for every service.** Provider contracts, product expectations, tail latency distributions, and retry safety determine concrete values.

## 14. Retries, backoff, jitter, and retry storms

A timeout is not necessarily solved by “trying again.” When multiple layers retry independently, total attempts can grow exponentially.

### 14.1. Amplification illustration

A logical request flows through **Client → Checkout → Adapter → PSP**. If Client retries up to 3 times, Checkout retries up to 3 times per attempt, and Adapter retries up to 3 times per attempt, **one intent can generate up to 27 provider attempts** in worst-case conditions. This is a boundary illustration, not a default measurement.

| Layer | Illustrative max attempts | Impact if uncoordinated |
| --- | --- | --- |
| Client | 3 | User sees timeout and retries |
| Checkout | 3 per client attempt | Multiplies calls to Adapter |
| Adapter | 3 per Checkout attempt | Floods PSP with traffic |
| Potential total | 3 × 3 × 3 = 27 | Quota exhaustion, 429s, side-effect risks |

**Adding backoff alone does not make retries safe.** Payments require idempotency keys, key scoping, and status queries; once state is UNKNOWN, retries usually must be blocked or routed through reconciliation per contract.

### 14.2. Disciplined retry design

- **Unified retry budget:** Bound total attempts/time across a call path instead of multiplying per layer.
- **Exponential backoff with jitter:** Spread retry timing to reduce synchronized load spikes.
- **Retry only classified errors:** DNS/TLS/401/invalid payload errors rarely heal on retry; 429s must obey provider guidance where applicable.
- **Idempotency for writes:** Reuse the same business intent ID/key; query status when outcome is unclear.
- **Circuit breakers, bulkheads, and concurrency limits:** Prevent one slow dependency from starving all threads/pools.
- **Metrics:** Original operations, retries, attempts, retry reasons, provider 429s, pool waits, final outcomes.
- **Stop conditions:** Halt retry escalation if 429s, pending payments, duplicate effects, or saturation rise.

### 14.3. Interpreting HTTP responses after a timeout

Even if a retry returns **200**, never assume the prior attempt failed. Both attempts may have been approved if idempotency was not guaranteed. When verifying recovery, **reconcile transactions, orders, webhooks, and side effects**.

## 15. Distinguishing HTTP 502/503/504 from transport timeouts

### 15.1. Tracing the exact emitter

| Observed error | Where it can occur | Questions |
| --- | --- | --- |
| **502 Bad Gateway** | Gateway/proxy saw invalid upstream response or connection failure | Which gateway emitted the code; did upstream actually send HTTP? |
| **503 Service Unavailable** | App/gateway/provider overloaded, unavailable, circuit open | Did someone actively reject; quota or capacity? |
| **504 Gateway Timeout** | A gateway/proxy received no timely response | Which proxy hop, which deadline, did the provider even see the request? |
| **Client read timeout exception** | SDK received no bytes/response within budget | Was there a provider HTTP response or only a local exception? |
| **Connection reset/broken pipe** | Socket closed during send/read | Closed by proxy, server, or network; was the full request sent? |
| **gRPC `DEADLINE_EXCEEDED`** | RPC deadline expired | Which client/server deadline; what was the final side effect? |

There is no rule that “504 means vendor timeout” or “502 means provider 502”; gateways and SDKs frequently **translate errors**. Logs must capture **`error_origin`, `proxy_upstream_status`, `provider_response_observed`, `transport_phase`, and elapsed time**.

### 15.2. One log line is not enough

**Insufficient:** “Payment provider error: 504.”

**Much more useful:** “09:17:32+07, region A, sdk v3, source egress X, logical_operation=authorize, attempt=2, DNS=12ms, pool_wait=80ms, connect=31ms, TLS=70ms, response_wait=2100ms, overall_deadline=2300ms, provider_http_response_observed=false, error_origin=client_read_timeout, transaction_status=UNKNOWN.”

This example indicates a **local read timeout**, not that the PSP emitted HTTP 504. Values are illustrative; in production verify instrumentation accuracy, clocks, and timing boundaries.

## 16. Multi-layer observability: from client to business outcome

### 16.1. Four-layer model

| Layer | Purpose | Signals |
| --- | --- | --- |
| **User journey** | Establish severity and recovery targets | Valid new logins, checkout completion, accurate bookings, timely SMS |
| **Application/SDK** | Measure phases, config, and self-amplification | Error origin, attempts, pool wait, DNS/connect/TLS/read, circuit state |
| **Network/provider** | Locate egress, route, endpoint, and external health | Resolver RCODEs, NAT metrics, firewall drops, TLS alerts, vendor status/request IDs |
| **Data/callback** | Determine side effects and residual fallout | Provider ledger, DB commits, idempotency, webhook age, DLQ |

One dashboard is not enough. **User SLIs** establish impact; intermediate layers localize and guide mitigation; **data/callback SLIs** prevent false recovery declarations.

### 16.2. Required segmentation labels

- `service_id`, `environment`, `version`/`config_revision`;
- `region`, `AZ`, `subnet`, or egress route;
- `dependency_id`, endpoint/API method, vendor account/tenant;
- connection reuse vs. new connection;
- source pod/node and time since startup;
- IP family (IPv4/IPv6) if applicable;
- error origin, DNS RCODE, transport phase;
- protocol version (`h1`/`h2`/`h3`), TLS version/ALPN where meaningful;
- retry attempt index, overall deadline, timeout category;
- business operation class and outcome state;
- metrics freshness/coverage, sample count.

**Avoid high-cardinality metric labels:** Do not use raw transaction IDs, user IDs, emails, tokens, or request IDs as metric labels. Use structured logs/traces with appropriate access controls and protected correlation for per-request detail.

### 16.3. Tracking data freshness

Failed collectors can leave dashboards **frozen green**. Track:

1. Last sample timestamp and ingest delay;
2. Sampling coverage, missing spans/regions;
3. Counter resets/cold starts, low-traffic cohorts;
4. Clock synchronization across client, proxy, and provider;
5. Independent measurement sources when primary telemetry is unreliable.

Never treat “no errors seen” as proof of health without verifying **real requests were actually observed**.

## 17. Sample phase-measurement event on a call path

This YAML illustrates a **redacted log/trace schema**, not a direct collector configuration:

~~~yaml
dependency_call:
  event_version: "example-1.0"
  incident_id: INC-EXAMPLE-2026-245
  service_id: payment-adapter
  environment: production
  region: region-a
  release: sdk-v3
  dependency_id: psp-a
  endpoint_class: payment-authorization

  routing:
    hostname_class: approved-provider-host
    ip_family: ipv4
    egress_route_id: egress-a
    reused_connection: false

  timing_ms:
    pool_wait: 80
    dns: 12
    connect: 31
    tls_handshake: 70
    request_write: 6
    first_byte_wait: null
    observed_response_wait: 2100
    total_elapsed: 2299
    overall_deadline: 2300

  dns:
    qtype: A
    rcode: NOERROR
    resolver_class: internal-recursive
  tls:
    verification_status: SUCCESS
    sni_class: provider-host
    alpn: h2
    mutual_tls: false

  result:
    provider_http_response_observed: false
    application_http_status_emitted: 504
    error_origin: client_read_timeout
    business_operation_status: UNKNOWN
    logical_operation_count: 1
    attempt_number: 2
    idempotency_reference_present: true
    reconciliation_required: true

  evidence:
    trace_ref: "<protected trace reference>"
    provider_request_ref: "<protected reference or unavailable>"
    clock_and_data_freshness_verified: true
~~~

**Example limitations:** Timings may not sum exactly like a stopwatch due to overlapping intervals, connection reuse, or async operations. In real systems, define every field strictly rather than forcing 0 or negative numbers for unmeasured steps. For unstarted or unmeasured phases, record **`null`/`NOT_OBSERVED`** instead of `0 ms`.

### 17.1. What if the client reused a connection?

When `reused_connection=true`, DNS/connect/TLS typically did not run for the **current request**; never conclude “DNS is healthy at 0 ms.” Track connection-creation and resolver-health metrics separately to monitor new-connection viability, especially during rollouts, autoscaling, or failovers.

## 18. Read-only diagnostic tools and their limits

Not every OS includes every tool. Responders should know the **capabilities and limits** of each check instead of copy-pasting production-mutating commands from the Internet.

### 18.1. Tool matrix

| Tool/source | Good for verifying | Does NOT prove |
| --- | --- | --- |
| **`dig`/`nslookup`** | DNS records, RCODE, TTL from a specified resolver | That the app uses that resolver or TLS/API is healthy |
| **`getent` / OS resolver diagnostics** | OS name resolution in that environment | That app runtime caches/sidecars match OS behavior |
| **`curl -v` / timing** | DNS/connect/TLS/HTTP on a test path with explicit config | That provider committed a business transaction or app SDK matches `curl` |
| **`openssl s_client`** | TLS handshake/cert/chain/SNI/ALPN on test path | That real SDK mTLS/proxy/trust store behaves identically |
| **`ss` / `netstat`** | Socket states, connections, local pressure | Network-wide routing or provider health |
| **Traceroute/`mtr` per policy** | Hints on hop paths and loss/latency | That ICMP hop loss causes TCP request failure |
| **Cloud NAT/Firewall metrics** | Quotas, dropped packets, connection pressure | Direct impact on a specific business operation |
| **Service mesh/proxy stats** | Upstream resets, response flags, pending requests, circuit state | Provider ledger/commit state |
| **Distributed traces** | Span timings and instrumented causal context | Whole traffic picture if sampled or gapped |
| **Vendor request/status API** | Transaction/account status per contract | That Order DB/notifications are consistent |

### 18.2. Non-side-effecting HTTPS check examples

These commands **illustrate syntax**. Use only approved health/read-only endpoints or synthetics; never include authorization headers, tokens, or customer payloads. Never send real POST/payment requests to “test connectivity.”

~~~sh
# GET against a read-only endpoint authorized by the organization/provider
curl --verbose --connect-timeout 3 --max-time 8 https://api.example.invalid/health

# Print curl timings when supported by the installed curl version.
# Check the local curl -w docs before using.
curl --silent --show-error --output /dev/null \
  --write-out 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  --connect-timeout 3 --max-time 8 https://api.example.invalid/health
~~~

**Explanation:** `curl` timing variables are typically **cumulative marks from request start**, not independent phase durations. Roughly: DNS duration ≈ `time_namelookup`; connect increment ≈ `time_connect − time_namelookup`; TLS increment ≈ `time_appconnect − time_connect`; server/first-byte includes multiple factors. With proxies, connection reuse, HTTP/3, or redirects, interpret marks according to the actual path.

**Never use `curl -k`/`--insecure`, never pass tokens on command lines saved in shell history**, and never assume vendor `GET /health` is always allowed or reflects business APIs. In production, prefer **approved synthetic endpoints and SDK instrumentation** over ad-hoc CLI checks.

### 18.3. HEAD, GET, and differing status codes

Some APIs support GET/POST only and not HEAD; receiving 405 to a HEAD check is **not a provider outage**. A 200 on `/health` does not guarantee payment authorization works. Avoid checks with mismatched semantics that lead to false health conclusions.

## 19. Controlled comparative testing without causing new incidents

### 19.1. Comparison pairs that isolate faults

| Comparison | If different, suggests | Confounders to inspect |
| --- | --- | --- |
| **Old pod vs. new pod** | Cache/connection reuse, image, CA bundle, DNS config, startup dependency | Node/AZ, traffic, account, app version |
| **Region A vs. B** | Regional resolver/egress/network/provider endpoint | Account, quota, release, IP family, data |
| **Stable vs. canary SDK** | Regression in timeout/pool/TLS settings | Feature flags, cohort, traffic mix |
| **One external API vs. others on same egress** | Shared network path may be failing | DNS, protocol, auth, differing load |
| **Client SDK vs. approved synthetic** | Separates config/runtime from shared path | Credentials, TLS trust, SNI, proxy, method |
| **IPv4 vs. IPv6 by design** | Dual-stack path differences | DNS AAAA, client preference, network policy |
| **Fresh DNS lookup vs. reused connection** | Hidden resolver/connection-establishment fault | Version, pool, cache, and age |

### 19.2. Testing procedure

1. State a **falsifiable hypothesis**: “If region A DNS forwarding is broken, new pods in A will see SERVFAIL while old pods reusing connections can still succeed.”
2. Identify **variables to hold constant**: hostname, API method, account, workload, source network.
3. Choose the **safest check**: read-only queries, side-effect-free synthetics, existing logs/traces.
4. Record **scope and timestamp**; expose no secrets or PII.
5. Confirm telemetry freshness and verify measurement tools do not share the failure domain under test.
6. Label findings **CONFIRMED/CREDIBLE/HYPOTHESIS/UNKNOWN**, noting limitations.
7. Approve production changes strictly via **runbooks, authority, stop conditions, and impact assessment**.

If a branch cannot be tested safely, record **NOT TESTED** and escalate to the owner; never take unsafe actions merely for certainty.

## 20. Avoiding common misdiagnoses

| Observation | Premature conclusion to avoid | More valuable check |
| --- | --- | --- |
| Lookup succeeds from laptop | DNS inside production pods is healthy | Resolver inside pod/node, split-horizon, cache |
| Ping to IP succeeds | TCP 443/TLS/HTTP work end-to-end | App-level reachability and phase breakdowns |
| TLS handshake works in OpenSSL | SDK authentication works | SDK trust store, mTLS, SNI/ALPN |
| `curl` health returns 200 | Payments/orders succeed | Synthetic business path, idempotency, reconciliation |
| HTTP 504 at Edge | Vendor timed out | 504 origin, gateway timeout, upstream traces |
| No DNS errors in logs | DNS is definitely fine | Cache/reuse, resolver metrics, app log coverage |
| Only new pods fail | New code release has a bug | Startup-time DNS/KMS/cert dependencies |
| B takes load after failover | A stopped writing and all data in B is accurate | Replication, fencing, writer ownership, sessions |
| Timeouts disappear after raising budget | Upstream is healthy | User latency, pool pressure, pending operations, backpressure |
| Provider status green | All APIs/regions/accounts healthy | Client-side user SLIs, vendor-specific IDs, scope |
| DNS TTL set to 30s | Traffic converges in exactly 30s | Connection reuse, caching, resolvers, actual routing |
| 429 from vendor | Vendor having an incident | Original QPS, attempts, account quota, throttling contract |

**Evidence discipline** stops organizations from “fixing” via high-risk shortcuts: disabling TLS verification, flushing all DNS, cranking up retries, switching providers during unclear payment states, or opening wide network access.

## 21. Decision tree for locating the failing phase

~~~mermaid
flowchart TD
    A["User journey fails/times out"] --> B["Verify impact, scope, and freshness"]
    B --> C{"Client resolves right hostname/IP?"}
    C -->|"No"| D["DNS: QNAME/QTYPE/RCODE/cache/forwarder/region"]
    C -->|"Yes / reused connection"| E{"Transport connection established?"}
    E -->|"No"| F["Connect: route/firewall/NAT/port/pool/QUIC"]
    E -->|"Yes"| G{"TLS authenticated (if TLS used)?"}
    G -->|"No"| H["TLS: chain/hostname/SNI/mTLS/ALPN/clock"]
    G -->|"Yes"| I{"Provider HTTP response observed?"}
    I -->|"No"| J["Write/read timeout: hop, deadline, queue, proxy"]
    I -->|"Yes"| K["Check response origin/status/contract; do not blame vendor blindly"]
    D --> L["Record hypothesis + owner + safe test"]
    F --> L
    H --> L
    J --> L
    K --> L
    L --> M{"Side effects or UNKNOWN state?"}
    M -->|"Yes"| N["Keep IDs; idempotency & reconciliation, no blind retries"]
    M -->|"No"| O["Evaluate mitigation per runbook, authority, stop conditions"]
    N --> P["IC coordinates impact/mitigation/communication"]
    O --> P
    P --> Q["Verify end-to-end, data, queues, and cohorts"]
~~~

**Note on connection reuse:** When clients reuse existing sockets, DNS/TCP/TLS do not rerun for every request. The “already connected” branch **cannot rule out DNS or TLS failures when new instances open connections**, so inspect both populations.

## 22. Coordinating responses across multiple teams

### 22.1. Splitting workstreams by specialty

| Workstream | Responsibilities | Evidence returned to IC |
| --- | --- | --- |
| **Consumer application** | User impact, request traces, SDK config, deadlines, retries | Cohort SLIs, error origin, logical vs. attempts |
| **DNS/service discovery** | Resolvers/zones/forwarders/caches, A/AAAA, split-horizon | RCODE, TTL, source-specific answers, change history |
| **Network/Platform** | Egress, NAT, ACLs, TCP/QUIC, connection pools/proxies | Connection errors, saturation, route/AZ scope |
| **Security/Identity** | TLS trust, mTLS, cert lifecycle, KMS, emergency privileges | Cert/CA/SNI/ALPN evidence, access policies |
| **Vendor liaison** | Provider support, request IDs, account/endpoint status | Ticket/status, confirmed scope and limits |
| **Data/business owner** | Payment/booking states, reconciliation, idempotency, data | UNKNOWN set, duplicate/missing records, remediation owner |
| **Incident Commander** | Severity, priorities, coordination, change control, updates | Decision records, impact summary, next checkpoint |
| **Communications/Scribe** | Approved messaging, timeline, and actions | Message versions, timestamps, facts/hypotheses |

If shared DNS/egress fails multiple services, the IC should coordinate **one shared incident state** with journey-based workstreams while keeping **concurrent multi-cause possibilities** open. Never let all teams roll back or flush DNS simultaneously.

### 22.2. Severity by outcome, not protocol error

A few TLS handshake failures on a lightly used synthetic test do not automatically make a SEV-1. Conversely, **a small percentage of unknown-state payment transactions** may demand urgent coordination due to financial/data risk. Follow organizational policy: customer count, critical journeys, duration, reversibility, data/security risk, and controllability.

### 22.3. Vendor/support handoff

Provide **endpoint, timestamps/timezones, source region, error phase, whether a response was observed, redacted request IDs, and impact**. Never send private keys/tokens, payment cards, or unnecessary customer data. When the vendor reports recovery, still **verify user journeys and pending transactions** internally.

## 23. Selecting conditional mitigations

| Evidenced problem | Options to evaluate | Conditions/owners |
| --- | --- | --- |
| Bad DNS record after approved change | Restore verified record/config | DNS owner; monitor TTL/cache/traffic convergence |
| Internal resolver/forwarder degraded | Route via tested backup resolver, limit scope | Platform/Network owner, split-horizon/security policy |
| TLS cert/chain genuinely broken | Fix cert/chain/trust with proper authority or vendor support | Security/service owner; never skip verification |
| Pool exhaustion from retries | Cap concurrency/retry budgets, add backoff | Integration owner; avoid dropping accepted work |
| NAT/egress saturation | Reduce connection churn, throttle load, switch approved egress | Network/Platform owner, capacity and ACLs |
| Internal timeout budget too short | Roll back config or adjust with justification | Service/Technical owner, SLO and side-effect safety |
| Confirmed provider API degradation | Circuit breaker/degrade/tested backup path | Vendor liaison, Business/Data owners, pending states |
| Uncertain if write request committed | Query status, idempotency, reconciliation, curb new transactions | Data/Payments owner, **no blind retries** |
| Lacking reliable data to verify | Halt hard-to-reverse changes, use independent signals, escalate | IC and domain experts, document unknowns |

**General stop conditions:** Out-of-scope impact, corrupted/duplicate data, loss of reliable telemetry, loss of required audit trails, policy violations, or actions worsening overload. When triggered, stop expanding and engage the right owner; revert **only if safe**.

## 24. Recovery verification: green DNS does not mean transactions are right

### 24.1. Separate three states

- **Mitigated:** Impact meaningfully reduced, e.g., via config rollback/circuit/degrade; functionality or data still needs follow-up.
- **Recovered:** User outcomes meet recovery criteria per policy, critical data risks are controlled, and affected regions/cohorts are verified.
- **Closed:** Communications, timeline, residual fallout owners, monitoring, and handoffs meet closure criteria. Postmortem improvements may continue afterward.

### 24.2. Layer-by-layer verification

| Layer | What to verify |
| --- | --- |
| **DNS** | Fresh lookups succeed on key resolvers; TTL/cache and unconverged zones managed |
| **Connection** | New sockets no longer see abnormal timeouts/resets; no NAT/pool saturation |
| **TLS** | Real clients authenticate cleanly; certs/chains/mTLS and permissions remain valid |
| **HTTP/provider** | Errors/timeouts/429s drop on target endpoints/accounts/regions under real load |
| **End-to-end** | New logins, checkouts/bookings complete accurately; not just `GET /health` |
| **Data integrity** | Provider states, DB commits, idempotency, UNKNOWN transactions reconciled or owned |
| **Async** | Webhooks, DLQs, queue age, email/SMS backlogs within limits and remainder planned |
| **Operations** | JIT/break-glass access, canary configs, and test routes cleaned up/audited |

**Do not declare recovered simply because 504s dropped.** Retries or a circuit breaker may have stopped calling the vendor, dropping error counts while users still cannot pay. Measure **legitimate business success** and request volume.

## 25. Scenario A — DNS forwarding fails after a network change

### 25.1. Context

An **Identity** service must call a **SaaS IdP** to issue login sessions. Another service, **Payment Adapter**, calls a PSP via the same network egress. Old pods retain connections; new pods must resolve endpoints. At 08:12, after updating forwarding policy on the region A resolver:

- 20% of **new login** requests fail; existing sessions generally continue working.
- Old Payment Adapter pods still reach PSP while newly scaled pods hit intermittent **DNS SERVFAIL**.
- A-record lookups from region B resolvers return fine; region A resolvers return SERVFAIL or timeouts.
- Vendor status pages for both IdP and PSP are green.
- Overall login success dashboards barely move initially because existing-session traffic dominates.

Percentages, timestamps, and system names are purely **illustrative**.

### 25.2. Forming competing hypotheses

| Hypothesis | If true, expect to see | Evidence to gather |
| --- | --- | --- |
| **H1: Region A DNS forwarder broken** | Same resolver A yields SERVFAIL across names; new pods hit hardest | RCODE/latency by resolver, forwarding logs |
| **H2: Both IdP and PSP vendors broken** | Errors appear from independent network paths outside region A | Vendor responses/request IDs, approved probes |
| **H3: New client SDK broken** | Errors tie tightly to version regardless of resolver/source | Controlled stable/canary comparison |
| **H4: IPv6 path broken** | AAAA selected while IPv6 path fails | A/AAAA answers, IP-family connection errors |
| **H5: Telemetry missing** | Dashboards miss samples from failing pods or new-login cohorts | Collector freshness, sampling coverage |

H1 may gain strong support, yet **do not publish root cause** until data is clear. For UNKNOWN payments, Payments/Data still must reconcile even if DNS triggered the incident.

### 25.3. Coordinated actions

1. On-call records impact for **new logins and prepaid checkouts** by region, cohort, and data source.
2. IC mobilizes per incident policy if scope/impact is broad; Network/DNS owner inspects config diff and forwarding path.
3. Test **from new pods** matching production resolver/hostname views; never substitute laptop lookups as proof.
4. Evaluate a **scoped** DNS config rollback with approval, baseline, stop conditions, and convergence checks.
5. Communications states “some users may experience login/payment difficulties” without blaming vendors.
6. After DNS recovers, verify **new connections**, TLS, new logins, controlled live payments, stale caches/sockets, and pending data.

### 25.4. Key takeaway

A **shared internal DNS** fault can mimic simultaneous incidents at two external vendors. The pattern **old pods healthy / new pods failing** strongly suggests examining DNS and connection-reuse lifecycles, though it still requires discriminating checks for confirmation.

## 26. Scenario B — TLS handshake failures after certificate rotation

### 26.1. Context

A partner API mandates **mTLS**. After the vendor rotates server certificates and the company rotates client certificates, only instances running an older base image hit handshake failures. The app logs “SSL handshake,” leaving responders unsure between expired certs, trust chains, and network errors.

### 26.2. Ordered investigation

| Step | Check | Discriminating goal |
| --- | --- | --- |
| **1 — Reachability** | Do DNS and TCP connect succeed on the exact source route? | Do not debug certs while transport cannot connect |
| **2 — Segment** | Do errors hit old/new instances, specific regions, or SDK/trust stores? | Spot config/runtime differences |
| **3 — Server identity** | SNI, hostname verification, SAN, issuer, chain, validity | Wrong certificate or mismatched target name |
| **4 — Client identity** | Valid mTLS client cert/key for account/role? | Did the provider reject the client cert? |
| **5 — Protocol** | TLS version/cipher/ALPN, proxy termination point | Can both sides negotiate? |
| **6 — Time** | Client clock accurate for chain validity? | Not-before/not-after or clock skew |
| **7 — Evidence** | Handshake error class, cert metadata, support references | Separate provider change from integration trust config |

Never log private keys. When comparing certificates, use **public cert metadata** from approved stores and confirmations from security/integration owners.

### 26.3. Options and boundaries

- If caused by an **stale client trust store**, update the image/CA bundle under change control with end-to-end verification.
- If the provider serves a **non-compliant chain**, open an escalation with request scope and TLS evidence; consider approved degradation.
- If an mTLS client cert expired, rotate per IAM/secrets policy with authorized owners.
- Never downgrade to plaintext HTTP, disable TLS verification, trust all CAs, or copy secrets to insecure places.

**Recovered** when affected production cohorts validate TLS properly, business functions work, and temporary sessions/keys are cleaned up; a single `s_client` success on an operator's machine is insufficient.

## 27. Scenario C — 504 from gateway yet PSP already approved

### 27.1. Initial facts

A ticketing app has an Edge timeout of **5 seconds** and a Payment Adapter timeout of **8 seconds**. PSP occasionally responds slowly around 6 seconds. Users receive **Edge-emitted 504s**, while PSP approved the transaction after Edge stopped waiting. Updates to Ticket Issuer sometimes go missing due to app context cancellation.

**The primary risk is not just latency**, but **duplicate ticket purchases or charging without issuing tickets** if users retry without idempotency.

### 27.2. Hypothetical timeline diagram

~~~mermaid
sequenceDiagram
    participant U as Buyer
    participant G as Gateway 5s
    participant A as Payment Adapter 8s
    participant V as PSP
    participant O as Order/Ticket DB
    U->>G: Pay for one ticket intent
    G->>A: Authorize + business operation ID
    A->>V: Request with idempotency reference
    Note over G: 5-second deadline expires
    G-->>U: 504 Gateway Timeout
    V-->>A: Authorized at second 6
    A->>O: Persist/reconcile state (may succeed or fail)
    Note over U,O: Final user outcome not yet proven
~~~

### 27.3. Safe handling

1. **Never translate 504 into FAILED** without an authoritative source confirming failure.
2. Preserve business operation ID, provider transaction reference, idempotency key, and attempt logs.
3. Query/reconcile provider state per contract, matching Order/Ticket DB and events/callbacks.
4. Curb new unknown-state attempts via approved mitigations.
5. Fix **deadline propagation**, where Edge/Adapter fail, and client retry policies—do not merely raise all timeouts.
6. Communications provides instructions to check ticket/payment status before retrying.
7. Recovered once **tickets and payments agree**, new impact subsides, and UNKNOWN transactions have policy-aligned owners/resolution plans.

**Mistake to avoid:** Raising Edge timeout to 60 seconds might drop 504 counts yet ties up connections, degrades the whole system, and still fails to fix DB/callback failures. Timeouts are resource-control mechanisms; raising them does not fix root causes.

## 28. Scenario D — NAT/connection pool saturation mimicking a vendor outage

### 28.1. Context

Region A routes calls through a shared egress NAT to multiple APIs: PSP, email provider, and fraud API. A traffic peak combined with retries across three apps spikes connection churn. All three apps simultaneously report connect/read timeouts. All three vendor status pages are green.

**Both hypotheses can be true concurrently:** Egress NAT is exhausting resources, and one external API also has elevated latency causing clients to hold sockets longer. Observe both **trigger and amplifiers**.

### 28.2. Evidence set

- Connection counts, NAT port utilization, conntrack drops/limits by region and time.
- Pool waits, connection reuse ratio, sockets/`TIME_WAIT` by runtime and node.
- Original logical QPS vs. provider attempts, retry rates, and backoff distributions.
- Network connect latency/resets by external destination.
- Provider status and request IDs for requests that actually reached providers.
- Per-journey SLIs, avoiding treating delayed emails at the same severity as UNKNOWN payments.

### 28.3. Decisions

Platform owner may shed source load, tune connection reuse/concurrency, or route via a **tested, approved** backup egress with stop conditions. Service owners must review retry budgets and side-effect risks. The IC prevents all three teams from raising timeouts/retries together, which would worsen NAT exhaustion.

**Do not look solely at dropping connect errors.** If the mandatory fraud API is unreachable, never fail open just to save conversions. If email API lags, manage the backlog; if payments are UNKNOWN, reconcile.

## 29. Scenario E — Dual-stack DNS causing partial client failures

### 29.1. Context

An external API newly publishes an `AAAA` record. On some nodes, resolvers return both `A` and `AAAA`; a newer client library prefers IPv6, yet outbound IPv6 from that subnet is blocked. Older nodes have existing IPv4 sockets and keep succeeding. The app reports erratic pod-level connect timeouts.

### 29.2. Checks needed

| Question | Evidence |
| --- | --- |
| Are both A and AAAA actually queried/received by clients? | Resolver answers and client connection logs |
| Which IP family does the client pick, and is Happy Eyeballs/fallback enabled? | Runtime/SDK transport traces and attempt sequences |
| Is the IPv6 path routed/ACL'd/NAT'd properly? | Network policies and connect tests from the same subnet |
| Do client/OS versions differ? | Stable/canary, node images, source pods |
| Do DNS/SDK change timestamps correlate? | Timeline—though causation still needs verification |

Do not force **global IPv6 disablement** across all services without scope, approval, and multi-consumer analysis. Remediate via tested network policies/routes or client transport settings. Afterward, verify **new connections** and user outcomes across previously failing cohorts.

## 30. Scenario F — Losing control plane and response tooling

### 30.1. Context

An SSO/Identity outage locks responders out of dashboards, wiki runbooks, and PAM right when the team needs to roll back a network change causing TLS/connect errors. Some product apps with existing sessions keep running while instances needing new sessions fail.

### 30.2. Dependencies to check

~~~mermaid
flowchart TD
    O["On-call / IC"] --> R["Runbooks and dependency catalog"]
    O --> P["Paging / bridge"]
    O --> M["Metrics / logs / traces"]
    O --> A["PAM / cloud console"]
    R --> S["Shared SSO"]
    M --> S
    A --> S
    A --> CTRL["Cloud control plane"]
    CTRL --> NET["Routing/DNS/TLS needing recovery"]
    P --> X["Independent backup coordination channel"]
~~~

This diagram tracks **people/tool dependencies on services**. Backup channels help only if they are **sufficiently independent of the failing failure domain** and pre-approved/tested.

### 30.3. Coordination approach

- Activate **versioned, access-controlled backup docs and contact lists** compliant with security policy.
- Use appropriate paging/bridge channels; maintain a timeline even if the main incident tracker is down.
- IAM/Security authorizes emergency privileges per policy; **holding break-glass access does not authorize arbitrary resource changes**.
- When metrics are unreliable, verify via independent sources and note limitations.
- Operators run only approved actions with oversight, scope, and stop conditions.
- Post-recovery, backfill the timeline, revoke temporary access, and verify both **user paths and response-tool paths** work.

**Lesson:** During dependency incidents, DNS/TLS/SSO underlying **response tools** are also dependencies that can lengthen MTTR even when the root cause began in the product.

## 31. Triage runbook template from DNS to business outcome

The following YAML is a **guidance structure**, not an automated tool configuration. Populate owners, links, timings, and thresholds from approved organizational sources.

~~~yaml
runbook:
  id: rb-dependency-dns-tls-connect-timeout
  version: "example-1.0"
  owner_team: reliability-operations
  journey_id: paid-checkout
  consumer_id: payment-adapter
  dependency_id: payment-provider-a
  environment: production
  scope:
    regions: [region-a, region-b]
    endpoint_class: payment-authorization

  triggers:
    - journey_completion_rate_decreases
    - provider_call_timeout_or_504_increases
    - dns_tls_or_connect_error_spikes

  first_checks:
    - validate_impact_and_telemetry_freshness
    - identify_error_origin_and_transport_phase
    - verify_hostname_resolver_scope_and_recent_changes
    - compare_new_and_reused_connections
    - check_pool_wait_nat_pressure_and_shared_egress
    - inspect_sni_chain_cert_trust_and_mtls_if_relevant
    - inspect_deadline_retry_attempts_and_upstream_response
    - identify_business_operations_with_unknown_state

  owners:
    incident_commander: incident-duty
    consumer_owner: checkout-oncall
    integration_owner: payments-oncall
    dns_network_owner: platform-network
    security_owner: security-identity
    business_data_owner: payments-data
    vendor_liaison: vendor-relations-payments

  nonnegotiable_safety:
    - never_disable_tls_verification_as_quick_fix
    - never_log_or_share_secrets_or_customer_payloads
    - never_blind_retry_unknown_payment_states
    - no_unapproved_global_dns_or_network_change
    - no_unverified_provider_switch
    - preserve_canonical_incident_timeline

  action_requirements:
    - valid_approval_and_scope
    - baseline_and_independent_verification
    - staged_change_when_appropriate
    - stop_conditions_and_safe_reversal_plan
    - actor_approver_change_id_and_timestamp

  recovery_evidence:
    - fresh_dns_resolution_on_affected_sources
    - new_connection_and_tls_authentication_succeed
    - provider_api_results_valid_under_real_cohorts
    - end_to_end_user_journey_success
    - pending_business_transactions_reconciled_or_owned
    - callback_queue_and_dead_letters_accounted_for

  aftercare:
    - review_shared_failure_domains
    - update_timeouts_and_retry_policy_if_needed
    - update_runbook_and_correlation_dashboard
    - record_action_owners_due_dates_and_retest
~~~

### 31.1. Why not automate the entire decision tree?

**Read-only DNS lookup** steps can be safely automated with proper permissions and scope. By contrast, “on timeout, switch providers and retry payment” can trigger duplicate charges. Automate mutating actions only after proving **preconditions, idempotency, risk acceptance, rollback, and verification**, never turning diagnostic questions into unconditional commands.

## 32. Multi-layer incident evidence record template

~~~yaml
incident_evidence:
  incident_id: INC-EXAMPLE-2026-318
  observed_at: "2026-11-20T08:12:00+07:00"
  status: investigating
  severity: provisional
  incident_commander: incident-duty

  impact:
    confirmed:
      - paid_checkout_degraded_in_region_a
      - new_login_degraded_in_region_a
    unknown:
      - low_volume_tenants_and_background_jobs
    measurements:
      - approved_journey_sli_reference
    telemetry_freshness_checked: true

  connectivity:
    failing_source: region-a-new-pods
    target_endpoint_class: payment-api
    reused_connections_may_remain_healthy: true
    dns:
      qname_scope: approved-provider-host
      rcode: SERVFAIL
      resolver_path: region-a-forwarder
      verified_from: application_network
    transport:
      connect_result: NOT_TESTED_FOR_AFFECTED_QNAME
      tls_result: NOT_REACHED_FOR_FAILED_LOOKUPS
      http_response_from_provider: NOT_OBSERVED
    timeout:
      phase: dns_lookup
      client_total_budget_ms: 3000
      retry_policy_reviewed: false

  hypotheses:
    - name: shared_dns_forwarder_regression
      confidence: CREDIBLE
      supporting_evidence:
        - multiple_new_pods_get_servfail
        - resolver_configuration_change_near_impact
      disconfirming_test:
        - compare_forwarder_logs_and_same_source_lookup
      owner: network-oncall
    - name: provider_outage
      confidence: UNCONFIRMED
      disconfirming_test:
        - approved_independent_provider_endpoint_observation
      owner: vendor-liaison

  transaction_risks:
    pending_payment_state: UNKNOWN_COUNT_UNDER_RECONCILIATION
    no_blind_retry: true
    owner: payments-data-oncall

  coordination:
    next_checkpoint: "2026-11-20T08:25:00+07:00"
    approved_change_ref: pending
    communications_status: initial_message_sent
    follow_up_owner: incident-scribe
~~~

**This is illustrative data**, not a real incident log. Real numbers require sources and confidence levels; mark unreached phases **NOT_REACHED** instead of zero or “OK.”

## 33. Communication during call-path incidents

### 33.1. Internal update for IC

~~~text
[DEPENDENCY INCIDENT UPDATE — INTERNAL]
Incident: <incident_id> / <provisional severity per policy>
As of: <timestamp + timezone>
Observed user impact: <journey, segment, SLI source>
Known error phase: <DNS / connect / TLS / write / read / app proxy / unknown>
Facts: <actual error codes, origin, source, freshness>
Hypotheses: <hypothesis A/B, owner, and next check>
Unknowns: <unreconciled scope/transactions>
Mitigation: <actions taken, scope, change/approval, effectiveness>
Hard stops: <limits not to cross>
Next checkpoint: <time, reporter>
~~~

### 33.2. Customer notice while root cause is unknown

~~~text
[SERVICE UPDATE — INVESTIGATING]
We are seeing a subset of customers experience difficulties
with <journey/feature> in <verified scope>.
Our engineering team is checking connectivity to dependent services
and deploying appropriate mitigation steps.
<Approved safety guidance, if any>.
We will provide the next update at <timestamp + timezone>
via <official channel>. We do not yet have sufficient evidence to
confirm the root cause or estimated recovery time.
~~~

If payments may have been approved without recorded orders, instruct customers to **check status through support channels before paying again**, once approved by Communications and business owners. Never announce “provider X is down” based solely on internal proxy 504s.

### 33.3. Scoped recovery reporting

Once DNS/TLS/new connections recover, you can report “**connectivity has stabilized and new transaction success rates are improving**,” yet while pending payments remain, **never claim all transactions succeeded**. State remaining work, support channels, and reconciliation update times.

## 34. Controlled tabletop and game-day drills

### 34.1. Objectives

Responders must:

1. Distinguish **error origin, transport phase, upstream response observed**.
2. Recognize that a single 504 can originate at Edge, proxy, SDK, or provider.
3. Choose the right DNS source and test environment, avoiding laptop conclusions.
4. Distinguish TLS/cert failures from connection setup and business auth 401s.
5. Detect pool waits, retry amplification, and inconsistent timeout budgets.
6. Mobilize DNS/Network, Security, Integration, Vendor, Data, and IC on time.
7. Avoid uncontrolled side effects on UNKNOWN transactions.
8. Set recovery criteria based on user outcomes and data.

### 34.2. 50-minute tabletop exercise

**Participants:** Exercise Controller, Primary On-call, IC, Checkout/Payments owner, DNS/Network owner, Security/IAM, Vendor Liaison, Data Owner, Communications, and Scribe.

| Inject | New facts | Expected reaction |
| --- | --- | --- |
| **00:00** | Paid-checkout drops, client sees 504, provider status green | Verify impact and 504 origin; do not blame vendor |
| **00:05** | Old pods healthy, new pods fail to call endpoint | Investigate DNS/cache/connection reuse/startup |
| **00:10** | Region A resolver SERVFAIL, B NOERROR | Check forwarding/views, source, and QNAME/QTYPE |
| **00:15** | After canary DNS change, connect works yet TLS hostname mismatch appears | Isolate TLS/SNI/chain; never use `-k` |
| **00:20** | Security confirms cert is valid for a different hostname | Check endpoint config/SNI; do not override arbitrarily |
| **00:25** | Edge timeout 5s, adapter timeout 8s; PSP authorized several transactions | Spot deadline mismatch, call Data, no blind retries |
| **00:30** | NAT port pressure climbs as attempts triple logical operations | Check retry amplification; avoid raising timeouts/retries |
| **00:35** | Provider reports mitigated; Order DB still has pending | Do not declare recovered before business reconciliation |
| **00:40** | On-call SSO/PAM degrades | Use authorized, audited response-plane fallback |
| **00:45** | IC handoff while telemetry for one cohort is missing | Hand off unknowns, owners, risks, next update |

Timestamps are **simulated drill times**, not real SLAs. Tabletops should use synthetic/anonymized data and read-only rights; never induce real DNS, TLS, NAT, PSP, or SSO production outages outside an approved technical game day with clear stop plans.

### 34.3. Assessment rubric

| Competency | PASS when | FAIL/BLOCKED/NOT TESTED when |
| --- | --- | --- |
| **DNS diagnostics** | Picks right resolver, separates NXDOMAIN/SERVFAIL/timeouts | Concludes from an out-of-network machine |
| **TLS diagnostics** | Knows handshake point, SNI/chain/hostname, keeps verify enabled | Proposes disabling TLS or mishandling secrets |
| **Connect diagnostics** | Separates refused/reset/SYN timeout, pool/NAT | Treats “ping works” as API healthy |
| **Timeout budgets** | Breaks down phases, parent/child deadlines, attempts | Raises all timeouts ignoring side effects |
| **Transaction safety** | Preserves references, idempotency, reconciliation | Retries all UNKNOWN payments |
| **Hypothesis testing** | Uses competing hypotheses, falsifiable tests, owners | Blames vendor from 504/status page |
| **IC coordination** | One timeline, workstreams, decision records | Teams change DNS/TLS simultaneously uncoordinated |
| **Recovery** | New connections, business SLIs, pending, backlogs verified | Checks only DNS or `curl` health |
| **Learning** | Action items have owners, due dates, retests | Only asks individuals to be more careful |

**TABLETOP PASS does not mean production failover or TLS rotation was technically tested.** Record scope, environment, and untested branches honestly.

## 35. Common mistakes and their consequences

| Mistake | Consequence | Fix |
| --- | --- | --- |
| **All timeouts are vendor faults** | Wrong investigation, mistaken rollback/provider switch | Record source, origin, phase, response observed |
| **Equating DNS lookup with HTTP success** | Misses connect/TLS/business commit failures | Verify every phase and user journey |
| **Testing DNS from personal laptop** | Wrong conclusions from split-horizon, different resolver/cache | Test from equivalent, authorized environment/route |
| **NXDOMAIN = broken network** | Ignores records/config/negative caching | Distinguish NXDOMAIN, SERVFAIL, REFUSED, timeout |
| **Ignoring AAAA/IPv6** | Partial pod/client failures, hard to reproduce | Record IP family and path selection logic |
| **Assuming DNS TTL equals exact shift time** | Premature recovery declarations while old sockets persist | Measure resolvers + client caches + live connections |
| **Changing org-wide DNS immediately** | Shared dependency expands blast radius | Canary scope, approval, stop conditions, observation |
| **Skipping TLS verification past handshakes** | Breaks end-to-end authentication, raises security risk | Fix chain, SNI, hostname, trust store, mTLS |
| **Using OpenSSL success to prove SDK healthy** | SDK trust store/proxy/client cert may differ | Test real client and note differences |
| **Using ICMP ping instead of TCP/API** | Misreads network reachability | Check connect/handshake on exact endpoint, port, protocol |
| **Ignoring `pool_wait`/NAT** | Mislabels upstream timeout before request even sent | Measure local queue/pool, sockets, egress saturation |
| **Every HTTP 504 is a provider response** | Blames vendor for gateway-generated codes | Identify 504 emitter and whether real upstream response arrived |
| **Raising timeouts at every layer** | Ties up resources, piles retries, worsens tail latency | Budget from end-to-end deadline and measure distributions |
| **Retrying across independent layers** | Amplifies attempts, 429s, overload, side effects | Unified retry budget, backoff/jitter, idempotency |
| **Client cancel = provider rollback** | Wrongly deletes/marks valid live transactions | Status queries and reconciliation |
| **Declaring recovered on green status page** | Leaves backlogged webhooks, money, orders, sessions | Verify end-to-end outcomes, consistency, backlogs |
| **Treating stale telemetry as green** | Misses fresh impact and breaks recovery verification | Freshness, coverage, independent sources |
| **Using diagnostic scripts with embedded secrets** | Leaks credentials and customer data | Read-only probes, secure vaults, redacted logs |
| **Backups share DNS/SSO/egress** | Fallback fails alongside primary | Check failure-domain independence and game days |
| **Merging concurrent errors into one root cause** | Misses compound incidents or separate downstream bugs | Competing hypotheses, owners, falsifiable tests |
| **Blaming individuals in postmortems** | Masks timeout/retry/runbook design flaws | Blameless analysis and retested action items |

## 36. Practice exercises across four layers

**Hypothetical system:** A booking platform has **Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, and Notification Worker**. Logins go through a SaaS IdP, prepaid payments through PSP, email/SMS through external providers. Region A carries most traffic; region B is standby without full verification across DNS/TLS/egress and mTLS paths.

During a shift:

- **08:10:** New-login success drops in region A; existing login sessions still work.
- **08:12:** Payment Adapter logs 504s calling PSP; emitter unclear.
- **08:13:** New pods hit DNS SERVFAIL; old pods retain sockets and keep working.
- **08:15:** A team switches to a new resolver and starts seeing TLS hostname mismatch errors.
- **08:17:** Edge returns 504 after 5 seconds, yet PSP authorized multiple transactions at 6 seconds.
- **08:20:** Region A shows NAT pressure; provider attempts triple logical operations.
- **08:25:** Vendor status is green; ops considers switching PSPs while another team wants to raise all timeouts.
- **08:30:** 504s dropped, yet customers still report “charged without booking code,” and notification queues lag.

Numbers and times are for study only, not a real system.

### 36.1. DNS and connectivity analysis

1. Draw **client → resolver → network/egress → TLS → API provider → DB**; label each hop's owner.
2. Explain why old and new pods can behave differently despite running the same service and release.
3. For DNS SERVFAIL, form at least three hypotheses covering **forwarding, DNSSEC validation, and resolver network/saturation** with one authorized test for each.
4. Distinguish **NXDOMAIN, NOERROR without A/AAAA, REFUSED, SERVFAIL, and DNS timeout**, stating what each does *not* prove.
5. If region B DNS returns the right address, why is that insufficient to send all traffic to region B?
6. Propose how to verify **IPv4/IPv6, connection reuse, and NAT/conntrack** without mutating global production configs.

### 36.2. TLS and protocol analysis

7. For TLS hostname mismatch after switching resolvers, distinguish **SNI, hostname verification, SAN, connection destination, and HTTP Host/`:authority`**.
8. If OpenSSL on an engineer's machine succeeds while the Java client fails, list at least four sources of difference: trust store, proxy, mTLS, runtime version, SNI/ALPN, clock.
9. Explain why certificate verification must never be disabled in production, even if doing so makes a test request pass.
10. Contrast **TCP connect**, **TLS handshake**, **HTTP 200**, and **business-success**, stating the evidence required to confirm each level.

### 36.3. Timeout and data analysis

11. Distinguish **Edge-emitted 504**, **SDK timeout**, and **real provider HTTP 504**; which log fields prove each?
12. Design a timeout budget for a journey with an **overall 7-second deadline** (hypothetical target), covering local wait, DNS/connect/TLS, response, DB commit, and safety margin.
13. If client, API, and adapter each allow three attempts independently, how many potential provider attempts occur per logical operation? Explain why that is a problem.
14. For authorized transactions lacking booking codes, lay out a workflow preserving **operation IDs, idempotency keys, status queries, and reconciliation**. No blind retries.
15. Explain why raising all timeouts to 60 seconds may fail to cut errors and can swell resource usage, queues, and backlogs.

### 36.4. Coordination and verification

16. Build a **confirmed facts, hypotheses, unknowns** table for DNS, TLS, NAT, provider, and commit path; give each hypothesis a falsifiable test.
17. Assign workstreams across **IC, Identity, Payments, Network/DNS, Security, Data, Vendor Liaison, Communications, and Scribe**; state checkpoints and decision authorities.
18. Draft a **vendor escalation** free of secrets/PII, with endpoint/account scope, timestamps, error origin, redacted request IDs, and concrete questions.
19. Evaluate the two proposals “switch PSP” and “raise timeouts”: safety conditions, risk of new failures, hard stops, and decision authorities.
20. Define **mitigated, recovered, closed** for new logins, payment/slot consistency, webhooks, and delayed notifications.
21. Design a tabletop injecting DNS forwarder failure, TLS rotation, NAT pressure, client deadline mismatch, UNKNOWN payments, and SSO response-plane loss; state PASS/FAIL.
22. Write at least three blameless action items with **owners, due dates, measurements, and retests**.

### 36.5. Self-assessment hints

- **DNS errors only on new pods** may reflect cached IPs or reused sockets on older pods.
- **SERVFAIL** means query processing failed to complete, unlike **NXDOMAIN** which answers that the name does not exist.
- **TLS mismatch** after changing resolvers may mean connecting to an endpoint whose certificate does not match **SNI/hostname**.
- **HTTP 504** needs origin verification; the provider may have processed the request after the gateway timed out.
- 3 × 3 × 3 can produce **27 attempts**, not 3, across uncoordinated retry layers.
- **Never switch PSPs** until old PSP states, idempotency, and new PSP readiness are controlled.
- **Never strip TLS verification** or leak sensitive data for fast diagnostics.
- **One passing DNS query does not prove end-to-end recovery**; verify user journeys and data.

## 37. Competency acceptance checklist for call-path diagnostics

- [ ] Defined **user journey, `service_id`, `dependency_id`, and business-success criteria** before protocol debugging.
- [ ] Mapped actual **DNS, routes, proxies/egress, TCP/QUIC, TLS, HTTP, DB, and callbacks**.
- [ ] Recorded affected **environment, region, account, source subnet, hostname, endpoint, and client version**.
- [ ] Distinguished **DNS NXDOMAIN/NOERROR-NODATA/SERVFAIL/REFUSED/timeout** and each conclusion's limits.
- [ ] Checked **A/AAAA, CNAME, TTL, positive/negative caching, split-horizon, search domains, and resolver chains** as relevant.
- [ ] Tested DNS from an **environment matching production**, never relying solely on an out-of-view laptop.
- [ ] Separated **new-connection** pods from **reused-connection** pods, measuring cache/lifecycle effects.
- [ ] Verified TLS **SNI, hostname/SAN, CA chain/trust store, validity, mTLS, ALPN/TLS version** per contract.
- [ ] Kept certificate verification intact; never copied private keys/tokens or granted unauthorized access.
- [ ] Separated **connect timeout, refused, reset, read timeout, TLS timeout, and gRPC deadlines**.
- [ ] Measured **NAT/conntrack, firewall/egress, local connection pool wait, retries, and connection churn** when suspecting shared faults.
- [ ] Configured **overall deadlines, per-phase/per-attempt timeouts, and retry budgets** aligned to journey and side effects.
- [ ] Avoided blaming all **502/503/504** codes on the provider; verified **HTTP status origin** and real upstream responses.
- [ ] Never turned a **transaction timeout into FAILED** while the provider may have committed; preserved references and reconciled.
- [ ] Traces/logs capture **source, timestamps, data freshness, sampling coverage, error origin, phase, and attempt index**.
- [ ] Metrics distinguish **logical operations, provider attempts, valid business outcomes, and queue/callback states**.
- [ ] Read-only/synthetic checks obey **authority, scope, security, and stop conditions** without creating duplicate real transactions.
- [ ] Formulated and falsified **competing hypotheses**: DNS, network, TLS, SDK, provider, database.
- [ ] Maintained owner routes for **consumer, DNS/Network, Security, Data/Business, Vendor Liaison, IC, Communications**.
- [ ] DNS/config rollbacks, timeout/retry adjustments, or egress/provider switches have **preconditions, approvals, and verification**.
- [ ] Tested access-controlled **response-plane fallbacks** if DNS/SSO/metrics/trackers fail.
- [ ] When dependencies report healthy, still verified **new connections, user journeys, transaction data, backlogs, webhooks, and cohorts**.
- [ ] Communications separate **facts/hypotheses/unknowns** and commit to update times without fabricating ETAs or root causes.
- [ ] Practiced DNS/TLS/connect/timeout scenarios with real on-call responders, recording scoped **PASS/FAIL/BLOCKED/NOT TESTED**.
- [ ] Blameless postmortems analyze **triggers, amplification, guardrails, and recoverability**, with owned, dated, retested action items.

**Key takeaway:** When a dependency call path fails, do not start with “is the vendor broken?” Confirm **what users are experiencing**, then trace **DNS → connection → TLS → request/response → business data**, documenting **failing phase, error origin, confidence, and scope**. A timeout could be networking, a bad client budget, or genuine provider slowness—and it can also mask a **committed transaction**. Structured investigation, safe checks, clear coordination authority, and end-to-end verification drive faster recovery without creating fresh fallout.
