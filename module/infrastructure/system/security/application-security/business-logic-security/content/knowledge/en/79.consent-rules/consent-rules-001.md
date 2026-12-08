# Consent capture — Capturing consent with the right scope and evidence

## 1. Objectives and scope

In the **Consent Rules** chapter of the business logic security module, consent capture is the process of receiving a subject's choice and recording it together with the corresponding content, scope, timestamp, and context.

A single `consent=true` column cannot answer what the user agreed to, through which channel, under which notice, or whether that choice is still valid. If a system treats this boolean as a blanket permission, agreeing to receive emails might be interpreted as permission to share data or perform a completely different action.

This lesson focuses on engineering design: business invariants, state machines, object-level authorization, transactions, idempotency, and abuse testing. Which purposes are processed based on consent, their applicability conditions, and permitted scopes must be defined in the product's policy.

The W3C recommends designing consent prompts to understand the user's intent to agree or disagree, rather than maximizing the amount of approved processing. Inspecting and withdrawing a choice should also be easy to access. See [Privacy Principles — Consent, Withdrawal, Opt-Outs, and Objections](https://www.w3.org/TR/privacy-principles/#consent).

After this lesson, you will be able to:

- Model consent by subject, purpose, scope, and version.
- Distinguish between a notice that has been provided, a decision that has been recorded, and current processing permission.
- Design a capture flow that resists spoofing, parameter tampering, and replay.
- Ensure consistency across state, evidence, and events under concurrent requests.
- Test for reuse of stale consent, scope expansion, or binding to the wrong subject.

Field names, durations, and policies in this lesson are design examples. A well-structured record alone does not prove that the entire consent prompt experience matched user intent.

## 2. Distinguishing concepts that are often conflated

| Concept | What it shows | What must not be inferred |
| --- | --- | --- |
| Authentication | The system identified an identity via a login mechanism | That the person agrees to all processing in the session |
| Object authorization | The actor is allowed to operate on a specific resource | That the actor is allowed to record consent on behalf of any subject |
| Notice presentation | A content version was delivered to the client | That the user definitely read and understood it |
| Consent decision | A choice for the requested scope was received | That the choice is valid for another purpose or time period |
| Terms acceptance | An action related to the terms of use | Automatically serves as consent for all optional data processing |
| OS permissions | The app may use the camera, location, or notifications | That the data may be used for all backend purposes |
| Email verification | A person controlled the address at the verification step | That they agreed to receive all types of content sent to that address |

Consent does not replace authorization, state, pricing, or approval checks. A user who agrees to share delivery information still cannot modify an order price, approve someone else's record, or request duplicate refunds.

Conversely, you should not represent every processing activity with the same consent checkbox. Separate processing based on optional choice from processing governed by separate product rules. Withdrawing one choice does not automatically redefine all other business operations.

## 3. Writing an understandable and recordable consent request

### 3.1. Specify what is being asked

A request needs enough context so the user knows what they are choosing:

- Who uses the data or operates the feature.
- The specific purpose.
- The relevant data or data categories.
- The channel, recipients, or sharing scope if it affects the choice.
- The consequences of agreeing or disagreeing.
- How to review and change the choice.

Example:

> Receive promotional offer emails from this store at the address you selected. You can change your choice in notification management.

This phrasing has a clearer scope than "I agree to all terms and to receive information from us and our partners".

Actual content may need additional details, but you should not just provide a long link and assume all intent has been established. The explanation at the point of choice and the detailed notice must be consistent.

### 3.2. Choices must be separable by purpose

In the product example, three purposes are independent:

| Purpose code | Choice being asked |
| --- | --- |
| `PROMOTIONAL_EMAIL` | Receive promotional emails |
| `PERSONALIZED_RECOMMENDATIONS` | Use history to personalize recommendations |
| `PARTNER_DATA_SHARING` | Share the specified data categories with the identified recipients |

Do not use agreement to the first purpose to enable the other two. If the UI has a multi-select button, save each choice with its specific scope; do not merely record "clicked accept all" and lose the list at that point in time.

A choice that was not submitted or is missing from the payload must not be automatically converted into `GRANT`. Nor should leaving it blank be treated as a confirmed decline decision if no action expressed that. `NOT_RECORDED` and `DECLINED` have different semantics.

