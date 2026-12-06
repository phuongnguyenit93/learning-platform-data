# Establishing Authoritative Record Sources to Prevent Conflicting Documentation

During production operations of a service, the same piece of information often appears in multiple places: the service catalog lists one owner while the CMDB lists another; a runbook points to an outdated dashboard; a change record references a configuration version no longer running; an architecture document describes a dependency that has already been replaced. When an incident strikes, on-call responders waste time figuring out which source to trust. If they pick the wrong one, actions may hit the wrong resource, page the wrong team, or follow an obsolete procedure.

Within **DevOps Reliability Operations – Operational Readiness**, organizations must establish an authoritative source for each type of operational information, defining who owns the data, who may update it, how conflicts are resolved, and how documents reference one another. An authoritative source does not mean a single monolithic system for the entire organization. Each data domain needs a clear system of authority—such as the service catalog for ownership, CMDB/cloud inventory for resources, Git for declarative configuration, the incident system for incident timelines, and the backup platform for backup status. Other documents should reference that source rather than maintaining independent copies.

## Distinguishing Authoritative Sources, Reference Copies, and Evidence

Three types of information are frequently conflated:

- **Authoritative source / system of record:** the location designated by the organization as authoritative for a data domain. Update workflows, owners, and change permissions are clearly defined.
- **Reference copy / view:** a presentation, dashboard, summary page, or document pulling or citing data from the authoritative source. It helps readers consume information yet never becomes an independent authority over source data.
- **Evidence record:** proof recording a state or event at a point in time, such as an approval, deployment digest, restore test result, audit event, or configuration snapshot.

For example, the service catalog is the authoritative source for the service owner; a runbook page displaying the owner for on-call contact is a reference copy. When ownership changes, the service catalog is updated and reference pages sync. An export of the service catalog attached to an ORR serves as an evidence snapshot for that review point, not a replacement for the live catalog.

### No Single Source Exists for Every Data Type

A unified documentation portal may offer convenient access, while source data still resides in specialized systems. For example:

| Data Domain | Potential Authoritative Source | Common Reference Copies |
|---|---|---|
| Service identity, owner, criticality | Service catalog | Runbooks, ORR checklists, team wikis |
| Infrastructure and asset inventory | Designated CMDB or cloud asset inventory | Architecture docs, spreadsheets |
| Desired infrastructure/configuration | Git repositories and IaC/config management | Wikis, deployment notes |
| Actual runtime state | Cloud/Kubernetes/host inventory and telemetry | CMDB snapshots, dashboards |
| SLIs/SLOs and error budget policies | Service reliability specs or SLO registry | Dashboards, service reviews |
| Alert rules and routing | Monitoring/paging config repo or platform | Runbooks, catalogs |
| Incident timelines and decisions | Incident management system | Postmortems, status updates |
| Change approvals | Change management system | Release notes, deployment pages |
| Release artifacts/versions | Artifact registry and release/deployment records | Change tickets, runbooks |
| Backup/restore status | Backup platform and restore-test records | DR plans, ORR evidence |
| Access policies and grants | IAM system/access governance | Access matrices, onboarding guides |
| Security findings and exceptions | Vulnerability/risk management system | ORR risk registers, remediation plans |
| Vendor support entitlements | Contract/procurement records or designated vendor portal | Support contact sheets |

These examples do not dictate specific products. The organization must designate the exact authoritative system, project, repository, or document ID. Where no system of record exists yet, record the gap and assign an interim owner and deadline to establish one.

## Defining Data Domains and Ownership

Before selecting tools, list the information required to operate the service. Group it into data domains so each attribute has one authoritative source and owner.

Data domains may include:

- **Service registry:** service name, service ID, owner, criticality, lifecycle, support model.
- **Architecture/dependencies:** components, APIs, data flows, dependencies, trust boundaries.
- **Infrastructure/assets:** resource IDs, environments, regions, clusters, versions, capacity.
- **Reliability:** SLIs, SLOs, error budgets, RTO/RPO, and maintenance objectives.
- **Operations:** runbooks, alerts, on-call rosters, escalations, and support hours.
- **Change/release:** change approvals, artifacts, versions, deployment status, and rollbacks.
- **Security/access:** principals, roles, scopes, exceptions, findings, and audits.
- **Continuity/recovery:** backups, restores, DR plans, exercises, and recovery evidence.
- **Incident/learning:** incident timelines, decisions, postmortems, and action items.

For each domain, define:

1. **Data owner:** accountable for definitions, quality, and data accuracy.
2. **System owner:** accountable for operating the storage platform and access controls.
3. **Steward/maintainer:** performs routine updates and data quality hygiene.
4. **Consumers:** teams or processes consuming the data.
5. **Approver:** person authorized to approve sensitive changes or exceptions.
6. **Review cadence:** cycle for verifying freshness and completeness.

Do not conflate the data owner with the tool administrator. System administrators manage platform permissions and availability, yet may not understand or own the business meaning of data fields.

### Designating One Authority per Attribute

A single record can contain attributes spanning multiple data domains. For instance, the service catalog owns owner and criticality; CMDB owns resource IDs and locations; Git owns desired configuration. Never designate all three as authoritative for the entire record.

Create a data ownership matrix:

| Attribute | Authoritative Source | Data Owner | Updated When |
|---|---|---|---|
| Service ID | Service catalog | Service portfolio owner | Service created, renamed, or decommissioned |
| Service owner | Service catalog | Engineering/service owner | Ownership changes |
| Resource ID and environment | CMDB/cloud inventory | Platform asset owner | Provisioned, replaced, retired |
| Desired replica count | Git/IaC | Service/platform team | Configuration changes |
| Running image digest | Deployment/runtime inventory | Release/platform owner | Every deployment |
| SLO target | SLO registry | Service owner and business owner | Reliability objective reviews |
| Alert routing | Paging configuration | On-call/service owner | Roster or escalation changes |
| Restore result | Backup/restore evidence store | Data/recovery owner | Each test or restore |
| Incident severity/timeline | Incident management system | Incident commander | During incidents |
| Risk exception expiry | Risk register | Risk owner | Accepted or renewed |

If a field must sync to another system, explicitly document origin and sync mechanism. Never leave users to pick between two diverging values.

## Designing Canonical Identities and Linking Records

Display names can change or collide. One service may have multiple abbreviations, repositories, or deployment names. Use stable identifiers to link records.

Examples:

- Service ID: `svc-orders-prod`.
- Component ID: `cmp-orders-api`.
- Environment ID: `env-prod-ap-southeast-1`.
- Resource ID: cloud provider resource identifier or Kubernetes UID.
- Incident ID: ID issued by the incident management system.
- Change ID: ID of the change record.
- Release ID: ID bound to artifact digest and deployment.
- Document ID: stable ID of a runbook/plan.

Never use mutable display names as primary keys. When a service is renamed, preserve the canonical ID if it remains the same service; if scope or ownership boundaries shift enough to form a new service, create a new ID and store predecessor/successor links.

### Relationships Among Records

An operational record often needs to link to other records:

~~~mermaid
flowchart TD
    S[Service catalog record] --> A[Architecture and dependency map]
    S --> R[Runbook and support model]
    S --> O[SLI/SLO and alert definitions]
    S --> C[Change and release records]
    S --> I[Incident and postmortem records]
    S --> B[Backup and recovery evidence]
    S --> X[Access and security records]
    C --> D[Artifact digest and deployment evidence]
    I --> P[Corrective action records]
    B --> T[Restore/DR exercise results]
~~~

Links must be stable, properly permissioned, and point to specific records. Links to generic search pages or folders holding hundreds of files do not help on-call responders find the right record during an incident.

### Storing Metadata per Record

Each key document should carry minimum metadata:

- Document ID and title.
- Related service/component/environment.
- Document owner and reviewer.
- Authoritative data sources used.
- Version or revision.
- Status: draft, approved, superseded, retired.
- Updated date, last review date, and next review date.
- Effective date if applicable.
- Related change/incident/ORR references.
- Classification and access policy.

Metadata lets readers judge whether a document remains valid and who owns fixing discrepancies.

## Rules for Resolving Conflicting Information

When two records disagree, operators need a safe resolution path. Never assume the newer document is right; the newer document could be an unapproved draft or generated from stale data.

### Verification Sequence

1. Identify the exact conflicting attribute and related service/resource.
2. Consult the data ownership matrix to find the authoritative source for that attribute.
3. Check status, version, approval, and effective time of each record.
4. Match by canonical IDs rather than display names alone.
5. If the attribute describes desired state, check Git/IaC or policies; if it describes actual state, check runtime inventory/telemetry.
6. Distinguish reference copies from evidence snapshots.
7. If the authoritative source itself is unclear or two systems claim authority, halt risky actions and escalate to the data owner.
8. Fix the authoritative source via process, then sync reference copies.
9. Log the conflict, decision, confirmer, and updated records.

### Desired vs. Actual Are Different States

Some conflicts are simply differences between desired state and observed state. For instance, Git declares three replicas while the cluster currently has two Ready replicas. Do not change Git to two just to match runtime; determine whether this is drift, an incomplete rollout, or a capacity issue.

