# ID Token

An **ID token** is a token issued by an OpenID Provider to an OpenID Connect client to provide information about a user's authentication event. The client uses this token, after verification, to know which user was authenticated by an identity provider it trusts and whether that result is intended for the client itself.

For example, an expense management portal allows signing in via the company's identity system. After the OpenID Connect flow, the portal receives an ID token and uses the verified identity to establish the application's login session. When the application calls the invoice API, it uses an access token intended for the API; the ID token does not replace that API access permission.

In IAM, properly understanding ID tokens helps separate three issues: evidence of an authentication event, the login session at the application, and permission to perform operations on resources.

## 1. How Does an ID Token Appear in OpenID Connect?

OpenID Connect, commonly written as OIDC, builds a user identification layer on top of OAuth. When a client sends an OIDC request, a scope containing `openid` identifies that the request uses OpenID Connect.

Relevant roles:

| Role | Responsibility |
| --- | --- |
| End-user | User being authenticated |
| OpenID Provider, or OP | Authenticates the user and issues ID tokens |
| Relying Party, or RP | OIDC client that receives and verifies ID tokens |
| Resource server | API that receives access tokens and protects resources |

One product can fulfill multiple roles, yet the responsibilities of each role remain distinct. A web application's backend can act as an RP when handling sign-in while calling another API as an OAuth client.

The Authorization Code flow can be summarized as:

```mermaid
sequenceDiagram
    participant U as User and browser
    participant C as OIDC client
    participant P as OpenID Provider
    U->>C: Start sign-in
    C->>P: Authorization request with scope openid
    P->>U: Authenticate and process request
    P-->>C: Authorization code via redirect
    C->>P: Exchange code via configured mechanism
    P-->>C: ID token and access token
    C->>C: Validate response and ID token
    C-->>U: Establish application session if valid
```

The diagram omits details such as PKCE, client authentication, and error handling to highlight the ID token's place. Using OIDC does not mean the application may skip protections corresponding to the flow and client type.

## 2. ID Token Differs from Access Token and Refresh Token

Three tokens may appear in a sign-in session, yet they answer different questions.

| Token | Primary purpose | Typical receiving component |
| --- | --- | --- |
| ID token | Conveys information about the authentication event and subject to the client | OIDC client designated as audience |
| Access token | Represents permission to access resources within granted scope | Appropriate Resource server |
| Refresh token | Allows the client to request new tokens per authorization server policy | Token endpoint |

An ID token is not an "access token with the user's name added". Both may be in JWT format, both may be signed by the same issuer, and they may contain some similar claims, yet their purposes and audiences differ.

Example:

```text
ID token:
  audience = expense-web

Access token:
  audience = invoice-api
```

The `expense-web` portal verifies the ID token to handle sign-in. Invoice API must verify the access token intended for it to handle business requests.

If Invoice API accepts the ID token merely because the signature is valid, the boundary between client sign-in and API access authorization has been broken. File names, variable names, or how a client labels a token do not replace validating token type and usage contract.

## 3. Structure of an ID Token

An ID token is represented as a JWT. The common case is a signed JWT with three parts:

```text
base64url(header).base64url(payload).signature
```

The header describes token processing information; the payload contains claims; the signature enables checking integrity and issuer per configured trust mechanisms.

Some deployments also encrypt ID tokens per an agreed configuration. In that case, processing includes decryption and verification according to the corresponding profile. Do not assume every ID token can be processed with the same three-part splitting procedure.

Illustrative payload:

```json
{
  "iss": "https://identity.example.test",
  "sub": "subject-184",
  "aud": "expense-web",
  "exp": 1900000600,
  "iat": 1900000000,
  "auth_time": 1899999950,
  "nonce": "request-specific-random-value"
}
```

This is an example of claim content, not a real token and not verified evidence. Timestamps are seconds since the Unix epoch.

Typical signed JWTs do not encrypt the payload. Anyone holding the token can usually read its contents. Therefore, do not put passwords or application secrets inside claims, and limit personal data included in tokens.

## 4. Foundational Claims

### 4.1. `iss`: Who Issued the Token?

`iss`, short for issuer, identifies the provider that issued the ID token.

The client must compare the issuer against its trust configuration. A token from a staging environment does not become a valid sign-in token for production merely because claim names match or the signature can be checked with some key.

