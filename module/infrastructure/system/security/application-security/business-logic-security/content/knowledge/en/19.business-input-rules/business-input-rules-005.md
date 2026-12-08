# Conditional Field Rules: Data Field Rules Based on Business Conditions

## 1. Lesson Objectives

In the **Business Input Rules** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **conditional field rules** are rules that determine whether a field is required, optional, or forbidden depending on business data and context.

For example, a refund via bank transfer may require a verified bank destination, whereas a refund to the original payment must not include an alternate destination. If you only check "this field is non-empty when the method is bank transfer," the system can still mishandle the remaining combinations.

Conditional field flaws can lead to price tampering, changing recipients, bypassing approvals, retaining stale invalid data, or routing the same intent through branches with weaker controls.

After this lesson, you will be able to:

- Define required, optional, forbidden, and server-controlled fields.
- Distinguish missing fields, null, empty, 0, and false per contract.
- Build a condition matrix covering both valid and invalid branches.
- Validate the final state after a PATCH rather than validating only the submitted fields.
- Use authoritative data to select branches and keep rules accurate under concurrent processing.
- Test techniques like omitting fields, injecting extra fields, changing discriminators, and keeping stale data to bypass rules.

## 2. What Do Conditional Rules Protect?

A form might display `bankDestinationId` only when the user selects `BANK_TRANSFER`. Yet a client can submit directly:

~~~json
{
  "refundMethod": "ORIGINAL_PAYMENT",
  "bankDestinationId": "destination-selected-by-client"
}
~~~

If the backend does not specify that this combination is forbidden, layers can interpret it differently:

~~~text
Validator sees ORIGINAL_PAYMENT so it does not require bankDestinationId.
Mapper still saves bankDestinationId because the payload includes that field.
Worker sees bankDestinationId present so it transfers funds to that destination.
~~~

The layers chose different branches. The request is valid JSON by type, yet invalid in business meaning.

Similar flaws:

| Missing rule | Possible consequence |
|---|---|
| Only an `if`, no `else` for forbidden fields | Data from another branch still affects processing |
| Treating `null` the same as omitted field in every operation | Unable to distinguish keep unchanged vs. clear during PATCH |
| Checking conditions on payload rather than final state | Invalid stale data remains |
| Trusting client-sent `requiresApproval` | Selecting a no-approval branch against policy |
| Allowing unrecognized discriminator and falling back to default | Evading requirements of a sensitive branch |
| Checking only that an ID exists | Linking destination or evidence from wrong tenant/beneficiary |
| Each layer has its own condition set | Validator, storage, and worker execute under different meanings |

## 3. Four Categories of Field Rules

| Category | Meaning | Example |
|---|---|---|
| Required | Must have a valid value when condition applies | `BANK_TRANSFER` requires `bankDestinationId` |
| Optional | May be omitted; if present must still be valid | Additional notes if policy permits |
| Forbidden | Must not be sent/attached in the specified context | `ORIGINAL_PAYMENT` has no alternate bank destination |
| Server-controlled | Determined by server; client cannot decide | `approvedBy`, authoritative `tenantId`, `requiresApproval` |

Required does not merely mean the field appears. A whitespace-only string, an unauthorized ID, or an invalid amount still fails the requirement.

Optional also does not mean any value may be sent. If an optional ID is accepted, the server must still verify permissions and relationships for that ID when it appears.

### 3.1. Write Both Branches When Business Requires It

Incomplete specification:

~~~text
If refundMethod = BANK_TRANSFER then require bankDestinationId.
~~~

More complete specification for the example:

~~~text
If refundMethod = BANK_TRANSFER:
    bankDestinationId must be present and eligible.

If refundMethod = ORIGINAL_PAYMENT:
    bankDestinationId must not be chosen;
    refund target comes from the server-verified original payment.
~~~

Not every `else` branch must be Forbidden. Some fields are genuinely Optional in the alternate branch; choose based on semantics, not DTO convenience.

### 3.2. Conditions Can Come from Multiple Sources

A field may depend on:

