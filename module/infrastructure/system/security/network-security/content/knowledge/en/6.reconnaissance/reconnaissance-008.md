# Subdomain discovery: discovering subdomains in network reconnaissance

## Learning objectives

After this lesson, you will be able to:

1. Explain **subdomain**, **FQDN**, **DNS zone**, **delegation**, and the role of subdomain discovery in the reconnaissance phase of network security.
2. Distinguish **passive** and **active** discovery sources; build a subdomain inventory workflow within authorized scope.
3. Use DNS queries to verify A/AAAA, CNAME, NS, MX, TXT, and SRV records and understand why a domain appearing in historical data may no longer be active.
4. Identify **wildcard DNS**, records existing without live services, CDNs, split-horizon DNS, duplicates, error responses, and common causes of false conclusions.
5. Connect findings to **shadow IT** risks, orphaned services, exposed admin surfaces, uncleaned DNS configs, and subdomain takeover risks; propose safe verification and remediation.
6. Produce an evidence table with source, timestamp, status, owner, and confidence to support monitoring, threat modeling, and secure network architecture.

## 1. What is subdomain discovery?

**Subdomain discovery** is the process of uncovering subdomains associated with a root domain or defined **DNS zone**, then assessing which names exist, what resources they point to, and whether they fall under the organization's administrative scope.

Examples in the hypothetical documentation domain `example.test`:

```text
example.test                     Root domain placed in scope
www.example.test                 A subdomain
api.example.test                 Another subdomain
dev.api.example.test             Multi-level subdomain
_dmarc.example.test              DNS name used for email policy records
example.test.attacker.invalid    NOT part of the example.test DNS tree
```

**FQDN** (*Fully Qualified Domain Name*) is the complete name from a node to the DNS root; in canonical representation it carries a trailing root dot, such as `api.example.test.`. In practice, interfaces and tools often omit the trailing dot when displaying.

A **DNS zone** is the slice of DNS data managed by an authoritative DNS system. A domain may be split into multiple zones through **delegation**; for example, `lab.example.test` may have its own NS servers. Thus, "belonging to the name tree" and "managed by the same admin team" do not always coincide.

A DNS name also **does not equate to a single server**: one name may map to many IPs, one IP may serve many hostnames, a hostname may be a CNAME alias, or it may exist solely for email/policy with no web server.

### 1.1. Position in network security

In the **SECURITY_NETWORK_SECURITY** module, subdomain discovery is a reconnaissance step serving **attack surface inventory**, helping identify points that require management and defense. It feeds threat modeling, network segmentation, firewalls, DNS security, intrusion detection, and cloud infrastructure review.

```mermaid
flowchart TD
    A["Domain scope / survey authorization"] --> B["Passive sources"]
    A --> C["Bounded active DNS sources"]
    B --> D["Candidate list"]
    C --> D
    D --> E["Normalize + deduplicate + scope check"]
    E --> F["Verify DNS and status"]
    F --> G["Correlate assets + owner + exposure"]
    G --> H["Prioritize risks and remediate"]
    H --> I["Update inventory + periodic monitoring"]
```

The workflow **distinguishes three separate outcomes**:

- **Name observed**: an external source or internal catalog previously mentioned the hostname.
- **Current DNS record exists**: querying one or more record types returned a valid answer; does not confirm HTTP/HTTPS is running.
- **Service active**: application checks show the service responds at observation time; still requires owner and governance verification.

Every statement must be stored with its **observation timestamp** and evidence source.

## 2. Preparing scope and survey conditions

Before collecting, define:

| Component | Needs clarification |
|---|---|
| **Authorized domains/zones** | Root domains, delegated subdomains, excluded names or zones. |
| **Objective** | Asset inventory, finding unmanaged services, reconciling DNS with CMDB, or tracking changes. |
| **Access permissions** | Read-only public data, internal DNS lookup rights, cloud APIs, asset admin catalogs. |
| **Technical limits** | Queries per second, operational time windows, provider limits, and incident reporting channels. |
| **Data to store** | Hostname, record type, result, source, timestamp, owner, risk notes. |
| **Stopping boundary** | Do not expand scanning into partner infrastructure/domains merely because of a CNAME, redirect, or shared IP. |

Run **active queries** and service checks only against assets you own or hold explicit assessment permission for. Public data may be reviewed per research scope, yet sending bulk queries or testing configurations must obey applicable authorizations and limits.

