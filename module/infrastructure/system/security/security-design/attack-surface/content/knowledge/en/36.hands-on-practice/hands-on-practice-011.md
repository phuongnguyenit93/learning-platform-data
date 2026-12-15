# Establishing an Attack Surface Baseline

## Context

An organization cannot manage its attack surface without knowing which systems exist, where interaction points lie, who owns them, and how they connect. Disjointed asset lists go stale rapidly: DNS may still point to retired services, cloud resources get created outside formal workflows, new APIs appear after deployments, or service accounts retain privileges long after workloads are deleted.

An attack surface baseline is a versioned record of assets, interaction points, trust boundaries, access paths, and exposure states within a defined scope at a specific point in time. A baseline tells the organization its observed state, enables change comparison over time, uncovers unmanaged assets, and measures the impact of attack surface reduction efforts.

A baseline is not a one-off scan or a flat list of public IPs. It must combine data from DNS, cloud, networks, applications, API gateways, identities, CI/CD, containers, data stores, and vendors. Every entry requires a source, timestamp, owner or unknown status, and verifiable evidence. When baselines are updated under change control, teams can distinguish legitimate changes from drift or unintended exposures.

## Expected Outcomes

After this hands-on practice, learners can:

- Define the scope and purpose of an attack surface baseline.
- Collect data from multiple authorized sources and normalize it into a unified inventory.
- Record assets, interaction points, owners, exposure, trust boundaries, and dependencies.
- Produce a versioned snapshot with evidence, assumptions, and exceptions.
- Compare baselines over time to detect new, changed, and disappeared assets.
- Establish workflows for approval, updates, and drift monitoring.

## 1. What Does a Baseline Contain?

A useful baseline captures three layers of information:

**Assets:** systems, applications, APIs, hostnames, IPs, cloud resources, devices, data stores, accounts, workloads, pipelines, and third-party services.

**Interaction points and relationships:** ports, protocols, endpoints, reachable identities, data flows, trust boundaries, network connections, API dependencies, and vendor relationships.

**Governance state:** owners, purpose, environment, criticality, data classification, exposure, authentication method, lifecycle status, discovery source, observation timestamp, and approved exceptions.

Distinguish two baseline forms:

| Form | Description | Question Answered |
|---|---|---|
| Observed baseline | Actual state collected and verified at snapshot time | Which assets and access points exist right now? |
| Approved security baseline | Organization-approved target state, including permitted exposures and mandatory controls | How should assets be exposed and protected? |

Never treat the existing state as an approved secure state. If a management port is publicly open without an exception, the observed baseline must faithfully record that fact; the approved security baseline must show that this configuration is disallowed or requires additional controls.

## 2. Defining Scope Before Collection

Clearly state the system or business unit covered by the baseline. Scope should specify:

- System name, purpose, owners, and environments.
- Domains, DNS zones, network ranges, cloud accounts/projects/subscriptions, and tenants.
- In-scope applications, APIs, devices, workloads, data stores, and pipelines.
- User identities, privileged accounts, machine identities, and third parties with access.
- Data flows, connections, and trust boundaries to map.
- Authorized data sources, collection timestamp, and accountable individuals.
- Out-of-scope items, uninventoryable dependencies, and remaining assumptions.

Anchor scope in ownership records, contracts, inventories, and administrative authority. Execute discovery or active probing only within organization-authorized boundaries. For vendor assets, rely on authorized data and admin interfaces; never scan external systems without proper scope and consent.

A strong baseline can start with a small system and expand incrementally. Critically, state what is covered and what remains unexamined so readers do not mistake partial coverage for a complete inventory.

## 3. Collecting Data from Multiple Sources

No single source sees the entire attack surface. Combine sources to expose discrepancies:

| Source | Data Provided | Points to Reconcile |
|---|---|---|
| DNS and registrar | Zones, hostnames, A/AAAA, CNAME, MX, NS, TXT, delegations | Target assets, owners, stale or dangling records |
| Digital certificates | Domains, SANs, issuers, validity periods, issuance history | Uninventoried hostnames, public services |
| EASM and authorized discovery | IPs, ports, services, banners, Internet-facing changes | Unregistered assets, new ports or endpoints |
| Cloud control plane | Accounts, resources, network rules, load balancers, storage, IAM | Out-of-IaC resources, public exposure, excess privileges |
| Network and firewalls | Subnets, routes, security groups, VPNs, proxies, connection flows | Trust boundaries, internal and partner paths |
| API gateway and service registry | APIs, routes, versions, consumers, authentication, quotas | New endpoints, legacy APIs, unowned routes |
| Identity provider and IAM | Users, groups, roles, service principals, federation, credentials | Unused identities, broad privileges, external links |
| CI/CD and artifact registries | Repositories, runners, pipelines, images, packages, secret references | Paths to production, dependencies, shared runners |
| Containers and orchestration | Clusters, namespaces, workloads, ingresses, service accounts | Public services, workload permissions, images, secrets |
| Data platforms | Databases, buckets, queues, backups, exports, data flows | Public data stores, copies, export paths |
| CMDB and service catalogs | Owners, purpose, environments, lifecycles, dependencies | Unowned assets or stale metadata |
| Vendors and SaaS | Tenants, integrations, webhooks, OAuth apps, partner accounts | Third-party permissions, callback endpoints, shared data |

For each source, record system name, extractor, usage authorization, extraction timestamp, scope, filters, and limitations. If a source covers only production or only registered assets, note that explicitly to prevent false completeness assumptions.

## 4. Normalizing and Consolidating Inventory

Sources may refer to the same asset by differing hostnames, IPs, cloud resource IDs, or service names. Establish stable identifiers and linking rules. For instance, a public API may appear as a DNS name, a load balancer, a cloud resource, and an API gateway entry; these are related entities rather than necessarily the same record.

A minimal schema may include:

| Field | Meaning |
|---|---|
| `asset_id` | Stable internal ID |
| `asset_type` | Application, API, hostname, IP, workload, identity, data store, vendor, etc. |
| `name` | Human-readable name or technical identifier |
| `environment` | Production, staging, development, test, or lab |
| `owner` | Responsible individual/team; use `unknown` if unassigned |
| `business_service` | Supported business service or process |
| `exposure` | Public, partner, internal, restricted, or isolated |
| `trust_boundary` | Boundaries across which the asset communicates or transfers privileges |
| `authentication` | Enforced authentication mechanism |
| `authorization` | How actions and resources are constrained |
| `data_classification` | Types of data processed or stored |
| `dependencies` | Related assets, services, and vendors |
| `source` | Data source and evidence reference |
| `first_seen` / `last_seen` | First and most recent observation timestamps |
| `lifecycle_state` | Planned, active, deprecated, retiring, or retired |
| `exception_id` | Approved exception ID, if any |

Normalize domains to lowercase and standardize identifiers per asset type. For IPs, retain address and subnet details; avoid using IPs as sole IDs if addresses change or are reused. For cloud, prefer stable resource IDs within account and region scope. For identities, link to the identity provider's object ID.

During consolidation, preserve the origin of every attribute. If two sources conflict on ownership or status, never silently pick one value. Flag for verification, retain both sources, and assign a task to the authoritative owner.

## 5. Recording Exposure and Trust Boundaries

For each asset, determine who can access it and from where. Use consistent labels:

- **Public:** directly reachable from the Internet.
- **Partner:** restricted to partner networks, accounts, or integrations.
- **Internal:** reachable only from internal networks or identities.
- **Restricted:** limited to specific groups, devices, identities, or flows.
- **Isolated:** no routine network connectivity; accessed only under special procedures.

Labels describe only access tiers; record concrete conditions such as ports, protocols, sources, identities, scopes, and gateways. A service labeled `Internal` can still be reached via overprivileged workloads or peering connections.

Map trust boundaries among the Internet, edge, application network, data zones, management plane, identity providers, CI/CD, and vendors. Mark which flows carry data, which carry identities or privileges, and which components can invoke others. Link segments into attack paths wherever a chain can lead an adversary to critical assets.

```mermaid
flowchart LR
    U[Internet / Customers] -->|HTTPS| E[Edge / WAF]
    E -->|API request| A[API Gateway]
    A -->|Service identity| S[Order Workload]
    S -->|Scoped role| D[(Customer Database)]
    P[CI/CD Pipeline] -->|Deploy identity| S
    I[Identity Provider] -->|Admin federation| M[Cloud Management]
    M -->|Management API| E
    V[Email SaaS] <-->|Webhook / API| A
```

Diagrams must reflect the actual system, not just the aspirational diagram. Clearly annotate unverified flows and owners needed for confirmation.