- Client-selectable discriminator, such as method type.
- Object type read from the server.
- Current state or revision.
- Actor permissions within the right tenant and object scope.
- Applicable risk/limit policy.
- Values of other fields.
- Action being performed: create, edit draft, or submit/confirm.

Client-proposed conditions must be validated. Authoritative conditions from the server must never be replaced by a self-declared client flag.

### 3.3. Multiple Rules Must Not Silently Cancel Each Other Out

For example, one rule requires `explanation`, while another rule forbids `explanation` in the same context. That is a conflict that must be resolved in policy or conditional data.

Do not arbitrarily pick the last rule in a list to override earlier ones. Simultaneously applicable constraints must all be satisfied together, or have an explicitly specified precedence order.

Lacking facts to determine a branch never means choosing the less restrictive branch.

## 4. Distinguish Data Presence States

| Input | Semantics to specify |
|---|---|
| Missing key | Caller did not provide field; in PATCH may mean keep unchanged |
| Key with value `null` | Caller sent null; may be a clear instruction if contract permits |
| Empty string | String value present with no content |
| Whitespace-only string | Must normalize/validate content per contract |
| Number `0` | Numeric value; valid or invalid depending on field |
| Boolean `false` | Boolean value that may be completely valid |
| Empty list | Empty collection present; distinct from omitting the list |

Do not use a generic "falsy" check to infer a field is missing. `false` can be a valid answer, while `amount=0` can be forbidden by a positive-amount rule.

### 4.1. Nullable DTOs Can Lose Information

If the binder maps both missing key and `key=null` to the same `null` value, the PATCH layer can no longer tell whether the caller wants to keep unchanged or clear.

You can use a type that explicitly represents presence, such as:

~~~text
FieldUpdate<T> =
    Unspecified
    Clear
    Set(value)
~~~

Type names vary by project. What matters is not losing intent before applying rules.

### 4.2. Normalization Must Have a Contract

Whitespace in `explanation` can be normalized before checking length/content. For discriminators, IDs, and business codes, specify clearly whether normalization is allowed or exact matching is required.

Do not silently coerce an unrecognized value into a default method. Do not strip forbidden fields before the validator can detect them and then leave another layer still reading raw values.

All layers must operate on the same accepted representation.

### 4.3. Ambiguous Input Must Be Handled Early

If a payload contains duplicate keys or representations unsupported by the contract, parsers may disagree on the effective value.

For fields deciding sensitive branches, use an explicit, consistent decoding policy—such as rejecting duplicate keys before business processing. Never let the gateway inspect one `refundMethod` while the handler uses another `refundMethod` from the same payload.

## 5. Rule Matrix for Refund Requests

The policy below is an example for learning purposes:

- Requests are created within a verified tenant and bound to a valid payment.
- There are two methods: `ORIGINAL_PAYMENT` and `BANK_TRANSFER`.
- Not every actor/payment may use `BANK_TRANSFER`; the server determines the allowed method set.
- Amount is an integer in the smallest unit defined by the system for the payment's currency.
- Reasons include `ORDER_CANCELLED` and `OTHER`.
- `ORDER_CANCELLED` is accepted only when server-side facts confirm matching order-cancellation conditions.
- Approval requirements are determined by the server; no approval-bypass flag is accepted.

### 5.1. Rules on Creation

| Field | `ORIGINAL_PAYMENT` | `BANK_TRANSFER` |
|---|---|---|
| `paymentId` | Required; right tenant and scope | Required; right tenant and scope |
| `refundMethod` | Required; valid enum and policy-permitted | Required; valid enum and policy-permitted |
| `amountMinor` | Required; positive, valid per payment | Required; positive, valid per payment |
| `bankDestinationId` | Forbidden | Required; eligible destination |
| `reasonCode` | Required, in supported set | Required, in supported set |
| `explanation` | Per `reasonCode` rule below | Per `reasonCode` rule below |
| `requiresApproval`, `approvedBy`, `status` | Client cannot decide | Client cannot decide |
| Authoritative `tenantId`, `currency` | Server sets from context/payment | Server sets from context/payment |

In the illustrative CREATE contract, a forbidden field must not be sent even as `null`. Choose explicit rejection so the caller fixes the request and data from another branch never enters the pipeline.

