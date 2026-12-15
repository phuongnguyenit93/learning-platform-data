# Token expiry

## 1. Token expiry is an access limit, not just a timestamp field

**Token expiry** is the rule defining when a token ceases to be accepted as proof for an action within its scope. A token may be used to call an API, refresh access rights, reset a password, verify an email address, or access a resource for a limited duration.

Having a token contain an expiration timestamp is not enough to prove the security requirement is enforced. The authorization decision point must validate the time limit against an appropriate time source, handle boundaries correctly, and prevent caches or alternative call paths from honoring the token past the committed limit.

For example, an access token expires after five minutes, yet the gateway caches allow decisions for ten minutes. If the gateway does not re-check expiration, access can persist beyond five minutes. The requirement "token TTL = 5 minutes" holds at the issuer but fails at enforcement.

A sound specification should answer:

- What type of token is it, for which actions, and on which resources?
- Who sets the expiration, based on which policy and delegation limits?
- At what point in the request lifecycle does the system check whether the token is still valid?
- Do clock skew, caching, and long-lived connections extend acceptance time?
- How do expiration, refresh, revocation, and session termination differ?
- What evidence shows that every enforcement point applies the rule properly?

### 1.1. Why token lifetime matters

A leaked token can be used within the boundaries allowed by authentication and authorization controls. Short lifetimes shrink the window for abusing **a specific token** when there is no way to obtain a new one. They do not stop an attacker who still controls a refresh token, source credentials, or a workload allowed to mint tokens continuously.

Therefore, token expiry is one layer of control. It must work alongside permission scopes, audience, secure storage, revocation, refresh credential protection, and monitoring. You cannot compensate for an overly broad token simply by shrinking its TTL.

## 2. Distinguishing time and lifecycle concepts

| Concept | Meaning | Key point to note |
|---|---|---|
| Issued-at time | When the issuer created the token per its time source | Does not prove the token is valid from that moment or remains valid |
| Not-before | Earliest time accepted under the contract | Must be checked if part of the active token profile |
| Expiry | Point where token acceptance ends per policy | Requires exact comparison operators and clock tolerance |
| Token TTL/lifetime | Granted validity duration | Not equivalent to remaining time when the client receives the token |
| Idle timeout | Inactivity limit on a session or grant | Typically requires extra state; does not arise automatically from a fixed access token |
| Absolute timeout | Hard end of a session or delegation regardless of activity | Refresh must not exceed this if policy binds the token to it |
| Revocation | Invalidation before scheduled expiration | Requires a mechanism to propagate decisions to enforcement points |
| Rotation | Replacing a token/credential with a new value | Does not prove the old one has expired or been revoked |

Logging out in one browser does not inherently invalidate all issued access tokens. Conversely, an expired access token does not necessarily mean the login session or refresh grant has ended. Each lifecycle must be defined rather than using the single phrase "session expired" for everything.

## 3. Representing and checking expiration

### 3.1. Self-contained tokens and reference tokens

With an integrity-protected self-contained token, the expiration may reside in the payload. The validation component must verify authenticity/integrity and required constraints rather than merely decoding the payload and trusting time fields.

With reference or opaque tokens, the client may see only a string carrying no time meaning. The server or validation service looks up token state/metadata to determine expiration. Opaqueness does not make expiration less important; the authoritative source simply lives elsewhere.

Both models must achieve the same outcome: a token must never be accepted outside its defined validity window, except for policy-permitted clock tolerance factored into commitments.

### 3.2. Time fields in a JWT example

An illustrative payload:

```json
{
  "iss": "https://identity.example.invalid",
  "sub": "account-274",
  "aud": "orders-api",
  "iat": 1700000000,
  "nbf": 1700000000,
  "exp": 1700000300,
  "scope": "orders.read"
}
```

This is purely illustrative data, not a complete token and carrying no validation value. In this JWT time representation, timestamps use integer seconds since the Unix epoch, not milliseconds. `iat` and `exp` in the example are 300 seconds apart.

Details to specify:

- `iat` represents issuance time; having only `iat` does not create an expiration limit.
- `nbf` represents the start of acceptance when the profile requires this field.
- `exp` represents expiration time and must be validated per the application profile.
- The application's token profile must state which fields are mandatory. Do not assume every JWT-formatted token automatically includes them all.
- Date strings, out-of-range numbers, or wrong units must be handled per an agreed schema rather than coerced arbitrarily to continue authentication.

If the profile requires `exp`, a token missing that field must be rejected. If the profile also mandates `iat` and a maximum lifetime, you must verify the issuance timestamp's validity, chronological ordering, and lifetime interval—not merely a valid signature.

### 3.3. Expiration boundaries must be unambiguous

Assume no clock tolerance and a policy using a half-open validity interval:

```text
Token is temporally valid when:
    nbf <= now < exp

At now == exp:
    token is expired and must not be used to grant access.
```

This rule must be reflected consistently across libraries, gateways, and related services. A mismatch between `>` and `>=` right on the boundary can cause different components to reach conflicting decisions.

Resolution also matters. If a token uses seconds while checks use milliseconds, conversion must be controlled. Avoid unit multiplication/division bugs, inconsistent rounding, or numeric types prone to timestamp overflow. A profile may restrict integer seconds to a specific range; that is a profile constraint rather than an inherent property of all token systems.

## 4. Clock skew and leeway belong in the risk model

### 4.1. Tolerance can extend the acceptance window

Clocks on the issuer and verifier can drift apart. A system may allow a leeway `L` to reduce failures from minor drift. Under an illustrative rule:

```text
Temporally accept if:
    now_local >= nbf - L
    and now_local < exp + L
```

Applying tolerance this way permits acceptance earlier than `nbf` and later than `exp`. Some systems choose different policies per boundary; requirements must clearly state how tolerance is applied and verify actual library configuration.

Never write "tokens are strictly unusable after `exp`" while configuration permits an extra 30 seconds. Define whether commitments refer to nominal expiry or the rejection deadline inclusive of tolerance.

### 4.2. Distinguish configured leeway from real clock drift

Suppose:

```text
exp time per reference clock: 10:05:00
Validation leeway: 30 seconds
Validator clock lags reference clock by: 20 seconds
```

A validator checking `now_local < exp + 30s` can continue accepting nearly until 10:05:50 on the reference clock. This is the combined effect of two factors: configured tolerance and a lagging validator clock.

An estimate for the latest acceptance point under this check:

```text
Latest acceptance time per reference clock
    <= exp + leeway + maximum guaranteed clock lag
```

This estimate is useful only if the system genuinely controls clock drift and no caches or other processing paths extend it further. If clocks drift unboundedly or can be turned back arbitrarily, a nominal TTL creates no reliable real-world boundary.

Operational requirements must define time-synchronization sources, acceptable drift thresholds, alert signals, and behavior when clocks can no longer be trusted. Never skip expiry checks when a clock issue occurs. Monotonic clocks are useful for measuring local elapsed intervals, but do not replace comparing absolute timestamps issued by another system.

## 5. Choosing lifetimes by purpose

No single TTL fits every token. Lifetimes must balance exposure impact upon compromise, revocation capability, operational needs, token-request frequency, and resilience when the issuer experiences an outage.

| Token type | Lifetime decision questions | Additional requirement examples |
|---|---|---|
| API access token | How powerful are the permissions, how sensitive is the resource, and can it be revoked early? | Constrain audience/scope and check expiry at the API |
| Refresh token | How long may the grant/session be extended; are there idle and absolute timeouts? | Do not issue new tokens from expired/revoked refresh credentials |
| Password reset token | How long does the user need to finish, and what is the impact if the link leaks? | Restrict to exact purpose, account, and allowed usage count |
| Email confirmation token | Which action is confirmed, and what happens if details changed? | Bind to transaction; prevent cross-context reuse |
| Resource download token | Does expiry apply at transfer start or throughout the entire stream? | Limit resources and govern open connections |
| Workload token | Can the workload fetch fresh tokens on its own, and is the identity source still trusted? | Constrain runtime environment, least privilege, and revocation path |

