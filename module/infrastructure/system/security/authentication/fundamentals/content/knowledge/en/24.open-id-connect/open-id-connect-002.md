# ID Token — Authentication Proof for OpenID Connect Clients

> **Chapter:** OpenID Connect  
> **Topic:** ID Token  
> **Scope:** Security Authentication Fundamentals — understanding the meaning of an ID token, claim structure, how an OpenID Connect client verifies login results, distinguishing an ID token from an access token, and protecting the application session after federation.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what an ID token is, which OpenID Provider (OP) issues it, for which client, and what it proves.
2. Distinguish an ID token from an OAuth access token, refresh token, and data from the UserInfo endpoint.
3. Read core claims such as `issuer`, `subject`, `audience`, `issued-at`, `expiration`, `nonce`, `auth_time`, `acr`, and `amr`.
4. Design an Authorization Code flow with PKCE and validate ID tokens according to OpenID Connect Core.
5. Identify flaws such as skipping audience checks, omitting issuer validation, nonce mismatch, algorithm confusion, key confusion, and token replay.
6. Map a federated subject to an internal account, establish a secure session, and handle logout/revocation.
7. Build a test suite proving an ID token cannot be misused as an access token or transferred to another client.

## 1. What Is an ID Token?

An **ID token (Identity Token)** is a security token issued by an **OpenID Provider (OP)** to a **Relying Party / OpenID Connect client**. It carries claims about an End-User's authentication event and the identifier of the subject that the OP authenticated. The client uses the ID token to confirm that the OP performed an authentication event within the protocol context and to know which subject signed in.

OpenID Connect (OIDC) builds on OAuth 2.0. OAuth primarily solves how a client obtains permission to access resources; OIDC adds a standardized identity/authentication layer. The ID token is the core artifact that conveys the authentication result to the client.

Example: A user selects “Sign in with corporate account” in an application. The application redirects the browser to the OP. After the user authenticates with a passkey or MFA, the OP returns an authorization response and the client exchanges the authorization code for a token response. The response contains an ID token. The client verifies the token, maps the subject to an internal account, and creates a session.

### What Questions Does an ID Token Answer?

An ID token helps the client determine:

- Which issuer issued the token?
- Which subject was authenticated within that issuer's scope?
- Which client was the token issued for?
- When was the token issued and when does it expire?
- Is the token bound to the nonce of the login transaction the client initiated?
- Was any authentication context information provided by the OP under agreement?

An ID token **does not by itself grant permissions** to the user across all application features. Nor does it prove the user is authorized to read data, transfer funds, administer a tenant, or call a specific API. Authorization remains the responsibility of the application and resource server under their own policies.

## 2. Distinguishing the ID Token from Other Token Types

OIDC/OAuth involves multiple tokens and identity artifacts. They are not interchangeable.

| Type | Issuer | Intended Consumer | Purpose |
| --- | --- | --- | --- |
| **ID token** | OpenID Provider | OIDC client | Authentication info and subject identity intended for the client |
| **Access token** | Authorization server | Resource server/API | Resource access per granted scope/authorization |
| **Refresh token** | Authorization server | OAuth client at token endpoint | Request a new access token per grant and policy |
| **UserInfo response** | OpenID Provider | OIDC client with a valid access token | Provides additional claims about the End-User |
| **Authorization code** | Authorization server | Client at token endpoint | One-time code exchanged for a token response |
| **Local session cookie** | Application/RP | Browser sending back to application | Maintains the application's own login session |

### An ID Token Is Not an Access Token

An ID token is issued for the client. An access token is issued to be accepted by a resource server. The two tokens have different audiences and semantics:

- An ID token typically has the application's client ID as its audience;
- An access token may be intended for an API/resource or governed by the authorization server's profile;
- An ID token carries authentication/subject information;
- An access token carries access permissions per grant/scope or policy;
- Resource APIs must validate access tokens according to their contract and must not accept an ID token merely because its signature is valid.

**Do not send an ID token to an API as a bearer access token.** This is a form of token substitution / cross-JWT confusion that can cause an API to accept proof issued for the wrong recipient.

