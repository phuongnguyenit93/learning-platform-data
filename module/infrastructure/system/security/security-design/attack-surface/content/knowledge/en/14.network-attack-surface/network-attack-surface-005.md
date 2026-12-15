# DNS Resolver

DNS (Domain Name System) helps applications locate IP addresses and service information from domain names. When a user opens a website or a workload calls an API, the device typically sends a query to a DNS resolver to find the answer. The resolver may return a cached result, query other DNS servers, or forward the query to a configured forwarder.

A **DNS resolver** is the component that receives DNS queries from clients or workloads and finds answers using its cache, querying authoritative DNS servers, or forwarding queries to another resolver. Resolvers are a critical part of the network attack surface because they influence where applications connect, which domain names are disclosed, how internal networks are separated, and service availability.

A misconfigured resolver can allow recursive queries from the Internet, be abused for traffic amplification, leak internal domain names, return forged results via cache poisoning, or enable an SSRF request to reach unintended network addresses. Therefore, resolvers must be managed as infrastructure services with clear owners, access policies, logging, monitoring, and change processes.

## 1. Role of the DNS resolver

DNS is a distributed system used to map domain names and service names to data such as IPv4 addresses, IPv6 addresses, mail servers, or service metadata. Resolvers spare clients from querying the entire DNS hierarchy themselves.

Common component types:

- **Stub resolver:** the component on a workstation or OS that receives application requests and sends queries to a configured recursive resolver.
- **Recursive resolver:** receives queries from clients and resolves answers on their behalf using its cache and querying other DNS servers.
- **Forwarder:** a resolver that forwards queries to a designated upstream resolver rather than performing the full resolution process itself.
- **Authoritative DNS server:** the server with authority to answer for a specific zone. It serves managed DNS data for that zone.
- **Caching resolver:** stores answers for their TTL duration to reduce latency and upstream query volume.

A system may combine multiple roles. For example, workloads query a VPC internal resolver; the internal resolver forwards certain zones to corporate DNS and Internet queries to an upstream resolver.

### 1.1. Resolvers vs. authoritative servers

Authoritative servers provide authoritative answers for the zones they host. Recursive resolvers look up answers for clients and are usually not the origin of zone data.

Do not leave recursion open on public authoritative servers without a specific requirement and dedicated design. A public authoritative server generally needs to answer queries only for its own zones; internal recursive resolvers should be restricted to permitted clients.

### 1.2. DNS returns more than IP addresses

Resolvers handle many record types:

- A and AAAA: IPv4 and IPv6 addresses.
- CNAME: alias pointing to another name.
- MX: mail exchange server.
- NS: zone name servers.
- TXT: text data, used for verification and email policies.
- SRV: service location and port information.
- PTR: reverse address lookup.
- CAA: policy specifying which CAs may issue certificates for a domain.
- HTTPS/SVCB: service connection and endpoint capability metadata.

A DNS query can disclose service names, environments, vendors, or internal structure even without returning sensitive IP addresses.

## 2. DNS resolution flow

A typical flow starts at an application, passes through a stub resolver, and reaches a recursive resolver:

~~~mermaid
sequenceDiagram
  participant App as Application
  participant Stub as Stub resolver
  participant Rec as Recursive resolver
  participant Root as Root DNS
  participant TLD as TLD DNS
  participant Auth as Authoritative DNS
  App->>Stub: Name resolution request
  Stub->>Rec: DNS query
  alt Cache valid
    Rec-->>Stub: Return cached answer
  else Cache miss
    Rec->>Root: Query root
    Root-->>Rec: Referral to TLD
    Rec->>TLD: Query TLD
    TLD-->>Rec: Referral to authoritative
    Rec->>Auth: Query authoritative
    Auth-->>Rec: Authoritative answer
    Rec->>Rec: Cache per TTL and policy
    Rec-->>Stub: Return answer
  end
  Stub-->>App: Return resolution result
~~~

Actual flows may vary when using forwarders, internal DNS, split-horizon DNS, DoT, or DoH. Applications may also use custom resolver libraries or connect directly to DNS-over-HTTPS endpoints instead of the OS resolver.

### 2.1. Cache and TTL

Resolvers cache answers according to their TTL (Time to Live). Caching reduces latency and authoritative server load, while also introducing state that must be managed.

