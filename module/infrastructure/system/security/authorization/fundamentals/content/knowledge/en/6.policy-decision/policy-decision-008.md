# Decision Obligations: Mandatory Obligations Accompanying an Authorization Decision

An employee is allowed to view an HR report, yet may only view **name and department**, not **salary**. The system checks and returns `ALLOW` for the `report.read` action. If the API sends the raw JSON directly, salary data is still leaked even though the authorization decision was correct regarding "allowed to view the report".

This problem is solved using **decision obligations**: alongside an allow or deny decision, a policy can require the enforcement component to fulfill **mandatory obligations**. In the example above, the result can be `PERMIT` **accompanied by obligations to omit the salary field before returning data** and **record an access event**. If a mandatory obligation cannot be fulfilled, the system must not proceed as if full access had been granted.

This lesson fits the authorization model: **authentication** verifies who the caller is; **policy decision** examines subject, action, resource, and context to determine permission; **policy enforcement** enforces the decision along with obligations. A valid login or receiving a `PERMIT` outcome is insufficient if the workflow requires obligations the server has not fulfilled.

## 1. What Is a Decision Obligation?

Basic decision model:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

With obligations, the outcome carries additional control metadata:

```text
evaluatePolicy(subject, action, resource, context) ->
  {
    effect: PERMIT | DENY | INDETERMINATE,
    obligations: [...],
    policyVersion: "...",
    reasonCode: "..."
  }
```

- **Effect**: the effect of the decision. `PERMIT` means "may allow if all enforcement conditions are satisfied"; `DENY` means refuse. In some policy engines, internal outcomes also include `NotApplicable` and `Indeterminate`.
- **Obligation**: a **mandatory instruction to execute** bound to the corresponding decision effect. If a security obligation cannot be completed, the enforcement point must not let the request proceed.
- **Policy Decision Point (PDP)**: the component that evaluates policies and returns a decision along with obligations.
- **Policy Enforcement Point (PEP)**: the component at the API/server/gateway/worker that receives and **enforces** obligations, deciding whether to proceed with the action.

An obligation is not an "additional permission" of the subject. It is a responsibility that **the enforcement system** must complete when handling an evaluated request.

Example decision:

```json
{
  "effect": "PERMIT",
  "policyVersion": "payroll-access-v4",
  "obligations": [
    {
      "type": "omitFields",
      "fields": ["salary", "nationalId"]
    },
    {
      "type": "audit",
      "event": "PAYROLL_REPORT_READ"
    }
  ]
}
```

Field names and JSON structure are solely an **illustrative contract** between PDP and PEP. Systems using OPA, Cedar, XACML, or a custom policy engine may represent and combine information differently. Do not assume every engine automatically generates or enforces obligations from a standard policy snippet.

### Obligations Can Also Accompany a DENY Decision

A policy may return `DENY` paired with an obligation to log a denied event for monitoring. That obligation **does not turn DENY into ALLOW**:

```json
{
  "effect": "DENY",
  "reasonCode": "CROSS_TENANT_REQUEST",
  "obligations": [
    {
      "type": "audit",
      "event": "ACCESS_DENIED"
    }
  ]
}
```

Depending on the protocol and policy engine, obligations attach to their respective `Permit` or `Deny` branch. The PEP must know which obligations apply to which branch; **never pick obligations from an unselected branch** to execute arbitrarily.

## 2. Distinguishing Obligations, Policy Conditions, and Advice

These three concepts are related yet carry distinct responsibilities:

| Concept | Role | Example | When Unmet |
| --- | --- | --- | --- |
| **Policy condition** | Condition the PDP evaluates to decide whether to grant permission | User belongs to the right tenant and has `document.read` | PDP returns DENY or cannot grant access |
| **Obligation** | Action the PEP **must** perform when handling a specific outcome | Strip salary field from response; write log before disclosing data | Do not proceed with the permitted operation if unmet |
| **Advice** | Optional suggestion for the PEP or UI | Display warning "Document contains internal data" | Not displaying the advice does not invalidate Permit |

