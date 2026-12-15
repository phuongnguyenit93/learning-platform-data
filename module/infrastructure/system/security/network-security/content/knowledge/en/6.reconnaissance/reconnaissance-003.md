# DNS enumeration: Discovering network assets through DNS

## 1. What is DNS enumeration and what is it used for?

**DNS enumeration** is the process of collecting, cross-checking, and analyzing information associated with a DNS domain: subdomains, DNS records, resolving servers, email infrastructure, published services, and relationships between names and network resources. It is part of the **reconnaissance** phase in network security assessments.

DNS is a distributed name resolution system. An organization may use names like **vpn.corp.example.test**, **app.corp.example.test**, or **mail.corp.example.test** to reach services, yet a domain record does not directly prove that the service is running, reachable from every network, or under the organization's administrative control. DNS enumeration aims to form **evidence-backed hypotheses** about relevant assets, which are then verified with owners and authorized inventory sources.

In the **SECURITY_NETWORK_SECURITY** module, DNS enumeration results are useful for:

- **Exposure inventory:** discovering subdomains, services, and entry points that may be missing from the asset catalog.
- **Threat modeling:** identifying assets to protect, trust zones, dependencies on DNS, cloud providers, and identity services.
- **Security configuration review:** spotting stale records, inadvertently published hostnames, overly permissive zone transfer settings, or DNS resources referencing decommissioned services.
- **Monitoring and incident response:** establishing baselines to compare DNS changes, investigate misdirected routing, unusual resolution, or signs of DNS abuse.
- **Secure architecture design:** cross-checking DNS information against network segmentation, firewalls, VPNs, IDS/IPS, Wi-Fi security, and cloud networking.

**Learning objectives:** distinguish between passive and active DNS collection methods; read and interpret key records; execute controlled queries; explain limitations of DNS data; and translate findings into network defensive actions.

> **Operational scope:** practice commands in this lesson use the simulated domain **corp.example.test** and documentation address **192.0.2.53**. The **.test** domain and **192.0.2.0/24** range are reserved for examples and do not represent a live DNS server on the Internet. To execute them, configure your own lab DNS or substitute an authorized test system. For active discovery, scope, approvers, and traffic limits must be defined.

## 2. Foundational DNS concepts to understand

### 2.1. Where does a DNS query go?

When an application needs to reach a domain name, the **stub resolver** on the user's machine typically sends a request to a configured **recursive resolver**. The recursive resolver may answer from cache or query **authoritative** servers down the DNS hierarchy. Authoritative nameservers are the source of authority for their respective zones; the recursive resolver finds the answer on behalf of the client.

~~~mermaid
flowchart LR
    C["Application / stub resolver"] --> R["Recursive resolver"]
    R -. "Cache if available" .-> R
    R --> ROOT["Root DNS"]
    ROOT --> TLD["Top-level domain nameserver"]
    TLD --> AUTH["Authoritative nameserver of zone"]
    AUTH --> R
    R --> C
~~~

The diagram depicts the general resolution flow when no valid answer exists in cache. In practice, resolvers may optimize, use forwarders, apply DNSSEC validation, or perform **QNAME minimization**. Some systems use **split-horizon/split-view DNS**: the same name can return different answers when queried from an internal network, VPN, or the Internet.

### 2.2. Domain structure and zones

For the name **api.prod.corp.example.test**:

- **example.test** is the parent domain in the example; **corp.example.test** may be a separately administered zone.
- **prod** and **api** form the label hierarchy of the full name.
- **FQDN (Fully Qualified Domain Name)** is the complete DNS name. In DNS syntax, a trailing dot like **api.prod.corp.example.test.** denotes an absolute name; many tools append this dot automatically.
- **Subdomain** does not necessarily correspond to an independent server. A subdomain may point to a load balancer, CDN, multiple addresses, a CNAME, or have no address record at all.
- **Delegation** is when a parent zone delegates a portion of the namespace to child zone nameservers, typically expressed via **NS** records.

A **DNS zone** is the unit of data served by a group of authoritative nameservers. A **domain** is a name in the hierarchy. In practice, one domain can span multiple zones through delegation, so you cannot assume one zone file contains all subdomains of an organization.

### 2.3. Record types commonly examined