### 3.3. The experience must not distort the meaning of the record

For optional choices in the example, the UI does not pre-select consent, does not invert button meanings through confusing colors or labels, and does not automatically send `GRANT` when the user closes the dialog.

If the user declines an optional item, the flow must handle the exact consequences explained. Do not state that the item is optional and then silently block unrelated functionality to force re-selection.

Interactions via keyboard, screen readers, and mobile devices must also record the same meaning. A technical record cannot fix a UI bug that makes the actual choice differ from what the server stores.

## 4. Invariants of a consent capture system

Illustrative invariants:

```text
1. An actor must not record a decision for a subject outside their delegation authority.

2. A decision must be bound to a server-issued context:
   tenant, subject, purpose, scope, and published content.

3. GRANT may only be recorded from an explicit choice submission action;
   a missing decision does not default to GRANT.

4. Contexts that are expired, already used, or no longer policy-compliant
   must not create a new decision via the old capture path.

5. Writing current state, evidence, and outbox must be consistent.

6. Retrying the same operation must not create an additional decision or increment the revision.

7. A stale request must not overwrite a newer choice.

8. A receipt for a past decision is not automatically a current processing permission.
```

Delegation authority is a separate workflow: it requires defining who has authority to act on behalf of whom, for which subject, which scope, and with what evidence. Do not use `onBehalfOf` in the payload as a way to self-grant authority.

An internal account must also not directly flip a consent column to `true` for operational convenience. Cases recorded via a call center or authorized channel require a source type, actor, and evidence matching that channel's policy.

## 5. Scoped consent model

### 5.1. Avoid account-wide booleans

A scope key can include:

```text
tenant
+ subject
+ purpose
+ processing_scope
+ communication_channel
+ destination_or_recipient_scope
```

Not every product needs every dimension. For example, if asking to receive promotional emails at a chosen address, the address or contact version may be an important part of the scope. If asking for account personalization, the scope may differ.

The server defines how these dimensions are mapped. The client must not change `purpose` to a broader code or send a recipient wildcard to expand permissions.

### 5.2. Separate actor and subject

- **Subject:** the person to whom the choice applies.
- **Actor:** the person or system performing the capture operation.
- **Source:** the capture channel, such as account settings or a call center.
- **Authority:** the technical basis allowing the actor to record for the subject.

In post-login self-service flows, the actor and subject are usually the same. In delegated flows, they may differ and this distinction must not be lost.

A person uploading data that includes other people does not mean they have captured consent for everyone appearing in that data. Do not generalize content submission permission into delegation authority for every related subject.

### 5.3. Changing an address or purpose requires clear rules

If a user changes their email, the system needs to know whether consent applies to the account's contact type or to the exact chosen address. Do not automatically pick the interpretation most convenient for sending.

If adding a purpose to share with new partners, do not merely rename an old purpose and reuse all old choices. A version compatibility policy and an additional capture flow are needed when the scope has changed.

## 6. Creating a server-managed capture context

### 6.1. Context binds content to action

Before submitting a choice, the client receives a capture context. In the example, each context serves only one purpose for easier control:

```json
{
  "captureContextId": "capture-684",
  "purposeCode": "PROMOTIONAL_EMAIL",
  "scopeRef": "email-scope-12",
  "noticeVersion": "promo-notice-v3",
  "locale": "vi",
  "presentationVariant": "account-settings-v2",
  "expectedConsentRevision": 4,
  "expiresAt": "2026-11-22T09:15:00Z"
}
```

The server stores or can verify the constraints: tenant, subject, allowed actor, purpose, scope, notice version, UI variant, issuance time, and context expiration.

The context ID should be unpredictable in real implementations. Short IDs in examples are for illustration only. The context does not replace authentication and object authorization; knowing an ID must not allow recording choices for someone else.

### 6.2. The notice must be reconstructible

A version must point to immutable content or a controlled archive, including the language and related explanations. A digest can be stored to detect content tampering.

A digest alone does not tell what content the user was shown if the content record is lost. Do not record `version=latest` and overwrite the same document without keeping history.

A "context issued" event is only evidence that the server provided the configuration to the client. It does not prove the user read it, understood it, or that the UI was bug-free. The level of evidence must be described accurately.

### 6.3. Contexts expire and undergo version checks

