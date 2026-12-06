# Enforcing Permissions at the API and Worker Rather Than Only Hiding UI Buttons

> **Chapter:** Identity and Access  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Product context:** An Internal Developer Platform (IDP) helps developers create services from templates, discover the service catalog, request compute/network/storage, and deploy along paved roads via portal, CLI, GitOps, or self-service APIs. The platform must protect operations that cause real infrastructure side effects, not merely adjust UI presentation.

## 1. The problem: the Delete button was hidden, yet the resource was still deleted

A developer on the **billing** team opens the developer portal and views `invoice-api`. The portal calls the effective-permissions endpoint and determines the **Delete production database** button is not meant for this user, since they only hold staging rights. The button is hidden from the screen.

However, the developer can still open an HTTP client, invoke a custom CLI call, or tamper with requests from the browser:

~~~http
DELETE /v1/services/invoice-api/environments/production/resources/orders-db
Authorization: Bearer <valid-token-for-platform-api>
~~~

Suppose the backend only checks “user is logged in” and pushes the request onto a queue. A worker then picks up the job and uses powerful cloud credentials to delete the database. **The UI hid the button, yet the system still executed the unauthorized action.**

This is a classic **authorization enforcement** failure: the browser is an untrusted client; users can call APIs directly, swap resource IDs, tamper with payloads, or replay previously observed requests.

### Questions to answer

1. At the API, who is permitted to request this action on the specific resource?
2. Are policy guardrails or approvals required because production data is involved?
3. When the API returns HTTP 202 and enqueues the job, **who is responsible for verifying permissions before the worker executes**?
4. Does the worker ensure it executes **the exact approved operation**, or does it blindly trust arbitrary queue payloads?
5. If the requester transfers teams, loses permissions, or the resource changes owners while the job is queued, how is it handled?
6. When workflows invoke Terraform, Kubernetes, or cloud APIs, are execution permissions bounded and traceable?

### Learning objectives

After this lesson, learners will be able to:

- Distinguish **conditional UI visibility** from **API and worker permission enforcement**.
- Enforce authorization at object, action, tenant, environment, and resource levels.
- Design PEPs/PDPs across portal/API, control plane, queues, workers, and providers.
- Construct operation records and execution envelopes that prevent action tampering or target substitution.
- Handle shifting permissions, delayed jobs, replays/duplicates, stale approvals, and partial side effects.
- Separate human request permissions from privileged runners and workload credentials.
- Design security tests proving direct API/worker calls cannot bypass authorization.

## 2. Hiding buttons is UX; enforcing permissions is security

An application should tailor its interface to the user's current capabilities: showing Create only when permitted, explaining why Deploy is disabled, or suggesting the right reviewer role.

That **helps developer experience**, yet provides zero security boundary because:

- The browser is controlled by the user; JavaScript, local state, and outgoing requests can be modified.
- HTTP endpoints can be invoked by curl, Postman, CLIs, browser extensions, scripts, or custom clients.
- A hidden button does not prevent URL manipulation, swapping path parameters, or altering body fields.
- Roles or groups cached in the frontend may be stale or fail to reflect recent revocations.
- A request valid at preview time may no longer be valid at apply time.
- Workers and backends routinely run with service identities far more privileged than the requester.

**Principle:** Every side-effecting action must be checked at **server-side trust boundaries** and bound to the exact resource and action. The UI can consult the same policy to preview and explain, yet UI state is **never a license to execute**.

### Comparing three scenarios

| Scenario | UI | API | Worker | Correct outcome |
|---|---|---|---|---|
| Developer lacks prod delete rights | Hides or disables Delete | Rejects for that exact resource/action | No destructive job executed | Not deleted |
| Developer may request prod delete, needs approval | Shows Request deletion | Accepts request, builds plan/approval | Does not run without approval; revalidates pre-apply | `AwaitingApproval` |
| Developer holds staging compute rights | Shows Update | AuthN/AuthZ + policy + plan | Executes only the accepted operation | Apply then verify |

Notice: **the API may allow “requesting” without yet allowing “executing.”** Separate `resource.delete.request` from `resource.delete.execute` and enforce the corresponding approval rules.

## 3. Trust boundaries along the self-service path

~~~mermaid
flowchart TD
    USER["Browser / CLI / GitOps client"] --> EDGE["Gateway / BFF"]
    EDGE --> API["Platform API: authenticate + authorize"]
    API --> PDP["PDP: roles, ownership, policy"]
    API --> STORE["Operation store: immutable intent + state"]
    STORE --> QUEUE["Queue: operation reference only"]
    QUEUE --> WORKER["Worker: service authentication + revalidation"]
    WORKER --> BROKER["Credential broker: scoped execution"]
    BROKER --> TARGET["Terraform / Kubernetes / Cloud API"]
    TARGET --> OBS["Observe actual resource state"]
    OBS --> STORE
    STORE --> CATALOG["Catalog + status projection"]
    WORKER --> AUDIT["Audit trail"]
    API --> AUDIT
~~~

This diagram illustrates **logical responsibilities**, not a requirement that every box be a separate microservice.

### Role of each boundary

| Component | Mandatory responsibility | Never trust blindly |
|---|---|---|
| **Browser/CLI** | Display capabilities, capture requests | UI flags, client-supplied `userId`, `owner`, `approvedBy`, or resource IDs |
| **Gateway/BFF** | Verify session/token or configured proxy auth | Client-set `X-User` headers |
| **Platform API** | Authenticate principal, resolve target, object-level AuthZ, action policy | Browser permission claims or unverified resource references |
| **Policy Decision Point** | Decide using attribute provenance and versions | Stale or user-controlled groups/roles/owners |
| **Operation store** | Persist trusted intent, request revision, target, approval, state | Arbitrary request bodies after approval |
| **Queue** | Deliver work signals with controlled retries | Queue messages as sufficient proof of authority |
| **Worker** | Authenticate job source, verify operation, execution rights, and guardrails | Job payloads or service credentials as permission to delete anything |
| **Credential broker** | Issue appropriately scoped, short-TTL backend identities | User-supplied cloud roles or admin tokens |
| **Provider** | Enforce least privilege and report observed state | Exit-zero apply alone as proof of a safe resource |

There is no invariant that **“internal network = trusted.”** A worker calling internal APIs still requires service-to-service authentication, operation-level authorization, queue controls, and scoped backend permissions.

## 4. Separating AuthN, AuthZ, and action policy at the API

A valid request must clear three distinct questions:

1. **Authentication (AuthN):** Do the token/session match the expected issuer, audience, lifetime, and principal?
2. **Authorization (AuthZ):** Is the principal permitted to perform the action on the resolved resource/scope?
3. **Action policy:** Does the specific change satisfy guardrails for environment, quota, network, data, expiration, approval, plan, and state?

Example:

~~~text
AUTHN: PASS
  principal = user://org/u-73

AUTHZ: ALLOW_REQUEST
  action = resource.provision.request
  target = environment://billing/invoice-api/production
  role = service-resource-requester

ACTION POLICY: APPROVAL_REQUIRED
  dataClass = financial
  capability = managed-database
  reason = production-database-review

EXECUTION: NOT YET AUTHORIZED
  next = obtain approval for exact plan
~~~

**Successful SSO is not cloud admin privilege**; AuthZ `AllowRequest` is not `AllowExecute`.

Policy evaluation may live within the same authorization system rather than a separate service. Distinguishing these decision categories in the API helps classify errors and clarify accountability.

## 5. APIs verify the exact token type, not merely JWT payloads

Hidden buttons often accompany APIs that read `sub` or `groups` from a JWT without verifying it properly.

### For browsers/portals

