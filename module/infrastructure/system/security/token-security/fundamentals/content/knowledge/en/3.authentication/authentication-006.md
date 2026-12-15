# Authentication Context in Identity Tokens

In systems using OpenID Connect (OIDC), after a user logs in, the application may receive an **ID token** (also called an *identity token*). Not only does the ID token tell the application **who was authenticated**, depending on configuration it also provides **authentication context**: when the user logged in, under which assurance class, and via which methods.

This context is especially important for sensitive operations such as changing passwords, transferring money, managing API keys, or modifying security settings. A user holding a valid login session from hours earlier may need to re-authenticate before performing a high-risk action. This lesson explains how to read and use that information across OAuth 2.0/OIDC trust boundaries while distinguishing it from API access rights represented by access tokens.

## 1. What Is an ID Token and Who Trusts It?

OIDC is an identity layer built on OAuth 2.0. In a valid OIDC flow, the **OpenID Provider (OP)**—often also acting as the **authorization server**—issues an ID token to the **Relying Party (RP)**, i.e., the client application, to convey the user authentication outcome.

An ID token is typically a signed JWT. A JWT has three Base64URL-encoded segments, yet **decoding to inspect claims is not the same as verifying the token**. Only after validating the signature, issuer, audience, expiration, and applicable OIDC bindings can the RP use claims as the basis for security decisions.

```mermaid
sequenceDiagram
    actor U as User
    participant RP as Application / Relying Party
    participant OP as OpenID Provider / Authorization Server
    participant API as Resource Server

    U->>RP: Log in
    RP->>OP: Authorization request (openid, state, nonce, PKCE...)
    OP->>U: Authenticate using policy-compliant method
    U-->>OP: Authentication complete
    OP-->>RP: Authorization code
    RP->>OP: Exchange code at token endpoint
    OP-->>RP: ID token and access token (if issued)
    RP->>RP: Validate ID token, read login context
    RP->>API: Call API with access token
    API->>API: Validate access token and resource permissions
    API-->>RP: API response
```

| Token or evidence | Function | Receiving and verifying party |
| --- | --- | --- |
| **ID token** | Proves the user authentication event and supplies OIDC claims to the RP | **RP/client** whose `client_id` is in `aud` |
| **Access token** | Represents granted access rights to resources/APIs | **Resource server** with matching audience/resource |
| **Refresh token** | Allows the client to obtain new tokens per AS policy | **Authorization server**, not business APIs |
| **RP session cookie** | Maintains the user's session with the application itself | RP's backend/session handler per cookie and session policy |

**Never send an ID token as a bearer access token to a resource server.** Even with a valid signature, that token was issued for the client to attest the login event. Resource servers should accept only access tokens intended for themselves and perform their own authorization checks.

## 2. What Information Comprises Authentication Context?

In OIDC, authentication context is commonly expressed through three claims:

- **`auth_time`**: timestamp when the user was authenticated at the OP, in Unix Epoch seconds; indicates how recent authentication is.
- **`acr`** (*Authentication Context Class Reference*): identifier of an **authentication context class**, expressing the assurance level or type per agreement between parties.
- **`amr`** (*Authentication Methods References*): list of methods used in the authentication event, such as password and OTP code.

These claims **do not automatically appear in every ID token**. `auth_time` is required when the client sends the `max_age` parameter in the authentication request; `acr` and `amr` are optional claims in OIDC Core that may need to be explicitly requested and depend on the OP's capabilities and policies.

### 2.1. Example ID token payload

This is an **illustrative payload**, not a genuinely signed ID token and not for sending to APIs:

```json
{
  "iss": "https://login.example.test",
  "sub": "pseudonymous-user-7f8a",
  "aud": "orders-web",
  "exp": 1795395600,
  "iat": 1795392000,
  "auth_time": 1795391760,
  "acr": "urn:example:assurance:two-factor",
  "amr": ["pwd", "otp"],
  "nonce": "random-request-bound-value"
}
```

In this example:

- `iss` is the identity of the issuing OP; `aud` is the RP/client allowed to receive the token (here `orders-web`).
- `sub` identifies the user subject within the issuer's context. The **`(iss, sub)`** pair is a more reliable identifier key than an email or display name that can change; an OP may even issue distinct `sub` values per client if using *pairwise subject identifiers*.
- `iat` is when the ID token was **issued**; `auth_time` is when the user was **authenticated**. The two timestamps can differ.
- `acr` indicates the context class from an agreed catalog; the URI here is **merely a self-defined example**, not a universal OIDC assurance standard.
- `amr` indicates the system recorded authentication via password (`pwd`) and OTP (`otp`).
- `nonce` binds the ID token to the authentication request the RP initiated, if a nonce was sent in the authorization request.

