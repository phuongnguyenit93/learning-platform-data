# Recovery API request limits

## 1. What costs can a recovery request incur?

Account recovery APIs are typically open to unauthenticated callers. Users who have lost a password, MFA, or authenticator device need to reach the API, but attackers can also call the same endpoints to guess codes, send bulk messages, exhaust SMS budgets, or consume evidence-processing resources.

**Recovery API request limits** are the server-side set of limits on request counts, verification attempts, payload sizes, concurrency, and incurred costs across a recovery workflow. They encompass far more than a “100 requests per minute” rule at the gateway.

A single request can trigger multiple operations:

- Parsing JSON, decompressing payloads, or reading attachments.
- Looking up accounts and recovery state.
- Generating tokens, calling key services, or hashing a new password.
- Sending email, SMS, voice calls, or push notifications.
- Forwarding documents to an identity verification service.
- Creating asynchronous jobs and subsequent retries.

OWASP API4:2023 describes the risks when an API fails to control resource consumption, including costs from integrated services. Limits must therefore be placed on the actual work performed, not just ingress request counts. [Source: OWASP API4:2023 Unrestricted Resource Consumption](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/).

The endpoints, counter names, and numbers in this lesson are design examples. They must be tuned to the system's assurance level, legitimate traffic, provider costs, and user support capacity.

## 2. Separating limit types by objective

| Limit type | Objective | Example in recovery flow |
| --- | --- | --- |
| Request rate | Slow down automation and ingress load | Number of calls to an endpoint from one source within a period |
| Evidence attempts | Bound guessing probability | Number of OTP checks on a challenge and related challenges |
| Issuance and resend | Reduce spam and code-issuance loops | Minimum interval between two sends |
| Delivery cost | Protect budget and recipients | Total SMS by destination, tenant, and system |
| Size and complexity | Cap work inside a single request | Body, field count, JSON depth, file count, and file size |
| Concurrency | Protect workers, CPU, and dependencies | Number of running password-hashing or document-verification tasks |
| Queue and retry | Prevent shifting overload to background tiers | Queued jobs, job age, notification retry count |
| Execution time | Prevent holding resources too long | End-to-end request deadline and verification service timeout |

These limits complement one another. A 10 requests per minute cap does not prevent a single request containing thousands of codes to verify. An 8 KiB body cap does not prevent millions of small requests. A per-account SMS limit does not protect the system-wide budget if an attacker targets many accounts.

It is also necessary to distinguish **traffic quotas** from **evidence attempt counts**. An API call rejected before checking an OTP due to exceeding a source quota does not mean an OTP was checked. Conversely, if a request is permitted to contain multiple checks, it must be metered per actual check or that batch form must be rejected.

## 3. Limiting across multiple dimensions, not just IP

A reference model for admission decisions:

```text
allow = source_budget
    AND endpoint_budget
    AND recovery_context_budget
    AND proof_attempt_budget_when_required
    AND delivery_budget_when_required
    AND service_capacity_budget
```

Not every endpoint has full identity information to apply every dimension. The gateway knows network source and route; the application knows the workflow, mapped account, and purpose; the notification worker knows the delivery destination and cost.

### 3.1. By network source

IP-based limits are useful for blocking a source sending too rapidly, but have two important limitations:

- Botnets or distributed proxies can rotate sources continuously.
- Many legitimate users may share an IP behind NAT, corporate networks, or mobile carriers.

IPv6 addresses and prefixes can provide additional signal, but no single prefix length fits every carrier or environment. Do not turn network assumptions into an absolute user identity.

When behind a proxy, trust only address information provided by configured trusted proxies. A client setting `X-Forwarded-For` itself must not be allowed to choose its own rate-limit key. Define which proxy chain is trusted and prevent clients from reaching the backend directly to bypass the gateway.

### 3.2. By requested identifier and target account