Example: "must be a member of tenant A" is an **authorization condition**. "When reading a confidential document, audit logging is required" can be an **obligation**. "Should show a do-not-share reminder" can be **advice**.

**Do not encode mandatory security controls as advice.** If masking a sensitive field is required to prevent data leakage, never place it in a channel the PEP can ignore.

An obligation sometimes requires user participation, such as *step-up authentication* or obtaining approval before exporting data. Design the flow clearly: the PEP pauses the request, gathers new evidence, and **re-evaluates the policy**. Never send data first and ask the user to complete the extra step afterward.

## 3. Common Categories of Decision Obligations

| Obligation Category | Purpose | Example | Enforcement Point |
| --- | --- | --- | --- |
| **Audit** | Record significant access or mutations | Log actor, action, resource ID, decision, policy version | Before or in the same transaction as the protected side effect per contract |
| **Redact / mask** | Remove or mask sensitive data fields | Omit `salary`, return only last 4 digits of an identifier | Before serializing, streaming, caching, or exporting |
| **Watermark / label** | Mark issued data | Stamp "Confidential" and exporter identity on PDF | Before the file is released |
| **Data minimization** | Restrict the dataset returned | Only tenant A records, limit fields and date range | At query or response construction layer |
| **Usage restriction** | Constrain how a result may be used | File download URL valid for 5 minutes, usable only for exact audience | Where token/URL is issued and where verified on use |
| **Business recording** | Record business accountability | Save who approved, revision, and applied policy | Inside the record-updating transaction |
| **Notification** | Notify about critical events | Send notification after approval | Outbox/worker, with clear delivery semantics |
| **Extra assurance** | Require additional evidence or workflow | Recent MFA before export, additional approver | Halt operation and re-evaluate once conditions are met |

**Not every example has to be implemented as an obligation.** For instance, tenant boundaries should normally be a mandatory policy condition **and** enforced in queries. Rate limiting may fit better at the gateway; state-transition rules may live in business transactions. Design an obligation when the PDP needs to **command execution of a verifiable action**, with explicit failure semantics.

Some tasks such as sending email may happen asynchronously. Clarify **what the mandatory obligation actually is**: "persist the event into an outbox and commit successfully" differs from "the recipient definitely received the email". Do not mark an obligation complete merely because an email-send function was invoked without knowing its result.

## 4. PDP Returns Decision, PEP Must Complete Obligations

Flow allowing reading an HR report:

```mermaid
flowchart TD
    A["Request to read report R-17"] --> B["Authenticate and load membership/resource from server"]
    B --> C["PDP: evaluate subject + action + resource + context"]
    C --> D{"Final effect?"}
    D -- "DENY" --> E["Return no data; process DENY obligations if any"]
    D -- "INDETERMINATE / unknown" --> F["Do not execute; return appropriate error"]
    D -- "PERMIT" --> G["PEP verifies all PERMIT obligations are supported"]
    G --> H{"Sufficient data and execution capability?"}
    H -- "No" --> F
    H -- "Yes" --> I["Load/project data controllably, mask/omit fields"]
    I --> J["Execute and confirm mandatory audit obligation"]
    J --> K{"All succeeded?"}
    K -- "No" --> F
    K -- "Yes" --> L["Return permitted subset of data"]
```

Key point: **the PEP is where obligations are guaranteed to be executed**. If the policy returns `PERMIT` with `omitFields: ["salary"]` yet the API has not implemented this obligation type, the API must **not emit the raw response**.

The PEP must also protect access paths beyond the illustrative endpoint: GraphQL field resolvers, bulk APIs, PDF/CSV exports, file downloads, WebSockets, queue consumers, and background jobs. The same action/resource must be handled consistently so no channel bypasses obligations.

### Execution Order Matters for Security

