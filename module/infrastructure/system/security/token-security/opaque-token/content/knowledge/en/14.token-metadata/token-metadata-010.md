# Token Type

In the **Token metadata** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson delves into **Token type**: an attribute that helps the client and Resource Server (RS) understand **by which mechanism an access token must be presented and processed**. The lesson focuses on `token_type` in the **OAuth 2.0 token response** and **introspection response**, the difference between **Bearer** and sender-constrained tokens, while placing token type within the complete **opaque access token – Authorization Server (AS) – Resource Server – introspection** model.

The topic may seem simple because most examples merely show `"token_type": "Bearer"`. However, confusing token type with **opaque/JWT format**, with **access token/refresh token**, or with `token_type_hint` can cause a system to use the wrong credential, skip proofs, or accept tokens not intended for the API.

**Learning objectives:**

1. Explain `token_type` as defined in RFC 6749 and RFC 7662.
2. Distinguish **token type**, **token purpose/kind**, and **token format**.
3. Accurately understand the security semantics of the **Bearer** token type.
4. Know when the RS must process **DPoP** or **mTLS-bound** tokens differently.
5. Verify token type together with **active, issuer, audience, scope, lifetime, revocation**, and resource permissions.
6. Handle missing, wrongly typed, or unsupported `token_type` without inadvertently opening access.

## 1. What is Token type?

In the OAuth 2.0 protocol, **token type** specifies the kind of mechanism the client uses to **present an access token** when accessing protected resources. When the AS issues an access token, it returns `token_type` so the client knows how to use that credential.

Typical example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "tZRVqWN07zVpeArB8qQ52xSeY6a1yHfGA8WqT",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

Here:

- `access_token` is the credential value issued by the AS; this example uses an opaque reference token.
- `token_type: "Bearer"` tells the client to use the access token per **Bearer Token Usage** (RFC 6750).
- `expires_in: 900` indicates an advertised lifetime of 900 seconds; not part of token type.
- `scope: "reports:read"` indicates granted permission scope; does not on its own state which API the token works at.

**Token type does not prove the token is still valid or has sufficient permissions.** It only defines part of how the credential must be handled; token active status, audience, scope, and access permissions must still be checked independently.

### A usage example

Upon receiving `token_type="Bearer"`, the client typically calls the API with:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer tZRVqWN07zVpeArB8qQ52xSeY6a1yHfGA8WqT
```

The Resource Server must verify the token value with a trusted Authorization Server via introspection when the token is opaque, then check permissions. A syntactically valid Bearer header is **not enough** for the API to be permitted to return data.

## 2. Three conceptual axes commonly lumped together as "token type"

When discussing tokens, the word "type" can refer to three different questions:

| Axis | Question | Example | Where typically seen |
| --- | --- | --- | --- |
| **Token type / usage mechanism** | How is the credential presented and possession proven? | `Bearer`, `DPoP` | `token_type` in token response; optionally in introspection |
| **Token purpose / kind** | What purpose is the credential used for? | Access token, refresh token, ID token | Field names `access_token`, `refresh_token`; `token_type_hint` in introspection |
| **Token format / representation** | How is the credential encoded or packaged? | Opaque reference string, JWT | AS–RS configuration, token profile |

Some examples:

- **Bearer opaque access token**: a reference string with no claims for the RS to read on its own; whoever holds the credential can attempt to use it unless additional constraints exist.
- **Bearer JWT access token**: a token with signed claims, yet still usable via the Bearer mechanism; the RS must verify signature and claims per the right profile.
- **DPoP-bound access token**: a token bound to a public key; the client must attach a proof showing key possession under RFC 9449. The access token value may be opaque or JWT depending on profile.
- **Refresh token**: a credential used at the token endpoint to request a new access token, **not** a bearer access token automatically allowed to call APIs.
- **ID token** of OpenID Connect: an attestation about an authentication event and subject for the client under OIDC, **not a substitute** for an access token to call APIs merely because it has JWT format.

**Opaque ≠ Bearer.** "Opaque" describes what the RS must not infer from the token string; "Bearer" describes the credential usage mechanism. An opaque token can be designed with sender constraints, and a JWT can be a bearer token.

## 3. `token_type` in the token endpoint response: a required field

**RFC 6749, Section 5.1** specifies that a successful response when issuing an access token has:

- `access_token` — **REQUIRED**.
- `token_type` — **REQUIRED**.
- `expires_in` — **RECOMMENDED**.
- `refresh_token` — **OPTIONAL**, depending on grant and policy.
- `scope` — must be disclosed per RFC conditions, especially if different from requested scope.

Therefore, if an AS returns HTTP 200 without `token_type` in a standard OAuth access token response, that is a **response failing to meet RFC 6749 requirements**. A client should not arbitrarily pick another token mechanism just to "make it work."

### What should the client do with `token_type`?

A safe client should:

1. Parse the token response with a standard JSON parser.
2. Verify `access_token` and `token_type` are present in proper form.
3. Process only token types that the client actually supports.
4. Use the exact corresponding presentation mechanism and proof.
5. Protect the access token as a secret credential; respect its granted TTL/scope.
6. Never put tokens into query strings, logs, analytics, or exceptions.

**Pseudocode** example:

```text
result = parse_oauth_token_response(body)

