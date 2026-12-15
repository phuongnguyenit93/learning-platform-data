# Asset Discovery Verification

## Learning Objectives

After this lesson, you will be able to:

- Explain why asset discovery results must be verified before being used for attack surface assessment.
- Combine multiple data sources to verify inventory completeness, accuracy, freshness, and ownership.
- Distinguish active assets, decommissioned assets, ephemeral assets, duplicate assets, and assets with unknown owners.
- Design a reconciliation workflow across cloud APIs, DNS, network scans, endpoint telemetry, CMDB, and service catalogs.
- Measure coverage, precision, recall, freshness, and uncertainty of discovery data.
- Conduct scoped testing, handle false findings, and maintain the inventory periodically.

## 1. What is asset discovery verification?

Asset discovery is the process of finding technology assets within an organization's scope, such as domains, IPs, servers, VMs, containers, workloads, APIs, databases, cloud resources, network devices, service accounts, and SaaS applications. Discovery tools may collect data from cloud APIs, DNS, IPAM, network scans, EDR, agents, CMDB, service catalogs, or operational data.

**Asset discovery verification** is the process of verifying that discovery results accurately reflect real assets, cover sufficient scope, have clear evidence sources, and are fresh enough to support security decisions. It examines these questions:

- Is the asset real and currently existing?
- Is the asset within management or assessment scope?
- Does the inventory miss any assets?
- Is a single asset recorded as multiple entries, or are multiple assets mistakenly merged?
- Are the owner, environment, criticality, and status accurate?
- When and from which source was the data collected, and is it still valid?
- Can conclusions about an asset be traced back to original evidence?

In the SECURITY_SECURITY_DESIGN_ATTACK_SURFACE module, inventory is the foundation for identifying entry points, data flows, trust boundaries, and attack paths. If asset discovery is inaccurate, an organization may miss public endpoints, misclassify production environments, not know who is accountable, or prioritize remediation on the wrong assets.

Discovery does not equal verification. A scanner finding a responsive IP only shows that an endpoint responded at the time of inspection; it does not prove the hostname, owner, business role, environment, or data scope of that asset.

## 2. Why must discovery results be verified?

Discovery sources each have their own blind spots and biases:

- Cloud APIs only see accounts, subscriptions, projects, or regions that the collector identity is permitted to read.
- Network scans only see assets reachable from the scan vantage point, within the scan window, and over the tested protocols.
- DNS shows published names and records stored in zones; stale records may point to IPs that have changed.
- EDR or agents only report endpoints where the agent is installed and still sending telemetry.
- CMDBs may lag behind updates, retain decommissioned assets, or miss automatically provisioned assets.
- Service catalogs may record logical services without fully describing instances, replicas, or auxiliary endpoints.
- Ephemeral cloud workloads, containers, and IPs may be created and deleted between collection runs.
- SaaS and shadow IT accounts may not appear in traditional infrastructure inventories.

No single source is always complete. Verification combines multiple independent sources, accounts for each source's limitations, and explicitly records what cannot yet be verified.

### Consequences of an inaccurate inventory

| Discrepancy | Security or Operational Consequence |
|---|---|
| Missing assets | Endpoints or services are not patched, monitored, or tested. |
| Wrong owner assigned | Alerts and findings go unaddressed; changes lack proper approval. |
| Wrong environment | Production assets are treated as test assets or vice versa. |
| Assets mistakenly merged | Evidence, vulnerabilities, and permissions of two assets are mixed together. |
| Retaining decommissioned assets | Reports bloat, skewing prioritization and obscuring active assets. |
| Stale data | Decisions rely on outdated hostnames, IPs, exposures, or versions. |
| Missing dependencies | Related services, workloads, storage, or identities in attack paths are missed. |

## 3. Defining scope and asset units

Before reconciliation, agree on what constitutes an asset and how to assign stable identifiers. A logical service may run across multiple VMs, pods, containers, or regions. An IP may be reused for different workloads over time. A hostname may resolve to multiple addresses due to load balancing or DNS rotation.

Distinguish among:

