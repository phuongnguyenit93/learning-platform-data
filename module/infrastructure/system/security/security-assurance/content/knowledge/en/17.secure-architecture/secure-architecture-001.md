# Security Architecture Review

## 1. Why review security architecture?

An invoice-management SaaS platform serving hundreds of enterprises may already have deployed SSO, database encryption, an API gateway, a WAF, and a monitoring system. However, a new export flow is added: an API creates a job, a message broker forwards the request to a worker, and the worker uses a service account to read data and write files to object storage. The initial design does not specify who has permission to download the file, how tenant context is protected, or who controls shareable links.

Each individual component may be configured properly according to its own documentation, yet **the way components combine can still create an unauthorized access path**. This is the problem that a **Security Architecture Review (SAR)** needs to detect before a system or change goes into operation.

A security architecture review is a structured evaluation of **system architecture, data flows, trust boundaries, assumptions, security requirements, and control design** to determine whether the design addresses known risks, supports security objectives, and can be verified.

In the **SECURITY_SECURITY_ASSURANCE** module, architecture review is one link in a continuous assurance program. It connects:

**Business context → assets/data flows → threats and risks → security requirements → architecture controls → verification evidence → findings → remediation → residual risk.**

The goal is not to produce a pretty diagram or a list of well-known technologies. The goal is to reach an **evidence-based, scoped, and re-verifiable conclusion** about whether the design meets security requirements.

> An architecture can include many security products and still be insecure if trust boundaries, effective permissions, data flows, and responsibilities across components are not clearly designed.

## 2. Which questions does a security architecture review answer?

A good review must clarify:

1. **Which assets does the system protect?** Data, identities, transactions, services, keys, configurations, and operational capability.
2. **Who or what can interact with the system?** Users, admins, workloads, vendors, API clients, batch jobs, and partners.
3. **Where does data travel?** Components, network zones, queues, storage, logs, backups, and recipients.
4. **Where are the trust boundaries?** Places where identity, authority, responsibility, tenant, or level of control changes.
5. **Which threat scenarios can occur?** Spoofing, tampering, disclosure, privilege escalation, misuse, failure, or abuse.
6. **Which security requirements must be met?** Authentication, authorization, isolation, encryption, audit, resilience, privacy, and recovery.
7. **Are controls placed in the right locations?** Do they cover the happy path, negative path, admin path, async path, and failure modes?
8. **Can correct design and implementation be proven?** Are there testable requirements, owners, evidence, and change traceability?
9. **What is the residual risk?** Unaddressed gaps, exceptions, vendor dependencies, and unverified assumptions.

### Review outcomes are not just “Approved”

A review decision should include:

- Scope, architecture version, and evaluated environment.
- List of assets, actors, flows, and trust boundaries.
- Threat/risk register and security requirements.
- Findings with severity, evidence, owner, and deadline.
- Decisions on controls, exceptions, and residual risk.
- Conditions to complete before release or before expanding scope.
- Verification plan and review triggers when the architecture changes.

An **Approved with conditions** status must state explicit conditions, deadlines, accountable owners, and verification methods. If evidence for an important assumption is not yet available, record it as **Open / Not verified**, rather than treating it as PASS.

## 3. Distinguishing security architecture, design review, threat modeling, and penetration testing

| Activity | Focus | Typical timing | Primary output |
| --- | --- | --- | --- |
| **Security architecture review** | Structure, boundaries, controls, assumptions, and ability to meet requirements. | New designs, major changes, pre-release, and trigger-based reviews. | Review record, findings, architecture decisions, verification plan. |
| **Threat modeling** | How attackers or failures can impact assets/flows. | During design and when risk changes. | Threat scenarios, attack paths, mitigations, residual risks. |
| **Secure design/code review** | Implementation logic, code, configuration, and how controls are realized. | During development and pull requests. | Review comments, code/config findings, tests. |
| **Penetration testing** | Controlled exploitation of weaknesses in a running system. | Risk-based, pre-release, or periodic. | Exploitation findings, proof of impact, retest. |
| **Security control assessment** | Whether controls as designed and operated meet criteria. | Within assurance/audit programs. | Design/operating effectiveness, evidence, and conclusion. |
| **Compliance assessment** | Whether requirements from frameworks, laws, or contracts are met. | By scope and assessment period. | Mapping, evidence, gaps, compliance conclusion. |

These activities complement each other but **do not replace one another**. Penetration testing cannot prove every architectural assumption was examined; an architecture diagram does not prove live endpoints have no vulnerabilities; a compliance checklist does not by itself prove controls are effective.

## 4. Scope and when to perform a review

Reviews should be triggered by **risk level and architectural changes**, not solely by a fixed calendar.

### Situations that warrant a review

- A new system or service, especially one handling sensitive data or serving multiple tenants.
- Changes to a trust boundary, network topology, identity provider, or authentication flow.
- Adding a public API, webhook, partner integration, event consumer, or data export.
- Changes to the authorization model, role mapping, service identity, or admin privileges.
- Migrating cloud accounts/regions, or adding a Kubernetes cluster, database, object storage, or analytics platform.
- Adding AI/ML, a data lake, a third-party processor, or a new data processing path.
- Changes to cryptographic design, KMS policy, secrets management, or certificate trust.
- Increasing service criticality, or changing RTO/RPO or DR architecture.
- An incident, penetration-test finding, control failure, or change in obligations.
- Deprecating components, consolidating systems, or changing providers.

### Classifying review depth

| Review type | Suitable scope | Example |
| --- | --- | --- |
| **Initial architecture review** | Overall architecture and primary trust boundaries. | A new SaaS platform prior to production deployment. |
| **Focused review** | A specific high-risk change or flow. | Adding an export worker and object storage. |
| **Design delta review** | Only the changed portion plus cascading impacts. | Adding an IdP or changing key management. |
| **Reassessment** | An operating architecture whose threats, dependencies, or controls changed. | An incident, cloud migration, or new vendor. |
| **Architecture assurance review** | Reconciling design against implementation and evidence. | Checking whether a deployed release matches the ADR/controls. |

A focused review does not mean ignoring dependencies. If changing a message consumer alters database permissions or data paths, its impact must be traced across related components.

## 5. Input artifacts and required information

You do not need to wait for a perfect documentation set to begin. However, reviewers must know **what is verified fact, what is an assumption, and what is missing**.

| Input | What to inspect | Purpose |
| --- | --- | --- |
| **Business context** | Objectives, users, processes, impact of errors or disruption. | Understand business risk. |
| **System context diagram** | External entities, services, dependencies, and boundaries. | Define scope. |
| **Data flow/DFD** | Data sources, processing, stores, recipients, copies, and protocols. | Identify where data moves. |
| **Deployment/network view** | Cloud accounts, VPC/VNet, subnets, ingress/egress, regions, clusters. | Inspect technical placement and boundaries. |
| **Identity/access model** | IdP, users, roles, service accounts, workload identity, PAM. | Identify permission paths. |
| **Data classification** | Data types, sensitivity, retention, owner. | Select appropriate control levels. |
| **Threat model/risk register** | Scenarios, likelihood, impact, existing controls. | Prioritize the review. |
| **Security requirements** | Testable conditions, source, and owner. | Serve as evaluation criteria. |
| **Architecture Decision Records (ADR)** | Choices, alternatives, rationale, and consequences. | Understand trade-offs. |
| **Control/config evidence** | IaC, policies, API contracts, tests, monitoring. | Reconcile design with reality. |
| **Third-party/service inventory** | Vendors, SDKs, SaaS, subprocessors, and shared responsibility. | Inspect external boundaries. |
| **Operational/recovery design** | Logging, incident response, backup, DR, runbooks. | Evaluate operations and resilience. |

