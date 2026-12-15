# UserInfo and Distinguishing It from Data Decoded from Tokens

Decoding a JWT only reveals what data the token string carries. UserInfo is a request to an identity provider endpoint to retrieve subject information according to an access token and active configuration. These two ways of obtaining data differ in source, timing, access conditions, and how trust is established.

In Keycloak, UserInfo is useful when an application needs permitted profile details without putting every field into every token. However, calling UserInfo successfully does not replace full token checks or API authorization, nor does it guarantee data is always instantaneously fresh from all external sources.

This lesson belongs to the **OIDC Flows** chapter and distinguishes decoding, token verification, and calling UserInfo across application architectures. The content is independent of programming language or security framework.

## 1. Three Distinct Operations

| Operation | Input | Result | What it does not prove on its own |
|---|---|---|---|
| Decode JWT | A JWT-formatted string | Readable header/payload | Valid signature, unexpired token, right issuer/audience |
| Verify token | Token and trust configuration | Claims that passed appropriate checks | Subject is allowed to act on all resources |
| Call UserInfo | Appropriate access token and trusted endpoint | Subject info per scopes/mappers | All API permissions, all profile data, or all sessions remain valid in the exact same sense |

A secure application must know which operation it is performing. Function names like `decodeToken` or `getUser` in a library are not enough to know how far data was checked; read the library's contract.

## 2. What Does Decoding a JWT Actually Do?

In typical signed JWT structures, header and payload are Base64URL-encoded for transport. They can be read without verifying the signature.

Illustrative payload example:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-subject",
  "aud": "course-api",
  "exp": 1800000300,
  "name": "Nguyễn An",
  "email": "an@example.com"
}
```

A decoder returning the object above does not prove those fields were issued by Keycloak. A tampered string can still be valid JSON and still decode while its signature is no longer valid.

### 2.1. Payloads can be stale while still validly signed

Even with a valid signature, data inside a JWT reflects what was issued when the token was created. A user changing their name afterward does not automatically update old tokens.

### 2.2. Not every access token is a JWT contract for the client

Keycloak commonly issues JWTs in standard configurations. However, OAuth in general does not require clients to decode access tokens, and specialized token modes can alter how many claims are visible.

Clients should use tokens per contract. Do not build an application around an internal claim just because it happens to be readable today.

### 2.3. Decoding does not create secrecy

A signed-only JWT is not encrypted by default. Parties holding the token can read the payload in that configuration. Do not put passwords, client secrets, OTP seeds, or unnecessary data into claims.

## 3. What Checks Does Token Verification Add?

Token consumers need checks matched to token type and purpose, typically including:

- Signature and algorithm per trusted configuration.
- Expected issuer.
- Expected audience.
- Expiration and related time constraints.
- Token type/flow in use per contract.
- OIDC transaction bindings when verifying an ID token, such as nonce if requested.

An API receiving an access token and an OIDC client verifying an ID token have different responsibilities. Do not write a single `verifyAnyJwt` function and accept any JWT from the same realm for every purpose.

### 3.1. Trust must exist before reading the token

The issuer and verification key source must originate from architecturally trusted configuration/metadata. Do not use an arbitrary URL inside an unverified token to decide which server to trust or where to fetch keys.

The library must handle key lifecycle and caching properly, without accepting an arbitrary algorithm chosen by the sender.

### 3.2. Valid tokens still require authorization

A valid access token for `course-api` might only permit reading. The API must check roles, scopes, or permissions and tenant/resource conditions before allowing modifications.

Token verification establishes trusted input per contract, not the final decision for every action.

## 4. UserInfo Is a Protocol Endpoint

UserInfo returns information about the subject according to the access token and permitted scope. The endpoint is typically advertised in OIDC metadata via the `userinfo_endpoint` property.

Example discovery for a realm:

```text
https://sso.example.com/realms/learning/.well-known/openid-configuration
```

Actual URLs depend on deployment hostname and context path. Use a trusted configured issuer and the library's discovery mechanism; do not accept an arbitrary UserInfo address from user parameters.

If you send a bearer token to an endpoint controlled by someone else, the token can be leaked even when the request uses HTTPS. HTTPS protects the channel to the chosen destination; it does not make an arbitrary destination trustworthy.

## 5. Calling UserInfo Properly

Common request shape:

```http
GET /realms/learning/protocol/openid-connect/userinfo HTTP/1.1
Host: sso.example.com
Authorization: Bearer <user-access-token>
Accept: application/json
```

Use an access token suited to OIDC and the relevant scopes/configuration. Do not substitute an ID token, refresh token, or management token just because they are also credential strings.

Do not place the access token in the query string. Avoid logging the Authorization header in proxies, applications, or monitoring tools.

### 5.1. Example response

```json
{
  "sub": "opaque-subject",
  "name": "Nguyễn An",
  "preferred_username": "an",
  "email": "an@example.com",
  "email_verified": true,
  "preferred_language": "vi"
}
```

This is an example, not a mandatory default claim set across all realms. Aside from `sub` per the UserInfo contract, profile fields may be absent if the source lacks data or configuration withholds them.

### 5.2. Do not request extra permissions just via UserInfo parameters

UserInfo is not a place for the client to self-expand granted scope by adding something like `scope=email` to the URL. Returned data must follow the token, scopes, and corresponding protocol configuration.

If the application needs a new scope, design the appropriate authorization request and handle consent/related policies. Do not treat a profile request as permission to pick arbitrary fields.

### 5.3. JSON and signed responses

UserInfo typically returns JSON over HTTPS; deployments can also use signed or encrypted response formats when supported and configured. The client must know the agreed response format.

Do not try to decode plain JSON as a JWT. If receiving a signed JWT format, verify it per that response's contract before using it, rather than just decoding the payload.

## 6. Matching Subject Against the Login Result

When using UserInfo in an OIDC login context, `sub` in the response must match the corresponding ID token's subject before the client uses that data for the session.

```text
Verified ID token: sub = subject-A
UserInfo:          sub = subject-A
→ subject condition met to proceed with profile processing

