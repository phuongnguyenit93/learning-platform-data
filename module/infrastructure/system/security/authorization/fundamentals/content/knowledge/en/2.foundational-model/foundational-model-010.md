# Obligation in Authorization Models

When building an **authorization** system, answering simply “allowed” or “denied” is sometimes not enough. A system may allow an employee to read a customer record **on the condition that national ID numbers are masked when returning the data** and **the access event is recorded in the audit log**. These two actions accompanying the decision are called **obligations**: *mandatory duties that the enforcement component must fulfill for the authorization decision to take effect properly*.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, we use the **subject – action – resource – context** model to decide who may do what on which resource under which context, while distinguishing **authentication** (verifying identity) from **authorization** (deciding access). Obligations add an important question to the request lifecycle: **“If the policy yields this decision, what else must the system compulsorily do when enforcing it?”**

This lesson belongs to the **Foundational Model** chapter and focuses on the concept, responsibility boundaries, and implementation of obligations in APIs, services, and multi-tenant systems. Examples use a document management application, though the same principles apply to financial records, HR data, admin systems, and internal services.

## 1. Learning Objectives

After this lesson, you can:

- Explain obligations and distinguish them from **Permit/Deny decisions**, policy conditions, advice, and ordinary business workflows.
- Describe the roles of the **Policy Decision Point (PDP)** and **Policy Enforcement Point (PEP)** when obligations are returned alongside a decision.
- Define **when**, **who executes**, **inputs**, **expected outcome**, and **failure handling** for each obligation.
- Design common obligations such as audit writing, field masking, watermarking, limiting access lifetimes, and confirming step-up security conditions.
- Implement obligations server-side following **fail closed**, tenant control, consistency, auditability, and error-case testing.

## 2. What Is an Obligation?

An authorization decision is typically based on four elements:

| Element | Question | Example |
| --- | --- | --- |
| **Subject** | Who is requesting? | User `u-17`, belongs to tenant `t-A` |
| **Action** | What do they want to do? | `document:read` |
| **Resource** | Which object is targeted? | Record `doc-42` |
| **Context** | Which facts affect access? | Role `auditor`, label `confidential`, organization policy |

After evaluation, the policy system may return a decision such as:

```json
{
  "effect": "PERMIT",
  "obligations": [
    {
      "id": "mask_fields",
      "phase": "before_response",
      "fields": ["nationalId", "personalPhone"]
    },
    {
      "id": "write_audit",
      "phase": "before_response",
      "eventType": "sensitive_document_read"
    }
  ]
}
```

Meaning of this response:

1. Under the policy, the subject **may be allowed** to read the document.
2. Before data reaches the client, **the PEP must execute the applicable obligations**: mask fields and write an audit log with the committed guarantees.
3. If a mandatory obligation cannot be executed safely, **the PEP must not return sensitive data as if all conditions had been met**.

Some policy languages, such as the obligation model in XACML, attach obligations to a specific effective outcome, typically `Permit` or `Deny`. Exact syntax varies across products; this lesson explains the general principles without assuming every policy engine supports the same result types.

**Core point:** `PERMIT` with obligations does not mean the client is entitled to receive all raw data immediately. The decision is an input for controlled server execution; the observable outcome must satisfy **both access rights and mandatory obligations**.

### Obligations Do Not “Run Automatically” Inside the PDP

In a separation-of-responsibilities architecture:

- **PDP (Policy Decision Point)** evaluates policies and returns `PERMIT` or `DENY`, optionally accompanied by obligations and supplementary information.
- **PEP (Policy Enforcement Point)** resides at the API, service, gateway, or an appropriate enforcement layer; it blocks or allows the operation and **executes the relevant obligations**.
- **PIP (Policy Information Point)** may supply attributes for evaluation: membership, tenant role, classification label, owner, timestamp, etc., depending on the architecture.
- **Policy Administration Point** or policy governance workflow is responsible for defining, reviewing, versioning, and deploying policies.

If the PDP returns a `mask_fields` requirement but the PEP only checks `effect === "PERMIT"` and returns the raw record, the system has enforced **the wrong decision in practice**, even though the initial evaluation was correct.

## 3. Distinguishing Obligations, Policy Conditions, and Advice

These three concepts all relate to policy, yet serve different roles:

| Concept | Role | Example | If Unmet |
| --- | --- | --- | --- |
| **Policy condition** | Evaluated **to reach a decision** | User must be an active member of the tenant and hold `document:read` | Deny if a mandatory condition is false/unverifiable |
| **Obligation** | Work **required to accompany decision enforcement** | Before returning the record, mask `nationalId` and write audit | Do not complete the operation in violation of policy |
| **Advice** | Guidance that is not mandatory under the policy contract | Suggest displaying a “Confidential data” banner | Ignoring advice does not invalidate the decision |
| **Business workflow** | Work belonging to the requested action itself | Send a notification email after a user creates a share request | Follows business rules; becomes an obligation only if specified by policy |

For example: the rule `“Only auditors may read confidential records”` is a **condition** for allowing access. The rule `“When allowing an auditor to read a confidential record, identity data must be masked before returning”` contains an **obligation**. The hint `“Show a compliance reminder in the UI”` can be **advice**, if displaying it is optional.

Do not equate an obligation with a UI prompt. If a duty has security or compliance significance, **the server must own enforcement capability or have reliable verification of completion**. A user-controlled client is not the right place to enforce masking of sensitive data already sent intact over the network.

### Which Decision Does an Obligation Attach To?

An obligation must specify whether it applies on `PERMIT`, `DENY`, or another outcome:

- On `PERMIT`: mask fields, log an allow event, watermark an export, bound the lifetime of an issued token.
- On `DENY`: log a denied access event, create an investigation trail, or increment monitoring metrics; doing so **does not turn Deny into Permit**.
- When the PDP cannot reach a reliable decision, e.g., missing attributes or evaluation failure: handle according to **fail closed** design and error-logging rules, never assuming that receiving no obligations allows bypassing authorization.

In some systems, logging on the deny path is designed as an independent audit mechanism rather than an explicit obligation. Both approaches are valid as long as the enforcement contract is clear and no critical event is missed.

## 4. How Do Obligations Flow Through the Request Lifecycle?

```mermaid
flowchart TD
    A["Client sends request"] --> B["Authentication: verify subject"]
    B --> C["Build trusted context: action, tenant, resource"]
    C --> D["PEP asks PDP to evaluate policy"]
    D --> E{"Decision outcome?"}
    E -- "DENY" --> F["Block operation, enforce mandatory audit if applicable"]
    F --> G["Return appropriate error, do not leak data"]
    E -- "PERMIT" --> H{"Understand and can execute all mandatory obligations?"}
    H -- "No" --> X["Fail closed, do not return sensitive data"]
    H -- "Yes" --> I["Execute pre-operation obligations if any"]
    I --> J["Retrieve/operate within permitted scope"]
    J --> K["Execute pre-response obligations: mask, audit..."]
    K --> L{"Mandatory duties fulfilled?"}
    L -- "No" --> X
    L -- "Yes" --> M["Return protected response"]
```

The diagram shows a conceptual flow. In practice, some authorization constraints must be applied **directly in the query** before loading resources, and some obligations may need to execute inside the same transaction as a write operation. PEP placement must fit the nature of the resource: API response, database write, exported file, emitted message, or background service decision.

### Four Questions to Define for Every Obligation

**1. What to do?** Each obligation needs a specific identifier and structured parameters: `mask_fields(fields=["nationalId"])`, `write_audit(eventType="document_read")`. Never use a vague string like `"secure_response"` that each service interprets differently.

**2. When?** Before reading data, before updating, before sending the response, during file generation, inside the transaction, or after durable persistence confirmation? Timing determines correctness. A field-masking obligation is meaningful only if it runs **before data leaves the server**.

**3. Who executes and who confirms?** Does the PEP mask data itself or delegate to a controlled component? How are failures detected? Completion can be claimed only when the responsible party has **confirmed fulfillment** under the contract.

**4. What happens on failure?** Can it retry? Should the system roll back, return an error, cancel a message, emit an alert, or withhold token issuance? For mandatory obligations, policy must specify failure behavior; never silently ignore.

## 5. Common Types of Obligations