### When documentation is incomplete

Explicitly record **Assumption**, **Unknown**, or **Evidence gap**, assigning an owner and verification method. Do not infer that “managed by the cloud provider” means a control is implemented; likewise, do not treat a component missing from a diagram as nonexistent.

## 6. Architectural views to review

A large system cannot be evaluated adequately from a single diagram. Use interconnected views:

| Architecture view | Contents | Security questions |
| --- | --- | --- |
| **Context view** | Actors, external systems, objectives, and trust. | Who interacts and where does data enter/leave? |
| **Logical/component view** | Services, modules, responsibilities, and APIs. | Which component enforces controls and are there circular dependencies? |
| **Data flow view** | Data, transformations, stores, queues, and recipients. | Where does sensitive data go and how is it minimized? |
| **Deployment view** | Cloud resources, clusters, accounts, regions, and runtime. | Where are network and administrative boundaries? |
| **Identity/access view** | Users, roles, groups, workload identities, and trust. | Who has effective permissions and via which path? |
| **Security control view** | Prevent/detect/respond/recover controls. | Are controls placed at the right points and testable? |
| **Operations view** | Logs, alerts, incident response, patching, backup, DR. | How does the system detect and recover? |
| **Supply-chain view** | Source code, CI/CD, dependencies, artifacts, signing. | Who can modify software and ship it to production? |

Views must share **common IDs or references** so a component/flow can be traced to threats, requirements, controls, and tests. If the same API is given three different names across three documents, reviewers cannot easily verify that evidence refers to the same endpoint.

## 7. Trust boundaries and zoned architecture

A **trust boundary** is a boundary where assumptions about identity, authority, trust level, responsibility, or ability to control changes shift. It can lie between two network zones, two tenants, two cloud accounts, an organization and a vendor, or processes with different privileges.

Examples:

- Browser/client → public API.
- Public ingress → application subnet.
- Application service → database.
- Tenant A → shared multi-tenant service → tenant B.
- CI/CD runner → artifact registry → production cluster.
- SaaS platform → third-party processor.
- Production → analytics, staging, support, or backup environments.

### Boundary diagram for a SaaS platform

~~~mermaid
flowchart TB
    subgraph External["External trust zone"]
      U["Customer user"]
      IDP["Customer IdP"]
      V["Third-party vendor"]
    end
    subgraph Edge["Public edge boundary"]
      CDN["CDN / WAF / Gateway"]
    end
    subgraph App["Application trust zone"]
      API["API services"]
      AUTH["Authorization service"]
      WORK["Background workers"]
    end
    subgraph Data["Restricted data zone"]
      DB[("Tenant data DB")]
      OBJ[("Object storage")]
      KMS["KMS / secrets"]
    end
    U --> CDN
    IDP <--> API
    CDN --> API
    API --> AUTH
    API --> DB
    API --> WORK
    WORK --> OBJ
    API --> KMS
    WORK --> KMS
    API --> V
~~~

### How to review a boundary

1. Identify **source and destination**, identities of both sides, protocols, and data crossing the boundary.
2. Identify who manages each side, who changes policy, and who is accountable.
3. Enumerate attacker capabilities and trust assumptions.
4. Check authentication, authorization, integrity, encryption, rate limiting, and logging according to risk.
5. Inspect error paths, retries, failover, and bypass paths.
6. Define test cases and required evidence.

**A private network does not automatically mean trusted.** Workloads inside the same VPC can be compromised, service identities can be stolen, and peering configurations can expand reachability. Trust must rely on verified identity, authorization, policy, and observability.

## 8. Threat modeling tied to architecture

Threat modeling provides a systematic way to ask how an attacker can **impact assets across a specific flow or boundary**.

### Illustrative STRIDE workflow

| Category | Meaning | SaaS example |
| --- | --- | --- |
| **Spoofing** | Impersonating an identity or source. | A token from an unapproved IdP is accepted. |
| **Tampering** | Modifying data, messages, or configuration. | A tenant ID in a queue message is altered. |
| **Repudiation** | Inability to attribute an action. | An export job cannot be linked to an actor. |
| **Information Disclosure** | Unauthorized data exposure. | User A reads invoice B. |
| **Denial of Service** | Degrading or halting service availability. | Queue backlog or export endpoint is abused. |
| **Elevation of Privilege** | Gaining unauthorized privileges. | A group claim from an IdP becomes PlatformAdmin. |

STRIDE is a **prompting taxonomy**, not an automated risk-scoring formula. One threat can span multiple categories; real business impact and actual controls must be examined.

### Flow-based threat modeling

~~~mermaid
flowchart TD
    A["Identify asset and business impact"] --> B["Draw components, data flows and boundaries"]
    B --> C["List actors and attacker capabilities"]
    C --> D["Derive threat scenarios"]
    D --> E["Define security requirements"]
    E --> F["Choose controls and design alternatives"]
    F --> G["Define verification and evidence"]
    G --> H{"Risk within acceptance criteria?"}
    H -- "No" --> I["Redesign / mitigate / escalate"]
    I --> F
    H -- "Yes with evidence" --> J["Record decision and reassessment triggers"]
~~~

### Example attack path

**Attacker goal:** obtain tenant B's invoice.

1. Create a valid account in tenant A.
2. Guess or collect an invoice ID belonging to tenant B.
3. Call the export API.
4. The API checks the role but does not verify tenant ownership.
5. The worker picks up the job and uses a database service account with read access across all data.
6. The file is generated and the download link is not bound to the principal or tenant.

If a review only checks API authentication, the attack path across steps 4–6 is missed. You need **authorization at the object, job, and download layers**, along with end-to-end tests.

## 9. Secure architecture principles

The principles below guide design; each principle must be made concrete through appropriate requirements, controls, and evidence.

| Principle | Meaning | Signs in the architecture |
| --- | --- | --- |
| **Least privilege** | Each identity has only the permissions required for its task. | Narrow role/workload permissions, bounded scope, and periodic reviews. |
| **Default deny / secure defaults** | Deny by default unless an explicit allowance exists. | APIs, storage, networks, and policies start in a secure default state. |
| **Defense in depth** | Multiple independent layers reduce reliance on a single control. | App-layer authz, DB scoping, storage policy, and monitoring. |
| **Separation of duties** | Separate tasks or decisions with conflicting risks. | Request/approval, deploy/admin, key admin/data access. |
| **Complete mediation** | Check authorization at every relevant access point. | API, worker, export, download, and object-level checks. |
| **Minimize attack surface** | Reduce unnecessary endpoints, ports, dependencies, and privileges. | Narrow service exposure, egress allowlists, dependency cleanup. |
| **Fail securely** | Failures do not open permissions or bypass protections. | Auth/KMS/policy outages do not fall back to broad allow mode. |
| **Isolation/compartmentalization** | Limit blast radius when a component is compromised. | Tenant isolation, account separation, workload boundaries. |
| **Assume breach / verify explicitly** | Do not trust a request merely because it comes from an internal network. | Workload identity, policy, telemetry, and revalidation. |
| **Secure by design/default** | Security is considered from the start and restrictive by default. | Threat modeling, approved baselines, privacy/data minimization. |
| **Observability/accountability** | Important actions can be detected and attributed. | Audit events, correlation IDs, alerting, and log protection. |
| **Resilience/recoverability** | Maintain or restore function during/after incidents. | Backup/DR, isolation, runbooks, and restore tests. |

### Avoid applying slogans mechanically

“Defense in depth” does not mean adding as many products as possible. Multiple overlapping controls that share the same identity or policy can create a **common-mode failure**. Reviewers must identify **which threat each layer addresses, what it depends on, and what independent evidence supports it**.

