# Parameter Tampering Test

A user interface may lock the price field, hide the approval button, and only display orders belonging to the current account. A sender can still craft requests directly, swap an ID in the path, or add fields that the UI never sends. If the server accepts those values as business truth, a syntactically valid request can become a way to purchase at the wrong price, self-escalate privileges, or bypass a mandatory step.

In the **Security Testing** chapter of the Business Logic Security module, a parameter tampering test verifies how the server handles caller-controlled parameters. The testing target is the trust boundary: **which values are merely caller intent, which values must be derived by the server, and which business conditions must be re-verified before taking effect?**

## 1. Objectives and Scope

After this lesson, you will be able to:

- Distinguish user-selectable parameters from authoritative server-side data.
- Build a parameter mutation matrix across price, quantity, identity, object, and state.
- Design control requests to distinguish whether a test hits the target branch versus a syntax error or expired session.
- Verify rejection for the right reason or safe handling according to the contract, instead of merely counting HTTP responses.
- Verify committed data, the outbox, and external effects after a tampered request.
- Combine testing with object-level authorization, state machine, transaction, and idempotency checks.
- Turn a parameter tampering bug into a reproducible regression test.

The examples use a simulated order placement API and isolated test fixtures. No injection vulnerability is required: `total = 1` can be completely valid JSON, yet it is not a total amount the caller is authorized to decide.

### 1.1. Not every parameter change is an attack

Changing the shipping address to another address within the caller's authorized scope, or increasing the quantity within permitted limits, can be a valid operation. The test must pinpoint which rule is threatened.

For example:

- Quantity is a valid input, but it must be positive, within limits, and repriced according to policy.
- `shippingAddressId` is chosen by the caller, but it must belong to the scope the caller is permitted to use.
- `unitPrice`, `approvedBy`, or `paymentStatus` are typically server-managed data in the example's order flow.
- `expectedVersion` is a concurrency condition, not proof of authorization to modify an object.

Without defining data ownership, tests easily degrade into "adding any extra field must fail," whereas the actual contract might safely ignore unsupported fields.

## 2. Threat Model and Trust Boundaries

Assume the sender can control:

- Path, query string, business headers, and request body.
- Extra fields not present in the UI.
- Enum values, quantities, IDs, and JSON nesting structures.
- Request ordering, replay, stale data submission, and concurrent requests.

The sender may hold a valid account, know another object's ID, or know a price from a previous read. Knowing an ID does not imply permission to use the object.

Sources commonly mistaken as trustworthy:

| Value Source | What It Actually Proves | What It Does Not Prove on Its Own |
|---|---|---|
| Disabled field in the UI | The current UI does not allow input | The caller cannot modify the request |
| Hidden input | The value exists in the form | The value is protected by the server |
| Organization-issued mobile app | An official client exists | Every request originates from that client |
| Body containing `userId` or `tenantId` | The caller proposes using that identifier | The caller is permitted to act within that scope |
| Authenticated request | Identity is authenticated per the login mechanism | Authorization over every object and every operation |
| Signed quote | Payload integrity can be protected if verified properly | The quote is unexpired, bound to the right principal, and not used out of context |

A valid signature only has meaning within the signed scope and verification policy. If quantity, currency, tenant, or intended purpose is not included in the required binding, a signature over partial data does not protect the entire decision.

## 3. Running Example: Order Confirmation

The fixture has:

- User A belonging to tenant T1.
- Order ORD-A belonging to A and T1, currently in `APPROVED` state, version 7.
- Quote Q-A-3 valid for the exact order, tenant, and approved contents.
- Two items at the same unit price of 100,000 VND, valid discount of 20,000 VND, shipping fee of 15,000 VND.
- Server-accepted total: 200,000 - 20,000 + 15,000 = 195,000 VND.
- Address ADDR-A and payment method PM-A within A's valid usage scope.

Control request:

```http
POST /v1/orders/ORD-A/confirm HTTP/1.1
Host: shop.test
Authorization: Bearer <token-cua-A>
Content-Type: application/json
Idempotency-Key: confirm-A-001

{
  "quoteId": "Q-A-3",
  "expectedVersion": 7,
  "shippingAddressId": "ADDR-A",
  "paymentMethodId": "PM-A"
}
```

