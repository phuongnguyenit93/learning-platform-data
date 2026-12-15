# Opaque identifiers and server-side data

Suppose an application receives an access token `x9f...` after a user signs in. When decoding this string, the application sees no `sub`, `scope`, `aud`, or expiration. Yet the orders API still knows whom the token belongs to, whether it is still valid, and which data it is allowed to read. The reason is that the token string may act solely as an **opaque identifier**: an unpredictable reference value, while **state and authorization data are managed server-side**.

This lesson belongs to the **Token format** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The goal is to understand how opaque tokens connect to trust models and the token lifecycle in OAuth 2.0/OIDC: issuing secure identifiers, looking up data at the authorization server, checking audience/scope, expiration, revocation, storage, and mitigating token theft or replay risks.

## 1. What actually is an opaque identifier?

**Opaque** means *the recipient cannot infer contents or authorization meaning solely from the token's structure*. The token can be a random string used as a lookup key to a record on the authorization server (AS). This pattern is also called a **reference token**.

```text
Access token client receives:  4TRP...dVw  (illustrative value, not a real token)

Authorization Server:
  token_lookup_key    ->  record-8127
  record-8127:
    subject           ->  user-123
    client            ->  orders-web
    audience          ->  orders-api
    scopes            ->  orders.read
    expires_at        ->  ...
    revoked           ->  false
```

In this example, `subject`, `audience`, and `scopes` are **data stored and managed by the AS**; they are not encoded directly into the opaque string for the API to parse out. Looking like a random string does not itself prove a token is valid. Only the AS or an entity authorized to look up and verify state has the basis to answer whether the token is active.

Distinguishing related concepts:

| Concept | Meaning | Should it replace an opaque token? |
|---|---|---|
| **Opaque token / reference token** | An issued credential, often a random string pointing to server-side state. | Yes, when the system designs tokens using the reference pattern with full lifecycle management. |
| **User ID / order ID / client ID** | Business or application identifier, potentially public. | **No.** Knowing a user ID must never equate to having that user's privileges. |
| **Session ID** | Server-managed session identifier, typically paired with cookies. | Shares similar principles yet is **not identical** to an OAuth access token; scope, transport, and recipients differ. |
| **JWT access token** | Token with claims represented in a JSON Web Token structure and usually signed. | An alternative format choice; APIs can verify locally per policy. |
| **Refresh token** | Credential used to request new access tokens at the token endpoint. | May use an opaque string, but serves a **different purpose** than an access token. |

A string like `user-123`, an auto-incrementing ID, the current timestamp, or a predictably generated UUID **is not a secure opaque bearer token**. *Opaqueness* and **cryptographic unpredictability** are two distinct properties, both requiring attention.

## 2. Why keep authorization data on the server?

In the reference model, **the token carries minimal information**, while the AS retains the attributes needed for verification. As a result, the issuer can update token state without hunting down and modifying every issued token string.

Example AS-side access token record:

| Record field | Example | Purpose |
|---|---|---|
| `token_digest` | HMAC-SHA-256 of the token | Look up the token without storing the raw token in the database. |
| `token_type` | `access_token` | Distinguish API access capability from refresh tokens and other credentials. |
| `issuer` | `https://id.example.test` | Bind the record to the authoritative issuing system. |
| `subject_id` | `user-123` | Identify the principal per flow semantics; can be a user or a service. |
| `client_id` | `orders-web` | Bind the token to the authorized client. |
| `audience` | `orders-api` | Identify the API/resource permitted to accept the token. |
| `scopes` | `orders.read` | Represent granted permission scopes. |
| `issued_at`, `expires_at` | UTC timestamps | Compute validity period. |
| `revoked_at` | `NULL` if not revoked | Allow invalidating the token before expiration. |
| `grant_id` / `session_ref` | Internal correlation ID (if needed) | Support managing grants, sessions, and revoking related tokens. |

