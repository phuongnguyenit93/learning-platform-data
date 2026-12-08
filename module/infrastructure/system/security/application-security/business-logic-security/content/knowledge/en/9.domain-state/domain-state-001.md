# State Vocabulary in Domain Modeling

## 1. Why Do State Names Matter for Security?

A **state vocabulary** is a set of well-defined terms describing the condition of a business object at a given point in time. This vocabulary helps business owners, developers, testers, and operators mean the same thing when using a code such as `APPROVED`, `IN_PROGRESS`, or `CANCELLED`.

An ambiguous name can lead to wrong decisions:

- Does `SUCCESS` mean the request was sent successfully, or that money has been captured?
- Does `APPROVED` mean a manager approved the content, or that the bank accepted the payment?
- Does `CANCELLED` mean shipment was cancelled, reservation was cancelled, or a refund has been issued?
- What is `PENDING` waiting for, what evidence is it waiting for, and for how long?
- Does `FAILED` mean a confirmed failure conclusion, or merely that no response has been received yet?

If components interpret these differently, one service may ship goods after another service has only enqueued a payment command. Every enum value is type-valid, yet the rule "only ship after prerequisites are met" is still broken.

This lesson belongs to the **Domain State** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. After this lesson, you can:

- Write state definitions that specify the target object, scope, and evidence.
- Distinguish states from commands, events, guards, facts, and display labels.
- Separate approval, payment, and fulfillment dimensions when they have independent semantics.
- Represent states in Java and data contracts without implicitly granting authority.
- Design test scenarios for misinterpretations that could lead to logic abuse.

## 2. State Needs a Shared Language

### 2.1. Each Term Must Have One Meaning in the Chosen Context

The phrase "the order has been accepted" might mean:

- The system received the input data.
- The order passed input validation.
- A manager approved it.
- Payment has been confirmed.
- The warehouse accepted the task.
- The order has been delivered.

Identify which object and which decision are being referred to. Specific terms such as `PENDING_REVIEW`, `CAPTURE_CONFIRMED`, or `RELEASED` can be used in their respective dimensions.