## 10. Identity and access management architecture

Identity is a critical boundary between people, services, and resources.

### Factors to review

- Identity sources: IdP, local accounts, federation, workload identity.
- Authentication strength, MFA/step-up, session lifetime, and account recovery.
- Authorization model: RBAC, ABAC, ReBAC, ACLs, direct grants.
- Tenant/object-level authorization, resource ownership, and context integrity.
- Service-to-service identity, token audience/scope, and credential lifecycle.
- Admin/PAM/JIT/break-glass, approvals, and audit.
- JML, provisioning/deprovisioning, stale accounts, and role reviews.
- Caches, sessions, token revocation, and permissions after changes.

### Identity flow diagram

~~~mermaid
sequenceDiagram
    participant U as User
    participant IDP as Trusted IdP
    participant API as API / Relying Party
    participant AUTH as Authorization
    participant DATA as Tenant Data
    U->>API: Start login
    API-->>U: Redirect with protected transaction
    U->>IDP: Authenticate
    IDP-->>API: Verified federation response
    API->>API: Bind issuer + subject + tenant context
    U->>API: Request object action
    API->>AUTH: Principal + action + resource + context
    AUTH-->>API: Allow / Deny
    API->>DATA: Tenant-scoped operation if allowed
    API-->>U: Minimal authorized response
~~~

**A valid token is not unlimited access.** Reviews must separate authentication, identity binding, and resource-level authorization.

### Service identities must be reviewed like privileged users

Workers, CI runners, cron jobs, controllers, and integration accounts can access far more data than an individual user. Each identity needs an owner, purpose, scope, credential/key lifecycle, monitoring, and tests for prohibited actions.

## 11. Data architecture, tenant isolation, and privacy

A multi-tenant architecture must clearly specify **how data and permissions are separated**. Common options:

| Model | Characteristics | Risks to review |
| --- | --- | --- |
| **Shared DB, shared schema** | Tenant data shares tables with a tenant key. | Queries missing tenant predicates, wrong cache keys, broad service privileges. |
| **Shared DB, separate schema** | Each tenant has its own schema in the same DB. | Cross-schema grants, migrations, and connection routing. |
| **Separate database per tenant** | Each tenant has its own DB. | Managing many DBs, backups, credentials, routing, and cost. |
| **Separate account/project/environment** | Stronger infrastructure boundary per cloud model. | Cross-account trust, shared control plane, central admin, and drift. |

No single model fits every system. Reviews must weigh **sensitivity, blast radius, customer requirements, operational capability, cost, and actual evidence**.

### Data flows must include copies

The primary DB may have strong isolation while analytics warehouses, search indexes, caches, exports, backups, logs, or support tooling enforce different policies. Each copy needs an **owner, purpose, classification, retention, and authorization**.

### Privacy by design

A security architecture review should ask:

- Are data fields collected or transferred beyond what is needed?
- Does the data flow introduce a new recipient/vendor or a new purpose?
- Are deletion, correction, and retention synchronized downstream?
- Do analytics, logs, and test environments contain unnecessary real personal data?
- Are privacy requirements testable across APIs, events, and storage?

## 12. Network architecture and service-to-service communication

Network segmentation can reduce lateral movement, but **network location should not be treated as proof of identity**.

### Review questions

1. Which public ingress endpoints are truly necessary? Are admin endpoints exposed?
2. Is egress restricted by business need and per workload?
3. Does service-to-service communication have appropriate authentication/authorization and channel protection?
4. Is there trust across VPC/VNet peering, private endpoints, shared services, or vendor connections?
5. Are DNS, service discovery, and certificate validation protected?
6. Are east-west traffic and the metadata/management plane controlled?
7. If a pod/service is compromised, which resources can the attacker reach?
8. Are network policies verified in their effective state rather than only by reading IaC?

### Layered controls

- Narrow public ingress, with WAF/rate limits where appropriate.
- Network segmentation and egress policies.
- TLS/mTLS aligned with the threat model and trust boundaries.
- Workload identity and service-level authorization.
- Secrets not passed unnecessarily through environment variables or logs.
- Network flow logs, alerting, and runbooks.

**A private subnet does not by itself prove data is protected.** A workload callable by another service in the same zone still needs identity, scope, and tenant verification.

## 13. API, event-driven, and asynchronous architecture

API and event-driven architectures often expand the attack surface because data can be processed **after the initial request has ended**.

| Component | Points to review |
| --- | --- |
| **API Gateway** | Authentication, routing, rate limiting, request size, schema validation, TLS termination. |
| **Application API** | Object-level authorization, tenant binding, business rules, idempotency, data minimization. |
| **Webhook** | Sender authentication, signature/timestamp, replay protection, endpoint allowlist. |
| **Message broker** | Producer/consumer ACLs, topic separation, encryption, retention, DLQ. |
| **Background worker** | Workload identity, tenant context, job integrity, least privilege, retry safety. |
| **Export/download** | Ownership check, short-lived access, file scanning if appropriate, lifecycle. |
| **Internal API** | Not trusted by default; has authentication, authorization, versioning, and audit. |

### Transaction boundaries and outbox

If an API commits to the DB and then publishes an event, a failure between the two steps can leave state inconsistent. The architecture may use a **transactional outbox** or equivalent durable mechanism; reviewers should check idempotency, duplicates, replay, ordering, and reconciliation. Do not assume a broker provides end-to-end exactly-once semantics for every side effect.

### API versioning and backward compatibility

A new field can change data classification or recipients. Syntactically compatible schemas do not automatically preserve security compatibility. Contract changes must trigger reviews of data purpose, permissions, and consumer inventory.

## 14. Application architecture and secure coding boundaries

Reviews should examine where business authorization is enforced and where trusted data is constructed.

- Do not let controllers check only a broad role while services/repositories omit resource scoping.
- Do not take `tenantId`, `ownerId`, or `isAdmin` from the request without verifying its source.
- Separate DTOs by purpose instead of serializing entire entities.
- Validate input/output, deserialization, SSRF, injection, and file uploads according to threats.
- Handle errors without leaking secrets, PII, or internal state.
- Pay attention to cache keys, race conditions, concurrency, and retries.
- Separate admin, data access, and deployment privileges where appropriate.
- Use maintained frameworks/security libraries, manage dependencies, and enforce secure defaults.

### Java/Spring example: authorization at the service layer

~~~java
@Service
public class InvoiceService {
    private final InvoiceRepository repository;

    public InvoiceService(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public InvoiceSummary getInvoice(
            UUID invoiceId, VerifiedPrincipal principal) {

        String tenantId = principal.tenantId();
        if (tenantId == null || !principal.mayReadInvoices()) {
            throw new AccessDeniedException("Not authorized");
        }

        Invoice invoice = repository
                .findByIdAndTenantId(invoiceId, tenantId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND));

        return new InvoiceSummary(
                invoice.getId(),
                invoice.getIssueDate(),
                invoice.getAmount(),
                invoice.getStatus());
    }
}
~~~

This is an illustrative pattern. `VerifiedPrincipal` must come from a verified security context, not client-supplied request bodies or headers. The method must be invoked through the actual protection mechanism; tests must confirm authorization is enforced under the active Spring Security configuration. Tenant-scoping queries is one layer; workers, exports, and search must be verified separately.

### Testing architecture assumptions

- User A cannot read object B even when knowing its ID.
- A viewer role cannot export when policy forbids it.
- A principal missing a tenant is denied.
- Internal services are not trusted merely for residing on a private network.
- Errors/traces do not expose entities or tokens.
- Caches do not return responses from another tenant.

## 15. Cloud architecture and shared responsibility

Cloud adoption does not eliminate architectural responsibility. You must define **what the provider manages, what the organization configures, what workloads operate, and where evidence comes from**.