Field names are merely an **illustrative data model**, not a mandatory schema in OAuth 2.0 RFCs. Systems can store records in relational databases, key-value stores, durably managed caches, or multi-tier combinations. Nor does an opaque token **require** every implementation to have an identical single-row layout; this is simply a common reference-token architecture.

Notably, **the AS owns the authorization metadata**, and the resource server (RS/API) must not guess permissions from the token string. When the API needs to validate an opaque token, it relies on a trusted mechanism provided by the AS—typically **OAuth 2.0 Token Introspection** per RFC 7662, or an equivalent protected internal lookup.

## 3. Trust chain when using opaque access tokens

```mermaid
flowchart TD
    C[Client holding opaque access token] -->|Authorization: Bearer token| API[Resource Server / API]
    API -->|Send token over protected channel| AS[Trusted Authorization Server]
    AS --> DB[(Token / grant state store)]
    DB --> AS
    AS -->|active + scope + audience + subject per policy| API
    API --> V{Token active, matching audience and scope?}
    V -->|No| D[Reject request]
    V -->|Yes| O{Permitted on specific resource?}
    O -->|No| D
    O -->|Yes| P[Allow operation]
```

The trust chain comprises independent constraints:

1. **Client** receives the token from the authorization server via a valid OAuth 2.0 flow, such as Authorization Code + PKCE.
2. **Resource server** knows which AS is permitted to issue tokens for it; the introspection endpoint or lookup source must be configured/discovered from a trusted issuer, never arbitrarily chosen from caller input.
3. **AS** verifies that the token was genuinely issued, has the right type, is unexpired and unrevoked, and carries valid grant metadata.
4. **API** verifies `active`, audience, scope, and required contract attributes; then enforces **resource-level authorization**, such as whether the subject may view a specific order.

An introspection response with `active: true` only reflects **the token's status according to the AS**, and does not automatically authorize every API request. Similarly, possessing `orders.read` does not mean permission to read another user's orders.

## 4. Issuing identifiers: random, unpredictable, carrying no semantics

Opaque bearer tokens should be generated using a **cryptographically secure pseudorandom number generator** (CSPRNG) with sufficient entropy. For example, generating 32 random bytes (256 bits) and encoding with unpadded Base64URL produces a string of about 43 characters:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class TokenIdentifierGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private TokenIdentifierGenerator() { }

    public static String newOpaqueToken() {
        byte[] randomBytes = new byte[32]; // 256 random bits
        RANDOM.nextBytes(randomBytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(randomBytes);
    }
}
```

This illustrates **how to generate the secret identifier**, not a complete authorization server implementation. After generating the token, the server must still persist state, bind client/subject/audience/scopes, expiration, token type, handle rare collisions, and issue the token over a secure channel.

What not to do:

- Generating tokens with `Math.random()`, sequential counters, timestamps, or strings directly tied to user IDs. Those values are predictable or shrink the search space.
- Combining fields like `userId:scope:expiry` and merely Base64-encoding them while calling it an opaque token. Base64 is **representational encoding**, not a security mechanism.
- Reusing the same identifier for both access token and refresh token, or reusing old tokens when issuing new grants.
- Assuming UUID v4 or any long string is equally safe without checking generation method, entropy, and usage context. Properly generated UUID v4 is random, yet CSPRNG-built tokens provide explicit control over security bit strength and representation.

**Do not try to stuff claims into an opaque token.** Authorization attributes belong in the server record and should be disclosed only as needed to authorized consumers through a protected interface.

## 5. Storing identifiers server-side: plaintext or derived value?

Because bearer access and refresh tokens are **reusable secrets**, storing raw tokens in multiple places increases blast radius if a database or log is read without authorization. A common design is:

1. Generate a random token with sufficient entropy.
2. Compute a **lookup digest** from the token, such as HMAC-SHA-256 with a server-side secret key.
3. Store `token_digest` and granted metadata; return the **raw token only once** over a protected channel to the client.
4. When the token is presented back, the server recomputes the digest under the same rule, looks up the record, and checks status.

```mermaid
sequenceDiagram
    participant CL as Client
    participant AS as Authorization Server
    participant DB as Token store
    AS->>AS: Generate opaque token via CSPRNG
    AS->>AS: Compute HMAC(token) as lookup key
    AS->>DB: Store digest + client, subject, aud, scopes, expiry
    AS-->>CL: Return raw token once over HTTPS
    CL->>AS: Present token for check/refresh
    AS->>AS: Recompute HMAC(token)
    AS->>DB: Look up digest, read state and metadata
    DB-->>AS: Record or not found
    AS-->>CL: Corresponding endpoint response
