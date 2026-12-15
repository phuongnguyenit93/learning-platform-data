# Validation Failures and Secure Responses

## Learning objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, the Resource Server must verify access tokens before permitting API access. Not only is **accepting valid tokens** important: **how invalid tokens are rejected and how errors are returned externally** are also part of the security model. Uncontrolled error responses can expose keys, claims, existence of sensitive data, or cause clients to mishandle errors.

After this lesson, you will be able to:

- Distinguish **authentication/token validation** errors, **authorization** errors, and **verification infrastructure** errors rather than returning one generic response for every case.
- Choose appropriate HTTP status codes and `WWW-Authenticate` headers for OAuth 2.0 Bearer tokens per RFC 6750, especially `401`, `403`, and `insufficient_scope`.
- Design responses informative enough for clients to handle cleanly without leaking raw tokens, signatures, keys, personal claims, or sensitive internal rules.
- Safely handle JWTs with invalid signatures, issuers, audiences, expirations, or token types; revoked opaque tokens; and unavailable introspection.
- Apply the **fail closed** principle, prevent token substitution, avoid *account/resource enumeration*, and reduce exploitation risks via logs/telemetry.
- Build test scenarios, monitoring, and error handling covering JWTs, opaque tokens, refresh tokens, and OAuth 2.0/OIDC.

## 1. Why are validation failures part of security?

A **token validation failure** occurs when the receiving party cannot establish sufficient proof to accept a token under the **protocol and policy contract**. Examples: missing token, unverifiable signature, wrong issuer or audience, expired, revoked, or sent for the wrong purpose.

However, a request can also be denied **after token validation succeeds**. A token has the right issuer and audience and is unexpired, yet the user has no permission to delete an invoice belonging to another tenant. That is typically an **authorization failure**, not a token-verification error.

Another category is **verification infrastructure failure**: the Resource Server cannot call the introspection endpoint due to a timeout, or cannot fetch the required key set. In that state, the system **has not proven the token invalid**, yet **has also not proven the token valid**. The security decision remains refusing to serve protected resources; the error response may differ from `invalid_token`.

| Category | Example | API decision | Typical suitable response |
| --- | --- | --- | --- |
| **Missing authentication info** | Client sends no bearer token to an endpoint requiring auth. | Deny access. | `401 Unauthorized`, with Bearer challenge; normally omit detailed error code. |
| **Invalid token** | Bad signature, expired, wrong issuer/audience, revoked. | Deny access. | `401 Unauthorized` with `invalid_token` when appropriate. |
| **Malformed auth request** | Presents multiple bearer transmission methods in one request or invalid syntax. | Reject before business processing. | `400 Bad Request`/`invalid_request` per RFC 6750 and API contract; never reflect raw input. |
| **Insufficient scope/permission** | Valid token lacks `orders:write` for update action. | Deny operation. | `403 Forbidden`, optionally `insufficient_scope`. |
| **Unauthorized for object** | User has `orders:read` but order belongs to another tenant. | Return no unauthorized data. | `403` or `404` depending on object-existence hiding policy. |
| **Unverifiable due to system failure** | AS introspection times out; trusted keys fail to load. | **Fail closed**: never treat token as valid. | Optionally `503 Service Unavailable`, neutral body; never claim token is revoked when unknown. |

**Rule:** HTTP status codes are not a one-to-one map for every OAuth scenario. Choose codes based on failure class, Bearer vs. DPoP scheme, protocol rules, and API contract; never expose internal details just to make debugging "easier."

## 2. Distinguishing three questions in a single request

Suppose a client sends:

```http
GET /orders/order-101 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <access-token>
```

The Orders API must answer layer by layer:

1. **Is the credential authenticated?** Is the token well-formed, issued by a trusted issuer, valid signature/status, unexpired, and matching the access-token profile?
2. **Is the token for the right API and action?** Does `aud` target `api://orders` and does `scope` include `orders:read` per contract?
3. **Does the subject have permission on the specific order?** Which tenant owns `order-101`, what are its owner/ACL/state, and is the user or service principal authorized?

