# Authentication Requirements Before Issuing a JWT

> **Scope:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. This article presents general security principles for JWT issuance systems, independent of programming language or framework.

## 1. Why Must Authentication Occur Before Issuing a JWT?

When a system issues a JSON Web Token (JWT), it is making a **verifiable assertion** about a subject (`sub`), an issuer (`iss`), an intended token recipient (`aud`), and related attributes/privileges. A digital signature enables the recipient to detect token tampering and verify the issuing source; **the signature does not prove that the initial authentication process was correct**. If a token is issued to an unauthenticated user or assigned incorrect permissions, a validly signed JWT can still create severe risks.

Three decisions must be separated:

1. **Authentication:** What evidence allows the system to trust that the request originates from the claimed user, device, or service?
2. **Authorization:** Which actions and resources is the authenticated subject permitted to access, and which permission scopes (`scope`) may they receive?
3. **Token issuance:** Have all conditions been met to generate a token carrying appropriate claims, an expiration time, the right intended audience, and protection via a signing key?

JWT is a **token format**, not a login method. Many JWTs in practice are signed JWSs, **not encrypted**: the payload content can be read after Base64URL decoding. Do not place passwords, OTP codes, secret keys, or unnecessary sensitive data into claims.

Not every JWT represents a user who has just logged in. Tokens for services, devices, server jobs, or renewed sessions may rely on other evidence. The core condition is that **the subject and trust level must be verified using a mechanism appropriate to the issuance purpose**.

## 2. Conditions to Verify

| Condition Group | Questions to Answer Before Issuance | When Failed |
| --- | --- | --- |
| Channel and request | Does the request arrive over a secure channel; are the token type, flow, and inputs supported? | Reject the request or redirect to a secure flow |
| Authentication evidence | Are the credentials, certificate, authorization code, assertion, or refresh token genuinely valid and active? | Do not issue the JWT |
| Identity/subject | Can a trustworthy subject of the right type (user, service, device) be identified? | Do not derive `sub` from unverified data |
| Status and risk | Is the subject disabled, locked, session-revoked, or requiring additional authentication? | Block or require the appropriate authentication step |
| Requesting application | Is the client permitted to receive the requested token type, audience, scope, and flow? | Reject or adjust according to policy |
| Permissions and claims | Do the permissions to be placed in the token originate from a trusted server and are they permitted to be granted? | Strip invalid permissions or reject |
| Issuance policy | Have `iss`, `sub`, `aud`, lifetime, signing key, and algorithm been securely determined? | Do not sign/issue until all conditions are met |

These checks do not necessarily have to be seven sequential calls. Some checks may be performed at the API gateway, Identity Provider, authorization server, or issuance service. What matters is **never skipping a condition simply because another component already supplied a username or claim**.

## 3. Verifying Evidence by Flow

### 3.1. Direct Login with Credentials

For example, a user submits an account name and password to request an access token:

- Only accept credentials over a properly configured TLS channel; validate input data and enforce request size limits.
- Look up the identity from a trusted source; verify the password against the stored derived value using a dedicated password-hashing algorithm such as Argon2id, scrypt, or bcrypt, depending on system policy. Never compare passwords against stored plaintext.
- Apply brute-force rate limiting, anomaly monitoring, and error responses that do not disclose whether an account exists.
- If the account has multi-factor authentication (MFA) enabled, or policy/risk requires stepped-up authentication, treat login as complete only after the additional evidence is validated.
- Re-check account status and restrictions that may have changed during authentication before creating the token.

**Example:** A user enters the correct password, but the mandatory OTP verification step fails. The system does not yet have sufficiently strong authentication evidence for that session, so it must not issue an access token with full login privileges.

### 3.2. Federated Login / SSO

When a system receives an identity assertion from an external provider, merely "having a token sent to it" is **not enough** to trust the identity:

- Trust only configured providers; verify the signature and algorithm against an allowlist, with verification keys bound to the exact issuer.
- Validate required fields of the incoming assertion or token according to the protocol: such as `iss`, `aud`, `exp`, `nbf` if present, and `nonce` when required by the OpenID Connect flow; validate the status, consistency, and single-use property of the authorization code if applicable.
- Map the identifier from the external provider to an internal subject using controlled rules. Do not assume a client-supplied email or display name is a verified identifier.
- Only after information from the external source has been verified should the system consider issuing **its own JWT**, with `iss`, `aud`, and permissions determined by itself.

**Example:** A properly signed ID token has an `aud` intended for a different application. The system must reject using that token as login evidence for the current application.

### 3.3. Service-to-Service Calls (Machine-to-Machine)

Even without a logged-in user, a JWT can still be issued if the protocol permits it and **the application/service identity has been authenticated**. Evidence may be a properly protected client secret, an mTLS certificate, workload identity, or an equivalent authentication mechanism.

The system must verify the client identity, allowed grant/flow type, resource scope, and permissions granted to **that service itself**. Do not assign a user's `sub` merely because the service sends a username. If the service acts "on behalf of" a user, valid authorization/delegation under the specific protocol is required.

### 3.4. Renewal via Refresh Token

