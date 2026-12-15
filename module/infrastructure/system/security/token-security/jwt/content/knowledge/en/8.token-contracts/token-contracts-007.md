# Purpose-Specific Verification Rules

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Token Contracts  
> **Scope:** Designing purpose-specific JWT verification rules at the protocol and system level; independent of Java, Spring, or any specific framework.

A system may use JWTs for many tasks: calling APIs, confirming logins, resetting passwords, verifying emails, or service-to-service communication. These tokens may share JSON syntax, the same issuer, and even the same signing algorithm, yet **must not be verified with one generic rule set and accepted everywhere**.

For instance, an ID token proves authentication results to an OIDC application; an access token grants permission to access resources; a password reset token authorizes completing a specific recovery workflow. If an orders API checks only the signature and issuer, it may mistakenly accept an ID token or reset token. If a password recovery endpoint checks only whether the token is unexpired, it may mistakenly accept a valid access token.

Each purpose needs its own **validation profile**. A profile specifies which token is accepted, who issues it, who receives it, which claims are required, how cryptographic verification works, lifetime, authorization, and business state. The recipient must select a profile based on its configured function/endpoint and verify every condition of that exact profile.

## 1. Purpose-Driven Verification Principles

### 1.1. Purpose Dictates Validation Rules

Before verifying a JWT, answer:

1. **What does this token represent?** API call authorization, login result, recovery request, or a transaction?
2. **Who issued it?** Which issuer is trusted for this purpose?
3. **Who receives it?** Which client, API, or endpoint is permitted to consume the token?
4. **Which conditions are mandatory?** Token type, claims, algorithms, keys, lifetime, scopes, and additional constraints?
5. **Is external state required?** Can the token be revoked, already consumed, superseded, or bound to a specific request?

A valid signature completes only the cryptographic protection step. It does not prove the token has the right purpose, right audience, or sufficient permissions.

### 1.2. A Validation Profile Is a Unified Set of Conditions

Each profile should bind these attributes together:

| Component | Verification question |
|---|---|
| **Receiver / endpoint** | Was the token sent to the right receiving function? |
| **Issuer (iss)** | Is the issuing source in the trusted list for this purpose? |
| **Audience (aud)** | Was the token issued for the exact client or resource? |
| **Token type / profile** | Is this the exact token type supported by the endpoint? |
| **Cryptographic policy** | Do algorithm, key, and serialization match the contract? |
| **Required claims** | Are mandatory claims present with valid types/value domains? |
| **Time policy** | Is the token already effective, unexpired, and fresh enough? |
| **Authorization** | Do scopes, permissions, subject, and resource fit the operation? |
| **State / replay policy** | Is the token still valid in business state, unrevoked, and unconsumed? |

Never combine an issuer from profile A, an audience from profile B, and a token type from profile C to construct a combination no profile allows. All conditions must pass within **a single validation profile**.

### 1.3. Purposes Must Be Clearly Separated

| Purpose | Typical recipient | Core question |
|---|---|---|
| **Access token** | Resource server / API | Does the token authorize calling this API and this operation? |
| **OIDC ID token** | Relying party / client | Is the authentication result meant for this exact client and matching login session? |
| **Refresh token** | Authorization server / token endpoint | Is issuing new tokens from this credential permitted? |
| **Password reset token** | Account recovery endpoint | Is the token bound to an active, unused recovery request? |
| **Email verification token** | Email verification endpoint | Does the token confirm the exact address and an incomplete request? |
| **Service-to-service token** | Target service's API | Does the calling service have appropriate identity and permissions for the target resource? |
| **Action / transaction token** | Action confirmation endpoint | Is the token bound to the exact approved transaction, data, and intent? |

Not every token type has to be a JWT. Refresh tokens, email verification codes, or recovery tokens may be opaque tokens; the principles of purpose separation and state validation still apply.

## 2. Selecting and Executing a Validation Profile

### 2.1. Select the Profile from a Trusted Endpoint

The receiving endpoint determines which profile applies. For example:

- The orders API endpoint selects only the Orders API access token profile.
- An OIDC client selects only its own ID token profile.
- The token endpoint selects the OAuth refresh token profile.
- The password recovery endpoint selects only the recovery profile.

Never choose a profile solely based on unverified claims or headers sent in the token. Unverified structure may be read to pick a candidate from pre-configured profiles, but all conditions must be verified and mismatched tokens rejected.

### 2.2. General Verification Pipeline

Every profile can share a common processing skeleton, while **mandatory values and conditions differ by purpose**:

~~~mermaid
flowchart TD
    A[Request arrives at endpoint] --> B[Select validation profile by endpoint]
    B --> C[Validate structure and input limits]
    C --> D[Validate token form, headers, and allowed algorithms]
    D --> E[Select key from issuer's trusted source]
    E --> F[Verify signature or decrypt per profile]
    F --> G[Verify iss, aud, and token type]
    G --> H[Verify claims, timing, and schema]
    H --> I[Verify state, replay, and transaction bindings]
    I --> J[Verify permissions for operation/resource]
    J --> K{All profile conditions pass?}
    K -->|No| X[Reject]
    K -->|Yes| L[Permit exact profile action]
~~~

Concrete execution order may vary for side-effect-free steps. Never grant permissions or perform business actions based on claims before cryptographic verification and required checks complete.

### 2.3. General Pseudocode

~~~text
validateForEndpoint(endpoint, token, request):
    profile = trustedRegistry.profileFor(endpoint)
    reject if profile does not exist

    parsed = parseAsUntrusted(token)
    reject if structure or size is invalid
    reject if format, alg, typ, or header is not in profile

    key = selectKeyFromTrustedSource(profile.issuer, parsed.kid)
    reject if key does not fit profile
    verifySignatureOrDecryptExactlyAsProfileRequires()

    validateIssuerAudienceAndTokenType(profile)
    validateRequiredClaimsAndTypes(profile)
    validateTimeAndFreshness(profile)
    validateStateAndReplayRules(profile, request)
    validateAuthorizationForOperation(profile, request)

    ACCEPT only for the purpose defined by profile
~~~

A token may pass verification for one profile and still be invalid for another. Verification results must remain bound to a **specific endpoint, profile, audience, and purpose**; never produce a “JWT valid everywhere” flag.

## 3. Verifying Access Tokens at the Resource Server

Access tokens are issued to clients to access one or more resources under granted permissions. Resource servers must validate tokens per the mutually agreed access token profile.

### 3.1. Baseline Conditions

For an OAuth 2.0 JWT Access Token under RFC 9068, the resource server must verify profile requirements, including:

- Valid JWS signature using trusted configured algorithms and keys.
- **iss** matches the trusted authorization server.
- **aud** contains the expected resource server identifier.
- JOSE **typ** matches the access token profile, typically **at+jwt** or the profile-accepted media type.
- Mandatory RFC 9068 claims such as **exp**, **iat**, **jti**, **sub**, **client_id**, and related rules.
- Expiration and additional system constraints.

Never accept an ID token in place of an access token. Never accept an access token intended for another API merely because the issuer matches.

### 3.2. Authorization Checks

Once the token is verified, the resource server must still check:

1. Does **scope** include the permission required for the endpoint/operation?
2. Is the subject or client permitted to perform that action?
3. Does the specific resource fall within the subject/tenant's access scope?
4. Has the token been revoked or restricted by active policy?

Example token:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.orders.example.com",
  "client_id": "storefront-web",
  "scope": "orders:read orders:create",
  "iat": 1794800000,
  "exp": 1794800600,
  "jti": "at-7f19a2"
}
~~~

This payload is illustrative only, not a signed JWT. For a read-order request, the API checks scope **orders:read**, then checks whether user-42 is authorized to read the exact requested order. Scope does not automatically grant access to every order.

### 3.3. Outcomes

- Invalid signature, issuer, audience, type, claim, or time: reject authentication.
- Valid token but missing scope/permission: reject authorization.
- Valid token and authorized for the specific operation/resource: proceed with processing.

## 4. Verifying OIDC ID Tokens at the Relying Party

ID tokens belong to OpenID Connect. They convey authentication results to the client (relying party); their purpose differs from access tokens.

### 4.1. OIDC Verification Checks

The relying party must apply OpenID Connect Core ID token validation rules, including conditions matching the flow:

- **iss** matches the configured and trusted issuer.
- **aud** contains the relying party's own **client_id**.
- If multiple audiences exist, check **azp** per OIDC rules; whenever **azp** is present, verify its expected value.
- Signature, algorithm, key, and token-protection requirements per discovery/trust configuration.
- **exp** has not passed; **iat** is reasonable per policy.
- **nonce** matches the value generated and stored by the client for the authentication request when required by the flow.
- **auth_time** is verified when the client requests fresh authentication via **max_age** or corresponding policy.
- Additional conditions such as **at_hash** or **c_hash** when required by the flow/profile.

Never reduce OIDC validation to “valid signature and valid sub”. **sub** identifies the subject; it does not prove the ID token was issued for the right client or matches the login session.