## 6. Verifying Assets and Handling Uncertain Data

Discovery can yield false positives or incomplete data. For each new asset, check multiple independent pieces of evidence where possible: cloud resource IDs, authoritative DNS records, gateway configs, certificates, access logs, owner confirmations, or change records.

Classify outcomes:

| Status | Meaning | Next Action |
|---|---|---|
| Verified | Sufficient evidence confirms asset and status | Include in verified baseline |
| Provisional | Credible signals exist, verification incomplete | Keep in pending list; assign owner to verify |
| Duplicate | Same asset already recorded under another ID | Link records and preserve origins |
| False positive | Hit does not represent an in-scope asset | Record rationale and exclusion evidence |
| Unknown owner | Real asset lacking an identified owner | Create assignment task and escalate if high exposure |
| Out of scope | Outside approved scope | Record source and reason; do not test further |

Do not delete an asset merely because its owner is unknown. An unowned public asset is a governance gap requiring remediation. Do not mark an asset as a false positive merely because it is absent from the CMDB; absence from the CMDB may be the exact gap requiring investigation.

## 7. Creating Versioned Baseline Snapshots

Once data is sufficiently normalized and verified, produce a snapshot containing:

- Baseline ID, version, timestamp, and scope.
- Author, reviewer, and approver.
- Data sources, collection timestamps, and coverage limits.
- Asset counts by type, environment, exposure, and verification state.
- Lists of assets, interaction points, dependencies, and trust boundaries.
- Risk findings, unknown owners, provisional records, and exceptions.
- Integrity hash or verification mechanism if supported by storage.
- Links to raw evidence and change history.

Store snapshots in an access-controlled, versioned repository. Only authorized stewards should modify approved baselines. Changes must tie to commits, tickets, or audit events showing who altered which fields and why.

Example baseline metadata:

```yaml
baseline_id: ASB-COMMERCE-2026-11
version: 1
scope:
  system: commerce-platform
  environment: production
  domains:
    - example.invalid
  cloud_accounts:
    - commerce-prod
collected_at: "2026-11-28T10:00:00+07:00"
sources:
  - dns-inventory
  - cloud-resource-inventory
  - api-gateway-catalog
  - identity-provider
  - cmdb
coverage:
  assets_verified: 42
  assets_provisional: 3
  unknown_owners: 2
approval:
  state: pending-review
  owner: platform-security
```

This is a structural example. Populate real values from the approved scope; never use placeholder domains in production configs.

## 8. Creating a Sample Asset List

An illustrative baseline excerpt might look like:

| Asset ID | Asset | Type | Exposure | Owner | Data / Privileges | Status |
|---|---|---|---|---|---|---|
| AST-001 | `shop.example.invalid` | Website | Public | Digital team | Public content, customer logins | Verified |
| AST-002 | `api.example.invalid` | API | Public | API team | Scoped order data | Verified |
| AST-003 | `admin.example.invalid` | Admin portal | Public | Cloud operations | Cloud admin privileges | Exposure verification needed |
| AST-004 | `orders-prod` | Workload | Internal | Commerce platform | Service identity calling database | Verified |
| AST-005 | `customer-db-prod` | Database | Restricted | Data platform | Customer data | Verified |
| AST-006 | `deploy-prod` | CI/CD identity | Restricted | Developer platform | Production deployment rights | Verified |
| AST-007 | `mail-provider` | SaaS | Partner | IT operations | Webhooks and notification data | Provisional |
| AST-008 | `legacy-preview` | Hostname | Public | Unknown | CNAME to legacy service | Unknown owner |

These rows are synthetic data for practice. Real baselines require IDs and evidence tied to authoritative sources, with owners and statuses confirmed prior to approval.

## 9. Comparing Baselines and Detecting Drift

When a new snapshot arrives, diff it against the approved baseline. Classify changes:

- **Added:** newly appearing assets, endpoints, privileges, flows, or vendors.
- **Removed:** assets or interaction points no longer observed.
- **Changed:** altered exposure, owner, privileges, versions, routes, dependencies, or configurations.
- **Unchanged:** no observed changes.
- **Unknown:** insufficient data to conclude.

Never automatically treat `Removed` as safely decommissioned. An asset may vanish from one source due to collection errors, IP shifts, or identifier changes. Cross-check multiple sources and verify lifecycle status before removing from the baseline. Similarly, `Added` is not automatically a violation; it may reflect an approved change awaiting metadata sync.