- **Business/service asset:** applications or services that users and systems depend on.
- **Infrastructure asset:** VMs, hosts, clusters, network devices, storage, databases, and cloud resources.
- **Workload asset:** short-lived containers, pods, functions, jobs, or processes.
- **Exposure asset:** domains, subdomains, public IPs, API endpoints, listeners, or administrative interfaces.
- **Identity asset:** users, service accounts, workload identities, keys, certificates, and roles.
- **Data asset:** databases, buckets, file shares, queues, datasets, and data copies.
- **External/vendor asset:** SaaS, partner domains, external APIs, or third-party-operated infrastructure connected to the organization.

### Identifier keys and relationships

Prefer platform-issued IDs, such as cloud resource IDs, VM instance IDs, cluster UIDs, account IDs, or service identifiers. When no stable ID exists, use a combination of attributes with validity windows, such as hostname, cloud account, region, resource type, and observation timestamp. Do not use a standalone IP as a long-term identifier if IPs can change or be reused.

Store relationships between assets: which workload runs a service, which cluster owns a workload, which load balancer a domain points to, which database an API calls, and which identities have access. These relationships distinguish a single asset from multiple components of the same service.

## 4. Data sources for verification

### 4.1 Cloud control plane

Collect resource lists from cloud provider APIs across all accounts, subscriptions, projects, and regions in scope. Verify collector read permissions, sync timestamps, resource states, tags, owners, and network relationships. Check ephemeral resources, serverless resources, managed services, snapshots, and untagged resources.

### 4.2 DNS, certificate, and domain data

Reconcile internal zones, DNS providers, registrars, certificate inventories, and approved domain observation sources. A record may be expired or point to provider infrastructure. Verify domain ownership, business owner, purpose, and endpoint status before attributing it to a system.

### 4.3 Network discovery

Active scanning within approved scope can confirm responsive hosts, open ports, and some services. Results must record scan location, timestamp, method, protocol, timeout, and limitations. Scanning from one subnet does not prove an endpoint is unreachable from other zones. Combine flow logs, firewall rules, routing, and scans from representative vantage points.

### 4.4 EDR, MDM, and endpoint agents

Agent telemetry can provide hostname, OS, processes, users, software, and last contact time. Verify agent coverage, health status, duplicate agent IDs, reinstalled machines, and endpoints offline for extended periods. Do not treat "no telemetry" as proof that an asset does not exist.

### 4.5 CMDB, service catalogs, and owner records

CMDBs and service catalogs provide business context, owners, criticality, environments, and dependencies. Cross-check against technical sources to uncover stale records, departed owners, ownerless services, or unregistered live resources.

### 4.6 SaaS, identity, and third-party sources

Reconcile lists of SaaS apps, enterprise apps, OAuth integrations, API tokens, SSO applications, vendor connections, and organization-owned domains. Verify connector permission scopes and collector accounts; clearly document sources with limited or no access.

## 5. Discovery verification workflow

1. **Define scope:** document accounts, domains, subnets, regions, environments, asset types, and exclusions.
2. **Check collection permissions:** verify collectors have sufficient read scope; record collection time and collector identity.
3. **Collect from multiple sources:** pull cloud inventory, DNS, network, EDR, CMDB, service catalog, and other authorized data.
4. **Normalize:** map names, states, timestamps, asset types, IDs, and environments into a unified schema.
5. **Match records:** correlate by stable IDs and relationships; flag potential duplicates rather than auto-merging when evidence is insufficient.
6. **Confirm existence:** check resource status, recent telemetry, listeners, DNS, APIs, or owner evidence.
7. **Confirm owner and context:** cross-check tags, service catalogs, deployment manifests, and operations teams.
8. **Handle conflicts:** record conflicting sources, confidence level, verifier needed, and resolution deadline.
9. **Measure coverage and freshness:** calculate the proportion of assets meeting evidence, owner, status, and update recency requirements.
10. **Output traceable results:** store sources, timestamps, methods, decisions, and reasons for inventory changes.

```mermaid
flowchart TD
    A[Define scope and criteria] --> B[Collect from multiple sources]
    B --> C[Normalize and match records]
    C --> D{Corroborating evidence?}
    D -- Yes --> E[Confirm existence, owner, and status]
    D -- Not yet --> F[Queue for verification]
    E --> G[Measure coverage, freshness, and discrepancies]
    F --> G
    G --> H[Update inventory with provenance]
    H --> I[Monitor changes and run periodic discovery]
```