Do not alter the issuer yourself by stripping paths, changing the scheme, or normalizing strings by guesswork. The issuer value must be matched strictly per the OIDC contract.

In systems with multiple identity providers, selecting the verification configuration must be bound to the provider permitted for that login transaction. Do not let an arbitrary issuer inside a token decide where the application downloads configuration or keys.

### 4.2. `sub`: Which User Within the Issuer's Scope?

`sub`, short for subject, is the subject identifier at the issuer.

To map federated accounts, applications typically use the pair:

```text
(issuer, subject)
```

Two different issuers can issue the exact same `sub` string for two different people. Storing only `sub` and dropping the issuer can cause identity mix-ups.

Some systems use pairwise subjects to reduce cross-client user correlation. Consequently, the same user may receive different `sub` values across clients or client groups per provider configuration. Do not compare subjects between two applications to conclude accounts must be identical.

Do not replace subject with email merely because email is human-readable. Email can change, can be reassigned, and is not an immutable federated identifier key.

### 4.3. `aud`: Which Client Is the Token For?

`aud`, short for audience, must include the client ID of the RP receiving the token.

For example, client `expense-web` must not accept an ID token whose audience is only `hr-portal`. A valid signature does not change who the token is intended for.

Audience may be a single value or a set of values per JWT structure. The client needs a verification library that understands this structure and checks additional audiences per trust policy, rather than searching for the client ID string anywhere in the payload.

### 4.4. `exp`: Until When Is the Evidence Still Accepted?

`exp` specifies the expiration time of the ID token.

The client must not accept an expired ID token to complete sign-in. A small clock skew allowance may be configured per policy, but must not become a mechanism for accepting old tokens for extended periods.

ID token expiration does not automatically terminate all previously created application sessions. Application sessions have their own policies and are analyzed later.

### 4.5. `iat`: When Was the Token Issued?

`iat` is the token issuance timestamp.

It is not synonymous with the time the user just re-entered a password or just performed MFA. A provider can issue a new ID token based on an existing SSO session.

The client may check `iat` and token age per chosen policy. When evaluating the freshness of the authentication event, appropriate information such as `auth_time` must be used rather than inferring from `iat`.

## 5. Transaction-Bound and Authentication-Context Claims

### `nonce`: Binding the Token to the Sign-In Request

The client can send a `nonce` value bound to the sign-in transaction. When a nonce was sent in the authentication request, the client must verify the nonce claim in the ID token as required by OIDC and the flow used.

Example:

```text
Sign-in transaction T1:
  stored nonce = N1

Received ID token:
  nonce = N2

If N1 differs from N2:
  do not complete sign-in with this token
```

The nonce must be generated with suitable randomness, bound to the exact transaction, and have its lifecycle managed safely. Do not use one static nonce for all users or accept any arbitrary nonce merely because the claim is present.

Not every flow has identical mandatory nonce rules. The client must follow the exact flow and profile in use; when a nonce was sent, verifying the value is not optional.

### `auth_time`: When Did the Related Authentication Occur?

`auth_time` describes the time of user authentication associated with the login result.

When a client uses `max_age` to constrain the age of the authentication event, the ID token must provide `auth_time` per OIDC so the client can verify that condition.

For example, an application requires authentication no older than 5 minutes before a user performs a sensitive operation. A freshly issued ID token is insufficient proof of this condition if the user actually authenticated many hours earlier.

The protocol request and the result check must go together. Sending a fresh-authentication request without verifying the condition in the result can defeat the policy.

### `acr` and `amr`: Level and Methods of Authentication

An ID token may contain:

- `acr`: Authentication Context Class Reference achieved.
- `amr`: Authentication Methods References reflected in the result.

Specific meanings and mappings to internal assurance levels must be agreed upon with the issuer. Do not automatically infer "MFA strong enough for every business operation was achieved" from a claim string undefined in policy.

The application requesting an ACR value also does not by itself prove that value was satisfied. The RP must verify the result and enforce policy handling when the authentication level is not met.

### `azp`: Authorized Party

`azp`, when present, identifies the authorized party associated with the token.

In multi-audience scenarios or profiles with related requirements, the client needs to check `azp` per profile rules and compare against the appropriate client ID. Do not use `azp` to skip checking `aud`.

### `at_hash` and `c_hash`

Some OIDC responses use hash claims to bind the ID token to an access token or authorization code. The presence and verification rules of these claims depend on the flow, response type, and profile.

