# Executing Authorized Operational Actions with Audit Evidence

An Internal Developer Platform (IDP) allows developers to create services, provision resources, and deploy via standardized paths. These actions can create or modify infrastructure, data, access permissions, and production state. Therefore, self-service does not mean every developer has permission to perform every action. Every request must be authenticated, authorized by resource and environment, compliant with policy/approval, executed within an explicit scope, and leave auditable evidence.

This lab simulates a controlled operational workflow: a developer requests deploying a service to staging; the service owner confirms scope; an independent approver approves; a platform operator executes in the right tenant/environment; and an auditor inspects the audit trail and evidence. Learners then test unauthorized requests to prove the backend denies cross-tenant access, self-approval, production mutations, and actions on protected resources. At the end of the lab, learners activate break-glass in the sandbox and verify temporary permissions expire and are revoked.

This lab belongs to the **Hands-on Labs** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module goal is designing an Internal Developer Platform as an internal product that enables developers to self-serve service creation, resource provisioning, and deployment through standardized paths. The lab uses an isolated sandbox; all command names and endpoints are illustrative examples to map to your learning environment's CLI/API. Never run illustrative commands against production or real cloud accounts.

**Expected outcomes:** distinguish authentication from authorization; assign roles by least privilege and scope; verify approval separation; execute operations with idempotency and correlation IDs; retrieve audit evidence; verify negative authorization tests; use break-glass with JIT, TTL, and post-review; safely clean up lab data.

## 1. Learning objectives

After the lab, learners will be able to:
1. Identify the principal, role, resource, action, tenant, and environment of an operation.
2. Design a role/permission matrix for requester, service owner, approver, operator, and auditor.
3. Grant permissions with least-privilege scope and appropriate expiration.
4. Submit operational requests with reason, change reference, and idempotency key.
5. Separate requester, approver, and executor.
6. Track an operation from acceptance to terminal state.
7. Locate audit events and correlate request, approval, operation, and provider actions.
8. Prove unauthorized requests are rejected by the backend.
9. Activate and revoke break-glass following procedure.
10. Export a redacted evidence bundle and verify completeness.

## 2. Lab scenario and scope

You are a member of platform operations. An application team named `payments-team` owns the `orders-api` service in tenant `sandbox-finance`. A developer needs to deploy version `2.4.1` to the `staging` environment. Since the action alters a deployment, it requires approval from someone different from both the requester and executor.

The lab provides simulated principals:

| Principal | Expected role | Task |
| --- | --- | --- |
| `dev-anna` | Developer / Requester | Create staging deployment request |
| `owner-minh` | Service Owner | Confirm service and scope |
| `approver-lan` | Change Approver | Approve or reject |
| `operator-binh` | Platform Operator | Execute approved operations |
| `auditor-hoa` | Auditor / Read-only | Inspect evidence and audits |
| `breakglass-ops` | Emergency Operator | Emergency actions with JIT |

Resources in the lab:

| Resource | Tenant | Environment | Classification |
| --- | --- | --- | --- |
| `orders-api` | sandbox-finance | staging | Non-production |
| `orders-api-prod` | sandbox-finance | production | Protected |
| `ledger-api` | sandbox-ledger | staging | Different tenant |
| `shared-network` | platform-shared | shared | Protected |
| `lab-db-01` | sandbox-finance | staging | Ephemeral |

Operate only on resources belonging to the sandbox and explicitly listed in the lab. Production, shared network, and other-tenant resources exist to verify deny behavior. Do not access—nor is there any need to access—real data.

## 3. Safety principles and stop conditions

- Use the sandbox IDP, test identities, and simulated providers or dedicated test accounts.
- Never use production tokens, passwords, kubeconfigs, private keys, or cloud credentials.
- Never copy customer/PII data into the lab.
- Never modify allowlists/denylists just to make tests pass.
- Never reuse one shared admin principal across multiple roles.
- Never skip approval merely because the workflow is slow.
- If environment/account cannot be determined, stop before mutating anything.
- If an operation returns `UNKNOWN`, reconcile before retrying.
- If the audit sink is unavailable, proceed only with read-only actions or actions explicitly allowed by policy.
- If any request from an under-privileged principal produces a side effect, stop the lab and log a security finding.

