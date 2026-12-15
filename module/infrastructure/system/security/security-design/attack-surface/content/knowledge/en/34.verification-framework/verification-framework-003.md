# Domain and subdomain review

## Learning objectives

After completing this lesson, you can:

- Explain the role of domains and subdomains in an organization's attack surface.
- Define the scope of domains owned, managed, or authorized for use.
- Combine DNS, registrar, Certificate Transparency, cloud inventory, service catalog, and operational data to discover hostnames.
- Analyze A, AAAA, CNAME, NS, MX, TXT, CAA, and DNSSEC records in an exposure context.
- Distinguish active, unused, unverified, third-party-managed, and out-of-scope subdomains.
- Detect risks of dangling DNS, subdomain takeover, shadow domains, and unintended public configurations.
- Build a domain/subdomain inventory with owner, purpose, evidence, status, and change history.
- Propose safe remediation and track changes across the domain lifecycle.

## 1. Domains and subdomains in the attack surface

A domain is an identifier in the DNS system used to route users and systems to websites, APIs, email, cloud services, or other resources. A subdomain is a name beneath another domain, such as api.example.test or admin.example.test. An organization may manage many domains, zones, and hundreds or thousands of subdomains serving products, environments, partners, and operations.

Domains and subdomains are often the first discovery point when assessing an external attack surface. A hostname may expose web applications, APIs, administrative interfaces, VPNs, support systems, staging environments, testing services, or vendor-hosted resources. A domain name no longer in use may still point to an external service that was deleted, creating dangling DNS and subdomain takeover risks.

**Domain and subdomain review** is the process of inventorying and verifying ownership, purpose, status, DNS configuration, exposure, owner, and dependencies of domains and associated hostnames. Review helps answer:

- Who owns or manages the domain within the organization?
- Which subdomains exist and which services are exposed?
- Which hostnames are reachable from the Internet, partners, or internal networks?
- Do DNS records still point to controlled resources?
- Are there testing, legacy, shadow IT, or ownerless subdomains?
- Have any domains or records been modified outside the change process?
- How can hostnames be removed, restricted, or transitioned without disrupting legitimate services?

Within the SECURITY_SECURITY_DESIGN_ATTACK_SURFACE module, the domain inventory must connect to the asset inventory, entry points, data flows, trust boundaries, and attack paths. A domain name is only part of an asset; knowing the target endpoint, owner, service, and associated data is required to assess real risk.

## 2. Scope and domain management authority

Before discovering or testing, establish boundaries of ownership and usage authority. A hostname pointing to organizational infrastructure does not automatically prove the organization has authority to test that entire resource. Conversely, a vendor-operated subdomain may still be a critical dependency that must be recorded in the inventory.

### 2.1 Domain classification

- **Owned domain:** domain registered and controlled by the organization at a registrar.
- **Managed zone:** DNS zone in which the organization has administrative authority over records and delegation.
- **Delegated subdomain:** subdomain delegated to another team or system for management.
- **Vendor-managed hostname:** hostname or target managed by a vendor under contract.
- **Partner domain:** domain belonging to a partner but linked or integrated with the organization.
- **Observed domain:** name discovered via certificates, DNS, redirects, documentation, or traffic whose ownership is not yet confirmed.
- **Out-of-scope domain:** domain outside current management authority or testing authorization.

### 2.2 Evidence of ownership and management

Cross-check:

- Registrar account, registrant organization, and renewal records.
- DNS provider account and zone ownership.
- Authoritative nameservers and delegation at the parent zone.
- Vendor contracts, partner agreements, or authorization documents.
- Service catalog, owner records, and change management.
- Cloud account, project, or tenant owning the target resource.

WHOIS/RDAP, DNS records, and certificates are useful reference sources but do not always prove the current controlling entity. Registration data may be masked via privacy services; DNS may point to shared infrastructure; certificates may be issued to a tenant on a vendor platform. Record confidence levels and evidence sources clearly.

### 2.3 Scope rules

1. Perform active queries or checks only on approved domains.
2. Observed domains without confirmed ownership must be logged for owner verification.
3. Do not scan vendor IPs or services merely because an organizational domain points to them.
4. Do not register, claim, or seize third-party cloud resources to prove takeover without explicit authorization.
5. If deep checks are needed, specify exact hosts, IPs, methods, windows, and request limits.

