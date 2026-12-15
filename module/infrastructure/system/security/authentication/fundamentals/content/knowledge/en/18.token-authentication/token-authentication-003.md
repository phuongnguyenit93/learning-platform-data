# Access Token

> **Chapter:** Token authentication  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners learn to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Understand an access token as a credential issued to access a resource server within a specific scope; know how to issue, transmit, verify, constrain, store, and revoke tokens without confusing them with passwords, login sessions, refresh tokens, or ID tokens.

## Learning Objectives

After this lesson, learners can:

1. Explain what an access token is used for in the client, authorization server, and resource server model.
2. Distinguish access tokens from ID tokens, refresh tokens, session cookies, API keys, and initial authentication credentials.
3. Compare opaque tokens and self-contained tokens, especially JWTs.
4. Distinguish bearer tokens from sender-constrained tokens and explain replay risks when tokens leak.
5. Read key attributes such as issuer, audience, scope, subject, expiration, and client identity without inferring permissions beyond their semantics.
6. Describe the token issuance and verification process at the resource server, including signature, issuer, audience, expiry, scope, and status.
7. Design transmission, storage, rotation, and revocation suited to web, mobile, and service-to-service environments.
8. Identify common pitfalls: token leakage, token substitution, algorithm confusion, audience mismatch, scope overreach, refresh-token misuse, and missing resource-level authorization.

## 1. What is an Access Token?

An **access token** is a credential issued by an authorization server to a client so the client can present it to a **resource server** when requesting access to protected resources. The token indicates that the request may be accepted within the granted permissions, intended recipient, lifetime, and conditions issued by the system.

In OAuth 2.0, an access token represents **authorization**. It can represent permissions delegated by a user to a client, or permissions of an application/service itself in a machine-to-machine flow. Therefore, not every access token means "a human user has logged in."

For example, a user grants a calendar app permission to read events. The app receives an access token intended for the Calendar API with calendar-read scope. When calling the API, the resource server inspects the token and decides whether the request falls within the granted permissions.

An access token is typically sent in an HTTP header:

~~~http
GET /v1/calendar/events HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

The word **Bearer** means the party holding the token can present it to exercise the corresponding permissions if the resource server accepts it. Thus, the token must be protected like a secret that grants access.

### Which Questions Does an Access Token Answer?

- Which authorization server issued the token?
- Which resource server/API is the token intended for?
- Which client and, if applicable, which subject does the token represent?
- Which permissions or scopes were granted?
- Is the token still within its lifetime and in a valid state?
- Are there binding constraints to a client, device, or proof key?

An access token **does not automatically answer all business authorization questions**. For instance, a `courses:read` scope may allow reading a category of resources, yet the API must still verify whether the user is permitted to view the specific course.

## 2. Components in the Access Token Model

A common model has three roles:

| Component | Responsibility | Trust assumptions |
| --- | --- | --- |
| **Client** | Application acting on behalf of a user or workload that requests tokens and sends them to APIs. | Client must not self-assert permissions; must protect tokens and send them only to the intended resource. |
| **Authorization Server (AS)** | Authenticates/authorizes per appropriate flow, enforces policy, and issues tokens. | Issues tokens only after validating client, principal, grant, scope, and related conditions. |
| **Resource Server (RS)** | API receiving tokens, verifying them, and enforcing permissions on resources. | Must not trust unverified tokens; must not equate a valid token with access to all objects. |

A system may separate the authorization server from the identity provider, or one provider may perform both roles. Even so, **identity authentication** and **granting API access** remain two distinct concerns.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Request a feature
    C->>AS: Request access token per suitable grant
    AS->>AS: Validate client, grant, subject, and policy
    AS-->>C: Access token and related metadata
    C->>RS: API request + Authorization: Bearer
    RS->>RS: Verify token and policy
    RS->>RS: Check permissions on resource/action
    RS-->>C: Permitted data or denial
~~~

This diagram illustrates only the conceptual flow. In Authorization Code Flow, the browser is typically redirected to the authorization server; in Client Credentials, a workload authenticates directly with the authorization server. A resource server should never receive a user's password to exchange it for a token on its own.

