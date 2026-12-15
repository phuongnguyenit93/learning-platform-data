# Expiration, Freshness, and Clock Skew Policies

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Token Contracts  
> **Scope:** JWT timing and lifecycle policies at the protocol/system level, independent of Java, Spring, or any specific framework.

A JWT with a valid signature may still need to be rejected because it **has expired, has not yet reached its valid-from time, was issued too long ago, or contains unreasonable timestamps**. Issuers and recipients may also operate with skewed clocks: a freshly issued token can be rejected because the receiving machine's clock runs fast or slow, or an expired token can still be accepted if the receiving clock lags behind.

A token contract must explicitly specify:

- When does the token become valid and when does it expire?
- What is the maximum allowed lifetime of the token?
- Should a token still be accepted if it was issued too long ago?
- How much clock skew is tolerated between systems?
- How are expired tokens, revocation, caching, and in-flight requests handled?

**Lifetime, freshness, and clock skew are distinct policies.** They must be designed together to prevent tokens from living too long or getting randomly rejected.

## 1. Three Standard Timestamps in JWT

RFC 7519 defines three registered claims commonly used for time control:

| Claim | Full name | Meaning | Data type |
|---|---|---|---|
| **iat** | Issued At | Time at which the token was issued | NumericDate |
| **nbf** | Not Before | Time before which the token must not be accepted | NumericDate |
| **exp** | Expiration Time | Time after which the token must not be accepted | NumericDate |

**NumericDate** is a JSON number representing seconds since the Unix epoch (1970-01-01T00:00:00Z). Values may include fractional parts per the RFC; contracts should agree on precision and rounding so parties do not interpret them differently. The unit is **seconds**, not milliseconds.

### 1.1. iat — Issued-At Time

Example:

~~~json
{
  "iat": 1794800000
}
~~~

The **iat** claim records when the issuer created the token. It helps with:

- Checking whether the token was issued unreasonably far in the future.
- Computing token age to enforce freshness limits.
- Investigating and tracing when a token was minted.
- Applying policies that reject tokens issued before a cutoff timestamp, such as after credential changes or an incident.

**iat does not expire a token by itself.** Without **exp** or a separate age-limit policy, a JWT with an old **iat** can still be accepted if other conditions pass. Never confuse “knowing when the token was issued” with “knowing the token is still valid”.

### 1.2. nbf — Not-Before Time

Example:

~~~json
{
  "nbf": 1794800000
}
~~~

A token must not be accepted before **nbf**. Under JWT rules, the token becomes valid at or after this timestamp, taking into account the verifier's clock skew policy.

**nbf** is useful when a token is issued in advance but intended to take effect only from a scheduled time, for example:

- Access passes or permissions activated on a schedule.
- A token for a transaction that starts only after an approval timestamp.
- A token pre-generated for distribution that must not be used immediately.

If there is no such requirement, do not add **nbf** mechanically. Whether a claim is mandatory or optional must follow the token profile and contract.

### 1.3. exp — Expiration Time

Example:

~~~json
{
  "exp": 1794800600
}
~~~

A token must not be accepted on or after **exp**. In other words, the core temporal condition is:

\[
\text{now} < \text{exp}
\]

When the current time equals **exp**, the token has expired. Some libraries provide a leeway parameter; how it is applied must be understood and configured consistently so it does not unintentionally extend token lifetimes.

### 1.4. Relationships Between the Three Timestamps

A contract typically verifies:

- **iat ≤ exp:** a token cannot expire before it was issued.
- **nbf ≤ exp:** the start time must not come after the expiration time.
- **iat** does not exceed current time beyond allowed skew.
- **nbf** is not unreasonably far in the future if the system caps advance issuance.
- **exp - iat** does not exceed the maximum lifetime for that token type.

The relationship between **iat** and **nbf** depends on purpose. Many tokens satisfy **iat ≤ nbf ≤ exp**; however, do not turn this into a universal rule if a profile permits other cases. What matters is defining the policy clearly and rejecting contradictory timestamps.

