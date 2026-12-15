# Rate limit authentication

## 1. What is authentication rate limiting for?

**Rate limiting for authentication** is controlling the number or pace of authentication requests processed within a defined scope. The scope can be an account, caller source, challenge, application, or the entire authentication service.

The goal is to restrict automated credential guessing and protect system resources. Verifying a password can consume CPU; sending an OTP can incur costs and disturb recipients. Consequently, failed login attempts are not the only metric that matters: code-delivery request counts, concurrent verification operations, and recovery flows must also be controlled.

For example, an API that stores passwords securely yet accepts unlimited online guesses still enables credential guessing. Conversely, permanently locking an account after a very low threshold can allow someone else to prevent legitimate account holders from signing in.

A good design balances abuse resistance, availability, and user experience. There is no single "requests per minute" number suitable for all authenticator types and all products.

NIST SP 800-63B describes rate limiting by authenticator type and consecutive failed authentication attempts. That consecutive-failure requirement must be distinguished from an endpoint's traffic limit within a time window. [NIST SP 800-63B — Rate Limiting](https://pages.nist.gov/800-63-4/sp800-63b.html#rate-limiting-throttling).

## 2. Abuse patterns to consider

| Abuse pattern | Characteristics | Why a single limit is insufficient |
|---|---|---|
| Online password guessing | Many attempts against one account | Limiting only by IP fails to protect the account when caller sources rotate |
| Credential stuffing | Trying account/password pairs leaked elsewhere | Each account may be tried only a few times while total traffic is high |
| Password spraying | Trying a few common passwords across many accounts | Counting failures per account alone may miss the cross-account pattern |
| OTP or recovery code guessing | Trying many values while a code remains valid | Code TTL does not by itself limit how many guesses are processed |
| OTP or MFA notification abuse | Sending many requests to the same recipient | Can incur cost, harass users, and cause accidental approvals |
| Authentication resource exhaustion | Triggering numerous hash operations or IdP calls | Limiting after expensive work does not adequately protect resources |

Rate limiting primarily affects requests passing through the service enforcing it. It cannot limit offline guessing if an attacker has already obtained password hashes. Protecting credential storage remains a separate control.

MFA does not replace rate limiting either. A flow with MFA can still suffer password guessing, code guessing, or notification flooding if appropriate limits are missing.

## 3. Distinguishing four types of controls

### Request rate limits

This limit counts requests received or permitted for processing within a time interval. It is useful for protecting endpoints, hashing services, messaging systems, and external dependencies.

A request with valid credentials still consumes traffic quota. If every success resets the entire quota, a client with valid credentials sending excessive requests can still exhaust resources.

### Consecutive failed authentication counters

This counter reflects attempts that fail to prove control of an authenticator or account per policy. It may track consecutive failures, a time window, or a specific challenge.

A connection error to an authentication service is not necessarily proof that the user entered wrong input. Distinguish credential failures from technical errors to avoid locking users out en masse during a dependency outage.

### Throttling or backoff delays

The system temporarily rejects further attempts or increases the required wait time before the next attempt. Retry eligibility time must be decided by the server, not based on client-side clocks or JavaScript state.

Do not hold an authentication handler thread sleeping for long periods just to introduce delay. Store the next-allowed timestamp and return a controlled response, freeing processing resources.

### Locking or disabling an authenticator

A failure threshold may trigger temporarily locking a flow, locking an account per policy, or disabling an authenticator pending recovery. This decision carries greater impact than normal traffic limiting.

Policy must specify what is locked, unlock conditions, and the recovery process. Locking an OTP challenge does not necessarily require locking all sessions and all authenticators of the same identity.

## 4. Combining multiple limit scopes

A practical model typically employs multiple control layers simultaneously.

| Scope | Purpose | Attention points |
|---|---|---|
| Verified network source | Restrict abnormal traffic from one source | Multiple users may share NAT or a proxy |
| Account identifier within realm or tenant | Protect one target from multiple guessing sources | Can be abused to make legitimate users wait |
| Account and authenticator | Control failures by authentication method | Do not improperly merge distinct methods or identity sources |
| MFA challenge or transaction | Limit attempts on a single code or step | Creating a new challenge must not clear all related aggregate limits |
| OTP or notification recipient | Prevent repeated sends and cost | Count deliveries, not only code verifications |
| Integrated client or application | Restrict an overly chatty application | Do not trust an unverified client-asserted `clientId` |
| Service-wide and concurrency limits | Protect shared processing capacity | Prevent one source from starving everyone else's resources |