## 6. Data reconciliation and merging

Two sources may describe the same asset using different names or IDs. Define matching rules and field-level precedence rather than treating a single source as authoritative for every attribute.

For example:

- Cloud APIs may be authoritative for resource ID, account, region, and cloud state.
- EDR may be authoritative for OS, agent health, and endpoint last seen.
- DNS providers may be authoritative for current records in a zone.
- Service catalogs or owner records may be authoritative for business owner and criticality.
- Network scans provide evidence of reachability and listeners at scan time.

### Record matching rules

- Prefer immutable or platform-assigned IDs within the same scope.
- Combine hostname, cloud ID, MAC, certificate identity, cluster UID, and timestamps when needed.
- Record validity intervals for IPs, hostnames, owners, and statuses.
- Do not merge solely because two records share an IP or similar name.
- Preserve history and source for each attribute; avoid overwriting with older data.
- When evidence is insufficient, keep records separate and mark them "needs verification".

### Detecting duplicates and mis-merged assets

Duplicates can occur when an agent is reinstalled, a VM clone retains a hostname, a container is recreated, or collectors report the same resource across multiple accounts. Conversely, a load balancer may front many backends and must not be merged with individual backends. Verify the relationship type: same asset, replica, subcomponent, alias, frontend/backend, or replaced resource.

## 7. Verifying unknown assets and shadow IT

An asset missing from the CMDB is not necessarily unauthorized. It may be newly created, vendor-managed, self-service provisioned, or out of sync across inventory sources. Process by status and evidence:

1. Record the detection source and observation timestamp.
2. Identify the related domain, IP, cloud account, certificate, network path, or identity.
3. Check whether the asset falls under an authorized organization, vendor, or tenant scope.
4. Locate the owner via tags, repositories, deployment metadata, DNS, service catalog, or operations teams.
5. Determine whether it has public exposure, sensitive data, or high privileges.
6. Assign a status: confirmed valid, unknown owner, out of scope, ephemeral asset, suspected unauthorized, or decommissioned.
7. Route to the owner via standard processes; do not automatically delete an asset solely for lacking a CMDB record.

Assets with unknown owners that have public exposure or high privileges must be prioritized for verification. If containment is needed, follow approved procedures and scope, preserve evidence, and notify the owner or authorized personnel.

## 8. Verifying status and freshness

Asset status should clearly distinguish:

- **Active:** evidence shows the asset is running or managed.
- **Inactive:** no activity observed within the window, but decommissioning is not confirmed.
- **Decommissioned:** formal evidence confirms retirement or deletion.
- **Ephemeral:** short-lived according to workload, job, or autoscaling lifecycle.
- **Unknown:** insufficient evidence to determine status.
- **Out of scope:** confirmed outside management or assessment scope.

Do not automatically mark an asset as decommissioned simply because a heartbeat is missing. Agents can go offline, machines can sleep, or assets may run on a schedule. Use corroborating sources such as cloud state, deployment controllers, owner confirmation, and job schedules.

### Freshness and data staleness

Each source needs appropriate freshness targets. Cloud resources may require more frequent syncing than physical assets; certificates, DNS, and domains may require event-driven tracking; CMDB needs updates when owners or services change. Record `observed_at`, `source_updated_at`, `last_seen`, and the threshold for considering data fresh.

An inventory should flag stale records once past their threshold, without deleting history. Stale records remain valuable for spotting assets that disappear unexpectedly, owner changes, or telemetry gaps.

## 9. Measuring discovery quality

No single number captures quality. Use multiple metrics with clear denominators and scopes:

| Metric | Meaning | Interpretation |
|---|---|---|
| Coverage | Percentage of in-scope assets present in the inventory. | Low coverage may indicate missing sources, restricted collector permissions, or unknown assets. |
| Precision | Percentage of discovered records confirmed as valid assets. | Low precision typically stems from false positives, stale data, or incorrect matching. |
| Recall | Percentage of actual assets in a reference set found by discovery. | Low recall indicates assets are still being missed. |
| Freshness | Percentage of records updated within the target window. | Stale data degrades the value of exposure and ownership data. |
| Owner coverage | Percentage of assets with a confirmed owner. | Low coverage slows down finding remediation. |
| Attribute completeness | Percentage of assets with required fields such as environment, type, exposure, and criticality. | Missing attributes distort prioritization. |
| Duplicate rate | Percentage of duplicate records not yet merged or classified. | High rates skew counts and reporting. |
| Unknown asset rate | Percentage of assets without a known owner or purpose. | Must be analyzed by exposure and criticality. |

