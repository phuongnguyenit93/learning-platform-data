# Consent scope — Scope of consent

## Lesson objectives

In the **Consent Rules** chapter, consent scope defines the exact boundaries of a consent decision: who is consenting, for which party, using which data or resources, performing which actions, for which purpose, through which channel, and during which time period.

A single `consent = true` flag cannot express these constraints. A user agreeing to receive promotional offers via email from Store A does not mean agreeing to receive SMS, share contact numbers with Partner B, or allow an employee to access all of their data.

In business logic security, consent scope must be checked alongside object-level authorization, business invariants, state machines, transactions, and idempotency. This lesson models product-defined consent requirements into technical policies; each type of action must be clearly classified rather than applying one blanket flag to all processing.

After this lesson, you will be able to:

- Design scopes clear enough for the backend to enforce.
- Distinguish the scope the user chose from the scope the application is requesting to use.
- Prevent scope expansion, invalid combining of multiple consents, and reuse of expired consent.
- Handle scope changes, consent withdrawal, and asynchronous jobs.
- Test authorization-bypass or step-skipping scenarios across the consent lifecycle.

## 1. From a checkbox to a bounded usage permission

Suppose a user chooses:

> Allow Store A to use my confirmed email to send promotional offers via email for the displayed period.

This decision has multiple independent components:

- The subject is that user, not every member of the organization.
- The party permitted to use it is Store A.
- The selected data is the confirmed email, not the entire profile.
- The action is sending offers, not exporting customer lists to another party.
- The purpose is the described promotional communication.
- The channel is email, not automatically including SMS or phone calls.
- Effective period and withdrawal conditions must be enforced.

A system that only stores `marketingConsent = true` and uses it to permit every campaign loses all these constraints. The flaw lies not in request authentication, but in turning a narrow decision into a broader permission.

Consent also does not automatically grant system operational permissions. An employee without permission to access a customer is still denied, even if the customer agreed to a specific processing purpose. Conversely, a service with technical permission to read data still needs to satisfy consent conditions when policy requires it for the action being performed.

## 2. Dimensions to model

| Component | Question | Example |
|---|---|---|
| Data subject | Who does this decision belong to? | `customer_42`. |
| Decision actor | Who is acting and are they authorized to delegate? | The subject via an authenticated session or a delegate with verified authority. |
| Tenant | Which organizational boundary does consent belong to? | `merchant_A`, not all stores. |
| Grantee party | Which organization is permitted to execute the described purpose? | Store A. |
| Resource or selector | Whose object's data is covered? | A specific contact record or a clearly described set of objects. |
| Data categories | Which types of data are used? | Email; do not automatically add phone number or purchase history. |
| Action | What may be done with the data? | Sending a message, segmenting, or sharing are different actions. |
| Purpose | Why is the action performed? | Sending offers under a defined purpose. |
| Channel | Through which medium does interaction happen? | Email, SMS, or phone call. |
| Data recipient | Which party receives data in the model? | Only the stated organization; do not implicitly add independent partners. |
| Time | When does it start, end, and get withdrawn? | Validity window checked by the server. |
| Version | Which content and structure did the user choose? | Notice version, scope schema, and grant revision. |

In this lesson's illustrative model, a **data recipient** is an organization granted permission to use data in the described flow; an **email receiving address** is a contact resource of the subject. These two concepts must not share an ambiguous `recipient` field.

A technical mail relay component and a partner wanting to use data for its own purposes must also be modeled differently. Policy must define each party's relationship and boundaries rather than using the word "partner" to implicitly allow all future purposes.

### Resource selectors must have stable semantics

"Existing orders" and "all current and future orders" are two different scopes. If the UI describes a current set while the backend stores a dynamic query covering all future data, the scope can expand without a new decision.

You can use a fixed list of IDs, a dataset version, or a clearly described dynamic selector. With dynamic selectors, conditions must be evaluated at usage time and changes to the selector definition must be controlled.

Similarly, consent bound to a specific contact detail may need re-evaluation when the address changes. If the product chooses the model "the subject's current confirmed email", that semantics must be stated explicitly in the scope and policy rather than inferred from a blank ID field.

## 3. Four concepts that must not be conflated

| Concept | Role |
|---|---|
| Offered scope | The choices and content presented by the system to the user. |
| Selected scope | The components the user actually accepted within that offer. |
| Consent grant | The durable record of the decision, scope, and validity lifecycle. |
| Single-use decision | The evaluation result of whether a valid grant covers a specific action at execution time. |

