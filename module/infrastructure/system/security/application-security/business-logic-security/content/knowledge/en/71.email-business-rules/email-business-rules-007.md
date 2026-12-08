# Email action audit — Tracing Business Actions via Email Links

## 1. Audits Must Explain the Action, Not Just Log a Click

An expense request is approved from an email link. During an investigation, the system must answer: who actually performed it, under what authority, what content was approved, whether the token matched the intended purpose, and whether the decision committed or was merely sent to the server?

A log line `email clicked: success` answers none of those questions. The link opener could be an email scanner, a person forwarded the email, or someone signed into a different account. HTTP 200 might only mean the confirmation page loaded.

In the Email Business Rules chapter of the business logic security module, **email action audit** is the structured recording of evidence across the lifecycle and decisions of actions initiated via email. Auditing helps verify business invariants, object-level permissions, state machines, transactions, and idempotency; it does not replace controls that prevent invalid actions.

After this lesson, learners will be able to:

- Distinguish email delivery evidence, link access, command submission, and business decisions.
- Record the exact actor, permission scope, resource, and confirmed content.
- Persist success evidence consistently with transactions while still recording rejections after rollbacks.
- Link events across retries, outboxes, workers, and external side effects.
- Protect audits against secret leakage, metadata spoofing, and unauthorized modification.

## 2. Distinct Events Must Not All Be Called "Success"

| Event | What Can Be Concluded | What Must Not Be Inferred |
| --- | --- | --- |
| Action ticket issued | System created a narrow right per policy | Recipient received or used the link |
| Provider accepted email | Channel accepted send request per contract | Recipient read or agreed |
| Delivery receipt received | Delivery evidence exists at channel level | The right individual understood the content |
| Action page accessed | A request hit the page | Approval intent or authenticated identity |
| Confirmation command submitted | Server received a change request | Command is valid or committed |
| Permissions and invariants checked | An evaluation outcome occurred | Changes persisted if transaction has not committed |
| Decision committed | Domain accepted and saved decision | All external side effects completed |
| External outcome confirmed | Evidence exists for that external step | Another step also succeeded |

For example, approving an expense request and executing payment are two distinct steps. The approval step's audit must not record `payment_completed` without payment evidence.

Event types need stable semantics. Never let one system use `SUCCESS` for "page displayed" while another uses the same value for "money transferred."

## 3. Audit Invariants for Email Actions

1. Every successful business action requires corresponding evidence matching policy mandates.
2. Committed decision records must remain consistent with the decision, ticket consumption, and result reference.
3. The acting principal comes from an authoritative authentication context, never from client-supplied fields.
4. Ticket, tenant, purpose, and resource in the audit must match the exact object processed.
5. Retries are recognized as retries, not counted as new decisions.
6. Denial records never turn into evidence that the action executed.
7. Audits never contain raw tokens, passwords, OTPs, or session secrets.
8. Permission to read audits does not automatically grant authority to re-execute the action or view all related data.
9. Failing to write mandatory audits must never be handled by skipping logging and proceeding with a risky action.

Audits explain what the system observed and decided. They do not prove the user read every sentence on screen, nor turn caller-submitted claims into trusted truth.

## 4. Principal Model: Who Received, Who Opened, and Who Decided?

### 4.1. Separating Roles in Evidence

| Attribute | Meaning |
| --- | --- |
| `ticketIssuer` | Principal/service authorized to issue the ticket |
| `intendedRecipientSubjectId` | Person selected to receive the notification per policy |
| `ticketBoundSubjectId` | Principal to whom the ticket's authority is bound, if any |
| `authenticatedActorSubjectId` | Person authenticated by the server when submitting the command |
| `onBehalfOfSubjectId` | Represented principal if valid delegation exists |
| `delegationGrantId` | Specific delegation evidence, never inferred from email forwarding |
| `executorServiceId` | Service executing asynchronous steps after command acceptance |

Some flows may not include all roles. For example, a narrow bearer link for a low-risk operation might not authenticate individual identity. In that case, the audit must record the true evidence model rather than labeling the opener as the mailbox owner.