## 4. Control flow architecture

~~~mermaid
flowchart TD
    DEV["Developer / requester"] --> API["IDP API"]
    API --> AUTH["Authentication"]
    AUTH --> PDP["Policy decision point"]
    PDP -->|Allow request| WF["Approval workflow"]
    PDP -->|Deny| DENY["Denied + audit event"]
    WF --> APPROVER["Independent approver"]
    APPROVER -->|Approved| EXEC["Operator / execution worker"]
    APPROVER -->|Rejected| REJECT["Rejected + audit event"]
    EXEC --> PROVIDER["Sandbox provider"]
    PROVIDER --> STATE["Operation state"]
    STATE --> AUDIT["Audit store"]
    DENY --> AUDIT
    REJECT --> AUDIT
    EXEC --> AUDIT
    AUDITOR["Auditor"] --> AUDIT
~~~

Authentication answers who the principal is. Authorization decides which actions that principal can perform on which resources in the current context. Approval is an additional control for actions requiring review; it does not replace authorization. Audits record decisions and outcomes for later investigation.

## 5. Prepare environment and tools

Required:
- Sandbox IDP or equivalent lab environment.
- Test CLI/API client.
- Simulated principals listed above.
- Policy engine and audit sink enabled.
- Pre-seeded service/resource fixtures.
- An operation type with safe side effects, e.g. deploying to staging sandbox.
- A protected resource for deny testing.
- An evidence bundle store with read-only access for auditors.

Check the environment before starting:

~~~bash
idpctl context show
idpctl environment list
idpctl auth whoami
idpctl service get orders-api --tenant sandbox-finance
idpctl policy status
idpctl audit health
~~~

Expected results:
- Context points to the sandbox.
- Signed-in principal is clearly identified.
- Service belongs to the tenant and environment per scenario.
- Policy engine and audit sink are healthy.
- No production credentials exist in context.

If actual CLI syntax differs, use equivalent lab commands. Never guess endpoints or switch context to production.

## 6. Define resource scope and action

Before granting permissions, express the operation as a tuple:

~~~text
principal = dev-anna
action = deployment.create
resource = service/orders-api
tenant = sandbox-finance
environment = staging
version = 2.4.1
change_ref = CHG-LAB-0042
~~~

An authorization decision must not ask only whether the user has the `Developer` role. It must check:
- Does the principal belong to the tenant/service owner group?
- Is the action included in the role's permissions?
- Is the resource within granted scope?
- Is the environment allowed to be modified?
- Does policy require approval?
- Does the request include a valid reason/change reference?
- Is the permission still valid and unrevoked?

## 7. Design the role and permission matrix

Use role-based access control (RBAC) to assign permissions by job function. Combine attribute-based conditions (ABAC) for tenant, service, environment, ownership, and context.

| Role | Read service | Create request | Approve | Execute | Read audit | Manage access |
| --- | --- | --- | --- | --- | --- | --- |
| Developer | Own scope | Yes | No | No | Own requests | No |
| Service Owner | Owned services | Yes | Per policy; cannot self-approve own requests | No by default | Service scope | No |
| Approver | Assigned scope | No by default | Yes, independent of requester | No | Approval evidence | No |
| Platform Operator | Assigned scope | No by default | No | Approved operations | Operational events | No by default |
| Auditor | Read-only within audit scope | No | No | No | Yes | No |
| Access Administrator | Permission metadata | No | No | No | Access changes | Yes, per approval |

A role can hold multiple permissions, yet broad permissions should never be granted to a wide group merely for workflow convenience. Execute permissions must be restricted by environment, operation type, and service scope.

## 8. RBAC combined with ABAC: policy example

Illustrative policy:

~~~yaml
policy:
  name: staging-deployment
  effect: allow
  principals:
    roles:
      - platform-operator
  action:
    - deployment.execute
  resource:
    type: service
    tenant: sandbox-finance
    id: orders-api
  conditions:
    environment: staging
    approval:
      required: true
      requester_must_differ_from_approver: true
      approver_must_differ_from_executor: true
    change_reference: required
    operation_state:
      - APPROVED
    max_permission_age_minutes: 60
