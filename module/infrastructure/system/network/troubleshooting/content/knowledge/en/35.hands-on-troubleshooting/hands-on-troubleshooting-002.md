# Isolating DNS Failures Caused by Cache, Search Domains, or Upstream Resolvers

## 1. Hands-On Scenario: One Hostname, Three Contradictory Results

An `order-api` service in Kubernetes reports intermittent failures connecting to `payments.partner.example.test`. From an engineer's laptop, `dig` returns the expected IP address. Inside a Pod, `getent ahosts` returns a different address; sometimes requests pause for several seconds before TCP connect, yet appending a trailing dot makes resolution faster. Some Pods are healthy, while others fail only after a partner DNS change.

~~~text
10:15:00 UTC — application log:
java.net.UnknownHostException: payments.partner.example.test

10:15:04 UTC — diagnostic Pod, DNS query:
$ dig payments.partner.example.test. A +noall +answer
payments.partner.example.test.  180  IN A  203.0.113.40

10:15:08 UTC — failing Pod:
$ getent ahostsv4 payments.partner.example.test
10.42.5.99 STREAM payments.partner.example.test
10.42.5.99 DGRAM
10.42.5.99 RAW

10:15:15 UTC — failing Pod resolver config:
search shop.svc.cluster.local svc.cluster.local cluster.local corp.internal
options ndots:5 timeout:2 attempts:2
nameserver 169.254.20.10
~~~

All data above is a **simulated example**. `203.0.113.40` and `203.0.113.0/24`, `198.51.100.0/24`, `192.0.2.0/24` are documentation ranges; `169.254.20.10` merely illustrates a local DNS cache IP. The scenario intentionally presents observations that are not yet sufficient to conclude.

Three main hypothesis groups:

- **H1 — Cache:** a resolver or runtime layer holds a stale answer, or is negative-caching `NXDOMAIN`/`NODATA`.
- **H2 — Search domain:** the hostname is queried with appended suffixes before trying the absolute name; it can collide with an internal record, add latency, or return a different result.
- **H3 — Upstream:** a stub/cache/forwarder/recursive resolver or authoritative DNS is slow, returns `SERVFAIL`/`REFUSED`/timeout, uses the wrong split-DNS view, or misforwards the zone.

**Observations from one machine must never be used to conclude the state of another machine.** You must pin down the source context, resolver path, absolute name, record type, timestamp, cache state, and actual IP used by the application. The goal is not "flush caches until the error goes away," but to find **the first boundary returning a wrong answer or no reply**.

This lesson belongs to the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module. The consistent methodology moves from symptoms and blast radius to DNS, IP/routing, TCP, TLS, and HTTP; relying on measurement tools, packet analysis, and logs instead of guessing configuration changes. Learners may analyze simulated data when lacking observation rights on a live environment.

### Completion Objectives

After practicing this lesson, learners will be able to:

1. Distinguish **hostnames with and without a trailing dot**, search suffix rules, and `ndots`; explain why `dig`, `getent`, Java/Go, browsers, and Windows can return different answers.
2. Identify every cache layer that may participate: application/JVM, OS stub, `systemd-resolved`, `nscd`/`dnsmasq`, NodeLocal DNSCache, CoreDNS, corporate recursive resolvers, and browsers/proxies.
3. Read full DNS `RCODE`, `ANSWER/AUTHORITY`, `AA/RA/RD/AD/TC`, TTL, CNAME, A/AAAA, `NXDOMAIN`, `NODATA`, `SERVFAIL`, `REFUSED`, and timeouts.
4. Inspect the resolver path with read-only commands on Linux, Windows, and Kubernetes, controlling across short names, FQDNs, trailing-dot FQDNs, and upstream resolvers.
5. Capture DNS queries/responses at two vantage points with synchronized timestamps, and avoid assuming "no UDP/53" means no DNS occurred (due to caching, DoH/DoT, or alternate resolvers).
6. Prove whether the fault lies in **cache**, **search domain**, or **upstream** using prior predictions and falsifying measurements.
7. Separate completed DNS resolution from downstream failures: routing, TCP connection, TLS/SNI, and HTTP.
8. Write an incident report specifying owner, evidence, confidence level, safe remediation, canary/rollback, and post-change verification.

> **Safety:** Only query authorized endpoints, namespaces, and resolvers, bounding query count, packet count, and PCAP retention. Flushing caches, restarting resolvers/CoreDNS, modifying `/etc/resolv.conf`/Windows DNS settings, or editing policy routing mutate state and **do not belong in read-only observation steps**. Do not run `dig +trace` or bulk queries against external resolvers if corporate policy forbids it. Never send internal hostnames or tokens to public DNS carelessly.

## 2. Mapping the DNS Resolution Path from Application to Authoritative Server

### 2.1. Layers That Must Not Be Lumped Into "DNS Server"

~~~mermaid
flowchart LR
    APP["Application<br/>JVM/Go/browser cache"] --> NSS["OS name service<br/>hosts/NSS/stub"]
    NSS --> LC["Local cache<br/>resolved/dnsmasq/NodeLocal"]
    LC --> REC["Recursive/forwarder<br/>CoreDNS/corporate/cloud"]
    REC --> UP["Upstream recursive<br/>or conditional forwarder"]
    UP --> AUTH["Authoritative DNS<br/>queried zone"]
    AUTH -. "reply / referral" .-> UP
    UP -. "cached answer / RCODE" .-> REC
    REC -. "response" .-> LC
    LC -. "result" .-> NSS
    NSS -. "address" .-> APP
~~~

This is a conceptual diagram. Real environments may omit layers, use DNS-over-HTTPS/DNS-over-TLS, Kubernetes stub domains, or custom DNS SDKs; recursive resolvers typically perform iterative queries to authoritative servers rather than forwarding through another recursive resolver. What matters is mapping **the actual path** from the failing workload.

### 2.2. Boundaries to Check

| Boundary | Question | Measurement source |
| --- | --- | --- |
| Application → name API | What hostname and type did the app actually query, and is a proxy or cached connection involved? | Application logs, DNS events, client runtime |
| Application/runtime cache | Is a stale IP or negative answer cached? | JVM/SDK diagnostics, TTL settings, restart history |
| OS name service | Do `hosts`/NSS/NRPT/search suffixes rewrite the name or return an IP? | `getent`, `nsswitch.conf`, Windows DNS Client |
| Stub/local cache | What entries sit in local cache, and which upstream is chosen? | `resolvectl`, `nscd`/`dnsmasq`/NodeLocal metrics |
| Recursive/forwarder | Are there responses, RCODEs, RTTs, cache hits/misses, or timeout/forward loops? | `dig @resolver`, CoreDNS metrics, resolver logs |
| Upstream/authoritative | Are zone records, DNSSEC, delegation, and split views/policies accurate? | Approved resolver/authoritative query, operator logs |
| IP/route after DNS | Is the resolved IP reachable on the target TCP/UDP port? | `ip route get`, `ss`, packet capture |
| TLS/HTTP after connect | Do SNI/certificate/Host and response match expectations? | TLS/client/proxy logs, verified `curl` |

**Do not jump from "`UnknownHostException`" to editing firewall rules** before checking negative cache, NSS, or upstream. Conversely, if the resolver returns the right A/AAAA and the app completes TCP connect to that IP, an HTTP 503 must not be blamed on DNS simply because a service name appears in the stack trace.

### 2.3. Two Concepts Often Conflated

- **Resolver/stub:** client-side component that dispatches queries or exposes a resolution API, often without performing recursion itself.
- **Recursive resolver/cache:** locates and caches answers, enforcing forwarding, policy, and DNSSEC according to configuration.
- **Authoritative DNS:** authoritative source of truth for a zone; querying it directly can differ from recursive view/cache/forwarder paths.

**A successful `dig @authoritative` does not prove the application's recursive path is healthy**; it only shows the authoritative server answered that specific query from the test source.

## 3. DNS Transactions: Read the Full Response Before Concluding

### 3.1. DNS States That Are Not Interchangeable

| Result | Approximate meaning | Hypotheses to investigate |
| --- | --- | --- |
| `NOERROR` + A/AAAA | Matching answer for QNAME/QTYPE | Is IP right for this view/time? CNAME chain? |
| `NOERROR` without A for QTYPE | Likely **NODATA** | Record type absent, though name may exist |
| `NXDOMAIN` | Queried name does not exist per responder | Wrong search suffix, negative cache, zone/delegation |
| `SERVFAIL` | Responder failed to complete processing | Upstream timeout, DNSSEC validation, forward failure |
| `REFUSED` | Responder refused to execute query | ACL, recursion policy, DNS view, rate/policy |
| UDP timeout / no response | Client saw no response in time | Route/ACL/loss/resolver overload, wrong server, capture |
| `TC=1` | DNS message truncated | Does client retry over TCP/53 or fall back? |
| `FORMERR` | Server could not parse query format | EDNS/version/middlebox compatibility, query format |
| `NOTIMP` | Server does not support requested operation | Operation/query type vs. responder behavior |

**NODATA** is not a separate RCODE: it usually appears as `NOERROR` with no RRset for the QTYPE and an appropriate negative response section. `NOERROR` with an empty ANSWER can also be a referral or other response depending on `AA`/authority and query; inspect all sections rather than a single line. `SERVFAIL` does not mean the name "does not exist," and a timeout does not equal `NXDOMAIN`.

### 3.2. Reading a Full `dig` Response

~~~bash
# Use authorized hostname and resolver; illustrative documentation name
dig payments.partner.example.test. A +time=2 +tries=1

# Check AAAA separately; another QTYPE can behave differently
dig payments.partner.example.test. AAAA +time=2 +tries=1
~~~

~~~text
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 3210
;; flags: qr rd ra; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 1
;; QUESTION SECTION:
;payments.partner.example.test. IN A

;; ANSWER SECTION:
payments.partner.example.test. 180 IN A 203.0.113.40

;; Query time: 8 msec
;; SERVER: 10.96.0.10#53(10.96.0.10)
;; WHEN: (UTC instant recorded by operator)
~~~

Interpretation:

- `status: NOERROR`: resolver returned success for this transaction; **does not prove the IP is reachable**.
- `rd`: recursion desired in query; `ra`: responder advertises recursion available, **does not prove it is authoritative**.
- `aa` if present indicates authoritative answer per response semantics; recursive caches normally lack it.
- `ad` relates to DNSSEC-validated data at a validating resolver under its trust model; does not guarantee application TLS identity.
- `ANSWER: 1` and the A record match the queried QTYPE in this response.
- `180` is the current response TTL, **not necessarily the original authoritative TTL**.
- `SERVER` shows which responder `dig` talked to, not necessarily the whole upstream chain.
- `Query time` is the tool-level transaction time in that scope, **not equivalent to full application latency**.

### 3.3. Do Not Rely Only on `+short`

~~~bash
dig payments.partner.example.test. A +short
~~~

`+short` is convenient for grabbing a value, but hides `RCODE`, flags, TTL, negative answers, resolver address, and latency. If `+short` prints nothing, it could be `NXDOMAIN`, `NODATA`, `SERVFAIL`, timeout, or other records; **never conclude immediately that the hostname does not exist**.

### 3.4. A and AAAA Queries Are Not Interchangeable

If the application tries IPv6 first, `dig A` succeeding does not explain `AAAA` failures or broken IPv6 routing. Conversely, if `AAAA` returns NODATA and the app falls back cleanly to IPv4, that may not be a fault at all. Record **QNAME/QTYPE/class, resolver, source IP/netns, timestamp, and the actual destination of the connection**.

## 4. Forming Hypotheses: How Cache, Search Domain, and Upstream Differ

### 4.1. Predictions Before Testing

| Group | Expected if true | Test to falsify |
| --- | --- | --- |
| Stale app cache | App uses old IP / negative result; direct resolver already returns new answer | App performs a fresh lookup and receives the same answer |
| OS / local stub cache | `getent` / system resolver differs from `dig @upstream`; local cache metrics/TTL match | Both local and upstream return the error and egress packets occur |
| Search suffix / `ndots` | Suffix-expanded query precedes/differs from FQDN; trailing-dot FQDN changes outcome | App already queries absolute name without emitting suffix queries |
| Wrong upstream / view | Same absolute QNAME/QTYPE yields different RCODE/RRsets across resolvers | Both resolvers serve the same view with identical answer and timing |
| Recursive upstream timeout | Stub sends query; recursive gets no upstream reply or cache miss, `SERVFAIL`/timeout | Recursive immediately returns a cached answer for the failed QNAME |
| Authoritative / delegation fault | Multiple recursive resolvers after cache miss hit the same zone error | Authoritative is healthy; only one source forwarder fails |
| Not DNS at all | Valid DNS answer precedes failure; TCP/TLS/HTTP connection already progressed | Client has no usable DNS result or hits negative cache |

**Conclusions must state the exact boundary**: "cached negative answer in JVM" differs from "CoreDNS returned `NXDOMAIN`" and from "authoritative zone lacks the record." When evidence is incomplete, mark `LIKELY/UNKNOWN`.

### 4.2. Overall Investigation Flowchart

~~~mermaid
flowchart TD
    A["Application reports name resolution or request error"] --> B["Identify source, exact name, QTYPE, timestamp"]
    B --> C{"Usable IP obtained before failure?"}
    C -->|Yes| D["Check route, TCP/UDP, TLS/SNI, HTTP; do not blame DNS prematurely"]
    C -->|No or unsure| E["Compare OS/name API against absolute dig query"]
    E --> F{"Does search name/ndots alter QNAME?"}
    F -->|Yes| G["Check suffix order, query logs, collision, negative responses"]
    F -->|No| H{"Local/app cache differs from direct upstream?"}
    H -->|Yes| I["Isolate cache layer, TTL/negative TTL, stale connections"]
    H -->|No or upstream also fails| J["Compare approved resolvers, UDP/TCP, forwarding/authority"]
    G --> K["Form H1/H2 and collect falsifying evidence"]
    I --> K
    J --> K
    D --> K
    K --> L["Narrowly scoped remediation, canary, and retest"]