| Record type | Primary function | Value for reconnaissance and security |
|---|---|---|
| **A** | Name → IPv4 address | Lists IPv4 targets for cross-checking with assets, firewalls, cloud |
| **AAAA** | Name → IPv6 address | Uncovers IPv6 exposure that might be missed if only IPv4 is checked |
| **CNAME** | Alias → another canonical name | Identifies dependency chains, CDN/SaaS usage, records pointing to legacy services |
| **NS** | Authoritative nameservers for zone/delegation | Determines where DNS is managed and which zones are delegated elsewhere |
| **SOA** | Zone management info, serial, timers | Helps confirm zone and compare operational state; does not list all records |
| **MX** | Mail servers for the domain | Identifies email providers/services and dependencies needing protection |
| **TXT** | Text data; commonly SPF, ownership verification, DMARC, DKIM... | Clarifies email configuration and vendor relationships; avoid treating all TXT as sensitive data |
| **SRV** | Specifies hostname, port, and priority for a service | Can reveal registered service names (e.g., LDAP, SIP, Kerberos) |
| **PTR** | Reverse mapping from IP address to name | Adds clues about an IP's purpose; does not confirm ownership |
| **CAA** | Restricts which CAs may issue certificates per DNS policy | Supports auditing certificate policy and domain scope |
| **DS, DNSKEY, RRSIG, NSEC/NSEC3** | DNSSEC components | Verifies cryptographic signing and how proof of non-existence is published |
| **HTTPS, SVCB** | Service binding and connection parameters | May indicate endpoints/connection attributes; requires tools supporting these record types |

**Important note:** DNS is **not a complete infrastructure map**. One IP address may serve many names via virtual hosting; one name may map to many addresses for load balancing; internal DNS may not be visible publicly. Records can also persist after services have shut down.

## 3. Passive and active methods

### 3.1. Passive collection (passive enumeration)

**Passive enumeration** primarily leverages information already published or stored by other systems without sending bulk queries to target infrastructure. Reference sources may include:

1. **Certificate Transparency (CT) logs:** names appearing in publicly logged TLS certificates. Useful for finding hostnames that have used HTTPS.
2. **Passive DNS and DNS history:** name/IP relationships and observation timestamps from data providers; requires assessing freshness, collection scope, reliability, and terms of use.
3. **RDAP/registry and public domain info:** registrar, nameservers, timestamps, and some administrative fields; personal data may be redacted.
4. **Documentation, repositories, public network diagrams, and vendor info:** endpoint names sometimes appear in integration guides or sample configs.
5. **Authorized internal sources:** CMDB, IPAM, DNS resolution logs, cloud DNS configs, IaC, and certificate inventories. These are valuable reference sources for operations teams.

For example, a hostname **old-api.corp.example.test** might appear in CT while no longer resolving today. That only tells you the name **once appeared in certificate data**; it is insufficient evidence to conclude the system still exists or remains under organizational control.

**Advantages:** builds an initial list with minimal impact on live systems; can find names that previously existed. **Limitations:** data easily becomes stale and incomplete; many assets lack public certificates; names in certificates may have been requested by other parties or reflect historical configuration.

### 3.2. Active collection (active enumeration)

**Active enumeration** sends queries to a DNS resolver or authoritative nameserver and can inspect:

- Records currently returned for a known FQDN.
- Zone configuration and authoritative servers.
- Candidate subdomains from a bounded list.
- Query behavior over IPv4/IPv6, differences between internal and external DNS.
- Different response codes such as **NOERROR**, **NXDOMAIN**, **SERVFAIL**, **REFUSED**.
- **Zone transfer (AXFR)** policies in authorized environments.

**Advantages:** sees live DNS responses from the query vantage point and directly verifies records. **Limitations:** affected by caching, ACLs, split-view, wildcards, rate limits, resolvers, and network paths; may generate logs or load on target systems.

### 3.3. Distinguishing "DNS query" from "observing a live service"

| Observation | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Name has an A/AAAA record | DNS returns an address at the query time and vantage point | Server is up, service port is open, or access is permitted |
| Name has a CNAME to a cloud provider | Dependency on the target name in the resolution chain | Provider account/application still belongs to the organization |
| Name appears in a CT log | Name was included in a logged certificate | Name currently exists or configuration is secure |
| MX points to external email service | Domain publishes mail receiver per DNS | All email is properly protected or actively sending/receiving |
| PTR returns a hostname | Reverse DNS data is published by the reverse-zone manager | That hostname actually runs a specific app or shares the same owner |
| DNS returns NXDOMAIN | Queried name does not exist in that DNS context | Name never existed or does not exist in internal DNS |

