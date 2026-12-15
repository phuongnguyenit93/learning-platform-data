# Boundaries Between JWT Verification and Full Protocol Enforcement

## 1. Why Does Verifying a JWT Not Equal Enforcing OAuth/OIDC Properly?

A system can verify a JWT signature successfully yet still implement OAuth 2.0 or OpenID Connect (OIDC) incorrectly. The reason is that **JWT is a token format**, whereas OAuth/OIDC are protocols governing how clients request access, how authorization servers authenticate and issue tokens, how clients handle responses, and how resource servers consume tokens.

JWT verification typically focuses on a token that has already been issued: structure, signature or encryption, keys, issuer, audience, timing, and claims. Full OAuth/OIDC enforcement must also verify the entire context that led to that token:

- Which client sent the request and how was it registered?
- Did the user authenticate and grant consent following the proper flow?
- Are the redirect URI, response type, grant type, and scope valid?
- Is the authorization code bound to the client, redirect URI, and PKCE challenge?
- Does the issued token match the approved resource, audience, token type, and permissions?
- If using OIDC, is the ID Token bound to the exact login session and authentication request of the client?

For example, an ID Token with a valid signature, correct issuer, and unexpired lifetime still cannot be automatically used as an access token to call an API. It was issued to an OIDC client to convey a user authentication result. An API requires an access token with the right audience and resource server profile.

**Token validation answers whether a token is trustworthy under a profile; protocol enforcement answers whether the entire request/response exchange and token usage obey OAuth/OIDC rules.**

## 2. Distinguishing the JWT Format from OAuth 2.0 and OIDC Protocols

### 2.1. JWT Is an Information Representation Format

JWT defines how to represent a set of claims in JSON, typically transmitted via Compact Serialization. A JWT can be protected using:

- JWS: provides integrity and key-based signing origin authentication.
- JWE: provides confidentiality and content protection via encryption.
- Nested JWT: combines multiple JWS/JWE layers in a defined structure.

JWT does not itself define how users log in, how clients request permissions, how authorization servers handle consent, or how an API makes resource authorization decisions.

### 2.2. OAuth 2.0 Is an Authorization Framework

OAuth 2.0 defines core authorization roles and flows:

| Role | Responsibility |
| --- | --- |
| Resource Owner | Entity capable of granting access to a resource; typically a user |
| Client | Application requesting access on behalf of the resource owner or itself |
| Authorization Server | Authenticates/evaluates requests and issues authorization grants or access tokens |
| Resource Server | Protects resources and validates access tokens before serving requests |

OAuth 2.0 does not require access tokens to be JWTs. An access token can be an opaque string, a JWT, or another format agreed upon by the authorization server and resource server. Resource servers must not assume every access token can be Base64URL-decoded into a Claims Set.

### 2.3. OIDC Adds an Identity Authentication Layer

OpenID Connect builds on OAuth 2.0 and adds a user authentication protocol. OIDC defines the ID Token, UserInfo Endpoint, identity scopes/claims, how authentication results bind to the client, and dedicated validation rules.

| Component | Primary Purpose |
| --- | --- |
| OAuth access token | Enables the client to call a resource server within granted scope |
| OIDC ID Token | Conveys authentication results and identity claims to the client |
| UserInfo response | Provides claims about the user to a client holding an appropriate access token |

An OIDC ID Token is a JWT per OIDC Core. An OAuth access token is not necessarily a JWT. The two token types have distinct purposes, audiences, and validation rules.

## 3. A JWT Can Appear in Multiple Positions in OAuth/OIDC

Do not assume a string is an access token merely because it looks like a JWT. JWTs can serve in multiple roles:

| Position | Example | Recipient/Verifier |
| --- | --- | --- |
| OIDC ID Token | User authentication result | OIDC Client |
| JWT Access Token | Access token following a JWT profile | Resource Server |
| Client Authentication | JWT client assertion at the token endpoint | Authorization Server |
| Token Exchange | Subject token or actor token per RFC 8693 | Authorization Server |
| Request Object | Signed or encrypted OIDC request parameters | OpenID Provider |
| Logout Token | Logout notification token per OIDC Back-Channel Logout | Receiving RP/client |

