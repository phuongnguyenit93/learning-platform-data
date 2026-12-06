# Enforcing Policies at Request Time, Execution Time, and Runtime

## 1. The Problem: Is a Decision Valid Today Still Valid When the Resource Is Created?

An **Internal Developer Platform (IDP)** enables developer teams to self-create services, provision resources, and deploy through controlled **golden paths**. A seemingly simple database creation action can traverse many systems: developer portal/CLI, self-service API, identity directory, service catalog, policy engine, quota ledger, approvals, workflow queue, IaC runner, cloud API, GitOps, Kubernetes, and monitoring.

The problem arises when **request submission time** does not coincide with **actual side-effect time**. Suppose:

- At 09:00, a developer on the `checkout` team requests a staging PostgreSQL database. Policy permits the small profile, and quota has one slot left.
- At 09:03, the operation enters the queue, yet the cloud provider is slow; the request sits in `ACCEPTED`, with no resource created yet.
- At 09:08, the product owner temporarily suspends the `checkout` tenant due to a security incident.
- At 09:10, a worker picks up the job and prepares to call the cloud API. If the worker blindly trusts the 09:00 permit result, it may create a resource in violation of current policy.
- At 09:20, suppose the resource was eventually created. An out-of-band operator changes the configuration to make the database public. Checking policy at request time cannot detect or remediate this operational drift.

Therefore, the lesson **"Enforcing Policies at Request Time, Execution Time, and Runtime,"** part of the **Multi-Team Policies** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, focuses on **three complementary policy enforcement moments**:

1. **Request-time/admission policy:** Should this intent from this principal be accepted for the chosen tenant/resource/profile?
2. **Execution-time policy:** Immediately before side effects, is execution still valid, and are workers/providers constrained by matching technical permissions?
3. **Runtime/continuous policy:** After creation, does the resource continue complying with policies, desired state, and required operational conditions?

All three phases require a consistent model of **identity, ownership, policy versioning, resource bindings, and auditing**, yet each phase handles different types of evidence and failures. Never evaluate a rule once and copy the `PERMIT` result forever.

**After this lesson**, learners can design Policy Enforcement Points, phase-specific policies, re-evaluation rules, quotas/approvals, unavailable-authority behavior, drift reconciliation, exception workflows, and test suites for a multi-team IDP.

> **Overarching principle:** An accepted request does not mean side effects have occurred; a provisioned resource does not mean it stays compliant; compliance verified yesterday does not prove it remains true today.

## 2. What Is a "Policy" in a Multi-Team IDP?

A policy is an **authoritative rule** defining which actions are permitted, forbidden, or require additional conditions for a specific subject and resource. It is not merely a config file or a portal UI button-visibility rule.

A decision may depend on:

| Attribute Group | Examples | Common Authoritative Source |
| --- | --- | --- |
| Subject/actor | Developer, CI bot, platform operator | Identity provider, workload identity |
| Memberships and grants | Which teams, roles in product tenant | Directory + access-grant registry |
| Tenant hierarchy | Organization → product → team | Tenant registry |
| Action | `service.create`, `database.resize`, `deployment.promote` | Capability catalog, API contract |
| Resource ownership | Which tenant, service, and env own the DB | Resource registry/bindings, catalog write source |
| Environment | dev, staging, production | Validated service/environment mapping |
| Template/profile | `http-api` v2, `postgres-small`/`ha` | Versioned template/capability registry |
| Security obligations | Encryption, private networking, backups | Security/policy registry |
| Capacity/quota | DB count, storage GiB, concurrent jobs | Transactional quota ledger |
| Cost/budget | Cost forecast and approved cap | Budget authority, pricing model |
| Approval | Approver, scope, and validity | Designated approval system |
| Observed state | Resource tags, encryption status, readiness | Provider/Kubernetes/observer |

### 2.1. Distinguishing Four Rule Categories

- **Authorization:** who has permission to do what on which resources.
- **Admission/governance:** whether profile, region, template, quota, approval, or cost are valid to accept a change.
- **Configuration/compliance:** whether resources have encryption, backups, network segmentation, labels, and proper standards configured.
- **Operational safety:** whether a change is eligible to proceed given health gates, change freezes, circuit breakers, production incidents, and pre-deletion retention.

These rules often combine yet **do not replace one another**. Someone authorized to deploy to production may still be blocked because an image lacks valid provenance or a deployment freeze is active. A properly encrypted resource does not prove the caller is allowed to own it.

### 2.2. Decisions Are Not Necessarily Binary

A useful policy API can return:

- **PERMIT:** accepted within the verified scope.
- **DENY:** conditions not met, with a reason code.
- **REQUIRES_APPROVAL:** can proceed following an authoritative decision.
- **PERMIT_WITH_OBLIGATIONS:** permitted provided quota is reserved, labels are attached, encryption is enabled, or mandatory verification succeeds.
- **INDETERMINATE/ERROR:** cannot verify due to missing/stale data or policy service failure; **not equivalent to PERMIT**.

Implementations may define other internal statuses, yet must keep **decision outcome**, **enforceable obligations**, and **errors from insufficient evidence** clearly separated.

## 3. Three Policy Enforcement Phases: Comparison Table

| Dimension | Request Time (Request/Admission) | Execution Time (Execution) | Runtime (Runtime/Continuous) |
| --- | --- | --- | --- |
| Question | Should we accept this intent? | May we execute this side effect right now? | Does the resource remain compliant? |
| Enforcement points | Self-service API, form submission backend, PR/CI gate | Workflow worker, IaC plan/apply gate, GitOps/CD gate, provider IAM | Kubernetes admission/controllers, cloud policy scanners, GitOps reconcilers, runtime security/monitoring |
| Primary data | Verified actor, tenant grants, profile, quota, budget, approval | Operation snapshot, resource binding, active grants/policy, plan, target scope | Desired + observed state, current policy, ownership, drift evidence |
| Primary responses | Deny, approval, accepted operation | Execute, pause, replan, fail/needs attention | Compliant, violation, unknown, remediation |
| Consistency | Sufficiently fresh authority, atomic quotas | Anti-TOCTOU, idempotency, and rechecks | Eventual consistency with freshness/`lastObservedAt` |
| Typical failures | Stale membership, quota race, policy outage | Revoked permission, plan drift, timeout after side effect | Config drift, out-of-IDP resources, observer outage |
| UX | Why creation was/wasn't allowed | Progress and waiting/blocked steps | Current health and compliance status |
| Audit | Who requested, which policy permitted | Which actor/worker executed, with what rights and plan | Who/what event caused drift, how resolved |

**Design condition:** the backend may consolidate roles into one service or split them into many, yet these **logical responsibilities** must still exist. Adding a central policy engine creates zero safety if enforcement points in cloud, GitOps, or databases bypass its results.

### 3.1. Distinguishing Operation History from Current Compliance

- **Operation SUCCEEDED:** a request satisfied its committed completion conditions when it finished.
- **Resource COMPLIANT:** the resource satisfies policy evaluated under the relevant version/scope and freshest evidence.
- **Runtime HEALTHY:** the application/resource operates within readiness/telemetry thresholds.

These three states **are not synonymous**. A database provisioned successfully last week can be changed to public today; the historical operation remains `SUCCEEDED`, while current compliance must transition to `VIOLATION`.

## 4. Designing PEP, PDP, PIP, and Authoritative Sources

A policy architecture typically separates:

- **Policy Enforcement Point (PEP):** where actions are blocked, permitted, or obligations enforced — e.g., IDP API, worker pre-provider call, IaC plan gate, Kubernetes admission, or provider IAM.
- **Policy Decision Point (PDP):** where rules are evaluated and decisions made. Can be a policy service, versioned evaluation library, or target-system policy mechanism.
- **Policy Information Point (PIP):** where evaluation attributes are retrieved, such as directories, catalog write models, tenant registries, resource inventories, and quota ledgers.
- **Policy Administration/Registry:** where policies are defined, approved, versioned, rolled out, and revoked.

Every component need not be a separate microservice. More important are **which PEP trusts which data, when rechecks happen, who can change policies, and how decisions are audited**.

~~~mermaid
flowchart TD
    Dev["Portal / CLI / CI bot / Git PR"] --> Gate["Request PEP: IDP API or PR gate"]
    Gate --> PDP["Versioned policy decision"]
    Dir["Identity, team grants"] --> PDP
    Tenant["Tenant + resource ownership"] --> PDP
    Rules["Policy registry + exceptions"] --> PDP
    Quota["Quota reservation authority"] --> Gate
    PDP --> Gate
    Gate --> Ops["Durable operation + intent + audit"]
    Ops --> WF["Workflow/orchestrator"]
    WF --> ExecGate["Execution PEP: plan/step gate"]
    ExecGate --> PDP
    ExecGate --> Adapter["Scoped provider adapter / IaC / GitOps"]
    IAM["Provider IAM / admission controls"] --> Adapter
    Adapter --> Resource["Cloud / Kubernetes resources"]
    Resource --> Observer["Observer: actual state + revision"]
    Rules --> RuntimeGate["Runtime/compliance policy"]
    Observer --> RuntimeGate
    RuntimeGate --> Findings["Compliance findings / remediation proposal"]
    Findings --> Ops
    Findings --> Query["Authorized catalog + operation status"]
~~~

The policy decision flow in the diagram is **shared logic**. You may run a PDP near the API, dedicated controllers, and cloud-native guardrails together. If a central policy engine fails, PEPs must follow an **explicit fail-safe contract**, never permitting everything by default.

### 4.1. Securing Data at the PIP

The PDP must never read `ownerTeam` and `userRole` straight from a frontend payload and trust them. Users can pick a target tenant via URL, yet decisions must rely on **verified subject identities and grant relationships**. A catalog search index is a convenience projection for UI, not a substitute for directory/entitlement/quota authorities.

