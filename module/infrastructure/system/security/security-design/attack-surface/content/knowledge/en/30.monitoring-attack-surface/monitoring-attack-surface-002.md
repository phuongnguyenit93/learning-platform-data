# DNS change monitoring

## Learning objectives

After this lesson, you will be able to:

- Explain why DNS changes can alter the attack surface and traffic paths.
- Inventory zones, registrars, nameservers, delegations, records, and domain owners within the organization's scope.
- Distinguish legitimate DNS changes, unexpected changes, stale records, and indicators of domain takeover.
- Design change monitoring for A/AAAA, CNAME, MX, NS, TXT, SRV, CAA, DNSSEC, and TTL.
- Combine provider audit logs, DNS queries, passive DNS, and certificate data to verify changes.
- Build alerting, investigation, recovery, and continuous testing workflows.

## 1. What is DNS change monitoring?

DNS (Domain Name System) maps domain names and service names to addresses or routing information. Applications, users, email systems, API gateways, load balancers, and cloud services rely on DNS to locate endpoints. A DNS change can divert traffic to another server, expose a new endpoint, disrupt services, or cause a domain to point to an uncontrolled resource.

**DNS change monitoring** is the process of recording, comparing, and verifying changes in the DNS system and domain management components. Scope includes registrars, nameservers, zone delegations, DNS records, DNSSEC, TTLs, dynamic updates, and DNS provider configurations.

Monitoring needs to answer:

- Who or which system changed the domain, zone, record, or nameserver?
- Which changes were approved, and which were unplanned?
- Which endpoint does the domain currently point to, who owns that endpoint, and is it still active?
- Does an old record create a subdomain takeover opportunity or expose a service?
- Which websites, APIs, email flows, authentication, certificates, or data flows are affected by the change?
- Can the previous state be restored and propagation verified across resolvers?

In the SECURITY_SECURITY_DESIGN_ATTACK_SURFACE module, DNS is part of the asset and entry-point inventory. DNS changes can introduce new public endpoints, route traffic through different infrastructure, break trust boundaries, or open paths to unmanaged services. Therefore, DNS must be tracked as a security configuration with history and ownership.

## 2. Why do DNS changes affect the attack surface?

DNS does not directly authenticate users or authorize applications, but it controls how clients reach services. When a record or delegation changes, clients may connect to a different endpoint without changing URLs or application configuration.

Common risks:

- **Traffic redirection:** A/AAAA or CNAME changes cause clients to connect to an unexpected address.
- **Subdomain takeover:** A CNAME points to an external service that has been deleted or unlinked; someone else can re-register the target resource and control the subdomain.
- **Domain/zone takeover:** Nameservers, registrar settings, or delegations are altered without authorization, enabling control over multiple records.
- **Email routing abuse:** MX, SPF, DKIM, or DMARC changes disrupt mail delivery or facilitate email spoofing.
- **Certificate issuance risk:** DNS validation records or zone management permissions are abused to prove domain control.
- **Service exposure:** New records publish hostnames or endpoints that have not undergone security review.
- **Availability impact:** Deleted records, TTL changes, or misconfigured delegations prevent services from resolving.
- **Trust boundary change:** Internal services are pointed through proxies, CDNs, vendors, or external endpoints without review.

DNS change monitoring also helps detect accidental changes caused by automation, operator error, or migrations. Not every unusual change is an attack; cross-check change requests, owners, timestamps, and provider evidence.

## 3. Inventorying domains and DNS structure

Before monitoring, identify all domains and where they are managed:

- Which registrar holds each domain, who the registrant/contact is, and renewal dates.
- Currently delegated authoritative nameservers and the DNS provider managing each zone.
- Internal zones, public zones, split-horizon DNS, and private DNS namespaces.
- Subdomains, wildcard records, delegated subzones, and vendor-managed sub-domains.
- Domains used for websites, APIs, email, SSO, VPN, admin, monitoring, staging, and development.
- Certificates, DNS validation, ACME challenges, and services depending on records.
- Accounts, API tokens, automation identities, and permissions to edit DNS.

### Record types to monitor

