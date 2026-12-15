# Approval request creation

## 1. What is a recovery approval request?

When a user loses their password, MFA device, or last passkey, the system may require an approval step before allowing authentication methods to be changed. That step begins by creating an **approval request**: a record proposing the review of a specific set of recovery actions, based on the context and evidence recorded by the system.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, request creation must serve secure recovery: scoping the proposed changes, linking the correct account and case, providing sufficient grounds for reviewers, and preventing tampering and abuse.

**Creating an approval request does not mean recovery has been approved.** Nor does it grant a full login session, automatically change the password, remove MFA, or turn a new email address provided by the requester into a trusted address.

For example: Mai loses the phone holding her MFA. After completing evidence collection steps through an authorized support channel, the case becomes eligible to move to the review team. The system creates a request proposing MFA replacement within a defined scope. Only when both the review and subsequent execution conditions pass can the system permit the corresponding operation.

What needs to be designed here is **how to create the right record for review**, rather than bundling record creation, decision-making, and credential changes into a single button.

## 2. Actors, objects, and authority boundaries

A workflow typically involves the following entities:

| Entity | Role | Must not be inferred |
|---|---|---|
| `RecoveryCase` | Record of a recovery process | Knowing the case ID does not prove ownership of the account |
| Submitter | User in a restricted recovery session, staff member, or authorized service | Being allowed to create a request does not mean being allowed to self-approve |
| Target account | Account affected if recovery completes | Must not be taken arbitrarily from an email or `accountId` in the body |
| `ApprovalRequest` | Proposal with scope, version, and expiration | Existence of a request is not a login capability |
| Approver | Principal permitted by policy to review | Must not be chosen arbitrarily from a new contact address |
| Evidence | Data or assessment results related to the case | An uploaded file does not automatically become verified evidence |
| Post-approval recovery capability | Restricted capability to perform an accepted action | Must be issued and controlled separately in a later step |

In a multi-tenant or multi-organization system, all bindings must stay within the proper tenant scope. A staff member with privileges in organization A must not create or route a request for organization B merely because they know an identifier.

The identity of the submitter, the identity of the account owner, and the identity of the approver are three distinct concerns. Authenticating a staff member's session only verifies who is operating the support tool; it does not replace verifying authority over the account to be recovered.

## 3. Preconditions before creating a request

Not every newly opened case should automatically enter the approval queue. The system must define eligibility conditions for submitting a proposal per recovery route.

Typical checks include:

1. The caller is authorized to access and submit a review proposal for the specific case.
2. The case is in a state that allows submitting a proposal, and has not been cancelled, expired, or closed.
3. The target account has been bound to the case by the backend through an appropriate workflow.
4. Mandatory evidence collection or verification steps for this route have been completed.
5. Risk assessment and evidence are still sufficiently fresh to be submitted for review.
6. The requested set of actions falls within the scope permitted by policy.
7. A review route with authorized approvers has been identified.
8. There is no active request conflicting with the same review round.
9. Anti-abuse rate limits for submitting proposals have not been exceeded.

"Eligible to submit for review" differs from "eligible for recovery." There are cases where a specialized team must inspect evidence that cannot be automatically concluded. In such cases, the request must explicitly record the result as unestablished, rather than misrepresenting ownership as proven.

If the risk assessment service does not respond, do not substitute a default "safe" result. The system can defer request creation or transition to a policy-permitted incident-handling path. Whichever option is chosen, an infrastructure failure must never generate recovery capability on its own.

## 4. What exact actions should be proposed?

An overly broad request like "recover entire account" leaves reviewers unsure of what they are authorizing. The scope must be expressed as explicit operations, for example:

```text
RESET_PASSWORD
REPLACE_MFA_ENROLLMENT
REGISTER_REPLACEMENT_PASSKEY
```

