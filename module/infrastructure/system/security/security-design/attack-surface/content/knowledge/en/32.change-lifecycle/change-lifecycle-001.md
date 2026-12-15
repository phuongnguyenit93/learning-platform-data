# Attack surface baseline

An attack surface baseline is the verified reference state of a system's assets, entry points, identities, configurations, network paths, data flows, trust boundaries, and security controls at a point in time. The baseline shows what the organization manages, which assets are permitted to exist, which exposures are intentional, who is responsible, which configurations are accepted, and what evidence confirms that state.

A baseline is the foundation for recognizing change. When a new domain appears, a listener is opened, a role is assigned, a certificate changes, a service account is created, or a data flow moves to another trust domain, the system can compare against the baseline to determine whether it is an approved change, drift that requires investigation, or a new exposure.

The goal is to create a baseline with a clear scope, trusted data sources, owner, version, approval, evidence, and review schedule; then maintain it across the change lifecycle. A baseline is not a static configuration list created once and forgotten. It must reflect the runtime state, the desired state, and active exceptions.

## 1. What is an attack surface baseline?

An attack surface baseline is a standardized set of information accepted by the organization as a reference point for managing the attack surface. It can include:

- Asset inventory and owner.
- Domain, endpoint, public IP, port, and protocol.
- Identity, role, group, service account, and external trust.
- Network zone, route, firewall, and management access.
- Application/API, version, feature, and configuration.
- Data flow, trust boundary, storage, and retention.
- Certificate, key reference, and encryption policy.
- CI/CD, repository, artifact, and dependency.
- Logging, monitoring, alert, and response path.
- Exception, risk acceptance, review date, and evidence.

The baseline must distinguish the desired state from the observed state. The desired state is the approved configuration; the observed state is what discovery sources or runtime telemetry record. A discrepancy between the two states may be legitimate drift, a change not yet updated in the baseline, or an indicator of compromise.

## 2. Why is a baseline needed?

Without a baseline, an organization struggles to answer:

- Is a new asset approved?
- Which public endpoints are intentional?
- Which IAM permissions or firewall rules just changed?
- Which certificates or service accounts were added?
- Did a service open an additional data flow?
- Does the current configuration differ from the reviewed state?
- Which assets no longer have an owner or purpose?
- What did an incident change compared to the prior state?

A baseline provides a comparison point to detect changes, support investigation, assess impact, plan remediation, and prove coverage. It also helps distinguish approved changes from drift of unknown origin.

## 3. Baseline, inventory, policy, and runtime state

| Concept | Role | Question |
|---|---|---|
| Inventory | List of assets and relationships | What exists? |
| Baseline | Verified reference state | Which state is accepted? |
| Policy | Rules and standards | What is permitted? |
| Desired state | Expected/approved configuration | What state should the system be in? |
| Observed state | Observed state | What state is the system currently in? |
| Drift | Difference between observed and baseline/desired | What changed? |

An inventory may contain unapproved assets; the baseline must classify their state and decide how to handle them. Policy describes general rules; the baseline records how rules are applied to a specific scope.

## 4. Baseline scope and boundary

A baseline must clearly state:

- Module/application/service and business process.
- Environment: development, test, staging, production.
- Cloud account, subscription, project, region, and cluster.
- Domain, IP range, network zone, and external connection.
- Tenant, identity provider, and SaaS integration.
- Data class, crown jewels, and critical resources.
- Vendor-managed components and scope of delegation.
- Data sources, snapshot timestamp, and limitations.

Do not merge production and development into one baseline if they have different trust boundaries or policies. Explicitly document out-of-scope parts and related dependencies to avoid misunderstanding coverage.

## 5. Layers required in an attack surface baseline

| Layer | Reference content |
|---|---|
| Asset | ID, type, owner, purpose, lifecycle |
| Exposure | Endpoint, port, protocol, public/internal |
| Identity | Principal, role, scope, federation, MFA |
| Configuration | Version, feature, hardening setting |
| Network | Zone, route, firewall, egress |
| Data flow | Source, destination, payload, trust boundary |
| Cryptography | TLS, certificate, key reference, rotation |
| Supply chain | Repository, build, artifact, dependency |
| Operations | Logging, monitoring, backup, recovery |
| Governance | Approval, exception, risk owner, review |

Not every field applies to every asset. The baseline schema should support asset-type-specific attributes while keeping common fields for correlation.

## 6. Asset inventory and ownership baseline

Each asset needs:

- Unique asset ID.
- Asset type, product/model, and version.
- Environment, region, account, or tenant.
- Business purpose and data classification.
- Technical owner, business owner, and support contact.
- Lifecycle state: planned, active, deprecated, retired.
- Dependencies and consumer/provider relationships.
- Exposure and last verified timestamp.
- Source of truth and evidence reference.

Assets without an owner, purpose, or verification source must be marked as unknown/orphaned. Do not automatically assign an owner based solely on hostname or project name.

## 7. External and internal exposure baseline

The exposure baseline must record:

- Domain, subdomain, DNS record, and certificate.
- Public IP, listener, port, and protocol.
- API, web app, admin portal, and webhook.
- VPN, bastion, remote access, and management endpoint.
- Which subnets/clusters can access a private service.
- Partner route, peering, private link, and external integration.
- Public storage, snapshot, registry, and artifact.

Exposure must be tied to business purpose, owner, authentication, authorization, network restriction, and monitoring. A public endpoint can be valid if it is approved and protected according to policy.

## 8. Identity and access baseline

Record:

- Human user, group, service account, and workload identity.
- Role, permission, scope, and assignment source.
- Direct, nested group, inherited, and federated access.
- Privileged, JIT/PIM, and break-glass identity.
- MFA, session policy, token lifetime, and credential type.
- External trust, vendor account, and SaaS integration.
- Owner, justification, expiry, and access review date.

The baseline must reflect effective access, not just direct assignments. Record principals that have the ability to create roles, modify trust policies, or issue new credentials.

## 9. Configuration and hardening baseline

By asset type, record:

- OS/runtime/product version and patch level.
- Enabled feature, module, plugin, and service.
- Default/demo account and status.
- Admin interface, debug endpoint, and management port.
- TLS version, certificate validation, and protocol policy.
- Authentication, authorization, session, and rate limit.
- File permission, secret reference, and key storage.
- Logging, audit, backup, and recovery setting.

The baseline must be tied to a specific version and environment. A hardening profile suitable for a web server is not necessarily suitable for a database, IoT device, or legacy appliance.

## 10. Network and trust boundary baseline

Record:

- Network zone, subnet, route, and peering.
- Firewall/security group/network policy.
- Ingress/egress allowlist.
- Management network and workload network.
- DNS resolver, zone ownership, and record policy.
- VPN, bastion, private endpoint, and transit gateway.
- Trust boundaries between tenant, account, region, and vendor.

For each rule, record owner, purpose, source, destination, protocol, port, approval, and expiry if temporary. Broad rules or rules without an owner must be reviewed.

## 11. Data flow and data handling baseline

Record:

- Producer, consumer, API, broker, and storage.
- Payload/data classification and purpose.
- Source/destination, region, and tenant.
- Encryption in transit/at rest.
- Data retention, deletion, archive, and backup.
- Retry queue, DLQ, cache, and replication.
- Trust boundaries and plaintext points.
- Owner and legal/business requirements.

The baseline must include secondary paths. An event may be copied to analytics, a DLQ, an archive, or a vendor connector outside the primary data path.

## 12. Certificate, key, and encryption baseline

Track:

- Certificate issuer, SAN, expiry, and key usage.
- Private key reference, owner, and storage.
- Trust store/CA bundle.
- TLS version, cipher profile, and hostname verification.
- mTLS identity and trust domain.
- IPsec/VPN policy and peer identity.
- Key rotation, revocation, and renewal.
- Legacy protocol exception.

Do not store private keys or secret values in the baseline. Use references and metadata sufficient to identify the owner, consumers, and lifecycle.

## 13. Supply chain and deployment baseline

Record:

- Repository, branch protection, and code owner.
- CI/CD workflow, runner, and identity.
- Dependency/package/container image.
- Artifact signing, provenance, and digest.
- Registry ACL and deployment source.
- IaC module, state backend, and policy gate.
- Production approval and rollback.
- Third-party action/plugin/connector.

The baseline must describe which sources are trusted to push code to production and which identities have permission to publish, sign, or deploy.

## 14. Logging, monitoring, and recovery baseline

Record:

- Audit source and event coverage.
- Log destination, retention, and integrity control.
- Alert rule, owner, and escalation path.
- Asset/configuration drift detection.
- Backup, replication, and restore test.
- Incident response contact and runbook.
- Recovery identity and break-glass process.
- Evidence location and review date.

Do not only record "logging enabled". Verify whether events are sent to an independent storage location and can be retrieved during an incident.

## 15. Data sources and source of truth

A baseline can pull data from:

- CMDB/service catalog.
- Cloud resource API and tags.
- DNS, certificate, and network inventory.
- Identity provider/IAM export.
- IaC, repository, and deployment pipeline.
- Container/Kubernetes inventory.
- Vulnerability scanner and endpoint management.
- Monitoring, flow logs, and audit logs.
- Owner attestation and vendor inventory.

Each field must define a source of truth. For example, owner may come from the service catalog, runtime version from an agent, role assignment from the IAM API, and approval from the change system. When sources disagree, record the conflict rather than picking an arbitrary value.

## 16. Data quality and normalization

The baseline must normalize:

- Asset ID and resource identifier.
- Domain, hostname, IP, and certificate fingerprint.
- Principal, issuer, subject, and tenant.
- Environment, region, and data classification.
- Timestamp and time zone.
- Lifecycle status and owner reference.
- Protocol, port, and configuration field.

Deduplicate based on meaningful identifiers, not just hostname or IP. Shared IPs, aliases, CNAMEs, and autoscaling resources can make multiple records look similar.

## 17. Baseline versioning and evidence

Each baseline snapshot needs:

- Baseline ID/version.
- Scope and environment.
- Snapshot time and source timestamps.
- Creator/reviewer/approver.
- Source references and collection method.
- Known limitations and confidence.
- Change reference compared to the previous version.
- Next review date.

Keep version history to know when an asset, role, endpoint, or data flow changed. Evidence must have integrity and access controls; do not record secrets or sensitive payloads.

## 18. Ownership and approval

A baseline must be confirmed by:

- Technical owner confirming configuration and dependencies.
- Business owner confirming purpose, criticality, and exposure.
- Security/IAM/network owner confirming controls by domain.
- Data owner confirming classification and data flows.
- Risk owner approving remaining exceptions.

Approval should not be just a generic signature. Clearly record who confirms which fields and the scope of responsibility. Significant changes require approval independent from the change creator.

## 19. Creating an initial baseline

Process:

1. Define scope, crown jewels, and trust boundaries.
2. Collect assets from authoritative sources.
3. Correlate and deduplicate.
4. Assign owner, purpose, environment, and classification.
5. Collect endpoints, identities, network, config, and data flows.
6. Compare against policy/hardening baselines.
7. Verify runtime state and unclear items.
8. Record findings, exceptions, and coverage gaps.
9. Review with owners and approve.
10. Store version, evidence, and next review date.

Do not mark a baseline complete while critical assets still lack an owner or evidence. Use a partial/under-review status and explicitly record gaps.

## 20. Desired state and observed state

Desired state is the approved configuration or that declared in IaC/policy. Observed state is the state collected from APIs, agents, scanners, or runtime telemetry.

Compare:

- Resources existing in desired state but absent in runtime.
- Runtime having undeclared assets.
- Roles/permissions differing from policy.
- New listeners or DNS records.
- Changed certificate/key/secret references.
- New data flows or consumers.
- Logging/monitoring disabled or destination changed.

Do not automatically overwrite drift before identifying the source of the change. If the source of truth is compromised, blind reconciliation can persist a malicious state.

## 21. Baseline lifecycle states

Baselines and assets have a lifecycle:

- Draft: collecting data.
- Under review: awaiting owner verification.
- Approved: accepted as a reference.
- Active: used for drift comparison.
- Superseded: replaced by a new version.
- Exception: has a temporarily accepted deviation.
- Retired: asset or baseline is no longer in use.

Maintain links between old and new versions for auditing. Do not delete old baselines when an asset is retired; retain evidence according to retention policy.

## 22. Change triggers and change records

The baseline must be updated when:

- Adding/removing domains, endpoints, services, or cloud resources.
- Opening listeners, routes, public access, or partner connections.
- Changing IdPs, roles, groups, federation, or service accounts.
- Changing data flows, schemas, brokers, or storage.
- Adding repositories, pipelines, registries, or dependencies.
- Upgrading firmware/runtime or changing images.
- Changing certificates, keys, TLS policies, or trust stores.
- Incidents, acquisitions, vendor onboarding, or decommissioning.

A change record needs actor, resource, before/after, purpose, approval, test, rollback, and monitoring. Baseline updates must follow change approval, while also reconciling runtime to detect out-of-workflow changes.

## 23. Drift detection and reconciliation

Drift detection compares the observed state with the approved baseline. Classify:

- Approved change: has a change record and evidence.
- Expected transient: autoscaling, ephemeral resources, or rollouts.
- Unapproved drift: unapproved changes.
- Unknown: insufficient data to conclude.
- Potential compromise: anomalous changes showing attacker indicators.

