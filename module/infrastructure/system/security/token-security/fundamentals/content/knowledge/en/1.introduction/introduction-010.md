# Limits of Treating a Token as Permanent Proof

## Learning Objectives

After this lesson, you will be able to:

- Explain what a token proves, and why a validly issued token does not automatically remain trustworthy at all future points in time.
- Distinguish **token integrity**, **token validity**, and **actual permissions on a resource**.
- Identify the limits of JWTs, opaque tokens, access tokens, refresh tokens, and ID tokens in OAuth 2.0/OpenID Connect (OIDC).
- Design expiration, claim validation, revocation, permission updates, and theft/replay defenses aligned with risk levels.

## 1. A Token Is Scoped and Time-Bounded Proof

In an authentication system, a token is typically issued after a trusted component, such as an **Authorization Server**, verifies an event or grants access rights. An application sends the token to a **Resource Server** (resource-protecting API), where the token is validated before handling the request.

For example, a sales system issues an access token allowing an employee to read orders. The token may carry information about the user, issuer, target API, access scope, and expiration time. However, issuing a token at 09:00 does not guarantee that at 09:10 the employee is still employed, still authorized to read orders, or still the sole holder of that token.

Three independent questions must be answered:

1. **Was the token truly issued by a trusted source and left untampered?** With signed JWTs, this concerns the signature, algorithm, and verification key. With opaque tokens, the API typically must query the token management system.
2. **Is the token valid for the current request?** Must evaluate time, issuer, intended recipient, token type, revocation status, and related constraints.
3. **Is the action on the specific resource currently permitted?** Must evaluate current permissions, resource owner, account status, business policies, and request context.

**A valid token does not automatically mean the request is permitted.** Cryptographic validity resolves only part of an access decision.

> Principle: Trust a token within the exact **issuer, purpose, recipient, time window, and conditions** under which it was issued; when a business decision depends on changing state, also check an appropriate state source.

## 2. A Scenario Showing the Limits of Tokens

Suppose an order management API accepts access tokens with a 15-minute lifetime.

| Time | Event | What to understand |
| --- | --- | --- |
| 09:00 | Authorization Server issues a token for employee A, with permission to read orders. | Permissions at issuance time were checked. |
| 09:04 | Administrator locks account A due to detected risk. | Account status and policy have changed. |
| 09:06 | A request arrives at the API using the old token. | Signature and expiration may still be valid. |
| 09:06 | API checks only signature and expiration and returns data. | Decision can be wrong if business policy requires account locks to take immediate effect. |
| 09:15 | Token expires. | Token must be rejected due to expiration, though prior damage does not disappear on its own. |

If the API verifies JWTs **offline** and has no mechanism to learn that the account was just locked, it cannot deduce the 09:04 change from a token signed at 09:00. The system can choose to check account status on every request, enforce a revocation list, shorten token lifetimes, or combine multiple controls; the choice depends on operation sensitivity and latency requirements.

Suppose the token above was stolen at 09:02. An attacker can use it just like the legitimate user if the token is a **bearer token** and no supplementary control prevents unauthorized use. The token signature remains valid because the attacker **copied** the token rather than altering it. Therefore, verifying a signature does not prove the request sender is the person to whom the token was issued.

## 3. Not Every Token Has the Same Meaning

| Token type | What is it used for? | Limits if over-interpreted |
| --- | --- | --- |
| **Access token** | Lets a client call APIs under granted permissions, recipient, and defined lifetime. | Does not prove per-record permissions still exist; not universal identity proof across all systems. |
| **Refresh token** | Obtains new access tokens from the Authorization Server when conditions allow. | Not a token for calling business APIs; requires proper storage, limits, rotation, or binding because it can sustain longer sessions. |
| **ID token (OIDC)** | Conveys authentication event info to the client (relying party). | Should not be used in place of an access token to unlock Resource Server calls. Its audience and validation rules serve the client receiving the ID token. |
| **JWT** | A format for representing claims, usually signed for recipient verification. | It is a format, not an automatic purpose indicator; signed JWT payloads are generally readable, and signatures do not guarantee claims reflect current state. |
| **Opaque token** | A reference value carrying no JWT-standard decodable payload for the API; usually looked up/introspected. | Not inherently immune to theft or replay; lookups still require proper policies, and results can be affected by caching. |

The two classifications **purpose** (access/refresh/ID) and **format** (JWT/opaque) are orthogonal axes: an access token can be either a JWT or an opaque token. Never write logic assuming "a three-part string is definitely a token allowed into the API."

