# Per identifier rate limit

## 1. What target does per-identifier rate limiting protect?

**Per identifier rate limit** is a limit on the number of times a type of action can be performed for the same identifier within a time period. In account recovery, an identifier may be a username, email address, phone number, or server-resolved account ID.

IP-based limits answer the question "how many requests is this source sending?". Per-identifier limits answer the question "how many requests is this target receiving from all sources?". The two layers complement each other.

Illustrative example: an endpoint allows each IP to submit at most three code attempts. Eight IPs targeting the same account can still generate 24 attempts if there is no shared budget for that account. Per-identifier limits aggregate sources toward the same target to control total attempts.

In password-guessing guidance, OWASP recommends binding failure counters to the account rather than only to the IP, to defend against distributed attack sources. When applying this idea to recovery, you must define clearly which action is counted and avoid enabling outsiders to lock out a victim. See [OWASP — Login Throttling](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#login-throttling).

In this lesson, the keys and algorithms are illustrative design models. They do not replace the system's assurance-level policies or identity verification requirements.

## 2. Not all identifiers represent the same thing

| Identifier type | What can it protect? | Limitations |
| --- | --- | --- |
| User-entered string | Input control before account lookup | May have multiple spellings or aliases |
| Internal account ID | Aggregates activity aimed at the same account | Available only after server resolution |
| Registered email or destination number | Protects delivery resources | Multiple accounts may share the same destination address |
| Recovery transaction ID | Limits activity within one transaction | Creating new transactions can bypass limits without an aggregate layer |
| Challenge or token ID | Limits guessing attempts on one piece of evidence | Changing challenges must not automatically grant unlimited attempts |

A phone number does not necessarily correspond to one person or one account. It may be shared, change owners, or be attached to multiple profiles. Per-recipient counters and per-account counters serve different purposes.

Similarly, a username and an email address may map to the same account. If each string is allowed independent attempts, a caller can switch back and forth between aliases to obtain additional budget.

A suitable model has two layers:

~~~text
Before lookup:
    budget by normalized input identifier

After resolution:
    budget by server canonical accountId
~~~

The first layer helps restrict lookups and abuse of the same input string, including strings that do not belong to any account. The second layer aggregates all aliases that actually belong to the same account.

When an account is not found, the system does not need to create a fake account profile. It can continue returning a generic response while the input control layer remains active.

## 3. Normalization must follow the same rules as account lookup

Important principle:

> If two values are treated by the login and recovery systems as the same identifier, they must converge to the same target budget.

For example, if the application specifies case-insensitive usernames, the usernames "Lan" and "lan" must not create two different account budgets.

However, do not apply arbitrary transformations across all identifier types:

- Do not automatically strip dots or plus-addressed suffixes from all emails according to one provider's rules.
- Do not assume every part of every email address shares the same comparison rules.
- Do not strip country codes from phone numbers if data requires the code to identify the exact number.
- Do not automatically remove all punctuation from usernames if the application allows it to distinguish two accounts.
- Do not use a different Unicode normalization than the rules used during registration and lookup.

Under-normalization creates limit-bypass paths. Over-normalization can accidentally merge users and let one person exhaust another's budget.

There should be a shared component used across registration, login, recovery, and input key construction. The normalization output should include both the identifier type and the lookup value, rather than merely returning a lowercased string.

### Mapping examples

| Input | Application rule | Budget after resolution |
| --- | --- | --- |
| Lan and lan | Case-insensitive username | Same accountId |
| Lan's username and email | Both are verified aliases | Same accountId |
| Same username in two different tenants | Separate account spaces | Different keys per tenant |
| Two accounts sharing the same destination number | Two separate accountIds | Different account budgets, may share recipient budget |
| Syntactically invalid string | Public input validation rule | Handled at input layer, does not imply account existence |

The tenant name must also come from system-resolved context. An arbitrary tenant field sent by the client must not allow the caller to create unlimited new budget namespaces.

## 4. Constructing clearly scoped keys and protecting personal data

A logical key may include:

~~~text
application / tenant / actionFamily / subjectKind / subjectValue
~~~

Where:

- actionFamily identifies the group of actions sharing a budget.
- subjectKind distinguishes input identifier, accountId, or recipient.
- subjectValue is the canonical value determined by the server.

Do not simply concatenate fields with a character that the user is also allowed to enter. Encode the tuple unambiguously, such as with length-prefixed components or a canonical representation designed to avoid ambiguity.

Do not store plaintext email addresses or phone numbers in every key name in the rate-limit store. HMAC with a server-managed secret key over the encoded tuple can be used:

~~~text
key = prefix + HMAC(serverKey, encodedTuple)
~~~

HMAC helps prevent the key store from directly exposing address lists and limits probing values via public hash tables. It does not make the data anonymous: the same input still produces a linkable identifier.

Example responsibility boundary in Java:

~~~java
String identifierBudgetKey(
    TrustedTenant tenant,
    NormalizedIdentifier identifier
) {
    byte[] payload = tupleEncoder.encode(
        "account-recovery.request",
        tenant.id(),
        identifier.kind().name(),
        identifier.lookupValue()
    );

    return "rl:recovery:identifier:v1:"
        + keyHasher.hmacBase64Url(payload);
}
~~~

`tupleEncoder` and `keyHasher` are hypothetical components. They must be implemented using appropriate encoding and cryptographic primitives, keeping keys out of logs and configured consistently across instances.

### Changing keys must not automatically erase restriction history

Adding a version to key names helps manage formats, but deploying v2 must not accidentally re-grant all attempts while v1 is throttled.

When changing key formats, HMAC keys, or policies, a transition plan is needed to preserve remaining budgets: maintain decisions from the old state, perform controlled state migration, or apply an equivalent protocol. Do not merely read the new key and treat non-existence as zero attempts used.

For resolved accounts, a stable internal ID avoids resetting budgets simply because a user changes their email or username. Transferring an alias to another account still needs to follow the alias lifecycle; do not merge two accounts' histories indefinitely.

## 5. Separating counted actions

A limit of "five times per minute" is not enough to understand the policy. You must know five times of which action.

| Action | What is controlled |
| --- | --- |
| Start recovery | Admission and lookup cost, number of transactions created |
| Send email/SMS/push | Delivery volume and recipient annoyance |
| Resend | Number of resends within the same transaction |
| Try OTP or recovery code | Number of evidence checks, code-guessing risk |
| Consecutive verification failures | Anti-guessing state per authenticator policy |
| Complete change | Permission to perform a sensitive operation |

Sending counters do not replace code-guessing counters. Stopping new SMS sends does not prevent callers from continuing to test other codes at the verification endpoint if that endpoint lacks its own controls.

Similarly, a counter of **attempts admitted for verification** differs from a counter of **failed verifications**:

- The admission counter is reserved before performing verification work.
- The failure counter is updated only upon an authoritative failure result.
- Retries due to infrastructure errors are not necessarily verification failures.
- An attempt blocked before verification does not prove the evidence right or wrong.

NIST requires failure-attempt controls in applicable mechanisms and explicitly states that issuing a new out-of-band secret must not reset the failure counter. Therefore, requesting a new code or creating a new challenge cannot be a way to regain unlimited guessing budget. See [NIST — Out-of-Band Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#oobver).

A design may simultaneously enforce limits by challenge, by accountId, and by recovery action family. Sub-budgets must not grant permissions that exceed the total budget.

Alternative endpoints of the same nature must also share the appropriate action family. If the web API, mobile API, and support tools all verify the same kind of evidence using three independent budgets, total attempts may exceed the intended policy.

## 6. Choosing algorithms based on what must be guaranteed

| Algorithm | How it works | What to consider |
| --- | --- | --- |
| Fixed window | Counts within each defined window | Can create bursts around boundaries |
| Sliding window | Evaluates activity in the most recent interval | Requires bounded memory and choosing a representation |
| Token bucket | Accumulates capacity up to a max, refills at a rate | Intentionally allows a bounded burst |
| Cooldown | Waits an interval before the next attempt | Does not inherently bound long-term total attempts |
| Consecutive failure counter | Retains failure history until valid reset condition | Requires clear reset rules, delays, and fallback methods |

An example of "five attempts in ten minutes" is purely illustrative, not a recommended threshold. If a fixed window allows five attempts right before the boundary and five attempts right after, a caller can generate ten attempts in a very short span.

If the goal is reducing message bursts, a cooldown combined with a longer-term budget can help. If the goal is controlling guessing of a short secret, you must examine total guessing opportunity and failure-count requirements; an auto-refilling token bucket alone does not automatically satisfy all of those requirements.

Do not use the same algorithm and the same threshold for every action just for code reuse convenience. Rate-limiter components can be shared, but policies must be named and managed separately.

## 7. Checking and incrementing counters must be atomic

The following pattern has a race condition:

~~~text
read current count
if budget remains:
    increment counter
    proceed
~~~

Two instances can both read a count below the threshold and both allow continuation. `synchronized` in one JVM does not solve the case across two different JVMs.

The decision operation must combine checking and reserving an attempt at the same authoritative source of state.

### Example of a window starting from the first attempt

The Lua script below illustrates a single key in Redis. It counts **attempts admitted** into an action, not consecutive verification failures.

~~~lua
-- KEYS[1]: server-built key from canonical identifier
-- ARGV[1]: maximum attempts, configured positive integer
-- ARGV[2]: window length in milliseconds, valid configuration

local limit = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])
local raw = redis.call('GET', KEYS[1])

