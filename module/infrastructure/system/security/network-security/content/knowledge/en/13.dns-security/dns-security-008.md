# Split-Horizon DNS: Network-Perspective Name Resolution and Trust Boundaries

Suppose an enterprise hosts a portal at `portal.example.test`. Employees on the corporate network must reach the application's private address, while Internet customers must use the public entry point behind a WAF/CDN. If both groups received the exact same DNS address, the enterprise might have to hairpin internal traffic out to the Internet—or worse, inadvertently expose the internal-only address or path.

**Split-horizon DNS** (also called *split-view* or *split-brain DNS* in some contexts) lets **the same domain name return different DNS answers depending on the query's perspective/source and resolution policy**. This architecture ties directly into the **DNS security** chapter of **SECURITY_NETWORK_SECURITY**: combining network boundary controls, firewalls, VPN/ZTNA, DNS protection, IDS/IPS, cloud workloads, and monitoring to deliver accurate connectivity, limit service exposure, and troubleshoot verifiably.

Crucially: **DNS helps a client find a target, not grant permission to access it.** A leaked, guessed, or otherwise obtained internal DNS answer must never become an unauthorized access path to an application.

## 1. Understanding Split-Horizon Through an Example

### 1.1. One Name, Two Valid Answers

Suppose the enterprise uses `portal.example.test`:

| View | Client and Resolver | A Answer for `portal.example.test` | Intent |
|---|---|---|---|
| **Internal** | Managed employee workstation using internal DNS | `10.20.30.15` | Route to internal portal's private ingress |
| **External** | Internet client querying public DNS | `203.0.113.80` | Route to public edge/WAF |
| **Remote via VPN** | Host on VPN with proper split-DNS policy | `10.20.30.15` | Access private path when authorized |
| **Guest Wi-Fi** | Guest using public/guest resolver | `203.0.113.80` | Prevent seeing private resolution path |

The domain `example.test` and range `203.0.113.0/24` here are for **illustrative documentation/labs**, not live endpoints. `10.0.0.0/8` IPs are private addresses; for lab builds, select networks you genuinely manage and avoid overlapping existing ranges.

From the user perspective:

~~~text
Internal machine:
    portal.example.test  -> 10.20.30.15

External machine:
    portal.example.test  -> 203.0.113.80
~~~

The two answers **do not have to** differ only in A records. An architecture can differ in AAAA (IPv6), CNAME, SRV, TXT, or records on subdomains. Conversely, some names must return identical answers across views, such as external service names that employees should access via the exact same endpoint.

### 1.2. Split-Horizon Differs from VPN "Split Tunneling"

Two commonly confused concepts:

- **Split-horizon DNS:** decides **which resolver returns which DNS data** based on view/namespace/policy.
- **Split tunneling:** decides **which IP traffic traverses the VPN tunnel vs. going directly to the Internet**.
- **Split DNS on VPN:** clients can be configured to send queries for internal domains to a VPN resolver while other domains go to normal resolvers. This is one way to implement split-horizon, yet does not mean all IP traffic traverses the VPN.

A host with working VPN split tunneling that sends DNS to a public resolver may receive the **public address**; conversely, a host receiving the private address without a valid route/VPN/firewall rule to the private network still cannot connect.

## 2. DNS Mechanics Behind Views

### 2.1. Distinct DNS Roles

| Component | Responsibility | Relation to Split-Horizon |
|---|---|---|
| **Client stub resolver** | Sends DNS queries from OS/apps | Chooses DNS servers or routes by suffix, interface, VPN |
| **Recursive resolver** | Resolves names via cache, forwarders, or DNS recursion | Selects private zones, forwarding rules, or internal views |
| **Authoritative DNS** | Supplies authoritative answers for a zone | May maintain separate public/private zone datasets or views |
| **Forwarder** | Relays certain queries to another upstream DNS | Must align suffixes, transport, recursion, and trust boundaries |
| **DNS cache** | Holds results per TTL and policy | Must avoid mixing internal/external answers across client groups |

Deployments may run two separate **authoritative zone datasets**, or configure **DNS views** on one server; clients normally query a **recursive resolver** rather than contacting authoritative servers directly. The query path determines **which source IP** authoritative DNS sees when selecting a view.

### 2.2. Internal vs. External Flows