Key points:

- Answers should be used only while the TTL remains valid per resolver rules.
- Low TTLs increase upstream queries and latency when upstreams are slow.
- High TTLs prolong the time before a DNS change becomes visible to clients.
- Negative caching stores non-existence responses for a defined duration.
- Some resolvers support serve-stale to return expired cache entries when upstreams are temporarily unavailable; understand its policy and limits.

Do not rely on DNS TTL as the sole access revocation mechanism. DNS caches can exist across multiple layers and do not replace identity verification, authorization, or connection policies.

### 2.2. UDP and TCP

DNS normally uses UDP port 53 for standard queries, but TCP is also required—for example, when responses are truncated or during certain DNS data transfers. DNS-over-TLS typically uses TCP port 853; DNS-over-HTTPS uses HTTPS, typically over TCP 443 or HTTP/3 transport depending on implementation.

Firewalls must reflect the exact protocols and roles. Do not open DNS from all sources simply because one host needs name resolution. Clients should reach only designated resolvers; resolvers should query only necessary upstreams.

## 3. Enterprise and cloud resolver models

### 3.1. Internal resolvers

Internal resolvers serve workstations, servers, containers, or workloads inside an organizational network. They can resolve internal domains and forward Internet queries.

Determine:

- Which network ranges or workloads are allowed to query.
- Which internal zones the resolver serves.
- Which upstreams are trusted.
- Whether clients get full recursion or only specific zones.
- How authentication, segmentation, and logging are handled.

### 3.2. Forwarding resolvers

Forwarders pass queries to an upstream resolver. This model enables centralized policy enforcement, domain filtering, logging, or using a provider's protective DNS service.

Risks include misconfigured upstreams, internal queries leaking externally, forwarding loops, and single points of failure. Clearly define which zones route to which upstreams and test upstream outage behavior.

### 3.3. Split-horizon DNS

Split-horizon DNS returns different answers depending on query source or network view. For example, an internal service name may resolve to a private address on the corporate network while being unpublished or returning a different answer from the Internet.

This design is useful, but avoid:

- Sending internal answers to public resolvers.
- Clients in the wrong network view receiving unreachable addresses.
- DNS search suffixes leaking or misresolving internal names.
- Environment configuration differences causing tests to diverge from production.
- A resolver accessing zones that the client is not authorized to discover.

### 3.4. Cloud resolvers

Cloud providers typically offer internal resolvers for VPCs/VNets, private zones, and hybrid connectivity. Some environments allow configuring forwarding rules, inbound endpoints, or outbound endpoints.

Manage resolvers alongside cloud accounts, networks, IAM, and private DNS zones. Permission to create or edit forwarding rules can redirect where workloads connect, making it a sensitive infrastructure privilege.

## 4. DNS resolvers as part of the attack surface

Resolvers influence both inbound and outbound network paths:

- Clients send queries to the resolver.
- The resolver sends queries to upstreams.
- The resolver caches and returns answers to clients.
- Clients open connections to the returned addresses.
- Admin tools modify zones, forwarders, policies, and caches.

Components to include in the inventory:

- Resolver endpoints and IP addresses.
- UDP/TCP listeners and DoT/DoH endpoints.
- Client ACLs or network policies.
- Forwarders and upstream resolvers.
- Private zones and split-horizon views.
- Caches, DNSSEC validation, and negative caching.
- Logs, telemetry, and DNS filtering policies.
- Cloud IAM and DNS admin accounts.
- DHCP, VPN, endpoint configs, and resolver distribution.

Trust boundaries do not exist solely at port 53. A workstation may use a different resolver via DHCP, VPN, proxy, browser, or application configuration; verify the actual query path.

## 5. Common security risks

### 5.1. Open recursive resolvers

An open recursive resolver allows uncontrolled Internet clients to send recursive queries. If abused, it can act as a DNS reflection/amplification source or be used to exhaust resources.

Controls:

- Enable recursion only for authorized address ranges or identities.
- Separate internal recursive resolvers from public authoritative DNS.
- Enforce ACLs and firewalls at both host and network layers.
- Block Internet access to internal resolvers.
- Test from approved network zones to confirm recursion is refused for unauthorized sources.
- Monitor anomalous query volume and client counts.

### 5.2. DNS reflection and amplification

