# What Is OpenID Connect? — An Identity Layer on Top of OAuth 2.0

> **Chapter:** OpenID Connect  
> **Topic:** What Is OpenID Connect  
> **Scope:** Lesson in the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, covering identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson introduces OpenID Connect (OIDC), protocol roles and flows, ID Tokens, claims, token verification, session management, and trust boundaries when integrating federated login.

## 1. What Is OpenID Connect?

**OpenID Connect (OIDC)** is an identity layer built on top of OAuth 2.0. OIDC allows an application to learn the result of a user's authentication from an identity provider (OpenID Provider, OP) in a structured protocol, while also receiving claims about the subject and login context according to the requested scope.

For example, Mai visits a learning platform and chooses “Sign in with university account”. The learning platform redirects the browser to the university's OpenID Provider. The user authenticates using a passkey or another method supported by the university. Next, the OP returns an authorization code to the registered callback. The learning platform exchanges the code at the token endpoint, verifies the ID Token, maps the identity to an internal account, and then creates a local session.

OIDC answers the question **“Which subject has been authenticated at which issuer?”**. OAuth 2.0 primarily answers the question **“Which resources is the client authorized to access, and under what scope?”**. OIDC uses OAuth 2.0 mechanisms to execute the flow, while adding identity formats and authentication validation rules, the most important of which is the ID Token.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish OIDC from OAuth 2.0 and understand the roles of ID Tokens and Access Tokens.
2. Identify the OP, RP, client, user agent, authorization endpoint, token endpoint, and UserInfo endpoint.
3. Describe the Authorization Code Flow with PKCE and callback verification steps.
4. Validate an ID Token: signature, issuer, audience, expiration, nonce, and related claims.
5. Understand Discovery, JWKS, signing key rotation, and allowed algorithms.
6. Distinguish scopes, claims, UserInfo, and profile data.
7. Map an external identity to an internal account using issuer + subject.
8. Evaluate authentication context, MFA, `auth_time`, sessions, and logout.
9. Recognize token substitution, code interception, login CSRF, open redirect, issuer mix-up, and common implementation flaws.

## 2. How Does OIDC Differ from OAuth 2.0?

OAuth 2.0 is an authorization framework. It allows a client to obtain an access token to call a resource server according to the granted scope and audience. OAuth 2.0 itself does not define a standardized way for a client to verify the end user's identity.

OIDC adds authentication components, including:
- The `openid` scope to request an OIDC authentication request.
- An **ID Token** containing claims about the authentication event and the subject.
- Verification rules for issuer, audience, signature, timestamps, and nonce.
- A UserInfo endpoint to retrieve additional profile claims when authorized.
- Discovery metadata and OpenID Provider configuration rules.
- Parameters and claims for requesting fresh authentication or an authentication context.

| Aspect | OAuth 2.0 | OpenID Connect |
| --- | --- | --- |
| Primary goal | Resource access authorization | Identity authentication and optional OAuth authorization for API calls |
| Core token | Access Token | ID Token; often accompanied by an Access Token |
| User subject | No universal identity standard from OAuth alone | ID Token contains `sub` scoped to `iss` |
| Scope | Expresses access permissions as defined by the authorization server | Includes the `openid` scope and optionally profile/email scopes |
| UserInfo | Not a mandatory OAuth core endpoint | Standard OIDC endpoint depending on granted claims |
| Login verification | Should not be inferred from an access token alone | Follows OIDC rules for the ID Token and authentication response |

**Do not use an arbitrary Access Token as proof of login.** An Access Token may be an opaque token, or a JWT intended for an API. The resource server validates the token against its audience and scope; the client uses the ID Token according to OIDC to confirm the authentication result for that client itself.

## 3. Roles in OIDC

