# Claims in access tokens, ID tokens, and UserInfo

During an OIDC login via Keycloak, an application can receive an ID token, an access token, and later call UserInfo. All three can contain information about the same subject, yet they serve different recipients and purposes. They are not three interchangeable copies.

The **ID token** helps the OIDC client confirm the user authentication result. The **access token** is sent to a resource to request access per that resource's contract. **UserInfo** is an endpoint returning information about the subject based on the access token, scopes, and corresponding configuration.

This lesson belongs to the **Scopes and mappers** chapter, focusing on how to design and inspect claims in Keycloak. The content applies to web apps, SPAs, mobile apps, and APIs across platforms, independent of programming language or security framework.

## 1. Responsibility map

| Component | Primary consumer | Purpose | What not to do |
|---|---|---|---|
| ID token | OIDC client that performed login | Confirm authentication result and subject info for the client | Send instead of an access token to call APIs |
| Access token | Targeted API/resource server | Serve as evidence for resource access requests | Treat every readable token as valid login proof for any client |
| UserInfo response | Client permitted to fetch info | Provide profile data per contract | Treat as an authorization token or session-extension mechanism |

The refresh token has a different job: obtaining new tokens through permitted flows. Do not use a refresh token as a user profile or send it to business APIs.

## 2. Where do the three components appear in the flow?

Example `learning-web` application using Authorization Code with PKCE and an appropriate client authentication method:

```mermaid
sequenceDiagram
    participant U as User
    participant C as OIDC client
    participant K as Keycloak
    participant A as Course API
    U->>C: Initiate login
    C->>K: OIDC authentication request
    K-->>C: Authorization code via callback
    C->>K: Exchange code per protocol
    K-->>C: ID token and access token per request/config
    C->>C: Verify ID token and transaction result
    C->>K: Call UserInfo with access token if needed
    K-->>C: Permitted subject information
    C->>A: Call API with access token
    A->>A: Verify token and check resource permissions
```

Not every flow has an ID token. For example, client credentials typically serve machine identities and are not a human user login under the same model. Do not force a machine token into acting as proof that a human just logged in.

## 3. Claims are contextual data

A claim is a piece of information represented in a token or protocol response. Claims can be grouped into categories:

| Category | Example | Purpose |
|---|---|---|
| Identification and issuance | `iss`, `sub`, `aud` | Who issued it, who it represents, who it is for |
| Time and transaction | `iat`, `exp`, `nonce`, `auth_time` depending on token type | Bound validity and authentication binding |
| Profile | `name`, `given_name`, `email` | User information per configuration |
| Permissions or access context | Roles, `scope`, permissions per contract | Inputs to authorization decisions |
| Custom attributes | `preferred_language`, organization details | System-specific requirements |

Not every claim must appear in all three targets. A claim's meaning also depends on token type, data source, and issuance policy.

## 4. ID token: authentication evidence for the OIDC client

### 4.1. The recipient is the login client

The ID token has an audience corresponding to the OIDC client per protocol rules. For example, a token intended for `learning-web` does not automatically become a valid access token for `course-api`.

Illustrative payload excerpt:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-subject-for-this-client",
  "aud": "learning-web",
  "iat": 1800000000,
  "exp": 1800000300,
  "auth_time": 1799999970,
  "nonce": "nonce-bound-to-the-login-request",
  "name": "Nguyễn An",
  "email": "an@example.com"
}
```

The timestamps and values above only illustrate structure. Not every ID token contains all optional claims shown in the example.

### 4.2. Verify before use

The client must use an appropriate OIDC library to check:

- Signature and algorithm per trust configuration.
- Expected issuer.
- The client's own audience and related rules when multiple audiences exist.
- Expiration, along with clock skew within configured limits.
- `nonce` matching the transaction when used in the request.
- Additional flow conditions, such as authentication time requirements if any.

Do not merely decode the payload and grab `sub` to create a session. A JWT issued by another system or meant for another client can have similar-looking fields.

### 4.3. Profile claims are additionally configured

`name` or `email` can appear when scopes and mappers emit data into the ID token. Do not assume all user attributes are present here.

The ID token helps the client understand the login result. If an API requires the `course.edit` permission, the API must still receive an appropriate access token and check permissions per its own contract.

## 5. Access token: access evidence for resources

### 5.1. The API is the primary verifier

The access token is sent to the API via bearer mechanism or the deployment's corresponding mechanism. The API must verify the token before trusting claims.

Illustrative payload excerpt with common OIDC mappers:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-subject-for-this-client",
  "aud": "course-api",
  "azp": "learning-web",
  "iat": 1800000000,
  "exp": 1800000300,
  "scope": "openid profile email",
  "resource_access": {
    "course-api": {
      "roles": ["course.read", "course.edit"]
    }
  },
  "preferred_language": "vi"
}
```