~~~mermaid
flowchart TB
    IN["Internal machine"] --> RI["Internal recursive resolver"]
    EXT["Internet machine"] --> RE["Public recursive resolver"]
    RI --> ZI["Private DNS zone/view"]
    RE --> ZE["Public authoritative DNS"]
    ZI -->|"portal = 10.20.30.15"| PI["Private ingress"]
    ZE -->|"portal = 203.0.113.80"| PE["Public WAF / CDN"]
    PI --> APP["Application with AuthN/AuthZ"]
    PE --> APP
~~~

In the diagram, internal resolvers answer from private zones while public resolvers receive public data. This is a **reference model**, not a requirement that every system deploy two DNS clusters. Routers, firewalls, VPN connections, caches, and return paths are omitted for clarity.

**Key reasoning point:** if authoritative DNS chooses a view based on the **IP of the direct caller**, it sees the IP of a recursive resolver, forwarder, or NAT gateway—**not the end user's IP**. Never treat source-IP view selection as proof of end-user authentication.

### 2.3. Separating Namespaces vs. Separating Answers for the Same Name

Two common patterns:

1. **Same name, different answers:** `portal.example.test` points to private ingress inside the corporate network and public edge on the Internet.
2. **Dedicated internal-only zone:** `db.corp.example.test` or a private subdomain exists solely in internal DNS; public DNS publishes no records for it.

The second pattern reduces confusion when public and private services must stay clearly distinct. The first pattern keeps a single URL consistent for employees inside or outside the office, yet imposes stricter requirements on caching, DNSSEC, certificates, VPNs, routing, and testing.

## 3. Architectures for Deploying Split-Horizon DNS

### 3.1. Two Separate DNS Systems

A common design:

- **Public authoritative DNS** hosted on public DNS infrastructure, publishing only Internet-approved data.
- **Internal recursive resolver** used by corporate/VPN devices, hosting or forwarding required private zones while resolving other names normally.
- **Network firewalls and access controls** restricting who queries internal DNS, who reaches private endpoints, and who administers zones.

Benefit: lowers the risk of misconfiguring public and private authoritatives on the same instance. Trade-off: requires syncing records **intended to match** across both sources with verifiable change management.

### 3.2. DNS Views Within One Authoritative Engine

Some products (such as BIND) support multiple *views*, each with separate zone data and policies. The server picks a view using supported conditions, commonly source IP groups, interfaces, or other criteria.

Benefit: one service answers differently per caller. Risk: **view evaluation order**, shared caches, shared forwarders, and flawed ACLs can leak internal answers or serve wrong data.

### 3.3. Cloud Private DNS and Hybrid Forwarding

Cloud platforms provide private DNS zones, VPC/VNet-scoped resolution, or resolver endpoints. Hybrid environments commonly use conditional forwarders:

~~~mermaid
flowchart LR
    ON["On-prem client"] --> RN["On-prem resolver"]
    RN -->|"corp.example.test"| EP["Cloud inbound DNS endpoint"]
    EP --> PZ["Private zone / cloud resolver"]
    RN -->|"Other public names"| PUB["Public DNS resolution"]
    VM["Cloud workload"] --> CR["Cloud resolver"]
    CR --> PZ
    CR --> PUB
    PZ --> IP["Private service endpoint"]
~~~

This model requires **network connectivity between the on-prem resolver and the cloud inbound endpoint**, firewall permits for DNS, proper bidirectional rules, and IAM controls over zones/endpoints. If the hybrid link drops, document which names stop resolving and define appropriate failover policies.

## 4. BIND 9 Example with Two Views

The following example illustrates **structure**, not a complete production configuration. You must adjust paths, permissions, BIND version, listening interfaces, authoritative records, and infrastructure specifics.

### 4.1. Selecting Views Based on Observed Client

~~~conf
// named.conf - illustrative snippet for a lab authoritative server.
acl "trusted_dns_clients" {
    10.20.0.0/16;
    192.168.50.0/24;
    localhost;
};

view "internal" {
    match-clients { trusted_dns_clients; };
    recursion no;

    zone "example.test" {
        type primary;
        file "/etc/bind/zones/example.test.internal";
    };
};

view "external" {
    match-clients { any; };
    recursion no;

    zone "example.test" {
        type primary;
        file "/etc/bind/zones/example.test.external";
    };
};
~~~

Explanation:

- `trusted_dns_clients` is solely an **ACL matching the source address seen by the server**. A shared DNS forwarder or NAT can cause many clients to match the same view.
- `internal` must precede `external` with an appropriate match clause. The `external` view uses `any` at the end to catch remaining sources.
- `recursion no` illustrates an authoritative server declining recursion for the Internet; **never turn public DNS into an open resolver**. In real deployments, separating recursive resolvers from authoritatives further reduces risk.
- Both views can declare the **same zone name** pointing to separate zone files. Protect file read permissions and zone edit access.
- `localhost`, `192.168.50.0/24`, and `10.20.0.0/16` are examples only. Never add guest networks or untrusted VPN pools to the ACL if they must not see private zones.

