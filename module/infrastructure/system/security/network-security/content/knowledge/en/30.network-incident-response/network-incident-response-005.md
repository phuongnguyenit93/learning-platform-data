# Blocking IOCs at DNS, firewall, and proxy: multi-layer containment in network incident response

A SOC detects a corporate workstation repeatedly querying `beacon.bad.example.test` and attempting to connect to an unapproved IP address. The response team may want to block immediately to sever command-and-control (C2), yet an overly broad decision—such as blocking an entire CDN provider IP range just because one domain was abused—can take down hundreds of legitimate services. Conversely, blocking only a domain at DNS fails if the malware already knows the IP address or uses its own resolver.

The core challenge is not merely *"adding an IOC to a blocklist,"* but **blocking the exact behavior at the right enforcement points—fast enough to reduce harm, backed by evidence, with a rollback plan, and without losing control over business operations**.

An **Indicator of Compromise (IOC)** is a clue that can aid in detecting past or ongoing compromise: a domain name, IP address, URL, certificate fingerprint, file hash, process artifact, or combination of attributes. Within this lesson, we focus on IOCs **usable at DNS, firewalls, and proxies**—such as FQDNs, IPv4/IPv6 addresses, destination ports/protocols, URLs/hosts, and connection characteristics.

This lesson belongs to the **Network Incident Response** chapter of the **SECURITY_NETWORK_SECURITY** module. Skills in segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, cloud, network telemetry, packet analysis, and threat modeling come together here to execute **evidence-based network containment**, without mistaking indicator blocking for malware eradication.

After this lesson, you will be able to:

1. Distinguish **IOCs, indicators of attack (IOAs), detection, containment, eradication, and recovery**.
2. Verify provenance, freshness, confidence, context, and **false-positive** risk before blocking.
3. Map each IOC type to **DNS resolvers/RPZ, egress/ingress firewalls, and secure web proxies** with matching enforcement capabilities.
4. Design blocking policies scoped by **workload/user, destination, port, protocol, expiration, and blast radius** instead of uncontrolled broad allows/denies.
5. Understand the differences among **DNS name, resolved IP, SNI, HTTP Host, CONNECT authority, URL path, and TLS identity**.
6. Check bypasses via **DNS caches, hardcoded IPs, DoH/DoT, QUIC/HTTP/3, VPNs, NAT, IPv6, cloud private endpoints**, and already-established connections.
7. Set up canary rollouts, run **blocked-path negative tests and business-positive controls**, inspect policy/log hits, and execute rollbacks.
8. Coordinate IOC blocks with host investigations, credential revocation, EDR, IAM, and application authorization.
9. Build emergency playbooks, safe automation criteria, expiry/review lifecycles, and post-incident reviews.

> **Practice boundaries:** Domains like `example.test` and documentation ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are illustrative only. Never deploy fictional indicators into production policies. Never probe real malicious infrastructure, never deploy network blocks outside authorized scope, and never publish sensitive investigation data or credentials.

## 1. Why block IOCs during incident response?

### 1.1. What do IOC blocks aim to achieve?

Potential objectives include:

- **Sever C2 communications:** stop infected hosts from receiving commands or reporting status externally.
- **Curb exfiltration:** block destinations confirmed as data egress channels.
- **Limit payload downloads:** prevent access to domains/URLs distributing malware or phishing.
- **Contain the incident:** block lateral movement paths toward specific targets.
- **Buy investigation time:** hinder ongoing attacker actions while the SOC determines scope.
- **Protect unaffected machines:** reduce the chance of additional hosts reaching infrastructure assessed as malicious.
- **Generate monitoring signals:** track which sources continue attempting to reach blocked indicators.

**Blocking an IOC does not by itself remove persistence, clean malware, revoke exposed tokens, patch vulnerabilities, or guarantee data was not taken.** It is a **containment** action that typically pairs with host isolation, EDR, and identity response.

### 1.2. Placing IOC blocks in the response lifecycle

```mermaid
flowchart LR
    A["Detect signal"] --> B["Verify IOC + scope"]
    B --> C["Assess risk & approve"]
    C --> D["Contain: DNS / Firewall / Proxy"]
    D --> E["Verify ALLOW/DENY + telemetry"]
    E --> F["Investigate & eradicate root cause"]
    F --> G["Recover, monitor & expire rule"]
    G --> H["Post-incident review, update detections"]
```

During an urgent incident, containment may roll out **before full root cause is clear**, provided **rationale, scope, owner, deadline, and rollback** are recorded. You do not need a final malware verdict to block a clearly evidenced harmful endpoint; however, ignoring shared hosting/CDN context can make the action overly broad.

### 1.3. IOCs differ from IOAs

| Indicator type | Example | Value | Limitations |
|---|---|---|---|
| **Domain IOC** | `beacon.bad.example.test` | Blocked via DNS/proxy hostname | Domain rotation, caches, direct IP, or DoH bypass |
| **IP IOC** | Confirmed C2 host IP | Blocked at L3/L4 firewall | Cloud IPs may be shared or reallocated |
| **URL IOC** | `https://portal.example.test/login-fake` | Proxies/browsers/email security can block granularly | HTTPS path encrypted unless TLS-inspected |
| **File hash IOC** | Payload SHA-256 | Endpoint/EDR artifact checks | Cannot be blocked directly by DNS/firewalls |
| **TLS certificate fingerprint** | Cert or key hash in context | Endpoint/proxy/cert telemetry if available | Cert rotation; many handshake fields encrypted |
| **IOA / behavioral** | New service account calling 100 admin endpoints | Catches variants lacking static IOCs | Needs baseline/context; prone to false positives |

An IOC is **suggestive evidence**, not an independent verdict. A DNS lookup to a suspect domain might come from an analysis sandbox, threat-intel checker, security tool, or malware; verify source/intent and timing.

### 1.4. One bad address does not define an entire host

```text
IOC: destination 203.0.113.24

Questions before blocking:
  Is this an exclusive attacker server or shared cloud/CDN address?
  What time was it observed?
  Which victim/source made the connection?
  Was the connection successful?
  Was a payload downloaded or data uploaded?
  Could this IP have been reallocated?
  Is there a narrower FQDN/URL/method to block?
```

Especially in the cloud, one IP can serve many tenants or be released and reassigned. **Never assume from a past connection that an entire CIDR/ASN remains malicious today.**

## 2. Three complementary blocking layers: DNS, firewall, and proxy

### 2.1. Quick comparison

| Layer | Best suited for | Strengths | Limitations |
|---|---|---|---|
| **DNS security/resolver** | FQDNs, zone/name patterns, query policies | Stops name resolution at managed resolvers | Misses hardcoded IPs, cached DNS, or DNS bypasses |
| **L3/L4 Firewall** | IPv4/IPv6, ports, protocols, zones/interfaces/workloads | Domain-independent once IP is known; enforces on network path | Unaware of URL paths/JWTs; IPs may be shared |
| **HTTP(S) Proxy/SWG** | Hostname/CONNECT authority, visible HTTP URLs, user/app policy | App/user-aware policy, rich logs, web controls | HTTPS path encrypted in tunnel-only mode; proxy-bypass traffic |

No single blocking layer replaces all others. For example:

```text
DNS policy:
  Deny resolution of known C2 hostname.

Firewall egress:
  Deny direct TCP/UDP to verified C2 IPs from affected segment.

Web proxy:
  Deny known phishing host or URL when visible.

Endpoint/identity:
  Isolate compromised device, revoke stolen credentials.
```

### 2.2. A reference diagram

```mermaid
flowchart LR
    U["User / Workload"] --> D["Approved DNS resolver"]
    U --> F["Egress firewall / network policy"]
    F --> P["Web / Egress proxy"]
    P --> I["Internet / SaaS"]
    D --> X["DNS policy & sinkhole/RPZ"]
    X -. "IOC decision" .-> SIEM["SOC / SIEM"]
    F -. "Flow verdict" .-> SIEM
    P -. "HTTP / CONNECT decision" .-> SIEM
    SIEM --> IR["Incident responders + approval"]
    IR --> C["Policy controller / change management"]
    C --> D
    C --> F
    C --> P
```

This is a **functional diagram**, not a guarantee that all traffic flows `firewall → proxy`. An app may reach the Internet directly, use a private service endpoint, traverse another VPN/SD-WAN, or only HTTP(S) may use the proxy. Bind every policy to **verified enforcement points and data paths**.

### 2.3. Which direction should you block?

- **Outbound/egress:** usually prioritized to stop suspect machines from calling C2 or exfiltration endpoints.
- **Inbound/ingress:** fits when the IOC is a source scanning/attacking public services, though user IPs behind CGNAT, CDNs, or proxies require caution.
- **East–west:** internal firewalls/CNI/host policies are required when attackers move between workloads independently of Internet gateways.
- **Remote access/ZTNA:** restrict connections using user/device/session identity; a VPN NAT IP does not represent individual users.

Blocking outbound to an IOC does not stop an attacker already inside an internal app or malware switching to new destinations.

### 2.4. Where enforcement executes matters more than where rules are authored

An IOC pushed to SOAR or a management console has not necessarily reached every PEP:

- A branch DNS resolver may lack the updated policy.
- A standby firewall may be out of sync or mismatch the zone.
- The proxy may govern browsers only, while CLI workloads hit the Internet directly.
- Cloud workloads may egress through a different NAT gateway.
- Kubernetes CNI/host-level flows may bypass the proxy.
- IPv6 may retain an open path even after IPv4 is denied.

Always **verify on real or synthetic lab traffic from the exact source** instead of relying on a control-plane screenshot showing the rule added.

## 3. Validating and normalizing IOCs before blocklisting

### 3.1. Minimum requirement: provenance and expiration

A usable IOC record:

```yaml
# Illustrative schema defined for this lesson, NOT a vendor API.
indicator_id: ir-2026-045-ioc-01
type: fqdn
value: beacon.bad.example.test
first_seen_utc: "2026-11-28T01:00:00Z"
last_seen_utc: "2026-11-28T01:20:00Z"
source: internal-detection-investigation
confidence: high
evidence: "endpoint alert + correlated DNS/flow events"
affected_assets:
  - workstation-test-01
policy_scope: "affected-user-segment"
recommended_action: block-dns-and-egress
owner: security-incident-response
review_due_utc: "2026-11-29T01:00:00Z"
expiry_utc: "2026-12-02T01:00:00Z"
rollback_reference: "change-ir-2026-045"
```

Dates and IDs here are examples. **Rule lifetime must come from incident risk/agreement**—no single TTL fits every IOC.

### 3.2. IOC sources and confidence

| Source | Value | Required action |
|---|---|---|
| Verified internal telemetry | Directly tied to an asset/event | Check source identity, timestamp, and whether connection succeeded |
| EDR/IDS alert | Includes detection/process context | Filter false positives and inspect alert policy |
| Threat intelligence feed | Expands watchlists | Check freshness, feed reputation, confidence, deduplication |
| Incident vendor/partner | Campaign-specific IOCs | Verify provenance, licensing/handling, and relevance |
| Community reports | Early warning of variants | Do not auto-block broadly on weak evidence |

Filter IOCs by **confidence, precision, impact, and reversibility**, rather than dumping every feed into a "deny forever" list.

### 3.3. Domain/FQDN normalization

Before blocking a domain:

1. Strip `scheme`, path, query string, and port to isolate the hostname.
2. Handle trailing dots (if present in source) and case-insensitive DNS matching.
3. Validate domain syntax, IDN/Unicode, and Punycode A-labels.
4. Identify the exact **apex** and subdomains in scope.
5. Check **public suffixes** to avoid blocking an entire hosting provider or shared platform.
6. Cross-check against allowlists and critical business services.
7. Document why exact match vs suffix/wildcard match was chosen.

Example:

```text
Observed URL:
  https://Beacon.Bad.Example.Test:443/path?token=REDACTED

Normalized FQDN:
  beacon.bad.example.test

Exact match:
  beacon.bad.example.test

Suffix/wildcard semantics:
  depend on resolver/proxy product; do not assume all match apex.
```

A `*.example.test` rule typically **does not necessarily** match `example.test`; wildcard DNS also follows specific rules. Never block all of `example.test` when the real IOC is one multi-tenant subdomain.

### 3.4. IP/CIDR normalization

- Distinguish **IPv4** from **IPv6**.
- Distinguish a **single IP** from a CIDR; an IPv4 `/24` rule is vastly broader than `/32`.
- Inspect ASN/provider/shared load balancer/CDN status and IP churn likelihood.
- Distinguish an IP *seen on the wire* from one returned by *DNS*, *NAT*, or a *proxy*.
- If the feed includes `ip:port` or protocol, preserve that context instead of blocking all ports.
- Distinguish true malicious destinations from shared user public NAT/CDN ingress IPs.

Example:

```text
Precise IOC:  203.0.113.24/32, tcp/443, egress
Broad rule:   203.0.113.0/24, any protocol, any direction
```

These two rules are not equivalent. The broad rule can disrupt unrelated tenants/partners even when the original IOC was accurate.

### 3.5. URL normalization is harder than hostnames

A URL can involve:

- `scheme` (`http`, `https`).
- Host, IDN, port.
- App-dependent path case sensitivity.
- Percent-encoding and normalization/redirect semantics.
- Query parameters holding session tokens or IDs.
- Fragments `#...`, which are usually **never sent in HTTP requests to the server**.