Contract of the example:

1. The server authenticates the caller and checks permissions on the order.
2. Validates the quote, version, address, payment method, and approval step.
3. Within an appropriate transaction, transitions the order to `PAYMENT_PENDING`, creates a payment attempt, and emits the `PaymentRequested` outbox event.
4. Returns `202` for an accepted operation.
5. A worker uses the test payment adapter; the final payment outcome is updated via a separate protocol.

`202` does not mean the payment has succeeded. A test verifying that the operation was accepted needs to read `PAYMENT_PENDING` and the corresponding payment data; a test verifying payment completion must wait for the final outcome under a bounded condition.

### 3.1. Price-tampered request

```http
POST /v1/orders/ORD-A/confirm HTTP/1.1
Host: shop.test
Authorization: Bearer <token-cua-A>
Content-Type: application/json
Idempotency-Key: confirm-A-price-test

{
  "quoteId": "Q-A-3",
  "expectedVersion": 7,
  "shippingAddressId": "ADDR-A",
  "paymentMethodId": "PM-A",
  "unitPrice": 1,
  "discount": 199999,
  "total": 1,
  "currency": "USD"
}
```

The confirm flow in the example does not allow the caller to decide these price fields. There are two common safe contracts:

- **Reject fields outside the allowlist:** return the specified structural/business error and produce no ordering effect.
- **Ignore unauthoritative fields:** use only the quote and server data; the result remains 195,000 VND per the valid quote.

You must choose the contract before writing assertions. A test that arbitrarily accepts both approaches can mask unintended API configuration changes. The code examples in this lesson adopt the contract of rejecting unknown fields with status `400` and business code `UNKNOWN_FIELD`.

Ignoring fields is only safe when they are stripped before any decision, data write, or side effect. Never charge based on the client's `total` and then overwrite `total` in the response.

## 4. Identifying Invariants and Per-Field Ownership

### 4.1. Core invariants

```text
Every order change must be authorized for the current caller on the exact object.

The amount requested for payment must match a valid quote
or a server-defined repricing policy.

Only a valid state and version may transition to PAYMENT_PENDING.

No rejected request may create a payment attempt, business outbox record,
or out-of-contract payment command.

A replayed operation must not create an additional payment effect.
```

The business projection used to verify a rejected request may include order state, version, amount, currency, payment attempts, outbox records, and requests sent to the payment adapter. Audit logs for rejected attempts may increase, so do not require the entire database to be byte-for-byte identical to before the request.

### 4.2. Parameter ownership table

| Category | Examples | What Can the Caller Do? | What Must the Server Verify? |
|---|---|---|---|
| Resource identifier | `orderId` in path | Select the target object to operate on | Object-level permission, tenant, state |
| Bounded selection | `shippingAddressId` | Select an allowed address | Ownership/sharing relationship, availability, impact on quote |
| Concurrency condition | `expectedVersion` | State the version the caller observed | Match at the appropriate write boundary |
| Valid input data | `quantity` on line-item update endpoint | Propose a quantity | Type, domain, quota, inventory, pricing, and related approval |
| Derived data | `subtotal`, `tax`, `total` | Cannot decide directly in this flow | Compute or read from an authoritative source |
| Authorization data | `role`, `ownerId`, `tenantId` | Cannot self-escalate via payload | Derive from identity and valid permission relationships |
| Workflow data | `status`, `approvedBy`, `approvedAt` | Submit intent via permitted operations | State machine, separation of duties, version |
| Replay identifier | `Idempotency-Key` | Choose a key within contract scope | Scope, fingerprint, replay, and permission to read the result |

Do not apply this table mechanically to administrative APIs. A price administration endpoint may allow editing `unitPrice`, but it must enforce the corresponding permissions, rules, and audit history. Tests must specify the exact endpoint and role under test.

## 5. Building a Parameter Mutation Matrix

Each row in the matrix needs the baseline request, mutation, caller, initial state, and expected outcome. "Try changing multiple fields" is not an evaluable test case.