### 4.2. Never Send ID Tokens to APIs as Access Tokens

An ID token has the application client as its audience; an API typically requires the API's own audience. APIs must reject ID tokens when endpoints expect access tokens, even if the ID token was signed by the same issuer.

### 4.3. Outcomes

An ID token valid for a client only proves an OIDC authentication result within that client's context. It does not grant authority to call the Orders API, Inventory API, or any resource server.

## 5. Verifying Refresh Tokens at the Authorization Server

Refresh tokens are used to request new access tokens. In OAuth, a refresh token may be an opaque string; never assume it is always a JWT.

### 5.1. Only the Token Endpoint Processes Refresh Tokens

Resource servers never accept refresh tokens for API calls. The authorization server/token endpoint must verify:

- The token was issued by this authorization server and belongs to the corresponding client/grant.
- The token is unexpired and unrevoked.
- The token is bound to the exact client; for public clients, enforce sender constraints or rotation per OAuth policy.
- The grant, user/session, and granted permissions remain active.
- If refresh tokens are rotated, the old token has not already been reused.
- Newly requested scopes/resources do not exceed originally granted permissions and protocol rules.

### 5.2. Rotation and Reuse Detection

When an authorization server applies refresh token rotation, each successful refresh issues a new token and invalidates the old one. If an old token is re-submitted, the server can detect reuse and revoke the related token family/grant per policy.

For public clients, OAuth Security BCP (RFC 9700) requires appropriate refresh token protections, such as sender-constrained refresh tokens or rotation with reuse detection. Exact details depend on client type and applicable OAuth profile.

### 5.3. Never Confuse Refresh Tokens with Access Tokens

Refresh tokens do not carry scopes to call resource APIs the way access tokens do. They are credentials meant for the authorization server to obtain new access tokens. Presenting a refresh token at a resource API must be rejected.

## 6. Verifying Password Reset Tokens

A password reset token is a business token authorizing completion of an account recovery request. This is usually a custom-designed token type; it needs a dedicated contract and should never reuse access tokens.

### 6.1. Conditions to Verify

If implemented as a JWT, the recovery endpoint may require:

- **iss** is the recovery token issuer.
- **aud** is the specific recovery endpoint/service.
- **typ** or a contract-defined purpose claim explicitly indicating **password_reset**.
- **sub** identifies the account being recovered.
- Short **exp** and reasonable **iat**.
- **jti** or request ID linked to an active recovery request.
- Token has not been used, revoked, or superseded by a newer request.
- Transaction bindings such as account ID, recovery request ID, or verified channel matching the current request.

The purpose claim is an application convention if no standard field is defined by the profile. Validate it after verifying the signature and trusted claims.

### 6.2. Single Use and Server-Side State

**exp** alone is insufficient for replay protection. Once password reset succeeds, the endpoint must mark the request/token consumed. If the user requests a new reset link, the system may invalidate earlier tokens.

Recovery tokens should be generated with strong randomness, bound to a single account and single request, short-lived, and never contain the new password. The new password is submitted in a separate request over a protected channel; never embed passwords in a JWT.

### 6.3. Outcomes

An unexpired but already-used recovery token must be rejected. Access tokens or ID tokens sent to the recovery endpoint must also be rejected regardless of valid signatures.

## 7. Verifying Email Verification Tokens

An email verification token proves control over an email address within a specific workflow. This is also a custom business token, which may be a JWT or an opaque token.

### 7.1. Verification Conditions

With a JWT, the email verification endpoint may require:

- Issuer and audience dedicated to the email verification workflow.
- Explicit token type or **purpose**, e.g., **email_verification**.
- Claims identifying the user and email address to verify, or a request ID linked to server-side records.
- Short expiration per policy.
- Unique **jti** or request identifier.
- Email status still unverified and token unconsumed/unrevoked.
- If the email address changed after the token was issued, the old token must no longer be accepted.

Do not treat the mere presence of an email string inside a token as sufficient proof. The system must verify the token was issued for that exact pending request and address.

### 7.2. Replay Protection and Address Changes

Upon successful verification, mark the request completed. If the user changes their email address, create a new verification request and invalidate the old token. Never allow an old token to verify a different address simply because both belong to the same account.

## 8. Verifying Service-to-Service Tokens

Service-to-service tokens typically represent a workload/client rather than necessarily representing an end user.

### 8.1. Caller Identity and Recipient

The resource server should verify:

- Issuer for the trusted environment/workload domain.
- Exact audience of the target service.
- Client/service identity per profile, e.g., **client_id** or workload identity claim.
- Token type/profile designated for service-to-service access tokens.
- Least-privilege scopes/permissions for the target API.
- Short lifetime and revocation policy.
- Sender constraint if required by the system, such as mTLS or DPoP per supported protocols.

