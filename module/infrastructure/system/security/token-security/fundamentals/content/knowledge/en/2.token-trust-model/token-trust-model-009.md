# Trust Chains and Metadata Provenance

An API receives a JWT with a valid signature. It must answer three more questions: **who authorized that organization to issue tokens?**, **where did the verification key come from?**, and **was the token issued for use at this API?** Looking only at the signature or reading claims without establishing a trusted source can lead the system to accept attacker-self-signed tokens.

This lesson belongs to the **Trust Model** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. In OAuth 2.0/OpenID Connect (OIDC) token security, a *trust chain* is the chain of evidence that lets a client and resource server identify the issuing authority, verify metadata/keys, and ultimately decide whether to accept a token for an operation. This lesson focuses on establishing, maintaining, and verifying that trust chain; topics on JWTs, opaque tokens, lifecycle, scopes, audience, storage, and replay protection are referenced at the relevant steps.

## 1. What Is a Trust Chain?

A **trust chain** is the link connecting an explicitly trusted **trust anchor** to the evidence used to make a security decision. For tokens, a common chain takes this form:

```mermaid
flowchart TD
    A[Application or API configuration policy] --> B[Allowed issuer: https://id.example.test]
    B --> C[Metadata discovery over HTTPS]
    C --> D[issuer matches config and jwks_uri is accepted]
    D --> E[JWKS contains issuer's public keys]
    E --> F[Verify JWT signature with allowed algorithms]
    F --> G[Check iss, aud, exp, token type, and scope]
    G --> H[Check permissions on specific resource]
    H --> I[Allow or deny request]
```

Each link has a distinct responsibility:

- **Trust anchor:** the system's intentional trust configuration, such as the allowed issuer list, client ID, API audience, accepted algorithms, and endpoint policy. This is the starting point; **never take the trust anchor from a token sent by the caller**.
- **Metadata source:** a document published by the authorization server/OpenID Provider describing the issuer and supported endpoints, algorithms, or capabilities.
- **Key source:** JWKS (JSON Web Key Set) bound to the verified issuer, used to look up public keys for signature verification.
- **Cryptographic proof:** a valid signature proves the token was signed by the corresponding key, provided that key genuinely belongs to the trusted source.
- **Business conditions:** `aud`, `scope`, lifetime, subject, and resource permissions answer whether the token **may be used for the current action**.

In practice, there may be no JWKS step: **opaque** access tokens are typically validated via **introspection** provided by a trusted authorization server. The reasoning about trust provenance remains the same.

> **Distinguish two trust layers:** HTTPS/TLS authenticates the connection to a domain and protects data in transit. The fact that an endpoint has a valid TLS certificate **does not mean** the application has agreed to trust that endpoint's issuer. Token trust anchors must be established separately through configuration and policy.

## 2. Where Does Metadata Come From?

In OAuth 2.0/OIDC systems, the term *metadata* can refer to several different data sources. Not all metadata carries the same authority:

| Source | Controlled By | Example Data | Trust Role and Limits |
|---|---|---|---|
| **Client/API trust configuration** | Deployment team or trusted governance system | Allowed issuers, client ID, expected audience, allowed algorithms | **Trust anchor** for verification; never inferred from an unverified JWT. |
| **Authorization Server Metadata / OIDC Discovery** | Authorization Server (AS) / OpenID Provider (OP) | `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri` | Used only for the selected and verified issuer; HTTPS protects retrieval. |
| **JWKS** | AS/OP or issuer's key infrastructure | Public keys, `kid`, `kty`, `use`, `alg` | Supplies signature verification material; **does not** independently decide which tokens have API access. |
| **Claims inside JWT** | Token creator and signer (if signature is properly verified) | `iss`, `sub`, `aud`, `exp`, `scope` | Signed assertions; must be checked against the recipient's policy. |
| **Introspection response** | Trusted AS responding over a protected connection | `active`, `scope`, `client_id`, `sub`, `aud`, `exp` | Token status info used per API–AS contract; not a JWT for the API to decode locally. |
| **Protected Resource Metadata** (if deployed) | Resource Server (API) | Resource identifier, associated ASes, supported scopes | Helps clients discover how to request tokens; verify origin and do not replace client trust policy. |