If the portal uses a backend-for-frontend (BFF), the browser can hold a protected session cookie while the BFF validates the session and uses appropriate delegation/tokens to call the platform API. Cookies typically require `Secure`, `HttpOnly`, `SameSite`, CSRF defenses, and session timeouts by design.

If an API accepts bearer tokens, it must verify:

- **Issuer/tenant** belongs to the approved trust configuration.
- **Signature/algorithm/key** is valid per library configuration.
- **Audience** actually targets the platform API.
- **Expiration/temporal claims** are valid.
- **Token purpose/type/scope** matches the endpoint.
- **Principal** maps to a stable internal identity whose account is active under risk policy.
- **Workload tokens** and human tokens occupy distinct trust domains where routes/actions require.

**An OIDC ID token proves login to the client** and is not a default access token for the platform API. Never take an ID token and forward it to workers or cloud providers.

### Gateway-forwarded headers

If backends trust identity headers from a gateway, network and proxy configurations must ensure only the trusted gateway can set them, with no public bypass around the gateway. Never trust an `X-User: platform-admin` or `X-Team: security` header that a client could inject.

### Error example

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{
  "code": "UNAUTHENTICATED",
  "message": "Platform API requires a valid access token."
}
~~~

This is an illustrative response. When authentication fails, never enqueue destructive jobs for a worker to discover later.

## 6. Resource-level authorization: preventing IDOR/BOLA

An API might verify that a user belongs to the billing team yet still be vulnerable if it fails to check the **exact resource referenced in the URL or body**. This is a variant of **Broken Object Level Authorization (BOLA)**, commonly referred to as IDOR in resource-access flaws.

### Vulnerable endpoint example

~~~http
DELETE /v1/resources/db-82713
Authorization: Bearer <valid-access-token>
~~~

If the API only checks `hasRole("developer")`, an attacker can substitute another database ID. Long, hard-to-guess UUIDs do not replace authorization. Never rely on “users won't know the ID” as security.

### Proper verification flow

1. Authenticate the principal.
2. Resolve `resourceRef` from trusted inventory across tenant, service, environment, and owner.
3. Verify the principal holds **delete request** rights on that exact resource/tenant.
4. Check which desired-state source/backend owns the resource and whether other consumers depend on it.
5. Evaluate data, retention, approval, and resource lifecycle guardrails.
6. If eligible to plan, create an operation bound to an immutable target; do not grant execute rights without approval.

Pseudocode:

~~~text
requestDelete(principal, requestedResourceRef):
    requireVerifiedPrincipal(principal)

    resource = inventory.resolveAndAuthorizeLookup(
        principal.tenant, requestedResourceRef
    )
    if resource is absent or notVisibleTo(principal, resource):
        return RESOURCE_NOT_ACCESSIBLE

    decision = authz.check(
        principal=principal,
        action="resource.delete.request",
        resource=resource,
        environment=resource.environmentRef
    )
    if not decision.allow:
        return AUTHZ_DENIED

    gate = policy.previewDelete(principal, resource)
    if gate.hardDeny:
        return POLICY_DENIED(gate.safeReason)

    return createDeletionOperationWithPreconditions(
        principalRef=principal.ref,
        targetRef=resource.ref,
        expectedGeneration=resource.generation,
        gate=gate
    )
~~~

This model is educational; metadata read (lookup) permissions and mutation permissions may differ. For cross-tenant objects, responses must follow disclosure policy without leaking sensitive owners or topology.

### Watch for IDs in multiple locations

Not only URL paths—requests may carry IDs in:

- `serviceRef` in path, `resourceRef` in JSON body.
- `environmentRef` in query string.
- Target secret ID, repository ID, role ID, or provider account in nested fields.
- `sourceResource` and `targetResource` in migration or dependency requests.

**Authorize every object affected by the operation**, not just the primary one. For instance, an API to “grant read-only access for service A” must also check authorization on target database B.

## 7. Permissions by action, scope, and environment

A generic `developer` role is insufficient when resources span dev, staging, and prod with sensitive data.

| Action | Potentially sufficient binding | Additional guardrails |
|---|---|---|
| View service metadata | `catalog.read` within permitted scope | Visibility, data classification |
| Create staging compute preview | `environment.preview` on staging | Quota, current state |
| Apply staging scaling | `compute.update` on staging | Capacity, rollout, health |
| Deploy production | `deployment.request` on prod | Approved artifact, change gate |
| Request production managed DB | `resource.provision.request` on service/prod | Region, backup, cost, approval |
| Delete prod object storage | `resource.delete.request` on exact resource | Retention, legal hold, consumers, independent review |
| Grant role to group | `role.grant` on allowed scope | No self-escalation, approval, TTL |
| Force-unlock IaC state | Emergency operator on state/operation | Verify no active writer, incident/audit |

Roles are illustrative and must be defined in the organization's permission catalog. A staging maintainer **does not automatically inherit** production database deletion rights. Someone permitted to request resources does not automatically gain direct cloud IAM provisioning rights.

### RBAC, ABAC, and ownership relationships

- **RBAC:** permissions grouped into roles.
- **ABAC:** verified attributes for environment, data class, quota, time, or MFA freshness.
- **ReBAC/ownership:** relationships across principal ↔ team ↔ service ↔ resource, or consumer ↔ shared dependency.

Rules may combine, yet **never trust self-declared team/owner fields in forms**. If a repository contains `owner: team-platform`, changing it must pass through a controlled ownership workflow.

## 8. Policy Enforcement Point at the API: every write path must pass through

A **Policy Enforcement Point (PEP)** blocks or permits actions based on evaluated decisions. An API gateway or middleware can enforce coarse checks, yet object-level AuthZ needs resource/context awareness; it usually belongs in handlers, service layers, or an authorization service.

### Paths that must be controlled

- Portal form submissions.
- CLI calls targeting the same APIs.
- GitOps events from repositories.
- Webhook integrations or automations calling APIs.
- Admin/internal endpoints.
- Operation retry/replay endpoints.
- Direct worker control endpoints.
- APIs for importing, adopting, or restoring resources.

If `POST /portal/delete` is protected yet `POST /internal/runJob` accepts cloud commands from any signed-in user, the entire design is bypassed.

### Layered handler pattern

~~~text
handleUpdateResource(request):
    principal = authenticateRequest(request)
    target = resolveTrustedTarget(request.targetRef, principal.tenant)

    authorization = pdp.evaluate(
        principal, "resource.update.request", target
    )
    enforce(authorization)  # deny -> no side effects

    intent = validateUserInputAgainstCapability(request.body, target)
    preview = planner.preview(target, intent)
    gate = policy.evaluateExactChange(principal, target, preview)

    if gate.denied:
        return policyError(gate)
    if gate.approvalRequired:
        return saveAwaitingApprovalOperation(
            principal, target, intent, preview
        )

    return saveEligibleOperation(principal, target, intent, preview)
~~~

**Never enqueue before authentication/authorization** expecting the worker to clean up later. If denied requests must be logged for audit, write them to a separate security/audit sink rather than a side-effecting job queue.

### Never rely solely on list filtering

`GET /resources` may filter by owner, yet `GET /resources/{id}` and `DELETE /resources/{id}` must still check resource-level permissions independently. Skipping direct-object checks is a leading cause of BOLA.

## 9. Workers do not “inherit” permissions from a clicked button

An asynchronous worker has no direct browser session. It sees queue messages and holds technical service accounts/roles. Therefore it needs an **execution authorization contract** independent of user-modifiable payload data.

### Unsafe structure

~~~json
{
  "jobType": "deleteDatabase",
  "requestedBy": "platform-admin",
  "databaseId": "prod-orders-db",
  "approved": true,
  "cloudRole": "organization-admin"
}
~~~