In OAuth 2.0, an access token typically represents **bounded delegated access**. In OIDC, an ID token provides authentication info to the client. Both must be validated against their distinct protocol contracts; a token issued for service X cannot become a pass for service Y merely because its signature is valid.

## 4. Claims Have Value, Not Permanent Promises

A JWT access token might contain the following illustrative payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "employee-42",
  "aud": "orders-api",
  "scope": "orders:read orders:write",
  "iat": 1730000000,
  "nbf": 1730000000,
  "exp": 1730000900,
  "jti": "tok-example-abc123"
}
~~~

This is merely an illustrative payload, **not a complete token**, and does not represent a real identity. Numeric timestamps are Unix timestamps in seconds; **exp** in this example is 900 seconds (15 minutes) after **iat**.

| Claim | Common meaning | Mistake when trusted blindly |
| --- | --- | --- |
| **iss** | Issuer. | Accepting any token validly signed by some key without confirming a trusted issuer. |
| **sub** | Subject the token refers to. | Treating knowledge of a user ID as proof that the request sender is actually that subject. |
| **aud** | Intended recipient. | Accepting tokens issued for other APIs, causing cross-service confusion. |
| **scope** | Delegated permission scope. | Treating a broad "read orders" right as permission to read **all** orders, skipping object-level checks. |
| **iat** | Issuance time. | Interpreting issuance time as proof the user just freshly re-authenticated. |
| **nbf**, **exp** | Times when the token becomes valid and expires. | Ignoring time checks or applying wrong units; assuming an unexpired token cannot be revoked. |
| **jti** | Token identifier, if provided by the issuer. | Thinking the mere presence of this ID automatically detects replay; storage/comparison logic is required. |

A token issued by a trusted issuer reflects **a snapshot of a past decision**. Events such as role changes, department transfers, project access removal, account lockouts, contract termination, or data policy updates can render that snapshot insufficient to authorize new requests.

Specifically, **scope is a bound on delegated permissions**, not a substitute for ownership or per-resource policy checks. A scope of "orders:read" may qualify the request for evaluation, yet the API must still verify whether the employee is authorized to read **order #123**.

## 5. Three Verification Layers at the Resource Server

A controllable design typically splits processing into three layers:

**Layer 1 — Verify token and trust source.** Confirm the token matches a type the API accepts, the issuer is on the trusted list, the JWT signature is valid under an allowed algorithm and matching key, or the opaque token status is confirmed via a trusted service. Never pick the verification algorithm solely because the token header asks for it; configure accepted algorithms per issuer and token type. When using JWTs, handle key selection, key rotation, and public key caching safely.

**Layer 2 — Verify request constraints.** Check the audience for **this API**, expiration (**exp**), valid-from time (**nbf**), permission scope, and any additional constraints the system actually enforces. Clock skew should be compensated only within a small configured margin; do not render expiration meaningless. A token with a valid signature but wrong audience or past expiration must be rejected.

**Layer 3 — Make the current access decision.** For operations requiring dynamic permissions, check whether the account is locked, whether current permissions satisfy policy, whether the user owns or is assigned to manage the resource, and whether the operation requires fresh authentication or extra approval.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Orders API
    participant P as Current permission source

    C->>AS: Login / obtain authorization
    AS-->>C: Access token
    C->>API: Request + access token
    API->>API: Checks token type, issuer, signature/status, audience, expiry, scope
    API->>P: Checks account and permissions on order
    P-->>API: Decision under current policy
    API-->>C: Result or denial
~~~

Descriptive algorithm example (not production-ready source code):

~~~text
authorize(request, orderId):
    token = extractAccessToken(request)
    claims = verifyTokenUsingTrustedIssuerAndAllowedAlgorithm(token)
    require claims.isValid
    require claims.audience includes "orders-api"
    require claims.isWithinValidityWindow
    require claims.scope includes "orders:read"
    require tokenIsNotRevokedIfThisSystemTracksRevocation(token)
    require accountIsActive(claims.subject)
    require currentPolicyAllows(claims.subject, "read", orderId)
    return ALLOW
~~~

Here, **tokenIsNotRevokedIfThisSystemTracksRevocation** is merely an extension point: implementation depends on whether the model uses JWTs, introspection, revocation lists, or session state. If a system does not check live status in a given flow, it must **explicitly state the acceptable delay** before permission changes take effect, rather than assuming immediacy.

In HTTP APIs, missing/invalid tokens usually yield **401 Unauthorized** (with an appropriate challenge); an accepted token lacking permissions usually yields **403 Forbidden**. Responses must avoid leaking internal details about accounts and resources.

## 6. Expiration, Revocation, and Permission Changes Are Related but Distinct Issues