~~~

## 5. Separating "Domain Name" from Post-DNS Connectivity

### 5.1. DNS Success Does Not Mean API Success

~~~text
DNS: A=203.0.113.40, NOERROR, 5ms
TCP: SYN retries for 3s, no SYN-ACK
TLS: not started
HTTP: no request reached application
~~~

This is a **post-DNS TCP/path failure**, not "DNS lookup took 3 seconds" when app instrumentation measured DNS at 5 ms. Check source/return routes, ACLs, NAT, listener state, and SYN captures.

### 5.2. DNS Can Be Right Yet Unusable in That Network Context

A corporate DNS server returning `10.20.0.15` (a private VPN IP) to a Pod outside the VPN with no route to it is answering accurately for the corporate view, yet the answer is **unusable from that network source**. Cross-check **resolver view + source subnet/namespace + routing** before declaring "DNS is wrong." If a public CDN returns multiple A/AAAA records, one IP may be unhealthy without the DNS name being wrong.

### 5.3. TLS and HTTP Still Depend on the Hostname Even After IP Resolution

Do not substitute `curl https://203.0.113.40` directly, because SNI, `Host`/`:authority`, certificate validation, and proxy routing behave differently. To test a specific IP against an authorized endpoint:

~~~bash
# Keep exact hostname in URL to preserve Host/SNI; IP is illustrative
curl --noproxy '*' --resolve payments.partner.example.test:443:203.0.113.40 \
  --connect-timeout 3 --max-time 8 -v \
  https://payments.partner.example.test/health
~~~

`--resolve` pins the IP without testing the normal DNS path; `--noproxy '*'` bypasses HTTP proxies and **must only be used when explicit policy permits direct path testing**. If the production app uses a proxy, test the proxy path separately; do not treat a direct pass as proof the app is healthy. Never use `-k` to bypass TLS verification.


## 6. Search Domains and `ndots`: One Input Name Can Generate Multiple QNAMEs

### 6.1. Short Names, Multi-Label Names, and Absolute Names

In DNS, an absolute name is written with a **trailing dot**: `payments.partner.example.test.`. Without a trailing dot, `payments` or `payments.partner.example.test` may have search suffixes appended by the resolver depending on configuration, API, and OS.

~~~text
Input: payments.partner.example.test
search shop.svc.cluster.local svc.cluster.local cluster.local corp.internal
options ndots:5

Possible QNAMEs:
payments.partner.example.test.shop.svc.cluster.local.
payments.partner.example.test.svc.cluster.local.
payments.partner.example.test.cluster.local.
payments.partner.example.test.corp.internal.
payments.partner.example.test.
~~~

These are **candidate QNAMEs that may be tried**, not a guarantee that every runtime emits all of them: a resolver may stop early on receiving A/AAAA, consult cache, issue A/AAAA in parallel, or alter order upon `NXDOMAIN`/`SERVFAIL`. A trailing dot normally forces absolute resolution and bypasses search suffixes if the API implements standard semantics.

### 6.2. Meaning of `ndots:5`

Under common Linux/`glibc` resolver behavior:

- A name with **fewer than `ndots` dots** is normally tried with search suffixes first, falling back to the absolute name if needed.
- A name with **at least `ndots` dots** is normally tried as absolute first, potentially trying search suffixes afterward on failure depending on policy.
- A trailing dot explicitly marks an absolute name, preventing expansion.

`api.example.com` has two dots, so under `ndots:5` it may query `api.example.com.shop.svc.cluster.local.` before querying `api.example.com.`. **Never assume Java, Go, `c-ares`, browsers, or every `libc` version follow the exact same sequence**; obtain packet/log evidence from the actual runtime.

### 6.3. Search Suffix Collisions Returning the Wrong Address

~~~text
Desired external name: api.partner.example.test.

Query first:
  api.partner.example.test.shop.svc.cluster.local. A
Response:
  NOERROR, A=10.42.5.99 (an internal name happens to exist)

Application connects:
  10.42.5.99:443 -> TLS certificate mismatch / wrong upstream

Absolute query:
  api.partner.example.test. A
Response:
  NOERROR, A=203.0.113.40
  (may never be attempted if first result accepted)
~~~

This is a **search-rule QNAME rewrite**, not a broken external authoritative DNS. If suffix queries return `NXDOMAIN` or time out in sequence, the app can still receive the right `A` record eventually, just slowly. Inspect the actual QNAME in DNS packets or resolver query logs, not only the hostname logged by the application.

### 6.4. Practicing a Three-Way Check from the Same Source

~~~bash
# Inside the exact failing Pod/host, read-only
cat /etc/resolv.conf
getent ahostsv4 api.partner.example.test
dig api.partner.example.test. A +time=2 +tries=1
dig +search api.partner.example.test A +time=2 +tries=1
~~~

Record RCODE, QUESTION section, answers, TTL, and SERVER for each test. `dig +search` **does not necessarily mimic** `getaddrinfo`/NSS/JVM identically. Some `dig` builds do not display the full search sequence by default; inspect DNS packet captures or query logs to confirm order. Do not edit `/etc/resolv.conf` on a production Pod simply because an absolute lookup is faster.

### 6.5. Long Search Lists and Timeouts

Four suffixes paired with A/AAAA lookups can multiply query counts. If one zone such as `corp.internal` forwards to a timing-out server, external lookups can stall even when the final absolute lookup would respond fast. However, total latency depends on cache hits, retries, nameserver count, parallelism, `timeout`, and `attempts`; **do not mechanically multiply "5 queries × 2 seconds"** without measuring.

### 6.6. Hostname Leakage via Misconfigured Forwarding

Search suffixes and misconfigured conditional forwarding can leak internal QNAMEs to unauthorized resolvers. Never send private hostnames to public DNS just "for comparison": use approved resolvers and handle responses/metadata according to security policy.

## 7. Kubernetes: Service FQDNs, `dnsPolicy`, and NodeLocal DNSCache

### 7.1. Service Names and Namespaces

Assume cluster domain `cluster.local`, namespace `shop`, and Service `payments`:

~~~text
payments
payments.shop
payments.shop.svc
payments.shop.svc.cluster.local.
~~~

In a Pod with `dnsPolicy: ClusterFirst` in namespace `shop` and matching search suffixes, `payments` resolves to that Service. In another namespace, `payments` may resolve to a different Service of the same name or return `NXDOMAIN`. Use `payments.shop.svc.cluster.local.` when unambiguous identification is needed, remembering that **the cluster domain is not always `cluster.local`**.

### 7.2. Per-Pod DNS Policy

Pods using `dnsPolicy: Default`, `None`, `ClusterFirstWithHostNet`, or `hostNetwork` receive different resolver configurations than standard `ClusterFirst` Pods. Always inspect the Pod spec and effective runtime file rather than inferring from namespace alone.

~~~bash
# Read-only; substitute real Pod/namespace under valid RBAC
kubectl config current-context
kubectl get pod -n shop order-api-7d9f -o wide
kubectl get pod -n shop order-api-7d9f \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.dnsPolicy}{"\n"}{.spec.dnsConfig}{"\n"}'
kubectl get svc -n shop payments -o wide
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payments -o wide
kubectl exec -n shop order-api-7d9f -- cat /etc/resolv.conf
~~~

Not every container image includes `cat`, and `kubectl exec` requires permission; if unavailable, retrieve effective DNS config via deployment manifests or observability tooling. Current EndpointSlices may also differ from endpoints **at incident time** due to Pod rollouts and IP reuse.

### 7.3. Headless Services vs. ClusterIP

A regular Service resolves to a `ClusterIP`; a headless Service can return individual endpoint addresses directly based on configuration and readiness. Thus "`dig` returned multiple A records" is not inherently a DNS failure. Check `Service.spec.clusterIP`, EndpointSlices/ready conditions, and the actual connection target. Resolving the right Pod IP still does not prove the endpoint accepts TCP or TLS.

### 7.4. NodeLocal DNSCache Can Cause Single-Node Failures

Some clusters deploy node-local DNS caching where Pods query a local/link-local IP such as `169.254.20.10`, which then forwards to CoreDNS or upstream. This IP is illustrative; do not assume every cluster uses it.

~~~mermaid
flowchart LR
  P["Pod resolver"] --> N["NodeLocal DNSCache"]
  N --> C["CoreDNS / cluster DNS"]
  C --> F["Conditional forwarder / recursive"]
  F --> A["Authoritative DNS"]
~~~

Test across cohorts:
- Failing Pod and healthy Pod on **the same node**, same QNAME/QTYPE/search context;
- Pod in the same namespace on a **different node**;
- If authorized and allowed by policy, query CoreDNS directly using an absolute QNAME;
- Compare NodeLocal/cache metrics and forwarder errors on that node and timestamp.

If only Node B fails, suspect NodeLocal on B, CNI/routing/node DNS, or source-specific policy; **do not automatically blame cache**. If compared Pods differ in client caches, proxies, or search suffixes, the control sample is not fully equivalent.

### 7.5. CoreDNS and Search Domains Are Often Confused

CoreDNS may be faithfully answering the exact QNAMEs sent by the client. If the client sends `api.partner.example.test.shop.svc.cluster.local.`, receives `NXDOMAIN`, and wastes time before trying the absolute name, the fault **starts at client search expansion**, not necessarily a broken CoreDNS. Inspect query logs, RCODEs, and latency per QNAME along with the Pod's `/etc/resolv.conf` before restarting CoreDNS.

### 7.6. Checks Before Modifying CoreDNS

Collect status/health/readiness, request/response metrics, cache hit/miss/evictions, forward timeouts/`SERVFAIL`, query rate, replica CPU/memory/restarts, and actual forward zones. CoreDNS/NodeLocal metric names vary by plugin and version; never invent a metric name assuming it exists. Restarting CoreDNS wipes caches and can trigger query storms; do so only under approved change management.


## 8. Positive Caching: TTL, Cache Layers, and Connection Reuse

### 8.1. DNS TTL Is Not the Application's Only Clock

~~~text
t=00s   Authoritative A old=203.0.113.10, TTL=300
t=10s   Recursive resolver caches old answer
t=40s   Authoritative changes to new=203.0.113.40
t=50s   Recursive can still serve old until its TTL expires
t=80s   JVM may still hold old answer in an application cache
t=100s  Existing HTTP/2 TCP connection may still target old IP
~~~

Timestamps above are illustrative. Resolver caches can enforce min/max TTLs, serve stale records per policy, or pick different upstreams. Connection pool reuse **is not a DNS cache**, yet keeps the application sending requests to the old IP even after fresh DNS lookups return the new one.

### 8.2. Where Can Caching Live?

| Layer | What is held | Safe observation |
| --- | --- | --- |
| Browser | DNS cache, DoH state, preconnect, socket reuse | Browser network events, actual peer |
| JVM | `InetAddress` positive/negative cache, HTTP/JDBC pools | JVM/client instrumentation, selected IP |
| OS libc/NSS | Hosts file / name service, optional daemon cache | `getent`, `/etc/hosts`, `nsswitch.conf` |
| `systemd-resolved` | Local stub/positive-negative cache, split-DNS routing | `resolvectl status/query/statistics` |
| `dnsmasq`/`nscd` | Local caching / hosts database | Service status/logs per authorization |
| NodeLocal DNSCache | Per-node cache, upstream forwarding | NodeLocal metrics and packet path |
| CoreDNS | `cache` plugin, Kubernetes records, forwarding | DNS responses, metrics, zone configs |
| Corporate/cloud recursive | Per-resolver/view cache, DNSSEC, forwarding | Direct queries to approved resolvers |
| Authoritative | Zone RRsets, TTL/NS/SOA | Operator audit records, authoritative answers |

Any given environment may omit several of these layers; never assume `nscd` or `systemd-resolved` is running without checking.

### 8.3. Observing TTL Against the Same Resolver and Source

~~~bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
dig @10.96.0.10 payments.partner.example.test. A +time=2 +tries=1
dig @10.96.0.10 payments.partner.example.test. A +time=2 +tries=1

# CNAME and AAAA are distinct RRsets
dig @10.96.0.10 payments.partner.example.test. CNAME +time=2 +tries=1
dig @10.96.0.10 payments.partner.example.test. AAAA +time=2 +tries=1
~~~

`10.96.0.10` is illustrative; do not query arbitrary resolvers without authorization. A decreasing TTL typically **aligns with a cached answer**, though resolver sharding/load balancing, forwarding, and TTL rewriting demand caution. A static TTL does not automatically prove every query hits the authoritative server.

### 8.4. CNAME Chains Have Independent TTLs

~~~text
payments.partner.example.test. CNAME svc-v2.vendor.example.test.
svc-v2.vendor.example.test.  A     203.0.113.40
~~~

The CNAME RRset and terminal A/AAAA RRsets maintain separate TTLs. A stale cache might hold the old CNAME target after the new A updated, or hold the old A behind the new CNAME target. Check the entire chain and **the IP the app socket actually opens**, not just a single displayed value.

### 8.5. Lowering TTL at Cutover Time Does Not Clear Existing Caches