| Component | OIDC/OAuth Name | Role |
| --- | --- | --- |
| User | End-User | The person performing the login. |
| OpenID Provider | OP / Authorization Server | Authenticates the user and issues ID Tokens and tokens according to the flow. |
| Relying Party | RP / OAuth Client | The application requesting authentication and consuming the OIDC result. |
| User Agent | Browser or native user agent | Handles redirects between the RP and OP; not a source for self-validating tokens. |
| Resource Server | API | Receives the Access Token and validates API permissions/audience. |
| Discovery document | Provider metadata | Publishes issuer, endpoints, JWKS URI, and capabilities. |
| JWKS endpoint | JSON Web Key Set | Provides public keys for the RP to verify token signatures. |

~~~mermaid
flowchart LR
    U["End-User"] --> B["Browser / User Agent"]
    B -->|"Authorization request"| OP["OpenID Provider"]
    OP -->|"Authentication"| U
    OP -->|"Code / ID Token"| B
    B -->|"Callback"| RP["Relying Party"]
    RP -->|"Token request"| OP
    OP -->|"ID Token + Access Token"| RP
    RP -->|"Access Token"| API["Resource Server"]
    RP --> S["Local session"]
~~~

The OP is responsible for authentication according to its own policy. The RP is responsible for verifying the result, mapping the subject, deciding whether to create a session, and enforcing application authorization. The Resource Server validates the Access Token intended for the API; it should not trust that a client has verified an ID Token as a substitute for validating the API token.

## 4. ID Token, Access Token, and Refresh Token

The three token types serve different purposes.

### ID Token

An ID Token is structured evidence of an OIDC authentication event, issued to the client/RP. An ID Token is typically a digitally signed JWT containing claims such as:

- `iss`: the issuer that issued the token.
- `sub`: the subject identifier scoped to the issuer.
- `aud`: the audience, which must include the RP's client ID.
- `exp`: the expiration time.
- `iat`: the issued-at time.
- `auth_time`: the time when the user was authenticated, if requested/issued.
- `nonce`: the value binding the token to the authentication request, if the RP sent a nonce.
- `acr`, `amr`: authentication context/methods if provided by the OP under contract.

The ID Token is intended for the RP specified in the audience. Do not send an ID Token to an API as an Access Token unless a separate protocol explicitly defines doing so.

### Access Token

An Access Token is a credential used to call a resource server. It can be a JWT or an opaque string. Audience, scope, and issuance policy determine which API is permitted to accept the token. Clients should not arbitrarily interpret every Access Token as a profile or identity assertion.

### Refresh Token

A Refresh Token is used at the token endpoint to request new tokens according to policy. It is often more sensitive than an Access Token due to its lifetime and ability to obtain subsequent tokens. It requires secure storage, rotation or sender constraints when supported, reuse detection, and token family revocation according to policy.

| Token | Primary Consumer | Purpose |
| --- | --- | --- |
| ID Token | RP/client | Confirm the subject and authentication result |
| Access Token | Resource Server | Access APIs according to audience/scope |
| Refresh Token | Token Endpoint | Request new tokens when eligible |

## 5. Scopes and Claims in OIDC

An OIDC authentication request requires the `openid` scope. Other standard scopes can request groups of profile claims:

| Scope | Commonly Associated Claims |
| --- | --- |
| `openid` | Required to request OIDC authentication |
| `profile` | `name`, `given_name`, `family_name`, `picture`, `locale`, `zoneinfo`, and other profile claims |
| `email` | `email`, `email_verified` |
| `address` | `address` |
| `phone` | `phone_number`, `phone_number_verified` |
| `offline_access` | Can request a Refresh Token subject to OP conditions and policy |

Scopes indicate what permissions/claims the client is requesting; the OP may grant only a subset based on consent, policy, or available data. Do not assume that requesting `email` guarantees receiving an email, or that `email_verified=true` means the RP can automatically grant membership.

### What Is a Claim?

A claim is an attribute about a subject or an authentication event. For example:
- `sub` is the subject identifier.
- `email` is the email address.
- `email_verified` is the email verification status according to the OP's semantics.
- `name` is the display name.
- `auth_time` is the authentication timestamp.
- `acr` and `amr` describe the authentication context/method as defined or agreed upon by the OP.

The RP should request and store the minimum claims necessary. Profile claims may constitute personal data; access control, retention, and purpose of use must be governed.