This snippet **omits full options, listeners, logging, DNSSEC, zone transfers, and security hardening**. BIND enforces specific view syntax rules: when using views, all zones must sit inside views rather than being arbitrarily declared globally outside views.

### 4.2. Zone Data Across Two Views

Example internal zone file:

~~~dns
$TTL 300
@ IN SOA ns1.example.test. hostmaster.example.test. (
    2026112801 3600 900 604800 300 )
  IN NS ns1.example.test.
ns1     IN A 10.20.0.53
portal  IN A 10.20.30.15
api     IN A 10.20.30.16
~~~

External zone file:

~~~dns
$TTL 300
@ IN SOA ns1.example.test. hostmaster.example.test. (
    2026112801 3600 900 604800 300 )
  IN NS ns1.example.test.
ns1     IN A 203.0.113.53
portal  IN A 203.0.113.80
api     IN A 203.0.113.81
~~~

Serial numbers are illustrative. When updating zones, manage serials consistently so secondaries detect edits; full deployment includes primary/secondary config, NOTIFY, transfer ACLs/TSIG where needed, and DNSSEC signing. Illustrative public IPs are documentation ranges—**never use them as live infrastructure addresses**.

### 4.3. Why Syntactically Valid Configs Can Still Be Insecure

| Mistake | Consequence | Check |
|---|---|---|
| Overly broad internal ACL | Out-of-policy clients receive private IPs | Test queries from guest/VPN/forwarders and externally |
| Wrong default view order | Internal clients get public answers or vice versa | Verify match order and source IP seen by server |
| Shared forwarder across groups | Answers depend on forwarder IP, not caller group | Trace actual query path and resolver separation |
| Public open recursion | Unauthorized usage and DNS amplification risk | Never serve public recursion without intent and safeguards |
| Unrestricted zone transfers | Exposes hostname inventory or full zone data | Restrict AXFR/IXFR to authorized secondaries |
| Inconsistent DNSSEC/TTL | Validation errors, stale data, flaky lookups | Test validating resolvers, TTLs, and caches per view |
| Public record referencing private name | Public clients receive CNAME to unresolvable internal name | Inspect CNAME/AAAA chains and DNS dependencies |

These examples are not instructions to expose public authoritative DNS without security review. In production, prefer existing managed DNS platforms, config reviews, and change windows with rollback.

## 5. Resolution for Remote Employees and VPN/ZTNA

### 5.1. DNS Flow When VPN Connects

~~~mermaid
sequenceDiagram
    participant U as Employee laptop
    participant V as VPN / OS DNS policy
    participant R as Internal resolver
    participant A as Private application
    U->>V: Query portal.example.test
    V->>R: Send DNS per pushed suffix and policy
    R-->>V: A = 10.20.30.15
    V-->>U: Return private address
    U->>A: Connect over authorized route
    A-->>U: App enforces authn/authz
~~~

To use the private path successfully, all of these must hold **simultaneously**:

1. The device has an **authorized resolver** serving the private view.
2. DNS policy accurately routes queries for internal names to the internal resolver.
3. Routing/VPN or ZTNA provides reachability to the private endpoint.
4. Destination firewalls/ACLs permit the flow by identity/device/policy.
5. The application verifies authentication/authorization and matching TLS certificates.

Simply "knowing the private IP" satisfies none of those network or auth gates. Split-horizon **is not a VPN authorization control**.

### 5.2. Common Endpoint Issues

- VPN pushes the right DNS server, yet the OS prioritizes another interface's resolver or applies unexpected search suffixes.
- Browsers/apps use DNS over HTTPS (DoH), DNS over TLS (DoT), or custom resolvers bypassing OS split DNS.
- Host resolves the private IP yet lacks routing, firewall rules, or ACLs on the access path.
- Stale public/private answers linger in local caches when users connect/disconnect VPN.
- Client uses a public IPv6 AAAA record while private A points internally; the app prefers IPv6.
- Policy handles full FQDNs properly, yet the app calls another name, short name, or CNAME chain outside the suffix rule.

Do not "fix" this by blindly forcing all devices to disable encrypted DNS without an approved architecture. In enterprises, govern resolvers/DoH/DoT through OS capabilities, endpoint policies, and privacy models.

