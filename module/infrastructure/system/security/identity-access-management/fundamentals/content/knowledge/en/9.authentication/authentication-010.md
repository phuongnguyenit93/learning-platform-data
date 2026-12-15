# Brute-force protection

Brute-force protection is a set of measures that restrict repeated credential-testing attempts aimed at guessing a secret or finding a usable credential. In identity and access management (IAM), the goal of this mechanism is to reduce account takeover opportunities, protect authentication resources, and maintain availability for legitimate users.

A naive “lock account after five wrong tries” counter solves only part of the problem. Attackers can rotate network addresses, make very few attempts across many accounts, or intentionally lock out other people's accounts. Therefore, attempt limits, anomaly detection, additional authentication, and controlled recovery paths must be designed together.

## 1. Behaviors to distinguish

The following forms of abuse can all appear at a login screen while producing distinct signatures:

| Behavior | Typical testing pattern | Notable signals | Limitation of counting failures per account alone |
|---|---|---|---|
| Direct password guessing | Trying many passwords against one or a few accounts | Many failures concentrated on one identifier | Effective, yet easily abused to lock out victims |
| Password spraying | Trying a few common passwords across many accounts | Many accounts probed, each with few failures | No single account may hit the threshold |
| Credential stuffing | Trying identifier–password pairs leaked elsewhere | Many distinct pairs; sometimes succeeds on first try | Fails to detect every login using a valid password |
| Guessing OTP or recovery codes | Trying many values within a limited code space | Repeated code checks in one transaction or account | Password counters do not cover this step |
| Exhausting auth resources | Sending many requests triggering CPU, memory, or external calls | Rising queues, latency, password verification count | Per-account locks may still leave the whole system unprotected |

Online brute-force passes through the system's authentication endpoints and can be rate-limited. Offline brute-force occurs after an attacker has obtained verification data, such as a password hash database. Login API rate limiters cannot stop offline guessing; protecting password data, choosing proper hashing mechanisms, and secret management remain independent layers.

Similarly, stealing an authenticated session bypasses the password step altogether. Brute-force protection must work alongside session protection, MFA, and credential lifecycle management rather than being treated as a defense covering every form of identity takeover.

## 2. Thinking in attempt budgets

Every request admitted to the verifier creates an opportunity to test a secret. Protection design must answer three questions:

1. How many attempts is an entity allowed within what timeframe?
2. Does that limit hold when requests arrive from multiple sources and multiple servers?
3. How do legitimate users proceed when the password path is throttled?

For a uniformly distributed random code in a space of `N` values, if only one value is valid and an attacker tries `q` distinct values while the code remains valid, the probability of guessing correctly is:

```text
P(success) = min(q, N) / N
```

This is a simple model for random codes. If multiple codes are valid concurrently—such as multiple OTP time steps—evaluate the entire set of accepted values. Do not apply this formula directly to user-chosen passwords because password distributions are non-uniform. Credential stuffing can also hit a valid password immediately.

A limit of “ten tries per server” turns into dozens of tries if multiple servers handle requests. A limit of “five tries per code sent” becomes unlimited if resending a code unconditionally creates a fresh budget. Counting units and budget scope dictate a policy's real effectiveness.

Attempt budgets also differ from serving capacity. A system can cap attempts per account to curb guessing while separately capping concurrent password checks to prevent CPU or memory exhaustion.

## 3. Selecting multiple limiting dimensions

One request source does not equal one person. Many users can share an IP via NAT; one attacker can use countless IPs. Combine dimensions that observe meaningfully different things.

