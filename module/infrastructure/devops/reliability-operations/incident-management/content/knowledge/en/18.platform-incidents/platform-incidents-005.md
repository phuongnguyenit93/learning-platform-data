# Responding to DNS, Load Balancer, and Misrouting Incidents

## Learning Objectives

After completing this lesson, learners will be able to:

- Trace and inspect the serving path **client → DNS resolver → authoritative DNS → destination IP → TLS/L4/L7 load balancer → ingress/gateway → Service/EndpointSlice → Pod/VM → dependency**.
- Distinguish **DNS** errors (`NXDOMAIN`, `SERVFAIL`, timeouts, wrong records, cache/TTL, split-horizon, DNSSEC), **load balancer** errors (listeners, target health, connections, TLS, overload), and **misrouting** errors (IP routes, host/path rules, policies, gateways, zone/region).
- Identify the **observation point** and **error origin** to avoid concluding "DNS is broken" solely because one hostname is unreachable or "the app is buggy" solely because a gateway returns 503.
- Use **primarily read-only** checks including `dig`/`nslookup`, `curl`, `openssl s_client`, networking utilities, `kubectl`, and DNS/LB/gateway metrics/logs within granted permissions.
- Understand how TTLs, resolver caching, negative caching, DNS propagation, session/connection reuse, health checks, and cross-zone capacity impact traffic-shifting decisions.
- Choose safe mitigations: restoring accurate records/routes, isolating broken targets, shifting traffic incrementally, retaining fallbacks, and protecting sessions and data—without opening all firewalls or disabling TLS/DNSSEC arbitrarily.
- Organize response under **Incident Command**, assigning DNS, Network, Platform, Application, Data, Communications, and provider liaison roles; explicitly track hypotheses, authority, and decisions.
- Verify recovery via **SLIs, user journeys, TLS, traffic distribution, data, backlog, and fault tolerance**, rather than a single `dig` returning an IP or an LB flipping to `healthy`.
- Write runbooks, run drills, and conduct blameless postmortems to reduce repeat incidents from DNS, LB, and routing changes.

This lesson belongs to the **Platform Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module trains incident management from **detection, impact triage, Incident Command, investigation, mitigation, and recovery verification** to **emergency communications, blameless postmortems, runbook improvements, and drills**. With DNS and routing, one small edit can misdirect massive request volume; therefore every conclusion and action must rest on **layer-by-layer evidence**.

> **Principle:** DNS returning the right IP **does not guarantee** TCP/TLS connectivity or successful transactions. A load balancer reporting backends `healthy` **does not guarantee** valid business flows. A request timeout **does not prove** a DNS error or lost route. Determine **which step the request reached, from which source, at what time**, then choose the smallest test that separates hypotheses.

## 1. Failure-Domain Map and Routing Layers

The word "routing" spans multiple distinct mechanisms and must not be conflated.

| Layer | Example Components | Decision Made | Symptoms When Wrong |
| --- | --- | --- | --- |
| **DNS resolution** | Authoritative nameservers, recursive resolvers, CoreDNS, caches | Which record is returned for the hostname? | NXDOMAIN, SERVFAIL, stale or wrong IP/alias |
| **IP routing / network** | VPC route tables, BGP, subnets, firewalls, NAT, CNI | Which path do IP packets traverse? | Connect timeouts, packet loss, skewed/asymmetric routes |
| **Transport/L4 LB** | TCP/UDP load balancers, listeners, target groups | Which target receives the connection? | Connection timeouts/refused/resets, missing healthy targets |
| **TLS** | SNI, certificates, mTLS, TLS termination/passthrough | Can client and server handshake/authenticate? | Certificate mismatch, handshake failures |
| **L7 LB / proxy** | Ingress, API gateway, HTTP proxy, service mesh | Which backend receives host/path/header/method/weight? | 404, 502/503/504, wrong backend, redirect loops |
| **Kubernetes Service discovery** | Service, EndpointSlice, kube-proxy or eBPF data path | Which backend pod/IP/port is picked? | Service exists yet lacks valid endpoints |
| **Application/dependency** | Handlers, databases, queues, vendor APIs | How is the request processed/persisted? | 5xx/timeouts even when DNS, routes, and TLS are valid |

One incident can cut across layers. For instance, changing a `Service selector` leaves EndpointSlices empty; the gateway returns 503 while public DNS remains completely fine. Conversely, a healthy gateway and backends can be bypassed by every user if a public CNAME points to the wrong target.

### 1.1. Data Plane vs. Control Plane

- **DNS data plane:** resolvers answering queries from zone data/caches; **DNS control plane:** where zones/records, registrars, automation, and provider APIs are edited.
- **LB data plane:** listeners, proxies, and target connections handling live traffic; **LB control plane:** APIs configuring target groups/rules and controllers syncing state.
- **Kubernetes data plane:** Pods, Service routing, and live apps; **Kubernetes control plane:** API server, controllers, and scheduler updating desired state.

A control plane can fail while the existing data plane keeps serving. Never wipe out healthy serving configuration simply because a management API is unreachable.

### 1.2. Fault Boundaries Are Not Always One AZ

Public DNS resolvers run on infrastructure separate from app zones. A regional LB may depend on shared IAM/management APIs. Global DNS/traffic managers can pick an unhealthy region even while individual regions stay healthy. Record the **failure domain of each component** rather than assuming "multi-AZ" protects against every routing failure.

## 2. Request Path and Inspection Points

~~~mermaid
flowchart LR
    C["Client / synthetic"] --> R["Recursive DNS resolver"]
    R -. "Queries when needed" .-> A["Authoritative DNS"]
    R --> IP["Resolved IP / alias"]
    IP --> LB["L4/L7 Load Balancer"]
    LB --> GW["Ingress / Gateway / Reverse proxy"]
    GW --> S["Service / EndpointSlice"]
    S --> PA["Pod / VM - AZ A"]
    S --> PB["Pod / VM - AZ B"]
    PA --> DB["Database / Queue / Vendor"]
    PB --> DB
    CP["DNS/LB/K8s control planes"] -. "Configures" .-> A
    CP -. "Configures" .-> LB
    CP -. "Configures" .-> S
~~~

This diagram is a **model**; not every system includes every hop. Some run DNS → CDN → WAF → LB → gateway; some route an L4 load balancer directly to VMs; some use a service mesh for east-west pod traffic.

### 2.1. Questions at Each Hop

| Hop | Priority Measurements | Questions |
| --- | --- | --- |
| **Name → DNS** | RCODE, answer, CNAME chain, TTL, resolver, and location | Is a valid record returned consistently across client segments? |
| **DNS → IP** | A/AAAA addresses, public/private scope, routing scope | Does the returned IP match expected targets and have a route? |
| **IP → TCP** | Connect timing, SYN/retransmits, resets, port/listener | Can a connection establish on the right port from that vantage point? |
| **TCP → TLS** | SNI, certificate SAN, chain, expiry, mTLS | Does TLS fail despite successful TCP connection? |
| **TLS → LB target** | Listeners/rules, LB access logs, healthy targets, backend metrics | Which backend did LB pick; is it overloaded, dropping, or retrying? |
| **Gateway → Service** | Host/path routes, Service selectors, ports, EndpointSlices | Did requests reach the intended Service, namespace, and endpoints? |
| **Service → app** | Request IDs, traces, app logs, readiness, version | Did the handler receive the request and return accurate data? |
| **App → data** | Database/queue status, transactions, I/O, backlog | Did timeouts drop/duplicate work; was data committed? |

### 2.2. "Works on My Machine" Is Not a Conclusion

Differences across **vantage points** include DNS resolvers, IPv4/IPv6, corporate networks/VPNs, region/AZ, client origin, caches, routes, TLS policies, and permissions. A succeeding `curl` from a bastion **does not prove mobile users in another region succeed**. Combine external synthetics with representative vantage points.

## 3. Detection, Impact Triage, and Activating Incident Command

DNS/routing incidents can make an **entire service vanish for a customer segment** while CPU and Pods look completely normal. Severity depends on impact, not record or LB-rule counts.

### 3.1. Minimum Facts to Gather

1. Which service and **user journeys** are failing? Payments, login, read APIs, webhooks?
2. **Scope:** all clients or a specific ISP, region, AZ, VPC, tenant, IPv6, or hostname?
3. **Success rate, latency, start time**, and impacted request volume?
4. Is there risk of **timed-out yet committed transactions**, duplicate retries, or backed-up queues?
5. **Request-path evidence:** what does DNS return, how do TCP/TLS behave, and who emitted gateway statuses?
6. Were there DNS, LB, Ingress, Gateway, NetworkPolicy, cert, firewall, or rollout changes nearby?
7. Are **fallbacks** and surviving-zone headroom available, or would shifting traffic trigger cascades?
8. Has an alert **responder ACKed**, and does policy call for Incident Command?

### 3.2. Illustrative Impact Matrix

| Condition | Potential Impact | Response Direction |
| --- | --- | --- |
| Wrong DNS record in staging, zero customers | Testing impact only | Ticket/escalation per policy |
| Subset of resolvers returns NXDOMAIN for production hostname | Customers on affected networks/regions fail | Page DNS/network/service owner, assess severity |
| One LB target unhealthy while other replicas cover load | Redundancy reduced, transactions may still succeed | Triage target, watch capacity and SLIs |
| LB has zero healthy backends for payment API | Widespread transaction failure | Incident Command if impact criteria met |
| Ingress routes to wrong service/tenant | Wrong transactions or potential data exposure | Protect data/security; engage Security/Data owners |
| Broken DNSSEC chain makes validating resolvers SERVFAIL | Some or many clients cannot resolve | Urgent per scope; requires DNS/registrar specialist |
| Multi-region traffic manager picks unready region | Broad outage, surviving region short on capacity | IC, cloud/network, business owner, DR authority |

Sev1/Sev2 labels must follow **the organization's matrix**, not mechanical minute or record counts.

