# External asset monitoring

External asset monitoring is the continuous activity of discovering, verifying, and tracking organizational assets that can be observed or accessed from outside the trust boundary. Assets may include domains, subdomains, DNS records, public IPs, certificates, web applications, APIs, cloud resources, storage endpoints, remote access gateways, SaaS tenants, repositories, vendor services, and systems operated by third parties on behalf of the organization.

The external attack surface changes rapidly when new domains, deployments, cloud services, certificates, integrations, acquisitions, vendors, or testing environments are exposed to the Internet. A forgotten asset may be absent from the CMDB, have no owner, use outdated configurations, or go unmonitored. Attackers can find the asset before operations teams do and exploit legacy endpoints, unmanaged subdomains, public storage, or exposed administrative services.

The goal is to build an external inventory with owners and verification sources, detect changes over time, classify exposure, determine risk, assign remediation, and verify remediation. Discovery and monitoring must remain within the scope owned by the organization or explicitly authorized; seeing a system on the Internet does not grant permission to actively test that system.

## 1. What is external asset monitoring?

External asset monitoring tracks assets accessible from the Internet or from external partner networks. It combines discovery, ownership validation, exposure assessment, change detection, risk triage, and remediation tracking.

A process needs to answer:

- What assets exist externally?
- Which organization, subsidiary, vendor, or third party does the asset belong to?
- Does the domain/IP/service have an owner and a business purpose?
- Which protocols, ports, applications, and data is the endpoint exposing?
- Have configurations, certificates, DNS, and cloud exposure changed?
- Is the new asset within the approved scope?
- Who handles the finding, and what is the deadline?
- How do we verify that the asset has been fixed or removed?

Monitoring is not just periodic port scanning. It needs to connect asset discovery with business ownership, change management, threat intelligence, vulnerability management, and incident response.

## 2. External assets and shadow IT

External assets can be created by many groups:

- Production infrastructure managed by the platform team.
- Marketing sites, microsites, and campaign landing pages.
- Developer sandboxes, staging, demo, and temporary environments.
- SaaS tenants, third-party integrations, and support portals.
- Cloud storage, databases, API gateways, and serverless endpoints.
- Legacy domains, legacy subdomains, and DNS records without an owner.
- Vendor-managed services or partner-facing portals.
- Public repositories, package registries, and artifact endpoints.

Shadow IT refers to assets or services deployed outside formal inventory/approval processes. Not every asset missing from the CMDB is malicious; owner, purpose, and authorization must be verified before making changes or removing it.

## 3. Scope, authorization, and rules of engagement

Before discovery, define:

- Permitted root domains, subdomains, IP ranges, cloud accounts, and tenants.
- Subsidiaries, brands, and legal entities in scope.
- Contracts or authorizations under which vendor/partner assets are checked.
- To what extent passive discovery and active validation are permitted.
- Permitted protocols, rates, time windows, and source networks.
- Prohibited actions such as authentication attempts, exploitation, data extraction, or denial-of-service.
- Contacts, stop conditions, and escalation procedures.

Distinguish passively observed assets from assets permitted for active probing. If ownership or authorization is unclear, record the asset as unverified and route it to an owner for confirmation; do not expand scope based on assumptions.

## 4. External asset layers

| Layer | Examples | Questions to monitor |
|---|---|---|
| Domain/DNS | Root domain, subdomain, zone, record | Who owns and manages DNS? |
| Network | Public IP, ASN, load balancer, firewall | Which services are listening? |
| Web/API | Website, API, admin portal, webhook | How are authentication and data exposure configured? |
| Cloud | Public bucket, VM, database, endpoint | Is public access intentional? |
| Certificate | TLS certificate, SAN, issuer | Are there new domains/assets or expiring certificates? |
| SaaS | Tenant, app integration, support portal | Who administers it and what scopes are granted? |
| Remote access | VPN, SSH gateway, RDP, bastion | Are MFA and source restrictions enabled? |
| Supply chain | Repo, registry, package, artifact | What are the public data and provenance? |
| Third party | Vendor portal, managed service | Who holds the trust, contract, and owner role? |

One domain can point to multiple cloud services; one public IP can host multiple hostnames. The inventory should represent relationships rather than treating each discovery result as an independent asset.

## 5. Asset identity, ownership, and attribution

Each asset needs a stable identifier or composite key to avoid duplication:

