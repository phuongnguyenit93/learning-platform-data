# Verifying ID Tokens and Linking Accounts Using Issuer-Subject

In OpenID Connect (OIDC), an ID token indicates that an OpenID Provider (OP) has authenticated a subject for a specific client. The application acting as the Relying Party (RP) must verify the ID token for issuer, signature, audience, expiration, and authentication request bindings before creating a login session. When storing an external identity in the system, the RP needs to use the `(iss, sub)` pair as the identifying key, because `sub` is only meaningful within the scope of an issuer.

This practice builds a login and account-linking flow for a hypothetical web application. Learners will configure a trusted issuer, execute the Authorization Code Flow with PKCE, verify the ID token, create or look up an internal principal using `(iss, sub)`, and implement an operation to link an additional OIDC identity to an already signed-in account. All examples operate at the protocol and architecture level, independent of programming languages or frameworks.

## 1. Expected Outcomes

After this practice, you can:

- Distinguish an ID token from an access token and understand that the RP is the consumer of the ID token.
- Establish trust configuration for an issuer and OIDC metadata.
- Initiate Authorization Code Flow with `state`, `nonce`, and PKCE.
- Verify the signature and required claims of an ID token according to OIDC Core.
- Distinguish `iss`, `sub`, `aud`, `azp`, `nonce`, and `auth_time`.
- Store external identities using the unique `(issuer, subject)` key.
- Create an application session after successful verification.
- Design account linking that requires re-authentication and defends against CSRF/account takeover.
- Test cases for wrong issuer, wrong audience, nonce mismatch, expired token, and colliding subjects across issuers.

## 2. Context and Architecture

Suppose the `customer-portal` application supports user login via an administrator-configured OP. A user can sign in with this identity and later link another OIDC identity to the same internal account.

Components:

| Component | Responsibilities |
|---|---|
| Browser | Initiates login, redirects to the OP, and receives callbacks. |
| Customer Portal (RP) | Manages authorization transactions, verifies ID tokens, creates sessions, and manages account linking. |
| OpenID Provider (OP) | Authenticates users, issues authorization codes and ID tokens. |
| Tenant/account directory | Stores internal principals, external identities, and memberships. |
| Session store | Stores application sessions after successful login. |

Overall flow:

~~~text
Browser
  |
  | 1. Start login
  v
Customer Portal (RP)
  | 2. Generate state, nonce, PKCE
  | 3. Store transaction server-side
  |
  | 4. Redirect Authorization Request
  v
OpenID Provider
  | 5. Authenticate user
  | 6. Return authorization code
  v
Browser -> RP callback
             |
             | 7. Check state / issuer response
             | 8. Exchange code at the right token endpoint
             | 9. Verify ID token
             | 10. Look up (iss, sub)
             v
       Account Directory
             |
             | 11. Create or find principal
             v
       Application Session
~~~

The ID token is used to verify the login result at the RP. The access token, if present, is a credential intended for a Resource Server and must not be used in place of the ID token during login verification.

## 3. Preparing Issuer Trust Configuration

The RP needs a trusted issuer configured before starting the login flow. Do not take arbitrary issuers or JWKS URLs from query parameters, unverified JWTs, or user emails.

Example configuration:

~~~yaml
issuer: https://identity.example.net
client_id: customer-portal
redirect_uri: https://portal.example.net/oidc/callback
authorization_endpoint: https://identity.example.net/authorize
token_endpoint: https://identity.example.net/token
jwks_uri: https://identity.example.net/.well-known/jwks.json
allowed_id_token_signing_algorithms:
  - RS256
~~~

This is an illustrative configuration. In actual deployments, endpoints and algorithms must come from verified metadata and OP policy.

Preparation procedure:

1. Register `customer-portal` at the OP.
2. Register the exact permitted redirect URI.
3. Determine the issuer identifier per OP configuration.
4. Fetch OIDC Discovery metadata from a trusted source over HTTPS.
5. Verify the `issuer` field in the metadata matches the expected issuer exactly.
6. Store the authorization endpoint, token endpoint, JWKS URI, and supported signing algorithms.
7. Configure client authentication if the RP is a confidential client.
8. Keep client secrets or private keys in a secret manager; do not put credentials in the browser or public source code.