DNS can be abused in reflection/amplification attacks: attackers spoof the source address in queries to resolvers or authoritative servers, directing large responses at a victim.

Controls include:

- Never run open recursive resolvers.
- Restrict recursion to trusted sources.
- Apply response rate limiting on authoritative servers where appropriate.
- Enforce network anti-spoofing/egress filtering at the infrastructure layer.
- Monitor anomalous query/response sizes and ratios.
- Coordinate with providers during DDoS traffic events.

Rate limiting does not replace proper ACLs. Avoid disrupting legitimate queries or shared resolvers.

### 5.3. Cache poisoning

DNS cache poisoning causes a resolver to store forged or invalid answers, returning erroneous resolution data to clients. This can redirect users or workloads to attacker-controlled servers.

Defense layers:

- Run maintained, patched resolver software.
- Enable DNSSEC validation where appropriate.
- Ensure resolvers use transaction ID and source port entropy per modern implementations.
- Enforce bailiwick checking and standards-compliant handling of additional records.
- Restrict recursive queries from unauthorized clients.
- Monitor unusual record and upstream changes.
- Do not build custom DNS resolvers or caches without the capability to maintain them securely.

DNSSEC helps verify authenticity and integrity of signed DNS data; it does not protect all domains and does not replace TLS, application authentication, or endpoint controls.

### 5.4. DNS rebinding

DNS rebinding is a technique where a domain returns different IP addresses over time or across queries. In certain scenarios, a browser or service may initially access a public address and then connect to a private address or localhost under the same domain name.

This risk particularly affects applications that fetch user-supplied URLs, link previews, webhook validators, image proxies, or document converters—serving as a vector for SSRF.

Controls:

- Enforce scheme and host allowlists when functionality fetches URLs.
- Resolve domains and inspect all returned A/AAAA addresses.
- Block loopback, link-local, private, multicast, unspecified, and reserved ranges per policy.
- Re-validate destinations after every redirect and before opening connections.
- Pin connections to the validated IP address or route through policy-enforcing egress proxies to mitigate DNS time-of-check/time-of-use gaps.
- Block parsers or workers from directly accessing cloud metadata endpoints.
- Never rely solely on URL string checks or a single DNS lookup.

Blocking private ranges must fit the architecture: an internal service may need to call approved private services. In such cases, use specific allowlists rather than permitting the entire private network.

### 5.5. DNS tunneling and exfiltration

DNS tunneling can encode data inside query names or use DNS responses to transport data. It can be used for malware command-and-control or exfiltrating data over a firewall-permitted channel.

Indicators may include:

- Unusually long query names or high entropy.
- Spikes in TXT queries or queries to rare domains.
- High frequency of unique subdomains.
- Elevated NXDOMAIN rates or anomalous queries.
- A workload querying many newly observed or recently registered domains.
- Query sizes and frequencies inconsistent with application behavior.

Controls:

- Force workloads to use managed resolvers.
- Restrict direct outbound DNS to the Internet from workloads.
- Monitor query logs and apply baseline-driven detection.
- Apply DNS filtering or policies for risky domains.
- Restrict record types or sizes per policy without breaking business operations.
- Investigate by host, workload identity, and change timestamps.

Do not globally block TXT records merely because some tunneling uses TXT; many legitimate services depend on TXT for SPF, DKIM, domain verification, and other functions.

### 5.6. Internal domain leakage

Internal hostnames, services, environments, and zones can leak via:

- Misconfigured queries sent to public resolvers.
- Search suffixes and short-name queries.
- Overly broadly shared DNS logs.
- Misconfigured zone transfers or authoritative servers.
- Certificate transparency and other public datasets combined with DNS.
- Domain names exposed in emails, logs, or documentation.

Controls:

- Use private zones for internal names.
- Prevent internal queries from forwarding to public upstreams unnecessarily.
- Restrict read access to query logs.
- Limit AXFR/IXFR transfers to authorized secondary DNS servers.
- Never rely on hostname secrecy as an authorization control.

### 5.7. Dangling DNS and subdomain takeover

A CNAME or similar record may continue pointing to a cloud/SaaS resource that was deleted or left organizational control. If a third party can re-register that target resource, they can serve content under the organization's subdomain.

Controls:

- Inventory DNS records and their target dependencies.
- Remove or update related records when decommissioning services.
- Monitor for CNAMEs pointing to nonexistent resources.
- Verify ownership of target services before creating records.
- Assign an owner and decommission workflow to every record.

### 5.8. DNS hijacking and unauthorized changes

Attackers can alter records, nameservers, registrar settings, forwarding rules, or resolver configs if they compromise administrative accounts.

Controls:

- Protect registrar, DNS hosting accounts, and cloud IAM with MFA.
- Enforce least privilege and separate roles for zone edits, billing, and account administration.
- Enable audit logs and alerts for record/NS/DS changes.
- Require change approvals for critical zones.
- Enable registrar transfer locks and manage domain renewals.
- Maintain zone recovery procedures and verified record baselines.

## 6. DNSSEC validation

DNSSEC adds digital signatures to DNS data so resolvers can verify received records originate legitimately and were not altered in transit or during resolution.

### 6.1. Core concepts

- **DNSKEY:** record containing the zone's public key.
- **RRSIG:** digital signature covering a record set.
- **DS:** record in the parent zone linking to the child zone's key.
- **NSEC/NSEC3:** mechanisms proving a name or record does not exist under DNSSEC.
- **Trust anchor:** starting point trusted by a validator to build the authentication chain.
- **Validating resolver:** a resolver performing DNSSEC checks before returning results.

### 6.2. What DNSSEC protects

DNSSEC detects forged or tampered DNS data for signed zones with properly configured trust chains. It does not encrypt queries, hide domain names from observers, or prove that a target website or service is benign.

DNSSEC also does not stop a legitimate domain owner from publishing private IP addresses or altering records per their policy. Therefore, SSRF-defending applications must still inspect target addresses.

### 6.3. Deployment and operations

- Identify which zones need signing and which resolvers perform validation.
- Manage signing keys, DS records, and rotation schedules.
- Monitor signature expiration status.
- Test trust chains after registrar or DNS provider changes.
- Monitor spikes in SERVFAIL caused by DNSSEC errors.
- Maintain runbooks for misconfigured rollovers or DS records.

Do not disable DNSSEC validation globally to work around a single misconfigured domain. Identify the affected zone and trust chain, fix the records, or grant a scoped exception with an owner and expiration date.

## 7. DNS encryption: DoT and DoH

Traditional DNS does not encrypt queries in transit. DNS-over-TLS (DoT) and DNS-over-HTTPS (DoH) protect the channel between client and resolver using TLS.

### 7.1. Benefits and limitations

DoT/DoH reduce the ability of network intermediaries to read or modify DNS queries. However:

- The resolver still sees the queries it processes.
- Connection metadata can still be observed at certain layers.
- DoH shares HTTPS ports with web traffic, complicating network policy enforcement without endpoint management.
- Malware or applications may select unauthorized resolvers if egress is uncontrolled.
- Encryption does not verify that a destination domain is safe or business-approved.

### 7.2. Managing permitted resolvers

Organizations must decide:

- Whether clients may use arbitrary public DoH/DoT resolvers.
- Which resolvers are authorized per device group and workload.
- How browser secure DNS and application-specific resolvers are managed.
- How roaming or remote devices are handled.
- Which resolver handles logging and retention.
- How to prevent bypassing DNS filtering via direct connections to other resolvers.

Do not block DoH/DoT arbitrarily if organizational privacy policies require them. Manage endpoints, identities, policies, and logging consistently.

## 8. Secure DNS forwarding and split-horizon

### 8.1. Forwarding rules by zone

Specify which zones forward to which upstreams. Example:

| Zone | Target resolver | Purpose |
|---|---|---|
| Enterprise internal zone | Corporate DNS | Internal name resolution |
| Cloud private zone | Cloud VPC resolver | Cloud workload resolution |
| Public Internet | Approved recursive upstream | Public domain resolution |
| Partner zone | Dedicated interconnect resolver/endpoint | Approved integration |

Avoid overly broad forwarding rules that send internal queries to inappropriate upstreams. Detect forwarding loops and define upstream failure behavior.

### 8.2. Split-horizon and views

When using multiple views, define selection criteria: source network, client identity, interface, or policy. Avoid relying on spoofable source addresses when the architecture cannot guarantee source integrity.