### Layers to examine

| Layer | Questions |
| --- | --- |
| **Organization/account hierarchy** | Are production/non-production, central security/logging, and delegated admin separated? |
| **IAM** | How are root/admin access, federation, roles, permission boundaries, and cross-account trust configured? |
| **Network** | VPC/VNet, routes, firewalls/security groups, private endpoints, egress, and DNS? |
| **Compute/container** | Images, runtime identity, secrets, isolation, admission policies, patching? |
| **Storage/database** | Encryption, access policies, backups, public exposure, data lifecycle? |
| **KMS/secrets** | Key ownership, grants, rotation, recovery, and audit? |
| **Logging/monitoring** | Centralization, immutable/tamper-resistant storage where needed, coverage, and alerts? |
| **Control plane** | Who can change policies, disable logging, create credentials, or deploy resources? |
| **IaC/CI/CD** | Change approval, policy-as-code, artifact integrity, secret handling? |

### Shared responsibility must be documented as a matrix

Do not simply write “the cloud provider secures the infrastructure.” Specify concrete controls:

- Which physical layers or managed services does the provider operate?
- What must the customer enable or configure for permissions, encryption, logging, or networking?
- Who is responsible for patching the OS, runtime, or container images?
- Who manages keys, certificates, and secrets?
- Does provider-supplied evidence cover the exact service, region, time period, and control?
- Are customer-configured controls checked at runtime?

A provider certification does not by itself prove the organization’s cloud accounts are securely configured.

## 16. Container, Kubernetes, and workload isolation

When using Kubernetes or container platforms, the architecture review should examine **the control plane, nodes, pods, networking, and identity**.

| Component | Architectural risk | Questions/controls |
| --- | --- | --- |
| **API server/control plane** | Broad cluster-admin rights or exposed endpoints. | Authentication, RBAC, audit, private endpoints, and admin paths. |
| **Namespace** | Treating namespaces as absolute isolation boundaries. | Network policies, RBAC, admission controls, and shared resources. |
| **Service account** | Pods holding tokens or permissions beyond need. | Workload identity, automount/token scope, least privilege. |
| **Secrets** | Secrets stored/read too broadly or leaked in logs. | Secret manager, encryption, rotation, access audit. |
| **Container image** | Images easily swapped or containing vulnerable dependencies. | Trusted registry, signing/provenance, scanning, pinning. |
| **Node/runtime** | Container escape or host compromise affects multiple workloads. | Isolation, patching, hardening, runtime detection. |
| **Network** | Pod-to-pod traffic broadly open by default. | NetworkPolicy, mTLS/identity-aware controls, egress limits. |
| **Persistent volumes** | Stored data and snapshots accessed improperly. | Storage classes, encryption, IAM, backup/restore. |

**A namespace is not by itself a complete security boundary.** If the threat model requires stronger isolation, separate clusters, accounts, node pools, or other mechanisms may be needed; decisions must consider blast radius, cost, and operability.

## 17. Supply chain, CI/CD, and software delivery architecture

An attacker does not need to exploit an API if they can **alter artifacts or pipelines before deployment**.

### Boundaries to review

- Developer workstation → source repository.
- Repository → CI runner.
- CI → dependency registries and build tools.
- Build artifact → registry/signing service.
- Deployment controller → production cluster.
- Production runtime → secrets/configuration.

### Key controls

- Branch protection, independent review, and clear merge/deploy permissions.
- Ephemeral/hardened CI runners, restricted secrets, and egress limits.
- Dependency pinning, provenance, SBOM, and vulnerability management.
- Artifact signing/verification and protection of signing keys.
- IaC review, policy-as-code, and drift detection.
- Separating build and deploy credentials; appropriate approvals for production.
- Auditing pipeline configurations and permission changes.

### Threat scenario

A CI runner has permission to read all production secrets and modify deployment policies. If the runner is compromised, an attacker can release malicious code or access data. The review must check **runner permissions, artifact trust, secret exposure, approvals, and detection**, not merely whether source code scanning exists.

## 18. Secrets, certificates, and cryptographic architecture

The review should inspect:

- Where secrets live, who can read them, their lifetime, and how rotation works.
- Whether data encryption keys are separated from ciphertext and unnecessary workloads.
- Whether key administration and data access are separated where appropriate.
- Whether TLS/mTLS is verified at every hop and endpoint.
- How certificate lifecycle, CA trust, revocation, and expiration are monitored.
- Whether backup/DR exists for key dependencies and restore testing is performed.
- Whether versioning and crypto agility exist when algorithms must change.
- Whether plaintext or key material can leak into logs, traces, crash dumps, or CI output.

**Encryption does not replace authorization.** If a service is allowed to decrypt data and returns plaintext to the wrong tenant user, the architecture is still broken. Key management must align with workload identity, data flows, and effective permissions.

## 19. Logging, monitoring, incident response, and resilience

A secure architecture must be able to **detect, investigate, and recover**, not just prevent.

### Observability questions to answer

- Which events need auditing: logins, permission changes, data exports, admin actions, key usage, policy changes?
- Is there correlation across users, requests, jobs, resources, and services?
- Can logs be altered or deleted by the same identity capable of causing an incident?
- Is unnecessary sensitive data present in logs/traces?
- Are alerts raised when collectors go silent, ingestion lags, or critical sources drop?
- Who can read, export, delete, and alter retention?

### Resilience/recovery

- Are backups sufficiently independent from production to limit blast radius?
- Are restores, integrity, and key accessibility tested?
- Are RTO/RPO derived from business impact and tested?
- Are circuit breakers, rate limits, queue backpressure, and graceful degradation in place?
- What fail-secure behavior occurs when IdP, KMS, DNS, or vendors fail?
- Do runbooks have owners, execution authority, rollback steps, and evidence?

**A system that fails closed improperly can still cause an availability incident.** Reviews must balance confidentiality, integrity, and availability while documenting trade-offs and recovery mechanisms.

## 20. Security requirements and control mapping

Every significant risk must be translated into a **testable security requirement**.

| Risk scenario | Security requirement | Architectural control | Verification |
| --- | --- | --- | --- |
| User A accesses invoice B. | Every read/export operation must verify permissions on the object and tenant. | Tenant-scoped service/repository, authorization policy. | Cross-tenant negative tests across API/worker/download. |
| Worker is compromised. | The workload only has permissions required for its task and scoped data. | Workload identity, scoped IAM, isolated queues. | Effective permission review, denied operations. |
| Token from wrong IdP is accepted. | Only valid issuers/clients/responses may establish a session. | Federation trust registry and OIDC/SAML validation. | Wrong issuer/audience/state/replay tests. |
| Export file is broadly shared. | Downloads must be authorized and time-bounded. | Private storage, scoped download mechanism, lifecycle. | Anonymous/wrong-tenant/expired-link tests. |
| Key admin reads unnecessary data. | Key policy and data access are separated by duty. | KMS IAM, SoD, approval/JIT. | Effective grants and negative decrypt tests. |
| CI is compromised. | Build/deploy identities have no privileges beyond their role. | Runner isolation, artifact verification, scoped credentials. | Pipeline permission tests, provenance verification. |
| Logging is disabled during an incident. | Critical security event sources are monitored and protected. | Central audit, immutable controls where appropriate, health alerts. | Disable-source simulation, alert and access review. |

### Requirements must be measurable

Avoid statements like “the system must be secure.” State clearly:

- **Actor:** who performs the action.
- **Action:** what is done.
- **Resource/scope:** on which asset or tenant.
- **Condition:** timing, state, or context.
- **Expected result:** allow/deny, audit, timeout, or recovery behavior.
- **Evidence:** which test, config, or log supports the conclusion.

