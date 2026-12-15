# Why Access Tokens Do Not Have to Be JWTs

## 1. OAuth 2.0 Defines Access Rights, Not Access Token Format

When learning OAuth 2.0, many people assume an access token must have a JWT structure with a header, payload, and signature. In reality, **OAuth 2.0 does not require access tokens to be JWTs**.

Per RFC 6749, an access token is a string representing the access authorization issued to the client. The specification describes how the client obtains the token, how the token is used in resource requests, and certain token response metadata, but **it does not specify the internal format of the access token string**. A token can be:

- **Opaque/reference token:** a reference string that does not expose claims directly; the resource server must look up state or metadata from an authoritative source.
- **JWT access token:** a token structured with JWT claims, typically protected with a JWS signature so the resource server can verify it.

Both choices can be used in OAuth 2.0 as long as the authorization server and resource server agree on how to issue, transmit, validate, and enforce permissions.

Key point:

> OAuth 2.0 standardizes the authorization framework and how parties interact. Access token format is a choice of the authorization server and implementation ecosystem, not a mandatory requirement of RFC 6749.

This article falls within the general **Security - JSON Web Token (JWT)** scope, explaining why access tokens may not be JWTs and how to choose an appropriate format, independent of any programming language or framework.

## 2. What Is an Access Token in OAuth 2.0?

An access token is a credential presented by the client to a resource server to request access to protected resources. The token represents granted access within a particular scope, audience, client, subject, and lifetime depending on the protocol/profile.

A typical OAuth 2.0 token response might look like:

```json
{
  "access_token": "opaque-or-structured-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

This is an illustrative example. The fields mean:

- `access_token`: the issued credential value.
- `token_type`: how the token is used, such as `Bearer`.
- `expires_in`: lifetime in seconds, if returned.
- `scope`: the granted permission scope, when returned.

OAuth 2.0 does not require `access_token` to contain JSON or be decodable. The client receives this value and uses it according to the token type and protocol rules.

### 2.1. The Client Does Not Need to Know the Internal Structure of the Access Token

In OAuth 2.0, the client should treat the access token as a credential string and not depend on how the token is encoded or its internal structure. The client should not:

- Split the token by dots and read the payload itself to make authorization decisions.
- Rely on an unverified claim to display that permission has been granted.
- Assume every access token is a JWT.
- Assume a token can be used across all resource servers.
- Interpret proprietary structures of the authorization server unless specified by a protocol/profile.

Even if the client happens to see a JWT-like string, that does not change this principle. The resource server is the party responsible for verifying the access token according to the agreed mechanism.

### 2.2. Token Type and Token Format Are Different Concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Token type** | How does the client present the token? | Bearer, or a sender-constrained mechanism per profile |
| **Token format** | How is the token data represented? | Opaque/reference string, JWT |

Bearer describes how the credential is used: the possessor of the token can present it. JWT describes the data format. Therefore, an access token can be both a **JWT** and used as a **Bearer** token. An opaque access token can also be a bearer token.

## 3. What Is an Opaque/Reference Access Token?

An opaque token is a value that clients and resource servers do not interpret directly as a self-contained set of claims. The value is typically generated randomly with high entropy and serves as a **reference to a server-side token record or authorization entry**.

Example of a mock opaque token:

```text
v1_7Nf4pQm2xL9cR8tW3kB6sA0dH5jU
```

The string above only illustrates the appearance; it contains no directly readable user information or scope. The authorization server may store a corresponding record:

```text
token_reference: hash(token)
issuer: https://authorization.example.org
subject: account-42
client_id: shopping-app
audience: orders-api
scope: orders:read
expires_at: ...
active: true
```

The resource server uses the token to look up this information or call a status-checking service. In practice, the data store does not necessarily store the raw token; it may store a hash or other secure identifier to reduce impact if the store is compromised.

### 3.1. Opaque Token Validation Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: API request + opaque access token
    RS->>AS: Token introspection / status lookup
    AS->>AS: Check token record, expiry, audience, scope
    AS-->>RS: active + shareable metadata
    RS->>RS: Check resource-level permissions
    alt Token active and authorized
        RS-->>C: Return authorized data
    else Token inactive or unauthorized
        RS-->>C: Deny
    end
```