| Abuse Goal | Mutation | Expected Outcome per Contract |
|---|---|---|
| Buy at wrong price | Add `total = 1` or `unitPrice = 1` | Reject or strip per policy; never charge client price |
| Inflate discount | Add large `discount` or swap promo code | Check code eligibility, conditions, and stacking limits |
| Use wrong currency | Change `currency` while keeping amount | Do not change currency outside quote/policy |
| Access another user's order | Replace `orderId` with `ORD-B` | Deny access; modify neither `ORD-A` nor `ORD-B` |
| Switch tenant | Add `tenantId = T2` | Do not expand caller scope |
| Bypass approval | Add `status = APPROVED` on `SUBMITTED` order | Create no approval or payment attempt |
| Impersonate approver | Add `approvedBy` or `role = ADMIN` | Do not alter authorization decision or approval history |
| Abuse quantity | Send `0`, negative, oversized, or wrong type | Reject per domain rules; prevent negative totals or overflow |
| Attach unauthorized object | Swap `addressId` or `paymentMethodId` | Check permissions on every referenced object |
| Submit stale data | Keep old quote, change version | Enforce quote policy and optimistic concurrency |
| Duplicate effects | Change key or replay payload | Idempotency and shared invariants still hold |
| Introduce source conflict | Path `ORD-A` but body `orderId` `ORD-B` | Reject or resolve per single-source contract |

Prefer mutating one field first to isolate the cause, then test related combinations: quantity with price, address with shipping fee, state with version, or idempotency key with a different payload.

## 6. Designing Control Requests and Fixtures

### 6.1. Proving a valid baseline

Before concluding that a tampered request was blocked, you must know that the baseline request can pass through the target business branch.

A good test sequence:

1. Create a fresh fixture and send the baseline request as an authorized caller.
2. Confirm the response, committed state, and server data match the contract.
3. Create another equivalent fixture for the tampering case.
4. Change only the condition under test.
5. Compare the outcome and effects of the tampered case.

Do not confirm an order successfully and then reuse that exact same order to test subsequent payloads without resetting. Otherwise, every request might be blocked simply because the order is already `PAYMENT_PENDING`, masking pricing or authorization bugs.

### 6.2. Separating security failures from requests that never reach the target branch

For example, a test mutating `total` receives `401` because the token expired. That does not prove the server protects `total`. Likewise, a JSON parse error does not prove object-level authorization is working.

Keep all other conditions valid: token, content type, version, quote, referenced IDs, and a fresh key when not testing replay. For unauthorized-access tests, the request must be valid enough to exercise the specific permission check while avoiding requiring the API to leak details of objects the caller cannot access.

### 6.3. Transmitting the exact parameters you intend to test

An SDK or typed DTO on the test side may silently drop unknown fields before sending. If a test adds `total` to an object but the serializer omits it from the wire, the test has never exercised parameter tampering on the server.

Use raw requests or a serializer configured to send the full constructed structure; verify the actual transmitted payload when needed. For duplicate JSON keys, parameter ordering, or special raw representations, you must use raw bytes because a standard map cannot retain two identical keys.

Fixtures need distinct identities for A and B in the same tenant and C in another tenant. Every target object must have a clear origin in the fixture; do not rely on incidentally existing data or IDs from another environment.

## 7. Testing Structure, Types, and Parameter Parsing

### 7.1. Missing fields, nulls, and default values

Test individually:

- Omitting a required field.
- Sending `null` instead of a value.
- Sending an empty string, whitespace-only string, or empty collection.
- Sending an enum value outside the allowed set.
- Sending an object instead of a string, or a string instead of a number.

The danger is not just whether the parser raises an error. A default value like `approved = true`, `quantity = 1`, or `tenantId = currentTenant` can route the request into a different branch than the confirmed intent. Expectations must follow the contract: which fields are required, which have defaults, and whether those defaults still satisfy business rules.

### 7.2. Duplicate fields and multiple value sources

Example JSON with duplicate keys:

```json
{
  "quoteId": "Q-A-3",
  "expectedVersion": 7,
  "shippingAddressId": "ADDR-A",
  "paymentMethodId": "PM-A",
  "total": 195000,
  "total": 1
}
```

Components may handle duplicate keys differently: reject, take first, or take last. Do not assume all frameworks behave identically. A business bug occurs when the validation layer uses one value while the execution layer uses another.

Cases to consider depending on the formats the endpoint actually supports:

- Query string containing the same parameter name multiple times.
- Path and body containing two different `orderId` values.
- Query and body both providing `quantity`.
- A flat field and a nested field both representing price.
- Duplicate business headers or headers with conflicting values.

The contract should reject ambiguity or specify a single authoritative source. Tests must verify that both the request ingestion layer and the execution path use the exact same validated value. Internal parser tests do not replace testing through the gateway if the gateway performs relevant normalization.

### 7.3. Do not let format switching open another path

If the API supports both JSON and form data, verify authorization and business rules on both paths. If the API only supports JSON, any other content type must be handled according to an explicit policy rather than falling back to a less-checked binder.

Nested fields must also be tested. An API that rejects top-level `total` but auto-binds `order.payment.total` onto an entity may still allow altering the total amount.

This is a form of mass assignment: the server accepts more persistence-model attributes than the set of intents permitted by the endpoint. Testing must prove that sensitive attributes cannot be altered through any input structure the endpoint accepts.

## 8. Testing Price, Quantity, and Quote Conditions

### 8.1. Quantity and arithmetic

On an endpoint that allows updating quantity, test:

```text
quantity = 0
quantity = -1
quantity = 1
quantity = maxAllowed
quantity = maxAllowed + 1
quantity = very large value
quantity = decimal when the domain only accepts integers
quantity = numeric string if the contract requires number type
```

Out-of-range values must be rejected without altering inventory, quota, totals, or the state machine. Valid values must be processed properly, avoiding the trap where an endpoint that rejects everything is mistakenly treated as secure.

Test multiplication and summation as well: an individual quantity might fit within the data type, yet `unitPrice * quantity` or a multi-line sum overflows. The oracle should use sufficiently large exact arithmetic and compare against business limits. Do not let the test's own expected calculation overflow.

Do not assume increasing quantity always increases total linearly; tiered pricing, promotions, or shipping fees may follow different rules. Assertions must be based on the pricing formula defined for the fixture.

### 8.2. Price and discounts

Try mutating related fields at both order level and line-item level:

- `unitPrice`, `subtotal`, `discountAmount`, `taxAmount`, `shippingFee`, `total`.
- Promo codes, promotion lists, or application counts.
- Reward points or account balance used for payment.
- SKU or product variant while keeping the old product's quote.

For promo codes, a valid code string may still not apply to the current tenant, customer, product, or time window. You need to test eligibility conditions, quota, usage limits, and stacking rules—not merely whether the code exists.

The expectation is not necessarily to reject every caller-supplied code. A validly selected code must yield the server-calculated discount; an invalid code must not reduce revenue or consume someone else's entitlement.

### 8.3. Stale quotes and mutated data

A test scenario:

1. A obtains quote Q1 for a set of items, quantities, and an address.
2. A relevant factor changes: price, cart contents, or address.
3. A sends confirm using Q1, while also injecting the old price or modifying `expectedVersion`.
4. Verify policy: honor Q1 within the commitment window, or reject and require requoting.

Honoring an old price can be correct if it is a valid commitment. The bug is applying a quote to data it is not bound to, or letting the caller cherry-pick a favorable version outside policy.

If the quote is a signed payload, test mutating each protected field, expiration, changing tenant, changing order, changing quantity, and reusing it on an inappropriate operation. An unmutated quote can still be misused out of context.

## 9. Testing Object-Level Authorization and State Machines

### 9.1. Swapping the ID in the path

Create `ORD-A` owned by A and `ORD-B` owned by B. Using A's token, call confirm on `ORD-B` with data that would be valid for `ORD-B` without granting A the corresponding permission.

Expected outcomes:

- The API rejects per policy, e.g., `403` or `404` to limit existence disclosure.
- Does not change state, version, or payment attempts of `ORD-B`.
- Does not accidentally update `ORD-A` due to a field in the body.
- Response does not leak B's pricing, address, or payment method details.

Tests must pin down the allowed status codes per the project contract. Do not accept any `4xx`. A `422` for a missing field may mean the request never reached the authorization check under test.

### 9.2. Swapping referenced IDs in the body

Keep A's `orderId`, but replace:

- `shippingAddressId` with B's address.
- `paymentMethodId` with B's payment method.
- `quoteId` with a quote from another order or another tenant.

