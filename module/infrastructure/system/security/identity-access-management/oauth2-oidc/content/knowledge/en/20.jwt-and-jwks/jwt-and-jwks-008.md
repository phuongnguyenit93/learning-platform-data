# Clock Skew and Acceptance Bounds

A resource server verifies JWT access tokens by checking the signature and time-based claims such as exp, nbf, and iat. These claims are typically represented as NumericDate, meaning the number of seconds since the UTC Unix epoch. However, the clocks of the authorization server, resource server, and machines in the system may not align completely. That difference is called clock skew.

If two machines differ by a few seconds, a resource server might reject a valid token right around its start or expiration time. Conversely, if a resource server allows too much skew, expired tokens can continue to be accepted longer than intended by policy. Therefore, systems need time synchronization, a small controlled tolerance window (leeway), and maximum token age limits per profile or policy.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this lesson explains how to interpret JWT timestamps, handle clock drift, and establish safe acceptance bounds. The principles apply to web APIs, mobile backends, microservices, and API gateways; they do not depend on Java, Spring, or any specific framework.

## What Is Clock Skew?

Clock skew is the offset between the clocks of components participating in a transaction. For example, an authorization server issues a token at 10:00:00 by its clock, while the resource server is running 45 seconds ahead. When the resource server compares its current time against exp or nbf, it may evaluate the token earlier or later than intended.

Common sources of drift:

- Servers lacking NTP synchronization or having misconfigured time sources.
- Virtual machines/containers that just booted and whose clocks have not stabilized.
- Hosts experiencing suspend/resume or system clock adjustments.
- Nodes across multiple network regions using different time sources.
- Mixing up seconds and milliseconds in application code.
- One component using UTC while another interprets time in local timezone.

JWT NumericDate is not a local-timezone datetime string. It is seconds since the Unix epoch; comparisons must use absolute time under the same convention. The display timezone on a dashboard does not change the NumericDate value.

## NumericDate and Time Claims

Common time claims carry different meanings:

| Claim | Meaning | Basic Rule |
|---|---|---|
| exp | Token expiration time | If present, current time must be before exp; at or after exp, the token is expired |
| nbf | Time when token starts being valid | If present, token must not be accepted before nbf |
| iat | Time when token was issued | Describes issuance time; profiles or policies may bound future iat or token age |

Example payload:

~~~json
{
  "iss": "https://identity.example.test/",
  "aud": "https://api.example.test/orders",
  "iat": 1796400000,
  "nbf": 1796400000,
  "exp": 1796400600
}
~~~

These values are illustrative only. The resource server must verify the signature before trusting these claims. If a token lacks a time claim required by the applicable profile, the token must be rejected. For JWTs in general, some claims may be optional; mandatory rules depend on token type and the issuer's published profile.

### exp Is an Exclusive Expiration Boundary

Under JWT rules, a token must not be accepted at or after exp. The basic condition can be expressed as:

~~~text
now < exp
~~~

If the resource server applies a leeway L to compensate for clock skew, the acceptance condition may be relaxed to:

~~~text
now < exp + L
~~~

Leeway extends how long a token may be accepted. For instance, a token with exp at 10:10:00 and a 30-second leeway may be accepted until before 10:10:30 on the resource server's clock. Hence L must be small, documented in policy, and chosen based on measured skew.

Do not interpret exp as the start of expiration after a default grace period. Without a leeway policy, exp remains the strict boundary to enforce.

### nbf Is the Validity Start Boundary

nbf indicates the time before which the token must not be used. Basic condition:

~~~text
now >= nbf
~~~

When applying leeway L, the resource server may accept the token at most L seconds earlier than nbf:

~~~text
now + L >= nbf
~~~

This only compensates for minor clock drift. Do not set nbf far in the future and then use a large leeway to make the token valid significantly earlier. If a token has not reached its valid-from time, the API should reject it rather than holding the request until nbf.

### iat Does Not Replace exp

iat records issuance time. It does not itself create an expiration boundary. A token with an older iat can still be valid if exp is in the future and the profile permits it. Conversely, a token with a recent iat is still invalid if exp has passed, the signature is invalid, or the audience does not match.

A resource server can set a maximum token age policy, such as accepting only access tokens issued recently within a certain window. Then:

~~~text
now - iat <= max_token_age + L
~~~

This is an additional system or profile policy, not a default rule for every JWT. If policy requires max_token_age but the token lacks a valid iat, the resource server must reject or follow a defined fallback; never guess the issuance time.

## What Is Leeway and Why Must It Be Bounded?

Leeway is a small tolerance window a validator allows when comparing time claims against the local clock. Its purpose is to avoid falsely rejecting valid tokens due to minor differences between clocks.

Leeway is not:

- A new token lifetime.
- A substitute for NTP synchronization.
- A token extension mechanism.
- A way to ignore exp or nbf.
- A fix for tokens issued with overly long lifetimes.
- Permission for a client to keep calling the API after the token has been revoked.

