# Comparing `sub` Between UserInfo and the ID Token

In OpenID Connect (OIDC), a client can receive an ID token at the token endpoint and then use an access token to call the UserInfo endpoint to fetch additional information about the user. Both responses must refer to the same subject. OIDC specifies that the `sub` claim in the UserInfo response **MUST** exactly match the `sub` claim in the ID token of the same authentication transaction. If `sub` is missing or the two values differ, the client must not use the UserInfo claims as data belonging to the logged-in user.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 used for authorization from OIDC used for authentication, explore authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses applied to web, mobile, and service applications. The content applies at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## 1. Roles of the ID Token and UserInfo

OIDC adds a user authentication layer on top of OAuth 2.0. In the Authorization Code Flow, the client typically receives an ID token and an access token after exchanging the authorization code.

- **ID token** is a JWT issued by the OpenID Provider for the client to verify the authentication result. The `sub` claim identifies the subject within the scope of the issuer.
- **Access token** is a credential issued to call a protected resource, in this case the UserInfo endpoint.
- **UserInfo endpoint** is a protected resource that returns claims about the user according to granted permissions and the OpenID Provider's policies.

The ID token and the UserInfo response are two data sources with different roles. The client verifies the ID token to accept the login result. Afterward, the client can retrieve additional profile attributes from UserInfo. Having UserInfo return an email or display name that matches the information in the ID token does not replace the requirement to compare `sub`.

| Component | Purpose | How to verify/use |
|---|---|---|
| ID token | Confirms the OIDC authentication result to the client | Verify signature, issuer, audience, expiration, nonce, and other OIDC conditions; extract the verified `sub`. |
| Access token | Grants access to the UserInfo endpoint | Send via the `Authorization: Bearer` header; do not substitute the ID token. |
| UserInfo response | Provides additional claims of the same subject | Require `sub` to be present; compare exactly with `sub` in the ID token before using other claims. |

## 2. `sub` Is the Subject Identifier Within the Issuer Scope

The `sub` (Subject Identifier) claim is a stable, non-reusable identifier within the scope of an issuer according to OIDC rules. It is a machine-readable identifier, not necessarily a username, email, phone number, or display name.

For example, a verified ID token contains:

```json
{
  "iss": "https://login.example.test",
  "sub": "00u7a9b2c3d4e5f6g7h8",
  "aud": "planner-web",
  "exp": 1893456000,
  "iat": 1893452400
}
```

The application uses `sub` to identify the subject within this issuer. An OIDC account identifier should be bound to the `(iss, sub)` pair, because the same `sub` string across two different issuers does not automatically refer to the same person.

### Public and pairwise subject identifiers

An OpenID Provider may issue a public subject identifier or a pairwise subject identifier:

- **Public subject:** the same `sub` value may be used across multiple clients of the same issuer, according to provider policy.
- **Pairwise subject:** the provider generates different `sub` values for different sectors/clients to limit the ability of applications to correlate user activity with one another.

Therefore, two different applications may receive different `sub` values for the same user. This does not change the rule within a single OIDC transaction: the UserInfo response called with the access token bound to that client and subject must return a `sub` that matches the `sub` in the ID token verified by the client exactly. Do not compare `sub` across different clients or sectors to conclude that two accounts are the same.

## 3. Mandatory Rule of OIDC Core

OIDC Core, in the UserInfo Response Validation section, specifies that `sub` in the UserInfo response **MUST** match `sub` in the ID token exactly. This is a mandatory check, not an optional recommendation.

The client must apply the following rules:

1. Verify the ID token first and extract `sub` from the verified payload.
2. Call the UserInfo endpoint using the access token from the same transaction/client.
3. Verify that the UserInfo response contains the `sub` claim.
4. Compare the `sub` values using an exact, case-sensitive string comparison.
5. Only use UserInfo claims if `sub` matches.
6. If `sub` is missing or does not match, discard the entire UserInfo response and do not attach any claim from that response to the current user.

Do not normalize the two values before comparing. Do not trim whitespace, change letter casing, decode, hash, or perform fuzzy matching. OIDC requires an exact match; any transformation could mistakenly treat two different subjects as the same.

## 4. Correct Workflow: Verify ID Token Then Call UserInfo

Common workflow with the Authorization Code Flow:

1. The client initiates the Authorization Code Flow with the `openid` scope and required profile scopes; use PKCE according to client type and current security practices.
2. The OpenID Provider authenticates the user and returns an authorization code via the redirect URI.
3. The client verifies `state`, exchanges the code at the token endpoint, and receives an ID token and access token.
4. The client verifies the ID token: signature, `iss`, `aud`, expiration, `nonce` if present, and other OIDC conditions.
5. The client temporarily stores the verified `iss` and `sub` for the current transaction.
6. The client calls the UserInfo endpoint over HTTPS using the access token in the Authorization header.
7. The client checks the response structure and requires `sub` to be present.
8. The client compares UserInfo `sub` exactly with ID token `sub`.
9. Only if they match does the client accept permitted claims from UserInfo and apply profile update policies.
10. If they do not match or `sub` is missing, the client rejects the response, does not update identity/profile, and handles it as a security or integration error.