Do not write a generic validator that only reads easy-to-understand claims while ignoring bindings required by the active flow. The OIDC library needs the response context, not merely a JWT string to decode.

## 6. Verifying ID Tokens Along a Chain of Trust

Production implementations should use a properly configured OIDC library. The following pseudocode describes responsibilities, not a cryptographic implementation ready for production:

```text
completeLogin(callback, pendingTransaction):
    verifyCallbackBelongsToTransaction(callback, pendingTransaction)
    tokenResponse = redeemCodeAccordingToConfiguredFlow(
        callback.code,
        pendingTransaction
    )

    claims = validateIdToken(
        tokenResponse.idToken,
        trustedIssuer = pendingTransaction.expectedIssuer,
        expectedAudience = configuredClientId,
        allowedAlgorithms = configuredAlgorithms,
        trustedKeySource = configuredIssuerKeys
    )

    verifyTimeClaimsAndRequiredClaims(claims)
    verifyNonceIfSent(claims, pendingTransaction)
    verifyAuthenticationFreshnessIfRequired(claims, pendingTransaction)
    verifyFlowSpecificBindings(claims, tokenResponse, callback)

    localUser = resolveFederatedIdentity(claims.issuer, claims.subject)
    enforceLocalAccountPolicy(localUser)
    establishApplicationSession(localUser, claims)
    consumePendingTransaction(pendingTransaction)
```

Important checks include:

1. Confirm the response belongs to the right login transaction and handle flow protections.
2. Process format, signature, and encryption, if any, per trusted configuration.
3. Verify issuer, audience, expiration, and required claims.
4. Verify nonce, authentication freshness requirements, authorized party, and flow-specific bindings when applicable.
5. Only then map identity and establish the application session.

Do not create a session from a decoded payload first and verify the signature in a later step. If verification fails, data in the token has no value as identity evidence.

### Where Do Verification Keys Come From?

Clients typically use the provider's issuer configuration and public key set. These sources must be established via trusted configuration or a controlled discovery process.

The `kid` value in the header helps select a key from the appropriate key set; it does not by itself prove a key is trustworthy. Do not download keys from an arbitrary URL supplied by the token and treat that as a basis for verification.

Accepted algorithms must also be configured per the contract with the provider. Do not accept any arbitrary algorithm merely because the header requests it, and do not disable signature checks to work around key rotation errors.

## 7. `state`, `nonce`, and PKCE Protect Different Parts

These three mechanisms often appear together during sign-in and are easily treated as one.

| Mechanism | Related role |
| --- | --- |
| `state` | Binds the authorization response to the transaction initiated by the client; commonly used in CSRF protection |
| `nonce` | Binds the ID token to the authentication request and helps prevent token reuse outside the transaction |
| PKCE | Binds authorization code exchange to the party holding the transaction's code verifier |

They are not three names for the same value. The client must satisfy the requirements of the active flow, library, and profile.

For example, a callback with a valid `state` does not mean the client may skip checking the ID token's audience. An ID token with a valid nonce does not mean the authorization code was exchanged properly with PKCE.

The value of these mechanisms depends on how transactions are stored and matched. If the application fails to bind them to the right initiating session or allows uncontrolled reuse, simply appending parameters to the URL does not provide adequate protection.

## 8. From Federated Identity to Internal Account

A valid ID token provides identity evidence under a trusted issuer. The application still needs to decide whether that identity is permitted to access the internal system.

For example, after verification:

```text
issuer = https://identity.example.test
subject = subject-184

Internal mapping:
  federated identity -> local account employee-572
```

The application may need to check:

- Whether the internal account is active or locked.
- Whether the identity belongs to a permitted organization or tenant.
- Whether automatic account creation is allowed or provisioning must be awaited.
- Which internal roles and permissions are currently in effect.
- Which policy applies to this user type or client.

This is the part connecting OIDC with account lifecycles, RBAC, ABAC, and the principle of least privilege in IAM.

### Do Not Automatically Merge Accounts by Email

Suppose two providers return the same email. That is insufficient to automatically merge two federated identities into one internal account.

Even with `email_verified=true`, semantics still depend on the provider's contract. This claim does not prove email is an immutable identifier or permit bypassing a safe account linking process.

An account linking process needs explicit policies and appropriate proof of control. Otherwise, a less-trusted provider can become an access path into an account originally protected by another provider.

### Role Claims Are Not Automatically Admin Permissions