This is not a mandatory contract for every client. Claims and role structures depend on configured scopes, mappers, role boundaries, and token modes.

### 5.2. Audience and initiating client are not the same concept

In the example:

```text
azp: learning-web
  → info about the client involved in requesting the token

aud: course-api
  → target resource intended to consume the token
```

The API must not simply see `course.edit` and ignore audience. A token with the same role string that is not meant for that API must be handled according to proper verification policy.

Audience can be a string or a list depending on the token. Verification logic must handle the exact forms permitted by the contract.

### 5.3. Roles are not the whole of resource permissions

The token may indicate the subject holds an edit role, yet the API must still check:

- Which tenant the course belongs to.
- Whether the subject has a relationship with the resource.
- Whether the resource state allows editing.
- Whether additional authentication or approval conditions apply.

The access token is an input to the authorization decision; it does not enforce access control across every API by itself.

### 5.4. Not every access token needs abundant profile data

An API may only need `sub`, audience, and relevant permissions. Email, full name, all groups, or detailed organization info may be unnecessary.

The more data included, the larger the token and the more systems receive copies of profile data. Emit only the claims the API genuinely uses.

OAuth in general does not require every access token to be decodable as a JWT by clients. Keycloak commonly issues JWTs in familiar setups, but clients should use tokens per the protocol contract rather than building arbitrary dependencies on every internal claim.

## 6. UserInfo: retrieving subject info via endpoint

### 6.1. Use the access token to call it

For realm `learning`, the URL typically looks like the following, depending on deployment hostname and context path:

```http
GET /realms/learning/protocol/openid-connect/userinfo HTTP/1.1
Host: sso.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

The token and scopes must be appropriate for accessing UserInfo, where the `openid` context is a factor to verify when using OIDC. An ID token is not a substitute for an access token in this header.

An illustrative response:

```json
{
  "sub": "opaque-subject-for-this-client",
  "name": "Nguyễn An",
  "preferred_username": "an",
  "email": "an@example.com",
  "email_verified": true,
  "preferred_language": "vi"
}
```

Actual data depends on mappers, scopes, source values, and permissions. Do not assume UserInfo returns every attribute visible in the Admin API.

### 6.2. Match the subject

When a client uses UserInfo alongside an OIDC login result, `sub` in UserInfo must match the subject in the ID token of the corresponding transaction/context before using profile data.

Do not correlate two results merely because emails match. Matching `sub` prevents attaching another subject's profile to the current session.

Also do not assume `sub` is always identical across all clients or equals the user ID in the Admin API. Subject configuration can produce per-client representations.

### 6.3. A JSON response is not a new access token

UserInfo typically returns data over HTTPS, or can use signed/encrypted responses when configured and supported. The client must handle the agreed response format.

Calling UserInfo does not renew an access token, does not replace a refresh token, and does not grant additional permissions. It is a data-retrieval operation, not a flow to request new business resource access.

### 6.4. Can reduce data carried everywhere

If information is only needed when opening a profile page, fetching it via UserInfo by design can be cleaner than putting it into every access token. However, consider latency, availability, caching, and when the data is read.

UserInfo is not a guarantee that all source systems reflect changes instantaneously. Providers, caches, and mappers can affect results; test actual configuration.

## 7. Mappers decide which targets receive claims

An attribute mapper usually has options to emit data into access token, ID token, and UserInfo depending on version capabilities.

Example contract:

| Claim | Access token | ID token | UserInfo | Reason |
|---|---|---|---|---|
| `preferred_language` | Only if API needs it | Optional | Optional | Supports language UX |
| `organization.department_code` | Yes if API needs context | Per client need | Per profile policy | Controlled organizational info |
| Roles for `course-api` | Yes per scope and mapper | Not needed by default | Not needed by default | Supports API permission checks |
| Detailed contact data | Restricted | Restricted | Only when needed and allowed | Minimize data sprawl |

This table is a design example, not Keycloak's default configuration.

### 7.1. Enabling one target does not enable others

If a mapper only enables the access token, not seeing the claim in the ID token or UserInfo can be completely expected. Conversely, having a claim in UserInfo does not prove the access token contains the same field.

When testing, explicitly note which response type you are inspecting. Do not name a generic variable `token` and confuse an ID token with an access token.

### 7.2. Client scopes must actually apply

A mapper inside a client scope contributes only under the conditions in which the scope is applied. Check:

- Is the scope attached to the right client?
- Is it default or optional?
- Was the optional scope requested?
- Are there role conditions affecting applicability?
- Is a dedicated mapper or another scope writing the same target claim?

### 7.3. Special token modes need their own contract

If using lightweight access tokens or introspection-related settings, some data may be restricted or have separate emission flags. Check the features of your running version rather than assuming every response type carries identical claims.

Introspection is also not synonymous with UserInfo. One endpoint checks token status/metadata; the other serves subject information per the OIDC contract.

## 8. Requesting a scope does not mean every claim is always present

Requesting:

```text
scope=openid profile email
```

does not guarantee the token contains every profile field or every email address. Results still depend on source data, mappers, applicability conditions, consent (when used), and target flags.

Applications should classify claims:

- **Required by protocol/flow:** missing or invalid must fail verification per corresponding rules.
- **Required by application contract:** application handles missing data according to designed policy.
- **Optional:** absence must not grant permissions or invent sensitive default values.

For example, missing `name` might just require a fallback display format. Missing tenant info required for an operation must not cause the application to grant access to all tenants by default.

A client scope's name also does not necessarily appear in the `scope` claim, since configuration can control how scope names are represented. Inspect mapper target claims and effective scopes, not just a single name string.

## 9. Stable identifiers vs. mutable data

### 9.1. Use issuer and subject to correlate OIDC identities

In appropriate contexts, the pair `iss` and `sub` helps applications identify a subject per issuer. Email and username are mutable or potentially recycled data, so they should not be treated as immutable keys merely because they appear in a signed token.

If a client uses UserInfo, the issuer comes from trusted protocol configuration and login results; do not assume the UserInfo JSON response always includes an `iss` field like an ID token.

### 9.2. Subject is not the sole business key of every system

Applications may have their own customer IDs or student IDs. Manage the relationship between business entities and login identities carefully, especially across multiple IdPs, realm changes, or re-registrations.

Deleting a user and recreating one with the same email does not prove it is the same prior identity. Do not automatically return old data merely because an email claim matches a string.

### 9.3. email_verified has meaning within specific sources and policies

A verification flag represents status according to the issuance mechanism and trusted source. It does not replace identity-linking steps, IdP trust evaluation, or resource ownership verification.

Do not emit this flag from a self-editable attribute and trust it as independent verification evidence.

## 10. Data freshness and already issued tokens

Example:

```text
10:00  ID token and access token issued with preferred_language = en
10:01  User changes language to vi
10:02  Application still holds the token issued at 10:00
10:03  Application calls UserInfo per design
10:04  Application obtains a fresh token via appropriate flow
```

Tokens issued at 10:00 do not automatically change to `vi`. UserInfo can reflect data per source and mappers at call time; a new token reflects data as of the new issuance. Test freshness against actual providers and caches.

Applications may also hold their own profile copies, adding another stale data layer. Thus, when a display name appears unchanged, determine whether the application is reading from the ID token, access token, UserInfo, or its own database.

For role or tenant claims affecting permissions, staleness is not merely a UI issue. Design token lifetimes, caching, and update/revocation mechanisms to meet resource requirements.

## 11. How using the wrong token causes security bugs

### 11.1. API accepting an ID token

An API that only checks the signature and accepts an ID token meant for `learning-web` bypasses recipient boundaries. An ID token is not an access token meant for `course-api`.

APIs need explicit token contracts and must verify audience and corresponding conditions. Do not accept every JWT from the realm merely because it shares the signing key.

### 11.2. Client establishing a session from an arbitrary access token

An access token intended for another resource does not prove the client completed a proper OIDC login transaction. Clients must verify login outcomes per OIDC flow and library, including the ID token when the flow issues one.

### 11.3. Mixing UserInfo from a different token

If an application fetches UserInfo using another token and merges it into the current session by email, it can attach the wrong profile. Verify matching `sub` and manage transactions/tokens cleanly.

### 11.4. Treating a decoded payload as trusted data

Base64URL decoding does not verify issuer, signature, or expiration. Only use claims for authorization decisions after all token verification checks pass.

## 12. Data in claims is not automatically kept secret

A signed JWT is not encrypted by default. Any holder of the token can read the payload in standard signed-only configurations.

Do not put passwords, client secrets, OTP seeds, private keys, or unnecessary data into any claim. Limit personal information and internal organizational structures emitted to clients/APIs.

Putting fewer claims in access tokens does not mean entire UserInfo responses can be dumped into logs. Both tokens and profiles must be protected in storage, transit, and support tools.

An access token is a bearer credential under bearer design: whoever holds it can attempt to use it within its valid window and scope. Do not share real tokens just so someone can "inspect the claims" over uncontrolled channels.

## 13. Designing a contract for a specific application

For example, a learning platform might define:

```text
ID token:
- used to verify login for learning-web;
- contains minimal display data per mappers;
- not sent to course-api in place of an access token.