Never confuse **published capability information** with **granted permissions**. For instance, `scopes_supported` in metadata only says which scopes the AS can support. It **does not prove** that a particular token was granted that scope, let alone grant access to every order.

## 3. Establishing the Trust Anchor Before Discovery

Suppose an application uses issuer `https://id.example.test` and has an orders API `orders-api`. The values below are illustrative only, not a configuration for a specific product:

```yaml
trusted_issuer: https://id.example.test
oidc_discovery_url: https://id.example.test/.well-known/openid-configuration
expected_access_token_audience: orders-api
accepted_access_token_signing_algorithms:
  - RS256
required_scope_for_read: orders.read
```

**Issuer** is the identifier of the token-issuing authority, not merely an arbitrary URL for downloading keys. In flows with multiple identity providers, the system must determine which issuer is allowed for the current request/session; seeing an arbitrary `iss` in a token must never automatically add that issuer to the trusted list.

Typically, clients/APIs can use discovery to fetch endpoints and keys automatically once the trusted issuer is known. Discovery is convenient because it avoids hardcoding individual signing keys, yet **automatic discovery must never turn into automatically trusting any issuer**.

If the AS is deployed under a sub-path, `.well-known` URL path construction rules depend on the applicable specification; **OIDC Discovery** and **OAuth 2.0 Authorization Server Metadata** (RFC 8414) construct URLs differently in some cases. Use a standard library discovery mechanism and match `issuer` exactly rather than concatenating strings ad hoc.

## 4. Discovery Metadata: Knowing Which Endpoints Belong to the Issuer

In OIDC, a client can read the OP's configuration document from `.well-known/openid-configuration` on the trusted issuer. Example:

```http
GET /.well-known/openid-configuration HTTP/1.1
Host: id.example.test
Accept: application/json
```

Illustrative response (listing only fields relevant to this lesson):

```json
{
  "issuer": "https://id.example.test",
  "authorization_endpoint": "https://id.example.test/oauth2/authorize",
  "token_endpoint": "https://id.example.test/oauth2/token",
  "jwks_uri": "https://id.example.test/oauth2/jwks",
  "introspection_endpoint": "https://id.example.test/oauth2/introspect",
  "revocation_endpoint": "https://id.example.test/oauth2/revoke",
  "response_types_supported": ["code"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

Endpoints such as introspection and revocation may **be absent** from a given system's metadata. `id_token_signing_alg_values_supported` describes signing algorithms for **ID tokens**, and does not automatically define the algorithms an API must accept for **access tokens**.

Discovery metadata ingestion workflow:

1. Start from an **already-configured allowed issuer**, and construct or use the discovery URL per the applicable specification.
2. Fetch over **HTTPS**, validate the certificate and hostname, and enforce appropriate timeouts, response size limits, and redirect policies.
3. Verify that the `issuer` field in the response **matches** the expected issuer **exactly**. Never automatically fix trailing `/`, letter casing, or swap hostnames to turn a mismatch into a match.
4. Validate data types, endpoint URLs, protocols, and allow policies for downstream URLs to be called next. Metadata may point JWKS to a different hostname; accept it only if security and operational policies permit.
5. Record metadata for the verified issuer, manage cache/refresh, and monitor anomalous changes. If metadata is invalid or unverifiable, never silently fall back to another issuer.

**Metadata provenance matters:** standard metadata is normally trusted via the HTTPS channel to the chosen issuer and the checks above; never assume discovery documents are always signed like JWTs. Even with secure transport, metadata altered on a trusted server can still affect endpoints and keys across the entire system.

OAuth 2.0 also defines **Authorization Server Metadata** at `.well-known/oauth-authorization-server` (RFC 8414). OIDC Discovery and RFC 8414 share many fields, but you must not assume both mechanisms share the same path or are fully equivalent in every deployment.

## 5. JWKS: Signing Key Source and Trust Boundaries

Once `jwks_uri` is known from verified configuration/metadata, the API can download the issuer's public key set:

```http
GET /oauth2/jwks HTTP/1.1
Host: id.example.test
Accept: application/json
```

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-2026-11",
      "use": "sig",
      "alg": "RS256",
      "n": "BASE64URL_PUBLIC_RSA_MODULUS_EXAMPLE",
      "e": "AQAB"
    }
  ]
}
```

