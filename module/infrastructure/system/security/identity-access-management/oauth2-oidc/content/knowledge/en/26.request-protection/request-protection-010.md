# Do Not Assume Extensions Remove the Need for Basic Checks

OAuth 2.0 is designed with extension points so systems can add ways to represent authorization requests, authenticate clients, bind tokens to senders, or express fine-grained permissions. Extensions such as JWT-Secured Authorization Request (JAR), Pushed Authorization Requests (PAR), Rich Authorization Requests (RAR), Demonstrating Proof of Possession (DPoP), mutual TLS (mTLS), and Token Exchange solve distinct problems. They can improve integrity, reduce front-channel data exposure, bind tokens to keys, or express more specific permissions.

However, **extensions cover only part of the security model**. A signed request can still contain an unregistered redirect URI; a request pushed via PAR can still request overly broad scopes; DPoP does not replace issuer and audience verification; mTLS does not automatically prove the user has rights on a resource; token exchange is not a privilege-escalation mechanism. The Authorization Server (AS), client, and Resource Server (RS) must still execute foundational OAuth/OIDC checks.

This lesson sits within general OAuth 2.0 and OpenID Connect (OIDC), applying across web, SPA, native apps, APIs, gateways, and workloads. The content does not depend on Java, Spring, or Spring Security. The goal is to understand which boundary each extension protects, its limitations, and the checks that must be maintained throughout the request lifecycle.

## 1. Principle: Extensions Do Not Replace Security Foundations

An extension can make requests harder to alter, credentials harder to replay, or permissions clearer to describe. Yet the system must still answer fundamental questions:

1. Which client is sending the request, and is that client registered/allowed to use this endpoint?
2. Did the request reach the exact trusted issuer/authorization server?
3. Does the redirect URI exactly match a registered URI?
4. Is the authorization transaction linked to the right browser session/client transaction using state, PKCE, and nonce where applicable?
5. Are response type, response mode, grant, scope, and resource allowed for this client?
6. Did the user or administrator approve the right permissions and right data/actions?
7. Does the issued token have the right issuer, audience, expiration, token type, and sender constraint?
8. Does the RS verify the token and enforce policy on the specific resource/action?
9. Is the request protected against replay, downgrade, parameter pollution, and error-handling bugs?
10. Does the system have proper auditing, rate limiting, error handling, and revocation capability?

No single extension automatically answers all of these questions. You must clarify what each extension protects, which component is responsible for verification, and which checks still need to run.

### 1.1. Protection Layers in an Authorization Request

| Layer | Example Checks | Goal |
| --- | --- | --- |
| Transport | HTTPS, certificate validation, HSTS on web endpoints | Protect data in transit and authenticate endpoints. |
| Client identity | client registration, client authentication, redirect URI binding | Identify the client and permitted configuration. |
| Browser transaction | state, PKCE, OIDC nonce | Link request and callback, mitigate code interception and response injection/replay. |
| Request integrity | JAR signature, PAR request_uri | Protect authorization request content and reduce front-channel parameter exposure. |
| Authorization semantics | response_type, scope, resource, authorization_details, consent | Limit requested/granted permissions. |
| Token protection | DPoP, mTLS, access token lifetime | Bind tokens to the sender and reduce replay. |
| Resource enforcement | issuer, audience, signature/introspection, scope, policy | Accept only valid tokens and authorized permissions. |
| Operations | audit, rate limit, key rotation, revocation, alerting | Detect and handle anomalies. |

## 2. Foundational OAuth/OIDC Checks

Before adding extensions, the system needs a sound baseline configuration.

### 2.1. Trusting Issuers and Endpoints

- Clients obtain authorization endpoints, token endpoints, JWKS URIs, and other endpoints from metadata of a configured/trusted issuer.
- Never take issuers or endpoints from arbitrary user-supplied parameters.
- Match issuers strictly; never strip paths, schemes, or trailing slashes if the profile requires exact matching.
- Use HTTPS exclusively in production environments.
- Govern changes to metadata, JWKS, and signing keys; never automatically trust a new issuer merely because a response is well-formed.
- With multiple issuers, maintain separate configurations and bind transactions to the exact issuer to prevent authorization server mix-up.

### 2.2. Client Registration and Redirect URIs