These are illustrative names. Policy may require splitting them into separate requests if the risk or authorized approvers differ. Never assume that being allowed to reset a password also grants removing MFA, changing the email, and revoking all sessions.

A proposal must bind at least:

- The applicable account and case.
- The set of proposed actions.
- Mandatory preconditions before execution.
- The destination or method for receiving the recovery capability, if the action requires that element.
- A proposal revision to uniquely identify the exact content under review.
- An expiration time until which the proposal can still be reviewed.

If the requester adds an email change operation after the request has already been submitted, that is a material change in content. Do not silently mutate the pending payload so that a later "Approve" click applies to the new scope. The old request must be cancelled or superseded by a new revision according to policy, preserving history.

Similarly, a new destination address must have a clear status. "Proven control of the new mailbox" does not mean "proven ownership of the old account." Both conclusions must be stored and used separately.

## 5. Context snapshot at review submission

If a request only points to a mutable case, reviewers may read different data from what existed at submission time. To prevent this, store a **proposal snapshot** or reference immutable versions of the underlying data.

An illustrative structure:

```json
{
  "requestId": "ar_example_521",
  "caseId": "rc_example_104",
  "proposalRevision": 3,
  "state": "PENDING_REVIEW",
  "requestedActions": ["RESET_PASSWORD"],
  "evidenceAssessmentRef": "assessment_example_902_v2",
  "riskAssessmentRef": "risk_example_637_v4",
  "policyVersion": "recovery-policy-example-v5",
  "approverRouteRef": "route_example_support_senior_v2",
  "deliveryBindingRef": "binding_example_118_v1",
  "createdByRef": "actor_example_260",
  "createdAt": "2030-01-10T08:00:00Z",
  "expiresAt": "2030-01-10T08:30:00Z"
}
```

The timestamps and duration above only illustrate structure; they are not a recommendation to use a 30-minute expiration for every system.

References must resolve to data whose meaning for the request cannot change when new data is added to the case. You can store a small snapshot directly or reference an assessment with an immutable version. Simply storing an `assessmentId` pointing to a record that is overwritten in place is insufficient.

Do not copy passwords, OTPs, recovery codes, full tokens, or identity document images into the proposal payload. Reviewers need assessment results and evidence references according to their granted permissions, not all of the user's secrets.

A snapshot provides traceability of what was proposed, but does not freeze validity forever. Before review and at execution time, the system must still check whether the case has been cancelled, the account has changed authentication factors, or risk has changed.

## 6. Selecting the approval route and approvers

The approval route must be derived from server-side policy: account type, proposed action, risk level, tenant, and authorization model. Do not take an `approverIds` list or approver emails directly from the user's request.

Depending on the product, the route may be:

- A support group authorized for the corresponding recovery type.
- A specialized risk review team.
- An organization administrator permitted to handle accounts within their management scope.
- A pre-established contact or delegate according to the product model.

Not every product supports all of the routes above. If no valid route exists, keep the case in an appropriate state and report the processing limitation. Do not fall back to using the submitter as the default approver just so the request can be created.

If policy requires separation between submitter and approver, check it at routing time and check it again when receiving a decision. Group membership can change after a request is created; the stored list serves traceability and does not automatically guarantee current authority.

A new email entered by the requester must not become a "trusted person" in the very request requiring verification. Changing the list of authorized delegates must be a separate workflow with appropriate authority.

## 7. Request creation state vs. notification delivery state

The business state of the proposal should be separated from email or notification delivery state:

| Data | Example | Meaning |
|---|---|---|
| Request state | `PENDING_REVIEW` | Proposal recorded; no final decision yet |
| Notification state | `QUEUED`, `SENT`, `FAILED` | Progress of delivering notification to authorized reviewers |
| Case state | `AWAITING_APPROVAL` | Case is waiting on a specific review round |
| Recovery execution state | Not yet granted | Credential changes are not yet permitted |

A request may already be created successfully while the email has not yet been sent. In that case, retry sending the notification using the same request; do not create a new request after every SMTP error.

