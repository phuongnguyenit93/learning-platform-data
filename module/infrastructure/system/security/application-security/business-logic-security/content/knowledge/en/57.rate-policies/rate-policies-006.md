# Rate policy disclosure

## 1. The Problem: What Does a Client Need to Know to Behave Properly?

In the **Rate Policies** chapter of business logic security, *rate policy disclosure* is deciding what information about rate-limiting policies is disclosed, to whom, through which channels, and with what precision. "Disclosure" here covers both intentional disclosure to support integration and unintended leakage through responses, headers, documentation, or support tools.

For example, a refund-creation API needs to help partners know when to retry. However, responses should not reveal how many refunds someone else's order has already had, which account is flagged for monitoring, or what risk score caused a request to be blocked.

Objectives of this lesson:

- Separate the public usage contract from internal anti-abuse decisions.
- Design useful limit responses that do not create channels to enumerate accounts, objects, or other tenants' activity.
- Tie disclosed information to object-level authorization, business state, transactions, and idempotency.
- Identify cases where a client is blocked correctly yet the system still leaks data or creates duplicate side effects.

Knowing public limits must never help users bypass authorization or break business rules. The system must remain secure even when partners know exactly how their granted limits work.

## 2. Distinguishing Three Information Layers

| Information Layer | Example | Purpose |
|---|---|---|
| Public policy contract | Up to 5 new refund creation commands in a sliding 60-second window per merchant | Helps partners design queues and estimate throughput |
| Limit state at response time | Must wait at least 12 seconds per blocking public limits | Guides throttling and retries |
| Internal enforcement and anti-abuse mechanics | Counter storage keys, account-linking signals, risk weights, investigation thresholds | Operations and preventing abuse |

Do not assume disclosing the first layer means disclosing all of the second and third layers.

In particular, distinguish between:

- **Rate limit:** limits on speed or count of operations over a time interval.
- **Business quota:** entitlement to use a business resource, such as granted promotional redemptions.
- **Business invariant:** a condition that must always hold, such as total refunded amount never exceeding paid amount.

A business quota can have a time cycle yet still require separate handling and messaging. Do not turn every exhausted entitlement, invalid state, or unauthorized error into "please wait and try again".

OWASP API6:2023 describes risks when sensitive business flows are automated and overused. Therefore, policies must derive from business harm, not solely from HTTP request counts. [OWASP API6:2023](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/)

### 2.1. Rate Limits Do Not Replace Business Controls

Suppose a merchant still has remaining allowance to submit refund creation commands. That does not mean the merchant may:

- Refund an order belonging to a different merchant.
- Refund an amount larger than the remaining refundable balance.
- Skip a mandatory approval step.
- Resend the same intent to create multiple refund transactions.

In design terms:

~~~text
New command may be admitted
    = valid authentication
    AND authorized to act on the exact object
    AND valid state transition
    AND business invariants preserved
    AND applicable limits permit admission
    AND intent has not already been executed
~~~

This is a logical conjunction of conditions, not a mandatory execution order. The system also needs a preliminary pre-authentication limiter to prevent resource exhaustion. Checks affecting correctness must be re-verified within appropriate concurrency boundaries.

## 3. Identifying Recipients and Permitted Visibility

### 3.1. Disclosure Matrix

| Information | Appropriate Recipient | Recommended Disclosure |
|---|---|---|
| General limits of public APIs or plans | Documentation readers | State scope, unit, time window, and burst if applicable |
| Custom contractual limits of a tenant | Members permitted to view contracts or administer that tenant | Authorization-checked API or admin portal |
| Remaining balance of a single credential | Principal authorized for that credential | Return only if useful and cannot infer other sensitive data |
| Remaining balance of a tenant-wide shared budget | Roles permitted to view shared usage | Can be aggregated or coarsened; do not assume every member may view it |
| Counters tied to arbitrary email, phone, or order | Callers without proven related authority | Do not disclose counts, keys, or existence status |
| Risk scores and fraud detection conditions | Authorized operations teams | Keep in internal audited channels |
| Redis keys, node names, service addresses, internal rule IDs | Necessary operational components | Exclude from external API contracts |