For a public client, you cannot rely on a client secret to authenticate the application. The Authorization Code Flow must use PKCE; for confidential server-side web applications, PKCE remains a valuable layer of protection.

### Trust Boundary

- Only metadata from onboarded issuers may be used.
- Only the JWKS URI bound to that issuer may be used to verify the ID token.
- Do not automatically add a new issuer merely because a token carries a different `iss` claim.
- Do not fetch keys from arbitrary `jku` or `x5u` values in a JWT header.
- Do not share trust configurations across development, staging, and production if environments have different issuers/clients.

## 4. Creating an Authorization Transaction

When the user clicks sign in, the RP creates a separate transaction for that login attempt. The transaction must bind the callback to the browser session and chosen issuer.

Values:

| Value | Purpose | Requirement |
|---|---|---|
| `state` | Links authorization response to initial request and prevents CSRF. | Randomly generated, unpredictable, single-use. |
| `nonce` | Binds the ID token to the authentication request. | Randomly generated, stored to match upon receiving the ID token. |
| `code_verifier` | PKCE secret used when exchanging the authorization code. | Randomly generated, held only at the RP. |
| `code_challenge` | Value sent to the OP to bind the authorization code. | Computed with S256 from `code_verifier`. |
| `issuer` | Records the expected OP for the transaction. | Taken from the chosen trust configuration. |
| `redirect_uri` | Registered callback. | Exact match with client registration. |

Example transaction stored server-side:

~~~json
{
  "transaction_id": "tx-9c21",
  "state_hash": "<hash-of-random-state>",
  "nonce": "<random-nonce>",
  "code_verifier": "<pkce-verifier>",
  "issuer": "https://identity.example.net",
  "client_id": "customer-portal",
  "redirect_uri": "https://portal.example.net/oidc/callback",
  "created_at": "2026-12-04T10:00:00Z",
  "expires_at": "2026-12-04T10:05:00Z",
  "status": "PENDING"
}
~~~

Do not store `code_verifier` in browser URLs or logs. The transaction must have a short lifetime, bind to the appropriate browser/session, and be consumed only once. A hash of `state` may be stored for lookup instead of storing `state` in plaintext.

### PKCE S256

The RP generates a random `code_verifier` meeting RFC 7636 length/charset requirements, then computes:

~~~text
code_challenge =
  BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
~~~

Use only `S256`; do not choose `plain` when `S256` can be used. `code_verifier` is sent to the token endpoint along with the authorization code for the OP to verify.

## 5. Sending the Authorization Request

The RP redirects the browser to the authorization endpoint with illustrative parameters:

~~~http
GET /authorize?
  response_type=code&
  client_id=customer-portal&
  redirect_uri=https%3A%2F%2Fportal.example.net%2Foidc%2Fcallback&
  scope=openid%20profile%20email&
  state=<random-state>&
  nonce=<random-nonce>&
  code_challenge=<base64url-sha256>&
  code_challenge_method=S256
Host: identity.example.net
~~~

Checkpoints:

- `scope` must contain `openid` to request OIDC authentication.
- `response_type=code` uses the Authorization Code Flow.
- `client_id` and `redirect_uri` must match registration.
- `state`, `nonce`, and PKCE challenge must belong to the pending transaction.
- Do not place sensitive data or arbitrary identifying information into `state` unless necessary.
- If multiple issuers are supported, store the expected issuer in the transaction and use issuer mix-up defenses.

The RP should not let the callback decide the token endpoint. The endpoint must belong to the issuer bound to the transaction started earlier.

## 6. Handling the Authorization Callback

The OP redirects the browser back to the redirect URI with an authorization code and state, or returns an error:

~~~http
GET /oidc/callback?code=<authorization-code>&state=<random-state>
Host: portal.example.net
~~~

RP handling:

1. Look up the transaction corresponding to `state` and the browser session.
2. Match `state` safely; reject if missing, wrong, expired, or already used.
3. Atomically mark the transaction as processing to prevent callback replay.
4. Check the authorization response issuer (`iss`) if the OP supports RFC 9207 or the profile requires it.
5. If the callback returns an OAuth error, handle it as an authorization error; do not attempt to exchange a code.
6. Send the authorization code to the token endpoint belonging to the right issuer.
7. Send the matching redirect URI, client authentication if applicable, and PKCE `code_verifier`.
8. Do not log the authorization code, verifier, or tokens.