Each position has its own profile and validation rules. A valid signature on one JWT does not permit using that token in a different position. For instance, a client assertion issued to authenticate a client at the token endpoint is not an access token for calling APIs.

## 4. Two Validation Layers That Must Be Kept Separate

### 4.1. Protocol and Transaction Layer

This layer checks whether requests/responses comply with OAuth/OIDC:

- Is the Client ID valid and permitted to use the grant/response type?
- Does the Redirect URI match the registered URI per protocol rules?
- Are scope, resource, and authorization details permitted?
- Are `state`, `nonce`, and PKCE bound to the exact transaction?
- Is the authorization code still valid, single-use, and bound to the right client?
- Does the token endpoint authenticate the client per its registered method?
- Is the token response properly formatted and containing required fields?

### 4.2. Token and Claims Layer

This layer validates the received token:

- Format, signature/encryption, and algorithm.
- Verification key bound to the issuer.
- Issuer, audience, token type, and profile.
- Lifetime and mandatory claims.
- Data types, semantics, and inter-claim constraints.
- Scope/entitlements required by the resource server.

The two layers are related yet do not replace each other. A token can pass token validation while the transaction that issued it was flawed. Conversely, a valid authorization flow does not allow the resource server to skip access token validation.

## 5. Authorization Code Flow: Protocol Protecting Token Issuance

The Authorization Code Flow is a standard flow for web and native apps. Conceptually:

~~~text
Client
  |
  | 1. Authorization Request
  |    client_id, redirect_uri, response_type=code
  |    scope, state, code_challenge
  v
Authorization Server
  |
  | 2. User authentication, consent, and policy
  |
  | 3. Redirect with authorization code + state
  v
Client callback
  |
  | 4. Verify state, send code + code_verifier
  |    and client authentication if required
  v
Token Endpoint
  |
  | 5. Verify code, client, redirect_uri, PKCE
  |    and issuance conditions
  v
Access Token (+ ID Token if OIDC)
~~~

The signature of the JWT issued in the final step cannot substitute for checks in earlier steps.

### 5.1. Client and Redirect URI

The authorization server must identify the client based on registration and policy. Client ID is a public identifier of the client, not proof of confidential client authentication.

Redirect URIs must be validated per the authorization server's registration rules. Avoid prefix matching, broad wildcards, or loose matching that lets attackers divert authorization responses to endpoints they control. Native apps have standardized exceptions for loopback redirect URIs; enforce the rules specific to the client type rather than enabling broad wildcards globally.

The client must not use an arbitrary redirect URI taken from an incoming request as a callback target without matching against registered configuration.

### 5.2. `state` Binds the Authorization Response

The client typically generates an unpredictable `state` value, stores it bound to the login transaction, and sends it in the authorization request. Upon receiving the callback, the client must match `state` against the pending transaction before processing the authorization response.

`state` enables request/response correlation and protects against CSRF in the authorization flow. Never accept an arbitrary `state` simply because the callback contains the field. `state` must be generated, stored, checked, and expired per specific transaction.

In some designs, PKCE can provide CSRF protection when implemented according to current OAuth security guidance. Nevertheless, `state` remains useful for transaction correlation and application state restoration. The roles of `state` and PKCE must be clearly defined rather than skipping response correlation checks.

### 5.3. PKCE Binds the Authorization Code to the Initiating Client

The client generates a random `code_verifier`, computes `code_challenge` using a supported method (typically `S256`), and sends the challenge in the authorization request. When exchanging the code for tokens, the client sends the verifier. The authorization server verifies whether the verifier matches the challenge stored with the authorization code.

PKCE mitigates the risk of an attacker intercepting or injecting an authorization code and redeeming it for tokens. The authorization server must bind the code to the exact transaction's code challenge and reject verifiers from other transactions.

Do not use `plain` when `S256` can be used. Do not reuse verifiers across transactions. PKCE is not a JWT signature; it protects the authorization code exchange itself.