This lesson uses `lab.example.test` as a **simulated environment**. Addresses `192.0.2.0/24` and `198.51.100.0/24` are documentation ranges. Illustrative commands return simulated results only if you run your own DNS lab; **do not assume sample names exist on the public Internet**.

### 2.1. Right domain does not guarantee right organization

Suppose `shop.example.test` exists, yet the business delegated zone operations to another company; testing permissions may be restricted. Conversely, an organization-owned app may use a hostname under a SaaS provider's domain, yet that domain **does not automatically enter subdomain discovery scope**.

Text-based scope matching must validate **DNS label boundaries**:

- `api.example.test` belongs to `example.test`.
- `example.test` is the apex of the `example.test` scope.
- `example.test.evil.invalid` does not belong to `example.test`.
- `notexample.test` does not belong to `example.test`.

In real tooling, normalize casing, trailing dots, and internationalized names (IDNA/Punycode) and clarify delegations. Never check scope by merely searching for the substring `example.test` anywhere in a string.

## 3. Passive discovery

Passive methods find names from sources that have already recorded information, generally **without sending queries to target application servers**. However, querying third-party lookup services still generates traffic to those data providers and is subject to their policies and rate limits.

| Source | Names discoverable | Strengths | Limitations |
|---|---|---|---|
| **Certificate Transparency (CT)** | Names in SANs of public TLS certificates | Reveals hostnames ever issued certificates | Certificates may be expired; names may never have served apps |
| **Passive DNS** | Previously observed DNS records and name/IP mappings | Useful for history and changes | Incomplete, potentially stale, or provider-filtered |
| **Internal catalogs / CMDB** | Enterprise-managed hostnames | Easy to tie to owner and purpose | May miss assets created outside formal workflows |
| **Authoritative DNS / DNS provider API** | Managed records in authorized zones | High accuracy for directly managed zones | Does not prove backend services still run |
| **Cloud / ingress inventory** | Hostnames in load balancers, ingress, API gateways, IaC | Ties to resources and deployment versions | May exclude SaaS apps or external DNS |
| **Public docs, source code, web links** | Hostnames in public configs or paths | Adds hard-to-guess names | Often contains examples, stale info, or out-of-scope hosts |
| **Search engines, tech docs, archives** | Previously published or indexed names | Catches names forgotten in inventories | Indexes cannot be treated as current DNS state |

### 3.1. Reading Certificate Transparency results properly

CT logs record published certificates to increase certificate issuance visibility. When a certificate contains `api.example.test` in its *Subject Alternative Name (SAN)*, you gain a **hostname candidate once declared in a certificate**.

That **does not prove**:

- The hostname currently has a DNS record.
- A server accepts HTTPS connections.
- The name is owned or authorized for survey by the organization.
- The certificate is still valid, trusted, or actively served.

A wildcard certificate like `*.example.test` also **cannot enumerate concrete subdomains**; a certificate wildcard is a name-matching pattern, not a catalog of live hosts.

CT data often repeats across renewals. Split SAN names, normalize, deduplicate, save discovery timestamps, and **do not count each certificate as a new subdomain**.

### 3.2. Passive DNS is historical evidence

Example:

```text
2026-09-10  old-api.example.test -> 192.0.2.30
2026-11-28  No A/AAAA remaining at surveyed resolver
```

The first result helps surface legacy assets, yet you cannot infer on November 28 that the hostname is still active. Assign it **historical-only** or **unverified** until confirmed.

DNS can differ between public resolvers, corporate resolvers, and authoritative servers; a passive DNS provider's sensor view is also not a complete picture of the Internet.

## 4. Active discovery within authorized scope

Active discovery sends DNS queries to verify specific names or test candidates from a small approved list. This method requires rate control and awareness of impact on DNS resolvers/authoritative servers.

### 4.1. Querying meaningful records

Assume you configured a lab DNS server resolving `lab.example.test`. Typical commands:

```bash
# Check IPv4/IPv6 for a hostname
dig +noall +answer api.lab.example.test A
dig +noall +answer api.lab.example.test AAAA

# Inspect alias; CNAME may point to a provider-managed hostname
dig +noall +answer dev.lab.example.test CNAME

# Check mail infrastructure and delegation
dig +noall +answer lab.example.test MX
dig +noall +answer lab.example.test NS

# Records for email protection, certs, and service discovery
dig +noall +answer _dmarc.lab.example.test TXT
dig +noall +answer lab.example.test CAA
dig +noall +answer _sip._tcp.lab.example.test SRV

# Query a lab DNS server you manage directly
dig @192.0.2.53 api.lab.example.test A +noall +answer
```

