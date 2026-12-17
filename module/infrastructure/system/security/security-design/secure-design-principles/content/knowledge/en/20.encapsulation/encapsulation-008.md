# Minimizing API Side Effects

A document management app exposes `POST /documents/{id}/share`. Initially, users specify only the recipient and shared permission. Yet behind the scenes, the endpoint also silently duplicates the document, emails a download link, updates the search index, writes a file to a shared bucket, and emits an event another worker may reprocess.

One share request is rejected because the user lacks permission; nevertheless, the email was already sent before authorization ran. In another case, the request timed out after creating the grant and sending the email. The client retried, causing the recipient to receive two notifications and a worker to create an unwanted extra copy.

The core issue is not that APIs have side effects: **many business APIs must mutate state or trigger tasks**. The problem is **side effects that are overly broad, hidden, out of order, hard to control, and lacking clear boundaries**.

In the **Encapsulation** chapter, **"Minimizing API Side Effects"** covers encapsulating state and action-triggering capabilities into operations with explicit contracts. This is part of *Secure Design Principles*: applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**; identifying trust boundaries, reducing attack surface, and evaluating architecture before deployment.

> **Guiding principle:** each API must produce **only the necessary, authorized, contractually declared side effects**; never let a small request silently trigger broader capabilities than the caller's permissions or expectations.

## 1. What Are Side Effects, and Why Minimize Them?

A **side effect** is any observable state change or interaction beyond the direct return value of a computation. Depending on context, side effects include:

- Writing, deleting, or altering database records.
- Sending emails, SMS, push notifications, or webhooks.
- Publishing messages to queues or event buses.
- Calling payment gateways, issuing refunds, or provisioning partner resources.
- Writing/deleting files, object storage, caches, or search indexes.
- Issuing tokens, changing IAM policies, or saving secrets.
- Writing audit logs, recording metrics, or emitting traces containing data.
- Reading clocks, making network calls, or depending on external state; these interactions make results impure in some programming models.

Here, we prioritize **side effects with security or business consequences**: changing permissions/data, sending information externally, spawning new tasks, exhausting resources, or affecting other principals.

### "Minimize" Does Not Mean "Eliminate All Side Effects"

An `approveInvoice` endpoint must mark an invoice approved; a `requestPayment` endpoint must ask the payment system to process payment. Eliminating all side effects would prevent the feature from working.

The true goals are:

1. **Narrow scope:** affect only the exact target object, tenant, permission, and systems required.
2. **Clarify intent:** operation names, requests, responses, and documentation state clearly what can happen.
3. **Control timing:** check permissions and invariants **before** side effects; bind state at commit time.
4. **Reduce execution paths:** prevent multiple callers from sharing raw credentials or primitives to trigger the same effect implicitly.
5. **Make verifiable:** when a request is denied or fails, know precisely what happened and what did not.
6. **Withstand retries:** avoid duplicating payments, access grants, or unwanted notifications.

### Intended, Secondary, and Out-of-Contract Side Effects

| Category | Example in `shareDocument` | How to Handle |
| --- | --- | --- |
| **Primary** | Create one document read grant for an authorized recipient | Must verify permissions and state; update consistently |
| **Intentional secondary** | Emit `DocumentShared` event, send notification | Declare in contract; emit only after business action succeeds |
| **Operational** | Audits, metrics, traces | Minimize sensitive data; separate error policies |
| **Out of scope** | Making bucket public, sharing parent folder, granting admin role | Disallow; treat as architectural/security defects |
| **Indeterminate** | Timeout right after sending command to partner | Maintain unknown state and reconciliation; never assume success or failure |

Secondary side effects are not always "optional." For sensitive actions, **mandatory auditing** can be a business or compliance requirement, whereas sending emails can run asynchronously. Classify via policy rather than treating all secondary effects as ignorable.

## 2. How Does Encapsulation Help Security?

**Encapsulation** hides state and implementation details behind **interfaces with defined contracts**. Callers cannot arbitrarily edit fields or trigger module-owned capabilities.

For security, proper encapsulation:

- Avoids exposing `rawDb.updateAny`, `storage.deleteAnyKey`, or `provider.refundAny` to normal request handlers.
- Centralizes **actor + action + resource + context** checks in authoritative operations.
- Protects invariants: e.g., a `FINALIZED` invoice cannot have its amount altered through another route.
- Limits the dependencies and secrets each module handles.
- Enables tests proving **presence or absence of side effects** for each input and permission decision.

Compare two methods:

```ts
// Overly broad API: caller controls both state and side effects.
updateDocument(id, fields, {
  sendEmail: true,
  makePublic: true,
  skipAuthorization: true,
  reindexAll: true
});

// Purpose-clear API: operation enforces conditions itself.
shareDocument(actor, documentId, recipientId, "document.read");
```

The second function **is safe only when implemented properly**. Method names are not security boundaries. For encapsulation to hold, pair module boundaries with IAM/DB/storage privileges, runtime policies, and bypass-path testing.

### Responsibility Diagram

```mermaid
flowchart TD
    C[Client / Caller] --> E[API Entry Point]
    E --> U[Secure Use Case: permission + invariant checks]
    U --> D[Domain: compute new state]
    U --> T[Transaction boundary]
    T --> DB[(Database)]
    T --> O[(Outbox)]
    O --> Q[Publisher / Queue]
    Q --> W[Worker with own identity]
    W --> EXT[Email / Partner / Storage]
    C -. Must not call directly .-> DB
    E -. Should not use directly .-> EXT
```

This diagram does not imply every request needs queues or an outbox. It illustrates **collecting side effects into authoritative execution points**, then handing secondary steps off under separate contracts where appropriate.

## 3. API Contracts Must Document Side Effects, Not Just Responses

Many API docs specify only request JSON and `200 OK` responses. For mutating operations, that leaves users and operators guessing what actually occurs.

A secure contract clarifies:

| Element | Question |
| --- | --- |
| **Intent** | What change is the caller requesting? |
| **Actor and permissions** | Who is authorized, on which object/tenant? |
| **Preconditions** | What state/version/approval must the resource hold? |
| **Primary effect** | Which data is created/updated/deleted on success? |
| **Secondary effects** | Which events, notifications, indexes, or callbacks may fire? |
| **Atomicity** | What shares one transaction vs. eventual consistency? |
| **Retry semantics** | If the client retries, will duplicate grants/payments/files occur? |
| **Failure semantics** | Does error mean nothing happened, partial execution, or unknown outcome? |
| **Audit** | Which actor, action, resource, and outcome must be recorded? |
| **Limits** | Quotas, sizes, recipient counts, lifetimes, data scopes? |

### Reference Contract: Document Sharing

```text
Operation: shareDocument(actor, documentId, recipientId, permission)

Preconditions:
  - actor is authenticated
  - actor holds document.share on documentId
  - recipient is within permitted scope
  - document is ACTIVE and sharing is allowed by policy
  - permission is within the set actor may grant

Primary effect on success:
  - exactly one business-valid share grant is persisted
  - audit/outbox recorded consistently with the grant

Secondary effects:
  - worker may send notification post-commit
  - search/cached views may update asynchronously

On denial:
  - no grant created; no notification carrying data sent
  - no signed URL or public object created

When outcome is uncertain:
  - caller receives operationId to query status
  - retries use defined idempotency key/contract
```

