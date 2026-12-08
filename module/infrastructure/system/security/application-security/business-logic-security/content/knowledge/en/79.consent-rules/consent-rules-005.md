# Consent proof: Evidence for consent decisions

## 1. Objectives and scope

**Consent proof** is the set of evidence that explains how a consent decision was recorded: who executed it, for which scope, based on which content, through which action, and at what point in business history.

In the **Consent Rules** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, consent proof must be protected as part of business logic. Threats include self-declaring another person's identity, altering scope after confirmation, skipping verification steps, replaying stale requests, or causing a withdrawn consent to become valid again.

This lesson describes the technical mechanisms for recording and verifying proof per product policy. Which purposes require consent, acceptance criteria, and corresponding durations must be established in policy. Having a checkbox or a database record does not by itself prove all policy conditions were satisfied.

After this lesson, you should be able to:

- Identify the claims a consent proof can support and their limitations.
- Bind proof to subject, purpose, data, channel, recipients, and content version.
- Design a capture flow resistant to payload tampering, subject spoofing, and replay.
- Distinguish historical proof from currently effective consent state.
- Maintain consistency across proof, state machines, transactions, idempotency, and receiving systems.
- Test withdrawal, late confirmation, content changes, and concurrent requests.

## 2. What must consent proof prove?

### 2.1. Verifiable questions

| Question | Appropriate evidence | Limitations to understand |
| --- | --- | --- |
| Who acted? | Authenticated identity or channel-verification mechanism accepted by the product | A valid session does not by itself prove no account takeover occurred |
| Whom did they represent? | Subject relationship and authorization/delegation records if applicable | A caller self-sending `subject_id` does not establish delegation |
| What was consented to? | Normalized purpose, data categories, actions, channel, and recipient group | A `true` flag cannot express scope |
| Based on which content? | Notice artifact, language, UI variant, and immutable version | Storing only the current URL does not preserve historical content |
| What was the confirming action? | Confirmation event and corresponding control verified by the server | Visiting a page or loading an image does not prove a choice |
| When was it recorded? | Server time, revision, and commit outcome | Browser clocks are not a reliable source for ordering |
| Has it been changed or withdrawn? | Event chain and current state within the same scope | Proof of initial grant cannot answer this question alone |

Assurance levels must match the type of subject binding. For logged-in users, actions can bind to the account in a verified session. For unauthenticated email sign-ups, verifying mailbox control only supports claims about that channel; it does not prove a real-world identity or authority to act for another account.

### 2.2. Distinguish presentation, confirmation, and validity events

- **Content published:** the system has an identified notice artifact.
- **Content delivered in flow:** the server served a version for a specific presentation.
- **Choice submitted:** the client sent a confirm or decline action.
- **Choice accepted:** the server verified conditions and committed the state change.
- **Consent currently effective:** history and current policy still permit use within that scope.

A log stating "HTML sent" does not prove the user read and understood the content. Consent proof must record accurately what the system observed, rather than elevating a technical trace into absolute proof of human intent.

### 2.3. Proof does not replace other controls

Consent does not automatically grant permission to edit orders, change prices, bypass approvals, or read another tenant's objects. A data-using task still needs object-level authorization, appropriate purpose, valid state, and relevant invariants.

Similarly, missing consent for one purpose must not be treated as a conclusion for all other purposes. The product must evaluate each flow under its own policy rather than using a single global flag to enable or disable all business operations.

## 3. Normalize scope before collecting proof

### 3.1. A choice must have a defined meaning

Illustrative scope example:

```text
Tenant/product: tenant-demo / customer-portal
Data subject: subject-42
Purpose: PROMOTIONAL_OUTREACH
Data: CONTACT_EMAIL
Channel: EMAIL
Permitted usage/recipient group: FIRST_PARTY_MARKETING
Content language: vi-VN
Notice version: promo-email-notice@4
```

Products may need additional dimensions, but must explicitly define how they combine and match. Do not infer that consenting to email means consenting to SMS, or consenting to one recipient group means permitting all future partners.