### 4.2. Target-System Enforcement Rights

If the workflow API allows creating a staging DB while workers hold global cloud-admin roles, a code bug could create a production DB. Use **defense in depth** across provider accounts, IAM roles, regions, workspaces, namespaces, networking, and admission controls. API PEPs and cloud permissions must reinforce each other.

## 5. Request Context and the Evidence Chain

Every side-effecting action needs a **validated tenant context** with provenance. For example, a developer on `checkout-backend` wants to create staging PostgreSQL for `checkout-api`:

~~~json
{
  "subject": {
    "principalId": "user-741",
    "principalType": "human",
    "authenticatedBy": "organization-oidc"
  },
  "target": {
    "tenantId": "tnt-checkout",
    "serviceId": "checkout/checkout-api",
    "ownerTeamId": "team-checkout-backend",
    "environment": "staging",
    "logicalResourceId": "tnt-checkout/checkout-api/staging/postgres"
  },
  "requestedAction": "managed_postgres.create",
  "requestedProfile": "postgres-small",
  "requestedTemplateVersion": "managed-postgres@4.1.0",
  "expectedDesiredRevision": "db-spec-v7"
}
~~~

Fields like `tenantId`/`ownerTeamId` in the request are **target proposals** that must be verified via the tenant registry, service metadata authority, and grants. The backend must never infer user authorization merely because the user supplied matching IDs.

### 5.1. How Should Evidence Be Packaged?

A durable operation can store:

- **Actor context:** principal ID, user/bot, team membership reference at request time, on-behalf-of subject if any.
- **Tenant/resource scope:** immutable tenant ID, parent lineage or reference, logical resource ID, environment, provider/account mapping.
- **Intent:** action, profile, input digest, template/module version, desired revision.
- **Policy evidence:** decision ID, policy bundle version/hash, reason, obligations, `evaluatedAt`, expiry if any.
- **Quota/budget:** reservation ID, cost estimate reference, pricing version, approval ID/scope.
- **Execution:** checkpoint, step ID, run ID, service identity, external resource ID, observed state.
- **Audit:** correlation ID, timestamps, decision changes, approvers/interventions.

**Never store tokens, passwords, or raw secret values** in the operation database, event payloads, logs, or developer portal. Workers obtain credentials separately under their service identity, ideally scoped and short-lived.

### 5.2. How Is Evidence Used?

Policy evidence is a **decision history** supporting replay and auditing. It is **not automatically a permanent authorization certificate**. Workers must honor expiry and re-evaluation rules before side-effecting steps; providers also enforce scope via IAM.

## 6. Phase 1 — Authentication and Admission at Request Time

The request-time phase delivers fast feedback: is the request valid, permitted, needing approval, or denied?

### 6.1. A Recommended Admission Pipeline

1. **Authenticate** the user/workload via trusted source; verify issuer, audience, expiry, and scope.
2. **Resolve tenant** from target and grants; distinguish team members, service owners, and delegated SREs.
3. **Validate request schema:** input types, profile, environment, template version, logical IDs.
4. **Check entitlement:** which capabilities/profiles/regions/providers may the tenant use?
5. **Apply organization/product/team guardrails:** encryption, backups, networking, retention, data residency, and approvals.
6. **Check quota and budget policies:** quotas across scopes, hard/soft limits, estimated costs, and requirements.
7. **Reserve quota atomically** or apply concurrency-safe admission controls.
8. **Persist intent and policy evidence** in a durable operation store, with an outbox for async workflows.
9. **Return an operation ID or reasoned denial**, avoiding long-running side effects inside HTTP handlers.

### 6.2. API Contract and Outcome Types

~~~http
POST /v1/tenants/tnt-checkout/databases HTTP/1.1
Authorization: Bearer <verified-access-token>
Idempotency-Key: checkout-db-staging-v7
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "environment": "staging",
  "profile": "postgres-small",
  "region": "approved-region-1",
  "templateVersion": "managed-postgres@4.1.0"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-710
Content-Type: application/json

{
  "operationId": "op-710",
  "status": "PENDING",
  "target": "tnt-checkout/checkout-api/staging/postgres",
  "policyDecisionRef": "decision-220",
  "quotaReservationRef": "reserve-305"
}
~~~

This is a hypothetical endpoint. **202 Accepted** only proves the operation was accepted under durability guarantees; it does not prove the provider has created the resource. For requests needing approval, you may return `202` with `WAITING_APPROVAL` or a separate approval-request resource, provided semantics are clear.

### 6.3. Classifying Admission Errors

| Scenario | Example Error Code | Sensible Outcome |
| --- | --- | --- |
| Unauthenticated | `UNAUTHENTICATED` | Require valid login/token |
| No grant on tenant | `TENANT_ACCESS_DENIED` | Deny, do not call provider |
| Profile not permitted | `CAPABILITY_NOT_ENTITLED` | Deny with list of permitted alternatives |
| Quota exhausted | `TENANT_QUOTA_EXCEEDED` | Do not reserve; suggest cleanup/increase |
| Request needs approval | `APPROVAL_REQUIRED` | Create request or await authorized approver |
| Insufficient budget per policy | `BUDGET_ADMISSION_DENIED` | Deny spend-increasing request, keep cleanup path |
| Policy authority unavailable | `POLICY_INDETERMINATE` | Fail safely for sensitive actions |
| Target resource being created | `RESOURCE_CONFLICT` / `IN_PROGRESS` | Return related operation or guided conflict |
| Invalid payload | `VALIDATION_FAILED` | Return field errors, do not hold quota |

Codes are illustrative; HTTP status codes belong in the API contract, and not every error must map to a single status code.

### 6.4. The Portal Is Not the Only Trusted PEP

The portal can hide forbidden profiles or explain approvals, yet **CLIs, CI bots, ChatOps, and API clients** must all go through backend checks. The same action must receive consistent guardrails, quotas, and error semantics regardless of presentation channel.

## 7. Phase 1 Must Stay Accurate Under Quota Contention

A rule like "if current database count < 10, allow creation" is unsafe under concurrent requests.

### 7.1. TOCTOU in Quotas

**Time-of-check-to-time-of-use (TOCTOU)** occurs when a condition is checked at time A, yet data changes before the result is used at time B. Two requests both observing "one slot left" and proceeding to create will exceed the limit.

The **quota ledger** needs an **atomic reserve-if-capacity** operation spanning all relevant scopes:

- Organization total.
- Product tenant.
- Team or service scope.
- Environment/resource class.
- Provider account capacity if managed as a shared pool.

If one scope is out of quota, the transaction must not hold partial reservations in other scopes.

### 7.2. Reservation States

A clear model includes:

- **RESERVED:** capacity held for an unfinished request.
- **ACTIVE:** resource confirmed to exist and occupying usage.
- **RELEASING:** deletion requested; absence not yet verified.
- **RELEASED:** legitimately freed.
- **UNCERTAIN:** provider may have created/deleted it, unverified.

If an operation fails after the DB was created, quota **is not automatically released** just because the operation is `FAILED`. Verified cleanup or ownership transfer is required.

### 7.3. What If Quota Ledger and Operation Store Are Separate Data Sources?

If in the same database/transaction, reservation and operation/outbox can be written consistently. If across two separate systems, an explicit protocol is required:

1. Reserve with semantic idempotency key, TTL, and operation link.
2. Persist operation.
3. If persist fails, compensate/release once no side effect is confirmed.
4. If the API crashes mid-way, a reconciler finds orphan reservations and resolves them after reconciliation.
5. If an operation is accepted, workers must not execute if the reservation is invalid under chosen rules.

One HTTP call to Reserve followed by one HTTP call to Create does not turn two systems into an ACID transaction. Never claim **exactly once** with only message queues and retries.

## 8. Phase 1 Must Manage Policy Versions and Approval Scopes

For long-running golden paths, request-time permission results must be auditable by policy version.

~~~json
{
  "decisionId": "decision-220",
  "operationId": "op-710",
  "phase": "REQUEST_ADMISSION",
  "evaluatedAt": "2026-12-01T09:00:00Z",
  "policyBundleRef": "org-guardrails@v12",
  "tenantPolicyRef": "checkout-tenant@v7",
  "principalGrantRef": "grant-checkout-dev@rev31",
  "decision": "PERMIT_WITH_OBLIGATIONS",
  "reason": "STAGING_PROFILE_ALLOWED",
  "obligations": [
    "HOLD_ATOMIC_QUOTA_RESERVATION",
    "ENCRYPT_DATABASE",
    "PRIVATE_NETWORK_ONLY",
    "VERIFY_DATABASE_READY"
  ]
}
~~~

This example is an academic schema. **Policy version** traces why a request was admitted, yet does not automatically dictate which policy applies at every subsequent step.

### 8.1. Approvals Are Scoped Resources

An approval should capture:

- Approved operation/target and action.
- Tenant, environment, resource profile, and maximum capacity.
- Expected revision/input digest.
- Approver, rationale, and timestamp.
- Expiry, single-use or capped reuse.
- Permitted policy version/exception.
- Mandatory rechecks if target or policy changes materially.

An approval for `postgres-small` in staging **cannot be reused** to create `postgres-ha` in production by tampering with a profile in a message queue.

### 8.2. Distinguishing Version Pinning from Policy Freezing

**Pin versions** of templates, modules, and intents so workflows execute the approved configuration; **never freeze all security guardrails indefinitely**. For instance, a new policy banning public databases due to a critical vulnerability may need to apply to pending operations as well.

## 9. Phase 2 — Enforcing Policies Before Side Effects

A worker picks up a `PENDING` operation minutes or hours later. By then, the environment may have changed:

- The user left the team or their token was revoked.
- The tenant was suspended or changed owners.
- The quota reservation expired.
- Budgets/approvals are no longer valid.
- The profile/region was deprecated.
- Provider account mappings were updated.
- The IaC plan diverges from intent.
- A new security policy prohibits a configuration.

**A common design flaw** is having workers read only a stored `Permit` boolean on the operation and call cloud APIs using broad credentials.

### 9.1. Execution Gate

Before real side-effecting steps, workers should:

1. Load the committed operation and validated context from durable storage.
2. Claim via lease/checkpoint/optimistic concurrency to prevent unauthorized concurrent execution.
3. Verify operation status, cancel/freeze state, and idempotency.
4. Verify resource bindings, tenant ownership, environment, and account mapping.
5. Confirm quota reservations/approvals remain valid per policy.
6. Re-evaluate **rules requiring current state**; check for new security prohibitions.
7. Confirm input digest, template/module version, and expected desired revision remain unchanged.
8. Enforce provider IAM and target constraints.
9. Run idempotent actions or observe-before-retry if prior side effects are ambiguous.
10. Checkpoint results with external ID, effective policy/approval, and timestamps.

Not every minor log-reading step requires calling the policy service. Classify **side-effect risk** to size gates: creating DBs, changing IAM, opening public endpoints, or deleting production require stronger checks than sending a notification.

### 9.2. Distinguishing Permission to Create an Operation from Permission to Run a Step

An operation may remain valid as **request history**, while the upcoming step is blocked because the tenant was suspended. Do not delete the operation; transition its state to `WAITING_POLICY`, `BLOCKED_POLICY_CHANGED`, `NEEDS_APPROVAL`, or `NEEDS_ATTENTION` per your published state machine, with a reason. Developers need to know not that "the API wrongly accepted it," but that execution conditions **have changed**.

## 10. Re-evaluation Rules: Pin Intent, Refresh Permissions

You cannot apply a blanket "always use latest policy" or "always use request-time policy" rule to everything. Group rules instead.

| Condition Type | Usually Sensible Strategy | Reason |
| --- | --- | --- |
| Selected template/module version | Pin to operation; change via new revision/approval | Avoid shifting executable code mid-workflow |
| Input/logical resource ID | Immutable or optimistic-versioned | Prevent target swapping after permit |
| Newly issued public-DB security ban | Re-evaluate before side effects; can block | Emergency guardrails must take effect |
| Tenant suspension | Re-evaluate before critical writes | Tenant is currently barred from expanding resources |
| User membership revocation | Clear rule by action type: recheck current rights or require delegated approval | Do not turn stale permits into permanent rights |
| Quota reservation | Check reservation ID/expiry/concurrency and actual usage | Capacity may have shifted |
| Approval | Check scope, TTL, revocation, and expected input | Prevent reusing approvals for altered changes |
| Budget forecast | Can re-evaluate by risk/tolerance and data period | Costs evolve; avoid infinite holds |
| Resource encryption/region | Recheck at plan and provider/admission | Must match actual configuration |
| Service health gate | Use fresh observed state right before rollout | Request-time health may be stale |
| Cleanup retention | Check current state right before delete | New data may have arrived since request |

### 10.1. Limits of Re-evaluation for Long-Running Operations

A provisioning workflow may span steps: create repo, provision DB, update Git, deploy, and test. If policy changes after the DB is created, you cannot "undo the past." **Distinguish completed steps, unexecuted steps, and existing resources**, then choose pause, remediation, compensation, or manual review. Never automatically delete a DB containing data just because a new rule bans creating that DB type.

### 10.2. Consistent Enforcement Across Worker Replicas

Worker A and Worker B may run different policy bundles during a rollout. Record the **policy bundle hash/version**, use canaries, consistency strategies, and checks to prevent two workers from making conflicting decisions on the same operation. If exact snapshots are needed, the policy registry must retain versioned bundles long enough; if current security rules are needed, workers must sync critical revocations rapidly with fail-safe behavior.

### 10.3. TOCTOU Windows Cannot Be Reduced to Zero by Rechecking Alone

Even after a worker checks "tenant still has permission," permissions can change before the cloud API processes the call. Reduce risk with:

- Short-lived, narrowly scoped credentials.
- Provider IAM/organization policies enforced at write time.
- Target identity/version checked upon use.
- Operation concurrency/leases and quota reservations.
- Audits and runtime reconciliation detecting divergence.

Never promise **a single pre-call check guarantees correctness under all races**.

## 11. Workflows and Policy Gates with Checkpoints

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Request PEP / IDP API
    participant PDP as Policy authority
    participant Store as Operation + quota state
    participant Queue as Durable queue
    participant WF as Worker / execution PEP
    participant IaC as IaC plan / provider adapter
    participant Cloud as Cloud API / IAM
    participant Observer as Runtime observer

    Dev->>API: Create checkout staging DB
    API->>PDP: Evaluate AuthZ + entitlement + guardrails
    PDP-->>API: Permit with obligations
    API->>Store: Reserve quota + persist intent/outbox
    API-->>Dev: 202 + operation ID
    Store-->>Queue: Durable work event
    Queue->>WF: Deliver operation reference
    WF->>Store: Claim + load policy evidence + resource scope
    WF->>PDP: Re-evaluate critical rules / current grants
    PDP-->>WF: Permit or block
    alt Allowed to execute
        WF->>IaC: Plan pinned module + expected target
        IaC-->>WF: Plan diff, resource/profile/account scope
        WF->>PDP: Evaluate actual plan and approval scope
        PDP-->>WF: Plan permitted
        WF->>Cloud: Scoped apply / ensure with idempotency
        Cloud-->>WF: External resource ID / remote job
        WF->>Store: Checkpoint + ownership binding
        WF->>Observer: Verify resource + desired/observed conditions
        Observer-->>WF: Ready + compliant / pending / violation
        WF->>Store: Completion status + evidence
    else Revoked or changed
        WF->>Store: BLOCKED_POLICY_CHANGED + audit
    end
    Dev->>API: Read authorized operation status
    API->>Store: Query operation
    Store-->>API: Phase + reasons
    API-->>Dev: Actionable result
~~~

### 11.1. Workers Must Distinguish Denials from Infrastructure Failures

- **Policy DENY:** stop or route to approval per rules; do not retry infinitely.
- **Policy service ERROR/timeout:** treat as `INDETERMINATE` per risk tier; usually avoid sensitive side effects.
- **Provider 429/5xx:** infrastructure error eligible for budgeted/backoff retries; do not convert into policy `DENY`.
- **Approval expired:** require re-approval or a new request; do not proceed on stale authorization.
- **Provider create timeout after side effect:** transition to `UNKNOWN_OUTCOME`, look up the resource before recreating.
- **Operation canceled:** inspect lifecycle side effects; do not auto-release quota if the resource exists.

### 11.2. Execution Gate Pseudocode

~~~ts
// Illustrative pseudocode; not an SDK or production implementation.
async function executeProvisioning(operationId: string) {
  const operation = await operations.claimWithLease(operationId);
  const target = await resources.verifyBoundTarget(operation.target);

  if (!operation.isExecutable()) {
    return operations.recordNoop(operationId);
  }

  const decision = await policy.evaluate({
    phase: "EXECUTION",
    actorRef: operation.actorRef,
    tenantId: operation.tenantId,
    action: operation.action,
    target,
    intentDigest: operation.intentDigest,
    policyEvidence: operation.requestDecisionRef
  });

  if (decision.kind !== "PERMIT") {
    return operations.blockWithReason(operationId, decision);
  }

  await quota.requireValidReservation(operation.quotaReservationRef);
  const plan = await provider.plan(operation.pinnedSpec, target);

  await policy.requireApprovedPlan({
    tenantId: operation.tenantId,
    plan,
    approvalRef: operation.approvalRef
  });

  // createOrObserve must be idempotent or observe-before-create.
  const handle = await provider.createOrObserve(
    operation.logicalResourceId,
    operation.idempotencyToken,
    plan
  );

  await resources.storeExternalHandle(operationId, handle);
  return operations.checkpoint(operationId, "PROVISIONING");
}
~~~

**Warning:** this pseudocode omits rollbacks, transaction/outbox patterns, optimistic revisions, fencing tokens, retries, and timeout budgets. Leases must guard against stale workers continuing after losing a lease; use fencing/idempotency tokens where providers support them. There is no shared ACID transaction with cloud APIs.

## 12. Phase 2 Integrating IaC, CI/CD, and GitOps Along Proper Boundaries

An IDP should not replace every execution tool. Instead, it should place **policy gates** where sufficient decision context exists and respect desired-state ownership.

### 12.1. CI/Build Gates

Before build/release, check:

- Permitted repository/commit and trusted trigger source.
- Bot workload identity bound to repo/branch/environment.
- Artifact signature/provenance or matching vulnerability policy.
- Production approvals and change windows.
- Resource quotas or concurrent builds if applicable.
- Approved template/build pipeline versions.

If a PR from an untrusted fork triggers a build, never grant that job access to production deploy tokens merely because pipeline config is shared.

### 12.2. IaC Plan Gates and Apply Gates

A plan containing **concrete resource changes** should be checked prior to apply:

| Plan Outcome | Rules Typically Needed |
| --- | --- |
| Create staging `postgres-small` DB | Correct entitlement, region, tenant/account, encryption |
| Create public ingress | Meets domain/approval/network requirements |
| Change private DB to public | `DENY` if forbidden by parent guardrail |
| Increase storage or compute | Recheck quota/budget; hold additional reservation |
| Destroy database | Check ownership, retention, backups, approvals |
| Modify IAM roles | Check privilege escalation, segregation of duties |
| Alter shared network | Granted owners/operators only, blast-radius review |