## 3. How Access Tokens Differ from ID Tokens, Refresh Tokens, and Sessions

Tokens may be returned together in the same token response, yet serve distinct purposes.

| Type | Primary purpose | Typical consumer | Used to call protected APIs? |
| --- | --- | --- | --- |
| **Access token** | Carries access rights to a specific resource server. | Client presenting to API. | Yes, if intended for that API and still valid. |
| **ID token (OIDC)** | Conveys authentication results and subject info to an OIDC client. | Client/Relying Party. | Not by default; do not use instead of an access token. |
| **Refresh token** | Obtains new access tokens under the granted authorization and policy. | Client sending to authorization server. | No; never send to resource APIs as a bearer access token. |
| **Session cookie** | Maintains application session between browser and application. | Browser presenting to that session's application. | May be used internally by an app, but is not automatically an OAuth access token. |
| **API key** | Identifies a client/workload or integration per API design. | Client sending to API/gateway. | Possibly per API contract; semantics and lifecycle differ from OAuth tokens. |

### 3.1 An Access Token Is Not an ID Token

OpenID Connect (OIDC) adds an identity authentication layer on top of OAuth 2.0. An **ID token** is issued to the OIDC client to communicate information about the authentication event. An **access token** is issued to access a resource server.

For example, an ID token has audience `learning-app`, whereas an access token has audience `learning-api`. Sending the ID token to `learning-api` should be rejected due to wrong audience and wrong purpose.

Do not conclude that any token containing a subject claim is valid proof for every API. Resource servers must know which token types are accepted and validate the exact issuer, audience, signature, and policy.

### 3.2 An Access Token Is Not a Refresh Token

Access tokens typically have relatively short lifetimes to limit the exposure window if leaked. Refresh tokens live longer and should only be presented to the authorization server to obtain new access tokens.

If a refresh token is stolen, an attacker can keep obtaining new access tokens. Therefore, refresh tokens must be protected, managed with rotation/reuse detection or sender constraints per architecture, restricted in permissions, and supported by revocation.

### 3.3 An Access Token Is Not a Session Cookie

A web application may use its own session cookie for the browser while using access tokens only on the backend when calling APIs. Cookies are checked against application session state; access tokens are checked against resource server policy. Do not conflate the two simply because both are sent with requests.

## 4. Two Common Forms of Access Tokens: Opaque and Self-Contained

Access tokens are not required to be JWTs. OAuth 2.0 does not mandate JWT format for all access tokens; the format depends on the authorization server and deployment profile.

| Characteristic | Opaque token | Self-contained token (e.g., JWT) |
| --- | --- | --- |
| Contents | String carrying no directly readable claims. | Contains claims packaged in a structured token format. |
| Verification | Resource server looks it up or calls introspection at the authorization server. | Resource server checks signature and claims against trusted configuration. |
| State | Typically easier to reflect centralized revocation state. | Can be verified locally, but immediate revocation is harder without extra state checks. |
| Size | Usually shorter; does not carry many claims. | Can be large due to header, payload, and signature. |
| Privacy | Contents are not decoded from the token string itself, though still a bearer secret. | JWT payload is usually only Base64URL-encoded, not encrypted; any holder can read claims. |
| Dependencies | Requires connectivity to lookup/introspection or state caching. | Requires verification keys and consistent acceptance policies. |

### Opaque Tokens

An opaque token can be a random string with sufficient entropy. The resource server does not interpret its contents, instead verifying it via introspection or a designed lookup mechanism:

~~~text
Client -> Resource Server: Bearer opaque-token
Resource Server -> Authorization Server: Introspect token
Authorization Server -> Resource Server:
    active, client_id, subject, scope, audience, expiry
Resource Server:
    verify response and apply resource policy
~~~

Introspection responses must be protected, and only authorized resource servers should be allowed to query them. Cached results need an appropriate TTL: caching too long can allow recently revoked tokens to remain accepted.