## 6. Discovery and OpenID Provider Configuration

OIDC Discovery allows an RP to locate an OP's metadata from a known issuer. Metadata typically publishes:
- `issuer`;
- `authorization_endpoint`;
- `token_endpoint`;
- `userinfo_endpoint`;
- `jwks_uri`;
- supported response types, subject types, signing algorithms, scopes, and other capabilities.

Abbreviated metadata example:

~~~json
{
  "issuer": "https://id.example.edu",
  "authorization_endpoint": "https://id.example.edu/authorize",
  "token_endpoint": "https://id.example.edu/token",
  "userinfo_endpoint": "https://id.example.edu/userinfo",
  "jwks_uri": "https://id.example.edu/.well-known/jwks.json",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public", "pairwise"],
  "id_token_signing_alg_values_supported": ["RS256", "ES256"]
}
~~~

This is illustrative data. The RP must fetch metadata from a configured issuer and verify that the `issuer` field in the document matches the expected issuer exactly. Do not accept an arbitrary issuer URL from a query string or user input and automatically fetch metadata; doing so can introduce SSRF, issuer mix-up, or trust in a rogue OP.

### Trust Configuration

An RP configuration typically requires:
- exact issuer;
- client ID;
- client authentication method and secret/private key if it is a confidential client;
- registered redirect URI;
- allowlist of permitted signing algorithms;
- endpoints and JWKS cache policy;
- minimal scopes/claims;
- policies for `auth_time`, `acr`/`amr`, sessions, and logout.

The client secret or private key must reside in a secret manager or protected secret store, never in source code, browser bundles, or logs.

## 7. JWKS and Signing Key Verification

The OP typically publishes public signing keys at `jwks_uri`. The RP uses these keys to verify ID Token signatures. A JWKS may contain multiple keys during key rotation periods.

Common fields:
- `kid`: key ID used to select the corresponding key.
- `kty`: key type.
- `use`: intended use, if present.
- `alg`: algorithm, if present.
- `n`, `e` for RSA or public key parameters appropriate for the key type.

The RP needs to:
1. Fetch JWKS only from the URI in the metadata of a trusted issuer.
2. Select the key matching `kid` and the configured algorithm.
3. Verify the signature using a trusted JWT/OIDC library.
4. Reject algorithms outside the allowlist or token-selected algorithms that violate policy.
5. Cache the JWKS with an expiration policy; perform bounded refreshes when encountering an unknown `kid`.
6. Support controlled rotation and maintain a key compromise response procedure.

If a `kid` is not found, the RP may refresh the JWKS according to policy and retry once in a bounded manner. Do not fetch arbitrary key URLs from the JWT header. When the OP rotates keys, the old key may need to be retained for an overlap period to verify already-issued tokens that have not yet expired. When a key is compromised, an emergency procedure is required to revoke trust in the key and handle affected sessions/tokens.

## 8. Authorization Code Flow with PKCE

The **Authorization Code Flow** is the standard flow for modern web applications and native apps. The browser receives a short-lived authorization code; the RP exchanges the code at the token endpoint over a back channel. PKCE binds the code to the client that initiated the transaction, reducing the risk of code interception.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider
    U->>B: Select login
    B->>RP: Start login
    RP->>RP: Generate state, nonce, code_verifier
    RP-->>B: Redirect + code_challenge
    B->>OP: Authorization request (scope=openid)
    OP->>U: Authentication / MFA
    U->>OP: Complete authentication
    OP-->>B: Redirect callback + code + state
    B->>RP: Callback
    RP->>RP: Verify state and pending transaction
    RP->>OP: Token request + code_verifier
    OP-->>RP: ID Token + Access Token
    RP->>RP: Verify ID Token, map identity
    RP->>RP: Create local session
~~~

### Implementation Steps