**Never log raw URLs containing tokens/PII.** Store URL IOCs structurally with sensitive parts redacted, and specify whether blocking targets **exact URL, path prefix, or hostname**. Over HTTPS CONNECT tunnels, proxies without TLS inspection generally **cannot see paths/queries**, so they cannot promise URL-path blocking.

### 3.6. IOCs can be shared resources

Common false-positive sources include:

- CDN/shared IPs hosting many domains.
- Multi-tenant SaaS subdomains or shared login endpoints.
- Recently reallocated/transferred domains.
- Cloud object storage buckets/CDN paths shared with benign content.
- Dynamic DNS or DNS load balancing / fast-flux.
- IPs belonging to threat-intel sandboxes/testing.
- Redirect chains or expired signed URLs.

For **low-specificity** IOCs, prefer monitoring, narrowing scope, or choosing a more granular layer (such as proxy hostname instead of shared IP).

### 3.7. The decision record matters as much as the IOC

```text
IOC value/type:
Evidence and confidence:
Threat scenario:
Where was it observed?
Candidate blocking layer:
Expected legitimate traffic affected:
Scope and direction:
Approver/IR owner:
Rule priority/ordering:
Expiry/review:
How to prove block worked:
How to undo:
```

This explains to the next shift **why** a rule exists rather than leaving a mysterious IP in a firewall policy.

## 4. Blocking IOCs at DNS: intervening in name resolution

### 4.1. What happens during a DNS block?

A device wanting to reach `beacon.bad.example.test` typically queries a resolver for `A`/`AAAA` or related records. An enterprise-controlled resolver can **apply policy before returning DNS answers**.

```mermaid
sequenceDiagram
    participant W as Workstation
    participant D as Enterprise resolver
    participant R as DNS policy/RPZ
    participant O as Authoritative DNS
    W->>D: Query A beacon.bad.example.test
    D->>R: Check effective name policy
    alt Domain blocked
        R-->>D: Local block decision
        D-->>W: Configured response (NXDOMAIN/REFUSED/sinkhole etc.)
    else Domain allowed
        D->>O: Resolve according to resolver workflow
        O-->>D: DNS response
        D-->>W: Valid DNS answer
    end
```

This illustrates **logical flow**; products do not necessarily make a separate network call per query to an RPZ engine. Policies may be evaluated inside the resolver, at a DNS security gateway, or on an endpoint agent.

### 4.2. Response types and their implications

| Type | Interpretation | Consequences to note |
|---|---|---|
| **NXDOMAIN** | Name returned as non-existent per policy | Apps may fail fast; negative DNS caches hold result per TTL |
| **REFUSED** | Resolver refuses to process query per policy | Clients may retry or fail over to another resolver |
| **NODATA / NOERROR without answer** | No RRset for queried type per response | Client/caching behavior differs from NXDOMAIN |
| **Sinkhole A/AAAA** | Returns defender-controlled IP instead of real target | Reveals connection attempts, but requires protecting sinkhole and privacy |
| **Walled-garden / block page** | Redirects to notice page where supported | HTTPS triggers TLS cert mismatch; never forge arbitrary certs |
| **Silent drop / timeouts** | No DNS reply sent | Causes retries/latency; hard to distinguish outage from block |

Do not assume every product supports every response type. **DNSSEC and signed answers** require evaluation when resolvers rewrite results via local policy: downstream validation and policy behavior vary across implementations; never "fix" this by disabling validation globally.

### 4.3. What is RPZ?

**Response Policy Zone (RPZ)** allows recursive DNS resolvers (such as implementations supporting RPZ) to apply policies over domain names/responses per product syntax and mechanics. Common techniques include:

- `QNAME` triggers matching the queried name.
- Triggers matching answer IPs or nameservers, if supported by the resolver.
- Actions such as local-data, NXDOMAIN, NODATA, or PASSTHRU per implementation.

RPZ is a **policy response**, not removing a domain from Internet authoritative DNS. Only clients **using the policy-enforcing resolver** receive altered answers.

### 4.4. Illustrative lab RPZ snippet

Example policy zone for a resolver supporting BIND-style RPZ syntax:

```dns
; ILLUSTRATIVE zone contents. Use only in an isolated DNS lab
; after verifying resolver configuration for your exact version.
$TTL 60
$ORIGIN rpz.lab.example.test.
@ IN SOA localhost. hostmaster.localhost. (
  2026112801  ; serial
  60          ; refresh
  60          ; retry
  604800      ; expire
  60          ; negative TTL
)
  IN NS localhost.

beacon.bad.example.test    CNAME .
*.bad.example.test         CNAME .
```

In BIND-style RPZ, **`CNAME .` expresses an NXDOMAIN policy**; all names here are fictional. Resolver configuration to *enable `response-policy`*, zone origin, transfers/updates, rule precedence, and exception behavior **are omitted** because they are environment-specific. **Never paste this snippet into a production resolver** assuming policy is active.

Here, **owner names lack trailing dots** because they are relative names inside the RPZ zone: `beacon.bad.example.test` becomes an owner under `rpz.lab.example.test.` per zone-file syntax, representing the QNAME trigger for the target domain. Writing an absolute out-of-zone FQDN owner may cause the resolver to ignore out-of-zone data. Always verify syntax and query responses on your actual BIND version before deployment.

Note: `*.bad.example.test` does not automatically cover the apex `bad.example.test`. Other DNS security solutions have differing wildcard/suffix semantics. Always test apex, subdomain, and exact matches.

### 4.5. DNS sinkholes provide visibility, not "incident closure"

If a resolver returns a defender-controlled sinkhole IP:

```text
Compromised host
   └─ DNS query for bad hostname
      └─ Resolver returns sinkhole address
         └─ Host attempts connection to sinkhole
```

Sinkholes help reveal which hosts are still trying to beacon, but:

- They may capture sensitive client data/content → enforce privacy/security controls.
- HTTP/TLS clients may hit certificate errors or timeouts.
- Sinkholes require capacity, network isolation, and controls blocking unwanted behavior.
- If one IP serves multiple IOCs, correlate DNS query logs to know which domain was requested.
- Never turn a sinkhole into an open service/proxy attackers can abuse.

**A sinkhole must be defender-controlled infrastructure**; never point traffic to an arbitrary third-party Internet IP.

### 4.6. Caches and TTLs delay or alter enforcement

A DNS IOC block may not halt every connection immediately:

- Client/OS/browser caches still hold old IPs.
- Other recursive resolvers may not yet have synced policy.
- Applications keep existing connection pools open.
- Negative DNS caching may persist after unblocking.
- Applications may hardcode IPs or use DoH/DoT.
- Domains may use CNAME chains, CDN targets, or rapid IP rotation.

Do not conclude a DNS policy **failed** simply because a device still connects briefly after an update. Inspect **DNS query paths, cache state, and active connections** alongside firewall/proxy telemetry.

### 4.7. DNS over HTTPS/TLS and bypass paths

Environments may encounter:

- **DoH**: DNS over HTTPS to an external resolver.
- **DoT**: DNS over TLS (commonly port 853, not exclusively).
- **DoQ**: DNS over QUIC depending on implementation.
- Browser/app private DNS settings.
- VPN split tunnels or resolvers on alternate networks.

Corporate resolver policies **do not govern** queries sent straight to external resolvers. Curb bypasses with:

1. Endpoint-managed DNS configuration and device posture enforcement.
2. Egress controls allowing only approved resolvers, not just blocking UDP/53.
3. Proxy/identity-aware gateway policies where available.
4. Monitoring of encrypted DNS destinations within authorized visibility.
5. Precise firewall blocks for verified direct-IP IOCs.

Never promise "all DoH is blocked" just by closing port 853; DoH runs over **HTTPS/443**, which legitimate apps also require. Managed network + endpoint controls are needed.

### 4.8. DNS domains do not equal TCP destinations

```text
Domain X → CNAME Y → A/AAAA on shared CDN IP
```

A specific domain IOC can be blocked at DNS by **QNAME** without blocking a shared CDN IP. Conversely, malware using hardcoded IPs or alternate hostnames bypasses domain X entirely.

Therefore:

- Block hostnames at DNS when hostname **specificity is high**.
- Add firewall IP rules only when the address will not cause major collateral outages.
- Use proxy/domain-aware controls to protect clients holding stale caches.
- Inspect IPv4/IPv6 records and CNAME chains during investigation.

### 4.9. Testing DNS policy properly

An isolated lab test:

```bash
# IPs/hostnames below are illustrative placeholders only.
# Replace with your approved test resolver and lab domains.
dig @192.0.2.53 beacon.bad.example.test A +time=2 +tries=1
dig @192.0.2.53 beacon.bad.example.test AAAA +time=2 +tries=1
dig @192.0.2.53 allowed.lab.example.test A +time=2 +tries=1
```

Evaluate:

- Did it return the expected **rcode/answer** per the chosen resolver policy?
- Is there a matching policy-hit log with client identity/timestamp?
- Are CNAMEs/wildcards/apex/AAAA covered?
- Do legitimate domains **still resolve normally**?
- Does DNSSEC/caching behavior match tested assumptions?

Observing `NXDOMAIN` once does not prove **all endpoints/resolvers** enforce it, and might simply mean a fictional domain never existed. You need a **positive control** querying an allowed domain plus **policy-specific logs** proving why the answer was rewritten.

## 5. Blocking IOCs at firewalls: target IP, direction, and path context

### 5.1. What can a firewall block?

A typical L3/L4 rule matches:

- Source/destination IPv4, IPv6, or CIDR.
- Transport protocol TCP/UDP/ICMP, destination/source ports as needed.
- Ingress/egress direction, network zone/interface, VRF/VPC/namespace.
- Connection state or identity/group tags where supported.
- Schedule, policy priority, rule-set, and logging options.

An L3/L4 firewall **does not natively see URL paths, JWT subjects, or HTTPS contents**. L7/NGFW features can inspect additional app/domain metadata when configured and in the datapath; never assume every firewall has those L7 capabilities.

### 5.2. Egress blocking of C2 and exfiltration

```mermaid
flowchart LR
    H["Affected workstation / workload"] --> F["Egress firewall"]
    F -. "DENY verified C2 IP tcp/443" .-> X["Known C2 server"]
    F -->|"ALLOW business destinations"| B["Approved SaaS / API"]
    F -. "Decision logs" .-> SOC["SOC"]
```

To block outbound traffic, place rules **at the actual egress enforcement point**: branch firewall, VPC/VNet route, NAT gateway, node/host firewall, Kubernetes CNI, or proxy. A data-center firewall cannot block a cloud workload exiting through another Internet egress gateway outside its path.

### 5.3. Vendor-neutral illustrative policy

```yaml
# PSEUDOCODE - NOT A DIRECT API CONFIG
rule_id: ir-2026-045-egress-c2
priority: incident-containment
action: deny
direction: egress
sources:
  workload_group: affected-endpoints
destinations:
  ipv4:
    - 203.0.113.24/32
  ipv6:
    - 2001:db8::24/128
protocols:
  - tcp
  - udp
destination_ports:
  - 443
log_decision: true
owner: ir-team
review_due: "2026-11-29T01:00:00Z"
expires_at: "2026-12-02T01:00:00Z"
```

Every real deployment requires **translating the schema and verifying rule evaluation** for your specific firewall/cloud/CNI. Blocking both TCP and UDP/443 makes sense only if the IOC is verified on both transports; do not blindly broaden transports without evidence.

### 5.4. Never mechanically block shared/CDN IPs

Ask:

```text
IOC observed = one phishing URL
Hosted on IP shared by 500 unrelated sites
```

A firewall IP deny breaks **every site sharing that IP** for the source scope. Alternatives include hostname/path-specific proxy controls, browser/endpoint protections, email URL rewriting, or exact DNS blocks.

If an urgent incident lacks alternative layers, the decision record must state **collateral impact, expiration, and approval**. When severe compromise is suspected, isolate the affected device rather than blocking a shared IP company-wide.

### 5.5. Existing sessions and stateful filtering

A stateful firewall maintains **established connection entries**. A new destination block does not automatically terminate active TCP sessions instantly, depending on platform:

- Is policy evaluated only at session creation or per packet?
- Is there session re-evaluation upon rule updates?
- Must tracked sessions/flows be selectively terminated?
- If TCP terminates at a proxy and opens upstream, which session must be killed?
- Do NAT states retain old mappings?

Never flush the entire conntrack table or reset all production sessions just to "make sure the block works." When immediate cutoff is required, perform **targeted session termination** via supported product tools and an approved change plan, then test.

### 5.6. Rule ordering and conflicts

Some firewalls use first-match ordered rules, while others use security groups/policy scopes or layered evaluation. Never assume:

```text
DENY in policy set A always overrides any ALLOW in B.
```

Verify:

- Global vs local policy; zone vs interface.
- Rule ordering, priorities, pre-/post-rules.
- Higher-scope allowlists/exceptions.
- Existing session behavior.
- NAT stage relative to IP selector evaluation.
- IPv6 rulesets and policy targets.

"Rule installed" does not equal **the rule actually matching traffic from affected sources**.

### 5.7. Ingress IOCs and client identity

When an IOC is a public IP hitting a website:

- One IP may represent many users behind CGNAT, corporate proxies, or VPNs.
- Behind a CDN, the origin server sees the **CDN IP** unless trusted forwarding context exists.
- HTTP `X-Forwarded-For` can be spoofed if the origin does not validate the trusted proxy chain.
- Attacker IPs rotate rapidly.