"Same tenant" is not sufficient to grant visibility into all tenant data. An employee handling only one subset of orders may not be authorized to see the entire company's refund traffic.

Rounding numbers does not automatically protect privacy. If someone repeatedly samples aggregate metrics, they can still infer colleagues' activity. When there is no clear usage reason, omitting the metric is usually safer to protect.

### 3.2. Indirect Signals Are Also Disclosure

Even when the response body holds no sensitive data, the system can leak via:

- `Retry-After` varying according to a target account's counter.
- Quota headers appearing only when an order actually exists.
- A distinct error code dedicated to fraud-flagged accounts.
- Observable response-time differences between existing and non-existing code paths.
- A "check limit" endpoint accepting arbitrary `tenantId`, `accountId`, or `email`.
- Debug content appended by a gateway after the application filtered the body.

Evaluate the final end-to-end response the caller receives, including gateways, proxies, SDKs, and UI.

### 3.3. Account Recovery Flow Example

An API accepts an email to send recovery instructions. If existing emails return "2 sends remaining" while non-existent emails omit that indicator, the API becomes an account-enumeration oracle.

An appropriate design may use the message:

> If the information matches an account, the system will process the request. Please wait before sending again.

Do not disclose the target email's counter to unauthenticated callers. If temporary throttling must be indicated, use only safe information about the caller's own scope or a public wait time independent of account existence. Inspect headers and processing-time branches as well; using the same message string alone is not enough to eliminate an enumeration oracle.

Per-recipient limiters can still exist on the server to mitigate email bombing. Keeping responses private does not replace policies preventing attackers from deliberately exhausting a victim's allowance.

## 4. A Rate Policy Contract Must Be Clear Enough

Saying "API is limited to 5 requests per minute" leaves room for conflicting interpretations. Partners need to know at least:

| Component | Questions It Must Answer |
|---|---|
| Operation | Applies to one endpoint, a group of endpoints, or an entire business intent? |
| Limited subject | By merchant, account, credential, or what combination? |
| Counting unit | One HTTP request, one item in a batch, or one newly admitted business command? |
| Time semantics | Fixed window, sliding window, or token refill mechanism? |
| Burst | Can traffic be bunched within a short interval? |
| Sharing scope | Does rotating API keys, sessions, or channels create a new budget? |
| Errors and retries | How are rejected requests, timeouts, and idempotency replays counted? |
| Multiple limits | How do short-term, long-term, and concurrency limits interact? |
| Returned info | Which fields are snapshots, which are hints, and which may be absent? |
| Changes | Where are policy versions and change-notification procedures documented? |

Do not publish an exact rule that the system cannot enforce. If limits synchronize lazily across regions, documentation must reflect actual guarantee levels. When a count is a hard business constraint, storage and coordination mechanisms strong enough to hold that constraint are required.

### 4.1. Illustrative Contract for Refund Creation

The numbers below are example assumptions, not recommended values for every system:

~~~text
Public policy: refund-create-v1
Operation: admit new refund creation command
Subject: authenticated merchant
Shared budget: all API keys and refund creation channels of the merchant
Limit: up to 5 newly admitted commands in a sliding 60-second window
Unit: one newly persisted refund creation intent

Invalid or unauthorized commands:
    do not consume new-creation allowance; still subject to ingress request limits.

Replay with same idempotency key and same payload:
    does not consume additional new-creation allowance; still subject to ingress request limits.

Same key with different payload:
    rejected due to idempotency conflict.

Admitted command that later fails at the payment provider:
    still counts as one admission.

Authorization and business state:
    checked independently of rate limits.
~~~

Per-merchant limits must not take an arbitrary `merchantId` from the request body. The merchant must be resolved from authenticated context and server-side delegation relationships. If rotating an API key yields a fresh budget while documentation promises sharing, the policy is enforced incorrectly.

