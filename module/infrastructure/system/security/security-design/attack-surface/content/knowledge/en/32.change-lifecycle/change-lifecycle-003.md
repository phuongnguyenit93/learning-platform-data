# New service review

When a new service is introduced into a technology environment, organizations often add multiple components simultaneously: hostnames, APIs, network ports, workloads, service accounts, data stores, deployment pipelines, vendors, and new data flows. Each component can create additional entry points or trust boundaries. Reviewing only business functionality without assessing these changes can lead to a service entering operation with unexpected public endpoints, overly broad permissions, hard-to-manage secrets, or lacking monitoring.

A new service review is the security assessment performed before approving and putting a new service into operation. The evaluation should begin at the proposal stage, follow through design and implementation, and then verify the actual state after release. Results must show which assets the service owns, who it exposes to, what data it processes, which systems it depends on, who is accountable, and what conditions must be met before operation.

After this lesson, learners can:

- Identify which changes trigger a New service review and the scope to assess.
- Gather information on owners, architecture, data, identities, connections, dependencies, and vendors.
- Classify risk to select the corresponding review level.
- Inspect the attack surface and trust boundaries created by the new service.
- Define security criteria, evidence, and Go/No-Go conditions prior to release.
- Track drift, ownership, and subsequent changes throughout the service lifecycle.

## 1. What is a New service review?

A New service review is the process of examining a new service, application, platform, or integration before it is granted access to the organization's environment or serves users. A "new service" can be an internally developed microservice, a public API, a cloud workload, a Kubernetes cluster, a SaaS product, a vendor connection, an identity system, or a data platform.

The review must answer six core questions:

1. What is the service, what purpose does it serve, and who is accountable?
2. Where is the service deployed, and what assets and entry points does it have?
3. What data does the service process, and which trust boundaries does the data cross?
4. Which identities can access the service, and which resources is the service granted permission to access?
5. Which internal components, vendors, and supply chains does the service depend on?
6. Which controls must be in place before release, and how are they verified in operation?

A review is not a paperwork approval detached from engineering. Results must link to architecture, deployment configuration, testing, risk records, asset inventory, and operational plans.

## 2. When should a review be triggered?

Trigger the process when a new service is created, purchased, integrated, onboarded, or moved into the organization's management scope. An existing service may also require re-review when changes significantly increase the attack surface or alter how data is processed.

| Event | Examples | Reason for review |
|---|---|---|
| Internal service development | New microservice, API, portal, or worker | Introduces new assets, entry points, identities, and data flows |
| SaaS purchase or subscription | CRM, ticketing, analytics, file sharing | Data and access permissions are transferred to a vendor |
| Vendor integration | Webhook, SFTP, API key, OAuth app | Creates new connections and trust boundaries |
| Cloud workload creation | VM, container, serverless, database, or storage | Introduces new network, IAM, and public exposure configurations |
| Environment expansion | New region, new tenant, new production | Changes data storage locations, access permissions, and dependencies |
| Endpoint publication | Public API, admin console, callback URL | Creates entry points from new network zones or identities |
| Adding data types | Service begins processing personal or confidential data | Increases impact if accessed or exposed |
| Authentication model change | SSO, federation, workload identity, or API token | Changes how permissions are issued and verified |
| Ownership transfer | Service inherited from another team or company | Requires verifying inventory, permissions, configurations, and accountability |

Not every minor fix requires a full new review. Organizations can define significant-change thresholds and a streamlined review process. Streamlining decisions must be based on actual impact to assets, data, identities, connections, and risk.

## 3. Review objectives and principles

**Identify assets before release.** The service must have a list of components, hostnames, endpoints, environments, cloud accounts, data stores, and owners. Unknown items must be recorded as open questions with an assigned owner.

**Evaluate by data flows and trust boundaries.** Know how data travels from users or source systems through gateways, applications, queues, storage, and vendors. Each boundary crossing requires a valid sharing basis, authentication, authorization, and appropriate protection.

**Apply least privilege.** User accounts, service accounts, pipelines, and vendors receive only the permissions needed for their assigned functions. Permissions must have an owner and a revocation mechanism.