`dig +short` is handy for quick glances yet **insufficient** to distinguish NXDOMAIN, NODATA, timeouts, and server errors. When verifying, inspect full output or check `status`, `ANSWER SECTION`, `AUTHORITY SECTION`, and resolver address.

Example:

```text
$ dig @192.0.2.53 api.lab.example.test A +noall +answer

api.lab.example.test.  300  IN  A  192.0.2.20
```

This is **illustrative** output: the 300-second TTL and simulated IP are built for the lab. An A record alone does not prove an HTTP application is running at that address.

### 4.2. Significance of DNS record types for inventory

| Record | Discovery hint | Inference limitations |
|---|---|---|
| **A / AAAA** | Hostname maps to IPv4 / IPv6 | IP may belong to a CDN, proxy, or load balancer; does not represent one server |
| **CNAME** | Alias, sometimes leading to third-party services | CNAME target does not prove the resource is currently provisioned |
| **NS** | Nameserver names, possible delegation | NS is not a list of all hostnames |
| **MX** | Mail infrastructure tied to the domain | MX targets may belong to external email providers |
| **TXT** | SPF/DMARC policies, domain verification, config details | May contain sensitive details; avoid exporting verbatim unnecessarily |
| **SRV** | Declared services and ports, e.g., SIP | Record presence does not guarantee a service is listening |
| **CAA** | Policy of CAs allowed to issue certificates | Does not reveal all hosts using TLS |
| **HTTPS/SVCB** | Service parameters and alternate connection endpoints | Requires understanding priority/alias and app fallback behavior |

A name may **lack A/AAAA** yet still possess TXT or MX records. An `A` query returning "no data" does not mean "the name does not exist at all."

### 4.3. Checking delegation and authority

If an enterprise has a zone `team.lab.example.test` with dedicated nameservers, inspect NS records at the delegation boundary and cross-check with the admin catalog. Recursive resolver responses may be cached per TTL; when confirming the latest configuration state, query verified authoritative servers under your control (per operational procedure).

**Zone transfer (AXFR)** should be used only when you are the administrator or authorized to test that DNS server. Allowing unauthorized clients to transfer a whole zone is a configuration issue, though most valid authoritative servers refuse it:

```bash
# Only in lab / authorized authoritative servers under your control
dig @192.0.2.53 lab.example.test AXFR
```

Do not use AXFR as a default sweep against out-of-scope DNS servers. Remember: a zone may legitimately allow AXFR between authorized primary/secondary DNS servers while remaining access-secure.

### 4.4. Generating candidates from naming conventions

Some names may come from docs, IaC configs, and project catalogs:

```text
api.lab.example.test
auth.lab.example.test
vpn.lab.example.test
mail.lab.example.test
dev.lab.example.test
staging.lab.example.test
monitor.lab.example.test
```

When authorized for active testing, candidates can be checked against the lab resolver. This sample list only explains the technique. In practice, **do not assume common names exist**, do not expand to large wordlists beyond agreed bounds, and do not increase DNS load merely to find more names.

For each candidate, store negative results, timestamps, resolver, and query type. That aids comparison across inventory cycles and investigating cache or inconsistent DNS responses.

## 5. Normalization, deduplication, and scope checks

An aggregated list might contain:

```text
API.LAB.EXAMPLE.TEST
api.lab.example.test.
*.lab.example.test
dev.lab.example.test
api.lab.example.test
example.test.evil.invalid
```

Processing steps:

1. Trim surrounding whitespace; spot invalid strings or entries mixed with URLs, ports, or paths.
2. Extract hostnames from URLs structurally; never use arbitrary string slicing.
3. Normalize trailing dots and DNS casing; handle Unicode via **IDNA** before storing comparison keys.
4. Store wildcards (`*`) as **patterns**, not concrete hosts.
5. Check scope by DNS label boundaries; store out-of-scope names separately if ownership investigation is warranted.
6. Deduplicate within the same domain and merge **discovery sources** into a single record.
7. Preserve original sources/evidence and timestamps rather than overwriting historical discoveries with new results.

Example scope-check logic for names already normalized to ASCII/Punycode:

```python
def is_in_scope(fqdn: str, allowed_zone: str) -> bool:
    # Both values are already IDNA-normalized and validated.
    fqdn = fqdn.rstrip(".").lower()
    allowed_zone = allowed_zone.rstrip(".").lower()
    return fqdn == allowed_zone or fqdn.endswith("." + allowed_zone)

assert is_in_scope("api.lab.example.test", "lab.example.test")
assert not is_in_scope("lab.example.test.evil.invalid", "lab.example.test")
assert not is_in_scope("notlab.example.test", "lab.example.test")
```

This snippet only illustrates **label-suffix matching**. Production tooling must also validate legal DNS labels, handle internationalized characters, and enforce authorization across delegated zones.

## 6. Verifying findings and avoiding false positives

### 6.1. Understanding DNS response states

| Outcome | Interpretation | Verification action |
|---|---|---|
| **NOERROR with answer** | Answer exists for the queried record | Check A/AAAA/CNAME/related records; verify owner |
| **NOERROR without matching answer (NODATA)** | Name may exist, yet lacks the queried record type | Try other relevant record types; inspect authority section |
| **NXDOMAIN** | Resolver reports the name does not exist in that query context | Check resolver, delegation, internal DNS, and negative cache |
| **SERVFAIL** | Resolver/authoritative failed or could not complete resolution | Check DNSSEC, network path, authoritative health, and test timing |
| **Timeout** | No response within deadline | Check network, firewall, resolver, and rate limits |
| **REFUSED** | Server refused to answer query | Check ACL policy and permissions; do not treat as "non-existent" |

DNSSEC can provide cryptographic integrity verification for DNS answers along a trust chain, yet does not verify which enterprise owns the underlying application resource.

### 6.2. How wildcard DNS skews results

A zone may be configured with:

```dns
*.lab.example.test. 300 IN A 192.0.2.200
```

Then many undefined names, such as `random-a9f2.lab.example.test`, still receive an A response. Tools checking solely for "has an IP" can **overcount thousands of subdomains**.

Sensible verification workflow:

1. Query several random names unlikely to collide with real names within the **same authorized DNS zone**.
2. Compare A, AAAA, CNAME, TTL, and behavior against candidate names.
3. Inspect authoritative DNS configs when authorized; separate explicit records from wildcard-synthesized answers.
4. Mark names as **suspected-wildcard** if evidence is insufficient, instead of claiming the hostname is a real application.
5. If authorized to probe the service, confirm the hostname has distinct application behavior via proper signals, not merely a web server returning a default page.

Wildcard DNS has specific semantics: once a node exists at a name, wildcards **do not necessarily** apply to queries beneath that node. Do not rely on one pair of queries to declare all hostnames wildcard-generated.

### 6.3. Other common sources of skew

**Split-horizon DNS:** `portal.lab.example.test` may resolve to a private IP on corporate DNS while lacking a public record; record the resolver/vantage point. Do not push internal names to public services if policy forbids it.

**CDNs and shared hosting:** Different names point to the same IP ranges or edge servers. Do not merge them into one asset solely because IPs match; nor treat CDN IPs as enterprise-owned assets.

**CNAME chains and redirects:** `docs.lab.example.test` may CNAME to SaaS or HTTP-redirect to another domain. That shows a **service dependency**, not automatic authorization to scan the target domain.

**Historical data:** Certificates, archives, or passive DNS may retain retired hostnames. Mark `historical` and verify current state before reporting a "running host."

**Policy names:** `_dmarc.lab.example.test` or DKIM selectors are subdomains syntactically yet are not web servers; inventory by **record type and function**, avoiding blanket HTTP probes.

**Temporal changes:** DNS providers, load balancers, and deployments continuously alter outputs. Store TTLs and check timestamps; never interpret a one-time observation as permanent state.

## 7. From hostname to real service and asset

Discovering a hostname is the **first step** of attack surface mapping. After DNS verification, link the hostname to assets from authoritative sources:

| Data layer | Example info | What can be inferred? |
|---|---|---|
| DNS | `api.lab.example.test` → A `192.0.2.20` | A DNS mapping existed at query time |
| Load balancer / ingress | Virtual host, listener, backend service ID | Name may be configured to receive traffic at the endpoint |
| TLS | Certificate, SANs, SNI/mTLS config | Signs of TLS identity configuration; check validity |
| Cloud inventory / IaC | Resource ID, environment, deployment owner | Traceability to owner and resource lifecycle |
| HTTP/API / access logs | Host, route, status, request ID | Service processes requests; distinguish 200/301/403/404/default pages |
| Firewall / flow telemetry | Allowed/denied flows, 5-tuple | Assess exposure and connection direction |

