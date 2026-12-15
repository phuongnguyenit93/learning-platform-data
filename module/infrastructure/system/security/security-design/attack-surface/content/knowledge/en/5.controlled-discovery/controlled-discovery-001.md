# Passive discovery

Passive discovery is the practice of identifying assets, access points, and relationships between components by collecting and analyzing existing data without actively sending probes or initiating test connections to the target. Data sources can include DNS logs, firewalls, proxies, network flows, API gateways, cloud platforms, configuration management systems, code repositories, digital certificates, and public information sources.

In attack surface management, passive discovery helps build an initial picture of what is present and how components communicate. This method is useful when there is a need to limit impact on production, sensitive equipment, or third-party systems. It can also detect intermittent assets, little-known subdomains, or connections that do not appear in architecture documentation.

Passive data reflects what a source observed or recorded over a period of time. It does not by itself prove that an asset is still active, under the organization's management, or currently reachable from a specific location. Therefore, results require provenance, timestamps, confidence levels, and a subsequent verification step.

## 1. Passive discovery in a controlled discovery process

Controlled discovery is the process of identifying assets and entry points within a defined scope, with accountable owners and impact limits. Passive discovery is part of that process. It gathers evidence from operations and available data before deciding whether deeper verification is needed.

Passive discovery is typically suitable for:

- Compiling an initial list of observed domains, subdomains, hostnames, IP addresses, and services.
- Finding assets not yet recorded in the CMDB or service catalog.
- Identifying connections between workloads, applications, APIs, databases, and external services.
- Tracking changes over time without generating additional test traffic.
- Finding signs of legacy assets, residual endpoints, or configurations that may expose information.
- Preparing scope and priorities for subsequent verification activities.

Passive discovery does not replace configuration verification or security testing. For example, a DNS record shows which address a domain previously pointed to, but does not prove which application the server currently serves. A flow log shows that two workloads communicated, but does not fully explain the business purpose or permissions used.

The workflow can be structured as a sequence:

1. Define asset scope and authorized data sources.
2. Collect passive data from available sources.
3. Normalize and correlate observations into asset records.
4. Assess confidence, freshness, and criticality.
5. Reconcile against the declared inventory and architecture.
6. Assign findings to owners for verification or remediation.
7. Move to active activities only when appropriate scope and approval are in place.

## 2. Data sources for passive discovery

Each source has its own perspective and limitations. Combining multiple sources reduces blind spots, but one should not assume that multiple identical records are always independent pieces of evidence. They may derive their data from the same underlying source.

| Source | Collectible data | Value for attack surface |
|---|---|---|
| DNS resolvers and DNS query logs | Queried domain names, timestamps, clients, answers | Identify hostnames, dependencies, and services used |
| Passive DNS | Historical domain-to-IP mappings and observation timestamps | Find infrastructure changes, old domains, and historical relationships |
| Certificate Transparency | Domain names appearing in public certificates, issuer, timestamp | Detect subdomains and hostnames that may not be cataloged |
| DNS zones and DNS management | A/AAAA, CNAME, MX, NS, TXT, and expiration | Understand domains managed by the organization and related services |
| Firewalls, NetFlow, VPC Flow Logs | Source, destination, port, protocol, bytes, timestamp | Identify communication flows and active assets |
| Proxy, CDN, WAF, and load balancer logs | Host, path, method, client, response, rule | Identify applications, APIs, and invoked access points |
| API gateway and service mesh telemetry | Route, service, identity, request, dependency | Link APIs with backends and workloads |
| Cloud inventory and audit logs | Resource ID, account, region, tags, create/modify/delete events | Identify cloud resources and change history |
| EDR, endpoints, and device management systems | Hostname, agent, OS, process metadata, status | Supplement endpoint and server assets |
| CMDB and service catalog | Owner, environment, purpose, service relationships | Provide business context and accountability |
| Code repositories and pipelines | Domains, endpoints, configurations, dependencies, artifacts | Detect declared interfaces and deployed components |
| Public sources | Websites, documentation, certificate records, public repositories | Find public footprints related to the organization and assets |