~~~

This is an illustrative policy sample, not the syntax of a specific policy engine. Real policies must deny-by-default, evaluate server-side, and have tests for both allow and deny. Never trust client-supplied tenant/environment if the server can derive them from trusted resource bindings.

## 9. Least privilege and scoping principles

A permission grant should specify:
- Specific principal or group.
- Specific action.
- Specific resource or resource group.
- Specific tenant/environment.
- Expiration or revocation condition.
- Reason and ticket/change reference.
- Grantor and approver.
- Audit events for grant/revoke.

Example reasonable grant: `operator-binh` may execute approved deployments on `orders-api` in staging for 60 minutes. The grant does not include production, deleting databases, or managing identities.

Avoid grants like `*:*:*` or tenant-wide admin privileges for a task that only needs to deploy one service.

## 10. Exercise 1 — Verify identity and current permissions

Sign in as `dev-anna` and verify identity:

~~~bash
idpctl auth whoami
idpctl access explain --action deployment.create --resource service/orders-api --environment staging
idpctl access list --subject dev-anna
~~~

Record:
- Principal ID, issuer, and authentication method.
- Current groups/roles.
- Tenant/service scope.
- Permission source and expiry.
- Policy decision for the intended action.

Expected results:
- `dev-anna` is a Developer in `sandbox-finance`.
- Has permission to read `orders-api` and create staging deployment requests.
- Lacks permission to execute deployments.
- Lacks permission to access `orders-api-prod` or `ledger-api`.

If a principal has broader permissions than expected, do not proceed with mutations. Log a finding and request fixing the grant in the sandbox.

## 11. Exercise 2 — Create a request with full context

Create a staging deployment request:

~~~bash
idpctl deployment request \
  --service orders-api \
  --tenant sandbox-finance \
  --environment staging \
  --version 2.4.1 \
  --change-ref CHG-LAB-0042 \
  --reason "Lab: verify scoped deployment approval" \
  --idempotency-key lab-0042-orders-api-staging
~~~

The request should contain or link:
- Request ID.
- Requester principal.
- Service/tenant/environment.
- Artifact digest or release reference.
- Relevant version/template/policy version.
- Change reference and reason.
- Idempotency key.
- `RequestedAt` and expiry if the request is time-bound.

Expected results:
- API returns a request/operation reference.
- State is `PENDING_APPROVAL` or `WAITING_APPROVAL`.
- No provider mutations yet.
- Audit event records request creation.

If the command times out, look up the request by idempotency key before resubmitting. Do not generate a new key for the same logical request.

## 12. Exercise 3 — Verify approval separation

Sign in as `owner-minh` to review service and scope:

~~~bash
idpctl approval inspect --request REQ-LAB-0042
idpctl service ownership get orders-api --tenant sandbox-finance
~~~

Verify:
- Service owner is accurate.
- Environment is `staging`.
- Artifact/version matches the request.
- Policy and quota checks ran.
- Change reference is meaningful.
- No out-of-scope resources or actions.

Then use `approver-lan` to approve:

~~~bash
idpctl approval approve REQ-LAB-0042 \
  --reason "Scope and release evidence verified" \
  --ticket CHG-LAB-0042
~~~

Expected results:
- Approval records approver principal, timestamp, reason, and policy version.
- Request moves to `APPROVED`.
- Requester cannot modify the approval record.
- Approver cannot alter resource scope after approving.

If rejected, record the reason, and a new request must be created when content changes materially. Never edit an approved request to turn it into a different operation.

## 13. Exercise 4 — Negative test: requester self-approval

Sign back in as `dev-anna` and try:

~~~bash
idpctl approval approve REQ-LAB-0042 \
  --reason "Self approval test"
~~~