ID tokens may carry sensitive identity and context information; standard signed JWTs **do not encrypt payloads**. Never write raw ID tokens into logs, behavioral analytics, URLs, or public support tickets.

## 3. Distinguishing `auth_time`, `iat`, and `exp`

All three claims are timestamps yet answer different questions:

| Claim | Meaning | Useful to prove recent authentication? |
| --- | --- | --- |
| **`auth_time`** | When the user was authenticated at the OP | **Yes**, when issued by the OP and properly verified by the RP |
| **`iat`** | When the token was created | **No**; a newly issued token does not prove the user just re-authenticated |
| **`exp`** | When the token expires | **No**; an unexpired token does not mean the authentication session is fresh enough |

Example: a user enters a password at 08:00. At 11:00, thanks to an active SSO session, the OP may issue a new ID token with `iat=11:00` yet `auth_time=08:00`. When the application requires authentication within 5 minutes to change a recovery email, it must check **`auth_time`**, not the new token's `iat`.

Application-side logic can be expressed as:

```text
If authentication within at most 300 seconds is required:
  now - auth_time <= 300 seconds (+/- controlled clock skew)
and auth_time must come from an ID token verified for the right OP/client.
```

In practice, applications must also ensure `auth_time` is not unreasonably in the future and pick a bounded allowed clock skew. When an operation requires fresh authentication evidence at **execution** time, evaluate freshness at execution rather than checking once at login.

### Using `max_age`

The `max_age=300` authorization request parameter asks the OP to reuse an authentication session only if the most recent authentication occurred at most 300 seconds ago; if exceeded, the OP must re-authenticate per policy. When `max_age` is sent, the returned ID token **must include `auth_time`** for the RP to check.

```text
GET https://login.example.test/authorize
  ?response_type=code
  &client_id=orders-web
  &redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback
  &scope=openid
  &state=<random-state>
  &nonce=<random-nonce>
  &code_challenge=<pkce-challenge>
  &code_challenge_method=S256
  &max_age=300
```

This is an illustrative structure, not a runnable URL: values must be randomly generated, stored for comparison, and properly URL-encoded. `max_age=0` is commonly used to require user re-authentication, yet **re-authentication does not equate to enforcing MFA or phishing-resistant methods**.

`prompt=login` can also ask the OP to display/perform a fresh login step, though the RP must rely on returned authentication evidence and its OP contract to enforce freshness. Never treat UI state like "a login screen was just shown" as a security guarantee.

## 4. `acr`: Authentication Context Class

**`acr`** is a context-class identifier string. It lets the RP express requirements like: "this operation needs an authentication assurance type defined and committed to by the OP." An ACR value may be a URL/URN or string specified in an identity federation profile/contract.

Suppose an organization agrees on two classes:

| Illustrative ACR | Organization-defined meaning | Use case |
| --- | --- | --- |
| `urn:example:assurance:basic` | Regular authentication per internal policy | Viewing general information |
| `urn:example:assurance:strong` | Achieved strong authentication policy described in the OP–RP contract | Rotating API keys or transferring money |

**These are example values; there is no universal strength/weakness scale tied to these names.** The RP must never assume a string containing `strong` or `mfa` proves phishing resistance; it must know what requirements, timing, and evidence the OP mapped to that ACR.

### 4.1. How does the client request an ACR?

OIDC allows passing `acr_values` in the authorization request, for example:

```text
acr_values=urn:example:assurance:strong
```

`acr_values` expresses **the classes the client prefers**, in priority order. Sending the request does not prove the OP satisfied it: the RP **must check the actual `acr` issued**. With OPs supporting the `claims` parameter, a client may request a claim in the ID token as an `essential` claim, such as:

```json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": ["urn:example:assurance:strong"]
    },
    "auth_time": {
      "essential": true
    }
  }
}
```

OP support for `acr_values`, `claims`, and assurance semantics is a **matter of interoperability and integration contracts**. If a business step mandates strong ACR yet the ID token omits `acr`, returns a different class, or the OP cannot satisfy it, the RP must **deny or route to an appropriate authentication flow**; never treat the requirement as met simply because the request included the parameter.

### 4.2. ACR is not a list of methods