| Record | Function | Risk on unexpected change |
|---|---|---|
| A | Maps a hostname to IPv4. | Redirects traffic to an uncontrolled IP or new endpoint. |
| AAAA | Maps a hostname to IPv6. | Opens access over IPv6 even when IPv4 is protected. |
| CNAME | Alias pointing to another hostname. | Dangling CNAME or redirection to a different vendor/endpoint. |
| MX | Specifies mail exchangers. | Redirects email flows or disrupts mail delivery. |
| NS | Specifies authoritative nameservers or delegation. | Alters control over a zone or subzone. |
| TXT | Holds verification data and policies such as SPF, DKIM, DMARC. | Alters domain verification, mail policy, or SaaS integrations. |
| SRV | Advertises services and ports to clients. | Exposes service endpoints or directs clients to another host. |
| CAA | Restricts which CAs may issue certificates. | Expands or restricts certificate issuance authority. |
| PTR | Reverse DNS. | Corrupts address-to-name mapping, affecting checks and operations. |
| DS/DNSKEY | Links and verifies DNSSEC. | Breaks the DNSSEC trust chain or permits unauthenticated data changes. |

Not all records carry the same criticality. Prioritize authentication domains, APIs, admin portals, email, payments, customer portals, domains used for certificates, and domains handling sensitive data.

## 4. Monitoring data sources

### 4.1 Registrar and DNS provider audit logs

These are typically the best sources for knowing who changed a zone, record, nameserver, DNSSEC, account, API token, or access permissions. Collect actor, timestamp, source IP if available, operation, resource, before/after values, request ID, and result. Enable auditing across console, API, and automation actions.

### 4.2 DNS zone exports and API snapshots

Store periodic or event-driven snapshots to compare zone state. Normalize record name, type, value, TTL, routing policy, health checks, and metadata. Snapshots help detect changes but do not always indicate who performed them; combine them with audit events.

### 4.3 DNS query and resolver telemetry

Resolver logs show which clients queried which names and the resolution results. This data is useful for determining whether records are still in use, spotting new names, or detecting anomalous queries. However, query logs do not replace configuration change audits and may not cover external resolvers or clients using private caches.

### 4.4 Passive DNS and external observation data

Passive DNS can reveal resolution history observed from external sources. It helps detect IP or CNAME changes, but may be delayed, incomplete, and non-authoritative. Use it as a supplementary signal, not as the sole proof of current state.

### 4.5 Certificate Transparency and certificate inventory

Certificate Transparency logs can detect newly issued certificates for a domain or subdomain. Combine with DNS change monitoring to identify new hostnames, exposed test domains, or changes during certificate issuance. A new certificate alone does not prove an unauthorized DNS change; verify owner, CA, validation method, and change request.

## 5. Establishing baselines and classifying changes

A DNS baseline is the desired state confirmed by the owner, including records, nameservers, DNSSEC, TTLs, routing policies, and administrative permissions. Each domain/zone needs a technical owner, business owner, purpose, criticality, and management source.

Change classification:

- **Approved:** has a valid change request, owner, and deployment window.
- **Expected automation:** performed by a registered pipeline or controller according to policy.
- **Unplanned:** unscheduled change that may be legitimate operational work; requires verification.
- **Unauthorized/suspicious:** actor, source, value, or scope is inappropriate; requires immediate investigation.
- **Stale/deprecated:** record has no owner or the target has been removed.
- **Failed/inconsistent:** partial change, inconsistent propagation, or DNSSEC validation failure.

Baselines must retain change history. Do not overwrite old snapshots because they serve as evidence for recovery and investigation.

## 6. DNS change monitoring workflow

1. **Scope inventory:** list domains, zones, registrars, nameservers, owners, and providers.
2. **Baseline collection:** capture zone snapshots, DNSSEC state, TTLs, delegations, account policies, and API permissions.
3. **Audit integration:** ingest events from registrars, DNS providers, IAM, and change management systems.
4. **Event normalization:** convert record name, type, value, actor, time, and resource ID into a unified schema.
5. **Before/after diffing:** identify added, modified, or deleted records, TTL changes, routing changes, or delegation changes.
6. **Context evaluation:** cross-check change requests, owners, automation identities, environments, and criticality.
7. **Impact analysis:** identify affected hostnames, services, certificates, email flows, APIs, and data flows.
8. **Alerting:** prioritize changes to nameservers, registrars, DNSSEC, admin/auth/API records, and records pointing to unverified resources.
9. **Propagation verification:** check authoritative servers and representative recursive resolvers; record TTL and observation times.
10. **Closure or investigation:** update status, retain evidence, restore if needed, and update the baseline after legitimate changes.

```mermaid
flowchart TD
    A[Registrar / DNS provider / DNSSEC event] --> B[Normalize event]
    B --> C[Compare against baseline]
    C --> D{Valid change request or automation?}
    D -- Yes --> E[Verify owner and impact]
    D -- No --> F[Classify anomaly]
    F --> G[Investigate and contain]
    E --> H[Check propagation and services]
    G --> H
    H --> I[Retain evidence and update baseline]
```