### Example

An application has client ID **staff-portal**, while an API has audience **https://hr-api.example.com**.

- An ID token with audience **staff-portal** is verified by the client to complete login.
- An access token issued for **https://hr-api.example.com** is sent to the HR API with the granted scopes.
- The HR API rejects the ID token issued for `staff-portal`, even though that token has a valid signature.

## 3. Structure of an ID Token

An ID token is typically represented as a JWT. In the common case, the JWT uses JWS to protect integrity and authenticate the issuing source. Some deployments may encrypt the ID token using JWE based on client and OP configuration.

JWS compact serialization consists of three dot-separated parts:

1. **Protected header:** signing algorithm and key selection metadata such as `kid`;
2. **Payload:** the claims;
3. **Signature:** the signature over the encoded header and payload.

Illustrative payload example:

`````````json
{
  "iss": "https://login.example.com",
  "sub": "user-8f31",
  "aud": "staff-portal",
  "exp": 1795324500,
  "iat": 1795323600,
  "auth_time": 1795323500,
  "nonce": "n-9a4d2c",
  "name": "Lan Nguyen",
  "email": "lan@example.com",
  "email_verified": true
}
`````````

This is an example for learning how to read claims, not a token used in a real environment. JWT payloads are typically only Base64URL-encoded; anyone possessing the token can read the payload if the token is not encrypted. A signature protects integrity; **it does not conceal contents**.

### Header and Algorithms

The header may contain:

`````````json
{
  "alg": "RS256",
  "kid": "op-signing-key-2026-02",
  "typ": "JWT"
}
`````````

The client must:

- Accept only algorithms on the configured allowlist;
- Fetch keys from the JWKS of a trusted issuer;
- Use `kid` to select the appropriate key from the trusted key set;
- Never fetch keys from an arbitrary URL in the token header;
- Never accept `alg=none` or switch algorithms outside policy;
- Handle key rotation and JWKS caching in a controlled manner.

Do not write your own JWT signature verifier. Use a vetted OIDC/JWT library and configure an explicit profile.

## 4. Core Claims

OIDC Core defines claims with special meaning in an ID token. Some claims are required in a basic ID token; others appear depending on request parameters or OP policy.

| Claim | Meaning | How the Client Uses It |
| --- | --- | --- |
| **iss** | Issuer that issued the token | Exact match against configured issuer |
| **sub** | Subject identifier at the issuer | Used as federated identifier together with issuer |
| **aud** | Audience/recipient of the ID token | Must contain the RP's client ID |
| **exp** | Expiration time | Reject expired tokens |
| **iat** | Issued-at time | Validate reasonableness and apply freshness policy if needed |
| **nonce** | Value binding token to authentication request | If client sent nonce, must match exactly |
| **auth_time** | Time when user authenticated | Check freshness when `max_age` or equivalent policy requires it |
| **acr** | Authentication Context Class Reference | Interpret authentication level/context per agreement with OP |
| **amr** | Authentication Methods References | Interpret authentication methods per agreed semantics |
| **azp** | Authorized party | Validate per OIDC rules, especially when `aud` is multi-valued |
| **at_hash** | Hash related to access token in certain flows | Validate when required by flow/response type |
| **c_hash** | Hash related to authorization code in certain flows | Validate when required by flow/response type |
| **sid** | Session ID at OP in logout context | Supports session correlation per logout protocol |

### iss — Issuer

The issuer identifies the OP that issued the ID token. The client must match it against the issuer configured in the trust relationship / discovery metadata. Do not trust an issuer simply because the token has a valid signature under some key; the key must belong to an issuer the client explicitly trusts.

### sub — Subject

Subject is the End-User identifier within the scope of the issuer. The **(iss, sub)** pair is the critical federated identity key. The `sub` value is not necessarily a username or email; it is typically an opaque identifier and should not be used to infer identity beyond what the OP guarantees.

A user may have different `sub` values across two issuers. An issuer may also provide pairwise subjects to reduce cross-client tracking of user activity.

