# Username recovery throttling — Rate limiting username recovery requests

## 1. Why throttle a flow that only looks up a username?

In the **Username Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, username recovery helps users find their username through an established recovery channel. This operation does not necessarily alter passwords, MFA, or passkeys, yet it can still expose the relationship between a person, a contact address, and an account.

For example, a user enters an email to receive username recovery instructions. Without controls, an automated program can probe millions of addresses, flood a victim's inbox, incur SMS charges, or exhaust recovery service resources.

**Throttling** is controlling the pace and volume of operations within defined scopes. In this flow, at least two distinct kinds of work must be bounded: accepting public requests and performing lookups plus sending recovery information. An API accepting few requests does not guarantee few messages sent if each request can spawn multiple notifications.

OWASP recommends that forgot-password flows provide consistent responses, avoid timing differences, and implement controls against automated requests to prevent account enumeration and contact-channel flooding. This lesson applies those principles to username recovery; the thresholds and implementation models below are illustrative designs, not a standalone standard for username recovery. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

The goal is not merely reducing traffic. A good design protects legitimate users' ability to recover access, without turning quotas into a way for outsiders to lock accounts or discover who registered for the service.

## 2. Identifying impact and authorization boundaries

A username may be public in one product yet sensitive data in another. Even when usernames are public, confirming that one belongs to a specific email can still disclose unpublished information.

| Abuse behavior | Consequence | Required control point |
| --- | --- | --- |
| Probing lists of emails or phone numbers | Account enumeration, identity correlation | Consistent public responses and per-source limits |
| Repeatedly sending to one address | Harassment, inbox flooding, or financial cost | Quota per actual destination and cooldown |
| Rotating IPs while keeping one target | Bypassing IP-only limits | Independent limits per destination and transaction |
| One source probing many targets | Broad enumeration and increased lookup load | Source budget, total load limits, and behavioral checks |
| One address linked to multiple accounts | One request spawning many emails or leaking account relationships | Fan-out limits and post-verification disclosure rules |
| Intentionally exhausting a victim's quota | Blocking legitimate users from receiving instructions | Preserve valid links, avoid sign-in lockouts, provide support path |
| Worker resending after timeout | Duplicate sends despite API rate limits | Idempotency and delivery budgets at the execution layer |

Passing CAPTCHA or having remaining quota is not proof of account ownership. Throttling only decides whether to execute a task; it never allows bypassing recovery channel verification.

Username recovery also does not create a sign-in session. If a link is used to display the username after verification, that link's authority serves solely that purpose. Password resets, MFA changes, or lost passkey handling still require their respective flows and evidence.

Recovery information must only be sent to a channel validly established for the account. Never send the username to an arbitrary `callbackEmail` appended by the caller to the request.

## 3. Splitting limits across stages

Everything should not be lumped into a single `recoveryAttempts` counter. You must know whether a counter measures requests, jobs, notifications, or secret verification attempts.

| Stage | Resource to protect | Illustrative limit unit |
| --- | --- | --- |
| Receiving public requests | Connections, CPU, memory, anti-bot layer | Requests per source and across the endpoint |
| Admitting jobs | Queues, storage capacity, background load | Jobs per source, input, and tenant |
| Looking up information | Identity store, account-binding service | Lookups and number of objects read |
| Sending notifications | Recipient inbox, provider fees, sender reputation | Sends per destination, channel, tenant, and global service |
| Verifying PIN or token | Recovery secret and verification resources | Attempts per transaction, source, and identified account |
| Displaying results post-verification | Identity-linking data | Permission uses, lifetime, and data scope |

For instance, a request might be accepted without generating another email because it is in cooldown. An email accepted by the provider may not yet have reached the inbox. A wrong PIN attempt is not equivalent to sending a new email.

Events and metrics need names reflecting exact units: `request_received`, `job_admitted`, `delivery_reserved`, `provider_accepted`, `verification_failed`. Avoid calling all of them "recovery succeeded."

Do not lock accounts, revoke sessions, or delete authentication methods merely due to high volumes of unverified username recovery requests. Doing so lets outsiders impact accounts without holding any proof.

## 4. Choosing rate-limit keys for the right entity

### 4.1. Request source

IP rate limiting helps as an initial layer but is insufficient. Many users may share a school or corporate IP; conversely, an attacker can distribute requests across many IPs.