Never block shared CDN/ISP IPs at the origin by mistake. For HTTP abuse, WAF/bot controls and identity-aware rate limiting are more precise; for volumetric DDoS, use upstream/CDN/provider mitigation rather than a local firewall alone.

### 5.8. NAT, routing, and dual stack

An internal host `10.0.1.7` behind NAT appears as a public egress IP in external logs. Blocking that **public NAT source** in the wrong place disrupts many workloads. On pre-NAT firewalls, source workloads differ from post-NAT logs; correlate session mappings.

An IOC with both `A` and `AAAA` records, or a dual-stack service, requires evaluating **both IPv4 and IPv6**. Never treat an IPv4 `/32` deny as complete if the client retains a global IPv6 route and target IPv6 address.

### 5.9. Cloud/container network policies

Cloud SG/NSG/firewall rules and Kubernetes NetworkPolicy support IOC containment, but:

- SGs/NSGs are network/interface/resource policies per platform, lacking native hostname/path matching by default.
- Standard Kubernetes NetworkPolicy covers L3/L4 pod/namespace selectors + IP blocks/ports; it lacks FQDN/URL matching or explicit `deny` rules.
- Multiple NetworkPolicies **combine ALLOWs additively**; adding a "restrictive" policy does not override another ALLOW.
- CNIs may offer custom egress/FQDN/CIDR extensions—read the exact version docs.
- `ipBlock` and NAT/Service translation behave differently across datapaths.

Never claim any Kubernetes `NetworkPolicy` can block an IP already allowed by another policy. To enforce explicit network denies, use **CNI/provider policies supporting deny** or tighten ALLOW scopes under change control, testing from the actual Pods and routes.

### 5.10. Inspecting policies and paths read-only before editing

In authorized environments:

```bash
# Linux host: READ-ONLY, do not flush or alter rules.
ip route
ip -6 route
sudo nft list ruleset
sudo iptables -S

# Kubernetes: READ-ONLY, verify context first.
kubectl config current-context
kubectl get networkpolicy -n commerce
kubectl get pods -n commerce --show-labels -o wide
```

`nft`/`iptables` output may not show the full datapath when using eBPF CNIs, cloud SGs/NSGs, or hardware offloads. Supplement with **effective policies/logs** at the actual enforcement points.

## 6. Blocking IOCs at proxy/SWG: separating hostname, URL, and HTTPS tunnel

### 6.1. When is a proxy better than DNS/firewall?

A **web proxy** or **secure web gateway (SWG)** inspects requests passing through it and, depending on capabilities, can:

- Apply policy by authenticated user, device, workload, or source network.
- Block hostname/domain or URL path when L7 data is visible.
- Log HTTP method, response status, proxy verdict, and category.
- Enforce file download controls, malware scanning, reputation, and rate/size limits per product.
- Block HTTPS `CONNECT` to a specified host:port even without decrypting bodies.
- Serve block pages and policy-hit evidence where protocols allow.

Yet **a proxy only governs traffic traversing it**. An app calling IP:443 directly, QUIC UDP/443, or another VPC egress bypasses the proxy unless routing/policy forces traffic through the gateway.

### 6.2. Forward proxy, reverse proxy, and egress gateway

| Type | Role | Example IOC enforcement |
|---|---|---|
| **Forward/explicit web proxy** | Clients send HTTP requests or HTTPS CONNECT to proxy | Block destination host, user/category, visible HTTP URL |
| **Transparent/intercept proxy** | Intercepts/routes traffic transparently without explicit client config | Scope depends on routing/TLS and interception mechanics |
| **Reverse proxy/WAF** | Sits in front of web apps handling inbound requests | Block attacker source, path/query, exploit signatures per policy |
| **Cloud egress gateway** | Controls outbound traffic from workloads | Block domain/IP/protocol per datapath capability |
| **Service mesh egress gateway** | Egress point for enrolled workloads | Workload identity + endpoint policy on mesh route |

When asked to "block a malicious URL at the proxy," clarify **which proxy, which direction, and whether it sees the URL path or only the CONNECT hostname**.

### 6.3. What can HTTPS CONNECT see?

Suppose a client uses an explicit HTTP proxy:

```text
Client → Proxy:
  CONNECT portal.bad.example.test:443 HTTP/1.1

Proxy → Client:
  HTTP/1.1 200 Connection Established  (if allowed)

Client ↔ Destination:
  TLS-encrypted application traffic through the tunnel
```

A non-TLS-inspecting proxy decides based on **CONNECT authority `host:port`**, authenticated client, and proxy policy. It typically **cannot see**:

- `GET /malicious/path` inside HTTPS.
- Request/response bodies.
- Website JWT claims or cookies.
- Application-level errors inside the tunnel.

Never promise a `/malicious/path` rule will work over an HTTPS tunnel unless L7 decryption or application integration is actually present and authorized.

### 6.4. URL IOC example and layer selection

```text
IOC:
  https://storage.example.test/public/compromised/file.bin

Evidence:
  Path is harmful, shared host has legitimate tenants.
```

A domain-wide `storage.example.test` block breaks many services, and blocking the shared CDN IP is even broader. Options to weigh:

1. EDR/browser/download reputation protecting endpoints.
2. URL-path inspection at an SWG where authorized/licensed.
3. App-specific API filtering if traffic belongs to an internal app.
4. Temporarily isolating **only the affected endpoints** if no path-aware layer exists.
5. Tracking file downloads/SHA-256 on endpoints to verify remediation.

If the proxy cannot see paths, **never pretend a URL-level block exists**; state clearly "domain/CONNECT-host block only" and record residual risk.

### 6.5. HTTP Host, TLS SNI, ECH, and certificate identity

Distinguish:

- **HTTP Host / `:authority`:** HTTP request routing header; visible in plaintext HTTP or after L7 proxy processing.
- **TLS SNI:** server name announced by the client during handshake; visible to some passive sensors but **does not prove** certificate/user/app authorization.
- **ECH (Encrypted ClientHello):** hides the true target hostname in the inner ClientHello; passive observers may see only outer metadata.
- **DNS QNAME:** name queried by client/resolver; not guaranteed to match the name inside a TCP/TLS connection.
- **Certificate SAN:** name certified under TLS validation; does not replace authenticated workload/user identity.

An NGFW/web proxy relying solely on passive SNI may miss ECH, QUIC, or direct-IP traffic. With an **explicit CONNECT proxy**, destination authority remains visible in the CONNECT request, though policies must prevent CONNECT abuse.

### 6.6. TLS inspection: benefits and limits

Some enterprises authorize **TLS termination/inspection/re-origination** at the SWG. The proxy can then inspect URLs/paths and certain HTTP content, yet:

- Introduces a new trust boundary requiring strict CA/certificate lifecycle management.
- Can break mTLS, certificate pinning, HTTP/3, and privacy-sensitive apps.
- Risks capturing credentials, session cookies, and health/financial/PII data.
- Increases CPU, latency, and logging overhead.
- Must comply with organizational policy, laws, and privacy notices.

**Never disable TLS validation or push ad-hoc root CAs just to block one URL.** Where decryption is unauthorized, rely on hostname/endpoint reputation or scoped isolation.

### 6.7. HTTP/3 and QUIC

HTTP/3 runs over QUIC (typically UDP/443). Explicit HTTP proxies may support QUIC selectively; a proxy handling only TCP CONNECT **will not** see direct UDP/443 traffic.

Defensive options:

- Managed browser/device proxy policies paired with network egress enforcement.
- Targeted policy on direct UDP/443 where appropriate (weighing business impact).
- HTTP/3-aware proxies/NGFWs where supported.
- Endpoint/app telemetry instead of expecting plaintext QUIC at passive sensors.

**Do not reflexively block UDP/443 enterprise-wide**: it can degrade performance, fallback behavior, or legitimate apps; test routes and fallbacks first.

### 6.8. Authentication, PAC, bypasses, and split tunnels

Enterprises use Proxy Auto-Configuration (PAC), browser-managed proxies, VPN split tunneling, or apps with custom HTTP stacks. When proxies are bypassed:

```text
Browser → Explicit Proxy → Internet     (policy enforced)
CLI tool → Direct NAT → Internet        (policy bypass if no egress firewall)
Mobile app → Alternate DNS/QUIC         (different path)
```

A proxy blocklist alone fails to protect callers not forced through the proxy. You need:

- Inventory of source clients/workloads and direct egress paths.
- Egress firewalls restricting direct Internet per policy.
- Device policy, managed proxy settings, and proxy authentication.
- Auditing of `DIRECT` exceptions, PAC bypass rules, and service accounts.
- Synthetic tests from **actual source apps**, not only configured browsers.

### 6.9. Proxy logs must suffice to prove the block

Illustrative log entry:

```json
{
  "event_time": "2026-11-28T02:15:00Z",
  "client_identity": "test-workstation-01",
  "proxy": "swg-lab-01",
  "action": "DENY",
  "request_type": "CONNECT",
  "destination_host": "portal.bad.example.test",
  "destination_port": 443,
  "policy_id": "ir-2026-045-proxy-block",
  "reason": "verified-ioc",
  "incident_id": "ir-2026-045"
}
```

This is a **synthetic schema**, not a default vendor output. Never log raw URL queries containing tokens; when proxies log authenticated users, comply with privacy and data minimization policies.

## 7. Selecting blocking layers by IOC type and scenario

### 7.1. Decision table

| IOC or objective | DNS | L3/L4 Firewall | Proxy/SWG | Complementary layers |
|---|---|---|---|---|
| Confirmed C2 FQDN, non-shared | **Preferred** if managed resolver used | Destination IP if precise | Host block | EDR, host isolation |
| Hardcoded C2 IP | Insufficient | **Preferred** by IP/proto/port | Possible IP policy | EDR/process controls |
| Malicious URL path on shared CDN | Domain block too broad | IP block high risk | **Path-specific if L7 visible** | Browser/EDR/URL reputation |
| Dedicated phishing hostname | Exact/suffix DNS | Poor fit on shared IPs | Host/category block | Email/browser protection |
| Inbound attacker via shared ISP IP | Not directly relevant | Weigh scope/risk | WAF/reverse proxy better for HTTP | Rate limits, identity, DDoS edge |
| DNS exfiltration via dedicated domain | DNS QNAME policy & anomaly detection | DNS egress resolver controls | Not primary layer | DLP, endpoint telemetry |
| HTTPS exfil to legitimate SaaS | Avoid broad SaaS block | IP usually shared | User/app/path control if supported | DLP, IAM, app audits |
| Internal lateral movement to admin ports | Insufficient | **Internal firewall/CNI/host** | May not see traffic | PAM/ZTNA/mTLS/IAM |
| C2 over QUIC UDP/443 | QNAME if DNS used | Destination UDP/443 if precise | QUIC-aware if supported | Endpoint/NDR |
| Suspicious file hash | Not direct | Not direct | Download malware scanner if present | EDR, file integrity |

**"Preferred" in this table is not an automatic mandate.** Base decisions on network paths, IOC confidence, business impact, and operational authority.

### 7.2. Specificity and blast radius

A practical heuristic:

```text
Rule specificity:
  exact hostname > shared parent wildcard in many scenarios
  exact IP + port + source > entire provider CIDR in many scenarios
  exact URL path (if observable) > shared CDN hostname

But:
  narrow IOC may be bypassed quickly if attacker rotates infrastructure.
```

This is a **general rule of thumb for collateral risk**, not an absolute security ranking. Too narrow can miss variants; too broad can cause outages. Balance against incident severity, business criticality, and evidence.

### 7.3. How multiple layers help

```mermaid
flowchart TD
    W["Workload suspected compromised"]
    W --> D{"DNS policy sees QNAME?"}
    D -- Yes --> B1["Block IOC domain"]
    D -- No --> F{"Egress firewall sees destination IP?"}
    D -- Allowed DNS --> F
    F -- Verified malicious IP --> B2["Block destination flow"]
    F -- IP not uniquely malicious --> P{"Proxy sees host/URL?"}
    P -- Matches precise policy --> B3["Block request/CONNECT"]
    P -- Not visible / bypass --> R["Residual risk: endpoint/identity controls"]
```

In reality execution order varies since DNS resolution precedes connection setup, and proxies can resolve DNS themselves or open fresh connections. The diagram shows **distinct containment opportunities**, not a fixed packet path.

### 7.4. Avoid uncontrolled "block everywhere"

Pushing the same domain string blindly into DNS, firewalls, and proxies without translating IOC semantics causes:

- Dynamic IPs staying blocked long after the hostname changes.
- DNS failures driving client retry storms and latency spikes.
- Proxy block pages triggering confusing TLS errors on clients.
- Inconsistent allow exceptions across sites.
- Duplicate logs and alert floods for the same source.

Define one **incident policy intent**, then compile **semantically valid rules** per PEP while keeping mapping and correlation IDs.

## 8. Bypasses and limits that must be addressed

### 8.1. Threat model

Suppose a workstation is infected:

1. Malware queries the IOC domain via the internal resolver.
2. If DNS is blocked, it falls back to cached or hardcoded IPs.
3. If the IP is blocked, it rotates to new domains/IPs or cloud CDNs.
4. If the proxy blocks HTTP CONNECT, it tries direct sockets/QUIC or alternate egress.
5. It may abuse an already-allowlisted legitimate SaaS endpoint.
6. It may use compromised credentials to access internal APIs.

A single domain policy **never eliminates this entire chain**. Combine endpoint isolation/EDR, credential revocation, service authorization, and behavioral monitoring.

