# Subdomain discovery: controlled subdomain discovery

**Subdomain discovery** is the process of finding and verifying subdomains belonging to a root domain, such as `api.example.com`, `admin.example.com`, or `staging.example.com` under `example.com`. In attack surface management, this helps organizations detect web services, APIs, administrative portals, test environments, and legacy endpoints that may not yet be recorded in the service inventory.

Subdomains are often created by multiple teams across different platforms. One team may manage public DNS, another deploys applications in the cloud, while SaaS providers create verification records or CNAMEs for integrations. Consequently, the subdomain list can change rapidly, and not every name remains active or under the organization's direct management.

Controlled discovery must start from an authorized scope, prioritize passive sources, and verify using appropriate evidence. When active querying is necessary, it must restrict domains, methods, rates, and execution windows. The goal is to build a traceable catalog and assign items to the right owners for handling, not to expand testing to out-of-scope systems.

## 1. What is a subdomain and why inventory it?

DNS resolves domain names into routing information or service data. A root domain can have many subdomains serving different purposes:

| Example | Possible purpose | What to verify |
|---|---|---|
| `www.example.com` | Public website | Active service and operating owner |
| `api.example.com` | API for apps or partners | Endpoints, authentication, versions, and data |
| `admin.example.com` | Administrative interface | Exposure, identities, and privileged access |
| `staging.example.com` | Pre-production environment | Data, secrets, and connections to production |
| `dev.example.com` | Development environment | Owner, access scope, and current status |
| `vpn.example.com` | Remote access portal | Administrative path and authentication controls |
| `old.example.com` | Legacy or transitioning service | Whether backend still exists and DNS is still needed |

Names are merely hints. `admin.example.com` is not guaranteed to be an admin interface; a hostname containing `test` may still serve real data. Verify function via configuration sources, owners, certificates, routing, and operational evidence.

Inventorying subdomains supports:

- Finding public endpoints not yet registered in the service catalog.
- Identifying exposed staging, development, or preview environments.
- Detecting lingering administrative interfaces or legacy APIs.
- Connecting domains to IPs, CNAMEs, load balancers, CDNs, API gateways, and cloud services.
- Finding stale DNS configurations, records pointing to retired services, or subdomain takeover risks.
- Tracking public surface changes when development teams deploy or migrate services.

Subdomain discovery is part of asset discovery. DNS results do not by themselves prove a host is reachable, a service is vulnerable, or an organization owns the target infrastructure. Those conclusions require separate evidence.

## 2. Defining scope before discovery

Before collecting data, clearly define the root domains and names within scope. Scope can be based on organization-confirmed domain lists, registration records, DNS zones managed by the organization, or testing authorization documents.

A scope definition should record:

- Root domains and approved variants.
- Owning organization or unit and the approver.
- Relevant zones, DNS accounts, and DNS providers.
- Included and excluded domains, plus wildcard handling rules.
- Permitted passive and active methods.
- Query, rate, timing, and execution source limits.
- Reporting procedures if third-party assets or sensitive data are discovered.

Do not assume every hostname containing a brand name belongs to the organization. A domain may be registered by another entity, subsidiary, partner, or individual. If ownership evidence is lacking, mark `ownership-unverified` and halt active steps on that asset until scope is confirmed.

### 2.1. Distinguishing apex domains, subdomains, and third-party assets

The root domain (*apex domain*) is a domain such as `example.com`. Subdomains can span multiple levels, e.g., `dev.api.example.com`. A CNAME record may point to a cloud or SaaS provider hostname. Managing the source domain does not mean the organization owns or is authorized to test every system at the CNAME target.

When encountering a record pointing to a third party:

1. Record the source hostname, record type, and published target.
2. Identify the service or provider used per integration records.
3. Verify the internal owner and business purpose.
4. Limit testing to assets within approved scope.
5. Route findings related to provider configuration through appropriate contacts and procedures.

## 3. Subdomain discovery methods

There are two main groups of methods: passive and active. Start with passive methods to gather information already published or retained by the organization, then use bounded active methods to verify missing pieces.

### 3.1. Internal sources and authoritative DNS

High-confidence sources are typically data managed by the organization:

- DNS zones and change history at the DNS provider.
- Infrastructure as Code, configuration repositories, and DNS deployment pipelines.
- CMDB, service catalog, application lists, and domain records.
- Cloud inventory, load balancers, CDNs, API gateways, and ingress controllers.
- Certificate inventory and certificate management systems.
- Change tickets, procurement records, and SaaS integration catalogs.