Each assessment should be accompanied by **timestamp**, **query source**, **resolver**, **record type**, and **evidence**.

## 4. Controlled DNS enumeration workflow

~~~mermaid
flowchart TD
    S["Define scope and business assets"] --> P["Collect passive sources / inventory"]
    P --> N["Normalize and deduplicate FQDNs"]
    N --> A["Run scoped active DNS queries"]
    A --> W{"Wildcards, split-view, cache, or errors?"}
    W -- "Yes" --> V["Re-verify evidence across vantage points/sources"]
    W -- "No" --> E["Record entries and dependencies"]
    V --> E
    E --> R["Cross-check owners and classify risk"]
    R --> H["Recommend DNS controls / monitoring"]
~~~

### Step 1: Lock down scope, vantage point, and limits

Specify the zones permitted for review, query network, usable nameservers, allowed activity types, traffic thresholds, test window, and incident reporting channels. For example in a lab: only **corp.example.test**, nameserver **192.0.2.53**, running sequential queries at low rate. Do not assume authorization to test every domain linked to a vendor, partner, or SaaS service.

### Step 2: Build the initial name list and baseline data

Prioritize FQDNs already in inventory, certificates, controlled configs, or owner-confirmed application lists. Supplement with meaningful candidate names based on environment conventions such as **www**, **api**, **vpn**, **mail**, **dns**, **portal**, or **staging**. Every candidate must retain its source; do not treat guessed names as discovered assets.

### Step 3: Query records and response codes

Query relevant record types; for unclear results, compare recursive resolvers with authorized authoritative nameservers and inspect response codes rather than looking only at addresses. Maintain logs of queries, results, timestamps, and sources.

### Step 4: Check for skew and filter false signals

Compare responses for random names to detect wildcards; record CNAME chains, split-view configurations, DNS caching, and names with AAAA but no A records. Validate legitimate hostnames against CMDB, cloud inventory, service owners, and publication policies.

### Step 5: Link findings to risk

Ask: **Which names expose administrative services?**, **Are there stale or unowned records?**, **Is zone transfer restricted?**, **Do services depend on third-party names?**, **Is internal networking published unnecessarily?** For each finding, store evidence and verification steps before recommending changes.

## 5. Practical DNS querying with dig

**dig** (Domain Information Groper) is available on many Linux/macOS systems or can be installed. The examples below assume the lab has configured an authoritative DNS server at **192.0.2.53** and zone **corp.example.test**. Without a lab, commands may time out; that is not evidence of a DNS misconfiguration on the Internet.

### 5.1. Reading A, AAAA, CNAME

~~~bash
# Read the application's IPv4 address
dig @192.0.2.53 app.corp.example.test A +noall +comments +answer

# Read the IPv6 address, even when an A record exists
dig @192.0.2.53 app.corp.example.test AAAA +noall +comments +answer

# Check an alias
dig @192.0.2.53 portal.corp.example.test CNAME +noall +comments +answer

# Query an absolute name (trailing dot ends the FQDN)
dig @192.0.2.53 vpn.corp.example.test. A +noall +comments +answer
~~~

Assume the lab returns:

~~~text
app.corp.example.test.    300  IN A     192.0.2.20
app.corp.example.test.    300  IN AAAA  2001:db8::20
portal.corp.example.test. 300  IN CNAME app.corp.example.test.
~~~

In each line, **300** is the TTL (seconds), **IN** is the Internet class, **A/AAAA/CNAME** is the record type, and the final value is **RDATA**. Addresses **192.0.2.20** and **2001:db8::20** are reserved for illustration, not live endpoints. TTL is the record's cache parameter; there is no guarantee every resolver returns the exact same TTL at any moment.

If a name returns a CNAME, continue tracing where the chain points and whether it is controlled. Do not automatically treat a CNAME pointing to SaaS/CDN as a vulnerability; it is merely a signal to verify ownership and service provisioning status.

### 5.2. Identifying NS, SOA, and zone configuration

~~~bash
# Published nameservers for the zone
dig @192.0.2.53 corp.example.test NS +noall +comments +answer

# Start of Authority record
dig @192.0.2.53 corp.example.test SOA +noall +comments +answer

