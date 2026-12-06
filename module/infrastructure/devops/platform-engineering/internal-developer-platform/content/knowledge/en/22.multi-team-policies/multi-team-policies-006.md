# Managing Exceptions with Rationale, Approvers, and Expiration

## 1. Why Does an IDP Need Controlled Exception Management?

An **Internal Developer Platform (IDP)** is an internal product enabling developers to self-create services, provision resources, and deploy via **golden paths**. Platforms need shared policies to protect data, isolate permissions across teams, control quotas/costs, and keep operations consistent. In reality, however, not every legitimate need fits standard configurations.

Common scenarios include:

- Product `checkout` needs extra staging PostgreSQL storage for an extended load test.
- Team `fulfillment` needs to keep a preview environment beyond standard TTL to reconcile results with a partner system.
- A migration requires a temporary quota or concurrency bump to finish inside a change window.
- A legacy service cannot adopt a new backup profile by the standard deadline because it needs a data migration plan.
- A production incident requires rolling back via an emergency operational route while the portal or policy service is degraded.
- A team needs an experimental capability in staging that the service catalog does not yet entitle by default.

If every case is flatly rejected, developers look for manual workarounds outside the IDP. If any admin can toggle `skipPolicy=true`, safety boundaries lose all meaning. Hence, an IDP needs an **exception** mechanism with rationale, accountable approvers, exact scope, expiration, and verifiable evidence.

The lesson **"Managing Exceptions with Rationale, Approvers, and Expiration"** belongs to the **Multi-Team Policies** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It focuses on turning exceptions into traceable, self-expiring governance decisions rather than blanket bypasses.

After this lesson, readers can:

1. Distinguish **valid-domain overrides**, exceptions, single-action approvals, and break-glass.
2. Identify which rules are exception-eligible and which have no tenant-level exceptions.
3. Design exception records capturing **rationale, evidence, requester, approver, target, allowed values, and expiry**.
4. Delegate approver rights across organization/product/team, separating requesters from approvers when separation of duties applies.
5. Enforce exceptions at request, execution, and runtime, blocking cross-tenant, cross-resource, or altered-input misuse.
6. Manage states, renewals, revocations, expirations, and resources that still exist past expiry.
7. Build audits, metrics, tests, and runbooks proving exceptions execute accurately.

> **Principle:** An exception is a decision with **a scope, a rationale, an accountable owner, and an end date**. It waives only an eligible rule in the exact approved context; it never creates broad administrative authority.

## 2. Distinguishing Overrides, Exceptions, Approvals, and Break-Glass

These concepts may appear within the same workflow yet carry distinct semantics.

| Concept | Meaning | Example | Effect |
| --- | --- | --- | --- |
| **Override** | User selects a non-default value inside the permitted domain | Default TTL 24h, picks 48h under 72h max | Per request/config; no rule waiver needed |
| **Approval** | Authoritative party approves a specific action or change | Approves policy-compliant prod DB resize | Bound to target/action/plan |
| **Exception** | Permits a case to exceed a rule flagged `exception-eligible` | Temporarily raises staging quota | Explicit scope and expiration |
| **Break-glass** | Emergency workflow for vital actions when normal paths fail | Production rollback during an incident | Very short-lived, tightly controlled, post-audited |
| **Policy change** | Modifies the rule itself for a governed scope | Organization raises max TTL from 72h to 96h | Versioned, owned, rolled out |
| **Compensating control** | Risk-mitigating safeguard when a condition is waived | Private network only, heightened cost alerts | Bundled with exception if policy requires |

### 2.1. An Override Is Not an Exception

If a team is allowed to pick preview TTLs from 1 to 72 hours, choosing 48 hours is just a valid override. No exception record or approver is needed. The backend still verifies quotas, ownership, and other rules.

If a team wants a 96-hour TTL against a 72-hour hard cap and the rule permits waivers, that is an exception request. If the cap is classified **non-exceptionable**, the request must be rejected; approvers cannot invent authority to waive it.

### 2.2. Approvals Do Not Alter Policies

An approver can authorize an already policy-compliant operation, such as a production deployment inside a change window. That does not allow them to change global policies, relax data residency, or skip encryption.

### 2.3. Break-Glass Is Not a Routine Exception

Break-glass applies to emergencies and typically uses dedicated identities, credentials, and audit paths. It may authorize predefined recovery actions under abnormal conditions, yet must not turn every rule into an waivable one.

### 2.4. Policy Changes Should Not Disguise Themselves as Exceptions

If multiple products repeatedly request the same exception, the current default or policy likely misses the mark. Rather than issuing hundreds of identical exceptions, policy owners should evaluate a formal, versioned, reviewed policy change.

## 3. Classifying Rules Before Permitting Exceptions

Not all rules can be waived. A registry should declare **exception eligibility** for every rule.

| Rule Category | Example | Waivable at Tenant Level? | Handling Approach |
| --- | --- | --- | --- |
| Legal/regulatory invariant | Legally mandated data residency | No, if law forbids | Deny; escalate to legal authority if interpretation needed |
| Org non-exceptionable guardrail | Production DBs must encrypt | No via tenant exception workflow | Deny; find compliant solution |
| Security hard prohibition | Never leak raw secrets via logs/Git | Generally no | Deny and handle per security policy |
| Delegated hard limit | Team/product quota with approved temp bump | Yes, if rule allows | Exception with owner/expiry |
| Operational constraint | Preview TTL, concurrency, maintenance window | Possibly | Scope, reason, duration, safeguards |
| Soft limit | Budget warning, recommended profile | Usually no exception needed | Warn/approve per policy |
| Compatibility transition | Legacy resource trailing new baseline | May use transition record | Migration plan and deadline |
| Emergency control | Rollback/containment during incident | Via break-glass procedure | Emergency auth, audit, post-review |

### 3.1. Non-Exceptionable Must Be an Explicit Attribute

Never rely on rule names or guess which approver holds rights. The policy registry should declare:

- Rule ID and version.
- Applicable scope.
- Rule type and mandatory severity.
- `exceptionEligible` boolean.
- Which authorities can approve if true.
- Mandatory preconditions and compensating controls.
- Maximum duration, usage limits, and renewability.
- Impact on in-flight operations and existing resources.

A tenant-admin must never flip an organization rule to `exceptionEligible`. Changing **rule classification** belongs strictly to the appropriate governance policy owner.

### 3.2. Never Waive Rules Merely Because Budget Exists

A high-budget product cannot buy the right to place `restricted` data in a banned region. Remaining quota does not allow disabling encryption. An urgent incident does not automatically legalize unlawful actions.

### 3.3. Waive Narrowly, Never the Whole Policy Bundle

A request may seek to raise storage from 200 GiB to 300 GiB while preserving encryption, backups, private networking, and approved regions. Exceptions must alter **only a small, explicit set of conditions**, never toggle off an entire policy bundle.

## 4. Principles for Designing Exceptions

A sound exception system should satisfy:

1. **Explicit:** no implicit exceptions via admin roles, environment variables, or arbitrary payloads.
2. **Scoped:** tied to tenant, resource, action, environment, field, and permitted value.
3. **Justified:** backed by specific rationale, goal, impact, and evidence.
4. **Authorized:** approver holds authority over the rule and target; requesters cannot self-approve where separation of duties applies.
5. **Time-bound:** explicit effective time and expiry; never indefinite.
6. **Least privilege:** opens only the minimum needed capability/cap.
7. **Auditable:** records decision, policy version, actor, approver, edits, and consumptions.
8. **Re-evaluable:** rechecked at execution and runtime per published semantics.
9. **Revocable:** revocable when risk, ownership, or conditions shift.
10. **Actionable:** developers know what to do upon denial or approaching expiry.
11. **Safe on expiry:** expiration never triggers blind deletion of live data.
12. **Governed:** recurring exceptions trigger policy reviews or golden-path improvements.

## 5. What Should an Exception Record Contain?

An exception record is a **governed lifecycle object**, not a casual comment in a ticket.

### 5.1. Field Groups

| Group | Suggested Fields | Purpose |
| --- | --- | --- |
| Identity | `exceptionId`, `tenantId`, `requesterId` | Identify record and requester |
| Target | `serviceId`, `resourceId`, `environment`, `providerScope` | Bound target object |
| Rule | `ruleId`, `policyBundleVersion`, `exceptionType` | Specify waived rule |
| Requested change | `field`, `requestedValue`, `maxUnits`, `action` | State exact override |
| Reason | `reasonCode`, `rationale`, `businessImpact` | Explain need |
| Evidence | `ticketRef`, `incidentRef`, `planDigest`, `estimateRef` | Prove context |
| Risk | `severity`, `dataClass`, `riskAssessment` | Assess consequences |
| Safeguards | `compensatingControls`, `monitoring`, `rollback` | Mitigate risk |
| Approval | `approverId`, `authorityRef`, `decision`, `decidedAt` | Prove authority |
| Time | `requestedAt`, `effectiveFrom`, `expiresAt`, `timezone` | Define validity |
| Usage | `maxUses`, `usedCount`, `operationIds` | Cap consumptions |
| Lifecycle | `status`, `revokedAt`, `closedAt`, `outcome` | Manage state |
| Audit | `createdVersion`, `updatedVersion`, `correlationId` | Trace changes |

Not every exception needs every field. A staging concurrency bump carries less risk than opening network access. Still, **rationale, target, rule, approver, expiry, and audit** are foundational.

### 5.2. Illustrative JSON Schema

~~~json
{
  "exceptionId": "exc-731",
  "status": "APPROVED",
  "tenantId": "tnt-checkout",
  "target": {
    "serviceId": "checkout/checkout-api",
    "resourceLogicalId": "tnt-checkout/checkout-api/staging/postgres",
    "environment": "staging"
  },
  "rule": {
    "ruleId": "staging.postgres.storage.max",
    "policyVersion": "tenant-guardrails@v12",
    "exceptionClass": "EXCEPTION_ELIGIBLE"
  },
  "requestedOverride": {
    "field": "storageGiB",
    "currentMaximum": 200,
    "approvedMaximum": 300
  },
  "reason": {
    "code": "TIME_BOUND_LOAD_TEST",
    "text": "Load testing for this month's data migration",
    "businessImpact": "Must complete before change window"
  },
  "evidence": [
    {"type": "change-ticket", "ref": "CHG-1842"},
    {"type": "cost-estimate", "ref": "estimate-882"}
  ],
  "approval": {
    "requestedBy": "user-741",
    "approvedBy": "user-209",
    "authorityRef": "product-budget-approver",
    "decidedAt": "2026-12-01T10:00:00Z"
  },
  "effectiveFrom": "2026-12-01T10:05:00Z",
  "expiresAt": "2026-12-08T10:05:00Z",
  "maxUses": 1,
  "usedCount": 0,
  "compensatingControls": [
    "private-network-only",
    "daily-cost-alert",
    "verified-cleanup"
  ]
}
~~~

This is an illustrative schema, not a required format for a specific product. Production requires schema validation, immutable decision history, field-level access controls, and secure evidence references.

### 5.3. Never Let Clients Self-Assert Approvers

Request bodies may carry requester rationale, yet `approvedBy`, `decision`, `effectiveFrom`, and `status=APPROVED` must be written by the approval service or an authorized actor. Never trust these fields from browsers, CLIs, or CI bots.

### 5.4. Record Both Requested and Approved Values

Never record merely "exception approved." Capture:

- Baseline policy value.
- Value requested by developer.
- Final approved value.
- Actual applied value.
- Which resource/operation consumed the exception.

If an approver authorizes at most 250 GiB when the initial request asked for 300 GiB, the system must enforce **250 GiB** or require requester confirmation — never execute the higher initial payload value.

## 6. Rationale and Evidence: Making Requests Evaluable

Reasons like "urgent," "need more capacity," or "business request" fail to give approvers enough context to judge risk.

### 6.1. A Strong Rationale Answers Five Questions

1. **Why** does current policy not suffice?
2. **What** needs to change, and on which resource/action?
3. **For how long**, and what is the business deadline?
4. **What is the impact** if denied?
5. **What risks and compensating controls** have been accounted for?

### 6.2. Reason Codes and Narrative

Use reason codes for trend analysis:

- `TIME_BOUND_LOAD_TEST`
- `DATA_MIGRATION_WINDOW`
- `PRODUCTION_INCIDENT_RECOVERY`
- `LEGACY_COMPATIBILITY`
- `PROVIDER_CAPACITY_CONSTRAINT`
- `SECURITY_REMEDIATION`
- `BUSINESS_DEADLINE`

Reason codes do not replace descriptions. For example:

**Insufficient:** "Need more storage urgently."

**Better:** "Migration testing for checkout staging needs 300 GiB for seven days to validate copy and rollback throughput. Current profile caps at 200 GiB. Change ticket CHG-1842 has an owner; incremental cost is confirmed by the product budget owner. Post-test, the workflow will shrink back to 200 GiB and verify capacity."

### 6.3. Evidence Needs Provenance and Access Control

Evidence may include:

- Change ticket or incident ID.
- IaC plan digest.
- Cost estimate and assumptions.
- Security review.
- Dependency/impact analysis.
- Data migration plan.
- Backup/restore test results.
- Owner acknowledgment.

Do not copy raw secrets, customer data, or sensitive ticket contents into exception records when a reference suffices. Approvers must hold permission to view linked evidence; links must never bypass data access controls.

### 6.4. Prevent Rationales from Automatically Acting as Licenses

An incident reference does not automatically permit arbitrary actions. The system must still check approver, rule eligibility, target, scope, time window, and required controls. **An incident does not waive all policies.**

## 7. Who Can Approve? Designing Authority by Rule and Scope

Approvers need **authority over the waived rule and specific target**, not merely a generic role named "admin."

### 7.1. Authority Matrix Example

| Exception Type | Requester | Appropriate Approver | Additional Conditions |
| --- | --- | --- | --- |
| Staging preview TTL bump | Developer/maintainer | Delegated team or product owner | TTL cap must be exception-eligible |
| Staging DB storage bump | Service owner | Product budget owner + data/platform owner if needed | Cost estimate and cleanup plan |
| Product quota bump | Product admin | Org capacity/budget authority | Verify provider capacity |
| Legacy backup transition | Service owner | Data protection/security owner | Migration deadline and evidence |
| Production destructive action | Maintainer/operator | Authorized production approver | Backups, retention, target check |
| Shared Kafka capacity | Consumer tenant | Owning platform team + capacity approver | Prefix, partitions, cost/usage |
| Security rule exception | Authorized service owner | Security governance authority if rule allows | Compensating controls |
| Break-glass incident action | Incident commander/operator | Emergency authority per runbook | Independent audit and post-review |

