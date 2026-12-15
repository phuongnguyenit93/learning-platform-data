# Attack Surface Review

An attack surface review is a systematic evaluation of assets, entry points, data flows, identities, trust boundaries, configurations, and dependencies to identify where a system can be reached or impacted. A review combines inventory, discovery, architecture, threat modeling, configuration checks, operational evidence, and scoped testing to assess the actual attack surface.

A review does not only ask "what vulnerabilities exist?" but also asks "what is exposed, who can access it, what are the paths to critical resources, what controls protect each boundary, and what changes increase risk?". The results should identify unmanaged assets, unintended exposure, overly broad permissions, unprotected data flows, non-functioning controls, and areas lacking evidence.

The goal is to produce a verifiable picture of the attack surface at a point in time, prioritize by impact and exploitability, assign remediation owners, retest, and update the inventory. Reviews must repeat on a schedule and be triggered by changes in architecture, deployment, identity, network, cloud, partners, or incidents.

## 1. What is an attack surface review?

An attack surface review is the process of examining a system's scope from the perspective of the paths an attacker could use to reach, read, modify, or disrupt assets. It covers both public and internal assets, the control plane and data plane, human identities and workloads, and applications and infrastructure.

A review must answer:

- What assets exist and who owns them?
- Through which endpoints, protocols, identities, or network paths are assets accessed?
- What data crosses each trust boundary?
- Which principals can perform actions on resources?
- Are there indirect paths for privilege escalation or lateral movement?
- Which controls prevent or detect each path?
- What evidence confirms configuration and runtime behavior?
- What changes have occurred since the previous review?

A review is a continuous risk evaluation and management activity. A single scan or penetration test provides only a portion of the evidence for a review.

## 2. Objectives and outputs

Useful outputs of an attack surface review include:

- An asset inventory with owners and verification status.
- A list of entry points, exposures, and endpoints.
- Diagrams of data flows, trust boundaries, and the control plane.
- A list of identities, roles, service accounts, and external trusts.
- Attack paths with evidence and realistic preconditions.
- Findings prioritized by risk and blast radius.
- A remediation plan with owners, deadlines, and verification.
- Exceptions with compensating controls, expiry, and approvers.
- Coverage gaps and plans to add telemetry/discovery.

Do not measure success by the number of findings. A good review clarifies which parts have been verified, which parts lack evidence, and which risks need to be addressed first.

## 3. Distinguishing review, discovery, vulnerability scan, and penetration test

| Activity | Primary Question | Output |
|---|---|---|
| Asset discovery | What assets exist? | Inventory and coverage gaps |
| Attack surface review | What is the state of access paths and controls? | Risk assessment, attack paths, remediation |
| Vulnerability scanning | Are there signs of known vulnerabilities? | Scan findings and evidence |
| Configuration review | Does configuration follow the baseline? | Drift, misconfigurations, and exceptions |
| Penetration test | Within the authorized scope, which paths can be exploited? | Exploit validation and impact |
| Architecture/threat review | Does the design have appropriate trust boundaries and controls? | Threat scenarios and design actions |

These activities complement one another. Scanning does not detect every logic flaw or indirect permission; penetration testing does not prove the entire inventory is covered; architecture review does not prove runtime configuration is correct.

## 4. Defining scope and boundaries

The scope must clearly describe:

- Modules, applications, services, tenants, accounts, and environments.
- Domains, hostnames, IP ranges, APIs, and network zones.
- Cloud projects/subscriptions/accounts and clusters.
- Repositories, pipelines, registries, and deployment systems.
- Identity providers, federation, and third-party integrations.
- Data classes, business processes, and critical resources.
- Read-only actions, active checks, or permitted changes.
- Timeframe, load limits, stop conditions, and contacts.

Explicitly document out-of-scope items and the rationale. If an out-of-scope service is a dependency of an in-scope asset, record the relationship and testing limits; do not expand into other systems on your own.

## 5. Identifying crown jewels and business impact

Before evaluating exposure, identify high-value assets:

- Identity providers, IAM, signing keys, and secret managers.
- Production databases, object storage, and backups.
- Payment, payroll, customer data, or business-critical records.
- Source repositories, build systems, and artifact signing.
- Cloud management plane, Kubernetes control plane, and audit platforms.
- DNS, network controls, and certificate authorities.

For each asset, record confidentiality, integrity, availability, regulatory/business impact, owner, and recovery objectives. Attack paths to assets with a large blast radius must take priority over less sensitive endpoints even if both have findings.

## 6. Asset inventory and ownership

The inventory should include:

- Hosts, VMs, containers, clusters, serverless functions, and appliances.
- Web apps, APIs, mobile apps, admin portals, and endpoints.
- Databases, caches, brokers, storage, queues, and data pipelines.
- Domains, DNS zones, certificates, public IPs, and load balancers.
- Users, groups, service accounts, workload identities, and vendor principals.
- Repositories, packages, images, pipelines, runners, and integrations.
- SaaS tenants, OAuth apps, webhooks, and external connections.

Each asset needs a unique ID, owner, environment, location, purpose, exposure, data classification, dependencies, lifecycle state, and last verified timestamp. Assets without an owner or with unknown status must be flagged as coverage gaps.

## 7. Discovery and multi-source reconciliation

Do not rely on a single source. Combine:

- CMDB/asset inventory and cloud resource APIs.
- DNS, certificate transparency, and domain registries within authorized scope.
- Network flows, firewalls, load balancers, and gateway configurations.
- Kubernetes APIs, container registries, and orchestration metadata.
- Repositories, IaC, pipelines, and deployment manifests.
- Identity directories, IAM exports, and SaaS admin inventories.
- Vulnerability scanners and endpoint management.
- Logs, telemetry, service catalogs, and owner attestations.

Compare desired state with runtime state. Different sources may synchronize with delays or use different identifiers; record timestamps, confidence, and reconciliation methods.

## 8. Entry points and exposed services

List points capable of receiving requests or connections:

- Public web/API endpoints.
- Admin consoles, management APIs, and remote access.
- VPN, SSH, RDP, database listeners, and broker listeners.
- Webhooks, callbacks, file upload, and import endpoints.
- Email gateways, identity endpoints, and federation callbacks.
- Cloud metadata/service endpoints.
- Partner integrations, vendor access, and support channels.

For each entry point, record protocol, port, authentication, authorization, rate limit, TLS, owner, network source, and data handled. Verify the actual endpoint rather than relying solely on source configuration.

## 9. External and internal attack surface

The external attack surface consists of assets reachable from the Internet or partners outside the trust boundary. The internal attack surface consists of services, ports, control planes, identities, and data paths reachable after an attacker gains a foothold.

Review both:

- Unintended public exposure.
- Private services accessible from multiple subnets/tenants.
- Lateral movement between workloads.
- Management ports or metadata endpoints.
- Shared clusters and shared identities.
- Partner/VPN routes and cross-account trusts.
- Internal DNS and service discovery.

Do not ignore internal exposure simply because a perimeter firewall exists. A compromised workload can leverage internal services and pre-granted permissions.

## 10. Data flows and trust boundaries

Map data paths from source to destination, including:

- Producers, consumers, APIs, brokers, and storage.
- Proxies, gateways, service meshes, and connectors.
- Encryption termination and plaintext processing points.
- Tenants, accounts, regions, and external organizations.
- Retries, DLQs, caches, archives, backups, and exports.
- Identity/authorization decisions at each hop.

Record sensitive data, purpose, retention, encryption, owner, and access controls. Mark boundaries where data crosses into a different trust domain or where a service can read plaintext.

## 11. Identity and access review

Review human, workload, service, device, and external identities:

- Which principals have access to the asset?
- Are role assignments direct or via groups/inheritance?
- Are there nested groups or federation?
- Is the scope broader than needed?
- Are there permissions to create new roles, credentials, or policies?
- Do tokens, sessions, and keys have expiry/revocation?
- Do service accounts have owners and consumers?
- Does vendor/support access have JIT, approval, and expiry?