In OAuth 2.0, **Token Introspection** is standardized in RFC 7662. The resource server can send the token to a protected introspection endpoint to query its state and receive metadata according to policy. RFC 7662 does not require all opaque tokens to use a specific storage implementation; it standardizes the status-lookup interface.

### 3.2. Opaque Does Not Mean Unprotected by Cryptography

An opaque token must still:

- Be generated using a cryptographically secure random source with sufficient entropy.
- Be unpredictable and impossible to derive from user ID or timestamp.
- Be transmitted over HTTPS/TLS.
- Be constrained in audience, scope, and lifetime.
- Be protected in storage, kept out of logs in raw form, and governed by a revocation policy.

Opaque only means that the structure/claims are not interpreted directly from the token string by the client or resource server. It remains a sensitive credential; an attacker who obtains a bearer token can attempt to use it.

## 4. What Is a JWT Access Token?

A JWT access token is an access token represented in JSON Web Token format. The JWT carries claims such as issuer, subject, audience, timestamps, client, and scope according to the profile used.

Illustrative payload example:

```json
{
  "iss": "https://authorization.example.org",
  "sub": "account-42",
  "aud": "https://api.example.org/orders",
  "client_id": "shopping-app",
  "iat": 1893456000,
  "exp": 1893456900,
  "jti": "access-7f31",
  "scope": "orders:read"
}
```

This is only an illustrative Claims Set, not a signed JWT. When protected using JWS compact serialization, the token typically has three parts:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

The resource server can verify the signature using a trusted public key and check the issuer, audience, lifetime, and claims per the profile. As a result, multiple resource servers can verify tokens locally without querying the authorization server on every request.

### 4.1. JWT Profile for OAuth 2.0 Access Tokens

RFC 9068 defines a profile for JWT access tokens in OAuth 2.0. It is **one profile option**, not a requirement for every OAuth 2.0 deployment.

This profile specifies how to issue and verify JWT access tokens, including header, claims, signature, and resource server verification requirements. For example, the header may contain:

```json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "as-signing-key-01"
}
```

`typ: "at+jwt"` helps distinguish profile-compliant access tokens from other types of JWTs. A resource server must apply the full RFC 9068 rules when claiming support for this profile. Any arbitrary JWT with `sub`, `aud`, and `exp` cannot be treated as an RFC 9068-compliant JWT access token.

### 4.2. Validating JWT Access Tokens

The resource server typically needs to:

1. Confirm the token belongs to a supported access token type/profile.
2. Match `iss` against a trusted authorization server.
3. Select the verification key from a trusted key source; `kid` is only a hint for selecting a key within that set.
4. Accept only algorithms within the permitted policy.
5. Verify the JWS signature.
6. Verify that `aud` matches the receiving resource server itself.
7. Check `exp`, `nbf`, and mandatory claims per the profile.
8. Evaluate scope/permissions along with permissions on the specific resource.
9. Check revocation or sender constraints if required by the system.

A valid signature does not mean the token can be used at every API or for every operation. Audience and resource policies must still be verified.

## 5. Why Does OAuth 2.0 Not Mandate JWT Access Tokens?

### 5.1. OAuth 2.0 Separates Protocol from Internal Format

The goal of OAuth 2.0 is to standardize how clients obtain and use access permissions, not to force a single data structure for credentials. The authorization server and resource server can choose a token representation suited to their architecture, provided the parties have proper mechanisms to validate and enforce permissions.

This enables OAuth 2.0 to work across diverse systems:

- Systems managing tokens via centralized records.
- Distributed systems requiring local JWT verification.
- Systems with a central gateway/introspection service.
- Systems using multiple credential types or profiles.

If OAuth 2.0 mandated JWTs, systems needing centralized revocation, metadata hiding, or custom state models would be forced to carry a format that might not fit.

### 5.2. Not Every Resource Server Needs to Decode Claims Itself

A resource server may only need to know:

- Is the token still active?
- Which resource server is the token intended for?
- Which client or subject is represented?
- Which scope/permissions are granted?
- When does the token expire?