If `state` does not match, abort the flow. Do not create a session based on a callback containing only a code.

## 7. Exchanging the Authorization Code for Tokens

The RP sends the token request over TLS:

~~~http
POST /token HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&code=<authorization-code>
&redirect_uri=https%3A%2F%2Fportal.example.net%2Foidc%2Fcallback
&client_id=customer-portal
&code_verifier=<original-pkce-verifier>
~~~

Confidential clients must also authenticate at the token endpoint using their registered method. Do not send a client secret in the URL.

The token response may contain:

~~~json
{
  "token_type": "Bearer",
  "expires_in": 3600,
  "access_token": "<access-token>",
  "id_token": "<signed-id-token>"
}
~~~

The RP uses `id_token` to verify login. The access token is used only when the RP needs to call UserInfo or the corresponding API, per its audience and granted permissions. Do not infer identity solely from an access token if the API profile does not define that purpose.

If the token response is missing an ID token in an OIDC flow that requires one, or returns a token endpoint error, do not create an application session.

## 8. Verifying the ID Token Signature

The ID token is typically a JWT signed by the OP. The RP must verify the signature using the matching public key fetched from the trusted issuer's JWKS.

Procedure:

1. Read the JWT header as untrusted data.
2. Check that `alg` is in the configured allowlist; reject `none` and disallowed algorithms.
3. Use `kid` to find the matching public key in the JWKS of the right issuer.
4. If `kid` is not yet present, refresh JWKS from the trusted URI with rate limits; if the key is still not found, reject.
5. Check key type, use, and compatible algorithm.
6. Verify the signature over the exact JWT signing input.
7. Only after the signature is valid, trust the claims in the payload.

Do not fetch keys from arbitrary URLs in the JWT header. Do not select keys solely by `kid` while ignoring the issuer. In multi-issuer systems, the JWKS cache must be namespaced by issuer because `kid` is not globally unique.

## 9. Verifying Required ID Token Claims

After the signature, the RP verifies claims according to OIDC Core:

| Claim | Verification Condition |
|---|---|
| `iss` | Must match the configured issuer and transaction issuer exactly. |
| `sub` | Must be present and a non-empty subject identifier string. |
| `aud` | Must contain the RP's `client_id`. |
| `exp` | Current time must be before expiration, allowing a small clock skew per policy. |
| `iat` | Issued-at time must be reasonable; reject future values beyond allowed clock skew. |
| `nonce` | If the request sent a nonce, the value in the ID token must match the corresponding transaction. |
| `azp` | If present, must match `client_id`; if `aud` has multiple values, the RP needs to verify authorized party per OIDC Core. |

In addition, check `nbf` if the token/profile includes this claim; check `auth_time` if the RP requested `max_age`; check `acr`/`amr` if policy requires a specific authentication level. Hash claims such as `c_hash` or `at_hash` must be verified when required by the flow/profile and response.

### Audience and Authorized Party

`aud` identifies the recipient of the ID token. For an ID token, the audience is typically the OIDC client ID. If there are multiple audiences, the RP needs to verify `azp` according to OIDC rules; do not accept a token merely because the client ID appears in an unrelated position.

Do not confuse `client_id` in an access token with `aud` of an ID token. The ID token is issued for the RP to verify login, not to call a Resource Server.

### Nonce

`nonce` in the ID token must match the value the RP generated and stored in the transaction. Nonce binds the ID token to the authentication request, reducing the risk of an old token or a token from another transaction being injected into the callback.

Do not use `state` in place of `nonce`:

- `state` links the authorization response to the browser transaction and prevents CSRF.
- `nonce` binds the ID token to the authentication request.
- PKCE binds the authorization code to the client that initiated the transaction.

These three values address different risks.

## 10. Checking Time and Authentication Conditions

The RP needs to synchronize its clock using a trusted source. Clock skew should be small and explicitly configured.

Example ID token payload:

~~~json
{
  "iss": "https://identity.example.net",
  "sub": "00u7a91c",
  "aud": "customer-portal",
  "iat": 1796388000,
  "exp": 1796391600,
  "nonce": "<nonce-from-transaction>"
}
~~~