The AS must identify the client via client_id and registration configuration. Redirect URIs must be matched according to the AS's registration rules; for web clients, use exact matching rather than prefixes, arbitrary wildcards, or uncontrolled domain suffixes.

Never accept a redirect URI merely because it shares a domain if the application has an open redirect. A registered URI leading to a user-controlled forwarding endpoint can still cause authorization codes/tokens to be forwarded to the wrong destination.

### 2.3. State, PKCE, and OIDC Nonce

- State links the authorization response to the client-initiated transaction and mitigates CSRF/response injection on the authorization redirect.
- PKCE binds the authorization code to the client's code_verifier, stopping a party that obtains only the code from exchanging it for tokens.
- OIDC nonce links the received ID token to a specific authentication request, helping detect ID token replay/injection.

These three values have distinct roles. Never drop state simply because PKCE is enabled, and never drop nonce when an OIDC flow requires nonce verification. The client must store and match them against the right transaction, never accepting a callback merely because a code is present.

### 2.4. Permission and Token Validation

The AS must check response_type, grant, scope, resource, client policy, consent, and issuance conditions. The RS must verify the access token per profile: issuer, audience, signature or active status, expiration, token type, and sender constraint if present. Only then does the RS check scope, role, tenant, ownership, and business policy.

## 3. JAR: JWT-Secured Authorization Request

JAR is described in RFC 9101. Instead of sending all authorization parameters directly as query/form parameters, the client can wrap the request in a JWT Request Object. The Request Object is signed to protect integrity and origin; it may be encrypted per profile and policy to protect confidentiality.

JAR is useful when requests have many parameters, require signatures, need reduced front-channel tampering risk, or require a verifiable request format.

### 3.1. What Does JAR Protect?

- Signatures help the AS detect Request Object tampering after signing.
- The AS can verify the Request Object was signed by a registered client/key.
- Request Objects can be encrypted to protect sensitive parameters from front-channel observers if properly configured.
- Time claims and request identifiers can support lifetime bounds and replay detection when properly implemented.

JAR does not prove the user consented, does not replace redirect URI checks, does not authenticate the user, and does not decide business permissions at the RS.

### 3.2. Request Object Validation

The AS must verify at least:

- Valid signature under an allowed algorithm; the algorithm cannot be chosen arbitrarily by untrusted JWT data.
- Signing key belongs to the registered client or an AS-trusted key source.
- Client/request issuer and client-identifying claims match the client performing the authorization request.
- Audience targets the exact AS/authorization endpoint per JAR profile.
- Expiration, validity timestamps, and time bounds are valid.
- Request ID or jti is not replayed if profile/policy uses replay protection.
- redirect_uri, response_type, scope, resource, and other parameters comply with client registration and AS policy.
- No ambiguous conflicts between outer parameters and parameters inside the Request Object.

If a Request Object has a valid signature yet contains an unregistered redirect URI, the AS must still reject it. The signature confirms only who signed and whether content was altered; it does not make unauthorized content valid.

### 3.3. Avoiding Parameter Ambiguity

When both the Request Object and the outer authorization request contain parameters, the AS must enforce precedence rules per the configured JAR/profile. Never arbitrarily merge values from both places to synthesize a request the client did not sign.

For example, the signed Request Object contains:

~~~json
{
  "client_id": "portal-client",
  "redirect_uri": "https://app.example.com/callback",
  "response_type": "code",
  "scope": "openid profile"
}
~~~

If the outer query contains a different redirect_uri, the AS must not silently pick whichever is convenient. It must apply JAR rules, detect disallowed parameters, or reject the request per profile. The goal is preventing parameter pollution and preventing a client/attacker from partially altering a signed request.

### 3.4. JAR Does Not Replace PKCE, State, or Nonce

A signed Request Object does not mean the authorization code is automatically bound to the browser transaction. For public clients, PKCE remains necessary. The client still needs state to link the callback to the initiated request. If using OIDC, nonce still must be checked inside the ID token when sent in the request.

## 4. PAR: Pushed Authorization Requests

PAR is described in RFC 9126. The client sends authorization parameters directly to the AS's PAR endpoint over the back channel. The AS authenticates the client per configuration, validates the request, and returns a short-lived request_uri. The client then directs the browser to the authorization endpoint with this request_uri instead of carrying all authorization parameters across the front channel.

