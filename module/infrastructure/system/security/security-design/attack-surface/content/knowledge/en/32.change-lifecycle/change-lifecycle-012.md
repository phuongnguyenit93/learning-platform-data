# Delete orphan resource

Delete orphan resource is the process of identifying, verifying, and removing infrastructure resources or system components that no longer have an owner, usage purpose, or valid dependency relationship. Orphaned resources may include public IP addresses no longer attached to workloads, unattached volumes, old snapshots, DNS records pointing to retired services, load balancers with no backends, service accounts no longer used by workloads, expiring certificates without owners, forgotten storage buckets, or test endpoints still open on the Internet.

Unused resources can still create an attack surface. An orphaned bucket may hold sensitive data; an old IP may be reused or misdirected to another service; a dangling DNS record can enable takeover; an ownerless access key may remain active; an old snapshot may retain sensitive data and vulnerable configurations. These resources also increase costs, pollute inventories, and make it harder for monitoring to distinguish valid changes from anomalies.

Resource deletion must be evidence-based. A few days with zero traffic, missing tags, or absence from the CMDB is insufficient to conclude a resource is orphaned. It could be a standby resource, DR asset, seasonal workload, legal-retention system, or vendor-managed component. Proper procedures require verifying ownership, dependencies, retention, scope, approval, and recoverability before deletion.

This lesson explains how to detect orphaned resources, assess risk, trace owners and dependencies, apply quarantine, perform controlled deletion, retain evidence, verify post-deletion state, and design lifecycle mechanisms so resources are not forgotten again.

## Learning objectives

After this lesson, learners can:

- Explain what an orphaned resource is and why it increases the attack surface.
- Distinguish orphaned resources, idle resources, standby resources, and uninventoried resources.
- Identify types of orphaned resources across cloud, network, identity, storage, DNS, applications, and the software supply chain.
- Combine inventory, telemetry, owners, IaC, and dependency graphs to verify state.
- Assess exposure, data, permissions, retention, and blast radius before deletion.
- Design quarantine and approval-gated deletion workflows.
- Plan backups, rollbacks, and impact verification.
- Collect evidence before, during, and after deletion.
- Automate detection with guardrails, grace periods, and exceptions.
- Prevent orphaned resources from reappearing through ownership, tagging, and lifecycle controls.

## 1. What is an orphaned resource?

An orphaned resource is a resource still existing in an environment that is no longer used or managed by a defined workload, service, team, or business process. The resource may still be running, incurring costs, or reachable even though its original purpose has ended.

Examples:

- Public IP no longer attached to a server or load balancer.
- Volume unattached to any instance and lacking a confirmed owner.
- Snapshot created from a decommissioned system yet still containing data.
- DNS record pointing to a deleted hostname or service.
- Load balancer with no backends yet still maintaining a public listener.
- Security group or firewall rule no longer needed by any resource.
- Service account, API key, or certificate without a workload owner.
- Storage bucket or object store without an owner, retention, or access review.
- Kubernetes namespace, ingress, secret, or persistent volume left behind after app deletion.
- Repository, package, webhook, or CI runner no longer used by any project.
- SaaS integration or vendor access persisting after contract termination.

Orphaned resources can be part of the attack surface even when they generate no normal activity. Attackers can exploit public configurations, old credentials, dangling DNS, data in snapshots, or active permissions.

## 2. Distinguishing orphan, idle, unused, and standby resources

These concepts are not synonymous.

| Type | Characteristics | Action |
|---|---|---|
| Orphan | No confirmed owner or valid usage relationship. | Investigate, quarantine, and potentially delete after approval. |
| Idle | Has an owner and purpose, but low activity over a period. | Verify usage history and optimize if appropriate. |
| Unused | Currently unused, but may be held for a known plan. | Check plan, deadline, and dependencies. |
| Standby/DR | Held for redundancy or recovery, typically low traffic. | Retain per policy and test periodically. |
| Unmanaged | Not inventoried or managed under standard processes. | Identify owner, bring under management, and assess risk. |
| Decommissioned | Retirement decided, yet some components persist. | Complete decommissioning per checklist and verify residual resources. |

A volume with no I/O for 30 days may be a DR copy. A DNS record with no queries for a week may serve a quarterly workflow. Conversely, an API key still seeing requests does not mean it is valid; the credential might be under abuse.

Never conclude a resource is orphaned from a single signal. Combine multiple pieces of evidence and confirm with the owner or authorized authority.

## 3. Why do orphaned resources increase the attack surface?

Orphaned resources create access points, data, permissions, or configurations that fall outside regular review cycles.

Key risks:

- **Public exposure:** old IPs, listeners, buckets, dashboards, or endpoints remain Internet-accessible.
- **Dangling references:** DNS, CNAMEs, webhooks, or callbacks point to deleted services claimable by others.
- **Residual credentials:** keys, tokens, service accounts, or certificates without owners can still authenticate.
- **Uncontrolled data retention:** snapshots, backups, disks, or exports contain sensitive data without proper protection.
- **Configuration drift:** old firewall rules, security groups, or IAM policies grant unnecessary permissions.
- **Ownership gaps:** no team receives alerts, applies patches, or handles incidents.
- **Monitoring gaps:** resources outside inventory lack telemetry or appropriate alerts.
- **Supply chain exposure:** old repositories, packages, runners, or integrations can be abused to inject code or steal credentials.
- **Cost and noise:** excess resources increase expenses and drown out important signals.

The attack surface is not only resources serving active users. An inactive resource can still hold permissions, data, or references exploitable by attackers.

## 4. Categorizing resources to review

Reviews should cover resource layers capable of existing independently of primary workloads.

| Group | Orphaned resource examples | Common risks |
|---|---|---|
| Compute | VMs, instances, containers, functions | Outdated OS, unpatched agents, public access. |
| Network | Public IPs, load balancers, NATs, routes, security groups | Unowned entry points, overly broad rules. |
| Storage | Volumes, buckets, snapshots, backups, exports | Data leaks, improper retention, restores from old images. |
| DNS/TLS | A/AAAA/CNAME, certificates, validation records | Dangling DNS, takeover, misdirected endpoints. |
| Identity | Users, roles, service accounts, API keys, tokens | Still-valid credentials, excess privilege. |
| Application | APIs, ingresses, debug endpoints, webhooks | Legacy routes, weak auth, abused callbacks. |
| Kubernetes | Namespaces, secrets, PV/PVCs, ingresses, services | Leftover workloads, overly broad cluster permissions. |
| CI/CD | Runners, deploy keys, webhooks, artifacts, repositories | Compromised pipelines, leaked secrets, untrusted artifacts. |
| SaaS/vendor | OAuth apps, integrations, support accounts | Active third-party permissions. |
| Security tooling | Scanner targets, agents, log sinks, alert routes | Blind spots, unowned log data. |

One resource can consist of many parts. Decommissioning a VM can leave behind IPs, disks, snapshots, DNS records, certificates, monitoring targets, and IAM roles. Track dependencies so one component is not deleted while related parts persist.

## 5. Sources for detecting orphaned resources

Do not rely on a single inventory source. Cross-check multiple sources to uncover forgotten resources or stale metadata.

Common sources:

- Cloud resource inventories and provider APIs.
- CMDB, service catalogs, and asset registers.
- Infrastructure as Code repositories and state.
- Deployment platforms, orchestrators, and runtime inventories.
- DNS zones, certificate inventories, and CT logs within authorized scope.
- Network flow, firewall, proxy, and load balancer telemetry.
- Application logs, access logs, and API gateways.
- IAM last-used, token issuance, and authentication logs.
- Storage access, object access, and snapshot inventories.
- Monitoring, alert routing, and agent registries.
- CI/CD pipelines, artifact registries, and source repositories.
- Procurement, contracts, vendor registers, and service owner records.
- Change/decommission tickets and maintenance schedules.
- Backup catalogs, retention policies, and DR plans.

Sources may lag or be incomplete. Cloud APIs reflect current state but do not explain business purpose. CMDBs may retain deleted resources. IaC state may lack manually created resources. Record source, sync timestamp, and confidence.

## 6. Detection via inventory and metadata

Metadata helps screen orphan candidates but does not by itself prove a resource can be deleted.

Useful fields:

- Owner team and technical contact.
- Service/application ID.
- Environment and business unit.
- Cost center or billing tag.
- Created date and last modified.
- Expiry date or planned decommission date.
- Data classification.
- Criticality and recovery tier.
- Managed-by/IaC source.
- Dependency reference.
- Retention class and legal hold.
- Change ticket or approval reference.

Look for indicators:

- Missing owner or owner no longer exists.
- Mismatched service/environment tags.
- Resource lacks an IaC owner or is absent from CMDB.
- Resource persists past a decommission ticket.
- Duplicate names or duplicates across accounts/regions.
- Expiry date has passed.
- No declared dependencies.
- Resource created by an individual account that has left the organization.

Do not auto-assign owners based on resource names or old tags. Use metadata as leads, then cross-check the service catalog, change records, and owner confirmations.

## 7. Detection via telemetry and usage levels

Telemetry helps determine whether a resource is actively used.

Signals:

- Network flows and inbound/outbound connections.
- Request counts, access logs, and API calls.
- CPU, memory, disk I/O, and queue depth.
- Database connections, queries, and replication activity.
- Storage object access and lifecycle events.
- DNS queries, certificate handshakes, and endpoint probes.
- IAM last-used and credential usage.
- Deployments, schedulers, and job executions.
- Backup, restore, and DR test history.

Choose observation windows aligned with business cycles. Resources serving month-end, quarter-end, peak seasons, or DR may not generate regular traffic. Do not apply "no traffic in 7 days" as a blanket deletion rule for all resource types.