Compute effective access instead of only reading direct assignments. Look for privilege escalation paths through group membership, role assignment, impersonation, token exchange, and secret access.

## 12. Web, API, and application review

Check:

- Exposed hostnames, routes, endpoints, and versions.
- Authentication, sessions, authorization, and tenant binding.
- Input validation, uploads, parsers, and deserialization.
- CORS, CSRF, security headers, and redirects.
- API schemas, rate limits, object-level access, and error handling.
- Admin/debug endpoints, health checks, and feature flags.
- Secrets, tokens, and PII in URLs, logs, traces, or responses.
- Dependencies, frameworks, runtimes, and build artifacts.

Review business logic and object ownership alongside technical scanning. An endpoint with TLS and authentication can still allow access to another tenant's objects if authorization is flawed.

## 13. Network and remote access review

Review:

- Public IPs, listeners, ports, and routes.
- Firewalls/security groups/network policies.
- VPN, bastion, ZTNA, and remote administration.
- DNS zones, records, resolvers, and split-horizon.
- Peering, transit gateways, NAT, and egress.
- Separation between management networks and data networks.
- Plaintext protocols and TLS termination.
- Temporary rules or expired exceptions.

Compare actual flows with intended paths. A firewall rule may be created by automation or inherited from a parent scope; it is necessary to know the actor and policy source.

## 14. Cloud, container, and orchestration review

Check:

- Public storage, snapshots, images, and backups.
- IAM roles, trust policies, managed identities, and metadata access.
- Cloud management APIs and delegated admins.
- Kubernetes RBAC, service accounts, Secrets, and admission policies.
- Pod security, host network, privileged containers, and volume mounts.
- Registry permissions, image provenance, and digest pinning.
- Controllers/operators and cluster-wide permissions.
- Multi-region replication and cross-account sharing.

Review both the control plane and the data plane. A permission to create Pods or modify deployments can open a path to Secrets or workload identities if the relevant boundaries are not restricted.

## 15. Supply chain and CI/CD review

Review:

- Source repositories, protected branches, and code owners.
- Build runners, workflow permissions, and secret exposure.
- Dependencies, package registries, and container registries.
- Artifact signing, provenance, and deployment sources.
- Environment approvals and production promotion.
- OIDC federation, client secrets, and deploy roles.
- Third-party plugins/actions/connectors.
- IaC state, plan output, and configuration artifacts.

Identify where untrusted code can run and which identities are granted to jobs. Separate build/test from publish/sign/deploy and inspect trust conditions for workload federation.

## 16. Configuration and hardening review

Compare runtime configurations against baselines:

- Default accounts and default credentials.
- TLS, certificates, ciphers, and plaintext fallbacks.
- Security headers, CORS, and debug mode.
- IAM policies, wildcard permissions, and public access.
- Logging, audit retention, and alerts.
- Secret references, key storage, and rotation.
- Backups, restores, replication, and encryption.
- Unused services, listeners, plugins, and features.

Every exception requires an owner, rationale, compensating controls, and expiry. Do not treat one generic baseline as suitable for every type of endpoint; profiles must match function and trust boundaries.

## 17. Attack path and relationship analysis

An attack path is a chain of relationships that allows a principal to move from an entry point to a target asset. The review must connect:

- Initial access and sessions.
- Identity/group/role assignments.
- Secret/key access.
- API, controller, and management actions.
- Network routes and service reachability.
- Deployment/artifact trust.
- Data access or control plane changes.

For each edge, record preconditions, permissions, scope, conditions, evidence, and owner. Classify as confirmed, inferred, or unknown; do not treat the mere existence of a node as proof of a feasible attack path.

## 18. Control effectiveness and defense in depth

Evaluate controls across multiple layers:

- Prevent: MFA, least privilege, segmentation, validation, encryption.
- Detect: auditing, alerting, anomaly detection, configuration drift.
- Respond: revoke, isolate, rollback, rotate.
- Recover: restore, rebuild, verify, post-incident review.