# Query authoritative server directly with recursion disabled
dig @192.0.2.53 corp.example.test SOA +norecurse +noall +comments +answer
~~~

Example SOA response:

~~~text
corp.example.test. 3600 IN SOA ns1.corp.example.test. hostmaster.corp.example.test. (
    2026112801  ; serial
    3600        ; refresh
    900         ; retry
    1209600     ; expire
    300         ; minimum / negative caching field
)
~~~

**SOA serial** helps compare zone versions in DNS administration workflows, though serial conventions depend on the operator; do not assume every serial is a date. **MNAME/RNAME** in SOA are published administrative metadata, not a full list of servers/services. In modern DNS, the **minimum** field is used for negative caching TTL per specification, not simply a "minimum TTL for all records."

### 5.3. Checking MX, TXT, CAA, and service records

~~~bash
# Mail servers for the zone
dig @192.0.2.53 corp.example.test MX +noall +comments +answer

# TXT records at the apex
dig @192.0.2.53 corp.example.test TXT +noall +comments +answer

# DMARC policy (if the zone uses email)
dig @192.0.2.53 _dmarc.corp.example.test TXT +noall +comments +answer

# Rules on CAs permitted to issue certificates
dig @192.0.2.53 corp.example.test CAA +noall +comments +answer

# Service record in the lab (if present)
dig @192.0.2.53 _ldap._tcp.corp.example.test SRV +noall +comments +answer

# SVCB/HTTPS on appropriate endpoint, if server and dig support it
dig @192.0.2.53 app.corp.example.test HTTPS +noall +comments +answer
~~~

SPF is typically published as **TXT** and describes authorized sending sources per policy; **DMARC** publishes email authentication/handling policy at names starting with **_dmarc**. **DKIM** uses TXT records per selector, typically shaped as **selector._domainkey.example**. You cannot enumerate all DKIM selectors with a single apex TXT query. Nor should you assume having SPF/DMARC means the entire email system is secure.

**SRV** records include priority, weight, port, and target. They can indicate where a service is provided, but are only meaningful when the application/protocol uses SRV and queries the right name. Lack of SRV does not mean the corresponding service does not exist.

### 5.4. Reverse DNS (PTR)

~~~bash
# Reverse lookup a known address in the lab
dig @192.0.2.53 -x 192.0.2.20 +noall +comments +answer
~~~

Reverse DNS uses the **in-addr.arpa** tree for IPv4 and **ip6.arpa** for IPv6. PTR information can help when reviewing logs, identifying assets, or locating operational contacts. However, the reverse zone may belong to an ISP/cloud provider; a PTR hostname is not legal proof of IP ownership and does not confirm a service is active at that address.

### 5.5. Reading RCODEs: no record returned does not mean non-existent

When analyzing, use options that preserve **comments/status** to read DNS responses:

~~~bash
dig @192.0.2.53 nonexistent.corp.example.test A +noall +comments +answer
~~~

| Status / Symptom | Accurate interpretation |
|---|---|
| **NOERROR** with answer | Answer exists for the queried record type; inspect actual name, type, and RDATA |
| **NOERROR** with no record of that type (**NODATA**) | Name may exist, but has no RRset of the queried type |
| **NXDOMAIN** | Resolver/nameserver reports the queried name does not exist from that DNS viewpoint |
| **SERVFAIL** | Server failed to process successfully; may be upstream failure, DNSSEC validation, or misconfiguration |
| **REFUSED** | Server refused the query per policy; does not prove the name does not exist |
| **Timeout** | No response within wait period; may be network path, firewall, rate limit, or server |

An address returning no **A** record can still have **AAAA**, **MX**, **TXT**, **CNAME**, or data in another view. DNS may apply **negative caching** for eligible responses, so recent changes may not appear identically across all resolvers. Record the query vantage point for comparison.

## 6. Subdomain discovery and wildcard checking

### 6.1. Subdomain lists from evidence-backed sources

Subdomain candidates should come from inventory, CT, approved configs, internal docs, or a small list based on naming conventions. Example sequential lab queries:

~~~bash
dig @192.0.2.53 www.corp.example.test A +noall +comments +answer
dig @192.0.2.53 api.corp.example.test A +noall +comments +answer
dig @192.0.2.53 vpn.corp.example.test A +noall +comments +answer
dig @192.0.2.53 staging.corp.example.test A +noall +comments +answer
~~~

