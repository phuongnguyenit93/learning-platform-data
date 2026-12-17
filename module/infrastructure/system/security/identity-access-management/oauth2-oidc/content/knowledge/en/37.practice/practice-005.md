# Calling UserInfo and Comparing the Subject

OpenID Connect provides the UserInfo Endpoint so a client can retrieve claims about the End-User after obtaining an access token. This practice walks through discovering the endpoint from a trusted issuer's metadata, calling the endpoint with an access token, reading the response, and comparing the `sub` claim against `sub` in the verified ID token. This comparison is critical: the UserInfo response must describe the exact same End-User confirmed by the ID token. If the two subjects do not match, the client must reject the UserInfo result and must not use the returned claims to update profiles or link accounts.

UserInfo is a protected resource. The client sends the access token in the HTTP `Authorization` header per Bearer Token Usage. Do not send an ID token instead of an access token, do not put tokens in the URL, and do not call UserInfo before verifying the ID token in the authentication flow. UserInfo may return additional or updated profile claims depending on scope, consent, and OP policy; those claims do not replace the subject identifier.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and covers authorization code, PKCE, scope, access token and ID token, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The practical content uses general protocols and HTTP, independent of Java, Spring, or Spring Security.

## 1. Practice Objectives

After this lesson, you can:

1. Retrieve `userinfo_endpoint` from verified OpenID Provider metadata.
2. Distinguish an ID token and an access token, choosing the right token to call UserInfo.
3. Call the UserInfo Endpoint over HTTPS using `Authorization: Bearer`.
4. Verify HTTP status, content type, response body, and the `sub` claim.
5. Perform an exact comparison between `sub` from UserInfo and `sub` from the verified ID token.
6. Reject responses on subject mismatch, invalid token, or malformed response format.
7. Store only necessary claims, respect scope/consent, and avoid logging PII or tokens.

## 2. Flow Diagram to Execute

Before calling UserInfo, the client has already completed the OpenID Connect Authorization Code Flow and verified the ID token. This lesson begins at the point where the client holds both a valid ID token and the corresponding access token.

```mermaid
sequenceDiagram
    participant C as OIDC Client
    participant OP as OpenID Provider
    C->>OP: Discovery metadata from trusted issuer
    OP-->>C: issuer, userinfo_endpoint, jwks_uri, ...
    Note over C: Complete Authorization Code + PKCE
    OP-->>C: ID token + access token
    C->>C: Verify ID token and store expected sub
    C->>OP: GET UserInfo + Authorization: Bearer access_token
    OP->>OP: Verify access token and scope
    OP-->>C: UserInfo claims, including sub
    C->>C: Compare UserInfo sub with ID token sub
    alt Subject matches
        C->>C: Accept permitted and required claims
    else Subject does not match
        C->>C: Reject response, do not update profile
    end
```

UserInfo is not an endpoint for exchanging authorization codes, refreshing tokens, or verifying access tokens as a substitute for the token/introspection endpoint. It is an endpoint that returns End-User claims when permitted by the access token.

## 3. Preparing Data and Configuration

In a test environment, prepare the following values from the client registration and approved issuer:

| Value | Source | Purpose |
|---|---|---|
| `issuer` | Application trust configuration | Identifies the OP accepted by the application. |
| `userinfo_endpoint` | Discovery metadata of the exact issuer | URL for calling UserInfo. |
| `client_id` | Client registration | Identifies the OIDC client in the authorization flow. |
| `id_token` | Received token response | Verifies identity and provides expected `sub`. |
| `access_token` | Received token response | Credential for calling UserInfo. |
| `scope` | Authorization request/grant | Determines the set of claims that may be returned. |

Do not infer the UserInfo URL by concatenating strings onto the issuer. Read metadata from a trusted discovery endpoint, verify TLS, and match the returned `issuer` against the configured issuer. If the metadata lacks `userinfo_endpoint`, the OP may not support UserInfo or the current configuration may have it disabled.

Simplified metadata example:

```json
{
  "issuer": "https://id.example.test",
  "authorization_endpoint": "https://id.example.test/authorize",
  "token_endpoint": "https://id.example.test/token",
  "jwks_uri": "https://id.example.test/keys",
  "userinfo_endpoint": "https://id.example.test/userinfo"
}
```

This is illustrative data. In real systems, use the exact metadata retrieved from the configured issuer and check endpoints against trust policy.

## 4. Choosing the Right Token: Access Token, Not ID Token

ID tokens and access tokens serve different purposes:

| Token | Intended For | Used For | Send to UserInfo? |
|---|---|---|---|
| ID token | OIDC client / Relying Party | Proves authentication result and contains OP-confirmed subject | No. |
| Access token | Resource Server / protected resource | Grants resource access per grant, scope, and audience | Yes, if the access token was issued to access UserInfo per the OP profile. |
| Refresh token | Authorization Server token endpoint | Requests new access tokens per grant | No. |

Do not send an ID token in the `Authorization` header to UserInfo. An ID token is an assertion for the client, not an access credential for a protected resource. Do not send a refresh token to UserInfo or business APIs.

Before calling UserInfo, the OIDC client must verify the ID token according to OpenID Connect Core, including applicable checks such as signature, `iss`, `aud`, `exp`, `nonce`, and `azp`. Only after verification succeeds should `sub` be extracted as `expected_sub` for comparison.

## 5. Scopes and Receivable Claims

UserInfo returns only claims permitted by the OP based on scope, consent, policy, and claims requests. Common OIDC scopes:

| Scope | Typically Related Claim Group | Example Claims |
|---|---|---|
| `openid` | Activates OIDC; requests authentication | `sub` in ID token; UserInfo requires an access token and OP support. |
| `profile` | Basic profile info | `name`, `given_name`, `family_name`, `preferred_username`, `picture`, `locale`, `updated_at`. |
| `email` | Email | `email`, `email_verified`. |
| `address` | Address | `address` object. |
| `phone` | Phone number | `phone_number`, `phone_number_verified`. |

The actual claims returned depend on the OP, consent, claims request, and policy. Clients must not assume every claim is present or that a scope always yields the same set of claims.

Request only scopes needed for product purposes. If the application only needs the subject and display name, do not request `address` or `phone` just because the provider supports them. If the OP returns fewer claims than expected, inspect the granted scopes and consent rather than guessing missing data.

## 6. Step 1 — Verify the ID Token and Extract Expected Subject

Before calling UserInfo, verify the ID token against the current issuer/client. At a minimum, ensure:

- Valid signature under a trusted key and allowed algorithm.
- `iss` matches the configured issuer exactly.
- `aud` contains the application's client ID.
- `exp` has not expired; other time claims are checked per profile.
- `nonce` matches the transaction if the authorization request sent a nonce.
- `azp` is checked when required by OIDC conditions.

After verification, store `sub` in the authentication transaction/session context. Do not take expected subject from request parameters, form fields, client-created cookies, or an unverified ID token.

Logical object example:

```json
{
  "validated_identity": {
    "issuer": "https://id.example.test",
    "subject": "user-8f2a",
    "client_id": "web-portal",
    "id_token_validated": true
  }
}
```

This object illustrates internal validation output only. Do not accept `id_token_validated: true` sent from the browser for backend trust; verification state must be created and stored within a trusted component.

## 7. Step 2 — Call the UserInfo Endpoint

UserInfo is typically called using HTTP GET with the access token in the `Authorization` header:

```http
GET /userinfo HTTP/1.1
Host: id.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
```

Illustrative curl command example:

```bash
curl --request GET \
  --url "https://id.example.test/userinfo" \
  --header "Authorization: Bearer ${ACCESS_TOKEN}" \
  --header "Accept: application/json"
```

Do not replace the URL with user-supplied input. In real implementations, get the URL from verified metadata. Avoid placing tokens directly in command history, shell traces, process listings, or tool logs; the example above uses an environment variable for illustration, while production environments should use proper secret handling.

Transport requirements:

- Use HTTPS and verify TLS certificate/hostname.
- Do not follow redirects to unapproved hosts; avoid leaking bearer tokens.
- Set connect/read/overall timeouts.
- Bound response size and content type.
- Do not send access tokens in query strings or URL fragments.
- Do not write the `Authorization` header into access logs, tracing, or error reports.
- Send the token only to the exact UserInfo endpoint of the issuer that issued the token.

## 8. Step 3 — Read the Response and Check the Subject

Example UserInfo response:

```json
{
  "sub": "user-8f2a",
  "name": "Nguyen An",
  "given_name": "An",
  "family_name": "Nguyen",
  "email": "an@example.test",
  "email_verified": true
}
```

The client must verify that `sub` exists and has a valid data type. Then perform an exact comparison against `sub` from the verified ID token:

```text
expected_sub = validated_id_token.sub
userinfo = call_userinfo(access_token)

if userinfo.sub is missing:
    reject_userinfo_response()

if userinfo.sub != expected_sub:
    reject_userinfo_response()
    raise_security_event("USERINFO_SUBJECT_MISMATCH")

accept_only_required_claims(userinfo)
```

Subject comparison is exact matching—do not trim, lowercase, normalize emails, or infer by display name. `sub` is an opaque identifier; the client does not need to interpret its internal structure.