Do not use the example timestamps as production configuration. Check:

- `exp` has not passed.
- `iat` is not too far in the future.
- `nbf`, if present, has taken effect.
- `auth_time` satisfies `max_age` if requested.
- The ID token belongs to the current transaction, not an old callback.

If the ID token is expired or the nonce is wrong, reject the login. Do not configure a large clock skew to mask clock errors; fix time synchronization instead.

## 11. Verifying UserInfo If Used

The RP can call the UserInfo endpoint with an access token to retrieve additional profile claims. When using UserInfo:

1. Send the access token via the `Authorization` header according to the issued token type.
2. Call the UserInfo endpoint taken from the trusted issuer's metadata.
3. Verify TLS and response format.
4. Compare `sub` in the UserInfo response with `sub` in the verified ID token.
5. If the two values do not match, discard the UserInfo claims and treat the response as a security error.

Do not use email or display name in UserInfo as a substitute for subject. `sub` is the protocol identifier to link UserInfo with the ID token.

## 12. Using the `(iss, sub)` Pair as the External Identity Key

In OIDC, `sub` is the subject identifier issued by the issuer. This value is unique only within the scope of the issuer. Two different issuers can issue the exact same `sub` string to two different people.

Example:

| Issuer (`iss`) | Subject (`sub`) | External Identity |
|---|---|---|
| `https://identity-a.example.net` | `user-17` | `(issuer-A, user-17)` |
| `https://identity-b.example.net` | `user-17` | `(issuer-B, user-17)` |

The two rows above are two distinct external identities. Do not use `sub` alone as a global key.

Logical key:

~~~text
external_identity_key = (canonical_issuer, subject)
~~~

`canonical_issuer` is the verified issuer identifier stored consistently. Do not arbitrarily lowercase, trim, or transform issuer/subject in ways that produce keys differing from protocol values. Compare according to OIDC's exact comparison rules and the configured issuer URI.

### Why Not Use Email as the Key?

Emails can change, be unverified, be reassigned to someone else, or collide across multiple IdPs. `email_verified=true` is a signal about the email verification state according to the OP; it does not make email an immutable identifier and does not prove two accounts belong to the same owner.

Do not automatically link accounts merely because:

- Email addresses from two issuers are identical.
- Display names are identical.
- Profile pictures are identical.
- The user claims the two accounts belong to the same person.

Email can be used for display or to assist account lookup, but identity linking decisions must rely on verified external identities and a controlled linking workflow.

## 13. Data Model for External Identity

Separate the internal principal from identities managed by issuers. An internal principal can link multiple external identities; each `(iss, sub)` pair may be linked to at most one principal.

Illustrative logical schema:

~~~sql
CREATE TABLE external_identity (
  id                 VARCHAR(64) PRIMARY KEY,
  issuer             VARCHAR(512) NOT NULL,
  subject            VARCHAR(255) NOT NULL,
  local_user_id      VARCHAR(64) NOT NULL,
  linked_at          TIMESTAMP NOT NULL,
  linked_by          VARCHAR(64) NOT NULL,
  status             VARCHAR(16) NOT NULL,
  UNIQUE (issuer, subject)
);
~~~

This is an illustrative model; data types, lengths, and syntax depend on the database engine. Key points:

- Have a unique constraint on `(issuer, subject)`.
- `local_user_id` references the internal principal.
- Record the timestamp and actor who performed the link for auditing.
- Have an active/disabled status or a controlled unlink mechanism.
- Do not store access tokens/ID tokens as long-term identity data.
- Do not store raw tokens in logs or identity lookup columns.

If the issuer can exceed column limits or the system needs canonical URI matching, choose a schema large enough to hold valid values and test the unique constraint against the database's collation/case sensitivity.

## 14. First-Time Login: Creating or Finding the Principal

After the ID token has been fully verified:

1. Extract verified `iss` and `sub`.
2. Look up the external identity by `(iss, sub)`.
3. If an active record exists, load the corresponding internal principal.
4. If none exists, apply the new-user registration policy.
5. If self-registration is allowed, create the principal and external identity in the same data transaction.
6. If the email already exists but the external identity does not, do not automatically merge accounts.
7. Create the application session after both principal and policy are valid.