A safe ordering is typically:

1. Verify identity, tenant, and trusted attribute sources.
2. Receive the final effect from the PDP.
3. On `PERMIT`, **check capability to fulfill all mandatory obligations** before performing irreversible side effects.
4. Construct the result within permitted scope, applying field filtering and derived data rules.
5. Complete required obligations before disclosing or committing data.
6. Only then return the response or record the operation as successful.

Do not start streaming sensitive bytes and only mask afterward or discover later that the audit system cannot write. For large files, you may need to generate and verify the export inside protected temporary storage before issuing a download URL or publishing the result.

For `DENY`, audit obligations can be executed **without reading or emitting prohibited contents**. If writing a Deny audit fails, the PEP must still never allow the action. Error response selection must reflect the API contract and operational policy, never turning an audit failure into access permission.

## 5. Obligations Must Respect Subject, Action, Resource, and Tenant

Suppose Lan holds the `viewer` role in tenant A and is permitted to view summary report R-17. The report includes `title`, `department`, and `salary`.

| Situation | PDP Outcome | Obligations to Enforce |
| --- | --- | --- |
| Lan views R-17 belonging to tenant A | PERMIT | Omit `salary`; audit the read |
| Mai with payroll permission views R-17 in tenant A | PERMIT | Full audit; policy may allow showing `salary` |
| Lan exports CSV of R-17 yet only has `report.read` | DENY | May audit the denied export attempt; do not generate CSV |
| Lan reads R-99 belonging to tenant B | DENY | Return no metadata or fields of R-99 |
| Lan views R-17 yet PEP does not support `omitFields` | Do not proceed with Permit | Return safe error; do not disclose `salary` |
| Mai views R-17 yet mandatory audit store is unavailable | Do not proceed with Permit | Stop releasing data, report appropriate error |
| Worker generates a PDF containing multiple reports | Depends per resource | Must preserve obligations for every report included in the PDF |

**Obligations do not replace object-level authorization.** If Lan lacks `report.read` on R-99, you cannot "show it and hide the salary field" to bypass tenant boundaries. First, there must be a valid decision for **the exact resource**.

This is especially vital in multi-tenant systems: obligation metadata may include `tenantId` or IDs; the PEP must bind them to resources and memberships loaded from the server, never trusting client-declared payloads or headers.

### Field-Level and Collection-Level Obligations

A multi-record response may carry differing obligations. For instance, report R-17 requires hiding `salary`, whereas report R-18 is allowed only for statistics and must not be exported in full. You cannot blindly apply the first record's obligation to the entire list.

Design options include:

- The PDP evaluates per resource; the PEP merges results and obligations within proper scope.
- The PDP evaluates the whole result set with a policy specialized for list/export.
- The query layer constrains tenant/ownership and data classification, and the export layer applies additional mandatory obligations.

Every option must guarantee **no record or field is released beyond permission**. Aggregations, search, logs, caches, and error messages can leak info even when the main response body is masked.

## 6. Obligations Contract Between PDP and PEP

An obligation is truly safe only when it has **clear name, parameters, scope, and failure semantics**. Example structure:

```json
{
  "effect": "PERMIT",
  "requestId": "req-784",
  "policyVersion": "reports-v7",
  "obligations": [
    {
      "type": "omitFields",
      "fields": ["salary", "nationalId"],
      "appliesTo": "report:R-17"
    },
    {
      "type": "audit",
      "event": "REPORT_READ",
      "appliesTo": "report:R-17"
    }
  ]
}
```

The PEP should verify:

| Factor | Verification Question |
| --- | --- |
| **Source and integrity** | Did the decision come from a trusted PDP over an appropriately protected channel? |
| **Exact request match** | Was the decision computed for the subject, action, resource, tenant, and required version of the current request? |
| **Obligation type** | Does the PEP have an explicit handler for each mandatory `type`? |
| **Parameters** | Are field names, event formats, resource IDs, and applicability scopes valid? |
| **Ordering and dependencies** | Which obligations must complete before reading, returning data, or committing? |
| **Failure handling** | If masking/auditing/outbox fails, does the system halt the protected action? |
| **Idempotency** | Do retries avoid duplicating side effects or approval records? |
| **Contract versioning** | Could a newer PDP return an obligation that an older PEP does not yet understand? |