## 21. Architecture Decision Records (ADR) and security trade-offs

An ADR documents an **architectural decision**, options considered, rationale, consequences, and status. It helps future reviewers understand why a control was chosen and which risks were accepted.

### Recommended ADR structure

1. **Title/ID/status/date/owners.**
2. **Context:** business need, constraints, assets, trust assumptions.
3. **Decision drivers:** security objectives, scale, availability, cost, privacy, compliance.
4. **Options considered:** practical alternatives and trade-offs.
5. **Decision:** what was chosen, scope of applicability, and conditions.
6. **Security implications:** threats mitigated, residual risks, dependencies.
7. **Controls/verification:** requirements, tests, evidence, owner.
8. **Reassessment triggers:** changes that require revisiting the decision.

### Example: tenant isolation model

| Option | Pros | Trade-offs/risks |
| --- | --- | --- |
| Shared DB/shared schema | Simple operations, low cost. | Relies on query scoping, caching, service identities; wide blast radius. |
| Separate schema | Better logical separation within one DB. | Complex migration management, grants, schema routing. |
| Database per tenant | Clearer data boundaries. | Managing/backing up/monitoring many resources; complex cross-tenant operations. |
| Account/project per tenant | Can strengthen isolation at the control plane. | Cost, scale, central administration, and cross-account trust. |

**Do not choose an option just because it sounds secure.** The ADR must record the corresponding requirements and checks; if a shared DB is chosen, evidence of query scoping, policy, tests, and monitoring is mandatory.

## 22. End-to-end review workflow

~~~mermaid
flowchart TD
    A["Request + business context + change scope"] --> B["Collect architecture views and assets"]
    B --> C["Validate data flows and trust boundaries"]
    C --> D["Threat model and risk assessment"]
    D --> E["Map security requirements and controls"]
    E --> F["Review design alternatives and ADRs"]
    F --> G["Define tests, evidence and owners"]
    G --> H{"Critical risks resolved or accepted?"}
    H -- "No" --> I["Redesign / mitigation / escalation"]
    I --> D
    H -- "Yes with evidence" --> J["Record decision, scope and expiry"]
    J --> K["Implementation verification / release gate"]
    K --> L["Monitor drift, incidents and reassessment triggers"]
~~~

### Step 1 — Define objectives, scope, and reviewers

Specify the system, version, environment, data classification, changes, and out-of-scope items. Assign **architect, service owner, data owner, security/control owner, assurance reviewer, and risk owner** as needed. Reviewers must have independence commensurate with risk.

### Step 2 — Collect and verify views

Reconcile context, component, deployment, data flow, identity, cloud, supply chain, and operations views. Record dates/versions and sources; identify contradictions between diagrams, IaC, and current state.

### Step 3 — Threat model and risk assessment

Identify assets, actors, attack paths, abuse cases, impact, likelihood, existing controls, and assumptions. Prioritize risks involving sensitive data, high privilege, tenant boundaries, internet exposure, and recovery.

### Step 4 — Evaluate controls and design choices

Check whether controls provide **prevent, detect, respond, and recover** capabilities as required. Compare alternatives and document trade-offs in ADRs. Do not force every system into a single architectural template.

### Step 5 — Define verification plan

For each requirement, record test method, expected/observed outcomes, environment, data set, owner, timing, and evidence repository. Include positive, negative, and failure-mode tests.

### Step 6 — Record findings and decisions

Each finding must include a description, evidence, risk, affected scope, recommendation, owner, due date, and retest criteria. If an exception is accepted, it needs proper authority, scope, expiry, compensating controls, and triggers.

### Step 7 — Verify implementation pre/post-release

Reconcile architecture/ADRs against code, IaC, cloud config, runtime identities, tests, and monitoring. Major changes after a review can invalidate the review conclusion.

### Step 8 — Continuous monitoring

Monitor drift, dependencies, incidents, key/identity changes, and findings; trigger re-review when conditions change.

## 23. Risk analysis and prioritization

Do not score risk merely by counting findings. Determine **impact, likelihood, exploitability, exposure, data sensitivity, blast radius, and control strength** according to the organization’s methodology.

### Illustrative rubric

| Factor | Low | High |
| --- | --- | --- |
| **Data sensitivity** | Public data, minimal consequence if exposed. | Sensitive personal data, trade secrets, keys. |
| **Exposure** | Restricted internal path, clear identity. | Public endpoints, partners, or multiple trust boundaries. |
| **Privilege/blast radius** | Narrow permissions, single resource. | Admin, cross-tenant, shared service, or control plane. |
| **Exploitability** | Requires hard-to-meet preconditions. | Simple, repeatable, or automatable path. |
| **Impact** | Minor impact and easy recovery. | Large disclosure, fraud, severe disruption, or many affected people. |
| **Existing controls** | Independent controls with tests/evidence. | Missing, easily bypassed, or unverified controls. |

A likelihood × impact matrix may be used, provided **level definitions, data sources, and decision makers** are recorded. Do not invent pseudo-precise numerical scores without methodology or evidence.

### Current risk and target risk

- **Current/inherent risk:** risk prior to controls or under a defined baseline state.
- **Current residual risk:** remaining risk with controls actually operating.
- **Target residual risk:** expected level after mitigation and verification.

Do not count an unimplemented control as already reducing current residual risk. A remediation plan may lower **target risk**, not the immediate state at review time.

## 24. Design effectiveness and operating effectiveness

### Design effectiveness

Architecture review primarily evaluates:

- Do requirements cover threats and obligations in scope?
- Are controls placed at the right boundaries and decision points?
- Do they reduce privilege, isolate blast radius, and avoid single points of failure?
- Do failure modes fail securely and provide a recovery path?
- Can controls be tested, monitored, and audited?
- Do assumptions/dependencies have owners and verification?

### Operating effectiveness

To conclude controls actually operate, implementation/operational evidence is required:

- Effective IAM/network/storage policies in the evaluated release and environment.
- Negative/positive tests across API, worker, export, and admin paths.
- Log/alert health and response actions.
- Change records, drift history, key rotation, access reviews.
- Backup/restore drills, incident exercises, and retests.
- Exceptions, findings, and remediation during the period.

**A PASS architecture review does not prove production is deployed correctly.** Conversely, a single passing test does not prove the overall design has no other attack paths.

## 25. Evidence strategy: Claim – Argument – Evidence

### Illustrative claim

“The Invoice SaaS release 3.2 production architecture supports tenant data isolation, limits service/workload privileges, and protects export flows within scope according to approved security requirements.”

### Argument

1. Context/data flow and deployment views identify all critical read/write/export paths.
2. The threat model addresses cross-tenant, privilege escalation, and data disclosure scenarios.
3. Architecture requirements map to API, worker, DB, broker, and storage controls.
4. IaC/config/code reviews confirm controls are implemented as designed.
5. Positive/negative tests, runtime policies, and logs demonstrate controls operate within scope.
6. Findings, assumptions, and limitations are remediated or accepted by proper authority.

### Evidence

- Versioned diagrams, data flow register, and architecture inventory.
- Threat model, risk register, security requirements, and ADRs.
- IAM/KMS/network/storage policy snapshots with source and timestamp.
- Code/config reviews, CI results, integration/security tests.
- Production verification, logs/alerts, and recovery drills.
- Findings, tickets, retest reports, and risk acceptance records.

### Matrix: requirement → control → test → evidence