For instance, a project might choose a 5-minute max for access tokens, 20 minutes max for password reset tokens, and a 7-day absolute lifetime with a 24-hour idle timeout for refresh grants. These are purely illustrative values, not standard requirements applicable to all systems.

Single-use semantics are independent of expiry. An unexpired password-reset token must not be allowed to repeat an already completed action if the contract specifies one-time use. Checking expiration and marking used state must coordinate safely under concurrent requests.

## 6. Rules at issuance time

### 6.1. The issuer determines expiration from trusted policy

Clients may suggest a lifetime or submit an operation type, yet must never choose an `exp` longer than granted permissions and ask the server to sign it verbatim. The issuer must authenticate the subject, determine scope, and apply the corresponding time policy.

A conceptual formula:

```text
exp_new <= min(
    issuance_time + max_lifetime_for_token_type,
    session_or_grant_absolute_limit if contract requires binding,
    related_delegation_end_time per policy
)
```

Identify which milestone truly bounds the delegated authority. Not every short-lived input credential must share the exact same lifetime as the output token: an assertion may only be usable within a short window to exchange for a token under a separate policy. Conversely, if a grant only allows access until 17:00, the system must not issue tokens extending that access past 17:00 in violation of the contract.

### 6.2. Catching tokens issued outside policy

A valid signature does not mean a token satisfies every resource policy. A token with `exp` too far in the future, `iat` anomalously in the future, or a lifetime exceeding approved bounds may reflect misconfiguration or improper issuance.

If the profile specifies a maximum lifetime and mandatory fields, the validator must check them per the contract. Checking `exp - iat <= 300` alone is insufficient if `iat` far in the future is accepted without checking the permissible window at the current time.

Each token type needs an explicit schema and bounds. Tokens missing required fields, having wrong types, reversed timestamps, or out-of-range numbers must be rejected rather than defaulted to infinite lifetimes.

## 7. Refresh and expiry are not the same operation

### 7.1. Issuing a new token does not edit the old token's expiration

For integrity-protected self-contained tokens, one cannot simply edit `exp` in the payload and continue treating the old token as valid. A new token must be issued with appropriate protections and newly checked policies.

```text
Access token A1: issued at T0, expires at T1.
Valid refresh: issues access token A2, expires at T2.

A1 retains its own lifecycle.
A2 does not automatically invalidate A1.
Whether A1 and A2 may coexist depends on policy.
```

In a reference-token model, the server might support updating expiration state, yet that must be an authorized, audited operation bounded by the grant/session lifecycle. Never extend a token simply because the client re-submitted its held value.

### 7.2. Refreshing must not erase absolute limits

If a refresh token has an idle timeout, valid usage can update its activity timestamp per contract. That does not reset the absolute lifetime from scratch. If every refresh adds another seven days regardless of the original grant, a seven-day absolute timeout requirement is violated.

Expired or revoked refresh tokens must not mint new tokens. Depending on the model, refresh tokens may be rotated with reuse detection; those mechanisms must be designed alongside the family/grant lifecycle. Changing the refresh token string alone does not prove the old string is no longer usable.

### 7.3. Proactive refresh for UX does not create out-of-policy grace

Clients can request a new token shortly before the current one expires to avoid latency-induced interruptions. Proactive refresh is an operational choice, not permission to use expired tokens.

Fields like `expires_in` help clients schedule refreshes, yet acceptance decisions always belong to the server. Countdown timers or mobile device clocks are not the validator's source of truth. When an app wakes from sleep, it must handle the possibility that the token has already expired rather than assuming local timers remain accurate.

Clients must also avoid refresh storms: multiple requests might detect an expiring token at once. Refresh coordination and retries must avoid request floods, preserve rotation constraints, and prevent authentication errors from turning into infinite loops.

## 8. Expiry does not replace early revocation