### 5.4. Authorization Codes Must Be Bound and Single-Use

An authorization code must:

- Have a short lifetime.
- Be used only once.
- Be bound to the requesting client.
- Be bound to the transaction's redirect URI.
- Be bound to the PKCE challenge if PKCE is used/required.
- Never be redeemable by another client or for an arbitrary audience.

If a code has already been used, expired, or mismatches client/redirect URI/verifier, the token endpoint must reject it. Signing a valid access token afterward cannot undo a flaw during code redemption.

### 5.5. Preventing Authorization-Server Mix-Up

A client may integrate with multiple authorization servers. If the client does not identify which issuer produced a response, an attacker can trick the client into sending an authorization code or token to the wrong token endpoint. The final token's signature does not protect the client from talking to the wrong server during exchange.

When supporting multiple authorization servers, the client must bind each transaction to its expected issuer and verify the issuer in the authorization response. The issuer identification parameter in the authorization response per RFC 9207 can be used; the client must match that value against the issuer selected when initiating the transaction. Another option per security guidance is using distinct redirect URIs per authorization server. Never infer the issuer solely from unverified callback data or from a token received later.

## 6. The Token Endpoint Also Has Dedicated Rules

The token endpoint is not just a JWT minting service. It must validate grant types and authenticate clients per configuration.

### 6.1. Client Authentication

Authentication methods depend on client type and registration, such as client secret, `private_key_jwt`, mutual TLS, or other supported mechanisms. Public clients cannot protect a client secret embedded in distributed user applications; never treat a `client_id` value as a secret.

If using a JWT client assertion, the assertion has its own profile. The authorization server must verify issuer/subject bound to the client, token endpoint audience, short lifetime, assertion identifier, and replay protection per specification. Never accept any arbitrarily signed JWT as a client assertion.

### 6.2. Grant Type and Granted Permissions

The token endpoint must validate the grant and its preconditions:

- Is the authorization code valid and unused?
- Does the refresh token belong to the client/session and remain permitted?
- Are client credentials authorized for that client?
- Have device authorization or other grants completed properly?
- Are requested scopes/resources within permitted bounds?

Do not blindly copy client-requested scopes into the token. The authorization server must compute granted permissions from the grant, consent, and policy. The token reflects granted permissions, not merely what the client asked for.

### 6.3. Token Response

The client must process the token response according to the protocol:

- Check HTTP status and OAuth errors.
- Read `access_token`, `token_type`, `expires_in`, and profile-defined fields.
- If OIDC, validate and verify the ID Token per OIDC Core.
- Protect tokens in memory/storage and keep them out of URLs/logs.
- Do not assume `access_token` is a JWT unless the authorization server commits to that format/profile.

A successful HTTP response does not allow the client to skip ID Token checks. Likewise, if the response reports an error, the client must not fall back to old tokens or unverified callback data as if the transaction succeeded.

## 7. OIDC: ID Tokens Have Specific Validation Rules

An OIDC ID Token is a JWT carrying authentication claims. The client must verify it per OIDC Core rather than calling a generic signature verifier.

Core checks include:

| Component | Validation Rule |
| --- | --- |
| Signature | Verify using the configured algorithm and trusted OpenID Provider keys/metadata |
| `iss` | Must match the exact issuer trusted/discovered by the client |
| `aud` | Must contain the `client_id` of the client performing the authentication request |
| `azp` | If present, must verify appropriate authorized party; with multiple audiences, client should check `azp` per OIDC Core |
| `exp` | ID Token has not expired per timing rules |
| `iat` | Issued-at time is reasonable per policy |
| `nonce` | If request sent a nonce, ID Token must contain matching nonce and client must compare |
| `auth_time` | Must be present and checked when request includes `max_age` |
| Hash claims | `c_hash`/`at_hash` checked when present and required by corresponding flow/profile conditions |

OIDC Core defines additional rules depending on the flow and request parameters. This table highlights key points and does not replace reading the exact deployed profile/flow specification.

### 7.1. Issuer and Discovery Metadata