### aud — Audience

Audience indicates which client is authorized to receive the ID token. The client must verify that its own client ID is present in `aud`. If there are multiple audiences, OIDC rules for `azp` must be enforced and the authorized party check must not be skipped.

### exp and iat

`exp` sets the time limit for accepting the token. `iat` indicates when the token was issued and helps assess freshness. Clients should apply a small, bounded clock skew; do not extend token validity by setting overly wide clock skew tolerances.

## 5. Nonce, State, and PKCE: Three Different Mechanisms

These values often appear together in the Authorization Code Flow, but they protect different parts of the transaction.

| Mechanism | Created By | Checked Where? | Purpose |
| --- | --- | --- | --- |
| **state** | Client/RP | Client callback | Binds the authorization response to the browser transaction, mitigating login CSRF |
| **nonce** | Client/RP | `nonce` claim in ID token | Binds the ID token to the authentication request, mitigating replay/substitution |
| **PKCE code verifier** | Client | Token endpoint during code exchange | Proves the party exchanging the authorization code is the client that initiated the request |

Do not use `state` instead of `nonce`, or `nonce` instead of PKCE. A secure flow may need all three.

### Transaction Value Requirements

- Generated randomly via CSPRNG with sufficient entropy;
- Bound to the specific browser session or client transaction;
- Given an expiration and a pending/consumed state;
- Accepted only once;
- Never embed secrets or personal data directly in `state`;
- Never use `state` as an unrestricted redirect URL;
- Never log the code verifier, authorization code, or raw tokens.

### Illustration

`````````mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OIDC Client
    participant OP as OpenID Provider
    U->>C: Select login
    C->>C: Generate state, nonce, PKCE verifier/challenge
    C-->>U: Redirect to authorization endpoint
    U->>OP: Send authorization request
    OP->>U: Authenticate user
    OP-->>U: Redirect to client with code and state
    U->>C: Callback
    C->>C: Match state against transaction
    C->>OP: Exchange code + PKCE verifier
    OP-->>C: ID token and access token
    C->>C: Verify ID token, nonce, issuer, audience, expiry
    C-->>U: Create local session if valid
`````````

## 6. Authorization Code Flow and the ID Token

For web applications with a backend, the **Authorization Code Flow** is the common choice. PKCE should be used to protect the authorization code, including for clients capable of holding a secret.

### Steps

1. The client identifies the registered issuer/OP and endpoints from verified discovery metadata.
2. The client generates `state`, `nonce`, and a PKCE verifier and challenge; stores the transaction server-side or in a secure mechanism bound to the browser.
3. The client sends the authorization request with `response_type=code`, `client_id`, `redirect_uri`, `scope` including `openid`, `state`, `nonce`, and `code_challenge`.
4. The OP authenticates the user according to policy.
5. The OP returns the authorization code and `state` to the redirect URI.
6. The client verifies `state` and the transaction; rejects invalid callbacks.
7. The client exchanges the code at the configured token endpoint, sending `code_verifier` and appropriate client authentication.
8. The client receives the token response, verifies the ID token, and handles access/refresh tokens per policy.
9. The client maps `(iss, sub)` to a local account, checks account status, and creates a new session.

### Why Avoid Implicit Flow for New Applications?

The Implicit Flow historically returned tokens directly over the front channel. Tokens could end up exposed in browser contexts, history, extensions, referrers, or URL-observing components. The Authorization Code Flow avoids exposing tokens over the front channel and enables exchanging the code at the token endpoint; PKCE binds the code to the initiating client.

New flows should not be designed around ID tokens or access tokens appearing directly in URL fragments.

## 7. Layered ID Token Verification

The client must consider the user logged in only after verifying the ID token according to OIDC and application policy.

### Step 1: Identify the Right Issuer and Key

- Fetch discovery metadata from a preconfigured issuer;
- Verify the issuer in the metadata matches the expected issuer;
- Fetch the JWKS from the `jwks_uri` specified by the trusted metadata;
- Select the key by `kid` from the issuer's key set;
- If an unknown `kid` is encountered, perform a bounded JWKS refresh; never follow arbitrary `jku`/`x5u` in the token;
- Accept only configured signing algorithms.