### Why Is Comparison Mandatory?

The ID token confirms the subject for the authentication transaction. UserInfo is called using the access token. If UserInfo returns a different `sub`, one of the following may have occurred:

- The access token and ID token belong to two different transactions or two different users.
- A token cache was mistakenly shared across users/sessions/tenants.
- The client sent the access token to the wrong issuer or endpoint.
- There is a multi-issuer or audience/resource misconfiguration.
- The OP/provider has an implementation bug or inconsistent data.
- A token/response was substituted or there is malicious activity.

Do not arbitrarily pick one of the two subjects. Stop processing UserInfo, do not update the profile, do not link accounts, and investigate the cause.

## 9. Response Format and Content Type

Per OIDC Core, the UserInfo response is usually a JSON object containing claims. An OP may also support signed/encrypted UserInfo responses per configuration/metadata and negotiated algorithms.

The client needs to:

- Check HTTP status before parsing the body.
- Check `Content-Type` matches the configured response format.
- If the response is JWT/JWS/JWE per the negotiated profile, properly verify the signature/decrypt and validate claims before use.
- Do not accept a JWT merely because it decodes.
- Reject malformed JSON, missing `sub`, mistyped `sub`, or oversized responses.
- Do not automatically switch parser formats when the content type mismatches.

If the OP supports only JSON, do not assume the UserInfo response is signed. HTTPS protects the transport channel, yet the client must still verify the subject and trust only configured endpoints/issuers.

## 10. Handling HTTP and OAuth Errors

| Result | Common Meaning | Handling |
|---|---|---|
| `200 OK` with valid JSON | UserInfo returns claims | Verify `sub`, claim types, and use only needed claims. |
| `400 Bad Request` | Malformed request or invalid parameters | Check HTTP method/headers and provider contract; do not retry infinitely. |
| `401 Unauthorized` | Missing, invalid, expired, or bad access token | Check token/resource; refresh only under valid grant and policy, then retry with bounds. |
| `403 Forbidden` | Valid token but insufficient permissions or policy denial | Check scope/consent; do not substitute the ID token. |
| `429 Too Many Requests` | Rate limit/quota | Respect `Retry-After`, backoff, and retry budget. |
| `5xx` or timeout | OP temporarily failing or unresponsive | Bounded retry if request is safe; do not log tokens. |
| `200` but missing `sub` | Response fails OIDC UserInfo requirement | Reject response and record security event. |
| `200` but `sub` differs from ID token | Access token/ID token/issuer context mismatch | Reject entire UserInfo; do not update data; investigate security incident. |
| JWT response fails verification | Invalid signature, key, issuer, audience, or profile | Reject; do not fall back to decode-only payload. |

Do not refresh a token merely because UserInfo returned `403`; a missing scope will not appear after a refresh. If more permissions are needed, perform authorization/consent per policy. If an access token expires, refresh only via the refresh token at the token endpoint—never send a refresh token to UserInfo.

## 11. Complete Logic Example

The pseudocode below illustrates the workflow in a trusted backend/BFF:

```text
loadUserProfile(authenticationTransaction):
    idToken = authenticationTransaction.idToken
    accessToken = authenticationTransaction.accessToken

    validatedId = validateOidcIdToken(
        idToken,
        expectedIssuer = authenticationTransaction.issuer,
        expectedClientId = authenticationTransaction.clientId,
        expectedNonce = authenticationTransaction.nonce
    )

    if validatedId is invalid:
        rejectAuthentication()

    expectedSub = validatedId.sub
    userinfoEndpoint = trustedMetadataFor(validatedId.iss).userinfo_endpoint

    response = httpGet(
        userinfoEndpoint,
        headers = {
            "Authorization": "Bearer " + accessToken,
            "Accept": "application/json"
        },
        timeout = configuredTimeout,
        redirects = disabledOrStrictlyAllowlisted
    )

    if response.status != 200:
        handleUserInfoError(response.status, response.headers)
        return

    claims = parseExpectedUserInfoFormat(response)
    if claims.sub is missing or not a valid string:
        rejectUserInfo("MISSING_OR_INVALID_SUB")

    if claims.sub != expectedSub:
        rejectUserInfo("USERINFO_SUBJECT_MISMATCH")

    profile = selectAllowlistedClaims(claims, ["name", "email", "picture"])
    updatePermittedProfileFields(profile)
```

This is illustrative logic, not a production library. You must handle token storage, concurrent refresh, timeouts, response sizes, content types, provider-specific signed responses, error semantics, and auditing. Do not use `updatePermittedProfileFields` to overwrite emails or sensitive attributes if local policy requires separate verification.