Never infer end-user privileges from a service identity. If a service calls an API on behalf of a user, the contract must explicitly express a delegated access model distinguishing client from subject.

### 8.2. Sender-Constrained Tokens

With bearer tokens, any party holding the token can attempt to use it at the target audience. Systems can reduce this risk via sender-constrained tokens:

- **mTLS certificate-bound access tokens** per RFC 8705 bind the token to a client certificate.
- **DPoP** per RFC 9449 binds token usage to proof of key possession per request.

When using these mechanisms, the resource server must verify proof of possession per the exact standard. Merely reading the **cnf** claim or checking certificate/key presence is insufficient.

## 9. Verifying Action or Transaction Tokens

A token may represent approval of a specific action, such as confirming a funds transfer, approving an order, or authorizing a security setting change. This is a high-sensitivity purpose requiring tight binding between the token and the transaction.

### 9.1. Binding to Transaction Details

The profile may require:

- **iss**, **aud**, and token type/purpose dedicated to actions.
- **sub** identifying the actor or approver.
- Unique **jti**/transaction ID.
- Target object ID, monetary amount, operation type, or hash of transaction payload per defined schema.
- **iat**, short **exp**, and **nbf** if scheduled activation applies.
- Transaction status still pending, neither canceled nor completed.
- Strong authentication evidence or step-up confirmation when required by risk.

The token must bind to the exact data approved by the user. If the amount, payee, or transaction payload changes, the old token must never be reused to authorize the modified data.

### 9.2. Single Use and Transaction Integrity

After successful execution, mark the token/transaction consumed via replay protection. Signature verification does not substitute for checking transaction state and permissions at commit time.

## 10. Validation Profile Comparison Matrix

| Condition | Access token | OIDC ID token | Refresh token | Password reset | Email verify | Service-to-service |
|---|---|---|---|---|---|---|
| Recipient | Resource server | OIDC client | Authorization server | Recovery endpoint | Verification endpoint | Target API |
| Audience | API/resource | Client ID | Per contract/token endpoint | Recovery service | Verification service | Target service |
| Token type | Access token profile | ID token per OIDC | Refresh token per OAuth | Custom purpose | Custom purpose | Access token/workload profile |
| Issuer | Trusted authorization server | OIDC issuer | Authorization server | Recovery issuer | Verification issuer | Workload/authorization issuer |
| Time claims | exp; iat; nbf when needed | exp, iat; auth_time when required | Expiry/state per issuance mechanism | Short exp, iat | Short exp | Short exp, iat |
| Permissions | Scopes + resource permissions | Does not grant API permissions | Authority to request new tokens | Authority to complete recovery request | Authority to verify exact email | Scopes/workload permissions |
| State/replay | Revocation as needed | Nonce/session per OIDC | Rotation/reuse/revocation | Single-use | Single-use | Revocation/sender constraint as needed |
| Must not substitute for | ID/refresh/recovery tokens | Access token | Access token | Access/ID tokens | Access/reset tokens | Tokens of other services |

This matrix is a design guide; final details must follow applicable standards/profiles and concrete contracts. Not every token shares identical claims or state mechanisms.

## 11. Multi-Profile Configuration Example

Conceptual YAML example:

~~~yaml
validation_profiles:
  orders_access:
    receiver: orders-api
    profile: oauth2-jwt-access-rfc9068
    issuer: "https://id.example.com"
    audience: "https://api.orders.example.com"
    accepted_typ: ["at+jwt", "application/at+jwt"]
    required_scope: "orders:read"
    max_lifetime_seconds: 600

  storefront_id:
    receiver: storefront-web
    profile: openid-connect-id-token
    issuer: "https://id.example.com"
    audience: "storefront-web"
    require_nonce: true
    validate_azp_when_required: true

  account_recovery:
    receiver: account-recovery
    profile: application-password-reset
    issuer: "https://id.example.com"
    audience: "https://account.example.com/recovery"
    required_purpose: "password_reset"
    single_use: true
    max_lifetime_seconds: 900

  email_verification:
    receiver: email-verification
    profile: application-email-verification
    issuer: "https://id.example.com"
    audience: "https://account.example.com/email-verification"
    required_purpose: "email_verification"
    single_use: true
~~~

This is an illustrative configuration, not a library schema. Application profiles must explicitly specify claims, signatures, key sources, state handling, and error handling. Duration values are examples, not mandatory RFC rules.