- Internal asset ID.
- Domain/hostname and DNS zone.
- IP/port/protocol or cloud resource ID.
- Certificate fingerprint and SAN.
- Cloud account/project/region.
- SaaS tenant ID or integration ID.
- Owner team, business owner, and technical contact.
- Environment, purpose, criticality, and data classification.

Attribution can rely on the CMDB, cloud account owner, DNS zone owner, certificate requests, repositories, deployment metadata, billing tags, or team confirmation. WHOIS, ASN, and DNS are only signals; they do not always prove ownership or operational responsibility.

## 6. Passive discovery and active validation

**Passive discovery** collects observable data without sending direct probes to target assets, such as certificate transparency, passive DNS, authorized public cloud metadata queries, and internal inventory sources.

**Active validation** sends requests or probes to in-scope assets to verify their current state, such as HTTP checks, TLS handshakes, or limited port scans.

| Method | Benefits | Limitations |
|---|---|---|
| Passive DNS | Detects hostnames and record changes | May be stale or incomplete |
| Certificate transparency | Finds domains/SANs appearing in certificates | Does not prove the endpoint is active |
| Cloud inventory API | Associates resources with accounts/owners | May miss SaaS or shadow IT |
| DNS zone export | Authoritative source for managed zones | Does not see external zones |
| HTTP/TLS validation | Verifies whether an endpoint is active | Requires scope and rate limits |
| Authorized port scan | Finds listeners and exposure | May affect devices or get filtered |

Prioritize passive discovery to find candidates; use active validation within approved scope to confirm. Record the method and observation timestamp for each finding.

## 7. Domain, subdomain, and DNS monitoring

Domains are the root of many external assets. Review:

- Root domains and secondary domains by brand/legal entity.
- New, disappeared, or modified subdomain records.
- Wildcard DNS and records pointing to unmanaged services.
- CNAMEs pointing to deprovisioned SaaS/cloud resources.
- MX, TXT, SPF, DKIM, DMARC, and verification records.
- Nameserver changes, zone transfer exposure, and registrar lock.
- DNSSEC where appropriate for the architecture.

Subdomain takeover risk often arises when DNS still points to a third-party service that has been deleted or is no longer claimed. Verify ownership and provider state through safe procedures; do not claim another party's resource to test exploitation.

## 8. Public IP, ASN, and network exposure

Monitor public IPs, ASNs, network ranges, listeners, load balancers, and remote access endpoints.

Review:

- Newly allocated IPs or IPs transferred to another owner.
- New ports/services appearing outside the change window.
- Public management interfaces.
- Public database, cache, or broker listeners.
- Firewall rules widening source ranges.
- VPN/bastion endpoints and authentication policies.
- Legacy public IPs without an owner or attached resource.

IPs can change or be shared by cloud providers/CDNs. Verify assets using hostnames, certificates, cloud resource IDs, and service fingerprints; avoid attributing a shared IP to the wrong organization.

## 9. Certificate transparency and TLS assets

Certificates can reveal new hostnames or uninventoried services.

Monitor:

- Newly issued certificates and SANs.
- Issuer, serial, fingerprint, and expiry.
- Wildcard certificates and their usage scope.
- Certificates for staging/dev appearing publicly.
- Certificates expiring soon or replaced outside the change window.
- Private CA or self-signed certificates on public endpoints.
- Certificates still existing after a domain/service has been retired.

Certificate transparency is a discovery source, not a complete inventory. Verify actual hostnames and endpoints; a certificate may be issued before a service goes live or continue to exist after a service is removed.

## 10. Web application and API exposure

Review:

- Websites, admin portals, staging, and debug endpoints.
- API base paths, versions, GraphQL endpoints, and documentation.
- Authentication, authorization, and tenant isolation.
- Public file upload/download and object storage URLs.
- CORS, redirects, security headers, and rate limits.
- Error pages, stack traces, debug consoles, and health endpoints.
- API schemas, OpenAPI documents, and legacy endpoints.
- Webhook receivers and callbacks.

Do not rely solely on the homepage or a single endpoint. Legacy API versions and administrative endpoints may remain active even when no longer linked from the UI.

## 11. Cloud resources and public exposure

Cloud inventory needs to detect:

- Public object storage, snapshots, and backups.
- VMs/containers/services with public IPs or public listeners.
- Public database/cache/search services.
- Serverless function/API gateway endpoints.
- Public dashboards, notebooks, or development environments.
- Load balancer listeners and backend mappings.
- IAM trusts or resource policies granting access to external principals.
- Cloud assets without tags/owners.

