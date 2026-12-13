# Support customer disclosure — Safe Customer Incident Disclosure

## 1. Objectives and Scope

In the **Support Operations** chapter, *customer disclosure* is the controlled provision of information to customers about an incident or risk affecting them. For business logic security, an incident might involve bypassed approvals, miscalculated pricing, duplicate refunds, operations on objects with improper authorization, or a single request being processed multiple times.

Support is the direct point of contact with customers, and can simultaneously become a bypass around application controls. A message with accurate content sent to the wrong recipient still causes an information leak. An accurate notification sent repeatedly can cause panic or prompt customers to perform the same remediation action multiple times.

After this lesson, learners will be able to:

- Determine the recipients and scope of information permitted to be provided to each customer.
- Translate drafting, approval, and sending workflows into backend-enforceable business invariants.
- Bind approvals to the exact content revision, object, recipient, and delivery channel.
- Design transactions, outboxes, and idempotency for asynchronous delivery.
- Test support abuse scenarios, misdirected deliveries, skipped steps, and duplicate sends.

This lesson focuses on private notifications to customers and how support answers questions about incidents. Public vulnerability disclosure, handling reports from researchers, and processing personal data access requests have separate workflows; when workflows intersect, hand off to the accountable point of contact.

NIST distinguishes notifications to affected parties from incident response coordination and public communications. This distinction helps support choose the right recipients, timing, and types of information. See [NIST SP 800-61 Rev. 3, section RS.CO](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf).

## 2. Running Scenario: Duplicate Refund Requests Created

Suppose a commerce platform discovers that an order-cancellation operation can create two refund requests for the same order. An abuser exploited the system's failure to preserve the invariant "each refund entitlement can only be exercised within permitted limits."

The incident response team has the following information:

| Information | Confirmation Level | How to Use When Notifying |
| --- | --- | --- |
| Two refund requests exist for sample order `ORD-DEMO-17` | Reconciled against internal data | May be stated to someone authorized for that order |
| Two requests resulted in two actual money transfers | Reconciling with payment provider | Must be presented as unconfirmed |
| Auto-refund feature for the related request group has been paused | Configuration and effect confirmed | May describe as a containment measure |
| Other affected accounts | Scoping in progress | Do not include a list in private notifications |
| Request details used to reproduce the bug | Internal investigation material | Provide only via an approved technical channel if needed |

The order ID and scenario in this lesson are hypothetical data. A refund request in the database does not mean money has been transferred. If support ignores this distinction, customers may receive an incorrect conclusion about damages.

Two streams must run in parallel: engineering contains the impact and restores business correctness; support provides confirmed facts, clearly notes what is under investigation, and commits to the next update time.

## 3. Threat Model of the Support Channel

Being logged into the ticketing system only proves a certain level of identity. The system must still decide what that person is allowed to know about a specific tenant, account, order, and incident.

| Abuse Scenario | Threatened Rule | Required Control |
| --- | --- | --- |
| Ticket opener claims to be an admin of another business | Only people with a valid relationship to the object may receive details | Check relationship from a trusted authorization source |
| Caller knows order ID and amount, asks to view handling history | Transaction data is not sufficient proof of access rights | Verify through established identity channels and policies |
| Customer asks to send the file to an email just typed in the ticket | Recipient must be verified independently of request content | Separate contact-change workflows from disclosure workflows |
| Support agent calls send API directly while draft is unapproved | Approval step must not be skipped | Backend enforces state and execution permissions |
| Agent changes recipient after manager approval | Approval must bind to the exact data to be sent | Invalidate approval when bound data changes |
| Two agents click send simultaneously or queue replays event | One valid send intent creates only one logical delivery record | Locking or conditional updates, unique constraints, and idempotency |
| Ticket has an attachment containing another tenant's data | Every part of the disclosure must match scope | Check files, links, and download permissions separately |
| Agent's permissions are revoked while send job sits in queue | Authority must be valid at the handover authorization point | Re-check per policy at the execution gate |

