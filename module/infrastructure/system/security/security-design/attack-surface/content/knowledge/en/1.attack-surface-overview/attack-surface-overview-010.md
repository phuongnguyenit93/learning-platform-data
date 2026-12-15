# Attack Surface Changes Over Time

An attack surface is the collection of assets, interfaces, identities, data flows, and connection points through which an actor can interact with a system or impact its confidentiality, integrity, and availability. This surface is not static. It changes when organizations ship new releases, add integrations, open network ports, grant permissions, migrate data to the cloud, switch vendors, or retire a service.

Therefore, an inventory that is accurate when created can become inaccurate after just one deployment. Attack surface governance must track both **current state** and **changes between points in time**, then determine which changes introduce new attack possibilities or heighten risk.

This lesson focuses on recognizing, assessing, and managing that drift across applications, APIs, cloud infrastructure, identities, networks, and the supply chain.

## 1. Why Does the Attack Surface Always Fluctuate?

A modern system typically consists of many components with varying lifecycles and rates of change. Some changes are intentionally made by humans; others arise automatically from platforms or third parties.

| Change source | Example | Potential impact |
|---|---|---|
| Application development | Adding an admin page, API endpoint, file upload feature, or webhook | New entry points appear; authentication and data handling change |
| Deployment and configuration | Opening ingress, changing security groups, enabling debug, creating preview environments | Previously internal services may become reachable from the Internet |
| Cloud and containers | Autoscaling, ephemeral workloads, serverless functions, new clusters | Assets appear and vanish rapidly, easily missed in manual inventories |
| Identity and permissions | Creating service accounts, adding roles, changing IAM policies, employee departures | Access rights or pivot paths across systems shift |
| Data and integrations | Connecting SaaS, adding buckets, modifying pipelines, sharing data with partners | New data flows and trust boundaries emerge |
| Supply chain | Upgrading library versions, adding packages, changing base images or vendors | Dependencies and external risk sources change |
| DNS and certificates | Adding subdomains, changing records, issuing certificates, dropping old domains | Creates or leaves behind reachable hostnames even when original services stopped |
| Operations and incident response | Opening temporary access, spinning up troubleshooting hosts, altering network routes | Temporary configs may persist longer than intended |

Not every change increases risk. Adding a control, closing an endpoint, or narrowing permissions can shrink the attack surface. The objective is to recognize **what changed, whether that change was expected and approved, and what its security implications are**.

## 2. Viewing the Attack Surface as a Stateful Lifecycle

An asset's lifecycle can be described by the following states:

1. **Created:** a resource, account, endpoint, or dependency is provisioned.
2. **Configured:** network settings, identity, authentication, logging, encryption, and ownership are applied.
3. **Put into use:** the asset connects to users, the Internet, internal systems, or data.
4. **Modified:** version, configuration, permissions, location, owner, or dependency relationships change.
5. **Deprecated:** a feature or resource is marked as no longer serving business needs.
6. **Decommissioned and verified:** endpoints closed, permissions and credentials revoked, DNS records and integrations handled, data archived or deleted per policy.

"Deprecated" status does not equate to "removed from the attack surface." A powered-off VM can still leave behind disks containing data, snapshots, access keys, DNS records, or service accounts. A legacy API may no longer be called by the main UI yet remain directly reachable. End-of-life is complete only after related access points and dependencies have been checked.

Specifically, ephemeral resources in the cloud may exist for minutes or hours. If inventorying occurs only monthly, an organization can miss their entire lifecycle. Creation, modification, and deletion events must be recorded, with history retained long enough for investigation when needed.

## 3. Types of Changes to Monitor

### 3.1. Asset and Entry Point Changes

Monitor hostnames, IP addresses, ports, listeners, applications, APIs, admin portals, upload portals, webhooks, and public services. When a new asset appears, determine its owner, environment, purpose, allowed access sources, and data the asset can touch.

When an asset disappears from an inventory source, verify it was genuinely retired. Do not automatically assume a resource missing from a new scan proves all access paths are closed.

### 3.2. Configuration and Reachability Changes

An application can acquire a new attack surface without any code changes if configurations shift. Examples:

- A security group permits access from all addresses instead of only the management network.
- A bucket switches from private to public.
- An admin port is exposed to the Internet.
- A test environment is populated with data closely resembling production data.
- An API gateway bypasses authentication for a newly added route.

Compare actual configurations against approved baseline configurations. Infrastructure as Code (IaC) shows desired state in code; the running system shows actual state. The two states can diverge due to manual edits, deployment bugs, or automated platform mechanisms.

### 3.3. Identity and Permission Changes

User accounts, service accounts, roles, groups, access keys, and trust relationships can all open additional paths into the system. Track:

- New identities created, activated, or federated with external identity providers.
- Permissions added, broadened, or assigned at wider scopes.
- Cross-account or cross-tenant access permissions established.
- Keys, tokens, certificates, or credentials created, rotated, or revoked.
- Accounts lacking owners or inactive yet retaining permissions.

A small permission change can carry huge impact if that identity can reach sensitive data or create additional identities.

### 3.4. Data Flow and Trust Boundary Changes

