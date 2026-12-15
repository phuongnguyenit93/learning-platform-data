# The UserInfo Endpoint

> **Chapter:** OpenID Connect  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** How applications retrieve user claims from the UserInfo endpoint in OpenID Connect, use access tokens for their intended purpose, validate subjects, manage scopes, and protect identity data.

## 1. What Is the UserInfo Endpoint?

The **UserInfo endpoint** is a protected resource defined in OpenID Connect (OIDC). An application (Relying Party — RP/client) calls this endpoint using an **access token** to retrieve claims about the authenticated End-User, such as display name, email, or phone number, if the identity provider permits sharing them.

UserInfo is typically used after the client completes the OIDC flow and receives both an ID token and an access token. The ID token provides the authentication information needed for the client to establish a login session; UserInfo can provide additional profile attributes or fresher data according to scope, consent, and OpenID Provider (OP) policy.

For example: an employee signs in to a project management application via the corporate IdP. The application verifies the ID token, then uses the access token to call the UserInfo endpoint to fetch name, email, and profile picture. The application uses the stable subject to link the account, while email and display name serve contact and UI purposes per policy.

The UserInfo endpoint **is not a login endpoint**, does not accept passwords, and does not replace the authorization endpoint or token endpoint. It is a protected resource that returns the claims the client is permitted to receive.

### Learning Outcomes

After this lesson, learners will be able to:

- Explain the role of the UserInfo endpoint in OIDC and distinguish it from the authorization, token, and discovery endpoints.
- Locate the UserInfo endpoint from trusted issuer metadata.
- Call the endpoint with an access token over HTTPS.
- Understand the relationship between scopes, consent, and returned claims.
- Verify that the subject in UserInfo matches the subject in the ID token.
- Safely handle JSON or JWT responses, token errors, caching, and personal data.

## 2. Where Does UserInfo Fit in OIDC?

OIDC adds a user authentication layer on top of OAuth 2.0. A client typically interacts with the following endpoints:

| Endpoint | Role |
|---|---|
| **Authorization endpoint** | Starts the login/authorization flow, orchestrates user authentication and consent |
| **Token endpoint** | Exchanges an authorization code or executes an appropriate grant to obtain tokens |
| **UserInfo endpoint** | Returns End-User claims when the client presents a valid access token |
| **Discovery endpoint** | Publishes OpenID Provider metadata, including endpoints and supported capabilities |
| **JWKS URI** | Provides the public key set for clients to verify signatures on tokens issued by the OP |
| **Revocation endpoint** | Revokes tokens if supported by the OP per protocol/configuration |

### Overall Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as OIDC Client / RP
    participant OP as OpenID Provider
    participant UI as UserInfo endpoint
    U->>C: Initiate login
    C->>OP: Authorization request
    OP->>U: Authentication / MFA / consent
    U-->>OP: Complete authentication
    OP-->>C: Authorization code via redirect
    C->>OP: Token request + PKCE verifier
    OP-->>C: ID token + access token
    C->>C: Verify ID token
    C->>UI: GET UserInfo + access token
    UI->>UI: Verify access token and scope
    UI-->>C: Claims about End-User
    C->>C: Compare sub with ID token sub
    C-->>U: Establish logged-in experience
~~~

The diagram illustrates a common flow using Authorization Code Flow with PKCE. Details of the grant, client type, and refresh token issuance depend on OP configuration. UserInfo is an optional step when the application needs additional claims; the client does not need to call it if the required claims are already present in the ID token and policy permits.

## 3. Locating the Endpoint from OpenID Provider Metadata

Clients should not guess the UserInfo URL or construct the endpoint from a user-entered domain name. OIDC Discovery provides issuer metadata, typically published at:

~~~text
https://id.example.com/.well-known/openid-configuration
~~~

Metadata may include the following fields:

- **issuer:** exact identifier of the OpenID Provider.
- **authorization_endpoint:** endpoint to start login.
- **token_endpoint:** endpoint to issue tokens.
- **userinfo_endpoint:** endpoint to fetch UserInfo.
- **jwks_uri:** endpoint hosting public keys.
- **end_session_endpoint:** logout endpoint if published.
- Lists of algorithms, grant types, response types, and other capabilities.