| Obligation | Enforcement Point | Security Requirement |
| --- | --- | --- |
| **Mandatory audit logging** | During decision handling or before completing the operation | Log actor, action, tenant, resource, outcome, timestamp; avoid tokens/secrets |
| **Field masking/redaction** | Before serializing and returning the response | Remove or transform sensitive fields **server-side**, including lists, exports, and files |
| **Document watermarking** | Inside the PDF/image/download generation pipeline | Apply to the actual distributed artifact; verify watermarked output |
| **Scope/TTL restriction on granted credentials** | Before issuing tokens, download URLs, or restricted sessions | Issue exact scope and maximum lifetime; never trust client-chosen parameters |
| **Data-handling constraints** | During processing or data emission | E.g., emit only public fields, do not push to out-of-scope queues |
| **Ensuring step-up authentication before sensitive actions** | Before completing the action | Valid MFA/step-up evidence required; if missing, prompt and block execution |
| **Recording denial reasons** | `DENY` path and security auditing | Store controlled internal reasons without exposing sensitive details to clients |

**Note on MFA/step-up:** systems may express stronger session-assurance requirements as a policy condition, a dedicated “challenge” decision, or an obligation verified before granting execution. Regardless of representation, a `PERMIT` must never let a sensitive action execute **before** step-up evidence becomes valid.

### Do Not Use Obligations to Fix a Wrong Decision

Obligations do not replace core checks:

- Verifying that a user belongs to tenant `t-A` is an authorization condition; you cannot allow everything and ask the frontend to “remember to filter by tenant”.
- Permission to update the target document is an object-level authorization condition; you cannot permit editing all documents and merely write an audit log.
- A `mask_fields` obligation **does not make an API safe** if it returns an entire list of resources the user is not allowed to know exist. First restrict **which resources and records are accessible**.

Separate the two responsibilities: **decide which objects may be accessed**, then **enforce mandatory obligations when delivering or processing allowed objects**.

## 6. Designing an Obligation Contract

Each obligation should have a versioned technical contract containing at least:

| Field | Purpose | Example |
| --- | --- | --- |
| `id` | Consistent identifier registered at the PEP | `mask_fields` |
| `version` | Enables controlled format evolution | `1` |
| `applicableEffect` | Effect to which the obligation attaches | `PERMIT` |
| `phase` | Deadline by which it must complete | `before_response` |
| `parameters` | Structured, validated inputs | `fields: ["nationalId"]` |
| `executor` | Responsible component | API service / renderer / audit adapter |
| `failurePolicy` | Failure handling behavior | `fail_closed` |
| `evidence` | Appropriate proof of completion | Audit receipt, redacted document |

Real APIs do not have to use all these exact fields; they describe a **testable contract**. When a policy engine receives configuration from out-of-process, the PEP must validate the schema, version, supported obligation allowlist, parameter types/values, and tenant boundaries. Field names to mask must never be interpreted as SQL fragments, JavaScript code, or arbitrary file paths.

If the PDP returns `PERMIT` with an obligation the PEP does not understand or cannot fulfill, **never skip the obligation and return the data**. Depending on the contract, the system may convert it into an internal authorization error, return a service error, or abort the task. External HTTP error responses should avoid leaking policy internals.

### Execution Phases

Obligations can be grouped into phases:

1. **Before operation:** verify allowed environment, assurance conditions, audit storage readiness, or pre-transaction constraints.
2. **During operation:** protect querying, publishing, resource issuance, file creation; integrity-related duties may need to share the transaction.
3. **Before response / release:** mask data, apply watermarks, write mandatory audit entries, or ensure audit records are durably stored before external release.
4. **After operation:** monitoring, notifications, synchronization; suitable for mandatory obligations only when backed by a **guaranteed completion mechanism**, such as a durable outbox with safe retries.

Not every obligation fits asynchronous execution. If policy requires “successfully persist audit before releasing data”, firing a fire-and-forget call after sending the response **violates the contract**. Conversely, if the contract requires “the event must be durably recorded for delivery to the audit processor”, writing to a transactional outbox before commit can satisfy the delivery duty even if a worker ships the event later.

## 7. Example: Reading a Record with Field-Masking and Audit Obligations

Suppose a multi-tenant record system has the rule:

> Active users with the `auditor` role in a tenant may read `confidential` documents belonging to that tenant only if the server hides national ID numbers, hides personal phone numbers, and writes an audit entry before returning the response.