Public access may be intentional, such as for a website or API. Reviews need to determine purpose, data classification, authentication, logging, and owner before concluding misconfiguration.

## 12. SaaS tenants and external integrations

SaaS tenants can be created by marketing, sales, HR, support, or developer teams without central inventory awareness.

Review:

- Tenants/domains registered using corporate email addresses or domains.
- OAuth apps, SSO, SCIM, and API integrations.
- Third-party apps granted data read/write scopes.
- Public share links, guest users, and external collaboration.
- Admin/support accounts and vendor access.
- Webhook destinations, signing secrets, and exports.
- Tenants without an owner or whose contracts have ended.

Do not attempt to access third-party tenants to verify. Use admin APIs, contract inventories, billing owners, and confirmation from authorized teams.

## 13. Repositories, registries, and public artifacts

External asset monitoring also needs to examine publicly accessible sources and artifacts:

- Public source repositories and organizations.
- Package/container registries and image tags.
- Artifacts, release bundles, and source maps.
- CI badges, build logs, and deployment metadata.
- Secrets or credentials accidentally committed.
- Documentation containing internal endpoints or test accounts.
- Public buckets containing backups or exports.

Combine secret scanning, repository inventory, and provenance. When a secret is detected, handle it according to the incident process: revoke/rotate credentials and identify consumers, rather than merely deleting the latest commit.

## 14. Vendor, partner, and subsidiary assets

Third-party assets may process data or connect to internal systems.

Review:

- Vendor domains, portals, and support gateways.
- Partner APIs and site-to-site connections.
- Managed services, CDNs, WAFs, and DNS providers.
- Subsidiary domains and cloud accounts.
- External identity/federation trusts.
- Data processors and data storage locations.
- Contracts, authorization, support windows, and end dates.

Clearly record organization-owned assets, assets managed on behalf of the organization, and assets with only a business relationship. Only monitor or actively check within contractual or authorized boundaries.

## 15. Discovery sources and data pipeline

A monitoring pipeline can:

1. Collect assets from authoritative sources and passive discovery.
2. Normalize domains, IPs, certificates, cloud IDs, and SaaS tenants.
3. Correlate records with owner, environment, and purpose.
4. Deduplicate and assign confidence.
5. Compare against the baseline/last-seen state.
6. Classify changes and exposure.
7. Create findings/tickets or alerts.
8. Track remediation and verify the new state.

Preserve source, timestamp, collection method, and confidence. Do not turn stale passive data into a conclusion that an asset is currently active.

## 16. Asset correlation and deduplication

A hostname can appear in DNS, certificates, cloud inventory, and scanners; an IP can be shared by multiple services. Correlation is needed to avoid duplicates and false attribution.

Signals include:

- DNS A/AAAA/CNAME and nameservers.
- Certificate SAN/fingerprint.
- HTTP responses, redirects, and server metadata.
- Cloud resource ID, account, region, and tags.
- ASN/network ownership.
- Deployment, repository, and service catalog data.
- Owner confirmation and billing metadata.

Record confidence and provenance. If two sources conflict, keep the state as unverified and assign it to an owner for verification rather than merging automatically.

## 17. Change detection and asset drift

Monitor changes such as:

- Assets added, lost, or changing owners.
- DNS record, certificate, public IP, or port changes.
- Endpoints transitioning from private to public.
- Authentication requirements removed or changed.
- Cloud resource policy/public access changes.
- New SaaS integrations/permissions.
- Domains/subdomains pointing to a different provider.
- Expiring certificates or issuer changes.

Change detection requires a baseline over time and change records. A legitimate change may be deployed by a pipeline; a change outside the workflow needs faster verification.

## 18. Subdomain takeover and dangling DNS

Dangling DNS occurs when a record still points to a service/resource that has been deleted or not yet claimed. If the provider allows others to recreate a resource with the same hostname, a takeover can occur.

Controls:

- Inventory CNAMEs and provider targets.
- Verify resource ownership before deprovisioning.
- Delete DNS records before or in sync with removing the service according to process.
- Review old records and subdomains without owners.
- Alert when a CNAME points to a target that no longer exists.
- Do not leave verification records or wildcard routes forgotten.

Verify via provider state and owner confirmation. Do not claim third-party resources or create content on unmanaged hostnames to test.

## 19. Public storage and data exposure

Public storage can be buckets, blob containers, file shares, snapshots, backups, or static websites.

Review:

- Anonymous read/list/write access.
- Public ACLs, bucket policies, and signed URLs.
- Backups/snapshots containing production data.
- Directory listings and predictable object keys.
- CORS and cross-origin access.
- Retention, lifecycle, and deletion.
- Encryption at rest and access logs.

Determine whether the actual data is permitted to be public. If public access is intentional, require an owner, classification, content review, and change monitoring.

## 20. External identity and remote access

Monitor:

- VPN/ZTNA, bastions, and remote desktop gateways.
- Public SSH/RDP or management interfaces.
- IdP login endpoints and federation metadata.
- Vendor support access.
- OAuth/OIDC redirect endpoints and callbacks.
- Client certificates and device identity.
- Password reset/recovery endpoints.

Check MFA, device posture, source restrictions, session lifetime, account lifecycle, and auditing. A public endpoint with authentication still needs proper authorization and rate limiting.

## 21. Vulnerability intelligence and exposure correlation

External monitoring can correlate assets with vulnerability intelligence:

- Exposed product/version.
- Known exploited vulnerabilities and advisories.
- End-of-support certificates/libraries/runtimes.
- Default configurations or admin endpoints.
- Misconfigurations and public data exposure.
- Exploit evidence or related threat activity.

Do not infer vulnerabilities solely from banners/versions that can be spoofed. Verify asset/version using internal sources or authorized methods, then prioritize by exposure, asset criticality, and exploitability.

## 22. Risk triage and prioritization

Prioritize based on:

- Internet exposure and authentication.
- Data classification and business criticality.
- Privilege of the endpoint or identity.
- Exploitability and known exploitation.
- Asset owner and confidence.
- Attack paths to internal resources.
- Detection and recovery capabilities.
- Duration the asset has existed outside the inventory.

An unowned public admin portal or public storage containing backups may take higher priority than many ordinary public endpoints. Record rationale, evidence, and confidence for each decision.

## 23. Alerting and notification

Alerts should include:

- Asset ID and hostname/IP/resource reference.
- Change type and observation time.
- Source/evidence and confidence.
- Exposure, protocol, port, and data classification.
- Owner and contact.
- Expected change or change ticket if found.
- Severity/risk rationale.
- Next action and deadline.

Reduce alert fatigue through deduplication, expiring suppressions, and correlation with change management. Suppressions must never hide public exposure or unknown-owner assets indefinitely.

## 24. Ownership validation and response workflow

When a new asset is detected:

1. Identify the domain/IP/resource and discovery source.
2. Correlate with the CMDB, cloud accounts, DNS zones, and certificates.
3. Find the owner from deployments, repositories, billing, or the service catalog.
4. Send a confirmation request through internal channels.
5. Classify as owned, managed-by-vendor, partner, or unverified.
6. Assign risk and action based on ownership/authorization.
7. Update the inventory and next review date.

Do not arbitrarily alter or shut down an asset whose owner has not been verified. If there are signs of serious compromise, escalate according to the incident process and rules of engagement.

## 25. Monitoring cadence and coverage

A model can combine:

- Event-driven monitoring for cloud/IAM/DNS changes.
- Daily/weekly passive discovery.
- Scheduled active validation within scope.
- Monthly reviews of asset owners and exceptions.
- Quarterly reviews of domains, vendors, and external trust.
- Trigger-based reviews after deployments, acquisitions, or incidents.

Cadence should align with criticality and rate of change. Critical public endpoints may require event monitoring; legacy domains may be reviewed on a longer cycle but must have an owner and expiry.

## 26. False positives, stale data, and confidence

External sources can return stale data, shared IPs, wildcard certificates, or inactive hostnames.

Management:

- Record timestamp and source.
- Assign a confidence level.
- Check DNS resolution and provider state within scope.
- Correlate multiple sources.
- Do not infer ownership solely from ASN or certificate issuer.
- Keep status unverified when evidence is insufficient.
- Set expiry for suppressions and false-positive decisions.

False positives must be resolved with evidence and owner review, not deleted from the inventory without storing the reason.

## 27. External asset monitoring and incident response

When a new asset, public exposure, or suspicious change is detected:

1. Identify the asset, owner, scope, and time of change.
2. Preserve DNS, certificate, cloud audit, network, and web telemetry.
3. Verify change records and deployment sources.
4. Assess public exposure, data class, and attack paths.
5. Isolate or restrict per runbook if authorized and necessary.
6. Revoke credentials/keys if there are signs of exposure.
7. Determine data access and downstream connections.
8. Restore configuration from a verified source.
9. Retest the endpoint and confirm exposure has changed.
10. Update the inventory, alerts, and review triggers.