`n` above is a placeholder and **not a real RSA modulus**. A JWKS contains only the **public key** material needed; private keys for signing JWTs must be protected by the AS and never published. Common fields:

- `kty`: key type, such as RSA or EC.
- `kid`: identifier used to select a key within a key set; **not proof that a key is trustworthy**.
- `use` or `key_ops` (if present): intended key usage, such as signature verification.
- `alg` (if present): algorithm hint associated with the key; still subject to the verifier's allowed algorithm list.

Example JWT header:

```json
{
  "alg": "RS256",
  "kid": "signing-2026-11",
  "typ": "at+jwt"
}
```

Here `typ: at+jwt` illustrates the **RFC 9068** JWT access token profile. Not every system uses JWTs or this header for access tokens. The verifier must select keys from the **JWKS bound to the trusted issuer**, verify key type/algorithm compatibility, and verify the signature.

Never do the following:

- Read `iss` from an unverified JWT and arbitrarily fetch JWKS for any issuer without an allowlist.
- Treat `kid` as a URL, file path, or code to look up keys across arbitrary public sources.
- Automatically fetch `jku` / `x5u` URLs declared in a JWT header without a strict allow policy. This can open doors to **SSRF**, key substitution, or unintended trust expansion.
- Trust `alg` in the header as a mandatory command dictating which algorithm to use. In particular, reject `none`, non-policy algorithm switches, and improper mixing of symmetric/asymmetric keys.

**A valid signature only proves the token matches the selected verification key**. If that key came from a spoofed source, a valid signature under the spoofed key does not prove a trusted issuer.

## 6. From Signature to Access Token Acceptance Decision

Suppose an access token for the orders API has this illustrative payload:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "iat": 1795410000,
  "exp": 1795410900
}
```

Timestamps illustrate a 15-minute token lifetime. JWT payloads are readable upon Base64URL decoding; **reading claims is not signature verification**.

At `GET /orders/{id}`, the resource server must walk through these conditions:

| Step | Question | If Invalid |
|---|---|---|
| 1. Trust scope | Does `iss` belong to the allowed issuer list for this API? | Reject; do not fetch keys from an unknown issuer. |
| 2. Cryptographic verification | Are the signature, algorithm, and key from the trusted source valid? | Reject token. |
| 3. Token type | Is this an **access token** matching the profile accepted by the API, rather than an ID token or another JWT purpose? | Reject wrong-type token. |
| 4. Timestamps | Are `exp`, `nbf` (if present), and time constraints valid? | Reject expired/not-yet-valid token. |
| 5. Recipient | Does `aud` include this API's exact audience (`orders-api`)? | Reject token meant for another client/API. |
| 6. Granted permissions | Does it carry the required scope/authority, e.g., `orders.read`, per API policy? | Reject operation lacking permissions. |
| 7. Business permissions | Is the subject allowed to view **this specific order**? | Reject even if scope is valid. |

The crux is that **each step uses data from the right source**. A validly signed JWT may carry `scope: orders.read`, yet `GET /orders/{id}` policy and order ownership are enforced by the API. Adding claims to a token does not let the issuer unilaterally dictate business policies the API has not agreed to.

### Distinguishing Access Tokens from ID Tokens

An OIDC ID token targets the **client**; typically its `aud` contains the **client ID**, such as `orders-web`. An access token targets the **resource server**, such as `aud = orders-api`. Both may be signed by the same issuer, yet the API must not accept an ID token for resource access merely because the signature is valid. The OIDC client must validate the ID token per OIDC (including `iss`, `aud`, signature, `exp`, `iat`, and `nonce`/`auth_time` when applicable). The resource server must validate the access token per the matching protocol/profile and API policy.

## 7. Where Do Opaque Tokens, Introspection, and Refresh Tokens Fit in the Chain?

### Opaque Access Tokens

Opaque tokens do not provide claims for the recipient to decode locally. The API typically sends the token to the **trusted AS's introspection endpoint** over a secure channel using API authentication per deployment contract. Illustrative response:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410900
}
```