An **approved plan** must be bound to a digest/revision/input snapshot. If state or spec changes before apply, **re-plan and re-evaluate**, never applying a stale permit from an older plan.

### 12.3. GitOps Retains Desired-State Ownership

If Git is the authoritative source for Deployments, the portal/CLI should open PRs or modify via an authorized ownership API, letting the GitOps controller reconcile. Do not let workflows directly scale a Deployment while Git retains the old replica count, as the controller will overwrite it.

Gates can sit at:

1. **Pre-merge:** policy-as-code/approvals on pull requests.
2. **Post-merge/pre-sync:** controller verifies source/path/namespace/cluster and effective policy.
3. **Admission:** Kubernetes blocks invalid manifests at the API server.
4. **Continuous:** observer detects post-apply drift/violations.

**PR merged** does not mean the workload is Ready and compliant. A controller may not have synced yet, or admission may have rejected the resource.

## 13. Phase 2 Using Provider IAM and Admission to Prevent Bypasses

If the IDP API blocks large profiles while workers retain cloud roles able to create any database in any account, a script, misconfiguration, or spoofed queue message can bypass the API PEP.

### 13.1. Provider-Level Constraints

- Cloud roles/sessions scoped by account, region, resource kind, and action.
- Permission boundaries/organization guardrails where supported by the provider.
- IaC workspace/state/backend access per tenant and environment.
- Kubernetes service accounts constrained to namespaces/kinds.
- Kubernetes admission for schemas, security contexts, labels, and image policies.
- Network egress and endpoint allowlists for adapters.
- Short-lived workload credentials, rotation, and auditing.

For instance, a staging worker should not hold a role able to delete production DBs. Technical permissions follow **job responsibilities and resource scope**, not the presence of a "staging button" in the portal.

### 13.2. When a Provider Rejects After the IDP Permitted

A provider returning 403/IAM denied is the **last line of defense**, not evidence that IDP request policy succeeded. Classify why:

- Provider policy tightened via security update → mark operation `BLOCKED`/`NEEDS_ATTENTION`, sync policy context.
- Worker targeted wrong account/region → integration bug, fix adapter.
- Expired token → auth infrastructure failure.
- Resource changed owner → conflict, halt destructive writes.
- Provider limit or quota exhausted → capacity failure, not authorization.

Never blindly "escalate the worker's role" to clear an error before verifying root cause; that can accidentally erase a safety boundary.

## 14. Phase 3 — Enforcing Policies During Runtime Operations

Once workflows finish creating resources and operations report `SUCCEEDED`, risk is not over. Resources can be altered by:

- Operators using the cloud console or Kubernetes API.
- Another pipeline bypassing the IDP.
- GitOps reconciliation after a new merge.
- Provider default updates or semantic changes.
- Resource ownership transfers or tenant suspension.
- Security policy upgrades.
- Cloned resources, region shifts, opened public endpoints, or lost backups.
- Expiring or unexpectedly widened service accounts.

The **runtime/continuous policy** phase must know **what state resources are currently in**, whether they **comply with current policies and committed obligations**, and if non-compliant, whether to **report, block further changes, or remediate**.

### 14.1. Where Enforcement Can Occur

| Point | Control Type | Notes |
| --- | --- | --- |
| Kubernetes admission webhook or policy | Blocks invalid resource configs on create/update | Does not catch all out-of-API changes or runtime state |
| GitOps reconciler | Maintains approved desired config | Does not prove desired config matches new policies |
| Cloud org policy / IAM / config control | Constrains rights/configs inside provider accounts | Depends on provider capabilities and actual scope |
| Cloud/Kubernetes config scanner | Checks drift/violations on schedule/events | Has latency; needs freshness and owner |
| Runtime security/observability | Detects abnormal behavior or health | Does not replace admission/authorization |
| Secret/certificate rotation controller | Enforces expiry/rotation obligations | Should avoid breaking runtimes if possible |
| Cost/quota reconciler | Reconciles actual usage against ledger | May require intervention for unknown resources |
| IDP compliance reconciler | Links findings to tenants/services and policies | Should not arbitrarily modify resources without authority |

### 14.2. Never Use a Single `compliant` Flag

A single resource can simultaneously be:

- **Encryption compliant:** True.
- **Approved region compliant:** True.
- **Backup policy compliant:** False.
- **Quota usage:** Over-limit due to migration.
- **Runtime health:** Degraded.
- **Policy evaluation:** Unknown due to overdue observer.

Statuses should track **per-rule conditions and evidence sources**, not collapse into one success boolean that obscures cause and timestamp.

### 14.3. Runtime Controls Need Not Be Executed Directly by the IDP

A cloud-native controller may enforce network policies; GitOps maintains desired state; monitoring fires alerts; the IDP aggregates **ownership, remediation workflows, and developer experience**. The platform need not build a custom controller for every policy when a trusted system already owns that capability.

## 15. Distinguishing Admission, Audit, and Remediation at Runtime

There are three common runtime strategies with distinct risk profiles.

| Mode | Behavior | When Appropriate | Risks to Manage |
| --- | --- | --- | --- |
| **Prevent/Enforce** | Blocks non-compliant changes pre-apply | Safety guardrails: public DBs, privileged pods, banned regions | Buggy policy causes outages/deployment blocks |
| **Detect/Audit** | Detects, records findings, does not auto-fix | Trialing new rules, costs, inventory, legacy migrations | Violations linger without owner follow-up |
| **Remediate** | Generates changes to restore compliance | Safely fixable configs with clear ownership | Faulty auto-fixes cause downtime, overwrite GitOps/IaC |

### 15.1. Automated Remediation Must Evaluate Impact

For example, detecting a public bucket: if clearly a safety breach, policy may auto-disable public access under approved permissions. Yet if a DB lacks backups, "delete and recreate the DB" is obviously not safe remediation.

A remediation plan needs:

1. Record finding, resource, tenant, source, policy version, and severity.
2. Verify resource binding/owner and sufficiently fresh observed state.
3. Assess whether the fix is reversible and whether it risks data loss/downtime.
4. Choose **notify**, **require approval**, **quarantine**, or **auto-remediate**.
5. Create an operation with idempotency, auditing, concurrency control, and checkpoints.
6. Execute via the desired-state owner (e.g., GitOps PR) where appropriate.
7. Verify conditions post-change; never treat "command sent" as compliant.
8. Escalate if convergence fails or policy controllers conflict.

### 15.2. Avoiding Fighting Controllers

If GitOps holds `replicas=3` while a runtime remediation controller directly scales down to `1` for budget rules, the two controllers will overwrite each other endlessly. Define **field/resource ownership**: who owns replicas, encryption flags, secret refs, policy labels, and quotas?

A strong pattern is remediation opening a pull request updating **authoritative desired state**, going through plan/approval and letting GitOps reconcile. Reserve direct emergency overrides for incident procedures paired with plans to restore the source of truth.

## 16. Desired State, Observed State, and Compliance Evidence

A continuous policy engine must distinguish:

- **Desired state:** authoritative target configuration, typically Git, tenant resource spec, or IaC source.
- **Observed state:** what the provider/Kubernetes reports for the actual resource; may lag.
- **Policy state:** rules currently applicable to the tenant/resource.
- **Operation state:** execution progress of a historical request.
- **Compliance finding:** evaluation outcome of a rule at a specific observation time and policy version.

~~~mermaid
flowchart TB
    Desired["Git / desired resource spec"] --> Reconciler["IaC / GitOps reconcile"]
    Reconciler --> Provider["Kubernetes / Cloud actual resource"]
    Provider --> Observe["Observer + resource binding"]
    Policy["Current effective policy bundle"] --> Evaluate["Compliance evaluator"]
    Desired --> Evaluate
    Observe --> Evaluate
    Evaluate --> Conditions["Rule conditions + evidence + observedAt"]
    Conditions --> Decision{"Compliant / Violation / Unknown"}
    Decision -->|"Compliant"| Catalog["IDP read model + dashboard"]
    Decision -->|"Violation"| Remediate["Ticket / approval / remediation workflow"]
    Decision -->|"Unknown"| Retry["Retry bounded + stale alert"]
    Remediate --> Reconciler
    Retry --> Observe
    Conditions --> Audit["Audit + policy metrics"]
~~~

### 16.1. A Traceable Compliance Finding

~~~json
{
  "findingId": "finding-917",
  "tenantId": "tnt-checkout",
  "logicalResourceId": "tnt-checkout/checkout-api/production/postgres",
  "ruleId": "db.encryption.required",
  "policyBundle": "org-security@v13",
  "status": "VIOLATION",
  "severity": "HIGH",
  "source": "cloud-config-observer",
  "observedAt": "2026-12-01T10:45:00Z",
  "desiredRevision": "db-prod-v18",
  "observedResourceVersion": "cloud-rev-338",
  "evidenceRef": "protected-evidence-217",
  "remediation": "REQUIRES_APPROVAL",
  "ownerTeamId": "team-checkout-backend"
}
~~~

Illustrative schema. `evidenceRef` must be access-protected and never expose credentials or sensitive data via public links.

### 16.2. Stale Is Not Compliant

If the observer stops collecting cloud data, the system must not keep reporting `COMPLIANT` forever. Attach `lastObservedAt`, policy version, and freshness thresholds, transitioning to `UNKNOWN`/`STALE` when fresh evidence disappears. "No error detected" differs from "verified error-free."

### 16.3. Multiple Types of Drift

| Drift | Example | Resolution Approach |
| --- | --- | --- |
| Configuration drift | Git specifies private endpoint; cloud is public | Verify owner, restore via desired state or emergency fix |
| Policy drift | Current policy demands different backup than creation-time policy | Evaluate grandfathering/transition/remediation |
| Ownership drift | Catalog moved tenant, yet cloud IAM still points to old one | Migration state machine + grant review |
| Quota drift | Resource exists yet ledger has not counted it | Inventory reconciliation; do not duplicate |
| Runtime drift | Deployment desired ready, actual degraded | Investigate app health/controller |
| Evidence drift | Snapshot/index too stale | Refresh/mark `UNKNOWN`, avoid blind side effects |

