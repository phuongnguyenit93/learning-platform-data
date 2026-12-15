# Affected user notification

## 1. Notifications must help affected users act correctly

In account recovery incident response, **affected user notification** is notifying users within the affected scope about what is known, what protective measures have been taken, and what actions they need to take next.

Incidents may involve exposed recovery links, an identity verification flaw, unauthorized MFA changes, a new passkey registered by an unauthorized party, or an account hijacker's sessions remaining active after recovery. Notification content must accurately reflect the event type and level of evidence.

An email stating only "there was suspicious activity" without timestamps, protection status, or how to respond makes it hard for users to act. An email asserting "your account is safe" when old sessions have not been revoked creates a false sense of security.

Technical and operational objectives include:

- Contacting the right people within the affected scope, via appropriate channels.
- Stating confirmed facts and unknowns clearly.
- Guiding next steps without creating new phishing avenues.
- Not disclosing tokens, credentials, identity evidence, or other people's data.
- Tracking planning, sending, delivery failures, and updates.
- Keeping the notification mechanism separate from the recovery privilege-granting mechanism.

NIST SP 800-61 Rev. 3 distinguishes incident notification from response coordination, public communication, and information sharing. Notifying affected parties should be a prepared part of the response process rather than an ad-hoc mailing effort after an incident occurs. [NIST SP 800-61 Rev. 3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf).

This lesson uses illustrative states, templates, and Java code. It describes a design for the account recovery module; it does not represent a live or actually sent notification campaign.

## 2. Distinguishing account alerts, incident notices, and recovery privileges

Do not use one generic "security email" for every event.

| Message type | What is known | Objective |
|---|---|---|
| Recovery request logged | There is a request per the public contract | Tell the user how to proceed if the request is legitimate |
| Authentication factor change committed | A specific change occurred on the account | Help the account owner detect unwanted changes |
| Under-investigation alert | Evidence places the account in a suspected impact scope | Guide protection and update unconfirmed parts |
| Confirmed impact notice | Impact type determined based on evidence | Describe impact, measures taken, and appropriate actions |
| Update or correction | Investigation results change prior information | Correct recipient understanding and instructions |
| Phase-closure notice | Defined conditions have been met | State results, remaining work, and how to continue contact |

A public recovery request does not prove the requester is the account owner. Similarly, a delivered email does not prove the recipient has verified their identity.

OWASP recommends out-of-band notification outside the current session when MFA factors are changed. This helps account owners detect unauthorized replacement, though the notification itself does not replace authorization checks for the factor-change operation. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

### Notifications are not recovery capabilities

A security notice should not implicitly contain privilege to change passwords, remove MFA, or enroll new passkeys. If the product offers a capability-protected report or challenge path, that capability must have its own purpose, expiry, and scope.

Do not use an "I did not do this" button to automatically prove account ownership. Someone holding a forwarded email or a link-scanning system can also hit that URL.

A notification can help intake reports and trigger triage. High-impact changes, such as revoking authentication factors or transferring account control, still require policy-governed authorization.

### Operational notifications and formal notification obligations

User security notifications and contractual, regulatory, or legal notification obligations may relate to each other, yet are not identical. Organizations must determine audiences, content, timing, and responsibilities within their own processes.

Do not infer a universal hour deadline for every incident, jurisdiction, or customer. Decision records must state applicable grounds, accountable owners, and timelines determined for the specific case.

## 3. Identifying affected users using sourced data

A list of accounts with failed requests is not yet a list of compromised accounts. Users active during a deployment window do not necessarily share the same impact either.

Build the impact set from auditable relationships, for example:

```text
Incident
  -> system version or failure condition
  -> recovery operations under that condition
  -> related tokens / grants / credential changes
  -> affected accounts and tenants
  -> appropriate notification content cohort
```

Evidence sources may include operation journals, token issuance/consumption metadata, credential versions, session revocation results, and protected audits. HTTP logs recording only `200` are usually insufficient to establish that a sensitive operation occurred.

