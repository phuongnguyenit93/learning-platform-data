# Coupon testing velocity

## 1. From coupon input box to benefit enumeration point

**Coupon testing velocity** is the rate of testing coupon codes or eligibility conditions over a period of time. A coupon validation feature typically answers a valuable question: "Does this code exist, is it still valid, and does it apply to this cart?" If an abusing party can ask that question enough times, they can discover valid codes, identify private campaigns, or infer eligibility criteria for discounts.

In the **Rate Limit Abuse** chapter of the business logic security module, the goal is to keep coupon testing aligned with expected shopping behavior. A request can be completely valid JSON, sent by an authenticated account, and still be part of an automated code-enumeration campaign. Identity verification, data validation, and rate limiting must work together.

For example, a store has the following flow:

```text
Enter code → check eligibility → view discounted price → place order → record redemption
```

Shoppers typically enter a few codes advertised or sent to them. An automated actor can try massive batches of values, swap carts, or switch API channels to gather more responses. Harms include:

- Discovering private promotional codes and sharing them with ineligible users.
- Inferring codes meant for specific customers, segments, or unannounced campaigns.
- Consuming pricing calculation, eligibility query, and promotion service resources.
- Combining enumeration results with object-level authorization flaws, price manipulation, or multiple coupon redemptions.

