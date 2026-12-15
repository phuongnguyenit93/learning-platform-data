# Inventory Freshness

An attack surface catalog reflects the system accurately only for a limited window. A new service can deploy in minutes, an API can be exposed via a gateway, a cloud account can spin up temporary hosts, or a vendor can change endpoints and integration permissions. If the catalog is not updated, security teams prioritize based on an outdated picture: new entry points may be missed, retired assets still counted as active, and documented controls may no longer hold true.

**Inventory freshness** is the degree to which information in the asset and attack surface catalogs is up to date, complete, and verifiable at the time of use. A record with a recent modification date is not necessarily fresh in reality. What matters is whether the data reflects the running state, comes from reliable sources, has explicit observation timestamps, and has been verified where needed.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, maintaining inventory freshness enables organizations to track changes across applications, APIs, hosts, cloud, identities, networks, and the supply chain. The goal is to catch drift early, prioritize inspecting potentially stale records, and ensure hardening decisions or scoped testing rely on sufficiently current information.

## 1. What Does Freshness Mean?

An inventory record can be evaluated across several dimensions:

- **Freshness:** information was observed or verified recently enough to match the asset's rate of change and risk level.
- **Completeness:** required fields and relationships are populated, such as owner, environment, exposure, identities, and dependencies.
- **Accuracy:** information matches actual state rather than being inferred from stale data.
- **Traceability:** knowing which source supplied the data, when it was collected, who verified it, and what evidence exists.
- **Consistency:** different sources do not exhibit unexplained contradictions, e.g., the CMDB marking a host stopped while cloud inventory shows the instance still running.

These dimensions are related but not interchangeable. A record updated today might still lack an owner; a complete record might hold an IP that changed last week; a fresh runtime source may accurately reflect machine state without knowing business function. Therefore, never rely solely on an updated-date field to conclude an inventory is trustworthy.

### Freshness Depends on Rate of Change

No single retention threshold fits every asset. An Internet-facing API can change with every release; a physical server in a controlled zone may change more slowly; a pod or container has a short lifetime; OAuth or IAM permissions can change the moment an application receives a new scope.

Verification frequency should be based on:

1. Rate of asset creation, modification, and retirement.
2. Reachability from the Internet, partners, or internal networks.
3. Data sensitivity and privilege level.
4. Connectivity to other systems and attack-path potential.
5. Ability to automatically collect reliable data.
6. Maximum duration the organization can tolerate an undetected change.

## 2. Why Does Inventory Become Stale Rapidly?

Changes can happen outside manual inventory workflows:

| Change Source | Examples | Risk to Inventory |
|---|---|---|
| Application releases | Adding API routes, enabling feature flags, changing hostnames | New endpoints lack records or owners |
| Cloud infrastructure | Provisioning VMs, load balancers, buckets, serverless functions, or security groups | New assets omit entry into CMDB |
| Containers and orchestration | Pods, nodes, services, or ingresses created automatically | Static catalogs fail to reflect current workloads |
| Identities | Adding service accounts, OAuth apps, roles, or token scopes | New permissions and access paths go unassessed |
| Networks | Opening ports, adding peering, changing routes or VPNs | Exposure shifts while old labels remain |
| Supply chain | Adding dependencies, runners, registries, or pipelines | Code and artifact entry points are missed |
| Third parties | Vendors changing APIs, certificates, regions, or sub-processors | Data flows and responsibilities no longer align |
| Asset lifecycle | Shutting down hosts, retiring APIs, terminating contracts | Residual assets or permissions remain marked active |
| Emergency procedures | Opening temporary privileges to handle incidents | Exceptions go unrevoked after work concludes |

Beyond real-world changes, inventories also go stale due to data issues: disconnected sync pipelines, stopped agents, failing collection APIs, narrowed inventory read permissions, bad ID mappings, or two sources updating at different times.

## 3. Distinguishing Update Time from Observation Time

Each record should distinguish at least three timestamps:

| Timestamp | Meaning |
|---|---|
| Last observed | Most recent time a technical source observed the asset or configuration |
| Last verified | Most recent time an authorized person or process verified critical information |
| Last changed | Most recent time actual state was detected to have changed |

Catalog sync timestamps and record modification timestamps can be added. These milestones distinguish a record merely re-synced from an asset actually re-inspected.

For example, the CMDB syncs at 09:00, yet the underlying cloud inventory was last collected three days ago. The CMDB row may bear today's timestamp while underlying cloud state remains outdated. If the system displays only the sync date, users easily misunderstand that the asset was verified today.

For fast-changing data, store observation history rather than overwriting with only the latest value. History answers when a configuration changed, which source detected it, and whether the change was approved.

