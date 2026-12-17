# Authorization Code Flow with the openid Scope

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and then covers authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This lesson presents the **OIDC Authorization Code Flow**: how an application redirects a user to an OpenID Provider (OP), receives an authorization code, exchanges the code at the token endpoint, and verifies the ID token to establish a login session. The starting point to enable OIDC is the **openid** scope. The client can request additional standard scopes such as **profile**, **email**, **address**, or **phone** to ask for the corresponding claim groups.

The scope covers general protocol mechanics and security architecture, independent of any programming language or framework. The content applies to backend web apps, SPAs, mobile/native apps, and components that require user authentication. Non-interactive background services typically use an appropriate workload mechanism rather than simulating an OIDC login flow.

After this lesson, learners will be able to:

- Explain why the openid scope turns an authorization request into an OIDC authentication request.
- Describe the complete authorization code flow from authorization request to token response.
- Distinguish between an ID token, an access token, and a UserInfo response.
- Understand the meaning of standard OIDC scopes and the relationship between scopes and claims.
- Generate and verify state, nonce, and PKCE within the same transaction.
- Verify an ID token by issuer, audience, signature, expiration, and nonce.
- Establish an application session after authentication and protect tokens according to each architecture.

## 2. OAuth 2.0 and OIDC in the Same Flow

OAuth 2.0 provides an authorization mechanism for a client to obtain an access token and call a protected resource. OAuth 2.0 does not define a standard way for a client to determine who the logged-in user is. OIDC adds an identity authentication layer on top of OAuth 2.0.

When a client sends the **openid** scope, it requests an OIDC transaction. If the authorization server acts as an OpenID Provider and approves the request, the token response will contain an ID token. The client uses the ID token to verify the authentication result and subject; the access token is used to call APIs.

| Component | Role in OIDC Authorization Code Flow |
|---|---|
| Client / Relying Party (RP) | Application that initiates the login request and verifies the ID token |
| OpenID Provider (OP) | Authorization server that performs authentication, consent, and issues the ID token |
| User agent | Usually a browser that displays the login and consent pages |
| Authorization endpoint | Receives the OIDC request and returns the authorization response |
| Token endpoint | Exchanges the authorization code for tokens |
| UserInfo endpoint | Returns additional claims about the user when called by the client with an access token |
| ID token | JWT containing authentication claims intended for the client |
| Access token | Credential intended for the resource server/API or UserInfo endpoint |

The OIDC Authorization Code Flow uses response type **code**. The authorization endpoint only returns the authorization code via the user agent; the client exchanges the code at the token endpoint to receive tokens. This delivers the access token and ID token over the back-channel, reducing the risk of tokens appearing directly in URLs or front-channel responses.

Not every authorization code flow is OIDC. If the client does not request the openid scope, the flow may simply be OAuth 2.0 authorization to access an API with no guarantee of issuing an ID token.

## 3. The openid Scope and Standard OIDC Scopes

### 3.1. The openid Scope as the Trigger for OIDC

In OIDC, the **openid** scope is mandatory. It tells the OP that the client wants to perform OIDC authentication and receive an ID token. Without openid, the client must not interpret an access token or a regular OAuth response as proof of OIDC login.

Example authentication-only request:

    scope=openid

Requesting authentication and additional profile information:

    scope=openid profile email

Scope is a space-separated list of values. The client should only request the scopes needed for a specific feature.

### 3.2. Standard Scopes

| Scope | Group of claims that may be requested | Example claims |
|---|---|---|
| **openid** | Enables OIDC and requests an ID token | iss, sub, aud, exp, iat |
| **profile** | Basic profile information | name, given_name, family_name, preferred_username, picture, locale, zoneinfo |
| **email** | Email information | email, email_verified |
| **address** | Postal address | address |
| **phone** | Phone number | phone_number, phone_number_verified |
| **offline_access** | Requests a refresh token for access when the user is not present, per OP policy | Not a profile claim group |

The profile, email, address, and phone scopes allow the client to request the corresponding claim groups. Which claims the OP actually returns also depends on data availability, consent, privacy policies, claims requests, and provider configuration. Do not assume that an approved scope guarantees every claim in the group has a value or has been verified.

The **offline_access** scope relates to requesting a refresh token and access when the user is not present. The OP may require explicit consent or additional conditions; the client must comply with the refresh token issuance policy and protect the refresh token as a sensitive credential.

### 3.3. A Scope Is Not a Claim

A scope describes a group of information or permissions that the client requests. A claim is an actual attribute asserted by the OP in the ID token or UserInfo response.