```mermaid
flowchart TD
    A["Request arrives at Resource Server"] --> B{"Bearer credential<br/>present and well-formed?"}
    B -- No --> R1["401 or 400<br/>per error and protocol"]
    B -- Yes --> C{"Verify token:<br/>issuer, signature/status,<br/>expiry, token kind"}
    C -- Invalid --> R2["401 invalid_token"]
    C -- Unverifiable due to infra --> R3["Fail closed<br/>503 or suitable operational error"]
    C -- Valid --> D{"Audience matches<br/>Resource Server?"}
    D -- No --> R2
    D -- Yes --> E{"Required scope/action<br/>permission granted?"}
    E -- No --> R4["403 insufficient_scope"]
    E -- Yes --> F{"Object, tenant, policy<br/>permit operation?"}
    F -- No --> R5["403 or 404<br/>without leaking data"]
    F -- Yes --> G["Execute request<br/>and return permitted data"]
```

In this diagram, "valid token" does not mean only that the signature matches. **The API establishes an authenticated principal only after completing all required token checks**; never place a privileged principal into the security context from a freshly decoded payload.

## 3. JWT validation failures to recognize

JWS-formatted JWT access tokens usually have `header.payload.signature`. The Resource Server can Base64url-decode them without a private key, yet may trust claims only after a library verifies them using **keys and algorithms bound to a configured issuer**.

| Failure | Meaning for token | Recommended public response |
| --- | --- | --- |
| Missing JWS segment, bad encoding, oversized JSON, or wrong token profile. | Token cannot be interpreted per contract. | `401 invalid_token`, or `400 invalid_request` if the error is **how credentials were supplied**; classify consistently. |
| `alg` not in allowlist, `alg=none` when signature required, wrong key type. | No acceptable signature verification proof. | `401 invalid_token`. |
| Signature/MAC mismatch. | Token lacks integrity or trusted signing origin. | `401 invalid_token`. |
| `kid` absent from trusted key set after safe refresh. | No authorized key found to verify. | `401 invalid_token` when genuinely no matching key exists; distinguish from transient network failures. |
| `iss` differs from trusted issuer. | Token from outside trust boundary. | `401 invalid_token`; do not expose trusted issuer list. |
| `aud` does not contain API's audience. | Token valid for another recipient; token substitution risk. | `401 invalid_token`/authentication rejection; never reach business authorization. |
| `exp` expired or `nbf` in future beyond allowed leeway. | Token invalid at request time. | `401 invalid_token`. |
| ID Token or refresh token presented instead of OAuth access token. | Wrong credential type/usage purpose. | `401 invalid_token`, reject token confusion. |
| Token revoked or session/client disabled per status check policy. | No longer valid even if signature still verifies. | `401 invalid_token` once invalid status is verified. |
| Valid token lacking endpoint's required scope. | **Not a signature or issuer error.** | `403 insufficient_scope`. |
| Valid token, sufficient scope, lacking record permissions. | Object-level **authorization failure**. | `403` or `404` per policy. |

**Note on `kid`:** If the AS is rotating keys and the library lacks the new key yet, perform a JWKS refresh **only from the preconfigured trusted source**, enforcing rate limits, timeouts, and caching. Never fetch keys from a URL in the JWT header or switch to another `alg` to "get past the error." When the JWKS endpoint is temporarily unavailable and tokens cannot be verified, fail closed; **do not label it a "forged signature" when verification could not actually run**.

### Claims validation goes beyond `exp`

Key checks on JWT access tokens:

- `iss`: issuer matches trusted source exactly; `kid`/keys must not cross between issuers.
- `aud`: token was issued for **this** Resource Server; match full elements, never substrings.
- `exp`, `nbf`, and profile time claims: use a reliable UTC clock and small policy-governed leeway.
- `typ` or token-type identification rules: separate JWT access tokens from OIDC ID Tokens, client assertions, or other JWTs; under RFC 9068, JWT access token `typ` follows specific rules.
- `scope`/permissions: names and format agreed upon by AS/RS; check at endpoint after verifying token.
- `cnf`/proof of key possession for sender-constrained tokens: verify binding per profile and request.

An **unexpired token with a valid signature** does not guarantee current permissions/sessions have not been revoked. If business rules require revoking permissions faster than TTL, use appropriate state checks or dynamic authorization lookups.