### Safe Metadata Retrieval Procedure

1. Start from an issuer preconfigured or registered by the organization.
2. Fetch the discovery document over HTTPS and verify the TLS certificate.
3. Verify the `issuer` field in the metadata matches the trusted issuer exactly.
4. Verify `userinfo_endpoint` is published and uses HTTPS.
5. Store metadata according to caching and provider update policies.
6. When keys or endpoints change, update from the trusted issuer source and record the change.

Never take an arbitrary issuer from a query string, unverified token, or user-controlled data and fetch its discovery document. That practice can create SSRF or allow the client to trust a rogue OP. In multi-tenant systems, each issuer must be registered, validated, and associated with a tenant/client under explicit policy.

### Abbreviated Metadata Example

~~~json
{
  "issuer": "https://id.example.com",
  "authorization_endpoint": "https://id.example.com/authorize",
  "token_endpoint": "https://id.example.com/token",
  "userinfo_endpoint": "https://id.example.com/userinfo",
  "jwks_uri": "https://id.example.com/.well-known/jwks.json"
}
~~~

This is illustrative data, not metadata from a real provider. Applications must use values from verified metadata and must not hardcode these example URLs.

## 4. Calling the UserInfo Endpoint with an Access Token

The client calls UserInfo using the access token issued during the OIDC flow. The standard way to pass a bearer token is the HTTP `Authorization` header:

~~~http
GET /userinfo HTTP/1.1
Host: id.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

The OIDC UserInfo endpoint supports HTTP GET and POST requests. Regardless of the method used, the access token must be transmitted via the protocol-specified Bearer token mechanism and the entire connection must use TLS.

### Example JSON Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "sub": "user-824",
  "name": "Lan Nguyen",
  "preferred_username": "lan.nguyen",
  "email": "lan.nguyen@example.com",
  "email_verified": true,
  "picture": "https://id.example.com/photos/user-824"
}
~~~

Illustrative response. The provider returns only claims permitted by scope, consent, available data, and its policy. The client must not assume every requested claim will always appear.

### Use the Right Token Type

- **Access token:** used to call the UserInfo endpoint.
- **ID token:** used by the client to verify the authentication result; never send it in place of an access token.
- **Refresh token:** sent only to the token endpoint per the appropriate grant; never send it to UserInfo.
- **Authorization code:** exchanged only at the token endpoint; never used as a bearer credential.

An ID token may be a signed JWT, but that does not make it an access token. The two tokens have different audiences and purposes.

## 5. How Is the Access Token Verified?

The UserInfo endpoint is a protected resource. The OpenID Provider must verify the access token before returning claims. Verification depends on the token type and OP architecture:

- For opaque access tokens, the endpoint may look up state in a token store or use internal introspection mechanisms.
- For JWT access tokens, the OP/resource component verifies the signature or MAC, issuer, audience per issuance profile, expiration, scope, and required state.
- If the token is revoked, expired, has the wrong issuer/audience, or lacks permission to access UserInfo, the request must be rejected.

Never simply decode the JWT payload and trust its claims. Never use an algorithm or key chosen by the token itself; the verifier must rely on the OP's configuration and trusted keys.

### What Should the Client Do with the Access Token?

The client receives the access token from the token endpoint and uses it on the intended resource. The client does not necessarily need to read or decode the access token; the access token may be opaque. The client should:

1. Store the token in a protected location appropriate for the application type.
2. Send the token only to the verified UserInfo endpoint.
3. Never place the token in URLs, logs, analytics, or error reports.
4. Handle expiration/revocation errors according to the token flow without infinite retries.
5. Never reuse the same token for other APIs unless audience/scope permits.

### Audience and Purpose

There is no rule that all access tokens share a single audience or format. An OP may issue tokens accepted at UserInfo according to its own contract. Resource servers must validate against the right profile and issuance policy rather than applying a generic assumption from another provider.

## 6. The `sub` Claim: Mandatory Identity Binding