If only IPs are limited, an attacker can use many IPs to send thousands of requests targeting the same recipient. Limits must therefore be bound to the requested identifier, supplemented by canonical account limits once the system maps the account.

Canonicalization must follow the application's exact identifier rules. Do not arbitrarily strip dots or plus-addressed suffixes from all email addresses; those rules do not apply uniformly across providers. If an account has multiple valid aliases, account quotas should avoid multiplying merely because different aliases are used.

A key can be constructed as follows:

```text
candidateKey = HMAC(
    limiterSecret,
    encode(namespace, trustedTenant, operationFamily, canonicalIdentifier)
)
```

`encode` must produce an unambiguous representation rather than string concatenation that can collide on delimiters. `trustedTenant` must come from a verified context, never arbitrarily from a client header.

HMAC avoids placing plaintext emails in key names and reduces enumeration risk from a plain list of email hashes. It does not render data strictly anonymous: anyone with appropriate access and the relevant key can still correlate or test identifiers.

### 3.3. By recovery session, challenge, and purpose

An OTP-entry challenge needs its own attempt budget. However, if creating each new challenge grants a fresh full set of attempts, the limit can be neutralized by a challenge-recreation loop.

The design must combine at least:

- An attempt limit on the current challenge.
- An aggregate limit on the account or recovery context over an appropriate window.
- Limits on creating and resending challenges.
- Purpose binding, such as password reset distinct from MFA replacement.

Do not rely on a public `challengeId` that allows anyone to exhaust a victim's budget. The verification endpoint must require an appropriate recovery context or continuation authority before processing the challenge. Even then, balance anti-guessing against the ability of a caller with limited authority to cause disruption.

### 3.4. By destination, tenant, and provider

Delivery limits are not just send-API call counts. One request may produce multiple messages or be retried multiple times.

Separate budgets should be considered for authorized destinations, delivery channels, tenants, and the overall service. In particular, a public API must not become a relay to an arbitrary phone number provided by the client. The delivery destination must belong to an established recovery policy or an appropriate verification workflow.

Device and fingerprint attributes can add risk signals, but can be spoofed or unavailable. Do not use them as the sole protection dimension, and do not collect unnecessary extra device data solely to set quotas.

## 4. Per-endpoint limits

An illustrative endpoint set:

| Endpoint | Work to protect | Primary limit dimensions |
| --- | --- | --- |
| `POST /recovery/requests` | Accepting identifiers and starting workflow | Source, requested identifier, tenant, intake capacity |
| `POST /recovery/challenges/{id}/resend` | Resending evidence via permitted channel | Recovery context, destination, cooldown, total sends |
| `POST /recovery/challenges/{id}/verify` | Checking OTP or backup codes | Continuation authority, challenge, account, source, verification cost |
| `POST /recovery/evidence` | Accepting identity verification dossiers | Size, file count, concurrency, external service budget |
| `GET /recovery/operations/{id}` | Polling processing outcome | Read authority, polling frequency, read capacity |
| `POST /recovery/complete` | Changing credentials and ending workflow | Restricted session, evidence, single-use, CPU and concurrency |

Internal endpoints, legacy API versions, mobile apps, or GraphQL endpoints must not create bypass paths with unintended separate budgets. Limits should follow the **business operation family** when multiple routes perform the same work.

CORS, disabled frontend buttons, and client-side countdown timers do not prevent direct requests. Mandatory quotas must be enforced across the relevant server layers.

## 5. Choosing algorithms based on limit semantics

### 5.1. Fixed window

A per-minute counter is easy to implement but can allow boundary bursts. Allowing 10 requests per minute lets a source send nearly 10 requests at the end of one minute and 10 at the start of the next within a very short span.

This mechanism may suit coarse budgets, but should not be interpreted as “never exceeding 10 requests in any 60-second span.”

### 5.2. Sliding window

A sliding window tracks activity over a duration measured backward from the present. It fits policies expressing a maximum count over the most recent period, such as total sends to a destination.