Test from every network zone and client type to verify accurate responses. Document cases where identical names yield different answers to avoid confusion during incident investigations.

### 8.3. DNS search suffixes

Search suffixes help clients resolve short names by appending suffixes. Overly broad or unnecessary suffixes can cause internal hostnames to be sent to external resolvers, leaking information and allowing external domains to answer for nonexistent names.

Restrict suffixes to specific environments and internal domains; avoid long suffix lists or domains outside organizational control.

## 9. Hardening resolvers

### 9.1. Restricting clients and recursion

- Allow only approved subnets, interfaces, or workloads to query internal resolvers.
- Disable recursion on public listeners unless required.
- Separate internal resolvers from authoritative public DNS.
- Block direct workload access to external resolvers if policy mandates centralized DNS.
- Use firewalls, ACLs, and security groups to restrict UDP/TCP 53, DoT, and DoH endpoints.
- Limit per-client queries and enforce appropriate rate limits.

### 9.2. Protecting resolver hosts and services

- Patch resolver software and operating systems.
- Run under unprivileged accounts.
- Restrict filesystem access, capabilities, and service permissions.
- Disable unnecessary modules or plugins.
- Protect configuration files, zone transfer keys, and DNSSEC keys.
- Store secrets in appropriate vaults.
- Restrict management interfaces to the management network.
- Synchronize clocks to support logging and DNSSEC validation.

### 9.3. Cache and response policies

- Use resolvers with actively maintained cache implementations.
- Enable DNSSEC validation where appropriate.
- Monitor cache hit/miss, SERVFAIL, and NXDOMAIN rates.
- Prohibit arbitrary clients from flushing the global cache.
- Maintain workflows for incorrect records or emergency changes.
- Enable response rate limiting on authoritative servers when appropriate.
- Define policies for serve-stale and negative caching.

### 9.4. Administration and changes

- Require MFA for registrar and DNS hosting accounts.
- Separate roles for editing zones, nameservers, and resolver configs.
- Require change approvals for critical domains.
- Audit all record, forwarding rule, ACL, and DNSSEC changes.
- Back up zones and resolver configurations.
- Test restores periodically.
- Maintain emergency procedures for compromised DNS accounts.

## 10. Controlling DNS in applications and workloads

Not all queries traverse the OS resolver. Certain runtimes, browsers, agents, or applications use built-in DNS clients.

### 10.1. Managing DNS egress

If the organization requires centralized query control:

- Allow workloads to query only designated resolvers.
- Block direct DNS to the Internet from subnets that do not need it.
- Govern DoH/DoT endpoints via policy.
- Monitor applications using embedded resolvers.
- Verify DNS behavior over VPNs and when devices roam.

### 10.2. DNS and SSRF

When backends fetch URLs, DNS controls must sit alongside HTTP controls:

1. Parse URLs and accept only required schemes.
2. Validate hostnames against allowlists where business logic permits.
3. Resolve both A and AAAA records.
4. Check all returned addresses against IP policies.
5. Connect directly to the validated address to avoid uncontrolled re-resolution.
6. Re-validate upon redirects or opening new connections.
7. Limit ports, timeouts, redirect counts, and response sizes.
8. Use egress proxies or network policies to enforce limits at the network layer.

Do not validate hostnames using regex alone. DNS can return multiple addresses, CNAME chains, and changing answers over time.

### 10.3. Service discovery

Microservices can use DNS to locate internal services. Ensure:

- Service names and zones follow naming conventions.
- Write access to create or edit records is restricted.
- Service lifecycles stay synchronized with records.
- Stale records are checked when workloads terminate.
- Hostnames are never treated as proof of authorization.
- Service identity is authenticated at the connection or application layer.

## 11. DNS logging and monitoring

DNS query logs can expose users, workloads, applications, and business activity. Logging must balance investigative utility with privacy.

### 11.1. Useful log fields

- Timestamp and resolver instance.
- Client IP or workload identity per policy.
- Query name and query type.
- Response code and answer category.
- Upstream or forwarding rule used.
- DNSSEC validation status.
- Latency, cache hit/miss, and retries.
- Policy action: allow, block, sinkhole, or rate limited.
- Correlation ID or workload metadata if available.

Do not retain query logs indefinitely or share them broadly. Set retention, masking, access controls, and investigative disclosure workflows.