These sources help identify intentionally created records, owners, and service relationships. However, data may omit manual changes or zones managed by other teams. Clearly note extraction scope and timestamps.

### 3.2. Certificate Transparency

Certificate Transparency (CT) is a public logging system for TLS certificates issued by participating CAs. Domain names in the Subject Alternative Name (SAN) field of certificates can reveal hostnames currently or previously used, including hostnames absent from public documentation.

CT is useful for finding subdomain clues, but has limitations:

- Certificates may have expired or been revoked.
- A domain in SAN does not prove the endpoint is still active.
- A wildcard certificate like `*.example.com` does not enumerate specific hostnames.
- Certificates may include test names or temporarily generated names.
- A hostname may have received a certificate without ever serving an application.

Therefore, treat CT as a passive discovery source. Results must be normalized, deduplicated, and reconciled against DNS and internal inventory before classification.

### 3.3. Passive DNS and historical data

Passive DNS sources or historical observation data can provide domains seen in the past. They are useful for finding legacy endpoints, environment names, or rarely used hostnames. However, historical data can be stale, lack context, and fail to reflect current state.

For each result, record source, observation date, and confidence level. Do not treat a historical record as proof that the domain is still operated by the organization. Verify via current DNS, owner, and service status.

### 3.4. Bounded public search

Websites, technical documentation, public code repositories, status pages, API documentation, and search results may contain organization-published hostnames. When using public sources, collect only information needed for in-scope domains. Content in code repositories or documentation may be outdated or posted by third parties; check sources and dates.

Do not place discovered secrets, tokens, or personal data into the subdomain catalog. If publicly exposed sensitive information is found, record the location and minimal evidence, then route through incident or data exposure handling procedures.

### 3.5. Direct DNS queries

DNS queries help verify whether a hostname has current records and identify record types. Common types include:

| Type | Meaning | Value in inventory |
|---|---|---|
| A | Maps hostname to IPv4 address | Record IPv4 target and TTL |
| AAAA | Maps hostname to IPv6 address | Avoid missing IPv6 paths |
| CNAME | Alias pointing to another hostname | Track target service and provider dependencies |
| MX | Mail receiving servers for the domain | Identify related email infrastructure |
| NS | Authoritative DNS servers | Identify zone management or delegation |
| TXT | Text data, often used for verification and policies | Identify integrations; avoid collecting or publishing sensitive values |
| SRV | Declares service and port | Discover certain specialized services |

Example querying a hostname confirmed to be in scope:

```bash
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME
```

Or on Windows:

```powershell
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
Resolve-DnsName api.example.com -Type CNAME
```

These commands only query DNS for a specific hostname. Results can vary by resolver, cache, and TTL. If no answer is returned, the hostname may still exist in internal configuration or resolve via split-horizon DNS.

### 3.6. Active discovery using name lists

Within approved scope, a controlled wordlist may be used to check predictable names such as `api`, `admin`, `dev`, `staging`, or `status` under a root domain. This method is often called DNS brute-force or wordlist enumeration. It can generate many queries and load resolvers, so it requires:

- Running only against domains and zones confirmed in scope.
- Using small, context-appropriate, pre-approved wordlists.
- Setting rate, duration, and query-count limits.
- Complying with DNS provider policies and internal procedures.
- Not attempting zone transfers or other probing techniques outside permitted scope.
- Logging tool configs, timing, and results for reproducibility.

Do not use high-rate queries or massive wordlists to expand into unrelated domains. If signs of service impact appear or agreed limits are exceeded, stop the activity and notify the approval contact.

## 4. Controlled subdomain discovery workflow

A practical workflow can be broken into the following steps:

1. **Confirm scope:** define root domains, zones, testing authorization, exclusions, and limits.
2. **Passive collection:** gather internal DNS data, CT, historical data, and appropriate public sources.
3. **Normalize:** convert names to a uniform format, handle trailing dots, casing, and deduplicate.
4. **Verify DNS:** query required record types and store answers, TTL, resolver, and timestamps.
5. **Reconcile assets:** link hostnames with the service catalog, cloud inventory, CDN, load balancers, API gateways, and owners.
6. **Classify:** identify environment, exposure, service type, criticality, and ownership status.
7. **Bounded active verification:** perform only when authorized and when passive sources lack sufficient evidence.
8. **Prioritize handling:** identify endpoints with unknown owners, stale configurations, sensitive services, or records pointing to unmanaged targets.
9. **Update inventory:** store evidence, verifier, timestamp, and handling status.
10. **Monitor changes:** compare across collection runs and route new findings to the right owners.