For example, the **email** scope is a request for the email group; the **email** claim contains the email address, while **email_verified** indicates whether the OP has verified the address according to its policy. Do not infer that an email is verified just because the client received the email claim.

A scope is also not a business role. The OIDC profile scope does not grant the client access to all profile data in an API. The resource server still requires an access token with the right audience and enforces API-specific authorization checks.

## 4. Overview of the Authorization Code Flow with openid

An OIDC Authorization Code Flow transaction consists of the following main steps:

1. The client generates a per-transaction state, nonce, and PKCE verifier; computes the code challenge using S256.
2. The client redirects the user agent to the authorization endpoint with response_type=code, scope containing openid, client_id, redirect_uri, and protection parameters.
3. The OP validates the request, authenticates the user if needed, and handles consent.
4. The OP redirects the user agent back to the redirect URI with the authorization code and state, or returns an error if the request fails.
5. The client validates the state and pending transaction before processing the code.
6. The client sends the code, redirect URI, and PKCE verifier to the token endpoint; a confidential client authenticates using its registered method.
7. The OP validates the code and constraints, then returns the ID token, access token, and possibly a refresh token.
8. The client verifies the ID token per OIDC. If additional claims are needed, the client may call UserInfo using the access token.
9. The client creates a secure application session and uses the access token for the intended resource/audience.

Interaction diagram:

    User              Client / RP         Browser          OpenID Provider
     |                     |                 |                    |
     |-- Log in ---------->|                 |                    |
     |                     |-- generate state, nonce, PKCE -------|
     |                     |                 |                    |
     |                     |-- authorize request ---------------->|
     |                     |   response_type=code                 |
     |                     |   scope=openid ...                   |
     |                     |                 |<-- login/consent --|
     |                     |<-- code + state ---------------------|
     |                     |                 |                    |
     |                     |-- code + verifier ------------------>|
     |                     |   token request                      |
     |                     |<-- ID token + access token ----------|
     |                     |                 |                    |
     |                     |-- verify ID token                    |
     |<-- app session -----|                 |                    |

The diagram omits HTTP details, client authentication, and error branches. The client must perform all verification steps before considering the user logged in.

## 5. Authorization Request

The client sends a request to the OP's authorization endpoint configured or discovered from a trusted issuer. Example:

    GET /authorize?
      response_type=code
      &client_id=web-client
      &redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback
      &scope=openid%20profile%20email
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE
      &code_challenge=BASE64URL_CHALLENGE
      &code_challenge_method=S256

Parameter meanings:

| Parameter | Meaning |
|---|---|
| response_type=code | Requests the authorization code flow |
| client_id | Client identifier registered with the OP |
| redirect_uri | Registered callback where the OP returns the authorization response |
| scope | Includes openid to trigger OIDC; may include necessary profile scopes |
| state | Binds the callback to the client-initiated transaction and mitigates CSRF/login CSRF |
| nonce | Binds the ID token to the specific authentication request |
| code_challenge | PKCE value derived from the verifier |
| code_challenge_method=S256 | Uses SHA-256 and Base64URL to generate the challenge |

The client may use additional parameters such as:

- **prompt**: hints at how the OP should interact with the user. For example, prompt=login asks the OP to re-authenticate; prompt=consent asks to display consent per OIDC rules.
- **max_age**: limits the elapsed time since the last authentication that the client accepts. When requesting max_age, the client must verify auth_time in the ID token.
- **login_hint**: hint for the login identifier, not proof of authentication.
- **acr_values**: requests an authentication level or context among values supported by the OP.
- **claims**: specifically requests claims in the ID token or UserInfo per OIDC syntax.

Do not use login_hint or UI parameters as evidence that the user has authenticated. The outcome must be based on a verified ID token.

## 6. User Authentication and Consent at the OP

Upon receiving an authorization request, the OP validates the client, redirect URI, response type, scope, PKCE, and policies. If the user does not yet have a suitable login session, the OP displays an authentication page. If the OP already has a session, it may reuse that session according to policy and the prompt/max_age parameters.

After authentication, the OP decides whether to display consent. Consent may be remembered for the client and previously granted scopes, but the OP may prompt for consent again when:

- The client requests new scopes or broader permissions.
- Organizational policy requires reconfirmation.
- The user previously revoked consent.
- prompt=consent is requested or other authentication/privacy conditions require interaction.

The OP should only issue tokens for permitted scopes and claims. The client must handle cases where only a subset of scopes is granted or the request is denied. Do not assume that an authenticated user means all permissions were approved.

## 7. Authorization Response and Callback