## 4. RFC 6750: standards-compliant Bearer authentication responses

For OAuth 2.0 bearer access tokens, **RFC 6750** specifies how to send Bearer challenges in the HTTP `WWW-Authenticate` header.

### 4.1. Missing token: `401 Unauthorized`

When a client accesses a protected endpoint without supplying a token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0
```

`realm` identifies the protected zone per API contract, **not** an issuer or required URL to obtain tokens. For requests simply lacking credentials, RFC 6750 recommends **omitting error codes** like `invalid_token`: the server received no token to judge invalid.

### 4.2. Invalid token: `401` with `invalid_token`

For example, expired token, bad signature, or wrong audience:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0
```

Using the same public message for most sensitive validation failures reduces leakage. **Avoid disclosing** which `kid` was rejected, which issuers are allowed, exact revocation timestamps, full token claims, or signing algorithm specifics.

RFC 6750 permits `error_description`/`error_uri` appropriately. However, detailed descriptions like "token for user-42 was revoked at..." or "expected aud=..." can leak policy/account state. Usually omit detailed descriptions or use neutral messages with controlled static documentation URIs.

### 4.3. Insufficient scope: `403 Forbidden` with `insufficient_scope`

The token verified cleanly, yet the endpoint needs `orders:write` while the token only has `orders:read`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Cache-Control: no-store
Content-Length: 0
```

Per RFC 6750, `insufficient_scope` typically accompanies HTTP `403`. The server **may** add a `scope` parameter indicating required scopes:

```http
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
```

Expose `scope` only when doing so **does not leak privileged rights or sensitive authorization structure**. For example, avoid advertising internally that a hidden endpoint requires `users:roles:root` if hiding endpoint existence/policy is desired.

**Never use `invalid_token` to report insufficient scope** once the token verified valid. Distinguishing them tells the client it needs **additional authorization through a proper grant flow**, rather than retrying endlessly with the same token.

### 4.4. `invalid_request`: malformed bearer credential presentation

RFC 6750 defines `invalid_request` for malformed bearer requests, such as supplying multiple access-token transmission methods simultaneously, duplicate parameters, or malformed request syntax.

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders", error="invalid_request"
Cache-Control: no-store
Content-Length: 0
```

**Distinction to keep in mind:** a malformed JWS string presented in `Authorization: Bearer` is normally handled as `invalid_token`; errors in **how the credential/request was presented** can be `invalid_request`. Different libraries/frameworks choose slightly different boundary mappings; what matters is conforming to the profile, never granting access, and never echoing sensitive input.

### Quick reference table for Bearer APIs

| Status | Typical header/error type | What the client can understand |
| --- | --- | --- |
| `401` no credential | `WWW-Authenticate: Bearer realm="..."` | Must supply an appropriate credential. |
| `401` token rejected | `error="invalid_token"` | Token was rejected; do not retry infinitely with the same token. |
| `400` malformed bearer request | `error="invalid_request"` | Fix how the request/credential is sent. |
| `403` missing scope | `error="insufficient_scope"` | Request authorization with needed scope; do not self-escalate. |
| `403` or `404` object policy denial | Neutral response per policy; may omit scope disclosure. | Subject is not permitted for the specific object or endpoint. |
| `503` infra cannot verify | Generic service error, optionally with `Retry-After`. | System temporarily unable to process; **do not** conclude token is revoked. |

## 5. Safe response bodies: helpful enough, no leaked secrets

An API may return JSON errors rather than an empty body. For APIs using Problem Details (RFC 9457), an example **containing no token information**:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Access token was not accepted.",
  "request_id": "req-72ab19"
}
```

The `request_id` field is an **illustrative extension**, not a mandatory RFC 9457 member. It lets clients report errors to operations without sharing tokens. Systems may return another JSON shape per API contract, provided it does not contradict the HTTP status and `WWW-Authenticate` header.

**Safe to expose:** stable high-level error codes, server-generated request/correlation IDs, public documentation pointers, and retry guidance when appropriate.

**Never expose:** raw `Authorization` headers, full JWTs, refresh tokens, client secrets, private keys, sensitive certificate details, decoded JWT payloads, stack traces, SQL/LDAP queries, trusted issuer/key lists, or precise internal causes allowing attackers to probe step by step.

### Two-channel information separation model

| Channel | Goal | Data safe to store/return |
| --- | --- | --- |
| **Public API response** | Tell client request was rejected and high-level remediation. | HTTP status, standard Bearer error, generic message, request ID. |
| **Internal security telemetry** | Enable ops teams to classify and investigate incidents. | Failure category, endpoint group, issuer alias, key version if safe for audit, correlation ID, introspection status, policy ID. |

Even internal telemetry must be **minimized and access-controlled**. Never dump full claims or raw tokens just because logs are "internal to the company."

## 6. Invalid tokens differ from insufficient object permissions

Consider a fully verified token with `aud=api://orders` and `scope=orders:read`:

```text
GET /orders/order-101 -> user authorized to view
GET /orders/order-202 -> same scope, but resource belongs to another tenant
```

The API must enforce object-level permissions (BOLA/IDOR defense), yet need not tell callers whether `order-202` **exists**.

One option:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "request_id": "req-df9c21"
}
```

Here `404` reflects a **policy hiding resource existence** when the user lacks read access; it is not mandatory for all systems. If an API uses `403`, the body should still avoid revealing the object's owner, email, tenant, or sensitive state.

To prevent *resource enumeration*, maintain consistency across endpoints and states:

- Avoid sharply distinguishing "ID exists in another tenant" from "ID does not exist" when the caller has no right to know.
- Do not let search/list endpoints leak data protected by detail endpoints.
- Watch for large differences in response bodies, status codes, and timing if your threat model includes probing attacks.
- Never put object titles, user emails, account numbers, or another tenant's record codes into error messages.

**Do not use 404 to hide invalid tokens.** On Bearer-protected endpoints, wrong issuer/signature/audience remains an authentication error; the API should complete token verification before returning object-related responses.

## 7. Opaque tokens, introspection, and infrastructure failures

For **opaque access tokens**, the Resource Server cannot interpret claims from the token string itself. It typically calls a trusted introspection endpoint (RFC 7662) or uses another AS-agreed status-checking mechanism.

### 7.1. Introspection succeeds, but token is `active=false`

Example response from a trusted AS:

```json
{"active": false}
```

Per the introspection contract, the Resource Server treats the token as inactive and denies access, typically returning `401 invalid_token` to the client. **Do not guess** whether the token never existed, expired, or was revoked from `active=false` alone; that detail may intentionally be withheld by the AS.

### 7.2. `active=true`, but missing audience or scope

A response:

```json
{
  "active": true,
  "aud": "api://billing",
  "scope": "billing:read"
}
```

If Orders API receives this token, it **must reject for wrong audience**. Active status does not prove the token was issued for every API. If the AS fails to provide sufficient data for the RS to verify audience/resource per contract, the RS must not allow access by default; fix the configuration/verification contract instead.

### 7.3. Introspection timeout or AS server error

```text
Orders API -> Introspection endpoint: request
Introspection endpoint -> Orders API: timeout / 503
```

This differs from `active=false`. The API could not verify the token:

1. Never *fail open* by allowing access just because the AS is experiencing an outage.
2. Return **503 Service Unavailable** with a generic body and `Retry-After` if warranted, rather than claiming the token was revoked.
3. Enforce timeouts, circuit breakers, bounded retries, and retry-storm protections.
4. If introspection caching exists, use it only under an **explicit security policy**, with TTL aligned to revocation needs and verified audience/scope/subject; never extend indefinitely.
5. Distinguish `AUTH_BACKEND_UNAVAILABLE` metrics from `TOKEN_INACTIVE` so incident triage and decisions stay accurate.

**Fail closed** means refusing protected operations without sufficient proof. It **does not mean** every system outage must return `401 invalid_token`. Returning a neutral operational error lets clients and operators tell retryable outages apart from rejected credentials.

### 7.4. Never trust endpoints derived from an unverified token

Never decode an opaque string or extract `iss` from an unverified payload and send the token to an attacker-specified URL. The Resource Server must use **preconfigured trusted AS and introspection endpoints**; when supporting multiple issuers, choose from a trusted boundary/allowlist and verify the source properly. Spraying a token across multiple ASs to "see which one says active" can leak credentials.

## 8. JWTs, OIDC, and non-interchangeable credential types

A validly signed token can still be unsuitable for the API:

| Credential sent to Orders API | Why it must be rejected? | Handling |
| --- | --- | --- |
| JWT access token, right issuer, `aud=api://billing`. | Token was issued for another Resource Server. | `401 invalid_token` / wrong audience. |
| OIDC ID Token signed by same OP, `aud=sales-portal`. | ID Token is for an OIDC client, not an Orders API OAuth access token. | `401 invalid_token` / wrong token kind and audience. |
| Refresh token valid with AS. | Refresh tokens belong at the token endpoint, not as API bearer tokens. | Reject at Resource Server; client must use token endpoint. |
| Valid `private_key_jwt` client assertion. | Used by AS to authenticate client, not Resource Server access. | Reject at Resource Server. |
| JWT access token, right issuer/audience, insufficient scope. | Valid credential lacking action permission. | `403 insufficient_scope`. |
| Tenant A token accessing Tenant B data. | Unauthorized for specific resource. | `403` or `404` per policy. |