## 12. Practice Exercise A — Calling UserInfo Successfully

### Inputs

- Trusted issuer: `https://id.example.test`.
- Valid Discovery metadata containing `userinfo_endpoint`.
- Verified ID token with `sub = user-8f2a`.
- Valid access token issued for UserInfo with appropriate scopes.

### Execution

1. Retrieve `userinfo_endpoint` from metadata.
2. Send GET with the access token in the Bearer header.
3. Parse the JSON response.
4. Check that `sub` exists.
5. Compare `sub` with `user-8f2a`.
6. Only after matching, select the claims needed for UI/profile.

### Expected Outcome

```json
{
  "sub_match": true,
  "userinfo_accepted": true,
  "profile_claims_used": ["name", "email"]
}
```

Do not store the entire response if the application only needs a few claims. If the `email` claim is used for recovery or account linking, apply a separate email policy; do not infer account ownership solely from `email_verified`.

## 13. Practice Exercise B — Subject Mismatch

### Inputs

- Verified ID token has `sub = user-8f2a`.
- UserInfo response has `sub = user-91cd`.

### Execution

1. Keep the expected subject from the verified ID token.
2. Parse the response per the configured format.
3. Perform exact string comparison.
4. Reject the response on mismatch.
5. Do not use `name`, `email`, `picture`, or any other claim from the response.
6. Log a security event with issuer alias, client ID, request ID, and reason code; do not log tokens or full PII.
7. Inspect token cache keys, user/session bindings, issuer, UserInfo endpoint, and refresh flows.

### Expected Outcome

```json
{
  "sub_match": false,
  "userinfo_accepted": false,
  "profile_update": "REJECTED",
  "security_event": "USERINFO_SUBJECT_MISMATCH"
}
```

Do not auto-correct by adopting the new subject or logging in a different user. This is an error that requires stopping and investigating.

## 14. Practice Exercise C — Invalid or Expired Access Token

Try calling UserInfo with an invalid or expired access token.

Expected outcome:

- The OP rejects the request, typically with `401` and an error response per profile.
- The client does not use the ID token in place of the access token.
- If a valid refresh token exists, the client only calls the token endpoint using the refresh grant.
- If refresh succeeds, the client retries UserInfo once with the new access token per retry policy.
- If refresh fails with `invalid_grant`, terminate the session or require re-authorization per policy.
- Do not log tokens to diagnose the failure.

## 15. Practice Exercise D — Insufficient Scope

Request `openid profile` scope while the application expects `email`. The OP may omit the `email` claim or reject per policy. Perform:

1. Check the actual granted scopes, not just the scopes requested by the client.
2. Check consent and OP policy.
3. If the business workflow genuinely needs email, initiate an interactive authorization / incremental authorization request per provider capability.
4. Explain the purpose of using email to the user when consent is needed.
5. After obtaining the new grant, receive tokens via the flow and call UserInfo again.
6. Do not treat an absent email claim as a subject error or infer email from username.

## 16. Practice Exercise E — Preventing Token Leakage

Audit the entire path of the access token:

- Are request headers written to reverse proxy access logs?
- Does the HTTP client log headers in debug mode?
- Does APM/tracing capture the `Authorization` header?
- Do error reports attach the request object or token response?
- Does the token appear in URLs, browser history, analytics, or crash reports?
- Are access tokens shared across tenants/users/sessions in a cache?

Expected outcome: only authorized components handle tokens; logs contain only request IDs, issuer aliases, statuses, and safe reason codes.

## 17. Claim Freshness and Profile Updates

UserInfo can reflect current claims the OP permits returning, whereas the ID token reflects the authentication event and claims at issuance time. Do not assume both responses have identical profile fields. What is mandatory is that the subjects match.

When receiving new claims:

- Only update fields for which the application allows the OP to serve as source of truth.
- Distinguish display profile data from legal/sensitive data managed by the application.
- Record retrieval timestamp and issuer if needed for audit.
- Do not use UserInfo to automatically alter permissions, roles, or tenant memberships unless a separate provisioning contract exists.
- Do not merge local accounts by email or username.
- Respect privacy, retention, and data minimization.

For example: `name` and `picture` can be used for display; `email` can be used as contact info per policy; `email_verified` does not prove the current user owns an old local account if the email was reassigned.

## 18. Verification Checklist Before Accepting UserInfo

