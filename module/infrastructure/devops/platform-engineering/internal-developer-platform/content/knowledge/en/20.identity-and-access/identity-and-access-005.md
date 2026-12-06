# Separating Requester Permissions from Executing System Identities

> **Chapter:** Identity and Access  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) is an internal product helping developers create services, provision resources, and deploy through the service catalog, templates, self-service APIs, and paved roads. The platform governs permissions, protective policies, resource lifecycles, and developer experience.

## 1. The problem: developers may request, yet who actually creates the resource?

A developer on the **billing** team opens the IDP portal, selects a template for `invoice-api`, and requests private object storage in staging. The API verifies the user is permitted to create resources for that team and quota is sufficient. After the plan is approved per policy, an **IaC worker** uses cloud provider privileges to create the bucket, enable encryption, block public access, and attach a workload identity.

Across the system, there are **multiple identities and multiple types of authority**:

- **Requester:** holds permission to propose a capability for a specific service and environment.
- **Approver (if applicable):** holds permission to approve *one specific change plan*.
- **Control plane/orchestrator:** holds permission to coordinate workflows, read operations, and evaluate policies.
- **Worker/executor:** holds a technical identity to run an already-approved operation.
- **Provisioned application (runtime workload):** holds permission to use the bucket once provisioned.
- **Provider identity:** the credential/role on the cloud, cluster, or target service used by the executor within bounded time and actions.

**The requester's permission is not a credential to run cloud operations. The executor's credential also does not prove the requester is permitted to perform that operation.**

Confusing these two layers causes a common flaw: any user signed in to the portal can ask a worker holding admin rights to delete resources, because the worker only sees a job name in the queue without knowing whether the subject, target, and policies truly permit it.

### Learning objectives

After this lesson, learners will be able to:

1. Separate **request authority**, **approval authority**, **execution authority**, and **runtime usage authority**.
2. Explain the differences among service accounts, workload identities, developer access tokens, and provider credentials.
3. Design an authorization chain from portal/CLI through operation store, queue, worker, credential broker, and cloud.
4. Use a verified operation to constrain execution permissions; prevent confused deputy, improper impersonation, and privilege escalation.
5. Enforce plan digests, targets, tenant/environment bounds, expirations, idempotency, and pre-apply revalidation.
6. Distinguish when **on-behalf-of delegation** is needed versus an **authorized executing service identity**.
7. Build audits proving *who requested, who approved, which system executed, and how the final resource turned out*.
8. Test attack paths across queues, workers, roles, cross-tenant boundaries, and revoked permissions.

## 2. Four permission types that must be modeled independently

| Permission type | Typical subject | Object/action | What must **not** be inferred |
|---|---|---|---|
| **Request permission** | Developer or CI principal | `resource.provision.request` on a service/environment | Cloud console login or creating arbitrary resources |
| **Approval permission** | Service owner, data/security reviewer | Approve a scoped operation/plan | Directly applying, altering plans, or bypassing retention |
| **Execution permission** | Platform worker/IaC runner | Call backend APIs for approved operations | Requesting/approving arbitrary actions or reading app data |
| **Resource usage permission** | Application workload | Read/write objects, access DB schemas or queues | Modifying infrastructure, altering IAM, or deleting resources |

**Invariant:** No permission type inherently implies another. A developer with `service-maintainer` on staging alone does not inherit the worker's production permissions. A worker permitted to create buckets cannot decide on its own which buckets to create. An application permitted to write objects to a bucket cannot alter the bucket policy to make it public.

### Example: two requests for the same resource type

User A is maintainer of `invoice-api/staging`; user B is maintainer of `payments-api/production`. Both call the same `POST /v1/resource-requests` endpoint. The backend worker may share the same implementation adapter, yet **authorization decisions** must differ by principal, service, environment, data class, quota, and approval.

It cannot be collapsed into “the backend worker is allowed to run Terraform, so any request reaching it is valid.”

### Separating identities does not mean duplicating users

Developers still sign in once via corporate SSO. Permission separation happens in the control plane: users call self-service APIs, the platform evaluates policy, and then delegates bounded work to the executor. Users do not need cloud access keys to follow paved roads.

## 3. Principal, actor, subject, and relationships to distinguish

The phrase “job identity” is ambiguous because a single job involves multiple principals:

- **Authenticated principal:** identity proven at request ingress, e.g., `user://org/u-73` or `workload://ci/repo-184`.
- **Requester:** principal submitting a product-level request; must be bound from the verified principal, not a client-supplied body field.
- **Beneficiary/resource owner:** service/team accountable for the resource, which may differ from both the requester and runtime consumer.
- **Approver:** principal entitled to approve a plan or risk tier.
- **Orchestrator:** component managing the operation state machine.
- **Executor/worker:** service principal actually running the operation.
- **Backend assumed role/credential:** cloud/Kubernetes/managed-service identity used by the worker.
- **Runtime principal:** workload granted access to use the resource once Ready.

### Identity chain within an operation

~~~mermaid
flowchart TD
    HUMAN["Human SSO principal"] -->|request + target| API["Platform API"]
    API --> AUTHZ["Verify user role + service ownership"]
    AUTHZ --> OP["Operation store: trusted intent"]
    REVIEWER["Approver principal"] -->|approve exact plan| OP
    OP --> QUEUE["Queue: operation ID"]
    QUEUE --> WORKER["Worker service principal"]
    WORKER --> BROKER["Credential broker / federation"]
    BROKER --> ROLE["Scoped provider role"]
    ROLE --> INFRA["Cloud resource"]
    APP["Runtime workload principal"] --> BIND["Resource access policy"]
    BIND --> INFRA
    WORKER --> AUDIT["Execution evidence"]
    API --> AUDIT
    OP --> AUDIT
~~~

This diagram illustrates **trust boundaries**, not a requirement to split every box into its own microservice. What matters is proving **why** the worker is authorized to use technical credentials to perform a specific action.

### Stable identifiers and provenance

Never use email as the primary key for audits or permissions: emails change or get recycled. For OIDC users, map verified issuer + subject to an internal principal ID. For CI, trust can rest on verified issuer, repository/project, ref, environment, and runner attestation.

A `serviceRef` in a request **is not proof that the caller is that service**. It identifies the target resource or owning unit that must be resolved and authorized.

## 4. Sources of truth and decision points

| Source | What does it verify? | Cannot replace |
|---|---|---|
| **Organization IdP** | Employee authentication, SSO, MFA signals when available | Authorization to delete a specific database |
| **Directory/team registry** | Membership and employment status | Runner's provider credentials |
| **Service catalog + ownership authority** | Service/team owner, resource relationships | User tokens, signed approvals |
| **Authorization service/PDP** | Roles, scopes, relationships, entitlement conditions | Backend execution |
| **Policy engine** | Quota, data class, retention, network, region, change risk | Who signed in |
| **Operation/approval store** | Intent, plan digest, approvals, state/revision | Current cloud resource state |
| **Credential broker** | Which credential an executor receives, TTL/scope | Requester rights on a service |
| **Provider/resource observer** | Actual state and satisfied conditions | Product contract promises |
| **Audit store** | History of principals, decisions, executions | Real-time authorization decisions |

From this map, place **Policy Enforcement Points (PEPs)** at the API and prior to worker execution, backed by a **Policy Decision Point (PDP)** and data with explicit provenance. Platform permissions are meaningful only when all write paths pass through those enforcement points.

### Two distinct questions at the PEPs

**At the API:** “Is principal A allowed to request modifying resource R under capability C and environment E?”

**At the worker:** “Is worker W permitted to execute operation O, already authorized/approved for exact target R and plan P, under current state and policy?”

The worker should not try to “log in as the user” or forward the user's token to Terraform. The worker uses its own identity, tightly constrained by the workflow's authorization results.

## 5. Boundary between SSO and cloud privileges: why user tokens must not go to runners

A tempting yet dangerous design is:

~~~text
Developer SSO access token
    -> Portal
    -> API
    -> Queue
    -> Terraform runner
    -> Cloud API
~~~

This design introduces several severe risks:

1. **Wrong audience:** tokens issued for the platform API are not automatically valid for cloud backends.
2. **Token sensitivity:** user access/refresh tokens can leak into queues, logs, dead-letter queues, plan artifacts, or worker filesystems.
3. **Token expiration:** jobs running for hours can lose valid sessions even though the initial request was approved.
4. **Personal accounts become operational dependencies:** employee departures stall pipelines or leave hard-to-revoke privileges.
5. **Insufficient cloud rights:** developers should not be granted cloud admin just so Terraform can run.
6. **Poor auditability:** cloud logs showing a user login/role omit plans, approvals, and worker details.
7. **Confused deputy:** runners may hold stronger credentials than the token yet lack policy constraints on actions.

