# Coupon brute force defense

In the **Coupons** chapter, brute force is the automated trial of many codes to find one that exists, holds value, or can be redeemed for a transaction. Each individual request may be syntactically valid and pass through a legitimate API, yet the request stream discloses entitlements or drains budget outside policy.

Defending against this problem requires multiple layers: unpredictable secret codes, attempt limits, responses that do not act as a code-validation oracle, object-level authorization, and atomic redemption. A CAPTCHA or a standalone per-IP counter does not adequately protect business invariants.

This lesson uses assumed policies and figures for illustration. Code lengths, limits, and error handling must be chosen based on benefit value, lifetime, recipient population, and legitimate system traffic.

After this lesson, you should be able to:

- Distinguish public coupons, secret coupons, and account-bound promotional entitlements.
- Estimate the risk of guessing a valid code within the active code pool.
- Design attempt limits that hold across sessions, accounts, APIs, and instances.
- Prevent error responses, timing, and secondary endpoints from leaking valid codes.
- Combine anti-guessing defenses with transactions, state machines, and idempotency at redemption.
- Build test cases and operational telemetry for distributed guessing behavior.

## 1. Which codes require secrecy, and which rights must be checked?

Not every coupon should be unpredictable.

| Type | Illustrative meaning | Primary protection boundary |
| --- | --- | --- |
| Public campaign code | `SUMMER10` advertised to all eligible customers | Eligibility, per-customer limits, budget, and duplicate prevention |
| Recipient-bound personal code | Support code usable only by account A | Secrecy of the code combined with A's authorization |
| Transferable bearer code | Anyone holding the valid code may redeem per policy | Unpredictability, delivery-channel protection, expiration, and single-use redemption |
| Internal reference ID | `couponId` used by staff lookups | Object access authorization; an ID must never turn into a discount entitlement |

Public codes derive no security from unpredictability: users are meant to know them. If a campaign targets only new customers, the server must still verify that condition.

For account-bound personal codes, knowing the code is insufficient to use it. The entitlement record must confirm the exact recipient and tenant. Never treat an unguessable `couponId` or secret code string as a substitute for authorization checks.

For true bearer codes, exposing the code string exposes the right to redeem. Design lifecycle and protections accordingly. Never mechanically apply a coupon model to gift cards or monetary balances if those objects carry distinct financial and transfer rules.

