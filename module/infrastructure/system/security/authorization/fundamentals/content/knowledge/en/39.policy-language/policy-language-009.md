# Obligation (Supplement 2): Mandatory Obligations When Enforcing Authorization Policies

In an authorization system, a `Permit` or `Deny` answer is sometimes not enough. A user is allowed to read a report, yet the system must **mask personal identification numbers** before returning the data. An administrator has permission to export data, yet must **complete additional verification** and the system must **record an audit event**. Such mandatory duties accompanying a decision are called **obligations**.

An **obligation** is a directive that the policy enforcement component must fulfill for the authorization decision to be applied with its intended meaning. It can specify how data is transformed, conditions to complete before the operation, evidence to produce, or post-operation behavior. When a mandatory obligation cannot be carried out, the application must not treat a `Permit` as unconditional access.

This **Obligation (Supplement 2)** lesson belongs to the **Policy language** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It situates obligations within the **subject – action – resource – context** model, distinguishes authentication from authorization decisions, and connects RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy governance, auditing, and testing for access vulnerabilities.

## Learning Objectives

After studying, learners can:

1. Distinguish **decision**, **obligation**, **advice**, and **policy condition**; recognize when omitting an obligation leads to unauthorized access.
2. Design a policy language expressing typed obligations, parameters, execution stages, and failure handling.
3. Understand the responsibilities of the Policy Decision Point (PDP), Policy Enforcement Point (PEP), and obligation-handling services.
4. Combine multiple obligations from RBAC, ABAC, ACL, or tenant policies without losing security constraints.
5. Implement an API flow ensuring server-side permission checks and obligation enforcement, accounting for transactions, auditing, caching, and policy changes.
6. Test both **decision outcomes** and **actual obligation behavior**.

## 1. How Do Obligations Differ from Conditions and Advice?

Consider a report export request:

```text
subject  = user:u_42, tenant=t_acme, role=report_analyst
action   = report:export
resource = report:r_17, tenant=t_acme, classification=restricted
context  = auth_assurance=mfa_verified, purpose=internal_audit
```

The policy might return:

```text
Decision: Permit
Obligations:
  - mask columns [personal_email, national_id]
  - add watermark "internal - u_42"
  - persist an audit event before making the export available
```

If the system returns the raw unmasked file, the export **violates policy**, even though the decision was `Permit`.

| Concept | Question Addressed | Example |
| --- | --- | --- |
| **Policy condition** | When does a rule apply and possibly allow? | `subject.clearance >= resource.classification` |
| **Decision/effect** | Allow, deny, or unable to evaluate? | `Permit`, `Deny`, `Indeterminate` |
| **Obligation** | What **must** the PEP do if enforcing the decision? | Mask email before returning data |
| **Advice** | **Optional** guidance that does not change access if ignored | Display a reminder "Internal data" |
| **Business workflow** | Business step outside or surrounding permission evaluation | Approval workflow to be granted a new role |

A requirement to **have MFA** can be modeled as an **ABAC condition**: insufficient authentication yields `Deny` or `Challenge` requiring interactive step-up. Another design expresses `Permit` with a `verify_recent_mfa` obligation; in this case the PEP **must verify success before the operation**, and `Permit` cannot be interpreted standalone. Either representation must uphold the same invariant: **without sufficient MFA, the action must not execute**.

### 1.1. Obligations Can Attach to Permit or Deny

- With `Permit`: `mask_fields`, `filter_rows`, `watermark`, `require_recent_mfa`, `audit_before_release`, or `set_response_header` when the header is a security requirement.
- With `Deny`: `audit_denied_attempt`, `notify_security`, or `increment_abuse_counter`.

If an obligation attached to `Deny` fails, the system **still must not grant access**. It can log the audit failure via a fallback path, return an appropriate error, or trigger an incident mechanism, but failing to log never turns `Deny` into `Permit`.

Not every operational action belongs in an obligation: ordinary performance metrics or UI tooltips can stay in application logic. Obligations should be reserved for tasks where **failure to perform them violates the policy's security, data, or compliance requirements**.

## 2. Roles of PDP, PEP, and Execution Services

The **PDP (Policy Decision Point)** evaluates policies; the **PEP (Policy Enforcement Point)** blocks or permits operations on the real execution path; **obligation handlers** carry out the duties issued by the PDP.

