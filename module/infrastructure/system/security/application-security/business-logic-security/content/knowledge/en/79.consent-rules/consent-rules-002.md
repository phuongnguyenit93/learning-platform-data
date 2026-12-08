# Consent version

## 1. What does consent versioning protect?

**Consent version** is the method of identifying and versioning the content, scope, and process used to obtain consent. The system needs to know which choice a person made, for which purpose, after being provided which content, at what time, and which activities that choice still permits today.

A single `consent = true` column cannot answer those questions. A pair like `consent = true, version = latest` can also be wrong if the server automatically assigns the newest version that the user was never shown.

For example, the first version asked to receive a newsletter via email. A later version added SMS messages and data sharing with a group of partners. Someone who chose to receive emails under the old content does not automatically gain the two new choices just because the system published a new document.

In the **Consent Rules** chapter of the business logic security module, consent versioning must work together with business invariants, state machines, object-level authorization, transactions, idempotency, and abuse-case testing. The goal is to preserve the exact link between the collected evidence and the data usage permissions actually granted.

Legal reference example: GDPR Article 7 requires the data controller to be able to demonstrate consent when processing is based on consent, and also establishes the right to withdraw. This source applies within the scope of GDPR; this lesson uses illustrative engineering models and does not assume every product shares the same applicable rules. See [GDPR, Article 7 on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/).

After this lesson, you should be able to design versioned data, accurately record choices, evaluate current validity, and prevent version changes or request replays from expanding permissions beyond the user's intent.

## 2. Distinguishing types of versions

The word `version` is easily overloaded across different objects. Name them clearly:

| Type | What is identified | Example | Role |
|---|---|---|---|
| Consent definition version | Purpose, processing scope, and meaningful choices | `newsletter-email-def-3` | Defines what the user is being asked to permit |
| Document or notice version | Specific content provided | `newsletter-notice-3.1` | Traces the exact text and translation used |
| UI or flow version | How choices are displayed and collected | `preference-form-8` | Explains the interaction flow and capture method |
| Subject state revision | Order of choice changes on a scope | `revision=17` | Concurrency control, prevents stale requests from overwriting |
| Evaluation policy version | Rules determining which records permit an activity | `consent-evaluator-6` | Traces data usage decisions |
| Schema or API version | Data transmission and storage structure | `api-v2` | Technical compatibility; does not describe consent scope itself |

A translation fixing punctuation may create a new notice version while the scope definition remains unchanged. A change adding a new usage purpose must be evaluated for business meaning, even if the development team keeps the same endpoint or schema.

State revision is also independent of definition version. A user can grant and then withdraw the same definition; each action increments the revision even though the proposed content did not change.

Do not compare document versions as strings to infer permission, such as `acceptedVersion >= requiredVersion`. Release order does not prove scopes are equivalent or inclusive. Versions across languages, products, and purposes do not necessarily sit on a single numeric axis.

## 3. Define consent scope before numbering versions

A scope may require the following dimensions, depending on product policy:

```text
Data subject and data controller.
Usage purpose.
Activity types and relevant data categories.
Contact channel or processing destination when meaningful.
Recipient or partner groups defined by policy.
Conditions, duration, and withdrawal method.
```

Not every system needs every dimension in its primary key. However, differences meaningful to the choice must be represented and checked. If email and SMS are two independent choices, a record for email cannot be used as permission to send SMS.

Illustrative hypothetical catalog:

| Definition | Scope | Choice |
|---|---|---|
| `NEWSLETTER_EMAIL_V1` | Send platform newsletter via email | Separate grant or decline |
| `NEWSLETTER_EMAIL_V2` | Re-evaluated email scope described with updated text | Collect choices per approved transition policy |
| `PROMOTION_SMS_V1` | Send offers via SMS | Independent choice from email |
| `PARTNER_OFFERS_V1` | A specifically described partner sharing or contact scope | Must not be inferred from receiving the newsletter |

Accepting terms of service, acknowledging receipt of a privacy notice, and consenting to a processing purpose must be distinguished in the model. Do not automatically turn a general acknowledgment action into all consent choices.

Activities not based on consent must be identified and governed by their own rules. Do not use an "agreed" flag to justify every processing activity, nor switch processing bases in code just to continue an activity after the user withdraws.

## 4. Business invariants

A design can start from the following invariants:

1. **Do not upgrade versions on the user's behalf:** choice records reference the exact version and content used to capture the choice.
2. **Do not silently expand scope:** changes to documents, schemas, or policies do not automatically add purposes, channels, or recipients to an old grant.
3. **Do not grant permission from missing data:** no choice yet, insufficient evidence, or indeterminable version must not be interpreted as consent.
4. **Do not cross subject and tenant boundaries:** a person may only change their own choices or those of someone for whom they hold verified delegation authority.
5. **Do not let stale requests resurrect permission:** a grant command created before a withdrawal must not overwrite newer state by arriving late.
6. **Do not multiply effects on retry:** an idempotent operation must not create multiple consent events or multiple triggered tasks.
7. **Do not equate a receipt with current validity:** having a historical consent record does not prove processing is still permitted today.
8. **Do not alter history to match the present:** published versions and recorded events must be managed to remain reliably traceable.

For an activity determined by policy to require consent, the permission condition can be expressed as:

```text
ALLOW when:
  there is a valid choice record for the right subject and scope
  AND the scope's current state is GRANTED
  AND not expired under policy, if applicable
  AND the definition and evidence are permitted for this activity
  AND the requested activity is within the granted scope
  AND all other authorization and data controls are satisfied.
```

A customer's consent does not grant every employee permission to read their data. Accessor authorization, work purpose, and data scope still need separate checks.

## 5. Traceable data model

Data can be separated into four groups:

### 5.1. Definitions and published content

```text
consent_definition
  definition_id
  controller_id, tenant_scope
  purpose_id, scope_schema
  definition_version
  lifecycle_status
  capture_policy_id

consent_notice_artifact
  artifact_id
  definition_id
  notice_version, locale
  content_digest
  immutable_content_reference
  form_version
```

`content_digest` helps detect content changes if digest generation and the reference store are protected. It does not prove the user read or understood the content, nor does it replace retrievable content records.

If a screen has multiple sections or related documents, store a manifest of the exact set of content used. Do not merely keep a URL pointing to a page that is continuously overwritten with the latest content.

### 5.2. Choice records and evidence

```text
consent_event
  event_id, aggregate_id, revision
  subject_id, actor_id, actor_authority_reference
  tenant_id, controller_id, purpose_id, channel_scope
  decision: GRANT | DENY | WITHDRAW
  definition_id, notice_artifact_id
  presentation_id, interaction_method
  server_recorded_at
  client_observed_at_if_needed
  command_id, evidence_reference
```

`subject_id` is the person whose choice is recorded; `actor_id` is the person or system executing the command. The two values may differ when valid delegation exists. Evidence of delegation authority must be verified; an `actingFor` field from the client is insufficient.

Server recording time is used for processing in the designed order. Client-side time, if stored, is only supplementary data; do not use it to arbitrarily place an old grant after a withdrawal.

### 5.3. Current state by scope

```text
consent_state
  aggregate_id
  tenant_id, controller_id, subject_id, purpose_id, channel_scope
  state: UNSET | GRANTED | DENIED | WITHDRAWN
  current_grant_event_id
  revision
  valid_until_if_applicable
  updated_at
```

The aggregate key must reflect the defined choice-change scope. A corresponding unique constraint helps avoid creating two independent current states for the same scope.

If a scope needs multiple concurrent grants, a finer-grained model can be used. Regardless of the model chosen, withdrawal must identify the affected grants and must not automatically re-activate another old grant.

### 5.4. Version applicability policy

Policy must separately answer:

- Which version is currently allowed to **capture new choices**?
- Grants under which versions still satisfy **a specific activity**?
- Which changes require collecting a new choice and which scopes are affected?
- When is a version kept solely for **evidence lookup**?

Retiring a version from new capture does not necessarily invalidate all historical grants. Conversely, a fully archived document does not mean grants under it permit a broader new activity.

## 6. Version lifecycle and choice lifecycle

### 6.1. Definition lifecycle

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> APPROVED: Review content and scope
    APPROVED --> PUBLISHED: Publish with authorization
    PUBLISHED --> CAPTURE_RETIRED: Retire from new choice capture
    CAPTURE_RETIRED --> ARCHIVED: Retain per evidence policy
