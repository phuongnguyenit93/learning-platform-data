# What is business logic security?

## 1. Lesson objectives

Business logic security is protecting the meaning and rules of a business workflow against misuse. The system must uphold the conditions that the business requires, even when a user has a valid account but modifies data, calls APIs out of order, repeats operations, or sends multiple concurrent requests.

After this lesson, you can:

- Explain why a request that is valid in terms of HTTP, JSON, and authentication can still produce an invalid transaction.
- Translate a business description into testable rules, including preconditions, postconditions, and invariants.
- Identify the relationships among object-level permissions, workflow state, transactions, and idempotency.
- Propose ways to verify business outcomes when faced with step skipping, price tampering, privilege escalation, or duplicate submissions.

This lesson belongs to the **Business Logic Foundations** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. The focus is on how to reason about and design guardrails for business rules; the code snippets only illustrate a portion of that mechanism.

## 2. From working functionality to a secure workflow

### 2.1. Business logic decides what is allowed to happen

In an enterprise purchasing application, business logic may stipulate:

- Employees may create purchase orders for their own organization.
- The order creator may not self-approve that order.
- Approvers must have permissions appropriate for the organization and order value.
- An order may only be paid after it has been approved.
- The payment amount must match the approved content.
- A single successful payment must not trigger two fulfillments/shipments.

These rules express the meaning of data and the relationships across multiple operations. They go beyond whether a field has the right numeric type or whether an endpoint requires login.

### 2.2. Vulnerabilities appear when the system allows outcomes that violate rules

Suppose the UI follows the sequence:

```text
Create order → Submit for approval → Approve → Pay → Fulfill
```

The UI only shows the "Pay" button after the order is approved. However, the payment API only checks that the caller is logged in and that the order exists. If the order creator calls the API directly while the order is still in draft state and the system still captures payment or allows fulfillment, the approval rule has been bypassed.

The weakness lies in business rule enforcement: the backend implicitly trusted that users would follow the UI. Hiding a button does not establish a mandatory condition where the transaction is processed.