### 4.1. What Problems Does PAR Solve?

- Reduces authorization parameters appearing in URLs/browser history/referrers.
- Sends requests to the AS over a controlled server-to-server or client-to-AS channel.
- Enables the AS to authenticate the client and validate the request before the browser is redirected.
- Reduces parameter tampering risk on the front channel because the browser carries only the request_uri reference.

PAR does not protect client sessions on its own, does not replace PKCE, does not bypass redirect URI validation, and does not automatically grant permissions.

### 4.2. Checks at the PAR Endpoint

The AS needs to:

- Authenticate the client using its registered method if the client type requires authentication; public clients still must be identified and have appropriate policies applied.
- Verify client_id and bind the request to that client.
- Verify redirect_uri matches registration.
- Validate response_type, response_mode, scope, resource, prompt, max_age, and permitted parameters.
- Verify JAR signature if the request uses a Request Object.
- Generate an unpredictable request_uri with a short lifetime, bound to the accepted client/request.
- Handle request_uri per one-time or bounded-reuse policy appropriate to the profile.
- Never allow request_uri to become a long-lived, broadly scoped bearer reference.

### 4.3. request_uri Is Not a License to Skip Checks

The browser sends request_uri to the authorization endpoint. The AS must look up the exact stored request, confirm it is still valid, and verify it belongs to the right client. Never accept an expired, nonexistent, other-client, or policy-violating request_uri.

Once a PAR request is accepted, the AS must still perform user authentication, consent, and authorization policy checks. The RS must still verify tokens after issuance. "Pushing the request beforehand" only protects and standardizes the step of submitting the authorization request.

### 4.4. Combining PAR with JAR

PAR and JAR can be used together. JAR protects Request Object content with signing/encryption; PAR submits the request to the AS via a dedicated endpoint and returns request_uri. The two mechanisms complement each other but do not replace client checks, redirect URI validation, PKCE, state, nonce, consent, or token validation.

## 5. RAR: Rich Authorization Requests

RAR is described in RFC 9396. Rather than using only string-based scopes, clients can send structured authorization_details to describe finer-grained permissions or transactions. For example, a payment request can specify transaction type, source account, beneficiary, and amount limit.

### 5.1. Why Are Structured Permissions Needed?

A scope like payments.write can be too broad if the API needs to know what kind of payment the client wants to create, from which account, to which beneficiary, and up to what amount. Authorization details help the AS/RS understand detailed permission context and present clearer consent to the user.

Illustrative example:

~~~json
{
  "type": "payment_initiation",
  "instructedAmount": {
    "currency": "EUR",
    "amount": "125.00"
  },
  "creditorName": "Example Merchant",
  "creditorAccount": {
    "iban": "DE02120300000000202051"
  }
}
~~~

Actual schemas must follow the authorization_details type registered/agreed among client, AS, and RS. This example only illustrates representing transaction permissions, not a mandatory universal schema.

### 5.2. Validating authorization_details

The AS and RS need to:

- Verify that the type is supported and the client is allowed to request that type.
- Validate schema, data types, required fields, size limits, and allowed values.
- Bind authorization details to the appropriate resource/audience and client.
- Display consent clear enough for the user to understand the action, beneficiary, amount, or data scope.
- Store the exact approved content or a verifiable fingerprint/version.
- Enforce specific limits at the RS; never check only a coarse scope and ignore details.
- Reject invalid, unsupported, or out-of-policy fields.

### 5.3. RAR Does Not Replace Consent and Policy

A request with syntactically valid authorization_details can still be denied by the user or exceed limits. The AS must apply consent, risk policy, and client permissions. The RS must verify the actual transaction matches the granted details. Never treat structured JSON as proof of user approval.

## 6. Resource Indicators and Audience Restriction

RFC 8707 defines Resource Indicators for OAuth 2.0. A client can specify the target resource server intended to receive the access token. The AS uses this information to issue a token targeted at the appropriate resource per policy.

For example, a client needs a token for the orders API instead of one token usable across all APIs:

~~~text
resource=https://api.example.com/orders
~~~

Resource indicators help the AS understand which resource a token is requested for. Yet the RS still must check that the audience/resource claim or token introspection response matches that exact API. Never accept a token merely because the client sent a resource parameter in the authorization request.