- [ ] ID token is fully verified per OIDC Core.
- [ ] Expected `sub` comes from the verified ID token, not browser input.
- [ ] `userinfo_endpoint` comes from metadata of an allowlisted issuer.
- [ ] Metadata `issuer` matches the configured issuer exactly.
- [ ] Endpoint is called over HTTPS with TLS verification.
- [ ] Access token is sent in the `Authorization` Bearer header.
- [ ] Neither ID token nor refresh token is sent to UserInfo.
- [ ] Access token is not placed in URL/query string.
- [ ] Timeouts, redirect policy, and response size are bounded.
- [ ] HTTP status and content type are checked before parsing.
- [ ] Response contains a valid `sub`.
- [ ] `userinfo.sub` matches `id_token.sub` exactly.
- [ ] Subject mismatch causes the entire response to be rejected.
- [ ] Only granted and necessary claims are used.
- [ ] No automatic account merging or privilege granting based on email/profile claims.
- [ ] Logs/APM do not contain tokens, `Authorization` headers, or unnecessary PII.

## 19. Test Matrix

| Test Case | Expected Result |
|---|---|
| Valid access token, UserInfo returns `sub` matching ID token | Accept response and select claims per allowlist. |
| UserInfo returns a different `sub` | Reject entire response; do not update profile; emit security event. |
| UserInfo response missing `sub` | Reject response. |
| Unverified ID token | Do not call UserInfo or do not use subject from that token. |
| Sending ID token as Bearer token | Must not be implemented; provider may reject, client must fix token type. |
| Expired access token | Receive authentication error; refresh at token endpoint if allowed. |
| Access token wrong audience/resource | OP/API rejects per policy; do not arbitrarily swap tokens. |
| Insufficient scope | Corresponding claims absent or rejected; request proper permissions if needed. |
| Metadata issuer mismatch | Reject metadata/endpoint. |
| UserInfo URL redirects to untrusted host | Do not forward bearer token. |
| Response content type does not match profile | Reject or handle per configured profile; do not arbitrarily fall back parsers. |
| Signed UserInfo JWT has invalid signature | Reject response. |
| Oversized or malformed JSON response | Reject safely without exhausting resources. |
| UserInfo returns extra unneeded claims | Ignore and do not store claims outside allowlist. |
| APM/debug logs enabled | `Authorization` header remains redacted. |
| Cache confuses access tokens between two subjects | Test must detect; cache key and binding fixed. |

## 20. Self-Check

**Question 1.** Which token is sent to the UserInfo Endpoint?

- A. ID token.
- B. Access token.
- C. Refresh token.
- D. Authorization code.

**Answer:** B. UserInfo is a protected resource and accepts an access token per the OIDC profile.

**Question 2.** A verified ID token has `sub=A`, but UserInfo returns `sub=B`. What should be done?

- A. Accept UserInfo because the HTTP response is 200.
- B. Pick email from UserInfo to look up the account.
- C. Reject the entire UserInfo response, do not update the profile, and investigate token/issuer binding.
- D. Overwrite the subject in the session to B.

**Answer:** C. Subject mismatch is a mandatory rejection condition; do not use any other claims in the response.

**Question 3.** Can you simply append `/userinfo` to the issuer URL to find the endpoint?

- A. Yes, every OP uses the same path.
- B. Only if the issuer uses HTTPS.
- C. No; retrieve `userinfo_endpoint` from verified discovery metadata.
- D. Use the URL sent by the browser.

**Answer:** C. The endpoint is published in metadata; the issuer and metadata must belong to the trust configuration.

**Question 4.** Does `email_verified=true` mean an email is never reassigned?

- A. Yes.
- B. No; the claim reflects the OP's verification process, not a guarantee of long-term ownership.

**Answer:** B.

## 21. Key Takeaways

UserInfo is an OIDC protected resource called with an access token in the `Authorization` Bearer header over HTTPS. Before calling it, the client verifies the ID token and obtains expected `sub` from the verified token. The endpoint must come from the discovery metadata of a trusted issuer. When receiving the response, check status, content type, structure, and strictly perform an exact comparison of `userinfo.sub` with `id_token.sub`. If `sub` is missing or differs, reject the entire response and use no claims to update profiles or link accounts. Scope/consent determines which claims can be returned; store only necessary data. Never send ID tokens or refresh tokens to UserInfo, never put access tokens in URLs, and never write credentials/PII to logs.

## Reference Standards

- OpenID Connect Core 1.0 — UserInfo Endpoint, UserInfo Response, and rules for matching `sub` with the ID Token.
- OpenID Connect Discovery 1.0 — Provider metadata and `userinfo_endpoint`.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*, access tokens and scopes.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OWASP Cheat Sheet Series — OAuth 2.0 Cheat Sheet, Logging Cheat Sheet, and Secrets Management Cheat Sheet.