Pseudocode:

~~~text
claims = validate_id_token(id_token, transaction)
issuer = claims.iss
subject = claims.sub

identity = find_external_identity(issuer, subject)

if identity exists and identity.status == ACTIVE:
    principal = load_local_user(identity.local_user_id)
else:
    principal = apply_registration_policy(claims)
    if registration_allowed:
        create_principal_and_external_identity_atomically(
            principal,
            issuer,
            subject
        )
    else:
        stop_and_require_account_recovery_or_invitation()

create_application_session(principal)
~~~

Do not create a session before finishing ID token verification. When creating the principal and external identity, use a transaction or idempotent operation to avoid duplicate records if the callback is resent.

## 15. Linking an OIDC Identity to a Logged-In Account

Account linking differs from first-time login. The user already has an internal principal and wants to add an external identity so they can sign in with that method in the future.

Safe flow:

1. The user is logged into the current internal account.
2. The application requires re-authentication or step-up authentication per risk level.
3. The user selects Link Login Account.
4. The RP creates a new linking transaction with `state`, `nonce`, PKCE, and target issuer.
5. The user authenticates at the second OP.
6. The RP handles the callback and fully verifies the ID token.
7. The RP extracts `(iss, sub)` from the verified ID token.
8. Verify this pair is not already linked to another principal.
9. Clearly display the issuer/account being linked and require confirmation.
10. Write the external identity to the current principal using a transaction with a unique constraint.
11. Record an audit event and notify the user per policy.

Linking must be initiated from an authenticated session and bound to the current principal server-side. Do not accept `local_user_id` from query parameters/callbacks to decide the target account.

### Re-Authentication and Step-Up

For operations that change login methods, require the user to re-prove control over the current account. Depending on risk, you may require:

- Re-authentication with current credentials.
- MFA or a stronger method.
- `max_age` to request recent authentication from the OP.
- Checking `auth_time` in the ID token.
- Confirmation via a registered notification channel.

Do not treat having an old active session as sufficient for high-impact identity-linking operations.

## 16. Preventing Account Takeover and Link Collision

Cases that must be rejected:

| Scenario | Behavior |
|---|---|
| `(iss, sub)` is already linked to another principal | Reject; do not automatically transfer the external identity to the new account. |
| ID token has an email matching the current account without link proof | Do not link automatically. |
| User has no valid internal session | Do not allow the link operation. |
| Linking transaction expired or state invalid | Reject callback. |
| Nonce in ID token does not match | Reject ID token. |
| Issuer is not in the linking transaction's allowlist | Reject. |
| Audience does not contain `client_id` | Reject ID token. |
| Subject is empty or missing | Reject. |
| Two concurrent requests attempt to link the same external identity | Unique constraint allows only one operation to succeed. |

If the `(iss, sub)` pair already belongs to another account, resolution must go through account recovery or verified support, not automatic link reassignment. This prevents attackers from seizing a login identity by initiating linking first.

## 17. Pairwise Subject Identifiers

Some OPs use pairwise subject identifiers: the same person may receive different `sub` values across different sectors/clients. This is a privacy protection mechanism that reduces the ability of different RPs to correlate the same user's activity.

Implications:

- Do not assume a person has the same `sub` across all clients.
- Do not use `sub` to track users across RPs.
- If an application has multiple client IDs or sector identifiers, define the identity linking policy within the appropriate issuer/client scope.
- If an OP issues different subjects per client, account linking must use a workflow that proves both identities; do not infer the same person solely from profile/email.

Within an RP, `(iss, sub)` is the external identity key for the issuer and subject the RP receives. If the OP changes subjects by sector, the RP must treat them as distinct external identities unless a verified account-linking mechanism is used.

## 18. Unlinking and External Identity Lifecycle

Users or administrators may need to remove an external identity. Unlinking needs protection similar to linking:

1. Identify the current principal from the verified session.
2. Require re-authentication/step-up if the operation carries risk.
3. Display the identity to be removed, including the trusted issuer and minimal identifying info.
4. Check whether the account still has another valid login method.
5. Remove the link via a transaction and audit it.
6. Revoke related sessions/grants if required by policy.
7. Send a security notification when appropriate.

