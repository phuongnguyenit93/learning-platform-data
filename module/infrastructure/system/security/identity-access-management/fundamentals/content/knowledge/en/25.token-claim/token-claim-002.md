# Opaque Token

An opaque token is a token whose internal structure the consumer does not rely on to interpret information. In API architecture, the term usually refers to a hard-to-guess string acting as a reference to an authorization context managed server-side. The client receives that string and presents it to the API; the API uses a trusted mechanism to determine whether the token is still valid and which operations it permits.

Being opaque does not mean the token is encrypted, nor does it mean a leaked token is harmless. To understand how to protect an IAM system, separate token format, token verification method, and authorization decision.

## 1. A Token Represents an Access Context

Suppose a reporting application needs to read a user's invoices. The Authorization Server (AS) issues an access token with read permission; the Resource Server (RS), i.e., the invoice API, enforces access control.

Example dummy token string used in this lesson:

```text
ot_demo_R7kQ2mV9xN4cL8sT6pA3
```

This string is for illustration only, not a real token or an example of production-grade randomness. The client does not split the string to find `userId`, permissions, or expiration date. The token may look completely different after the AS changes how it issues tokens, while the contract for using the access token remains unchanged.

[RFC 6749, Section 1.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.4) describes an access token as an access credential and allows both reference-style tokens and tokens containing verifiable information. Thus, OAuth 2.0 does not require an access token to be a JWT.

In this lesson, the primary architecture is a reference-style opaque access token. A typical implementation stores information associated with the token on the AS side, such as subject, client, permissions, target resource, expiration, and revocation status.

## 2. Distinguishing Three Independent Concepts

| Concept | Question it answers | Examples |
|---|---|---|
| Format | Does the recipient directly interpret the token? | Opaque or JWT format |
| Usage mode | Does the sender only present the token or also prove key possession? | Bearer or sender-constrained |
| Verification method | How does the API determine validity? | Internal lookup, introspection, or local verification matching the format |

With a bearer token, the party holding the token can use it without proving possession of a separate cryptographic key. Therefore, the token must be protected in transit and storage. This is the bearer semantics in [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html).

Conclusions to avoid:

- Unreadable content does not mean a stolen token cannot be used.
- A JWT-shaped string does not mean its signature is valid.
- Choosing opaque does not automatically provide MFA, tenant isolation, or least privilege.
- Introspection is not restricted to random strings; how an API verifies a token is an architectural decision.

## 3. Access Flow via Introspection

Token introspection is a protocol for an API to ask the AS about a token's state and metadata. The endpoint must be protected; the API must be authorized to perform the query. According to [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html#section-2), the response contains a Boolean `active` field; fields such as `scope`, `client_id`, `sub`, `aud`, `iss`, and `exp` are optional in the base protocol.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization Server
    participant R as Invoice API
    C->>A: Complete an appropriate token issuance flow
    A-->>C: Opaque access token
    C->>R: API request with access token
    R->>A: Introspection with API authentication
    A-->>R: Status and permitted metadata
    R->>R: Check permissions and business conditions
    R-->>C: Data or denial result
