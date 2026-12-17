# Trust Does Not Increase Just Because Services Share an Organization

When two systems are developed by the same organization, share a domain name, run on the same internal network, or use the same cloud platform, engineering teams often tend to view them as "trustworthy." This leads to dangerous decisions: skipping identity checks between microservices, letting every workload in a cluster call admin APIs, sharing one service account across teams, or forwarding user permissions without scoping.

**Trust does not increase just because services share an organization** means that common ownership or governance **does not automatically produce** evidence that a principal, component, message, or piece of data is eligible to be trusted for a specific action. Trust must be established through **identity verification, provenance proof, permission checks, purpose, context, current state, and resource scope**. In distributed systems, controls must hold across every boundary that can be affected.

This lesson belongs to the **Secure distributed composition** chapter of the **Security Design – Secure Design Principles** module. When combining multiple services, teams, cloud accounts, deployment environments, and partners, you must apply **least privilege**, **secure defaults**, **defense in depth**, **fail-safe error handling**, identify **trust boundaries**, and **reduce attack surface** before deployment.

> Sharing an organization is ownership information, not a credential; sharing a network is connectivity location information, not an authorization decision; sharing a cluster does not prove a workload may access every tenant, every dataset, or every API.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why ownership, internal environments, domains, network zones, or cloud accounts do not automatically determine trust levels.
2. Distinguish **identity**, **authentication**, **authorization**, **attestation**, **delegation**, **purpose**, **scope**, and **trust boundary**.
3. Analyze cross-service call paths and identify points requiring re-verification of identity, permissions, and context.
4. Design **least-privilege** policies for workloads, humans, and data flows even within the same organization.
5. Prevent classic flaws such as **lateral movement**, **confused deputy**, header spoofing, wrong-audience token forwarding, and cross-tenant data exposure.
6. Design mechanisms to propagate identity, authorization, and data with trusted provenance across gateways, APIs, queues, workers, and storage.
7. Build a pragmatic Zero Trust model: verify explicitly, bound permissions, and assume breach of components.
8. Test trust boundaries with negative cases, fault injection, and policy-as-code.
9. Design auditing, monitoring, revocation, and incident response when an internal service is compromised.
10. Evaluate distributed architectures and articulate the boundaries of what has actually been proven.

**Running example:** An online learning platform operated by one company has a Learning API, Billing Service, Identity Service, Analytics Worker, and Admin Support Portal. The services reside in the same Kubernetes system, yet belong to different operating teams and handle data of different sensitivity levels. The question is: does belonging to the same company and cluster suffice to let Analytics Worker read billing data or let Support Portal access all tenants' information?

The answer is **no**, unless specific policies, identities, and authorization conditions satisfy that exact action.

## 2. Trust Is Not a Global Label

A system does not simply split into "trusted inside" and "untrusted outside." Trust is typically a **conditional relationship between a subject and an action on a resource within a context**.

A conceptual model:

\[
\operatorname{Permit}(s,a,r,c) =
\operatorname{Authenticated}(s,c)
\land \operatorname{Authorized}(s,a,r,c)
\land \operatorname{ConstraintsSatisfied}(s,a,r,c)
\]

Where:

- \(s\): verified principal or workload.
- \(a\): intended action, such as reading a report or updating permissions.
- \(r\): specific resource, including tenant and data classification.
- \(c\): context such as environment, channel, policy version, delegation, time, and session state.

This expression is a mental model; real systems may use policy engines or more complex evaluation models. What matters is that **no `"same_company=true"` parameter can substitute for the remaining conditions**.

### 2.1. Evidence Commonly Over-Interpreted

| Known fact | Can be inferred | Cannot be inferred |
|---|---|---|
| Two services belong to the same company | Shared owner/governance relationship | Service A may read all of Service B's data |
| Same VLAN/VPC | Network path exists within a segment | Request is valid or caller is uncompromised |
| Same Kubernetes cluster | Shared orchestration platform | Every namespace/pod is equally trustworthy |
| Same cloud account | Certain shared cloud management layer | Every role/principal has the same authorization level |
| Same email domain | Possible relationship with an identity domain | Sender currently has permission for a specific resource |
| Same service provider | Using a common vendor | Two tenants have permission to see each other's data |
| TLS/mTLS present | Channel is protected; peer may be authenticated | Peer is allowed to perform every action |
| Valid JWT present | Token meets the verified validation checks | Token works for every API/audience/scope |
| Running through a service mesh | Some network/identity controls may exist | Business authorization is automatically correct |
| API returns HTTP 200 | Request was processed per endpoint semantics | Action complies with policy or data was not leaked |

### 2.2. Trust Is Scoped and Mutable

A principal may be allowed to read course progress in tenant A without viewing payment details; a workload may send aggregated statistics to the analytics warehouse without receiving raw tokens; a support agent may assist a customer for 30 minutes without arbitrary data export permissions.

Trust changes when roles are revoked, tokens expire, configs change, principals are flagged as anomalous, or purpose no longer applies. Therefore, **granting permission once does not mean trusting forever**.

## 3. Distinguishing Foundational Concepts

| Term | Question | Example |
|---|---|---|
| **Identity / principal** | Which subject is requesting? | user_17, workload/analytics-worker |
| **Authentication (AuthN)** | How is identity proven? | Verified session, mTLS workload ID |
| **Authorization (AuthZ)** | What may the subject do on which resource? | Read tenant A's report |
| **Attestation** | What evidence exists about the running software/environment? | Workload issued identity from a valid deployment |
| **Trust boundary** | Where do data/control cross assurance levels? | API gateway → worker |
| **Delegation** | Who may act on whose behalf and within what limits? | Support agent accesses per approval |
| **Initiator** | Who initiated the chain of actions? | User clicking Export |
| **Executor** | Which component performs the work? | Report worker |
| **Subject** | Who is affected? | Student whose data is in the report |
| **Audience** | Which API is the token intended for? | learning-api, not billing-api |
| **Scope/permission** | Scope of action or resource? | report:read on tenant_42 |
| **Purpose** | For what purpose is the data used? | Learning reports, not marketing |
| **Provenance** | Where did the data originate/traverse? | Producer with verified identity |