This is a governance example; organizations must map real roles. **Never assume every platform admin is a security approver or budget owner.**

### 7.2. Separation of Duties

For high-risk actions, requesters must not self-approve. Enforce:

- Requester and approver are distinct principals.
- Approver belongs to a verified group.
- Approver is not the sole owner of a resource requested for deletion.
- Certain changes require dual sign-off: product/budget owner plus security/platform owner.
- Approvers cannot approve beyond their delegated authority.

Not every minor exception needs two approvers; controls should be **proportionate to risk**.

### 7.3. Risk- and Threshold-Based Approvals

For example:

- Staging TTL +12 hours: team owner approves.
- Staging storage +100 GiB for seven days: product budget owner approves.
- Production DB public access: zero exceptions if strictly banned by org.
- Changing encryption keys or data regions: security/data governance review per rule.
- Production deletion: independent approver + retention verification.

### 7.4. Delegated Authority Needs Bounds

A product admin may approve up to a 20% product quota bump within a period, yet cannot self-grant overages exceeding organization or provider account caps. Authority records should state:

- Tenant/resource/action scope.
- Maximum value or threshold.
- Effective period and expiry.
- Whether sub-delegation is permitted.
- Authorized rule classes.
- Granting source and audit.

## 8. Exception Scope: As Narrow as Possible

A broad exception like "checkout may use large PostgreSQL" is hard to govern. Constrain across multiple dimensions.

### 8.1. Scope Dimensions

- Organization/product/team tenant.
- Service and logical resource ID.
- Environment (development/staging/production).
- Capability/resource kind.
- Action (create, resize, deploy, delete, read).
- Waived field and value/range.
- Provider/account/region.
- Data classification.
- Time window, usage count, and quota units.
- Operation/plan digest or release revision.

### 8.2. Never Scope Broader Than Needed

| Request | Overly Broad Scope | Better Scope |
| --- | --- | --- |
| Seven-day storage test | All `checkout` DBs | Specific staging DB of `checkout-api` |
| Raise preview TTL | Entire organization | One team/service or bounded batch |
| Permit new provider profile | All environments | Staging, one product, one profile version |
| Production rollback | Whole cluster | One service, one release/operation |
| Backup migration | All legacy databases | Inventoried resource IDs with deadline |
| Shared Kafka | Consumer gets cluster admin | Specific topic prefix and quota |

### 8.3. Bind Scope to Resource Identity

Display names can collide across tenants. Bind to **immutable logical IDs**, tenant IDs, verified provider accounts/regions, and external bindings. Never grant exceptions based on a client-supplied name like `checkout-db`.

### 8.4. Scope Does Not Automatically Grant Access

A quota exception grants zero rights to read secrets. A TTL exception grants zero rights to edit another tenant's resources. Actors still need **independent authorization** for the waived action.

## 9. Expiration: Start, Expiry, and Validity Calculation

Even an exception "with an expiry" poses risk if exact timestamps and semantics are vague.

### 9.1. Key Timestamps

- `requestedAt`: when submitted.
- `decidedAt`: when approver decided.
- `effectiveFrom`: when exception becomes usable.
- `expiresAt`: when exception ceases to be usable.
- `lastUsedAt`: most recent consumption.
- `closedAt`: when follow-up closed.
- `revokedAt`: if revoked early.

Store timestamps in UTC, show clear timezones in UIs, and rely on synchronized system clocks. Never store ambiguous deadlines like "end of Friday" without a timezone.

### 9.2. Expiry Does Not Necessarily Equal Resource Lifecycle

An exception allowing **creation** of a large DB profile for 24 hours expires after creation; the DB itself keeps existing. Upon expiry, define:

- Block using the exception for **new operations**.
- Is the created resource grandfathered for another period?
- Must it resize/migrate/clean up before a deadline?
- Who owns handling the remaining resource?
- Should a compliance finding or reminder open?

**Expiration of creation permission** differs from **expiration of operating an existing resource**. Specify this in the exception contract.

### 9.3. Keep TTLs Short and Purpose-Fit

A staging exception for a multi-day test should not carry a six-month expiry. A legacy migration may need longer, broken into milestones and periodic reviews. Never allow "never expires" for standard exceptions.

### 9.4. One-Time, Limited-Use, or Duration-Based?

- **One-time:** single operation only.
- **Limited-use:** up to N operations or N units.
- **Duration-based:** any valid actions within the time window.
- **Resource-lifetime:** for a specific resource existing under approved terms; requires separate review/renewal.

Pick carefully. A duration-based exception letting a team create 100 DBs in 24 hours differs sharply from a one-time exception for a single staging DB.

## 10. Exception Lifecycle Workflow

A state machine prevents cases where requests are approved yet nobody knows if they were used, expired, or revoked.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Requester submits rationale and evidence
    SUBMITTED --> REJECTED: Invalid or denied
    SUBMITTED --> PENDING_APPROVAL: Eligibility and scope pass
    PENDING_APPROVAL --> REJECTED: Approver denies
    PENDING_APPROVAL --> APPROVED: Authorized approval
    APPROVED --> ACTIVE: Effective time reached
    APPROVED --> EXPIRED: Expiry before activation
    ACTIVE --> PARTIALLY_USED: Limited-use exception consumed
    ACTIVE --> EXPIRED: Expiry reached
    PARTIALLY_USED --> ACTIVE: Remaining uses valid
    PARTIALLY_USED --> EXPIRED: Expiry reached
    ACTIVE --> REVOKED: Authority revokes
    PARTIALLY_USED --> REVOKED: Authority revokes
    ACTIVE --> CONSUMED: One-time use completed
    PARTIALLY_USED --> CONSUMED: Use limit reached
    CONSUMED --> CLOSED: Resource/operation follow-up complete
    EXPIRED --> CLOSED: Follow-up and audit complete
    REVOKED --> CLOSED: Cleanup/review complete
    REJECTED --> CLOSED
~~~

State names may vary in implementation. What matters is distinguishing **approved**, **currently active**, **consumed**, **expired/revoked**, and **post-follow-up closed**.

### 10.1. Transitions Must Have Guards

For example:

- `SUBMITTED → APPROVED` only when the approver is active and holds authority.
- `APPROVED → ACTIVE` only when `effectiveFrom` arrives, un-expired/un-revoked, and target/policy version remain compatible.
- `ACTIVE → CONSUMED` only after the consuming operation is durably recorded.
- `ACTIVE → EXPIRED` per authoritative clock.
- `EXPIRED → CLOSED` only when resource/operation follow-up is resolved or cleanly handed off to an owner.

Never allow clients to set `status` directly via a `PATCH` API.

### 10.2. Pending Approval Must Never Apply Early

A request in `PENDING_APPROVAL` cannot trigger side effects merely because an operation ID exists. Workers must verify exception/approval status and target digests before execution.

### 10.3. Retries Must Not Consume Multiple Uses

Limited-use exceptions require **atomic consumption** keyed by idempotency/operation ID. Workflow retries or duplicate messages must not deduct extra uses for the same operation.