If a client can craft or tamper with this JSON, the worker becomes a privileged tool executing on an attacker's behalf.

### Recommended structure

The queue carries only a minimal **operation reference** or notification:

~~~json
{
  "eventType": "PlatformOperationReady",
  "operationId": "op-184",
  "generation": 7,
  "attempt": 1
}
~~~

The worker uses its own identity to load the **operation record from a trusted store**, verifying state and execution eligibility. Fields governing action, target, plan, owner, approval, and tenant are created by the control plane and protected against tampering.

**An operation ID is only a locator, not an unbounded bearer capability.** The worker must still authenticate its service identity, be authorized to claim that operation, and check state, revision, and current policy.

### What the worker must verify

1. Message arrives from the configured queue/topic and workload identity is valid.
2. Worker is permitted to handle that operation type, capability, and tenant.
3. Operation is in `Eligible`/`Queued` state—not `Cancelled`, `Rejected`, or `AlreadyExecuted`.
4. Target, action, plan digest, and implementation are bound in the trusted store.
5. Approval exists and matches that exact plan if required by policy.
6. Requester rights and active policies pass pre-apply checks.
7. Lock/concurrency and resource generation remain compatible.
8. Brokered credentials are scoped appropriately and not overly broad.
9. Side effects are recorded with verification and idempotency support.
10. Outcomes persist to the operation store and inventory with audit trails and observed conditions.

## 10. Operation records are more immutable than queue payloads

Illustrative internal schema:

~~~yaml
# Illustrative internal contract, not an off-the-shelf organizational CRD/API
apiVersion: platform.example.org/v1
kind: PlatformOperation
metadata:
  operationId: op-184
  tenantRef: org://acme
  generation: 7
spec:
  requestedBy: user://org/u-73
  requestedAction: resource.delete.request
  targetRef: database://billing/invoice-api/prod/orders
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/prod
  desiredRevision: "git:123abc"
  idempotencyKeyRef: keyref://operation/op-184
status:
  phase: AwaitingApproval
  authorization:
    decisionRef: decision://authz-184
    policyVersion: v5
  plan:
    planRef: plan://restricted/op-184
    digest: "sha256:illustrative-placeholder"
    stateGeneration: 32
  approval:
    state: Pending
    policyRef: policy://prod-data-delete/v3
  execution:
    claimVersion: 0
    attemptedBy: null
  observed:
    deletionConfirmed: false
~~~

This is an example format; never store raw Terraform plans, secrets, or bearer tokens in the catalog. **Trusted fields and statuses must be updated only through authorized workflows**—never allow requesters to PUT `phase: Executing` or `approval.state: Approved`.

### Two groups of data to manage differently

- **Intent that must not change silently:** requester, target, action, plan digest, risk classification, approved scope.
- **State transitioning via state machine:** `Waiting`, `Eligible`, `Claimed`, `Executing`, `Verifying`, `Completed`, `RecoveryRequired`.

To change intent or target after plan approval, create a proper new revision/operation and re-evaluate policy. **Never allow a worker to switch `databaseId` from staging to production** merely because a `targetName` field could be reassigned.

## 11. Preventing job tampering, replay, and queue spoofing

Queues typically offer **at-least-once** delivery with consumer restarts and retries. Never assume a message is processed exactly once, in order, or that nobody could inject unauthorized messages.

### Risks and controls

| Risk | Example | Mitigation |
|---|---|---|
| Unauthorized queue writer | Attacker publishes `operationId` to worker topic | Queue ACLs, service auth, operation authorization |
| Payload tampering | Altering `targetRef` in message | Never trust payload as authority; read trusted store |
| Event replay | Resending an already-processed message | State machine, idempotency, processed event/version |
| Duplicate delivery | Queue delivers the same event twice | Atomic claim, unique operation ID, idempotent adapters |
| Out-of-order delivery | `Cancel` arrives after `ReadyToExecute` | Transition guards, version/CAS, pre-apply checks |
| Worker identity spoofing | Another service impersonates privileged worker | Workload authentication and scoped roles |
| Dead-letter leakage | Failed jobs retaining tokens/state long-term | Minimal IDs in queue, DLQ ACLs and retention |
| Retry storm | Provider errors spawn duplicate resources | Backoff, idempotency, provider reconciliation |
| Poison message | Malformed payload loops indefinitely | Validation, quarantine, bounded retries |
| Cross-tenant claim | Tenant A worker claims tenant B operation | Tenant-scoped claims and backend role isolation |

**Never treat “message published to queue” as an authorization decision.** Queue transport only signals work; the operation store, trusted policies, and worker credentials enforce controlled execution.

### Atomic claims prevent two workers from running concurrently

~~~text
claimOperation(worker, operationId, expectedGeneration):
    verifyWorkerIdentityAndAllowedCapability(worker)
    operation = store.load(operationId)

    require(operation.phase == "Eligible")
    require(operation.generation == expectedGeneration)
    require(worker.tenantScope.contains(operation.tenantRef))

    success = store.compareAndSwap(
        operationId,
        expectedVersion=operation.version,
        newPhase="Claimed",
        claimOwner=worker.identity,
        leaseUntil=shortDeadline()
    )
    return success
~~~

This is pseudocode. Claiming only solves **mutual exclusion in the operation store**; it does not replace IaC state locking or provider concurrency controls. When a worker crashes and its lease expires, the next worker must reconcile side effects before retrying.

## 12. Revalidate before apply: time changes permissions

An operation may wait hours for approval. Meanwhile:

- The requester is deactivated or leaves the team.
- Service ownership changes after a handover.
- The approver loses rights or withdraws approval.
- Data classification, retention, or legal holds change.
- The plan rests on outdated Terraform state.
- Quota, capacity, or provider region eligibility changes.
- Another operation alters the source resource or dependency graph.

If the API records `authorized: true` and the worker honors it forever, stale decisions get enforced in a new context.

### Illustrative timeline

~~~text
09:00  Developer holds billing/staging role, creates compute preview.
09:01  Operation op-184 queued, awaiting worker.
09:02  Developer switches teams; directory sync updates roles.
09:03  Worker claims op-184.
09:04  Worker rechecks resource owner and entitlements.
09:05  Per policy, op is blocked or routed to new owner for review.
09:06  Worker does not use cloud credentials for an unauthorized apply.
~~~

There is no universal rule that every operation must immediately abort when a requester changes teams. A workflow already accepted by an authorized owner may be transferred or proceed under policy, **yet that rule must be explicit and audited**. For destructive or high-privilege changes, enforce strict precondition rechecks.

### Pre-apply policy checkpoint

~~~text
beforeExecute(operation, worker):
    assertWorkerAuthorized(worker, operation.capability, operation.tenant)
    assertOperationClaimAndLease(worker, operation)
    assertOperationIntentIntegrity(operation)

    current = readVerifiedResourceState(operation.targetRef)
    require(current.generationCompatibleWith(operation.plan))

    requestRight = reauthorizeRequesterOrTrustedDelegation(operation)
    require(requestRight.satisfiesExecutionPolicy)

    requireCurrentHardGuardrails(operation, current)
    requireApprovalsValidForExactPlan(operation)
    requireNoConflictingResourceOperation(operation)

    return issueShortLivedExecutionGrant(
        operationId=operation.id,
        planDigest=operation.plan.digest,
        target=current.resourceRef,
        allowedActions=operation.plan.actions
    )
~~~

**Pre-apply revalidation does not mean re-prompting the developer for a password.** It rechecks required attributes, permissions, operation state, and plan integrity under security policy. When the plan differs from what was approved, re-review/re-approve per policy.

## 13. Workers must execute only the exact plan, not “an equivalent command”

Suppose an IaC plan is approved to scale staging compute. If a worker accepts a modified payload with a production resource ID or a newer module version, regenerates a fresh plan, and applies it, that is **plan substitution**.