Suppose an access token has four minutes left, yet the account was just locked due to an incident. If the API only validates signatures and `exp` offline, it can still accept the token until expiration including tolerance. That characteristic must be factored into revocation requirements rather than dismissed because the TTL is relatively short.

If the business requires blocking access within ten seconds while tokens may remain usable for four minutes, an appropriate additional mechanism is required: live status checks, version/epoch checks, revocation lists, or resource-side controls. Whichever mechanism is chosen must be verified across in-scope enforcement points.

An expired token must never continue to be honored merely because the revocation service is down. Conversely, knowing a token is unexpired does not prove it has not been revoked, has the right audience, has the right scope, or that the subject still qualifies for access.

The general condition can be expressed as:

```text
Allow action =
    token has valid origin/integrity
    AND matches token type, issuer, and audience
    AND is temporally valid per profile
    AND satisfies required revocation/status checks
    AND holds sufficient permissions for current action and resource
```

## 9. Enforcing expiry across caches and service layers

### 9.1. Validation-result caches must not outlive deadlines

If caching an `ALLOW` decision, the cache lifetime must be capped by the contract's token acceptance deadline. Never use a fixed TTL from the time the cache entry was written.

```text
Example:
    token has only 20 seconds of acceptance remaining;
    default cache TTL is 60 seconds.

Requirement:
    the cached result must not continue permitting for the full 60 seconds
    if expiry is not re-checked on the usage path.
```

You can set the cache deadline no later than the token deadline, or re-verify timestamps on cache reads. If rapid revocation is also required, the cache must also meet the revocation mechanism's limits; expiry bounds alone do not solve revocation bounds.

Metadata returned from a token-validation service must likewise be applied properly. An "active" result received while the token was valid cannot be used indefinitely without checking time metadata and cache policy.

### 9.2. Gateway validation does not grant downstream indefinite trust

A request may sit in a queue or traverse multiple services. If the gateway validates a token before expiry yet a downstream service acts afterward, the system must decide which point governs authorization acceptance.

An `authenticated=true` flag lacking time context must not become unbounded authority. If forwarding an internal authentication context, its provenance, scope, and lifetime must be protected by design. The lifetime of forwarded proof must never extend the original authority in violation of the contract.

### 9.3. Storage record expiry differs from security expiry

Database or cache TTLs may only govern when records are purged, with actual cleanup timing not coinciding precisely with expiration. Validators must check the logical deadline if the contract requires strict boundary denial—never just wait for the record to vanish.

Similarly, retaining an expired record for audit purposes does not mean the token remains usable. Retaining evidence and granting access are two distinct decisions.

## 10. Long requests, streams, and asynchronous tasks

### 10.1. Choose inspection points by operation

A request may authenticate before expiry yet complete after expiry. One cannot automatically assume every task must abort at the exact moment of expiry, nor that every open connection may continue indefinitely.

Specifications must make explicit choices, for example:

| Activity type | Questions to settle |
|---|---|
| Short read request | At which ingress/authorization point must the token be valid? |
| Sensitive transaction | Is re-checking before commit or fresh authentication required? |
| WebSocket/stream | Check on open, periodically, per message, or close at deadline? |
| Long file download | Allow approved transfers to complete or cut off upon expiry? |
| Background job | How are permissions converted into bounded job authorization? |

If streams are checked periodically, the check interval and enforcement latency affect when access actually stops. They must be included in commitments rather than citing only the lifetime of the connection-opening token.

### 10.2. Do not keep user bearer tokens as unlimited job credentials

A job may run longer than the initial access token. Design must define job permissions, target resources, initiating subject, and behavior when permissions change. Dedicated delegation models or appropriate workload identities may be used, but must be business-scoped and audited.

Never arbitrarily extend user tokens just so jobs do not fail, nor treat enqueuing a job as carte blanche for anything afterward. If the contract only requires a valid token upon job acceptance, explicitly document downstream controls and the authorized operation scope.

## 11. Error handling and client experience

APIs must reject expired tokens according to the protocol/API error contract. For instance, endpoints using bearer authentication can return the corresponding authentication error; do not conflate expiration with an authenticated user lacking permissions.