**Recommended model:** Human tokens prove **request authority at the platform API**. Following authorization and approval, the worker receives a **trusted operation reference**; the credential broker issues **separate executor credentials** tailored to that operation and backend.

### When is on-behalf-of needed?

Some workflows genuinely require delegating a user's identity to a **downstream API** to enforce that user's data permissions—for example, reading a document the user is permitted to access in an external system. In such cases, use standards-based **delegated authorization/token exchange** supported by the target system, with explicit audience, scope, subject, and actor.

However, **on-behalf-of is rarely suitable for IaC provisioning**:

- IaC operations typically run asynchronously, require approvals, and outlast human sessions.
- Provider credentials require technical infrastructure rights unlike user self-service permissions.
- An operation may be requested by CI, approved by a data owner, and executed by a distinct worker.

When true delegation is needed, never blindly forward an access token issued for API A to API B; use a supported exchange flow, enforce least privilege, and record both **subject** and **actor** per that delegation's semantics. Never inject a raw `act_as=user` JSON claim as a substitute for cryptographic trust.

## 6. API design: human permissions must be checked per resource and action

A self-service request can look straightforward:

~~~http
POST /v1/services/invoice-api/environments/staging/resources
Authorization: Bearer <token-for-platform-api>
Content-Type: application/json

{
  "capability": "object-storage/private-standard",
  "requestedName": "invoice-documents",
  "retentionDays": 90
}
~~~

The token is a placeholder. The backend API must perform:

1. **AuthN:** verify issuer, audience, signature, lifetime, and token purpose; map to internal principal.
2. **Active principal:** confirm the user is not disabled and belongs to the right tenant.
3. **Target resolution:** resolve real `serviceRef` and `environmentRef` from authoritative inventory/catalog, never arbitrary names.
4. **AuthZ:** check `resource.provision.request` on that service/environment and capability.
5. **Action policy:** evaluate quota, cost/risk, data class, network, region, encryption, and retention.
6. **Plan:** if previewing, classify impacts and protect plan artifacts.
7. **Approval:** if required, start a workflow bound to the exact plan; do not execute yet.
8. **Operation store:** persist trusted intent and state prior to enqueueing.
9. **Audit:** record requester/decision/policy version/target without storing tokens.
10. **Response:** return `operationRef`, phase, and reason without promising readiness prior to observation.

### Preventing BOLA/IDOR

Someone in billing must not be able to swap `serviceRef` in the URL to `payments-api` and provision resources in another tenant. Permission checks must be **bound per resource**—not merely a global `developer` role or reliance on hard-to-guess resource IDs.

For migration or connection-binding requests involving both **source and destination**, verify policy across every referenced target, not just the service in the URL path.

### Clear semantic decision model

