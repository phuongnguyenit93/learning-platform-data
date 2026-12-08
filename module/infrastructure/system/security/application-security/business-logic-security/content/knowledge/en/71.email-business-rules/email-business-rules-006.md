# Email bounce consequence — Business Consequences When Email Bounces

## 1. A Bounce Is a Delivery Signal Requiring Controlled Decisions

In the **Email Business Rules** chapter, email bounce consequence is the set of effects a system applies when there is evidence an email encountered a delivery failure. Consequences may include halting retries for a send attempt, pausing temporarily, blocking an address version, requesting contact updates, or moving a workflow into an exception-handling state.

The security challenge lies in transitioning from a technical signal to business permissions and state. A bounce must never become a reason to lock an entire account, bypass approvals, void business obligations, or send data to another unverified address.

After this lesson, you will be able to:

- Classify delivery errors by semantics and provider contract rather than looking only at hard/soft labels.
- Separate send-attempt status, route reachability, email verification, preferences, and account permissions.
- Bind feedback to the exact provider, tenant, message, recipient, and address version.
- Design retries, suppression, escalation, and recovery with atomicity, idempotency, and clear bounds.
- Test spoofed bounces, stale bounces, duplicate callbacks, and concurrent scenarios to protect business invariants.

Status codes, data tables, and policies in the examples are illustrative. Production systems must verify provider profiles and business requirements; this lesson does not mandate a universal bounce threshold or consequence for all products.

## 2. Read the Bounce Meaning Correctly Before Deciding Consequences

### 2.1. Temporary Failures, Permanent Failures, and Error Scope