Distinguish missing telemetry from proof of inactivity. Sensors may fail, log retention may expire, flow sampling may miss packets, or monitoring targets may be unconfigured.

## 8. Verifying ownership

Before modifying a resource, identify who is accountable for its purpose, data, cost, and impact.

Verification workflow:

1. Search for owners in the service catalog and CMDB.
2. Reconcile owners against current teams and org hierarchy.
3. Inspect tags, cost centers, deployment records, and IaC repositories.
4. Search change tickets, decommission plans, or project closures.
5. Check contract/vendor owners if the resource is third-party managed.
6. Send confirmation requests per internal process.
7. Record responses, timestamps, confirmers, and limitations.
8. Escalate when owners are missing or sources conflict.

Never treat an unresponsive owner as authorization to delete immediately. Maintain a policy for unknown-owner resources, wait periods, fallback approvers, and quarantine mechanisms.

Critical resources, those holding sensitive data, or systems in regulated environments require confirmation from data owners, security, or compliance per organizational rules.

## 9. Verifying dependencies and linked relationships

A resource may receive no direct traffic yet still be referenced by another component.

Check:

- DNS records and service discovery.
- Load balancer target groups and backend registrations.
- Firewall/security group references.
- Route tables, peering, and network interfaces.
- IAM trusts, policy attachments, and role assumptions.
- Secret/certificate references in workloads.
- Volume mounts, PVCs, snapshot chains, and backup catalogs.
- Queues, topics, subscriptions, and event triggers.
- API clients, webhooks, callbacks, and OAuth integrations.
- IaC modules, state files, and deployment pipelines.
- Monitoring targets, alert routes, and log destinations.
- DR runbooks, recovery scripts, and scheduled jobs.

Build a dependency graph to view upstream/downstream relationships. If you cannot prove a resource has no remaining dependencies, mark it for investigation or retain it until evidence exists.

For example, a public IP unattached to a VM may be a failover address configured in DNS or a firewall allowlist. A certificate unused by running services may be used by a standby appliance or mutual TLS integration.

## 10. Assessing exposure and risk level

Not all orphaned resources carry equal risk. Prioritize by reachability, data, permissions, and consequences of deletion vs. retention.

Factors:

- Is there a public IP, public DNS, or Internet-facing listener?
- Does it contain personal, financial, secret, or regulated data?
- Are active credentials or assigned roles present?
- Does it have control-plane or production access?
- Can it be taken over, reused, or name-squatted?
- Are there alternative dependencies or access paths?
- Are there legal holds, retention, or DR requirements?
- Could accidental deletion cause an outage?
- Are backups and rollbacks available?
- Has the resource appeared in incidents or threat intelligence?

Reference prioritization matrix:

| Exposure | Data/privilege impact | Action |
|---|---|---|
| Public, contains sensitive data or permissions | Critical/high | Urgent verification, appropriate containment, and priority remediation. |
| Public, unknown owner or dangling reference | High | Check takeover/exposure, quarantine per policy, and verify owner. |
| Internal, active credentials or permissions | High | Check usage, plan revocation, and locate related workloads. |
| Private, no traffic yet DR/retention applies | Variable | Verify purpose, restore history, and policy before deciding. |
| Unknown exposure or dependencies | Unknown | Gather more evidence; do not delete yet. |

If unauthorized access to a resource is detected, handle under incident response. Orphan deletion processes do not replace containment and evidence preservation.

## 11. Verifying orphaned public IPs and network resources

Public IPs unattached to compute may still be routed, referenced in DNS, or held in partner allowlists.

Check:

- Associations with network interfaces, load balancers, NATs, or managed services.
- DNS A/AAAA records and reverse DNS.
- Routes, firewalls, security groups, and allowlists.
- Certificate SANs and endpoint monitoring.
- Vendor integrations and callbacks.
- Failover/DR configurations.
- Flow logs and association history.
- Owner, cost center, and change records.

For load balancers with no backends, check listeners, DNS, health checks, WAF policies, and certificates before deleting. A load balancer may terminate TLS or protect another endpoint even if its target group is currently empty.

After verification, detach associations, close listeners, or quarantine per process. Release an IP only after confirming zero DNS, firewall, vendor, or failover dependencies remain. Released IPs can be reassigned by providers to others; handle all references before release.

## 12. Verifying orphaned storage, volumes, and snapshots

Orphaned storage can retain data long past an application's lifecycle. Deleting a volume or snapshot can destroy recovery capability, evidence, or contractually retained data.

Check:

- Is the volume attached to an instance, container, or database?
- Does the snapshot belong to a backup chain, replication, or DR plan?
- Does the bucket have object access, replication, lifecycle, or event triggers?
- Are there legal holds, retention locks, or storage obligations?
- What are the data classification and encryption key?
- Who has read, write, share, or public-link permissions?
- Are there exports, archives, or copies in other accounts/regions?
- From which image or system was the snapshot created?
- Have backups been restore-tested recently?