Reconciliation requires an owner and a decision. Some drift can be auto-remediated; changes to identity, network, audit, or production access require impact checks before reverting.

## 24. Impact analysis before a change

Before making a change, determine:

- Affected assets, services, and tenants.
- Changed entry points and attack paths.
- Expanded/narrowed permissions, identities, and trust boundaries.
- Changed data flows, classification, and retention.
- Certificate, key, and encryption dependencies.
- Monitoring, audit, and recovery.
- Downstream consumers and vendor integrations.

A change can reduce attack surface while simultaneously breaking availability or creating a new bypass. Impact analysis must evaluate security and operations together.

## 25. Baseline for the external attack surface

Record:

- Domain/subdomain, DNS, certificate, and public IP.
- Public web/API/admin endpoint.
- Cloud resource and public storage.
- VPN/remote access and partner gateway.
- SaaS tenant, OAuth app, and vendor integration.
- Owner, authorization, and active monitoring.

Cross-check passive discovery, DNS zones, certificate transparency, and cloud inventory. New assets with unknown owners must be verified; do not run active scans outside scope.

## 26. Baseline for the internal attack surface

Record:

- Internal service, listener, port, and network path.
- Shared cluster, namespace, and service mesh policy.
- Database, broker, cache, and storage.
- Management API, metadata endpoint, and admin network.
- Service account, workload identity, and secret access.
- Internal DNS, peering, and egress.

The internal baseline helps detect lateral movement paths and new services that external scans cannot see.

## 27. Baseline for identity and control plane

Record:

- IdP, federation, tenant, and issuer.
- User/group/service account/workload identity.
- Role assignment, effective access, and privileged roles.
- Management API, controller, operator, and automation.
- CI/CD trust, runner, and deployment identity.
- Secret manager, KMS, CA, and audit administration.

Closely monitor principals capable of creating roles, changing trust, issuing credentials, or disabling auditing. Control plane administrative permissions require an owner, MFA/JIT, and a review cadence.

## 28. Exceptions and risk acceptance

An exception requires:

- Specific asset/field/deviation.
- Technical/business justification.
- Risk owner and approver.
- Compensating controls.
- Exposure/data scope.
- Expiry and review date.
- Remediation roadmap.
- Triggers for revoking the exception.

Exceptions must not obscure the baseline. Store the desired/observed state and the accepted deviation so changes in scope or conditions can be detected.

## 29. Baseline for legacy and unmanaged assets

For legacy assets:

- Record version, owner, and support status.
- Identify protocols/configs that cannot be hardened.
- Restrict network and data scope.
- Add monitoring and compensating controls.
- Set an exception expiry and replacement plan.
- Track firmware/patch support.

For unmanaged assets, prioritize verifying the owner and business purpose. Do not unilaterally remove assets with unknown dependencies; escalate for an owner to claim or decommission following the process.

## 30. Continuous baseline and monitoring

A maintenance model:

- Event-driven updates from cloud/IAM/DNS/change systems.
- Scheduled discovery and reconciliation.
- Daily/weekly drift detection by criticality.
- Scheduled owner/exception reviews.
- Triggered reviews on deployment, acquisition, or incident.
- Periodic snapshots and version control.

Not every field needs updating at the same frequency. Critical exposures, identities, and public endpoints require higher freshness than rarely changing metadata.

## 31. Scoped baseline testing

Testing must define the assets, sources, desired state, observed state, and permitted actions.

The plan should record:

- Scope, environment, and owner.
- Baseline version and source of truth.
- Fields/configurations to compare.
- Read-only inspection or mutating test.
- No modifying production state or reverting drift without approval.
- Query/rate limits and timeframe.
- Stop conditions, rollback, and contacts.
- Evidence and data masking methods.

Steps:

1. Select an approved baseline snapshot.
2. Collect observed state from permitted sources.
3. Normalize and correlate identifiers.
4. Compare desired/observed.
5. Classify approved, transient, unapproved, or unknown drift.
6. Verify owner/change record.
7. Check affected controls and attack paths.
8. Create findings/exceptions or update the baseline after approval.
9. Retest and store evidence.

Do not auto-fix every drift or run active scans outside scope.

## 32. Incident response and baseline snapshots

Baselines are critical evidence during investigations:

1. Retrieve the baseline version prior to the incident timestamp.
2. Compare current assets, identities, policies, routes, and data flows.
3. Identify new assets/permissions and out-of-workflow changes.
4. Preserve audit logs, change records, and observed state.
5. Determine whether the attacker modified the source of truth or automation.
6. Recover from a verified baseline, not from a snapshot that may have been compromised.
7. Update the baseline after containment and review.