### Coverage calculation example

Suppose a scope contains 500 cloud resources according to the control plane API. The consolidated inventory matches 470 resources by ID and status. Coverage for this cloud source is:

\[
\text{Coverage} = \frac{470}{500} \times 100\% = 94\%
\]

The remaining 6% must be categorized: missing read permissions, sync failures, ephemeral resources, wrong scope, or pipeline bugs. The 94% figure reflects only that selected cloud API scope; it does not prove coverage for domains, SaaS, networks, or assets unmanaged by that cloud.

### Using a reference set to measure recall

Measuring recall requires an independent, high-confidence reference set, such as a full-privilege control plane resource list or a verified physical audit. If the reference set itself misses assets, calculated recall will be overstated. Document the source, timestamp, scope, and limitations of the reference set.

## 10. Evidence and provenance

Every conclusion in the inventory must trace back to evidence:

- Source system and collector identity.
- Collection timestamp, source update timestamp, and validity interval.
- Query, API scope, region, subnet, or scan vantage point.
- Original asset ID and attributes used for matching.
- Status, verification result, and reason for change.
- Person or process confirming owner, environment, and criticality.
- Confidence level or verification-needed status.

Do not store credentials, tokens, or sensitive payload data in evidence. When preserving scan results or API responses, strip secrets and restrict access. Keep a change trail to explain why an asset was added, merged, reassigned, marked inactive, or excluded from scope.

## 11. Testing the discovery process

Testing discovery should verify both collection capability and data processing behavior:

| Test Case | Objective | Expected Result |
|---|---|---|
| Cloud scope | Remove a region or account from collector permissions. | System detects the coverage gap and reports the unread scope. |
| Permission failure | Revoke read permission for a resource type. | Error is logged; missing data is not treated as deleted assets. |
| Ephemeral workload | Create and delete a workload between two scan cycles. | Detected via appropriate events/APIs/telemetry, or polling limitation is documented. |
| Duplicate identity | Reinstall an agent or clone a hostname. | Two assets are not wrongly merged; identity history is preserved. |
| IP reuse | Assign the same IP to a different resource at another time. | Inventory preserves validity intervals and avoids owner confusion. |
| DNS stale record | Retain a record pointing to an endpoint that has changed. | Record is flagged stale or needs verification; endpoint is not assumed organization-owned. |
| Unknown asset | Add an endpoint outside CMDB within scan scope. | Generates a verification-needed finding with source and timestamp. |
| Decommission | Delete a resource per procedure. | Decommissioned status has evidence, not just a missing heartbeat. |
| Stale data | Stop a collector or delay synchronization. | Freshness alert triggers and data is not treated as current. |
| Owner mismatch | Change owner or team in the service catalog. | Change is reflected with provenance without overwriting history. |

Run active scans or intrusive queries only within approved scope. Tests must constrain rate, timeframe, and target systems to avoid unplanned load or production state changes.

## 12. Handling discrepancies and findings

When sources disagree, classify before modifying the inventory:

- **Missing asset:** evidence confirms existence, but the asset is absent from inventory.
- **False positive:** record is out of scope or not a real asset.
- **Duplicate:** multiple records represent the same asset.
- **Identity conflict:** the same ID or hostname is used by different assets.
- **Stale record:** attributes or status have expired.
- **Owner gap:** valid asset lacks a confirmed owner.
- **Scope gap:** collector lacks permissions or configuration to collect a required area.
- **Relationship gap:** asset is real, but relationships to services, data, or identities are unclear.

Each finding should record the asset, detection source, evidence, confidence, impact, remediation owner, verification deadline, and status. If ownership is uncertain, do not label an asset unauthorized based solely on name or IP; continue verifying ownership and contracts.

## 13. Integrating verification into operations

Embed discovery checks into lifecycle events:

- When creating new accounts, subscriptions, projects, clusters, or subnets.
- When adding domains, certificates, public IPs, load balancers, or API endpoints.
- When deploying services, containers, serverless functions, or databases.
- When granting vendor access, SaaS integrations, or service identities.
- When changing networks, DNS, owners, tags, or environments.
- When decommissioning assets or ending vendor contracts.
- Periodically to detect ownerless assets, stale data, and collectors losing permissions.

Automation should emit change events early and use periodic reconciliation to catch missed events. Do not rely solely on polling or an isolated event stream.

## 14. Common mistakes

| Mistake | Why It Is Dangerous | Improvement |
|---|---|---|
| Trusting one discovery source as complete | Every source has permission and scope limits. | Reconcile multiple sources and report per-source coverage. |
| Using IP as the unique ID | IPs can change or be reused. | Use stable IDs and validity intervals. |
| Treating missing heartbeat as deleted | Agents go offline or workloads run on schedules. | Verify via control plane, owner, and deployment status. |
| Auto-merging duplicate records | Two assets may share hostnames/IPs or aliases. | Use evidence-backed matching rules and preserve history. |
| Marking all ownerless assets as rogue | May be newly created or valid vendor assets. | Classify as unknown, verify scope and owner before deciding. |
| Omitting collection timestamps | Cannot tell if data is still current. | Store `observed_at`, `source_updated_at`, and freshness SLAs. |
| Using aggregate coverage without denominators | Hides scope boundaries and missed areas. | Report scope, sources, denominators, and measurement limits. |
| Deleting stale records | Loses history and masks unexpected asset disappearance. | Retain lifecycle history and inactive/stale states. |

## 15. Asset discovery verification checklist

- [ ] Scope covering accounts, regions, domains, subnets, environments, and asset types is defined.
- [ ] Permissions and health of each collector are verified.
- [ ] Multiple independent sources are reconciled according to each source's role and limits.
- [ ] Schema, asset ID, timestamp, owner, and status are normalized.
- [ ] Matching rules, duplicates, aliases, IP reuse, and asset relationships are controlled.
- [ ] Unknown assets, shadow IT, and vendor assets have a verification workflow.
- [ ] Coverage, precision, recall, freshness, owner coverage, and duplicate rate are clearly defined.
- [ ] Records have provenance, evidence, and appropriate confidence/status.
- [ ] Decommissioned, inactive, ephemeral, and unknown states are distinguished.
- [ ] Active scanning runs only within approved scope and windows.
- [ ] Tests cover permission gaps, stale data, IP reuse, duplicates, and new assets.
- [ ] Inventory updates are integrated with provisioning, change, and decommissioning.

## 16. Self-check

**Scenario 1:** An IP did not respond in the latest scan. Can the asset be removed from the inventory?

**Suggested answer:** Do not rely on a single scan. Check cloud state, DNS, agent telemetry, operating schedules, owner, and decommission status. Mark as inactive or needing verification while preserving history.

**Scenario 2:** The cloud API reports 1,000 resources, while the inventory contains 920. Can we conclude coverage is 92%?

**Suggested answer:** You can calculate 92% for that exact scope, timestamp, and resource types of the cloud source if the 920 records are accurately matched. Classify the 80 missing resources, verify collector permissions, and do not extrapolate this rate to the entire organization's assets.

**Scenario 3:** Two records share the same hostname and IP but have different cloud resource IDs. Should they be merged?

**Suggested answer:** Not yet. They could be a replacement asset over time, a clone, an autoscaling instance, or bad data. Inspect timestamps, account, region, instance ID, certificate/agent identity, and deployment relationships before merging.

**Applied exercise:** Select a cloud scope, subnet, or endpoint group. Collect inventory from at least three sources with distinct roles. Normalize IDs and timestamps, identify duplicate records, missing assets, owner gaps, and stale data. Calculate coverage for a clear scope, sample to verify recall, list discrepancies with provenance, and propose a discovery cadence suited to the asset lifecycle.

## Conclusion

Asset discovery verification ensures the inventory is trustworthy enough for attack surface management. It requires reconciling multiple sources, assigning stable asset identifiers, verifying owners and statuses, measuring coverage and freshness, maintaining provenance, and handling discrepancies under control. An inventory is only valuable when it reflects existing assets, ephemeral assets, entry points, and component relationships; therefore, verification must run continuously alongside system changes.