Client messages should give enough information to choose between refreshing or re-authenticating, without containing raw tokens or unnecessary sensitive details. Internally, reason codes like `TOKEN_EXPIRED`, `TOKEN_NOT_YET_VALID`, `TOKEN_TIME_INVALID`, or `TOKEN_LIFETIME_EXCEEDED` can distinguish causes.

After an expiry error:

1. The client checks whether a valid refresh path exists by design.
2. If refresh fails due to expired/revoked credentials, fall back to appropriate re-authentication.
3. Retry the request only when action semantics allow and duplicate-execution safeguards are in place if needed.
4. Never infinitely loop refreshes/retries and never bypass token checks to preserve UX.

For write operations, a timeout or error response at one layer does not always prove the business action did not happen. Automatically resending a payment after refreshing can cause duplicate side effects without proper idempotency mechanisms. Expiry requirements must connect to each action's retry contract rather than applying one generic retry rule to every request.

## 12. Verifiable requirement set

The following example assumes an access token profile mandating required timestamps, a nominal 300-second max lifetime, and a published clock-tolerance policy. Values purely illustrate specification style.

| ID | Requirement | Acceptance evidence |
|---|---|---|
| TE-01 | Each token type has a defined purpose, max lifetime, required fields, and time source | Complete profile/contract; valid and invalid samples tested |
| TE-02 | The issuer never issues access tokens exceeding max lifetime or contract-bound grant limits | Client requests proposing long lifetimes are capped/rejected; issued tokens obey policy |
| TE-03 | Validators check timestamps after verifying origin/integrity and per exact profile | Tampered payloads, wrong types, or missing required timestamps are denied access |
| TE-04 | `exp` boundary comparisons and tolerance are applied consistently | Test before, at, and after boundaries for each in-scope leeway configuration |
| TE-05 | Time units and numeric ranges are not arbitrarily coerced | Tokens using wrong-contract milliseconds, wrong types, or out-of-range values are rejected |
| TE-06 | Validation caches never extend access past the contract's token deadline | Warm cache near expiry; calling again after deadline is still rejected |
| TE-07 | Expired/revoked refresh credentials do not mint new tokens and do not reset absolute deadlines against policy | Attempt refreshes at boundaries and near the grant's absolute limit |
| TE-08 | Clock skew/leeway is bounded and factored into actual acceptance deadlines | Simulate clock drift inside/outside thresholds; measure behavior across validators |
| TE-09 | All in-scope access paths have explicit expiry enforcement points | Test gateway, authorized internal calls, streams, and jobs per each path's contract |
| TE-10 | Time-source/store failures never bypass expiry validation | Simulate failures; outcomes follow the finalized failure mode and never accept out-of-bounds tokens |
| TE-11 | Expiration and revocation are checked as two independent conditions when both are required | Unexpired-but-revoked tokens and unrevoked-but-expired tokens are both rejected accordingly |
| TE-12 | Audit records distinguish time-error causes without storing raw credentials | Logs show event type, outcome, and correlation ID; no raw bearer tokens |

A requirement such as "all APIs reject tokens after the deadline" must specify scope, authorization decision points, and concrete tolerances. If measured against a reference clock, guaranteed clock drift must also be included. Never use passing results on one node to infer the entire system complies.

## 13. Acceptance test design

### 13.1. Boundary testing using a controllable clock

Rather than waiting minutes for each test, the test environment can provide a controllable time source. Given a simulated token valid per profile, `nbf=1000`, `exp=1300`, no leeway:

| Validator time | Temporal expectation |
|---|---|
| 999 | Not yet at acceptance time |
| 1000 | Potentially valid if all other conditions pass |
| 1299 | Not yet expired |
| 1300 | Expired |
| 1301 | Expired |

"Potentially valid" does not automatically mean allowed to call every API: signature/origin, audience, status, and corresponding permissions are still required.