| Limiting dimension | Purpose | What to watch out for |
|---|---|---|
| Network source or source group | Block high-volume senders, protect resources | Shared IPs, proxies, and address changes can cause misclassification |
| Login identifier within tenant | Spot multiple sources targeting one account | Do not let outsiders easily trigger prolonged account locks |
| Identifier and source pair | Curb repeated attempts from one source at one target | Insufficient against distributed attacks |
| Authentication transaction or challenge | Limit OTP, recovery code, or step-up attempts | Creating a new transaction must not wipe account-level budgets |
| Tenant or application | Preserve fairness across customer units | One attacked tenant should not starve capacity of other tenants |
| System-wide and concurrent verifications | Protect service under heavy load | Needs allocation so legitimate users still get through |

Identifiers must be normalized strictly per the system's lookup rules. If the system treats two representations as the same account, counters must reflect that. Do not arbitrarily lowercase all usernames or alter email rules in ways that diverge from real identity lookup.

In multi-tenant environments, login-name keys must include the server-validated tenant. Never let an arbitrary tenant field in a request create fresh budget namespaces to evade limits.

Example internal key structure:

```text
identifierTag = HMAC(secretKey, encode(tenantId, canonicalLoginName))

source:<trusted-source-key>
identifier:<tenant-id>:<identifier-tag>
pair:<tenant-id>:<identifier-tag>:<trusted-source-key>
challenge:<server-issued-challenge-id>
```

`encode` must unambiguously delimit fields so two distinct pairs cannot produce the same input string. HMAC avoids storing raw identifiers in keys and hampers offline rainbow-table reversal when the secret key is protected. This value remains correlatable behavioral data requiring access control and retention limits.

Source addresses must also come from trusted proxy chains. Directly trusting a client-sent `X-Forwarded-For` header lets attackers spoof a fresh “source” on every request.

Do not rely on self-asserted device cookies as sole proof to grant new budgets. Device signals can supplement risk assessment; their weight depends on issuance, protection, and account binding.

## 4. Placing defense layers in the right order

An authentication flow can be structured as follows:

```mermaid
flowchart TD
    A[Login request] --> B[Check size and structure]
    B --> C[Source and capacity limits]
    C --> D[Check identifier and pair budgets]
    D --> E{Allowed to verify?}
    E -->|No| F[Return policy-defined limit response]
    E -->|Yes| G[Verify credential]
    G --> H{Result valid?}
    H -->|No| I[Update failure signals and return generic error]
    H -->|Yes| J[Evaluate MFA or step-up requirements]
    J --> K{All steps complete?}
    K -->|Not yet| L[Challenge with independent attempt budget]
    L --> J
    K -->|Yes| M[Issue session per IAM policy]
```

Gateway limits shed bulk traffic early. Authentication-service limits understand identifiers, challenge states, and business rules. Both layers complement each other; gateway checks cannot replace account-level budgets.

Enforce limits on every path capable of verifying the same secret type: web UI, mobile app, legacy APIs, and admin login flows. If one forgotten endpoint accepts unlimited tries, attackers can target it even when the main UI is hardened.

Do not issue a full session upon password match when policy also requires MFA. “Correct password” and “authentication completed” are two separate events.

## 5. Limiting and delay mechanisms

### 5.1. Fixed window, sliding window, and token bucket

| Mechanism | How it works | Advantages | Points to watch |
|---|---|---|---|
| Fixed window | Counts attempts in fixed time buckets | Easy to implement, low state | Bursts can straddle bucket boundaries |
| Sliding window | Counts attempts over a trailing window from now | Tighter enforcement over continuous spans | Consider storage cost and approximation trade-offs |
| Token bucket | Each attempt consumes a token; tokens refill at a set rate | Controls sustained rate plus bounded burst | Must tune both capacity and refill rate |

Fixed windows are not inherently wrong, but boundary behavior must be understood. Allowing five tries per fixed minute permits five tries at the end of one minute and five at the start of the next—ten tries in a very short interval.

Token buckets clearly separate two parameters. Large capacity permits large bursts even at a low refill rate. Documenting only “one attempt per second” while omitting capacity leaves the policy incomplete.

### 5.2. Progressive delays

