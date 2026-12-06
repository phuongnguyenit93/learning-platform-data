# Evaluating Deployment Models, Identity, Authorization, and Data Storage

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an Internal Developer Platform (IDP) helps developers self-create services, provision resources, and deploy through standardized paths. When selecting an IDP solution, the decision does not lie solely in the portal UI or the number of self-service features. The deployment model, identity integration approach, authorization mechanisms, and data storage locations determine whether the platform fits operational, security, compliance, and long-term evolution requirements.

An IDP can be delivered as SaaS, self-hosted in the organization's infrastructure, operated via a provider-managed control plane connected to internal workloads, or combined across multiple models. Each choice creates different responsibility boundaries and data flows. The same product may perform well functionally yet be unsuitable if secrets must be stored where the provider is not permitted access, or if the identity model cannot satisfy team isolation requirements.

Solution evaluation should begin with mandatory requirements, threat model, and data flow; only then should strengths, costs, and experience be compared. The goal is to select an architecture that meets practical constraints, can be operated and verified, and avoids building controls more complex than needed.

## 1. Defining the Decision Scope and Required Capabilities

Before comparing vendors or deployment models, it is necessary to define how far the IDP's responsibilities extend. A platform may only provide a portal and catalog, or it may orchestrate provisioning, deployment, policy, and runtime operations.

### Minimum Capability Map

| Capability | Evaluation Question |
|---|---|
| Developer portal/CLI | Where do users initiate and track requests? |
| Service catalog | How are services, owners, dependencies, and metadata managed? |
| Templates/golden paths | How are templates versioned, reviewed, and updated? |
| Self-service API | Does the API have a stable contract, authentication, and appropriate rate limits? |
| Workflow orchestration | Does it support durable execution, retry, approval, and audit? |
| Provisioning/IaC | How does the solution integrate with cloud, Kubernetes, and existing IaC? |
| CI/CD integration | How are build, artifact, promotion, and deployment states connected? |
| Identity/access | Does it support SSO, group mapping, workload identity, and delegated authorization? |
| Policy/governance | Where are guardrails evaluated, and can they be tested? |
| Secrets/certificates | Where do secret values reside, and who can access and rotate them? |
| Observability | How are logs, metrics, traces, audit, and incidents correlated? |
| Cost/capacity | How is usage allocated by team, service, and environment? |

Not every capability needs to reside inside a single product. The IDP can serve as an orchestration layer while identity, secrets, CI, runtime, and observability continue to be provided by dedicated systems. Therefore, evaluation must account for both integration capabilities and ownership boundaries.

### Identifying Workloads and Users

Document the expected user groups and workload types:

- Developers needing to create services, environments, and pipelines.
- Service owners needing to manage metadata, permissions, and lifecycles.
- Platform engineers needing to administer templates, adapters, and policies.
- Security/Compliance teams needing to control identity, audit, and data.
- SRE/Operations teams needing to observe, handle incidents, and recover.
- Automation/workload principals needing to call APIs and execute provisioning.

These groups have different permissions and data needs. A deployment model suitable for a developer portal is not necessarily suitable for a workflow controller with permissions to create cloud resources.

## 2. Gathering Requirements and Classifying Constraints

Requirements should be divided into mandatory constraints, priority criteria, and assumptions requiring verification. Without this distinction, an evaluation team can easily award points for attractive features while overlooking a condition that renders the solution unacceptable.

### Mandatory Constraints

Examples:

- Identity must integrate with the corporate identity provider.
- Production actions must have authorization and audit.
- Secret values must not be stored in unapproved data regions or systems.
- Data under specific classifications must reside in approved regions.
- Tenants/teams must be isolated according to threat model requirements.
- Data export and data deletion must be supported upon service termination.
- RPO/RTO must meet the defined criticality level.
- Private connectivity must be supported if target systems are not public.
- The vendor must provide security evidence and appropriate incident handling processes.

### Priority Criteria

- Time to onboard a team.
- Developer experience and level of self-service.
- Number of out-of-the-box integrations.
- Template and workflow customizability.
- Scalability and performance.
- Total cost of ownership.
- Observability, governance, and reporting capabilities.
- Vendor lock-in and replaceability.

### Requirement Traceability Table

| Requirement ID | Requirement | Type | Required Evidence | Owner |
|---|---|---|---|---|
| ID-01 | SSO via existing identity provider | Mandatory | OIDC/SAML demo, group mapping test | IAM |
| AUTH-02 | Permission separation by team/service/environment | Mandatory | Policy tests and API negative tests | Security/Platform |
| DATA-03 | Identify storage region for each data type | Mandatory | Data flow and contract | Security/Legal |
| SEC-04 | Secret values not exposed in portal/logs | Mandatory | Threat model and test | Security |
| OPS-05 | Backup/restore and clear RPO/RTO | Mandatory | DR evidence or test report | Operations |
| DX-06 | Developers self-create environments via standard workflow | High priority | Pilot task completion | Platform Product |
| COST-07 | Costs reconcilable by team/service | Priority | Billing/usage export | FinOps |