## 4. Roles in Incident Command

| Role | Scope of Responsibility |
| --- | --- |
| **Incident Commander (IC)** | Severity, coordination, policy-compliant decisions, timeline, update cadence |
| **Service/technical lead** | End-to-end request path and impact, evaluating mitigation options |
| **DNS owner** | Zones, registrar/delegation, records, DNSSEC, authoritative/recursive evidence |
| **Network/LB SME** | Listeners, targets, routes, firewalls, NAT, packet loss, cross-zone capacity |
| **Platform/Kubernetes SME** | Ingress/Gateway, Service, EndpointSlice, CNI, Pod readiness, controller sync |
| **Application owner** | Handlers, host/path contracts, versions, redirects, TLS dependencies, retries |
| **Data/Storage SME** | Idempotency, commits, queues, replication, backlogs, and data correctness |
| **Cloud/CDN/provider liaison** | Support tickets, provider status, DNS/LB managed services, capacity |
| **Communications lead** | Sharing verified impact updates and next update times |
| **Scribe** | Hypotheses, evidence sources, changes, operators, guardrails, and outcomes |
| **Authority approver** | Decisions on cost, DR/cross-region, data/compliance, or scope beyond operational authority |

**Do not hand every action to the IC.** The IC coordinates decisions and assigns clear operators. For prolonged incidents, ensure shift replacements complete **role read-back/ACK** and retain a primary/backup for new critical alerts.

### 4.1. Purpose-Driven Escalation

- **No-ACK:** no one acknowledges the page on time → backup/last-resort escalation.
- **Functional:** requires DNS registrar/DNSSEC, cloud LB, CNI, networking, TLS, data, or vendor support expertise.
- **Management/authority:** requires high-risk changes, cross-region costs, data-regulation decisions, or policy exceptions.
- **Incident Command:** coordinates multiple workstreams and communications, never replacing specialist approval.

## 5. Commonly Confused Network and DNS Symptoms

| Symptom | Hypotheses to Separate | High-Value Evidence |
| --- | --- | --- |
| **NXDOMAIN** | Name absent in queried view/zone, wrong hostname, negative cache | RCODE, authoritative zone, resolver location, records/delegation |
| **SERVFAIL** | DNSSEC validation, authoritative failure, recursive failure, upstream timeout | DNSSEC/DS, queries to multiple validating resolvers and authoritative |
| **DNS timeout** | Unreachable resolver, UDP/TCP 53 blocked, overloaded resolver | Resolver reachability, network metrics, per-vantage timeouts |
| **Stale IP returned** | TTL cache, stale resolver, split-horizon, geo/weighted answers | TTL, resolver IP, authoritative answer, change timeline |
| **Only IPv6 fails** | Wrong AAAA target, broken IPv6 path/health, client address family preference | A vs AAAA, `curl -4` / `-6`, and routes |
| **TCP connect timeout** | Routes, firewalls, unresponsive target, packet loss | Connect timings, flow logs, LB listeners/targets |
| **Connection refused/reset** | Listener/port, active policy reject, proxy reset, process not listening | TCP outcomes, ports, backend/proxy logs |
| **TLS handshake fail** | SNI, certificate, trust chain, mTLS, protocol mismatch | Certificate SAN/expiry, `openssl`, LB/TLS logs |
| **HTTP 404** | Host/path routing, rewrites, or app path | Status emitter, gateway rules, and app request IDs |
| **HTTP 502/503/504** | Gateway/backend selection, failing/slow upstream, app self-emitted | LB status vs upstream status, target health, traces |
| **One AZ failing** | Target placement, subnets/routes/CNI, zone storage | Per-zone traffic/SLIs, target health, capacity |
| **LB healthy yet business fails** | Shallow probes, application/dependencies, data inconsistency | Synthetic transactions, tracing, DB/queue correctness |

**An error line may be the downstream effect of another layer.** App database timeouts can cause LB 504s; a misconfigured DNS edit can keep clients from ever touching the LB. Track **origin and timing relationships**.

## 6. Essential DNS Knowledge for Responders

### 6.1. Recursive vs. Authoritative

- **Authoritative DNS:** holds canonical answers for its zone, including records, TTLs, and delegation data.
- **Recursive resolver:** fetches answers on behalf of clients, caching records, negative responses, and error states.
- **Stub/client resolver:** OS/library/application DNS stub calling resolvers; may also cache or apply custom server selection rules.

When authoritative records are fixed yet recursive resolvers still serve old values, **the authoritative server is not necessarily broken**. Identify which caches remain valid, whether stale answers are being served, and which resolvers clients use.

### 6.2. Record Types

| Record / Mechanism | Purpose | Common Pitfalls |
| --- | --- | --- |
| **A** | Hostname → IPv4 | Stale/wrong-zone IP, pointing to non-serving target |
| **AAAA** | Hostname → IPv6 | Broken IPv6 while IPv4 stays healthy |
| **CNAME** | Alias to another name | Broken alias chain, missing destination, or excessive hops |
| **NS** | Nameserver delegation | Mismatched delegation after provider migration |
| **SOA** | Zone metadata including negative caching parameters | Forgetting negative cache duration when records were briefly missing |
| **TXT** | Policy/verification and app metadata | Not a backend address; misuse can break verification |
| **SRV** | Service discovery in certain systems | Invalid target/port |
| **DS/DNSKEY/RRSIG** | DNSSEC chain of trust | DS mismatching key or expired signatures → validation failures |
| **ALIAS/ANAME** | Provider-specific synthetic apex feature, not universal standard DNS | Answer formatting/health failover differs by vendor |

Do not put a CNAME at a zone apex unless supported by your DNS provider's contract; ALIAS/ANAME behavior is not uniform across providers.

### 6.3. RCODEs and Their Meanings

- **NOERROR:** query processed cleanly; may still return zero records of the requested type (*NODATA*), which does not prove the endpoint works.
- **NXDOMAIN:** queried name does not exist in the resolver's view and data. Subject to negative caching.
- **SERVFAIL:** resolver could not complete resolution; often DNSSEC, authoritative, or upstream failures.
- **REFUSED:** server declined to answer by policy/permission; never infer non-existence.
- **Timeout:** no response arrived within tool timeout; could be network/UDP/TCP/server.

`dig +short` prints only brief answers and **cannot separate NXDOMAIN, SERVFAIL, REFUSED, and NOERROR/NODATA**. During incidents, read full headers/statuses and responding server details.

## 7. Diagnosing DNS Across Multiple Vantage Points

### 7.1. Observation Commands Using Documentation Names

~~~bash
# api.example.com is an illustrative documentation name, not a live endpoint.
# Inspect full RCODE, Answer, Authority, TTL, and responding server.
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME

# Query an AUTHORIZED resolver, e.g., a lab resolver.
dig @192.0.2.53 api.example.com A

# Inspect NS delegation and SOA info.
dig example.com NS
dig example.com SOA

# If network/OS provides nslookup instead of dig.
nslookup api.example.com
~~~

Addresses in `192.0.2.0/24` and `example.com` are **documentation ranges/domains**, not real reachable assets. Substitute only authorized resolvers, hostnames, and environments. Never leak sensitive internal hostnames to public resolvers against policy.

### 7.2. Interpreting Divergent Answers

| Vantage Point | Result | Accurate Interpretation |
| --- | --- | --- |
| Authoritative DNS server | New A | Zone updated at that source; does not prove all authoritative servers synced |
| Recursive 1 | Old A, TTL left | Likely valid cache; track TTL/alias chain |
| Recursive 2 | NXDOMAIN | Possibly negative cache, different delegation/view, or bad edit |
| Pod inside cluster | SERVFAIL | Check CoreDNS/forwarding, DNSSEC, network policies |
| Personal machine via VPN | Private IP | Split-horizon may be intentional design, not a broken public record |
| IPv6 client | AAAA points to broken zone | IPv6-specific scope; do not assume all clients fail |

Record **resolver IP, location, record type, TTL, RCODE, answer, timestamp with timezone, and internal/public view**. Never report "DNS is flaky" without specifying how answers diverge.

### 7.3. Checking Delegation When Appropriate

`dig +trace` helps inspect public DNS delegation paths, yet **behaves differently for internal/split-horizon DNS**, may be blocked by firewalls, and directly queries multiple servers. Use only when permitted, and never treat a blocked trace as proof authoritative servers are down.

## 8. TTLs, Caching, Negative Caching, and DNS Propagation

### 8.1. TTL Is Not an Instant Traffic Switch

**TTL** advises resolvers how long a record may be cached. Real-world caching also involves:

- Caches in recursive resolvers, OSes, browsers, runtimes/JVMs, proxies, and apps.
- Multi-hop CNAME chains with differing TTLs.
- Negative caching of `NXDOMAIN` or empty responses per DNS rules.
- Resolvers enforcing min/max TTL floors or serving stale entries when upstreams fail.
- **Already-open TCP/TLS/HTTP2/QUIC connections** continuing to hit old IPs without re-querying DNS.
- Health-check-driven DNS failover carrying its own detection, verification, and update delays.

Thus lowering TTL from 300 seconds to 30 seconds **mid-incident** will not expire caches already holding the old TTL.

### 8.2. Planned Cutover Schedule

Example migrating `api.example.com` to a new LB:

1. Verify the new LB has listeners, TLS, backends, and capacity ready.
2. Lower TTL **early enough ahead of the cutover** so existing caches expire on schedule.
3. Verify CNAME/A/AAAA/alias records plus DNSSEC/delegation if relevant.
4. Use canary/weighted routing if supported by provider and policy.
5. Monitor answers across resolvers/vantage points and live traffic on both destinations.
6. Keep the old destination serving long enough or plan network-level fallback.
7. Decommission the old destination only after checking traffic, caches, and session risks.
8. Prepare a clear rollback plan, never assuming reverting records takes instant effect.

