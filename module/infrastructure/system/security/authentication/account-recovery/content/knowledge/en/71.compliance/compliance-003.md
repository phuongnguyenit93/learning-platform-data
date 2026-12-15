# User consent requirements

## 1. Why does consent need dedicated design for account recovery?

A user loses their phone and cannot use the MFA app or passkey on the old device. The system proposes verifying via a registered recovery method, potentially escalating to identity verification when policy requires. An "I agree" button appears on screen.

If the system only stores `consent = true`, operations cannot tell what the person agreed to: sending a code, using ID document photos, recording a call, replacing MFA, or receiving marketing. Nor does it prove the person clicking the button is the account owner.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, consent must sit alongside identity verification, anti-abuse, single-use tokens, and session control. These are independent conditions of a secure recovery flow. A consent record does not itself create permission to change a password, remove MFA, or bind a new passkey.

This lesson belongs to the Compliance chapter and focuses on turning consent requirements into enforceable, explainable behavior. After studying it, readers should be able to classify UI actions, build an evidence storage model, and recognize bugs when consent withdrawal runs concurrently with background jobs.

The models, policy names, and interfaces below are illustrative designs. Legal statements are tied to specific sources and scopes; the Vietnamese language of the original lesson does not determine the applicable jurisdiction for a service.

## 2. Separating four concepts often collapsed into one checkbox

| Concept | Actual question | Example in recovery | What does it fail to prove? |
| --- | --- | --- | --- |
| Data processing notice | What activity has the system explained? | Displaying the purpose of using contact numbers and security logs | That the reader consented to all activities |
| Consent for a purpose | Which specific activity does the individual allow by their choice? | Agreeing to receive a post-recovery experience interview invitation | That the person owns the entered account |
| Transaction confirmation | Which specific change is the actor requesting? | Confirming replacement of the MFA method with the newly displayed one | That all related data processing has a valid legal basis |
| Verification evidence | What confidence level has policy reached about the requester? | Checking recovery codes and remaining usable factors | That the person consents to a separate research purpose |

A "Continue verification" button can initiate a business step. To use that action as consent evidence for a purpose, the design must clearly describe the purpose and corresponding choice. Do not automatically turn opening a page or clicking "Continue" into permission to use ID photos for another purpose.

For example, the following two facts must be stored independently:

```text
recovery_action = REPLACE_MFA
action_confirmation = CONFIRMED_FOR_ATTEMPT

optional_purpose = RECOVERY_EXPERIENCE_INTERVIEW
consent_state = DECLINED
```

The logical outcome in this example is that the user is still evaluated for recovery per security policy, while the interview invitation job is blocked.

Another mistake is recording `privacyPolicyAccepted = true` and using it across all APIs. A privacy notice may cover many activities; a single flag does not reveal purpose, content version, actor, or withdrawal time.

## 3. Determine processing basis before designing consent collection

### 3.1. Scoped legal examples

Within GDPR scope, consent is one basis under Article 6 alongside other bases. Article 7 governs demonstrating and withdrawing consent. For biometrics aimed at unique identification, Article 9 must also be examined; explicit consent is only one potentially applicable condition. One cannot infer that every selfie belongs to the same processing category. [Source: GDPR, Articles 6–9](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng).

The European Commission describes valid consent as having these elements: freely given, informed, specific, unambiguous, and via an affirmative action; withdrawal capability must also be informed. [Source: European Commission — Legal grounds for processing data](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/legal-grounds-processing-data_en).