### Classifying evidence levels

| Category | Example | Appropriate phrasing |
|---|---|---|
| Confirmed unauthorized change | Mutation not performed by an authorized principal | State confirmed change and remediation taken |
| Potential exposure | Tokens belonged to a dataset accessed without authorization | State potential impact and ongoing investigation |
| Targeted without observed completion | Anomalous recovery attempts, no matching grants or mutations in inspected sources | State indicators and limitations of the conclusion |
| Insufficient data | Partial telemetry loss or unreconciled operation outcomes | State what is undetermined; do not assert safety |
| Out of scope after reconciliation | Evidence excludes the account from impact conditions | Record decision; issue correction if misnotified |

"No evidence seen" must be tied to observation scope. It differs from "proven no access occurred." If logs from one node are missing, notices should not state absolute conclusions merely because remaining nodes recorded no anomalies.

### Versioning the impact set

An audience snapshot should carry `incidentId`, `scopeVersion`, selection criteria, data sources, cutoff timestamp, and subject list per tenant. Do not put full sensitive evidence into files used for sending mail.

When investigation adds new accounts, create a sourced expansion and compute the delta to send. Do not silently edit old lists and lose the ability to explain who was notified based on which evidence.

If someone holds accounts in multiple tenants, notification rights for each tenant must still be evaluated separately. Do not merge emails across the same email address and inadvertently disclose membership in different organizations.

Notifying tenant administrators must also respect delegation scope. Having a system admin role does not automatically grant access to all identity evidence, recovery journeys, or private user content.

## 4. Selecting recipients when contact info may have changed

One of the biggest risks in recovery incidents is reading the current email from the profile after an attacker changed the address. The system could send every alert to the attacker and fail to reach the account owner.

Distinguish:

- Notification address established and verified per procedure.
- Recovery address used to receive codes.
- Contact newly changed within the incident window.
- Address flagged as lost control or no longer belonging to the user.
- Channel that the user or a designated party is authorized to receive that notice type on.

These roles can overlap on one address but should not be conflated in the data model.