If the API supports batches, define the unit and all-or-nothing versus partial-success semantics. A batch of 100 commands must not silently count as one unit if the policy intends to cap business intents.

## 5. Designing Responses Clients Can Use

### 5.1. Use Accurate HTTP Semantics

HTTP `429 Too Many Requests` indicates sending too many requests in a given amount of time. RFC 6585 allows including `Retry-After` and specifies that 429 responses must not be stored by caches. It does not mandate a single subject identification scheme or counting algorithm. [RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4)

Do not use 429 to mask every rejection reason:

| Scenario | Handling in the Example Contract |
|---|---|
| Exceeded command admission rate | 429 and safe wait info if determinable |
| Unauthorized for the order | Response per authorization contract; may hide object existence |
| Order not approved or no refundable balance left | Documented domain error, such as 409 in this API |
| Same idempotency key with different payload | Idempotency conflict, such as 409 |
| Limiter service or infrastructure unavailable | Appropriate availability error, such as 503 when semantically fitting |

These business error codes are illustrative contract choices. In particular, infrastructure failures do not prove the caller exceeded limits.

### 5.2. Minimal Public Response

For a published refund policy where the caller is permitted to know:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 12

{
  "code": "RATE_LIMITED",
  "message": "Refund creation request frequency temporarily exceeded.",
  "policy": "refund-create-v1",
  "retryAfterSeconds": 12,
  "requestId": "req-example-7f2a"
}
~~~

`policy` and `retryAfterSeconds` in the body are example application contract fields. They are not mandatory HTTP JSON fields. `requestId` is a server-generated correlation ID containing no identity, risk score, or infrastructure layout.

`Retry-After` may be an HTTP-date or a non-negative integer denoting seconds to wait. The value `12` above is seconds, not milliseconds or a Unix timestamp. [RFC 9110, Section 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3)

Do not include in responses:

~~~json
{
  "storageKey": "rate:merchant:internal-42:refund",
  "riskScore": 0.93,
  "internalRule": "linked-accounts-review",
  "relatedAccountCount": 7
}
~~~

Returning data like the above is still a leak even when the caller genuinely is rate-limited and the HTTP status is accurate.

For sensitive anti-abuse decisions, return only a stable code and generic support guidance, omitting internal policy details and sensitive wait durations. Do not state "waiting exactly 12 seconds will succeed" when the decision also depends on a risk review or approval with no known completion time.

### 5.3. Do Not Turn Snapshots into Promises

If disclosing remaining allowance, specify clearly:

- Which scope this count covers and when it was observed.
- Whether the current command has already been deducted.
- Whether it is shared with other processes or credentials.
- Whether the number is exact or an estimate.
- That this value does not reserve capacity or guarantee the next request will succeed.

For example, two workers both read one remaining slot. Only atomic server-side admission decides which worker gets that slot. Clients must not treat headers as proof of authorization to create a transaction.

Do not return negative numbers to expose confusing technical states. If there is no sufficiently clear or safe way to compute an optional metric, omit it rather than fabricating a number.

If using rate-limit headers beyond `Retry-After`, choose and document a concrete contract: field names, syntax, units, scope, and representation of multiple policies. Do not assume gateways using similar header names share the same semantics.

### 5.4. Caching, CORS, and Response Consistency

For caller-specific limit data, the example design sets `Cache-Control: no-store` and verifies CDNs/gateways do not cache or reuse responses across principals. For 429 specifically, non-cacheability is also explicitly stated in RFC 6585. [RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4)

If browser apps need to read `Retry-After` from cross-origin responses, CORS configuration must permit the right origin and expose necessary headers, such as:

~~~http
Access-Control-Expose-Headers: Retry-After
~~~

Exposing headers enables JavaScript readability; it does not replace authentication or authorization. Also check that gateways do not inject debug headers or overwrite wait times with information from a different policy.