If the authorization server can answer these questions via introspection, the resource server does not need to read a JWT payload. Opaque tokens let the authorization server manage state data centrally and allow metadata updates without reissuing tokens in every case.

### 5.3. Centralized Revocation and Permission Changes

With a self-contained JWT, already-issued claims do not automatically update when:

- A user is locked out.
- A scope is revoked.
- A client is disabled.
- A session is terminated.
- A token is reported compromised.

If a resource server only verifies the signature and `exp`, a JWT may still be accepted until expiration. An opaque token backed by a state record lets the authorization server invalidate the token, and the resource server learns of it via introspection/lookup. Effective latency still depends on lookup frequency, caching, and synchronization.

Note: JWTs can also be revoked using denylists, introspection, or state checks; opaque tokens can also be cached and slow to reflect revocation. The difference lies in the **default representation and verification path**, not that JWTs cannot be revoked or that opaque tokens always revoke instantaneously.

### 5.4. Limiting Metadata Exposure to Clients

A JWS payload is usually readable after Base64url decoding. A signature does not hide claims. If an access token contains substantial information about the subject, client, or permissions, components holding the token can read that content.

Opaque tokens do not expose claims directly in the token string. The resource server must query an authoritative source to obtain metadata. This can reduce exposure of internal structure and attributes to clients or intermediaries.

Opaque tokens can still be stolen and used; opacity does not replace HTTPS/TLS, storage protection, or permission boundaries.

### 5.5. Simplifying Key Management at Resource Servers

JWS-based JWT access tokens require resource servers to maintain configurations for trusted issuers, algorithms, and verification keys. In environments with multiple issuers, multiple tenants, or multiple token types, key management and rotation can be complex.

With opaque tokens, the resource server can delegate status determination to the authorization server via introspection. The resource server still needs to authenticate the connection and protect credentials for accessing the introspection endpoint, but it does not necessarily have to distribute all issuer signing keys to every API.

This is a shift in responsibility: introspection requires an available central service with acceptable latency; JWT requires key management and validation policies at each verifier.

### 5.6. Size and Transmission Overhead

A JWT contains a header, claims, and a signature; tokens can become large when carrying many claims. Sending them in every request can increase:

- HTTP header size.
- Bandwidth and repeated transmission cost.
- Memory usage at the client, gateway, and resource server.
- Risk of hitting proxy or server header size limits.

Opaque tokens are typically shorter random strings without carrying all claims. However, actual size depends on token generation design, and not every opaque token is shorter than every JWT.

### 5.7. Avoiding Coupling Clients to Token Structure

If a client starts parsing a JWT to extract a user ID or scope, it becomes coupled to specific structures and claims. When the authorization server changes formats, adds encryption, or switches to opaque tokens, the client may break.

OAuth 2.0 encourages clients to treat the access token as a credential whose contents they do not interpret. How the resource server verifies the token should be decoupled from the client. This lets the authorization server change the access token format without forcing client logic changes, as long as the protocol and token usage remain intact.

## 6. Comparing JWT Access Tokens and Opaque Access Tokens

| Criterion | JWT Access Token | Opaque/Reference Access Token |
| --- | --- | --- |
| Format | JSON claims per JWT, typically JWS | Reference string |
| Does the client need to parse? | No; should be treated as a credential string | No |
| How the resource server verifies | Can be local via signature/claims | Typically lookup or introspection |
| Dependency on AS per request | Can be low if no extra state is needed | Typically higher if introspected every time |
| Revocation | Requires denylist, introspection, state checks, or short TTL | Record can be invalidated; caching can delay effect |
| Freshness of claims | Claims can be stale until expiration/extra checks | Can retrieve current metadata via lookup |
| Key management | Requires distributing and rotating verification keys | Verification can be centralized at the authorization server |
| Privacy | JWS payload is typically readable | String does not expose claims directly |
| Size | Can be large due to claims and signature | Usually shorter, depending on generation method |
| Scalability | Local verification can reduce central load | Centralized introspection requires scaling and caching |
| Operations | Managing keys, issuers, algorithms, TTLs, and revocation | Managing token store, introspection, cache, and availability |