For example, a context has a 15-minute expiration. When processing a new decision, the server checks expiration against trusted time and checks whether the context is still accepted under policy.

A wording change does not necessarily have the same impact as a processing purpose change. Display content versions and processing scope versions must be distinguished. Rules for accepting old contexts must be explicit, not dependent on the client submitting the latest version number.

If using signed contexts instead of storing everything server-side, you still need to design one-time-use state, idempotency, and revision checks. A signature protecting token content does not by itself prevent an old token from being replayed after a newer choice.

## 7. The API only accepts a choice, not an effective conclusion

An illustrative command:

```http
POST /me/consent-decisions
Idempotency-Key: operation-905
Content-Type: application/json
```

```json
{
  "captureContextId": "capture-684",
  "decision": "GRANT"
}
```

If using cookie sessions, the request must also go through the configured CSRF protection mechanism. Idempotency keys and context IDs do not replace that mechanism.

The following fields must not be decided by the client:

- Actual subject and tenant.
- Final effective state.
- Purpose or scope differing from the context.
- Server recording time and effective time.
- Substitute notice version.
- Delegated actor or what level of evidence is considered sufficient.
- Consent duration and subsequent data usage permissions.

The schema must explicitly handle unknown fields and invalid decision values. Do not use type coercion rules like "non-empty string is true"; `"false"`, `null`, and missing fields must have defined behavior.

If a command covers multiple purposes, each decision must bind to the right context or structured context set. You must specify whether all succeed atomically or return per-item results; do not return "saved all" when only partially committed.

## 8. Protecting the capture action from spoofing

### 8.1. Check authorization by subject and context

In `/me` flows, the server derives the subject from the authenticated identity. The context must also belong to that exact subject and tenant.

For delegated operations, the server checks specific permissions before allowing content to be read or decisions submitted. Avoid the flaw of checking only that the caller has a `SUPPORT` role and then allowing writes for any subject ID.

The capture context should be bound to the session or appropriate authentication mechanism. When switching accounts in the same browser, an old form must not record a choice for another account.

### 8.2. Prevent unintended requests from the browser

Consent is a state change. Do not allow GET requests loading a page or image to automatically perform `GRANT`.

With auto-sent cookies, apply appropriate CSRF protections such as built-in framework mechanisms, server-verified tokens, and appropriate origin checks. Do not treat CORS or the use of JSON as solving every request path by itself.