An unknown `type`, unsupported field name, or malformed parameter **must never be silently ignored** when effect is `PERMIT`. If completion of all mandatory obligations cannot be confirmed, do not allow the output out.

**Never turn obligation content into arbitrary executable code**, unchecked SQL queries, or URLs sending data to third parties. Support only a defined set of operations and validate inputs at the PDP–PEP boundary.

### When Policies Change

PDP and PEP must agree on versions, especially in systems with independently deployed services. If a new policy adds `watermark` for `restricted` reports while an older worker does not understand it, the older worker must refuse to issue the PDF instead of continuing under the old contract.

Consider when decisions are computed: membership, sensitivity, owner, and resource state can change between evaluation and execution. Critical operations need consistency solutions such as **version checks, transactions, or re-evaluating permissions at enforcement time**.

## 7. TypeScript Example: Policy Returns Permit with Obligations, PEP Enforces

This example uses a multi-tenant payroll reporting system. Regular viewers can view titles and staff names, while payroll staff can also view salaries and national IDs. **Both groups must be audited**.

This is a simplified implementation example to learn separating **decision (PDP)** from **enforcement (PEP)**. All `subject`, `report`, and membership states must be fetched on the backend after authentication; TypeScript types do not replace runtime validation.

```ts
type Action = "payroll_report.read" | "payroll_report.export";
type Role = "viewer" | "payroll";
type Effect = "PERMIT" | "DENY";

type Subject = {
  id: string;
  tenantId: string;
  role: Role;
  membershipActive: boolean;
};

type PayrollReport = {
  id: string;
  tenantId: string;
  title: string;
  staffName: string;
  salary: number;
  nationalId: string;
};

type Obligation =
  | { type: "audit"; event: "READ_GRANTED" | "READ_DENIED" }
  | { type: "omitFields"; fields: readonly ("salary" | "nationalId")[] };

type Decision = {
  effect: Effect;
  reason: string;
  obligations: readonly Obligation[];
};

function deny(reason: string): Decision {
  return {
    effect: "DENY",
    reason,
    obligations: [{ type: "audit", event: "READ_DENIED" }],
  };
}

function evaluatePolicy(
  subject: Subject | null,
  action: Action,
  report: PayrollReport | null,
): Decision {
  if (!subject || !subject.membershipActive) return deny("NO_MEMBERSHIP");
  if (!report) return deny("RESOURCE_NOT_AVAILABLE");
  if (subject.tenantId !== report.tenantId) return deny("TENANT_MISMATCH");
  if (action !== "payroll_report.read") return deny("ACTION_NOT_GRANTED");

  const obligations: Obligation[] = [];

  if (subject.role === "viewer") {
    obligations.push({
      type: "omitFields",
      fields: ["salary", "nationalId"],
    });
  } else if (subject.role !== "payroll") {
    return deny("ROLE_NOT_GRANTED");
  }

  // Complete field-hiding step before recording the data-release event.
  obligations.push({ type: "audit", event: "READ_GRANTED" });
  return { effect: "PERMIT", reason: "POLICY_MATCHED", obligations };
}

type AuditWriter = {
  write: (data: {
    actorId: string;
    action: Action;
    resourceId: string;
    event: "READ_GRANTED" | "READ_DENIED";
    reason: string;
  }) => Promise<void>;
};

type ApiResponse = {
  status: number;
  body: object;
};

async function enforceRead(
  subject: Subject,
  action: Action,
  report: PayrollReport,
  decision: Decision,
  audit: AuditWriter,
): Promise<ApiResponse> {
  // On DENY, do not retrieve/return data. Only write appropriate audit.
  if (decision.effect === "DENY") {
    for (const obligation of decision.obligations) {
      if (obligation.type !== "audit") {
        throw new Error("UNSUPPORTED_DENY_OBLIGATION");
      }
      await audit.write({
        actorId: subject.id,
        action,
        resourceId: report.id,
        event: obligation.event,
        reason: decision.reason,
      });
    }
    return { status: 403, body: { error: "Forbidden" } };
  }

  // Copy into a response-only object; do not mutate source data.
  const response: Partial<PayrollReport> = {
    id: report.id,
    tenantId: report.tenantId,
    title: report.title,
    staffName: report.staffName,
    salary: report.salary,
    nationalId: report.nationalId,
  };

  // Do not send response until all mandatory obligations are enforced.
  let audited = false;
  for (const obligation of decision.obligations) {
    switch (obligation.type) {
      case "omitFields":
        for (const field of obligation.fields) {
          if (field === "salary") delete response.salary;
          else if (field === "nationalId") delete response.nationalId;
          else throw new Error("UNKNOWN_SENSITIVE_FIELD");
        }
        break;
      case "audit":
        await audit.write({
          actorId: subject.id,
          action,
          resourceId: report.id,
          event: obligation.event,
          reason: decision.reason,
        });
        audited = true;
        break;
      default: {
        // Runtime guard if PDP sends an obligation type outside schema.
        const unsupported: never = obligation;
        throw new Error("UNSUPPORTED_OBLIGATION: " + String(unsupported));
      }
    }
  }

  // Illustrate mandatory audit requirement under this policy.
  if (!audited) throw new Error("MANDATORY_AUDIT_MISSING");

  return { status: 200, body: response };
}
```