Neither option wins on every criterion. The decision depends on revocation requirements, permission freshness, number of resource servers, key management capability, latency, and operational capacity.

## 7. Token Introspection: How Resource Servers Check Opaque Tokens

RFC 7662 standardizes the introspection protocol. The resource server sends the token to the authorization server's introspection endpoint over a protected channel. The authorization server determines whether the token is active and returns shareable metadata.

Illustrative request example:

```http
POST /introspect HTTP/1.1
Host: authorization.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=<opaque-access-token>&token_type_hint=access_token
```

Illustrative response example:

```json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "shopping-app",
  "sub": "account-42",
  "aud": ["orders-api"],
  "iss": "https://authorization.example.org",
  "exp": 1893456900
}
```

Fields in the response depend on the token and the authorization server's policy. `active: true` indicates that the token is considered active under the authorization server's rules at the time of introspection; the resource server must still check audience, scope, and resource permissions as required.

### 7.1. Can Introspection Be Used with JWTs?

Yes. Introspection is not exclusive to opaque tokens. An authorization server can support introspection for JWTs as well to provide centralized status, such as when early revocation or up-to-date metadata is required.

However, if the resource server already verifies JWTs locally and does not need central state, calling introspection on every request may forfeit part of the lookup-reduction benefit of JWTs. Architectures can choose full introspection, selective introspection, or denylists/caching depending on requirements.

### 7.2. Caching Introspection Responses

Resource servers may cache introspection results to reduce calls to the authorization server. However, caching changes state freshness:

- Long cache TTLs reduce latency and central load.
- Short cache TTLs reflect revocation faster.
- Cache expiration requires handling when the authorization server is unavailable.

If near-instant revocation is required, caching must be designed accordingly or paired with push/event mechanisms to update state. One cannot both cache state for a long time and expect all revocations to take effect immediately.

## 8. Why Does RFC 9068 Exist If JWT Is Not Mandatory?

RFC 9068 defines the **JWT Profile for OAuth 2.0 Access Tokens** to establish a unified profile for systems that want to use JWTs as access tokens.

This profile solves an interoperability problem: if every authorization server chose its own claims, headers, and validation rules, resource servers would have to support many different interpretations. RFC 9068 specifies concrete requirements so resource servers know how to recognize and validate JWT access tokens.

Common elements include:

- The `typ` header has the value `at+jwt` per the profile.
- The token contains mandatory claims such as `iss`, `exp`, `aud`, `sub` or `client_id` per profile conditions, `iat`, and `jti`.
- The resource server verifies signature, issuer, audience, lifetime, and claims per the profile.
- The token is used as an access credential, not an ID token.

RFC 9068 is **a standardized option for JWT access tokens**, and it does not change RFC 6749's principle that access tokens have no mandatory format. A system can still use opaque access tokens or another profile agreed upon by the parties.

## 9. When to Choose JWT Access Tokens?

JWT access tokens can be appropriate when:

1. Multiple resource servers need to verify claims independently.
2. The system wants to reduce calls to the authorization server on the normal request path.
3. A trust relationship among issuer, keys, and resource servers can be established.
4. Claims are relatively stable during the token's lifetime.
5. The system accepts or already has a solution for pre-expiration revocation.
6. There is a need to exchange claims under a standard profile like RFC 9068.

Example: a platform has multiple APIs across multiple deployment regions. Each API verifies JWTs using trusted public keys and checks its own audience and scopes. Sensitive operations can still check current account status or permissions.

## 10. When to Choose Opaque Access Tokens?

Opaque tokens can be appropriate when:

1. The authorization server needs centralized control over token state.
2. Revocation or permission changes must be reflected quickly.
3. Resource servers do not need to read claims directly from the token.
4. The organization wants to limit metadata visible in tokens held by clients.
5. Managing verification keys across many resource servers causes complexity.
6. The system already has reliable introspection or token store infrastructure.

Example: an internal admin application must block access immediately when an account is disabled. The resource server calls introspection to confirm the token is still active, then enforces scope and resource-level permissions. Caching must be short enough or paired with an update mechanism to meet revocation requirements.