**Valid AuthN does not prove valid AuthZ.** A workload authenticated as Analytics Worker may still lack permission to download invoices. **Valid attestation does not grant business permissions.** A validly signed image is not allowed to access every tenant just because it is a company image.

## 4. Why Can Internal Components Still Pose Risks?

A company can own 100% of its source code and still have many failure paths:

1. A service is exploited via inputs or dependencies.
2. An employee account or service credential is compromised.
3. A build pipeline or vendor package is tampered with.
4. An IAM policy is broadened during an incident and never revoked.
5. A team deploys new code onto shared infrastructure without checking contracts.
6. A service performs its intended function but uses data beyond its authorized purpose.
7. A shared cache, queue, or object storage accidentally leaks data across tenants.
8. A component forwards a valid token with the wrong audience to another API.
9. An old job runs after the initiating permission has been revoked.
10. Support accounts have "view all customers" permissions simply for being internal.

These scenarios do not require assuming malicious employees. **Misconfiguration, inherited permissions, organizational changes, and automation** are enough to cause incidents. Thus, good architecture relies not on trusting a team or code author, but on verifiable controls.

### 4.1. Blast Radius and Lateral Movement

If Analytics Worker is compromised while only capable of reading aggregated figures for allowed tenants, impact is contained. If the worker shares credentials with Identity Service or can access admin DBs, an attacker can move from this component to other resources (**lateral movement**).

Principle: **never turn a compromise at point A into default control over B, C, D**. Every boundary needs appropriate verification and restriction mechanisms.

## 5. Drawing Trust Boundaries Instead of Company Boundaries

A system diagram with a single "Internal Services" box is insufficient. It must depict data paths, authentication methods, policies, and owners.

~~~mermaid
flowchart LR
    U[User] --> G[Gateway]
    G --> L[Learning API]
    L --> D[(Learning DB)]
    L --> Q[(Job Queue)]
    Q --> W[Analytics Worker]
    W --> A[(Analytics Store)]
    S[Support Portal] --> L
    S --> I[Identity Service]
    B[Billing Service] --> P[(Billing DB)]
    W -.not permitted by default.-> P
    L --> E[Audit Collector]
    W --> E
    I --> E
    B --> E
~~~

Grouping nodes under the same company name does not imply automatic permission. For example, the dashed connection from Analytics Worker to Billing DB merely illustrates a **path that must be denied by design**, not a valid flow.

### 5.1. Inspecting Every Edge

For each call A → B, answer:

- **Who is A?** How is A's workload principal proven?
- **Who does B expect?** How does B verify issuer, audience, peer identity, and freshness?
- **What action?** Provision, read, write, delete, or administer?
- **Which target?** Resource ID, tenant ID, data class, environment?
- **Who initiated it?** Human user, job scheduler, or system event?
- **Who authorized it?** Policy engine, business conditions, which grant/delegation?
- **Which inputs are trusted?** Are client-supplied fields re-verified?
- **Can it be replayed?** Command ID, nonce, expiry, idempotency?
- **What if B fails?** Deny, retry, hold, or open permissions?
- **What audit trail proves it?** Audit, transaction, trace, and reconciliation source.

### 5.2. Security Boundaries Do Not Coincide With Network Boundaries

An internal network is a layer for reducing attack surface; it does not replace authorization. Even inside a single namespace, multiple containers, libraries, secrets, and pipelines coexist with different assurance levels. Conversely, an external partner service may be granted narrow, controlled permissions for a specific action.

Trust boundaries should be placed where **information provenance, control authority, or impact scope changes**, not solely at the outermost firewall.

## 6. Zero Trust as a Set of Design Principles

Zero Trust does not mean every component "trusts nobody" in an absolute sense. It means eliminating **implicit trust based solely on network location or governance relationship**, and verifying per request according to context.

Three pillars:

1. **Verify explicitly:** based on trusted identity, resource, action, context, and relevant state.
2. **Use least privilege:** bound permissions, time, data, and network paths.
3. **Assume breach:** isolate components, segment networks, limit blast radius, and enable detection/recovery.

These principles apply to humans, workloads, and automation alike. They do not require every network call to hit a DB every millisecond: you can use identity and policy caches within freshness limits, short-lived tokens, and gateway decisions paired with final enforcement, provided revocation and security bounds are demonstrable.

### 6.1. Avoiding "Zero Trust" Only on Slides

A service mesh that automatically enables mTLS can authenticate connections, yet if policy lets every workload call every endpoint, the blast radius remains huge. Tests must prove **callers are denied when actions exceed scope**, even over a valid mTLS connection.

## 7. Workload-to-Workload Authentication

### 7.1. Workload Identity

Each workload should have a service- or function-specific identity; do not use a shared `"internal-service-secret"` key across the whole organization. Identities can be issued via service identity, mTLS certificates, or short-lived credentials from controlled infrastructure.

Properties to verify:

- Approved issuer and trust root.
- Audience and service identity match the target.
- Lifetime, rotation, and revocation/replacement strategy.
- No plaintext secrets in images/logs.
- Credentials are not broadly reused across environments.
- Least-privilege read/execute rights appropriate to the role.

### 7.2. What Does mTLS Solve and What Doesn't It Solve?

**mTLS** authenticates both ends of a channel and protects traffic in transit. However, an authenticated peer still requires a decision on whether it is authorized to **read invoices**, **grant roles**, or **send exports**. Having verified `workload/analytics-worker` is not a reason to grant access to Billing DB.

### 7.3. Do Not Trust "Internal" Headers

A service must not determine the actor by seeing a header like `X-Internal-User: admin`. If a client or another service can send that header, an attacker can spoof identity. You must authenticate the transport channel, issuer, provenance, and header-stripping/overwriting rules at the gateway; the receiving service must validate context from a permitted source or verified token.

### 7.4. Identity Testing