### 5.3. VPN Is Only Part of the Boundary, Not All of It

VPN users may span employees, contractors, and managed devices with varying trust levels. Dumping all VPN pools into one broad internal DNS view can expose inappropriate hostnames. You may need **multiple views**, group-scoped DNS policies, or separate zones combined with application authorization and network segmentation.

## 6. DNSSEC and Split-Horizon

**DNSSEC** uses signatures and trust chains so resolvers can verify DNS data authenticity/integrity across signed scopes. It **does not encrypt queries** and provides no user authorization.

In split-horizon, if the **public zone is DNSSEC-signed** while the private version carries different internal data, design how internal resolvers verify private data consistently.

### 6.1. Why Can SERVFAIL Appear?

Suppose public `example.test` has a DNSSEC chain trusted by public resolvers. Meanwhile, the internal resolver points to an unsigned private `example.test`—or one signed with keys mismatching public validation expectations. Depending on resolution flow and trust config, a validating resolver may mark the private answer **bogus** and return `SERVFAIL` instead of serving the private record.

Key reminders:

- An internal server returning `NOERROR` when queried directly **does not prove** a validating recursive resolver will accept the answer.
- Each view may require aligned signing/trust chains, or intentional product-specific private trust/validation overrides.
- Never disable DNSSEC validation system-wide merely to work around a misconfigured private zone; doing so strips protection from public domains.
- Negative responses (`NXDOMAIN`, `NODATA`) also involve DNSSEC proofs, caching, and view differences.

If dedicating a separate subdomain to private DNS, still evaluate **parent delegation and DNSSEC**. An internal namespace unpublished on the Internet can follow a different trust model than a signed public zone.

### 6.2. Checking DNSSEC at the Right Point

`dig +dnssec` requests related DNSSEC data where present, yet **seeing `RRSIG` or `AD` alone is not enough to diagnose every issue**. Know whether the resolver actually validates, which trust anchors it holds, and whether forwarding/overrides alter answers. Validating tools like `delv` (where installed) or recursive resolver logs assist verification.

Avoid using `dig +trace` as sole evidence for split DNS: tracing follows public DNS delegations and can **bypass the internal recursive resolver's view routing** used by real clients.

## 7. Caching, TTL, and Negative Responses

A 300-second TTL does not mean every client sees updates after exactly 300 seconds. OS/browser caches, recursive resolver caches, forwarders, vendor TTL caps, and **negative caching** for non-existent answers all play a role.

### 7.1. Cache Cross-Contamination Across Views

In flawed designs, a shared recursive resolver queries the public zone and caches the public IP; internal clients sharing that cache then receive the public IP instead of the private IP. Conversely, public clients must never receive private IPs from a cache holding internal data.

The fix is ensuring **per-view cache separation/resolver policies** or routing queries to dedicated data sources. Never rely on DNS TTL to enforce trust boundaries. During migrations, audit cache paths before and after changes.

### 7.2. What Must TTLs Balance?

| TTL / Context | Potential Benefit | Trade-off |
|---|---|---|
| Short TTL | Answers update faster during cutovers | Increases query load and dependency on resolvers/authoritatives |
| Long TTL | Reduces DNS load and stabilizes caches | Slower propagation of view/IP edits |
| Negative TTL | Reduces repeat queries for missing names | Newly created records may still yield NXDOMAIN/NODATA briefly |
| Pre-migration TTL lowering | Shrinks lifespan of old answers | Must occur early enough for prior TTLs to expire; still not instant for all clients |

When testing, distinguish **direct authoritative queries** from **queries through the client's real recursive resolver**. They diverge whenever caches hold older entries.

## 8. Cloud, Kubernetes, and Hybrid Environments

### 8.1. Common Cloud Models

| Platform | Available Mechanisms | Items to Verify |
|---|---|---|
| **AWS** | Route 53 public/private hosted zones, VPC resolver, Resolver inbound/outbound endpoints and forwarding rules | Associated VPCs, public/private name overlaps, IAM rights, hybrid forwarding, resolver precedence |
| **Azure** | Public DNS, Azure Private DNS zones, VNet links, Azure DNS Private Resolver or custom forwarders | Linked VNets, private endpoint names, hybrid conditional forwarding, RBAC permissions |
| **Google Cloud** | Cloud DNS public/private zones, DNS policies, forwarding/peering, VPC-scoped resolution | Per-VPC zone visibility, rule precedence, cloud/on-prem conditions, IAM permissions |
| **On-prem** | BIND views, Windows DNS policies/zones, custom forwarders and resolvers | ACLs, policy ordering, replication, zone transfers, caching, DNS routing |