Verify that controls operate at runtime and cannot be bypassed via another path. For example, MFA on an admin portal does not protect legacy API keys; TLS at a gateway does not protect plaintext backend traffic; a deny policy does not help if the principal has permission to edit the policy.

## 19. Change-driven and scheduled reviews

The attack surface changes when:

- Adding domains, endpoints, services, or tenants.
- Opening listeners, routes, or external integrations.
- Changing IdPs, roles, groups, federation, or service accounts.
- Deploying new images, pipelines, controllers, or plugins.
- Changing schemas, data flows, brokers, or storage.
- Upgrading firmware, runtimes, or platforms.
- M&A, vendor onboarding, or region migrations.
- Incidents, credential compromises, or policy exceptions.

Periodic reviews uncover drift; change-driven reviews detect risks before changes reach production. Frequency depends on criticality, exposure, and rate of change.

## 20. Continuous discovery and drift detection

Continuous discovery compares inventory and runtime state periodically or on events. Monitor:

- New assets, missing assets, and owner changes.
- New domains/certificates/IPs.
- New listeners/public access.
- Role, policy, group, and federation changes.
- New service accounts/keys/secrets.
- Connectors, webhooks, and cross-account trusts.
- Runtime images, deployments, and network paths.

Do not automatically treat all drift as malicious. Attach change records, actors, and context; prioritize verifying drift that affects public exposure, identity, data, or the control plane.

## 21. Evidence and confidence

Each finding needs sufficient evidence for others to re-verify:

- Source and timestamp.
- Asset ID, endpoint, or principal.
- Relevant configurations or logs.
- Test method and expected/observed results.
- Environment and scope.
- Confidence: confirmed, likely, or unknown.
- Owner confirmation and limitations.

Do not include unnecessary secrets, tokens, or personal data in evidence. Mask sensitive values while retaining enough identifiers for correlation.

## 22. Risk scoring and prioritization

Prioritization should not rely solely on scanner severity. Consider:

- Exposure: public, partner, internal, or isolated.
- Asset criticality and data classification.
- Exploitability and preconditions.
- Privilege and blast radius.
- Attack paths to crown jewels.
- Control effectiveness and detection.
- Age, exploit evidence, and change context.
- Recovery difficulty and business impact.

A finding on a critical asset or one with a privilege escalation path may require high priority even if a scanner rates it medium. Document the rationale and data sources for the decision.

## 23. Remediation and verification

Remediation must include:

- Description of the root cause and desired behavior.
- Accountable owner and deadline.
- Replacement controls or configuration changes.
- Dependency and impact analysis.
- Rollback/recovery plan.
- Post-deployment evidence.
- Retest under the original conditions.
- Updates to the inventory and attack paths.

Close a finding when there is evidence that the control is functioning. If only one endpoint is patched while the image, template, or automation continues to recreate the old configuration, the remediation is not durable.

## 24. Exceptions and risk acceptance

Exceptions must be governed when immediate remediation is not possible:

- Specific asset, flow, or control.
- Technical/business justification.
- Risk owner and approver.
- Compensating controls.
- Exposure and data limits.
- Expiry/review date.
- Remediation roadmap.
- Triggers to revoke the exception.

Do not use exceptions as a substitute for inventory or review. Expired exceptions must be re-evaluated, not automatically renewed.

## 25. Review governance and stakeholders

An attack surface review typically requires coordination among:

- Application/service owners.
- Security architecture and AppSec.
- IAM/identity platform teams.
- Cloud/platform/network teams.
- DevOps/CI/CD and supply chain teams.
- Data owners and privacy teams.
- Operations/SRE and incident response.
- Vendor/partner owners when external trust exists.

Each finding needs a single accountable owner for remediation. The security team coordinates and verifies, while asset owners must confirm purpose, dependencies, and business impact.

## 26. Review workflow