OWASP describes business logic vulnerabilities in terms of legitimate features or processing flows being used to cause unintended consequences. Recognizing the issue usually requires understanding the business process and goals. See [OWASP: Business logic vulnerability](https://community.owasp.org/vulnerabilities/Business_logic_vulnerability).

### 2.3. A request can be right at multiple layers yet wrong in business terms

| Check layer | What has been confirmed | What still needs checking |
|---|---|---|
| Syntax | Body is valid JSON, `quantity` is an integer | Is the quantity within purchase limits? |
| Authentication | Token belongs to a logged-in user | Which orders is that user allowed to act on? |
| Functional permission | Caller has the `ORDER_APPROVE` permission | Are they allowed to approve this specific order, in this organization, for this amount? |
| State check | Order is `SUBMITTED` | Did the content change after the check? |
| Resource check | One read shows one item remaining in stock | Is another request concurrently buying that same item? |
| Technical outcome | API returns a success status code | Did duplicate charges, refunds, or shipments occur? |

These layers complement one another. An object-level permission policy can simultaneously be part of access control and a guardrail for the business workflow.

Not every security flaw should be lumped into business logic flaws. For example, an unsafe SQL query still needs to be identified and fixed as SQL injection. When analyzing a finding, record the violated rule, the technical root cause, and the business impact clearly.

## 3. Threat model: callers can actively alter how they use the system

When designing a feature, assume a caller can:

- Send HTTP requests without using the official UI.
- Modify or omit fields in the payload, including hidden form fields.
- Swap `orderId`, `tenantId`, `ownerId`, price, quantity, or proposed state.
- Call a step multiple times, skip an earlier step, or revert to a completed step.
- Send two requests simultaneously, using multiple devices or multiple connections.
- Retry after a timeout even though the previous call may already have succeeded.

Retries can also come from normal users, network libraries, queues, or payment providers. A secure design must preserve the rules under both accidental errors and intentional abuse.

### Trust boundaries

A **trust boundary** is where data crosses from a source with one trust level to a component responsible for validating it. For example:

```mermaid
flowchart LR
    A["Browser or mobile app"] --> B["API: authentication and input validation"]
    B --> C["Use case: permissions, state, and business rules"]
    C --> D[("Database: store state and constraints")]
    C --> E["Payment provider"]
    E --> F["Webhook: verification and reconciliation"]
    F --> C
```

The components in the diagram can live inside the same application; this is a separation of responsibilities, not a requirement to split into microservices.

The client is allowed to state **intent**, such as which product to buy or how much refund to request. The backend must verify that intent and determine authoritative facts: the order owner, applicable price schedule, currently effective permissions, and remaining refundable amount.

A value retrieved from the database might also have originally been entered by a user. You need to know the origin, meaning, and modification permissions of data, rather than treating all data stored in the system as equally trustworthy.

For webhooks, verifying the sender is a separate step. A message with a valid signature must still be reconciled against the right recipient account, order, amount, currency, and event type accepted by the system.

## 4. Writing rules clearly enough to protect

### 4.1. Four questions for an operation

Before implementing a use case, answer:

1. **Who** is allowed to execute it and **on which object**?
2. What **state** must the object be in, and under what conditions?
3. **Which data** is the operation allowed to change?
4. After processing or repeated processing, **what must remain true**?

For example, the sentence "a manager may approve orders" lacks critical information. A clearer specification is:

> A user with an effective approval permission in the order's organization, who is not the order creator, may approve a pending-approval order within their limit. The approval decision must be bound to the specific content of the order.

From this specification, the development team can identify the data to read, rejection conditions, and how to test the outcome.

### 4.2. Preconditions, postconditions, and invariants

| Concept | Meaning | Example |
|---|---|---|
| Precondition | Must be true for the operation to be allowed to start | Order is pending approval; caller has permission to approve this order |
| Postcondition | Must be true when the operation completes successfully | Approver, approval timestamp, and evidence of approved content are recorded |
| Business invariant | Condition that must hold within a defined scope | Total successfully refunded amount plus reserved refund amount does not exceed captured amount |

Scope matters greatly. "A cancelled order cannot be fulfilled" is a rule about order state. "Each customer may receive only one promotion" requires defining customer by account, contract, verified identity, or another criterion.

If you only check by `userId` when the policy intends to limit per real person, creating multiple accounts can defeat the policy. Before writing code, the business must decide the identification criterion and how to handle cases with insufficient evidence.

### 4.3. Examples of testable rules

In the illustrative purchasing model of this lesson:

- **INV-01 — Tenant isolation:** users of organization A must not read or modify orders of organization B without explicit delegation.
- **INV-02 — Separation of duties:** the order creator must not self-approve.
- **INV-03 — Approval validity:** key data of the payment transaction must match a still-valid approval's content.
- **INV-04 — Payment confirmation:** only record `PAID` when there is verified and properly reconciled payment evidence.
- **INV-05 — Duplicate execution prevention:** reprocessing the same business operation must not generate additional charges or extra shipments outside policy.

The INV codes are just a reference convention in this lesson. Project teams can link each rule to its corresponding design, enforcement point, and test cases.

## 5. Running example: a purchase order requiring approval

### 5.1. Business assumptions

To keep examples unambiguous, the illustrative system uses these policies:

- Each order belongs to one organization; the order creator must have purchasing permission in that organization.
- Orders use VND, have no fractional minor units, and have a total amount greater than 0.
- Each order is paid in full once; this model does not yet support installments or partial/multiple captures.
- The order creator may not self-approve.
- The illustrative approver group has a maximum limit of 50,000,000 VND.
- Prices, taxes, fees, and eligible discounts are computed by the backend according to system policy.
- Each approval is bound to one version of the order content.

These are choices for the example. A system with free orders, multi-level approval, or partial payments requires different rules.

### 5.2. Data with valid types but no authority

Suppose the backend-computed total is 12,000,000 VND. The client sends:

```http
POST /orders/ord-123/pay
Content-Type: application/json

{
  "amountVnd": 1,
  "approved": true,
  "ownerId": "another-user"
}
```

The number `1` is a positive integer. `true` is a valid boolean. Data type checks can all pass.

However, the client has no authority to decide the total amount to charge, self-certify that approval occurred, or change ownership via a payment request. If the backend uses those fields as the basis for execution, the flaw lies in granting authority over business data to an untrusted source.

A more appropriate API contract might be:

```http
POST /orders/ord-123/pay
Content-Type: application/json
Idempotency-Key: pay-operation-7f31

{
  "paymentMethodId": "pm-456"
}
```

The backend must still verify whether the caller is allowed to use that payment method. Removing the price field from the API reduces the error surface, but it does not by itself solve order-level permissions, state checks, approved amount verification, or duplicate-processing protection.

If the client needs to send an expected price to detect changes, treat it as data for **comparison**, not as an authoritative price. When prices differ, the system asks for reconfirmation according to published policy.

### 5.3. State machine representing valid ordering

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit for approval
    SUBMITTED --> APPROVED: Authorized approver approves
    SUBMITTED --> REJECTED: Reject
    APPROVED --> PAYMENT_PENDING: Start valid payment
    PAYMENT_PENDING --> PAID: Verify payment captured
    PAID --> FULFILLED: Fulfill once per policy
```

The diagram shows only the main flow and rejection branch. Cancellation, expiration, payment failure, and refund branches need to be modeled further in a real application, including handling late-arriving events.

Each arrow needs a **guard**. Simply knowing the name of the next state does not grant permission to transition to it.

For example, before moving from `APPROVED` to `PAYMENT_PENDING`, the system must verify that the caller is permitted to pay this order, the approval is still valid, and no other payment operation currently holds execution rights.

### 5.4. Approval must be bound to content

An `approved = true` flag does not answer the question: **who approved what content?**

Suppose a manager approves an order for 12,000,000 VND. Afterward, the order creator changes the product, increases the quantity, or switches the beneficiary while the approval flag remains set. The system could execute a different transaction from the one that was approved.

Depending on policy, the system can lock key fields after approval, or allow edits while invalidating the approval and returning the order to the approval workflow. A content version or fingerprint of key fields should be recorded; this content version must be distinguished from the technical row version used to detect concurrent updates.

Principles for controlling transaction sequencing and protecting approved data are covered in the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 6. Mechanisms that work together to protect a rule

### 6.1. Validating values according to business meaning

Input validation must cover value domains and cross-field relationships:

- Quantity is a positive integer and does not exceed product or customer limits.
- Total discount complies with promotion-stacking rules.
- End date is consistent with start date.
- Refund amount does not exceed the remaining refundable amount.
- Shipping method is applicable to the selected address and items.

For money in Java, you can use integers in an agreed smallest currency unit or `BigDecimal` with explicit rounding rules. Monetary data must be paired with currency. You also need to reject overly large values and handle overflow during multiplication and addition; changing data types alone does not protect calculation formulas.

The backend may use the current price list or a previously issued quote, depending on policy. If an old quote is accepted, you must verify that the quote was validly issued, has not expired, and matches the customer, products, quantities, and has not been voided. Not every payment must use the latest catalog price, but there must be an authoritative price source.

### 6.2. Object- and context-level permissions

Functional permissions are only part of the decision:

```text
Allow =
    valid user identity or service identity
    AND has permission to perform the action
    AND within the granted organization/object scope
    AND satisfies state and policy conditions
```

Someone with `ORDER_APPROVE` is not implicitly allowed to approve every order in the database. You must check the relationship to the order, organization, approval limit, and the no-self-approval rule.

The backend obtains identity from a verified authentication mechanism, then looks up or verifies the granted scope. A `tenantId` in the URL or header may be a client-proposed selection; that value itself does not prove membership.

Unpredictable UUIDs reduce enumeration risk, but do not replace permission checks. Other entry points such as background jobs, internal APIs, and admin tools also need policies appropriate to their identity and purpose.

### 6.3. State machines protect sequencing

A state machine defines the current state, allowed transitions, and conditions for each transition.

For example:

| Operation | Required state | Additional conditions |
|---|---|---|
| Submit for approval | `DRAFT` | Content complete, caller permitted to edit order |
| Approve | `SUBMITTED` | Authorized user, no self-approval, within limit |
| Start payment | `APPROVED` | Approval matches content, no payment currently in progress |
| Record paid | `PAYMENT_PENDING` | Valid payment capture evidence matching business operation |
| Fulfill | `PAID` | Not yet fulfilled under the corresponding business identifier |

How repeated requests are answered can vary: reject the transition, return the current state, or return the stored result. What is mandatory is not re-executing side effects that violate the rules.

### 6.4. Transactions and concurrency control protect execution time

Suppose inventory has only one item left:

```text
Request A: read inventory = 1 → condition satisfied
Request B: read inventory = 1 → condition satisfied
Request A: create purchase order
Request B: create purchase order
```

Each individual check was true at read time. The combined outcome can be two purchase commitments for a single item.

This is the gap between **time of check** and **time of use**. You must choose an appropriate mechanism so resource contention or state transitions yield a consistent decision: conditional update statements, row locks, optimistic locking, unique constraints, or an appropriate isolation level.

A transaction does not automatically eliminate all race conditions at every isolation level. Locking a single order row also does not automatically protect an aggregate limit across multiple orders. The concurrency mechanism must cover the exact dataset and scope of the invariant.

### 6.5. Idempotency protects against retries and replays

In the context of business APIs, idempotency is a design where retrying the same logical operation creates no additional side effects beyond the already-accepted outcome.

For example: a user clicks pay, the backend processes it, but the response is lost. When the client resends, the system must recognize it as a retry of the earlier operation.

A design must define:

- Key scope, such as organization, caller, operation type, and `Idempotency-Key`.
- How the key is bound to normalized business content; reusing the key with different content must be detected.
- How ownership of key processing is claimed atomically so two concurrent requests do not both execute.
- In-progress, completed, and failed states and how corresponding responses are returned.
- Key retention duration, supported retry window, and how unknown outcomes are resolved.
- Permission checks when retrieving stored results so data is not leaked.

An in-memory map within a single process is insufficient when there are multiple instances or restarts.

An idempotency key also does not stop a caller from generating a new key for the same target. If the business specifies only one successful full payment per order, the system must also enforce that rule by order or payment-obligation identifier and block competing payment attempts.

When calling external payment systems, a local database transaction cannot roll back money already captured externally. You must coordinate stable business identifiers, provider-supported deduplication, event handling, and reconciliation. If the outcome is still unknown after a timeout, do not immediately treat it as failed and create a new charge.

### 6.6. Observability helps detect threats to rules

Critical operations should leave an audit trail: acting identity, organization, target object, action, before/after state, outcome, and correlation ID.

Examples of signals worth investigating:

- Repeated attempts to approve orders outside authorized scope.
- Repeated content modifications after approval.
- The same idempotency key reused with different payloads.
- Payment events with mismatched amounts or orders.
- Discrepancies between captured funds at the provider and internal state.

Do not log tokens, payment secrets, or full sensitive payloads merely for investigation convenience. Audit data requires appropriate access controls, retention periods, and tamper resistance.

Logs and alerts support detection, investigation, and reconciliation; they do not replace blocking invalid operations before side effects occur.

## 7. Java illustration: checking approval conditions

The example below uses `record` and has no framework dependencies. `Actor` data must be constructed from backend-verified authentication and permission context; `OrderSnapshot` is loaded from the system's data source. The example assumes required fields have already been checked for non-null.

```java
import java.util.Set;
import java.util.UUID;

public final class OrderApprovalPolicy {
    private static final long APPROVAL_LIMIT_VND = 50_000_000L;

    public enum State {
        DRAFT, SUBMITTED, APPROVED, REJECTED,
        PAYMENT_PENDING, PAID, FULFILLED
    }

    public record Actor(
            UUID userId,
            UUID tenantId,
            Set<String> permissions) {

        public Actor {
            permissions = Set.copyOf(permissions);
        }
    }

    public record OrderSnapshot(
            UUID orderId,
            UUID tenantId,
            UUID creatorId,
            long totalVnd,
            State state,
            long rowVersion) {
    }

    public static void checkCanApprove(
            Actor actor,
            OrderSnapshot order) {

        if (!actor.tenantId().equals(order.tenantId())) {
            throw new SecurityException("OUTSIDE_TENANT");
        }

        if (!actor.permissions().contains("ORDER_APPROVE")) {
            throw new SecurityException("APPROVAL_NOT_ALLOWED");
        }

        if (actor.userId().equals(order.creatorId())) {
            throw new SecurityException("SELF_APPROVAL_NOT_ALLOWED");
        }

        if (order.state() != State.SUBMITTED) {
            throw new IllegalStateException("ORDER_NOT_SUBMITTED");
        }

        if (order.totalVnd() <= 0
                || order.totalVnd() > APPROVAL_LIMIT_VND) {
            throw new IllegalStateException("OUTSIDE_APPROVAL_LIMIT");
        }
    }
}
```

The check branches correspond to specific rules: tenant isolation, action permission, separation of duties, state, and limit. In the example, the actor's permission set must be effective within the selected organization; a real application may replace the fixed limit with a per-user or per-group policy.

This function checks a **snapshot**. It does not write to the database, does not create a transaction, and does not by itself prevent the order from changing after the check.

### Binding the decision to a conditional update

After loading the order and invoking the policy, one way to implement the write step is a conditional update. The SQL below illustrates named parameters at the data-access layer:

```sql
UPDATE purchase_order
SET status = 'APPROVED',
    approved_by = :actorId,
    approved_content_version = content_version,
    row_version = row_version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND creator_id <> :actorId
  AND status = 'SUBMITTED'
  AND total_vnd > 0
  AND total_vnd <= :approvalLimitVnd
  AND row_version = :expectedRowVersion;
```

Parameters must be bound, never concatenated as SQL strings. `:actorId`, tenant scope, and limit come from backend-verified data. `:expectedRowVersion` is the snapshot version that the policy just checked.

An approval transaction can execute in this sequence:

1. Load the order within the granted organization scope and evaluate the policy.
2. Execute the conditional update statement.
3. Require the updated row count to equal 1; if 0, do not treat it as approved.
4. Write the approval audit record in the same database transaction.
5. Commit before publishing the success result.

Version checking only works if every relevant write path increments `row_version`. When modifying products, quantities, or critical values, the system must also increment `content_version` and handle approval validity according to policy.

If a concurrent change occurs, reload and re-evaluate conditions rather than simply bumping the version and reusing the old decision. If business requirements demand that permission revocation take effect immediately even mid-flight, an additional consistency mechanism for permission data must be designed; the order's version alone does not guard against changes in permission policy.

This is one implementation slice showing the link between policy and persistence. It does not yet cover payment mechanisms, duplicate-submission protection, or the full state machine.

## 8. Analyzing an abuse chain

Suppose a development team receives the requirement "orders must be approved by a manager before payment." The initial implementation only hides the payment button when unapproved.

| Test behavior in a test environment | Exploited assumption | Outcome to protect |
|---|---|---|
| Call payment API while order is still `DRAFT` | Users always follow the UI | No payment operation created |
| Send `approved=true` in request body | Client can self-certify passing approval | Flag cannot grant approval validity |
| Swap `orderId` to another organization's order | Having an ID grants access | No read, edit, or payment on out-of-scope orders |
| Change items after manager approval | All versions of an order share one approval flag | New content must be reprocessed under approval policy |
| Send two payment requests simultaneously | Checking "unpaid" once is enough | Only one operation is permitted to initiate capture |
| Resend after response is lost | Not receiving a response means it wasn't executed | Retrieve or re-determine previous outcome, avoid charging again |

Looking at each API in isolation may miss the full problem. You need to trace operation sequences, shared data, and external side effects.

The last example also highlights the benefit for legitimate users: a dropped network connection must not turn into a double charge. Business logic security and system reliability intersect in preserving correct outcomes under retries, concurrency, and partial failures.

## 9. Testing rules instead of just checking status codes

### 9.1. Every rule needs both allowed and denied cases

For the no-self-approval rule, test that a valid manager can approve someone else's order, while the order creator is blocked even if they also hold approval permission.

For state rules, test that the valid flow works, while also testing step skipping, step reversal, and re-calling completed steps.

An initial test matrix for the illustrative system:

| Scenario | Business expectation |
|---|---|
| Approver in right tenant, right permission, not creator, pending order within limit | Order approved once; content and approver recorded |
| Order creator self-approves | No state change, no successful approval record |
| Approver from tenant A uses order ID from tenant B | No order data disclosed, no changes made |
| Order of exactly 50,000,000 VND and approver meets other conditions | Approved per stated limit |
| Order of 50,000,001 VND with same approver | Rejected per limit |
| Send `approved=true` or arbitrary price to payment API | No effect on authoritative data |
| Pay unapproved order | No payment operation accepted |
| Edit key content after approval | Old approval does not authorize executing new content |
| Two approval requests on same snapshot | Only one state transition succeeds; not two independent approvals |
| Two requests with same idempotency key and same payload | No extra side effects; response reflects same operation |
| Same key with different business payload | Conflict detected, second payload not executed as retry |
| Two different keys requesting full payment of same order | Order-level invariant still preserved |
| Webhook with valid signature but wrong amount or currency | Event not used to mark order paid |
| Redelivered fulfillment webhook or message | No extra shipment created against policy |

These expectations follow the lesson's assumptions. You cannot mechanically apply a "single payment" rule to a system that supports partial payments.

### 9.2. Observing state and side effects

An error response does not prove the system caused no side effects. Money may have been captured before the application hit an error writing the response.

When testing, inspect appropriate evidence:

- Object state and version in the database.
- Count of approval, payment, reservation, or refund records.
- Count of logical operations accepted by a simulated payment system.
- Emitted events and consumer processing results.
- Audit trail entries for accepts, rejections, and duplicate handling.

Distinguish **technical call count** from **business effect count**. A network call might be retried multiple times while the provider still records one charge thanks to the same idempotency identifier.

### 9.3. Concurrency testing must create real contention

Sending two requests sequentially usually fails to reproduce "both read stale state" bugs. Concurrency tests need to coordinate start points or use synchronization primitives in the test environment so operations genuinely overlap.

When testing conditional statements, locks, or isolation levels, use a database with behavior matching production. Mock repositories typically cannot simulate transaction contention.

Testing can be divided by responsibility:

- Unit tests for permission, state, and limit policies.
- Integration tests for database constraints, conditional updates, and concurrency handling.
- Flow tests with a mocked payment gateway or sandbox environment to observe retries, timeouts, and duplicate events.

Discovering scenarios requires business understanding, while identified rules can be automated into regression tests. The flow-analysis and misuse-scenario approach is presented in [OWASP WSTG v4.2: Introduction to Business Logic](https://github.com/OWASP/wstg/blob/v4.2/document/4-Web_Application_Security_Testing/10-Business_Logic_Testing/00-Introduction_to_Business_Logic.md).

## 10. Where to place guardrails in an application?

| Location | Appropriate role |
|---|---|
| UI | Guide users, reduce accidental errors, reflect state |
| Controller / API adapter | Validate input against contract, extract verified context, invoke use case |
| Application service / use case | Orchestrate permissions, load objects, transactions, idempotency, and side effects |
| Domain model / policy | Express invariants and state-transition conditions |
| Repository / database | Conditional updates, concurrency control, data constraints |
| Integration layer | Verify events, preserve business identifiers, coordinate retries and reconciliation |
| Monitoring / audit | Track decisions, detect anomalies, support investigations |

Layering may vary across Java projects. What must be preserved is that every path executing an operation goes through the appropriate guardrails, including legacy APIs, admin functions, and queue consumers.

Rules deciding whether an operation may proceed should not live only in the UI. Database constraints should also be used where they can express the rule, though databases usually lack full caller context or approval policies.

OWASP summarizes defensive approaches such as server-side re-determination of critical data, workflow control, concurrency, and permissions in the [Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html). Applying it to a project must start from specific rules and side effects.

## 11. Assumptions that easily lead to missing guardrails

| Assumption | What needs correction |
|---|---|
| "Logged in means allowed to act on any ID." | Identity authentication does not establish object-level permission |
| "Hiding buttons and disabling form fields is enough." | Backend must enforce conditions independently of the UI |
| "Payload matches schema so the data is trustworthy." | Still must verify authority, value domains, and business relationships |
| "Having a transaction annotation makes races impossible." | Needs concurrency mechanisms and isolation levels matched to the invariant |
| "Using `synchronized` stops duplicate payments." | Locks in one JVM do not coordinate other instances or external systems |
| "Having an idempotency key prevents caller abuse." | Still need permissions, state checks, new-key handling, and business-object limits |
| "A webhook with a valid signature guarantees the order is paid in full." | Must reconcile event type, order, recipient, amount, and currency |
| "Adding rate limits protects all rules." | Rate limits throttle speed; a single request can still bypass approval |
| "Scanners didn't report anything so the workflow is safe." | Tools lack business context unless tests are built from business rules |

A logic flaw also does not always start from an invalid payload. A sequence of valid operations—such as claiming a reward then cancelling the underlying transaction—can create unintended benefits if the system does not handle the relationship between the two actions.

## 12. How to start when designing a new feature

Pick a flow with clear effects, such as order approval or refund, and write a brief specification covering:

1. **Asset to protect:** money, inventory, access rights, quotas, or resources.
2. **Actors and scope:** who is permitted to act, on which objects and organizations.
3. **State and authoritative data:** where data comes from and when it remains valid.
4. **Rules and atomic boundaries:** what conditions must hold under concurrent requests.
5. **Duplicate handling and failures:** what retries mean, which business identifier stays stable, how outcomes are determined after timeouts.
6. **Verification evidence:** states, records, and side effects proving the rule is upheld.

Example condensed specification for approval:

```text
Asset: decision authorizing purchases against organization budget.

Allowed:
- Approver in the right organization, with permission and within limit.
- Approver is different from creator.
- Order is SUBMITTED.

Outcome:
- Record approver and approved content version.
- Only one transition wins under contention.

When rejected:
- Do not update to APPROVED.
- Do not emit approval-succeeded event.

When retried:
- Do not create a second successful approval decision.
- Return response per the API's idempotency contract.
```

From this specification, decide how to organize Java services, policies, transactions, and persistence. Frameworks help implement mechanisms; developers and business owners still have to determine which rules require protection.

## 13. Glossary and further reading

| Term | Meaning in this lesson |
|---|---|
| Business logic | Rules determining the meaning and execution of business operations |
| Business logic security | Protecting those rules against misuse or abuse |
| Business invariant | Mandatory condition maintained within a defined business scope |
| Abuse case | Scenario intentionally using a feature to produce an outcome violating policy |
| Object-level authorization | Permission decision on a specific object |
| State machine | Model of states, transitions, and transition conditions |
| Race condition | Outcome depending on the interleaving of concurrent operations |
| Idempotency | Reapplying the same logical operation without multiplying side effects |
| Reconciliation | Comparing evidence across systems to detect and resolve discrepancies |

Key references:

- [OWASP: Business logic vulnerability](https://community.owasp.org/vulnerabilities/Business_logic_vulnerability) — concept and dependence on understanding the business.
- [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html) — groups of defensive mechanisms during implementation.
- [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) — controlling sequence and content of transactions requiring authorization.
- [OWASP WSTG v4.2: Introduction to Business Logic](https://github.com/OWASP/wstg/blob/v4.2/document/4-Web_Application_Security_Testing/10-Business_Logic_Testing/00-Introduction_to_Business_Logic.md) — testing mindset based on workflows and misuse behavior.

The purchase order, limits, API, and Java code in this lesson are an illustrative model. When applying them, replace assumptions with the confirmed policies of your specific system.