**Expiration** is a time limit set when issuing the token. Short-lived access tokens narrow the exposure window if leaked, yet cannot automatically stop all circulating tokens immediately when an account is locked mid-session.

**Revocation** is an action or state causing a token to no longer be accepted ahead of its scheduled expiration. In OAuth 2.0, there is a standard mechanism for clients to request token revocation (RFC 7009). How revocation takes effect on issued tokens depends on how the Authorization Server and Resource Server coordinate; never silently assume every API knows instantaneously.

**Permission changes** update policies for a subject or resource. Even while a token remains "active," an operation may still have to be denied because a role changed, a resource changed owners, delegated access was withdrawn, or business rules no longer allow it.

Mechanisms typically combine as follows:

| Mechanism | What does it solve well? | Trade-offs or controls needed |
| --- | --- | --- |
| Short-lived access tokens | Limits how long a leaked token can be exploited. | Does not guarantee instant invalidation; relies on clocks and ability to mint new tokens. |
| Opaque tokens + introspection | Allows Resource Servers to query token status from the Authorization Server (RFC 7662). | Adds network dependency, latency, availability concerns; caching "active" results can delay revocation awareness. |
| JWT + revocation list / session state | Stops some JWTs before expiration despite offline signature verification. | Requires data sync, TTL management, and cleanup of revocation data; effectively reintroduces some centralized state checks. |
| Per-resource permission checks | Reflects updated roles, ownership, and business policies. | Costs queries or requires caching tuned to sensitivity. |
| Refresh token rotation | Limits long-term usability of copied refresh tokens and signals reuse of old tokens. | Requires tracking token families/sessions, handling legitimate concurrent refreshes, and revoking upon suspected compromise. |
| Sender-constrained tokens (e.g., DPoP, mTLS) | Reduces the value of a copied token if the attacker lacks the bound key. | Requires client and API support, key protection, and proof verification; does not eliminate all risks on a compromised device. |

No single lifetime value fits all systems. Tokens for reading public information and tokens for transferring funds or security administration carry different risk levels. Design decisions must explicitly specify **the maximum time during which permission changes or revocations may not yet be reflected**. If an organization requires account lockouts to take near-instant effect, relying solely on a 15-minute JWT expiration is insufficient.

## 7. Refresh Tokens Do Not Make Access Eternal

In OAuth 2.0, refresh tokens help clients obtain new access tokens **while the session or authorization remains acceptable**. This differs from giving the client permanent permissions.

A sound lifecycle can look like this:

1. The Authorization Server issues a short-lived access token and, if the flow permits, a better-protected refresh token.
2. The Resource Server accepts only appropriate access tokens; refresh tokens go solely to the designated Authorization Server endpoint.
3. When the access token expires, the client requests a new one; the server can evaluate session state, consent, device, and policy.
4. When the user logs out, the account is locked, or risk is detected, the system can revoke refresh tokens/sessions and enforce revocation policy for circulating access tokens.
5. If **refresh token rotation** is used, a valid refresh yields a new refresh token and invalidates the old one per server rules. Anomalous reuse of an old token signals that token copying may have occurred.

Rules must be defined for handling two refresh requests arriving close together: legitimate concurrent reuse and theft-driven reuse look very similar. Never declare every old-token reuse an attack without accounting for client behavior and server design.

OIDC must also be understood properly: **an ID token is not an access token**, and claims reflecting authentication timing (such as **auth_time** in an OIDC context) can be useful for requiring recent authentication on sensitive actions. Having an older ID token or an unexpired access token does not prove the user recently supplied an authentication factor.

## 8. Theft and Replay: A Valid Token Can Still Be Held by Someone Else

Most bearer access tokens carry the trait: **whoever holds the token value can try using it**. Therefore, tokens must be protected from issuance, transmission, storage, and logging through expiration or destruction.

Scenarios requiring specific design:

| Scenario | Why is signature verification insufficient? | Appropriate controls |
| --- | --- | --- |
| Token leaks into logs, URLs, error trackers | Others can copy the exact valid string. | Transmit over TLS in proper headers; avoid tokens in URLs; redact tokens in logs and telemetry; revoke upon exposure. |
| XSS reads browser-stored data | Malicious script running in the same context can access tokens if storage permits. | Mitigate XSS/CSP; consider BFF or **HttpOnly, Secure, SameSite** cookies with proper CSRF defenses; avoid storing long-lived tokens where JavaScript can read them unnecessarily. |
| Compromised device or server | Keys/tokens can be extracted from the runtime environment. | OS secure storage, secrets management, sender-constrained tokens where suitable, anomaly detection, and session revocation. |
| Reusing token after role removal | Old token still holds scopes or roles from issuance time. | Dynamic permission checks, session/revocation state, or short-lived tokens with acceptable delay. |
| Sending token to the wrong API | A valid signature does not guarantee the token was issued for that API. | Verify **aud**, **iss**, token type, and scope per each API's contract. |
| Replaying critical requests | A valid bearer token does not stop the same token from being used multiple times. | Sender binding (DPoP/mTLS where suitable); proof replay defense, dedicated idempotency keys/nonces for operations requiring uniqueness. |