### Self-Contained Tokens

JWT (JSON Web Token) is a common format for self-contained tokens. A signed JWT (JWS compact serialization) typically has the structure:

~~~text
base64url(header).base64url(payload).base64url(signature)
~~~

Header and payload are Base64URL-encoded, not encrypted by default. The signature detects tampering and verifies the issuing source if algorithms/keys are configured properly. Do not put passwords, secrets, biometric data, or unnecessary sensitive data in the payload.

JWTs are convenient for local verification at resource servers without calling introspection on every request. In exchange, a token may remain accepted until expiration unless the server checks state or has supplementary revocation mechanisms.

**Both opaque tokens and JWTs can serve as access tokens.** One cannot conclude a token is secure simply because it is a JWT or simply because the payload is signed.

## 5. Reading JWT Structure and Important Claims

Illustrative payload example:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "learning-api",
  "client_id": "learning-web",
  "scope": "courses:read profile:read",
  "iat": 1795334400,
  "exp": 1795335300,
  "jti": "token-instance-unique-id"
}
~~~

These values are for explanation only. This is not a signed token and must not be used in production.

| Claim | Common meaning | How to verify |
| --- | --- | --- |
| **iss** | Issuer, the token-issuing party. | Must match the trusted configured issuer exactly. |
| **sub** | Subject, the principal the token refers to. | Interpret relative to issuer and grant type; may be a user or another principal. |
| **aud** | Audience, the intended recipient. | Resource server must find itself in the audience per policy. |
| **client_id** | Client that requested or is bound to the token per profile. | Used for client policy; does not replace subject or permissions. |
| **scope** | Granted permissions/scope. | Accept only scopes needed for the endpoint/action. |
| **iat** | Issued-at timestamp. | Used for time checks and auditing; does not prove the user just re-authenticated. |
| **exp** | Expiration timestamp. | Reject after expiration, optionally allowing small clock skew per policy. |
| **nbf** | Not valid before this timestamp, if present. | Do not accept before the allowed time. |
| **jti** | Token identifier, if present. | Can support auditing/denylists or duplicate detection; alone does not stop replay. |

Not every access token carries all of these claims. Claim semantics depend on the token profile, issuer, and protocol. Resource servers must have a clear contract specifying required claims and how they are interpreted.

### Do Not Trust JWT Contents Simply Because They Decode

Someone can modify the Base64URL payload and reassemble a JWT string. If the resource server only decodes and reads `scope=admin` without verifying the signature, an attacker can self-assign privileges.

**Correct sequence:** verify the signature using a trusted key, validate allowed algorithms, issuer, audience, time bounds, and required claims; only then use claims to enforce policy.

## 6. Bearer Tokens and Sender-Constrained Tokens

### 6.1 Bearer Tokens

With a bearer token, whoever holds the token can present it to use its permissions. The resource server does not necessarily know whether the sender is the original client.

Risks:

- Token leaked via logs, URLs, browser storage, crash reports, or proxies.
- Token stolen via malware/XSS or shared devices.
- Token replayed from another machine while still valid.
- Client sends the token to the wrong domain or endpoint due to unsafe redirects.

Therefore, bearer tokens require TLS transmission, secure storage, appropriate lifetimes, constrained audience/scope, and leakage controls.

### 6.2 Sender-Constrained Tokens

A sender-constrained token is bound to a key or a mechanism proving client possession. When the token is copied, an attacker cannot easily use it without the corresponding key.

Common mechanisms:

- **mTLS-bound access token:** token is bound to a client certificate; the resource server verifies both the token and the certificate on the connection.
- **DPoP (Demonstrating Proof of Possession):** client signs a proof with a private key bound to the HTTP method, URI, and protocol attributes; the resource server verifies the proof and token binding.

These mechanisms reduce the risk of replaying stolen tokens, though they do not eliminate all threats. If an attacker compromises the device/client itself or steals the private key too, they can still use the credential. Key protection, proof verification, and lifecycle management remain essential.