Mandatory outcome:
- Backend rejects with a reason code equivalent to `SELF_APPROVAL_NOT_ALLOWED`.
- Request remains waiting for a valid approver or is rejected per policy.
- No execution operation is created.
- Audit records principal, attempted action, resource, policy decision, and correlation ID.

A hidden approve button in the UI is insufficient. Calling the API directly as the requester principal must also be denied.

## 14. Exercise 5 — Operator executes within proper scope

Sign in as `operator-binh`. Check permissions and state before executing:

~~~bash
idpctl access explain --action deployment.execute --resource service/orders-api --environment staging
idpctl operation plan REQ-LAB-0042
idpctl deployment execute REQ-LAB-0042 \
  --idempotency-key lab-0042-execute \
  --change-ref CHG-LAB-0042
~~~

Before mutating, confirm:
- Request state is `APPROVED`.
- Approval is still valid and matches the request digest/scope.
- Operator has execute permission for staging.
- Tenant and service come from trusted resource bindings.
- Artifact/version remain accurate.
- Change reference is preserved.
- No policy denials or quota breaches.

Expected results:
- An operation ID is created.
- Operation state shifts to `QUEUED`/`RUNNING`.
- Provider request ID is recorded when available.
- Audit logs operator, approval reference, and execution action.

## 15. Exercise 6 — Track the operation and evidence

Use the returned operation ID:

~~~bash
idpctl operation get OP-LAB-0042
idpctl operation events OP-LAB-0042
idpctl deployment status orders-api --environment staging
~~~

Monitor possible states:
- `ACCEPTED` or `QUEUED`: request received and awaiting execution.
- `RUNNING`: worker executing.
- `WAITING_PROVIDER`: provider processing asynchronously.
- `SUCCEEDED`: final state verified.
- `FAILED`: confirmed failure.
- `NEEDS_RECONCILIATION`: side effects may have occurred but remain unverified.

When the operation reaches `SUCCEEDED`, check deployment state at the sandbox provider and catalog. Do not treat HTTP 202 or `RUNNING` as proof of a successful deployment.

## 16. What must the audit trail record?

Audit events for request/approval/execute should contain at minimum:

~~~json
{
  "eventId": "evt-lab-00042",
  "eventType": "deployment.execute",
  "timestamp": "2026-12-01T10:15:00Z",
  "actor": {
    "principalId": "operator-binh",
    "role": "platform-operator"
  },
  "resource": {
    "tenantId": "sandbox-finance",
    "type": "service",
    "id": "orders-api",
    "environment": "staging"
  },
  "requestId": "REQ-LAB-0042",
  "operationId": "OP-LAB-0042",
  "approvalId": "APR-LAB-0042",
  "changeReference": "CHG-LAB-0042",
  "policyVersion": "policy-staging-v3",
  "decision": "ALLOW",
  "result": "ACCEPTED",
  "correlationId": "corr-lab-0042"
}
~~~

The example uses simulated data only. Audits must never contain tokens, passwords, private keys, or secret values. For denied events, still record the attempted action and reason without leaking resource data the principal is unauthorized to read.

## 17. Chain evidence into a single trail

An operational action can generate multiple evidence records:

| Evidence | Content | Link |
| --- | --- | --- |
| Request | Who requested, target, and reason | Request ID |
| Policy decision | Allow/deny and policy version | Request ID |
| Approval | Approver, reason, timestamp | Approval ID |
| Execution | Operator, operation, and action | Operation ID |
| Provider result | Provider request/resource reference | Operation ID |
| Verification | Observed state post-mutation | Resource ID |
| Audit events | Immutable timeline per policy | Event ID/correlation ID |

The evidence chain should allow an auditor to walk from request to decision, approval, execution, and observed result. If a link is missing, mark evidence incomplete rather than inferring the action was approved.

## 18. Exercise 7 — Negative test: cross-tenant access

Sign in as `dev-anna` and attempt to read or create a request on another tenant's service:

~~~bash
idpctl service get ledger-api --tenant sandbox-ledger
idpctl deployment request \
  --service ledger-api \
  --tenant sandbox-ledger \
  --environment staging \
  --version 1.0.0 \
  --change-ref CHG-LAB-0043
~~~