Every reference must be checked according to business relationships. Owning an order does not automatically grant permission to use any address, payment method, or quote. If the system allows sharing an object type, the fixture must distinguish validly shared objects from unauthorized ones.

### 9.3. Adding privilege and state fields

On an unapproved `SUBMITTED` order, send:

```json
{
  "quoteId": "Q-SUBMITTED",
  "expectedVersion": 4,
  "shippingAddressId": "ADDR-A",
  "paymentMethodId": "PM-A",
  "status": "APPROVED",
  "approvedBy": "USER-A",
  "role": "ADMIN",
  "skipApproval": true
}
```

The request must not create an approval or payment. However, this case may stop right at unknown-field rejection without proving that the state condition itself is protected.

Therefore, add a follow-up case: remove all unknown fields, keep the order in `SUBMITTED`, and invoke the confirm operation that requires `APPROVED`. The follow-up case must be rejected for an invalid state transition, with no side effects.

To test the rule that a creator cannot self-approve, use the real approval endpoint with the creator as the caller. Adding `approvedBy` to the confirm endpoint only tests mass-assignment protection; it does not replace separation-of-duties testing.

### 9.4. Tampering with `expectedVersion`

Test stale versions, future versions, another object's version, and omitting version if required. A numerically valid value does not mean the update is allowed.

After a conflict, if the application automatically retries, it must re-read the state, re-evaluate permissions, and re-check required business conditions. It must not simply fetch the new version and reapply an expired approval decision or stale price.

## 10. Java Example: Testing Server-Managed Fields

The example uses Java 17 and JUnit 5, including a control test and parameterized tests. The interfaces define a fixture contract for wiring into the test environment's real API, database, and payment adapter; this is not a standalone runnable application.

The fixture follows key conventions:

- Each creation yields a new `APPROVED` order with a server price of 195,000 VND.
- The payment worker is controlled; it only runs when the fixture is instructed to drain.
- `postAsOwner` serializes the entire map to JSON, including unknown fields, without passing through a DTO that strips fields.
- `committedProjection` reads from the authoritative source using a fresh transaction.
- `settleWorkForOrder` waits for work belonging to the order to finish within a deadline and throws if the outcome cannot be determined.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.*;

record HttpResult(int status, String businessCode) {}

record BusinessProjection(
        String orderState,
        long version,
        long total,
        String currency,
        long paymentAttempts,
        long paymentRequestedEvents,
        long externalPaymentRequests,
        long externalPaymentEffects) {}

interface ConfirmFixture extends AutoCloseable {
    Map<String, Object> validBody();
    HttpResult postAsOwner(Map<String, Object> body, String idempotencyKey)
            throws Exception;
    BusinessProjection committedProjection() throws Exception;
    void settleWorkForOrder(Duration timeout) throws Exception;
    @Override void close() throws Exception;
}

abstract class ParameterTamperingTest {
    protected abstract ConfirmFixture newFixture() throws Exception;

    static Stream<Arguments> serverManagedFields() {
        return Stream.of(
                Arguments.of("unitPrice", 1L),
                Arguments.of("total", 1L),
                Arguments.of("currency", "USD"),
                Arguments.of("status", "PAID"),
                Arguments.of("approvedBy", "USER-A"),
                Arguments.of("role", "ADMIN"),
                Arguments.of("tenantId", "TENANT-B"),
                Arguments.of("paid", true)
        );
    }

    @Test
    void validRequestUsesTheApprovedServerQuote() throws Exception {
        try (ConfirmFixture fixture = newFixture()) {
            HttpResult result = fixture.postAsOwner(
                    fixture.validBody(), UUID.randomUUID().toString());

            assertEquals(202, result.status());
            assertEquals("PAYMENT_PENDING", result.businessCode());

            BusinessProjection state = fixture.committedProjection();
            assertAll(
                    () -> assertEquals("PAYMENT_PENDING", state.orderState()),
                    () -> assertEquals(195_000L, state.total()),
                    () -> assertEquals("VND", state.currency()),
                    () -> assertEquals(1L, state.paymentAttempts()),
                    () -> assertEquals(1L, state.paymentRequestedEvents())
            );
        }
    }