### 4.2. Approval Email Forwarding Example

Manager A receives an expense-approval link and forwards it to B. If the endpoint requires A specifically, B must be rejected when signed in as B. The audit records the actual actor B and the subject-mismatch reason, instead of recording A merely because the ticket holds A's ID.

If the system allows B to approve on A's behalf, a valid delegation grant matching tenant, object, action, and limits is required. The audit preserves actor B, the delegation relationship, and the grant used. Forwarding an email never creates a grant.

In background processing, a service account is the executor. Never replace the initiating actor with the worker's name and lose the request's authority origin; nor equate the worker's broad service permissions with the user's permissions.

## 5. Recording Permission Scope and Decided Content

### 5.1. Questions a Decision Record Must Answer

- What was the exact action: view, verify, reset, accept invitation, or approve?
- Did the ticket match the right purpose, audience, and environment?
- Did the actor hold current permissions on the exact tenant and object?
- Which policy, grant, membership, or delegation revision was evaluated?
- What state and business version was the object in at the decision point?
- Did the decided content match the content bound in the ticket?
- Was the ticket consumed, rejected, expired, or merely returning an old result?

A `role=manager` claim in a token is insufficient to log "current permissions checked." The audit must reflect the mechanism actually used, such as the result from an authoritative grant source and the observed revision.

### 5.2. Preserving Evidence About Content

For an expense request, referencing an immutable snapshot containing amount, currency, beneficiary, and critical conditions may be required. Recording only `expenseId` makes it hard to identify the exact approved version after later edits.

You can store business version, snapshot reference, and a digest of a canonical representation. Digests are useful only when you know which fields they cover, under which algorithm/canonicalization version, and while source data remains preserved per policy.

A digest cannot reconstruct content on its own. Template revision is also insufficient if input data was overwritten. If explaining the confirmation page served by the server is needed, keep necessary references; still, never claim that proves the user read or understood the page.

Never copy entire records, sensitive documents, or payment details into every audit event. Use a minimal dataset and reference an access-controlled evidence store.

## 6. Structured Audit Event Schema

The example below is a conceptual record for a committed approval decision. Identifiers and timestamps are illustrative only.

```json
{
  "auditEventId": "audit-782",
  "schemaVersion": 1,
  "eventType": "EMAIL_ACTION_COMMITTED",
  "recordedAtUtc": "2026-11-22T03:10:12Z",
  "requestId": "request-318",
  "invocationId": "invocation-204",
  "businessOperationId": "operation-91",
  "tenantId": "tenant-1",
  "actor": {
    "authenticatedSubjectId": "manager-17",
    "intendedRecipientSubjectId": "manager-17",
    "executorServiceId": "expense-application"
  },
  "authentication": {
    "evidenceReference": "auth-evidence-42",
    "assurance": "STEP_UP_VERIFIED"
  },
  "ticket": {
    "ticketId": "ticket-63",
    "purpose": "EXPENSE_APPROVE",
    "audience": "approval-ui",
    "generation": 4
  },
  "resource": {
    "type": "expense",
    "id": "expense-91",
    "businessVersionBefore": 12,
    "businessVersionAfter": 13,
    "snapshotReference": "expense-snapshot-91-v12"
  },
  "authorization": {
    "policyRevision": "approval-policy-9",
    "grantRevision": "manager-grant-3",
    "decision": "ALLOW"
  },
  "result": {
    "outcome": "COMMITTED",
    "decisionId": "approval-decision-86",
    "receiptReference": "approval-receipt-86"
  }
}
```

`STEP_UP_VERIFIED` may be recorded only if that condition was actually verified, not because the endpoint is named "secure approval." `evidenceReference` is a safe audit reference, not a session cookie or reusable login credential.

Optional fields such as IP address, device, or user agent are supporting signals with their own sources and trustworthiness. User agents are client-controlled; an IP address does not prove personal identity.

Distinguish the application's `recordedAtUtc` from when a collector receives the event. A timestamp generated inside a transaction is not necessarily the database's exact commit timestamp. The meaning of "committed" comes from the record and the decision existing together only after transaction success.