```

In this model, a published definition must not be edited in place. If content adjustments are needed, create a new version and assess the impact. Authoring, approval, and publishing permissions must be separated; clients must not set a definition to `PUBLISHED` on their own.

`CAPTURE_RETIRED` only describes the ability to capture new choices. Validity of old grants is governed by the data usage policy, not inferred solely from a document status name.

### 6.2. Subject choice lifecycle

```mermaid
stateDiagram-v2
    [*] --> UNSET
    UNSET --> GRANTED: Valid grant choice
    UNSET --> DENIED: Decline choice
    GRANTED --> WITHDRAWN: Withdraw
    DENIED --> GRANTED: Valid new choice
    WITHDRAWN --> GRANTED: New consent with current context
```

Each state transition must generate an event and increment the scope's revision. The arrow from `WITHDRAWN` to `GRANTED` must be a newly verified choice, not a replayed old request or a migration.

`RECONSENT_REQUIRED` can be an evaluation outcome for an activity or an additional workflow state. Avoid overwriting historical grant records to say "agreed to new version". For example, an old email grant might remain usable for the old email scope per policy, while a new partner-sharing activity remains blocked.

Expiration must also be evaluated against trusted time and policy. Do not merely wait for a cron job to flip a flag while continuing to allow access during the window before the job runs.

## 7. Binding choices to the provided content

A capture flow can work as follows:

1. The server selects the definition and artifact permitted for display in the product, tenant, and locale context.
2. The server creates a `presentationId` or protected token bound to the appropriate subject or session, definition set, artifacts, choice scope, expiration, and observed state revision.
3. The UI displays the exact content and captures each choice per contract.
4. The client submits the choice along with the presentation reference and an idempotency key.
5. The server loads presentation evidence and verifies authorization, scope, expiration, version, and revision before writing.

Example request for one scope:

```json
{
  "presentationId": "presentation-81",
  "definitionId": "NEWSLETTER_EMAIL_V2",
  "noticeArtifactId": "notice-email-v2-vi-1",
  "choice": "GRANT",
  "expectedRevision": 12,
  "idempotencyKey": "cmd-6df2"
}
```

These IDs are still untrusted input. The server must cross-check them against the issued presentation and the subject's scope. Do not trust a client-supplied `noticeHash` or `version` without verifying against the server-side content source.

A server-issued presentation is part of the process evidence. It does not prove a human fully read the content. UI quality and clarity must still be designed and tested.

Do not pre-select all items and turn missing fields into `GRANT`. With multiple choices, clearly define whether an absent field means unchanged, unselected, or invalid data. A command updating one item must not automatically enable the others.

Session-cookie-based flows require appropriate protections against forged requests. Authentication, subject-level authorization, and presentation checks must still be enforced whether the client is web, a mobile app, or an internal integration.

## 8. Deciding when a new choice is required

Do not use a single rule like "incrementing version always re-prompts everyone" or "once agreed, valid for all future versions". You must evaluate what changed and the intended activity.

| Change | Question to evaluate | Applicable engineering handling |
|---|---|---|
| Typo or layout fix | Does it change meaning and choices? | Create new artifact, keep historical artifact references intact |
| Translation update | Are scope and meaning still equivalent? | Approve translation, manage relation to definition explicitly |
| Adding a contact channel | Did the user choose the new channel? | Separate scope and capture choice for the new channel |
| Adding a usage purpose | Does the old grant cover the new activity? | Do not grant new permission without appropriate conditions and choice |
| Changing data categories or recipients | Does the old description still match planned processing? | Re-evaluate scope and grant acceptance policy |
| Narrowing an activity | Are there other changes affecting validity? | Approve applicability rules without editing old grant content |
| Fixing a capture-flow bug | Does old evidence still meet requirements? | Scope the impact; re-capture may be necessary |

In the GDPR context, the EDPB notes that when processing operations change significantly, obtaining new consent may be necessary, and maintaining evidence must show what content was provided when collecting the choice. This is a reference basis for change evaluation, not an automatic rule derived solely from version numbers. See Section 5.1 of [EDPB Guidelines 05/2020 on consent](https://www.edpb.europa.eu/system/files/documents/files/file1/edpb_guidelines_202005_consent_en.pdf).

The system should have approved transition decisions, for example:

```text
Sending email newsletter under the old scope:
  May accept a V1 grant if current conditions still satisfy policy.

New SMS sending activity:
  Email V1 grant does not satisfy it.
  Requires a valid choice for the SMS scope.