These queries verify how **candidate names** respond. They do not determine sensitivity or actual service state. Avoid generalizing from a wordlist that you have "scanned the entire" zone. DNS has **no universal API** to list every subdomain in a domain; data sources and collection methods determine coverage.

### 6.2. How does wildcard DNS cause false positives?

A **wildcard record** can cause many random names to receive the same answer. For example, if a zone has a record covering undeclared names, querying **abc-random.corp.example.test** still returns the default web gateway address. If a tool lists every name with an A record as a real subdomain, the output will contain many false entries.

~~~bash
# Compare an intentional name against an unlikely name in the lab
dig @192.0.2.53 app.corp.example.test A +noall +comments +answer
dig @192.0.2.53 very-unlikely-q7m4.corp.example.test A +noall +comments +answer
~~~

**Verification approach:** compare multiple distinct random names and record types; check authoritative answers and zone config when authorized; cross-check against inventory and permitted HTTP/TLS metadata. Wildcards can produce CNAMEs, addresses, or complex behavior, and do not necessarily return the same IP every time due to load balancing. **One identical answer is not enough to prove a wildcard**, especially when CDNs or redirects are involved.

### 6.3. CT logs, wildcard certificates, and DNS are three distinct sources

- **CT log** indicates which names appeared in issued/logged certificates; this is historical data, not directly DNS records.
- **Wildcard certificate** such as **\*.corp.example.test** proves the certificate covers a pattern of names under TLS rules; it does not list specific existing subdomains.
- **Wildcard DNS** is how a DNS server answers names matching certain conditions, not necessarily tied to a wildcard certificate.

Cross-checking helps reduce omissions and avoids equating "a name that once appeared" with "an active service."

## 7. Zone transfer (AXFR): administrative function and data exposure risk

**AXFR** is the DNS zone transfer mechanism, commonly used to synchronize between configured authoritative nameservers. AXFR can return many records in a zone, so allowing arbitrary sources to download zone contents can sometimes expose hostnames and service structures not meant to be publicized.

In a lab where you hold administrative rights or testing approval:

~~~bash
# Test AXFR against an authorized authoritative server in the lab
dig @192.0.2.53 corp.example.test AXFR +time=2 +tries=1
~~~

A restricted configuration may return **REFUSED**, **Transfer failed**, or another error; a timed-out request also does not by itself state the policy. Interpret results alongside source ACLs, authentication mechanisms, nameserver config, and service logs.

**Limitations when evaluating AXFR:**

1. Legitimate AXFR is an operational mechanism, **not inherently an attack**; in a proper system, it must be restricted to authorized recipients and authentication mechanisms.
2. **Not all authoritative DNS systems allow AXFR**, especially DNS managed by cloud/CDN providers.
3. **Source ACLs, TSIG, or transport protections** can be configured per infrastructure requirements so only legitimate receivers are permitted.
4. AXFR on one zone **does not mean enumerating every delegated zone** under a domain.
5. **DNSSEC signs data for authenticity/integrity**, does not encrypt zone contents, and does not replace restricting AXFR.

If overly broad transfer permissions are found, record the zone, nameserver, test source address, response received, scope of exposed data, and impact. There is no need to copy or include full sensitive details in a report if a summary suffices to verify the issue.

## 8. DNSSEC and enumeration limitations

**DNSSEC** protects origin authenticity and integrity of DNS answers via cryptographic signatures and a chain of trust. Related record types include **DNSKEY**, **DS**, **RRSIG**, **NSEC/NSEC3**.

~~~bash
# In a DNSSEC-enabled lab, inspect DNSKEY and DNSSEC data if present
dig @192.0.2.53 corp.example.test DNSKEY +dnssec +noall +comments +answer
~~~

Points to distinguish:

- Having **DNSKEY/RRSIG** does not confirm a complete DNSSEC validation chain from trust anchor to zone; **DS at the parent zone** and validation behavior must be evaluated.
- **NSEC** can reveal relationships between signed names in a zone when answering for non-existent names; some configurations can make name discovery easier.
- **NSEC3** uses hashing in providing proof of non-existence; it **does not guarantee complete concealment** of name lists and has limitations depending on deployment.
- DNSSEC **does not encrypt DNS queries**. Channel privacy between client and resolver is a separate concern involving solutions like DoT/DoH depending on the chosen architecture.
- DNSSEC also does not prove the application endpoint is secure: TLS certificates, service authentication, authorization, and firewalls remain necessary.