### 8.2. Blind spots table

| Blind spot | Cause | Risk mitigation |
|---|---|---|
| DNS cache / hardcoded IP | No new query generated | Precise firewall IP rules + endpoint response |
| DoH/DoT/DoQ | Unmanaged external resolvers | Managed DNS/egress/device controls |
| Alternate VPN / split tunnel | Traffic bypasses corporate gateway | Inventory routes, posture, egress enforcement |
| Direct IP TCP/UDP | Proxy/DNS hostnames bypassed | Firewall + endpoint telemetry |
| ECH / QUIC | Reduced passive metadata | Explicit proxy/endpoint app logs where supported |
| Shared CDN / SaaS | IP/domain block hits collateral | Path/user/workload-aware controls |
| NAT / CGNAT | Source identity obscured | NAT session + workload/user correlation |
| IPv6 | Rules cover IPv4 only | Dual-stack routing/ACL tests |
| Cloud private endpoints | Traffic bypasses central firewalls | Effective routes, SG/NSG, IAM |
| Kubernetes `hostNetwork`/CNI alternate paths | Skips expected proxy or policy | Node/host/cloud controls, coverage tests |
| Existing TCP sessions | Stateful rules may not re-evaluate | Targeted session policies/termination |
| DNS/HTTP redirects | Initial IOC shifts destination | Endpoint/proxy logs, redirect-chain analysis |
| Legitimate app abused for exfil | Destination already permitted | App audits, IAM least privilege, DLP |
| Rapid IOC rotation | Static blocklists go stale | Behavioral detection/IOAs and hunting |

### 8.3. Blocking DNS does not equal blocking connectivity

Consider this test:

```text
Test A:
  dig blocked-name from managed resolver → policy block

Test B:
  client attempts approved synthetic TCP flow to verified IP
  → may still connect if no firewall policy exists
```

Test B **is not an instruction to bypass controls on unauthorized networks**. It illustrates in a sandbox that DNS blocks govern only name resolution; in production evaluations, rely on effective firewall policies, endpoint telemetry, and approved tests rather than probing real C2 infrastructure.

### 8.4. Never treat an application's remote IP as the attacking actor

In cloud workloads:

- Pods may SNAT through nodes/NAT gateways.
- Reverse proxies originate upstream calls from their own pools.
- WAFs sit in front of load balancers/CDNs.
- Partner APIs/IdPs rotate across many IPs.

Blocking a shared source NAT IP can take down thousands of workloads. Bind IOCs to **time-anchored hostnames/sessions/workload identities** to avoid conflating tenants.

### 8.5. IOC blocks must pair with control-plane protection

If an attacker can edit:

- Firewall policies, SGs/NSGs, routes/peering.
- DNS resolver policies or device DNS settings.
- Proxy bypasses/PACs or policy exceptions.
- Kubernetes CNI/NetworkPolicy.
- IAM/ServiceAccount credentials.

they can carve out new paths or delete blocks. Enforce IAM/RBAC/PAM, change approvals, immutable/audit logs, and policy-drift alerts. **IOC blocks never replace policy-modification access controls.**

## 9. IOC rule lifecycle: from detection to expiration

### 9.1. Seven minimum states

```mermaid
flowchart LR
    A["Observed"] --> B["Validated"]
    B --> C["Approved / Scoped"]
    C --> D["Deployed to PEP"]
    D --> E["Verified effective"]
    E --> F["Monitored / Reviewed"]
    F --> G["Expired / Revoked"]
    F --> H["Extended with new evidence"]
    H --> F
    C -. "Rejected / False positive" .-> X["Closed as not blocked"]
```

Not every IOC warrants blocking. An indicator may remain **monitor-only** or **rejected** when:

- Confidence is low without telemetry corroboration.
- It comes only from an aging feed lacking observation timestamps.
- Blocking collateral outweighs the threat.
- Another control already mitigates it.
- The activity was stopped at the endpoint without needing network policy changes.

### 9.2. Policy intent vs per-PEP deployments

Across multi-site environments, manage one central decision:

```text
Incident: IR-045
Intent: block external C2 for affected endpoint groups

DNS deployment:
  exact domain + matching policies on managed resolvers

Firewall deployment:
  verified destination IP/port, outbound, affected zones

Proxy deployment:
  CONNECT host block for web clients

Endpoint deployment:
  isolate suspicious process/device, rotate credentials
```

Each deployment tracks its own **policy ID, owner, version, scope, and status**. While one resolver lacks the rule, the incident record must show *partial enforcement*, never "blocked everywhere."

### 9.3. Prioritizing expirations and reviews

Example groupings:

| IOC | Suggested lifecycle | Rationale |
|---|---|---|
| Verified short-lived phishing URL | Short, auto-review | Redirects and hosting shift rapidly |
| Dynamic cloud IP | Short, prefer exact match | Easy reassignment / multi-tenancy |
| Active dedicated C2 domain | Active incident + watch window | May keep harming; still requires review |
| Shared SaaS hostname | Restricted and cautious | High business impact |
| Internal management abuse | Long-term policy/security architecture | Fix segmentation rather than leaving temporary IOC rules |

There is no universal "24-hour IOC TTL." Lifetimes are **policy decisions** extendable with fresh evidence. Ownerless, non-expiring rules eventually become silent outage bombs.

### 9.4. Rule removal and DNS caching

When removing a block:

- Negative DNS caches hold NXDOMAIN/REFUSED per behavior/TTL.
- Client/proxy caches keep stale responses or policy caches.
- Firewall session states may lag re-establishment.
- Replicas/branches may miss policy rollbacks.
- Browser/endpoint URL/domain reputations may linger.

Post-removal checks must separate *rule deleted from management API* from *traffic actually restored*. Every rollback needs a **positive test from the real source through the real resolver/proxy/route**, not just verifying the config save.

### 9.5. Audit-ready IOC records

```yaml
# Pseudocode, vendor-neutral.
decision_id: ir-045-block-01
indicator_refs:
  - ir-2026-045-ioc-01
state: verified
target_scope:
  source_group: compromised-workstations
  environments: [prod-workstations]
enforcements:
  - type: dns
    policy_id: dns-ir-045-001
    expected: NXDOMAIN
  - type: firewall
    policy_id: fw-ir-045-002
    expected: deny-egress
  - type: proxy
    policy_id: swg-ir-045-003
    expected: deny-connect
approval:
  owner: incident-commander
  change_reference: emergency-change-045
rollback:
  per_policy: true
review:
  expiry_utc: "2026-12-02T01:00:00Z"
```

A `state: verified` field in an example YAML does nothing on its own. Only **effective-policy readback, policy-hit telemetry, and source-originated tests** prove enforcement.

## 10. IOC containment rollout workflow: observe → canary → enforce

### 10.1. Assessing urgency

Before blocking:

1. Is the IOC directly tied to a compromised endpoint?
2. Are there signs of active data exfiltration or C2?
3. What is the consequence of delaying the block?
4. Does the IOC hit shared infrastructure or a critical business dependency?
5. Would host isolation or token revocation be faster and more surgical?
6. Is an owner ready on-call if the policy causes an outage?

At high risk, **immediate narrow containment** often beats waiting for a perfect dashboard. Even in emergencies, preserve minimal evidence, assign an owner, and prepare rollback.

### 10.2. Mirror/simulate modes where supported

Leverage when available:

- DNS "monitor/report-only" policies or test resolvers first.
- Firewall shadow/simulation/hit-counter modes if supported.
- Proxy report-only/dry-run modes per product features.
- Source workload canaries or pilot offices/namespaces/regions.
- Synthetic IOC fixtures inside controlled labs.

**Not every DNS RPZ, firewall, SG, or NetworkPolicy offers a report-only mode.** Where unsupported, test in a sandbox and review effective policies pre-change; never assume `dry-run` validates data-plane behavior.

### 10.3. Scoped rollout flow

```mermaid
flowchart TD
    A["Validated IOC + affected assets"] --> B["Choose DNS / FW / Proxy targets"]
    B --> C["Calculate collateral + dependencies"]
    C --> D["Approval and rollback ready"]
    D --> E["Canary / scoped policy"]
    E --> F{"Block test passes and business controls pass?"}
    F -- No --> G["Stop; adjust or rollback"]
    F -- Yes --> H["Deploy to remaining approved PEPs"]
    H --> I{"All PEPs synced and tests pass?"}
    I -- No --> G
    I -- Yes --> J["Monitor, review IOC, expire / revoke"]
```

For urgent active threats, the canary stage may be compressed, yet **rollback readiness, log fidelity, and verification** remain mandatory.

### 10.4. Verify both sides of the outcome

A rule is verified effective when:

- **Security negative test:** an **unauthorized** request/connection hits the intended PEP and is **blocked**.
- **Business positive control:** a **legitimate** request/connection to a comparable destination or dependency still **succeeds**.
- **Policy-hit evidence:** logs/counters record the exact rule and source identity.
- **No bypass evidence:** unintended routes/resolvers/protocols are inventoried and tested within authorized scope.
- **SLOs:** critical services, DNS latency, proxy throughput, and firewall sessions remain within thresholds.

Seeing `curl timeout` to a non-existent domain **proves nothing** about DNS/firewall IOC blocks working.

### 10.5. A minimal test plan

```text
IOC test hostname:   blocked.lab.example.test
Approved hostname:   allowed.lab.example.test
IOC test IP:         203.0.113.24 (documentation placeholder)
Approved test IP:    203.0.113.25 (documentation placeholder)

Expected:
  A. DNS query blocked hostname → configured local policy response
  B. DNS query allowed hostname → expected lab answer
  C. TCP/443 to block-target from affected segment → DENY at expected FW
  D. TCP/443 to approved test endpoint → ALLOW
  E. HTTPS CONNECT blocked host via test proxy → DENY
  F. HTTPS CONNECT approved host → ALLOW
```

This outline **does not spin up lab endpoints**. Without real listeners/routes behind documentation IPs in an isolated lab, connections fail due to missing services—never mark PASS. Real fixtures and evidence are required.

### 10.6. Every rule needs a surgical rollback

Rollbacks include:

- Removing/disabling the exact DNS RPZ entry (not deleting the whole zone).
- Removing the exact firewall IOC rule (not resetting site-wide default ACLs).
- Removing the exact proxy hostname/URL block (not disabling the SWG).
- Confirming each policy exited the data plane and logs.
- Checking DNS caches/negative TTLs and connection states.
- Testing business recovery without opening unrelated protective rules.

Never perform an emergency rollback by **disabling all DNS security, opening `0.0.0.0/0` egress, or deleting default-deny** because one IOC caused a false positive.

## 11. Threat intelligence to SOAR automation: preventing self-inflicted outages

### 11.1. Sound pipelines enforce gates

```mermaid
flowchart LR
    F["Threat feeds / EDR / NDR"] --> N["Normalize & deduplicate"]
    N --> E["Enrich provenance and context"]
    E --> R["Risk / collateral evaluation"]
    R --> A{"Approval threshold?"}
    A -- Human approval --> H["Incident responder"]
    A -- Narrow high-confidence auto --> P["Scoped policy compiler"]
    H --> P
    P --> D["DNS / FW / Proxy APIs"]
    D --> V["Verify deployment & canary tests"]
    V --> M["Monitor + expiry / rollback"]
```

Good automation does not push every feed IOC onto every device automatically.

### 11.2. Recommended guardrails

- **Validation:** schema/type/IDN/IP parsing, feed provenance, signatures or trust metadata where available.
- **Confidence:** auto-block only when meeting high confidence and independent corroboration thresholds per policy.
- **Critical allowlists:** guard internal resolvers, IdPs, payment/backup endpoints, and critical CDN hosts unless explicitly overridden by incident approval.
- **Blast-radius limits:** cap domain/IP counts, CIDR widths, affected endpoint counts, and traffic volume.
- **Rate limits:** cap rules deployed per minute/hour.
- **Idempotency:** identical IOCs must not stack hundreds of duplicate rules.
- **Approvals:** authorized humans review exceptions, high-impact changes, and shared infrastructure blocks.
- **Rollbacks:** store prior configs and change references.
- **Expiry:** enforce TTLs, reviews, and stale rule cleanup.
- **Health checks:** negative and positive controls; data-plane sync state.
- **Auditing:** track who/what created, edited, or removed rules, rationale, versions, and timestamps.

### 11.3. Actions never to automate blindly

- Blocking an entire ASN over one IP in a feed.
- Blocking a wildcard parent domain hosting critical SaaS.
- Blocking enterprise-wide TCP/443 or UDP/443.
- Disabling DNSSEC/TLS inspection or trust validation broadly.
- Flushing all NAT/conntrack state.
- Updating policies without owner/expiry metadata.
- Uploading internal sensitive IOCs to unauthorized public feeds.
- Isolating an entire Kubernetes cluster because one user reported a slow website.

In a high-confidence malware incident, an endpoint-specific block or approved EDR isolation is often **faster and lower-collateral** than sweeping enterprise firewall edits.

### 11.4. SOAR API push does not verify enforcement

An API returning `200 OK` only means the management plane accepted the request. Verify:

1. Config versions across active/standby/regions/branches.
2. Accurate source/zone/identity selectors.
3. Rule priority/order and policy conflicts.
4. Actual flow verdicts matching the rule.
5. Synthetic tests from the exact client/VPC/Pod where authorized.
6. Service SLOs and blocked attempt metrics.