if result.access_token missing or not a string:
    fail("invalid token response")

if result.token_type missing or not a string:
    fail("invalid token response")

if supported_type(result.token_type) == "Bearer":
    use_bearer_header(result.access_token)
else if supported_type(result.token_type) == "DPoP":
    use_dpop_authorization_and_proof(result.access_token)
else:
    fail("unsupported token type")
```

**Never convert `DPoP` to `Bearer` because the client has not implemented DPoP.** Doing so breaks the token protection mechanism selected by the AS.

### Letter case sensitivity

RFC 6749 specifies that **`token_type` values are case-insensitive**. Thus, in protocol token-type comparison, `Bearer` and `bearer` have the same meaning. **HTTP authentication scheme** names are likewise compared case-insensitively.

However, **the access token value is case-sensitive**: the strings `AbC123` and `abc123` are two different credentials. Never lowercase or normalize the token when reading or sending it.

## 4. `token_type` in the introspection response: an optional field

**RFC 7662, Section 2.2** defines `token_type` as **OPTIONAL**, being the token type as described in RFC 6749. This differs from the token endpoint response in the previous section.

The Resource Server receives an opaque access token and sends an introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-access-token-value&token_type_hint=access_token
```

The AS returns an illustrative response:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "iss": "https://auth.example.test",
  "iat": 1893456000,
  "exp": 1893456900
}
```

Here:

- `active` is the **required** field in an introspection response under RFC 7662.
- `token_type` is **optional**; `Bearer` indicates the credential usage style issued by the AS.
- `scope`, `aud`, `client_id`, `iss`, and other metadata also depend on the AS–RS contract and the RS's permissions.
- `exp`, `iat` are Unix timestamps in seconds; the illustrative values are 900 seconds apart.

### Two sources of information, two roles

| Location | `token_type` required? | Reader | Goal |
| --- | --- | --- | --- |
| **Successful token endpoint response** (RFC 6749) | Yes | OAuth client | Know how to present the access token |
| **Introspection response** (RFC 7662) | No | Resource Server | Gain extra metadata to decide the verification and token-acceptance mechanism |

Example introspection with only:

```json
{
  "active": true,
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"]
}
```

This response **does not violate RFC 7662 merely for lacking `token_type`**. However, whether the RS accepts the token must depend on a **pre-configured contract**. The RS should not infer from `active=true` that the credential is definitely Bearer if the AS can issue multiple token types on the same verification path.

## 5. Bearer: the most common token type

Under **RFC 6750**, a bearer token is a token that **any party possessing the token value can use to request access** within its validity and scope, without proving possession of an additional cryptographic key bound to the token.

That is why bearer tokens are often compared to a **temporary physical key**: whoever holds the right key can try to open the door if the door accepts that key.

### 5.1. HTTP Authorization header

```http
Authorization: Bearer <access-token>
```

RFC 6750 specifies the token syntax in the Bearer header. An opaque token can take various character shapes yet must be compatible with the transport mechanism agreed between AS and RS.

The RS should:

- Accept exactly one bearer token per HTTP protocol and API policy.
- Bound credential size to prevent abuse; never hardcode token length to a single mandatory OAuth number.
- Never decode an opaque token looking for claims.
- Never write tokens into logs, URLs, metrics, or tracing.
- Verify via introspection with a trusted AS.
- Check audience, scope, principal, tenant, lifetime, and per-resource permissions after the token is active.

### 5.2. Bearer has no proof of key possession

If an attacker steals a still-valid bearer access token and the RS accepts it, the attacker can attempt to use the token like a legitimate client, unless additional protections/bindings exist.

Therefore, defenses include:

1. TLS when transmitting credentials.
2. Appropriate access token lifetimes, typically shorter than long-lived credentials.
3. Minimal scope and audience.
4. Never putting tokens into query parameters, logs, or third parties.
5. Revocation and introspection capability.
6. Considering sender-constrained tokens in systems with stronger requirements.

**`token_type="Bearer"` does not say the token is active.** It is metadata about the usage mechanism, not a verification verdict.

### 5.3. Error responses under the bearer scheme

Example RS receiving an invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports-api", error="invalid_token"
Cache-Control: no-store
```

If the token is verified yet lacks scope, the RS typically returns:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="reports-api", error="insufficient_scope", scope="reports:write"
Cache-Control: no-store
```

`WWW-Authenticate: Bearer` is the Bearer mechanism's challenge, not a way to check JWT/opaque format. Appropriate HTTP status codes and errors are described in RFC 6750.

## 6. `token_type_hint` is not `token_type`

This is one of the easiest points to confuse.

In an **introspection request**, RFC 7662 allows the **`token_type_hint`** parameter. Common initially registered values:

- `access_token`: caller thinks this is an access token.
- `refresh_token`: caller thinks this is a refresh token.

Example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opaque-access-token-value&token_type_hint=access_token
```