### 2.1. DNS and passive DNS

DNS is a primary source for identifying domain names and relationships between hostnames and infrastructure. Internal DNS query logs can show which workloads query a domain name, frequency, and timing. Zone data shows records configured in DNS zones managed by the organization. Passive DNS provides historical observations from external collection points.

It is important to distinguish record types:

- **A and AAAA:** map a hostname to an IPv4 or IPv6 address.
- **CNAME:** an alias pointing to another hostname, which can reveal providers or intermediary services.
- **MX:** mail servers receiving email for a domain.
- **NS:** authoritative name servers for a DNS zone.
- **TXT:** may contain domain verification information or email policies.
- **SRV:** describes service location by name, protocol, and port.

DNS records do not prove that the target service is still active. An IP may be shared across multiple tenants; a CNAME may point to a cloud service that has changed; an old record may still exist even after the application has been deleted. Record observation timestamps and verify ownership before drawing conclusions.

### 2.2. Certificate Transparency

Certificate Transparency (CT) is a mechanism for publicly logging TLS certificates issued by participating certificate authorities. Searching for hostnames in CT logs can help uncover subdomains that the organization has not yet cataloged.

However, a hostname in a certificate does not equate to a currently reachable endpoint. The certificate may have expired, been issued before a service was decommissioned, or contain multiple SANs that are no longer in use. CT is a signal for investigation, not standalone evidence of current exposure.

### 2.3. Network flows and application logs

Flow logs typically capture connection metadata such as source, destination, port, protocol, timestamp, and data volume. Proxies, WAFs, API gateways, or service meshes can provide additional hostname, route, client identity, response code, or backend details.

These logs help identify actual traffic flows, such as a production workload connecting to a SaaS service or a server receiving administrative connections from an unexpected subnet. However, logs may be limited by sampling, retention, collection placement, or logging configuration. The absence of a flow in logs does not prove that the flow does not exist.

## 3. Defining scope and data usage authorization

Before collecting data, define the scope the organization is authorized to observe. Scope may include organization-managed domains, cloud accounts, tenants, networks, endpoints, internal log sources, and relevant public sources.

A scoping plan should specify:

- Organizations, domains, accounts, tenants, or environments included.
- Internal data sources authorized for access and their intended use.
- Collection timeframe and retention period.
- Owner groups responsible for receiving findings.
- Sensitive data types to restrict or strip from records.
- Systems, partners, or third-party assets out of scope.
- Handling procedures when an apparently related asset is discovered whose ownership is not yet verified.

Public data does not mean every form of collection or use is appropriate. Comply with data source terms, internal policies, privacy rules, and contractual obligations. For internal logs, access only according to granted permissions and work purposes; avoid collecting payloads, tokens, personal content, or data unnecessary for asset identification.

If a domain or IP appears related but ownership by the organization has not been verified, record it as a candidate asset. Do not automatically expand test scope or send requests to that asset. The owner or authorized party must confirm ownership before any further activity.

## 4. Data collection and normalization process

A repeatable process prevents each team from collecting data in its own way and creating an incomparable inventory.

### 4.1. Collection with provenance

For each dataset, store minimum metadata:

- Source name and providing system.
- Start time, end time, or snapshot timestamp.
- Asset scope and environment reflected.
- How the data was generated: logs, configuration, inventory API, public feeds, or other observations.
- Limitations regarding sampling, retention, latency, or coverage.
- Responsible team and access permissions.
- Version of normalization ruleset, if applicable.

Preserving provenance helps reviewers know where a finding originated and re-verify it when needed. If data is aggregated from multiple sources, maintain links to source records or appropriate event identifiers.

### 4.2. Identifier normalization

An asset may appear under multiple names. For example, the same application may have a public hostname, an internal hostname, a CNAME, an IP address, and a workload name. Conversely, an IP address may be reused or shared by multiple services.