The *ubiquitous language* concept in Domain-Driven Design emphasizes a shared, rigorous language between developers and domain experts. See [Martin Fowler: Ubiquitous Language](https://martinfowler.com/bliki/UbiquitousLanguage.html).

A term does not need the exact same meaning across every system. However, within a single contract or business context, its meaning must be explicitly specified and used consistently.

### 2.2. Code Identifiers, Display Labels, and Definitions Are Three Different Things

| Component | Example | Role |
|---|---|---|
| Stable code | `approval.approved` | Used in contracts, storage, or interchange by design |
| Java name | `ApprovalState.APPROVED` | Typed representation in code |
| Display label | Approved | Shown to users |
| Definition | A valid approval decision exists for a specific content version | Basis for shared understanding and verification |

Changing a localized UI label should not accidentally alter a stored code. Renaming a Java constant should not strip historical data of its meaning either.

Conversely, keeping the same code while changing its meaning is still a breaking contract change. Legacy consumers may continue acting on a decision that no longer holds true.

## 3. Distinguishing Foundational Terms

| Term | Meaning | Example |
|---|---|---|
| State | A modeled condition in an object's lifecycle | Request is awaiting review |
| Status | How a system represents or exposes a state field/code | `approvalStatus` in a response |
| Command | An intent asking the system to perform an action; may be rejected | `ApproveOrder` |
| Event | A statement about something that has occurred within a defined scope | `OrderApproved` |
| Transition | A valid change from a source state to a target state | Pending review → Approved |
| Guard | A condition that must hold for a transition to be accepted | Valid permission, matching version, no self-approval |
| Invariant | A rule that must hold across a defined scope | Never ship twice for the same release authorization |
| Fact | Supporting information, potentially more detailed than a state code | Amount, currency, and capture reference |
| Projection | A read model derived from authoritative data for querying/display | "Processing" badge on the order page |
| Terminal state | An ending state of a specific lifecycle or dimension | Rejected for a review round |

There is no universal naming rule forcing every project to use `State` and `Status` strictly as shown in the first two rows. What matters is that the project documents its usage clearly and never grants authority based on confusion between them.

### 3.1. A Command Is Not Yet a Successful Event

A client sending `ApproveOrder` does not make the order `APPROVED`. The backend still has to validate and commit the decision.

A `PaymentRequestAccepted` event may only mean the payment intent was received. It is not synonymous with `PaymentCaptureConfirmed`. Every event must state accurately the stage it proves.

If an event asserts that a business decision has been persisted, event emission must align with that commit. Never publish "approved" for a rolled-back transaction.

### 3.2. UI Conditions Are Not Permissions or Authoritative State

`canApprove=true` in a response can help the UI render a button. It is a point-in-time evaluation result, not a credential for the next request.

The backend must re-check everything when handling the action. While the user was viewing the page, the order's content may have changed, someone else may have approved it, or the caller's permissions may have changed.

### 3.3. Do Not Mix Request Status with Business State

HTTP 200, a completed future, or an enqueued message all describe stages of technical processing. Business meaning depends on the specific contract.

An API returning "accepted" must enable the caller to distinguish pending from completed. Using the same `SUCCESS` string across every layer can cause downstream components to release goods or grant access too early.

## 4. What Must a State Definition Answer?

A vocabulary entry should include:

- **Object:** order, request, payment operation, or shipment?
- **State dimension:** approval, payment, fulfillment, or error handling?
- **Meaning:** what business proposition is being asserted?
- **Evidence:** what data or decision justifies the assertion?
- **Authoritative source:** which component has authority to create or update it?
- **Do not infer:** what does this name *not* prove?
- **Entry/exit conditions:** summary of relevant transitions and guards.
- **Mutable data:** which fields may still change?
- **Time semantics:** is there a deadline or follow-up clarification after a cutoff?
- **Finality:** which dimension ends here, and what obligations remain?
- **Versioning and traceability:** contract version, actor, and related facts.

Not every entry requires lengthy documentation. However, for states governing money, goods, or permissions, missing meaning and missing evidence easily cause severe flaws.

### Sample Entry: APPROVED

| Attribute | Illustrative Definition |
|---|---|
| Object | Purchase order requiring approval |
| Dimension | Approval |
| Code | `approval.approved` |
| Meaning | A system-accepted approval decision exists for a specific content version |
| Evidence | Approver, timestamp, permission basis, and content version/digest |
| Do not infer | Does not assert funds were captured, inventory was reserved, or goods were shipped |
| Critical fields | Amount, line items, and content must be bound to the approval decision |
| On content edit | Re-evaluate approval validity according to policy |
| On execution | Verify the decision still applies to current content and conditions |
| Traceability | Links requesting command, committed decision, and corresponding event |

A single `approved=true` flag does not carry enough information for this entry. Still, a boolean computed from authoritative data can be useful as a derived property; the problem is letting it replace the full meaning and evidence.

## 5. Building a Vocabulary for an Order Example

### 5.1. Business Assumptions

The example in this lesson uses a purchase order with three dimensions:

1. Content approval.
2. Confirmation of a full payment capture operation.
3. Authorization and execution of shipment.

The order has a positive total amount in VND and requires approval before initiating payment. Release for shipment may only be granted when the approved content remains valid and payment capture has been confirmed.

The payment vocabulary below models a single whole-order payment context/operation. Technical retries may still occur for the same operation. Multi-capture flows, multiple independent attempts, partial captures, refunds, or settlement are modeled further in real-world systems; they are omitted from this minimal example enum.

### 5.2. Approval Dimension

| Java Code | Meaning | Does Not Prove by Itself |
|---|---|---|
| `DRAFT` | Content is being prepared and has not been submitted into this review round | No execution rights merely because data was saved |
| `PENDING_REVIEW` | Content has been submitted and is awaiting an authoritative decision | Not yet approved |
| `APPROVED` | A valid approval decision exists for a specific content version | No proof of payment or shipment |
| `REJECTED` | The review round ended in a rejection decision | Does not erase payment facts if external exceptions already occurred |

Policy may allow editing and starting a new review round. If so, rounds/versions must be identified so old decisions are never applied to new content.

### 5.3. Payment Dimension

| Java Code | Meaning in This Model | Evidence or Limit |
|---|---|---|
| `NOT_STARTED` | No intent to start the payment operation under consideration has been accepted | Must not be inferred simply because an old response was lost |
| `IN_PROGRESS` | The operation was accepted and has no final outcome yet | Has an operation ID and durable intent; insufficient to ship goods |
| `CAPTURE_CONFIRMED` | Verified capture matching the full payable content | Correct transaction, payee, amount, currency, and confirmation type |
| `FAILED_CONFIRMED` | Authoritative conclusion that this operation failed and no success outcome can still arrive per contract | Distinct from a timeout or connection error |
| `OUTCOME_UNKNOWN` | Insufficient evidence to conclude whether capture occurred or not | Requires clarification/reconciliation; do not blindly submit a new operation |

The name `CAPTURE_CONFIRMED` is chosen to avoid confusing request acceptance or a card authorization hold with capture evidence. The exact meaning of provider data must be mapped according to the integration contract.

This state also does not assert that settlement or reconciliation has completed. If those steps protect valuable assets, they require separate vocabulary and data.

### 5.4. Fulfillment Dimension

| Java Code | Meaning | Does Not Prove by Itself |
|---|---|---|
| `NOT_RELEASED` | Release authorization has not been granted for this fulfillment run | Says nothing about where approval or payment stands |
| `RELEASED` | Release authorization granted with identity and business conditions checked | Does not guarantee goods have left the warehouse |
| `SHIPPED` | System-accepted proof of dispatch/handover per process | Does not guarantee customer delivery or preclude returns |
| `CANCELLED` | This fulfillment flow was cancelled and cannot proceed via normal release | Does not assert payment was not captured or was refunded |

A single order can have multiple dimensions active simultaneously. Setting `fulfillment=CANCELLED` must not automatically erase an already-occurred capture confirmation.

## 6. One Object Can Have Multiple State Dimensions

### 6.1. Split When the Questions Differ

A single `orderStatus` field mixing `APPROVED`, `PAID`, `SHIPPED`, and `REFUNDED` easily loses information. Transitioning to `PAID` may make the system forget which version was approved; transitioning to `CANCELLED` may hide an obligation to handle captured funds.

It can be represented as:

```text
approvalState    = APPROVED
paymentState     = CAPTURE_CONFIRMED
fulfillmentState = NOT_RELEASED
```

Separate dimensions express multiple facts concurrently. They still have conditional relationships; separating fields does not make every combination permissible through the normal flow.

Statechart models also provide a way to represent concurrent active state regions. [W3C SCXML](https://www.w3.org/TR/scxml/#parallel) describes this concept; it does not require a business model to use multiple threads or a specific SCXML engine.

### 6.2. Different Combinations Carry Different Meanings

| Approval | Payment | Fulfillment | Meaning for Release Authorization |
|---|---|---|---|
| `APPROVED` | `NOT_STARTED` | `NOT_RELEASED` | Insufficient payment capture evidence |
| `APPROVED` | `IN_PROGRESS` | `NOT_RELEASED` | Payment condition not yet completed |
| `APPROVED` | `OUTCOME_UNKNOWN` | `NOT_RELEASED` | Must clarify; treat neither as captured nor uncaptured |
| `APPROVED` | `CAPTURE_CONFIRMED` | `NOT_RELEASED` | Minimal state prerequisites met; other guards still apply |
| `PENDING_REVIEW` | `CAPTURE_CONFIRMED` | `NOT_RELEASED` | Exceptional condition requiring handling; do not skip approval |
| `APPROVED` | `CAPTURE_CONFIRMED` | `RELEASED` | Release already granted; do not create a duplicate release |
| `APPROVED` | `CAPTURE_CONFIRMED` | `SHIPPED` | Do not repeat fulfillment release for the same run |
| `APPROVED` | `CAPTURE_CONFIRMED` | `CANCELLED` | Do not ship; captured funds may require separate handling |

Do not use comparisons like "state greater than or equal to PAID" based on enum order to infer release authority. Business relationships are not necessarily a monotonically increasing axis.

### 6.3. When to Use State, Field, or Reason?

| Information | Potentially Suitable Representation |
|---|---|
| Stage determining next actions and handling responsibility | State |
| Amount, deadline, quantity, actor, or version | Field/fact |
| Rejection reason or detailed error | Reason code accompanying a state |
| Condition computed from current data | Derived property or guard |
| Concise text for UI | Label/projection |

There is no need to create a separate enum state for every monetary amount. Conversely, if "awaiting manual review" has an assignee, SLA, and distinct entry/exit steps, it may need an explicit state instead of an overlooked flag.

### 6.4. Multiple Booleans for the Same Dimension Can Conflict

Within a single review round that has one aggregate outcome, independent flags:

```text
isDraft = false
isApprovalPending = true
isApproved = true
isRejected = false
```

leave unclear whether the order is still pending or already approved. Using one enum for the review round outcome avoids representing mutually exclusive values simultaneously.

This does not mean every boolean is wrong. Independent facts or derived values can still be booleans; define clearly which object, dimension, and point in time they belong to.

## 7. Java Illustration: Typed Vocabulary

The following Java 17 example models the three defined dimensions. The method inside checks only the minimal state prerequisites; it does not grant authority or execute shipment by itself.

```java
import java.util.Objects;

public final class OrderStateVocabulary {
    private OrderStateVocabulary() {
    }

    public enum ApprovalState {
        DRAFT,
        PENDING_REVIEW,
        APPROVED,
        REJECTED
    }

    public enum PaymentState {
        NOT_STARTED,
        IN_PROGRESS,
        CAPTURE_CONFIRMED,
        FAILED_CONFIRMED,
        OUTCOME_UNKNOWN
    }

    public enum FulfillmentState {
        NOT_RELEASED,
        RELEASED,
        SHIPPED,
        CANCELLED
    }

    public record Lifecycle(
            ApprovalState approval,
            PaymentState payment,
            FulfillmentState fulfillment) {

        public Lifecycle {
            Objects.requireNonNull(approval, "approval");
            Objects.requireNonNull(payment, "payment");
            Objects.requireNonNull(fulfillment, "fulfillment");
        }

        public boolean hasReleaseStatePrerequisites() {
            return approval == ApprovalState.APPROVED
                    && payment == PaymentState.CAPTURE_CONFIRMED
                    && fulfillment == FulfillmentState.NOT_RELEASED;
        }
    }
}
```

A typed vocabulary prevents accidentally comparing an approval state with a payment state. It does not prove that input data came from a trusted source.

Before granting release authorization, the use case must still verify:

- The caller has permission to act on the specific object and tenant.
- The approval decision remains bound to the content being executed.
- Capture evidence matches the amount, currency, and transaction.
- Inventory or allocation eligibility remains valid.
- No release authorization already exists for the same business operation.
- Conditions remain protected up to the point of write under concurrency.

The example does not reject every unusual combination in the constructor. An external event may produce the truth "funds were captured while the order was cancelled"; the system needs to record and resolve that situation rather than being unable to represent it.

## 8. Distinguishing In-Progress, Failed, Unknown, and Expired

### 8.1. IN_PROGRESS Must Define What It Is Waiting On

An in-progress state needs to clarify:

- Which operation or job was accepted.
- Which component holds responsibility.
- Which evidence will allow the next transition.
- How lookup, reconciliation, or escalation works upon timeout.

Do not let `IN_PROGRESS` become a catch-all label for every unknown case. When conditions indicate the outcome can no longer be determined via the normal flow, the vocabulary should represent that condition and the clarification process.

### 8.2. Timeout Does Not Automatically Mean FAILED_CONFIRMED

```text
Application sends command.
Provider executes it.
Response is lost.
```

The application has neither proof of success nor proof of non-execution. Assigning `FAILED_CONFIRMED` and creating a new operation can cause double charging.

`OUTCOME_UNKNOWN` describes the system's state of knowledge. It does not say money is in some special physical state; references and clarification obligations must be retained.

Similarly, "not found" in an eventually consistent or delayed source is not always enough for a final conclusion. Entry conditions for `FAILED_CONFIRMED` must rest on the contract and accepted evidence.

### 8.3. EXPIRED Must Name Its Object and Consequence

A session, quote, challenge, or reservation can expire. They do not necessarily expire together or have the same effect:

| Expired Object | Potential Consequence | What Does Not Happen Automatically |
|---|---|---|
| Session | Credential can no longer be used with old privileges | Does not automatically refund payment or release inventory |
| Quote | Prior price validity is no longer accepted | Does not automatically alter content already confirmed by customer |
| Challenge | New confirmations under that challenge are rejected | Does not erase evidence of an already completed transaction |
| Reservation | Cannot be confirmed under the old deadline; release according to policy | Inventory counters do not self-sync merely because time elapsed |

The system must check expiration against a trusted time source at the decision point. If both a state and a deadline are stored, define how to handle cases where the field is still `ACTIVE` after the deadline has passed.

### 8.4. Ending One Dimension Does Not End All Obligations

`REJECTED` may end one review round. `SHIPPED` may end warehouse dispatch, while delivery or returns remain. `CANCELLED` in fulfillment may still leave captured funds needing resolution.

Therefore, specify which **object and lifecycle** a state is terminal for. Do not use a generic "closed" label to stop all handling of related events.

## 9. Vocabulary Is the Foundation for State Transitions

### 9.1. A State Name Alone Does Not Describe an Arrow

A simple approval dimension might be:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_REVIEW: SubmitForReview
    PENDING_REVIEW --> APPROVED: ApproveOrder
    PENDING_REVIEW --> REJECTED: RejectOrder
```

Each arrow still needs guards. For example, `ApproveOrder` must check the approver's permissions, enforce no self-approval per policy, verify content completeness, and ensure the version still matches.

If editing after rejection or after approval is allowed, add explicit flows for a new review round and the validity of old decisions. Never assume adding a transition back to `DRAFT` from anywhere is safe.

OWASP emphasizes server-side control over steps and approved data. See [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html#25-application-should-control-which-transaction-state-transitions-are-allowed).

### 9.2. Permissions and State Are Separate Conditions

| Object Permission | State Condition | Preliminary Decision |
|---|---|---|
| Missing | Met | Must still reject unauthorized action |
| Present | Not met | Do not execute via normal flow |
| Missing | Not met | Do not execute |
| Present | Met | Must still check remaining guards and invariants |

An employee with an approver role must not approve orders outside their scope. An order owner with edit rights must not freely modify content already tied to an executing transaction.

### 9.3. Avoid APIs That Accept a Target State and Assign It Directly

Example input:

```http
PATCH /orders/order-73/status
Content-Type: application/json

{
  "status": "SHIPPED"
}
```

The string `SHIPPED` may be a valid enum value. However, code validity does not prove release authority, payment capture, or physical handover.

An intent-driven contract such as `ReleaseForShipment` expresses intent much more clearly. The backend selects the transition based on current state and facts while preserving evidence.

If a migration or exception tool is needed, it is a separate path with its own authorization and rules. Do not turn it into an arbitrary status-patching endpoint that other APIs trust.

## 10. State Must Be Bound to Facts and the Point of Write

### 10.1. State Codes Are Summaries, Not Replacements for Evidence

`APPROVED` must link to the decision and content. `CAPTURE_CONFIRMED` must link to the transaction, amount, currency, and confirmation source. `SHIPPED` must link to the fulfillment run and corresponding proof.

If only an enum exists without knowing what authorized the transition into it, downstream services may trust an unprotected assertion.

Never accept `approved=true`, `paid=true`, or equivalent client-supplied state as authoritative fact. OWASP covers enforcing server-side workflows and validating every transition in [Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html#enforce-workflows-as-explicit-state-machines).

### 10.2. Distinguish Types of Versions

| Version | Purpose |
|---|---|
| Content version | Identifies which items, prices, quantities, or data were approved |
| Update/aggregate version | Detects concurrent writes under the chosen concurrency mechanism |
| Schema version | Defines how to interpret a contract or payload |
| Policy version | Identifies which rules were used to make a decision |

Do not overload a single value for all these meanings simply because they are all numbers. For example, incrementing a technical version due to receiving an event does not necessarily change content requiring customer or manager approval.

### 10.3. Snapshot Checks Do Not Protect the Point of Write

One user may read an order as `PENDING_REVIEW`, while another rejects it just before the approval command is written. Ignoring the current condition or version lets the stale command overwrite the newer decision.

Transactions, locks, or conditional updates must protect the relevant state and facts at the point of mutation. On conflict, reload and re-evaluate against policy rather than blindly swapping the version and reapplying the stale decision.

Idempotency must also use the right business identity. A repeated request after the object has already transitioned may return the prior outcome or be rejected per contract, but must never execute side effects a second time.

## 11. Represent Exceptions Without Falsifying Reality

### 11.1. Combinations Not Produced by the Happy Path Can Still Occur

Suppose the system cancelled fulfillment, then received authoritative evidence that payment capture actually completed.

Do not:

- Reset `fulfillmentState` back to open and ship goods just to make the combination look "clean".
- Ignore the captured payment because the order is cancelled.
- Mark payment as failed to match the cancellation decision.
- Collapse everything into a generic `ERROR` code and lose the payment reference.

It may be necessary to hold concurrently:

```text
fulfillmentState = CANCELLED
paymentState = CAPTURE_CONFIRMED
resolution = requires exception handling per policy
```

Any `resolution` vocabulary introduced into the model must be explicitly defined. It does not replace the payment and fulfillment facts.

Distinguish **preventing a command from producing an invalid outcome** from **recording evidence of a condition that already occurred externally**. The latter requires recording the truth, blocking disallowed next steps, and executing appropriate reconciliation or compensation.

### 11.2. Identify Exactly Which Object Holds the State

If multiple payment attempts are allowed, one failed attempt does not prove the order is unpaid: another attempt may have succeeded.

If multiple shipments exist, one delivered shipment does not prove the whole order is complete. If multiple approvers exist, one approval does not mean the aggregate outcome satisfies policy.

When extending the example, define whether states belong to:

- A single attempt or the entire payment operation.
- A single fulfillment run or the entire order.
- An individual decision or the review round outcome.
- A single refund or the transaction's total refunded amount.

Only then write aggregation rules. Never use the same field to silently shift from "partial" to "total" semantics.

### 11.3. External State Sources Must Be Mapped

| Received Information | Interpretation to Verify |
|---|---|
| Request accepted | May only suffice for `IN_PROGRESS` |
| Card limit held (auth hold) | Not automatically `CAPTURE_CONFIRMED`; may need distinct state/facts |
| Capture confirmation | Transition only when transaction, amount, currency, and accepted source match |
| Timeout after possible send | May require `OUTCOME_UNKNOWN`, not automatic failure |
| Provider "failed" code | Must know which stage failed and whether it is a final conclusion |
| Unknown new code | Insufficient basis for sensitive outcomes; requires controlled data and operational handling |

A valid webhook signature proves origin per the verification model; it does not prove that the external `status` value has the same semantics as an internal enum.

For unknown codes, it may be necessary to reject mapping, preserve raw evidence, route to quarantine/clarification, and alert. Never auto-map to a success state. ACK, retry, or retention behavior must be designed to avoid losing data or creating infinite error loops.

### 11.4. Stale Events Must Not Overwrite Newer State

After `CAPTURE_CONFIRMED`, a delayed "in progress" event must not arbitrarily revert the operation to `IN_PROGRESS`.

Use event IDs, operation IDs, versions, or contract transition rules. Timestamps from multiple sources do not establish reliable business ordering for a "latest timestamp wins" rule.

Repeating a valid event must also not trigger extra releases, balance credits, or outbound commands. State semantics must pair with deduplication conditions on the target object.

## 12. Stored Codes and Contracts Must Be Stable

### 12.1. Avoid Using Ordinals for Long-Term Meaning

In Java, `ordinal()` is the position of a constant in the enum declaration. Adding or reordering constants causes the same integer to point to a different meaning if that position is used as a persistence contract.

The [Java SE 17: Enum](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Enum.html) documentation describes `ordinal()`, `name()`, and `valueOf()`. Given ordinal's positional nature, choose explicit codes or a managed contract if persisted data must retain meaning across versions.

If constant names are used as codes, treat renaming a constant as a breaking contract change. `toString()` can serve display purposes; do not assume it is a stable protocol if it might change.

### 12.2. Explicit Code Mapping

The illustrative method below could live in the `OrderStateVocabulary` class shown earlier. It accepts contract codes for the approval dimension and rejects unknown values:

```java
public static ApprovalState approvalFromCode(String code) {
    if (code == null) {
        throw new IllegalArgumentException(
                "Missing approval state code");
    }

    return switch (code) {
        case "approval.draft" -> ApprovalState.DRAFT;
        case "approval.pending_review" ->
                ApprovalState.PENDING_REVIEW;
        case "approval.approved" -> ApprovalState.APPROVED;
        case "approval.rejected" -> ApprovalState.REJECTED;
        default -> throw new IllegalArgumentException(
                "Unsupported approval state code");
    };
}
```

This method is not an endpoint allowing clients to assign states. Parsing a string into an enum is merely a data interpretation step; the use case still checks who may request changes and which transitions are valid.

Avoid fallbacks such as:

```text
Unparseable → APPROVED
Missing field → CAPTURE_CONFIRMED
Unknown code → highest state
```

Also avoid automatically mapping parse errors to an initial state and letting the workflow restart. "Cannot understand legacy data" is not the same as "newly created valid object."

### 12.3. Separate Schema, Display Labels, and State Machine

A response might be structured like:

```json
{
  "schemaVersion": "order-view/v1",
  "orderId": "order-73",
  "contentVersion": 7,
  "rowVersion": 12,
  "approvalState": "approval.approved",
  "paymentState": "payment.capture_confirmed",
  "fulfillmentState": "fulfillment.not_released",
  "display": {
    "labelVi": "Đã xác nhận thanh toán, chờ xử lý xuất hàng"
  }
}
```

This is a response data example, not an authorization request. The `display` label is generated from states and display policy; business consumers should never parse localized UI strings to decide whether to ship goods.

If a read model updates asynchronously, define whether it is for display only or authoritative for any decision. A stale projection must not replace the write source when contending for resources.

Database constraints limiting allowed code sets can block domain-invalid values. They do not automatically enforce every transition, caller permission, or financial proof.

## 13. Maintaining and Evolving Vocabulary Safely

### 13.1. Align Meaning with Domain Experts

A vocabulary clarification session can follow these steps:

1. Pick one object and one consequential decision.
2. Collect the terms currently used across UI, API, operations, and business teams.
3. Document the meaning, evidence, and disallowed inferences for each term.
4. Separate conflated dimensions.
5. Walk through valid, invalid, and exceptional flows to test understanding.
6. Choose stable codes, authoritative ownership, and mapping rules.
7. Link the vocabulary to guards, facts, and verification scenarios.

Across different contexts, the same word may carry different meanings. Across boundaries, use explicit contracts and mappings rather than forcing every system to share one global enum containing every nuance.

### 13.2. Changing Meaning Is a Contract Change

If `SUCCESS` previously meant only that a request was sent, never convert all historical records to `CAPTURE_CONFIRMED` with a simple string-replacement migration.

Determine whether enough historical facts exist to verify capture. If lacking, preserve provenance and route records into an appropriate classification/clarification process. An unknown value must never be promoted into authority or proof of success.

If a state for handling historical data such as "pending classification" is needed, define it explicitly and specify allowed actions. That differs from silent fallbacks when a parser fails.

### 13.3. Consider Every Reader and Writer

When adding a new state, review:

- Which service produces the code and which services interpret it.
- Whether legacy APIs, legacy consumers, and operational tools can handle it.
- Whether any default branch accidentally permits an action.
- Whether reports, caches, and UI labels might mislead users.
- What evidence existing data conversions rely on.
- How new messages are handled during rolling deployments with multiple active versions.
- Whether the system can still interpret newly created data if rolled back.

Never simply edit an enum and assume every party shares the new understanding. Compatibility rollouts, producer gating, and recovery procedures may be required before enabling new behavior.

### 13.4. States Need Traceable Context in Audit

A transition record should be able to link the object, before/after states, executing actor, command/event, version, and reason code when needed.

`REJECTED` can carry a reason code without creating a new state for every explanatory sentence. Free-text reasons must be handled and bounded as untrusted data.

Audit helps explain what happened; it does not retroactively legitimize an unauthorized transition. Sensitive facts or credentials must not be logged merely to make audit trails more complete.

## 14. Testing Vocabulary Semantics

The scenarios below are verification suggestions, not test results run against a specific project.

| Scenario | Expected Business Behavior |
|---|---|
| Newly created valid order | Has clear initial state in each dimension |
| Client sends `APPROVED` while pending review | Does not turn client input into an approval decision |
| Unauthorized user invokes valid-state command | Still blocked |
| UI flag says approvable, but snapshot changed | Backend re-evaluates at decision point |
| State is `APPROVED`, but content changed | Does not reuse old decision when policy requires re-approval |
| API only accepts payment request | Does not transition to `CAPTURE_CONFIRMED` |
| Timeout after command may have been sent | Does not automatically conclude `FAILED_CONFIRMED` |
| Valid-source confirmation with wrong amount/currency | Not accepted as full capture evidence for the order |
| Already released, duplicate command/event arrives | Does not grant extra release or deduct stock again |
| Cancelled order receives late capture confirmation | Records truth without auto-shipping; routes to exception handling |
| Stale `IN_PROGRESS` event arrives after capture | Does not overwrite confirmed state illegally |
| Session or reservation passes deadline | Enforces validity conditions, not just stale stored field |
| Unknown or missing code received | Never falls back to success or auto-restarts workflow |
| Enum constant order changes | Contract-coded stored data retains meaning |
| Legacy data has `SUCCESS` without proof | Does not guess payment capture succeeded |
| UI localized label changes | Does not alter code meaning or policy |
| Extended to multiple payment attempts | Failure of one attempt does not erase success of another |
| Admin status-adjustment API | Still enforces permissions, exception rules, and evidence |

Unit tests suit policy definitions and mappings; integration tests cover data sources and conditional updates; end-to-end/flow tests cover external events, retries, and concurrency.

The decisive check is the business outcome: money, goods, permissions, state, and evidence must preserve exact meaning across action sequences. Simply checking that a string belongs to a list is not enough.

## 15. Template for Documenting a State Entry

The following template can be used in project documentation:

```text
Name/code:
- Stable code and display label.

Object and dimension:
- Which record, operation, or lifecycle does this state belong to?

Definition:
- What holds true when the system publishes this state?

Evidence:
- Which facts, decisions, and sources substantiate it?

Do not infer:
- Which related outcomes does this state NOT prove?

Entry/exit:
- Which commands/events and guards apply?

Data:
- Which fields may be edited, and which must remain frozen or re-approved?

Time:
- Are there deadlines, expiration conditions, or clarification flows?

Finality/exceptions:
- Which dimension ends, and what obligations remain?
- How are anomalous truths represented?

Contract:
- Who reads/writes, which version, and how are unknown codes and migrations handled?

Verification:
- Which scenarios distinguish the right meaning from misinterpretations?
```

For sensitive actions, a vocabulary is only complete when all parties can explain why the state was published and what next steps it permits evaluating. Execution authority must still be decided alongside facts, context, and consistency mechanisms.

## 16. References

- [Martin Fowler: Ubiquitous Language](https://martinfowler.com/bliki/UbiquitousLanguage.html) — shared language and domain model rigor.
- [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html) — server-side workflows, state checks, and concurrency.
- [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) — transaction ordering and protecting approved content.
- [W3C SCXML](https://www.w3.org/TR/scxml/) — modeling states, transitions, conditions, and parallel state regions.
- [Java SE 17: Enum](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Enum.html) — enum constant names and ordinals in Java.

The state sets, Java classes, and order policies in this lesson are illustrative. When applying them, define the vocabulary according to business rules, integration contracts, and the evidence your system actually holds.