```mermaid
sequenceDiagram
    participant U as Client
    participant API as PEP at API
    participant PDP as Policy Decision Point
    participant H as Obligation handlers
    participant D as Data / audit store

    U->>API: GET /reports/r_17/export
    API->>API: Authenticate, determine tenant from trusted context
    API->>PDP: subject, action, resource, context, revisions
    PDP-->>API: Permit + mask + watermark + audit
    API->>H: Validate and prepare obligations
    H-->>API: Obligations supported, sufficient facts
    API->>D: Read data in verified tenant/scope
    API->>H: Mask data, apply watermark
    API->>D: Persist mandatory audit
    alt All mandatory obligations succeed
        API-->>U: Serve protected content
    else Obligation cannot be fulfilled
        API-->>U: Deny operation / appropriate error
    end
```

For read/write APIs, **obligation execution must happen on the server**. If an API sends raw data to the browser and asks the browser to hide sensitive fields, the data has already been exposed before the obligation ran. Likewise, hiding an "Export" button in the UI does not replace permission and obligation checks on the real endpoint.

A returned decision may contain policy codes and obligations, but **only a trusted service with corresponding handler code** may process them. The PDP should never return arbitrary SQL or scripts for the PEP to execute directly.

### 2.1. Responsibility Boundaries

| Component | Responsibility |
| --- | --- |
| **PEP/API** | Authenticate request, call PDP, enforce `Permit/Deny`, check obligations, block response/action if unmet |
| **PDP** | Evaluate policies over trusted facts, return effect, applicable obligations, policy version, and reasons |
| **PIP (Policy Information Point)** | Supply subject, resource, tenant, and environment attributes required by the PDP |
| **Obligation handler** | Execute only allowed obligation kinds: mask, watermark, audit, MFA, etc. |
| **Data/service layer** | Query within tenant/scope, keep data governed; never skip authorization on internal calls |
| **Policy management** | Govern schemas, versions, policy edit permissions, tests, and rollouts |

The PDP may return only a `Permit` decision with a list of obligations; the PEP must verify that all obligations **are understood, run in the right order, and have verifiable outcomes**. Receiving an unsupported obligation or missing required inputs must **fail closed**.

## 3. Designing Obligations in a Policy Language

No single syntax fits all policy engines. Some engines have first-class obligation primitives; with others, the application must define its own **response contract and obligation processor**.

Example of a hypothetical DSL for illustrating semantics:

```text
policy "restricted-report-export" version "v7" {
  target:
    action == "report:export"
    resource.type == "report"
    subject.tenant_id == resource.tenant_id

  permit_when:
    has_role(subject, "report_analyst", resource.scope)
    AND context.purpose == "internal_audit"

  obligations_on_permit:
    require_recent_mfa(max_age_seconds=600)
    mask_fields(fields=["personal_email", "national_id"])
    watermark(template_id="internal_export")
    audit_before_release(event="report.exported")

  deny_otherwise
}
```

**This is an illustrative language**, not syntax runnable directly on a specific product. In real deployments, policies must be parsed, type-checked, compiled/evaluated by the chosen engine, and produce responses conforming to a stable schema.

### 3.1. Structure of an Obligation

An obligation typically needs these attributes:

| Field | Purpose |
| --- | --- |
| `id` | Obligation identifier for auditing and deduplication |
| `kind` | Allowed handler type, e.g., `mask_fields` or `audit` |
| `stage` | Execute before action, before data release, on commit, or after commit |
| `parameters` | Typed configuration for the obligation |
| `applies_to_effect` | Whether the obligation binds to `Permit` or `Deny` |
| `required` or mandatory contract property | Must not be skipped if handler is missing or errors |
| `policy_id`, `policy_revision` | Source of the obligation to explain and reproduce decisions |

Example JSON response from a PDP:

```json
{
  "decision_id": "dec_7ca",
  "effect": "Permit",
  "policy_revision": "v7",
  "tenant_id": "t_acme",
  "reason_codes": ["ROLE_REPORT_ANALYST", "PURPOSE_ALLOWED"],
  "obligations": [
    {
      "id": "o_mfa",
      "kind": "require_recent_mfa",
      "stage": "before_action",
      "parameters": { "max_age_seconds": 600 }
    },
    {
      "id": "o_mask",
      "kind": "mask_fields",
      "stage": "before_release",
      "parameters": { "fields": ["personal_email", "national_id"] }
    },
    {
      "id": "o_watermark",
      "kind": "watermark",
      "stage": "before_release",
      "parameters": { "template_id": "internal_export" }
    },
    {
      "id": "o_audit",
      "kind": "audit_before_release",
      "stage": "before_release",
      "parameters": { "event_type": "report.export_attempted" }
    }
  ],
  "advice": [
    { "kind": "ui_notice", "message_code": "INTERNAL_DOCUMENT" }
  ]
}
```

Do not include secret subject attributes, JWTs, cookies, or sensitive data contents in obligation responses when handlers need only IDs or enums. `template_id` parameters should reference server-approved templates, preventing tenant admins from injecting arbitrary scripts into watermark messages.

### 3.2. Schema and Versioning

The policy language must clearly define:

- Is `kind` in the **allowlist** of supported handlers?
- Do `parameters` match types, size bounds, and enum values?
- Is this obligation kind permitted for the resource/action/tenant in question?
- Which schema versions are compatible between PDP and PEP?
- Do any obligations depend on others, and in what order must they run?
- If a policy adds a new obligation that an older PEP does not yet support, how is it handled?

For mandatory obligations, the safe answer when **the PEP does not understand an obligation** is **do not execute the action** and log a compatibility error. Never silently ignore an obligation simply because a handler has not been implemented.

## 4. Obligation Execution Timing

The same timing rule cannot apply to every kind of obligation. Choosing the wrong stage can expose data or commit an operation before mandatory checks run.

| Stage | Examples | Design Requirements |
| --- | --- | --- |
| **Before action** (`before_action`) | Verify recent MFA, verify approval, check permission bounds | If unmet, do not start the sensitive task |
| **During processing** (`during_action`) | Filter rows by tenant, exclude forbidden fields | Ensure data is never read/returned outside authorized scope |
| **Before data release** (`before_release`) | Mask, watermark, mandatory audit before serving file | Never transmit sensitive bytes before processing completes |
| **With transaction** (`on_commit`) | Write audit/outbox evidence alongside permission or state change | Avoid committing sensitive actions without required proof |
| **After commit** (`after_commit`) | Send notifications, ship committed audits to SIEM | Use outbox/retry; monitor pending state and processing failures |

### 4.1. Precondition Obligations

If policy requires MFA within the last 10 minutes, use `auth_time` or trusted MFA proof from the authentication system—**never accept a self-asserted `mfa_verified=true` field in a JSON request**. When the proof is no longer fresh enough, the API refuses to execute and may return a step-up challenge per the contract.

For critical resource access, approval requirements can be verified against a separate approval record carrying ID, scope, expiry, and approver. Never replace that obligation with a client-side checkbox.

### 4.2. Result-Transformation Obligations

Suppose a report contains `name`, `email`, `national_id`, and `amount`. Policy allows export, provided it:

1. Excludes rows outside the projects/tenants the subject may view.
2. Masks `email` and `national_id` before generating the export.
3. Applies a watermark with user identity and appropriate timestamp.
4. Releases the file only after all mandatory steps succeed.

Field filtering and row filtering must execute inside the trusted data pipeline; never send raw data and hide fields via CSS or JavaScript in the browser. For streaming responses, handlers must apply obligations to each chunk **before sending that chunk**; if a condition requires processing the entire file, write a protected temporary artifact before releasing it.

### 4.3. Post-Commit Obligations and Consistency

A simple atomic transaction cannot span all components such as a database, file storage, and an email system. If the obligation is **mandatory audit logging for a role grant**, write the audit event and outbox record **in the same transaction as the role assignment**, then let a worker push the record to the monitoring store after commit.

If the obligation is **do not release the file without audit evidence**, merely queuing an event after returning the download URL may fall short. Explicitly define what "audit succeeded" means (where it is durably stored), which state qualifies the file for release, retry mechanisms, and handling stuck jobs.

In workflow-based systems, create the export job in `PENDING` state, run masking/watermarking, persist the durable audit, and only then transition to `READY`. If any step fails, keep the job `FAILED` or `BLOCKED`—**never publish an unprotected artifact**.