Accuracy and cost depend on implementation: storing individual events differs from using aggregated buckets. An approximate solution must document the acceptable margin of error.

### 5.3. Token bucket

A token bucket fits cases allowing small bursts while capping long-term rate. With capacity `B`, refill rate `r`, and elapsed interval `Δt`:

```text
available = min(B, previous + r × Δt)
allow if available >= cost
after acceptance: available = available - cost
```

“Token” in this formula is a traffic budget unit, not an account recovery token. Different `cost` values can be assigned to light and heavy operations, provided that operational decision is applied consistently.

A token bucket does not by itself enforce an exact hard cap across every sliding window. If policy requires that OTP attempts strictly never exceed a threshold within a challenge's lifetime, a separate stateful counter is required.

### 5.4. Cooldowns and concurrency limits

Cooldowns limit the interval between issuances or resends. They do not replace total hourly or daily quotas.

Concurrency limits protect the number of in-flight jobs. For instance, a password-hashing pool can saturate even at a low request rate because each task takes substantial time. Semaphores or admission control mechanisms need deadlines and resource reclamation when workers fail.

Do not use long sleeps inside request handlers as a primary anti-abuse control: thousands of sleeping requests can still hold connections, memory, or threads. Reject early or hand off permitted work to a bounded queue.

## 6. OTP attempt budgets and challenge lifecycles

Suppose a code is chosen uniformly from a space of `N` values and an attacker makes `q` distinct guesses while the code is valid. For a fixed valid code, the success probability is approximately `q/N` when `q` is small relative to `N`; under non-repeating guesses and a uniform distribution, the probability is `q/N` for `q ≤ N`.

Illustrative example: a six-digit OTP has one million possibilities; five attempts give a `5 / 1,000,000` probability under the model above. This is not a total risk assessment of a system. Multiple simultaneously valid codes, multiple new challenges, or reset quotas can increase practical odds.

For limits to remain meaningful:

1. Keep challenge expiration on the server; clients must not extend it via parameters.
2. Cap verification checks by the authorized context.
3. Do not reset account budgets merely because of resends or IP changes.
4. Control the number of simultaneously valid pieces of evidence and their replacement policy.
5. Consume successful evidence atomically with the protected action.

Exercise caution when invalidating old codes on every new public request. If anyone knowing an email can continuously invalidate a victim's code, the anti-brute-force mechanism becomes a recovery denial-of-service attack. Resend rights, challenge scope, and code replacement policy must be designed together.

Rate limits also do not replace entropy. A long random token still needs sufficient unpredictability; a short OTP still needs attempt limits even when transmitted over HTTPS.

## 7. Consistent enforcement across multiple instances

### 7.1. Local counters are not system-wide limits

If each instance allows five attempts and there are six independent instances, an attacker can obtain more attempts than policy intends. Sticky sessions do not fully solve this because sources, connections, or deployment regions can change.

Security-meaningful limits require a shared state source or a provably equivalent budget allocation mechanism. Define whether the actual scope is a process, region, tenant, or the entire system.

If each region is allocated a share of the budget, total allocated shares and synchronization lag must remain within acceptable bounds. Do not use eventually consistent counters for a hard cap on attempt counts while describing them as strictly exact.

### 7.2. Separate check-then-increment has race conditions

The following pattern does not guarantee limits:

```text
read attempts
if attempts < limit:
    verify code
    write attempts + 1
```

Two concurrent requests can both see one remaining attempt. An atomic operation is needed to reserve permission to perform a single verification before executing the capped work.

A conceptual sequence:

```text
verifyChallenge(request):
    enforceTransportAndShapeLimits(request)
    enforceSourceAndEndpointBudget(request)

    context = requireAuthorizedRecoveryContext(request)
    challenge = findBoundChallenge(context, request.challengeId)

    reservation = reserveProofAttemptAtomically(
        context,
        challenge,
        request.operationId
    )
    if reservation denied:
        return policySafeRejection()

    result = verifyOneSubmittedProof(challenge, request.proof)

    if result is valid:
        return commitProofSuccessConditionally(context, challenge)
    if result is invalid:
        recordInvalidProofForReservedAttempt(reservation)
        return genericProofRejected()
    if result is unavailable:
        recordInfrastructureOutcome(reservation)
        return temporarilyUnavailable()
```

These functions are abstract components, not ready-made APIs. The reservation must be tied to a defined operation so retries do not accidentally consume or refund attempts multiple times.

Define clearly what an “attempt” means. Total accepted verification calls may be limited while separately recording actual wrong-evidence submissions. A KMS failure should not be interpreted as the user entering a wrong code, even though the request may still consume load or cost budget. Do not automatically refund budgets after every timeout, as attackers can exploit indeterminate outcomes.

In Redis, an atomic script can update keys within the same execution domain. On Redis Cluster, however, keys in different hash slots do not naturally form an atomic transaction. A service-wide dimension and a per-account dimension may require tiered admission control, reservation mechanisms, or another coordination design.

### 7.3. Place limits before the costs they protect

A reference pipeline:

```mermaid
flowchart TD
    A[Request] --> B[Connection, header, body, and deadline limits]
    B --> C[Source and endpoint budgets]
    C --> D[Bounded parsing and context resolution]
    D --> E[Account, challenge, or destination budgets]
    E --> F[Resource and cost admission]
    F --> G[Verify or enqueue permitted job]
    G --> H[Commit result and consume evidence as needed]
```

There is no single rigid order for every endpoint. The mandatory rule is that every expensive resource must be gated before it is used. For example, a document verification service cannot be protected by a quota checked after that service has already billed for the call.

The limiter system itself must also be protected: arbitrary identifier inputs can generate millions of distinct keys. Use TTLs, key size limits, source-tier admission, and cardinality budgets; do not create unbounded state for every fake email.

## 8. Request size, complexity, and time limits

OWASP REST Security recommends limiting request sizes, validating content types, and using safe parsers. For recovery flows, choose limits tailored to each endpoint's contract rather than using one very large body limit across all routes. [Source: OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).

### 8.1. Small JSON endpoints

Email, token, and code fields do not require an arbitrary JSON document. You can limit:

- Total received body bytes and, if compression is supported, total decompressed size.
- Individual string lengths and field counts.
- Nesting depth, array element counts, and operations per request.
- Supported media types, such as `application/json` strictly per contract.
- URL and header sizes, including cookies or authorization tokens.

Do not trust `Content-Length` alone: the body reader must enforce limits as data actually streams in. If there is no need to accept compressed or batch requests, avoid supporting them rather than handling unnecessary complexity.

A body smaller than the limit does not mean the values are valid. Passwords, tokens, and codes still require validation per contract; in particular, never truncate an overly long password string and continue processing as though it were the full password sent by the user.

### 8.2. Identity dossier endpoints

Uploaded files need limits on total size, file count, part count, and decoding/processing resources. A compressed file or image can be small in transit yet consume large amounts of memory during processing.

If authorized upload URLs are used, limits must persist at the destination store and processing pipeline, not just the URL-issuing endpoint. Direct uploads must not become a way to bypass total dossier quotas or verification budgets.

### 8.3. Deadlines and concurrency

Each request needs an end-to-end deadline and appropriate timeouts for every dependency. A delayed request must not wait indefinitely in a queue only to change credentials after the user has moved to another workflow.

An expired HTTP deadline does not prove background work did not happen. It is necessary to know whether the worker is still running, whether it can be safely cancelled, and where the outcome was committed. For credential-changing operations, outcome lookups and idempotency help handle this condition; do not automatically resubmit the entire job upon receiving a timeout.

## 9. Returning limit responses without leaking accounts

### 9.1. Use HTTP status codes matching what actually occurred