```

Compatibility relationships must be managed explicitly by activity and scope. Do not assume V2 always subsumes V1 or V3 is always stricter than V2. If the applicability relationship cannot be determined, block the consent-requiring activity and route the user into the appropriate capture flow.

A scope change can cause the evaluation result to be `NEEDS_NEW_CHOICE` without deleting prior evidence. This state must not cause the system to automatically turn on the choice when the user continues using the product or merely closes a dialog.

## 9. Transactions to accurately record version and choice

A consent command typically needs to update multiple places:

```text
Check authorization and presentation.
Check that the definition is permitted for new capture.
Check state revision.
Write the choice event.
Update current state.
Mark presentation as consumed per contract.
Write outbox and complete idempotency.
```

Related write steps must have a consistent boundary. Do not leave state as `GRANTED` without evidence, or emit trigger events while the choice-recording transaction rolled back.

The following Java pseudocode illustrates a grant command. The APIs are design contracts, not library classes you can copy and run directly:

```java
ConsentReceipt grant(Principal principal, GrantCommand input) {
    inputBounds.check(input);
    var actorScope = consentAuthority.resolveForAuthenticatedActor(principal);
    var command = commands.normalizeAndFingerprint(input);

    return transactions.required(() -> {
        var claim = idempotency.claimForUpdate(
            actorScope, "CONSENT_GRANT", command.key(), command.fingerprint());
        if (claim.isCompleted()) {
            // Returning an old receipt does not mean the grant is still valid.
            return receipts.withAuthorizedCurrentState(actorScope, claim.result());
        }

        var presentation = presentations.requireScopedAndLock(
            actorScope, command.presentationId());
        var captureRules = registry.lockCaptureRules(presentation.definitionId());
        var state = states.lockOrInitialize(
            actorScope, presentation.consentScope());

        presentation.requireUnconsumedAndUnexpired(clock.instant());
        presentation.requireMatches(command);
        captureRules.requireCapturable(presentation, clock.instant());

        // The observed revision sits inside the protected presentation.
        // The client cannot merely change expectedRevision to revive a stale form.
        state.requireRevision(presentation.observedRevision());
        presentation.requireExpectedRevision(command.expectedRevision());
        authority.requireCanRecordForSubject(actorScope, presentation.subject());

        var event = events.appendGrant(
            state.key(), state.revision() + 1, presentation,
            actorScope, claim.commandId(), clock.instant());
        states.applyGrant(state, event);
        presentations.consume(presentation, claim.commandId());
        outbox.insertConsentStateSnapshot(event, state);

        var receipt = receipts.forRecordedEvent(event);
        idempotency.completeInSameTransaction(claim, receipt);
        return receipt;
    });
}
```

Implementations must define how the initial state row is created under a unique constraint, how concurrent claims are locked, and a consistent lock ordering. If claims are managed via a lease outside this transaction, add current-ownership checks and recovery mechanisms so two processes cannot both produce effects.

`presentation.requireMatches` must bind exact definition, artifact, locale, and allowed choice. It must not merely check that the presentation exists. `captureRules` must be coordinated with publishing or retiring capture versions so there is no gap where one policy is checked and another out-of-contract policy is committed.

The outbox records the intent to publish an event in the same transaction as the data. Outbox delivery can still repeat, so consumers need event identifiers and appropriate state-application rules.

Do not send a trigger request directly to an external system and expect a database rollback to retract it. Use an outbox or a consistency and compensation protocol designed for the actual architecture.

## 10. Handling stale forms, concurrency, and operation ordering

### 10.1. Version changes while the user is viewing

Suppose the user is shown V1 and then the system publishes V2 before they click agree.

There are two common capture policies to consider:

- V1 is still permitted for capture during a transition window: the grant can be recorded under the exact V1 and displayed artifact if other conditions hold.
- V1 has been retired from capture: reject the new grant under V1 and provide a new presentation; do not automatically record that the user agreed to V2.

An error code can be represented in the API contract as follows:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
Cache-Control: no-store

{
  "code": "CONSENT_PRESENTATION_OUTDATED",
  "message": "The selection content has changed. Please review before confirming.",
  "nextAction": "LOAD_CURRENT_PRESENTATION"
}
```

Loading a new presentation is not a consent action. The UI must capture choices against the new content instead of auto-resubmitting checked boxes for an expanded scope.

### 10.2. Stale grant arriving after withdrawal

```text
Revision 12: current state before opening the form.
Form P is issued, bound to observedRevision = 12.
User withdraws; state transitions to WITHDRAWN, revision = 13.
GRANT request from form P arrives late.
```