## 7. Detecting dangerous DNS changes

### 7.1 Registrar or nameserver changes

These are high-impact changes because they can transfer control over a domain or an entire zone. Alert when registrant, account owner, recovery email, MFA, registrar lock, nameservers, or delegation change. Verify via an independent channel and domain approval process.

### 7.2 A/AAAA/CNAME changes

Compare old and new IPs/targets against the asset inventory. A new address may belong to a valid load balancer or vendor, or it may be an unmanaged endpoint. Check ownership, TLS certificate, service response, routing, and change tickets.

### 7.3 Dangling CNAMEs and subdomain takeover

A dangling CNAME occurs when a record still points to an external service whose target resource has been deleted, unlinked, or is no longer controlled by the organization. If the provider allows others to re-register a resource with the same name, an attacker can control content served under the organization's subdomain.

Verification workflow:

1. List CNAMEs and targets per zone.
2. Cross-check targets against service/vendor inventories and contracts.
3. Verify the target resource still exists and belongs to the organization's account or an authorized vendor.
4. Check DNS state, TLS, and service responses within authorized scope.
5. If the target is no longer controlled, remove the record or restore the resource via the change process.
6. Monitor subdomains without owners or traffic that remain published.

Do not attempt to claim or register third-party resources to prove takeover on live systems without specific authorization and a dedicated test plan. Verification can rely on provider status, contracts, account ownership, and test environments.

### 7.4 MX, SPF, DKIM, and DMARC changes

MX determines the mail exchanger. TXT records may contain SPF, DKIM selectors, or DMARC policies. Incorrect changes can redirect email to another server, break authentication, or weaken anti-spoofing policies. Monitor both records and policy semantics; avoid alerting solely on raw string differences if ordering or formatting can legitimately change.

### 7.5 CAA and DNS validation changes

CAA restricts which CAs are authorized to issue certificates for a domain. CAA changes can widen or block CAs. DNS TXT records used for ACME or vendor verification may be added/removed cyclically; identify the automation identity and expiry. Validation records remaining longer than needed create governance risk and clutter the inventory.

### 7.6 DNSSEC changes

DNSSEC uses digital signatures to authenticate DNS data. Monitor DNSKEY, DS, algorithms, key tags, zone signing status, rollovers, and signature validity windows. A DS mismatch at the parent relative to the child's DNSKEY can cause validating resolvers to return SERVFAIL. Deleting or rotating keys out of order can break resolution.

DNSSEC protects the authenticity of DNS data along the trust chain; it does not guarantee that a record points to a secure application or that the domain administrator has not been compromised. Registrar and zone permissions still require protection.

## 8. TTL, caching, and propagation

TTL (time to live) determines how long resolvers may cache a record. When a record changes, resolvers may continue returning the old value until the cache expires. Some providers also have custom routing policies, health checks, or propagation delays.

When investigating:

- Record TTL before and after the change.
- Determine when the change occurred at the authoritative provider.
- Query authoritative nameservers and representative recursive resolvers.
- Distinguish propagation delay from unauthorized changes or split-horizon configurations.
- Do not conclude a change is globally effective from a single resolver.
- For migrations, lower TTL in advance according to plan and restore an appropriate TTL afterward.

Low TTLs help changes propagate faster but increase query volume and can affect performance. High TTLs reduce resolver load but prolong transition or recovery times. Choose TTLs based on purpose and operational capability.

## 9. Analyzing impact on the attack surface

Each change must be linked to related assets and flows:

| DNS change | Assets/flows to check | Potential impact |
|---|---|---|
| A/AAAA IP change | Load balancer, host, firewall, certificate, API. | Traffic sent to a new endpoint or public exposure. |
| CNAME target change | Vendor service, CDN, SaaS, storage website. | Trust boundary change or takeover risk. |
| NS/delegation change | Domain, subdomain, DNS provider, and registrar. | Loss of zone or full-domain control. |
| MX/TXT change | Mail gateway, SPF/DKIM/DMARC, email vendor. | Mail routing change or spoofing risk. |
| CAA change | Certificate authority and TLS certificate lifecycle. | Expansion of CAs permitted to issue certificates. |
| DS/DNSKEY change | DNSSEC chain and recursive resolvers. | Resolution failure or degraded DNS authentication. |
| TTL change | Resolver cache, failover, and migration. | Prolonged exposure or availability change. |

For example, an `api` subdomain changes its CNAME from an organization-managed load balancer to a SaaS target. You need to verify contract, account ownership, TLS, data processing, authentication, logging, and target management permissions. Simply checking that the new record resolves successfully is not enough.