### Attributes to bind

| Attribute | Why needed |
|---|---|
| Operation ID and generation | Prevents replay, out-of-order execution, and mixed requests |
| Target `resourceRef` and tenant/environment | Avoids applying to the wrong resource |
| Requester/approved delegation | Traceability and execution authorization |
| Desired revision | Prevents applying a different revision |
| Implementation/adapter/module version | Prevents swapping provisioner code post-approval |
| Plan ID/digest | Ensures approval covers the exact diff |
| State generation/context | Detects stale plans |
| Policy version/effective checks | Prevents bypassing newer guardrails |
| Approval refs/approver scope | Prevents self-approval and reuse |
| Expiry/lease | Prevents old jobs from running unexpectedly |
| Executor identity and allowed actions | Limits privilege and confused deputy risks |

Saved Terraform plans can hold sensitive data; store them in an artifact store with RBAC, encryption, and retention. Never pass raw plans or state through queues or the UI just for worker convenience.

### Preview does not equal apply

- **Preview:** lets authorized users view the diff with plan-read permissions.
- **Approval:** decides on the exact plan and risk context.
- **Apply:** authorized worker uses scoped identity after revalidation.
- **Verify:** provider/controller observed state and policy conditions pass before marking complete.

If a backend lacks native plans, adapters must disclose **preview coverage and Unknown impacts**, never fabricating a fake digest claiming zero destructive risk.

## 14. Separating requester, worker, and runtime workload identities

A common cause of **confused deputy** is reusing the same credential across three distinct roles.

~~~mermaid
flowchart TB
    HUMAN["Human requester: SSO principal"] --> API["API: resource-scoped authorization"]
    API --> OP["Trusted operation + approved plan"]
    OP --> EXEC["Worker: service identity"]
    EXEC --> BROKER["Scoped provider credential"]
    BROKER --> INFRA["Cloud/Kubernetes/managed service"]
    APP["Application: runtime identity"] --> ACCESS["Resource access binding"]
    ACCESS --> INFRA
    API --> AUDIT["requestedBy / approvedBy"]
    EXEC --> AUDIT2["executedBy / observedResult"]
~~~

| Identity type | Intended permissions | Must not automatically have |
|---|---|---|
| **SSO user** | Submit valid requests on authorized services/resources | IAM admin, rights to read all app data |
| **CI/GitOps principal** | Submit desired revision/deploy requests per repo/ref/env | Personal privileges of pipeline creator |
| **Worker service principal** | Claim assigned operation types, tenants, capabilities | Rights to alter targets or approvals arbitrarily |
| **IaC/cloud executor** | Apply approved plans within bounded scope | Rights to read every organizational resource |
| **Application workload identity** | Access data via access bindings | Provisioning, deletion, or cloud admin rights |

Developers must not “borrow” runner identities to call provider APIs outside the platform. Conversely, runners must not invent developer authority simply because they hold technical access keys.

### Lifetime and scoping of backend permissions

Credential brokers, where supported by technology, should issue **short-lived** permissions scoped to the target account/project/namespace, API category, resource tags/paths, and operation scope. Where providers cannot scope as finely as desired, reduce blast radius via account/tenant partitioning, backend policies, and capability contracts—never pretend a global admin credential is least privilege.

A token issued to a worker **is not the human requester's token**. Audits must keep `requestedBy`, `approvedBy`, `executedBy`, and `runtimePrincipalRef` separate rather than attributing automation actions directly to the human user or omitting technical identities.

## 15. Approval is conditional authorization, not a Confirm button

Changes such as deleting a production database, opening public ingress, or granting elevated privileges may require approval. Rendering an Approve button only for reviewers in the UI **is not enough to secure the approval endpoint**.

### Checks at the approval API

1. Caller is **authenticated** for the right issuer/tenant.
2. Caller holds `operation.approve` on the exact target/capability/environment/risk tier.
3. Caller is independent of the requester when policy mandates separation of duties.
4. Plan digest, request revision, and operation remain aligned.
5. Approval has not expired, been withdrawn, or been superseded.
6. No mandatory hard guardrail is bypassed.
7. Approval event is audited without trusting client-declared identity fields.

~~~http
POST /v1/operations/op-184/approvals
Authorization: Bearer <reviewer-access-token>

{
  "decision": "approve",
  "expectedPlanDigest": "sha256:example-digest",
  "reason": "Reviewed data migration and backup evidence"
}
~~~

This is a hypothetical API. The server extracts the reviewer from the verified session/token—never accept `approvedBy: security-admin` from the body as truth.

### Example approval record

~~~yaml
operationRef: operation://op-184
targetRef: database://billing/invoice-api/prod/orders
planDigest: "sha256:example-digest"
decision: approved
reviewedBy: user://org/u-41
reviewerEntitlementRef: rolebinding://prod-data-approvers
policyVersion: v5
validUntil: "2026-12-01T11:00:00Z"
decisionEventRef: audit://approval-event-41
~~~

**Approval must bind to the exact impact reviewed.** If the requester changes the target, Terraform module, region, or risk classification, determine whether a new plan requires a new approval. Never issue blank checks letting workers pick actions later.

### Approval and execution permissions differ

A reviewer may hold approval rights without having rights to directly apply. A platform operator may run workers without having rights to self-approve deleting another team's data. Separating them prevents a single identity from requesting, approving, and executing unreviewed changes.

## 16. Service-to-service authorization across API, queue, and worker

Securing developer tokens is only half the story. Once an operation crosses a service bus or queue, **component authenticity and authorization** must also be protected.

| Channel | Minimum checks | Failure mode |
|---|---|---|
| Browser → API | Session/access token, client-appropriate CSRF defense | User tampers with header/body/URL |
| CLI → API | Access token with exact audience/scope | Copying tokens from another app |
| CI → API | Workload identity per repo/ref/env | Test pipeline deploys to prod |
| API → operation store | Service identity, write rights on trusted fields | User sets operation to Approved |
| Producer → queue | Publish ACL, event schema, tenant/topic | Attacker injects forged job |
| Worker → operation store | Worker identity, claim rights, version/CAS | Claiming another tenant's operation |
| Worker → credential broker | Operation attestation and policy preconditions | Requesting unbound admin tokens |
| Worker → cloud/provider | Scoped execution identity | Overly broad shared credentials |
| Worker → inventory/catalog | Write only valid observed status | Worker fabricating Ready state |

mTLS authenticates service-to-service channels, yet **does not automatically authorize specific operation execution**. Likewise, signed messages prove origin and integrity, yet do not replace checking operation state, approvals, and policies at the worker.

### Never trust a service solely because it runs in the same cluster

If another pod in the namespace calls a worker admin endpoint, network proximity does not prove authorization. Enforce workload RBAC, namespace/network policies, and independent endpoint authorization. A “manual execute job” debug endpoint also needs strict protection.

## 17. Case study: a direct worker API becomes a backdoor

Suppose an IDP exposes an internal endpoint:

~~~http
POST /internal/workers/execute

{
  "jobType": "terraform",
  "workspace": "production",
  "operation": "destroy",
  "resourceId": "db-orders"
}
~~~

The gateway protects only `/v1/*`, leaving `/internal/workers/execute` reachable from developer environments or compromised services. The worker uses powerful cloud credentials without verifying an approved operation. This **bypasses all authorization**.

### Redesign

- Worker endpoints accept no raw commands or client-chosen resource IDs.
- Only orchestrator/queue workload identities may invoke them within scope.
- Minimum input is `operationId` and expected generation.
- The worker reads the trusted operation store, ignoring “approved” flags in bodies.
- The worker verifies target tenant, policy, approval, and exact plan.
- The credential broker issues roles scoped to action/target; claims and executions are logged.
- Emergency commands must go through dedicated incident workflows, never arbitrary APIs.