For defenders, checking DNSSEC aims to confirm an active trust chain, sound signing/key-rollover policies, validation failure monitoring, and avoidance of unnecessary zone disclosures.

## 9. How do DNS enumeration results relate to network risk?

### 9.1. Scenarios to analyze

| DNS finding | Asset / dependency | Risk question | Defensive verification step |
|---|---|---|---|
| **admin** or **vpn** name has public A/AAAA | Admin portal, VPN, identity | Is an admin interface exposed beyond intended scope? | Cross-check firewall/VPN config, ACLs, and owner |
| CNAME points to old cloud/SaaS service | DNS namespace, service tenancy | Is the target resource still controlled by the org? Signs of dangling DNS? | Check service account and retirement workflow; do not conclude takeover from CNAME alone |
| AXFR available from unexpected source | Zone contents and naming architecture | Are internal hostnames overly disclosed? | Verify transfer policy/ACL/TSIG and types of exposed data |
| Internal names, devices, or test environments in public DNS | System architecture info | Are unnecessary hostnames published, giving attackers clues? | Review split-view architecture and public DNS policy |
| A exists and AAAA is also published | IPv6 exposure surface | Are IPv6 defenses consistent with IPv4? | Review IPv6 firewall/routes, inventory, monitoring, and authorized connectivity tests |
| SPF/DMARC/CAA config misaligned with security goals | Domain identity, email/certificate systems | Could misconfiguration raise spoofing or unintended cert issuance risk? | Assess with email/PKI teams; verify policies and actual flows |
| NS/resolution path depends on one provider | DNS availability | If the provider goes down, can apps still resolve? | Check redundancy design, SLAs, recovery testing, and monitoring |
| DNS logs show unusual names | Telemetry, endpoints, DNS resolver | Is it misconfiguration, legitimate software, or C2/exfiltration signals? | Correlate logs with source device, timestamp, volume, and app behavior |

**Dangling DNS** is a condition where a record still references a name or resource that is no longer properly provisioned. Some third-party resource types can create **subdomain takeover** risk if others are permitted to claim the identifier; exploitability depends on the provider. Confirmation requires checking resource ownership with the admin team, not relying solely on 404 messages or DNS CNAMEs.

### 9.2. DNS enumeration does not replace traffic analysis

DNS shows **how names are mapped and published**; it does not describe actual application flows. For example, **db.corp.example.test** having a private address does not confirm the database only accepts connections from the application subnet. Combine it with flow logs, firewall rules, VPC/VNet routes, security groups, IAM, and service authentication.

In threat modeling, place DNS alongside other defensive layers:

- **Network segmentation:** which hostnames can an application resolve, and where can it actually connect?
- **Firewall/ACL:** do public A/AAAA records align with access policies? Are IPv6 policies equivalent?
- **VPN and connection auth:** do queries over VPN return different answers than public? Does internal DNS leak names to public resolvers?
- **IDS/IPS and DNS monitoring:** is there sufficient telemetry from resolvers and egress paths to detect anomalies?
- **Cloud:** are zones, records, load balancers, security groups, DNS edit permissions, and resource lifecycles synchronized?
- **Wi-Fi:** do guest, BYOD, and corporate networks use resolvers and resolution policies appropriate to each zone?

### 9.3. Governance practices to reduce risk

1. **Maintain a domain and zone inventory:** tie every critical zone/record to an application, owner, purpose, and environment; keep changes traceable.
2. **Restrict DNS modifications:** least-privilege admin roles, MFA on relevant accounts, change reviews, and audit logs for record/zone edits.
3. **Control zone transfers:** allow only authorized secondaries/recipients, using authentication and appropriate channel protection.
4. **Avoid publishing unnecessary names:** consider split-view DNS, private zones, and naming conventions to avoid leaking architecture; operate and monitor split-view carefully.
5. **Track orphaned records:** when deleting cloud/SaaS services, check leftover CNAME, A/AAAA, NS, and dependent records.
6. **Protect resolvers:** restrict open recursion as needed, patch software, apply query rate limits and amplification/abuse protections per architecture.
7. **Monitor changes:** watch sensitive records, DNSSEC config, NS, MX, TXT, admin permissions, and baseline deviations.
8. **Test outage scenarios:** evaluate single points of failure, cache lifetimes, nameserver failovers, and impacts on internal DNS, VPN, and applications.