## 10. Practical example: handling an unexpected CNAME change

A DNS monitoring system detects that `portal.example.test` changed its CNAME from `portal-prod.vendor.example` to `portal-new.vendor.example` outside the change window.

Investigation workflow:

1. Pull the audit event from the DNS provider: actor, source, timestamp, before/after values, and request ID.
2. Check whether the registrar/zone account had recent owner, token, or MFA changes.
3. Cross-check change requests and the portal owner.
4. Verify the new target belongs to an approved vendor and the organization's account.
5. Check the portal's certificate, endpoint, authentication, and data flow.
6. If unapproved, follow containment procedures to restore the verified record, revoke suspected tokens/credentials, and preserve audit evidence.
7. Check authoritative servers and resolvers after restoration; note propagation delays.
8. Review other changes in the zone and management accounts during the same timeframe.

```mermaid
flowchart TD
    A[CNAME change alert] --> B[Check actor and before/after]
    B --> C{Approved change?}
    C -- Yes --> D[Verify target, owner, and certificate]
    C -- No --> E[Check account/credentials and zone]
    E --> F[Contain and restore verified record]
    D --> G[Check propagation and services]
    F --> G
    G --> H[Preserve audit evidence and update baseline]
```

Do not automatically revert every change lacking a ticket because some legitimate automation may not create traditional change requests. Use an allowlist with owner, identity, scope, and expiry; all remaining changes require verification.

## 11. Alerting and prioritization

Priority levels should be based on blast radius and degree of control:

- **Critical:** registrar/account takeover, unauthorized nameserver/delegation changes, unexplained DNSSEC changes for critical domains, auth/admin/payment records pointing to unverified endpoints.
- **High:** unplanned A/AAAA/CNAME changes on critical services, dangling CNAMEs with takeover potential, abnormal MX or mail policy changes.
- **Medium:** TTL, CAA, TXT, or SRV changes without a clear owner where impact is undetermined.
- **Low/informational:** approved legitimate changes, test records in a separate scope, or metadata changes not affecting flows.

Adjust according to domain criticality, exposure level, data, identity, and time to detection. A TXT change can be very important if it relates to domain ownership verification or mail authentication.

## 12. DNS incident response workflow

1. **Validate the alert:** check event source, timestamp, zone, record, and before/after diff.
2. **Assess control:** check registrar, DNS provider, identity, API tokens, MFA, and account recovery settings.
3. **Assess impact:** identify affected services, users, email, certificates, APIs, and data.
4. **Containment:** revoke tokens, lock sessions, restrict permissions, or restore records via verified change procedures.
5. **Check propagation:** verify authoritative DNS, recursive resolvers, and TTL/cache state.
6. **Related review:** check other domains/zones, new certificates, new endpoints, and concurrent identity changes.
7. **Recovery:** confirm services, TLS, mail, authentication, and logging operate properly.
8. **Post-incident review:** preserve evidence, determine root cause, update allowlists, baselines, and approval processes.

If registrar account compromise is suspected, use pre-registered independent contact channels and the registrar's recovery process. Do not rely on email addresses or phone numbers appearing in a suspicious notification for verification.

## 13. Testing DNS change monitoring

Test within a test zone or approved scope:

| Test case | Objective | Expected result |
|---|---|---|
| Record add/update/delete | Detect A/AAAA/CNAME/TXT changes. | Event includes actor, timestamp, and before/after. |
| Registrar/NS change | Detect domain or delegation changes. | High-priority alert requiring independent verification. |
| Unauthorized API token | Use a test identity outside the allowlist. | Operation is denied or triggers an immediate alert. |
| Dangling CNAME | Create an unmanaged test target. | Inventory flags target for verification; do not claim resource. |
| TTL change | Change TTL per test plan. | Diff records old/new values and evaluates propagation. |
| DNSSEC rollover | Perform rollover in test zone. | DS/DNSKEY chain valid, resolver validation succeeds. |
| Audit gap | Pause collector or audit stream. | Monitoring alerts on missing source and does not treat silence as no change. |
| Propagation | Modify record in test zone. | Verify authoritative and resolvers per TTL; record discrepancy window. |
| Approved automation | Allowlisted pipeline modifies record. | Event is recognized as expected and still audited. |

Do not test by hijacking domains, modifying production DNS, or registering third-party resources without specific authorization. Use test zones, organization-controlled domains, and simulated resources.

## 14. Metrics and continuous monitoring

Useful metrics:

- Percentage of domains/zones with audit logs and confirmed owners.
- Time from when a change occurs to when the event is received and alerted.
- Number of DNS changes without a change request or approved identity.
- Number of records pointing to targets without owners or verification.
- Number of dangling CNAMEs, stale records, and unowned subdomains.
- Number of changes to NS, registrar, DNSSEC, MX, CAA, and auth-related TXT records.
- DNSSEC validation success rate and delegation-related SERVFAIL count.
- Number of expiring allowlist exceptions and alert handling time.

Monitor for lost audit streams, expired API permissions, unsynchronized collectors, and unregistered zones. A system emitting no alerts may be missing data rather than seeing no DNS changes.

## 15. Common mistakes

| Mistake | Why it is dangerous | How to improve |
|---|---|---|
| Checking DNS records only periodically | Can miss short-lived changes or the actor. | Combine event audits with periodic snapshots. |
| Monitoring only A records | Misses NS, CNAME, MX, TXT, CAA, and DNSSEC. | Monitor all records and the related domain control plane. |
| Treating passive DNS as authoritative | Data may be delayed or incomplete. | Cross-check DNS providers and authoritative servers. |
| Not managing dangling CNAMEs | Subdomains can point to uncontrolled external resources. | Reconcile targets, owners, and provider states periodically. |
| Alerting on all TXT changes identically | Creates noise and misses SPF/DKIM/DMARC or domain validation changes. | Parse record content, owner, and purpose. |
| Not recording TTL and propagation | Misinterprets cache delay as a different change. | Record TTL, authoritative state, and resolver observations. |
| Ignoring registrar accounts | Attackers can change nameservers or recovery settings. | Protect registrars with MFA, locks, and account audits. |
| Disabling alerts when automation runs | Compromised automation credentials can change DNS undetected. | Allowlist by identity/scope/expiry while still auditing and diffing. |

## 16. DNS change monitoring checklist

- [ ] Domains, registrars, zones, nameservers, owners, and DNS providers are inventoried.
- [ ] Baselines for records, TTLs, routing policies, delegations, and DNSSEC are stored with history.
- [ ] Registrar/provider audit logs and API permissions are monitored.
- [ ] A/AAAA/CNAME/MX/NS/TXT/SRV/CAA/PTR and DS/DNSKEY are tracked appropriately.
- [ ] Changes include actor, timestamp, before/after values, and request ID.
- [ ] Automation allowlists have owners, scopes, and expiries; all changes remain audited.
- [ ] Dangling CNAMEs, stale records, and unowned subdomains are reviewed.
- [ ] Mail, certificate validation, and DNSSEC changes have dedicated checks.
- [ ] TTL and propagation are recorded during investigations or migrations.
- [ ] Alerts are linked to related services, assets, identities, and data flows.
- [ ] Containment/restore procedures and independent registrar contacts are ready.
- [ ] Event detection, audit gaps, DNSSEC rollover, and propagation are tested in a test zone.

## 17. Self-check

**Scenario 1:** A CNAME points to a SaaS service no longer used by the application team. Should the record simply be deleted immediately?

**Suggested answer:** First verify owner, target, contract, and dependencies. If the target is no longer controlled or poses a takeover risk, handle it through the change/incident process, preserve evidence, and remove the record once no valid consumers remain.

**Scenario 2:** The DNS provider reports a nameserver change, but the website is still working normally. Can the alert be ignored?

**Suggested answer:** No. Caching and TTLs can keep some resolvers serving old data. Verify the registrar, actor, delegation, authoritative servers, DNSSEC, and account security; check propagation from multiple resolvers.

**Scenario 3:** A legitimate pipeline modifies a TXT record on every certificate issuance. Should TXT alerts be turned off?

**Suggested answer:** Do not disable them completely. Allowlist the automation identity and purpose, scoped to specific zones/records with an expiry; continue auditing, comparing values, and alerting when changes exceed scope.

**Applied exercise:** Select an organization-controlled domain. Inventory its registrar, nameservers, zones, and records; record owner, TTL, target, purpose, and dependent services. Create a baseline, identify high-priority changes, design alerts for NS, CNAME, MX, CAA, and DNSSEC, and test in a private zone. Document evidence, propagation, recovery procedures, and tracking metrics.

## Conclusion

DNS change monitoring detects when the way systems publish and route services changes. Monitor registrars, delegations, records, DNSSEC, and administrative permissions together; correlate changes against owners, automation, and baselines; and inspect targets alongside impacts on services and trust boundaries. Audit events, snapshots, resolver telemetry, and response workflows complement one another to catch unauthorized changes, dangling records, and misconfigurations before they become attack paths or availability incidents.