### 6.1. Do Not Infer Audience from the Incoming Request

The RS must compare the token's audience against the configured resource server identifier. It must never substitute the audience with a host header, client-sent URL, or unverified resource parameter. If a token meant for API A is sent to API B, API B must reject it.

### 6.2. Resource Restriction Does Not Replace Scope

Audience/resource determines where a token is sent; scope/authorization details determine which permissions are granted within that target. A token with the right audience but insufficient scope must still be rejected per authorization policy. Conversely, an apparently matching scope does not make a wrong-audience token valid.

## 7. DPoP: Binding Tokens to Client Keys

DPoP is described in RFC 9449. It is an HTTP application-layer proof-of-possession mechanism: the client creates a DPoP proof JWT signed with a private key and attaches it to the request. The AS can bind the access token to the client's public key; the RS verifies proof and binding before accepting the token.

### 7.1. What Risks Does DPoP Reduce?

Stolen bearer tokens can typically be used by anyone holding the token. With DPoP-bound tokens, the token is bound to a key. An attacker who steals only the access token copy without the corresponding private key cannot easily use the token from another client.

DPoP does not encrypt request bodies, does not replace HTTPS, and does not stop all forms of XSS. If an attacker controls the client runtime and can ask the application to sign proofs with the key, the attacker can still execute requests within that context. Non-exportable keys reduce key extraction, though they do not necessarily prevent using the key as a signing oracle.

### 7.2. DPoP Proof Claims and Checks

A DPoP proof typically contains fields such as:

- htm: HTTP method of the request.
- htu: HTTP target URI per DPoP rules.
- iat: proof creation timestamp.
- jti: unique proof identifier to support replay detection.
- ath: hash of the access token when the proof is sent to the RS.
- nonce: nonce issued by the AS/RS if nonces are used.
- jwk in the protected header: public key used to verify the proof signature, per specification requirements.

The AS/RS must validate signature, method, URI, time, token binding, nonce, and replay per RFC 9449. Never accept proofs indefinitely or accept proofs made for another method/URI.

### 7.3. DPoP Does Not Replace Access Token Validation

The RS still must verify:

- The token was issued by a trusted issuer.
- Audience targets the RS.
- Token expiration and status are valid.
- Scope/authorization details suffice for the action.
- The DPoP proof is signed by the key matching the binding in the token.
- The proof matches the current request and has not been replayed.

DPoP proves only possession of the key bound to the token in the request; it does not prove the user is authorized to read a specific invoice or that the client has consent for a broader scope.

## 8. mTLS-Bound Access Tokens

RFC 8705 defines OAuth mutual TLS client authentication and certificate-bound access tokens. With mTLS, client and server validate TLS certificates per configuration. The AS can bind the access token to the client certificate; the RS verifies the request arrives over a connection with the matching certificate.

### 8.1. What Does mTLS Protect?

- Authenticates clients at the TLS layer using trusted certificates.
- Binds tokens to certificates, reducing the ability to use copied tokens from clients lacking the private key.
- Suits workloads/backends capable of managing certificates and private keys.

### 8.2. Checks Still Required

- Verify certificate chain, validity dates, key usage, and revocation status per PKI policy.
- Ensure the certificate maps to the exact registered client identity.
- Verify the token carries the exact certificate confirmation/binding per profile.
- If TLS terminates at a proxy, forward certificate info across an authenticated trust boundary; never trust client-supplied headers.
- Verify token issuer, audience, expiration, scope, and business policy.
- Maintain issuance, rotation, revocation, and certificate compromise handling procedures.

mTLS does not grant API permissions by itself. A client with a valid certificate may still lack scopes or permission to access a specific resource.

## 9. Token Exchange Is Not a Privilege-Escalation Mechanism

RFC 8693 defines OAuth 2.0 Token Exchange. A client can send a subject token and/or actor token to the AS to obtain a new token for a different target resource or delegation context per policy.

Token exchange is useful in multi-service architectures when one service needs to call a downstream API using a token aimed at the target audience. It does not mean a service can trade a low-privilege token for a high-privilege token.

### 9.1. Validating Subject, Actor, and Audience

The AS must determine:

- Which client requests the exchange and whether that client is permitted.
- Whether the subject token is valid, has the right issuer/audience, and is still unexpired.
- Which actor the actor token (if present) represents and whether it has authority to perform delegation.
- Whether the target resource/audience is permitted by policy.
- Whether requested scopes/authorization details remain within grant/policy bounds.
- How the new token represents subject/actor per agreed semantics.

The RS receiving the new token still must validate token, audience, scope, and policy. Never infer permissions merely because a token was issued via token exchange.

### 9.2. Do Not Forward Wrong-Audience Tokens

If a backend receives an access token meant for API A and then calls API B, it should not forward that raw token to B. The backend needs to use token exchange or another AS-supported issuance mechanism to obtain a token with the right audience. API B must check the token's audience and reject tokens intended for API A.

## 10. Extension Parameters and Safe Handling

OAuth allows extensions to add parameters to authorization requests, token requests, or responses. Clients and the AS must agree on supported extensions, semantics, and validation.

### 10.1. Do Not Implicitly Trust Unknown Parameters

- The AS accepts only configured/registered extensions or those allowed by profile.
- Unsupported parameters must not alter permissions ambiguously.
- Clients must not send multiple parameter name variants to bypass validation.
- Duplicate parameters must be detected and handled per protocol rules; never arbitrarily pick first or last value.
- Structured parameters require schema validation, size limits, depth limits, and element count limits.
- Sensitive extensions must be bound to appropriate clients, resources, and grants.

### 10.2. Do Not Downgrade When Extensions Fail

If a client requires DPoP or PAR due to security policy, yet the AS/RS does not support or rejects the extension, the client must not automatically switch to weaker Bearer tokens or front-channel authorization requests without an explicit policy decision.

Downgrading can strip away the very layer of protection the system intended to enforce. Define mandatory vs. optional capabilities up front; if a mandatory mechanism is unavailable, stop the request safely and report an appropriate error.

### 10.3. Extensions Require Versioning and Capability Discovery

Clients must know which endpoints, grants, signing algorithms, request objects, PAR, DPoP, mTLS, or authorization details the AS supports. Use metadata and official issuer documentation; never guess from HTTP responses or probe modes sequentially in production.

When capabilities change, run compatibility tests and ensure clients do not silently drop required protections. Never allow attackers to control the choice of issuer/endpoint or profile.

## 11. General Checks That Must Never Be Skipped

### 11.1. Authorization Request Checks

- Client ID exists and is permitted to use the authorization endpoint.
- Redirect URI matches registered configuration exactly.
- Response type and response mode are permitted for the client.
- Scope, resource, and authorization_details are supported, within policy, and appropriately consented.
- Request Object/PAR reference is valid, matches client, is unexpired, and is not replayed.
- State/PKCE/nonce are linked to the exact transaction.
- Duplicate or conflicting parameters do not create an ambiguous request.
- Prompt, max_age, login_hint, and related parameters are not abused to bypass authentication/consent policies.

### 11.2. Token Request Checks

- Authorization code is unexpired, matches client, matches redirect URI binding, and is unused.
- PKCE verifier matches challenge when the transaction requires PKCE.
- Client authentication matches the registered method.
- Refresh token belongs to the exact client/grant, is unexpired, and satisfies rotation/reuse policy.
- DPoP proof or mTLS binding is verified if required by token/grant.
- Scope/resource does not exceed granted permissions.
- Grant or client identity cannot be altered via unsupported parameters.

### 11.3. Resource Server Checks

- Token has valid issuer, audience, type, and expiration.
- Signature or active status is valid.
- DPoP/mTLS sender constraint is verified if present.
- Scope/authorization details match the action.
- Tenant, owner, relationships, and business state are checked.
- Revoked or inactive tokens are handled per published propagation goals.
- Authentication errors are separated from authorization errors; extensions are never used to skip status/policy.

## 12. Example Combining JAR, PAR, and PKCE