If a recursive resolver already cached a record with TTL 3600s before the operator lowered the authoritative TTL, it can continue serving the old entry until expiration per its policy. IP migration plans should lower TTLs **well ahead of cutover** while accounting for JVM/proxy/browser caching and connection reuse; this is an approved planned change, not an ad-hoc production diagnostic step.

## 9. Negative Caching: `NXDOMAIN`, `NODATA`, and Cached "Absent" Answers

### 9.1. Distinguishing `NXDOMAIN` from `NODATA`

~~~text
Query: new-api.shop.svc.cluster.local. A
Response: NXDOMAIN
Interpretation: resolver says the queried name does not exist.

Query: existing-api.shop.svc.cluster.local. AAAA
Response: NOERROR, but no AAAA RRset
Interpretation: name may exist, AAAA data absent (NODATA).
~~~

`NODATA` is not a distinct RCODE: it typically presents as `NOERROR` with no RRset for the requested QTYPE. `NOERROR` + empty ANSWER can also represent a referral or other response depending on authority; read all sections. `SERVFAIL` differs from a negative answer—it signals a resolution, validation, or policy error, not proof that the hostname does not exist.

### 9.2. Negative Caching Causing Failures After a New Record Exists

~~~text
10:00:00 resolver queries new-api, receives NXDOMAIN
10:00:05 operator creates correct A record
10:00:08 authority answers NOERROR + A
10:00:10 original recursive cache still returns NXDOMAIN
10:00:20 JVM may still return an independently cached resolution error
~~~

Per RFC 2308, negative caching TTL normally derives from the `SOA` in `AUTHORITY`, bounded by **SOA RR TTL and SOA.MINIMUM** in the authoritative response; some caches/forwarders further cap or transform it. Never assume every `NXDOMAIN` lives for exactly 30 or 60 seconds. Check negative TTL and cache policy at each layer.

### 9.3. Inspecting Negative Responses and SOA

~~~bash
# Read-only against an approved resolver
dig @10.96.0.10 new-api.shop.svc.cluster.local. A +time=2 +tries=1

# Do not add +short: we need RCODE, AUTHORITY/SOA/TTL, server, query time
~~~

If the authoritative server returns the new A record while recursive/local resolvers return `NXDOMAIN`, suspect stale negative caching at that specific layer. If the authoritative server itself returns `NXDOMAIN` because the record was never created in the right zone, do not blame local cache. If `A` queries return `NOERROR/NODATA` while `AAAA` returns `NOERROR` with records, an IPv4-only app can fail even though the name exists.

### 9.4. Failure Caching Is Not Negative Caching

Some resolvers temporarily cache `SERVFAIL`/failure states to shield upstream servers or dampen retry storms. Semantics and TTLs differ from `NXDOMAIN`/`NODATA`. Never raise `attempts` indefinitely or flood random hostnames while upstream is overloaded; it pollutes telemetry and worsens the outage.

## 10. Application Caches: Why `dig` Works While Java/HTTP Clients Use an Old IP

### 10.1. Java `InetAddress` and Security Properties

Java maintains positive and negative name resolution caches. Many JDKs use security properties `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl`, though **defaults and how they are set/read** depend on the JDK, security policy, and client library. Never assume passing `-Dnetworkaddress.cache.ttl=0` as a JVM flag alters all caches, because security properties are not always identical to Java system properties.

Beyond name caching, HTTP/2/gRPC channels and JDBC/HTTP pools keep reusable TCP/TLS sockets open to previously resolved IPs. A new request can **skip DNS lookup altogether** when reusing a socket.

### 10.2. Separating App Cache from Pool Reuse via Events

~~~text
Failed application request:
  Requested FQDN = payments.partner.example.test
  Selected address (at last connection creation) = 203.0.113.10
  Connection reused = yes
  Socket peer = 203.0.113.10:443, TLS session old

Same-source fresh resolver query:
  payments.partner.example.test. A -> 203.0.113.40

New controlled connection:
  Resolved to 203.0.113.40, TCP/TLS/HTTP succeeds
~~~

This matches **stale connection reuse**, and does not prove a stale application DNS cache if the failing request never performed a lookup. To prove app DNS caching, observe a **fresh lookup inside the runtime** and its selected IP; comparing `dig` against an old socket is insufficient.

### 10.3. Browsers, Go, Node, Mobile SDKs, and Proxies Use Different Resolvers

Browsers may use DoH or separate OS resolvers, mobile devices keep per-network DNS state, Java/Go may embed custom resolvers, and an HTTP `CONNECT` proxy resolves origin hostnames **on the proxy host** rather than the client. Hence `nslookup` from a laptop is not evidence of Pod/proxy DNS behavior. Record runtime, resolver implementation, proxy config, source IP/namespace, and actual remote address.

### 10.4. Controlled Fresh vs. Reused Comparison

When reproducing in an approved lab or canary, test the same hostname/target across:

1. Request over an existing pooled connection;
2. Request over a new connection from **the same client/runtime**, if the API supports controlled creation;
3. Explicit name lookup inside the application runtime;
4. Direct query to the local/recursive resolver from the same `netns`;
5. App logs recording selected A/AAAA, actual socket peer, and timings.

If a fresh test passes, **do not jump to blaming cache**: the fresh test may simultaneously change the ephemeral source port, DNS cache, proxy path, retry route, TLS resumption, and server load. Keep variables controlled.

### 10.5. Do Not Flush Every Cache Just to "See If the Error Clears"

Flushing OS caches does not necessarily clear JVM, DoH, or client caches; restarting a JVM resets sockets, pools, and process/network state. The safe approach is to **capture current cache metrics/answers, identify TTLs and owners**, and run a narrow canary if truly needed. Recovery after a restart does not prove cache was the root cause when other variables changed too.


## 11. Linux Lab: Separating NSS/`hosts`, Stub, Cache, and Upstream with Read-Only Commands

### 11.1. Gathering Context Before Measuring

~~~bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
hostname
ip -br address
ip route
cat /etc/resolv.conf
cat /etc/nsswitch.conf
cat /etc/hosts
~~~

Never post raw `/etc/hosts` contents publicly: they can expose internal hostnames and IPs. Inspect `hosts` early because static entries take precedence over DNS in many NSS chains. The `hosts: files ... dns` order in `nsswitch.conf` varies by distro; if `mdns`, `resolve`, `myhostname`, LDAP, or custom NSS modules appear, `getent` is not equivalent to `dig`.

Always record the **network namespace**: the host's `/etc/resolv.conf` may differ from the file bind-mounted inside a container/Pod, and host `ip route` does not reflect Pod CNI or mesh routing. Approved `nsenter`/debug tooling may be used per policy, but never enter the host namespace or launch privileged containers without authorization.

### 11.2. Five-Measurement Discriminating Suite

~~~bash
# 1. OS name service: includes NSS and hosts on many Linux systems
getent ahostsv4 payments.partner.example.test

# 2. Direct DNS to whatever resolver dig uses from this environment
dig payments.partner.example.test. A +time=2 +tries=1

# 3. Search expansion on dig (not guaranteed identical to app API)
dig +search payments.partner.example.test A +time=2 +tries=1

# 4. Direct approved resolver, bypassing local default choice
dig @10.96.0.10 payments.partner.example.test. A +time=2 +tries=1

# 5. Resolver reachability and route, not application success
ip route get 10.96.0.10
~~~

Interpretation:
- **1 differs from 2:** suspect `hosts`/NSS, application search/cache behavior, or a different resolver; do not automatically assume cache.
- **2 differs from 4:** local default resolver or forwarder path differs; inspect `SERVER` and configuration.
- **2 and 4 both fail:** likely shared upstream, wrong QNAME/QTYPE, or zone issue; does not yet prove authoritative failure.
- **1 and 2 match yet the app behaves differently:** suspect app-specific cache, proxy, custom resolver, connection reuse, or timing skew.
- **2 succeeds on laptop but fails in Pod:** different scope; compare Pod/zone/network policies and resolver paths.

Read the full output, not just the trailing IP. These checks cannot reproduce a past event if TTLs, caches, or routes have since changed.

### 11.3. `systemd-resolved`: Per-Link DNS and Split Domains

On Linux systems running `systemd-resolved`, the stub listener typically binds `127.0.0.53` in the **host namespace**; inside a container, `127.0.0.53` refers to the container's loopback and will rarely reach the host daemon. `/etc/resolv.conf` may be a symlink pointing either to the stub file or an upstream list.

~~~bash
# Run only if systemd-resolved/resolvectl is present
resolvectl status
resolvectl statistics
resolvectl query payments.partner.example.test
resolvectl query payments.partner.example.test.
~~~

`resolvectl status` displays per-link DNS servers, search domains, routing-only domains (e.g., `~corp.internal`), default-route preferences, and DNSSEC mode. `resolvectl query` tests through `systemd-resolved`, not custom Java or browser resolvers. If `resolvectl` is not installed, record `NOT_AVAILABLE` and pick another method; **never install or start services** just for a missing diagnostic CLI.

### 11.4. Testing from OS Resolver to Local Stub

If `/etc/resolv.conf` points to the local stub:

~~~bash
# Only in the exact namespace where 127.0.0.53 is the real resolver
dig @127.0.0.53 payments.partner.example.test. A +time=2 +tries=1
~~~

If querying the local stub is slow or returns `SERVFAIL` while the direct approved recursive resolver is fast, hypothesize a local stub, cache, or split-DNS routing fault. If the local stub returns a stale answer while upstream is fresh, check cache TTL; if both stub and upstream are stale, inspect recursive/authoritative. Querying the local stub directly bypasses NSS `hosts` and thus does not replace `getent`.

### 11.5. Distinguishing Packet No-Response from Negative Responses

~~~text
Case 1:
dig -> status: NXDOMAIN, Query time: 4 msec
This is a DNS response, not UDP packet loss.

Case 2:
dig -> status: SERVFAIL, Query time: 250 msec
Resolver returned failure, not "name does not exist".

Case 3:
dig -> connection timed out; no servers could be reached
No successful DNS response to this dig transaction.
Cause could be routing, ACL, resolver outage, dropped packets, or wrong server.
~~~

An application `UnknownHostException` can wrap any of these three under driver/library policies, so collect DNS query evidence and nested causes. If UDP queries time out, test an approved resolver over TCP/53 **deliberately** with packet capture rather than flushing caches.

### 11.6. Recording Results in a Lab Table

| UTC time | Input / QNAME | Source / API | Resolver IP | RCODE | Answers / TTL | Elapsed | Scoped conclusion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10:20:01 | `api.partner.example.test` | `getent` | NSS path | old address | `10.42.5.99` | 3 ms | OS path returns old |
| 10:20:02 | `api.partner.example.test.` | `dig` | local stub | `NOERROR` | `203.0.113.40/120` | 8 ms | Stub absolute fresh |
| 10:20:03 | `api.partner.example.test.` | `dig @recursive` | `10.96.0.10` | `NOERROR` | `203.0.113.40/180` | 12 ms | Recursive absolute fresh |
| 10:20:04 | `api.partner.example.test` | `dig +search` | local stub | `NOERROR` | `10.42.5.99/30` | 6 ms | Search collision plausible |

These values are illustrative, not a live capture; proving a search collision requires verifying **the outbound QNAME** and NSS/app semantics.

## 12. Windows Lab: DNS Client Cache, Suffix Lists, and NRPT

### 12.1. Collecting DNS Server and Suffix Configuration

~~~powershell
# Read-only in PowerShell on the exact machine running the app
Get-Date
Get-DnsClientServerAddress
Get-DnsClientGlobalSetting
Get-DnsClient | Select-Object InterfaceAlias, ConnectionSpecificSuffix
Get-DnsClientNrptPolicy
ipconfig /all
~~~

`Get-DnsClientNrptPolicy` may be absent on some Windows editions or configurations; do not mistake "cmdlet not found" for a DNS outage. `NRPT` (Name Resolution Policy Table) can route private/corporate names to separate resolvers, especially under VPN split DNS. Interface-specific suffixes and suffix search lists affect short names; verify adapter ordering, VPN interfaces, and connection-specific DNS servers.

### 12.2. Inspecting Current Cache Without Flushing

~~~powershell
Get-DnsClientCache
ipconfig /displaydns

# Filter for a failing hostname; formatting varies across cache entries
Get-DnsClientCache | Where-Object { $_.Entry -like "*payments*" }
~~~

The Windows DNS Client cache stores both positive and negative state depending on OS build. `ipconfig /displaydns` displays only the Windows DNS Client cache in that context; browsers using DoH and apps/proxies keep separate caches. **Never run `ipconfig /flushdns` or `Clear-DnsClientCache` during read-only triage**, as it mutates state and destroys evidence.

### 12.3. `Resolve-DnsName` vs. `nslookup`

~~~powershell
Resolve-DnsName -Name "payments.partner.example.test" -Type A
Resolve-DnsName -Name "payments.partner.example.test." -Type A

# Direct query to an APPROVED DNS resolver:
Resolve-DnsName -Name "payments.partner.example.test." -Type A -Server "10.20.0.53"

# Classic DNS diagnostic utility:
nslookup payments.partner.example.test. 10.20.0.53
~~~

`nslookup` normally sends direct DNS queries and **does not mirror the full Windows name-resolution path** including `hosts`, cache, NRPT, mDNS, and LLMNR policies. `Resolve-DnsName` supports flags like `-DnsOnly` and `-NoHostsFile` (on supported versions), which change test scope; always log the exact command used. A VPN-internal hostname resolving via a corporate resolver while returning `NXDOMAIN` on a public resolver may be **working split DNS by design**, not a misconfiguration.