After consecutive failures, the system can increase waiting time before permitting the next try. An illustrative model:

```text
delay(n) = min(delayMax, delayBase * 2 ^ max(0, n - threshold))
nextAllowedAt = serverTime + delay(n)
```

`n`, threshold, penalty decay period, and maximum delay must be defined in policy. Actual computation must guard against integer overflow and use trusted system time.

Do not tie up a thread or database connection with a long sleep for every penalized request. Storing the next-eligible timestamp and failing fast on premature requests avoids turning delays into a resource-exhaustion vector.

Do not extend an account's lock duration by default on every already-blocked request. If simply sending extra requests pushes a victim's `nextAllowedAt` forward, attackers can keep the account unusable. Abusive sources can keep accumulating penalties, while account-wide rules need caps and clear recovery paths.

### 5.3. CAPTCHA and additional authentication

CAPTCHA raises automation costs yet can be bypassed and hurts accessibility. Never treat CAPTCHA as the sole condition for bypassing attempt limits.

MFA lowers account takeover risk when passwords are guessed or leaked. The MFA step itself still needs attempt budgets, challenge expirations, and replay protection. Repeatedly sending push prompts can also enable fatigue abuse.

If allowing alternate methods like passkeys or recovery flows, those paths must verify identity independently per policy. Knowing a username, passing a CAPTCHA, or holding a device cookie is insufficient to unlock and issue a session.

## 6. Avoiding turning account lockout into a denial-of-service tool

Suppose a system locks an account for a day after five wrong entries. An attacker only needs an employee's username to block that employee from accessing the system without knowing the password.

Designs must balance anti-guessing with availability:

- Prefer limiting by source and source–identifier pair when signals show a specific source abusing the system.
- Use account-level signals to spot distributed attacks and trigger temporary restrictions or stronger authentication requirements.
- Cap impact duration and clearly specify penalty decay rules.
- Provide verified recovery paths with separate budgets and auditing.
- Limit email, SMS, or security alert sends to prevent abuse amplification.

Source-only limits fail against distributed attacks. Putting every reaction onto the entire account raises denial-of-service risk. Layers must coordinate by scenario rather than discarding either dimension.

Do not automatically revoke all active sessions merely because a stranger enters wrong passwords. Login failures do not prove account takeover. When other risk evidence exists, IAM can demand reauthentication or revoke sessions under a separate incident policy.

Support-assisted unlocks require verifying the requester and keeping an audit trail. If support clears counters based only on public info, the support desk becomes a bypass around the defense.

## 7. Defining counted events precisely

Distinguish at least three data categories:

1. Request and capacity budgets: checked before expensive processing.
2. Secret-attempt budgets: consumed when the system admits a verification attempt.
3. Failure and risk signals: updated from verification outcomes and context.

If counters only increment after password checking, concurrent requests can all read the stale count and enter the verifier together. Checking and reserving budget must occur atomically prior to checking the secret.

Attempt budgets can count both right and wrong tries, since both spent a verification opportunity. Failure counters serve a different role and update strictly per defined outcomes. Malformed requests can spend source budget without automatically counting as wrong passwords against an account.

Successful login can decay part of consecutive failure state. Never wipe all source history, request quotas, or campaign flags just because one login succeeded. A source testing leaked credential pairs can interleave valid logins to game an overly broad reset rule.

Correct password with wrong OTP must not be logged as wrong password. Knowing which step failed drives accurate responses and investigation. Still, detailed internal logs do not mean returning all those reasons to the client.

When a client drops the connection after the verifier ran, do not refund budget unconditionally. If disconnecting refunds tries, intentional clients can exploit it. Refund rules must reflect whether verification was admitted or executed, not solely whether the client received the response.

## 8. Counters in distributed systems

### 8.1. Atomicity

The following pattern has a race condition if the two steps are unprotected:

```text
if readCounter(key) < limit:
    incrementCounter(key)
    verifySecret()
```