Do not delete assets or DNS records before preserving evidence and identifying dependencies. Hasty removal can destroy investigative data or cause an outage.

## 28. Third-party coordination and authorization

For vendors/partners:

- Identify the asset owner and legal/contract owner.
- Record the permitted monitoring scope.
- Determine whether active testing is permitted.
- Maintain contact/escalation and incident notification channels.
- Record contract terms and access expiry.
- Do not collect data or probe out of scope.
- Share findings through approved channels.

An asset bearing the organization's brand name does not prove the organization has the right to operate it. Distinguish domain ownership, DNS control, hosting responsibility, and authorization to test.

## 29. Remediation and closure

Remediation may include:

- Removing public exposure or restricting listeners.
- Disabling legacy services or endpoints.
- Fixing DNS/dangling records.
- Securing storage and backups.
- Enabling authentication/MFA/authorization.
- Updating TLS/certificates and keys.
- Tightening cloud/IAM policies.
- Rotating/revoking credentials.
- Assigning an owner and adding the asset to the inventory.

Close a finding when post-change evidence exists, such as the endpoint no longer being public, the policy being fixed, the certificate being valid, or the owner confirming. Check whether the asset is recreated by automation.

## 30. Inventory for external asset monitoring

| Field group | Suggested fields | Purpose |
|---|---|---|
| Asset | Asset ID, type, hostname/IP/resource ID | Identification |
| Ownership | Legal entity, owner team, vendor/partner | Attribution |
| Discovery | Source, method, observed_at, confidence | Discovery source |
| Exposure | Public/internal, protocol, port, endpoint | Attack surface |
| DNS/certificate | Zone, record, SAN, issuer, expiry | Domain identity |
| Cloud/SaaS | Account, tenant, region, provider | Context |
| Data | Classification, purpose, retention | Impact |
| Identity | AuthN, role, external trust, owner | Access |
| Change | First seen, last seen, change ticket | Drift |
| Risk | Severity, exploitability, blast radius | Prioritization |
| Response | Finding, owner, status, deadline | Remediation |
| Governance | Scope, authorization, exception, expiry | Control |
| Evidence | Last validated, test result, review date | Verification |

Example record:

```yaml
external_asset_id: api-public-orders-01
asset:
  type: web_api
  hostname: api.example.invalid
  environment: production
ownership:
  legal_entity: primary-organization
  owner: orders-platform
discovery:
  sources:
    - approved-cloud-inventory
    - dns-zone-monitor
    - certificate-monitor
  method: passive-plus-authorized-validation
  confidence: confirmed
exposure:
  reachability: public
  protocol: HTTPS
  authentication: required
data:
  classification: confidential-business-data
governance:
  scope_reference: approved-external-monitoring-scope
  last_review: recorded-in-evidence
monitoring:
  dns_change_alert: enabled
  certificate_expiry_alert: enabled
  endpoint_validation: scheduled
```

Values are illustrative only. Do not store credentials, tokens, or sensitive payloads in the inventory; store only necessary references and metadata.

## 31. Scoped testing of external asset monitoring

Testing must specify root domains, IP ranges, cloud accounts, tenants, vendors, and permitted methods. Use canary assets or test endpoints when needed.

The plan should document:

- Domains/IPs/resources in scope.
- Permitted passive sources and active validation.
- Rate limits, timing, and source networks.
- Permitted protocols/request types.
- No unauthorized brute-forcing, exploitation, authentication, or data extraction.
- No claiming third-party resources.
- Stop conditions, owners, rollback, and contacts.
- Evidence free of unnecessary secrets or personal data.

Verification steps:

1. Compare discovery output against the authoritative inventory.
2. Check normalization, deduplication, and ownership correlation.
3. Verify a new asset within a sandbox or permitted scope.
4. Check alerts when DNS/certificate/public exposure changes.
5. Check false-positive and stale-record handling.
6. Verify owner notification and response workflows.
7. Check scope enforcement and auditing of active validation.
8. Confirm remediation is retested and inventory updated.
9. Check that suppressions have owners and expiry.

Do not scan the Internet out of scope, send exploit payloads, or access systems merely because a related hostname or IP was discovered.