```mermaid
sequenceDiagram
    actor U as User
    participant C as OIDC client
    participant OP as OpenID Provider
    participant UI as UserInfo endpoint
    U->>C: Start login
    C->>OP: Authorization Code request (scope openid, PKCE)
    OP-->>C: Authorization code
    C->>OP: Exchange code + code_verifier
    OP-->>C: ID token + access token
    C->>C: Verify ID token and extract (iss, sub)
    C->>UI: GET /userinfo with Bearer access token
    UI-->>C: UserInfo response containing sub and claims
    C->>C: Match UserInfo.sub with ID token.sub
    alt sub matches exactly
        C->>C: Accept claims per scope and policy
    else sub missing or different
        C->>C: Reject entire UserInfo response
    end
```

The key point is ordering. Do not call UserInfo and then use that response to decide which ID token to trust. The authoritative identity for comparison must come from the verified ID token of the current transaction.

## 5. Calling the UserInfo Endpoint Properly

The client retrieves the UserInfo URL from the metadata of a trusted OpenID Provider, typically via OIDC Discovery. The connection must use HTTPS and verify the certificate and hostname. The access token is sent in the Authorization header, for example:

```http
GET /userinfo HTTP/1.1
Host: login.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Do not put the access token in the query string. Do not write the token into logs, analytics, or traces. The client only calls the endpoint retrieved from the metadata of the configured and verified issuer; do not take an arbitrary URL provided by user input or unverified tokens.

The UserInfo endpoint may return JSON or a signed/encrypted response depending on provider capabilities and configuration. If the response is signed or encrypted, the client must process it according to OIDC and the corresponding metadata, verifying the signature/decrypting according to trusted configuration before using claims. Regardless of response format, the `sub` comparison rule still applies.

## 6. Example of a Valid Response

Suppose the verified ID token has:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-7f31a2",
  "aud": "planner-web",
  "exp": 1893456000,
  "iat": 1893452400
}
```

The UserInfo endpoint returns:

```json
{
  "sub": "user-7f31a2",
  "name": "Nguyen An",
  "given_name": "An",
  "family_name": "Nguyen",
  "email": "an@example.test",
  "email_verified": true,
  "picture": "https://images.example.test/profile/7f31a2.png"
}
```

The two `sub` values are identical. The client may proceed to use the additional claims according to granted scopes and the application's profile policy. This does not mean every claim must overwrite internal data; the application still needs rules for authoritative data sources, update timing, and appropriate consent.

## 7. Examples of Invalid Responses

### Different `sub`

Verified ID token:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-7f31a2",
  "aud": "planner-web"
}
```

UserInfo response:

```json
{
  "sub": "user-91bd44",
  "name": "Nguyen An",
  "email": "an@example.test"
}
```

The client must reject the entire UserInfo response. Do not take `name` or `email` from this response and attach them to the session of `user-7f31a2`, even if the email looks right. A mismatch can indicate a token used in the wrong context, bad caching, issuer/client misconfiguration, a provider integration bug, or an attack.

### Missing `sub`

```json
{
  "name": "Nguyen An",
  "email": "an@example.test"
}
```

This response does not satisfy OIDC UserInfo requirements because `sub` is missing. The client cannot prove the claims belong to the same subject as the ID token, so it must reject the response.

### `sub` differs only by case

```json
// ID token
{ "sub": "User-7F31A2" }