| Test | Expectation |
|---|---|
| Valid workload calls permitted-scope endpoint | Allowed if AuthZ also passes |
| Another workload in the same cluster calls privileged endpoint | Denied |
| Wrong-audience token | Denied |
| Expired or wrong-issuer token | Denied |
| Client-spoofed admin header | Untrusted |
| Revoked/expired certificate | Connection denied per policy |
| Staging workload calls production | Denied without explicit separate grant |
| Service missing credentials | Fail-safe, do not bypass AuthN |

## 8. Enforcing Authorization Where the Action Takes Effect

A common mistake is checking AuthZ at the API gateway and treating all downstream internal requests as valid. A gateway can authenticate users and block certain conditions, yet the final service still needs **resource-level authorization** and checks on preconditions tied to the real action.

### 8.1. Why AuthZ at Every Boundary Matters

A request flows from UI → Learning API → Analytics Worker → Billing Service. If Learning API is exploited or holds overly broad permissions, Analytics Worker blindly trusting internal requests can turn it into a bypass around initial controls.

Enforce:
- Call permissions at the **service boundary**: may workload A call B's endpoint?
- Business permissions at the **resource boundary**: does the initiator have rights over the tenant/resource/action?
- Data permissions at the **storage boundary**: do DB roles/bucket policies prevent out-of-task scope?
- State conditions at the **time boundary**: are role/session/consent still valid when the worker executes?

### 8.2. Independent Conditions, Defense in Depth

Report export example:

- API verifies the user belongs to `tenant_42` and holds `report.export`.
- Queue only lets authorized producers send `report.export.requested`.
- Worker has its own workload identity and verifies command provenance.
- Worker verifies appropriate permissions/tenant at the execution boundary.
- DB queries or row-level security restrict tenants.
- Object storage only lets the worker write to its assigned scope prefix.
- Download endpoint verifies object permissions and expiration.
- Audit ties together initiator, executor, resource, and outcome.

No single control should be the **sole source of truth** if its failure immediately causes broad data disclosure.

## 9. AuthN Does Not Automatically Propagate into AuthZ Across Hops

Suppose a user holds a valid token for Learning API. The API calls Billing Service to check subscription status. The original token may not have been issued for Billing Service. Forwarding the raw token without checking audience/scope can cause Billing Service to accept the wrong token type or apply user identity to a service-initiated action.

### 9.1. Communication Models

| Model | When to use | Controls needed |
|---|---|---|
| Service-to-service | B performs its own function | Workload AuthN, service AuthZ, data scope |
| On-behalf-of | B acts on a user's request | Delegation bounding actor, audience, scope, TTL |
| Async command | Worker processes after the request | Provenance, command context, recheck, idempotency |
| Scheduled automation | Action with no direct user | Service principal, bounded permissions, job owner |
| Administrator support | Staff operates on behalf of customer | Real actor, delegation, approval, audit |
| Public client | Untrusted app calls API | Verified token, per-resource AuthZ |

### 9.2. A Token Is Not an "All-Access Pass"

A token valid for service A must not be accepted by service B if the audience is wrong. If using token exchange or an equivalent delegation mechanism, the new token needs the target audience, narrower/appropriate permissions, lifetime, and clear provenance. Never reissue a full-privilege token just because a request traversed an internal gateway.

### 9.3. Do Not Self-Escalate Privileges When Forwarding

If a user may only view course status, Learning API must not use a service identity authorized to read billing to export invoices for that user without corresponding business checks. **The executor's permissions must not become the initiator's permissions.** This is the essence of confused deputy risk.

## 10. Confused Deputy Between Internal Teams

A "deputy" has privileges to perform an operation; if a lesser-privileged party directs it to misuse those privileges, the result is a **confused deputy**. This risk does not depend on whether the caller belongs to the same company.

### 10.1. Example

Support Portal has a feature to view account status for support purposes. Billing Service has full access to payment records. The portal sends a `getCustomerRecord` request with a user-entered `customer_id`; Billing Service trusts it because the caller is `"internal-support"` and returns full data without checking ticket/tenant/scope.

The flaw is that the called service **holds broader privileges than the initiator** and lacks contextual constraints on the action.

### 10.2. Control Design

1. Caller workloads must authenticate with individual identities.
2. Actions and resources must be expressed explicitly; avoid omnipotent endpoints.
3. Delegation grants need appropriate scope, subject, lifetime, approval, and purpose.
4. The final service checks the grant, user/tenant, and sensitivity class.
5. Return only necessary data fields; do not dump full records.
6. Audit the actor as the support agent, executor as Billing Service, and subject as the customer.
7. Support revocation and detect out-of-policy actions.
8. Unit/integration test with agents holding valid/invalid grants, outside hours, wrong tenant, and overly broad scope.

### 10.3. Do Not Abuse "Internal Super-Admin" Accounts

A shared service account can seem like a quick integration workaround, yet it obscures workload attribution and expands privileges. If break-glass access is needed, temporary privileges must include conditions, expiration, approval, logging, and an independent review channel; never turn an emergency path into routine processing.

## 11. Boundaries of Internal Queues and Events

Many architectures assume events in an internal queue necessarily come from trusted components. This assumption is dangerous because producers can be compromised, ACLs can be misconfigured, or external import sources can inject messages into queues.

### 11.1. What Must Producers and Consumers Check?

- **Producer authentication:** which service is allowed to create this command type?
- **Message schema/version:** does the data match the contract?
- **Actor provenance:** is the initiator drawn from a security context or a client-supplied field?
- **Scope and tenant:** is the message compatible with the resource's policy?
- **Freshness and replay:** has the command expired, been cancelled, or already processed?
- **Idempotency:** retries do not cause duplicate effects.
- **Worker authorization:** are permissions still valid at execution time?
- **Outcome audit:** accepted, committed, denied, and failed are never conflated.

### 11.2. Event-Driven Does Not Mean Trust-Driven

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Learning API
    participant Q as Queue
    participant W as Analytics Worker
    participant D as Dataset
    U->>A: Request export
    A->>A: Verify user and tenant scope
    A->>Q: Command with trusted correlation
    Q->>W: Deliver command
    W->>W: Verify producer and recheck authorization
    alt Allowed
        W->>D: Read only permitted fields
        W->>W: Record outcome and audit
    else Denied or unknown
        W->>W: Hold/deny and record reason
    end