Each requirement needs verifiable pass/fail criteria. A "supported" answer in marketing documentation is not evidence of actual behavior.

## 3. Comparing Deployment Models

The deployment model determines which components are operated by the vendor, which reside in the organization's infrastructure, and which data crosses network or legal boundaries.

### SaaS Control Plane

The vendor operates the portal, catalog, workflow, and part of the control plane. The organization connects the IDP to its existing identity provider, cloud accounts, clusters, or toolchains.

Advantages:

- Initial setup time is usually short.
- The vendor is responsible for patching and operating most of the control plane.
- Can reduce infrastructure management and upgrade burden.
- Can scale according to the vendor's service model.

Points to check:

- Data residency, backup locations, and subprocessors.
- How the provider accesses the control plane and customer environment.
- Private connectivity, outbound agent, or connector model.
- Tenant isolation and data boundaries between customers.
- Export capabilities for catalog, workflow history, and audit.
- SLA, incident notification, support access, and exit plan.

### Self-Hosted

The organization deploys and operates the IDP within its own infrastructure, such as on Kubernetes, VMs, or internal platforms.

Advantages:

- Control over data location, network boundaries, and runtime environment.
- Can integrate deeply with internal systems.
- Can customize deployment, storage, and identity as required.
- The organization controls the upgrade schedule and operational configuration.

Points to check:

- Who is responsible for patching, upgrades, backups, and disaster recovery.
- Operational capability for databases, queues, workflow engines, and the portal.
- Scaling, HA, monitoring, and on-call capabilities.
- Long-term infrastructure and operational staffing costs.
- Security fix release process and CVE handling.

Self-hosted is not automatically more secure than SaaS. Without proper patching, backups, or operational access controls, risks can exceed those of a professionally operated service.

### Managed Control Plane with Internal Data Plane

A hybrid approach is where the vendor operates the portal/control plane, while connectors, runners, or agents execute within the organization's network. Workloads, secrets, and some data can remain internal; the control plane receives metadata or execution status per contract.

Advantages:

- Reduces portal operational effort.
- Keeps certain operations and credentials within the internal network.
- Can connect to private clusters without opening broad inbound access.

Points to check:

- Where the outbound agent connects and what identity it uses.
- Which commands the control plane can send down to the agent.
- Which namespaces/accounts the agent can access.
- Which metadata and logs are sent back to the provider.
- How the agent and running workloads behave when SaaS is unavailable.
- How agent updates, revocation, and remote support are controlled.

### Hybrid or Multi-Region

Hybrid deployments may use multiple control planes or regions for different workloads. This model is useful when there are data residency requirements, network isolation needs, or independent operating units.

Risks include:

- Multiple locations storing catalogs and policies.
- Inconsistent identity/group mapping.
- Difficulty determining the source of truth.
- Increased operational, upgrade, and support costs.
- Complex cross-region failover and data synchronization.

Hybrid should not be chosen simply to "have the best of both worlds." Every boundary needs a clear rationale and owner.

### Overall Comparison Table

| Criterion | SaaS | Self-Hosted | Managed Control Plane + Internal Execution | Hybrid |
|---|---|---|---|---|
| Time to start | Usually fast | Depends on operational capability | Medium/fast | Usually long |
| Infrastructure control | Lower | High | Shared | High but distributed |
| Control plane operations | Provider | Organization | Provider | Shared |
| Data residency | Depends on contract/region | More organization control | Depends on data types sent out | Can be flexible |
| Private network access | Connector/private link per product | Internal | Agent/connector | Multiple models |
| Upgrade responsibility | Primarily provider | Organization | Shared | More complex |
| Customization | Within product limits | Higher | Per contract | High but effort-intensive |
| Operational burden | Lower for control plane | Higher | Medium | High |
| Exit/data portability | Depends on provider contract | Depends on self-built architecture | Must export both control and execution data | Requires multi-domain plan |

These assessments reflect general trends; they must be verified against the actual product, contract, and architecture.

### Deployment Boundaries and Connection Flow

~~~mermaid
flowchart LR
    DEV["Developer"] --> IDP["Corporate Identity Provider"]
    IDP --> CP["IDP Control Plane"]
    subgraph PROVIDER["Provider environment (SaaS model)"]
        CP
    end
    subgraph CUSTOMER["Customer private environment"]
        AGENT["Connector / Runner"]
        TOOLS["SCM / CI / IaC / Cloud / Kubernetes"]
        SECRETS["Customer Secret Manager"]
        RUNTIME["Application workloads"]
        AGENT --> TOOLS
        AGENT --> SECRETS
        TOOLS --> RUNTIME
    end
    CP -->|"Scoped command / workflow"| AGENT
    AGENT -->|"Approved status and metadata"| CP
    SELF["Self-hosted control plane"] -. "alternative placement" .-> AGENT