A resource failing `Ready` may stem from an application bug rather than a policy violation. **Policy compliance and health must be presented separately.**

## 17. Policy Changes While Operations Are Pending or Running

This requires explicit rules shared among policy owners, the platform team, and product tenants.

### 17.1. Three Effective-Time Options

- **Immediate enforcement:** rules take effect at once for unexecuted changes and/or running resources. Fits urgent safety guardrails, though it may generate remediation work.
- **Prospective enforcement:** rules apply to new operations, while existing resources/operations continue under committed terms. Fits deprecations or non-urgent policies.
- **Transition/grace period:** new rules take effect by a deadline, paired with migration plans and time-bound exceptions. Fits broad backup profile or tag/label standard changes.

Policies must state `effectiveFrom`, `scope`, `transition behavior`, and `owner` rather than merely bumping a version number.

### 17.2. Mid-Phase Policy Change Matrix

| Event | Operations Without Side Effects | Already Created Resources | Existing Runtime |
| --- | --- | --- | --- |
| Tenant suspended for security | Block/pause per policy | Keep inventory, prevent expansion; assess containment | Never auto-delete production without process |
| User leaves team | Recheck authorization/delegation | Ownership stays with tenant/service | Revoke grants/secrets where needed |
| Staging profile deprecated | May block or grandfather with deadline | Plan resize/migration | Notify end-of-support/deadline |
| Public DB detected violating guardrail | Block new creates | Block exposure, remediate per risk | Continuous alerts/lockdown |
| Product out of quota | Stop accepting new reservations | Existing resources still count usage | Cleanup/scale-down allowed |
| Billing exceeds budget | Block spend-increasing requests per policy | Never auto-destroy data DBs | Cost reduction/approval flow |
| Encryption policy tightened | Reject invalid plans | Controlled remediation/migration | Continuous audit and verification |
| Approval revoked | Block unexecuted steps | Reconcile already-executed side effects | Evaluate corrective actions |

### 17.3. Decision Rules Recorded in Policy

Metadata example:

~~~yaml
# Illustrative policy regarding effective timing.
policy:
  id: managed-db-private-endpoint
  version: 13
  appliesTo:
    environments: [staging, production]
    resourceKinds: [ManagedPostgres]
  requirement:
    publicEndpoint: false
  effectiveness:
    newOperations: immediate
    inFlightOperations: recheck-before-provider-write
    existingResources: remediate-by-deadline
    deadline: "2027-01-15T00:00:00Z"
  exception:
    allowed: true
    requiresApproval: security-owner
    maxDurationHours: 48
  enforcement:
    request: deny-invalid
    execution: deny-invalid-plan
    runtime: detect-and-remediate
~~~

This example is a logical policy model, not a runnable manifest for a specific product. For absolute rules like banning forbidden data regions, organizations may disallow exceptions altogether.

### 17.4. Notifying Developers

When a new policy blocks an operation, surface:

- Which operation and step were blocked.
- Which rule/policy version changed.
- Whether any side effects occurred and which resource IDs exist.
- The policy owner/approver and remediation path.
- Whether inputs can be fixed/resumed or a new operation is needed.
- Quota/cost status and whether the request incurs charges.

Never return a generic "Provisioning failed" error across all scenarios; developers need to know whether retrying makes sense.

## 18. Multi-Team Policy Hierarchy: Organization, Product, Team, and Resource

A multi-team IDP can use **organization → product tenant → team** for governance while services/resources retain dedicated ownership. Policies must compose in a clear order.

### 18.1. Example Permissions and Caps

| Level | Illustrative Rule |
| --- | --- |
| Organization `retail` | Production only in approved regions, encryption mandatory |
| Product `checkout` | Max 20 PostgreSQL DBs, production requires approval |
| Team `checkout-backend` | Only staging profiles small/medium, max 5 previews |
| Service `checkout-api` | Maintainer can roll out staging; production via CD gate |
| Provider account | IAM blocks public DB creation, physical capacity quotas |
| Runtime observer | Alerts if backup/encryption diverges from requirements |

**Organization policies and provider IAM need not share syntax**, yet must share semantic mappings. A team-level permit cannot relax a non-waivable upper-level deny.

### 18.2. Effective Policy

You can define a conceptual function:

**EffectiveConstraints = ParentGuardrails ∩ TenantEntitlements ∩ ActorGrants ∩ ResourceRestrictions ∩ EnvironmentRules**

The intersection symbol indicates **only what satisfies the common conditions is allowed**; it is not necessarily an operation applied literally to every rule type. Approvals, quota reservations, and cost obligations require distinct mechanisms. Define how **deny, allow, unknown, and exceptions** combine inside the policy engine.

### 18.3. Shared Resources and Cross-Team Permissions

A Kafka cluster owned by `data-platform` may serve both `checkout` and `fulfillment`. `topic.create` granted to a consumer tenant by prefix does not confer `cluster.delete`. A `checkout` developer authorized to use the cluster cannot alter global policies or another tenant's partition counts.

Across all three phases:

- **Request:** verify sharing grant, namespace/prefix, and quota.
- **Execution:** adapter runs with an identity limited to creating topics within scope, verifying cluster ownership.
- **Runtime:** observer detects topic ACL changes or quota overruns, alerting owner and consumer per scope.

### 18.4. Cross-Tenant Permission Revocation

When a grant expires, update all access paths: IDP API, CI bots/workload identities, provider IAM, Kubernetes RoleBindings, secret references, and resource-specific ACLs. Removing a role solely from a catalog projection is insufficient.

## 19. Exceptions, Approvals, and Break-Glass

An **exception** is a controlled modification of a rule; an **approval** is an authoritative decision for an action; **break-glass** is an emergency path for essential tasks when normal mechanisms fail. They must not become three names for "skip all guardrails."

### 19.1. Exception Contract

An exception should include:

- Rule ID and rationale for the exception.
- Principal/tenant/service/resource scope.
- Specific action/environment/region.
- Capacity or cost limits where applicable.
- `effectiveFrom`, `expiresAt`, and usage count limit.
- Approver following separation of duties.
- Required compensating controls and review date.
- Auditing, revocability, and pre-expiry notifications.

~~~json
{
  "exceptionId": "exc-511",
  "ruleId": "staging.db.max_storage",
  "tenantId": "tnt-checkout",
  "resourceId": "tnt-checkout/checkout-api/staging/postgres",
  "allowedOverride": {"storageGiBMax": 400},
  "approvedBy": "authorized-platform-approver",
  "expiresAt": "2026-12-15T00:00:00Z",
  "reason": "Temporary load test",
  "status": "ACTIVE"
}
~~~

No exception grants permissions if the actor lacks a grant on the target. For instance, a quota exception for `checkout` does not let `fulfillment` create resources inside `checkout`.

### 19.2. Phase Checks When an Exception Applies

- Admission must verify exception scope and expiry.
- Execution verifies it remains active, inputs are unchanged, and approval is unrevoked.
- Runtime monitors deadlines; before expiry, ensure an owner and shrink/migration plan exist rather than unexpectedly deleting data.

### 19.3. Bounded Break-Glass

When the primary policy service fails during a production incident, an emergency rollback may be needed. Break-glass routes require dedicated identities/credentials, narrow scope, auditing, escalation, expiry, and post-incident review — never an admin token sitting in the portal for anyone to invoke.

If an emergency change alters Kubernetes/cloud directly outside GitOps/IaC, resolve **desired-state drift** and document corrective actions afterward.

## 20. When Policy Authority Fails: Fail-Safe Without Making the IDP Useless

A policy service, directory, or quota ledger can become unreachable. The question is not merely **fail open vs. fail closed**, but **which capabilities are affected and what degraded modes can be served**.

| Action/Scenario | Handling When Authority Lacks Evidence | Avoid |
| --- | --- | --- |
| View internal public service metadata | Cache with proper ACLs/freshness or graceful degradation | Leaking sensitive data of other tenants |
| Create staging database | Usually block/queue while unable to verify rights/quotas | Returning 202 and calling provider without reservation |
| Provision production IAM | Fail safely; controlled break-glass if needed | Failing open on privileged permissions |
| Production deployment | Halt or use delegated recovery route | Unaudited approval bypass |
| View already created operation | Read status source per active permissions | Treating operation ID as read permission |
| Clean up expired sandbox | Follow retention/ownership and appropriate operator rights | Deleting resources without owner verification |
| Downsize profile to cut costs | Can permit with safety gates | Blocking all cost reductions due to budget overrun |
| Compliance scan interrupted | Mark `UNKNOWN`/`STALE` and bounded retry | Continuing to display `COMPLIANT` indefinitely |
| Provider API outage | Hold operation and checkpoint, avoid duplicate side effects | Blindly retrying creates |
| Catalog/search projector outage | Query authoritative state for sensitive actions | Using stale search index as authority |

### 20.1. Bounded Policy Caching

A PEP can cache decisions or policy bundles to boost availability, provided **TTL, invalidation, revoked grants, and risk tiers** are defined. Caching a permit for a production action is dangerous if permissions were just revoked. Low-risk conditions may be cached, yet indefinitely cached permits must never serve as high availability.

### 20.2. Fail Closed Can Cause System-Wide Outages

A syntax error in a new policy or a crashed PDP service can halt all CI/CD pipelines. Therefore, enforce:

- Policy validation/contract tests before rollout.
- Replicas/distribution across failure domains.
- Last-known-good policy bundles for safely cacheable rules.
- Canaries, rollbacks, and denial-spike alerts.
- Runbooks distinguishing true policy `DENY` from policy evaluation `ERROR`.
- Break-glass for select recovery functions, without broadening general permissions.

Never trade security for availability by returning `PERMIT` for all requests when the PDP disconnects.

## 21. Cross-System Consistency and Handling Unknown Outcomes

Request admission, workflows, providers, and runtime controllers do not share an ACID transaction. Design for **eventual consistency, duplicates, retries, and partial failures**.

### 21.1. Three Layers of Idempotency

1. **Client API:** idempotency keys scoped by tenant/actor/action/target, with payload hashes.
2. **Workflow steps:** step IDs, checkpoints, leases/fencing, and conditional state transitions.
3. **Provider/resource:** logical resource IDs, stable external bindings, request tokens, and observe-before-create.

If portal and CI submit two different idempotency keys for the same resource, a **logical target uniqueness guard** must still prevent duplicate creation.

### 21.2. Separating State Authorities

| State | Authoritative Source |
| --- | --- |
| Request accepted | IDP operation store |
| Request-time policy permit | Policy decision log/versioned registry |
| Active approval | Approval authority |
| Quota reservation/usage | Quota ledger |
| Approved IaC plan | Plan artifact + policy gate/approval |
| Actual cloud resource exists | Provider observed inventory |
| Kubernetes workload Ready | Kubernetes/controller observed conditions |
| Runtime policy compliance | Compliance evaluator + source evidence |
| Search/catalog display | Projection with source and freshness |

A database absent from the catalog does not prove the DB does not exist. Conversely, an operation `SUCCEEDED` does not prove the cloud resource was not altered afterward.

### 21.3. Unknown Outcomes Require Halting or Reconciliation

Suppose a provider create times out after side effects. The worker cannot know whether the DB was created. If policy changed while waiting:

1. Record `UNKNOWN_OUTCOME` and any remote request/external references.
2. Query the provider using idempotency token/logical ID/account scope.
3. Verify resource owner and actual state.
4. Evaluate current policy before any subsequent step.
5. If the resource already exists yet violates new rules, open a finding/remediation workflow.
6. Retry creation only when semantics confirm safety; never create a second DB.
7. Update quota usage to reflect existing resources and audit fully.

Never fabricate a `SUCCESS`/`FAILED` state just because a webhook has not arrived or a callback duplicated.

## 22. Building a Status Model So Developers Understand All Three Phases

Portal and CLI must answer: **"Was my request permitted, what is it doing now, and does the resource still meet standards afterward?"**

An API model can separate these branches:

~~~json
{
  "operationId": "op-710",
  "tenantId": "tnt-checkout",
  "requestPolicy": {
    "status": "PERMITTED",
    "decisionRef": "decision-220",
    "policyVersion": "org-guardrails@v12"
  },
  "execution": {
    "phase": "BLOCKED_POLICY_CHANGED",
    "step": "apply-managed-db",
    "reason": "TENANT_SUSPENDED",
    "lastCheckedAt": "2026-12-01T10:10:00Z"
  },
  "resource": {
    "logicalId": "tnt-checkout/checkout-api/staging/postgres",
    "observedPhase": "NOT_CREATED",
    "lastObservedAt": "2026-12-01T10:10:30Z"
  },
  "compliance": {
    "status": "NOT_APPLICABLE",
    "currentPolicyVersion": "org-guardrails@v13"
  },
  "nextAction": "CONTACT_TENANT_ADMIN"
}
~~~

Fields are illustrative. **Do not create false contradictions:** `requestPolicy` `PERMITTED` and `execution` `BLOCKED_POLICY_CHANGED` can both be true because they reflect two distinct moments in time.

### 22.1. Tailoring UX by Failure Type

- **Request DENIED:** explain permission/quota/profile; zero side effects.
- **Execution BLOCKED:** operation exists, may need approval/resume; show any resources already created.
- **Runtime VIOLATION:** past action completed; resource now needs remediation.
- **Runtime UNKNOWN:** observer lost or data stale; do not report compliant.
- **Provider ERROR:** distinguish technical error, rate limit, and unknown outcome.
- **Approval WAITING:** specify approver, scope, expiry, and deadline.

Discourage users from resubmitting create requests while an earlier operation has an unknown outcome. Provide **operation ID, retry semantics, and runbooks**.

## 23. Audits, Metrics, and SLOs for Policy Enforcement

A well-governed IDP must both **protect accurately** and **enable developers to ship**. Counting 403s is insufficient; measure outcomes by tenant, phase, and policy version.

### 23.1. Audit Event Contract

An event can contain:

~~~json
{
  "eventType": "POLICY_DECISION",
  "phase": "EXECUTION",
  "operationId": "op-710",
  "stepId": "apply-db",
  "tenantId": "tnt-checkout",
  "subjectRef": "user-741",
  "executorIdentityRef": "worker-staging-account",
  "action": "managed_postgres.create",
  "targetLogicalId": "tnt-checkout/checkout-api/staging/postgres",
  "policyVersion": "org-guardrails@v13",
  "decision": "DENY",
  "reasonCode": "TENANT_SUSPENDED",
  "evaluatedAt": "2026-12-01T10:10:00Z",
  "correlationId": "corr-880"
}
~~~

Audits must preserve the chain: **request decision → approval → quota reservation → step recheck → provider call → observed verification → runtime findings/remediation**. Never log secrets, tokens, or raw customer data.

### 23.2. Metrics by Phase

| Phase | Metrics/SLIs | Meaning |
| --- | --- | --- |
| Request | Policy evaluation latency/error rate, valid denial reasons, quota races | Are valid requests processed fast and accurately? |
| Request | Entitlement denials, approval-required rate | Do golden paths match real needs? |
| Execution | Policy recheck denial/change rate | Are many operations hit by mid-flight policy shifts? |
| Execution | Stuck operation age, waiting approvals, retry/unknown counts | Is the workflow resilient? |
| Execution | Provider/IaC plan rejections, unauthorized side effects | Are gates effective end-to-end? |
| Runtime | Compliance coverage, violation age/severity, `lastObservedAt` | Do we know whether resources currently comply? |
| Runtime | Reconciliation lag, remediation success, expired exceptions | Are issues fixed properly and on time? |
| Multi-team | Cross-tenant violations, noisy-neighbor impact | Are tenant boundaries truly holding? |
| DevEx | Time-to-first-deploy, submit-to-ready, policy support tickets | Do policies create unnecessary friction? |
| Governance | Policy rollout rollback count, canary failures | Is change-induced blast radius controlled? |

### 23.3. Illustrative SLO Examples

- Under healthy dependency conditions, 99% of admission policy evaluations complete within an agreed latency threshold.
- Zero create actions exceed hard quotas due to races in the quota ledger.
- 95% of high-severity runtime compliance findings are detected within the per-resource-type observation window.
- 95% of remediation workflows resolve within the defined SLA, or are assigned an owner/approval when required.
- A faulty policy rollout is detected and halted before impacting the entire tenant fleet per blast-radius thresholds.

Thresholds are **suggestions on setting targets**, not universal benchmarks. When measuring runtime coverage, separate **observed and evaluated resources** from **unobservable resources**; counting unknown as compliant inflates metrics falsely.

### 23.4. Watch Metric Cardinality and Read Permissions

Attach `tenantId`/resource class to metrics when label sets are bounded; **never use `operationId`, `externalResourceId`, or raw user ID as unbounded-cardinality labels**. Use logs/traces with correlation IDs for investigation. Dashboards for costs, policy violations, and provider IDs require tenant-scoped read authorization, not frontend-only filters.

## 24. Policy-as-Code Governance and Controlled Rollouts

One shared policy bug can block every golden path or permit dangerous actions fleet-wide. Policies should follow a high-risk code governance lifecycle.

### 24.1. Policy Change Lifecycle

1. Author rules and define owners, goals, environments, and resource kinds.
2. Specify **policy semantics**: deny precedence, obligations, exemptions, unknowns, and effective date.
3. Write unit/contract tests across principal/tenant/action/resource combinations.
4. Run **historical decision replay/simulation** to estimate impacted operations; protect test data.
5. Obtain appropriate platform/security/owner reviews, especially for production and data protection.
6. Publish an immutable version/bundle hash.
7. Canary across select tenants/environments/action classes.
8. Run audit-only or shadow evaluation when helpful, never letting shadow results grant permissions.
9. Compare policy denials, user friction, provisioning completions, and runtime findings.
10. Expand rollout gradually when thresholds pass; halt or roll back on failures.
11. Record migration/exception deadlines and notify developers.
12. Monitor post-rollout and retire old policy versions under control.

### 24.2. Versioning and Compatibility

Policy input schemas, resource metadata, and decision outputs can evolve. If a new engine requires a new attribute, older workers must not interpret a missing attribute as `PERMIT`. Maintain **contract testing**, compatibility rules, and rollback paths.

### 24.3. Shadow Mode Is Not Protection

Shadow evaluation measures impact yet only writes logs. Mandatory guardrails require real PEPs enforcing at API/plan/admission/provider layers. Never report a "new policy deployed" while it remains audit-only.

### 24.4. Canaries Have Limits Too

Canarying a buggy rule banning a valid profile still impacts canary tenants. Avoid canarying on sensitive production resources without bounds, rollbacks, and on-call owners. For rules blocking dangerous privileges, immediate global rollout paired with rigorous change controls may be preferable to a slow canary.

## 25. Test Suite: Permissions, TOCTOU, Drift, and Recovery

Evaluating policies across three phases demands **negative tests** and proof that unauthorized side effects genuinely do not occur.

### 25.1. Request Admission Tests