When the request is approved, the OP redirects the user agent to the redirect URI:

    https://app.example.com/oidc/callback
      ?code=AUTHORIZATION_CODE
      &state=RANDOM_STATE

If it fails, the response may contain error and state, such as access_denied. The client must verify state even on the error branch to ensure the response belongs to the original transaction.

The callback must:

1. Read state and look up the transaction record created prior to redirection.
2. Verify that state matches, the transaction has not expired, and it has not been processed.
3. Verify browser/session binding if the architecture enforces this constraint.
4. Verify the issuer response when supporting multiple OPs, such as the iss parameter per RFC 9207 or issuer-specific redirect URIs.
5. Send the code only to the token endpoint of the OP bound to the transaction.
6. Consume the transaction in a single-use manner so a replayed callback cannot exchange the code again.

Do not exchange the code if state is invalid, missing, or no matching transaction is found. Do not take the token endpoint, issuer, redirect URI, or PKCE verifier from untrusted query parameters.

## 8. Exchanging the Code at the Token Endpoint

After a valid callback, the client sends a back-channel request to the token endpoint:

    POST /token
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &client_id=web-client
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback
    &code_verifier=ORIGINAL_CODE_VERIFIER

A confidential client must authenticate using its registered method, such as client_secret_basic, private_key_jwt, or mutual TLS. A public client cannot hold a client secret and relies on client_id and PKCE to bind the code to the initial transaction.

The OP verifies:

- The authorization code exists, is unexpired, and has not been used.
- The code was issued to the correct client.
- Client authentication is valid if the client is confidential.
- The redirect URI matches the URI used in the authorization request per OAuth rules.
- The PKCE verifier matches the code challenge bound to the code.
- The grant, scope, consent, and token issuance conditions remain valid.

If valid, the OP consumes the code once and returns a token response. Example structure:

    {
      "access_token": "ACCESS_TOKEN",
      "token_type": "Bearer",
      "expires_in": 3600,
      "id_token": "SIGNED_ID_TOKEN",
      "scope": "openid profile email",
      "refresh_token": "REFRESH_TOKEN_IF_GRANTED"
    }

This is an illustrative example; actual fields depend on the grant, scope, OP configuration, and refresh token issuance policy. Do not assume a refresh token is always returned.

## 9. ID Token: Proof of Authentication for the Client

An ID token is a JWT issued by the OP containing claims about the issuer, subject, audience, expiration, and authentication context. The client uses it to verify the OIDC outcome and identify the subject within the issuer's scope.

Important claims:

| Claim | Meaning |
|---|---|
| iss | Issuer that issued the ID token |
| sub | Subject identifier at the issuer; stable within the issuer and subject policy |
| aud | Audience; must include the RP's client_id |
| exp | Expiration time of the ID token |
| iat | Time when the ID token was issued |
| auth_time | Time when the OP last authenticated the user, when requested/provided |
| nonce | Value binding the ID token to the authentication request |
| acr | Authentication context or level per OP convention |
| amr | Authentication methods used, if provided by the OP |
| azp | Authorized party; must be checked per OIDC rules when multiple audiences exist |
| name, email, email_verified | Profile claims if requested and provided by the OP |

### 9.1. Steps to Verify an ID Token

The client must verify the ID token before creating a login session:

1. **Determine the expected issuer.** The issuer must come from trusted configuration or discovery, not extracted from an unverified token to dynamically choose a provider.
2. **Fetch trusted verification keys.** Use the JWKS URI published in the verified issuer's metadata. Do not automatically fetch keys from arbitrary jku or x5u headers in a JWT.
3. **Verify the signature.** Only accept algorithms in the configured allowlist. Reject unsupported algorithms or none.
4. **Verify iss.** The issuer value must exactly match the expected issuer.
5. **Verify aud.** The audience must contain the application's client_id.
6. **Verify azp.** If multiple audiences are present, verify the authorized party per OIDC rules; if azp is present, check that its value matches the client.
7. **Verify exp and iat.** The token must not be expired; the issued-at time must be reasonable and within acceptable clock skew limits.
8. **Verify nonce.** If the authorization request sent a nonce, the nonce claim in the ID token must match the value stored for the transaction.
9. **Verify auth_time.** If max_age was requested, inspect auth_time and ensure the authentication time meets the limit.
10. **Apply additional conditions.** Check acr/amr if the application requires a specific authentication level; do not interpret values outside the contract with the OP.

If any mandatory condition fails, the client must reject the ID token and not create a login session. Never merely decode the payload and trust the claims.

### 9.2. Subject and User Identification