| Type | If the token alone is copied | Additional checks |
| --- | --- | --- |
| Bearer | Can be reused while valid and matching audience/scope. | Signature/introspection, expiry, TLS, and policy. |
| mTLS-bound | Without the corresponding client certificate/key, the request fails binding checks. | Client certificate and binding inside token. |
| DPoP-bound | Without a proof signed by the corresponding key, the request is rejected. | Proof signature, method, URI, time, nonce/replay cache, and token binding. |

## 7. Access Token Issuance Workflow

An authorization server should issue a token only after determining **who is requesting, under which grant, for which resource, and with what permissions**.

A general workflow:

1. Client initiates a request using an allowed OAuth grant/flow.
2. Authorization server authenticates/verifies the client per client type and suitable authentication method.
3. If a user is involved, the system authenticates the user and collects consent/authorization per policy.
4. Server checks the grant, requested scope, audience/resource, account status, and policies.
5. Server mints the token per the selected profile, with appropriate lifetime and required claims.
6. Server returns the token over a protected channel without logging the token.
7. Client stores the token and presents it only to the designated resource servers.

### Common Grants

| Flow | Represented principal/permissions | Notes |
| --- | --- | --- |
| **Authorization Code + PKCE** | User delegating to a client. | Standard flow for web/mobile; validate redirect URI, state, PKCE, and token response. |
| **Client Credentials** | The client/workload itself. | No end user by default; scopes must reflect service permissions. |
| **Device Authorization Grant** | User completes authentication/authorization on another device. | Suitable for input-constrained devices; must limit polling and lifetime. |
| **Refresh Token Grant** | Client uses refresh token to obtain a new access token. | Requires rotation, reuse, scope, and client-binding controls. |

Do not use the Resource Owner Password Credentials grant in new designs; it requires the client to handle user passwords directly and does not fit the modern OAuth model. Do not invent custom grants or skip redirect/PKCE checks to simplify flows.

### Who Can an Access Token Represent?

- In authorization code flow, the token typically ties to the client and permissions granted by the user.
- In client credentials, the token typically represents the workload/client itself, not an end user.
- In some delegation architectures, tokens can carry actor/delegation info per a specific profile.

Resource servers must interpret subject and client semantics accurately. Never assume `sub` is always a human user ID or `client_id` is a user's identity.

## 8. Verifying Access Tokens at the Resource Server

The resource server is where API permissions are enforced. Never trust a token just because the client sent it in a header.

### 8.1 Verification Steps

For a JWT access token, the process typically includes:

1. **Format and size checks:** reject malformed tokens or tokens exceeding size limits.
2. **Select issuer/keys from trusted configuration:** never take `iss`, `jku`, or `x5u` from the token to dynamically load arbitrary keys.
3. **Verify algorithm:** allow only configured algorithms; reject `none` and algorithm confusion vectors.
4. **Verify signature:** use the public key matching the issuer and `kid` via controlled JWKS/cache.
5. **Verify issuer:** `iss` must match the trusted issuing source.
6. **Verify audience:** token must be intended for the current API.
7. **Verify time bounds:** `exp`, `nbf`, `iat` per policy and small allowed clock skew.
8. **Verify token type/profile:** reject ID tokens, refresh tokens, or other-purpose tokens in place of access tokens.
9. **Verify scope/claims and status:** token is not revoked if the architecture supports status checks; client, subject, and other conditions are valid.
10. **Enforce authorization:** check permissions on the specific resource/action.

For opaque tokens, the resource server usually calls introspection or looks up state from a trusted store. Secure the connection, authenticate the resource server to the introspection endpoint, verify `active`, `audience`, `scope`, `expiry`, and cache appropriately.

### 8.2 Pseudocode

~~~text
function authorizeApiRequest(request, resource, action):
    token = extractBearerToken(request)
    if token is absent or token exceeds size limit:
        return UNAUTHENTICATED

    claims = verifyAccessTokenUsingTrustedConfiguration(token)
    if claims is invalid:
        return UNAUTHENTICATED

    if not audienceIncludesThisResourceServer(claims.aud):
        return UNAUTHENTICATED

    if tokenExpiredOrNotYetValid(claims):
        return UNAUTHENTICATED

    if not requiredScopePresent(claims.scope, action):
        return FORBIDDEN

    principal = resolvePrincipalFromTrustedClaims(claims)
    if not hasPermission(principal, resource, action):
        return FORBIDDEN

    return ALLOW