The data subject and the actor may differ when a delegation flow exists. In that case, proof must represent both parties separately and reference the delegation evidence required by policy. Do not merely replace `actor_id` with `subject_id` to look like self-confirmation.

### 3.2. Bind scope to versioned catalogs

Purpose codes, data categories, recipient groups, and channels must have managed definitions. If the meaning of `FIRST_PARTY_MARKETING` is silently broadened while keeping the same code, old evidence can be interpreted more broadly than the original choice.

Keep versions of definitions that affect choice meaning. Which changes require re-capture or re-evaluation must be defined by policy; do not migrate historical consent to a new scope merely because a new data structure added fields.

### 3.3. Separate independent choices

In the illustrative flow, promotional choices are presented separately and not pre-selected. Choices differing in purpose or channel must be represented clearly enough for the server to know exactly what was confirmed.

Do not bundle accepting terms of use, receiving operational notifications, and subscribing to promotions into one `accepted_all` field. When policy sets different conditions, proof must preserve those differences.

## 4. Structure of an evidence bundle

### 4.1. Recommended components

| Component | Content |
| --- | --- |
| Identifiers | Proof ID, event ID, linked command/operation ID |
| Subject binding | Tenant, product scope, subject, actor, appropriate authentication/verification method |
| Choice scope | Purpose, data categories, channel, recipient scope, and definition version |
| Presented content | Immutable artifact ID, language, form/control variant, digest reference |
| Action | Grant, decline, confirm, or withdraw; confirmed control and value |
| Context | Presentation/challenge reference, capture source, expected revision |
| Time and order | Server received/recorded time, revision or sequence within scope |
| Policy basis | Policy version, checked conditions, delegation reference if any |
| Outcome | Resulting state, commit outcome, emitted event |

Store only the elements needed for the proof's purpose. IP, user agent, or device info may help in some investigations but are not conclusive identity evidence, and they can themselves be sensitive data requiring governance.

### 4.2. Example consent grant event

```json
{
  "schema_version": 1,
  "event_id": "consent-event-501",
  "proof_id": "consent-proof-501",
  "event_type": "CONSENT_GRANTED",
  "tenant_id": "tenant-demo",
  "product_scope": "customer-portal",
  "subject_ref": "subject-42",
  "actor_ref": "subject-42",
  "actor_binding_method": "AUTHENTICATED_ACCOUNT",
  "purpose_code": "PROMOTIONAL_OUTREACH",
  "data_categories": ["CONTACT_EMAIL"],
  "channel": "EMAIL",
  "recipient_scope": "FIRST_PARTY_MARKETING",
  "scope_definition_version": "promo-email-scope@2",
  "notice_artifact_ref": "promo-email-notice@4",
  "notice_digest_ref": "artifact-digest-74",
  "locale": "vi-VN",
  "presentation_ref": "presentation-811",
  "form_variant": "web-promo-email-v3",
  "affirmation": {
    "action": "EXPLICIT_CONFIRM",
    "control_ref": "promo-email-opt-in",
    "selected_value": true
  },
  "challenge_ref": "challenge-712",
  "policy_version": "consent-capture-policy@6",
  "previous_revision": 4,
  "new_revision": 5,
  "server_received_at": "2026-10-05T09:00:00.100Z",
  "recorded_at": "2026-10-05T09:00:00.120Z",
  "resulting_state": "GRANTED"
}
```

This event is generated by the server after verification and commit per the designed flow. It is not a payload submitted by the client to be trusted as proof. `notice_digest_ref` points to the artifact's digest metadata, not a real digest computed over real content in the example.

If awaiting an additional confirmation step, record the exact pending state. Do not emit `CONSENT_GRANTED` and hope the user completes confirmation later.

### 4.3. Retain presented content in immutable versions

Artifacts should suffice to reconstruct choice meaning: notice text, option names, how controls bind to purposes, language, and scope-affecting parts. For forms with multiple variants, storing only a generic page version may be insufficient.

If content has dynamic parts, keep explanatory parameters without copying redundant personal data. A URL with mutable content or a link to "current notice" does not preserve historical evidence.