Endpoint usage:

```ts
async function getPayrollReport(request: Request): Promise<ApiResponse> {
  const user = await authenticate(request); // Invalid -> 401
  const subject = await loadVerifiedMembership(user.id, request.params.tenantId);
  if (!subject) return { status: 403, body: { error: "Forbidden" } };

  const report = await db.payrollReports.findOne({
    id: request.params.reportId,
    tenantId: subject.tenantId,
  });
  if (!report) return { status: 404, body: { error: "Not found" } };

  const action: Action = "payroll_report.read";
  const decision = evaluatePolicy(subject, action, report);

  try {
    return await enforceRead(subject, action, report, decision, auditWriter);
  } catch (error) {
    // Do not release report if mandatory audit/redaction fails.
    await recordOperationalFailureSafely(error);
    return { status: 503, body: { error: "Temporarily unavailable" } };
  }
}
```

These snippets are **contract examples**, not standalone runnable programs: `authenticate`, `loadVerifiedMembership`, `db`, `auditWriter`, and `recordOperationalFailureSafely` represent application infrastructure.

In production, ensure the PEP validates **the entire decision structure received over the network at runtime**, supported handlers, origin provenance, and request matching. This illustration uses a controlled role set and schema so it omits those parts. In particular, **when the PDP returns an unknown obligation type, never fall back to "skip and return 200"**.

For sensitive data, a safer pattern is usually building the response strictly from an **allowlist of permitted fields** or pushing permission filters into the query, rather than loading everything and deleting fields; the example intentionally uses `omitFields` to highlight the obligation. Avoid exposing the raw original through caches, tracing, logs, or error messages before filtering.

## 8. Obligations on Write Operations: Transactions, Outbox, and Idempotency

When an obligation is "write an audit record together with the approve decision", the action and obligation must remain consistent. A dangerous flow:

```text
1. Policy returns PERMIT + audit obligation.
2. Server transitions invoice to approved and commits.
3. Audit write fails.
4. Server returns error, yet the invoice is already approved without an audit.
```

If "complete audit" is a mandatory condition to perform approval, that outcome violated the contract. When data and audit live in the same database, **one transaction** can write state and audit atomically:

```text
BEGIN TRANSACTION
  read and lock relevant invoice/version
  verify or re-evaluate permissions in a consistent context
  verify all mandatory obligations
  conditionally update invoice per expected version/state
  insert audit and outbox records in the same transaction
COMMIT
```

If audit or outbox fails to write, roll back. When an obligation sends notifications through an external service outside the database, store the **event to send** in a transactional outbox and let a worker deliver after commit; clearly specify whether the obligation is considered fulfilled upon **durable enqueue commit** or **confirmed delivery**. Those two choices provide different guarantees.

Retry situations require **idempotency**: if the client resends the same request, the system must never approve twice, create duplicate exports, or emit duplicate payment jobs. Idempotency keys should bind to actor, tenant, action, resource, and business parameters. Audits may log retry attempts, while primary side effects occur strictly per contract.

In distributed transactions, you cannot assume obligations across separate services commit atomically. Use explicit state models, compensating mechanisms, or keep resources in a **pending** state until required conditions complete. Choose the design based on risk and system requirements.

## 9. When Multiple Policies and Obligations Exist

A system may evaluate multiple policies at once:

- RBAC: `manager` gets `invoice.read`.
- ABAC: document labeled `confidential` must be watermarked.
- Tenant policy: every financial data read must be audited.
- Object-level: user may view only invoices belonging to assigned projects.

If the combined decision is `PERMIT`, the PEP must receive **all effective mandatory obligations** per the policy engine's combining rules. A common mistake is taking obligations from only "the first allowing policy", dropping audit or watermark obligations from another policy.

Example:

```text
Policy A: PERMIT invoice.read + audit obligation
Policy B: PERMIT invoice.read + watermark obligation
Policy C: DENY when different tenant

Same tenant, assigned   -> PERMIT + audit + watermark
Different tenant        -> DENY (no data read)
```

This is strictly an **intentionally designed combining model**. Actual behavior depends on the combining algorithm (e.g., deny-overrides) and policy engine semantics. Verify clearly which obligations are retained when multiple policies return Permit or Deny. Never concatenate all obligations indiscriminately regardless of whether a policy applied.

If two obligations conflict—for example, one policy requires `omitFields: ["salary"]` while another requires "return full salary"—the PEP should not pick the more permissive option. Resolve the conflict at the policy layer or refuse execution until an unambiguous decision exists.

### Consistency Across Services

In distributed architectures, the PDP may live in a central service while PEPs sit in APIs and workers. When contracts evolve, specify clearly:

1. Policy version and obligations schema.
2. Which service is responsible for enforcing each obligation.
3. How obligation completion is verified when requests cross multiple hops.
4. How older PEPs behave when they do not yet recognize a new obligation.
5. Behavior when an asynchronous processing step fails or permissions are revoked.

Never pass a sensitive obligation "implicitly" across services without a contract or verification mechanism. For example, when delegating PDF generation with a watermark to a worker, **the worker must verify the obligation and apply the watermark before issuing a download URL**, rather than trusting that an upstream gateway already did something.

## 10. Testing Obligations and Common Mistakes

Unit tests for the PDP function verify the returned decision and obligations, yet **do not prove the PEP actually enforces them**. Run integration tests through real endpoints and data paths.