```mermaid
flowchart TD
    S[Approved root domain] --> P[Passive collection]
    P --> N[Normalize and deduplicate]
    N --> D[Verify current DNS]
    D --> A[Reconcile service catalog and cloud inventory]
    A --> O{Owner and scope identified?}
    O -->|Yes| C[Classify exposure and criticality]
    O -->|No| U[Mark pending validation]
    U --> R[Owner verifies]
    R --> C
    C --> T{Active check needed?}
    T -->|Yes, approved| L[Bounded check]
    T -->|No| I[Update inventory]
    L --> I
    I --> M[Monitor changes and handle findings]
```

## 5. Verifying results and handling false positives

Discovery results may include stale names, internal hostnames, wildcard DNS, provider-generated names, or records no longer pointing to valid services. Before adding a subdomain to the verified catalog, distinguish the following states:

- **Discovered:** name found from at least one source.
- **DNS-resolved:** current resolver returns matching records.
- **Service-confirmed:** service or usage purpose has been identified.
- **Owner-confirmed:** an authorized owner confirmed the asset.
- **Out-of-scope:** asset does not belong to testing scope.
- **Historical / stale:** only historical evidence or outdated records exist.
- **Pending-validation:** additional evidence needed before classification.

Do not lump all discovered names into a list of active endpoints. A hostname with DNS answers may point to a shared address, CDN, or third-party service. Conversely, a hostname that does not resolve publicly may still be used in private DNS.

### 5.1. Wildcard DNS

A zone may configure a wildcard such as `*.example.com`, causing many individually undeclared names to return the same answer. This can cause wordlist enumeration to produce many results that look like valid hostnames.

To detect this, compare a few random names not on the list against discovered names, within approved query limits. If answers share identical characteristics, flag potential wildcard behavior and check zone configuration or confirm with the DNS owner. Do not conclude every hostname under a wildcard is an independent service.

### 5.2. CNAMEs and dangling DNS risk

Dangling DNS occurs when a DNS record still points to a target hostname or resource that has been deleted, deprovisioned, or is no longer controlled by the organization. In some services, if provider conditions permit, another party can register or claim the target resource and receive traffic sent to the subdomain. This risk is commonly called subdomain takeover.

When a suspicious CNAME is detected:

1. Record the source hostname, CNAME target, service type, and observation timestamp.
2. Reconcile against IaC, SaaS records, cloud inventory, and the application owner.
3. Verify whether the target resource still exists and belongs to the organization's account.
4. Do not attempt to register the target resource or execute takeover to prove the issue.
5. If the owner confirms the record is no longer needed, request DNS deletion or modification via the change process.
6. If the integration is still needed, the owner restores or reconfigures the target resource and verifies control.

Not every unresolvable CNAME is vulnerable to takeover. Evidence of target resource status, provider re-registration conditions, and control is required. Reports should phrase this as "suspected dangling DNS" until verified.

### 5.3. IP addresses and shared infrastructure

A subdomain may point to a shared IP of a CDN, reverse proxy, hosting provider, or load balancer. Do not treat all services on the same IP as belonging to one owner. Record the hostname, DNS records, CNAME, and identified provider; link to a target asset only when configuration evidence or owner confirmation exists.

## 6. Normalizing and storing discovery results

The catalog should store one record per discovered hostname, along with observation history and related DNS records. A reference data structure:

| Field | Content |
|---|---|
| FQDN | Fully qualified domain name, e.g., `api.example.com` |
| Root domain | Approved root domain |
| Record type | A, AAAA, CNAME, MX, NS, TXT, SRV, or appropriate type |
| Record value | Returned value; handle carefully if containing sensitive data |
| TTL | Record time-to-live at observation time |
| Source | DNS zone, CT, passive DNS, documentation, or other sources |
| First seen / last seen | First and most recent observation timestamps |
| Environment | Production, staging, development, test, or unknown |
| Service / owner | Related service and accountable team |
| Exposure | Public, private, delegated, third-party, or unknown |
| Validation state | Discovered, resolved, confirmed, stale, pending, or out-of-scope |
| Evidence | Query results, tickets, configurations, or owner confirmations |

Illustrative example record:

```yaml
subdomain:
  fqdn: api.example.com
  root_domain: example.com
  scope_status: approved
dns:
  records:
    - type: CNAME
      value: api-edge.example-provider.invalid
      ttl: 300
discovery:
  sources:
    - authoritative-dns-export
    - certificate-transparency
  first_seen: "2026-11-20T08:00:00Z"
  last_seen: "2026-11-28T08:00:00Z"
validation:
  dns_state: resolved
  service_state: confirmed
  ownership_state: owner-confirmed
  owner_team: api-platform
classification:
  environment: production
  exposure: public
  criticality: high
review:
  last_reviewed: "2026-11-28"
  next_review: "2026-12-28"
```

These values are examples only. Do not store secrets, tokens, credentials, or user data in records. If a source unexpectedly returns sensitive data, store only minimal evidence per security procedures.

## 7. Prioritizing findings for remediation

Not every new subdomain is a security issue. Evaluate by function, exposure, data, privileges, and ownership status.

| Finding | Why it needs attention | Initial handling direction |
|---|---|---|
| Unexpected public admin interface | May create a privileged entry point | Verify owner, exposure, MFA, and privileges; restrict access if public access is unnecessary |
| Uninventoried production API | May lack controls or monitoring | Link service, verify authn/authz, data, and owner |
| Staging/dev subdomain with real data | Environment may have lower protections | Verify data, secrets, and connection paths to production |
| CNAME pointing to non-existent service | May be dangling DNS | Owner verifies and fixes or deletes record per process |
| Hostname without an owner | Unclear who is responsible during incidents | Mark pending-owner and assign a verification contact |
| Legacy hostname with lingering DNS or cert | May create an unmanaged endpoint | Verify dependencies and retirement plan |
| New subdomain appearing outside process | May be an unrecorded change | Reconcile audit logs, IaC, pipelines, and owner |

Assign high priority when a hostname is publicly reachable, provides administrative functions, or processes critical data while lacking an owner or proper authentication controls. Document evidence and finding certainty to avoid confusing indicators with confirmed vulnerabilities.

## 8. Tracking changes and automation

The subdomain inventory should be updated both event-driven and periodically. Changes to observe include:

- Additions, modifications, or deletions of A, AAAA, CNAME, MX, NS, TXT, and SRV records.
- Changes to zone nameservers or delegation.
- Newly appearing or expiring certificates.
- Hostnames added in CDNs, load balancers, API gateways, or ingress.
- Changes to owner, environment, or service status.
- CNAME target changes or targets no longer confirmed.
- New hostnames appearing in passive sources but absent from the catalog.

Collection of DNS zones, CT, cloud inventory, and service catalogs can be automated, followed by normalization and comparison against prior runs. Automation should generate contextualized verification requests or alerts; do not automatically delete records simply because a single query fails to answer.

Metrics helping evaluate quality:

- Percentage of in-scope subdomains with confirmed owners.
- Percentage of hostnames linked to the service catalog.
- Number of new unverified subdomains per cycle.
- Number of CNAME records whose targets can no longer be confirmed.
- Time from detecting a new hostname to owner confirmation.
- Number of legacy or unneeded endpoints remediated.
- Percentage of zones and DNS sources collected successfully.

Metrics require clear scope and denominators. If a zone or DNS provider is missing, coverage may be overestimated compared to reality.

## 9. Controlled subdomain discovery checklist

- [ ] Root domains, zones, and authorized domains for testing are confirmed.
- [ ] Exclusions and handling of third-party domains are clearly documented.
- [ ] Internal DNS, CT, historical data, and public sources are recorded.
- [ ] Results are normalized, deduplicated, and stored with source and observation timestamp.
- [ ] Current DNS is verified with appropriate record types.
- [ ] A, AAAA, CNAME, NS, MX, TXT, and SRV are reviewed as needed.
- [ ] Wildcard DNS is identified to reduce false positives.
- [ ] CNAMEs are reconciled with target resources and owners.
- [ ] Subdomains with unverified ownership are marked and testing is not expanded.
- [ ] Active operations have approval, rate limits, and time windows.
- [ ] Third-party resources out of scope are neither tested nor registered.
- [ ] Hostnames are linked to services, resources, data, and owners.
- [ ] Findings include evidence, certainty level, and assignee.
- [ ] Catalog is updated alongside DNS, certificate, and deployment changes.

## Conclusion

Subdomain discovery helps uncover hostnames that may represent websites, APIs, administrative interfaces, test environments, and integrated services. A reliable process requires defining scope first, combining internal and passive sources, verifying current DNS, reconciling owners, and distinguishing active hostnames from historical data. When active querying is required, it must stay within approved scope. Storing evidence, handling wildcards and CNAMEs, prioritizing findings by exposure and criticality, and tracking changes help organizations maintain an accurate domain surface and reduce risk from forgotten endpoints.