Digests help verify whether an artifact changed relative to the referenced content. They do not prove the artifact was actually displayed on screen, that the user read it, or that the action was uncoerced.

### 4.4. User receipts differ from execution permission

A consent receipt can show the user the scope, referenced content, timestamp, and how to manage choices. It should not contain session tokens, challenge tokens, or confirmation flow secrets.

Proof IDs and receipt IDs are only identifiers. Knowing an ID does not grant permission to read records or use data. Receipt lookup APIs must check subject/delegate, tenant, and current requester authorization.

## 5. Reliable evidence collection flow

### 5.1. Bind choice to a specific presentation

An illustrative flow can run as follows:

1. The server identifies subject, tenant, and choice scope permitted for management.
2. The server selects the published artifact, language, and appropriate form variant.
3. Create a presentation/challenge reference bound to scope, actor binding, artifact, and current revision.
4. The client presents the choice; the confirmation action sends back the reference and specific choice.
5. The server checks identity, scope, expiration, revision, and challenge validity.
6. Only after all conditions pass does the server commit the proof and new state.
7. Return the receipt and current state; emit change events to relevant systems.

The challenge binds the protocol to the right content and context. It does not prove the UI rendered properly on a modified client or that the user understood every sentence.

Client-sent fields such as `subject_id`, `notice_version`, `purpose`, or `recipient_scope` must not arbitrarily override data bound on the challenge. On mismatch, reject or require a new presentation per policy.

### 5.2. Verify that an actual confirmation action was submitted

For forms requiring active confirmation, do not infer `true` from missing fields, sending an empty request, visiting a page, or completing another task. The server must check the permitted values and controls for that form version.

Unknown values or unfamiliar purpose codes must be handled explicitly. Do not map every non-empty value to consent, and do not use defaults to auto-expand unselected choices.

Web flows need appropriate defenses against forged requests via user sessions, form origin spoofing, and unauthorized UI framing. Transport over protected channels and session controls are necessary parts of actor binding; they still do not eliminate all risks of session hijacking or shared-device actions.

### 5.3. When there is a channel confirmation step

Products may require additional confirmation via email or another channel. Confirmation tokens should:

- Be unpredictable, time-limited, and usable only for the designed count.
- Bind tenant, subject/channel, scope, artifact, and expected revision.
- Be verified for origin and usage state on the server.
- Never appear in raw form in logs, analytics, or receipts.
- Be invalidated or expire when the related context is no longer valid.

A GET hit to a link should not be sufficient to grant consent in flows requiring active choice. Email scanners, previews, or prefetches can auto-open links. The link can open a confirmation page, then require an explicit confirmation action and re-verify context per design.

Completing this step can prove channel control at the chosen protocol level. Do not present it as absolute proof that a specifically named person read the content or that all other conditions automatically hold.

### 5.4. Do not fabricate proof from imports

A file with a `consent=true` column is insufficient to create proofs as if the user had just confirmed. When importing data from another source, record the source, verification method, scope, and evidence provided by that source.

If only an unverified assertion exists, represent the evidence level accurately and apply the corresponding policy. Do not fill in import time as the user's consent time, or attach the latest notice to historical choices of unknown version.

## 6. Historical evidence vs. effective state

### 6.1. Two data types with different roles

**Proof history** describes events that were recorded. **Current state** is the result of applying history and policy for a specific scope. Do not use the existence of a `CONSENT_GRANTED` event as the sole check for today's usage.

| Illustrative current state | Meaning for a consent-requiring task |
| --- | --- |
| `NOT_GRANTED` | No grant satisfying conditions exists for the scope |
| `GRANTED` | A grant exists and has not lost validity under applicable conditions |
| `WITHDRAWN` | Withdrawn within the recorded scope |
| `EXPIRED` | Expired per grant duration/policy |
| `NEEDS_REVIEW` | Insufficient basis to continue treating as a valid grant under current policy |

Failing to read state is an error or indeterminate check result, not an implicit `GRANTED` state.