Statements like "director already agreed," "very urgent," or "just send first and attach paperwork later" are workflow inputs. They must never automatically turn into approval authority.

## 4. Business Invariants to Maintain

### 4.1. Right Customer, Right Object, Right Purpose

For a private notification containing customer data, the backend permits sending only when all conditions hold simultaneously:

```text
canDispatch =
    actorOrDelegatedServiceIsAuthorized
    AND caseBelongsToTenant
    AND recipientHasRequiredRelationship
    AND recipientChannelIsVerified
    AND disclosureScopeIsAllowedForRecipient
    AND approvedSnapshotMatchesDelivery
    AND approvalIsStillValid
    AND stateAllowsDispatch
    AND deliveryHasNotBeenSuppressed
```

`disclosureScopeIsAllowedForRecipient` includes the relationship to the incident. For instance, a confirmed-impact notice must be based on confirmed impact records; a precautionary notice must clearly state its precautionary nature and have an approved scope. Do not treat a customer as "confirmed affected" merely because they sent an inquiry ticket.

Support staff permissions must consider at least the action, tenant, assigned case, and sensitivity level. For enterprise customers, someone authorized to view invoices is not necessarily authorized to receive security incident reports or all users' data.

OWASP recommends denying by default and checking authorization on every request according to business context. Apply that principle to APIs for viewing cases, approving, sending, checking status, and downloading files. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 4.2. Approving Exactly What Will Be Sent

An approval record needs to bind to an immutable snapshot, for example:

```text
ApprovalBinding = {
    tenantId,
    incidentId,
    caseId,
    disclosureId,
    revision,
    factsVersion,
    audienceSnapshotId,
    recipientId,
    contactVersion,
    channel,
    language,
    purpose,
    subjectAndBodyHash,
    attachmentManifestHash,
    policyVersion
}
```

This is an illustrative design model. In multi-recipient deployments, the audience snapshot must be approved; each personalized delivery must be generated from the approved snapshot and rendering rules.

Changing an email, adding CC recipients, changing translations, editing amounts, swapping attachments, or updating investigation conclusions can alter what was approved. The system must create a new revision and re-evaluate approval requirements.

Hashes help detect content modification when approval records and snapshots are protected. A hash alone does not prove who approved and does not prevent someone with write access from altering both data and hash. Write access must be protected, history preserved, and approver identity recorded.

For serialized data, define a canonical representation for hashing, including template version and rendered values. Do not hash a generic template and allow arbitrary variable substitution after approval.

### 4.3. Separating Drafter and Approver by Risk Level

An illustrative policy:

- Support drafts content and verifies contact channels per procedure.
- Incident lead confirms facts, scope, and limitations of conclusions.
- An authorized approver permits release according to risk level.
- The delivery service executes only the approved revision within granted scope.

For high-risk content, require the approver to differ from the drafter. System admin privileges do not implicitly substitute for the incident-content approver role.

Emergency flows must be pre-designed: permitted notice types, authorized persons, permission duration, maximum data, and logging requirements. Granted exceptions must have specific scope; do not create a `skipApproval=true` parameter for clients to choose at will.

### 4.4. One Send Intent Has One Business Identity

A logical delivery's identity may comprise:

```text
tenantId + incidentId + recipientId + channel
+ purpose + disclosureRevision
```

This value is established by the server. A new HTTP key must not create an extra delivery for the same business identity. The same key with a different payload must be rejected, such as with a conflict response per the API contract.

A new update revision may still require a new send. The system must verify the update purpose and approve that revision; incrementing `revision` does not automatically grant permission to send again.

## 5. Providing Sufficient and Actionable Information

Customers need to understand what pertains to them, known impacts, actions needed, and where to receive updates. Data minimization does not mean obscuring a confirmed impact.