## 10. Mini case study: building a DNS asset inventory for an organization

### 10.1. Hypothetical data

Suppose the infrastructure team manages **corp.example.test** and an internal authoritative server. Initial inventory contains:

| FQDN / zone | Record (illustrative) | Asset group | Observation to verify |
|---|---|---|---|
| **app.corp.example.test** | A → 192.0.2.20; AAAA → 2001:db8::20 | Business app | Has both IPv4 and IPv6; check dual-stack policies |
| **portal.corp.example.test** | CNAME → app.corp.example.test | User alias | Identify owner and dependency chain |
| **vpn.corp.example.test** | A → 192.0.2.30 | VPN gateway | Multi-factor auth, logging, and role-based access restrictions |
| **mail.corp.example.test** | A → 192.0.2.40 | Email service | Verify MX, SPF, DKIM, DMARC per design |
| **old-app.corp.example.test** | CNAME → retired.vendor.example | Retired name, investigate | Check target resource and ownership before concluding risk |
| **corp.example.test** | NS/SOA/TXT | DNS administration | Control edit permissions, AXFR, and monitoring |

All names, IPs, and results above are **simulated**. The example **retired.vendor.example** represents a fictional SaaS dependency and is not a claim about any specific provider.

### 10.2. Turning observations into verifiable records

A minimal inventory record template:

~~~yaml
asset_id: DNS-APP-001
fqdn: app.corp.example.test.
observed_record_types: [A, AAAA]
observed_answers:
  A: [192.0.2.20]
  AAAA: ['2001:db8::20']
queried_nameserver: 192.0.2.53
source_type: authoritative_dns_query
environment: lab
business_owner: application_team
security_zone: application
evidence_note: "Observed in authorized lab; confirm asset ownership"
verification_status: pending_owner_confirmation
~~~

In a real system, add **UTC timestamp**, TTL, response code, DNS view, CNAME chain, evidence source, sensitivity level, service purpose, and links to verification tickets. If multiple resolvers return different answers, store each observation separately rather than overwriting.

### 10.3. Analyzing three findings

**Finding A — AAAA record present:** if monitoring and firewalls control only IPv4, there is a risk of overlooking the IPv6 path. **Action:** verify effective IPv6 policy, permitted flow sources, and network visibility rather than assuming IPv6 is open.

**Finding B — CNAME of a retired application:** this could simply be leftover config, or a sign that cloud resources were not decommissioned consistently. **Action:** contact the owner, verify the target resource's status, and remove/update the record through change management once evidence is confirmed.

**Finding C — Overly broad zone edit permissions:** having many hostnames does not make DNS dangerous; what matters is who can alter mappings. **Action:** review IAM/RBAC, edit history, MFA, cross-environment separation, and recovery from known-good configs.

Findings should include confidence (*confirmed/likely/unverified*), expected impact, owning team, and sufficient evidence to re-verify after changes.

## 11. Notes on interpreting results and troubleshooting

| Situation | Possible causes | How to analyze |
|---|---|---|
| Results differ between two machines | Split-view DNS, different resolvers, VPN, cache, or policy | Record source and resolver; compare authoritative/recursive as authorized |
| No A record, yet service is still reachable | AAAA present, CNAME, cached data, proxy/hosts file, or alternate routing | Check all record types and actual client/network configuration |
| Multiple changing IP addresses returned | DNS load balancing, CDN, or geo-based policies | Collect multiple controlled samples; distinguish endpoints from hostnames |
| Random names all return an IP | Wildcard DNS, reverse proxy, or catch-all service | Use control names and verify ownership evidence |
| NXDOMAIN today, yet CT once listed the name | Retired asset, different DNS view, or historical CT entry | Verify with inventory and owner; do not treat as proof of a running system |
| DNSSEC validation error, SERVFAIL | Mismatched DS/DNSKEY, expired signatures, clock skew, or resolver fault | Check DNSSEC status from appropriate vantage points |
| SOA/NS look different than expected | Delegation, secondary servers, cloud DNS, split-view, mixed configuration | Identify actual authoritative zone and delegation chain |
| DNS query succeeds, yet app fails to connect | TCP/UDP service, firewall, TLS, routing, or app permissions | Combine DNS with network analysis, service logs, and access policy |