Enhanced status codes have the form `class.subject.detail`. RFC 3463 distinguishes class `4.x.x` as persistent transient failures and `5.x.x` as errors unlikely to succeed simply by resending unchanged. Class `5` does not automatically prove an address does not exist. [RFC 3463 — Enhanced Mail System Status Codes](https://www.rfc-editor.org/rfc/rfc3463.html).

| Example | Meaning to Distinguish |
| --- | --- |
| `5.1.1` | Target mailbox does not exist per standard code |
| `4.2.2` | Mailbox full; may change later |
| `5.2.3` | Message exceeds mailbox size limit |
| `5.7.1` | Delivery not authorized or rejected by policy |

These codes and meanings provide an interpretation baseline from the RFC; provider-specific details must still be checked against the provider contract. Never map every `5xx` or every `Permanent` label to "the user no longer exists."

For instance, an email with an oversized attachment requires fixing the content or delivery method. It does not prove the mailbox is broken. Receiving-server policy rejections may require fixing sender configuration or reputation rather than forcing all users to change addresses.

### 2.2. Delay, Bounce, Complaint, and Suppression Are Distinct Events

- **Delay:** delivery is delayed; the provider may still be retrying.
- **Bounce:** the provider reports a delivery failure per its semantics, possibly after exhausting retries.
- **Complaint:** feedback about unwanted mail; not equivalent to a nonexistent address.
- **Suppression:** a send is skipped or blocked by a suppression list/policy.
- **Delivery:** a provider-defined delivery milestone; not proof the user read or approved a business action.

For example, Amazon SES distinguishes `DeliveryDelay`, `Bounce`, `Complaint`, and `Delivery`; transient bounces may only be reported once SES stops retrying. Therefore, the application must know whether the provider is still processing or has finished the attempt before creating new retries. [Amazon SES — Monitoring sending activity](https://docs.aws.amazon.com/ses/latest/dg/monitor-sending-activity.html).

Never treat a successful send API return as proof the email reached the recipient. It may only be an acceptance acknowledgment. Likewise, the absence of a bounce over a window does not prove address ownership or consent to a business action.

## 3. Running Example and Business Invariants

Suppose tenant A has a payout order `payout_701` currently in `AWAITING_APPROVAL`. The system creates a notification intent inviting an authorized reviewer to view and approve the payout inside the application.

```text
Tenant:                    tenant_A
Payout order:              payout_701
Status:                    AWAITING_APPROVAL
Reviewer:                  reviewer_903
Email contact:             contact_42
Address version:           7
Notification intent:       notify_821
Delivery attempt:          attempt_114
Provider message ID:       provider-message-882
```

If the email bounces, the payout remains unapproved. The system can flag the email route as unusable, surface the task in an internal inbox, and escalate to an authorized role. It must never auto-approve the payout because the reviewer "did not receive the email."

Illustrative invariants:

| Code | Invariant | Primary Enforcement Point |
| --- | --- | --- |
| EB-01 | Only authenticated feedback matching an internal dispatch creates consequences | Adapter, provider registry, and binding |
| EB-02 | Consequences affect only the exact tenant, recipient, and contact version | Recipient attempt records and conditional updates |
| EB-03 | Bounces never replace authentication, authorization, or approval | Domain service and business state machine |
| EB-04 | Duplicate callbacks do not increment counters, create tickets, or escalate repeatedly | Inbox, unique consequences, and transactions |
| EB-05 | Delays do not trigger retry storms or get treated as invalid addresses | Retry ownership and classification policy |
| EB-06 | Send failures do not drop critical workflow handling paths | Internal inbox, pending state, and escalation |
| EB-07 | Contact recovery does not restore out-of-scope permissions or consent | Dedicated verification flow and policy |
| EB-08 | Stale feedback never overwrites a newer address state | Versioning, causal binding, and contract-aware reducer |

An abuse vector to prevent: an attacker triggers an email to a victim and then submits a spoofed bounce callback, causing the system to lock the victim's account. Another vector is using a bounce from an old address to block a new contact after the user legitimately updated it.

## 4. Separate State Axes so Consequences Do Not Over-Reach

Never overload a single `emailValid` flag with every meaning. Separate at least:

| Axis | Example States | What It Does Not Decide Alone |
| --- | --- | --- |
| Recipient delivery attempt | Submitted, delayed, accepted by mail server, bounced | Account login eligibility |
| Route reachability | Unknown, healthy, temporary failure, unreachable, policy blocked | Whether the user ever verified the address |
| Ownership evidence | Pending verification, verified at a version/timestamp | Current email deliverability |
| Preference/consent | Email categories enabled/disabled per policy | Whether the mailbox exists |
| Account status | Active, restricted, suspended | Whether it can be inferred from a single bounce |
| Business state | Awaiting approval, approved, cancelled | Whether an email was delivered |

For example, a verified address can temporarily have a full mailbox. Preserve verification history while recording the delivery failure; never erase ownership proof as if the user had never verified.

If an application requires a reachable email channel for a high-risk operation, it may require updating the contact or using another approved verification method. That must be a specific policy for that operation, not an automatic `user.disabled=true` applied to every bounce.

Similarly, setting `deliveryState=HEALTHY` must not automatically re-enable an opted-out newsletter. Proving an address can receive mail and permitting a content category to be sent are two separate decisions.

## 5. Authenticate Feedback Before Trusting Internal Fields

Bounces can arrive via webhooks, provider queues, or DSN emails. Each path requires appropriate authentication and processing bounds.

### 5.1. Authenticating Source and Environment

For webhooks/queues, validate provider-supported signatures or identities while matching the integration account, environment, subscribed topic/source, and payload profile. A validly signed message from another provider account must never update your tenant.

Do not trust `tenantId`, `userId`, or `providerId` in the body as evidence of the principal. The adapter must determine the integration from approved configuration and authentication, and only then resolve internal data.

If signature verification fetches certificates or keys from URLs, use only flows and target allowlists permitted by the profile. Untrusted payloads must never choose where keys are loaded from or coerce the backend into calling arbitrary URLs.

### 5.2. DSNs Are Not User Identity Proof

RFC 3464 defines per-recipient DSNs and discusses the possibility of forged reports. An email with `From: MAILER-DAEMON` or appearing to be a valid DSN is insufficient to apply severe consequences to an account. [RFC 3464 — Delivery Status Notifications, Sections 2.3 and 4.1](https://www.rfc-editor.org/rfc/rfc3464.html).

If operating your own DSN intake path, correlate against stored envelopes/dispatches and evaluate the reporting channel's trustworthiness. Unauthenticated or uncorrelated data should be held for appropriate investigation rather than altering account permissions.

### 5.3. Parsing Bounds and Durable Intake

Limit payload size, recipient count, nesting depth, and diagnostic text length. Unknown non-decision fields may be ignored per contract; unknown event types or classification codes must not default to "broken address."

Acknowledge receipt per the provider contract only after required data is durably persisted. Never return success and drop events in memory; nor retry malicious payloads infinitely. Separate invalid payloads, transient errors, and items requiring reprocessing.

## 6. Binding to Dispatch, Recipient, and Address Version

Feedback may produce consequences only after correlating the relationship chain:

```text
provider integration + environment
  -> provider message ID
  -> internal delivery attempt
  -> specific recipient attempt
  -> contact ID + address version at send time
  -> notification purpose + business object
```

Never look up a user solely by `emailAddress` in a callback and lock or edit that profile. The same address can appear across multiple tenants or roles; the address may also have changed after dispatch.

Email identifiers must follow published rules. Do not strip dots, drop `+tag` parts, or lowercase everything to merge contacts unless the system has grounds guaranteeing they represent the same object.

### 6.1. One Email with Multiple Recipients

If an email goes to A, B, and C and only B bounces, only B's recipient attempt receives the consequence. Never apply errors across the whole `To`, `Cc`, or every contact in the tenant.

Amazon SES may batch multiple recipients into one notification or emit per-recipient notifications, without ordering/batching guarantees. Adapters must handle the exact affected recipient subset rather than assuming one callback equals one user. [Amazon SES — Notification contents](https://docs.aws.amazon.com/ses/latest/dg/notification-contents.html).

### 6.2. Stale Bounces vs. New Addresses

```text
09:00 send attempt_114 to contact_42, addressVersion=7
09:05 user completes email update, addressVersion=8
09:10 receive bounce for attempt_114
```

The bounce is still recorded on the recipient attempt for version 7. It must not mark version 8 as `UNREACHABLE`, wipe out new verification, or drop valid send requests to version 8.

If a callback arrives before the application saves the provider message ID after the send call, park the event in a pending-correlation state and recover the mapping using designed identifiers. Never fall back to "find account by email" merely because the mapping is missing yet.

If feedback lacks a stable event ID, the adapter needs a contract-appropriate deduplication strategy and idempotent consequences. Never use HTTP arrival time as a fresh identifier on each provider redelivery.

## 7. Decision Table: Consequences by Failure Type and Email Purpose

Consequences are a function of evidence, scope, current state, and policy:

```text
consequence = policy(
    verifiedFeedback,
    providerSemantics,
    recipientAttempt,
    contactVersion,
    notificationPurpose,
    currentBusinessState
)
```

| Correlated Result | Delivery-Layer Consequence | Contact/Business Consequence in Example |
| --- | --- | --- |
| Delay, provider still retrying | Record delay; do not create a separate send | Task stays pending; monitor deadline |
| Transient failure after attempt ended | Close old attempt; consider bounded retry | Do not treat address as nonexistent |
| Confirmed nonexistent recipient | Stop retrying unchanged to that version | Block automatic sending in matching scope; request update/verification |
| Message too large / content rejected | Do not retry unchanged message infinitely | Fix content or delivery method; do not conclude account is bad |
| Policy / sender error | Isolate affected route/configuration | Investigate sender and provider; do not force all users to change email |
| Provider suppression | Record exact reason and route status | Do not treat as fresh mailbox check; do not bypass blocklist |
| Unclassified failure | Hold in classify/reconcile state | Avoid severe consequences without evidence |
| Unauthenticated / mismatched feedback | Do not use to update contact | Reject or quarantine; log security signal per policy |

The email purpose determines the next path:

| Purpose | When Email Cannot Be Delivered |
| --- | --- |
| Optional newsletter | Pause/stop per failure type and preference; never lock account |
| Receipt or invoice | Track delivery status separately; provide authorized in-app viewing path |
| Approval request | Keep task unapproved; remind/escalate to authorized role |
| New email verification | Do not mark verified; allow editing/retrying via controlled flow |
| Password reset | Never bypass tokens, MFA, or recovery rules due to bounce |
| Security alert | Retain event internally; use valid alternate route or approved escalation |

In the payout example, a bounce never turns `AWAITING_APPROVAL` into `APPROVED`. For invoices, an email delivery failure never alters amounts, marks paid, refunds, or voids documents; those state transitions belong to separate commands and rules.

## 8. Owned Retries, Deadlines, and Limits

Before retrying, answer: **who owns retrying delivery for this message?** If the provider is still retrying while the application also creates new messages, sends and feedback can multiply exponentially.

Distinguish three cases:

1. **Lost send-call response:** unknown whether the provider accepted; recover using the same attempt and identifiers per contract.
2. **Provider retrying delivery:** observe status and deadline; do not create a new message merely on receiving a delay notice.
3. **Attempt ended with retryable failure:** may create a new attempt within the same intent under a bounded policy.

An illustrative retry policy may specify backoff, jitter, max attempts, purpose-based deadlines, and stopping when the contact changes version. Exact values must fit the provider and business; never treat one fixed retry schedule as universal.

Never retry unchanged for a confirmed nonexistent recipient. Size errors require changing content; sender/policy errors require fixing routes or configuration before resending. A `Permanent` label alone does not tell you which part must change.

Deadlines carry business meaning: approval emails for cancelled tasks must not go out as active requests; expired reset links must not be replayed as usable. Issuing a fresh challenge requires an authorized flow rather than extending an old token inside a worker.

Exhausting retries does not mean the task succeeded. Move the intent to a terminal undeliverable state and emit appropriate consequences like requesting a contact fix or escalation. Never mark `SENT` just to clear the queue.

Rate-limit resend requests so one actor cannot trigger an email/bounce storm against a victim. Quotas per actor, contact, purpose, and tenant must align with reachability controls; never let newsletter traffic starve security emails.

## 9. Event Model and Consequence-Handling Transaction

Overall flow:

```mermaid
flowchart TD
    P[Provider feedback] --> A[Authenticate source and profile]
    A --> B[Durable inbox and deduplication]
    B --> C[Bind message, recipient, contact version]
    C --> D[Store delivery evidence]
    D --> E[Classify per provider semantics]
    E --> F[Evaluate consequence policy]
    F --> G[Update exact scope and version]
    G --> H[Write consequence, audit, and outbox]
    H --> I[Retry, fix contact, or escalate]
```

Within an internal transaction, marking feedback processed, applying local consequences, and emitting related outbox entries must commit or roll back consistently. Never mark the inbox entry "done" first and risk stopping before blocking the route or saving escalation.

Deduplication is needed at two layers:

- Feedback delivery: the same provider event can be delivered multiple times.
- Business consequence: multiple events with distinct IDs can report the same terminal outcome for one recipient attempt.

For example, two callbacks for the same bounce must not increment failure counters twice, create two contact-fix prompts, or trigger two escalations. A delay notice before a bounce also must not be counted as two separate failed messages.

If downstream updates go through an outbox, consumers must also be idempotent and re-check versions/purposes before acting. Producer atomicity does not automatically make side effects in external systems happen once.

## 10. Java Example: Evidence- and Recipient-Attempt-Driven Handling

The following payload is an **illustrative internal normalized model**, not a verbatim schema of any provider:

```json
{
  "providerIntegrationId": "mail_prod_A",
  "providerFeedbackId": "feedback_551",
  "providerMessageId": "provider-message-882",
  "recipientReference": "recipient-ref-42",
  "eventKind": "BOUNCE",
  "failureFamily": "INVALID_RECIPIENT",
  "enhancedStatus": "5.1.1",
  "finalForProviderAttempt": true,
  "observedAt": "2026-11-22T03:10:00Z"
}
```

The adapter creates `VerifiedFeedback` only after authenticating the source and validating the contract. Type names do not guarantee correctness; restrict where instances can be constructed and who can write to the feedback store.

The Java pseudocode below illustrates the consequence-applying transaction, not a standalone compilable program:

```java
@Transactional
public void handleBounce(VerifiedFeedback feedback) {
    InboxEntry entry = inbox.claimOrLoad(
        feedback.integrationId(), feedback.stableEventKey());
    entry.requireSamePayload(feedback.payloadDigest());
    if (entry.isCompleted()) {
        return;
    }

    DeliveryAttempt attempt = deliveries.lockByProviderReference(
        feedback.integrationId(), feedback.providerMessageId());
    if (attempt == null) {
        entry.deferForCorrelation();
        return;
    }

    RecipientAttempt recipient = attempt.requireMatchingRecipient(feedback);
    BounceEvidence evidence = recipient.recordEvidence(feedback);
    DeliveryView deliveryView = providerSemantics.reduce(recipient.evidence());

    ConsequencePlan plan = consequences.decide(
        attempt.purpose(), recipient, evidence, deliveryView, clock.instant());

    // Claim consequence atomically; never double-count or emit duplicate tickets.
    if (consequenceLedger.claimEffect(plan.causalKey(), plan.kind())) {
        contactHealth.applyToExpectedVersion(plan);
        consequenceLedger.recordDecision(plan);
        outbox.appendConsequenceRecorded(plan);
    }

    entry.markCompleted();
}
```

Key contracts that must be implemented:

- Integration ID comes from the authenticated context and registry, not arbitrarily from the body.
- `claimOrLoad` enforces durable uniqueness; the same event key with a different payload must be treated as a conflict rather than silently rewriting history.
- `requireMatchingRecipient` derives tenant/contact/version from the internal dispatch record and matches the affected recipient.
- `recordEvidence` and the reducer preserve multiple events; never use "latest callback wins."
- `causalKey` distinguishes dispatch/recipient and consequence kind. It is not based on HTTP callback counts.
- `applyToExpectedVersion` updates contact state strictly per policy; bounces never directly set login or approval permissions.
- When the version is no longer current, record the outcome without applying it to the new contact. Never mark an update successful if the consequence was skipped due to a stale version.
- Errors inside the transaction must roll back related records. Outbox consumers need their own idempotency when creating tickets or retries.

The pending-correlation branch needs a reprocessing mechanism and monitored storage/wait limits. Never return from the method and forget unbound feedback.

## 11. Constraints, Versions, and Out-of-Order Feedback

### 11.1. Unique Keys Protecting Consequences

Illustrative constraints on existing schemas:

```sql
ALTER TABLE provider_feedback_inbox
ADD CONSTRAINT uq_provider_feedback
UNIQUE (provider_integration_id, provider_event_key);

ALTER TABLE email_consequence
ADD CONSTRAINT uq_recipient_attempt_consequence
UNIQUE (recipient_attempt_id, consequence_kind);
```

Key columns must be `NOT NULL`. Consequence kinds must be clearly defined: "recorded terminal failure for recipient attempt" differs from "next reminder milestone." If multiple reminders are allowed, use policy-issued milestone identifiers rather than letting callers invent infinite kinds/keys.

Example updating reachability when confirmed nonexistent recipient evidence exists and the plan authorizes blocking:

```sql
UPDATE email_contact
SET delivery_state = 'UNREACHABLE',
    delivery_reason = 'CONFIRMED_INVALID_RECIPIENT',
    health_version = health_version + 1
WHERE tenant_id = :tenant_id
  AND id = :contact_id
  AND address_version = :sent_address_version
  AND health_version = :expected_health_version;
```

Always check the updated row count. `0` rows may indicate the address changed or a concurrent health update occurred; re-read and resolve by cause. Never drop version conditions and overwrite just to "make sure the bounce applies."

This SQL does not change `verifiedAt`, consent, or account status. A separate policy wishing to restrict operations must issue its own business decision with clear evidence and scope.

### 11.2. Delivery Followed by Bounce Can Still Be Valid

A receiving mail server can accept a message and later discover it cannot deliver it. Amazon SES documents that the same recipient can emit a delivery notification followed by a separate bounce notification; notifications also lack ordering guarantees. Therefore, `DELIVERED_TO_MAIL_SERVER` should not be treated as an absolute success state immune to subsequent failure evidence. [Amazon SES — Notification contents](https://docs.aws.amazon.com/ses/latest/dg/notification-contents.html).

The reducer must understand milestone types and provider semantics rather than sorting enums and keeping the highest ordinal. Late feedback for an old attempt must never automatically un-block a contact blocked by newer evidence or another workflow.

Store `observedAt`, `receivedAt`, message/recipient attempt, and evidence source. Timestamps are supporting facts, not a cure-all for conflicts. If grounds are insufficient to arbitrate, hold for reconciliation instead of guessing by HTTP order.

## 12. Consequences for Critical Workflows and Alternate Routes

### 12.1. Undeliverable Approval Requests

```mermaid
stateDiagram-v2
    AWAITING_APPROVAL --> AWAITING_APPROVAL: Email delayed or bounced
    AWAITING_APPROVAL --> REVIEW_ESCALATED: Due and escalation policy applies
    REVIEW_ESCALATED --> APPROVED: Authorized reviewer approves exact snapshot
    AWAITING_APPROVAL --> APPROVED: Authorized reviewer approves exact snapshot
    AWAITING_APPROVAL --> CANCELLED: Valid cancel command
```

Escalation is not approval. Reassigning reviewers must respect permissions, separation of duties, and the pending snapshot. Never pick the payout creator as backup reviewer when rules forbid self-approval.

In-app approval paths must verify current identity and permissions. Knowing a notification ID, bounce ID, or holding a forwarded email creates no authority to approve payouts.

### 12.2. Undeliverable Security Alerts

Retain security events in an access-controlled store/inbox and record that the email route failed. Alternate routes must come from the verified contact registry and policy for that purpose.

Never send sensitive content to a `fallbackEmail` supplied by a request or callback. If no safe route exists, create a minimal-data action/escalation item rather than forcing delivery at any cost.

### 12.3. Invoices, Receipts, and Transaction Status

Keep `invoiceEmailDeliveryState` or notification status separate from invoice/payment status. A bounce is not proof that money failed to arrive, the customer closed their account, or an order was cancelled.

If a product rule requires a reachable contact channel before a subsequent operation, state that rule explicitly and check it on the corresponding command. Never let email webhooks bulk-update unrelated financial or resource states.

## 13. Recovering Contacts Without Creating Bypass Paths

Post-bounce recovery must distinguish fixing an address, clearing a route block, and re-granting contact permissions.

Illustrative flow:

1. Authenticated user or operator opens a contact-update request in the right account/tenant.
2. System checks permissions and requires additional verification matching the change's risk.
3. Create a new pending-verification address version; preserve old version history without overwriting.
4. Verify via a challenge bound to account, contact version, purpose, and expiry.
5. Update ownership/reachability evidence according to actual outcome and policy.
6. Review pending tasks before scheduling new sends.

Never use the unreachable email as the sole method that locks out all recovery, yet the alternate path must be an approved recovery mechanism. A bounce does not permit help desk staff to skip identity proof or change an email merely because a caller supplies a new address.

One successful delivery or completed new challenge does not automatically clear complaints, re-enable marketing preferences, or restore privileges restricted for other reasons. Each state must transition under its own policy.

If the provider maintains a suppression list, removal procedures must follow provider policy and required evidence. Never switch providers or tweak address variants merely to evade blocks. For nonexistent addresses, repeated probe sends are not a safe verification mechanism.

When a contact is edited, old action tokens must still be checked against purpose, version, and invalidation rules. Never automatically transfer reset tokens or approval links meant for an old version to the new address.

## 14. Monitoring Consequences, Sending Reputation, and Audit Trails

Bounces affect both individual recipients and shared sending capacity. If multiple tenants share one sender/provider account, one tenant with poor recipient hygiene can degrade deliverability for others. Application control scopes must align with provider suppression scopes and real limits.

Minimum monitoring:

- Failed recipient attempts by failure family and purpose.
- Delays still under provider retry, terminal failures, and unknown outcomes.
- Feedback failing to match message/recipient or arriving from invalid sources.
- Bounces skipped on the current contact due to stale versions.
- Retries and escalations created, pending, or overdue.
- Route health, templates, destination domains, and integrations showing concentrated error spikes.
- Critical security events or tasks lacking a handling path when email fails.

Mind the denominator. Bounce callback count does not equal failed email count: providers may batch recipients, redeliver events, or emit multiple milestones for one message. Define rates by recipient attempt, event type, and observation window before setting thresholds.

If errors spike together due to a template or sender configuration, pause the affected flow to investigate. Never mark every address in the batch invalid. If one tenant causes excessive errors, throttle that source within policy without disabling critical system-wide alerts.

Audit records should include integration, event ID, message ID, recipient attempt, tenant/contact version, classification, consequence, policy version, and application outcome. Record why a consequence was skipped due to stale version or insufficient evidence to explain why the contact remained active.

Never log OTPs, reset tokens, full email bodies, or unnecessary personal data in regular logs. Diagnostic text is external input—bound it, sanitize for display, and guard against log injection. Permission to process feedback should not simultaneously grant permission to delete consequence history.

## 15. Logic-Abuse Test Matrix

The following cases are proposed test specifications, not a report of tests executed on a live implementation.

| Scenario | Test Condition | Result to Prove |
| --- | --- | --- |
| Spoofed bounce | Submit payload without valid authentication | Contact, account, and workflow unchanged |
| Different source | Validly signed feedback from wrong integration/environment | Target tenant not updated |
| Spoofed account via body | Inject victim's `userId` or `tenantId` | Resolved from internal dispatch; body fields not trusted to pick victim |
| Nonexistent message | Unbound or foreign ID | Held for correlation/quarantine; never looks up user by email to edit |
| Single-recipient bounce | Message has three recipients, one fails | Only affected recipient attempt suffers consequence |
| Mailbox full | Delay/transient error per contract | Does not erase verified status or lock account |
| Policy error | Content/sender rejection response | Does not mark all recipients nonexistent |
| Provider still retrying | Receive multiple delay notifications | Application does not spawn infinite new messages |
| Duplicate callback | Same event delivered concurrently | One logical consequence; no double-counting or duplicate tickets |
| Different event IDs same outcome | Two terminal reports for same recipient attempt | Consequence not duplicated under same causal key |
| Stale bounce | Contact changed version before callback arrived | History saved; new version not blocked |
| Delivery then bounce | Receiving server accepts then fails | Reducer handles semantics properly, preserving both pieces of evidence |
| Out-of-order callbacks | Old delivery arrives after newer bounce | Contact not auto-restored by HTTP order |
| Approval email bounce | Reviewer email undeliverable | Payout stays unapproved; escalation grants no self-approval |
| Password-reset bounce | Reset channel unusable | Does not bypass tokens, MFA, or recovery policy |
| Invalid rerouting | Callback/request includes new `fallbackEmail` | Sensitive data not sent to self-asserted address |
| Bounced invoice | Invoice email fails delivery | Does not alter payment/amount/cancel business record |
| Mid-write failure | Stop after inbox write before consequence/outbox | Recoverable or fully rolled back |
| Retry after lost send response | Provider may already have accepted email | Kept in unknown state; no arbitrary new intent |
| Overbroad unblocking | Verifying contact with active complaint/other preference | Out-of-scope consent/permissions not restored |
| Sender error storm | Many recipients blocked due to config | Fault isolated; accounts not bulk-locked |

For concurrency tests, use independent transactions/connections: one thread handling a bounce while another updates the email or processes duplicate feedback. Re-read committed recipient attempts, contact versions, consequence ledger, outbox, and business state.

A centerpiece test:

```text
Given attempt_114 was sent to contact_42 version 7
And the user completed updating contact_42 to version 8
When a valid bounce confirms attempt_114's recipient does not exist
Then version 7's recipient attempt records the failure
And version 8 is not set to UNREACHABLE by that bounce
And new verification evidence is not erased
And the account is neither locked nor approval altered
And audit clearly records the consequence was not applied to current contact due to version change
```

Another test should make the provider return a policy error for an entire batch: dispatch statuses update properly, with zero bulk "user does not exist" decisions.

## 16. Designs Prone to Wrong Consequences and Incident Handling

| Design | Risk | Required Adjustment |
| --- | --- | --- |
| `onBounce -> user.disable()` | Spoofed bounces or transient failures cause account DoS | Scope consequences to evidence and operation |
| All `Permanent` mean invalid recipient | Message/sender errors falsely block addresses | Classify with scope and subtype per contract |
| Look up user by callback email | Wrong tenant, version, or recipient | Bind provider message and internal recipient attempt |
| Increment counter on every callback | Provider retries multiply consequences | Ledger/constraint keyed by causal key |
| Bounce approval email -> auto-approve | Bypasses authorized approvers | Keep pending state and controlled escalation |
| Undeliverable -> send to request-supplied email | Data leak or recovery takeover | Verified route resolver matching purpose |
| Any delivery clears all blocks | Old callbacks or other emails restore wrong permissions | Dedicated recovery policy and version checks |
| Retries without deadlines/ownership | Send storms, lost reputation, overloaded queues | One retry owner per stage with explicit limits |
| Edit old record on address change | Cannot distinguish historical bounces | Immutable versions and dispatch mappings |

When a bounce-mapping bug wrongly blocks many contacts, pause the faulty consequence consumer or policy, keep persisting feedback durably, identify affected versions/messages, and restore strictly by evidence. Never wipe all bounces or reset everything to healthy just to improve metrics.

Remediation must separate code/config fixes, repairing wrongly updated data, and re-testing the original scenarios. Mistakenly created retry or escalation jobs also require reconciliation, because fixing a mapper does not recall emitted side effects.

When changing providers or feedback profiles, re-verify enums, batching, ordering, event ID scopes, terminal state semantics, and retry ownership. An old adapter continuing to run under new semantics can apply wrong consequences even when payloads still parse cleanly.

## 17. Design Exercise

Design a consequence policy for three email types: newsletters, new-email verification, and payout approval requests. For each type, specify:

1. Separate state tables for send attempts, contacts, verification evidence, and business state.
2. A decision table for transient failure, invalid recipient, sender policy failure, suppression, and unknown.
3. The binding chain from provider integration to contact version.
4. Deduplication keys at the feedback layer and the business-consequence layer.
5. Retry owner, deadline, and escalation path when undeliverable.
6. A recovery workflow that neither expands consent nor bypasses identity proof.
7. Three tests covering spoofed callbacks, stale callbacks, and concurrent callbacks.

Then verify your design: given a concrete bounce, can you pinpoint which send failed, which consequence is permitted, which contact version is affected, and which business states must remain untouched?

The consequences of an email bounce must be bounded by evidence, recipient scope, and business rules; delivery failures must never create permissions or break approval gates.