**Never promise "zero side effects on error"** if an external system may have received a request prior to timeout. State precisely which guarantees hold and which mechanisms reconcile uncertain portions.

## 4. HTTP Safe and Idempotent Methods: Understanding Exact Semantics

When designing HTTP APIs, distinguish **safe methods** from **idempotent methods**.

- **Safe:** methods defined as read-only in terms of client-requested semantics, such as `GET` and `HEAD`. Servers may still write logs, metrics, or operational consequences not requested by the client, yet must never use `GET` to change business state, transfer money, or delete data.
- **Idempotent:** issuing identical requests multiple times has the **same intended effect on the server** as issuing it once. HTTP defines methods like `GET`, `PUT`, and `DELETE` as idempotent in method semantics; this **does not mean** every implementation is safe, emits zero extra logs, or needs no retry handling.
- **POST** is not idempotent by default; applications can design idempotency keys or operation IDs for safe retries.

| Method | Intended Design Semantics | Hazards to Watch |
| --- | --- | --- |
| `GET /documents/123` | Authorized resource read, no requested mutation | Never silently grant permissions or spawn heavy exports |
| `POST /shares` | Intentional share creation | Do repeated requests spawn duplicate grants/emails? |
| `PUT /settings/123` | Replace target representation per contract | Never use replacement requests to increment balances or send money repeatedly |
| `PATCH /orders/123` | Controlled partial update | Patch is not inherently idempotent; check versions/fields |
| `DELETE /shares/123` | Revoke authorized grant | Resource state may be idempotent; avoid unbounded secondary effects |

### Anti-pattern: Mutation Inside `GET`

```ts
// WRONG: GET both reads and sends a new payment capture command.
app.get("/orders/:id/receipt", async (req, res) => {
  await payments.capture(req.params.id);
  const receipt = await receipts.load(req.params.id);
  res.json(receipt);
});
```

Crawlers, browser prefetching, retries, or caches can trigger `GET` endpoints unexpectedly, causing repeated captures. Use an **explicit mutating operation** for capture with permission checks and idempotency; the receipt-reading endpoint should only read.

### Observability Is No Excuse to Blur Contracts

A `GET` recording metrics or access audits does not necessarily violate HTTP safe semantics. However, if audit logging records full bodies or triggers admin workflows, that creates side-effect and data-leak concerns requiring review.

## 5. A Controlled Execution Order: Validate → Authorize → Decide → Commit → Publish

A recommended sequence for sensitive mutations:

1. **Authenticate request provenance** and perform bounded input parsing.
2. **Load authoritative resources** from trusted sources, resolving real actor and tenant.
3. **Check object/action permissions** and business rules.
4. **Compute new state** without yet triggering external side effects.
5. **Commit transaction** enforcing state/version predicates; record audit/outbox as needed.
6. **Trigger external side effects** with tracked state and idempotency.
7. Return **exact committed outcome or `operationId`**.

```mermaid
flowchart TD
    R[Request] --> V{Valid schema and identity?}
    V -->|No| X[Reject, no mutation]
    V -->|Yes| L[Read trusted resource/context]
    L --> A{Authorization + domain invariants}
    A -->|DENY / INDETERMINATE| X
    A -->|ALLOW| N[Compute state transition]
    N --> T{Conditional commit}
    T -->|Conflict / error| F[Do not report success]
    T -->|Commit succeeds| O[Outbox / operation state]
    O --> W[Worker: controlled secondary side effects]
    W --> S[Complete or reconcile]
```

This is a **reference flow**, not the only possible ordering. Some systems must call a partner before committing final state; those designs need **durable intent/attempt records and unknown states**, rather than pretending a DB transaction covers external APIs.

## 6. End-to-End Example: Constraining Side Effects in a Document-Sharing API

A multi-tenant system has:

- User A in tenant A authorized to share document D1.
- User B in tenant A as a valid recipient.
- User C in tenant B disallowed from receiving D1 without a policy-approved cross-tenant grant.
- Document metadata holding owner, tenant, classification, and version.
- Private storage; notifications send only minimal metadata.

### Required Invariants

**I1 — Permissions:** only actors holding `document.share` on D1 may create a share grant.

**I2 — Scope:** grants bestow only policy-permitted permissions on the exact document and recipient.

**I3 — State:** `RESTRICTED` or `DELETED` documents cannot be shared through this use case.

**I4 — Consistency:** grants/audits/outbox are persisted per contract; pre-commit errors leave no unauthorized grants.

**I5 — Secondary effects:** notifications never embed full document contents and never go to unverified recipients.

**I6 — Retries:** retrying the same request never spawns multiple unwanted grants or notifications.

**I7 — Outputs:** no public URLs or storage permissions are created unless policy allows.

### Poorly Encapsulated API

```ts
// INTENTIONALLY UNSAFE: side effects happen before authorization.
app.post("/documents/:id/share", requireLogin, async (req, res) => {
  await email.send(req.body.recipientEmail, {
    subject: "Shared document",
    attachment: await storage.getObject(req.body.storageKey)
  });

  const doc = await documents.findById(req.params.id);
  if (!await policy.canShare(req.user, doc)) {
    return res.sendStatus(403);
  }

  await grants.insert({
    documentId: doc.id,
    recipientId: req.body.recipientId,
    permission: req.body.permission
  });
  await searchIndex.rebuildAll();
  return res.sendStatus(201);
});
```

Flaws:

- Email and file bytes already left the system **before permissions were checked**.
- `storageKey` and recipient email are client-supplied, unbound to the actual document.
- Grant insertion checks neither state, permission, nor tenant at commit time.
- `rebuildAll` has vastly broader scope than sharing one document.
- If email succeeds while grant insertion fails, consistency is broken.
- Retries send duplicate emails repeatedly.
- Most flaws cannot be fixed merely by moving `if (canShare)` up a few lines; **side-effect boundaries** must be restructured.

## 7. Separating Pure Decisions from Side-Effect Execution

One way to curb unintended side effects is separating:

- **Functional core:** computes decisions and next state from trusted inputs without calling network/DB/clocks directly during decision calculation.
- **Imperative shell:** authenticates, loads data, runs transactions, publishes events, calls partners, and records metrics per contract.

This is a **design pattern**, not a mandate to write entire projects in functional style. Its security benefit is making **decision logic** easy to audit without hidden I/O tangling through it.

### Side-Effect-Free Domain Function

```ts
type SharePermission = "document.read";

type Document = {
  id: string;
  tenantId: string;
  version: number;
  state: "ACTIVE" | "DELETED";
  classification: "INTERNAL" | "RESTRICTED";
};

type ShareCommand = {
  recipientId: string;
  permission: SharePermission;
  expiresAt: Date | null;
};

type SharePlan = {
  documentId: string;
  documentVersion: number;
  recipientId: string;
  permission: SharePermission;
  expiresAt: Date | null;
  eventType: "DocumentShared";
};

function planShare(
  doc: Document,
  input: ShareCommand,
  now: Date
): SharePlan {
  if (doc.state !== "ACTIVE") throw new DomainError("NOT_ACTIVE");
  if (doc.classification === "RESTRICTED") {
    throw new DomainError("NOT_SHAREABLE");
  }
  if (input.expiresAt && input.expiresAt <= now) {
    throw new DomainError("INVALID_EXPIRY");
  }

  return {
    documentId: doc.id,
    documentVersion: doc.version,
    recipientId: input.recipientId,
    permission: input.permission,
    expiresAt: input.expiresAt,
    eventType: "DocumentShared"
  };
}
```