`token_type_hint` is only a **hint helping the AS look up more efficiently**; the AS must never treat it as proof and skip actual verification. The AS may ignore the hint per the spec and look elsewhere if needed.

In an **introspection response**, the `token_type` field may be `Bearer` to describe the token's **usage mechanism**.

| Field | Where? | Example | Meaning |
| --- | --- | --- | --- |
| `token_type` | Token endpoint response | `Bearer` | By which mechanism the client must use the access token |
| `token_type` | Introspection response | `Bearer` | Gives the RS additional info on the token mechanism type from the AS |
| `token_type_hint` | Introspection request | `access_token` | Hints which credential kind the submitted token is |
| `token_type_hint` | Revocation request (RFC 7009) | `refresh_token` | Hints the AS where to find the credential to revoke |

**`token_type_hint=access_token` never replaces checking `active` or proves the token is a valid bearer token for the API.**

### Wrong example

```text
RS gửi token_type_hint=access_token
AS trả active=true
RS suy ra token_type=Bearer, audience=reports-api, scope=reports:read
RS cho phép API
```

The conclusion above is **wrong**: a hint sent by the caller does not prove token type, audience, scope, or token permissions. The RS may decide only based on trusted verification results and configured policies.

## 7. Token type differs from access token, refresh token, and ID token

### 7.1. Access token

Is the credential used by the client to access a protected resource. The usage type (`Bearer`, `DPoP` per profile) determines how the access token is presented at the RS.

Opaque access tokens are typically represented as random strings; they can be looked up server-side at the AS instead of carrying claims themselves. **Access token is the credential's purpose; opaque is the format.**

### 7.2. Refresh token

Is the credential for the client to request a new access token at the **token endpoint** when allowed by the AS. It is usually not sent to a Resource Server as an access token.

Example token response with a refresh token:

```json
{
  "access_token": "opaque-access-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "another-secret-value"
}
```

`token_type="Bearer"` here describes the **access token**; it does not turn `refresh_token` into a bearer access token for Reports API.

With the **Client Credentials Grant**, a refresh token **should normally not be issued** per RFC 6749. With Authorization Code Grant, the AS may issue one per policy and protect the credential separately.

### 7.3. ID token

In **OpenID Connect**, an ID token is usually a JWT used to convey user authentication claims to the OAuth/OIDC client. An ID token is not automatically allowed to replace an access token merely because it has `sub` or can be decoded.

**If an RS accepts an ID token as a bearer access token** and checks only "valid signature," **token confusion** can occur. The RS must verify the right token profile, audience, issuer, and credential purpose; for opaque tokens, use the introspection contract.

## 8. Sender-constrained tokens: when possessing the string is not enough

Plain Bearer allows anyone holding the token to attempt using the credential. Some systems increase protection with **sender-constrained access tokens**, requiring the client to prove additional possession of a key or certificate bound when the AS issued the token.

Two representative mechanisms:

| Mechanism | Document | Additional evidence |
| --- | --- | --- |
| **mTLS certificate-bound access token** | RFC 8705 | RS verifies client certificate and matches thumbprint/binding confirmed by AS |
| **DPoP-bound access token** | RFC 9449 | RS verifies a DPoP proof signed with the same key bound to the token |

**Important:** a sender constraint is a **security property of the token and usage session**, not necessarily fully expressed by a single `token_type` string. The RS must understand the verification profile, binding metadata, and proof.

### 8.1. DPoP and `token_type="DPoP"`

Under **RFC 9449**, the token response for a DPoP-bound access token uses token type `DPoP`. The client must present the token alongside an appropriate DPoP proof.

**Illustrative** token response example:

```json
{
  "access_token": "opaque-bound-access-token-value",
  "token_type": "DPoP",
  "expires_in": 900,
  "scope": "reports:read"
}
```

A request to the API may look like:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: DPoP opaque-bound-access-token-value
DPoP: <signed-DPoP-proof-JWT>
```

The RS must verify the proof under RFC 9449: signature, key, `htm` (HTTP method), `htu` (HTTP URI), `iat`, `jti` anti-replay, `ath` binding the proof to the access token, nonce if required by the mechanism, and binding of the token to the key. This is not a complete implementation algorithm, rather the core verification components.

If an API supports only Bearer and receives `token_type="DPoP"`, it must never **silently drop the proof** and accept the token as Bearer.

### 8.2. mTLS-bound access token

RFC 8705 defines access tokens bound to an mTLS certificate. During verification, the RS must check **certificate binding** per contract. The introspection response may carry `cnf` with a certificate thumbprint like `x5t#S256` when applicable.