### 12.4. Example of a Suffix Search Collision

~~~text
Short name: files
Windows suffix list:
  branch.corp.internal
  corp.internal

Possible resolution attempts:
  files.branch.corp.internal.
  files.corp.internal.

Expected service:
  files.corp.internal. -> 10.20.0.30
Unexpected existing record:
  files.branch.corp.internal. -> 10.30.2.55
~~~

If the first candidate exists and the application receives `10.30.2.55`, the "wrong IP" stems from **suffix order** relative to expectations rather than a broken recursive server. Verify the actual QNAME via authorized Windows DNS logs/tracing or server query logs; do not rely solely on `ping files`.

### 12.5. Separating Windows DNS from TCP Failures

~~~powershell
Resolve-DnsName -Name "payments.partner.example.test." -Type A
Test-NetConnection "payments.partner.example.test" -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State SynSent
Get-NetTCPConnection -State Established
~~~

`Test-NetConnection` tests TCP connectivity in the Windows host context and performs its own name resolution, which may select a different IP than an earlier command under round-robin or caching. It **does not validate TLS SNI, Host headers, or HTTP endpoints**. If DNS answers are right yet SYN goes unanswered, move to routing/firewall/peer checks; if TLS certificates mismatch, investigate identity, views, and hostnames separately.

## 13. Comparing Resolvers Along the Path: Finding Who Returns the Error First

### 13.1. Draw the Verified Path, Not an Imagined One

~~~mermaid
flowchart LR
    A["Pod/client"] --> L["Local stub / NodeLocal"]
    L --> C["CoreDNS / branch DNS"]
    C --> F["Conditional forwarder"]
    F --> R["Corporate recursive"]
    R --> U["Public/partner authority"]
~~~

Some environments have recursive resolvers query authoritative servers directly; corporate views may forbid clients from querying authoritative servers directly. Before running `dig @resolver`, obtain **an approved resolver IP**, authorization, and zone forwarding knowledge. Never query internal names against public resolvers outside policy.

### 13.2. Practical "Single QNAME/QTYPE" Comparison

~~~bash
# From the same Pod/host using the same absolute QNAME/QTYPE
dig @169.254.20.10 payments.partner.example.test. A +time=2 +tries=1
dig @10.96.0.10    payments.partner.example.test. A +time=2 +tries=1
dig @10.20.0.53    payments.partner.example.test. A +time=2 +tries=1
~~~

These three IPs illustrate local cache, cluster recursive, and corporate recursive resolvers—they are not necessarily reachable or valid in every network. Differences may reflect **cache state, split-view/conditional DNS, policy ACLs, DNSSEC validation, or source subnet**. "Resolver A returns `10.x` while Resolver B returns `203.x`" can be completely intentional when serving **two different views**. Determine which view is designed for that source app and FQDN.

### 13.3. Hop-by-Hop Comparison Matrix

| Local | CoreDNS | Corporate | Initial inference |
| --- | --- | --- | --- |
| Stale A | Fresh A | Fresh A | Local cache / `hosts` / NSS / app path likely |
| `SERVFAIL` | `SERVFAIL` | Fresh A | CoreDNS forwarding/config/path or source-specific policy |
| `NXDOMAIN` | `NXDOMAIN` | `NXDOMAIN` | Shared QNAME/zone/delegation/negative cache; check authority |
| Timeout | Fresh A | Fresh A | Local stub / node route / ACL / cache health |
| Fresh A | Fresh A | `SERVFAIL` | View or cache may mask upstream failure; inspect cache misses |
| Different A | Different A | Different A | Possible split-DNS views or round-robin; verify expected answer |

**This matrix prioritizes hypotheses; it is not an automatic verdict.** A direct query to the corporate resolver may take a different network path than queries forwarded from CoreDNS, and corporate resolvers may vary answers by **source IP**. Record test source IPs and resolver logs.

### 13.4. Upstream Recursive vs. Authoritative

~~~bash
# Only when the authoritative server and query authorization are verified
dig @192.0.2.53 payments.partner.example.test. A +norecurse \
  +time=2 +tries=1
~~~

`+norecurse` merely clears the RD bit; if that IP is not truly authoritative for the zone, it may return `REFUSED`, a referral, or no answer. **Do not blame the authoritative server** based on a non-recursive query sent to a recursive resolver configured to reject non-recursive requests. Verify `NS`/delegation and authority responses in the right view and zone.

### 13.5. Broken Conditional Forwarding Is a Common Upstream Failure

Suppose CoreDNS defines a conditional forward zone for `corp.internal` pointing to a resolver at Site A. The VPN route to Site A goes down, causing `*.corp.internal` queries to time out while public names succeed. If external name `api.partner.example.test` undergoes search expansion to `api.partner.example.test.corp.internal`, the broken forward zone can **delay external lookups**, creating a compound failure. Inspect QNAMEs, forward-hit metrics, VPN routes, and absolute lookups; do not restart all of CoreDNS when only one forwarded zone fails.

### 13.6. Cache Hits Masking Upstream Failures

If a resolver holds a cached hit for a popular hostname, a successful `dig` does not prove the upstream path is healthy. Test a **known pre-existing uncached lab name** prepared by the owner, or inspect cache-miss/forward metrics and logs. Never generate thousands of random hostnames to force cache misses on production authoritative or recursive servers; doing so risks amplification load and data leakage.


## 14. Upstream Timeouts, UDP/TCP 53, and EDNS: Separating DNS Data from Transport

### 14.1. Same QNAME Can Differ Between UDP and TCP

DNS primarily uses UDP/53 for standard queries, yet **TCP/53 is equally essential to DNS**. When a UDP response exceeds the supported size, the responder can set `TC=1` so the client/resolver retries over TCP. DNSSEC, long CNAME chains, and large RRsets increase response size; middleboxes may drop UDP fragments, EDNS packets, or TCP/53.

~~~bash
# Approved resolver only; identical QNAME, QTYPE, and source context
dig @10.20.0.53 payments.partner.example.test. A +time=2 +tries=1
dig @10.20.0.53 payments.partner.example.test. A +tcp +time=2 +tries=1

# Diagnostic only: adjusts EDNS advertised buffer size, not a fix
dig @10.20.0.53 payments.partner.example.test. A \
  +bufsize=1232 +time=2 +tries=1
~~~

**`+tcp` succeeding while UDP fails** points toward UDP/53, path, EDNS, fragmentation, or resolver UDP handling—not automatically a firewall rule. Inspect packet source/destination, UDP responses, `TC` flag, ICMP PTB, retransmissions, and server logs. `+bufsize=1232` tests EDNS buffer advertisement rather than imposing a hard cap on every message; actual behavior depends on server EDNS support and response size.

### 14.2. Discriminating Patterns

| UDP query | TCP query | Conditional interpretation |
| --- | --- | --- |
| Fast `NOERROR` | Fast `NOERROR` | DNS transport looks OK for test; does not clear app cache/search |
| UDP `TC=1` | Full `NOERROR` answer | Normal truncation + TCP fallback if the real client performs it |
| UDP timeout | TCP success | Check UDP path/drops/EDNS/fragmentation or server UDP handling |
| UDP success | TCP timeout/refused | TCP/53 may be blocked, breaking large responses / zone transfers |
| Both `SERVFAIL` | Both `SERVFAIL` | Upstream resolver / DNSSEC / forwarding / policy more likely than transport |
| Both timeout | Both timeout | Resolver route/ACL/service/upstream; obtain capture and query logs |

**Do not force TCP/53 as a default "fix"** when the application uses a different resolver path or security policy. Also never assume every application resolver automatically retries over TCP when `TC=1` is set; verify actual implementation behavior.

### 14.3. Truncation and Fragmentation Are Not the Same

- **`TC=1`:** application-layer DNS message was truncated, signaling the client to retry over another transport such as TCP.
- **IPv4 fragmentation:** IP datagram split into fragments; dropping a single fragment prevents the full DNS UDP response from reaching the app.
- **IPv6 PMTUD:** IPv6 routers do not fragment forwarded packets, emitting ICMPv6 Packet Too Big so the sender adjusts.
- **DNS over TCP:** avoids IP fragmentation of a single large UDP message, but requires TCP/53 handshake and path to succeed.

If a firewall allows UDP/53 yet blocks TCP/53, small answers succeed while DNSSEC or large answers fail intermittently. If a firewall drops ICMP PTB or UDP fragments, failures depend on response size and path rather than cache. Capture at both resolver source and remote endpoints to check `TC`, EDNS size, packet length, IPv4 MF/offset, and ICMP.

### 14.4. DNS over TLS, DNS over HTTPS, and Custom Resolvers

Browsers and agents may use DoT (TCP/853), DoH (HTTPS/TCP 443), or HTTP/3/QUIC (UDP/443). Some SDKs use DNS query proxies or service discovery without touching port 53 on the source host. When `tcpdump 'port 53'` shows nothing:
- A cached answer may have been used;
- The application may have reused an existing TCP connection;
- The resolver may run inside a proxy/sidecar in another network namespace;
- DoH/DoT/custom SDK may use another transport;
- The filter may watch the wrong interface, instance, or time window;
- The query may never have started because the caller blocked earlier in a pool or queue.

Never extract TLS private keys or decrypt DoH traffic just to read QNAMEs without explicit authorization; use browser/app resolver events and proxy logs first.

## 15. DNSSEC, `REFUSED`, and Split-Horizon: Upstream Returning Errors "By Policy"

### 15.1. `SERVFAIL` Can Indicate DNSSEC Validation Failure

A validating recursive resolver returns `SERVFAIL` when a DNSSEC chain or signatures are invalid, expired, or unverifiable. A nonvalidating resolver may still return an answer, though that does not prove the data is authentic. On an authorized test/approved resolver, compare:

~~~bash
# Only when authorized; read all flags and RCODE
dig @10.20.0.53 secure.partner.example.test. A +dnssec \
  +time=2 +tries=1

# CD bit requests Checking Disabled at a validating recursive resolver, if supported
dig @10.20.0.53 secure.partner.example.test. A +cdflag \
  +time=2 +tries=1
~~~

If the `CD` query succeeds while the normal query returns `SERVFAIL`, that is a **strong signal to inspect DNSSEC validation**, though not sole proof: recursive resolvers may ignore the CD bit, maintain distinct caches/bailiwick, or hit different upstreams. Never disable DNSSEC validation as a production fix; coordinate with the DNS owner on zone signing, `DS`/`DNSKEY`/`RRSIG`, clock sync, and resolver validation logs.

### 15.2. `REFUSED` Is Not Packet Loss

`REFUSED` is a response carrying an RCODE, usually caused by recursion ACLs, source subnet restrictions, query policies, or server role. If `dig @corporate` from Pod A returns `REFUSED` while Pod B receives `NOERROR`, compare **source IP/identity, network view, allowed clients, and actual forwarder path**. Do not modify port 53 firewall rules when the resolver clearly received the query and returned a policy refusal; address recursion ACLs and split-DNS policies with the owner.

### 15.3. Conditional Forwarding and Split Views

~~~text
Query: api.corp.internal. A

Corporate resolver via VPN:
  NOERROR, A=10.20.0.15

Public recursive resolver:
  NXDOMAIN or different answer

Cloud VPC resolver for approved app subnet:
  NOERROR, A=10.30.4.20
~~~

Three different answers can all be **correct for their respective network views**. The bug lies in **which resolver/view the source app was routed to**, or whether it has a route to the returned IP. Never "pick a resolver returning a public IP" to work around a private API that requires the VPN path. Inspect NRPT/split DNS, Kubernetes forwarding zones, conditional forwarders, per-interface DNS, and resolver policies.

### 13.4 / 15.4. Forwarder Loops, Dead Upstreams, and `SERVFAIL`

A forwarding chain can loop:

~~~text
NodeLocal -> CoreDNS -> corporate resolver
corporate resolver -> cloud DNS for the same zone
cloud DNS -> corporate resolver again
Result: timeouts/SERVFAIL, high query rate, no authoritative answer
~~~

This is an illustrative failure mode, not an assumption about your topology. If multiple resolvers simultaneously return `SERVFAIL` for **only one private zone** while public names succeed, inspect conditional forwarding, recursion policy, zone delegation, upstream health/RTT, and forwarding loops. Logs reveal upstream timeouts; two-sided query captures confirm whether replies arrive.

### 15.5. Rate Limiting and Retry Storms

Resolvers may rate-limit clients, authoritative servers apply Response Rate Limiting, and upstreams suffer overload. When clients retry numerous expanded names due to `ndots:5`, DNS query rates multiply well above logical app request rates; upstream timeouts and `SERVFAIL` can act as both **cause** and **symptom of load**. Measure queries/s, QTYPEs, RCODEs, search-expanded QNAMEs, cache hit ratio, and real sources rather than blindly increasing retries.

## 16. DNS Packet Capture: Confirming QNAME, RCODE, and Where Replies Drop

### 16.1. Choosing Capture Points by Hypothesis

~~~mermaid
flowchart LR
    A["P1 Application Pod / host"] --> B["P2 NodeLocal / OS stub"]
    B --> C["P3 CoreDNS / forwarder ingress"]
    C --> D["P4 Recursive upstream egress"]
    D --> E["P5 Authority or approved peer"]
~~~

You will not always have permissions at P2–P5; for managed DNS, use authorized resolver logs and flow metrics instead of packet capture. Verify the actual path rather than assuming every query traverses P1→P5 when caches hit. Each point has distinct source/destination IPs and interfaces.

### 16.2. Client-Side BPF Filter

~~~bash
# Right interface/netns, strictly on authorized systems
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 180 \
  '(udp port 53 or tcp port 53)'