| Scenario | Expected |
| --- | --- |
| Checkout user submits fulfillment `tenantId` | `DENY`, no side-effecting operation created |
| User not in owner team | `DENY` or approval per grant model |
| Staging CI bot requests production resource | `DENY` at IDP and provider IAM |
| Profile outside entitlement | `DENY` with valid alternatives |
| One quota slot left, two concurrent requests | Only one atomic reservation succeeds |
| Unknown budget for high-cost action | Does not auto-`PERMIT` |
| Policy authority timeout | `INDETERMINATE`, does not call provider |
| Same idempotency key/payload | One semantic operation |
| Same key, different payload | Conflict; do not reuse old approval |
| Search index stale while membership revoked | Backend checks authoritative source |
| Staging-scoped approval | Cannot be used for production |
| Tenant `SUSPENDED` prior to request | Rejects policy-violating new side effects |

### 25.2. Execution-Time Tests

| Scenario | Expected |
| --- | --- |
| User leaves team after 202 before create step | Recheck per rules, never use stale permit |
| Policy bans public DB after request | Plan gate/provider admission blocks |
| Quota reservation expires while job waits | Renew/re-authorize or `BLOCKED`; never exceed quota |
| Approval revoked before apply | `BLOCKED_APPROVAL_REVOKED` |
| IaC plan changes between approval and apply | Reject/re-plan and re-evaluate policy |
| Worker receives duplicate event | Does not create duplicate |
| Worker lease expires, stale worker keeps running | Fencing/conditional checks prevent bad side effects |
| Cloud API times out after DB creation | Observe-before-create; keep unknown outcome |
| Worker attempts to call another account | Provider IAM denies; audited |
| Provider 403 due to expired token | Classify auth failure, not user policy `DENY` |
| Operation canceled after DB exists | Controlled lifecycle/compensation, quota stays accurate |
| Tenant changes owner mid-workflow | Binding/version checks and migration gate |

### 25.3. Runtime/Continuous Tests

| Scenario | Expected |
| --- | --- |
| DB flipped to public via console | `VIOLATION` finding with owner, rule, and evidence |
| GitOps desired policy updated, resource not yet synced | Shows reconciling/drift, not compliant |
| Observer cannot reach cloud | `UNKNOWN`/`STALE`, never keeps fake `COMPLIANT` |
| Remediator and GitOps edit same field | Single owner/PR flow, no infinite loop |
| New backup rule applies to legacy resource | Transition/grandfathering/approval per policy |
| Runtime remediation risks data loss | No auto-delete; requires review |
| Shared resource has multiple consumers | Accurate owner and consumer scopes |
| Tenant suspended while prod DB runs | Does not auto-delete violating retention |
| Resource gone from catalog yet still in cloud | Inventory reconciliation, no duplicate create |
| Exception expires | Alert/re-evaluate/remediate by deadline |
| Search dashboard omits tenant filter | Backend authorization blocks leakage |
| Policy bundle upgrade faulty | Canary detects, rolls back, and audits |

### 25.4. Cross-Layer Testing

A unit test returning `DENY` from the policy engine **is not enough**. Verify:

- Operation store records/omits requests per contract.
- Quota reservations/usage remain accurate.
- Provider resource state suffers no unauthorized changes.
- Git/IaC plans do not apply when rejected.
- Kubernetes admission genuinely blocks forbidden manifests.
- Runtime observers emit findings and remediation never acts out of scope.
- Audits link actors, policy versions, and targets.

## 26. Full Scenario: Policy Changes While a Database Is Provisioning

### 26.1. Context

**Northstar Retail** has tenants `checkout` and `fulfillment`. The IDP provides the golden path **"Create HTTP API with staging PostgreSQL"**. Product `checkout` has a 10-DB quota, permits only `postgres-small`/`medium` in approved regions, and requires separate approval for production.

A `checkout` developer requests a database at 09:00:

- API AuthN/AuthZ: `PERMIT`, recording policy version v12.
- Quota reservation: `RESERVED` one DB slot.
- Operation: `PENDING`, returning 202 and an operation ID.
- Worker prepares to create the DB, yet the provider is rate-limiting.
- At 09:05, security enforces policy v13: new databases cannot have public endpoints; simultaneously, `checkout` is `SUSPENDED` due to suspected credential compromise.
- At 09:10, the worker retries and sees the operation was permitted under v12.
- At 09:15, a provider callback reports a DB already exists from the earlier timed-out call.
- At 09:30, the cloud observer detects the DB is public; the GitOps manifest has not yet applied.

### 26.2. Required Actions

| Timestamp | Correct Decision | Evidence to Store |
| --- | --- | --- |
| 09:00 Admission | Permit under v12, hold quota, persist operation | Decision ID, tenant context, reservation, operation ID |
| 09:05 Policy v13 + suspend | Mark policy effective and notify in-flight workers | Policy version/`effectiveAt`, tenant status |
| 09:10 Execution recheck | Block all **new side effects** violating policy; do not treat v12 as perpetual permit | Worker recheck decision, step state |
| 09:15 Provider event | Verify event/resource/owner; do not create a second DB | External ID, observed state, callback ID |
| 09:30 Runtime observation | Public endpoint `VIOLATION` finding, owner/security response | Rule v13, `observedAt`, resource binding |
| Afterward | Isolate or remediate per policy/approval, never delete DB blindly | Remediation operation, review, audit |
| Post-cleanup if needed | Release quota upon verified resource absence | Provider proof, ledger transition |

### 26.3. Hard Questions to Resolve

- The first create call reached the provider **before** the tenant was suspended. You cannot assume no side effects occurred; verify remote state.
- If a public DB exists, security policy may mandate **immediate quarantine/disabling public access** under emergency controls, while deletion still follows retention/ownership.
- The operation must keep both the **request permit under v12** and **execution block under v13**, without overwriting history to pretend it was never permitted.
- Quota must reflect the existing DB even if the operation ends up `BLOCKED` or `FAILED`.
- Notify the developer **not to click Create again**, supplying the operation ID and support steps.
- `fulfillment` must not be blocked by `checkout`'s tenant-specific suspension absent a shared safety cause.

### 26.4. Operation and Compliance State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING: Request policy permit + quota reserved
    REQUESTED --> DENIED: Policy deny
    PENDING --> EXECUTING: Execution recheck permit
    PENDING --> BLOCKED_POLICY: Recheck deny or suspend
    EXECUTING --> WAITING_EXTERNAL: Provider accepted
    WAITING_EXTERNAL --> READY: Resource + completion verified
    WAITING_EXTERNAL --> UNKNOWN_OUTCOME: Provider timeout / ambiguous
    UNKNOWN_OUTCOME --> WAITING_EXTERNAL: Remote job found, still pending
    UNKNOWN_OUTCOME --> BLOCKED_POLICY: Current policy denies further writes
    READY --> [*]
    BLOCKED_POLICY --> NEEDS_ATTENTION: Partial resource / review needed
    BLOCKED_POLICY --> [*]: No side effect and terminal handling
    NEEDS_ATTENTION --> [*]: Approved resolution
~~~

**Runtime compliance is a separate state machine.** A resource can receive a `VIOLATION` finding after `READY` and after the operation goes terminal; never retroactively rewrite operation history to `FAILED`.

## 27. Architecture Exercise: Policies for Three Teams Across Multiple Phases

**Context:** An IDP serves three product tenants: **checkout**, **fulfillment**, and **analytics**. Developers can self-create services, preview environments, managed PostgreSQL, and object storage. Each tenant has its own quotas, budget caps, entitlement profiles, and IAM sources. Staging resources share a cloud account; production separates accounts. GitOps manages workload configs while IaC manages databases and networking.

Requirements:

1. Only teams with grants on a tenant can create staging resources.
2. Preview TTL max 72 hours, quota three previews per team.
3. Production PostgreSQL must have encryption, backups, and private endpoints.
4. Production database deletion requires approval, retention, and inventory checks.
5. When a developer leaves a team or a tenant is suspended, pending operations must be handled safely.
6. Resources created before a new security policy must be evaluated under a transition plan.
7. Manual cloud console edits must be detected; auto-remediation only when zero data-loss risk exists.
8. CI bots hold only repo/environment-scoped workload credentials.
9. Portal, CLI, and Git PRs must all enforce matching guardrails.
10. Catalog, runtime compliance, and policy decisions carry clear sources and freshness.

### 27.1. Practical Tasks

1. Diagram **Request PEP → PDP/PIP → operation → Execution PEP → provider/admission → Runtime observer/remediator**.
2. Build a **policy matrix** by tenant, action, environment, profile, and version.
3. Design an operation schema capturing policy snapshots, approvals, quota reservations, external IDs, and desired revisions.
4. Write an atomic quota-reservation algorithm preventing two last-slot contenders from both succeeding.
5. Classify rules as **pin** vs. **recheck**: template version, membership, encryption, budget, approval, cleanup retention.
6. Place execution gates at **CI, IaC plan/apply, and GitOps sync**; define required inputs/evidence.
7. Design provider IAM so `checkout` workers cannot modify `fulfillment` resources.
8. Describe the runtime compliance scanner, sources, freshness, and `COMPLIANT`/`VIOLATION`/`UNKNOWN` conditions.
9. Choose **detect-only, approval remediation, or automatic remediation** for at least three rules.
10. Design a time-bound exception for a large PostgreSQL profile and its expiration handling.
11. Simulate policy v13 replacing v12 while an operation is `WAITING_EXTERNAL`.
12. Handle a cloud create timeout after side effect without creating a duplicate DB.
13. Design a read API for portal/CLI distinguishing admission, execution, and runtime compliance.
14. Write acceptance tests for cross-tenant, provider IAM, TOCTOU, stale observers, and fighting controllers.
15. Select metrics for policy quality, DevEx, time-to-ready, and remediation lag.

### 27.2. Reference Solution Guidelines