### 11.2. Operational metrics

- Query volume per resolver and client.
- Cache hit ratio.
- Latency p50/p95/p99.
- SERVFAIL, NXDOMAIN, and timeout rates.
- Upstream availability.
- DNSSEC validation failures.
- Number of clients querying unauthorized resolvers.
- Volume of long or high-entropy queries.
- Rate of newly observed or policy-blocked domains.
- UDP/TCP 53 vs. DoT/DoH traffic volumes.

### 11.3. Anomaly detection

Monitor for:

- A single client generating sudden spikes in query volume.
- Continuous queries to random domains or long subdomains.
- A workload querying unapproved resolvers.
- Changes to critical records outside change windows.
- CNAMEs pointing to decommissioned services.
- Resolvers answering recursively for unauthorized Internet sources.
- Unusual spikes in DNSSEC validation failures.
- Query logs showing internal names sent to public upstreams.

A single signal is insufficient to conclude an attack. Correlate identity, process, network flows, deployment times, and business baselines.

## 12. DNS resolver inventory

The inventory must cover resolvers, upstreams, zones, clients, policies, and administrative permissions.

### 12.1. Fields to include

| Field | Purpose |
|---|---|
| Resolver ID | Resolver identifier |
| Role | Stub, recursive, forwarding, or authoritative |
| Endpoint | IP, hostname, interface, and port |
| Network scope | Subnet, VPC/VNet, region, or site |
| Allowed clients | Permitted network ranges or identities |
| Recursion policy | Which clients may perform recursion |
| Forwarding rules | Zones and corresponding upstreams |
| Private zones/views | Internal zones and view selection criteria |
| DNSSEC | Validation, signing, and trust anchors |
| Transport | UDP/TCP 53, DoT, or DoH |
| Cache policy | TTL, negative cache, and serve-stale |
| Logging | Query logs, retention, and access control |
| Admin access | IAM roles, accounts, and management network |
| Software version | Resolver version and patch status |
| Owner | Accountable team |
| Last reviewed | Review date and evidence |

### 12.2. Example resolver record

Illustrative YAML example:

~~~yaml
resolver_id: corp-recursive-prod-01
role: recursive_forwarding
listeners:
  - address: 10.20.0.10
    transport: udp_tcp
    port: 53
allowed_clients:
  - 10.20.0.0/16
recursion:
  enabled: true
  scope: approved_internal_networks
forwarding:
  internal_zone: corp.example
  internal_upstream: 10.10.0.53
  public_upstream: approved_dns_provider
dnssec_validation: enabled
logging:
  query_log: enabled
  retention_days: 14
owner: network-platform-team
status: active
~~~

Values are illustrative only. Do not include secrets, private keys, or unnecessary sensitive data in the inventory.

## 13. Resolver deployment or change workflow

### Step 1: Identify requirements

Identify clients, workloads, zones, query types, availability, and privacy requirements. Distinguish recursive, forwarding, and authoritative needs.

### Step 2: Define network and client scope

List subnets, VPCs/VNets, sites, VPNs, and workloads permitted to query. Identify unauthorized sources and where direct outbound DNS must be blocked.

### Step 3: Design upstreams and forwarding

Select upstreams with clear owners, SLAs, and suitable policies. Create zone-specific rules, prevent forwarding loops, and ensure internal zones do not leak externally.

### Step 4: Configure recursion, caching, and DNSSEC

Enable recursion only for authorized clients. Define cache policies, negative caching, serve-stale, and DNSSEC validation. Prepare runbooks for trust chain failures.

### Step 5: Secure transport and administration

Select DoT/DoH where appropriate, protect admin endpoints, restrict configuration edit permissions, and enable auditing. Synchronize clocks and safeguard keys.

### Step 6: Testing

Test legitimate resolution, denied queries, caching, DNSSEC, split-horizon, upstream failure, and resistance to open recursion. Verify both IPv4 and IPv6.

### Step 7: Monitored rollout

Roll out by client group or network zone while monitoring latency, errors, query volume, and policy actions. Keep a validated rollback configuration ready.

### Step 8: Record inventory and confirm owner

Store endpoints, client scope, upstreams, zones, versions, policies, owners, and test evidence.

## 14. Controlled DNS resolver testing