# If local resolver IP is known from /etc/resolv.conf and narrower scope is desired
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 120 \
  'host 10.96.0.10 and (udp port 53 or tcp port 53)'
~~~

`-s 256` can truncate large DNS responses, so reading full RRsets/EDNS may require adjusting `snaplen` under approval and privacy review; never enable full-payload capture cluster-wide. `-c` bounds packet count, not wall-clock duration during low traffic; use an approved stop condition or timeout wrapper.

### 16.3. Sample Packet Trace Reading

~~~text
10:20:01.010 client:51234 -> localDNS:53
  DNS id 0x1234, query A api.partner.example.test.shop.svc.cluster.local.

10:20:01.018 localDNS:53 -> client:51234
  DNS id 0x1234, NXDOMAIN

10:20:01.020 client:51235 -> localDNS:53
  DNS id 0x1235, query A api.partner.example.test.svc.cluster.local.

10:20:01.026 localDNS:53 -> client:51235
  DNS id 0x1235, NXDOMAIN

10:20:01.030 client:51236 -> localDNS:53
  DNS id 0x1236, query A api.partner.example.test.
10:20:01.040 localDNS:53 -> client:51236
  DNS id 0x1236, NOERROR, A=203.0.113.40, TTL=180
~~~

This proves **search expansion actually occurred**; however, 30 ms total does not explain a 5-second HTTP timeout if the Java app actually cached a result and reused a connection. Map the request timeline alongside actual hostname and connection events.

### 16.4. Correlating Requests and Responses Beyond Transaction ID

A DNS transaction ID is only 16 bits and gets reused. Match UDP responses by **source/destination IP:port, ID, QNAME, QTYPE, and timestamp**; NAT or proxies can change tuples. A recursive resolver sends upstream queries with new IDs and source ports, so do not match IDs across hops without forwarder logs or flow mappings. TCP DNS supports pipelining/framing of multiple queries per connection depending on implementation; never naively equate one TCP packet with one DNS transaction.

### 16.5. Evidence of Packet Loss Between Two Capture Points

~~~text
P1 client sees QUERY to NodeLocal DNS.
P2 NodeLocal ingress sees matching QUERY.
P2 NodeLocal egress sends upstream QUERY.
P3 CoreDNS ingress does NOT see it with verified capture coverage.

Possible boundary: between P2 egress and P3 ingress.
Next: CNI/NetworkPolicy/route, NAT and capture point validity.
~~~

**Not seeing a packet at P3 does not prove P2→P3 dropped it**, if P3's filter missed a translated tuple, traffic routed to another CoreDNS replica, clocks drifted, the capture dropped packets, or a cache served the query. Verify **P2 egress actually emitted the packet**, **P3 watched the exact instance/path**, and filters/sampling are sufficient before concluding.

### 16.6. Local Cache Hits Emit No Upstream Packets

If P1 emits no query yet the app gets an IP, check app caching; if P1 queries NodeLocal and NodeLocal returns `NOERROR` without forwarding upstream, check NodeLocal cache hits. Absence of upstream packets is **expected on cache hits**, not silent packet drops by the resolver. Cross-check cache metrics and response TTLs.

### 16.7. Do Not Arbitrarily Sum Query Times

`dig Query time=8 msec` measures one tool-level DNS transaction; an application may walk multiple search candidates, A+AAAA, client/JVM caches, proxy resolvers, and retry logic. Total name-resolution latency **is not simply the sum of independent `dig` Query times**. Record stage events or reconstruct the actual DNS packet sequence from the failing process.

### 16.8. Securing DNS Captures

DNS captures can expose internal hostnames, user-specific subdomains, and service discovery metadata. Bound duration, filter by source/port/QNAME where supported, and redact names before sharing. Never capture full production DNS across all tenants or extract DoH keys without authorization. Always log dropped packets and UTC/time-sync quality.

## 17. Correlating Logs, Metrics, and Traces to Avoid False Root Causes

### 17.1. Metrics Show Scale, Traces Show Requests, Packets Confirm the Network

| Signal | Helps answer | Insufficient alone |
| --- | --- | --- |
| App `UnknownHostException`, gRPC status | Which user request and API failed | Which upstream resolver returned `NXDOMAIN` |
| App DNS timing events | Whether runtime looked up and where delay occurred | Which CNI/firewall hop dropped |
| CoreDNS/NodeLocal RCODE and latency | Per-instance query/forward/cache behavior | Which HTTP request failed without request ID mapping |
| Recursive/authority logs | Zone/view, DS/forwarder upstream state | Whether app reused an old pooled socket |
| Flow/CNI logs | `ACCEPT`/`DENY`/source/dest:53 | Whether DNS response payload was right |
| Packet capture | Exact QNAME/QTYPE/RCODE/TC/transport/timing | Whether business request succeeded |
| HTTP/TCP client trace | DNS vs. connect/TLS/HTTP stages | Whether other queries from same source hit cache |
| Backend logs | Request arrived, TLS/HTTP status | Whether a DNS event preceded the request |

### 17.2. Distinguishing Event Time from Collector Ingest Time

A NodeLocal failure at 10:05 might be shipped by an exporter at 10:07 while the app times out at 10:06. Never conclude "NodeLocal logs happened afterward so it wasn't the cause" if the timestamp is **ingest time** rather than **event time**. Record UTC, NTP/clock offset, log timezones, and aggregation windows.

### 17.3. Choosing Equivalent Controls

- Failing Pod vs. healthy Pod in the **same namespace/zone/version** on a different node to test NodeLocal;
- Same Pod comparing absolute QNAME vs. search-expanded input to test suffixes;
- Same Pod comparing local default resolver vs. approved direct recursive to test local cache/forwarder;
- Same QNAME/QTYPE from Pod and corporate host sharing **the same VPN DNS view** to test upstream;
- Fresh vs. reused connection on the same client to test transport reuse;
- A vs. AAAA for the same name when suspecting IPv6-only/path issues.

**A freshly launched debug Pod has a cold cache and potentially different policies/identities**; it is a poor negative control when multiple source variables change simultaneously.

### 17.4. Evaluating Latency and Error Rates with the Right Denominator

If 10 out of 100 application DNS lookups fail, the **runtime DNS lookup failure rate is 10%**; if 10,000 HTTP requests only triggered 100 DNS lookups because of pooling and caching, do not report `10 / 10,000` as the DNS resolver failure rate. Separate:
- Logical app requests;
- Actual name-resolution API calls;
- Outbound DNS queries per QNAME/QTYPE;
- Recursive cache hits/misses;
- Upstream queries;
- New TCP connection attempts;
- HTTP requests over pooled connections.

Search expansion and parallel A+AAAA lookups generate **multiple DNS packets per lookup**, so comparing query rate against request rate requires understanding the expansion factor.

### 17.5. Metric Correlation Is Not Causal Proof

CoreDNS `SERVFAIL` spiking alongside HTTP 504 does not prove DNS caused errors on **HTTP requests already running over reused sockets**. Both may stem from node overload or a backend outage. Join request/connection IDs, DNS answers at that instant, actual socket peer, and first-failure boundaries; formulate at least H1 (DNS) and H2 (TCP/backend) with falsifying tests.


## 18. Hands-On Runbook: Twelve Non-Destructive Localization Steps

~~~mermaid
flowchart TD
    A["1. Lock error, source, time, hostname"] --> B["2. DNS stage or TCP/TLS/HTTP?"]
    B --> C["3. Read resolv.conf / NSS / Windows suffix"]
    C --> D["4. Same-source getent / Resolve-DnsName"]
    D --> E["5. Absolute dig A & AAAA + full RCODE/TTL"]
    E --> F{"Search changes QNAME or answer?"}
    F -->|Yes| G["6. Map ndots/suffix sequence and collision"]
    F -->|No| H{"Local result differs from approved recursive?"}
    H -->|Yes| I["7. Local/OS/JVM cache, hosts, split DNS"]
    H -->|No| J["8. Compare recursive, conditional upstream, authority"]
    G --> K["9. Trace DNS packet/response along actual path"]
    I --> K
    J --> K
    K --> L["10. Prove first failing hop and reject alternatives"]
    L --> M["11. Approved scoped remediation / canary"]
    M --> N["12. Same-context retest and RCA"]
~~~

### Step 1 — Record Verbatim Error and Source Context

Record:
- **Exact string** hostname the app calls, whether it has a trailing dot, and QTYPE if known;
- Process/client version, Pod UID/node/namespace, Windows interface/VPN, IP family;
- Full error: `UnknownHostException`, `NXDOMAIN`, `SERVFAIL`, lookup timeout, TCP connect, TLS alert, or HTTP 502/504;
- UTC event time, requester/request ID/trace ID, resolver name/IP, and actual app-selected IP if available;
- Scope: single Pod, node, zone, VPN clients only, or fleet-wide;
- Denominator: how many DNS lookups or new connects failed, not merely total HTTP errors.

**Stop condition:** if logs show HTTP status 413 with zero DNS errors, pivot to HTTP application policy instead of blaming DNS because a hostname appears in the URL.

### Step 2 — Ask "Was an IP Already Obtained?"

If the app has an `ESTABLISHED` socket to the right IP and the backend received the request, DNS is unlikely to be the immediate cause of that failure. If failure occurs before a usable DNS answer, continue through resolver stages. Note that Java `UnknownHostException` can be wrapped by HTTP client pools; inspect nested causes and event timings.

### Step 3 — Read the Actual Effective Configuration

Linux/Pod: `/etc/resolv.conf`, `nsswitch.conf`, `hosts`, Pod `dnsPolicy`/`dnsConfig`. Windows: DNS servers, suffix lists, interface-specific suffixes/NRPT/cache. Record `ndots`, nameservers, timeouts/attempts—**without modifying values**.

### Step 4 — Compare Name-Service API vs. Raw DNS from the Same Host

`getent ahosts`/Windows name APIs traverse the OS name stack; `dig`/`nslookup` generally dispatch standalone DNS queries. Divergence points to `hosts`/NSS/cache/search. Another machine succeeding does not prove the failing source is healthy.

### Step 5 — Fix QNAME/QTYPE and Trailing Dot

Test the absolute FQDN (with trailing dot), querying A and AAAA separately, and read full `RCODE`, `ANSWER`, `AUTHORITY`, TTL, `SERVER`, and `Query time`. When testing without a trailing dot, enable search explicitly if appropriate and **capture the actual query sequence** from local DNS logs or packet capture.

### Step 6 — Identify Search Collision or Search Latency

If a suffix-expanded name returns an unexpected IP, confirm it exists for that QNAME and match it to the selected socket peer. If suffix queries time out before the absolute name succeeds quickly, record per-query latency and forwarder path; do not edit unrelated external authoritative zones.

### Step 7 — Pinpoint Which Cache Layer

If local/app results differ from the approved direct resolver, compare positive/negative TTLs, JVM/OS/NodeLocal cache metrics, and new vs. reused TCP sockets. Inspect **cache hits/negative entries** where visible; never flush before preserving evidence.

### Step 8 — Compare Approved Upstreams with the Same Absolute Query

Compare local, cluster, corporate recursive, and authoritative servers when authorized; record source and view. If `SERVFAIL` affects only a conditional forwarder for `corp.internal`, inspect forwarding, routing, health, and DNSSEC rather than claiming "the whole Internet's DNS is down."

### Step 9 — Capture Queries/Responses at the Right Vantage Points

Run bounded captures at client, local cache, or CoreDNS upstream, checking actual QNAME, QTYPE, source/dest/port, DNS ID, RCODE, and TTL. If a query hits local cache and returns an answer without going upstream, that is a **normal cache hit**.

### Step 10 — Identify the Last-Good / First-Bad Boundary

For example, "P1 Pod sends query, P2 NodeLocal receives and forwards, P3 CoreDNS never sees it in a verified capture" isolates P2→P3; inspect CNI, ACLs, and routes. If P3 receives it and returns `SERVFAIL` on a conditional forward timeout, inspect P3→forwarder. If all recursive resolvers return `NXDOMAIN` right after an authoritative A creation, inspect negative caching and propagation timing.

### Step 11 — Propose One Approved Remediation

Based on evidence, pick one targeted fix: resolve suffix/domain collision, fix resolver view or conditional forwarding, adjust stale app cache lifecycle, tune NodeLocal/recursive cache policy, allow TCP/53, fix DNSSEC zone signing, or repair forwarder routing. Require owner, approval, canary, and rollback—never restart all DNS servers blindly.

### Step 12 — Retest Under Identical Source and Conditions

Re-run using the same app runtime, hostname/QTYPE, resolver, source Pod/zone/VPN, request class, and load. Measure error rate, full RCODE latency, selected IP, and TCP/TLS/HTTP success; check negative caches and connection reuse post-change. If fresh replicas altered cache state, note that as a confounder.

## 19. Ten Incident Cases: Matching Data to the Right Root-Cause Group

### Case A — `/etc/hosts` Overrides DNS, Not Upstream Cache

**Symptom:** A Linux app targeting `payments.partner.example.test` connects to `10.42.5.99`; `dig` returns `203.0.113.40`.

**Data:** `getent ahostsv4` returns `10.42.5.99`; `/etc/nsswitch.conf` prioritizes `files`; `/etc/hosts` holds an old static entry. `dig` to the recursive resolver returns `203.0.113.40/180` `NOERROR` with no search expansion. The app opened TCP to `10.42.5.99`.