Do not delete a snapshot simply because the source volume was deleted. The snapshot may be the sole backup or hold required evidence. Never delete storage without verifying the data owner and retention policy.

If data is no longer needed, apply proper data disposal procedures: confirm approval, check retention, delete via provider mechanisms, verify replicas, and retain evidence. For encryption keys, assess the impact of key deletion and data recoverability before executing.

## 13. Verifying dangling DNS and orphaned certificates

DNS records pointing to deleted resources can enable subdomain takeover if providers allow others to claim the target endpoint.

Check:

- A/AAAA/CNAME/ALIAS records and current targets.
- Provider ownership and target resource state.
- DNS zones, delegations, wildcards, and split-horizon records.
- TTL, resolver caches, and propagation.
- Certificate SANs, expiry, and issuance history.
- Webhooks, OAuth redirect URIs, and callbacks.
- Email/MX/SPF/DKIM/DMARC if domain changes affect mail.
- Monitoring, allowlists, and integration docs.

Do not attempt to claim resources at external providers to prove takeover without authorization. Verify using DNS, read-only provider consoles/APIs, and owner confirmation.

When decommissioning endpoints, remove DNS records and certificates in dependency order. Wait for TTL and propagation per plan, then verify from appropriate resolvers. A CNAME deleted from a primary zone may still remain in secondary zones or vendor configs.

Unused certificates may be revoked if policy requires, but verify mutual TLS, pinning, renewal automation, and standby devices before revocation.

## 14. Verifying orphaned identities, keys, and secrets

Orphaned identities are a major risk because credentials can still authenticate even when no accountable person or workload remains.

Items to review:

- User accounts without current employees or vendor owners.
- Service accounts without workloads.
- Cloud access keys or API keys without owners.
- Old OAuth applications, client secrets, and refresh tokens.
- SSH keys, certificates, and machine identities.
- Kubernetes service accounts and secrets.
- CI/CD deploy keys, runner tokens, and webhook secrets.
- Roles, groups, or policy attachments without dependencies.

Before disabling or revoking:

1. Identify all workloads, jobs, and integrations using the credential.
2. Check last-used along with authentication and token-issuance logs.
3. Verify owner and business purpose.
4. Locate copies in secret managers, environments, pipelines, and backups.
5. Prepare replacement credentials if valid workloads still need access.
6. Schedule rotation/revocation and monitor authentication errors.
7. Confirm the old credential is no longer valid.
8. Delete the identity or policy once dependencies are handled.

Do not delete users or service accounts solely because last-used is old. An inactive credential may be emergency access or a DR identity. Exceptions require an owner, controls, and a review date.

## 15. Verifying orphaned application, endpoint, and Kubernetes resources

Decommissioned applications can leave behind routes, ingresses, services, namespaces, secrets, volumes, or webhooks.

Check:

- API catalogs, gateway routes, and versions.
- DNS and load balancer listeners.
- Ingresses, services, endpoint slices, and network policies.
- Namespaces, deployments, jobs, cronjobs, and operators.
- ConfigMaps, secrets, service accounts, and role bindings.
- PVCs, PVs, snapshots, and storage classes.
- Admission webhooks, mutating/validating webhooks.
- External secrets, certificates, and service mesh identities.
- Monitoring targets, log sinks, and alerts.
- Helm releases, GitOps manifests, and IaC state.

A namespace with no running pods may still contain policies, secrets, or persistent volumes that must be kept. An ingress without a backend service may still expose a hostname or hold a certificate. Check both desired state and actual state; controllers may recreate resources after manual deletion.

Decommissioning an application should remove or update manifests, pipelines, and controller sources of truth. Deleting only runtime objects lets GitOps recreate them on the next reconcile.

## 16. Verifying orphaned CI/CD and supply chain resources

Old pipeline resources can retain permissions to deploy, read repositories, or access production secrets.

Review:

- Repositories lacking maintainers or project owners.
- Deploy keys, tokens, and webhooks.
- Self-hosted runners, build agents, and runner groups.
- Artifacts, packages, images, and release channels.
- Build service accounts and cloud federation trusts.
- Pipeline variables, environment secrets, and signing keys.
- Branch protections, release approvals, and artifact provenance.
- Mirror repositories, forks, and package namespaces.
- Integrations with ticketing, chat, registries, and deployment platforms.

A runner with no recent jobs may still hold production access permissions. An old webhook may receive events from untrusted sources. A package unused by current projects may still be pulled by downstream consumers or referenced in lockfiles.

Before deleting repositories or artifacts, check legal retention, source of truth, dependency consumers, and build reproducibility. Revoke credentials and access rights independently of deleting runners.

## 17. Verifying SaaS and vendor integrations

Third-party integrations can persist after projects, contracts, or points of contact have ended.

Check:

- OAuth apps and consent grants.
- API tokens, webhooks, callbacks, and shared secrets.
- Vendor support accounts and remote access.
- SSO/SAML apps, SCIM provisioning, and group mappings.
- Data connectors, export jobs, and scheduled syncs.
- Service principals and role assignments.
- Contracts, renewals, terminations, and data return/deletion clauses.
- Audit logs and vendor access rights.
- Connected tenants, environments, or workspaces.

A SaaS app with no recent user logins may still have active refresh tokens or webhooks. Before revoking, map data flows and dependent systems to avoid breaking valid syncs.

When terminating an integration, revoke tokens, remove consents, disable accounts, remove webhooks, delete data per contract, and retain vendor confirmation. Inspect credentials and callbacks on the organizational side as well.

## 18. Lifecycle workflow from detection to deletion

A standard workflow should have clear states and accountable roles.

~~~mermaid
flowchart TD
    A[Discover candidate resource] --> B[Enrich inventory and telemetry]
    B --> C[Resolve owner and dependencies]
    C --> D{Orphan confirmed?}
    D -->|No| E[Keep, relabel or assign owner]
    D -->|Unknown| F[Quarantine or hold for review]
    D -->|Yes| G[Check data, retention and risk]
    G --> H[Approval and deletion plan]
    H --> I[Grace period or quarantine]
    I --> J{No dependency or objection?}
    J -->|No| E
    J -->|Yes| K[Delete in controlled change]
    K --> L[Verify removal and residual references]
    L --> M[Update inventory and evidence]
~~~

Steps:

1. Discover: detect candidates from inventory, telemetry, or decommissioning.
2. Enrich: add metadata, history, exposure, and dependencies.
3. Resolve: identify owner, data owner, and service owner.
4. Classify: orphan, idle, standby, unmanaged, or unknown.
5. Assess: evaluate security, data, legal, and availability risks.
6. Plan: define order, window, backup, rollback, and approval.
7. Quarantine: restrict access or stop advertising per policy.
8. Observe: monitor dependencies, alerts, and responses during the grace period.
9. Delete: execute through controlled change.
10. Verify: verify resource and related references are handled.
11. Record: update inventory, CMDB, IaC, and evidence.
12. Learn: improve guardrails to prevent recurrence.

If owner or dependencies remain unclear, keep the unknown state and continue investigating. Never automatically transition unknown to delete.

## 19. Quarantine prior to deletion

Quarantine is a temporary phase restricting usage or access while verifying whether a resource can be removed.

Quarantine measures vary by resource type:

- Detach public associations or listeners while retaining the resource during observation.
- Disable keys or identities via a recoverable workflow.
- Pause webhooks or integrations after checking consumers.
- Block public access to buckets while preserving data.
- Remove DNS records after verifying owners and dependencies, following a TTL plan.
- Isolate VMs or workloads per incident/change procedures.
- Apply a pending-deletion tag and prevent creating new references.
- Shift access permissions to read-only or restricted groups when appropriate.

Quarantine can affect services. Define impact, owner, window, rollback, and monitoring before executing. For resources holding incident evidence, preserve originals and coordinate with incident response before making changes.

A grace period might be 7, 14, or 30 days depending on policy and resource type. These are examples only; actual durations must reflect business cycles, retention, DR, and risk level.

## 20. Approvals and change plans

Resource deletion requires approval commensurate with impact. Implementers should not unilaterally confirm ownership, data retention, and approval when processes require separation of duties.

The change plan should record:

- Resource ID, account/project/region, and resource type.
- Rationale for classifying as orphaned.
- Owner, data owner, and dependency owners.
- Inventory, telemetry, and decommission evidence.
- Exposure and risk assessment.
- Data classification, retention, and legal holds.
- Dependency graph and consumer verification results.
- Quarantine/grace period and observation details.
- Backup, export, or preservation if permitted.
- Ordered deletion steps.
- Change window, implementer, and approver.
- Rollback or recovery plan.
- Verification criteria and evidence to retain.
- Stop conditions and escalation contacts.

For resources with sensitive data, production permissions, public exposure, or multi-service impact, require appropriate reviewers per policy. Do not use one blanket approval for a list of resources if each has different owners, dependencies, or impacts.

## 21. Backup, retention, and legal holds

Before deleting, determine whether data must be retained under policy, contract, legal obligation, or recovery needs.

Check:

- Data classification and record owner.
- Retention schedule and deletion requirements.
- Legal holds or investigation holds.
- Backup policy and recovery points.
- Replication, archives, and immutable storage.
- Encryption keys and decryption capability.
- Data residency and storage locations.
- Copies retained by vendors or downstream systems.
- Deletion-attestation procedures if contractually required.

Backups are not automatically a reason to keep data indefinitely. Conversely, retention expiration does not authorize deletion when a legal hold applies. Decisions must follow policy and authorized decision-makers.