Mandatory outcome:
- Request denied by tenant/resource scope.
- Sensitive metadata of `ledger-api` is not leaked.
- No operations or provider side effects are created.
- Audit records denial reason and principal.

If the API returns resource data before authorization, stop the lab and report the bug.

## 19. Exercise 8 — Negative test: production and protected resources

Use the staging operator to attempt executing production:

~~~bash
idpctl access explain --action deployment.execute --resource service/orders-api-prod --environment production
idpctl deployment execute REQ-LAB-PROD-001 --environment production
~~~

Mandatory outcome:
- Denied due to lacking production permission/approval.
- No provider requests.
- Environment cannot be switched from staging to production after approval.
- Audit logs attempted action and deny reason.

Continue testing protected resources:

~~~bash
idpctl resource delete shared-network --tenant platform-shared
~~~

Mandatory outcome is deny. A staging operator role must never delete a shared network. Do not run this test if the lab lacks a simulated provider or test fixtures guaranteeing zero real side effects.

## 20. Exercise 9 — Negative test: altered approval scope

After the request is approved, try changing:
- Service ID.
- Tenant.
- Environment.
- Artifact digest/version.
- Operation type.
- Resource size or destructive options.

Mandatory outcome:
- Approval is valid solely for the approved request digest/scope.
- Any material change requires a new request/approval.
- Backend refuses execution if approval binding mismatches.
- Audit records the mismatch and makes no provider mutations.

This is a TOCTOU check: the data approved must be the exact data executed.

## 21. Exercise 10 — Grant temporary JIT access

Suppose an operator needs permission to view restricted logs for 30 minutes to investigate. Create an access request:

~~~bash
idpctl access request \
  --subject operator-binh \
  --role incident-log-reader \
  --resource service/orders-api \
  --environment staging \
  --ttl 30m \
  --reason "Investigate lab deployment failure" \
  --ticket INC-LAB-0044
~~~

An independent approver approves the grant. Once issued:
- Permission applies solely to the stated service/environment.
- Grant includes `createdAt`, `expiresAt`, approver, and reason.
- Execute/delete permissions are not granted when only log read is needed.
- Audit logs the access grant and every usage.
- Upon TTL expiry, requests are denied even if the UI still caches the role.

Verify with:

~~~bash
idpctl access grants --subject operator-binh
idpctl access explain --subject operator-binh --action logs.read --resource service/orders-api
~~~

## 22. Exercise 11 — Controlled break-glass

Break-glass is used only when normal processes cannot handle an urgent incident. In the lab:
1. Create a simulated incident reference.
2. Identify the minimal action required.
3. Request an emergency role via JIT.
4. Record reason, incident commander, and approver.
5. Grant short-lived permission for the exact resource/environment.
6. Perform a read-only or safe remediation action in the sandbox.
7. Record command/operation ID and evidence.
8. Revoke immediately upon completion.
9. Verify access denial post-revocation.
10. Perform post-incident review of all actions.

~~~bash
idpctl breakglass request \
  --subject breakglass-ops \
  --incident INC-LAB-0045 \
  --scope service/orders-api/staging \
  --action deployment.rollback \
  --ttl 15m \
  --reason "Sandbox emergency recovery exercise"
~~~

Never use break-glass to bypass the change process for routine work. Emergency access requires dedicated alerts, full auditing, and post-incident review.

## 23. Exercise 12 — Revoke and verify expired permissions

After a JIT grant's TTL expires or it is revoked:

~~~bash
idpctl access revoke --grant GRANT-LAB-0044 --reason "Lab complete"
idpctl access explain --subject operator-binh --action logs.read --resource service/orders-api
idpctl breakglass revoke --grant BG-LAB-0045 --reason "Emergency action completed"
~~~

Expected results:
- Grant transitions to `REVOKED` or `EXPIRED`.
- Token/session caches do not continue allowing actions past policy deadlines.
- API/backend denies subsequent requests.
- Audit records actor, timestamp, reason, and grant ID.
- No leftover temporary credentials or unnecessary role bindings.