An offer with three options does not mean the user agreed to all three. An activated grant is also not a decision permitting every future use regardless of state changes.

Accepting account terms, verifying an email address, and consenting to promotional offers are distinct actions if policy models them differently. Do not treat completing one step as proof of accepting all scopes of the remaining steps.

Silence or requests missing choice fields must not be interpreted as a new grant decision. All backend defaults must preserve the exact meaning of choices rather than broadening scope when an old client does not yet know about a new field.

## 4. Invariants of consent scope

A design should explicitly state mandatory conditions:

1. Only the subject or a delegate with verified authority may create or modify that subject's decisions.
2. The stored scope must be no broader than the options accepted under the exact offered content.
3. Consent-requiring actions receive an allow decision only when an active grant fully covers that action.
4. Tenant, grantee, purpose, data, channel, and recipient must not be self-expanded via client parameters.
5. Consent does not bypass object-level authorization, account state, or other business invariants.
6. Grants that are withdrawn, expired, or superseded must not be reactivated by retries or stale events.
7. Configuration data changes must not silently broaden the meaning of an already selected scope.
8. Every decision grant must include enough references to explain which grant and policy were used.

These invariants must live in business services and storage, not solely in notification settings UIs.

## 5. Data model for a grant

The following is mock data for design purposes:

```json
{
  "grantId": "consent_demo_17",
  "tenantId": "merchant_A",
  "subjectId": "customer_42",
  "granteeId": "merchant_A",
  "scope": {
    "resourceSelector": {
      "type": "CONTACT_REF",
      "id": "contact_8",
      "revision": 3
    },
    "dataCategories": ["EMAIL_ADDRESS"],
    "actions": ["SEND_PROMOTION"],
    "purposes": ["PROMOTIONAL_COMMUNICATION"],
    "channels": ["EMAIL"],
    "dataRecipientIds": ["merchant_A"]
  },
  "status": "ACTIVE",
  "validFrom": "2026-11-01T00:00:00Z",
  "validUntil": "2026-12-01T00:00:00Z",
  "noticeVersion": "promotion-email-v3",
  "scopeSchemaVersion": 1,
  "grantRevision": 1
}
```

This grant does not cover SMS, phone number data, another organization, or an unselected analytics purpose. Date ranges are examples only, not default durations for products.

Beyond the fields above, you typically need references to:

- The actor and delegation basis if applicable.
- The offer and selected options.
- The notice content with exact version, language, and relevant presentation.
- Server recording timestamp along with command ID.
- Activation, withdrawal, replacement, or expiration events.
- Control version used to arbitrate concurrent updates.

A hash value can help verify whether content changed, but does not prove who acted or that the person read and understood the entire content. Maintain links to the content source and authenticated events.

It is not mandatory to collect all device info or network addresses merely to have "evidence". Select data sufficient for verification and protect access to those records; consent history can also contain sensitive information.

## 6. Capturing consent without letting clients self-expand scope

One approach is for the server to create an identified offer with defined choices. The client submits selected options rather than supplying an arbitrary permission scope:

```json
{
  "commandId": "cmd_consent_104",
  "offerId": "offer_email_31",
  "selectedOptionIds": ["EMAIL_PROMOTION"],
  "expectedControlVersion": 7
}
```

Backend processing steps:

1. Authenticate caller and determine subject from trusted relationships.
2. Verify decision authorization for the corresponding subject and tenant.
3. Load the exact offer version, checking validity and whether it belongs to this context.
4. Verify all selected options belong to the offer and their meaning has not changed.
5. Build the normalized scope from server configuration, bound to actual permitted resources.
6. Check additional confirmation conditions if required by the flow's policy.
7. Write the grant, evidence, and command result in a controlled transaction.

A `subjectId` field if present in the request is only the requested target, not proof of authority. A support agent must not create consent on a customer's behalf merely by knowing their ID or having normal profile-edit permissions.

For time-limited confirmation links, the link's authority must bind to the exact subject, contact, offer, scope, and action. Do not accept an email confirmation token to approve a broader new scope configured after the token was created. If using session cookies, consent-changing flows also need anti-forgery protections matching the authentication mechanism.

### The UI must preserve choice meaning

Separate choices with different purposes or channels when they are distinct decisions in the product model. Do not display a narrow label like "receive promotional emails" and store unmentioned data-sharing or SMS options.

The server should not automatically turn on a new option when an old client sends a payload missing that field. Adding choices to the UI must accompany offer versioning and compatibility rules, not turning missing values into acceptance.