## 2. Lifetime, Freshness, and Validity Window

These three concepts are often conflated, resulting in contracts that are hard to govern.

| Concept | Meaning | Question |
|---|---|---|
| **Lifetime** | How long a token is permitted to live per issuance policy, typically `exp - iat` | How long can the token exist at most? |
| **Freshness / token age** | Age of the token at verification time, typically `now - iat` | How long ago was the token issued? |
| **Validity window** | Interval during which the token is actually permitted for use, typically starting at `nbf` and ending before `exp` | Is the token valid right now? |

Example: a token is issued at 10:00 with **nbf = 10:02** and **exp = 10:10**. Its lifetime from issuance is 10 minutes; its validity window is 8 minutes. When checked at 10:08, the token is within its validity window and has an age of 8 minutes.

### 2.1. Limiting Lifetime

A contract may enforce:

\[
\text{exp} - \text{iat} \leq L_{\max}
\]

Where \(L_{\max}\) is the maximum lifetime for the token type. Illustrative examples:

| Token type | Reference lifetime | Rationale |
|---|---:|---|
| Access token for high-risk APIs | 5–10 minutes | Reduces window of abuse if leaked |
| Access token for typical apps | 10–15 minutes | Balances security and user experience |
| Sensitive transaction verification token | A few minutes or less | Tied to a specific workflow |
| Password reset token | Short, matching workflow completion window | Reduces hijack opportunity on recovery links |
| ID token | Per OIDC requirements and client policy | Do not substitute access token lifetime for OIDC rules |

These durations are **design examples**, not RFC-mandated values. Actual lifetimes must be based on sensitivity, token storage, refresh capabilities, revocation capabilities, and operational requirements.

Do not issue very long-lived access tokens just to avoid implementing refresh. If long user sessions are needed, design a separate renewal mechanism with appropriate protection and revocation policies.

### 2.2. Limiting Freshness via iat

A system may require a token to have been issued recently relative to usage time:

\[
\text{now} - \text{iat} \leq A_{\max}
\]

Where \(A_{\max}\) is the maximum accepted age. This condition helps when:

- A token should only be used within a session or transaction close to authentication.
- A sensitive operation requires recent re-authentication.
- The system needs to reject older tokens after policy or credential changes.

Freshness is not identical to lifetime. A token with a distant **exp** can still be rejected for an overly old **iat** if the contract caps age. Conversely, a freshly issued token with a future **nbf** cannot be used yet.

For operations requiring recent user authentication, do not automatically treat **iat** on every access token as proof that the user just logged in. The token could have been re-issued via a refresh token. In OIDC, the **auth_time** claim represents when the user authenticated; clients may apply **max_age** and validate **auth_time** per OIDC rules when fresh authentication is required. Distinguish token issuance time (**iat**) from actual user authentication time (**auth_time**).

### 2.3. Validity Window

When a contract uses both **nbf** and **exp**, the baseline window is:

\[
\text{nbf} \leq \text{now} < \text{exp}
\]

With clock skew leeway, concrete checks may relax or tighten the two boundaries. Policy must specify:

- Does leeway apply to **exp**, **nbf**, **iat**, or all of them?
- Is leeway intended strictly to compensate for clock offset rather than extend token lifetime?
- Does the same value apply to every token type?
- Is there a maximum effective validity bound independent of leeway?

Do not let a library's global leeway parameter unintentionally loosen every time constraint beyond the contract's intent.

## 3. Clock Skew and Time Synchronization

### 3.1. Why Do Clocks Drift?

In distributed systems, issuers and resource servers may run across different hosts, networks, or infrastructure providers. Clocks can skew because:

- Servers lack time synchronization or have misconfigured sync.
- Hardware clocks drift over time.
- VMs/containers receive unstable time from hosts.
- Network or time-synchronization services suffer outages.
- A system uses local time with an incorrect time zone or flawed timestamp conversion.