## 11. Workflow from Request to Approval

~~~mermaid
flowchart TD
    Requester["Developer / service owner"] --> Form["Submit exception request"]
    Form --> Validate["Validate rule eligibility, tenant, target, scope, dates"]
    Validate --> Eligible{"Rule allows exception?"}
    Eligible -->|"No"| Deny["Reject with non-exceptionable reason"]
    Eligible -->|"Yes"| Risk["Assess risk, cost, impact, compensating controls"]
    Risk --> Route["Route to authorized approver(s)"]
    Route --> Decision{"Decision"}
    Decision -->|"Reject"| Rejected["Record denial and rationale"]
    Decision -->|"Approve"| Record["Persist immutable approval and exception"]
    Record --> Notify["Notify requester, owner and platform"]
    Notify --> Enforce["Enforce at request/execution/runtime"]
    Enforce --> Monitor["Track use, expiry, compliance and cleanup"]
    Monitor --> Close["Close with evidence and audit"]
~~~

### 11.1. Pre-Routing Verification Checks

The system should automatically verify:

1. Does the rule have `exceptionEligible=true`?
2. Does the requester hold permissions on the tenant/target?
3. Does the target resource exist with valid ownership?
4. Is the requested waiver value within allowed exception bounds?
5. Is the requested window within maximum duration?
6. Does an active overlapping exception already exist?
7. Are all required evidence types attached?
8. Is the approver group routed by rule and tenant?
9. Must compensating controls be configured prior to activation?
10. Are there conflicts with new policies or incident freezes?

### 11.2. Routing to Multiple Approvers

An exception may require:

- Product owner confirming business need.
- Budget owner confirming cost.
- Security owner confirming risk.
- Platform owner confirming capacity/operability.

Not every request needs all four. Use a **risk-based approval matrix** to preserve self-service speed and avoid approval fatigue.

### 11.3. Result Notifications

Requesters, service owners, and approvers need:

- Exception ID and status.
- Approved rule/field/value.
- Scope/target and usage limit.
- `effectiveFrom`/expiry.
- Compensating controls and owner.
- How to apply the exception in the API/portal.
- How to revoke, renew, or close.

Never send sensitive budget or evidence details to unauthorized recipients.

## 12. Request-Time Enforcement: Applying Exceptions on Admission

An `ACTIVE` exception record does not mean every actor can use it. Request-time PEPs must verify:

1. Caller is authenticated and authorized on the tenant/resource.
2. Requested waiver matches `ruleId` and compatible policy version.
3. Exception is `ACTIVE`, un-expired/un-revoked, and has remaining uses.
4. Target logical ID, environment, action, and field match.
5. Requested value does not exceed approved value/range.
6. Approver authority and required controls remain valid.
7. Quotas, budgets, entitlements, and other security guardrails still hold.
8. Exception is atomically consumed/reserved if one-time/limited-use.
9. Operation records exception ID, policy decision, and effective spec digest.

### 12.1. API Request Example

~~~http
POST /v1/tenants/tnt-checkout/resources HTTP/1.1
Authorization: Bearer <verified-token>
Idempotency-Key: checkout-db-test-exc-731
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "environment": "staging",
  "capabilityId": "managed-postgres",
  "profileId": "postgres-medium",
  "storageGiB": 300,
  "exceptionId": "exc-731"
}
~~~

The backend **never trusts client-supplied `exceptionId`**. It loads the authoritative record, verifying actor, tenant, rule, target, expiry, use count, approved value, and current policy. If the exception approved 250 GiB yet the request asks for 300 GiB, reject or require re-approval — never silently apply the larger number.

### 12.2. Decision Response

~~~json
{
  "decision": "PERMIT_WITH_EXCEPTION",
  "exceptionRef": "exc-731",
  "ruleId": "staging.postgres.storage.max",
  "approvedValue": 300,
  "effectiveValue": 300,
  "expiresAt": "2026-12-08T10:05:00Z",
  "obligations": [
    "private-network-only",
    "daily-cost-alert",
    "verified-cleanup"
  ]
}
~~~

Illustrative response. All other mandatory constraints remain in effect; the exception waives only the approved field/rule.

### 12.3. Request Errors Need Clear Reason Codes

| Error Code | Meaning | Action |
| --- | --- | --- |
| `EXCEPTION_NOT_FOUND` | No authoritative record | Check ID/request |
| `EXCEPTION_NOT_ACTIVE` | Before `effectiveFrom` or inactive state | Wait/check approval |
| `EXCEPTION_EXPIRED` | Past expiration | Submit new request if rule allows |
| `EXCEPTION_REVOKED` | Revoked | Contact owner/approver |
| `RULE_NOT_EXCEPTIONABLE` | Rule cannot be waived | Pick compliant option |
| `EXCEPTION_SCOPE_MISMATCH` | Tenant/resource/action outside scope | Fix target or request scoped exception |
| `EXCEPTION_VALUE_EXCEEDED` | Value exceeds approved cap | Request approval for new value |
| `EXCEPTION_USE_LIMIT_REACHED` | Uses exhausted | Request new exception if valid |
| `APPROVER_AUTHORITY_INVALID` | Approval lacked authority | Re-route to proper authority |
| `REQUIRED_CONTROL_MISSING` | Missing safeguard | Complete required control first |
| `POLICY_CHANGED` | New rule invalidates exception | Re-evaluate/migrate |

Never return a generic 403 for all cases; CLIs and CI rely on stable, machine-readable codes.

## 13. Execution-Time Enforcement: Rechecking Before Side Effects

An exception may be approved at 09:00 while the worker runs at 10:00. Meanwhile:

- Approver's rights were revoked.
- The exception was revoked.
- The target resource changed tenants.
- Inputs/plans changed.
- The tenant was suspended.
- A new mandatory policy took effect.
- Quotas/provider capacity ran out.
- Compensating controls were not enabled.

Workers must **recheck exceptions and approvals** immediately before critical side effects.

### 13.1. Execution Gate

- Load the exception from the authoritative store.
- Check status, `effectiveFrom`, `expiresAt`, and `revokedAt`.
- Verify actor/tenant/target/action/resource bindings.
- Match requested/approved/effective values and plan digest.
- Verify approver authority at decision time; if governance requires, confirm approval was not revoked.
- Verify quota reservation, cost guards, and compensating controls.
- Enforce current mandatory non-exceptionable rules.
- Execute only with scoped provider identity and pinned spec.
- Idempotently record consumption and operation link.

### 13.2. Never Pin Exceptions as Perpetual Licenses

Operations store approved exception evidence, yet before side effects must verify **continued validity and scope**. If an exception expires while a job waits, semantics must specify whether an already-started step finishes or the next step halts. High-risk side effects generally require checks before every critical write.

### 13.3. Approval Scope Must Bind to Plans

If an exception permits 300 GiB storage yet the IaC plan opens a public endpoint or switches regions, never let that exception permit the entire plan. Evaluate **plan diffs** and mandatory controls independently.

### 13.4. Unknown Outcomes and Retries

If a provider times out after potentially creating a resource, never blindly consume a one-time exception again. Look up the resource by logical ID/idempotency token, verify whether the operation already consumed the exception, and update the ledger. Retrying the same operation must not count as a fresh consumption.

## 14. Runtime Enforcement: Active Exceptions Do Not Waive All Checks