## 5. Combining Multiple Obligations Across Policies

A request can match multiple rules:

```text
RBAC: project_analyst -> Permit export
  obligation: audit_before_release

ABAC: report.classification=restricted -> Conditional Permit
  obligation: mask_fields(["personal_email"])

Tenant policy: t_acme requires watermark on all exports
  obligation: watermark("internal_export")
```

If the combining algorithm selects `Permit`, **never keep only the first Permit rule's obligations**. Explicit obligation-combining rules are needed to preserve every mandatory constraint matching the final decision.

| Obligation Kind | Suggested Combination | Checks Required |
| --- | --- | --- |
| `mask_fields` | Union of columns to mask (if same schema and semantics) | Does any rule require dropping a field entirely? |
| `filter_rows` | Intersection of allowed row sets / apply all mandatory predicates | Never accidentally turn AND into OR |
| `max_export_rows` | Pick the smallest cap | Are units and quota scopes consistent? |
| `require_recent_mfa` | Pick the strictest verification age limit | Rely on trusted authentication timestamps and proof |
| `audit` | Merge cleanly or record all required event types | Avoid duplicate noise or dropped event categories |
| `watermark` | Combine per template policy, or flag incompatibility | Avoid overwriting mandatory watermarks |
| Two incompatible obligations | Refuse execution, alert conflict | Never "arbitrarily pick" the easier one |

### 5.1. Obligation Conflicts

Suppose policy A requires `export_format=csv` while policy B requires PDF-only exports with watermarks that the current mechanism cannot embed in CSV. If both are mandatory, the PEP must not drop B and send a CSV. It must reject the operation, request a compatible format, or raise a policy configuration error for administrators.

With multiple policies, define an algorithm combining both **effects** and **obligations**:

1. Evaluate all applicable rules over the **same fact snapshot**.
2. Combine `Permit/Deny/Indeterminate/NotApplicable` per policy.
3. Retain and process only obligations corresponding to the **final effect** and chosen combining rules.
4. Check conflicts, executability, ordering, and dependencies among obligations.
5. Execute the action only when the effect permits and every mandatory obligation for that effect is fulfilled.

If the final result is `Deny`, do not run `Permit` obligations like "export then watermark." However, `Deny`-bound obligations such as logging denied attempts may still need to run.

### 5.2. Obligations and Separation of Duties

A `Permit` rule might carry an obligation "require second-person approval." However, if the approver is the actor themselves or outside the permitted approver group, checking only that `approval_id` exists is insufficient. Handlers must verify approval contents, tenant scope, approver identity, expiry, and separation of duties.

Never use obligations as a shortcut to bypass policy. An RBAC grant does not become valid merely by writing an audit log; **being authorized to act** and **fulfilling post-authorization obligations** are two independent requirements that must both hold.

## 6. Server-Side Enforcement Example in TypeScript

The example below illustrates the PEP pattern: verifying the PDP result, checking obligation capability, and returning data only after mandatory obligations finish. This is **typed pseudocode**; actual functions depend on libraries and databases in use.

```ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Obligation =
  | { kind: "require_recent_mfa"; maxAgeSeconds: number }
  | { kind: "mask_fields"; fields: string[] }
  | { kind: "watermark"; templateId: string }
  | { kind: "audit_before_release"; eventType: string };

type Decision = {
  effect: Effect;
  policyRevision: string;
  obligations: Obligation[];
  decisionId: string;
};

async function exportReport(
  actor: AuthenticatedActor,
  reportId: string
): Promise<ProtectedFile> {
  // Tenant/subject come from verified session, never URL/body.
  const report = await reports.requireInTenant(reportId, actor.tenantId);
  const facts = await authzFacts.loadTrusted({
    actor, resource: report, action: "report:export"
  });
  const decision: Decision = await pdp.evaluate(facts);

  if (decision.effect === "Indeterminate") {
    throw new ServiceUnavailable("Unable to evaluate permissions");
  }
  if (decision.effect !== "Permit") {
    throw new Forbidden("Not permitted to export report");
  }

  // Validate all obligations before reading data.
  // Handlers must accept only kinds/schemas in the allowlist.
  const plan = validateAndCombineObligations(decision.obligations);
  if (!plan.supported || plan.hasConflicts) {
    throw new ServiceUnavailable("Unable to enforce policy");
  }

  if (plan.requireRecentMfa) {
    const assuranceOk = await identity.verifyRecentMfa({
      actor, maxAgeSeconds: plan.maxMfaAgeSeconds
    });
    if (!assuranceOk) {
      throw new StepUpRequired();
    }
  }

  // Fetch data within verified tenant/scope and still-valid facts.
  const rows = await reports.readAuthorizedRows(report, facts);
  const maskedRows = await maskingService.maskFields(rows, plan.maskFieldSet);
  const file = await renderExport(maskedRows);
  const protectedFile = plan.watermarkTemplateId
    ? await watermark(file, plan.watermarkTemplateId, actor.id)
    : file;

  // If audit is mandatory, persist durably before returning the file.
  if (plan.auditBeforeRelease) {
    await auditStore.appendDurably({
      eventType: plan.auditEventType,
      decisionId: decision.decisionId,
      policyRevision: decision.policyRevision,
      tenantId: actor.tenantId,
      actorId: actor.id,
      reportId: report.id,
      outcome: "export_prepared"
    });
  }

  // Only after this point may the HTTP layer emit protected content.
  return protectedFile;
}
```

**Limitations that must be addressed for production:**

- `validateAndCombineObligations`, `maskFields`, and `watermark` require schemas, allowlists, explicit error handling, and must never execute policy content as code.
- `readAuthorizedRows` must enforce tenant/scope in the DB and avoid client-driven queries. If permissions change between evaluation and read/write, versioning/snapshots or re-checks are required per consistency needs (TOCTOU).
- If file delivery is streaming, never let unmasked/unwatermarked bytes leave before relevant obligations complete.
- The `export_prepared` audit proves the file was prepared, **not that the user finished downloading it**. If download status is needed, record separate events per stage.
- File rendering can be resource-intensive; enforce timeouts, size caps, and secure cleanup of temporary artifacts if an obligation fails.
- If policy mandates audit logging and the audit store fails, do not proceed to return the file; report a system error or enter an approved recovery workflow.

### 6.1. Obligations on State-Changing Writes

For `role_assignment.grant` or `role_assignment.revoke`, obligations may require **mandatory auditing and approval**. Integrate these with the permission-modifying transaction:

```text
1. Authenticate actor and tenant.
2. Verify actor may grant/revoke role within the exact scope.
3. PDP returns Permit + obligations:
     require_approval(approval_id)
     audit_role_change
4. PEP verifies valid approval before writing.
5. In the same transaction:
     modify role assignment,
     write immutable audit event,
     write outbox event.
6. Commit before returning success.
7. Worker forwards outbox to SIEM/audit store with retry and dedup.
```

If the in-transaction audit write fails, roll back the role change per design requirements. When the worker fails to forward records to downstream systems, monitor backlog/retries; never claim the SIEM received the event just because the outbox committed.

## 7. Securing Obligation Handlers

An obligation is not just a config string; when handlers run, they impact data and security. Common mistakes:

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Checking only `effect=Permit` | Returns raw data despite masking policy | Enforce all obligations before releasing data |
| Placing handler in browser | API already exposed data before masking | Execute at trusted PEP/services |
| Ignoring unknown obligations | Old client bypasses new rules | Schema/versioning + fail closed |
| Running scripts/SQL straight from policy | Injection or arbitrary code execution | Pre-registered handlers, typed and allowlisted parameters |
| Using client-sent tenant/subject | Executes obligation in wrong scope | Derive tenant and identity from verified sources |
| Caching `Permit` without obligations | Cache hit skips masking/auditing | Cache full decision/obligations and run per request |
| Writing audit only after file is served | Can fail and exposed data cannot be recalled | Define durability checkpoint before release |
| Out-of-transaction obligations without retry | Lost audit evidence on process crash | Transaction/outbox or durable workflow |
| Wrong obligation combining | Drops stricter rule | Check conflicts, merge per corresponding restrictive rule |
| Accepting stale ABAC attributes | Expired MFA or changed resource state | Fresh facts, revisions, TOCTOU guards |

### 7.1. Tenant Isolation and Object-Level Scoping