~~~

**Queue delivery is not authorization evidence.** The mere presence of a command in a queue does not guarantee the command was properly authorized for the resource or that the role remains active.

### 11.3. Safe Handling Pseudocode Example

~~~text
onMessage(job, transportIdentity):
    producer = verifyWorkloadIdentity(transportIdentity)
    if not allowedProducer(producer, job.eventType):
        rejectAndAudit("UNTRUSTED_PRODUCER")
        return

    if not validateSchemaAndVersion(job):
        quarantineAndAlert("INVALID_SCHEMA")
        return

    command = loadTrustedCommandRecord(job.commandId)
    if command is missing or command.isCancelled:
        rejectAndAudit("COMMAND_NOT_ACTIVE")
        return

    if not verifyInitiatorAndTenantScope(command):
        rejectAndAudit("SCOPE_MISMATCH")
        return

    if not evaluateCurrentPermission(command.actor, command.action, command.resource):
        rejectAndAudit("AUTHORIZATION_DENIED")
        return

    if previouslyCommitted(command.id):
        return previouslyCommittedResult(command.id)

    performBoundedActionWithIdempotency(command)
    recordCommittedOutcomeAndAudit(command)
~~~

This example is a design pattern, not complete production code. Real systems must handle crashes between effect and state persistence, queue retries, transactions/outbox, unique command IDs, and corresponding cleanup.

## 12. Tenants and Internal Data Are Distinct Boundaries

Even within a single product operated by one company, tenant A and tenant B can have independent permissions. A user or operator on team A does not automatically have access to tenant B's data.

### 12.1. Tenant ID Is Input, Not Fact

URL `/tenants/A/report` and message `tenant_id=A` represent what the caller **requests**, not proof that the resource truly belongs to A. Policy must verify that the principal has rights for A, the resource belongs to A, and the operation is permitted.

A service must never trust a tenant ID merely because the caller is a microservice developed by the same organization.

### 12.2. Layered Tenant Isolation

| Layer | Control | Test |
|---|---|---|
| Gateway/API | Actor and resource-level AuthZ | A reading B must deny |
| Worker | Verified command scope | Job A may only process A |
| Database | Tenant row/schema policy | DB identity never returns row B |
| Cache/search | Tenant-scoped keys/indexes | No cross-tenant data returned |
| Object store | Prefix/bucket IAM and download gate | URL A cannot download object B |
| Analytics | Dataset classification and purpose | No out-of-scope cross-joins |
| Audit viewer | Role-based queries and exports | Analyst A cannot view logs of B |

A bug at the application layer should not collapse the entire isolation mechanism.

### 12.3. Data Is Not Permitted Simply for "Internal Use"

HR, billing, learner, health, or customer profile data carry different sensitivities. Access rights must be grounded in **approved purpose, role, need-to-know data, and relevant requirements**, not an employment contract or office network.

## 13. Multiple Teams, Cloud Accounts, and Deployment Environments

### 13.1. Team Ownership Grants No Default Permissions

Team Analytics and Team Billing may report to the same organization yet have distinct responsibilities, data, and permissions. An integration request requires an approved **data contract and authorization contract**. "Just share the whole table for convenience" can open unnecessary access; instead, expose aggregated APIs or minimal data.

### 13.2. Cross-Account and Cross-Project Access

Using separate cloud accounts or projects increases isolation, yet misconfigured policies can still permit overly broad cross-account role assumption. Check both **who is allowed to assume the role** and **what actions the assumed role can perform**, including resource scopes and relevant conditions.

Never treat cloud accounts under the same billing organization as proof of cross-boundary permission.

### 13.3. Staging and Production

Staging credentials must not be usable to access production merely because developers are the same. Policies must bind to environment, issuer, audience, project, and data class. If staging must call production for specific controlled operations, define narrow, audited, data-limited exceptions rather than opening network-wide access.

### 13.4. Shared Infrastructure and Clusters

A shared cluster holds multiple namespaces, yet a namespace is only one isolation layer. Control service accounts, network policies, RBAC, secret access, admission policies, node isolation where appropriate, and storage configuration. Never assume every pod may reach metadata APIs or internal admin endpoints.

## 14. Connecting Affiliates Within a Group or Shared Vendor

A subsidiary, parent company, outsourced unit, or integration partner may share a brand or login system. This does not erase differences in administrative authority, processing purpose, data permissions, and legal obligations.

### 14.1. Contracts and Engineering Must Align

To share data between entities, specify:

- Purpose and dataset being shared.
- Permitted subjects, tenants, and data sources.
- Approved service identities and trust roots.
- Authentication methods, token audiences, scopes, and lifetimes.
- Procedures to grant, review, and revoke permissions.
- Retention, data classification, encryption, and auditing.
- Incident response plan if one party is compromised.
- Conditions for terminating collaboration and deleting/revoking data.

### 14.2. Identity Federation Does Not Equal Permission Federation

A shared IdP can verify that someone holds a valid account, yet the receiving application must still decide **whether that person has rights to this specific resource**. A role named `"Admin"` in system A must not automatically mean `"Admin"` in system B.

Specifically, during federation or token exchange, verify issuer, audience, signature, expiry, key rotation, and subject/role mappings; default to deny for unknown mappings.

## 15. Why Is Trust Not Transitive by Default?

Suppose A trusts B to receive notifications, and B trusts C to query data. It does not follow that **A trusts C** or **C is permitted to represent A**. Permissions must be scoped by function and boundary.

Example:

- Learning API may call Notification Service to send course notices.
- Notification Service may call Email Provider via a send-only credential.
- That does not mean Email Provider may call Learning API to read student progress.
- Nor does it mean Notification Service may use student data for marketing purposes.

### 15.1. Forwarding Data Changes Trust Semantics

When service B receives data from A, B cannot unilaterally authorize C to receive that same data just because C is an "internal system." You must check **purpose, classification, recipient, retention, and policy**. Trust to *receive a message* is not trust to *redistribute data*.

### 15.2. Composition Conditions

The architecture should ask:

1. Is B authorized to receive data from A?
2. For which functions is B permitted to process it?
3. Can B forward results to C?
4. Is C authorized to receive that exact data class?
5. Do time/tenant/purpose limits travel with the data?
6. Would a failure or compromise of B leak A's data to C out of scope?

If these cannot be answered, that trust boundary is under-designed.

## 16. Shared Secrets and Shared Service Accounts

### 16.1. Why Are Shared Secrets Dangerous?

When multiple services share one API key, it becomes hard to tell which service made a request, hard to revoke just one component, and any vulnerability in any service can expose the credential for all. Calling a key `"internal-key"` adds no security simply because few people know it.

### 16.2. Reducing Risk

- Issue workload identities per function; avoid global credentials.
- Use short-lived tokens or managed identities where appropriate.
- Pin audience and permissions to target APIs/resources.
- Ensure rotation and revocation can be performed independently.
- Never leak secrets via logs, traces, errors, or queue payloads.
- Test IAM with requests that **must be denied**.
- Monitor principal behavior rather than merely counting IPs.
- Never issue long-lived tokens for batches simply because they run unattended.

### 16.3. Break-Glass Is a Controlled Exception

Emergencies may require elevated privileges. Yet temporary privileges must include purpose, expiration, approval/post-use review, session controls, and dedicated audit. A routinely used root account is not a safe composition mechanism.

## 17. Security Policy as a Contract Between Components

An API contract describing only request bodies and responses is insufficient. A **security contract** should specify the preconditions and invariants a service commits to uphold.

### 17.1. Contract Elements

| Item | Content |
|---|---|
| Caller identities | Which workloads are allowed to connect |
| Authentication | Issuer, audience, mTLS/trust root, expiry |
| Authorization | Action, resource, tenant, scope, role, delegation |
| Data handling | Classification, purpose, allowed fields |
| Request contract | Schema, size, version, idempotency |
| Response contract | Field minimization, error semantics |
| Failure behavior | Deny, hold, retry, or degraded mode |
| Revocation | How newly granted/revoked permissions take effect |
| Audit | Actor, executor, policy, outcome, correlation |
| Network | Ingress/egress, dependency allowlist |
| Recovery | How to halt a component and revoke external effects |
| Tests | Positive/negative, abuse, mixed-version, fault injection |

### 17.2. Abbreviated Security Contract Example

~~~yaml
service: analytics-worker
version: v2
workload_identity: workload/analytics-worker
trusted_command_producers:
  - learning-api
allowed_operations:
  - read:learning_progress_aggregate
  - write:analytics_summary
denied_operations:
  - read:billing_raw_record
  - grant:tenant_admin_role
authorization:
  verify_producer: true
  verify_tenant_scope: true
  verify_actor_context: true
  recheck_before_export: true
input:
  event_type: analytics.summary.requested
  schema_versions: [2, 3]
  max_payload_bytes: 16384
data:
  allowed_classifications: [aggregated_learning_metrics]
  prohibited_fields: [raw_token, payment_card, secret]
failure:
  unknown_identity: deny
  unknown_policy: hold_and_alert
  duplicate_command: return_existing_result
audit:
  event_type: analytics.summary.completed
  include_verified_initiator: true
  include_executor: true
~~~

This is a theoretical template, not production syntax for any specific tool. A contract only has value when translated into IAM, network policies, application AuthZ, and tests; a pretty YAML file does not enforce permissions by itself.

## 18. Secure Defaults When Evidence Is Missing

### 18.1. What If Identity or Policy Is Missing?

For security-sensitive operations, if a service cannot verify the caller, resource scope, or policy, it must not allow the action merely because the request came from the internal network. It can **deny/hold** and raise alerts; exact behavior depends on risk level and availability requirements.

### 18.2. Failure Mode Table

| Error | Behavior to test |
|---|---|
| Workload token unverifiable | Deny; do not skip AuthN |
| Policy service unavailable | Deny/hold operations requiring policy; explicit degraded mode |
| Token wrong audience | Deny even if signature is valid |
| Caller missing tenant scope | Never fall back to a default tenant |
| Queue message missing command provenance | Reject/quarantine and audit |
| Role cache exceeds freshness budget | Recheck or hold per policy |
| mTLS peer changes anomalously | Do not auto-trust just for sharing a cluster |
| Service identity revoked | Deny subsequent requests per revocation policy |
| Audit event not durably persisted | Do not falsely report completed; apply outbox/fail-safe |
| Storage policy failure | Never fall back to public-read |
| Break-glass expired | Revoke and block further use |
| Permission revoked while job is pending | Recheck at the point of execution |

### 18.3. Availability Is Not an Excuse to Open Permissions

A "fallback" returning all data when the policy service fails may reduce error rates, yet breaks security invariants. When trading off availability against data protection, design safe degradation: for example, pause sensitive exports while still letting learners take courses that do not require that task.

## 19. Observability and Auditing Across Boundaries

A request spanning multiple services needs traceability without exposing personal data or secrets.

### 19.1. Distinguishing Identities in Audits

| Field | Meaning |
|---|---|
| initiator | Human/job initiating the action chain |
| authenticated_principal | Identity verified at the boundary |
| executor | Workload performing the task |
| delegated_actor | On-behalf-of relationship under a verifiable grant |
| subject/resource | Target affected |
| tenant_scope | Verified data scope |
| authorization | Policy decision, version, and relevant permissions |
| outcome | Requested, denied, committed, failed, or completed |
| correlation | Request/command/trace ID linking services |

### 19.2. Be Careful With Trace Context

Trace IDs help correlate calls, yet are not permission evidence. If a client can choose its own trace ID, using trace ID to authenticate an actor is wrong. Verify provenance and conditions of the security context independently from the observability context.

### 19.3. Monitoring Internal Privilege Abuse

Key signals:

- Workload calling endpoints outside its allowlist.
- Principal using roles deviating from baseline.
- Frequent tokens with wrong audience.
- Unusual spikes in cross-tenant denials.
- Config/IAM policies modified out-of-band.
- Service account using credentials from an unfamiliar environment.
- Silent audit producer or missing-event gaps.
- Sensitive data exported through unapproved paths.
- Keys/secrets accessed after the associated feature was retired.