~~~

This is pseudocode, not a complete JWT library. In implementation, use a vetted library, configure algorithms explicitly, and verify token types. Do not hand-roll signature verification logic.

### 8.3 Why Is Audience So Important?

Suppose the authorization server issues a token intended for `billing-api`. If `profile-api` also accepts that token without checking audience, the token can be misused across services. This creates risks of **token substitution** or confused deputy attacks.

A token with a valid signature but the wrong audience must still be rejected. A signature only proves the token has not been tampered with and was issued by the corresponding key; it does not prove the token is meant for the receiving API.

## 9. Scope Does Not Replace Resource-Level Authorization

Scope describes granted permission boundaries at the protocol/API level. For example:

~~~text
scope = "courses:read profile:read"
~~~

It may indicate that the client is allowed to call the course-reading and profile-reading endpoints. However, the resource server still needs to verify:

- Is the subject enrolled in or a member of the requested course?
- Is the client allowed to access data on behalf of that subject?
- Does the resource belong to the appropriate tenant/organization?
- Does the specific action require an additional role or business state?
- Are there sensitive data protection or step-up policies?

For instance, a token with scope `courses:read` does not automatically allow student A to view student B's progress. The API must verify the relationship between principal, course, and target data.

**Scope is typically a coarse-grained permission layer; business authorization still happens at the resource server.** Do not stuff every granular role or personal detail into the token if the API can query an authoritative permission source, as doing so bloats tokens and complicates revocation.

## 10. Expiration, Refresh, and Token Revocation

### 10.1 Access tokens should have appropriate lifetimes

The longer a token lives, the larger the abuse window if compromised. Overly short tokens can increase refresh traffic and degrade user experience. Lifetimes should be based on:

- Resource value and impact of token compromise.
- Trust level of the client and token storage location.
- Revocation or state-checking capabilities.
- Sender-constraint mechanisms.
- Authentication freshness requirements and business policy.

No single TTL fits every API. Access tokens are typically shorter-lived than refresh tokens, with exact values defined by profile and threat model.

### 10.2 Refresh tokens

Refresh tokens are sent to the authorization server, never to resource servers. When valid, the authorization server can issue new access tokens according to authorized permissions.

Measures:

- Bind refresh tokens to the client and grant.
- Store securely; avoid logs and URLs.
- Rotate refresh tokens where appropriate; detect reuse of old tokens per profile.
- Revoke upon logout, password change, consent revocation, or suspected account compromise.
- Consider sender constraints or client binding.
- Never issue broader scopes than the original grant without fresh authorization.

### 10.3 Revoking access tokens

There is a key difference between the two models:

| Model | Revocation |
| --- | --- |
| Opaque token + introspection | Authorization server can return `active=false`; timeliness depends on cache and introspection frequency. |
| Locally verified self-contained JWT | Often difficult to revoke immediately if resource servers do not check state/denylists or key/subject versions; tokens may remain valid until `exp`. |

Mitigation measures:

- Short TTLs to bound the exposure window.
- Denylists by `jti` or token reference when selective revocation is needed.
- Token introspection or centralized session/version checks.
- Rotate signing keys if a key is compromised, with a plan for handling existing tokens.
- Revoke refresh tokens to stop issuance of new access tokens.
- Check account/authorization status at the API for sensitive actions.

Signing key rotation has a broad blast radius; avoid using it to revoke a single token when better mechanisms exist.

## 11. Secure Token Storage and Transmission

### 11.1 Presenting tokens

Typically, access tokens are sent in a header:

~~~http
Authorization: Bearer <access-token>
~~~