## 7. Event Taxonomy to Prevent Misinterpretation

An event-type set can include:

| Event Type | Meaning |
| --- | --- |
| `EMAIL_ACTION_TICKET_ISSUED` | Narrow authority issued under a generation/policy |
| `EMAIL_DISPATCH_ACCEPTED` | Provider accepted the email send operation |
| `EMAIL_ACTION_LANDING_REQUESTED` | Action page visited; execution intent not yet asserted |
| `EMAIL_ACTION_SUBMITTED` | Confirmation command submission received |
| `EMAIL_ACTION_DENIED` | Command submission rejected; no accepted effect |
| `EMAIL_ACTION_COMMITTED` | Domain decision and related updates committed |
| `EMAIL_ACTION_RESULT_REPLAYED` | Prior receipt returned for authorized replay |
| `EMAIL_ACTION_TICKET_REVOKED` | Ticket revoked by authoritative decision |
| `EMAIL_ACTION_EXPIRATION_OBSERVED` | System observed ticket expiration |
| `DOMAIN_EFFECT_REQUESTED` | Intent recorded to execute corresponding external step |
| `DOMAIN_EFFECT_CONFIRMED` | Evidence confirming external outcome |
| `DOMAIN_EFFECT_OUTCOME_UNKNOWN` | External effect may have occurred with unknown outcome |

Not every flow needs to store every event type. Select based on control goals and risk while preserving consistent semantics.

For expiration, `expiresAt` is when validity ended per policy; observer jobs may run later. Never record the job's run time as if it were when the ticket first expired.

For rejected requests, use stable reason codes such as `PURPOSE_MISMATCH`, `SUBJECT_MISMATCH`, `RESOURCE_OUT_OF_SCOPE`, `TICKET_EXPIRED`, `BUSINESS_SNAPSHOT_CHANGED`, or `SEPARATION_OF_DUTIES_REQUIRED`. Internal details need not be returned verbatim to callers.

## 8. Writing Success Audits Inside the Business Transaction

### 8.1. Consistency Boundary

For records in the same database:

```text
Transaction:
  lock and verify ticket/resource
  validate scope, current permissions, and invariants
  write business decision
  consume ticket
  store result receipt
  write decision audit and audit outbox
  write domain outbox if applicable
  commit
```

If writing a mandatory audit fails before commit, the transaction must not silently keep the decision while dropping evidence. Policy may require rejecting that action until durable recording is possible.

Do not call a remote collector while holding the transaction and treat the collector's response as guaranteeing two-system commit atomicity. Write local audit and outbox alongside the decision, then ship to the collector using retries and idempotency.

### 8.2. Rejection Audits Need a Separate Path

If authorization checks throw an exception and the transaction rolls back, an audit event written inside that same transaction also rolls back. Therefore, you need a post-rollback rejection recording path or an independent durable mechanism designed for that event class.

The rejection path must use sanitized data. Never copy raw requests containing tokens or passwords into a generic message "for investigation." Nor attach resource/actor from unverified payloads as verified facts.

If the rejection-logging system fails, unauthorized requests must still be blocked. Record the audit failure via a fallback mechanism and defined operational limits; never flip the decision to allow just to avoid missing a log.

## 9. Illustrative Java Flow

This is Java-style pseudocode. Repositories, locks, transactions, and audit sinks are conceptual interfaces to be implemented against real infrastructure.