With **DPoP**, the client proves key control via a request-bound proof; the Resource Server must verify the proof, binding fields, and protocol replay protections. With **mTLS**, tokens can be bound to a client certificate. Both make copied tokens harder to use, yet do not replace key protection, client attack defenses, and access control checks.

Note that **preventing token replay** and **preventing duplicate execution of a transaction** are two separate problems. Even with a valid token used by the rightful owner, a payment API still needs idempotency or an equivalent business mechanism to avoid processing one command multiple times.

## 9. Misconceptions to Eliminate

**"Because the JWT is signed, the information inside is always true."** A signature lets you verify data was not modified after signing and was signed by an appropriate key. It does not update account status, roles, or resource ownership after issuance.

**"Having exp solves revocation."** Exp sets a time limit; early revocation requires additional mechanisms or policies. Short lifetimes only bound the risk window.

**"Opaque tokens always provide instant revocation."** Opaque tokens are often convenient for centralized status checks, yet lookup latency, caching, and implementation details still determine when revocation takes effect.

**"If scope permits, data permissions need no checking."** Scope bounds what the client is delegated to do; permission to act on a specific record must consult current business policies.

**"Logging out of the UI invalidates all tokens."** Clearing client-side tokens removes only a client-controlled copy. Previously copied tokens can persist, requiring server-side strategies for sessions, refresh tokens, and access tokens.

**"Rotating the signing key is the standard way to revoke one account."** Rotating/removing a key can invalidate whole batches of tokens signed by that key, causing broad impact. It is a key-lifecycle or incident-response tool, generally unsuitable for revoking a single session.

## 10. Applying This to API Design

When building authentication, authorization, and OAuth 2.0/OIDC services, explicitly answer these questions in design docs:

- **Who is the trust source?** Which issuers, token types, verification algorithms, and key sets does the API accept? How are trust boundaries between services defined?
- **For whom and for what was the token issued?** How does the API verify audience, scope, and token type? Does it prevent misuse of ID tokens or refresh tokens?
- **Is the token valid when received?** Are exp, nbf, and required revocation statuses checked? How are clock skew, key rotation, and introspection failures handled?
- **Where do current permissions live?** Which actions must query the latest policies, roles, resource ownership, or account status? How stale may cached permissions be?
- **What happens if a token leaks?** How long does it live, where is it stored, can it appear in URLs/logs, and are sender constraints and revocation/monitoring in place?
- **What happens if a refresh token is copied?** Are rotation, reuse detection, token-family revocation, or risk-based re-authentication present?
- **Are mid-session changes tested?** Test account lockouts, permission revocation, resource ownership transfers, cross-API token misuse, token replay, and expired tokens.

High-risk operations such as changing recovery emails, adding passkeys, transferring funds, or elevating privileges may require **recent re-authentication**, live session checks, and extra approvals. An unexpired access token does not automatically satisfy these requirements.

### Applied Example: Order Reading API

An API receives a JWT access token with 8 minutes remaining before expiration; the token has audience "orders-api" and scope "orders:read". The employee was just removed from the team handling order #123.

- **Cryptographic/time check:** May pass if signature, issuer, audience, and timestamps are all valid.
- **Scope check:** May pass because the token still contains "orders:read".
- **Permission check on order 123:** Must deny if current policy requires membership in the responsible team and the employee no longer meets that condition.
- **Design lesson:** A valid signature and a matching scope merely bring the request to the authorization evaluation step; they do not serve as a permanent certificate of access.

## Conclusion

A token is **conditional proof at the time of use**, tied to a trusted issuer, intended purpose, target recipient, lifetime, and system state. JWTs, opaque tokens, access tokens, refresh tokens, and ID tokens solve different parts of the authentication and authorization pipeline; none creates immutable access rights.

A secure system must combine **token verification**, **lifecycle bounds**, **awareness of revocation/permission changes**, and **authorization decisions on live resources**. Where theft or replay risks exist, add protections for storage, transmission, key possession proofs, and business logic. The single most important thing to specify clearly is: **until what point, in what situations, and with what consequences will the system accept information from an older token?**

### References

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
