# Structural Differences

> **Chapter:** Opaque and JWT  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Goal:** Understand the opaque access token mechanism in OAuth 2.0, distinguish it from JWT, and know why **token structure** affects how the Resource Server verifies validity, checks scope, audience, expiration, revocation, caching, and fault tolerance.

## 1. Both are access tokens, but their representations differ

In OAuth 2.0, an **access token** is a value the Client sends to the **Resource Server (RS)** when it wants to access a protected resource. The **Authorization Server (AS)** issues the token to the Client according to a defined flow and policy. OAuth 2.0 does not mandate that all access tokens share the same format.

Two common choices:

- **Opaque access token:** a value whose **internal structure the RS must not interpret on its own** to deduce identity, scope, audience, or expiration time. The RS obtains validity status and metadata from a trusted source, typically the AS's **OAuth 2.0 Token Introspection**.
- **JWT access token:** a token that uses **JSON Web Token (JWT)** to hold a set of JSON **claims** (information/assertions). When a JWT is signed as a **JSON Web Signature (JWS)**, the RS can decode it to read the header and payload, then verify the signature/MAC and check the relevant conditions.

Both opaque tokens and JWTs **can be bearer tokens**: anyone holding a valid token can use it within the permitted scope, unless the token is also bound to the sender by another mechanism. **Bearer** describes the usage method; **opaque/JWT** describes the format or usage contract.

String examples (only to illustrate the shape, not real usable tokens):

~~~text
Opaque access token:
nA7k4Qp8M2r9V6t3X1w5Z0u

JWT ký dạng JWS Compact Serialization:
base64url(header).base64url(payload).base64url(signature)
~~~

With an opaque token, the RS cannot read scope or expiration directly from the string. With JWS compact, the three components have a defined structure, but **being able to read the payload does not mean the payload is trustworthy**.

## 2. Opaque token structure: a non-self-describing value

### 2.1. “Opaque” is a contract for the RS

A common implementation generates a random value using a cryptographically secure random number generator. That string represents a record or state recognized by the AS.

Example access token issuance response:

~~~json
{
  "access_token": "R4b9pK2tJ8xQ3nV5sD7wL0mZ6hF1cY",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

In this response:

- **access_token** is the value the Client places in the Authorization header when calling the API.
- **token_type** describes how it is used, for example Bearer. It does not specify that the token must be a JWT.
- **expires_in** is the lifetime communicated to the Client at issuance, not information the RS can check simply by reading the opaque token.
- **scope** describes the permissions granted to the Client in the response. The RS needs to check the scope of the token in use through a trusted information source.

**There is no single universal internal structure** for all opaque access tokens. It is not required to be a specific number of characters long, not required to be Base64url, and not required to be a string without dots. In one system, the AS may store state with a lookup key; in another system, the AS may handle it internally in its own way. “Opaque” only asserts that the RS **does not derive permissions from parsing the string's contents itself**.

Therefore, one cannot rely on length, delimiters, or the first few characters to classify a token with certainty. The RS should know the format and verification mechanism from the **contract with the AS**, issuer configuration, and API policy.

### 2.2. Metadata resides at a trusted information source

If using introspection per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), the RS sends the token to the AS via a protected endpoint. Illustrative example (credentials are placeholders):

~~~http
POST /introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=R4b9pK2tJ8xQ3nV5sD7wL0mZ6hF1cY&token_type_hint=access_token
~~~

The AS may respond:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893456000
}
~~~

Where:

| Attribute | Meaning in the RS context |
|---|---|
| **active** | The AS confirms the token is active according to introspection logic and context |
| **sub** | The subject bound to the token, if provided by the AS |
| **client_id** | The OAuth Client bound to the token |
| **scope** | The granted scopes, if provided by the AS |
| **aud** | The intended Resource Server or audience, if provided by the AS |
| **iss** | The issuer, if provided by the AS |
| **exp** | The expiration time in NumericDate format, if provided by the AS |

In RFC 7662, **active** is the required field of the response; metadata such as scope, aud, iss, and exp may be **optional**. If the RS requires information that is absent from the response, it must have a trustworthy alternative binding or deny access per policy, rather than granting permission by default.