OWASP recommends protecting state-changing requests and avoiding GET for those operations. See [Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

If there is an email-link flow, link scanning by security systems must not automatically create `GRANT`. The link can open a confirmation step; the final action must be explicitly designed and bound to the right recipient and operation.

### 8.3. Do not let clients disable mandatory steps

Parameters such as `skipNotice=true`, `verifiedConsent=true`, or `source=ADMIN` must not alter the verification flow if the caller lacks the corresponding authority.

OWASP Transaction Authorization emphasizes enforcing checks server-side and controlling state ordering. Applying that principle to capture helps prevent step skipping, scope tampering, and reusing confirmations for other data. See [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

CSRF protection, authentication, and signed contexts help protect the technical channel. They do not prove the user understood the content, eliminate the impact of XSS, or replace semantically accurate UI design.

## 9. Storage model: evidence and current state have distinct roles

| Data | Responsibility |
| --- | --- |
| `purpose_definition` | Versioned definition of processing purpose and scope |
| `notice_artifact` | Immutable notice content, language, and digest |
| `capture_context` | Binds a prompt to subject, scope, expiration, and expected revision |
| `consent_head` | Latest state and revision within a scope |
| `consent_decision` | Record of a captured decision |
| `idempotency_operation` | Operation fingerprint and result |
| `outbox_event` | Event to be published after commit |

In the example model, a normalized scope is immutable. If the purpose or recipients expand into a new scope, explicit mapping and policy are required; do not edit old scope content to make past evidence mean something broader.

### 9.1. An illustrative decision record

```json
{
  "decision_id": "decision-410",
  "tenant_id": "tenant-08",
  "subject_ref": "subject-ref-51",
  "actor_ref": "subject-ref-51",
  "actor_kind": "SELF",
  "purpose_code": "PROMOTIONAL_EMAIL",
  "scope_ref": "email-scope-12",
  "decision": "GRANT",
  "notice_artifact_ref": "promo-notice-v3-vi",
  "presentation_variant": "account-settings-v2",
  "source": "AUTHENTICATED_ACCOUNT_SETTINGS",
  "capture_context_ref": "capture-684",
  "recorded_at": "2026-11-22T09:02:00Z",
  "previous_revision": 4,
  "revision": 5,
  "operation_id": "operation-905",
  "policy_version": "consent-policy-v6"
}
```

The server generates or verifies fields using trusted data, rather than copying everything from the request. The notice content has a digest and archive at the referenced artifact; the example does not repeat the entire content inside each decision.

### 9.2. Do not overwrite history to update the present

When a new choice occurs, append a new decision and update the head. Do not overwrite an old `GRANT` record to `WITHDRAW` and erase the trace of what happened.

"Immutable" in the business model means the application does not modify decision history via normal update paths. Write permissions, administrative controls, tamper detection, and retention lifecycles are still needed. Do not assume an application-level append-only table is tamper-proof evidence by itself.

### 9.3. A receipt only confirms what was recorded

A receipt can include the decision ID, scope, content version, recording timestamp, and revision. If signed, the signature helps verify the receipt's origin and integrity under that protocol.

A receipt is not by itself a bearer token authorizing data processing. After consent is withdrawn, an old `GRANT` receipt still describes a past event; it must not be used to re-enable current permission.

## 10. State machine and validity conditions

A conceptual state machine for the same scope:

```mermaid
stateDiagram-v2
    [*] --> NOT_RECORDED
    NOT_RECORDED --> GRANTED: Valid GRANT
    NOT_RECORDED --> DECLINED: Explicit DECLINE
    DECLINED --> GRANTED: Valid new choice
    GRANTED --> WITHDRAWN: Choice withdrawn
    GRANTED --> EXPIRED: Expired per policy
    WITHDRAWN --> GRANTED: New capture on current revision
    EXPIRED --> GRANTED: Valid new capture
```

This is not an exhaustive list of all states for every product. What matters is that each transition has clear preconditions.

- `NOT_RECORDED` must not be interpreted as `GRANTED`.
- `DECLINED` represents refusing the request being asked.
- `WITHDRAWN` represents withdrawing a previously recorded choice.
- `EXPIRED` applies only when policy sets an expiration limit.
- `GRANTED` still requires matching scope, policy, and time when used.

In the example design, the capture command uses `GRANT` or `DECLINE`. If currently `GRANTED` and the user wants to turn off the current choice, the UI sends a `WITHDRAW` operation through a dedicated withdrawal flow. The server must not arbitrarily reinterpret `DECLINE` on a new prompt as withdrawing all old grants in other scopes.

Context expiration is the deadline for submitting a decision, which differs from consent validity expiration. An expired context does not prove an existing grant expired, and a valid grant does not make a consumed context reusable.

When checking processing permission, compare the actual expiration time and requested scope; do not wait for a worker to flip a status column before treating a grant as expired.

## 11. Transactions and idempotency at the point of capture

### 11.1. Changes must commit together

A successful capture includes:

1. Writing the decision with evidence.
2. Updating the head and incrementing the revision.
3. Marking the context as consumed by the operation.
4. Saving the idempotency result.
5. Writing to the outbox.

If any step fails, do not leave the head `GRANTED` without evidence or leave the context reusable. Do not emit success events before commit.

### 11.2. Locking by scope

In a single authoritative writer model, you can use this order:

```text
idempotency operation
→ consent head of the scope
→ capture context
```

All write paths, including capture, withdrawal, and authorized administrative actions, must follow the corresponding synchronization protocol. If multiple scopes are updated together, use a consistent lock order.

The head must exist or be created safely under a unique constraint. Two requests both observing "no consent yet" must not create two independent heads for the same scope.

### 11.3. Revision prevents stale forms from overwriting newer choices

Suppose a context is issued when revision is 4. The user changes their choice on another device, bumping the head to 5. A request arriving later from the revision-4 context must be treated as stale; do not use "last request wins" to overwrite intent by default.

An illustrative conditional update:

```sql
UPDATE consent_head
SET state = :new_state,
    revision = revision + 1,
    last_decision_id = :decision_id,
    updated_at = :server_time
WHERE tenant_id = :tenant_id
  AND subject_id = :subject_id
  AND scope_id = :scope_id
  AND revision = :expected_revision;
```

Parameters are bound; the new state and server time are determined by the server. Exactly one updated row must be verified. A row count of 0 must not be ignored while still returning "recorded".

The SQL statement is part of a transaction covering evidence, context, idempotency, and outbox. By itself, it does not handle full authorization, state checks, or content versions.

### 11.4. Check replay before applying new-capture preconditions

If an operation committed but the client lost the response, retrying with the same key must retrieve the result, even if the context is now consumed or just expired.

The sequence must distinguish:

- Authenticate and authorize receiving the operation's result.
- Same key but different fingerprint: reject as conflict.
- Completed operation: return the prior receipt, do not increment revision, and do not consume the context again.
- New operation: validate all context, scope, revision, and policy preconditions.

The replayed result may include the current state read from the head, clearly separated from the historical receipt. Current state is a snapshot at read time, not a promise that it will not change after the response.

## 12. Java pseudocode orchestration illustration

The following is **Java-style pseudocode** illustrating check ordering and transaction boundaries. Repositories and types must be implemented per application.

```java
CaptureResult captureConsent(
        AuthenticatedActor actor,
        CaptureCommand cmd,
        String idempotencyKey) {

    validateDecisionAndFormat(cmd);
    authorization.requireCapturePermission(actor);

    return database.inTransaction(tx -> {
        Operation op = tx.lockOrCreateOperation(
                actor.tenantId(),
                actor.id(),
                "CAPTURE_CONSENT",
                idempotencyKey,
                fingerprint(cmd));

        op.requireSameFingerprint(fingerprint(cmd));

        if (op.completed()) {
            Receipt receipt = tx.loadReceipt(op.resultRef());
            authorization.requireReadReceipt(actor, receipt);
            ConsentHead current = tx.readHead(receipt.scope());
            return CaptureResult.replayed(receipt, current);
        }

        CaptureContext discovered = tx.findContextForActor(
                actor.tenantId(),
                actor.id(),
                cmd.captureContextId());

        authorization.requireActForSubject(
                actor, discovered.subjectRef());

        tx.ensureHeadExists(discovered.scope());
        ConsentHead head = tx.lockHead(discovered.scope());
        CaptureContext context = tx.lockContext(discovered.id());

        Instant now = tx.databaseTimeAfterLocks();
        context.requireSameImmutableScope(discovered);
        context.requireUsableBy(actor, now);
        context.requireExpectedRevision(head.revision());

        ConsentPolicy policy = tx.loadPolicy(context.policyRef());
        policy.requireAcceptableContext(context, now);
        ConsentState next = policy.nextStateForCapture(
                head, cmd.decision(), now);

        DecisionRecord record = tx.appendDecision(
                actor, context, cmd.decision(),
                head.revision() + 1, now);

        tx.updateHeadOrFail(
                head.scope(), head.revision(), next, record);
        tx.consumeContextOrFail(context.id(), op.id());
        tx.appendOutbox("consent.decision.recorded", record);
        tx.completeOperation(op, record.id());

        return CaptureResult.created(
                Receipt.from(record),
                tx.readHead(head.scope()));
    });
}
```

Methods such as `requireUsableBy`, `nextStateForCapture`, and authorization checks are mandatory parts of the contract, not no-op stubs in implementation.

The fingerprint must distinguish context and decision. Reusing the same key with `GRANT` and then changing to `DECLINE` must not be treated as an identical retry. A new key must not allow reusing a consumed context.

Expiration is checked at the authoritative timestamp after acquiring necessary locks. Do not use a client-claimed timestamp to bypass expiration. Transactions should be short; do not hold locks while calling external services or waiting for user interaction.

If it is unclear whether a commit occurred, the client queries or retries the same operation. Do not automatically issue a new `GRANT` to "compensate" for a network error.

## 13. Using consent at business execution points

### 13.1. A successful capture does not mean all processing is permitted

For a consent-based operation, usage conditions may include:

```text
matching tenant and subject
AND matching purpose and scope
AND current state is GRANTED
AND not expired
AND current policy accepts the recorded scope
AND processing actor has corresponding permission
AND object and business step allow it
```

If a feature has different processing rules, evaluate it under that feature's policy. Do not use missing optional consent to automatically break all transaction flows; nor use transactional necessity as an excuse to enable optional processing.

Consent to receive promotional emails does not permit an email-sending tool to read all customer records. The sending service still receives only the necessary projection and remains subject to authorization.

### 13.2. Block optional processing before a capture result exists

A common bug is enabling analytics or adding a user to a mailing list as soon as the form opens, while capture happens later.

If policy requires `GRANT` for that processing, it may only start after a committed decision has been appropriately verified. A client reporting "selected" or a pending request is insufficient to treat capture as successful.

When capture fails, do not fall back to `consent=true` to keep optional flows running. The UI must reflect that the choice was not saved, allowing safe lookup and retry.

### 13.3. A queue is not a permanent permission decision

A job created while the head is `GRANTED` may execute after the user has withdrawn the choice. Workers should not rely solely on the snapshot at enqueue time.

You must design a current-state check before sensitive actions, bind jobs to the relevant scope and revision, and establish a policy to cancel or skip work that is no longer permitted.

Reading "currently GRANTED" and then calling an external system still has a race window with withdrawal. If stricter ordering guarantees are needed, there must be a coordination protocol at the authorization or execution point. Do not describe a single read as guaranteeing immediate cessation of all effects.

Effects already dispatched externally may not be retractable via local rollback. The flow must clearly define the point of effect and how in-flight work is handled, rather than making architectural promises that cannot be kept.

## 14. Events, caches, and out-of-order requests

A minimal event for a decision change might include:

```json
{
  "event_id": "consent-event-602",
  "event_type": "consent.decision.recorded",
  "tenant_id": "tenant-08",
  "subject_ref": "subject-ref-51",
  "scope_ref": "email-scope-12",
  "decision_id": "decision-410",
  "revision": 5,
  "state": "GRANTED",
  "recorded_at": "2026-11-22T09:02:00Z"
}
```

Consumers deduplicate by event ID and only update projections according to valid revisions. A `GRANTED` event at revision 5 arriving after a `WITHDRAWN` event at revision 6 must not re-enable the state.

However, revisions do not eliminate latency by themselves: a consumer might only have received revision 5 while the source is already at 6 and event 6 has not arrived yet. If current permission must be known, an authoritative source or a protocol guaranteeing appropriate freshness is required; do not treat eventual consistency as instant revocation.

Cases to handle:

- Redelivered event: do not create an additional decision or side effect.
- Missing or out-of-order event: reconcile the projection against the authoritative source.
- Cache with unknown freshness: do not automatically allow optional processing based on indeterminate data.
- Restore or historical replay: do not overwrite a newer head with an old `GRANT`.
- Consumer retaining old contact info: re-check scope when contact details change.

A signed receipt or an event valid in terms of origin can still be stale. Integrity and currency are two different conditions.

## 15. Content versions, legacy data, and capture channels

### 15.1. Do not expand scope by editing content in place

Suppose the initial version only asked to receive promotional emails from the store. A later version adds sharing with another group of recipients.

Do not replace the old artifact and declare that all prior `GRANT`s include the addition. Old choices continue to be interpreted according to their recorded scope. If the new scope requires a new choice under policy, create the corresponding prompt and capture flow.

Changes to translations or wording also require version management to reconstruct the experience. Policy must state which changes count as compatible, who approves them, and which contexts remain accepted.

### 15.2. Do not upgrade data of unknown provenance to GRANTED

The following data alone are insufficient to conclude that a choice with the same scope exists:

- The user once created an account.
- An email address was verified.
- The user made a purchase.
- A legacy column defaulted to `true`.
- An import file has a `subscribed` field without source or notice content.
- An employee says permission was requested without corresponding workflow or evidence.

When migrating data, preserve an unknown state or a classification requiring review if meaning cannot be proven. Do not fabricate timestamps, notice versions, or actors to fill out the new schema.

### 15.3. Unauthenticated guests and device-level choices

A choice stored for a browser does not default to being the choice of every account that signs in on that device. You must identify whether the subject is an authenticated user, a guest session, or a device context.

When linking or merging accounts, there must be rules to resolve scope and conflicts. Do not take the broadest `GRANT` across the two sources by default. Users sharing a computer should not inherit the previous user's choices.

### 15.4. Multi-step confirmation when policy requires it

Some products choose an email confirmation workflow. In that case, the initial action may only create `PENDING_CONFIRMATION`; the final grant is not activated until confirmation requirements are met.

The confirmation token must match the subject or address, scope, content, operation, and expiration, with replay protection per protocol. Proving control over an address must be distinguished from expressing a choice for the requested purpose.

This is a product-specific modeling choice, not an assumption that all consent needs the same method or that every verified email equals consent.

## 16. Sufficient and lifecycle-managed evidence

Evidence must help answer: who acted, for whom, what scope was asked, what was chosen, through which channel, and when the server recorded it.

Do not assume it is necessary to record entire browsing sessions, exact locations, device fingerprints, or document photos to prove every choice. Any additional data needs an appropriate purpose, access control, and retention period.

IP and User-Agent, if stored for a valid reason, are only technical context; they do not prove a person read and understood. A shared IP is also insufficient to identify a subject.

OWASP recommends avoiding directly logging passwords, access tokens, secret keys, and unnecessary sensitive data. See [Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

In capture design:

- Do not log session cookies, CSRF tokens, or still-usable confirmation tokens in audit logs.
- Store notice content in managed artifacts, avoiding full repetition across multiple logs.
- Separate detailed evidence from events broadcast to all consumers.
- Only allow authorized parties to read a subject's receipts and history.
- Monitor data modifications, administrative actions, and evidence access.
- Define lifecycles for contexts, ledgers, idempotency records, outboxes, replicas, and backups.

Withdrawing consent and deleting all evidence are not necessarily the same business operation. Determine the minimum evidence still needed for dispute handling, anti-replay, and reconciliation, along with usage restrictions on that subset. Do not retain all information indefinitely merely by labeling it "audit".

If ledgers are purged too early or old backups are restored without reapplying newer states, the system may lose withdrawals and re-enable `GRANT`. Evidence lifecycles must be designed alongside recovery protocols.

## 17. Testing logic attack scenarios and operational errors

### 17.1. Behavior matrix to verify

| Scenario | Outcome to verify |
| --- | --- |
| Missing decision or `null` sent | Does not default to `GRANT` |
| Wrong-type string, invalid enum, or added skip flag | Does not alter the verification flow |
| Merely loading page or closing dialog | Does not generate unintended `GRANT` |
| Declining an optional item | Saves the exact choice, does not enable other items |
| Sending a different subject or tenant in payload | Does not alter scope from trusted context |
| Using another account's context | Rejected; does not update that subject |
| Switching accounts while keeping old form | Context cannot be used for the new account |
| Employee self-claiming delegation authority | Does not record consent without authority and workflow |
| Cross-site request using cookie session | Appropriate CSRF protection prevents unauthorized changes |
| GET from crawler or link scanner | Does not create `GRANT` |
| Tampering with purpose, scope, or notice version outside context | Does not expand permission or alter evidence |
| Context expired or no longer accepted | New operation rejected per policy |
| Two requests with same key and payload | Only one decision and one revision increment |
| Same key but changing `GRANT` to `DECLINE` | Idempotency conflict; does not modify old operation |
| New key but using consumed context | Does not create a new decision from the same context |
| Response lost after commit | Retry returns old receipt without repeating effects |
| Retry after context expired when operation already committed | Result retrievable per authorization; no new capture created |
| Two contexts with same expected revision submitted concurrently | Does not silently apply both as if still fresh |
| Stale tab sends `GRANT` after newer choice was recorded | Does not overwrite new head with stale context |
| Withdrawal occurs then old `GRANT` operation is retried | Returns past evidence; does not restore `GRANTED` |
| Old `GRANT` event arrives after new `WITHDRAW` event | Consumer does not downgrade revision or re-enable |
| Cache still `GRANTED` when source changed | Processing path meets freshness contract; does not assume cache is always current |
| Job queued before choice withdrawal | Checks conditions at point of use and handles invalid job |
| Valid grant but processing requested for different purpose | Cannot be used for that purpose |
| Valid consent but order lacks authorization or invalid state | Object authorization and state machine still deny |
| New notice adds recipients or purposes | Old grant is not automatically expanded |
| Content artifact modified or missing | Issue detected; evidence is not fabricated |
| Failure after inserting decision but before updating head or outbox | Transaction does not leave partial success state |
| Consumer receives duplicate event | Does not create additional side effects |
| Capture service or data store unreachable | Does not fall back to granting consent for optional processing |
| Logs or traces inspected directly | Contain no valid tokens or excess raw data |
| Importing legacy data of unknown provenance | Does not become `GRANTED` with fabricated evidence |
| Restoring backup or replaying full history | Does not lose newer choices |
| Batch with multiple purposes where one item fails | Result matches published atomic or partial contract |

Concurrency tests must create real contention across transactions or multiple connections, rather than merely mocking the same revision value. Time-based tests should control evaluation timestamps to test immediately before, at, and after context expiration.

UI tests must verify labels, default states, close actions, keyboard navigation, and actual content per locale. A backend seeing only requests cannot prove the UI accurately presented all choices.

### 17.2. The most critical timeline: replay after withdrawal

| Timestamp | Action | Correct outcome |
| --- | --- | --- |
| 09:00 | Issue context A at revision 4 | No new grant created yet |
| 09:02 | Submit `GRANT` with key K; transaction commits | Record decision D and head revision 5 |
| 09:02 | Client loses response | Do not assume transaction failed |
| 09:03 | User withdraws choice on another device | Head becomes `WITHDRAWN` revision 6 |
| 09:04 | Client retries key K | Return receipt D for revision 5, do not update head |
| 09:05 | `GRANT` event revision 5 is redelivered | Do not overwrite revision 6 |
| 09:06 | Worker attempts to process from old list | Evaluate current conditions per point-of-use protocol |

This timeline shows that idempotency and revisions have different responsibilities. Idempotency returns the operation result; revision prevents stale operations or events from overwriting newer state. Both still need to work alongside authorization and point-of-execution checks.

## 18. Implementing and monitoring capture quality

An implementation roadmap:

1. Identify purposes, scopes, subjects, and processing truly dependent on consent.
2. Version notices, related UIs, and context acceptance rules.
3. Design small commands, object-level authorization, and protections against unintended requests.
4. Transact writes for head, evidence, context, idempotency, and outbox.
5. Protect all consent usage paths, including caches, workers, batches, and external systems.
6. Test replay, stale contexts, races, account switching, and data recovery.
7. Migrate legacy data according to actual evidence levels.
8. Monitor capture errors, sync latency, and users' ability to review choices.

Relevant metrics include:

| Group | Examples |
| --- | --- |
| Capture correctness | Decisions missing artifact, scope, or trusted actor |
| Concurrency and retry | Stale revisions, reused contexts, idempotency conflicts |
| Operations | Commit latency, outbox errors, consumer lag |
| Point of use | Operations blocked due to wrong scope, expiration, or withdrawal |
| Experience | Choice save errors, difficulty reviewing, locale discrepancies |
| Governance | Unversioned notice changes, imports without provenance |

Do not optimize solely for `GRANT` rate. A system with a very high agreement rate caused by defaults, confusing labels, or bypassed choices is not a trustworthy capture system.

Do not put subject IDs, tokens, or contact addresses into unbounded metric labels. Investigative evidence belongs in a store with proper access control and lifecycle management.

When changing or rolling back policies, preserve the meaning of recorded decisions. Software rollbacks must not automatically restore withdrawn `GRANT`s or erase committed history.

## 19. Design mistakes to catch early

- Using a single consent boolean for all purposes.
- Treating a logged-in account, verified email, or accepted terms as sufficient for all processing.
- Letting clients arbitrarily specify subject, purpose, timestamp, and version.
- Creating `GRANT` on missing choices, closing a dialog, or merely loading a page.
- Protecting only the UI while the API allows bypassing context.
- Storing a content hash without retaining the content needed to reconstruct it.
- Successfully writing the head while missing the corresponding evidence or outbox entry.
- Treating retries as new decisions and incrementing revisions repeatedly.
- Using an old receipt or JWT as current permission after withdrawal.
- Letting a late-arriving event win without checking revision and freshness.
- Expanding grant scope via notice edits or data migrations.
- Collecting excessive data to prove consent without purpose or retention limits.

A capture flow achieves its goal when it can answer with reliable data: **who made the choice for whom, what was asked, what scope was chosen, when the server recorded it, why the record was not duplicated or overwritten, and where current processing permission is checked**.
