# Signature field in the Authorization header for HMAC HTTP request authentication

> **Chapter:** Authorization header  
> **Topic:** Signature field  
> **Scope:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — Designing HTTP request authentication with HMAC using a shared secret and a canonical request containing method, URI, signed headers, and/or body. This lesson focuses on the **signature field inside Authorization**, syntax validation, key selection, and signature comparison; while also connecting anti-replay timestamp/nonce, key rotation, proxies/gateways, and the authentication–authorization boundary.

## 1. Which part of HTTP is the "Signature field"?

When a client sends an HTTP request with HMAC, it needs to transmit the **HMAC tag** to the receiver. The tag is binary bytes (full HMAC-SHA-256 is **32 bytes**), whereas HTTP `Authorization` is a text-syntax field.

In many APIs, the data is packaged into `Authorization` as an **authentication scheme** with parameters. This lesson defines an illustrative contract:

~~~http
POST /v1/orders?mode=commit HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
Authorization: HMAC-SHA256 client_id="merchant-17", key_id="k-2026-11", signature="<base64url-tag>"

{"orderId":"o-123","amount":150000}
~~~

In the `Authorization` line:

- `HMAC-SHA256` is the **authentication scheme defined by this application**, not a standard scheme understood by every server/browser.
- `client_id="merchant-17"` declares the client identifier; initially **untrusted**.
- `key_id="k-2026-11"` specifies the credential record for looking up the shared secret; **does not contain the secret**.
- `signature="..."` is the **signature parameter**, carrying **unpadded Base64URL** of the 32-byte HMAC-SHA-256 tag; a valid value must be **43 characters** long.

**Important:** This lesson is about the **`signature` parameter inside `Authorization` of a custom scheme**, **not** the HTTP `Signature: ...` field under RFC 9421 or an OAuth `Bearer ...` token. Those protocols have their own formats, signing scope, and verification mechanisms.

### 1.1. The Authorization header does not equate to an authorization result

The field name `Authorization` is a historical term in HTTP: it **carries credentials** for the server to authenticate the request. It **does not self-prove** that the client has permission to call an endpoint, read payments, or modify another tenant's resource.

~~~text
Authorization request field
        |
        v
  Parse credential syntax
        |
        v
  Look up shared secret by verified binding
        |
        v
  Rebuild canonical HTTP request
        |
        v
  Verify HMAC tag / timestamp / nonce
        |
        v
  Authenticated principal: merchant-17
        |
        v
  Authorization: may merchant-17 perform action on resource X?
~~~

A request with a valid `signature` can still **be rejected with 403** due to insufficient business permissions. At the same time, a well-formatted `Authorization` with a wrong tag never produces an authenticated principal.

### 1.2. Learning objectives

After this lesson, the learner can:

1. Distinguish the `Authorization` field, auth-scheme, `signature` auth-param, raw HMAC tag bytes, and RFC 9421 HTTP `Signature`/`Signature-Input`.
2. Describe how to transmit client ID, key ID, and tag in **a single** `Authorization` credential; avoid confusing a credential identifier with a shared secret.
3. Design unambiguous grammar controlling duplicate headers, duplicate params, OWS, quoted strings, and canonical Base64URL.
4. Pin the algorithm, signature format, MAC length, and signed HTTP components; prevent attackers from choosing weak algorithms.
5. Verify HMAC using Java 17 `Mac.getInstance("HmacSHA256")` and `MessageDigest.isEqual` after decoding exactly **32 bytes**.
6. Bind method, raw target, Content-Type, client/key IDs, timestamp, nonce, and raw body digest into the canonical request.
7. Analyze bugs when gateways/proxies rewrite headers/paths/bodies, differences between `Authorization` and `Proxy-Authorization`, and logging/caching risks.
8. Combine freshness/nonce store, key rotation, principal isolation, and authorization, then write negative tests/golden fixtures.

## 2. HTTP Authorization structure and the HMAC contract

### 2.1. Authorization is an HTTP field with its own grammar

`Authorization` is an HTTP request field carrying **credentials** for a protection space. The general grammar model in HTTP authentication takes the conceptual form:

~~~abnf
Authorization = credentials
credentials   = auth-scheme [ 1*SP ( token68 / #auth-param ) ]
auth-param    = token BWS "=" BWS ( token / quoted-string )
~~~

In `auth-param`, `token` is the parameter name; the value may be a token or quoted-string. HTTP auth-schemes and auth-param names are **case-insensitive under the general grammar**; **value** interpretation depends on the scheme definition. That extra whitespace or quoted-pairs may be permitted in certain positions by HTTP grammar **does not mean** applications may ignore disagreements between parsers.

This lesson's contract picks **a fixed subset of the syntax above**, so that a strict parser can be demonstrated instead of building a generic HTTP authentication framework:

~~~text
Authorization: HMAC-SHA256 client_id="<client>", key_id="<key>", signature="<tag>"
~~~

Note the **commas** between `auth-params`, not semicolons. `signature` is a value **inside quotes**; the quotes are not part of the tag when decoded.

**The parameters are not separate HTTP fields:** `client_id`, `key_id`, and `signature` are parts of **one** `Authorization` field. The contract requires **exactly three parameters**, in fixed order, with no unknown or repeated parameters.

### 2.2. The lesson's `hmac-authorization-v1` format

| Component | Illustrative rule |
|---|---|
| HTTP field name | `Authorization`, field name matched case-insensitively |
| Field occurrences | **Exactly one**, reject missing or duplicate |
| Scheme | `HMAC-SHA256`, auth-scheme matched case-insensitively |
| Auth params | Exactly `client_id`, `key_id`, `signature` in fixed order |
| Param names | Case-insensitive, while client/key values are **case-sensitive** |
| Whitespace | Exactly one SP after scheme and one SP after the two commas, per v1 subset |
| Quoted string | Enclosed in `"..."`; content follows a strict alphabet |
| Client ID | `[A-Za-z0-9_-]{1,64}`, not an email or bearer token |
| Key ID | `[A-Za-z0-9_-]{1,64}`; looked up together with client and audience |
| Signature text | `[A-Za-z0-9_-]{43}`, unpadded Base64URL |
| Raw tag bytes | **Exactly 32 bytes** full HMAC-SHA-256, never truncated |
| Canonicality | Decoding 32 bytes then no-pad Base64URL encoding must yield the **exact input string** |
| Duplicate auth-param | Reject even if both `signature` values are identical |
| Signature with `=` padding | Reject |
| Client-supplied `algorithm` param | Reject; algorithm is fixed in version |
| HTTP `Proxy-Authorization` | **Not** treated as origin API `Authorization` |
| Nonce/timestamp | Carried in separate `X-Nonce`/`X-Timestamp`, HMAC-signed |
| Format errors | Reject, never auto-fallback to Basic, Bearer, hex, or RFC 9421 |

**This is a versioned teaching protocol.** Real-world systems may use `Signature:` structured fields, `Authorization: HMAC <token68>`, or auth-params in a different order. Never drop the strict parser below into an API without verifying complete alignment with that API's documentation.

### 2.3. Why pick a strict subset instead of a “clever” parser?

A parser might accept strings that look “close enough”:

~~~text
Authorization: HMAC-SHA256 client_id=merchant-17, key_id=k1, signature=...
Authorization: HMAC-SHA256 signature="...", client_id="merchant-17", key_id="k1"
Authorization: HMAC-SHA256 client_id="merchant-17", key_id="k1", signature="...", signature="..."
Authorization: HMAC-SHA256 client_id="merchant-17", key_id="k1", signature="...", algorithm="none"
Authorization: HMAC-SHA256 client_id="merchant-17", key_id="k1", signature="..." ,foo="x"
~~~

Even though certain whitespace/parameter ordering styles might be valid generic HTTP syntax, **the v1 contract accepts only one serialization**, making testing and gateway handling straightforwardly consistent. In particular, never use **“first wins”** or **“last wins”** when `signature`, `client_id`, or `key_id` is repeated.

Remember that an **HTTP parser** enforces framing and basic checks before the application sees the field value. The parser in the example does not replace a dedicated HTTP/1.1/2 parser; the HTTP adapter must sufficiently verify **occurrences of Authorization** before selecting a value.

## 3. Signature field inside Authorization: a tag, not a secret

### 3.1. From raw HMAC to signature text

HMAC-SHA-256 operates on byte arrays:

\[
\mathrm{tag}=\mathrm{HMAC\text{-}SHA256}(K,\mathrm{canonicalBytes})
\]

With full HMAC-SHA-256:

~~~text
HMAC output:             32 bytes = 256 bits
Base64URL no-padding:    43 ASCII characters
Standard Base64 padded:  44 characters
Hex lowercase:           64 characters
~~~

`Base64URL` and `hex` are simply two encodings of **the same tag** and do not change cryptographic strength. In this contract, the client must place **43 characters of unpadded Base64URL** into the `signature` parameter; the receiver does not guess the encoding.

Base64URL differs from standard Base64 in two characters: `+`→`-` and `/`→`_`. Padding `=` may appear in regular Base64, but is forbidden under this contract.

### 3.2. Strict decoding and canonical representation

The receiver must:

1. Extract **one** `signature` from the parsed `Authorization` credential.
2. Check the alphabet `[A-Za-z0-9_-]`, exactly **43 characters**.
3. Use a URL-safe decoder to obtain a byte array, rejecting on decoding failure.
4. Require the result to be **32 bytes**.
5. Re-encode with URL-safe no-padding; reject if not **strictly equal** to the input string.
6. Recompute the expected tag from the canonical request and the right shared secret.
7. Compare the two **raw 32-byte arrays** using an appropriate primitive, never an early-exit text comparison.

For 32 bytes, the last Base64URL character carries **two unused pad bits**, which must be 0 in canonical encoding. Some decoders ignore these bits, allowing **two distinct signature texts to decode to the same tag**. Round-tripping eliminates noncanonical representations so that logs/validators/gateways cannot disagree.

~~~java
byte[] received = Base64.getUrlDecoder().decode(signatureText);
if (received.length != 32) reject();

String canonical = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(received);
if (!canonical.equals(signatureText)) reject();

byte[] expected = mac.doFinal(canonicalRequestBytes);
boolean matches = MessageDigest.isEqual(expected, received);
~~~

**Do not** replace `MessageDigest.isEqual` with `String.equals` on signature text as the cryptographic verification step. Especially avoid byte comparisons that break on the first mismatch; that can introduce timing side channels depending on matching prefixes of the expected tag. Proper tag comparison **does not make the entire pipeline** constant-time: parsing, key lookup, body hashing, nonce store, and authorization still have varying timings.

### 3.3. The signature param must hold a **tag**, not a secret

Mistaken packaging styles:

~~~http
Authorization: HMAC-SHA256 client_id="merchant-17", key_id="secret-value", signature="..."
Authorization: HMAC-SHA256 client_id="merchant-17", key_id="k1", signature="my-password"
Authorization: HMAC-SHA256 client_id="merchant-17", key_id="k1", signature="<raw-binary-bytes>"
~~~

`key_id` is a public ID used to **look up the secret stored in the server/key store**, not the secret itself. Signature is a **derived tag** from the secret and request, not a secret sent for the server to look up. The shared secret stays strictly inside the sender/secure key store and is never placed in URLs, headers, or body.

Even when `Authorization` holds only a derived tag, it remains a **credential-bearing field**, useful for replay if timestamp/nonce protections are incomplete. Use TLS, log redaction, bounded retention, and never expose signatures in errors.

## 4. Distinguishing easily confused HTTP signing schemes

### 4.1. Custom HMAC Authorization vs RFC 9421

| Approach | Example wire representation | Key takeaway |
|---|---|---|
| **Custom `Authorization` HMAC** in this lesson | `Authorization: HMAC-SHA256 client_id="...", key_id="...", signature="..."` | Signature is an **auth-param** inside one field; grammar is API-defined |
| HTTP Message Signatures per **RFC 9421** | `Signature-Input: sig1=...` and `Signature: sig1=:...:` | Uses Structured Fields, signature base, covered components; **not identical** to custom scheme |
| Bearer token | `Authorization: Bearer <token>` | Token may represent a grant; not a raw per-request HMAC |
| Basic | `Authorization: Basic <token68>` | User/password encoding; requires TLS; not an HMAC request signature |
| Proxy credentials | `Proxy-Authorization: ...` | Credentials for a proxy, not for the origin server |
| Another app's `X-Signature` | `X-Signature: <encoded MAC>` | Splits signature into a separate field, differing grammar/canonical contract |

**Do not “assume” RFC 9421 merely upon seeing the word `Signature`.** RFC 9421 defines how to build the signature base/parameters and express them in the two HTTP fields `Signature-Input` and `Signature`; it is a standard with different semantics. Implementing RFC 9421 requires following that standard rather than renaming headers in this demo.

### 4.2. Why is `Authorization` not a self-referential part of the canonical request?

Putting the **entire raw `Authorization` field** (including `signature`) into signed data:

~~~text
canonicalRequest = ... + Authorization(signature=???)
signature = HMAC(secret, canonicalRequest)
~~~

creates a **self-referential loop**. The v1 contract chooses to:

- **Exclude** the full raw `Authorization` field from canonical bytes.
- Put parsed **client ID** and **key ID** as two canonical request lines, so altering credential selectors changes the MAC/breaks lookup.
- Pin **scheme/algorithm/serialization** per `hmac-authorization-v1`; disallow arbitrary scheme/algorithm selection.
- Include timestamp, nonce, method, raw target, Content-Type, and raw body SHA-256 in the canonical request.

Thus the signature field sits outside the signed content, while critical metadata is cryptographically bound by the signature. Never let the application accept an extra unsigned field capable of altering business processing outside covered components.

### 4.3. Signature is not a request ID or nonce

| Field | Changes during a valid retry? | Purpose |
|---|---|---|
| `signature` | **Yes**: re-sign fresh canonical bytes | Proves integrity and secret possession |
| `X-Nonce` | **Yes**: fresh nonce per attempt | Prevents byte-for-byte/signed-request replay |
| `X-Timestamp` | **Yes**: timestamp of new attempt | Bounds request age |
| `client_id` | Usually no | Principal/tenant selector |
| `key_id` | May change on key rotation | Selects valid secret |
| `X-Idempotency-Key` if present | **Unchanged** for same logical operation | Avoids double side effects after timeout |

An HMAC signature **must not replace** a business idempotency key: two valid attempts of the same operation have different nonces/timestamps and thus yield different tags.

## 5. Canonical HTTP request: what does the signature protect?

The illustrative `hmac-authorization-v1` contract supports only `POST` to the `/v1/orders` path, with query `?mode=preview` or `?mode=commit`:

| Line | Component | Rule |
|---|---|---|
| 1 | Version | Literal `hmac-authorization-v1` |
| 2 | Audience | Literal `orders-api-production` |
| 3 | HTTP method | `POST`, exact method handled |
| 4 | Raw request-target | `/v1/orders?mode=commit`, restricted grammar, no auto-normalization |
| 5 | Content-Type | `application/json`, canonical lowercase/trimmed |
| 6 | Client ID | Parsed `client_id` value from Authorization |
| 7 | Key ID | Parsed `key_id` value from Authorization |
| 8 | Timestamp | `X-Timestamp`, canonical decimal Unix epoch seconds |
| 9 | Nonce | `X-Nonce`, 16 random bytes / unpadded Base64URL |
| 10 | Body digest | SHA-256 of raw request body bytes, lowercase hex |

Join lines with **LF (`\n`)**, no trailing LF, UTF-8 encoded. Use `Mac.getInstance("HmacSHA256")` with the secret belonging to the exact `(audience, client_id, key_id)`, then encode the 32-byte tag as unpadded Base64URL for the `signature` auth-param.

~~~text
hmac-authorization-v1
orders-api-production
POST
/v1/orders?mode=commit
application/json
merchant-17
k-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
<sha256-lowercase-hex-of-exact-body-bytes>
~~~

The last line is a **placeholder**; when actually signing, hash the exact request bytes after HTTP framing at the verification point, prior to any transform not permitted by the contract.

**Gateway note:** path/query can change if a reverse proxy strips prefixes, decodes percent escapes, or rewrites routes. The request body can change if a gateway decompresses/recompresses, JSON middleware re-serializes, or content coding diverges. If HMAC is computed over a different representation, the signature will mismatch—or worse, the business handler could process different content than what was verified. For simplicity, the demo requires **no request Content-Encoding**, exact `application/json`, and strict raw target grammar; a real HTTP adapter must enforce these constraints.

### 5.1. Binding key selection and preventing cross-tenant confusion

The receiver **must not** look up a key by `key_id` alone and trust any `client_id` presented by the client. Rather:

~~~text
1. Parse (client_id, key_id, signature) from Authorization.
2. Use (server-configured audience, client_id, key_id)
   as the lookup key in the trusted key store.
3. Key record confirms owner clientId/audience and valid state.
4. Check timestamp and canonical inputs.
5. Compute HMAC with the secret of that exact authorized record.
6. Compare expected 32-byte tag with received 32-byte tag.
7. Only after MAC matches, reserve nonce and establish principal from key record.
8. Authorize against actual action/resource/tenant.
~~~

**Never** iterate over all secrets and accept whichever matches; doing so causes cross-tenant identity confusion, position-dependent timing variance, and DoS. **Never** treat the client ID in Authorization as a trusted principal before HMAC succeeds.

### 5.2. Key rotation and algorithm policy

| Key state | Handling |
|---|---|
| `ACTIVE` | Allow verification per policy |
| `VERIFY_ONLY` | Allow verification during overlap before server-managed deadline |
| `REVOKED` | Reject even if raw HMAC tag is validly computed with the old key |
| Key does not belong to client/audience | Reject, never try another tenant's key |
| Key does not exist | Reject, never fall back to a shared secret |

When a client rotates from `key_id="old"` to `key_id="new"`, those are **two distinct secrets**. The receiver verifies only against the designated secret authorized to verify; never try multiple secrets “hoping one matches”. The nonce scope should stay stable by **(audience, authenticatedClientId, nonce)** if the replay policy enforces single-use nonces **across key rotation**.

### 5.3. Timestamp and nonce cannot be omitted

A valid MAC only proves the request was signed and unaltered. If an attacker copies `Authorization`, `X-Timestamp`, `X-Nonce`, method, raw target, and body verbatim, the HMAC tag **remains valid** during the time window.

Teaching policy:

~~~text
X-Timestamp = canonical Unix epoch seconds
freshness   = now - 300 <= timestamp <= now + 300
X-Nonce     = 16-byte CSPRNG, 22-char unpadded Base64URL
nonce scope = (audience, authenticatedClientId, canonicalNonce)
reserve     = atomic insert-if-absent AFTER MAC passes
nonce TTL   = >= 600 seconds + operational margin
example TTL = 660 seconds
~~~

With Redis, the equivalent `SET key 1 NX EX 660` creates the key and sets the TTL **in a single command**. `EX` is in **seconds**; `PX 660000` is in **milliseconds**. `PX 660` is only 0.66 seconds, far too short. If the store is required yet unavailable, **fail closed**. The TTL must cover the **entire span during which a timestamp can be accepted**, not merely ±300 seconds from the first request arrival.

Never reserve the nonce before checking MAC — an attacker could send fake `Authorization` headers and burn the legitimate client's nonces. In multi-node systems, the nonce store must provide **atomicity across all verifiers**; a `ConcurrentHashMap` inside one JVM is insufficient.

## 6. Parsing Authorization safely across the HTTP stack

### 6.1. Duplicate field occurrences

Dangerous scenario:

~~~http
Authorization: HMAC-SHA256 client_id="merchant-a", key_id="ka", signature="..."
authorization: HMAC-SHA256 client_id="merchant-b", key_id="kb", signature="..."
~~~

Both lines have **the same field name** because HTTP field names are case-insensitive. A proxy might take the first line while the backend takes the last or merges them. The contract requires **exactly one occurrence**, rejecting multiples even if the two values are identical. Never call `getHeader("Authorization")` assuming the library guaranteed no wire-level duplicates.

If a proxy merges values into a comma-separated string, the strict parser must reject rather than implicitly selecting the first credential. Commas **inside** one Authorization value serve to separate auth-params; a parser that understands **the exact grammar** is needed, rather than blindly calling `split(",")[0]` or treating everything between commas as separate credentials.

### 6.2. Quoted values, control characters, and OWS

The v1 contract accepts:

~~~http
Authorization: HMAC-SHA256 client_id="merchant-a", key_id="key-1", signature="ABC..."
~~~

It rejects:

~~~text
Authorization: HMAC-SHA256 client_id = "merchant-a", key_id="key-1", signature="..."
Authorization: HMAC-SHA256 client_id="merchant-a",key_id="key-1",signature="..."
Authorization: HMAC-SHA256 client_id="merchant-a", key_id="key-1", signature="..." ,signature="..."
Authorization: HMAC-SHA256 client_id="merchant-a", key_id="key-1", signature="..."\r\nX-Key-Id: attacker
~~~

Other spacing variations may be allowed by general HTTP grammar, yet **do not belong to the illustrative protocol subset**. The HTTP adapter must reject CR/LF, NUL, non-compliant obs-fold, and request smuggling right during parsing. The application layer still enforces length/ASCII bounds and applies a **full-match regex** to the field value after edge OWS handling per policy. Never try to parse/normalize a header string containing control characters.

**Never log raw Authorization.** This header can carry bearer tokens/Basic credentials on other routes and HMAC signatures on the current route. Structured logging must redact it, keeping the value out of traces, APM, exceptions, and error messages.

### 6.3. Reject algorithm confusion

The following values **are out of contract**:

~~~http
Authorization: Bearer eyJ...
Authorization: Basic dXNlcjpwYXNz
Authorization: HMAC-SHA1 client_id="...", key_id="...", signature="..."
Authorization: HMAC-SHA256 client_id="...", key_id="...", signature="...", algorithm="none"
~~~

Clients have no right to weaken the algorithm, send `HMAC-SHA1` or a truncated tag, and ask the server to try multiple algorithms. Switching to another signature algorithm requires defining a **new version**, key rotation policy, and new golden fixtures.

Never equate `Authorization: Signature ...` from another application with RFC 9421. The HTTP `Authorization` value must be interpreted per the **published** API scheme, not by name resemblance.

## 7. Gateway, proxy, cache, and logs: protecting the signature field across boundaries

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / WAF
    participant V as HMAC Verifier
    participant K as Key Store
    participant N as Shared Nonce Store
    participant A as Authorization
    C->>C: Canonical bytes, HMAC tag, signature auth-param
    C->>G: POST + Authorization + X-Timestamp + X-Nonce
    G->>V: Preserve signed method/target/headers/body
    V->>V: Check unique Authorization, strict parse, decode MAC
    V->>K: Lookup clientId/keyId/audience
    K-->>V: Allowed key record + secret
    V->>V: Validate freshness and full HMAC
    V->>N: Reserve nonce atomically
    N-->>V: Fresh nonce
    V->>A: Authenticated principal
    A->>A: Resource-level permission check
~~~

### 7.1. Cases to test end-to-end

| Altered component | Risk | Mitigation |
|---|---|---|
| Gateway strips `Authorization` | Receiver has no credentials | Reject; inspect forwarding config |
| Gateway moves `Authorization` to `Proxy-Authorization` | Origin API does not receive proper field | Do not treat the two fields as equivalent |
| Proxy rewrites `client_id/key_id` or changes **value** casing | Wrong lookup, MAC mismatch | Do not rewrite values; case-sensitive IDs |
| Proxy lowercases scheme/param names | HTTP scheme/param names are case-insensitive | Parser supports per contract, keeps values |
| CDN/proxy merges two `Authorization` fields | Multiplicity lost, auth ambiguity | Reject duplicates at edge and backend |
| Gateway normalizes path/query | Canonical target may change | Verify before rewrite or preserve trusted original bytes |
| Gateway auto-decompresses request body | Body digest changes | Preserve raw bytes/coding per contract |
| Gateway re-signs request under different credential | Principal boundary changes | Only with explicit trusted delegation design |
| Proxy cache returns response before verification | Bypasses auth/freshness/nonce | Never bypass authentication; proper cache policy |
| Logging `Authorization` or signature | Credential/tag leak, helps replay if controls weak | Redaction, minimal retention |
| Gateway verifies HMAC then adds `X-Verified-Client` | Client could spoof header | Strip Internet headers, trusted proxy–backend channel |

### 7.2. HTTP caching and Authorization

The presence of `Authorization` affects shared cache usage rules in HTTP. However, **do not rely solely on it** to protect sensitive responses: caching rules have exceptions based on cache directives, and deployments may have CDNs or custom caches that do not fully comply.

For responses containing private data, consider an appropriate policy such as `Cache-Control: private, no-store` and test real proxies/CDNs. Never let a response for merchant A be cached and served to merchant B prior to authentication/authorization. A properly signed request also does not ensure a cached response belongs to the requesting principal.

### 7.3. Proxy-Authorization is not Authorization

`Proxy-Authorization` provides credentials to a **proxy** in the HTTP proxy authentication model; `Authorization` sends credentials to the **origin server**. Never automatically copy one field to the other or use proxy credentials for business authentication. With forward/reverse proxies, explicitly test propagation and trust boundaries.

### 7.4. WWW-Authenticate and error responses

In the HTTP authentication framework, a `401 Unauthorized` response typically includes a corresponding `WWW-Authenticate` challenge. With a custom `HMAC-SHA256` scheme, if the system uses challenges, define syntax, realm, nonce/challenge semantics, and client SDK behavior clearly; **never assume a custom header in this example already has a standardized challenge flow**.

Public errors can be returned at the level of:

~~~text
400 Bad Request  -> malformed/ambiguous Authorization or HTTP header
401 Unauthorized -> invalid credential, key state, or MAC fail
403 Forbidden    -> authenticated but unauthorized for resource
503 Service Unavailable -> nonce store check required but backend store down
~~~

Exact status codes depend on the API contract. Never disclose `expectedHmac`, secrets, key existence, or differing byte positions. Avoid distinguishing errors too granularly to unauthenticated callers to reduce key enumeration/timing oracles.


## 8. Java 17: parsing signature in Authorization and verifying HMAC

The example below is written in **Java 17+**, using only the JDK. Its components:

1. `Authorization` carrying custom `HMAC-SHA256` auth-params `client_id`, `key_id`, and `signature`.
2. Parser enforcing exactly one field and strict structure, rejecting duplicates/extra parameters, control characters, padding, or wrong-alphabet tags.
3. `Base64.getUrlDecoder()` and unpadded re-encoding to confirm a **canonical signature**.
4. Simulated key store: exact `(audience, clientId, keyId)` lookup checking `ACTIVE/VERIFY_ONLY/REVOKED` states.
5. 10-line canonical request from method, raw target, Content-Type, parsed credentials, timestamp, nonce, and raw body SHA-256.
6. `Mac.getInstance("HmacSHA256")` and `MessageDigest.isEqual` over full 32-byte tags.
7. `Clock.fixed` for testing the ±300-second window; `ConcurrentHashMap.compute` nonce store illustrating atomic insert within **one JVM**.
8. Tests: valid/invalid auth-params, signature format, HMAC tampering, replay, key rotation, two clients with same nonce, concurrency, and authorization.

**This is only an HTTP authentication core demo.** It accepts a mocked `List<String> authorizationValues` already extracted by an HTTP adapter. It does not handle network framing, verify occurrences of all signed headers, real key vaults, distributed nonce stores, or business authorization.

### 8.1. `AuthorizationSignatureFieldDemo.java` source code

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AuthorizationSignatureFieldDemo {
    private static final String VERSION = "hmac-authorization-v1";
    private static final String AUDIENCE = "orders-api-production";
    private static final String ALGORITHM = "HmacSHA256";
    private static final long WINDOW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 660L;

    // CASE_INSENSITIVE applies only to scheme and param names;
    // captured values preserve exact casing for key lookup and MAC.
    private static final Pattern AUTH_GRAMMAR = Pattern.compile(
            "(?i:HMAC-SHA256) "
          + "(?i:client_id)=\"([A-Za-z0-9_-]{1,64})\", "
          + "(?i:key_id)=\"([A-Za-z0-9_-]{1,64})\", "
          + "(?i:signature)=\"([A-Za-z0-9_-]{43})\"");

    private AuthorizationSignatureFieldDemo() {}

    public record Request(
            String method, String rawTarget, String contentType,
            String timestamp, String nonce, byte[] rawBody) {
        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing raw body");
            }
            rawBody = rawBody.clone();
        }
        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public record Credential(
            String clientId, String keyId, String signature) {}

    public record KeyRef(
            String audience, String clientId, String keyId) {}

    public enum KeyState { ACTIVE, VERIFY_ONLY, REVOKED }

    public record KeyRecord(
            String audience, String clientId, String keyId,
            KeyState state, long verifyOnlyUntilEpochSeconds,
            byte[] sharedSecret) {
        public KeyRecord {
            if (sharedSecret == null || sharedSecret.length != 32) {
                throw new IllegalArgumentException(
                        "Demo key requires exactly 32 bytes");
            }
            sharedSecret = sharedSecret.clone();
        }
        @Override
        public byte[] sharedSecret() {
            return sharedSecret.clone();
        }
    }

    public record Principal(String clientId, String audience) {}

    public record NonceScope(
            String audience, String authenticatedClientId,
            String nonce) {}

    // DEMO ONLY: atomic within one JVM, not shared across replicas.
    // No background cleanup; production uses a store with real TTL.
    public static final class LocalNonceStore {
        private final ConcurrentHashMap<NonceScope, Long> expiries =
                new ConcurrentHashMap<>();

        public boolean reserve(
                NonceScope scope, long nowSeconds, long ttlSeconds) {
            if (scope == null || ttlSeconds <= 0) {
                throw new IllegalArgumentException("Bad nonce reserve");
            }
            AtomicBoolean inserted = new AtomicBoolean(false);
            expiries.compute(scope, (key, priorExpiry) -> {
                if (priorExpiry != null && priorExpiry > nowSeconds) {
                    return priorExpiry; // Replay, preserve existing expiry.
                }
                inserted.set(true);
                return Math.addExact(nowSeconds, ttlSeconds);
            });
            return inserted.get();
        }
    }

    // Only one Authorization occurrence; HTTP stack must preserve
    // multiplicity and must not merge two Authorization fields.
    public static Credential parseAuthorization(
            List<String> authorizationValues) {
        if (authorizationValues == null
                || authorizationValues.size() != 1) {
            throw new IllegalArgumentException(
                    "Exactly one Authorization field required");
        }
        String field = authorizationValues.get(0);
        if (field == null || field.length() > 300) {
            throw new IllegalArgumentException(
                    "Missing/oversized Authorization value");
        }
        // HTTP adapter is expected to have handled edge OWS.
        // Exact subset grammar, full match, never auto-trim content.
        Matcher m = AUTH_GRAMMAR.matcher(field);
        if (!m.matches()) {
            throw new IllegalArgumentException(
                    "Authorization does not match HMAC v1 grammar");
        }
        return new Credential(m.group(1), m.group(2), m.group(3));
    }

    private static String identifier(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Bad client/key ID");
        }
        return value;
    }

    public static String formatAuthorization(
            String clientId, String keyId, String signature) {
        identifier(clientId);
        identifier(keyId);
        // Validate before constructing Authorization header.
        decodeSignatureStrict(signature);
        return "HMAC-SHA256 client_id=\"" + clientId
                + "\", key_id=\"" + keyId
                + "\", signature=\"" + signature + "\"";
    }

    public static byte[] decodeSignatureStrict(String text) {
        if (text == null || !text.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException(
                    "Expected 43 Base64URL no-pad chars");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Malformed Base64URL signature", ex);
        }
        if (bytes.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException(
                    "Wrong length/non-canonical HMAC tag");
        }
        return bytes;
    }

    private static String signedNonce(String text) {
        // 16 random bytes -> 22 unpadded URL-safe chars.
        if (text == null || !text.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException("Bad nonce format");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Bad nonce", ex);
        }
        if (raw.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(raw).equals(text)) {
            throw new IllegalArgumentException("Non-canonical nonce");
        }
        return text;
    }

    public static String newNonce(SecureRandom rng) {
        byte[] random = new byte[16];
        rng.nextBytes(random);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(random);
    }

    private static long parseEpochSeconds(String text) {
        if (text == null || !text.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                    "Epoch timestamp must use canonical seconds");
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Epoch overflow", ex);
        }
    }

    private static boolean inWindow(String timestamp, long nowSeconds) {
        try {
            long delta = Math.subtractExact(
                    parseEpochSeconds(timestamp), nowSeconds);
            return delta >= -WINDOW_SECONDS
                    && delta <= WINDOW_SECONDS;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return false;
        }
    }

    private static String canonicalContentType(String value) {
        if (value == null || value.length() > 128
                || value.chars().anyMatch(
                        c -> (c < 0x20 && c != '\t') || c > 0x7E)) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        String canonical = value.trim().toLowerCase(Locale.ROOT);
        if (!"application/json".equals(canonical)) {
            throw new IllegalArgumentException(
                    "Unsupported Content-Type");
        }
        return canonical;
    }

    public static byte[] canonicalBytes(
            Request r, String clientId, String keyId)
            throws GeneralSecurityException {
        if (r == null || !"POST".equals(r.method())) {
            throw new IllegalArgumentException("Only POST supported");
        }
        if (r.rawTarget() == null || !r.rawTarget().matches(
                "/v1/orders\\?mode=(?:preview|commit)")) {
            throw new IllegalArgumentException("Unsupported raw target");
        }
        String client = identifier(clientId);
        String key = identifier(keyId);
        String time = r.timestamp();
        parseEpochSeconds(time); // Do not change unit or signed string.
        String nonce = signedNonce(r.nonce());
        byte[] rawBody = r.rawBody();
        if (rawBody.length > 64 * 1024) {
            throw new IllegalArgumentException("Raw body too large");
        }
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));
        String canonical = String.join("\n",
                VERSION, AUDIENCE, r.method(), r.rawTarget(),
                canonicalContentType(r.contentType()),
                client, key, time, nonce, bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeMac(
            byte[] secret, byte[] data)
            throws GeneralSecurityException {
        if (secret == null || secret.length == 0 || data == null) {
            throw new IllegalArgumentException("Bad HMAC input");
        }
        Mac engine = Mac.getInstance(ALGORITHM);
        engine.init(new SecretKeySpec(secret, ALGORITHM));
        return engine.doFinal(data);
    }

    public static String sign(Request r, KeyRecord key)
            throws GeneralSecurityException {
        byte[] tag = computeMac(
                key.sharedSecret(),
                canonicalBytes(r, key.clientId(), key.keyId()));
        String signature = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tag);
        return formatAuthorization(
                key.clientId(), key.keyId(), signature);
    }

    private static boolean keyMayVerify(
            KeyRecord key, Credential supplied, long nowSeconds) {
        if (key == null || key.state() == null
                || !AUDIENCE.equals(key.audience())
                || !key.clientId().equals(supplied.clientId())
                || !key.keyId().equals(supplied.keyId())) {
            return false;
        }
        return key.state() == KeyState.ACTIVE
                || (key.state() == KeyState.VERIFY_ONLY
                    && nowSeconds <= key.verifyOnlyUntilEpochSeconds());
    }

    // HTTP adapter already checked unique headers/timestamp/nonce and body coding.
    // Authenticated principal appears only after both MAC+nonce succeed.
    public static Principal authenticate(
            Request request, List<String> authorizationValues,
            Map<KeyRef, KeyRecord> keyStore,
            Clock clock, LocalNonceStore nonceStore)
            throws GeneralSecurityException {
        if (request == null || keyStore == null
                || clock == null || nonceStore == null) {
            return null;
        }
        final Credential credential;
        try {
            credential = parseAuthorization(authorizationValues);
        } catch (IllegalArgumentException badHeader) {
            return null;
        }
        KeyRef lookup = new KeyRef(
                AUDIENCE, credential.clientId(), credential.keyId());
        KeyRecord record = keyStore.get(lookup);
        long now = clock.instant().getEpochSecond();
        if (!keyMayVerify(record, credential, now)
                || !inWindow(request.timestamp(), now)) {
            return null;
        }

        final byte[] receivedTag;
        final byte[] expectedTag;
        try {
            receivedTag = decodeSignatureStrict(
                    credential.signature());
            expectedTag = computeMac(
                    record.sharedSecret(),
                    canonicalBytes(
                            request, credential.clientId(),
                            credential.keyId()));
        } catch (IllegalArgumentException badCanonicalInput) {
            return null;
        }
        if (!MessageDigest.isEqual(expectedTag, receivedTag)) {
            return null;
        }

        // Does not include keyId: nonce is scoped by principal/audience
        // and still blocks replay across key rotation.
        NonceScope nonceScope = new NonceScope(
                record.audience(), record.clientId(), request.nonce());
        if (!nonceStore.reserve(
                nonceScope, now, NONCE_TTL_SECONDS)) {
            return null;
        }
        return new Principal(record.clientId(), record.audience());
    }

    // Business authorization is a separate step; owner comes from DB.
    public static boolean mayReadOrder(
            Principal principal, String ownerFromTrustedDb) {
        return principal != null
                && principal.clientId().equals(ownerFromTrustedDb);
    }

    private static void require(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    private static void expectBadHeader(List<String> values) {
        boolean rejected = false;
        try {
            parseAuthorization(values);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        require(rejected, "Authorization must be rejected");
    }

    private static void knownAnswerHmac() throws Exception {
        // RFC 4231, Test Case 1: HMAC-SHA-256.
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0B);
        byte[] message = "Hi There"
                .getBytes(StandardCharsets.US_ASCII);
        String expectedHex =
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7";
        String actualHex = HexFormat.of().formatHex(
                computeMac(key, message));
        require(expectedHex.equals(actualHex),
                "RFC 4231 known-answer vector");
    }

    private static void concurrentReplayTest(
            Request request, String authorization,
            Map<KeyRef, KeyRecord> keyStore, Clock clock)
            throws Exception {
        int threads = 12;
        LocalNonceStore oneStore = new LocalNonceStore();
        ExecutorService executor = Executors.newFixedThreadPool(threads);
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Principal>> results = new ArrayList<>();
        try {
            for (int i = 0; i < threads; i++) {
                results.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return authenticate(
                            request, List.of(authorization),
                            keyStore, clock, oneStore);
                }));
            }
            require(ready.await(10, TimeUnit.SECONDS),
                    "Workers ready for nonce race");
            start.countDown();
            int accepted = 0;
            for (Future<Principal> f : results) {
                if (f.get() != null) accepted++;
            }
            require(accepted == 1,
                    "Only one request may reserve same nonce");
        } finally {
            start.countDown();
            executor.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        knownAnswerHmac();
        SecureRandom rng = new SecureRandom();
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"),
                ZoneOffset.UTC);
        long now = clock.instant().getEpochSecond();

        byte[] oldSecret = new byte[32];
        byte[] newSecret = new byte[32];
        byte[] otherSecret = new byte[32];
        rng.nextBytes(oldSecret);
        rng.nextBytes(newSecret);
        rng.nextBytes(otherSecret);

        KeyRecord oldKey = new KeyRecord(
                AUDIENCE, "merchant-17", "key-old",
                KeyState.VERIFY_ONLY, now + 120, oldSecret);
        KeyRecord newKey = new KeyRecord(
                AUDIENCE, "merchant-17", "key-new",
                KeyState.ACTIVE, 0L, newSecret);
        KeyRecord otherClient = new KeyRecord(
                AUDIENCE, "merchant-42", "key-other",
                KeyState.ACTIVE, 0L, otherSecret);
        Map<KeyRef, KeyRecord> keys = new HashMap<>();
        for (KeyRecord k : List.of(oldKey, newKey, otherClient)) {
            keys.put(
                    new KeyRef(k.audience(), k.clientId(), k.keyId()),
                    k);
        }

        byte[] body = "{\"orderId\":\"o-123\",\"amount\":150000}"
                .getBytes(StandardCharsets.UTF_8);
        Request request = new Request(
                "POST", "/v1/orders?mode=commit", "application/json",
                Long.toString(now), newNonce(rng), body);

        String authorization = sign(request, oldKey);
        Credential parsed = parseAuthorization(
                List.of(authorization));
        require(parsed.clientId().equals("merchant-17"),
                "Client parsed");
        require(parsed.keyId().equals("key-old"), "Key parsed");
        require(decodeSignatureStrict(parsed.signature()).length == 32,
                "Full 32-byte HMAC tag");

        // HTTP auth-scheme/parameter names are case-insensitive;
        // client/key/tag values remain preserved as-is.
        String variant = authorization
                .replace("HMAC-SHA256", "hmac-sha256")
                .replace("client_id=", "CLIENT_ID=")
                .replace("key_id=", "KEY_ID=")
                .replace("signature=", "SIGNATURE=");
        require(parseAuthorization(List.of(variant))
                .equals(parsed), "Case-insensitive scheme/param names");

        // Negative tests: duplicate, truncated, padded, extra params.
        expectBadHeader(List.of());
        expectBadHeader(List.of(authorization, authorization));
        expectBadHeader(List.of(authorization + ", foo=\"bar\""));
        expectBadHeader(List.of(
                authorization.replace("HMAC-SHA256", "Bearer")));
        expectBadHeader(List.of(
                authorization.replace("signature=\"", "signature=")));
        expectBadHeader(List.of(
                authorization.replace(
                        parsed.signature(), parsed.signature() + "=")));
        expectBadHeader(List.of(
                authorization.replace(
                        parsed.signature(),
                        parsed.signature().substring(0, 42))));
        expectBadHeader(List.of(
                authorization + "\r\nX-Key-Id: attacker"));

        LocalNonceStore nonces = new LocalNonceStore();
        Principal initial = authenticate(
                request, List.of(authorization), keys, clock, nonces);
        require(initial != null
                && "merchant-17".equals(initial.clientId()),
                "HMAC authentication passes");
        require(!mayReadOrder(initial, "merchant-42"),
                "Authentication does not give another tenant access");
        require(mayReadOrder(initial, "merchant-17"),
                "Authorization for owned resource");

        // Exact replay: valid MAC but nonce already used.
        require(authenticate(
                request, List.of(authorization), keys, clock, nonces)
                == null, "Exact replay is rejected");

        // Rotate key, keep nonce: still replay (same authenticated client).
        String newKeyAuthorization = sign(request, newKey);
        require(authenticate(
                request, List.of(newKeyAuthorization), keys,
                clock, nonces) == null,
                "Cross-key same-client nonce reuse rejected");

        // Another client may send the same nonce if signed with its own key.
        Request otherRequest = new Request(
                request.method(), request.rawTarget(),
                request.contentType(), request.timestamp(),
                request.nonce(), request.rawBody());
        String otherAuthorization = sign(otherRequest, otherClient);
        require(authenticate(
                otherRequest, List.of(otherAuthorization), keys,
                clock, nonces) != null,
                "Nonce namespace separated by authenticated client");

        // Alter tag while keeping valid format: MAC fails,
        // and must not poison nonce for the real request.
        Request protectedRequest = new Request(
                request.method(), request.rawTarget(),
                request.contentType(), request.timestamp(),
                newNonce(rng), request.rawBody());
        String good = sign(protectedRequest, newKey);
        Credential goodCredential = parseAuthorization(List.of(good));
        byte[] badTag = decodeSignatureStrict(
                goodCredential.signature());
        badTag[0] ^= 1;
        String badSignature = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(badTag);
        String badAuthorization = formatAuthorization(
                goodCredential.clientId(),
                goodCredential.keyId(), badSignature);
        require(authenticate(
                protectedRequest, List.of(badAuthorization), keys,
                clock, nonces) == null, "Bad tag rejected");
        require(authenticate(
                protectedRequest, List.of(good), keys,
                clock, nonces) != null,
                "Bad signature must not reserve nonce");

        // Alter signed target/body => MAC fails.
        Request changedTarget = new Request(
                request.method(), "/v1/orders?mode=preview",
                request.contentType(), request.timestamp(),
                newNonce(rng), request.rawBody());
        String unchangedTargetMac = sign(
                new Request(
                        request.method(), request.rawTarget(),
                        request.contentType(),
                        changedTarget.timestamp(),
                        changedTarget.nonce(),
                        changedTarget.rawBody()), newKey);
        require(authenticate(
                changedTarget, List.of(unchangedTargetMac),
                keys, clock, nonces) == null,
                "Target change invalidates MAC");

        Request changedBody = new Request(
                request.method(), request.rawTarget(),
                request.contentType(), request.timestamp(),
                newNonce(rng), "{\"amount\":900000}"
                        .getBytes(StandardCharsets.UTF_8));
        String unchangedBodyMac = sign(
                new Request(
                        changedBody.method(), changedBody.rawTarget(),
                        changedBody.contentType(),
                        changedBody.timestamp(), changedBody.nonce(),
                        body), newKey);
        require(authenticate(
                changedBody, List.of(unchangedBodyMac),
                keys, clock, nonces) == null,
                "Body change invalidates MAC");

        // Revoked key credential must not verify.
        KeyRecord revoked = new KeyRecord(
                AUDIENCE, "merchant-17", "key-revoked",
                KeyState.REVOKED, 0L, newSecret);
        keys.put(
                new KeyRef(AUDIENCE, "merchant-17", "key-revoked"),
                revoked);
        Request revokedRequest = new Request(
                request.method(), request.rawTarget(),
                request.contentType(), request.timestamp(),
                newNonce(rng), body);
        require(authenticate(
                revokedRequest, List.of(sign(revokedRequest, revoked)),
                keys, clock, nonces) == null,
                "Revoked key must fail authentication");

        // Stale signed timestamp rejected even with valid signature.
        Request stale = new Request(
                request.method(), request.rawTarget(),
                request.contentType(), Long.toString(now - 301),
                newNonce(rng), body);
        require(authenticate(
                stale, List.of(sign(stale, newKey)), keys,
                clock, nonces) == null, "Stale request rejected");

        // Swapping client ID in credential while keeping old MAC:
        // key lookup/ownership or HMAC must reject.
        String changedIdentity = good.replace(
                "client_id=\"merchant-17\"",
                "client_id=\"merchant-42\"");
        require(authenticate(
                protectedRequest, List.of(changedIdentity),
                keys, clock, new LocalNonceStore()) == null,
                "Client identity must be bound to signature/key");

        // 12 verifier threads with same signature, same nonce:
        // within 1 JVM only 1 reservation succeeds.
        Request racing = new Request(
                request.method(), request.rawTarget(),
                request.contentType(), request.timestamp(),
                newNonce(rng), body);
        concurrentReplayTest(
                racing, sign(racing, newKey), keys, clock);

        System.out.println("PASS Authorization HMAC signature field tests");
    }
}
~~~