For designs requiring asynchronous routing, a separate state such as `PENDING_ROUTING` can be used before `PENDING_REVIEW`. The limits of that state must be explicitly specified, along with handling for unroutable cases. Do not display "awaiting approval" if the record has not yet reached any valid route.

High-level flow:

```mermaid
sequenceDiagram
    participant U as Authorized Submitter
    participant A as Recovery API
    participant P as Policy & Assessment
    participant D as Database
    participant N as Notification Worker
    U->>A: Create approval request for case
    A->>A: Authenticate, authorize, validate input
    A->>P: Determine eligibility, scope, and review route
    P-->>A: Versioned result
    A->>D: Transaction: create request, update case, write outbox
    D-->>A: Commit succeeded
    A-->>U: Recorded, pending review
    N->>D: Read outbox events
    N->>N: Send deduplicated notification
```

## 8. Proposal creation API design

An illustrative API over an established recovery channel:

```http
POST /recovery-cases/rc_example_104/approval-requests
Content-Type: application/json
Idempotency-Key: create-approval-example-248

{
  "proposalRevision": 3,
  "requestedActions": ["RESET_PASSWORD"],
  "deliveryBindingRef": "binding_example_118_v1"
}
```

Authentication credentials for the recovery session or staff session are passed via the mechanism deployed for that channel; the example omits those details. A recovery session only holds restricted permissions for the specific case and required operations.

The server must not trust values in the body merely because they are well-formed:

- `proposalRevision` must match the current revision of the case.
- `requestedActions` must be a policy-allowed subset, size-bounded, and free of unsupported values.
- `deliveryBindingRef` must belong to the case, match the intended purpose and version, and must not reference someone else's case.
- Tenant, target account, evidence outcomes, risk level, and approval route are determined from authoritative server sources.

A response to a caller authorized for the case might be:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "requestId": "ar_example_521",
  "state": "PENDING_REVIEW",
  "message": "Proposal has been recorded and is awaiting review."
}
```

Here, `202 Accepted` indicates that review processing is ongoing, not that recovery capability is confirmed. Other systems may use `201 Created` if the API contract emphasizes that a resource was created; choose one and document it consistently.

Public APIs must not use detailed responses to leak whether an account exists, which approvers are assigned, or which authentication methods are registered. Even for a session authorized for the case, returned detail must remain bounded by that authorization.

If cookies are used for authentication, state-changing endpoints require appropriate anti-CSRF protection. Do not allow creating a proposal via a GET URL merely for convenience in embedding it in an email.

## 9. Creating a request in a controlled transaction

A resilient creation flow can execute in the following order:

1. Validate the session, case authorization, and input structure.
2. Check rate limits using appropriate signals.
3. Canonicalize the action set and derive a payload fingerprint for idempotency.
4. Retrieve policy, assessment, and approval route results from authoritative sources.
5. Start a transaction, and re-verify case version and state.
6. Record or claim ownership of the idempotency key within the allowed scope.
7. Create the request with the proposal content, expiration, and versioned references.
8. Bind the active request to the case, updating case state if required by the contract.
9. Write audit and outbox events in the same transaction.
10. Commit and return the result; deliver notifications in a separate step.

Do not hold database locks too long while waiting on an external service. Assessments can be gathered before the transaction, then checked for version, validity, and freshness at commit time. If context changed in between, re-fetch assessments or require resubmission; never force-commit stale results.

Example of a conditional case update:

```sql
UPDATE recovery_case
SET state = 'AWAITING_APPROVAL',
    active_approval_request_id = :request_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :case_id
  AND state = 'ELIGIBLE_FOR_APPROVAL_REQUEST'
  AND proposal_revision = :proposal_revision
  AND version = :expected_case_version
  AND active_approval_request_id IS NULL;