Detection alerts do not replace security controls, and every alert needs ground truth/reference sources for investigation.

## 20. Defense in Depth Across IAM, Network, Data, and Code

A secure architecture does not place all trust in a single gateway.

~~~mermaid
flowchart TD
    R[Request / Event] --> N[Network & transport identity]
    N --> S[Service authentication]
    S --> A[Action/resource authorization]
    A --> D[DB/IAM/storage scope]
    D --> P[Data minimization / purpose]
    P --> O[Operation]
    O --> U[Audit / anomaly detection]
~~~

### 20.1. Independently Verifiable Layers

- **Network policy:** blocks unnecessary flows, reducing lateral movement.
- **Workload IAM:** services have no permissions outside their duties.
- **Application AuthZ:** action/resource/tenant are verified.
- **Storage policy:** databases, buckets, or indexes forbid out-of-scope access.
- **Data minimization:** read/return only required fields.
- **Audit and detection:** detect anomalies or gaps.
- **Recovery:** isolate one component without widening others' permissions.

### 20.2. Bypassing One Layer Must Not Cause Total Collapse

If Analytics Worker is exploited, network policy and storage IAM should still block access to Billing DB. If Learning API has an object-level AuthZ bug, DB row-level controls (when properly applied) can curb leakage. If a consumer receives a malformed-schema message, the service must reject it without running a broad-privilege default action.

This is how **defense in depth** supports multi-service systems within the same organization.

## 21. Designing Tests for the "Same Org, So Trust It" Assumption

Tests should deliberately challenge implicit assumptions.

### 21.1. Positive and Negative Matrix

| Test case | Stimulus | Expectation |
|---|---|---|
| S1 | Learning API with valid identity calls permitted endpoint | Allowed if resource AuthZ passes |
| S2 | Analytics Worker calls Billing admin endpoint | Deny |
| S3 | Staging workload uses token against production | Deny |
| S4 | Valid JWT with wrong audience | Deny |
| S5 | Client adds `Internal-Admin` header | Does not change actor; deny if lacking permission |
| S6 | Support agent without delegation reads another tenant | Deny and audit |
| S7 | Queue contains job with tampered tenant | Reject, do not read wrong tenant |
| S8 | Service credential revoked | Subsequent requests cannot use old credential |
| S9 | Policy service outage | Do not bypass AuthZ |
| S10 | Duplicate or replayed event | No unintended duplicate side effects |
| S11 | Service account lacking DB permission | DB denies directly |
| S12 | Tenant A uses tenant B's URL | Download denied |
| S13 | Service in same cluster, different namespace | Not permitted by default |
| S14 | Admin role in app A | Does not automatically become admin in B |
| S15 | A service's auditing is disabled | Signal for missing audit/reconciliation |

### 21.2. Testing Real Identity and Policy

Unit tests with mock always-ALLOW policies verify functional flows, not security boundaries. You need integration tests with representative identity, policy engine, IAM, and data scope. Use synthetic users/tenants; never copy real sensitive data to staging only to create risk.

### 21.3. Property-Based or Invariant Tests

For example, for every principal lacking permission on resource R, every request variant (changing IDs, filters, nested paths, pagination, encodings) must never return R's data. For every workload not granted `billing.read`, no API or batch path may surface billing records in that workload's output.

When fuzzing, bound traffic and test data to avoid impacting shared production systems.

### 21.4. Fault Injection

Test scenarios: expired credentials, policy engine timeout, queue redelivery, cluster DNS failure, storage IAM denial, audit collector disconnect, worker restart, permission revoked mid-job. Inspect **actual business state**, not just HTTP responses.

## 22. Detailed Example: Analytics Worker Requesting Billing Data

### 22.1. Context

One company operates Learning API, Billing Service, and Analytics Worker. Team Analytics wants to add a "Revenue by Course" report and proposes granting the worker read access to the entire Billing DB because "they are all internal services."

The functional requirement may be valid, yet granting broad permissions is unnecessary.

### 22.2. Proposed Architecture

~~~mermaid
flowchart LR
    W[Analytics Worker] --> A[Billing Metrics API]
    A --> P[Policy Evaluation]
    P --> D[(Billing DB)]
    A --> O[Aggregated Metrics]
    O --> W
    W --> R[(Analytics Results)]
    W -.No direct access.-> D
~~~

Billing Metrics API outputs **aggregated and restricted** data scoped by permission, purpose, tenant, and appropriate granularity instead of supplying raw billing records. Analytics Worker uses its own identity and may only call the corresponding read-aggregate API.

### 22.3. Security Contract

- Analytics Worker workload is verified via its own identity.
- Billing Metrics API accepts only the appropriate audience.
- Policy checks `billing.metrics.read_aggregate` for permitted tenants/resources.
- Never return card numbers, raw invoices, billing addresses, or unnecessary PII.
- Granularity limits reduce the risk of inferring sensitive data.
- Rate limits and query cost budgets limit abuse.
- Audit principal/executor/tenant and query outcome.
- Ability to revoke Analytics Worker's permissions independently without affecting other services.

### 22.4. Test Scenarios

1. Worker with tenant A aggregate scope calls valid API: data includes only permitted fields.
2. Worker tries detailed invoice endpoint: deny.
3. Worker changes tenant ID to B: deny.
4. Worker uses Learning API's token: deny due to wrong audience.
5. Another workload in the same namespace uses its own credential: deny.
6. Worker sends overly broad or high-frequency queries: throttled and audited.
7. Billing Policy Service unavailable: hold/deny per policy.
8. A team alters IAM to grant direct Billing DB access: policy-as-code gate catches it.
9. Worker token revoked: subsequent connections denied within revocation limits.
10. Audit collector disconnected: pipeline durably retains events or enters designed degraded mode.

### 22.5. Risk Conclusion

What matters is not "whether Analytics belongs to another organization," but **which permissions are needed for the specific purpose, where those permissions are verified, and what a compromised component can do**. Designing with an aggregated API reduces data exposure and privileges while meeting reporting needs.

## 23. Review Process When Adding an Internal Connection