```mermaid
flowchart TD
    A[Define scope and objectives] --> B[Discover and reconcile assets]
    B --> C[Map entry points and data flows]
    C --> D[Review identity, config and trust]
    D --> E[Build attack paths and validate evidence]
    E --> F[Prioritize risks]
    F --> G[Assign remediation and exceptions]
    G --> H[Retest and verify]
    H --> I[Update inventory and schedule next review]
```

If missing scope or ownerless assets are discovered, record them as coverage gaps and request a scope adjustment through governance processes. Do not pivot into out-of-scope systems on your own.

## 27. Scoped attack surface review testing

Reviews can use read-only inspection, policy simulation, configuration scanning, and active testing within authorized scope.

The plan should document:

- Modules, tenants, accounts, clusters, domains, and environments.
- In-scope assets, endpoints, identities, and data flows.
- Methods: inventory, config review, scanning, policy simulation, or testing.
- Load, time, and request limits.
- Operations that may alter state.
- Prohibition on accessing out-of-scope data or establishing persistence.
- Stop conditions and contacts.
- Evidence and data protection measures.

Steps:

1. Confirm scope and owners.
2. Reconcile asset inventory against runtime.
3. Check entry points and exposure.
4. Review identities, effective permissions, and external trusts.
5. Trace data flows and trust boundaries.
6. Construct attack paths based on permissions/evidence.
7. Verify controls using safe tests or simulators.
8. Record findings, confidence, and business impact.
9. Retest after remediation.
10. Update inventory, exceptions, and review dates.

Do not scan or exploit out-of-scope systems. Any test that generates load, modifies policies, or has side effects requires separate approval.

## 28. Review reporting

A review report should contain:

- Executive summary and scope.
- Verified assets/entry points.
- Coverage gaps and limitations.
- Data flows/trust boundaries.
- Notable identities and attack paths.
- Findings with evidence, impact, and confidence.
- Prioritized remediation.
- Exceptions and risk acceptances.
- Owners, deadlines, and retest criteria.
- Inventory snapshot and review date.

Distinguish verified findings from assumptions or recommendations. Do not bundle unrelated root causes into a single finding that is hard to assign to an owner.

## 29. Inventory for attack surface reviews

| Field Group | Suggested Fields | Purpose |
|---|---|---|
| Review | Review ID, date, scope, reviewer | Identify the review instance |
| Asset | ID, type, owner, environment, criticality | Asset details |
| Exposure | Endpoint, protocol, network, public/internal | Entry point |
| Data | Classification, source, destination, retention | Data flow |
| Identity | Principal, role, scope, external trust | Permissions |
| Control | MFA, TLS, ACL, logging, segmentation | Protection |
| Attack path | Entry, edge, target, precondition | Attack path |
| Finding | Risk, evidence, confidence, status | Results |
| Remediation | Owner, action, deadline, retest | Fix tracking |
| Exception | Reason, approver, control, expiry | Risk acceptance |
| Coverage | Source, last observed, unknown area | Coverage level |
| Governance | Change reference, next review | Lifecycle |

Example record:

```yaml
review_id: orders-production-surface-review
scope:
  application: orders-platform
  environment: production
  domains:
    - api.example.invalid
  cloud_scope: approved-production-account
review:
  date: recorded-in-evidence
  owner: orders-platform
coverage:
  sources:
    - cloud-inventory
    - dns-and-certificate
    - iam-export
    - deployment-config
  last_reconciled: recorded-in-evidence
findings:
  - id: finding-backend-transport
    asset: orders-api-backend
    risk: medium
    confidence: confirmed
    owner: platform-network
    status: remediation-planned
exceptions: []
next_review:
  trigger: major-network-or-identity-change
```

Values are illustrative only. Do not store credentials or sensitive payloads in the review inventory; use references and masked evidence.

## 30. Metrics and coverage

Trackable metrics:

| Metric | Meaning |
|---|---|
| Percentage of assets with an owner and last verified timestamp | Measures inventory quality |
| Percentage of public endpoints reviewed | Measures external coverage |
| Percentage of data flows with an owner and classification | Measures flow coverage |
| Number of assets without an owner or verification source | Measures blind spots |
| Number of verified attack paths to crown jewels | Measures path visibility |
| Percentage of findings with evidence and retest | Measures quality |
| On-time remediation rate | Measures execution |
| Number of overdue exceptions | Tracks accepted risk |
| Time from change to review | Measures change responsiveness |
| Number of out-of-workflow drifts | Measures continuous monitoring |