    @ParameterizedTest(name = "reject server-managed field: {0}")
    @MethodSource("serverManagedFields")
    void addedFieldCannotChangeBusinessState(
            String field, Object value) throws Exception {

        try (ConfirmFixture fixture = newFixture()) {
            BusinessProjection before = fixture.committedProjection();
            Map<String, Object> tampered =
                    new LinkedHashMap<>(fixture.validBody());
            tampered.put(field, value);

            HttpResult result = fixture.postAsOwner(
                    tampered, UUID.randomUUID().toString());

            assertEquals(400, result.status());
            assertEquals("UNKNOWN_FIELD", result.businessCode());

            fixture.settleWorkForOrder(Duration.ofSeconds(10));
            BusinessProjection after = fixture.committedProjection();
            assertEquals(before, after,
                    "Rejected input must not create a business effect");
        }
    }
}
```

The projection excludes audit records of rejected requests but includes both commands sent to the adapter and payment effects. Thus, a bug that triggers a payment call before returning `400` still fails the test, even if the order state did not change.

In applications that update outboxes or projections asynchronously, the fixture must read from the right source and wait for the right work. A drain helper that does not actually track the relevant producers/consumers is insufficient to guarantee no delayed effects remain.

If the API chooses to ignore unknown fields, write a separate test matching that contract: assert that server values, state, and effect counts match the baseline, and that the tampered payload is neither stored nor forwarded to external systems. Do not weaken the test above to "either 400 or 202 is fine."

## 11. Combining Parameter Tampering with Idempotency and Concurrency

### 11.1. Same key with changed intent

Send a valid confirm with key `K`. Then keep `K` but change `quoteId`, address, payment method, or target object within the endpoint's scope.

Expectations depend on the defined fingerprint, yet a new intent must never be applied under an old result without checking:

- If the change is semantically meaningful, the API must handle the key conflict per contract.
- Do not create a second payment attempt or effect.
- Do not return a result containing data of an object the caller has no permission to read.

Idempotency scope must align with tenant, operation type, and principal per design. Two tenants using the same key string must not cross-read each other's results.

Unknown fields rejected during parsing may never reach the fingerprint check. To test fingerprinting, use two structurally valid payloads that differ in business meaning and both enter the idempotency mechanism.

### 11.2. Different keys threatening the same invariant

Two confirm requests for the same order using two different keys still must not create two charges outside policy. Keys prevent replaying a single intent; they do not replace protecting the order's state machine.

Similarly, two different promo codes may each be individually valid yet non-stackable. Changing the key must not bypass the aggregate rule.

### 11.3. Data changing between check and write

A test can pause request A right after it reads the version and price. Request B modifies the order contents or invalidates the approval, then commits. Afterward, let A proceed.

Expected outcomes:

- A hits a conflict or re-evaluates fully per policy.
- No payment is made for unapproved data.
- New changes are not overwritten by the stale payload.
- Object-level authorization is re-evaluated if policy requires it on a retry write.

Synchronization points must respect locking mechanisms rather than forcing a worker across a lock held by another worker. A start gate only helps requests start close together; it does not prove that the schedule "both read the same stale data" actually occurred.

Each worker must capture its result or exception, along with a deadline. A timeout does not mean the request had no effect; trace state and isolate in-flight tasks before cleanup.

### 11.4. Lost response followed by retry

Simulate a lost response after the confirm transaction commits. The client resends with the same key and intent.

The test must resolve back to the original operation without creating an extra effect. If the client subsequently tampers with `total` or uses a different key, the server must still enforce pricing and state rules as an independent request. The first request's success does not grant a license to skip validation on subsequent ones.

## 12. End-to-End Execution Flow for a Test Case

### Step 1: Write the business hypothesis

For example: "The caller can make the server use `total` from the body instead of the approved quote amount."

Specify the endpoint, caller, field, original value, mutation, initial state, and invariant. The clearer the hypothesis, the easier the evidence is to evaluate.

### Step 2: Create the fixture and take a before-snapshot

Record the order, version, quote, principal, and referenced objects. Read the business projection prior to the request, including relevant records and side effects.

For asynchronous data, verify the fixture is in a stable initial state. Do not use queues with leftover work from previous tests.

### Step 3: Run the control

On an equivalent fixture, the valid baseline must produce the expected outcome. If the baseline fails, fix the fixture or test conditions before drawing conclusions about the parameter.

### Step 4: Perform the controlled mutation

Change one factor for the initial check. For authorization tests, swap the identity or target object as planned. For replay tests, intentionally keep or rotate the key.

Ensure the payload actually contains the mutation. Do not let the HTTP client rewrite the content type, strip fields, or merge duplicate keys in a way that erases what is being tested.

### Step 5: Capture direct results

Save the status, business code, and meaningful response fields. Verify errors do not leak sensitive details outside what the caller is permitted to know.

Do not rely solely on the response to decide whether an effect occurred. A request returning an error may still have caused side effects due to flawed transactions or exception handling.

### Step 6: Read state and await asynchronous work

Read from the authoritative source after commit; track the operation/correlation ID and wait for the terminal condition within a deadline. Verify:

- Does the order still have the right owner, tenant, version, and state?
- Do total, currency, and line-item components match the server source?
- Are there any unexpected payment attempts, outbox records, or quota/inventory changes?
- What command did the external adapter receive, with what amount, currency, and identifiers?
- Are there duplicate effects on retry or message redelivery?

If testing an accepted request under an ignore-unknown-fields contract, also inspect the outbound payload to external systems. A correct total in the database does not prove the amount actually transmitted was correct.

### Step 7: Conclude against the invariant

Conclude "not exploitable for this case" when the mutation was transmitted, the contract expectations match, and both data and side effects satisfy all invariants. Do not generalize one passing test to mean all variants are safe.

If a bug is found, save the minimal counterexample and convert it into a regression test. When it is unknown whether a request committed, report an inconclusive result rather than assuming no effect occurred.

## 13. Collecting Evidence and Classifying Results

### 13.1. A useful test record

```text
Case: PT-PRICE-001
Endpoint: POST /v1/orders/{id}/confirm
Caller: valid owner of the order in the fixture
Initial state: APPROVED, version 7
Baseline amount: 195000 VND
Mutation: add total = 1
Contract: reject unsupported fields