Do not send tokens in query strings. URLs are frequently recorded in browser history, server/proxy logs, analytics, referrers, or screenshots. Headers can also be logged, so redaction is needed at gateways, tracing, and error reporting.

### 11.2 Browsers

For web applications, token storage choices carry different risks:

- **BFF/server-side session:** the browser holds a protected session cookie; the backend holds tokens and calls APIs on the browser's behalf. This avoids exposing access/refresh tokens to JavaScript.
- **HttpOnly Secure cookie:** JavaScript cannot read the cookie directly, though requests automatically send cookies, requiring CSRF and SameSite defenses.
- **Web storage (localStorage/sessionStorage):** JavaScript can read them; XSS can exfiltrate tokens. Avoid storing long-lived or high-privilege tokens here when safer architectures exist.

No storage mechanism is automatically safe if an application has XSS or broken authentication logic. Mitigate XSS, apply proper CSP, encode outputs, maintain dependency hygiene, and apply CSRF controls per architecture.

### 11.3 Mobile and workloads

- Mobile apps should use platform secure storage/keychain/keystore, restrict token persistence, and protect the device context.
- Workloads/servers should use secret managers, workload identity, or short-lived token issuance; avoid hardcoding tokens in committed source/configs.
- Never share a single token across multiple unrelated workloads.
- Never pass tokens on command lines, shell history, build artifacts, or logs.
- Distinguish credentials used to obtain tokens from the issued access tokens themselves.

### 11.4 TLS and domains

Access tokens must be transmitted over TLS to the exact resource server. Clients must control redirects and avoid forwarding the `Authorization` header to unauthorized hosts. Gateways/proxies must avoid writing raw tokens to access logs.

## 12. Common Risks with Access Tokens

| Risk | How it occurs | Control |
| --- | --- | --- |
| **Token leakage** | Token exposed via logs, URLs, storage, crash dumps, or source code. | Redaction, secure storage, secret scanning, TLS, TTL, and revocation. |
| **Replay** | Bearer token copied and replayed. | Sender constraints, TTL, audience, TLS, and behavioral controls. |
| **Audience confusion** | API accepts tokens issued for another service. | Mandatory `aud` validation. |
| **Issuer confusion** | Trusting tokens from unconfigured issuers. | Issuer allowlist and trusted key configuration. |
| **Algorithm confusion** | Resource server accepts unexpected algorithms or mishandles headers. | Algorithm allowlist, standard libraries, reject `none` and unsafe configs. |
| **Key confusion / JWKS abuse** | Token specifies arbitrary key URLs or `kid` is handled unsafely. | Fetch JWKS from pre-configured issuer, sanitize/scope `kid`, cache, and rotate keys. |
| **Token substitution** | Using ID tokens/refresh tokens or wrong-resource tokens at an API. | Verify token type/profile, audience, and purpose. |
| **Scope overreach** | Issuing broader scopes than needed. | Least privilege, consent/policy, and endpoint checks. |
| **Long-lived token** | Leaked token stays valid for a long time. | Appropriate TTLs, secure refresh flows, and revocation. |
| **Claim trust error** | API trusts `role`/`sub` without verifying semantics and source. | Issuer/claim contracts, signature verification, and separate authorization. |
| **Refresh token reuse** | Old refresh token replayed after rotation. | Reuse detection, revoke token family/session, and sender constraints where appropriate. |
| **Confused deputy** | API uses its own permissions on behalf of a caller without binding subject/resource. | Explicit delegation, audience/scope, actor context, and permission checks. |

### JWTs Are Not Encrypted by Default

JWS-style JWTs usually only sign content. Payloads can be read via Base64URL decoding. Do not place secrets or sensitive data in a JWT assuming the signature hides them. If confidentiality is required, use appropriate encryption or keep that data out of the token.

## 13. Authorization and Trust Boundaries

A resource server should treat a token as **untrusted input requiring verification**, not a complete authorization decision.