**Conclusion:** **Static `hosts`/NSS override**, not an authoritative/upstream error or DNS TTL issue. Propose fixing the mapping in image/host config management via the owner and canary; verify who manages the file and why the entry exists. **Falsifier:** if `getent` returns the new IP yet an old socket still talks to the old IP, pivot to connection reuse.

### Case B — NodeLocal Negative Cache Retains `NXDOMAIN` After New Service Creation

**Symptom:** Service `new-payments.shop.svc.cluster.local.` was just created; Pods on `node-b` keep throwing `UnknownHostException` briefly while `node-a` works.

**Data:** NodeLocal on `node-b` previously received `NXDOMAIN` before the Service existed, keeping the negative entry per cache policy. Absolute queries for the same QTYPE from a `node-b` Pod via NodeLocal return `NXDOMAIN`, whereas direct queries to an approved CoreDNS return `A`/`NOERROR`; NodeLocal negative-cache hit counters increment. Once TTL expires, `node-b` gets the `A` record without redeploying. Query logs show the right QNAME and no search collision.

**Conclusion:** **NodeLocal negative cache** is strongly supported, not "CoreDNS down." Address via rollout readiness and TTL planning rather than flushing the entire cluster for a transient issue that resolves itself. **Falsifier:** if NodeLocal already returns the right `A` while the JVM still fails, inspect JVM negative cache or app timing.

### Case C — Kubernetes `ndots:5` Triggers Internal Name Collision

**Symptom:** `https://api.partner.example.test` inside a Pod fails with a certificate mismatch, while a laptop reaches the API cleanly.

**Data:** Pod uses `search shop.svc.cluster.local ...` and `ndots:5`; DNS capture shows the first query is `api.partner.example.test.shop.svc.cluster.local.` returning internal `A=10.42.5.99`, which the runtime dials. Absolute query `api.partner.example.test.` returns `203.0.113.40` with a valid TLS certificate at the external endpoint.

**Conclusion:** **Search domain collision**; the external authoritative DNS is serving accurately. Fix name usage or namespace collision under change control, considering an absolute FQDN if supported; verify SNI, `Host`, and trailing-dot normalization in the HTTP/TLS library, as some libraries handle trailing dots differently. **Falsifier:** the app already queries the absolute QNAME first and dials the public IP.

### Case D — External Names Slow Because an Internal Conditional Forward Zone Times Out

**Symptom:** DNS p95 rises to 3–6 seconds inside Pods, though the final `A` record is right, especially on names with 2–3 dots. `dig FQDN.` takes 8 ms.

**Data:** `ndots:5` drives queries through suffix `corp.internal`; the corporate conditional forwarder over VPN is timing out. DNS packet traces show suffix `NXDOMAIN`/timeouts followed by absolute `NOERROR`/8 ms. A control Pod configured with `ndots:1` skips the slow candidates on the same backend and route.

**Conclusion:** **Search expansion combined with upstream timeout on a conditional zone** causes the latency, not broken public authoritative DNS. Distinguish the two remediation targets (suffix/`ndots` vs. VPN forwarding) for scope, approval, and data-leakage impact; do not raise global resolver timeouts.

### Case E — Windows VPN Split DNS/NRPT Picks the Wrong DNS View

**Symptom:** Windows hosts on corporate VPN resolve `db.corp.internal` to a private IP, yet a group of laptops roaming Wi-Fi receives `NXDOMAIN` from public DNS and fails.

**Data:** Affected laptops show altered NRPT/suffix/interface-specific DNS after a profile update; default-path `Resolve-DnsName` returns `NXDOMAIN`, whereas explicitly querying the approved corporate DNS returns `10.20.0.15`. Logs show private-zone queries hitting external resolvers even though VPN routing and interfaces are up.

**Conclusion:** **Resolver selection / split-DNS policy**, rather than caching or corporate authoritative data. Fix VPN NRPT/interface rules via the endpoint-management owner; do not tell users to switch their whole machine to public DNS. **Falsifier:** the default path already queries the corporate resolver and it returns `NXDOMAIN` for that source.

### Case F — CoreDNS Forwarder Unreachable After VPN Route Change

**Symptom:** Internal Kubernetes names resolve fine, while `*.corp.internal` returns `SERVFAIL`; HTTP calls depending on the private DB stall. The team plans to scale CoreDNS.

**Data:** CoreDNS health/readiness is healthy with cache hits for cluster names; only conditional forward zone `corp.internal` logs forward errors/timeouts. CoreDNS node egress UDP/SYN packets to the approved corporate DNS IP receive no replies after a route change. A query from a corporate host in the same DNS zone returns `NOERROR`; site-to-site VPN routing from the cluster subnet to corporate DNS is broken.

**Conclusion:** **Upstream reachability / forwarding path** for the private zone, not insufficient CoreDNS replicas. Check exact routes, NAT/ACLs, and two-sided UDP/TCP 53 evidence; fix with the network owner rather than blindly restarting or rescaling CoreDNS. **Falsifier:** the forwarder receives the queries and actively replies `REFUSED` due to ACLs, pointing to resolver policy.

### Case G — DNSSEC Validation Returns `SERVFAIL` After Zone Signing Change

**Symptom:** A validating corporate recursive resolver returns `SERVFAIL` for `secure.partner.example.test.`, whereas a nonvalidating lab resolver returns `A`; the partner endpoint is TCP-reachable via its pinned IP.

**Data:** Resolver validation logs show a bogus DNSSEC chain, expired `RRSIG`, or `DS` mismatch; `dig +dnssec` and `+cdflag` diverge in the approved environment, matching an authoritative zone-signing change window.

**Conclusion:** **DNSSEC validation failure** with a clear mechanism, not a missing `A` record. Fix the DNSSEC chain, keys, or clock via the DNS/security owner rather than disabling validation network-wide. **Falsifier:** the validating resolver reports no DNSSEC errors and upstream packets are actually dropped, shifting focus to transport.

### Case H — Large UDP DNS Responses Lost While TCP/53 Works

**Symptom:** Names with many `TXT`/`RRSIG` records or large answers time out intermittently, while small names resolve quickly.

**Data:** UDP queries go out, and large UDP responses are fragmented/dropped at a middlebox so the client never receives the full reply. `dig +tcp` for the same QNAME/QTYPE returns `NOERROR`, `TC`/EDNS behavior varies by size, and firewall/reassembly drop counters increment in the same window. Some application resolvers fail to fall back to TCP properly on `TC=1`.

**Conclusion:** **DNS transport / fragmentation / EDNS issue**, not stale caching; review middlebox UDP fragments, TCP fallback, appropriate EDNS buffer size, and PMTU with the owner. **Falsifier:** the full UDP response actually reaches the app yet the app still uses an old IP, pointing back to cache/runtime.

### Case I — DNS Updated Properly, Yet Existing HTTP/2 Connections Target Retired IP

**Symptom:** Vendor migrates backend from `203.0.113.10` to `203.0.113.40`. `dig` and fresh JVM lookups return the new `A` record, yet some HTTP/2 streams on long-lived sockets keep timing out.

**Data:** Instrumentation shows failing requests have `connectionReused=true` and socket peer `203.0.113.10` opened prior to cutover, with zero DNS queries for those failed streams. New connections dial `203.0.113.40` and succeed. The old server stopped processing new streams.

**Conclusion:** **Stale transport reuse / connection lifecycle**, not stale recursive DNS cache. Adjust pool `maxLifetime`, connection draining, and safe retry policy via the owner rather than flushing CoreDNS cluster-wide. **Falsifier:** fresh connections also resolve to the old IP via a JVM cached answer, implicating app DNS cache as well.

### Case J — Valid `AAAA` Answer Where the IPv6 Route Is Broken

**Symptom:** Application intermittently stalls/fails calling a dual-stack hostname; both `dig A` and `dig AAAA` return `NOERROR`. An engineer blames DNS round-robin.

**Data:** Failed attempts pick `AAAA 2001:db8::40`; the source lacks a viable IPv6 route or ACL to the endpoint, so TCP SYNs fail or error locally, whereas IPv4 `A 203.0.113.40` is healthy. Some clients use Happy Eyeballs fallback while others time out beforehand. DNS returns no `NXDOMAIN`/`SERVFAIL`.

**Conclusion:** **Post-DNS IPv6 connectivity / selection fallback**, not a "broken DNS server." Fix the IPv6 path/ACL or address-selection policy under change control; never delete `AAAA` records or disable IPv6 system-wide just to test. **Falsifier:** IPv6 TCP/TLS completes and failure occurs in the HTTP backend itself.

### 19.1. Why Can One Incident Have Two Causes?

Case D combines **search expansion + private forwarder timeout**; Case I can coexist with stale positive caching in one JVM; Case H can involve both UDP fragmentation and a client resolver failing to retry over TCP. An RCA should separate **trigger, mechanism, immediate failing boundary, and user outcome** by request subset rather than closing the ticket under a vague "DNS cache" label.


## 20. Ten Practice Exercises with Solutions and Falsifiers

### Exercise 1 — Reading `RCODE`: Do Not Treat Blank Output as `NXDOMAIN`

**Prompt:** Against the same resolver, `dig +short` prints no IP across three queries. Full headers read:

~~~text
A: status: NXDOMAIN, ANSWER: 0, AUTHORITY contains SOA
B: status: NOERROR,  ANSWER: 0, AUTHORITY contains SOA
C: status: SERVFAIL, ANSWER: 0
~~~

Provide an initial differentiation of causes.

**Solution:**
- A: `NXDOMAIN` for the queried QNAME—could be a wrong search-expanded name or negative cache; inspect SOA/TTL and actual QNAME.
- B: `NOERROR` with no RRset for that QTYPE, likely `NODATA` (e.g., querying `AAAA` on a name that only has `A`); inspect authority and response semantics.
- C: Resolver failed to complete the query; check upstream forwarding, validation, ACLs/routing, or overload; **do not conclude the name does not exist**.
- `+short` strips `RCODE`, making it unsuitable alone for RCA. Similarly, `REFUSED` indicates a policy refusal response rather than a UDP timeout.

### Exercise 2 — Predicting QNAMEs Under `ndots:5`

**Prompt:** A Pod in namespace `shop` has:

~~~text
search shop.svc.cluster.local svc.cluster.local cluster.local corp.internal
options ndots:5
Input from app: api.partner.example.test
~~~

List the QNAMEs **that may be tried** and which ones may precede the absolute name in a resolver following `ndots` semantics.

**Solution:** The input contains **3 dots** (between `api`/`partner`/`example`/`test`), fewer than 5. In resolvers following standard `glibc` semantics, the suffixed names:
`api.partner.example.test.shop.svc.cluster.local.`, `api.partner.example.test.svc.cluster.local.`, `api.partner.example.test.cluster.local.`, and `api.partner.example.test.corp.internal.` may be queried before `api.partner.example.test.`. Providing `api.partner.example.test.` with a trailing dot normally queries only the absolute name. Do not assert that every client emits all queries in full; verify via actual DNS logs/PCAP. If an early suffix returns a syntactically valid `A` record for the wrong service, the client may stop and connect to the wrong IP.

### Exercise 3 — TTL and Authoritative Cutover

**Prompt:** An old authoritative `A` record has TTL 300s and was cached by a recursive resolver at 10:00:10; the operator updates the `A` record at 10:01:00. Under a standard TTL model without serve-stale, min/max clamping, or cache eviction, until when can that recursive resolver continue serving the old RRset?

**Solution:** Up to roughly **10:05:10 UTC** for the RRset cached at 10:00:10 with a 300s TTL, barring manual refresh, eviction, or policy overrides. Updating the authoritative record at 10:01 does not push an instant refresh to recursive caches. JVM, NodeLocal, and proxy layers may maintain independent TTLs; **never claim all applications will switch IPs at exactly 10:05:10**. To prove app caching, observe a fresh resolution event and actual selected IP.

### Exercise 4 — Negative Caching After Service Creation

**Prompt:** A resolver receives `NXDOMAIN` for `new-api.shop.svc.cluster.local.` right before the operator creates the Service. Direct queries to CoreDNS afterward return the `A` record, yet a Pod on Node B still gets `NXDOMAIN`. What must be measured before restarting CoreDNS?

**Solution:** Compare absolute `QNAME/QTYPE` from the Pod, NodeLocal, and CoreDNS in the same time window; inspect `RCODE`, `AUTHORITY SOA`, remaining TTL, NodeLocal negative-cache metrics, Pod UID/node, and client/JVM negative caching. If NodeLocal returns `NXDOMAIN` while CoreDNS returns `A`, **local negative caching** is plausible; if NodeLocal returns `A` while the JVM still fails, suspect app negative cache or runtime state. Do not restart CoreDNS since it is already returning the right `A` record.

### Exercise 5 — `getent` Differs from `dig`: Which DNS Server Is Wrong?

~~~text
getent ahostsv4 payments.partner.example.test
 -> 10.42.5.99

dig payments.partner.example.test. A
 -> NOERROR, 203.0.113.40

/etc/nsswitch.conf:
 hosts: files dns

/etc/hosts:
 10.42.5.99 payments.partner.example.test
~~~

**Solution:** **NSS `files`/`hosts` override** is the first suspect along the OS path, not a broken recursive DNS server. Determine the app's actual socket peer and resolution mechanism, and verify whether `hosts` is managed by the container runtime. Fix the record via the owner/release process rather than flushing recursive caches. If the app actually connects to `203.0.113.40` despite `getent` returning `10.42.5.99`, it may use a custom resolver or private cache; the snippet alone does not prove the app is affected.

### Exercise 6 — Windows Split DNS and Suffix Search