Drift can be detected via events or schedules. For example, cloud audit events flag a security group opening a new port; pipelines detect a new API route; DNS watchers spot a new CNAME; identity providers log a new role trust. Signals should trigger contextual reviews or alerts rather than blindly auto-reverting every change.

## 10. Assessing Drift by Risk

Not all changes carry equal significance. Evaluate each drift item by:

1. Criticality of the asset and data.
2. New exposure level or newly opened access paths.
3. Changes to authentication, authorization, and trust relationships.
4. Ability to reach other assets or escalate privileges.
5. Approval status and change tickets.
6. Source reliability and re-verifiability.

For instance, adding a public endpoint to a documentation service may be legitimate if backed by an owner, authentication, and data limits. Granting `*` permissions to a production service account without a ticket can create a severe attack path. Distinguish approved changes, drift needing investigation, and baseline violations.

Rules may assign high priority when a new public asset lacks an owner, privileged permissions expand, or a CNAME points to an unmanaged resource. Document the rationale and evidence for every alert.

## 11. End-to-End Practice Workflow

Follow this sequence:

1. **Lock scope:** record systems, environments, domains, cloud accounts, owners, and authorization limits.
2. **Collect data:** pull exports from DNS, cloud, gateways, IAM, CI/CD, CMDB, and authorized sources.
3. **Normalize:** assign asset IDs and standardize asset types, names, environments, and exposure.
4. **Consolidate:** link records for the same asset, retain provenance, and resolve conflicts.
5. **Verify:** check asset status, owners, access permissions, and dependencies.
6. **Map:** draw trust boundaries, data flows, and critical access paths.
7. **Assess:** classify exposure, data, privileges, risks, and exceptions.
8. **Snapshot:** store metadata, inventory, evidence, version, and approval status.
9. **Compare:** generate diffs against prior snapshots or target baselines.
10. **Assign:** allocate owners to unowned assets and triage drift by priority.
11. **Approve:** owners and security confirm scope, gaps, and exceptions.
12. **Maintain:** update on events, schedules, and architectural changes.

```mermaid
flowchart TD
    A[Define scope and collection rights] --> B[Collect multiple sources]
    B --> C[Normalize assets and endpoints]
    C --> D[Consolidate and verify]
    D --> E[Map exposure and trust boundaries]
    E --> F[Assess risks and exceptions]
    F --> G[Create versioned snapshot]
    G --> H[Approve baseline]
    H --> I[Diff changes and detect drift]
    I --> J[Assign owners and remediate]
    J --> K[Update next snapshot]
    K --> I
```

## 12. Baseline Quality Control

Before approval, verify:

- Every critical asset has a stable identifier and evidence source.
- Source coverage limits and collection timestamps are documented.
- Duplicate assets are linked without erasing history.
- Unowned assets remain tracked for resolution.
- Exposure and trust boundaries reflect actual reachability.
- Public exposures, privileged rights, and sensitive data flows are reviewed.
- Unknown, provisional, and out-of-scope entries carry reasons and trackers.
- Snapshots have versions, reviewers, approvals, and integrity checks.
- Diffs against the prior baseline are explained and linked to change tickets.

If a data source fails or lags, never present the baseline as completely collected. Mark missing sources, uncovered scope, and snapshot confidence. A scoped baseline can still be approved if accountable leads understand the gaps and schedule follow-up collection.

## 13. Maintenance and Lifecycle Governance

Update the baseline when:

- Creating or retiring applications, APIs, hostnames, cloud accounts, or workloads.
- Modifying network routes, security groups, firewalls, DNS, or certificates.
- Adding or removing identities, roles, service accounts, API keys, or federations.
- Changing pipelines, runners, artifact registries, or critical dependencies.
- Onboarding vendors, SaaS tools, webhooks, or data integrations.
- Migrating systems, shifting trust boundaries, or reclassifying data.
- Experiencing an incident or uncovering a new attack path.

Combine event-driven updates with periodic reviews. Cadence depends on velocity of change, risk level, and observability. Internet-facing and highly privileged assets often warrant near-real-time monitoring; stabler assets can be reconciled periodically. Each asset class needs its own update SLA.

When assets retire, retain history and decommissioning evidence. Never delete historical records from past snapshots; issue a new version reflecting `retired` status linked to the verified ticket.