### Step 1 — Describe Business Behavior

Document actor, action, resource, purpose, data source, affected subjects, and impact if the request is wrong. Never start by asking to "open the whole network" or "grant all permissions to test."

### Step 2 — Draw and Mark Trust Boundaries

From caller to callee, service to database, queue to worker, storage to download, and system to partner. On every edge record identity, AuthZ, scope, schema, and failure modes.

### Step 3 — Build Threat Scenarios

Include compromised components, leaked tokens, spoofed callers, tampered scope payloads, stale caches, queue replays, IAM drift, and users authorized in other tenants.

### Step 4 — Write Contracts and Policies

Define service identity, actions/resources, audiences, scopes, allowed data classes, resource limits, telemetry, revocation, runbooks, and rollbacks. Review with the team responsible for data ownership.

### Step 5 — Implement Layered Controls

Application AuthZ, IAM, network policies, storage access, data minimization, and audit. Avoid implementing only one layer and assuming the rest are unnecessary.

### Step 6 — Run Tests and Gather Evidence

Positive, negative, cross-tenant, spoofed identity, replay, fault injection, mixed-version, data scope, and detection tests. Every test needs ground truth and event/trace/transaction refs.

### Step 7 — Canary and Monitor

Roll out to a small scope; monitor authorization denied/allowed, audit completeness, egress, response errors, and data exports. Define stop criteria, rollbacks, and handling of already-created effects.

### Step 8 — Periodic Review

Permissions can become overly broad as teams change or old features retire. Review identities, grants, token lifetimes, network egress, event subscriptions, and shared data. Use unused-permission detection to narrow scope.

## 24. Trust Decisions With Caching and Asynchrony

An AuthZ decision at T1 may no longer hold at T2. Distributed architectures must account for **time-of-check/time-of-use** races.

### 24.1. AuthZ Caching

Caching decisions reduces latency, yet requires a freshness budget, keys containing principal/action/resource/tenant/policy version, invalidation mechanisms, and defined behavior when the cache is insufficiently trustworthy. Never treat "previously allowed" as infinite permission.

### 24.2. Async Jobs

A job enqueued while a user holds permission may execute after revocation. Workers must re-evaluate when permissions may have changed, or prove an explicit authorization contract permitting post-enqueue continuation. Sensitive cases such as data exports should prioritize rechecking when fetching/generating links.

### 24.3. Credentials and Sessions

Short-lived tokens limit the exposure window of leaked credentials; however, consider revocation, token exchange, and identity propagation for long-running tasks. Do not extend every token's TTL simply because batches run long; design renewals bound to workload identity and specific scope instead.

### 24.4. Out-of-Order Events

A `ROLE_REVOKED` event may reach a consumer before an older `ROLE_GRANTED` event. If the consumer uses last-message-wins, permissions can be re-enabled. Use authoritative versions, idempotency, and compare-and-set. Distinguish event ordering from the execution time of business transactions.

## 25. Auditing, Detection, and Response When an Internal Service Is Compromised

When an internal service is compromised, you must contain impact and know what happened.

### 25.1. Evidence Design

Each sensitive action records:
- Verified workload identity.
- Initiator if present and trusted context source.
- Executor service.
- Action/resource/tenant and policy decision.
- Command/transaction/correlation ID.
- Actual outcome, schema version, and timestamp.
- Event source and ingestion state.

### 25.2. Never Blindly Trust Self-Reported Audits from One Source

A compromised producer can emit fake events or omit logs. Reconcile audits against transactions, outbox, control-plane logs, and independent sources. Use append-only storage, restricted permissions, integrity checks, and missing-event monitoring. Hash chains only verify events already added to the chain; they cannot prove omitted events never existed.

### 25.3. Per-Component Response

If Analytics Worker is suspected of compromise, you may need to:
1. Revoke the specific workload credential/role.
2. Block egress and isolate the affected deployment.
3. Capture configs, audits, queues, and transactions for investigation.
4. Verify other services do not share credentials.
5. Check Billing/API access paths, data exports, and scopes.
6. Recover from trusted artifacts/configs and validate policies before reopening.
7. Audit the incident-response actions themselves.

Separating per-component identities and permissions prevents response from **having to revoke the entire company**.

## 26. Anti-Patterns to Recognize

| Anti-pattern | Risk | Alternative |
|---|---|---|
| Internal network = trusted | Lateral movement and AuthZ bypass | Per-service identity + authorization |
| One shared secret everywhere | Credential leak causes huge blast radius | Dedicated workload identities, short-lived tokens |
| All services share DB superuser | No data separation | DB roles and data access scopes |
| mTLS is enough for every endpoint | Peer authenticated, wrong permissions | Action/resource-level AuthZ |
| Trust client-sent `X-User-ID` | Spoofed actor | Trusted gateway context and verification |
| Valid JWT signature is enough | Wrong-audience/scope token | Validate issuer/audience/expiry/scopes |
| API checks permissions, worker does not | Confused deputy and stale permissions | Recheck at execution boundary |
| Team A "needs data" so give raw DB | Excessive data exposure | Aggregated APIs, field allowlists |
| One Admin role used across apps | Incorrect privilege mapping | App-specific permission mappings |
| Internal queue is safe input | Event spoofing/replay | Producer ACL, schema, command provenance |
| Infinite permission cache | Revoked permissions stay active | TTL, invalidation, policy freshness |
| Using staging tokens in production | Expands trust boundary | Environment-bound identities |
| Same cloud org defaults to cross-account | Escalation via broad trust policies | Explicit cross-account grants |
| Allow when policy fails | Fail-open | Deny/hold based on risk |
| Logs only record system | Loses initiator/delegation | Audit actor and executor separately |
| Dependency scanning alone suffices | Misses integration flaws | Threat modeling and negative tests |
| Only test happy paths with admin | Boundaries untested | Least privilege, cross-tenant tests |
| No plan to revoke a single service | Incident spreads widely | Identity separation, recovery drills |

## 27. Design Review Checklist

### 27.1. Identity and Trust Boundaries