### Step 2: Verify Signature and Payload Integrity

- Verify the JWS using the trusted key and an allowed algorithm;
- If client registration requires an encrypted ID token, decrypt JWE per configuration and continue verifying required conditions;
- Reject tampered tokens, malformed tokens, or tokens using disallowed algorithms.

### Step 3: Validate Identity and Recipient Claims

- `iss` must match the issuer exactly;
- `sub` must be present and of the expected type;
- `aud` must contain the client ID;
- If `aud` is multi-valued, check `azp` per OIDC; if `azp` is present, verify it matches the client;
- Never use an access token's `client_id` as a substitute for the ID token's `aud`.

### Step 4: Validate Time and Transaction Claims

- `exp` must still be valid;
- `iat` must be reasonable per policy;
- If `nbf` is present, handle per profile and check time;
- If the client sent `nonce`, the `nonce` in the ID token must match the transaction;
- If the request included `max_age`, verify `auth_time` meets the required freshness;
- For flows/response types involving `at_hash` or `c_hash` per profile, verify the corresponding hash claims.

### Step 5: Only Then Establish Principal and Session

- Map the subject by the `issuer + subject` pair;
- Check that the local account is active;
- Enforce tenant, account linking, and risk policies;
- Regenerate the session ID;
- Create the cookie/session according to security settings;
- Log an audit record using the transaction ID and subject reference, without logging raw tokens.

### Verification Pseudocode

`````````
validateIdToken(idToken, transaction, clientConfig):
    jwt = parseUsingOidcLibrary(idToken)
    require(jwt.algorithm in clientConfig.allowedSigningAlgorithms)
    verifySignatureWithConfiguredIssuerJwks(jwt)

    claims = jwt.claims
    require(claims.iss == transaction.expectedIssuer)
    require(claims.sub is present and validType)
    require(clientConfig.clientId in normalizeAudience(claims.aud))
    require(authorizedPartyIsValidWhenApplicable(claims, clientConfig.clientId))
    require(nowWithAllowedClockSkew < claims.exp)
    require(issuedAtIsAcceptable(claims.iat, clientConfig.policy))
    require(notBeforeIsValidIfPresent(claims.nbf))
    require(nonceMatchesIfSent(claims.nonce, transaction.nonce))
    require(authTimeSatisfiesMaxAgeIfRequested(claims.auth_time, transaction.maxAge))
    verifyHashClaimsRequiredByTheSelectedFlow(claims, transaction)

    return VERIFIED_IDENTITY(claims.iss, claims.sub)
`````````

This pseudocode illustrates security requirements, not a complete implementation. The OIDC library must properly handle flow-specific profiles and rules; applications should not write custom cryptography logic or JWT parsers.

## 8. JWKS and Signing Key Lifecycle

OPs typically publish public keys in a **JSON Web Key Set (JWKS)**. Clients use the JWKS to verify ID token signatures.

### What Is `kid` Used For?

The `kid` header helps the client select the corresponding key in the JWKS. `kid` is neither proof that a key is trustworthy nor a URL. The client must select from the key set fetched from a verified issuer.

### Handling Key Rotation

1. The OP publishes the new key in the JWKS before or during the transition period.
2. The client refreshes the JWKS when needed, with a cache TTL and retry limits.
3. The OP begins signing tokens with the new key.
4. The client verifies with the new key after updating the JWKS.
5. The OP keeps the old key long enough for still-valid tokens, unless the key was compromised.
6. When an old key is compromised, emergency response and assessment of issued tokens/sessions are required.

Clients should neither fetch the JWKS on every request nor cache it indefinitely. A policy for refresh, timeouts, stale-key behavior, and alerts on abnormal issuer key changes is required.

### When the JWKS Cannot Be Fetched

If the client lacks a suitable trusted key to verify a new token, it must not accept the token simply because the JWKS endpoint is temporarily failing. Cached keys may be used within policy bounds if the `kid` and issuer are already trusted; when verification evidence is insufficient, do not create a session.