This is a **conceptual map**, not a claim that all providers implement identical zone precedence, resolver semantics, or DNSSEC. Check vendor docs and versions during deployment—especially with **private endpoints**, where DNS records may be created or updated automatically by platform controls.

**Notable pitfall:** linking a private zone to an unintended VPC/VNet can give workloads private IPs prematurely or break public resolution. Forgetting a zone link/forwarder causes authorized workloads to get `NXDOMAIN` or public IPs.

### 8.2. Kubernetes: Service Discovery Does Not Equal Public/Private Split

In Kubernetes, CoreDNS typically serves in-cluster Service names by namespace/cluster domain. That is **internal service discovery**, not automatic split-horizon for a public domain.

An architecture may:

- Use `service.namespace.svc.cluster.local` (with the appropriate cluster domain) for internal services.
- Forward needed private zones from CoreDNS to corporate/cloud resolvers where designed.
- Use public DNS for external Internet dependencies.
- Restrict DNS egress, RBAC, ConfigMap/CoreDNS edit permissions, and private zones; test behavior under autoscaling.

Kubernetes NetworkPolicy works only where enforced by the CNI and is not a granular permission engine for DNS record contents. Do not allow arbitrary Pods to edit CoreDNS configs, modify private zones, or bypass into unapproved resolvers when DNS governance is required.

### 8.3. IPv6 and Multi-Homed Clients

Many teams split A records while forgetting AAAA. As a result, internal clients can still connect over public IPv6 addresses (or fail lacking IPv6 routes) even when A returns a private IPv4 address.

IPv6 checklist:

1. Do `AAAA` answers align with the intended security zone?
2. Do IPv6 firewalls, routes, and VPNs match how apps connect?
3. Could `CNAME` chains cross into a different view?
4. Do clients juggle multiple interfaces, DNS servers, or combined resolvers?
5. When IPv6 fails, how do clients fall back to IPv4 and at what latency cost?

## 9. Threat Modeling Split-Horizon DNS

### 9.1. Assets and Boundaries

Assets to protect include: private hostname inventories, backend addresses, DNS admin paths, zone update accounts/keys, resolver configurations, caches, DNS traffic, and application availability.

Trust boundaries:

- **Public Internet ↔ public authoritative DNS:** must serve only publicly approved data and disable open recursion.
- **Internal network/VPN ↔ private resolver:** govern query sources, management access, and forwarders.
- **Private resolver ↔ cloud/private zones:** protect transit paths, zone edit rights, trust/validation, and error visibility.
- **DNS answer ↔ application connection:** target IPs remain protected by network controls, TLS, identity, and authorization.
- **Control plane ↔ DNS records:** only approved roles may edit records, zones, or routing policies.

### 9.2. Risk Matrix

| ID | Risk | Scenario | Controls |
|---|---|---|---|
| D01 | **Private record disclosure** | Guest or Internet receives private A/AAAA from wrong view | ACLs, separate resolvers, negative tests from outside |
| D02 | **Wrong view via forwarder** | Authoritative only sees shared forwarder IP | Design topology-aware resolvers, separate sources/policies upstream |
| D03 | **Cache contamination** | Private/public answers mix inside a shared cache | Separate caches/views per resolver engine, test cutovers |
| D04 | **DNS bypass** | Client uses custom DoH/DoT and skips split DNS | Manage resolver/client policies, secure target services independently |
| D05 | **Open recursion** | Public DNS acts as unrestricted recursive resolver | Disable recursion on public authoritatives or enforce tight ACLs |
| D06 | **Zone transfer leakage** | Unauthorized party pulls full zone inventory | Restrict AXFR/IXFR, protect TSIG/secondaries |
| D07 | **DNSSEC validation failure** | Private answer conflicts with public trust chain | Design per-view trust/validation; never disable DNSSEC globally |
| D08 | **Stale/negative cache** | VPN connects yet client still sees public IP/NXDOMAIN | TTL/negative caching, test OS/browser/recursive caches |
| D09 | **IPv6 mismatch** | Public AAAA alongside private A | Audit A/AAAA, IPv6 firewalls, and client address selection |
| D10 | **Unauthorized DNS change** | Insider edits private zone or redirects login endpoint | IAM/RBAC, MFA, auditing, approvals, record diffs |
| D11 | **Direct access despite DNS hiding** | External actor learns private IP via VPN or public bypass | Network segmentation, ZTNA, firewalls, mTLS/AuthZ |
| D12 | **Dependency outage** | Hybrid DNS endpoint or resolver goes down | HA, monitoring, runbooks, failover validation |
| D13 | **Sensitive query logging** | Logs retain internal hosts, users, or tokens in queries | Redaction, least privilege, sensible retention |
| D14 | **Tenant misrouting** | Private zone accidentally linked to wrong VPC/VNet/tenant | Scope zones/links per tenant, check cloud IAM, cross-tenant tests |