Checks on **tenant membership**, **role**, **read permission**, and **resource.tenantId** form the decision part. `mask_fields` and `write_audit` are **obligations** on the `PERMIT` path.

### Illustrative TypeScript Code

The code below focuses on the PEP/PDP contract and pre-response obligations. `requireAuthenticated`, `repository`, and `auditStore` are illustrative stubs; real systems integrate with existing middleware, databases, and error handling.

```ts
type Subject = {
  id: string;
  memberships: { tenantId: string; role: string; active: boolean }[];
};

type Document = {
  id: string;
  tenantId: string;
  classification: "public" | "confidential";
  title: string;
  body: string;
  nationalId: string | null;
  personalPhone: string | null;
};

type Obligation =
  | { id: "mask_fields"; fields: ("nationalId" | "personalPhone")[] }
  | { id: "write_audit"; eventType: "confidential_document_read" };

type Decision =
  | { effect: "DENY" }
  | { effect: "PERMIT"; obligations: Obligation[] };

function authorizeRead(
  subject: Subject,
  tenantId: string,
  doc: Document
): Decision {
  const member = subject.memberships.find(
    m => m.tenantId === tenantId && m.active
  );

  // Grant conditions: tenant boundary and role.
  if (!member || doc.tenantId !== tenantId) return { effect: "DENY" };
  if (doc.classification === "confidential" && member.role !== "auditor") {
    return { effect: "DENY" };
  }

  if (doc.classification === "confidential") {
    return {
      effect: "PERMIT",
      obligations: [
        { id: "mask_fields", fields: ["nationalId", "personalPhone"] },
        { id: "write_audit", eventType: "confidential_document_read" }
      ]
    };
  }

  return { effect: "PERMIT", obligations: [] };
}

async function handleReadDocument(req: Request, res: Response) {
  const subject = requireAuthenticated(req);  // 401 if unauthenticated
  const tenantId = req.params.tenantId;
  const documentId = req.params.documentId;

  // Query must constrain by tenant before evaluating object policy.
  const doc: Document | null = await repository.findOne({
    id: documentId,
    tenantId
  });
  if (!doc) throw new NotFoundError();

  const decision = authorizeRead(subject, tenantId, doc);
  if (decision.effect === "DENY") throw new ForbiddenError();

  // Select only fields belonging to the response contract.
  const response: Record<string, unknown> = {
    id: doc.id,
    title: doc.title,
    body: doc.body,
    nationalId: doc.nationalId,
    personalPhone: doc.personalPhone
  };

  for (const obligation of decision.obligations) {
    switch (obligation.id) {
      case "mask_fields":
        for (const field of obligation.fields) delete response[field];
        break;

      case "write_audit":
        // appendDurably resolves only once the event is durably persisted.
        await auditStore.appendDurably({
          eventType: obligation.eventType,
          actorId: subject.id,
          tenantId,
          resourceId: doc.id,
          decision: "PERMIT"
        });
        break;

      default:
        // Fallback branch for out-of-schema obligations when integrating a PDP.
        throw new UnsupportedObligationError();
    }
  }

  // Send only after all mandatory obligations have completed.
  return res.json(response);
}
```

**Assumptions and limitations of the example:**

- The example assumes `auditor` is allowed to read `confidential`. In a real system, permission to view `public` documents still needs explicit policy definition rather than defaulting to all members if business rules disallow it.
- The `Obligation` type restricts variants at **compile time**; when reading a JSON decision from an external PDP, **validate at runtime** before looping. Never blindly cast an unverified payload to `Decision`.
- Auditing is considered complete only when `appendDurably` confirms. If writing the audit fails, the handler throws and returns no data. The adapter must define retry policies, timeouts, and deduplication across retries.
- `delete response[field]` works well to illustrate field-level redaction. In practice, use permission-aware schemas/serializers, test nested structures, and distinguish “omit field” from “return masked value”.
- The response is emitted only after obligation checks finish. If data is sent over a **stream**, design the PEP to gate before the first byte or apply reliable stream transformations; already-emitted data cannot be recalled.

### Three Paths to Distinguish