Exchanging a refresh token for a new access token typically **does not require re-entering a password every time**, but the refresh token itself must be verified as previously issued evidence:

- Verify validity, expiration, revocation status, binding to the client/session, and sender-constraining rules if applied.
- Apply refresh token rotation, reuse detection, or corresponding protections according to the security model.
- Re-evaluate relevant policies: whether the account is locked, the session has been revoked, permissions have been reduced, new risk levels apply, or re-authentication is required.
- Do not grant additional new permissions simply because the caller requests a broader scope. Typically, the new token must not exceed the permission scope allowed by the current grant/session.

A refresh token does not necessarily have to be in JWT format; it is often an opaque value. **Do not validate a refresh token by blindly decoding it as an access JWT**.

## 4. Checking Status, Trust Level, and Risk

After login evidence is valid, the system must still evaluate whether the subject remains **eligible to receive a token**. Depending on the system, conditions include:

- The account or service has not been locked, disabled, or deleted; organization/tenant policy still permits access.
- The session, device, or grant has not been revoked; the request has not exceeded rate limits or violated anti-abuse policies.
- The authentication level just achieved satisfies the intended operation. Sensitive permissions may require **step-up authentication** (e.g., re-authenticating with MFA), even when a normal session remains valid.
- Business-required verification details (e.g., verified email before accessing a specific feature) are evaluated according to exact policy; do not assume every system mandates that condition.
- Anomaly signals such as changes in device, access location, login velocity, or signs of session hijacking are handled according to risk policy.

**A "logged-in" state does not mean "granted all permissions."** The system may allow authentication to succeed while issuing only a token with restricted permissions, requiring additional authentication, or denying token issuance for a specific audience.

## 5. Checking Token Issuance Permissions and Claims Before Signing

An issuance request typically contains parameters such as token type, `scope`, `audience`, client, and duration. Do not copy caller-supplied values directly as JWT content.

| Claim / Information | Determination Principle |
| --- | --- |
| `iss` (issuer) | Configured by the issuing server; never accept arbitrary values from the client |
| `sub` (subject) | Derived from an authenticated/reliably mapped identifier; should be stable and not disclose unnecessary data |
| `aud` (audience) | Specifies the exact service accepting the token; must be an audience permitted by policy |
| `iat`, `nbf`, `exp` | Based on server clock, lifetime, and limits by token type; `nbf` is optional in many contexts |
| `jti` | Unique token identifier when needed to support tracking, replay protection, or revocation |
| `scope` / permissions / role | Derived from server-side authorization decisions; bounded by the permissions of the subject, client, grant, and resource |
| `amr` / `acr` (if used) | Reflects only the authentication methods or assurance level actually achieved, per exact protocol semantics |

For example, a client requests `orders:read orders:delete` but is only permitted to read orders: the server may issue only `orders:read` if the protocol and policy allow issuing a subset, or reject the request. **Never trust a `role: admin` field in the request** to create a corresponding role in the JWT.

Before signing, ensure:

1. The token type and claim structure match the active protocol; **ID tokens and access tokens serve different purposes** and cannot be arbitrarily interchanged.
2. The lifetime is bounded according to policy and risk level; server clocks are synchronized. Avoid overly long-lived tokens because an issued token may remain valid after permissions change.
3. The signing key is under the issuer's control and still active, and the algorithm is chosen from a fixed configuration/allowlist; `kid` information must not be turned into an arbitrary file path or key lookup command.
4. Do not place secrets, unnecessary personal data, or excessive permissions into the payload. When claims must remain confidential, use an appropriate encryption mechanism or omit that data from the token.
5. Issuance event logging captures sufficient information for auditing (subject, client, timestamp, outcome, correlation ID), without logging passwords, OTPs, refresh tokens, or raw JWTs.

These conditions are **pre-issuance checks**. After receiving a JWT, the resource server **must still** independently verify the signature, issuer, audience, timestamps, token type, and authorization policy at the time of use.

## 6. Sample Decision Flow

~~~mermaid
flowchart TD
    A["Receive issuance request"] --> B{"Channel, client, and flow valid?"}
    B -- "No" --> X["Reject and log securely"]
    B -- "Yes" --> C["Verify authentication evidence for flow"]
    C --> D{"Authentication meets requirements?"}
    D -- "No" --> X
    D -- "Yes" --> E["Check status and risk signals"]
    E --> F{"Additional authentication needed?"}
    F -- "Yes" --> G["Perform step-up / MFA per policy"]
    G --> H{"Passed?"}
    H -- "No" --> X
    H -- "Yes" --> I["Determine permissions, scope, audience"]
    F -- "No" --> I
    I --> J{"Permitted to issue token?"}
    J -- "No" --> X
    J -- "Yes" --> K["Build claims, lifetime, select signing key"]
    K --> L{"Token and key policies satisfied?"}
    L -- "No" --> X
    L -- "Yes" --> M["Sign JWT, log event, return token via secure channel"]
~~~

*A flowchart illustrating the decision gates; each system may distribute checks across different components.*

The pseudocode below illustrates the **principles**, independent of any specific library or platform:

~~~text
function issueJwt(request, context):
    requireAllowedSecureChannel(context)
    flow   = resolveAndValidateFlow(request)
    client = validateClientForFlow(request, flow)

    proof = verifyCredentialOrGrant(request, flow, client)
    if not proof.valid:
        return reject("authentication_failed")

    subject = resolveTrustedSubject(proof, flow)
    if not subject.eligible:
        return reject("subject_not_eligible")

    if riskPolicy.requiresStepUp(subject, request, proof):
        if not verifyRequiredStepUp(subject, request):
            return reject("additional_authentication_required")

    audience = selectAllowedAudience(client, request, flow)
    scopes = authorizeScopes(subject, client, proof.grant, audience, request)
    if not issuancePolicy.permits(subject, client, audience, scopes):
        return reject("token_not_permitted")

    claims = buildServerControlledClaims(
        issuer = configuredIssuer,
        subject = subject.stableId,
        audience = audience,
        scopes = scopes,
        issuedAt = trustedClock.now(),
        expiresAt = issuancePolicy.expirationFor(flow),
        tokenType = issuancePolicy.tokenTypeFor(flow)
    )

    signingKey = trustedKeyStore.selectActiveSigningKey()
    requireAllowedSignatureAlgorithm(signingKey)
    token = signJwt(claims, signingKey)

    auditIssuanceWithoutLoggingSecrets(subject, client, audience, flow)
    return securelyReturnToken(token)
~~~

These hypothetical functions enforce internal checks and disallow selecting algorithms/keys from untrusted request data. Error handling must limit exposure of sensitive data; detailed information may be logged in a protected monitoring system.

## 7. End-to-End Example

A user logs in to read orders via an API:

1. The client sends a login request over HTTPS. The server verifies the password; if the session falls under MFA requirements, it also verifies the second factor.
2. The system resolves `sub = user-482` from the identity store, confirming the account is active and no session has been revoked.
3. The client requests an access token for `orders-api` with scope `orders:read`. The server confirms both the client and the user are permitted access; it does not automatically assign order modification/deletion permissions.
4. The server creates the appropriate claims (e.g., `iss`, `sub`, `aud`, `iat`, `exp`, `scope`), signs with a managed key, and returns the token securely.
5. When calling `orders-api`, the API validates the token and access permissions on the order object itself. Having `orders:read` in the token does not automatically allow viewing every user's orders.

Scenarios leading to different outcomes:

| Scenario | Pre-Issuance JWT Outcome | Reason |
| --- | --- | --- |
| Wrong password | Rejected | No valid authentication evidence |
| Correct password, mandatory MFA incomplete | Full login token not issued | Authentication level not met |
| Valid login, account disabled | Rejected | Subject is ineligible |
| SSO token intended for another client | Rejected | Authentication evidence `aud` mismatch |
| Service with valid certificate and permission to read data | Service token may be issued with limited scope | Service subject is authenticated and authorized |
| Refresh token revoked or reused against policy | Rejected and handled as a security event | Renewal evidence is no longer trustworthy |
| Request asks for scope exceeding granted permissions | Reduce scope or reject per policy | Successful login does not create additional permissions |

## 8. Mistakes to Avoid

- **Issuing a JWT immediately upon finding an account** without verifying login evidence.
- **Using a client-sent username, role, or audience** as an authenticated claim.
- **Trusting the signature of an external token while ignoring issuer, audience, expiration, or token type.**
- **Treating a signed token as an encrypted secret** and stuffing sensitive information into the payload.
- **Issuing new refresh/access tokens after a session has been revoked**, or re-issuing all old permissions when policy has changed.
- **Skipping brute-force limits, MFA, or policy-driven risk controls**; or forcing every service flow to have a user OTP even when no user is involved.
- **Skipping checks at the resource server** under the assumption that all permissions were decided once at JWT issuance.

## 9. Minimum Testing Criteria

When implementing a token issuance gateway, security tests should cover at least the following groups:

- **Failed evidence:** wrong password, invalid assertion signature, invalid `aud`, expired or revoked code/refresh token → no JWT issued.
- **Failed subject/status:** locked account, client disallowed for flow, revoked session, incomplete step-up → no token issued with corresponding privileges.
- **Authorization:** requesting excessive scope/role/audience → no privilege escalation; spoofed inputs for `sub`, `iss`, or `role` do not alter trusted claims.
- **JWT policy:** issued token has correct `iss`, `sub`, `aud`, lifetime, and token type; algorithm/signing key cannot be arbitrarily chosen by the request.
- **Operations:** errors do not leak account status or secrets; logs do not contain raw tokens/credentials; appropriate rate limits are enforced and anomalous events are detected.

## 10. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security practices when constructing and validating JWTs, especially verifying algorithm, issuer, audience, and separating token types.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token structure in the OAuth 2.0 context.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): guidance on protecting OAuth 2.0 flows, authorization codes, and refresh tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): rules for ID token verification and federated authentication.

**Concluding Principle:** A JWT should only be signed and issued after the system has thoroughly verified the **subject's evidence**, **client/flow conditions**, **granted permissions**, and **token policy**. Every JWT recipient must still independently validate the token and access permissions within its own context.