~~~text
executeEligibleOperation(worker, operationId):
    assertAuthenticatedWorker(worker)
    assertAllowedWorkerScope(worker, operationId)

    op = store.loadVerified(operationId)
    assertAtomicClaim(worker, op)
    assertAllowedStateTransition(op, "Executing")

    grant = preApplyReauthorizeAndEvaluatePolicy(op)
    requireValidApprovedPlan(grant, op.planDigest)

    credential = broker.issueScopedCredential(
        worker, op.id, op.targetRef, op.planActions
    )
    outcome = adapter.applyExactPlan(op.planRef, credential)
    persistExecutionEvidence(op, outcome)
    verifyObservedConditions(op)
~~~

Pseudocode does not replace real security engineering. The goal is ensuring **no worker path skips policy simply because “it is an internal call.”**

## 18. Worker crashes mid-flight: do not delete to “retry from scratch”

A worker may restart after creating a database yet before saving completion status. If the queue redelivers the job and the worker blindly runs `create` again, it may duplicate resources or corrupt state.

### Operation lifecycle states

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Validating
    Validating --> Rejected: AuthZ/policy deny
    Validating --> Planning
    Planning --> AwaitingApproval: Approval needed
    Planning --> Eligible: Auto-allowed by policy
    AwaitingApproval --> Eligible: Exact plan approved
    AwaitingApproval --> Rejected: Rejected/expired
    Eligible --> Claimed
    Claimed --> PreApplyCheck
    PreApplyCheck --> Planning: Plan stale
    PreApplyCheck --> Rejected: Access or policy invalid
    PreApplyCheck --> Executing: Preconditions pass
    Executing --> Verifying
    Executing --> RecoveryRequired: Unknown or partial result
    Verifying --> Succeeded: Observed conditions met
    Verifying --> RecoveryRequired: Conditions uncertain
    RecoveryRequired --> PreApplyCheck: Safe retry after reconciliation
    Succeeded --> [*]
    Rejected --> [*]
~~~

**Retries must inspect both the operation and actual provider state**, not merely the exit code of a prior attempt. API idempotency keys return the existing operation to clients; worker/adapter idempotency avoids repeating backend side effects.

### When safe compensation is impossible

If a worker migrated a database to a new instance and the application already started writing data, an automatic “rollback” deleting the destination destroys data. Moving to `RecoveryRequired` with clear runbooks, evidence, and owners is safer than auto-destroying.

### Dead-letter queues

Jobs permanently failing due to invalid permissions or invalid state must not retry forever. Route them to an access-controlled DLQ/quarantine with failure reason, operation reference, and runbook. **Never place raw credentials, plans, or state into a DLQ**, where data often lingers with broader reader access.

## 19. Identifying side effects before it is too late

Some workflows test provider connectivity or create sample resources during “validation.” If validation causes side effects, checking permissions afterward is already too late.

| Step | Possible side effect? | Required permission |
|---|---|---|
| Validate schema | Usually none | Request submission / input constraints |
| Resolve target from inventory | Reads sensitive metadata | Scoped lookup/view |
| Preview IaC | Provider reads, sensitive artifacts | Preview permission + provider read scope |
| Estimate cost | Reads potentially sensitive pricing/usage | Appropriate billing permission |
| Create approval record | Writes workflow state | Request permission, not apply |
| Test resource creation | **Has side effects** | Authorization + policy before running |
| Apply/destroy | **Clear side effects** | Plan-bound execution grant |
| Verify actual state | Reads provider resources | Scoped observe privilege |
| Compensate/rollback | May destroy/alter resources | Dedicated compensation policy |
| Manual repair | Potentially highly privileged | Incident/break-glass controls |

**Calling something a “dry run” does not guarantee zero side effects.** Adapters must define preview boundaries, possible API calls, and plan artifact protections.

### Privileged reads also require authorization

Write APIs are not the only concern. Reading raw Terraform state, secrets, environment variables, database credentials, or sensitive logs requires dedicated permissions. Catalog read access does not imply permission to read every service artifact.

## 20. Authorization caching, group revocation, and TOCTOU

APIs may inspect role/group claims from tokens or directory caches. When users change teams, permissions do not necessarily vanish immediately from all active sessions.

### Two types of caches

- **UX cache:** helps the portal decide which buttons to render. Brief staleness is acceptable, yet it must never be used for final enforcement.
- **PDP/AuthZ cache:** must enforce freshness, provenance, versioning, invalidation, and revocation rules proportional to risk.

For production data deletion, if the directory cannot verify membership, **never assume claims from an old token remain valid indefinitely**. Transition the job to `NeedsVerification`/`Blocked` and recheck.

### Three checkpoints to reconcile

~~~text
T0  Developer signs in, portal displays Update staging.
T1  API receives request, checks AuthN + AuthZ + policy, persists operation.
T2  Worker picks up operation minutes later, reauthorizes/revalidates.

Between T1 and T2, changes may occur:
  - Service ownership transfer
  - Requester deactivation or group removal
  - Data classification / retention change
  - Plan or observed state generation change
~~~

Policy may allow an operation already approved by a valid owner to continue even if the requester leaves the team, or require ownership transfer/re-approval. **The rule must be explicit and auditable**, neither blindly allowing all pending jobs nor blindly canceling all of them.

### Locks do not replace permissions

Terraform state locks prevent concurrent writers from corrupting state; they do not prove the caller is allowed to delete a resource. Worker operation locks also do not block out-of-band changes. Combine authorization, state/version revalidation, concurrency locks, and observed verification.

## 21. Controlling owners, shared resources, and secondary targets

A service can consume a shared database without owning it. An API to “connect `invoice-api` to `customer-db`” affects both the source service and the target resource.

| Action | Source service permission | Shared target permission |
|---|---|---|
| Request read-only access | Caller may modify service dependencies | Data owner policy permits binding |
| Create `connectionRef` | Permitted to view metadata/bindings | Never expose raw secrets |
| Revoke `invoice-api` binding | Permitted to manage service bindings | Do not delete other consumers' rights |
| Scale shared DB capacity | May submit proposal | Target owner/operator approves |
| Delete shared DB | Consumer role insufficient | Owner, dependencies, retention, approval |
| Transfer database owner | Workflow proposal permission | Source and target owner acceptance |

### Never trust client-declared owners

~~~json
{
  "serviceRef": "service://billing/invoice-api",
  "targetRef": "database://data-platform/customer-db",
  "ownerTeam": "billing",
  "approvedBy": "platform-admin"
}
~~~

APIs must ignore client-supplied `ownerTeam` or `approvedBy`. Resolve owners and approvals from verified sources, check **permissions on both source and target**, and have the worker verify the approved operation remains valid.

### Consequences for shared resources

If a user is permitted to retire `invoice-api`, the worker may stop workloads and revoke its access bindings, yet must not automatically delete `customer-db` when other consumers remain. Verify dependency graphs and resource ownership at planning time and prior to deletion.

## 22. The provider layer must still limit blast radius

No control plane is completely bug-free. If a worker holds an org-wide cloud admin credential, a bug in target resolution can cause massive damage.

### Defense in depth

- Partition cloud accounts/projects/subscriptions/clusters by tenant, environment, and sensitivity where feasible.
- Issue short-lived IAM roles scoped to workload and capability.
- Apply provider organization policies, deletion protection, and admission controls as secondary barriers.
- Restrict worker network reachability, egress, namespaces, and secret access.
- Separate provider read permissions from destructive permissions where supported.
- Tag provider sessions/resources with operation and runner IDs where feasible and permitted.
- Apply dedicated guardrails for destructive actions and retention-governed data.