~~~

The diagram illustrates one way to connect a SaaS control plane with a connector inside the customer network. With self-hosted, the control plane sits inside the customer environment; with a managed control plane, it is necessary to define precisely which data is sent to the provider and which permissions are executed via the connector. Actual connection paths must be checked for network direction, identity, egress, audit, and behavior during disconnection.

## 4. Analyzing Data Flows Before Choosing a Deployment Model

Data residency cannot be evaluated solely by the location of the portal or primary database. Data can appear in logs, traces, audit records, backups, support bundles, analytics, webhook payloads, and telemetry.

### IDP Data Classification

| Data Type | Examples | Questions to Answer |
|---|---|---|
| Identity metadata | User ID, group, team, role | Is any personal data synchronized? |
| Service metadata | Owner, repo URL, environment, dependency | Is there sensitive architectural information? |
| Workflow metadata | Request, execution state, approval | Does it contain parameters or business data? |
| Secrets | Token, password, private key | Which secret manager holds the secret value? |
| Artifact references | Digest, registry path, provenance | Do artifacts need to be stored, or only references? |
| Logs/traces | Error, command output, request metadata | Could they accidentally contain PII or secrets? |
| Audit | Actor, action, resource, decision | What are retention and integrity requirements? |
| Configuration/state | Desired state, IaC state, deployment config | Does it contain credentials or sensitive topology? |
| Billing/usage | Cost center, resource usage | Can the data identify specific teams or workloads? |
| Backup/DR | Database snapshot, object backup | Which region and account hold the backups? |

### Mapping Data Flows

For each flow, document:

1. Originating source.
2. Receiving and processing components.
3. Temporary and long-term storage locations.
4. Region, account, and network boundary.
5. Principals or service identities with access.
6. Purpose of use.
7. Retention and deletion behavior.
8. Subprocessors or downstream systems.

Data should not be treated as "non-sensitive" merely because it contains no secrets. Repository URLs, service dependencies, deployment history, and incident details can reveal internal architecture.

### Data Minimization

The IDP should store only the data required for catalog, workflow, policy, and audit. Secret values should stay in a secret manager; artifacts should stay in a registry; detailed logs should stay in an observability backend. The portal can retain references and normalized status.

## 5. Evaluating User Identity and Federation

The IDP should identify developers using organization-managed identities rather than creating an independent account store out of sync with the workforce lifecycle.

### Common Mechanisms

| Mechanism | Role | Evaluation Points |
|---|---|---|
| SAML 2.0 | Login federation with enterprise IdP | Attribute mapping, session, and logout behavior |
| OpenID Connect (OIDC) | Token-based authentication | Issuer, audience, signature, nonce, and token lifetime |
| SCIM | User and group provisioning/deprovisioning | Sync delay, group lifecycle, and deactivation |
| LDAP/Directory integration | Identity/group lookup in internal environments | Network, bind identity, query scope, and cache |
| OAuth 2.0 | Delegated authorization/API access | Grant type, scope, audience, and token handling |
| Workload identity federation | Authenticating pipelines/services without static keys | Issuer, subject, audience, and trust conditions |

### Human Identity Lifecycle

Evaluation should cover:

- Joiner: new users are created and receive appropriate team memberships.
- Mover: users change teams, and old roles and permissions are updated.
- Leaver: accounts, sessions, and bindings are revoked.
- Temporary access: permissions have a TTL and expire automatically.
- Emergency access: controlled, approved, audited, and reviewed.

In particular, determine the latency from when the directory changes until the IDP and downstream tools stop accepting old permissions.

### Token Validation

With OIDC/OAuth, verify issuer, audience, signature, expiry, not-before, and required claims. Do not trust group or team claims if the token comes from an unapproved issuer. Tokens must have scopes and audiences appropriate for the target API.

User access tokens should not be forwarded to every adapter. Token exchange or delegated authorization can be used; each adapter's service identity should have independently scoped permissions.

## 6. Evaluating Workload Identity and Machine-to-Machine Access

An IDP has many automated components: provisioning controllers, CI runners, deployment agents, webhook consumers, and integration adapters. These components require separate identities and least privilege.

### Required Workload Identity Properties

- Dedicated identity per workload or integration.
- Verified issuer and audience.
- Subject conditions restricting repository, branch, environment, or service account.
- Short-lived tokens with refresh/revocation capability.
- Scopes restricted by action/resource.
- Audit records linking workload identity to the originating request/user.

### Comparing Static Credentials and Federation