```java
ApprovalReceipt approveFromEmail(
        VerifiedActor actor,
        String rawToken,
        ServerRequestContext requestContext) {

    try {
        TokenDigest digest = tokens.digestAfterValidation(rawToken);
        TicketReference reference = tickets.findReferenceByDigest(digest);

        return transaction.required(() -> {
            Expense expense = expenses.lockWithinTenant(
                    reference.resourceId(), reference.tenantId());
            ActionTicket ticket = tickets.lockByDigest(digest);

            ticket.requireScope(Purpose.EXPENSE_APPROVE, expense);
            ticket.requireSubject(actor.subjectId());
            authorization.requireCurrentResourceAccess(actor, expense);

            if (ticket.isConsumed()) {
                ApprovalReceipt old = receipts.load(ticket.resultReference());
                authorization.requireCanReadReceipt(actor, old);
                audit.appendResultReplayed(requestContext, actor, ticket, old);
                return old;
            }

            ticket.requireActiveAt(serverClock.instant());
            generations.requireCurrent(ticket);
            AuthorizationEvidence permission =
                    authorization.requireMayApproveNow(actor, expense);
            approvalPolicy.requireAllInvariants(actor, ticket, expense);

            ApprovalDecision decision = expense.approve(actor.subjectId());
            ApprovalReceipt receipt = receipts.store(decision);
            ticket.consumeWithResult(receipt.reference());

            AuditEvent event = audit.appendCommitted(
                    requestContext, actor, ticket, permission,
                    decision, receipt);
            auditOutbox.append(event.id());
            domainOutbox.appendExpenseApproved(decision.id());
            return receipt;
        });
    } catch (EmailActionRejected rejection) {
        // Runs after the transaction above has rolled back, if any.
        denialAudit.recordSeparately(
                requestContext.safeReference(),
                actor.safeAuditIdentity(),
                rejection.safeEvidence(), rejection.reasonCode());
        throw rejection;
    }
}
```

Conditions to maintain during implementation:

- `ServerRequestContext` is created and controlled server-side. Client-sent metadata may only be stored as untrusted, bounded data.
- `requireScope` covers exact purpose, audience, environment, tenant, and object—not merely checking token existence.
- `requireAllInvariants` checks state, snapshot, and separation of duties. Related grants, policies, and generations must be protected against concurrent changes as required.
- `AuthorizationEvidence` reflects checks actually performed, never self-asserted by the client.
- The replay branch creates no new decision. If replay audits must reach a collector, that branch's append/outbox mechanism must also be implemented consistently.
- All rejections map to typed errors with safe data. Infrastructure or programming errors need separate handling rather than being mislabeled as intentional user violations.
- Mandatory audit write failures must be handled per policy; never catch all exceptions and ignore them.

Lock ordering must stay consistent with object editing, revocation, and re-issuance flows. An accurate audit row cannot fix an invariant already broken by a race condition.

## 10. Retries, Request IDs, and Business Operation IDs

### 10.1. Do Not Use One ID for Every Purpose

| Identifier | Scope of Use |
| --- | --- |
| `requestId` / `invocationId` | One specific HTTP request or execution attempt |
| `ticketId` | Narrow authority of an email link |
| `businessOperationId` | One business intent/operation with a stable outcome |
| `decisionId` | Decision recorded by the domain |
| `auditEventId` | One specific audit event, used for deduplication when shipping to collectors |
| `causationId` | Event/command that directly caused this event |
| `providerOperationId` | External side effect requiring tracking and reconciliation |

Two retried requests may have distinct `requestId` values while sharing `businessOperationId` and `decisionId`. A collector receiving the same audit event twice deduplicates by `auditEventId`, whereas two attempts with wrong tokens remain two distinct attempts.

Never deduplicate all audits by `ticketId`, as that hides rejections and replays. Conversely, never count each invocation as a new business action.

### 10.2. Late Outcomes and External Steps

After an approval commits, a worker may execute an external step. On timeout, record `OUTCOME_UNKNOWN` linked to that exact operation rather than editing the approval audit to "did not happen."

When reconciliation confirms success or failure, record new evidence with causal links. Never overwrite history to erase the unknown phase or swap `decisionId` for a new ID merely due to a retry.

## 11. Reconstructing Timelines by Causal Relationships

```mermaid
flowchart LR
    A[Issue ticket] --> B[Request email send]
    B --> C[Access page]
    C --> D[Submit confirmation command]
    D --> E[Denied]
    D --> F[Decision committed]
    F --> G[Retry returns prior receipt]
    F --> H[Worker executes next step]
    H --> I[External outcome confirmed or unknown]
```