NIST SP 800-63B-4 describes account notifications as independent alerts for events like recovery or authenticator binding, while requiring clear instructions for recipients to dispute unwanted events. When applying this standard, cross-check full requirements on addresses and sending triggers rather than inferring compliance merely from having sent an email. [NIST SP 800-63B-4: Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#notification).

### Use contact history, but do not assume old addresses are safe

Change history helps locate channels that existed before the incident. However, an old address might have been lost, reclaimed, or changed specifically because it was compromised. Being "older" is only a signal, not proof of current control.

A recipient resolver must inspect verification origin, change history, compromise flags, tenant scope, notice type, and applicable policy. If a channel is suspected compromised, do not send sensitive details or privileged links to it merely because it was used before.

OWASP also notes that recovery after suspected compromise should not rely solely on newly changed recovery info and restoration should not automatically revert to all old addresses. That is why contacts must be evaluated instead of blindly taking the newest or oldest value. [OWASP Forgot Password Cheat Sheet: Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

### Recipient routing examples

| Channel status in fixture | Illustrative decision |
|---|---|
| Previously verified email, no loss-of-control indicators | Include in plan per notice type and policy |
| Email newly added in suspected takeover under investigation | Do not treat as independent proof; evaluate separately |
| Old email confirmed lost by user | Do not auto-reactivate or send secrets there |
| Push to device bound to suspected compromised session | Do not treat as an independent safe channel just because push delivers |
| No eligible channel available | Record status requiring handling; use organization-designed contact path |
| Designated notification recipient | Verify designation scope and permitted disclosure level |

This table illustrates policy planning examples, not a substitute for all delivery requirements of a specific system. If a notice type requires multi-address delivery, the resolver must follow that requirement and handle per-channel risks per defined procedure.

Do not adopt an address freshly entered by a reporter as the official recipient simply because they say they lost their old email. Changing contact details is a separate step requiring its own evidence.

## 5. Minimum content for recipients to understand and respond

A useful notice must answer concrete questions:

| Component | Required content |
|---|---|
| Why receiving the notice | Event or impact cohort linked to the account |
| What is confirmed | Changes, access, or exposure backed by evidence |
| What is undetermined | Open parts of the investigation, if any |
| Timeline | Timestamp or time range, with explicit timezone |
| What the system did | State only measures actually completed or underway |
| What the user needs to do | Steps suited to credential types and access availability |
| How to report non-participation | Support or reporting path via official channels |
| Next update | Where to monitor and update schedule if planned |
| Anti-spoofing cues | Never ask for passwords, OTPs, recovery codes, or private keys |

Detail level should fit the channel. Content shown on a lock screen should be more minimal than a status page accessible to an authenticated, verified subject.

Do not include IP lists, ID document images, legal identifiers, an attacker's new address, or other accounts' data in default notices. Even partially masked fields can leak unnecessary data.

### Expressing the right certainty level

Instead of "your data is completely safe," state: "We have revoked the recovery links belonging to the set identified in the incident. Review of related authentication factor changes is ongoing."

Instead of "you changed your MFA," state: "The system recorded a change to your account's MFA method at... If you did not perform this, open the application or use official support channels."

If geographic location is inferred from IP, call it an estimated location. Client-supplied user-agents and device names are likewise not proof of who acted; content must be escaped before rendering.

Every notice edition needs a content version and a frozen source-fact basis.

## 6. Notice templates for different situations

The templates below use hypothetical facts to demonstrate structure. Only include an assertion that a measure is complete when the authoritative state source confirms it.

### 6.1. Potential token exposure, usage unconfirmed

Suppose investigators determine a batch of tokens may have been accessed without authorization, have invalidated all tokens in the batch, and have not yet concluded on their usage.

> **Subject:** Security information regarding an account recovery request
>
> We are investigating an incident that may involve information from certain account recovery requests, including a request associated with your account.
>
> We have invalidated the recovery links identified in this group. An investigation into whether those links were used without authorization is ongoing.
>
> If you need to recover access, please open the official application or website yourself to restart following the instructions there. Never send passwords, OTP codes, or recovery codes in email replies.
>
> If you notice account changes you did not make or cannot sign in, contact support through the Support section of the official application or website and provide this notice's reference code.
>
> We will post updates on the official status page accessible from the application.

This template neither claims the account was taken over nor guarantees zero harm. It describes investigation scope and concrete actions the user can take.

If tokens are not yet fully revoked, replace the mitigation sentence with actual status and matching guidance. Do not send premature assurances hoping the backend catches up later.

### 6.2. Confirmed unauthorized MFA change

Suppose an unauthorized MFA change is confirmed, the unauthorized method is revoked, and session revocation is complete per the relevant account policy.

> **Subject:** Security change review needed on your account
>
> We confirmed an unauthorized change to a multi-factor authentication method on your account during the timeframe stated in this notice.
>
> We have disabled the unauthorized method and revoked sign-in sessions within the incident's remediation scope.
>
> Please open the official application or website yourself to view instructions for regaining access and reviewing authentication methods and recovery details attached to your account. If you have lost your remaining methods, use the official recovery support section.
>
> Support staff will never ask you to read OTPs, send recovery codes, or provide passkey private keys over a call or email.
>
> If you believe information in this notice is inaccurate or need further assistance, use official contact channels along with this notice's reference code.

In a real product, add timestamps, impact level, and tailored user actions. Do not tell users to delete all authentication factors before they have a verified alternative access path.

Notices about passkeys should state scope accurately: a credential was registered or revoked—do not assume private keys were extracted from the device.

### 6.3. Correcting a prior notice

A correction should clearly state what changed:

> **Subject:** Update to security notice with reference code …
>
> In our previous notice, we stated that no authentication method changes had been detected in the data inspected at that time.
>
> Additional reconciliation has identified a change requiring attention on your account. The updated guidance below replaces the corresponding instructions in the prior notice.
>
> We have … and are … . You need to … via the official application or website.
>
> Steps unrelated to this change remain as previously communicated.

Blanks must be populated from verified facts when drafting a real notice. This is an editorial frame, not ready-to-send copy.

Do not merely resend the old notice with a tiny extra paragraph at the bottom. Recipients need to recognize there is an update affecting their actions.

## 7. Guiding action without creating another phishing campaign

After an incident, users readily trust urgent messages bearing the service's name. Even a legitimate notification can train dangerous habits if it asks them to enter OTPs on an unfamiliar page or call an unverifiable phone number.

An appropriate design should:

- Let users independently open the official app or website to view notices.
- Use organization-managed domains and sender identities; never build URLs from request `Host` headers.
- Avoid shortened URLs and hard-to-verify redirects on sensitive handling paths.
- Never ask users to reply to emails with passwords, OTPs, recovery codes, or ID photos.
- When identity evidence is needed, route users into a protected flow with dedicated access control.
- Provide support paths users can locate independently via the app, website, or previously saved info.
- Separate support reference codes from bearer tokens carrying access privileges.

If links appear in a notice, they should lead only to controlled destinations matching their stated purpose. Visiting a link must never implicitly change credentials, issue grants, or confirm an event as performed by the account owner.

### Link previews and email scanners

Many systems pre-open links before a human sees the email. Therefore, a `GET` from a scanner must never be treated as "user confirmed," "fraud reported," or "recovery approved."

Landing pages can show limited info and require explicit user interaction alongside necessary authorization checks. CSRF protection, capability purpose checks, and context verification remain vital for state-changing actions.

A report link can submit a signal needing triage, yet that signal does not prove ownership. Abuse controls are needed so someone with a forwarded link cannot lock another user's account indefinitely.

### If the user cannot sign in

Do not require someone who lost all authentication factors to sign in normally just to view how to reach support. Provide minimal public guidance and a recovery process with appropriate assurance levels.

Public guidance should not expose account details, confirm tenant membership, or disclose investigation status to anyone knowing an email. Once appropriate evidence is provided, protected interfaces can display permitted details.

## 8. Processing flow from evidence to notification

An illustrative architecture:

```mermaid
flowchart TD
    A[Verified evidence and events] --> B[Assess impact scope]
    B --> C[Versioned audience snapshot]
    C --> D[Select notice type and content edition]
    D --> E[Evaluate recipients per policy]
    E --> F[Notification ledger and outbox]
    F --> G[Rate-budgeted dispatcher]
    G --> H[Providers and notification channels]
    H --> I[Per-attempt delivery outcomes]
    I --> J[Track missing contacts and updates]
    J --> B
```

An event merely carrying `incident=true` is not authorization to start a mailing campaign. Source authentication, tenant checks, event types, versions, and organizationally authorized workflow decisions are required.

Each logical notice can bind to:

```text
incidentId
subjectId
tenantId
noticeStage
contentRevision
scopeVersion
recipientPlanVersion
policyVersion
evidenceReference
```

Do not embed tokens, full contact histories, or identity evidence into messages used to orchestrate sending. Referencing controlled data sources is usually preferable to copying all details.

### Why both recipient snapshots and pre-dispatch checks?

Snapshots explain why an address was chosen at planning time. Pre-dispatch eligibility checks catch channels freshly flagged as compromised or receiving rights freshly revoked.

The two mechanisms complement each other. Do not replace snapshots with always reading current email, as that can route mail to a hijacker's address. Nor should you send blindly from an old snapshot despite a new compromise alert.

When a recipient plan must change, record the new decision and version per procedure. Old jobs must not silently morph into notifying someone else while the ledger still lists the original recipient.

If no eligible channel is found, hold a status like `CONTACT_REVIEW_REQUIRED` or equivalent with an owner and SLA. Do not mark `NOTIFIED` just to clean up dashboards.

### Tenants and templates are also security boundaries

Display names, sender domains, languages, brands, and support channels must come from authoritative tenant config. Never use caller-supplied data to render official support paths.

Picking the wrong tenant template can leak account relationships or send recipients to an unauthorized support group. Tests must verify subject, tenant, template, and recipient as a unified binding.

## 9. Ledger, retries, and idempotency

A ledger should distinguish at least:

| State | Meaning |
|---|---|
| `PLANNED` | Notice plan and content version exist |
| `READY` | Recipient and dispatch conditions satisfied |
| `RETRY_WAIT` | Awaiting next attempt per policy |
| `SUBMISSION_UNKNOWN` | Provider may have accepted without definitive outcome |
| `PROVIDER_ACCEPTED` | Provider acknowledged request receipt |
| `DELIVERY_REPORTED` | Delivery evidence exists per channel definition |
| `FAILED_TERMINAL` | Stopped under current retry budget |
| `CONTACT_REVIEW_REQUIRED` | Recipient or channel issue requires handling |
| `SUPERSEDED` | Content replaced by another version per defined rules |

Names may vary by implementation. Do not use a single `sent=true` field to simultaneously represent planned, sent to provider, reached device, and understood by user.

A deduplication key for logical notices can bind to:

```text
incident + tenant + subject + noticeStage + contentRevision
```

One person with multiple channels may need multiple delivery jobs under the same logical notice. Hence each delivery job's key also needs a recipient reference or channel destination per the data model.

### Replays and updates are not the same

Replaying the same initial notice and revision should not create a new logical notice. Yet a correction with a new revision must be allowed through, even if the initial notice was already accepted by the provider.

If the key is only `incident + subject`, the system might block critical update notices. If each retry generates a fresh random UUID as the logical key, uncontrolled duplicate sends can happen.

Content edits should not happen under an already-published revision. Store rendered content or a sourced fingerprint to explain which version a user received.

### Provider timeouts do not guarantee non-delivery

When a provider accepts and then drops the acknowledgment, retries can generate two messages. Outboxes and ledgers manage jobs but cannot guarantee external email is delivered exactly once.

Attempt budgets, retry schedules, provider reconciliation where supported, and per-attempt callback correlation are needed. Never grant additional privileges or alter incident scope just because a message was sent twice.

Delivery callbacks, open tracking, and link clicks are distinct signals. Never turn any of them into confirmation that the user read and understood, regained account control, or approved a recovery operation.

## 10. Operational coordination and accessibility

A notification plan needs clear owners: fact verifier, incident coordinator, recipient policy manager, support team, and delivery operator. Fewer people may wear multiple hats in small systems, yet responsibilities must be documented.

Support teams need to know the content version, what is confirmed, answerable questions, and escalation paths. Never put OTPs, tokens, or full identity evidence into broad support scripts.

### Milestones to measure

Measure intervals separately:

- From incident detection to deciding the notification cohort.
- From decision to completing the recipient plan.
- From dispatch eligibility to first attempt.
- From submission to provider acceptance and delivery signals.
- From detecting contact failures to resolution paths.
- From investigation conclusion changes to publishing updates.

A single "notification latency" metric can hide missed audiences or many recipients lacking channels. These milestones serve operations; they do not automatically replace mandatory timelines under applicable obligations.

### Language and usability

Keep reference codes stable, phrasing concise, and separate what was done from what needs doing. Translations must preserve certainty levels: "may be affected" must never turn into "was breached."

Interfaces must be readable by assistive technologies, not rely solely on alert colors, and not place crucial action instructions only inside images. Short SMS or push messages can instruct opening the official app for details without putting private data on lock screens.

Security notices must be managed under the right message category, separate from marketing preferences. When a channel is blocked or disallowed, record the state and handle per policy rather than marking reached or bypassing all provider constraints.

## 11. Java example: verifying recipients, replays, and privileges

The following JUnit framework illustrates three invariants. The first fixture has an established, verified, still-safe channel alongside a new address added by takeover activity. The "still safe" condition is a fixture fact, not inferred solely from address age.

Test transport only captures notices into a synthetic mailbox; planning adapters, ledgers, resolvers, and authorization checks must run through real processing paths.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

abstract class AffectedUserNotificationTest {

    protected abstract Harness isolatedFixture();

    @Test
    void suspiciousContactChangeDoesNotRedirectSecurityNotice() {
        try (Harness fx = isolatedFixture()) {
            fx.prepareAffectedAccountWithSuspiciousContactChange();
            SecuritySnapshot before = fx.securitySnapshot();

            fx.publishNotice(NoticeStage.INITIAL, 1);
            fx.dispatchReadyNoticesWithinBound();

            assertEquals(1L, fx.logicalNoticeCount());
            assertEquals(1L, fx.capturedForEstablishedSafeContact());
            assertEquals(0L, fx.capturedForSuspiciousNewContact());
            assertEquals(0L, fx.capturedForOtherTenant());
            assertEquals(before, fx.securitySnapshot());
        }
    }

    @Test
    void replayIsDeduplicatedButCorrectionCanBeDelivered() {
        try (Harness fx = isolatedFixture()) {
            fx.prepareAffectedAccountWithEligibleContact();

            fx.publishNotice(NoticeStage.INITIAL, 1);
            fx.publishNotice(NoticeStage.INITIAL, 1);
            fx.dispatchReadyNoticesWithinBound();

            assertEquals(1L, fx.logicalNoticeCount());
            assertEquals(1L,
                    fx.capturedForRevision(NoticeStage.INITIAL, 1));

            fx.publishNotice(NoticeStage.CORRECTION, 2);
            fx.dispatchReadyNoticesWithinBound();

            assertEquals(2L, fx.logicalNoticeCount());
            assertEquals(1L,
                    fx.capturedForRevision(NoticeStage.CORRECTION, 2));
            assertTrue(fx.correctionReferencesPriorNotice());
        }
    }

    @Test
    void deliveryCallbackAndLinkPreviewDoNotGrantRecovery() {
        try (Harness fx = isolatedFixture()) {
            fx.prepareAffectedAccountWithEligibleContact();
            SecuritySnapshot before = fx.securitySnapshot();

            fx.publishNotice(NoticeStage.INITIAL, 1);
            fx.dispatchReadyNoticesWithinBound();

            fx.replayAuthenticDeliveryCallback();
            fx.replayAuthenticDeliveryCallback();
            fx.visitNoticeLinkAsPreviewScanner();
            fx.awaitRelatedWorkWithinBound();

            assertEquals(1L, fx.logicalNoticeCount());
            assertEquals(before, fx.securitySnapshot());
            assertFalse(fx.previewCallerCanChangeCredentials());
        }
    }

    enum NoticeStage {
        INITIAL,
        CORRECTION
    }

    record SecuritySnapshot(
            long recoveryGrantCount,
            long passwordVersion,
            long mfaVersion,
            long passkeyVersion,
            long sessionEpoch) {}

    interface Harness extends AutoCloseable {
        void prepareAffectedAccountWithSuspiciousContactChange();
        void prepareAffectedAccountWithEligibleContact();

        SecuritySnapshot securitySnapshot();
        void publishNotice(NoticeStage stage, int contentRevision);
        void dispatchReadyNoticesWithinBound();

        long logicalNoticeCount();
        long capturedForEstablishedSafeContact();
        long capturedForSuspiciousNewContact();
        long capturedForOtherTenant();
        long capturedForRevision(NoticeStage stage, int revision);
        boolean correctionReferencesPriorNotice();

        void replayAuthenticDeliveryCallback();
        void visitNoticeLinkAsPreviewScanner();
        void awaitRelatedWorkWithinBound();
        boolean previewCallerCanChangeCredentials();

        @Override
        void close();
    }
}
```

### Conditions for meaningful assertions

`publishNotice(...)` traverses the implementation's actual event verification, policy selection, and ledger-writing paths. It does not directly insert a finished message into a mailbox while bypassing the resolver.

The `capturedFor...` methods count by recipient reference, subject, and tenant in the fixture. They do not need to print email addresses or private payloads in test output.

`logicalNoticeCount()` counts business records, not attempt counts. The replay test fixture uses transport with clear acceptance and does not simulate dropped acknowledgments. Provider acceptance with lost response needs its own scenario because duplicate deliveries may occur.

`replayAuthenticDeliveryCallback()` uses a callback authenticated within the test environment. Negative cases for invalid callback signatures or credentials must also be added; a forged callback must not update delivery evidence.

`visitNoticeLinkAsPreviewScanner()` sends a read request lacking the account owner's recovery privileges. It must not carry leftover cookies or credential-changing capabilities from another test.

`previewCallerCanChangeCredentials()` verifies authorization decisions at the actual sensitive boundary, rather than merely checking whether the UI renders a button.

Snapshots pull data from authoritative sources and contain no tokens or credentials. Ledgers and audits are permitted to change when sending notices; granting privileges or modifying credentials via callbacks or previews is what must be blocked.

These tests illustrate contract examples for the described fixtures. They do not cover all multi-address requirements, channels, or standards a product may apply.

## 12. Verification matrix before a notification campaign

| Check category | Illustrative scenario | Expectation |
|---|---|---|
| Impact scope | Two accounts with similar requests, only one backed by incident evidence | Do not send impact conclusions to out-of-scope accounts |
| Tenant isolation | Same contact email appears in two tenants | Do not leak incidents or memberships of the other tenant |
| Contact history | New contact added in takeover, prior contact still eligible | Do not redirect independent notice to hijacker's channel |
| Contact compromise | Snapshot channel flagged lost control before dispatch | Re-evaluate and record decision; do not send blindly from snapshot |
| No channel | All recipients ineligible per policy | Status and owner assigned; do not report notified |
| Certainty level | Suspected cohort vs. confirmed-impact cohort | Templates preserve accurate evidence levels |
| Content | Device name contains HTML or control characters | Properly escaped; no injection outside template |
| Sensitive data | Evidence includes tokens, OTPs, ID photos | Never appears in subjects, default bodies, or logs |
| Replay | Same event and revision processed twice | One logical notice per defined key |
| Correction | New revision amends prior conclusion | Not blocked by initial notice deduplication |
| Send ordering | Critical update ready before delayed initial notice | Clear superseding or ordering rules; do not send stale guidance |
| Callbacks | Duplicate or late delivery events | Do not escalate privileges or revive superseded content |
| Link preview | Scanner automatically fetches URL | No unauthorized security actions |
| Provider timeout | Provider accepts then drops acknowledgment | Track unknown outcome; bounded retries |
| Support handoff | User lost all authenticators contacts via official channel | Dedicated verification path; never asks for secrets |
| Translations | Suspicion level and actions differ across locales | Preserve identical meaning and fact versions |

Content can be pre-checked via previews on synthetic data, followed by integration testing with a test provider. Pretty previews do not prove the resolver is right; successful delivery callbacks do not prove the recipient is authorized to know the content.

A dry run should inspect subject counts, tenants, notice types, content versions, eligible channel counts, and cases requiring handling. Exporting all recipients or sensitive evidence into widely shared spreadsheets is unnecessary for this.

For batch sending, verify each batch uses the locked scope/content version and has a way to halt unsent portions if scope errors or data leaks appear. Already-sent messages cannot be recalled by default; corrections and consequence handling belong in the plan.

## 13. Measuring effectiveness without misreading signals

A report can distinguish:

```text
eligibleSubjects
subjectsWithRecipientPlan
subjectsRequiringContactReview
logicalNoticesReady
logicalNoticesSubmitted
providerAcceptedAttempts
deliveryReportedRecipients
terminalDeliveryFailures
correctionsOutstanding
supportReportsAwaitingTriage
```

Do not sum all attempts and call that the number of people notified. One person with multiple channels or retries can appear multiple times in delivery data.

Similarly, a loaded tracking pixel does not prove a user read the notice. Email clients, privacy proxies, or scanners can alter those signals. Clicking a link also does not verify the account owner without appropriate evidence.

### Actionable metrics

- Many subjects lacking recipient plans: check data quality and resolver rules.
- Many contacts needing review: assign owners and designed alternative contact paths.
- Many provider timeouts: inspect backlogs, retry budgets, and uncertain outcomes.
- Many "I did not do this" reports: triage by evidence, not just total counts.
- Many unsent updates: check deduplication keys and superseded states.
- One tenant with divergent ratios: inspect templates, channel configs, and support permissions for that tenant.

Restrict access to dashboards and recipient exports. Even a list of people experiencing a recovery incident is sensitive information usable for social engineering.

## 14. Practice scenario: alerts sent to the hijacker's address

A flaw in the recovery flow allowed a set of operations to change MFA without authorization. Before the incident was detected, several accounts had their contact emails changed. The initial notification job read `profile.email` at send time.

Consequently, some users' emails went to new addresses controlled by the hijacker. Account owners received no alerts; some investigative details were even exposed to the attacker.

This should not be solved by always sending to the oldest email. In other accounts, old addresses may have been legitimately changed or no longer belong to the user.

A remediation plan can include:

1. Lock scope by relevant operations and credential mutations, with versioned evidence.
2. Halt unsent campaign portions if recipient policy is wrong.
3. Evaluate contact history alongside loss-of-control flags, verification data, and recipient scope.
4. Build a new sourced recipient plan; preserve evidence of which messages already went out.
5. Strip unnecessary details from content, especially information aiding investigation.
6. Send appropriate notices and corrections via channels evaluated per policy.
7. Route zero-channel cases into an owner-assigned handling process without marking complete.
8. Verify callbacks and link previews cannot alter grants, credentials, or sessions.
9. Update support guidance to intake users who lost access without requesting secrets.
10. Add tests for contacts changed during incidents and eligibility changes before dispatch.

Misdirected notices must be treated as a separate impact event to evaluate, rather than just deleting jobs and resending. The ledger must retain the recipient plan and content version used to understand consequence scope.

## 15. Completion criteria and handoff dossier

A campaign should not be closed merely because queues are empty. Before recording the notification phase complete, reconcile subject groups and handling states against defined criteria.

| Criterion | Evidence |
|---|---|
| Accurate scope | Audience snapshot, selection criteria, and investigative sources |
| Accurate info level | Content revision tied to facts and cohort |
| Accurate recipients | Recipient plan, policy version, and eligibility outcomes |
| No silent drops | List of missing channels, terminal failures, or pending work with owners |
| Updates not blocked | Ledger of initial, correction, and update notices by version |
| No unintended privileges | Verification results for grants, credentials, and sessions |
| Meaningful delivery tracking | Separate submission, acceptance, delivery signals, and responses |
| Support operational | Support team guidance, escalation paths, and drill outcomes |
| Evidence protected | Read permissions, retention, and redaction for incident data |
| Ongoing update path | Owner and conditions for publishing new content |

"Phase completion" can still include unreachable cases that have documented decisions and owners per procedure. Report counts and remaining handling clearly rather than turning them into "users read it."

Handoff dossiers should indicate final scope and content versions, significant changes from prior editions, open contact statuses, and controlled evidence storage locations. Do not bundle all sensitive data into one broadly distributed summary.

Good notifications help affected users recognize the event, understand certainty levels, and reach a trustworthy handling path. They must coordinate with token revocation, credential controls, identity verification, and session management; sending mail alone does not complete those measures.