| Criterion | Static Key/Secret | Workload Identity Federation |
|---|---|---|
| Lifecycle | Must be created, stored, rotated, and revoked | Tokens are typically issued dynamically and short-lived |
| Exposure risk | Can persist long-term in configs/logs | Reduces long-lived secrets, though tokens still require protection |
| Permission scope | Depends on key/role configuration | Can be constrained via subject/audience/conditions |
| Operations | Complex rotation and distribution | Requires trust setup and issuer availability |
| Audit | Can be hard to distinguish workloads sharing a key | Can identify specific workloads more clearly |

Federation is not automatically secure. Overly broad trust conditions can allow untrusted pipelines to obtain production tokens. Fork, branch, repository, runner, and environment boundaries must be tested.

### Adapter Credentials

Each adapter needs its own credentials tailored to its capability. For example, an adapter reading build status does not need repository deletion rights; an adapter creating namespaces does not need permission to read secret values for all workloads. Credentials must be managed, rotated, and audited through a dedicated system.

## 7. Designing Authorization by User, Team, Service, and Environment

Authorization must define who can perform which action on which resource in which context. A global role such as admin/developer is usually insufficient to describe multi-team IDP boundaries.

### RBAC and ABAC

- RBAC assigns permissions through roles.
- ABAC evaluates attributes of the principal, resource, action, and context.
- Relationship-based authorization can express owner, maintainer, consumer, or dependency relationships.

A decision might require the principal to hold the `service-developer` role, the resource to belong to the principal's owner team, and the environment to be in the allowed list. Production deployments may additionally require approval, artifact verification, and a change window.

### Resource Hierarchy and Scope

Common scopes:

- Organization/platform.
- Team.
- Service.
- Environment.
- Specific resources such as namespace, database, or secret reference.

Permissions at a parent scope should not automatically cascade excessively to all child resources. Inheritance, explicit deny, and handling when owners or team memberships change must be defined.

### Default-Deny and Separation of Duties

For sensitive actions, missing permission evidence should result in a deny. The person creating a production change should not necessarily be allowed to self-approve that change. Platform operators, service owners, security approvers, and break-glass operators have distinct responsibilities.

### Illustrative Authorization Matrix

| Principal | Team-Owned Service | Development | Staging | Production |
|---|---|---|---|---|
| Team developer | Read, create requests, and deploy per policy | Allow | Per policy | Default deny |
| Service owner | Manage metadata and lifecycle | Allow | Allow | Request/approve per role |
| Release approver | Assigned service/environment | Not by default | Not by default | Approve/reject |
| Platform operator | Assigned platform scope | Per scope | Per scope | Emergency/change policy |
| Workload pipeline | Trusted service/repository | Per environment | Per trust condition | Only with dedicated trust and policy |

The actual matrix must be translated into policy tests, including negative cases such as cross-team access, staging tokens used in production, and expired roles.

## 8. Tenant Isolation and Blast Radius

In an IDP, a tenant may be a SaaS customer, business unit, team, or workload boundary. It is necessary to define precisely what tenant isolation protects: catalog data, workflows, secrets, logs, network, compute, or the control plane itself.

### Isolation Layers

- **Logical isolation:** tenant ID, row-level access, and authorization at the application layer.
- **Database isolation:** separate schemas/databases or row-level security.
- **Compute isolation:** separate worker pools, namespaces, clusters, or accounts.
- **Network isolation:** private endpoints, VPC/VNet, egress policies, and network segmentation.
- **Identity isolation:** tenant-aware issuers, role bindings, and service identities.
- **Storage isolation:** separate buckets/keys, encryption contexts, and access boundaries.
- **Operational isolation:** support access, audit, and administrative boundaries.

Not every workload requires physical isolation. Logical isolation may be suitable if the implementation is verified and accepted by the threat model. High-risk data or workloads may require dedicated accounts, clusters, keys, or regions.

### Questions to Ask the Vendor

- How is the tenant ID checked across every API and background job?
- Are cross-tenant access and isolation regression tests performed?
- Under what circumstances can support staff access tenant data?
- Are customer-managed keys or per-tenant keys supported?
- Do backups, logs, analytics, and support bundles preserve tenant boundaries?
- Are there shared queues/caches/storage holding multi-tenant data?
- When a tenant is deleted, how are replicas and backups handled?

### Blast Radius

Assess the impact scope if a credential, adapter, or control-plane component is compromised. An integration identity with permissions across all teams creates a large blast radius. Separating credentials, accounts, worker pools, and policy scopes reduces impact.

## 9. Data Storage, Residency, and Sovereignty

Data residency is the geographic location where data is stored or processed as required. Data sovereignty additionally involves the laws, access rights, and legal jurisdictions applicable to the data. Knowing only the region of the primary database is insufficient to draw conclusions.