A financial app needs to request permission to view transactions. The client uses JAR to sign the authorization request, submits it via PAR, and uses PKCE for the authorization code.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    actor U as User
    participant RS as Resource Server

    C->>C: Generate state, nonce, PKCE verifier/challenge
    C->>C: Build and sign Request Object (JAR)
    C->>AS: PAR request with Request Object
    AS->>AS: Verify client, signature, redirect URI, scope, expiry
    AS-->>C: request_uri + expires_in
    C->>AS: Browser authorization request with request_uri
    AS->>AS: Look up request_uri, check unexpired and matching client
    AS->>U: Authenticate and display consent
    U-->>AS: Approve
    AS-->>C: Authorization code
    C->>AS: Token request + PKCE verifier
    AS->>AS: Check code, client, redirect binding, PKCE
    AS-->>C: Access token
    C->>RS: API request with access token
    RS->>RS: Verify issuer, audience, scope, and policy
    RS-->>C: API result
~~~

Each mechanism has its own job:

- JAR protects authorization request integrity.
- PAR delivers the request to the AS via a dedicated endpoint and yields request_uri.
- PKCE binds the authorization code to the client transaction.
- State links the callback to the original transaction.
- OIDC nonce is used if the client executes an authentication request and needs to verify an ID token.
- RS still validates the access token and business permissions.

If any foundational check is omitted, the remaining extensions cannot compensate for that gap on their own.

## 13. Example: DPoP Does Not Replace Audience and Scope

Suppose a client holds a DPoP-bound access token for the orders API with scope orders.read. The client signs a valid proof for a GET request to the orders API. The request may pass DPoP verification yet still be rejected if:

- The token's issuer is not trusted by the orders API.
- The token's audience is intended only for the profile API.
- The token is expired or revoked per status mechanism.
- The request performs orders.cancel while the token only has orders.read.
- The user lacks permission to access orders belonging to another tenant.

DPoP proves the current request was signed with the key bound to the token; it does not make a token's audience right or expand its scopes.

## 14. Example: mTLS Does Not Replace Client Authorization

A workload connects to the token endpoint with a valid certificate. The AS authenticates the certificate and identifies the client. However, the client can still be rejected if:

- The client is not registered for the requested grant.
- The client is not granted that scope/resource.
- The certificate does not map to the client ID in the request.
- The token request contains invalid parameters or the grant is no longer active.

When calling an RS, a valid certificate binding still does not permit the workload to access all tenants. The RS must verify token audience, workload permissions, and data policies.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking JAR signs requests so redirect URIs need no validation | Clients might sign an unpermitted URI or hit an open redirect. | Verify signature and still match redirect URI against registration. |
| Thinking PAR makes requests completely safe | request_uri can have wrong client, expire, or be abused if poorly managed. | Enforce request_uri binding, TTL, client checks, and replay policy. |
| Using JAR/PAR and dropping PKCE | Authorization codes can still be stolen/exchanged in some scenarios. | Enable PKCE for public clients and required profiles. |
| Using PKCE and dropping state/nonce | Loses transaction linkage or needed OIDC response protection. | Keep state and nonce in their proper roles. |
| Treating authorization_details as consent | Request is structured, yet the user has not approved it. | Present consent and check policy; RS matches granted details. |
| Treating resource parameter as verified audience | Tokens may be misused across APIs. | RS checks actual audience in token/introspection. |
| Treating valid DPoP proof as valid token | Tokens with wrong issuer/audience/scope get accepted. | Validate access token and DPoP proof independently. |
| Treating mTLS certificate as API permission | Workload authenticates but may lack permissions. | Check client registration, tokens, and policies. |
| Using token exchange to escalate scopes | Downstream service receives excessive privileges. | AS restricts subject, actor, audience, scope, and policy. |
| Ignoring duplicate parameters | Parameter pollution creates ambiguous requests or bypasses validation. | Reject or handle strictly per grammar/profile, never pick arbitrarily. |
| Auto-downgrading when extensions fail | Request proceeds with weaker mechanisms than intended by policy. | Fail safely if the extension is mandatory. |
| Trusting unconfigured extension parameters | Clients can influence AS behavior unexpectedly. | Allowlist extensions, validate schemas and capabilities. |
| Skipping TLS because requests are signed | Tokens/metadata can still leak or endpoints can be spoofed. | Enforce HTTPS and validate endpoints/certificates. |
| Assuming gateway checks eliminate RS policies | Direct paths or gateway bugs can bypass checks. | Protect trust boundaries and enforce permissions at the data-owning service. |

## 16. Testing Matrix

Extension testing must validate both extension mechanisms and foundational checks.