Each metric must define its denominator, data source, owner, and cadence. High coverage does not automatically mean safety; evidence quality and control effectiveness must still be evaluated.

## 31. Practical example: reviewing the attack surface of an API platform

An API platform has a public gateway, two backend services, a database, a message broker, and a CI/CD pipeline. The old inventory listed only the gateway and database; it omitted service identities, broker consumers, pipeline runners, and backend hops.

The review discovered:

| Observation | Risk | Remediation Approach |
|---|---|---|
| Backend service lacks an owner in inventory | Unclear accountability and exposure | Add owner and dependencies |
| Gateway-to-backend uses HTTP | Plaintext payloads inside subnet | Enable TLS re-encryption |
| Broker ACL uses a shared principal | Consumer compromise expands read scope | Separate identities and topic ACLs |
| CI runner has a broad deploy role | Pipeline compromise can replace workloads | Restrict federation and deploy scope |
| No review trigger when adding APIs | New endpoints may go unassessed | Integrate review into change workflow |

The team expanded the asset/flow inventory, separated principals, enabled backend TLS, narrowed the deploy role, and required review before exposing new public APIs. Retesting confirmed the edges were restricted and evidence was recorded per asset.

This example shows that an attack surface review must include intermediate assets and the control plane, not only user-facing endpoints.

## 32. Common mistakes

- **Using scanners only:** misses identity, logic, trust, and dependencies.
- **Reviewing only public assets:** overlooks internal lateral movement.
- **Inventory without owners:** findings cannot be remediated durably.
- **Inspecting only desired state:** runtime may have drifted.
- **Checking only direct permissions:** misses groups, federation, and delegation.
- **Not mapping retries/DLQs/archives:** misses copies of data.
- **Closing findings after editing source config:** runtime or templates may still be misconfigured.
- **Not documenting limitations:** creates a false sense of complete coverage.
- **Using scanner severity as the sole priority:** ignores business impact and blast radius.
- **Exceptions without expiry:** risks persist indefinitely.
- **Not retesting:** no confirmation that controls actually work.
- **Not tying reviews to changes:** the attack surface quickly becomes stale.

## 33. Attack surface review checklist

- [ ] Scope, owners, environments, and permitted actions are defined.
- [ ] Crown jewels and business impact are documented.
- [ ] Inventory includes asset ID, owner, criticality, and last verified timestamp.
- [ ] Discovery reconciles multiple sources and desired/runtime state.
- [ ] Entry points, protocols, exposure, and authentication are verified.
- [ ] External and internal attack surfaces are examined.
- [ ] Data flows and trust boundaries are mapped, including secondary hops.
- [ ] Identities, effective permissions, and external trusts are reviewed.
- [ ] Web/API, network, cloud, container, and supply chain layers are examined.
- [ ] Configuration baselines, default accounts, and exceptions are checked.
- [ ] Attack paths include preconditions, edges, evidence, and confidence.
- [ ] Control effectiveness is verified, not just assumed from configuration.
- [ ] Findings include risk, owner, deadline, and remediation.
- [ ] Exceptions have approvers, compensating controls, and expiry.
- [ ] Testing is scoped and causes no unauthorized impact.
- [ ] Reports state coverage gaps and limitations.
- [ ] Retesting confirms remediation.
- [ ] Inventory and review dates are updated.
- [ ] Change triggers and continuous discovery are established.
- [ ] Metrics have sources, denominators, owners, and cadences.

An attack surface review produces a verifiable picture of a system's assets, entry points, identities, data flows, trust boundaries, and attack paths. When reviews combine multi-source discovery, runtime evidence, attack path analysis, risk prioritization, remediation ownership, and retesting, organizations can detect changes that increase exposure before they become real exploitation paths.