JWT NumericDate relies on absolute time from the Unix epoch; display time zones do not change the value. Systems should synchronize their system clocks against trusted time sources, typically via NTP or an equivalent mechanism.

### 3.2. Clock Skew Illustration

Suppose an issuer mints a token with:

- **iat = 10:00:00**
- **nbf = 10:00:00**
- **exp = 10:10:00**

However, the API's clock runs 40 seconds ahead of the issuer's clock. The API may judge the token expired 40 seconds early. If the API's clock runs 40 seconds behind, tokens may continue to be accepted past their actual expiration.

<text weight="semibold" size="sm">Example of Two Clocks Skewed by 40 Seconds</text>

| True time | Issuer clock | API clock (+40s fast) | Impact |
|---|---|---|---|
| 10:00:00 | 10:00:00 | 10:00:40 | Faster API calculates token age as 40s; nbf/iat checks must use consistent skew policy |
| 10:09:40 | 10:09:40 | 10:10:20 | API may reject prematurely because exp has passed on the API clock |
| 10:10:00 | 10:10:00 | 10:10:40 | Token expired on both issuer and API clocks |

If the API runs 40 seconds slow, at true time 10:10:20 the API reads 10:09:40 and may accept an expired token. Clock skew therefore affects both availability and security boundaries.

### 3.3. Time Synchronization Is the Root Control

Clock skew tolerance only compensates for minor drift; it does not replace time synchronization. Systems should:

1. Synchronize clocks across issuers, APIs, gateways, and related services using trusted time sources.
2. Monitor clock offset, synchronization health, and time since last sync.
3. Alert when clock offset exceeds operational thresholds.
4. Treat time-sync failures as infrastructure incidents impacting authentication.
5. Use UTC/Unix epoch for comparison logic; convert to local time zones only for display.

For measuring elapsed durations inside a single process, a monotonic clock is preferable to a wall-clock because it does not jump backward or forward on time adjustments. However, checking **exp**, **nbf**, and **iat** compares against absolute wall-clock timestamps, so synchronized wall-clocks are required; monotonic clocks do not replace NumericDate.

## 4. Clock Skew Leeway Policy

### 4.1. What Is Leeway?

**Leeway** (clock tolerance / skew allowance) is a small margin allowed by the verifier to absorb clock differences between components. RFC 7519 permits a small amount of leeway when evaluating time claims, especially **exp** and **nbf**.

For example, if a contract permits 30 seconds of leeway, an API may accept a token slightly before **nbf** or slightly past **exp** within the tolerance bounds per defined rules. This is just an example; real values must reflect measured clock drift and risk level.

### 4.2. Expressing the Conditions

A common way to express a policy with leeway \(S\):

\[
\text{now} + S \geq \text{nbf}
\]

\[
\text{now} - S < \text{exp}
\]

That is, the token may be accepted up to \(S\) early relative to **nbf**, and up to \(S\) late relative to **exp**. If leeway is applied to **iat**, specify separately how future issuance timestamps are checked. This is an explanatory model; verify exact semantics in your library and selected profile.

### 4.3. Choosing Justified Leeway

Never pick a large leeway just to “stop getting expired token errors”. You should:

- Measure actual clock offset between issuers and recipients.
- Pick a small tolerance sufficient to cover normal operational drift.
- Separate infrastructure alerting thresholds from verification leeway values.
- Enforce stricter policies for high-risk tokens or single-use workflows.
- Verify effective total lifetime after adding leeway; ensure lifetime is not extended beyond intent.
- Periodically review leeway as infrastructure and time-sync mechanisms evolve.

If clocks drift by minutes or hours, fix the infrastructure. Increasing leeway proportionally allows expired tokens to remain usable for far too long.

### 4.4. Do Not Stack Leeway Multiple Times

A system may have a gateway, an API, and a validation library. If each layer independently adds 30 seconds of leeway, the effective acceptance window can become larger than intended or layers may disagree.