## 32. Metrics and monitoring effectiveness

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of external assets with an owner | Measures attribution |
| Number of unverified new assets | Tracks shadow IT |
| Time from first-seen to owner confirmation | Measures response |
| Percentage of public endpoints with authentication and TLS | Measures hardening |
| Number of unresolved dangling DNS/subdomains | Tracks takeover risk |
| Number of public storage exposures | Tracks data leaks |
| Percentage of assets with a last-validated timestamp | Measures freshness |
| Number of false-positive/stale alerts | Measures signal quality |
| Percentage of findings retested after remediation | Measures closure quality |
| Number of overdue external trusts/exceptions | Tracks governance |

Each metric needs a defined scope, denominator, source, owner, and cadence. Do not use the total number of discovered assets as the sole metric; you need to know how many assets are verified, owned, and monitored.

## 33. Practical example: detecting a forgotten staging subdomain

Certificate monitoring detects a new staging subdomain. Passive DNS shows a CNAME record pointing to a SaaS hosting target; cloud inventory has no corresponding resource. The team service catalog has not recorded an owner. The endpoint returns the provider's default page and does not require authentication.

| Observation | Risk | Remediation approach |
|---|---|---|
| Unowned subdomain | No one is accountable | Correlate repositories/deployments and verify team |
| CNAME pointing to target with unknown state | Dangling DNS/takeover risk | Check provider resource ownership |
| Public default page | Could be claimed or misused | Disable mapping after owner confirmation |
| Missing from inventory | Monitoring has no coverage | Add asset and owner |
| No change record | Difficult to trace creation source | Check DNS/deployment audit |

The team verifies that the target has been deprovisioned, finds the change record, contacts the owner, and deletes the DNS record according to procedure. They add monitoring for dangling CNAMEs, update the inventory, and require the owner to review staging domains before concluding a campaign. No attempt is made to claim the third-party target.

The example shows that passive discovery can find assets unknown to the CMDB; attribution and authorization must be verified before remediation.

## 34. Common mistakes

- **Treating every domain containing the organization's name as authorized for testing:** ignores ownership and authorization.
- **Relying solely on the CMDB:** misses shadow IT and external assets.
- **Using only active scans:** may exceed scope or cause impact.
- **Treating certificate transparency as a complete inventory:** certificates do not prove endpoints are active.
- **Grouping shared IPs under one owner:** easily causes misattribution.
- **Not monitoring dangling DNS:** old subdomains can be taken over.
- **Checking only the main website:** misses APIs, admin portals, staging, and remote access.
- **Not inventorying SaaS/vendors:** external trust exists outside governance.
- **Not recording first-seen/last-seen:** makes it hard to spot new or stale assets.
- **Closing findings after deleting DNS without checking dependencies:** can cause outages.
- **Suppressing alerts indefinitely:** hides exposure.
- **Not retesting after remediation:** leaves it unknown whether the asset actually disappeared or was hardened.

## 35. External asset monitoring checklist

- [ ] Scope for domains, IPs, cloud, SaaS, vendors, and active testing is defined.
- [ ] Assets have owners, legal entities, purposes, and environments.
- [ ] Discovery uses multiple authoritative and passive sources.
- [ ] Active validation is performed only within authorized scope.
- [ ] Domains, subdomains, DNS, certificates, and public IPs are monitored.
- [ ] Web/API, admin endpoints, storage, and cloud exposures are checked.
- [ ] SaaS, vendor, partner, and subsidiary trusts are inventoried.
- [ ] Repositories, registries, and public artifacts are reviewed.
- [ ] Asset correlation includes confidence and provenance.
- [ ] Change detection includes baseline, first-seen, and last-seen.
- [ ] Dangling DNS and subdomain takeover risks are monitored.
- [ ] Public storage and data exposure have owners/alerts.
- [ ] External identity, VPN, and remote access are reviewed.
- [ ] Findings are prioritized by exposure, data, and attack paths.
- [ ] Owner notification, remediation, and retesting have defined workflows.
- [ ] False positives and stale data have expiry/suppression controls.
- [ ] Incident response preserves evidence before removing assets.
- [ ] Inventory includes authorization, evidence, review dates, and lifecycle.
- [ ] Metrics have scope, source, owner, and cadence.
- [ ] Third-party monitoring complies with contracts and authorization.

External asset monitoring helps organizations detect Internet-facing assets before they become blind spots in the attack surface. When multi-source discovery is paired with ownership, authorization, change detection, risk triage, remediation, and retesting, external domains, endpoints, cloud resources, and integrations can be managed throughout their lifecycle rather than only discovered when an incident occurs.