If tenant `t_red` requires one watermark and `t_blue` requires different masking, a policy response from `t_red` must never process `t_blue`'s report. Cache keys and obligation responses must bind tenant, action, resource, policy revision, and decision-affecting attributes.

When handlers write audits, create artifacts, or send notifications, they must also carry the **tenant from trusted context** so data is never stored or exported into another tenant's store. A `Permit` for `report:r_17` does not imply access to every report of that type.

### 7.2. Permissions to Modify Obligations

Tenant policies may add masking, watermarking, or auditing, but must not delete mandatory platform obligations. Permissions to edit the `policy language`, register handlers, and configure audit routing must be separately authorized. Sensitive changes require review, testing, and auditing of who changed which policy, which version, and when it took effect.

## 8. Versioning, Caching, and Observability

Policy revision `v7` might return `Permit + mask_fields(email)`, while `v8` returns `Permit + mask_fields(email, national_id)`. If a cache stores only `allow=true`, a post-rollout cache hit skips the new masking.

When caching decisions:

1. Bind the decision to tenant, principal, action, resource, context, and **relevant revisions**.
2. Store **all applicable obligations** or guarantee they are accurately recomputed per request.
3. Respect expiration of MFA, clearance, resource status, and ABAC conditions.
4. Invalidate/bump version keys after policy or role-assignment changes, accounting for propagation lag.
5. Never cache side effects: writing an audit in an earlier request **does not** fulfill a mandatory audit for a subsequent request.

Including `policyRevision` in the key alone does not guarantee freshness if the service reads revisions from a stale replica. For sensitive actions, use a sufficiently consistent version source or evaluate directly when unsure.

### 8.1. Auditing a Decision with Obligations

An audit record should suffice to answer **which decision was made** and **which obligations actually ran**:

```json
{
  "request_id": "req_912",
  "decision_id": "dec_7ca",
  "tenant_id": "t_acme",
  "actor_id": "u_42",
  "action": "report:export",
  "resource_ref": "report:r_17",
  "policy_revision": "v7",
  "effect": "Permit",
  "obligation_results": [
    { "id": "o_mfa", "status": "fulfilled" },
    { "id": "o_mask", "status": "fulfilled" },
    { "id": "o_watermark", "status": "fulfilled" },
    { "id": "o_audit", "status": "fulfilled" }
  ],
  "enforcement_outcome": "export_prepared"
}
```

Never log raw tokens, passwords, MFA secrets, raw personal data, or full report contents. Recording identifiers, versions, reason codes, and fulfillment statuses is sufficient for most investigations. Audit logs must also restrict read access by tenant and auditor role.

### 8.2. Useful Monitoring Metrics

- `authz_obligation_total` by kind, effect, and policy version.
- `authz_obligation_failure_total` by cause: unsupported, timeout, conflict, dependency unavailable.
- `authz_obligation_duration_ms` (p95/p99) to spot slow handlers.
- `authz_decision_permit_but_blocked_total` when PDP returns Permit yet obligations fail.
- `authz_policy_version_mismatch_total` when PDP/PEP schemas or versions diverge.
- `authz_audit_outbox_backlog` and count of unreleased export jobs waiting on obligations.

If `Permit` rates rise while masking success rates drop, treat it as a security signal, not merely a feature bug.

## 9. Obligation Test Matrix

Tests must inspect **effective permissions and actual returned data**, in addition to fields returned by the PDP:

| Scenario | Expected Decision | Verification |
| --- | --- | --- |
| Valid analyst exports restricted report | Permit with mask, watermark, audit | File contains no raw values in masked fields; watermark and audit present |
| User lacks sufficiently fresh MFA | Not executed before step-up | Endpoint returns no file and creates no completed export |
| PDP returns Permit with unsupported kind | Do not execute | Appropriate error returned; schema/policy alert emitted |
| Two Permits require different masking | Permit with valid combined mask set | All required fields are masked |
| Two conflicting obligations | Do not execute | Conflict reason code logged; no unprotected file created |
| Watermark handler fails | Do not release artifact | No raw file returned |
| Audit store fails before release | Do not release if audit mandatory | Do not falsely mark export succeeded |
| Same decision cached across two requests | Decision may hit, but obligations run every time | Two audit events recorded if policy requires per-request |
| Role revoked or classification changed | Re-evaluated on fresh facts | Old `Permit`/obligations do not leak data |
| User swaps resource ID to another tenant's report | Deny or conceal resource existence | Does not look up data or run obligations in target tenant |
| PEP receives obligations from new policy revision | Compatibility checked | Obligations never dropped due to version mismatch |
| Export workflow runs via async worker | Released only after obligations succeed | `READY` job cannot hold unmasked artifact |