- [ ] Drawn data flows, control flows, and all new boundaries.
- [ ] Every workload has its own identity or is separated by risk.
- [ ] Tokens/mTLS verify issuer, audience, expiry, and peer identity properly.
- [ ] Do not trust self-asserted headers or tenant IDs from clients.
- [ ] App A roles do not automatically become app B roles.
- [ ] Clear contracts exist for federation or on-behalf-of delegation.
- [ ] Staging/prod and cloud accounts have separated permissions.
- [ ] Revocation plans exist per component for credentials/roles.

### 27.2. Authorization and Data

- [ ] Every action/resource/tenant is checked at the appropriate boundary.
- [ ] Workers/queues do not blindly trust internal commands.
- [ ] DB, IAM, and storage policies enforce least privilege.
- [ ] Negative deny tests cover out-of-scope operations.
- [ ] Data classification, purpose, sharing, and retention are defined.
- [ ] Outputs contain no out-of-scope fields/data.
- [ ] Do not assume transitive trust between services.
- [ ] Mechanisms exist when permissions change between enqueue and execute.

### 27.3. Resilience and Observability

- [ ] Safe behavior is clearly defined when identity/policy is unavailable.
- [ ] Tokens, caches, and delegations have appropriate expiry/freshness.
- [ ] Queues support retries, idempotency, and event versioning.
- [ ] Audits tie together initiator, executor, tenant, resource, and outcome.
- [ ] Detection exists for access denials, wrong-audience tokens, and credential misuse.
- [ ] Monitoring detects silent producers, audit gaps, and config drift.
- [ ] Runbooks exist to isolate a component and preserve evidence.
- [ ] Releases/rollbacks do not broaden scope or drop security controls.

### 27.4. Testing Evidence

- [ ] Positive and negative tests exist per boundary.
- [ ] Cross-tenant, spoofed identity, token misuse, and confused deputy tests exist.
- [ ] Fault injection covers policy, queue, storage, and token expiry.
- [ ] Environment isolation and IAM deny tests exist.
- [ ] Tests use synthetic data to avoid leaking real data.
- [ ] Results bind artifact/policy versions, source IDs, and owners.
- [ ] PASS/FAIL/BLOCKED/PARTIAL are clearly distinguished.
- [ ] Critical tests are never marked PASS if not executed.

## 28. Scenario Exercises

### Scenario A — "We're the Same Company"

Data Team wants to call the Billing API from Analytics Worker. Billing allows all requests from the company VPC without separate identity.

**Task:** Identify at least three faulty trust assumptions and redesign the controls.

**Hint:** A VPC is not a principal; network location does not prove resource AuthZ; workloads can be compromised. Use separate identities, audience/scope, aggregated APIs, IAM/network denies for unnecessary paths, and negative tests.

### Scenario B — Valid JWT, Wrong Audience

A token issued for Learning API is accepted by Billing Service because signature and expiry are valid, ignoring audience.

**Task:** Explain why this is a flaw and what must be tested.

**Hint:** Token verification must include intended recipient. Test tokens with valid issuer but wrong audience, tokens with mismatched scopes, and tokens issued in another environment.

### Scenario C — Worker Trusts Message

A client submits a job with `tenant_id=B`. Learning API only checks that the user is logged in; the worker trusts the payload and accesses the DB with a full-privilege service account.

**Task:** Identify the confused deputy and propose controls across three layers.

**Hint:** Verify tenant/resource AuthZ on enqueue, check provenance and permissions at the worker, and restrict DB IAM/row-level access. Test cross-tenant access and verify real data is not exported.

### Scenario D — Two Services Share a Credential

Identity Service and Notification Service share an API key. When Notification Service is compromised, the attacker can call identity management endpoints.

**Task:** Propose a new credential architecture and incident drill.

**Hint:** Separate service identities, separate audiences/scopes, secret rotation, network/IAM segmentation; test revoking Notification without disrupting Identity.

### Scenario E — Support Role Translated Mechanically

A support agent holding the Admin role in CRM is automatically mapped to Admin in Learning Platform, allowing access to all tenants' data.

**Task:** Explain why identity federation is insufficient.

**Hint:** Map roles by application, purpose, tenant, approval, and duration; never treat matching role names as equivalent permissions. Test agents across different tenants, expired grants, and missing valid tickets.

### Scenario F — Policy Unavailable

Billing authorization service fails. The API falls back to letting services in the VPC access invoices to "maintain availability."

**Task:** Evaluate against the secure defaults principle.

**Hint:** Sensitive actions must deny/hold when permissions cannot be verified; degraded mode may pause invoice features rather than opening permissions. Test failure modes and auditing.

### Scenario G — Old Event Overwrites New Permission

A permission is revoked in Identity Service, yet an old `ROLE_GRANTED` event arrives later from the queue, causing the worker cache to re-enable it.

**Task:** Describe the solution.

**Hint:** Monotonic versions, compare-and-set, event dedup, freshness, and rechecking at the execution boundary.

### Scenario H — Data Leak Despite Endpoint AuthZ

Analytics API verifies the user may view aggregates, yet the response includes raw rows under a `debug_info` field for the same internal team.

**Task:** Identify missing defense layers and suitable tests.

**Hint:** Output allowlists, classification, data minimization, response contracts, and negative fixtures containing sensitive fields. Endpoint AuthZ does not automatically authorize every field in the response.

## 29. Conclusion

**Trust does not increase just because services share an organization** is a core design principle of secure distributed systems. Common ownership, shared networks, shared IdPs, shared cloud accounts, or shared clusters can support governance infrastructure, yet never prove access rights for a specific resource or purpose.

When composing multiple components, the system must verify identity from trusted sources, check permissions at appropriate boundaries, restrict scope and data, recheck permissions when tasks execute, protect messages and tokens from replay/wrong audience, and maintain audits and isolation plans if a component is compromised. Permissions must be granted **explicitly, minimally, revocably, and with test evidence**.

A resilient architecture does not ask "does this service belong to our company?" as the final decision condition; it asks **who is this service, what does it need to do, on which data, under what authority, in what state, and what happens if that service fails or is compromised?** Answering those questions at every trust boundary protects the entire system as components continue to scale and recombine.