The final request must be rejected or require a new interaction per policy, because the presentation is bound to revision 12. Checking only a client-sent `expectedRevision` is weak if the client can change it to 13 while still using form P.

After withdrawing, the user can still grant anew. That requires a current presentation bound to the new revision and context, along with an actually recorded choice. Do not use self-reported timestamps or document ID order to guess the latest intent.

### 10.3. Compare-and-swap state updates

If using optimistic concurrency, an update fragment might look like:

```sql
UPDATE consent_state
SET state = 'GRANTED',
    current_grant_event_id = :newGrantEventId,
    revision = revision + 1,
    updated_at = :serverNow
WHERE aggregate_id = :authorizedAggregateId
  AND revision = :expectedRevision;
```

Accept only if exactly one row is updated. The corresponding event and state must be written in the same transaction. If row count is zero, do not blindly read the new revision and retry the grant; re-evaluate the presentation and interaction preconditions.

A unique constraint on `(aggregate_id, revision)` for events helps protect ordering within the same scope. Revisions must not be reset during deployments, migrations, or document version changes.

## 11. Withdrawal and idempotency across versions

### 11.1. Withdraw the exact scope

The withdrawal flow must identify the scope to stop without forcing the user to agree to the current version first. The fact that V1 is retired from new capture is no reason to block withdrawing a V1 grant.

When withdrawing by purpose and channel, the system must handle all grants in that scope per policy. Do not just turn off a row with `version=latest` and accidentally leave a V1 grant continuing to grant permission. Nor revert to V1 when V2 is withdrawn.

A conservative policy might serialize new withdrawal commands against current state, whereas grant commands require an observed revision. If using revision preconditions for both, provide a way to complete withdrawal on conflict without turning stale forms or new-version acceptance into a barrier.

Withdrawing consent and deleting all data are two operations requiring separate models. Evaluate which data must stop being used, which must be deleted or restricted, and which evidence is kept under applicable policy. Do not keep promotional activities running merely because historical evidence is retained.

### 11.2. Retries must not re-execute choices

| Case | Expected behavior |
|---|---|
| Same key, same content, command already completed | Return receipt per current authorization, create no new event |
| Same key, changed decision or version | Report conflict, do not overwrite processed content |
| Two concurrent requests with same key | Only one command produces business effects |
| New key but presentation already used | Create no additional grant outside presentation contract |
| Retry grant after withdrawal | Recognize old result, do not re-apply `GRANTED` |
| Retry old withdrawal after a new grant | Do not re-apply completed operation just because request replayed |

The idempotency fingerprint must include the affected subject, scope, action type, definition, artifact, presentation, choice, and relevant revision. Keys must be scoped to actor and tenant (or equivalent verified scope) to avoid mixing results across users.

A receipt may report "command X recorded a GRANT event at revision 12", while current state is `WITHDRAWN` at revision 13. These two facts do not contradict each other. The API must separate historical operation outcomes from the conclusion of what processing is currently allowed.

Even when idempotency records expire, command, presentation, and business data constraints must prevent an old command from recreating permission outside the workflow. Anti-replay retention must be defined based on threat model and evidence retention policy.

## 12. Version evaluation at the point of data use

A newsletter service should not merely ask `hasEverConsented(subject)` or compare `version` against a latest-version pointer.

It must evaluate a specifically scoped request:

```text
evaluateConsent(
  subject,
  controller,
  purpose = NEWSLETTER,
  channel = EMAIL,
  operationScope,
  currentServerTime,
  currentPolicy
)
  → ALLOWED(grantEventId, stateRevision, policyVersion)
  → DENIED(reason)
  → NEEDS_NEW_CHOICE(reason)
  → UNAVAILABLE
```

`UNAVAILABLE` is not `ALLOWED`. When mandatory consent conditions cannot be determined, the service must halt or defer the corresponding activity per contract. Other product activities are evaluated by their own rules and are not automatically assumed to need the same grant.

### 12.1. Caches and projections

Caches must be scoped by subject, controller, purpose, channel, and relevant state or policy version. A cache keyed only by `subjectId` can mix email grants with SMS.

Events should contain a monotonically increasing revision within the aggregate scope. If consumers receive full state snapshots, they can apply newer snapshots and ignore older ones per contract. If events only carry deltas, missing a revision may require reloading state or waiting for the missing piece; do not arbitrarily skip gaps.