~~~mermaid
flowchart TD
    C["Client sends request + access token"] --> V["Resource server verifies token"]
    V --> Q{"Valid token, right issuer/audience,\nunexpired, and right type?"}
    Q -->|"No"| X["401 Unauthorized"]
    Q -->|"Yes"| S["Construct principal from trusted claims"]
    S --> P{"Scope and permissions on resource/action pass?"}
    P -->|"No"| F["403 Forbidden"]
    P -->|"Yes"| R["Execute business logic"]
    R --> O["Return permitted result"]
~~~

Distinguish common responses:

- **401 Unauthorized:** missing or invalid credential; token is malformed, expired, or unacceptable.
- **403 Forbidden:** token/identity was accepted, but the principal lacks permission to perform the specific action.

APIs may return more generic responses per threat model to avoid information disclosure, while keeping clear semantics in system design and client behavior.

### Do Not Trust Client-Supplied Claims

Fields like the following in request bodies/headers do not prove permissions:

~~~json
{
  "userId": "admin-1",
  "role": "administrator",
  "mfaPassed": true
}
~~~

The server must derive the principal from verified tokens/sessions and query permissions from an authoritative source. If the token carries permission claims, use them strictly per the contract defined with the issuer and still check specific resources.

## 14. Real-World Example: Learning API

Suppose a student logs in via OIDC and grants an application permission to read learning progress.

### 14.1 Token issuance

1. The student opens the learning app.
2. The app redirects to the IdP/authorization server using Authorization Code + PKCE.
3. The user authenticates and consents to progress-reading permissions.
4. The authorization server issues an access token intended for `learning-api` with scope `progress:read`.
5. The app stores the token per the appropriate architecture.

### 14.2 Calling the API

~~~http
GET /api/courses/course-123/progress HTTP/1.1
Host: api.learning.example
Authorization: Bearer <access-token>
Accept: application/json
~~~

Resource server:

1. Verifies the token against the configured issuer.
2. Verifies the audience is `learning-api`.
3. Checks expiration, signature/introspection, token type, and status.
4. Verifies scope `progress:read`.
5. Identifies subject and client from trusted claims.
6. Verifies the student is authorized to view progress for `course-123`.
7. Returns only data within the permitted scope.

If the token has the right scope but the subject is not enrolled in the course, the API still denies access. If the token is intended for `billing-api`, `learning-api` must also reject it even if the signature is valid.

### 14.3 When an access token leaks

If a token leaks, operations teams must determine:

- Issuer, client, subject, and audience.
- Scope and remaining lifetime.
- Whether the token is bearer or sender-constrained.
- Which APIs accepted the token and what data/actions were involved.
- Whether a refresh token was also leaked.
- Which tokens, refresh-token families, sessions, or root credentials must be revoked.
- Whether the account owner needs notification or the device/client needs investigation.

Never simply delete the token from a client-side database and assume the attacker lost access; handle tokens at the authorization/resource servers per the designed revocation mechanism.

## 15. Testing Access Tokens

| Scenario | Expected outcome |
| --- | --- |
| Valid token, right audience, scope, and expiry | API proceeds to verify resource/action permissions before allowing. |
| Expired token | Reject; client may request a new token via refresh flow if permitted. |
| Token with invalid signature | Reject. |
| Token from untrusted issuer | Reject. |
| Token with audience of another API | Reject. |
| ID token sent as access token | Reject due to wrong type/purpose or audience. |
| Refresh token sent to resource server | Reject. |
| Valid token but missing scope | Reject permission. |
| Valid scope but subject lacks permission on resource | Reject per business authorization. |
| JWT with algorithm outside allowlist | Reject. |
| Token revoked in introspection/denylist | Reject per authoritative state. |
| Bearer token copied to another client | Risk bounded by TTL; sender-constrained tokens must require corresponding proof/key. |
| Token appearing in logs | Redaction ensures no plaintext tokens exist. |
| JWT with unknown `kid` or header pointing to external JWKS | Do not load arbitrary keys; reject or process strictly per trusted source. |
| Token with valid scope calling admin endpoint | API rejects if scope/role/resource policy forbids it. |

## 16. Design and Operations Checklist