You can combine IP, server-issued browser context, and behavioral signals. Browser cookies can be cleared and must not serve as the sole layer. Grouping network ranges, especially IPv6, requires evaluating collateral blocking impact rather than picking a prefix and treating everyone inside as one actor.

Source addresses must be resolved through trusted proxy configuration. Never trust an `X-Forwarded-For` value set directly by an external client; otherwise, the client can change its rate-limit key on every request.

### 4.2. Unresolved input before knowing whether an account exists

Before lookup, you can throttle by the candidate identifier entered by the user. This key must be generated for both inputs linked to accounts and inputs without links.

Conceptual example:

```text
candidateKey = HMAC(
    limiterKey,
    encode(purpose, trustedTenantScope, identifierType, normalizedInput)
)
```

`encode` must be structured clearly to avoid concatenation ambiguity. Purpose namespacing prevents mixing username recovery budgets with sign-in or password reset.

Using keyed HMAC avoids placing plaintext emails or phone numbers in limiter key names. An unkeyed hash does not stop dictionary probing over predictable email sets. Even with HMAC, keys and counters remain protected data, not fully anonymized data.

Inputs need length, format, and normalization-cost bounds. Never let very long strings or unbounded random inputs create unbounded keys in the limiter store. TTLs, storage bounds, and source budgets are needed before creating per-candidate state.

### 4.3. Resolved destination and identified account

After lookup, delivery quotas must rely on the actual destination or verified channel ID. This coalesces input variants pointing to the same mailbox and caps total notifications sent to a victim.

Normalization must match the product's registration and lookup rules. Do not automatically strip dots, remove `+...` suffixes, or lowercase entire email addresses unless the system has established those transformations as equivalent. Over-merging can wrongly throttle other users; failing to merge true aliases pointing to the same destination can create quota-bypass paths.

If a destination appears across multiple tenants, tenant-by-tenant limits may still permit excessive total traffic to one mailbox. A service-wide destination budget may be needed, with its state never exposed via public responses.

Per-account-ID limits remain useful once accounts are identified, but do not replace input keys in the unknown-username flow. An address shared across multiple accounts must be controlled at the destination level to avoid multiplying emails by account count.

Tenant scope must come from an accepted route or configuration. Do not let clients swap an arbitrary tenant field to create unlimited namespaces and evade limits.

## 5. Public responses without leaking account quotas

A poorly designed limit can become an account enumeration oracle. For example, the system returns `202` when an email does not exist, yet `429` when a real email has already received three messages. Even with identical friendly text, the status code leaks the difference.

The illustrative design separates two layers:

| Decision type | Decision data | What can be publicly exposed |
| --- | --- | --- |
| Source budget or endpoint total load | Independent of account existence | Can return `429` or appropriate overload response |
| Limit per candidate, destination, or account | Target state that must remain private | Generic response; do not disclose that sending was skipped |
| Lookup with no eligible matches | Account linkage data | Same generic response as requests processed in background |
| CAPTCHA or anti-bot checks | Based on source and behavior, not account existence alone | Consistent behavior for inputs with and without accounts |

Example generic response when a request is accepted or coalesced per policy:

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json

{"message":"Request accepted. Please check your registered recovery channel."}
```

The response does not promise an email was sent or delivered. Never include `accountFound`, username lists, sent count, or an account's cooldown timestamp.

When blocking due to source budget, an illustrative response is:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Cache-Control: no-store
Content-Type: application/json

{"message":"Too many requests from this source. Please try again later."}
```