```

For high-entropy tokens, a suitable cryptographic hash can also serve as a lookup key; HMAC with a server secret further separates token verification from a raw database dump. Neither approach **rescues a token stolen on the client side or in transit**. Their primary purpose is limiting damage if the storage backend is read.

Java example computing an HMAC digest (the key must be loaded from a secret management system; never hardcode it in source code):

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public static byte[] tokenLookupDigest(String token, SecretKey hmacKey)
        throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(hmacKey);
    return mac.doFinal(token.getBytes(StandardCharsets.US_ASCII));
}
```

This is an **illustrative method snippet** showing the algorithm, not a standalone runnable Java file. Production applications must validate token length/format before lookup, bound processing resources, protect the HMAC key, separate environments, and support **digest key rotation** (such as storing a key version and accepting still-valid versions during transitions).

If issued tokens follow a fixed Base64URL format, validate input length and character limits, return generic errors on mismatch, avoid logging input values, and **avoid revealing** whether a token exists through timing differences or overly detailed error messages.

## 6. Example data schema and validity checks

To visualize server-side data accurately, here is a **conceptual** relational schema:

```sql
CREATE TABLE oauth_token_records (
    token_digest       BYTEA PRIMARY KEY,
    token_kind         VARCHAR(24) NOT NULL,
    issuer             VARCHAR(255) NOT NULL,
    subject_ref        VARCHAR(255),
    client_id          VARCHAR(255) NOT NULL,
    audience           VARCHAR(255) NOT NULL,
    scopes             TEXT NOT NULL,
    issued_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    revoked_at         TIMESTAMP WITH TIME ZONE,
    grant_ref          VARCHAR(255)
);
```

This schema illustrates only **a single primary audience** and text-represented scopes. If tokens carry multiple audiences, multiple scopes, or complex grant relationships, design proper join tables/data types, query-aligned indexes, and consistent data rules. The `token_kind` column helps prevent confusing access tokens with refresh tokens. Production systems need tenant isolation, read/write access controls, encryption at rest where required, backups, retention controls, and cleanup of expired records.

A token is considered active only when it **simultaneously** satisfies all applicable conditions: a valid record is found; correct token kind; before `expires_at`; unrevoked; grant/client not disabled; and AS policy allows use. If there is a start time (`not_before`) or additional session/grant state, check those as well.

Do not simply delete expired records and assume auditing and revocation are adequately handled. Data deletion, audit trails, and incident response processes have **separate purposes and retention periods**.

## 7. How do APIs verify opaque tokens via introspection?

The resource server cannot decode an opaque token to read claims. Under **RFC 7662**, the RS can send a request to its trusted AS's token introspection endpoint. Abbreviated example:

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL_EXAMPLE>