### 5.2. Rules by `reasonCode`

| `reasonCode` | `explanation` | Additional facts |
|---|---|---|
| `OTHER` | Required with content after normalization, within length limit | General refund conditions still apply |
| `ORDER_CANCELLED` | Forbidden in the illustrative contract | Server confirms matching order status/relationship |

For example, choose a maximum `explanation` limit of 1,000 characters under the application's counting convention. The limit and counting method must align across API, storage, and UI; there is no single limit right for every product.

If a reason code relaxes evidence requirements or changes the approval workflow, the server must have grounds for applying that branch. Never treat a self-declared `reasonCode` as proof that an event occurred.

### 5.3. Four Combinations That Must Be Fully Understood

~~~text
ORIGINAL_PAYMENT + OTHER:
  no bankDestinationId
  valid explanation

ORIGINAL_PAYMENT + ORDER_CANCELLED:
  no bankDestinationId
  no explanation
  valid order-cancellation facts

BANK_TRANSFER + OTHER:
  eligible bankDestinationId
  valid explanation

BANK_TRANSFER + ORDER_CANCELLED:
  eligible bankDestinationId
  no explanation
  valid order-cancellation facts
~~~

Every combination must still satisfy actor permissions, state, amount, and method policy.

You cannot test only that `BANK_TRANSFER` requires a destination and conclude the entire matrix is safe.

## 6. Request Examples and Interpretation

### 6.1. Refund to Original Payment with Other Reason

~~~json
{
  "paymentId": "payment-31",
  "refundMethod": "ORIGINAL_PAYMENT",
  "amountMinor": 150000,
  "reasonCode": "OTHER",
  "explanation": "Adjustment per support case resolution."
}
~~~

The request has a valid structure. The server must still verify the payment, scope, state, and amount conditions. Never accept an alternate account from the body to override the original payment's refund target.

### 6.2. Bank Transfer After Order Cancellation

~~~json
{
  "paymentId": "payment-31",
  "refundMethod": "BANK_TRANSFER",
  "amountMinor": 150000,
  "reasonCode": "ORDER_CANCELLED",
  "bankDestinationId": "destination-12"
}
~~~

Beyond structure, the server needs to confirm:

- The actor is permitted to use `BANK_TRANSFER` on this payment.
- `destination-12` belongs to a tenant/beneficiary relationship permitted by policy.
- The destination is active, verified, and usable for this action.
- Order-related facts support `reasonCode`.
- Amount and currency match/come from authoritative sources.

An existing ID is not enough. Also never accept `isVerified=true` sent by the client in place of the destination's verification status.

### 6.3. Combination That Must Be Blocked

~~~json
{
  "paymentId": "payment-31",
  "refundMethod": "ORIGINAL_PAYMENT",
  "amountMinor": 150000,
  "reasonCode": "OTHER",
  "explanation": "   ",
  "bankDestinationId": "destination-12",
  "requiresApproval": false
}
~~~

There are at least three independent issues:

- `explanation` lacks valid content.
- `bankDestinationId` is forbidden under the `ORIGINAL_PAYMENT` branch.
- `requiresApproval` is server-controlled data.

Do not "fix" the request by switching the method to `BANK_TRANSFER` just because a destination appeared. Also do not strip inconvenient fields and execute in a way the caller never verified.

Multiple safe field errors may be returned in one response, without disclosing data or policies beyond the actor's authority.

## 7. Validating on the Normalized Candidate and Facts

### 7.1. Separating Three Kinds of Responsibility

~~~text
Decode / API contract:
  which fields are accepted, data types, presence, enums, basic bounds.

Conditional domain validation:
  whether the field combination in the final state is valid.

Authorization and facts validation:
  whether the actor may choose the branch; whether related objects are eligible.
~~~

Layers can be organized differently, but none of these parts may be omitted.

Using only a "not blank" annotation on a field cannot express the full relationship among method, reason, state, and related objects.

### 7.2. Illustrative Java for Candidate-State Validation

The code below is a sketch, not a standalone program. The candidate has already been normalized and preserves exact update-operation semantics. Enums are strictly decoded; facts come from the server.