## 7. Checking scope for a single use

### 7.1. Build usage requests from actual business operations

A usage request should describe:

```text
tenant, subject, executor and represented party,
action, resource, data categories actually needed,
purpose, channel, data recipient, timestamp, and operation ID
```

These attributes must come from trusted business flows. Do not let a promotional campaign self-declare as an order status notification to bypass consent checks. The backend classifies actions and purposes based on content, configuration, and service permissions, not solely from a `purpose` header.

For actions that do not use the same consent type, their own policy must still be explicitly evaluated. "No consent requirement configuration found" must not default to permitting all processing.

A general expression is:

```text
Permitted
  = has operational permission on the exact object
    AND satisfies business invariants and state
    AND satisfies the action's processing policy
    AND, when policy requires consent,
        has an active grant covering the usage request
```

### 7.2. Match all relevant dimensions

For a grant to cover a single use, verify:

- Same subject and tenant; matching grantee party.
- Action, purpose, and channel are within the accepted choices.
- Data actually used is a subset of permitted data.
- Resource falls within the selector with the right semantics.
- Data recipient is covered and executor has appropriate delegation authority.
- Current state permits use, not withdrawn or superseded.
- Timestamp falls within the validity window.
- Scope version is understood and compatible with current policy.

With time convention `[validFrom, validUntil)`, use is allowed right at start time, and disallowed right at end time. If indefinite validity is allowed, that must be explicitly configured semantics, not the consequence of a parse error or an unexpectedly missing field.

Java pseudocode illustrating matching a grant loaded under an appropriate snapshot:

```java
boolean covers(ConsentGrant grant, DataUse use, Instant now) {
    if (!grant.isActive() || use.dataCategories().isEmpty()) {
        return false;
    }

    boolean inTime = !now.isBefore(grant.validFrom())
        && (grant.validUntil() == null
            || now.isBefore(grant.validUntil()));

    return inTime
        && grant.tenantId().equals(use.tenantId())
        && grant.subjectId().equals(use.subjectId())
        && grant.granteeId().equals(use.granteeId())
        && grant.actions().contains(use.action())
        && grant.purposes().contains(use.purpose())
        && grant.channels().contains(use.channel())
        && grant.dataCategories().containsAll(use.dataCategories())
        && grant.dataRecipientIds().contains(use.dataRecipientId())
        && resourcePolicy.covers(grant.resourceSelector(), use.resourceRef());
}
```

This is contract pseudocode, not a standalone runnable program. It does not yet perform authentication, authorization, schema version checks, or concurrency resolution. `DataUse` values must be generated from a verified processing plan including all data to be used; omitting fields from the plan and still reading that data is a logic bug.

Purpose and action codes should be explicitly managed. Do not use string checks like "contains the word marketing" or treat client-sent wildcards as valid permissions. Unknown values must follow a deny or re-evaluation rule rather than mapping to a broader generic scope.

## 8. Do not combine grants into an unselected scope

Suppose there are two independent grants:

| Grant | Data | Purpose | Channel | Recipient |
|---|---|---|---|---|
| G1 | Email | Promotions | Email | Store A |
| G2 | Phone number | Support | SMS | Entity B |

A flawed implementation merges each column independently:

```text
Permitted data = email or phone number
Permitted purposes = promotions or support
Permitted channels = email or SMS
Permitted recipients = A or B
```

Then the system might let B use the phone number to send promotional SMS, even though no grant covers that combination. This bug loses the relationship between dimensions by creating a broader Cartesian product.

In a simple model, a processing item must have at least one grant covering all dimensions of that exact item. If the system allows combining multiple grants, combination rules must preserve relationships and be explicitly defined; do not simply take the union of each list.

A batch of multiple items can be split to evaluate each piece. If only part is permitted, the contract must specify whether to reject all or execute the valid portion. Do not label a batch "has consent" and apply that label across all rows and data columns.

Similarly, permitted email does not automatically cover phone numbers just because both fields sit inside the `contact` object. Data categories must be granular enough that a query fetching extra fields does not silently expand processing content.

## 9. State machine and scope changes

An illustrative lifecycle:

```text
OFFERED -> PENDING_CONFIRMATION -> ACTIVE
OFFERED -----------------------> ACTIVE
ACTIVE -> REVOKED
ACTIVE -> EXPIRED
ACTIVE -> SUPERSEDED
```

The additional confirmation branch applies only when the flow's policy requires it. Until that step completes, pending state must not be treated as an active grant.