```

State names are illustrative. If exactly one row is not updated, the creation transaction must abort or transition to a clearly defined duplicate-handling branch. Never leave an orphaned request existing as though it had been successfully bound to the case.

In designs where the case references the request and the request references the case, order operations alongside appropriate foreign key constraints—for instance, inserting the request first and then updating the case within the same transaction. Any failure in the sequence must roll back all related writes.

If two requests arrive concurrently with two different idempotency keys, conditional checks or data constraints must still prevent two active review rounds for the same proposal. HTTP idempotency does not replace business-domain concurrency control.

## 10. Illustrative proposal construction in Java

The following snippet only illustrates constructing a request from backend-validated context. It does not replace authorization, transaction, idempotency, or route-selection layers.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class ApprovalRequestFactory {
    public enum Action {
        RESET_PASSWORD,
        REPLACE_MFA_ENROLLMENT,
        REGISTER_REPLACEMENT_PASSKEY
    }

    public record ValidatedContext(
        UUID tenantId,
        UUID caseId,
        UUID accountId,
        UUID submittedBy,
        long proposalRevision,
        Set<Action> actions,
        String evidenceAssessmentVersionRef,
        String riskAssessmentVersionRef,
        String policyVersion,
        String approverRouteVersionRef
    ) {}

    public record PendingRequest(
        UUID requestId,
        UUID tenantId,
        UUID caseId,
        UUID accountId,
        UUID submittedBy,
        long proposalRevision,
        Set<Action> actions,
        String evidenceAssessmentVersionRef,
        String riskAssessmentVersionRef,
        String policyVersion,
        String approverRouteVersionRef,
        Instant createdAt,
        Instant expiresAt
    ) {}

    private final Clock clock;

    public ApprovalRequestFactory(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public PendingRequest create(
            ValidatedContext context,
            Duration policyTtl,
            Instant contextValidUntil) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(policyTtl);
        Objects.requireNonNull(contextValidUntil);
        Objects.requireNonNull(context.tenantId());
        Objects.requireNonNull(context.caseId());
        Objects.requireNonNull(context.accountId());
        Objects.requireNonNull(context.submittedBy());
        Objects.requireNonNull(context.actions());
        requireText(context.evidenceAssessmentVersionRef());
        requireText(context.riskAssessmentVersionRef());
        requireText(context.policyVersion());
        requireText(context.approverRouteVersionRef());

        if (context.proposalRevision() <= 0
                || context.actions().isEmpty()
                || policyTtl.isZero()
                || policyTtl.isNegative()) {
            throw new IllegalArgumentException("Invalid proposal context");
        }

        Instant now = clock.instant();
        Instant policyExpiry = now.plus(policyTtl);
        Instant expiresAt = policyExpiry.isBefore(contextValidUntil)
            ? policyExpiry : contextValidUntil;

        if (!expiresAt.isAfter(now)) {
            throw new IllegalStateException("Proposal context expired");
        }

        return new PendingRequest(
            UUID.randomUUID(),
            context.tenantId(),
            context.caseId(),
            context.accountId(),
            context.submittedBy(),
            context.proposalRevision(),
            Set.copyOf(context.actions()),
            context.evidenceAssessmentVersionRef(),
            context.riskAssessmentVersionRef(),
            context.policyVersion(),
            context.approverRouteVersionRef(),
            now,
            expiresAt
        );
    }

    private static void requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing version reference");
        }
    }
}
```

`ValidatedContext` must be assembled from server data that has already been authorized and evaluated. The record name does not create a security guarantee; never bind this record directly from user-submitted JSON.

`contextValidUntil` represents the earliest validity limit of the context required when creating a proposal under policy—for example, taking the shorter of the proposal TTL and the remaining validity of the context. If a piece of evidence must be refreshed at review time, the later step must still check that condition rather than relying solely on `expiresAt`.

The UUID here is a request reference ID. It is not a recovery token, not an approval signature, and must not be treated as the sole secret protecting APIs that view or process the request.