The **sub (subject)** claim is the subject identifier scoped to the issuer. The UserInfo response must contain `sub`. The client must verify that the `sub` value in UserInfo **matches exactly** the `sub` in the verified ID token from the same authentication flow.

This is a core security check. If the two values do not match, the client must treat the UserInfo response as invalid and must not use claims from the response to update profiles or link accounts.

### Why Compare?

Suppose the verified ID token represents `user-824`, but the UserInfo response returns `sub=user-991`. If the client ignores the discrepancy, another person's profile data could be attached to the current session. This is a severe identity-binding flaw.

### Do Not Use Email Instead of `sub`

Email addresses can change, be reassigned, be unverified, or collide across different systems. A subject must be interpreted within the scope of its issuer:

~~~text
identity_key = (issuer, subject)
           = (iss, sub)
~~~

If the same `sub` is issued by two different issuers, do not assume by default that it is the same person. Likewise, matching email addresses are not sufficient proof to automatically merge two accounts.

### Public and Pairwise Subjects

An OP can use either `public` or `pairwise` subject identifiers. With pairwise subjects, the same person can receive different `sub` values across different clients/sectors to reduce the ability of RPs to correlate user activity with one another.

Therefore:

- Do not assume `sub` is identical across all applications.
- Do not infer a global identity from a pairwise subject.
- Use organization-managed mappings if cross-application correlation is required, with appropriate legal basis and controls.

## 7. Scopes and UserInfo Claims

OIDC scopes specify the categories of information the client requests. Granting a scope does not guarantee that every attribute will be returned; the OP may enforce consent, privacy policies, verification levels, and data availability.

| Scope | Commonly Associated Claims | Examples |
|---|---|---|
| **openid** | Subject | `sub` |
| **profile** | Profile information | `name`, `given_name`, `family_name`, `nickname`, `preferred_username`, `picture`, `locale`, `zoneinfo` |
| **email** | Email | `email`, `email_verified` |
| **address** | Address | `address` |
| **phone** | Phone number | `phone_number`, `phone_number_verified` |

### Scopes Are Not Arbitrary API Permissions

These OIDC scopes describe user claim groups, not business permissions such as `payments:write` or `admin`. Do not treat `profile` as proof that the user is authorized to view sensitive profiles inside the application.

### Scope Request Example

~~~text
scope=openid profile email
~~~

This request indicates the client wants OIDC authentication and the profile/email claims allowed by the OP. The OP may ask for consent or return only a subset of attributes. Applications must operate correctly when an optional claim is absent.

### Claims Request Parameter

OIDC supports the `claims` request parameter so clients can express specific claims needed in the ID token or UserInfo, along with requirements such as `essential` per the specification. This provides finer-grained requests than scopes; the OP still decides based on capability, consent, and policy.

Do not request sensitive data merely because the API allows it. Clients must justify purpose, minimize attributes, and avoid turning the absence of an optional claim into an authentication failure unless policy requires it.

## 8. Common Claims

UserInfo can return many standard claims. Examples:

| Claim | Meaning | Cautious Usage |
|---|---|---|
| **sub** | Subject identifier | Use as linking key alongside issuer |
| **name** | Full name | Display only; do not use as identifier |
| **given_name, family_name** | Given and family name | May change or be absent |
| **preferred_username** | Preferred login username | Do not assume global uniqueness |
| **picture** | Avatar image URL | Do not fetch or render as an unconditionally trusted source |
| **locale, zoneinfo** | Language/time zone | Use for UX, not authorization |
| **email** | Email address | May change |
| **email_verified** | OP confirms email per its policy | Does not replace mailbox ownership checks in every workflow |
| **phone_number** | Phone number | Personal data; limit storage and display |
| **phone_number_verified** | Phone verification status | Interpret according to OP's verification method and time |
| **address** | Structured address object | May contain sensitive personal data |

### Claims Can Change

Names, emails, avatars, phone numbers, and addresses can change over time. An ID token usually reflects state at authentication time; UserInfo can return fresher data when called. Applications must define which attributes are synchronized, which are user-managed, and which require an authoritative internal data source.

Do not blindly overwrite local profile data on every UserInfo call. For instance, an application might let users choose their own display name; if UserInfo returns a new `name`, an explicit sync policy is needed.