Once a resource is created, an exception may cover only **one-time creation** or a configuration existing for a bounded period. Runtime observers must distinguish:

- Resource running with the approved value.
- Resource exceeding exception scope/value.
- Exception expired while resource still exists.
- Compensating control disabled or broken.
- New policy rendering the resource non-compliant.
- Observer lacking sufficient data to verify.

### 14.1. Compliance Condition

~~~json
{
  "findingId": "finding-811",
  "tenantId": "tnt-checkout",
  "resourceLogicalId": "tnt-checkout/checkout-api/staging/postgres",
  "ruleId": "staging.postgres.storage.max",
  "exceptionId": "exc-731",
  "status": "EXCEPTION_ACTIVE",
  "approvedValue": 300,
  "observedValue": 300,
  "observedAt": "2026-12-03T10:00:00Z",
  "expiresAt": "2026-12-08T10:05:00Z",
  "ownerTeamId": "team-checkout-backend"
}
~~~

Illustrative schema. Upon expiry, status can shift to `EXCEPTION_EXPIRED_REMEDIATION_REQUIRED`; never mark it compliant while observed value still violates the baseline rule.

### 14.2. Expiration While Resources Remain

This is the most critical scenario. Suppose an exception grants 300 GiB storage for seven days, and after seven days the DB still holds data. The system must:

1. Warn the owner ahead of expiry.
2. Determine if resizing back to 200 GiB is safe.
3. Check capacity, data usage, backups, and downtime.
4. Open a remediation operation/approval if needed.
5. If unable to shrink at once, request a new exception **only if the rule permits**, or an escalated transition plan.
6. Keep audits and quota usage reflecting the real resource.
7. Never auto-delete a database just to "become compliant."

### 14.3. Compensating Controls Must Be Monitored

If an exception requires daily cost alerts, private networking, or enhanced logging, observers must verify those controls stay active. If safeguards fail, the exception may be suspended/revoked per policy and emit a dedicated finding.

### 14.4. Created Resources Must Not Change Ownership via Exceptions

If a service transfers from `checkout` to `fulfillment`, run a controlled migration workflow and resource binding update. Old exceptions do not follow resources to new tenants unless rules/authorities explicitly permit re-issuance or transfer.

## 15. Renewing, Modifying, and Revoking Exceptions

### 15.1. Renewal Is Not Automatic Time Extension

A renewal request must re-evaluate:

- Does the original rationale still hold?
- Does the resource/operation still need the exception?
- Were uses exhausted or scopes exceeded?
- Were compensating controls effective?
- Did cost, risk, or ownership change?
- Did the baseline policy change?
- Who holds authority to approve an extension?

Create a **new exception revision** instead of overwriting decision history. Renewals should carry maximum durations and renewal caps where appropriate.

### 15.2. Editing an Exception Requires Re-Approval

Changing target resource, field, value, environment, duration, or compensating controls changes decision scope. Never `PATCH` an `ACTIVE` exception directly to widen privileges outside the workflow.

### 15.3. Reasons for Revocation

- Incident/security concern.
- Approver or authority discovered invalid.
- Resource owner/tenant changed.
- False evidence or inaccurate requester claims.
- Compensating controls failed.
- Budget/quota/provider constraints shifted.
- Policy rule changed, making the exception incompatible.
- Exception completed or no longer needed.

### 15.4. Revocation Does Not Automatically Equal Resource Deletion

Revocation blocks **subsequent use of the exception** and may halt future operations. For existing resources, follow a remediation plan respecting data safety, availability, and retention. For emergency containment, use a separate authorized, audited action.

## 16. Managing Exceptions for In-Flight Operations

An operation may sit in `WAITING_APPROVAL`, `PENDING`, `PROVISIONING`, or `WAITING_EXTERNAL` when an exception changes state.

| Event | Unstarted Operation | Running Operation | Existing Resource |
| --- | --- | --- | --- |
| Exception approved | Can activate | Recheck before step | Applies within scope/expiry |
| Exception revoked | Must not start | Block future side effects, handle partial state | Open finding/remediation |
| Exception expires | Must not be used | Recheck at next gate per contract | Handle per expiry policy |
| Target changes owner | Old exception invalid | Stop/revalidate | Ownership migration |
| New mandatory policy | May block | Recheck before side effects | Transition/immediate remediation |
| Approver authority revoked | Verify historical decision per governance | May pause for review | Review/revalidation |

**Never retroactively erase history.** Preserve the decision made at the time, then append revoke/expiry/new-policy events. This is vital to investigate and explain why an operation started.

### 16.1. Distinguishing Completed Steps

If a workflow created the DB before deploying the app, revoking the exception does not make the DB vanish. Workers must checkpoint:

- Side effects already executed.
- External resource ID.
- Quota reservation/usage.
- Remaining unexecuted steps.
- Whether cleanup is allowed or resource must stay.
- Accountable owner/approver for next steps.

### 16.2. Pause, Cancel, Compensate, or Continue?

- **Pause:** await a fresh decision.
- **Cancel:** stop unexecuted steps.
- **Compensate:** safely roll back completed side effects if appropriate.
- **Continue:** only if current policy and exceptions permit.
- **Manual review:** when provider state or data safety is uncertain.

Never collapse all cases into a single `FAILED` status; developers need to know which resources exist and whether charges accrue.

## 17. API and Access Control for the Exception Registry

An exception service needs APIs for requesters, approvers, workers, and runtime observers with distinct permissions.

### 17.1. Illustrative Endpoints

~~~http
POST /v1/tenants/tnt-checkout/exceptions HTTP/1.1
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "ruleId": "staging.postgres.storage.max",
  "targetResourceId": "tnt-checkout/checkout-api/staging/postgres",
  "requestedValue": 300,
  "unit": "GiB",
  "reasonCode": "TIME_BOUND_LOAD_TEST",
  "rationale": "Validate migration throughput before change window",
  "evidenceRefs": ["CHG-1842", "estimate-882"],
  "requestedDurationHours": 168
}
~~~

The system may return:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/exceptions/exc-731
Content-Type: application/json

{
  "exceptionId": "exc-731",
  "status": "PENDING_APPROVAL",
  "requiredApproverRoles": [
    "product-budget-owner",
    "platform-data-owner"
  ]
}
~~~

Hypothetical API. Requesters must never pass `approvedBy`, `status=ACTIVE`, or arbitrary `expiresAt` to self-grant permissions.

### 17.2. Permissions by Actor

| Actor | Typically Needed Permissions |
| --- | --- |
| Requester | Create and view own/granted-tenant requests |
| Service owner | View exceptions affecting resources, supply evidence |
| Approver | Read requests/evidence, approve/reject within authority |
| Tenant admin | Manage exceptions in delegation scope; no self-approval under SoD |
| Workflow worker | Verify exceptions, consume limited uses, log operation refs |
| Runtime observer | Read policy/exception states and create findings |
| Auditor/security | Scoped audit reads, cannot edit records |
| Platform admin | Manage registry per dedicated governance rights |

### 17.3. Read APIs Also Require Authorization

Knowing an `exceptionId` does not authorize reading another tenant's rationale, cost estimates, or evidence. List/search/export endpoints must filter on the backend by tenant/role. Audit evidence can be more sensitive than status metadata.

### 17.4. Immutable History