Illustrative metadata example:

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "cnf": {
    "x5t#S256": "base64url-certificate-thumbprint"
  }
}
```

`cnf` in the example represents confirmation binding; the thumbprint value is not real data. **Never treat `token_type="Bearer"` as sufficient reason to skip `cnf`.** If a token was issued under an mTLS-bound profile, the RS must match the authenticated client certificate against the binding metadata.

This illustrates why **the token type string is not the entire security contract**. Whether the format is opaque or JWT also does not determine whether sender constraints are needed.

### 8.3. Introspection must carry enough info for the RS to verify

If the RS must protect DPoP/mTLS-bound tokens while the AS returns only `active:true` without providing a way to verify the binding appropriately, **the RS lacks evidence to grant access**. Adjust the contract among AS, client, gateway, and RS rather than disabling proof verification.

Never infer `cnf` from the client's request: token binding info must come from a trusted AS or verified token data.

## 9. Token type flow with opaque tokens

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    participant DB as Token State

    C->>AS: POST /oauth2/token theo grant hợp lệ
    AS->>AS: Xác thực client/grant, scope, resource
    AS->>DB: Lưu opaque token + type + binding + metadata
    DB-->>AS: Xác nhận ghi trạng thái
    AS-->>C: access_token, token_type, expires_in
    C->>RS: API request + token theo đúng token_type
    RS->>AS: POST /introspect + credential riêng của RS
    AS->>DB: Kiểm tra expiry, revoke, grant và metadata
    DB-->>AS: Trạng thái token
    AS-->>RS: active + token_type (nếu có) + aud/scope/cnf...
    RS->>RS: Kiểm tra loại được hỗ trợ và proof khi áp dụng
    RS->>RS: Kiểm tra audience, scope và resource policy
    alt Token và quyền đều hợp lệ
        RS-->>C: 200 OK hoặc kết quả nghiệp vụ
    else Không đủ điều kiện
        RS-->>C: 401/403 hoặc lỗi phù hợp
    end
```

**Three critical boundaries:**

- The client trusts `token_type` **from the AS's token endpoint response** to know how to send the token.
- The RS trusts `token_type` **if provided from a trusted AS's introspection** or relies on a pre-configured contract.
- The RS **never trusts a client-labeled token type** to conclude a credential is valid. A client can send any words in an HTTP header; AS and RS must verify in reality.

In an opaque token system, server-side AS state or an equivalent mechanism is required for verification. `token_type` metadata can also live in the token store, tied to the grant/profile, or be derived by the AS from trusted state.

## 10. How does a Resource Server check token type?

When an API is designed to accept only **Bearer opaque access tokens**, the RS should specify:

1. The supported HTTP Authorization scheme is `Bearer`.
2. The token is introspected at a configured and authenticated AS.
3. The token must have `active=true`.
4. If introspection returns `token_type`, the value must match the mechanism allowed by the API.
5. If introspection **does not return** `token_type`, an explicit AS–RS contract must allow omitting the field, e.g., this endpoint **confirms only Bearer access tokens intended for the RS**.
6. Check issuer/audience, scope, lifetime, revocation status, and resource permissions.
7. If the token profile requires a sender constraint, verify binding/proof rather than relying solely on token type.

### 10.1. Response cases

| Introspection result | Bearer-only RS policy | Outcome |
| --- | --- | --- |
| `active:true`, `token_type:"Bearer"` | Correct mechanism | Proceed to aud/scope/policy checks |
| `active:true`, `token_type:"DPoP"` | Mechanism not supported | Reject, never downgrade to Bearer |
| `active:true`, missing `token_type` | Bearer-only contract exists, endpoint verifies right purpose | May proceed per contract |
| `active:true`, missing `token_type` | No contract guaranteeing mechanism | Insufficient evidence, reject |
| `active:true`, `token_type` is object/number | Wrongly typed metadata | Do not rely on response to grant access |
| `active:false` | Token inactive | Reject regardless of `token_type` |
| Introspection timeout/5xx | No fresh verification result | Valid cache per policy or fail closed |

The `active:true` case without `token_type` does not violate RFC 7662, yet **protocol compatibility and security evidence sufficiency are two separate questions**.

### 10.2. Response-checking pseudocode

```text
function verifyAccess(request, expectedTokenMechanism, contract):
    credential = parseAuthorizationHeader(request)
    if credential absent or malformed:
        return unauthorized()

    if credential.scheme not supported for this endpoint:
        return unauthorized()

    evidence = introspectOrFreshCache(credential.token)

    if evidence unavailable or protocol_error:
        return serviceUnavailable()  # Không cấp quyền

    if evidence.active != true:
        return unauthorized()

    if evidence.token_type present:
        if evidence.token_type not supported by contract:
            return unauthorized()
    else if not contract.allowsMissingTokenType:
        return verificationFailure()

    if credential.scheme does not match expected mechanism:
        return unauthorized()

    if contract.requiresSenderProof:
        verifySenderBindingAndProofOrDeny(request, evidence)

    verifyIssuerAudienceScopeExpiryOrDeny(evidence)
    verifyResourceAndTenantAuthorizationOrDeny(evidence, request)

    return handleProtectedRequest()
```