Test only resolvers and network zones authorized by the organization. Use test domains controlled by the organization, avoiding reflection traffic toward third parties or sending test queries into out-of-scope infrastructure.

### 14.1. Testing matrix

| Category | Scenario | Expected outcome |
|---|---|---|
| Allowed client | Client in permitted subnet queries | Receives answers per policy |
| Denied client | Unauthorized source requests recursion | Rejected |
| Open recursion | Test from Internet or approved test network | Resolver does not provide public recursion |
| Forwarding | Query each zone | Forwarded to the right upstream |
| Split horizon | Same name from two network views | Returns view-appropriate answer |
| Cache | Repeated queries within TTL | Caching operates properly |
| Negative cache | Query nonexistent name | Behavior and TTL follow policy |
| DNSSEC valid | Test zone with valid signature | Validation succeeds |
| DNSSEC invalid | Test zone with broken signature chain | Resolver rejects per policy |
| Upstream failure | Upstream unavailable in lab | Failover/serve-stale matches design |
| IPv6 | Queries and connections via AAAA | IPv6 policies not bypassed |
| DNS egress | Workload attempts unauthorized resolver | Blocked or triggers alert |
| Rebinding defense | Test URL switches between public and private IP | Fetcher refuses forbidden IP |
| Query logging | Test queries | Logs capture sufficient data without overexposing |
| Admin change | Modify record or forwarding rule | Approved and audited |
| Dangling record | Target dependency deleted in lab | Ownerless record detected |

### 14.2. Testing DNSSEC

Use test zones with valid and controlled broken states. Verify the resolver returns results matching its validation policy and logs failure reasons. Never break DNSSEC on production zones to test.

### 14.3. Testing rebinding and SSRF

Use organization-controlled hostnames and endpoints in a lab. Verify the application checks both A and AAAA records, blocks disallowed addresses, re-validates redirects, and does not re-resolve to a different target after approval.

### 14.4. Operational testing

Measure latency, cache hit ratios, timeouts, SERVFAIL rates, and handling when an upstream fails. Verify new resolvers do not create forwarding loops or leak internal queries.

## 15. DNS incident response

### 15.1. Suspected DNS hijacking

1. Identify affected domains, zones, resolvers, and records.
2. Preserve audit logs from registrar, DNS provider, cloud control plane, and resolvers.
3. Identify accounts, MFA, API keys, and principals that modified configurations.
4. Compare current records against verified zone baselines.
5. Restore records and nameservers using controlled procedures.
6. Revoke compromised credentials and secure registrar/hosting accounts.
7. Handle caches per plan, noting downstream resolvers may retain stale answers.
8. Inspect certificates, TLS endpoints, and where traffic was routed.
9. Notify service owners and affected parties.
10. Update inventories, findings, and preventive controls.

### 15.2. Suspected DNS tunneling

- Identify the client/workload generating anomalous queries.
- Correlate query logs with processes, users, containers, and network flows.
- Isolate the workload per procedure if compromise indicators exist.
- Block involved domains or resolvers with scoped policies.
- Assess what data may have been exfiltrated.
- Revoke credentials if the workload was compromised.
- Retain necessary logs and query samples per evidence preservation policies.

### 15.3. Resolver overload or abuse

- Identify query sources and traffic types.
- Restrict invalid clients and block public recursion.
- Apply appropriate rate limits.
- Coordinate with upstreams/providers to mitigate attack traffic.
- Ensure redundant resolvers and avoid arbitrary policy relaxation.
- Monitor caches, queues, CPU, network, and latency during recovery.

## 16. Common mistakes

- **Opening recursion to all sources:** turns the resolver into an abuse or amplification target.
- **Using an authoritative server as a public recursive resolver:** mixes roles and raises risk.
- **Neglecting upstream governance:** internal queries can leak or pass through untrusted resolvers.
- **Checking DNS once in SSRF defense:** misses rebinding, redirects, and multiple returned addresses.
- **Assuming DNSSEC prevents all DNS attacks:** DNSSEC does not encrypt queries and does not replace IP or TLS checks.
- **Allowing applications to choose arbitrary resolvers:** bypasses DNS filtering and centralized logging.
- **Overlooking IPv6:** policies block IPv4 while leaving IPv6 connection paths open.
- **Storing query logs too broadly or too long:** exposes user behavior and internal service names.
- **Failing to review dangling records:** creates subdomain takeover opportunities.
- **Failing to audit DNS changes:** makes it hard to identify who altered records or forwarding rules.
- **Using DNS TTL as an authorization mechanism:** stale caches can persist after changes.
- **Mechanically blocking record types:** breaks legitimate services like email and domain verification.