1. The RP generates a random `state`, a random `nonce`, and a PKCE `code_verifier`.
2. The RP stores them in a short-lived pending transaction bound to the initiating browser/session.
3. The RP computes the `code_challenge` using PKCE `S256` and redirects the browser to the authorization endpoint.
4. The authorization request includes `client_id`, exact `redirect_uri`, `response_type=code`, `scope` including `openid`, `state`, `nonce`, `code_challenge`, and `code_challenge_method=S256`.
5. The OP authenticates the user and may require MFA/step-up.
6. The OP redirects the browser back to the redirect URI with the authorization code and state.
7. The RP verifies `state`, the browser transaction, expiry, and unused status.
8. The RP sends `code`, `redirect_uri`, and `code_verifier` to the token endpoint; a confidential client also authenticates itself according to its configuration.
9. The RP verifies the ID Token and OIDC conditions.
10. The RP maps the subject to an internal account and creates a fresh local session.

### PKCE Does Not Replace Other Checks

PKCE mitigates the risk of an authorization code being stolen and exchanged by a party lacking the code verifier. It does not replace:
- `state` and browser transaction verification;
- `nonce` verification in the ID Token;
- exact redirect URI matching;
- client authentication for confidential clients;
- verification of the ID Token's signature, issuer, audience, and timestamps.

Use the Authorization Code Flow with PKCE `S256` for public clients; confidential clients should also use PKCE when aligned with configuration and current security recommendations. Do not use the implicit flow for new modern applications unless there is a clearly evaluated compatibility reason.

## 9. State, Nonce, and PKCE Protect Against Different Risks

These three values are often lumped together, but they have distinct roles:

| Value | Created By | Checked Where? | Purpose |
| --- | --- | --- | --- |
| `state` | RP | Callback | Binds the response to the browser transaction, defending against login CSRF/mis-correlation. |
| `nonce` | RP | ID Token | Binds the ID Token to the authentication request, mitigating token replay/substitution. |
| `code_verifier` | RP | Token endpoint via PKCE | Proves the party exchanging the code possesses the verifier bound to the authorization request. |
| `code_challenge` | RP | Authorization endpoint | Commits to the verifier before the code is issued. |

Values must be sufficiently random, bound to the exact transaction, and expire. Do not reuse a fixed `state`/`nonce` across all users. The callback must consume the pending transaction atomically or in a controlled manner so the same response cannot be replayed.

### Redirect URI and Open Redirect

The redirect URI must match the URI registered at the OP exactly according to protocol rules. Do not use broad wildcards, prefix matching, or client-supplied `next` parameters without an allowlist. An open redirect can cause the authorization code or response to be forwarded to an attacker's domain.

## 10. Verifying the ID Token: Not Just Decoding the JWT

An ID Token is signed data; decoding the payload only reads its contents and does not prove the token is valid. The RP must verify the signature and all required claims according to OIDC.

| Check | Requirement |
| --- | --- |
| Signature | Verify the signature using a public key belonging to the trusted issuer. |
| Algorithm | Must be on the allowlist; do not trust arbitrary algorithm selection from the token. |
| `iss` | Matches the configured issuer exactly. |
| `aud` | Contains the RP's client ID in the audience. |
| `azp` | If present, must match the client; when `aud` has multiple values, check the authorized party per OIDC rules. |
| `exp` | Token is not expired, with a bounded clock-skew policy. |
| `iat` | Issued-at timestamp is reasonable according to policy. |
| `sub` | Present and used as the subject scoped to the issuer. |
| `nonce` | If the RP sent a nonce, the claim must match the pending transaction. |
| `auth_time` | Checked when the RP requests fresh authentication or policy requires freshness. |

Depending on the flow and issued claims, the RP may also need to validate values such as `at_hash` or `c_hash` per the corresponding OIDC rules. Do not skip a check simply because the library parsed the JWT successfully; use an OIDC library with a complete validation pipeline.

### Issuer and Audience Are Critical Boundaries

A JWT with a valid signature may still not be intended for the current RP. For example, an ID Token issued for client B must not be accepted at client A just because both use the same OP. An audience mismatch must result in rejection.

Do not arbitrarily normalize the issuer by stripping paths, changing the scheme, or performing substring comparisons. Compare according to exact protocol rules and the configured issuer.

## 11. The UserInfo Endpoint