If one PEP is offline or unsynced, report **PARTIAL**, never full network containment.

### 11.5. Automation kill switch

Automation platforms need:

- Campaign-level rule distribution pause/disable.
- Bounded rollout batches.
- Reversion of specific changes by ID.
- Human escalation and on-call ownership.
- Detection of unexpected business error rates.
- An audit trail independent of automation credentials.

**A kill switch must never wipe all security policies.** It halts **new** actions and rolls back **only the faulty rule batch**.

## 12. False positives and service impact: pre- and post-block evaluation

### 12.1. Example: blocking a shared CDN IP by mistake

```text
Observed:
  malicious content served by one hostname/path
  DNS resolves to an IP also used by business SaaS.

Firewall response:
  DENY shared IP across all endpoints.

Unexpected result:
  CRM login and software updates fail.
```

The firewall did not malfunction—it **enforced an overly broad policy**. Better options include proxy URL/host-specific rules, browser protection, or endpoint quarantine. If a temporary IP block is unavoidable, assess and document the collateral impact.

### 12.2. Services sensitive to IOC blocks

| Dependency | Risk if mis-blocked | Signals to monitor |
|---|---|---|
| IdP/MFA/JWKS | Users/services cannot authenticate | Auth errors, token validation failures |
| Public DNS/resolvers | Apps fail to resolve names | SERVFAIL/NXDOMAIN spikes, DNS latency |
| CDN/SaaS | Users lose access | Regional synthetic SLIs, 4xx/5xx/timeouts |
| Certificate OCSP/CRL | TLS validation breaks depending on client | TLS handshake/validation errors |
| NTP/time sync | Token/TLS clock skew or broken log timelines | Clock drift, auth failures |
| KMS/secrets | Workloads cannot decrypt or rotate | API errors, credential/rotation failures |
| Payment/ERP/backups | Transactions or recovery fail | Business transaction SLIs, job errors |
| Cloud control plane | Deploy/scale/network ops fail | IAM/API failures, control-plane alerts |
| Security telemetry | Investigation blinded | Missing flow/log/exporter heartbeats |

Never block shared destinations merely because a sub-dependency links to an IOC **without evaluating actual conditions and consulting the business owner**.

### 12.3. Measuring collateral

Track:

```text
Business SLI:
  success rate, p95/p99 latency, error budget burn

DNS:
  policy hits, REFUSED/NXDOMAIN distributions, query latency

Firewall:
  rule hits by source/workload, session setup failures, drops

Proxy:
  denied CONNECT/URL requests by user/app, auth errors, retries

Coverage:
  % target PEPs with policy version, sensor health, IPv6 scope
```

If rule hits rise while business SLOs fall, never call it a success just because "we blocked lots of traffic." Investigate sources, destinations, and affected dependencies.

### 12.4. When are exceptions justified?

An exception is justified only when:

- A verified business requirement exists.
- Source identity, exact destination, expiration, and owner are bounded.
- Security risk is assessed with compensating controls.
- Monitoring and a review date exist.
- It creates no broad allow override neutralizing other blocks.

A legitimate external API caught inside a shared domain/IP requires **evidence-based handling**; never assume every request in that bucket is benign.

### 12.5. Reliability sustains containment

An outage caused by a block often panics on-call staff into tearing down **all** security controls. Prevent this by:

1. Monitoring business SLIs alongside security policies.
2. Writing **narrow policies** from the start.
3. Keeping approvers and rollbacks ready throughout the incident window.
4. Knowing how to tell DNS block responses, firewall drops, and proxy denies apart.
5. Keeping endpoint investigation/EDR active even after a network rollback.

That is why **rollback is part of containment design**, not a sign of failure.

## 13. Telemetry and evidence: proving an IOC block worked

### 13.1. Four evidence tiers

| Tier | Evidence | Insufficient to conclude |
|---|---|---|
| **Policy intent** | Incident decision, IOC record, scope, rule definition | Does not prove rule is in data plane |
| **Control plane** | API update succeeded, config version on PEP | Does not prove traffic actually matches |
| **Data plane** | DNS policy action, firewall deny hit, proxy reject | Does not prove all clients/paths are blocked |
| **Outcome** | Negative test fails for intended reason, positive passes, exfil/C2 stops in scope | Does not prove malware was eradicated from host |

A complete report separates these tiers. Above all, never infer *"fully remediated"* from vanishing C2 alerts if the endpoint lost network connectivity, telemetry broke, or the attacker rotated destinations.

### 13.2. Correlating a blocked connection attempt

```mermaid
sequenceDiagram
    participant H as Endpoint
    participant D as DNS resolver
    participant F as Firewall
    participant P as Web proxy
    participant S as SOC
    H->>D: Query suspicious FQDN
    D-->>H: Policy response / event
    D-->>S: DNS policy hit + source/time
    opt Cached IP or alternate destination
        H->>F: TCP/UDP attempt to IOC IP
        F-->>H: Deny/Drop depending policy
        F-->>S: Rule hit + translated tuple/time
    end
    opt HTTPS request via managed proxy
        H->>P: CONNECT suspicious host
        P-->>H: Deny
        P-->>S: Proxy decision + client identity
    end
```

These branches **do not always occur in the same session**. A host might query DNS and stop; a cached IP skips DNS; a direct socket skips the proxy. SOC must join by **asset identity, timestamp, path, IOC version, and session context**.

### 13.3. Recommended fields to retain

**DNS:**

```text
event_time, resolver_id, client_id/source_ip,
query_name, query_type, response_code/answer,
policy_action, policy_rule_id, zone/version
```

**Firewall:**

```text
event_time, device/zone/interface,
source/destination IPv4/IPv6 and ports, protocol,
pre/post-NAT mapping if available,
action, policy_id, session_id, bytes/packets
```

**Proxy:**

```text
event_time, authenticated_client/workload,
destination host/port, method/URL path only if visible,
action, category/policy, connection/request id,
egress route and proxy instance
```

**Endpoint/security:**

```text
asset ID / Pod UID / service account,
process and parent chain if captured,
EDR alert ID, network connection telemetry,
compromise state, credential revocations
```

These schemas are **logical templates**, not universal vendor defaults. Keep raw bearer tokens, secret-bearing query strings, unnecessary PII, and full HTTP bodies out of logging pipelines.

### 13.4. NAT and time are attribution problems

```text
10:00:00 Pod A uses 10.244.1.20
10:10:00 Pod A deleted
10:11:00 Pod B uses 10.244.1.20
```

A firewall record from `10.244.1.20` at 10:05 belongs to Pod A, **not Pod B** from a 10:20 snapshot. Shared NAT gateway IPs likewise require session/time-aligned mappings.

Sync clocks via NTP/chrony and separate **event time vs ingestion time** so a 10:05 DNS query is not mis-correlated with a 10:10 flow due to collector lag.

### 13.5. Meaningful containment KPIs

| Metric | Purpose | Common trap |
|---|---|---|
| Time to validate IOC | Measure verification speed | Do not skip provenance checks to look faster |
| Time to effective block | Measure until **data-plane effective** | Do not stop the clock at the SOAR button click |
| PEP deployment coverage | Target DNS/FW/proxy units synced | Denominator is expected PEPs, not all devices |
| Blocked connection attempts | Track sources still attempting IOC | Retries/caches inflate counts |
| Unexpected allows after block | Catch bypasses/config bugs | Missing telemetry does not equal zero |
| False positive / collateral incidents | Measure business impact | Requires business owner review |
| Stale IOC rules | Curb policy drift | Expiration does not remove endpoint persistence |
| Sensor data freshness | Prevent blind spots | Offline exporters look like traffic dropped |

Never treat "higher block count = safer" as a standalone KPI. An infected host retrying in a tight loop inflates block counts while remaining unaddressed.

### 13.6. Actionable alerts

Example:

```text
Alert: C2 IOC BLOCK HIT
Source: workstation-test-01
Indicator: beacon.bad.example.test
Policy: DNS ir-045-01 / FW ir-045-02
First seen: [event time]
Last seen: [event time]
Count: [requests / connection attempts]
Business impact: none observed / unknown
Endpoint EDR state: pending investigation
Action: investigate source process and isolate if confirmed
Owner: SOC incident responder
```

An alert saying only `destination IP denied 1000 times` obscures source identity, policy rationale, test vs real status, and urgency.

### 13.7. Protecting monitoring infrastructure

Attackers may clear logs, switch resolvers, route around sensors, or flood SIEMs. Monitoring for IOC blocks requires:

- Exporter/collector heartbeats and missing-data alerts.
- Authenticated/encrypted log transport with buffering/queues.
- Retention and access permissions isolated from compromised assets.
- Auditing of policy edits and disabled telemetry.
- Correlation with independent endpoint/identity/network signals.

**Zero policy hits** can mean three things: attempts stopped, traffic bypassed, or telemetry died. Distinguish them with evidence.

## 14. Layer-by-layer response runbooks

### 14.1. General runbook

```text
1. Classify the incident:
   C2 / exfiltration / phishing / lateral movement / abusive ingress.

2. Verify IOC and affected assets:
   source identity, destination, first/last seen, confidence.

3. Assess urgency and collateral:
   shared CDN, critical SaaS, business owner, active data loss.

4. Choose enforcement:
   DNS for names, firewall for verified IPs, proxy for host/URL.

5. Approve + record:
   incident, rule IDs, scope, expiry, rollback.

6. Deploy appropriately:
   canary where practical, or narrow emergency containment.

7. Verify:
   effective policy + PEP hit + negative test + positive control.

8. Monitor:
   DNS errors, proxy/firewall load, business SLO, residual routes.

9. Investigate host and credentials:
   EDR isolation, malware persistence, identity/DB/API audit.

10. Recover:
    remove temporary rules when risk subsides, preserve evidence.
```

### 14.2. Runbook A — Active C2 domain

**Signal:** workstation generates periodic DNS queries to a C2 domain with corroborated endpoint activity.

**Steps:**

1. Verify exact domain match and client source; rule out sandboxes/security tools.
2. Check for shared hosting or business dependencies.
3. Block via managed recursive resolver/DNS policy with appropriate scope.
4. If a unique C2 IP is verified, consider a narrow egress firewall rule.
5. For browser/HTTP clients, block CONNECT hostname at the SWG.
6. Monitor DNS hits, firewall denies, and direct-IP attempts.
7. Run host containment/hunting and revoke tokens if compromise is indicated.
8. Test approved business destinations and evaluate residual DoH/cached-IP paths.

**Never declare a host clean** solely because the domain stops resolving.

### 14.3. Runbook B — Malware using a hardcoded IP

**Signal:** Endpoint EDR flags a process connecting directly to a verified C2 IP with no DNS lookup.

**Steps:**

1. Verify destination IP/time/protocol/port and whether the IP is dedicated or shared.
2. Deploy an egress firewall deny scoped to the affected source group.
3. If active sessions must be severed, use scoped session-termination tools/APIs.
4. Verify firewall policy hits and test from the identified source.
5. If the IP belongs to a shared CDN, favor host isolation/EDR over broad network blocks.
6. Hunt sibling endpoints exhibiting the same destination/process pattern.
7. Assess whether data left the organization prior to the block.

### 14.4. Runbook C — Phishing URL on a CDN

**Signal:** Phishing URL resides on a shared HTTPS hostname where DNS/IP blocks would cause severe collateral damage.

**Steps:**

1. Extract exact hostname/path and strip tokens/PII from the IOC record.
2. Check whether URL-level controls exist in SWG/browser/email security.
3. If the HTTPS path is hidden inside a CONNECT tunnel, do not claim path blocking is active.
4. Use browser/website reputation, email URL removal, endpoint protection, and targeted access restrictions.
5. Check whether the CDN/IP serves critical applications.
6. Protect users who clicked via password resets/token revocation as needed.
7. Test legitimate URLs on the same hostname within privacy policy limits.

### 14.5. Runbook D — DNS security accidentally blocks IdP or payment endpoint

**Signal:** Following a block, user logins/checkouts fail and DNS error responses jump for legitimate endpoints.

**Steps:**

1. Identify the exact IOC rule and affected dependency.
2. Verify whether the domain/hostname is truly an IOC or shares a parent/service.
3. Narrow or roll back **that specific rule**—do not disable all DNS security.
4. Account for negative caching and resolver replica sync lag.
5. Run synthetic positive authentication/checkout tests without generating real financial transactions.
6. Keep containment on affected hosts via narrow EDR/firewall controls if the IOC remains suspect.
7. Document false-positive cause and add guardrails/approvals for critical services.

### 14.6. Runbook E — Policy deployed yet outbound connections continue

**Signal:** SIEM still observes TCP/443 to the destination after SOAR reported success.

**Steps:**

1. Verify source workload, post-NAT IP, and actual route.
2. Check whether policy synced to active/standby/branch/VPC units.
3. Inspect rule priority, zones/interfaces, and IPv6 policies.
4. Inspect existing sessions/conntrack.
5. Check for VPN, direct egress, proxy, or DoH bypasses.
6. Confirm timestamps and sensors; flow logs may simply be delayed records.
7. Test controlled synthetic traffic against a **lab-equivalent IOC**—never probe real malicious infrastructure.
8. Fix the targeted PEP/rule and report partial containment until verified.

### 14.7. Runbook F — Suspected credential compromise alongside C2 IOC

**Signal:** A cloud/service account shows unusual API calls alongside C2 network traffic.

**Steps:**