To correlate observations, combine:

- Resource identifiers from cloud or management platforms.
- Normalized domains and hostnames.
- Cloud account, tenant, region, and project.
- Asset type and environment.
- Owner, service name, and tags.
- Observation timestamps and dependency relationships.

Do not merge two assets solely because they share an IP. Likewise, do not create two independent records if different hostnames are merely aliases for the same service. Relationships should be stored explicitly so they can be adjusted as new evidence emerges.

### 4.3. Timestamp and status normalization

Use a consistent timestamp format, store timezones, and distinguish milestones such as first seen, last seen, created, changed, and deleted. The first time an asset is seen in a data source is not necessarily when it was created.

Statuses may include:

- **Observed:** at least one source recorded the asset.
- **Candidate:** signs of relevance exist, but ownership is not yet verified.
- **Confirmed:** confirmed by the owner or an authoritative management source.
- **Changed:** attributes or relationships have changed.
- **Stale:** not observed within a defined timeframe, requiring verification.
- **Retired:** evidence of decommissioning or deprovisioning exists.

Avoid automatically marking an asset as Retired simply because it did not appear in a single collection run. A source may lose data, logging may be disabled, or the asset may only operate on a schedule.

## 5. Correlating observations into asset records

A single observation usually provides only partial information. Combining multiple observations creates a richer, contextualized record.

For example:

- CT logs reveal the hostname api-preview.example.test.
- DNS records show the hostname previously pointed to a cloud provider CNAME.
- Cloud inventory records a load balancer with the corresponding hostname in the organization's account.
- WAF logs show requests passed through that hostname in the past week.
- The service catalog has no record or owner for the preview service.

These signals increase confidence that this is a relevant asset, though the owner still needs to confirm its purpose, environment, and status. Once confirmed, the record can link the hostname, load balancer, backend, owner, and evidence sources.

A passive asset record should include:

| Field | Meaning |
|---|---|
| Asset ID | Internal identifier or source ID |
| Asset type | Domain, hostname, IP, API, service, cloud resource, endpoint |
| Value | Observed value |
| Scope | Related domain, account, tenant, region, or environment |
| First seen / last seen | First and most recent observation timestamps |
| Source | Data source and link to evidence |
| Owner | Verified owner or undetermined status |
| Relationships | Alias, CNAME, certificate, service, backend, or dependency |
| Exposure evidence | Public, internal, or partner-facing indicators and supporting sources |
| Confidence | Confidence level and rationale |
| Status | Candidate, confirmed, changed, stale, or retired |
| Next action | Verify owner, reconcile catalog, review configuration, or close record |

### 5.1. Example observation record

~~~json
{
  "observation_id": "obs-2026-11-28-0042",
  "asset_type": "hostname",
  "value": "api-preview.example.test",
  "first_seen": "2026-11-20T09:00:00Z",
  "last_seen": "2026-11-28T08:30:00Z",
  "sources": [
    "certificate-transparency",
    "dns-zone-export",
    "waf-log"
  ],
  "relationships": [
    {
      "type": "cname",
      "value": "preview-edge.provider.example"
    }
  ],
  "owner_status": "unconfirmed",
  "confidence": "medium",
  "status": "candidate",
  "next_action": "confirm-owner-and-purpose"
}
~~~

This is an illustrative example. The domain name and data do not represent a real organization. Do not include tokens, passwords, private keys, sensitive request bodies, or personal data in discovery records.

## 6. Assessing confidence and evidence quality

Not all observations carry equal value. Confidence should be based on source, freshness, directness, and corroboration.

Simple tiers can be used:

| Level | Meaning | Example |
|---|---|---|
| High | Confirmed by a direct management source with a clear identifier | Cloud control plane records resource ID, account, and current status |
| Medium | Multiple consistent signals exist, but without direct confirmation from the owner | DNS, CT, and WAF logs all reference the same hostname |
| Low | Only a single indirect signal or stale data exists | Old search results or passive DNS with no recent observations |