If a request must satisfy multiple quotas, the system may proceed only when all required conditions allow it. An IP with remaining quota must not override a challenge that has exhausted its attempt limit.

### Identity scope must be explicit

The username `minh` may exist in two independent tenants or realms. A limiter key containing only the string `minh` can let activity in one tenant accidentally affect another.

Logical keys can be structured as:

```text
authentication:realm-an-phu:password:<account-key>
otp-verification:realm-an-phu:<account-key>:<challenge-id>
otp-delivery:realm-an-phu:<recipient-key>
```

This is an example key organization, not a mandatory format. Usernames must be normalized according to the application's identity rules; do not arbitrarily apply one case-folding rule across all identifier types.

For unauthenticated accounts, the system may have to start from the presented identifier rather than a verified account ID. Design handling for nonexistent identifiers without disclosing an account list or creating unbounded storage keys.

A protected derived key can be used to avoid storing emails or phone numbers directly in the limiter store. Even so, that key still needs protection, cardinality limits, and appropriate retention; hashing data does not automatically eliminate all privacy risks.

### IP sources must be determined reliably

If the application sits behind a reverse proxy, do not blindly read a client-forgeable `X-Forwarded-For` header and treat it as the true source. Identify trusted proxies and parse forwarding information per that configuration.

An IP is not a user identity. Over-aggressively blocking a shared IP can affect an entire office; exempting an internal IP range from all limits can open an abuse path.

## 5. Common algorithms

| Algorithm | Idea | Characteristics to understand |
|---|---|---|
| Fixed window | Count requests within a fixed interval | Simple, but can allow bursts across window boundaries |
| Sliding window | Track request volume over the most recent interval | Reflects continuous traffic better; cost and precision vary by implementation |
| Token bucket | Accumulate tokens up to a capacity; each request consumes a token | Allows bounded bursts while maintaining an average rate |
| Leaky bucket | Smooth processing flow at a predetermined rate | Evens out traffic; queues need bounded capacity if used |

### Token bucket example

Suppose an illustrative bucket has capacity `C = 5` tokens and refill rate `r = 0.1` tokens per second. Each accepted request consumes one token.

```text
tokens = min(C, previousTokens + r × elapsedSeconds)

if tokens >= 1:
    tokens = tokens - 1
    allow consuming this quota
else:
    temporarily reject
```

When full, the bucket allows a burst of up to five requests, after which time is needed to refill. This is only an example explaining the algorithm, not a recommended production configuration for passwords or OTPs.

Token buckets do not capture every security requirement by themselves. If a challenge may be attempted only a fixed maximum number of times over its lifetime, bucket refilling must not give that challenge unlimited guesses before expiration.

Choose algorithms per quota type. A system might use a token bucket for endpoint traffic, a separate counter for consecutive failures, and a fixed budget per challenge.

## 6. Placing controls before expensive work

A processing flow can be organized as follows:

```text
Authentication request
        ↓
Validate input and caller source
        ↓
Check traffic, account-scope, and challenge quotas
        ↓
Acquire verification slot under concurrency limit
        ↓
Verify credential or call authentication service
        ↓
Update outcome, challenge state, and relevant counters
        ↓
Issue session once all authentication conditions succeed
```

Cheap checks such as input size, valid endpoint, and source rate limits can reduce requests reaching password hashing. However, avoid creating public responses or execution paths that reveal whether an account exists simply by whether it passes through the expensive step.

Concurrency limits protect active password-hash operations or in-flight IdP calls. This differs from per-minute quotas: traffic within a time quota can still arrive simultaneously and overload resources.

Queues, if used, need bounded capacity and wait timeouts. Holding unlimited login requests along with credential payloads in queues is not a safe way to handle load.

## 7. Concurrency and multi-node deployments

### 7.1. Local counters do not automatically form a system-wide limit

If an application runs multiple nodes and each node maintains an independent quota, total attempts can far exceed the threshold the designer thought was shared.

Determine which limits are local to protect a node's resources, which must be shared, and what divergence is acceptable. Strict limits for a challenge or authenticator must be designed for their security requirements, without assuming all requests always hit the same node.

### 7.2. Read-then-increment in two separate steps can fail

A dangerous pattern is reading a counter, seeing one attempt left, running verification, and only then incrementing failures without concurrency control. Multiple concurrent requests can all see the single remaining attempt and all get processed.