### 8.3. Negative Caching

If a new hostname is queried **before its record exists**, resolvers may cache the negative response per SOA parameters and DNS policy. After creating the A/CNAME record, some clients **still receive NXDOMAIN temporarily**. Check negative TTLs and specific recursive resolvers rather than claiming global DNS failed to update.

### 8.4. Split-Horizon as Intentional Design or Fault

The same `api.example.com` may return private IPs on VPN and public IPs on the Internet—a valid design. When editing DNS, clarify **which view/zone is being modified**, who owns it, and which clients use it. Never "sync" two views blindly when one serves internal systems under separate policy.

## 9. DNSSEC, Delegation, and Subtle Incidents

### 9.1. DNSSEC Creates Different Failure Modes from Wrong A Records

DNSSEC lets validating resolvers verify trust chains via DNSKEY/DS/RRSIG. When switching authoritative providers, rotating keys, or changing delegation without matching DS records, validating resolvers return **SERVFAIL**, while non-validating resolvers still return A/AAAA answers.

### 9.2. Mandatory Questions Before Editing

- Is the zone DNSSEC-signed? What is the DS record at the parent zone/registrar?
- Are current DNSKEY/RRSIG records consistent, unexpired, and served across authoritative servers?
- Does NS delegation at the parent zone match the new authoritative nameservers?
- Do all authoritative servers serve identical data?
- Which **validating resolvers** and vantage points see SERVFAIL?
- Were there recent registrar, DNS provider, key rotation, or zone signing changes?
- Who must coordinate to safely fix DS/delegation?

**Never instruct clients broadly to disable DNSSEC validation as a quick fix.** Changing keys, DS records, signing, or delegation carries a huge blast radius and requires a DNSSEC SME and approver.

### 9.3. Large Responses, UDP/TCP, and EDNS

Large DNS responses (many records, DNSSEC signatures) can hit fragmentation/EDNS/path MTU issues or blocked TCP/53. This can look like DNS timeouts on specific networks. Never assume trimming records fixes it; have specialists inspect response size, transport, resolvers, and firewalls.

## 10. DNS Inside Kubernetes: CoreDNS, Services, and Pods

In Kubernetes clusters, Pods use resolver configs driven by `dnsPolicy`, search suffixes, and DNS infrastructure such as CoreDNS; exact setup varies by cluster.

### 10.1. Common Name Forms

- `service.namespace.svc.cluster.local` is typical **if the cluster domain is `cluster.local`**.
- Short names like `service` may expand via search paths in the current namespace.
- `service.namespace` resolves per configured resolver policies.
- StatefulSets/headless Services often publish Pod-identity DNS names.
- External hostnames typically forward to upstream resolvers per CoreDNS configuration.

Never assume `cluster.local` applies everywhere; **actual cluster domains vary**.

### 10.2. Read-Only Status Commands

~~~bash
# Check context/namespace and affected applications.
kubectl config current-context
kubectl get pods -n <namespace> -o wide

# Inspect Services and backend discovery.
kubectl get services -n <namespace>
kubectl get endpointslices -n <namespace>

# If DNS is deployed in kube-system.
kubectl get deployments,pods -n kube-system -o wide

# Read events where symptoms appear.
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp
~~~

Never assume the DNS deployment is always named `coredns` or sits in a fixed namespace across clusters. Viewing DNS component logs/configs requires authorized access and protecting query data.

### 10.3. Distinguishing DNS Faults from Missing Service Endpoints

| Observation | Possibilities to Inspect |
| --- | --- |
| Service FQDN fails to resolve in Pod | Pod resolver config, CoreDNS, network policies, cluster domain |
| Service FQDN resolves to ClusterIP yet requests 503 | EndpointSlice, readiness, ports, gateway/proxy, app |
| Service has zero Ready Pods | Selectors/labels/probes/rollouts, not necessarily DNS |
| Headless Service returns stale Pod IPs | Endpoint updates, readiness, client caches, Pod lifecycle |
| External names fail while internal names work | CoreDNS forwarders, upstream DNS, egress/firewalls |
| Only one namespace fails | NetworkPolicy, dnsPolicy, Pod config, or namespace-specific settings |

**Never edit cluster-wide CoreDNS forwarders/ConfigMaps mid-Sev1** when only one app has a typoed hostname. Compare Pods in the same namespace/zone and query authorized resolvers first.

### 10.4. `ndots` and Search Paths

Pods may try multiple domain suffixes before issuing an absolute lookup depending on `resolv.conf` and runtime. This multiplies DNS queries or yields unexpected matches. When investigating, read resolver configs per access rules and **compare fully qualified domain names (FQDNs) against short names**. Never alter cluster-wide `ndots` to patch one service without evaluating discovery impact.

## 11. Layer 4 and Layer 7 Load Balancers

### 11.1. L4 and L7 Differ in Where Decisions Happen

| Type | Typically Inspects | Can Route Based On | Must Verify |
| --- | --- | --- | --- |
| **L4 TCP/UDP LB** | Connections, 5-tuple, targets, ports, connection-level health | IP/port/connection and LB policies | Backend listeners, network paths, TLS passthrough if used |
| **L7 HTTP(S) LB** | Host, path, headers, methods, status codes, TLS/SNI | L7 rules, weighted target groups, listener policies | Routes/rewrites, auth, proxy timeouts, backend health |
| **Gateway/API proxy** | Auth/rate limits/circuit breakers, version/service routing | API policies, tenants, path/metadata | Who emits 401/403/429/5xx and contracts |

Not all cloud LBs split L4/L7 under identical product names. Inspect real architecture and logs to know where TLS **terminates**, whether traffic re-encrypts to backends, and which proxy emits errors.

### 11.2. Items Needed in an LB Snapshot

- **Frontend/listener:** IPs, protocols, ports, TLS certificates, routing rules.
- **Backend/target group:** target IPs/ports, zones/regions, health states, and reasons.
- **Health check:** protocol, path, interval, success codes, timeout, thresholds.
- **Connection handling:** draining, keep-alive, HTTP2/QUIC, session affinity.
- **Capacity:** requests/s, new/active connections, connection errors, latency, saturation.
- **Network:** security groups/firewalls, subnets/NAT, routes, cross-zone settings.
- **Controller:** who manages LB config, and whether drift exists between declared and live state.

### 11.3. LB Reports Healthy While Users Still Fail

Health checks may only hit `/healthz` or check TCP ports. The app can still:

- Return 200 on health while checkout fails on a broken database.
- Serve the wrong version/tenant/region.
- Time out on a business endpoint slower than the health check.
- Use backend TLS settings incompatible with real traffic.
- Accept requests yet miswrite transactions or stall queues.

Always run **synthetic user journeys** and data checks; never use healthy target count as the sole recovery condition.

## 12. Target Health, Readiness, and Backend Removal

### 12.1. Separating Related Concepts

- **Pod Ready:** Kubernetes condition on a Pod; not global LB health.
- **EndpointSlice ready:** backend eligibility in Service discovery; may differ from live traffic routing.
- **LB target healthy:** LB probe passing under configured rules.
- **Application healthy:** business endpoints and dependencies functioning properly.
- **Customer journey healthy:** external clients completing real transactions within expectations.

All five can disagree simultaneously without any component "lying" by its own definition.

### 12.2. Why Doesn't an LB Drop Failing Targets Immediately?

- Health thresholds require multiple consecutive probe failures before marking unhealthy.
- Probe paths differ from real business request paths.
- Control-plane/backend controller sync lag.
- Session affinity or long-lived connections pinning traffic to old targets.
- TLS termination/health protocol mismatching real backend traffic.
- Cross-zone routing or inaccurate target registration.

**Never slash health check thresholds to extremes for "instant failover"** before assessing flapping and capacity: targets can oscillate rapidly in and out, worsening the outage.

### 12.3. Draining and Active Connections

When rotating LB targets:

- Account for in-flight requests, keep-alives, WebSocket/gRPC streams, and session affinity.
- Draining/termination grace periods must match workload durations.
- For mutating APIs, account for retries/idempotency and committed states.
- Pulling a target from **new connections** does not end existing open connections.
- Changing DNS does not force clients to close existing TCP/HTTP2 connections.

Understand specific load balancer and client behavior; there is no universal "instant cutover."

## 13. Host/Path Routing, Ingress, Gateway, and Service Selectors

### 13.1. Four Common Config Mistakes

1. **Hostname/Host header:** rule matches `api.example.com` while requests arrive for `www.example.com`.
2. **Path/precedence:** `/api`/`/payments`/regex precedence sends requests to the wrong service.
3. **Port/protocol:** gateway targets wrong Service `port` or `targetPort`, or HTTP/backend TLS mismatch.
4. **Selectors/labels:** Service matches wrong Pods or has zero endpoints during canary rollouts.

### 13.2. Read-Only Kubernetes Commands

~~~bash
kubectl config current-context
kubectl get ingress -n <namespace>
kubectl describe ingress <ingress-name> -n <namespace>

kubectl get services -n <namespace> -o wide
kubectl describe service <service-name> -n <namespace>

kubectl get endpointslices -n <namespace> \
  -l kubernetes.io/service-name=<service-name> -o wide

kubectl get pods -n <namespace> -o wide --show-labels

# Use only if the cluster has Gateway API and matching permissions.
kubectl get gateways -n <namespace>
kubectl get httproutes -n <namespace>
~~~

On clusters without Gateway API, `kubectl get httproutes` reports resource type not found; that **does not prove an outage**. Route ordering and precedence depend on the API/controller, never guessed from object names or YAML order.

### 13.3. Service Exists With Zero Endpoints

~~~yaml
# Educational example only; do not apply directly to production.
apiVersion: v1
kind: Service
metadata:
  name: payment-api
  namespace: payments
spec:
  selector:
    app: payment-api
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080

# New Pod template:
# labels:
#   app: payment-api
#   track: canary
~~~