**Crucially:** split-horizon is not *security through obscurity* sufficient to hide secrets. Private hostnames and IPs can surface via logs, emails, Certificate Transparency on public certs, source code, browser telemetry, or other leaks. Protect systems through segmentation and access enforcement independent of DNS answers.

## 10. Read-Only Verification Commands

Run these commands only against **authorized resolvers/infrastructure**. Here `10.20.0.53` is a hypothetical internal DNS; `203.0.113.53` is a documentation IP, **not a live operating DNS server**.

### 10.1. Using `dig` on Linux/macOS

~~~bash
# Check answer from internal resolver in an authorized lab or network.
dig @10.20.0.53 portal.example.test A +noall +answer
dig @10.20.0.53 portal.example.test AAAA +noall +answer
dig @10.20.0.53 portal.example.test CNAME +noall +answer

# Query example name requesting DNSSEC data if supported by server.
dig @10.20.0.53 portal.example.test A +dnssec
~~~

These commands do not create records or alter DNS configs. Replace the IP with your **actually authorized resolver**; do not assume `10.20.0.53` exists in your environment.

**Do not conclude the view is right solely because `@` targeted the desired DNS server.** The DNS server may select views using the actual source IP of the caller or forwarder. Test from **each actual source network** through the resolver real business clients use.

### 10.2. Using PowerShell on Windows

~~~powershell
# Read-only check of DNS resolvers bound to interfaces.
Get-DnsClientServerAddress

# Read-only DNS lookup for specific name (if querying server is authorized).
Resolve-DnsName -Name "portal.example.test" -Type A -Server "10.20.0.53"
Resolve-DnsName -Name "portal.example.test" -Type AAAA -Server "10.20.0.53"
~~~

If `Resolve-DnsName` fails, distinguish non-existent name, unreachable resolver, DNSSEC validation, timeout, policy, or firewall. Never change system-wide DNS servers on managed enterprise hosts without approval.

### 10.3. Mandatory Test Matrix

| Test Point | Query | Example Expected Result | Additional Verification |
|---|---|---|---|
| Laptop on corporate LAN | `portal.example.test A` | `10.20.30.15` | Routing and TLS/AuthZ to private ingress |
| Laptop on Internet, no VPN | Same name, public resolver | `203.0.113.80` | No private records exposed; public edge works |
| Remote laptop **with VPN** | Same name via VPN DNS policy | `10.20.30.15` | Split DNS suffixes/routes/firewalls accurate |
| Guest Wi-Fi | Same name via guest resolver | `203.0.113.80` | Guests cannot obtain private answer |
| Cloud VM linked to private zone | Same name via cloud resolver | `10.20.30.15` or designed private IP | Zone link, cloud IAM, private connectivity |
| Cloud VM **unlinked** from zone | Same name via VM resolver | Public answer per design | No private record leak via stray link |
| IPv6 client | `AAAA` + connection test | Matches designed IPv6 policy | No unmanaged bypass over AAAA |
| Client with custom DoH | Same name via alternate resolver | May see different view | DNS endpoint policies and app AuthZ remain intact |
| After record edit | A/AAAA, positive & negative queries | Fresh answer after expected cache window | No stale cache or SERVFAIL |
| Validating resolver | `A +dnssec` + validation logs | Not rejected as bogus | Trust chain/overrides match model |

**Never use successful ping** to claim split DNS and access policies are correct: a host may drop ICMP while HTTPS works, or vice versa. Test **DNS answers, routing, TCP/TLS, and app permissions** step by step.

### 10.4. Troubleshooting by Symptom