Multiple servers can read the same value and all proceed. Instead, use an atomic decision operation that returns allow/deny and updates state per contract.

If requests span multiple limiting dimensions, decide whether updates must be atomic across all dimensions. An atomic operation on one key does not guarantee atomicity across multiple keys, partitions, or geographic regions. You can establish an authoritative budget for the account and treat source limits as supplemental layers, while understanding each layer's error bounds.

A decision operation may also return policy version and retry-after time. This helps servers enforce uniformly without reading state and computing differently under mismatched config versions.

### 8.2. Time, TTLs, and key cardinality

Short-term state needs TTLs aligned with observation windows and restriction durations. Avoid storing permanent keys for every externally supplied username. Attackers can send countless distinct identifiers to fill state storage even at one request per identifier.

Bound input length, apply source limits before creating excessive state, set TTLs, and control capacity. Also monitor key evictions under memory pressure, because losing state weakens enforcement.

Never use client-supplied timestamps to evaluate windows. Across multi-node systems, unify time sources or tolerate and bound skew. Data loss across restarts must not inadvertently open huge budgets without fallback layers.

### 8.3. Multiple geographic regions and dependency failures

If each region independently grants the full budget, total allowed tries scale by the number of regions. Use a central decision point or allocate bounded sub-budgets whose sum is controlled. Eventual consistency works for some detection stats, but does not enforce a strict global attempt cap.

When the counter store is unavailable, policy must define risk-based behavior. Allowing everything drops protection; denying everything disrupts logins. Options include conservative local limits, shedding capacity, prioritizing methods with stronger evidence, or temporarily denying sensitive flows.

Emit degraded-mode signals so operators know fallback policy is active. Never silently switch to unlimited tries when a counter check times out.

## 9. Pseudocode for a login flow

The example below illustrates component responsibilities, not production-ready code. `reserveAttemptAtomically` must be implemented according to the chosen state store and consistency model.

```text
function authenticate(request):
    validateBoundedInput(request)
    tenant = resolveTrustedTenant(request)
    source = resolveSourceThroughTrustedProxies(request)

    if not sourceLimiter.allow(source, tenant):
        return genericThrottledResponse()

    loginName = canonicalizeUsingIdentityRules(request.loginName)
    identifierTag = keyedIdentifierTag(tenant, loginName)

    decision = attemptGate.reserveAttemptAtomically(
        tenant,
        identifierTag,
        source,
        serverTime()
    )

    if not decision.allowed:
        auditThrottled(identifierTag, source, decision.internalReason)
        return genericThrottledResponse()

    slot = verifierCapacity.tryAcquire()
    if slot is absent:
        auditCapacityRejected(identifierTag)
        return genericTemporarilyUnavailableResponse()

    try:
        account = identityStore.find(tenant, loginName)
        verifier = account.passwordVerifier if account exists
                   else boundedDummyPasswordVerifier

        secretMatches = verifier.check(request.password)

        if account is absent or not secretMatches:
            riskState.recordCredentialFailure(identifierTag, source)
            auditCredentialFailure(identifierTag, source)
            return genericAuthenticationFailure()

        requirements = authenticationPolicy.requirements(account, source)

        if requirements.needAdditionalFactor:
            challenge = issueBoundChallengeWithIndependentLimits(account)
            return additionalAuthenticationRequired(challenge)

        riskState.recordCompletedAuthentication(account, source)
        return issueSessionAfterPolicyChecks(account)
    finally:
        verifierCapacity.release(slot)
```

Key characteristics to note:

- Identifier limiting runs even for non-existent identifiers to avoid obvious differences in limiting behavior.
- Dummy verification reduces easily observable timing gaps between existing and non-existing accounts. It must be protected by load limits just like real verification; it does not guarantee strictly identical response times.
- In the example, reserved budget remains consumed if a capacity slot is unavailable. That is a conservative choice to document; other implementations may have controlled refunds without letting refunds become a limit bypass.
- Accounts with valid passwords must still satisfy account-status and MFA checks before session issuance. Those detailed checks belong to IAM policy and must never be skipped just because the limiter admitted the request.
- Challenge completion has its own verification flow; the pseudocode does not imply receiving a challenge means login succeeded.