## 6. Multiple Limits and Wait-Time Semantics

A command can simultaneously be subject to user, merchant, and operation limits. When all limits must hold, the earliest time to clear all blocking public limits derives from the slowest-recovering limit.

Example at the same instant:

~~~text
Public limit A: can admit after 8 seconds.
Public limit B: can admit after 35 seconds.

Minimum wait across both limits: max(8, 35) = 35 seconds.
~~~

The result is valid only as of the current state and assuming no other traffic spends budget. It is not a guarantee of admission after 35 seconds.

Also distinguish:

- **Fixed window:** may have a server-scheduled new window reset point.
- **Sliding window:** old commands age out gradually; there is not necessarily a single "reset everything" moment.
- **Token bucket:** having enough tokens for one new command does not mean the bucket is full.
- **Concurrency limit:** when a slot frees up depends on other commands finishing; it may be unpredictable.

When commands are weighted, wait times must account for the full cost of that command. If cost exceeds maximum capacity, waiting longer will not solve it; return the appropriate contract error instead of advising endless retries.

Do not compute a combined wait time that inadvertently reveals another account's secret counter. When no estimate is both accurate and safe, omit `Retry-After` and return general throttling guidance per contract. If rounding wait times to reduce granularity, round up so clients are not actively guided to retry too early.

## 7. Separating Internal Decisions from Disclosable Data

A dangerous pattern is serializing the rate limiter's internal decision object directly. That object can hold counter keys, internal rules, and investigative metadata.

Use an explicit mapping step to a public DTO, taking only permitted fields. The Java 17 example below only illustrates a response builder for the refund API; it is not an implementation of the limiter or transaction:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

final class RefundRateDisclosure {
    // Created AFTER evaluating view permissions for each type of information.
    record PublicAdvice(
            boolean discloseRefundPolicy,
            Long safeRetryAfterSeconds) {

        PublicAdvice {
            if (safeRetryAfterSeconds != null
                    && safeRetryAfterSeconds < 0) {
                throw new IllegalArgumentException("Negative retry delay");
            }
        }
    }

    record ErrorBody(
            String code,
            String message,
            String policy,
            Long retryAfterSeconds,
            String requestId) {}

    record Rejection(
            int status,
            Map<String, String> headers,
            ErrorBody body) {}

    static Rejection rejected(PublicAdvice advice, String requestId) {
        var headers = new LinkedHashMap<String, String>();
        headers.put("Cache-Control", "no-store");
        headers.put("Content-Type", "application/json");

        Long wait = advice.safeRetryAfterSeconds();
        if (wait != null) {
            headers.put("Retry-After", Long.toString(wait));
        }

        String policy = advice.discloseRefundPolicy()
                ? "refund-create-v1"
                : null;

        var body = new ErrorBody(
                "RATE_LIMITED",
                "Unable to admit request right now. Please try again later.",
                policy,
                wait,
                requestId);

        return new Rejection(429, Map.copyOf(headers), body);
    }
}
~~~

Key boundaries in this example:

1. `PublicAdvice` holds only results whose disclosure permission has already been verified. Never pass counter-store objects directly to a serializer.
2. Permission to view the policy name and permission to view wait time are evaluated separately. A public limit does not automatically make all state details public.
3. The HTTP layer should be configured to omit `null` optional fields if the contract requires those fields to be absent.
4. `requestId` must be server-managed. Never reflect an arbitrary caller-supplied header verbatim.
5. This builder is strictly for rate-limit decisions. Authorization, state machine, and availability errors follow their own contracts.

If customer support is needed, use `requestId` to retrieve detailed reasons in an authorization-checked internal system. A support code is not automatic access to every related record.

## 8. Tying Disclosure to Transactions and Idempotency

### 8.1. Reference Processing Flow