Example:

```text
Consumer receives WITHDRAWN revision 13 first.
Then receives GRANTED revision 12 due to queue redelivery.

The projection must not revert to GRANTED revision 12.
```

Allowed caches need TTLs or invalidation mechanisms matching revocation requirements. Simply emitting a withdrawal event does not guarantee every service receives it instantly; monitor lag, reconcile, and handle stopped consumers.

### 12.2. Queues and point of effect

Someone appearing on yesterday's campaign list does not prove sending is still permitted today. Workers must re-evaluate conditions at the appropriate execution step, not just at list creation time.

Between the final check and the provider call, races can still occur. Define the point at which decisions take effect and provide corresponding technical guarantees. If strict ordering between withdrawal and dispatch is required, coordinate at the orchestration or execution layer; adding a single cache read does not completely solve it.

A message already accepted by a provider may not be retractable merely by flipping a database flag. The system must distinguish pending work, in-flight commands, and completed effects; do not promise instant cancellation beyond what the architecture actually supports.

Version requirement changes while a job is running must also be considered. A job created while V1 still qualified cannot automatically use V1 for a new scope for which current policy requires a different choice.

## 13. Publishing, rollback, and migration

### 13.1. Publishing a new version

A process can include:

1. Authoring definitions and artifacts for each supported language.
2. Assessing scope changes, evidence, and affected historical grants.
3. Separately approving the new-capture policy and the old-grant usage policy.
4. Verifying UI, API, evaluators, and consumers understand the new version.
5. Publishing at the defined time and scope; recording who approved and executed it.
6. Monitoring stale presentation errors, re-consent demand, and downstream update lag.

Do not bulk-update `acceptedVersion = currentVersion` to clean up data. That makes the evidence claim the user accepted content for which they never made a choice.

### 13.2. Rollback does not reverse choice history

If V2 has a rendering bug and the product reverts to V1 for capture, re-approve whether V1 is still permitted for capture and has an appropriate scope. An application rollback does not resolve that assessment by itself.

Events recorded under V2 still reference V2. Users who withdrew remain withdrawn. Do not restore an old database snapshot that drops newer withdrawals and resume sending from stale state.

Recovery plans must cover content stores, events, projections, caches, and external systems. Revisions and processed-event identification must stay consistent so data replay does not resurrect permissions.

### 13.3. Legacy boolean-only data

When migrating from `marketingConsent=true`, determine what evidence exists regarding subject, purpose, scope, content, and capture flow. Historical documents can be linked if the data source proves that linkage.

If indeterminate, mark an appropriate state or evidence level and block activities requiring a grant that legacy data cannot prove. Do not fabricate versions, locales, timestamps, or artifacts to make records look complete.

When merging accounts, do not OR all booleans and treat all purposes as consented. Verify subject relationships, withdrawal history, and individual grant scopes. A matching email or shared device does not by itself prove two records belong to the same person.

## 14. Auditing and protecting evidence

Evidence must suffice to explain decisions without collecting unbounded auxiliary data. Questions to answer include:

- Whose choice was recorded and who performed the action?
- Which purpose, channel, and definition applied?
- Which artifact, locale, form, and presentation were used?
- Did the command match the revision and capture policy at processing time?
- When using data, which grant and revision did the evaluator rely on?
- How far did a withdrawal propagate to dependent systems?

Published definitions and events are governed by the principle of not arbitrarily altering history. Restricted write permissions, change auditing, tamper-resistance mechanisms, and reconciliation workflows can be used. Hashing content alone does not prevent someone with permissions to edit both the content and the reference hash.

"History is not arbitrarily modified" does not mean keeping all data forever. Retention and deletion policies must be defined for content, evidence, identifiers, and replicas. Keeping evidence for auditing does not turn it into a data source usable for new campaigns.

Useful operational metrics:

| Metric | What it can detect |
|---|---|
| Grants by definition and artifact | Which versions clients are using to capture |
| Expired or retired presentation errors | Stale UIs, skewed caches, or out-of-sync rollouts |
| Revision conflicts | Multiple tabs, late requests, or buggy integration updates |
| Duplicate keys with different content, reused presentations | Retry bugs or invalid replay behavior |
| Activities blocked for needing new choice | Impact of scope changes |
| Withdrawal event lag and projection age | Risk of acting on stale state |
| Mismatches across events, state, and projections | Transaction, consumer, or migration bugs |