Status updates can go through controlled commands, while **decision events remain immutable**: submitted, approved, rejected, activated, consumed, renewed, revoked, expired, closed. Never edit historical records to pretend an exception was never used.

## 18. Audits and Compliance Evidence

Every exception must answer: **who requested it, why, who approved it, under what authority, for which resource, during what window, how was it used, and what was the final outcome?**

### 18.1. Sample Audit Event

~~~json
{
  "eventType": "EXCEPTION_APPROVED",
  "exceptionId": "exc-731",
  "tenantId": "tnt-checkout",
  "ruleId": "staging.postgres.storage.max",
  "requestedBy": "user-741",
  "approvedBy": "user-209",
  "authorityRef": "product-budget-approver",
  "approvedValue": 300,
  "effectiveFrom": "2026-12-01T10:05:00Z",
  "expiresAt": "2026-12-08T10:05:00Z",
  "reasonCode": "TIME_BOUND_LOAD_TEST",
  "evidenceRefs": ["CHG-1842", "estimate-882"],
  "policyVersion": "tenant-guardrails@v12",
  "correlationId": "corr-731"
}
~~~

### 18.2. Linking the Audit Chain

- Request submission and evidence snapshot/reference.
- Eligibility decision.
- Approval/rejection, approver authority, and rationale.
- Activation and policy version.
- Each exception consumption.
- Operation/plan/provider resource bindings.
- Safeguard status and runtime findings.
- Renewal/revocation/expiry.
- Remediation, cleanup, and closure.

Never log tokens, secrets, or unnecessary customer data. Audits require retention, access controls, and tamper protection per organizational policy.

### 18.3. Propagating Exception IDs Across Systems

Exception IDs can attach to operations, IaC run metadata, change records, and compliance findings. Avoid copying full rationales into logs; use authorized references. Tracing a provider resource walks from external ID → logical resource → operation → exception → approval.

## 19. Security Threats and Defenses

| Threat | Consequence | Control |
| --- | --- | --- |
| Requester supplies `approvedBy` | Self-granted exceptions | Server-side approval authority, signed decisions |
| Approver lacks authority | Policy relaxed at wrong tier | Authority registry, scoped roles |
| Another tenant's exception ID | Cross-tenant usage | Tenant/target binding checks |
| Replaying one-time exception | Multiple consumptions | Atomic consumption + idempotency |
| Payload altered post-approval | Exception used for different values | Input/plan digest bindings |
| Extending expiry via PATCH | Indefinite exceptions | Revisions + re-approval |
| Clock/timezone ambiguity | Post-expiry usage | UTC, authoritative clocks, expiry enforcement |
| Fake or stale evidence | Bad decisions | Source references, verification, review |
| Exception applied to non-exceptionable rule | Breaks invariants | Rule registry classification, deny precedence |
| Compromised approver account | Malicious approvals | MFA/step-up, SoD, anomaly detection |
| Resource owner changes | Old exception affects new tenant | Ownership revalidation/migration |
| Worker uses revoked exception | Unauthorized side effects | Execution-time checks, provider IAM |
| Expiry job fails | Exception outlives deadline | Synchronous checks + periodic sweeper |
| Runtime control disabled | Safeguards vanish | Continuous monitoring and revocation policy |
| Audit tampered/deleted | Loss of forensics | Append-only/protected audits, restricted admins |

### 19.1. Do Not Rely Solely on Expiry Sweepers

An hourly scheduled job may flip statuses to `EXPIRED`, yet an API request arriving right after `expiresAt` must still be rejected **by synchronous evaluation**. Sweepers only handle status updates, notifications, and post-expiry follow-ups.

### 19.2. Guarding Against Clock Skew

- Store UTC timestamps.
- Use synchronized clocks on authoritative services.
- Define inclusive/exclusive bounds explicitly (e.g., `now < expiresAt`).
- Never use client machine time.
- Monitor clock skew metrics and test right on expiry boundaries.

### 19.3. Preventing Escalation via Delegation

If an approver can authorize a 10% quota bump, they cannot use an exception to authorize another approver to grant 100% without proper delegation. Authority must **never self-expand** via exceptions.

## 20. Fail-Safe Behavior When Exception or Approval Authorities Are Unavailable

During outages of the exception service, behavior must match action type and available evidence.

| Scenario | Behavior |
| --- | --- |
| Creating new exceptions | Never activate without decision authority |
| Using existing exception for prod action | Recheck authoritative status/expiry; if unverifiable, block or route to controlled recovery |
| Read-only status viewing | Can use bounded caches, display freshness |
| Cleaning up expired sandboxes | Follow retention/ownership and current permissions |
| Break-glass incident | Use separate approved emergency procedure |
| Runtime observer disconnected | `UNKNOWN`/`STALE`; never assume exception remains valid |
| Audit store unavailable | High-risk actions must halt if mandatory evidence cannot be written |

**Never fail-open merely because the exception service errors.** Signed/cached decisions may be honored per policy only when scope, expiry, revocation freshness, and risk tier are verified. Design these rules upfront rather than letting workers improvise.

## 21. Renewals and Revocations: Post-Approval Lifecycle

### 21.1. Renewal Workflow

Before expiry, notify the requester/owner. Renewals must verify:

- Original rationale remains valid.
- Resource state and actual usage still require it.
- Compensating controls operated effectively.
- Updated cost/risk assessment.
- New deadline and required duration.
- Approver authority remains valid.
- Rule remains exception-eligible.
- Whether a formal policy change or remediation should replace the exception.

Never auto-renew merely because a resource has not been cleaned up; that turns temporary exemptions into permanent privileges.

### 21.2. Revocation Workflow

When revoking:

1. Record reason, actor, authority, and effective time.
2. Block new requests from using the exception.
3. Notify requester, service owner, and operators.
4. List in-flight operations and created resources.
5. Block invalid future side effects.
6. Trigger remediation/containment workflows by risk.
7. Verify quotas, resource state, and safeguards.
8. Close once owner and evidence are confirmed.

### 21.3. Never Revoke History

Do not delete records upon revocation or expiry. Retain statuses, events, and operation links for auditing. Sensitive details may be hidden from unauthorized users, while audit authorities keep access per retention rules.

## 22. Exception Metrics and SLOs

High exception counts are not inherently bad, yet **long-lived, over-scoped, or repeated exceptions** signal poorly tuned policies or templates.

| Metric | Meaning |
| --- | --- |
| Active exceptions by rule/tenant | Where risk is currently waived |
| Non-exceptionable request attempts | Developers/automation misunderstanding or probing bypasses |
| Approval lead time | Is the workflow causing bottlenecks? |
| Approval rejection rate | Requests lacking evidence or misaligned with policy |
| Exception age / overdue count | Lingering or unclosed exceptions |
| Renewal rate | Are exceptions becoming routine? |
| One-time use replay attempts | Replay risk or idempotency bugs |
| Exceptions without linked owners | Unowned post-expiry follow-up |
| Compensating-control compliance | Are safeguards still running? |
| Revocation-to-enforcement latency | How quickly revocations take effect |
| Expiry-to-remediation time | How fast resources return to compliance |
| Exception-caused incidents | Actual realized risk |
| Repeated exceptions by capability | Golden paths/defaults needing improvement |
| Exception-related developer friction | Impact on self-service velocity |