**A worker that “only follows the plan” is still unsafe if it can alter plans or targets.** Enforce immutable artifacts, implementation versions, scoped credential grants, and pre-apply authorization.

### Never rely solely on Terraform lifecycle rules

A `prevent_destroy` rule can block certain destructive plans within Terraform while the resource block with that rule remains intact; it does not replace authorization, provider deletion protection, or data retention. It fails to protect if the resource block is removed or another tool deletes the resource directly.

## 23. Classifying errors from API to worker

Developers need to know which layer blocked them; operators need to know whether the system failed securely.

| Code / category | Origin | Action |
|---|---|---|
| `UNAUTHENTICATED` | API, invalid token/session | Login/refresh |
| `RESOURCE_NOT_ACCESSIBLE` | API, target outside scope/tenant | Do not disclose resource |
| `ROLE_OR_SCOPE_MISSING` | AuthZ at API/approval | 403 or access request |
| `POLICY_DENIED` | Hard guardrail violated | Do not enqueue/apply |
| `APPROVAL_REQUIRED` | Permitted to request, lacks approval | Plan/approval workflow |
| `APPROVAL_STALE` | Approval mismatches plan/role | Re-evaluate/re-approve |
| `PLAN_STALE` | State/desired generation changed | Replan and re-approve if changed |
| `WORKER_NOT_AUTHORIZED` | Worker wrong capability/tenant | Block claim, security alert |
| `OPERATION_NOT_ELIGIBLE` | Job cancelled/rejected/duplicate | Acknowledge/skip |
| `IDENTITY_DATA_STALE` | Membership/owner insufficiently fresh | `NeedsVerification` |
| `QUEUE_REPLAY_DETECTED` | Old event generation | Do not re-execute |
| `QUOTA_EXCEEDED` | Capability/quota constraint | Request quota or change profile |
| `PROVIDER_UNAVAILABLE` | Backend unavailable | Backoff/reconcile |
| `EXECUTION_UNKNOWN` | Side effects occurred, outcome uncertain | `RecoveryRequired` |
| `VERIFY_FAILED` | Conditions unmet | `Degraded`/`RecoveryRequired`, not Ready |

Exact HTTP status codes depend on the API contract; this is a **logical classification**, not a mandatory library enum. Never turn every worker error into HTTP 403: valid permissions hitting a cloud quota limit is a backend issue, not an authorization denial.

### Limiting information leakage in denials

If a requester is not permitted to know another team's production database exists, responses must not confirm its name or owner. Filter reason codes by visibility; internal audits may retain fuller details under restricted access.

## 24. Threat model: bypasses UI hiding cannot stop

Before releasing a new capability, the platform team must map how attackers or unauthorized users might trigger side effects.

| Attack scenario | Manifestation | Mandatory control |
|---|---|---|
| **Hidden-button bypass** | UI hides Delete, caller hits DELETE URL directly | Server-side action authorization |
| **BOLA/IDOR** | Swapping `resourceRef` to another team's database | Per-resource lookup and owner/tenant policy |
| **Mass assignment** | Injecting `approved=true` or `role=admin` | Allowlisted schemas, trusted workflow fields |
| **Approval forgery** | Body sets `approvedBy=security` | Approval records from authenticated reviewers |
| **Cross-tenant confusion** | User swaps `tenantId` in payload | Derive/verify tenant from principal and target |
| **Role spoofing** | Editing frontend state to `platform-admin` | Roles from identity/authorization store |
| **Token substitution** | Using OIDC ID token as API bearer | Issuer/audience/token-type validation |
| **Queue injection** | Attacker publishes destroy job | Queue ACLs and operation-ref authorization |
| **Job replay** | Resending completed `operationId` | State machine, generation, idempotency |
| **Stale privilege** | User switches teams, pending job still applies | Pre-apply reauthorization |
| **Plan substitution** | Approving staging diff, applying prod diff | Immutable plan digest/target/version |
| **Worker confused deputy** | Runner uses admin credentials for out-of-scope target | Scoped execution broker and PEP |
| **Direct worker endpoint** | Internal URL executes arbitrary shell/cloud commands | Workload auth, no raw command APIs |
| **Policy fail-open** | PDP timeout defaults to Allow | Fail-safe for privileged operations |
| **Stale inventory** | Owner/resource moved, API trusts old cache | Provenance/freshness, reconcile, versioning |
| **Compensation bypass** | Rollback worker deletes data source automatically | Separate compensation AuthZ + data guardrails |
| **Secret disclosure** | Plans/state exposed to viewers via catalog/API | Sensitive artifact ACLs, redaction |
| **Audit gap** | Operation creates cloud resource without requester record | Correlated immutable evidence + reconciliation |

**Threat modeling must include endpoints absent from the portal**: legacy scripts, manual repair tools, webhook replays, internal debug routes, admin CLIs, backup restores, and migrations. Penetration testing only the web UI misses worker paths.

### Backdoor inspection checklist questions

- Is there any cloud API path **not routed through** API authorization and approved operations?
- Is any privilege granted from a **client-controlled field** rather than a trusted source?
- Can a compromised worker reach **another tenant or environment**?
- When the policy service times out, do side effects still run?
- Can a canceled or expired job be replayed?
- When an approval is revoked, does the worker notice before apply?
- When backend apply succeeds partially, can the system recover without deleting unauthorized data?

## 25. API testing: never trust UI-rendered permissions

A solid test suite must prove endpoints block unauthorized actions **even when requests do not originate from the frontend**.

### API negative/positive test matrix

| Test | Caller | Target/action | Expectation |
|---|---|---|---|
| A01 | Unauthenticated | DELETE staging database | 401; no operation created |
| A02 | Expired token | POST create resource | 401; no side effects |
| A03 | Wrong issuer/audience token | PATCH prod network | Rejected before AuthZ |
| A04 | Billing viewer | DELETE billing prod DB | 403 or request-only per policy; no destroy |
| A05 | Staging maintainer | PATCH billing staging compute | Allow request if policy passes |
| A06 | Staging maintainer | PATCH billing prod compute | Deny/approval per contract; no auto-apply |
| A07 | Billing user | DELETE analytics resource ID | `ResourceNotAccessible`, no metadata leak |
| A08 | Billing developer | POST payload `approvedBy=admin` | Not treated as approval |
| A09 | User adds `role=platform-admin` | Any privileged action | No privilege escalation |
| A10 | Source service owner | DELETE target shared DB | Blocked by target ownership |
| A11 | Delete role held, legal hold active | Delete data | Hard deny, not queued |
| A12 | Prod DB request rights held | Create DB | Plan/approval required, no early execute |
| A13 | User swaps resource ID in nested field | Create binding to other team | Both source and target checked |
| A14 | User swaps `tenantId` | Cross-tenant resource | Denied or hidden |
| A15 | Unauthorized user | GET raw plan/state | Artifact not disclosed |
| A16 | Catalog viewer | GET restricted team service | Visibility policy enforced |
| A17 | Approver lacks entitlement | POST approval | Rejected, not marked Approved |
| A18 | Requester self-approves | POST approval on own op | Blocked when SoD required |
| A19 | Approved plan P1, apply request P2 | Apply | Reject stale/mismatched plan |
| A20 | Direct client calls internal worker endpoint | Arbitrary job | Rejected, zero cloud calls |

### Conceptual test examples

~~~text
test "hidden delete button is not a security boundary":
    principal = stagingMaintainer("billing")
    token = validToken(principal)
    target = database("billing", "invoice-api", "production")

    # Bypass frontend, call API directly
    result = http.DELETE("/v1/resources/" + target.id, token)

    assert result.decision in [DENIED, REQUEST_ONLY, APPROVAL_REQUIRED]
    assert operationStore.noExecutableDelete(target)
    assert providerSpy.noDeleteCall(target)