- Block verified malicious network destinations within scope.
- Revoke/rotate credentials, tokens, sessions, and keys per procedure.
- Analyze IAM roles, cross-account trusts, object accesses, and application audits.
- Check whether the attacker altered security policies or network routes.
- Harden the workload/host and investigate persistence/lateral movement.
- Inspect app/IAM/data logs for unauthorized actions even over valid connections.

**Network IOC blocks do not replace identity containment.** A leaked token works from completely different IPs.

### 14.8. Runbook G — Bad IOC feed triggers mass blocking

**Signal:** After feed sync, denies spike and numerous apps fail.

1. Pause the offending batch auto-distribution without shutting down the whole security stack.
2. Identify the feed, IOC batches, policy IDs, and change history.
3. Cross-check critical allowlists, source scopes, and business SLOs.
4. Roll back the unverified or collateral-causing batch.
5. Keep high-confidence/urgent IOCs active via targeted endpoint controls.
6. Test business-positive controls, security-negative tests, and policy sync.
7. Fix missing guardrails: confidence gates, rate caps, approvals, or expirations.

### 14.9. Runbook H — Threat actor pivots to permitted egress

**Signal:** After blocking the C2 IP/domain, the compromised workload uses an allowlisted SaaS API or cloud storage.

1. Correlate endpoint processes, user/workload identity, and API object operations.
2. Inspect SaaS audits, upload volume, abnormal scopes, and session origins.
3. Reduce permissions or revoke abused sessions/credentials per IAM/app policy.
4. Apply DLP/CASB/proxy policies where appropriate and authorized.
5. Avoid blocking the entire SaaS/CDN if business impact is disproportionate.
6. Inspect local persistence and security control coverage.

**Behavioral/IOA signals** matter more than static IOCs once attackers shift to legitimate destinations.

## 15. Twelve scenarios analyzing IOC blocking decisions

### Scenario 1 — High-confidence domain IOC resolving to a CDN IP

**Observation:** EDR logs an unfamiliar process querying a distinct hostname resolving to a shared CDN IP.

**Analysis:** Exact domain specificity is high; IP blocking carries severe collateral. DNS resolver and SWG host blocks are primary candidates; firewall IP-wide blocking is unsuitable.

**Verification:** Exact/suffix match accuracy, policy hits from the affected endpoint, legitimate CDN sites still work. Concurrently investigate the process and credential theft.

### Scenario 2 — C2-exclusive IP IOC where process skips DNS

**Observation:** A compromised VM periodically connects to a hardcoded TCP/IP.

**Analysis:** DNS RPZ never touches this traffic. Apply egress firewall blocking at the VM/segment level for the verified exact IP and protocol/port, considering targeted session termination.

**Verification:** Firewall DENY from that exact VM, no host/IPv6/alternate-route bypasses; continue EDR hunting and host isolation.

### Scenario 3 — Wildcard domain block breaks login

**Observation:** The security team blocked a parent domain covering SaaS login subdomains.

**Analysis:** Rule-scoping failure. DNS suffix semantics and allowed critical subdomains were unreviewed. The rule executed correctly, but the decision was flawed.

**Remediation:** Narrow to the exact FQDN, roll back the wildcard, verify caches, login success, and IOC negative tests.

### Scenario 4 — Browser blocked yet CLI service keeps uploading

**Observation:** SWG browser logs show DENY for a phishing host, yet a service using a direct HTTP library keeps connecting.

**Analysis:** PAC/managed proxy governs browsers only, while the service account uses another egress NAT.

**Remediation:** Inventory source apps and routes, enforce workload/network egress rules, and check direct IPv4/IPv6 and QUIC paths—never claim a proxy rule protects all clients.

### Scenario 5 — DNS RPZ returns NXDOMAIN yet host still sends SYNs

**Observation:** Endpoint continues attempting connections to the IOC IP.

**Analysis:** Client holds a DNS cache, hardcoded IP, existing connection, or alternate resolver—or flow logs arrived delayed.

**Remediation:** Correlate event time/source, inspect firewall/EDR state; block the exact IP if safe, and do not delete the DNS rule thinking it failed.

### Scenario 6 — Firewall deny added yet active TCP continues

**Observation:** SOAR policy API succeeded, yet one TCP session keeps transferring bytes past the change time.

**Analysis:** Stateful session grandfathering/conntrack or rule mismatch on source/NAT stage. Also rule out delayed aggregated flow logs.

**Remediation:** Check policy semantics and session states, run authorized targeted session termination, and verify rule hits and app SLOs.

### Scenario 7 — IPv4 blocked successfully while IPv6 stays open

**Observation:** A dual-stack workstation continues reaching the same service over IPv6.

**Analysis:** Only `A`/IPv4 was added to the IOC block; DNS `AAAA` and IPv6 firewall policies were overlooked.

**Remediation:** Inventory IPv6 endpoints/routes, assess IPv6 IOCs separately, deploy matching policies, and test both address families.

### Scenario 8 — DNS security bypassed via DoH

**Observation:** Corporate resolver blocks the domain, yet an app resolves it via HTTPS to another resolver.

**Analysis:** Managed DNS governs only clients using the managed resolver. HTTPS egress carrying DoH escapes UDP/53 policies.

**Remediation:** Device-managed DNS, approved egress destinations, app/proxy posture, and endpoint controls; avoid blocking all HTTPS/443.

### Scenario 9 — Public IP flagged as attacker turns out to be partner VPN egress

**Observation:** WAF logs many anomalous requests from one public IP.

**Analysis:** Likely CGNAT or outbound VPN shared by many users. One account may be abused or running a buggy script.

**Remediation:** Prefer application identity, session/device, rate/behavioral controls, and origin logs; if IP blocking is forced, document collateral, owner, and time bound.

### Scenario 10 — Payment gateway IP blocked, breaking checkout

**Observation:** Business SLIs drop after a threat feed auto-blocks a payment provider IP.

**Analysis:** IP may be shared/reassigned, feed confidence low, and critical dependency validation missing.

**Remediation:** Pause the offending IOC batch, verify approved payment flows, execute a targeted rollback, keep endpoint containment on compromised hosts, and strengthen guardrails.

### Scenario 11 — Security policy enforces yet SIEM shows zero block events

**Observation:** Network probes are properly denied, yet the IOC block-hit dashboard shows 0.

**Analysis:** Rule logging disabled, exporter offline, event sampling, collector lag, timezone skew, or broken SIEM parser.

**Remediation:** Check data-plane rules/counters and independent log delivery; send a controlled lab test event; alert on missing telemetry.

### Scenario 12 — After C2 block, attacker switches to legitimate SaaS

**Observation:** Compromised workload stops calling the IOC domain and starts unusual uploads to a permitted cloud API.

**Analysis:** Permitted business flows can be abused for exfiltration; network IOC blocks are only one layer.

**Remediation:** Host/identity IR, DLP/SaaS API audits, least privilege, endpoint detection, and data-access reviews. Do not blindly block the entire SaaS if business risk is disproportionate.

### 15.13. Cause matrix

| Scenarios | Likely missing control/check | Additional basis |
|---|---|---|
| 1, 3, 10 | Domain/IP granularity, business dependencies | DNS/proxy effective rules, critical allowlists |
| 2, 5, 6 | Hardcoded IPs, caches, active sessions | Firewall/EDR/conntrack evidence |
| 4, 8 | Proxy/DNS bypasses | Actual egress paths, managed device posture |
| 7 | IPv6 coverage | `AAAA` records, IPv6 route/firewall tests |
| 9 | Source IP attribution | Trusted proxy chains, app identity, user sessions |
| 11 | Telemetry loss | PEP hit counters, collector health |
| 12 | Behavioral abuse of allowed flows | SaaS audits, IAM/EDR/DLP |

Every case reinforces one rule: **a policy can be syntactically valid yet target the wrong object, wrong scope, wrong enforcement point, or fail to close the incident**.

## 16. Lab: blocking a simulated IOC at DNS, firewall, and proxy

### 16.1. Objective

Practitioners verify a simulated IOC can be blocked across three layers under realistic conditions, without contacting malicious Internet infrastructure or breaking permitted resources.

**Conduct only inside an isolated network lab** containing:

- A test workstation/client.
- A recursive DNS resolver supporting policy/sinkholing per version.
- A policy-capable egress firewall or router.
- A lab explicit HTTP(S) proxy capable of denying CONNECT hosts by policy.
- Two HTTP(S) test endpoints and one lab DNS test zone.
- A log collector and a basic SLI/dashboard view.

Hostnames `blocked.lab.example.test`, `allowed.lab.example.test`, and documentation-range IPs **do not exist by default**; the lab administrator must provision them inside the sandbox. Never use real IOCs in tests.

### 16.2. Lab topology

```mermaid
flowchart LR
    C["Test Client"] --> D["Managed DNS Resolver"]
    C --> F["Lab Firewall"]
    F --> P["Explicit HTTPS Proxy"]
    P --> B["Blocked test host"]
    P --> A["Allowed test host"]
    D -. "DNS policy event" .-> L["Log Collector"]
    F -. "Deny event" .-> L
    P -. "CONNECT decision" .-> L
```

The client can configure the HTTP proxy to test that layer; meanwhile, firewall rules need a test flow **independent of proxy DNS semantics**, or you must track actual proxy-traversed paths. Keep distinct lab test paths and clear network/identity context to isolate each layer.

### 16.3. Lab policy intent

```yaml
# VENDOR-NEUTRAL PSEUDOCODE - DO NOT RUN DIRECTLY
scenario: mock-c2-block
dns:
  exact_fqdn: blocked.lab.example.test
  response: NXDOMAIN
firewall:
  source_group: test-client
  destination_ipv4: 203.0.113.24/32
  protocol: tcp
  destination_port: 443
  action: deny
proxy:
  authenticated_client: test-client
  method: CONNECT
  destination_host: blocked.lab.example.test
  action: deny
allow_controls:
  fqdn: allowed.lab.example.test
  destination_ipv4: 203.0.113.25/32
  tcp_port: 443
audit:
  incident: lab-ir-001
  owner: training-soc
  expiry: after-lab
```

With reverse proxies/CDNs, map **actual addresses per hop**. In the isolated lab, assign documentation IPs to real test listeners/routes; otherwise timeouts merely reflect missing services, not firewall blocks.

### 16.4. Read-only commands to inspect context

```bash
# On an authorized lab host.
ip -br address
ip route
ip -6 route
cat /etc/resolv.conf

# Read-only rule inspection. Not every host runs both nft and iptables.
sudo nft list ruleset
sudo iptables -S
```

These commands make zero policy changes. Never run `iptables -F`, `nft flush ruleset`, `conntrack -F`, or reset an entire router just to run a test.

### 16.5. Verifying DNS rules properly and improperly

```bash
# Substitute your actual lab resolver IP.
dig @192.0.2.53 blocked.lab.example.test A +time=2 +tries=1
dig @192.0.2.53 blocked.lab.example.test AAAA +time=2 +tries=1
dig @192.0.2.53 allowed.lab.example.test A +time=2 +tries=1
```

Record:

- Expected policy rcode/answer.
- Resolver instance/version and rule ID.
- Client source identity, timestamp, and DNS policy log.
- Positive control `allowed.lab.example.test` working.
- If the blocked domain had no RRset before the lab rule was added, an `NXDOMAIN` result **must not count as PASS** without policy-hit log evidence.

### 16.6. Verifying proxy CONNECT host

An example client command:

```bash
# --proxy is illustrative and requires a configured lab test proxy.
# Never use -k or bypass HTTPS certificate validation.
curl --proxy http://192.0.2.10:3128 \
  --max-time 8 --verbose \
  https://blocked.lab.example.test/

curl --proxy http://192.0.2.10:3128 \
  --max-time 8 --verbose \
  https://allowed.lab.example.test/
```

**Warning:** `--verbose` prints request headers; use only **credential-free synthetic endpoints**, and never copy logs containing secrets into public tickets. If the blocked DNS name fails client-side resolution while the explicit proxy resolves it itself, verify **who resolved it and which policy actually denied it**. A `curl` failure caused by DNS/routing does not prove a proxy block—require a **proxy rule hit**.

### 16.7. Verifying the firewall layer independently

In an authorized lab, run two TCP listeners on routed test IPs unrelated to real C2s:

```text
Firewall negative test:
  Client A → 203.0.113.24 TCP/443: expected DENY

Business positive control:
  Same client → 203.0.113.25 TCP/443: expected ALLOW

Evidence:
  FW rule hit + listener health + actual route
```

Never connect to external Internet IPs. Bind test IPs on interfaces or virtual routers inside an isolated documentation network. Without live listeners/paths, record **NOT RUN** or **INCONCLUSIVE**.

### 16.8. 26-case test matrix