`planShare` sends no emails, alters no DB rows, and reads no global clock. Thus state rules are testable with explicit inputs. Yet it **does not replace authorization**: actor permissions on the document and recipient must still be verified by the service/use case before committing.

### Shell with Controlled Side Effects

```ts
// Illustrative pseudocode, not a production implementation.
async function shareDocument(
  context: VerifiedRequestContext,
  documentId: string,
  input: ShareCommand,
  idempotencyKey: string
): Promise<{ shareId: string }> {
  return unitOfWork.transaction(async (tx) => {
    const doc = await tx.documents.findForUpdate(documentId);
    const recipient = await tx.users.findById(input.recipientId);
    if (!doc || !recipient) throw new ResourceUnavailable();

    const decision = await sharingPolicy.evaluate({
      actor: context.actor,
      action: "document.share",
      document: doc,
      recipient,
      requestedPermission: input.permission
    });
    if (decision !== "ALLOW") throw new AccessDenied();

    const plan = planShare(doc, input, context.receivedAt);

    // Idempotency key bound to actor/action/scope + payload fingerprint.
    const existing = await tx.operations.findOrReserve({
      actorId: context.actor.id,
      action: "document.share",
      key: idempotencyKey,
      fingerprint: fingerprint(documentId, input)
    });
    if (existing.completed) return { shareId: existing.shareId };

    // UNIQUE/constraints and document state protect at commit time.
    const share = await tx.shares.insertIfDocumentVersionMatches({
      plan,
      tenantId: doc.tenantId,
      createdBy: context.actor.id
    });

    await tx.outbox.append({
      eventId: stableEventIdFor(share.id),
      type: "DocumentShared",
      shareId: share.id,
      tenantId: doc.tenantId
    });
    await tx.audit.append({
      actorId: context.actor.id,
      action: "document.share",
      resourceId: doc.id,
      shareId: share.id
    });
    await tx.operations.markCompleted(existing, share.id);
    return { shareId: share.id };
  });
}
```

This example intentionally centralizes **business decisions** and **commits** in one accountable place. Production code must still address race conditions, locking, idempotency ownership, transaction retries, audit failures, and domain errors. `insertIfDocumentVersionMatches` is safe only if DB enforcement checks the condition atomically—never infer from a method name containing "if matches" that race conditions are solved.

## 8. Encapsulating Authority and Preserving Internal State

Encapsulation ensures **only semantically meaningful operations** can alter sensitive state.

For example, an `Invoice` has states `DRAFT`, `SUBMITTED`, `APPROVED`, `PAID`. If every caller has `setStatus(status)`, a description-editing API could mark an invoice `APPROVED` without approver checks.

### Anti-pattern

```ts
await invoiceRepository.update(invoiceId, req.body);
// req.body can contain status, approvedBy, tenantId, amount.
```

### Action-Specific Operations

```ts
await invoiceService.changeDraftDescription(actor, invoiceId, description);
await invoiceService.submit(actor, invoiceId);
await invoiceService.approve(approver, invoiceId, approvalEvidence);
```

Different operations uphold different invariants:

| Operation | Security Conditions | Primary Effect | Must Not Trigger Implicitly |
| --- | --- | --- | --- |
| `changeDraftDescription` | Actor holds `invoice.edit`; invoice is `DRAFT` | Updates description, bumps version | Approving, paying |
| `submit` | Actor permitted to submit, valid data | Moves to `SUBMITTED` | Self-`APPROVED` |
| `approve` | Authorized approver; SoD/limit; valid version | Moves to `APPROVED` and audits | Moving money unless part of contract |
| `requestPayment` | Payment privilege, invoice `APPROVED` | Creates payment attempt | Assuming `PAID` before provider confirmation |

**Method names must also reflect intended side effects.** A method named `getInvoice` that also approves or transfers money signals a flawed abstraction.

## 9. Scoping Side Effects by Principal, Resource, and Tenant

One valid request is not blanket permission to act on every resource.

For instance, user A in tenant A requests deleting file F1. A secure operation enforces:

- `principal = A` authenticated.
- `action = file.delete`, distinct from `file.read`.
- `resource = F1` from trusted metadata.
- `tenant = tenant A` verified, never self-asserted in body.
- `context` including file state, classification, retention, legal holds, or policies.
- `side effect` deletes only F1 per workflow, never arbitrary prefixes or backups.

### Data-Layer Constraints

```sql
-- PostgreSQL illustration; tenantId comes from trusted context.
UPDATE documents
SET state = 'PENDING_DELETE',
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND state = 'ACTIVE'
  AND version = $3
RETURNING id, tenant_id, version;
```

If the query affects 0 rows, never fall back to `DELETE WHERE id = $1` without tenant/state predicates. Distinguish conflicts, missing records, or denials under contracts that leak no unauthorized metadata.

### Separating Logical Deletion from Physical Deletion

For critical data, a delete API may:

1. Mark the resource `PENDING_DELETE` after checking permissions.
2. Record audit/outbox inside the transaction.
3. Have a worker check retention/legal holds and delete only the exact object.
4. Record `DELETED` after confirmation.
5. Provide recovery or error handling if storage deletion fails.

This is not mandatory for every application. What matters is **explicitly deciding which effects are synchronous vs. asynchronous, who executes them, and what state holds on partial failure**.

## 10. A Single DB Transaction Does Not Guarantee All Side Effects Succeed Together

Example:

```ts
await db.transaction(async (tx) => {
  await tx.shares.insert(grant);
  await emailProvider.send(recipient, message);
});
```

If the email succeeds and the database transaction rolls back, **the email has already left**. Database transactions cover only resources participating in that transaction; they cannot roll back HTTP APIs, emails, or object storage.

Conversely, if the transaction commits and the process crashes before sending the email, the grant exists yet the recipient never gets notified.

### Outcome Combinations to Handle

| DB | External Action | Result |
| --- | --- | --- |
| Commit | Succeeded | Complete |
| Commit | Failed / not yet called | Needs retry or pending state |
| Rollback | Not called | Safe for primary business state |
| Rollback | Already succeeded | Hard-to-compensate inconsistency |
| Commit | Timeout, unknown if executed | Needs idempotency/reconciliation |

A sound abstraction **never hides** uncertain states behind a simplistic `success` or `failed` response when external outcomes remain unverified.

## 11. Transactional Outbox to Decouple Secondary Side Effects

The **Transactional Outbox** pattern records events to publish inside the **same database transaction** as the business mutation. A separate publisher reads outbox rows and enqueues them, and workers execute secondary side effects.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Share API
    participant D as DB
    participant P as Outbox Publisher
    participant Q as Queue
    participant W as Notification Worker
    participant E as Email Provider
    C->>A: Share D1 with B
    A->>A: Authn/Authz + domain checks
    A->>D: Transaction: grant + audit + outbox
    D-->>A: Commit
    A-->>C: Success + shareId
    P->>D: Read pending outbox
    P->>Q: Publish event with eventId
    Q->>W: Deliver event
    W->>D: Read verified share/recipient
    W->>E: Send minimal notification
    W->>D: Record delivery outcome / dedup state