| Test Case | Expectation |
| --- | --- |
| Tenant A Viewer reads report R-17 in A | Permit, and response omits `salary`, `nationalId`; audit succeeds |
| Tenant A Payroll reads R-17 in A | Permit per policy; audit succeeds; permitted fields appear |
| Viewer A reads R-18 in tenant B | Deny; no out-of-scope resource, field, or metadata leaked |
| PDP returns Permit with unknown obligation | PEP releases no data; safe error reported |
| PDP returns Permit with `omitFields`, yet field/schema cannot be processed | Do not release raw original data |
| Mandatory audit store unavailable | Do not return success; leak no data |
| PDP returns Deny with audit, audit fails | Still do not execute the denied action |
| CSV/PDF export or WebSocket from same source | Preserves appropriate mask, watermark, and audit obligations |
| List query containing records with differing obligations | Each record handled in proper scope; obligations never misapplied |
| Cache or CDN present | Never serve high-privilege payload to low-privilege subject |
| Write data with audit in transaction | Business state does not commit if mandatory audit obligation fails |
| Concurrent requests or retries | Obligations never skipped, no duplicate business side effects |
| Membership or classification changes between check and commit | Version check/re-evaluation per defined consistency rules |
| PEP receives decision from untrusted source or mismatched request | Do not execute Permit |

### Audit Trail

When recording authorization decisions, include sufficient metadata for investigation:

```json
{
  "actorId": "user-42",
  "tenantId": "tenant-A",
  "action": "payroll_report.read",
  "resourceId": "R-17",
  "effect": "PERMIT",
  "obligationsRequired": ["omitFields", "audit"],
  "obligationsCompleted": ["omitFields", "audit"],
  "policyVersion": "payroll-access-v4",
  "correlationId": "req-784"
}
```

Never log access tokens, salary figures, full national IDs, or confidential document contents. The `obligationsCompleted` field must be populated only when there is verified evidence of actual completion; never copy `obligationsRequired` by default.

Monitor indicators such as: count of `PERMIT` decisions blocked due to unsupported obligations, audit failure rates, watermark failures, exports missing required restrictions, and PDP–PEP version mismatches. These alerts catch integration flaws before they become data leaks.

## 11. Scenario Exercise

A contract management application has this policy:

1. `viewer` has `contract.read` on shared contracts belonging to their tenant.
2. When reading a `confidential` contract, **personal identifiers must be masked** and **audited**.
3. When exporting a PDF of a `confidential` contract, a user with `contract.export` must receive a **PDF watermarked with the exporter's identity** and the system must **write an audit**.
4. Contracts from another tenant are always Denied, even if the caller has read or export scopes.
5. If watermarking or mandatory auditing fails, the file must not be released.

Determine the effect, obligations, and enforcement outcome:

| Scenario | Appropriate Decision |
| --- | --- |
| Mai is viewer in A reading confidential C-10 of A, with object permission | **PERMIT** + mask personal identifiers + audit; return masked version only |
| Mai reads confidential C-20 of B | **DENY**; return no prohibited content or metadata |
| Hung has `contract.export` in A, exports C-10 | **PERMIT** + watermark + audit, if all other policy conditions are valid |
| PDF worker does not understand `watermark` obligation | **Do not release PDF**; obligation execution failure |
| Watermark succeeds yet mandatory audit fails before issuing URL | **Do not issue download URL**; do not treat export as completed |
| Hung has only `contract.read` yet calls export | **DENY**; cannot substitute with "export then mask" |

**Advanced question:** If an API bundles three contracts into one ZIP file—one carrying a watermark obligation, one permitted only for on-screen reading, and one belonging to another tenant—can one shared `PERMIT` decision be used to export the whole ZIP?

**Hint:** You cannot allow exporting the entire bundle with a single unscoped Permit. Evaluate `contract.export` for **each individual contract**, comply with obligations applicable to each item, and clearly define whether the policy denies the entire bundle or exports only the permitted subset. The out-of-tenant item and the read-only item must not be exported; filenames inside the ZIP must not leak prohibited data either.

## Key Takeaway

**Decision obligations** are **mandatory** actions the PEP must execute when enforcing a policy outcome. They complement `PERMIT/DENY` decisions with enforcement requirements such as auditing, masking, watermarking, data restriction, or business recording. To prevent undermining authorization controls, establish an explicit PDP–PEP contract, **allow access only once all effective obligations are fulfilled**, handle failures safely without granting access, and test every data path from APIs to exports, caches, jobs, and transactions.