## 9. Subject, Pairwise Identifiers, and Privacy

The `sub` claim is the subject identifier scoped to the issuer. Do not assume it is an email address or a global ID.

### Public and Pairwise Subjects

- **Public subject:** the same identifier may be used across multiple clients of an OP, depending on configuration.
- **Pairwise subject:** the OP generates different identifiers per sector/client group to reduce the ability of RPs to correlate user activity across clients.

With pairwise subjects, the same person can have different `sub` values at two clients. This is an intentional privacy feature, not a synchronization bug.

### Linking to Internal Accounts

The RP should use the `issuer + sub` pair as the federated linking key. Email, display name, or phone number are contact attributes; they can change, collide, or be reassigned.

Linking process:

1. The user signs in to an existing local account using a trusted method;
2. The user explicitly initiates adding an OIDC provider;
3. The RP creates a separate link transaction with `state`/`nonce`;
4. The RP verifies the ID token for the right client/issuer;
5. The RP checks that `issuer + sub` is not already linked to another account;
6. The RP records the link and writes an audit log;
7. The RP notifies the user of the change over an existing channel.

Do not automatically merge accounts simply because emails match or `email_verified=true`. If there is a conflict, require a workflow that verifies ownership of both accounts.

## 10. User Profile Claims and the UserInfo Endpoint

An ID token may carry claims such as `name`, `preferred_username`, `email`, `email_verified`, `locale`, or `picture` if provided by the OP based on scope and policy. Clients should request only the data they need.

The **UserInfo endpoint** is an access-token-protected endpoint returning additional claims about the End-User. If the client uses the UserInfo response to enrich a profile, it must verify that the `sub` claim in the response matches the verified `sub` from the ID token.

### Safety Rules

- Call only the UserInfo endpoint specified in the issuer's discovery metadata;
- Send the access token over HTTPS using a supported mechanism;
- Never send the ID token in place of the access token;
- Verify that `sub` in the UserInfo response matches the ID token;
- Never use profile claims for authorization without an explicit policy;
- Request scopes like `profile`/`email` only when genuinely needed;
- Protect personal data and comply with retention/consent policies.

### Email Is Not an Identity Key

Even when `email_verified=true`, the RP should still link accounts by `issuer + sub`. A verified email is a signal about email status according to the OP; it does not guarantee the email will never change, be reassigned, or collide in another system.

## 11. ACR, AMR, and Authentication Time

An ID token can carry information about the authentication context:

- **acr:** authentication class/context according to a profile published by the OP;
- **amr:** methods used for authentication;
- **auth_time:** time at which the End-User was authenticated.

An RP can request `max_age` to require sufficiently fresh authentication or use `acr_values` to request an authentication context as agreed with the OP. The OP may or may not fulfill the request; the RP must handle unmet requirements per policy.

### Do Not Infer Assurance from Claim Strings Alone

An `amr` value containing “mfa” does not by itself prove phishing-resistant MFA or a specific assurance level. An `acr` value is meaningful only when the RP and OP agree on its semantics, verification criteria, and policy change handling.

For example, an application requires reauthentication using a phishing-resistant method before changing payroll deposit information. The application must know which `acr`/`amr` values the OP emits to represent that outcome, whether `auth_time` is fresh enough, and what guarantees prevent misinterpretation of the claim.

## 12. Application Session After Receiving an ID Token

The ID token normally serves to complete login; the application should create a separate **local session**. Do not use the ID token as a session cookie or send the ID token on every application request.

### Web Applications

- Generate a fresh random session ID after successful authentication;
- Cookies require `Secure` and `HttpOnly`; choose `SameSite` appropriate to the callback and architecture;
- Set narrow `Domain`/`Path`;
- Enforce idle timeout and absolute timeout;
- Revoke sessions on logout, account disablement, identity unlinking, or detected compromise;
- Defend against CSRF and XSS according to the threat model;
- Never store ID tokens/access tokens in URLs, logs, or analytics;
- If the browser needs an access token, use an appropriate client architecture and store it per platform security guidance.