Contracts should specify:

- Which component performs primary temporal validation.
- Whether downstream layers re-validate or trust the upstream layer's verified result.
- If multiple layers validate independently, ensure every layer uses the same policy without compounding leeway.
- How token lifetime is computed at the issuer; never let the issuer add leeway on top of what the API also adds.

## 5. Time Validation Rules by Token Type

Not every JWT type shares the same lifetime or freshness policy. Define rules according to purpose.

| Token type | Typical time rules | Key notes |
|---|---|---|
| Access token | **exp**; usually **iat**; **nbf** if needed; short lifetime and age limit | Resource server validates on every request |
| ID token | **iat**, **exp** per OIDC; **auth_time** when fresh authentication is requested; **nonce** per flow | Client must not arbitrarily apply access token rules |
| JWT refresh token (if used) | Expiration, issuance time, rotation/reuse state, and revocation | Processed only by authorization server/token endpoint |
| Password reset token | Short **exp**, **iat**, **jti**, and single-use state | Must bind to exact recovery request |
| Email verification token | **exp**, **jti**, and verification state | Must not be reusable after completion |
| Service-to-service token | Short **exp**, **iat**, lifetime limit, client identity | Balances automation with revocability |

### 5.1. Access Tokens and Refresh Tokens

Access tokens typically have short lifetimes to shrink the abuse window upon compromise. Upon expiration, clients can request a new token using a refresh token per the protocol. Refresh tokens have their own lifecycle and revocation policies; never extend the **exp** of an old access token.

If refresh tokens are rotated, the authorization server must detect reuse of old tokens per policy. Checking **exp** alone is insufficient to handle replay or reuse.

### 5.2. Fresh Authentication and Sensitive Operations

A recently issued access token does not necessarily prove the user just re-entered a password or completed MFA. In OIDC, **auth_time** represents when the user authenticated; a **max_age** parameter can force fresh authentication. Systems must check appropriate claims and authentication proofs per the protocol rather than relying solely on **iat**.

### 5.3. Single-Use Tokens and Replay Protection

Password reset or transaction confirmation tokens may require **jti** and a single-use state store. Once the operation succeeds, mark the token/request consumed; any resubmissions must be rejected even if **exp** is still in the future.

This shows that expiration is a necessary condition, not a sufficient one. An unexpired token can still be rejected because it was already used, revoked, or no longer matches business state.

## 6. Expiration, Revocation, and Caching

### 6.1. Expiration Is Not Revocation

**Expiration** is the timestamp recorded in the token. Once reached, the token automatically becomes invalid under time rules.

**Revocation** is the decision to invalidate a token before it expires, for example:

- User logs out across all devices or the account is locked.
- Refresh token reuse is detected.
- Signing key is compromised.
- Access or session is revoked by an administrator.
- Single-use token has been consumed.

Self-contained JWTs are commonly verified offline via signature and claims. Without external state checks, a resource server can continue accepting a revoked token until it expires. Short lifetimes, revocation lists, introspection, or state-checking mechanisms may therefore be necessary depending on risk.

### 6.2. State-Control Options

| Mechanism | Advantages | Cost / limitations |
|---|---|---|
| Short access token lifetime | Simple, narrows abuse window | No immediate revocation |
| **jti** denylist | Revokes specific tokens | Requires storing state until expiration; lookup per request or via cache |
| Token introspection | Resource server queries authorization server for token state | Network/service dependency; requires cache policy |
| Session or user version | Can invalidate many tokens at once | Requires server-side state and synchronization rules |
| Key revocation | Invalidates tokens signed by compromised key | Can disrupt many other valid tokens |

No single mechanism suits every system. Choose based on immediate revocation requirements, scale, availability, and sensitivity.

### 6.3. Caching and Token Expiration

If caching verification results or introspection responses:

- Never cache a valid state longer than the remaining **exp**.
- Denylist/revocation caches must propagate fast enough to meet revocation SLAs.
- Account for clock skew and state propagation latency across nodes.
- Never use cache to extend a token past expiration.
- When state checks fail due to network errors, define an explicit fail-open/fail-closed policy matching risk; never default to accepting all tokens.

A cache entry valid at time T may become invalid at T+1 if the token expired or was revoked. Cache TTL must be capped by remaining lifetime and state policies.

## 7. In-Flight Requests and Evaluation Time

A request may start right before a token expires and finish afterward. Contracts must state **when authentication is evaluated**:

- For typical APIs, verifying the token upon request arrival is usually sufficient; an accepted request may finish within the service's processing limits.
- For long-lived connections, streaming, WebSockets, or long-running tasks, define re-validation policies while the connection remains open or before sensitive actions.
- For long-running transactions, permissions and state may need re-checking at commit time, not only at initiation.
- Do not abruptly terminate every in-flight request at the exact second of **exp** unless required by architecture and contract; equally, do not let an expired token grant indefinite access on long-lived connections.

Token expiration does not automatically roll back an already accepted transaction or retract returned data. Such behaviors must be designed explicitly in business logic.

## 8. Example Time Policy

### 8.1. Access Token Example

Suppose the orders API uses the contract:

~~~yaml
token_time_policy:
  required_claims:
    - iat
    - exp
  not_before: optional
  max_lifetime_seconds: 600
  max_token_age_seconds: 600
  clock_skew_seconds: 30
  reject_future_iat_beyond_skew: true
  reject_expired_at_or_after_exp: true
~~~

This is an illustrative policy, not a standard configuration. If a token has **iat = 10:00:00** and **exp = 10:10:00**, its lifetime is 600 seconds. If the API checks the token at 10:08:00, token age is 480 seconds; if all other conditions pass, the token is within lifetime and freshness windows. If checked at 10:10:00, the token is expired under the baseline rule.

### 8.2. Timestamp Checking Examples

Suppose verification time on the recipient's clock is 10:05:00 with a 30-second leeway:

| Token | iat | nbf | exp | Temporal outcome |
|---|---|---|---|---|
| A | 10:00:00 | 10:00:00 | 10:10:00 | Temporally valid |
| B | 10:06:00 | 10:06:00 | 10:15:00 | Before nbf; outside 30-second leeway, reject |
| C | 09:50:00 | 09:50:00 | 10:04:00 | Expired beyond leeway, reject |
| D | 10:05:20 | 10:05:20 | 10:15:00 | iat/nbf 20s in the future; may be accepted under leeway if profile and policy permit |
| E | 09:00:00 | 09:00:00 | 11:00:00 | Unexpired by exp, but may be rejected for max lifetime or max token age |

The table only illustrates temporal logic. Final acceptance still depends on how the profile and library apply leeway, mandatory claims, issuer, audience, signature, and permissions.

### 8.3. Time Validation Pseudocode

~~~text
validateTime(claims, policy, now):
    require claims.exp if policy requires it
    require claims.iat if policy requires it
    require claims.nbf if policy requires it

    reject if time claim is not a valid NumericDate
    reject if value falls outside allowed time bounds

    S = policy.clockSkew

    reject if exp and iat conflict
    reject if nbf and exp conflict
    reject if iat > now + S
    reject if nbf > now + S
    reject if now >= exp + S

    if policy.maxLifetime exists:
        reject if exp - iat > policy.maxLifetime

    if policy.maxTokenAge exists:
        reject if now - iat > policy.maxTokenAge + S

    ACCEPT temporally
~~~

This pseudocode shows one common way to apply leeway, not a mandatory algorithm for all libraries. Verify the actual semantics of your library, especially **exp** boundary equality, fractional seconds handling, and leeway on **iat/nbf**. Do not copy the pseudocode if it conflicts with your chosen profile or policy.

## 9. Time Testing and Operations

### 9.1. Minimum Test Cases