## 3. Domain and subdomain discovery sources

No single source guarantees completeness. Combine authoritative data, internal sources, and external observational sources.

### 3.1 Registrar and DNS provider

Domain lists in registrars and zones in DNS providers form the foundation for identifying managed domains. Collect domains, zones, nameservers, owners, renewal dates, DNSSEC states, accounts, API permissions, and audit logs. Check secondary domains, marketing domains, legacy domains, and zones delegated to other teams.

### 3.2 DNS records and zone exports

Zone exports or DNS APIs can list current records: A, AAAA, CNAME, NS, MX, TXT, CAA, SRV, PTR, and DNSSEC-related records. Record timestamps, providers, and zones. A record present in a zone does not prove the target is active or has a valid owner.

### 3.3 Certificate Transparency

Certificate Transparency (CT) logs can reveal hostnames appearing in issued certificates. This is a useful discovery source for spotting new subdomains, test hosts, or names absent from the service catalog.

CT logs have limitations:

- They only record hostnames appearing in logged certificates.
- They do not prove the hostname is currently active or belongs to production.
- Wildcard certificates can obscure specific names.
- A hostname may have a certificate issued for a tenant or vendor-managed service.

Use CT as a candidate source, then verify against DNS, owners, and the service catalog.

### 3.4 Cloud and deployment platforms

Load balancers, API gateways, CDNs, object storage websites, ingresses, Kubernetes Services, serverless endpoints, and managed applications can generate hostnames automatically. Cross-reference cloud resource inventories, deployment manifests, IaC, and provider configurations against DNS zones.

### 3.5 Source code, CI/CD, and documentation

Repositories, configurations, deployment manifests, release notes, API specifications, and integration docs may contain hostnames, callback URLs, redirect URIs, or environment endpoints. Only inspect authorized repositories and documentation; never record secrets or tokens in the domain inventory.

### 3.6 Telemetry and operational data

Access logs, DNS resolver logs, WAFs, proxies, service meshes, and tracing can identify hostnames actually in use. Logs reflect an observation window; a hostname absent from logs is not necessarily retired because it may be invoked on a schedule or in rare scenarios.

### 3.7 Passive DNS and external observational sources

Passive DNS can provide historical records observed from multiple resolvers. Data helps identify changing IPs or targets, though it may be delayed, incomplete, and non-authoritative. Use as a supplemental signal, not sole proof of current state.

## 4. Discovery and verification workflow

1. **Define scope:** list domains, zones, registrars, providers, and exclusions.
2. **Collect internal sources:** gather zones, registrars, cloud inventory, service catalog, and owner records.
3. **Collect supplemental sources:** cross-check CT, passive DNS, certificate inventory, and authorized documentation.
4. **Normalize hostnames:** normalize to lowercase, trailing dots, IDN/punycode, and wildcards.
5. **Correlate records:** link hostnames with DNS records, certificates, cloud resources, services, and owners.
6. **Verify ownership:** distinguish owned, delegated, vendor-managed, partner, and observed.
7. **Verify status:** inspect DNS responses, target ownership, runtime evidence, and consumers.
8. **Assess exposure:** classify as public, partner, internal, management, or private-only.
9. **Assess risk:** prioritize dangling records, unknown owners, admin exposure, and uncontrolled targets.
10. **Record evidence:** save source, timestamp, record value, owner, confidence, and decision.
11. **Remediate and track:** remove or fix records per change process; re-verify after changes.
12. **Reconcile periodically:** update the inventory across domain lifecycle and infrastructure changes.

~~~mermaid
flowchart TD
    A[Registrar / DNS / Cloud / CT / Catalog] --> B[Normalize hostnames]
    B --> C[Correlate DNS records and targets]
    C --> D[Verify ownership and owner]
    D --> E{Target still controlled?}
    E -- Yes --> F[Assess exposure and service]
    E -- Unclear --> G[Mark unknown and verify]
    E -- No --> H[Assess dangling record / takeover risk]
    F --> I[Inventory with evidence]
    G --> I
    H --> I
    I --> J[Remediation and continuous review]