```

Benefits:

- Business mutation and **intent to publish events** do not drift inside the local transaction.
- The API does not block waiting for the email provider.
- Events carry IDs and state for retry and monitoring.

Limitations:

- Publishers can emit duplicate events if they crash after publishing yet before marking published.
- Consumers/workers still need job verification, exact recipient/scope validation, and idempotency.
- Outbox **does not guarantee exactly-once side effects on external systems**.
- Outbox does not prevent raw APIs from writing unauthorized grants directly.

### Example Outbox Schema

```sql
CREATE TABLE outbox_events (
  event_id uuid PRIMARY KEY,
  event_type text NOT NULL,
  aggregate_id uuid NOT NULL,
  payload jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz
);
```

Payloads should carry **minimal references**, avoiding full document contents, access tokens, or unnecessary sensitive data in queues. Publish/consume and DLQ access permissions must also be restricted.

## 12. Idempotency and Avoiding Side-Effect Amplification on Retries

**Retries** are normal in HTTP, queues, and partner integrations. Requests arrive repeatedly due to timeouts, dropped connections, or double-clicks.

Distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Deduplication** | Recognizing an already-seen request/message | Unique `eventId` or `operationId` |
| **Idempotency** | Repeating the same operation causes no additional intended effects | One refund never issues twice |
| **Authorization freshness** | Permissions still hold at execution time | User revoked before export worker runs |
| **Concurrency control** | Parallel requests do not break invariants | Two approvals on the same version |
| **Reconciliation** | Resolving uncertain external outcomes | Provider timed out though transaction may have run |

A solid idempotency key binds to **principal/tenant, action type, resource, and payload fingerprint**. Never share a global key like `global-123` across distinct operations or tenants, and never assume a caller has permission just for knowing a key.

### State Machine Example

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Authorized: Checks pass
    Received --> Rejected: Invalid or not authorized
    Authorized --> Committed: Local transaction success
    Authorized --> Failed: Local transaction failure
    Committed --> PendingEffect: Outbox created
    PendingEffect --> Done: External effect confirmed
    PendingEffect --> Retryable: Transient failure
    Retryable --> PendingEffect: Retry with safeguards
    PendingEffect --> Reconcile: External result unknown
    Reconcile --> Done: Confirmed completed
    Reconcile --> Failed: Confirmed not completed
```

This is a high-level diagram; production systems also need leases, retry budgets, cancellation states, deadlines, and crash recovery. Never transition from `Reconcile` back to `Received` and re-run business logic before knowing whether the external effect occurred.

## 13. Executing Side Effects via Workers: Queues Are Not Permissions

An endpoint may check permissions when creating a job, yet a worker executes later under a service account holding broad DB/storage privileges.

Risky example:

```ts
// WRONG: worker trusts flags in the message.
async function onExportJob(msg) {
  if (msg.runAsAdmin) {
    await rawDb.exportAllTenants();
  } else {
    await rawDb.exportTenant(msg.tenantId);
  }
}
```

If a user or low-privilege producer can enqueue `runAsAdmin=true`, the worker becomes a **confused deputy**.

### Authoritative Job Records

```json
{
  "jobId": "export_201",
  "jobType": "TENANT_DOCUMENT_EXPORT",
  "requestedBy": "user_A",
  "tenantId": "tenant_A",
  "documentIds": ["D1", "D2"],
  "authorizationMode": "RECHECK_AT_EXECUTION",
  "status": "PENDING",
  "expiresAt": "2026-12-03T12:00:00Z",
  "version": 1
}
```

The message only needs to reference `jobId`. The worker fetches the record from a **trusted job store**, verifies identity/job type, claims atomically, checks execution-time permissions per policy, and only then invokes DB/storage.

Systems may opt for **durable scoped grants** instead of re-checking user roles when business workflows require it. However, grants must be issued authoritatively, constrained by action/resource/tenant/lifetime, and support revocation—never replaced by a self-asserted `approved=true` flag.

### Workers Need Minimal Privileges

A notification worker does not need credentials to write grants or read all documents. A tenant-export worker does not need permissions to alter IAM. Role separation shrinks **blast radius** if a malicious message or handler bug slips past the application layer.

## 14. Designing Side-Effect Limits for Payment APIs

Payments illustrate clearly why **minimizing and controlling side effects** is a security concern, not merely clean code.

### Common Mistakes

- `GET /pay` issuing a capture request.
- `POST /refund` taking an arbitrary `amount` from the client.
- One timeout spawning two distinct refund requests.
- "Temporarily allowing" when the limit policy fails to respond.
- Workers using full-privilege partner credentials over user-crafted jobs.
- Returning `200 PAID` when the provider returned `PENDING`.
- Sending confirmation emails before the transaction is verified.

### Secure Payment Contract

```text
requestPayment(actor, orderId):
  - verify actor permission on order
  - derive amount/currency from authoritative local order
  - verify state and limits
  - reserve durable attempt/idempotency key
  - call provider via scoped adapter/credentials
  - never infer payment success from a timeout
  - wait for verified provider outcome
  - audit and reconcile

refundPayment(actor, paymentId, amount, reason):
  - verify refund permission on payment
  - ensure amount <= remaining refundable balance
  - enforce approval/SoD when needed
  - never elevate identity to admin on policy error
  - idempotency scoped per refund attempt
  - reconcile before retrying if response is unknown
```

### Payment Attempt Pseudocode

```ts
async function requestPayment(actor, orderId) {
  const order = await orders.loadForActor(actor, orderId);
  if (!order) throw new ResourceUnavailable();

  const decision = await policy.evaluate({
    actor, action: "payment.create", resource: order
  });
  if (decision !== "ALLOW") throw new AccessDenied();

  const attempt = await attempts.reserveOnce({
    orderId: order.id,
    tenantId: order.tenantId,
    amountMinor: order.totalMinor,
    currency: order.currency
  });

  const result = await provider.createIntent({
    amountMinor: attempt.amountMinor,
    currency: attempt.currency,
    merchantReference: attempt.id,
    idempotencyKey: attempt.id
  });

  await attempts.observeProviderResult(attempt.id, result);
  return { attemptId: attempt.id, status: "PENDING_CONFIRMATION" };
}
```

This sketch does not fully handle crashes between provider call and saving the outcome; reconcile via `attempt.id`. `reserveOnce` requires proper constraints/transactions. The aim is **preventing one small request from amplifying into multiple charges**.

## 15. Partner Side Effects: Distinguishing Outbound and Inbound

Third-party APIs introduce additional trust boundaries:

- **Outbound:** service sends data/commands to partner.
- **Inbound:** partner webhooks/callbacks enter the system.

### Outbound

Call only **configured destinations** using appropriately scoped credentials. Never let users pass arbitrary URLs for the server to attach tokens and call. Bound data, timeouts, retries, response sizes, and validate responses.

### Inbound

A webhook carrying `status=paid` must never mark an order `PAID` without:

1. Verifying provenance/signature per exact provider contract.
2. Bounding payload size and preventing replays via event ID/timestamp where available.
3. Mapping provider account + payment ID → local attempt/order/tenant.
4. Verifying amount/currency/state transition.
5. Persisting changes durably while avoiding duplicate side effects.
6. Only afterward triggering downstream business workflows such as fulfillment.

**A valid webhook signature verifies certain provenance/integrity properties**, not business authorization or object mapping. Valid events can still arrive out of order or be replayed.

### Integration APIs Should Not Hide Side Effects

An adapter named `checkPaymentStatus` is expected to **query status**. It must not silently `capturePayment` or `refundPayment`. Separating operations keeps privilege reviews and retry assumptions accurate.

## 16. Read-Time Side Effects: Caches, Tracking, and Signed URLs

Even "read" APIs can cause significant side effects:

- Recording `lastViewedAt`, marking messages read.
- Incrementing view counters or consuming quotas.
- Generating thumbnails/exports.
- Populating caches/CDNs.
- Issuing read-capable signed URLs.
- Writing logs containing sensitive data.
- Calling external AI services to analyze content.

Some may be legitimate, yet must be treated as **scoped, contracted behaviors**, especially since `GET` requests may be prefetched or retried.

### Separate Reads from Meaningful Mutations

Instead of having `GET /notifications` automatically mark everything read, use:

```text
GET  /notifications            -> read authorized data
POST /notifications/read-state -> intentionally mark read
```

Not every system needs these exact URLs. What matters is **giving distinct user actions separate operations**, rather than hidden mutations triggered unpredictably by callers.

### Signed URLs Are Permission-Granting Side Effects

When a service mints a signed URL for a private object, it creates a **bearer capability** valid for a duration. Anyone holding the URL can use the signed operation without necessarily re-hitting the authorization API.

Therefore:

- Check permissions **before issuing** the URL.
- Restrict object, method, TTL, content disposition, and extra conditions supported by the platform.
- Never assume revoking a user role immediately revokes already-issued URLs.
- Avoid logging signed URLs in broadly accessible stores; control caching and referrers.
- Consider authenticated streaming downloads when data requires immediate revocation.

## 17. Domain Events and Secondary Side Effects

A **domain event** describes something that happened in the domain—such as `DocumentShared`, `InvoiceApproved`, `PaymentSucceeded`. It is not automatically a direct command for every subscriber to take arbitrary actions.

Distinguish:

- **Command:** requests an action; requires verifying who is permitted to request it.
- **Event:** asserts a fact emitted by an authoritative source; consumers must still verify contracts, resources, and permissions for any side effects they trigger.
- **Raw message:** transport payload, which never proves authority on its own.

### Avoiding Uncontrolled Event Fan-Out

A `UserProfileViewed` event should not automatically export profiles to CRM, email marketing, and third parties unless explicitly intended and consented. Every subscriber needs:

- Clear owner and responsibility.
- Authorized access to only needed fields.
- Quotas, retries, TTLs, and idempotency.
- Sensitive-data handling policies.
- Trusted source parameters.
- Auditing and disablement switches when needed.

Event-driven architectures scale easily yet readily create **side-effect cascades**: one event triggering many others until effects become unpredictable. Use event taxonomies, correlation IDs, and ownership to stay reviewable.

## 18. Reducing Side Effects from Shared Dependencies

A module calling a shared `saveAndNotify` utility may assume it just saves a record, yet the utility also invalidates caches, sends webhooks, and writes multiple tables.

### Signs of an Overly Broad Abstraction

```ts
async function saveEntity(entity, options = {}) {
  await db.save(entity);
  await indexer.rebuildAll();
  await email.notify(options.recipient);
  await audit.logRawEntity(entity);
}
```

This function lacks action/resource semantics, cannot know whether the caller may send emails or rebuild system-wide indexes, and logs raw entities into audits—risking PII/secret leaks.

### Better-Suited Design

- Mutate aggregate state only via contracted domain/use-case operations.
- Record **secondary intents** in outbox tables or dedicated side-effect gateways.
- Inject only needed capabilities rather than injecting an `AdminEverythingClient` everywhere.
- Route costly/sensitive side effects through dedicated quotas, policies, and execution paths.
- Read-only functions must never silently write business data or publish commands.

Shared libraries are **not inherently bad**. Avoid sharing **privileged permissions and state** that callers do not need, especially across user plane and admin plane.

## 19. Privilege Boundaries for Side Effects

An API displaying data never needs a token capable of deleting buckets or issuing refunds. If it can call an all-purpose client, one API bug easily causes oversized side effects.

### Task-Based Privilege Matrix

| Workload | Permitted Side Effects | Should Not Have |
| --- | --- | --- |
| `documents-read-api` | Minimal access audit; read permitted objects | Write/delete all storage, grant roles |
| `document-sharing-api` | Create scoped share grants; outbox | Email full files anywhere, open public buckets |
| `notification-worker` | Send notifications for valid events | Edit document ACLs, read arbitrary files |
| `payment-intent-service` | Create payment intents | Issue refunds or transfers if unneeded |
| `refund-service` | Issue refunds per approval and limits | Alter IAM roles or read HR data |
| `tenant-export-worker` | Read exact-tenant reports, write private prefix | Export all tenants, access admin exports |
| `operations-migration` | Approved maintenance operations | Reusing migration credentials for runtime APIs |

**Least privilege** limits damage from application bugs. Yet workload privileges **never replace** object-level authorization: a worker permitted to read the reports table must still verify exact job-scoped documents and tenants.

## 20. Resource Exhaustion Is Also a Side Effect

Even without database writes, APIs can cause severe resource side effects:

- `GET /reports?limit=10000000` triggers massive queries.
- `POST /preview` processes files or spawns thousands of thumbnails.
- One simple request triggers `reindexAll`.
- One looping event spawns unbounded jobs.
- One tenant's bulk load starves queues/concurrency for other tenants.

This degrades **availability** and can become DoS.

### Appropriate Controls

1. Bound request sizes/depth, item counts, fan-out, and processing time.
2. Enforce deadlines/timeouts, retry budgets, and backpressure.
3. Enforce quotas per principal/tenant/action, not just IP.
4. Isolate queues/resource pools for privileged jobs or differing SLAs where needed.
5. Constrain pagination and expensive algorithms.
6. Cache carefully, avoiding data/permission leaks from under-scoped keys.
7. Monitor **total cost of side-effect cascades**, not just HTTP endpoint latency.

**Rate limits do not replace authorization.** One unauthorized side-effect request remains a security breach even under every quota.

## 21. Side Effects and Data Minimization

An API may execute the primary mutation properly yet leak data via secondary side effects in logs, queues, emails, or analytics.

For example, `shareDocument` succeeds and sends an email notification, attaching the full sensitive document even though business rules require only notifying that a document was shared.

### Minimizing Secondary Data