## 10. Example: one account probed from multiple sources

Suppose an admin portal has an illustrative policy: each identifier–source pair gets at most five attempts in a 60-second sliding window. The system also maintains account-level signals, source limits, and separate capacity limits. These numbers only explain decision flow, not a default config suitable for every app.

| Scenario | Pair-limit outcome | Role of other layers |
|---|---|---|
| Source A tries 5 wrong passwords on account X in 20s | Five attempts consume the budget | Raises failure signals for X and A |
| Source A sends a 6th attempt at 25s | Throttled before verification | Avoids running expensive password check |
| Source B switches to trying X | Has a different pair budget | Account-level signals must detect X being hit from multiple sources |
| Source A tries many other accounts | Each pair may stay below threshold | Source limits and spray detection defend the multi-account dimension |
| Owner of X enters right password from A while pair is exhausted | Not verified via this path | Needs clear message and alternate auth path if supported by policy |
| Another deployment region receives requests for X | Must not create a brand-new global budget | Distributed mechanism must enforce published scope |

In a sliding window, attempts expire only after their individual timestamps age out. You cannot assume flipping to the next clock minute wipes all five tries.

If X is detected under multi-source probing, the system can temporarily restrict the password path or require a stronger enrolled method. Any alternate path must resist guessing too; if recovery codes lack limits, password protection merely shifts the weak spot elsewhere.

## 11. Covering related authentication steps and methods

### 11.1. OTPs and code resends

Limit wrong entries per challenge while maintaining an account- or purpose-level budget across multiple challenges. Resending codes needs separate limits on frequency and notification volume.

Do not let “resend” clear account-level counters. Challenges must bind to the exact account, purpose, and transaction; a code issued for password reset must not by default approve an administrative action.

### 11.2. Account recovery

Forgot-password flows must protect both notification requests and verification of recovery codes or tokens. Use appropriate public responses to avoid disclosing account existence. Notification limits must not become a way for strangers to delete or replace registered authenticators.

Rotating a credential does not automatically erase all signs of an abuse campaign. Decide separately on invalidating old recovery tokens, revoking sessions, and updating risk state.

### 11.3. SSO and identity federation

Applications using SSO usually do not verify user passwords directly; the IdP owns protecting that step. Applications still need rate limits on login-initiation, callback, and message-processing endpoints to protect their own resources.

Rate limiting does not replace checking signatures, issuers, audiences, transaction state, or protocol replay protection. When returning errors in OAuth/OIDC or other federation protocols, preserve the protocol contract rather than turning every error into a web login screen response.

### 11.4. Workload identities and service accounts

Clients authenticating with secrets or keys can also face repeated guessing. Apply limits appropriate to clients and sources, protect token issuance endpoints, and monitor failed client authentications.

Never require CAPTCHAs for non-interactive processes. Implement retry with backoff, credential expiration management, and secret rotation. A buggy rollout causing thousands of instances to retry in lockstep can create attack-like load even from a configuration fault.

## 12. Client responses and anti-enumeration

A generic public failure message might be:

```json
{
  "message": "Unable to sign in with the provided credentials."
}
```

When rate-limiting, a different message can advise waiting before retrying without confirming account existence. If using HTTP `429` and retry metadata, behavior must be consistent across equivalent public scenarios; do not expose exact thresholds or internal counter details.

Anti-enumeration must consider status codes, bodies, response times, redirects, and outbound notifications. For example, returning “locked” only for existing accounts while returning “wrong credentials” for non-existent ones reveals account existence.