Clients can use OpenID Provider Discovery to retrieve metadata such as issuer, authorization endpoint, token endpoint, UserInfo endpoint, JWKS URI, and supported methods. Metadata must come from a trusted source, and `issuer` inside metadata must match the issuer the client intends to use.

Never extract an arbitrary discovery URL or JWKS URI from an unverified ID Token. Never trust an issuer merely because a token declares a plausible-looking URL. Discovery is a controlled endpoint configuration/discovery mechanism, not a way to trust token-supplied data.

### 7.2. The Audience of an ID Token Is the Client

In an ID Token, `aud` identifies the client or clients for which the ID Token was issued. In an access token, `aud` identifies the resource server. Thus, the same `aud` claim carries different recipient semantics depending on token type and profile.

If an ID Token's audience does not contain the processing client's `client_id`, the client must reject it. Never use API audience rules to validate an ID Token, nor use ID Token audience rules for an access token.

### 7.3. Nonce Binds the ID Token to the Authentication Request

OIDC `nonce` enables the client to bind a received ID Token to the authentication request it sent. When a client sends `nonce`, it must verify that the value in the ID Token exactly matches the nonce stored for that transaction.

Nonces must be unpredictable, bound to the right session/transaction, and lifecycle-managed. Checking only signature or `iss`/`aud` while skipping `nonce` in a flow requiring it forfeits a protection layer against replay/response injection.

### 7.4. Do Not Use ID Tokens as Bearer Credentials for APIs

An ID Token is for the OIDC client to confirm login result and subject. It does not grant permission to call resource servers. APIs require an access token with the right audience and corresponding scope/entitlements.

If an API accepts an ID Token as an access token, it conflates audience, token type, purpose, and claim interpretation. This is a form of cross-JWT confusion.

## 8. Resource Server: Validating Access Tokens per Contract

A resource server must verify that the access token was issued for it and is permitted under OAuth policy.

If the access token is a JWT per RFC 9068, the resource server must enforce the JWT access token profile, including token type and mandatory claims per the RFC/profile. For instance, the profile uses `typ` set to `at+jwt`, checks issuer, audience, lifetime, and claims such as `client_id`, `jti`, `iat`, `exp`, plus `sub`/`scope` per profile rules.

If the authorization server issues opaque access tokens, the resource server must not try to parse them as JWTs. It can use token introspection per RFC 7662 or another system-defined validation mechanism.

Whether the token is JWT or opaque, the resource server needs to:

1. Identify accepted token types/profiles.
2. Verify issuer/authorization server and token state per architecture.
3. Verify matching audience/resource.
4. Check lifetime, scope, and entitlements.
5. Check permissions on the specific resource, such as tenant and ownership.
6. Enforce revocation policy or current status when needed.

## 9. Scenarios Where the JWT Is Valid Yet Protocol or Context Is Wrong

| Scenario | Why Is Signature Not Enough? | Missing Check |
| --- | --- | --- |
| ID Token sent to an API | Token was issued for an OIDC client | Token type/profile and resource server audience |
| Access token for API A sent to API B | Issuer may match, yet resource is wrong | `aud` and resource binding |
| Client uses unregistered redirect URI | JWT has no bearing on authorization response validity | Redirect URI validation |
| Authorization response has wrong `state` | Subsequent token may still be properly signed | Binding response to client request/session |
| Authorization code intercepted and re-redeemed | Output token can have a valid signature | Single-use code, client binding, redirect URI, PKCE |
| PKCE verifier mismatch | Code redemption is not from initiating client | Code challenge/verifier validation |
| Client requests scope exceeding permissions | Token could be signed if issuer over-granted | Grant, consent, and authorization policy |
| Client assertion JWT uses wrong audience | Assertion signature might be valid | Assertion profile and token endpoint audience |
| ID Token has mismatched `nonce` | Signature valid yet unbound to current request | Nonce validation |
| Valid issuer but expired token | Signatures do not expire automatically with time | `exp`, `nbf`, token age policy |
| UserInfo returns different `sub` than ID Token | Response may be valid at HTTP layer | Subject matching per OIDC |