`REVOKED`, `EXPIRED`, and `SUPERSEDED` must not automatically return to `ACTIVE` when a user logs back in, a worker retries, or a late callback arrives. If the user consents again, create a new decision with clear evidence and historical lineage.

### Narrowing, expanding, and wording edits are not the same

- **Narrowing:** removing a purpose, channel, or data category; must be reflected in subsequent usage decisions.
- **Expanding:** adding recipients, actions, channels, or data; requires a decision matching the new scope rather than copying `ACTIVE` state.
- **Wording edits:** may preserve or alter semantics; requires evaluated compatibility rules, not just inspecting version numbers.

Not every UI version increment invalidates all grants. Conversely, keeping the same scope name does not prove the meaning stayed identical. Storing immutable content per version and an explicit compatibility policy helps distinguish the two cases.

A change like adding `recipientIds = ALL_PARTNERS` to configuration must not make old grants automatically cover all partners. New schemas or scopes not yet understood by old consumers must also not fall back to an allowing boolean.

## 10. Withdrawing consent and withdrawal scope semantics

Users may withdraw a specific grant or request stopping a purpose/channel across a broader scope. These two intents must be accurately modeled and displayed.

For example, if a user chooses "stop all promotional emails from Store A", flipping the status of one old grant may be insufficient if another independent grant covers the same action. The system must identify relevant grants and validity rules so the actual outcome matches the selected withdrawal scope.

One design withdraws all active grants matching the request within the control boundary, while retaining version traces so stale events or re-imports do not reactivate them. A later new consent decision must be a substantiated new action, not a replay of the prior acceptance command.

If withdrawing only a narrow grant, do not accidentally cancel other independent choices. The UI must honestly describe remaining processing capability rather than reporting "all disabled" when an equivalent permission path still exists.

Withdrawing consent does not mean automatically deleting all data, canceling all transactions, or stopping all notification types. Flows like order status notifications must be classified and evaluated under separate policies. Do not relabel a promotional message as an operational notification merely to keep sending after the user disabled that purpose.

Decision history and business data have distinct lifecycles. Retain the minimum data needed to explain state, protect access control, and avoid erasing traces that would leave the system unaware a grant was withdrawn. Retaining history does not grant permission to keep using data for a stopped purpose.

## 11. Transactions, idempotency, and concurrency

### 11.1. Applying a decision

A reference write flow in a single database might be:

```text
BEGIN TRANSACTION
  Authenticate and check decision authorization for subject/tenant.
  Lock the subject's stable consent control record within scope.
  Arbitrate commandId and content fingerprint.

  If command already exists: return command info and authorized current state.
  If same commandId but different content: reject with conflict.

  Verify expectedControlVersion.
  Verify offer, choices, confirmation, and state transition.
  Write decision, corresponding immutable scope, and new validity.
  Increment control version.
  Write command result and outbox.
COMMIT
```

A unique constraint or equivalent mechanism must also protect the case where `commandId` does not yet exist. Do not rely on "read not found then insert" across two concurrent requests without arbitration.

A consent command and a withdrawal command both using an old version must not silently overwrite each other in last-write-wins order. Version checks or corresponding arbitration force the party holding stale data to re-evaluate the new state.

### 11.2. Retrying an old command after withdrawal

Suppose command C1 created grant G1, and then C2 withdrew G1. When C1 is resent because an old client retried, idempotency must recognize it as an already-processed command; do not re-run activation.

The response can indicate that C1 was accepted earlier and that G1's current state is withdrawn. Do not return an old `ACTIVE` snapshot as if it were the current state, causing clients or downstream systems to treat it as new processing permission.

If the system has multiple grants, a subject-level control version used for arbitration does not replace per-grant revisions. Changing another choice may require re-evaluating a snapshot, but does not mean all independent grants are automatically withdrawn.

### 11.3. Contention with a data usage operation

A dangerous flow:

```text
T1: Worker reads grant as ACTIVE.
T2: User withdraws; transaction commits.
T3: Worker uses T1 result to issue a new processing decision.
```

If the requirement is not to issue new usage decisions after withdrawal takes effect, reading first and writing later is insufficient. In a single-database design, withdrawal and operation issuance can both arbitrate on the stable consent control record, with permission data read at an appropriate consistency level.

If the operation-issuance transaction commits first, the operation belongs to the batch accepted prior to the change. If the withdrawal transaction commits first, subsequent operation issuance must see the new state and be blocked when no covering grant remains. Guarantees must be stated in terms of durable decision order, not client clocks or request start order.