## 9. Response Formats and Verification

A UserInfo response is typically JSON. Depending on client registration and OP capabilities, the response may also be signed or encrypted per protocol configuration.

### JSON Response

When the response is JSON, the client receives claims over TLS and must:

- Ensure the request goes to the exact UserInfo endpoint from trusted metadata.
- Send the access token to the right issuer/resource.
- Validate status codes and `Content-Type` properly.
- Verify `sub` is present and matches the ID token.
- Validate claim data types before using them.
- Never trust claims to grant permissions beyond defined mappings.

A JSON response does not carry an independent signature by default. Trust relies on TLS, the configured endpoint, and the OP validating the access token. If the threat model requires signed responses, use OIDC-configured signing modes via registration/configuration rather than inventing a custom signature field.

### Signed or Encrypted UserInfo Response

If the OP returns UserInfo as a signed JWT:

1. Verify the signature using the OP's trusted keys.
2. Check `iss` and `aud` per OIDC/client configuration.
3. Check expiration and relevant token response conditions.
4. Check `sub` matches the verified ID token.
5. Only then consume the claims.

If the response is encrypted, the client must decrypt it using the registered key and algorithm; if both signed and encrypted, execute processing in the proper order per configuration and specification. Do not treat successful decryption as proof of a valid signature.

### Data Types

Some claims are strings, booleans, or nested objects. For example, `email_verified` is a boolean; `address` is an object with fields such as `street_address`, `locality`, `region`, `postal_code`, and `country`. Clients must validate schemas, handle missing fields, and never assume every value is always present.

## 10. Client-Side Integration Example

The following example illustrates a backend RP that already has an ID token and access token from an OIDC flow:

~~~typescript
async function loadUserInfo(accessToken, idTokenClaims, providerMetadata) {
  const endpoint = providerMetadata.userinfo_endpoint;
  if (!endpoint || !endpoint.startsWith("https://")) {
    throw new Error("Trusted HTTPS UserInfo endpoint is required");
  }

  const response = await fetch(endpoint, {
    method: "GET",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Accept": "application/json",
    },
    redirect: "error",
  });

  if (response.status === 401) {
    throw new Error("Access token is invalid, expired, or revoked");
  }
  if (response.status === 403) {
    throw new Error("Access token lacks permission for UserInfo");
  }
  if (!response.ok) {
    throw new Error("UserInfo request failed");
  }

  const contentType = response.headers.get("content-type") || "";
  if (!contentType.toLowerCase().includes("application/json")) {
    throw new Error("Unexpected UserInfo response format");
  }

  const userInfo = await response.json();
  if (typeof userInfo.sub !== "string" || userInfo.sub.length === 0) {
    throw new Error("UserInfo response has no valid subject");
  }
  if (userInfo.sub !== idTokenClaims.sub) {
    throw new Error("UserInfo subject does not match ID token subject");
  }

  return userInfo;
}
~~~

This is illustrative pseudocode. In a real implementation, `providerMetadata` must come from a registered and verified issuer; the full URL must be validated using a URL library rather than relying solely on `startsWith`. Handle JWT responses if the OP is configured for that format. Never log the access token or full responses containing personal data.

### Calling from a Browser SPA

An SPA can call UserInfo directly if the OP allows CORS from a registered origin. Ensure:

- Exact allowlisting of the client origin; do not enable wildcards indiscriminately.
- Do not store refresh tokens or long-lived access tokens where JavaScript can easily read them via XSS.
- Consider a Backend-for-Frontend (BFF) so the backend holds tokens and the browser uses only a secure session cookie.
- Do not treat CORS as an authentication or authorization mechanism; non-browser clients can still call the endpoint.

## 11. Error Handling

The UserInfo endpoint may reject requests due to invalid, expired, or revoked tokens, or missing required scopes.