EDPB analyzes risks when forcing acceptance of unnecessary processing to obtain a service, or when power imbalances exist. Thus, the wording "agree" does not itself prove the user had a genuine choice. [Source: EDPB Guidelines 05/2020, Section 3](https://www.edpb.europa.eu/system/files/documents/files/file1/edpb_guidelines_202005_consent_en.pdf).

The implementation sections below show how to translate those concerns into a technical model. The exact legal basis for each activity must be established in an assessed policy for the corresponding service and market.

### 3.2. Do not let clients or purpose names decide legal basis

Do not write broad rules such as:

```text
If purpose contains SECURITY, allow processing any data.
If user ticks checkbox, allow transferring data to any vendor.
```

The label "security" does not explain why a data field is necessary. Nor does a checkbox fix an activity that exceeds the designed scope.

Instead, product, security, and data governance teams define each activity. The backend receives an approved configuration, for example:

| Activity | Policy question to resolve | Corresponding technical decision |
| --- | --- | --- |
| Sending recovery messages | Which contact data is used, for what purpose? | Bound message content and recipients |
| Document verification via provider | Which fields are needed, what does the provider do? | Export only data covered by the processing contract |
| Logging anti-abuse events | Which events help investigate impersonation? | Log minimal information per schema |
| Inviting to experience interviews | Is this a separate optional purpose? | Check consent for that exact purpose |
| Replacing authentication method | Which change did the user confirm? | Verify authorization and recovery evidence |

This table does not pre-assign a legal basis to each row. It identifies which decisions must exist before coding.

If an activity's configuration is not yet approved, the right state is `POLICY_REVIEW_REQUIRED`. Do not pick `CONSENT` just to finish a form, nor switch automatically to another basis when a user declines.

### 3.3. Separate purpose from means

"Using vendor X" describes a means or participant, not a complete purpose. "Verifying the requester to decide whether to allow MFA replacement" better describes what the activity serves.

Conversely, "improve the service" is too broad for the backend to determine which jobs may run. In this lesson's examples, use specific purpose codes:

```text
RECOVERY_IDENTITY_CHECK
RECOVERY_SECURITY_AUDIT
RECOVERY_EXPERIENCE_INTERVIEW
```

The same image file might be requested by two different activities. The system must evaluate each activity separately; do not propagate permission to use an image from the verification step to a research job merely because the data is already present.

## 4. Designing interfaces so users understand their choices

### 4.1. Present decisions individually

An illustrative screen can be divided into three blocks:

```text
RECOVER MFA METHOD

Information about the verification step
We will check the evidence you provide to evaluate your request.
See required data, processors, and retention period under "Details".

Change you are requesting
New MFA method: security key just registered in this session.
After completion, sessions within policy scope will be revoked.

[ Confirm MFA replacement ]    [ Cancel request ]

Separate post-recovery option
[ ] I want to be contacted via email for an interview about this experience.
    You can change this choice in "Contact preferences".
```

This is an illustrative layout, not complete notice text. When implementing, "Details" must open prior to deciding and contain accurate content for the exact method being used.

The Confirm MFA replacement button does not simultaneously enable the interview option. Not selecting the interview option does not alter identity verification thresholds.

In this design, the optional item starts unchecked. The backend also starts in `NOT_GRANTED`; do not infer consent from a missing field in a request.

### 4.2. Surface key information before collection

If the system requests ID document images and only afterward explains where the images are sent, the user lacked that information when providing the data.

A more controllable flow is:

1. Backend determines the method and corresponding notice content.
2. Interface displays which data will be requested.
3. User chooses or confirms per the activity's requirements.
4. Backend checks conditions before issuing upload or data-transfer authorization.

The check at step 4 matters because a user can call APIs directly, use an old tab, or alter payloads. A checkbox existing only in the browser does not protect an API.

### 4.3. Preserve choices across language changes and assistive technologies

Each translation of displayed content must map to a managed version. Do not assume Vietnamese and English versions express the same scope merely because they share a key.

The design should store both the locale and the identifier of the displayed content. Control labels must be readable by screen readers; decline buttons and withdrawal paths must be keyboard-accessible.

Do not use short countdown timers to pressure users into deciding on optional purposes. If a recovery token is about to expire, clearly inform users of token status and provide an appropriate way to continue rather than turning a technical timeout into pressure to accept additional data use.

## 5. Consent does not replace account recovery authorization

### 5.1. The requester is not necessarily the account owner

Prior to verification, the `claimant` is only someone making a request. An attacker can enter a victim's email and tick every checkbox themselves.

Therefore, pre-verification records should clearly express:

```text
actor_type = UNVERIFIED_CLAIMANT
recovery_attempt_id = att_7c...
claimed_account_reference = internal_target_reference
ownership_verified = false
```

Do not set `actor_type = ACCOUNT_OWNER` merely because the request contains an email matching an account. Nor immediately update an account's long-term contact preferences based on an unverified actor.

In this lesson's design, the interview purpose is offered only after recovery completes and the user holds an appropriate authenticated session. This layout reduces assigning a claimant's choice to an unconfirmed subject.

If business logic needs a pre-verification decision for a specific activity, the evidence must bind to the claimant and that attempt. Linking it to the account later requires an explicit verification event; do not rewrite history to make it look like identity was known from the start.

### 5.2. Authenticator replacement gate is independent of consent

For MFA replacement, the backend must make an independent decision regarding:

- Recovery attempt still valid and not canceled.
- Evidence meets policy for the method in use.
- Confirmed change matches data held by the backend.
- Single-use execution permission remains valid.
- Risk conditions, cooldowns, and session controls evaluated.

Do not add "consented to interview" to this list. It does not strengthen proof of account ownership.

A useful technical invariant is:

```text
processing_permission != recovery_authorization
```

The left side answers whether a data processing activity may run. The right side answers whether a specific recovery action is permitted. Both may be needed for a step, but they cannot substitute for one another.

## 6. Evidence model by purpose, version, and actor

ICO guidance for UK GDPR mentions recording who consented, when, how, and what information they were given. Document versioning links evidence to the information provided at that time. [Source: ICO — Obtain, record and manage consent](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/consent/how-should-we-obtain-record-and-manage-consent/).

In the illustrative system, an event may look like:

```json
{
  "eventId": "evt_8b12",
  "tenantId": "tenant_example",
  "actorRef": "subject_internal_29",
  "actorAssurance": "AUTHENTICATED_AFTER_RECOVERY",
  "purposeId": "RECOVERY_EXPERIENCE_INTERVIEW",
  "purposeVersion": "interview-purpose-v2",
  "noticeArtifactId": "notice-interview-vi-v4",
  "noticeDigest": "sha256:example-digest",
  "locale": "vi",
  "action": "GRANTED",
  "effectiveRevision": 12,
  "recordedAt": "2026-11-24T08:00:00Z",
  "interactionId": "interaction_41",
  "source": "PRIVACY_PREFERENCES"
}
```

Values are purely to illustrate the schema.

### 6.1. Fields requiring clear semantics

`purposeId` identifies the purpose. `purposeVersion` distinguishes scopes of that purpose. `noticeArtifactId` points to the actual displayed content, while the digest helps detect tampering.

A hash cannot reconstruct original content. If only digests are kept while all copies of the notice content are deleted, the system cannot show what the user read. The design must manage referenced content artifacts with appropriate access controls and lifecycles.

`actorRef` is an internal identifier. It does not itself prove a verification level; that level must be expressed via `actorAssurance` and related evidence.

`recordedAt` comes from the server clock. Client time may be stored as auxiliary data if needed, but must not serve as the sole marker deciding change ordering.

`effectiveRevision` helps distinguish an old choice from current state. Do not use approximate timestamps from two distributed systems to decide which event wins when a system-owned revision is available.

### 6.2. Separate history from current state

Two structures can be used:

```text
consent_event
  History of GRANTED / WITHDRAWN / RECONFIRMED with specific scope.

consent_current
  Currently effective state for tenant + subject + purpose,
  along with purposeVersion and revision.
```

History serves to explain decisions; current state serves pre-processing checks. If the two structures update separately and can drift apart, background jobs may run with stale permissions.

In this example, update history, current state, and outbox within the same transaction. Idempotency keys must bind to tenant, actor, purpose, and operation; do not accept a colliding key from another tenant and return evidence belonging to someone else.

"Non-arbitrary history" also does not mean retaining personal data forever. Evidence lifecycles must be designed alongside access restriction and appropriate deletion mechanisms.

### 6.3. Do not pack secrets into evidence

Do not put passwords, OTPs, recovery codes, full reset URLs, or bearer tokens into consent events. Document photos and biometric contents also should not be duplicated into logs just to prove a button was clicked.

If linkage to verification records is needed, use controlled references instead of copying sensitive data. Dashboards should not display tokens or full contact identifiers.

An internal actor permitted to read consent logs does not thereby gain permission to read all identity evidence. These are two distinct access needs.

## 7. Java model: checking processing permission for an optional purpose

The following example models only the decision for a post-recovery interview job. It does not choose a legal basis, does not authorize MFA replacement, and is not a complete endpoint.

`PurposePolicy` configuration must be loaded from approved backend policy. `ConsentSnapshot` must be fetched from the state store for the exact tenant and subject established by the server.

```java
import java.util.Objects;

enum ConsentState {
    NOT_GRANTED,
    GRANTED,
    WITHDRAWN
}

enum ProcessingDecision {
    ALLOW,
    SKIP_NO_ACTIVE_GRANT,
    SKIP_SCOPE_CHANGED,
    SKIP_STALE_REVISION,
    POLICY_REVIEW_REQUIRED
}

record PurposePolicy(
        String tenantId,
        String purposeId,
        String requiredPurposeVersion,
        boolean approvedForThisConsentFlow) {
}

record ConsentSnapshot(
        String tenantId,
        String subjectRef,
        String purposeId,
        String purposeVersion,
        ConsentState state,
        long revision) {
}

record OptionalJob(
        String tenantId,
        String subjectRef,
        String purposeId,
        long consentRevisionAtEnqueue) {
}

final class OptionalProcessingGate {

    ProcessingDecision decide(
            PurposePolicy policy,
            ConsentSnapshot current,
            OptionalJob job) {

        if (!Objects.equals(policy.tenantId(), job.tenantId())
                || !Objects.equals(current.tenantId(), job.tenantId())
                || !Objects.equals(current.subjectRef(), job.subjectRef())
                || !Objects.equals(policy.purposeId(), job.purposeId())
                || !Objects.equals(current.purposeId(), job.purposeId())) {
            throw new SecurityException("Processing scope mismatch");
        }

        if (!policy.approvedForThisConsentFlow()) {
            return ProcessingDecision.POLICY_REVIEW_REQUIRED;
        }

        if (current.state() != ConsentState.GRANTED) {
            return ProcessingDecision.SKIP_NO_ACTIVE_GRANT;
        }

        if (!Objects.equals(
                current.purposeVersion(),
                policy.requiredPurposeVersion())) {
            return ProcessingDecision.SKIP_SCOPE_CHANGED;
        }

        if (current.revision() != job.consentRevisionAtEnqueue()) {
            return ProcessingDecision.SKIP_STALE_REVISION;
        }

        return ProcessingDecision.ALLOW;
    }
}
```

### 7.1. Why does the job carry a revision yet still read current state?

Suppose the job was created at revision 12 while consent was `GRANTED`. Then the user withdraws, advancing the state to revision 13.

If the job only checks data copied at enqueue time, it will proceed to send the invitation. In the model above, the job must load current state; the `WITHDRAWN` state causes it to be skipped.

If the user grants consent again at revision 14, the old job still must not revive automatically. The new grant may belong to a separate interaction; the system can enqueue a new job if policy allows.

### 7.2. Pure checks do not solve all data races

`decide()` only evaluates input snapshots. After it returns `ALLOW`, a withdrawal may still arrive before dispatching an external request.

Real designs need an explicit commit point between revocation and job execution start. For example, the dispatcher and withdrawal operation share a serialization mechanism per tenant + subject + purpose to record whether the job was claimed for execution or canceled. Do not merely read a cache and send.

Do not claim a database transaction can roll back an already-sent email or data already received by a vendor. For external tasks, define boundaries for sent, pending, and cancelable, and maintain mechanisms to request stops or data handling at the recipient when appropriate.

In production, the service must also enforce caller authorization, CSRF protection matching the authentication mechanism, rate limiting, input validation, and idempotency recording. These sit outside this illustrative function.

## 8. Withdrawal is an enforceable business event

### 8.1. Distinguish three different requests

| Request | Target affected | Behavior in illustrative design |
| --- | --- | --- |
| Cancel recovery | One recovery attempt | Stop the attempt, invalidate pending execution permissions |
| Withdraw interview consent | One optional purpose | Update state and block jobs for that purpose |
| Report "I didn't request MFA replacement" | A security event | Open suspected-compromise handling per workflow |

A user may want to keep their recovered account while no longer participating in interviews. The system must not interpret that action as "cancel account" or "revert to old password".

Similarly, a request to stop pending verification does not equal immediate deletion of all security logs. The system must answer which activities stopped and how data is handled next per those activities' policies.

In the GDPR example, Article 7 allows withdrawal at any time, and withdrawal does not affect the lawfulness of processing based on consent before withdrawal. It is not a mechanism to undo every already-completed transaction. [Source: GDPR, Article 7(3)](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng).

### 8.2. Illustrative withdrawal flow

```mermaid
sequenceDiagram
    actor U as User
    participant API as Optional API
    participant DB as Consent store
    participant Q as Outbox and queue
    participant W as Processing worker

    U->>API: Withdraw interview purpose
    API->>API: Verify actor and request scope
    API->>DB: Write WITHDRAWN and increment revision
    Note over DB,Q: State and outbox in same transaction
    API->>Q: Write replayable change event
    API-->>U: Confirm change received
    Q-->>W: Deliver event
    W->>DB: Read state before claiming job
    DB-->>W: WITHDRAWN, new revision
    W->>W: Skip pending job
```

Outbox events help propagate changes, but are not the sole source of authority. If a worker has not yet received the event, checking state before claiming the job must still catch it.

UI states must also distinguish "withdrawal recorded" from "all vendor deletion tasks completed". If the second step takes time, report separate progress rather than declaring everything done simply because an internal database flipped a flag.

### 8.3. Allowing operations while the user lacks login access

Someone who lost a device cannot always use a normal logged-in session. The design needs an appropriate channel to cancel an attempt or manage ongoing requests.

However, an attempt-cancellation link should not carry permission to edit all account preferences. The capability must be restricted to the granted action, the corresponding attempt, and its expiration window.

If using a token for that action, apply random, single-use, appropriately expiring token design; do not automatically log the user in simply because they just reset their password. These are OWASP recommendations for forgot-password flows. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Do not use a public URL containing only an email address to modify an account's consent: anyone knowing the email could cause modifications or leak status.

## 9. Security notifications and optional messages need separate pipelines

NIST SP 800-63B-4 requires notifications upon recovery within systems applying that guidance. The goal is to help detect fraudulent recovery activity. This is a requirement of a specific technical framework, not a conclusion that every service worldwide carries the same legal obligation. [Source: NIST SP 800-63B-4, Sections 4.2.3 and 4.6](https://pages.nist.gov/800-63-4/sp800-63b.html).

In the illustrative architecture, separate:

```text
Security notification pipeline
  Receives recovery events and approved notification policy.

Optional interview pipeline
  Receives interview requests and checks currently active consent.
```

If a system shares a single `emailOptIn` flag, declining interviews could accidentally suppress MFA-change alerts. Conversely, allowing security alerts should not automatically opt into interviews.

Security notifications must explain the event and how to respond if the recipient did not request the change. Do not mix promotional content into the same template and label the whole thing a security alert.

Besides recipient addresses, control the data inside the message. A recovery alert email does not need to include the used recovery code, ID photos, or the full phone number.

## 10. When ID documents, biometrics, or recovery contacts are involved

### 10.1. Identity verification via provider

Before starting upload, the system must know which activities the provider performs under the approved configuration. If scope is not yet determined, do not send data first and try to obtain supplementary consent afterward.

The design should separate permission to start upload from permission to move the record to analysis. A user might cancel while the file is only temporarily staged; the service must know that exact state.

Do not let a `consent = true` field expand a provider's rights to long-term image retention, model training, or onward sharing. Each activity must go through its own scope decision.

Similarly, naming a step "selfie" does not clarify whether the system is capturing a photo for human review or generating a biometric template for matching. The technical inventory must describe actual processing.

### 10.2. Alternative options must be backed by real workflows

If a product offers manual verification instead of a consent-based method, that option needs an operational path, intake staff, and clear criteria. Do not write "contact support" if support merely sends users back to the same screen.

Alternative options must still satisfy appropriate security policy. "Not wanting to provide a photo" is not a reason for the system to drop all verification and allow binding new MFA.

If policy has no sufficiently secure alternative for a case, the flow should present an inability-to-complete outcome and follow-up process rather than wording that implies adding one checkbox would solve it.

### 10.3. Recovery contact as a third-party subject

When a user designates a recovery contact, the contact's data does not become data usable for all purposes of the account owner.

The model should separate the account owner, the designated contact, role acceptance state, and assistance scope. The contact accepting the role also does not prove every future recovery request sent is legitimate.

Invitation or confirmation messages should minimize account data exposure. Do not put sensitive details into invitations sent to an incompletely controlled address.

## 11. Version changes, tenants, and representative roles

### 11.1. Do not use every UI version as consent scope

Changing a button color does not equate to changing the processing purpose. Conversely, adding a significant data use activity should not be masked by keeping `purposeVersion` unchanged.

In this design, each revision is classified as:

- Presentation edit preserving scope.
- Content clarification requiring compatibility assessment.
- Change in scope, data, participants, or usage.

The assessment outcome determines whether old evidence can continue to be relied upon or a new choice is needed. The backend must not guess from version numbers or treat all translations as mutually interchangeable.

If a new version requires a new choice for an optional purpose, the main recovery flow is still evaluated under its own security conditions.

### 11.2. Consent does not automatically cross tenants

A user sharing the same email across two organizations may interact with two policy sets and two different responsible entities.

Every state query and job execution must include tenant. Do not load consent by `email + purpose` and apply it system-wide.

When migrating accounts across tenants, explicitly decide which history transfers, whether evidence remains valid, and how users are notified. Do not assume migrating login data also migrates all processing permissions.

### 11.3. Organizational accounts and representatives

An administrator authorized to help reset employee MFA does not thereby gain authority to consent to all personal data processing on the employee's behalf.

If a delegation mechanism exists, the system must record the actual actor, representative capacity, scope, and authority check method. Do not share the same `subjectId` for both the operator and the data subject.

For children or guardians, configure according to markets, service types, and assessed rules. Do not hardcode an age from one legal example into a global rule; nor let representative permissions persist indefinitely without a review mechanism.

## 12. Data lifecycle and explainability

An architecture can separate three data categories:

| Data category | Example | Lifecycle design direction |
| --- | --- | --- |
| Recovery operational data | Record awaiting verification | Per attempt lifecycle and case handling workflow |
| Choice evidence | Purpose, version, actor, withdrawal events | Per controlled evidence policy |
| Security logs | Risk decisions, event codes, verification results | Per defined security needs |

Do not pick an arbitrary duration for all categories and call it a legal requirement. This lesson does not set a universal retention day count, because that figure depends on activities and applicable policy.

Deletion workflows must know which data resides in primary databases, object storage, queues, support systems, and providers. Deleting a row in `consent_current` does not guarantee operational data copies have been handled.

At the same time, do not delete withdrawal state in a way that causes old jobs to misread it as "never had a choice, so allowed to run". Absent state must have safe semantics for optional purposes: no active grant.

When a user requests an explanation, the system should answer with structured data: which activity ran, for which purpose, under which version, and which state was in effect at execution claim time.

## 13. Typical implementation mistakes and how to detect them

| Mistake | Scenario exposing the bug | Remediation design |
| --- | --- | --- |
| Single flag for all purposes | Declining interview drops MFA alerts | Separate policies and pipelines by purpose |
| Client decides processing basis | Request sends `basis = APPROVED` | Backend alone loads approved policy |
| Claimant treated as account owner | Entering someone else's email modifies preferences | Record assurance and verify actor |
| Checking consent only at enqueue | Withdrawal occurs while job sits in queue | Re-check at execution claim time |
| New grant revives old job | Consent rev 12 withdrawn then re-granted at 14 | Bind jobs to appropriate revision |
| Storing only notice hashes | Cannot show what text was displayed | Manage referenced notice artifacts |
| Confusing recovery cancel with withdrawal | Withdrawing interview cancels new login access | Separate actions and impact scopes |
| Cross-tenant consent | Identical emails share choices | Enforce tenant checks at every layer |
| Logging too much in audit | Consent logs contain reset URLs and IDs | Use references, exclude secrets |
| Evaluating then sending from stale cache | Withdrawal slips between the two operations | Design commit points and concurrency control |

These scenarios are design and verification criteria for a system to be implemented, not a guarantee that the Java example handles all of them.

When inspecting a concrete flow, trace a recovery attempt from the UI through APIs, state stores, queues, and vendors. At each point, identify the actor, purpose, version, and execution authority being used.

An explainable decision needs more than a record saying "agreed". It must link a specific choice to the right operator, right activity, and right state at processing time while keeping anti-takeover controls operating independently.