**Prompt:** A machine on VPN gets a private `A` record from `Resolve-DnsName api.corp.internal. -Server 10.20.0.53`, whereas `nslookup api.corp.internal` against default DNS returns `NXDOMAIN`; other VPN laptops work. An engineer proposes setting `10.20.0.53` as the sole public DNS across the laptop.

**Solution:** Do not overwrite system-wide DNS settings yet. Inspect `Get-DnsClientServerAddress`, `Get-DnsClientGlobalSetting`, NRPT/interface-specific DNS, suffix lists, VPN split routes, and the Windows DNS cache. An explicit corporate query succeeding only proves **that resolver answers from that source**, not that the app uses it. The cause is likely **resolver selection / split-view policy**; fix the scoped NRPT/VPN policy once verified. Never send private names to public DNS.

### Exercise 7 — Distinguishing UDP DNS Fragmentation from Caching

~~~text
dig @resolver.example.test large-record.example.test. TXT
 -> UDP timeout

dig @resolver.example.test large-record.example.test. TXT +tcp
 -> NOERROR, full TXT answer

Client capture:
 -> UDP query sent, large UDP response fragments incomplete
No TCP retry by this client implementation
~~~

**Solution:** Evidence matches **DNS UDP response fragmentation / drop / missing TCP fallback**, not a stale cached `A` record. Inspect EDNS size, `TC` flag, firewall/NAT fragment policies, two-sided UDP/TCP 53 captures, and resolver behavior. `+tcp` succeeding does not prove where the UDP drop occurs without flow-level evidence; do not raise global `timeout` or disable the firewall.

### Exercise 8 — Multiple Resolvers Returning Different Answers: Which One Is Wrong?

| Source | Resolver | `api.corp.internal.` A |
| --- | --- | --- |
| Corporate VPN host | Corporate DNS | `10.20.0.15` |
| Cloud Pod | VPC DNS | `10.30.4.20` |
| External laptop | Public recursive | `NXDOMAIN` |

**Solution:** Insufficient data to label any resolver wrong: this may be **split-horizon DNS by network view** working by design. Determine which IP the Pod's app is supposed to route to, conditional forwarding/view policies, source subnet, hostname, and authentication. If the Pod needs the corporate service `10.20.0.15` yet receives unreachable VPC `10.30.4.20`, check Pod resolver selection and forwarding. Do not force all resolvers to return a public IP.

### Exercise 9 — Choosing Capture Points and Conditional Conclusions

~~~text
P1 Pod: QUERY api.corp.internal. A -> NodeLocal
P2 NodeLocal: received query, cache miss
P2 NodeLocal: forwarded query to CoreDNS
P3 CoreDNS: no matching query in short tcpdump
P4 Corporate recursive: no query found in logs
~~~

**Solution:** Suspect boundary is **NodeLocal egress → CoreDNS ingress**, yet it remains UNVERIFIED if `P3` has multiple replicas, NodeLocal selected another instance, filters/netns/clocks differed, DNAT changed UDP source ports, or P3 dropped capture packets under load. Verify exact 5-tuple/RCODE, chosen CoreDNS endpoint, actual P2 packet egress, and P3 capture coverage; CNI `DROP` logs matching the flow and time strengthen the conclusion. Only then inspect policy/routing and scoped remediation.

### Exercise 10 — Integrated Localization Planning

**Prompt:** After a deployment, 15% of Java Pods report `UnknownHostException` for `payments.partner.example.test`, while ad-hoc `dig +short` returns the right IP. Kubernetes uses `ndots:5`, NodeLocal DNSCache, and corporate conditional forwarding over VPN. Flushing caches, restarting DNS, or changing routes before RCA is prohibited. Draft an investigation plan.

**Sample Answer:**

1. Record incident UTC window, affected Pod UIDs/nodes/zones/versions, exact input hostname, nested exception cause, and eligible DNS lookup failure rate.
2. Select a failing Pod and a healthy control matching app version/namespace/route, ideally adding both same-node and cross-node controls.
3. Read `/etc/resolv.conf`, Pod `dnsPolicy`/`dnsConfig`, NSS/`hosts`, and configured nameservers without changing them.
4. Capture application resolver behavior (Java positive/negative cache, custom resolver, reused vs. new connections) and actual socket IPs if available.
5. Compare `getent ahostsv4` with full `dig` output for absolute `A`/`AAAA` from **inside the failing Pod**.
6. Test with and without a trailing dot; observe actual search-expanded QNAMEs using scoped DNS captures/logs.
7. Compare exact QNAME/QTYPE from the Pod against NodeLocal, approved CoreDNS, and corporate recursive resolvers under matching source/view/time.
8. Inspect `RCODE`, `AA/RD/RA/TC`, TTL, SOA negative data, CNAME chains, and query elapsed times.
9. Compare NodeLocal cache hit/miss metrics against CoreDNS forward errors/timeouts; check corporate VPN routing and port 53 only if upstream is implicated.
10. If UDP DNS times out or responses are large, test TCP/53 and EDNS under approval without jumping straight to fragmentation.
11. Correlate app request IDs / trace spans with DNS queries/timings and new TCP peer IPs, separating DNS lookup from TLS/HTTP errors.
12. Formulate H1 (stale negative cache), H2 (search suffix collision/latency), and H3 (upstream forward timeout), listing **falsifiers** for each.
13. Identify the last-good / first-bad boundary, telemetry gaps, and confidence; mark missing evidence `UNKNOWN`.
14. Propose a single narrow remediation with owner, approval, canary, and rollback; never flush all DNS caches.
15. Retest with the same QNAME, source, client, path, and load, checking both DNS metrics and TCP/TLS/HTTP user outcomes.

**Failing answers** are those claiming "`dig` OK means DNS is OK" or "flushing cache / restarting CoreDNS will fix it," both of which ignore runtime, search, and upstream paths.

### 20.1. Evaluation Rubric

An answer passes when **QNAME/QTYPE/RCODE are accurate, source/resolver paths are clear, cache vs. suffix vs. upstream vs. TCP are separated**, and it includes a first-failure boundary, falsifying evidence, confidence level, and non-disruptive remediation. Writing "DNS errors can have many causes" without proposing discriminating checks fails the lab objective.


## 21. Capstone Lab: Three Pods, One Hostname, and Two Failure Modes

### 21.1. Lab Conditions

Assume the instructor prepared an **authorized lab environment**; do not alter production DNS to simulate:

~~~text
Source A — Old JVM, node-b, namespace shop
  resolver: ndots:5, NodeLocal=169.254.20.10
  application: reusable HTTP/2 client

Source B — New JVM, node-b, namespace shop
  same NodeLocal/DNS settings

Source C — New JVM, node-a, namespace shop
  NodeLocal cache on another node

Intended hostname: gateway.partner.example.test.
New A: 203.0.113.40
Old A: 203.0.113.10
~~~

Hostnames, IPs, and Pod labels are **simulated**. Learners may analyze the provided transcript instead of running live commands; never induce an outage to complete the exercise.

### 21.2. Provided Measurements

| Test at 10:30 UTC | Source A | Source B | Source C |
| --- | --- | --- | --- |
| `dig FQDN.` to NodeLocal | New A `203.0.113.40` | New A `203.0.113.40` | New A `203.0.113.40` |
| `getent ahostsv4` (no trailing dot) | `10.42.7.99` | `10.42.7.99` | `203.0.113.40` |
| `dig +search` first QNAME | Suffix `shop.svc.cluster.local` | Same suffix | Same suffix |
| First QNAME response | `A=10.42.7.99` | `A=10.42.7.99` | `NXDOMAIN` |
| Actual application socket peer | `203.0.113.10` | `10.42.7.99` | `203.0.113.40` |
| TCP/TLS | Old peer resets streams | TLS name mismatch | Healthy |
| New DNS query on failing app call | No (reused socket) | Yes (fresh lookup) | Yes (fresh lookup) |

### 21.3. Question 1: Why Does `dig FQDN.` Work on All Three While the App Fails?

**Answer:** `dig` queries the **absolute QNAME** and does not inspect existing HTTP client sockets. Source B dials `10.42.7.99` due to search collision; Source A reuses an old socket to `203.0.113.10`. These are **two different causes** behind the same logical hostname. You cannot conclude "NodeLocal cache is broken" across all three from `getent` alone.

### 21.4. Question 2: Does Node B Have a Cache Error?

Both Source A and Source B on `node-b` get `10.42.7.99` from `getent`; NodeLocal may be caching a positive entry for the **suffix-expanded name**, or that internal record may genuinely exist. To distinguish, inspect the wire QNAME, NodeLocal cache TTL, and CoreDNS authoritative cluster data. If the suffix record genuinely exists, NodeLocal is answering accurately for the queried name and the true fault is **search policy / hostname collision**. Stale caching is only confirmed if NodeLocal's answer disagrees with the authoritative record in the same view and TTL.

### 21.5. Question 3: What Does Source C Show?

Source C's NodeLocal returned `NXDOMAIN` for the suffix, causing the resolver to query the absolute name and receive the public `A` record. This could reflect **differing cache, view, or record timing**, and does not prove "Node A DNS is healthier" without comparing timestamps, QNAMEs, resolver views, and source policies. Inspect NodeLocal cache entries and CoreDNS data in the same window.

### 21.6. Question 4: Per-Source Remediation

- **Source B:** canary specifying an absolute name or adjusting search behavior per client library while keeping valid Host/SNI; verify new connections select `203.0.113.40`.
- **Source A:** address old HTTP/2 connection/pool lifecycle; fixing search suffixes will not close an already open socket.
- **Node B:** compare the suffix answer against CoreDNS and TTL; if stale cache is confirmed, scope cache-policy adjustments via the owner.
- **All three:** retest along the same request route, checking new/reused sockets and HTTP success; do not flush all DNS caches.

### 21.7. Grading Rubric

| Criterion | Max points |
| --- | ---: |
| Distinguishes absolute QNAME from suffix | 2 |
| Distinguishes `getent` vs. `dig` | 2 |
| Identifies socket reuse on Source A | 2 |
| Identifies search collision on Source B | 2 |
| Retains cache/view hypothesis to check on Source C | 2 |
| Includes canary/rollback and actual peer validation | 2 |
| **Total** | **12** |

## 22. Remediation Matrix: Do Not Treat Every DNS Fault with a Flush

### 22.1. Actions by Verified Boundary

| Boundary and evidence | Preferred remediation to evaluate | Risks / conditions |
| --- | --- | --- |
| Static `hosts`/NSS override | Fix mapping in image/host configuration | App or legacy dependencies |
| Stale JVM positive cache | Fix cache lifecycle per JDK/runtime | Security properties, HTTP pools |
| Negative-cached JVM exception | Review negative TTL and retry/backoff | Query storms if TTL lowered too far |
| Stale NodeLocal `NXDOMAIN` | Adjust TTL/SOA/cache policy or rollout order | Never flush whole cluster |
| Search suffix collision | Scoped input name, suffix, or `ndots` fix | Internal short-name dependencies |
| Search suffix timeout | Fix private conditional forwarder, query order | Private namespace leakage |
| CoreDNS forward unreachable | Fix route/ACL/forward endpoint per source | UDP/TCP 53, VPN routes |
| Verified DNSSEC `SERVFAIL` | Fix signing/DS/clock/trust chain | Never disable DNSSEC validation |
| `REFUSED` source ACL | Update recursion ACL/view for valid clients | Never open public recursion |
| Fragmented UDP DNS loss | Check EDNS/PMTU/fragment policy, TCP fallback | Large DNSSEC responses |
| Old IP still in pooled HTTP/2 socket | Connection draining / lifecycle eviction | In-flight requests, SNI/Host |
| Wrong split-DNS resolver | Fix NRPT/VPN/conditional forwarding | Never route private names to public DNS |
| DNS succeeded, TCP SYN failed | Fix route/ACL/NAT/endpoint listener | Two-sided PCAP |
| DNS succeeded, TLS cert mismatch | Fix SNI/Host/cert identity | Never bypass certificate validation |
| DNS succeeded, HTTP 504 backend | Fix backend/proxy/DB queue | Do not edit resolver |

### 22.2. Narrow Change Workflow

1. **Owner / approval:** relevant DNS platform, app, Kubernetes, network, or security owner.
2. **Scope:** one app/namespace/source node, one conditional forward zone, or one resolver view.
3. **Baseline:** QNAME/QTYPE/RCODE/TTL, cache hit/miss, DNS p95, actual IP, user error rate.
4. **Expected mediator:** suffix queries drop, stale answers clear after TTL, upstream timeouts fall, or wrong IP stops being chosen.
5. **Control cohort:** identical request class, source path, and traffic; do not touch the entire fleet.
6. **Guardrails:** `NXDOMAIN`/`SERVFAIL`, resolver CPU, TCP reconnect storms, HTTP 5xx/p99.
7. **Rollback:** effects may lag because cached TTLs and established sockets persist.
8. **Retest:** multiple samples matching QNAME, QTYPE, protocol, Host/SNI, and source.

Raising TTL lowers query load yet retains old IPs longer; lowering TTL increases query rates and does not purge existing cached entries immediately. Tune according to real client behavior and resolver capacity.

### 22.3. Actions Never to Run as a First Diagnostic Step

~~~text
Do not run without evidence and approved change:
- Flush DNS caches on every OS/JVM instance
- Restart CoreDNS/NodeLocal DNSCache across a cluster
- Set ndots:1 or clear search suffixes globally
- Force networkaddress.cache.ttl=0 on all Java services
- Replace private corporate DNS with public resolver
- Disable DNSSEC, mTLS or TLS hostname verification
- Block all UDP/53 or force TCP/53 fleet-wide
- Retry random DNS names at high volume to force cache misses
- Flush conntrack or change VPN routes while investigating DNS
- Store unredacted DNS/HTTP payload logs in public dashboards
~~~