The pseudocode above describes principles only. **Do not** treat it as a complete implementation of DPoP, mTLS, Bearer parsing, or RFC 7662.

### 10.3. TypeScript example: checking token type metadata

```typescript
type Introspection = {
  active: unknown;
  token_type?: unknown;
  aud?: unknown;
  scope?: unknown;
  exp?: unknown;
};

type TokenContract = {
  expectedType: "Bearer" | "DPoP";
  allowMissingType: boolean;
  audience: string;
  requiredScope: string;
};

type Result =
  | { accepted: true }
  | {
      accepted: false;
      reason:
        | "inactive_or_invalid"
        | "unsupported_token_type"
        | "audience_mismatch"
        | "insufficient_scope"
        | "expired_or_invalid_exp";
    };

function checkIntrospectionMetadata(
  r: Introspection,
  contract: TokenContract,
  now: number
): Result {
  if (r.active !== true) {
    return { accepted: false, reason: "inactive_or_invalid" };
  }

  if (r.token_type === undefined) {
    if (!contract.allowMissingType) {
      return { accepted: false, reason: "unsupported_token_type" };
    }
  } else {
    if (typeof r.token_type !== "string") {
      return { accepted: false, reason: "unsupported_token_type" };
    }
    // Token type là giá trị không phân biệt chữ hoa/thường.
    // Không dùng phép chuẩn hóa này cho CHUỖI ACCESS TOKEN.
    if (r.token_type.toLowerCase() !== contract.expectedType.toLowerCase()) {
      return { accepted: false, reason: "unsupported_token_type" };
    }
  }

  const aud = Array.isArray(r.aud)
    ? r.aud
    : typeof r.aud === "string" ? [r.aud] : [];

  if (!aud.every(x => typeof x === "string") ||
      !aud.includes(contract.audience)) {
    return { accepted: false, reason: "audience_mismatch" };
  }

  if (typeof r.scope !== "string") {
    return { accepted: false, reason: "insufficient_scope" };
  }

  const scopes = new Set(r.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has(contract.requiredScope)) {
    return { accepted: false, reason: "insufficient_scope" };
  }

  // Ví dụ hợp đồng API yêu cầu exp trong introspection.
  if (typeof r.exp !== "number" ||
      !Number.isFinite(r.exp) ||
      now >= r.exp) {
    return { accepted: false, reason: "expired_or_invalid_exp" };
  }

  return { accepted: true };
}
```

**Limitations of the example:** the function above evaluates only metadata **already fetched over a trusted introspection channel**. It does not perform TLS/RS authentication, does not verify `iss`, does not check the HTTP Authorization scheme, does not verify sender proof, does not evaluate object/tenant policy, and does not fully parse JSON types from the network. The `accepted:true` result **only** reflects passing the simple conditions in the function; the caller must verify all remaining layers before allowing the API request.

In the example, `exp` is required by the **application contract**. RFC 7662 does not mandate returning `exp` in every response; an AS omitting `exp` can still comply with the RFC, yet the RS should allow access only when lifetime/TTL policies supply sufficient other grounds.

## 11. Why cannot `token_type` replace `active`?

An AS may return for an inactive token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Under RFC 7662, `active` is the central field; an AS normally does not return extra metadata for inactive tokens. Do not expect `token_type` to appear in an `active:false` response.

Cases:

| Condition | Conclusion |
| --- | --- |
| `token_type="Bearer"` yet `active=false` | Token invalid for use |
| `token_type="Bearer"` and `active=true` | Token active per AS, yet RS still needs aud/scope/permissions |
| `active=true`, `token_type` absent | Potentially RFC-compliant; decide per contract |
| HTTP 200 from AS yet `active=false` | Introspection succeeded; token rejected |
| HTTP 5xx or timeout from AS | Unable to verify; must not assume active |
| HTTP 401 from introspection endpoint | RS may be authenticating wrongly to AS; does not mean client's bearer token is valid |

**Never infer token type or validity from the token string itself**, even if it resembles a JWT, is 43 Base64url characters long, or carries an internal prefix.

## 12. Token type and other verification conditions

To protect an API, the RS must combine token type with independent attributes:

| Attribute | Meaning | Example RS condition |
| --- | --- | --- |
| **Token type** | How the access token is used | `Bearer` supported at a Bearer-only API |
| **Active** | AS confirms current validity | `active === true` |
| **Issuer** | Trusted issuing party | Response from authenticated AS, `iss` per contract |
| **Audience** | API the token is meant for | `aud` contains `reports-api` |
| **Scope** | Permitted actions | `reports:read` for read endpoint |
| **Expiry / nbf** | Time boundaries | Do not use expired/not-yet-valid tokens |
| **Sender constraint** | Key/certificate proof if required | Matching mTLS/DPoP proof |
| **Subject/client** | Who is calling via the token | User or service principal per grant |
| **Object/tenant policy** | Permitted on this specific data? | Worker reads only granted tenants |