| Information Type | Appropriate Provision in Example |
| --- | --- |
| Bug description | State the possibility of duplicate refund requests and the related feature |
| Timeframe | State the confirmed window with timezone and investigation scope |
| Affected objects | Mention only orders within scope the recipient is authorized to view |
| Amounts | Distinguish requested, processed, and reconciled amounts |
| Other customers' data | Exclude from notifications and attachments |
| Exploit payloads, tokens, secrets | Keep in controlled investigation systems |
| Measures taken | Describe accurately: which flows are blocked, what is still being checked |
| Customer actions | Give concrete guidance, request only what has basis |
| Unknown status | State what is unconfirmed and the next update time |

Do not say "no impact" if evidence only shows no impact was detected within a subset of data. One can write: "In transactions reconciled up to 11:00 UTC+07:00, we have not recorded duplicate money transfers; the remaining transactions are under review."

Do not ask customers to send passwords, OTPs, API keys, or full card details to "verify the incident." If supporting documents are needed, instruct submission via an authenticated channel and collect only required fields.

A business logic incident notice is also not automatically grounds to require every customer to change passwords. Remediation actions must fit the evidence and assessed threat.

## 6. Verifying Recipients and Protecting Delivery Channels

### 6.1. Using Verified Relationships and Channels

Ticket content, email signatures, and knowledge of order details can all be spoofed or leaked. Disclosure decisions must rely on accounts, organizational roles, object relationships, and managed contact channels.

When a customer asks to change their notification email:

1. Keep contact change requests in a separate workflow.
2. Verify authority to make the change using an appropriate mechanism.
3. Update the contact version and evaluate impact on pending deliveries.
4. Re-approve the disclosure if the recipient or address bound in the approval changed.

If the old email is suspected of compromise, use the designed alternate recovery and verification flow. Merely sending a test to the old address does not resolve that situation.

### 6.2. Email and Customer Portal Have Different Roles

A suitable design puts a brief notice in email; transaction details live in the customer portal after login and object-level authorization checks. Emails must still go to the right person and avoid unnecessary sensitive data.

Every time a detail page is opened or a file downloaded, the server re-checks current permissions. Having received an email does not grant permanent access. Signed links are a form of capability that can be forwarded; if used, explicitly evaluate scope, expiration, and authentication conditions.

Listings, searches, exports, and previews must apply the same permission scope. Do not protect only the detail endpoint while leaving a CSV export containing all customers.

When sending in batches, create separate deliveries per recipient to prevent exposing recipient lists. BCC limits address visibility but cannot fix attaching the wrong personalized content.

## 7. State Machine for Drafting, Approval, and Release

Do not use a single `sent` flag to represent both content approval and delivery outcome. These two processes have different meanings.

### 7.1. States of a Disclosure Revision

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_REVIEW: Submit immutable version for approval
    IN_REVIEW --> APPROVED: Sufficient valid approvals
    IN_REVIEW --> DRAFT: Returned for edits
    APPROVED --> DRAFT: Approval revoked or edits needed
    APPROVED --> QUEUED: Atomically create delivery and outbox
    QUEUED --> CLOSED: Deliveries resolved
    DRAFT --> CANCELLED: Cancelled
    IN_REVIEW --> CANCELLED: Cancelled
    APPROVED --> CANCELLED: Cancelled