The UserInfo endpoint provides claims about the End-User when the RP calls it with a valid Access Token. This is an OP protected resource endpoint.

Example request:

~~~http
GET /userinfo HTTP/1.1
Host: id.example.edu
Authorization: Bearer <access-token>
~~~

Illustrative response:

~~~json
{
  "sub": "student-00982",
  "name": "Mai Nguyen",
  "email": "mai@example.edu",
  "email_verified": true
}
~~~

The RP needs to:
- send the Access Token over a protected channel;
- validate the response according to protocol and configuration;
- compare `sub` in UserInfo against `sub` in the ID Token;
- use only the necessary claims;
- not treat `email_verified` as proof of membership or access rights.

If UserInfo returns a different subject than the ID Token, the RP must reject the result and investigate. Do not merge a UserInfo profile with another account solely based on email.

## 12. Subject and Internal Account Mapping

OIDC identifies a subject by the pair **issuer + subject**:

~~~text
(iss, sub)
  = federated identity within the scope of the OP
~~~

`sub` is meaningful only within the scope of an issuer. Two different OPs can issue the same `sub` string for two different people. One person can also have different `sub` values across different OPs. Subject types can be `public` or `pairwise`; pairwise subjects help limit cross-client correlation of user activity.

An illustrative mapping table:

~~~sql
CREATE TABLE federated_identities (
    id UUID PRIMARY KEY,
    issuer TEXT NOT NULL,
    subject TEXT NOT NULL,
    account_id UUID NOT NULL,
    linked_at TIMESTAMPTZ NOT NULL,
    UNIQUE (issuer, subject)
);
~~~

Do not use email as the sole key for federated identity. Email addresses can change, be reassigned, be unverified, or collide across multiple issuers.

### Account Linking

When linking a new OP to an existing account:
1. Require the user to have an active internal account session at an appropriate assurance level.
2. Optionally require step-up authentication with an existing authenticator.
3. Initiate a new OIDC transaction with its own `state`/`nonce`/PKCE.
4. Verify the ID Token and extract the issuer + subject pair.
5. Verify that the identity is not already bound to another account.
6. Apply confirmation policies on both the existing account and the new identity when required.
7. Write an audit record and notify the user of the change via a trusted channel.

Do not automatically merge two accounts simply because their emails match.

## 13. Authentication Freshness and Assurance

OIDC can convey authentication context, but the RP must understand the semantics published or agreed upon by the OP.

- `auth_time`: time when the user was authenticated; not the time the token was issued.
- `acr`: Authentication Context Class Reference, authentication class/context as defined by the OP.
- `amr`: Authentication Methods References, authentication methods according to the OP's vocabulary/semantics.
- `max_age`: parameter the RP can use to request authentication freshness.
- `prompt`: parameter controlling authentication/consent behavior in OIDC, such as requiring interaction or account selection where supported.
- `acr_values`: can request a specific authentication context if supported by the OP.

Do not assume an `amr` containing the string “mfa” implies strong or phishing-resistant MFA. Password + SMS and passkey/WebAuthn have different properties. The RP needs a clear contract with the OP regarding the meaning of `acr`/`amr`, how UV is verified, authenticators, and recovery.

For example, an administrative API requires authentication within the last 5 minutes. The RP checks `auth_time` of the verified ID Token. If it is too old, the RP requires reauthentication or step-up. Redirecting the browser through the OP and receiving a new token does not by itself prove the user freshly re-authenticated if the OP reused an existing session without satisfying `max_age`/policy.

## 14. Creating a Local Session After OIDC

Once the ID Token is valid and the identity is mapped, the RP typically creates its own local session. Do not use the ID Token as a session cookie or treat the Access Token as a local session ID.

The local session should:
- bind to the internal account ID;
- store the verified issuer + subject;
- store `auth_time` and authentication context if required by policy;
- have a random, opaque session ID that is rotated after login;
- have idle timeout, absolute timeout, and revocation;
- include verified tenant/membership context if the session is tenant-scoped;
- use cookies with `Secure`, `HttpOnly`, and appropriate `SameSite`;
- have CSRF protection for state-changing requests.