// UserInfo
{ "sub": "user-7f31a2" }
```

The two values are not identical. The client must not lowercase them or perform a case-insensitive comparison to accept the response.

## 8. Why Not Match by Email or Name?

Email, display name, and phone number are profile attributes, not OIDC linking keys replacing `sub`.

- Email can change, be reassigned to someone else, or be unverified.
- Display names can collide and are frequently changed by users themselves.
- Phone numbers can change owners or change over time.
- Two different issuers may return the same email for two different subjects.

Applications should use `(iss, sub)` as the linking identifier key for OIDC accounts. If account linking by email is needed, there must be a dedicated process to verify ownership and handle conflicts; do not automatically merge accounts just because the email in UserInfo matches an internal email.

The `email_verified: true` claim has meaning relative to the issuer and provider policy, but does not replace the `sub` check. Similarly, UserInfo returning the same `name` or `picture` as old data does not prove the response belongs to the right session.

## 9. Scopes and UserInfo Claim Limits

OIDC scopes determine which claim groups a client may request. For example:

| Scope | Commonly associated claim group |
|---|---|
| `openid` | Required to identify the request as OIDC; enables issuing an ID token. |
| `profile` | Profile claims such as `name`, `family_name`, `given_name`, `picture`, `locale`, and related claims. |
| `email` | `email` and `email_verified`. |
| `address` | `address` claim. |
| `phone` | `phone_number` and `phone_number_verified`. |

Requesting a scope does not guarantee the provider will return every claim. The user may not consent to certain permissions, data may not exist, or the provider may have restrictive policies. Clients must handle missing claims gracefully and not fill in guessed values.

`sub` is a mandatory claim of the UserInfo response per OIDC, independent of whether the client requested `profile` or `email`. The client must not skip matching `sub` just because it needs a specific profile claim.

## 10. Handling a `sub` Mismatch

When UserInfo `sub` is missing or differs from ID token `sub`, apply fail-closed handling:

1. Do not use any claim in that response.
2. Do not update name, email, picture, tenant, role, or account attributes based on the response.
3. Do not link or merge accounts based on email or profile information in the response.
4. Log a security error with an event code and internal request/correlation ID; do not log the access token, ID token, or full sensitive response.
5. Check whether the access token was issued by the right issuer/client and sent to the right UserInfo endpoint.
6. Check token caches, UserInfo caches, session mappings, and account switching within the same browser/device.
7. Investigate provider configuration errors, sector identifier/pairwise subject issues, or integration bugs; do not automatically ignore the mismatch to continue logging in.
8. If there are signs of token misuse or session mix-up, halt the transaction, terminate related sessions, and investigate under incident response procedures.

It is not always necessary to lock a user account over a single mismatch; it may be an integration or caching bug. However, the response must be rejected and must not be used as identity data for the current session.

## 11. Caching and Account State

UserInfo can be cached to reduce endpoint calls, but caching must be bound to the proper authentication context. Do not cache solely by email or display name. Cache keys should be tied to the issuer, subject, and necessary client/tenant attributes according to the system model.

Principles:

- Do not use a previous account's UserInfo cache after a user switches accounts.
- Clear or isolate cache upon logout, issuer switch, tenant switch, or identity re-linking.
- Consider cache TTL based on claim sensitivity and volatility.
- Do not treat cached profile data as proof that the current access token is still valid.
- Do not use UserInfo in place of API permission checks; scopes and resource permissions must still be enforced by the Resource Server.

If a new UserInfo response has a `sub` different from the cache key, do not update the cache with that response. Record the mismatch and require re-verification of the transaction per policy.

## 12. Test Matrix

| Test case | ID token `sub` | UserInfo `sub` | Expected result |
|---|---|---|---|
| 1. Exact match | `user-a` | `user-a` | Accept response if other checks pass. |
| 2. Different subject | `user-a` | `user-b` | Reject entire UserInfo response. |
| 3. UserInfo missing `sub` | `user-a` | Absent | Reject response. |
| 4. Different casing | `User-A` | `user-a` | Reject; do not normalize. |
| 5. Different whitespace | `user-a` | `user-a ` | Reject; do not trim to force a match. |
| 6. Same email but different `sub` | `user-a` | `user-b`, same email | Reject; email does not replace subject. |
| 7. Unverified ID token | Untrusted | `user-a` | Do not call or do not accept UserInfo before verifying the ID token. |
| 8. Access token from different transaction/account | `user-a` | `user-b` | Reject; investigate token/session mix-up. |
| 9. Valid signed UserInfo response, different `sub` | `user-a` | `user-b` | Still reject due to mismatch; a valid signature does not replace subject matching. |
| 10. Pairwise subject on another client | Subject of client A | Subject of client B | Do not compare across clients; each transaction must match the ID token and UserInfo of the same client/issuer context. |

## 13. Common Implementation Mistakes

- **Only verifying the ID token signature and trusting any UserInfo:** `sub` must be matched before using UserInfo claims.
- **Calling UserInfo with an ID token:** The UserInfo endpoint is called with an access token per OIDC.
- **Using email as the identifier key:** Email is a mutable attribute; use `(iss, sub)` to link OIDC identities.
- **Skipping `sub` if profile claims look valid:** OIDC requires `sub` and an exact match.
- **Comparing `sub` case-insensitively:** Can merge two distinct subjects.
- **Trimming or normalizing `sub`:** Violates OIDC's exact match requirement.
- **Comparing against another client's `sub`:** Pairwise subjects can differ per client/sector.
- **Using UserInfo to decide API permissions:** UserInfo provides profile claims; APIs still require access tokens and separate permission checks.
- **Caching by email:** Can mix profiles when emails change or collide.
- **Dismissing mismatches as display bugs:** A mismatch is an identity binding failure that requires rejecting the response and investigating.

## 14. Key Takeaways

OIDC requires `sub` in the UserInfo response to match `sub` in the ID token of the same transaction identically. The client must verify the ID token first, call UserInfo with an access token over HTTPS, check that the response has `sub`, and perform an exact comparison before using other claims. If `sub` is missing or different, reject the entire UserInfo response; do not use email, name, or phone number as a substitute for this check. Use the `(iss, sub)` pair to link OIDC accounts and note that pairwise subjects can differ across clients/sectors. UserInfo supplements profile data; it does not replace ID token validation or API authorization.

## Reference Standards

- OpenID Connect Core 1.0 — sections 5.3 UserInfo Endpoint and 5.3.2 UserInfo Response Validation.
- OpenID Connect Core 1.0 — section 2 ID Token and Subject Identifier.
- OpenID Connect Discovery 1.0 — metadata and `userinfo_endpoint`.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