For the **RFC 9068** JWT access token profile, checking token type (`typ`, e.g., `at+jwt` per profile) and mandatory claims reduces *cross-JWT confusion*. Yet inspecting `typ` on an unverified header alone is insufficient: right keys, issuer, audience, and profile rules must all be enforced.

## 9. Sender-constrained tokens: DPoP/mTLS errors also require safe responses

A **Bearer** access token can be replayed if copied. **mTLS certificate-bound access tokens** (RFC 8705) and **DPoP** (RFC 9449) restrict token usage to parties proving possession of the bound key.

When deploying:

- For **mTLS**, the Resource Server checks the certificate/key from the authenticated connection bound to the token per profile. Never trust client-set certificate headers unless a gateway guarantees source and integrity.
- For **DPoP**, the Resource Server verifies the per-request DPoP proof (method, URI, signature, `jti`/time, and access-token binding per profile). Errors like `invalid_dpop_proof` or nonce challenges such as `use_dpop_nonce` follow dedicated RFC 9449 response rules when applicable.
- Even when key-bound, the API must still check **issuer, audience, scope, and resource permissions**.
- If a proof is invalid, **never downgrade** to accepting the token as plain Bearer merely because signature/issuer verify; that bypasses the security control.

Public responses should not expose full proofs, unneeded raw public keys, thumbprints, certificate chains, internal nonces outside protocol rules, or overly verbose hints enabling attacker probing. For DPoP, let an **RFC 9449**-compliant handler emit challenges/nonces rather than forcing all failures into `Bearer invalid_token`.

## 10. How should clients react to each error type?

Safe responses also help clients avoid risky behaviors:

| API error | Appropriate client behavior | What not to do |
| --- | --- | --- |
| `401` missing token. | Initiate appropriate flow to obtain access token, if permitted. | Fabricate a dummy token to probe. |
| `401 invalid_token` due to expiry/rejection. | Request a new access token via valid flow/refresh **when policy allows**, with bounded retries. | Loop infinitely with same token or send token to another API to try. |
| `403 insufficient_scope`. | Request additional authorization via valid consent/auth flow or display permission notice. | Edit JWT payload or add scopes client-side. |
| `403/404` object policy. | Display unauthorized/not found per product contract. | Enumerate adjacent IDs or retry via higher-privilege client to read on user's behalf. |
| `400 invalid_request`. | Fix format, headers, or credential transmission. | Combine multiple token encoding/passing methods at once. |
| `503` upstream verifier unavailable. | Bounded retries with backoff/jitter, honoring `Retry-After` if present. | Treat request as succeeded or switch to an unauthenticated endpoint. |

**Beware refresh loops:** if an access token is rejected due to **wrong audience, wrong token type, or unknown issuer**, looping refresh token calls to get another token of the same kind solves nothing. The client must request a token with the **right resource/scope** per contract, or stop and report an error traceable via request ID.

## 11. Designing an error mapper on the Resource Server

A useful pattern keeps **internal failure codes** separate from **public error codes**. Never pass arbitrary exception messages straight into HTTP responses.