## 10. Example: Two Properly Signed Tokens, Only One Fits the API

Suppose an OpenID Provider issues an ID Token to a client:

~~~json
{
  "iss": "https://login.example.org",
  "sub": "user_42",
  "aud": "web-client-123",
  "exp": 1893456900,
  "iat": 1893456000,
  "nonce": "n-0S6_WzA2Mj"
}
~~~

And an access token for the orders API:

~~~json
{
  "iss": "https://login.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "iat": 1893456000,
  "scope": "orders:read"
}
~~~

Suppose both are validly signed:

| Consumer | ID Token | Access Token |
| --- | --- | --- |
| OIDC Client | Can verify to complete login if OIDC checks pass | Does not replace ID Token in the login protocol |
| Orders API | Rejects due to wrong token type/audience | Can accept if profile validation and authorization pass |

The API must not treat the ID Token as an access token merely because they share the same issuer and subject. Nor may the client use the access token as substitute proof for the ID Token to complete OIDC authentication.

## 11. End-to-End Validation Flow by Role

### 11.1. OIDC Client

~~~text
Create authentication request
  |
  +--> client_id / redirect_uri / response_type
  +--> scope includes openid
  +--> state / nonce (per flow)
  +--> PKCE code_challenge
  |
  v
Send user to Authorization Endpoint
  |
  v
Receive callback
  |
  +--> Match state
  +--> Handle authorization error or code
  |
  v
Send code + code_verifier to Token Endpoint
  |
  v
Receive token response
  |
  +--> Validate ID Token per OIDC Core
  +--> Check iss, aud, exp, iat, nonce, ...
  +--> Store application session safely
  |
  v
Login complete
~~~

### 11.2. Resource Server

~~~text
Receive API request + access token
  |
  v
Identify accepted profile and trusted issuer
  |
  v
Verify signature or introspection
  |
  v
Check token type, iss, aud, exp, nbf
  |
  v
Check claims, scope, client/subject
  |
  v
Check tenant, ownership, and resource policy
  |
  v
Allow or deny request
~~~

Client and resource server have distinct responsibilities. The client validates login responses and ID Tokens per OIDC; the resource server validates access tokens per the API protection contract. Do not transfer one party's validator directly to the other without accounting for the profile.

## 12. Handling Errors and Responses at the Right Layer

Distinguishing protocol errors from token errors and authorization errors ensures proper handling:

| Error Layer | Example | Handling Direction |
| --- | --- | --- |
| Authorization request | Invalid `redirect_uri`, client not allowed to use response type | Authorization Server rejects request per OAuth |
| Authorization response | `state` mismatch, response does not match pending transaction | Client does not complete login; terminates transaction safely |
| Token endpoint | Expired/used code, bad PKCE, client authentication failure | Return standard OAuth error; do not issue token |
| ID Token validation | Wrong issuer/audience/nonce/timing/signature | OIDC Client rejects authentication result |
| Access token validation | Wrong signature, issuer, audience, profile, or timing | Resource Server rejects token |
| Authorization | Valid token, but missing scope or no permission on resource | Deny operation per policy |
| Dependency failure | Introspection or policy service unavailable | Handle per approved fail-closed/fallback behavior |

Do not return identical errors for every case when the protocol requires differentiation. For instance, the OAuth token endpoint has standard error codes; resource servers follow Bearer Token rules in RFC 6750; OIDC clients handle authentication failures per protocol and application policy.