### 8.2. Running the program

Save the code block as `AuthorizationSignatureFieldDemo.java` and run with JDK 17+:

~~~bash
javac AuthorizationSignatureFieldDemo.java
java AuthorizationSignatureFieldDemo
~~~

Expected output:

~~~text
PASS Authorization HMAC signature field tests
~~~

### 8.3. Meaning of the tests

| Test | Expectation |
|---|---|
| RFC 4231 case 1 | JCA HMAC-SHA-256 produces the correct known-answer bytes |
| Parse contract `Authorization` | Exactly one credential with client/key/signature |
| Changing scheme or param name casing | Parse still yields the same values per HTTP convention |
| Adding a second `Authorization` field | Rejects, never picks first/last |
| Unknown/duplicate param, wrong scheme, missing quotes | Rejects, no parser fallback |
| 43-char tag, 32-byte decode | Valid format; still must verify MAC |
| Padding or short tag | Rejects |
| Valid MAC and fresh nonce | Authentication creates principal |
| Exact replay | Rejects because nonce is already used |
| New key reuses nonce of same client | Rejects across rotation via namespace |
| Another client uses same nonce with own secret | Allowed per per-client nonce policy |
| Fake tag | Rejects, does not reserve nonce |
| Signed path/query/body altered | MAC fails |
| Key revoked | Rejects even though HMAC can still be computed |
| Timestamp too old | Rejects |
| Client ID changed in Authorization | Does not create another principal |
| 12 concurrent requests with same nonce | **Only one** passes atomic reserve in demo |
| Valid principal but different tenant resource | Authorization denies |