### 6.2. Separate challenge lifecycle from consent lifecycle

Challenges can be issued, consumed, expired, or canceled. While awaiting confirmation, the subject does not automatically have a new grant. A pending re-confirmation challenge also does not by itself imply whether an old grant expired or remains valid; that depends on the old grant's separate policy.

```mermaid
stateDiagram-v2
    [*] --> NOT_GRANTED
    NOT_GRANTED --> GRANTED: Valid new confirmation and proof commit
    GRANTED --> WITHDRAWN: Accepted withdrawal
    GRANTED --> EXPIRED: Expired per policy
    GRANTED --> NEEDS_REVIEW: Conditions need re-evaluation
    WITHDRAWN --> GRANTED: Valid new choice with new proof
    EXPIRED --> GRANTED: Valid new choice with new proof
    NEEDS_REVIEW --> GRANTED: Policy-required conditions completed
```

The diagram describes usage states, not allowing a worker to arbitrarily pick transition edges. Each transition needs corresponding preconditions, authorization, and events. When a new choice is required, do not reuse an old confirmation action.

### 6.3. Ordering must be defined per scope

A scope key can be formed from tenant, product, subject, purpose, data categories, channel, recipient group, and normalized scope definition. Set-valued fields must be canonicalized so different element orders do not accidentally create two equivalent scopes.

Each scope has a revision incrementing on committed changes. Timestamps aid explanation, but do not replace ordering mechanisms when two devices send requests close together or client clocks are wrong.

Example:

```text
Revision 5: GRANTED, proof A
Revision 6: WITHDRAWN, withdrawal event B
```

A challenge issued against revision 4 or 5 must not reset state to `GRANTED` after revision 6. A new choice in the appropriate context is required if the subject wants to consent again.

### 6.4. Withdrawal does not erase the historical meaning of old proof

Proof A can still prove the system recorded a grant at revision 5. After B, it does not prove permission to keep using data for that scope.

Receipts or APIs should distinguish "the consent-granting event back then" from "current state". Returning a historical receipt labeled `GRANTED` without context can mislead users or receiving systems into believing the grant is still active.

A withdrawal request must also specify the scope/generation it affects per contract. Version conflicts need clear handling paths so users can update choices while preventing stale messages from losing or restoring an unrelated new choice.

## 7. Transactions and idempotency for proof writes

### 7.1. Invariants to uphold

1. No new `GRANTED` state is committed without policy-compliant proof.
2. Proof must bind the exact actor/subject, scope, artifact, and verified action.
3. Retrying the same command must not create additional business state transitions.
4. Stale or already-consumed challenges must not create new grants outside the contract.
5. Withdrawal events must not be overwritten by retrying an earlier grant.
6. Events emitted to receiving systems must link to committed changes.

Referenced artifacts should be durably published before being used to collect consent. A consent-updating transaction cannot make a document in an external store immutable or durable if the artifact lifecycle was not designed for it.

### 7.2. Illustrative grant write flow

```text
Authenticate actor and verify choice-management permission for subject
Determine canonical scope from server context and challenge

BEGIN TRANSACTION
    Coordinate on scope record using designed locking/version mechanism
    Check command idempotency within exact tenant, subject, and scope

    If command already accepted:
        Verify fingerprint
        Return corresponding historical proof along with current state
        Do not re-apply state transition

    Verify challenge, expiration, and expected revision
    Verify choice, artifact, and scope have not changed
    Verify collection policy conditions

    Mark challenge consumed per single-use rule
    Write immutable proof/event for this confirmation
    Update current state and increment revision
    Write command result and consent-change outbox
COMMIT
```

This is responsibility pseudocode. Implementations need unique constraints and concurrent-request handling; do not merely "read whether the key exists" and write without coordination. All paths modifying the same scope, including authorized admin actions and imports, must uphold corresponding invariants.

If the transaction rolls back, consent must not be announced as effective. Declines may still require separate auditing; if logged only inside a transaction that later rolls back, evidence of the decline is lost.

### 7.3. Retries must not become a new consent