| Symptom | Hypothesis to Test | Verification Source |
|---|---|---|
| Internal network receives public IP | Wrong resolver, wrong view, shared forwarder, stale cache | Client DNS settings, DNS query logs, view match, TTL |
| Internet receives private IP | Swapped public/private ACLs, cache/shared forwarder leak | External network queries, authoritative/recursive logs |
| `NXDOMAIN` for new name | Missing record in active view, negative cache, wrong suffix | SOA/authority, zone data, cached negative response |
| `SERVFAIL` only on validating resolvers | Broken DNSSEC or forwarding/delegation | Validation logs, chain/trust, reachability |
| Private IP returned yet app times out | VPN route/firewall/ACL/TLS or origin down | Route tables, firewall logs, TCP/TLS/app logs |
| Connected to VPN yet still sees public IP | OS/browser DoH, cache, per-interface priority, NRPT/split DNS | Client resolver selection and query path |
| A is right yet app goes public | AAAA preferred or app holds custom cache | A/AAAA, IPv6 routing, client connection logs |
| Only cloud workloads fail | Private zone link, resolver rule, or hybrid endpoint | Cloud DNS zone associations, forwarding, and firewalls |

## 11. Monitoring and Operations

### 11.1. Minimum Telemetry

Useful resolution telemetry (where supported by your platform) includes:

- Timestamp with timezone, DNS server/resolver instance, and matched view/policy.
- Zone name or **QNAME at privacy-appropriate granularity**, QTYPE (A, AAAA, CNAME...), RCODE.
- Verified source network/forwarder; remember resolvers may not know the individual end user.
- Response latency, timeouts, SERVFAIL, NXDOMAIN/NODATA, cache hit/miss where available.
- Zone version/serial, record edits, approvers, private zone associations, and config audits.
- DNSSEC validation events, forwarding errors, and health of VPN/private resolvers/endpoints.

DNS query logs can expose internal hostnames, personnel details, service internals, and even sensitive data accidentally placed in subdomains. Enforce **least privilege, retention caps, filtering/redaction, and audited log access**.

### 11.2. Alerts and Baselines

| Metric | Signals Worth Investigating |
|---|---|
| **Wrong view** | External clients getting private answers or internal clients getting unintended public ones |
| **Availability** | Rising SERVFAIL, timeouts, and latency at private resolvers |
| **Validation** | Sudden DNSSEC bogus spike after zone/forwarding changes |
| **Routing** | On-prem ↔ cloud DNS endpoints dropping or VPN DNS rules failing |
| **Change drift** | Zones modified outside pipelines; internal/public records out of spec |
| **Caching** | Surge of clients still receiving stale answers post-migration |
| **Security** | Unusual queries for internal names, unauthorized AXFR, open recursion exposure |

Do not equate **high query volume** with a DNS attack. Deployments, TTL changes, cache misses, buggy app retries, or peak traffic can all spike QPS. Analyze alongside resolver, firewall, IDS/IPS, and application logs.

## 12. Design and Deployment Workflow

### Step 1 — Inventory Domains and Owners

Map domains/zones, A/AAAA/CNAME/SRV/TXT records needing public vs. private views, admin-only hostnames, certificate/TLS dependencies, update sources, and responsible owners. List names that **must stay identical across all views** to prevent drift.

### Step 2 — Define Client and Resolver Boundaries

Classify employees, VPN users, contractors, guests, cloud workloads, containers, and partners; for each group, document which DNS server receives queries, which source IP it sees, which firewalls/routes guard connectivity, and whether intermediate proxies/forwarders sit in path.

### Step 3 — Choose Zone/View Model

Decide between separate authoritative DNS vs. multiple views, cloud private zones, hybrid conditional forwarding, and caching strategies. Favor designs with clear ownership and clean verifiability; never treat "one DNS server for everyone" as simpler if it creates view-mixing risks.

### Step 4 — Protect the Control Plane

Restrict DNS update permissions, zone transfers, cloud/IAM accounts, secrets/TSIGs, and resolver configs. Separate app team permissions from sensitive public/private zone edit rights where needed. Enforce reviewed changes, versioning, record diffs, and rollback plans.

### Step 5 — Test Across Multi-Vantage Matrix

Test from internal, public, guest, VPN, cloud, and IPv6/DoH clients within authorized bounds. Verify DNSSEC validation, positive/negative caching, CNAME chains, TLS hostnames, routing, and app authorization. Checking one `dig` output on an admin laptop is never enough.

### Step 6 — Phased Rollout and Monitoring

Lower TTLs ahead of migrations if needed and early enough; deploy private resolvers/zone associations and networking first, then migrate client groups incrementally. Monitor NXDOMAIN/SERVFAIL, view selection accuracy, app errors, timeouts, DNS load, and TLS. Never delete fallback records until client cache lifecycles have cleared.