if not raw then
    redis.call('SET', KEYS[1], '1', 'PX', windowMs)
    return {1, limit - 1, windowMs}
end

local used = tonumber(raw)
local ttl = redis.call('PTTL', KEYS[1])

-- Invalid state or key without TTL: return internal error.
if not used or used < 0 or ttl < 0 then
    return {-1, 0, 0}
end

if used >= limit then
    return {0, 0, ttl}
end

local nextUsed = redis.call('INCR', KEYS[1])
return {1, limit - nextUsed, ttl}
~~~

Meaning of return values:

- 1: reserved one attempt for the action.
- 0: no attempts remaining in the window.
- -1: invalid store state; must not be interpreted as allowed.

The server must validate configuration before calling: `limit` and `windowMs` must be positive integers within supported bounds. The client must not choose them.

The TTL is set when the window is created, not extended on every request. Thus, a rejected request does not keep the identifier blocked forever. If a policy wants progressive delays, that must be modeled explicitly rather than accidentally created through TTL updates.

Redis executes scripts atomically on the server, so clients cannot interleave another update between script steps. Scripts also block other work while running, so logic must be short and bounded in cost. See [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

This example only protects a single key. It does not prove that multiple budgets across accountId, IP, and tenant were reserved atomically together, or that calling an external provider happens within the same transaction.

If reserving budgets across multiple dimensions, clarify:

- Either all are admitted together or none via an appropriate mechanism; or
- Independent counters intentionally count attempts that are later rejected at a subsequent layer.

Do not assume that calling multiple scripts or multiple data stores sequentially yields an all-or-nothing admission operation.

### Admitting an attempt is not the same as executing once

After passing the rate limiter, the operation still needs to check evidence, authorization, expiration, and token consumption state. Rate limiting does not replace replay defense or idempotency.

If the response from the rate-limit store is lost, the attempt may already have been counted. Uncontrolled retries can consume additional attempts. Do not automatically refund attempts just because the client missed a response; policy must distinguish communication errors from proof that no attempt was reserved.

## 8. Placing limit layers properly in recovery

A reference flow:

~~~mermaid
flowchart TD
    A[Public request] --> B[Validate format and caller source]
    B --> C[Normalize using lookup rules]
    C --> D[Limit by input identifier]
    D --> E[Controlled lookup]
    E --> F[Map to canonical accountId]
    F --> G[Limit by account and action]
    G --> H[Check recovery conditions]
    H --> I[Reserve send or verification budget]
    I --> J[Execute permitted operation]
~~~

External responses must be designed so that not-found, coalesced, or rate-limited branches do not become an account enumeration vector. The diagram does not require every step to run synchronously inside the HTTP request; expensive work can be processed asynchronously with bounded queues.

For code-attempt endpoints, `accountId` should come from the recovery transaction or a server-verified mapping. Do not let callers supply an arbitrary `accountId` to switch budgets after each attempt.

If an invalid request cannot be mapped to an account, caller-source and system-wide limits must still prevent unbounded lookup work. There is no need to perform cryptographic verification or heavy queries on every junk input before applying protection layers.

The same policy must be enforced across all equivalent paths: web, mobile, legacy API versions, and support tools. Omitting one endpoint often turns the remaining limits into a mere formality.

### Do not use IP as a substitute for the target key

IPs are useful for admission and source detection, but many users may share an IP. Attackers can also rotate IPs. Therefore, treat IP as a supplementary dimension, not the user's default identity.

Conversely, limiting by `accountId` does not protect the system from a caller cycling through millions of identifiers. Budgets by source, tenant, pending work, and overall service capacity are also needed.

## 9. HTTP responses must preserve privacy

RFC 6585 defines `429 Too Many Requests` for excessive requests and permits `Retry-After` to indicate how long to wait. The standard does not dictate whether applications must identify users by email, account, or another mechanism. `429` responses must not be stored by caches. See [RFC 6585 — Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

In public recovery, choosing which layer returns `429` must avoid leaking target state:

- Caller-source limits can return wait information independent of account existence.
- Internal limits by `accountId` must not cause real accounts to receive a different status code than non-existent accounts.
- An already-verified context may receive more specific guidance according to its authorization.

A generic response might be:

> If the information is valid, the request will be processed according to service policy. You may wait or use another configured recovery method.

Do not claim "code sent" if the work was actually blocked or coalesced. Nor state that a specific account is limited, how many attempts remain, or how many transactions are pending.

Identical wording with visibly different status codes, headers, content lengths, or processing times can still leak information. In particular, an exact `Retry-After` from an account budget can reveal a victim's activity to outsiders.

Making responses consistent does not require holding threads with long sleeps. The intake and processing path can be designed asynchronously to reduce unnecessary variance while protecting service capacity.

## 10. Avoid turning limits into a victim-lockout tool

Outsiders often only need an email address or username to exhaust a recovery initiation budget. If that threshold locks login, all evidence checks, and all backup methods, the defense mechanism has created a denial-of-service vector.

OWASP advises against locking out accounts solely because they are targeted via forgot-password functionality. See [OWASP — Forgot Password: Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-lockout).

Two situations must be distinguished:

**Exhausted send or initiation budget:** generating additional messages can be paused temporarily, while a valid ongoing transaction and still-valid evidence continue under their own limits.

**Exhausted code-verification budget:** you cannot keep checking every OTP beyond the limit just to see which request belongs to the account owner. Doing so reopens code guessing. The user may have to wait or use an established independent method under an appropriate policy.

A registered backup passkey or recovery code may belong to a separate verification flow if the assurance design allows it. Do not grant exceptions merely because the caller checks "I am the account owner" or completes a CAPTCHA.

Principles to reduce harm:

1. Do not invalidate valid recovery authorization merely because additional unverified requests arrive.
2. Do not extend block durations indefinitely for every rejected request.
3. Do not create blanket limit exemptions for "important" accounts.
4. Do not allow support staff to reset counters arbitrarily without proper authority and evidence.
5. Do not treat resending, changing IP, creating a new session, or creating a new challenge as successful authentication.

Counter reset conditions must be documented per policy. Successfully verifying appropriate evidence may be one design condition; a new initiation request or a provider error does not carry the same meaning.

No public target-based limit can perfectly distinguish the account owner from an outsider without evidence. The design must accept this trade-off and prepare a safe backup recovery path.

## 11. State stores, multiple instances, and key cardinality

Per-identifier limits are only meaningful when requests targeting the same subject actually share a budget.

If each instance allows L attempts independently, N instances can allow nearly N × L attempts in the same period. If each deployment region grants the full budget independently, switching regions can also yield extra attempts.

Choose an authoritative state store or allocate budgets across regions so the total remains within policy. Do not rely on most requests usually hitting the same instance.

State-loss scenarios must be accounted for:

| Scenario | Risk |
| --- | --- |
| In-memory-only store restart | Counters may revert to zero attempts used |
| Eviction due to memory pressure | A throttled identifier may be treated as new |
| Stale replica read | Decisions based on outdated budget |
| Failover losing recent writes | Actual attempts exceed remembered count |
| Key format change during deploy | Unintentionally creates a fresh budget |

An atomic script does not automatically guarantee durability across all failures. For budgets protecting short-secret guessing, choose storage mechanisms and failure handling aligned with security requirements; do not assume the rate-limit store is merely an expendable cache.

When the store is unavailable, do not disable verification limits and keep guessing codes by only checking the value. Temporarily reject store-dependent operations, keep public responses appropriate, and allow independent paths that still have sufficient assurance.

### HMAC does not make key cardinality finite

A caller can submit unlimited distinct identifiers. Even if each identifier is HMACed, the store can still receive unlimited keys.

Limit input sizes, normalization cost, per-source frequency, and retained state count. Use TTLs aligned with the algorithm, monitor capacity, and avoid configurations that evict critical counters to make room for junk keys.

Do not record individual usernames, emails, or per-user HMACs as unbounded-cardinality metric labels. Observability should use aggregate metrics; case-specific investigations belong in access-controlled logs with appropriate retention.

## 12. Scenarios prone to misapplication

**Changing email formatting to get fresh attempts:** if spellings genuinely map to the same account under application rules, the `accountId` budget must aggregate them. Do not fix this by arbitrarily normalizing all emails.

**Requesting a new code after each wrong guess:** per-challenge budgets may change, but total budgets per account and verification mechanism must remain enforced. Resend is not a failure-reset event.

**Targeting one account from multiple IPs:** source limits throttle each branch; per-identifier budgets control total attempts on the target. Both still need protection against victim lockout.

**Cycling thousands of non-existent identifiers:** per-identifier limits alone are not enough. Admission layers and system-wide capacity limits must prevent unbounded work and state creation.

**Upgrading application versions so old keys are no longer read:** a rollout can accidentally refill every budget. Transitions must preserve the meaning of existing state.

A complete per-identifier policy must answer: **which identifier, which action, which window, which state source, which reset conditions, and what impact on the account owner?** Only when those pieces align does request counting become a meaningful recovery control.