- Request API verifies actor, tenant grants, entitlements, guardrails, and quotas before writing a durable operation.
- Operation stores **immutable intent + policy evidence**, never cloud admin secrets.
- Workers recheck current security restrictions/tenant suspension/approval validity before side effects.
- IaC plans are evaluated by digest, account, resource diff, and approved template; applies never swap plans.
- Cloud IAM and Kubernetes admission guarantee an IDP bug cannot alter out-of-scope resources.
- GitOps owns desired workload config; remediation generally opens PRs rather than patching live state.
- Runtime observers compare actual vs. desired and current policy with `observedAt`/policy version, marking `UNKNOWN` when stale.
- New rules apply to existing resources under explicit immediate/prospective/grace-period strategies without auto-deleting data.
- Quotas retain resource counts until cleanup is verified, even if an operation blocks mid-way.
- Exceptions and break-glass are scoped/time-bound/audited and never waive non-waivable parent guardrails.

## 28. Game Day: Changing Policies and Disrupting the Policy Service Mid-Workflow

### 28.1. Hypothesis

"If tenant policies change or the policy service becomes unavailable during staging provisioning, the IDP creates no resources violating the new rule, loses no operations, creates no duplicates after retries, and impacts no other tenants beyond acceptable thresholds."

### 28.2. Scope and Preparation

- Use staging/test accounts, small profiles, and an experimental budget.
- Prepare test tenants A/B with separate identity/role grants, zero production data.
- Enable operation/event audits, provider resource inventory, quota metrics, and the runtime compliance dashboard.
- Prepare feature flags/policy bundle rollbacks, kill switches, and on-call staff.
- Set stop criteria for cross-tenant side effects, duplicate resources, exceeded test spend, or production runtime impact.

### 28.3. Steps

1. Tenant A submits create DB and receives 202, recording policy v12/quota reservation.
2. Pause the worker right before the provider call.
3. Publish policy v13 blocking the profile or suspend Tenant A in the test environment.
4. Resume the worker; verify the execution gate transitions the operation to `BLOCKED_POLICY_CHANGED`.
5. Confirm zero new provider creates occurred past the block point.
6. Create a second case where the provider accepted create yet the callback lagged: worker must observe-before-retry.
7. Briefly sever PDP connectivity; verify `INDETERMINATE`/fail-safe behavior for sensitive writes.
8. Test read-only catalog/status under valid degraded UX.
9. Introduce harmless runtime drift in sandbox; observe findings carrying revision/`observedAt`.
10. Restore PDP, run reconciliation, and resolve resources/quotas with zero duplicates.
11. Inspect Tenant B metrics to prove isolation.
12. Record lessons learned, policy rollout fixes, runbooks, and owner actions.

### 28.4. Passing Evidence

| Criterion | Evidence |
| --- | --- |
| Audited admission | Decision ID, actor, tenant, version, reservation |
| Execution recheck | Worker decision v13, step did not run out-of-policy |
| No duplicates | Logical ID ↔ external ID, provider inventory |
| Runtime detection | Finding with policy v13, `observedAt`, and resource owner |
| No fail-open | PDP outage did not permit sensitive resources |
| Fairness/isolation | Tenant B SLO/queue wait unaffected significantly |
| Quota correctness | Reservation/active/releasing/cleanup match real resources |
| Developer guidance | Status shows phase, reason, and `nextAction` |

## 29. Common Pitfalls When Policies Span Three Phases

### 29.1. Treating API Permit as a Perpetual License

**Consequence:** user leaves the team or tenant is suspended while the worker still provisions. **Fix:** policy versioning + re-evaluation before sensitive side effects, scoped provider IAM.

### 29.2. Putting Policies Only in Portal Forms

**Consequence:** CLI/CI bots bypass via direct APIs. **Fix:** backend PEPs, authoritative sources, and provider guards.

### 29.3. Worker Policies Without Resource Bindings

**Consequence:** worker uses caller-supplied external IDs to delete another tenant's resources. **Fix:** verified tenant context, authoritative resource bindings, account/owner checks.

### 29.4. Rechecking Everything at Every Step Without Risk Tiering

**Consequence:** workflows slow down and become fragile to PDP outages, while read/log steps do not need heavy re-auth. **Fix:** gate by action risk, TTL, critical revocations, and obligations.

### 29.5. Using Only Latest Policy Version Without Pinning Intent

**Consequence:** modules/templates shift mid-job, invalidating approved plans. **Fix:** immutable intent, template/module digests, and expected revisions.

### 29.6. Portal Keeps Reporting Compliant When Runtime Observer Disconnects

**Consequence:** false sense of safety. **Fix:** provenance, `observedAt`, freshness SLAs, and `UNKNOWN`/`STALE`.

### 29.7. Auto-Remediating Every Violation

**Consequence:** risks deleting DBs or causing controller fights. **Fix:** severity/risk tiers, field ownership, approvals, and verification.

### 29.8. Deleting Resources When Quota or Budget Runs Out

**Consequence:** data loss and broken apps. **Fix:** policies separating new admission, existing usage, cleanup, and retention.

### 29.9. Treating Policy Errors as User DENY

**Consequence:** confused support and unfairly blamed developers. **Fix:** separate `INDETERMINATE`/`ERROR` from `DENY`, with clear statuses/runbooks.

### 29.10. One Global Service Account Holding Rights Across All Tenants

**Consequence:** bugs or credential compromises spread fleet-wide. **Fix:** identities scoped by provider/account/environment and defense in depth.

### 29.11. Saving Only Final State and Dropping Decision History

**Consequence:** unable to explain why an accepted request was later blocked. **Fix:** immutable policy decision events per phase.

### 29.12. Rolling Out Policy Changes Simultaneously Across the Whole Fleet

**Consequence:** one bad rule halts all golden paths. **Fix:** versioning, tests, canaries, rollbacks, and metrics.

## 30. Checklist for Putting Multi-Phase Policies into Production

1. **Capability/action:** Are side-effecting actions, sensitivity levels, and completion conditions defined?
2. **Tenant scope:** Are immutable tenant IDs, service owners, and environments verified?
3. **Authority:** Are sources for identity, grants, entitlements, quotas, approvals, and resource bindings clear?
4. **Request PEP:** Does the backend enforce AuthN/AuthZ, profiles, guardrails, and admission rather than just the UI?
5. **Policy model:** Do decisions, reasons, obligations, unknown/error states, and policy versions have schemas?
6. **Quotas:** Are multi-level atomic reservations, idempotency, and ambiguous-state cleanup designed?
7. **Budgets:** Are actuals, forecasts, freshness, and exceptions/approvals modeled?
8. **Operations:** Are intent, policy evidence, logical target IDs, and template/plan versions durably stored?
9. **202 semantics:** Accepted only post-commit; async workflows independent of browser sessions?
10. **Execution gate:** Are critical attributes rechecked before side effects?
11. **TOCTOU:** Are leases/fencing, resource versions, provider IAM, and idempotency in place?
12. **Plan validation:** Do IaC diffs match account/tenant/region/resource, with approvals bound to digests?
13. **CI/CD:** Are untrusted repo jobs, bot scopes, and environment protections enforced?
14. **GitOps:** Is desired-state ownership explicit with zero controller conflicts?
15. **Kubernetes/provider:** Do admission/IAM protect directly at write time and block cross-tenant access?
16. **Runtime compliance:** Do observers, policy bundles, conditions, and freshness carry provenance?
17. **Drift:** Are configuration, ownership, quota, policy, and application health separated?
18. **Remediation:** Is each rule classified audit-only, auto-correct, or approval-required, with runbooks?
19. **Policy changes:** Are immediate/prospective/grace-period rules defined for in-flight and existing resources?
20. **Exceptions:** Do they enforce scope, expiry, rationale, approval, compensating controls, and audits?
21. **Break-glass:** Are emergency paths tightly scoped, escalated, and reconciled afterward?
22. **Fail-safe:** Do PDP/identity/quota outages avoid turning into unauthorized permits?
23. **Availability:** Are last-known-good/cached rules by risk tier and canary rollbacks available?
24. **State integrity:** Are request, execution, and runtime compliance kept separate rather than collapsed into one flag?
25. **Observability:** Are policy latency, denial reasons, stuck jobs, compliance lag, and DevEx metrics tracked?
26. **Cross-tenant:** Do read/write tests prove another team's resources cannot be read or altered?
27. **Recovery:** Have unknown provider outcomes, duplicate webhooks, checkpoint restores, and cleanups been tested?
28. **Governance:** Do policy changes have owners, versions, reviews, tests, and gradual rollouts?
29. **Incident response:** Do developer-facing statuses provide reasons and `nextAction` without advising blind retries?
30. **Readback:** Are documentation, runbooks, and test templates updated whenever new golden paths are added?

## 31. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, trustworthy policy enforcement does not end when a developer clicks "Create." **Request-time policy** decides which intents are accepted and durably persisted; **execution-time policy** re-evaluates permissions/guardrails before side effects and enforces gates across IaC, CI/CD, GitOps, Kubernetes, and cloud IAM; **runtime policy** continuously reconciles actual state, detects drift, and chooses safe remediation.

A practical design framework is: **verified principal/tenant/target → policy admission + quota reservation → immutable intent and policy evidence → execution recheck + scoped provider IAM → readiness verification → continuous compliance observation → owned/audited remediation**. Policy changes while operations wait must carry explicit effectiveness and transition semantics; already-created resources must respect retention, data safety, and ownership rather than blind deletion.

A great IDP helps developers **understand why a request was accepted, why an execution step might later be blocked, and whether existing resources comply with policy**. Simultaneously, the platform team can **contain permissions across teams, control quotas/costs, handle failures consistently, and measure developer experience** without turning guardrails into needless manual approval gates.