If zero eligible `track=stable` Pods exist, this Service ignores `track=canary` Pods even when canary Pods are Running. **Never change selectors to send 100% traffic to canary** merely to populate endpoints; verify rollout strategy and version/data compatibility.

### 13.4. Routing to the Wrong Tenant or Environment

A misconfigured L7 rule can route production traffic to staging or a different tenant's backend. Beyond availability, this risks **data leakage, corrupted orders, or data-residency violations**. Escalate by security/data risk and engage Security/Data/authority owners—do not simply patch the route and close the incident.

## 14. IP Routing, Firewalls, NAT, CNI, and Asymmetry

### 14.1. DNS Works Yet Connections Fail to Arrive

Possible causes:

- VPC/subnet route tables select wrong next hop or blackhole.
- ACLs, security groups, firewalls, NetworkPolicies, or service mesh deny traffic.
- VPN/peering/private-link/border routing broken along source–destination pair.
- NAT gateway or SNAT ephemeral ports/conntrack exhausted.
- Broken CNI overlay/pod IP routing after node upgrades.
- IP version mismatch: AAAA returns IPv6 while the IPv6 path is broken.
- Asymmetric routing causes stateful firewalls to drop return packets.
- Path MTU/fragmentation breaks large payloads only.
- Backend target stopped listening or service changed IPs.

### 14.2. Separating Network from App

| Signal | Indicative Condition | Additional Checks Needed |
| --- | --- | --- |
| DNS returns right IP yet TCP times out | Silent drop via network policy/route/target | Source–destination/port, flow logs, LB listeners |
| TCP refused | No listener or active reject | Backend process/port, firewall behavior |
| TCP succeeds, TLS fails | SNI/cert/mTLS/protocol | TLS logs, certificates, and Host |
| TCP/TLS succeed, app returns 500 | Likely app/dependency fault | Request IDs, traces, databases |
| Only pods on one node/zone drop connections | CNI/node networking/route in failure domain | Node health, network flows, policies |
| Only public clients fail, internal healthy | Edge DNS/LB/WAF/ISP path | Vantage points and ingress logs |

**ICMP ping cannot substitute for TCP/TLS/HTTP checks.** Firewalls often block ICMP while passing app traffic, or allow ICMP while blocking app ports.

### 14.3. Authorized Observation on Linux

~~~bash
# Read-only route and socket inspection from authorized hosts/VMs.
ip route get <destination-ip>
ip -brief address
ss -s

# Check timestamps and interfaces for timeline alignment.
date -Is
ip route
~~~

Never treat modifying cluster-wide routes, firewalls, or CNI config as a first-step experiment. These carry a massive **blast radius**, requiring Network/Platform SMEs, operators, approvals, and rollbacks.

## 15. HTTP 502/503/504: Locating the Status Emitter

5xx codes can be emitted by **edge, gateway, proxy, or application**. Seeing 503 in client logs does not prove the backend returned 503.

| Status | Example LB/Gateway Source | Example Application Source | Verification Test |
| --- | --- | --- | --- |
| **502 Bad Gateway** | Upstream reset connection or invalid response | App explicitly returns 502 by design | Gateway access/error logs, upstream status |
| **503 Service Unavailable** | No healthy targets, open circuit breaker, rate/capacity | App proactively signals overload/dependency down | LB status and app request IDs, target health |
| **504 Gateway Timeout** | Upstream missed proxy timeout | App returns 504 from internal gateway call | Upstream latency, TCP/read timeouts, traces |
| **404 Not Found** | No matching host/path rule | Missing route/handler | Status emitter, Host/path |
| **421/handshake error** | Host/TLS/SNI mismatch in config | Server rejects authority | SNI/certificate/HTTP host, route config |
| **429 Too Many Requests** | WAF/gateway rate limit | API contract/tenant limiter | Rate policies, Retry-After, source headers |

Never crank timeouts way up solely because of 504s: holding connections open longer **exhausts connection pools, threads, FDs, and upstream capacity**. Verify downstream latency and end-to-end timeout budgets.

### 15.1. Correlating Request IDs

When request IDs/trace IDs exist:

1. Locate request at edge/CDN/WAF.
2. Locate matching entry at LB/ingress.
3. Identify selected backend target/version/zone.
4. Locate application span/log.
5. Cross-check DB/queue/downstream if present.
6. Record **the last hop proving the request arrived**.

Absence from app logs may stem from sampling or logging outages; verify logging pipeline health before concluding traffic never reached the app.

## 16. Read-Only Observation Cookbook for DNS, TCP, TLS, and HTTP

Commands below use **example** hostnames, IPs, and endpoints. Run only on authorized systems without creating production transactions. GET `/healthz` must be safe and non-mutating; otherwise use approved synthetics.

### 16.1. Checking Records and Full DNS Status

~~~bash
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME

# Query through an organization-authorized resolver.
dig @192.0.2.53 api.example.com A

# Inspect zone and delegation info.
dig example.com NS
dig example.com SOA
~~~

Record **rcode/answer/TTL/server** from full output. `NOERROR` with an empty answer differs from `NXDOMAIN`—never merge them.

### 16.2. Separating DNS from Direct IP Connectivity

~~~bash
# HTTP GET from an authorized vantage point.
curl --max-time 6 -sS -o /dev/null \
  -w 'http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://api.example.com/healthz

# Pin a documentation IP to test backend path
# while preserving hostname for Host header and TLS SNI.
curl --max-time 6 --resolve api.example.com:443:198.51.100.10 \
  -sS -o /dev/null -w 'http=%{http_code} total=%{time_total}\n' \
  https://api.example.com/healthz
~~~

`curl --resolve` **bypasses normal DNS for `hostname:port` in that test only**, making it useful to isolate DNS vs a specific IP. It **does not** prove all backends are healthy, does not bypass the LB if the IP is the LB frontend, and remains subject to proxies, IPv6, and network policies. Never use it to probe sensitive internal endpoints from unauthorized networks.

### 16.3. IPv4, IPv6, and TLS

~~~bash
# Compare connectivity by address family when networks support both.
curl -4 --max-time 6 -I https://api.example.com/healthz
curl -6 --max-time 6 -I https://api.example.com/healthz

# Inspect TLS handshake/certificate only for authorized endpoints.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -brief
~~~

`curl -I` sends HTTP HEAD; **not all apps handle HEAD identically to GET**. If HEAD differs from GET, do not blame DNS or LB immediately. `openssl` can connect cleanly while **application data still fails**. Never disable TLS verification just to make a test pass.

### 16.4. When DNS Is Failing, What Does a Direct IP Test Tell You?

If DNS returns `SERVFAIL` while `curl --resolve` to the right IP returns healthy app status, you have **strong evidence the fault lies in name resolution/DNS path from that vantage point**. Still verify:

- Is the IP still current and scoped to one zone?
- Do other clients use separate resolvers/caches?
- Do AAAA/IPv6 records return something different?
- Is split-horizon / private DNS view active?
- Does the health endpoint represent transactions and data?

## 17. Kubernetes Service/Ingress and Cloud LB Cookbook

### 17.1. Read-Only Kubernetes Resources

~~~bash
kubectl config current-context

kubectl get services -n <namespace> -o wide
kubectl describe service <service-name> -n <namespace>

kubectl get endpointslices -n <namespace> \
  -l kubernetes.io/service-name=<service-name> -o wide

kubectl get pods -n <namespace> -o wide --show-labels
kubectl describe pod <pod-name> -n <namespace>

kubectl get ingress -n <namespace>
kubectl describe ingress <ingress-name> -n <namespace>

# If cluster supports Gateway API.
kubectl get gateways -n <namespace>
kubectl get httproutes -n <namespace>
~~~

These are **API observation** commands and do not mutate resources. RBAC still applies and sharing annotations/metadata must stay controlled. `Gateway`/`HTTPRoute` may not exist without Gateway API installed.

### 17.2. Investigating LB/Cloud Providers

Cloud APIs differ; no single command fits all. Authorized teams must inspect:

- Frontend IPs/hostnames, listeners, and certificates.
- Target groups, target IPs/ports, and AZ/region.
- Healthy/unhealthy counts over time and transition reasons.
- LB-generated statuses vs upstream/application statuses if separated.
- Request/error/connection metrics, latency, and dropped connections.
- Rule precedence/weights, session stickiness, timeouts, and draining.
- Cloud controller reconciliation events, audit/change IDs, and permissions.
- Quotas, regional capacity, and subnet routes affecting targets.

An LB with ample healthy targets failing on a **specific business path** points to L7 routing/config or application logic—do not blame everything on networking.

## 18. Decision Tree for Locating the Broken Layer