### Identifying Data Locations

Inspect separately:

- Primary databases and read replicas.
- Object storage and artifact caches.
- Logs, metrics, traces, and analytics.
- Audit archives.
- Backups, snapshots, and disaster recovery replicas.
- Search indexes, caches, and queues.
- Support bundles and diagnostic exports.
- Subprocessors and vendor telemetry systems.

Contracts must clarify regions, subprocessors, processing purposes, retention periods, support access rights, and change notifications. Technical evidence or verifiable configuration is needed, rather than relying solely on marketing claims.

### Data Classification

A taxonomy may include public, internal, confidential, and restricted. The organization must define examples and corresponding control requirements. Repository URLs or topology may be internal/confidential even though they are not secrets; credentials and private keys require higher protection levels.

### Data Minimization and Pseudonymization

Send only necessary metadata to the control plane. Stable internal IDs can be used instead of email addresses or full names if dashboards do not require direct identification. If analytics are needed, consider pseudonymization and restricting access to detailed data.

## 10. Encryption, Key Management, and Secrets

Encryption must be evaluated at rest, in transit, and in use. More importantly, evaluate who controls the keys, who can request decryption, and how keys are rotated/revoked.

### Encryption at Rest and in Transit

- Databases, object storage, backups, and queues require encryption at rest.
- Connections between portal, adapters, provider, and agents require appropriate TLS.
- Internal service-to-service traffic requires peer authentication when demanded by the threat model.
- Keys, certificates, and trust bundles require lifecycle management and rotation.

### Provider-Managed Keys vs. Customer-Managed Keys

| Criterion | Provider-Managed Key | Customer-Managed Key |
|---|---|---|
| Operations | Provider manages most of the lifecycle | Customer manages key policies and lifecycle |
| Control | Less customizable | Can control access, rotation, and revocation |
| Outage impact | Depends on provider's key service | May depend on customer's KMS |
| Responsibility | Provider per contract | Customer must ensure key availability |
| Exit/revocation | Per provider capabilities | Can revoke, though data impact must be understood |

Customer-managed keys do not automatically guarantee that the provider cannot access plaintext while the application is processing data. Actual encryption boundaries and support access must be understood.

### Secrets

- The IDP should store secret references and policy metadata, not secret values in the catalog.
- Secret values belong in an approved secret manager.
- Workload identity should be preferred over static keys whenever possible.
- Secret access requires scoping, audit, TTL, and rotation.
- Logs, events, and support bundles must redact credentials.
- Production secret access requires separate controls and potentially approvals.

## 11. Backup, Retention, Deletion, and Disaster Recovery

The data lifecycle must be evaluated from creation through deletion, including replicas, backups, and data held by subprocessors.

### Retention by Data Type

| Data | Retention Questions |
|---|---|
| Catalog metadata | How long must it be retained post-decommission for audit and dependency history? |
| Workflow history | Is it needed for investigations and compliance? |
| Audit events | What retention duration and immutability are required? |
| Logs/traces | Can retention be shortened or sensitive data filtered? |
| Secret metadata | When a resource is deleted, how are references and leases revoked? |
| Backups | On what schedule do backups expire and get purged? |
| User/group data | How are deprovisioning and deletion requests processed? |

### RPO and RTO

- RPO is the maximum amount of data that can be lost during recovery.
- RTO is the target time for the service to return to operation.

RPO/RTO should be defined separately for the portal, catalog, workflow state, audit, and dependencies. The portal may tolerate longer downtime than workflow state or the audit store if organizational requirements differ.

### Restore Testing

Require the vendor or operations team to demonstrate:

- Backups can be restored, not merely created successfully.
- Encryption keys remain available during DR.
- In-flight workflows are recovered or reprocessed safely.
- Catalog and provider observed state are reconciled.
- Audit records are not lost or inadvertently modified.
- Recovery does not cause duplicate side effects or delete resources newer than the snapshot.

### Deletion and Exit

Upon service termination, clarify how to export catalog, workflows, audit, and configurations; delete primary/replica data; handle backups per retention; revoke credentials; remove connectors/agents; and certify deletion. The exit plan should be reviewed before signing the contract.

## 12. Threat Model for the IDP and Integrations

An IDP often holds permissions to create repositories, provision cloud resources, deploy workloads, and read sensitive metadata. Consequently, it is a high-value control plane for attackers.

### Assets to Protect

- Identities and role bindings.
- Service catalog and ownership metadata.
- Templates, workflows, and IaC definitions.
- Provisioning credentials and workload tokens.
- Secret references and secret values in source systems.
- Artifact provenance and deployment approvals.
- Audit logs and policy configurations.
- Tenant data and workflow execution state.

### Threat Scenarios