### 9.1. Testing Security Invariants

Some security invariants:

1. **No bypass:** an action with mandatory obligations cannot complete if a handler fails or is absent.
2. **Tenant isolation:** obligations never read/write another tenant's data without explicit grants.
3. **No leak before transform:** unmasked or unfiltered data never crosses the trust boundary.
4. **No stale obligation:** when a new policy requires masking another field, cached old decisions do not drop that obligation beyond consistency guarantees.
5. **Deny remains deny:** failure of a `Deny`-bound obligation never permits the action.
6. **Deterministic combination:** same policy snapshot and inputs yield the same decision and obligation set regardless of undefined ordering.
7. **Durable evidence:** operations requiring in-transaction audits never commit violating state without the matching record.

Pseudo-test example:

```ts
test("never return data if mandatory masking fails", async () => {
  pdp.evaluate.mockResolvedValue({
    effect: "Permit",
    policyRevision: "v7",
    decisionId: "dec_1",
    obligations: [
      { kind: "mask_fields", fields: ["national_id"] }
    ]
  });
  maskingService.failNext(new Error("MASK_HANDLER_DOWN"));

  await expect(exportReport(actor, "r_17")).rejects.toThrow();
  expect(httpResponse.wasSent()).toBe(false);
});

test("cache hit must still enforce audit on every request", async () => {
  await api.exportReport(actor, "r_17");
  await api.exportReport(actor, "r_17");
  expect(auditStore.countByType("report.export_attempted")).toBe(2);
});
```

These tests illustrate how to express intent; real integration tests should inspect HTTP responses, file read permissions, masked/watermarked contents, and durable audit records, including under concurrent requests or worker failures.

## 10. Scenario Exercise

A SaaS platform has tenants `t_red` and `t_blue`. User `u_9` belongs to `t_red`, holds the `report_analyst` role, and wants to export report `report_A` of their own tenant. Platform policy mandates masking `national_id`, `t_red` policy mandates watermarking, and ABAC policy requires MFA within the last 10 minutes. The API is designed to generate the file before sending it to the user.

Analyze:

1. The user has valid MFA, and the PDP returns `Permit` with three obligations; in what order should they run?
2. The masking handler fails, yet the raw file was already generated; may the API return that file?
3. Another request swaps `reportId` to point to `report_B` in `t_blue`; can the decision from `report_A` be reused?
4. A new policy deployment adds `mask_fields(personal_email)`, but an older API instance does not recognize this obligation; what must happen?
5. The system caches the `Permit` decision; on a second request hitting the cache, must an audit still be written?

**Reference answers:** (1) Server authenticates and resolves tenant, checks grant/role/context, PDP decides, PEP validates handlers and MFA, reads scoped data, masks, watermarks, persists mandatory audit, and only then releases the file; (2) **no**, never return the raw file—clean up the temporary file and return an error; (3) **no**, resource and tenant differ so independent authentication/authorization is needed, blocking cross-tenant access; (4) never skip the obligation—fail closed or roll out compatible PEPs first; (5) yes, if policy mandates auditing **every export**, each request must produce separate evidence, and caches may only reuse valid decisions.

## 11. Key Takeaways

Obligations are a **mandatory part of enforcing an authorization decision**, especially when `Permit` is accompanied by masking, watermarking, MFA, approval, or auditing. A policy language must explicitly represent obligation types, parameters, applicability conditions, execution stages, and conflict handling. The PDP issues the decision; the server-side PEP must validate and fully execute all obligations before allowing actions or data across the security boundary. When a mandatory obligation cannot be fulfilled, block the operation per policy, preserve tenant boundaries, and record appropriate evidence. Obligations must be evaluated alongside RBAC, ABAC, ACLs, policy revisions, and live tests to avoid granting access that policy never permitted.