The **sub** claim is the subject identifier within the issuer's scope. Email or display name should not be used as the account identifier key because those values can change or be recycled. The account linking key is typically the pair of issuer and subject.

OIDC supports public subject identifiers and pairwise subject identifiers. With pairwise subjects, the same person may have different sub values across different clients/sectors to reduce cross-application activity correlation. Applications should not assume sub is identical across all clients.

## 10. Access Token and UserInfo

The ID token and access token serve two different recipients:

| Attribute | ID token | Access token |
|---|---|---|
| Intended for | OIDC client / RP | Resource server or authorized endpoint |
| Purpose | Proves authentication result and subject | Authorizes API access within granted scope |
| Audience | Client ID | Target API/resource |
| Usage | Verify and establish the application session | Send to an API with the matching audience, usually via Authorization: Bearer |
| Do not use to | Call APIs instead of an access token | Replace an ID token to establish OIDC login |

Do not send an ID token to an API instead of an access token. Do not use an access token as proof of login merely because it contains a sub claim. The resource server must validate the access token per API policy; the OIDC client must validate the ID token per OIDC.

### 10.1. Calling the UserInfo Endpoint

If claims beyond those contained in the ID token are needed, the client may call the UserInfo endpoint with the access token:

    GET /userinfo
    Authorization: Bearer ACCESS_TOKEN

The UserInfo response contains claims about the user per scope and OP policy. The client must ensure the response belongs to the exact subject of the login session. The **sub** claim in the UserInfo response must match the sub in the verified ID token; if it does not match, the client must not merge UserInfo data into the current account.

Do not send the access token to an arbitrary UserInfo endpoint. The endpoint must be obtained from the verified issuer's metadata, use TLS, and be validated against endpoint policies.

## 11. From OIDC Authentication to Application Session

OIDC completes when the client verifies the ID token. The application can then create its own session to serve subsequent requests.

For backend web apps:

- The backend generates a new session identifier after successful authentication to mitigate session fixation.
- Session cookies should use Secure, HttpOnly, and SameSite appropriate to the response mode and application flow.
- Do not place ID tokens, access tokens, refresh tokens, or client secrets in unprotected cookies or URLs.
- Store tokens server-side if the architecture requires the backend to call APIs; restrict access to the token store.
- Rotate the session on privilege changes or account switches.

For SPAs:

- An SPA is a public client and has no client secret.
- Use authorization code with PKCE.
- Minimize token lifetime in JavaScript; evaluate a BFF if tokens need to be kept server-side.
- Protect against XSS, insecure dependencies, and callback flaws because same-origin scripts can access session data.

For mobile/native apps:

- Use the system browser and authorization code with PKCE.
- Store tokens in the operating system's appropriate secure storage.
- Bind the callback to the application and transaction; do not use an embedded webview to collect passwords.

Application logout, OP logout, and token revocation are separate operations. Deleting the application session cookie does not automatically revoke refresh tokens or all issued access tokens. The design should explicitly define logout scope, token lifetimes, and revocation procedures.

## 12. Authentication Parameters and Session Requirements

OIDC provides parameters for clients to describe authentication requirements:

| Parameter | Purpose | Notes |
|---|---|---|
| prompt=login | Asks the OP to re-authenticate the user | Does not itself prove stronger authentication |
| prompt=none | Requests non-interactive processing | OP may return login_required or interaction_required |
| prompt=consent | Requests consent per OP rules | User can still deny |
| max_age | Limits the age of the authentication event | Verify auth_time in the ID token |
| login_hint | Account hint | Not proof of identity |
| acr_values | Requests an Authentication Context Class Reference | Only use OP-supported values and verify the result |
| claims | Requests specific claims or claim requirements | Must handle cases where claims are not granted |

If the client requires re-authentication for sensitive operations, define a clear policy: max_age, required acr level, handling when the OP cannot satisfy it, and user notifications. Do not rely solely on the user having just returned from the OP to conclude the new authentication meets the desired strength.

## 13. Common Errors and Risks