test "object ID cannot select another team target":
    principal = maintainer("billing")
    target = database("analytics", "sales", "production")

    result = api.requestDelete(principal, target.id)

    assert result.deniesOrHidesTarget
    assert operationStore.noExecutableDelete(target)
    assert providerSpy.noDeleteCall(target)

test "client-supplied approval is ignored":
    result = api.requestDelete(
        validBillingPrincipal,
        target,
        {"approved": true, "approvedBy": "security-admin"}
    )

    assert noApprovedOperationCreatedFromClientField(result)
~~~

This is test pseudocode. Assertions must check **no provider calls and no Eligible operations**, not merely HTTP 403 responses. A buggy handler might return an error after already enqueueing work.

### Test HTTP GETs and sensitive data too

Do not test only mutations: an endpoint like `GET /resources/{id}/state` can leak passwords, connection strings, or sensitive attributes. Test permissions for reading raw state/plans/secrets separately from catalog metadata views.

## 26. Worker testing: queues, claims, revalidation, and backend permissions

API tests alone do not prove workers are safe. Send forged events, duplicates, stale operations, and cross-tenant jobs in test environments to verify workers block unauthorized side effects.

### Worker test matrix

| Scenario | Input | Correct behavior |
|---|---|---|
| W01 — Worker lacks tenant role | Valid operation ID for another tenant | Does not claim or call backend |
| W02 — Nonexistent job | Random `operationId` | Reject/quarantine |
| W03 — Unapproved job | `AwaitingApproval` | Does not apply |
| W04 — Cancelled job | Stale `ReadyToExecute` event | Does not replay |
| W05 — Succeeded job | Duplicate queue delivery | Does not execute twice |
| W06 — Stale generation | Old message after revision | Reject, reload current |
| W07 — Plan digest changed | Approval P1, plan P2 | Block, require re-approval |
| W08 — Target changed | Original staging request, new prod op | Detect invalid intent/revision |
| W09 — Requester lost rights | SCIM change before worker claim | Reauthorize/transfer per policy; no auto-apply |
| W10 — Service owner transferred | Handover after preview | Revalidate owner, policy, and approval |
| W11 — New policy blocks public ingress | Operation waiting in queue | Does not apply against hard guardrail |
| W12 — Spoofed runner service identity | Unauthorized service | Reject service-to-service call |
| W13 — Overbroad IAM credential requested | Worker requests out-of-scope admin role | Broker rejects |
| W14 — Two workers claim same op | Concurrent CAS | Only one valid claim; reconcile |
| W15 — Crash after provider create | Retried event | Discover existing resource; do not duplicate |
| W16 — API timeout after DELETE | Repeated operation request | Do not delete unrelated resources |
| W17 — Provider apply succeeds, verify fails | Output not Ready | Keep `Degraded`/`RecoveryRequired` |
| W18 — Cleanup hits data retention | Compensation requests delete | Block destroy against policy |
| W19 — DLQ holds failed job | Poison message | No tokens/state logged; bounded retries |
| W20 — Worker sends fake status | `ResourceReady=true` without evidence | Never publish Ready unverified |

### Verifying actual side effects

A commonly missed check is asserting the worker returned `Forbidden` when the provider API was already invoked beforehand. Instrument/mock the provider with a **call counter**, capturing allowed scopes, resource IDs, and call order; assert zero unauthorized create/update/delete calls. In sandbox integration tests, verify provider inventory contains no policy-violating resources.

### Testing concurrency and idempotency

When two messages for the same operation run concurrently:

~~~text
runInParallel(
    workerA.consume(event("op-184", generation=7)),
    workerB.consume(event("op-184", generation=7))
)

assert operationStore.executionClaims("op-184") == 1
assert providerSpy.uniqueApplyForApprovedPlan("op-184") <= 1
assert operationStore.hasTraceableTerminalOrRecoveryState()
~~~

Limiting side effects to once depends on actual provider/idempotency adapters. If exactly-once cannot be guaranteed at the provider, build reconciliation and recovery—**never promise exactly-once solely because the queue uses CAS**.

## 27. End-to-end case study: retiring a preview environment must not delete production

A `payments-api` service has environments:

- `preview-42`: compute, internal route, and ephemeral test storage.
- `production`: database with payment data and retention-governed object storage.
- Team payments owns the service and `payments-developers`.
- Developer `u-73` holds maintainer rights on preview, with no production deletion rights.
- A cloud runner can create/delete resources in the account for approved operations.

### Failure scenario

The portal displays only **Retire preview-42**. A developer sends a crafted request:

~~~http
POST /v1/services/payments-api/lifecycle-requests
Authorization: Bearer <valid-token>

{
  "action": "retire",
  "environment": "preview-42",
  "resourceIds": ["prod-payments-db"]
}
~~~

If the API checks permissions on `preview-42` yet the worker trusts `resourceIds` in the body, it could delete the production database. This is an **inconsistent authorization check between service/environment level and physical resource level**.

### Correct design

1. API extracts principal from token and resolves verified `serviceRef` and `environmentRef`.
2. From trusted inventory, compute the **resource graph of `preview-42`**—never accept client physical ID lists as authority.
3. If the client sends IDs outside that graph, reject or treat explicitly as separate requests requiring authorization.
4. Plan with exact `resourceRef`s/actions, classify delete vs. retain, and check data policy.
5. Persist operation intent, plan digest, expected resource generations, and approvals if needed.
6. Queue carries only `operationId` and generation; worker reloads the trusted operation.
7. Worker rechecks owner, resource inventory, plan, and policy right before apply.
8. Credential broker issues permissions limited to preview resource refs/namespaces where backend supports.
9. Post-apply, verify compute/network deleted and storage retained/deleted per contract.
10. Catalog shows `RetiredWithRetainedResources` if data remains retained, not fully Deleted.

### End-to-end tests

- Preview-role caller passes prod target in body → API rejects, zero provider delete calls.
- Caller tampers queue message with `resourceIds: ["prod-payments-db"]` → worker ignores untrusted field.
- Preview operation canceled before worker claim → no deletion.
- Preview plan swapped for production → digest mismatch blocks execution.
- Shared storage used by another team → not deleted merely by preview retirement request.
- Partial retirement succeeds → clearly reports remaining resources, preserves owners and audits.

**Outcomes must be verified via provider observations**, not just the Retire button disappearing in the UI.

## 28. Measuring API/worker protection and developer experience

| Metric | Meaning | Suggested action |
|---|---|---|
| **Unauthorized API calls blocked** | Rate/volume of unauthorized actions stopped pre-enqueue | Investigate gaps and false positives |
| **Unauthorized worker executions prevented** | Workers rejecting invalid/cross-tenant operations | Evaluate job integrity |
| **AuthZ decision latency p95** | PDP, owner lookup, and directory latency | Improve bounded caching and provenance |
| **Identity freshness / revocation latency** | From revocation until API/worker denies | Improve sync, rechecks, and TTLs |
| **Stale plan/approval incidents** | Applies blocked because state/revision/approval shifted | Streamline preview/approval lifecycle |
| **Queue duplicate/replay rate** | Rate of duplicate or stale jobs | Measure idempotency/reliability |
| **Side-effect violations** | Cloud calls outside approved operations | Top-priority security incident response |
| **Execution credential overreach** | Backend rights broader than needed for operation | Refine IAM partitioning |
| **Worker recovery rate** | Share of partial/unknown operations safely reconciled | Runbooks and checkpoints |
| **Time to authorized change** | From valid request until execution permitted | Measure self-service friction |
| **Approval cycle time** | Time waiting on reviewers/plans | Automate low-risk actions |
| **Action denial quality** | Share of denials with useful reason codes and next actions | Improve UX/docs |
| **Privileged audit coverage** | Operations recording requester, approval, executor, observed state | Strengthen traceability |
| **Developer satisfaction** | Users understand why actions were blocked | Reduce cloud-console workarounds |