The trust chain here is: **trusted issuer/AS config → verified introspection endpoint → TLS-protected and properly authenticated response → `active`, audience, scope, expiration → business authorization**. You cannot conclude an opaque token is valid merely because the API got HTTP 200; inspect the introspection result and access policies. Fields beyond `active` vary across providers, so the API must specify which metadata is mandatory.

### Refresh Tokens

Refresh tokens are **sent by the client to the AS token endpoint**, never to a resource server. The AS checks whether the token belongs to the appropriate client/grant, is valid, is unrevoked, and can issue a new access token. When rotation is enabled, re-presenting an already-used refresh token can signal theft/replay. A resource server's trust chain **does not convert a refresh token into an access token**; the API must reject wrong-purpose tokens.

### Protected Resource Metadata (System-Dependent)

An API can publish **OAuth 2.0 Protected Resource Metadata** per RFC 9728 so clients learn the resource identifier and announced authorization servers, for example:

```json
{
  "resource": "https://api.example.test",
  "authorization_servers": ["https://id.example.test"],
  "scopes_supported": ["orders.read"]
}
```

Clients must verify that the metadata genuinely came from the resource they intend to contact and continue enforcing their own AS-selection policy. The `authorization_servers` list here **does not grant trust** to an AS the client has not already decided to trust. The resource identifier in metadata also does not remove the API's requirement to check `aud` on access tokens.

## 8. Attacks When a Link in the Chain Breaks

| Scenario | Trust Chain Mistake | Mitigation |
|---|---|---|
| **Self-proclaimed issuer:** token signed by `https://attacker.example.test` with `aud` and `scope` mimicking a real token. | API auto-discovers and trusts any `iss` supplied by the token. | Accept only allowlisted issuers; fetch verification keys only from properly bound issuers. |
| **Header key substitution:** JWT declares `jku` pointing to an attacker's server. | Verifier trusts a sender-chosen URL. | Use only configured JWKS sources or metadata from verified issuers; control redirects and target destinations. |
| **Same issuer, wrong audience:** access token for `payments-api` is sent to `orders-api`. | API treats a valid signature as sufficient. | Exact-match this API's audience; never rely on role/scope names to skip `aud`. |
| **Wrong token type:** ID token used as a Bearer access token. | Failure to separate authentication tokens from resource-access tokens. | Check token type/profile, audience, and context-appropriate claims. |
| **Algorithm manipulation:** header asks for `none` or an unapproved algorithm. | Verifier trusts the token's `alg` without policy. | Enforce an API-configured algorithm allowlist and verify matching key types. |
| **Altered metadata:** `jwks_uri` changes to an unexpected hostname. | Blindly trusting any URL in metadata without source/destination checks. | Bind metadata to issuer, restrict allowed endpoints, monitor changes, investigate anomalies. |
| **Mix-up across multiple ASes:** AS A's response is paired with a session started at AS B. | Failure to bind responses to the initial issuer and authorization request. | Bind session to chosen AS, enforce `state`/PKCE, check authorization response `iss` per RFC 9207 when supported, and verify at token endpoint. |

Note: these controls cannot fix **compromise of an actually trusted issuer**. That requires key governance, monitoring, incident response, and the ability to remove affected issuers/keys from trust configurations.

## 9. Metadata and Key Lifecycle: Trust Must Be Maintained

Signing keys and metadata are not immutable. During normal **key rotation**, an AS may include both old and new keys in JWKS so unexpired JWTs remain verifiable:

```mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant JWKS as Published JWKS
    participant API as Resource Server
    AS->>JWKS: Publishes new public key K2 alongside K1
    API->>JWKS: Fetches/updates trusted key set
    JWKS-->>API: K1, K2
    AS->>AS: Begins signing new JWTs with K2
    API->>API: Verifies K1/K2 tokens during transition window
    AS->>JWKS: Removes K1 after support window ends
    API->>JWKS: Refreshes JWKS cache per policy
```

Design bounded caching, rate limits, refresh capability upon encountering an unseen `kid`, and error handling. **Never** skip signature verification merely because JWKS is temporarily unreachable. During outages, whether to rely on still-valid cached keys or reject requests depends on availability and risk policy; never fall back to keys of unknown provenance.