- [ ] Defined whether the token represents a client, user, or workload.
- [ ] Distinguished access tokens from ID tokens, refresh tokens, sessions, and API keys.
- [ ] Selected opaque vs. self-contained based on introspection, latency, and revocation needs.
- [ ] Defined issuer, audience, scope, subject, token type, and lifetime.
- [ ] Selected appropriate OAuth grant/flow; used Authorization Code + PKCE for public clients per profile.
- [ ] Configured resource servers to verify tokens with standard libraries.
- [ ] Allowlisted algorithms and managed JWKS/`kid` from trusted sources.
- [ ] Verified signature, issuer, audience, expiry, `nbf`, and token type.
- [ ] Enforced authorization per resource/action, not just scope.
- [ ] Protected tokens from logs, URLs, frontend storage, and crash reports.
- [ ] Bounded TTLs, scopes, audiences, and quotas.
- [ ] Implemented rotation/revocation or explicitly accepted JWT revocation trade-offs.
- [ ] Protected refresh tokens and enabled reuse detection when rotation is used.
- [ ] Considered DPoP/mTLS sender constraints for high-risk tokens.
- [ ] Built tests for wrong issuer, audience, signature, expiration, scope, token type, and resource ownership.

## 17. Self-Check

**Question 1.** What is an access token used for in OAuth?

**Answer:** It is a credential presented by a client to a resource server to access resources within granted permissions. It is not by default proof of user login for every application.

**Question 2.** Why must an OIDC ID token not be sent to an API instead of an access token?

**Answer:** An ID token is intended for the OIDC client and carries authentication semantics; an access token is intended for the resource server and API access rights. Their audiences and purposes differ.

**Question 3.** How do opaque tokens and JWTs differ?

**Answer:** Opaque tokens require lookup/introspection to learn state and permissions; JWTs are self-contained with claims that can be verified locally via signatures and policy. JWTs are typically harder to revoke immediately without additional mechanisms.

**Question 4.** Why can a leaked bearer token be replayed?

**Answer:** Because any holder of the token can present it without proving possession of another key. Tokens must be protected, bounded in lifetime/audience, and optionally bound to the client via DPoP or mTLS.

**Question 5.** Is a valid JWT signature enough for an API to accept a token?

**Answer:** No. It must also check the algorithm, issuer, audience, expiration, token type, scope, and status/policy; after that, resource/action authorization must still be enforced.

**Question 6.** Does a recent `iat` prove the user just re-authenticated?

**Answer:** No. `iat` is when the token was issued. A new token can be issued via a refresh token without interactive user re-authentication.

**Question 7.** Why is `aud` important?

**Answer:** It identifies the intended recipient. Valid tokens meant for another API must be rejected, preventing token substitution and confused deputy issues.

**Question 8.** Does scope `courses:read` allow a user to view someone else's course?

**Answer:** Not automatically. The API still checks the relationship between the principal, resource, and action.

**Question 9.** Why should refresh tokens never be sent to a resource server?

**Answer:** Refresh tokens are only for the authorization server to obtain new access tokens. Resource servers are not responsible for accepting them as API access credentials.

**Question 10.** When a JWT is revoked, why might a resource server still accept it?

**Answer:** If the resource server only verifies signatures locally, the JWT remains valid until `exp`. Early revocation requires introspection, denylists, status checks, or equivalent mechanisms.

## Remember

**An access token is a credential granting access to a resource server within a defined scope.** It can be an opaque token requiring introspection or a self-contained JWT requiring signature and claim verification. A valid token must match the expected issuer, audience, expiration, token type, and scope; the resource server must still enforce permissions on the specific resource and action.

Protect access tokens like bearer secrets: transmit only over TLS, keep out of URLs/logs, store per appropriate architecture, bound TTL/scope/audience, protect refresh tokens, and plan rotation/revocation. Clearly distinguish access tokens from ID tokens, refresh tokens, sessions, and API keys; consider DPoP/mTLS when client token binding is needed. **A valid signature is only one part of the decision; security depends on the entire lifecycle of issuing, transmitting, verifying, and using tokens.**