**Control default exposure.** Endpoints, management ports, storage, and operational interfaces are opened only to necessary audiences and networks. Every public point must have a justification, owner, and corresponding control.

**Verify actual configuration.** Design documentation must match IaC, manifests, policies, gateways, DNS, and cloud state. Reviews must include evidence from the environment or pipeline.

**Tie accountability to decisions.** Every unmet condition must have a risk level, risk acceptor or remediator, due date, and retest criteria.

## 4. Roles and responsibilities

A review may involve multiple teams. Organization size determines headcount, but responsibilities must be clear.

| Role | Key responsibilities |
|---|---|
| Service owner | Ultimately accountable for the service's purpose, scope, risk, and operational state |
| Technical owner/architect | Provides architecture, dependencies, data flows, configurations, and technical decisions |
| Security reviewer | Evaluates attack surface, trust boundaries, controls, evidence, and residual risk |
| Platform/cloud/network team | Verifies accounts, network, IAM, DNS, ingress/egress, logging, and deployment platform |
| Data owner/privacy | Classifies data, processing purpose, storage location, retention period, and sharing requirements |
| IAM owner | Confirms identities, authentication mechanisms, permissions, and provisioning/revocation processes |
| Procurement/vendor owner | Evaluates vendors, contracts, support access, and external dependencies |
| Operations/SRE | Confirms monitoring, alerting, backup, recovery, SLA, and response procedures |
| Change/release owner | Coordinates control gates, release approval, and decision record retention |

The service owner is responsible for engaging relevant teams on time. A security reviewer cannot substitute for the service owner's accountability regarding data, operations, or risk acceptance decisions.

## 5. Receiving a service proposal

A review begins with a short intake profile sufficient to define scope. Do not begin scanning or evaluating configurations before knowing which service is proposed and who is authorized to provide information.

The intake profile should include:

| Information group | Fields to record |
|---|---|
| Identification | Service name, service ID, description, version, and target environment |
| Business | Purpose, users, critical processes, and business dependency level |
| Ownership | Service owner, technical owner, data owner, and operations team |
| Deployment | Cloud/on-premises/SaaS, account, project, region, cluster, and platform |
| Connectivity | Domain, IP, port, API, webhook, ingress, egress, and integrations |
| Identity | Users, service accounts, OAuth apps, workload identities, and permission groups |
| Data | Data types, sources, destinations, classification, storage location, retention, and sharing |
| Vendors | Vendor names, sub-services, support permissions, and data processing locations |
| Operations | SLA, support hours, logging, monitoring, backup, DR, and incident contact |
| Lifecycle | Planned testing date, release date, re-evaluation date, and retirement plan |

If information is unavailable, record "undetermined," the responsible person, and a deadline to supply it. Never infer that a service has no sensitive data or is not public simply because the intake profile is blank.

## 6. Classifying review depth

Reviews must be proportional to the service's impact and complexity. The following preliminary matrix can be used to select assessment depth; internal policies may specify exact tiers and thresholds.

| Level | Indicators | Review content |
|---|---|---|
| Basic | Small internal service, no sensitive data, no public endpoints, limited permissions and dependencies | Inventory, owner, network, IAM, platform configuration, logging, and change process |
| Enhanced | Has APIs or inter-service connections, processes internal/customer data, has vendors or multiple environments | Plus threat modeling, DFD, granular authorization, dependency checks, security testing, and response plan |
| In-depth | Public or critical service, sensitive data, privileged access, payments, identity, multi-tenant, or complex supply chain | In-depth architecture review, attack paths, defense-in-depth controls, independent testing, recovery, and appropriate-level risk approval |

The classification tier must be adjusted if an attack path is discovered leading to critical systems, sensitive data, or administrative privileges. A service with few components may still require an in-depth review if it acts as an authentication gateway or holds broad access permissions.

## 7. Identifying assets and attack surface

Build an inventory from proposals, architecture diagrams, deployment configs, and platform data sources. Look for both direct assets and assets automatically created by pipelines or vendors.

Groups to examine:

- **Applications and APIs:** web apps, REST/GraphQL/gRPC, internal endpoints, webhooks, callbacks, and admin interfaces.
- **DNS and certificates:** domains, subdomains, CNAMEs, zones, TLS certificates, SANs, and renewal processes.
- **Network:** IPs, ports, load balancers, ingress, egress, firewalls, VPNs, private links, and network segments.
- **Compute:** VMs, containers, Kubernetes workloads, serverless functions, jobs, and runners.
- **Data:** databases, caches, queues, object storage, backups, snapshots, data lakes, and exports.
- **Identity:** user groups, service accounts, workload identities, roles, keys, tokens, certificates, and OAuth clients.
- **Supply chain:** repositories, dependencies, build systems, registries, artifacts, images, and vendors.
- **Observability and operations:** logs, metrics, traces, alerts, dashboards, admin tools, and support channels.

Each asset needs a stable identifier, environment, owner, location, exposure status, related data, and evidence source. If a hostname resolves to shared infrastructure, clearly define the organization's scope of control before including that IP in testing activities.

## 8. Architecture, data flows, and trust boundaries

Architecture diagrams must show components, network zones, identities, and dependencies. A Data Flow Diagram (DFD) must depict data sources, processing, storage, destinations, and trust boundaries.

Example of a new order service:

```mermaid
flowchart LR
    U[User] -->|HTTPS| G[API Gateway]
    G -->|OIDC token| S[Order Service]
    S -->|Service identity| D[(Order Database)]
    S --> Q[Message Queue]
    Q --> W[Invoice Worker]
    W --> O[(Object Storage)]
    W -->|TLS + scoped credential| P[Payment Provider]
    S --> L[Central Logging]
```

A diagram is a starting point. Reviewers should ask:

- Does the gateway authenticate and check permissions by tenant, function, and object?
- Does the service identity have read/write permissions scoped to the right database and queue?
- To what extent can the worker access storage or the payment provider?
- Does the queue verify producers, consumers, encryption, and retention?
- What data is sent to the payment provider, and are any fields unnecessary?
- Do logs strip tokens, payment data, and personal information?
- Are there management or debug paths outside the documented flows?

Each trust boundary must document the crossing object type, protocol, authentication mechanism, authorization, encryption, input validation, and monitoring. Do not draw only network boundaries; identities, tenants, environments, vendors, and pipelines are also trust boundaries.

## 9. Reviewing network, DNS, and exposure

Reconcile network diagrams with actual configurations. Determine whether the service needs Internet access, partner networks, internal networks, or only a specific group of workloads.

Review questions:

1. Which domains and endpoints are created? Do they have clear owners and purposes?
2. Which ports need to be open, and which protocol runs on each port?
3. Does ingress pass through an appropriate WAF, API gateway, or reverse proxy?
4. Are admin interfaces, health endpoints, metrics, or debug endpoints publicly exposed?
5. Is egress restricted to required destinations, or can the workload connect out arbitrarily?
6. Do security groups, firewalls, routes, and network policies apply default-deny?
7. Is TLS properly enabled, and do certificates have owners and renewal schedules?
8. Are staging/dev resources connected to production data or identities?

Open only the ports and network paths needed for functionality. Internal endpoints still require authentication and authorization because network boundaries can change or be bypassed. Health checks should reveal minimal status; metrics and admin endpoints must restrict who can access them.

## 10. Reviewing identity and access permissions

New services typically need at least one workload identity or service account. Examine the provisioning, usage, rotation, and revocation lifecycle of that identity.

| Component | Review questions |
|---|---|
| Users | Who is allowed to access? Are roles assigned by group or per individual? |
| Authentication | Does it use OIDC, SAML, mTLS, API keys, or another mechanism? Are issuer/audience and session lifecycle verified? |
| Authorization | How are permissions checked at function, object, tenant, and data-field levels? |
| Service identity | Is there a separate identity per workload and environment? |
| IAM role | Are permissions restricted to needed resources and actions? |
| Secrets | In which secret manager are secrets stored, who has read access, and what is the rotation method? |
| Certificates | How are certificates issued, renewed, and revoked? Is expiration tracked? |
| Break-glass | Are there emergency accounts, who approves them, and is every use monitored? |
| Deprovisioning | When a service or staff member leaves, how are permissions and credentials revoked? |