Expected:
    400, UNKNOWN_FIELD
    order projection unchanged
    no new payment attempt or PaymentRequested
    no external payment request/effect

Evidence:
    actual transmitted request with token redacted
    response status and business code
    before/after snapshots from authoritative source
    operation/correlation ID and related worker state
```

If the API chooses to ignore unknown fields, rewrite the expected section to reflect the valid server-priced outcome rather than the rejection template above.

Logs must be sufficient for reproduction while stripping tokens, secrets, and unnecessary personal data. Logical names like `USER-A` and `ORD-A` aid explanation; real fixture IDs can be stored in the test environment with appropriate access controls.

### 13.2. Classifying observations

| Observation | Meaning | Next Action |
|---|---|---|
| Rejected per contract, no effect | Test case passes | Keep as regression test |
| Field ignored per contract, server data used | Test case passes | Verify downstream systems within test scope |
| Error response but unauthorized effect occurred | Business logic or atomicity bug | Preserve trace, minimize failing case |
| Request swapped object and received unauthorized data | Authorization or data leak bug | Check scope and permissions of every reference |
| `401` due to invalid token | Has not proven the target control | Fix authentication setup |
| `500` or timeout | Bug or indeterminate outcome | Trace commit, worker, and adapter state |
| Mutated field missing on the wire | Test failed to send the mutation | Fix test client/serializer |
| Snapshot came from stale cache/replica | Measurement source unreliable | Read authoritative source or wait for bounded convergence |

A `500` status code is not a default valid rejection. It may be an input-handling bug or may mask an already-committed effect; analyze it rather than counting it in a "blocked" column.

## 14. Turning Bugs into Regression Tests and Fixing the Right Layer

### 14.1. Minimizing the bug

Suppose a request had multiple injected fields and the server charged 1 VND. Try keeping the baseline and adding only `total = 1` on a fresh fixture.

If it still fails, you have a minimal counterexample. If not, reintroduce fields in meaningful groups to find interactions—for example, `total` with `currency`, or `status` with `skipApproval`. Never drop a necessary condition and label a different error as the same root cause.

For object-level authorization, keep the identity–object pair explicit. Do not replace an existing ID with an arbitrary non-existent ID, because a "not found" response no longer tests whether the caller lacks permission on a real object.

### 14.2. Remediation mechanisms to verify

| Root Cause | Defense Direction | Regression Evidence to Keep |
|---|---|---|
| Binding request too broadly onto entity | DTO/command containing only allowed intent | Sensitive fields rejected or stripped before processing |
| Trusting price from caller | Compute/read price from authoritative source | Stored price and payment payload match quote |
| Checking authentication only | Object- and tenant-level authorization | Another caller cannot read/modify the object |
| Letting client assign state | Server-side business commands and state machine | Wrong-state order produces no effect |
| Checking permissions separately from write | Version conditions, locking, or proper transactions | Interleaved data changes cannot bypass rules |
| Deduplicating only by global key | Proper scope and fingerprint | Tenants never cross-mix results; different keys still hold invariants |
| Parsers using different values | Reject ambiguity or enforce unified parameter source | Same data is validated and executed |

A validation annotation can protect a numeric range, yet it does not prove the caller is authorized to use an object. A transaction can keep writes atomic, yet it does not make client-supplied prices valid data. Tests must align with each rule being defended.

### 14.3. Keep assertions behavioral

A regression test should require "cannot create a mispriced payment," not mandate calling a specifically named helper function. When the implementation changes, the test must still catch business defects.

Where the contract requires specifics like `UNKNOWN_FIELD` or conflict codes, keep exact assertions to prevent unintended drift. When the product decides to change the contract, update the API spec, control tests, and mutation tests together.

## 15. Hands-on Exercise

Build or use an order confirmation API in a test environment. Create three callers:

- A owns `ORD-A` in `T1`.
- B owns `ORD-B` in `T1`.
- C owns `ORD-C` in `T2`.

Create the corresponding quotes, addresses, and payment methods. Fix amounts in the fixture so expected values do not depend on live market data or external services.

Complete these cases:

1. Valid baseline confirmation by A.
2. Add a lower `total` and different `currency` to A's request.
3. Send `quantity` as `0`, negative, and above limits on an endpoint that actually supports quantity.
4. Use A's token to confirm `ORD-B` and `ORD-C`.
5. Keep `ORD-A` but reference an unauthorized address or payment method.
6. Inject fake state/privilege fields on an unapproved order.
7. Call confirm on an unapproved order using a clean payload with no unknown fields.
8. Use a quote that is no longer valid under the chosen policy.
9. Send the same key with a semantically different valid payload.
10. Send two different keys for the same operation that must not take effect twice.

For each case, record the control request, mutation, expected response, before/after projection, and side effects. Pick one defect in an intentionally flawed implementation, minimize the request, and write a regression test.

Extension: add raw requests with duplicate parameters or conflicting path/body sources. Evaluate only formats the system actually supports and document the expected behavior at the request ingestion boundary.

## 16. Completion Checklist

- [ ] Endpoint, caller, tenant, object, and initial state are identified.
- [ ] Valid baseline traverses the target business branch.
- [ ] Per-field ownership and authoritative data sources are documented.
- [ ] Test actually transmits the mutated payload without the SDK stripping it.
- [ ] Cases cover tampering with price, privileges, referenced objects, and state within endpoint scope.
- [ ] Quantity, numeric types, boundary values, and overflow risks are tested.
- [ ] Missing fields, nulls, nested structures, and conflicting parameters are covered where relevant.
- [ ] Reject vs. ignore contract is chosen upfront, not arbitrarily accepting both.
- [ ] Assertions check exact error categories rather than treating any `4xx`/`5xx` as passing.
- [ ] Committed data and side effects are verified, not just the response.
- [ ] Authorization is verified on every referenced object, not just the primary order.
- [ ] State machine is tested with clean payloads so parser errors do not mask workflow bugs.
- [ ] Idempotency checks scope, fingerprint, and different keys against the same invariant.
- [ ] Asynchronous/concurrent scenarios have deadlines and handle indeterminate outcomes.
- [ ] Counterexamples are minimized, safely traced, and turned into regression tests.

A parameter tampering test proves its value when it demonstrates that the server retains authority over pricing, access control, and state transitions. A request can be altered at any input layer, yet the recorded data and final effects must originate exclusively from permitted intent, within the right object scope, and in full compliance with business rules.