**Private key compromise** differs from routine rotation: it requires rapid action to block forged tokens. Removing a public key from the trusted set may reject valid unexpired tokens; that impact must be accepted/coordinated during incident response. With **opaque tokens** or JWTs using introspection/denylists, the AS and API can coordinate faster revocation, while accounting for cache mechanisms and sync intervals.

To trace trust decisions, systems should log the **selected issuer, audience, verification result, error codes, configuration version, `kid`, and metadata/JWKS source** at an appropriate level; avoid logging raw access tokens, refresh tokens, ID tokens, or unnecessary personal data.

## 10. Example Failure Analysis of a Request

An order management app allows issuer `https://id.example.test`. The API configures `aud = orders-api` and required scope `orders.read`.

**Case 1:** JWT has `iss = https://id.example.test`, `aud = orders-api`, `scope = orders.read`, unexpired `exp`. Signature matches `kid = signing-2026-11` in the verified JWKS. The API proceeds to check the user's permission on the order and allows access only if business permissions also pass.

**Case 2:** JWT has the same `aud` and `scope`, but `iss = https://attacker.example.test` with a valid signature under the attacker's JWKS. The API **rejects at the issuer check** without downloading JWKS from that `iss`. Matching `aud` and `scope` do not create trust.

**Case 3:** JWT signed by the trusted issuer, unexpired, yet `aud = payments-api`. The API **rejects at the audience check**, even though the signature verifies cleanly.

**Case 4:** Opaque token sent to the API; introspection from the trusted AS returns `active: false`. The API **rejects** even if the token resembles previously valid tokens.

This is also how production incidents are diagnosed: identify **which link failed** (issuer source, metadata, key, signature, token type, audience, scope, or business permission), rather than "fixing" it by disabling a critical check.

## 11. Design Checklist and Self-Check Questions

A token security implementation should clearly answer:

1. **Who decides trusted issuers?** Where is that list managed and updated? Is auto-accepting unknown issuers forbidden?
2. **How is metadata retrieved?** Are discovery URLs constructed per OIDC/RFC 8414, and does `issuer` in the document match configuration exactly?
3. **Where do public keys come from?** Is JWKS bound to a trusted issuer? Does the verifier ignore unauthorized header URLs and enforce a safe algorithm allowlist?
4. **Where is the token used?** Does the API verify token type, `aud`, lifetime, scope, and object permissions? Does the client validate ID tokens per OIDC?
5. **What if metadata/keys change or become unreachable?** Are caching, rotation, change monitoring, and key-compromise response defined?
6. **How are opaque tokens verified?** Is introspection sent to a trusted AS and checked for `active` plus required authorization metadata?

**Exercise:** A dev team proposes: "The API will read `iss` from the JWT, fetch `/.well-known/openid-configuration` from that issuer, get the JWKS, and if the signature is valid, allow access." Identify what breaks the trust anchor and list the missing checks. Your answer should mention the **trusted issuer allowlist**, metadata/JWKS verification, **token type**, `aud`, `exp`, scopes, and business authorization checks.

## 12. Key Conclusions to Remember

- **A trust chain begins with an intentional trust decision**, normally issuer configuration and recipient policy; it never begins with the `iss` value in a caller-sent token.
- **Discovery metadata** locates endpoints; **JWKS** supplies public keys; **signatures** prove data was signed by that key; **audience/scope/business permissions** decide whether a specific action is allowed.
- HTTPS protects metadata retrieval, yet **does not auto-approve arbitrary issuers**. `kid`, `alg`, `jku`, and `x5u` in a token must never alter system trust boundaries.
- **JWT access tokens, ID tokens, opaque access tokens, and refresh tokens** follow distinct verification paths and cannot substitute for one another.
- Trust chains have a lifecycle: metadata, signing keys, caching, rotation, revocation, and monitoring must be governed together.

### Reference Standards

- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): authorization server metadata discovery.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html) and [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): discovery, issuer, ID tokens, and validation requirements.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWKS and public key data structures.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725) and [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): algorithm constraints, token purpose separation, and JWT access token verification.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque/access token status via AS.
- [RFC 9728 — OAuth 2.0 Protected Resource Metadata](https://www.rfc-editor.org/rfc/rfc9728) and [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): resource metadata and binding responses to issuers.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): threats and mitigations in OAuth 2.0.