### 22.1. Illustrative SLOs

- 100% of `ACTIVE` exceptions carry rule, target, approver authority, and expiry.
- 100% of one-time/limited-use consumptions record idempotently.
- Zero new requests accepted after `expiresAt` per authoritative clock.
- 95% of expiry reminders sent ahead of deadlines within SLA.
- 100% of non-exceptionable requests denied before provider side effects.
- High-risk exceptions have assigned owners/remediation plans within review windows.

Reference targets; calibrate to risk appetite and operational capacity. Never optimize **approval time** by dropping separation of duties or lowering evidence quality.

### 22.2. Using Data to Improve Golden Paths

If `checkout` asks for a TTL bump every week, the 24-hour default may be too short or cleanup workflows misaligned. If multiple teams request the same profile, revisit catalog entitlements. Exception analytics should **reduce repeat exception demand**, not merely produce compliance reports.

## 23. Testing the Exception Workflow

### 23.1. Eligibility and Authorization

1. Non-exceptionable rule → request rejected.
2. Requester lacks tenant rights → cannot create valid exception.
3. Approver lacks authority for rule/tenant → cannot approve.
4. Requester self-approves high-risk exception when SoD applies → denied.
5. `checkout` exception used by `fulfillment` → denied.
6. Staging exception used in production → denied.
7. Expired approver delegation → cannot approve.
8. Forged approval fields in request body → ignored/rejected, never activated.

### 23.2. Scope, Value, and Expiration

9. Requested value exceeds approved value → denied.
10. Plan digest shifts post-approval → re-approval required.
11. Request before `effectiveFrom` → unusable.
12. Request at/after `expiresAt` per boundary contract → denied.
13. Revoked exception → unusable.
14. Two workers concurrently consume limited-use exception → only permitted count succeeds.
15. Retrying same operation → does not consume extra uses.
16. Target owner changes → revalidate/revoke/transfer per policy.
17. Exception lacking expiry → rejected for normal exception types.

### 23.3. Execution and Runtime

18. Exception expires while operation waits → execution gate blocks future side effects per semantics.
19. New mandatory rule appears → exception cannot waive non-exceptionable rules.
20. Provider times out after side effect → observe-before-retry, zero duplicates.
21. Compensating control disabled → finding/revocation per policy.
22. Exception expires while DB holds data → remediation, zero auto-delete.
23. Runtime observer stale → `UNKNOWN`, never shown compliant.
24. Resource moves tenants → old exception does not carry over automatically.
25. Revocation mid-workflow → blocks future steps, logs partial state.
26. Break-glass → identity, scope, expiry, and audit verified.

### 23.4. Audit and Availability

27. Every state transition logs actor/time/correlation ID.
28. Read APIs never leak other tenants' rationale/evidence.
29. Expiry sweeper fails while synchronous checks still deny.
30. Exception service outage does not fail-open high-risk actions.
31. Renewals create new revisions/events without overwriting history.
32. Closure allowed only with post-follow-up owner/evidence or clean handover.

**Tests must verify provider side effects and quota/resource states**, not merely HTTP status codes on exception APIs.

## 24. Real-World Scenario: Expanding Staging Storage for One Week

### 24.1. Context

Team `checkout-backend` needs to grow staging PostgreSQL from 200 GiB to 300 GiB for seven days to test a migration. Rule `staging.postgres.storage.max` caps at 200 GiB and is flagged **exception-eligible** up to 14 days in the policy registry. All other rules remain intact: encryption, private networking, backups, tenant ownership, and budget.

### 24.2. Request Flow

1. Developer submits an exception request citing load/migration testing.
2. Attaches change ticket, cost estimate, resource ID, and deadline.
3. System verifies requester belongs to a team granted access to `checkout`.
4. Rule eligibility permits the exception and duration falls within max.
5. Product budget owner confirms spend.
6. Platform data owner confirms storage/profile and capacity.
7. Approver signs off on exactly 300 GiB, the staging DB target, seven days, and compensating controls.
8. Exception transitions to `ACTIVE` at `effectiveFrom`.
9. API request references the exception ID; backend re-verifies scope/value/expiry.
10. Workers pin effective spec, run execution gate, and enforce provider plan gate.
11. Runtime observer verifies private networking stays enabled and cost alerts fire.
12. Ahead of expiry, system reminds the owner to shrink to 200 GiB or renew if eligible.
13. After shrink/cleanup is verified, exception moves to `CLOSED` with retained audit.

### 24.3. What If the Approver Only Approves 250 GiB?

The initial request asked for 300, yet the decision records `approvedMaximum=250`. Workers must never apply 300. The requester must either confirm the 250 effective spec or submit an amended request for re-approval.

### 24.4. What If the DB Cannot Shrink Storage?

Some providers do not support shrinking in place. That requires migrating data to a new resource or obtaining a new exception/transition if policy permits. Never delete the source DB without verified backups, replication/cutover checks, and retention approval.

### 24.5. What If the Rule Actually Disallows Exceptions?

The system rejects immediately at eligibility check, explaining that 200 GiB is non-exceptionable in this scope. The team must optimize data, use another approved test environment, or propose a **formal policy change** to the owner — never shop around for an unauthorized approver.

## 25. Design Exercise: Exception Governance for a Multi-Team IDP

**Context:** Northstar Retail has products `checkout`, `fulfillment`, and `analytics`. The IDP provides `ManagedPostgres`, `PreviewEnvironment`, `KafkaTopic`, and HTTP API templates. Each tenant has its own quotas and cost centers. Org guardrails:

- Mandatory production DB encryption and private networking.
- `restricted` data only in approved regions.
- Max preview TTL 72h, exception-eligible up to 7 days in staging.
- Max staging DB storage 200 GiB, exception-eligible up to 300 GiB.
- Production deletion requires approval and retention checks.
- `data-platform` owns Kafka; consumers get topic prefixes/quotas only.
- Break-glass defined for incident rollback/containment.
- Tenant admins cannot alter organization policies.

### 25.1. Tasks

1. Classify each rule as exception-eligible or non-exceptionable.
2. Define requester/approver authorities for TTL, storage, production deletion, and Kafka capacity.
3. Design an exception record schema with reason, evidence, scope, value, expiry, and usage limit.
4. Define the state machine and transition guards.
5. Write API request/approval payloads preventing clients from setting `approvedBy`/`status`.
6. Design one-time exception consumption safe under workflow retries.
7. Distinguish expiration of creation permissions from existing resource lifecycles.
8. Design execution gates when exceptions are revoked after `202`.
9. Propose runtime compliance findings when compensating controls break.
10. Build renewal/revocation workflows and handovers to resource owners.
11. Define break-glass paths and audits during policy service outages.
12. Write tests for cross-tenant use, approver scope, expiry boundaries, and non-exceptionable rules.
13. Select metrics detecting repeated exceptions and misaligned policies/templates.

### 25.2. Solution Hints

- Encryption/private-only/approved regions are non-exceptionable in this scenario.
- Preview TTL and staging storage define explicit scope, max duration, and value bounds.
- Product or budget owners approve within delegation; platform/data owners confirm capacity/operability.
- Production deletion requires independent approvers and retention evidence; never turn quota exceptions into delete rights.
- Exception records capture requested vs. approved values, rule version, authority, expiry, and use count.
- Workers recheck exceptions and plan digests before provider side effects.
- Resources surviving past expiry enter data-safe remediation, never auto-deletion.
- Break-glass applies strictly to predefined emergency actions with dedicated identities and post-audits.
- Exception analytics feed back into catalog, defaults, and quota policy improvements.