This is a reference scale, not a statistical probability. Store the rationale for assigning a confidence level so others can re-evaluate it.

Factors to consider:

- **Directness:** does the source manage the asset or merely observe it externally?
- **Freshness:** was the data recorded recently or is it old?
- **Coverage:** is the source sampled or observing only one network segment?
- **Independence:** are the sources truly independent or pulling from the same feed?
- **Consistency:** do hostnames, accounts, IDs, timestamps, and relationships match?
- **Verifiability:** can an owner, configuration, or control source confirm it?

A finding may have high confidence that a hostname once existed, but low confidence that it is currently public. Evaluate each conclusion separately rather than applying a single label to the entire record.

## 7. Finding unmanaged assets and residual footprints

Passive discovery is often useful for locating assets absent from official catalogs. Notable signals include:

- Domains or subdomains appearing in CT logs without an owner.
- Hostnames with DNS records but no corresponding service catalog entry.
- IPs or workloads appearing in flow logs that do not match declared assets.
- API routes appearing in gateway or WAF logs without a specification.
- Cloud resource names lacking owner or service tags.
- Valid certificates for domains of decommissioned services.
- Unrecorded outbound connections to SaaS services.
- Old hostnames still being queried after an application was replaced.

Distinguish unmanaged assets from assets that are merely improperly linked. A hostname may be a valid alias, an IP may belong to shared hosting or a CDN, and a domain may be managed by a partner. Do not conclude an asset belongs to the organization based solely on naming similarity.

When residual assets are discovered, record evidence and route to the owner or the domain, cloud, network, or application management team. If high-risk indicators are present, prioritize verification via internal management sources and appropriate response procedures.

## 8. Tracking changes over time

Passive discovery delivers significant value when comparing snapshots or events over time. Comparison helps detect new assets, disappearing hostnames, changed addresses, new DNS relationships, or a workload starting to communicate with an unfamiliar service.

Changes can be categorized as:

- **New:** a new observation not yet in the inventory.
- **Changed:** attributes or relationships of an asset have changed.
- **Disappeared:** no longer seen in current sources.
- **Unchanged:** no significant change detected.
- **Unknown:** source interrupted or insufficient data to conclude.

"Disappeared" does not equate to "Removed." A service may not generate traffic during the period, logs may have expired retention, or a sensor may have lost connectivity. Before marking as retired, check direct management sources or obtain confirmation from the owner.

Retaining history helps answer questions:

- When was the asset first observed?
- When did the hostname or IP change?
- After which deployment did the new service appear?
- Is an endpoint still being used after its planned retirement date?
- Did a workload start connecting to a new region or service?
- When was a finding confirmed and closed by the owner?

## 9. Integrating passive discovery with operational workflows

To avoid creating yet another standalone list, discovery results should be linked with the CMDB, service catalog, vulnerability management system, cloud inventory, and change management process.

A finding-handling workflow can include:

1. **Ingest:** collect records from authorized sources.
2. **Normalize:** standardize names, identifiers, timestamps, asset types, and relationships.
3. **Correlate:** link duplicate observations or those belonging to the same service.
4. **Enrich:** add account, environment, owner, data classification, and exposure from internal sources.
5. **Score confidence:** evaluate source, freshness, and verification level.
6. **Compare:** reconcile against the catalog and previous snapshots.
7. **Triage:** determine whether a finding requires owner confirmation, investigation, or can be closed.
8. **Track:** record assignee, response SLA, decision, and evidence.
9. **Update:** update inventory after the finding is verified.

Repetitive collection and reconciliation steps should be automated, but decisions regarding ownership, business purpose, or asset closure may require owner confirmation. A finding should not be closed merely because a ticket was created; verification results or a risk acceptance rationale are required.

## 10. Privacy, retention, and protecting discovery data