**`token_type="Bearer"` does not grant scope.** And a matching scope does not prove audience or record ownership. Token metadata is only one part of the final authorization decision at the RS.

### Wrong audience scenario

A token was issued by the AS for Billing API:

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "invoices:read",
  "aud": ["billing-api"]
}
```

Reports API must reject that token, even if issued by the same AS and token type `Bearer` matches the middleware.

### Wrong data-permission scenario

An active `Bearer` token with Reports API audience and `reports:read` scope, yet `tenant-A` requests access to `tenant-B`'s data. The RS must still deny per resource policy.

## 13. Revocation and expiration: token type does not replace state

A Bearer token or DPoP-bound token can still be:

- Expired per `expires_at` / `exp`.
- Revoked per RFC 7009 or AS policy.
- Invalidated due to grant/consent/client/subject changes if designed that way by the AS.
- Rejected at the RS because audience, scope, or resource permissions do not fit.

Suppose the AS issues a 15-minute Bearer opaque token. The RS introspects at 10:00:00 and caches `active:true` for 20 seconds. The AS revokes the token at 10:00:03.

**Until the cache expires or is invalidated**, the RS may continue using stale metadata within the designed TTL. The fact that `token_type` did not change says nothing about revocation status.

### Cache key and TTL

When caching introspection, never use the raw bearer token as a key likely to appear in logs/Redis monitoring. One approach:

```text
cache_key =
    issuer_id + ":" +
    resource_server_id + ":" +
    accepted_token_type_profile + ":" +
    policy_version + ":" +
    hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Here `accepted_token_type_profile` is **RS trusted configuration**, not an unverified label sent by the client. The HMAC key must be protected.

With `exp`:

```text
remaining = exp - trusted_now - safety_margin
ttl = max(0, min(configured_introspection_cache_ttl, remaining))
```

If the AS does not return `exp`, the RS needs a strict TTL per contract. An active cache entry may only be used within the **verification-evidence validity window** accepted by the RS, not cached forever because the token type remains Bearer.

### Never cache errors as active

- `active:false` is a valid response carrying a negative result.
- Timeout/HTTP 5xx/malformed JSON means **no verification result**.
- If a still-valid cache entry exists, the RS may use it per policy.
- Otherwise, the RS must **fail closed** and return a temporary error, never inferring `active=true`.

This is an availability–security decision independent of token type.

## 14. Token type when migrating from Bearer to DPoP or mTLS

A system starting with Bearer opaque tokens that wants to reduce token-leakage impact can add DPoP or certificate-bound tokens.

**Never change only the token type name and consider the migration complete.**

### 14.1. Moving to DPoP

Requires coordinating:

1. **AS:** supports DPoP proofs when requesting tokens, binds access tokens to keys, returns token type per profile.
2. **Client:** generates keys/proofs, uses `Authorization: DPoP` and `DPoP` header as required, handles anti-replay per flow.
3. **RS/Gateway:** verifies access token via introspection or another profile, retrieves trusted binding metadata, verifies proof and key, matches URL/method/token binding.
4. **Policy:** decides whether Bearer continues to be permitted on that endpoint, and limits the compatibility period.
5. **Cache/observability:** prevents stale cache metadata from downgrading sender-constrained tokens to Bearer.

A rollout plan may use separate API endpoints/capabilities, yet must define trust boundaries and prevent token substitution across modes.

### 14.2. Moving to mTLS-bound tokens

It is not strictly necessary to change `token_type` to a new name. What is mandatory is that issuance, introspection metadata, and the RS all support the committed **certificate binding**.

The system must audit the TLS path through load balancers/gateways: if mTLS terminates at the gateway, backend services must not trust a client-sent certificate header. Certificate identity must pass over a trusted internal channel or the service must authenticate directly.

### 14.3. If the system has multiple ASs

Token types sharing the name `Bearer` do not make tokens accepted across ASs. The RS must verify the permitted issuer/AS and never reuse cached results from issuer A for issuer B.

If an AS issues multiple token types, the introspection contract must return enough metadata so the RS **never confuses credential styles**, especially when an endpoint accepts both Bearer and DPoP.

## 15. Common errors related to Token type