Suppose grant A succeeded, and then the subject withdrew. Resending request grant A because the client lost the response must not create a new `GRANTED` revision. The system can return the old command result along with current state `WITHDRAWN`.

If the same key changes purpose, recipient, or artifact, return a conflict per idempotency contract. Using a new key also does not bypass requirements for a new challenge and appropriate confirmation action.

For withdrawal requests, retry behavior must also be clear: the same command creates no multiple transitions, and must not be confused with a new withdrawal request after re-consenting. Use command identifiers, scopes, and generations/revisions per design.

### 7.4. Outbox supports change propagation, not instant synchronization

Writing to an outbox in the same transaction prevents losing the intent to emit events after commit. Publishers may still deliver duplicates; consumers must handle them using event IDs and per-scope revisions.

Do not claim that this model ensures every system sees events exactly once or simultaneously. Guarantees for execution state must be designed separately considering lag, consumer failures, and reconciliation mechanisms.

## 8. Using proof to make current decisions

### 8.1. Historical proof is an input, not the final result

A task of a consent-requiring type must evaluate:

```text
Does the task scope match the granted scope?
Is the proof sufficient and from a policy-trusted source?
Is the current state of that exact scope still GRANTED?
Does the grant still meet applicable time and version conditions?
Are object authorization, purpose, and other business conditions valid?
```

Do not check by searching for any proof of the subject or grabbing the latest `GRANTED` event while ignoring withdrawal events. A subject can agree to one channel and decline another.

If a communication falls outside the consent-requiring scope under review, use that communication's own policy. Do not convert a promotional purpose into an "operational notice" to bypass consent state.

### 8.2. Consumers must preserve ordering by scope

A revision 5 event may arrive after revision 6 due to retries or out-of-order delivery. Consumers must not overwrite newer state with older events just because they arrived later.

Store revisions or equivalent ordering per scope, detect duplicate events, and reconcile against the authoritative source when data is missing. If receiving a higher revision while missing intermediate revisions, projections can update per the source's contract, but must not assume proof history is complete.

A current snapshot and an event ledger can serve two distinct goals: the snapshot supports validity checks, while the ledger explains history. Both must identify source and version; do not confuse message arrival order with business decision order.

### 8.3. Caches and in-flight changes

A `GRANTED` cache entry can persist after the primary source recorded `WITHDRAWN`. Short TTLs only bound latency partially and do not guarantee instant revocation everywhere.

For tasks needing tight validity boundaries, final decisions must rely on the authoritative source or coordination/versioning mechanisms meeting that contract. If using eventual consistency, publish acceptable latency bounds, measure lag, and handle disconnected consumers.

Do not treat cache misses or read errors as proof the subject consented. For consent-requiring tasks where conditions cannot be determined, execute the designed indeterminate-handling policy.

### 8.4. Queued work and external effects

A campaign may snapshot eligible recipients and send minutes later. If policy requires consent to remain valid at send time, workers must re-check per product protocol; the enqueue-time list is insufficient.

Reading state then calling a provider still leaves a gap if state changes between the two steps. Define the send-commitment point and coordinate that step with consent withdrawal using an appropriate mechanism. Versions or fencing tokens only work if the execution point actually checks them per protocol.

A message already accepted by a provider may reach the recipient after withdrawal. Proofs and audits must distinguish withdrawal recording time, send commitment time, and actual delivery time. Do not promise all messages were retracted merely because an internal record updated.

If the provider response is lost, reconcile via external operation/reference to avoid resending. Consent proof does not substitute for send-effect idempotency.

## 9. Integrity, access control, and proof limitations

### 9.1. Protect the evidence chain

Proof events should be stored under a model preventing arbitrary history modification. Permissions to publish artifacts, write events, read evidence, and run data cleanup should be appropriately separated.

Checksums, signatures, or hash chains can assist tamper detection. Protect keys, digest metadata, and related anchors under the chosen trust model. If the same person can alter artifacts, digests, and reference records without trace, verification value drops significantly.