If an ID token contains group or role claims, the application must know for which scope the issuer is authoritative to provide those values and how they map.

For example, a group named `admin` in an external organization is not implicitly equivalent to a system-wide administrator. Authorization still needs to be scoped by application, tenant, and internal policy.

## 9. ID Token, Application Session, and SSO Session

After verifying the ID token, a web application can create its own session and issue a protected session cookie to the browser.

```text
Session at OpenID Provider
          |
          | supports the OIDC process
          v
ID token issued and verified
          |
          | establishes identity at the application
          v
Application session and internal access policies
```

These three components have related but non-identical lifecycles.

| Event | What must not be automatically inferred |
| --- | --- |
| ID token expires | All previously created session cookies automatically become invalid |
| User signs out of the application | The SSO session at the provider and sessions at all other apps have ended |
| Provider issues a new ID token | The user just performed interactive authentication again |
| An ID token was once valid | The internal account is still active today and current permissions have not changed |

The application must independently define idle timeout, absolute timeout, re-authentication requirements, and logout behavior. If integrating OIDC logout mechanisms, handling must follow provider capabilities and deployment configuration, rather than assuming deleting a browser token signs the user out system-wide.

A token is a snapshot of information at issuance time. When current account status or current permissions matter, the application must apply freshness checks commensurate with risk.

## 10. Profile Data in ID Token and UserInfo

An ID token may contain name, email, or other profile claims depending on scopes, provider configuration, and data-sharing policy. There is no guarantee every profile field the application desires will appear in the ID token.

OIDC also has a UserInfo endpoint. The client uses an appropriate access token to access this endpoint when permitted by the flow and granted permissions.

If the client combines UserInfo data with the ID token, it must verify that the subject in the UserInfo response matches the subject in the ID token before using the combined data. Do not merge two profile sets merely because they share an email or display name.

Applications should also limit requested and stored claims. A feature that only needs to identify an account does not necessarily need phone number, date of birth, or the user's entire group list.

## 11. Common Mistakes

| Practice | Consequence | Proper handling |
| --- | --- | --- |
| Decoding JWT and immediately trusting payload | Externally supplied data is used as verified identity | Verify token and transaction before creating a session |
| Skipping `aud` check | Accepts ID tokens intended for other clients | Match audience against RP's client ID |
| Using ID token as bearer token for business API | Confuses login evidence with API access rights | Use access token intended for the resource server |
| Using email as the sole linking key | Can mis-merge or hijack account links | Map using issuer and subject, with a dedicated linking flow |
| Treating `iat` as recent MFA timestamp | Misjudges freshness and authentication level | Check `auth_time`, `acr`, `amr` per policy |
| Accepting any nonce | Loses binding to the login transaction | Match nonce against stored value when nonce was sent |
| Checking only signature | Can still accept expired tokens or wrong issuer/audience | Perform full OIDC and flow checks |
| Logging the entire ID token | Exposes personal claims and authentication data | Log verification outcomes with minimal necessary identifiers |

Clients should not implement cryptography themselves or cobble together a validator from a few decode calls. Even when using a library, issuer, client ID, algorithms, keys, and transaction storage configurations must still be accurate.

## 12. Applied Scenario

An expense portal has client ID `expense-web` and trusts only issuer `https://identity.example.test`.

A user initiates a login transaction with nonce `N1`. The portal receives an ID token with matching issuer, subject `subject-184`, audience `expense-web`, valid lifetime, and nonce `N1`.

After completing all flow-appropriate checks, the portal maps `(issuer, subject)` to the employee account, verifies the account is active, and establishes an application session.

Variants must be handled differently:

| Variant | Handling |
| --- | --- |
| Audience is only `hr-portal` | Reject using token to sign in to expense-web |
| Nonce in token is `N2` | Reject because it mismatches the transaction that sent nonce N1 |
| Token has valid signature yet is expired | Reject accepting token for this login |
| Valid token yet internal account is locked | Do not grant access session per account policy |
| User sends ID token to call Invoice API | API requires an appropriate access token and performs separate permission checks |
| Token has email matching an account from another issuer | Do not auto-merge accounts; apply defined linking workflow |

ID tokens enable an application to rely on an identity provider to establish a login result. Its value comes from properly verifying issuer, subject, audience, time, and transaction; business permissions and session lifecycles must still be managed by the application according to its IAM policies.