token=OPAQUE_ACCESS_TOKEN_EXAMPLE&token_type_hint=access_token
```

In this example, `Authorization: Basic ...` illustrates **one** authentication method for the introspection caller; deployments may use others supported by the AS, such as mTLS. `token_type_hint` hints at the token kind and does not replace actual token verification by the AS. All example values are placeholders.

Illustrative response when the token is still active:

```json
{
  "active": true,
  "client_id": "orders-web",
  "token_type": "Bearer",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": "orders-api",
  "iss": "https://id.example.test",
  "iat": 1795410000,
  "exp": 1795410900
}
```

When the token is invalid or invalidated, the response may be simply:

```json
{
  "active": false
}
```

**`active: true` alone is not enough to permit the request.** The resource server must still check:

| Check | Example | Why is it needed? |
|---|---|---|
| Response origin | Configured introspection endpoint from a trusted AS, using TLS and RS authentication. | Prevent attackers from supplying a forged `active: true` response. |
| Status and timestamps | `active == true`; verify provided time bounds. | Expired or revoked tokens must not continue working. |
| Token type and semantics | Record is a valid access token, not a refresh token or ID token. | Prevent token misuse across purposes. |
| Audience | `aud` contains `orders-api`. | Tokens meant for another API are invalid at the orders API. |
| Scope/permissions | Has `orders.read` for a read operation. | A valid token does not grant permission to do everything. |
| Resource-level permissions | `user-123` is permitted to view order `ORD-101`. | Prevent BOLA/IDOR and cross-tenant access. |

RFC 7662 defines the introspection response, yet **does not guarantee** every AS returns all optional fields or uses identical audience/subject conventions. The RS must establish a clear contract with the AS: if a field required by API policy is missing, **never infer permission by default**.

Introspection is one option, not a mandate that every API call an endpoint on every request in every architecture. An AS and RS within the same trust domain may share an internal verification mechanism; even then, data-origin authentication, record access control, and consistent state updates remain necessary.

## 8. End-to-end flow: issuance, usage, revocation

Example of a web application needing to read orders via OAuth 2.0/OIDC:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client application
    participant AS as Authorization Server / OP
    participant DB as Token store
    participant API as Orders API
    U->>C: Request to view orders
    C->>AS: Authorization Code + PKCE (openid, orders.read)
    AS->>U: Authenticate and prompt consent if needed
    U-->>AS: Complete
    AS->>DB: Create opaque access token, store digest and metadata
    AS-->>C: Access token (+ ID token, refresh token if issued)
    C->>API: GET /orders (Authorization: Bearer token)
    API->>AS: Introspection using API credentials
    AS->>DB: Look up token digest, expiry, revocation, grant
    DB-->>AS: Token active, scope, audience, sub
    AS-->>API: active=true + permitted metadata
    API->>API: Check audience, scope, order permissions
    API-->>C: Return permitted data
    Note over AS,DB: Admin or client revokes token/grant
    AS->>DB: Mark revoked / close grant
    C->>API: Retry call with old token
    API->>AS: Introspection (if not serving stale cache)
    AS-->>API: active=false
    API-->>C: 401 Unauthorized
```

The OIDC **ID token** in this flow is a JWT intended for the **client** to confirm the login event; it does not become an access token. The **refresh token**, if issued, goes solely to the **AS token endpoint** to obtain new access tokens; it may likewise be an opaque identifier with its own server-side data and protections.

In systems caching introspection results, when revocation takes effect at the API depends on cache TTL/invalidation mechanisms. The diagram depicts the path when the API checks fresh state, and does not guarantee every revocation is detected instantaneously.

## 9. Revocation, rotation, and server-side lifecycle management

An advantage of reference tokens is that the AS can **update the record state** to stop further usage whenever recipients check fresh state. Common events:

| Event | Server-side AS change | What the RS must care about |
|---|---|---|
| Access token expires | `expires_at` passes; lookup/introspection returns inactive. | Reject token and return appropriate response. |
| Access token revoked | Mark `revoked_at` or remove reference record. | Reject on subsequent fresh state check; caching can delay detection. |
| Grant revoked / logout | AS policy may invalidate associated tokens. | Do not assume every system automatically revokes all sessions/API tokens immediately. |
| Access token refresh | Client sends refresh token to AS; AS verifies and issues new token. | New access token can have its own digest/record and expiration. |
| Refresh token rotation | AS issues the next refresh token and invalidates the old one. | Detecting reuse of an old token can signal theft. |
| Permission change | AS or policy engine updates grants/roles/scopes per policy. | Clarify whether introspection returns live permissions or issuance-time permissions; API still checks current business authorization. |