**Especially for DNS over UDP/TCP:** Traditional DNS typically uses UDP/53, yet TCP/53 has legitimate roles in queries, large responses, and zone transfers. EDNS(0) supports extended DNS features; large packet sizes can interact with MTU, fragmentation, or firewall controls. When a DNS query has issues, inspect DNS response codes, UDP/TCP transport, packet size, ICMP error messages, and network policies rather than blaming DNS records alone.

## 12. Self-check exercises

**Exercise 1 — Choosing records:** you need to determine whether a hostname is published over IPv6, which mail servers are designated, and whether the zone uses DNSSEC. Which record types will you query?

*Hint:* query **AAAA**, **MX**, then inspect **DNSKEY/DS/RRSIG** and appropriate validation behavior. Complete DNSSEC cannot be concluded from DNSKEY at a single nameserver alone.

**Exercise 2 — False positives:** a tool reports 10,000 "subdomains," yet querying random names returns the same CNAME. Can you conclude 10,000 services are active?

*Hint:* **no**. Check for wildcards, compare multiple control names, and cross-check against sources with evidence of real assets.

**Exercise 3 — AXFR:** on the lab authoritative server, an AXFR query from a host outside the secondary list still returns the full zone. What should you report and which control should you verify?

*Hint:* record source IP, zone, nameserver, response, and scope of exposed data; recommend restricting AXFR with ACL/TSIG or appropriate mechanisms and re-testing from an unauthorized source. Do not demand disabling AXFR entirely if it supports legitimate synchronization.

**Exercise 4 — Dangling DNS:** a CNAME still points to a vendor hostname no longer in use. Is this definitely a confirmed subdomain takeover?

*Hint:* not yet. Verify target service status, ownership, provider conditions, and proper name retirement. DNS is an investigative lead, not proof of exploitation.

**Exercise 5 — Detecting discrepancies:** **app.corp.example.test** returns a private IP on VPN but a different IP on public DNS. Must the two answers be identical?

*Hint:* no. This may be legitimate split-view DNS. Determine the design intent, record owner, routing/firewall policies, and access rights in each zone.

**Exercise 6 — Prioritizing remediation:** you have these findings: (1) an old internal hostname in CT, (2) an AAAA record for an admin portal missing from inventory, (3) an MX pointing to an approved email provider. What will you prioritize for verification?

*Hint:* prioritize **(2)** because an untracked access path may exist; still verify access controls and policy before concluding a flaw. **(1)** needs verification of currency and sensitivity. **(3)** is a likely valid configuration if aligned with design.

## 13. Knowledge summary

DNS enumeration uncovers **clues about assets and dependencies** through domain records. An effective approach combines passive sources, controlled active queries, record analysis, wildcard/split-view verification, and inventory cross-checking. A hostname resolving in DNS does not prove a service is running, yet it can indicate an entry point, dependency, or configuration needing inspection.

In network security practice, the most important output is not the number of subdomains found, but an **asset list with evidence sources, owners, exposure levels, risks, and verifiable defensive actions**. That map helps infrastructure teams coordinate DNS management with firewalls, VPNs, IDS/IPS, network segmentation, identity protection, and cloud infrastructure.

### References

- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034): DNS structure, zones, and name resolution.
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035): record formats, messages, and DNS mechanisms.
- [RFC 5936 — DNS Zone Transfer Protocol (AXFR)](https://www.rfc-editor.org/rfc/rfc5936): zone transfer mechanism.
- [RFC 4592 — The Role of Wildcards in the Domain Name System](https://www.rfc-editor.org/rfc/rfc4592): DNS wildcard rules.
- [RFC 4033 — DNS Security Introduction and Requirements](https://www.rfc-editor.org/rfc/rfc4033): model for protecting DNS data with DNSSEC.
- [RFC 7766 — DNS Transport over TCP](https://www.rfc-editor.org/rfc/rfc7766): role of TCP in DNS.
- [RFC 9156 — DNS Query Name Minimisation to Improve Privacy](https://www.rfc-editor.org/rfc/rfc9156): reducing domain info disclosed during resolution.
- [RFC 9460 — Service Binding and Parameter Specification via the DNS (SVCB and HTTPS)](https://www.rfc-editor.org/rfc/rfc9460): SVCB/HTTPS records.