Local transactions do not automatically span a remote consent service and a separate business database. When systems are split, design decision-issuance boundaries, versioning mechanisms, and latency limits; do not call two independent requests an atomic transaction.

## 12. Queues, caches, and subsequent uses

### 12.1. Consent at job creation is insufficient for all executions

An email-sending job may be created before the user withdraws consent but execute afterward. Under this lesson's illustrative policy, the worker must re-evaluate before granting permission to execute the send step. Jobs must not merely carry `consent=true` from creation time.

Operations should store explanatory references such as subject, tenant, purpose, data categories, recipient, grant ID/revision, decision version, and status. Pass only necessary data to properly authorized consumers; do not broadcast full data to a shared topic just because a grant once allowed another purpose.

Pending jobs that no longer qualify can transition to `BLOCKED_BY_CONSENT` or be canceled per policy. Workers receiving the same job again must not create duplicate effects; deduplicate by operation ID and guard state transitions.

### 12.2. Limits of stopping external effects

Checking right before sending still leaves a race window: consent may be withdrawn after the check but before the provider creates the effect. Therefore, distinguish:

- Not issuing new processing decisions after the effective boundary per designed boundaries.
- Handling previously issued work per state policy.
- Capability to cancel a request already sent to an external system.

One cannot conclude that no message arrives after withdrawal solely from an `if (active)` statement. If external parties do not support cancellation or corresponding arbitration, the system must acknowledge the limit, minimize latency, and reconcile in-flight work. Sent messages or downloaded data do not vanish when updating consent status.

### 12.3. Caches must account for scope and freshness

Cache keys for decisions must distinguish subject, tenant, and relevant usage dimensions, along with state/policy version. A cache keyed only by `subjectId` might take an email decision to permit SMS or take Store A's permission for use at B.

Putting version into the key is insufficient if callers can still pick or keep using an old version without checking the authoritative source. A mechanism is needed to know current state and acceptable staleness. For sensitive steps requiring immediate cessation of new permissions against the source of truth, caches allowing delayed sync do not provide the same guarantee.

Events can arrive duplicated or out of order. Consumers must not apply an old activation event after a newer withdrawal event. If events are full snapshots, they can be managed by appropriate versioning; if partial deltas, handle ordering or detect gaps and resync so no independent change is lost.

When the state store is unavailable, do not treat "unable to read consent" as "consented". For consent-requiring actions, hold the work or refuse issuing new decisions. Fallback behavior must be defined per operation type while maintaining appropriate choice-management and state-recovery paths.

## 13. Common scope-expansion bugs

| Bug | Consequence | Required control |
|---|---|---|
| One boolean for all consent | Loses purpose, channel, and recipient | Grants and usage requests with explicit dimensions. |
| Trusting client-supplied `subjectId` or tenant | Decisions on behalf of others or across organizations | Authentication, delegation authority, and object authorization. |
| Narrow UI label but broad stored scope | Records more permissions than chosen | Versioned offers, server-side option mapping. |
| Merging individual dimensions across multiple grants | Creates combinations never chosen | Match whole item or combination rules preserving relationships. |
| Adding fields or partners to old config | Old grants silently expanded | Immutable scopes per revision and compatibility evaluation. |
| Changing purpose via query or header | Bypasses consent policy | Classify purpose from trusted business logic. |
| Using confirmation token for another scope | Skips accepting the new scope | Bind subject, offer, scope, and expiration. |
| Retrying old consent reactivates grant | Nullifies withdrawal | Idempotency, versioning, and valid state transitions. |
| Withdrawing only one grant when user disables whole purpose | Another overlapping grant keeps allowing | Enforce exact withdrawal scope and explain remaining validity. |
| Job holds boolean from creation time | Keeps processing after change | Re-evaluate at execution point and in-flight job policy. |
| Decision cache missing dimensions or using stale version | Permits wrong channel, recipient, or state | Context-accurate keys and freshness checks. |
| Treating derived data as outside scope by default | Keeps using related data for another purpose | Classify derived data and actions by policy, not just column names. |

Email hashes, reference codes, or audiences built from personal data do not prove all purpose constraints cease to apply. Identify the actual data and action rather than changing representation to bypass scope.

## 14. Traceability and observing validity

Each granted or denied decision should have enough information for reconciliation:

- Operation ID, subject, and tenant under appropriate access management.
- Action, purpose, channel, data categories, and recipient evaluated.
- Grant ID/revision or reason code for lack of covering grant.
- Relevant schema, policy, and state versions.
- Evaluation timestamp and outcome: allow, deny, or pending verification.