```

Transition conditions are checked on the server. The API does not accept clients setting `status=APPROVED`.

Each edit increments the revision and invalidates prior approvals. Queued revisions keep their content immutable; subsequent edits create a new revision. Returning to `DRAFT` does not allow overwriting historical snapshots.

For a `QUEUED` revision, stopping dispatch blocks only deliveries that have not passed the defined handover point. `CLOSED` may cover successful sends, policy-suppressed items, or handled failures; inspect individual delivery outcomes to know what actually happened.

OWASP emphasizes enforcing step ordering and checking authorization right before transaction execution. The state machine above applies those principles to disclosure workflows. See [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 7.2. States of Each Delivery

| State | Meaning | Next Handling |
| --- | --- | --- |
| `PENDING` | Record created, not yet picked up | Delivery service may claim |
| `IN_FLIGHT` | Processing an attempt under a time-bounded lease | Prevents two processes handling concurrently |
| `PROVIDER_ACCEPTED` | Provider confirmed request receipt | Wait for delivery status if available |
| `DELIVERED` | Valid delivery signal received | Record outcome; do not infer customer read it |
| `RETRY_WAIT` | Transient error confirmed not yet accepted | Retry on schedule with same delivery identity |
| `UNKNOWN_OUTCOME` | Unknown whether provider accepted | Reconcile before deciding to send further |
| `SUPPRESSED` | Blocked before handover due to cancellation or lost eligibility | Do not continue sending |
| `FAILED_PERMANENT` | Unrecoverable error or retry policy exhausted | Route to accountable owner |

A timeout after sending a request can be `UNKNOWN_OUTCOME`, not automatically `RETRY_WAIT`. The provider may have accepted the message while the response was lost.

Delivery webhooks must also verify source authenticity, match message IDs, and deduplicate. An old event arriving late must not regress state from `DELIVERED` to `PROVIDER_ACCEPTED`.

## 8. Operational Workflow from Detection to Updates

### Step 1: Create Incident Record and Assign Roles

Assign an incident ID, technical lead, support lead, and authorized approver. Record discovery time, evidence sources, and urgency. A customer ticket can link to the shared incident, but other tickets must not be exposed to that customer.

### Step 2: Contain Impact and Scope Affected Objects

Engineering blocks the dangerous path, preserves evidence, and compiles the set of objects to review. This set needs provenance, version, and confirmation status.

Use internal statuses with clear meaning, e.g., `CONFIRMED_AFFECTED`, `UNDER_INVESTIGATION`, and `NO_IMPACT_FOUND_IN_REVIEWED_SCOPE`. The last status only describes the checked scope, not an absolute conclusion for all data.

### Step 3: Determine Obligations and Notification Schedule

Assigned leads evaluate policies, contracts, and obligations applicable to the specific incident. Support needs to know who decides timing, who must be notified, and when to escalate.

Do not assume every incident shares the same legal deadline. Lacking complete technical conclusions does not automatically permit delaying: an initial notification may be needed with uncertainties stated clearly. NIST recommends preparing notification and update processes aligned with applicable obligations. See [NIST SP 800-61 Rev. 3, RS.CO-02](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf).

### Step 4: Draft Notification from Sourced Data

Compose content from confirmed facts and the recipient snapshot. Every significant conclusion must trace back to internal evidence. Clearly attach the facts cutoff timestamp and expected next update time.

### Step 5: Approve Content, Scope, and Attachments

Approvers review the final message, personalization variables, recipients, channel, and files. Check easily overlooked details: email subject, filenames, quoted conversation history, and signature blocks.

Do not automatically include internal notes or entire email threads in customer replies. Forwarded content can contain data outside the approved scope.

### Step 6: Create Deliveries Transactionally

The same transaction must record queued state, logical deliveries, and outbox events. When the transaction rolls back, no corresponding send event may be emitted externally.

### Step 7: Re-Check at the Handover Gate

The delivery service checks the approved revision, recipient, permissions or delegation authority, cancellation status, and current conditions. If contact info changed or a conclusion became stale, block that delivery and route back to the owner for review.

Do not silently switch to a new contact address or alter amounts in pending messages. Those are business changes requiring a new revision and appropriate decision.

### Step 8: Track Outcomes and Handle Responses

Record whether the provider accepted, bounces, unknown outcomes, and customer replies. Misdirected sends are handled as a separately controlled event: halt unsent items, revoke portal viewing access if applicable, preserve evidence, and notify the incident lead.

Emails already handed off externally usually cannot be reliably recalled. Revoking links or files on the system only restricts future access, not copies already downloaded by recipients.

### Step 9: Update and Close

Send updates at promised milestones or earlier upon significant changes. If no new conclusions exist, progress updates and next milestones must still be truthful. On closure, state reconciliation results, relevant remediation, and ongoing support contact.

Price fixes, compensatory refunds, or transaction reversals must go through their respective business flows with separate permissions and idempotency. Having sent a notice does not grant authority to alter money or order state.

## 9. Customer Notification Examples

### 9.1. Short Email Notification

The following example assumes the destination address is verified and the recipient has permission to view the case:

```text
Subject: Update available for support case SUP-DEMO-204