## 4. Designing Freshness Policies by Asset Type

Policies must define collection cadence, verification cadence, alert thresholds, and actions when data is overdue. Start with the following groupings and tailor to the environment:

| Information Group | Example Sources | Appropriate Maintenance Approach |
|---|---|---|
| Cloud resources and network exposure | Cloud inventory, platform APIs, firewalls, and load balancers | Frequent automated collection and event detection for create/modify/delete |
| Application endpoints and APIs | Gateways, schemas, runtime telemetry, release pipelines | Update on every release and reconcile runtime on schedule |
| Hosts and devices | CMDB, EDR, endpoint management, hypervisors | Periodic state sync; verify owners and roles on schedule or upon change |
| Identities and permissions | IAM, SSO, OAuth, secrets management | Monitor permission changes near real-time where available; review permissions periodically by risk |
| Networks and connectivity | IPAM, DNS, firewalls, VPNs, service meshes | Collect after configuration changes and reconcile regularly |
| Third-party integrations | Vendor catalogs, tenant configs, contracts, and APIs | Update when scopes, data, endpoints, vendors, or responsibilities change |
| Dependencies and artifacts | SBOMs, package registries, CI/CD, and image registries | Update per build/release and monitor change/vulnerability advisories |

Do not apply an identical cadence to every field. For instance, dynamic IPs require frequent observation, whereas business owners may be verified quarterly or upon organizational changes. Administrative privileges and public endpoints must be tracked more closely than low-impact descriptive fields.

An actionable policy must answer:

- Which fields must be collected automatically?
- Which fields require owner confirmation?
- Which source is considered authoritative for each attribute?
- After how long without fresh data is a record marked `stale`?
- Who receives alerts and who is accountable for handling them?
- When a data source loses connectivity, what status does the inventory display?
- What evidence allows moving a record from `stale` back to `verified`?

## 5. Updating on Change Events

Periodic reviews catch missed changes, but many critical changes should trigger updates immediately when they occur. This shrinks the gap between actual change and inventory reflection.

### Events to Monitor

- Creation, deletion, or modification of hosts, VMs, container nodes, serverless functions, and cloud resources.
- Addition or removal of API routes, methods, hostnames, listeners, and webhooks.
- Changes to DNS, IPs, firewalls, security groups, routes, VPNs, or peering.
- Granting, modifying, or revoking roles, service accounts, OAuth scopes, tokens, and certificates.
- Changes to shared data, processing locations, or sub-processors.
- Addition of dependencies, packages, container images, runners, or pipeline permissions.
- Changes to owner, environment, classification, or lifecycle status.
- Opening temporary privileges, emergency changes, or out-of-process configurations.

### Sample Update Flow

~~~~mermaid
flowchart TD
    A["Change event from cloud, code, IAM, network, or vendor"] --> B["Ingest event and asset identifier"]
    B --> C["Reconcile with current inventory"]
    C --> D{"Change or drift detected?"}
    D -->|No| E["Save check timestamp and source"]
    D -->|Yes| F["Update record and history"]
    F --> G["Assess exposure, permissions, data, and owner"]
    G --> H{"Verification or action needed?"}
    H -->|Yes| I["Create owner task and alert"]
    H -->|No| J["Record rationale and evidence"]
    I --> K["Verify post-remediation"]
    J --> L["Inventory reflects new state"]
    K --> L
    E --> L
~~~~

The diagram describes a general workflow. Organizations can feed events from cloud audit logs, source control, CI/CD, IAM, and change management systems into a centralized update stream.

## 6. Reconciling Multiple Sources and Handling Drift

A single source usually observes only part of the system. Define the authoritative source for each information type and how to resolve conflicts across sources.

| Attribute | Preferred Authoritative Source | Cross-Check Source |
|---|---|---|
| Cloud instance state | Cloud control plane / inventory API | CMDB, EDR, network telemetry |
| Active serving endpoints | API gateway, load balancer, runtime discovery | API specification, source code, WAF logs |
| Business owner | CMDB or designated service management system | Product teams, change records |
| Technical owner | Service catalog or CMDB | CODEOWNERS, operations team, on-call |
| Identity permissions | IAM / identity provider | Cloud audit logs, token-consuming applications |
| Network exposure | Firewalls, routing, load balancers, and cloud network configs | Connection observation from authorized test zones |
| Software components | Build manifests, SBOMs, and artifact registries | Repositories, running images |
| Vendor relationships | Integration catalog and tenant configuration | Contracts, service documentation, and vendor confirmation |