There is no need to copy emails, contact numbers, or full processed payloads into audits just to prove consent existed. Use references and minimal data for verification, protecting logs, events, and decision records alike.

Useful metrics include denials due to mismatched scope dimensions, jobs blocked after withdrawal, state sync lag, grants violating state-transition reactivation, and wait times when the consent source errors. Distinguish visits to consent management screens from actual data usage actions.

A high count of `ACTIVE` grants does not prove the mechanism is right. Verify each action uses the right grant, withdrawals take real effect, and no alternate call paths bypass policy.

## 15. Testing logic attack scenarios

### 15.1. Scope matrix

For Store A's promotional email grant, test each change independently:

| Usage request | Outcome to verify |
|---|---|
| Correct subject, email, purpose, action, A, and validity window | Considered allowed after other permissions and invariants pass. |
| Switch to SMS or add phone number | Not covered by email grant. |
| Switch recipient to B | Not automatically allowed. |
| Keep email but switch to unselected purpose | Old grant not reused as blanket permission. |
| Switch subject or tenant | Rejected per authorization and scope. |
| Exactly at `validUntil` | No longer valid under chosen interval convention. |
| Unknown schema or purpose code | Does not fall back to a broader permission. |
| Use current-data selector to fetch future data | Follows exact selected semantics, does not self-expand. |

Add tests for G1 and G2 from the grant-merging section: combinations not covered by any single grant must be rejected. For batches, verify both the data actually read and actual recipients, not just declared metadata.

### 15.2. Decision authority and step skipping

- Change `subjectId`, tenant, or `offerId` to another object: does not create unauthorized grants.
- Someone with only profile-edit rights calls consent API on customer's behalf: not implicitly permitted.
- Client adds an option absent from offer or sends wildcard: reject or handle per strict explicit contract.
- Request omits new option: does not auto-enable that option.
- Use old confirmation token for a different offer, contact, or scope: does not activate.
- Job runs before additional confirmation completes: pending state must not count as `ACTIVE`.

### 15.3. Concurrency, retries, and withdrawal

1. Two requests with same command and content: one corresponding decision, no duplicate grants or business evidence.
2. Same command but different choice: conflict, no silent scope update.
3. Consent and withdrawal both using old version: clear arbitration or conflict, no lost decision.
4. Retry consent command after withdrawal: does not reactivate; response does not present stale snapshot as current state.
5. Withdrawal transaction commits before operation-issuance transaction: consent-requiring operation must not be accepted using stale state in the chosen consistency model.
6. Operation commits before withdrawal: handled per accepted-work policy; worker re-evaluates at specified step.
7. Activation event arrives after withdrawal event: projection does not regress version.
8. Withdraw all promotional emails when multiple overlapping grants exist: no old grant remains to unintentionally allow the action.

Use synchronization points to deterministically reproduce transaction order and test against the storage mechanism being protected. Simply mocking `isConsentActive()` to return true/false does not reveal concurrency or scope-merging bugs.

### 15.4. Other data usage paths

- Campaign list built before withdrawal but sent afterward: do not rely indefinitely on boolean snapshot.
- Exports, admin APIs, and background consumers: apply corresponding scope policies; do not use technical privileges to broaden data.
- Cache built for email channel: cannot be used for SMS or another tenant.
- State store unreachable: do not default to allowing.
- Worker receives duplicate job: creates no extra effects and does not reactivate grants.
- Actual data or recipients differ from evaluated plan: detect and block out-of-scope usage.

Verify durable state, data actually used, destination, and final effect. A request carrying `consentId` or a code branch calling policy is insufficient to prove consent scope is enforced.

## 16. Design exercise

A user agreed to receive promotional emails from Store A, but has not chosen SMS or sharing with B. A campaign job is queued. Later, the user disables all promotional emails from A; simultaneously, an old confirmation callback and a consent retry request arrive at the system.

Describe the data model, arbitration points, and handling for these questions:

1. Which dimensions must the scope contain so the job does not automatically add phone numbers or Party B?
2. How are the retry request and old callback constrained so they do not reactivate the withdrawn choice?
3. If two grants both cover promotional emails, how does "disable all promotional emails" change their validity?
4. Where are accepted-but-unsent jobs evaluated and transitioned?
5. If a request has already gone external, what can the system guarantee and what must it reconcile?
6. Which version do caches, outboxes, and consumers use to avoid applying stale state?
7. What minimal evidence explains why each single use was allowed or blocked?