### Step 7 — Maintain and Drill Incidents

Periodically audit DNS permissions, public record diffs, resolver health, hybrid outages, VPN changes, certificate rotations, new cloud VPCs/VNets/tenants, and IPv6 distribution. Maintain zone-data/forwarder recovery runbooks and security-reviewed reversion plans.

## 13. Case Study Exercise: Corporate Application Portal

**Context:** An enterprise serves `portal.example.test` to Internet customers and internal staff. Public DNS returns `203.0.113.80` to a WAF; private DNS returns `10.20.30.15` to a VPC ingress. Offices use on-prem DNS, remote staff use VPN, and VPC VMs use cloud private zones. Guests use guest Wi-Fi; some employees enabled independent DoH in their browsers.

After rollout, operations receives five reports:

1. Office employees receive the public IP even though client DNS settings look right.
2. Employees connect to VPN, yet browsers still hit the public WAF path.
3. VMs in a newly created VPC get `NXDOMAIN`.
4. Services occasionally report `SERVFAIL` only on validating resolvers.
5. Guest Wi-Fi devices received the private IP after a DNS server change.

Analyze:

- Which components could be picking the wrong view or caching bad records?
- Why does possessing the private IP not give guests permission to access the application?
- How do you verify VPC associations, conditional forwarding, DNSSEC, and A/AAAA without editing production?
- Which positive and negative tests should run before config changes?
- If rolling back, how must caches and propagation delays be handled?

**Reference hints:**

- **Office:** inspect upstream resolvers/forwarders, the source IP seen by authoritative DNS, view match ordering, caches, and TTLs. A shared forwarder can map the entire office to one view.
- **VPN + DoH:** browsers may use separate resolvers; compare OS vs. browser DNS paths and inspect routes/firewalls/split-DNS validity. Do not recommend simply disabling DNS security at the expense of endpoint architecture.
- **New VPC:** inspect zone association, resolver precedence, private endpoints/forwarding, and IAM; a record visible in an old VPC is not automatically visible in a new VPC.
- **SERVFAIL:** inspect DNSSEC chains, resolver trust/validation, private view contents, and forwarder policies; never blindly disable DNSSEC globally.
- **Guests getting private IP:** check flawed ACLs, recursion/forwarding, or cache contamination; stop the leak. Independently, private ingress still needs firewalls/identity/AuthZ blocking unauthorized access.
- **Rollback:** preserve zone/config diffs, before/after resolver configs and TTLs, account for negative caching, and revert cleanly without opening allow-all rules or letting guests into internal zones.

## 14. Split-Horizon DNS Review Checklist

- [ ] Distinguished DNS views, VPN split tunneling, public/private zones, and network access permissions.
- [ ] Documented which records must differ vs. match between internal and external views with clear owners.
- [ ] Mapped which DNS servers receive queries and which source IP determines view selection.
- [ ] Internal DNS denies private records to out-of-policy sources; public authoritatives never serve open recursion.
- [ ] Restricted zone transfers, updates, IAM/RBAC, secrets, and DNS policies.
- [ ] Verified conditional forwarding, VPC/VNet links, and hybrid/VPN paths for every client group.
- [ ] Confirmed caches and resolver policies cannot mix private and public answers across views.
- [ ] Tested DNSSEC validation across both private and public views; never disable validation system-wide by default.
- [ ] Accounted for TTLs, negative caching, client/browser caches, and cutover/rollback plans.
- [ ] Audited A, AAAA, CNAME chains, and matching IPv6/VPN paths.
- [ ] Established policies for DoH/DoT clients, browser/app resolvers, and multi-homed hosts.
- [ ] Tested from internal LAN, Internet, guest, VPN, cloud, containers, and other tenants where relevant.
- [ ] Enforced network firewalls/segmentation, TLS, and application authorization independent of DNS answers.
- [ ] Configured logs/audits with timezones, resolver/view/RCODE, and config changes while protecting query privacy.
- [ ] Monitored SERVFAIL/NXDOMAIN, resolver health, DNSSEC, zone drift, and hybrid outages.
- [ ] Ensured changes have owners, approvals, tests, rollbacks, and periodic reviews on topology shifts.

**Key takeaway:** **Split-horizon DNS provides context-aware DNS answers; it is neither an authentication mechanism nor service hiding strong enough to replace access control.** Proper deployment demands understanding *who queries, which resolver actually receives the query, which view matches, and how caches and DNSSEC behave*, followed by protecting network paths and applications with independent defensive layers.