### Native/Mobile Clients

Native apps should use an external user-agent/browser following platform OIDC/OAuth best practices, PKCE, and controlled redirect URIs. Do not embed a client secret in a public application as if it were a trusted confidential secret.

Tokens should be protected in OS secure storage when persistence is needed. Avoid writing tokens into crash reports, clipboards, notifications, or debug logs.

## 13. Logout and Session Lifecycle Relative to the OP

Logout can happen in multiple places:

- **Local logout:** the application ends its own session;
- **RP-initiated logout:** the application asks the OP to end the OP session per protocol;
- **Front-channel/back-channel logout:** the OP notifies RPs of a logout event per supported configuration.

Do not assume local logout automatically logs the user out of the OP. The user may still have an active SSO session at the OP, allowing subsequent logins to complete without re-entering credentials.

### Logout Token and Session Reference

When supporting OIDC logout protocols, the RP must verify the logout token per profile: signature, issuer, audience, timestamps, event claim, and appropriate session/user reference. If the token contains `sid` or `sub`, the RP must map accurately to the session to terminate; do not delete all sessions for the user if policy targets a single session.

### Revocation Is More Than Deleting Cookies

When an account is disabled or federation trust is revoked, the application must invalidate sessions/tokens within the required SLA. Deleting a cookie in the browser does not invalidate a server-side session if the server still treats that session ID as active.

## 14. Threat Model and ID Token Verification Flaws

| Risk | Cause | Control |
| --- | --- | --- |
| **Issuer confusion** | Accepting tokens from an unconfigured issuer | Exact issuer match and issuer-bound keys |
| **Audience confusion** | Accepting a token intended for another client | Verify `aud` contains exact client ID |
| **ID/access token confusion** | API or client misuses token type | Separate token profiles, audiences, and verifiers |
| **Nonce replay** | Skipping nonce check or reusing transactions | Random, transaction-bound, single-use nonce |
| **Login CSRF** | Callback not bound to browser transaction | Random `state`, session binding check |
| **Code interception** | Authorization code intercepted or stolen | PKCE and exact redirect URI |
| **Algorithm confusion** | Client accepts unintended `alg` | Algorithm allowlist, vetted library |
| **Key confusion** | Fetching keys from arbitrary URL or wrong issuer | JWKS only from trusted issuer |
| **Stale/revoked account** | Valid ID token but local account disabled | Check account state before session and at API |
| **Email account linking** | Merging accounts by email | Use `issuer + sub`, verified linking flow |
| **Claim over-trust** | Treating group/email/`acr`/`amr` as absolute rights or assurance | Attribute mapping and semantics agreement |
| **Token leakage** | ID/access token exposed in logs/browser storage | Redaction, secure storage, restricted telemetry |
| **Session fixation** | Reusing session ID before and after login | Regenerate session ID |
| **JWKS outage** | Bypassing verification when keys cannot be fetched | Policy-bounded cache; never accept unverified tokens |

### Fail Closed

If signature, issuer, audience, expiration, or nonce cannot be verified, the client must not create a session. User-facing messages should be clear enough to support troubleshooting without exposing internal details or aiding account enumeration.

## 15. Design Scenario: Employee Portal Signing In with OIDC

An enterprise has an employee portal and an HR API. The OP authenticates employees using passkey/MFA. The employee portal is an OIDC client with client ID `staff-portal`. The HR API accepts its own access tokens.

### Flawed Initial Design

1. The frontend receives the ID token and sends it in the `Authorization` header to the HR API.
2. The HR API checks only the signature and `exp`, skipping audience validation.
3. The frontend decodes the payload and uses `email` as the lookup key for the local account.
4. The client omits `nonce`; the callback only checks that `code` is present.
5. The application stores the ID token in `localStorage` and prints tokens to debug logs.
6. The pre-login session ID is kept unchanged after login.

### Redesigned Architecture