Signatures or digests verify content/origin within technical limits. They do not prove the actor was genuinely the account owner, the UI was not misleading, or all policy conditions were satisfied.

### 9.2. Distinguish integrity from collection quality

A properly signed wrong record is still a wrong record. For example, the server trusts `subject_id` from a payload and creates proof for someone else; signing that proof afterward does not fix the subject-binding flaw.

When disputes or suspicions arise, reconcile authentication flows, challenges, artifacts, and related facts within permitted scope. Preserve historical events and append investigation findings and corrections rather than altering data to make the system look initially correct.

If evidence is missing, corrupted, or from an untrusted source, reflect that status accurately. A `proof_exists=true` field is insufficient if the artifact cannot be found or does not match the recorded scope.

### 9.3. Data minimization in proof

Do not store phone numbers, plaintext emails, ID document images, or unrelated profile content just to prove a choice was captured. Use authorized references, binding methods, and minimal required data.

If policy requires detailed evidence for special delegation or verification cases, store it in a repository with separate access control and retention rather than scattering it across request logs and general events.

Pseudonymous identifiers can still link to a person. Hashing an email does not automatically make it anonymous; predictable inputs can be matched via trial comparison. Confirmation tokens and session secrets must be treated as secrets, not routine audit metadata.

### 9.4. Access control for lookups and exporting evidence bundles

Users may only view receipts within scopes they are authorized to manage. Support or investigative staff need role-, tenant-, and case-scoped permissions. Do not treat permission to view one receipt as permission to export the entire organization's history.

An exported evidence bundle can include:

- Proof/events and normalized choice scopes.
- Related notice artifacts and form variants.
- Actor/subject binding methods, excluding session secrets.
- Policies and revisions used at capture time.
- Related withdrawal, expiration, or re-consent events.
- Current state along with evaluation timestamp.
- Proof limitations and required audit references.

Exports are also private data requiring recipient control, download permissions, and expiration. Do not include raw tokens or other subjects' data in the file merely because they shared a trace.

## 10. Content changes, retention, and recovery

### 10.1. Notice or scope changes

A typo fix and a change adding purposes or recipients have different impacts. Policy must define how changes are classified and conditions for using old grants.

Technically, always preserve old artifacts by version while needed for proof retention. Do not replace `notice@4`'s content with a new notice and leave all old proofs pointing to it.

When a new choice is required, create a new presentation flow and new proof. Do not change `notice_version` on a historical event to turn it into evidence for unconfirmed content.

### 10.2. Retaining proof vs. continuing data usage

After withdrawal, retaining proof that consent was once granted and withdrawn may still be required under established retention policy. Still holding proof does not permit continuing to process data for the withdrawn purpose.

Conversely, withdrawing one scope does not mean deleting all related records or invalidating every other purpose. The system must apply exact scopes and corresponding policies, avoiding extrapolating one choice change into unrequested business effects.

Proof history, artifacts, current state, and exports may have differing retention needs. Design retention relationships so you do not keep proofs after completely losing content meaning, or purge withdrawal states and cause the system to reinterpret an old grant as still active.

### 10.3. Migrations and restores must not fabricate grants

Legacy data lacking artifacts, provenance, or scope must be classified accurately. Verification or re-capture workflows may be needed per policy, rather than filling in current notices and migration timestamps.

When restoring backups or rebuilding projections, apply withdrawal states and changes newer than the checkpoint. Do not rebuild state from a partial ledger past retention and treat surviving grant events as complete history.

If only a current snapshot from a verified source remains, document its historical explanation limits. Do not generate fake events for unknown steps just to make the evidence bundle look complete.

### 10.4. Metrics to detect drift

Useful metrics include:

- Count of `GRANTED` scopes missing proof or required artifacts.
- Count of expired, consumed, or wrong-revision challenges attempting confirmation.
- Count of stale command retries and fingerprint conflicts.
- Change propagation latency to relevant execution points.
- Pending jobs awaiting state reconciliation after withdrawal.
- Count of proofs failing verification and their reasons.