A baseline does not replace backups or forensic evidence. Keep both the pre-incident snapshot and the post-remediation state.

## 33. Metrics and quality

| Metric | Meaning |
|---|---|
| Percentage of assets with owner and last verified | Measures coverage |
| Percentage of critical assets with approved baseline | Measures completeness |
| Percentage of fields with source of truth | Measures data quality |
| Count of unknown/unapproved drift | Measures configuration risk |
| Time from change to baseline update | Measures freshness |
| Count of overdue exceptions | Measures governance |
| Percentage of baselines reviewed on time | Measures lifecycle |
| Percentage of findings with evidence and retest | Measures verification |
| Count of out-of-inventory assets | Measures discovery gap |
| Percentage of changes with impact analysis | Measures change control |

Every metric requires a denominator, source, owner, and cadence. A baseline with many fields but no source/evidence is not a trustworthy baseline.

## 34. Practical example: baseline for a production API platform

An API platform has a gateway, backend service, database, message broker, CI/CD pipeline, and cloud IAM. The initial baseline only recorded the gateway and database hostnames. After a review, the team discovered unrecorded service accounts, broker consumers, deployment roles, backend hops, and retry queues.

| Observation | Risk | Remediation |
|---|---|---|
| Backend service has no owner | Nobody reviews exposure | Add owner and purpose |
| Deployment role has Secret read permission | Pipeline compromise can steal credentials | Separate deploy permissions |
| Plaintext backend hop | Data flow violates baseline | Enable TLS re-encryption |
| Uninventoried retry queue | Sensitive payloads persist beyond primary retention | Add DLQ/retention policy |
| Drift not linked to change record | Cannot distinguish legitimate changes | Link events to change workflow |

The team created a new baseline version, assigned owners to each asset, documented identities and data flows, narrowed the deploy role, encrypted the backend hop, and added monitoring for retry/DLQ. The snapshot was approved and used as the reference for drift detection. Retesting confirmed the observed state matched the desired state in scope.

This example shows that a baseline must include intermediate components and control permissions, not just primary endpoints.

## 35. Common mistakes

- **Treating the baseline as a static inventory:** fails to detect drift and changes.
- **Storing only desired state:** misses how actual runtime differs.
- **No source of truth:** conflicting data and hard to verify.
- **Not versioning the baseline:** loses pre/post-change history.
- **Merging all environments:** hides differing trust boundaries and policies.
- **No owner:** nobody is accountable for verification.
- **Exceptions without expiry:** deviations become permanent.
- **Auto-reverting all drift:** can cause outages or mask compromises.
- **Not storing evidence:** unable to re-verify.
- **Baselining only public endpoints:** overlooks internal/control planes.
- **Not linking the baseline to the change workflow:** snapshots quickly become stale.
- **Equating high coverage with safety:** ignores quality and control effectiveness.

## 36. Attack surface baseline management checklist

- [ ] Scope, environment, trust boundaries, and crown jewels are defined.
- [ ] Asset inventory has unique ID, owner, purpose, and lifecycle.
- [ ] External/internal exposures and entry points are recorded.
- [ ] Identities, roles, effective access, and external trusts are inventoried.
- [ ] Networks, routes, firewalls, and management access are recorded.
- [ ] Data flows, classification, retention, and trust boundaries are described.
- [ ] Certificates, key references, and encryption policies have lifecycles.
- [ ] Repositories, pipelines, artifacts, and dependencies are included in the baseline.
- [ ] Logging, monitoring, backup, and recovery are verified.
- [ ] Source of truth, timestamp, and confidence are stored.
- [ ] The baseline has a version, approval, evidence, and next review date.
- [ ] Desired state and observed state are distinguished.
- [ ] Change triggers and impact analysis are integrated.
- [ ] Drift is classified and handled by owners.
- [ ] Exceptions have an approver, compensating control, and expiry.
- [ ] Legacy/unmanaged assets have owners and replacement plans.
- [ ] Continuous discovery and reconciliation have a cadence.
- [ ] Baseline testing is scoped and does not arbitrarily modify production.
- [ ] Incident response uses verified snapshots.
- [ ] Metrics have a source, denominator, owner, and cadence.

An attack surface baseline establishes a verifiable reference state for assets, exposures, identities, data flows, and security controls. When a baseline is versioned and linked to owners, evidence, and the change lifecycle, an organization can recognize drift, assess impact before changes, investigate incidents, and keep the attack surface in a reviewed state rather than relying on an outdated snapshot.