~~~mermaid
flowchart TD
    A[Incoming request] --> B[Preliminary request limit]
    B --> C[Authenticate and identify principal]
    C --> D[Check object-level authorization]
    D --> E[Read or safely claim idempotency]
    E --> F{Intent already exists?}
    F -->|Yes| G[Check payload and permission to read result]
    G --> H[Return stored result or in-progress status]
    F -->|No| I[Re-check authorization and invariants on write]
    I --> J[Atomic admission with quota and idempotency]
    J -->|Rate-limited| K[Map permitted public information]
    K --> L[429 response]
    J -->|Succeeded| M[Save command and outbox]
    M --> N[Worker handles side effects]
~~~

This diagram omits error branches to clarify relationships. Claiming idempotency must be safe under concurrent arrival; never implement it as read "not found" then write without a unique constraint or equivalent coordination.

In the refund contract above, one option is keeping idempotency records, admission count ledger, and refund commands in the same database. The admission transaction must coordinate per-merchant access so sliding-window counting and appending a new entry cannot be overrun by concurrent writes. Simply running `COUNT` then `INSERT` under ordinary isolation levels does not guarantee this.

Admitted commands, recorded counts, and saved outbox entries must have clear commit semantics. Workers reading the outbox must not trigger a second external refund when redelivering an event.

If ingress limiting sits in Redis while refund transactions live in SQL, SQL `@Transactional` does not automatically wrap Redis. Clarify that Redis limits attempts while business admission quota lives elsewhere. If quota genuinely must reside in another store, design reservations, confirmations, expirations, reconciliation, and mid-flight failures before publishing counting semantics.

### 8.2. Retries Must Not Create Extra Intents

Suppose a client sends a command with an idempotency key, the server commits, and the response is lost. Retrying with the same key and payload must find the old intent without creating a new refund command or consuming an additional creation slot under the example contract.

However:

- Replays remain subject to ingress request-protection limits to prevent resource exhaustion.
- Idempotency keys must be scoped by principal and operation; never use global system-wide keys that bypass ownership.
- Return stored results only after verifying the caller still has permission to view that result.
- Same key with a different payload must be detected.
- Key retention duration and post-expiration handling must be published.
- For refunds, business constraints and durable reconciliation are needed to handle resends after key retention expires; do not rely solely on a cache TTL.

If a request receives 429 before being admitted, the contract must specify the idempotency state so subsequent retries can progress. Never persist a transient 429 as a permanent result that blocks the same key forever.

### 8.3. Money and Approval Rules Still Hold

Even when limits allow, the admission transaction must protect relevant state:

~~~text
Order belongs to the acting merchant.
Command is approved if the workflow requires it.
Refund amount is server-determined and validated.
Already-refunded + currently-reserved for new commands <= refundable balance.
Each intent produces at most one business side effect.
~~~

Amounts reserved for pending commands matter too. If you only sum completed refunds, two concurrent pending commands can both be admitted and later exceed total refundable funds.

Hiding remaining count does not fix that bug. Rate limiting does not fix that bug either.

## 9. Bounded Client Retry Guidance

A good contract comes with clear client behavior:

1. On 429, read published wait durations if present and throttle queues according to the exact shared budget scope.
2. Use bounded backoff plus jitter so multiple workers do not wake up simultaneously.
3. If `Retry-After` is present, do not shorten that wait. If waiting exceeds the operation's deadline, stop or route into an appropriate deferral workflow.
4. Keep the same idempotency key for the same intent. Do not generate a new key just to evade the previous response.
5. Do not endlessly retry authorization, payload, or business-state errors.
6. After timeouts or connection errors, query status or retry per the idempotency contract; do not assume the transaction never happened.
7. Enforce an overall deadline, maximum attempts, and user-facing error reporting.

An illustrative wait formula when a safe hint is provided:

~~~text
delay = max(serverDelay, clientBackoff) + positiveJitter
~~~

Here `positiveJitter` is a non-negative random offset. When the server gives no wait time, the client uses documented backoff. This formula does not allow exceeding deadlines indefinitely or skipping verification of an operation that may have committed.