| ID | Case | Expected outcome and evidence conditions |
|---|---|---|
| **IOC-01** | Exact FQDN on managed resolver | Expected policy action + rule-hit log |
| **IOC-02** | Allowed FQDN on same resolver | Resolves normally; positive control |
| **IOC-03** | `A` vs `AAAA` of blocked FQDN | Policy covers both as intended |
| **IOC-04** | Apex vs wildcard subdomain | Matches exact semantics without over-blocking |
| **IOC-05** | Query from alternate resolver replica | Every target PEP runs the right policy version |
| **IOC-06** | Pre/post-TTL/cache query in lab | Separates caching from policy enforcement |
| **IOC-07** | Client bypasses managed resolver | Documents coverage gap/bypass; does not claim full DNS protection |
| **IOC-08** | Exact firewall destination TCP/443 | DENIED from approved source with rule hit |
| **IOC-09** | Approved test IP TCP/443 | ALLOWED with healthy listener |
| **IOC-10** | Firewall rule missing right source zone | Catches mismatch rather than faking PASS |
| **IOC-11** | Active TCP session across policy update | Records session semantics rather than assuming instant drop |
| **IOC-12** | IPv6 equivalent IOC | IPv6 policy works or gap documented |
| **IOC-13** | Proxy CONNECT blocked host | DENIED by proxy policy, not DNS failure |
| **IOC-14** | Proxy CONNECT approved host | ALLOWED via proxy with valid cert verification |
| **IOC-15** | Proxy HTTPS path-only IOC | Recorded **unobservable** if L7 inspection absent |
| **IOC-16** | Browser uses proxy; CLI uses direct egress | Bypass spotted via flows/routes |
| **IOC-17** | Controlled lab QUIC UDP/443 test | Verifies actual enforcement point and coverage |
| **IOC-18** | Shared CDN IP impact simulation | Blocks exact hostname/path if available; business control passes |
| **IOC-19** | NAT source identity correlation | Pre/post-NAT sessions matched accurately by time |
| **IOC-20** | Policy canary update then rollback | Only target rule changed; logs intact |
| **IOC-21** | Negative DNS cache post-rollback | TTL/delay observed per resolver/client |
| **IOC-22** | One PEP replica out of sync | Reports partial containment, not false success |
| **IOC-23** | Log collector temporarily offline in sandbox | Fires telemetry gap alert rather than reading 0 hits as clean |
| **IOC-24** | Low-confidence feed + critical SaaS | Held for review, not auto-blocked |
| **IOC-25** | Endpoint keeps firing EDR alerts post-block | Incident stays open; continue host/identity response |
| **IOC-26** | End-to-end recovery drill | Valid IOC block, stable user SLO, evidenced expiry/rollback |

Cases involving session termination, alternate routes, DoH/QUIC, mirrored traffic, or collector outages **must run in an isolated, authorized lab**. Never generate real C2 traffic or attack partner systems to test.

### 16.9. Standard test record

```text
Test ID: IOC-13
Goal: Verify exact CONNECT hostname blocked by test proxy
Environment: approved isolated lab

Source:
  Client identity / device:
  Proxy configuration:

Destination:
  Blocked test hostname:
  Approved control hostname:

Effective policy:
  Proxy instance, rule ID, policy version:

Expected:
  Blocked host → DENY at proxy
  Allowed host → ALLOW through proxy

Evidence:
  [ ] Proxy DENY log with exact identity/host/time
  [ ] Allowed host positive control successful
  [ ] DNS and route separately validated
  [ ] No user credentials in captured output
  [ ] Business SLO/latency within lab thresholds

Result: PASS / FAIL / INCONCLUSIVE / NOT RUN
Owner:
Timestamp:
Cleanup:
```

### 16.10. When is the lab complete?

Completion requires:

- Exact IOC denied at the right PEP with evidence.
- Business flows unaffected unintentionally.
- Caching, sessions, IPv6, direct egress, and proxy coverage tested within scope.
- Logs/timestamps sufficiently correlated.
- Test rules carry owners/expiries and are cleaned up afterward.
- Zero real malware, new public exposures, or leftover credentials.

**A rule sitting in config is not experimental evidence**; PASS counts must reflect observed traffic and logs.

## 17. Availability, performance, and failure modes of blocking points

### 17.1. Why can IOC blocking trigger system incidents?

Potential side effects:

- Loading hundreds of thousands of DNS RPZ entries spikes memory/lookup/replication overhead.
- Large firewall policy updates slow compilation/propagation.
- Overly broad proxy blocks cause retry storms and auth failures.
- Sinkholes get flooded by thousands of infected clients.
- SOAR API rate limits desynchronize PEPs.
- DNS resolvers/proxies overload when all clients are forced onto one endpoint.
- High-retry IOC logs saturate SIEM pipelines or inflate costs.

Impact depends on hardware and scale, yet **must be measured**. Never assume adding a rule "costs zero CPU because it's control plane."

### 17.2. Metrics to watch

| Component | Metrics to measure | Signals needing action |
|---|---|---|
| DNS resolver | QPS, cache hits, policy lookup latency, SERVFAIL/REFUSED/NXDOMAIN, memory | Rising resolver latency, cache/buffer exhaustion |
| Firewall | PPS, active sessions, conntrack/NAT, CPU, rule hit/drop rates | Session exhaustion, routing/forwarding errors |
| Proxy/SWG | Active connections, CONNECT errors, auth failures, TLS CPU, p95/p99 | Rising 5xx/user latency, saturated proxy capacity |
| Policy controller | API success, config propagation lag, target versions | Unsynced region, post-failover drift |
| SIEM/log pipeline | Ingest lag, queue drops, parser errors, missing sources | Loss of block proof and investigative visibility |
| Business services | Login/checkout success, app SLOs, endpoint health | False positives or broken network paths |

Rising `DNS NXDOMAIN` counts may stem from the new IOC block itself rather than a **DNS outage**. Monitor *approved-domain positive controls* alongside resolver latency.

### 17.3. When DNS resolvers fail

If clients are forced onto enterprise resolvers:

- DNS security ceases if clients fail over to an un-enforced backup resolver.
- Or name resolution stops completely without redundancy.
- Caching resolvers may keep serving stale cached entries, including old blocks.
- Failover may split DNS logs across multiple collector instances.

Define **fail-open vs fail-closed** per business/security goals, test each failure mode, and monitor which resolvers clients actually query.

### 17.4. Firewall and proxy failover

- Stateful firewall pairs may or may not sync session state depending on config.
- New policies may exist on the active unit but miss the standby unit.
- Proxy pools may contain instances running stale IOC categories.
- Load balancers may route clients to a PEP with an outdated policy version.
- Cloud AZ/region failover routes may bypass enforced paths.

Never declare "block successful" from testing one instance in multi-PEP or multi-path environments. Verify **replica/version consistency and failover routes** as authorized.

### 17.5. Calculating coverage

One metric:

\[
\text{Deployment coverage}
= \frac{\text{In-scope PEPs verified with effective policy}}
{\text{Total expected in-scope PEPs}}
\times 100\%.
\]

For instance, 18/20 PEPs holding effective policy = **90% deployment coverage**. Yet this measures **device coverage**, not 90% traffic protection: the two missing PEPs could serve 60% of users.

Combine **traffic-weighted critical path coverage** with source/service inventories rather than judging total risk from device counts alone.

### 17.6. False-positive rates must be clearly defined

Avoid:

```text
false-positive rate = number of business complaints / number of block hits
```

because one bad block impacts many users/requests while retries from one host bloat the denominator. Instead measure:

- Number of rules confirmed as false blocks upon review.
- Number of impacted workloads/business journeys.
- User error-budget burn.
- Time to detect and roll back a false-positive rule.
- Percentage of automated actions reverted by change ID.

If data is incomplete, report **unknown** rather than inventing a precise ratio.

## 18. Evidence preservation, IR coordination, and containment exit criteria

### 18.1. Typical stakeholders

| Role | Responsibility |
|---|---|
| Incident commander | Prioritizes risk, approves emergency decisions, coordinates |
| SOC/Threat intelligence | Verifies IOCs, provenance, correlation, detections |
| DNS/network/firewall team | Selects PEPs, rule precedence, changes/rollbacks |
| Web proxy/identity team | URL/CONNECT controls, device/user identity, privacy |
| Endpoint/EDR team | Host isolation, process investigation, malware eradication |
| Cloud/Kubernetes platform | SG/NSG/routes/CNI, workload inventory, IaC controls |
| Application/business owner | Evaluates legitimate flows, SLOs, false positives |
| Privacy/legal/compliance (as needed) | Data scope, notifications, evidence retention |

**You do not need sequential multi-committee meetings for every IOC** when emergency change policies exist, yet on-call staff must know **exact delegated thresholds** and escalation triggers.

### 18.2. Chain of custody and sensitive data

When retaining IOC/flow logs/PCAPs:

- Record source event timestamp, collection timestamp, and timezone.
- Hash and preserve originals per legal/retention policies.
- Enforce RBAC and access audit logs.
- Keep raw credentials/session cookies, full user URLs, and private keys out of tickets and external feeds.
- Link IOC records, rule IDs, incident IDs, and log evidence.
- Enforce retention/secure deletion and legal holds where applicable.

A file hash proves bytes remained unchanged since hashing; **it does not prove the IOC is malicious or logs are complete**.

### 18.3. Incident states that must never be conflated

| State | Meaning |
|---|---|
| **IOC identified** | Suspicious indicator logged |
| **IOC validated** | Sufficient evidence for decision-making |
| **Policy deployed** | Management/control plane accepted config |
| **Policy effective** | Data-plane evidence verified across defined scope |
| **Containment achieved** | In-scope attack paths restricted and residual risks managed |
| **Eradication achieved** | Malware/persistence and technical root causes fixed |
| **Recovery verified** | Services/identities safely restored and operating |
| **Incident closed** | Report, lessons learned, owners, and follow-ups complete |

An incident at `Policy deployed` must never jump straight to `Incident closed`.

### 18.4. Exit criteria for the containment phase

Document:

1. **Affected assets identified** with certainty levels and remaining unknowns.
2. **Confirmed IOC(s)** with provenance, timestamps, and confidence.
3. Targeted **communication paths** blocked or mitigated alternatively.
4. Effective-policy + deny-event tests at involved DNS/firewall/proxy targets.
5. Healthy business-positive controls and logging pipelines.
6. Assessment of existing sessions, hardcoded IPs, DoH, IPv6, and proxy bypasses.
7. Host/identity/data investigations assigned owners and schedules.
8. Rule expirations, reviews, and rollbacks defined.

Not every incident needs all three layers (DNS/firewall/proxy) when one is unsuitable; what matters is **verified risk reduction across the scoped threat paths**.

### 18.5. Final decision report template

```text
Incident ID:
Affected sources and identities:
Threat assessment:
IOC(s) with confidence and last_seen:
Blocking policy rationale:

DNS:
  Resolver/policy ID/version:
  Coverage / cache / IPv4/IPv6 behavior:
  Evidence:

Firewall:
  PEP/zone/direction/rule:
  NAT / sessions / IPv6:
  Evidence:

Proxy:
  Host or URL visible?
  CONNECT/TLS behavior:
  PEP/identity and evidence:

Business collateral:
  Positive controls:
  SLO change:

Residual risks:
  Alternate DNS, direct IP, QUIC, SaaS, credentials:

Next steps:
  Endpoint / IAM / app remediation:
  Rule expiry / review owner:
  Detection changes:
  Rollback reference:
```

### 18.6. Post-incident review: turning temporary IOCs into durable controls

After the incident, answer:

- Why could the compromised source reach C2 in the first place?
- Was egress network segmentation overly permissive?
- Should managed DNS/proxies/identities be mandated for this workload tier?
- Can IOA detections catch the behavior if domains/IPs rotate?
- Do EDR, patching, secrets management, or DB authorizations need updates?
- Which temporary IOC rules can be retired safely?
- Where did we impact legitimate users, and what prevents recurrence?

**The goal is not an infinite blocklist**, but earlier detection/prevention, narrower blast radii, and faster response next time.

## 19. Review questions and guided answers

### Question 1. What is an IOC, and which IR phase does IOC blocking primarily serve?

**Guidance:** An IOC is an indicator suggesting compromise or malicious activity (domain, IP, URL, file hash, etc.). Network IOC blocking is primarily **containment**; it neither removes persistence nor proves data remained untouched.

### Question 2. Why do IOCs differ from IOAs?

**Guidance:** IOCs are specific artifacts like domains/IPs, whereas IOAs describe behaviors or action sequences. Because attackers rotate domains/IPs quickly, pair static IOCs with behavioral detection.

### Question 3. Why shouldn't a 50,000-IP threat feed be auto-blocked wholesale?

**Guidance:** Feeds vary in freshness/confidence, cloud IPs reallocate, CDNs share IPs, and business impact can be severe. Require validation, deduplication, guardrails, approvals, and scoping/expiry.

### Question 4. Does a DNS block stop a client using a hardcoded IP?

**Guidance:** No, if the client bypasses the policy-enforcing resolver. Pair with endpoint controls and precise egress firewall rules when authorized.

### Question 5. Are `NXDOMAIN` and `REFUSED` identical?

**Guidance:** No. NXDOMAIN states the name does not exist; REFUSED means the resolver rejected the query. Caching, retries, and client fallback behaviors differ.

### Question 6. What risks accompany DNS sinkholing?

**Guidance:** Requires defender-managed hosts/networks, capacity, privacy controls, handling of TLS/HTTP errors, logging, and preventing open-proxy abuse. Never sinkhole to arbitrary third-party IPs.

### Question 7. What is RPZ and its enforcement scope?

**Guidance:** A local response policy on supporting resolvers using QNAME/response triggers. It affects only clients/resolvers traversing that PEP; test wildcard/apex/DNSSEC behavior.

### Question 8. Why might blocking `*.bad.example.test` miss `bad.example.test`?

**Guidance:** Wildcard, exact, and parent matching depend on DNS product semantics; explicitly test and cover apex names rather than assuming.

### Question 9. What is the pitfall of extracting a C2 domain's IP to block on a firewall?