Do not share a single service account across multiple applications if doing so blurs accountability or expands blast radius. Separate credentials by workload and environment; prefer short-lived identities or controlled token issuance where supported by the platform.

## 11. Reviewing data and privacy

Classify data before defining controls. Data may include public information, internal data, trade secrets, personal data, financial data, authentication data, or regulated data under sector rules.

Evaluate each data flow:

- Collection source and processing purpose.
- Data fields strictly necessary for the function.
- How senders are authenticated and access permissions verified.
- Encryption in transit and at rest, along with key management.
- Processing locations, backups, replication, and subprocessors.
- Retention period, deletion procedures, and propagating deletion requests to copies.
- Access permissions for operations, support, and third-party personnel.
- How data appears in logs, traces, analytics, crash dumps, and exports.

Do not collect extra data just because the platform can store it. Every field requires a purpose, owner, and retention limit. If the service processes personal or regulated data, coordinate with the data owner/privacy team to identify required assessments, contracts, and notifications.

## 12. Reviewing applications, configuration, and APIs

Assess application controls by architecture and interface type:

- Server-side authentication and authorization; do not trust client-supplied state.
- Validation of input, schema, size, encoding, and resource limits.
- Protection against injection, SSRF, path traversal, deserialization, and unsafe file handling.
- CORS, CSRF, cookies, sessions, caching, and security headers suited to usage.
- API versioning, rate limiting, quotas, idempotency, and webhook protection.
- Upload/download, export, reporting, search, and administrative functions.
- Error handling that does not leak stack traces, secrets, queries, or internal state.
- Secure default configurations; disable default accounts and unnecessary services.

For APIs, inventory routes, methods, authentication schemes, authorization policies, input/output data, and downstream dependencies. For webhooks, verify signatures or source authentication mechanisms, replay protection, payload limits, and retry handling.

## 13. Reviewing cloud, containers, and deployment platforms

Compare resources against the organization's security baseline. Inspect account/project/subscription, region, network, IAM, storage, database, key management, audit logging, and policy guardrails.

For containers and Kubernetes, examine:

- Are images from trusted sources, scanned, and accompanied by proper provenance?
- Do containers run as non-root with minimal Linux capabilities and an appropriate filesystem?
- Do service accounts have auto-mounted tokens or overly broad cluster permissions?
- Do NetworkPolicies restrict communication between namespaces and workloads?
- How are secrets mounted or injected? Are they embedded in images, manifests, or logs?
- Are Ingress, service types, node ports, and dashboards unexpectedly exposed?
- Are admission policies, resource limits, runtime security, and audit logs configured?

For serverless, inspect triggers, event sources, permissions, concurrency, timeouts, egress, secrets, and permissions to invoke other services. For databases/storage, verify public access, encryption, backups, access policies, and audit trails.

## 14. Reviewing dependencies and the supply chain

A new service pulls in direct and transitive dependencies: libraries, packages, base images, plugins, build actions, runners, artifacts, registries, and vendor-operated services.

The review must determine:

- Do dependencies have clear sources and versions?
- Is there a lockfile, SBOM, or equivalent inventory mechanism?
- Are vulnerabilities, malware, licenses, and dependency confusion checked per process?
- Do builds run in controlled environments with least privilege?
- Are artifacts signed or integrity-verified prior to deployment?
- Who can modify repositories, pipelines, runners, and release approvals?
- Do vendors have support or production access? Are those permissions restricted and logged?
- Are there processes for updates, patching, incident notification, and contract termination?

Do not assess only the primary vendor. Examine subprocessors or secondary services that may receive data, tokens, or access permissions. Supply chain risk must be linked to the actual data and permissions dependencies can touch.

## 15. Logging, monitoring, and incident response

A service can operate safely only when the organization can detect abnormal activity and knows who is responsible for handling it. Before release, confirm:

- Audit logs capture logins, permission changes, configuration changes, and administrative actions.
- Application logs and traces include request IDs/correlation IDs to link events.
- Alerts cover authentication failures, unauthorized access, public exposure changes, IAM permissions, and anomalous data activity.
- Logs are sent to a centralized platform with access controls and tamper resistance as required.
- Secrets, tokens, passwords, personal data, and sensitive payloads are stripped or masked.
- There is an alert owner, on-call schedule, escalation path, and runbook.
- There are procedures for isolation, credential revocation, evidence preservation, and recovery.

Establish a baseline for normal behavior after release. Alerts need handling instructions, priority levels, and confirmation criteria; avoid enabling excessive alerts without an owner.

## 16. Availability, backup, and recovery

Review availability according to business criticality. Identify RTO/RPO targets, single points of failure, quota limits, capacity, timeouts, retries, and behavior when supporting services are down.

Check:

- Do backups cover the data and configurations needed for recovery?
- Are backups encrypted, access-isolated, and protected against unauthorized deletion?
- Has restoration been tested at an appropriate cadence?
- Can queues and retries cause duplicates or out-of-order event processing?
- Do rate limits, circuit breakers, and bulkheads protect the service when dependencies fail?
- Are there failover, rollback, and user communication plans?
- Does the service depend on a single individual, key, or vendor?

Do not accept backup plans based solely on a "job succeeded" status. Evidence of restoring data or configuration under appropriate test conditions is required.

## 17. Security criteria and approval gates

Before reviewing, define mandatory and acceptable criteria by risk level. Example:

| Control domain | Minimum acceptance criteria |
|---|---|
| Ownership | Confirmed service owner, technical owner, and operations owner |
| Inventory | Assets, hostnames, endpoints, cloud resources, and key dependencies documented |
| Exposure | Ingress/egress, ports, and management interfaces have clear purpose and restrictions |
| Identity | Authentication, authorization, service identity, and secrets have owners and least privilege |
| Data | Classification, data flows, encryption, retention, and sharing assessed |
| Application | API controls, input, session, error handling, and platform configuration checked |
| Supply chain | Dependencies, build, artifacts, and vendor permissions controlled |
| Monitoring | Audit logs, alerts, owners, and runbooks ready |
| Resilience | Backups, recovery, rollback, and critical dependencies verified |
| Evidence | Test results, configurations, or operational evidence support the decision |

Three statuses can be used:

- **Go:** mandatory criteria met; residual risk accepted under proper authority.
- **Conditional Go:** limited release permitted only when conditions, deadlines, owners, and compensating controls are clearly recorded.
- **No-Go:** vulnerabilities remain or missing evidence could cause risk above threshold; remediation required before release.

A Conditional Go decision must have an authorized risk acceptor, expiration date, and condition closure plan. Do not use this status to turn an uncontrolled critical risk into an indefinite backlog item.

## 18. End-to-end New service review process

A reference workflow consists of the following steps:

1. **Intake:** service owner submits purpose, scope, owners, data, environment, and target timeline.
2. **Triage:** classify review tier and identify teams needed to participate.
3. **Discovery:** inventory assets, endpoints, identities, data, dependencies, and vendors.
4. **Design review:** review architecture, DFD, trust boundaries, attack paths, and security requirements.
5. **Implementation review:** inspect configuration, IaC, IAM, secrets, pipelines, dependencies, and logs.
6. **Verification:** run appropriate tests, verify evidence, and remediate findings.
7. **Decision:** record Go/Conditional Go/No-Go, residual risk, and approver.
8. **Release:** release via the change process, monitor telemetry, and verify actual state.
9. **Post-launch review:** reconcile inventory against running assets, check for drift, and complete remaining conditions.

```mermaid
flowchart TD
    A[Service proposal] --> B[Intake and triage]
    B --> C[Inventory and data flow diagram]
    C --> D[Review architecture and controls]
    D --> E[Implementation and testing]
    E --> F{Security criteria met?}
    F -->|No| G[Remediate or No-Go]
    G --> D
    F -->|Yes| H[Approve release]
    H --> I[Go-live and monitoring]
    I --> J[Post-launch review and inventory update]
```

Each step needs inputs, an accountable person, outputs, and completion criteria. Do not advance status merely because a meeting was held; decisions require evidence.