~~~java
void validateCandidate(
        RefundCandidate candidate,
        TrustedRefundFacts facts) {

    var errors = new FieldErrors();

    errors.require(
            facts.allowedMethodsForActor()
                    .contains(candidate.refundMethod()),
            "refundMethod", "METHOD_NOT_ALLOWED");

    errors.require(
            candidate.amountMinor() > 0,
            "amountMinor", "AMOUNT_MUST_BE_POSITIVE");

    errors.require(
            candidate.amountMinor() <= facts.refundableAtSnapshot(),
            "amountMinor", "AMOUNT_EXCEEDS_AVAILABLE");

    switch (candidate.refundMethod()) {
        case ORIGINAL_PAYMENT -> errors.requireAbsent(
                "bankDestinationId",
                candidate.bankDestinationId());

        case BANK_TRANSFER -> {
            errors.requirePresent(
                    "bankDestinationId",
                    candidate.bankDestinationId());
            if (candidate.bankDestinationId() != null) {
                errors.require(
                        facts.destinationEligibleFor(
                                candidate.bankDestinationId()),
                        "bankDestinationId",
                        "DESTINATION_NOT_ELIGIBLE");
            }
        }
    }

    switch (candidate.reasonCode()) {
        case OTHER -> errors.requireMeaningfulText(
                "explanation", candidate.explanation(), 1000);

        case ORDER_CANCELLED -> {
            errors.requireAbsent(
                    "explanation", candidate.explanation());
            errors.require(
                    facts.orderCancellationEligible(),
                    "reasonCode", "REASON_NOT_SUPPORTED_BY_FACTS");
        }
    }

    errors.throwIfAny();
}
~~~

`requireAbsent` in the example checks that the candidate no longer holds a domain value for the field. Forbidding `key=null` in CREATE must be checked at the presence layer before the mapper erases that distinction.

Helpers must not use Java `assert` for mandatory controls. An unreachable facts source must lead to an appropriate error/wait state, never returning `true` or using a looser default limit.

### 7.3. Validators Do Not Replace Point-of-Decision Checks

`refundableAtSnapshot` is the remaining amount at the snapshot used. Saving a draft does not necessarily reserve the limit.

When approving or disbursing, re-check under the transaction and relevant state. Never treat a draft-creation validation as a permanent entitlement to consume the limit.

Similarly, if a destination's payout details can change, bind approval/execution to the exact version/snapshot or re-verify per policy. A valid `destinationId` yesterday does not prove all of its current details were approved.

## 8. PATCH Must Be Validated on the Final State

### 8.1. PATCH Contract in the Example

The lesson adopts an explicit convention for the draft-editing endpoint:

~~~text
Field omitted:
    keep current value unchanged.

Field sent as null:
    request to clear, valid only for clearable fields.

Field sent with value:
    set new value after decode / normalization / permission check.
~~~

This is the API's illustrative contract, not an assumption that every PATCH endpoint shares identical semantics.

In the example:

- `bankDestinationId` and `explanation` accept Clear commands.
- `refundMethod`, `reasonCode`, and `amountMinor` cannot be cleared.
- `paymentId` bound to the draft cannot be changed via this PATCH.
- Server-controlled fields cannot be updated.
- Only drafts in `DRAFT` state can be edited through this endpoint.

CREATE and PATCH may have different presence contracts. `null` in PATCH is a valid clear instruction in certain cases; that does not mean CREATE may send a forbidden field as `null`.

### 8.2. Merge the Patch into the Current Record Before Validating

Suppose the existing draft has:

~~~json
{
  "refundMethod": "BANK_TRANSFER",
  "bankDestinationId": "destination-12",
  "reasonCode": "OTHER",
  "explanation": "Adjustment per support resolution.",
  "amountMinor": 150000
}
~~~

The caller sends:

~~~json
{
  "refundMethod": "ORIGINAL_PAYMENT"
}
~~~

If only the payload is checked, `bankDestinationId` is absent and might pass. Yet under the contract keeping omitted fields unchanged, the candidate still has `destination-12`.

That candidate violates the rule that `ORIGINAL_PAYMENT` has no alternate bank destination. The request must be rejected or routed through a method-switching command with clearly published clearing semantics.