For HTTP apps sharing an IP, **HTTP Host** and **TLS SNI** values can select the virtual host. Thus, probing an IP directly may differ from probing by hostname. Likewise, a valid TLS certificate does not automatically confirm full application ownership or service security.

If authorized to probe a lab endpoint:

```bash
# Use only with lab names having configured DNS and HTTP/TLS services
curl --head --max-time 5 https://api.lab.example.test
```

When using HTTP HEAD, some applications may not support HEAD or may behave differently than with GET; record output strictly as observed without turning a status code into a "secure" declaration.

### 7.1. Assigning statuses by evidence level

Suggested classification:

- **candidate**: found in passive sources or candidate lists; unverified.
- **dns-verified**: record confirmed by a documented DNS source at a specific timestamp.
- **service-observed**: evidence exists that a service linked to the hostname responded within authorized scope.
- **historical-only**: previously observed, with no current evidence of existence.
- **suspected-wildcard**: result may stem from wildcard DNS; needs further resolution checks.
- **out-of-scope**: outside the defined domain/zone or authorized test scope.

These statuses are **not mutually exclusive**. For instance, a name may have a current DNS record without an identified owner, or be both `dns-verified` and `suspected-wildcard`. Data stores should record *independent pieces of evidence* and multiple tags rather than forcing every case into one rigid status.

## 8. Analyzing findings from a threat modeling perspective

A DNS record does not automatically create a vulnerability. Cross-check asset type, Internet exposure, configuration validity, and impact if abused.

| Finding | Risk to examine | Conditions to verify | Appropriate control |
|---|---|---|---|
| `admin.lab.example.test` has public A/AAAA | Admin UI may be exposed | What service, who has access, auth policy | Restrict access, MFA/SSO, ZTNA/VPN, monitoring, hardening |
| `staging.lab.example.test` still advertised | Test environment may hold weak configs | Still in use, contains sensitive data? | Environment isolation, ACLs, retire at end of lifecycle |
| CNAME to released SaaS service | Possible **dangling DNS** and takeover risk | Does provider still allocate resource, current ownership, unclaimed-name handling | Delete/update stale CNAME, resource lifecycle management, drift monitoring |
| Delegated NS zone lacks clear owner | Loss of delegation control | Who manages NS, domain status, change workflow | Centralized NS/delegation governance, periodic review |
| Unfamiliar hostname in CT log | Possible out-of-process cert issuance | Which names cert covers, issuer, registration purpose | CT monitoring, inventory reconciliation, issuance policy |
| Wildcard returns many hosts | Overstated attack surface reports | Confirmed wildcard vs. explicit records? | Separate wildcards from discovered hosts; verify per application |
| Old subdomain in passive DNS | Shadow IT or orphaned asset | Still in DNS/live service, owner, historical retention | CMDB reconciliation, DNS cleanup, decommission unused resources |
| Internal name leaked in docs/CT | Discloses structure, role, or environment | Truly internal, data already public, impact | Reduce unnecessary disclosure, protect sensitive content |

### 8.1. Dangling CNAMEs and subdomain takeover

A CNAME may point to an external provider's hostname after the underlying resource was deleted. Some services allow others to create a new resource bound to an unverified name; if controls are inadequate, that setup **can** allow someone to serve content under the subdomain.

However:

- **A CNAME existing does not mean a vulnerability exists.**
- **NXDOMAIN**, **404**, or "not found" at the target **is insufficient** to prove takeover feasibility.
- Providers differ in how they verify domains, resources, and ownership.
- Never attempt to claim another team's or partner's hostname to "confirm" without authorization; prioritize reviewing admin accounts and official provider docs.

The durable fix is **cleaning DNS simultaneously with resource deprovisioning**, automating dangling-reference checks, assigning owners, and validating post-deployment configs.

### 8.2. Prioritization

A practical approach evaluates:

1. **Finding confidence**: historical, live DNS, responding service, confirmed owner.
2. **Exposure level**: public Internet, partner network, VPN-only, internal DNS only.
3. **Asset role**: admin/API/SSO/mail, sensitive data services, staging environments.
4. **Current controls**: auth, MFA, firewalls, WAF, segmentation, monitoring.
5. **Impact and exploitability**: concrete technical conditions and evidence vs. pure hypothesis.