RFC 6585 defines `429` for sending too many requests in a given time, allows `Retry-After`, and disallows caching this response. The RFC does not dictate how senders are identified or which algorithm counts requests. The 60-second value here is an application choice. [RFC 6585, Section 4 — 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

Do not add destination quota headers or a status-polling API allowing unverified callers to query the next send time. A public job ID should also never lead to states like "this email has no account" or "three usernames found."

### Timing differences are also a response

Do not look up accounts synchronously and call the email provider only on the matched branch while the unmatched branch returns immediately. Move resolution and notification delivery to the background layer so the intake path depends less on lookup results.

That alone does not guarantee identical timing distributions. Status codes, bodies, headers, sizes, and timing across branches must still be tested. Adding a random delay does not erase a large discrepancy measurable across repeated samples.

If delays are used, enforce resource bounds; do not hold unbounded threads or connections just to make responses look similar. When queues genuinely overload, capacity error responses must reflect system state, never account existence.

## 6. Algorithms and threshold policies

### 6.1. Choosing an algorithm by goal

| Mechanism | Advantage | Caveats |
| --- | --- | --- |
| Fixed window | Simple to understand, minimal state | Can allow two large bursts straddling a window boundary |
| Sliding window | Expresses limits over a moving interval | Higher state cost or requires controlled approximation |
| Token bucket | Permits a finite burst and gradual recovery | Capacity and refill rate are not equivalent to a fixed-window quota |
| Cooldown | Prevents rapid back-to-back sends to the same target | Does not replace total-count limits over longer periods |
| Pending job cap | Protects memory and queues | Does not by itself bound notifications sent |

Example token bucket with capacity `B`, refill rate `r`, and cost per request `c`:

```text
T_now = min(B, T_previous + r * max(0, now - lastRefill))

If T_now >= c:
    allow, new tokens = T_now - c
If T_now < c:
    deny under this budget
```

Computing, checking, and updating must be atomic on the bucket. Never read the token count from Redis or a database, decide in Java, and write back separately; multiple instances could consume the same quota slice concurrently.

Define the clock source and handling for backward clock jumps. Never allow a stored refill timestamp to move backward and double-count the same elapsed interval next time. When using approximate arithmetic or rounding, verify rounding error cannot grant extra deliveries beyond expectations.

### 6.2. An illustrative policy

Suppose an application chooses these layers as a baseline for measurement:

| Scope | Illustrative threshold | Behavior |
| --- | --- | --- |
| Request source | Token bucket capacity 5, refill 1 token per 30 seconds | May return `429` when empty |
| Candidate input | At most 3 new jobs in 10 minutes | Coalesce or drop repeated jobs, keep generic response |
| Destination address | At most 3 notifications in a sliding hour | Do not issue further sends when budget exhausted |
| Spacing per destination | At least 60 seconds between authorized sends | Reduces burst flooding into inbox |
| Tenant | At most 500 pending jobs of this job type | Stop admitting more per capacity policy |

These numbers are teaching assumptions, not universal safety thresholds. Tune them based on real usage frequency, delivery latency, abuse risk, channel cost, and false-positive blocking rate.

A source bucket with burst 5 and refill 1 token per 30 seconds can allow more than 20 requests in the first 10 minutes once initial tokens are counted. Never describe it as "at most 20 requests in any 10-minute window."

A quota of 3 notifications per hour and a 60-second cooldown also serve two different goals. Cooldown prevents inbox bursts; hourly quota prevents steady continuous sending over long spans.

### 6.3. Do not extend target penalties via blocked requests

If every rejected request sets `nextAllowedAt = now + 60 seconds`, an outsider can keep a mailbox in cooldown forever by polling steadily. In the illustrative design, destination cooldown is set only when an authorized send is granted, never pushed forward by ungranted requests.

The system can still escalate abuse scoring or throttle that source. What must be avoided is mixing penalties meant for the sending source with the victim's ability to receive instructions.

## 7. Multi-layer processing flow

```mermaid
flowchart TD
    A[Receive username recovery request] --> B[Validate size, format, and trusted source]
    B --> C{Source budget remaining?}
    C -- No --> D[Publicly throttle by source]
    C -- Yes --> E[Normalize input; compute candidate key]
    E --> F{Allow creating another job?}
    F -- No --> G[Generic response; avoid duplicate send]
    F -- Yes --> H[Admit into bounded queue]
    H --> I[Worker looks up valid recovery channel]
    I --> J{Permitted destination and data exist?}
    J -- No --> K[Close internally; do not expose lookup outcome]
    J -- Yes --> L[Reserve quota and create single delivery]
    L --> M{Delivery slot granted?}
    M -- No --> N[Record internal reason; do not send more]
    M -- Yes --> O[Send using stable delivery ID]
```

The public response need not wait for worker lookups or provider calls. Intake capacity failures such as full queues must be handled honestly; never claim a job was queued if durable persistence failed.

### 7.1. Java pseudocode for the intake point

```java
// Pseudocode: does not query account existence in this response path.
RecoveryResponse requestUsernameRecovery(RecoveryRequest request) {
    var scope = tenantPolicy.resolveTrustedScope(request.route());
    var source = sourceResolver.fromTrustedIngress(request);
    inputPolicy.requireBoundedWellFormedInput(request);

    var sourceDecision = requestLimiter.acquireAtomically(scope, source);
    if (!sourceDecision.allowed()) {
        return RecoveryResponse.sourceLimited(sourceDecision.publicRetryAfter());
    }

    var identifier = identifierPolicy.normalizeForLookup(request.identifier());
    var candidateKey = privateKeys.forUsernameRecovery(scope, identifier);
    var admission = candidateLimiter.acquireAtomically(candidateKey);

    if (!admission.allowed()) {
        return RecoveryResponse.genericAccepted();
    }

    var job = recoveryJobs.newScopedJob(scope, identifier, source);
    if (!recoveryQueue.tryPersistWithinCapacity(job)) {
        return RecoveryResponse.temporarilyUnavailable();
    }

    return RecoveryResponse.genericAccepted();
}
```

This is a processing-boundary example, not a runnable rate-limiter library. Size validation and early overload protection must also shield the normalization step; the pseudocode does not prescribe expensive work before source limiting.

Source budgets may be consumed even if a later step coalesces or fails. That is the cost of a processed request and must be clearly defined; not every quota layer should refund on error. Specifically, delivery-impacting quotas must have consistent mechanics to prevent over-issuing sends.

Jobs containing contact info remain protected data. Restrict queue read permissions, retention, and encryption per architecture; never put raw inputs in job names or metric labels.

### 7.2. Decisions at the delivery layer

The worker must resolve input into recovery-permitted data and a validly established destination. Then, within an appropriate atomic unit of work:

1. Check whether the job or corresponding delivery has already been processed.
2. Check destination quota, delivery spacing, and other mandatory send limits.
3. Reserve one send slot and persist a delivery record with a stable ID.
4. Persist the delivery task durably for execution after commit.

In-flight reserved slots must count against the appropriate budget; otherwise multiple workers will see free quota simultaneously and all send. When locking multiple records, use consistent lock ordering to avoid deadlocks.

In-memory limits local to a single instance scale linearly with instance count. If multiple regions process the same destination, a strict quota needs shared state or partitioned ownership enforcing the global cap; naive lazy sync can allow oversends.

Do not assume gateway buckets, quota stores, and queues all share one transaction. You can distinguish approximate admission layers from mandatory delivery budgets that must be enforced strictly. These guarantees must appear in design and tests.

## 8. Retries must not multiply notifications

Reserving quota does not mean the message has been sent. States such as `RESERVED`, `DISPATCHING`, `ACCEPTED`, `FAILED`, and `UNCERTAIN` can be used, with clear definitions aligned to the provider interface.

`ACCEPTED` should mean only that the provider accepted the request under its protocol, not implicitly that the email reached the inbox. Subsequent delivery events should be stored as separate states.

### Timeouts when calling the provider

Suppose a worker sends a notification and times out. The provider may already have accepted it. If the worker immediately refunds quota and creates a new delivery, one request can produce two emails.

If the provider supports idempotency, retries must reuse the exact same delivery ID per its contract. If unsupported, internal database transactions alone cannot guarantee external exactly-once delivery. Handle uncertain states, reconcile where data exists, and apply an appropriate bounded retry policy.

Do not release a reservation merely because an HTTP client missed a response. Refund the corresponding budget only when grounded evidence indicates the side effect never occurred and policy allows it. Also keep a separate attempt budget for send retries so provider failures cannot cause infinite retry loops even if notification quotas were refunded.

### Duplicate workers and expired leases

Stable delivery IDs and conditional state transitions help prevent multiple workers from spawning new tasks for the same delivery. However, a stale worker may keep running after its lease is considered expired. Leases must work together with idempotency or matching delivery guards; labeling something "job locked" is not enough to prove zero duplicates.

Retries need backoff, reasonable jitter, maximum attempts, and processing deadlines. Never keep sending expired instructions or accumulate unbounded backlogs during mail-system outages. When providers rate-limit, workers must honor their signals and sending contracts rather than spinning up more workers to force through limits.

### One request may match multiple accounts

If one recovery channel is permitted to link multiple usernames, do not send one email per account without bound. You can coalesce into one notification or require verification before showing a paginated, properly scoped list.

An email appearing as billing contact, invitee, or administrator does not automatically permit disclosing every linked username. Data selection policy must rely on established recovery bindings.

You must still bound queried records, payload size, and notification count. A per-request quota alone does not protect against a single request spawning hundreds of emails or oversized lists.

## 9. Preserving recovery capability for legitimate users

### Never use account lockout for unverified requests

Exhausting delivery quota should not make users lose access via valid passwords, passkeys, or MFA. If an account takeover incident must be handled, that is a separate decision with its own evidence and scope.

OWASP notes that account lockout mechanisms can be abused to cause denial of service against others. For public username recovery, especially avoid turning a sequence of unverified requests into a lockout penalty against the victim's account. [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

If a user still holds a valid session or an authenticator able to identify the account per policy, the product can let them view their username inside the authenticated flow. That avoids generating more public emails.

### Keep previously issued instructions usable

If a valid link was already sent and later requests hit cooldown, do not invalidate the earlier link merely because a new unverified request arrived. Otherwise, outsiders can continuously break instructions the legitimate user just received.

When using PINs or tokens to open results, secret-guessing limits are a separate layer. Resend requests must not reset attempt counters in a way allowing unlimited guessing, and exceeding delivery quotas must not automatically invalidate valid tokens.

### CAPTCHA is not a pass to bypass all quotas

CAPTCHA can help reduce automation at a point in time, yet it does not prove authority to receive account data. CAPTCHA tokens must be checked for scope, expiration, and replay resistance within the chosen mechanism's capabilities.

Do not let solving a CAPTCHA wipe out all destination quotas. Attackers can still solve or pay humans to solve challenges to flood inboxes. Also provide an accessible path for users having trouble with challenges instead of forcing everyone through one interaction type.

### Limiting the impact of destination quota exhaustion

A shared mailbox quota can be consumed by an outsider before the real user acts. This is an acknowledged trade-off: curbing spam while potentially delaying a legitimate request.

Impact can be mitigated by coalescing requests, keeping sent links valid, using finite recovery windows, offering alternative registered channels, and providing a support path. If reserving capacity for authenticated flows, access to that lane must come from accepted independent proof—never just a freshly created cookie or a `priority=true` parameter.

Alternative channels also need separate budgets and overall caps. Do not turn "try SMS instead of email" into unlimited sending through another provider.

## 10. Behavior when limiters or queues fail

Designs must pre-define degraded modes instead of silently opening unlimited sending whenever the quota store stops responding.

| Failure | Illustrative handling |
| --- | --- |
| Source-layer limiter unreadable | Use bounded local fallback protection or pause per capacity policy |
| Delivery quota store cannot determine remaining slots | Do not allow unlimited sending; defer work within bounds or halt sends |
| Queue full | Overload response based on intake capacity, not account existence |
| Provider transient failure | Bounded retries on the same delivery; control quotas and uncertain states |
| Cache lost or service restarted | Do not assume every target just received a fresh full delivery budget |
| One tenant dominates backlog | Enforce caps and capacity isolation so the entire service does not stall |

Per-instance local limits can help shed emergency load, though total allowed throughput scales with instance count. Do not use local limits to claim strict enforcement of a service-wide destination quota.

If returning a generic response for a job accepted yet delayed by errors, bound hold duration and track outcomes. Never promise an email was sent without corresponding evidence.

Restarts, HMAC key rotations, or limiter namespace changes can break continuity with old counters. Plan versioning transitions so you do not accidentally grant a full fresh quota burst during an active attack.

## 11. Example: multiple sources targeting one mailbox

Suppose a recovery mailbox has several valid input identifiers pointing to it. Examining only the delivery layer, the jobs below have already passed earlier admission limits. Destination policy is at most 3 notifications in a sliding hour and at least 60 seconds between granted send slots.

| Relative time | Request at delivery layer | Decision |
| --- | --- | --- |
| Second 0 | No send slots in window yet | Reserve 1st send slot; set next send no earlier than second 60 |
| Second 20 | Another job also points to that target | Do not reserve another slot; do not push cooldown to second 80 |
| Second 61 | Hourly quota remains and cooldown passed | May reserve 2nd slot |
| Second 122 | Hourly quota remains and cooldown passed | May reserve 3rd slot |
| Second 183 | Cooldown passed, but 3 slots already used in hour | Do not reserve 4th slot |

Jobs arriving from different IPs do not change the mailbox quota. Entering different aliases also creates no fresh budget once the delivery layer resolves them to the same target.

Public callers still receive neither username lists nor destination quota status. Information is delivered only through valid recovery flows, and valid already-sent instructions are not canceled by new unverified requests.

If three slots consist of two provider-accepted sends and one uncertain timeout, do not report that only two slots were used and immediately permit another send. Distinguish reserved slots, send attempts, accepted sends, and actual delivery outcomes.

This example shows why source limits and destination limits complement each other. Source limits curb traffic any single caller can generate; destination limits protect contact channels even against distributed callers.

## 12. Observability without creating new leaks

Internal reason codes may include `SOURCE_LIMITED`, `CANDIDATE_COALESCED`, `DESTINATION_COOLDOWN`, `DESTINATION_QUOTA_EXHAUSTED`, `QUEUE_CAPACITY_REACHED`, and `PROVIDER_OUTCOME_UNKNOWN`. They serve operations and should not necessarily be returned verbatim to unverified callers.

Useful metrics include:

- Request volume, source-limited rate, and input-coalesced rate.
- Pending job count, processing latency, and intake rejection rate.
- Delivery slots reserved, blocked by cooldown, blocked by quota, and send attempts.
- Provider acceptance rate, delivery failure rate, and uncertain outcomes.
- Rate of users completing result viewing after verification, support escalations, and false-positive signals.
- Response-time distributions on matched vs. unmatched branches inside controlled test environments.

Do not use individual emails, phone numbers, usernames, or candidate keys as unbounded-cardinality metric labels. When event correlation is needed, use internal IDs with appropriate access controls and bounded retention.

Aggregate dashboards should clearly label denominators and units. "90% of requests accepted" does not mean 90% of users received an email; "provider accepted" also does not prove the user viewed the username.

Operational alerts can watch traffic spikes, many sources targeting one destination, one source probing many destinations, growing backlogs, or abnormal uncertain-delivery counts. A low `429` rate alone does not prove absence of abuse, because most destination-level decisions remain hidden behind generic responses.

## 13. Scenarios to test during implementation

The table below describes test criteria for an implemented system, not test results run against a specific application.

| Scenario | Observable outcome required |
| --- | --- |
| Same source probes many inputs without accounts | Still subject to source limits and intake capacity |
| Inputs with and without account links | No difference in public data disclosing existence |
| Target out of quota while source still has budget | No extra sends; no destination quota reason leaked via status, body, or headers |
| Multiple IPs target one destination | Total sends still obey destination budget |
| Multiple valid aliases map to one address | Delivery quota does not multiply by input string |
| Many legitimate users share an IP | False-positive impact is measurable; recovery and capacity policies fit |
| Client spoofs `X-Forwarded-For` | Cannot alter source identity resolved by trusted ingress |
| Long inputs or floods of random candidates | Cost, key count, and state retention are bounded |
| Requests repeatedly blocked during cooldown | Victim's next-allowed send timestamp is not continuously pushed back |
| Multiple workers see one remaining target slot | Only the allowed count is granted via atomic operation |
| Worker receives the same job again | Does not reserve extra quota or create new deliveries outside policy |
| Timeout after provider may have accepted | Does not blindly refund quota and send anew |
| Worker lease expires while old process still runs | Execution guards and idempotency handle duplicate-send risk |
| Provider persistently fails or rate-limits | Retries are bounded, avoiding unbounded backlogs and send attempts |
| One input links multiple accounts | Fan-out is bounded and only permitted data is disclosed |
| Solving CAPTCHA then sending repeatedly | Does not clear mailbox quotas or replace recovery channel verification |
| Resending request while prior token is still valid | Does not invalidate token solely because a new unverified request arrived |
| Wrong PIN attempts followed by resend | Does not reset counters in a way enabling unlimited secret guessing |
| Quota store or one region experiences outage | Degraded behavior does not open full unlimited delivery |
| Restart, namespace change, or HMAC key rotation | Does not inadvertently re-grant full budgets that needed preservation |
| Calling legacy API or alternative SMS channel | Still passes through appropriate limits, no unthrottled send endpoints |

Besides testing individual branches, inspect response distributions using multiple controlled samples; one matching timing measurement does not prove the absence of an enumeration channel. Also load-test queues and the delivery layer to confirm limiters work beyond single-path execution.

## 14. Decisions that must be documented

A username recovery throttling design must state: which stage each limit protects, what unit each counter measures, which keys identify sources and targets, which algorithms are used, and which operations must be atomic.

It must also state which decisions may be public, how account-state leaks are avoided, how retries work, and when delivery slots may be refunded. Behavior when quota stores fail must align with promised protections.

Throttling serves both abuse prevention and maintaining recovery availability. Proper limits curb account enumeration and contact-channel harassment, while keeping username lookup bound to appropriate proof without expanding into sign-in or authentication-method changes.