| HTTP Status | Common Meaning | Client Action |
|---|---|---|
| **200 OK** | Valid request, returns claims | Verify format and `sub`, then use claims per policy |
| **400 Bad Request** | Malformed request or invalid parameters | Check invocation logic and client configuration |
| **401 Unauthorized** | Missing, invalid, expired, or bad access token | Refresh/re-authenticate per flow; do not loop infinitely |
| **403 Forbidden** | Valid token but lacks scope/permission per policy | Request appropriate scope/consent if needed |
| **429 Too Many Requests** | Rate-limited if enforced by OP | Back off and respect `Retry-After` |
| **5xx** | OP or infrastructure error | Bounded retries with exponential backoff and status monitoring |

### Bearer Errors

With OAuth Bearer tokens, a `401` response may include `WWW-Authenticate` describing errors such as `invalid_token`; `403` may indicate `insufficient_scope`. Clients should not rely on detailed error strings to infer whether an account exists.

### Do Not Refresh Infinitely

If UserInfo returns `401`, the client may use a refresh token to obtain a new access token while the grant remains valid. If refresh fails or the token family has been revoked, prompt the user to re-authenticate. Never infinitely retry UserInfo with the same rejected access token.

## 12. Caching, Freshness, and Privacy

UserInfo can contain personal data. Responses should be protected from unintended caching; OPs typically set directives such as `Cache-Control: no-store` and `Pragma: no-cache` per OIDC recommendations.

Clients should consider:

- Never cache responses containing sensitive data in shared proxies or CDNs.
- If internal caching is needed, restrict lifetime, user scope, and access permissions.
- Purge caches on logout, account unlinking, or change notifications per policy.
- Never retain data beyond business purpose.
- Restrict access to logs, audits, and backups containing claims.

### Data Minimization

Request only required scopes. A calendar display application might only need `sub`, `name`, or `preferred_username`; it does not need a home address or phone number. Requesting email, phone, or address requires an explicit purpose and compliance with applicable privacy policies.

### UserInfo Is Not an Immutable Data Source

Claims can change or be withheld by the OP. Applications should classify attributes:

- **Linking identifier:** `issuer + subject`; never changes simply because email changes.
- **Display attributes:** name, picture, locale; can be synced per policy.
- **Contact attributes:** email, phone; require verification and update workflows.
- **Authorization attributes:** group, department, or role; trust only when governed by an authoritative source contract and explicit mapping.

Never treat a single profile claim as sufficient proof to grant privileged access.

## 13. Common Security Pitfalls

| Pitfall | Why It Is Dangerous | Remediation |
|---|---|---|
| Sending ID token instead of access token | Wrong purpose and audience; violates OIDC model | Call UserInfo only with an access token |
| Skipping `sub` check | Could attach another user's claims to the current session | Exact match against verified ID token |
| Merging accounts by email | Email can change, be reassigned, or be unverified | Use `issuer + sub` and controlled linking flow |
| Trusting endpoint from user input | SSRF or rogue OP | Discovery from issuer allowlist and metadata validation |
| Skipping TLS verification | Susceptible to eavesdropping or endpoint spoofing | Enforce HTTPS and certificate verification |
| Logging Authorization header | Access token can be stolen | Redact headers across apps, proxies, tracing, and APM |
| Assuming every claim is present | Causes failures or bad decisions when claims are absent | Handle optional fields and fallback policies |
| Treating `email_verified` as permanent proof | Status can be stale or insufficient for business workflows | Re-verify when actions require mailbox control |
| Using profile claims for authorization | Profile attributes do not confer permissions | Server-side authorization per resource/action |
| Caching responses too long | Stale data or exposure via shared caches | Bounded caching and appropriate `no-store` directives |
| Ignoring configured JWT response handling | Could bypass mandatory signature/encryption checks | Follow client registration and validate JWTs |
| Calling UserInfo after logout with old token | Token might remain valid | Revoke/expire tokens and clear sessions per policy |

## 14. Practical Scenario: Project Management App

**Context:** A company uses OIDC for employees to sign in to a project management application. The app needs the subject, display name, and work email. The OP supports `openid`, `profile`, and `email` scopes.

### Flow Design