These actions mutate multiple states simultaneously and risk outages, destroyed evidence, internal domain leakage, or upstream overload.


## 23. Investigation and RCA Template for DNS Cache / Search / Upstream

### 23.1. Collection Sheet

~~~text
INCIDENT ID / severity / owner / UTC window:
User impact and exact application exception/cause:
Source application/runtime/JDK version, Pod UID/host/node/zone:
Input hostname string, trailing dot yes/no, QTYPE A/AAAA/etc:
Resolver client library and proxy/DoH/DoT context:
Source network namespace/interface/IP family, VPN/split DNS:
Resolver config nameserver/search/ndots/timeout/attempts:
NSS hosts order / hosts override / Windows NRPT/suffix:
Real local stub/NodeLocal/CoreDNS/recursive/authority path:
Actual QNAMEs sent (including suffix-expanded names):
For each DNS query: source/dest IP:port, ID, QTYPE, RCODE:
Answers: CNAME/A/AAAA and TTLs, SOA negative information:
Query time, retries, UDP/TCP53, TC flag, EDNS options:
Application positive/negative cache and selected IP:
Connection reused/new, TCP peer, local route:
DNS split view, conditional forwarding and expected address:
NodeLocal/CoreDNS cache hit/miss, forward errors/timeouts:
Recursive/authority zone, DNSSEC and resolver policy if applicable:
Capture points, time sync, filters, packet drops/offloads:
Failure scope and comparable healthy control:
Last confirmed good boundary:
First confirmed bad or UNKNOWN boundary:
H1 cache: prediction and falsifying evidence:
H2 search suffix: prediction and falsifying evidence:
H3 upstream: prediction and falsifying evidence:
Other possible causes: TCP/TLS/HTTP, backend, proxy:
Confidence VERIFIED / LIKELY / UNKNOWN and data gaps:
Safe remediation target and exact change scope:
Owner/approval, canary, stop conditions, rollback:
Before/after same-source/name/QTYPE/traffic results:
Application TCP/TLS/HTTP outcome, regressions and remaining gaps:
Data classification/redaction/storage/retention:
Follow-up monitoring and responsible owner:
~~~

### 23.2. Sample RCA: Verified Search Collision

> "Pods in `order-api` (namespace `shop`) called `api.partner.example.test` without a trailing dot under `ndots:5`. DNS capture at the Pod recorded the first query as `api.partner.example.test.shop.svc.cluster.local.`, returning internal `A=10.42.5.99`; the app opened TCP to that IP and failed TLS hostname verification. An absolute query for `api.partner.example.test.` from the same source returned `A=203.0.113.40`, and TLS/HTTP over a **new socket** succeeded. **Search expansion selecting an unintended internal name/IP for this request group** is verified; there is no evidence of external authoritative DNS error. Proposed fix: standardize absolute name selection in the client API while verifying SNI/Host handling, canary across a subset of Pods, and monitor lookups, selected IPs, and HTTPS outcomes."

### 23.3. Sample RCA: Suspected Upstream Issue Lacking Full Evidence

> "NodeLocal DNS on `node-b` returns `SERVFAIL` for `db.corp.internal.`, whereas `payments.shop.svc.cluster.local.` returns `A`. CoreDNS forward-error metrics for the conditional zone increased, coinciding with a VPN route change to corporate DNS. Neither corporate-resolver captures nor logs confirming query arrival are available yet. Assessed as **LIKELY private-zone forwarding/reachability issue**; UNVERIFIED whether packets drop in transit or a resolver ACL returns a policy error. Next step: inspect source IPs and UDP/TCP 53 packets/counters on both the forwarder and corporate DNS within an authorized window; do not alter cache TTLs or restart CoreDNS fleet-wide."

### 23.4. Sample RCA: DNS Succeeded While HTTP Read Stalled

> "Within the incident window, `getent`, direct resolver queries, and app connection events all selected the expected IP; the client reused an already `ESTABLISHED` TCP/TLS connection. The backend logged the request ID, waited 8 seconds on a DB lock, and the proxy hit HTTP 504 at its 5-second deadline. DNS is not the immediate cause of this correlated request group. Hand off to backend transaction/DB wait analysis; do not change DNS cache or search domains to treat HTTP 504."

### 23.5. When Data for a Hop Is Unavailable

Managed DNS services may not expose raw PCAPs or per-client query logs. State **VERIFIED at the client** that lookup timed out, **LIKELY at upstream forwarding** if errors match per-zone forward-error metrics, and **UNKNOWN** for the exact hop dropping packets without provider evidence. Never fabricate packet traces or claim "packets reached authority" solely from a local flow-log `ACCEPT`.

### 23.6. Routing Handoffs to the Right Owner

| Evidence-backed boundary | Coordinating team | Handoff package |
| --- | --- | --- |
| App cache / connection reuse | App / runtime owner | JVM/client events, selected IP, positive/negative TTL, old socket |
| Linux NSS / `hosts` | Endpoint / OS owner | `nsswitch` hosts order, `getent` vs. `dig`, modified image |
| Windows NRPT / split DNS | Endpoint / VPN owner | Interface policy, suffix list, default vs. corporate resolver |
| Kubernetes search / `ndots` | Kubernetes / app team | Pod UID/`dnsPolicy`/`resolv.conf`, actual suffix QNAMEs |
| NodeLocal cache | Platform / DNS | Node ID, negative entry TTL, cache hit/miss, upstream answers |
| CoreDNS forwarding | Platform / DNS / network | Forward zone, target resolver, query/timeout metrics |
| Resolver ACL / DNSSEC | DNS / security | `REFUSED`/`SERVFAIL`, source IP/view, DS/RRSIG validation logs |
| DNS UDP/TCP transport | Network / firewall | UDP/53 vs. TCP/53, EDNS/TC/fragment/ICMP, two-sided PCAP |
| TCP/TLS/HTTP after DNS | Network / app / proxy | Actual IP/port, SYN/TLS alert, request/response timeline |

Never route an HTTP 504 to the DNS team merely because a hostname appears in the URL. Assign ownership based on **the first verified failing boundary**, explicitly noting any missing evidence.

## 24. Common Misconceptions That Derail Troubleshooting

| Misconception | Accurate understanding |
| --- | --- |
| "`dig +short` returning empty means `NXDOMAIN`." | Read full `RCODE`/sections: `NODATA`, `SERVFAIL`, `REFUSED`, and timeouts differ |
| "`dig` works on my laptop so Pod DNS is healthy." | Source resolvers, namespaces, views, and caches differ |
| "`getent` and `dig` must always match." | NSS/`hosts`/search/cache and direct DNS have different scopes |
| "A name with multiple dots is absolute." | Without a trailing dot it can still undergo search expansion under `ndots` |
| "`ndots:5` forces the resolver to always emit five queries." | Sequence depends on dot count, cache, RCODE, and client implementation |
| "Search suffixes only affect single-word names." | FQDN-looking names without a trailing dot can still be suffixed |
| "A suffix query returning `NXDOMAIN` means the base hostname doesn't exist." | The suffixed QNAME is not the absolute desired QNAME |
| "CoreDNS returning `NXDOMAIN` proves external authoritative DNS is broken." | The client may have queried an internal QNAME or hit negative cache |
| "`NOERROR` always includes an `A` record." | `NODATA` or another QTYPE may lack an `A` record |
| "`NXDOMAIN` and `SERVFAIL` mean the same thing." | Absent name vs. resolver/validation failure |
| "`REFUSED` means a firewall dropped the DNS packet." | It is a policy refusal DNS response; the packet reached the responder |
| "TTL 60 means every app switches IPs after 60 seconds." | Multi-layer caching and connection reuse extend persistence |
| "Lowering TTL at cutover clears existing caches." | Already-cached RRsets wait for their stored TTL unless evicted |
| "No UDP/53 packets means the app didn't resolve DNS." | Cache hits, DoH/DoT, proxies, or wrong capture points explain it |
| "NodeLocal not forwarding upstream means packet drop." | Cache hits are answered locally |
| "Multiple `A` records mean DNS is broken." | Round-robin, load balancing, or headless Services |
| "`A` working means IPv6 connections work too." | `AAAA` and IPv6 routing/TLS must be tested independently |
| "`SERVFAIL` only happens when upstream is down." | DNSSEC, forwarding loops, validation, overload, and ACLs can also trigger it |
| "TCP/53 isn't needed if UDP/53 is open." | `TC` fallback and large responses require TCP |
| "`dig +tcp` succeeding proves a firewall blocks UDP." | Requires UDP packet, fragment, and EDNS evidence |
| "DNSSEC validation fails so disable DNSSEC for speed." | Fix the chain, trust, zone, or clock while preserving security |
| "Corporate and public resolvers must return identical IPs." | Split-DNS views intentionally differ |
| "A public resolver fixes private hostnames." | Private zones leak info and do not exist in public DNS |
| "Host `/etc/resolv.conf` matches Pod `/etc/resolv.conf`." | Pod `dnsPolicy`, `netns`, and NodeLocal differ |
| "A new healthy Pod proves the old Pod's cache was broken." | App version, source, route, pool, and cold cache also changed |
| "JVM `UnknownHostException` is always a DNS network timeout." | Negative cache, NSS, search expansion, or driver causes vary |
| "DNS lookup success means TCP/TLS/HTTP also succeed." | IP path, SNI/certs, and backend still apply |
| "Restarting CoreDNS cleared the error so CoreDNS had a bug." | Caches, socket states, routing, and load shifted at the same time |
| "Flushing OS cache clears all application caches." | JVM, browser, proxy, and HTTP/2 sockets operate independently |
| "One HTTP 200 after a fix proves an intermittent bug is gone." | Requires identical source path, load, and adequate sample size |
| "Without raw PCAPs we just have to guess." | Report `LIKELY`/`UNKNOWN` from logs/metrics and request targeted evidence |

### 24.1. Four Reasoning Errors to Self-Check

1. **Wrong target:** querying `payments.shop.svc.cluster.local.` while comparing against `payments.partner.example.test.`.
2. **Wrong source:** using laptop `dig` to represent a Java Pod or VPN client.
3. **Wrong layer:** blaming DNS cache for a `Read timed out` occurring after the HTTP request was sent.
4. **Wrong timestamp:** using a current DNS answer to refute a negative-cache failure from 30 minutes earlier.

A conclusion can be wrong even when every individual command succeeded if any of these four axes is misaligned.

## 25. Summary: Fix One QNAME, One Source, and Find the First Failing Boundary

- **Cache, search domains, and upstream resolvers are three distinct fault layers.** Caches serve stale positive/negative answers; search/`ndots` rewrites QNAMEs; upstreams return `SERVFAIL`/`REFUSED`/timeouts or serve the wrong view.
- **First lock down hostname, QTYPE, source, resolver, UTC window, and actual client API.** Never treat laptop `dig` as proof for JVM, Kubernetes, or Windows-over-VPN clients.
- **Read full DNS responses:** `RCODE`, `ANSWER`, `AUTHORITY/SOA`, TTL, `TC`, QNAME, QTYPE, and `SERVER`; `+short` is insufficient for negative or upstream diagnosis.
- **Test absolute FQDNs with a trailing dot alongside explicit search behavior** to confirm suffix-expanded QNAMEs; Kubernetes `ndots:5` frequently sends internal queries before external ones.
- **Separate name-service APIs from direct DNS:** Linux `getent`/`resolvectl`, Windows DNS Client/NRPT/`Resolve-DnsName`, and raw `dig`/`nslookup` cover different scopes.
- **Walk from Pod/app to local stub/NodeLocal, CoreDNS, forwarder/recursive, and authoritative.** Compare identical QNAME/QTYPE, resolver source view, and timestamps without assuming every lookup bypasses cache.
- **Cache TTL does not equal connection lifetime.** JVM/browser/NodeLocal/recursive positive and negative caches and HTTP/2 pooled sockets keep independent timers and lifecycles.
- **Upstream DNS is not only UDP/53:** TCP fallback, EDNS, DNSSEC, and conditional forwarding / split DNS can each be the failing boundary; DoH/DoT bypass port 53 captures.
- **DNS success does not imply network or HTTP success.** After valid `A`/`AAAA` answers, still verify actual IP/route, TCP SYN/SYN-ACK, TLS SNI/certificate, and HTTP request/response if symptoms persist.
- **Capture cleanly, narrowly, and safely:** QNAME/QTYPE, UDP/TCP 53, pre/post proxy/NAT, timestamps, packet drops, and timeouts; zero upstream packets on a cache hit is normal.
- **Formulate at least two falsifiable hypotheses and target remediation to the verified boundary.** Never flush caches, restart all DNS servers, or alter `ndots` globally just to experiment—doing so destroys evidence and creates new outages.
- **Post-change validation requires matching source, resolver, QNAME/QTYPE, protocol, load, and sample count**, measuring both DNS metrics and TCP/TLS/HTTP user outcomes. Report `VERIFIED`, `LIKELY`, or `UNKNOWN` strictly per evidence quality.

**Final rule:** When faced with "cannot resolve hostname," always ask **"What exact QNAME/QTYPE did the app ask for, how were search suffixes/`ndots` applied, which cache layer answered or preserved an error, which upstream resolver received the query and returned what RCODE, and which IP/socket did the app finally use?"** Locate **the first boundary returning wrong or missing data** before applying a single controlled change; until evidence is in hand, keep measuring rather than flushing caches by guesswork.