## 13. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Verifying only ID Token signature | Misses issuer, audience, nonce, and authentication request bindings | Apply full OIDC ID Token Validation |
| Using ID Token to call APIs | Wrong purpose and audience | API accepts only profile-compliant access tokens |
| Assuming access tokens are always JWTs | Rejects valid opaque tokens or mis-parses them | Follow token contract; use introspection when needed |
| Not validating redirect URI | Authorization codes can be redirected | Strictly register and match redirect URIs |
| Not checking `state` | Can process responses outside current transaction | Bind `state` to pending session and request |
| Omitting PKCE or skipping verifier check | Intercepted/injected authorization codes can be redeemed | Use PKCE `S256` and validate at token endpoint |
| Not binding code to client | Code can be redeemed by another client | Enforce client binding and single-use |
| Accepting any scope requested by client | Grants permissions beyond consent/policy | Compute granted scope at authorization server |
| Trusting token-supplied issuer/JWKS URLs | Verification could use attacker-controlled keys | Use configured, trusted issuers and metadata |
| Ignoring token type | Cross-JWT confusion | Separate access tokens, ID Tokens, assertions, and specialized tokens |
| Sharing one validator between client and resource server | Omits role-specific conditions | Apply the corresponding profile for each consumer |
| Not verifying UserInfo subject | Merges wrong user's information | Match `sub` against verified ID Token |

## 14. Checklist for Checking Protocol and JWT Boundaries

### Authorization Server

- Client is registered and grant/response types are permitted.
- Redirect URI is validated per rules.
- User, client, consent, and policy are verified.
- PKCE challenge is stored and verified during code redemption.
- Authorization codes are short-lived, single-use, and bound to client/redirect URI.
- Requested scope/resource is resolved into actual granted permissions.
- Tokens are generated with the proper profile and audience.
- Signing keys, algorithms, and metadata are managed securely.

### OIDC Client

- Uses trusted issuers and discovery metadata.
- Generates and validates `state` per transaction.
- Uses PKCE appropriate to client/flow.
- Verifies ID Token signature and all OIDC Core conditions.
- Checks issuer, audience, authorized party when applicable, timing, `nonce`, and `auth_time` when required.
- Does not use ID Tokens as access tokens.
- If calling UserInfo, verifies `sub` matches the `sub` verified in the ID Token.

### Resource Server

- Defines accepted access token profiles.
- Does not assume access tokens are always JWTs.
- Validates issuer, audience, token type, lifetime, and schema.
- Uses introspection or central state if required by architecture.
- Checks scope/entitlements and resource-level permissions.
- Never accepts ID Tokens, client assertions, or tokens from other APIs as access tokens.

## 15. Self-Check Scenario

A web application uses the OIDC Authorization Code Flow. The client receives an ID Token with a valid signature, correct issuer, and unexpired `exp`. However, the ID Token has audience `mobile-client-456`, whereas the current client has `client_id` `web-client-123`. The token also lacks the `nonce` sent in the authorization request.

**Question 1:** Can the client consider login successful solely because the signature is valid?

**Answer:** No. The audience does not include the current client, so the ID Token was not issued for this client. The nonce also does not match the authentication request. The client must reject the ID Token and not create a login session from it.

**Question 2:** If the client sends that ID Token to the orders API, can the API verify the signature and accept it?

**Answer:** No. The API needs an access token issued for the API's audience with appropriate scope/entitlements. An ID Token is intended for the OIDC client.

**Question 3:** If the access token is an opaque string, can the resource server reject it because it cannot parse a JWT?

**Answer:** Not if the contract permits opaque access tokens. The resource server must use the designed validation mechanism, such as introspection, instead of assuming every access token is a JWT.

## 16. Key Takeaways

JWT is a token format; OAuth 2.0 is an authorization framework; OIDC adds a user identity authentication protocol. Each role and each token type has its own validation boundaries. Signature verification is only one part of token validation, while proper protocol enforcement requires checking requests, responses, clients, redirect URIs, `state`, PKCE, grants, consent, scopes, resources, and flow constraints.

OIDC Clients must validate ID Tokens per OIDC Core; Resource Servers must validate access tokens per the API profile. Never swap the two token types. **A token may only be used when it is both valid under its own profile and appears in the exact transaction, role, and context permitted by the protocol.**

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, authorization endpoint, token endpoint, and grants.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access token usage at resource servers.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): code verifier and code challenge.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): authorization server discovery metadata.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): resource server token status lookup.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange and subject/actor context.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer identification in authorization responses and mix-up prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): authentication requests, ID Tokens, and OIDC validation rules.