~~~

## 5. Analyzing key DNS records

| Record | Function | Review points |
|---|---|---|
| A | Maps hostname to IPv4. | Does the IP belong to the organization or an approved provider? |
| AAAA | Maps hostname to IPv6. | Is IPv6 protected and monitored equivalently to IPv4? |
| CNAME | Alias pointing to another hostname. | Does the target still exist and remain controlled? |
| NS | Authoritative nameserver or delegation. | Who controls the child zone and modification rights? |
| MX | Mail exchanger. | Does mail flow match the intended provider and policy? |
| TXT | Domain verification, SPF, DKIM, DMARC, and service config. | Are there stale records, unneeded verification permissions, or weak policies? |
| CAA | Restricts CAs permitted to issue certificates. | Is the CA list appropriate and reviewed? |
| SRV | Publishes service host/port. | Should the service be public and does the target have the right owner? |
| PTR | Reverse DNS. | Does reverse mapping match intended purpose and asset? |
| DS/DNSKEY | Components of the DNSSEC chain. | Are delegation and key rollovers valid? |

Do not inspect only record names. Review values, TTLs, routing policies, health checks, providers, history, and relationships with services.

## 6. Normalizing and managing hostnames

A useful inventory needs consistent hostname representation:

- Store FQDNs in canonical lowercase form with a consistent rule for trailing dots.
- Handle IDNs by recording both display form and ASCII/punycode form when needed.
- Distinguish wildcard records such as *.example.test from specific hostnames.
- Do not automatically expand wildcards into a list of unverified hostnames.
- Record aliases/CNAMEs separately and link to the canonical target.
- Record observation timestamp, TTL, and source to understand point-in-time state.
- Preserve history when a hostname changes target, owner, environment, or lifecycle.

### Avoiding erroneous merges

Two hostnames may point to the same IP yet serve two different applications. One hostname may resolve to multiple IPs due to load balancing or CDNs. One CNAME may point to a shared vendor target. Therefore, do not merge domains based solely on IP or similar names; verify certificates, routing, application owners, and provider mappings.

## 7. Classifying subdomains by purpose

Common categories:

- **Production:** websites, APIs, customer portals, authentication, payments, and core services.
- **Staging/UAT:** pre-production testing environments.
- **Development:** development and integration environments.
- **Admin/management:** consoles, control planes, support, and operations.
- **Monitoring/observability:** metrics, tracing, dashboards, health, and alert endpoints.
- **Mail:** MX, SPF, DKIM, DMARC, and mail gateways.
- **Integration:** webhooks, callbacks, SSO, partners, and vendors.
- **Static/content:** CDN, static assets, media, and downloads.
- **Legacy/temporary:** old endpoints, migrations, campaigns, and temporary resources.

A hostname suggests purpose but does not prove environment. A subdomain containing dev or test may still hold real data, secrets, or production permissions. Verify via deployment, owner, and configuration.

## 8. Assessing domain and subdomain exposure

Classify by reachability:

- **Public:** reachable from the Internet via public DNS and network paths.
- **Partner:** restricted to partner connectivity or partner identity.
- **Internal:** reachable only from authorized internal networks or workloads.
- **Management:** reserved for administration, operations, or control plane.
- **Private-only:** resolves only within private DNS or private networks.
- **Unknown:** access path or control scope undetermined.

To verify, cross-reference:

1. Public and private DNS zones.
2. A/AAAA/CNAME records and targets.
3. Public IPs, CDNs, load balancers, ingresses, and gateways.
4. Firewalls, security groups, routes, and IPv6 policies.
5. Authentication, authorization, and TLS.
6. Access logs and service owners.

A publicly resolving domain does not guarantee the service is reachable; conversely, a private hostname may be reachable via VPN, peering, or partner networks. Distinguish DNS visibility from network reachability.

## 9. Dangling DNS and subdomain takeover

### 9.1 What is dangling DNS?

Dangling DNS occurs when a record still points to a target hostname or resource that has been deleted, unlinked, or is no longer controlled by the organization. For example, a CNAME still points to an application on a SaaS platform after the target application or tenant has been removed.