Never rate something "critical" merely from name strings like `admin`, `prod`, or `internal`. **Hostnames are investigative hints**, not measures of severity.

## 9. Practice scenario: inventorying `lab.example.test`

Assume the security team holds full administrative control over `lab.example.test` and collected:

| Discovered name | Source | Illustrative verification result | Initial assessment |
|---|---|---|---|
| `api.lab.example.test` | CMDB, authoritative DNS | A `192.0.2.20`, ingress configured | Live asset, attach owner and API controls |
| `vpn.lab.example.test` | Authoritative DNS | A `192.0.2.21` | VPN candidate, check access restrictions |
| `dev.lab.example.test` | CT, authoritative DNS | CNAME to managed service | Cross-check cloud resource and owner |
| `old.lab.example.test` | Historical passive DNS | No A/AAAA in current lookup | `historical-only`, check other record types |
| `random-a9f2.lab.example.test` | Wildcard probe query | A `192.0.2.200` matching random names | `suspected-wildcard`, exclude from live host list |
| `admin.lab.example.test` | Internal documentation | Does not resolve publicly; exists in internal DNS | Internal asset; do not conclude public exposure |

This is a **hypothetical dataset**, not reflecting an operational system. From this table:

- **Owner reconciliation goal**: link `api`, `vpn`, and `dev` to ops teams and IaC/cloud resources.
- **Exposure analysis goal**: compare internal/public DNS results and authorized firewall policies.
- **False-positive reduction goal**: separate wildcard matches from dedicated host candidates.
- **Lifecycle management goal**: mark `old` as historical, checking for remaining dependencies or records before proposing removal.

### 9.1. Sample CSV output format

```csv
fqdn,source,observed_at_utc,record_type,record_value,verification,owner,risk_note
api.lab.example.test,authoritative_dns,2026-11-28T04:30:00Z,A,192.0.2.20,dns-verified,team-api,review_external_access
old.lab.example.test,passive_dns,2026-09-10T10:00:00Z,A,192.0.2.30,historical-only,unknown,verify_lifecycle
random-a9f2.lab.example.test,lab_dns,2026-11-28T04:31:00Z,A,192.0.2.200,suspected-wildcard,team-dns,do_not_count_as_host
```

In production, add `evidence_uri` or a reference ID to secure logs/catalogs, `resolver`, `first_seen`, `last_seen`, `asset_id`, `scope_id`, and owner-verification fields. Protect internal details via access control, especially management DNS, environment names, and address history.

### 9.2. Visualizing the analysis pipeline

```text
Input domain/zone
   -> validate scope and authorization
   -> passive sources + internal catalogs
   -> normalize and deduplicate
   -> select candidates permitted for querying
   -> verify A/AAAA/CNAME/related records
   -> detect wildcards + resolver discrepancies
   -> correlate CMDB/cloud/ingress/owner
   -> prioritize by evidence + impact
   -> report + remediate + monitor drift
```

For large enterprise networks, automate this workflow on an **appropriate cadence**, separate collection from verification steps, and enforce clear query limits; running more frequently with higher query volume is not inherently better.

## 10. Monitoring and defensive operations

To convert reconnaissance into durable security controls:

- **Keep the DNS inventory as a governance source**: every critical subdomain has an owner, purpose, environment, expiration date, or retention rationale.
- **Reconcile with cloud/IaC**: check for DNS records pointing to deleted resources, unverified domains, or wrong target configs.
- **Monitor certificate issuance**: alert on new names or issuance requests diverging from the approved catalog.
- **Manage delegations and zones**: review NS, DNS providers, edit permissions, DNSSEC when appropriate, and change workflows.
- **Protect DNS/telemetry**: store DNS changes and query logs per policy, detect anomalies, and safeguard sensitive data.
- **Integrate with incident response**: when an unfamiliar host appears, check change logs, DNS registrations, deployments, traffic, and changer identity before concluding.
- **Decommission assets cleanly**: when retiring apps, update DNS, reverse proxies, certificates, firewall rules, secrets, monitoring, and CMDB in planned sequence.

Never use a single run of subdomain discovery to claim the entire attack surface is inventoried. Data always depends on access permissions, sources, timing, and vantage points.

## 11. Exercises and answers