1. The RP initiates Authorization Code Flow with PKCE, `state`, and `nonce`.
2. The user authenticates at the OP with a passkey or MFA per policy.
3. The RP exchanges the authorization code and receives an ID token and an access token.
4. The RP verifies the ID token: signature, issuer, audience, expiration, and nonce.
5. The RP retrieves `userinfo_endpoint` from verified discovery metadata.
6. The RP sends the access token in the `Authorization` header to UserInfo.
7. The RP verifies the response includes `sub` and `sub` matches the ID token.
8. The RP links the account via `(iss, sub)`.
9. The RP updates name/email per profile policy; never uses email as the primary key.
10. The RP checks project permissions in internal data before displaying or modifying resources.

### If UserInfo Returns a Different `sub` Than the ID Token

The RP must reject the entire response and record a token-free security event. Do not update name, email, or account mappings. Investigate issuer, tokens, caches, and the OIDC library; never attempt to “fix” it by looking up an account with a matching email.

### If Email Is Absent from the Response

If email is not mandatory for login, the RP can still establish the session based on the verified identity and prompt the user to provide/verify an email via a separate workflow when a feature requires it. Do not fail authentication solely because an optional claim is missing.

## 15. Testing the UserInfo Endpoint

Test in an authorized environment with test issuers and test accounts:

| Test Case | Expected Result |
|---|---|
| Valid access token with proper permissions | Returns claims per scope/consent |
| Missing `Authorization` header | Request rejected |
| Invalid or expired token | `401`, no claims returned |
| Revoked token | Rejected according to token state |
| Token not authorized to call UserInfo | Rejected per policy |
| ID token sent in place of access token | Not accepted as an access token |
| UserInfo `sub` differs from ID token | Client rejects response and does not update mapping |
| Missing `email` claim | Client handles per policy without unintended auth failure |
| `email_verified` is `false` | Do not treat email as verified |
| Discovery issuer mismatches configuration | Client rejects metadata |
| UserInfo endpoint uses unencrypted HTTP | Client rejects |
| Redirect to another endpoint | Client does not send bearer token outside trusted endpoint |
| Response has unconfigured `Content-Type` | Client rejects or handles per registered format |
| Signed UserInfo JWT has invalid signature | Client rejects |
| Signed UserInfo JWT has wrong audience | Client rejects |
| Response contains unknown claims or wrong data types | Client handles safely, does not grant permissions |
| UserInfo response cached unintentionally | Audit and fix cache policy |
| Token appears in logs | Redaction must prevent secret exposure |

## 16. UserInfo Endpoint Design Checklist

- [ ] UserInfo is treated as a protected resource, not a login endpoint.
- [ ] Endpoint is retrieved from discovery metadata of a trusted issuer.
- [ ] Metadata issuer matches configuration exactly; UserInfo endpoint uses HTTPS.
- [ ] Client calls with an access token, never an ID token or refresh token.
- [ ] Bearer token is sent only in the `Authorization` header over TLS.
- [ ] Access token is verified by the OP for issuer, audience, expiration, and scope.
- [ ] Client checks that `sub` in UserInfo matches the verified ID token exactly.
- [ ] Identity mapping uses `(iss, sub)`; accounts are never auto-merged by email.
- [ ] Scopes/claims are minimized; missing optional claims are handled gracefully.
- [ ] Profile claims do not automatically grant business access permissions.
- [ ] JSON/JWT responses are handled according to registered format and properly verified.
- [ ] No token logging, no tokens in URLs, and no unintended caching of personal data.
- [ ] Bounded handling of `401`/`403`, refresh, retries, and rate limits.
- [ ] Browser SPAs use CORS allowlists; consider BFF and XSS token protection.
- [ ] Tested for `sub` mismatch, wrong issuer, rogue endpoint, expired token, and malformed response.

## Key Takeaways

The UserInfo endpoint is an OIDC protected resource that lets a client retrieve End-User claims using an **access token**. The client locates the endpoint from trusted issuer metadata, calls it over HTTPS, and requests only necessary scopes/claims.

The most critical client-side check is that `sub` in UserInfo must match `sub` in the verified ID token exactly. Use `(iss, sub)` to link identities; never use email as the default key. Protect access tokens, treat claims as mutable data, restrict caching, and continue enforcing authorization within the application.