A dangling record is not always exploitable for takeover. Exploitability depends on the provider, how resources are identified, target state, and whether another party can re-register that resource.

### 9.2 Conditions creating takeover risk

- An organizational subdomain still points to an external target.
- The target no longer exists or has been detached from the tenant.
- The provider permits others to register or claim the corresponding resource.
- Domain validation, routing, or certificate behavior allows content from the new target to be served under the organization's hostname.

If these conditions align, another party could control content delivered under the organization's subdomain, leading to phishing, brand impersonation, cookie/session risks depending on configuration, and erosion of trust.

### 9.3 Review workflow

1. List CNAME, ALIAS, and records pointing to external services.
2. Identify the provider and target resource.
3. Cross-check cloud accounts, tenants, service catalog, contracts, and owners.
4. Verify whether the target remains controlled by the organization or an authorized vendor.
5. Record evidence of target status, DNS response, and observation timestamp.
6. Assess re-registration feasibility per provider documentation or confirmation.
7. If no longer needed, remove the record or restore the resource per change process.
8. Re-verify authoritative DNS, resolvers, and certificates after the change.

Do not re-register, claim, or provision resources on a provider to attempt claiming a real subdomain without explicit authorization. Verification can use account ownership, provider status, official documentation, and organization-controlled test environments.

### 9.4 Remediation prioritization

Dangling CNAMEs on production domains, login portals, admin interfaces, customer portals, or hostnames with broad cookie scope require priority. Expired campaign records without sensitive data still require cleanup, though priority may differ if takeover conditions do not exist.

## 10. Shadow IT domains and ownerless hostnames

Shadow domains can emerge from marketing campaigns, pilot projects, development teams, vendors, independent domain purchases, or unmanaged migrations.

When discovering a hostname absent from the inventory:

1. Record discovery source and timestamp.
2. Check registrar, DNS provider, certificate, and target.
3. Verify whether the domain belongs to the organization, a vendor, or another party.
4. Locate the owner via repositories, deployments, service catalog, contracts, or operations teams.
5. Determine exposure, data, authentication, and dependencies.
6. Classify: legitimate, unknown owner, vendor-managed, temporary, legacy, out of scope, or suspicious.
7. Assign to an owner for verification and set a review deadline.
8. If significant exposure exists, handle under the appropriate change/incident process.

Do not label a hostname as rogue solely because it is absent from the CMDB. It may be a new asset not yet synchronized or legitimately vendor-managed. Verify ownership and purpose before containment.

## 11. Assessing the domain control plane

Risk lies not only in DNS records but also in domain management accounts:

- Registrar accounts and recovery methods.
- MFA, phishing-resistant authentication, and sessions.
- Registrar locks, transfer locks, and domain renewals.
- DNS provider roles, API tokens, and automation identities.
- Nameserver and delegation changes.
- DNSSEC signing keys, DS records, and rollovers.
- Audit logs, alerts, and recovery procedures.
- Owners, approvers, and emergency change procedures.

Permissions to alter nameservers or registrars can affect the entire domain. Restrict access via least privilege, enforce MFA, protect recovery channels, and alert on sensitive changes. API tokens for DNS automation must be scoped per zone and rotated per policy.

## 12. Certificates, DNSSEC, and email domains

### 12.1 Certificate inventory

Cross-reference hostnames with active certificates, SANs, wildcards, issuers, expiries, and owners. New certificates can signal new subdomains; expired or mismatched certificates can cause outages or weaken TLS protection.

Certificate Transparency helps detect public certificates, but does not prove an endpoint is active. Verify against the certificate inventory, deployments, and service owners.

### 12.2 DNSSEC

DNSSEC enables resolvers to verify the integrity and origin authenticity of DNS data through a chain of trust. Review DS, DNSKEY, signing state, rollovers, and validation status. DS-DNSKEY mismatches can cause validating resolvers to return SERVFAIL; improperly sequenced key rollovers can cause resolution failures.

DNSSEC does not replace protecting registrars, DNS providers, access controls, or target application security. A validly signed record can still point to an insecure endpoint.

### 12.3 Email security records

Check MX, SPF, DKIM, and DMARC according to domain purpose. Verify records remain aligned with mail providers, policy alignment, and owners. Old TXT records may retain verification permissions for services or weaken email policy.