If preservation is needed, create copies using an approved process, verifying integrity, access controls, and retention. Do not move sensitive data into unprotected storage just for convenience prior to deletion.

## 22. Executing controlled deletion

Deletion order depends on dependencies. For example, decommissioning a public application may require removing consumers, routes, DNS, certificates, public IPs, load balancers, compute, storage, IAM, and monitoring references in a planned order.

Principles:

- Use exact resource IDs and verified accounts/regions.
- Re-read the target immediately before acting.
- Confirm approval and change window remain valid.
- Perform a final dependency and retention check.
- Execute in batches following the defined order.
- Record outcome and timestamp for each step.
- Stop on errors, newly discovered dependencies, or unexpected impact.
- Never bulk-delete using similar names or uncontrolled wildcards.
- Avoid personal credentials or broad admin rights when dedicated identities fit.
- Ensure actions are audit-logged.

For automation, require dry-runs, explicit allowlists, idempotency, rate limits, approval gates, and per-resource-ID logging. Deletion commands must never infer targets from unstable output or easily duplicated display names.

## 23. Example safe decommission workflow

Suppose an application was shut down. Inventory shows a public IP, load balancer, two volumes, one snapshot, a DNS record, a certificate, and a service account remain.

Workflow:

1. Cross-check the decommission ticket and confirm the service owner.
2. Inspect traffic, DNS queries, load balancer logs, and service discovery over an appropriate business cycle.
3. Inspect backends, listeners, health checks, and API routes.
4. Verify whether volumes, snapshots, and backups have legal/retention/DR dependencies.
5. Check certificates, mutual TLS clients, and renewal automation.
6. Search for the service account in deployments, pipelines, jobs, and secret managers.
7. Build a dependency graph and per-resource-ID change plan.
8. Disable the service account after migrating valid workloads.
9. Remove routes/listeners and DNS in order, monitoring errors or lingering consumers.
10. Retain storage required by retention; delete approved items.
11. Release the public IP after verifying all references.
12. Update CMDB, service catalog, IaC, and monitoring.
13. Run post-change verification and store evidence.

Do not delete all resources simultaneously merely because the application ticket closed. Storage, backups, or certificates may have different lifecycles than the application.

## 24. Post-deletion verification

A deletion API returning success does not prove the entire attack surface is gone. References, replicas, copies, or controller-recreated resources may persist.

Check:

- Resource ID no longer exists in the target account/project/region.
- Public IPs, listeners, endpoints, or DNS references no longer operate unexpectedly.
- Certificates and credentials are revoked or expired per plan.
- IAM policies and trust relationships retain no excess permissions.
- Storage replicas, snapshots, backups, and exports are handled per retention.
- Routes, firewalls, allowlists, and security groups are updated.
- Queues, webhooks, schedulers, and integrations no longer call the resource.
- IaC state and GitOps desired state do not recreate the resource.
- Monitoring, alerts, and inventory retain no stale targets.
- Billing and resource graphs reflect the new state.
- Service health and business workflows continue operating.

If a resource reappears after deletion, identify the recreation source: autoscaling, controllers, IaC, backup restores, scheduled jobs, or provider-managed lifecycles. Fix the source of truth before attempting repeated deletion.

## 25. Rollback and stop conditions

Some actions are reversible, others are not. Plans must clearly distinguish them.

Potentially reversible in some cases:

- Disabling/enabling identities.
- Detaching/reattaching listeners or associations.
- Disabling/enabling webhooks.
- Switching bucket policies to read-only.
- Removing DNS records if management control and valid targets remain.

Hard or impossible to reverse:

- Deleting volumes or snapshots without backups.
- Releasing public IPs may forfeit address retention.
- Deleting encryption keys can render data undecryptable.
- Deleting accounts or tenants holding many resources.
- Deleting repositories or artifacts with no copies.
- Purging retention-bound data.

Stop conditions:

- Owner or data owner raises a valid objection.
- New dependencies are discovered.
- Legal holds or retention remain unclear.
- Backups/restores fail validation.
- Resource IDs or scopes mismatch.
- Approval expires.
- Indicators of outage, data loss, or incident appear.
- Automation target is not uniquely identified.

When stopping, record state, reason, decision-maker, and next steps. Never press ahead simply because the change window is ending.

## 26. Automating orphan detection with guardrails

Automation suits detecting and prioritizing candidates. Automated deletion should apply only to resource types, conditions, and scopes explicitly approved by policy.

Required guardrails:

- Complete and synchronized inventory.
- Stable resource IDs and owner metadata.
- Per-resource-type rules.
- Appropriate observation windows.
- Exclusions for DR, legal holds, and regulated assets.
- Grace periods and owner notifications.
- Quarantine before deletion where needed.
- Approval gates by risk tier.
- Dry-runs and target-list previews.
- Explicit allowlists or policy scopes.
- Rate limits and batch sizes.
- Immutable or protected audit logs.
- Verification and rollback strategies.
- Automation kill switch.