| Threat | Impact | Controls to Evaluate |
|---|---|---|
| Account takeover | Attacker creates or deploys resources | MFA/SSO, session policy, anomaly detection |
| Privilege escalation | Developer bypasses team/environment permissions | Default-deny, scope tests, approval separation |
| Malicious template | Template creates backdoors or exfiltrates secrets | Review, signing, provenance, and controlled publishing |
| Compromised adapter | Access to multiple systems via powerful credentials | Least privilege, isolation, rotation, and audit |
| Cross-tenant data leak | Data from other teams/tenants is exposed | Tenant isolation tests and access boundaries |
| Supply-chain compromise | Untrusted artifacts get deployed | Digest pinning, provenance, and signature verification |
| Webhook spoof/replay | Workflows triggered falsely or repeatedly | Signatures, timestamps, deduplication |
| Metadata tampering | Owner/environment altered to bypass policy | Source of truth, field-level authorization, and audit |
| Support access misuse | Provider/operator views data outside scope | Just-in-time access, approval, and session audit |
| Data exfiltration | Logs/metadata/secrets sent externally | Egress control, minimization, and DLP as needed |

### Shared Responsibility

For SaaS or managed services, build a responsibility matrix:

- Which infrastructure, patching, and service security controls is the provider responsible for?
- Which SSO, role, network, and data classification configurations is the customer responsible for?
- Who manages connectors, runners, secrets, and cloud permissions?
- Who investigates incidents and provides evidence?
- Who notifies of breaches, and within what timeframe?

Do not assume provider certifications replace verifying tenant configurations or the organization's responsibility to protect credentials.

## 13. Evaluating Integration Capabilities and Operational Boundaries

A deployment model is only viable if the IDP can connect to toolchains and runtimes within existing network boundaries.

### Network and Connectivity

- Inbound or outbound connector?
- Are private link, VPN, or peering supported?
- Can egress destinations be allowlisted?
- How are DNS, proxies, and certificate trust configured?
- Does the agent need cluster-wide access or only specific namespaces?
- How does a network partition affect the control plane and running workloads?

### API and Integration Contracts

- Do APIs have versioning, rate limits, and idempotency?
- Do webhooks have signatures and retry semantics?
- Are there event delivery guarantees, or is polling required?
- Is a sandbox available for testing integrations?
- Can state and audit records be exported via API?
- Can adapters run inside the customer network?

### Operational Ownership

| Component | Owner to Define |
|---|---|
| Portal/control plane | Provider or platform operations |
| Identity federation | IAM team |
| Adapter/connector | Platform integration team |
| Cloud/IaC credentials | Cloud platform/security |
| Secret manager | Secrets/platform security |
| Catalog ownership data | Platform product/service owners |
| Workflow state/queue | Provider or platform operations |
| Audit/observability | Security/SRE |
| Backup/DR | Owner per data store and service boundary |

A component without an owner, dashboard, runbook, and escalation path becomes an operational risk even if the architecture looks sound on paper.

## 14. Evaluating Vendors, Contracts, and Exit Capability

For commercial products or managed services, both technical aspects and service terms must be evaluated.

### Due Diligence

- Security architecture and threat model.
- Audit reports/certifications matching the usage scope.
- Subprocessor list and change notifications.
- Data processing terms and residency.
- Support access and privileged operations.
- Vulnerability disclosure and patch SLA.
- Incident notification and cooperation.
- SLA, service credits, and maintenance windows.
- Backup, restore, and DR evidence.
- API limits, export, and data portability.

### Exit Strategy

Before selecting, determine:

- In what format are catalog and ownership metadata exported?
- Can workflow definitions and execution history be exported?
- Can policies, templates, and integration configurations be migrated to another system?
- Where must audit records be kept, and can integrity be proven?
- How are secrets and credentials revoked?
- How are connectors/agents removed and verified to no longer have access?
- Within what timeframe are primary, replica, and backup data deleted?

Export capability is not just downloading a CSV file. Data must retain enough structure and relationships to sustain operations or satisfy audits after migration.

## 15. Building a Decision Matrix and Scoring Model

After eliminating options that violate hard constraints, a scoring model can be used to compare remaining solutions. Weighted scores must not be used to compensate for an unmet mandatory requirement.

### Two-Step Evaluation

**Step 1 — Mandatory Gate:** mark pass/fail for identity integration, data residency, authorization, tenant isolation, audit, backup/DR, connectivity, and exit requirements.

**Step 2 — Priority Scoring:** score criteria such as developer experience, integration readiness, time to value, customization, TCO, and operational effort.

### Example Weights

| Criterion | Illustrative Weight |
|---|---:|
| Security and authorization quality | 20% |
| Identity integration | 10% |
| Data residency/storage controls | 15% |
| Reliability and recovery | 15% |
| Developer experience | 15% |
| Integration/toolchain fit | 10% |
| TCO and operational effort | 10% |
| Portability/exit | 5% |
| **Total** | **100%** |