| Request | Decision | Obligations | Expected Outcome |
| --- | --- | --- | --- |
| Tenant A `auditor` reads tenant A `confidential` | `PERMIT` | Mask + audit | Response lacks `nationalId` and `personalPhone`; audit persisted |
| Tenant A `auditor` reads tenant B document | Not retrieved in tenant A scope or `DENY` | No data emitted; deny audit if required by policy | Neither content nor confirmation of tenant B's private details returned |
| Tenant A `auditor` reads tenant A `confidential`, audit store fails | Policy `PERMIT`, obligation incomplete | Fail closed | No response containing record content returned |

## 8. Safe Execution: Fail Closed, Consistency, and Idempotency

### Fail Closed When Execution Capability Is Missing

An obligation may fail due to invalid parameters, an overloaded audit service, a broken watermarker, an unsupported format during redaction, or an unrecognized `id` in the handler. For mandatory security obligations, the safe handling is **never allocating the resource or returning data under an incompletely enforced decision**.

Clearly distinguish three internal states:

| State | Meaning | Action |
| --- | --- | --- |
| **Policy DENY** | Policy determines the subject is not allowed | Deny (`403` or `404` as appropriate), audit if mandatory |
| **Policy PERMIT + obligations complete** | Authorized and duties fulfilled | Execute/deliver permitted result |
| **Policy PERMIT + obligation cannot complete** | Cannot guarantee policy-required enforcement | Do not release data; treat as execution error, e.g. `5xx`, log internal diagnostics |

An obligation failure **does not necessarily mean the user lacks permission**. Therefore, do not collapse all system failures into `403`; distinguish causes in logs, metrics, and external responses without disclosing policies.

### Atomicity with Write Operations

Suppose policy requires “only transition record status to `APPROVED` if an approval audit event is created”. If the DB update succeeds while the audit obligation fails, the system enters a state where **the action executed without mandatory proof**.

Handling depends on data boundaries:

- If audit and business mutation live in the **same database/transaction**, write both before commit; any failure rolls back the entire transaction.
- If sending audits to another system, consider a **transactional outbox** written within the business transaction, followed by a monitored worker with retries. Clarify whether the obligation is “durably record the event to be sent” or “confirmed by the destination audit system”, as those two guarantees **differ**.
- If coordinating multiple systems without a shared transaction, design intermediate states, orchestration, retries, or compensating actions. Never assume wrapping a network call in `try/catch` achieves atomicity.

### Idempotency and Retries

In distributed systems, an event may be redelivered or a request retried. Obligations such as sending emails, generating files, stamping documents, or writing audits need mechanisms separating **“safe re-execution”** from **“duplicate side effects”**. Use `requestId`/`eventId` or tenant-and-action-scoped idempotency keys, unique store constraints, or consumer-side deduplication.

Avoid dumping all sensitive fields of subject, resource, and context into logs for debugging convenience. Audits typically only need actor, action, tenant, resource identifier, outcome, correlation ID, policy version, and controlled internal reason codes.

### Least Privilege When Executing Obligations

Obligation handlers are also privileged code. An audit writer needs only append rights to the audit store; a watermarker needs only read access to the exact input file and write access to the export artifact; a redactor must not widen access scope. In multi-tenant setups, cache keys, event names, idempotency keys, and file output parameters must carry tenant context to prevent cross-organization data mixing.

## 9. How Should Obligation Policies Be Governed?

Organizations should standardize an **obligation registry**: `id`, version, parameter schema, effect, applicable outcome, executor, phase, failure behavior, and compatibility tests. When PDP and PEP deploy independently, policy updates can introduce obligations an older PEP does not yet understand. Verify support prior to policy rollout, or use capability negotiation and versioned rollouts.

Example compact contract:

```yaml
id: mask_fields
version: 1
appliesTo: PERMIT
phase: before_response
parameters:
  fields:
    allowedValues: [nationalId, personalPhone]
executor: document-api
onFailure: fail_closed
```

This is a **contract template**, not fixed syntax of a specific policy engine. Execution must additionally handle nested fields, response formats, field-level permissions, and version acceptance.

Every policy change should be reviewed with the question: does the obligation run **on every access path**? If `document:read` is served via REST, GraphQL, batch exports, or workers, the masking obligation must run at a shared enforcement point or at every verified data-emission path. Never assume that putting middleware on one controller protects all APIs.