| Question | Source to Inspect |
|---|---|
| How should the system run? | Approved policies, Git/IaC, desired configuration |
| How is the system actually running? | Runtime APIs, cloud inventory, telemetry |
| Who authorized the change? | Change approvals and policies |
| What actually happened? | Deployment logs, audit events, incident/change timelines |
| What state is acceptable? | Service owner, SLO/risk policies, and approved exceptions |

When desired and observed states differ, log drift and follow configuration management. Never edit a source to hide discrepancies.

### Emergency Situations

During an incident, action may be needed before resolving every conflict. In that case:

- Use reliable runtime evidence to confirm the current target.
- Prioritize impact-reducing actions under the incident commander.
- Never perform destructive actions if target/ownership is unconfirmed.
- Document which source was used and the level of uncertainty.
- Once stabilized, reconcile and fix the authoritative source.

Never let temporary chat notes or incident scratchpads become permanent authoritative sources. Incident records preserve decisions and events; official changes must be updated in their respective management systems.

## Managing Record Lifecycle and Changes

Authoritative sources need a lifecycle from creation to retirement. Editing a document must never erase history or obscure which version is active.

### Proposed Lifecycle

~~~mermaid
flowchart TD
    A[Draft] --> B[Review]
    B --> C{Approved?}
    C -- No --> A
    C -- Yes --> D[Published / Effective]
    D --> E[Periodic or event-triggered review]
    E --> F{Still valid?}
    F -- Yes --> D
    F -- No --> G[Update or replace]
    G --> B
    D --> H[Superseded / Retired]
~~~

Statuses need crisp meanings:

- **Draft:** being authored; never used as production guidance unless explicitly authorized.
- **In review:** awaiting confirmation from an authorized reviewer.
- **Approved/effective:** version cleared for use from its effective date.
- **Superseded:** replaced by a newer version; retained for traceability.
- **Retired:** no longer applicable; retained per retention policy.

Never delete history merely because a document aged. Old versions may be needed to explain historical incidents, changes, or audits.

### Change Control

Updates to authoritative sources should record:

- Reason and scope of change.
- Affected records/attributes.
- Proposer and data owner.
- Reviewers/approvers commensurate with risk.
- Before/after values or revision references.
- Effective timestamp.
- Reference systems needing sync.
- Post-update verification method.
- Audit trail and linked change record.

For automated updates from pipelines or integrations, still define the principal, input sources, validation rules, and sync-failure handling. Automation does not absolve the data owner of accountability.

### Periodic and Event-Driven Reviews

Scheduled reviews catch stale records; event-driven reviews react to real changes. Common triggers:

- Changes to service owner, team, support hours, or on-call rosters.
- Adding/removing components, regions, tenants, or dependencies.
- Changes to architecture, network, databases, runtimes, or cloud accounts.
- Changes to SLIs/SLOs, RTO/RPO, or criticality.
- Changes to alert rules, paging routes, or runbook procedures.
- Changes to IAM, security controls, certificates, or vendors.
- Major incidents, audit findings, or ORR actions.
- Patches, resource replacements, migrations, or DR exercises.
- Expired document reviews or broken links.

Review cadence must reflect criticality and rate of change. A critical service's runbook may need more frequent checks than a rarely changing architecture overview. Do not rely solely on last-modified dates; a recently edited document can still be wrong if not reviewed by domain experts.

## Syncing Reference Copies Without Creating Duplicate Sources of Truth

Reference copies help users yet easily go stale. Reduce risk by:

- Embedding or querying live data directly from the authoritative source where platforms support it.
- Linking to specific records rather than copying entire blocks of text.
- If copying is unavoidable, displaying source, sync date, and owner.
- Running automation to validate links, versions, and timestamps.
- Clearly labeling copies as "reference" or "generated view."
- Preventing direct edits to rendered copies unless changes write back to the authoritative source.
- Defining update workflows when the authoritative source changes.

For instance, a runbook can dynamically pull the service owner name from the catalog via integration. If embedding is impossible, write "Owner per service catalog" with a direct link and check date instead of maintaining separate name lists inside every runbook.

### Detecting Drift Across Sources

Automated checks can flag:

- Owner in service catalog differs from alert routing team.
- Resource in CMDB is missing from cloud inventory.
- Workload running image digest mismatches release record.
- Runbook points to retired dashboards or documents.
- SLO dashboard mismatches approved targets.
- Backup policy mismatches retention/restore objectives in DR plan.
- IAM group contains members no longer on the owning team.
- Closed incident action still shows open in the risk register, or vice versa.