Do not allow users to remove their last login method if doing so makes the account unrecoverable, unless a verified alternative recovery flow exists.

Unlinking in the application does not necessarily revoke consent/grants at the OP. If granted permissions need to be revoked, execute the corresponding revocation procedure; deleting the external identity mapping and revoking tokens are two distinct actions.

## 19. Handling Multiple Issuers and Issuer Mix-Up

If the RP supports multiple OPs, each linking transaction must explicitly record the expected issuer. Callbacks must not dynamically pick an issuer based on an unverified `iss` or a browser-supplied URL.

Controls:

- Select issuers from a registry/allowlist.
- Bind issuer, metadata, and token endpoint to the transaction.
- Use separate `state`, `nonce`, and PKCE for each transaction.
- Verify the authorization response issuer per RFC 9207 if supported.
- Send the code to the token endpoint of the matching issuer.
- Verify `iss` in the ID token matches the expected issuer.
- Namespace the JWKS cache by issuer.

If the response comes from an issuer different from the transaction, reject it and log an audit event. Do not try sending the same authorization code to another issuer's token endpoint.

## 20. Post-Login Session Management

Only after the ID token is valid and the principal has been identified does the RP create an application session.

Sessions should:

- Be freshly created after login to prevent session fixation.
- Use `Secure`, `HttpOnly`, and `SameSite` cookies suited to the application flow.
- Have idle and absolute timeouts.
- Be revocable upon user logout, account link/unlink, or incident.
- Not contain raw ID tokens or access tokens unless needed.
- Be bound to the internal principal, not using email as the session subject key.
- Have audit events for login, link, unlink, and recovery.

The ID token has its own lifetime and does not need to serve as the session cookie. The RP can create its own application session after completing OIDC verification.

## 21. Test Suite for ID Token Validation

Create test fixtures using a test issuer and non-sensitive signing keys. Do not use production tokens or private keys.

| ID | Fixture | Expected Result |
|---|---|---|
| IDV-01 | Valid signature, matching issuer/audience/time/nonce | Accept. |
| IDV-02 | Invalid signature | Reject. |
| IDV-03 | `alg=none` or algorithm outside allowlist | Reject. |
| IDV-04 | `iss` differs from transaction issuer | Reject. |
| IDV-05 | `aud` does not contain `client_id` | Reject. |
| IDV-06 | Multiple audiences but `azp` does not match `client_id` | Reject per OIDC validation. |
| IDV-07 | `exp` in the past | Reject. |
| IDV-08 | `iat` in the future beyond clock skew | Reject. |
| IDV-09 | Nonce does not match transaction | Reject. |
| IDV-10 | Missing `sub` or empty `sub` | Reject. |
| IDV-11 | `kid` missing from JWKS after refresh | Reject. |
| IDV-12 | JWKS fetched from another issuer | Do not use that key; reject. |
| IDV-13 | `auth_time` too old when request included `max_age` | Reject or require re-authentication per policy. |
| IDV-14 | UserInfo `sub` differs from ID token `sub` | Discard UserInfo claims and treat as error. |

## 22. Test Suite for Account Linking

| ID | Scenario | Expected Result |
|---|---|---|
| LINK-01 | New external identity, user has re-authenticated | Link to current principal after confirmation. |
| LINK-02 | `(iss, sub)` pair already belongs to current principal | Report already linked; idempotent operation per policy. |
| LINK-03 | `(iss, sub)` pair belongs to another principal | Reject, do not transfer link automatically. |
| LINK-04 | Duplicate email but `(iss, sub)` not yet linked | Do not automatically merge accounts. |
| LINK-05 | Linking callback without internal session | Reject. |
| LINK-06 | Invalid/expired/used state | Reject callback. |
| LINK-07 | Nonce mismatch | Reject ID token. |
| LINK-08 | Callback issuer differs from selected issuer | Reject issuer mix-up. |
| LINK-09 | Two concurrent requests link the same `(iss, sub)` | Only one transaction creates the unique mapping. |
| LINK-10 | Unlink last identity without recovery | Block or require setting up a recovery method first. |
| LINK-11 | Link succeeds | Audit event and notification emitted per policy. |
| LINK-12 | User attempts to pass another `local_user_id` via callback | Ignore caller value; use principal bound to server-side session. |