1. The backend client initiates Authorization Code Flow with `state`, `nonce`, and PKCE.
2. The callback validates `state` and exchanges the code at the configured token endpoint.
3. The client verifies the ID token: signature, `iss`, `aud`, `exp`, `iat`, `nonce`, and required claims.
4. Identity is mapped via `(iss, sub)`; email is used only for display/contact per policy.
5. The client creates a fresh local session with `Secure`/`HttpOnly`/`SameSite` cookies and appropriate timeouts.
6. When calling the HR API, the client sends an access token whose audience is the HR API; the API validates signature/issuer/audience/scope and tenant.
7. Tokens are redacted from logs, tracing, and browser telemetry.
8. When an account is disabled, sessions and API access are revoked within SLA.

### Expected Outcomes

- The ID token is consumed only by `staff-portal`;
- The HR API rejects ID tokens and accepts only access tokens with the right audience;
- Callbacks with invalid `state`/`nonce` create no session;
- Subjects from different issuers are never merged simply due to matching emails;
- Expired tokens or disabled accounts are rejected;
- The session ID is rotated after login and can be revoked;
- No raw tokens appear in logs.

## 16. Acceptance Test Suite

| Case | Input / Test Method | Expected Result |
| --- | --- | --- |
| **Valid ID token** | Token with valid issuer, signature, audience, nonce, and time | Client verifies and proceeds with login |
| **Wrong issuer** | Token from another OP | Reject |
| **Invalid signature** | Modified payload or untrusted key | Reject |
| **Disallowed algorithm** | Token using non-allowlisted `alg` or `alg=none` | Reject |
| **Nonexistent `kid`** | Token references a key absent from trusted JWKS | Bounded refresh, then reject |
| **Wrong audience** | Token intended for another client | Reject |
| **Missing audience** | Token without `aud` | Reject |
| **Multiple audiences** | Multi-valued `aud` with missing/wrong `azp` per profile | Reject per OIDC rules |
| **Expired token** | `exp` in the past | Reject |
| **Not-yet-valid token** | `nbf` in the future if profile uses it | Reject |
| **Wrong nonce** | `nonce` claim differs from transaction | Reject |
| **Nonce replay** | Resubmitting an ID token/consumed transaction | Reject |
| **Wrong state** | Callback not bound to browser transaction | Reject |
| **Wrong PKCE** | Code verifier does not match challenge | Token endpoint rejects code exchange |
| **Stale `auth_time`** | `max_age` requires fresher auth than `auth_time` | Require reauthentication or reject |
| **ID token sent to API** | Send ID token to HR API | API rejects due to token type/audience |
| **Access token sent as ID token** | Feed access token into client ID token validation | Client rejects |
| **UserInfo `sub` mismatch** | UserInfo `sub` differs from ID token `sub` | Do not attach profile to session |
| **Email collision** | Two issuers emit same email with different `sub` | Do not auto-merge accounts |
| **Disabled account** | Valid ID token but local account disabled | Do not create session |
| **JWKS rotation** | OP publishes new key alongside old key during overlap | Client refreshes and verifies per policy |
| **JWKS outage** | No suitable trusted key available | Do not bypass verification |
| **Token logging** | Inspect application/APM logs | ID token, access token, and refresh token do not appear |
| **Session fixation** | Keep pre-login session ID | Session ID is regenerated after authentication |
| **Logout** | Receive valid logout event/token | Only in-scope session(s) are terminated |

Tests must run across the client callback, session layer, and resource API. Verifying only that the token endpoint returns HTTP 200 does not prove the client validates ID tokens properly.

## 17. Auditing and Monitoring the OIDC Client

The client should record events sufficient for traceability without storing bearer credentials.

| Event | Suggested Fields |
| --- | --- |
| `oidc.login.started` | Transaction ID, issuer ID, client ID, redirect URI reference |
| `oidc.callback.received` | Transaction ID, state result, response issuer context |
| `oidc.token.validation.failed` | Reason code: signature, issuer, audience, nonce, time, type |
| `oidc.login.succeeded` | Issuer, subject reference, client ID, `auth_time`/assurance context if needed |
| `oidc.userinfo.sub_mismatch` | Issuer ID, subject references, request ID |
| `oidc.jwks.refreshed` | Issuer ID, key IDs/fingerprint, refresh result |
| `oidc.session.created/revoked` | Local session reference, subject reference, reason |
| `oidc.logout.received` | Issuer, `sid`/subject reference, validation result |