An ACR class can reflect a combination of conditions: authentication methods, factor enrollment, recovery policy, key protection, device risk, authentication timestamp, and identity proofing workflows. Thus, **you cannot reverse-engineer all methods from an ACR value alone**, unless the OP's contract explicitly defines them.

Conversely, seeing two values in `amr` is also insufficient to prove a specific ACR was met: two methods might not be independent or might fail to meet the application's required assurance level.

## 5. `amr`: How Did the User Authenticate?

**`amr`** is an array of *Authentication Methods References*; they describe methods recorded by the OP. Several values registered in RFC 8176:

| AMR value | General interpretation | What to understand accurately |
| --- | --- | --- |
| `pwd` | Password | Does not state whether the password is strong or was phished |
| `otp` | One-time password | Does not state whether OTP came from an app, hardware, or which channel |
| `sms` | SMS-based authentication | SMS carries its own risks and does not prove phishing resistance |
| `hwk` | Proof involving a hardware key | Must know how the OP implements and checks key binding |
| `swk` | Proof involving a software key | Not equivalent to a hardware-backed key |
| `mfa` | Multi-factor authentication | An MFA assertion from the OP; must understand the policy defining the factors |

For example, `"amr": ["pwd", "otp"]` indicates the OP recorded password and OTP. However, never count array elements alone to conclude a certain assurance level was reached. A user logging in with a passkey/WebAuthn likewise cannot be fully evaluated from a short AMR tag alone: one must know authenticator type, user verification capability, and the assurance policy applied by the OP.

**ACR and AMR complement one another:**

- ACR answers: "Which *context class* does the OP certify this authentication achieved?"
- AMR answers: "Which *methods* did the OP record as participating?"
- `auth_time` answers: "*When* did that authentication occur?"

For particularly sensitive operations, the RP should rely on **an assurance policy agreed with the OP**, freshness from `auth_time`, and full claim validation; avoid inferring total security solely from a method's name.

## 6. Step-Up Authentication: Requesting Stronger Evidence When Needed

*Step-up authentication* is the mechanism of raising authentication requirements when a user performs an action needing higher assurance than currently held. It does not necessarily force repeating every step; the OP may use the existing session and prompt for the appropriate additional step.

For example, an administrative application permits viewing the dashboard after regular login yet requires strong assurance and authentication within 5 minutes before creating an API key.

```mermaid
sequenceDiagram
    actor U as Administrator
    participant RP as Admin web / Backend
    participant OP as OpenID Provider

    U->>RP: Click "Create API key"
    RP->>RP: Check session + current assurance
    alt Insufficient ACR or stale auth_time
        RP-->>U: Redirect to step-up authentication
        U->>OP: Authorization request (acr_values, max_age, state, nonce, PKCE)
        OP->>U: Perform required method
        U-->>OP: Authentication complete
        OP-->>RP: Code; RP exchanges for ID token
        RP->>RP: Validate ID token, acr, auth_time, state/nonce
    end
    RP->>RP: Check key-creation permission and session/transaction binding
    RP-->>U: Create API key or deny
```

An illustrative policy might be:

1. The user has a valid RP session and is **authorized** to create an API key.
2. The RP requires a verified OIDC result with `acr = urn:example:assurance:strong`.
3. `auth_time` must be within 300 seconds of execution time.
4. The step-up outcome must be bound to **the exact user, session, and pending action**, never accepting a self-reported result from the browser.
5. If claims are missing, the token has the wrong issuer/audience, is expired, or assurance fails, the action is denied per policy.

### Backend pseudocode

The following illustrates only the **business control points**. `oidcVerifier.verifyIdToken` represents a dedicated OIDC library configured with the required algorithms, keys, and validation rules; never replace it with a function that only decodes JWTs.

```java
// After OIDC callback, backend has matched state, PKCE, and nonce.
VerifiedIdToken idToken = oidcVerifier.verifyIdToken(
    rawIdToken,
    "https://login.example.test", // fixed issuer
    "admin-web",                  // expected client_id / audience
    expectedNonce
);

if (!idToken.subject().equals(pendingAction.userSubject())) {
    return deny("Mismatch with pending session user");
}

if (!"urn:example:assurance:strong".equals(idToken.acr())) {
    return startStepUpOrDeny();
}

Instant authenticatedAt = idToken.authTime(); // may be null
Instant now = clock.instant();
if (authenticatedAt == null
        || authenticatedAt.isAfter(now.plusSeconds(allowedClockSkewSeconds))
        || Duration.between(authenticatedAt, now).getSeconds()
            > 300 + allowedClockSkewSeconds) {
    return startStepUpOrDeny();
}

if (!authorizationPolicy.canCreateApiKey(pendingAction.userSubject())) {
    return forbidden();
}

if (!pendingAction.matchesCurrentSessionAndRequest()) {
    return deny("Transaction does not match session");
}

return createApiKey();
```