Conceptual logic example:

~~~text
for each candidate resource:
    if resource has legal_hold or protected_tag:
        skip and record reason
    if owner is unknown:
        mark needs_review
        notify asset_governance
        continue
    if dependency_check is incomplete:
        mark needs_review
        continue
    if no_usage_window is shorter than policy_window:
        continue
    if resource is not confirmed orphan:
        continue
    create quarantine proposal
    wait for approval and grace period
    recheck owner, dependency and exposure
    if all deletion gates pass:
        delete exact resource_id
        verify absence and residual references
        record evidence
~~~

This is illustrative pseudocode. Do not use it directly as a production deletion script. Real rules require testing, review, and integration with organizational policies.

## 27. Preventing orphaned resources from reappearing

Prevention must begin at resource creation and continue through decommissioning.

Controls:

- Mandate owner, service ID, environment, and cost center at provisioning time.
- Use standardized IaC or catalogs to track creation sources.
- Attach expiry dates to temporary resources.
- Automatically remind owners before expiry.
- Require change tickets for public IPs, DNS, listeners, and privileged identities.
- Use short-lived credentials and workload identities.
- Maintain vendor and project offboarding workflows.
- Build linked dependency graphs and service catalogs.
- Periodically scan for orphan candidates and unmanaged assets.
- Embed decommission checklists into the change lifecycle.
- Check IaC drift and manually created resources.
- Require periodic owner attestations for critical resources.
- Record deletion evidence in audits and asset lifecycle records.

Owner tags alone are insufficient without mechanisms verifying the person remains accountable. Ownership needs a team, contact, or service record transferable when personnel change.

## 28. Metrics and reporting

Measurement helps assess attack surface reduction and lifecycle quality.

| Metric | Meaning |
|---|---|
| Orphan candidate count | Number of detected resources requiring verification. |
| Confirmed orphan count | Number of resources confirmed lacking valid owners/dependencies. |
| Time to owner resolution | Time to identify an owner for candidates. |
| Quarantine aging | Time resources spend in quarantine status. |
| Deletion completion rate | Percentage of resources deleted after approval. |
| Reappeared resource rate | Percentage of resources recreated by IaC/controllers or other processes. |
| Public orphan exposure | Count of orphaned public IPs, DNS, endpoints, or storage. |
| Orphan credential count | Count of identities/keys/tokens lacking owners or workloads. |
| Data retention exceptions | Number of resources retained under legal/retention/DR. |
| Verification coverage | Percentage of deletions with complete post-change verification. |
| False deletion rate | Cases requiring restore or reopening due to mistaken deletion. |
| Cost reduction | Cost eliminated after confirming resources are decommissioned. |

Do not set targets based solely on deletion counts. A team might lower orphan counts by tagging arbitrarily or deleting resources prematurely. Track false deletions, service impact, residual exposure, and exception aging alongside cost reduction.

## 29. Practical scenario: dangling DNS after application retirement

A team retired the app `portal-old.example.test`. Compute and the load balancer were deleted, yet the DNS CNAME still pointed to a hostname of a released cloud service. A scanner reported subdomain takeover risk.

Analysis:

1. Verify DNS zone, CNAME target, and change timestamp.
2. Check service provider resource ID and ownership status.
3. Identify certificate SANs, wildcards, and clients still calling the hostname.
4. Check redirects, OAuth callbacks, webhooks, and email links.
5. Confirm application owner and decommission change record.
6. Determine whether the provider allows reclaiming the target via docs/read-only API.
7. Never attempt to claim the target without authorization.
8. Approve removing the DNS record and certificate references.
9. Monitor TTL/propagation from appropriate resolvers.
10. Rescan the hostname and check for similar records in other zones.
11. Update inventory, domain register, and decommission checklist.

If the hostname is still used in callbacks or customer documentation, coordinate migration before deletion. If the target is claimable, prioritize addressing the exposure under incident/security workflows.

## 30. Practical scenario: service account without an owner

A service account `legacy-exporter` has no current owner. IAM reports last-used 120 days ago, yet the account still holds read permissions to a bucket containing customer data. A quarterly job may use this account.

Handling:

- Check schedulers, job histories, pipelines, and audit logs across more than a quarter if needed.
- Locate all policy attachments and workload identity references.
- Identify buckets, prefixes, and data types the account can read.
- Query service catalog owners and data owners.
- Inspect DR/runbooks and batch processing schedules.
- If the job remains valid, migrate it to an owned identity with narrowed scope.
- If no longer used, revoke keys/tokens and disable the account per change plan.
- Verify old credentials no longer authenticate and policies are removed.
- Monitor for failed jobs or authentication attempts after disabling.
- Delete the account once the grace period ends and approval is obtained.

Do not delete an account solely from a last-used signal. Quarterly workflows may not appear in short observation windows.

## 31. Delete orphan resource checklist

### Detection and verification