| Case | Condition | Expected outcome |
|---|---|---|
| T1 | `now` clearly less than `exp`; `nbf` reached | Temporally accept |
| T2 | `now` equals `exp` | Reject |
| T3 | `now` greater than `exp` | Reject |
| T4 | `now` less than `nbf` beyond leeway | Reject |
| T5 | `nbf` within leeway | Outcome per published leeway policy |
| T6 | `exp` just passed within leeway | Outcome per published leeway policy |
| T7 | `iat` in the future beyond leeway | Reject |
| T8 | `exp - iat` exceeds max lifetime | Reject |
| T9 | `now - iat` exceeds max token age | Reject |
| T10 | Timestamp sent in milliseconds | Reject via schema/bounds check; do not auto-convert units |
| T11 | Node clock fast/slow beyond threshold | Operational alert; validate per defined policy |
| T12 | Unexpired token whose `jti` is revoked/used | Reject per state check |
| T13 | Request begins before `exp`, finishes after `exp` | Handle per defined long-request policy |
| T14 | Cached valid state has TTL exceeding remaining `exp` | TTL must be capped; never accept past `exp` |

### 9.2. Testing Clock Skew

Do not test solely by waiting for real tokens to expire. Use mock clocks or clock injection in test environments to verify:

- Issuer and API clocks synchronized.
- API slightly ahead of issuer within leeway.
- API slightly behind issuer within leeway.
- Skew exceeding leeway in both directions.
- Clocks jumping backward or forward during processing.
- Caches or multiple nodes having different current times.

Never manipulate production clocks arbitrarily for testing. Keep testing isolated in appropriate environments.

### 9.3. Monitoring

Track:

- Clock offset across nodes and NTP sync status.
- Rejection rates due to **exp**, **nbf**, **iat**, or max-age.
- Rejection rates due to wrong units or abnormal timestamp values.
- Failures in refresh, introspection, denylist lookups, and revocation propagation.
- Number of tokens issued with lifetimes exceeding policy (if observable at the issuer).

Diagnostic logs should record error codes, contract ID, verified issuer, and relevant timestamps; avoid logging raw tokens or sensitive data. Distinguish normal clock skew errors from misissued tokens or abuse indicators.

## 10. Time Policy Checklist

**Issuance**

- [ ] Token profile defines mandatory and optional time claims.
- [ ] Issuer uses NumericDate in seconds, consistent with RFCs and profiles.
- [ ] Maximum lifetime specified per token type.
- [ ] `iat`, `nbf`, and `exp` have valid relationships; never issue already-expired or contradictory tokens.

**Verification**

- [ ] `exp` checked with exact expiration condition, including equality at `exp`.
- [ ] `nbf` and `iat` validated per corresponding policies.
- [ ] Max lifetime and max token age enforced when required by risk.
- [ ] Leeway is small, justified, and semantically consistent across components.
- [ ] `iat` is never confused with `auth_time` or used alone to prove recent authentication without justification.

**Infrastructure and Lifecycle**

- [ ] Node clocks are synchronized and monitored.
- [ ] Rules exist for revoked tokens, single-use tokens, and refresh token rotation.
- [ ] Caching never extends validity beyond `exp` or revocation policies.
- [ ] Policies exist for long-lived connections and requests started before expiration.
- [ ] Tests cover time boundaries, clock skew, unit mismatches, and sync failures.

**Key takeaway:** **exp** sets the expiration deadline; **nbf** sets the start time; **iat** records issuance time and supports freshness checks. Lifetime bounds how long a token can live, freshness bounds how long ago it was issued, and leeway only absorbs minor clock drift. None of these mechanisms replace revocation or business authorization checks.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Registered claims **iat**, **nbf**, **exp**, NumericDate, and time rules.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): Access token profile and claim requirements.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, **auth_time**, and fresh authentication requirements.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): Token revocation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Checking token state via the authorization server.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Access tokens, refresh tokens, and authorization lifecycles.