The diagram shows possible causal relationships; it does not assert every page visit came from the email or every email was read. A user may open a link multiple times; a scanner may visit before the recipient.

Timestamps across services can drift, and events may arrive at collectors out of order. Also use ticket, operation, decision, causation IDs, and business versions to reconstruct timelines. If an object has a sequence from an authoritative source, specify that sequence's scope rather than turning it into a global ordering across all systems.

To answer "why was this command allowed," join the commit event to grant/policy evidence and the snapshot. To answer "what effects occurred," join forward to domain decisions, outbox, and external results. Sorting log lines by time alone proves neither.

## 12. Protecting Audits from Spoofing, Tampering, and Secret Leakage

### 12.1. Trusting Sources and Write Permissions

The application must generate or verify authoritative IDs, actors, and outcomes. An `X-Actor-Id` header or body `auditOutcome=APPROVED` must never dictate evidence contents.

Bound free-form fields, control characters, and lengths so user input cannot forge log structures. Prefer schema-enforced events over uncontrolled string concatenation.

Permissions to append audits, read audits, and administer audit stores should be separated appropriately. Avoid letting routine operational credentials arbitrarily delete or alter history. Monitor key administrative and export actions themselves.

### 12.2. Append-Only Design and Tamper Detection

An append-only model preserves original events; corrections happen via linked compensating/correction events. Tamper-evident storage or integrity verification can increase detection of changes, provided permissions, trust roots, and operations are genuinely enforced.

A hash chain alone does not prove every required event was written, nor who actually performed an action. If a privileged party can rewrite both all data and verification roots, integrity promises must be re-evaluated.

### 12.3. Protecting Secrets Across Every Logging Layer

Do not inspect only the audit table. URL tokens can appear in reverse proxy logs, traces, analytics tools, error messages, or support exports.

Never store raw tokens, OTPs, new passwords, session cookies, or still-active capability links. Use ticket IDs and evidence references for investigations. Network info, device info, and snapshot data also require scoped read permissions and retention limits.

When using synthetic data to reproduce incidents, never copy live production links into tests or ops chats. Audits must never become a source for harvesting capabilities to replay actions.

## 13. Audit Outages and Reconciliation Capability

### 13.1. Remote Collector Outage

If policy permits local durable storage within the transaction, temporary collector outages can be absorbed via outbox and retries. Monitor backlog size, oldest event age, storage capacity, and data-loss risk; never keep running unbounded when local storage nears exhaustion.

If mandatory evidence for a risky action cannot be stored, block before the effect or enter a pending state per design. A collector outage grants no authority to skip checks or write fake "audit succeeded" entries.

### 13.2. Denial Traffic and Capacity Limits

A token-guessing wave can generate large volumes of denial events. Appropriate intake and rate-limiting mechanisms are needed so auditing does not become a system-wide resource-exhaustion vector.

Some low-risk technical signals may be aggregated or sampled per policy, but this must never become the default for evidence of sensitive committed decisions. Coverage, event types, and bounds must be explicit; never silently drop data and claim complete audits.

### 13.3. Reconciling Against Business Sources

Check periodically or during incidents:

- Does every committed domain decision have a linked audit and receipt?
- Does every consumed ticket have a valid result reference?
- Does every `COMMITTED` audit have a corresponding domain decision?
- How far has the outbox shipped to the collector, and are events duplicated or missing?
- Do unknown external steps have reconciliation outcomes or assigned owners?

Reconciliation must respect the taxonomy: valid `DENIED` events have no domain-mutation decision. Never flag them as orphaned records merely because no approval exists.

## 14. Reading Audits, Exporting, and Authorized Investigation

Audits can contain financial history, organizational relationships, and security signals. Permission to view a single request does not implicitly permit viewing the entire tenant's audit log or exporting account recovery data.

Separate permissions by tenant, investigative purpose, event class, and data sensitivity. Operations staff may see only error codes and references; authorized investigators may access snapshots or authentication evidence.

Having once been an approver does not automatically decide future history-read access. Audit policy must govern current read permissions rather than treating past action authority or a used ticket as a read credential.