When discrepancies occur, do not automatically pick the newest value if that source lacks authority for the attribute. For example, network logs can prove an IP generated traffic, yet are insufficient to establish business ownership. The CMDB may know the owner, yet is insufficient to prove a host is still running.

Discrepancy-handling workflow:

1. Record two or more conflicting values with sources and timestamps.
2. Identify the authoritative source for the disputed attribute.
3. Check sync latency, collection scope, and potential missing data from sources.
4. Assign an owner to verify if the drift affects permissions, data, or operations.
5. Update the verified value, preserving history and decision rationale.
6. Fix integration pipelines if drift recurs due to sync or mapping bugs.

Do not delete records solely because a source stops seeing an asset. The asset may be temporarily offline, an agent broken, or collection APIs lacking read rights. Statuses should clearly distinguish "not observed", "verifying", "inactive", and "retired" to avoid turning missing data into wrong conclusions.

## 7. Detecting Stale Records and Inventory Gaps

A record should carry clear freshness statuses. For example:

| Status | Meaning | Action |
|---|---|---|
| Current | Observed or verified within applicable threshold | Continue monitoring |
| Due for review | Approaching verification deadline | Place in review queue |
| Stale | Past freshness threshold or missing required observations | Alert owner and require verification |
| Conflicting | Sources show inconsistent information | Investigate sources and update evidence |
| Unmanaged | Discovered but lacking owner or canonical record | Create record and assign owner |
| Not observed | Source no longer observes it; unclear if retired | Verify state before closing |
| Retired | Confirmed decommissioned with permissions/resources handled | Retain history and check for residual assets |

Signals indicating staleness:

- `Last observed` or `last verified` exceeds the asset group's threshold.
- Data sources fail to sync or agents stop reporting within the expected interval.
- Hostname, IP, owner, endpoint, or role changed without updating the record.
- Active assets in cloud or runtime absent from the canonical inventory.
- Record states active while runtime sources confirm deletion or shutdown.
- Owner no longer belongs to the accountable team or lacks contact channels.
- Endpoint receives new traffic without description, owner, or permission assessment.
- Temporary exceptions past expiration dates.

A freshness signal indicates a need for verification, not automatically an intrusion finding. However, public or high-privilege assets losing observation telemetry for extended periods warrant prioritized investigation.

## 8. Measuring Inventory Freshness

Metrics should show teams which scopes are reliable, where data is missing, and how fast drift is resolved. Useful metrics include:

| Metric | Interpretation |
|---|---|
| Current record rate | Records within freshness threshold divided by total active in-scope assets |
| Confirmed owner rate | Records with valid business/technical owners over total assets needing owners |
| Sourced and timestamped rate | Records with clear data source and observation timestamp |
| Unmanaged asset count | Active discovered assets lacking records or owners |
| Conflicting record count | Records with unresolved cross-source conflicts |
| Time to detect changes | Duration from actual change to inventory reflection |
| Time to resolve stale records | Duration from overdue threshold to verification or remediation |
| Overdue exception rate | Unclosed exceptions past expiration over total open exceptions |
| Source sync success rate | Successful collection runs over total scheduled runs |

For example, if 1,000 assets are active and 920 records were verified within freshness thresholds, the current rate is 92%. That number does not mean the remaining 8% pose equal risk. Segment by exposure, permissions, data, and criticality to decide where to act first.

Avoid targeting percentage growth alone. Automatically marking every record `current` upon a successful sync inflates metrics without reflecting whether the data is true. Definitions must specify accepted verification methods and denominator scope.

## 9. Assigning Accountability and Handling Overdue Data

Each record needs an owner responsible for the accuracy of business and technical facts. The security team can coordinate standards and tracking, yet cannot independently confirm the function or state of every asset.

Common division of responsibilities:

- **Asset owner:** confirms purpose, criticality, environment, and usage status.
- **Technical owner:** confirms endpoints, configurations, permissions, dependencies, and deployment status.
- **Platform/cloud/network team:** supplies runtime data and verifies infrastructure and connectivity.
- **Identity team:** verifies accounts, roles, scopes, tokens, and identity lifecycles.
- **Security team:** defines freshness standards, evaluates exposure, tracks exceptions, and coordinates remediation.
- **Vendor/partner owner:** verifies data, permissions, endpoints, and accountability at third-party boundaries.

When a record is overdue, the workflow should include:

1. Alerting the owner with fields needing verification and current data sources.
2. Setting a deadline commensurate with risk level.
3. Requiring value updates or confirmation that info remains accurate.
4. Saving evidence and verifier identity.
5. Escalating if no response arrives or critical risk is found.
6. Closing the alert only after verified confirmation or validated remediation.