When a system starts sending data to a SaaS tool, calling a partner API, or allowing a workload to access a new database, trust boundaries change. Record what data passes through, source and destination, protocol used, identity making the connection, whether data is sensitive, and which controls protect the flow.

Do not monitor only network connections. A service might open no inbound ports yet still create risk via outbound connections, webhooks, repository access rights, or shared tokens.

### 3.5. Software and Supply Chain Changes

A dependency upgrade can change executed code, process privileges, network behavior, or components packaged into an image. Track new packages, versions, download sources, base images, plugins, pipeline actions, and CI/CD runner permissions. When a dependency is removed, verify it is also no longer referenced in active images, artifacts, or build processes.

## 4. Building Change Detection Mechanisms

An effective process typically combines three types of signals:

- **Declarative signals:** IaC, standard configurations, service catalogs, architecture diagrams, API records, and change requests. These describe intended state.
- **Operational signals:** cloud audit logs, deployment events, DNS changes, certificates, firewalls, gateways, identity platforms, containers, and monitoring systems. These reflect what occurred.
- **Discovery signals:** asset inventories, endpoint observation, authorized-scope service scans, subdomain discovery, and dependency inventories. These uncover existing assets not yet declared.

No single source guarantees completeness. For example, a CMDB might not yet reflect newly provisioned resources; IaC might omit manual edits; a network scan might miss short-lived endpoints. Cross-reference multiple sources and retain evidence provenance for each asset.

### 4.1. Establishing a Baseline

A baseline is a snapshot of verified state at a point in time. A baseline should minimally describe:

| Attribute | Question to answer |
|---|---|
| Asset identifier | Which asset is this? Is there a stable identifier for reconciliation across observations? |
| Type and environment | Application, API, server, bucket, account, or dependency? Dev, test, or production? |
| Owner | Which team or individual is accountable? |
| Location and scope | In which cloud account, tenant, cluster, network, or region does it reside? |
| Reachability | Who or which system can access it? Is there public exposure? |
| Identity and permissions | Which authentication mechanism is used? Are there special roles or privileges? |
| Data and dependencies | What data types does it process? Which systems does it connect to? |
| Lifecycle | When was it created, last seen, expected to expire, or decommissioned? |
| Evidence source | Discovered from IaC, audit logs, CMDB, or which discovery activity? |

Abbreviated example record:

~~~json
{
  "asset_id": "api-orders-prod",
  "type": "api",
  "environment": "production",
  "owner": "team-orders",
  "exposure": "internet",
  "authentication": "oauth2",
  "data_classification": "confidential",
  "dependencies": ["identity-provider", "orders-db"],
  "lifecycle": "active",
  "first_seen": "2026-10-12T08:00:00Z",
  "last_seen": "2026-11-28T09:30:00Z",
  "source": ["api-gateway", "service-catalog"]
}
~~~

This illustrates data structure, not a mandatory schema for every organization. What matters is that asset identifiers can be reconciled, fields carry consistent semantics, and every finding has clear provenance.

### 4.2. Comparing State Over Time

For each cycle or event, compare the new state against the latest baseline to classify:

- **New:** newly discovered asset or entry point.
- **Changed:** security-relevant attributes altered, such as exposure, permissions, owner, or dependencies.
- **Removed:** asset no longer observed or accompanied by retirement evidence.
- **Unchanged:** no significant changes observed.
- **Unknown:** insufficient data to conclude, e.g., an inventory source experienced an outage.

Treat "Removed" classifications cautiously. If a data source stops sending logs, results can look as though an asset vanished. Before closing a record, check status from an independent source or formal decommissioning event.

To avoid generating false alerts, normalize identifiers. A workload may appear under different names or IP addresses across deployments. Conversely, two distinct assets may share an IP or hostname behind a proxy. Combine platform IDs, accounts, regions, resource types, and service relationships when reconciling.

## 5. Evaluating the Risk Level of Changes

Not every change requires urgent action. Prioritize based on the likelihood a change creates a usable attack path and the damage if that path is exploited.

Evaluate each change across these dimensions:

| Dimension | High attention warranted when |
|---|---|
| Exposure level | Asset transitions from internal to Internet or opens to broad unknown sources |
| Exploitability | Service has known weaknesses, weak configuration, or lax authentication mechanisms |
| Privileges and propagation | Identity holds admin rights, accesses multiple accounts, or can mint additional permissions |
| Data sensitivity | Asset handles personal data, trade secrets, or credentials |
| Attack path reachability | It is possible to traverse from the new entry point to critical assets via existing connections |
| Lack of governance | No owner, no approval, no logging, or unclear purpose |

For example, a new public endpoint processing sensitive data with weak authentication generally requires higher priority than an internal test server holding no critical data. An IAM permission change can be especially severe if it allows reading secrets, altering pipelines, or deploying code to production.

Assess **attack paths**, not merely individual assets. An API may look well protected in isolation, yet if its token can read CI/CD secrets and those secrets allow accessing a cloud account, the entire chain must be assessed. Combining the entry point, identity, permissions, data, and new dependencies reveals actual risk.