| Side-Effect Channel | Minimal Data Possibly Needed | Should Not Carry by Default |
| --- | --- | --- |
| Outbox event | Event ID, aggregate ID, tenant ref, event type | Full raw document or access tokens |
| Email notification | Displayable document title, in-app link | Raw file contents, secrets, long-lived signed URLs |
| Audit | Actor, action, resource, decision, outcome | Unnecessary full request bodies/PII |
| Search index | Indexable permitted fields | `RESTRICTED` out-of-classification fields |
| Metrics | Counts/latency/error codes | User data or credentials in labels |
| Error reports | Error category, correlation ID | SQL params with secrets, raw access tokens |
| Third-party connector | Minimal fields per data contract | Whole objects merely because SDK accepts them |

Inspect read permissions on secondary systems. Data tightly guarded in the primary DB still leaks if written verbatim to a broadly accessible dashboard.

## 22. Securing State Under Concurrent Requests

Minimizing side effects requires **concurrency control**, not just calling policy before a raw write.

Example: two approvers concurrently approve the same invoice, or two users modify `amount` right after approval was checked.

### TOCTOU

**Time-of-check to time-of-use** is the gap between checking permissions/state and persisting changes. During that gap, the resource may change tenant, status, or version.

### Defenses

- Locks/transactions when reading conditions and updating within the same database.
- Versions/ETags and conditional updates.
- Unique constraints on grants or idempotency keys.
- Binding approvals to exact data versions.
- State-machine reconciliation for out-of-transaction side effects.
- Never "retry until it works" by dropping predicates.

### Versioned Approval Example

```sql
UPDATE invoices
SET status = 'APPROVED',
    approved_by = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND version = $3
  AND status = 'SUBMITTED'
RETURNING id, version;
```

**SQL alone does not prove `$4` is allowed to approve.** Prior to running it, the use case must verify principal/approval/SoD on authoritative data. If state or version changed, re-evaluate rather than trusting stale snapshots.

## 23. "Read" Privileges Should Not Carry "Write" Capabilities

Under-encapsulated designs inject the same `DbAdminClient` into both readers and writers. `getDocument` does not intend to write grants, yet its code could do so if exploited.

Design dependencies around capabilities:

```ts
interface DocumentReader {
  findScoped(id: string, tenantId: string): Promise<DocumentMeta | null>;
}

interface ShareGrantWriter {
  insertAuthorized(grant: AuthorizedGrant): Promise<void>;
}

interface OutboxWriter {
  append(event: DomainEvent): Promise<void>;
}

// Read-only use case receives only DocumentReader.
// Share use case receives reader, policy, writer, and appropriate unit-of-work.
```

This **reduces misuse mistakes** at the code level. Yet TypeScript interfaces do not enforce runtime isolation. To limit blast radius if a process is compromised, enforce DB/IAM roles and runtime boundaries rather than relying solely on TypeScript `private` or non-exported symbols.

## 24. When Should Side Effects Be Split into Separate Operations?

Not every action belongs inside one request. Split when:

- Actions require **different permissions**, e.g., `invoice.approve` vs. `payment.capture`.
- Side effects are **irreversible** or require separate approval.
- One step has **broad impact**, e.g., tenant-wide export.
- Execution is long-running, timeout-prone, and needs retries/tracking.
- Recipients occupy different trust levels, e.g., third-party integrations.
- Side effects are convenience-only and need not stay synchronous with the primary mutation.
- Idempotency, retention, or quota semantics differ.

### When to Keep Within One Use Case

When changes **must stay consistent together** by business rules and can sit inside an appropriate transaction/aggregate—such as creating a grant alongside mandatory audit/outbox entries. Splitting them into two client-invoked APIs risks hazardous intermediate states.

**Never split solely to achieve "one line per method."** Good boundaries yield clear contracts, protect permissions, and curb uncontrolled side effects.

## 25. Sample ADR: Redesigning the Document-Sharing API

```text
Decision:
  Eliminate unintended side effects in the ShareDocument API.

Context:
  API currently sends email before authorization, reads files via
  client-supplied storage keys, and runs broad reindexing. Retries can
  send duplicate emails.

Invariants:
  Only actors permitted to share may create grants.
  Grants match exact document/recipient/permission and state.
  Denied requests leak no file bytes and send no notifications.
  Retries never multiply grants or unwanted notifications.
  Storage objects remain private.

Decision:
  - Controllers only parse/authenticate and call ShareDocument use case.
  - Use case verifies actor, resource, tenant, and recipient.
  - Domain computes transitions without performing network I/O directly.
  - DB commits grant + audit + outbox in one transaction.
  - Separate worker handles notifications under low-privilege identity.
  - Idempotency keys/unique constraints and inbox/dedup where needed.
  - Emails carry minimal notice, never attaching documents.
  - Remove legacy paths accessing raw storage or emailing pre-policy.
  - Never fail-open on policy or DB errors.

Trade-offs:
  Adds outbox, workers, processing states, and monitoring.
  In return, prevents pre-authz data leaks, curbs duplicate side effects,
  and clarifies failure modes.

Acceptance tests:
  Wrong tenant, wrong permission, RESTRICTED document, retries, crashes,
  email provider timeouts, duplicate events, direct storage access.
  Zero unauthorized side effects; valid flows continue working.
```

ADRs must document **residual risks**—for example, delayed notifications, occasional duplicates when providers lack idempotency, or issued download URLs valid within their TTL. Never describe eventual consistency as a system-wide transaction.

## 26. API Side-Effect Test Matrix

| Scenario | Outcomes to Verify |
| --- | --- |
| User A shares D1 with valid permission | Exactly one valid grant, outbox, and notification per contract |
| User A requests sharing D1 with wrong action/permission | Zero grants, emails, or unauthorized links |
| User A references tenant B document | Zero bytes or notifications for B |
| User passes B's `storageKey` | Backend never uses raw key to send files |
| Document `RESTRICTED` | Domain blocks before side effects |
| Document changes state during mutation | Conditional write/transaction blocks stale update |
| Policy timeout | Creates no grants and sends no data-bearing emails |
| Two requests with same idempotency key and payload | Business outcome not duplicated |
| Same key with different payload | Conflict detected; never merges wrong actions |
| Client retries after DB commit yet dropped response | Returns or resolves completed operation |
| Outbox publishes duplicate event | Consumer blocks duplicate side effects per contract |
| Email provider times out after sending | Unknown/reconcile state; no unbounded blind retries |
| Worker receives forged message | Ignores payload authority; sends no unauthorized data/capabilities |
| User reads document via `GET` | Never auto-approves, deletes, or shares |
| Reporting API receives huge limit | Quotas/pagination cap resource cost |
| User A tries fetching B's signed URL | Never issued unauthorized URLs |
| Signed URL expired | Download capability revoked per contract |
| Notification worker uses DB credential to insert grants | Denied by DB/IAM |
| Admin tool accesses raw storage bypassing permissions | Blocked by IAM/workflow boundaries |
| Logs after failed request | No unnecessary tokens, plaintext, or PII |
| Export job cancelled while running | No further out-of-state side effects; reconciled |
| Payment operation times out | Blind retries do not emit duplicate charges |
| Valid flow after outbox split | Responses, state, and intentional side effects remain correct |

### Given–When–Then