### 8.4. Implementation limitations

- The regex in the demo is a **parser for the v1 subset**, not a general HTTP grammar parser. Framing, OWS, and duplicate header occurrence checks must be handled properly by the HTTP adapter **before** passing a `List<String>` to the verifier.
- The nonce store is a `ConcurrentHashMap` that is **not distributed, not durable, and has no background eviction**; production requires a shared atomic store with real TTL and fail-closed policy.
- `KeyRecord` in tests is in-memory and does not replace KMS/secret managers, key provenance, rotation deadlines, or real tenant authorization.
- `authenticate` returns null to simplify errors; it does not fully define HTTP `401`/`WWW-Authenticate`, audit metadata, rate limits, or error oracle mitigation.
- There is no servlet filter, JSON schema validator, HTTP/2 gateway, reverse proxy identity boundary, mTLS between gateway/backend, or real cache policy.
- The example signs only one route grammar and raw body bytes, and does not resolve arbitrary URI percent-decoding, query duplicates, transfer-encoding conflicts, or request content encoding. **The HTTP adapter must reject out-of-contract cases**.
- Do not include the full `Authorization` string in the canonical request to avoid self-reference; instead bind parsed client ID/key ID per contract.
- `MessageDigest.isEqual` compares two 32-byte tags; the rest of the verifier must not be inferred as constant-time.
- Tests include RFC 4231 for the HMAC engine, but fixtures for canonical HTTP requests and signatures should be **independently cross-checked** against another language implementation in STEP 6 or integration tests.