Weights should be agreed upon prior to scoring. An organization with strict data sovereignty requirements may increase the weight of data controls; an organization with a strong operations team may be more open to self-hosted options.

### Scoring Scale

| Score | Interpretation |
|---:|---|
| 1 | Does not meet requirement or requires major changes |
| 2 | Partially meets requirement, with significant gaps |
| 3 | Meets basic requirements, requires some workarounds |
| 4 | Meets requirements well, with clear evidence |
| 5 | Fully meets requirements, verified in a relevant pilot or reference |

### Formula

\[
WeightedScore = \sum_{i=1}^{n} Weight_i \times Score_i
\]

Scores only assist comparison. Evidence, assumptions, confidence, and risks must be recorded for each criterion. Small differences in total scores should not be treated as definitive proof that one solution is superior.

## 16. Example Evaluation of Three Options

Suppose an organization has a centralized identity provider, private Kubernetes clusters, and requirements to keep secrets and sensitive operational data internal, while wanting to reduce portal maintenance effort.

Three options:

- A: SaaS control plane, integrating cloud and clusters via connectors.
- B: Self-hosted IDP in internal Kubernetes.
- C: Managed control plane, with workflow runners and secret integrations running inside the internal network.

### Mandatory Gate

| Requirement | A: SaaS | B: Self-Hosted | C: Managed + Internal Execution |
|---|---|---|---|
| SSO and group mapping | Needs verification | Can integrate | Needs verification |
| Internal secret values | Depends on connector and secret model | Can control | Can keep in internal secret manager |
| Private cluster access | Connector/private link | Internal | Internal runner/agent |
| Tenant/team isolation | Needs testing and provider evidence | Designed/operated by organization | Needs testing for both control plane and agent |
| Audit export | Per provider contract | Designed by organization | Must export from both control plane and runner |
| Backup/DR | Per provider SLA/evidence | Organization responsible | Shared responsibility |

If an option fails a hard requirement, do not continue adding points as if it were still a valid candidate. Clarify the gap and decide whether it can be resolved via configuration or contract.

### Operational Comparison

| Aspect | A: SaaS | B: Self-Hosted | C: Managed + Internal Execution |
|---|---|---|---|
| Portal operational effort | Lower | Higher | Lower |
| Control over data plane | Via connector | Internal | Internal execution |
| Control plane upgrades | Provider | Organization | Provider |
| Customizability | Within product boundary | High | Within extension/agent boundary |
| Primary dependency | Provider availability/connectivity | Internal operations | Provider + connector availability |
| DR responsibility | Provider and customer integration | Customer | Shared |

In this example, option C may be a balanced candidate if connector boundaries, data flows, and audit meet requirements. This is not yet a final product selection; it must be validated through prototyping, contract review, and a pilot with representative workloads.

## 17. Targeted Proof of Concept and Pilot

A polished demo does not prove a solution is ready for production. A PoC must test architectural risks capable of changing the decision.

### PoC Scenarios

1. Sign in via a real identity provider or equivalent sandbox.
2. Synchronize groups/teams and test user joiner/mover/leaver flows.
3. Create services and environments for two independent teams.
4. Test cross-team and cross-environment negative access.
5. Execute a provisioning workflow with side effects.
6. Verify secret values do not enter the catalog, logs, or telemetry.
7. Inspect data flows, regions, and egress.
8. Simulate provider/connector outage and observe workflow state.
9. Export catalog, audit, and workflow metadata.
10. Restore a backup or verify DR evidence within scope.
11. Revoke identities and credentials, and verify propagation.
12. Measure task completion, manual intervention, and support effort.

### Success Criteria

- Hard constraints are proven through tests or evidence.
- No cross-team/tenant access outside policy.
- Workflows can recover from timeouts and partial failures.
- Data flows match classification and residency requirements.
- Secret handling respects boundaries.
- Audit records link actor, action, resource, and outcome.
- Developers complete representative tasks within acceptable time and effort.
- The platform team can operate, observe, and support the system.

PoCs should restrict data and permissions. Do not use production secrets or grant broad admin permissions just for a demo.

## 18. Migration and Rollout Plan After Selection

After selecting a solution, roll out capability by capability and cohort by cohort. It is unnecessary to migrate all toolchains, identities, or resources at once.

### Phases

1. **Foundation:** identity, network, audit, catalog, and data boundaries.
2. **Integration pilot:** connect one CI tool, one runtime target, and one service catalog flow.
3. **Design partner:** onboard a few representative teams, gather feedback and outcomes.
4. **Limited production:** expand to workloads with controlled risk.
5. **Broad adoption:** standardize templates, policies, and support.
6. **Optimization:** improve cost, reliability, integrations, and developer experience.
7. **Legacy retirement:** decommission legacy components only after consumers, data, and rollback plans have been addressed.