## 17. Design and operations checklist

Before putting a resolver into operation, verify:

- [ ] The resolver has a clear role and owner.
- [ ] Listeners are open only on required interfaces and networks.
- [ ] Recursion is permitted only from approved clients.
- [ ] Recursive resolvers are separated from public authoritative DNS where appropriate.
- [ ] Upstreams and forwarding rules have owners, purposes, and policies.
- [ ] Private zones and split-horizon views are tested from every network view.
- [ ] DNSSEC validation is enabled with trust-chain management workflows where appropriate.
- [ ] Caching, negative caching, and serve-stale have clear policies.
- [ ] UDP/TCP 53, DoT, and DoH are governed by network policy.
- [ ] Workloads cannot arbitrarily bypass the designated resolver.
- [ ] URL-fetching applications implement defenses against DNS rebinding and SSRF.
- [ ] Both IPv4 and IPv6 are covered by policies.
- [ ] Query logs have retention, access control, and privacy policies.
- [ ] Resolver software, hosts, and management planes are patched and hardened.
- [ ] Registrars, DNS providers, and cloud IAM enforce MFA, least privilege, and auditing.
- [ ] An inventory exists for zones, records, upstreams, client scopes, and dependencies.
- [ ] Testing covers open recursion, forwarding, DNSSEC, caching, and upstream failures.
- [ ] Incident response procedures exist for DNS hijacking, tunneling, and resolver abuse.

## 18. Practical example: resolver for cloud workloads

Suppose a platform runs across two VPCs: production and staging. Workloads need to resolve internal services, private database endpoints, and Internet domains.

### 18.1. Design

1. Each VPC uses the cloud platform's internal resolver or an approved enterprise resolver.
2. Production and staging maintain separate private zones or cleanly separated views.
3. Enterprise zone queries forward to corporate DNS over a private link.
4. Internet queries pass through managed upstream resolvers.
5. Workloads are blocked from sending UDP/TCP 53 directly to Internet resolvers.
6. DNSSEC validation is enabled on resolvers compatible with the upstream model.
7. Permission to edit forwarding rules and private zones is limited to the platform DNS role.
8. Query logs follow retention policies with restricted read access.
9. Service discovery records are created and deleted alongside workload lifecycles.
10. URL-fetching backends use an egress proxy and validate destination addresses against SSRF.

### 18.2. Testing

- Production workloads resolve production services without automatically seeing staging services.
- Staging workloads cannot reach production private zones without an approved requirement.
- Queries from unauthorized subnets receive no recursion.
- Resolvers do not forward internal zones to public upstreams.
- Workloads cannot bypass resolvers via direct DNS queries.
- IPv6 creates no out-of-policy paths.
- Record and forwarding rule changes are audited.
- Backend fetchers reject disallowed private or metadata endpoints even when hostnames change IPs across resolutions.

This example demonstrates that resolvers must be designed alongside network segmentation, identity, cloud IAM, and egress controls. DNS enables service discovery; access rights must still be verified at the network and application layers.

## 19. Self-check

1. How does a recursive resolver differ from an authoritative DNS server?
2. Why can an open recursive resolver be exploited in DNS amplification?
3. What data does DNSSEC protect, and which risks does it not solve?
4. How does DNS rebinding relate to SSRF?
5. Why must split-horizon DNS be tested from multiple network views?
6. What indicators may suggest DNS tunneling?
7. Why must UDP/TCP 53, DoT, DoH, and IPv6 all be controlled?
8. What information should a DNS inventory record to identify owners and query paths?

DNS resolvers directly influence how applications locate and connect to services while potentially exposing system details through queries. A secure design defines clear roles, client scopes, upstreams, forwarding, caching, and DNSSEC; prevents open recursion; controls DNS egress; defends against rebinding in applications; protects administrative privileges; and monitors changes. Regular inventories and testing help uncover configuration drift, stale dependencies, and resolution paths no longer aligned with network boundaries.