**Guidance:** It may be a shared CDN/hosting IP or rotate rapidly; verify ownership, TTLs, legitimate tenants, and scope first.

### Question 10. Why might an active TCP session keep running after adding a firewall deny rule?

**Guidance:** Stateful connection tracking, lack of re-evaluation, proxy upstream sessions, or delayed flow logs. Check session semantics and run authorized targeted termination.

### Question 11. Does a firewall rule blocking TCP/443 block HTTP/3?

**Guidance:** Not necessarily; HTTP/3 typically uses QUIC over UDP/443. Check exact protocols, app behavior, and egress paths.

### Question 12. Why avoid blocking all UDP/443 out of fear of QUIC C2?

**Guidance:** Breaks legitimate services and worsens fallback/latency; require specific IOCs, target scoping, app/proxy support, and business tests.

### Question 13. Do `RequestAuthentication`/mTLS in a service mesh replace firewall IP IOC blocks?

**Guidance:** Not fully. Mesh validates service principals/authZ for enrolled mesh traffic; direct IP egress, host traffic, and unenrolled workloads sit outside mesh scope. Combine controls along the path.

### Question 14. Does a non-TLS-inspecting HTTPS CONNECT proxy see URL paths?

**Guidance:** Generally no; it sees the `host:port` CONNECT authority and client identity, while HTTPS payloads/paths remain encrypted inside the tunnel.

### Question 15. When is proxy URL-path blocking better than a firewall IP block?

**Guidance:** When the IOC is one malicious path on a shared CDN and the proxy has authorized L7 visibility; IP blocking causes massive collateral.

### Question 16. When does DoH defeat a DNS block?

**Guidance:** When an app queries an external resolver directly over HTTPS outside managed DNS. Managed endpoints, egress rules, and proxies curb routes; blocking port 53 alone fails.

### Question 17. Can you infer user identity from a source NAT IP?

**Guidance:** No; multiple clients/workloads share NAT. Correlate time-aligned NAT sessions, auth logs, and trusted user/device/workload identities.

### Question 18. Why is `X-Forwarded-For` not always trustworthy?

**Guidance:** Clients can spoof headers; trust it only when stripped/normalized by a trusted proxy chain per policy.

### Question 19. Why block and test both IPv4 and IPv6?

**Guidance:** Dual-stack endpoints/routes continue via IPv6 if only IPv4 is denied. Test `AAAA` records, global IPv6, and PEP IPv6 policy scope.

### Question 20. When must rule priority and exceptions be verified?

**Guidance:** On every policy deployment; engines differ on first-match, allow exceptions, zones, and global/local precedence. Inspect effective rules and hit logs.

### Question 21. Is "deployed" status in a management console enough to declare containment complete?

**Guidance:** No. Require data-plane evidence, negative/positive tests, exact source/path validation, and policy version verification across all target PEPs.

### Question 22. How does an HTTPS `403` from a proxy differ from a firewall `DROP`?

**Guidance:** `403` is an L7 response from a component; `DROP` is a packet forwarding verdict. Identify which proxy/WAF/app returned the status rather than assuming a firewall caused it.

### Question 23. What does a `curl timeout` to a non-existent dummy domain prove?

**Guidance:** Nothing about DNS/firewall/proxy enforcement—it could simply be missing DNS or no route/listener. Use real mock endpoints, policy hits, and approved positive controls.

### Question 24. Why do automated threat feeds need rate limits and CIDR-width guardrails?

**Guidance:** To prevent a bad feed from pushing sweeping broad denies that wreck availability and resist rollback.

### Question 25. Do IOC rules need expirations?

**Guidance:** Yes—risk-based reviews and expirations prevent stale blocks on reassigned cloud IPs or shared hosts; extensions require fresh evidence.

### Question 26. After removing a DNS block, why might clients still receive NXDOMAIN?

**Guidance:** Negative DNS caching, unsynced resolver replicas, or client caches. Verify effective policy and manage cache/TTL windows per plan.

### Question 27. Is total block count a good standalone security KPI?

**Guidance:** No. One retrying host inflates hit counts. Measure outcomes, incident scope, source attribution, false positives, coverage, and telemetry health.

### Question 28. Why can't standard cloud SGs/NSGs or Kubernetes NetworkPolicies block URL paths?

**Guidance:** They enforce primarily at L3/L4. URL/HTTP semantics live at L7, requiring proxies, meshes, or app policies with proper visibility.

### Question 29. If a Kubernetes NetworkPolicy named `deny-c2` exists in the API, is the C2 IP definitely blocked?

**Guidance:** No. Standard NetworkPolicy lacks explicit deny semantics; ALLOW rules combine additively and rely on CNI enforcement. Check effective rules and traffic tests.

### Question 30. An IOC block succeeded yet EDR still shows a malicious process—what next?

**Guidance:** Keep the incident open. Continue host isolation/remediation, credential revocation, hunting, and data-access investigation.

### Question 31. Why store event timestamps and ingestion timestamps separately?

**Guidance:** Log exports/collectors lag; using ingestion time alone misclassifies pre-block connections as "policy bypasses."

### Question 32. How do you distinguish "zero IOC hits" from a blind sensor?

**Guidance:** Exporter heartbeats, ingestion freshness, independent probes, PEP counters, and expected log-source monitoring.

### Question 33. When can blocking an inbound attacker IP hurt legitimate users?

**Guidance:** When the IP is CGNAT, a CDN, or a corporate VPN shared by many users. Prefer identity-aware WAF/proxy/rate controls.

### Question 34. Does IOC blocking replace application object-level authorization?

**Guidance:** No. Attackers can abuse permitted apps/SaaS destinations to exfiltrate data; IAM, app audits, DB roles, and DLP remain essential.

### Question 35. What does "partial containment" mean?

**Guidance:** Some PEPs/paths enforce the block while others lack sync or retain bypasses; report accurately so the incident commander can act.

### Question 36. What evidence is required before closing the containment phase?

**Guidance:** Validated IOCs, affected assets/scopes, effective rules/negative tests, business-positive controls, residual-path checks, endpoint/identity actions, and owner/expiry/rollback.

## 20. Checklist for blocking IOCs at DNS, firewall, and proxy

### 20.1. Pre-decision

- [ ] Incident ID, severity, approver, and owner identified.
- [ ] IOC has clear provenance, first/last seen, context, confidence, and data type.
- [ ] IOC vs IOA distinguished, with rationale for blocking instead of monitor-only.
- [ ] IPv4/IPv6, IDN/Punycode, hostname normalization, URL path, and port/protocol verified.
- [ ] Shared IP/CDN/ASN, public suffix, dynamic hosting, and false-block risk evaluated.
- [ ] IOC linked to time-anchored affected assets/workloads and actual network paths.
- [ ] Impact analysis on users, business flows, and critical dependencies completed.
- [ ] Complementary host/EDR/IAM controls identified rather than treating network blocks as complete.

### 20.2. DNS containment

- [ ] Verified which managed resolvers/DNS security services clients actually use.
- [ ] Exact/wildcard/suffix/apex semantics checked to avoid over-blocking parent domains.
- [ ] RPZ or resolver policy properly enabled with rule/action logging and clear versioning.
- [ ] NXDOMAIN/REFUSED/NODATA/sinkhole chosen intentionally with caching/availability effects understood.
- [ ] DNSSEC and signed-response behavior verified for the resolver.
- [ ] `A`, `AAAA`, CNAME chains, and expected legitimate domains checked.
- [ ] Visibility and mitigations assessed for DNS caches, hardcoded IPs, DoH/DoT/DoQ, and external resolvers.
- [ ] Any sinkhole is organization-owned with adequate capacity and privacy controls.
- [ ] Positive query control and policy-specific logs confirm the block, not a random NXDOMAIN.

### 20.3. Firewall and network segmentation

- [ ] Rule matches right source/zone/identity, destination IP, port, protocol, and direction.
- [ ] Broad CIDRs/ASNs/shared public IPs not blocked without sufficient justification.
- [ ] NAT mappings, transit/peering/cloud routes, and direct egress bypasses checked.
- [ ] Active/standby firewalls, rule order/priority, and allow exceptions checked.
- [ ] Existing sessions/conntrack and targeted termination options evaluated.
- [ ] IPv4 and IPv6 datapaths and rules verified.
- [ ] Cloud SG/NSG, CNI, and host firewall semantics verified per platform.
- [ ] Never assumed standard NetworkPolicy enforces explicit DENY based solely on an object named `deny`.
- [ ] Firewall rule hits/flow verdicts, source-originated tests, and positive controls verified.

### 20.4. Proxy/SWG/WAF

- [ ] Clarified whether forward proxy, SWG, reverse proxy/WAF, or egress gateway is the PEP.
- [ ] Verified whether proxy sees HTTP hostname, CONNECT authority, TLS SNI, or URL path.
- [ ] Never promised URL path blocking over HTTPS CONNECT tunnels lacking L7 visibility.
- [ ] TLS inspection/decryption policies, compatibility, and privacy checked where applicable.
- [ ] HTTP/3/QUIC, ECH, split tunnels, PAC/`DIRECT`, and direct socket egress evaluated.
- [ ] Proxy logs capture authenticated identity, hostname/action/policy/version within privacy bounds.
- [ ] Positive test executed for legitimate sites on shared infrastructure where relevant.
- [ ] Entire services/cloud providers not banned for one URL path when surgical alternatives exist.

### 20.5. Policy rollout and automation

- [ ] Decision record, owner, change approval/emergency authority, and rollback ID documented.
- [ ] IOC policies versioned, separating control-plane deployed from data-plane effective.
- [ ] Canary/simulator/report-only used where product and urgency allow.
- [ ] Automation enforces confidence gates, dedup, rate limits, critical allowlists, and blast-radius thresholds.
- [ ] High-impact blocks (broad ASN/CIDR, critical SaaS) require human approval per policy.
- [ ] Per-PEP status tracked, catching partial syncs and failover/replica versions.
- [ ] Temporary rules have expiries/reviews and safe cleanup so they do not become stale clutter.
- [ ] Kill switch halts faulty batches without turning off all controls.
- [ ] Never flush all firewall sessions, disable DNS security, or open all egress to recover from one bad IOC.

### 20.6. Verification and operations

- [ ] Negative test denied for the right reason at the exact DNS/firewall/proxy PEP.
- [ ] Positive business control to approved destinations continues to succeed.
- [ ] Test data uses real endpoints/listeners/paths; missing-record timeouts never marked PASS.
- [ ] Evidence captures source identity, policy ID, timestamp, and log pipeline health.
- [ ] DNS caches, existing sessions, direct IPs, IPv6, and proxy bypasses verified within scope.
- [ ] App SLIs, DNS latency, proxy throughput, firewall/NAT sessions, and log ingest health checked.
- [ ] Lost telemetry/collectors reported as coverage gaps, never interpreted as zero attacks.
- [ ] Denied attempts distinguished from successful malicious actions in app/DB/IAM logs.

### 20.7. Investigation and post-incident review

- [ ] Endpoint/process/credential compromise assigned an owner beyond network block rules.
- [ ] EDR/hunting/host isolation, IAM credential revocation, and app data reviews executed as needed.
- [ ] Incident record honestly documents residual risks, coverage gaps, and collateral.
- [ ] PCAPs/logs/IOCs follow data minimization, access controls, retention, and chain of custody.
- [ ] On recovery, roll back the exact rule and check negative caches, replica sync, and active sessions.
- [ ] MTTD/MTTC or time-to-effective-block reported with explicit timestamp definitions.
- [ ] Expired IOCs reviewed/retired, especially reassigned cloud IPs and shared CDNs.
- [ ] Behavioral detections and egress/segmentation architecture updated to reduce recurrence.

### 20.8. Final decision summary table

| Objective | Appropriate control | Mandatory evidence |
|---|---|---|
| Block confirmed C2 name | Managed DNS RPZ/security policy | Query policy action + positive resolver test |
| Block hardcoded C2 IP | Source-scoped egress firewall/host policy | Rule hit and packet/flow verdict |
| Block malicious URL on shared domain | L7-aware SWG/browser/email defense | URL-specific deny + legitimate content allowed |
| Block inbound HTTP abuse | WAF/reverse proxy/identity/rate policy | Trusted source attribution + app outcome |
| Block direct-IP/DoH/proxy bypass | Managed endpoint + egress network controls | Actual path/source tests and logs |
| Curb lateral movement | Internal firewall/CNI + mTLS/app auth | Forbidden path denied and business path allowed |
| Respond to credential theft | IAM/session/token revocation + EDR | Invalidated sessions, audit, and endpoint evidence |
| Catch unsynced IOC policy | Policy version/PEP coverage + probes | Per-PEP effective state, zero missing targets |
| Minimize false positives | Scoped exact rules + approvals/expiry | SLO/critical-service positive controls |
| Close containment phase | Effective network + endpoint/identity actions | IR evidence, residual risk, and owner |

**Key takeaway:** **DNS blocks how an app resolves names, firewalls block network flows by IP/protocol/port, and proxies block requests/destinations they actually observe.** Each layer covers different scopes and can be bypassed via caches, hardcoded IPs, encrypted DNS, QUIC, NAT, or alternate routes. During incident response, turn an IOC into a rule only when substantiated, with known collateral, an owner/expiry/rollback, and data-plane verification. Success is measured not by blocklist size, but by **containing attack behavior, keeping legitimate operations running, and eradicating root causes across endpoints, identities, and applications**.