OWASP classifies excessive automation of a sensitive flow as a risk to evaluate against the business model. Coupon testing flows are one application of that perspective; fast endpoint responses do not prove promotional benefits are protected. See [OWASP API6:2023 — Unrestricted Access to Sensitive Business Flows](https://github.com/OWASP/API-Security/blob/master/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows.md).

After this lesson, learners should be able to define a test attempt, choose rate-limit keys, design concurrency and retry handling, and verify that final discounts still obey business rules.

## 2. Distinguishing actions and limits to protect

The same counter should not be used to interpret all coupon-related events.

| Concept | Meaning | What must hold true |
|---|---|---|
| Incoming request | A call to the endpoint, including repeats or early rejections | Prevent traffic from exhausting admission resources |
| Coupon evaluation | An actual check of a code and business conditions | Limit information-probing opportunities and evaluation cost |
| Distinct codes tested | Number of distinct coupon values within a time window | Identify systematic search behavior |
| Applying code to cart | Changing selected benefit or quoted price | Only authorized subjects for that cart may modify it; server calculates price |
| Coupon redemption | Recording that the benefit has been consumed per policy | Must not exceed quota per account, coupon, or campaign |

A successfully validated code has not necessarily been consumed. Consumption may occur on order confirmation, successful payment, or via a reservation mechanism. The system must define that point clearly.

**Attempt rate limits** and **redemption quotas** solve two different problems. A customer allowed to try five codes is not entitled to five discounts. A single-use coupon can still be probed thousands of times before being used.

Coupon rate limits do not replace these invariants:

```text
Only authorized subjects may operate on the cart.
Discount amounts and payable prices are computed from trusted server-side data.
The coupon must still be valid at the business-required moment.
Committed redemptions do not exceed quota.
A retried operation does not grant additional benefit.
```

## 3. Writing velocity invariants before choosing technology

A policy must answer four questions: which action to count, for whom, over what time window, and what to do when exceeded.

Example illustrative policy for a system requiring login when testing codes:

| Scope | Illustrative threshold | Purpose |
|---|---|---|
| Account within tenant | Max 6 new evaluations in any 60-second interval | Stop a fast enumeration burst |
| Account within tenant | Max 30 new evaluations in any 30-minute interval | Limit slow sustained probing |
| Account coupon requests | Separate budget, larger than evaluation budget | Bound retries, polling, and replayed requests |
| Network source via trusted proxy | Threshold based on real traffic and NAT profile | Supplement detection of multiple accounts from one source |
| Service-wide | Budget per capacity and campaign | Protect resources and detect broad distributed probes |

The numbers above serve the lesson only, not default settings for every store. Observe legitimate traffic, discount values, evaluation cost, sales channels, and conversion impact before setting real thresholds.

With a sliding window limit, the invariant can be expressed as:

```text
For every subject s and every time t:
evaluations(s, interval (t - 60 seconds, t]) <= 6
```

Counted attempts are those where the system permits starting a new evaluation. Do not wait for evaluation failure before incrementing: doing so lets concurrent requests pass before any result is produced.

For this policy:

- Testing valid or invalid codes both consume one evaluation attempt.
- Not finding a code is not a reason to refund an attempt.
- A timeout after granting an attempt does not automatically refund it; the system may have already performed the lookup.
- Requests rejected by the limiter do not proceed to the coupon evaluation engine.
- Stored idempotent results may be returned without a new evaluation, yet that request still consumes the request admission budget.

Distinct codes tested is a supplementary signal. If only distinct codes are counted, a user repeating a single code can still generate load or probe changes in cart conditions.

## 4. Looking across the entire flow to avoid bypass paths

A system may have multiple places performing the same work:

```text
POST /coupon/validate
POST /carts/{cartId}/coupon
POST /checkout/preview
POST /orders
GraphQL mutation applyCoupon
Mobile app or partner APIs
```

These are examples of surfaces to inventory, not a mandatory endpoint list. If each surface has a separate counter, someone can split traffic across surfaces to increase total evaluations.

Policy should be attached to the shared business operation, such as `COUPON_EVALUATE`, in a shared application layer or domain service. Incoming channels must go through that enforcement point. The gateway still plays a role in shedding traffic early, but it is not the only place that understands accounts, carts, and actual operations.

For endpoints accepting a list of coupons, the evaluation budget must reflect how many codes will be evaluated. One request containing ten codes must not implicitly cost one attempt. Limit both list size and the amount of work spawned by a single request.

If `checkout/preview` automatically re-evaluates a coupon attached to the cart, determine whether that is a new evaluation or reading a still-valid quote. Cached results may only be used within the designed scope of account, cart, data version, and expiration; caching must never become a way to retrieve another person's results.

## 5. Choosing counting keys from trusted identity and context

The primary key should resist cheap caller-side mutations:

```text
tenantId + authenticatedCustomerId + COUPON_EVALUATE
```

`tenantId` and `authenticatedCustomerId` must come from verified authentication context, data relationships, or validated tenant-selection rules. Never take `customerId` directly from the body as the identity for counting or granting discounts.

| Key or signal | Utility | Limitations to address |
|---|---|---|
| Authenticated account | Links attempts across sessions, IPs, and carts | An abuser can still own multiple accounts |
| Session | Useful for unauthenticated guests | Can be recreated; insufficient as the sole barrier |
| Cart | Detects excessive operations on one object | Creating new carts resets counters without an account key |
| IP or network range | Supplementary signal for coordinated traffic | NAT holds many legitimate users; source addresses also change |
| Device signals | Supports risk assessment across sessions | Can be spoofed, unstable, and carry privacy requirements |
| Campaign or service-wide | Identifies distributed traffic and protects capacity | Overly broad hard blocks can impact many customers |

Use forwarded address headers only when requests actually traverse trusted proxies and the proxy chain is parsed correctly. Arbitrary headers set by clients are not proof of source address.

You cannot always key by campaign before looking up a code, because identifying the campaign may itself be the result being protected. Account- or flow-level limits are needed **before lookup**; campaign limits act as an additional layer once context is safely resolved.

For guests, server-issued sessions, network signals, device signals, and step-up verification can be combined. Recognize that before login, the system has weaker evidence linking attempts to the same person. Requiring login or verification as risk rises is a product choice whose impact must be evaluated.

Never permanently lock out a shared coupon solely due to repeated wrong entries from unrelated sources. If anyone can trigger that, enumeration protection becomes a tool to disrupt promotional campaigns.

## 6. Normalizing data without creating limit bypasses

Normalization rules must match business coupon matching rules:

- Trim leading and trailing whitespace only if policy permits.
- Treat uppercase and lowercase as equivalent only if the system defines them as such.
- If codes use only ASCII characters, validate an explicit character set rather than accepting arbitrary Unicode and transforming it uncontrollably.
- Cap length and body size before expensive processing.

If `SAVE10`, `save10`, and ` SAVE10 ` refer to the same coupon, they must share the same representation when counting distinct codes. Nevertheless, the per-account counter still increments for every new evaluation, even when the code representation is identical.

Do not place raw codes in limiter key names or metric labels. For a guessable code space, plain hashes can still be dictionary-probed. When codes need to be correlated in logs or risk detectors, HMAC with a server-managed secret key over the normalized code can be used. This value still requires protection and an appropriate retention period.

Never create an unbounded storage key per arbitrary client-sent code. Key counts, elements per window, TTLs, and per-subject capacity all need bounds. Counting distinct codes can use bounded structures or well-understood approximate mechanisms; never use them as the authoritative source for exact monetary quotas.

## 7. Choosing an algorithm matching policy semantics

| Algorithm | Behavior | Coupon considerations |
|---|---|---|
| Fixed window | Counts within disjoint time intervals | Can allow two bursts straddling a window boundary |
| Exact sliding window | Retains events within the trailing interval | Matches "in any 60 seconds" invariant, but incurs state cost |
| Approximate sliding window | Estimates from adjacent windows | Error margin must be accepted and tested |
| Token bucket | Allows bursts up to bucket capacity, refills at a rate | Fits when product accepts bursts; not equivalent to sliding window limit |

For example, a token bucket with capacity 6 and refill rate 1 token per 10 seconds permits consuming 6 tokens initially, then continues issuing tokens over time. Never describe this configuration as "at most 6 times in any 60-second interval." It bounds burst and long-term rate under different semantics.

With a fixed window, six attempts at the end of the first window and six at the start of the second can produce twelve attempts in a very short span. If the risk model cannot accept that, pick another algorithm or add a shorter-term limit.

Timestamps used for decisions must be determined by a trusted system source. Never use client-sent timestamps to reopen windows. Clock handling and inter-node skew must be part of the limiter implementation's contract.

## 8. Atomic decision-making in multi-instance systems

The following separate read-then-write pattern has a race condition:

```text
read count = 5
if count < 6 then allow
write count = 6
```

Two requests can both read `5`, both be admitted, and both write `6`. Stored state no longer reflects actual attempts.

The limiter needs an equivalent atomic operation:

```text
tryConsume(scope, cost, policy, trustedNow)
  → ALLOWED
  → DENIED(retryAfter)
  → UNAVAILABLE
```

Within the same atomic boundary, the operation must evict expired state or refill tokens, check the budget, and record consumed units. For sliding windows storing individual entries, entry identifiers must also prevent concurrent same-timestamp requests from overwriting each other.

Instances serving the same scope must share coordinated state. If each instance holds six attempts locally, scaling out to more instances increases the total consumable budget. Local limits can act as an extra load-shedding layer, but cannot enforce a system-wide quota without coordination.

When using a distributed datastore, also consider:

- Which keys the atomic boundary actually spans; never assume keys across arbitrary shards can update together in one shot.
- Whether limiter data can be lost or reset during failover, eviction, deployment, or key-format changes.
- Whether key expiration retains enough history for the window and restarts only at the right time.
- Whether timeouts leave the caller uncertain whether an attempt was consumed.

If checking account budget then network budget sequentially, the first budget may be debited even if the second budget denies. This conservative accounting can be accepted if stated clearly in policy. Do not refund asynchronously without coordination, as that can misgrant budget. If all-or-nothing decisions are required, an atomic design compatible with storage partitioning is needed.

Across multiple deployment regions, use a shared decision source, route each subject to a home region, or allocate regional budgets with controlled totals and error bounds. Never call an eventually consistent design a strict global limit.

## 9. Placing the limiter in the business processing flow

```mermaid
flowchart TD
    A[Coupon request] --> B[Admission and input size limits]
    B --> C[Authentication and cart authorization check]
    C --> D[Coupon flow request budget]
    D --> E[Idempotency and request binding check]
    E -->|Matching stored result| F[Return replay-eligible result]
    E -->|New operation claimed| G[Consume evaluation budget]
    G -->|Budget exhausted| H[429 and retry duration]
    G -->|Budget state unknown| I[Halt code testing, return temporary error]
    G -->|Allowed| J[Evaluate coupon and compute server-side price]
    J --> K[Persist result within business scope]
    K --> L[Return result]
```

Size checks, authentication, and authorization must not become unbounded work before the limiter. Edge admission limits protect those steps; business budgets protect code testing once trusted identity and objects are established.

The following Java pseudocode illustrates processing order. Components represent design contracts, not copy-paste library classes:

```java
CouponResult evaluateCoupon(Principal principal, CouponCommand command) {
    inputBounds.check(command); // Body, code length, item count if any.

    var scope = trustedScope.from(principal);
    var cart = carts.requireAccessible(scope, command.cartId());
    var normalized = couponSyntax.normalizeAndValidate(command.code());

    // Every request reaching here, including replays, consumes request budget.
    enforce(requestBudget.tryConsume(scope, "COUPON_FLOW", 1));

    // Atomically claim execution by key, subject, cart, cart version,
    // operation, and normalized payload fingerprint.
    var claim = idempotency.claim(scope, cart, normalized, command.key());
    if (claim.isCompleted()) {
        return replayPolicy.requireStillReplayable(claim, cart);
    }
    if (claim.isProcessing()) {
        throw operationInProgress();
    }
    // Same key with different fingerprint is rejected by claim().

    try {
        enforce(evaluationBudget.tryConsume(scope, "COUPON_EVALUATE", 1));
        var result = pricing.evaluateCoupon(scope, cart, normalized);
        idempotency.complete(claim, result);
        return result;
    } catch (RuntimeException failure) {
        idempotency.finishFailureAccordingToContract(claim, failure);
        throw failure;
    }
}
```

`enforce` must handle `DENIED` and `UNAVAILABLE` separately; limiter store errors must never be interpreted as granted tokens. `finishFailureAccordingToContract` must distinguish failures with deterministic outcomes from failures that may have produced side effects. Never clear processing markers and blindly rerun when state may have mutated.

A production implementation must also specify leases, in-flight operation recovery, idempotency retention, and storage capacity limits. If evaluating merely for a price preview, clarify that the result is a point-in-time snapshot. If also persisting the coupon onto the cart, the write and idempotency state must maintain consistency so crashes do not cause duplicate application.

## 10. Idempotency must not reopen probing budgets

Retries can occur when a customer double-clicks or loses a response. The design must support retries without allowing key abuse for unlimited code probing.

| Case | Expected handling |
|---|---|
| Same key, same subject and payload, operation completed | Replay result if still within scope and lifetime policy; no new evaluation |
| Same key, different payload or object | Reject with conflict; do not test new coupon |
| Same key, operation still in progress | Return in-progress status or ask to retry per contract; do not run in parallel |
| New key, same code as before | Still a new operation and consumes evaluation budget if rerun |
| New key, new code | Subject to the same account budget; does not create a separate budget |
| High-rate replay of completed requests | Subject to request rate limits even without running the evaluation engine |

Limiter keys must never rely primarily on idempotency keys, request IDs, or coupon codes. All of those are values callers can vary cheaply.

Idempotency-bound payload must be normalized per contract, such as tenant, subject, operation, cart, cart version, and coupon code. Never use one account's key to read another account's result.

For temporary rate-limit outcomes, the contract must clarify whether that key may be retried after the wait duration or ends with the stored rejection. Either way, retries still go through the request budget and must not manufacture extra evaluation attempts.

Idempotency for discount operations must also protect beyond incidents. If a key expires and the same order is resubmitted, database business constraints must still prevent recording the benefit a second time.

## 11. Keeping prices and quotas accurate from check to redemption

A "coupon valid" message applies only to the evaluated context. Afterward, cart items may change, the coupon may expire, or others may exhaust the campaign quota.

A non-reserving model may look like:

```text
Open cart → price quote with coupon → confirm order → record redemption
```

In this model, quoting does not guarantee a reserved slot. On order confirmation, the server must re-verify conditions that may have changed and lock in prices per policy. If prices change, the UI must handle re-confirmation consistent with the purchase contract.

If the business uses reservations, states must be defined explicitly:

```text
AVAILABLE → RESERVED → REDEEMED
                └──→ RELEASED or EXPIRED
```

Reservations must have an owner, expiration, cap on held slots, and release mechanism. Allowing code probes to reserve quota indefinitely can leave genuine buyers with no benefits even before any order is paid.

At benefit finalization, a single-database transaction may need to:

1. Read or lock cart version and verify operation authorization.
2. Verify order state permits transitioning.
3. Compute price from server-managed item prices, rules, and discounts.
4. Update quota conditionally to ensure limits are not exceeded.
5. Record redemption with operation or order identifier under appropriate uniqueness constraints.
6. Write order state and commit atomically, or roll back completely.

For instance, with a one-benefit-per-customer-per-campaign policy, a unique constraint on `(tenant_id, campaign_id, customer_id)` may be needed. Use this constraint only if policy truly mandates it; multi-use coupons require a different model.

That unique constraint alone does not protect the global campaign quota. A conditional update, appropriate locking, or equivalent mechanism is still needed so only one transaction claims the final remaining slot.

The limiter store and order database typically do not share the same transaction. Deducting a test attempt when the order transaction fails can be accepted to deter probing. Recording a discount while missing the monetary quota update is unacceptable. If benefits span multiple services, appropriate consistency, idempotency, and recovery models are needed; never assume a transaction annotation spans multiple services.

These controls prevent combining code probing with tampering `discountAmount`, swapping `customerId`, using someone else's cart, or sending concurrent requests to claim a single benefit slot.

## 12. Customer responses and incident handling

When budget is definitively exceeded, respond per API contract such as:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 45
Cache-Control: no-store
Content-Type: application/json

{
  "code": "COUPON_TRY_LIMIT_REACHED",
  "message": "You have tried many codes in a short period. Please try again later.",
  "retryAfterSeconds": 45
}
```

The number `45` is illustrative; the server must calculate it from the blocking policy. When multiple limits apply, the reported duration should reflect the earliest time all known conditions could be satisfied. This value does not guarantee the next attempt will succeed if new traffic arrives or risk state changes.

Do not disguise limiter errors as "code does not exist." The two situations require different retry behaviors. If budget cannot be determined due to limiter store failure, return an appropriate temporary error such as `503` and do not proceed with code testing per the chosen protective policy.

For private codes, overly detailed messages like "code exists but is only for another customer" raise the value of each probe. Return a message like "Code is not applicable to this cart" and expose details only when authorization to view the info is verified. Public codes may justify clearer explanations of minimum order value; this is a choice based on data sensitivity.

Generic messages alone do not eliminate all inference channels. Audit whether differences in status, response structure, caching, and processing time reveal private code existence. Avoid adding un-bounded random delays, since holding many waiting requests also creates load.

When the limiter fails, a conservative coupon policy may pause new evaluations while letting customers proceed at regular prices after explicit notice. Never silently drop a discount and finalize an order at a different amount than the customer confirmed. Already-finalized orders must continue using committed pricing data per contract.

If a fallback exists for limited traffic, document its scope and possible overshoot. A local fallback limiter does not provide the same guarantees as a distributed limiter.

## 13. Observability to detect both fast and distributed probing

Metrics should answer "how many requests are testing codes?" and "how many evaluation opportunities were actually granted?"

| Metric group | Examples | Meaning |
|---|---|---|
| Traffic | Total coupon requests, total new evaluations | Distinguish retries from new work |
| Outcomes | Not applicable, valid, limit exceeded, system error | Identify causes of failure-rate shifts |
| Risk | Distinct codes, carts per subject, multiple accounts sharing signals | Detect probing across entities |
| Control efficacy | Admitted attempts per policy, limiter unavailability counts | Detect limit bypass or control gaps |
| Experience | Rate of legitimate customers hitting 429, checkout completion time, support tickets | Assess false blocks and business impact |
| Benefits | Redemptions per campaign, discount value, quota conflicts | Reconcile against financial invariants |

Do not place account IDs, IPs, raw coupons, or per-coupon HMACs into metric labels with unbounded cardinality. Metrics should use cardinality-controlled dimensions; detailed investigation belongs in access-controlled logs with sampling and appropriate retention.

An event may include request ID, policy version, action type, pseudonymized subject, limiter outcome, and decision reason. Do not routinely log bearer tokens, session cookies, or full bodies.

A high invalid-code rate is a signal, not sufficient proof of abuse. A marketing campaign might send unactivated codes, or a UI might auto-resubmit. Conversely, a group using many valid codes can still be abusive. Combine velocity, context, and business metrics.

## 14. Testing business logic attack scenarios

Execute in authorized environments with test data. The goal is proving limits and invariants, not just observing a single `429`.

### 14.1. Window and concurrency scenarios

Suppose the test policy is an exact sliding window: six evaluations in any 60 seconds, with no prior attempts and other budgets sufficiently large.

```text
At t0:
  Send 20 concurrent new operations for the same account.
  Each operation has a distinct key; all codes have valid syntax.

Expected in a run without infrastructure errors:
  Exactly 6 operations enter the coupon evaluation engine.
  The remaining 14 operations are rejected due to budget.
  No operation consumes redemption quota merely by being checked.

At t0 + 59 seconds:
  While the six old attempts remain in the window, no new evaluation is admitted.

After the six old attempts leave the window:
  Budget recovers strictly per the time-boundary definition.
```

Control the clock in tests instead of waiting in real time and guessing. For sliding-window implementations, explicitly test the exact 60-second boundary under the `(t - 60s, t]` convention. For token buckets, write expectations around token counts and refill rates rather than reusing sliding-window expectations.

### 14.2. Bypass test matrix

| Scenario | Expected verification |
|---|---|
| Change IP, keep account | Does not refresh account budget |
| Create new cart, re-login, or switch session | Does not refresh the same subject's budget |
| Split requests across instances and channels | Total attempts still obey the shared policy |
| Switch between validate, apply, preview, and mobile API | Does not receive independent budgets for the same business action |
| Batch containing multiple codes | Actually evaluated codes do not exceed granted budget |
| Change case and whitespace | Code recognized per normalization rules; does not bypass defined counting |
| Repeat a single code with multiple keys | Still subject to total evaluation limit |
| Reuse same key with different code or cart | Rejected as conflict before evaluating new code |
| Send concurrent requests with same key and payload | Only one caller claims execution; others do not evaluate in parallel |
| Replay completed results at high rate | Request budget still applies |
| Supply another `customerId` in body | Identity and benefits do not shift to another person |
| Use another account's cart | Denied authorization; does not reveal private coupon outcomes |
| Send arbitrary source-address headers | Cannot alter verified network identity |
| Scale instance count or change policy version | Does not accidentally multiply or wipe existing budgets |
| Limiter store timeout, failover, or state loss | Handled per failure contract, never defaults to pass-through |
| Create many accounts, each testing below threshold | Aggregated signals detect per policy; residual risk documented |
| Many legitimate customers behind same NAT | False-positive rate measured and verification or recovery paths verified |

### 14.3. Testing invariants after a valid code is found

1. Check a code with an eligible cart, then modify the cart to become ineligible before ordering. Final price must not reuse the stale unverified result.
2. Check a private code with an authorized account, then attempt to use the quote or result ID from another account. Benefits must not transfer via check results.
3. Set quota to one remaining slot, send two concurrent redemption requests under two different operations. Only one request may consume the slot; order data and quota must stay consistent.
4. Resubmit order finalization with the same key after timeout. Must not create a second order or redemption.
5. Tamper `discountAmount`, item prices, or approval status in the request. Server must still use its own trusted data and valid state transitions.
6. If reservations exist, let one expire or cancel the flow and verify quota is released exactly once; concurrent release operations must not over-increment quota.

For each test, verify responses, evaluation engine invocation counts, limiter state, redemption counts, and pricing data together. Checking HTTP status codes alone does not prove internal work stopped.

OWASP WSTG recommends identifying functions requiring usage-count limits and constructing abuse cases along the application's own flows. The matrix above applies that principle to coupons; see [WSTG — Test Number of Times a Function Can Be Used Limits](https://wstg.owasp.org/stable/4-Web_Application_Security_Testing/10-Business-Logic-Testing/05-Test_Number_of_Times_a_Function_Can_Be_Used_Limits/).

## 15. Designs that create a false sense of security

| Design | Why protection is insufficient | Remediation |
|---|---|---|
| Disabling the code-entry button for a few seconds | Clients can call the API directly | Enforce decisions on the server |
| Limiting only IP at the gateway | Cannot track subjects across IPs; risks blocking entire NATs | Add business identity and multi-layered signals |
| Incrementing count only on invalid codes | Valid codes go uncounted; concurrent requests lack outcomes yet | Grant attempts atomically prior to evaluation |
| Independent counter per cart | Creating new carts creates fresh budgets | Maintain account keys spanning carts |
| Dropping all limits on cache hits | Admission load, replay, and scope leakage risks remain | Retain request budgets and verify cache scope |
| Using `synchronized` or local memory for cluster-wide quotas | Coordinates only within one process | Use coordination mechanisms matching scope |
| Refunding attempts on any error | May refund already-executed work or refund multiple times | Define deterministic failures, unknown outcomes, and conservative accounting |
| Trusting validation result at checkout | Conditions and quotas can change | Re-check or validate active reservations upon finalization |
| Long-term campaign shutdown due to one abuser | Attackers can deprive genuine customers of benefits | Isolate risky subjects, protect capacity, and provide recovery paths |
| Removing limits when CAPTCHA is present | Verification step does not guarantee end-to-end flow limits | Retain budgets; bind proof to subject and action |

## 16. Design exercise

A store sells on web and mobile apps. Buyers can create multiple carts; private codes are usable by only one customer; campaigns have total quotas. The system runs three application instances sharing an order database.

Design the policy and processing flow with the following deliverables:

1. Clearly define requests, evaluation attempts, quotes, and benefit redemptions.
2. Choose account keys, supplementary signals, and how policy is shared between web and mobile.
3. Choose a rate-limiting algorithm and state the exact meaning of its burst or window.
4. Describe atomic decisions, reactions when the limiter store fails, and timeout recovery.
5. Specify the idempotency fingerprint, replayable result scope, and handling of matching keys with different payloads.
6. Identify the transaction or equivalent mechanism protecting cart authorization, price, quota, and redemptions at order finalization.
7. Write at least one concurrency scenario, one channel-switching scenario, and one check-then-modify-cart scenario.

A design meets requirements when it explains **where each evaluation draws budget from**, **which changes do not refresh budget**, and **what ensures benefits only finalize per rules**. Rate limiting reduces probing opportunities; object-level authorization, state checks, and transactions preserve discount integrity once a valid code is found.