There is no need to hide every detail from someone who already proved identity over a trusted channel. The point is separating public pre-authentication responses from information permitted after suitable evidence is presented.

Bound inputs early and avoid leaking sensitive details in errors. Never put passwords, OTPs, tokens, or client secrets into diagnostic responses or logs.

## 13. Monitoring and operations

Events should distinguish requests blocked pre-verification, failed verifications, correct passwords awaiting MFA, and completed authentications. Collapsing everything into `LOGIN_FAILED` makes it hard for operators to tell whether the system is stopping attacks or blocking users.

An internal event might contain:

```text
eventType: AUTH_ATTEMPT_THROTTLED
time: <server timestamp>
tenantId: <tenant identifier>
identifierTag: <pseudonymous identifier>
sourceTag: <approved source representation>
flow: PASSWORD_LOGIN
reason: PAIR_BUDGET_EXHAUSTED
policyVersion: <active policy version>
correlationId: <server-generated request correlation>
```

Never store passwords, OTPs, recovery tokens, session cookies, or secrets. Network source data and pseudonymous identifiers still require protection, retention limits, and operational access controls.

Useful metrics include per-flow throttle rates, verifier load, counter-store latency, fallback policy activations, and authentication completion rates. Use bounded-cardinality metric labels; never turn every username or IP into an unbounded label.

During investigations, combine patterns: one source hitting many accounts, many sources hitting one account, OTP error spikes, notification spikes, and suspicious successes after failure streaks. A valid password after many failures could be a user remembering their password or a successful takeover; gather more context before concluding.

Also monitor impact on legitimate users, such as access recovery time and block rates on shared networks. Optimizing solely for blocked requests can make policies look effective while hurting real user access.

## 14. Scenarios to verify during deployment

Verification should run in authorized environments with test accounts and explicit load bounds. Confirm end-to-end flow behavior, not just counter-increment functions.

| Scenario | Behavior to confirm |
|---|---|
| One source probes one account continuously | Once threshold hits, subsequent attempts follow policy before reaching verifier |
| Multiple sources target one account | Account-level signals and budgets still take effect |
| One source makes few tries across many accounts | Source limits or spray detection flags the pattern |
| Concurrent requests near threshold | No budget overshoot from non-atomic read-then-update |
| Requests straddling time boundaries | Behavior matches selected window algorithm |
| Spoofed source address header | Client cannot forge a new trusted source |
| Existing vs. non-existent accounts | No obvious public differences usable for enumeration |
| Valid logins interleaved with failures | Does not clear all abuse indicators on the source |
| Resending OTP or creating new challenges | Does not grant infinite account-level attempt budget |
| Counter store disconnect or restart | Fallback policy and operational signals work as designed |
| Secondary login endpoint or legacy app | No secret-checking path bypasses limiting layers |
| Many users sharing a network | Does not cause broad blocks beyond accepted impact |
| One tenant under attack | Does not consume capacity reserved for other tenants |
| Support unlock workflow | Only authorized staff with proper evidence can execute |

## 15. Decisions that must be explainable

A solid brute-force protection design must explain why specific limiting dimensions, budgets, time windows, and responses were chosen. Values must stem from authentication flow traits, account sensitivity, verifier capacity, and real usage data rather than copying universal magic numbers.

Before considering the mechanism complete, ask yourself:

- If an attacker continuously rotates sources, what still protects the target account?
- If an attacker knows a username but not the password, how long can they lock out the victim?
- If challenges are recreated, retried, or routed across regions, can attempt budgets reset?
- If the password is right but MFA is missing, what access did the system grant?
- If the state store fails, who knows the system shifted to a fallback policy?
- With what evidence can a legitimate user regain access, and how is that flow protected?

Brute-force protection directly links security and availability in IAM. Multi-dimensional limits curb guessing opportunities, consistent counters preserve budgets, MFA limits damage from leaked passwords, and controlled recovery keeps legitimate users able to access their accounts.