## 9. Specialized test matrix for the signature field

### 9.1. `Authorization` syntax: valid, invalid, and ambiguous

| Input | Check | Outcome |
|---|---|---|
| One `Authorization` matching custom scheme, all 3 params | Parse | **Passes** syntax |
| No `Authorization` | Multiplicity | Rejects |
| Two `Authorization` fields, even if identical | Multiplicity | Rejects |
| `Authorization: Bearer ...` | Auth-scheme | Rejects in HMAC verifier |
| `Authorization: Basic ...` | Auth-scheme | Rejects, never Basic-decodes |
| `Authorization: HMAC-SHA1 ...` | Auth-scheme | Rejects, no downgrade |
| Lowercase `HMAC-SHA256`, uppercase params | Scheme/param name casing | Passes parse, **preserves value casing** |
| Uppercase in `client_id`/`key_id` **values** | Identity | Passes only if matching case-sensitive record; never lowercases |
| Missing `signature` | Required param | Rejects |
| Two `signature` params | Duplicate param | Rejects |
| Two `client_id` params | Duplicate identity | Rejects |
| Has param `algorithm="none"` | Unexpected param | Rejects |
| Reordered params | Subset v1 grammar | Rejects per illustrative contract |
| `;` instead of `,` | Auth-param separator | Rejects |
| Unquoted tag | Subset v1 grammar | Rejects |
| Comma-joined two full Authorization values | Ambiguous credentials | Rejects |
| CR/LF, NUL, invalid obs-fold | HTTP parser/field validation | Rejects |
| Unusually long field value | Resource limit | Rejects |
| Header with leading/trailing SP/HTAB | HTTP parsing/OWS contract | Adapter handles per policy before subset parse |
| `Proxy-Authorization` instead of `Authorization` | Field identity | Does not substitute, rejects missing Authorization |