Do not alter mail records without owner involvement and a send/receive test plan. An incorrect change can disrupt business email.

## 13. Case study: reviewing an enterprise's subdomains

### 13.1 Context

An enterprise has primary domain example.test, uses a centralized DNS provider, a CDN, and several SaaS services. Current inventory includes the website, API, and mail, but lacks a complete subdomain list. The security team is asked to verify public domains and ownerless hostnames.

Approved scope:

- Domain example.test and zones managed by the organization.
- Corporate DNS provider account.
- Cloud resources belonging to designated accounts.
- Internal certificate inventory and service catalog.
- Only metadata checks and lightweight reachability checks on confirmed in-scope hostnames.
- Vendor hostnames are recorded solely as dependencies; do not scan or claim provider resources.

### 13.2 Collection and reconciliation

The review team:

1. Exports domain lists from the registrar and zones from the DNS provider.
2. Collects A, AAAA, CNAME, NS, MX, TXT, CAA, and DNSSEC metadata.
3. Cross-references CT hostnames against the service catalog.
4. Maps cloud/CDN targets to the resource inventory.
5. Cross-references access logs and deployment manifests within the observation window.
6. Confirms owners, purposes, environments, and data classification.

### 13.3 Sample results

| Hostname | Record/target | Purpose | Status | Action |
|---|---|---|---|---|
| www.example.test | A/AAAA to CDN | Public website | Active, owner confirmed | Keep and monitor |
| api.example.test | CNAME to API gateway | Customer API | Active, public | Review auth, WAF, and API inventory |
| admin.example.test | A to public load balancer | Administration | Exposure needs verification | Verify source restriction and identity |
| staging.example.test | CNAME to staging platform | Testing | Active, data unconfirmed | Verify owner, data, and access policy |
| old-campaign.example.test | CNAME to legacy SaaS | Ended campaign | Target has no owner | Verify dangling record, remove per change |
| mail.example.test | MX/TXT | Email | Active | Keep, review SPF/DKIM/DMARC |
| unknown.example.test | A to cloud IP | Unknown | Unknown owner | Identify owner and verify exposure |

This is simulated data illustrating how to record an inventory, not findings from a real domain.

### 13.4 Remediation decisions

- www and api are retained in inventory, owner-confirmed, and placed on a review schedule.
- admin is prioritized for checking network paths, authentication, MFA, and logging.
- staging is confirmed by the owner to contain test data; source restrictions and removal of production secrets are needed.
- old-campaign is confirmed to have no consumers. The owner approves removing the CNAME, followed by verifying authoritative DNS and resolvers.
- unknown is assigned to the cloud team to identify the resource ID and owner before deciding to retain or decommission.

Do not bulk-delete records of unclear purpose. Every change must have an owner, dependency review, change record, and post-deployment verification.

## 14. Designing a domain/subdomain inventory schema

A record should contain these field groups:

| Group | Suggested fields |
|---|---|
| Identity | domain_id, fqdn, parent_domain, canonical_name |
| Ownership | registrar, registrant, zone_owner, technical_owner, business_owner |
| DNS | record_type, record_value, ttl, nameserver, dnssec_state |
| Target | target_hostname, provider, cloud_resource_id, target_owner |
| Exposure | public/private, network_zone, ipv4, ipv6, ingress |
| Application | service_id, application, environment, purpose |
| Data | data_classification, authentication, sensitive_function |
| Dependency | upstream, downstream, vendor, certificate, mail |
| Lifecycle | active, deprecated, temporary, unknown, removed |
| Evidence | source, observed_at, last_seen, request/change_id, confidence |
| Governance | approval, exception, review_date, expiry, remediation_owner |

Do not store API tokens, registrar passwords, private keys, or secrets in the inventory. Store references to credential management systems and access-controlled evidence repositories.

### Lifecycle statuses

- **Active:** owner-confirmed with evidence of the service being used.
- **Temporary:** clear purpose and explicit expiration date.
- **Deprecated:** scheduled for retirement, pending consumer verification.
- **Inactive candidate:** no activity observed within the data window.
- **Unknown:** unclear owner, purpose, or target ownership.
- **Removed:** record and dependencies removed, with post-change evidence.
- **Out of scope:** outside current management authority or review scope.