The OIDC session at the OP and the session at the RP are two independent states. A user logging out of the RP has not necessarily logged out of the OP or other RPs. Similarly, a token refresh is not a new authentication event and does not automatically update `auth_time`.

## 15. Refresh Tokens and Token Lifecycle Protection

A Refresh Token can allow a client to continue obtaining Access Tokens after an Access Token expires. The OP may issue a Refresh Token when policy, scope, consent, and client type meet requirements.

Controls:
- store Refresh Tokens in secure storage, avoiding local storage incompatible with the threat model;
- use rotation or sender-constrained tokens if supported by the OP;
- detect reuse of old tokens and handle the token family according to policy;
- revoke on logout, account deprovisioning, or detected compromise;
- restrict scope, audience, and lifetime;
- do not send Refresh Tokens to resource servers;
- do not write tokens into logs, analytics, or URLs.

For browser-based applications, a BFF (Backend for Frontend) architecture can keep tokens on the backend and issue only a session cookie to the browser, reducing exposure of OAuth tokens in JavaScript. Choose based on architecture, threat model, and current security guidance.

## 16. Logout in OIDC

OIDC distinguishes local RP logout from logout at the OP and coordinated mechanisms.

- **Local logout:** the RP revokes its local session and clears cookies.
- **RP-Initiated Logout:** the RP redirects to the OP logout endpoint per metadata/configuration to request ending the OP session.
- **Front-channel logout:** the OP coordinates notifications to RPs through the browser.
- **Back-channel logout:** the OP sends a logout token directly to the RP's backend endpoint according to the supported profile.

Logout tokens/events must be verified per protocol, including issuer, audience, signature, event claims, expiration, and appropriate session correlation. The RP must map `sid`/`sub` accurately to local sessions, prevent replay, and process idempotently. Do not revoke all sessions sharing the same `sub` string without verifying issuer and scope.

Do not assume every OP/RP supports every logout mechanism. Local logout must still work independently; sessions should have bounded lifetimes to limit impact if an RP misses a logout event.

## 17. Common OIDC Attacks and Pitfalls

| Flaw/Attack | How It Happens | Defense |
| --- | --- | --- |
| Code interception | Attacker captures authorization code from redirect | Authorization Code + PKCE, TLS, short-lived code, exact redirect URI. |
| Login CSRF | Victim's browser is bound to attacker's login transaction | State, browser-bound transaction, and callback validation. |
| ID Token replay/substitution | Reusing a token from another transaction | Nonce, audience, issuer, expiry, and pending transaction binding. |
| Issuer mix-up | RP mistakes which OP issued the response | Explicitly configured issuer, transaction binding, and exact `iss` check. |
| Audience confusion | Token issued for another client is accepted | Check `aud` and `azp` when applicable. |
| Algorithm confusion | RP accepts a disallowed algorithm | Algorithm allowlist and standard verification library. |
| JWKS injection | RP fetches keys from an arbitrary URL in the token | Use only `jwks_uri` from trusted issuer metadata. |
| Open redirect | Redirect URI/return URL forwards code to attacker | Exact redirect URI and route allowlist. |
| Account-linking takeover | Merging accounts by matching email | Map `issuer + subject`, reauthentication, and audit. |
| Claim privilege escalation | Group/role claims are trusted directly | Allowlist mapping and internal authorization. |
| Refresh token theft/reuse | Long-lived token is stolen and reused | Secure storage, rotation, reuse detection, and revocation. |
| Token misuse | Using Access Token instead of ID Token or vice versa | Validate token type, audience, and intended endpoint. |
| Stale authentication | New token but old `auth_time` | Check `auth_time`/`max_age` and require step-up. |
| Desynchronized SSO logout | RP keeps session after OP logout | Logout protocol, local expiry, deprovisioning, and revocation policy. |

## 18. Pseudocode for Handling an OIDC Callback at the RP

The Java example below illustrates only the order of responsibilities. Token verification must be performed by a vetted OIDC library:

~~~java
LoginResult completeOidcLogin(Callback callback, BrowserSession browser) {
    PendingLogin pending =
        pendingLoginStore.requireActive(browser, callback.state());

    // Verify state and transaction before exchanging the code.
    if (!constantTimeEquals(callback.state(), pending.state())) {
        throw genericLoginFailure();
    }

    TokenResponse tokens = oidcClient.exchangeCode(
        pending.issuerConfig(),
        callback.code(),
        pending.redirectUri(),
        pending.pkceCodeVerifier());

    VerifiedIdToken idToken = idTokenVerifier.verify(
        tokens.idToken(),
        pending.expectedIssuer(),
        pending.clientId(),
        pending.nonce(),
        allowedSigningAlgorithms());

    FederatedIdentity identity =
        new FederatedIdentity(idToken.issuer(), idToken.subject());

    Account account = identityStore.requireMappedAccount(identity);
    accountPolicy.requireActive(account);

    pendingLoginStore.consumeAtomically(pending.id());

    return sessionService.createFreshSession(
        account.id(),
        identity.issuer(),
        identity.subject(),
        idToken.authenticatedAt(),
        idToken.authenticationContext());
}
~~~

In production, additionally ensure:
- handling authorization errors and code exchange failures;
- verifying the registered redirect URI rather than taking it from the callback;
- full verification of signature, issuer, audience, timestamps, nonce, and claims per OIDC;
- checking account, tenant, and membership close to commit time;
- atomic consumption of the pending transaction;
- rotating the session ID and creating a dedicated local session;
- never logging codes, ID Tokens, Access Tokens, Refresh Tokens, or session cookies.

## 19. OIDC Security Testing

| Test Case | Expected Result |
| --- | --- |
| Valid Authorization Code Flow with PKCE S256 | Exchange code, verify ID Token, and create session. |
| Missing `openid` scope | Do not treat response as OIDC authentication. |
| Wrong state or missing pending transaction | Reject callback. |
| Nonce mismatch | Reject ID Token. |
| Reused or expired code | Token endpoint rejects; RP creates no session. |
| Wrong PKCE verifier | Code exchange fails. |
| Redirect URI differs from configuration | Reject. |
| Invalid ID Token signature | Reject. |
| Issuer differs from configured issuer | Reject. |
| Audience does not contain client ID | Reject. |
| Invalid `azp` when applicable | Reject. |
| Expired ID Token | Reject. |
| Nonce replayed from another transaction | Reject. |
| `kid` absent from JWKS | Perform bounded refresh; reject if still unverifiable. |
| Algorithm outside allowlist | Reject. |
| UserInfo `sub` differs from ID Token `sub` | Reject UserInfo data. |
| Access Token sent where ID Token is required | Reject due to wrong purpose/audience. |
| Same `sub` across different issuers | Do not merge accounts. |
| Email matches an internal account | Do not auto-link. |
| `auth_time` too old for policy | Require reauthentication/step-up or reject. |
| `acr`/`amr` fails phishing-resistance requirement | Do not elevate assurance. |
| Refresh Token reuse | Detect and handle token family per policy. |
| Logout token with wrong issuer/audience/signature | Do not revoke session. |
| Repeated valid logout event | Handle idempotently. |
| Failed callback | Do not create unintended account, membership, or session. |

### Negative-Path Testing

Do not test only successful logins. Mutate `iss`, `aud`, `nonce`, `state`, `redirect_uri`, `kid`, `alg`, `exp`, and subject mapping individually. Every invalid response must be rejected before creating a session or granting permissions. Check side effects to verify a failed callback does not create an account, add membership, or alter roles.

## 20. Operations, Monitoring, and Privacy

Useful metrics:
- login success/failure rates by issuer and client;
- errors for state, nonce, PKCE, signature, issuer, audience, and token expiry;
- counts of refresh token reuse or revocation;
- JWKS refresh failures, cache age, and key rotations;
- step-up rates by `acr`/`amr` and authentication outcomes;
- UserInfo errors or subject mismatches;
- counts of account linking/unlinking and deprovisioning;
- counts of local sessions revoked after logout or IdP events.