Separate requests, commands, events, and scopes when counting. A client retrying multiple times does not mean the subject consented multiple times. Aggregate metrics should limit high-cardinality dimensions; keep detailed IDs in access-controlled lookup stores.

## 11. Case study: withdrawal followed by retry of old consent

### 11.1. Context

Subject `subject-42` manages promotional email choices in `customer-portal` of `tenant-demo`. Scope covers `PROMOTIONAL_OUTREACH`, email contact data, email channel, and the identified recipient group. Promotional tasks in this example require the scope to remain valid at send commitment time per product policy.

Notice `promo-email-notice@4` and its corresponding form were published. Before this confirmation, the scope's revision was 4 and there was no active grant. The client sends command A with a challenge bound to the exact revision, artifact, and actor.

### 11.2. Timeline and evidence

| Timestamp | Event | Correct outcome |
| --- | --- | --- |
| 09:00 | Command A confirms validly | Commits proof A and `GRANTED` revision 5 |
| 09:05 | A promotional job is created per policy | Stores scope/operation link; not yet treated as sent |
| 09:10 | Command B withdrawal is accepted | Writes event B, transitions to `WITHDRAWN` revision 6 |
| 09:11 | Client resends command A after losing response | Returns historical proof A and current state; creates no new grant |
| 09:12 | Worker prepares to send pending job | Checks authoritative source; does not commit send since scope is withdrawn |
| 09:20 | Subject opens new form and actively re-confirms via valid command C | Creates new proof C, transitions to `GRANTED` revision 7 |
| 09:21 | Consumer receives event revision 5 again | Does not overwrite projection revision 7; handles duplicate/old per protocol |

Re-consent at 09:20 requires proof of that exact new action. It is not created by retrying command A, an automated schedule, or a delayed grant message.

If instead of re-granting email, the subject wants to consent to SMS, that is a separate scope to evaluate. Email proofs A and C are insufficient to allow sending SMS.

### 11.3. Reading the evidence bundle

- Proof A explains the grant at revision 5, bound to content confirmed at 09:00.
- Event B establishes withdrawal within scope at revision 6.
- Retry audits show command A was not re-applied.
- Worker audits show the job created no new effects during the withdrawn scope window per contract.
- Proof C explains the new grant at revision 7 without modifying proof A.
- Late event-receipt metadata explains why an older event appeared after a newer event in collection stores.

Do not sort events by receipt time and conclude the subject re-consented at 09:21. Distinguish when the source committed a decision from when a consumer observed a copy of the event.

### 11.4. Erroneous outcomes to detect

| Erroneous outcome | Likely related logic bug |
| --- | --- |
| Retry A flips revision 6 to `GRANTED` | Failure to distinguish retries from new choices or check generation |
| Worker sends based on snapshot captured at 09:05 | Missing re-evaluation of validity at point of use per policy |
| Event revision 5 overwrites revision 7 | Using message arrival order instead of scope order |
| Receipt A used as permission to send SMS | Missing scope matching or treating proof as a blanket license |
| Proof A updated to reference new notice | Modifying history instead of creating new proof |
| System deletes B and only sees A on restore | Retention/recovery lifecycle drops withdrawal state |

Each conclusion must check actual effects, such as send operations, committed data, and provider confirmations. A successful response from a preference management API does not prove every worker applied the change on time.

## 12. Testing abuse scenarios

### 12.1. Test matrix