## 14. Evaluation Metrics

Metrics should reflect coverage, freshness, and governance:

- Percentage of critical assets with valid owners and service mappings.
- Percentage of hostnames, IPs, cloud resources, and APIs linked to inventory.
- Count of unverified or unowned public assets.
- Percentage of data sources collected on schedule and passing quality checks.
- Time from discovering a new asset to owner confirmation.
- Count of unticketed or unapproved drift items.
- Count of unnecessary privileged rights, endpoints, and dependencies.
- Percentage of changes reflected in the baseline prior to or right after rollout.
- Percentage of exceptions that are active, overdue, or missing sunset plans.

Do not optimize merely for higher asset counts if records are duplicated or unverified. A smaller baseline with clear scope, owners, and evidence is more actionable than a sprawling list of unknown origin. Reports must separate counts of verified, provisional, unknown-owner, and out-of-scope items.

## 15. Common Mistakes

**Using only a single discovery source.** Internet scanners miss machine identities, internal flows, and cloud assets lacking public addresses. Combine sources and document coverage limits.

**Omitting scope.** Readers may mistake a single-account or single-environment baseline for enterprise-wide coverage.

**Merging records strictly by hostname.** A single hostname can front multiple services or resolve differently across environments. Preserve links among hostnames, resources, and services.

**Dropping unowned assets.** An unknown owner signals risk and a governance gap; keep it tracked and assign resolution.

**Treating snapshots as static documents.** Without diffs, triggers, and update owners, baselines decay rapidly.

**Auto-reverting all drift.** Changes may be legitimate or require investigation. Route through verification and approval before executing service-impacting actions.

**Measuring only endpoint counts.** Counts overlook privileges, data, reachability, and attack paths. Add quality and risk metrics.

## 16. Comprehensive Practice Exercise

An e-commerce system includes a public website, mobile API, cloud admin portal, two order-processing workloads, customer database, CI/CD pipeline, and SaaS email service. Operations provides the following data:

- DNS shows a new hostname `preview.example.invalid` pointing to an unowned SaaS service.
- Cloud inventory shows a security group permitting the admin port from any address.
- API gateway shows a new route absent from the service catalog.
- Identity provider shows a service account granted read access to two data buckets.
- CMDB shows the database has an owner yet lacks a data classification.
- CI/CD shares a runner between development and production.

Build an attack surface baseline for production scope:

1. Write a scope statement listing data sources and collection limits.
2. Normalize at least eight assets or interaction points with IDs, types, environments, exposures, and owners.
3. Distinguish verified, provisional, and unknown-owner assets.
4. Diagram trust boundaries and at least two data or identity flows.
5. Identify drift items or findings needing investigation and justify priorities.
6. Produce versioned snapshot metadata with approval status.
7. Propose triggers and reconciliation schedules to keep the baseline current.
8. Select at least five metrics to measure coverage and quality.

### Deliverables

- Scope statement with clear owners and boundaries.
- Normalized asset inventory with sources and observation timestamps.
- Trust boundary and data flow diagram.
- List of unknown, provisional, drift, and exception items.
- Versioned baseline snapshot with approval history.
- Maintenance, reconciliation, and change-handling plan.

Evaluate output by traceability and accuracy. Every asset needs evidence; every unknown needs a tracker; every drift needs classification; and every security objective needs a verification method.

## 17. Completion Checklist

- [ ] Scope, environments, and collection permissions defined.
- [ ] DNS, cloud, network, application, API, identity, CI/CD, and vendor sources reviewed.
- [ ] Consistent asset IDs and schema applied.
- [ ] Duplicate records linked while retaining provenance.
- [ ] Owners, exposure, data classification, and trust boundaries documented.
- [ ] Unowned assets and unverified records retained for follow-up.
- [ ] Critical attack paths and dependencies mapped.
- [ ] Snapshot includes version, timestamp, sources, evidence, and approvers.
- [ ] Diff, drift detection, and update triggers established.
- [ ] Metrics defined for coverage, freshness, and risk.

## Conclusion

An attack surface baseline delivers a traceable view of assets, interaction points, exposures, and trust boundaries within a defined scope. Collect from multiple sources, normalize and verify, save versioned snapshots, and diff changes to spot drift. When owners, evidence, and update workflows stay aligned with the system lifecycle, the baseline becomes a practical foundation for prioritizing attack surface reduction and verifying progress.