Logs and public sources can contain sensitive information. DNS query logs can reveal user or application activity; proxy logs can contain URLs and identifying information; public repositories can contain accidentally published data.

Apply these principles:

- Collect strictly for approved purposes and within approved scope.
- Prioritize metadata needed for asset identification; avoid collecting unnecessary payloads.
- Restrict access by role and log inventory access activities.
- Sanitize tokens, cookies, personal emails, sensitive query strings, and credentials before storage.
- Define retention periods aligned with purpose, policy, and relevant obligations.
- Protect discovery data with encryption, backups, and export controls.
- Do not broadly publish hostname lists, addresses, administrative endpoints, or connectivity diagrams.
- When sharing with vendors or partners, provide only the necessary subset of data.

The attack surface inventory itself is sensitive data because it can reveal network structure, technologies, services, and trust relationships. Protect the inventory commensurately with the detail level of the information it contains.

## 11. Common pitfalls

- **Treating passive data as current state:** a historical record does not prove an endpoint is still active.
- **Inferring from names or ports:** common hostnames or ports do not confirm the actual owner or protocol.
- **Merging assets prematurely:** multiple services may share an IP, CDN, or certificate.
- **Ignoring latency and sampling:** incomplete logs can cause assets or flows to be missed.
- **Omitting provenance:** inability to explain why an asset was entered into the inventory.
- **Lacking an intake owner:** findings persist for a long time with no one verifying or acting on them.
- **Storing excessive data:** payloads and personal data increase risk to the inventory system itself.
- **Marking Removed when no longer observed:** may miss scheduled assets or reflect an interrupted data source.
- **Automatically expanding scope:** an unverified related hostname is not grounds for testing other systems.

## 12. Metrics for tracking passive discovery effectiveness

The following metrics can be used:

- **Source coverage:** percentage of critical data sources integrated and delivering fresh data.
- **Correlated finding rate:** number of observations linked to an asset ID or owner out of total eligible observations.
- **Candidate verification rate:** number of candidate assets confirmed by owners or management sources.
- **Time from first seen to triage:** duration from initial observation to finding classification.
- **Duplicate finding rate:** helps evaluate normalization and correlation quality.
- **Percentage of records with provenance and confidence:** reflects evidence traceability.
- **Number of assets with unknown owner:** assets showing relevance signals without an accountable team.
- **Stale finding resolution rate:** number of old findings verified, updated, or closed with justification.
- **Source outage rate:** helps identify blind spots caused by missing telemetry.

Do not optimize solely for the number of hostnames or assets discovered. A source producing many duplicate or stale records may inflate counts without improving visibility. Track quality, freshness, and remediation outcomes.

## 13. Practical checklist

When implementing or reviewing passive discovery, check:

- [ ] Are domain, account, tenant, network, and data source scopes defined?
- [ ] Is the use of each data source authorized and aligned with purpose?
- [ ] Have DNS, cloud, flow logs, gateway, endpoint, and catalog sources been appropriately combined?
- [ ] Does every observation have clear provenance and timestamps?
- [ ] Have asset identifiers, hostnames, IPs, and relationships been normalized?
- [ ] Are candidate assets distinguished from owner-confirmed assets?
- [ ] Does confidence consider source directness, freshness, and coverage?
- [ ] Have sensitive data, tokens, and unnecessary payloads been stripped?
- [ ] Have new or changed findings been reconciled against the current inventory?
- [ ] Do assets with unknown owners have an assigned intake contact and verification deadline?
- [ ] Is absence of observation distinguished from evidence of retirement?
- [ ] Have results been routed to the appropriate verification or remediation workflow?

Passive discovery establishes the baseline visibility of the attack surface by leveraging existing data, reducing impact on systems, and helping uncover unrecorded assets. Its value depends on clear scope, traceable provenance, identifier normalization, and confidence assessment. When results are tied to owners and verification workflows, organizations can maintain an inventory closer to reality and choose subsequent testing steps based on evidence.