Logs should contain correlation ID, configured issuer ID, client ID, reason code, and internal account ID once resolved. Do not log authorization codes, raw ID/access/refresh tokens, client secrets, private keys, or cookies. Profile claims may be personal data; request and retain only what is necessary, and restrict retention and access.

## 21. Case Study Exercise

A learning platform connects to two OpenID Providers: University A and Enterprise B's SSO provider. Both can issue users with the same email address. The application currently only decodes the JWT, looks up the account by email, does not validate audience or nonce, and uses the Access Token as a login cookie.

**Tasks:**

1. Explain why decoding a JWT is not token verification.
2. Distinguish ID Token and Access Token in this flow.
3. Design an Authorization Code Flow with PKCE, state, and nonce.
4. Identify which claims and signatures must be checked before creating a session.
5. Design an identity mapping table keyed by issuer + subject.
6. Propose how to handle duplicate emails and account linking.
7. Describe tenant/membership and authentication assurance checks.

**Analysis guide:** The RP uses Authorization Code + PKCE; the callback verifies `state`, exchanges the code, and validates the ID Token using the JWKS of the configured issuer. Check `iss`, `aud`, `exp`, `iat`, `nonce`, `sub`, and `azp` when applicable. Use `(iss, sub)` to look up the account; email is only a profile claim and must not trigger automatic merging. The Access Token is sent only to resource servers according to audience/scope. After authentication, the RP creates a dedicated local session and enforces tenant/membership, authorization, and `auth_time`/`acr`/`amr` per policy.

## 22. Review Checklist

- [ ] The RP distinguishes OIDC authentication from OAuth 2.0 delegated authorization.
- [ ] The authorization request includes the `openid` scope and uses an appropriate flow.
- [ ] Authorization Code Flow with PKCE `S256` is used for appropriate clients.
- [ ] `state`, `nonce`, and PKCE verifier are randomly generated, transaction-bound, and expire.
- [ ] Redirect URI matches configuration exactly, with no open redirect.
- [ ] Discovery metadata is bound to governed issuers; arbitrary issuers are not accepted.
- [ ] JWKS is fetched only from trusted metadata, with caching and a key rotation policy.
- [ ] ID Token is verified for signature, algorithm, `iss`, `aud`, `azp` when applicable, `exp`, `iat`, `sub`, and `nonce`.
- [ ] `auth_time`/`acr`/`amr` are checked when policy requires freshness/assurance.
- [ ] ID Token and Access Token are used strictly for their intended purposes.
- [ ] UserInfo `sub` matches ID Token `sub` before claims are used.
- [ ] Scopes/claims are minimized; email is not used as the sole federation key.
- [ ] Identity mapping uses `issuer + subject`; account linking requires reauthentication and auditing.
- [ ] The RP creates a separate local session with rotation, expiry, and revocation.
- [ ] Refresh Tokens are protected, with rotation/reuse detection and policy-based revocation.
- [ ] Logout events are verified and mapped to the right issuer/session.
- [ ] Tenant, membership, and authorization are checked independently after authentication.
- [ ] Logs exclude codes, tokens, secrets, private keys, and session cookies.
- [ ] Negative tests cover state, nonce, issuer, audience, key rotation, replay, and account linking.

## 23. Key Takeaways

**OpenID Connect adds an identity authentication layer on top of OAuth 2.0.** The ID Token tells the RP which subject was authenticated by which issuer and in what issued context; the Access Token is for resource servers to authorize API access. The RP must use Authorization Code Flow with appropriate PKCE, bind transactions with `state`/`nonce`, verify ID Token signatures and claims, map identity via `issuer + subject`, and establish a dedicated local session.

A token with a valid signature is not necessarily meant for the current RP; a matching email does not guarantee the same account; a redirect through an IdP does not prove fresh authentication. When reviewing, ask: **Which issuer does the RP trust? Are the code and callback bound to the right transaction? Does the ID Token have the expected audience, nonce, and validity window? Which account does the subject map to? What semantics do the MFA claims have? How are old sessions and tokens revoked when an account or trust key changes?**