Observability should track obligation success/failure rates, error categories, latency, retry counts, duplicate events, and fail-closed denials. These metrics catch disruptive new policies or failing executors.

## 10. Testing Obligations Alongside Authorization Decisions

Test on the server across diverse subjects, actions, resources, and tenants; inspect both responses and side effects. A minimal matrix:

| Test Case | Input / Simulation | Expectation |
| --- | --- | --- |
| `PERMIT` without obligations | User permitted to read normal document | Valid response, no extra out-of-policy side effects |
| `PERMIT` + mask | Auditor reads confidential record | No sensitive values in body, file, or stream |
| `PERMIT` + audit | Audit store healthy | Event includes actor/action/tenant/resource and persists per contract |
| Mandatory audit fails | Simulate timeout or durable-write failure | Protected data not emitted; appropriate error/telemetry |
| Unsupported obligation | PDP returns unknown `id` or version | Fail closed, never silently ignore |
| Invalid obligation parameters | `fields` contains out-of-schema value | Reject; never treat parameters as commands or paths |
| `DENY` with audit obligation | Unauthorized user, policy requires logging denials | Operation blocked and audit handled per contract |
| Tenant switch | Tenant A user queries tenant B document | No tenant B data returned; obligations do not “legalize” access |
| Multiple obligations | Same request must mask, watermark, and audit | All required duties fulfilled before releasing output |
| Write and audit in transaction | Partial transaction failure | State not committed in violation of audit requirement |
| Retry | Replay request/event with same idempotency key | No side effects beyond permitted scope |
| Multiple entry points | REST, export, batch, worker | Mandatory obligations enforced consistently |

Beyond happy paths, test **missing handlers**, **handlers faking success**, **failures mid-stream**, **caches holding unmasked copies**, **multi-object responses with nested fields**, and **policy changes between requests**. For writes, verify database state after failure; checking HTTP status alone misses partial side effects.

## 11. Common Design Mistakes

**1. Checking only `effect` and ignoring `obligations`.** This is the most basic flaw when integrating a PEP with a PDP: a conditional `PERMIT` gets executed as unconditional access.

**2. Delegating security obligations to the frontend.** Server sends raw data expecting the UI to mask display; data has already leaked over the network, caches, or developer tools.

**3. Leaving completion criteria vague.** “Audit event sent” is not “audit event durably persisted”; “watermark job enqueued” is not “file delivered to user is watermarked”.

**4. Swallowing executor errors.** A `catch` block that logs a warning and still returns the response turns a mandatory obligation into advice in practice.

**5. Conflating access policies with obligations.** Someone lacking permission to view tenant B's document cannot view it merely by fulfilling an audit logging obligation.

**6. Neglecting versioning, schemas, and trusted sources.** A PEP can receive unexpected parameters, invoke the wrong handler type, or skip a newly added PDP obligation.

**7. Failing to test alternative paths.** Document view API masks fields, while file download or export returns the raw copy. Obligations must attach wherever the resource is emitted.

## 12. Checklist for a New Obligation

- Is this obligation mandatory for security, compliance, or business reasons? Does it attach to `PERMIT`, `DENY`, or both?
- Are its name, version, and parameters covered by an explicit schema accepting only allowed values?
- Which PEPs enforce it across **all** relevant entry points?
- **Before which milestone** must it complete: query, commit, file release, response send, or token issuance?
- What evidence confirms completion? If only enqueued, what is the delivery guarantee?
- When the handler or dependency fails, how does the request **fail closed**? How are prior side effects rolled back or handled?
- Are retries idempotent? Are duplicates and cross-tenant context mixing prevented?
- Have `DENY`, invalid schemas, unsupported versions, audit failures, cross-tenant access, and multi-object responses been tested?
- Are logging, metrics, ownership, reviews, and rollout/rollback plans in place?

## Summary

An **obligation** is mandatory work accompanying an **authorization decision**, executed by the PEP or a delegated component under a clear contract. It does not replace **subject – action – resource – context** checks, RBAC, ABAC, object-level permissions, or tenant isolation. A sound design reaches the right access decision, fulfills every applicable obligation **before data can leak or out-of-policy side effects occur**, handles failures safely, and leaves appropriate audit evidence. When done right, “access granted” truly means **access granted under the exact constraints required by policy**.