### Migration Checklist

- Identity/group mappings verified.
- Role bindings and service ownership reconciled.
- Secret references and credentials migrated or securely integrated.
- Data classification, residency, and retention applied.
- Retention/export plans in place for workflow state and audit history.
- Connector/network permissions scoped to least privilege.
- Runbooks, dashboards, on-call, and escalation paths ready.
- Backup/restore and rollback tested.
- Owners and users notified.
- Exit/rollback criteria defined prior to rollout.

## 19. Metrics to Track Selection Quality and Operations

Post-deployment, validate initial assumptions using real operational data.

| Metric | Meaning |
|---|---|
| Time to onboard a team | Time from request until a team can actively use the IDP |
| Identity provisioning latency | Time to synchronize users/groups and permissions |
| Access denial accuracy | Rate of correct allow/deny outcomes per policy tests |
| Cross-team isolation findings | Number of cross-boundary access defects |
| Secret exposure incidents | Number of incidents where secrets leak into portal/logs/telemetry |
| Data residency compliance | Percentage of data stores/backups in the right regions |
| Audit completeness | Percentage of critical actions with complete audit records |
| Connector availability | Availability level of connectors/agents |
| Workflow recovery rate | Percentage of executions recovering from transient failures |
| Restore test success | Results of backup/restore testing |
| Data export completeness | Completeness of exported data during migration drills |
| TCO per onboarded service/team | Platform cost per appropriate adoption unit |
| Developer task completion | Percentage of developers completing tasks independently |
| Manual intervention rate | Percentage of workflows requiring operator intervention |

Metrics require denominators, time windows, owners, and action thresholds. A green dashboard should not be treated as a substitute for security tests, restore tests, or audit reviews.

## 20. Common Selection Pitfalls

| Pitfall | Consequence | Improvement |
|---|---|---|
| Choosing by feature count | Overlooking hard constraints and operational fit | Requirement gates and threat-model-driven PoCs |
| Assuming SaaS is always cheaper | Ignoring licenses, egress, integration, and exit costs | Calculate full TCO |
| Assuming self-hosted is always safer | Overlooking weak patching, backups, and operations | Assess shared responsibility and evidence |
| Checking only primary database region | Logs, backups, or analytics may reside elsewhere | Map data flows for every data store |
| Using one admin credential for all adapters | Large blast radius, difficult to audit | Workload identity and least privilege |
| Testing only successful logins | Missing cross-team privilege escalation | Negative authorization tests |
| Trusting client-supplied labels | Metadata tampering alters policies | Source of truth and field-level authorization |
| Skipping support access checks | Provider/operator may access data beyond expectations | JIT access, approval, and audit |
| Skipping deletion/exit checks | Data persists after contract termination | Export/deletion evidence and exit clauses |
| Scoring before filtering hard constraints | Total scores mask unmet mandatory conditions | Pass/fail gates before weighted scoring |
| Demoing only happy path in PoC | Missing outages, revocations, and partial failures | Threat-driven PoC |
| No operational owner | Broken integrations have no clear accountability | RACI, SLOs, runbooks, and escalation paths |

## Self-Check Questions

1. Which capabilities should be included in the IDP evaluation scope?
2. Why must hard constraints be separated from weighted preferences?
3. How do SaaS, self-hosted, managed control plane, and hybrid models differ in operational responsibility and data boundaries?
4. Why is it necessary to map data flows for logs, backups, analytics, and support bundles in addition to the primary database?
5. Which parts of the identity lifecycle do SAML, OIDC, SCIM, and workload identity federation address?
6. Why should user access tokens not be forwarded to every adapter?
7. How do RBAC, ABAC, resource hierarchies, and default-deny support multi-team authorization?
8. How should tenant isolation be tested across database, compute, network, identity, and storage layers?
9. How does data residency differ from data sovereignty?
10. What are the trade-offs between provider-managed keys and customer-managed keys?
11. How should RPO, RTO, backup restore, and deletion evidence be verified?
12. Which threat models are particularly important for an IDP with provisioning and deployment permissions?
13. What must be documented in the shared responsibility matrix between provider and customer?
14. In what order should a decision matrix apply hard gates and weighted scoring?
15. Which failure modes beyond the happy path should a PoC test?
16. Which metrics demonstrate that the solution is operating according to the assumptions made during selection?

Evaluating deployment models, identity, authorization, and data storage helps an organization view the IDP as a control plane holding critical permissions and data. When requirements are clearly classified, data flows are traced, identity and authorization are tested, tenant isolation has evidence, storage/retention/DR are verified, and decisions are backed by a PoC and TCO analysis, the organization can select a model suited to its real risks and operational capabilities.