Do not put subject data, presentation tokens, or sensitive evidence content into unbounded metric labels. Logs and evidence stores require separate access control, retention periods, and size limits.

## 15. Testing logic attack scenarios

Tests must verify events, current state, outboxes, projections, and external effects. A rejection response is insufficient if state or a campaign was already triggered beforehand.

### 15.1. Version and authorization matrix

| Scenario | Expectation to verify |
|---|---|
| Accept V1 while server advertises V2 but V1 is still capturable | Records exact V1 and provided artifact; does not switch to V2 |
| Submit V1 after capture retirement | Rejects new grant per policy; prompts review of content if needed |
| Tamper `definitionId`, artifact, or digest in request | Cannot bypass presentation binding |
| Switch locale while keeping another language's artifact | Detects inconsistency per contract; does not record false evidence |
| Add SMS channel to an email grant | Does not self-grant additional scope |
| Omit choice items from body | Does not default missing items to enabled |
| Use another person's or tenant's presentation | Rejected for authorization |
| Delegate self-claims authority for subject | Requires verified authority |
| Client sets definition status to `PUBLISHED` | Cannot bypass publication workflow |
| Edit published content under the same ID | Blocked or detected; does not alter historical evidence |
| Increment document version without changing scope | Does not auto-modify old grants; evaluator follows approved policy |
| Add purpose to activity while keeping old version name | Actual scope is still evaluated; does not rely solely on label |
| Application rollback to older release | Does not lose withdrawals or restore historical grants |
| Boolean migration lacking evidence | Does not fabricate valid grants for current content |

### 15.2. Concurrency, retries, and out-of-order events

1. Issue form P at revision 12, withdraw to revision 13, then submit grant from P. State must not revert to `GRANTED` via the stale request.
2. Change `expectedRevision` in request to 13 while keeping P. Server still checks the revision bound inside the presentation and rejects.
3. Submit two grants concurrently with the same key. Only one business result, one new revision, and one corresponding event occur.
4. Reuse the same key with a different decision or version. System reports conflict without overwriting the choice.
5. Commit grant then drop connection before response. Retry returns existing receipt without creating a second event.
6. After grant, perform withdrawal then retry the old grant. Historical receipt must not re-apply state.
7. Replay a completed withdrawal command after a new grant. Idempotency prevents re-executing the old command.
8. Retire V1 while a V1 command is in flight. Outcome must obey capture policy synchronization boundaries and must not record V2 instead.
9. Fail event or outbox write inside the transaction. Do not let `GRANTED` state commit alone.
10. Consumer receives withdrawal snapshot revision 13 before grant revision 12. Projection retains the newer state.
11. For delta-based consumers, drop one revision and deliver the next. System detects the gap and recovers per contract.
12. Simulate unavailable cache or consent service. Activities requiring a grant must not default to permitted.

### 15.3. Testing at the point of effect

- Build a mailing list while grant is valid, withdraw before the worker processes it, then verify re-evaluation and stopping behavior per contract.
- Change scope requirements while a job is running; verify the job does not use the old grant for broader new work.
- Trace a command already accepted by a provider to verify the system accurately records cancellation limits and does not claim to have retracted an unretractable effect.
- Expire a grant by server clock while the projection lacks an expiration event; the evaluator still denies past expiration.
- Cross-check the used grant against its original definition and artifact rather than an updated content page.

## 16. Design exercise

A platform has three independent choices: email newsletter, SMS offers, and a specifically described partner data-sharing program. The website and mobile app roll out updates at different speeds. Some users have old forms open while a new version is published; notification delivery runs through a queue.

Design:

1. Version IDs, language artifacts, revisions, and aggregate scopes.
2. Rules for publishing, retiring capture, evaluating old grants, and requiring new choices.
3. How presentations bind content, subject, scope, and revision.
4. Transactions for events, state, presentations, outbox, and idempotency.
5. How late grants are prevented from overwriting withdrawals, even if clients alter revisions.
6. How withdrawals work across versions without reviving an old grant.
7. Protocols for projections, caches, and pre-effect checks in workers.
8. Rollback plans, boolean data migration, and failure testing between steps.

The design must show what the user chose under which content, which event produced the current state, and which activities are actually permitted. Consent versioning works when historical evidence, current choices, and data usage permissions remain consistent throughout the processing lifecycle.