~~~text
AUTHN = ValidHumanPrincipal(user://org/u-73)
AUTHZ = AllowRequest(
    action=resource.provision.request,
    target=environment://billing/invoice-api/staging
)
POLICY = AllowToPlan(
    capability=object-storage/private-standard
)
EXECUTION = NotYetAuthorized
~~~

An `AllowRequest` result is not permission for a worker to execute. A security baseline can still block apply even when the user holds the right role.

## 7. Operations as the controlled bridge between request and execution

If the API dumps raw user requests straight into a queue, a worker can be tricked by an injected `approved: true` field or swapped `resourceId`. Instead, the API creates a **trusted operation** containing immutable intent and validated references.

### Illustrative operation contract

~~~yaml
apiVersion: platform.example.org/v1
kind: PlatformOperation
metadata:
  operationId: op-invoice-storage-271
  tenantRef: tenant://company
  generation: 3
spec:
  requestedBy: user://org/u-73
  requestSource: developer-portal
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/staging
  requestedAction: resource.provision.request
  targetLogicalRef: storage://billing/invoice-api/staging/documents
  capabilityRef: object-storage/private-standard@v1
  desiredRevision: "git:example-abc123"
  idempotencyKeyRef: keyref://op-invoice-storage-271
status:
  phase: Eligible
  authorization:
    decisionRef: authz://decision-271
    policyVersion: "v5"
    checkedAt: "2026-12-01T08:05:00Z"
  plan:
    planRef: plan://restricted/op-invoice-storage-271
    digest: "sha256:illustrative-only"
    stateGeneration: 42
  approval:
    phase: NotRequired
  execution:
    leaseVersion: 0
    executorRef: null
  conditions:
    ResourceReady: Unknown
~~~

This is a **hypothetical schema**, not a standard API or any specific company's live data. Values like timestamps, revisions, and digests are illustrative only.

### Intent must be immutable or strictly revisioned

The following fields must never change silently post-plan or post-approval: requester, service/resource target, tenant/environment, action, capability/version, desired revision, implementation/module version, plan digest, and state context.

Status fields such as `phase`, `leaseVersion`, and `observedConditions` transition via an **authorized state machine**, never via client PATCH requests. To change instance class or target, create a new revision/plan and re-evaluate policy per contract.

### Operation IDs are not bearer secrets

If anyone knowing an `operationId` can invoke an execution endpoint, that is just a renamed vulnerability. Workers need authenticated service identities and entitlements to claim that operation class; the operation itself must be in an eligible phase, matching generation, and within the right tenant.

## 8. Worker-side checks: system privileges are not permission for any job

A worker may hold cloud credentials and queue access, yet **a service credential only proves it is a worker**. To execute, it must be **authorized for that specific operation**.

### Pre-execution checklist

1. Authenticate worker identity to the operation store, queue, or orchestrator.
2. Verify the worker is permitted to process that tenant, capability, and backend.
3. Load the operation from a protected store—never trust raw queue payloads.
4. Atomically claim the operation in `Eligible` phase at the expected generation.
5. Verify approvals, plan digest, and policy/identity/resource preconditions.
6. Revalidate requester rights or policy-permitted delegation when context may have changed.
7. Verify state generation, locks, destructive impacts, and current owners/consumers.
8. Request narrow, time-bounded backend credentials from the broker tied to the operation.
9. Apply the exact approved plan, recording checkpoints and provider outcomes.
10. Observe and verify committed conditions before reporting Ready.

~~~text
execute(worker, operationId, expectedGeneration):
    verifyServiceIdentity(worker)
    op = trustedStore.get(operationId)

    require(worker.allowedTenant(op.tenantRef))
    require(worker.allowedCapability(op.capabilityRef))
    require(op.phase == "Eligible")
    require(op.generation == expectedGeneration)
    claim = trustedStore.claimAtomically(op, worker.identity)

    requireCurrentAuthzAndPolicy(op)
    requireValidApprovalsBoundToExactPlan(op)
    requirePlanStateRevisionAndLockValid(op)

    grant = broker.issueShortLivedScopedCredential(
        worker=worker.identity,
        operationId=op.id,
        target=op.targetLogicalRef,
        actions=op.approvedPlanActions
    )
    result = adapter.applyExactApprovedPlan(op.planRef, grant)
    persistCheckpointsAndAudit(result)
    verifyObservedConditions(op)
~~~

This is pseudocode. Real implementations must handle timeouts, provider idempotency, credential expiration, and partial failures. **Never treat “job came from an internal queue” as standalone proof that the requester is authorized.**

### Two enforcement points that do not replace each other

- **API PEP** stops unauthorized users from requesting, even when bypassing the UI.
- **Worker PEP/broker** stops replays, queue injection, stale privileges, plan substitution, and unauthorized operations.

Cloud IAM and backend policies add another layer limiting blast radius if API or worker bugs occur.

## 9. Short-lived credential issuance must bind to the operation

An execution system typically requires broader technical permissions than a human user to provision resources. Baking a long-lived organization-admin key into a worker container is easy to set up, yet carries a massive **blast radius**.

### Credential broker design

~~~mermaid
sequenceDiagram
    participant W as Platform Worker
    participant O as Operation Store
    participant P as Policy/Authorization
    participant B as Credential Broker
    participant I as Identity Federation/STS
    participant C as Cloud/Cluster API
    W->>O: Claim op-271, attest worker identity
    O-->>W: Trusted intent + plan refs
    W->>P: Pre-apply revalidation
    P-->>W: Eligible execution context
    W->>B: Request credential for exact op/target
    B->>O: Verify phase, lease, plan digest, tenant
    B->>P: Verify policy/allowed backend scope
    B->>I: Exchange trusted workload assertion / assume scoped role
    I-->>B: Short-lived provider credential
    B-->>W: Scoped grant / credential reference
    W->>C: Apply approved plan
    C-->>W: Provider operation outcome
    W->>O: Persist evidence + observed status
~~~

The broker and STS may be combined or provided directly by the cloud provider. What remains invariant is that **credential grants depend on trusted operations**, never on a client-supplied `requestedRole: admin` field.

### Properties of an ideal grant

| Property | Purpose |
|---|---|
| **Issuer/attestation** | Proves the worker runs in an authorized trust domain |
| **Audience/backend** | Ensures credentials target only the intended API/role |
| **Tenant/account/project** | Prevents accidentally touching another org/tenant's resources |
| **Operation ID + plan digest** | Binds privileges to one approved change |
| **Allowed actions** | Disallows actions outside the plan |
| **Resource/namespace scope** | Narrows the blast radius across resources |
| **Short TTL** | Limits exposure window if credentials leak |
| **Revocation/control** | Halts further issuance if operation is canceled/revoked |
| **Audit session metadata** | Links provider actions back to operation and executor |
| **Rotation/recovery** | Supports long jobs and identity rotation without static keys |

Not every cloud provider lets IAM bind directly to an operation ID or a not-yet-existing resource. Where backends cannot enforce fine-grained policies natively, partition accounts/projects, scope roles by capability, isolate namespaces, apply managed policies, add controller constraints, and document residual risk—**never claim least privilege merely by naming a role “scoped.”**

### Crucial boundary

The credential broker issues **technically sufficient** credentials for an adapter to apply a plan, yet it is not the PDP deciding requester permissions. It must check and consume fresh decision evidence from the control plane before issuing anything.

## 10. Execution patterns: Terraform, Kubernetes, and managed APIs

Technical enforcement differs across backends, while the IDP contract remains consistent on **request authorization, execution authorization, and observed state**.

### Terraform/OpenTofu

Workers run `plan/apply` on root modules and state owned by a declared scope. Key risks:

- State backends may contain secrets or sensitive data; read and write access to state must be isolated.
- State locking governs concurrency, **not** requester authorization.
- Runners may accept variables from clients; disallow arbitrary module sources, provider credentials, or state paths.
- Saved plans must be protected and bound to digest, module/plugin versions, and state generation.
- Overbroad cloud account permissions allow creating/modifying/deleting resources outside approved capabilities if modules or inputs are tampered with.
- A clean apply does not prove workload access, backups, or private access conditions took effect.

### Kubernetes controllers/operators

A controller running under a Kubernetes ServiceAccount reconciles resources toward desired state. **Kubernetes RBAC for controllers** must restrict kinds, namespaces, and verbs wherever possible. Permitting a requester to create a Custom Resource in a namespace does not mean they may:

- Attach cluster-wide roles.
- Reference secrets from another namespace.
- Create resources targeting mismatched external IDs or tenants.
- Access the operator's cloud provider credentials.

Admission/mutating/validating policies and reconcilers must check trust boundaries. In particular, **a cluster-wide controller becomes a confused deputy** if it honors arbitrary target refs from untrusted custom resources.

### Managed service APIs

A managed API may return `202 Accepted` and provision asynchronously. Worker API tokens may cover an account/project with finite boundaries; ensure:

- Idempotency keys or provider request tokens where supported.
- Read-after-write/reconciliation when timeouts leave outcomes unclear.
- Async polling/verification permissions separated from delete permissions.
- Reporting actual operation/status rather than equating HTTP 202 with Ready.
- Distinct classification for quota, network, policy, and provider errors.

### Comparison

| Backend | Executor identity | Concurrency control | Output to verify |
|---|---|---|---|
| Terraform/OpenTofu | Scoped provider role + state backend identity | Platform queue + backend state lock | Actual state/resource conditions |
| Kubernetes | Controller ServiceAccount + external workload identity as needed | ResourceVersion/reconciliation, leader/claim, platform operation | CR status, workload Ready, access policies |
| Managed API | Scoped API/service principal | Idempotency/ETag/operation token per API | Async state, policies, and connectivity |
| On-prem operator | Service identity + vault-issued credentials | Queue/lease + operator reconciliation | Inventory, data protection, health |

**Never paper over backend differences by claiming every backend has automatic transactions or rollbacks.** Multi-provider workflows can partially succeed and require runbooks instead of auto-deleting live data.

## 11. Execution identities across state backends, keys, and secrets

Even when a runner only applies an approved plan, it often reads/writes **IaC state**, accesses provider credentials, resolves secret references, and reads artifacts. These are distinct privileges needing separate boundaries.

| Asset | Permissions to evaluate | Consequence if overly broad |
|---|---|---|
| **IaC remote state** | Read/write/lock exact workspace, versioning, encryption | Secret exposure, tampering with another team's state |
| **Provider credential/role** | Assume/exchange scoped to tenant/capability/environment | Deleting out-of-scope resources |
| **Plan artifacts** | Scoped access for planner/approver/runner by duty | Diff leaks, sensitive credentials, plan substitution |
| **Secret store** | Read only secret refs needed for that operation | Theft of API keys, database passwords |
| **Encryption keys/KMS** | Use/decrypt and grants scoped by resource/context | Unauthorized data decryption |
| **Catalog inventory** | Read owner edges, write observed updates | Forging resource owners or Ready statuses |
| **Audit/log sink** | Append events, prohibit arbitrary edits/deletes | Covering tracks |
| **Queue/DLQ** | Read exact topic, ack/quarantine | Injection/replay or payload leaks |

**A single worker must not have read access to every state backend in the company** just because it is a “shared provisioner.” For shared runners, enforce identity partitioning, access brokers, and workspace scoping. Malicious jobs must never select arbitrary paths like `production/other-team.tfstate`.

### Secrets and output references

Expose outputs like endpoints, `secretRef`, or `connectionRef` in a controlled manner through the catalog/API. **Never return raw provider credentials or database passwords** as “provisioning output” to anyone who can view the service. Viewing output metadata and reading secret values are separate permissions.

### Temporary filesystems and log leaks

Runners may write temporary plans/state to disk, dump environment variables, or log HTTP `Authorization` headers during debugging. Enforce sandbox isolation, cleanup, log redaction, retention, and access controls; avoid baking long-lived tokens into container images, Git repos, or message queues.

## 12. Operation flow from request through post-execution verification

An end-to-end workflow spans multiple decision points and identities:

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Authenticated: Verify requester
    Authenticated --> AuthorizedRequest: Check service/resource permissions
    Authenticated --> Rejected: Invalid principal
    AuthorizedRequest --> Planning: Validate capability and policy
    AuthorizedRequest --> Rejected: AuthZ denied
    Planning --> PolicyBlocked: Hard guardrail
    Planning --> AwaitingApproval: Review required
    Planning --> Eligible: Low-risk auto-allow
    AwaitingApproval --> Eligible: Exact plan approved
    AwaitingApproval --> Rejected: Approval denied/expired
    Eligible --> Claimed: Worker identity + atomic lease
    Claimed --> PreApplyCheck: Current authz/policy/plan
    PreApplyCheck --> Planning: Plan/state stale
    PreApplyCheck --> Rejected: Authorization revoked
    PreApplyCheck --> Executing: Grant scoped provider identity
    Executing --> Verifying: Backend completed/accepted
    Executing --> RecoveryRequired: Partial or unknown result
    Verifying --> Ready: Observed conditions satisfied
    Verifying --> RecoveryRequired: Conditions uncertain
    Ready --> [*]
    Rejected --> [*]
    PolicyBlocked --> [*]
~~~

This is an illustrative state machine; an IDP may pick different phase names. Regardless of naming, **request accepted does not mean execution authorized**, and **execution authorized does not mean backend Ready**.

### Stage-by-stage checks

| Stage | Principal/identity used | Mandatory question |
|---|---|---|
| Request/admission | Human/CI | Permitted to request on this service, target, and environment? |
| Planning | Trusted planner service | Does the plan match the contract and safe assumptions? |
| Approval | Human reviewer | Does reviewer hold approval rights for action/plan without disallowed self-approval? |
| Queue/claim | Worker service identity | Is the worker permitted to claim this tenant/capability/operation? |
| Pre-apply | Current requester/delegation evidence + worker | Are context, approval, plan, and policy still valid? |
| Apply | Short-lived provider identity | Only modifying approved resources and actions? |
| Verification | Observer/controller identity | Does the resource satisfy encryption, private access, backup, and access conditions? |
| Catalog update | Inventory sync identity | Is status derived from verified observation rather than client claims? |

Do not hold Terraform state locks during long human approval waits. Use operation queues plus pre-apply state/version checks; acquire backend state locks only during actual backend operations matching lock semantics.

## 13. Change approval is not “giving workers carte blanche”

For production changes or risky operations, policy may require another person's approval. **Approve** permissions must stay separate from **request**, **execute**, and **runtime usage** permissions.

### Example: three principals in a deletion request

- **Requester:** maintainer of `invoice-api`, holding `resource.delete.request` on databases owned by the service.
- **Data approver:** accountable for data, allowed to inspect the plan and verify retention/backups; needs no cloud admin access.
- **Executor:** worker holding cloud/API privileges to delete resources once the operation is eligible; cannot approve its own work.

~~~mermaid
sequenceDiagram
    participant D as Developer requester
    participant A as Platform API
    participant P as Planner/Policy
    participant R as Authorized reviewer
    participant O as Operation store
    participant W as Worker
    participant C as Cloud provider
    D->>A: Request delete(resourceRef)
    A->>P: Check requester role, owner, data policy
    P-->>A: Plan P1 + approval required
    A->>O: Persist trusted intent and digest P1
    R->>A: Approve operation P1
    A->>A: Authenticate reviewer, AuthZ and SoD
    A->>O: Record approval bound to digest and target
    O-->>W: Eligible operation notification
    W->>O: Claim and revalidate operation
    W->>C: Execute exact approved deletion with scoped role
    C-->>W: Provider outcome
    W->>O: Store verification and audit
~~~

**Rendering an Approve button only for reviewers in the UI is insufficient.** The approval API must verify reviewer entitlements on the right scope, block self-approval when separation of duties requires it, and ignore `approvedBy`/`approved=true` sent inside requester payloads.

### What must an approval bind to?

| Field | Reason |
|---|---|
| `requesterRef` | Who initiated, enabling accountability checks |
| `reviewerRef` | Who approved and under what rights at the time |
| `resourceRef` and environment | Prevents reusing a staging approval in production |
| `action` and impact class | Distinguishes create/update/delete/replace |
| `planDigest` and `desiredRevision` | Prevents executing a different plan |
| `policyVersion`/risk tier | Records which rules governed the review |
| `expiresAt` | Prevents plans from staying valid indefinitely |
| `separationOfDutiesEvidence` | Proves independent reviewer when needed |
| `observedPreconditions` | Retention, backup, legal hold, quota, and state |

**Approving a plan does not waive mandatory guardrails.** If a resource is under legal hold, a normal reviewer cannot bypass retention with one click. Any exception must go through a dedicated authority and audited workflow.

### When an approver loses rights before apply

Policy must decide whether an existing approval stays valid or requires re-review if the reviewer left the team or was deactivated. There is no single rule across all organizations; what matters is **defining it explicitly and checking before execution**, especially for destructive operations.

## 14. CI/GitOps: the requester can be a workflow rather than an employee

A paved road may trigger deployments via PR merges. The pipeline is invoked by CI, with no active browser session or developer login at run time.

### Four identity roles to distinguish

| Role | Example | Required proof |
|---|---|---|
| Code author | Commit/PR creator | Source control commit/PR metadata verified via integration |
| Change approver | PR/deployment gate reviewer | Separate approval workflow, rights, and timestamp |
| Pipeline requester | CI workload principal | Federated token/attestation matching repo, branch, environment |
| Platform executor | IaC/deployment runner | Operation authorization and scoped backend credentials |

A commit author does not automatically become a deploy principal. A bot permitted to call staging APIs does not automatically gain production rights. A merged PR does not prove the data owner approved deleting a database if the deployment plan contains destructive changes.

### Workload identity federation

A sound flow:

1. The CI runner obtains a workload assertion from an organization-trusted issuer.
2. The platform API/broker verifies issuer, audience, subject, repository/project, ref, workflow, environment, and supported claims.
3. The control plane maps that principal to `deployment.request` on the matching service/environment.
4. Planning and policy run against the pinned revision/artifact.
5. Approvals, if required, are checked independently.
6. Workers execute using dedicated infrastructure identities—never the commit author's PAT.

~~~yaml
# Illustrative trust policy, not native syntax for any CI or provider
apiVersion: platform.example.org/v1
kind: AutomationRequestPolicy
metadata:
  name: invoice-api-deploy
spec:
  allowedIssuers: ["https://ci.example.org"]
  allowedSubjects:
    - "repo:team-billing/invoice-api:environment:staging"
  audience: platform-api
  permissions:
    - action: deployment.request
      scope: environment://billing/invoice-api/staging
  disallow:
    - production-direct-execution
  require:
    - approved-artifact-reference
~~~

**Never trust repository/branch names in arbitrary caller JSON.** The broker must read them from identity tokens/attestations issued by a trusted CI provider under configured semantics. Block forks, untrusted pull requests, or arbitrary reusable workflows from claiming production privileges.

### Never tie CI to an employee account

A pipeline running on an engineer's personal access token can persist after they switch teams or lose privileges—or break deployments the day they leave. Use an automation principal with team ownership, explicit scope, credential lifecycle, auditing, and independent revocation.

## 15. Application resource usage is a separate layer

Once a worker provisions a database, `invoice-api` needs to connect using a workload identity. **A developer's permission to request a database** differs from **runtime permission to read/write data**.

### Concrete permission examples

| Principal | Permission | Scope |
|---|---|---|
| `user://org/u-73` | `resource.provision.request` | `invoice-api` staging |
| `worker://platform/db-provisioner` | `operation.execute` | Approved DB ops in permitted tenants |
| `cloud-role://provisioner/staging` | Create DB, configure IAM, backups per policy | Matching resource/account scope |
| `workload://billing/invoice-api/staging` | Connect to DB, read/write designated schema | One database and its schema |
| `user://org/data-approver-5` | `operation.approve` | Data-bearing operations per policy |

**Never reuse the same service account to both provision databases and run the production application.** Provisioning credentials carry configuration rights far broader than runtime workloads ever need.

### Identity bindings in the catalog do not auto-grant permissions

The service catalog might declare:

~~~yaml
serviceRef: service://billing/invoice-api
environment: staging
dependencies:
  - resourceRef: database://billing/invoice-api/staging/invoices
    accessProfile: read-write-app
~~~

This is illustrative metadata / desired binding. It is neither proof that a running process is `invoice-api` nor an already-effective IAM policy. An **identity controller** must validate the runtime principal's provenance, scope, and data-owner policy, create the access binding, and observe actual state.

A `serviceRef` or `accessProfile` may be requested from a template, yet **clients must never pick another workload** to steal its data access.

### Separating `connectionRef` from secrets

The portal can return a connection reference, endpoint, or `secretRef`; only components holding proper permissions may resolve the underlying secret or credential. Catalog viewing rights are never sufficient to fetch database passwords, encryption keys, or raw Terraform state.

## 16. Shared resources: a service's requester does not own the target

An application may consume a shared queue, network, or database owned by another platform team.

For example, team billing wants `invoice-api` to read data from `customer-profile-db` owned by `data-platform`.

### Two sides of authorization

1. **Source service:** is the requester permitted to modify dependency/access requirements of `invoice-api`?
2. **Target shared resource:** does `data-platform` permit a read-only binding to the database given data classification, residency, and consumer policies?

~~~mermaid
flowchart LR
    BILLING["Team billing"] -->|owns| SERVICE["invoice-api"]
    DATA["Team data-platform"] -->|owns| DB["customer-profile-db"]
    REQUESTER["Billing developer"] -->|requests access for| SERVICE
    SERVICE -->|consumer relationship| DB
    POLICY["Data owner authorization"] -->|allows binding only| ACCESS["Runtime access grant"]
    ACCESS --> DB
    WORKER["Identity binding controller"] -->|applies approved grant| ACCESS
~~~

A worker may hold technical permissions to create IAM bindings, yet **must not grant access solely because the requester owns the source service**. Target owner/policy must still approve. A consumer permitted to remove its own connection binding has no right to delete a shared DB serving other consumers.

### APIs must verify nested targets

~~~json
{
  "sourceServiceRef": "service://billing/invoice-api",
  "targetResourceRef": "database://data-platform/customer-profile-db",
  "accessProfile": "read-only",
  "ownerTeam": "billing"
}
~~~

A client-supplied `ownerTeam` holds zero authority. The API resolves both source and target from registries with provenance. The worker checks that **the operation and approval match the exact target** before using credentials to create the binding.

## 17. Multi-tenancy and executor permission boundaries

An IDP may serve multiple business units, accounts, regions, or tenants. A shared worker must never become a bridge across boundaries.

### Three scopes that must align

- **Principal scope:** which tenant does the requester belong to, and on which resources may they submit requests?
- **Operation scope:** which target/capability/environment/tenant and plan were verified?
- **Executor scope:** which worker/role/cloud account is permitted to execute that exact operation?

If a requester belongs to tenant A, an operation targeting tenant B is valid only through an explicitly authorized cross-tenant workflow. Otherwise, block it at the API and worker/broker—do not merely hide the resource in the portal.

### Common pitfalls

| Mistake | Consequence | Mitigation |
|---|---|---|
| Group mapping by name `developers` | Tenant B's role granted to tenant A principal | Group ID + issuer/tenant |
| Worker reads `accountId` from request | Writes resources into another production account | Trusted server-side account mapping |
| One admin key across multiple tenants | Worker bug impacts all tenants | Separate roles/accounts, scoped broker |
| Client-selectable state key | Reads/modifies another team's state | State workspace ownership + backend RBAC |
| Owner matched by string prefix | Confuses `billing` and `billing-legacy` | Stable resource graph, typed identities |
| Queue message leaks tenant target | Unauthorized worker claims the job | Queue ACLs, claim policies, tenant-scoped workers |
| Shared logs without authorization | Leaks another tenant's policies/plans/creds | Audit/log ACLs, redaction, partitioning |

### When shared workers are unavoidable

A shared worker pool can save costs if workload isolation is strictly enforced: restricted worker service identities, tenant/capability-aware operation claims, per-job brokered credentials, sandboxes with ephemeral filesystems, zero shared long-lived keys, and isolated inventories and logs. Alternatively, maintain dedicated worker pools by environment or risk tier.

**Never compromise tenant isolation simply because queue messages look identical.**

## 18. Permission changes while an operation is waiting

An operation submitted through the portal may wait for hours in `AwaitingApproval`, `Queued`, or `WaitingForLock`. During that time:

- The requester leaves the company, switches teams, or loses roles.
- The service changes owners.
- The approver loses entitlements.
- Security rules tighten.
- The resource acquires retention or a legal hold.
- The plan goes stale due to state changes.
- Workers rotate to newer identities or capabilities.

### Initial authorization vs. current execution authority

**Request-time AuthZ** answers “was this person allowed to submit the request at T0?”—it is historical evidence. **Pre-apply authorization** answers “is this operation still permitted to execute at T1 under current policy?”

Decisions may vary by action category:

| Operation | When requester switches teams | Policy example |
|---|---|---|
| Side-effect-free preview | Can expire and require re-login | TTL/visibility |
| Unstarted staging create | May cancel or transfer to new owner | Reauthorize owner/service |
| Deployment approved by release owner | May proceed if independent approval remains valid | Approved delegation |
| Production database deletion | Typically requires strict rechecks | Owner, data policy, plan, approver |
| Scheduled incident recovery | Depends on incident grant and operator role | Time-bounded emergency process |
| Long-running data migration | Do not auto-rollback when requester leaves | Audited operational ownership transfer |

**There is no universal rule that every job must abort if the requester loses rights**, nor should initial approval act as permanent authority. Policy must define when access stays tied to *user rights* versus transitioning to an *independently owned workflow*, with clear revalidation points.

### TOCTOU: time of check differs from time of use

~~~text
09:00  Requester holds billing maintainer role; generates plan.
09:03  Plan P1 approved by valid reviewer.
09:06  Service ownership transfers to team payments.
09:08  Worker claims old operation.
09:09  Worker detects changed owner/policy/plan context.
09:10  Per policy: Reauthorize / Replan / Block / Transfer owner.
~~~

Never modify a plan and silently apply it under an old approval. Requests may need re-previewing and re-approval; workers must surface clear reasons and recoverable statuses.

## 19. Identity rotation, TTLs, and backend permission revocation

Execution authority cannot be secure if it depends on non-expiring credentials. Yet long-running operations must not break mid-flight due to token expiry without a controlled continuation mechanism.

### Sound credential lifecycle

1. Worker starts with a service identity issued by a trusted runtime.
2. Upon claiming an eligible operation, it requests a scoped provider grant.
3. The broker checks lease, operation phase, target, plan, and policy.
4. Credentials carry an appropriate TTL; keys/tokens never appear in logs, queues, or catalog.
5. If an operation outlives the TTL, renewal/token exchange must revalidate workflow state.
6. If the operation is canceled or revoked, **halt new credential issuance** and revoke active sessions where the backend supports it.
7. Where instant token revocation is unsupported, enforce short TTLs, tight scopes, and monitor residual side effects.
8. Post-apply, credentials expire or are revoked as supported, and the runner sandbox is cleaned.

### Limits to understand

- Deleting an IDP role binding does not automatically revoke **every issued cloud session token**.
- Disabling an employee in the IdP does not necessarily cancel an operation already authorized under an independent policy.
- Rotating a runner secret does not rewrite audit attribution for past operations.
- Revocation may combine short token expiry, provider session controls, broker denylists, and operation cancellation.
- Not every credential supports resource-level conditions or operation IDs; disclose limits and contain blast radius by other means.

### When credentials expire mid-apply

Workers must distinguish credential expiration from authorization denial. If the provider created part of a resource before the token expired, never assume “permission denied” means zero changes happened. Query actual state using an appropriate observe identity, record checkpoints, and plan recovery.

## 20. Emergency privileges and break-glass must not make executors permanent admins

During an IdP outage or stuck provisioning state, operators may need special privileges to recover. This path must be **separated from ordinary developer permissions**.

### A controlled emergency operation

~~~yaml
apiVersion: platform.example.org/v1
kind: EmergencyOperation
metadata:
  operationId: emergency-op-19
spec:
  incidentRef: incident://platform/INC-019
  requestedBy: user://org/oncall-12
  authorizedBy: user://org/incident-manager-3
  targetRef: state://billing/invoice-api/production
  allowedActions:
    - state.inspect
    - operation.recover
  validUntil: "2026-12-01T11:00:00Z"
  reason: Restore provisioning after verified runner crash
status:
  phase: Approved
  executionIdentityRef: worker://platform/recovery-runner
~~~

This is an illustrative example. `authorizedBy` must come from a trusted approval workflow, never a user request field. Emergency grants should include:

- Owner, incident ID, and business/technical justification.
- Verified operator principal with step-up auth when policy requires.
- Narrow privileges, explicit scope, and expiration.
- Independent approval or dual control commensurate with risk.
- Audit trail, alerts, and post-incident review.
- Revocation of credentials/grants post-incident and side-effect reconciliation.

An IaC `force-unlock` must verify the prior writer is no longer running. Emergency privileges must never quietly permit `destroy` on a data-bearing database simply to tidy up state.

### IdP outages and automation

If the employee IdP goes down, running runtime workloads should not automatically lose database access if they use properly designed independent runtime identities. Platform operations need recovery procedures governed by organizational policy—never disable service-to-service authentication or hard guardrails system-wide.

## 21. Full auditing: requester and executor differ, yet share one chain of accountability

A provider log stating “cloud role `platform-provisioner` created bucket X” proves **who called the cloud API**, yet fails to answer who requested it, who approved it, and why.

### Standard audit chain

~~~text
authenticatedPrincipalRef + authnEventRef
  -> requestId + requestedAction + serviceRef + environmentRef
  -> requesterAuthorizationDecisionRef + policyVersion
  -> planRef + planDigest + risk/impact summary
  -> reviewerRef + approvalRef + approval policy/version
  -> operationId + queueEventId + workerClaimVersion
  -> executorServiceRef + providerRoleSessionRef
  -> providerOperationRef + actual resource IDs
  -> observedConditions + final catalog inventory
~~~

### Fields to keep distinct

| Field | Question answered |
|---|---|
| `requestedBy` | Who initiated the workflow? |
| `requestSource` | Which portal/CLI/CI/GitOps channel submitted it? |
| `approvedBy` | Who approved, and under what rights? |
| `authorizedForExecutionBy` | Which decision/engine confirmed the operation eligible? |
| `executedBy` | Which worker/service principal ran it? |
| `assumedRole/credentialRef` | Which provider identity was used? |
| `targetRef` | Which logical resource was affected? |
| `planDigest` | Which exact diff was approved? |
| `observedOutcome` | What did the backend create/modify/delete, and which conditions passed? |
| `recoveryOwner` | If failed, which team owns follow-up? |

Never put just `actor=user-73` across the entire chain, as that hides the actual privileged worker/broker. Conversely, logging only `actor=terraform-runner` obscures business accountability.

### Protecting audits and personal data

Audits must not store raw access tokens, refresh tokens, session cookies, passwords, Terraform state, secrets, or sensitive details beyond investigative need. Use opaque references, correlation IDs, and role-scoped audit read access. Retention, protection, and deletion of personal data must follow policy and applicable law.

**Audits are not absolute “non-repudiation” proof** if privileged actors can edit the event source or storage. Enforce access controls, append-only/tamper-evident mechanisms, and cross-checks against provider logs based on risk.

## 22. Partial failures, retries, and compensation still require authorization

An operation can fail after causing side effects. For instance, a worker creates a database and private endpoint, then crashes before updating inventory. If the queue redelivers the job and the worker blindly restarts from scratch, it might create a duplicate database or misconfigure networking.

### Safe retry rules

1. Stable job/operation IDs and idempotency keys generated by the control plane.
2. Workers claim one operation version atomically to avoid concurrent applies.
3. Query the provider to distinguish not created, partially created, and completed.
4. Revalidate permissions, policies, plans, and leases for remaining steps.
5. Never silently alter targets or plans just to make a retry succeed.
6. Record checkpoints and actual physical resource IDs.
7. If the outcome remains Unknown, transition to `RecoveryRequired` with clear runbooks and owners.
8. Bound retry counts and route to an ACL-protected DLQ/quarantine with minimal payloads.

~~~mermaid
flowchart TD
    E["Worker receives operation"] --> CLAIM{"Atomic claim eligible?"}
    CLAIM -->|No| STOP["Skip / inspect"]
    CLAIM -->|Yes| CHECK["Pre-apply authorization and plan integrity"]
    CHECK -->|Fail| BLOCK["Blocked or replan"]
    CHECK -->|Pass| OBS["Observe provider and checkpoints"]
    OBS --> DONE{"Already applied?"}
    DONE -->|Yes| VERIFY["Verify and record outcome"]
    DONE -->|No| APPLY["Apply remaining approved actions"]
    APPLY --> VERIFY
    APPLY -->|Unknown/partial| RECOVERY["RecoveryRequired + owner runbook"]
    VERIFY -->|Conditions met| READY["Ready"]
    VERIFY -->|Unmet| RECOVERY
~~~

A multi-provider operation is not an ACID transaction; compensation can cause destructive side effects. **Compensation/rollback permissions must be evaluated against current resources and data**—never let a worker delete anything it just created to “cleanly recover” without authorization.

### Distinguishing failure causes

| Error | Real cause | Never resolve by |
|---|---|---|
| `REQUESTER_NOT_AUTHORIZED` | Human/CI lacks target entitlement | Granting runner admin |
| `WORKER_NOT_AUTHORIZED` | Worker wrong tenant/capability/operation | Bypassing broker checks |
| `PLAN_STALE` | State/desired revision changed | Reusing old approval for new plan |
| `CREDENTIAL_EXPIRED` | Provider session expired | Using unbounded long-lived keys |
| `PROVIDER_QUOTA` | Backend out of quota | Switching region against residency |
| `EXECUTION_UNKNOWN` | Timeout after side effects | Blindly retrying create without reconciliation |
| `VERIFICATION_FAILED` | Resource fails conditions | Reporting Ready on HTTP 200/202 |
| `POLICY_RETENTION_DENY` | Data not eligible for deletion | Force-destroying via emergency role |

Accurate classification lets APIs and CLIs display actionable remediation and lets platform teams measure real developer friction instead of blaming everything on login or IAM bugs.

## 23. Threat model: what happens when requester and executor rights are mixed?

When evaluating IDP architecture, ask not only “is the user logged in?” but “can an attacker trick a privileged component into **executing something that user is not allowed to request**?”

| Risk | Scenario | Mitigation |
|---|---|---|
| **Confused deputy** | API lets requester pick raw cloud resource ID; admin worker obeys | Per-resource AuthZ, trusted operations, scoped roles |
| **Principal spoofing** | Client sends `requestedBy=platform-admin` | Derive principal from verified token/session |
| **Owner spoofing** | Template sets `ownerTeam=security` to gain rights | Verified ownership edges and transfers |
| **Provider role injection** | Request includes `cloudRole=organization-admin` | Broker picks roles by capability/operation, never client input |
| **Token substitution** | Human ID token sent to cloud APIs | Validate token audience/type; proper service identity exchange |
| **Replay/cancel bypass** | Queue redelivers a Canceled job | State machine, operation generation, atomic claims |
| **Approval forgery** | User supplies `approvedBy` | Approval service with AuthN, AuthZ, SoD |
| **Plan substitution** | Approving staging DB, applying prod DB | Digest + exact target + state revision + recheck |
| **Stale privilege** | User switches teams while job waits | Pre-apply reauthorization/delegation policy |
| **Credential theft** | Long-lived admin key in worker image/logs | Workload federation, short TTL, secret isolation |
| **Cross-tenant execution** | Worker A claims tenant B's job | Tenant-scoped claims, provider account partitioning |
| **Service account overreach** | Provisioner worker reads production data | Separate executor vs. runtime/data roles |
| **CI trust confusion** | Fork PR spoofs main branch | Verify CI issuer, subject, repo/ref/environment |
| **On-behalf-of misuse** | API A access token forwarded to API B | Audience-specific exchange/delegation |
| **IaC state privilege escalation** | Client picks another team's state path | State ownership, backend RBAC, fixed mapping |
| **Hard guardrail bypass** | Reviewer clicks Approve despite active legal hold | Policy denials independent of approvals |
| **Partial failure cleanup** | Rollback worker deletes newly written data | Compensation policy and recovery review |
| **Log-based leakage** | Queue stores refresh tokens or cloud keys | Redaction, log ACLs, data minimization |
| **Insufficient provenance** | Cloud audit shows shared role without operation ID | Correlated requester/approver/executor/provider evidence |

### Three decisive architectural tests

**Test 1:** A staging-only user sends a request specifying a production target in path, body, or nested fields. Both API and worker must reject before any provider side effects occur.

**Test 2:** An attacker can publish to a queue without authority to create valid operations. Workers must reject forged or replayed jobs even with valid-looking `operationId` values.

**Test 3:** A worker loses a credential and requests another. The broker must verify **the operation remains eligible** rather than issuing a new credential simply because the worker's service account is valid.

Never stop at asking “is there auth middleware?” Verify **protection across every hop from request to cloud side effects**.

## 24. Rollout roadmap for separating identities on an existing IDP

An early platform may let the portal run Terraform directly with a shared cloud admin key. Separating identities must happen incrementally to avoid disrupting developers or live resources.

### Phase A — Inventory execution paths

- List portal, CLI, CI/GitOps, webhooks, admin tools, manual scripts, and internal APIs.
- Identify every source principal, target resource scope, cloud role, and secret store.
- Locate client-controlled fields like `role`, `accountId`, `resourceId`, and `approvedBy`.
- Inventory IaC state backends, locks/workspaces, module versions, and owners.
- Document endpoints with **side effects**, including test resource creation and rollbacks.
- Find jobs running under personal access tokens or shared admin credentials.

**Output:** Principal–action–resource–executor matrix and list of bypass paths to close.

### Phase B — Define product permissions and operation contract

- Separate `request`, `approve`, `execute`, and `runtime access` permissions.
- Standardize `resourceRef`s, service ownership, and environment scopes.
- Define operation IDs, immutable intent, plan digests, policy versions, approval refs, and observed states.
- Restrict queues to operation references—no raw commands or secrets.
- Protect operation store fields with server-side ownership/authorization.
- Separate reading plans/state/secrets from viewing catalog metadata.

**Output:** API contract and state machine backed by wrong-role/wrong-scope tests.

### Phase C — Worker identities and scoped credentials

- Authenticate workers with trusted workload identity instead of shared keys.
- Partition worker pools or role scopes by risk tier/tenant/capability as needed.
- Integrate a credential broker/STS or time-bounded secret issuance.
- Migrate from shared long-lived cloud admin keys to narrow capability roles.
- Add atomic claims, idempotency, pre-apply revalidation, and observed provider verification.
- Run shadow/dual validation where useful, without letting shadow outputs trigger unreviewed side effects.

**Output:** Workers cannot create/modify/delete outside approved operations even when users call APIs directly.

### Phase D — Operations and revocation

- Track metrics for request authorization, worker claims, credential issuance, and denied operations.
- Link audits from requester through provider actions.
- Rehearse role revocation, worker credential rotation, IdP outages, and partial failures.
- Verify emergency operations cannot break hard guardrails.
- Periodically review effective IAM permissions and privilege creep.
- Publish runbooks and developer access-request docs.

**Output:** Identity separation operated as a product capability rather than a one-off token swap.

### Changes requiring special care

When altering a worker's cloud role, existing resources may still require legacy permissions to update, delete, or read state. Do not revoke credentials blindly and lock the platform out of managing live infrastructure. Prior to cutover, test import/read/plan/modify/delete in a sandbox, ensuring controlled break-glass access and clear rollbacks.

## 25. API test matrix for requester permissions

API testing must prove **what can and cannot become an operation**, not merely whether buttons render in the portal.

| Case | Requester | Action/target | Expected result |
|---|---|---|---|
| A01 | No token | Create staging storage | Unauthenticated; nothing enqueued |
| A02 | Wrong issuer/audience token | Request production DB | Rejected; no privileged operation created |
| A03 | Billing user | Create billing staging storage | `AllowRequest` if policy valid |
| A04 | Billing user | Create analytics resource | Deny/hide target |
| A05 | Staging maintainer | Delete billing production DB | Deny or request-only per role; no execute |
| A06 | Billing viewer | GET raw Terraform state | Deny sensitive artifact |
| A07 | Caller alters `ownerTeam` in body | Claim new service owner | Grants no permissions |
| A08 | Caller sends `approved=true` | Production delete | Not treated as approval |
| A09 | Human token meant for another app | Platform API request | Rejected for wrong audience |
| A10 | Developer requests beyond quota | Valid request permissions | Policy block or quota workflow |
| A11 | Developer requests public bucket for financial data | Valid requester role | Hard guardrail denial |
| A12 | Source service maintainer | Access shared database | Requires target owner policy |
| A13 | Caller alters nested `targetRef` | Bind to another tenant's resource | Deny nested target |
| A14 | Approver with wrong scope | Approve production plan | Approval denied |
| A15 | Requester self-approves | Own protected delete | SoD denial when policy requires |
| A16 | Deactivated user with live session | New request | Rejected on active status |
| A17 | User permitted to view plan | GET secret value | Permitted only with dedicated entitlement |
| A18 | CI identity for wrong repo/ref | Deploy production | Denied by trust and release policy |
| A19 | User with valid role | Update resource under legal hold | Action-appropriate guardrail block |
| A20 | User retries same idempotency key | Create staging | Returns existing operation without duplicating |

### Bypassing-UI test examples

~~~text
test "staging user cannot drive privileged executor into prod":
    principal = validUser(role="staging-maintainer", team="billing")
    token = issueApiTestToken(principal)
    target = inventory.testResource("billing", "production", "orders-db")

    response = http.DELETE("/v1/resources/" + target.id, token)

    assert response.isDeniedOrRequestOnly()
    assert operationStore.noEligibleDeletion(target.ref)
    assert providerSpy.noDeleteCall(target.providerRef)

test "user cannot grant self approval with payload fields":
    response = api.requestProductionDelete(
        validRequester,
        body={resourceRef: target.ref, approved: true,
              approvedBy: "security-admin"}
    )

    assert not operationStore.hasTrustedApprovalFromRequestBody(response)
    assert providerSpy.noDeleteCall(target.providerRef)
~~~

This pseudocode assumes a test harness with `providerSpy`; it is not standalone runnable code. **Verify zero side effects**, because a flawed API might return 403 after already enqueueing work for a background worker.

## 26. Worker identity and execution test matrix

An API with strong AuthZ remains unsafe if workers can be tricked by forged messages, cross-tenant claims, or swapped plans.

| Case | Worker/operation condition | Correct behavior |
|---|---|---|
| W01 | Worker lacks valid service identity | Reject claim and broker request |
| W02 | Storage worker attempts DB operation | Reject capability mismatch |
| W03 | Tenant A worker reads tenant B operation | Reject cross-tenant claim |
| W04 | Operation ID does not exist | Zero provider calls; quarantine per policy |
| W05 | Operation `AwaitingApproval` | Do not apply |
| W06 | Operation `Cancelled` | Never replay despite stale Ready queue event |
| W07 | Operation `Succeeded` | Duplicate delivery does not apply again |
| W08 | Stale message generation | Detect stale/version mismatch |
| W09 | Approval for P1, op holds P2 | Reject plan substitution |
| W10 | Desired revision changed post-approval | Replan/re-approve per policy |
| W11 | Requester switched teams before apply | Reauthorize or verify approved delegation |
| W12 | Resource changed owner/data class | Re-evaluate policy/preconditions |
| W13 | Worker requests out-of-scope admin role | Credential broker denies |
| W14 | Credential expired mid-apply | Reconcile state, refresh if eligible |
| W15 | Cloud API times out post-create | Detect existing resource, idempotent recovery |
| W16 | Two workers claim same operation | One valid atomic claim; no double apply |
| W17 | New hard guardrail published | Do not apply against current policy |
| W18 | Worker alters target physical resource | Broker/provider guardrails block |
| W19 | Rollback attempts deleting newly written data | Compensation policy blocks/requires review |
| W20 | Provider returns HTTP 202 | Never Ready before observed verification |
| W21 | DLQ receives poisoned message | No secrets leaked; bounded retries/alerts |
| W22 | Worker compromised / old key leaked | Rotate/revoke, contain blast radius, full audit |

### Concurrency and provider side-effect test

~~~text
parallel(
    workerA.consume({operationId: "op-271", generation: 3}),
    workerB.consume({operationId: "op-271", generation: 3})
)

assert operationStore.claimCount("op-271") == 1
assert providerSpy.noUnauthorizedResourceChanges()
assert operationStore.hasRecoveryOrTerminalStatus()
~~~

Do not promise exactly-once merely because the queue uses atomic claims. Distributed systems face timeouts and crashes after side effects; **idempotency and reconciliation** must encompass backend state.

### Safe testing

Use sandbox resources, identity fixtures, and fake providers for negative tests; never create production data or run production deletes to test permissions. For sandbox provider rights, inspect the exact actions/accounts/resources the live credential permits—not just role names in code.

## 27. End-to-end scenario: a production database provisioning request

Assume an organization has:

- Team billing owning `service://billing/invoice-api`.
- Developer An holding `resource.provision.request` on the service, including submitting production requests without direct execution rights.
- Data owner Binh authorized to approve production database plans per policy.
- Worker `db-provisioner` permitted to process relational-database operations for specific tenants.
- Runtime workload `invoice-api/prod` needing read/write access to the database once provisioned.
- A provider offering a managed database service with backup/identity integration matching verified profiles.

### Step 1 — Human request

An signs in via SSO and requests the database:

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceRequest
metadata:
  name: invoice-ledger
spec:
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/production
  capabilityRef: relational-database/production-standard@v1
  requirements:
    privateConnectivity: true
    backupProfile: production
    dataClass: financial
~~~

The API authenticates An and checks her role on that exact service. Planning and action policy determine the change needs approval; the operation enters `AwaitingApproval`. **No cloud DB is created simply because An holds a session.**

### Step 2 — Independent approval

Binh signs in with his own identity, verifies his data-approver role, and inspects plan/diff, backup, network, cost, and risk; approval binds to the digest/target. An cannot pass `approvedBy: Binh` via the API to fake an approval event.

### Step 3 — Worker picks up the job

The queue delivers `operationId`. The worker uses **its own service identity** to claim the operation and verify role/capability/tenant, approval, policy, plan, and state revision. It never touches An's SSO token or borrows Binh's session.

### Step 4 — Credentials and apply

The broker issues a scoped provider identity to the worker in the right account/region with a bounded TTL. The worker applies the approved plan, polls provider progress, and persists results. Cloud audit logs record the provider role session; platform audits connect it to the operation and both human principals.

### Step 5 — Runtime binding and readiness

The identity controller binds `invoice-api/prod` to the DB access profile. The application principal can connect and read/write only what it needs, without create/delete database rights. The IDP marks Ready only once database, network, backup, and access bindings are observed to satisfy conditions.

### Step 6 — An switches teams before apply

If An transfers from billing to analytics after Binh approved yet before the worker claims the job, the control plane must decide per policy:

- Cancel/require re-approval because the requester lost entitlements?
- Or allow billing's authorized service owner to take over the operation while keeping the valid approval?
- Did the plan change due to owner, identity, or policy updates?

Never skip this check and treat an old AuthZ decision as a permanent pass.

### Outcome table

| Principal | Permitted to do | Not automatically allowed to do |
|---|---|---|
| An | Request DB on service within request-time scope | Directly apply in cloud or self-approve |
| Binh | Approve exact DB plan with valid entitlement | Use approval rights to read all DB data |
| Worker | Claim/apply an authorized operation | Change DB target or bypass approvals |
| Scoped cloud role | Execute necessary backend APIs within scope | Arbitrary actions outside grant |
| `invoice-api` workload | Connect and manipulate data per profile | Administer DB instance or network |
| Catalog/observer | Reflect verified status | Invent permissions from unverified owner labels |

**Key takeaway:** Any resource can be traced from *business justification* to *executing identity*, while privileges at every layer stay bounded and independently governed.

## 28. Design exercise: fixing a pipeline sharing a cloud admin token

A legacy IDP was implemented as:

~~~text
POST /platform/create-resource
    user = decodeJwt(request.header.Authorization).email
    if user.endsWith("@company.example"):
        queue.send(request.body)

worker:
    job = queue.receive()
    cloudAdminKey = readGlobalSecret("prod-cloud-admin")
    cloud.createResource(job.accountId, job.resourceType, job.parameters)
~~~

### Tasks

1. Identify at least six missing security checks/trust boundaries: token validation, resource ownership, tenant/account selection, queue trust, admin credentials, policy, auditing, and planning.
2. Define `resource.provision.request` scoped by service/environment, separated from execution permissions.
3. Design an operation schema with immutable intent, plan digest, generation, approval refs, and observed state.
4. Convert queue messages to operation references; block users from publishing forged jobs.
5. Design worker authentication and atomic claims by tenant/capability.
6. Propose how to issue short-lived provider identities by target/backend.
7. Where the provider lacks resource-level roles, how should accounts/projects or scopes be partitioned?
8. Design the pre-apply check when a requester's role was revoked.
9. Explain how CI requesters differ from human requesters.
10. Design audit fields capturing requester/approver/worker/cloud session without logging tokens.
11. Handle worker crashes after creation and duplicate queue deliveries without creating a second resource.
12. Write negative tests proving swapped `accountId`/target or `approved=true` yields zero side effects.

### Solution guide

**API:** use a vetted library verifying JWT/access tokens for issuer, audience, signature, and expiry; map stable principals; resolve service/environment/account from authoritative inventory; check roles and action policies; plan; persist trusted operations.

**Operations:** carry platform-chosen `targetRef` and implementation, never arbitrary client `accountId` values. Approvals are independent events bound to digest/target/expiry, not client booleans.

**Queue/worker:** transmit only operation ID/generation; workers authenticate service identity, load the operation, claim atomically, run pre-apply revalidation, and obtain scoped credentials from the broker. Cloud permissions never go straight to requesters.

**Post-apply:** observe provider state, update inventory/catalog and audits. If outcomes are unknown, mark `RecoveryRequired` and reconcile before retrying.

**Testing:** use fake providers or sandboxes, asserting invalid callers create zero eligible operations and providers receive zero commands. Specifically test tenant A users choosing tenant B accounts/targets, replaying canceled events, and workers presenting expired or wrong-tenant identities.

## 29. Measuring permission separation and developer experience

Clean separation of principals and credentials lowers risk, yet if workflows become confusing and unexplainable, developers will route around them via the cloud console. Measure both security and self-service velocity.

| Metric | Interpretation | Signal to investigate |
|---|---|---|
| **Authorized request completion** | Share of valid requests served along paved roads | Users forced to ask for out-of-band cloud admin |
| **Time to authorized execution** | From valid request until operation becomes `Eligible` | Role/approval bottlenecks |
| **Worker claim latency p95** | Time from `Eligible` to worker claim | Queue/pool congestion |
| **Pre-apply reauthorization failures** | Operations stopped due to changed roles/owners/policies | Stale rights or overly long approval waits |
| **Credential issuance success/latency** | Broker/STS issuing grants on time | Identity federation outages |
| **Overprivileged executor findings** | Provider roles broader than operations need | Reduce blast radius |
| **Cross-tenant attempts blocked** | Claims/requests/grants rejected for wrong tenant | Mapping bugs or probing |
| **Job replay/duplicate rate** | Repeated messages, stale generations | Idempotency/reliability |
| **Unattributed cloud actions** | Provider events unlinked to any operation | Audit gaps, out-of-band changes |
| **Credential age/rotation coverage** | Share of long-lived secrets eliminated/rotated | Long-lived secret debt |
| **Revocation propagation** | From permission loss until PEP/broker blocks new grants | Excessive lag creates stale privilege |
| **RecoveryRequired rate/time** | Share of partial ops and time to reconcile | Backend failure handling |
| **Verified readiness latency** | From apply until observed conditions Ready | Adapter/policy quality |
| **Developer access support tickets** | Tickets due to role, approval, or credential issues | Unclear UX and contracts |

Exact targets must be rooted in organizational data. A rising `credential issuance denied` rate can be good news if the broker is stopping out-of-scope calls; analyze by reason code rather than relaxing checks to boost numbers.

### Segment metrics to avoid hiding flaws

Slice metrics by capability, provider/backend, environment, tenant, identity type (human/CI/worker), risk tier, and owner team where permitted. A high overall request success rate can hide the fact that every production job still falls back to an admin credential for lack of proper broker roles.

**Never treat successful user logins as the sole KPI for identity design.** What must be proven is **accurate request permissions, minimal execution permissions, safe resources, and smooth self-service experience**.

## 30. Acceptance checklist: requesters and executors hold distinct permissions

- [ ] Request, approve, execute, and runtime access are explicitly defined as separate permissions.
- [ ] API derives requester from verified AuthN, never trusting client-supplied `requestedBy`.
- [ ] Human and CI tokens are verified for issuer, audience, signature, type, and lifetime.
- [ ] Internal principal IDs are stable; email is never the sole key for permissions or audits.
- [ ] Service catalog ownership and team memberships resolve from authoritative sources.
- [ ] Requesters are authorized on exact action, `resourceRef`, tenant, service, and environment.
- [ ] Nested/source/target refs are all checked when operations touch multiple resources.
- [ ] Action policies evaluate quota, data class, region, network, backup, retention, and destructive risk.
- [ ] Clients cannot inject `accountId`, `providerRole`, `approvedBy`, or execution phase to escalate privileges.
- [ ] Approval events verify reviewer AuthN/AuthZ, plan digest, scope, TTL, and SoD when required.
- [ ] Operation store holds immutable intent and state machines protected by server-side authorization.
- [ ] Queues pass only minimal operation references/generations—no raw tokens, secrets, plans, or commands.
- [ ] Workers hold service identities and claim rights scoped by tenant/capability/operation.
- [ ] Atomic claims, leases, versioning, and idempotency block duplicates, replays, and out-of-order jobs.
- [ ] Workers never derive execution authority from untrusted queue payloads.
- [ ] Pre-apply revalidation handles requester deactivation, owner transfers, and policy/plan/state shifts.
- [ ] Policy specifies when workflows transfer ownership independently of the original requester.
- [ ] Credential broker issues grants based on trusted operations and current entitlements.
- [ ] Provider credentials are scoped by role/account/project/resource/TTL where backend supports.
- [ ] Backend IAM limitations are documented and mitigated with isolation and extra guardrails.
- [ ] Human SSO access tokens are never reused as worker cloud admin credentials.
- [ ] CI/GitOps automations use dedicated workload principals verifying issuer/repo/ref/environment.
- [ ] Employee PATs are not used as default platform credentials for production pipelines.
- [ ] Runtime workload principals receive separate access bindings without provisioning admin rights.
- [ ] Shared resource consumers do not automatically become target owners/administrators.
- [ ] Remote IaC state, plans, secrets, queues, logs, and audits have dedicated ACLs, retention, and secret handling.
- [ ] Backend 202 or Terraform apply success never marks resources Ready prior to verification.
- [ ] Partial failures support reconciliation, safe retries, and authorized compensation when destructive.
- [ ] Emergency operations require incidents, independent authority, scope, TTL, alerts, and audits.
- [ ] Logs connect `requestedBy`, `approvedBy`, `executedBy`, provider role, and actual observed outcomes.
- [ ] API tests verify zero side effects when requesters lack sufficient rights.
- [ ] Worker tests cover wrong tenant, forged jobs, replays, stale plans, revoked roles, and credential overreach.
- [ ] Metrics track overprivileged roles, credential lifecycles, authorization, recovery, and DX.
- [ ] Developers see clear denial explanations and access-request paths instead of bypassing via cloud console.

### Conclusion

**Separating requester permissions from executing system identities** is an architectural principle of an Internal Developer Platform, not merely a role-naming convention. A user permitted to request a change **does not necessarily hold cloud permissions to execute it**; a worker holding cloud permissions **cannot thereby approve requests on its own**; and a provisioned workload **must not inherit provisioning privileges**.

A secure IDP requires **contextual requester authentication, service/resource-level authorization, protected operation intent, plan-bound approvals, independent worker authentication, short-lived scoped backend credentials, pre-apply revalidation, observed verification, and complete actor auditing**. When those are in place, developers retain frictionless self-service through the catalog, templates, and paved roads while technical power stays strictly bounded to authorized operations.