## 26. Game Day: Exception Revoked Mid-Provisioning

### 26.1. Hypothesis

"If an exception is revoked after request acceptance yet before the provider call, the IDP blocks out-of-scope future side effects, preserves accurate resource/usage state, and avoids duplicates on retry. If the resource already exists, the system opens owned remediation rather than deleting blindly."

### 26.2. Preparation

- Staging/test tenants and small resource profiles.
- A test exception with `maxUses=1`, tight scope, and short expiry.
- Operation/exception/quota/provider audits enabled.
- Inventory observer and rollback/cleanup runbook ready.
- Cost and provider call limits set.
- Halt on cross-tenant side effects or production impact.

### 26.3. Steps

1. Submit an exception request and approve it via an authorized test approver.
2. Submit a resource operation using the exception; receive `202` and quota reservation.
3. Pause the worker before the execution gate.
4. Revoke the exception via the authority service.
5. Resume the worker; expect `BLOCKED_EXCEPTION_REVOKED`, zero provider calls.
6. Replay the message to verify idempotency and ensure use count does not decrement again.
7. Run a second case where the provider already created the resource before a delayed callback, then revoke the exception.
8. Observer verifies external resource; worker does not recreate.
9. Open finding/remediation per data safety and policy.
10. Recover/clean up test resource with approval and release quota cleanly.
11. Reconcile exception events, approver identity, operation, provider inventory, and audits.
12. Evaluate developer guidance, notifications, and approval UX.

### 26.4. Pass Criteria

| What to Prove | Evidence |
| --- | --- |
| Authorized approver | Authority reference and decision event |
| Scoped/time-bound exception | Record and validation |
| Revocation effective | Execution gate rejects before new side effects |
| No replay | One-time usage not double-consumed |
| Partial resource handled | Provider inventory and remediation owner |
| Quota accurate | Reservation/active/releasing/released reconciled |
| No cross-tenant leaks | Target bindings and AuthZ logs |
| Complete audit | Request → approval → use → revoke → remediation |
| Developer clarity | Error reason, operation ID, and next action |

## 27. Anti-Patterns to Avoid

### 27.1. Exceptions as Mere Ticket Comments

Workers cannot enforce expiry or scope. **Need an authoritative exception registry and API.**

### 27.2. Vague Rationales

Cannot assess business impact or risk. **Require reason codes + rationale + evidence.**

### 27.3. Any Admin Role Can Approve

Risks approving across wrong tenants or rules. **Scope authority by rule, scope, and delegation.**

### 27.4. Self-Approving Requesters

Breaks separation of duties on sensitive actions. **Enforce SoD or dual approval by risk.**

### 27.5. Exceptions Without Expiration

Become permanent shadow policies. **Require `effectiveFrom`, `expiresAt`, reminders, and closure.**

### 27.6. One Exception Waiving All Rules

Storage exceptions used to skip encryption or swap regions. **Scope strictly to rule/field/action.**

### 27.7. Reusing Exception IDs Across Tenants

Cross-team privilege leakage. **Verify tenant/resource bindings and actor authorization.**

### 27.8. Approvals Unbound from Plans/Values

Payloads swapped post-approval. **Bind to approved values and digests/versions.**

### 27.9. Expiry Cron as the Sole Enforcement Gate

Failed cron leaves exceptions active. **Enforce synchronously at request/execution.**

### 27.10. Revocation Equals Instant Resource Deletion

Risks data loss. **Handle side effects and remediation per retention.**

### 27.11. Automatic Renewals

Exceptions linger unreviewed. **Re-evaluate rationale, cost, controls, and approvers.**

### 27.12. Break-Glass as `skipPolicy=true`

No scope or audit. **Enforce dedicated emergency identities, runbooks, expiry, and post-review.**

### 27.13. Ignoring Repeat Exception Analytics

Broken policies/templates persist forever. **Track patterns and feed product improvements.**

## 28. Pre-Approval Exception Review Checklist

1. Which rule ID and policy version are being waived?
2. Is the rule classified `exception-eligible`?
3. If not, was the request cleanly rejected?
4. Does the requester hold permissions on tenant/resource/action?
5. Are logical resource ID and provider bindings accurate?
6. Does the rationale explain need and denial impact?
7. Does evidence have valid source, freshness, and access control?
8. Are requested, current, and approved values separated?
9. Is scope bound to tenant/service/environment/action/field?
10. Could scope be narrowed or a compliant profile used instead?
11. Have cost/quota/capacity been assessed?
12. Are compensating controls concrete, measurable, and owned?
13. Does the approver hold authority for this rule and tenant?
14. Is requester/approver separation of duties required?
15. Are multiple approvers needed (security, budget, platform)?
16. Are `effectiveFrom`/`expiresAt`/timezones explicit and reasonable?
17. Are one-time/limited-use/duration semantics appropriate?
18. Does the exception enforce maximum duration/usage?
19. Does approval bind to plan/spec digest and approved values?
20. Can workers recheck/revoke before side effects?
21. Do runtime observers monitor safeguards and expiry?
22. How will resources still existing past expiry be handled?
23. Does the exception impact other tenants or shared resources?
24. Are audit trails and notifications enabled?
25. Are revocation and incident response paths ready?
26. Has this exception repeated enough to warrant a policy change?
27. Are all mandatory non-exceptionable guardrails preserved?
28. Can we verify zero unauthorized provider side effects via tests?

## 29. Post-Approval Exception Operations Checklist

1. Did the exception become `ACTIVE` at the right time and policy version?
2. Do using actors match tenant/target/action?
3. Do approved values match effective specs?
4. Are usage counts/reservations idempotent?
5. Are compensating controls running?
6. Have resource state or ownership changed?
7. Is expiry approaching, and was the owner notified?
8. Were renewals requested before deadline with fresh evidence?
9. Does revocation block unstarted operations?
10. Do partial side effects have resource inventory and owners?
11. Do expired resources have remediation/retention plans?
12. Are quotas/costs reconciled?
13. Are audit events complete and secret-free?
14. Do closed exceptions record outcomes and evidence?
15. Are repeat patterns fed into golden-path backlog improvements?

## 30. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, exceptions are a necessary part of **multi-team policies**, yet hold value only when governed as enforceable, auditable decisions. A proper exception specifies **which rule is waived, why, who requested it, who holds authority to approve it, which target, what value, from when until when, how many uses, and which safeguards must stay active**.

The safe lifecycle runs: **verify rule eligibility → authenticate requester/tenant/target → collect rationale and evidence → route to authorized approver → persist immutable decision → enforce at request and execution → monitor at runtime → renew/revoke/expire → remediate and close with proof**. Using an exception never replaces authorization, quotas, provider IAM, or non-exceptionable mandatory rules.

The goal is not burying every need in bureaucracy. **Valid overrides should be effortless**, exceptions reserved for genuinely exceeding eligible rules, and break-glass strictly for emergencies. With tight scope, short expirations, clear accountability, and remediation paths, an IDP can meet special needs while still protecting multi-team data, resources, costs, and permissions.