Drift detectors must know which source holds authority per attribute; otherwise automation may raise false alarms or overwrite valid data. Default to raising a finding for owner review; auto-remediate only under approved, audited sync rules.

## Example: Resolving an Owner and Alert Routing Conflict

An `orders-api` service recently transferred from Commerce Engineering to Order Reliability. The service catalog updated the new owner, yet alert routing still pages the old roster. The runbook names the new team while its escalation link still points to the old contact sheet.

### Source Analysis

- Service catalog is the authoritative source for service owner.
- Paging platform is the authoritative source for active routes and on-call schedules.
- Runbook is operational guidance that must reference both sources.
- Transfer record serves as evidence of handover timing and approval.

Do not revert the service catalog to the old team just to match the alert route. Determine whether the route missed an update or the ownership transfer has not yet taken effect.

### Resolution

1. Check the transfer record, effective timestamp, and acceptance status.
2. Confirm the new primary/secondary roster is ready.
3. Update the paging route under an approved change.
4. Fire a controlled test page to confirm the right recipients receive it.
5. Update runbook links and mark the old contact sheet superseded.
6. Save delivery/ACK evidence and change reference.
7. Re-verify the service catalog, paging platform, and runbook post-sync.

If the handover timestamp has not arrived yet, keep the old route until the effective cutover and document the transition arrangement. Never switch routes early before the receiving team has coverage.

## Example: Desired Configuration Differs from Runtime State

Git declares three replicas for `orders-api`, yet Kubernetes shows only two Ready pods. A wiki page says the service runs three replicas. Responders must distinguish:

- Git/IaC describes desired state.
- Kubernetes API reports observed state.
- The wiki is a potentially stale reference copy.
- Dashboards provide readiness and availability trends.
- Change/incident records indicate whether a rollout or outage is underway.

Responders must not edit the wiki to two replicas and consider the issue solved. They inspect deployment status, scheduling events, capacity, quotas, and recent changes. If this is unintended drift, open an incident/change or action per policy. Once recovered, update evidence and alter desired configuration only under an approved change decision.

## Example Data Ownership Manifest

A simple manifest helps codify authoritative sources and conflict handling:

~~~yaml
data_domains:
  - domain: service_identity
    attributes:
      - service_id
      - service_owner
      - criticality
    authoritative_source:
      system: service-catalog
      record_key: service_id
    data_owner: service-portfolio-owner
    consumers:
      - runbook
      - alert-routing
      - operational-readiness-review
    update_trigger:
      - ownership_change
      - service_lifecycle_change
    conflict_action: escalate_to_data_owner

  - domain: desired_runtime_configuration
    attributes:
      - replica_count
      - resource_limits
      - image_digest
    authoritative_source:
      system: git-iac
      repository: orders-platform-config
      protected_branch: main
    data_owner: orders-platform-team
    observed_source:
      system: kubernetes-api
    conflict_action: create_configuration_drift_finding

  - domain: incident_history
    attributes:
      - severity
      - timeline
      - decisions
      - resolution
    authoritative_source:
      system: incident-management
      record_key: incident_id
    data_owner: incident-commander
    consumers:
      - postmortem
      - service-review
      - risk-register
~~~

This is an illustrative structure, not a mandatory schema. System names, repositories, and record keys must match the real environment. Manifests also need owners, versions, and review dates if used as governance records.

## Pre-ORR Source Verification Process

Before an ORR, dossier preparers should:

1. List the information categories required to evaluate the service.
2. Consult the data ownership matrix to locate the authoritative source for each attribute.
3. Verify consistency across service IDs, component IDs, environments, and resource IDs.
4. Confirm records are in approved/effective status and within review periods.
5. Reconcile desired state against observed state; document drift instead of hiding it.
6. Test links to runbooks, dashboards, alert routes, rosters, and dependencies.
7. Verify owners, approvers, and operations team access.
8. Capture evidence snapshots for decisions needing proof at ORR time.
9. Log open conflicts, exceptions, and action items in the risk register.
10. Obtain service owner and data owner sign-offs for relevant domains.

### What Evidence Snapshots Should Retain

An ORR may require snapshots because authoritative sources keep evolving after the review. Snapshots should capture:

- Source and record ID.
- Capture timestamp, timezone, and actor.
- Version/revision or event ID.
- Service/resource scope.
- Approval status.
- Checksum or immutable reference where appropriate.
- Link back to the live source.

Snapshots are historical evidence, not copies to update instead of the source. If a snapshot shows an outdated state, assessors must inspect the live source and determine the state at decision time.