### 11.1. Java pseudocode

```java
ApiError mapSecurityFailure(SecurityFailure failure, String requestId) {
    switch (failure.category()) {
        case MISSING_CREDENTIAL:
            return apiError(
                401, "Bearer realm=\"orders\"", null, requestId);

        case MALFORMED_BEARER_REQUEST:
            return apiError(
                400,
                "Bearer realm=\"orders\", error=\"invalid_request\"",
                "Invalid authentication request", requestId);

        case BAD_SIGNATURE:
        case EXPIRED_ACCESS_TOKEN:
        case UNTRUSTED_ISSUER:
        case WRONG_AUDIENCE:
        case WRONG_TOKEN_TYPE:
        case TOKEN_REVOKED:
            return apiError(
                401,
                "Bearer realm=\"orders\", error=\"invalid_token\"",
                "Access token was not accepted", requestId);

        case INSUFFICIENT_SCOPE:
            return apiError(
                403,
                "Bearer realm=\"orders\", error=\"insufficient_scope\"",
                "Insufficient permission", requestId);

        case OBJECT_POLICY_DENIED:
            return policyHidesExistence()
                ? apiError(404, null, "Not Found", requestId)
                : apiError(403, null, "Forbidden", requestId);

        case AUTH_VERIFIER_UNAVAILABLE:
            return apiError(
                503, null, "Service temporarily unavailable", requestId);

        default:
            return apiError(
                500, null, "Request could not be completed", requestId);
    }
}
```

This is **pseudocode**, not a mandated library or status mapping for every API. Separating `MALFORMED_BEARER_REQUEST` from invalid JWT contents must follow RFC 6750 and parser contracts. For DPoP, mTLS, or other protocols, extend the mapper for the specific profile rather than **blindly reusing Bearer headers**.

### 11.2. Where handling lives in Java/Spring Security

In a Spring Security Resource Server application, you can separate:

- **Authentication entry point**: handles missing/invalid credentials and sends Bearer challenges, commonly based on `BearerTokenAuthenticationEntryPoint`.
- **Access denied handler**: handles insufficient authorization privileges, commonly based on `BearerTokenAccessDeniedHandler` for Bearer.
- **JWT decoder / opaque introspector**: verifies tokens against issuer, required audience/claims, or introspection endpoint; never bypass validation to suppress errors.
- **Method/endpoint authorization**: verifies scopes like `SCOPE_orders:read` per configured converter, followed by resource-level authorization.
- **Global exception handler**: handles business/service errors without exposing stack traces or swallowing `WWW-Authenticate` set by the security layer.