In practice, avoid infinite redirect loops if the OP does not support the requested ACR; handle errors cleanly. The RP must also limit the lifetime and usage count of step-up results for sensitive transactions per its policy. Never merely set `mfaPassed=true` in JavaScript or trust a client-supplied `X-Auth-Level` header.

### Freshness does not equal assurance level

`max_age=0` may make the user log in again using **the same weak method**; it affects only authentication recency. `acr_values` can request a **strong assurance class**, yet if the current session already meets the requirement and remains valid, the OP might not display a new prompt. For operations needing both freshness and strength, enforce **both conditions** and validate the returned claims.

## 7. Verifying the ID Token Before Trusting Authentication Context

A secure design relies on a trusted OIDC/JWT library to perform complete verification alongside application-specific rules:

| Condition | Verification / meaning |
| --- | --- |
| **Issuer — `iss`** | Exact match against configured OP; never trust an arbitrary issuer taken from the token or request |
| **Audience — `aud`** | Contains RP's `client_id`; validate `azp` when present/required per OIDC rules, especially with multiple audiences |
| **Signature/keys/algorithms** | Use allowlisted algorithms and keys from **the trusted issuer's** metadata/JWKS; handle key rotation securely |
| **`exp`, `iat`** | Token unexpired, reasonable issuance time, bounded clock skew tolerance |
| **`nonce`** | If nonce was sent in the OIDC request, verify the returned value matches the value bound to the requesting session; follow nonce rules per response type |
| **`auth_time`** | If `max_age` was used or fresh login is required, claim must be valid and satisfy the time threshold |
| **`acr`, `amr`** | Present and meaningful per the **OP–RP contract** when policy requires; fail safely if missing |
| **Correct login flow** | Match `state` to bind response to request; use authorization code + PKCE and validate codes per OP design |
| **Right person/session** | Map `(iss, sub)` to the local account and pending transaction; prevent attaching user A's authentication result to user B's session |

In certain response flows, the ID token includes `at_hash` or `c_hash` which the client must validate per OIDC rules. Never reduce processing to checking `acr` alone; assurance claims have value only once **the entire token and issuance flow** have been verified.

One crucial point: **the OP is the party asserting authentication context**. If an RP receives results from an identity broker fronting an upstream IdP, the RP must know whether the broker genuinely verified the event and mapped `acr`/`amr` as promised. An RP cannot judge MFA quality from a string alone without a trust agreement with the issuer.

## 8. How Authentication Context Differs From Authorization Context

*Authentication* answers **who logged in, how, and when**. *Authorization* answers **whether the person or application is allowed to perform a specific action on a specific resource**.

Examples:

- An account logging in with strong MFA and qualifying `acr` yet **lacking the accountant role** still cannot approve payments.
- An accountant authorized to approve payments who authenticated in an old session **may have to step up** before transferring funds.
- A `client_credentials` token represents a **service**, not a human user authentication session; one cannot fabricate a user's `auth_time` from a client token.

Therefore, the execution condition for a sensitive operation is typically:

```text
Allow action =
    Verified ID/session
    AND sufficient authentication assurance level
    AND sufficiently fresh authentication (if mandatory)
    AND business authorization on the exact resource/tenant
    AND valid transaction/session binding
```

**Resource servers must never directly accept an ID token in place of an access token**, even when the API wants to know ACR or authentication time. If an API needs assurance conditions, the architecture should put trusted data into an **access token intended for the API**, an introspection response, or an authorization decision from a trusted server component per the designed contract. The API must validate the audience and issuer of that access token, then check resource permissions. Never accept `acr`/`auth_time` from unauthenticated JSON or client-supplied headers.

In architectures supporting API-driven step-up demands, a resource server can use an appropriate *step-up challenge* mechanism (such as RFC 9470) to tell the client to obtain a token meeting the required ACR/freshness. Specific mechanisms depend on AS/RS support and the agreed protocol.

## 9. Common Mistakes