RFC 7009 describes **OAuth 2.0 Token Revocation**. Calling the revocation endpoint does not automatically invalidate all other issued tokens; whether linked tokens are invalidated depends on token type and server policy. With refresh token rotation, operations must be **atomic** (or equivalently synchronized) so two concurrent requests using an old token do not unintentionally mint two valid successor refresh tokens.

With opaque tokens, the AS can track a **token family** for refresh tokens and detect reuse of a superseded token. Upon detecting signs of replay, the server can revoke the entire family and require re-authorization. Policies should not react solely to a single network error without accounting for race conditions, retries, and legitimately designed client behavior.

## 10. Trade-offs of keeping data server-side

| Criterion | Opaque/reference access token | Self-contained JWT access token |
|---|---|---|
| What the client sees | Usually only an identifier that does not explain permissions. | JWT payload is readable if unencrypted; signatures do not hide contents. |
| Where authorization state lives | AS/token store or server-side state mechanism. | Claims live inside the token, optionally paired with auxiliary AS/RS state. |
| API verification | Usually requires introspection or internal lookup. | Can verify signature and claims locally using issuer, JWKS, audience, and policy. |
| Revocation | Straightforward control when API checks fresh state. | Self-verifying JWTs can remain usable until `exp` unless denylist/introspection/revocation mechanisms are added. |
| Connectivity dependency | API may depend on AS/state store and network. | Less per-request AS dependency once keys/trusted config are cached. |
| Operational load | Requires lookups, caching, capacity, introspection authorization, and token store availability. | Requires key management, signatures, clock skew handling, claim lifecycles, and token size limits. |
| Risk if token is stolen | Bearer token can still be replayed while valid. | Bearer JWT can likewise be replayed while valid. |

You cannot conclude "opaque is always safer than JWT" based solely on format. Security depends on **entropy, trust sources, audience/scope, lifetime, storage, transport, caching, revocation, and replay defenses**. An opaque token without proper status and authorization checks can still lead to severe vulnerabilities.

### Introspection caching and state freshness

Querying the AS on every request adds latency and creates a runtime dependency. APIs may cache introspection results briefly, provided they clearly define:

- **Cache TTL** must not exceed remaining token validity or acceptable risk thresholds; expired tokens must be rejected even if cached as `active: true`.
- **Cache keys** avoid exposing raw tokens—use a digest/HMAC and partition by issuer/audience or allowed context.
- **Revocations and permission changes** may take until cache expiry to apply unless reliable invalidation exists.
- **AS or network failures** must never be treated as valid tokens. Whether to honor an unexpired verified cache entry or deny access depends on risk policy; never synthesize `active: true` because introspection timed out.
- **Availability of the AS** and token store must factor into the API's SLO. Apply load limits, timeouts, circuit breakers, and monitoring without bypassing authorization checks.

## 11. Protecting opaque identifiers from theft and replay

An opaque access token using the **Bearer** scheme remains a credential: anyone holding a valid token string can generally use it to call the API. "Not being able to read claims" **does not stop** an attacker from replaying a stolen token string.

Controls must work together:

1. **Transport protection:** HTTPS/TLS; avoid placing tokens in URL queries, referrers, or improper redirects; transmit bearer access tokens in the `Authorization` header per RFC 6750.
2. **Minimize exposure surface:** never write raw tokens into logs, traces, analytics, crash reports, source code, unprotected backups, or client error responses.
3. **Appropriate client-side storage:** web apps should consider BFF/session cookies with `HttpOnly`, `Secure`, `SameSite`, and CSRF defenses; native apps use OS secure secret storage. Never assume `localStorage` resists XSS.
4. **Reduce stolen-token value:** short-lived access tokens, minimal audience and scope, resource-level permission checks; monitor anomalies and support revocation.
5. **Replay defense as required:** consider **sender-constrained tokens** such as DPoP or mTLS when infrastructure supports them. Sender-bound tokens are far harder to use from another environment than plain bearer tokens. Rotation helps detect refresh token reuse.
6. **Restrict introspection callers:** only authorized resource servers may query; authenticate callers, limit returned metadata, prevent endpoint abuse, and block unauthorized parties from probing tokens in bulk.