## 23. Safe Logging and Auditing

Should log:

- Correlation ID and transaction ID.
- Configured issuer ID.
- Coded validation outcomes: signature, issuer, audience, nonce, expiry.
- External identity fingerprint or internal external-identity ID.
- Internal principal ID once determined.
- Link/unlink action and outcome.
- Acting actor, timestamp, and re-authentication status.
- Coded rejection reason without disclosing other accounts' information.

Do not log:

- Raw ID tokens, access tokens, refresh tokens, or authorization codes.
- `code_verifier`, client secrets, or private keys.
- Full UserInfo responses containing unnecessary PII.
- Full emails/subjects in metric labels or public logs.

Audit logs must allow investigating who linked which identity to which principal, while restricting access and retention per data policy.

## 24. Acceptance Criteria

The practice is considered passing when:

- The RP only uses configured issuers with verified metadata.
- The Authorization Code Flow uses PKCE `S256`, `state`, and `nonce`.
- Callbacks are bound to the initiated transaction and issuer.
- ID token signatures are verified using JWKS from the right issuer.
- Claims `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`, and `azp` are checked per OIDC Core.
- ID tokens are not used as access tokens to call APIs.
- External identities are stored by `(iss, sub)` with a unique constraint.
- First-time login does not automatically merge accounts merely due to duplicate email.
- Account linking requires a valid internal session, re-authentication, and confirmation.
- An external identity pair already belonging to another principal is rejected.
- Callback replay, nonce mismatch, and issuer mix-up are all blocked.
- Unlinking is audited and does not remove the last recovery method.
- Logs do not contain tokens, authorization codes, verifiers, or secrets.
- Both IDV and LINK test suites pass valid and rejection cases.

## 25. Common Mistakes and How to Avoid Them

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Only decoding the ID token | Unverified claims can be forged. | Verify signature and claims per OIDC Core. |
| Only checking the signature | Token could be intended for another client/issuer. | Check `iss`, `aud`, expiration, nonce, and related conditions. |
| Using ID token to call APIs | Confuses authentication with authorization. | APIs accept only access tokens with the right audience. |
| Using `sub` alone | Two issuers can issue the same subject. | Use the `(iss, sub)` pair. |
| Using email as unique identity | Emails change, collide, or are unverified. | Use the external identity key and an account-linking flow. |
| Auto-linking by matching email | Account takeover or accidental merge. | Require authentication of both the current account and the new identity. |
| Not checking nonce | An ID token from another transaction can be injected. | Store and match nonce per transaction. |
| Using state instead of nonce | Misses ID token binding. | Use `state`, `nonce`, and PKCE in their distinct roles. |
| Letting callback choose token endpoint | Authorization code may be sent to the wrong issuer. | Bind the endpoint to the transaction server-side. |
| Missing unique constraint | Two concurrent requests could link the same identity to two accounts. | Unique constraint on `(iss, sub)` and conflict handling. |
| Linking without re-authentication | Someone hijacking an old session can add their login method. | Step-up/re-authentication before link/unlink. |

## 26. Key Principles to Remember

1. An ID token proves the authentication result to the OIDC client; it is not an access token.
2. The RP must verify signatures using keys from the trusted issuer's JWKS.
3. `iss` must match the expected issuer; `aud` must contain `client_id`.
4. `nonce` binds the ID token to the authentication request; `state` prevents CSRF and binds callbacks; PKCE protects the authorization code.
5. `sub` is unique only within an issuer; the external identity key is `(iss, sub)`.
6. Email, display name, and avatar are not safe identity keys for auto-merging accounts.
7. Account linking requires a valid current session, re-authentication/step-up, and explicit confirmation.
8. An external identity already belonging to another principal must go through verified recovery, not automatic link reassignment.
9. Pairwise subjects may differ across clients/sectors; do not assume identical subjects across RPs.
10. Create an application session only after the ID token and account mapping are verified.

ID token verification and account linking are two related steps with distinct security decisions. OIDC validation proves the issuer issued the token for the right client and subject; account linking decides which internal principal that subject maps to. Using `(iss, sub)` as the key, enforcing re-authentication, and controlling unique mappings prevent identity confusion and account takeover.