**Do not** inspect `getHeader("Authorization")` and assume duplicate fields have been caught. Test through a real HTTP server/gateway: Servlet/Netty/frameworks may expose APIs returning one value, multiple values, or values already merged by a proxy before reaching the app.

### 9.2. Signature text and binary tag

| Signature input | Outcome |
|---|---|
| 43-char unpadded Base64URL, decoded 32 bytes, canonical | Parse/decode passes; MAC still must verify |
| 42 chars or 44 chars | Rejects length |
| Signature with `=` padding | Rejects per v1 |
| Regular Base64 with `+` or `/` | Rejects alphabet |
| 64-char hex signature | Rejects format |
| URL percent escapes `%2F`, `%3D` | Rejects, never auto URL-decodes |
| Space, tab, Unicode, or newline inside tag | Rejects |
| Last char has noncanonical Base64 pad bits | Rejects on round-trip |
| Exact 43 chars but tag is all zero bytes | Decode passes; **HMAC must fail** unless expected tag happens to match |
| Tag truncated and server compares prefix | **Design flaw**, reject before compare |
| 64-byte HMAC-SHA512 tag, 86 chars | Rejects v1 length |
| Valid tag but wrong secret | Decode passes, MAC fails |
| Valid tag but altered body/URI | Decode passes, MAC fails |
| Valid HMAC tag but stale timestamp/replayed nonce | MAC passes, **authentication rejects** |