## 12. Purpose-Based Negative Testing

| ID | Input / scenario | Endpoint | Expected outcome | Reason |
|---|---|---|---|---|
| P1 | Access token with valid profile, audience, and scope | Orders API | May accept after resource permission check | Correct purpose |
| P2 | Valid ID token for web client | Orders API | Reject | Wrong token type and audience |
| P3 | Orders API access token | OIDC client verifying ID token | Reject | Access token is not an ID token |
| P4 | Unexpired refresh token | Orders API | Reject | Wrong recipient/purpose |
| P5 | Unexpired access token | Recovery endpoint | Reject | Wrong purpose |
| P6 | Already-used password reset token | Recovery endpoint | Reject | Replay/single-use violation |
| P7 | Unexpired password reset token bound to different account | Recovery endpoint | Reject | Wrong subject/request binding |
| P8 | Old email verification token after email changed | Verification endpoint | Reject | Token no longer bound to current address |
| P9 | Service token with inventory API audience | Orders API | Reject | Wrong resource audience |
| P10 | Service token with right audience but missing permission | Target API | Reject authorization | Missing workload permission |
| P11 | Transaction token with valid signature but modified amount | Payment endpoint | Reject | Transaction no longer matches |
| P12 | Any token with valid signature but issuer outside profile | Any endpoint | Reject | Disallowed issuer |
| P13 | Token with purpose mismatched to profile | Recovery/email endpoint | Reject | Purpose mismatch |
| P14 | Token with remaining exp but revoked | Stateful endpoint | Reject | Revocation |

## 13. Result and Error Handling

Verification outcomes must distinguish:

- **Invalid token / authentication failure:** wrong signature, issuer, audience, type, required claim, expiration, or profile.
- **Insufficient authorization:** token is valid for the API but lacks scope, role, or resource permission.
- **Invalid workflow state:** business token is cryptographically valid, but request is already consumed, revoked, superseded, or mismatched to the transaction.
- **Unsupported profile/feature:** endpoint does not support the format, algorithm, or extension demanded by the token.
- **Verification dependency unavailable:** unable to complete mandatory state checks because a dependency is down; handle per defined availability policy.

For OAuth Bearer tokens, invalid token errors are commonly represented as **401 / invalid_token** and insufficient scopes as **403 / insufficient_scope** per RFC 6750. Business tokens can use status codes per the API contract. Never disclose key details, internal claims, or raw tokens in error messages sent to clients.

## 14. Purpose-Specific Profile Design Checklist

**Definition**

- [ ] Each endpoint has an explicitly assigned validation profile.
- [ ] Profile states purpose, issuer, audience, token type, and format.
- [ ] Profiles enforce mutual exclusion wherever tokens must not be interchangeable.
- [ ] Profile selection never relies solely on unverified claims.

**Verification**

- [ ] Algorithms and key sources belong to trusted allowlists.
- [ ] Mandatory claims, data types, timestamps, and limits are verified per profile.
- [ ] Scope/resource authorization is verified after token validation.
- [ ] OIDC claims and flow conditions are properly verified for ID tokens.
- [ ] Refresh tokens are processed only at the authorization server/token endpoint.

**State and Business Logic**

- [ ] Single-use tokens have replay protection.
- [ ] Refresh token rotation/reuse is handled per policy.
- [ ] Recovery/email/action tokens bind to the exact account, request, or transaction.
- [ ] Revocation, introspection, and caching match risk requirements.
- [ ] Sender-constrained tokens verify proof-of-possession when required by profile.

**Testing and Operations**

- [ ] Positive and negative tests exist for every profile.
- [ ] Tests cover validly signed tokens with wrong purpose, audience, or type.
- [ ] Tests cover replay, revoked tokens, missing scopes, and altered transaction data.
- [ ] Results are logged per profile/contract without logging tokens or secrets.
- [ ] Profile changes follow versioning and compatible rollout practices.

**Key takeaway:** Verify a JWT according to **the purpose of the endpoint receiving it**. Access tokens, ID tokens, refresh tokens, and business tokens may all be cryptographically protected tokens, yet each has distinct audiences, claims, states, and permitted actions. A token is valid only within the exact profile for which it was issued.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): Per-type JWT validation, explicit typing, and preventing cross-JWT confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): Access token profile for resource servers.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens and relying party validation rules.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Access tokens, refresh tokens, and token endpoint.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Refresh token protection, rotation/reuse detection, and current OAuth best practices.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): Token revocation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Checking token state.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Sender-constrained tokens via mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): Binding tokens to per-request proof of key possession.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token usage and error responses.