Illustrative method-level check:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:write')")
public OrderView updateOrder(String orderId, UpdateCommand command) {
    // Check tenant/owner/state permissions inside service below.
    return orderService.updateOnlyIfAuthorized(orderId, command);
}
```

The annotation above **does not replace** issuer/audience validation or object-level authorization. Authority names depend on converter and configuration. Never assume framework `issuer-uri` config automatically checks your expected audience without verifying active validators for your exact version.

### 11.3. Structured logging without storing tokens

Illustrative internal event:

```json
{
  "event": "ACCESS_DENIED",
  "request_id": "req-72ab19",
  "api": "orders",
  "route_template": "GET /orders/{id}",
  "failure_class": "WRONG_AUDIENCE",
  "http_status": 401,
  "issuer_alias": "retail-as",
  "token_reference": "nonreversible-audit-reference",
  "occurred_at": "2027-01-15T10:05:00Z"
}
```

The example contains no raw tokens, `Authorization` headers, client secrets, JWT payloads, or user emails. Record `token_reference` **only if there is a safe reference-generation mechanism, proper access control, and legitimate correlation need**; never use the token itself as a log key. When a trusted issuer cannot be established, never log an unverified `iss` as a proven issuing identity.

To avoid leaks across layers, configure redaction across **applications, gateways, proxies, APM/tracing, error monitoring, HTTP clients, and audit pipelines**. Specifically, never log full exceptions containing bearer tokens or entire token-endpoint bodies.

## 12. DoS resistance and preventing signal distortion from validation errors

Attackers can flood an API with thousands of JWTs carrying bogus `kid` values or random opaque tokens to force repeated JWKS/introspection lookups. Error handling must safeguard both **confidentiality** and **availability**:

1. **Enforce token and header size limits**, safely parse JSON/JOSE; reject malformed input before expensive operations.
2. **Cache trusted JWKS** per policy with bounded refreshes; never download arbitrary URLs from headers or unverified issuers.
3. **Timeouts and circuit breakers** on AS/introspection calls; never let unverified tokens pass when upstream fails.
4. **Rate-limit retries** at API/clients with backoff on transient failures; avoid retry storms worsening AS load.
5. **Rate-limit using trustworthy sources/risk signals**, avoiding treating unverified `sub`, `client_id`, or `iss` as anti-abuse identities.
6. **Categorize metrics**: `401`/`403`/`503` counts, `invalid_token`, insufficient scope, AS/JWKS failures, introspection latency; never use raw tokens or PII as metric labels.
7. **Audit cache errors**: never globally cache a "valid token" decision across APIs/audiences; scope cache keys to audience, issuer, scope/policy, and proper TTL.
8. **Monitor anomalous spikes**: surges in wrong issuer/audience can signal token substitution, misconfiguration, or token probing.

Returning neutral public messages does not eliminate all *side channels*. If valid tokens with differing object permissions yield markedly different response bodies or timings, assess information-leak risks against your API's threat model.

## 13. Validation failure and response test table

Suppose Orders API is configured with:

```text
Trusted issuer  = https://identity.example.com
Expected aud    = api://orders
Accepted kind   = OAuth access token
GET /orders/{id} requires scope orders:read
PATCH /orders/{id} requires scope orders:write
```

| Input or error | Expected outcome | Must never disclose |
| --- | --- | --- |
| No bearer token sent to authenticated endpoint. | `401`, Bearer challenge; normally omit `invalid_token`. | Known user/client lists. |
| Expired bearer token. | `401 invalid_token`. | Raw token and user/session timestamps. |
| Tampered JWT payload or signature mismatch. | `401 invalid_token`. | JWT contents, keys, or signature check internals. |
| JWT claiming `alg=none` while API requires RS256. | `401 invalid_token`. | Internal key/algorithm config beyond protocol needs. |
| Token with unknown `iss`. | `401 invalid_token`. | List of accepted issuers. |
| Token with `aud=api://billing`. | `401 invalid_token`; business code not invoked. | Billing internal permission mappings and policies. |
| OIDC ID Token sent in place of access token. | `401 invalid_token`. | OIDC user session info. |
| Opaque introspection returns `active=false`. | `401 invalid_token`. | Whether token "never existed," "expired," or "was revoked" if AS omits it. |
| Introspection timeout, no policy-permitted valid cache state. | **Fail closed**, neutral `503` if appropriate. | Internal AS hostname, stack traces, introspection credentials. |
| Valid token lacking `orders:write` on PATCH. | `403 insufficient_scope`. | Sensitive admin roles unless allowed to disclose. |
| Valid token, sufficient read scope, order in another tenant. | `403` or `404` per policy. | Existence, owner, or data of unauthorized order. |
| Request presents bearer token via multiple methods at once. | `400 invalid_request` per RFC 6750. | Token values sent in query/header/body. |
| Invalid DPoP proof when API requires DPoP. | Reject per RFC 9449; never downgrade to Bearer. | Proofs or sensitive key details. |
| API bombarded with unknown `kid` values. | Safe rejection, rate-limited JWKS refresh, monitoring. | Out-of-contract key URLs, token payloads, and issuer config. |
| Unexpired JWT marked revoked per RS policy. | `401 invalid_token` after authoritative status check. | Sensitive reasons behind revocation. |

### Reasoning exercises

**Question 1.** Why should an API return `401` when a token has an invalid signature, yet `403` when a token is valid and lacks scope?

**Question 2.** The client sends no token. Should `error="invalid_token"` be included in the Bearer challenge? Why or why not?

**Question 3.** A JWT has a verified signature, but `aud=api://billing` on a request to Orders. Is this a validation error or an object policy error?

**Question 4.** Introspection times out. Should the token be treated as inactive with `401 invalid_token`, or should internal systems be allowed through if it "worked earlier"?