An internal scoring rubric can assist prioritization, provided criteria and weights are agreed upon, calibrated to the environment, and not treated as exact exploitation probabilities. Changes exposing sensitive data, opening administrative privileges, or creating direct paths to critical systems require immediate handling per organizational incident procedures.

## 6. Workflow for Handling a Notable Change

An attack surface change management process can follow these steps:

1. **Detect:** receive events from cloud, CI/CD, identity systems, DNS, gateways, inventory tools, or discovery activities.
2. **Reconcile:** identify the associated asset, prior state, data source, and change timestamp.
3. **Verify:** check whether the change actually occurred, falls within authorized scope, and has a corresponding request/approval.
4. **Assess:** determine affected exposure, data, permissions, dependencies, trust boundaries, and attack paths.
5. **Assign accountability:** route the finding to the service owner or appropriate control team with evidence and a remediation deadline.
6. **Remediate:** close unneeded entry points, narrow permissions, fix configurations, update dependencies, add authentication, or adjust data flows.
7. **Post-remediation verification:** confirm the live state changed as intended; update the baseline and asset record.
8. **Learn and improve:** if the change was unintended, trace the root cause in deployment workflows, operational permissions, IaC controls, or vendor management.

If a finding indicates active system compromise or potential credential exposure, escalate to the appropriate incident response process. Never wait for the next periodic inventory cycle to address a live hazardous access path.

## 7. Example: A Preview Environment Accidentally Exposed to the Internet

A development team spins up a preview environment to test a new version of the order service. The pipeline automatically provisions a new hostname and deploys the app to the cloud. Default network configuration for this environment allows public access. The app uses a service token permitted to read data from the test system.

Relying solely on monthly asset catalogs, the preview environment might never appear in the list. A change-tracking process detects:

- Creation events for a new workload and hostname from the cloud platform or pipeline.
- A new endpoint reachable from the Internet.
- The service identity attached to the workload and the permissions it holds.
- Outbound connection flows from the preview to the test data system.
- Missing owner metadata or automatic expiration timestamp.

The security team verifies this is a valid preview environment, but public exposure was outside the approved design. The development team restricts access via authentication or allowed networks, narrows token permissions, audits data in the environment, and sets an automatic teardown timer. After fixes, the team retests the endpoint externally, verifies effective permissions, and updates the asset record.

The lesson here is that a change may be valid from a development standpoint yet still expand the attack surface unexpectedly. Tracking asset lifecycle, exposure, and identities concurrently enables earlier detection.

## 8. Tracking Governance Effectiveness

Metrics should reflect the ability to see and handle changes rather than merely counting assets or alerts.

- **Inventory coverage:** percentage of critical assets with owners, environments, exposure levels, and evidence sources.
- **Time to detect changes:** elapsed time from when a change occurs to when systems record it.
- **Time to verify and triage:** time needed to determine whether a change is valid and route it to the right owner.
- **Time to remediate:** handling duration segmented by risk level.
- **Unowned assets:** active assets lacking an accountable team.
- **Out-of-band configuration changes:** live state diverging from declared or approved configurations.
- **Residual assets:** endpoints, accounts, secrets, DNS records, or resources persisting after a service is declared retired.

Analyze trends by environment, owning team, and change type. Rising alert volumes can reflect better detection coverage; inspect true-positive rates, handling times, and remaining risky access paths before concluding effectiveness is declining.

## 9. Common Mistakes

- **Inventorying only in batches:** missing short-lived workloads, permission edits, and new endpoints between inspections.
- **Trusting IaC completely:** missing manual edits or platform-generated configurations.
- **Assuming disappeared assets are retired:** leaving behind DNS, snapshots, secrets, service accounts, or federated permissions.
- **Monitoring only inbound:** overlooking outbound connections, webhooks, tokens, repository access rights, and paths through intermediary services.
- **Counting only asset totals:** failing to capture exposure, data sensitivity, privileges, and attack-path chaining potential.
- **Failing to assign owners:** findings persist because no one is accountable for remediation.
- **Scanning outside authorized scope:** causing disruption or unapproved activity. Discovery requires clear scope, timing, and impact limits.

## 10. Practical Checklist

When evaluating a change that may affect the attack surface, ask:

- [ ] Which asset, endpoint, identity, or dependency was just created, modified, or retired?
- [ ] From which source and at what timestamp was the change detected?
- [ ] Does actual state match expected configuration and approvals?
- [ ] From where, by whom, and through which authentication mechanism can the asset be accessed?
- [ ] Which data passes through the asset and which trust boundaries changed?
- [ ] Do new permissions allow accessing other assets or expanding attack paths?
- [ ] Are there a clear owner and remediation deadline?
- [ ] After remediation, was live state re-verified and the baseline updated?
- [ ] If an asset was deprecated, were related DNS, secrets, permissions, snapshots, and integrations handled?

The attack surface moves alongside the system. A strong governance program maintains provenance-backed inventories, detects changes early enough, assesses impact along attack paths, and verifies remediation against live state. When these activities integrate into development and operations lifecycles, organizations can prioritize hardening in the right places, test within authorized scope, and catch change-induced risks early.