Access token:
- audience matching course-api;
- contains roles or permissions required by the API;
- contains tenant context from an authoritative source if required by contract.

UserInfo:
- returns profile information when needed by the client;
- subject must match the login result;
- does not replace course permission decisions.
```

For each custom claim, document name, type, source, edit permissions, emission targets, missing-data handling, and freshness requirements. If the claim is used for authorization, document accompanying resource checks.

Do not copy all claims into one session object and let every component treat them as equally verified. Keep sources and intended uses distinct.

## 14. Verification and troubleshooting workflow

1. Confirm the exact realm, client, subject, and flow in use.
2. Record requested scopes and actually applied scopes.
3. Inspect mappers and emission targets for each claim.
4. Issue fresh tokens, clearly distinguishing access token and ID token.
5. Verify using trusted libraries/mechanisms before reading data for decisions.
6. Call UserInfo with the right access token when needed.
7. Match `sub` against the ID token in the corresponding context.
8. Test the API with a valid access token and an inappropriate token in a test environment.
9. Compare timestamps of source data, tokens, and application caches.

Common symptoms:

| Symptom | Where to check |
|---|---|
| Claim is in ID token but missing in access token | Mapper target flags and which token type is being inspected |
| UserInfo is missing a custom claim | UserInfo mapper flag, applied scopes, and source data |
| UserInfo rejects the request | Valid token, OIDC/scope context, endpoint, and version config |
| API rejects despite having role | Audience, issuer, token type, role namespace, and resource conditions |
| UserInfo and token show different display names | Issuance time, profile edits, and caches/providers |
| App creates duplicate/wrong accounts | Correlation via `iss`/`sub` instead of email or username |
| Token after change looks identical | Was a new token truly issued for the right client and scopes? |
| Token decodes cleanly but verification fails | Signature, keys, algorithm, issuer, audience, and expiration |

Do not rely on a single HTTP status code to pinpoint a cause conclusively. Cross-check sanitized logs and actual protocol configuration.

## 15. Lab exercise

Using a test realm and client:

1. Create a user with a preferred language and one non-sensitive attribute.
2. Configure a mapper to emit the attribute only into the ID token; inspect access token and UserInfo.
3. Switch target to access token and issue a fresh token.
4. Enable UserInfo per mapper options and check the result using the access token.
5. Confirm `sub` matches the corresponding ID token.
6. Edit source data and compare old token, UserInfo, and new token.
7. Try calling an API with the ID token to confirm the API rejects it per contract.
8. Try an access token with the wrong audience to confirm the API does not check signature alone.
9. Test missing or mistyped claims using synthetic test data.

The expected outcome is knowing which component receives which information, where claims originate, and what checks occur before use. The ID token serves authentication verification for the client, the access token serves resource access, and UserInfo serves subject data retrieval. Mapper design pays off when these three responsibilities stay clearly separated in both configuration and application code.