```

The API request can use the header:

```http
GET /invoices/inv-203 HTTP/1.1
Host: api.example.org
Authorization: Bearer ot_demo_R7kQ2mV9xN4cL8sT6pA3
```

Hypothetical introspection response in the example:

```json
{
  "active": true,
  "client_id": "reporting-app",
  "sub": "user-42",
  "scope": "invoices:read",
  "aud": "https://api.example.org/invoices",
  "iss": "https://auth.example.org",
  "exp": 1893456000
}
```

The values above are illustrative data. `exp` is a timestamp in Unix seconds, not remaining time-to-live. An `active: false` response can be returned with HTTP 200; therefore HTTP success alone is not enough to conclude the token is usable.

The API must not take the introspection URL from a sender-supplied token. The endpoint and authentication credentials must come from a trusted connection configuration. In multi-AS systems, connection selection must be controlled, rather than spraying a token across arbitrary servers.

## 4. Active Does Not Mean Permitted to Do Everything

In the example, `active: true` is only one input to the access decision. The application still needs to check the specific request requirements. The following questions represent the proposed design for the invoice API:

1. Is the token intended for the invoice API under the contract with the AS?
2. Does the request require `invoices:read`, and does the token have that scope?
3. Is the subject allowed to view invoice `inv-203`?
4. Does the invoice belong to a tenant the subject is allowed to access?
5. Are there additional business conditions such as a locked account or a restricted profile?

For example, `user-42`'s token has invoice read permission, but `inv-203` belongs to another customer. The API must deny the request if no valid access relationship exists. Scope is permission within a defined range, not a substitute for per-object authorization checks.

[RFC 9700, Section 2.3](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.3) recommends restricting the privileges and target resources of access tokens; the resource server must reject tokens not intended for it. When introspection does not return `aud`, the architecture must still establish resource binding under the contract with the AS. Never assume missing audience means permission to call any API.

Pseudocode for the application layer:

```text
context = tokenVerifier.verify(request.accessToken)
require context.isActive
require context.isIntendedFor(INVOICE_API)
require context.hasScope("invoices:read")
require policy.canReadInvoice(context.principal, invoice)
return invoice
```

`tokenVerifier` here includes communicating with the trusted party, handling expiration, and checking the token contract. It is not a function that merely checks whether a string exists in cache.

## 5. Connection to Java Implementation

In Spring Security, Resource Server supports validating opaque bearer tokens via introspection: sending the token to a configured endpoint, checking `active`, and mapping scopes into authorities with the `SCOPE_` prefix. The documentation also describes using introspection for JWT-formatted tokens. See [Spring Security: Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html).

This helps separate two responsibilities:

- The token authentication mechanism produces a trusted principal and attributes/authorities according to configuration.
- Application policy decides which actions the principal may perform on which data.

For example, the `SCOPE_invoices:read` authority can serve as an endpoint-level condition. Checking invoice ownership and tenant boundaries still belongs to the application's access policy. Do not assume that enabling opaque token support automatically provides all desired business or audience checks.

## 6. Opaque Tokens vs. JWTs: Operational Differences

The following comparison assumes reference-style opaque tokens are introspected, whereas JWT access tokens are verified locally by the API:

| Aspect | Reference opaque token | Locally verified JWT |
|---|---|---|
| Where token context comes from | AS or trusted lookup component | Claims inside the verified token |
| Per-request dependency | Typically requires lookup or cache | Typically does not require per-request introspection |
| State changes | Can be reflected on the next lookup | Requires extra mechanisms if detection is needed before expiration |
| Information in the string sent to API | Usually does not directly expose metadata | Standard signed JWTs have readable payloads; signing is not encryption |
| Operational burden | Availability, latency, and load of the lookup service | Managing trust, keys, and token verification rules |

[RFC 9068](https://www.rfc-editor.org/rfc/rfc9068.html) standardizes a JWT access token profile with corresponding claims and verification rules. JWT does not mean automatically trusted or authorized simply because its payload can be decoded.

There is no universal conclusion that one format is always safer or faster in every system. If a system requires centralized state control and has stable lookup infrastructure, reference-style opaque tokens are a suitable option to evaluate. If an API needs to reduce online dependencies, a JWT model can be evaluated alongside an appropriate expiration and revocation strategy.

## 7. Caching Creates a Stale-Data Window

Introspecting every request increases load and latency. Caching reduces that cost but can keep a valid result after a token has been revoked. RFC 7662 requires weighing this trade-off and not caching beyond `exp` if the response includes that field. See [RFC 7662, Section 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4).

Suppose a design chooses a 30-second cache TTL:

| Time | Event |
|---|---|
| 10:00:00 | API introspects, receives active, and caches the result |
| 10:00:05 | AS marks the token as revoked |
| 10:00:10 | API uses stale cached result and may still accept the token |
| 10:00:30 | Cache expires; next check sees the token is no longer active |

Under this assumption, revocation at the AS does not mean every API rejects immediately. State synchronization across nodes or intermediaries can also alter the actual observation window.

An illustrative design formula when expiration time is known:

```text
cacheDeadline = min(now + configuredTTL, tokenExpiration)
```

The TTL value must derive from revocation goals and risk tolerance, not solely from a desire to reduce call volume. For privileged operations, a shorter TTL or no caching for that decision may be needed.

Cache keys should be bound to the token and verification context such as AS connection, calling API identity, and target resource. Do not use a result fetched for API A as default proof to grant access at API B.

## 8. Token Revocation Differs from Client-Side Token Deletion

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html) defines the token revocation endpoint. The impact on related tokens still depends on token type and AS policy; do not infer that revoking one token always clears every session and every token of the user.

For the illustrative system, distinguish:

| Action | What it directly changes |
|---|---|
| Deleting token from one device | The copy of the token on that device |
| Revoking access token at the AS | The state the AS uses to evaluate the token |
| Revoking refresh token or grant | Ability to continue obtaining tokens per corresponding policy |
| Closing application session | The session managed by the application |
| Locking account and revoking permissions | Identity and policy state; must propagate to enforcement points |

If someone else has already copied a bearer token, the client deleting its own copy does not revoke the copied token. An offboarding process therefore must specify clearly which states are updated, when APIs learn about them, and which sessions remain.

## 9. Token Store Design and Token Protection

For a self-implemented reference-style opaque token, one approach is generating a value with a cryptographic random number generator and mapping it to a server-side record. For instance, a design team might choose a 256-bit random input encoded with base64url; this is an example technical choice, not a universal rule for all opaque tokens.

Recommended design principles:

- Do not construct tokens from user IDs, sequence numbers, or predictable timestamps.
- Records must clearly indicate token type, resource, permissions, expiration, and status.
- If only lookup matching is needed, consider storing a digest or HMAC instead of the raw token; the database and any HMAC key must still be protected.
- Do not write raw tokens into logs, traces, error messages, or metric labels.
- Limit input count and size to prevent token lookups from becoming a resource-exhaustion vector.

Storing a digest in the store does not render a token stored on a client unusable if leaked. Similarly, HTTPS protects transit but does not fix an application actively placing tokens into error reports. RFC 6750 recommends using the Authorization header and describes the risks of tokens in URIs, where they easily end up in logs. See [RFC 6750, Sections 2 and 5](https://www.rfc-editor.org/rfc/rfc6750.html).

## 10. Handling Errors Without Granting Unintended Access

Here is a recommended operational policy for the invoice API:

| Situation | Handling approach |
|---|---|
| Introspection returns `active: false` | Reject the token; do not infer permissions from other parts of the string |
| Token is active but lacks scope | Deny the operation per authorization policy |
| Token is intended for another API | Reject the request at the invoice API |
| Timeout, TLS error, or malformed response | Do not treat as active; distinguish infrastructure incidents from invalid tokens in observability |
| API's introspection credential expired | Handle configuration error and credential rotation; do not bypass verification |
| Cache expired while AS has not recovered | Do not extend cache indefinitely to allow access |

Failing closed when verification is not possible means not opening access outside policy. It does not require the system to return the same HTTP status code for authentication errors and dependency failures. The API should return appropriate responses and telemetry helping operations distinguish the cause while avoiding token leakage.

Useful metrics include introspection latency, timeout rate, inactive rate, cache hit rate, and observed revocation delay. Do not put token values into labels to avoid leaks and unbounded label cardinality.

## 11. Self-Check

**Is a token that cannot be decoded into JSON necessarily invalid?**

No. With an opaque access token, the API must use the verification mechanism agreed with the AS. Decodability is not proof of validity.

**Can an active token with `invoices:read` read every invoice?**

No. In the example design, target resource, tenant, and permissions on the specific invoice must also be checked.

**The AS revoked a token, yet the API still accepts it for a few seconds. What can be checked?**

Check introspection caching, cache expiration time, and state synchronization. Compare the system's revocation target against measured behavior, not just the state on one AS node.

**Are an opaque access token and a refresh token the same type?**

No. Opaque describes how the format is viewed; access tokens and refresh tokens serve different purposes. A refresh token is used with the AS to obtain access tokens, not presented to business APIs instead of an access token, per [RFC 6749, Section 1.5](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.5).

The key point to keep when designing is: a token string is only a carrier of access rights. The verification mechanism, metadata contract, authorization policy, and revocation lifecycle are what decide whether an API lets the right subject perform the right action.