**Exercise 1 — Domain scope.** An organization authorizes testing `example.test` and all its direct/indirect subdomains. Which names are in scope: `api.example.test`, `api.example.test.invalid`, `example.test`, `notexample.test`?

**Answer:** `api.example.test` and `example.test` belong to the name tree. The other two are out of scope. Still check explicit exclusions and delegations under testing authorization.

**Exercise 2 — Conclusions from CT.** CT lists `staging.example.test` in a certificate issued last year. Can you immediately report that the staging system is open to the Internet?

**Answer:** No. CT only shows a trace of a name appearing on a certificate. Query current DNS, verify the service within authorized scope, and contact the owner.

**Exercise 3 — Wildcards.** Ten unknown random names all return the same A record `192.0.2.200`. A tool reports 10 live subdomains. How do you handle this?

**Answer:** Flag suspected wildcard, check additional records and the authoritative zone, and compare real candidates against random names. Do not count 10 names as 10 assets without evidence of distinct configurations.

**Exercise 4 — NXDOMAIN from public DNS.** `admin.example.test` returns NXDOMAIN at a public resolver, while internal DNS returns A `10.10.10.8`. Does this name exist?

**Answer:** It likely exists in the **internal view** and is absent publicly. Store results by resolver/view, distinguishing internal DNS from public exposure.

**Exercise 5 — Dangling CNAME.** `docs.example.test` points to a hostname of a retired SaaS service. Should you immediately conclude "subdomain takeover confirmed"?

**Answer:** No. Verify resource status, the provider's domain-verification policy, and administrative ownership. Recommend the owner inspect and clean up the unused CNAME; never claim third-party targets without authorization.

**Exercise 6 — Remediation priority.** Two findings appear: (A) `admin.example.test` is public with SSO/MFA and VPN-only policy; (B) `staging.example.test` is public with unknown owner and sensitive test data. Should you prioritize by the word "admin" or by evidence?

**Answer:** By **evidence and impact**. Finding B shows stronger signs of urgent review despite A's sensitive-sounding name. Real assessment requires verifying network policies, data, access permissions, and owners.

## 12. Subdomain discovery checklist

- [ ] Define domains/zones, assets, exclusions, authorization, and query limits.
- [ ] Collect from passive sources and authorized catalogs; record provenance and timestamps.
- [ ] Normalize FQDNs, IDNA, trailing dots, deduplicate, and enforce DNS label boundaries.
- [ ] Distinguish historical names from current DNS records and live services.
- [ ] Verify relevant records: A/AAAA, CNAME, NS, MX, TXT, SRV, CAA, HTTPS/SVCB.
- [ ] Distinguish NXDOMAIN, NODATA, SERVFAIL, REFUSED, and timeouts.
- [ ] Check wildcards, split-horizon, caching, delegations, CNAME chains, CDNs, and IPv6.
- [ ] Link hostnames to real resources, owners, lifecycle states, and defensive policies.
- [ ] Assess risk only after gathering evidence; avoid equating IPs/hostnames with vulnerabilities.
- [ ] Save reports suitable for re-verification: source, timestamp, resolver, evidence, state, and limits.
- [ ] Create remediation tasks for orphaned DNS/assets and schedule periodic reconciliation.

## 13. References

- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034): domain structure, DNS zones, and resolution mechanisms.
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035): DNS record formats and message specifications.
- [RFC 8499 — DNS Terminology](https://www.rfc-editor.org/rfc/rfc8499): standardized DNS terminology.
- [RFC 4592 — The Role of Wildcards in the Domain Name System](https://www.rfc-editor.org/rfc/rfc4592): meaning and behavior of DNS wildcards.
- [RFC 9162 — Certificate Transparency Version 2.0](https://www.rfc-editor.org/rfc/rfc9162): transparency log model for certificates.
- [NIST SP 800-115 — Technical Guide to Information Security Testing and Assessment](https://csrc.nist.gov/pubs/sp/800/115/final): planning, scoping, and evaluating security assessments.
- [MITRE ATT&CK — Gather Victim Host Information / Gather Victim Network Information](https://attack.mitre.org/tactics/TA0043/): classification of reconnaissance activities for threat modeling.

**Key takeaway:** *Subdomain discovery yields asset candidates and DNS evidence; it does not confirm a service is running or vulnerable.* Useful cybersecurity output must answer **where the name was found, when it was verified, who owns it, and what defensive action is needed**.