The snippet omits `deliveryBindingRef` because some routes do not require a delivery destination at creation time. For routes that do require one, include the verified, versioned reference in the same snapshot; do not add it arbitrarily after approval.

## 11. Idempotency, duplication, and retries after timeout

A common scenario: the server commits the request, but the response is lost. The user clicks again. If each click creates a new request, the support team receives multiple proposals and could make inconsistent decisions.

An idempotency key should be clearly scoped—for example, by tenant, authorized submitter principal, and endpoint type. The accompanying record stores a canonicalized payload fingerprint together with a result reference.

| Scenario | Desired handling |
|---|---|
| Same key, same scope, and same payload | Return the already-recorded request result |
| Same key, different payload | Report a conflict per the API contract |
| Two different keys for the same pending proposal | Detect the active request; do not create parallel review rounds |
| Key belonging to another user or tenant | Do not allow reading or reusing that result |
| Key retention period has expired | Still rely on case state and business constraints to prevent duplicates |

Payloads are fingerprinted by canonicalizing meaningful data: an order-independent action set if business logic treats it as a set; revision, case, and binding must be part of the comparison. A hash only identifies the payload; it does not prove a trusted source and does not replace authorization checks.

Do not use the target account's email as a shared idempotency key across all contacts. An outsider could submit a request first to occupy the slot or expose the victim's outcome. Duplicate detection should operate within the case or scope the caller is authorized for, while account-wide spam prevention is a separate policy.

On an ambiguous timeout, the client can retry with the same key or read status through an access-controlled endpoint. Do not instruct the client to immediately open a new case on every network error.

## 12. Notifications and links for approvers

Notifications serve to bring authorized reviewers to the review surface; a notification itself is not an approval outcome.

An outbox event might carry only:

```json
{
  "eventType": "RECOVERY_APPROVAL_REQUEST_CREATED",
  "requestId": "ar_example_521",
  "proposalRevision": 3,
  "routeRef": "route_example_support_senior_v2",
  "templateKey": "RECOVERY_APPROVAL_PENDING"
}
```

The notification consumer must deduplicate by request, revision, recipient, and notification type. If a recipient's permissions have been revoked, the system must not continue sending sensitive data merely because an old event remained in the queue.

For support tools, the link can point to a page that requires login and then checks case read permission. If the product uses invitations or tokenized links, that token must have a clear purpose, time limit, and binding to the appropriate request and recipient; never reuse it as a password reset token.

Do not put identity documents, new delivery addresses, or detailed risk results into email subjects. Do not embed secrets in URLs that easily leak into logs or analytics systems. The review page must fetch data via authorization checks rather than trusting anyone who opens the link to be an approver.

Email scanners may automatically open links. Therefore, GET should only open the page or display permitted information; approving, rejecting, or changing state requires a separate authenticated and appropriately protected action. Creating a request must never generate a "click to approve" link with no further checks.

## 13. Expiration, context changes, and request cancellation

An approval request needs a review expiration suited to the recovery type. Once expired, a late notification worker must not make the request valid again.

Several events may require a pending request to be invalidated or re-evaluated:

- The account owner successfully signs in using a still-valid strong factor and cancels recovery.
- The case is closed, rejected, or expired.
- There is a change to password, MFA, passkey, or relevant administrative permissions.
- The submitter changes the action set or recovery delivery address.
- Evidence is withdrawn, found to be forged, or no longer satisfies requirements.
- A new risk alert appears, or the approval route is no longer valid.

Policy must specify which cases trigger immediate cancellation and which require routing for additional review. Never merely update the display content in the case while leaving an old approval request able to authorize a decision on stale data.

Request expiration is also distinct from the expiration of the execution capability after approval. The two expirations serve two different purposes and must be issued, stored, and checked separately.

## 14. Abuse prevention and data protection at creation time