In the illustrative PATCH endpoint, the proper request is:

~~~json
{
  "refundMethod": "ORIGINAL_PAYMENT",
  "bankDestinationId": null
}
~~~

The Clear instruction removes the alternate destination from the candidate, and then the validator checks the entire combination.

Never silently retain the destination as a fallback if refunding to the original payment fails. If the product needs payment fallback, it requires its own policy, permissions, and workflow.

### 8.3. Changing the Reason Has the Same Issue

When currently `OTHER` with a populated `explanation`, the caller sends only:

~~~json
{
  "reasonCode": "ORDER_CANCELLED"
}
~~~

The candidate still retains `explanation`, which is invalid under the example matrix.

The caller must send the appropriate clear instruction; the server must also verify order-cancellation facts. Conversely, switching from `ORDER_CANCELLED` to `OTHER` must supply `explanation` if the candidate does not yet have valid content.

Clearing `explanation` while remaining `OTHER` must also be blocked. Allowing a field to accept Clear does not mean the resulting state after Clear is always valid.

### 8.4. Do Not Apply CREATE Defaults to PATCH

If `refundMethod` is omitted in PATCH, never default it to `ORIGINAL_PAYMENT` as if creating a new request.

A context-inappropriate default can switch methods, drop data, or evade the stored branch's conditions without the caller intentionally requesting it.

Separate "no change" from "reset to default." If a reset is needed, use an explicitly specified operation.

### 8.5. Persist Only an Accepted Candidate

Appropriate flow:

~~~text
Read current record under protection.
Apply Unspecified / Clear / Set operations to a candidate copy.
Normalize per contract.
Check permissions for the actual changes.
Evaluate all conditional rules on the candidate.
Compute server-managed values.
Persist the valid candidate atomically.
~~~

Do not sequentially save the method, clear the destination, and then validate. A failing step can leave a half-transitioned record.

If a specialized endpoint automatically clears fields that no longer apply, publish that behavior clearly, execute it in the same transaction, and still validate inputs/permissions. Never let a mapper or worker decide to clear fields at a different time.

## 9. Protecting Discriminators and Authoritative Data

### 9.1. Being Allowed to Pick a Branch Does Not Mean Picking Any Branch

An enum that decodes successfully only proves the value belongs to the supported name set. The actor may still lack permission to use `BANK_TRANSFER` for this payment.

`allowedMethods` must come from server-side policy and facts. For instance, original-payment refund capability, payment type, or actor permissions can affect eligibility.

Never accept a flag like `allowBankTransfer`, `isVerified`, or `requiresApproval` to override those decisions.

### 9.2. Risk-Based Conditions Must Be Computed from Real Data

Dangerous pattern:

~~~text
If request.requiresApproval = false:
    do not require approvalReference.
~~~

The client is deciding for itself whether controls are needed.

Instead:

~~~text
Server computes approval requirement from:
  validated candidate
  + actual payment and state
  + authoritative policy / limits
  + necessary risk facts.
~~~

If approval is a separate step, the system enters an awaiting-approval state and lets execution proceed only after valid evidence.

Do not merely require a non-empty `approvalReference` string and consider it approved. You must verify the exact object, revision, approver, status, and authority.

### 9.3. Reference Fields Require Relationship Verification

For `bankDestinationId`, or `evidenceDocumentId` in another domain, verify more than "not null":

- The referenced object exists within the proper access boundary.
- The relationship with the tenant, customer, or record is valid.
- The actor is permitted to use that object for the action under evaluation.
- Status and version are appropriate.
- Approved/executed content has not changed meaning afterward.

Never return detailed errors revealing that a destination in another tenant exists. Use a safe error code for the caller while logging richer reasons under protected access.

### 9.4. Layers Must Not Pick Branches from Different Signals

The validator, domain, and worker should use the same accepted discriminator and snapshot.

Avoid:

~~~text
Validator picks branch from refundMethod.
Repository infers branch from whether bankDestinationId is null.
Worker picks branch from a separate default value.
~~~

If conversions between representations are needed, maintain an explicit mapping and testable invariants.