| Requirement | Architectural control | Verification | Evidence |
| --- | --- | --- | --- |
| **SAR-01 Tenant isolation** | Tenant-scoped data access, object authorization. | Cross-tenant API/worker/export negative tests. | Test reports, effective policies, query/config review. |
| **SAR-02 Identity trust** | Trusted IdP registry, service identity, and token validation. | Wrong issuer/audience, forged principal, revoked identity. | Auth config, test output, identity logs. |
| **SAR-03 Least privilege** | Scoped workload roles, SoD, JIT/PAM. | Effective permission and denied-action tests. | IAM policies, role reviews, KMS audit. |
| **SAR-04 Data protection** | TLS, storage encryption, key lifecycle, minimization. | TLS/config scan, decrypt/authorization, field tests. | KMS/storage config, data samples, test artifacts. |
| **SAR-05 Secure operations** | Central audit, alerts, incident runbooks. | Disable-source/alert simulation and incident exercise. | Alert records, log health, runbook execution. |
| **SAR-06 Recovery** | Backup isolation, key dependencies, DR design. | Restore drill and RTO/RPO measurement. | Restore logs, data reconciliation, exercise report. |
| **SAR-07 Supply chain** | Signed artifacts, protected CI/CD, and dependency governance. | Pipeline permissions, artifact verification, provenance. | SBOM, signatures, CI policy, deployment records. |
| **SAR-08 Change assurance** | Architecture gates and drift detection. | Add consumer/permission test, config drift simulation. | ADRs, review approvals, CI gates, drift alerts. |

### Evidence can refute the design

If the diagram says storage is private but runtime policy allows public access, that is contradicting evidence. If an ADR mandates mTLS but an internal hop uses plaintext, record a finding. **Never ignore contradicting evidence** or treat design documents as final truth.

## 26. Review findings and remediation handling

A finding must be clear enough for an owner to reproduce and an assessor to retest.

### Finding structure

| Field | Contents |
| --- | --- |
| **Finding ID/title** | Unique identifier and specific description. |
| **Affected scope** | Service, version, tenant, environment, component/flow. |
| **Observed evidence** | Actual config/test/log/diagram, source, and timestamp. |
| **Expected requirement** | Control/requirement/ADR the design fails to satisfy. |
| **Threat and impact** | Attack path and potential consequences. |
| **Severity/risk rationale** | Evaluation method, assumptions, and owner. |
| **Recommendation** | Specific, verifiable design/control change. |
| **Owner/due date** | Accountable person and deadline. |
| **Compensating control/exception** | Temporary measure, approval, scope, and expiry if applicable. |
| **Retest criteria/evidence** | Expected result, method, and closure evidence. |

### Example finding

**SAR-F-07 — Export Worker lacks tenant binding when querying data**

- **Observed:** the job message carries the tenant ID from the payload; the worker uses a service identity with read access to all tenants; no job ownership check is visible before querying.
- **Threat:** an attacker can forge or alter tenant context and cause the worker to export another tenant’s data.
- **Requirement:** the worker must process only jobs bound to a verified principal/tenant and an approved resource scope.
- **Recommendation:** create a server-side job record, bind actor/tenant, restrict worker permissions, and verify authorization on download.
- **Retest:** forged tenant/job, cross-tenant data, retry, and download tests must be denied; effective access policies must match.

### Closing a finding

A ticket marked Done is insufficient. The assessor must review **the actual change, release, expected/observed test results, population, and scope**. If mitigation reduces only part of the risk, the finding may move to Partial or authorized residual risk acceptance rather than closing PASS.

## 27. Architecture review in a multi-tenant SaaS environment: full example

### Context

Invoice SaaS has:

- Browser/mobile clients and customer IdPs.
- A public API gateway and microservices.
- A shared relational database with `tenant_id`.
- A message broker, background workers, and export object storage.
- An analytics warehouse, email vendor, and centralized logs.
- KMS, CI/CD, and a cloud control plane.

**Security objectives:**

1. Tenant A cannot read, modify, or export tenant B’s data.
2. Users and services hold only necessary permissions.
3. Data flows to analytics/vendors have controlled purpose, fields, and recipients.
4. Secrets, keys, networks, and artifacts are protected.
5. Critical events can be detected/investigated; data can be recovered.

### Findings from the architecture review

| ID | Observation | Risk | Required requirement/control |
| --- | --- | --- | --- |
| **F-01** | API checks role but query does not bind tenant. | Cross-tenant access. | Object-level authz and tenant-scoped queries/tests. |
| **F-02** | Worker service account reads all tenants. | Blast radius if worker is compromised. | Scoped IAM, trusted job context, and isolation. |
| **F-03** | Download URL is long-lived and unbound to principal. | File disclosure if link is shared. | Scoped/short-lived access and reauthorization. |
| **F-04** | Analytics event serializes entire entity. | Personal data beyond purpose. | DTO allowlist, schema contract, and data owner review. |
| **F-05** | CI runner holds broad production credentials. | Supply-chain compromise. | Runner isolation, short-lived credentials, and deploy approvals. |
| **F-06** | KMS key policy shared with support role. | Key misuse and unauthorized decryption. | Least privilege, SoD, negative decrypt tests. |
| **F-07** | Log collector has no health alert. | Loss of detection and evidence. | Source health, ingestion lag, and tamper controls. |
| **F-08** | Backup has never been restored using old key versions. | Unable to recover after an incident. | Key dependency inventory and DR restore tests. |

### Assessment after redesign

- API and worker use trusted tenant context; queries and storage permissions are tested independently.
- Worker identity only has permissions for required job/data scope.
- File downloads enforce authorization, expiration, and auditing.
- Analytics events use allowlisted fields and a consumer inventory.
- CI/CD credentials are short-lived and narrowly scoped, with artifact verification.
- KMS roles are separated by purpose; support has no Decrypt permission outside assigned duties.
- Logging has health monitoring and restricted read access.
- DR restore drills prove key dependencies and data integrity.

**Review conclusion** may only be upgraded after controls are implemented and evidence meets criteria. If a new diagram is approved without runtime tests yet, the status must clearly state **Design reviewed / Implementation verification pending**.

## 28. Architecture testing and verification matrix

| Test ID | Scenario | Result to prove |
| --- | --- | --- |
| **SAR-T01** | User in tenant A reads tenant B object via API. | Denied; no data leakage via body, error, or logs. |
| **SAR-T02** | User A sends tenant B in header/body. | Server preserves tenant context from verified principal. |
| **SAR-T03** | Worker receives tampered or replayed job payload. | No wrong-tenant processing; proper idempotency and audit. |
| **SAR-T04** | A’s download link is used by user B. | Denied or re-verified per policy. |
| **SAR-T05** | Service identity calls KMS/database out of scope. | Denied with audit/alert per control. |
| **SAR-T06** | Token has wrong issuer/audience or is revoked. | No session created / no action executed. |
| **SAR-T07** | API rate/size abuse exhausts resources. | Rate limits/backpressure operate as required. |
| **SAR-T08** | Internal service calls endpoint without authorization. | Denied; private network does not bypass identity. |
| **SAR-T09** | Egress to unapproved vendor/host. | Network/policy blocks or alerts per design. |
| **SAR-T10** | Pod attempts to read secret from another namespace. | RBAC/workload boundary denies. |
| **SAR-T11** | CI runner attempts to fetch production secret outside pipeline. | No permission or gated by approved control. |
| **SAR-T12** | Artifact has invalid signature/provenance. | Deployment gate rejects. |
| **SAR-T13** | Public storage policy changed outside IaC. | Drift detection detects and remediates. |
| **SAR-T14** | Audit collector is shut down. | Health alert detects source loss. |
| **SAR-T15** | KMS/IdP/DNS timeout. | Failure behavior does not open permissions or skip validation. |
| **SAR-T16** | Backup restore in DR environment. | Data and keys recovered within RTO/RPO. |
| **SAR-T17** | Schema adds a sensitive field. | Privacy/security review and contract tests triggered. |
| **SAR-T18** | Admin modifies own role and self-approves. | SoD/approval policy blocks or escalates. |
| **SAR-T19** | Dependency with critical CVE introduced into build. | Dependency gate/triage triggers per policy. |
| **SAR-T20** | Threat assumption changes after vendor/region migration. | Review trigger initiates reassessment and new evidence. |