| # | Scenario | Expected Result |
| --- | --- | --- |
| 1 | JAR has invalid signature or key not belonging to client | AS rejects request. |
| 2 | Validly signed JAR with unregistered redirect URI | AS rejects; signature does not replace registration checks. |
| 3 | JAR has wrong audience or is expired | AS rejects Request Object. |
| 4 | JAR and query contain conflicting parameters | AS applies defined precedence or rejects; never merges ambiguously. |
| 5 | PAR request uses invalid client | AS rejects per client authentication/registration policy. |
| 6 | request_uri expired or belongs to another client | AS rejects. |
| 7 | PAR request has out-of-policy scope | AS rejects or requires appropriate consent/approval; never self-grants. |
| 8 | Authorization response missing/wrong state | Client rejects callback. |
| 9 | Token request has wrong PKCE verifier | AS rejects authorization code exchange. |
| 10 | OIDC ID token has mismatched nonce | Client rejects ID token. |
| 11 | RAR has unsupported type or schema-violating fields | AS rejects/does not grant that permission. |
| 12 | Valid RAR but user does not consent | AS does not issue corresponding authorization. |
| 13 | DPoP proof validly signed but htm/htu mismatches request | RS/AS rejects proof. |
| 14 | Old DPoP proof is replayed | RS/AS detects per replay policy and rejects. |
| 15 | DPoP-bound token sent without matching proof | RS rejects. |
| 16 | Valid DPoP proof but token has wrong audience | RS rejects token. |
| 17 | Valid mTLS certificate but client lacks scope | AS/RS denies permission. |
| 18 | Token exchange requests out-of-policy audience/scope | AS rejects or restricts token per policy. |
| 19 | Client adds unsupported extension parameter | AS rejects or ignores per profile; never alters permissions unexpectedly. |
| 20 | Mandatory extension unavailable | Client stops safely, no silent downgrade. |
| 21 | Valid access token but principal lacks permission on object | RS rejects per business authorization. |
| 22 | RS cannot check mandatory status/revocation per policy | Fails closed or returns controlled error. |

## 17. Design and Operations Checklist

**OAuth/OIDC Foundations**

- [ ] Issuer, metadata, authorization endpoint, token endpoint, and JWKS are retrieved from trusted sources.
- [ ] Client registration and redirect URIs are validated strictly.
- [ ] HTTPS is used for all production endpoints.
- [ ] State, PKCE, and OIDC nonce are used/verified in their proper roles.
- [ ] Response type, response mode, grant, scope, and resource stay within policy.
- [ ] Duplicate/conflicting parameters are detected and handled explicitly.

**JAR/PAR/RAR and Request Extensions**

- [ ] JAR signature, key ownership, issuer, audience, expiration, and replay are verified.
- [ ] Parameters inside Request Objects are never ambiguously mixed with outer parameters.
- [ ] PAR requests are bound to clients, have short TTLs, and request_uri is strictly controlled.
- [ ] RAR authorization_details are schema-validated, consented, and enforced at the RS.
- [ ] Extensions are enabled only when client/AS/RS share consistent capabilities and semantics.
- [ ] No silent downgrades when mandatory extensions fail.

**Tokens and Resource Server**

- [ ] Resource indicators do not replace audience validation.
- [ ] Access tokens are verified for issuer, audience, expiration, signature/active status, and token type.
- [ ] DPoP proofs are checked for method, URI, time, jti, ath, nonce, and key binding when applicable.
- [ ] mTLS certificates are verified and mapped to the exact client; proxy trust never relies on spoofable headers.
- [ ] Token exchange constrains subject, actor, audience, and scope per policy.
- [ ] RS checks scopes/authorization details and policies on specific resources/actions.
- [ ] Revocation/status, auditing, rate limiting, and proper error handling are in place.

Extensions address specific risks: JAR protects request content, PAR pushes requests through a dedicated endpoint, RAR describes fine-grained permissions, DPoP/mTLS bind tokens to senders, and token exchange issues tokens for permitted downstream contexts. They do not replace client registration, redirect URI validation, state/PKCE/nonce, consent, audience, scope, token validation, or business authorization. Document what each extension protects, which component validates it, and test cases where extensions are valid yet requests remain unauthorized.