RFC 6585 defines `429 Too Many Requests` for sending too many requests within a given period and permits returning `Retry-After`. The RFC does not mandate whether limits are per IP or per account. 429 responses must not be cached. [Source: RFC 6585, Section 4](https://httpwg.org/specs/rfc6585.html#status.429).

Example for a public source or endpoint limit:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 60

{
  "code": "RECOVERY_REQUEST_LIMITED",
  "message": "You are sending requests too quickly. Please try again later."
}
```

The value 60 is an illustrative wait time in seconds. Do not promise an exact timestamp derived from a secret account counter if doing so reveals whether the account exists or someone has already used the flow.

Other scenarios to distinguish:

| Scenario | Reference response direction |
| --- | --- |
| Request exceeds allowed size | `413 Content Too Large`; do not attempt to read and process fully |
| Unsupported media type | `415 Unsupported Media Type` |
| Source exceeds published rate | `429`, with appropriate retry guidance |
| Required dependency unavailable | `503` or corresponding service error; do not pretend the OTP was wrong |
| Evidence invalid or no longer usable | Generic response per verification contract |
| Structurally valid async request accepted | May be `202`; does not mean a notification was sent |

### 9.2. Account quotas can create an enumeration channel

If existing accounts receive `429` after reaching a send limit while non-existent emails always receive `202`, an attacker can infer existence from the limiter itself. Remaining-attempt headers or exact countdowns can also leak this signal.

A design may apply pre-lookup candidate quotas to all identifiers under the same rules, then enforce actual delivery limits behind a generic acceptance response. External wording must be accurate: “If the information matches and the request is processed, you will receive instructions,” rather than asserting an email was sent.

This is not a license to accept unbounded work. Source, endpoint, and queue layers must still block excess load explicitly; the delivery tier may drop or coalesce internal work without exposing account-based reasons.

OWASP requires consistent responses for existing and non-existing accounts, while recommending throttling excessive automated sends and not locking accounts solely due to password reset requests. Quota policies must be built around those constraints. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Do not compare JSON content alone: timing, status codes, headers, polling behavior, and secondary notifications can all create differences. Adding a random sleep does not by itself prove a timing channel has been eliminated.

## 10. Resends, idempotency, and background cost caps

### 10.1. One request does not necessarily correspond to one message

Counting units must be defined explicitly:

- Number of API requests accepted.
- Number of new evidence issuances.
- Number of jobs written to the outbox.
- Number of calls to the delivery provider.
- Number of messages accepted or billed by the provider.

These counts can differ due to request coalescing, retries, or ambiguous delivery outcomes. Using a single “reset requests” counter for all of them makes budget control and investigation imprecise.

Notification workers should re-check job age and reserved budgets before sending. Do not clear a backlogged email queue by sending expired codes or arbitrarily extending TTLs to validate stale jobs.

### 10.2. Retries must not create extra sending authority

For requests with an idempotency key, the same operation must return the recorded result or continue that existing job rather than generating new tokens and messages each time. Keys must be bound to the context and request semantics, with length limits, TTLs, and total key caps so they do not become a memory-exhaustion surface.

Do not allow a key to be reused with a different target account, phone number, or operation. Do not store plaintext new passwords or backup codes inside idempotency records merely for payload comparison.

Idempotent retries still consume endpoint resources. Re-sending a message for an already-recorded job can be avoided, while still rate-limiting result-lookup requests.

If a provider times out, the message was not necessarily unsent. Use provider deduplication or status lookup capabilities where available; cap total retries and retry age. Do not refund every budget and retry indefinitely when the outcome remains unknown.

### 10.3. CAPTCHA and risk signals are supplementary layers

CAPTCHA or step-up checks can reduce some automated activity, but do not replace account, destination, and aggregate budget quotas. CAPTCHAs can also be solved by farms and add cost, latency, or accessibility barriers.

When using additional challenges, limit the challenge-verification API as well and avoid a fallback that silently skips checks when the CAPTCHA provider fails. The alternative path for legitimate users must be a workflow with an explicit assurance level.

## 11. When a limiter or deployment region fails

Fallback decisions must be documented per operation type:

| Failed component | Reference policy |
| --- | --- |
| Shared OTP attempt counter unreadable | Block verifications requiring a hard cap or use a designed equivalent fallback |
| Service-wide SMS budget unverifiable | Pause or use an explicitly bounded reserve budget |
| Edge source limiter unavailable | Application tier still enforces limits; do not implicitly admit all requests |
| Metrics observability service failing | Do not dump secrets into temporary logs; preserve mandatory audit constraints |
| One region loses connectivity | Do not recreate full quotas independently in another region |

A local fallback budget can preserve availability if total instances, duration, and maximum overrun are bounded. It is not equivalent to a global limit merely because the configuration name is the same.

Do not turn a limiter failure into permanent account lockouts or mass session revocations. Restrictions here target recovery actions that can no longer be safely controlled; normal sign-in or an already-established independent factor may follow a different policy.

Restarts, memory eviction, or HMAC key rotation can wipe counters. Treat this as part of correctness: unexpired state must be preserved or gracefully transitioned, rather than accidentally granting everyone a fresh set of attempts.

## 12. An illustrative policy and how to read it properly

The table below serves only to show how to express policies; the numbers are not default recommendations:

| Scope | Hypothetical policy | Meaning |
| --- | --- | --- |
| Network source, initiation endpoint family | Max 30 requests in a 60-second sliding window | Dampens bursts from one source; consider NAT |
| Requested identifier | Max 5 initiations in 15 minutes | Not reset by changing IP |
| Resend within valid session | 60-second cooldown | Does not mean only one message in the whole session |
| Email destination | Max 3 deliveries in 30 minutes | Counts actual delivery jobs and handles retries properly |
| Single OTP challenge | Max 5 accepted verification checks | Atomic counter within the challenge lifetime |
| Account, OTP operation family | Max 12 verification checks in 30 minutes | Prevents multiplying budgets by creating new challenges |
| Password hashing tasks | Finite concurrent tasks per capacity | Protects CPU and memory, not just request rate |

Account and destination limits can be deliberately exhausted by attackers to delay a user's recovery. Evaluate impact scope, recovery windows, risk signals, and established independent recovery paths. Do not solve this by dropping quotas whenever a user claims “I am the account owner.”

Thresholds need an owner, counting unit, algorithm, scope, TTL, and failure behavior. A value like `limit=5` fails to specify a policy unless it is clear what it counts and whether it multiplies across regions, aliases, or new sessions.

## 13. Observability and operational scenarios

Track accepted requests, rate-limited requests, verification checks, deliveries, costs, queue depth, and dependency latency. These can be grouped by route family, limit type, delivery channel, and tenant under appropriate access controls.

Do not place tokens, OTPs, passwords, phone numbers, or plaintext emails in metric labels. Even with HMAC, a per-identifier label creates high cardinality and requires access and retention management. Aggregate operational metrics and investigative event records may have different retention needs.

End-to-end example: a botnet uses many IPs to target the same account that has lost MFA.

1. IP limits slow down individual sources but do not suffice to block a distributed campaign.
2. Identifier and account quotas keep initiation counts within permitted bounds.
3. Destination budgets prevent unbounded emails or SMS from being sent.
4. The recovery context is bound before permitting OTP guesses; the hard cap is not reset by each resend request.
5. Once the user completes the flow, stale requests cannot reuse evidence or trigger additional changes.
6. If the limiter store fails, the system halts the sensitive branch per the designed policy rather than turning an outage into unlimited guessing authority.

Well-designed request limits protect evidence, recipients, and resources alike. Limits must collectively cover a business action across gateways, APIs, queues, and providers—while ensuring recovery responses do not become a tool for account enumeration or remote user lockouts.