OWASP WSTG defines specific tests for discount codes: whether codes are predictable, whether additional codes can be discovered by incrementing numbers, and whether anti-brute-force controls exist. [OWASP WSTG — Payment Functionality](https://wstg.owasp.org/latest/4-Web_Application_Security_Testing/10-Business_Logic/10-Payment_Functionality/).

## 2. What surfaces can an attacker exploit to guess codes?

A system often has multiple paths checking the same coupon entitlement:

~~~text
POST /coupon-checks
POST /carts/{id}/coupons
POST /checkout
POST /mobile/coupon-preview
GraphQL query or mutation
Customer support API
Partner code-check API
~~~

Limiting only the first endpoint does not stop switching to another endpoint.

Consider:

- **Fast guessing:** many different codes within a short window.
- **Slow, distributed guessing:** many accounts or network origins, each trying only a few codes.
- **One request, many attempts:** `couponCodes` arrays, GraphQL aliases, or batch endpoints.
- **Response oracle:** nonexistent, expired, and another user's code return distinct errors.
- **Price oracle:** order total changes on one rejection branch despite identical generic messages.
- **ID bypass:** an endpoint accepts `couponId` while skipping code-string verification or recipient checks.
- **Operational leaks:** logs, analytics, URLs, debug errors, exports, or support tools.
- **Resource exhaustion:** forcing database lookups, risk-engine calls, or unbounded limiter key creation.

Also distinguish two problems:

~~~text
Code guessing:
  Finding a meaningful or usable code string.

Out-of-policy code reuse:
  Knowing a code but using it with the wrong person, multiple times, or over budget.
~~~

High-entropy codes stop random guessing but do not prevent sharing a known code. Rate limits curb attempt counts but do not protect single-use semantics under concurrent requests.

## 3. Estimating risk by code space and active codes

### 3.1. Visual length is not entropy

If the secret part has `L` characters chosen independently and uniformly from an alphabet of `A` characters:

~~~text
N = A^L
H = L × log2(A) bits
~~~

Where `N` is the number of possible strings and `H` is ideal entropy.

| Truly random portion | Code space | Ideal entropy |
| --- | --- | ---: |
| 8 digits | `10^8` | About 26.6 bits |
| 10 digits | `10^10` | About 33.2 bits |
| 16 chars from 32-char alphabet | `32^16` | 80 bits |
| 20 chars from 32-char alphabet | `32^20` | 100 bits |

Fixed characters, such as a `VIP-` prefix or campaign name, add zero entropy. Check characters derived from the remaining characters also add no secrecy.

If codes come from sequential IDs, timestamps, or a predictably seeded PRNG, you cannot use ideal random-string entropy formulas to claim safety.

### 3.2. Guessing “any valid code” vs. guessing a specific code

Let:

- `N`: total possible strings.
- `M`: number of codes capable of producing a useful outcome for the guesser within the target scope.
- `q`: number of attempts actually reaching the lookup step while codes remain valid.

For independent random guesses with replacement:

~~~text
P(finding at least one useful code)
  = 1 - (1 - M/N)^q

When M × q / N is very small:
  P ≈ M × q / N
~~~

This is a simplified calculation model that excludes leaked codes, predictable generation, or side-channel feedback. For non-repeating guesses, the exact formula differs, yet the target code pool `M` must still be accounted for.

For example, suppose 100,000 useful codes exist in an 8-digit space:

~~~text
N = 100,000,000
M = 100,000
q = 1,000

P = 1 - (1 - 0.001)^1,000
  ≈ 63.2%
~~~

One thousand attempts need not find a specific recipient's code; hitting any valuable code suffices. This is why a seemingly large space becomes risky when issuing many short codes.

If replaced with 20 uniform characters from a 32-character alphabet:

~~~text
N = 2^100 ≈ 1.27 × 10^30
M = 100,000
q = 1,000,000

P ≈ 7.9 × 10^-20
~~~

This number only describes random guessing risk within the model. It does not prove distribution channels, storage, recipient authorization, or redemption are secure.

### 3.3. `q` must span the entire access surface

Do not define `q` as “requests per IP” if a guesser can:

- Rotate IPs.
- Register new accounts.
- Reset cookies or sessions.
- Submit batches of multiple codes.
- Switch to mobile or partner APIs.
- Probe continuously over many days.

When codes are bound to a specific recipient, `M` for that account's ability to redeem can be far smaller than total system codes. Still, an endpoint can leak the existence of other users' codes if responses differ.

Separate **information disclosure risk** from **benefit redemption risk** when evaluating `M`.

## 4. Illustrative policy used in this lesson

Consider a program giving 100,000 VND off orders with eligible items of at least 1,000,000 VND:

| Item | Illustrative policy |
| --- | --- |
| Personal code | 20 characters from a 32-character alphabet, CSPRNG-generated |
| Recipient | Bound to one authenticated account in the right tenant |
| Expiration | Expires after 14 days or when revoked per policy |
| Usage count | Once for this promotional entitlement |
| Lookup | No public endpoint checking existence of personal codes |
| Account limit | Max 6 new code checks in any 10 minutes and 30 checks in any 24 hours |
| Batching | Each check operation takes only one code; other channels share the total codes evaluated limit |
| Preview checks | Do not reserve budget and do not mark as used |
| Redeem | Atomically holds entitlement, budget, and order snapshot |
| Public notice | Unavailable code cases share the same public error category |
| Limiter failure | Pause personal code checks per contract; never open unlimited checks |

The numbers 6 and 30 exist solely to clarify design and testing. They are not universal recommendations for all websites. Tune them using legitimate user data, risk, code value, and support capacity for false positives.

Per-account limits alone cannot stop mass fake accounts. Add system-wide, network-source, behavioral, and account-creation controls while preserving recipient authorization checks.

## 5. Generating unpredictable codes and canonicalizing consistently

### 5.1. Java example for generating the secret portion

The character set below excludes `0`, `1`, `I`, and `O` to reduce entry confusion, leaving 32 characters:

~~~java
import java.security.SecureRandom;

final class CouponCodeGenerator {
    private static final char[] ALPHABET =
            "ABCDEFGHJKLMNPQRSTUVWXYZ23456789".toCharArray();

    private static final SecureRandom RNG = new SecureRandom();
    private static final int LENGTH = 20;

    static String generateCanonicalCode() {
        char[] code = new char[LENGTH];

        for (int i = 0; i < code.length; i++) {
            code[i] = ALPHABET[RNG.nextInt(ALPHABET.length)];
        }

        return new String(code);
    }
}
~~~

`SecureRandom` provides a cryptographically strong random number generator; `nextInt(bound)` selects an index within the alphabet range. Never seed manually with timestamps or use `Random` for secrets. [Java SE — SecureRandom](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SecureRandom.html), [Java SE — Random.nextInt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Random.html#nextInt(int)).

Never take modulo over an arbitrary byte source without proving uniform distribution. Never truncate an encoding of a low-entropy value and treat it as equivalent to a 100-bit string.

When persisting, still enforce an appropriate unique constraint and handle collisions by regenerating. Low collision probability does not replace uniqueness checks.

### 5.2. Distinguishing display format from canonical value

Codes may be formatted in four groups of 5 characters for readability. Separators do not contribute to entropy.

Canonicalization policy must match across every endpoint:

1. Bound input size before deep processing.
2. Accept only the published ASCII format.
3. If lowercase is allowed, convert using locale-independent rules.
4. Strip only whitespace or separators permitted by contract.
5. Verify exactly 20 alphabet characters remain after canonicalization.
6. Use the exact canonical value for lookups, fingerprints, and idempotency checks.

Never silently auto-correct arbitrary lookalike characters, strip odd Unicode characters, or accept multiple unspecified encodings. Differing canonicalization across endpoints can cause one code to count as multiple intents or slip through an unguarded path.

Rejecting invalid syntax faster than valid syntax can be acceptable when syntax rules are public. What must be avoided is leaking the **existence or value** of a syntactically valid code.

## 6. Storing and distributing without leaking secrets

### 6.1. Plaintext storage is not required by default

For codes needing only one-way verification, store a keyed fingerprint:

~~~text
lookupDigest = HMAC(
  K_lookup,
  encode("coupon-lookup:v1", tenantId, canonicalCode)
)
~~~

`encode` must be unambiguously structured, such as length-prefixed field encoding. Never concatenate strings arbitrarily so two different field tuples produce the same message.

The record may include:

~~~text
couponId
tenantId
lookupKeyId
lookupDigest
recipientId
campaignId
benefitEntitlementId
issuedAt
expiresAt
state
reservationId
redeemedOrderId
~~~

The HMAC key is protected separately from the coupon database. This design reduces offline candidate testing if a database dump leaks while the key stays protected.

Do not claim HMAC fixes weak codes against online attacks. The endpoint remains a candidate-testing surface without additional defensive layers. If both the key and database leak, assess the incident according to actual exposure.

If plaintext must be re-sent to the recipient, design separate encrypted storage and access controls. Never reuse the same key across lookup, encryption, and logging.

### 6.2. Lookup keys and tenants are part of scope

Lookups must bind to the right tenant and verify the recipient from server data. Never let a user swap `tenantId` in the body to probe another tenant.

If supporting key rotation, bound the number of active key versions checked and define a migration or code-reissuance plan. Never iterate over an unbounded set of old keys per request.

Rotating storage keys does not make an already-leaked code secret again. Once plaintext codes leak, revoke and reissue per policy while preserving accurate redemption history.

### 6.3. Preventing side-channel exposure

- Send codes in the request body over protected connections; avoid placing personal codes in query URLs that land in history and logs.
- Never send verbatim codes to analytics or session-replay tools.
- Never return code lists by prefix to unauthorized users.
- Never embed multiple customers' personal codes in HTML or client payloads.
- Support tools should mask codes, showing only what is necessary; unmasking full codes requires explicit permissions and auditing if business allows.
- Issuance or resend endpoints also need rate limits and authorization to avoid leaks or spam.

Strong random codes cannot help if an entire batch is exposed through a public lookup endpoint.

## 7. Do not turn responses into a code-confirmation oracle

### 7.1. Distinct responses can disclose information step by step

A guessable API might return:

~~~text
NOT_FOUND          → string does not exist
EXPIRED            → code exists but expired
ALREADY_USED       → code exists and once held value
WRONG_CUSTOMER     → code exists but belongs to someone else
MIN_SPEND_NOT_MET  → code works if cart spend increases
~~~

These reasons are valuable for internal investigations, yet should not always be exposed to callers who have not proven entitlement to the code.

For personal codes, the example policy uses one public error category for nonexistent, expired, already used, revoked, or another user's code:

~~~http
HTTP/1.1 422 Unprocessable Content
Cache-Control: no-store
Content-Type: application/json

{
  "code": "COUPON_UNAVAILABLE",
  "message": "This code cannot be applied to the current transaction."
}
~~~

HTTP 422 here is an API contract choice. The security point is ensuring rejection branches do not become distinct signals about code existence, not forcing every system to pick the exact same status code.

Detailed conditions can be explained to the rightful owner after verifying authorization and when policy permits. For example, an account granted a code may view that code's minimum spend requirement. Never expose the same detail to any arbitrary account just because they typed a string.

### 7.2. Inspect every returned field, not just the message text

Even with identical messages, these fields can create an oracle:

- `couponId` or `campaignId` appearing only when the code exists.
- Discount value, expiration date, or recipient name.
- Totals or fee lines changing on one rejected branch.
- Headers, status codes, body sizes, and debug metadata.
- A secondary endpoint returning “code already used” instead of the generic error.
- GraphQL returning errors with different paths or types.

Never echo the raw code string in error messages. Never place personal code check results into a shared cache lacking partitioning by permission, tenant, and transaction context.

### 7.3. Timing must be evaluated across the execution path

If nonexistent codes return immediately while existing codes call multiple downstream services before failing, a guesser can harvest timing signals despite identical messages.

Recommended practices:

- Use a structurally similar lookup path for all syntactically valid codes.
- Fold recipient and scope checks into the lookup or rejection handling design.
- Avoid returning detailed rejection branches early before authorization checks.
- Never include internal processing durations or cache-hit flags in public responses.
- Measure latency distributions across rejection categories in test environments.

Never promise “exact constant time” over a network. Adding a fixed sleep does not guarantee timing protection and holds resources longer under attack. Proper cryptographic comparison alone does not make an entire HTTP path constant time.

## 8. Designing multi-dimensional attempt limits

### 8.1. Defining the counted unit

Distinguish:

| Budget type | Counted unit | Goal |
| --- | --- | --- |
| Request admission | Requests or processing cost | Stop floods, including retries and malformed payloads |
| Candidate lookup | Each accepted new code-check operation | Bound code-guessing opportunities |
| Risk signals | Error counts, distinct codes, distributed patterns | Trigger step-up controls or investigation |
| Redemption quota | Held or consumed entitlements | Protect business limits and budget |

Under this lesson's policy, “a new check” is a new operation capable of looking up a code. You do not need an unbounded set storing every previously tried code to count unique codes.

A retry positively identified by the server via identical key and payload can return the cached result without performing a new lookup. It still remains subject to request limits so it cannot be abused for unlimited CPU or data reads.

The same code submitted as a new operation may still consume a check permit. Never let the client declare `isRetry = true` to bypass counting.

### 8.2. Dimensions to coordinate

| Dimension | Value | Limitation to remember |
| --- | --- | --- |
| Authenticated account | Hard to reset merely by clearing cookies | Can be bypassed via mass fake accounts |
| Session | Controls short-lived flows | Can be recreated; not a durable identity |
| IP or network origin | Protects infrastructure and spots anomalies | Shared NAT; guessers can distribute |
| Device or behavioral signals | Assists risk scoring | Can be altered or spoofed; never sole proof |
| Tenant and operation family | Caps total code-related traffic | Needs adequate headroom to avoid broad false blocks |
| Campaign in valid context | Protects a campaign's check budget | Must not leak code existence to create an oracle |
| Service-wide | Protects shared resources | Does not replace per-caller controls |

Campaign context used before lookup must be server-known valid data from the flow, not an arbitrary `campaignId` allowing the caller to pick an empty bucket. When the code's campaign is unknown prior to lookup, still enforce available bounds like account, tenant, and operation family beforehand.

Never hard-lock a coupon merely because strangers guessed it. If an attacker can lock someone else's code, the anti-guessing control becomes a denial-of-service vector.

### 8.3. IP-based limits require trusted sources

Behind a reverse proxy, extract forwarded IP data only from configured trusted proxy hops. Never directly trust a self-reported `X-Forwarded-For` header as a limiter identity.

Never lock out every customer behind a shared IP over a few typos. Combine request thresholds protecting infrastructure with risk signals, challenges, or per-account cooldowns.

Decisions based on device, network region, or behavior should be evaluated for false positives. They are supporting signals, not coupon entitlements.

### 8.4. Count before lookup and do not reset based on outcome

A lookup permit must be acquired before looking up the code. If incrementing counters only after learning a code is wrong:

- Parallel requests can all slip past the limit simultaneously.
- A valid code can leak a signal via remaining attempt counts.
- Error or timeout branches can be abused to avoid counting.
- Guessers can exploit endpoints that classify outcomes differently to dodge failure counters.

The example policy counts every accepted new lookup, whether valid or unavailable. Separate failure counters can feed risk scoring without replacing the hard budget.

Never reset the counter to 0 upon seeing a valid code. If a public code resets failures, an attacker will interleave it between guesses.

## 9. Limiters must remain accurate across multiple instances

### 9.1. Read-then-write counters fail under concurrency

~~~text
Request A reads used = 5, limit = 6
Request B reads used = 5, limit = 6
A is allowed and writes 6
B is allowed and writes 6
~~~

Two new attempts slipped through despite only one slot remaining.

Checking and consuming a permit must be atomic in a shared state store or an equivalently proven mechanism. Per-instance in-memory counters multiply limits by instance count and reset on every deployment.

### 9.2. Choosing an algorithm matching policy semantics

“6 attempts in any 10 minutes” differs from a token bucket with capacity 6 refilling continuously:

- Simple fixed windows allow bursts across boundary edges.
- Exact sliding windows directly express limits over any 10-minute span.
- Token buckets model rate and burst, not automatically matching rolling window rules.

This example uses an exact rolling window. Timestamps use the limiter's authoritative clock, never request timestamps.

Contract pseudocode:

~~~text
tryAdmitLookup(account, tenant, operation, authoritativeNow):
    execute atomically across the quotas requiring protection

    evict entries outside each rolling window
    check account 10-minute and 24-hour quotas
    check other mandatory quotas

    if any quota is exhausted:
        return DENY and appropriate retry-after timestamp

    record one consumption across applicable quotas
    return ALLOW
~~~

If quotas span multiple stores without joint atomic updates, design coordination and bound potential overshoot. Conservatively consuming one token before rejecting on another can cause premature blocks; verifying individual stores independently does not prove the whole system cannot exceed limits.

Never automatically refund permits on every database error. Uncontrolled token refunds create an uncounted bypass path. Define an explicit retry and cost-accounting contract.

### 9.3. Bounding cardinality and resource usage

Never create a long-lived limiter key for every arbitrary coupon string submitted by strangers. HMACing that string hides plaintext without reducing key count.

Enforce:

- Maximum body size, field count, and code count.
- Request limits prior to expensive state-creating steps.
- Buckets keyed primarily by controlled identities or scopes.
- TTLs for counters, challenges, and idempotency records.
- Caps on keys or records creatable per caller.
- Monitoring and backpressure when limiter storage nears capacity.

Also never attach raw codes or individual code fingerprints as metric labels with unbounded cardinality.

### 9.4. Defining degradation behavior

For valuable personal codes, the example policy pauses lookups when authoritative quota checks are unavailable. Non-coupon cart features can continue per their contracts.

Never fall back to “allow 6 attempts per instance” while still claiming global limits hold. Any local fallback must document actual effective limits, duration, and transition conditions.

Infrastructure overload responses need not be 429: distinguish callers exhausting their quota from temporary service unavailability. Never use overload errors to signal whether a code is invalid.

## 10. Controlled code-validation pipeline

~~~mermaid
flowchart TD
    A[Request] --> B[Request rate and payload size limits]
    B --> C[Authenticate and verify cart authorization]
    C --> D[Validate syntax and canonicalize single code]
    D --> E[Identify retry via key and payload]
    E --> F{Valid stored result exists?}
    F -->|Yes| G[Return authorized result]
    F -->|No| H[Risk check and challenge if needed]
    H --> I[Atomically acquire lookup permit]
    I --> J{Permitted?}
    J -->|No| K[Reject prior to code lookup]
    J -->|Yes| L[Lookup scoped to tenant and recipient]
    L --> M[Verify validity and transaction conditions]
    M --> N[Persist preview result and internal trace]
    N --> O[Return contract response]
~~~

Key invariants to maintain:

1. Verify cart authorization before returning pricing outputs.
2. Never trust `customerId`, `role`, or `isVip` from the client as authoritative.
3. Never look up every element of a batch while counting only one request.
4. Every endpoint accepting a new code string must traverse the same admission policy.
5. Internal errors are logged enough for investigation without exposing personal code existence.
6. Preview checks neither consume the coupon nor hold budget.
7. At order confirmation, re-check conditions that may have changed.

### 10.1. Idempotency is not a limit-bypass ticket

A validation request may send:

~~~http
POST /carts/cart-42/coupon-checks
Idempotency-Key: coupon-check-42
Content-Type: application/json

{
  "expectedCartVersion": 7,
  "couponCode": "<user-entered personal code>"
}
~~~

Server-computed payload fingerprints must bind at least to:

~~~text
tenant
actor
operation type
cartId and cartVersion
fingerprint of canonical code
inputs affecting check conditions
~~~

Same key with a changed code or cart must be rejected as a conflict before lookup, never treated as a quota-exempt retry.

Same key and completed payload may return the cached result after permission checks. Still, a cached preview result does not prove the code remains valid at commit time. Checkout must still verify required state and versions.

While a request is in flight, never let a duplicate request run a second lookup concurrently. The contract may return an in-progress status or wait within bounded resource limits.

### 10.2. Quota-exhausted responses

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
Cache-Control: no-store
Content-Type: application/json

{
  "code": "COUPON_CHECK_LIMIT_REACHED",
  "message": "You have checked codes too many times. Please try again later."
}
~~~

RFC 6585 defines 429 for excessive requests in a given time and permits `Retry-After`. The standard does not choose identities or counting algorithms for applications. [RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

`Retry-After` values should reflect policy and quota state. Never vary the delay based on whether a code exists, as limit enforcement occurs prior to lookup.

### 10.3. Checkout must not be a backdoor

If checkout accepts a new code directly, it must pass through the same lookup controls. If referencing a prior validation result, it must reference scoped, authorized server data or capabilities.

Never allow:

~~~text
/coupon-checks requires code string and has a limiter
but
/checkout takes any couponId with no authorization check
~~~

For bearer codes, an internal `couponId` does not prove the caller holds the secret. For account-bound codes, entitlement authorization remains mandatory even if the UI displays codes from the owner's own list.

## 11. CAPTCHA and step-up verification are only a supporting layer

A challenge helps curb automation, yet never replaces:

- A sufficiently large code space.
- A hard attempt budget.
- Recipient authorization.
- Campaign budget limits.
- Single-use enforcement.

Never trust `captchaSolved = true` from the client. Challenge outcomes must be server-verified per the integrated protocol.

Bind challenges to the coupon-check purpose, caller or appropriate session, expiration, nonce, and context. If a challenge approves one specific intent, never let that proof test a whole list of codes.

A valid challenge result neither resets counters nor opens unlimited lookups. Under the example policy, the 6-per-10-minute cap remains active after solving a challenge.

Also avoid letting challenges impose unbounded system costs or frustrate legitimate users. Request rate limits still run first, and support workflows need authorization rather than becoming an unlimited code-lookup API.

## 12. Anti-guessing must pair with proper redemption logic

### 12.1. Separating check, hold, and consume

A code may pass preview yet be consumed by another transaction before checkout. Therefore:

~~~text
checkCoupon → provisional calculation, no hold right

reserveCoupon → holds usage right and budget for a transaction

consumeCoupon → confirms entitlement entered a completed transaction
~~~

Never set `used = true` merely to validate a code. Doing so lets a guesser burn legitimate recipients' entitlements.

Conversely, never treat a successful check as perpetual permission to redeem. Re-verify validity, authorization, state, cart, and limits at the commit point.

### 12.2. Minimal state machine

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> RESERVED: Atomically hold entitlement and budget
    ISSUED --> EXPIRED: Expired
    ISSUED --> REVOKED: Authorized revocation
    RESERVED --> REDEEMED: Paid transaction confirmed
    RESERVED --> ISSUED: Valid release while code remains active
    RESERVED --> EXPIRED: Valid release after expiration
    RESERVED --> REVOKED: Policy-permitted revocation when eligible
~~~

`RESERVED` requires detailed `paymentAttempt` metadata. Never release a reservation solely because an old TTL expired while external payment outcome remains unknown.

If policy does not restore codes after cancellation, omit the `RESERVED → ISSUED` edge. Upon refunds after `REDEEMED`, whether to reissue an entitlement is a separate policy decision, not an automatic side effect of refunding.

### 12.3. Transaction protecting single-use rights

A finalization flow can include:

~~~text
BEGIN
  authenticate and authorize cart/quote access
  claim or lock properly scoped idempotency record
  verify key and payload share identical meaning

  lock coupon or execute state-conditional update
  verify tenant, recipient, and entitlement right
  verify expiration, cart conditions, usage limits, and stacking policy

  hold campaign budget for server-calculated discount
  transition ISSUED → RESERVED and bind exact order/reservation
  persist order snapshot and confirmed pricing
  persist ledger, outbox, and idempotency result
COMMIT
~~~

If any step fails, leave no isolated budget hold or code hold outside transaction commitment.

Two requests with different keys for the same single-use code must still yield at most one valid reservation. Per-request idempotency does not replace state predicates and business constraints.

Different coupon codes can jointly represent a “once per new customer” entitlement. Limits must then bind to `benefitEntitlementId` and the benefit subject, not merely the code string.

### 12.4. Invariants to preserve

- No new code lookup outside the accepted attempt budget.
- No exposure of another user's personal code details.
- No holding or consuming codes the caller is unauthorized to receive.
- Total held and consumed discounts never exceed budget.
- Single-use entitlements never yield two benefiting transactions.
- Discount amounts come from server policy and data, never payloads.
- Retries never increase discounts, usage counts, or payment effects.
- Preview results never bypass state verification at commit.

These invariants guard different layers. Having a limiter is no excuse to drop transactions, and having a unique code constraint is no excuse to allow unlimited guessing.

## 13. Defensive test specification

The table below lists required test coverage for the example policy; it is not a report of an already-executed test suite.

| Scenario | Setup | What must be proven |
| --- | --- | --- |
| Valid code, rightful owner | Account owns unexpired code, eligible cart | Calculates expected discount; leaves used state unchanged |
| Public code | User knows campaign code | Still verifies eligibility and quota without relying on secrecy |
| Nonexistent code | Validly formatted string with no record | Unavailable response and consumes one lookup permit |
| Another user's code | Existing code belonging to different recipient | Same public response group as nonexistent; no benefit |
| Expired or used code | Test unavailable states | Does not leak detailed state to unauthorized callers |
| Malformed or oversized payload | Exceed length bounds or include disallowed chars | Blocked before lookup; still subject to request limits |
| Equivalent canonicalizations | Submit contract-allowed formatting variants | Identical canonical value and payload meaning |
| Six checks in rolling window | Fresh account, other quotas open, 6 lookups at same instant | Accepts exactly 6 checks per short-term limit |
| Seventh attempt | Send another before window frees capacity | Rejected prior to code lookup |
| Window boundary | Hold test clock just before and at window expiry | Follows exact window convention without client time |
| 24-hour limit | 30 checks used, 10-minute quota open | Still rejects new lookups due to long-term quota |
| Rotating session or cookie | Same account creates new session | Does not reset account counter |
| Rotating IP | Same account switches network origin | Does not exceed account quota |
| Spoofed IP header | Send `X-Forwarded-For` from untrusted source | Cannot pick a fresh IP bucket |
| Multiple instances | 10 concurrent new lookups, empty initial counter, fixed clock | At most 6 accepted total; not 6 per instance |
| Alternate endpoints | Switch across web, mobile, and checkout | Shares the same authoritative lookup budget |
| Batching or GraphQL aliases | One request carrying multiple codes | Rejected per contract or counts every lookup; never one token for many codes |
| Completed retry | Same key and payload | Returns authorized stored result, no extra lookup; still rate-limited |
| Duplicate key, altered code | Same key with different canonical code | Conflict before lookup; not quota-exempt |
| Generating many keys | Same account rotates keys continuously | Cannot exceed hard budget or create unbounded state |
| Valid challenge | Solve challenge after quota exhaustion | Does not reset or bypass hard budget |
| Challenge reused out of scope | Change caller, purpose, or bound intent | Rejected as invalid proof |
| Limiter store failure | Cannot issue authoritative lookup permit | Does not allow unlimited lookups for personal codes |
| Redis/DB or counter store restart | Simulate disconnect or mode failover | Enforces defined degradation policy; never opens per-instance buckets |
| `couponId` bypass | Send valid ID lacking entitlement or proof | Receives no out-of-scope benefit |
| Concurrent redemption | Two checkouts race for one code using different keys | At most one valid reservation |
| Cart modified | Met threshold at preview then removed item before commit | Cannot apply stale result for invalid discount |
| Logs and analytics | Traverse success, error, and timeout paths | Zero plaintext codes, tokens, or secret keys logged |
| Shared network origin | Multiple legitimate users behind same NAT | Measure false positives and verify policy handling |
| Heavy guessing load | Many valid-format random codes | Resources and keys remain bounded, never growing unboundedly with input |

### 13.1. Testing responses and timing

For syntactically valid personal codes, compare these groups:

~~~text
nonexistent
belongs to someone else
already used
expired
revoked
~~~

Inspect status codes, JSON structure, headers, extra fields, total price changes, and execution paths across endpoints. If correlation IDs vary per request, ensure they do not encode coupon state.

For timing, collect sufficient samples under controlled conditions and inspect distributions rather than concluding from one request pair. Differences can stem from caches, connection pools, or background load; identify actual root causes before claiming oracle elimination.

Never probe real user codes to generate test data. Use team-controlled test coupons and test tenants.

### 13.2. Property and model testing

Properties worth testing:

- Every endpoint accepting a new code calls the authoritative admission gate before lookup.
- Reordering parallel execution never lets granted permits exceed the limit at a fixed timestamp.
- Altering `accountId` in the body does not alter the identity used for counting and authorization.
- Permitted canonicalizations never produce unintended differing payload semantics.
- A rejected coupon never alters prices or permissions on someone else's order.
- Retries and duplicate events never increase redemption counts or discount amounts.
- Validation quotas and redemption quotas are never used interchangeably.

For generators, verify length, alphabet, issuance paths, and unique constraints. Generating one thousand unique codes does not prove cryptographic strength. Evaluate the randomness source and its usage rather than relying on simple statistical checks.

## 14. Detecting distributed guessing and incident response

### 14.1. Metrics to monitor

| Metric | Helps detect |
| --- | --- |
| Requests admitted or blocked before application | Floods or broken clients |
| Lookup permits allowed, denied, errored by tenant and operation family | Whether limits are genuinely enforced |
| Unavailable-result rate and internal error types | Guessing patterns, misissued codes, or integration bugs |
| Distinct codes per account, session, or network group | Fast guessing |
| Multiple accounts sharing similar probe patterns | Distributed guessing or automation |
| Lookups per endpoint or client version | Backdoors not sharing the quota |
| Challenge rate, solve success, and false blocks | Effectiveness and friction of step-up verification |
| Out-of-policy reservations and redemptions | Business logic flaws post-code discovery |
| Limiter cardinality, memory, and latency | State-store exhaustion attacks |
| Delta between expected and actual lookups | Undercounted batches, retries, or resolvers |

Do not conclude every high error rate is an attack. A campaign sending a broken code, auto-retrying UIs, or changed canonicalization rules can produce similar spikes.

Monitor both ratios and absolute totals. Slow guessing may never spike per-account metrics while accumulating large `q` across many sources and days.

### 14.2. Logging enough for investigation without leaking codes

An audit event might contain:

~~~text
requestId
tenantId
actorId or appropriately redacted identifier
operationFamily
endpointVersion
limiterDecision
quotaPolicyVersion
internalOutcomeReason
cartId and cartVersion when authorized
couponId only after valid internal lookup
challengeDecision
latencyBucket
~~~

To correlate identical input strings across requests, use a dedicated observability HMAC fingerprint with its own key. Fingerprinting is no excuse to retain every stranger-submitted string indefinitely.

Never put plaintext codes or per-code fingerprints into unbounded metric labels. Use controlled investigation datasets, sampling, or bounded aggregate structures when measuring distinct strings.

Log access controls and retention are also part of design. Internal reasons like `WRONG_RECIPIENT` help operations yet can still leak information if support tools or log APIs lack authorization checks.

### 14.3. Incident response sequence when guessing is suspected

1. **Map the surface:** which endpoints accept guesses, including batch or legacy APIs.
2. **Verify limiters:** reconcile permit counts against actual lookups, key scopes, and all instances.
3. **Shrink the exploitation window:** enforce blocks or step-up verification, close public oracles, and lock down bypasses.
4. **Assess exposure scope:** separate random misses, confirmed codes, and leaked plaintext codes.
5. **Check impact:** inspect reservations, redemptions, budgets, orders, and recipient entitlements for violations.
6. **Revoke or reissue selectively if needed:** with authorization, reason, ledger, and communications per ops workflow.
7. **Reconcile and add regression tests:** prove the exploitation path is closed.

High guessing traffic alone does not prove all codes were compromised. Never blindly bulk-revoke and strip legitimate customer benefits before assessing impact scope.

If plaintext codes leaked via logs or delivery channels, raising rate limits or rotating HMAC keys will not restore secrecy to those codes. Remediate the leak source and the specific affected entitlements.

Revocations must preserve finalized transaction history and follow existing commitment workflows. Never alter prices on already-paid orders merely to make campaign metrics look untouched.

## 15. Practice exercises

### Exercise 1: Calculating true secret space

A code is 20 characters long, but the first 12 characters are a fixed prefix and the last 8 characters are random digits.

Answer:

1. How many bits of ideal entropy does this code have?
2. With 100,000 active codes, why can you not use the probability of guessing one specific code to evaluate the entire system?
3. How does expanding limits from one origin to many origins affect `q`?
4. When codes are bound to rightful recipients and responses do not disclose others' codes, how must `M` be reinterpreted?

### Exercise 2: Finding quota bypasses

A system limits `/coupon-checks` to 6 requests per 10 minutes. A GraphQL endpoint allows multiple aliases, and checkout accepts `couponId` directly.

Redesign:

- Admission checkpoint and quota counting unit.
- Authorization or ownership proof when accepting `couponId`.
- Retry identification that disallows swapping codes.
- Resource bounding when the idempotency store receives many fresh keys.

### Exercise 3: Proving limiter accuracy under concurrency

An account already has 5 lookups in the window, and two instances receive a new request simultaneously.

Describe the mechanism ensuring at most one lookup enters the 6-attempt budget. Then describe the state when an instance loses connectivity to the limiter store: may it fail open, and how should the API contract respond?

### Exercise 4: Separating anti-guessing from duplicate-redemption defense

A system uses strong random codes and allows very few guesses, yet redemption runs:

~~~text
read coupon.used = false
create discounted order
set coupon.used = true
~~~

Explain why two requests can still both receive the promotion. Redesign hold state, transactions, and idempotency so a single-use coupon never yields two benefiting orders.

### Exercise 5: A generic message alone is not enough

The API always returns the message “Code unavailable,” yet:

- Nonexistent codes return 404.
- Another user's code returns 403 with `campaignId`.
- Expired codes return 200 with the expiration date.
- Already-used codes take noticeably longer because they call the order service.

List every information-leaking signal and propose matching tests. Explain why adding the exact same sleep across every branch does not prove full mitigation.

## 16. Key takeaways

Coupon brute force defense requires simultaneously shrinking guessing odds and bounding attempt opportunities across the entire system. Risk assessment must factor in useful code pool size, validity lifetime, and aggregate attempts across multiple origins.

Personal codes must be generated unpredictably, distributed and stored safely, and bound to the right recipient when policy demands. Responses, timing, and secondary endpoints must never inadvertently confirm codes the caller lacks permission to know.

Limiters need unambiguous counting units, atomic updates, and explicit degradation policies. Even after a code is known, transactions, state machines, and idempotency must still guard entitlement authorization, pricing, and budgets. Only when all these layers uphold their invariants together does anti-guessing truly protect business benefits.