**Do not optimize by allowing every request.** A higher Deny rate can be healthy if blocking risky actions, though frequent denials on legitimate work indicate missing role mappings or paved-road gaps.

### Audit chain

~~~text
sessionRef / principalRef
  -> requestId / action / resourceRef / environmentRef
  -> authorizationDecisionRef + policyVersion
  -> planDigest + approvalRef
  -> operationId + state transition
  -> queueEventId + workerIdentity + claimVersion
  -> executionCredentialRef + providerAction
  -> observedConditions + catalogProjection
~~~

Never place raw tokens, secrets, or Terraform state into events/logs for debugging convenience. Protected correlation IDs and artifact references provide full traceability without leaking credentials.

## 29. Design exercise: fixing an API with broken authorization

A platform team originally built:

~~~text
POST /api/delete-resource
    if loggedIn(user):
        enqueue({
            resourceId: request.body.resourceId,
            approved: request.body.approved
        })
        return 202

worker.onMessage(job):
    if job.approved:
        cloudAdmin.delete(job.resourceId)
~~~

**Exercise requirements:** Redesign the API, operation store, and worker to satisfy:

1. Staging users cannot delete production resources by swapping IDs.
2. API rejects callers with wrong audience, tenant, or missing scope.
3. Users cannot forge approval by sending `approved: true`.
4. Workers never accept raw cloud commands or physical resource IDs from clients.
5. Approvals bind to plan digest, resource, and real reviewer.
6. When a user loses permissions after enqueue, revalidation handles it cleanly.
7. Queue duplicates/replays do not cause repeated applies.
8. A worker with tenant A's service identity cannot claim tenant B's job.
9. IaC runners hold minimal provider permissions and cannot apply a different plan.
10. Partial applies enter `RecoveryRequired` with evidence.
11. No raw state, secrets, or tokens leak through APIs, logs, or queues.
12. Portal explains denial reasons and how to request permissions.

### A reference design direction

~~~text
API:
    principal = verifyPlatformApiAuthentication(request)
    target = inventory.resolveTrustedResource(request.resourceRef)
    assertAuthorized(principal, "resource.delete.request", target)

    plan = planner.previewDeletion(target)
    assertNoMandatoryGuardrailViolation(plan)

    op = operationStore.createImmutableIntent(
        requester=principal.ref,
        target=target.resourceRef,
        action="delete",
        planDigest=plan.digest,
        stateGeneration=plan.stateGeneration
    )
    if plan.needsApproval:
        approvalService.requestReview(op, plan)
    else:
        operationStore.markEligible(op)
        queue.send({operationId: op.id, generation: op.generation})

WORKER:
    verifyServiceIdentityAndTenantScope()
    op = operationStore.loadTrustedOperation(event.operationId)
    atomicClaimOnlyIfEligible(op, event.generation)
    revalidateAuthzPolicyApprovalPlanAndState(op)
    grant = credentialBroker.issueScopedGrant(op)
    executeExactApprovedPlanIdempotently(op, grant)
    verifyProviderAndCatalogConditions(op)
    auditEveryTransition(op)
~~~

**Discussion:** Under which policy should a request approved before the requester switched teams be allowed to proceed? If the provider does not support scoping credentials down to a single resource ID, how do account/namespace segregation and control-plane guardrails compensate? How do you distinguish operation states (`Rejected`, `Queued`, `RecoveryRequired`) from resource states (`Ready`, `Retained`, `Deleted`)?

Conclude the exercise with **negative tests**, especially direct API calls and forged messages published to a sandbox queue—never test deletion against real production resources.

## 30. Acceptance checklist: impossible to bypass via UI, API, or worker

- [ ] Hiding/showing UI buttons is UX assistance only, never the final enforcement gate.
- [ ] API validates sessions/tokens for issuer, audience, signature, lifetime, and token purpose.
- [ ] Principals map from trusted sources; client-declared `userId`, `roles`, and `ownerTeam` are ignored.
- [ ] AuthZ checks exact action, stable `resourceRef`, tenant, service, environment, and ownership.
- [ ] Nested/source/target resource references are all authorized appropriately.
- [ ] API prevents BOLA/IDOR when callers alter URL, query, or body resource IDs.
- [ ] Permissions for reading metadata, reading plan/state/secrets, and mutations are separated.
- [ ] API never enqueues privileged operations before completing mandatory checks.
- [ ] Approval API verifies reviewer, role, SoD, and plan digest without trusting client `approvedBy`.
- [ ] Operations persist immutable intent, target, request revision, plan, policy, and risk classification.
- [ ] Clients cannot modify trusted operation status, approval, or executor fields via API.
- [ ] Queues carry only minimal operation references and generations—no raw secrets or plans.
- [ ] Producer/worker queue ACLs and service authentication are enforced.
- [ ] Workers claim only eligible operations in their allowed tenant/capability, checking generation/version.
- [ ] Workers reject raw cloud commands or user-supplied IAM admin roles.
- [ ] Workers revalidate resource ownership, requester/delegation, policy, approval, and plan before apply.
- [ ] Operation queues/locks and IaC state locks govern concurrency without replacing AuthZ.
- [ ] Retries, duplicates, replays, and out-of-order messages cause no unauthorized side effects.
- [ ] Credential brokers issue scoped, short-TTL execution identities with audits where supported.
- [ ] Cloud/account/cluster policies cap blast radius if the control plane has bugs.
- [ ] Compensation/rollback requires separate authorization when potentially destructive.
- [ ] Retention, legal hold, data class, and shared consumer guardrails cannot be bypassed.
- [ ] Backend 202 or IaC apply success does not equal Ready before verification.
- [ ] Internal/admin/debug/webhook/GitOps paths all enforce appropriate PEPs.
- [ ] PDP/directory outages never cause privileged operations to fail-open automatically.
- [ ] Resource owner transfers, membership revocations, and stale plans/approvals follow explicit policy.
- [ ] API/CLI distinctly report `Unauthenticated`, `Forbidden`, `ApprovalRequired`, `PolicyDenied`, `PlanStale`, and `RecoveryRequired`.
- [ ] Error messages never disclose resources belonging to tenants/teams outside viewing scope.
- [ ] Audits connect requester, decision, approval, operation, worker identity, provider calls, and outcomes.
- [ ] Direct-API call tests assert zero unauthorized provider calls, not merely HTTP status codes.
- [ ] Worker tests cover queue injection, replay, cross-tenant claims, stale permissions, forged approvals, and partial failures.
- [ ] End-to-end tests, failure-injection, security regressions, and worker recovery runbooks exist.
- [ ] Metrics track AuthZ latency, revocation propagation, job integrity, denial quality, and developer experience.

### Conclusion

**Enforcing permissions at the API and worker rather than only hiding UI buttons** is a foundational requirement for an Internal Developer Platform enabling developers to create services, provision resources, and deploy safely. A hidden button cannot stop an HTTP request; an API returning 202 does not ensure a job is authorized to execute; and a worker holding strong cloud credentials must never decide actions from untrusted queue messages.

A durable design pairs **resource-level AuthN/AuthZ at the API, protected operation intent, plan-bound approvals, service-to-service authentication, worker revalidation, least-privilege execution, idempotency, and observed verification**. When every path—portal, CLI, GitOps, retries, and workers—obeys the same testable, auditable authorization contract, paved roads stay convenient without opening backdoors into organizational infrastructure.