Never confuse **token unpredictability** with **stolen-token replay resistance**. High entropy stops guessing unknown tokens; it does not stop someone who already copied a token from reusing it. Those two defense layers must be engineered separately.

## 12. Implementation and validation: common pitfalls

| Scenario | Correct handling | Mistake to avoid |
|---|---|---|
| API receives a token that cannot be looked up. | Reject per policy, e.g., `401`, without disclosing whether the token exists. | Creating a default principal or treating "random-looking" tokens as valid. |
| Unexpired access token has `aud = payments-api`. | `orders-api` rejects it. | Skipping audience verification because AS returned `active: true`. |
| Valid access token lacks `orders.write`. | Reject the operation, typically `403 insufficient_scope`. | Checking only `active` and ignoring scope. |
| Access token has `orders.read`, yet user reads another user's order. | Verify owner/tenant and reject. | Allowing because bearer token is valid and scope is present. |
| Refresh token mistakenly sent to resource API. | Reject for wrong token type and wrong recipient. | Using refresh tokens as long-lived access tokens. |
| Old refresh token reused after rotation. | Apply replay detection / family revocation policy as appropriate. | Minting new tokens indefinitely on reuse. |
| Introspection endpoint temporarily unreachable. | Fail closed or honor unexpired verified cache per policy; alert operations. | Allowing requests simply because the endpoint errored. |
| Database backup is leaked. | Preserve token secrecy via digest/HMAC and access/key controls. | Storing raw access/refresh tokens in easily queried/logged columns. |
| Client sends token in URL query. | Use Authorization header/TLS and monitor leaks. | Putting tokens in access logs, browser history, and referrers. |

**Hands-on exercise:** Design an orders service with 10-minute opaque access tokens and rotating refresh tokens. Diagram the AS, token store, API, and client. Describe the stored records and check sequence on `GET /orders/42`. Then test three variants: (a) expired token, (b) unexpired token with wrong audience, (c) unexpired token with right scope lacking permission on the specific order. Explain why all three must be rejected even though **the root cause and verification checkpoint differ**.

### Self-assessment questions

1. Why must an opaque identifier be generated with a CSPRNG and sufficient entropy?
2. Why can an API not deduce permissions merely by inspecting an opaque token string?
3. Which fields should be stored at the AS, and which must **never** enter logs?
4. What is the difference between `active: true`, valid `aud`, sufficient scope, and permission on a specific order?
5. Why might token revocation at the AS not take effect immediately if the API caches introspection results?
6. Which threat does digest/HMAC storage mitigate, and which threat does it **not** solve when a token is stolen?

## 13. Key takeaways

- An **opaque identifier** is an unpredictable credential used to **reference** server-managed data/token state. The string itself carries no claims that clients/APIs can reliably self-interpret.
- **The AS-side token store** can hold subject, client, audience, scopes, expiration, revocation state, and grant relationships; storing a **digest** rather than the raw token reduces database leak impact.
- **The resource server** verifies opaque tokens via the AS/introspection or another trusted mechanism, then continues checking **audience, scope, and permissions on concrete resources**.
- **Access tokens, refresh tokens, and ID tokens** serve distinct purposes; opaqueness does not eliminate the requirement to separate token types and recipients.
- **Revocation is more straightforward with centralized state**, though subject to data freshness and caching. Entropy resists guessing; defending against theft/replay requires TLS, secure storage, least privilege, and sender-constraining mechanisms when needed.

### Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): issuing access/refresh tokens and client authorization.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access token usage and API error handling.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying token status and metadata at the AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation interface.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token security, rotation, and replay mitigation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): contrasting the JWT access token model with reference/opaque tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): role of the ID token and identity authentication in OIDC.