The RS must only trust responses coming from a configured and appropriately protected endpoint, after authenticating the connection and verifying that it is permitted to introspect. From the original opaque string alone, the RS cannot conclude on its own whether the token is still valid, has the right audience, or has been revoked.

### 2.3. What opaque structure does not guarantee

- **Does not prevent theft on its own:** an exposed opaque bearer token can still be replayed.
- **Does not prove unpredictability on its own:** the AS must still issue tokens with sufficiently strong entropy or an equivalent anti-forgery mechanism.
- **Does not mean encrypted:** an opaque string may just be random data; “not understandable” does not mean “encrypted with a specific algorithm”.
- **Does not guarantee immediate revocation at every RS:** introspection results may be cached and slow to update.
- **Does not guarantee a single storage method:** the AS can manage state in many ways; the RS must not rely on such internal assumptions.

## 3. JWT structure: claims packaged according to JOSE standards

JWT is defined in [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519). The main content of a JWT is a set of JSON **claims**. A JWT can be protected using **JWS** (signing/MAC) or **JWE** (encryption); in this lesson, the common case to compare is a **JWT access token in JWS compact format**.

### 3.1. A JWS compact JWT typically has three parts

~~~text
     1. Header                2. Payload                3. Signature
         │                        │                           │
         ▼                        ▼                           ▼
  base64url(header)   .   base64url(claims)   .   base64url(signature)
~~~

The parts are separated by dots. Base64url is a way of representing data as characters suitable for transport; **Base64url does not provide confidentiality**.

**Part 1: JOSE protected header**

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "auth-key-2027-01"
}
~~~

Meaning:

- **alg**: the algorithm protecting the data, for example RS256 is RSA signature with SHA-256.
- **typ**: token type label; the value **at+jwt** is typically associated with a JWT access token under the [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068) profile.
- **kid**: key identifier hint for the RS to select a key from its list of **trusted keys**.

Even if the header looks valid, the RS **must not blindly trust alg, kid, or a key retrieval URL**. There must be an allowed algorithm set, issuer configuration, and a trusted key source. Only accept signatures valid under a key configured for the proper purpose.

**Part 2: payload containing claims**

~~~json
{
  "iss": "https://auth.example.vn",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iat": 1893455100,
  "exp": 1893456000,
  "jti": "token-instance-71",
  "client_id": "order-web",
  "scope": "orders:read"
}
~~~

This is illustrative JSON *before Base64url-encoding*. Upon receiving a JWS JWT string, anyone possessing the token can decode the payload to read this JSON if the token is not encrypted.

| Claim | Function | Verification notes |
|---|---|---|
| **iss** (issuer) | Identifies the issuing party | Must match an issuer trusted by the RS |
| **sub** (subject) | The subject being described | Does not imply permission on all resources by default |
| **aud** (audience) | Identifies the intended recipient | Must contain the audience of the API handling the request |
| **exp** (expiration) | Expiration time | Must not be expired; a small clock skew may be considered |
| **nbf** (not before) | Earliest time the token is accepted | If present, must be checked |
| **iat** (issued at) | Issuance time | Does not replace the exp check |
| **jti** (JWT ID) | Identifier of a JWT token | Can support replay protection, investigation, or revocation tracking depending on the system |
| **scope** | Permissions granted per OAuth | Must check the requested operation; not a registered claim of RFC 7519 |
| **client_id** | Client bound to the access token | May be required by a JWT access token profile |

**A typical JWT does not necessarily contain all the claims in the table.** RFC 7519 allows many optional fields. When an application chooses a specific access token profile, such as RFC 9068, follow that profile's exact requirements for headers, claims, verification, and token type.

**Part 3: signature or MAC**

JWS compact protects data with a signature/MAC value computed over the encoded header and payload. Conceptual model:

~~~text
signing_input =
    BASE64URL(UTF8(protected_header))
    + "."
    + BASE64URL(payload_bytes)

signature = SIGN_OR_MAC(key, signing_input)