Do not log ID tokens, access tokens, refresh tokens, authorization codes, PKCE verifiers, cookies, or client secrets. Claims like `sub`/`email` may be personal data; use references or pseudonymized values per policy.

### Operational Metrics

- **ID token validation failure rate:** number of rejected tokens by reason code;
- **Issuer/audience mismatch count:** detects tokens sent to the wrong client or misconfigured OPs;
- **Nonce/state mismatch count:** tracks login CSRF, replay, or transaction errors;
- **JWKS refresh failure and unknown `kid` rate:** detects rotation/outages or abnormal issuers;
- **UserInfo subject mismatch count:** detects profile-binding errors;
- **Post-disable session acceptance:** requests accepted after local account disablement took effect;
- **Session revocation latency:** time from revocation decision until session rejection.

High validation failure rates may indicate an OP outage, clock drift, client misconfiguration, or an attack. Classify reason codes and correlate with configuration changes before drawing conclusions.

## 18. ID Token Implementation Checklist

- **Purpose:** Does the client treat the ID token as authentication proof for the OIDC client rather than an access token?
- **Issuer:** Is `iss` matched exactly against the configured issuer?
- **Signature:** Is the signature verified using a trusted JWKS key and an allowlisted algorithm?
- **Audience:** Does `aud` contain the client ID; is `azp` checked when required per OIDC?
- **Subject:** Is `sub` present, stored within the issuer namespace, and never replaced by email?
- **Time:** Are `exp`, `iat`, `nbf` (if present), `auth_time`/`max_age`, and clock skew validated?
- **Nonce/state:** Are `nonce` and `state` transaction-bound, random, expiring, and single-use?
- **PKCE:** Does Authorization Code Flow enforce PKCE and exact redirect URI matching?
- **Token type:** Do ID tokens, access tokens, refresh tokens, and UserInfo responses have separate verifiers/destinations?
- **JWKS:** Does `kid` select keys only from the trusted JWKS; do refreshes and rotations follow policy?
- **Claims:** Are `acr`/`amr`/`email`/`group` interpreted according to agreed semantics?
- **Identity mapping:** Is `issuer + sub` used; does account linking require step-up and auditing?
- **Session:** Is there a fresh local session with cookie flags, timeouts, logout, and complete revocation?
- **Privacy:** Are tokens and sensitive claims excluded from logs; are only necessary scopes requested?
- **Testing:** Have invalid issuer/audience/nonce/signature, ID/access token confusion, JWKS outage, account disablement, and session fixation been tested?

### Self-Check Questions

1. What does an ID token prove and to which recipient is it issued?
2. Why should an API resource server not accept an ID token?
3. What questions do `iss`, `sub`, and `aud` each answer?
4. Which parts of the Authorization Code Flow do `state`, `nonce`, and PKCE protect?
5. When `aud` contains multiple values, what must the client check regarding `azp`?
6. Why is the `issuer + sub` pair more reliable than email for account linking?
7. Which claim in the UserInfo response must be cross-checked against the ID token?
8. Why is a valid ID token still insufficient to grant administrative privileges or access across all tenants?

## Conclusion

**An ID token is authentication evidence issued by an OpenID Provider to the right OIDC client, carrying issuer, subject, audience, and timestamp/context information about the authentication event.** The client must verify the signature using keys from a trusted issuer, validate `iss`, `aud`, `exp`, transaction binding, and `nonce`, and apply OIDC rules to relevant claims. An ID token is not an access token and must not be used in place of an API credential. After verification, the application links the identity via `issuer + subject`, checks the local account and policies, and establishes a protected local session. OIDC security depends on token validation, transaction binding, key lifecycle, identity mapping, and session management alike; skipping any one layer undermines the meaning of the authentication proof.