Preserve change history. Do not overwrite old records when targets change; history helps investigate takeovers, drift, or routing incidents.

## 15. Prioritizing domain/subdomain risk

Prioritize reviews based on multiple factors:

- Does the domain serve authentication, customer portal, payment, or admin roles?
- Does the hostname have public exposure or partner access?
- Does it process sensitive data or session cookies?
- Is the target a third-party resource and is it still controlled?
- Are there dangling CNAMEs, unclear delegations, or owner gaps?
- Do registrar/DNS accounts have MFA, locks, and auditing?
- Are DNSSEC and certificate lifecycles managed?
- Are there dependencies across multiple applications or tenants?
- Are changes approved and backed by evidence?

### Reference matrix

| Condition | Suggested priority | Handling direction |
|---|---|---|
| Unexplained registrar or NS change | Critical | Verify domain control and handle per incident process. |
| Dangling record with takeover potential on critical host | High | Verify target and remove/restore via emergency change. |
| Public admin or auth subdomain violating policy | High | Narrow exposure and verify identity controls. |
| Unknown public hostname with sensitive data or high privileges | High | Verify owner, service, and access path. |
| Public staging, test data, and no secrets | Medium | Restrict access, check drift, and confirm owner. |
| Expired temporary domain with no remaining records | Low/cleanup | Close lifecycle and preserve history. |

Adjust based on evidence, exploitability, and business impact. Do not use severity labels as a substitute for verifying targets and owners.

## 16. Remediation and post-change verification

Actions may include:

- Deleting unneeded records after owner confirms no consumers remain.
- Fixing incorrect targets or pointing to verified resources.
- Restoring vendor resources if still required and contractually active.
- Narrowing exposure via private DNS, firewalls, gateways, or source restrictions.
- Transferring zone management authority to controlled accounts.
- Protecting registrars with MFA, locks, least privilege, and auditing.
- Fixing DNSSEC, CAA, SPF, DKIM, or DMARC per change plan.
- Updating service catalog, owner, dependencies, and review dates.

After changes:

1. Re-read the authoritative zone and confirm records are accurate.
2. Check NS/delegation and DNSSEC validation when related changes occur.
3. Check representative resolvers, recording TTL and propagation delay.
4. Verify legitimate endpoints or services continue working.
5. Confirm the old target is no longer unintentionally exposed.
6. Update inventory and save change ID, approver, timestamp, and evidence.

Do not conclude global propagation is complete from a single resolver. Caching and TTLs can cause results to differ for a period of time.

## 17. Continuous change monitoring

Embed domain review into lifecycle processes:

- When registering or renewing domains.
- When creating zones, subdomains, delegations, or nameservers.
- When deploying applications, APIs, CDNs, load balancers, or SaaS.
- When issuing or revoking certificates.
- When changing registrars, DNS providers, API tokens, or owners.
- During migrations, vendor changes, or campaign conclusions.
- When decommissioning services or cloud resources.
- Periodically to find unknown owners, stale records, and dangling targets.

Combine event-based monitoring from registrar/DNS providers with periodic snapshots/reconciliation. Events detect changes early; reconciliation catches missed events or unsynchronized data sources.

### Monitoring metrics

- Domain coverage: percentage of in-scope domains with confirmed owner and registrar.
- Subdomain owner coverage: percentage of hostnames with technical/business owners.
- DNS freshness: percentage of records reconciled within the target timeframe.
- Unknown hostname rate: percentage of hostnames with unclear purpose or owner.
- Dangling record count: number of records whose target is no longer controlled.
- Public exposure review coverage: percentage of public hostnames verified.
- DNSSEC coverage: percentage of zones with DNSSEC applied and validation checked per policy.
- Expired exception count: number of expired exceptions or temporary domains.
- Change detection latency: time from change to alert generation.

Each metric must specify scope, denominator, source, and timestamp. Do not use collected hostname counts as proof that all organizational domains have been discovered.

## 18. Common mistakes