| Error/Risk | Consequence | Mitigation |
|---|---|---|
| Missing openid scope | Flow is only OAuth; no OIDC/ID token guarantees | Send openid scope and validate ID token |
| Using access token as ID token | API credential misinterpreted as identity | Separate audience and purpose; verify ID token |
| Skipping ID token signature check | Forged tokens can create login sessions | Verify signature using trusted issuer's JWKS |
| Skipping iss/aud checks | Accepting tokens from another issuer or client | Match issuer and audience exactly |
| Ignoring nonce | ID token from another transaction can be replayed/swapped | Generate unique nonce and verify in ID token |
| Ignoring state | Forged callback or login CSRF | Generate random state and verify against transaction |
| Omitting PKCE | Intercepted code can be exchanged | Authorization code with PKCE S256 |
| Overly broad redirect URI | Code may be redirected to unintended hosts | Register exact callbacks, avoid open redirects |
| Not checking sub in UserInfo | Merging another subject's data into current session | UserInfo sub must match ID token sub |
| Trusting email as unique identifier | Account mislinking or takeover when email changes/recycles | Use issuer + sub; check email_verified per policy |
| Not handling partial scope/consent | App assumes ungranted claims or permissions exist | Check actual granted scopes and present claims |
| Token exposure in URLs/logs | Credentials harvested and replayed | Do not log tokens; use back-channel and secure storage |
| Logout only clears cookies | Server-side tokens may remain valid | Define separate logout, revocation, and token expiry |

## 14. OIDC Authorization Code Flow Implementation Checklist

- [ ] Issuer/OP comes from verified configuration or discovery.
- [ ] Client has registered exact redirect URIs and response type code.
- [ ] Authorization request includes the openid scope.
- [ ] profile, email, address, phone, or offline_access are requested only when needed by functionality.
- [ ] State, nonce, and PKCE verifier are generated per transaction using a CSPRNG.
- [ ] PKCE uses S256; verifier never appears in the authorization URL.
- [ ] Callback validates state and transaction before exchanging the code.
- [ ] Callback is bound to the selected issuer; mix-up mitigations are in place when supporting multiple OPs.
- [ ] Token request uses the exact code, redirect URI, and verifier; confidential client authenticates using its registered method.
- [ ] Authorization code is single-use and the token endpoint rejects codes with mismatched client/redirect/verifier.
- [ ] ID token is verified for signature, algorithm, iss, aud, azp, exp, iat, nonce, and auth_time when required.
- [ ] issuer + sub is used as the linking identifier; email is not used as the sole account key.
- [ ] UserInfo is called with an access token against the trusted endpoint; sub must match the ID token.
- [ ] Access token is sent only to APIs with the matching audience; ID token is never used instead of an access token.
- [ ] Application session is created and rotated securely; tokens are protected at rest and in transit.
- [ ] Refresh tokens are issued/stored only when needed, with rotation, reuse detection, and revocation policies.
- [ ] Error handling covers access_denied, login_required, consent_required, invalid_grant, and token validation failure.

## 15. Practice Exercises

1. An application sends scopes profile and email but omits openid. Explain why that request is not an OIDC Authorization Code Flow and fix the authorization request.
2. A client requests openid profile email. Identify which scope activates OIDC and which claims may be returned.
3. An ID token has a valid signature, but aud only contains the client_id of another application. Explain why the current RP must reject it.
4. The client sent nonce A but received an ID token containing nonce B. Identify the failed verification step and the safe action.
5. UserInfo returns a different sub than the ID token. Analyze the risk and how to handle it.
6. A user is already logged into the OP. Compare the behavior of prompt=none, prompt=login, and max_age.
7. An SPA wants to store long-lived refresh tokens in localStorage. Evaluate the XSS risk and propose an appropriate storage approach or BFF architecture.
8. A web app deletes its cookie on logout without revoking the refresh token. Explain why logout may not terminate the full credential lifecycle.

## 16. Key Terms to Remember

| Term | Meaning |
|---|---|
| OpenID Connect (OIDC) | Identity authentication layer on top of OAuth 2.0 |
| OpenID Provider (OP) | Authorization server providing OIDC authentication |
| Relying Party (RP) | Client consuming authentication results from an OP |
| scope openid | Mandatory scope to activate OIDC |
| Authorization Code Flow | Flow returning a code via the browser and exchanging it for tokens at the token endpoint |
| ID token | JWT carrying authentication claims intended for the client |
| Access token | Credential intended for the resource server/API |
| UserInfo | Endpoint returning additional user claims using an access token |
| sub | Subject identifier within the issuer's scope |
| nonce | Value binding an ID token to an authentication request |
| auth_time | Time when the OP authenticated the user |
| acr / amr | Authentication context and authentication method information |
| prompt | Hint for how the OP should interact with the user |
| offline_access | Scope related to requesting a refresh token and access when the user is not present |

The OIDC Authorization Code Flow starts with the openid scope, but login is only accepted after the client receives and verifies the ID token for the right issuer, audience, signature, expiration, and nonce. Only then does the application establish its own session; the access token continues to be used for APIs according to the granted audience and permissions.