| Mistake | Possible consequence | Proper handling |
| --- | --- | --- |
| Simply `base64decode` ID token and trust `amr` or `acr` | Trusting attacker-forged claims | Verify signature, issuer, audience, and all OIDC rules first |
| Using `iat` instead of `auth_time` | Refreshed tokens make old sessions look freshly authenticated | Use `auth_time` and send `max_age` when needed |
| Sending `acr_values` and assuming ACR was achieved | OP may not satisfy or support the exact requirement | Check actual returned `acr` and issuer semantic contract |
| Seeing 2 elements in `amr` and assuming "strong MFA" | Does not prove independent factors or phishing resistance | Rely on defined assurance profiles and OP policy |
| Sending ID token to call API as an access token | Confusing a client-audience token with resource access rights | Use access tokens with the right audience and check authorization |
| Checking MFA only when opening a page, skipping at command execution | Session may age or context may change | Validate freshness and permissions server-side at execution time |
| Trusting `mfa=true` or `lastLogin` sent by frontend | Client self-elevates authentication level | Store verified outcomes in protected backend/session |
| Failing to match `state`/`nonce`/user on callback | Login result gets bound to wrong session or substituted | Bind authorization request, callback, and pending action together |
| Relying on IdP ACR codes without a mapping contract | Mismatched expectations on authentication strength | Agree on definitions, test, and handle missing claims safely |
| Writing ID tokens containing sensitive data into logs | Exposure of identity data; tokens may be exploited | Minimize ID token data; mask/redact tokens when logging |

## 10. Applied Problem: Approving a Beneficiary Account Change

A payment system enforces these rules:

1. Logged-in users may **view** beneficiary accounts.
2. When **changing** a beneficiary account, the application requires `acr=urn:example:assurance:strong` and `auth_time` at most 120 seconds old.
3. The API accepts only access tokens targeting the API's audience with scope `beneficiaries:write`; the backend also checks user permissions on the source account and corresponding tenant.

Consider these cases:

| Case | Authentication context | Decision |
| --- | --- | --- |
| Logged in with basic class 30 seconds ago | Fresh, but ACR insufficient | Require step-up to reach strong class |
| Reached strong class 30 minutes ago | ACR sufficient, but `auth_time` too old | Require fresh authentication |
| Reached strong 45 seconds ago, yet user does not own the account | Auth passed; authorization failed | Deny operation; never grant permissions because of MFA |
| Reached strong 45 seconds ago, owns account, and valid API token | Meets stated conditions | Allow after verifying transaction binding and additional policies |
| OIDC token lacks `auth_time` or `acr` | Insufficient evidence per policy | Deny or route to an OP that supports it |

This example demonstrates that three concepts must be evaluated independently: **assurance level (`acr`), authentication timestamp (`auth_time`), and permission to execute the action**. `amr` provides supplemental audit/diagnostic details per policy but does not replace those three checks.

## 11. Implementation Checklist

Before relying on authentication context in a real system, confirm:

- Does the RP integrate OIDC with the right flow, preferring authorization code with PKCE, verifying `state`/`nonce`, signature, issuer, audience, and token expiration?
- Does the OP emit `auth_time`, `acr`, and `amr` as required? How are missing claims handled?
- Do ACR values have **clear business definitions and assurance commitments** between OP and RP, including external IdP logins?
- When recent authentication is required, is `max_age` sent and `auth_time` checked at the actual time of business execution?
- When strong assurance is required, is the **returned `acr`** checked while avoiding inferring strength from `amr` names?
- Is authorization independently checked by role, owner, resource, and tenant?
- Is the step-up result bound to the exact user, session, request, and reasonable usage limits?
- Do resource servers accept only **access tokens with the right audience**, rather than ID tokens or client-supplied authentication headers?
- Are tokens, session cookies, and logs protected to reduce risks of theft, replay, or identity data leaks?

## Summary

In OIDC, **an ID token confirms the authentication result for the client**. Claims **`auth_time`, `acr`, and `amr`** describe *when* the user authenticated, *which assurance class* the OP certified, and *which methods* participated. They are trustworthy only after the ID token and OIDC flow have been verified and the RP understands the issuer's authentication context contract. For sensitive operations, combine **sufficiently fresh authentication + sufficiently strong assurance + proper resource authorization**; always separate client-facing ID tokens from API-facing access tokens.

**References for deeper study:** OpenID Connect Core 1.0 (ID Token, `acr`, `amr`, `auth_time`, `max_age`, `claims`); RFC 8176 (Authentication Method Reference Values); RFC 7636 (PKCE); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9470 (OAuth 2.0 Step Up Authentication Challenge Protocol).