Branch-specific command types can help reduce impossible states—for example, an original-payment refund command carrying no alternate destination field. Even so, permissions, tenant, and dynamic facts still need runtime checks.

## 10. Transactions, State, and Concurrency Handling

### 10.1. Two Validation Layers at Two Points in Time

Basic decoding and syntax/presence checks can run before a transaction. Rules relying on current data must be evaluated with an appropriate consistency mechanism.

A draft-editing flow:

~~~text
Authenticate actor and tenant.
Decode strictly, preserving presence.
Begin transaction.
  Load/lock refund within right tenant.
  Check EDIT_DRAFT permission and expected version.
  Verify DRAFT state.
  Build candidate from current data and patch.
  Fetch authoritative policy/facts.
  Validate field rules, relationships, and parameters.
  Compute server-determined values.
  Increment revision/version appropriately.
  Save, mandatory audit, and outbox.
Commit.
~~~

If a mandatory step fails, never leave the new method with the old destination or a cleared explanation while the reason still requires one.

A local transaction does not lock data in an external service. If external facts affect decisions, define freshness bounds, version checks, or handling when unavailable.

### 10.2. Edit vs. Submit Race

Suppose one request edits a draft while another submits:

~~~text
If edit wins:
    submit must see the new revision or be blocked by stale version.

If submit wins:
    the DRAFT edit path must not modify already-submitted content.
~~~

Locking/versioning and state checks must coordinate on the same data. Validating a detached copy and overwriting afterward without protective conditions is insufficient.

### 10.3. Draft Conditions Do Not Replace Pre-Effect Conditions

The remaining refundable amount changes as other requests are approved. The destination or policy can also change before payout.

When triggering effects, re-verify required conditions and bind to approved content. If reservations exist, acquiring/releasing them must use transactions and matching invariants.

A request with valid fields does not by itself grant approval authority, payout authority, or duplicate-execution protection.

## 11. Idempotency Must Not Erase Presence Semantics

Fingerprints must be derived from the canonical command representation per contract, not solely from raw JSON or a DTO that has lost information.

With PATCH:

~~~text
Omit bankDestinationId:
    keep unchanged.

Send bankDestinationId = null:
    clear.
~~~

Two commands with different meanings must not be merged just because a binder turned both into `null`.

Key order or value representations may be normalized per published rules, while preserving business-meaningful differences.

Retrying an already-completed operation with the same key and content returns the stored result subject to current read permissions, rather than re-applying the patch to a record that may have changed. Same key with a different command must be detected.

Receipt scope must bind tenant, actor/scope, and action appropriately. Knowing a key does not replace permission checks to view the outcome.

## 12. Dependency Patterns That Commonly Need Explicit Specification

### 12.1. A One-Way Condition Does Not Automatically Become Two-Way

The rule "if A is present then B must be present" does not say B is allowed only when A is present.

If the business wants both directions, write it explicitly or use a model that expresses the exact relationship.

| Pattern | How to check meaning |
|---|---|
| A implies B | If A is present, B must be present |
| Both present or both absent | Presence of A and B must match |
| At least one | Count of fields with valid values is >= 1 |
| Exactly one | Count of fields with valid values equals 1 |
| A forbids B | Combination where both A and B are present is rejected |
| By discriminator | Each branch has its own required/optional/forbidden set |

For instance, `startDate` and `endDate` both being present is not enough; when present, `startDate` must also precede `endDate` per policy.

Two fields both marked Optional also do not automatically create an "at least one must be chosen" rule.

### 12.2. Nested Fields and Lists

If each evidence item has `type=TEXT` or `type=FILE`:

~~~text
TEXT:
  requires non-empty text
  forbids fileId

FILE:
  requires eligible fileId
  forbids text
~~~

Validate each element as well as list-level conditions such as count, duplicates, or total size if capped by the product.

An existing empty list does not satisfy "must have at least one piece of evidence." A syntactically valid `fileId` may still belong to another record or tenant.

When PATCHing nested data, specify replacement vs. partial merge; never let the validator assume replacement while the mapper merges and retains old subfields.

### 12.3. UI Metadata Is Only Point-in-Time Guidance