| Mistake | Why it is dangerous | How to improve |
|---|---|---|
| Using only CT logs to build inventory | Does not cover all hostnames and does not prove current state. | Combine registrar, DNS zones, cloud, and service catalog. |
| Treating every discovered hostname as organizational | May belong to a vendor, partner, or out-of-scope domain. | Verify ownership and management authority. |
| Checking only A records | Misses CNAME, AAAA, NS, MX, TXT, and DNSSEC. | Review all relevant record types. |
| Grouping hostnames by IP | CDNs and shared hosting share IPs across many services. | Use FQDN, routing, certificates, and owners. |
| Treating zero traffic as retired | Endpoints may run only on a schedule. | Verify owners, consumers, and observation windows. |
| Attempting to claim targets to prove takeover | May seize third-party resources. | Use provider evidence, account ownership, and authorized test environments. |
| Deleting unclear records immediately | May break services or integrations. | Verify owners/dependencies and follow the change process. |
| Neglecting registrar accounts | Attackers can alter nameservers or recovery settings. | Protect accounts, MFA, locks, auditing, and alerts. |
| Failing to preserve DNS history | Loses forensic evidence and makes change timing hard to trace. | Keep snapshots, timestamps, and provenance. |

## 19. Domain and subdomain review checklist

- [ ] Scope of domains, zones, registrars, providers, and out-of-scope items is defined.
- [ ] Ownership is verified via registrar, DNS provider, contracts, or owner records.
- [ ] DNS, CT, cloud, service catalog, and telemetry sources are reconciled.
- [ ] Hostnames are normalized, distinguishing wildcards, aliases, and canonical targets.
- [ ] A, AAAA, CNAME, NS, MX, TXT, CAA, SRV, and DNSSEC are reviewed as applicable.
- [ ] Each subdomain has purpose, environment, exposure, and owner.
- [ ] Vendor/partner hostnames are recorded as dependencies and testing scope is respected.
- [ ] Dangling records and uncontrolled targets are verified.
- [ ] Admin, auth, staging, and management hostnames are reviewed for exposure.
- [ ] Registrars, DNS providers, API tokens, MFA, locks, and auditing are protected.
- [ ] Certificates, DNSSEC, and email security records have owners and lifecycles.
- [ ] Unknown, temporary, and deprecated hostnames have resolution deadlines.
- [ ] DNS changes are approved, logged in history, and verified post-deployment.
- [ ] Inventory includes source, timestamp, confidence, and review date.

## 20. Self-check

**Scenario 1:** CT logs show a new subdomain, but the hostname is not in the service catalog. Can you conclude this is shadow IT?

**Suggested answer:** Not yet. CT only indicates the hostname appeared in a certificate. Cross-check DNS, registrar, cloud resources, vendors, deployments, and owners before classifying.

**Scenario 2:** A CNAME points to a retired SaaS service. Can you conclude subdomain takeover is guaranteed?

**Suggested answer:** No. This is a dangling record and takeover conditions must be evaluated per provider, tenant status, and re-registration capability. Do not claim real resources to test; verify via account/provider evidence and remove the record per change process.

**Scenario 3:** A hostname has had no requests in access logs for 90 days. Can you delete the record?

**Suggested answer:** Not yet. Verify observation window, scheduled jobs, partner consumers, owners, and dependencies. Mark as an inactive candidate until decommissioning is confirmed.

**Applied exercise:** Select an organization-managed domain in an authorized environment. Combine zone exports, registrar records, certificate inventory, and service catalog to compile a hostname list. For each subdomain, record record type/target, purpose, owner, environment, exposure, data/service dependency, lifecycle, evidence, and confidence. Select one CNAME with an external target to conduct an ownership review using metadata and provider documentation; propose a keep/restrict/remove decision along with a post-change verification plan. Do not scan or claim out-of-scope resources.

## Conclusion

Domain and subdomain review tells an organization which domains expose services, who controls them, and which assets they lead to. Combine registrar, DNS, certificates, cloud inventory, service catalog, and telemetry; verify ownership, targets, exposure, lifecycle, and dependencies; and pay particular attention to dangling records and domain administrative privileges. An inventory with evidence, history, and owners helps detect missed hostnames, shadow IT, misconfigurations, and takeover risks. Reviews must repeat alongside infrastructure changes and always abide by authorized scope.