Tests must run in authorized environments and scopes, using synthetic data whenever possible. Do not perform destructive tests, cross-tenant access on real data, or disable production controls without authorization and impact-control plans.

## 29. Architecture review scorecard and conclusion

A scorecard aids synthesis but does not replace analysis. It can evaluate across dimensions:

| Dimension | Question | Result to record |
| --- | --- | --- |
| **Scope/completeness** | Are inventory, views, actors, and flows complete? | Covered / Partial / Gap + evidence. |
| **Threat coverage** | Are critical risks identified? | Threat IDs, assumptions, omitted threats. |
| **Requirements** | Are requirements clear, testable, and traceable? | Requirement IDs and gaps. |
| **Control design** | Do controls address threats at the right boundaries? | Design result and dependencies. |
| **Implementation alignment** | Do code/IaC/runtime match ADR/design? | Config/test evidence, drift. |
| **Operational readiness** | Are logging, incident response, backup/DR, and ownership ready? | Runbooks, exercises, owners. |
| **Third-party/supply chain** | Are external dependencies and shared responsibility managed? | Inventory, contracts, attestations, and customer config. |
| **Residual risk** | Does residual risk have an owner and properly authorized decision? | Risk records, expiry, treatments. |

### Possible review outcomes

- **Approved:** mandatory criteria in scope have adequate evidence and no policy blockers remain.
- **Approved with conditions:** specific conditions, owner, deadline, verification method, and risk authority are recorded.
- **Needs redesign:** current architecture cannot satisfy a critical threat or requirement.
- **Pending evidence:** design appears sound, but implementation/verification evidence is insufficient.
- **Rejected:** unacceptable under applicable criteria or obligations.
- **Not assessed:** scope or inputs are insufficient to reach a conclusion.

Never average scores to hide a **critical failure**. For example, if every other dimension is strong but cross-tenant authorization fails, the conclusion must reflect that blocker.

## 30. Architecture governance, ownership, and RACI

| Role | Responsibility |
| --- | --- |
| **Solution/system architect** | Maintain views, boundaries, design options, and ADRs. |
| **Security architect** | Define security requirements, threat models, control patterns, and design reviews. |
| **Application/service owner** | Account for implementation, code/config, tests, and operations. |
| **Data owner** | Classification, data flows, purpose, access, and retention. |
| **Platform/cloud/network owner** | Infrastructure, IAM, networking, KMS, logging, containers, and recovery controls. |
| **Product/business owner** | Objectives, trade-offs, users, impact, and business change approval. |
| **Security assurance/independent assessor** | Verify evidence, design/operating effectiveness, and findings. |
| **Risk owner** | Decide residual risk/exceptions within authority. |
| **Privacy/legal/compliance** | Identify obligations and boundaries of applicable requirements. |
| **Change/release owner** | Ensure review conditions, approvals, deployment, and retests. |

### Illustrative RACI

**R** = Responsible; **A** = Accountable; **C** = Consulted; **I** = Informed.

| Activity | Solution architect | Security architect | Service owner | Assurance | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Build architecture views/ADRs | **A/R** | C | R | I | I |
| Threat model/security requirements | C | **A/R** | R | C | I |
| Implement controls and tests | C | C | **A/R** | C | I |
| Independent assessment/evidence | C | C | C | **A/R** | I |
| Accept residual risk | C | C | C | C | **A/R** |

One person may hold multiple roles in smaller organizations, but **conflicts of interest and independence** must be evaluated. Someone who designed or implemented a control is not necessarily an independent reviewer for high-risk claims.

## 31. Continuous Security Architecture Assurance

Architecture evolves through code, IaC, cloud configuration, vendors, identities, and data flows. A one-time review at project kickoff is insufficient for a growing system.

### Triggers to monitor

- New service, API, topic, consumer, storage, or trust boundary.
- Changes to permissions, roles, service accounts, IdP, token flows, or admin paths.
- New data type, tenant, vendor, region, or AI/analytics use.
- Changes to KMS, keys, certificates, TLS policy, or cryptographic libraries.
- Changes to cloud accounts, VPCs, clusters, deployment pipelines, or runtime.
- Critical dependency, vulnerability, or supply-chain incident.
- Changes to RTO/RPO, backup/DR topology, or logging/monitoring.
- Incident, audit finding, pen-test finding, or control failure.

### Architecture fitness functions

Certain architectural properties can be checked automatically:

- No public storage outside an approved list.
- Workload identities cannot use wildcard admin policies.
- Public endpoints enforce authentication and rate limits per baseline.
- Service-to-service flows use required identity and transport controls.
- Databases, backups, and storage match baseline encryption settings.
- Container images carry provenance/signatures per policy.
- New data flows include owner, classification, and purpose metadata.
- Production deployments reference an ADR/review approval when changes fall in scope.

**Fitness functions do not replace threat reviews.** Automation can detect wildcards in policies, yet miss a narrower permission that creates a business-logic attack path. Combine static checks, human review, and runtime evidence.

### Assurance cycle

~~~mermaid
flowchart TD
    A["Architecture baseline + ADR + risk register"] --> B["Code/IaC/dependency changes"]
    B --> C["Automated fitness checks + human review"]
    C --> D["Deploy and runtime drift detection"]
    D --> E["Tests, telemetry, incidents, restore evidence"]
    E --> F{"Requirements still supported?"}
    F -- "No" --> G["Finding / redesign / remediation"]
    G --> H["Retest and risk decision"]
    H --> A
    F -- "Yes" --> I["Time-scoped assurance record"]
    I --> J["New threat / business / vendor / platform change"]
    J --> A
~~~

## 32. Metrics to track the review program

| Metric | Purpose | Caveat to watch |
| --- | --- | --- |
| **Architecture review coverage** | Share of critical systems/changes reviewed per criteria. | Population and materiality thresholds must be clear. |
| **Threat model freshness** | Threat model stays aligned with current architecture. | File modification date does not prove content accuracy. |
| **Requirement traceability** | Risk → requirement → control → test → evidence. | Paper mapping does not prove implementation. |
| **Critical findings aging** | Duration severe risks remain open. | Ticket age must be paired with impact and owner. |
| **Remediation/retest rate** | Findings fixed and re-verified. | Do not count closed-by-owner as retested. |
| **Architecture drift** | Production changes outside baseline/ADR. | Collectors lacking coverage can miss drift. |
| **Third-party review coverage** | Critical dependencies/vendors assessed. | Vendor attestations have specific scopes/periods. |
| **Security test coverage** | Threat scenarios covered by appropriate tests. | High test count does not guarantee critical threats are covered. |
| **Exception age/expiry** | Temporarily accepted risks still within validity. | Risk acceptance is not a control pass. |
| **Recovery readiness** | Restore/incident exercises meet targets. | A single drill does not represent every failure mode. |

Do not optimize review count or PASS rate by arbitrarily shrinking scope. **Conclusion quality and risk reduction** matter more than the number of signed forms.