## 10. Essential Test Scenarios

Tests must verify what was rejected, what was disclosed, and what side effects occurred. The table below presents lesson test scenarios, not test results from a specific implementation.

| Scenario | What to Verify |
|---|---|
| Caller swaps `merchantId` in body | Cannot change the rate-limited subject or order permissions |
| Rotating API keys within same merchant | Does not receive a new budget when the contract specifies sharing |
| Querying unauthorized order vs. non-existent order | No headers or body leak counts, states, or existence outside the contract |
| Email enumeration on account recovery API | Cannot distinguish accounts via counters, headers, or observable branches |
| Member without permission to view aggregate usage | Does not receive tenant-wide shared quota snapshots |
| Two commands arrive with one slot remaining | At most one new command is admitted under hard quota |
| Two refund commands with different keys arrive together | Total refunded plus reserved does not exceed valid balance |
| Replaying same key and payload after timeout | No extra command, no extra side effect, no extra creation slot spent |
| Replaying same key with different payload | Conflict response; does not mistakenly return old result |
| Rotating keys continuously or sending large batches | Does not bypass invariants or policy counting units |
| One limit recovers in 8s, another in 35s | Does not advertise 8s as sufficient for both |
| Sensitive internal rule triggers | Does not leak rule ID, risk score, or linked account status |
| Gateway or limiter fails | Does not misclassify as caller rate exhaustion; does not fabricate snapshots |
| CDN, gateway, and browser all involved | No cross-caller limit data sharing; final headers are consistent |
| Policy version transition | Documentation, enforcement config, policy codes, and SDK agree |

In concurrency tests, inspect actually committed commands and side effects rather than only counting HTTP 200 or 429 responses. In disclosure tests, capture status, headers, body, and repeatable timing differences.

Tests generating load or business side effects must run in a controlled test environment with synthetic data and bounded budgets.

## 11. Operations and Policy Changes

### 11.1. Documentation, API, and Support Must Align

Name public versions stably, such as `refund-create-v1`. This ID describes the external contract, not internal rule names. Anti-abuse policies can evolve without publishing detailed detection structures.

Documentation should explain that complying with rate limits does not grant permission to bypass other security and business conditions. Moreover, changing customer-committed limits must go through contractual change management and proper notice.

A change rollout process may include:

1. Assessing impact on active clients and affected business flows.
2. Synchronizing documentation, configuration, responses, and SDKs.
3. Observing decisions in shadow/non-blocking mode when appropriate.
4. Rolling out in cohorts, monitoring 429 and retry rates.
5. Having a rollback plan if false-positive blocks are detected.

Adding emergency rules must not cause responses to accidentally expose fraud classifications or encourage aggressive client retry loops.

### 11.2. Detailed Logs Belong in the Right Channel

Internal logs may capture policy code, applied scope, decision, cause, config version, and request ID for investigation needs. Restrict access and retention; avoid logging tokens, secret keys, full idempotency keys, or unnecessary personal data.

Do not log a detailed internal reason and pass it verbatim to a public support API. Support tools must also verify that staff are querying tenants and transactions they are authorized to view.

Metrics should distinguish public limit rejections, anti-abuse blocks, backend errors, and business errors. Do not put emails, phone numbers, or individual object IDs into unbounded metric labels.

## 12. Takeaways for Designing Rate Policy Disclosure

Public policies must be clear enough for legitimate users to pace traffic, understand counted units, and handle retries. Runtime state should be returned only when the recipient is authorized to know it and when its meaning is accurate enough to act on.

Internal anti-abuse mechanisms need separate observability channels. Keeping sensitive thresholds private is an information-control choice, not the sole foundation of security.

For the refund API in this lesson, the design achieves its goal when merchants know how to integrate properly, cannot probe unauthorized data, and even with full knowledge of the limits cannot skip approvals, tamper with amounts, exceed refundable totals, or create duplicate side effects.