The server may return `allowedMethods` or field descriptions so the UI renders properly. Yet when the command arrives, the server still re-validates against current data and policy.

Never accept a schema/rule definition from the client as authority for the client's own request. If rules are configurable, permission to edit/publish rules and applied versions must also be governed.

Syncing display logic reduces user mistakes without replacing backend verification.

## 13. Errors Must Aid Input Correction Without Exposing Out-of-Scope Data

A field-level error might contain:

~~~json
{
  "errors": [
    {
      "field": "bankDestinationId",
      "code": "FIELD_NOT_ALLOWED",
      "message": "Bank destination cannot be selected for this method."
    },
    {
      "field": "explanation",
      "code": "MISSING_CONDITIONAL_FIELD",
      "message": "A meaningful explanation is required when selecting Other reason."
    }
  ]
}
~~~

Internally distinguish:

- Input invalid under rules.
- Actor not allowed to pick branch/action.
- Related object ineligible or out of scope.
- Version/state changed.
- Missing facts because a dependency failed.
- Conflicting policy configuration.

Never disclose that a destination is "not allowed because it belongs to tenant B, account number ..." to someone unauthorized to know that data.

Audits/logs may record `commandId`, tenant, actor, object/revision, rule version, field path, and necessary reason codes. Avoid storing full payout account details, tokens, or sensitive documents.

Never use free-text message strings as the sole contract for clients. Stable reason codes support testing and localization changes.

## 14. Testing Conditional Field Rules

### 14.1. Start from All Business Combinations

With the two methods and two reasonCodes in the example, prepare all four valid requests alongside matching facts.

Then generate targeted mutations:

~~~text
Omit each required field.
Add each forbidden field.
Replace valid values with null/empty/whitespace.
Switch discriminator while retaining the old branch's fields.
Change permissions or facts while keeping the payload identical.
~~~

Expected results must come from an independent business matrix rather than calling the validator under test to compute expected results.

### 14.2. Scenario Matrix

| Scenario | What must be verified |
|---|---|
| `BANK_TRANSFER` missing destination | Blocked; never creates a destination-less state |
| `BANK_TRANSFER` with null/empty destination | Presence of key alone is not treated as sufficient |
| `ORIGINAL_PAYMENT` sends non-empty destination | Alternate branch destination is neither saved nor used |
| CREATE sends forbidden field as `null` | Enforces strict presence contract |
| `OTHER` missing/blank explanation | Does not satisfy required rule |
| `ORDER_CANCELLED` retains explanation | Blocked per example matrix |
| `ORDER_CANCELLED` but facts do not support it | Does not trust reason code as proof |
| Unrecognized method/reason enum | Does not fall back to an easier branch |
| Payload has duplicate keys for discriminator | Decoded per specified policy, no divergence across layers |
| Client sends `requiresApproval=false` or `isVerified=true` | Does not disable controls or spoof verification |
| Actor not allowed to use `BANK_TRANSFER` | Rejected even when field structure is valid |
| Destination exists but wrong tenant/beneficiary | No out-of-scope link or payout created |
| PATCH changes method without clearing old destination | Validates final candidate and blocks invalid combination |
| PATCH clears destination while still `BANK_TRANSFER` | Blocked because final state lacks required field |
| PATCH omits method | Kept unchanged per contract; does not apply CREATE default |
| PATCH `amountMinor=null` | Does not clear a non-clearable field |
| Switch reason to `OTHER` without explanation | Blocked based on final candidate |
| Concurrent edit and submit | Does not mistakenly alter submitted revision |
| Mandatory audit/outbox write fails | No partial changes saved |
| Same idempotency key where missing/null mean different things | Not collapsed into the same command outside contract |
| Policy/facts source unresponsive | Does not pick less restrictive branch to continue |
| Job picks up saved data | Uses same method/snapshot; never infers branch from leftover fields |

### 14.3. Inspect Committed Data After Rejected Requests

For an invalid CREATE, verify no refund, reservation, or job exists from the attempt.

For an invalid PATCH, re-read in a new transaction:

~~~text
refundMethod unchanged
destination/explanation unchanged
amount and payment link unchanged
revision/version reflects no successful change
no outbox entry for the blocked command
no unintended execution/approval step triggered
~~~

Security events or attempt logs may appear by design. Do not confuse them with audits proving a successful edit.

Checking only the HTTP response misses cases where the handler partially saved data before returning an error.

### 14.4. Fault Injection in Branch-Switching Updates

Prepare a `BANK_TRANSFER` draft with a valid destination. Send a patch switching to `ORIGINAL_PAYMENT` and clearing the destination.

Inject a controlled failure at a mandatory post-update step inside the transaction, such as audit insertion.

After the transaction finishes, the entire state must revert to the prior version: old method, old destination, old version, and no success event.

This confirms the method and dependent fields are not split across separate commits.

### 14.5. Concurrency Tests Must Hit the Exact Decision Point

Use two independent transactions/connections for editing the draft and submitting. Coordinate them so both race on the same state/version.

After both finish, verify:

- The submitted content is a fully validated candidate.
- No leftover field from an old branch exerts forbidden influence.
- No DRAFT edit silently overwrote the submitted record.
- Approval rules were computed for that exact revision.

Do not merely mock versions or run two sequential requests and conclude concurrency safety.

## 15. Practical Case: Keeping an Old Field to Switch Control Branches

Suppose a product allows auto-processing some small refunds to the original payment, while every `BANK_TRANSFER` must go through a separate review step.

Initially the draft has:

~~~text
method = BANK_TRANSFER
destination = destination-12
requiresApproval = true, computed by server
~~~

The caller PATCHes only `method=ORIGINAL_PAYMENT`. A flawed implementation might:

~~~text
Validator inspects only the patch, sees no destination, and passes.
Mapper keeps destination-12 because the field was omitted.
Server computes requiresApproval=false based on the new method.
Worker sees destination populated and executes a bank transfer.
~~~

As a result, the control branch and execution branch no longer share the same meaning.

Related points to fix:

1. Build and validate the candidate after merging the patch.
2. Do not allow `ORIGINAL_PAYMENT` to retain an alternate destination.
3. Compute server-controlled fields from the validated candidate and authoritative facts.
4. Persist method, dependent fields, and revision consistently.
5. Worker executes strictly the accepted method/snapshot.
6. Check prior to side effects that the operation's own approval requirements are satisfied.

If the caller intentionally clears `destination` to validly switch to `ORIGINAL_PAYMENT`, the flow must genuinely refund to the original payment per policy. No hidden bank-transfer fallback may exist.

## 16. Specification Template for a Conditional Rule Set

~~~text
Actions: CREATE / PATCH / SUBMIT / EXECUTE:
Target object, tenant, and applicable states:
Discriminator and authoritative sources:
Supported branches and permission to choose each branch:

For each field:
  required / optional / forbidden / server-controlled
  applicability conditions
  valid type and values
  meaning of missing / null / empty / zero / false
  whether clearable or editable

Cross-field, nested structure, and list rules:
Normalization and candidate-building rules:
Referenced objects and relationship conditions:
Server-computed values:

Version/transaction and re-verification timing:
How idempotency fingerprints preserve presence:
Errors, audit, and non-disclosable data:
Branch-switching, field-omission, and mid-flight failure test cases:
~~~

## 17. Self-Check Questions

1. Why does "`BANK_TRANSFER` requires destination" fail to protect `ORIGINAL_PAYMENT`?
2. Does an Optional field still need permission and relationship checks when present?
3. How do missing and `null` differ in your PATCH contract?
4. Which old fields can be left behind when changing a discriminator?
5. Which facts is the server using to pick branches, and can the client spoof them?
6. Which candidate is validated, which candidate is persisted, and which snapshot does the worker execute?
7. If a forbidden field is only hidden in the UI, through what paths can an attacker still send it?
8. Which conditions must be re-checked at submit, approve, or before external side effects?
9. Do tests prove an invalid request leaves behind no partial data or jobs?

An enforceable conditional rule must keep **branch-selection conditions, individual field semantics, and the final accepted state** aligned. That contract must live on the server and remain intact across updates, transactions, approvals, and reprocessing.