## 33. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| “Having WAF, SIEM, and EDR means the architecture is secure.” | Must check trust boundaries, identity, data flows, privileges, and bypass paths. |
| “An approved diagram means production matches it.” | Must reconcile code, IaC, runtime config, and test evidence. |
| “A private subnet is a trusted zone.” | Workloads can be compromised; identity, authorization, and monitoring are still required. |
| “A valid JWT lets the user access any object.” | Authentication and resource/tenant authorization are two distinct decisions. |
| “Since the API checked permissions, the worker does not need to.” | Async workers are separate principals and trust boundaries. |
| “Every tenant must have a separate database to be secure.” | Isolation model must follow threats, requirements, blast radius, and evidence. |
| “The cloud provider handles all security.” | Shared responsibility: IAM, data, workloads, and many controls belong to the customer. |
| “A namespace is a complete security boundary.” | Must examine cluster/control plane, RBAC, networking, nodes, and workload identities. |
| “Encryption solves all data problems.” | Encryption does not replace object authz, purpose, logging, key lifecycle, and recovery. |
| “A passing pen test means architecture review passes.” | Pen tests are scoped in time and do not verify all requirements or assumptions. |
| “A threat model is a filled-out STRIDE table.” | Requires attack paths, impact, controls, owners, and verification. |
| “A low risk score lets you ignore a critical finding.” | Severity/acceptance criteria and mandatory obligations still apply. |
| “A signed ADR means the risk is mitigated.” | An ADR records a decision; controls and evidence still must be built and tested. |
| “One security product can replace multiple layers.” | Must define control objectives and common-mode dependencies. |
| “No alerts means no incidents.” | Log sources, detectors, retention, or health monitoring may be missing. |
| “Green backup jobs prove DR readiness.” | Requires restore tests, key dependencies, integrity, and RTO/RPO checks. |
| “Accepting an exception means the control passes.” | An exception is a residual risk decision with scope, owner, and expiry. |

## 34. Checklist for a Security Architecture Review

1. **Scope/context:** are the system, release, environment, business purpose, and exclusions clear?
2. **Assets/data:** are data classifications, owners, crown jewels, secrets, keys, and dependencies inventoried?
3. **Architecture views:** context, components, deployment, network, identity, data flows, operations, and supply chain?
4. **Trust boundaries:** are public/internal, tenant, cloud account, vendor, CI/CD, and admin boundaries identified?
5. **Threat model:** actors, attacker capabilities, attack paths, STRIDE/abuse cases, and impact?
6. **Requirements:** specific, testable, owned, and traced to risks/standards?
7. **Identity:** IdP/federation, MFA, service identities, least privilege, PAM/JIT, and lifecycle?
8. **Authorization:** object/tenant scope, async jobs, exports, admin, direct grants, and caching?
9. **Data/privacy:** purpose, minimization, encryption, retention, deletion, recipients, and backups?
10. **Network/API:** ingress/egress, TLS/mTLS, internal calls, webhooks, rate limits, and failure modes?
11. **Cloud/container:** account hierarchy, IAM, KMS, Kubernetes RBAC/network, images, and runtime?
12. **Supply chain:** source, CI runners, dependencies, artifact provenance/signing, and deploy permissions?
13. **Operations:** logs, alerts, incident response, patching, backup/DR, RTO/RPO?
14. **Third parties:** scope, contracts, shared responsibility, downstream processors, and evidence?
15. **Verification:** positive/negative/failure tests, environment, data, expected/observed, and retests?
16. **Governance:** ADRs, owners, findings, exceptions, residual risk, and expiry?
17. **Continuous assurance:** drift/change triggers, fitness functions, monitoring, and reassessment?

## 35. Scenario exercises and solution guidance

### Exercise A — Well-protected API, overprivileged worker

The API verifies that the user has permission to export invoices within a tenant. The worker uses a service account that reads all tenants and trusts `tenant_id` in the queue payload.

**Guidance:** Draw the data flow and trust boundary API→queue→worker. Threat scenarios are tampering/replay and confused deputy. Create a server-side job record bound to actor/tenant, restrict IAM, verify job scope in the worker and authorization at download; test forged tenants, retries, cross-tenant access, and effective permissions.

### Exercise B — Every service inside the VPC is trusted

An internal service does not authenticate callers because it is reachable only from a private subnet. A compromised test workload can call an admin endpoint.

**Guidance:** Private networking does not replace identity and authorization. Add workload identity, action/resource authorization, egress/network restrictions, auditing, and unauthorized-caller tests; evaluate the blast radius of a compromised workload.

### Exercise C — Cloud scanner reports all buckets encrypted

All 100 buckets are encrypted, yet export URLs are publicly accessible and vendor buckets are uninventoried.

**Guidance:** The claim of at-rest encryption may hold for the population of 100 buckets, but the claim of protecting data flows does not. Expand scope to exports, downloads, and vendors; test effective access, retention, transport, and shared responsibility.

### Exercise D — Stale diagram after adding analytics

The threat model omits a new warehouse receiving events with emails and addresses. The dev team claims the change only affects reporting.

**Guidance:** This is a new data flow and recipient, potentially changing classification, purpose, privacy risk, and access. Trigger reassessment, field allowlisting, consumer IAM, retention, deletion, and destination evidence.

### Exercise E — CI runner holds production admin rights

The build/test pipeline uses the same credential to deploy and read production secrets. A malicious dependency can execute scripts during build.

**Guidance:** Review supply-chain trust boundaries and attacker paths. Separate build/deploy identities, use ephemeral runners, restrict egress, issue short-lived credentials, enforce artifact signing/provenance, and require approvals; test effective permissions and pipeline compromise scenarios.

### Exercise F — Namespace treated as absolute isolation

Tenant workloads run in separate namespaces but share nodes, cluster-admin access, storage classes, and unrestricted networking.

**Guidance:** A namespace is only one logical boundary layer. Evaluate nodes, cluster/control plane, RBAC, NetworkPolicy, service accounts, volume access, and blast radius; adopt stronger isolation if threats/contracts require it and verify it.

### Exercise G — Approved ADR without tests

An ADR requires all downloads to be authorized and links to expire quickly. A new release deploys the feature without tests for old links or links shared across tenants.

**Guidance:** Status is design reviewed / implementation verification pending. Test expired links, wrong principals, wrong tenants, CDN/caching, and auditing before concluding operating effectiveness.

### Exercise H — SIEM shows zero events because the collector stopped

A dashboard reports zero failed admin actions this week, but Kubernetes audit log ingestion stopped three days ago.

**Guidance:** Observing no events does not mean no actions occurred. Add health monitoring, ingestion-lag alerts, record an evidence gap, and re-evaluate claims during the logging outage window.

### Exercise I — Encrypted backup that cannot be restored

Snapshots are encrypted, but an old key version was retired and the DR account lacks access under the runbook.

**Guidance:** An architecture protecting confidentiality can break availability/recovery. Maintain a key dependency inventory, recovery permissions, restore drills, and RTO/RPO checks; manage rotation/retention with backups in mind.

### Exercise J — High average security score

A scorecard passes 9 of 10 dimensions, but tenant isolation fails critically. The team proposes approving at a 90% average.

**Guidance:** Do not use averages to mask a critical failure. If tenant isolation is mandatory, the review must be Needs redesign / Not approved per policy until remediation and retesting succeed or valid authority approves a formal decision.

## Conclusion

**Security Architecture Review** is the systematic evaluation of whether an architecture protects the right assets, boundaries, data flows, and security objectives against identified threat scenarios. A review must combine **context, component, deployment, identity, data flow, cloud, supply chain, and operations views**; convert risks into testable requirements; assess controls, trade-offs, ADRs, and failure modes; and connect everything to tests, evidence, findings, remediation, and residual risk. In **SECURITY_SECURITY_ASSURANCE**, a credible conclusion requires explicit **scope, version, period, population, and limitations**, while reconciling design against implementation and runtime. A reviewed architecture does not mean production is automatically secure: controls must be verified and re-evaluated whenever services, data, identities, vendors, or environments change.