jws_compact = signing_input + "." + BASE64URL(signature)
~~~

The verifier at the RS uses a trusted JOSE library, allowed algorithms, and the appropriate key to check. **Do not implement signature algorithms yourself** by merely comparing string segments or Base64url-decoding.

A valid signature proves the content is protected by a trusted key and algorithm; **it does not prove the JWT is intended for this RS, is unexpired, has the right token type, or has sufficient permissions**. Those conditions must be checked next.

### 3.2. Signing and encryption serve two different purposes

A **JWS** JWT lets the recipient verify integrity and origin based on the signature/MAC; the header and payload are usually **readable**. Therefore, do not put passwords, secret keys, or unnecessary personal information into a JWS payload.

A JWT can be **encrypted** as a JWE per [RFC 7516](https://www.rfc-editor.org/rfc/rfc7516). The JWE compact format has **five parts**:

~~~text
BASE64URL(Protected Header)
  .
BASE64URL(Encrypted Key)
  .
BASE64URL(Initialization Vector)
  .
BASE64URL(Ciphertext)
  .
BASE64URL(Authentication Tag)
~~~

JWE protects content confidentiality under an appropriate encryption mechanism and requires decryption keys, checking the integrity tag, and JOSE policy. An architecture may nest a signed JWT inside an encrypted object if both signature protection and confidentiality are needed.

**Do not conclude that “a JWT always has exactly three parts”.** Three parts is the common **JWS compact** structure; five parts is the **JWE compact** structure. An opaque string can also contain dots, so merely counting dots is not a reliable way to identify a token.

## 4. Direct structural comparison

| Aspect | Opaque access token | Common JWS JWT access token |
|---|---|---|
| Structure the RS is allowed to read | No standard payload format for the RS to interpret on its own | JOSE header + JSON claims payload + signature/MAC |
| Common appearance | A reference or random string | Three Base64url parts separated by dots |
| Where trusted metadata lives | AS/state store and introspection | Claims protected by signature/MAC after RS verification |
| How the RS verifies | Queries a trusted state system, optionally with cache | Verifies signature/MAC and claims using trusted keys |
| Information visible from the string | Cannot deduce permissions or state under the opaque contract | Can read header/payload of an unencrypted JWS |
| Ability to modify content | AS manages state, depending on implementation | Cannot alter claims while keeping a valid signature without the signing key |
| Scope/audience | Introspection metadata or equivalent trusted source | May be present in claims, then must be verified and policy applied |
| Expiration | RS obtains from trusted state/metadata | May have exp, nbf, iat; RS checks time |
| Token size | Usually short if a random reference token | Usually longer due to header, claims, signature |
| Offline check capability | Limited without local trusted state | Possible if verification keys and suitable policy are already available |
| Revocation before exp | AS changes state; cache may delay recognition | Self-verification typically still accepts until exp, unless an additional state mechanism exists |
| Can be a bearer token | Yes | Yes |

**Limitation of the table:** This is a comparison of two common architectures to understand *structure*. An RS may check a JWT via introspection; an opaque system may have a local state store. Structure alone does not determine the entire network flow or final security level.

## 5. Why does structure lead to different verification flows?

~~~mermaid
flowchart TB
    C["Client gửi access token"] --> RS["Resource Server"]
    RS --> T{"Kiểu token theo cấu hình và hợp đồng?"}
    T -->|"Opaque"| I["Lấy dữ liệu từ introspection hoặc kho trạng thái tin cậy"]
    I --> A["Nhận active và metadata đã xác minh"]
    T -->|"JWT JWS"| J["Kiểm tra chữ ký/MAC với khóa tin cậy"]
    J --> P["Kiểm tra issuer, audience, exp, scope và loại token"]
    A --> D{"Đủ điều kiện và quyền?"}
    P --> D
    D -->|"Có"| OK["Cho xử lý nghiệp vụ và quyền trên tài nguyên"]
    D -->|"Không"| NO["Từ chối request"]
~~~

### 5.1. With an opaque token

1. The Client sends **Authorization: Bearer** with the opaque token to **orders-api**.
2. The RS checks whether there is a **valid verified introspection result** in the cache.
3. If no suitable data is available, the RS calls the AS endpoint using the RS's credentials over a protected connection.
4. The RS checks **active**, expiration, audience, scope, and required constraints.
5. The RS checks permissions on each requested resource, such as whether the user can read order 123.

The RS **has no standard signature and claims structure in the opaque string** to self-verify as with JWS JWTs. In return, the AS can maintain and change token state centrally.

### 5.2. With a JWS JWT

1. The Client sends **Authorization: Bearer** with the JWT access token to **orders-api**.
2. The RS identifies a trusted issuer and uses the appropriate configuration to locate the verification key, typically via a preconfigured **JWKS**.
3. The RS verifies the signature/MAC using an **allowed algorithm**, not simply trusting the alg value from the header.
4. The RS checks the claims and token policy: **iss, aud, exp, nbf, typ/profile**, along with other requirements.
5. The RS checks scope and business permissions before processing the resource.

A JWS JWT **can** have its signature/claims verified locally by the RS when trusted keys are available. However, a valid signature **does not tell whether the AS has revoked the token after issuance**, unless the system has an additional state mechanism.

## 6. How is the same access permission represented?

Suppose Client **order-web** is issued a token to **read orders** of **user-42**, only at **orders-api**, with a 15-minute lifetime.

**Case A — opaque token**

The Client receives from the AS:

~~~json
{
  "access_token": "nQ8s3X2a9K1w6P4r7Y0z",
  "token_type": "Bearer",
  "expires_in": 900
}
~~~

The token string **does not contain a standard payload that the RS reads to learn permissions**. The RS calls introspection and receives:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "order-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

**Case B — JWS JWT access token**

A payload created and signed by the AS might be:

~~~json
{
  "iss": "https://auth.example.vn",
  "sub": "user-42",
  "client_id": "order-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Illustrative header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "key-1"
}
~~~

The AS signs the token and sends it in JWS compact format. After verifying JOSE protection and claims, the RS knows the token is intended for **orders-api**, has scope **orders:read**, and whether it has expired.

In **both** cases, **POST /orders** requiring scope **orders:write** must be rejected. Sending a token intended for **orders-api** to **payments-api** must also be rejected if the audience does not match, even if the token is active or the signature is valid. For **GET /orders/777**, the RS must also check whether **user-42** is authorized to read order 777.

### Where is expiration represented?

With an opaque token, **expires_in** may appear in the issuance response to the Client, while the RS must rely on a trusted state verification source. With a JWT, **exp** may reside in the signed payload and the RS compares it against the clock after verification. The **exp, iat, nbf** values use **NumericDate** (numeric time per RFC 7519), not arbitrary date-formatted strings.

The example number 1893456000 only illustrates a Unix timestamp; it does not mean a real system token is still valid.

## 7. Consequences for performance, revocation, and failures

### 7.1. Token length differs from verification cost

An opaque reference token is usually short, which can reduce Authorization header size. In return, each **cache miss** may require I/O to introspection or a state store. A JWS JWT is usually longer because it contains a header, claims, and signature, but the RS can verify it locally with keys it already holds.

For example, a system receiving 1,000 requests/second:

- If the opaque RS introspects **every request**, the verification system may have to serve nearly 1,000 checks/second.
- If most requests repeat the same tokens and have an appropriate cache TTL, the number of introspections can drop sharply.
- If every request has a new token, caching offers little benefit; centralized checking cost remains high.
- With JWS JWT, the work shifts to verifying signatures and claims at the RS, plus the cost of fetching/storing keys and checking state if the architecture requires it.

This is a cost-model example, not an actual measurement or absolute speed comparison. One must verify p95/p99 latency, AS load, cache hit/miss, token size, and key lifecycle.

### 7.2. Token revocation

**Opaque:** The AS can mark a token inactive. However, if the RS has just cached **active = true** for 60 seconds, it may keep using the stale state after the token is revoked. To block quickly, one must shorten the TTL, ensure an invalidation mechanism, or re-verify on sensitive operations.

**JWS JWT:** A signed JWT payload does not automatically change when a user loses permissions. A self-verifying RS may continue accepting the token under the old claims until **exp**, unless using a blocklist, state check, or another technique. Such mechanisms reintroduce state dependency, so practical constraints must be weighed.

Token structure does not replace designing for **maximum revocation latency**, checking audience/scope, and enforcing business permissions.

### 7.3. What if the AS is unavailable?

**Opaque:** If there is no unexpired trusted cache and the RS cannot introspect, the RS **cannot verify** the token. The safe policy is **fail closed**, denying access and surfacing an appropriate temporary infrastructure error; a timeout should not be treated as proof that the token was invalid.

**JWS JWT:** The RS can continue verifying locally when it already has suitable trusted keys. However, if it needs to update keys from JWKS or query a revocation service, it still faces connectivity and consistency risks. Timeouts, a key rotation plan, and a policy for losing the key source are needed.

### 7.4. Structure and information disclosure risk

A JWS JWT payload is usually easy to read, so secrets or unnecessary sensitive data should not be put into claims. Conversely, the RS not being able to read an opaque payload **does not protect a bearer token from theft**. For both, use TLS and do not write raw access tokens into logs. If tracing is needed, use a protected correlation identifier instead of printing the entire token.

## 8. Structural misconceptions to avoid

| Misconception | Correct understanding |
|---|---|
| “Opaque tokens are definitely encrypted” | Opaque is a non-self-interpreting contract for the RS; it implies no encryption algorithm. |
| “JWT is Base64url-encoded so others cannot read it” | Base64url is encoding; a JWS payload is usually readable. |
| “A JWT always has three parts” | JWS compact usually has three parts; JWE compact has five parts. |
| “Dots in a token string are enough to prove it is a JWT” | No. You must know the format contract, issuer, token type, and verification method. |
| “Reading scope = admin means having admin rights” | Only meaningful after verifying the signature and all constraints; admin rights also depend on policy. |
| “Having a valid JWT signature guarantees access to every API” | Must check issuer, audience, expiry, token type, scope, and resource permissions. |
| “Revoking an opaque token makes every RS block it immediately” | Caching and state synchronization can delay blocking. |
| “Offline-verified JWTs never depend on the AS” | Key updates or state lookups may still require the AS or another service. |
| “A bearer token is a JWT” | Bearer describes how the token is presented; either opaque or JWT format can use Bearer. |
| “An ID token is also a JWT so it can be used as an access token” | OpenID Connect ID tokens and access tokens serve different purposes; the RS must check the proper profile and audience. |

## 9. Correct verification workflow by structure

### 9.1. For JWS JWT

~~~text
Nhận access token
    │
    ▼
Biết trước issuer và profile token được cho phép?
    ├─ Không → Từ chối
    └─ Có
         │
         ▼
Parse đúng định dạng, có giới hạn kích thước?
    ├─ Không → Từ chối
    └─ Có
         │
         ▼
Chọn khóa tin cậy và thuật toán được cấu hình cho phép
    ├─ Không hợp lệ → Từ chối
    └─ Hợp lệ
         │
         ▼
Xác minh chữ ký/MAC bằng thư viện JOSE
    ├─ Không hợp lệ → Từ chối
    └─ Hợp lệ
         │
         ▼
Kiểm tra iss, aud, exp, nbf, typ/profile, scope
    ├─ Không phù hợp → Từ chối
    └─ Phù hợp → Kiểm tra quyền trên tài nguyên rồi mới xử lý
~~~

**Simply Base64url-decoding is not JWT verification.** Use a vetted JOSE library; enforce an allowed algorithm list; do not accept the “none” algorithm as declared by the token, do not fetch keys from arbitrary URLs in an untrusted header, and do not mix up keys and profiles across JWT types. See also [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725).

### 9.2. For opaque tokens

~~~text
Nhận access token
    │
    ▼
Xác định AS được tin cậy từ cấu hình
    │
    ▼
Có cache metadata còn hạn cho đúng token và đúng ngữ cảnh?
    ├─ Có → Dùng metadata đã xác minh
    └─ Không → Gọi introspection được bảo vệ
                    ├─ Lỗi hạ tầng → Fail closed
                    └─ Có kết quả
                         │
                         ▼
Kiểm tra active, exp, aud, scope và các ràng buộc
    ├─ Không phù hợp → Từ chối
    └─ Phù hợp → Kiểm tra quyền trên tài nguyên rồi mới xử lý
~~~

If the introspection response does not contain audience or expiration required by policy, the RS must reject or have a trusted alternative verification mechanism; do not treat missing data as permitted. Cache keys must be bound to the token **and verification context**, TTL must not exceed safe limits, and plaintext bearer token values must not be stored in unprotected locations.

### 9.3. An illustrative configuration

~~~yaml
resource_server:
  expected_issuer: "https://auth.example.vn"
  expected_audience: "orders-api"
  token_format: "jwt"     # Hoặc "opaque", theo hợp đồng với AS
  required_scope: "orders:read"

  jwt:
    allowed_algorithms: ["RS256"]
    trusted_jwks_uri: "https://auth.example.vn/.well-known/jwks.json"

  opaque:
    introspection_uri: "https://auth.example.vn/introspect"
    # Xác thực RS qua secret/certificate bảo vệ theo cơ chế AS.
~~~

This is **not** standard syntax for any specific framework; it only illustrates that the RS must be explicitly configured with which tokens are accepted and the corresponding verification method. Do not choose the verification branch via a dot-counting trick in the token without first identifying the issuer, profile, and policy.

## 10. Practical scenario

A company has **orders-api** and **payments-api**. Both APIs accept bearer access tokens issued by one AS. The AS is migrating some Clients from opaque to JWS JWT to reduce introspection calls.

**Before migration, with opaque tokens:**

- The RS looks up state and metadata via the AS.
- When an account is locked, the AS can mark the token inactive.
- A cache at the RS with a 30-second TTL may continue allowing requests during the remaining time, even though the AS has revoked it.

**After migration, with JWS JWTs:**

- The RS reads and verifies signatures/claims against the trusted issuer and keys.
- There are no longer introspection calls on every cache miss when applying the local verification model.
- A signed JWT may retain old claims until **exp**; early revocation requires adding state checks or accepting a shorter lifetime.
- The APIs must still check **audience**. A JWT intended for orders-api must not be accepted at payments-api just because the signature is valid.

The design team cannot conclude that JWT is “more secure” just because it is signed, or that opaque is “more secure” just because the payload cannot be read. They must define targets for **revocation**, **response time**, **availability when the AS fails**, **claim confidentiality**, and **how permissions are separated across APIs**.

## 11. Self-check questions

1. Why does an opaque token have no structure that the RS is entitled to interpret on its own? Is this the same as “must be encrypted”?
2. What are the three components of a **JWS compact** JWT? Which parts can be read without a key?
3. When does a JWT have **five components**? Distinguish between signature/MAC and encryption.
4. Why does being able to decode the payload or seeing alg as RS256 not prove a token is valid?
5. If a token has the right scope but the wrong API audience, what must the RS do?
6. Why can a JWS JWT be verified locally while an opaque token usually requires introspection or a state store?
7. How do JWT and opaque structures affect token revocation latency and cache policy?
8. If the AS is unavailable, how do the verification dependency differences manifest?

**Key takeaway:** An **opaque token** carries a value that the Resource Server must check against a trusted state source; a **JWT** carries claims in a JSON structure protected by JWS or JWE. Structural differences determine **how the RS retrieves metadata and verifies trustworthiness**, but do not replace checking expiration, audience, scope, resource permissions, and safe error handling.

## Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): defines access tokens and roles in OAuth 2.0.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token checking endpoint and metadata.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT concepts, claims, and NumericDate.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): three JWS compact components and signature/MAC verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): five JWE compact components and content encryption.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): specific structure and rules of JWT access tokens.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security considerations when verifying JWTs.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer tokens independent of opaque/JWT format.