| Error | Consequence | Correct handling |
| --- | --- | --- |
| Treating opaque/JWT as two standard `token_type` values | Wrong protocol and middleware design | Distinguish format from usage mechanism |
| Treating `access_token`/`refresh_token` as `token_type` values in token responses | Misuses RFC 6749 definition | Use token type like `Bearer` per profile |
| Reading `token_type_hint=access_token` and concluding the token is Bearer | Trusts caller-suggested hint | AS/RS must verify in reality |
| Token endpoint omits `token_type` | Client does not know issued mechanism; violates RFC 6749 | Fix AS; client handles as error |
| Introspection omits `token_type` and RS always deems it non-RFC | Integrations rejected unnecessarily | RFC 7662 allows omission; define contract |
| Introspection omits `token_type` and RS always treats as Bearer | Can downgrade sender-constrained tokens | Allow only with explicit contract and sufficient evidence |
| `active=true` and right token type so skips audience/scope | Token used at wrong API or exceeds privileges | Verify each layer independently |
| DPoP token sent with `Authorization: Bearer` and skips proof | Security downgrade, increases replay risk | Use exact DPoP scheme and verify proof |
| mTLS token has `token_type=Bearer` so skips `cnf` check | Bypasses certificate binding | Check binding under RFC 8705 |
| Lowercasing the entire Authorization header | Corrupts the access token value | Compare only scheme/type case-insensitively |
| Accepting any arbitrary token type string | Protocol/credential confusion | Allowlist supported profiles |
| Treating HTTP 200 from introspection as active token | Accepts inactive tokens | Read proper boolean `active` |
| Using active cache after TTL expired | Revocation/expiration stops being respected | Bounded TTL, invalidation, fail closed |
| Logging full token responses and introspection bodies | Leaks credentials and personal data | Redact, audit minimal fields |
| Changing client secret and assuming all old tokens automatically lose validity | Leaves unexpired tokens open | Define separate token/grant revocation policy |

## 16. Token type test matrix

When integrating among AS, client, and RS, test these cases:

| Case | Expected result |
| --- | --- |
| AS returns token response with `token_type=Bearer` | Client presents token via Bearer scheme per RFC 6750 |
| AS returns token response without `token_type` | Client treats response as invalid per RFC 6749 |
| AS returns a type not yet supported by client | Client rejects or uses implemented flow, never auto-downgrades |
| Introspection `active=true`, `token_type=Bearer` | Bearer-only RS proceeds to remaining checks |
| Introspection `active=true`, `token_type=DPoP` | Bearer-only RS rejects |
| Introspection `active=true`, missing `token_type`, AS guarantees Bearer-only | May continue per contract |
| Introspection `active=true`, missing `token_type`, AS has multiple indistinguishable modes | Do not grant access |
| Introspection `active=true`, `token_type` is number/object | Do not accept wrongly typed metadata |
| Introspection `active=false`, regardless of type | RS rejects token |
| Introspection HTTP 200 yet missing `active` | Do not treat verification as successful |
| Token type and scheme written in differing case | Match mechanism case-insensitively; keep access token untouched |
| Access token lowercased in middleware | Test must detect mutated token |
| Active Bearer token yet wrong audience | RS rejects |
| Active Bearer token, insufficient scope | RS rejects, typically 403 |
| Matching token type yet principal wrong tenant | RS rejects |
| DPoP token sent without DPoP proof | RS rejects |
| DPoP proof has a key differing from token binding | RS rejects |
| DPoP proof replayed outside anti-replay rules | RS rejects per profile |
| mTLS-bound token presented by client lacking matching certificate | RS rejects |
| Expired token yet `token_type=Bearer` | RS rejects |
| Token just revoked, RS caching active | Behavior within quantified TTL/invalidation window |
| AS timeout and RS lacks unexpired cache | Do not grant access, temporary error |
| Client uses refresh token to call protected API | Never treat refresh token as valid access token |
| Client uses ID token to call protected API | Never accept in place of access token |
| AS changed only token type without implementing binding | Do not deploy / do not consider migration complete |

### Given–When–Then scenario tests

```gherkin
Feature: Resource Server xác minh token type

  Scenario: Bearer access token có token type phù hợp
    Given AS introspection trả active=true và token_type=Bearer
    And audience là reports-api và scope có reports:read
    And quyền đọc báo cáo của client được phép
    When client gọi GET /v1/reports bằng Authorization Bearer
    Then RS có thể trả dữ liệu trong phạm vi được cấp

  Scenario: Token yêu cầu DPoP bị gửi qua Bearer scheme
    Given AS introspection xác nhận token_type=DPoP
    When client gọi GET /v1/reports bằng Authorization Bearer
    Then RS từ chối vì cơ chế trình bày không phù hợp
    And RS không bỏ qua yêu cầu kiểm tra proof

  Scenario: Thiếu token_type trong introspection, không có contract
    Given AS trả active=true nhưng không có token_type
    And AS có thể phát hành nhiều token type
    When client gọi protected API
    Then RS không suy đoán loại credential là Bearer
    And RS từ chối hoặc trả lỗi xác minh phù hợp
```

`gherkin` is an illustrative scenario, not a directly executable test file in this lesson.

## 17. Practical scenario: from Inventory Worker to Reports API

**Context:** Inventory Worker uses the Client Credentials Grant to read reports; the AS issues opaque access tokens. Reports API initially supports only Bearer; later the security team plans to support DPoP.

### Phase A — Bearer opaque token