Overly large leeway weakens time boundaries. If an access token has a 5-minute TTL yet the resource server allows a 10-minute leeway, the token can remain accepted far longer than the issuer intended. A stolen token also gains extra time to be abused.

Choose leeway from operational measurements:

1. Measure clock offset between the authorization server, resource servers, and related nodes.
2. Identify issuance, token transmission, and request processing latency.
3. Choose a margin significantly smaller than the access token TTL.
4. Apply the same policy across all instances of a resource server.
5. Monitor tokens rejected near exp/nbf to detect misconfigured clocks.
6. Re-evaluate leeway whenever TTLs, infrastructure, or deployment regions change.

Do not use a huge leeway value merely to mask time synchronization bugs. If a system needs large tolerances, address the root cause and re-evaluate the token issuance model.

## Time Synchronization Is the Root Control

Resource servers and authorization servers must synchronize clocks with a trusted time source. In distributed systems, NTP or a managed time sync service can be used. Monitor:

- Offset between node clocks and the time source.
- Synchronization status and stability of the time source.
- Abnormal clock step or clock drift events.
- Newly booted nodes receiving traffic before syncing.
- Time differences across regions or clusters.

Store system timestamps in UTC and convert to local timezone only at the presentation layer. Never add/subtract timezone offsets when comparing NumericDate.

Wall-clock time is used for absolute NumericDate comparisons. Monotonic clocks are suited for measuring elapsed time within a process, such as timeouts or TTLs measured from token receipt. A monotonic clock cannot replace UTC timestamps for verifying exp/nbf across machines, because monotonic values lack a shared reference point across systems.

## Distinguishing Token Expiration from Token Age Limits

A system may enforce several distinct time limits:

| Limit | Question | Defining Source |
|---|---|---|
| exp | Is the token still within the lifetime granted by the issuer? | Token claim and profile |
| nbf | Has the token reached its validity start time? | Token claim and profile |
| max_token_age | Was the token issued too long ago per API policy? | Resource server policy or profile |
| max_token_lifetime | Does the span from iat to exp exceed the maximum allowed? | Token issuance/acceptance policy |
| Session idle timeout | Has the session been inactive for too long? | Application session management policy |
| Refresh token lifetime | Is the client still allowed to obtain new access tokens via refresh token? | Authorization server and grant policy |

If an API sets a max_token_lifetime cap, it can check:

~~~text
exp - iat <= max_token_lifetime
~~~

This condition only applies when the profile provides the required claims and policy explicitly specifies it. It prevents an issuer or misconfiguration from creating tokens valid longer than the resource server accepts. Do not confuse this with max_token_age: a token with a short TTL issued long ago may be expired; a token with a long TTL may violate max_token_lifetime even immediately after issuance.

## Clock Skew and OIDC Authentication Time

OIDC provides the auth_time claim in ID tokens to denote when the user actually authenticated at the OpenID Provider. This claim differs from iat:

- iat is when the ID token was issued.
- auth_time is when the user authenticated.
- exp is when the ID token expires.

When a client sends the max_age parameter in an authentication request, it asks the OP to ensure the authentication event is no older than that duration. If the OP returns auth_time, the OIDC client must check this claim as required by the protocol. Leeway may be applied to compensate for small clock skew during comparison, but must not nullify the requirement for recent authentication.

max_age in an OIDC authentication request is not max_token_age of an access token. A newly issued ID token has a recent iat, yet its auth_time may be old if the OP reused an SSO session. Therefore, never substitute iat for auth_time when checking the freshness of user authentication.

Resource servers typically verify access tokens for APIs; they should not infer user login freshness from an ID token sent by a client. If an API requires recent authentication, request and verify that information per an agreed profile/architecture, rather than accepting an ID token in place of an access token.

## Example Calculation of Acceptance Time

Suppose an access token has:

~~~json
{
  "iat": 1796400000,
  "nbf": 1796400000,
  "exp": 1796400600
}
~~~

Suppose the resource server's clock reads 1796400590 and configured leeway is 20 seconds:

- For exp, now < exp + L still holds because 1796400590 < 1796400620.
- For nbf, now + L >= nbf holds because the current time is already past nbf.
- The token can still be accepted with respect to time, provided signature, issuer, audience, token type, and permissions are valid.

If the current time is 1796400620, exp + L no longer holds; the token must be rejected. Leeway does not grant another TTL cycle and does not modify the exp value inside the token.

Another example: a token has nbf 90 seconds in the future while leeway is only 20 seconds. The resource server does not accept the token early because the difference exceeds the tolerance. The client should wait until the token becomes valid or request a token via the proper flow, rather than asking the API to ignore nbf.

## Handling Tokens Near Time Boundaries

Requests near exp or nbf may be handled by multiple instances with slightly different clocks. To reduce inconsistent outcomes:

- Synchronize time across all nodes and configure uniform leeway.
- Use a shared validator/policy across instances of the same resource server.
- Avoid caching verification results longer than the token remains valid.
- If caching verification results, the cache TTL must be capped by the token's safe expiration timestamp.
- Never use stale verification results to accept a token past exp.
- Record rejection reasons as event codes without logging raw tokens.

For critical requests, if a token has very little remaining lifetime, the client may obtain a fresh token before sending the request. The resource server remains the authority deciding whether the current token is valid; client-side clocks do not replace server-side verification.

## When Time Claims Are Missing or Have the Wrong Type

Not every JWT shares the same set of claims. The resource server must know the applicable profile and check data types:

- exp or nbf, if required by profile, must be a valid NumericDate.
- Reject datetime strings or text values when the profile requires NumericDate.
- Reject unparseable values, NaN, infinity, or out-of-spec data types.
- If exp is mandatory and missing, reject the token.
- If nbf is optional and absent, handle per profile; do not fabricate a fake nbf.
- If policy requires an iat-based age limit and iat is missing or wrong-typed, reject per that policy.
- Never substitute the current time for an invalid claim.

Ignoring wrong-typed claims can create discrepancies across libraries or languages, causing one node to accept a token that another node rejects. Use maintained JOSE libraries and test consistently across all runtimes.

## Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Setting leeway too large | Expired tokens stay accepted longer than policy | Measure clock offset and set a small tolerance |
| Using leeway to replace NTP | Clock drift keeps growing unpredictably | Synchronize, monitor, and alert on clock drift |
| Confusing seconds with milliseconds | Tokens appear already expired or valid way too long | Standardize NumericDate in seconds |
| Using local timezone for comparison | Mismatches across nodes in different timezones | Compare UTC/Unix time |
| Treating iat as exp | Tokens may be accepted with wrong lifetimes | Check exp separately; use iat for token age if policy requires |
| Ignoring nbf | Tokens not yet valid get used early | Check nbf if present per profile |
| Using iat instead of auth_time in OIDC | Misjudges authentication freshness | Check auth_time when max_age is required |
| Accepting wrong-typed claims | Verification discrepancies across runtimes | Validate types and use consistent libraries |
| Caching verification results past exp | Expired tokens remain accepted from cache | Cap cache TTL at usable_until |
| Self-extending tokens at the resource server | Crosses responsibility boundaries between API and AS | Reject invalid tokens; client obtains a new token via the right flow |

## Operational Example: Multi-Region APIs

A system has an authorization server in region A and resource servers in regions A, B, and C. The APIs share the same issuer and JWKS but run across multiple clusters:

1. The platform synchronizes time for hosts and containers; every node emits clock offset metrics.
2. Verification policy mandates exp per access-token profile, checks nbf if present, and bounds leeway to a small value.
3. Resource servers check that iat is valid; if an API enforces a maximum age requirement, the limit is explicitly configured and checked.
4. Every cluster uses the same issuer, audience, algorithm, and leeway configuration.
5. When a region exhibits clock offset beyond threshold, the system alerts and can drain nodes from serving sensitive requests until clocks stabilize.
6. When tokens are rejected near exp, logs record only error code, configured issuer, and measured clock offset; tokens are not logged.
7. If the authorization server changes token TTLs, operations reviews max_token_lifetime, cache TTLs, and leeway.

This design reduces the likelihood of the same token being accepted in one region and rejected in another due to clock or policy differences.

## Implementation Checklist

- [ ] Verify signature before trusting time claims.
- [ ] Interpret NumericDate as seconds since UTC Unix epoch.
- [ ] Check exp and nbf per profile; check iat per policy.
- [ ] Define a small, justified leeway consistent across instances.
- [ ] Do not use leeway to mask clock drift or extend tokens.
- [ ] Synchronize NTP/time sources and monitor clock offsets.
- [ ] Use monotonic clocks for internal elapsed intervals; use UTC wall-clock for NumericDate.
- [ ] Define max_token_age or max_token_lifetime if business logic requires it.
- [ ] Check auth_time when OIDC max_age requires it; do not substitute iat.
- [ ] Reject missing/wrong-typed time claims if required by profile or policy.
- [ ] Cap verification result cache TTL at a safe expiration time.
- [ ] Do not write JWTs or sensitive tokens into logs when investigating time errors.

## Self-Check

1. What is clock skew and why can it cause a resource server to falsely reject a token?
2. How do exp, nbf, and iat differ?
3. If exp is 10:00:00 and leeway is 20 seconds, why is the token rejected from 10:00:20 onward?
4. Why does leeway not replace NTP synchronization?
5. How does max_token_age differ from max_token_lifetime?
6. In OIDC, what two timestamps do iat and auth_time represent?
7. Why must a verification result cache not outlive the token's safe expiration timestamp?
8. What should a resource server do if a mandatory time claim is missing or has the wrong type?

Learners have mastered this lesson when they can accurately interpret NumericDate, compute bounded leeway, distinguish expiration from token age, handle auth_time in OIDC, and design consistent time synchronization for distributed systems.