Verified ID token: sub = subject-A
UserInfo:          sub = subject-B
→ do not merge data into session A
```

Do not match by email to ignore a subject mismatch. Emails can change, be absent, or be reused.

### 6.1. Subject is an opaque value

Do not change case, trim strings, or guess the meaning of a subject. Compare according to protocol and library rules.

Do not assume `sub` always equals the user ID in the Admin API or stays identical across all clients. Subject configuration can generate per-client representations, so matching must respect context.

### 6.2. UserInfo does not necessarily have every ID token field

A UserInfo JSON response does not need the same shape as an ID token. Do not assume it always carries `iss`, `aud`, `exp`, or nonce like an ID token.

Trusted issuer and transaction relationships must be established from OIDC configuration, the verified login result, and the endpoint being called. Do not force the application to look for an out-of-contract claim and skip all other checks when it is missing.

## 7. Mappers and Client Scopes Determine Returned Data

A mapper can be enabled for access tokens, ID tokens, and UserInfo independently depending on version capabilities.

Example:

| Claim | Access token | ID token | UserInfo |
|---|---|---|---|
| `preferred_language` | No if API does not need it | Yes per client need | Yes |
| `organization.department_code` | Yes if API needs it | Per policy | Per policy |
| API roles | Per mappers and scope | Not needed by default | Not needed by default |

This table is an illustrative design, not Keycloak defaults.

### 7.1. Present in token does not mean present in UserInfo

If a mapper does not emit to UserInfo, the endpoint may omit the claim even when the access token or ID token has it. Conversely, a UserInfo claim does not have to be placed into the access token beforehand.

### 7.2. Scopes must be applied

Check:

- Is the scope attached to the right client?
- Is it default or optional?
- Was an optional scope requested?
- Does the user qualify for the scope when role mappings apply?
- Does the mapper have the right source and data type?

Requesting `openid profile email` does not guarantee every profile attribute is emitted. Sources, mappers, and policies also determine the outcome.

### 7.3. Data sources must still be authoritative

UserInfo returned by Keycloak does not automatically turn a self-declared attribute into granted organizational membership. If users can edit their own `tenant_id`, a mapper may dutifully emit that value to the endpoint per configuration, yet the application still should not trust it as proof of approved membership.

Similarly, `email_verified` must come from verification mechanisms and trusted sources per policy, not an arbitrary user-writable field.

## 8. Freshness: UserInfo Can Differ from Tokens Without Being a Bug

Example:

```text
09:00  Token issued with name = Nguyễn An
09:05  User changes display name to An Nguyễn
09:06  Application reads old token payload
09:07  Application calls UserInfo
09:08  Application obtains a new token via appropriate flow
```

The old token payload still holds the 09:00 value. UserInfo can read data from sources and mappers at call time, while the new token reflects the fresh issuance.

However, do not promise UserInfo is always absolute real-time data:

- Keycloak or providers may use caching.
- External sources have sync cycles.
- Mappers may read session-bound or specialized sources.
- Applications may cache UserInfo responses.

Test freshness requirements against real configuration. Timing differences are a cause to investigate, not a reason to arbitrarily pick whichever value is more convenient.

### 8.1. For display information

Names or languages may tolerate delayed updates per product policy. The application must know whether data comes from tokens, UserInfo, or a database copy.

### 8.2. For permission-affecting information

If organizational info or approval level changes, latency can lead to unintended access. Do not use UserInfo as a promise of instant permission revocation unless that mechanism is designed and verified.

## 9. UserInfo Is Not Introspection

| Component | Primary goal | Example data |
|---|---|---|
| UserInfo | Subject information per OIDC contract | `sub`, name, email, permitted profile claims |
| Introspection | Token status and metadata per endpoint/config | Active status and permitted related data |
| Local JWT verification | Checking tokens per trust configuration | Signature, issuer, audience, expiration |

A successful UserInfo response must not be used to bypass access token audience checks at an API. The API must ensure the token is meant for its own resources.

Similarly, `active: true` from introspection does not automatically mean the user can edit every course. Token status and resource permission decisions are two separate layers.

Which endpoint to call per request must follow token architecture and freshness needs, not because an endpoint's name sounds like `check user`.

## 10. UserInfo Is Not a Session Refresh Mechanism

Calling UserInfo does not automatically:

- Extend the access token.
- Issue a new refresh token.
- Re-run MFA.
- Prove the user recently interacted with the browser.
- Terminate or synchronize all application sessions.

If an access token expires, use the refresh flow or appropriate re-authentication. Do not keep calling UserInfo endlessly or treat an error response as a reason to extend local lifetimes.

With logout or account revocation, UserInfo behavior depends on endpoint checks and deployment state. Do not infer from UserInfo results that every API verifying JWTs locally shares the same latency and decision.

## 11. Choosing How to Fetch Data by Need

| Need | Suitable approach |
|---|---|
| Confirm login result for OIDC client | Verify ID token and transaction per library |
| API access decision | Verify access token or designed mechanism, then check resource permissions |
| Display minimal profile already in ID token | Use verified claims per contract |
| Fetch additional permitted profile info | Call UserInfo at right endpoint/token and match subject |
| Inspect what a token contains during debugging | Decode in a controlled tool, marking data unverified |
| Check token status online | Use introspection if architecture supports and requires it |
| Full user profile administration | Use permissioned admin mechanisms; UserInfo does not replace Admin API |

Do not add a UserInfo call to every request just because the app can call it. Each call creates network dependency, IAM load, and another place handling personal data.

Conversely, do not cram the entire profile into the access token just to avoid every query. Balance minimal data, freshness, token size, and availability against real needs.

## 12. Controlled UserInfo Caching

If caching responses, determine:

- What data is cached and for how long?
- How is the cache key scoped to issuer, client, subject, and sharing boundaries?
- What happens when a user logs out, updates profile, or revokes consent?
- Is the cache shared across tenants or applications?
- How does the app behave when the token expires while cached profile data still exists?

Do not cache using email as the sole key. Email changes or reuse can attach data to the wrong person.

Cached profile data is not fresh access proof. A `userInfo` object sitting in memory does not permit an application to bypass authentication state or permission checks for the current request.

## 13. Browser, Backend, and Token-Sending Boundaries

### 13.1. Calling from the browser

An SPA may need CORS configured for the real origin. On CORS errors, check endpoints and origins; do not open all origins or add a client secret to the frontend to try fixing it.

Tokens sit inside the JavaScript boundary, so proper XSS defenses and token lifecycle management are required.

### 13.2. Calling from backend/BFF

A backend can hold tokens and call UserInfo server-side, then return only needed data to the frontend. The backend must still identify the right session and never expose an endpoint allowing users to arbitrarily direct it to send tokens to an external URL.

Do not return all internal claims raw just because UserInfo returned them. A BFF can maintain its own more minimal data contract with the UI.

### 13.3. Machine identity

A client credentials token is not equivalent to an end-user login. Do not rely on a response containing profile-like fields to attribute machine actions to a human.

Choose identification and auditing appropriate to the flow that actually issued the token.

## 14. Handling Errors Without Dropping Checks

| Symptom | Points to check |
|---|---|
| UserInfo rejects token | Expiration, token type, issuer, status, and OIDC scope/config |
| Missing email or name | Source data, client scopes, consent when used, and mapper's UserInfo flag |
| Receives HTML instead of JSON | Wrong endpoint, proxy, or hitting login page instead of protocol endpoint |
| Browser CORS error | Origin and corresponding access configuration |
| UserInfo has different `sub` than ID token | Do not merge profile; investigate mixed-up token/transaction |
| Token decodes but verification fails | Do not proceed using payload as trusted data |
| UserInfo 200 but API 403 | Check audience and resource permissions; the two endpoints have different duties |
| UserInfo differs from UI data | Timing, source, and application's own caches |

Exact HTTP codes and errors may vary by scenario/version. Do not infer a single cause from one error code.

If UserInfo fails, do not work around it by trusting an unverified payload. The product may use verified/cached data for display per policy, but must never infer higher privileges or pretend profile retrieval succeeded.

## 15. End-to-End Verification Process

1. Confirm issuer, client, user, and endpoints from trusted configuration.
2. Complete an OIDC login using a suitable library.
3. Distinguish access token and ID token, noting issuance time with necessary metadata.
4. Verify the ID token per transaction before establishing identity relationships.
5. Decode the token in a controlled environment for observation without treating that step as verification.
6. Call UserInfo with the right access token.
7. Match `sub` against the corresponding ID token.
8. Compare mappers and target outputs against observed claims.
9. Change a test attribute and check old token, UserInfo, and new token.
10. Test the API with a valid token and a wrong-audience token to separate profile from access permissions.

Record minimal evidence only; never copy full real tokens into reports. Selected identifiers and claims must also stay within protected tooling boundaries.

## 16. Practice Exercise

Create a non-sensitive attribute such as `preferred_language` and a mapper for a test client:

```text
ID token: enabled per exercise need
Access token: disabled
UserInfo: enabled
```

Then:

1. Log in and observe that the claim does not have to appear in the access token.
2. Call UserInfo and compare the subject with the ID token.
3. Change the language, comparing against the old token and a fresh fetch per actual configuration.
4. Disable the mapper's UserInfo target, then issue new tokens/transactions appropriately to observe the change.
5. Test an expired or out-of-context token in a controlled environment.
6. Verify the application does not treat UserInfo as a decision allowing edits to all resources.

The expected outcome is distinguishing data read from a token string, verified claims, and profile data returned from a trusted endpoint. Only by understanding the source, timing, and limits of each result can an application use UserInfo to enrich data while maintaining proper authentication and authorization boundaries.