Observation: `decodeSignatureStrict` returns tag bytes for verification, **not an “authenticated” boolean**. Any sender can craft a well-formatted Base64URL string; possession of the secret is proven only when the recomputed MAC matches.

### 9.3. Tests protecting signed fields

Fix a base request and valid signature, then alter one component at a time:

| Altered component | Expectation |
|---|---|
| `client_id` in Authorization | Lookup/ownership/HMAC fails |
| `key_id` in Authorization | HMAC fails or key does not belong to client |
| Raw method `POST` → `GET` | Canonicalization/route validation fails |
| Raw target `mode=commit` → `mode=preview` | HMAC fails |
| Reordered/re-encoded query | Per raw-target contract, HMAC or validation fails |
| Content-Type `application/json` → other type | Validation rejects |
| Timestamp seconds `t` → `t+1` | MAC fails if original tag kept |
| Nonce N1 → N2 | MAC fails if original tag kept |
| Body bytes altered despite semantically equivalent JSON | HMAC fails under raw-body contract |
| Changing only auth-scheme/param name casing | Parse retains client/key/tag; v1 canonical bytes unchanged |
| HTTP header duplicated before gateway | Rejects at HTTP adapter |
| Identical request resent while timestamp valid | HMAC passes but nonce store rejects |

Never write tests that merely compare two signature strings while ignoring **the post-nonce authentication decision**. Under HMAC-SHA-256, changing the expected message changes the tag with overwhelming probability; cryptographic verification remains byte comparison, not eyeballing 43 signature characters.

### 9.4. Independent known-answer fixtures

Sample golden fixture for a non-sensitive request:

~~~text
protocolVersion=hmac-authorization-v1
audience=orders-api-production
algorithm=HmacSHA256
signatureEncoding=base64url-no-padding
method=POST
rawTarget=/v1/orders?mode=commit
contentType=application/json
clientId=merchant-test
keyId=k-test1
timestamp=<canonical-epoch-seconds>
nonce=<22-chars-canonical-base64url>
rawBodyBase64=<exact-raw-body-bytes>
testSecretHex=<test-only-32-byte-secret>
expectedCanonicalText=<10-LF-delimited-lines-no-final-LF>
expectedHmacHex=<64-lowercase-hex-chars>
expectedAuthorization=<exact-HMAC-SHA256-auth-param-credential>
~~~

Expected MAC and Authorization **must be independently cross-checked** (e.g., between Java and Go/Python, or with a trusted reference tool), never solely generated by `sign` and passed back into `verify`. RFC 4231 Test Case 1 verifies the HMAC-SHA-256 primitive prior to testing the canonical request.

### 9.5. Property-based and fuzz tests

An automated test suite can assert:

- **Parse ↔ format:** valid credentials produce a v1 representation; re-parsing preserves client ID, key ID, and tag text.
- **Unique credential:** zero/multiple `Authorization` field values are all rejected.
- **No ambiguous params:** no duplicate `signature`/`client_id`/`key_id` is ever accepted.
- **Fixed signature length:** every accepted tag decodes to 32 bytes and no-pad re-encoding matches.
- **MAC binding:** altering any signed field fails verification with overwhelming probability if the tag is unchanged.
- **Key isolation:** tenant A's `clientId`/`keyId` cannot select B's secret.
- **Rotation policy:** `VERIFY_ONLY` within deadline can verify, `REVOKED` always rejects.
- **Replay uniqueness:** for the same nonce of an authenticated client/audience, only one request passes; changing key ID does not reset the nonce.
- **Authorization independence:** a request passing MAC/freshness/nonce is still denied when resource ownership differs.
- **Gateway parity:** parser/canonical bytes match across HTTP/1.1, HTTP/2, and proxies per contract.

Fuzzing must have **bounded length, rate, and resource usage**. Never run brute-force attacks against production credentials or unauthorized third-party endpoints.

## 10. Troubleshooting a mismatched Authorization signature

When a client repeatedly receives 401, investigate in order so you do not accidentally disable security controls:

1. **Actual field sent:** is it truly `Authorization` (not `Proxy-Authorization` or another API's `X-Signature`)?
2. **Scheme contract:** have both sides agreed on custom v1 `HMAC-SHA256`? Was it confused with RFC 9421?
3. **HTTP multiplicity:** are there two `Authorization` fields, or did the gateway merge/strip the field?
4. **Auth-param parse:** are `client_id`, `key_id`, `signature` order, quotes, commas, spaces, and case-sensitive values exact?
5. **Signature encoding:** exact 43 unpadded Base64URL chars, decodes to 32 bytes, and canonical round-trip passes?
6. **Key lookup:** exact `(audience, clientId, keyId)`, key state, and rotation deadline; was another tenant's secret accidentally used?
7. **Canonical bytes:** exact method, raw path/query, signed metadata, Content-Type, raw body hash, UTF-8, LF, no trailing LF?
8. **Gateway:** did WAF/proxy change request target, content coding, Content-Type, or body after signing?
9. **Freshness:** `X-Timestamp` must be Unix epoch **seconds**, not milliseconds; is clock skew exceeding ±300 seconds?
10. **Replay:** was the nonce already reserved? Did retries use a fresh nonce and re-sign?
11. **Authorization:** if authentication succeeded yet 403 occurred, inspect resource/tenant/action; **never alter HMAC keys to fix permission errors**.

### 10.1. Safe logging signals

Validated structured fields may be logged per policy:

~~~text
requestId=trace-7e8...
outcome=AUTHENTICATION_FAILED
failureCategory=signature_format | key_lookup | mac_mismatch |
                timestamp_out_of_window | replay_nonce |
                nonce_store_unavailable | forbidden
serviceAudience=orders-api-production
keyLookupPerformed=true
canonicalVersion=hmac-authorization-v1
headerCountAuthorization=1
signatureLength=43
~~~

**Do not log:** shared secrets, raw Authorization, received/expected full HMACs, responses with personal data, sensitive bodies, or signatures in URLs. If client/key IDs are sensitive as well, log only hashed/access-restricted forms. For errors from untrusted sources, avoid returning clues distinguishing “key exists but MAC wrong” from “key does not exist” when that creates a key enumeration oracle.

### 10.2. Example diagnostic questions

**Question:** The signature has exactly 43 characters and decodes to 32 bytes; why does the request still get 401?

**Answer:** Because **format pass does not prove the MAC**. It could be wrong secret lookup, canonical bytes mismatch, stale timestamp, already-used nonce, revoked key, or proxy-rewritten headers. Layer checks properly and never treat “successfully decoded” as an acceptance condition.

**Question:** The client changes key ID in Authorization and uses a new tag signed with the new key's secret. Will the request be accepted?

**Answer:** Only if the new key ID genuinely belongs to the same principal/audience, its state permits verification, the new canonical request binds key ID, and timestamp and nonce are valid. If reusing a nonce already spent by the client under the old key, this lesson's per-client nonce policy **still rejects**.

**Question:** Can we add a `signature2` auth-param to support two algorithms in parallel?

**Answer:** Not in v1. It requires a new version, policy-negotiated algorithms, covered component rules, key rotation, canonicalization, and corresponding parser. Adding unsigned/uncontrolled fields risks algorithm confusion.

## 11. Common pitfalls

1. **Seeing the name `Authorization` and assuming access control:** this field only carries credentials.
2. **Confusing the `signature` auth-param with RFC 9421's `Signature` field:** two different protocols.
3. **Using a `Bearer`/`Basic` decoder for a custom HMAC scheme:** wrong grammar and data semantics.
4. **Accepting duplicate Authorization:** proxy/backend may choose different credentials.
5. **Parsing auth-params with `split(",")` without quote/duplicate checks:** easily creates parameter confusion.
6. **Extracting values via non-full-match regex:** a valid credential can have malicious params appended and still pass parsing.
7. **Auto-lowercasing client/key IDs:** identities can become ambiguous; case-fold only scheme/param names.
8. **Letting clients pick `alg=none`/HMAC-SHA1:** algorithm downgrade.
9. **Confusing key ID with secret:** leaks secret in headers or selects wrong key record.
10. **Accepting padded/standard Base64/hex without versioning:** multiple representations, parser mismatch.
11. **Comparing HMACs by string/prefix:** opens timing side channels or truncated-tag acceptance.
12. **Signing the raw Authorization containing signature:** creates a self-referential loop.
13. **Not signing client ID/key ID:** header selectors can be swapped causing identity confusion.
14. **Not signing method/URI/body:** signature fails to bind actual behavior.
15. **Auto-normalizing URIs or decompressing bodies after signing:** expected MAC differs or business reads differently from verifier.
16. **Omitting timestamp/nonce checks:** verbatim request replay with a valid tag.
17. **Accidentally scoping nonce namespace by key ID:** rotation inadvertently allows nonce reuse.
18. **Trusting `X-Verified-Client` from Internet clients:** bypasses authentication boundary.
19. **Logging full Authorization:** leaks credentials/tags and sensitive data.
20. **Skipping authorization after HMAC succeeds:** authenticated client can still access the wrong tenant.
21. **Using idempotency in place of nonce:** the two mechanisms guard against different kinds of repetition.
22. **Caching responses before auth or across callers:** leaks resources even when signatures are valid.
23. **Trying all secrets to see which matches:** leaks key state, DoS, cross-tenant confusion.
24. **Allowing REVOKED keys to verify:** mathematical MAC correctness does not override key policy.

## 12. Hands-on exercises

**Exercise 1 — Parse wire syntax.** Break down `Authorization: HMAC-SHA256 client_id="merchant-17", key_id="k-2026-11", signature="..."`. Which part is scheme, auth-param name, value, tag? Which value must be exactly 43 characters?

**Exercise 2 — Signature vs Authorization.** Compare this lesson's custom `Authorization` with RFC 9421's two fields `Signature-Input` and `Signature`. Why can't you just rename headers and expect verification to work?

**Exercise 3 — Strict decoder.** Write a Java 17 function taking a `signature` value, rejecting padding/`+`/`/`/hex/Unicode, decoding exactly 32 bytes, re-encoding, and comparing. Why is a canonical round-trip needed?

**Exercise 4 — Duplicate headers.** A gateway receives two `Authorization` fields, while the backend reads only the first value. Describe how the two layers can disagree and pinpoint where rejection must happen.

**Exercise 5 — Duplicate auth-params.** A client sends two `signature` parameters in one credential. If the parser selects the last value while a WAF inspects the first, what could go wrong? Fix the parser.

**Exercise 6 — Signed key selector.** A client rotates from key `old` to `new`. Why must key ID be inside canonical bytes even though the raw Authorization containing signature is excluded?

**Exercise 7 — Canonical target.** The sender signs `/v1/orders?mode=preview` yet a gateway changes it to `mode=commit`. Compare the results of strict parsing, Base64URL decoding, and cryptographic verification.

**Exercise 8 — Body mutation.** A proxy re-serializes JSON from `{"amount":150000}` to `{"amount": 150000}`. How might raw-bytes HMAC differ? If two equivalent JSON payloads must verify identically, what extra contract is required?

**Exercise 9 — Authentication vs authorization.** Merchant A has a valid shared secret, valid HMAC, and fresh timestamp/nonce, but requests merchant B's order. What outcomes must be returned at which layers?

**Exercise 10 — Key rotation and replay.** The same nonce N is sent with the old key and then with the new key of the same client. Should the nonce namespace include key ID if policy mandates one nonce once per client/audience?

**Exercise 11 — Gateway challenge.** Distinguish `Authorization`, `Proxy-Authorization`, and `WWW-Authenticate`. What else must a custom scheme publish so clients can properly handle 401 challenges?

**Exercise 12 — Header grammar.** Evaluate changing `client_id="merchant-17"` to `client_id=merchant-17` or reordering params. Some representations may satisfy generic HTTP grammar; why does the custom v1 parser still reject them?

**Exercise 13 — Incident response.** You discover logs are recording the full Authorization header. Outline risk mitigation steps, retention controls, nonce/timestamp replay window assessment, and redaction updates.

**Exercise 14 — Test design.** Build a cross-language fixture containing test secret, method/raw URI, client/key IDs, signed timestamp/nonce, raw body hash, canonical bytes, expected raw HMAC, Base64URL tag, and exact Authorization credential.

**Exercise 15 — Rate limiting.** An attacker sends millions of malformed credentials or non-existent key IDs. Design limits on header size, CPU, lookup rate, and error responses without disclosing secrets or key existence.

## 13. Production checklist

| Layer | What to verify |
|---|---|
| **Protocol** | Single clear versioned custom HMAC scheme; not confused with RFC 9421/Bearer/Basic |
| **Header identity** | Exactly one Authorization; Proxy-Authorization never substituted |
| **Grammar** | Full-match parser; HTTP-compliant scheme/param casing; case-sensitive values; reject extras/duplicates |
| **Size & ASCII** | Bounded header, token lengths, control characters, and HTTP framing |
| **Encoding** | `signature` 43 unpadded Base64URL chars, 32 decoded bytes, canonical round-trip |
| **Cryptography** | Full HMAC-SHA-256 tag; JCA `Mac`; `MessageDigest.isEqual` on raw byte arrays |
| **Key identity** | Lookup `(audience, clientId, keyId)` from trusted store; ACTIVE/VERIFY_ONLY/REVOKED states |
| **Canonical request** | Sign method, raw target/query, content type, client/key IDs, timestamp, nonce, body hash |
| **No self-reference** | Never put raw Authorization containing signature into canonical request |
| **Replay** | Seconds timestamp, bounded skew, 16-byte CSPRNG nonce, atomic shared nonce store, sufficient TTL |
| **Gateway** | Proxy does not rewrite signed fields pre-verification; HTTP/1.1/2 normalization tested |
| **Principal** | Establish authenticated principal only after key/MAC/nonce succeed |
| **Authorization** | Check action/resource/owner/tenant using trusted server data |
| **Retry** | Retries use fresh nonce/timestamp/HMAC; idempotency key stable for same business intent |
| **Caching** | Never bypass auth; private response policy, cache controls, and principal scoping |
| **Observability** | Redact Authorization/secrets/tags; never expose expected MAC in logs/errors |
| **QA** | RFC 4231 vector, golden canonical fixtures, parser fuzzing, signature tamper, and gateway integration tests |

## 14. Conclusion

**The signature field in the Authorization header** is a way of packaging a **MAC tag** as an auth-param of a **custom HTTP authentication scheme**. The `signature` value is not a secret, not a bearer token, and not RFC 9421's `Signature` field. Under the `hmac-authorization-v1` contract, the client sends one `Authorization` containing `client_id`, `key_id`, and the unpadded Base64URL signature of a full HMAC-SHA-256 tag.

Secure design requires an **unambiguous parser**, keys looked up under the proper principal/audience, a canonical request protecting method/URI/headers/body, strict decoding of the 32-byte tag, and comparison via `MessageDigest.isEqual`. Once the MAC matches, the receiver must still **check the timestamp, reserve the anti-replay nonce, manage key rotation, and authorize against the actual resource**. None of these layers replace one another; a request with valid syntax/tag is not yet authenticated, and an authenticated client is not automatically authorized to perform the action.

**References:**

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP authentication framework, `Authorization`, `WWW-Authenticate`, auth-scheme, and auth-params.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request parsing/framing, header field processing, and intermediary behavior.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and protocol translation.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): `Signature-Input`, `Signature`, and covered components; **distinct from custom HMAC Authorization v1**.
- [RFC 8941 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc8941): Structured Fields syntax used by RFC 9421.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed-hash message authentication.
- [RFC 4231 — HMAC-SHA-256 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): known-answer tests for the HMAC primitive.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL, padding, and canonical pad bits.
- [Java SE 17 — Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): `HmacSHA256`, `init`, `doFinal`.
- [Java SE 17 — Base64](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): URL-safe encoder/decoder.
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): `isEqual` to compare raw HMAC tags.
- [Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): generating CSPRNG nonces.
- [Java SE 17 — Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): clock injection, fixed-clock tests.
- [Redis — SET command](https://redis.io/docs/latest/commands/set/): `NX`, `EX`, and `PX` for atomic nonce reservation in distributed datastores.