Checking and consuming quota need appropriate atomicity. For limits on remaining verification attempts of a challenge, it may be necessary to reserve an attempt or mark an in-flight attempt before verifying, then finalize state based on the result.

Every quota layer need not sit inside a single distributed transaction. However, a request may proceed only after acquiring the necessary processing rights. If one layer consumed quota and a subsequent layer rejects, apply a consistent policy for the consumed portion; do not arbitrarily refund it in ways that grant extra attempts outside design.

### 7.3. Time, TTL, and state recovery

Limiters need a time base consistent enough for the deployment topology. Clock drift or state resets on restart can alter wait times and allowed attempt counts.

TTLs clean up unneeded keys, yet TTL is also part of security semantics. If a challenge counter vanishes before the challenge itself expires, new attempts may unexpectedly receive a fresh budget.

Limiter storage must also be protected from creating excessive keys via random identifiers. Bound cardinality, key sizes, retention durations, and source quotas before allocating new state.

## 8. Account lockout and denial-of-service risks

If knowing only a username lets someone permanently lock an account after a few wrong guesses, another party can block legitimate account owners from signing in. Policies must weigh both credential guessing and lockout abuse.

OWASP notes combining account-based protection with careful consideration of failure counts, observation windows, lockout durations, and risks of locking out legitimate users. [OWASP Authentication Cheat Sheet — Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#account-lockout).

Combined measures can include bounded progressive delays, abuse pattern detection, risk-based additional checks, and controlled recovery workflows. Control selection must align with authenticator requirements and account sensitivity.

CAPTCHAs can raise automation costs, yet do not replace passwords, MFA, or server-side quotas. Completing a CAPTCHA should not reset all aggregate limits on an account, IP, or messaging system either.

Upon successful authentication, a consecutive-failure counter specific to the used authenticator may be reset per policy. Do not thereby wipe all abuse history for the caller source, OTP delivery budgets, or other challenges.

Account recovery must have its own protections. An unrestricted recovery endpoint can become an alternate path for credential testing, mass messaging, or bypassing login limits.

## 9. OTP, MFA, and challenges need dedicated budgets

Short-lived codes still require attempt limits. Illustratively, if only one uniformly distributed six-digit code is accepted and the code does not change, five distinct guesses have a hit probability of `5 / 1,000,000`. If multiple codes are accepted or more attempts are allowed, that model must be revisited.

Probability examples are not the sole basis for choosing policy. Factor in authenticator type, code lifecycle, concurrent attempts, usability requirements, and limitations of the active authentication mechanism.

A challenge must bind to the exact account, purpose, and authentication transaction. A code issued to confirm an email change should not automatically be valid for resetting a password.

Key controls include:

- Limits on verification attempts per challenge and aggregate limits per account or authenticator.
- Limits on send counts, minimum intervals between sends, and total traffic to a recipient.
- Expiration and handling of codes after successful use.
- Clear rules for old codes when issuing or resending a new code.
- Controls on MFA prompts to prevent approval-fatigue flooding.

Creating a new challenge must not wipe all related failure history. If exhausting attempts merely requires requesting another challenge for a fresh budget, challenge-level limits alone are insufficient.

Successful usage state must update atomically so two concurrent requests cannot use the same code for two unintended outcomes. Never issue a session merely because code comparison succeeded if verifying the challenge was unused and updating state failed.

These constraints apply equally to recovery flows and backup codes through corresponding mechanisms. Do not assume an endpoint rarely opened by users is less targeted by automation.

## 10. HTTP responses and avoiding account status disclosure

For a temporarily throttled request, an API can return `429 Too Many Requests`. When there is an appropriate wait duration to communicate, the response may include `Retry-After`. RFC 6585 defines this status code and permits that header; the RFC does not decide for the application whether to count by IP or account. [RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

Illustrative response example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Cache-Control: no-store
Content-Type: application/json

{
  "error": "authentication_throttled",
  "message": "Chua the xu ly yeu cau. Vui long thu lai sau."
}
```

Clients should honor wait periods instead of continuously retrying automatically. Automatic retries in SDKs, mobile apps, or proxies must also be examined so one user action does not turn into unexpected multiple authentication attempts.

Pre-authentication responses should not arbitrarily distinguish "account not found", "wrong password", and "account locked" in ways that enable account enumeration. Inspect status codes, bodies, headers, redirect URLs, and noticeable processing-time differences.

Do not merely swap the message text to a generic sentence while leaving all other signals revealing state. Handling nonexistent identifiers and corresponding quotas must also be part of this design.

For a challenge already bound and authenticated within a proper flow, a product may provide more detailed usage guidance per policy. Distinguish that context from a caller who has not proven any relationship to the account.

When a dependent system fails, do not pretend every failure is the user exceeding quota. Internal error states must be recorded accurately for operations, while public responses adhere to the API contract and information-disclosure limits.

## 11. Illustrative processing flow and failure choices

```text
function authenticate(request):
    realm = resolveConfiguredRealm(request)
    source = resolveTrustedNetworkSource(request)
    identifier = parseIdentifierUsingRealmPolicy(request, realm)

    quotas = deriveQuotaScopes(realm, source, identifier, request.flow)
    if not consumeRequiredRequestQuotas(quotas):
        return genericThrottleResponse()

    attempt = reserveAllowedVerificationAttempt(request, realm, identifier)
    if not attempt.allowed:
        return genericThrottleResponse()

    outcome = verifyCredentialWithBoundedResources(request, attempt)

    if outcome.isSystemError:
        finishAttemptAsTechnicalFailure(attempt)
        recordOperationalFailureWithoutSecrets()
        return genericUnavailableResponse()

    result = finalizeAttemptAndChallengeStateAtomically(attempt, outcome)
    recordAuthenticationOutcomeWithoutSecrets(result)

    if result.authenticationCompletedAndAccountStillAllowed:
        return createSessionWithinValidatedContext(result)

    return genericAuthenticationFailure()
```

This pseudocode describes only responsibilities. Functions handling quotas, active attempts, and challenges need concurrency guarantees suited to the actual backing store. `verifyCredential` must also implement the corresponding authentication mechanism properly; a limiter cannot compensate for flawed credential verification.

If the limiter store is unreachable, the system needs a predefined failure policy. For OTPs, recovery, or privileged operations requiring strict bounds, do not automatically allow unlimited attempts just to keep the endpoint returning results.

A fallback mechanism might use conservative local limits or temporarily reject certain flows, depending on architecture and acceptable divergence. Recognize that per-node local limits do not enforce a shared threshold. Never report that controls remain intact if operations have actually fallen back to a weaker mode.

When integrating an IdP, know which limits are enforced by the application and which by the IdP. Protection at the IdP does not automatically limit requests forwarded by the application or notifications triggered by the application. Do not open a weaker alternative sign-in flow simply because the main flow is throttled.

## 12. Monitoring, verification, and self-check questions

Useful metrics include allowed vs. rate-limited requests by flow type, credential failures, technical errors, concurrent verifications, hashing or IdP latency, OTP delivery volume, and the rate of legitimate users delayed.

Logs must suffice to link events to the realm, source, protected identifier, and internal decision reason. Never log passwords, OTPs, recovery codes, tokens, or full authentication payloads. Avoid using arbitrary submitted usernames as metric labels, as this can cause unbounded cardinality and data exposure.

Important test scenarios:

| Scenario | What to confirm |
|---|---|
| Multiple sources guess one account | Account-level or authenticator-level limits remain effective |
| One source guesses many accounts | Source controls and aggregate traffic reflect this pattern |
| Multiple legitimate users share an IP | Not impacted beyond the policy-accepted tolerance |
| Multiple nodes concurrently handle a nearly exhausted challenge | Verification count does not exceed limit due to read-then-increment race |
| Creating or resending a challenge | Does not unintentionally reset all related budgets |
| Same code submitted concurrently twice | Single-use state is enforced properly |
| Nonexistent username | Does not create an account enumeration path or unbounded storage state |
| IdP or limiter store fails | Proper failure mode applied; does not open unlimited attempts |
| Correct credential after multiple failures | Resets only appropriate counters per policy |
| Same flow has web, mobile, or different API version endpoints | Security limits are not bypassed via equivalent paths |

Self-check questions:

1. Why must IP-based limits and account-based limits complement each other?
2. How does a request quota differ from consecutive failed authentication attempts?
3. Why does OTP or cache TTL not replace attempt limits?
4. What happens if multiple nodes simultaneously read a counter with one attempt remaining before updating?
5. How can credential guessing be restricted without turning lockout mechanisms into a disruption tool against legitimate users?

Rate limit authentication must bind to the right scopes, execute before expensive work, and preserve semantics across multiple nodes, challenges, and login paths. Its effectiveness depends on both the limiting policy and concurrency handling, responses, recovery, and failure-mode operations.