| Scenario | What to verify |
| --- | --- |
| Actor confirms exact scope and artifact | Proof, state, command result, and outbox commit consistently |
| Caller changes `subject_id` to someone else | Checks management/delegation authority; creates no spoofed proof |
| Same subject ID in another tenant | Cannot read or update choices outside permitted tenant |
| Client changes purpose, data categories, or recipient scope | Detects mismatch with challenge; does not expand scope |
| Missing control, invalid value, or empty request | Does not infer a consent action |
| Scanner auto-opens confirmation link | Does not create grant from page load alone in active-choice flows |
| Expired or already-consumed challenge | Does not create new grants outside contract |
| Two concurrent requests using same challenge | Only permitted transition occurs; does not create two independent acceptances |
| Two requests with same command key and payload | Returns consistent result, does not increment revision again |
| Same command key but modified critical payload | Rejects conflict per idempotency contract |
| Old grant retried after withdrawal | Does not restore consent; historical receipt distinguished from current state |
| Late confirmation from form prior to new revision | Does not overwrite newer choice with stale context |
| Re-consent via a valid new action | Creates new proof and links history accurately |
| Required artifact or metadata cannot be verified | Does not declare grant sufficiently proven when conditions fail |
| Transaction fails after writing proof before commit | Does not announce partial state/proof as succeeded |
| Process crashes after commit before publish | Outbox retains changes needing emission per design |
| Consumer receives stale or duplicate event | Does not regress revision; does not assume complete history across gaps |
| Cache still `GRANTED` after withdrawal | Execution point obeys validity contract, does not rely on out-of-scope cache |
| Job waiting to send when state changes | Re-evaluates conditions per policy and records actual outcome |
| Notice or scope definition gets new version | Does not interpret old proof as new scope outside policy |
| Import containing only boolean column | Does not fabricate proof of unverified content, subject, or timestamp |
| Restore from old checkpoint | Applies new changes and withdrawal state per authoritative source |
| Lookup proof or export of another subject | Checks authorization; does not treat unpredictable proof IDs as access permission |
| Exceptions, logs, or dead-letter messages | Do not expose raw confirmation tokens, session secrets, or excessive private payloads |

### 12.2. Verifying final data and external effects

For new grants, verify proof events, current revision, challenge state, and command results. For rejections, verify no grant or unauthorized data-usage trigger outbox was created; attempt audits may still exist per policy.

For retries, do not just compare HTTP status codes. Check transition counts, accepted business proof counts, and send effects on a mock receiving system. One command having multiple attempt audits does not mean multiple valid grants exist.

For concurrency, use synchronization points to place withdrawal, late confirmation, and commits in the exact order to verify. Sending random concurrent requests may miss the race window or produce hard-to-explain results.

### 12.3. Testing proof explainability

Pick a subject and scope, then try answering solely from stored data:

```text
Who confirmed and under which binding mechanism?
What is the exact scope?
Which content and choice variant were bound to the presentation?
Which action did the server verify and commit?
Which revisions changed validity afterward?
At the time a task used data, did the scope satisfy policy?
What is the evidence bundle missing or unable to assert?
```

If answers depend on the current notice, developer memory, or an unsourced boolean flag, improve the evidence model. Solutions should add exact necessary facts rather than logging full personal profiles.

## 13. Self-check questions

**Is a `consent=true` column enough for consent proof?**

No. It does not explain the subject, scope, content, action, source, and change history needed to verify the decision.

**Does having grant proof mean data can be used right now?**

Not enough. You must match scope, check current state and applicable conditions, and uphold object-level authorization and other business rules.

**Why is retrying an old grant after withdrawal not a new consent?**

Because it replays the same historical command/action. A new grant requires context and evidence for a new choice matching the current revision per policy.

**Does storing a notice digest prove the user read it?**

No. A digest supports verifying the integrity of referenced content. It does not prove actual display, reading comprehension, or all choice conditions.

**Does verifying a mailbox prove the real-world account owner consented?**

It only supports claims at the level of the designed channel-verification mechanism. Binding to an account or delegation authority requires corresponding steps and evidence; it must not be extrapolated from mailbox control.

**Should old proof be edited to `DENIED` after withdrawal?**

Do not edit historical events to alter what happened. Record a withdrawal event, update current state, and maintain historical lineage per retention policy.

**What evidence distinguishes two grants before and after withdrawal?**

Separate proofs/commands, separate challenges or presentations, per-scope revisions, and the intervening withdrawal event chain. Timestamps assist explanation but do not replace authoritative ordering mechanisms.

**When does consent proof add value to business logic security?**

When it accurately binds choices to actor/subject, scope, and artifacts, is recorded consistently with state, cannot be replayed to reopen permissions, and is verified alongside current validity at relevant data-usage points.