1. Worker authenticates with the AS and requests scope `reports:read` for `reports-api`.
2. AS checks grant, generates a random opaque token, stores scope/audience/expiry, returns `token_type=Bearer`.
3. Worker sends `Authorization: Bearer <token>` when calling the API.
4. Reports API introspects with the trusted AS, receives `active=true`, `token_type=Bearer`, matching scope/audience.
5. API additionally verifies the tenant/reports the worker is allowed to read before returning data.
6. When the token is revoked, fresh introspection returns `active=false`; if the RS caches, revocation latency depends on TTL/invalidation.

### Phase B — AS issues DPoP token to new worker

1. The new-version worker has a DPoP key and executes an AS-supported flow.
2. AS issues a key-bound access token with `token_type=DPoP`.
3. Worker sends `Authorization: DPoP <token>` and a `DPoP` header containing the proof.
4. RS verifies token origin, binding metadata, and proof before allowing use.
5. An old worker lacking DPoP support **cannot simply take a DPoP token and use it as Bearer**.
6. If the API has not implemented DPoP yet, reject the unsupported token type rather than accepting without proof.

### Phase C — Checks that never change

Whether Bearer or DPoP, the RS still requires:

- Trusted AS/issuer and `active=true`.
- Audience matching `reports-api`.
- Scope `reports:read`.
- Token unexpired and not revoked per valid evidence.
- Permissions on tenant and individual reports.
- Cache with bounded TTL; fail closed when unable to verify.

**Token type changes how credential usage rights are proven, not the granted access privileges.**

## 18. Checklist for the AS–Client–RS contract

A complete integration specification should answer:

- [ ] Which token types does the AS issue: Bearer, DPoP, or another profile?
- [ ] Is `token_type` returned in every successful token endpoint response?
- [ ] Does the Client properly implement the received token type?
- [ ] Which HTTP authentication schemes does the RS permit on each endpoint?
- [ ] Does the introspection response return `token_type`? If not, how does the contract guarantee the mechanism?
- [ ] If introspection returns `token_type`, does the RS match it against allowed modes?
- [ ] Are token types defined for mTLS/DPoP-bound tokens and corresponding `cnf` metadata?
- [ ] Are proofs and sender bindings verified at the right trust boundary?
- [ ] Is `token_type_hint` never treated as proof of a valid token?
- [ ] Are access tokens, refresh tokens, and ID tokens separated by purpose?
- [ ] Are opaque and JWT tokens verified according to the right format and configured issuer?
- [ ] Does the RS check audience, scope, lifetime, and resource permissions?
- [ ] Is the introspection endpoint called over TLS, with the RS authenticating itself?
- [ ] Do metadata caches namespace by issuer/RS/policy and bound TTLs?
- [ ] Do revoked tokens or AS outages never produce policy-violating allow decisions?
- [ ] Do logs, traces, and errors avoid leaking access tokens, refresh tokens, or client secrets?
- [ ] Are there tests for downgrading DPoP/mTLS to Bearer, missing type, and wrong type?

### Self-check questions

1. Why does `token_type=Bearer` not prove an access token is active?
2. What is the difference between `token_type` in a token endpoint response and in an introspection response under the RFCs?
3. Can `token_type_hint=access_token` replace `token_type=Bearer`? Why or why not?
4. Do opaque tokens and JWT tokens necessarily carry different token types?
5. Can a refresh token be sent directly to Reports API with the Bearer scheme merely because the token response had `token_type=Bearer`?
6. What does the RS do when introspection returns `active=true` yet lacks `token_type`?
7. Why does a token response with `token_type=DPoP` require a different presentation from Bearer?
8. Why can an mTLS-bound token still require certificate verification even when token type metadata is Bearer?
9. What happens if middleware lowercases the entire Authorization header?
10. Why cannot token type, audience, scope, and object-level permissions replace one another?

## 19. Takeaways

**Token type** specifies **how an access token must be used and verified**, not whether it is encoded as opaque or JWT, and not whether it is an access token or refresh token in the sense of credential purpose.

In an **OAuth 2.0 token response**, `token_type` is a **required** field under RFC 6749. In an **RFC 7662 introspection response**, `token_type` is an **optional** field; the Resource Server must define an explicit contract for missing or unsupported cases. `Bearer` is the common mechanism, while sender-constrained tokens such as DPoP or mTLS require proof of key/certificate possession per profile, and **must never be downgraded to plain bearer**.

With opaque access tokens, the RS must verify via a **trusted AS**, checking `active`, issuer, audience, scope, lifetime, and permissions on individual resources. Token type does not replace revocation, caching, authorization policies, or safe handling when introspection is unavailable.

### Standard reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Section 5.1 specifies `token_type` in access token responses.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer mechanism, headers, and errors at RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): optional `token_type` in introspection responses, `token_type_hint` in requests.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and `token_type_hint`.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained access tokens via mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP token type, proofs, and key binding.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens by resource/audience.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens and how RS verifies claims.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): access token security recommendations.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): purpose of ID tokens in OpenID Connect authentication.