With a 30-second leeway per the earlier formula, the expiry rejection boundary shifts to `now_local >= 1330`. Cases at 1329 and 1330 are needed, along with checking the `nbf` boundary per policy. Never evaluate a leeway-enabled configuration against zero-leeway expectations and dismiss discrepancies as random.

### 13.2. Verifying caches do not mask expiration

```gherkin
Feature: Caches do not extend access of expired tokens

  Scenario: An allow decision is cached right before the deadline
    Given a valid token for the test API with only a short remaining lifetime
    And a request has warmed the relevant authentication/authorization cache
    When the time source passes the profile's acceptance deadline
    And the client sends a new request using the same old token
    Then the request neither receives data nor performs the protected action
    And the cache does not retain the allow decision past the deadline
    And the audit log records the appropriate time reason without containing raw tokens
```

Do not check response codes alone; confirm the privileged action did not execute behind an error response. With multiple cache layers, test the actual paths capable of granting access.

### 13.3. Additional cases to include

- Token missing `exp` in a profile requiring that field.
- `exp` with wrong type, wrong unit, too far out, or reversed timestamps per schema.
- Token with a valid signature whose lifetime exceeds policy limits.
- `iat` too far in the future when the profile validates issuance time.
- Validator clocks lagging or leading at allowed thresholds.
- Refreshing immediately before, at, and after expiry boundaries per policy.
- Repeated refreshes near the grant's absolute deadline.
- Unexpired token that has been revoked.
- Calling via gateway and permitted internal paths, checking for bypass paths.
- Long-lived connections opened before expiry and continuing traffic past the deadline per contract.
- Request received before expiry yet reaching the execution point afterward.
- Client retrying a write operation after refresh, verifying no duplicate business execution.

These are criteria for the designed system, not product test results executed when authoring this lesson.

## 14. Audits and common specification pitfalls

A failed validation event may record:

```json
{
  "eventType": "token.validation",
  "tokenType": "access_token",
  "validator": "orders-api",
  "outcome": "DENY",
  "reason": "TOKEN_EXPIRED",
  "policyVersion": "access-time-v2",
  "correlationId": "request-8e42"
}
```

Logs do not need verbatim bearer tokens to explain why a token was rejected for expiration. When event correlation is needed, use an audit-designed reference with appropriate access controls. Never trust unverified token fields to conclude identity and log them as fact.

Common pitfalls:

- **"Having `exp` makes it expire automatically."** Only true if every authorization point actively checks it and caches do not bypass it.
- **"Five-minute TTL means unusable after exactly five minutes on every clock."** Leeway and clock skew can extend the actual acceptance window.
- **"Refresh extends the same token."** Old and new tokens have separate lifecycles; coexistence rules must be specified.
- **"Logout revokes all tokens."** Enforcement mechanisms are required at resources; clearing client data is insufficient.
- **"Using Redis/database TTL instead of time checks."** Physical cleanup does not necessarily happen right at the security deadline.
- **"Access tokens are short-lived so refresh tokens need no limits."** Usable source credentials can keep issuing fresh access.
- **"Once past the gateway, the authentication context lasts forever."** Queues, downstream services, and long-lived connections still require time contracts.
- **"If expiry checks fail, allow through to preserve UX."** Turns infrastructure errors into out-of-policy access paths.

## 15. Self-check questions

1. Does the stated deadline refer to nominal `exp` or the rejection point inclusive of leeway and clock drift?
2. Does each token type have its own profile for purpose, mandatory fields, lifetime, and revocation method?
3. Can any cache or internal call path continue accepting tokens after the deadline?
4. Are refreshes constrained by the grant's idle timeout and absolute deadline per requirements?
5. If a token leaks while the refresh credential remains active, what portion of risk does the access token TTL actually limit?
6. At what point do streams, long requests, and async jobs verify permissions?
7. Does acceptance evidence test exact time boundaries, multiple validators, and real cache states?

A complete token expiry requirement must connect issuance policy, time representation, validation at enforcement points, and refresh/revocation lifecycles. A single TTL value in configuration does not prove the entire system's access boundaries.