```gherkin
Scenario: Authorization must precede sensitive side effects
  Given user A lacks document.share on document D
  When A requests sharing D with user B
  Then the system denies the request
  And no share grant is created
  And no unauthorized email, file, or capability is issued

Scenario: Retries do not create two distinct grants
  Given a share request already committed with operationId O
  When the client resends the same request with the same idempotency key
  Then the system creates no second out-of-contract grant
  And returns or resolves the outcome of operation O

Scenario: Duplicate events do not multiply notifications indefinitely
  Given event E for a valid grant was already processed by the worker
  When the broker redelivers E
  Then the worker checks state/deduplication
  And produces no out-of-contract duplicate side effect

Scenario: Domain invariants hold when state changes
  Given document D has version V and state ACTIVE
  And another transaction changed D to RESTRICTED
  When a share targeting version V commits
  Then the system creates no invariant-breaking grant
  And handles conflict or rechecks properly

Scenario: GET never triggers business write actions
  Given actor A has only read permission on report R
  When A calls GET /reports/R repeatedly
  Then the system creates no payment commands or new grants
  And only defined operational side effects may occur

Scenario: Third-party failures are not treated as success
  Given payment provider timed out after service sent a request
  When the client retries
  Then the system reuses the same attempt/idempotency per contract
  And neither assumes payment succeeded nor assumes it never happened
```

For negative tests, **verifying a `403` response is insufficient**. Inspect databases, queues/outbox, email sandboxes, object storage, payment sandboxes, and audits—because side effects may already have fired before the HTTP handler returned an error.

## 27. Testing Across Layers

### Unit Tests: Verifying I/O-Free Rules

- `planShare` rejects locked documents.
- Policies return `DENY` for mismatched actor/action/resource.
- Domain forbids `FINALIZED → DRAFT` against contract.
- Idempotency fingerprints distinguish differing payloads.
- State machines handle duplicate and out-of-order events.

### Integration Tests: Verifying Transactions and Adapters

- Grants, audits, and outbox commit or roll back atomically in transactions.
- Unique keys/conditional updates hold under concurrent requests.
- Notification worker's DB role cannot edit grants.
- Queue broker ACLs prevent out-of-scope producers from publishing.
- Storage stays private and object keys never come from clients.
- Provider adapters call configured hosts/credentials and handle timeouts cleanly.

### End-to-End/Security Tests: Checking Bypass Paths

- REST and GraphQL enforce identical permission contracts.
- CLIs/workers/admin tools cannot invoke raw operations to skip policy.
- Wrong tenants fail even when knowing object IDs.
- DLQ replays never revive unauthorized tasks.
- Outbox/notification failures do not corrupt primary mutations.
- Revoked users receive no new capabilities beyond contract.
- Simulating a compromised workload shows IAM/data scope constrains impact.

### Side-Effect Reliability Tests

Intentionally inject crashes at:

```text
A. Before DB commit.
B. After DB commit, before HTTP response.
C. After publishing event, before marking published.
D. After provider side effect, before recording result.
E. Before worker acks message.
F. When permissions/tenant/state change while job waits.
```

Every point requires a **safe outcome, retry mechanism, or reconciliation state**. Not every case must succeed instantly; the requirement is never causing unauthorized actions or uncontrolled duplication.

## 28. Observability and Explainability of Side Effects

An API with multiple side effects is hard to debug if logs show only `HTTP 200` or `HTTP 500`. Correlate operations with:

| Field | Purpose |
| --- | --- |
| `requestId` / `traceId` | Links entry points and services |
| `actorId` / `workloadIdentity` | Who initiated, who executed |
| `tenantId` / `resourceId` | Minimal scope of impact |
| `action` / `operationId` | Business intent, idempotency |
| `decision` | Sourced authorization result |
| `transactionId` / `aggregateVersion` | Commit and concurrency state |
| `eventId` / `jobId` | Tracks outbox, queues, workers |
| `externalAttemptId` | Reconciles partner-side effects |
| `outcome` | Succeeded, denied, pending, failed, unknown |
| `retryCount` | Detects amplification or persistent failures |

Never log raw access tokens, secrets, signed URLs, document plaintexts, or unneeded PII. Observability is itself a **data-bearing side effect**, requiring access controls and retention limits.

### Do Not Confuse "Published" with "Processed"

Publishing `DocumentShared` does not mean the email was sent. Returning `202 Accepted` does not mean the export finished. Expose clear states:

- `ACCEPTED`: request received with durable state.
- `PENDING`: side effect not yet confirmed complete.
- `SUCCEEDED`: success conditions per contract met.
- `FAILED`: cannot complete per contract, with diagnostic context.
- `UNKNOWN/RECONCILE`: external effect may have occurred yet remains unverified.

Pick exact names to fit the system, yet **never use fake success to hide indeterminate states**.

## 29. Process for Refactoring APIs with Excessive Side Effects

### Step 1 — Map Side Effects

For each endpoint, list every mutation, publish, network call, file/cache/index write, token issuance, and audit. Include effects buried in shared libraries and callbacks.

### Step 2 — Classify by Responsibility and Risk

Identify primary, secondary, operational, and out-of-contract effects. For each, note actor, resource scope, dependencies, rollback feasibility, data sensitivity, and owner.

### Step 3 — Write Security Invariants

For example, "Never send D1 contents to a recipient unless the actor has share authority" and "Never duplicate a refund attempt on timeout." Invariants must be testable after requests finish.

### Step 4 — Design Purposeful APIs

Separate reads from meaningful mutations; replace generic `execute` with action-specific operations. Never pass raw privileges or `skipAuth` flags from clients.

### Step 5 — Separate Decisions from Effects

Move pure business logic into domain functions; use cases handle authentication, authorization, commits, outbox writes, or integration orchestration.

### Step 6 — Bound Capabilities and Transaction Boundaries

Shrink IAM/DB/queue/storage privileges per workload. Enforce transactions/uniqueness/versions/leases at proper boundaries; never rely on in-memory locks in multi-instance setups.

### Step 7 — Implement Idempotency, Retries, and Reconciliation

Distinguish transient failures, permission errors, and unknown outcomes. Pick keys/operation states matching the action; avoid infinite retries or minting fresh keys per retry.

### Step 8 — Remove Legacy Paths Causing Out-of-Contract Effects

Migrate REST, GraphQL, CLIs, workers, and ops tools onto secure use cases; revoke old credentials and remove unneeded raw endpoints. Do not just add a shiny facade while leaving old routes open.

### Step 9 — Test and Monitor Pre/Post Rollout

Run positive/negative, fault-injection, concurrency, replay, cross-tenant, and side-effect verification tests. Monitor queues, outbound calls, logs, and counts of unknown-outcome operations.

## 30. Misconceptions to Avoid

**"Minimizing side effects means never writing to the database."** Valid mutating APIs must alter state. What must be controlled is authorization, scope, multiplicity, and timing.

**"Clean architecture makes it automatically safe."** Layers and interfaces only organize code. Exposing raw adapters or all-powerful credentials still leaves bypasses.

**"`GET` never has side effects."** Servers may write audits/metrics, yet must never embed intentional business mutations like capturing payments inside `GET`.

**"Transactions roll back emails too."** DB transactions cannot undo requests already processed by external partners.

**"Outbox guarantees exactly-once delivery."** Publishers/consumers can still redeliver events; idempotency and side-effect reconciliation remain required.

**"Idempotency keys are proof of authorization."** Keys identify repeated requests; they never grant access to resources.