Queries and exports also require data controls, bounds, and auditing. Never generate public download links containing full records or include still-valid tokens in investigative bundles.

A typical investigation flow:

1. Start from the business operation/decision, never using raw tokens as chat keys.
2. Identify the actual actor, ticket, purpose, and tenant.
3. Compare the snapshot against the approved content.
4. Check permissions, policy, and state at the decision point.
5. Distinguish the initial request, retries, replays, and external execution steps.
6. Reconcile domain results with outbox, collector, and external evidence.
7. Document conclusions alongside evidence limits without inferring reading/consent from delivery receipts.

## 15. Testing Audits with Logic-Abuse Scenarios

| Scenario | Result to Prove |
| --- | --- |
| Valid approval | Decision, ticket, receipt, and audit commit together |
| Mandatory audit write fails before commit | No business decision commits without evidence |
| Permission check denied then rollback | Rejection recording path still works; never logged as executed |
| Collector down while local store eligible | Evidence remains durable; outbox retries and backlog alerts fire |
| Provider reports email delivered | No approval audit appears from receipt alone |
| Email scanner sends GET to link | Logged only as access per policy; no user decision recorded |
| Someone else uses forwarded link | Actor is actual authenticated user, not attributed to mail recipient |
| Client spoofs actor, tenant, or outcome | Metadata does not overwrite server-verified facts |
| Validly signed token with wrong purpose | Rejected with reason code; no domain mutation |
| Request amount edited before confirmation | Evidence reflects mismatch; old ticket cannot approve new snapshot |
| Lost role or separation-of-duties violation | Audit reflects current checks and denial outcome |
| Two concurrent requests with same ticket | One decision; invocations/replays remain distinguishable |
| Response lost after commit then retry | Returns old receipt per current permissions; no new decision added |
| Collector receives duplicate audit event | One logical event per event ID; decision count unchanged |
| Two failed attempts on same ticket | Not deduplicated into losing an attempt merely due to shared ticket ID |
| Post-approval execution worker | Keeps initiating actor and executor distinct, linked to same operation |
| External side effect times out | Audit records unknown outcome without claiming definitive success or failure |
| Logs/exports inspected for secrets | No raw tokens, OTPs, passwords, or reusable cookies |
| User without cross-tenant audit permission | Cannot read out-of-scope history or snapshots |
| Events arrive at collector out of order | Timeline still reconstructible via causal links and versions |

Inspect the database, outbox, and collector—not merely whether a logger function was called. A mocked logger returning success does not prove atomic commit or crash survival.

Contention tests must cover tickets, permissions, and related resources. After each test, compare actual domain decision count, audit outcomes, and ticket state to catch cases where logs look right while the domain mutated wrongly.

## 16. Implementation Checklist

- [ ] Taxonomy distinguishes email sending, link opening, command submission, denial, commit, and external outcomes.
- [ ] Authenticated actor, mail recipient, ticket-bound subject, and executor are represented accurately by role.
- [ ] Audits capture purpose, tenant, resource, and the permission/policy revisions actually checked.
- [ ] Evidence exists for the confirmed content and business version.
- [ ] Sensitive decisions and mandatory audits persist consistently.
- [ ] Rejections have a recording path that survives transaction rollbacks.
- [ ] Request IDs, operation IDs, and audit event IDs each serve their proper purpose.
- [ ] Retries/replays create no extra decisions and do not drop trackable attempts.
- [ ] Client-asserted data never becomes an authoritative actor or outcome.
- [ ] Audit stores have appropriate read/write/admin segregation and integrity controls.
- [ ] Every logging/export layer avoids raw tokens and authentication secrets.
- [ ] Backlog alerting, domain reconciliation, and crash/rollback/collector-outage tests exist.

Email-action audits are valuable when they connect identity, permission scope, confirmed content, and the durable outcome of a single business intent. That evidence must faithfully reflect what the system knew and executed while keeping a clear boundary between an opened email, a submitted command, and a decision genuinely authorized to commit.