## Ensuring Access, Integrity, and Auditability

Authoritative sources are useful only when authorized users can reach them and trust the data against tampering.

Controls should include:

- Role-based access and least privilege.
- Separation of read, edit, approve, and system admin permissions.
- Audit logs for record and permission changes.
- Version history or immutable event logs for critical data.
- Backup/restore for record-keeping systems.
- Retention policies and legal holds where applicable.
- Classification, encryption, and sensitive data controls.
- Periodic access reviews and revocation upon team transfers.
- Emergency access procedures when authoritative systems suffer outages.

Never store secrets, tokens, private keys, or unnecessary personal data in runbooks, manifests, or evidence snapshots. Store sensitive data in controlled systems and reference only IDs or locations.

### When an Authoritative Source Is Unavailable

A documentation platform can suffer an outage right during an incident. Plans must specify:

- Which read-only/cached/offline copies may be used.
- Snapshot timestamps and how to recognize potentially stale data.
- Who verifies temporary information.
- Which actions are prohibited when relying solely on stale copies.
- How temporary decisions are logged.
- How to reconcile with authoritative sources after recovery.

For destructive operations or ownership changes, do not rely on stale caches if targets and permissions cannot be confirmed. Favor safe, reversible actions or wait until authoritative systems recover.

## Common Mistakes

- **Treating one summary file as authoritative for everything:** lacks domain-level ownership and invites conflicts.
- **Duplicating the same data across multiple places:** copies drift out of sync at different times.
- **Lacking canonical IDs:** varying service or resource names break cross-links.
- **Conflating desired and observed states:** editing configs to conceal runtime drift.
- **Picking the latest file without checking approval:** unapproved drafts override effective versions.
- **Omitting data owners:** nobody holds decision power when two records clash.
- **Linking to generic folders or search pages:** responders cannot locate specific records.
- **Missing versions and effective dates:** impossible to tell which runbook governed an incident.
- **Unvalidated automated syncing:** automation propagates bad data across systems.
- **Treating snapshots as live data:** historical evidence wrongly replaces systems of record.
- **Omitting audit trails:** cannot trace who changed owners, permissions, or policies.
- **No fallback during catalog outages:** on-call cannot find owners or recovery contacts.
- **Skipping post-incident reconciliation:** temporary chat notes persist as de facto truth.

## Evidence Required in Operational Readiness Review

Assessors should verify:

- Data ownership matrix defines data domains, authoritative sources, and data owners.
- Each critical attribute has one designated system of authority.
- Service IDs, component IDs, environments, and resource IDs follow clear canonical rules.
- Service catalog, CMDB, Git/IaC, monitoring, incident, and change records have clear responsibility boundaries.
- Reference docs link to specific records and display versions/statuses where needed.
- Runbooks and architecture docs have owners, reviewers, effective versions, and review dates.
- Conflict resolution processes separate desired state, observed state, and evidence snapshots.
- Escalation procedures exist when authoritative sources are unclear or unavailable.
- Change control includes approvers, audit trails, and reference-copy synchronization.
- Drift detection relies on authoritative sources rather than blindly overwriting.
- ORR snapshots include source, timestamp, record ID, and revision.
- Access controls, version history, retention, and backups of record systems are verified.
- Reference/offline copies display freshness indicators and usage limits.
- Open conflicts, exceptions, and drift have owners, risks, deadlines, and dispositions.

If two different values exist for the same critical detail without knowing which source holds authority, operators lack a trustworthy basis for production changes. ORR must document affected data domains, accountable owners, and pre-readiness resolution conditions.

## Maintaining Authoritative Sources After Go-Live

Service owners are accountable for accurate service records and reliability attributes; data owners govern definitions and quality per domain; system owners keep record platforms running with backups and audits; document stewards maintain content and links; SRE/operations report real-world conflicts or drift; security/IAM manage permissions; change managers ensure changes carry approvals and traceability.

Review the data ownership matrix when onboarding new systems, switching tools, reorganizing teams, changing vendors, or altering architecture. After every ownership transfer, release, patch, resource replacement, incident, or DR drill, verify related records were updated in the right authoritative sources. Periodically validate links, canonical IDs, approved/effective statuses, and review deadlines; retire obsolete copies and notify users when replacements publish.

Establishing authoritative record sources prevents conflicting documentation so operators know which data is authoritative, who owns it, and how to handle discrepancies. When every data domain has an owner, a system of record, canonical IDs, change workflows, and traceable evidence, organizations cut verification time during incidents and establish firmer grounding for Operational Readiness Reviews.