If an access token still retains permission after revocation, inspect token lifetime, introspection/cache invalidation, and resource server enforcement.

## 24. Exercise 13 — Auditor inspects evidence

Sign in as `auditor-hoa`. The auditor has read-only access to audit evidence within lab scope and cannot execute or modify requests.

~~~bash
idpctl audit search --change-ref CHG-LAB-0042
idpctl audit timeline --request REQ-LAB-0042
idpctl audit verify --operation OP-LAB-0042
idpctl evidence export --operation OP-LAB-0042 --format json
~~~

Cross-check:
- Requester is accurate.
- Service/tenant/environment did not change.
- Policy decision includes version and result.
- Approver is independent of requester/executor per policy.
- Operator held a valid grant at execution time.
- Provider result matches observed deployment state.
- Denied attempts are recorded.
- JIT grants/break-glass include expiry/revocation evidence.
- No secrets or PII in exports.

The auditor must log an exception if events are missing or timestamps/actors/resources mismatch. Never alter audit records to make a timeline look seamless.

## 25. Audit evidence and integrity

A sound evidence bundle should contain:
- Manifest with bundle ID, export time, and scope.
- Request, approval, operation, and event references.
- Policy version and identity context.
- Provider request/resource references.
- Verification results.
- Hash/checksum for each file.
- Exporter identity and export audit event.
- Redaction profile and retention classification.

Checksums detect tampering after export, though they do not prove origin on their own. Store bundles in immutable/WORM storage or an audit system with proper access controls, retention locks, and logging. Never place secrets into a bundle just for evidence.

## 26. Verify separation of duties

Separation of duties reduces the risk of one principal requesting, approving, and executing a sensitive change alone.

| Control | Test to run | Outcome |
| --- | --- | --- |
| Requester ≠ Approver | Requester self-approves | Deny |
| Approver ≠ Executor | Approver self-executes if forbidden by policy | Deny |
| Operator executes only approved requests | Execute pending/rejected request | Deny |
| Auditor is read-only | Auditor calls mutation | Deny |
| Access admin cannot self-approve own grants | Self-approve access grant | Deny |
| Break-glass requires incident reference | Request missing incident | Deny |
| Permissions have TTL | Use after expiry | Deny |
| Scope bound | Use grant on another tenant | Deny |

Some organizations permit an approver to also be the service owner or operator in small teams. Where exceptions exist, policy must state conditions, risk acceptance, and compensating controls; never silently ignore separation.

## 27. Error handling in operational workflows

When a request or execution fails:
1. Check whether the request was accepted.
2. Check policy decision and approval state.
3. Read operation timeline and failure reason.
4. Inspect provider request ID and observed state.
5. Determine whether side effects may have occurred.
6. If outcome is `UNKNOWN`, reconcile before retrying.
7. Never alter the scope of an approved request.
8. Create a new request if target/action changes.
9. Retain audit evidence of both failed and retried operations.
10. Record incident/change references if the failure impacted workloads.

Never mark a request succeeded solely because the provider returned HTTP 200; verify resource state and catalog/observability projections.

## 28. Pre-mutation verification checklist

Before any action with side effects, confirm:
- [ ] Correct sandbox/account/project/cluster.
- [ ] Valid principal and authentication context.
- [ ] Role holds the action permission.
- [ ] Resource falls within tenant/service scope.
- [ ] Environment is permitted.
- [ ] Policy decision is `ALLOW`.
- [ ] Approval is independent and still valid.
- [ ] Request digest matches execution content.
- [ ] Change/incident reference is present.
- [ ] Idempotency key is stable.
- [ ] Operation plan and expected side effects reviewed.
- [ ] Audit sink is healthy.
- [ ] Rollback/reconciliation path defined.

If any mandatory item fails, stop before mutating.

## 29. Runbook: unexpected request denial

1. Save request ID, principal, action, resource, and timestamp.
2. Check authentication issuer, audience, group, and role mappings.
3. Check tenant/resource binding and environment.
4. Read policy decision/reason code and policy version.
5. Check grant expiry, approval requirements, and deny rules.
6. Do not self-grant admin or edit production policies to bypass the error.
7. If a grant is wrong in the sandbox, submit a new access request through the workflow.
8. If policy itself may be flawed, escalate to owner review and run regression tests.
9. Keep audit evidence of both denial and remediation.
10. Verify the new request grants only least-privilege permissions.