**Question 5.** An endpoint `GET /orders/{id}` returns `403` when an ID exists in another tenant and `404` when the ID does not exist. What is the risk?

**Question 6.** Why should `expectedKid`, `allowedIssuers`, or decoded JWT contents not be returned in error responses on verification failure?

**Question 7.** For stolen tokens, why does `jti` inside a JWT not automatically stop a bearer token from being reused?

**Question 8.** For admin tokens, why does `403 insufficient_scope` not mean the client can simply add `admin` to its token request and receive it?

**Suggested answers:**

1. `401` indicates an unaccepted credential; `403` indicates a valid credential lacking permission for the operation, per RFC 6750.
2. Usually no. No token was provided to declare invalid; a plain Bearer challenge suffices.
3. Validation/audience failure; the token must not be accepted at Orders even if signed by the right AS.
4. Never fail open; a neutral `503` and bounded retries may be used, relying on cache only when policy allows and entries are still valid.
5. It can disclose **object existence** to unauthorized callers.
6. Such details help attackers map trust boundaries/configs and may expose sensitive data; internal logs also need controls.
7. `jti` is a token identifier; without anti-replay state/policy or token binding, the API can still accept repeated valid bearer requests.
8. The AS grants only scopes permitted for that client/user by grant, consent, policy, and resource; the Resource Server still checks object permissions.

## 14. Implementation checklist

- [ ] Clearly separate **credential**, **scope/permission**, **object policy**, and **verification infrastructure** errors.
- [ ] Reject JWTs with bad signatures/issuers/audiences/types/expirations via a trusted verification pipeline, never decode-only payloads.
- [ ] For opaque tokens, distinguish `active=false` from unavailable introspection; **fail closed** when verification cannot complete.
- [ ] Return `401` and Bearer challenges for missing/invalid credentials; `403 insufficient_scope` for missing scope per RFC 6750.
- [ ] Return `400 invalid_request` for malformed Bearer request presentation where applicable, without conflating every malformed JWT body.
- [ ] Never expose raw tokens, `Authorization` headers, claims, secrets, keys, stack traces, or unauthorized tenant/object details in errors.
- [ ] Consider consistent `403` or `404` responses to avoid revealing resource existence.
- [ ] Issue server-generated request/correlation IDs; separate public errors from internal failure categories.
- [ ] Ensure JSON error bodies, `WWW-Authenticate`, and HTTP status codes align; restrict caching on sensitive responses.
- [ ] Enforce DPoP/mTLS per profile; never drop proof-of-possession to fall back to Bearer.
- [ ] Protect JWKS/introspection with trusted-source configs, timeouts, cache TTLs, rate limits, and bounded retries.
- [ ] Configure security entry points, access-denied handlers, audience validators, and method/object-level authorization matching your framework version.
- [ ] Redact tokens across all logging/tracing layers; monitor errors without putting raw tokens/PII in metric labels.
- [ ] Test missing tokens, malformed headers, invalid signatures, unknown issuers/audiences, wrong token types, expired/revoked tokens, missing scopes, wrong tenants, introspection timeouts, and invalid PoP proofs.

## Foundational references

- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** `WWW-Authenticate`, `invalid_request`, `invalid_token`, and `insufficient_scope`.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token endpoint, scopes, client authentication, and OAuth errors.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp`, `nbf`, `jti` claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` responses and metadata from the AS.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** verifying JWT access tokens at the Resource Server.
- **RFC 8725 — JSON Web Token Best Current Practices:** preventing algorithm confusion, cross-JWT confusion, and trust flaws.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** verifying certificate-bound tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proofs, token binding, and responses for invalid proofs/nonces.
- **RFC 9457 — Problem Details for HTTP APIs:** consistent JSON error response format, extensible with request IDs.

**Remember:** **Validation failures must lead to denying access**, yet responses must be **semantically accurate and safe**: `401` for missing/invalid credentials, `403` for valid tokens lacking scope/permissions, `404` when hiding object existence, and neutral service errors when verification fails due to infrastructure. Never leak credentials or sensitive policy details; instead use **standard Bearer challenges, minimal public messages, secure internal auditing, and correlation IDs** to protect the API while aiding operations.