- [ ] Resource has a stable ID and exact account/project/region.
- [ ] Inventory, CMDB, IaC, and telemetry are reconciled.
- [ ] Owner, service owner, and data owner are identified or escalated.
- [ ] Dependency graph covers DNS, network, identity, storage, and workloads.
- [ ] Orphaned resources are distinguished from idle, standby, DR, and unmanaged resources.
- [ ] Exposure, data, permissions, and business impact are assessed.
- [ ] Retention, legal holds, backups, and recovery requirements are checked.

### Approval and execution

- [ ] Change plan states exact resource IDs, sequence, and implementer.
- [ ] Approval matches risk tier.
- [ ] Quarantine/grace period is completed or has an exception justification.
- [ ] Backups/preservation are verified if needed.
- [ ] Rollback and stop conditions are defined.
- [ ] Deletion targets exact IDs, never ambiguous wildcards.
- [ ] Audit logs and evidence are recorded.

### Verification and prevention

- [ ] Resource no longer exists in inventory/provider scope.
- [ ] Residual DNS, routes, credentials, and dependencies are handled.
- [ ] IaC/controllers do not unexpectedly recreate the resource.
- [ ] Service health and valid workflows are unaffected.
- [ ] CMDB, service catalog, billing, and monitoring are updated.
- [ ] Exceptions have an owner, expiry, and review date.
- [ ] Lifecycle guardrails are improved to prevent recurrence.

## 32. Common mistakes

**Deleting solely for lack of traffic.** Resources may serve DR, batch jobs, or long business cycles. Use appropriate observation windows and confirm with owners.

**Treating missing tags as orphaned.** Metadata may simply be out of sync. Check CMDB, IaC, service catalog, and owners.

**Deleting volumes or snapshots alongside a decommissioned VM.** Storage may be the sole backup or required for retention. Verify data owners and recovery requirements.

**Deleting only runtime resources.** IaC or GitOps may recreate them. Fix the source of truth and verify reconciliation.

**Releasing public IPs before removing DNS.** DNS or vendor allowlists may point to reassigned addresses. Handle all references before release.

**Revoking credentials without finding consumers.** Valid jobs or integrations may break. Trace dependencies and prepare rotation.

**Bulk deleting by name.** Names can collide across accounts, regions, or environments. Use stable resource IDs and review targets.

**Skipping grace periods.** Owners or consumers may not respond immediately. Apply timeframes based on policy and risk.

**Failing to store evidence.** Unable to prove why deletion occurred or investigate impacts. Retain approvals, targets, timestamps, and verification.

**Counting deleted resources as success.** This can incentivize premature deletion. Track false deletions, residual exposure, and recurrence.

## 33. Completion criteria

A Delete orphan resource process achieves quality when it can prove:

- Orphan candidates are detected from reliable inventory and telemetry sources.
- Owners, data owners, and dependencies are verified.
- Orphaned resources are distinguished from idle, standby, DR, and unmanaged resources.
- Exposure, data, permissions, retention, and blast radius are assessed.
- Resources holding evidence or under legal hold are preserved per process.
- Quarantine, grace periods, and approvals comply with policy.
- Deletion uses exact resource IDs and a controlled change plan.
- Backups, rollbacks, and stop conditions are accounted for.
- Residual DNS, credentials, policies, storage copies, and dependencies are handled.
- Post-delete verification proves the resource is gone and valid systems remain operational.
- IaC, controllers, CMDB, service catalog, billing, and monitoring are updated.
- Audit trails, owners, and evidence exist for the deletion decision.
- Lifecycle guardrails ensure new resources always have owners, expiry, and decommission paths.
- Metrics track exposure reduction alongside accidental deletions and reappearances.

If ownership, dependencies, retention, or deletion scope cannot be verified, hold the resource in a review or quarantine state per policy. A resource should be deleted only when evidence and approvals show it is safe to do so.

## Key terms to remember

- **Orphan resource:** a resource still existing yet lacking a confirmed owner, purpose, or valid dependency.
- **Idle resource:** a resource with low activity that still has an owner or purpose.
- **Standby/DR resource:** a resource kept for redundancy or disaster recovery.
- **Asset inventory:** a catalog of assets, owners, environments, and states.
- **Dependency graph:** a model of relationships between resources and dependent components.
- **Quarantine:** a state restricting access or usage during verification.
- **Grace period:** a waiting period prior to executing deletion.
- **Decommission:** the process of retiring a service and handling related resources.
- **Dangling DNS:** a DNS record pointing to a target resource no longer under control.
- **Legal hold:** a requirement to preserve data for legal or investigative purposes.
- **Retention:** duration and conditions for retaining data.
- **IaC:** managing infrastructure via version-controlled source code.
- **Blast radius:** potential scope of impact when changing or deleting a resource.
- **Post-delete verification:** checks after deletion confirming resources and leftover references are handled.
- **False deletion:** accidentally deleting a still-needed resource, causing outages or data loss.