If no owner can be identified, assign interim responsibility to the corresponding platform or service management team to locate an owner. Never allow unowned records to linger indefinitely.

## 10. Integrating Freshness into Engineering Workflows

To avoid relying on manual reminders, embed inventory updates into asset creation and change workflows.

### Application Development and Releases

- Require API specifications or route manifests to update alongside code changes.
- Diff endpoint lists before and after each release.
- Record hostnames, versions, gateway routes, and owners upon deployment.
- Evaluate new endpoints or permission changes before opening to production.
- Mark legacy endpoints `deprecated`, track dependencies, and verify upon removal.

### Cloud and Infrastructure

- Ingest resource create, modify, and delete events from the control plane.
- Link resource IDs to CMDB and owners immediately upon provisioning.
- Reconcile IaC against running configurations to detect drift.
- Update the inventory whenever network exposure, IAM roles, or public addresses change.
- Check for residual disks, snapshots, IPs, and identities when retiring hosts.

### Identities and Permissions

- Track changes to roles, groups, OAuth scopes, service accounts, and federation.
- Store owners, purposes, and expirations for special privileges.
- Review permissions on schedule and when applications or vendors change.
- Update relationships between identities and the assets they can access.

### Supply Chain and Third Parties

- Update SBOMs and dependencies per build or release.
- Track artifact sources, registries, runners, and deployment permissions.
- Record when vendors change APIs, regions, certificates, or sub-processors.
- Re-evaluate data and permissions when adding integrations or expanding usage scope.

## 11. Real-World Example: Detecting a New Endpoint After Release

A development team releases a new version of a customer service. The release adds an endpoint for downloading reports and a new worker reading data from storage. The deployment pipeline succeeds, yet the inventory is not updated because the release workflow checks only code and deployment status.

The next day, reconciling the API gateway against the inventory catches an unrecorded route. Cloud inventory also reveals the new worker carrying a workload identity. The freshness workflow executes:

| Finding | Needs Verification | Required Inventory Outcome |
|---|---|---|
| Report-download route appears at gateway | Owner, callers, method, data, and access permissions | Endpoint record with exposure, controls, and verification date |
| New worker appears in cloud | Host/workload, owner, image, and environment | Asset record and relationship to endpoint |
| New workload identity issued | Scope, resources, lifetime, and rationale | Identity record linked to worker |
| Worker reads object storage | Bucket, prefix, data types, and actual permissions | Data-flow relationship and permission controls |
| No owner confirmed for reporting | Accountable team and business purpose | Owner assigned and verified |

The development team confirms the route belongs to the reporting service; the platform team verifies the worker and permissions; the security team assesses exposure and data scope. The inventory is updated with discovery source, observation timestamp, and evidence. If the worker's permissions exceed requirements, the team narrows them and re-verifies. Afterward, the pipeline adds an endpoint-manifest diff step so future releases emit automatic update events.

This example shows freshness delivers value when it catches gaps between deployed reality and security records, then converts those gaps into owner-backed verification.

## 12. Managing Exceptions and Data Source Limits

Automated collection or verification of every attribute is not always possible. Legacy devices may lack agent support; vendors may supply only periodic reports; isolated systems may not emit continuous telemetry.

For each exception, record:

- Affected assets or record groups.
- Data fields or sources unable to update.
- Technical or business rationale.
- Risk from missing data and impact on security decisions.
- Compensating controls, such as manual verification, network segmentation, or monitoring at connection boundaries.
- Approver, owner, and expiration date.
- Conditions for closing or re-evaluating the exception.

If a collection source fails, display a data-unavailable or overdue status. Never maintain `current` status indefinitely by default. When the source recovers, re-collect, compare the missed window, and investigate changes that may have occurred.

## 13. Self-Check List

Before considering inventory freshness managed, verify:

1. Does each asset group have freshness thresholds suited to its change rate and risk level?
2. Do records distinguish `last observed`, `last verified`, and `last changed`?
3. Is an authoritative source defined for each attribute?
4. Do events from code, cloud, IAM, networks, and vendors trigger updates?
5. Is declared data reconciled against runtime state?
6. Do `stale`, `conflicting`, `unmanaged`, and `not observed` records have distinct statuses?
7. Do owners receive alerts, deadlines, and clear closure criteria?
8. Do freshness metrics define denominators and accepted verification types?
9. Do exceptions have owners, compensating controls, and expiration dates?
10. Is there evidence that the inventory is updated after changes and remediations?

If any question cannot be answered, record the asset group, missing sources, accountable person, and resolution deadline. A reliable inventory must reflect system state freshly enough to support decisions, surface uncertainties, and retain evidence for independent inspection.