**"If the API returned an error, no side effects happened."** An email or transaction may have fired before the error; model and handle unknown states.

**"All secondary notifications are optional."** Mandatory audits or compliance events must persist consistently; classify rather than dropping all of them.

**"Workers are on an internal network, so messages are trustworthy."** Messages can be forged, replayed, or emitted by compromised producers; workers must verify jobs/scope and run with minimal credentials.

**"Rate limiting solves all side-effect risks."** Even a single unauthorized command is a security breach; quotas only limit volume.

**"TypeScript interfaces prevent calling raw operations."** They provide no runtime security boundary within the same process/credentials; enforce IAM and deployment isolation.

**"When policy fails, let requests run to avoid downtime."** For privileged operations, unverified conditions must never become `ALLOW`.

**"Push every effect onto a queue."** Queues add complexity and eventual consistency; decouple only when scoping, latency, resilience, or isolation benefits justify it under clear contracts.

**"Logging everything is always safer."** Logs can turn into broad copies of PII, tokens, and signed URLs; minimize and restrict read access.

## 31. Scenario Exercises

### Scenario A — Share API Sends Email Before Checking Permissions

A handler emails a document fetched via a client-supplied `storageKey`, and checks `document.share` afterward.

*Task:* identify irreversible side effects, redraw execution order, design a secure operation, and write tests proving no emails/files leave on denial.

### Scenario B — Retries Issue Two Refunds

A provider times out after completing a refund; the backend generates a fresh idempotency key on retry.

*Task:* design a durable `refundAttempt`, stable idempotency key, reconciliation, and `UNKNOWN` state. Explain why an error response does not prove zero side effects.

### Scenario C — `GET` Triggers Exports

`GET /reports/{id}` generates a CSV and sends an email on every call; browser prefetching generates multiple files.

*Task:* separate reading from creating exports; choose intentional APIs, quotas, job states, TTLs, and download permissions.

### Scenario D — Audit Logs Entire Request

A use case checks permissions properly, yet logs the full bearer token and document body.

*Task:* identify data-leak side effects; specify minimal audit fields alongside redaction, retention, and log access controls.

### Scenario E — Export Worker Mixes Tenants

An API creates an export for tenant A; the queue message carries a user-supplied `tenantId`. The worker uses a DB superuser and dumps everything when `all=true`.

*Task:* design trusted job records, scopes, worker identities, rechecks/grants, and tests proving tenant B data is never exported.

### Scenario F — Notification Missing After Commit

A grant commits to DB yet the process crashes before emailing. The team proposes putting the email call inside the DB transaction.

*Task:* compare outbox, notification states, and retries; explain why DB transactions cannot roll back emails.

### Scenario G — Two Concurrent Approvals

Two approvers read the same invoice in `SUBMITTED`. One approves; the second runs a raw update after conditions changed.

*Task:* design conditional updates/versions, SoD, audits, and conflict handling.

### Scenario H — System-Wide Reindexing

Whenever a user edits one document, the service invokes `rebuildAllSearchIndexes` with admin privileges. Concurrent edits take the system down.

*Task:* identify out-of-scope side effects; propose incremental indexing/events with quotas and least-privilege workers.

### Scenario I — Long-Lived Signed URL

A `GET` API returns a one-year signed URL for a confidential document even though the user only views it once.

*Task:* treat capability issuance as a side effect; evaluate TTLs, scopes, revocation, logs, and authenticated streaming alternatives.

### Scenario J — Refactor That Only Renames Functions

A team builds `SecureDocumentService` yet keeps `/internal/raw-object?key=...` open to every service sharing the same token.

*Task:* prove why encapsulation is ineffective; propose removing raw routes, scoping IAM/storage, object-level permissions, and testing from low-privilege services.

## 32. Pre-Deployment API Side-Effect Review Checklist

1. Does every API declare its **primary, secondary, and operational side effects**?
2. Do method names and HTTP semantics accurately match state-mutation intent?
3. Are any business mutations hidden inside `GET`/`HEAD` or `get/find/check` functions?
4. Does each side effect have a clear owner, actor, action, resource, and tenant scope?
5. Could `tenantId`, `ownerId`, `amount`, `storageKey`, or `runAsAdmin` come directly from clients to dictate authority?
6. Are principal and object-level authorization enforced **before sensitive side effects**?
7. Are domain invariants, states, limits, approvals/SoD, and versions enforced at commit time?
8. Could a denied request have already sent an email, created a file, called a partner, or published a job?
9. Are broad dependencies or raw adapters exposed to low-privilege callers?
10. Do DB/IAM/queue/storage credentials for every workload follow least privilege?
11. Are changes requiring consistency grouped into transactions or suitable conditional mechanisms?
12. Do out-of-transaction side effects track state, idempotency, and reconciliation?
13. If publishers/workers crash or redeliver events, can duplicate side effects occur?
14. Are idempotency keys bound to actor, action, resource, payload, and lifetime?
15. Do async jobs specify execution-time identity, scope, expiry, and authorization model?
16. On policy timeout/`INDETERMINATE`, is admin fallback strictly impossible?
17. Do side effects leak data via logs, queues, emails, indexes, caches, or third parties?
18. Are operations minting signed URLs/tokens/grants documented as scoped/TTL-bounded capabilities?
19. Do APIs bound fan-out, quotas, concurrency, and retry budgets to stop resource exhaustion?
20. Can admin tools, CLIs, GraphQL, workers, or DLQs bypass secure operations?
21. When external outcomes are unknown, do responses/operation states report `PENDING`/`UNKNOWN` honestly?
22. Do audits link actor, request, operation, event, job, and external attempt without leaking secrets?
23. Are there fault-injection tests before/after commit, publish, and provider calls?
24. Do negative tests verify **zero unauthorized side effects in DB, storage, queues, and partners**, not just HTTP status?
25. After refactoring, were all legacy paths causing out-of-contract effects removed or moved into dedicated privileged procedures?
26. Does the ADR state latency, eventual consistency, availability trade-offs, and residual risks?

## Key Takeaways

- **Side effects are not something to eliminate at all costs.** What must be eliminated are **hidden, overbroad, unauthorized, inconsistent, or retry-amplified** side effects.
- **Encapsulation** places mutations and sensitive I/O capabilities behind **explicitly contracted operations** rather than letting callers call raw DBs, storage, queues, or providers directly.
- **Check authority before acting:** actor, action, resource, tenant, and state must come from authoritative sources; when policy is indeterminate, never default to `ALLOW`.
- **Distinguish local transactions from external effects.** Outbox, durable state, idempotency, and reconciliation manage uncertainty.
- **Prevent cascading failures:** quotas, fan-out limits, least privilege, data minimization, and worker restrictions shrink blast radius.
- **Reads can also issue capabilities or cause secondary leaks.** Signed URLs, caches, logs, and webhooks belong in the side-effect model.
- **Verify final state:** security cannot be inferred solely from HTTP responses or class diagrams.

When reviewing an API, ask: **"If I send this request twice, if authorization is denied, if the process crashes right after commit, or if a worker receives an old event again, what changes can occur across every system?"** A well-encapsulated API has **precise answers, bounded privileges, and test evidence** for every case.