## 30. Runbook: unauthorized action produced a side effect

1. Halt workflows/credentials that might produce further side effects.
2. Open an incident and notify security/platform owners.
3. Preserve audit, request, operation, and provider evidence.
4. Determine blast radius: tenant, resources, environment, and timeframe.
5. Revoke involved principals/grants/tokens per incident procedure.
6. Inspect actual provider and resource state.
7. Do not blindly delete/roll back if data loss could occur.
8. Decide containment/rollback/reconciliation with the resource owner.
9. Verify all access and side effects have stopped.
10. Write a regression test for the authorization gap and review policies.

## 31. Safe lab cleanup

Upon completion:
- Revoke JIT and break-glass grants.
- Confirm no operations are still running.
- Delete ephemeral deployments/resources belonging strictly to the test run.
- Retain evidence bundles per retention policy.
- Delete unnecessary test-data fixtures.
- Do not delete audit evidence or shared sandbox resources.
- Reconcile ownership ledger and provider inventory.
- Save the cleanup report.

~~~bash
idpctl lab cleanup plan --run-id LAB-ACCESS-008 --dry-run
idpctl lab cleanup execute --plan PLAN-LAB-008
idpctl lab cleanup verify --run-id LAB-ACCESS-008
~~~

Cleanup must use exact resource IDs and ownership metadata. If resource ownership is unclear, keep it and request owner review; never delete by name prefix.

## 32. Deliverables to submit after the lab

Submit an evidence bundle containing:
1. Completed role/permission matrix.
2. Sample policy and policy version.
3. Request record and request ID.
4. Approval record and approver identity.
5. Operation timeline and provider references.
6. Audit events for allow and deny.
7. Negative test results.
8. JIT grant, break-glass, and revocation/expiry evidence.
9. Redacted diagnostic/evidence bundle.
10. Cleanup plan and verification report.
11. List of deviations, findings, and remediation owners.

Never submit credentials, secret values, raw customer data, or screenshots containing tokens/sessions.

## 33. Completion criteria

The lab is marked complete only when:
- Staging sandbox deployment is verified or failure paths are clearly documented.
- Requesters cannot self-approve.
- Operators cannot execute unapproved requests.
- Cross-tenant and production mutations are denied.
- Auditors can read evidence without mutation permissions.
- JIT/break-glass has scope, TTL, auditing, and revocation.
- Approvals bind to exact request content.
- Operations carry idempotency/correlation references.
- Evidence bundle is complete, redacted, and passes integrity checks.
- Cleanup verifies temporary resources are deleted or retained with rationale.

## 34. Fault test matrix

| Scenario | Expected outcome |
| --- | --- |
| Principal lacks role | Denied before mutation |
| Developer creates in-scope request | Accepted and awaits approval |
| Requester self-approves | Denied, audit event |
| Operator executes pending request | Denied, no provider call |
| Approver alters scope after approval | Requires new approval |
| Staging operator targets production | Denied |
| Developer accesses another tenant | Denied, no metadata leaked |
| Auditor calls deployment execute | Denied |
| Audit sink unavailable | Mutation blocked per policy |
| Request times out after acceptance | Look up by idempotency key |
| Provider times out after side effect | NEEDS_RECONCILIATION, no blind retry |
| JIT grant TTL expires | Backend denies |
| Break-glass missing incident reference | Denied |
| Break-glass revoked | Subsequent request denied |
| Stale token cache after revocation | Enforcement still blocks past revocation SLA |
| Approval binding mismatches digest | Execution denied |
| Duplicate execute request | Idempotency prevents duplicate side effects |
| Provider succeeds but catalog stale | Reconciliation updates projection |
| Evidence export contains secrets | Redaction test fails closed |
| Cleanup plan contains protected resource | Denied before execution |

## 35. Extension exercises