We have new information regarding the handling of refund requests
related to your account.

Please visit the customer portal from your usual address,
log in, and open case SUP-DEMO-204 to view details.

Next update milestone: no later than 15:00 on 22/11/2026
Vietnam time (UTC+07:00).

Support will never ask you to provide passwords, OTPs,
or transfer money to receive information about this case.
```

### 9.2. Content Inside the Customer Portal

```text
Case: SUP-DEMO-204
Information confirmed as of: 11:00 on 22/11/2026, UTC+07:00

We identified a bug in the order cancellation process that could
create duplicate refund requests for the same order.

For order ORD-DEMO-17 on your account, we have confirmed that
two refund requests were created between 09:05–09:17
on 22/11/2026, UTC+07:00.

We are reconciling with the payment provider to determine
whether duplicate money transfers occurred. There is currently no
final conclusion regarding transfers for this order.

We have paused automatic refund processing for the affected
group of requests and are reviewing data for remediation.

You do not need to submit another refund request for this order while
we reconcile. If you see unusual transactions, please reply
in this case; submit documents only per instructions in the portal.

We will provide an update no later than 15:00 today, even if
reconciliation is not yet complete.
```

Milestones in the example are hypothetical. In operations, update times must have an accountable person tracking them. Telling users "do not submit another request" also does not replace backend duplicate-refund controls.

## 10. Backend Design: Transactions, Outbox, and Idempotency

### 10.1. Minimal Data Model

| Entity | Key Data | Important Constraints |
| --- | --- | --- |
| `disclosure_revision` | Tenant, incident, case, revision, facts version, content, recipient snapshot | Immutable history record; unique per disclosure and revision |
| `approval` | Revision, fingerprint, approver, timestamp, expiration, policy version | Valid only for exact snapshot; adheres to role separation |
| `delivery` | Recipient, channel, purpose, revision, state, provider ID | Unique per delivery's business identity |
| `outbox` | Event ID, delivery ID, event type, creation timestamp | Created in same transaction as delivery; event may be replayed |
| `audit_event` | Principal, action, object, outcome, reason, correlation ID | Restricted access; tamper-evident by design |

Foreign keys or equivalent constraints must keep entities within the same tenant. Individually valid IDs do not prove a combination of `caseId`, `incidentId`, and `tenantId` is valid.

### 10.2. Pseudocode for Creating Send Commands

The example uses Java style; repository, policy, and transaction functions are pseudocode to express business boundaries, not directly runnable implementations. For clarity, each revision in the example has one recipient.

```java
QueueReceipt queueDisclosure(
        Actor actor,
        DisclosureId disclosureId,
        long expectedRevision) {

    return transactions.required(() -> {
        var d = disclosures.lockForTenant(
                actor.tenantId(), disclosureId);

        policy.requireCanQueue(actor, d);
        d.requireRevision(expectedRevision);

        // API retries must still check permissions and revision before returning results.
        if (d.isQueued()) {
            return deliveries.receiptForAuthorizedDisclosure(d);
        }

        d.requireState(APPROVED);

        var snapshot = d.immutableApprovedSnapshot();
        approvals.requireValidBinding(snapshot, clock.instant());

        // Read trusted sources; do not use email or tenant self-declared in body.
        recipientPolicy.requireCurrentEligibility(snapshot);
        scopePolicy.requireAllowedDisclosure(snapshot);

        var businessKey = DeliveryKey.from(snapshot);
        var delivery = deliveries.insertOrGet(
                businessKey, snapshot.payloadHash());

        // Existing record must point to exact content; never silently overwrite.
        delivery.requireSamePayload(snapshot.payloadHash());

        outbox.insertIfAbsent(
                EventId.forDelivery(delivery.id()),
                new DisclosureReady(delivery.id()));

        d.markQueued(delivery.id());
        audit.appendQueueDecision(actor, d, delivery);

        return QueueReceipt.from(delivery);
    });
}
```

Record locking serializes requests on the same disclosure. Database unique constraints remain necessary to handle alternate delivery-creation paths or concurrent contention.

The transaction above protects only changes within the same transaction scope. If permissions or contacts come from an external service, a single read inside the transaction does not turn them into jointly locked data. Versioning, freshness checks, and re-checking at execution time are needed.

Do not call an email API inside the transaction and assume a database rollback will recall the email. The outbox preserves atomicity for the send intent; communicating with the provider is a subsequent step.

### 10.3. Asynchronous Execution

The delivery service reads `deliveryId` from the outbox, loads the immutable snapshot, and claims the delivery via an atomic operation with a lease. It then checks execution conditions and sends using a stable idempotency key, such as one derived from `deliveryId`.

The outbox can deliver the same event multiple times. Marking an event processed, unique delivery records, and provider idempotency are distinct control layers that must work together. Leases only reduce concurrent processing; when a stalled process resumes later, claim generation checks or fencing where supported are needed to prevent stale processes from updating results.

If the provider supports idempotency, verify key scope, key retention duration, and how same-key different-payload cases are handled under their contract. On timeout, retrying with the same key is safe only under those conditions.

If the provider lacks idempotency or reliable lookup, the system cannot promise "exactly once" external delivery through internal transactions alone. For unknown outcomes, use reconciliation or documented operational decisions; automatically sending anew with a new key can create duplicates.

Deduplication data retention must cover the retry and replay windows permitted by the system. Purging idempotency records too early can turn an old event into a new delivery.

### 10.4. Permission Changes Mid-Flight: Defining the Decision Point

Changes can always occur between the final permission check and the external API call. The design must publish a clear decision point, such as an atomic operation transitioning the delivery to an allowed-to-handover state under the verified permission version.

If a revocation request wins before that point, the delivery must be blocked. If handover has started or the provider has accepted it, revocation cannot guarantee stopping the email from going out. When stronger synchronization is required, coordinate the permission store and handover gate; simply adding a phrase "re-check permissions" does not solve the whole race.

For system service jobs, policy may use a delegated authority for an approved campaign instead of the original staff member's login session permissions. Delegated authority must have explicit scope and revocability; service accounts must never bypass all conditions.

## 11. Auditing and Monitoring Without Creating New Leak Channels

It must be possible to answer: who drafted, who approved, which revision was approved, who requested sending, under what authority the system decided, and what the handover outcome was.

An illustrative audit event:

```json
{
  "event": "DISCLOSURE_QUEUE_ACCEPTED",
  "tenantId": "TENANT-DEMO-A",
  "incidentId": "INC-DEMO-42",
  "disclosureId": "DISC-DEMO-8",
  "revision": 3,
  "deliveryId": "DEL-DEMO-91",
  "actorId": "SUPPORT-DEMO-12",
  "approvalId": "APR-DEMO-5",
  "recipientRef": "CONTACT-DEMO-7",
  "result": "QUEUED",
  "correlationId": "CORR-DEMO-18"
}
```

The example omits timestamps and infrastructure fields. Use identifiers to link to protected records; avoid copying full content, email addresses, or tokens into operational logs. The exact released disclosure copy may need separate storage for traceability, with appropriate access controls and retention.

OWASP guides excluding or protecting sensitive data in logs and controlling log access. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Signals worth monitoring include:

- Repeated attempts to send unapproved drafts or access cases in other tenants.
- Spikes in contact changes right before requesting disclosure.
- Deliveries blocked because recipient, approval, or facts version changed.
- Deliveries remaining in `UNKNOWN_OUTCOME` beyond allowed internal handling times.
- Missed update milestones or anomalous spikes in recipient counts.
- Out-of-scope attachment errors, even when email body content is correct.

Rate limits should curb abuse while still permitting legitimate campaign handling. Measuring only "fast ticket closures" encourages sending unverified content; also track recipient accuracy, revision accuracy, and honoring update commitments.

## 12. Logic Attack Testing Matrix

The scenarios below serve as testing guidance for this design. When testing pre-queue failures, confirm both the denial response and that no unauthorized delivery or outbox entry is created.

| Scenario | Test Condition | Expected Result |
| --- | --- | --- |
| Cross-tenant access | Tenant A staff uses tenant B's disclosure ID | Rejected per security contract; no content or metadata leaked |
| Wrong customer role | Billing-only viewer opens notice meant for security contact | Decided per relationship policy; never infer permissions from login |
| Skip approval | Call queue API when revision is `DRAFT` or `IN_REVIEW` | Rejected; no outbox created |
| Self-approval | Drafter self-approves a revision requiring two-person approval | Rejected with audited reason |
| Change recipient after approval | Swap contact or email and send old revision | Blocked; requires matching snapshot and approval decision |
| Edit content after approval | Change amount, translation, or attachments | Binding no longer valid; modified version not sent |
| Concurrent send clicks | Two requests for same revision run in parallel | Only one logical delivery and one outbox intent per constraints |
| Use new HTTP key | Resend same intent with a different idempotency key | Returns existing delivery or equivalent result; no new send created |
| Same key, different payload | Reuse key while changing content | Conflict response; does not overwrite accepted content |
| Event replay | Outbox or broker delivers same event multiple times | Same delivery handled idempotently; no second delivery created |
| Revoke before handover gate | Revoke permissions or cancel before decision point | Delivery blocked; provider not called |
| Revoke after handover | Provider already confirmed receipt | Record revocation limit; do not falsely report send was stopped |
| Timeout after acceptance | Provider accepted but response was lost | Record unknown outcome; reconcile or reuse valid key |
| Process crash | Kill process before commit or after commit before publish | Before commit: no intent; after commit: outbox allows continuation |
| Lease expiration | Stale process resumes after new process claimed | Prevents stale updates; external deduplication per provider capability |
| Cross-tenant files and previews | Swap attachment ID or call preview URL directly | Enforce object-level authorization per resource |
| Forged or replayed webhook | Send callback from wrong source, duplicate, or out of order | Reject forgery; deduplicate and do not regress state |

Concurrency tests need to create two threads genuinely contending at the check or write point. Two sequential calls verify retry behavior, but do not prove race-condition safety.

For timeout tests, simulate separately "not yet received by provider" and "received but response lost." This distinction is decisive between routine retries and unknown-outcome reconciliation.

## 13. Common Design Mistakes

**Using support macros as a source of truth.** Macros are phrasing templates. Impact scope, amounts, and remediation status must come from sourced, versioned incident records.

**Allowing staff to send externally whatever they can view internally.** Internal investigation access and customer disclosure authority are two separate actions. Documents necessary for support may still be forbidden from attachment in replies.

**Approving only the message body.** Recipient, subject, personalization variables, translations, files, and channel can all alter the risk of the same text.

**Marking as sent as soon as the outbox is written.** Writing the outbox only confirms a durable send intent. Support needs actual delivery status to reply accurately.

**Using unique constraints to promise no duplicate emails.** Internal constraints ensure one business record; duplicates at the provider also depend on protocols and handling of unknown outcomes.

**Closing tickets instead of fixing issues.** A ticket may finish communication while reconciliation or bug fixes continue. Support status, incident status, and transaction status must be managed separately and clearly linked.

**Waiting until everything is known before contacting.** When early notice is needed, provide confirmed facts, unknowns, current measures, and the next update milestone. Uncertainty must be managed responsibly.

## 14. Key Takeaways for Application

Customer disclosure is an externally impactful business operation that is not always reversible. Therefore, the design must protect three constraints simultaneously: the recipient is authorized to know, the content matches what was approved, and the delivery matches the business intent.

State machines preserve workflow order; object-level permissions preserve scope; snapshots preserve approved content; transactions and outboxes preserve send intent; idempotency and reconciliation keep execution reliable. When these layers work together, support teams can communicate clearly while upholding system security rules.