## 19. Practical scenario: onboarding a new notification service

A product team proposes a notification service to send transactional emails and webhooks to customers. The service runs in the cloud, with a public API receiving requests from backends, an async processing queue, a worker sending emails via a vendor, and delivery status stored in a database. The service requires email addresses, customer IDs, notification templates, and transaction statuses.

### Step 1: Intake and triage

The service owner confirms purpose, users, environment, data, and SLA. The service receives customer data and calls an external vendor; the review is classified as enhanced. The data owner and vendor owner join to define required data fields, processing location, and support terms.

### Step 2: Inventory and data flows

The team lists the API gateway, hostnames, queue, worker, database, secrets, service identities, DNS, and webhook endpoints. The DFD shows emails and customer IDs flowing from the backend to the queue, after which the worker sends a subset of data to the vendor. The team identifies trust boundaries at the API gateway, queue, cloud account, and vendor.

### Step 3: Control review

The security reviewer requires service-to-service authentication, separate queue permissions for producer/consumer, secrets stored in a secret manager, and egress restricted to required vendor endpoints. The API verifies tenant and notification permissions. Webhook payloads include signatures, timestamps, and replay protection. Logs record delivery status and request IDs but exclude email contents or tokens.

### Step 4: Testing and evidence

The team tests cross-tenant access permissions, webhook verification, retries, duplicate delivery, rate limiting, secret rotation, and public exposure. Test results are stored alongside IAM configs, network policies, redacted sample logs, and database backup/restore evidence.

### Step 5: Decision and release

The review confirms mandatory criteria are met. One missing alert on failed delivery rates is recorded as a Conditional Go condition with an owner and short deadline, paired with a basic dashboard and fallback alert during the initial phase. An authorized risk acceptor signs off on the decision. After release, the team verifies actual DNS, endpoints, queues, permissions, and logs match the inventory.

### Step 6: Post-launch review

After the initial operating period, the team inspects error rates, retries, egress, access permissions, data sent to the vendor, and any newly appearing endpoints. The alerting condition is completed; inventory and data flow diagrams are updated to reflect the actual state.

This scenario shows that the review must track the service, vendor, workload identities, data, and post-release behavior. A sound initial design can still drift if configurations, permissions, or dependencies change.

## 20. Review records and evidence to retain

Records must be sufficient for others to understand the basis on which decisions were made. Retained items may include:

- Intake and review tier classification.
- Service name, ID, version, owner, environment, and release date.
- Inventory of assets, domains, IPs, ports, APIs, cloud resources, and dependencies.
- Architecture diagrams, DFDs, and trust boundaries.
- Data classification, retention, processing location, and vendor list.
- Matrix of identities, roles, service accounts, and IAM permissions.
- Network, configuration, application, dependency, and pipeline check results.
- Security testing results, findings, risk levels, and remediation evidence.
- Go/Conditional Go/No-Go decision and approver.
- Remaining conditions, owner, deadline, compensating controls, and closure criteria.
- Post-launch review results, inventory changes, and resolved drift.

Do not store passwords, tokens, private keys, or unnecessary real data in review records. Sensitive evidence must be placed in a repository with appropriate access controls, retention limits, and sharing restrictions.

## 21. Post-launch tracking and drift management

Reviews do not end at Go-live. After release, compare the approved inventory with the actual state:

- New hostnames, endpoints, ports, or public IPs appearing.
- Changed IAM roles, service accounts, keys, tokens, or OAuth grants.
- Changed access permissions on storage, databases, queues, or snapshots.
- Updated dependencies, images, artifacts, pipelines, or runners.
- Vendors adding subprocessors, regions, or support permissions.
- Changed data flows, data types, or retention.
- Logging, alerting, backups, or recovery configurations disabled or degraded.

Every drift must be classified: approved change, unexpected change, temporary change, or false positive. For risky drift, open an appropriate change/incident, assign an owner, and verify remediation. Update inventory and DFDs once changes are approved.

Post-launch review cadence should align with risk and internal policy. Public, critical, or sensitive-data-processing services require continuous monitoring and re-evaluation upon significant changes.

## 22. Service retirement and permission revocation