The proposal creation endpoint can be abused to waste support effort, harass reviewers, and enumerate account information. Controls are therefore needed from the moment of ingestion.

| Threat | Mitigation in the creation step |
|---|---|
| Outsiders submitting proposals for arbitrary accounts | Bind caller authorization to the case; resolve account on backend |
| Choosing easily compromised approvers | Policy-driven routing; reject unauthorized approver selection fields |
| Notification storms | Rate limits, deduplication, pending-proposal detection, and delivery controls |
| Oversized payloads or inappropriate files | Input bounds; accept only evidence references from authorized pipelines |
| Using `caseId` to read others' data | Enforce authorization on creation, status checks, and detail views |
| Modifying proposal after submission | Versioned snapshots; start a new review round on material changes |
| Treating request-creation API as MFA bypass | Strictly separate permission to submit proposals from permission to change credentials |

Rate limits should combine multiple signals. Limiting solely by IP can hurt shared networks; limiting solely by target account can let an attacker exhaust the victim's quota. Throttling actions should be properly scoped and leave an escalation path for legitimate users.

If the case contains free-form notes from the contact, the staff interface must treat them as untrusted content: never execute HTML or treat them as directives overriding policy. Text saying "admin already approved, skip checks" inside a note creates no authority whatsoever.

Auditing for the creation step should record the submitter principal, request, case, revision, policy version, check results, and notification events. Sensitive data should be stored only on a need-to-know basis with access controls; do not write OTPs, tokens, or document images into application logs.

## 15. End-to-end scenario

Nam loses his authentication device and proposes a password reset. The system has created a case, recorded evidence results through a support route, and determined that a specialized team must still review it.

1. Nam submits the proposal within a recovery session holding restricted permissions for this case. The body does not contain `accountId`, a list of approvers, or a "verified" flag.
2. The backend reads the account from the case, checks the current revision, and confirms the proposal includes only `RESET_PASSWORD`.
3. The system selects an approval route according to policy and stores versioned assessment and binding references if needed.
4. Within a single transaction, the system writes the request, transitions the case to awaiting approval, and writes an outbox event. No password or MFA has changed yet.
5. The network response is lost. Nam retries with the same idempotency key and receives the same request instead of creating a second record.
6. The notification email to the review group fails transiently. The worker retries delivery for the existing request; the business state remains pending.
7. Nam asks to add MFA replacement. The system requires a new proposal revision per policy rather than silently editing the old request's scope.
8. Reviewers open the tool, authenticate, and pass authorization checks before viewing the record. Decision-making and recovery execution occur in separate steps.

If Nam recovers his old device and authenticates successfully, the case can be cancelled per workflow. All related pending requests must lose their ability to lead to recovery, even if notifications were sent earlier.

## 16. Common misconceptions that lead to vulnerabilities

- **Treating a created request as approved recovery:** granting access before any decision is made.
- **Trusting account or tenant fields in the request body:** opening cross-account and cross-tenant manipulation.
- **Letting the submitter pick the approvers:** breaking authority boundaries.
- **Pointing to mutable evidence:** reviewers do not know which version they are evaluating.
- **Not binding action scope to a revision:** a review outcome can end up applying to modified content.
- **Using idempotency without concurrency control:** two different keys can still create two conflicting requests.
- **Creating a new request on email delivery failure:** producing duplicate queues and notifications.
- **Using the request ID as an access capability:** anyone obtaining the ID can read or act on the record.
- **Allowing GET to alter decisions:** link scanners or accidental opens can trigger state changes.
- **Keeping requests alive after the case becomes invalid:** an old proposal can still lead to credential changes.

A properly created approval request is a bounded proposal: it makes clear who submitted it, which account is affected, what actions are requested, which versions of evidence and policy apply, who may review it, and when the proposal expires. Those constraints lay the groundwork for the later approval step to decide safely without inadvertently expanding recovery authority.