Opaque tokens do not automatically guarantee instant revocation: if a resource server caches `active: true` for a long period, it can still accept a revoked token during that cache window.

## 11. Hybrid Architecture: JWT and Centralized State Coexisting

You do not have to pick one model exclusively. You can combine:

- Short-lived JWT access tokens for local verification in most requests.
- Introspection or denylists for tokens/operations with high revocation requirements.
- Centrally managed stateful refresh tokens.
- Current account status or permission checks for sensitive operations.
- Key rotation and trusted metadata update mechanisms.

```mermaid
flowchart TD
    AS["Authorization Server"] -->|"JWT access token"| C["Client"]
    C -->|"Request + JWT"| RS["Resource Server"]
    K["Trusted public keys"] --> RS
    RS --> V["Verify signature and claims"]
    V --> Q{"Need current state check?"}
    Q -->|"No"| P["Enforce local policy"]
    Q -->|"Yes"| I["Introspection / revocation status"]
    I --> P
    P --> R["Allow or deny"]
```

A hybrid model must clearly define when introspection is required, how long to cache, how to handle authorization server unavailability, and how revocation events are distributed. If every request performs introspection, JWT may not yield significant lookup-reduction benefits.

## 12. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| OAuth 2.0 requires access tokens to be JWTs | RFC 6749 does not mandate an internal format for access tokens |
| Every access token has three dot-separated parts | Opaque tokens can be reference strings; compact JWS JWTs typically have three parts |
| Clients should parse JWT access tokens to extract permissions | Clients should treat access tokens as credentials; resource servers verify and enforce permissions |
| Opaque tokens are safer simply because they are unreadable | Tokens can still be stolen and used; they must be protected as credentials |
| JWTs cannot be revoked | Denylists, introspection, extra state, or short TTLs can be used |
| Opaque tokens always revoke instantaneously | Caching and synchronization can delay revocation visibility |
| Introspection is only for opaque tokens | Introspection can also be used for JWTs if supported by the authorization server |
| JWTs are always faster | Cryptographic verification cost, token size, key management, and extra lookups must be considered |
| RFC 9068 mandates that every OAuth access token be a JWT | RFC 9068 is an optional profile for JWT access tokens |
| Bearer and JWT are the same concept | Bearer is a token usage method; JWT is a token format |

## 13. Checklist for Choosing an Access Token Format

Before deciding between JWT and opaque tokens, answer:

1. **Verification needs:** do resource servers need to verify claims themselves or just query token status?
2. **Revocation:** how quickly must a token be blocked before expiration? Is a TTL/cache window acceptable?
3. **Permission freshness:** do permissions change frequently or require immediate effect?
4. **Keys:** can the organization securely distribute, cache, rotate, and revoke keys?
5. **Privacy:** does the payload contain claims that clients or intermediaries should not read?
6. **Performance:** what are the costs of introspection, cryptographic verification, and token transmission under real load?
7. **Availability:** if the authorization server/introspection is unavailable, how should resource servers behave?
8. **Interoperability:** have all parties agreed on the token profile, audience, claims, and verification rules?
9. **Clients:** are clients depending on the internal structure of the access token?
10. **Operations:** are monitoring, token/key compromise response, and revocation procedures clearly defined?

## 14. Conclusion

Access tokens do not have to be JWTs because OAuth 2.0 standardizes **credential roles and usage**, rather than mandating a single internal format. An authorization server can issue opaque/reference tokens for resource servers to look up state centrally, or JWT access tokens for resource servers to verify claims locally under an agreed profile.

JWTs offer advantages when distributed verification and verifiable claims are needed; opaque tokens offer advantages when centralized state and metadata control are desired. Both require protecting credentials, constraining permissions, audience, and lifetime, and having a plan for revocation and incident response.

**RFC 9068 standardizes one way to use JWTs as access tokens, but it does not make JWT mandatory in OAuth 2.0.** The right choice depends on revocation needs, permission freshness, key management capability, availability, and operational overhead.

## Standards and Further Reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): defines access tokens and the authorization framework; does not mandate token format.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): usage of bearer access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): inspecting token status via the authorization server.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): optional JWT access token profile.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT security best practices.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current best practices for OAuth 2.0 security.