When a service is replaced or retired, access points must be closed and leftover permissions removed:

1. Confirm service owner, retirement date, and dependent systems requiring migration.
2. Notify users, vendors, and operations teams per plan.
3. Disable unnecessary endpoints, DNS, ingress, ports, webhooks, and scheduled jobs.
4. Revoke service accounts, IAM roles, API keys, tokens, certificates, and vendor permissions.
5. Migrate or delete data according to retention, contracts, and applicable requirements.
6. Handle backups, snapshots, pending queues, logs, and data copies.
7. Verify no unexpected active endpoints or credentials remain.
8. Update inventory, architecture diagrams, dependency catalogs, and service status.

Do not merely delete workloads and assume the service is gone. Old DNS, unrevoked tokens, orphaned buckets, or active vendor accounts can still create an attack surface.

## 23. Common mistakes

- **Reviewing too late:** the service is already deployed before owners and security know. Embed reviews into intake and release workflows.
- **Reviewing only design docs:** actual configurations may differ from diagrams. Verify IaC, IAM, DNS, and cloud state.
- **Missing service identities:** workloads may use default roles or shared credentials. Build an identity and permission matrix.
- **Ignoring sub-vendors:** data may be forwarded to subprocessors. Examine the processing chain and relevant contracts.
- **Evaluating only ingress:** egress can open paths to external services or sensitive data exfiltration. Check both directions.
- **No owner for assets:** findings and alerts go unaddressed. Every asset needs appropriate technical and business owners.
- **Accepting indefinite exceptions:** temporary risks become permanent states. Set deadlines, owners, and closure conditions.
- **Failing to update inventory after go-live:** actual assets diverge from approved records. Reconcile state after release.
- **Treating passing tests as absolute assurance:** tests reflect only a specific scope and point in time. Combine design, configuration, monitoring, and change management.
- **Forgetting service retirement:** DNS, credentials, backups, or integrations remain active. Maintain a decommission process and verification.

## 24. New service review checklist

### Intake and scope

- [ ] Service description, purpose, service owner, and technical owner exist.
- [ ] Environment, criticality, users, and release timeline are defined.
- [ ] Data classification, vendors, integrations, and dependent systems are identified.
- [ ] Review tier and participating teams are determined.

### Architecture and attack surface

- [ ] Inventory of domains, IPs, ports, APIs, workloads, storage, and dependencies exists.
- [ ] Architecture diagram, DFD, and trust boundaries exist.
- [ ] Ingress, egress, DNS, TLS, and management interfaces are reviewed.
- [ ] User identities, service identities, IAM roles, and secrets are identified.
- [ ] Permissions are restricted by function, resource, tenant, and environment.
- [ ] Data has clear purpose, encryption, retention, and sharing rules.
- [ ] Dependencies, pipelines, artifacts, and vendor permissions are assessed.

### Controls and release

- [ ] Platform, application, and API configurations are inspected.
- [ ] Logging, monitoring, alerting, incident contacts, and runbooks are ready.
- [ ] Backups, restore, rollback, and recovery objectives are verified.
- [ ] Appropriate testing is complete and findings are remediated or accepted under proper authority.
- [ ] Go/Conditional Go/No-Go decision has evidence and an approver.
- [ ] Exceptions have an owner, deadline, compensating controls, and closure criteria.

### Post-launch and service retirement

- [ ] Actual state has been reconciled with approved inventory.
- [ ] Drift and remaining conditions have owners and deadlines.
- [ ] Post-launch review is scheduled and completed per risk tier.
- [ ] Upon service retirement, endpoints, DNS, credentials, vendor permissions, and data are handled.
- [ ] Inventory and lifecycle records are updated.

## 25. Conclusion

A New service review embeds security across the entire onboarding and operational lifecycle of a new service. Reviews must start with purpose and ownership, then identify assets, data flows, trust boundaries, identities, networks, dependencies, vendors, and operational readiness. Release decisions must rely on clear criteria and verifiable evidence. After go-live, inventory must be reconciled against actual state, drift must have an assigned handler, and upon service retirement, all remaining access points and permissions must be revoked.