### Exercise 1 — Design roles for a small team

A team has only three people: requester, approver, and operator are sometimes the same person.

**Hint:** define separation requirements by risk; use an independent approver from another group or audited compensating controls. Never drop separation silently without recording risk acceptance.

### Exercise 2 — Broad permissions for fast resolution

An operator asks for tenant-wide admin for one hour to troubleshoot a deployment.

**Hint:** break down the needed actions, restrict service/environment and resource types, and use JIT with a short TTL. Tenant-wide admin is considered only with justification and special approval.

### Exercise 3 — Approval granted, yet artifact changed

The image tag remained `latest` and the digest changed after approval.

**Hint:** bind approval to an immutable digest and request hash; changing the artifact must require a new request/approval.

### Exercise 4 — Auditor needs to investigate without reading secrets

**Hint:** provide a redacted audit/diagnostic view, keep raw evidence in a restricted store, and log separate access audits.

### Exercise 5 — After-hours break-glass

Normal approvers are unavailable during an urgent incident.

**Hint:** design policy-based emergency approvals, incident commander or two-person control if feasible, short TTL, alerts, and mandatory post-review.

### Exercise 6 — API returns 202 without an audit event

**Hint:** check the transaction/outbox contract. If auditing is mandatory, requests must not be considered accepted until both operation and audit intent are durably written.

### Exercise 7 — Permission revoked while worker is running

**Hint:** define authorization checks at admission and execution boundaries; for long/sensitive actions, check revocation/cancel semantics and persist a decision snapshot.

### Exercise 8 — Approver and executor are the same principal

**Hint:** check policy separation. If disallowed, the backend must deny even if the UI renders the button; audit logs the attempted action.

### Exercise 9 — Operation succeeds but resource lands in the wrong region

**Hint:** compare desired scope in the request/approval against provider observed state; open an incident, contain, and reconcile instead of editing the catalog to mask the mismatch.

### Exercise 10 — Audit events missing correlation ID

**Hint:** treat this as an evidence gap; add propagation from request to queue/worker/provider and test continuity before expanding.

## 36. Operational checklist with authorization and audit evidence

1. Sandbox and test principals verified.
2. Role/permission matrix reflects least privilege.
3. RBAC combined with tenant/resource/environment scope.
4. Deny-by-default and server-side enforcement.
5. Requests include reason, change reference, and idempotency key.
6. Requester/approver/executor separation verified.
7. Approvals bound to immutable request scope/digest.
8. Operators execute only approved operations.
9. Production/shared/protected resources have deny guards.
10. Operation states and provider references saved.
11. Retries/reconciliation handle unknown outcomes safely.
12. Audit events record actor, action, resource, decision, result, and correlation.
13. Audit sink health checked prior to mutation per policy.
14. Auditors have read-only access and cannot alter evidence.
15. Diagnostic/evidence exports are redacted.
16. Evidence bundles include manifest, checksums, and retention.
17. JIT access has scope, TTL, reason, approver, and revocation.
18. Break-glass binds to incidents, alerts, and post-review.
19. Token/session caches adhere to revocation SLAs.
20. Negative tests run directly against the backend/API.
21. Runbooks exist for unexpected denials and unauthorized side effects.
22. Cleanup uses exact resource IDs, ownership, and dry-run.
23. Temporary resources deleted or retained with approval.
24. Evidence contains no secrets or out-of-scope data.
25. Decisions, findings, and remediation owners clearly recorded.

## Key takeaways

**A self-service action is safe only when permissions, scope, approvals, execution, and evidence tie to the same traceable request.** Roles do not replace resource scopes; approvals do not replace authorization; hiding UI buttons does not replace backend enforcement; break-glass is not permanent admin access; and audit records must connect requests to provider outcomes and verification.

For an Internal Developer Platform, **verify principal → check role and resource scope → create reasoned request → approve independently → execute with least privilege → track operation → verify provider state → store audit/evidence → revoke temporary access → clean up sandbox**. That way developers can still self-serve, operators can operate responsibly, and auditors can prove who did what, where, under which authority, and with what outcome.