~~~mermaid
flowchart TD
    A["User-facing SLI failing / client cannot connect"] --> B{"Does DNS from failing vantage point respond?"}
    B -- "NXDOMAIN/SERVFAIL/timeout" --> C["Resolver, authoritative, NS, DNSSEC, cache, and DNS policy"]
    B -- "Returns address" --> D{"Does TCP to address/listener succeed?"}
    D -- "No" --> E["IP routes, ACLs/firewalls, LB listener, NAT, network path"]
    D -- "Yes" --> F{"Is TLS handshake with right SNI valid?"}
    F -- "No" --> G["Certificate, trust, SNI, TLS termination/mTLS"]
    F -- "Yes" --> H{"Does LB/Gateway route properly to healthy backends?"}
    H -- "No" --> I["Host/path, target groups, health, Service selectors, endpoints"]
    H -- "Yes" --> J{"Do requests reach app and dependencies?"}
    J -- "No/unclear" --> K["Proxy logs, CNI, ports, policies, request IDs"]
    J -- "Yes" --> L["App logs, traces, DB/queues, SLIs, retries, and data"]
    C --> M["Check multi-vantage evidence and blast radius"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
    M --> N["IC approves safe mitigation + operator + rollback"]
    N --> O["Re-measure user SLIs, data, and capacity"]
~~~

This tree is a **heuristic**, not a replacement for parallel investigation in Sev1. If DNS returns right A yet wrong AAAA, clients behave inconsistently; if TLS succeeds yet L7 routes fail, follow **Host/path** evidence instead of changing IPs.

### 18.1. Dedicated Control-Plane Branch

If DNS/LB/Kubernetes management APIs stop responding while the user-facing data plane stays healthy:

- Determine how long you can go without adding/editing routes, targets, certificates, or backends.
- Check headroom, redundancy, and risk if another target/node fails.
- Freeze non-essential changes; preserve serving data-plane configs.
- Use independent telemetry and provider support.
- Set severity by **resilience risk and commitments**, avoiding unverified user-outage claims.

## 19. Structured Investigation Workflow During Incidents

### 19.1. Phase A – Capture an Impact Snapshot

Record:

- Incident ID, timestamp, timezone, ACK responder, and IC.
- Service/hostname, endpoint/port, environment, region/AZ, and tenant segment.
- SLIs and synthetics by region/ISP/IPv4–IPv6.
- DNS results per resolver, RCODE, TTL, authoritative vs recursive.
- LB frontends, listeners, target health, HTTP status emitters, and route rules.
- Ingress/Gateway/Service/EndpointSlice, Pod versions/zones, and dependencies.
- Recent config changes, operators/approvers, and impact onset time.

### 19.2. Phase B – Falsifiable Hypotheses

| Hypothesis | Supporting Evidence | Next Test | Owner |
| --- | --- | --- | --- |
| Wrong DNS CNAME | Resolvers return alias outside expected backend | Check authoritative, change logs, multiple resolvers | DNS |
| DNSSEC error | Validating resolvers SERVFAIL, non-validating return answers | Inspect DS/DNSKEY/delegation per permissions | DNSSEC SME |
| Broken IPv6 route | `curl -4` OK, `-6` fails from same segment | AAAA, IPv6 listener/route/targets | Network |
| LB lacks healthy backends | Target health drops before gateway 503s | Backend readiness, health checks, and capacity | LB/Platform |
| Wrong L7 host/path route | Internal path OK, public path 404/503 | Gateway logs, Host/path, request IDs | Gateway |
| Wrong Service selector | Ready Pods exist yet EndpointSlice missing | Compare selectors/labels/ports | Platform |
| AZ B network partitioned | Packet loss and errors concentrated in AZ B | Flow logs, network telemetry, cross-zone | Network |
| Slow app/dependency | Requests enter app, DB spans long | DB/server metrics, pools, I/O | App/Data |

### 19.3. Phase C – Select the Lowest-Risk Test

Prioritize **observation, logs, metrics, approved synthetics, and cohort comparisons**. If a state change is required, every change must specify:

1. Hypothesis and supporting evidence.
2. **Blast radius**: hostnames, zones, paths, targets, traffic percentage, tenants.
3. Approver/authority and **one accountable operator**.
4. Canary/gradual rollout scope if supported.
5. Before/after metrics and **stop conditions**.
6. Rollback/fallback plan plus cache/connection bounds.
7. Data, security, and compliance risks.
8. Checkpoint to update IC and stakeholders.

## 20. Mitigation Strategies: DNS, LB, and Routing

### 20.1. Matrix by Failure Mode

| Verified Condition | Candidate Options | Safety Preconditions |
| --- | --- | --- |
| A/CNAME points wrong | Restore right record per change runbook | Check alias/TTL/DNSSEC/views and target health |
| Misconfigured authoritative NS | Sync zone/delegation, contact provider | Avoid split authoritative responses; DNS approval |
| Wrong DNSSEC DS/keys | Recover per DNSSEC/registrar runbook | DNSSEC specialist, protect validation, watch caches |
| Internal resolver failing | Fix forwarders, resolver capacity, or internal failover | Never leak private queries publicly against policy |
| LB targets in failed AZ | Drain/adjust weights carefully | Surviving zones have capacity; avoid session/data breakage |
| Wrong LB listener/certificate | Restore listener/cert/SNI per change log | Valid cert, chain, expiry, rollback, audit |
| Gateway host/path points to wrong backend | Fix rule precedence/route | Prevent production→staging/tenant leaks, check auth/data |
| Wrong Service selector | Restore selector/labels per release contract | Avoid sending 100% traffic to untested canary |
| Broken IPv6 path | Fix IPv6 path or adjust AAAA publishing per policy | Do not assume all clients fall back to IPv4; watch DNS cache |
| NetworkPolicy/firewall deny | Apply narrowest rule change | Security review, source–dest–port check, retest |
| Provider region/AZ degraded | Shift traffic or activate DR policy | Headroom, replication, RPO/RTO, authority |
| LB/controller management down | Keep healthy data plane intact, use prepared fallback | Avoid unobservable changes |
| Backend app/dependency broken | App/Data runbook, retry controls, scale/rollback if valid | Do not just tweak DNS/LB when backends are broken |

### 20.2. Practical Order of Priorities

- **Protect data/tenants/secrets** first if misrouting risks exposure or wrong-tenant writes.
- Reduce user errors via **verified paths** without overloading healthy capacity.
- Never disable rate limits, TLS validation, DNSSEC, WAF, or firewalls globally just to let requests "go through."
- Avoid changing DNS, LB rules, and Service selectors simultaneously unless forced: attribution becomes impossible.
- If DNS caches hold old records, keep old targets serving or use network-side fallbacks per policy.
- If targets handle writes, verify sessions/retries/idempotency and draining before removal.

### 20.3. DNS Failover vs. LB Failover

**DNS failover:** alters answers/weights/records via health/traffic policies; governed by recursive caches, TTLs, client behavior, and active connections. Some clients continue hitting old targets.

**LB target failover:** keeps frontend hostname/IP steady while changing backend targets or weights; still governed by health check intervals, control→data plane sync lag, active connections, and capacity.

Never declare one universally "instant" or "safer." It depends on architecture, failure domain, TTL, LB provider, protocols, and data.

## 21. Capacity and Cascade Risk During Traffic Shifts

Suppose Payment API spans three AZs A/B/C, each handling **400 requests/second** stably at acceptable latency. Current traffic is **1,000 requests/second**.

~~~text
Ideal pre-outage capacity = 3 × 400 = 1,200 req/s
Current traffic           = 1,000 req/s

If AZ B is lost:
Remaining capacity (A+C)  = 2 × 400 = 800 req/s
Capacity shortfall        = 1,000 - 800 = 200 req/s
Shortfall share of load   = 200 / 1,000 = 20%
~~~

**Do not blindly shift all 1,000 req/s onto A+C** when they stably hold only 800 req/s. Scale capacity carefully, shed non-core load, or apply backpressure, retry budgets, or policy-approved degraded mode.

### 21.1. Secondary Effects

- Retries on gateway timeouts amplify backend and DB load.
- LB target rotation causes cache cold starts and broken session affinity.
- DNS cutovers trigger simultaneous client reconnect storms.
- Connection pools, NAT/SNAT ports, TLS handshakes, or DB connections saturate.
- Autoscalers lag due to missing quotas, IPs, image pulls, or broken cloud APIs.
- Healthy zones lack replicas per topology or volume locality.
- Retried queue jobs can duplicate non-idempotent transactions.

### 21.2. Traffic-Shift Guardrails

- **Error rate/latency SLIs** per cohort and service-wide.
- **Healthy target counts** and surviving-zone capacity headroom.
- **Connection/saturation/retry rates** and downstream DB metrics.
- **Transaction correctness**, queues/backlog, and data reconciliation.
- **TLS errors** or IPv6/ISP-specific failures post-change.
- **Rollback conditions**, stop thresholds, and operator.
- **Critical alerting** remains active, never silenced during the incident.

## 22. Integrated Case Study: DNS Updated Right Yet Checkout Still Fails

**Hypothetical scenario:** Checkout API uses `checkout.example.com` CNAMEd to a production LB frontend. The platform runs multi-AZ with a separate DNS provider. The team updated the LB backend target group while preparing a controlled DNS cutover to a new frontend. During peak hours, many customers report checkout 503s/timeouts.

### 22.1. Illustrative Timeline

| Time ICT | Observations | Decisions/Hypotheses |
| --- | --- | --- |
| **09:00** | Approved DNS/LB change; baseline synthetics healthy | Record prior records, TTLs, LB targets, SLIs |
| **09:04** | Authoritative CNAME switches to new frontend | Do not assume all resolvers updated |
| **09:07** | Some resolvers return old CNAME, others new | Segment caches/resolvers, record TTL/RCODE |
| **09:10** | Checkout success drops for some ISPs, HTTP 503 rises | Primary ACKs, service owner measures customer impact |
| **09:12** | Clients hitting new frontend succeed on TCP/TLS | DNS/TLS to frontend is not the sole issue |
| **09:14** | New LB reports few healthy targets in AZ B | Inspect health checks, target registration, zones |
| **09:17** | New gateway rule routes `/checkout` to unready `canary` backend | Suspect host/path/target-group config |
| **09:20** | IC opens incident, splits DNS/LB/Platform/App/Data | Prevent multiple teams editing configs concurrently |
| **09:24** | Team verifies old stable backend retains limited headroom | Consider canary/monitored route/weight rollback |
| **09:30** | Partial traffic shifted back to stable backend per approval | Monitor caches plus both old/new frontends |
| **09:37** | 503s drop while retry queue rises | Mark mitigated; Data owner reconciles |
| **10:05** | Multi-ISP/IPv4–IPv6 synthetics improve; some DNS caches still stale | Do not decommission old frontend yet |
| **10:30** | Transactions, backlog, and capacity meet hypothetical criteria | IC considers recovery per policy |
| **Next shift** | Plan failback/cleanup of LB rules, DNS TTL, and verification | Handover with ACK, owners, and checkpoints |

The scenario and timestamps are **fictional for training**, representing no real SLA or incident.

### 22.2. Why Is "`dig` Shows New IP" Not Enough?

An admin laptop querying one resolver only proves **that resolver returned that answer right then**. Some customers stay on the old CNAME due to TTLs, DNS caches, split views, or persistent open connections. Observe:

- Vantage points across multiple resolvers/client segments.
- LB traffic hitting both old and new frontends.
- CNAME/A/AAAA per view.
- Gateway routes and target health on the new frontend.
- User-facing SLIs, not merely `dig` output.

### 22.3. Why Is "New LB Has a Few Healthy Targets" Not Enough?

If `/checkout` routes to canary and only a few canary Pods are Ready without sufficient capacity, the LB shows healthy targets yet the API still returns 503s. Compare Host/path rules, Service selectors, EndpointSlices, versions, and per-route SLIs.

### 22.4. What If Rollback Is Unavoidable?

**DNS rollback** also faces TTL/caching and cannot drop active connections to the new frontend. It may be safer to **restore routes/target groups on the new frontend** so both old and new clients are served cleanly—only if networking, capacity, permissions, and architecture permit. The IC and owners pick the lowest-blast-radius path with before/after telemetry and rollback.

### 22.5. Post-Mitigation Data Risk

Timed-out checkout requests may have committed. When clients retry through the new or stable frontend, systems must reconcile **idempotency keys, session consistency, transaction states, and queue backlogs**. Never declare "100% recovered" simply because HTTP 503s dropped for a few minutes if data remains unverified.

## 23. Additional Failure-Mode Case Studies

### 23.1. DNSSEC SERVFAIL on Only a Subset of Resolvers

**Facts:** After migrating authoritative DNS, validating resolvers return SERVFAIL while non-validating resolvers still return A records. Divergence began after editing NS/DS.

**Discrimination:** Inspect parent delegation, DS/DNSKEY/RRSIG, and zone signing per permissions. Do not just tweak A records or restart apps.

**Mitigation:** DNSSEC/registrar SME follows approved key/DS/delegation repair runbooks while monitoring both authoritative and recursive caches. Never instruct users broadly to disable DNSSEC validation.

### 23.2. Wrong AAAA While IPv4 Stays Healthy

**Facts:** IPv4 clients succeed; IPv6 clients time out on the same hostname. DNS returns a valid A record while AAAA points to an IP without an active listener/route.

**Discrimination:** `dig A` and `AAAA`, `curl -4`/`-6` from vantage points, IPv6 LB listener/cert/routing.

**Mitigation:** Restore the IPv6 path or adjust AAAA publishing per change policy, accounting for caching and client behavior; never assume Happy Eyeballs fallback saves every user.

### 23.3. Gateway Returns 404 After Path Rule Update

**Facts:** Direct backend returns 200 on test endpoint, gateway returns 404 on new hostname; only `/v2/payments` fails.

**Discrimination:** Request IDs and gateway logs reveal wrong route precedence or rewrite. DNS/TCP/TLS to gateway all succeed.

**Mitigation:** Fix host/path rules with authorization and canary rollout; do not alter global DNS or restart the cluster.

### 23.4. LB Has Healthy Targets Yet Wrong Tenant

**Facts:** Header/host gateway rule sends production requests to another tenant's backend, returning HTTP 200 with wrong data.

**Discrimination:** Traces, route matches, tenant identity, and data-level authorization.

**Mitigation:** Immediately isolate the bad route, engage Security/Data owners, preserve evidence, and assess notification obligations. **HTTP 200 does not mean the incident is resolved.**

### 23.5. Both DNS and LB Healthy Yet Asymmetric Network Routing

**Facts:** DNS returns right IP, LB listener is active, one subnet suffers TCP timeouts; flow logs show requests arriving yet replies miss the stateful device/return path.

**Discrimination:** Route tables, NAT, firewall state, source/destination pairs, and vantage points. Do not blame the app when requests never enter the app.

**Mitigation:** Network SME narrows route/peering/firewall fixes, monitors TCP flows, and prepares rollback; never open firewalls globally.

## 24. Communicating When Root Cause Is Unclear

### 24.1. Stakeholder Update Template

> **[INC-EXAMPLE-510 | Checkout API | 09:22 ICT]** We are investigating elevated checkout transaction failures for a subset of customers. We verified DNS and gateway paths return divergent outcomes across access points, while one LB backend pool lacks healthy capacity. The team is verifying links between DNS/LB changes and app routing; final root cause is unconfirmed. IC has assigned DNS, Network/Platform, and Application teams to run discriminating checks, while Data team tracks timed-out transactions and retries. Next update per announced schedule.

### 24.2. Provider Support Notice Template

> **[Platform/DNS/LB support]** Incident INC-EXAMPLE-510: a subset of recursive resolvers return divergent DNS answers while the new LB frontend logs backend errors on `/checkout`. Attached UTC-offset timestamps, RCODE/TTL, request IDs, and target health via secure channel. Requesting assistance confirming DNS propagation/provider scope, listener/target states, and recent control-plane changes. We are maintaining safe mitigations on our side.

Never place secrets, tokens, customer data, or sensitive internal details in unauthorized support tickets.

### 24.3. Explicitly Stating Certainty Levels

- **Observed:** "DNS resolver X returns A while Y returns a different AAAA."
- **Strong evidence:** "Errors appear only on the IPv6 path from these measurement points."
- **Investigating:** "Possibly an IPv6 listener or per-AZ route issue."
- **Unverified:** "Whether the DNS change is the sole cause."
- **Ruled out within scope:** "TLS handshake succeeded against the test IP from location A."

Never promise recovery ETAs without evidence; publish **the next update timestamp** and customer risk in plain language.

## 25. Copyable and Adaptable Markdown Runbook

~~~markdown
# DNS / LB / Routing incident runbook — <service/environment>

## 1. Intake and Impact
- Alert/Incident ID, severity, timestamp/offset:
- Service, hostname, protocol, port, endpoint:
- User journeys, success rate, latency, client segments:
- IC, technical lead, primary/backup, communication channels:
- Data risks, timed-out transactions, retries/backlog:

## 2. DNS Snapshot
- Public/private zone, registrar/authoritative provider:
- Record types: A/AAAA/CNAME/NS/DS, answers, and TTLs:
- RCODE (NOERROR/NXDOMAIN/SERVFAIL/REFUSED/timeout):
- Recursive resolvers + locations/vantage points:
- DNSSEC/negative cache/split-horizon if relevant:
- Recent changes, approvers, rollback plan:

## 3. Network and TLS
- Destination IP, source network/AZ/client type:
- TCP connect/refused/timeout and routes/firewalls:
- TLS SNI/certificate/termination/expiry:
- IPv4 vs IPv6, NAT/conntrack/IP paths:
- Independent observations and data limits:

## 4. Load Balancer
- Frontend/listener/target group, region/AZ:
- Health check rules and healthy/unhealthy targets:
- LB-generated status, upstream status, and request IDs:
- Target ports, draining, stickiness, active connections:
- Surviving zone capacity, traffic weights, quotas:

## 5. Gateway/Ingress/Service
- Host/path/priority/rewrites, API version:
- Ingress/Gateway controller reconciliation:
- Service selector, Pod labels, ports/targetPort:
- EndpointSlice addresses/conditions/zones:
- App logs, distributed traces, downstream data:

## 6. Hypotheses and Decisions
| H | Hypothesis | Evidence | Discriminating Test | Owner | Result |
| - | - | - | - | - | - |
| H1 | ... | ... | ... | ... | ... |

- Selected option, expected result:
- Authority/approver and one operator per change:
- Blast radius, canary, stop conditions, rollback:
- Session/TTL/cache and data-correctness guardrails:

## 7. Recovery Verification
- User SLIs, multi-resolver/ISP/IPv4–IPv6 synthetics:
- DNS RCODE/answers/TTL, traffic to old/new targets:
- LB/gateway routes, target health, and backend capacity:
- TLS, app/business transactions, DB/queues/backlog:
- Sufficient observation window per policy, recovery owner:
- Open work/failback, update checkpoints, and handover ACK:

## 8. Post-Incident
- Timeline, verified facts/disproved hypotheses:
- Root/contributing factors, blameless postmortem:
- Record/config reviews, IaC tests, canaries, and drills:
- Owners, deadlines, retest evidence:
~~~

This template uses placeholders for tools and addresses and contains no secrets. Teams should attach authorized dashboard/runbook URLs and adapt to their providers.

## 26. Pseudo-Policy for Guardrails and Drills

~~~yaml
# PSEUDO-POLICY — for learning only, do not deploy directly.
service_id: checkout-api-production
module: DEVOPS_INCIDENT_MANAGEMENT
chapter: su_co_nen_tang
support: "24x7"

detection:
  user_journey_sli: true
  dns_by_multiple_resolvers_and_locations: true
  monitor_a_and_aaaa: true
  monitor_rcode_and_authoritative_health: true
  lb_target_health_by_zone: true
  track_gateway_generated_vs_upstream_status: true
  track_ingress_service_endpointslice: true
  independent_synthetic_when_management_api_fails: true

triage:
  record_timestamp_with_offset: true
  identify_host_path_protocol_and_port: true
  preserve_request_and_change_ids: true
  separate_recursive_from_authoritative: true
  separate_control_plane_from_data_plane: true
  document_hypotheses_and_disproving_evidence: true

incident_command:
  activate_by_customer_impact: true
  qualified_primary_and_backup: true
  functional_specialists: [dns, network, lb, platform, application, data]
  authority_for_cross_region_or_data_risk: true
  keep_new_critical_alert_coverage: true

safety:
  read_only_first: true
  protect_dnssec_tls_waf_and_network_policy: true
  validate_capacity_before_traffic_shift: true
  respect_ttl_cache_and_active_sessions: true
  protect_idempotency_and_transaction_correctness: true
  require_approval_operator_guardrail_and_rollback: true

recovery:
  verify_business_transactions: true
  verify_multiple_client_segments_and_ip_families: true
  verify_data_queue_and_capacity: true
  preserve_old_target_until_safe_decommission: true
  separate_failback_from_mitigation: true
  postmortem_and_drill_retest: true
~~~

## 27. DNS, LB, and Misrouting Drill Matrix

Tests must take place in **tabletop, sandbox, staging, or explicitly approved production environments** with bounded blast radius and stop controls. Never induce real DNS outages to test readiness, especially on public domains.

| ID | Scenario | Pass Criteria |
| --- | --- | --- |
| **DL01** | CNAME points to old frontend | Compare authoritative, recursive TTLs, and old/new traffic |
| **DL02** | NXDOMAIN before record creation | Recognize negative caching and update conditions |
| **DL03** | NOERROR with empty A/AAAA | Do not confuse NODATA with NXDOMAIN |
| **DL04** | SERVFAIL on validating resolvers after NS edit | Inspect DNSSEC chain/DS and escalate |
| **DL05** | One authoritative NS returns different answer | Spot inconsistency without concluding from one resolver |
| **DL06** | Internal DNS returns private IP, public returns public IP | Separate valid vs invalid split-horizon by design |
| **DL07** | IPv4 healthy, IPv6/AAAA broken | Separate record types and paths via `curl -4/-6` |
| **DL08** | Cache TTL lingers post-rollback | Do not promise instant propagation; retain old targets |
| **DL09** | Client keeps HTTP2 connection open after DNS change | Distinguish DNS caches from active connections |
| **DL10** | Internal resolver overloaded | Apply fallback/scope policy without leaking private queries |
| **DL11** | DNS UDP succeeds yet TCP/53 blocked | Identify conditional DNS response/transport issue |
| **DL12** | DNS resolves yet TCP times out | Investigate listeners/routes/firewalls instead of editing records |
| **DL13** | TCP succeeds, TLS cert mismatch | Check SNI/SAN/chain/termination |
| **DL14** | TLS passthrough hits wrong backend | Identify SNI/backend cert and LB mode |
| **DL15** | LB target unhealthy post-deploy | Compare health probes, readiness, ports, and zones |
| **DL16** | LB healthy yet checkout transactions fail | Synthetics/data checks block premature recovery |
| **DL17** | LB 503 due to empty target group | Identify gateway-generated 503, not app bug |
| **DL18** | App explicitly returns 503 | Request ID proves traffic entered handler |
| **DL19** | LB 504 due to slow backend DB | Traces/DB metrics inspected; avoid blind timeout increases |
| **DL20** | LB/ingress path rewrite wrong | Pinpoint host/path/precedence via logs |
| **DL21** | Service selector mismatches Pod labels | EndpointSlice proves missing valid backends |
| **DL22** | Wrong Service `targetPort` | Compare ports/protocols and Pod listeners |
| **DL23** | Gateway API not installed | Do not mistake `resource not found` for an outage |
| **DL24** | NetworkPolicy denies only one namespace | Read source/destination/port, apply narrow fix |
| **DL25** | Asymmetric route across stateful firewall | Network SME separates forward/return paths |
| **DL26** | NAT/SNAT exhausts ephemeral ports | Detect connection exhaustion rather than DNS failure |
| **DL27** | AZ B LB targets fail while A/C have capacity | Canary traffic shift with SLI guardrails |
| **DL28** | Surviving AZs short 20% capacity | Avoid blind full shift; apply backpressure |
| **DL29** | Health probe too shallow | End-to-end health/SLIs and data checks reveal failure |
| **DL30** | Draining targets with long gRPC/WebSockets | Avoid abruptly severing sessions/writes |
| **DL31** | DNS failover points to region lagging on data replication | RPO/RTO and authority escalation stop unsafe failover |
| **DL32** | Public LB routes to staging/wrong tenant | Treated as critical security/data incident |
| **DL33** | DNS provider management API down, data plane healthy | Preserve config and monitor independently |
| **DL34** | One ISP's SLIs fail, internal synthetics healthy | Segment vantage points and resolvers |
| **DL35** | Alert paging relies on broken DNS | Use independent emergency channels and no-ACK |
| **DL36** | Two concurrent incidents while IC busy | Backup catches new critical alert, clear role split |
| **DL37** | DNS and LB edits overlap | Timeline/evidence separates effects, halting chaotic further edits |
| **DL38** | HTTP success returns while queue awaits reconciliation | Mark mitigated only; recovery needs data owner |
| **DL39** | DNS reverted yet clients still hit old IP | Account for TTL/caches/old targets without misdiagnosing |
| **DL40** | Shift handover while DNS remains unstable | Read-back, owners for old/new targets, and review checkpoint |
| **DL41** | WAF/gateway 429 vs LB 503 | Pinpoint emitter without blindly disabling protection |
| **DL42** | Cert renewal breaks chain during peak | TLS test and authorized cert rollback |
| **DL43** | Health check rule change causes flapping | Identify thresholds and false positives before tuning |
| **DL44** | New region hits quota/IP cap during failover | Capacity/quota checks block blind traffic shift |
| **DL45** | Synthetic HEAD check fails while GET succeeds | Distinguish HTTP method semantics and test design |

### 27.1. Mandatory Evidence When Assessing Drills

- Scenario, service, environment, **permissions, and scope**.
- DNS RCODE/answers/TTL, record type, authoritative/recursive, resolvers, and vantage points.
- TCP/TLS/HTTP results, Host/path, request IDs, IPv4/IPv6.
- LB listeners, target health, rules/weights, zones, active connections.
- Service/EndpointSlice/Pods if relevant, user SLIs, and transaction correctness.
- ACK responder, IC, technical lead, SMEs, and decision log.
- Authorized state changes, operators/approvers, guardrails/rollbacks.
- PASS/FAIL/BLOCKED with reasons, remediation owner, and retest date.

### 27.2. Drill Safety Principles

Never send emergency pages to people unaware they are in a drill; never embed real accounts/secrets in scripts; never alter public NS/DS/routes for tests without an approved plan. If a real incident begins, **abort the drill and prioritize real response**.

## 28. Metrics for Evaluating Response Capability

| Metric | Purpose | Limitations |
| --- | --- | --- |
| **DNS resolution success/RCODE share** | Catch NXDOMAIN, SERVFAIL, timeouts by resolver/location | Single-resolver checks hide segmented faults |
| **DNS answer divergence** | Compare answers across authoritative, recursive, and views | Split-horizon may be intentional |
| **Time to detect user impact** | Measure detection via end-to-end SLIs | Monitoring may share failure domain |
| **Qualified ACK/engagement time** | Confirm capable responder started triage | Delivered is not ACK |
| **Time to isolate broken hop** | Time to evidence separating DNS/TCP/TLS/LB/app | Do not demand instant final root cause |
| **LB healthy target capacity** | Assess traffic capacity per zone | Health checks do not replace business SLIs |
| **Gateway-generated error share** | Separate proxy vs backend errors | Requires implementation-specific logs/headers |
| **TLS handshake/cert validity failures** | Spot trust/SNI/expiry issues | One vantage point does not represent all clients |
| **Traffic distribution drift** | Spot misrouted regions/AZs/tenants | Intentional routing needs baselines |
| **Post-change error/latency** | Measure canary and rollback guardrails | Lagged by caches/persistent connections |
| **Time to mitigation** | When customer impact drops per criteria | Not when new record is saved |
| **Time to verified recovery** | When DNS/LB/app/data/backlog meet thresholds | Often lags behind mitigation |
| **Open-work closure with retest** | Confirm open risks got fixed | Closed ticket alone does not prove successful retest |
| **Critical routing drill coverage** | Ensure failure modes have drills | High test count alone does not guarantee quality |

### 28.1. Do Not Optimize the Wrong Metric

- Cranking health check intervals ultra-short can cause target flapping.
- Setting TTLs very high cuts DNS queries yet slows cache failover.
- Setting TTLs ultra-low increases query load without expiring existing caches immediately.
- Shifting 100% traffic to surviving zones can spike errors from overload.
- Making the gateway always return 200 never fixes broken transactions or data.
- Closing incidents immediately after editing a DNS record ignores cached clients.

## 29. Blameless Postmortems and Preventive Improvements

### 29.1. Questions to Answer

1. Which customers were impacted, where, and over which connection types?
2. Did the fault start in DNS, TLS, LB targets, L7 rules, Service discovery, or backend? Evidence?
3. How many client cohorts hit stale A/wrong AAAA/negative caches or persistent connections?
4. Why didn't change reviews catch the wrong CNAME/record/view/DS/NS/rule?
5. Did health checks reflect **business user journeys**?
6. Was there insufficient healthy-zone capacity or missing N-1 load tests?
7. Did concurrent DNS and LB edits complicate diagnosis?
8. Did tracing/logging preserve **request IDs across edge→LB→backend**?
9. Did rollback plans account for TTLs, caches, draining, and idempotency?
10. Were there no-ACK gaps, wrong service owners, or missing DNS edit access?
11. Were there timed-out transactions needing reconciliation or cross-tenant misrouting?
12. Which action items have owners, deadlines, and **retest verification**?

### 29.2. Action Items Table

| Finding | Improvement | Pass Evidence |
| --- | --- | --- |
| Authoritative and registrar delegation mismatched | IaC/CI checks on NS/DS/zone provider contracts | DNS delegation/DNSSEC drill |
| CNAME switched before LB had enough capacity | Change gates verifying frontends/TLS/targets/SLIs | Canary test prior to DNS cutover |
| IPv4-only synthetics | Add multi-region/ISP IPv4+IPv6 synthetics | Wrong-AAAA drill |
| Wrong host/path routing | Lint Gateway/Ingress rule precedence, contract tests | Endpoint and tenant-isolation test |
| Health probe only checks TCP | Add journey synthetics and backend dependency signals | Simulate DB unavailable |
| DNS rollback lacked cache plan | Dual-serving/old-target retention, TTL pre-planning | Long-TTL client cache drill |
| No retry reconciliation | Idempotency/reconciliation runbook | Committed-timeout test |
| Nobody authorized for off-hours registrar edits | Qualified on-call/backups, audited break-glass | DNS-provider-access-unavailable drill |
| Long incident dropped coverage on other alerts | Coordinate responder relief and fallbacks | Concurrent-Sev1s drill |
| Missing request IDs between LB and app | Standardize trace correlation and log access | LB-503 vs app-503 drill |

**Postmortems do not hunt for someone to blame** for editing DNS or picking an imperfect step under stress. They analyze systemic conditions—**missing review gates, missing staging, permissions, observability, canaries, DR/capacity models, and shift handovers**—and make the safe path easy to follow.

## 30. Scenario Exercise: One 503 Error Across Three Different Layers

### 30.1. Facts

Production Payment API uses hostname `pay.example.com`, two LB frontends in AZ A/B, and runs on Kubernetes. Customers report errors starting at **10:20 ICT**. Simulated facts:

- Authoritative DNS returns the new LB frontend CNAME; recursive resolver R1 still serves the old answer with remaining TTL, while R2 returns the new answer.
- `dig A` succeeds, yet some `dig AAAA` queries in client segments point to a non-serving IPv6 route.
- `curl -4` to the hostname from vantage point M succeeds; `-6` times out.
- The new LB frontend has fewer healthy targets than expected.
- Gateway logs show `/payments` routing to Service `payment-canary`.
- Canary Pods are `Running` yet unready in AZ B.
- The stable Service still has healthy backends with limited headroom.
- Some checkout clients timed out and retried; transactions may have committed.
- DNS control plane works, yet older clients stay on the old frontend via keep-alive.

### 30.2. Questions

1. What data should determine severity instead of counting wrong DNS records?
2. Why do divergent CNAMEs on R1 and R2 not prove authoritative DNS is broken?
3. Does a successful `dig A` completely rule out DNS faults? Why or why not?
4. What issue does healthy `curl -4` alongside timed-out `-6` suggest?
5. Does clean TCP/TLS to the new LB prove the checkout path is healthy?
6. How do you verify whether 503s were emitted by the gateway or the application?
7. Why can `Running` yet unready Pods starve the LB of backends?
8. Which rule types could mistakenly select Service `payment-canary`?
9. Should all DNS be immediately reverted to the old frontend? What must be weighed?
10. If stable backends only hold 70% of peak traffic, should 100% be shifted to stable?
11. Which test isolates DNS routing from a specific backend IP?
12. Why doesn't lowering TTL mid-incident switch every client immediately?
13. When must Security/Data owners join beyond DNS/LB/Platform?
14. Which criteria prove **mitigated**, and what more is needed for **recovered**?
15. Name five drills to add to the change process.
16. Write a handover summary if the incident continues across a primary shift change.

### 30.3. Suggested Solution Guide

**1.** User-facing success rate, latency, affected regions/ISPs/IPv4–IPv6, failed transaction rate, and data-correctness risk per severity policy.

**2.** Recursive caches have TTLs, stale responses, or distinct policies; inspect authoritative answers, RCODEs, TTLs, views, and change timelines per resolver.

**3.** No. `A` covers only IPv4 answers from that resolver/vantage point; AAAA, CNAME chains, DNSSEC, caches, split-horizon, and other resolvers may still fail.

**4.** Suggests AAAA pointing to an unhealthy IPv6 frontend, broken IPv6 listener/route/firewall, or network path fault from that vantage point. Verify records, listeners, and routes without assuming one cause.

**5.** No. Health targets, host/path rules, Service/Pod readiness, app logic, databases/queues, and data still remain unverified.

**6.** Correlate request IDs, gateway-generated vs upstream HTTP statuses, LB access/error logs, and app traces for the same requests.

**7.** Kubernetes readiness governs whether Pods qualify as Service backends; inspect labels, Service selectors, EndpointSlice conditions, and LB target registration.

**8.** Host, exact/prefix paths, methods/headers, route precedence, rewrites, weights, canary policies, or other Gateway/Ingress rules. Check controller-specific precedence rather than guessing.

**9.** Do not revert blindly. DNS reverts face caches/active connections; confirm old frontend retains capacity/TLS/data, and consider fixing routes on the new frontend to serve both old and new clients cleanly.

**10.** No—it will overload stable backends. Evaluate capacity, backpressure, shedding non-core load, or other approved canary targets.

**11.** `curl --resolve` keeping hostname/SNI intact against a pinned destination IP within authorized access. Results apply only to that tested IP and vantage point.

**12.** Old caches hold prior TTLs; OS/runtime caches and open TCP/HTTP2 connections also keep using old destinations.

**13.** If production routes hit staging/another tenant risking exposure/corruption; or timed-out payments retried risking duplicates/lost transactions.

**14.** Mitigated: user SLIs drop errors per defined criteria. Recovered: SLIs stable long enough, multi-resolver/client DNS, IPv4/IPv6, LB/routes/targets, and data correctness/backlog meet thresholds, with owners on open risks.

**15.** Pick DL02, DL04, DL07, DL17, DL20, DL28, DL30, DL32, DL38 or equivalent; must span caches, DNSSEC, IPv6, L7 routing, capacity, and data.

**16.** Hand over incident/severity, RCODE/TTL/resolvers, old/new frontends, LB targets, canary/stable capacity, changes/guardrails, unknowns, DNS/LB/App/Data owners, alert new-primary/backup coverage, incoming ACK, and next update time.

### 30.4. Evaluation Criteria

- Does not treat one `dig` or one healthy target as proof the whole service is healthy.
- Separates DNS caches, IPv4/IPv6, TLS, L4/L7, and Service backends.
- Designs safe control tests specifying source/time/hostname/IP/port.
- Never shifts traffic past capacity or ignores sessions/data correctness.
- Maintains Incident Command, operators, approvals, stop/rollback, and proper handovers.
- Verifies recovery through users **and data**, not merely config edits.

## 31. On-Call Checklist for DNS, LB, or Routing Incidents

### Scoping and Evidence

- [ ] Incident/alert ID, ACK responder, severity, timestamp, and IC (if warranted) recorded.
- [ ] SLIs/user journeys, regions, ISPs, tenants, and client IPv4/IPv6 verified.
- [ ] Hostname/record types, authoritative/recursive DNS, RCODE, TTL, and answers recorded.
- [ ] NXDOMAIN, NODATA, SERVFAIL, REFUSED, and timeouts distinguished.
- [ ] DNSSEC/delegation/negative cache/split-horizon inspected when indicated.
- [ ] DNS returning right IP never substituted for TCP/TLS/HTTP checks.
- [ ] Independent vantage points and divergent results timestamped together.
- [ ] Control plane and data plane assessed separately.

### LB, Routing, and Backends

- [ ] Frontends/listeners, TLS termination/SNI/certs, and target groups accurate.
- [ ] Healthy targets by AZ/region, health probes, and backend ports verified.
- [ ] LB-generated vs upstream statuses separated via logs/request IDs.
- [ ] Host/path/weight/rewrites and API Gateway/Ingress/Gateway rules compared.
- [ ] Service selectors, Pod labels, EndpointSlices, and readiness match.
- [ ] Network routes/firewalls/CNI/NAT/SNAT checked on TCP timeouts.
- [ ] Cross-zone/region traffic shifts account for capacity, quotas, and downstream systems.
- [ ] Client sessions, TTLs, and connection draining included in plans.

### Actions and Safety

- [ ] DNS, LB/Network, Platform, App, Data, and communications owners assigned as needed.
- [ ] NS/DS/DNSSEC or global routes never altered without approval and runbooks.
- [ ] TLS validation, WAF, firewalls, rate limits, or DNSSEC never disabled broadly.
- [ ] 100% traffic never shifted onto unverified or under-provisioned targets.
- [ ] Avoid simultaneous multi-layer edits unless required; decisions logged in timeline.
- [ ] Every change has one operator, blast radius, canary, guardrails, stop conditions, and rollback.
- [ ] Paging/communication channels exist independent of the broken DNS/LB.
- [ ] Across shift changes, IC/technical lead/responders perform read-back/ACK and backups remain ready.

### Verification and Improvements

- [ ] Multi-vantage/ISP/IPv4–IPv6 synthetics and user SLIs meet criteria.
- [ ] DNS answers/TTL/RCODE and traffic across old/new frontends monitored.
- [ ] LB/target/Service routes accurate and surviving zones retain spare capacity.
- [ ] TLS, end-to-end transactions, idempotency, data, and backlog verified.
- [ ] Failback/decommissioning of old targets has its own plan and owner.
- [ ] Communications state knowns/unknowns without guessing ETAs.
- [ ] Postmortem focuses on systemic conditions, producing tickets and retests.
- [ ] Incident never closed merely because a new DNS record appeared or LB dashboards turned green.

## Summary

Responding to DNS, load balancer, and misrouting incidents requires **separating multiple independent yet interconnected layers**. DNS can return the exact right record while TCP/TLS or LB routes fail; LBs can report healthy while transactions fail; Kubernetes Services can exist while selecting zero backends; record edits may not reach every client due to TTLs, caches, and persistent open connections.

A reliable workflow is **measure user impact → map request path → gather DNS evidence across multiple resolvers/vantage points → inspect TCP/TLS/LB/Ingress/Services → correlate apps and data → Incident Command selects guarded mitigations → verify SLIs, traffic, transactions, and capacity → handover/failback → blameless postmortem**. When operations teams preserve per-hop evidence and drill caches, DNSSEC, IPv6, health checks, route rules, and post-failover overload, they recover faster and more accurately without compounding incidents by editing the wrong layer.
